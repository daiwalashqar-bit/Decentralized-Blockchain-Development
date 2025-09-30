import hashlib
import json
import time
from urllib.parse import urlparse
from flask import Flask, request
import requests

class Block:
    def __init__(self, index, transactions, previous_hash, timestamp=None, nonce=0):
        self.index = index
        self.transactions = transactions
        self.previous_hash = previous_hash
        self.timestamp = timestamp or time.time()
        self.nonce = nonce
        self.hash = self.compute_hash()

    def compute_hash(self):
        block_dict = {
            "index": self.index,
            "transactions": self.transactions,
            "previous_hash": self.previous_hash,
            "timestamp": self.timestamp,
            "nonce": self.nonce
        }
        block_string = json.dumps(block_dict, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

class Blockchain:
    def __init__(self, difficulty=2):
        self.unconfirmed_transactions = []
        self.chain = []
        self.nodes = set()
        self.difficulty = difficulty
        self.create_genesis_block()

    def create_genesis_block(self):
        genesis = Block(0, ["Genesis Block"], "0")
        genesis.hash = self.proof_of_work(genesis)
        self.chain.append(genesis)

    @property
    def last_block(self):
        return self.chain[-1]

    def proof_of_work(self, block):
        block.nonce = 0
        computed_hash = block.compute_hash()
        while not computed_hash.startswith('0' * self.difficulty):
            block.nonce += 1
            computed_hash = block.compute_hash()
        return computed_hash

    def add_transaction(self, transaction):
        self.unconfirmed_transactions.append(transaction)

    def add_block(self, block, proof):
        previous_hash = self.last_block.hash
        if previous_hash != block.previous_hash:
            return False
        if not self.is_valid_proof(block, proof):
            return False
        block.hash = proof
        self.chain.append(block)
        return True

    def is_valid_proof(self, block, block_hash):
        return block_hash.startswith('0' * self.difficulty) and block_hash == block.compute_hash()

    def mine(self):
        if not self.unconfirmed_transactions:
            return False
        new_block = Block(index=self.last_block.index + 1,
                          transactions=self.unconfirmed_transactions,
                          previous_hash=self.last_block.hash)
        proof = self.proof_of_work(new_block)
        self.add_block(new_block, proof)
        self.unconfirmed_transactions = []
        return new_block.index

    def register_node(self, address):
        parsed_url = urlparse(address)
        self.nodes.add(parsed_url.netloc)

    def consensus(self):
        longest_chain = None
        current_len = len(self.chain)
        for node in self.nodes:
            try:
                response = requests.get(f'http://{node}/chain')
                if response.status_code == 200:
                    length = response.json()['length']
                    chain = response.json()['chain']
                    if length > current_len and self.is_valid_chain(chain):
                        current_len = length
                        longest_chain = chain
            except:
                continue
        if longest_chain:
            self.chain = [self.dict_to_block(b) for b in longest_chain]
            return True
        return False

    def is_valid_chain(self, chain):
        for i in range(1, len(chain)):
            current = chain[i]
            prev = chain[i-1]
            if current['previous_hash'] != prev['hash']:
                return False
            check_hash = hashlib.sha256(json.dumps({
                "index": current['index'],
                "transactions": current['transactions'],
                "previous_hash": current['previous_hash'],
                "timestamp": current['timestamp'],
                "nonce": current['nonce']
            }, sort_keys=True).encode()).hexdigest()
            if current['hash'] != check_hash:
                return False
        return True

    def dict_to_block(self, block_dict):
        b = Block(block_dict['index'],
                  block_dict['transactions'],
                  block_dict['previous_hash'],
                  block_dict['timestamp'],
                  block_dict['nonce'])
        b.hash = block_dict['hash']
        return b


app = Flask(__name__)
blockchain = Blockchain()

@app.route('/new_transaction', methods=['POST'])
def new_transaction():
    tx_data = request.get_json()
    transaction = tx_data.get("transaction")
    blockchain.add_transaction(transaction)
    return "Transaction added", 201

@app.route('/mine', methods=['GET'])
def mine():
    block_index = blockchain.mine()
    if block_index:
        return f"Block {block_index} mined successfully", 200
    return "No transactions to mine", 400

@app.route('/chain', methods=['GET'])
def get_chain():
    chain_data = []
    for block in blockchain.chain:
        chain_data.append({
            "index": block.index,
            "transactions": block.transactions,
            "previous_hash": block.previous_hash,
            "timestamp": block.timestamp,
            "nonce": block.nonce,
            "hash": block.hash
        })
    return json.dumps({"length": len(chain_data),
                       "chain": chain_data})

@app.route('/register_node', methods=['POST'])
def register_node():
    node_address = request.get_json().get("address")
    if not node_address:
        return "Invalid data", 400
    blockchain.register_node(node_address)
    return "Node added", 201

@app.route('/consensus', methods=['GET'])
def consensus():
    replaced = blockchain.consensus()
    if replaced:
        return "Chain replaced", 200
    return "Chain is authoritative", 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)
