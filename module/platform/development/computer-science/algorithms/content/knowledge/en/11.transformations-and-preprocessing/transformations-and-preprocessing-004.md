# Hash-Based Indexing to Reduce Repeated Lookups

**Hash-based indexing** is a **preprocessing** technique that transforms a dataset into a structure mapping a **lookup key** to the positions or group of records carrying that key. Instead of rescanning the entire dataset for every question, the program answers by looking up the key in a **hash table** (typically `HashMap` in Java), and then processes only the relevant records.

This is a deliberate trade-off: **pay an upfront index-building cost and use extra memory to reduce the time of many subsequent queries**. With \(n\) records, \(q\) queries, and constant expected-time hashing, linear scanning takes roughly \(O(qn)\), whereas building the index once and looking up keys can take roughly \(O(n+q+\sum t_j)\), where \(t_j\) is the number of results that the \(j\)-th query must actually return.

The key point is not merely using `HashMap`. You must determine **what the key is**, **how many records correspond to one key**, **whether the index stores IDs, indices, or records**, **whether the data changes after indexing**, and **when the preprocessing cost actually pays off**.

## 1. The Problem Before Indexing

Suppose we have a chronological list of event logs, each record containing:

- **userId**: user identifier, used as the lookup key.
- **action**: the action that occurred.

Sample data:

| Position in list | userId | action |
|---:|---|---|
| 0 | u-10 | login |
| 1 | u-20 | view |
| 2 | u-10 | purchase |
| 3 | u-30 | logout |
| 4 | u-20 | purchase |

Question: **"Find all events for `userId = u-10`."**

The simplest way is to scan from start to finish, compare `userId` on every row, and collect matching records. The result is the two records at positions **0 and 2**, in their exact source order:

~~~text
[u-10:login, u-10:purchase]
~~~

One scan inspects all \(n\) records, i.e., \(O(n)\) key checks. If there are \(q\) independent queries that each restart scanning the list from the beginning, the search work can grow to **\(O(qn)\)**. For instance, with a million records and tens of thousands of repeated `userId` queries, scanning from the start on every query repeats the exact same comparisons over and over.

**However, not every problem needs an index.** If the data is very small, there is only a single query, or all records must be read regardless of key, a single scan can be simpler and faster than allocating a `HashMap`.

## 2. What Does an Index Actually Store?

A hash index uses the idea:

\[
index[key] \longrightarrow \text{information helping locate the result}.
\]

Depending on the query contract, the stored value can be:

| Query requirement | Index form | Memory / meaning |
|---|---|---|
| Check whether a key exists | `HashSet<Key>` | Each distinct key appears once |
| One key maps to exactly one record | `HashMap<Key, Record>` | Key maps directly to the record |
| One key has multiple records | `HashMap<Key, List<Record>>` | Stores all records carrying the key |
| Data resides in a fixed list | **`HashMap<Key, List<Integer>>`** | Stores **positions** in the source list |
| Count records per key | `HashMap<Key, Integer>` | Stores **frequency**, no need to retain individual records |
| Need sums/aggregates per key | `HashMap<Key, Aggregate>` | Precomputes appropriate statistics |

**You cannot arbitrarily use `Map<Key, Record>` if keys are not unique.** Each `put` with the same key usually replaces the previous value, losing earlier records. In our example, inserting `userId = u-10` events into a `Map<String, Event>` via consecutive `put` calls causes the `purchase` record to overwrite the `login` record. That index fails the "all events" requirement.

This lesson uses **`Map<String, List<Integer>>`**: the key is `userId`, and the value is the list of matching positions in the source table. This keeps the source data in one place; the index holds only positional references.

For the sample table, the resulting logical structure is:

~~~text
u-10 -> [0, 2]
u-20 -> [1, 4]
u-30 -> [3]
~~~

The iteration order of the three **keys** in a `HashMap` is not guaranteed. However, **the order of positions within each list** matches the source appearance order if the index is built by iterating from the first row to the last and appending each position to the end of its list.

## 3. From Linear Scans to One-Time Preprocessing

The procedure to build an index from a stable source list is:

1. Create an empty `HashMap` from key to list of indices.
2. Iterate sequentially over each record at position **i = 0..n-1**.
3. Extract `key` from the record.
4. If `key` is not yet in the `Map`, create an empty position list for `key`.
5. Append `i` to the **end** of `key`'s position list.
6. After finishing the pass, retain the `Map` to serve many queries.

