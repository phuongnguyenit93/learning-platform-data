# Key–Value Mapping and Key Uniqueness

A retail application may store product names by code: `"SP001" → "Ballpoint pen"`, `"SP002" → "Notebook"`. Given the code `"SP001"`, we want to retrieve the exact product name **without scanning the entire list**. A **map (or dictionary)** models this relationship using **key–value** pairs.

Unlike an arbitrary list of pairs, a standard map maintains **key uniqueness**: within the same map, each logical key is associated with **only one value at a time**. Assigning a new value to an existing key means **updating** the existing entry rather than creating another entry with a duplicate key. This is the foundational invariant, though how we determine whether "two keys are duplicates" still depends on the structure's **equality or comparison rule**.

This lesson belongs to the **Sets and Maps** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/space complexity to select appropriate structures. This lesson focuses on the **nature of maps**, key uniqueness, implementations, and design choices when managing real-world data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **map**, **set**, a list of pairs, and **multimap**.
2. State the invariant "each key has at most one value" in terms of an explicit **key equivalence relation**.
3. Predict the outcomes of **insert, update, lookup, existence check, and delete** operations.
4. Distinguish **duplicate keys** from **hash collisions**, and state the compatibility rule between `hash` and `equality`.
5. Explain why keys must remain stable while used for lookup, and when composite keys are needed.
6. Analyze operation costs with hash tables, balanced search trees, and lists of pairs.
7. Design strategies to handle duplicate-key records instead of accidentally overwriting important data.

## 2. What Is a Map?

Mathematically, a map can be viewed as a **partial function**:

\[
M:K\rightharpoonup V,
\]

where `K` is the key domain, `V` is the value domain, and only some keys in `K` currently map to values. For a key `k` present in the map, the notation `M[k]` denotes the **unique value associated with that key**.

Example:

```text
           MAP: product_id → product_name

              KEY              VALUE
          ┌──────────┐      ┌───────────────┐
          │ "SP001"  │ ───▶ │ "Ballpoint"   │
          ├──────────┤      ├───────────────┤
          │ "SP002"  │ ───▶ │ "Notebook"    │
          ├──────────┤      ├───────────────┤
          │ "SP003"  │ ───▶ │ "Ballpoint"   │
          └──────────┘      └───────────────┘
```

The three keys in the diagram are distinct; **two identical values `"Ballpoint"` are allowed**. The uniqueness rule applies to **keys**, not values.

### How Does a Map Differ from a List of Pairs?

A list of pairs might look like:

```python
pairs = [
    ("SP001", "Ballpoint pen"),
    ("SP001", "Pencil"),
    ("SP002", "Notebook"),
]
```

This list contains **two pairs with the same key `"SP001"`**. If asked to "look up key `SP001` to get a single value", a list of pairs does not specify whether to return `"Ballpoint pen"` or `"Pencil"`. To turn it into a map, there must be a **duplicate-key handling rule**: overwrite, keep the first record, reject the data, or aggregate multiple values into a list.

**Core invariant of a map:** for each logical key `k`, there is **at most one entry** in the structure corresponding to `k`. A map does not need to contain keys for every element of domain `K`: an absent key is a completely valid state.

## 3. Basic Map Operations

Suppose `M` is a map currently storing two keys `A` and `B`:

| Operation | Meaning | Example |
|---|---|---|
| `put(k, v)` / `M[k] = v` | Insert a new key or update the value if the key exists | `M["C"] = 30` |
| `get(k)` / `M[k]` | Retrieve value by key | `M["A"] → 10` |
| `contains(k)` | Check whether key exists | `"B" in M → True` |
| `remove(k)` / `del M[k]` | Delete the mapping for a key | Remove `"A"`'s entry |
| `size()` / `len(M)` | Count the **number of distinct keys** currently stored | `2` before adding `"C"` |
| Iterate `keys/values/items` | Inspect keys, values, or pairs | Traverse all `n` entries |

To avoid confusion, let `n` be the **number of entries currently in the map**, which is also the number of **distinct logical keys** under its key comparison rule. Adding a key that does not yet exist increases `n` by one. **Overwriting the value of an existing key does not increase `n`.**

