# How HashMap Handles Key Collisions in Modern JDK Implementations

## 1. Objectives and Scope

`HashMap<K,V>` in `java.util` is the hash-table implementation of the `Map<K,V>` interface: given a **key**, the program looks up a **value**. When keys distribute fairly evenly across buckets, basic operations such as `put` and `get` typically run in roughly **O(1)** average time. However, hash tables cannot completely avoid **collisions**, and collision handling is a central part of `HashMap` design.

In modern OpenJDK, a bucket can use a **linked list of nodes (list bin)** or a **red-black tree (tree bin)** when the number of colliding elements is large enough and the table is wide enough. When the table grows, nodes are **redistributed into new buckets**. These are implementation details that improve performance in many scenarios; applications must still rely on the **public contract** of `Map`/`HashMap` rather than depending on internal structures.

This lesson helps you answer:

1. How do `hashCode()` collisions and **bucket** collisions differ?
2. How does HashMap select a bucket and check `equals()` when inserting, looking up, updating, or removing a key?
3. Why does the OpenJDK implementation have **list bins**, **tree bins**, the `8`, `6`, `64` thresholds, and the `resize` step?
4. Why do red-black trees improve many cases yet **do not** turn every poorly hashed key into an absolute O(log n) guarantee?
5. How should you design `equals`/`hashCode`, immutable keys, capacity/load factor, and concurrency?
6. How do you properly test correctness when many keys deliberately share the same hash, without relying on reflection into JDK internals?

**Version and commitment level:** Examples are designed for **Java 17+**. The sections on treeification thresholds and bucket index formulas are verified against **OpenJDK JDK 25u** source code; these are **details of one implementation** that may change across JDKs, vendors, or future revisions. Public `Map`/`HashMap` rules—such as unique keys by `equals`, `null` support, unspecified iteration order, and non-thread-safety—remain the current public contract.

## 2. From `hashCode()` to Bucket: Understanding Two Kinds of Collisions

Two objects can be involved in collisions in two ways:

- **Hash collision:** `a.hashCode() == b.hashCode()` even though `!a.equals(b)`. Since `hashCode()` returns an `int` while the key space can be far larger, unique hashes for every possible key cannot be guaranteed.
- **Bucket collision:** after bit-mixing and table index calculation, **two different hash codes** can still map to the same bucket because the number of buckets is finite.

A hash collision guarantees two keys land in the same bucket in an implementation that indexes buckets by hash; however, a bucket collision does not necessarily mean the keys share the same `hashCode()`.

### 2.1. Bucket Index Expression in OpenJDK JDK 25u

The source uses a simple bit-mixing technique (an equivalent illustration, not a public API):

```java
int h = key.hashCode();
int spread = h ^ (h >>> 16);
int index = (capacity - 1) & spread;
```

For a `null` key, this implementation uses an internal hash of `0`. Once allocated, `capacity` is the bucket array length and is a power of two. The `& (capacity - 1)` operation selects the corresponding low bits to compute the table index.

**Why `h ^ (h >>> 16)`?** Some key types vary primarily in the upper bits of `hashCode`. If only the lower bits are masked on a short array, keys easily cluster into the same bucket. Mixing part of the high bits into the low bits distributes them better at minimal cost, though it **cannot fix** a `hashCode()` that always returns a constant.

Example with two distinct hashes: `1` and `17`.

```text
capacity = 16:
    (16-1) & spread(1)  = 1
    (16-1) & spread(17) = 1
    => Two different hashes, yet the same bucket index 1.

capacity = 32:
    (32-1) & spread(1)  = 1
    (32-1) & spread(17) = 17
    => When the table is wider, they go into two different buckets.
```

These results hold for the **presented internal formula**, not a public `HashMap.bucketIndex()` method applications can call. Do not write business logic depending on bucket indices, as the public API does not promise the formula will remain unchanged forever.

### 2.2. A Collision Does Not Mean Two Keys Are Equal

For example, `Alice` and `Bob` happening to have the same `hashCode()` are still **two distinct keys** if `equals` returns `false`. HashMap must preserve **both mappings**.

Conversely, if you create a distinct object for which `equals` considers it equal to an existing key, `put` **replaces the old value** instead of adding a new mapping. Equal `hashCode` alone is **not enough** to treat two keys as duplicates.

## 3. Nodes in a Bucket and Basic Collision Handling

A conceptual diagram:

```text
Table with multiple buckets:
index 0    -> null
index 1    -> Node(key=A, value=...) -> Node(key=B, value=...) -> null
index 2    -> null
index 3    -> Node(key=C, value=...) -> null
...        -> ...

In the example, A and B land in the same bucket, yet A does not equal B.
```

In OpenJDK JDK 25u, a regular node holds fields corresponding to: **mixed hash**, **key**, **value**, and **next**. These specific fields are internal implementation details; application code only sees `Map.Entry<K,V>` via the API.

### 3.1. `put(key, value)` When the Bucket Already Has Elements

General flow:

1. Compute the internal hash for the key and determine the bucket index.
2. If the bucket is empty, create a new mapping.
3. If the bucket has nodes, check whether an existing key has a matching hash and is **equal according to `equals`**.
4. If an equivalent key is found, update its value and return the **previous value**; `size()` does not increase.
5. If no equal key exists, add a new node to the bucket's structure (list or tree).
6. After adding a new mapping, update `size` and `resize` if needed per the table threshold.

**There is no rule that "two keys with the same hash cause one key to overwrite the other".** Overwriting is based on **key equality**, not hash alone.

### 3.2. `get(key)` When a Bucket Has Multiple Mappings

General flow:

1. Use the hash to locate the bucket.
2. Search for a mapping whose key is equivalent under `equals` within that bucket.
3. For a list bin, traverse the necessary nodes; for a tree bin, the implementation can use tree search rules.
4. Return `value` if a mapping exists, or `null` if none exists (and if the stored value itself is null, `get` also returns null).

`HashMap` **allows null values**, so `map.get(k) == null` is not enough to conclude `k` is absent. When you need to distinguish, use `map.containsKey(k)`.

### 3.3. `remove(key)` Under Collisions

`remove` locates the bucket by hash, finds the **equivalent key**, and removes only that one mapping. Other keys that merely happen to sit in the same bucket remain intact. Therefore, collision testing must cover **insertion, lookup, update, and removal**, not just checking size immediately after insertion.

## 4. The `equals` / `hashCode` Contract Determines Correctness

Java specifies several vital relationships:

- If `a.equals(b) == true`, then **`a.hashCode() == b.hashCode()`**.
- The converse **is false**: equal hashes do not force two keys to be `equals`.
- `equals` must obey reflexivity, symmetry, transitivity, consistency, and null handling per contract.
- `hashCode` must remain consistent as long as information used in equality comparisons does not change.
- Whenever you override `equals` to define business identity, **override `hashCode` correspondingly**.

A good key example is an immutable record holding an ID:

```java
record UserKey(long id) {}
```

In Java 17+, records automatically generate `equals` and `hashCode` from their components. If two `UserKey(42)` instances are constructed in different places, they are treated as the same key because they are equal by value.

**Note on records:** "records are immutable" only holds at the level of **component references** (shallow); if a component is an array or mutable object, you must still design immutability and `equals`/`hashCode` semantics properly. Arrays default to reference equality rather than content equality; do not put a mutable array as a key assuming a record handles deep equality automatically.

### 4.1. Mutable Keys Are a Very Dangerous Bug

Suppose a key has a mutable `id` and `hashCode` depends on `id`:

```java
final class MutableKey {
    int id;
    MutableKey(int id) { this.id = id; }
    @Override public int hashCode() { return Integer.hashCode(id); }
    @Override public boolean equals(Object obj) {
        return obj instanceof MutableKey other && id == other.id;
    }
}
```

This is an **illustrative anti-pattern class**; it is not a recommended key design.

If you call `map.put(key, value)` and then change `key.id`, the key may become unfindable in its old bucket because the lookup hash differs from the insertion hash. Even passing the original key object itself cannot rescue this inconsistency. Per the `Map` contract, behavior is unspecified if a key is mutated in a way that affects `equals` while inside the map.

**How to fix:** choose immutable keys that stay stable for the entire lifetime of the mapping; avoid using mutable fields as key identity components.

### 4.2. What Role Does `Comparable` Play?

In OpenJDK's tree bins, when disambiguating nodes with identical hashes, the implementation **may** leverage the natural order of `Comparable` keys of compatible types. This helps guide tree searches in many situations.

If you implement `Comparable<K>` for a key, make `compareTo(a,b) == 0` consistent with `equals(a,b)` when possible. Do not implement `compareTo` solely to influence HashMap internals; design natural ordering to match business semantics first.

