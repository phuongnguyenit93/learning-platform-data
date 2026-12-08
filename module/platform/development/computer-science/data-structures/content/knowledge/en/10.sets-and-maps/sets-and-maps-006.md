# Multimaps and Multiple Values for the Same Key

A **map** is typically introduced as a structure storing **key–value** pairs to look up a value from a key. Yet not every problem has exactly one value per key. An author can write multiple books; a keyword can appear in many documents; a graph vertex can connect to multiple other vertices. In such cases, we need a **multimap**: **one key associated with zero, one, or many values**.

This lesson belongs to the **Sets and Maps** chapter in the data structures module. We will learn how to specify a multimap, distinguish options of **list / set / multiset of values**, organize data using a **map of collections** or **key–value pairs with repeated keys**, maintain invariants, and calculate time and space costs. Examples connect hash tables, search trees, dynamic arrays, linked lists, and graph adjacency lists to help select the right structure for the dominant operations.

After this lesson, you will be able to:

1. Distinguish **standard map**, **multimap**, **map to set**, and **map to list**.
2. Clarify whether **duplicate values for the same key** are allowed, and whether insertion order must be preserved.
3. Implement operations to add a pair, retrieve all values for a key, remove one pair, and remove an entire key.
4. Analyze complexity in terms of **distinct key count**, **total pair count**, and **number of values for a key**.
5. Choose suitable representations for data grouping, reverse indexes, many-to-many relationships, and graphs.

## 1. Why Might One Key Need Multiple Values?

Suppose a management system records relationships between **course codes** and **student IDs**:

| Course (key) | Student (value) |
| --- | --- |
| `CTDL` | `SV01` |
| `CTDL` | `SV02` |
| `CSDL` | `SV01` |
| `CTDL` | `SV03` |
| `LTNC` | `SV04` |

We want to query "which students belong to course CTDL?". The right answer is **SV01, SV02, SV03**. If we use a map storing only one value per key:

```python
students_by_course = {}
students_by_course["CTDL"] = "SV01"
students_by_course["CTDL"] = "SV02"
students_by_course["CTDL"] = "SV03"

print(students_by_course)  # {'CTDL': 'SV03'}
```

Each assignment **replaced the old value** of the same key. That is the correct behavior of a standard map, but **wrong for retaining multiple links**.

We need a representation such as:

```text
CTDL ──→ [ SV01, SV02, SV03 ]
CSDL ──→ [ SV01 ]
LTNC ──→ [ SV04 ]
```

Or storing each pair individually:

```text
(CTDL, SV01)
(CTDL, SV02)
(CSDL, SV01)
(CTDL, SV03)
(LTNC, SV04)
```

Both storage approaches can provide the **same logical content** if API rules match, yet they differ in access, deletion, memory allocation, and representation of duplicate values.

### One Key with Many Values Is Not One Value with Many Fields

For instance, a map `person_id → Person(name, age, address)` still maps one ID to **one Person record**, even though the record has multiple fields. A multimap describes **multiple separate associations** from one key to many values, with operations like retrieving all values or removing one link. Distinguish these two forms right at data specification time.

## 2. Mathematical Specification and Semantic Decisions

Given key set `K` and value set `V`, a standard single-value map can be viewed as a **partial function**:

\[
f:K\rightharpoonup V,
\]

meaning each key has **at most one** value currently stored. A multimap can be viewed as:

\[
M:K\rightarrow\mathcal{C}(V),
\]

where `\mathcal{C}(V)` is the chosen **value collection type**: list, set, multiset, or specialized structure. For a representation disallowing duplicate pairs, the data can also be viewed as a **relation** `R\subseteq K\times V`. If the same pair is allowed to repeat multiple times, the model must carry **multiplicity**, as a plain set of pairs cannot express that.

**The three most important decisions** are:

1. **Are duplicate `(key, value)` pairs allowed?** For example, can `(CTDL, SV01)` be added twice?
2. **Does the order of values matter?** For example, time-stamped events need occurrence order; membership groups might not.
3. **What does retrieving/removing a value mean?** Removing one occurrence, all occurrences, or the whole key?