### Illustration in Python

```python
prices = {
    "SP001": 12000,
    "SP002": 25000,
}

print(len(prices))           # 2
print(prices["SP001"])       # 12000

prices["SP001"] = 15000      # Update, does not add a second key.
print(prices)                # {'SP001': 15000, 'SP002': 25000}
print(len(prices))           # 2

prices["SP003"] = 18000      # New key.
print(len(prices))           # 3

print("SP002" in prices)     # True
del prices["SP002"]          # Remove a mapping.
print("SP002" in prices)     # False
```

Key uniqueness is enforced by **the `dict` type**, regardless of whether the value is an integer or a complex object. Two keys may point to **the same value object**, yet they remain two separate keys if the equality rule determines they are distinct.

## 4. How Is "Same Key" Defined?

When seeing two identical-looking strings on screen, we naturally assume they are the same key. For a data structure, however, **uniqueness must be based on a well-defined comparison relation**.

In a **hash map**, two keys are treated as the same key based on the key type's **equality** rule (combined with a compatible hash rule). In an **ordered map** implemented with a comparison tree, a comparator may determine that two keys are equivalent when **neither key is less than the other** under the chosen ordering.

### Value Equality Is Not Object Identity

In Python:

```python
a = "".join(["ma", "-01"])
b = "ma-01"

print(a == b)       # True: same content.
print(a is b)       # Do not rely on this result: identity is a different concept.

index = {a: "Record A"}
index[b] = "Record B"

print(len(index))   # 1: a and b are the same key under equality.
print(index[a])     # Record B
```

The `==` operator compares value equality semantics; `is` checks **object identity**. Maps typically require key semantics based on **value**, not the object's memory address.

### Looking Similar Does Not Mean Same Key

```python
codes = {"abc": 1}
codes["ABC"] = 2

print(len(codes))    # 2: Python strings are case-sensitive.
```

If business requirements treat `"abc"` and `"ABC"` as the same code, **normalize keys before storing and looking them up**, for example using `casefold()` when appropriate:

```python
def key_for_lookup(raw_code: str) -> str:
    return raw_code.strip().casefold()

codes = {}
codes[key_for_lookup("  AbC  ")] = 1
codes[key_for_lookup("abc")] = 2

print(len(codes))    # 1
print(codes["abc"])  # 2
```

Normalization is a **business rule**, not universally right. For case-sensitive identifiers or identifiers where whitespace is significant, automatic `strip`/`casefold` can **erroneously merge two distinct valid keys**. With Unicode, you must also consider character normalization rules, locale, and preserving original input. Most importantly, use **the exact same normalization rule on write and on read**.

### A Surprising Example in Python

```python
sample = {True: "flag"}
sample[1] = "number"

print(True == 1)       # True
print(len(sample))     # 1
print(sample[True])    # number
```

In Python, `bool` is a subclass of `int`, and `True` equals `1` under equality/hash rules. Thus, **two key expressions of different types can still represent the same logical key**. When designing identifiers, do not rely on "different types" as a guarantee that two keys will always remain distinct.

## 5. Key Uniqueness Does Not Forbid Duplicate Values

A map models a **one key → at most one value** mapping. It **does not require** the inverse relation **one value → one key**.

```python
department_by_employee = {
    "E001": "Engineering",
    "E002": "Engineering",
    "E003": "Support",
}

print(len(department_by_employee))  # 3 keys
```

Here, two employees belonging to `"Engineering"` is completely valid.

If the problem requires finding **which keys share the same value**, you cannot assume reverse lookup on the same map is fast. You can:

1. **Scan all `n` pairs**, filtering by value: `O(n)`.
2. Maintain a **reverse index**, e.g., `department → list[employee_id]`. Looking up by department will be more efficient, but the index must be updated when an employee changes departments.

```python
employees_by_department = {}

for employee_id, department in department_by_employee.items():
    employees_by_department.setdefault(department, []).append(employee_id)

print(employees_by_department["Engineering"])  # ['E001', 'E002']
```

The reverse map still has **unique keys** (each department name corresponds to one entry), while **that entry's value is a list**, which can hold multiple employees.

