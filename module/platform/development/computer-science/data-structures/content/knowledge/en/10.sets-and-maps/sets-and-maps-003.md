# Insert, Update, Lookup, and Delete by Key

> **Chapter:** Sets and Maps  
> **Course:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

When managing student scores, order statuses, or lists of processed codes, we often need to answer questions such as: "Does this key already exist?", "What is its corresponding value?", "If the key already exists, how should it be modified?", "If we want to remove a key, what should the post-operation result be?". Those are the core questions of **sets** and **maps** (*dictionaries*).

An "insert" operation is **not necessarily the same** as an "update" operation, and both differ from an "insert or overwrite" (*upsert*) operation. One API may reject duplicate keys; another silently overwrites; a third returns a signal indicating whether the key already existed. Without understanding the contract clearly, a program may lose data or fail to distinguish an absent value from a valid `None` value.

In the `COMPUTER_SCIENCE_DATA_STRUCTURES` course, this topic connects arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. The goal of this lesson is to **properly specify the four key-based operations**, understand representation invariants, analyze time/space complexity, and choose among hash tables, balanced trees, sorted arrays, or direct addressing.

## 1. What Distinguishes a Set from a Map?

### 1.1. Set: Only Cares Whether a Key Belongs to the Collection

A set `S` is a collection of **distinct** elements. The core operations are:

```text
contains(S, key)  → true or false
add(S, key)       → place key into the set
remove(S, key)    → remove key from the set
```

Example:

```text
S = {"CS101", "CS102", "CS103"}

contains(S, "CS102") = true
contains(S, "CS999") = false

add(S, "CS102")
S remains {"CS101", "CS102", "CS103"}
```

Adding a key that is already present **does not create a duplicate element**. A set is a good choice when the question to answer is simply **"is it present or not?"**, such as a list of logged-in accounts or the visited vertex set of a graph algorithm.

### 1.2. Map: One Key Identifies One Value

A map `M` is a *partial* mapping from a key set `K` to a value set `V`:

\[
M: K \rightharpoonup V.
\]

At any point in time, each **existing** key is associated with **exactly one value**. A map can be represented as pairs:

```text
M = {
    "CS101": 25,
    "CS102": 30,
    "CS103": 18
}
```

Here `"CS101"` is the **key**, while `25` is the **value**. The key is the object used to identify the target entry; the value is the data stored in that entry. Two different keys **can** share the same value:

```text
"CS101" → 25
"CS104" → 25
```

Keys must be unique **within the map**, but **values are not required to be unique**.

### 1.3. Domain and Length

Denote `dom(M)` as the set of keys currently stored by the map:

\[
\operatorname{dom}(M)=\{k\in K\mid M(k)\text{ is defined}\}.
\]

The number of entries in the map is `n = |dom(M)|`. A key may belong to the domain of possible keys `K` yet **not yet reside in** `dom(M)`. In that case, a key-based read operation must have a contract for handling "not found".

**Example:** a new student may have a valid ID `"HS900"` that has not yet been entered into the gradebook. This does not mean their score is automatically 0; it means the key **does not yet exist** in the map.

| Structure | What does it store? | What is the element count? | Primary question |
|---|---|---|---|
| Set `S` | Distinct keys/elements | `|S|` | "Does `k` belong to `S`?" |
| Map `M` | Key → value pairs | `|dom(M)|` | "What is `M[k]`, if `k` is present?" |
| Multiset / multimap | A key may have multiple occurrences or multiple values, depending on API | Per specific policy | "How many occurrences / how many values?" |

This lesson primarily discusses **sets and maps without duplicate keys**. `multimap` containers or structures storing a list of values per key have different contracts and should not be conflated during analysis.

## 2. What Does "By Key" Mean for Identifying an Entry?

We must distinguish the **key** from the **physical storage location**. In an array, an element is usually accessed directly via an integer index `i`. In a map, the operation:

```text
lookup("CS102")
```

does not require the caller to know which bucket, tree node, or array slot holds that entry. **The map ADT hides representation details**: just pass the key in and receive the result or an error signal.

### 2.1. Key Equality Rules

For a set/map to work properly, we must define when two keys are considered **the same key**.

For example, if keys are case-sensitive strings:

```text
"abc"  differs from "ABC"
```

If the system wants to treat them as one, it must **normalize keys** consistently before writing and looking up, for instance using `casefold()` for an appropriate case-insensitive policy. Do not automatically assume every system treats them alike.

For **hash tables**, there is also an important condition:

\[
a=b \implies hash(a)=hash(b).
\]

The converse is **not required**: two distinct keys may share the same hash code (*hash collision*). Therefore, a hash code is not a unique identifier, and the algorithm must check key equality after locating the candidate group.