**Important:** A key does not need to implement `Comparable` to be used in a `HashMap`. Having `Comparable` helps optimize search paths in some collision cases, yet `HashMap` still relies on `equals` to confirm actual key equality.

## 5. List Bins and Tree Bins in Modern OpenJDK

### 5.1. Why Are List Bins Insufficient Under Heavy Collisions?

When many keys land in the same bucket, a linked list must inspect many nodes to find an element. If a bucket has `k` elements, searching near the end of the list can take **O(k)** steps, especially when hashes and equals do not spread well.

A `HashMap` may have a modest total number of mappings yet **one overly crowded bucket**. Looking only at `map.size()` does not reveal bucket distribution.

To reduce cost on crowded buckets, OpenJDK JDK 25u uses **TreeNode** and converts a bucket from a list to a **red-black tree** structure when conditions are met. A self-balancing tree supports faster search guidance when keys can be usefully ordered.

### 5.2. Notable Constants — Yet They Are Implementation Details

In **OpenJDK JDK 25u**'s `HashMap.java` source code:

| Internal Constant | Value in Reference Source | Role |
| --- | --- | --- |
| `TREEIFY_THRESHOLD` | `8` | Internal threshold related to converting an overly long list bin into a tree bin |
| `UNTREEIFY_THRESHOLD` | `6` | Threshold used when converting a tree bin back into a list in certain cases, especially splitting on resize |
| `MIN_TREEIFY_CAPACITY` | `64` | Table must have at least 64 buckets before treeifying; if smaller, the process can prefer resizing |

**Do not misinterpret "8 elements immediately guarantees a tree".** In the standard insertion path `putVal` of the referenced source, `treeifyBin` is invoked when adding a new node grows an existing 8-node list bin to **9 nodes**, and still depends on capacity and code path. When capacity is below `64`, `treeifyBin` prefers **resizing the table** rather than immediately converting to a tree bin. Therefore, never use `map.size() == 8` or `== 9` to assert that a map is internally using trees.

**`UNTREEIFY_THRESHOLD = 6` also does not mean removing down to 6 elements immediately forces a tree bin back into a list.** Reversion depends on implementation paths, including splitting tree bins during resize or post-removal structure; do not treat these numbers as API guarantees.

These constants **do not appear as public constants on `HashMap`** for users to rely on. They can differ across JDK versions or vendors. The durable knowledge is: **collisions preserve exact semantics; buckets may change internal structure for performance without altering `Map` results**.

### 5.3. Why Is a Red-Black Tree Not an Absolute O(log n) Promise?

A red-black tree keeps its height balanced relative to the number of nodes. However, in the case where **all keys have identical hashes and cannot be meaningfully ordered to guide search**, confirming `equals` for a lookup key may still require inspecting multiple nodes/subtrees.

Consequently:

- For well-distributed keys, `get`/`put` achieve expected average performance near **O(1)**.
- For a list bin of `k` nodes, lookup can be **O(k)**.
- For a tree bin, lookup can approach **O(log k)** tree behavior when sufficient ordering/disambiguation exists, yet **does not promise O(log k) in all cases of non-Comparable keys sharing the same hash**.
- Extremely poor hashes still increase `equals` calls, tree construction, memory usage, and resizing overhead; treeification does not replace good hash design.

Practical conclusion: **prioritize a well-distributed `hashCode`**. Tree bins are a defensive mitigation, not a license to write `hashCode() { return 1; }` in real applications.

## 6. Resize, Load Factor, and Bucket Redistribution

`HashMap` has two parameters affecting distribution and cost:

- **Capacity:** current number of buckets, not `size()`. `size()` is the number of mappings.
- **Load factor:** target load ratio used to decide when to grow capacity.

In OpenJDK JDK 25u defaults:

- Default initial capacity upon allocation is **16 buckets**.
- Default load factor is **0.75**.
- When the corresponding threshold is exceeded, the table is usually **doubled** (within supported limits).

With capacity = 16 and load factor = 0.75, the typical threshold is 12; adding the 13th mapping usually triggers a resize. Do not conflate the total-mapping resize threshold with the per-bucket treeify threshold **at one bucket**. They are **two separate mechanisms**.

### 6.1. During Resize, Keys in the Same Bucket Can Split

OpenJDK uses power-of-two table sizes. When capacity grows from `oldCap` to `2 * oldCap`, nodes from an old bucket at index `j` can either:

- **Stay** at index `j` if the bit corresponding to `oldCap` in the hash is unset.
- **Move** to `j + oldCap` if that bit is set.

Diagram:

```text
capacity = 16:
    hash 1  -> bucket 1
    hash 17 -> bucket 1  (bucket collision)

capacity = 32:
    hash 1  -> bucket 1
    hash 17 -> bucket 17 (no longer a bucket collision)
```

Thus **resizing sometimes reduces bucket collisions**, even without changing a key's `hashCode()`. However, if every key returns the **exact same hash**, resizing alone cannot separate them by hash bits.

**Technical detail:** OpenJDK 25u source can redistribute nodes using their stored internal hashes via bit tests **without necessarily calling `key.hashCode()` again** for every key on every resize. API docs often describe this process broadly as "rehash". Do not read that term as a guarantee on how many times `hashCode` is invoked on keys.

### 6.2. How Should You Choose Initial Capacity?

If you anticipate storing many mappings, choosing an appropriate capacity helps reduce resizes. Example:

```java
Map<String, Integer> counts = new HashMap<>(128, 0.75f);
```

This is an illustrative snippet requiring `import java.util.*`. The constructor takes initial capacity (target bucket count), **not the number of mappings guaranteed without resizing**. Newer JDKs provide `HashMap.newHashMap(expectedNumberOfMappings)` to express expected mappings directly; do not use it in code that must compile for Java 17 since that method was introduced in a later version.

Overly high capacity wastes memory and slows down iterating `HashMap` because empty buckets must be scanned. Per Oracle docs, iterating collection views takes time proportional to **capacity + size**. Do not pick a huge capacity merely hoping to prevent collisions; balance it against mapping count and hash distribution.

**Do not tweak load factor** as a way to "fix" a poor hash function. When keys keep producing the same hash, a lower load factor and extra resizes still fail to solve the root cause. The default load factor `0.75` is usually appropriate unless benchmark data and memory constraints indicate otherwise.

## 7. Complete Java 17+ Example: Deliberate Collisions, Correct Results

The goal of this example is verifying HashMap's **public contract**, without using reflection to poke at `table`, `TreeNode`, or internal bucket counts. To intentionally cause collisions, the `CollisionKey` record returns a constant `hashCode`. **This is a synthetic test key, strictly not a real-world key design recommendation.**

Create file **`HashCollisionDemo.java`**:

```java
import java.util.*;
import java.util.stream.*;

public class HashCollisionDemo {
    // Test-only: every key intentionally returns the same hashCode().
    record CollisionKey(int id) implements Comparable<CollisionKey> {
        @Override
        public int hashCode() {
            return 7;
        }

        @Override
        public int compareTo(CollisionKey other) {
            return Integer.compare(this.id, other.id);
        }
        // equals() is generated by the record from id.
    }

    static void require(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    // Models OpenJDK 25u's spread/index formula;
    // this is NOT a public HashMap API.
    static int bucketFor(int hashCode, int capacity) {
        int spread = hashCode ^ (hashCode >>> 16);
        return (capacity - 1) & spread;
    }

    public static void main(String[] args) {
        System.out.println("bucketAt16=" +
                bucketFor(1, 16) + "/" + bucketFor(17, 16));
        System.out.println("bucketAt32=" +
                bucketFor(1, 32) + "/" + bucketFor(17, 32));

        Map<CollisionKey, String> map = new HashMap<>(64, 0.75f);
        for (int i = 0; i < 20; i++) {
            map.put(new CollisionKey(i), "v" + i);
        }

        require(map.size() == 20, "collision keys preserved");
        System.out.println("collidingKeys=" + map.size());
        System.out.println("getFreshEquivalentKey=" +
                map.get(new CollisionKey(19)));

        // New key object, yet equals by id is true -> overwrites.
        System.out.println("replacePrevious=" +
                map.put(new CollisionKey(3), "updated"));
        System.out.println("sizeAfterReplace=" + map.size());
        System.out.println("updatedValue=" +
                map.get(new CollisionKey(3)));

        // Removes one key; other keys in the bucket remain retrievable.
        System.out.println("removedValue=" +
                map.remove(new CollisionKey(10)));
        System.out.println("sizeAfterRemove=" + map.size());

        boolean complete = IntStream.range(0, 20)
                .filter(i -> i != 10)
                .allMatch(i -> map.get(new CollisionKey(i)) != null);
        require(complete && !map.containsKey(new CollisionKey(10)),
                "remaining keys");
        System.out.println("allRemainingFound=" + complete);

        // HashMap allows one null key and null values.
        Map<String, Integer> nullable = new HashMap<>();
        nullable.put(null, 5);
        nullable.put("known", null);
        System.out.println("nullKeyValue=" + nullable.get(null));
        System.out.println("containsNullValueKey=" +
                nullable.containsKey("known"));
        System.out.println("missingLookup=" + nullable.get("absent"));

        // Test many collisions without relying on TreeNode details.
        Map<CollisionKey, Integer> many = new HashMap<>(64);
        for (int i = 0; i < 1000; i++) {
            many.put(new CollisionKey(i), i);
        }
        for (int i = 0; i < 1000; i++) {
            require(Objects.equals(
                    many.get(new CollisionKey(i)), i),
                    "stress " + i);
        }
        System.out.println("manyCollisionLookups=PASS");
        System.out.println("ALL TESTS PASSED");
    }
}
```