Pseudocode:

~~~text
buildIndex(rows):
    index = empty HashMap
    for i = 0 .. n-1:
        key = rows[i].userId
        if key not in index:
            index[key] = empty list
        index[key].append(i)
    return index
~~~

In Java, the find-or-create group step can be shortened using **`computeIfAbsent`**:

~~~java
index.computeIfAbsent(key, ignored -> new ArrayList<>()).add(i);
~~~

That expression means: retrieve the list associated with `key`; if no value exists yet, create a new `ArrayList`; then add index `i` to the list. Because this example **never stores null values** in the `Map`, there is no ambiguity between an absent key and a key mapped to null.

**Important point about time:** `HashMap` has no magic that lets it "skip" the initial data. The build step still has to **read through all `n` records at least once**. The benefit comes from **not having to repeat that scan for every query**.

## 4. Tracing Index Construction

For the five records in Section 1, the group states after each step are:

| i | Key read | Group updated | Logical state after step |
|---:|---|---|---|
| 0 | u-10 | Create group u-10, add 0 | u-10 → [0] |
| 1 | u-20 | Create group u-20, add 1 | u-10 → [0]; u-20 → [1] |
| 2 | u-10 | Add 2 to existing group | u-10 → [0,2]; u-20 → [1] |
| 3 | u-30 | Create group u-30, add 3 | u-30 → [3] and previous groups |
| 4 | u-20 | Add 4 to existing group | u-10 → [0,2]; u-20 → [1,4]; u-30 → [3] |

After building the index, to find `userId` `u-10`:

1. Look up **`index.get("u-10")`** and obtain **`[0,2]`** (expected near-constant key lookup cost with a well-distributed hash table).
2. Read **`rows.get(0)`** and **`rows.get(2)`** to build the result.
3. Return the matching records.

For a nonexistent `userId` `u-99`, there is no need to scan any records; the `Map` indicates no group exists. The example contract returns an **empty list**, not `null`.

When returning **all** \(t\) matching records, even an indexed query must spend at least time proportional to **\(t\)** to read/construct/write those result records. Hence, the complexity of a query returning full records is typically **expected \(O(1+t)\)**, not always `O(1)`.

## 5. Invariant and Proof of Correctness

Assume the source list does not mutate after building the index. After processing the first `i` elements, the invariant is:

> For every key seen so far, `index[key]` contains **exactly and completely** the positions `j` in \([0,i)\) where `rows[j].userId` equals `key`, **in strictly ascending order of `j`**.

**Base case.** Before reading any element, the `Map` is empty. There are no valid indices in `[0,0)`, so the invariant holds.

**Inductive step.** Assume the invariant holds after `i` elements. When reading `rows[i]` with key `key`, the algorithm only appends position `i` to the end of `key`'s group (creating the group if needed). All other groups remain unchanged. Because `i` is a new position greater than all previously visited positions, `key`'s group stays sorted ascending by position and receives the exact element just read. No other record is added by mistake.

**Conclusion.** After `n` steps, for every key `key`, its index list contains **all and only those positions** whose key equals `key` across the entire source. Fetching `rows[position]` for each position in the list returns the exact full result, losing no matching records and introducing no mismatches.

This proof relies on **keys having consistent meaning**, **source records/positions not mutating after build**, and **each pass appending a position to the right group**. If any of those assumptions change, the index must be updated or rebuilt.

## 6. Why Does HashMap Speed Up Lookups?

A `HashMap` relies on a **hash function** that transforms a key into information used to select an appropriate storage region. When querying the same key, the structure uses the hash function and equality checks to find the corresponding entry instead of scanning every stored key.

Several concepts must be distinguished:

- **`hashCode`:** hash value provided by the key per Java's contract.
- **`equals`:** operation determining whether two keys are considered equal.
- **Bucket:** storage slot/group corresponding to the hash distribution; distinct keys can still land in the same bucket.
- **Collision:** two distinct keys sharing a hash or bucket; `HashMap` must resolve this internally, as distinct keys cannot be assumed to have distinct `hashCode`s.
- **Load factor and resize:** as elements grow, the table may expand/rehash. A single resize can be expensive, but over many insertions under good hashing assumptions, the amortized cost per insertion remains near constant.