| Value-group semantics | Keeps duplicate values? | Positional order? | Suitable examples |
| --- | --- | --- | --- |
| **List** | Yes | Yes, if implementation preserves insertion order | Access logs in chronological order; event streams |
| **Set** | No | Not by default; can use an ordered set | Each student can enroll in a course only once |
| **Multiset/bag** | Yes, via occurrence count | Not necessarily | Counting how many times a key–value pair was recorded |
| **Sorted list** | Per specification | By value comparison order | Value range queries; incurs order-maintenance cost |

**There is no single universal duplicate semantics for everything called a multimap.** Some libraries permit multiple pairs sharing both key and value, whereas `Map<K, Set<V>>` intentionally deduplicates pairs. Document requirements explicitly rather than relying on the name.

### What Are We Counting: Keys or Pairs?

Let:

- `U`: number of **distinct keys** having at least one association.
- `P`: total number of stored **`(key, value)` pairs**, including duplicates if permitted by the representation.
- `k_x`: number of values currently attached to a specific key `x`.

For the course data in Section 1, `U=3` and `P=5`; `k_{CTDL}=3`. The two functions `key_count()` and `pair_count()` are not interchangeable. It always holds that:

\[
P=\sum_{x\in\text{keys}} k_x,
\]

assuming each stored key has at least one value and `k_x` counts pairs accurately.

## 3. Operation Interface and Deletion Semantics

A multimap API may provide:

| Operation | Meaning | Conditions and questions to answer |
| --- | --- | --- |
| `add(key, value)` | Attach another value to a key | Can duplicate pairs be added? |
| `get_all(key)` | Get all values of a key | Returns copy, view, or iterator? In what order? |
| `contains_key(key)` | Does the key have at least one value? | Are empty keys retained? |
| `contains_pair(key, value)` | Is this pair present? | One or multiple occurrences do not affect bool |
| `count(key)` | How many values are attached to the key? | Does it count duplicates? |
| `remove_one(key, value)` | Remove one occurrence of the pair | What is returned if not found? |
| `remove_all_values(key, value)` | Remove all occurrences of that value under the key | Is it a separate operation? |
| `remove_key(key)` | Remove **all** pairs with this key | Not equivalent to removing one pair |
| `keys()` / `items()` | Iterate keys or all pairs | How are key and value orders specified? |

Suppose:

```text
color ──→ [ red, blue, red ]
shape ──→ [ circle ]
```

Different outcomes:

1. `remove_one(color, red)` → `color → [blue, red]`; removes only **one** occurrence.
2. `remove_all_values(color, red)` → `color → [blue]`; removes **all** occurrences of red.
3. `remove_key(color)` → no key color or pairs under it remain; key shape stays intact.

In a map to sets, there is at most one red under color, so `remove_one` and `remove_all_values` yield the same result. In a list or multiset, they are two distinct operations.

### Logical Invariants of a Multimap

Under a policy of **not storing empty groups**, invariants typically include:

- Every key in the map has **at least one value**.
- Total `pair_count`, if stored separately, equals the sum of all value-group sizes.
- A successful `add` increases total pairs by **one** if duplicates are allowed; with sets, it increases only when the pair was absent.
- A successful `remove_one` decreases total pairs by **one**; if the group becomes empty, delete the key from the map.
- `remove_key` decreases `pair_count` by the exact number of values that key held prior to deletion.
- If insertion order is part of the contract, remaining values **must not be reversed or scrambled** after deletion.

Allowing **empty groups** can also be valid, though then `contains_key(x)` and `count(x)>0` are **not equivalent**. This lesson adopts the convention of **not keeping keys with empty groups** so the API is easier to reason about.

## 4. Representation as a Map Containing Value Collections

An intuitive approach is `Map<K, Collection<V>>`: an outer map stores **each key once**, while its value is a group:

```text
                  Outer Map
             ┌─────────────────┐
             │ "CTDL"          │ ──→ [ SV01, SV02, SV03 ]
             ├─────────────────┤
             │ "CSDL"          │ ──→ [ SV01 ]
             ├─────────────────┤
             │ "LTNC"          │ ──→ [ SV04 ]
             └─────────────────┘

U = 3 keys, P = 5 pairs.
```

The **outer map** can be a hash table or a balanced search tree; the **inner group** can be a dynamic array, linked list, hash set, tree set, multiset, or counter. Thus, the same multimap interface can be implemented over multiple underlying structures.

### Map to List

Advantages:

- Records every addition, including duplicate values.
- With dynamic arrays like Python `list`, appending is typically `O(1)` **amortized**.
- Preserves value order if appending only and deletions preserve remaining order.
- Iterating all `k_x` values of a key sequentially is usually convenient and cache-friendly.

Trade-offs:

- Finding a value in an unsorted group usually takes `O(k_x)`.
- Deleting an element by value in a list usually takes `O(k_x)`, involving searching and shifting the tail.
- Avoid returning the internal list directly to external callers if you do not want callers breaking invariants.

### Map to Set

Advantages:

- Guarantees each `(key,value)` pair appears **at most once**.
- With a hash set, checking/creating a link is usually `O(1)` **expected/average** if hashing and key distribution are suitable.
- With a balanced tree set, search/insert/delete within a group can be `O(log k_x)` with sorted value iteration.

Trade-offs:

- **Cannot represent duplicate copies** if duplicates are meaningful.
- Hash sets usually do not guarantee insertion or ascending order.
- Incurs metadata memory for the set structure, sometimes larger than a list for very small groups.

### Map to Multiset or Counter

If what matters is **how many times each value appears**, we can store `Map<K, Counter<V>>`:

```text
color ──→ { red: 2, blue: 1 }
shape ──→ { circle: 1 }
```

This representation saves space when identical values repeat heavily and gives easy access to multiplicities. However, it **does not store per-event order**: `[red, blue, red]` and `[red, red, blue]` produce the same Counter. If an event timeline must be reconstructed, use a list or ordered structure.

## 5. Representation as a Collection of Pairs with Repeated Keys

Another approach stores **each association as a separate pair**, instead of one key pointing to a collection:

```text
PairMultimap:
    (CTDL, SV01)
    (CTDL, SV02)
    (CTDL, SV03)
    (CSDL, SV01)
    (LTNC, SV04)
```

In this model, the same key is recorded multiple times. Common implementations:

| Representation | How to find values of key x | How to add a link | Suitable when |
| --- | --- | --- | --- |
| **Balanced search tree on keys, storing each pair** | Find the range of pairs with key x, then iterate | Insert one node per pair | Need ordered key iteration, key-range queries |
| **Hash-table multimap** | Hash x to equivalent pairs | Insert pair into hash structure | Primarily exact key lookup, no sorting needed |
| **Array of pairs sorted by key** | Find bounds via binary search then scan slice | Insert may shift many elements | Few updates, many read queries, compact storage |
| **Unindexed list of pairs** | Scan all P pairs | Easy append | Very small data or write-ahead log before indexing |

### Differences Between the Two Representation Families

`Map<K,List<V>>` stores **U entries in the outer map**, each holding a value group. A pair-storing multimap may contain **P nodes/pairs** in the index. When one key has many values, the two approaches have different metadata ratios and cache characteristics; neither is optimal for every scenario.

Both can implement `add, get_all, remove_one, remove_key`, yet **costs differ**. For instance, deleting a pair by key and value may scan a list inside the outer map, while a tree-based multimap locates the **key range** first and then checks values within that range.

## 6. Python Implementation: Map to List Allowing Duplicates

The following example explicitly defines a multimap with these design decisions:

- **Allows** the same key–value pair to appear multiple times.
- Preserves **insertion order of values per key**.
- Does not store keys with empty groups.
- `get_all` returns an **independent tuple** so callers cannot mutate the internal list directly.
- `remove_one` deletes only **one** occurrence; `remove_key` deletes all pairs belonging to the key.