Run with JDK 17 or newer:

```bash
javac HashCollisionDemo.java
java HashCollisionDemo
```

**Exact stdout:**

```text
bucketAt16=1/1
bucketAt32=1/17
collidingKeys=20
getFreshEquivalentKey=v19
replacePrevious=v3
sizeAfterReplace=20
updatedValue=updated
removedValue=v10
sizeAfterRemove=19
allRemainingFound=true
nullKeyValue=5
containsNullValueKey=true
missingLookup=null
manyCollisionLookups=PASS
ALL TESTS PASSED
```

### 7.1. Explaining the Mechanism Through Output

- `bucketAt16=1/1` and `bucketAt32=1/17` are computed via the **OpenJDK 25u formula model**, illustrating that two different hashes can share a bucket at a small capacity and separate on resize.
- `CollisionKey` is a record with `equals` by `id` and a fixed `hashCode` of `7`. With 20 distinct `id` values, all share the same hash yet are **20 unequal keys**, so `size()==20`.
- `getFreshEquivalentKey=v19` proves lookup using `new CollisionKey(19)` still finds the mapping, even though it is not the old object by `==`.
- `replacePrevious=v3` proves `put` locates the equivalent key and returns the previous value; `sizeAfterReplace=20` because updating does not increase mapping count.
- `removedValue=v10` and `sizeAfterRemove=19` prove `remove` deletes only one key; the remaining keys are still retrievable.
- `nullKeyValue=5` confirms HashMap permits one null key. `containsNullValueKey=true` confirms `"known"` exists even though its value is null.
- `missingLookup=null` shows `containsKey` is needed when distinguishing an absent key from a key mapped to null.
- `manyCollisionLookups=PASS` confirms a thousand colliding keys are preserved and retrieved via equivalent keys. This is a **correctness** test under collisions, not a benchmark and **not direct confirmation** of whether the internals are currently a list or a tree.

### 7.2. Why Was `Comparable` Added to the Test Key?

`CollisionKey implements Comparable<CollisionKey>` with `compareTo` based on `id`. This provides an ordering consistent with the record's `equals`, allowing OpenJDK to use a useful search path when a tree bin is active. However:

- Application code must still be correct on any contract-compliant `Map`, with or without tree bins.
- Never design `compareTo` to contradict `equals` to "force" HashMap internals to behave a certain way.
- A non-Comparable key is completely valid; keys do not need to be Comparable to work in `HashMap`.

### 7.3. Why Not Print `TreeNode` Types Directly?

The `table` field and internal node classes are **private/package-private details**, not application APIs. Reflecting into `java.base/java.util` can be blocked by module encapsulation, requires module-opening flags, and couples tests to a specific JDK version.

In educational examples, we **read JDK source to understand implementations** and **test public APIs to verify semantics**. If you need internal diagnostics for a specific JVM, use dedicated diagnostic tools or JDK sources separately; never make reflection on `HashMap.table` a prerequisite for application correctness.

## 8. What Happens with `null` and Keys Whose Hash Is 0?

`HashMap` allows **one mapping with a null key** and multiple non-null keys. In OpenJDK 25u, `hash(null)` returns 0, so the null key routes to bucket 0; however, **bucket 0 is not reserved exclusively for null** — other keys whose mixed hash gives index 0 can also reside there.

