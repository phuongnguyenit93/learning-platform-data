# Hash Tables, Sets, and Maps for Lookup

In algorithmic problems, many steps take the form **"have we seen this value before?"**, **"what data corresponds to this key?"**, or **"how many times does this value appear?"**. Scanning the entire dataset linearly on every query quickly becomes expensive. A **hash table** organizes entries by key so lookups, insertions, and deletions are usually fast. Two common abstractions built on top of it are **sets** and **maps**.

It is crucial to understand the boundaries accurately: a hash table typically achieves **average/expected `O(1)`** key operations when hashing behaves well; it does not guarantee `O(1)` on every individual operation, and standard hash tables do not keep keys in sorted order.

## 1. Distinguishing hash tables, sets, and maps

| Concept | How is data stored? | Typical query |
| --- | --- | --- |
| **Hash table** | Uses the key's hash value to locate where an entry may reside. | Is key `k` in the table? |
| **Set** | Stores **distinct** elements according to equality. | Has value `x` appeared yet? |
| **Map** | Stores **key → value** pairs, each key unique. | What value is associated with key `k`? |

Set and map are **abstract data models / behavioral contracts**; a hash table is one **implementation technique**. In Java 17+, `HashSet` implements `Set` and `HashMap` implements `Map` via hashing. In contrast, `TreeSet` and `TreeMap` implement sets/maps using comparison order, so not every set/map is a hash table.

For example: checking whether a transaction ID has been processed fits `Set<String>`; counting transactions per account fits `Map<String, Integer>`; looking up product names by ID fits `Map<ProductId, Product>`.

## 2. How does a hash table turn a key into a lookup slot?

Imagine a table composed of multiple storage slots called **buckets**. When inserting an entry with key `k`:

1. Compute a **hash value** from the key.
2. Use the hash value to pick a bucket or candidate slot.
3. If another entry already occupies that slot, resolve the **collision**.
4. During lookup, recompute the hash and compare candidate keys using **logical equality**, not hash equality alone.

Illustrative example with positive integer keys, five buckets, and a simple formula `bucket = key MOD 5`:

| Key | Illustrative bucket |
| ---: | ---: |
| 12 | 2 |
| 7 | 2 |
| 18 | 3 |

Keys `12` and `7` are **distinct yet map to the same bucket 2**. That is a collision, not a reason to treat the two keys as equal. The formula above is only a conceptual illustration and does not claim Java `HashMap` uses that exact formula for all key types.

Two collision-resolution families are commonly taught:

- **Separate chaining:** each bucket can hold multiple entries; lookups compare keys within that bucket.
- **Open addressing:** if a slot is occupied, the algorithm probes other slots in the table according to a probing sequence.

These are two families of hashing techniques. The `HashMap` API exposes key-based mapping behavior; bucket internals are implementation details and must not be relied upon for ordering or per-operation time guarantees.

### Load factor and table resizing

With `n` entries and `m` buckets, the **load factor** in the basic model is `α = n/m`. As many entries crowd into few buckets, lookups may have to inspect more keys. An implementation can allocate a larger table and redistribute entries once a threshold is crossed.

A single **resize/rehash** can take `O(n)` time because many entries are reprocessed. Saying "insertion is `O(1)` on average" normally refers to **amortized** cost over a sequence of insertions, assuming good hash distribution and proper table management.

## 3. Sets: unique data and membership testing

Core operations of `Set<T>` in Java:

| Operation | Behavior |
| --- | --- |
| `add(x)` | Adds an element equivalent to `x` if absent; returns `true` if the set changed. |
| `contains(x)` | Checks whether an element equivalent to `x` exists. |
| `remove(x)` | Removes the element equivalent to `x` if present. |
| `size()` | Returns the number of distinct elements stored. |

Suppose we receive the codes `[A, B, A, C, B]` in sequence. After adding all of them to a set, the number of distinct elements is **3**; the set does not record that `A` and `B` appeared twice. If counts are required, use a counter or map.

