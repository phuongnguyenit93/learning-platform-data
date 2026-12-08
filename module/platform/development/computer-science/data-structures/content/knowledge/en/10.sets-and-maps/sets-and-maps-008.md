# Insertion Order, Sorted Order, and Non-Guaranteed Iteration Order

> **Course:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Studying invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Sets and Maps

## Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **insertion order**, **sorted order**, and **iteration order** of sets and maps/dictionaries.
2. Explain the meaning of **"iteration order is not guaranteed"**: you must not rely on an accidentally observed order, yet it does not necessarily produce a random order on every iteration.
3. Identify the ordering contracts of familiar structures: **Python dict/set**, **Java HashMap/LinkedHashMap/TreeMap**, **C++ map/unordered_map**, and **JavaScript Map/Set**.
4. Choose suitable implementations when needing to **preserve first-seen order**, **iterate in ascending key order**, or **simply perform fast membership checks**.
5. Write tests that do not depend on arbitrary hash table order; explicitly request sorting when producing logs, API responses, reports, or reproducible outputs.
6. Analyze trade-offs between ordering guarantees and time/space complexity across hash tables, ordered trees, and sorted arrays/lists when needed.

## 1. For the Same Set of Elements, Why Can Display Order Differ?

Suppose a system receives three product codes in sequence:

~~~text
Arrival order:
    "C" -> "A" -> "B"

Unique code set:
    {"A", "B", "C"}
~~~

Three output orders can all be reasonable under different contracts:

| Policy | Output order | Rule |
| --- | --- | --- |
| **Insertion order** | C, A, B | Codes appearing earlier are iterated earlier |
| **Sorted key order** | A, B, C | Codes compared in lexicographical order |
| **No committed order** | e.g., B, C, A | Order depends on internal representation and state |

The output **B, C, A** does not always happen: a hash table might coincidentally emit **C, A, B** or **A, B, C**. The issue is that **the library makes no commitment** to any of those orders. Software must not treat an order observed in one run as a law across all runs.

**Key question before choosing a set/map:** Does the program only care **which elements exist**, or does it need a **specific order when outputting data**?

## 2. What Do Sets and Maps Store?

### 2.1. A Set Is a Collection of Distinct Elements

A **Set** represents a collection of values **without duplicates under the structure's equality relation**:

~~~text
insert("C")
insert("A")
insert("B")
insert("A")

Logical element set: {"A", "B", "C"}
Element count: 3
~~~

The second insertion of "A" **does not create a new element** in a standard set. However, **sets are not required to have a single iteration order across all languages and libraries**: read the contract of the specific set type.

### 2.2. A Map Is a Key → Value Mapping

A **Map/dictionary** stores key–value pairs; each distinct key appears at most once under the key equality relation:

~~~text
put("C", 30)
put("A", 10)
put("B", 20)
put("A", 99)

Logical mapping:
    "C" -> 30
    "A" -> 99
    "B" -> 20
~~~

The call **put("A", 99)** updates **the value of the existing key**, without adding a second "A" key. Content-wise, a mapping answers **"what is the value for key k?"**; iteration-order policy is an **additional** facet of the container contract.

In many languages, two maps with the **same key–value pairs** are still considered equal in content even if keys were inserted in different orders. Nevertheless, if an API specifies an iteration order, that order remains **observable** via traversal. Separate **equality relations** from **iteration commitments**.

## 3. Three Ordering Concepts Not to Conflate

### 3.1. Insertion Order

This is the order in which **distinct keys or elements** were first added to the structure.

~~~text
Operations: add(C), add(A), add(B)
Insertion order: C, A, B
~~~

If a structure **guarantees insertion order**, iteration reflects that order per contract. Cases such as **updating an existing element** or **deleting and re-inserting** must be read carefully from documentation:

- In common insertion-ordered containers, **updating the value of an existing key** does not change the key's position.
- When **deleting and re-inserting**, the new insertion usually places the key at the end; exact handling still depends on the API.
- Some structures use **access order** instead of insertion order; in that case, even reading a key can change its position.

### 3.2. Sorted Order

Sorted order arises from a **key/element comparison rule**:

~~~text
Codes:           C, A, B
Ascending sort:  A, B, C
Descending sort: C, B, A
~~~

To speak meaningfully of "ascending", clarify **by which field**, **which unit**, and **which comparison rule**:

- Numbers: 2 precedes 10 in numerical order.
- Strings: lexicographical order by character code is not necessarily natural human-language order for all users.
- Objects: can be sorted by ID, creation timestamp, value, or multi-field tuple.

An **ordered tree map** typically uses a comparator to keep keys sorted; conversely, an unordered map can still **extract its key list and sort** at display time.

### 3.3. Iteration Order

This is **the sequence returned by the iterator** when writing a loop over the container:

~~~python
for key in some_map:
    print(key)
~~~

Iteration order may be:

- **In insertion order**, if the container contract guarantees it.
- **In sorted key order**, if the container is a comparison-ordered map/set.
- **Unspecified**, if the container makes no ordering commitment.

**Key point:** "Iteration order" is the **observed** order. It does **not** by itself reveal the basis of that order if we do not yet know the container's contract.

## 4. What Does "Order Not Guaranteed" Actually Mean?

Some programs run twice on the same machine and output the exact same order when iterating a hash set. The author therefore concludes mistakenly: "This hash set has a fixed order."

That inference is invalid. **Order not guaranteed** means:

1. **No API commitment** that iteration output follows insertion order or ascending order.
2. Changes in **runtime version**, **hash function**, **hash seed**, **table capacity**, **insertions/deletions**, **rehashing**, or implementation can change the order.
3. A library may iterate **consistently under some conditions**, yet calling code must not depend on it if it is not in the contract.
4. Iterated elements still belong to the set/map per container semantics; **no order commitment does not mean losing data** or inventing elements.

A rule to remember:

~~~text
Order not guaranteed
    DOES NOT MEAN
Every iteration must shuffle randomly.

Order not guaranteed
    MEANS
Calling code must not rely on any particular order.
~~~

Documentation sometimes says **unspecified order** and sometimes **arbitrary order**. Understand each API's exact scope of guarantees; "arbitrary" in this context does not necessarily imply a random permutation algorithm.

## 5. Python: dict Preserves Insertion Order, set Does Not Commit

### 5.1. Python dict Guarantees Insertion Order

Since **Python 3.7**, iterating a **dict** in **key-insertion order** is a language guarantee. CPython 3.6 already exhibited this as an implementation detail, yet that detail should not be cited as a language guarantee for 3.6.

~~~python
scores = {}
scores["C"] = 30
scores["A"] = 10
scores["B"] = 20

assert list(scores) == ["C", "A", "B"]
assert list(scores.keys()) == ["C", "A", "B"]
assert list(scores.values()) == [30, 10, 20]
assert list(scores.items()) == [
    ("C", 30), ("A", 10), ("B", 20)
]
~~~

**Important:** Insertion order **is not sorted order**. If you want A, B, C, you must sort explicitly.

### 5.2. Reassigning a Value Does Not Move the Key to the End

~~~python
data = {"C": 3, "A": 1, "B": 2}
data["A"] = 99

assert list(data) == ["C", "A", "B"]
assert data["A"] == 99
~~~

Key **A** already existed; updating its value **does not create a new key insertion**.

### 5.3. Deleting and Re-inserting Can Change Position

~~~python
data = {"C": 3, "A": 1, "B": 2}
del data["A"]
data["A"] = 100

assert list(data) == ["C", "B", "A"]
~~~

For a dict, this is a **new insertion** of key A after deletion, so A appears last.

### 5.4. Python set Guarantees Neither Insertion Order Nor Sorted Order

~~~python
items = set()
items.add("C")
items.add("A")
items.add("B")

assert items == {"A", "B", "C"}

# Do not write tests like this:
# assert list(items) == ["C", "A", "B"]
# Nor assume list(items) == ["A", "B", "C"].
~~~

Iteration order of a **set** is neither an insertion-order nor a sorted-order contract. Output printed in one run **is not evidence** that `set` guarantees order.

**Terminology note:** In Python, **dict** guarantees insertion order, while **set** does not. Therefore, the claim "all hash-based structures are unordered" is overly broad and false for modern dicts.

