# Combining a Hash Table with a Doubly Linked List to Build an LRU Cache

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we choose data structures based on invariants, required operations, and time and memory costs. In the **Selection and Design** chapter, an LRU (*Least Recently Used*) cache is a classic example of combining two data structures to achieve behavior that either structure alone struggles to provide efficiently.

An LRU cache holds up to a configured maximum number of entries. When an entry must be added and the cache is full, it evicts the **least recently accessed** entry. To both look up entries quickly by key and identify the oldest entry quickly, we combine:

- **Hash Table (HashMap):** maps keys to nodes holding entries, supporting O(1) average lookup.
- **Doubly Linked List:** maintains recency order, allowing a node to be moved to the front or removed from any position in O(1) once a reference to that node is held.

## 1. What Problem Does LRU Solve?

Suppose an application can keep only three entries in cache. Entries are accessed in the order:

`A, B, C, A, D`

After accessing A, B, and C, the list is full. Accessing A again makes A the most recently used entry. When D is added, B is the least recently accessed entry and is evicted.

An LRU cache is useful when recently used items are likely to be used again in the near future. Some applications include:

- Caching query results or data read from devices.
- Caching pages, images, or objects in servers.
- Caching parsed or compiled structures.
- Caching data in applications whose hot working set is smaller than the full dataset.

LRU is a replacement policy based on **access recency**. It does not predict the future precisely and does not guarantee keeping the exact set of items used next. If a workload has cyclic patterns or sequential scans over a large set, LRU may evict useful entries only to reload them shortly afterward.

## 2. Why Combine Two Structures?

Using only a doubly linked list allows maintaining newest-to-oldest order and removing the tail node in O(1). However, finding an arbitrary key requires traversing the list, costing O(n).

Using only a hash table finds entries by key quickly, yet a hash table does not maintain access order. When the cache is full, you cannot identify the least recently used entry without storing additional ordering metadata.

Combining the two structures satisfies both requirements:

| Requirement | Responsible Structure | Operation |
|---|---|---|
| Locate node by key | HashMap | O(1) average lookup |
| Move newly accessed node to front | Doubly linked list | Unlink and relink node in O(1) |
| Identify oldest entry | Doubly linked list | Node immediately before the tail sentinel |
| Remove evicted entry from cache | Doubly linked list and HashMap | Unlink node, delete mapping |
| Update value of existing key | HashMap and corresponding node | Update value, move to front |

The hash table stores direct references to nodes in the list. Thus we do not have to locate a node by scanning the list.

## 3. Invariants of an LRU Cache

We adopt the convention that the list is ordered from **most recently used (MRU)** at the front to **least recently used (LRU)** at the back.

Two sentinel nodes `head` and `tail` can be used:

~~~text
head <-> [MRU] <-> [entry] <-> [entry] <-> [LRU] <-> tail
           ^
           |
      most recent

HashMap:
key A -> node A
key B -> node B
key C -> node C
~~~

`head` and `tail` store no actual data. They keep operations at both ends of the list uniform, avoiding special-case branches for an empty list or a single-node list.

A correct implementation must maintain the following invariants:

1. Every key currently in the cache maps to exactly one data node in the list.
2. Every data node in the list has exactly one corresponding entry in the hash map.
3. The number of data nodes in the list equals the number of elements in the HashMap.
4. The node immediately after `head` is MRU; the node immediately before `tail` is LRU.
5. For every data node x, both links must remain consistent: `x.prev.next == x` and `x.next.prev == x`.
6. The item count does not exceed maximum capacity after a `put` operation completes.

The first and second invariants ensure the two structures never drift apart. The fourth invariant ensures the right item is always selected for eviction.

## 4. Core Operations

### Retrieving an Entry (`get`)

When `get(key)` is called:

1. Look up `key` in the HashMap.
2. If absent, return a not-found result.
3. If present, retrieve the corresponding node.
4. Unlink the node from its current position in the list.
5. Insert the node immediately after `head`, marking it as MRU.
6. Return the node's value.

Because the HashMap holds a direct reference to the node, the lookup step needs no list traversal. Unlinking and relinking update only a few pointers.

### Adding or Updating an Entry (`put`)

When `put(key, value)` is called:

- If the key already exists, update the node's value and move that node to the front of the list.
- If the key does not exist, create a new node, add the mapping to the HashMap, and insert the node at the front of the list.
- If the item count exceeds capacity, take the node immediately before `tail`, unlink it from the list, and remove its key from the HashMap.

An important point: updating an existing key's value is generally also counted as a use, so that entry becomes MRU.

### Removing an Entry (`remove`)

Look up the node by key in the HashMap. If found, remove the mapping, unlink the node from the list, and return the value. If not found, return a not-found result.

### Identifying the Evicted Entry

No list scan is needed. The node `tail.prev` is always LRU as long as the ordering invariant holds. Unlinking this node and deleting its mapping completes eviction in O(1) structural operations.

## 5. Step-by-Step Example

Suppose capacity equals 3. The list is written from MRU to LRU:

| Operation | Order After Operation | Evicted Entry |
|---|---|---|
| `put(A)` | A | — |
| `put(B)` | B, A | — |
| `put(C)` | C, B, A | — |
| `get(A)` | A, C, B | — |
| `put(D)` | D, A, C | B |
| `get(C)` | C, D, A | — |
| `put(E)` | E, C, D | A |

After `get(A)`, A moves from the back to the front. Hence when D is added, B becomes the oldest entry and is evicted. Next, accessing C makes C MRU; adding E evicts A.

This example shows that access order updates on both `get` and `put`. Failing to update order on a successful read would break the LRU policy.

## 6. Java Implementation

The code below uses a `HashMap` and a self-managed doubly linked list. Two sentinels eliminate special-case branches when adding or removing nodes.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class LruCache<K, V> {
    private static final class Node<K, V> {
        final K key;
        V value;
        Node<K, V> prev;
        Node<K, V> next;

        Node(K key, V value) {
            this.key = key;
            this.value = value;
        }
    }

    private final int capacity;
    private final Map<K, Node<K, V>> index = new HashMap<>();

    private final Node<K, V> head = new Node<>(null, null);
    private final Node<K, V> tail = new Node<>(null, null);

    public LruCache(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "capacity must be positive"
            );
        }

        this.capacity = capacity;
        head.next = tail;
        tail.prev = head;
    }

    public synchronized V get(K key) {
        Objects.requireNonNull(key, "key");

        Node<K, V> node = index.get(key);
        if (node == null) {
            return null;
        }

        moveToFront(node);
        return node.value;
    }

    public synchronized void put(K key, V value) {
        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(value, "value");

        Node<K, V> existing = index.get(key);

        if (existing != null) {
            existing.value = value;
            moveToFront(existing);
            return;
        }

        Node<K, V> node = new Node<>(key, value);
        index.put(key, node);
        insertAfterHead(node);

        if (index.size() > capacity) {
            Node<K, V> leastRecent = tail.prev;
            unlink(leastRecent);
            index.remove(leastRecent.key);
        }
    }

    public synchronized V remove(K key) {
        Objects.requireNonNull(key, "key");

        Node<K, V> node = index.remove(key);
        if (node == null) {
            return null;
        }

        unlink(node);
        return node.value;
    }

    public synchronized int size() {
        return index.size();
    }

    private void moveToFront(Node<K, V> node) {
        unlink(node);
        insertAfterHead(node);
    }

    private void insertAfterHead(Node<K, V> node) {
        node.prev = head;
        node.next = head.next;

        head.next.prev = node;
        head.next = node;
    }

    private void unlink(Node<K, V> node) {
        node.prev.next = node.next;
        node.next.prev = node.prev;

        node.prev = null;
        node.next = null;
    }
}
~~~

This implementation rejects `null` keys and values. Thus `get` and `remove` return `null` when a key is not found without ambiguity against a validly stored `null` value.

Usage example:

~~~java
LruCache<Integer, String> cache = new LruCache<>(3);

cache.put(1, "A");
cache.put(2, "B");
cache.put(3, "C");

System.out.println(cache.get(1)); // A

cache.put(4, "D");                 // evicts key 2

System.out.println(cache.get(2)); // null
System.out.println(cache.get(3)); // C
System.out.println(cache.size()); // 3
~~~

After fetching key 1, the order is `1, 3, 2`. Adding key 4 changes the order to `4, 1, 3`; key 2 is evicted.