Pseudocode to count distinct values:

```text
ALGORITHM DISTINCT_COUNT(A)
    seen <- empty hash set
    FOR EACH x IN A DO
        INSERT x INTO seen
    END FOR
    RETURN SIZE(seen)
END ALGORITHM
```

**Invariant:** after scanning the first `i` elements of `A`, `seen` contains the exact set of distinct values seen so far. Hence after the final element, `SIZE(seen)` is the answer. The loop is finite so it terminates; an empty array returns `0`.

With well-distributed hashes, each insert/check is typically `O(1)`, so expected time complexity is **`O(n)`**, and auxiliary space is **`O(u)`** where `u` is the number of distinct values (`u ≤ n`).

**Do not rely on `HashSet` iteration order.** If insertion order is required, use `LinkedHashSet`; if sorted order is required, consider `TreeSet`.

## 4. Maps: keys associated with data

A `Map<K, V>` stores each key at most once, while multiple keys may map to the same value. Common operations:

| Method | Effect | Important note |
| --- | --- | --- |
| `put(k, v)` | Sets or replaces the value for key `k`. | If the key exists, the old value is overwritten; the map never holds duplicate keys. |
| `get(k)` | Retrieves the value at `k`. | A `null` return may mean the key is absent or its mapped value is `null`. |
| `containsKey(k)` | Checks whether a mapping exists for key `k`. | Use when distinguishing an absent key from a `null` value. |
| `getOrDefault(k, d)` | Current value, or `d` if key is absent. | If the key exists with a `null` value, it may still return `null`. |
| `remove(k)` | Deletes key and its associated value if present. | Does not affect other keys. |
| `merge(k, 1, Integer::sum)` | Inserts or increments an integer counter. | Convenient for frequency maps with non-`null` values. |

For example, given words `[java, db, java, api, db, java]`, a frequency map produces `java → 3`, `db → 2`, `api → 1`. A set would only retain the three distinct words.

Remember that `HashMap` **makes no guarantees about iteration order over keys or key–value entries**. If insertion order is needed, consider `LinkedHashMap`; if sorted key order is needed, consider `TreeMap`.

## 5. Complete Java 17+ example: detecting new values and counting frequencies

Create file `HashLookupDemo.java`:

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class HashLookupDemo {
    public static void main(String[] args) {
        String[] topics = {"java", "db", "java", "api", "db", "java"};

        Set<String> seen = new HashSet<>();
        Map<String, Integer> counts = new HashMap<>();

        for (String topic : topics) {
            boolean firstTime = seen.add(topic);
            counts.merge(topic, 1, Integer::sum);

            if (firstTime) {
                System.out.println("new=" + topic);
            }
        }

        System.out.println("unique=" + seen.size());
        System.out.println("hasJava=" + seen.contains("java"));
        System.out.println("java=" + counts.get("java"));
        System.out.println("api=" + counts.getOrDefault("api", 0));
        System.out.println("kotlin=" + counts.getOrDefault("kotlin", 0));

        System.out.println("replaced=" + counts.put("db", 10));
        System.out.println("dbNow=" + counts.get("db"));
    }
}
```

Compile and run:

```bash
javac HashLookupDemo.java
java HashLookupDemo
```

Exact output:

```text
new=java
new=db
new=api
unique=3
hasJava=true
java=3
api=1
kotlin=0
replaced=2
dbNow=10
```

Why the output is deterministic despite using `HashSet`: the program prints `new=...` **while iterating over the input array**, not while iterating over the set. `seen.add(topic)` returns `true` only on the first encounter. `counts.merge(topic, 1, Integer::sum)` initializes the count to `1` if absent, or increments it by `1` if present. `put("db", 10)` returns the previous value `2` and updates the value to `10` without creating a fourth key.

Variables are declared with `Set` and `Map` to reflect the abstract interfaces; the runtime instances are `HashSet` and `HashMap`. `System.out.println` is solely for observing output while the structures organize data internally.

## 6. Valid keys must maintain stable equality contracts

For Java objects used as keys:

1. If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` is mandatory.
2. The converse is not required: two unequal objects may share the same `hashCode`.
3. While an object is stored in a hash table as a key, do not mutate fields that affect `equals` or `hashCode`.
4. The `==` operator tests whether two references point to the exact same object; `equals` can define content-based equality.

