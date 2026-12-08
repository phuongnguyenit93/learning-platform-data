# Key Views, Value Views, Key–Value Pair Views, and Mutations on the Underlying Structure

A **map (dictionary)** associates each key with a value. When working with a map, sometimes we only need to inspect the **key set**, sometimes traverse the **values**, and sometimes process **each key–value pair**. Many languages provide interfaces called **views** for those three needs.

Crucially, a view is usually **not an independent copy**. In Python, `d.keys()`, `d.values()`, and `d.items()` return **dictionary view objects** reflecting the **current** state of the same dictionary `d`. If the program adds a new key, deletes an old key, or reassigns a value in the underlying dictionary, the view reflects that change on subsequent reads. This is convenient for observing live data, yet creates traps when iterating and mutating the same map.

This lesson belongs to the **Sets and Maps** chapter in the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, focusing on invariants, operations, and time/space complexity to select suitable structures. This lesson clarifies **key views, value views, key–value item views, and their relationship to the underlying structure**, using Python `dict` as the primary model and contrasting set/map usage in data design.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **set** storing unique elements from a **map** storing mappings from unique keys to values; recognize that map values are allowed to duplicate.
2. State the meaning of `keys()`, `values()`, and `items()`, and explain that they are **dynamic (live) views**, not copied lists.
3. Predict accurately what a view reflects after **adding a key**, **deleting a key**, **reassigning a value**, or **mutating the contents of a value object**.
4. Distinguish **view**, **iterator**, **snapshot**, **shallow copy**, and **deep copy**.
5. Use membership `in` and set-like operations on key views and item views where appropriate; never treat a value view as a set.
6. Recognize cases where it is **unsafe to change dictionary size during iteration**, and apply safe alternatives.
7. Analyze costs of creating views, iterating, looking up, copying, and combining two views.
8. Choose between live observation and state snapshots for statistics, configuration sync, data diffing, and auditing.

## 2. From Sets and Maps to Views

### 2.1. Sets Keep Only Distinct Elements

A **set** models a collection of elements without duplicates under a defined equality relation:

~~~python
topics = {"array", "heap", "array", "tree"}

assert topics == {"array", "heap", "tree"}
assert "heap" in topics
assert len(topics) == 3
~~~

Each element appears once in set semantics. Sets are useful for **"does x belong to the collection?"**, deduplication, set union/intersection/difference, and tracking visited items in graph algorithms.

In Python, `set` elements must be **hashable**. Do not infer from this that sets have array-like positional indices; an ordinary `set` does not support `set[0]`.

### 2.2. Maps Store Key–Value Pairs

A **map/dictionary** associates each unique key with a value:

~~~python
scores = {
    "An": 8,
    "Bình": 9,
    "Chi": 8,
}

assert scores["An"] == 8
assert scores["Chi"] == 8
assert len(scores) == 3
~~~

Keys `"An"`, `"Bình"`, `"Chi"` are unique in the dictionary; **the value 8 appearing twice is completely valid**. Reassigning `scores["An"] = 10` **replaces the value of the existing key**, rather than inserting a second pair for key An.

Logical structure:

~~~text
Map scores
+-----------+---------+
| Key       | Value   |
+-----------+---------+
| "An"      |   8     |
| "Bình"    |   9     |
| "Chi"     |   8     |
+-----------+---------+

keys   -> "An", "Bình", "Chi"
values ->   8,     9,     8
items  -> ("An",8), ("Bình",9), ("Chi",8)
~~~

In Python `dict`, keys must be hashable and satisfy consistency between equality and hash values. Values can be numbers, strings, lists, other dictionaries, or arbitrary objects.

### 2.3. One Mapping, Three Perspectives

Views let a program inspect the **same map state** from different angles:

| Perspective | Python | Elements yielded on iteration | Common use cases |
| --- | --- | --- | --- |
| Keys | `d.keys()` | Individual key `k` | Check key existence, compare ID sets |
| Values | `d.values()` | Individual value `v` | Summing, statistics, filtering by attribute |
| Key–value pairs | `d.items()` | Tuple `(k, v)` | Processing identifier and data together |

Do not equate "key view" with "creating a new set", or "value view" with "creating a new list". The two groups may look alike when printed or iterated, yet differ in **memory, live updates, and mutability**.

## 3. The Three Views of a Python `dict`

### 3.1. `keys()`, `values()`, `items()` Do Not Materialize All Data

~~~python
courses = {
    "DS-01": "Array",
    "DS-02": "Stack",
    "DS-03": "Queue",
}

key_view = courses.keys()
value_view = courses.values()
item_view = courses.items()

assert list(key_view) == ["DS-01", "DS-02", "DS-03"]
assert list(value_view) == ["Array", "Stack", "Queue"]
assert list(item_view) == [
    ("DS-01", "Array"),
    ("DS-02", "Stack"),
    ("DS-03", "Queue"),
]
~~~

In Python 3.7+, key insertion order in `dict` is part of the language specification. Thus, iterating the three views on an unmodified dictionary reflects the stored key order. **Insertion order is not sorted key or value order**; `dict` does not automatically sort alphabetically or numerically.