When searching a bucket, proper key comparison distinguishes the null key from non-null keys. Thus:

```java
Map<String, Integer> m = new HashMap<>();
m.put(null, 5);
m.put("known", null);

boolean hasNullKey = m.containsKey(null);     // true
boolean hasKnownKey = m.containsKey("known"); // true
Integer absent = m.get("missing");           // null
Integer existingNull = m.get("known");       // null
```

Both `absent` and `existingNull` have the value `null`, yet they represent **different** mapping states. Use `containsKey` when checking presence. Pay attention to methods like `computeIfAbsent` or `putIfAbsent`, which have specific API semantics for keys mapped to null; do not equate null with "never existed" across your entire data design.

**Comparison with `ConcurrentHashMap`:** `ConcurrentHashMap` **does not** allow null keys or null values. It also has its own hash spreading, collision management, and concurrency mechanisms; do not mechanically transfer `HashMap` internal details to `ConcurrentHashMap`.

## 9. HashMap Does Not Guarantee Order and Is Not Safe Under Concurrent Updates

### 9.1. Iteration Order Is Not Guaranteed

Even when an implementation uses lists or trees and sometimes appears to iterate in insertion order, **`HashMap` does not guarantee insertion order**. After insertions, removals, or resizes, the order of `keySet()`, `values()`, and `entrySet()` can change.

- Need insertion order: consider `LinkedHashMap`.
- Need comparator order: consider `TreeMap`.
- Only need key-to-value lookup and order does not matter: `HashMap` is usually suitable.

Do not write unit tests like `map.keySet().toString().equals("[a, b, c]")` when the actual object is a `HashMap` and order is unspecified. In the complete example, printed outputs are numbers, booleans, and values looked up by key—**never Map iteration order**.

### 9.2. Do Not Update HashMap from Multiple Threads Without Coordination

`HashMap` **is not a concurrent map**. When multiple threads access it and at least one thread structurally modifies it without proper synchronization, results can be wrong or fail to behave as the application expects. Tree bins and resizing **do not make HashMap thread-safe**.

Depending on requirements:

- Sharing a read-only map after safe initialization: ensure **safe publication** and do not mutate structure or values without synchronization.
- Multiple threads updating concurrently: consider `ConcurrentHashMap` or an appropriate synchronization mechanism.
- Wrapping with `Collections.synchronizedMap` when a synchronized map is needed, while following its documentation and synchronizing during traversal.

HashMap's iterators are **best-effort fail-fast**. `ConcurrentModificationException` helps catch some unintended structural changes, **is not guaranteed to catch all data races**, and must not be used as a thread-coordination technique.

## 10. Common Misconceptions When Explaining Collisions

| Misconception | Why It Is Wrong | Correct Understanding |
| --- | --- | --- |
| "Two keys with the same hash cause the second to overwrite the first" | `hashCode` only locates candidates | `equals` is required to decide key equivalence |
| "HashMap has no collisions because hashes are mixed" | You cannot map an infinite key space into finite buckets collision-free | Mixing only improves distribution |
| "Bucket collision means `hashCode()` matched" | Bucket index masks by capacity | Two different hashes can map to the same bucket |
| "Having 8 keys in the Map means a tree is used" | Threshold applies to **a single bin** and depends on capacity/insertion path | Consult `TREEIFY_THRESHOLD`/`MIN_TREEIFY_CAPACITY` in the specific source |
| "Removing down to 6 nodes always converts back to a list immediately" | Untreeify path depends on removal/resize | `UNTREEIFY_THRESHOLD` is not an immediate conversion guarantee |
| "Tree bins guarantee O(log n) for all lookups" | Equal-hash keys without useful ordering may require inspecting multiple branches | Performance optimizations do not replace a good hash |
| "Resizing fixes a constant hash function" | Every key still shares the exact same hash bits | You must fix the hash/key design |
| "Capacity == size()" | One is bucket count, the other is mapping count | Distinguish them when analyzing load factor |
| "Records always produce deeply immutable keys" | Components can be mutable objects or arrays | Choose stable components and proper value semantics |
| "`get(k)==null` means the key is absent" | HashMap allows null values | Use `containsKey(k)` to check existence |
| "HashMap is ordered because list bins append at the tail" | Internal bin structure is not API order | Use LinkedHashMap/TreeMap when order is required |
| "HashMap is thread-safe because it has trees" | Trees address intra-bucket search, not data races | Choose a thread-safe structure when needed |