A Java `record` is a convenient way to create composite keys when its components are suitable. Create file `RecordKeyDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;

public class RecordKeyDemo {
    record LessonKey(String subject, int number) {}

    public static void main(String[] args) {
        Map<LessonKey, String> titles = new HashMap<>();
        titles.put(new LessonKey("CS", 7), "Hash Table");

        System.out.println(titles.get(new LessonKey("CS", 7)));
        System.out.println(titles.containsKey(new LessonKey("CS", 8)));
    }
}
```

Run:

```bash
javac RecordKeyDemo.java
java RecordKeyDemo
```

Output:

```text
Hash Table
false
```

The two `new LessonKey("CS", 7)` expressions instantiate two distinct objects, yet `record` automatically generates `equals` and `hashCode` from its components, so `HashMap` recognizes them as equivalent. The example uses `String` and `int`, whose contents are immutable. Be careful: a `record` **does not enforce deep immutability** if a component is an array or a mutable object.

A custom class can break if it defines `equals` using `id` while computing `hashCode` from another field, or if `id` is mutated after insertion. This is a **key contract violation**, not random misbehavior of the hash table.

## 7. Classic problem: finding two numbers with a given sum (Two Sum)

**Input:** integer array `A`, integer `target`. **Output:** a pair of distinct indices `i < j` such that `A[i] + A[j] = target`, or `NOT_FOUND` if none exists. The pseudocode uses mathematical integers; when translating to Java `int`, guard against overflow in `target - A[i]` if inputs can reach type limits—for instance, by using `long` for intermediate arithmetic and map keys.

Checking every pair takes `O(n²)` time. Using a `value → previous index` map lets us check for the complement on the fly:

```text
ALGORITHM TWO_SUM(A, target)
    seenAt <- empty hash map

    FOR i FROM 0 TO LENGTH(A) - 1 DO
        needed <- target - A[i]

        IF CONTAINS_KEY(seenAt, needed) THEN
            RETURN (seenAt[needed], i)
        END IF

        IF NOT CONTAINS_KEY(seenAt, A[i]) THEN
            seenAt[A[i]] <- i
        END IF
    END FOR

    RETURN NOT_FOUND
END ALGORITHM
```

**Invariant:** before iteration `i`, every index stored in the map is strictly less than `i`, and the keys are values already seen in the prefix of the array. Thus finding `needed` always produces a pair `(p, i)` with `p < i`, never reusing the same element twice. To preserve this invariant, you must **check before inserting the current element**.

With `A = [3, 2, 4]`, `target = 6`: step `0` stores `3 → 0`, step `1` stores `2 → 1`, step `2` needs `2` and returns `(1, 2)`. With `A = [3, 3]`, `target = 6`, it returns `(0, 1)`; equal values still occupy distinct indices. With `A = [5]`, it returns `NOT_FOUND`.

If the loop finishes without a match, no valid pair exists because every element was checked against all preceding values via the map. The loop is finite and terminates. Time is **expected `O(n)`** via average `O(1)` hash lookups; auxiliary space is **`O(n)`** when many values are distinct. Adversarial collisions can degrade runtime.

## 8. Complexity and structure selection

| Structure | Typical lookup cost | Key characteristics |
| --- | --- | --- |
| Unsorted array | `O(n)` worst-case | Minimal auxiliary overhead, suited for tiny datasets. |
| Sorted array + binary search | `O(log n)` | No hashing needed; order-preserving insertion can be `O(n)`. |
| `HashSet`/`HashMap` | Average/expected `O(1)` | Key-based lookup; no ordering guarantees. |
| `LinkedHashSet`/`LinkedHashMap` | Similar hash lookup under normal conditions | Preserves insertion order during iteration. |
| `TreeSet`/`TreeMap` | `O(log n)` for primary operations | Supports key ordering and range queries. |