## 6. Updating an Existing Key Differs from Adding a New Key

Consider a map storing inventory quantities:

```text
Before:
"SP001" → 20
"SP002" → 15

put("SP001", 21)

After:
"SP001" → 21      (value updated)
"SP002" → 15

Key count before = 2
Key count after  = 2
```

Across different APIs, insertion operations can have different contracts:

- **Upsert/assignment:** if the key already exists, replace the value; if absent, create a new entry.
- **Insert only:** insert only if the key does not exist; on duplicate key, raise an error or return an "already exists" status.
- **Update only:** update only if the key currently exists; when absent, raise an error or do nothing.

These three behaviors are **not synonymous**. A "edit product price" screen may require `update only`; an "add new product" command may require `insert only` to prevent overwriting an existing record.

### Trying a Simple Python API

```python
def insert_new(index, key, value):
    if key in index:
        raise ValueError(f"Key already exists: {key!r}")
    index[key] = value


def update_existing(index, key, value):
    if key not in index:
        raise KeyError(key)
    index[key] = value


inventory = {"SP001": 20}
insert_new(inventory, "SP002", 15)
update_existing(inventory, "SP001", 21)
print(inventory)  # {'SP001': 21, 'SP002': 15}
```

**Concurrency limitation:** the snippet above illustrates logical behavior in a single-threaded program. When multiple tasks write to the map concurrently, the "check existence" and "assign value" steps can interleave; if you need **atomic insert-if-absent**, you must use synchronization mechanisms or atomic storage APIs, such as a database unique constraint.

## 7. When a Key Is Not Found: Missing Key Differs from None Value

A key's value can be `None`, `0`, an empty string, or `False` — all can be **valid data**. Therefore, one must not deduce from `get` returning `None` that a key definitely does not exist.

```python
settings = {"timeout": None, "retries": 0}

print(settings.get("timeout"))       # None: key is present.
print(settings.get("not_present"))   # None: key is missing.

print("timeout" in settings)         # True
print("not_present" in settings)     # False
```

If you need to distinguish the two states clearly without looking up twice, you can use a **dedicated sentinel**:

```python
MISSING = object()

value = settings.get("timeout", MISSING)
if value is MISSING:
    print("Key missing")
else:
    print("Key present, value:", value)  # Key present, value: None
```

In Python, `index[key]` raises `KeyError` when a key is missing; `index.get(key, default)` returns the chosen default value. Choosing the missing-key contract affects **business correctness**, not merely syntax style.

## 8. Map and Set: Similarities and Differences

A **Set** stores **unique elements**. A **Map** stores **unique keys associated with values**. The keys of a map play a role analogous to elements in a set.

| Characteristic | Set | Map |
|---|---|---|
| Data stored logically | Element `x` | Pair `(key, value)` |
| Uniqueness invariant | Each distinct `x` appears at most once | Each logical `key` appears at most once |
| Primary query | `contains(x)` | `get(key)`, `contains(key)` |
| Adding existing data | Does not increase element count | Usually updates value, does not increase key count |
| Associated value | Not required | One value per existing key |
| Example | List of distinct product codes | Prices/names by product code |

In Python:

```python
unique_codes = set(["SP001", "SP002", "SP001"])
print(unique_codes == {"SP001", "SP002"})  # True

price_by_code = {"SP001": 12000, "SP002": 25000}
print("SP001" in price_by_code)            # True
```

If you only need to know whether a code exists, a **set** expresses intent more clearly than a map with dummy values like `True`. If you need to store quantities, prices, or states, a **map** is more appropriate.

One conceptual view: a set can be represented by a map from keys to a constant marker value, though that does not mean every set implementation allocates full dummy values like a map.

## 9. If One Key Needs Multiple Values: Multimap or Map of Lists

In a library, one author may write multiple books. If you build `author → title` using a plain map, the second assignment **replaces** the first title:

```python
book_by_author = {}
book_by_author["Nguyễn An"] = "Intro A"
book_by_author["Nguyễn An"] = "Advanced B"

print(book_by_author["Nguyễn An"])  # Advanced B
```

