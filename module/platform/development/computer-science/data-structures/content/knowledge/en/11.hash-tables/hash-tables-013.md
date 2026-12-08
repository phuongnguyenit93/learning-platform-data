# Mutating Keys After Insertion and the Risk of Unreachable Data

A program uses a **hash table** to store profiles by employee code. Initially, the key object has code `"E101"` and the program inserts `key → profile` into the table. Later, another component mutates the code attribute inside **that same key object** to `"E202"`. The table still holds the inserted entry, yet calling `get(key)` can report **not found**. Worse, a subsequent insert can create an extra entry that logically ought to have been a duplicate key.

The bug lies in the **representation invariant**: a hash table chooses storage positions and search paths using `hash(key)`, while using **equality rules** to distinguish keys. If the information forming the hash or equality changes **while the key sits inside the table**, old entries are not automatically reorganized. Holding a pointer to the exact same object does not mean the hash table can still find the object under that key.

This lesson belongs to the **Hash Tables** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds data structure foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/memory complexity to pick suitable structures. Here we focus on **mutable keys**, consequences for lookup/insert/delete, designing stable keys, and safe remediation steps.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe why a hash table relies on both **hash values** and **equality rules** when finding keys.
2. State the invariant **equal keys must have compatible hashes**, along with the requirement that keys keep stable hash/equality during storage.
3. Explain why mutating a field participating in `hash` or `equality` after insertion can cause `get`, `contains`, and `remove` to misbehave.
4. Distinguish **mutating a value** from **changing an identifier (key)** and from **mutating attributes unrelated to identity**.
5. Point out risks when using custom objects as keys in Python `dict`, Java `HashMap`, and C++ `std::unordered_map`.
6. Apply safe key replacement via **conflict checking, deleting the old key, and inserting the new key**, rather than abruptly mutating the key object.
7. Check edge cases yourself: composite keys, text normalization, cached data, secondary indices, and concurrent access.

## 2. Recap: how does a hash table find a key?

A hash map stores `(key, value)` pairs. For a key `k`, the basic steps during lookup are usually:

1. Compute `h = hash(k)`.
2. Use `h` and table capacity to identify the **candidate region/bucket or sequence of slots**.
3. Compare `k` against candidate keys using **equality**.
4. If an equivalent key is found, return that entry's value; once all candidate locations are exhausted, report missing key.

Simplified example using a bucket index:

\[
\mathrm{bucket}(k)=\mathrm{hash}(k)\bmod m,
\]

where `m` is the bucket count. This is an **illustrative model**, not the exact locating algorithm of every library. Some implementations use open addressing, bit masks, mixed hashes, or extra metadata; yet the general principle stays: **lookup must use information consistent with what was used on insertion**.

```text
At insertion:
key.code = "E101"
hash(key) ────────▶ bucket 2 ──▶ [key → profile]

After mutating the same key object:
key.code = "E202"
hash(key) ────────▶ bucket 6 ──▶ entry not found

Meanwhile the old entry may still be sitting in bucket 2.
```

If the key's hash shifts from pointing to bucket 2 to pointing to bucket 6, lookup **does not automatically move the old entry to the new bucket**. Depending on the algorithm, even when hash stays unchanged while equality changes, the structure can still violate the unique-key rule.

## 3. Core invariant: hash, equality, and stability

In a hash map, the critical condition is:

\[
\boxed{a \equiv b\ \Longrightarrow\ \mathrm{hash}(a)=\mathrm{hash}(b)}.
\]

Here `a \equiv b` means two keys are considered equal by the map. The converse **does not hold**: equal hashes do not mean equal keys, because **hash collisions** are normal.

For an inserted key `k`, a **temporal invariant** is also required:

> Throughout the entire time `k` serves as a key in the table, the information determining `hash(k)` and comparisons between `k` and other keys must remain stable under the table's contract.

In other words, the table must be able to use the **same identifying meaning** to locate the entry at insertion time and at later lookup time.