Hash tables trade **memory for lookup speed**. In models keeping bucket count proportional to entry count, space is typically `O(n)`, covering entries and management structures. Hash computation, key equality checks, collisions, and resizing all affect real-world cost; average performance should not be mistaken for a per-operation guarantee.

Choose `HashMap` when key lookups dominate and order is irrelevant; choose `TreeMap` when you need sorted key iteration, predecessor/successor lookups, or range queries; choose an array/list when the dataset is tiny with few queries so auxiliary structure overhead is unjustified.

Standard `HashMap` is unsafe for concurrent updates from multiple threads without synchronization. If concurrent access is required, use proper synchronization or a structure like `ConcurrentHashMap`, and understand its concurrency semantics.

## 9. Common pitfalls

- **Assuming a hash is a unique identifier:** two distinct keys can share the same hash; equality must be verified with `equals`.
- **Overriding `equals` without a matching `hashCode`:** the hash table may fail to locate equivalent keys.
- **Mutating key contents after insertion:** if hash or equality changes, the entry can become unreachable via normal lookups.
- **Iterating `HashSet`/`HashMap` assuming deterministic order:** no ordering is guaranteed; pick an ordered structure when order matters.
- **Confusing `get(k) == null` with an absent key:** `HashMap` permits `null` values; use `containsKey` when distinguishing absence from `null`.
- **Using `Set` to count occurrences:** sets store distinct elements only; a map is required to attach counters to keys.
- **Assuming `put` always increases map size:** when the key already exists, `put` only replaces the value.
- **Claiming every hash operation is strictly `O(1)`:** collisions, resizing, and hash/equality computation can slow individual operations.
- **In Two Sum, inserting before checking the complement:** risks matching an element against its own index.
- **Ignoring empty inputs or missing keys:** specifications must define clear behavior for these cases.

## 10. Self-check exercises

**Exercise 1.** Add `["a", "b", "a", "c"]` to a `HashSet<String>`. What is the final size? **Answer:** `3`, because `"a"` is stored only once.

**Exercise 2.** A map contains `"x" → 2`. After `put("x", 5)`, how many keys are in the map? **Answer:** still one key; the new value is `5`, and `put` returns `2`.

**Exercise 3.** Must two distinct objects with the same `hashCode` be treated as equal? **Answer:** no. `equals` must still be checked; this is a valid collision.

**Exercise 4.** Given `A = [4, 4]`, `target = 8`, what does Two Sum return? **Answer:** `(0, 1)`, because index `0` was stored before index `1` is processed.

**Exercise 5.** Why can a single `put` call occasionally take `O(n)`? **Answer:** the table may need to resize and rehash many entries; `O(1)` refers to average/amortized cost.

**Exercise 6.** `get("k")` returns `null` while `containsKey("k")` returns `true`—is this contradictory? **Answer:** no; in `HashMap`, key `"k"` can exist mapped to `null`.

**Exercise 7.** You need to print all keys in ascending order. Choose `HashMap` or `TreeMap`? **Answer:** `TreeMap` if key order is a direct requirement; `HashMap` does not guarantee iteration order.

## 11. Workflow for applying to new problems

First identify the **lookup type**: do you only need existence (yes/no), or an associated value or frequency? Next check **key equality contracts and stability**, ordering requirements, missing-key behavior, and memory budgets. Then select the set/map abstraction and hashing or ordered implementation. Finally, test on empty inputs, duplicates, misses, conceptual key collisions, large datasets, and arithmetic edge cases in the algorithm.

**Takeaway:** a hash table is a supporting lookup tool, not an automatic guarantee of algorithmic correctness. Using it effectively requires clarity on output specifications, key equality, update ordering, average-case costs, and edge cases.