## 6. Explicitly Choosing Order in Python

If output must be clear and reproducible, **choose and enforce** the order your application needs, rather than guessing internal order.

### 6.1. Wanting Distinct Values in Ascending Order

~~~python
codes = ["C", "A", "B", "A", "C"]

unique_sorted = sorted(set(codes))
assert unique_sorted == ["A", "B", "C"]
~~~

**set(codes)** removes duplicates; **sorted(...)** creates a **new sorted list**. Given n input elements and u distinct values:

- Building the set costs **O(n) average** for ordinary hashed/comparable keys.
- Sorting u elements costs **O(u log u)** in the general case.
- Auxiliary space is roughly **O(u)** for the set and result list, excluding existing payloads.

### 6.2. Wanting to Preserve First-Seen Order When Deduplicating

~~~python
codes = ["C", "A", "B", "A", "C", "D"]

unique_in_arrival_order = list(dict.fromkeys(codes))
assert unique_in_arrival_order == ["C", "A", "B", "D"]
~~~

In Python 3.7+, **dict.fromkeys** keeps keys in first-seen order. Subsequent encounters of "A" or "C" do not move them to the end.

Elements used as keys must be **hashable** with compatible equality/hashing contracts. If data consists of mutable unhashable lists, use a different method or convert to suitable immutable keys.

### 6.3. Wanting to Iterate a Map in Ascending Key Order

~~~python
scores = {"C": 30, "A": 10, "B": 20}

ordered_pairs = [(k, scores[k]) for k in sorted(scores)]
assert ordered_pairs == [
    ("A", 10), ("B", 20), ("C", 30)
]
~~~

**sorted(scores)** creates a list of sorted keys; it **does not turn `scores` itself into a sorted map**. If you iterate `scores` directly afterward, it remains in insertion order.

### 6.4. Wanting to Sort by Value Instead of Key

~~~python
scores = {"C": 30, "A": 10, "B": 20}

by_score = sorted(scores.items(), key=lambda pair: pair[1])
assert by_score == [
    ("A", 10), ("B", 20), ("C", 30)
]
~~~

**Sorting rules must be specified explicitly.** Saying "sort the map" is insufficient: by key or by value, ascending or descending, and how are ties broken?

### 6.5. Wanting Deterministic Results Even When Sort Keys Tie

~~~python
records = [
    ("A", 5),
    ("B", 2),
    ("C", 5),
]

# Rule: ascending score, then ascending code.
result = sorted(records, key=lambda item: (item[1], item[0]))
assert result == [("B", 2), ("A", 5), ("C", 5)]
~~~

If sorting only by score, Python's **sorted** is stable: tied elements keep their order from the **provided input**. Yet if the input came from a **set with uncommitted iteration order**, stability of sorted **does not make the output deterministic**. For full determinism, include an explicit **tie-breaker** such as code or arrival order.

## 7. Java: HashMap, LinkedHashMap, and TreeMap Differ

In Java, three familiar map types directly illustrate three contracts:

| Structure | Primary iteration order guarantee | Notes |
| --- | --- | --- |
| **HashMap** | **No guarantee** of insertion or sorted order | Must not rely on any observed order |
| **LinkedHashMap** | **Insertion order** by default | Has an **access-order** mode if configured |
| **TreeMap** | **Sorted order by key** | By natural ordering or Comparator |
| **HashSet** | **No guarantee** of iteration order | Hash-based set |
| **LinkedHashSet** | **Insertion order** | Useful for deduplicating while preserving occurrence order |
| **TreeSet** | **Sorted order** | Based on element comparison relation |

### 7.1. Java Example with Maps

~~~java
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

public class OrderExample {
    public static void main(String[] args) {
        Map<String, Integer> hash = new HashMap<>();
        Map<String, Integer> insertion = new LinkedHashMap<>();
        Map<String, Integer> sorted = new TreeMap<>();

        for (Map<String, Integer> m :
                new Map[] {hash, insertion, sorted}) {
            m.put("C", 3);
            m.put("A", 1);
            m.put("B", 2);
        }

        // Do not assert the order of hash.keySet().
        System.out.println(hash.keySet());

        // Per default contract of LinkedHashMap.
        System.out.println(insertion.keySet()); // [C, A, B]

        // TreeMap sorts ascending by key in this example.
        System.out.println(sorted.keySet());    // [A, B, C]
    }
}
~~~