### What is allowed to change?

| Component | Can it mutate while the entry sits in the map? | Explanation |
|---|---|---|
| **Value** of the key–value pair | Usually **yes**, per API | The table locates entries by key, not by value |
| Field of key object **participating in hash/equality** | **Must not be mutated directly** if it changes results | Breaks search position or key relation |
| Key field **not participating in hash/equality** | Possibly, if API and ownership allow | Does not alter key identification |
| Independent copy of a key not in the table | Yes | Does not affect stored keys, if truly separate |
| External hash/equality/comparator rules | Must not change in ways altering stored key meanings | Table does not re-index automatically when rules change |

**Not every object has to be strictly immutable.** What is required is that **the portion of state participating in key identification** does not mutate while the object sits in the table. Still, using **immutable key types** usually enforces this rule more easily and with fewer bugs.

## 4. Progression of a bug: insert, mutate, failed lookup

Suppose a table has `m=8` buckets and employee codes are integers. To make tracing easy, use illustrative hash `h(k)=k.code`:

```text
Step 1 — insert:
key.code = 11
bucket = 11 % 8 = 3

bucket 3: [key → "An"]

Step 2 — mutate directly:
key.code = 20
Note: neither delete nor re-insert was called on the table.

Step 3 — lookup:
bucket = 20 % 8 = 4

bucket 4: no matching entry
bucket 3: still holds reference to key
```

The surprise is that **the table can still hold an entry** (size unchanged), yet `get(key)` fails to find it. This is a **lookup-stranded key**, not necessarily data freed or missing from memory.

**Whether it manifests visibly depends on implementation**: allocator, hash mixing, bucket structure, and optimizations like fast-path identity comparison can affect a single query's outcome. Yet once hash/equality of a key changes while in the table, **there is no longer any guarantee** that lookup, insert, and delete uphold the original contract.

## 5. Python example: a hashable key that can still mutate

Types like Python `list` and `dict` cannot be used directly as `dict` keys. Yet a **custom class** can define `__hash__` and `__eq__` over mutable fields, creating subtle bugs.

```python
class EmployeeKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return hash(self.code)

    def __eq__(self, other):
        return (
            isinstance(other, EmployeeKey)
            and self.code == other.code
        )


key = EmployeeKey(11)
employees = {key: {"name": "An"}}

print(len(employees))            # 1
print(employees[key])            # {'name': 'An'}

key.code = 20                    # WRONG: mutating field used in hash/equality.

# From here on, DO NOT rely on:
# employees[key]
# key in employees
# del employees[key]
# behaving as they did before the key mutation.

print(list(employees.items()))   # The entry may still appear when iterating.
```

In a standard hash table, `employees[key]` after changing the code can raise `KeyError`, even though `len(employees)` stays `1` and iterating `items()` still shows the key object.

**Key observation:** variable `key` still points to **the exact same object**, yet that object's hash is no longer the hash used during insertion. **Preserving identity does not rescue a key whose hash semantics changed.**

### Why is checking "has `__hash__`" insufficient?

An object can support `hash(key)` and still be a **badly designed key**. Hashability is only a mechanical check; it does not guarantee that:

- The hash will not change over time.
- Equality does not depend on a mutable global variable.
- Two objects considered equal always share the same hash.
- Equality stays reflexive, symmetric, and transitive over the intended key domain.

Check the **temporal contract**, not just whether insertion works at one instant.

## 6. Constant hash with mutating equality still breaks

Mutating a field used in equality can break logic even when the hash value **does not change**. The next example intentionally sets every key's hash to `0`, showing the issue is independent of switching buckets:

```python
class ConstantHashKey:
    def __init__(self, label):
        self.label = label

    def __hash__(self):
        return 0

    def __eq__(self, other):
        return (
            isinstance(other, ConstantHashKey)
            and self.label == other.label
        )


left = ConstantHashKey("A")
right = ConstantHashKey("B")
data = {left: 1, right: 2}
print(len(data))                 # 2: A and B initially differ.

right.label = "A"               # Two stored keys are now equal.
print(left == right)             # True
print(len(data))                 # 2: table does not auto-deduplicate entries.
```