Public methods in the example are marked `synchronized` to protect all operations on the HashMap and list under a single lock. This is a straightforward version prioritizing correctness and readability. Concurrency is discussed further in Section 10.

## 7. Complexity Analysis

Let C be the maximum capacity of the cache and n the current number of entries, where n does not exceed C.

| Operation | HashMap | Doubly Linked List | Typical Total Cost |
|---|---:|---:|---:|
| `get(key)` | O(1) average | O(1) | O(1) average |
| `put(key, value)` for new key | O(1) average, amortized on resize | O(1) | O(1) average/amortized |
| `put` for existing key | O(1) average | O(1) | O(1) average |
| `remove(key)` | O(1) average | O(1) | O(1) average |
| Evict LRU entry | O(1) average | O(1) | O(1) average |
| Memory | O(C) mappings | O(C) nodes and links | O(C) |

Understand precisely what O(1) means here:

- Doubly linked list operations are O(1) because we already hold a reference to the node; we do not scan to find it.
- HashMap has O(1) expected/average lookup time with an appropriate hash distribution. An insertion may trigger a resize; the cost is typically amortized over many insertions.
- Do not interpret O(1) average as an O(1) guarantee in every worst case. Hash collisions or implementation details can increase cost.

Each entry needs an entry in the HashMap and a list node with two link references. Therefore, LRU uses more memory than a simple array or a plain key–value hash table. The extra cost buys the ability to locate and evict entries under LRU without scanning the entire cache.

## 8. Common Implementation Mistakes

**Updating only the HashMap and forgetting the list.** When removing or replacing an entry, modifying only one structure causes them to fall out of sync. An orphaned node may linger in the list while absent from the map, or the map may point to an unlinked node.

**Handling `get` without updating order.** A successful read must move the node to the front. Otherwise, heavily accessed entries can still be treated as LRU.

**Failing to move an existing entry to the front on `put`.** If `put` updates an old key while leaving its position unchanged, recency tracking becomes inconsistent between reads and writes.

**Evicting from the wrong end of the list.** If the front is MRU and the back is LRU, the node to evict is `tail.prev`, not `head.next`.

**Forgetting to update both link directions.** In a doubly linked list, unlinking a node must connect `prev` and `next` in both directions. Updating only `next` or only `prev` breaks forward or backward traversal.

**Failing to handle an existing key.** If a new node is created for an already present key, the HashMap may point to the new node while the old node remains in the list. This creates duplicates and violates the one-key–one-node invariant.

**Not defining a policy for capacity 0.** A cache of capacity 0 cannot hold any entries. The implementation must decide clearly: reject non-positive capacities, or accept capacity 0 and ignore all inserts. The example above rejects non-positive capacities to keep invariants simple.

**Using keys with mutable hash or equality.** Keys stored in a HashMap must keep consistent `hashCode()` and `equals()` results while inside the map. If fields used in hashing mutate, lookups or deletions may fail to find stored entries.

**Exposing external references to internal nodes.** Do not expose list nodes or links publicly. If external code modifies links directly, the cache cannot guarantee its invariants.

## 9. Using LinkedHashMap Instead of Custom Implementation

In Java, `LinkedHashMap` already combines a hash table with an ordered doubly linked list. When `accessOrder` is enabled, the order reflects most recent access. You can build a concise LRU cache by overriding `removeEldestEntry`:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class SimpleLruCache<K, V>
        extends LinkedHashMap<K, V> {

    private final int capacity;

    public SimpleLruCache(int capacity) {
        super(Math.max(1, capacity), 0.75f, true);

        if (capacity <= 0) {
            throw new IllegalArgumentException(
                "capacity must be positive"
            );
        }

        this.capacity = capacity;
    }

    @Override
    protected boolean removeEldestEntry(
            Map.Entry<K, V> eldest) {
        return size() > capacity;
    }
}
~~~

The `true` argument in the constructor requests access-order maintenance. When `get` or an appropriate access operation is called, the entry moves to the end according to `LinkedHashMap`'s internal convention. `removeEldestEntry` returns `true` when size exceeds capacity, causing the eldest entry to be evicted.

This approach suits typical Java applications because the standard library handles linking and hash table details. Implementing it yourself remains useful when you need to:

- Learn how two data structures coordinate.
- Customize metadata storage or hit/miss statistics.
- Adjust ordering update rules.
- Integrate with external storage, item weights, or custom eviction policies.