The calls `list(key_view)`, `list(value_view)`, and `list(item_view)` above are what actually build **independent outer-level lists** for easy observation. The three views themselves are not copied lists.

### 3.2. Views Do Not Support Positional Indexing Like Lists

A key view supports iteration and membership checks, yet has no concept of "the i-th element" like an array:

~~~python
d = {"x": 1, "y": 2}

keys = d.keys()
assert "x" in keys
assert len(keys) == 2

# Invalid:
# first = keys[0]  # TypeError: dict_keys does not support indexing.

# If an indexed list is truly needed:
key_list = list(keys)
assert key_list[0] == "x"
~~~

Do not convert to a list merely to ask whether a key exists; use `key in d` or `key in d.keys()`. Converting a view to a list traverses **all n elements** and costs O(n) time and space.

### 3.3. A View Is Not a Single-Use Iterator

~~~python
d = {"a": 1, "b": 2}
keys = d.keys()

assert list(keys) == ["a", "b"]
assert list(keys) == ["a", "b"]  # The view can be iterated again.

it = iter(keys)
assert next(it) == "a"
assert next(it) == "b"
~~~

`keys` is a **view that can create new iterators**. By contrast, `it = iter(keys)` is an **iterator advancing through one specific traversal**. When the underlying dictionary changes while an iterator is active, that traversal may be unsafe. The "live" nature of a view does **not** mean an old iterator adapts safely to every mutation.

## 4. Dynamic Views: What Changes When the Underlying Dictionary Is Modified?

### 4.1. Adding a New Key

~~~python
lessons = {"DS-01": "Array"}
keys = lessons.keys()
values = lessons.values()
items = lessons.items()

lessons["DS-02"] = "Linked List"

assert list(keys) == ["DS-01", "DS-02"]
assert list(values) == ["Array", "Linked List"]
assert list(items) == [
    ("DS-01", "Array"),
    ("DS-02", "Linked List"),
]
~~~

The three views were created **before** `"DS-02"` was added. Yet when iterating the views **after the insertion**, we see the new key, new value, and new pair. There is no need to call `lessons.keys()` again to get an updated view.

### 4.2. Reassigning the Value of an Existing Key

~~~python
d = {"x": 10, "y": 20}

keys = d.keys()
values = d.values()
items = d.items()

d["x"] = 99

assert list(keys) == ["x", "y"]
assert list(values) == [99, 20]
assert list(items) == [("x", 99), ("y", 20)]
assert len(keys) == 2
~~~

**The key set and entry count remain unchanged**, while the value view and item view reflect the new value. This differs from adding a new key: updating a value does not change `len(d)`, and in Python it does not alter the insertion position of key `"x"`.

### 4.3. Deleting a Key and Clearing

~~~python
d = {"a": 1, "b": 2, "c": 3}
keys = d.keys()
values = d.values()
items = d.items()

del d["b"]

assert list(keys) == ["a", "c"]
assert list(values) == [1, 3]
assert list(items) == [("a", 1), ("c", 3)]

d.clear()

assert list(keys) == []
assert list(values) == []
assert list(items) == []
~~~

Deleting a key removes its **key–value pair** from the map. Because the value view is a view of the map, the corresponding value disappears **from the deleted key's slot**. However, if another key shares the same value, that value still appears through the other key.

### 4.4. A View Is Tied to the Exact Map Object, Not the Variable Name

A subtle point is that **rebinding variable `d` to a different dictionary** does not switch old views to the new object:

~~~python
d = {"old": 1}
keys = d.keys()

d = {"new": 2}  # Variable d now references a different dict.

assert list(keys) == ["old"]
assert list(d.keys()) == ["new"]
~~~

The `keys` view remains bound to the **original dictionary**. It reflects **mutations on the original object**, not the fact that a Python variable named `d` was rebound to another object.

## 5. Reference Diagram: View, Original, and Copy

Use a reference diagram to visualize:

~~~text
Variable d --------------+
                         |
                         v
                  +---------------+
                  | original dict |
                  | a -> 1        |
                  | b -> 2        |
                  +---------------+
                    ^     ^     ^
                    |     |     |
        keys view --+     |     +-- items view
                          |
                    values view

list(d.keys()) -> ["a", "b"]  (new outer-level list)
~~~

When `"c":3` is added to the original dict, views see the new element on subsequent traversals; the list created by `list(d.keys())` **does not grow automatically**.

~~~python
d = {"a": 1, "b": 2}

key_view = d.keys()
key_snapshot = list(d.keys())

d["c"] = 3

assert "c" in key_view
assert "c" not in key_snapshot
assert len(key_view) == 3
assert len(key_snapshot) == 2
~~~

Important note: an **outer-level snapshot** is not necessarily a deep copy of all nested values. The following sections make this distinction clear.

## 6. Key Views Are Set-Like, Not Independent Sets

### 6.1. Keys Are Unique

Each key in a dictionary appears only once under equality and hashing:

~~~python
d = {"a": 10, "b": 20}

assert "a" in d
assert "a" in d.keys()
assert "z" not in d
~~~