```python
class MultiMap:
    def __init__(self):
        self._groups = {}     # key -> list[value]
        self._pair_count = 0

    def add(self, key, value):
        if key not in self._groups:
            self._groups[key] = []
        self._groups[key].append(value)
        self._pair_count += 1

    def get_all(self, key):
        # Do not create an empty key and do not return the internal list.
        return tuple(self._groups.get(key, ()))

    def count(self, key):
        return len(self._groups.get(key, ()))

    def contains_key(self, key):
        return key in self._groups

    def contains_pair(self, key, value):
        return value in self._groups.get(key, ())

    def remove_one(self, key, value):
        group = self._groups.get(key)
        if group is None:
            return False
        try:
            group.remove(value)   # Remove first occurrence.
        except ValueError:
            return False

        self._pair_count -= 1
        if not group:
            del self._groups[key]
        return True

    def remove_key(self, key):
        group = self._groups.pop(key, None)
        if group is None:
            return 0
        removed = len(group)
        self._pair_count -= removed
        return removed

    def key_count(self):
        return len(self._groups)

    def pair_count(self):
        return self._pair_count

    def items(self):
        # Iterate pairs in dict key-insertion order,
        # then in the order of that key's value list.
        for key, group in self._groups.items():
            for value in group:
                yield key, value


m = MultiMap()
m.add("CTDL", "SV01")
m.add("CTDL", "SV02")
m.add("CSDL", "SV01")
m.add("CTDL", "SV01")  # Duplicate pair: intentionally retained.

print(m.get_all("CTDL"))             # ('SV01', 'SV02', 'SV01')
print(m.count("CTDL"))               # 3
print(m.key_count(), m.pair_count()) # 2 4

print(m.remove_one("CTDL", "SV01"))   # True
print(m.get_all("CTDL"))             # ('SV02', 'SV01')
print(m.pair_count())                # 3

print(m.remove_key("CTDL"))          # 2 (removes all remaining values)
print(list(m.items()))               # [('CSDL', 'SV01')]
print(m.key_count(), m.pair_count()) # 1 1
print(m.get_all("UNKNOWN"))          # ()
```

### Why Not Return the Internal List Directly?

If `get_all` returned `self._groups[key]`, callers could call `append` or `clear` directly on that list without updating `_pair_count`. Then the total pair metadata becomes wrong. Returning `tuple(...)` creates a **shallow snapshot**: it prevents adding/removing elements via the tuple, though it **does not deep-copy** mutable value objects inside.

Snapshotting a key with `k` values must build a tuple of length `k`, taking **O(k)** time and new storage. An optimized API could offer an iterator or read-only view to avoid copying, but must define what happens if the multimap is modified while the iterator is alive.

### Why Avoid Implicit Key-Creating Reads When Only Querying?

In Python, `defaultdict(list)` is very convenient when building data:

```python
from collections import defaultdict

groups = defaultdict(list)
groups["CTDL"].append("SV01")
groups["CTDL"].append("SV02")
print(groups["CTDL"])  # ['SV01', 'SV02']
```

However, reading `groups["UNKNOWN"]` here will **automatically create** an empty group. If the API invariant is **not retaining keys with empty groups**, use `groups.get("UNKNOWN", ())` for queries or wrap the logic like the `MultiMap` class above. With a plain `dict`, `setdefault(key, [])` can likewise create an empty key prior to appending.

## 7. Multimap in C++: Multiple Pairs with Equivalent Keys

The C++ standard library provides `std::multimap<Key, Value>`: every element of the container is **one key–value pair**, and **multiple pairs can have equivalent keys** under the comparator used. Elements are traversed in the tree's key order; it differs from `std::map`, where each equivalent key has at most one element.

C++17 example:

```cpp
#include <iostream>
#include <map>
#include <string>

int main() {
    std::multimap<std::string, std::string> course_students;

    course_students.emplace("CTDL", "SV01");
    course_students.emplace("CTDL", "SV02");
    course_students.emplace("CSDL", "SV01");
    course_students.emplace("CTDL", "SV01"); // Allows duplicate pairs.

    // equal_range returns two iterators bounding the CTDL key group.
    auto range = course_students.equal_range("CTDL");
    for (auto it = range.first; it != range.second; ++it) {
        std::cout << it->first << ": " << it->second << "\n";
    }

    std::cout << "CTDL pair count: "
              << course_students.count("CTDL") << "\n"; // 3

    // erase(iterator) removes ONE specific element.
    auto one = course_students.find("CTDL");
    if (one != course_students.end()) {
        course_students.erase(one);
    }

    std::cout << "After erase(iterator): "
              << course_students.count("CTDL") << "\n"; // 2

    // erase(key) removes ALL pairs with equivalent keys.
    auto removed = course_students.erase("CTDL");
    std::cout << "Pairs just erased: " << removed << "\n"; // 2
    std::cout << "Remaining pairs: "
              << course_students.size() << "\n"; // 1
}
```

**Special caution:** `erase(iterator)` and `erase(key)` are not equivalent. With `std::multimap`, erasing by key removes **every element with an equivalent key**, not just the first one. To remove a pair **with a specific value as well**, iterate the key range, check the value, and erase the desired iterator:

```cpp
// Remove one ("CTDL", "SV01") pair if found.
auto range = course_students.equal_range("CTDL");
for (auto it = range.first; it != range.second; ++it) {
    if (it->second == "SV01") {
        course_students.erase(it);
        break;
    }
}
```

The final snippet illustrates **syntax placed in the same program context with variable `course_students`**; it does not directly follow the previous example as if the data still existed, since the previous example erased all CTDL pairs. In real usage, run the pair-deletion snippet **before** `erase("CTDL")`.

### Comparing with a Map of Vectors in C++

If you want each key stored **once** with a vector of values:

```cpp
#include <map>
#include <string>
#include <vector>

std::map<std::string, std::vector<std::string>> groups;
groups["CTDL"].push_back("SV01");
groups["CTDL"].push_back("SV02");
groups["CTDL"].push_back("SV01");  // Keeps duplicate copy.

auto it = groups.find("CTDL");
if (it != groups.end()) {
    for (const auto& student : it->second) {
        // Process each student.
    }
}
```

`std::map` sorts keys; `std::vector` preserves value order within a group and grows dynamically. `groups[key]` automatically creates an empty vector if `key` does not exist; therefore, when **only checking** a key, using `find` avoids creating unintended empty groups.

Another option is `std::unordered_multimap`, focusing on key lookup via a **hash table**. Unlike `std::multimap`, it does not provide ascending key order. Iteration should not be assumed to match insertion time unless promised by the API. Both types allow repeated keys, so `equal_range` and deletion rules must be understood properly.

## 8. Complexity: Distinguishing U, P, and k

Notation:

- `U` is the number of distinct keys with data;
- `P` is the total number of stored pairs;
- `k` is the number of values for the queried key, with `0 ≤ k ≤ P`.

**Retrieving all k values** always takes at least `Ω(k)` time to **emit all k values** if the API actually copies/iterates and returns them to the caller. Locating a group's address may be O(1), yet **that does not make materializing the entire group O(1)**.

### Comparison Table of Typical Representations

In this table, hash tables are analyzed by **expected/average cost under suitable hashing conditions**; trees are assumed **balanced**; vectors and lists assume constant-time single-element operations:

| Representation | Locate key group | Add one pair | Get/iterate k values | Delete one pair by key + value |
| --- | --- | --- | --- | --- |
| **HashMap<K, List<V>>** | O(1) average | O(1) amortized average when appending | O(k) to iterate/copy | O(k) due to searching and shifting in list |
| **TreeMap<K, List<V>>** | O(log U) | O(log U) to look up key, O(1) amortized append | O(log U + k) from key lookup | O(log U + k) |
| **HashMap<K, HashSet<V>>** | O(1) average | O(1) average if pair absent | O(k) to iterate, order not guaranteed | O(1) average given key and value |
| **TreeMap<K, TreeSet<V>>** | O(log U) | O(log U + log(k+1)) | O(log U + k), in set order | O(log U + log(k+1)) |
| **Balanced-tree `std::multimap`** | O(log P) to locate key range | O(log P) per pair | O(log P + k) including range search and iteration | O(log P + k) if scanning k values of same key |
| **Sorted array of pairs by key** | O(log P) to find bounds | O(P) worst-case due to shifting | O(log P + k) | O(P) worst-case due to finding and shifting |

**Notes to read alongside the table:**

1. The `HashMap<K, List<V>>` insertion cost assumes `hash/equals` of keys is inexpensive and dynamic list append is O(1) amortized. Resizing the list or hash table can take linear time in the respective size.
2. For `HashMap<K, HashSet<V>>`, **duplicate pairs do not increase value count**, and maintaining a set carries its own metadata. The table lists pair deletion cost under set semantics, not deleting one duplicate copy.
3. `std::multimap` is organized by key; to locate a specific value within a key's group, up to k pairs may still need to be checked. If you already **have an iterator to the exact element**, unlinking it has a different cost from searching for it.
4. Hash tables can degrade to **O(P)** worst case if keys collide heavily; do not claim unconditional O(1) for all inputs.
5. If `hash`, value comparison, or payload copying is expensive, add those costs. The table addresses structure and treats simple key/value operations as constant cost.

### Cost of Deleting an Entire Key