`LinkedHashMap` is not automatically thread-safe either. Under multi-threaded access, proper synchronization around operations is required; with access-order enabled, even `get` mutates internal ordering.

## 10. Concurrent Access and Atomicity

An LRU operation comprises multiple interrelated steps. For instance, `get` both queries the HashMap and unlinks/relinks a node in the list. `put` may insert into the map, link into the list, and evict an old entry.

If two threads execute these steps simultaneously without synchronization, interleaving can corrupt the structure:

- Two threads simultaneously move a node to the front, overwriting each other's links.
- One thread evicts the LRU node while another thread updates that very node.
- The map deletes a key while its node remains in the list.
- Size exceeds capacity because two concurrent inserts both observe the old state.

Therefore, a simple approach is using **one shared lock** enclosing all operations that may mutate the map or list. In the Java example, `synchronized` on public methods shares the same object monitor. This makes each `get`, `put`, and `remove` atomic relative to other methods on the same cache.

Using `ConcurrentHashMap` solely for the map is insufficient. The doubly linked list still needs consistent updates, and LRU order is global shared state. Without coordinating both parts under the same locking protocol, the two structures can still drift apart.

A single global lock can become a contention point under high thread counts. High-performance caches may use sharding, approximate policies, per-thread buffers, or specialized concurrent structures. However, sharding typically alters semantics: each shard maintains its own LRU order, so the evicted item is not necessarily the globally least recently used item across the entire cache.

## 11. When Is LRU a Good Fit?

LRU fits when:

- The cache has an explicit capacity limit.
- Recent access is a useful signal for future re-access likelihood.
- Fast key lookups and fast eviction are required.
- Access frequency is high enough that cache hits offset metadata memory.
- The cost of updating order on every successful access is acceptable.

LRU can perform poorly on workloads doing sequential scans over a dataset larger than the cache. Each new entry can push out a useful entry even though it will soon be needed again. In such cases, consider alternative policies:

| Policy | Based On | When It May Fit |
|---|---|---|
| FIFO | Insertion order | Simple rule desired, no updates on reads |
| LRU | Most recent access time | Temporal locality exists |
| LFU | Access frequency | A stable subset of items is used frequently over long periods |
| Random replacement | Random choice | Minimal metadata desired and probabilistic behavior acceptable |
| Segmented / protected-region LRU | Combines recency and frequency or a protected region | Reduce the impact of scans or one-off transient accesses |

There is no universally best replacement policy for all data. Measure hit rate, miss rate, reload latency, write count, and metadata memory on realistic workloads.

## 12. Checking Invariants After Each Operation

When implementing LRU yourself, you can write an internal check helper for development or tests:

1. `head.next.prev` must be `head`, and `tail.prev.next` must be `tail`.
2. Traversing from `head.next` to `tail` encounters no cycles outside the two sentinels.
3. Every real node has `prev.next` and `next.prev` pointing back to itself.
4. The counted number of real nodes equals `index.size()`.
5. For every real node, `index.get(node.key)` returns that exact node.
6. No two real nodes share the same key.
7. Node count never exceeds `capacity` after any public operation.

Important test cases:

- Insert exactly up to capacity, then insert one more item.
- Fetch front, middle, and back items to verify MRU/LRU ordering.
- Update an existing key and verify it moves to the front.
- Remove an existing key and a non-existent key.
- Re-insert a key that was just evicted.
- Test capacity equal to 1.
- Test null keys or values according to the chosen policy.
- Run many interleaved `get`, `put`, and `remove` operations and check invariants after every step.

You can compare outputs against a simple reference model built on a linear list. The reference model may be O(n) slow, yet it is easy to understand and valuable for verifying eviction order across random operation sequences.

## Conclusion

An LRU cache combines a HashMap and a doubly linked list to solve two tasks: finding items quickly by key and maintaining access order to evict the oldest item. The HashMap points directly to nodes, while the doubly linked list moves a node to the front or unlinks the back node in O(1). Thus `get`, `put`, and `remove` run in O(1) expected/average cost with O(C) memory for capacity C. When implementing it, the most critical concerns are keeping the two structures synchronized and clearly specifying policies for updates, capacity, keys, and concurrent access.