## 11. Essential Collision Testing Process

Do not merely test a couple of keys that happen to collide. Test intentionally to separate contracts:

| Scenario | Correct Expectation | Bugs Commonly Exposed |
| --- | --- | --- |
| Multiple unequal keys with equal `hashCode` | Each key keeps an independent mapping | Equating hash with equals |
| Two instances equal under `equals` | `put` updates without increasing size | Relying on `==` reference equality |
| Updating one key | Only that key's value changes | Updating the wrong node in a bin |
| Removing one key | That key disappears; remaining keys are still retrievable | Broken link removal |
| Null key, null value | Behavior matches HashMap contract | Confusing get-null with absent key |
| Hashes 1 and 17 | Same bucket at capacity 16, different buckets at 32 under the examined formula | Misunderstanding masking/capacity |
| Many inserts crossing resize/treeify thresholds | All mappings remain accurate | Lost/duplicate entries during redistribution |
| Mutable key mutated | Flagged as bad design, not treating post-mutation `get` as a contract | Ignoring hash/equals stability conditions |
| Normally distributed hashes | Results match an independent oracle | Blaming business logic bugs on collisions |
| Concurrent map updates | Run only with valid synchronization or a concurrent map | Confusing data races with hash bugs |

**Independent oracle:** For keys numbered `0..999`, after `put(new CollisionKey(i), i)`, `get(new CollisionKey(i)) == i` must hold for every `i`. That is what the sample program checks. Comparing against another `HashMap` could hide test bugs; verifying expected values per key directly is clearer.

**Do not guess internals from a single timing run:** A very fast 20-key test does not prove a tree bin is used. A slow 1000-key test does not prove treeification failed. JVM warmup, JIT, key distribution, operation mix, and GC pauses all affect timing. If you want to benchmark, use a proper Java benchmarking tool like JMH with warmup, multiple iterations, and realistic workloads; rely only on measured data for optimization.

### Testing Broken `equals`/`hashCode`

A classic bug is overriding `equals` while keeping `Object`'s default reference-based `hashCode`. When two objects are `equals` yet return different hashes, they can land in different buckets and break Map expectations.

Do not design tests expecting "HashMap must rescue every contract-violating key". HashMap has the right to rely on lawful `hashCode` and `equals`. Test **the key class itself**: if `a.equals(b)` then assert `a.hashCode()==b.hashCode()`; if an object serves as a long-lived key, its identity portion must stay stable throughout its lifetime in the map.

## 12. Guidelines for Real Applications Today

### 12.1. Design Keys Before Tuning Capacity

A good `hashCode` should:

- Depend on the fields `equals` uses to identify the object.
- Distribute reasonably evenly across real data, never returning a constant.
- Remain stable while the object is used as a key.
- Be cheap enough relative to map usage cost.

Java's `Objects.hash(...)` or `record` can provide concise implementations in many cases, though neither guarantees a perfect hash. For large composite keys, consider allocation and hashing cost and measure on real data. Never depend on JVM runs having the same map iteration order.

### 12.2. Large Known Key Counts

If `n` mappings are expected, a constructor with sufficient initial capacity avoids several resizes, though it must not be excessive and waste memory. The default load factor is usually fine. Newer JDK factories for expected size express intent more clearly, yet you must check the project's minimum Java version.

### 12.3. Keys from External or Untrusted Sources

If user-supplied input can deliberately induce heavy collisions, do not treat treeification as absolute protection against all resource-exhaustion attacks. Combine size limits, validation, rate limiting, and application-appropriate safeguards; always keep key `hashCode`/`equals` execution cost in mind.

### 12.4. Choosing the Right Structure for Other Needs

| Requirement | Usually Suitable Structure | Caveat |
| --- | --- | --- |
| Key → value lookup, no order needed, single-threaded or externally synchronized | `HashMap` | Hash/equals must be stable |
| Need to preserve insertion order | `LinkedHashMap` | Do not use HashMap and expect order |
| Need keys in sorted order | `TreeMap` | Comparator/Comparable governs key equality in tree maps |
| Concurrent updates from multiple threads | `ConcurrentHashMap` | Disallows null keys/values; different contract |
| Just need a small unmodifiable map | `Map.of(...)` / `Map.copyOf(...)` | Disallows null; no insertion order guarantee |