**Note:** This illustration uses an array of same-typed maps for brevity; in production Java code, use a properly generic list instead of creating a generic/raw array. The pedagogical takeaway is that **the concrete type name determines the ordering contract**, not merely implementing `Map`.

### 7.2. Access-Order LinkedHashMap Case

**LinkedHashMap** iterates in insertion order by default. However, a constructor lets you select **access-order**, commonly used when building a **least recently used (LRU)** cache:

~~~java
import java.util.LinkedHashMap;

LinkedHashMap<String, Integer> cache =
    new LinkedHashMap<>(16, 0.75f, true);

cache.put("A", 1);
cache.put("B", 2);
cache.put("C", 3);
cache.get("A");

// Iterates from least recently accessed to most recently accessed:
// B, C, A
~~~

Thus, you cannot look at the name **LinkedHashMap** and assert **every configuration** iterates in insertion order. The specific constructor and access operations determine the contract.

### 7.3. Comparator in TreeMap/TreeSet Defines Key Identity

For sorted tree structures, a comparator does more than dictate order: it also determines when two keys are viewed by the structure as **order-equivalent**. If a comparator returns **0** for two distinct keys, TreeMap may treat them as **the same key slot**, not keeping both as two independent entries.

For instance, a string comparator comparing **only by length** may treat "AB" and "CD" as equivalent despite differing content. If that is undesired, the comparator must include an appropriate tie-breaking criterion.

## 8. C++: std::map Is Ordered, std::unordered_map Is Not

In C++:

- **std::map** and **std::set** sort keys/elements via a comparison object, defaulting to **std::less**.
- **std::unordered_map** and **std::unordered_set** are hash-based and **do not guarantee iteration order**.

~~~cpp
#include <iostream>
#include <map>
#include <string>
#include <unordered_map>

int main() {
    std::map<std::string, int> ordered;
    std::unordered_map<std::string, int> hashed;

    for (auto key : {"C", "A", "B"}) {
        ordered[key] = 1;
        hashed[key] = 1;
    }

    // std::map: ascending keys according to comparator.
    for (const auto& [key, value] : ordered) {
        std::cout << key << " ";  // A B C
    }
    std::cout << "\n";

    // std::unordered_map: no specific order may be assumed.
    for (const auto& [key, value] : hashed) {
        std::cout << key << " ";
    }
}
~~~

The example uses **C++17 structured bindings**. With `std::map`, the comparison rule can be replaced with a custom comparator (such as descending order). Hence, "map is always alphabetical" is also too broad: more accurately, **map iterates according to its comparator's order**.

### Why Is Rehashing Worth Noting?

In a hash table, when the table expands or reorganizes buckets, **bucket storage placements** can change; in C++ unordered containers, rehashing carries specific iterator-invalidation rules by specification. Because iteration order is uncommitted anyway, **never rely on pre/post-rehash order** to establish business ordering.

If you need **both fast hash key access and insertion-order output**, a design can combine a **lookup hash map** with an order-preserving structure, though both must be kept consistent on every insert/delete. No structure gives every guarantee for free.

## 9. JavaScript: Map and Set Have Insertion Order

In JavaScript, modern **Map** and **Set** guarantee **iteration in insertion order** of keys/values:

~~~javascript
const map = new Map();
map.set("C", 3);
map.set("A", 1);
map.set("B", 2);

console.log([...map.keys()]); // ["C", "A", "B"]

map.set("A", 99);             // Update, does not move A.
console.log([...map.keys()]); // ["C", "A", "B"]

map.delete("A");
map.set("A", 100);            // Re-insert A after deletion.
console.log([...map.keys()]); // ["C", "B", "A"]

const set = new Set(["C", "A", "B", "A"]);
console.log([...set]);        // ["C", "A", "B"]
~~~

This reminds us not to lump every language into a rule like **"sets always iterate arbitrarily"**. JavaScript Set has a different contract from Python set.