With `HashMap<K,List<V>>`, finding and removing the **key entry** in the hash table is typically O(1) average; however, **freeing or destroying k values** in the group can take O(k). With `std::multimap`, deleting all pairs sharing a key has complexity **O(log P + k)** in the number of equivalent pairs deleted, in a balanced-tree model. Do not hide destruction costs just because unlinking from the outer map looks brief.

### Storage Space

`Map<K,List<V>>` typically stores **U keys** and **P value slots** in total, so base data and metadata space is **O(U+P)**, excluding referenced payload sizes, spare buffer capacity, and allocator overhead. A tree multimap storing P pairs individually has **O(P)** nodes, with link and metadata overhead per node.

If a key has extremely many values, the cost of a query returning all values can dominate the key lookup itself. For instance, locating a group in a hash map takes O(1) average, yet returning one million values must process around one million elements.

## 9. Invariants, Ownership, and Common Pitfalls

Beyond maintaining accurate pair counts, a multimap implementation has constraints on **keys**, **values**, **ordering**, and **lifetimes**:

| Constraint | Why does it matter? | Common bug |
| --- | --- | --- |
| Keys compared/hashed consistently | The map must know when two keys are equal | Mutating state of an object used as key, changing hash/equality |
| No empty groups stored if API requires | Keeps `contains_key` equivalent to `count>0` | Deleting the last value but forgetting to delete the key |
| Consistent total pair count | `pair_count = sum of group sizes` | Returning internal list directly, caller appends or clears |
| Preserve duplicate semantics | Lists allow duplicates, sets do not | Using a set for data needing occurrence counts |
| Preserve order if promised | Logs and history require exact sequence | Using a hash set and assuming insertion order is kept |
| Manage view/iterator lifetimes | Mutating map or group can invalidate iterators | Using iterator/pointer after group deleted or vector buffer reallocated |
| Handle allocation/exception failures | Avoid partial updates and corrupt metadata | Incrementing pair counter before append succeeds |

### Mutable Keys: Especially Dangerous in Hash Tables

In a hash table, placement relies on the key's hash value. If an object is used as a key and attributes affecting `hash`/`equals` are mutated while the key is in the table, lookups may fail or violate the container contract. Keys should be **immutable with respect to comparison and hashing** (e.g., immutable strings, stable IDs) while stored in the map.

### Mutable Values and Shallow Copies

Returning `tuple(values)` protects the **group list structure** from unintended additions/removals, yet if a value is a mutable object, the tuple still holds a **reference to that exact object**. Modifying the object's fields affects data seen elsewhere. If complete isolation is required, use a **deep copy** policy, immutable data, or mutation permissions.

### Key Order and Value Order Are Two Independent Requirements

The outer map can preserve key insertion order, sort by key, or make no order guarantees. The inner collection can preserve value insertion order, sort by value, or be unordered. For example, `std::map<K,std::vector<V>>` sorts keys by comparator while keeping insertion order in the vector; modern Python `dict<K,list<V>>` keeps key insertion order while the list keeps element order. Do not treat "ordered multimap" as a vague property without stating **order of what**.

### Concurrent Additions/Deletions Across Threads

The previous examples are **single-threaded**. If two threads concurrently append to the same group, or one thread iterates while another deletes, operations on the map/list and pair counter can suffer data races or inconsistent results. Synchronization, dedicated concurrent structures, or snapshot/versioned designs are needed depending on requirements. Having expected O(1) hash table operations **does not mean** those operations are automatically thread-safe.

## 10. Typical Applications and Choosing the Right Semantics

### 10.1. Inverted Index: From Keywords to Multiple Documents

A search engine can build an **inverted index**:

```text
"graph" ──→ {doc_2, doc_5, doc_8}
"array" ──→ {doc_1, doc_5}
"stack" ──→ {doc_3, doc_8}
```

If the goal is merely to know **which documents contain a word**, `Map<Word, Set<DocumentId>>` avoids unnecessary duplicate doc IDs. If you need to record **the positions of every occurrence**, values can be position lists or a richer posting structure; storing only a set of IDs loses that data.

### 10.2. Graphs: Adjacency Lists as a Form of Multimap

For a graph with vertices A, B, C and directed edges A→B, A→C, B→C, we have:

```text
A ──→ [B, C]
B ──→ [C]
C ──→ []
```