For **ordered search trees**, key comparison must form a consistent ordering relation (such as a total order or a comparator conforming to the container's contract). A key should not be modified in a way that changes its ordering while inside the tree.

### 2.2. Do Not Confuse Keys with Values

Suppose:

```text
M = {
    "A": 100,
    "B": 100,
    "C": 200
}
```

The operation `remove(M, "B")` deletes the entry with **key "B"**, not every entry whose value equals `100`. After deletion:

```text
M = {"A": 100, "C": 200}
```

If a problem requires "find all entries with value 100", a normal map **does not automatically have a value index**. You may have to scan `O(n)` entries or build a secondary index `value → set of keys`. A secondary index increases memory usage and must be updated whenever values change.

## 3. The Four Basic Operations and Their Contracts

To avoid ambiguity, this lesson separates **insert**, **update**, **lookup**, and **delete** by key. Some libraries provide a combined operation, so when analyzing one must state the exact semantics.

Assume the current map is `M`, the target key is `k`, and the new value is `v`.

### 3.1. Insert Only When Key Is Absent — `insert_if_absent(k, v)`

**Precondition** for the "insert only if absent" version: `k ∉ dom(M)`.

**Postcondition** upon success:

\[
\operatorname{dom}(M')=\operatorname{dom}(M)\cup\{k\},
\quad M'[k]=v.
\]

For all old keys `j ∈ dom(M)`, `M'[j]=M[j]`. Adding one key must not inadvertently overwrite other values.

Example:

```text
Before: {"A": 10, "B": 20}
insert_if_absent("C", 30)
After:  {"A": 10, "B": 20, "C": 30}
```

If `k` **already exists**, an explicit policy is needed:

- **Reject** and keep the map unchanged, possibly raising an error.
- **No-op** and return `False` to indicate no new entry was created.
- **Switch to overwrite** — though then it is no longer pure "insert-if-absent"; it becomes *upsert*.

### 3.2. Update the Value of an Existing Key — `update_existing(k, v)`

**Precondition:** `k ∈ dom(M)`.

**Postcondition:**

\[
\operatorname{dom}(M')=\operatorname{dom}(M),\quad M'[k]=v.
\]

All other keys `j ≠ k` retain their values. This operation **replaces the value of an existing entry** and does not increase the entry count.

```text
Before: {"A": 10, "B": 20}
update_existing("B", 99)
After:  {"A": 10, "B": 99}

|dom(M)| remains 2
```

If key `"B"` does not exist, an *update-existing* function should report "not found" or return a failure signal; **do not auto-create a new key**, unless the contract states otherwise.

### 3.3. Combined Insert or Update — `upsert(k, v)`

`Upsert` means: if the key is absent, **insert**; if the key is present, **update**.

```text
Before: {"A": 10}

upsert("A", 15) → {"A": 15}          # update
upsert("B", 20) → {"A": 15, "B": 20}  # insert new
```

Assignment `d[k] = v` in Python `dict` and `insert_or_assign` in C++ `std::map` / `std::unordered_map` (C++17 and later) have semantics very close to upsert.

**API naming caution:** Python's `dict.update(...)` name does **not** mean "modify only existing keys"; it **merges in or replaces pairs** from input data, meaning it can create new keys. Therefore, understand each API's semantics rather than guessing from the method name.

### 3.4. Lookup — `lookup(k)`

An ideal lookup **does not mutate the map**:

```text
lookup(M, k):
    if k is in dom(M):
        return (found=True, value=M[k])
    else:
        return (found=False, ...)
    do not modify M
```

Another API might raise `KeyError` when absent, or return a default value. However, one must distinguish a **genuinely stored value** from a **value produced solely to report not found**.

Example:

```text
M = {"A": None}

lookup("A")  → key present, value None
lookup("B")  → key absent
```

If we use `M.get(k) is None` to deduce "does not exist", we will conflate these two cases.

### 3.5. Delete — `erase(k)`

If `k ∈ dom(M)`, a successful deletion creates a new map with:

\[
\operatorname{dom}(M')=\operatorname{dom}(M)\setminus\{k\}.
\]

All entries with keys other than `k` retain their logical values. The entry count decreases by exactly one. Some APIs return the **removed value**, the count of deleted entries, or a success boolean.

If the key is absent, there are two common contracts:

- **Strict delete:** raise an error, such as `del d[k]` and `set.remove(k)` in Python.
- **Delete if present:** do nothing, such as `set.discard(k)` or `dict.pop(k, default)`.

In a map without duplicate keys, a successful delete by key removes **at most one entry**.

### 3.6. Comparison Table of the Four Operation Groups

| Operation | Must key exist beforehand? | On success, entry count `n` | Modifies old value? |
|---|---|---|---|
| Insert-if-absent | **No** | Increases by 1 | No |
| Update-existing | **Yes** | Unchanged | Yes, at that exact key |
| Upsert | Not required | Increases by 1 if new, unchanged if existing | Potentially |
| Lookup | Not required | Unchanged | No |
| Erase | Usually yes if using strict variant | Decreases by 1 if found | Removes entry |
| Contains-key | Not required | Unchanged | No |

For a **set**, there is no separate "value associated with key", so "updating an element by key" is not a primitive operation like in a map. If you want to change key `a` to `b`, you usually must remove `a` and then add `b`, while also handling the case where `b` already exists.

## 4. Step-by-Step State Trace Example

Suppose a map stores inventory counts by product code:

```text
inventory = {
    "P01": 8,
    "P02": 3
}
```

The same sequence of operations produces different outcomes depending on the contract:

| Operation | State after (if successful) | Result |
|---|---|---|
| `insert_if_absent("P03", 5)` | `{P01:8, P02:3, P03:5}` | Newly added, `n=3` |
| `insert_if_absent("P01", 99)` | Unchanged | Duplicate key: reject or return `False` |
| `update_existing("P02", 7)` | `{P01:8, P02:7, P03:5}` | Updated old value, `n=3` |
| `lookup("P02")` | Unchanged | Returns `7` |
| `lookup("P99")` | Unchanged | Reports key not found |
| `upsert("P04", 10)` | Adds `P04:10` | `n=4` |
| `upsert("P01", 6)` | Replaces `P01:6` | `n=4` |
| `erase("P03")` | Removes `P03` | `n=3` |

The table is evaluated **sequentially from top to bottom**. Lookup operations do not mutate the map. When an operation is rejected, the lesson assumes it does not alter state; a real API must commit to its own exception and consistency guarantees.

### 4.1. Count Invariants

For a map that does not allow duplicate keys, after every operation:

```text
size = number of distinct existing keys
successful insert of new key  → size increases by 1
update of existing key        → size unchanged
upsert of existing key        → size unchanged
upsert of new key             → size increases by 1
delete of existing key        → size decreases by 1
lookup / contains             → size unchanged
```

This is one of the first checks to write when implementing a map or set yourself.

## 5. Python `dict`: Insert, Update, Read, and Delete by Key

In Python, `dict` is a key → value mapping type, while `set` stores unique elements. The following examples focus on **semantics**, without relying on Python's internal bucket details.

### 5.1. Semantics of Common Operations

| Syntax / method | Key absent | Key already exists |
|---|---|---|
| `d[k] = v` | **Create** `k → v` | **Replace** value with `v` |
| `d[k]` | Raises `KeyError` | Returns value |
| `d.get(k, default)` | Returns `default`, does not insert | Returns value |
| `k in d` | `False` | `True` |
| `d.setdefault(k, default)` | Inserts `k → default` then returns `default` | Returns old value, does not overwrite |
| `d.update(other)` | May add new keys | Overwrites duplicate keys from `other` |
| `del d[k]` | Raises `KeyError` | Deletes key |
| `d.pop(k)` | Raises `KeyError` | Deletes and returns old value |
| `d.pop(k, default)` | Returns `default` | Deletes and returns old value |

**Important:** `d[k] = v` is an **upsert**, not a strict "update-existing". Similarly, `setdefault` sets the default **only if absent** and does not update an old value.

Example:

```python
scores: dict[str, int] = {}

scores["A"] = 10             # insert
scores["A"] = 20             # update
assert len(scores) == 1      # key A does not appear twice

scores.setdefault("A", 99)   # does not change A=20
scores.setdefault("B", 30)   # creates B=30
assert scores == {"A": 20, "B": 30}

assert scores.get("missing", -1) == -1
assert "missing" not in scores

removed_value = scores.pop("B")
assert removed_value == 30
assert scores == {"A": 20}
```

### 5.2. Distinguishing an Absent Key from a `None` Value

This is a very common logic bug:

```python
profile = {"nickname": None}

assert profile.get("nickname") is None
assert profile.get("phone") is None

# Cannot conclude both keys are absent.
assert "nickname" in profile
assert "phone" not in profile
```

There are two safe ways:

**Approach 1 — check key membership:**

```python
if "nickname" in profile:
    value = profile["nickname"]  # may literally be None
else:
    # handle missing key
    pass
```

**Approach 2 — use a dedicated sentinel:**

```python
_MISSING = object()

value = profile.get("nickname", _MISSING)
assert value is None            # key present, value None

value = profile.get("phone", _MISSING)
assert value is _MISSING        # key absent
```

Using a private sentinel object allows accurately distinguishing **"does not exist"** from **"exists with value None"**. The same care is needed with `pop` taking a default value: if `None` is chosen as the default, a deleted `None` value cannot be distinguished from a missing key through the **return value alone**.

### 5.3. A Class Clearly Expressing Insert-Only / Update-Only / Upsert Contracts

The following code illustrates building a clean API on top of `dict`. `None` is valid data; keys are strings; `create` only inserts new keys, `replace` only updates existing keys, and `put` allows both.

```python
from __future__ import annotations


class KeyValueStore:
    def __init__(self) -> None:
        self._data: dict[str, int | None] = {}

    def __len__(self) -> int:
        return len(self._data)

    def contains(self, key: str) -> bool:
        return key in self._data

    def create(self, key: str, value: int | None) -> None:
        """Insert only when key does not yet exist."""
        if key in self._data:
            raise KeyError(f"duplicate key: {key}")
        self._data[key] = value

    def replace(self, key: str, value: int | None) -> None:
        """Modify only when key already exists."""
        if key not in self._data:
            raise KeyError(f"missing key: {key}")
        self._data[key] = value

    def put(self, key: str, value: int | None) -> bool:
        """Upsert; return True if a new key was created."""
        created = key not in self._data
        self._data[key] = value
        return created

    def read(self, key: str) -> int | None:
        """Read value; raises KeyError if key is missing."""
        return self._data[key]

    def delete(self, key: str) -> int | None:
        """Delete and return old value; raises KeyError if missing."""
        return self._data.pop(key)


store = KeyValueStore()
store.create("A", 10)
store.create("B", None)

assert len(store) == 2
assert store.contains("B")
assert store.read("B") is None
assert not store.contains("C")

store.replace("A", 15)
assert store.read("A") == 15
assert len(store) == 2

assert store.put("A", 20) is False   # update
assert store.put("C", 30) is True    # create new
assert len(store) == 3

assert store.delete("B") is None    # deleted key B properly
assert not store.contains("B")
assert len(store) == 2

try:
    store.create("A", 99)
except KeyError:
    pass
else:
    raise AssertionError("create must reject duplicate key")

try:
    store.replace("B", 99)
except KeyError:
    pass
else:
    raise AssertionError("replace must reject missing key")
```

The main invariants of the class are `len(store) == number of active keys`, unique keys, and operations only mutating **the specified entry**. Because `create` checks `key in d` before assigning, this code is a **single-threaded** model; "check-then-write" is not automatically atomic if multiple threads or agents can mutate the same data concurrently.

Do not treat this example as a complete storage library: it lacks runtime type checking, synchronization, disk persistence, transactions, or application-specific allocation error handling.

## 6. Python `set`: Adding/Removing Elements Without Associated Values

For a set, the key **is the element itself**. Common operations:

```python
visited: set[str] = set()

visited.add("A")
visited.add("B")
visited.add("A")             # does not create a duplicate entry
assert len(visited) == 2
assert "A" in visited

visited.discard("A")         # delete if present
visited.discard("A")         # second call does not error
assert "A" not in visited

try:
    visited.remove("A")      # strict: missing key
except KeyError:
    pass
else:
    raise AssertionError("remove must raise KeyError")

visited.add("C")
assert visited == {"B", "C"}
```

| `set` operation | Meaning |
|---|---|
| `s.add(x)` | Ensure `x` belongs to the set; if already present, do not add a duplicate |
| `x in s` | Check membership |
| `s.discard(x)` | Remove `x` if present, no error when absent |
| `s.remove(x)` | Remove `x`; raises `KeyError` when absent |
| `s.pop()` | Remove and return **an arbitrary element**, not a guaranteed first/last element |
| `len(s)` | Number of distinct elements |

**Do not confuse `set.pop()` with `stack.pop()` or `queue.dequeue()`.** Sets usually do not promise a specific removal order. In Python, `dict` preserves insertion order as a language guarantee since Python 3.7, though **that is not sorted key order**; `set` does not guarantee logical iteration order.

## 7. C++: Distinguishing `insert`, `insert_or_assign`, `at`, and `erase`

C++ provides both `std::unordered_map` (typically hash-table-based) and `std::map` (typically balanced-search-tree-based). The two containers differ in organization yet share the principle of storing **each key uniquely**.

Example with C++17 or later:

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> score;

    auto [it1, inserted1] = score.emplace("A", 10);
    assert(inserted1);
    assert(score.at("A") == 10);

    // emplace does not overwrite when key A already exists.
    auto [it2, inserted2] = score.emplace("A", 99);
    assert(!inserted2);
    assert(it2->second == 10);

    // Combined insert or replace value.
    auto [it3, inserted3] = score.insert_or_assign("A", 20);
    assert(!inserted3);
    assert(score.at("A") == 20);

    auto [it4, inserted4] = score.insert_or_assign("B", 30);
    assert(inserted4);
    assert(score.size() == 2);

    // Update existing key only: at() throws if absent.
    score.at("B") = 35;
    assert(score.at("B") == 35);

    // Check presence only, does not mutate the map.
    assert(score.find("missing") == score.end());

    // Delete by key, returns count of removed entries (0 or 1).
    assert(score.erase("A") == 1);
    assert(score.erase("A") == 0);
    assert(score.size() == 1);

    // Note: score["C"] will create key C with default int = 0
    // if C does not exist. Do not use operator[] to "peek"
    // when you want lookup to leave the map unchanged.
}
```

Important distinctions:

- `emplace` may **avoid overwriting** an existing entry with an equivalent key; the result indicates whether insertion occurred.
- `insert_or_assign` performs an **upsert**.
- `at(key)` returns a reference to the existing value or throws `std::out_of_range` when the key is absent.
- `operator[](key)` on C++ maps can **create a new entry** on a missing key if the value type supports the required initialization.
- `erase(key)` returns the number of entries removed; in a unique-key map, that number is 0 or 1.

With `std::map`, keys are traversed in comparison order; with `std::unordered_map`, there is no guarantee of key order or insertion order. This difference directly affects selecting a structure for key-range queries.

## 8. Why Can the Same Key-Based API Have Different Costs?

Set/map structures are a **logical interface**. Different underlying representations incur different costs for `contains`, `insert`, `update`, and `erase`.

### 8.1. Hash Map / Hash Set: Fast on Average If Hashing Is Suitable

A hash table computes the key's hash code, maps the key to a candidate bucket or slot, and uses equality checks to locate the exact entry. Example:

```text
key = "CS101"
       │
       ▼
   hash(key)
       │
       ▼
 candidate bucket/slot
       │
       └── compare actual key to identify entry
```

When collisions occur, multiple different keys may land in the same bucket. The hash table needs a collision-handling mechanism such as **chaining** (lists/groups of entries per bucket) or **open addressing** (probing candidate slots).

Assuming a well-distributed hash function, controlled load factor, and constant-time key hashing/comparison, lookup, insertion, and deletion generally take **expected `O(1)`** time.

However, the worst case of common hash tables can reach `O(n)`, for example when many keys collide or hash distribution is adversarial. A **rehash** during table expansion may move `O(n)` entries; hence insertion can be **amortized** efficient rather than guaranteeing `O(1)` on every individual call.

### 8.2. Hash Table Invariants

Typical invariants include:

1. Each logical key appears exactly once.
2. Every entry can be found using the same hashing/comparison rules used at insertion.
3. If two keys are considered equal, their hash values are compatible with the equality rule.
4. Slot states—occupied, empty, or deleted—are properly distinguished according to the collision-resolution mechanism.
5. The logical entry count `size` equals the number of stored keys, not the bucket count/capacity.

With **open addressing**, deleting an entry may require marking a *tombstone* instead of immediately resetting the slot to "never used", because probe sequences of other keys may pass through the deleted slot. Getting this wrong causes lookups to report absent even though the key is still in the table.

### 8.3. Relationship to Balanced Trees

A **balanced binary search tree** (such as a red–black tree) keeps keys in sorted order with height `O(log n)`. Lookup, insertion, and deletion can achieve `O(log n)` worst-case if balance invariants are maintained.

Advantages over hash tables:

- Supports iterating keys **in sorted order**.
- Can find minimum/maximum keys and predecessor/successor keys.
- **Range** key queries can be answered efficiently, e.g., `O(log n + k)` to retrieve `k` entries in a range with appropriate iterators.

In return, each tree node typically stores links and balance metadata; array indexing is not direct, and comparison/node-traversal costs differ from hash tables. **Ordering** is the true benefit when the application needs it, not trading expected `O(1)` for `O(log n)` without reason.

### 8.4. Sorted Key Arrays and Direct Lookup

If the set of keys rarely changes, `(key,value)` pairs can be stored in order in a **sorted array**:

- Lookup via binary search: `O(log n)`.
- Insertion/deletion while preserving order: `O(n)` due to shifting elements.
- Full traversal: `O(n)` and often enjoys better **memory locality** than per-node allocated structures.

If keys are integers within a small, contiguous range `0..U-1`, a **direct-address array** can be used:

```text
data[key]    → slot corresponding to the key
present[key] → present/absent status (if needed)
```

Key-based operations can be `O(1)`, but space depends on **universe `U`** rather than just the number of active keys `n`. When keys are very sparse across a huge domain, direct arrays waste memory; hash tables or trees may be more sensible.

## 9. Complexity and Space Table

Let `n` be the number of existing keys and `U` be the size of the contiguous integer key domain if using a direct table. The table assumes hashing, key comparison, and manipulating a single value take `O(1)`; if keys are very long strings or large values requiring copies, add those costs.

| Representation | Lookup by key | Insert new | Update value of known key | Delete by key | Space |
|---|---|---|---|---|---|
| **Hash map/set** | `O(1)` expected | `O(1)` expected, may rehash | `O(1)` expected | `O(1)` expected | `O(n)` entries and spare bucket/capacity |
| **Balanced search tree** | `O(log n)` worst-case | `O(log n)` worst-case | `O(log n)` to find then replace | `O(log n)` worst-case | `O(n)` nodes |
| **Sorted key–value pair array** | `O(log n)` | `O(n)` worst-case | `O(log n)` to find, replace one slot | `O(n)` worst-case | `O(n)` if sized appropriately |
| **Direct-address array** | `O(1)` | `O(1)` within allocated domain | `O(1)` | `O(1)` | `O(U)` slots or presence bits |
| **Unindexed linked list** | `O(n)` | May be `O(1)` when link point is known, but must check duplicates | `O(n)` if searching by key | `O(n)` if searching by key | `O(n)` nodes + links |

**Important note on "insert new" into a linked list:** if a set/map requires **unique keys**, one cannot simply insert a node in `O(1)` and claim insert-if-absent is correct. You must first know the key does not exist (usually requiring linear search), or maintain a **supporting index**. The `O(1)` advantage of a linked list applies only to the step of **linking a node at a known position**.

The table also highlights a core distinction: **searching by key** and **modifying a value once you already have its handle/node** are two different problems. When computing the total complexity of a key-based operation, you must include the key-search step.

### 9.1. Key Hashing and Comparison Are Not Always Constant-Time

For machine-sized integer keys, computing hashes and comparisons can usually be treated as `O(1)`. For keys that are `m`-character strings, computing a new hash or comparing when needed may process many characters, taking up to `O(m)`. Some runtimes cache hash values, but that should not be assumed as a guarantee across all key types.

Therefore, the statement "hash map lookup is `O(1)` expected" should be read in full: `O(1)` **in the number of entries `n`**, **provided key processing cost is treated as constant** and hash distribution conditions hold.

### 9.2. Memory and Value Data

A map stores both keys and values, not merely a presence bit. Hash tables also include buckets, load-factor slack, and metadata. Trees typically allocate a node per entry with parent/child pointers and balancing metadata. Sorted arrays store contiguous data reducing some overhead, but updates may shift many entries.

If values are references to large objects, the memory of the **referenced objects** must be accounted for separately. Allocating an entry in a map does not necessarily copy the entire object contents across all languages/data types.

## 10. Correctness: Invariants and Frame Conditions Preserving Other Entries

A correct map API does not merely return the expected value for key `k`. It must also guarantee **not to corrupt other entries**.

For a successful update:

\[
M'[k]=v,\quad \operatorname{dom}(M')=\operatorname{dom}(M),
\]

and for all keys `j≠k` present in the map:

\[
M'[j]=M[j].
\]

For a successful delete:

\[
\operatorname{dom}(M')=\operatorname{dom}(M)\setminus\{k\},
\]

while the values of other keys remain unchanged. This is the **frame condition**—preserving the part of state not targeted by the operation.

### 10.1. Defining Valid State

For a hash-table-backed map, some logical invariants are:

```text
size >= 0
size = number of distinct keys actually present

every key in the map has exactly one value
no two entries considered the same key are stored as two records

lookup(k) returns the current value when k exists
lookup(k) does not alter dom(M) or entry values
```

When using a tree structure, ordering and balance invariants must be added. When using a direct table, one must ensure only in-domain keys have valid indices and presence bits/slots match actual data.

### 10.2. Absent State Differs from Default Value

Suppose a map stores purchase counts:

```text
M["customer-A"] = 0
"customer-B" does not exist yet
```

The two states have different business meanings:

- `customer-A` **has a record**, with a current purchase count of `0`;
- `customer-B` **does not have a record yet**.

If a read operation returns 0 for an absent key, the caller may use that result in **arithmetic**, but must not conclude the key definitely existed. To ask about existence, use `contains_key` or a distinct sentinel.

### 10.3. Changing a Key Differs from Changing a Value

A map locates entries based on **the key used for indexing**. Changing the value of an existing key typically does not alter its logical position in the key set. However, if you want to "rename a key" from `old_key` to `new_key`, you generally must:

1. Check that `old_key` exists.
2. Decide the policy if `new_key` already exists.
3. Create the entry under the new key with the desired value.
4. Delete the entry under the old key, ensuring no data loss if an error occurs.

This is a sequence of operations with intermediate states. If key renaming must be **atomic**, a solution requires transactions/locks or specialized update mechanisms. Do not mutate fields directly inside a key object currently being used for hashing or sorting.

## 11. Mutable Keys and Subtle Bugs

### 11.1. Keys in a Hash Table Must Stay Stable While Stored

In Python, objects used as `dict` keys or `set` elements must be **hashable** and satisfy consistency between hash and equality. Types like `int`, `str`, and `tuple` containing only hashable components can generally serve as keys. `list` and `dict` cannot be used directly as keys because they are mutable and unhashable.

```python
cache: dict[tuple[int, int], str] = {}
cache[(2, 5)] = "cell"
assert cache[(2, 5)] == "cell"

# Invalid: list is not a hashable key type in dict.
# cache[[2, 5]] = "cell"   # TypeError: unhashable type: 'list'
```

A user-defined object can be used as a key if appropriate hash and equality methods are defined. **If fields affecting hash/equality are mutated after insertion**, the map may fail to find the entry under the same object or exhibit unexpected behavior. Designing keys to be **logically immutable** is the safe choice.

### 11.2. Hash Collision Does Not Mean Equal Keys

```text
hash(k1) = 42
hash(k2) = 42
k1 != k2
```

These two entries must still be stored as **two separate keys**. If a set is implemented by storing only hashes without checking actual keys, it may delete the wrong key or falsely report that a key already exists.

Strong, well-distributed hashing aids performance; the correctness of an accurate hash map still rests on **key equality checks** and collision handling.

### 11.3. Do Not Mutate the Structure While Iterating If Forbidden by the API

Python example:

```python
scores = {"A": 10, "B": 20}

# Do not change the number of keys while iterating directly over dict.
# for key in scores:
#     if scores[key] < 15:
#         del scores[key]  # RuntimeError: dictionary changed size during iteration

# If needed, iterate over a snapshot list of keys.
for key in list(scores):
    if scores[key] < 15:
        del scores[key]

assert scores == {"B": 20}
```

Other libraries have different **iterator invalidation** rules. For bucket/vector-based hash tables, rehashing may invalidate iterators; for balanced trees, some iterators may remain valid across insertions yet become invalid once the pointed-to node is erased. Always follow the container's contract rather than inferring from the abstract set/map ADT.

## 12. Four Application Scenarios

### 12.1. Frequency Counting

Problem: read a sequence of codes and count how many times each code appears.

We need a **map from code to count**, not merely a set:

```python
items = ["A", "B", "A", "C", "B", "A"]
counts: dict[str, int] = {}

for key in items:
    counts[key] = counts.get(key, 0) + 1

assert counts == {"A": 3, "B": 2, "C": 1}
```

Each time a code is seen, we **upsert**: if the key is absent, treat the prior count as 0; if present, increment the count. Returning a default of 0 is appropriate here because **the problem allows** interpreting an unseen key as count 0; that default should not be applied indiscriminately to every map.

With a hash map and appropriate key hashing/comparison costs, total expected time is `O(m)` for `m` input items and space is `O(n)` in the number of distinct keys. When `n≪m`, memory usage is lower than storing every occurrence.

### 12.2. Visited Vertex Set in BFS/DFS

Graph algorithms must avoid reprocessing vertices already traversed. For discrete or string vertex IDs, a **set** is the natural structure:

```python
visited: set[str] = set()
queue = ["A"]

while queue:
    node = queue.pop(0)  # FIFO logic illustration only; list.pop(0) is O(n)
    if node in visited:
        continue
    visited.add(node)
    # enqueue neighbors of node according to algorithm contract
```

In performance-sensitive code, use `collections.deque` for a FIFO queue instead of `list.pop(0)` because removing from the front of a list shifts elements. Meanwhile, the role of the **set** is to answer "has this vertex been seen yet?". If vertex IDs are contiguous integers in a small domain, a **bitset or boolean array** can be more memory-efficient than a set.

### 12.3. Product Lookup by Code

If an application has distinct product codes and needs to read/edit/delete by SKU, a map fits well:

```text
sku → {name, price, quantity}
```

If the main requirement is **fast single-SKU lookup**, a hash map is a common choice. If listing products **in ascending code range** or fetching the nearest code is needed, an ordered search tree or sorted key array may be better.

When modifying inventory, clarify whether the operation is **update-existing** or **upsert**. Do not accidentally create a new product just because a wrong SKU was typed during an inventory adjustment for an existing product.

### 12.4. Lookup Cache

A cache can use a map `key → cached_value` to locate data quickly. However, if the cache must also **evict the least recently used** (*LRU*) item, a map alone cannot efficiently track usage order. A common design combines a **hash map + doubly linked list**:

- The hash map maps keys to nodes, giving expected `O(1)` lookup under appropriate assumptions.
- The doubly linked list allows moving or deleting a known node in `O(1)`.
- Both representations must maintain consistent invariants: no key in the map points to a deleted node, and the list contains the exact items in the cache.

Applications may use a heap if the eviction policy relies on **priority** or another expiration metric; in that case, priority updates and key-based deletions require a secondary index.

## 13. Error Handling and Concurrent Access

A single-threaded program can do:

```python
if key not in table:
    table[key] = value
```

However, in a multi-threaded, multi-process, or multi-server environment, the following can happen:

```text
Agent 1: check key does not exist
Agent 2: check key does not exist
Agent 1: create key → v1
Agent 2: create key → v2
Result: lost update or violation of "create only once" condition
```

This is a **check-then-act race**. Even though a single hash map lookup/insert is very fast, a **sequence** of checking and then writing does not automatically become atomic. For shared data, use locks, transactions, or an atomic API with an explicit contract like "insert if absent", "compare-and-swap", or a database unique key constraint.

Similarly, "increment score from 10 to 11" via `read → +1 → write` can suffer a **lost update** under concurrent execution. Big-O complexity does not substitute for concurrency design.

APIs can also have different rules for exceptions, memory, logging, and rollback when an operation fails. Before using one in critical environments, know:

- If insertion fails, does the map preserve its prior state?
- If the key already exists, does it overwrite or not?
- If deleting an absent key, does it error or ignore?
- During iteration, do insertions/deletions invalidate iterators?
- If values are mutable objects, who owns them and who is responsible for synchronization?

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "A set stores multiple copies if the same key is added multiple times." | A set keeps only one element per equivalent key. |
| "A map only allows distinct values." | **Keys** must be unique; multiple keys may share the same value. |
| "Inserting and updating are the same operation." | Insert-if-absent and update-existing have different preconditions; upsert is the combined operation. |
| "`d[k] = v` only modifies an existing key." | In Python dicts, this assignment can **create a new key**. |
| "`dict.update()` does not add keys." | It can add missing keys and overwrite matching keys. |
| "`d.get(k) is None` means `k` does not exist." | The key may exist with value `None`. |
| "Lookups never mutate a map." | Logical lookup contracts should work that way, but some APIs have **inserting lookups**, such as C++ map's `operator[]`. |
| "Equal hashes mean two keys are equal." | Hash collisions can occur; equality must still be checked. |
| "Hash maps guarantee `O(1)` for all operations in all cases." | Usually `O(1)` expected under suitable assumptions; worst case or rehashing can be higher. |
| "Linked list insertion is `O(1)`, so it makes a fast map." | Must search for the key and check duplicates, usually `O(n)` without an index. |
| "Maps are unordered, so they cannot be iterated in order." | There are tree-based **ordered maps**; plain hash maps do not guarantee key order. |
| "Deleting a key deletes all entries with the same value." | Key-based deletion targets only the specified key. |
| "Keys can be mutated freely while inside a hash map/tree." | Changing attributes used for hashing/comparison can break lookup or ordering invariants. |
| "A check-then-insert statement is always atomic." | Under concurrent access, proper synchronization or atomic APIs are required. |

## 15. Practice Exercises and Hints

**Exercise 1 — Domain.** Given `M={"A":2, "B":0, "C":2}`. Find `dom(M)`, `|dom(M)|`, and explain why `M["B"]=0` differs from `"B"` not existing.

*Hint:* `dom(M)={"A","B","C"}`, entry count is 3. The genuinely stored value 0 is a valid state.

**Exercise 2 — Duplicate key.** Starting with `M={"A":10}`, execute `insert_if_absent("A",99)`. Under a "do not overwrite existing key" contract, what is the map after the operation? How would it differ with upsert?

*Hint:* Insert-if-absent fails and keeps `A:10`; upsert changes it to `A:99`.

**Exercise 3 — Strict update.** An inventory table has only `P01` and `P02`. A user requests updating the quantity of `P99`. Why should we not auto-create `P99` just by using map assignment syntax?

*Hint:* The domain contract is updating an **existing entry**. An invalid key must report not found to avoid creating bogus products.

**Exercise 4 — Absent vs. None value.** Given `d={"phone":None}`. Write two ways to determine whether `"phone"` is an existing key and explain the limitation of `d.get("phone") is None`.

*Hint:* Use `"phone" in d` or a private sentinel with `get`. `None` can be a valid data value.

**Exercise 5 — Python set.** With `s={"A","B"}`, execute `s.add("B")`, `s.discard("C")`, then `s.remove("C")`. How many elements are present before the final call? What does the final call cause?

*Hint:* Still two elements; `remove("C")` raises `KeyError` because `C` is absent.

**Exercise 6 — Complexity.** State the conditions needed for hash map lookup to take `O(1)` expected time in the number of entries. When can the worst case become `O(n)`?

*Hint:* Suitable hash distribution, controlled load factor, constant-time key processing cost. Concentrated collisions or adversarial collision resolution can force checking many entries.

**Exercise 7 — Choosing a structure.** A problem manages up to one million integer keys, yet only a few thousand keys actually appear, and key values can reach billions. Should you choose a direct array or a hash map/tree?

*Hint:* A direct array requires space proportional to the **key universe**; a sparse representation uses space proportional to actual keys, which is usually better.

**Exercise 8 — Ordered map.** A system needs to find all keys within the interval `[L,H]` in ascending order. Why can a balanced search tree be more suitable than a hash map?

*Hint:* Trees support ordering, lower bound, and traversal from the starting position; for `k` results, it can take `O(log n + k)`.

**Exercise 9 — Key mutation invariant.** An object is used as a hash map key; after insertion, a field contributing to its hash code is modified. What risk occurs?

*Hint:* The new hash no longer leads to the original storage location; lookup/deletion may fail to find the entry. Immutable keys should be used.

**Exercise 10 — Distinguishing lookup and delete.** If `M={"A":10,"B":20}`, write the postconditions after `lookup("A")` and after `erase("A")`, including preserving entry `B`.

*Hint:* Lookup returns 10, map unchanged. Erase leaves domain `{"B"}`, with `B`'s value still 20.

**Exercise 11 — Concurrency.** Two agents both execute "if key K does not exist, create it". Why can the overall operation still fail even if individual `contains` and `insert` calls are very fast?

*Hint:* Both agents may see the key absent before either writes; an **atomic** insert-if-absent or transaction/lock is required.

**Exercise 12 — Supporting index.** A map stores `id → score`, but the application frequently asks "all IDs with score 100". Why might using only the ID-keyed map require an `O(n)` scan, and what secondary index can help?

*Hint:* The map optimizes lookup **by ID key**, not by score; one can maintain `score → set[id]`, though both directions must be updated on edits/deletions.

---

**Takeaways:** A **Set** represents key presence, whereas a **map** attaches exactly one value to each existing key. **Insert-if-absent** creates only new keys, **update-existing** modifies only existing keys, **upsert** does one or the other depending on state, **lookup** should distinguish absent keys from valid values, and **erase** must specify how missing keys are handled. When analyzing performance, remember that hash maps typically have **`O(1)` expected** key cost, balanced trees have `O(log n)` worst-case, and direct arrays trade memory for universe size. The invariants of **unique keys, consistent equality/hashing, and preserving unrelated entries** are the foundation for correct operations.