**Do not equate JavaScript Map with plain Objects.** Object key enumeration rules have special key groupings and orderings, especially for integer-index-like property names. If you want a mapping with an explicit Map contract, use `Map` rather than inferring order from an object literal.

## 10. Why Can a Hash Table Iterate Differently from Insertion Order?

A hash table usually maps keys to slots or buckets based on a hash function. Simple illustration:

~~~text
Insertion order: C, A, B

hash("C") -> bucket 2
hash("A") -> bucket 0
hash("B") -> bucket 1

Buckets:
  0: A
  1: B
  2: C

If iterating buckets 0, 1, 2:
  A, B, C
~~~

This is only an **illustrative model**, not a fixed description of HashMap, Python set, or every hash table. An implementation may use buckets, open addressing, linked pointers, compact storage arrays, or order-tracking metadata.

### Reasons Observed Order Can Change

1. **Hash function and bucket dispersion:** Not tied directly to insertion order or sorted order.
2. **Resize/rehash:** Adding elements can cause the table to change capacity and layout.
3. **Hash randomization:** Some runtimes use per-process seeds to defend against hash-collision attacks; two runs may order differently.
4. **Delete then insert:** May reuse slots or alter internal layout.
5. **Changing runtime/version/architecture:** Accidental prior behavior can change without breaking the contract.

Remember that **an apparently stable order observed across a few tests does not become a guarantee**. Instead of memorizing "which bucket C hashes into", write code relying solely on properties guaranteed by the structure.

## 11. Time and Space Trade-Offs When Ordering Is Required

Let n be the number of distinct keys/elements. The bounds below are typical under an O(1) comparison/hashing cost model:

| Structure | Search/check key | Insert | Delete | Ordered iteration |
| --- | --- | --- | --- | --- |
| **Plain hash set/map** | **O(1) average**, possible O(n) worst-case | **O(1) average**, possible O(n) worst-case | **O(1) average**, possible O(n) worst-case | **No guarantee** of specific order |
| **Hash + insertion order tracking** | Typically **O(1) average** | Typically **O(1) average** | Typically **O(1) average** with suitable links/handles | **By insertion**, O(n) iteration |
| **Balanced search tree** | **O(log n)** | **O(log n)** | **O(log n)** | **By comparator**, O(n) iteration |
| **Hash map then sorted(keys)** | Lookup **O(1) average** | **O(1) average** | **O(1) average** | Emitting sorted keys needs **O(n log n)** |
| **Sorted array** | Search **O(log n)** via binary search | Usually **O(n)** due to shifting | Usually **O(n)** due to shifting | **By sort**, O(n) iteration |

**Memory notes:**

- Hash tables may allocate spare slots; under typical capacity policies, total space in n is usually **O(n)**, with a constant factor depending on load and management.
- Structures maintaining insertion order may need extra links or ordering metadata.
- Balanced trees store node links and balance info; per-element memory overhead is usually larger than in a plain array.
- If sorting keys **at output time**, extra space is needed for the key list and possibly sorting scratch space, typically **O(n)** memory.

**There is no single best choice for every workload.** If only membership checks are needed without order, a hash set is a common choice. If iterating by sorted key is dominant, an ordered tree can be more convenient than re-sorting after every change. If insertion order is needed, use a container with that contract rather than relying on accidental behavior of an unordered container.

### Comparing "Sort Once" vs. "Maintain Sorted Continuously"

Suppose there are n elements and a report needs to be exported **once**:

~~~text
Option A: hash map -> extract keys -> sorted(keys)
    Fast daily hash lookups
    Pay O(n log n) only at export time

Option B: ordered tree map
    Each insert/search/delete typically O(log n)
    At export time, iterate O(n) by key
~~~

You cannot judge by a single call's cost alone. Consider **update frequency, report export frequency, and element count** to choose the best overall cost.

## 12. Do Not Mix Key Order, Value Order, and Report Row Order

Given a map:

~~~text
"C" -> 30
"A" -> 10
"B" -> 20
~~~

Three distinct questions:

1. **In key insertion order:** C:30, A:10, B:20.
2. **In ascending key order:** A:10, B:20, C:30.
3. **In descending value order:** C:30, B:20, A:10.

