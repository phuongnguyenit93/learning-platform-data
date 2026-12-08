# Consistent Hashing for Partitioning Keys Across Storage Nodes

A data storage service has three servers `A`, `B`, and `C`. The application must decide **which machine stores key `user:42`**. If keys are partitioned by the simple formula `hash(key) % 3`, adding a fourth server changes the formula to `hash(key) % 4`. Many keys immediately map to different machines; the system may have to transfer a huge volume of data, even though the new machine only adds a fraction of storage capacity.

**Consistent hashing** solves an important part of this problem: when the node set changes, it strives to preserve the mappings of **most keys**, reassigning only the key ranges genuinely affected. This method is used as a **partitioning and routing** strategy in distributed storage systems, caches, and services scaling by node count.

This lesson belongs to the **Hash Table Variants** chapter in the data structures module. We connect hash functions to **ring ordering**, lookup operations, membership-change invariants, time/space complexity, and alternatives such as modulo, range partitioning, rendezvous hashing, or routing trees/tables.

> **Distinguish from the start:** an in-process hash table maps keys to buckets/slots in memory; consistent hashing in this lesson maps keys to **storage nodes or logical partitions**. Both layers may use hashes, yet they have different goals, invariants, and costs.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why `hash(key) % N` triggers widespread remapping when node count `N` changes.
2. Draw a hash ring, place node tokens and key positions on the same hash space, and locate the **first node clockwise**.
3. Prove the range of keys transferred when **adding** or **removing** a node.
4. Distinguish **expected** key movement from actual load balance and the effect of **virtual nodes**.
5. Explain the differences among physical nodes, virtual tokens, primary owners, and replicas.
6. Implement a deterministic consistent hash ring in Python with binary search lookup and simulated membership changes.
7. Analyze owner lookup time, ring update cost, data transfer cost, and data-safety limitations.

## 1. The Core Problem: Mapping Keys to a Set of Nodes

Suppose each key `k` is mapped by a stable hash function to an integer `h(k)`. The system has `N` storage nodes numbered `0, 1, \ldots, N - 1`.

A simple approach is:

\[
\operatorname{owner}(k)=h(k)\bmod N.
\]

With `N = 3`, valid indices are `0, 1, 2`. Adding one node gives `N = 4` with indices `0, 1, 2, 3`.

| Hash Code `h(k)` | `h(k) % 3` | `h(k) % 4` | Did Owner Index Change? |
|---:|---:|---:|---|
| 0 | 0 | 0 | No |
| 1 | 1 | 1 | No |
| 2 | 2 | 2 | No |
| 3 | 0 | 3 | Yes |
| 4 | 1 | 0 | Yes |
| 5 | 2 | 1 | Yes |
| 6 | 0 | 2 | Yes |
| 7 | 1 | 3 | Yes |
| 8 | 2 | 0 | Yes |
| 9 | 0 | 1 | Yes |
| 10 | 1 | 2 | Yes |
| 11 | 2 | 3 | Yes |

If `h(k)` is uniformly distributed across residue classes of `N(N + 1)` and old node indices stay intact, the fraction of keys **keeping the same index** when growing from `N` to `N + 1` is `1 / (N + 1)`; the fraction **changing indices** is `N / (N + 1)`. For `N = 3`, roughly **75%** of keys change owners under this modulo scheme.

The reason is that `h % N` and `h % (N + 1)` coincide only at overlapping remainders; changing the modulus shifts partition boundaries globally.

**This is the major drawback of direct modulo:** adding just one node can force migrating nearly every key across existing nodes. In systems with terabytes of data or large caches, network traffic, I/O, and recovery time to restore stability can be very expensive.

Some systems use a **fixed number of logical partitions** and map those partitions to physical nodes. That can also avoid remapping every key when servers change. Consistent hashing is **one** architectural solution, not the only one.

## 2. Idea: Place Both Keys and Nodes on a Hash Ring

Pick a cyclic numeric hash domain, such as `0..99` for illustration or `0..2^{256}-1` when using SHA-256. Both ends of the domain connect to form **a ring**.

- Each **storage node** has a position/token on the ring, typically created via `hash(node_id)`.
- Each **data key** has its own position, created via `hash(key)`.
- A key's **primary owner** is the node with the first token encountered moving **clockwise** from the key's position, including a token at the exact same position.
- If we pass the largest token without meeting one, we **wrap around to the smallest token**.