In Python, `k in d` **checks keys**, not values:

~~~python
d = {"a": 10}

assert "a" in d
assert 10 not in d        # 10 is not a key.
assert 10 in d.values()   # 10 is a value.
~~~

If a problem requires searching by value, do not apply `in` directly to the dictionary assuming it searches the value column.

### 6.2. Set-Like Operations on Key Views

Python key views support set operations such as **intersection**, **union**, **difference**, and **symmetric difference**:

~~~python
before = {
    "DS-01": "Array",
    "DS-02": "Stack",
    "DS-03": "Queue",
}

after = {
    "DS-02": "Stack (updated)",
    "DS-03": "Queue",
    "DS-04": "Heap",
}

removed = before.keys() - after.keys()
added = after.keys() - before.keys()
common = before.keys() & after.keys()
all_ids = before.keys() | after.keys()

assert removed == {"DS-01"}
assert added == {"DS-04"}
assert common == {"DS-02", "DS-03"}
assert all_ids == {"DS-01", "DS-02", "DS-03", "DS-04"}
~~~

The results `removed`, `added`, `common`, and `all_ids` above are **new sets**, not views that continue to reflect changes to `before` or `after`.

~~~python
after["DS-05"] = "Graph"

assert "DS-05" in after.keys()
assert "DS-05" not in added  # added is an earlier computed result.
~~~

To get the **latest** difference set, recompute the operation after the map changes.

### 6.3. Set-Like Does Not Mean Direct Add/Remove Through the Key View

~~~python
d = {"a": 1}
keys = d.keys()

# Invalid:
# keys.add("b")
# keys.remove("a")

d["b"] = 2  # Mutate the underlying map via dictionary API.
assert "b" in keys
~~~

A key view allows **reading/iterating and set operations** yet is **not an independently mutable set**. To modify a Python mapping, modify `d` itself or go through a controlled map-management API.

## 7. Value Views Are Not Sets

A map can assign the same value to multiple keys:

~~~python
statuses = {
    "DS-01": "published",
    "DS-02": "draft",
    "DS-03": "published",
}

values = statuses.values()

assert list(values) == ["published", "draft", "published"]
assert len(values) == 3
assert list(values).count("published") == 2
~~~

A `set(values)` deduplicates them:

~~~python
unique_statuses = set(statuses.values())

assert unique_statuses == {"draft", "published"}
assert len(unique_statuses) == 2
~~~

However, `set(values)` is a **new set** created at that instant, not the original value view. If status `"archived"` is added later:

~~~python
statuses["DS-04"] = "archived"

assert "archived" in values
assert "archived" not in unique_statuses
~~~

Value views **do not support full set-like operations** because values can duplicate and can be **unhashable**, such as `list` or `dict`.

~~~python
records = {
    "A": [1, 2],
    "B": [1, 2],
}

assert len(records.values()) == 2
assert list(records.values()) == [[1, 2], [1, 2]]

# Cannot create a set directly from lists:
# set(records.values())  # TypeError: unhashable type: 'list'
~~~

If you want a list of unique values, first define the **equality rule** and choose a suitable key representation instead of assuming every value can go into a set.

### 7.1. Finding a Value Differs from Finding a Key

~~~python
d = {
    "An": 8,
    "Bình": 9,
    "Chi": 8,
}

assert "An" in d              # Key check.
assert 8 in d.values()         # Search among values.
assert ("An", 8) in d.items()  # Pair check.
~~~

In a hash-table-backed `dict`, checking a **key** takes O(1) expected time assuming O(1) average key hashing and comparison. However, searching for **an arbitrary value** via `d.values()` may scan all n values, hence O(n) worst-case.

When a system performs thousands of lookups by value, build a **reverse index** from value/attribute to key set. That index trades O(n) or more memory, build time, and synchronization work whenever the map changes.

## 8. Item View: View of Key–Value Pairs

### 8.1. Iterating Keys and Values Together

~~~python
scores = {
    "An": 8,
    "Bình": 9,
    "Chi": 8,
}

for name, score in scores.items():
    print(name, score)
~~~

Each iteration yields a **two-element tuple `(key, value)`**. The first element is the key, and the second is the value corresponding to that key at the moment the loop reads that entry.

Do not confuse `dict.items()` with **the set of values**. It describes the **pairing relation**:

~~~python
d = {"a": 1, "b": 1}

assert list(d.items()) == [("a", 1), ("b", 1)]
assert len(d.items()) == 2
~~~

Two equal values do not collapse two pairs into a single pair, because the **keys differ**.

### 8.2. Item Views Are Also Live Views

~~~python
d = {"a": 1}
items = d.items()

d["a"] = 7
d["b"] = 2

assert list(items) == [("a", 7), ("b", 2)]

del d["a"]
assert list(items) == [("b", 2)]
~~~

An item view inspects the latest mapping when iterated. It does not keep an immutable pair list from when `d.items()` was called.

### 8.3. Conditional Set Operations on Item Views

If **`(key, value)` pairs are hashable**, item views can be used in set-like operations:

~~~python
previous = {"a": 1, "b": 2}
current = {"a": 1, "b": 9}

unchanged_pairs = previous.items() & current.items()
assert unchanged_pairs == {("a", 1)}
~~~

A pair `("a", [1, 2])`, by contrast, is **unhashable** because the value is a `list`. Set-like operations requiring element hashing can raise `TypeError` in such cases; never assume `items()` can always be turned into a set.

Even when two maps share keys, an item view considers a pair common only if **both key and corresponding value** are equal under comparison. To find keys whose values changed, compare over the **intersection of key views** and inspect values:

~~~python
old = {"a": 1, "b": 2, "c": 3}
new = {"a": 1, "b": 20, "d": 4}

changed = {
    key
    for key in old.keys() & new.keys()
    if old[key] != new[key]
}

assert changed == {"b"}
~~~

This approach also works with many unhashable value types, provided `!=` has appropriate semantics.

## 9. Three Kinds of "Data Mutation" to Distinguish

Views are bound to the underlying map, yet what happens in code depends on the kind of mutation.

### 9.1. Structural Mapping Changes: Adding or Deleting Keys

~~~python
d = {"A": 1, "B": 2}
keys = d.keys()
items = d.items()

d["C"] = 3   # Add key.
del d["A"]   # Delete key.

assert list(keys) == ["B", "C"]
assert list(items) == [("B", 2), ("C", 3)]
~~~

Both **entry count** and the **key set** changed. Active iterators on the dictionary at that time can be affected; do not mutate map size while iterating.

### 9.2. Reassigning the Value of an Existing Key

~~~python
d = {"A": 1, "B": 2}
keys = d.keys()
items = d.items()

d["A"] = 99

assert list(keys) == ["A", "B"]
assert list(items) == [("A", 99), ("B", 2)]
~~~

The key set and `len(d)` stay unchanged. With Python `dict`, updating the value of an existing key **does not move that key to the end of insertion order**. This differs from deleting a key and re-inserting it.

### 9.3. Mutating a Mutable Value Object

A map can hold **references to mutable objects**, such as lists:

~~~python
d = {"An": ["array"]}
values = d.values()
items = d.items()

d["An"].append("stack")

assert list(values) == [["array", "stack"]]
assert list(items) == [("An", ["array", "stack"])]
~~~

Here we **did not change the mapping for key An**. `d["An"]` still points to the same list, yet the list's contents changed. The value view and item view see the new contents because they reference those exact value objects.

That does not mean views track "change events" or emit notifications. A live view merely guarantees that **when accessed/iterated again, it reflects current data** per the map's mechanism.

## 10. View, Iterator, Snapshot, Shallow Copy, and Deep Copy

This is the most important part when using views in applications with mutable data.

### 10.1. Comparison Table

| Creation method | Nature | If a key is added to original dict later? | If a nested value object is mutated? |
| --- | --- | --- | --- |
| `d.keys()` | Live key view | New key appears when iterated again | Does not directly display values |
| `d.values()` | Live value view | New value appears when iterated again | Can see mutated value contents |
| `d.items()` | Live item view | New pair appears when iterated again | Can see mutated value object |
| `iter(d.items())` | Iterator of a single traversal | Not guaranteed safe if size changes during traversal | Depends on when each entry is read |
| `list(d.items())` | New list containing pairs created at that time | Does not automatically add new pairs | Mutable values inside pairs may still be shared |
| `dict(d)` or `d.copy()` | Shallow copy of mapping | Does not automatically add new keys | Mutable value objects are usually still shared |
| `copy.deepcopy(d)` | Deep copy per Python's rules | Does not automatically add new keys | Many nested mutable objects get separate copies; type exceptions exist |

**Do not confuse "copied the container" with "recursively copied the entire object graph".** Those two levels of independence are distinct requirements.

### 10.2. Snapshot of Keys and Pairs

~~~python
d = {"a": 1, "b": 2}

keys_view = d.keys()
keys_snapshot = list(d.keys())
items_snapshot = list(d.items())

d["c"] = 3
d["a"] = 99

assert list(keys_view) == ["a", "b", "c"]
assert keys_snapshot == ["a", "b"]
assert items_snapshot == [("a", 1), ("b", 2)]
~~~

`items_snapshot` here holds `(key, value)` tuples built from **immutable integer values** at snapshot time. Therefore reassigning `d["a"] = 99` does not turn the existing tuple `("a", 1)` into `("a", 99)`.

### 10.3. Shallow Snapshots Still Share Mutable Values

~~~python
d = {"a": [1]}
items_snapshot = list(d.items())
mapping_copy = d.copy()

d["a"].append(2)

assert items_snapshot[0][1] == [1, 2]
assert mapping_copy["a"] == [1, 2]

d["a"] = [9]

assert list(d.items()) == [("a", [9])]
assert items_snapshot[0][1] == [1, 2]
assert mapping_copy["a"] == [1, 2]
~~~

Explanation across the two operations:

1. `d["a"].append(2)` mutates the **same list** referenced by the original, snapshot, and shallow copy, so all see `[1,2]`.
2. `d["a"] = [9]` rebinds key `a` to a **new list**, so only the original mapping changes its link; the pair snapshot and shallow copy keep referencing the old list `[1,2]`.

### 10.4. When to Use `deepcopy`?

~~~python
from copy import deepcopy

original = {"A": {"tags": ["intro"]}}
independent = deepcopy(original)

original["A"]["tags"].append("data")

assert original["A"]["tags"] == ["intro", "data"]
assert independent["A"]["tags"] == ["intro"]
~~~

`deepcopy` is appropriate when needing a relatively independent snapshot of nested mutable objects whose types support copying. It can cost time/space proportional to the **reachable object graph size**, has special-case handling for specific types, and is not a default solution for all large datasets. If snapshots are needed for auditing or transactions, sometimes **serialization**, snapshot-isolation databases, or versioning mechanisms are needed rather than just `deepcopy`.

## 11. Iterating a View While Modifying the Dictionary: Dangerous Cases

### 11.1. Adding/Deleting Keys Inside a Loop

This is an unsafe pattern:

~~~python
d = {"a": 1, "b": 2, "c": 3}

# DO NOT use this pattern:
# for key in d.keys():
#     if d[key] % 2 == 0:
#         del d[key]
~~~

`del d[key]` **changes the dictionary's size** while the `d.keys()` iterator is running. In Python, this can raise `RuntimeError: dictionary changed size during iteration` or lead to unexpected traversal behavior in structural-change variants. Never build logic around a loop "happening to work" in one particular case.

That a view reflects updates afterwards **does not mean an active iterator permits arbitrary structural changes to the map**.

### 11.2. Approach 1: Iterate a Key Snapshot Then Delete from the Original Map

~~~python
d = {"a": 1, "b": 2, "c": 3, "d": 4}

for key in list(d.keys()):
    if d[key] % 2 == 0:
        del d[key]

assert d == {"a": 1, "c": 3}
~~~

`list(d.keys())` creates an independent outer-level list of keys. Because the loop iterates over the **list**, deleting from the dict does not mutate the container being iterated. However, if another thread concurrently deletes a key being iterated, accessing `d[key]` can still hit `KeyError`; a snapshot does not solve multi-threaded synchronization.

### 11.3. Approach 2: Create a New Dictionary via Comprehension

~~~python
d = {"a": 1, "b": 2, "c": 3, "d": 4}

filtered = {
    key: value
    for key, value in d.items()
    if value % 2 != 0
}

assert filtered == {"a": 1, "c": 3}
assert len(d) == 4
~~~

This approach **does not mutate the original map** and creates a new dictionary, taking O(n) extra space in the constructed elements. If the whole map needs replacement, you can rebind the variable to the new dict afterward, bearing in mind old views still reference the **original dict**, as analyzed in Section 4.4.

### 11.4. Changing Values of Existing Keys While Iterating

When only **updating values** without adding/deleting keys, you can write:

~~~python
scores = {"An": 5, "Bình": 7, "Chi": 8}

for name in scores:
    scores[name] += 1

assert scores == {"An": 6, "Bình": 8, "Chi": 9}
~~~

Here the key set does not change and key order is not re-sorted. Even so, when iterating `items()` and mutating values, be clear about **which value is read at what time**; an iterator does not provide a consistent snapshot across complex mutations, especially if another thread mutates the map concurrently.

### 11.5. Need Consistent Reads Under Concurrent Updates?

A live view is not a **transaction**, **lock**, or **snapshot isolation** mechanism. If two threads access and mutate a map simultaneously, "check then modify" or "grab key list then use keys" can witness different states between statements. Separate synchronization design is needed—such as locks guarding all related operations, version-published state copies, or appropriate concurrent structures.

## 12. Insertion Order: How Do Views Reflect Updates?

Python `dict` preserves **insertion order**. This affects all three views:

~~~python
d = {"a": 1, "b": 2, "c": 3}
keys = d.keys()

d["b"] = 99   # Reassign value, does not change order.
assert list(keys) == ["a", "b", "c"]

del d["a"]
d["a"] = 11   # Delete then re-insert -> a appears last.

assert list(keys) == ["b", "c", "a"]
assert list(d.values()) == [99, 3, 11]
assert list(d.items()) == [
    ("b", 99),
    ("c", 3),
    ("a", 11),
]
~~~

This is **dictionary insertion order**, not **sorted order**. If sorting by key is required, produce a new order:

~~~python
d = {"b": 2, "a": 1}

sorted_keys = sorted(d.keys())
assert sorted_keys == ["a", "b"]

# sorted_keys is a newly created list, not a live view.
d["c"] = 3
assert sorted_keys == ["a", "b"]
~~~

Sorting typically takes O(n log n) time under standard comparison models. Do not assume iterating a key view is sorted by key value.

## 13. A Read-Only View Does Not Make the Underlying Map Immutable

Creating `keys()` exposes no `add` or `remove` methods, yet the **underlying dictionary remains mutable**. In addition, Python can create a **read-only mapping proxy** to restrict map edits through a particular access path.

~~~python
from types import MappingProxyType