Even when a container is a **sorted map**, "sorted" usually means **by key**, not automatically by value. If you want **top products by highest sales**, sort explicitly by **sales value** or use an appropriate top-k structure.

### Example: Creating a Deterministic Leaderboard

~~~python
sales = {
    "pen": 15,
    "book": 30,
    "ruler": 15,
}

# Descending sales, tie-break by ascending product code.
ranking = sorted(
    sales.items(),
    key=lambda pair: (-pair[1], pair[0])
)

assert ranking == [
    ("book", 30),
    ("pen", 15),
    ("ruler", 15),
]
~~~

In ranked output, an **explicit tie-breaker** is usually vital so results stay identical across runs even when metrics tie.

## 13. When Iteration Order Affects Algorithm Correctness

Not every problem using sets/maps requires ordering:

- **Checking whether an ID exists:** Cares only about membership; iteration order usually does not matter.
- **Counting word frequencies:** Counts are the primary content; if printing a stable report, sort at output time.
- **Deduplicating codes while preserving user input order:** Needs first-seen order; cannot just put into an unordered set and iterate it.
- **Task scheduling:** If FIFO is needed, use a queue; if priority is needed, use a priority queue—do not use hash map iteration order as a schedule.

### 13.1. Graphs with Adjacency Sets

In a graph, neighbor collections can be stored as sets to avoid duplicate edges:

~~~python
graph = {
    "A": {"C", "B"},
    "B": {"D"},
    "C": set(),
    "D": set(),
}
~~~

If the algorithm iterates neighbors directly from a **set**, the **visited vertex set** may still be right, yet the **specific BFS/DFS traversal order** depends on set iteration order. For exercises requiring a **unique deterministic traversal order**, choose a rule such as "visit neighbors in ascending name order":

~~~python
for neighbor in sorted(graph["A"]):
    print(neighbor)

# Prints B then C; no longer depends on set order.
~~~

**Trade-off:** Sorting each vertex's neighbors adds its own cost. If vertex v has degree d(v), total sorting cost can be **O(Σ d(v) log d(v))**. Do not claim the algorithm remains linear-time just because set iteration itself is fast.

### 13.2. Computations with Multiple Valid Answers

Some algorithms may return multiple equally valid answers, such as picking **one** vertex among those tied in priority or picking **one** element satisfying a condition. To reproduce exact results, define a **tie-breaking rule** or sort inputs rather than counting on uncommitted iteration order.

## 14. Why Deterministic Order Matters for Tests, Logs, and APIs

### 14.1. Testing

A fragile test often writes:

~~~python
codes = {"C", "A", "B"}

# PRONE TO FAILURE: assumes iterating set yields one specific list.
# assert list(codes) == ["A", "B", "C"]
~~~

If only checking contents, test using **set semantics**:

~~~python
assert codes == {"A", "B", "C"}
assert len(codes) == 3
~~~

If an API **does require** ascending key output, test the **sorted output**:

~~~python
def export_codes_sorted(codes):
    return sorted(codes)

assert export_codes_sorted(codes) == ["A", "B", "C"]
~~~

**Testing principle:** Assert order only if **order is part of the contract** of the function under test.

### 14.2. Logs and Reproducible Records

Two log entries containing the same info in different key orders make visual comparison or diffing harder. When stability is needed, specify **field output order** and apply it consistently.

For JSON, do not assume "since we used a dict, every other system will compare raw JSON strings identically". JSON objects can be serialized with different key orders by different languages/libraries. When digital signatures or canonical representations are needed, use a **well-defined canonicalization rule** covering data representation, number formatting, and string rules—not arbitrary key sorting alone.

### 14.3. APIs and User Interfaces

If an API sends a product list to a client, "return the products" leaves order unspecified. The UI may display items differently across deployments.

A better contract:

~~~text
GET /products?sort=code_asc
    returns list sorted by ascending code

GET /products?sort=created_at_asc
    returns by created_at, ties broken by ascending id
~~~

An explicit contract prevents the frontend, tests, and caching layers from depending on accidental backend map ordering.

## 15. Common Mistakes to Avoid