Node tokens and key positions must use **the same coordinate space** and deterministic hashing across all participants. Node IDs need not be hashed identically to key strings: domain-separation prefixes like `node:` and `key:` avoid identifier collisions; what matters is both produce coordinates in the same ring space.

### Example in Space `0..99`

Three node tokens:

```text
A at coordinate 10
B at coordinate 40
C at coordinate 75
```

Key ranges served clockwise:

```text
                 ... 0 ... 10 ... 40 ... 75 ... 99 ...
                      ^     ^     ^     ^
                 wrap-around A     B     C

A owns:  (75, 99] ∪ [0, 10]
B owns:  (10, 40]
C owns:  (40, 75]

Points 0..99 form a ring: after 99 comes 0.
```

Interval notation `(u, v]` means **excluding point u while including point v** moving along the ring. Intervals wrapping past 0 are expressed as a union of two segments as shown.

| Hypothetical Key | Position `h(key)` | First Clockwise Token | Owner |
|---|---:|---:|---|
| `k1` | 3 | 10 | A |
| `k2` | 25 | 40 | B |
| `k3` | 58 | 75 | C |
| `k4` | 90 | 10 after wrap-around | A |
| `k5` | 40 | 40, exact token match | B |

**Note:** this table uses hash coordinates **chosen for illustration**. Do not assume 3, 25, 58, 90 are actual default hashes of the strings `k1`, `k2`, etc.

### Mapping Invariant

Given sorted tokens `t_0<t_1<\cdots<t_{V-1}`, the owner of a key at `x=h(k)` is the smallest token satisfying `t_i\ge x`; if none exists, pick `t_0`:

\[
j=\operatorname{lower\_bound}(\{t_0,\ldots,t_{V-1}\}, x),
\qquad
\operatorname{owner}(k)=
\begin{cases}
\text{node}(t_j), & j<V,\\
\text{node}(t_0), & j=V.
\end{cases}
\]

This is precisely a **lower-bound search** on the sorted token array. Because tokens are ordered, we can use **O(log V) binary search** instead of scanning the entire ring.

## 3. Adding a Node: Only One Key Range Changes Owner

Continuing with `A = 10`, `B = 40`, `C = 75`. Add node `D` with token `60`, sitting between `B` and `C`.

```text
Before:
A(10) ---- B(40) ---------------- C(75) ---- wraps to A

After:
A(10) ---- B(40) ---- D(60) ---- C(75) ---- wraps to A
```

Before D existed, C owned `(40, 75]`. After adding D:

- **D owns `(40, 60]`**, taking over only this segment from C.
- **C owns `(60, 75]`**.
- A and B keep their exact previous ranges.

| Key Position | Owner Before Adding D | Owner After Adding D | Transferred? |
|---:|---|---|---|
| 3 | A | A | No |
| 25 | B | B | No |
| 58 | C | **D** | Yes |
| 68 | C | C | No |
| 90 | A | A | No |

**Minimal-movement invariant (for one new token):** adding token D between B and C changes ownership only for keys lying in **the interval immediately after B up to D**. Keys outside that interval keep their mappings.

If a node is added at the smallest or largest ring position, the rule still holds via wrap-around across 0.

### Why Is This True?

Consider a key `x` outside `(B, D]`. Both before and after adding D, the first token clockwise from `x` remains one of the old tokens. Only keys inside `(B, D]` encounter D **before** reaching C. Thus only they move from C to D.

No data transfers occur between unrelated existing nodes merely because D joined. This is the core difference from `hash(key) % N`.

**Distinction:** changing the **routing output** is a logical step. Actual data bytes **do not teleport** with the hash function; a real system needs a protocol for copying, reconciling, cutting over routing, and cleaning up old copies to transfer ownership safely.

## 4. Removing a Node: Its Range Shifts to the Next Node

Consider the initial ring without D: `A = 10`, `B = 40`, `C = 75`.

If B leaves the system, the key range B previously owned, `(10, 40]`, **transfers primary ownership to C**, the next node clockwise:

```text
Before removing B:
A(10) ---- B(40) ---- C(75) ---- wraps to A

After removing B:
A(10) --------------- C(75) ---- wraps to A

Keys in (10,40] previously routed to B, now route to C.
```

If D had been added at position 60 **before** B left, the successor after B would be **D**, not C. What determines the receiving node is the **ring configuration at the moment of change**, not a static node list.

### Two Very Different Situations for Data Safety