source = {
    "version": 1,
    "tags": ["new"],
}

proxy = MappingProxyType(source)

assert proxy["version"] == 1

# Cannot modify mapping through proxy:
# proxy["version"] = 2  # TypeError

source["version"] = 2
assert proxy["version"] == 2  # Proxy is also a dynamic view.

proxy["tags"].append("active")
assert source["tags"] == ["new", "active"]
~~~

There are two distinct levels of "cannot be modified":

- **Read-only mapping**: cannot add/delete/assign entries via the proxy, yet the source dictionary can still change.
- **Deep immutability of data**: even nested value objects cannot be modified. A read-only proxy **does not provide this automatically**.

In modern Python, dictionary views have a `mapping` attribute returning a read-only proxy of the underlying map:

~~~python
d = {"x": 1}
proxy = d.keys().mapping

assert proxy["x"] == 1

d["y"] = 2
assert proxy["y"] == 2
~~~

Do not mistake `mapping` for a snapshot; it permits **reading the current mapping** while denying write permission through the proxy. If data must stay unchanged over time, protect the original source and other references, or build an appropriate snapshot representation.

## 14. Time and Space Complexity

Let n be the number of key–value pairs in the map. The table below assumes Python `dict` uses a hash-table-style implementation with reasonable basic key hashing/comparison costs, distinguishing **expected** from **worst-case**.

| Operation | Typical time | Auxiliary space | Notes |
| --- | --- | --- | --- |
| Create `d.keys()`, `d.values()`, `d.items()` | **O(1)** | **O(1)** per view | Does not copy n elements |
| `len(d.keys())` or `len(d.items())` | **O(1)** | **O(1)** | Reads map size |
| `k in d` or `k in d.keys()` | **O(1) expected** | **O(1)** | Key lookup via hash, can be slower in worst case |
| `v in d.values()` | **O(n)** worst-case | **O(1)** | May need to check every value |
| `(k,v) in d.items()` | **O(1) expected** when key hash and value equality are O(1) | **O(1)** | Looks up by key then compares value; no full scan needed |
| Iterate entire view | **O(n)** | **O(1)** beyond iterator and yielded items | Does not create an n-element list |
| `list(d.keys())` / `list(d.values())` | **O(n)** | **O(n)** | Builds outer-level list snapshot |
| `list(d.items())` | **O(n)** | **O(n)** | Builds list and tuples; mutable values may still be shared |
| `d.copy()` or `dict(d)` | **O(n)** | **O(n)** | Copies n key→value links, does not deep-copy objects |
| `copy.deepcopy(d)` | Depends on object graph size and structure | Depends on data | Cannot be bounded by O(n) in key count alone if values are large |
| `a.keys() & b.keys()` | **O(n+m) expected** | Up to O(min(n,m)) for intersection, implementation-dependent | Creates result set; n and m are sizes of the two maps |
| Insert or update `d[k]=v` | **O(1) expected/amortized** | Depends on allocation/rehashing | May trigger an O(n) table resize |
| Delete `del d[k]` | **O(1) expected** | **O(1)** | Assumes valid key and simple hash/comparison |

`in` on a value view can short-circuit as soon as the target value is found; however, **worst-case** remains O(n). `(k,v) in d.items()` also depends on the comparison cost of `v`; if a value is a long list, a single `==` check may no longer be O(1).

**Dynamic views do not make algorithms faster automatically.** They avoid copying data **to provide an observation interface**, while operations on individual elements still have their own cost. Summing all values via `sum(d.values())` still traverses n values, i.e., O(n).

## 15. Application: Synchronizing a Lesson Catalog

Suppose a learning platform stores lessons by ID:

~~~python
lessons = {
    "DS-001": {"title": "Array", "state": "ready"},
    "DS-002": {"title": "Stack", "state": "draft"},
    "DS-003": {"title": "Queue", "state": "ready"},
}
~~~

### 15.1. Displaying Current IDs

If the UI needs to inspect **existing IDs**, the key view provides live observation:

~~~python
ids = lessons.keys()

assert "DS-002" in ids

lessons["DS-004"] = {"title": "Heap", "state": "draft"}
assert "DS-004" in ids
~~~

The `ids` view still reflects the underlying dictionary. If another part of the program edits `lessons` between display steps, different reads may observe different states. Hence for a **stable export**, choose a snapshot at a well-defined point in time.

### 15.2. Computing Status Statistics

~~~python
from collections import Counter

state_counts = Counter(
    record["state"]
    for record in lessons.values()
)

assert state_counts == {
    "ready": 2,
    "draft": 2,
}
~~~

`lessons.values()` here iterates the data without creating a set because multiple lessons share status `"ready"` or `"draft"`. `Counter` produces **statistics as of iteration time** and does not auto-update if `lessons` changes later.

### 15.3. Comparing Old and New Catalogs

~~~python
before = {
    "DS-001": {"title": "Array"},
    "DS-002": {"title": "Stack"},
}

after = {
    "DS-002": {"title": "Stack"},
    "DS-003": {"title": "Queue"},
}

added_ids = after.keys() - before.keys()
removed_ids = before.keys() - after.keys()