If the business requirement is **one author → many books**, represent each value as **a set or list**, or use a **multimap** structure allowing multiple pairs with the same key.

```python
books_by_author = {}

for author, title in [
    ("Nguyễn An", "Intro A"),
    ("Nguyễn An", "Advanced B"),
    ("Lê Bình", "Practice C"),
]:
    books_by_author.setdefault(author, []).append(title)

print(books_by_author["Nguyễn An"])
# ['Intro A', 'Advanced B']
```

**The map still has unique keys:** `"Nguyễn An"` appears once in the structure; its corresponding value is a list containing two titles. If each title must also be unique, a `set` can be used as the value instead of a `list`.

The choice should be clear:

- **One-to-one or many-to-one** in terms of key → value: standard map.
- **One-to-many**: map to list/set, or multimap.
- **Multiset (bag)**: allows multiple copies of the same element, commonly represented by counting occurrences, e.g., `value → count`.

Do not try to solve a one-to-many problem by **assigning the same key multiple times** and hoping the map keeps all records.

## 10. How Does a Hash Table Enforce Uniqueness?

A **hash map** uses a hash function `h(key)` to compute a location or candidate group in the table. When inserting or looking up a key:

1. Compute the key's hash code.
2. From the hash code, identify the region to inspect according to the table's strategy.
3. Compare the target key against keys currently in the relevant region using the **equality rule**.
4. If an equivalent key is found, **update/return that entry**.
5. If no equivalent key exists, create a new entry according to the insertion policy.

```text
               hash(key)
                   │
                   ▼
            ┌────────────────┐
bucket 0    │ ...            │
bucket 1    │ key A → value1 │
bucket 2    │ key B → value2 │  ◀── multiple candidates possible
            │ key C → value3 │      due to same hash slot
bucket 3    │ ...            │
            └────────────────┘

If B and C share a hash slot but B != C,
they are still kept as TWO distinct keys.
```

### Hash Collision Is Not a Duplicate Key

A **hash collision** occurs when two **different** keys share the same hash code or slot in the table. Because the set of hash values is finite, collisions are normal and require handling mechanisms such as **chaining** or **open addressing**.

**Duplicate keys** occur when two key expressions are deemed **equivalent under the comparison rule**. Duplicate keys and hash collisions are two distinct phenomena:

| Case | Hash | Equality | Logical result in map |
|---|---|---|---|
| Two expressions denoting the same key | Must be compatible | Equal | One entry, write may update |
| Two different keys that collide | May be identical | Not equal | Two separate entries |
| Two different keys, different hashes | Different | Not equal | Two separate entries |

A correct hash map must obey the rule **if `a == b` then `hash(a) == hash(b)`** under the accepted key equality definition. The converse is **false**: two keys with the same hash can still be different.

### Load Factor and Performance

Let `n` be the number of entries in the table and `m` be the number of storage slots/buckets. The **load factor** is commonly described by:

\[
\alpha=\frac{n}{m}.
\]

When the load factor is high or data causes many collisions, the time to check keys in the candidate region can grow. Many hash maps maintain appropriate capacity and resize the table to keep search/insert/delete **expected or average `O(1)`** under assumptions about the hash function and data.

Even so, a single lookup can take **`O(n)`** in the worst case in standard hash table models. One must not write "hash map lookups are always `O(1)`" while ignoring assumptions on collisions, load, and hash/key-comparison costs.

## 11. Keys Must Remain Stable While Inside a Map

A hash map determines storage placement based on the key's hash value at insertion time. If a key **is mutated** in a way that changes `hash` or `equality` without updating the map accordingly, future lookups may search the wrong location or violate invariants.

In Python, `dict` keys must be **hashable** objects. Commonly suitable types include `int`, `str`, and tuples containing **only hashable elements**. `list` and `dict` are mutable and cannot be used directly as standard `dict` keys:

```python
index = {}
index[("VN", "007")] = "Record 7"
print(index[("VN", "007")])   # Record 7

# index[["VN", "007"]] = "Invalid"
# TypeError: unhashable type: 'list'
```

**Hashable does not simply mean "every attribute is immutable".** A custom type may allow mutating attributes that do not participate in `hash/equality` and still remain key-safe; conversely, an object may declare itself hashable yet be broken if fields used for comparison change after insertion into the map.