- **Planned node removal:** the system can copy or drain data, verify completion, and then stop routing to the departing node.
- **Sudden node crash:** the ring immediately computes a new owner, yet if the data lived solely on the lost node, the data **does not magically appear** on the successor. To keep serving reads, you need replicas, durable shared storage, or another recovery mechanism.

Consistent hashing decides **who is responsible for a key**, not **where bytes already exist**, **data loss**, **replica consistency**, or **failure detection**.

## 5. How Many Keys Must Move? Expected-Case Analysis

Suppose there are `N` nodes, each placed independently and uniformly around the ring; keys are also uniformly distributed over the hash space.

When **adding node N + 1**, the ring has N + 1 token intervals. By symmetry of uniform random positions, the expected length of the interval owned by the **new node** is:

\[
\mathbb{E}[\text{fraction of keys moved to new node}]
=\frac{1}{N+1}.
\]

For `K` sufficiently many uniformly distributed keys, the expected number of keys transferring to the new node is roughly:

\[
\mathbb{E}[M_{\text{add}}]=\frac{K}{N+1}.
\]

When **removing one of N nodes** under the same symmetry model, the fraction of keys that the departing node owned has expectation:

\[
\mathbb{E}[\text{fraction of keys changing owner on removal}]
=\frac1N.
\]

For example, with `K = 1,000,000` keys and `N = 9` equal-weight nodes:

- Adding the 10th node: **expected** ~100,000 keys change primary owner.
- Randomly removing one of the initial 9 nodes: **expected** ~111,111 keys belonging to that node must be reassigned.

These figures are **expectations under a uniform distribution model**, not exact counts for a specific ring.

### Comparison with Direct Modulo

When changing `N = 9` to `N = 10`, direct modulo can remap around `9 / 10` = **90%** of keys under uniform residue classes, whereas ideal consistent hashing needs to transfer only around **1 / 10 = 10%** of keys to the new node.

The contrast widens as node count grows, yet assumptions must be stated clearly. If hashes are skewed, tokens sit unevenly, or keys have hot spots, actual load distribution can deviate sharply from expected ratios.

**Important:** the bounds above count **keys changing primary owner** without replication. If the system keeps multiple replicas, adding or removing a node can alter **replica placement sets** for keys beyond those changing primary owner. Actual replication traffic must be analyzed under the replication algorithm.

## 6. Why Can One Token per Node Still Be Unbalanced?

If each node gets only a single token, random interval lengths around the ring are **not equal**. One node that happens to claim a huge arc may store far more keys and serve more requests than others.

Compare `A = 10`, `B = 40`, `C = 75` on a 100-point ring:

| Node | Owned Interval | Arc Length |
|---|---|---:|
| A | `(75, 10]` wrapping past 0 | 35 |
| B | `(10, 40]` | 30 |
| C | `(40, 75]` | 35 |

That configuration is well balanced, yet if three tokens land at `10, 11, 90`, arc lengths become `20, 1, 79`: one node takes nearly **79%** of the hash space while another takes only **1%**.

Hence, **minimal key movement on membership changes** does not mean the system **automatically balances load**.

There are two independent concerns:

1. **Key/storage volume balance:** are tokens and stored data evenly spread?
2. **Traffic balance:** a single "hot" key can draw 90% of requests despite being just one key; splitting keys evenly does not split request traffic evenly.

Virtual nodes partially help the first problem, **not automatically** the second.

## 7. Virtual Nodes (vnodes): Multiple Ring Tokens per Machine

Instead of assigning one token per physical node, the system creates `v` **virtual tokens** per machine.

Example:

```text
Physical node A -> tokens A#0, A#1, A#2, ...
Physical node B -> tokens B#0, B#1, B#2, ...
Physical node C -> tokens C#0, C#1, C#2, ...
```

All virtual tokens are hashed and placed onto **the same sorted ring**. Each token claims the segment immediately preceding it; the union of all segments attached to A's tokens forms the key share managed by physical node A.

```mermaid
flowchart LR
    K["Key k"] --> H["Hash key to coordinate"]
    H --> R["Ring of sorted virtual tokens"]
    R --> T["Select next token"]
    T --> P["Map token -> physical node"]
```

### Benefits

- **Smooths out skew:** a node's ownership is the sum of many scattered small segments, typically much steadier than one single arc.
- **Smoother node addition/removal:** each new token takes one small slice from its clockwise neighbor; the sum of slices attached to the new node becomes its transfer load, drawn more evenly from existing nodes.
- **Handles heterogeneous capacity:** a machine with more disk or compute can be assigned **more vnodes**, roughly matching desired weights.