assert added_ids == {"DS-003"}
assert removed_ids == {"DS-001"}
~~~

The resulting sets are **snapshots of the set difference at that moment**, unlike the two live key views. To find lessons **whose titles changed**, compare values over the key intersection rather than taking only key-set differences:

~~~python
old = {
    "DS-001": {"title": "Array"},
    "DS-002": {"title": "Stack"},
}
new = {
    "DS-001": {"title": "Dynamic Array"},
    "DS-002": {"title": "Stack"},
}

changed_titles = {
    lesson_id
    for lesson_id in old.keys() & new.keys()
    if old[lesson_id]["title"] != new[lesson_id]["title"]
}

assert changed_titles == {"DS-001"}
~~~

### 15.4. Invariants and Avoiding Unintended Mutations

A `lesson_id → record` map should maintain:

1. **Identifier keys** for each lesson are unique, stable, and hashable.
2. Each `record` has required structure; e.g., `title` and `state` fields.
3. If secondary indexes exist such as `state → set(lesson_id)`, they must stay synchronized with the primary map after status changes.
4. If an interface returns a view to other components, remember **the view reflects mutations**; if immutable per-version reads are needed, return a snapshot or version-controlled API.
5. While an iterator is active, do not arbitrarily add/delete keys in the map.

These invariants are not enforced automatically by `keys()/values()/items()`. Views merely provide a way to **observe** the current mapping.

## 16. Comparison with Other Languages and Structures

### 16.1. Java Map Views Are Backed by the Map

In Java, `Map<K,V>` has `keySet()`, `values()`, and `entrySet()`. They are also views **backed by the underlying map**, yet **mutation rules through views can differ from Python**.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

public class MapViewsDemo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 8);

        Set<String> keys = scores.keySet();

        scores.put("Binh", 9);
        assert keys.contains("Binh");

        keys.remove("An");  // With HashMap, removing via keySet modifies the map.
        assert !scores.containsKey("An");
    }
}
~~~

In Python, `d.keys()` **has no** `remove` to delete keys; in Java, `keySet().remove` on a supporting map can delete the entry from the underlying map. Therefore, never carry over APIs and mutation rights verbatim from one language to another.

Some Java map iterators use a **fail-fast** mechanism when structurally modified against contract during iteration, though that is a **best-effort** bug detector, not a thread-synchronization guarantee. Just as in Python, design in-iteration modifications based on the documentation of **the exact map type** in use.

### 16.2. Hash Maps Differ from Ordered Maps

Maps in libraries can be implemented with hash tables, balanced trees, or other structures:

- **Hash maps** prioritize expected O(1) lookup by key, while iteration order depends on the language/library contract. Python `dict` preserves insertion order; Java `HashMap` does not promise insertion order.
- **Balanced tree maps** offer O(log n) search/insert/delete while providing key order and range queries.
- **Arrays of pairs** can represent simple pairs, though key search is typically O(n) when unsorted/unindexed.

The `keys/values/items` views are **perspectives on the Map ADT**; performance and iteration rules still depend on the underlying structure. Do not infer that every map uses a hash table or that every key view has identical complexity.

## 17. Common Mental Pitfalls

**Mistake 1 — "Calling `keys()` creates an independent set."** For Python `dict`, it is a live view; only set-like operation results usually create new sets.

**Mistake 2 — "Views do not change when the underlying map changes."** Key additions/deletions and value reassignments are reflected when iterating the view of that original dict again.

**Mistake 3 — "A view follows variable `d` to a new dict."** The view stays bound to the **original dictionary object**, not the variable name when rebound.

**Mistake 4 — "`x in d` checks values too."** In Python, `x in d` checks only **keys**. Value search requires `d.values()` or a secondary index.

**Mistake 5 — "A value view is a set because it looks like a collection of values."** Values can duplicate and be unhashable; `values()` does not provide the same set operations as a key view.

**Mistake 6 — "An item view is a captured table of pairs."** `d.items()` is live; `list(d.items())` is what creates an outer-level snapshot.

**Mistake 7 — "A list/dict snapshot copy is deeply immutable."** Nested mutable lists/objects can still be shared between the copy and the source.

**Mistake 8 — "Because views are live, deleting keys inside a loop over a view is allowed."** Modifying map structure while an iterator runs can raise errors or cause unexpected behavior.

**Mistake 9 — "Two identical values must be deduplicated."** A map requires **unique keys**, not **unique values**.

**Mistake 10 — "Dictionary iteration order is always sorted key order."** Python `dict` maintains insertion order, not automatic sorting; other map types have different contracts.

**Mistake 11 — "A read-only proxy makes all nested data immutable."** The proxy only blocks entry edits through the proxy; it does not freeze value objects.

**Mistake 12 — "Since creating a view is O(1), checking a value or summing is O(1) too."** Creating the view is O(1), yet scanning n values remains O(n).

## 18. Practice Exercises with Answers

### Exercise 1 — Predicting Live View Changes

Given:

~~~python
d = {"a": 1, "b": 2}
keys = d.keys()
values = d.values()