### Example of a Broken Custom Key Design

```python
class MutableKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return hash(self.code)

    def __eq__(self, other):
        return isinstance(other, MutableKey) and self.code == other.code


key = MutableKey("A")
lookup = {key: "value-A"}

key.code = "B"  # Usage violation: key's hash/equality has changed.
# Do not rely on lookup[key] after mutating code.
```

In other languages like Java, if an object is used as a `HashMap` key, `equals` and `hashCode` must also be compatible, and fields participating in key identity must remain stable while the object is in the table.

**Design recommendation:** use **immutable identifiers** such as string IDs, integers, or immutable composite keys; update the map's **value** when business attributes change, instead of silently mutating the key object.

## 12. Composite Keys and Uniqueness Within the Proper Scope

A code `"007"` may repeat across two branches. If only the sequence number is used as the key, different records will overwrite one another:

```text
branch "HN": employee "007"
branch "HCM": employee "007"

Key is only "007" → cannot distinguish the two records.
```

When uniqueness is guaranteed only **within each branch**, a **composite key** can be used:

```python
employees = {
    ("HN", "007"): "Hanoi Employee",
    ("HCM", "007"): "HCMC Employee",
}

print(len(employees))              # 2
print(employees[("HN", "007")])     # Hanoi Employee
```

Tuples preserve boundaries between key components. Concatenating strings without rules can be ambiguous: `("ab", "c")` and `("a", "bc")` both become `"abc"` if joined directly. If a composite key must be serialized, an unambiguous delimiter/escaping/length-prefix rule is needed.

**Do not automatically convert ID codes to integers if leading zeros are meaningful.** Two codes `"007"` and `"7"` may be two distinct identifiers in the system, even though `int("007") == int("7")`.

## 13. When Source Data Has Duplicate Keys: Do Not Silently Overwrite

Suppose we import a product table from a file:

```python
records = [
    {"id": "SP001", "name": "Ballpoint pen"},
    {"id": "SP002", "name": "Notebook"},
    {"id": "SP001", "name": "Pencil"},
]
```

If we merely write:

```python
index = {row["id"]: row for row in records}
print(len(index))          # 2, not 3.
print(index["SP001"])      # "Pencil" record: last value is kept.
```

This operation **silently drops the earlier record with the same key**. In some problems, "last record overwrites earlier record" is the intended policy; however, in a data import requiring duplicate-ID detection, that can be a **critical data error**.

### Implementing an Import That Rejects Duplicate Codes

```python
def index_unique_records(records):
    result = {}

    for row_number, record in enumerate(records, start=1):
        key = record["id"]
        if key in result:
            raise ValueError(
                f"Duplicate code {key!r} at record {row_number}"
            )
        result[key] = record

    return result


valid_records = [
    {"id": "SP001", "name": "Ballpoint pen"},
    {"id": "SP002", "name": "Notebook"},
]

print(index_unique_records(valid_records)["SP002"]["name"])
# Notebook

# index_unique_records(records)
# ValueError: Duplicate code 'SP001' at record 3
```

The rule "valid and unique keys" is a **domain data invariant**. Before deciding to merge, reject, or overwrite, clarify:

1. Are missing or empty keys allowed?
2. Should keys be normalized before duplicate checks?
3. If two records share a key but differ in content, which record is authoritative?
4. Do we need to store **change history** instead of keeping only the latest value?
5. Should duplicate records be reported for user resolution or merged automatically?

### Duplicate Keys in JSON Are Not a Multimap

Example:

```json
{"id": "SP001", "id": "SP002"}
```

A JSON object with **two identical field names** is not a reliable way to represent multiple values for the same key. Parsers may **keep the first value, keep the last value, or treat it as an error**; therefore, one should not rely on objects with duplicate field names to transfer data between systems.

If multiple values are needed for a key, use an **array** `["SP001","SP002"]` in a well-defined field, or multiple records inside a JSON array. When loading a data source that must guarantee unique keys, check for duplicates **before** performing a lossy conversion into a map.

## 14. Comparing Map Implementations and Complexity