For instance, if A has twice B's capacity, you might start with `v_A = 64` and `v_B = 32`, then monitor actual distribution. This is **approximate weighted balancing**, not a guarantee that A receives exactly 2/3 of data on every run.

### Trade-offs

- Total token count increases from `N` to `V = \sum_j v_j`, requiring more metadata.
- Updating and sorting the ring costs more work.
- Adding one node creates many sub-ranges to coordinate for data migration.
- Multiple vnodes **do not split a hot key across machines** if policy still assigns each key to one primary node.

A ring with many vnodes generally **lowers statistical variance**, without guaranteeing perfect equality. Monitor actual storage, throughput, disk usage, traffic, and hot keys in production.

## 8. Python Implementation: Deterministic Hash Ring and Binary Search

The example below uses `hashlib.sha256` to map node IDs and keys into a **non-negative 256-bit integer** space, paired with `bisect_left` to find the first token not smaller than the key's position.

**This is educational code simulating mapping and membership, not a complete storage service.** It has no networking, automatic byte transfer, failure detection, synchronization, or consistency protocol.

```python
from __future__ import annotations

from bisect import bisect_left
from hashlib import sha256


class ConsistentHashRing:
    def __init__(self, virtual_nodes: int = 32) -> None:
        if virtual_nodes < 1:
            raise ValueError("virtual_nodes must be positive")
        self.virtual_nodes = virtual_nodes
        self._physical_nodes: set[str] = set()
        self._positions: list[int] = []
        self._owners: list[str] = []

    @staticmethod
    def _hash(data: bytes) -> int:
        return int.from_bytes(sha256(data).digest(), "big")

    @classmethod
    def _node_position(cls, node_id: str, ordinal: int) -> int:
        # Domain-separated, length-prefixed encoding to avoid ambiguity.
        name = node_id.encode("utf-8")
        label = (
            b"node:" + len(name).to_bytes(4, "big")
            + name + ordinal.to_bytes(4, "big")
        )
        return cls._hash(label)

    @classmethod
    def _key_position(cls, key: str) -> int:
        return cls._hash(b"key:" + key.encode("utf-8"))

    def _rebuild(self) -> None:
        # Simple and clear: rebuild full ring on membership change.
        entries = [
            (self._node_position(node_id, ordinal), node_id, ordinal)
            for node_id in sorted(self._physical_nodes)
            for ordinal in range(self.virtual_nodes)
        ]
        entries.sort()  # On hash ties: deterministic tie-breaking order.
        self._positions = [position for position, _, _ in entries]
        self._owners = [node_id for _, node_id, _ in entries]

    def add_node(self, node_id: str) -> None:
        if not node_id or node_id in self._physical_nodes:
            raise ValueError("node_id must be new and non-empty")
        self._physical_nodes.add(node_id)
        self._rebuild()

    def remove_node(self, node_id: str) -> None:
        if node_id not in self._physical_nodes:
            raise KeyError(node_id)
        self._physical_nodes.remove(node_id)
        self._rebuild()

    def _start_index(self, key: str) -> int:
        if not self._positions:
            raise LookupError("No storage nodes available")
        position = self._key_position(key)
        index = bisect_left(self._positions, position)
        return 0 if index == len(self._positions) else index

    def owner(self, key: str) -> str:
        """Primary owner at the first token clockwise."""
        return self._owners[self._start_index(key)]

    def replica_nodes(self, key: str, copies: int) -> tuple[str, ...]:
        """Select distinct physical nodes walking around the ring.

        Returns at most the number of available nodes; does not write data or achieve quorum.
        """
        if copies < 1:
            raise ValueError("copies must be positive")
        index = self._start_index(key)
        target = min(copies, len(self._physical_nodes))
        result: list[str] = []
        seen: set[str] = set()

        while len(result) < target:
            node_id = self._owners[index]
            if node_id not in seen:
                result.append(node_id)
                seen.add(node_id)
            index = (index + 1) % len(self._positions)

        return tuple(result)


ring = ConsistentHashRing(virtual_nodes=32)
for machine in ("A", "B", "C"):
    ring.add_node(machine)

keys = [f"user:{i}" for i in range(2000)]
before = {key: ring.owner(key) for key in keys}

ring.add_node("D")
after = {key: ring.owner(key) for key in keys}
changed = [key for key in keys if before[key] != after[key]]

# After adding D, any key changing primary owner must move TO D.
assert all(after[key] == "D" for key in changed)

# Replicas must be distinct physical nodes, not two vnodes of A.
replicas = ring.replica_nodes("user:42", 3)
assert len(replicas) == 3
assert len(set(replicas)) == 3
assert replicas[0] == ring.owner("user:42")

ring.remove_node("D")
assert all(ring.owner(key) == before[key] for key in keys)
```