1. **"All sets have unspecified iteration order."** False. For example, JavaScript Set and Java LinkedHashSet guarantee insertion order; Java TreeSet guarantees comparator order.
2. **"All maps follow insertion order."** False. Modern Python dict does, whereas Java HashMap and C++ unordered_map make no such promise.
3. **"Hash tables always randomize every iteration."** False. "Not guaranteed" does not mean randomized.
4. **"Insertion order is the same as sorted order."** False if inputs were not inserted in sorted order.
5. **"Sorting keys sorts the map itself."** No, `sorted(keys)` usually just creates a result list.
6. **"Updating a value counts as inserting a new key."** Not in standard map structures if the key already exists; iteration position depends on the specific contract.
7. **"Deleting and re-inserting definitely keeps the old position."** Not in common insertion-ordered maps; Python dict moves re-inserted keys to the end.
8. **"Adding the same value twice to a set creates two entries."** Not in standard sets; duplicates are determined by the container's equality relation.
9. **"TreeMap sorts by value."** By default, TreeMap sorts **by key**.
10. **"A comparator only affects display order."** In ordered maps/sets, a comparator can also determine when keys/elements are equivalent.
11. **"Python sorted can always compare any keys."** No. Mixed types may lack a common ordering; a conversion key or appropriate comparison rule is needed.
12. **"Getting the same order in 100 test runs is a language guarantee."** No. Guarantees come from API documentation/contracts, not statistics from a few runs.
13. **"To get stable order, always use sorted(set(data))."** Right only if **sorted order** is needed; if first-seen order must be kept, this discards the requirement.
14. **"Choosing an O(1) hash map makes exporting a sorted report O(1)."** No. Sorting n keys still takes work, typically O(n log n).

## 16. Process for Choosing Structures and Designing Contracts

**Step 1 — Clarify purpose:** Membership testing only, key lookup, deduplication, or producing a display list?

**Step 2 — Clarify ordering requirements:** Must you keep **first-seen/insertion order**, sort by **key**, by **value**, by **timestamp**, or is no order required?

**Step 3 — Define tie-breakers:** If two entries tie on sort key, break ties by ID, arrival time, or another rule?

**Step 4 — Pick container by guarantee:** Hash set/map when only fast membership/lookup is needed; insertion-ordered container when preserving insertion order; ordered tree map/set when frequent comparator ordering is needed.

**Step 5 — If sorted output is needed only occasionally:** You can run operations on a hash map and call **sorted(...) at export time** rather than maintaining an ordered tree on every mutation.

**Step 6 — Check end-to-end complexity:** Include lookup, insertion, deletion, deduplication, sorting, copying, and exporting; do not count lookup alone.

**Step 7 — Write contract-matched tests:** Verify **content** independent of order when order is not required; verify exact iteration sequence only if the container/API promises it.

**Step 8 — Check update and delete/re-insert behavior:** This is where insertion-ordered maps, access-ordered maps, and unordered maps often diverge.

## 17. Synthesis Example: Access Code Log

A system logs document codes accessed by users:

~~~text
Event sequence:
  DOC-C, DOC-A, DOC-B, DOC-A, DOC-C, DOC-D
~~~

Three different business requirements produce three different outputs.

### Requirement A — Need Only a Unique Set of Codes for Lookup

~~~python
events = ["DOC-C", "DOC-A", "DOC-B",
          "DOC-A", "DOC-C", "DOC-D"]

known_codes = set(events)
assert known_codes == {"DOC-A", "DOC-B", "DOC-C", "DOC-D"}

# Does another code exist?
assert "DOC-A" in known_codes
~~~

When **no order is required**, a set is appropriate. Do not treat **list(known_codes)** as an arrival-ordered list.

### Requirement B — Display Unique Codes in First-Seen Order

~~~python
first_seen = list(dict.fromkeys(events))
assert first_seen == ["DOC-C", "DOC-A", "DOC-B", "DOC-D"]
~~~

In Python 3.7+, this leverages dict's insertion-order guarantee. In Java, LinkedHashSet serves the same purpose.

### Requirement C — Export Code Report in Ascending Name Order

~~~python
alphabetical = sorted(known_codes)
assert alphabetical == ["DOC-A", "DOC-B", "DOC-C", "DOC-D"]
~~~