Map is an **ADT**: "unique keys with corresponding values" does not mandate implementing it with a hash table. There are multiple representations with different guarantees.

Assume the map has `n` entries and each key comparison/hash takes `O(1)` in the basic model:

| Representation | Key lookup | Insert/update | Delete | Key iteration order |
|---|---|---|---|---|
| Unsorted list of pairs | `O(n)` worst case | `O(n)` if checking duplicates; can be `O(1)` to append **once key is known absent** | `O(n)` to find; depends on deletion method | By storage/data order |
| Array of pairs sorted by key | `O(\log n)` via binary search | `O(n)` due to potential element shifting | `O(n)` due to element shifting | Ascending by key |
| Hash table (hash map) | Expected `O(1)`; possibly `O(n)` worst case | Expected `O(1)`; possibly `O(n)` on collision or rehash | Expected `O(1)`; possibly `O(n)` | Not sorted by key by default |
| Self-balancing search tree | `O(\log n)` worst case | `O(\log n)` worst case | `O(\log n)` worst case | In key order via inorder traversal |

**Space:** every representation storing `n` pairs requires `\Omega(n)` space to store fixed-size pairs. Hash tables have extra space for spare capacity and metadata; trees have links and balance metadata; contiguous arrays may offer good cache locality but require shifting elements on middle insertions/deletions.

**Note on non-constant-cost keys:** hashing or comparing long strings can take `O(L)` in key length `L`. The `O(1)` labels in the table assume **each key hash/comparison is constant-time** or keys have bounded length. When selecting a structure, consider hashing cost, comparison cost, allocation, and actual query patterns.

### Ordered Map Is Not the Same as Insertion-Ordered Hash Map

Some maps maintain **sorted order by key**, usually via a comparison tree. Some hash maps may preserve **insertion order** by design (for example, modern Python `dict` iterates in insertion order), yet **insertion order is not lexicographical key order**.

```python
scores = {"C": 3, "A": 1, "B": 2}
print(list(scores))          # ['C', 'A', 'B']: insertion order.
print(sorted(scores))        # ['A', 'B', 'C']: sorted order.
```

If operations like "find the smallest key greater than `k`" or "iterate keys in range `[a,b]`" are required, a **key-ordered** structure is usually more suitable than a plain hash map.

## 15. Invariant in a Tree Map: Unique Keys Under the Comparator

For a map built on a **balanced search tree**, the search path for a key relies on a **comparator**. If `compare(a,b) == 0` is interpreted as two keys being equivalent, two objects `a` and `b` can represent the **same key** even if their data fields are not entirely identical.

For instance, a **case-insensitive** comparator can treat `"abc"` and `"ABC"` as the same key. The invariants of a tree map then are:

- Each equivalence class under the **comparator** has at most one entry.
- Keys in left/right subtrees obey a **valid ordering relation**.
- Update operations must preserve both **ordering** and **balance** invariants.

An inconsistent comparator, one that depends on mutable data, or one violating required ordering properties can cause search/insert operations to return wrong results. Thus, **key uniqueness does not exist separately from the chosen comparison rule**.

## 16. Application Scenario: Building an ID Lookup Index

Suppose we have a list of users with unique `user_id`s and need to serve many queries:

```python
users = [
    {"id": "U01", "name": "An", "department": "ENG"},
    {"id": "U02", "name": "Bình", "department": "SALES"},
    {"id": "U03", "name": "Chi", "department": "ENG"},
]

user_by_id = index_unique_records(users)  # Function from section 13.

print(user_by_id["U03"]["name"])  # Chi
```

Using **linear scan** for each query in a list of `n` users takes `O(n)` worst-case. With `q` queries, total time can reach `O(nq)`.

With a **hash map** and appropriate hash/load-factor assumptions:

1. Build the map from `n` records: **expected `O(n)`**.
2. Look up `q` times by ID: **expected `O(q)`**.
3. Total: **expected `O(n+q)`**, at the cost of storing **`O(n)`** extra entries in the index.

If **worst-case guarantees** are required per query, a balanced search tree can be an option with `O(\log n)` per search, insert, and delete under a constant-time key comparison model.