### Why Use SHA-256 in the Example?

The example needs a **cross-run deterministic** hash function that does not depend on per-process runtime string-hash seeds. `sha256(data)` produces the exact same digest for identical bytes, so nodes sharing the same membership list and encoding rules build identical rings.

The goal here is **stable, reproducible coordinates**, not encryption or secrecy. A production system may pick a faster hash meeting distribution requirements, and must account for hashing cost in benchmarks.

The example derives node coordinates from **node ID + vnode ordinal**, using a separate prefix from keys. Changing a node ID moves its token coordinates; therefore **node IDs must stay stable** across a member's lifecycle.

### Warning on Token Collisions and Compatibility

A 256-bit space makes exact collisions between independent tokens astronomically unlikely at practical sizes, yet hash collisions remain theoretically possible. The example sorts tuples `(position, node_id, ordinal)` to ensure deterministic ordering even on ties. Production designs need explicit rules for token collision tie-breaking, hash versioning, and keeping all members on the same ring configuration.

Every router must agree on **key encoding**, node set, vnode counts/weights, and hash algorithm. If one client sends precomposed UTF-8 `"é"` while another sends `"e"` plus combining accent, differing bytes yield differing hash coordinates. If business logic treats them as the same key, **canonicalize keys consistently before hashing**.

## 9. Verifying the "Moves Only to the New Node" Rule

Let `owner_old(k)` be the primary owner before adding D, and `owner_new(k)` after adding D. With all existing tokens unchanged:

\[
owner_{\text{old}}(k)\neq owner_{\text{new}}(k)
\implies owner_{\text{new}}(k)=D.
\]

In other words, **if a key changes primary owner upon adding physical node D, its new owner must be D** — even when D has multiple vnodes, provided all old tokens keep their exact positions.

This explains the assertion in the code:

```python
assert all(after[key] == "D" for key in changed)
```

Removing the newly added node D without changing any old tokens restores the prior mapping, so every test key returns to its old owner. This **verifies routing logic on the tested keys**, without checking physical data availability or proving moved key counts always match the expectation.

If adding D is accompanied by changing **A's vnode count**, **swapping the hash**, **renaming nodes**, or **reseeding everything**, many other keys can migrate between existing nodes. "Minimal movement" holds only when **existing token identities and coordinates stay stable**.

## 10. Time and Space Complexity

Notation:

- `N`: number of physical nodes.
- `v`: average vnodes per node.
- `V = \sum_{j=1}^{N} v_j`: total tokens on the ring, roughly `Nv` when uniform.
- `K`: number of stored/routed data keys.
- `L`: UTF-8 byte length of an input key to hash.

| Operation | Python Implementation | Notes |
|---|---|---|
| Compute `hash(key)` position | O(L) time | Hash must read key bytes; SHA-256 processes every byte. |
| Find next token via `bisect_left` | O(log V) time | Assumes sorted token array; O(1) array indexing. |
| Find primary owner `owner(key)` | **O(L + log V)** | Excludes network RPC or reading stored data. |
| Find `R` distinct physical replicas | O(L + log V + V) worst-case | May walk past multiple vnodes on one machine; tracks seen set. |
| Add/remove node in **demo code** | O(V log V) | Demo rebuilds and sorts the **entire** ring; excludes data transfer. |
| Ring metadata storage | O(V) | Array of token coordinates + array of node IDs. |
| Key transfers on adding a node | Expected ~`K / (N + 1)` under uniform, single-primary assumptions | This is **data migration volume**, not token lookup time. |

An optimized implementation can maintain tokens in a **balanced tree** or ordered search structure to add/remove `v` tokens in roughly **O(v log V)** index work instead of re-sorting everything. Even then, you still pay to **transfer keys that changed owners** and propagate updated routing metadata.