These are architectural choices and do **not** mean these classes handle collisions the same way. Specifically, `TreeMap` is a key-sorted tree across the entire map, whereas **HashMap's tree bin is purely an internal structure of a single bucket**.

## 13. Self-Practice and Answers

**Question 1.** Two keys return `hashCode()==7` yet `equals` returns `false`. Does calling `put` for both produce two mappings?

**Answer:** Yes. Equal hashes do **not** mean the same key.

**Question 2.** Two keys are distinct objects by `==` yet have equal `equals` and `hashCode`. Does calling `put` for the second key increase `size`?

**Answer:** No. The value of the existing mapping is updated.

**Question 3.** Under OpenJDK 25u's bucket formula, where do hashes `1` and `17` land at capacities `16` and `32`?

**Answer:** Capacity 16: both at index 1. Capacity 32: indices 1 and 17.

**Question 4.** Does `TREEIFY_THRESHOLD=8` mean `HashMap.size()==8` definitely contains a tree?

**Answer:** No. The threshold applies per bucket, not total size; it also depends on capacity, insertion path, and implementation details.

**Question 5.** Does increasing capacity separate keys whose **`hashCode` is all 7**?

**Answer:** No, because all still share identical hashes. Increasing capacity can separate **different** hashes that previously only happened to share a bucket.

**Question 6.** If a map has `put("A", null)`, both `get("A")` and `get("B")` return null; how do you know only `"A"` exists?

**Answer:** Use `containsKey("A")` and `containsKey("B")`.

**Question 7.** When a key can alter fields affecting `equals`/`hashCode` after insertion, can lookups remain contractually guaranteed?

**Answer:** No. Keys need stable identifying information.

**Question 8.** When a bucket becomes a red-black tree, does iterating the entire HashMap become sorted order?

**Answer:** No. Tree bins are a single-bucket detail; HashMap still does not guarantee iteration order.

**Question 9.** Can multiple threads concurrently `put` into a HashMap without synchronization now that tree bins exist?

**Answer:** No. Tree bins do not provide thread safety.

**Question 10.** For non-Comparable keys sharing the same hash, is `get` always guaranteed to be O(log n) in every situation?

**Answer:** No. The tree mechanism can reduce cost in many cases, yet finding the exact key may require checking multiple branches, and the public contract does not guarantee a fixed worst-case per-query complexity.

## 14. Production Readiness Checklist

- [ ] Keys fully obey the `equals`/`hashCode` contract.
- [ ] Key identity fields do not mutate while the key resides in the map.
- [ ] Whether `null` keys/values are allowed is defined; `get()==null` is not used to infer a missing mapping.
- [ ] Code does not rely on `HashMap` insertion order.
- [ ] Capacity/load factor are tuned only with an understanding of expected mapping counts and memory cost.
- [ ] Code does not depend on `TREEIFY_THRESHOLD`/`MIN_TREEIFY_CAPACITY` as fixed public APIs.
- [ ] Hash collisions vs. bucket collisions are understood, and resizing does not fix constant hash functions.
- [ ] Tests cover insert/read/update/remove across many colliding keys, including lookups with fresh `equals`-equivalent key instances.
- [ ] If multiple threads access and mutate, proper synchronization/`ConcurrentHashMap` is chosen.
- [ ] Avoid reflection depending on `HashMap.table` or `TreeNode` in production logic.
- [ ] When performance claims are needed, measure with benchmarks and real data; never assume absolute O(log n) merely from tree bins.

## Official References and Current Source Code

1. [Oracle Java SE 25 — HashMap<K,V>: public behavior, capacity, load factor, concurrency, and order](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html)
2. [Oracle Java SE 25 — Map<K,V>: key contracts and impact of mutating keys](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html)
3. [OpenJDK JDK 25u — java.util.HashMap.java: hash(), putVal(), treeifyBin(), resize(), and treeification constants](https://github.com/openjdk/jdk25u/blob/master/src/java.base/share/classes/java/util/HashMap.java)
4. [Oracle Java SE 25 — Object.hashCode() / equals()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Object.html)
5. [Oracle Java SE 25 — ConcurrentHashMap (to distinguish concurrency requirements)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)

**Remember:** HashMap's true contract lies in storing, finding, and updating mappings by equivalent keys. List bins, tree bins, size thresholds, and resizing mechanics are performance optimizations of the referenced implementation, not details to hardcode into applications.