This is a **vertex → adjacent vertices** mapping, often implemented with a map or indexed array to value lists/sets. Note: vertex C, despite having no outgoing edges, may still need to be preserved as an **existing vertex** in the graph. Thus, **the convention of dropping empty groups from Section 3 cannot be blindly applied to a complete vertex directory**. The graph model may need a separate vertex set, or allow storing `C → []` to preserve vertex presence.

If the graph allows multiple parallel edges from A to B, a list can represent multiple occurrences of B; if it is a simple graph checking edge existence, a set eliminates duplicates. These requirements dictate both the underlying structure and edge-deletion algorithms.

### 10.3. Grouping Records by Attribute

When processing a table of records, we can group by city:

```python
people = [
    ("An", "Ha Noi"),
    ("Binh", "Da Nang"),
    ("Chi", "Ha Noi"),
    ("Dung", "Da Nang"),
]

groups = {}
for name, city in people:
    groups.setdefault(city, []).append(name)

print(groups["Ha Noi"])  # ['An', 'Chi']
print(groups["Da Nang"]) # ['Binh', 'Dung']
```

A map to list is convenient because each record adds a value to the group. If a person can appear on multiple rows and the application needs to preserve exact input rows, list fits better than set. If a **deduplicated** list of people is required, set may be better.

### 10.4. Event History and Occurrence Counts

With a mapping `user_id → events over time`, a list preserves history:

```text
user_7 ──→ [login, view, view, logout]
```

Switching to a set leaves only distinct event names, losing the **second view event** and chronological order. Switching to a Counter preserves occurrence counts but cannot fully reconstruct the sequence `login → view → view → logout`. Choose the collection matching what the application actually needs to query.

### 10.5. One-to-Many and Many-to-Many Relationships in Databases

A relational database typically stores links in a table of pairs, for example:

```sql
CREATE TABLE Enrollment (
    student_id VARCHAR(20) NOT NULL,
    course_id  VARCHAR(20) NOT NULL,
    PRIMARY KEY (student_id, course_id)
);

SELECT student_id
FROM Enrollment
WHERE course_id = 'CTDL'
ORDER BY student_id;
```

The composite primary key here **forbids a student from enrolling twice in the same course**; thus the set of pairs has semantics close to `Map<Course, Set<Student>>`. If business rules allow recording multiple **separate enrollments** for the same pair, each enrollment needs an identifier or another primary key. Databases **do not guarantee result ordering without ORDER BY**; this is an important difference between treating multiple values as an ordered list versus an unordered relation.

## 11. Representation Decision Process

When facing a "one key has multiple values" requirement, do not rush to pick a data type name. Answer these questions in order:

1. **Keys can repeat, but can pairs repeat?** If not, use an inner set or a structure with a uniqueness constraint.
2. **Does value order matter?** If history is needed, prefer a list or chronological structure; if value sorting is needed, consider tree sets/sorted lists.
3. **Which operations dominate?** Heavy additions, querying all values, checking pair existence, removing one copy, or deleting an entire group?
4. **What does the distribution look like?** Many keys with tiny groups, or a few hot keys with huge groups? Variables `U` and `k` may matter more than `P` alone.
5. **Are key-range queries or sorted key iteration needed?** If so, balanced trees/sorted structures help; for exact key lookups only, hash tables are usually simpler.
6. **Are stable iterators/views needed?** If external code holds references into vectors/lists or pairs, consider reallocations and deletions.
7. **What is the empty-key convention?** Delete the key when its group empties, or retain it to represent an existing entity like an isolated graph vertex?
8. **Has real performance been benchmarked?** With many pairs and large groups, account for copy costs when returning all values, per-node metadata, cache behavior, and hash/equality performance.

### Quick Decision Table

| Dominant need | Representation to consider | Reason |
| --- | --- | --- |
| Keep every occurrence, iterate in insertion order | `HashMap<K, List<V>>` | List preserves duplicate copies and relative positions. |
| Store each pair at most once | `HashMap<K, HashSet<V>>` | Deduplicates and offers fast average pair lookup. |
| Sort keys and iterate groups by key | `TreeMap<K, List<V>>` or `std::multimap` | Keys are maintained in sorted order. |
| Primarily look up keys in nearly immutable data | Sorted array of pairs | Contiguous data, binary search, lower metadata overhead. |
| Heavy duplicate copies, only multiplicities matter | `Map<K, Counter<V>>` | Collapses identical copies into counters. |
| Need parallel edges in a graph | Adjacency list using edge lists | Each edge occurrence is a separate link. |