All three outputs are valid, yet **they answer three different requirements**. The mistake is picking one structure and expecting it to satisfy every ordering contract automatically.

## 18. Self-Check

**Question 1.** How do insertion order, sorted order, and iteration order differ?

**Question 2.** Given insertions C, A, B into an insertion-ordered set, what must the iteration order be? What about a sorted set in ascending key order?

**Question 3.** Why should we not assert that Python's **list({"C", "A", "B"})** is always **["C", "A", "B"]**?

**Question 4.** Starting from which Python language version does `dict` guarantee key-insertion order? Does reassigning the value of an existing key move it to the end?

**Question 5.** With **data = {"C": 3, "A": 1, "B": 2}**, after **del data["A"]** and then **data["A"] = 99**, what is the key order in Python `dict`?

**Question 6.** In Java, what iteration rules do `HashMap`, `LinkedHashMap` (default), and `TreeMap` follow?

**Question 7.** In C++, which structure follows comparator order: **std::map** or **std::unordered_map**?

**Question 8.** Does JavaScript `Set` share Python `set`'s behavior regarding insertion-order guarantees?

**Question 9.** Why is sorting stability insufficient to make output deterministic if the input comes from an order-uncommitted set and multiple items tie on sort key?

**Question 10.** An application must deduplicate while preserving **first-seen order**. Why is **sorted(set(data))** not a general correct answer?

**Question 11.** To report sales in descending value order, should you rely merely on the map iterating in ascending key order?

**Question 12.** For a map with n keys, how much time and extra space does creating a key list and sorting it typically take?

**Question 13.** A hash set prints A, B, C consistently in one test run. Does that prove an ascending iteration contract?

**Question 14.** In an ordered map/set, what consequence can arise if the comparator returns 0 for two different keys?

**Question 15.** If a graph stores neighbor lists as sets yet an exercise requires BFS to visit neighbors in ascending name order, what must be done? Does that add cost?

<details>
<summary>Answer Hints</summary>

1. **Insertion** is the time of first appearance; **sorted** is by comparator; **iteration** is the actual sequence returned by the iterator and depends on the container's contract.
2. Insertion order: **C, A, B**. Sorted ascending by key: **A, B, C**.
3. Python `set` **commits neither** to insertion order nor sorted order; do not test for a fixed sequence when the API does not guarantee it.
4. **Python 3.7**. Reassigning an existing key's value **does not change position**.
5. **C, B, A**, because A is re-inserted after deletion.
6. HashMap: **no order guaranteed**; default LinkedHashMap: **insertion order**; TreeMap: **by key comparator**.
7. **std::map** follows comparator order; **std::unordered_map** makes no iteration-order commitment.
8. **Not the same**: JavaScript `Set` guarantees insertion order; Python `set` does not.
9. Stable sort preserves input order among equal-key elements. If input order is uncommitted, the order among tied items in the result remains uncommitted.
10. `sorted(set(data))` **sorts by value**, losing first-seen order. Use an ordered-set structure or `dict.fromkeys` in Python 3.7+.
11. **No**. You must sort by **value**, typically with a key-based tie-breaker.
12. Typically **O(n log n)** sorting time and **O(n)** space for the created key list.
13. **No**. One observed run does not substitute for an API documentation guarantee.
14. The structure may treat the two keys as **equivalent**, causing one key not to become a separate entry or updating an existing value instead of inserting.
15. Iterate **sorted(neighbors)** or use an ordered representation; sorting adds cost, typically **O(d log d)** where d is the vertex's neighbor count.

</details>

## Takeaways

**Sets and maps have no single universal ordering rule across all languages.** Some structures iterate in **insertion order**, some iterate by **comparator**, and some **make no order commitment**. "No commitment" does not mean "must be random": what is forbidden is **relying on an accidentally observed order**.

When deterministic output is needed, **choose the right container or sort explicitly** with a clear tie-breaking rule. Select structures based on real requirements: **fast lookup/membership**, **preserving occurrence order**, or **maintaining sorted key order**; then evaluate invariants and total **time and space** costs across search, insertion, deletion, iteration, and export.