With keys having well-distributed `hashCode`s, hashing/equality taking `O(1)`, key lookup in a hash table takes **expected `O(1)` time**. This is an expected/average bound under suitable assumptions, **not a hard `O(1)` worst-case guarantee for all keys and inputs**. Heavy collisions, expensive `hash`/`equals`, or adversarial input can degrade performance. Modern Java `HashMap` mitigates heavy collisions (e.g., converting certain buckets to tree structures), yet constant worst-case time should never be assumed unconditionally.

**Crucial Java key contract:** if **`x.equals(y)`** returns `true`, then **`x.hashCode()`** must equal **`y.hashCode()`**. Violating this may prevent `HashMap` from finding an equal key. For `String` keys, Java implements `equals`/`hashCode` appropriately; for custom keys, implement them consistently. Fields used in `equals`/`hashCode` **must not be mutated while the object serves as a key in the `Map`**.

## 7. Java 17+: From Repeated Scans to a Key → Position Index

The complete program demonstrates a list of **`Event(userId, action)`**. `buildIndex` scans the source once, storing a `Map` from `userId` to **positions**. `findByScan` scans the source per query. `findByIndex` reads only the position list for the requested key and fetches the corresponding records.

Create **`HashIndexDemo.java`**:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class HashIndexDemo {
    record Event(String userId, String action) {}

    static Map<String, List<Integer>> buildIndex(List<Event> rows) {
        Objects.requireNonNull(rows, "rows");
        Map<String, List<Integer>> index = new HashMap<>();

        for (int i = 0; i < rows.size(); i++) {
            Event row = Objects.requireNonNull(rows.get(i), "row");
            String key = Objects.requireNonNull(row.userId(), "userId");
            index.computeIfAbsent(key, ignored -> new ArrayList<>()).add(i);
        }
        return index;
    }

    static List<Event> findByScan(List<Event> rows, String key) {
        Objects.requireNonNull(rows, "rows");
        Objects.requireNonNull(key, "key");

        List<Event> found = new ArrayList<>();
        for (Event row : rows) {
            if (row.userId().equals(key)) {
                found.add(row);
            }
        }
        return found;
    }

    static List<Event> findByIndex(
        List<Event> rows,
        Map<String, List<Integer>> index,
        String key
    ) {
        Objects.requireNonNull(rows, "rows");
        Objects.requireNonNull(index, "index");
        Objects.requireNonNull(key, "key");

        List<Integer> positions = index.getOrDefault(key, List.of());
        List<Event> found = new ArrayList<>(positions.size());

        for (int position : positions) {
            found.add(rows.get(position));
        }
        return found;
    }

    public static void main(String[] args) {
        List<Event> rows = List.of(
            new Event("u-10", "login"),
            new Event("u-20", "view"),
            new Event("u-10", "purchase"),
            new Event("u-30", "logout"),
            new Event("u-20", "purchase")
        );

        Map<String, List<Integer>> index = buildIndex(rows);

        System.out.println("Rows: " + rows.size());
        System.out.println("Distinct keys: " + index.size());
        System.out.println("Positions u-10: " + index.get("u-10"));
        System.out.println("Scan u-10: " + findByScan(rows, "u-10"));
        System.out.println("Index u-10: " + findByIndex(rows, index, "u-10"));
        System.out.println("Index missing: " + findByIndex(rows, index, "u-99"));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac HashIndexDemo.java
java HashIndexDemo
~~~

**Exact stdout:**

~~~text
Rows: 5
Distinct keys: 3
Positions u-10: [0, 2]
Scan u-10: [Event[userId=u-10, action=login], Event[userId=u-10, action=purchase]]
Index u-10: [Event[userId=u-10, action=login], Event[userId=u-10, action=purchase]]
Index missing: []
~~~

**Explanation of code decisions:**

- **`record Event`** (Java 17) automatically generates `toString` in the format `Event[userId=..., action=...]`, which is why stdout looks as shown above.
- **`List.of`** creates an immutable input list disallowing add/remove/replace operations. `Event` is a record whose fields cannot be changed after creation; this helps keep the index from going stale in the example.
- **`computeIfAbsent`** creates an `ArrayList` only when `userId` does not yet have a group. Positions are appended in ascending `i` order, so results within a group retain source order.
- **`HashMap`** does not guarantee key iteration order. The code prints `index.size()` and `index.get("u-10")`, not the entire `Map`, so stdout does not depend on bucket ordering.
- **`getOrDefault(key, List.of())`** returns an empty list when the key is absent, matching the "not found → no records" contract.
- **`findByIndex`** creates a new `List<Event>` result. If a key has `t` positions, the query must access and add `t` records to the list; building the result costs `O(t)` beyond the key lookup.
- **`String userId`** is compared by content via `String`'s `equals`/`hashCode`. In the program, null keys are rejected during both indexing and querying. Since data is validated in `buildIndex`, `findByScan` can safely invoke `equals` on those records.
- Because the `Map`'s **`positions`** lists and source records are handled by reference, real systems should prevent callers from arbitrarily mutating index internals. The example keeps code concise to illustrate the algorithm; it is not a full immutable API for multithreaded environments.

## 8. Complexity Analysis and Benefits of Preprocessing

Let:

- **n:** number of original records.
- **m:** number of distinct keys; \(m\le n\) if `n>0`.
- **q:** number of key-lookup queries.
- **t_j:** number of records returned for the `j`-th query.

Assume the input is a `List` with **`O(1)` indexed access** (such as `ArrayList` or `List.of`), `hash`/`equals` on reasonably short keys takes `O(1)`, hash distribution is good, and appending to an `ArrayList` takes amortized `O(1)`.

| Approach | Upfront work | One query returning `t` records | Total for `q` queries |
|---|---:|---:|---:|
| **Rescan source** | `O(1)` auxiliary | `O(n+t)`, where scanning `n` usually dominates | \(O(qn+\sum t_j)\) |
| **Build hash index once** | Expected `O(n)` | **Expected `O(1+t)`** | **Expected \(O(n+q+\sum t_j)\)** |

In practice, scanning the source also builds a result list if required by the API, and an indexed query also reads the corresponding records. **Do not call a query returning `t` records `O(1)` when `t` is large.** Only fetching the **stored position list** from the `Map` is expected `O(1)`; returning the full data scales with output size.

**Memory:** The `Map` holds `m` keys and `m` position lists containing `n` positions in total when every record has one key. Hence the index occupies **`O(n+m) = O(n)`** storage units beyond the source list, excluding object overhead. If each key only needs a count or existence flag, an **`O(m)`** structure suffices instead of `n` positions. A query constructing a list of `t` records also allocates `O(t)` elements for the result.

**Java specifics:** `List<Integer>` stores boxed indices, `ArrayList` holds a backing reference array, and `HashMap` incurs bucket/node overhead. Byte footprints cannot be read straight from Big-O; benchmark heap usage when `n` and `m` are very large. If the source does not support `O(1)` `rows.get(i)` (e.g., `LinkedList`), storing **indices for random access** can negate the benefit; in that case, store record lists directly, convert the source to a random-access structure, or store offsets/IDs appropriately.

### When Does Index Construction Pay Off?

Approximate costs are:

\[
T_{\text{scan}} \approx q\cdot c_s n,\qquad
T_{\text{indexed}} \approx c_b n + q\cdot c_h + c_o\sum t_j,
\]

where coefficients \(c_s,c_b,c_h,c_o\) depend on hardware, data, hashing, CPU cache, and output construction. There is **no single fixed `q` threshold** valid for all problems.

- If `q` is small and `n` is small, scanning can be simpler.
- If `q` is large and queries repeatedly target the same key field, indexing usually pays off substantially.
- If one key matches nearly all `n` records, building/reading the result still takes nearly `O(n)` for that query: an index cannot eliminate output cost.
- If data mutates very frequently, maintaining the index can be costly or complicate correctness; factor update costs into the model.
- If RAM is constrained or the key space is huge, consider an appropriate storage structure, such as on-disk/database indexing rather than an in-heap `Map`.

## 9. Query Types and Choosing the Right Structure

**Exact key lookup (equality lookup).** A hash table fits well because queries rely on equality: `userId = "u-10"`. Lexicographic key order is unnecessary.

**Existence check.** If you only need to know whether `userId` has ever appeared, **`HashSet<String>`** is leaner than `Map<String, List<Integer>>`: no need to store positions.

**Occurrence counting.** Use `Map<String, Integer>` and increment counts. No individual records need to be returned, so extra memory scales only with the `m` distinct keys. Note counts may require `long` if totals exceed `int` range.

**Finding all occurrence positions.** Use `Map<String, List<Integer>>` as in the example. Appending positions in source order keeps each key's position list ascending.

**Retrieving records directly.** Use `Map<String, List<Event>>` if the source lacks fast random access or you want to decouple from positional indices. However, the original records still remain referenced; memory and object lifetimes vary accordingly.

**Range or order queries.** `HashMap` does not natively support ordered queries like "all `userId`s from `a` to `m`" or "next smallest key." If you need range queries, min/max keys, or ordered traversal, consider **`TreeMap`**, a sorted array + binary search, B-trees/databases, or another structure matching your data and update requirements.

**Multi-condition queries.** Indexing on `userId` narrows candidates before filtering `action`, yet it does not automatically answer "where `userId` is `u-10` and `action` is `purchase`" in `O(1)`. You can create composite keys `(userId,action)`, secondary indices, or precomputed aggregates if workloads require them; each extra index increases memory and maintenance overhead.

## 10. Keys, Canonicalization, and Data Normalization

An index is only correct if the program agrees consistently on **what constitutes the same key**. For example:

- `"u-10"` and `"U-10"` are **two distinct `String`s** in Java unless normalized.
- `"u-10"` and `"u-10 "` also differ due to the trailing space.
- If business rules specify case-insensitivity, define normalization rules clearly for **both index building and querying**.
- Unicode normalization, whitespace trimming, or phone-number formatting must follow the data contract; never lowercase every string automatically if case carries meaning.

**Good practice:** write a single **`normalizeKey`** function invoked uniformly on both the write path and the read path, with documented rules. Never build the `Map` with raw strings while normalizing only on the query side; doing so causes false misses.

For custom key objects, **`equals` and `hashCode` must be consistent**, and fields participating in equality/hashing should be **immutable** while the object sits in a `HashMap`. Mutating a key object's ID after insertion leaves the entry in its old bucket while lookups compute the new hash, causing lost data.

These details belong to **preprocessing correctness**, not merely performance optimization.

## 11. Mutating Data: Indexes Can Go Stale

Suppose an index is built for rows `[0..n-1]`. Later, inserts, deletes, or edits occur:

| Source mutation | Impact on position-based index | How to handle |
|---|---|---|
| Append record at the end | Key lacks the new position | Append new index to the right group if incremental updates are supported |
| Insert record in the middle | Many subsequent indices shift | Update many positions or **rebuild the index** |
| Delete a record in the middle | Subsequent indices point to wrong records | Update affected positions, use stable IDs, or rebuild |
| Edit a record's `userId` | Position still sits under old key's group | Remove from old group, insert into new group, or rebuild |
| Edit `action` with `userId` unchanged | Position still points to the record if same object/list | Ensure queries read the latest record data from source |
| Reorder/sort the list | Positions change meaning | **Rebuild** or map via stable IDs |

**An index is derived data**, not the source of truth. If source and index drift out of sync, hash lookups become **fast yet wrong**. Therefore, design data and index updates as **a consistent unit**, or explicitly specify that the index reflects an **immutable snapshot**.

In systems with concurrent writes, reading a `HashMap` from multiple threads after safely publishing an immutable snapshot differs fundamentally from concurrently reading and mutating the same `HashMap`. **`HashMap` does not support unsafe concurrent modifications.** Consider synchronized locking, `ConcurrentHashMap` paired with thread-safe group structures, copy-on-write, or database indexing. `ConcurrentHashMap` only protects operations it manages; **it does not make an inner `ArrayList` safe for concurrent writers**.

## 12. Hashing Is Not the Solution for Every Preprocessing Need

Hash-based indexing excels at one kind of question: **exact key lookup**. Consider alternatives in these cases:

1. **Single lookup only:** a linear scan can be cheaper than constructing an entire `Map`.
2. **Returning most of the dataset:** large output volume still dominates work regardless of fast key lookup.
3. **Ordered key traversal required:** `HashMap` gives no ordering guarantees; `TreeMap` or sorted arrays fit better.
4. **Prefix, range, or fuzzy matching needed:** use specialized indices such as tries, trees, or inverted indices tailored to the query type.
5. **Rapidly mutating data with mid-list inserts/deletes:** positional indices go stale easily; store stable IDs or use an updatable index structure.
6. **Insufficient memory:** the index may consume substantial RAM; use out-of-core storage/indexing or selective caching.
7. **Keys supplied by untrusted actors:** guard against deliberate hash collisions, expensive `hash`/`equals`, and resource-exhaustion attacks.
8. **Global ordering and pagination needed:** an exact-key `Map` does not inherently order results globally; define source ordering or explicit sorting criteria.

**A `HashMap` index differs from a cache.** An index maps keys to source records; a cache stores computed/query results and often has expiration, eviction, and maximum size policies. Both can be implemented with `HashMap`, yet **their correctness contracts, lifecycles, and update strategies differ**.

## 13. Correctness Testing and Performance Comparison

A reliable testing strategy treats **linear scanning** as an **oracle** on small datasets: build the index, then for each test key compare **both the full returned record list and its order** between `findByIndex` and `findByScan`.

Essential test cases:

| Test case | Expected result |
|---|---|
| Empty source list | Empty index; any valid key returns `[]` |
| Single record | Present key returns one record; others return `[]` |
| Multiple records with the same key | Returns **all records**, without overwriting or reordering |
| Interleaved keys | Each position list remains ascending in source order |
| Nonexistent key | Returns `[]` per contract |
| Keys differing in case/whitespace | Matches documented distinction or normalization rules |
| Null key | Java example rejects it rather than grouping silently when disallowed |
| Source insert/delete/reorder | Update or rebuild index; never leave stale positions pointing wrongly |
| Distinct keys with identical `hashCode` | `HashMap` still distinguishes both keys via `equals` |
| Very many distinct keys | Measure RAM, index build time, and bucket/object counts |
| One key with very many results | Measure cost of building/returning large lists; never promise constant time |

When benchmarking, measure **two parts separately**:

- **Index build time:** reading all `n` records and creating the `Map`/lists.
- **Time to execute `q` queries:** including building or iterating over results, not just a bare `Map.get`.

Compare on identical data, identical query keys, and identical output types; omitting output construction on one side while counting it on the other skews conclusions. In Java, JIT compilation, GC, heap sizing, and key distribution significantly affect timings; use warm-up and proper benchmarking tools for precision measurements.

## 14. Self-Check Exercises

**Exercise 1.** Given `userId`s in source order: `[A,B,A,C,A,B]`. If building a `Map` from key to position list, what are the index entries for `A` and `B`?

*Answer:* `A → [0,2,4]`; `B → [1,5]`. Each position list is ascending because entries are appended in source order.

**Exercise 2.** If using `Map<String, Event>` and repeatedly calling `put` for all records, what happens when a key appears three times?

*Answer:* The value for that key is replaced by the last record `put`; earlier records are lost from the `Map`. To retrieve all of them, store a list or an appropriate multimap structure.

**Exercise 3.** Suppose `t` records must be returned for a key. Why can't the entire query be claimed to take `O(1)`?

*Answer:* `HashMap` locates the **group address** in expected `O(1)`, yet creating/reading/returning `t` records takes `O(t)` work, giving **expected `O(1+t)`** total under an `O(1)` record-access model.

**Exercise 4.** Given `n` records, `m` distinct keys, and `q` repeated lookup queries, state the expected complexity of indexing once and returning all `t_j` records for query `j`.

*Answer:* Roughly **`O(n+q+\sum t_j)`** expected time, and **`O(n+m)`** index memory if storing all positions; compared to **`O(qn+\sum t_j)`** for rescanning every time.

**Exercise 5.** After building a positional index, an element is deleted from the middle of the source list, shifting subsequent indices. Can the existing index still be used as-is?

*Answer:* **No**: stored positions may point to wrong records. You must update positions, rebuild the index, or switch to stable IDs with corresponding synchronization.

**Exercise 6.** Does `HashMap` guarantee iterating keys in ascending order? What should you do if you need to query all keys from `A` to `M`?

*Answer:* **No.** `HashMap` suits exact key lookups. For order/range requirements, consider `TreeMap`, a sorted array with boundary binary search, or another ordered index.

**Key takeaway:** Hash-based indexing is **preprocessing to reuse key-based grouping**, avoiding scanning `n` records for every query. Design the right mapping, handle duplicate keys, report **expected `O(n)` upfront build** and **expected `O(1+t)` lookup** when returning `t` results, and keep the index consistent with the source. Lookup speed only matters when **results remain correct** and memory/update costs fit the workload.