### When a Record Is Modified or Deleted

The map must be kept **in sync with the source data**:

- If user `U02` changes name, update the corresponding value `user_by_id["U02"]`.
- If `U02` is deleted, remove the entry from the index or define a clear soft-delete policy.
- If a record's ID must change, usually **remove the old key and insert the new key**, checking for collision with the target ID before finalizing.
- If there are **multiple secondary indexes** like `department → list[user_id]`, related indexes must be updated when business values change.

**A fast lookup index that is stale can still return wrong results.** The uniqueness invariant is only one part of correctness; applications also require consistency across records, keys, and indexes.

## 17. Frequency Counting: Example of a Map from Elements to Occurrence Counts

Another application of maps is a **frequency table**:

```python
words = ["a", "b", "a", "c", "b", "a"]
count_by_word = {}

for word in words:
    count_by_word[word] = count_by_word.get(word, 0) + 1

print(count_by_word)  # {'a': 3, 'b': 2, 'c': 1}
```

Here, each word has only **one key**, while the **value** is its occurrence count. Each time an existing word is encountered, we update the count instead of adding a duplicate-key entry. Given `N` input elements and `U` distinct words, the program uses **`O(U)` space** for the map and **expected `O(N)` lookup/assignment operations** under a good hash model, excluding character-processing cost for each word.

If you only need to eliminate duplicates, use a `set`. If you need to **count duplicate occurrences**, use a map from element to count. If you need to store **all occurrence positions**, use a map from element to a list of positions.

```python
positions = {}
for index, word in enumerate(words):
    positions.setdefault(word, []).append(index)

print(positions["a"])  # [0, 2, 5]
```

Three different requirements lead to three different **value types** and **query interfaces**, even though all rely on key uniqueness.

## 18. Common Mistakes

| Misconception/mistake | Why is it wrong? | How to handle |
|---|---|---|
| "A map allows two entries with the same key if values differ" | Standard maps maintain one entry per logical key | Use multimap or map to a collection if multiple values are needed |
| "Two different keys cannot have the same value" | Uniqueness applies to **keys**, not values | Allow multiple keys to reference/hold the same value |
| "Duplicate key and hash collision are the same" | Duplicate key is by equality; collision is by hash/slot | On collision, still compare keys to distinguish them |
| "Calling `put` always increases `size`" | Writing an existing key is usually an update | Check before/after or use an insert-only API |
| "`get` returning `None` means the key is missing" | `None` can be a valid value | Check membership or use a separate sentinel |
| "Two keys of different types are always different" | Equality may treat them as equivalent, like `True` and `1` in Python | Choose consistent key types and explicit domain rules |
| "Same hash means same key" | Hash collisions between distinct keys are normal | Use equality to distinguish |
| "Attributes used to hash a key can be mutated after insertion" | The map may fail to find the key at the old slot | Use stable keys; replace keys via remove/insert |
| "Using a dict comprehension will error on duplicate codes" | Later values can overwrite earlier values | Check for duplicates before assigning if uniqueness is required |
| "Hash maps always have worst-case `O(1)`" | Collisions and load can increase runtime | State expected/average assumptions and consider balanced trees |
| "Insertion order means sorted key order" | Those are two different orderings | Choose an ordered structure or sort explicitly |
| "In-memory uniqueness alone suffices for multi-threaded data" | Two check/insert operations can interleave | Use synchronization or atomic unique constraints at the storage layer |

## 19. Practice Exercises

**Exercise 1 — State and key count.** Given `M = {"A": 1, "B": 2}`. Execute `M["A"] = 9`, `M["C"] = 2`, `del M["B"]`. Which pairs remain in the map and how many keys are there?

**Hint:** `{"A": 9, "C": 2}`; there are **2 keys**. The value `2` is allowed to match the value formerly held by key `"B"`.

**Exercise 2 — Duplicate key vs. hash collision.** Two keys `k1` and `k2` have the same `hash` but `k1 != k2`. Can a hash map store both? Why?

**Hint:** Yes. The hash only identifies the region to inspect; `equality` distinguishes the two keys. A collision-handling strategy is required.