## 12. Self-Check Exercises

### Exercise 1 — Counting Keys and Pairs

Given the pairs: `(A,1), (A,2), (B,1), (A,1), (C,3)`. If duplicate pairs are allowed, how many distinct keys, how many pairs, and how many values are attached to A?

**Answer:** `U=3` keys (A, B, C); `P=5` pairs; `k_A=3`, containing `[1,2,1]` if insertion order is preserved.

### Exercise 2 — List or Set?

A system needs to record each time a user clicks "Like", including multiple clicks by the same user, to analyze interaction history. Should it use `Map<User, List<Event>>` or `Map<User, Set<Event>>`?

**Answer:** A list or event records with timestamps/IDs is more appropriate because **every occurrence**, including duplicates, must be kept. A set loses count and order information.

### Exercise 3 — Removing One Pair vs. Removing a Key

A multimap has `A → [3, 5, 3]` and `B → [7]`. After `remove_one(A,3)` and then `remove_key(B)`, what data remains and what is `P`?

**Answer:** `A → [5,3]` remains, key B disappears, `P=2`. Removing one occurrence does not remove all `3` values.

### Exercise 4 — Metadata Bug

A multimap class tracks total pairs in `pair_count` yet returns the internal list of key A directly to callers. A caller calls `clear()` on that list. Which invariants are broken?

**Answer:** `pair_count` no longer equals the sum of group sizes; if group A becomes empty while its key remains stored, it also violates the **no empty groups** convention.

### Exercise 5 — Cost of Returning All Values

Suppose a hash map finds key A in O(1) average time, but A has one million values. Is creating a new list containing all values of A an O(1) operation?

**Answer:** No. Copying/iterating one million values takes **Θ(k)** in group size `k`, even though finding the reference to the group is fast.

### Exercise 6 — C++ Erasing by Key

A `std::multimap` has three pairs with key A and two pairs with key B. After `erase("A")`, how many pairs with key A remain? How does `erase(iterator)` differ?

**Answer:** **0** pairs with key A remain; `erase("A")` removes all pairs with keys equivalent to A. `erase(iterator)` removes only **the single pair** at that specified iterator.

### Exercise 7 — Graphs and Empty Keys

A graph has three vertices A, B, C; A connects to B, B connects to A, and C has no outgoing edges. If all empty groups are deleted from the adjacency map, why should C not be treated as a "nonexistent vertex"?

**Answer:** An outgoing-edge multimap storing no values for C only indicates **C has no outgoing edges**, not that C is absent from the vertex set. Maintain a separate vertex set or keep `C → []` in the graph representation.

### Exercise 8 — Choosing a Structure for an Inverted Index

A search system must store each keyword mapped to document IDs containing it, without wanting duplicate document IDs under the same keyword, and needs fast retrieval of the set of documents containing a word. Should the value group be a list or a set?

**Answer:** `Map<Word, Set<DocumentId>>` is typically suitable because it deduplicates and supports fast link checks; if individual word positions are also needed, position structures must be stored as well.

### Exercise 9 — Comparing Representations

One `hot` key has 100,000 values, while thousands of other keys have only one value. Why can a tree multimap storing every pair as its own node use more metadata than `Map<K, List<V>>`? Does that mean the latter is always better?

**Answer hint:** A per-pair tree creates many nodes and management pointers for the 100,000 pairs sharing one key; a map to lists stores the key once and groups values in a buffer with good locality. However, key ordering, deletion/iteration patterns, and pointer/iterator stability requirements can still make a tree multimap more suitable.

---

**Takeaways:** A **Multimap** describes a **one-key-to-many-values** relationship, where **value-group semantics** dictate whether duplicate pairs and ordering are preserved. `Map<K,List<V>>` suits histories and duplicates; `Map<K,Set<V>>` suits unique associations; per-pair multimaps suit other APIs and indexes. When analyzing cost, distinguish **U distinct keys**, **P total pairs**, and **k values queried**, and clearly specify **deleting one pair versus deleting an entire key** before choosing a representation.