d["c"] = 3
d["a"] = 10
del d["b"]
~~~

What are `list(keys)` and `list(values)` after these operations?

**Answer:** `list(keys) == ["a", "c"]`, `list(values) == [10, 3]`. Views reflect the original map, not a snapshot at creation time.

### Exercise 2 — Sets and Value Views

Given `d={"A":5, "B":5, "C":7}`. Explain why `len(d.values()) == 3`, whereas `len(set(d.values())) == 2`.

**Answer:** The value view has one value per **key**, keeping all three occurrences `[5,5,7]`. A set removes duplicates leaving only `{5,7}`. Map entries are distinguished by **key**, not by value.

### Exercise 3 — Key Intersection vs. Pair Intersection

Given:

~~~python
a = {"x": 1, "y": 2}
b = {"x": 1, "y": 9}
~~~

Compute `a.keys() & b.keys()` and `a.items() & b.items()`.

**Answer:** Key intersection is `{"x","y"}`. Pair intersection is `{("x",1)}` because key `"y"` has different values in the two maps.

### Exercise 4 — View vs. Snapshot

Given:

~~~python
d = {"a": 1}
v = d.keys()
snapshot = list(v)
d["b"] = 2
~~~

What are `"b" in v` and `"b" in snapshot` respectively?

**Answer:** `True` and `False`. The live view reflects the original map, whereas the list snapshot holds only the keys present when it was created.

### Exercise 5 — Mutating Map While Iterating

Why should you not write:

~~~python
for key in d:
    if should_remove(key):
        del d[key]
~~~

State two ways to fix it.

**Answer hint:** Changing the number of keys while an iterator runs can raise `RuntimeError` or break traversal. You can use `for key in list(d): ... del d[key]` or build `filtered = {k:v for k,v in d.items() if ...}` and use the new dict.

### Exercise 6 — Shallow Snapshot and Nested Lists

~~~python
d = {"A": [1]}
snapshot = list(d.items())

d["A"].append(2)
d["A"] = [9]
~~~

What is `snapshot[0][1]` afterwards?

**Answer:** `[1,2]`. The snapshot holds a reference to the **old list**; `append` mutates that list, whereas reassigning `d["A"]` does not point the existing tuple to the new list.

### Exercise 7 — Access by Key vs. by Value

A map has n keys, with O(1) basic hashing and comparison. Compare the complexity of `key in d` and `target in d.values()` on a hash-table dictionary.

**Answer:** Key check is O(1) expected; value check may scan n entries, O(n) worst-case. If queries by value are heavy, consider a reverse index.

### Exercise 8 — Read-Only Is Not a Snapshot

~~~python
from types import MappingProxyType

source = {"tags": ["new"]}
proxy = MappingProxyType(source)
source["tags"].append("active")
~~~

What does `proxy["tags"]` contain? Can we conclude the data is deeply immutable?

**Answer:** `["new","active"]`. The proxy restricts assignments/deletions through itself yet still views the source data and nested mutable objects; it is not deeply immutable.

### Exercise 9 — Comparing Old and New Catalogs

Given:

~~~python
old = {"A": 1, "B": 2, "C": 3}
new = {"B": 20, "C": 3, "D": 4}
~~~

Find three sets: **added** keys, **removed** keys, and **keys keeping the same name whose value changed**.

**Answer:**

~~~python
added = new.keys() - old.keys()
removed = old.keys() - new.keys()
changed = {
    k for k in old.keys() & new.keys()
    if old[k] != new[k]
}

assert added == {"D"}
assert removed == {"A"}
assert changed == {"B"}
~~~

### Exercise 10 — Keep Order or Sort?

Given `d={"b":2,"a":1}`. How do `list(d.keys())` and `sorted(d.keys())` differ? After `d["c"]=3`, does the list created by `sorted` update?

**Answer:** `list(d.keys()) == ["b","a"]` in insertion order; `sorted(d.keys()) == ["a","b"]`. The `sorted` result is a new list and does not automatically add `"c"`.

## 19. Summary

Python's `keys()`, `values()`, and `items()` views are **three observation interfaces onto the same underlying dictionary**:

- **Key view:** unique keys supporting membership checks and set-like operations; not an independently mutable set.
- **Value view:** values per key, **which may duplicate** and need not be hashable; lacks full set operations.
- **Item view:** `(key,value)` pairs suited for iterating and comparing mapping contents; conditional set-like operations depending on pair hashability.

**Views are dynamic**: mutating the underlying dictionary directly alters what subsequent traversals of the view observe. Yet **a view is not a snapshot** and does not make iterators safe against adding/deleting keys during traversal. When fixed point-in-time data is needed, take an appropriate snapshot; when values are mutable, distinguish shallow copies from deep copies.

To choose the right way to handle mappings, ask: **are we working with keys, values, or pairs**, **do we need live state or a stable snapshot**, **will the map be mutated during iteration**, **can values duplicate or mutate**, and **what are the lookup/copying costs of the data**. Understanding invariants and boundaries between **views**, **originals**, and **copies** helps use sets/maps effectively without subtle data bugs.