If a system looks up owners for millions of keys, lookups can be **cached** per ring version or shard range, with proper cache invalidation on membership changes. Do not add O(K) to **each** lookup: `K` drives system-wide rebalancing work, not single-key binary search cost.

### Network and Data Transfer Costs Are Not O(log V)

Let `S` be the total data bytes belonging to keys that must move. Even though picking an owner takes O(log V), actual migration requires transferring and writing at least **Θ(S) bytes**, plus verification, replication, retries, and synchronization.

Index lookup complexity is only **one piece** of distributed system cost, much like an expected O(1) hash table still pays for key hashing, equality checks, and table allocation.

## 11. Replication: Storing Multiple Copies Across Distinct Nodes

For fault-tolerant systems, `R` replicas of each key can be stored. A simple ring-based policy:

1. Pick the **primary owner** as the first token clockwise.
2. Continue walking around the ring, selecting **distinct physical nodes** to hold replicas.
3. Stop once `R` distinct machines are chosen or no more machines exist.

The demo `replica_nodes(key, 3)` uses a `seen` set so it never picks two vnodes of **the same physical machine** as two independent replicas.

**Important condition:** if fewer than `R` physical nodes exist, `R` copies across `R` distinct machines are impossible. The example returns at most the number of available machines rather than pretending enough replicas exist.

### Owners vs. Replicas Are Separate Concepts

- **Primary owner**: the first node under the ring rule.
- **Replica holders**: the set of nodes designated to store extra copies.
- **Data actually present**: machines that **have actually completed writing/syncing the data**.

These three sets can diverge during membership transitions or failures.

Picking `R` nodes **does not automatically ensure** replica consistency, durability, or quorums. You need write/read protocols, acknowledgments, anti-entropy repair, recovery, and conflict/version resolution tailored to system guarantees.

One physical node with many vnodes can appear consecutively multiple times on the ring. Thus, you cannot simply take `R` consecutive tokens and claim you have `R` replicas on `R` independent machines.

### Impact on Data Movement Volume

When node count changes, **replica sets** can change even for keys whose **primary owner did not change**. Thus the expected `K / (N + 1)` transfer formula in Section 5 describes **primary owner transitions** in an idealized model, **not total bytes replicated** when replication factor exceeds 1.

## 12. Membership, Data Transfer, and Synchronization: Mapping Alone Is Not Enough

In real systems, servers and clients must agree on a **ring configuration version**: node ID list, tokens, vnodes/weights, hash type, and replica rules.

Suppose client X sees the new ring with D, while client Y still uses the old ring. The same key `k` gets routed to D by X and to C by Y. Without coordination, the system can suffer:

- Missing reads because records have not arrived at D yet.
- Split writes landing on two different nodes during transition.
- Inconsistent replicas or overwritten updates.
- Routers holding stale caches continuing to send traffic to departed nodes.

### Example Planned Node-Addition Workflow

A system might follow a general workflow:

1. **Provision D:** assign node ID/tokens and determine key ranges D will own.
2. **Stream data:** copy those key ranges from old owners to D while handling concurrent writes.
3. **Reconcile:** verify completeness and replay mutations occurring during streaming.
4. **Controlled routing cutover:** publish the new ring version with request forwarding or dual-read/dual-write transition rules.
5. **Cleanup old data:** delete or demote data on old owners only once durability and rollback conditions are satisfied.

This is a **design outline**, not a universal protocol for every system. Some services switch routing first and forward requests; others use dual writes, change logs, or replication streams to avoid downtime. Always specify consistency points, rollback options, and failure handling if a step aborts.

### Sudden Node Failure

Failure detection, member eviction, replica promotion, data rebuild, and rejoining when a node recovers all lie **outside the ring successor algorithm**. Without replicas or durable remote storage, recomputing `owner(key)` cannot recover lost bytes on a dead machine.

### Configuration Consensus

Routing components need a reliable way to **receive the same membership view** or handle multiple overlapping versions safely. Systems may use a metadata coordinator, gossip/membership protocol, or custom consensus layer; consistent hashing **does not provide consensus** or resolve network partitions by itself.

## 13. Weighted Allocation and Hot Keys

When machines have heterogeneous hardware, equal key counts may be suboptimal. For example:

- Machine A has 8 TB disk; machine B has 4 TB.
- Machine A has stronger CPU and network bandwidth than B.
- Key sizes vary wildly: a few keys hold huge objects.
- One key draws heavy traffic despite storing a tiny record.