This is a **violation of the logical unique-key invariant**: two objects treated as the same key by the new equality coexist as two entries created when they differed. Values read back can depend on search path and internal table state; you can no longer rely on picking one of the two values as a business rule.

**Conclusion:** having each key keep a "stable" hash is not enough; **the equality relation among stored keys must also stay stable**. The case above has constant collisions due to fixed hash, yet the **root cause breaking uniqueness** is mutating key equality after insertion, not merely that collisions happened.

## 7. Data stays in RAM yet becomes unusable via API

After wrongly mutating a key, programmers sometimes observe:

| Observation | Can it happen? | What to understand? |
|---|---|---|
| `len(map)` stays at old count | Yes | Stored entry was not automatically removed |
| Iterating `items()` still sees old pair | Yes | Structure traversal differs from hash-based lookup |
| `get(key)` misses | Yes | Search slot from new hash/equality mismatches stored slot |
| `remove(key)` fails to delete | Yes | Deletion also must locate the entry by key |
| Re-inserting same key object grows `size` | Possible, depends on implementation | Table may treat key as a new entry along a different search path |
| Using old code retrieves right entry | Should not be assumed | Stored key object itself changed state |
| Auto-`rehash` will always heal data | Not guaranteed | Table has no obligation to repair user contract violations |

**Do not treat iterating `items()` or flipping the key attribute back as a general recovery procedure.** They may aid diagnostics in a specific program, yet reliable recovery means **restoring from a canonical dataset, ensuring valid keys, and rebuilding indices** under controlled policy.

If two entries have become equal keys, explicitly decide which value to keep, whether to merge, or whether to error. A hash table cannot infer business intent.

## 8. Directly unmodifiable keys vs. indirectly mutable keys

Some languages/libraries try to prevent the bug at the type level. For example, keys in C++ `std::unordered_map` sit inside pairs with `const Key`, so normal APIs **forbid directly mutating the key object through an iterator**.

Even so, outer `const` does not always protect all state tied to identity:

- A key can contain a **pointer** to another object; the target data may still be mutated.
- Hash/equality might read **external config**, counters, or a changing locale.
- A custom type might carry mutable interior state outside the API's expectation.
- Casting away type safety or mutating memory directly can break container invariants.

The crux remains that **state observed by hash and equality must stay stable**, not merely that the key object looks `const` or bears a label like "immutable".

## 9. Java example: HashMap with a mutable key field

Java `HashMap` uses `hashCode()` and `equals()` on keys. If those methods rely on a mutable field, the following code demonstrates the same risk:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

class EmployeeKey {
    private String code;

    EmployeeKey(String code) {
        this.code = code;
    }

    void setCode(String newCode) {
        this.code = newCode;
    }