**Exercise 3 — Equality surprise.** In Python, after `d = {True: "yes"}; d[1] = "one"`, what is `len(d)`? Why?

**Hint:** Equal to **1**; `True == 1` and the two values have compatible hashes, so they are treated as the same key.

**Exercise 4 — Composite key.** Two stores both carry product code `"001"`. Propose a key to store prices by **store and product code** without losing records.

**Hint:** Use a tuple such as `("HN","001")` and `("HCM","001")`. Do not concatenate strings without delimiters or coerce `"001"` to an integer when leading zeros are meaningful.

**Exercise 5 — Data import.** Given the list of codes `["A","B","A","C"]`. If the goal is to reject data with duplicate codes, describe how to implement it using a set/map.

**Hint:** Iterate sequentially, checking whether the code is already in `seen`; if so, report the error position, otherwise add it. With a good hash set, expected cost is `O(n)`.

**Exercise 6 — One key, multiple values.** You need to store the list of classes each student attends. Why is `student_id → course_id` with a single value insufficient?

**Hint:** A second assignment overwrites the previous class. Use `student_id → set[course_id]` to store multiple distinct classes or map to a list if order/duplicates must be kept.

**Exercise 7 — Choosing a representation.** Data has `n` keys; many exact lookups by ID are required, with no ordering needed. Should you consider a hash map or an unsorted list of pairs? When is a balanced tree useful?

**Hint:** A hash map typically gives expected `O(1)` lookup after building the index, better than `O(n)` linear scan when query count is high. A balanced tree is useful if ordering, range queries, or worst-case `O(\log n)` is required.

**Exercise 8 — None value.** A map contains `{"A": None}`. How do you distinguish `"A"` from `"B"` when both `get` calls might return `None`?

**Hint:** Check `"A" in d` and `"B" in d`, or use an independent sentinel via `get(key, MISSING)`.

**Exercise 9 — Reverse index.** Given a map `employee_id → department`. To quickly retrieve all IDs in a department, should you scan or build another structure?

**Hint:** Full scan `O(n)` or also maintain `department → set/list[employee_id]`. If maintaining a reverse index, both structures must be updated when an employee switches departments.

## 20. Map Design Checklist

Before choosing how to store key–value data, check:

1. **Key identity:** which field uniquely identifies entries? Is uniqueness global or scoped within a group?
2. **Equality/comparator:** which keys are considered duplicates? Are case sensitivity, Unicode normalization, or codes with leading zeros involved?
3. **Hashing:** if using a hash map, do equal keys have compatible hashes? Are hash/equality stable?
4. **Write operations:** does writing an existing key update, error, or merge values? Is this contract explicit in the API?
5. **Missing key case:** is `None`/`null` a valid value? How is it distinguished from "does not exist"?
6. **Number of values per key:** does the domain need a single value, a list, a set, or a multimap?
7. **Costs:** primarily exact lookups, ordered iteration, or range queries? Are there worst-case requirements or memory limits?
8. **Source data:** are duplicate keys checked before importing? Is there a risk of silent overwrites?
9. **Consistency:** when a key/record changes, are all related indexes updated?
10. **Concurrency:** when multiple tasks modify data concurrently, do check-and-insert operations require atomicity?

## 21. Summary

**A map is a key–value structure with the invariant that each logical key is associated with at most one value at a time.** Inserting an absent key creates a new entry; writing an existing key typically **updates the value** rather than creating a duplicate entry. **Values may repeat** across multiple keys, and if a single key genuinely needs multiple values, a **collection as the value** or an appropriate multimap must be used.

The condition "unique keys" is meaningful only when we specify **which keys are considered equal**. In a hash map, `equality` and `hash` rules must be compatible, and **hash collisions do not mean duplicate keys**. In a tree map, the comparator defines equivalence and ordering. Keys must remain stable while used for lookup; source data containing duplicate keys must be handled by policy rather than overwritten inadvertently.

When choosing among a list of pairs, a hash table, and a balanced tree, consider **query types, data invariants, time/space costs, and synchronized update requirements**. Understanding these points helps apply maps properly in product lookups, ID indexing, frequency counting, cache management, and many other data structure applications.