Giving A proportionally more vnodes than B **approximates** weighted distribution. Still, distinguish:

1. **Storage-capacity weight:** stored bytes, not merely key count.
2. **Traffic weight:** requests/sec, CPU, I/O.
3. **Replica count weight:** one physical node can hold replicas for many distinct primary ranges.

Making vnode counts proportional to weight is only a **starting point**. Measure actual skew, monitor disk thresholds, prevent overload, and rebalance if needed.

### Hot Keys

If key `video:popular` takes 80% of reads, consistent hashing still maps all of its primary traffic to one primary node. **More vnodes never split one single key across multiple keys**.

Mitigations include multi-tier caching, read replicas, sharding the value/task, spreading reads across replicas where consistency permits, or dedicated hot-key handling. Each option impacts consistency and needs an explicit policy.

## 14. Comparing with Other Partitioning Strategies

| Strategy | Placement Rule | On Node Add/Remove | Key Trade-offs |
|---|---|---|---|
| **Direct modulo `h(key)%N`** | Index by node count N | Changing N typically remaps most keys | Very simple, poor when node set changes often. |
| **Consistent hashing ring** | Hash keys + node tokens, pick clockwise successor | Usually changes primary only for affected segments | Ring metadata, arc skew, vnodes, data migration, replicas. |
| **Fixed logical partitions** | `h(key)%P` with stable P; separate partition→node map | Reassign select partitions from old to new nodes | Easy partition management, yet granularity capped by P. |
| **Rendezvous / HRW hashing** | Score key against every node, pick highest score | Minimal movement on add/remove under deterministic scoring | Naive implementation evaluates O(N) nodes per lookup. |
| **Jump consistent hash** | Computes a bucket from integer key and bucket count | Minimal movement when bucket count grows sequentially | Works best when buckets are numbered 0..N − 1 without direct weights. |
| **Key-range partitioning** | Ordered key boundaries | Split/merge selected ranges | Great for range queries; must guard against key hot spots. |

Consistent hashing is commonly chosen when a system **adds/removes nodes frequently** and can maintain a consistent token map. Yet if the system needs **ordered key range queries**, range partitioning or ordered index trees fit better; if managing fixed partitions via metadata suits operations, logical-partition routing is also widely used.

**Do not confuse consistent hashing with data consistency models** (*strong consistency*, *eventual consistency*). "Consistent" refers to **mapping stability as nodes join or leave**, not guaranteeing all data replicas match at all times.

## 15. Common Design Mistakes

1. **Hashing directly with `hash(key) % node_count` and calling it consistent hashing.** Changing node count remaps most keys.
2. **Ordering nodes alphabetically `A, B, C` instead of hashed tokens.** Renaming or reordering display lists causes needless remapping.
3. **Forgetting wrap-around past the largest token.** Keys beyond the maximum token must wrap to the smallest token.
4. **Picking the preceding token instead of the next token clockwise** when the specification uses successor.
5. **Assuming ring arcs are always equal.** One token per machine can yield severe imbalance.
6. **Picking multiple vnodes on the same machine as multiple replicas.** Distinguish physical nodes from virtual tokens.
7. **Using runtime `hash()` with per-process randomized seeds** without ensuring identical outputs across routers.
8. **Changing node IDs, vnode counts, or hash functions casually.** Tokens move across the entire ring.
9. **Assuming updating the ring means data has finished moving.** New routes can point to machines lacking data yet.
10. **Removing a failed node without replicas.** Computing a new owner cannot recover data that existed only on the dead node.
11. **Failing to canonicalize keys across clients.** Differing UTF-8 byte sequences or code-point orders yield different hashes.
12. **Not synchronizing membership.** Clients on stale vs. fresh rings route the same key to different machines.
13. **Ignoring hot keys.** Balancing key counts does not balance request rates.
14. **Claiming O(1) for every lookup.** In a sorted token array, successor search is O(log V), plus key hashing; other structures have their own trade-offs to state explicitly.
15. **Treating ring hashing as cryptography or data security.** Token hashes do not encrypt payloads, authenticate clients, or authorize access.
16. **Equating routing cost with data-transfer cost.** Account for bytes copied, I/O, retries, reconciliation, and sync time.

## 16. Self-Check Exercises

**Question 1.** A system uses `owner(k) = h(k) % 5`. When scaling to 6 nodes, why do many keys change owners? Assuming uniform residue distribution, roughly what fraction of keys **keep their old index**?