    @Override
    public boolean equals(Object obj) {
        if (!(obj instanceof EmployeeKey)) {
            return false;
        }
        EmployeeKey other = (EmployeeKey) obj;
        return Objects.equals(code, other.code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

class Demo {
    public static void main(String[] args) {
        EmployeeKey key = new EmployeeKey("E101");
        Map<EmployeeKey, String> employees = new HashMap<>();

        employees.put(key, "An");
        System.out.println(employees.get(key));  // An

        key.setCode("E202");  // WRONG: changing key identity while stored.

        // From here on, get/remove outcomes are no longer guaranteed.
        System.out.println(employees.size());    // May still be 1.
    }
}
```

In a typical `HashMap` implementation, the key's hash code is used when placing the entry in a bucket; mutating `code` afterward does not automatically relocate the entry. `get(key)` may return `null` after mutation. Note that `null` can also be a valid value in some maps, so treating `null` as proof of "definitely absent" must follow the API contract.

### Better practice in Java

For IDs used as keys, prefer **`String` or an immutable value-object type**, for example:

```java
Map<String, String> employees = new HashMap<>();
employees.put("E101", "An");

// If business logic genuinely renames the identifier:
String value = employees.remove("E101");
if (value != null) {
    employees.put("E202", value);
}
```

This is the basic key-replacement pattern; it must be extended if `null` is a valid value, conflicts can happen on the target key, or multiple threads update concurrently. Key replacement needs **existence checking and atomicity policies** fitting the context.

## 10. C++ std::unordered_map: don't hash mutable external data

`std::unordered_map<Key, T>` stores keys inside the container as the `const Key` part of each entry. That prevents ordinary key mutation through an iterator:

```cpp
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> ages{
        {"E101", 25},
        {"E202", 30}
    };

    auto it = ages.find("E101");
    if (it != ages.end()) {
        it->second = 26;         // OK: mutating value.
        // it->first = "E303";   // Invalid: key is const.
    }

    ages.erase("E101");          // Delete under old key.
    ages.emplace("E303", 26);    // Insert under new key.
}
```

`first` is the key, and `second` is the value. To change a key, **erasing the old entry and inserting the new entry** is the direct API path. If moving a large value is expensive, consider **node handle** APIs such as C++17 `extract`, modifying the key on the extracted node, and calling `insert` back. Handle the case where reinsertion **fails due to a duplicate key**, ensuring the node is not lost on error.

### "`const` key" does not protect indirect relations

Suppose the key is a pointer to `Employee` and the hash function **reads `employee.code` directly** from the pointed-to object. When `code` mutates, the hash of **the pointer as a business key** changes even though the pointer's memory address did not. The bug is **hashing/comparing mutable external state**.

If the goal is identifying by **object address**, use identity-based hash/equality policies. If the goal is identifying by **employee code**, store a **stable copy of the code** as the key; do not use a pointer and hash mutable attributes of the target object.

## 11. JavaScript Map: object keys compared by identity

Not every structure called a "map" identifies keys the same way. In JavaScript, `Map` compares object keys by **identity** (same object reference), rather than hashing inner properties automatically.

```javascript
const key = { code: "E101" };
const employees = new Map();

employees.set(key, "An");
key.code = "E202";

console.log(employees.get(key));                 // "An"
console.log(employees.has(key));                 // true
console.log(employees.get({ code: "E202" }));    // undefined
```

In this example, mutating `key.code` **does not break lookup via the same `key` object**, because key identity is **object identity**, not the `code` content. Yet if the application needs to look up using **a fresh object carrying the same code**, this design fails that requirement.

For mapping by employee code, `Map<string, Value>` with string ID keys is usually clearer:

```javascript
const employees = new Map();
employees.set("E101", { name: "An", department: "ENG" });

// Value properties can mutate without changing the key.
employees.get("E101").department = "OPS";
console.log(employees.get("E101").name); // "An"
```

**Lesson:** "mutating a key object" breaks the structure only when it changes **how the structure identifies the key**. In an identity-keyed map, mutating attributes unrelated to identity may be lookup-safe, yet still cause **business** bugs if others think `code` is the logical key.

## 12. When can you mutate an object while it serves as a key?

Separate **identifying state** from **data state**. For example:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class EmployeeId:
    branch: str
    code: str


@dataclass
class EmployeeProfile:
    name: str
    department: str


records = {
    EmployeeId("HN", "007"): EmployeeProfile("An", "ENG")
}

# Mutate value: safe for key locating.
records[EmployeeId("HN", "007")].department = "OPS"
print(records[EmployeeId("HN", "007")].department)  # OPS
```

`EmployeeId` is an **immutable composite key** type. `EmployeeProfile` is a mutable value whose changes do not affect key lookup locations.

**Limitation of `frozen=True`:** it blocks normal attribute reassignment on the dataclass, yet does not make nested inner objects deeply immutable. In the example, both key fields are `str`, which are immutable, so it works. If a key field holds a list or custom mutable object, inspect deeper; a `frozen` type holding an unhashable field may not even work as a key.

### If you need to "change the code", that is a key change, not a value edit

Suppose employee `("HN","007")` has their code changed to `("HN","008")`. The right rule is **migrating the mapping** from the old key to the new key, after verifying the target code does not already belong to another employee. That is a business operation with potential conflicts and must be done **explicitly**.

## 13. Safe key-replacement workflow: check, delete old, insert new

When an index disallows duplicate keys and the map is the primary store, you can follow:

1. Keep the **old key valid**; do not mutate it beforehand.
2. Construct the **new immutable key** using consistent normalization and equality rules.
3. Verify the old key exists and the new key does not conflict.
4. Retrieve the old entry's value.
5. Delete the old mapping and insert the new mapping.
6. If secondary indices or external systems exist, update them as **one consistent unit**.

Python example:

```python
def rename_key(index, old_key, new_key):
    if old_key not in index:
        raise KeyError(f"Old key not found: {old_key!r}")
    if old_key == new_key:
        return
    if new_key in index:
        raise ValueError(f"Target key already exists: {new_key!r}")

    # Assumes single-threaded dict, valid immutable keys,
    # no concurrent mutation, and value reference can be moved directly.
    value = index[old_key]
    del index[old_key]
    index[new_key] = value


index = {
    ("HN", "007"): {"name": "An"},
    ("HN", "009"): {"name": "Bình"},
}

rename_key(index, ("HN", "007"), ("HN", "008"))
print(index[("HN", "008")])  # {'name': 'An'}
print(("HN", "007") in index)  # False
```

This function illustrates **semantics**; it **does not provide an atomic transaction** or rollback if allocation fails while inserting the new key. In databases or multithreaded systems, use **transactions**, locks, or atomic operations fitting the store's contract. If data must stay intact across mid-way failures, build/validate the new structure or use a stronger key-migration primitive.

**Never invert the order to "mutate key first, then delete"**: once the identifying field is mutated, `remove(old_key_object)` may no longer locate the old entry.

## 14. How do you recover if a key was already wrongly mutated?

Once a key object is discovered to have changed hash/equality while sitting in a table, no generic `get` or `rehash` call is guaranteed to fix every case. A reliable recovery path is:

1. **Halt writes** to the affected table or isolate it.
2. **Collect data from a trusted source**, such as a primary record store or a backup with stable identifiers. If you must iterate the corrupted table to salvage entries, note that this is implementation-dependent recovery, not a universal guarantee.
3. **Normalize and verify uniqueness** under final key rules, resolving conflicting records.
4. **Build a fresh hash table** using immutable keys or stabilized hash/equality state.
5. **Swap out the old table** consistently with related indices and system reads.

This differs from "mutating the object's hash one more time to find it": that might work by luck in one specific implementation, yet is **not a safe system strategy**.

### Why rebuild fresh rather than patching in place?

If keys mutated, the current table may simultaneously have wrong **bucket positions**, **multiple entries now considered equal**, and conflicting old/new values. Rebuilding a fresh table from **canonical stable keys** makes explicit:

- How many genuinely distinct keys exist?
- Which element wins if duplicates occur?
- Should conflicts be logged or audited?
- Which secondary indices must be rebuilt?

That shifts from **fragile local patching** to **verifiably re-establishing invariants**.

## 15. Composite keys: mutating one field can break the hash too

Composite keys often have the form `(branch, employee_id)`. Either component can be identifying information:

```text
("HN", "007")  → profile A
("HCM", "007") → profile B
```

Using a tuple of immutable `str` values is safer than a mutable object whose hash reads two editable fields. Both components must be fixed **before insertion** and used consistently on lookup.

```python
employees = {
    ("HN", "007"): {"name": "An"},
    ("HCM", "007"): {"name": "Bình"},
}

# Edit name — value, key unchanged:
employees[("HN", "007")]["name"] = "An Nguyễn"

# Change code — explicit key migration:
rename_key(employees, ("HN", "007"), ("HN", "008"))
```

Do not convert `"007"` into integer `7` if leading zeros are part of the business identifier. Do not arbitrarily `casefold`/`strip` keys if system rules distinguish casing or whitespace. Any key normalization can merge records; use the exact same policy on insert, lookup, and key change.

### Mutable types nested in a tuple are not automatically safe

Python tuples are **fixed in their element slots**, yet if a tuple contains a **custom object** whose `__hash__` reads mutable state, the tuple's hash can still change alongside the inner object. **Outer-shell immutability does not imply hash-semantic immutability of every component.**

## 16. Dictionaries, caches, and reverse indices

Key-mutation bugs are especially hazardous in systems combining multiple data structures.

### Hash-table-backed caches

A cache can store `request_key → result`. If the key relies on a request object mutated while the entry sits cached, later cache checks can produce **false cache misses**, insert logically duplicate entries, and waste memory.

Preventive measures:

- Build an **immutable canonical key** from result-determining parameters, e.g., a tuple of immutable codes or a frozen key struct.
- Do not pass shared mutable objects directly into maps when hash/equality read those attributes.
- When key-forming parameters change, **create a new key** instead of mutating the old key object.

### LRU cache: map and doubly linked list

An LRU cache often pairs `hash map: key → node` with a doubly linked list to track recency. If a key is mutated directly:

1. The hash map may fail to find `node` by key.
2. The LRU node still remains in the linked list.
3. Evicting the tail node may fail to delete the matching map entry, desynchronizing the two structures.

Thus **stable keys are required to keep synchronization invariants** between hash map and linked list. Evicting a cache entry must delete both map entry and linked node; changing a key must update all structures under the same policy.

### Graphs: hash map mapping vertex identifiers

One graph representation is `vertex_id → adjacency_list`. Mutating the ID of an object serving as a key can turn edges referencing the old ID into **logically dangling references**. Better yet, use **immutable IDs** for vertices while keeping mutable display names or attributes in attached vertex data.

## 17. Concurrency: stable keys alone are still not enough

Even when every key is immutable, multithreaded programs still need **synchronization** so two insert/delete operations do not interleave wrongly.

For instance, two threads both try migrating code `"E101"` to `"E202"`:

- Thread A checks `E202` does not exist.
- Thread B inserts `E202`.
- Thread A proceeds to delete `E101` and insert `E202`.

Without an atomic protocol, A can **overwrite B's entry**, lose data, or violate business rules.

**A per-operation thread-safe hash map** does not automatically make `contains → remove → put` an **atomic transaction**. When uniqueness matters, use locks, transactions, or atomic composite operations per the store's contract.

Additionally, one thread **mutating fields of a mutable key** while another reads them for hash/equality can create a **data race** in languages requiring synchronization, or inconsistent observations. The safest approach is **never mutating identifying state of a key sitting in a map**.

## 18. Impact on complexity and performance

With `n` key–value pairs and a suitable hash function, a hash table typically offers:

| Operation | Commonly analyzed cost | Condition |
|---|---|---|
| `get(key)` | Expected `O(1)` | Valid hash/equality, controlled load, O(1) key hash/comparison in model |
| `put(key,value)` | Expected `O(1)` or suitable amortized with rehashes | Occasional `O(n)` redistribution |
| `remove(key)` | Expected `O(1)` | Locates valid key |
| Iterate `n` entries | `\Theta(n)` | Each entry visited once |
| Rebuild index of `n` entries | Expected `O(n)` | Suitable hash/comparison and allocation cost |

If keys are strings of length `L`, **computing hash from content** usually takes `O(L)` if not already safely cached. Then do not interpret `O(1)` as absolute time independent of key length.

**Once a key has mutated, these performance guarantees no longer pertain to retrieving the right entry**: a `get` running very fast and returning "not found" is still wrong on **correctness**. First priority is **maintaining hash/equality invariants**; speed optimizations only matter afterward.

### How expensive is replacing a key?

In a standard hash map model, **deleting a valid key and inserting a new key** takes expected `O(1)` for the map operations, yet may also involve:

- Detecting conflicts on the new key.
- Updating multiple secondary indices.
- Rehashing if the table grows.
- Copying or moving large values.
- Transactional updates in external storage.

Therefore, never equate "mutating an object attribute in `O(1)`" with "safely changing key identity in unconditional `O(1)`".

## 19. Misconceptions and common mistakes

| Misconception/mistake | Why is it wrong? | Prevention |
|---|---|---|
| "Holding a reference to the same object guarantees `get` succeeds" | Search path uses hash/equality, not only identity | Keep identifying state immutable |
| "Keeping only the hash constant is enough" | Equality among keys can still change | Keep equality relation stable too |
| "Two keys with equal hashes are the same key" | Collisions differ from duplicate keys | Use equality to distinguish |
| "Any hashable Python object is safe as a key" | `__hash__` can depend on mutable fields | Use immutable key types honoring the contract |
| "Mutating value and mutating key are the same" | Values do not govern search slots; keys do | Only mutate values when data changes |
| "`const Key` in C++ protects data pointed to by pointer keys" | Element `const` does not freeze external state | Do not hash mutable external data |
| "Every Map with object keys behaves like Python dict" | JavaScript `Map` compares object keys by identity | Check each API's equality contract |
| "Mutate key first, then remove later" | After mutation, `remove` may fail to find the entry | Remove using the still-valid old key before changing |
| "Just calling rehash fixes a corrupted table" | No guarantee of recovering mutated keys | Rebuild from trusted canonical data |
| "If `get` returns none/null, the key is definitely absent" | Null can be a valid value; broken keys also cause false misses | Separate missing/value, preserve invariants |
| "Thread-safe individual map ops make key replacement atomic" | Check/delete/insert is multi-step | Synchronize or use transactions |
| "If memory isn't leaking, there's no bug" | Entry stays in RAM yet cannot be retrieved properly | Test retrievability, not just size |

## 20. Checklist when designing hash-table keys

Before using a type as a key, ask:

1. **What is the key's identity?** Immutable ID, tuple of fields, or object identity?
2. **Which fields does equality compare?** Are any time-varying fields missing or accidentally included?
3. **Is hash compatible with equality?** Do two equal keys always share the same hash?
4. **Are those fields mutable?** If so, how do we ensure no mutation occurs while stored in the table?
5. **Does external state affect it?** Locale, config, pointed-to data, clock, or globals?
6. **Is the key type reasonably deeply immutable?** Could a tuple/frozen object hold dangerous mutable parts?
7. **When changing IDs, what does the API do?** Delete–reinsert, conflict checks, index updates, rollback?
8. **Is there a consistent normalization policy?** Case, Unicode, leading zeros, whitespace?
9. **Are duplicate records possible after key replacement?** Reject, merge, or overwrite per rules?
10. **Can missing-key results be confused with valid values?** Use `None`, `null`, or a dedicated sentinel?
11. **Do multiple components hold the key?** Caches, LRUs, graphs, database indices stayed synced?
12. **Is concurrency present?** Does key migration need atomicity/transactions?

## 21. Practice exercises

**Exercise 1 — Locating buckets.** In an illustrative hash table `bucket(k)=k.code % 8`, which bucket is a key with `code=11` inserted into? If `code` is mutated to `20` without delete/re-insert, which bucket does lookup start at?

**Hint:** Inserted at bucket `11%8=3`; after mutation, lookup starts at bucket `20%8=4`. Since the entry sits at bucket 3, lookup may fail to find it.

**Exercise 2 — Safe mutation?** A map uses string `employee_id` as key; value is `{"name":"An","department":"ENG"}`. Does changing `department` to `"OPS"` change the key's hash?

**Hint:** No, if hash/equality depend solely on string `employee_id`. Mutating value leaves key search position unchanged.

**Exercise 3 — Equality changes while hash stays fixed.** Two key objects always hash to `0`, and equality compares `label`. Initially their labels are `"A"` and `"B"`, both inserted. If the second label is mutated to `"A"`, which invariant can break?

**Hint:** Two entries are now considered the same logical key even though `size` may still be 2; uniqueness and lookup semantics become unreliable.

**Exercise 4 — Reading buggy Python code.** A class has both `__hash__` and `__eq__` using field `code`. Code builds `d={key:value}` and then changes `key.code`. Why is `key in d` not guaranteed to return `True`?

**Hint:** The hash computed during lookup can differ from the hash used when placing the entry originally; entries do not relocate buckets automatically.

**Exercise 5 — Composite keys.** Need to identify employees by `(branch, employee_id)`. Choose between (a) a tuple of two immutable strings, (b) a mutable object with two fields used for hashing. Which preserves invariants more easily?

**Hint:** (a) is usually safer when the strings and tuple are immutable. With (b), you must ensure neither field mutates while stored.

**Exercise 6 — Key migration.** A map holds `("HN","007") → profile` and needs to rename it to `("HN","008")`. Write the required steps, including handling when the target code already exists.

**Hint:** Check source exists; check target does not collide; save value; delete source while old key is valid; insert new key; sync related indices. Use a transaction if atomicity is needed.

**Exercise 7 — JavaScript.** Given `const key={code:"A"}; const m=new Map([[key,1]])`, does mutating `key.code="B"` lose the value on `m.get(key)`? What about `m.get({code:"B"})`?

**Hint:** `m.get(key)` still returns 1 because it uses identity. The new object `{code:"B"}` has a different reference so it is not the same key; result is `undefined` since no matching entry exists.

**Exercise 8 — LRU cache.** A cache maintains `Map<key,node>` and a doubly linked list. If a key mutates so the map cannot find the node, name two invariants affected.

**Hint:** Key-to-node lookup accuracy and synchronization between map entries and nodes in the linked list. Evicting a node must remove the matching key from the map.

**Exercise 9 — Finding a design flaw.** `EmployeeKey.__hash__` hashes `employee_id`, yet `__eq__` compares both `employee_id` and `display_name`. `display_name` is mutable. What risk exists even though `hash` never changes?

**Hint:** Equality among stored keys can change after insertion, breaking uniqueness or lookup semantics. Move `display_name` into the value if it is not part of identity, or ensure fields in equality are also stable.

**Exercise 10 — Recovery policy.** A table already contains mutated keys and two entries now compare equal under equality. Can calling `rehash` alone decide which entry to keep?

**Hint:** No general guarantee. Collect trusted data, resolve duplicates per business policy, and rebuild the map using stable keys.

## 22. Summary

**A hashable key is not automatically a safe key.** Hash tables depend on **hash and equality** to organize data. If the information forming them mutates **after a key is inserted**, the table does not adjust entry positions automatically, so `get`, `contains`, or `remove` can fail to find data even though the entry remains in the structure. Even when hash does not change, mutating equality can turn two stored entries into **logically duplicate keys**.

The durable solution is **keeping key identity stable**: use ID strings, integers, or immutable composite keys; put changeable attributes in the **value**; and when identity genuinely changes, run **conflict check, delete old key, insert new key**, with synchronization/transactions as needed. Differences across Python `dict`, Java `HashMap`, C++ `unordered_map`, and JavaScript `Map` underscore the need to verify the **key-identification contract** of whichever API you use.

Preserving this invariant is a prerequisite for harnessing a hash table's expected `O(1)` lookup without sacrificing correctness. It also keeps structures built atop hash tables — such as **sets, LRU caches, ID indices, and graph vertex lookup tables** — consistent, safe, and maintainable.