**Question 2.** A ring has tokens A = 10, B = 40, C = 75 on `0..99`. Find the owner for keys at coordinates `0`, `10`, `26`, `40`, `58`, `88`.

**Question 3.** Add D at token 60 to Question 2's ring. Which interval changes primary owner? Which nodes do keys at 58 and 68 map to before and after?

**Question 4.** On ring A = 10, B = 40, C = 75, if B leaves before D was ever added, which keys change owner and where do they go? How does the answer change if D = 60 already existed?

**Question 5.** Given `N = 19` nodes, `K = 1,000,000` keys, and ideal uniform placement, when adding the 20th node, what is the expected number of keys changing **primary owner**? Is this the exact number of bytes transferred?

**Question 6.** Why does giving each node one random token fail to guarantee even data distribution? What do virtual nodes help with, and what do they not fix?

**Question 7.** Why must tokens belonging to **the same physical machine** be skipped when selecting `R = 3` replicas for a key?

**Question 8.** In the Python code, total tokens are `V`. Analyze the time complexity of `owner(key)` for an `L`-byte UTF-8 key; why does `add_node` take O(V log V) rather than O(log V)?

**Question 9.** After adding node D, one router uses the new ring while another has not updated yet. State two bugs that can occur and one safe transition approach.

**Question 10.** If the text `é` can be represented as one precomposed code point or as `e` plus a combining mark, what happens if two clients hash raw bytes? What should the key contract specify?

**Question 11.** One key receives 60% of all requests while key counts across machines are fairly even. Will increasing vnodes reliably solve this? Suggest other measures.

**Question 12.** Why does consistent hashing **not imply** strong data consistency? Once two replicas are selected, what problems still need solving?

### Answer Hints

1. The modulus denominator changes, shifting many indices. From `N = 5` to `6` with uniform hashes, the fraction **keeping the same index** is `1 / 6` (~16.7%); the rest move.
2. `0→A`, `10→A`, `26→B`, `40→B`, `58→C`, `88→A`. Take the first token ≥ key coordinate, wrapping around to A when needed.
3. Interval `(40, 60]` shifts from C to D. Position `58: C→D`; `68: C→C`, unchanged.
4. Removing B shifts `(10, 40]` to **C** when only A and C remain. If D = 60 existed, B's immediate successor is **D**, so that range moves to D.
5. Expected `K / (N + 1) = 1,000,000 / 20 = 50,000` keys change primary. Not exact byte volume: key sizes, replica transfers, and protocol overhead all vary.
6. Gaps between random tokens vary in length. Vnodes aggregate many small arcs to reduce skew and approximate weights; they do not fix hot keys or guarantee exact splits.
7. Multiple vnodes can sit on one machine: three tokens do not equal three independent failure domains. You must pick three **distinct physical machines**, if available.
8. Hashing the key is O(L); binary search across V tokens is O(log V), so `owner` is O(L + log V). `add_node` in the code rebuilds and sorts **all** V tokens in O(V log V), whereas incremental structures differ.
9. Stale/missing reads because the new machine lacks data yet, or split writes under two views. Use explicit membership versioning, pre-copying, dual-write/forwarding coordination, or cutover after reconciliation.
10. Differing input bytes produce differing hashes, routing the same logical entity to different owners. Specify Unicode normalization (e.g., NFC) and shared UTF-8 encoding before hashing.
11. No. A hot key still hits a single primary regardless of vnode count. Consider caching, read replicas, load splitting, hot-key sharding, or custom application handling.
12. Mapping stability does not replicate, synchronize, or ensure linearizable reads. You still need read/write rules, quorums or consistency protocols, failure detection, and replica recovery.

## Summary

**Consistent hashing** places **keys and node tokens onto the same numeric hash ring**, picking the **first token clockwise** as primary owner. When adding or removing a node, typically only key ranges adjacent to affected tokens change owners, rather than remapping most keys as in `hash(key) % node_count`.

In a uniform-placement model with `N` nodes, adding a new node moves roughly `1 / (N + 1)` of keys **in expectation** in primary ownership. **Virtual nodes** smooth distribution skew and support weights, yet do not fix hot keys on their own.

Finally, **a stable mapping is not a complete distributed system**: data still must be migrated, replicas synchronized, routers kept on matching membership views, and node crashes handled. Evaluate **token lookup complexity, metadata memory, bytes transferred, and availability/consistency constraints** when choosing a key-partitioning strategy.
