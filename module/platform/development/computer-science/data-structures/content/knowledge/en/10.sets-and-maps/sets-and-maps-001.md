# Sets as an Abstract Data Type Without Duplicate Elements

A conference registration system receives the following attendee codes: `["A17", "B04", "A17", "C12", "B04"]`. If the goal is to count **distinct attendees**, the answer must be `3`, not `5`. We do not care how many times a code was submitted; what matters is whether that code **belongs to the set of registered codes**.

This is the mindset of a **set**, an **abstract data type (ADT)** that represents a collection of distinct elements and provides operations such as insertion, deletion, membership testing, union, and intersection. The central property is: **an element cannot appear twice under the equality relation chosen by the set**.

This lesson belongs to the **Sets and Maps** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds a data structures foundation through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; at the same time, it studies invariants, operations, and time/space complexity to select the right structure. From the Set ADT, we will see that **the same logical contract** can be implemented using arrays, linked lists, hash tables, search trees, or bit sequences, but with very different costs.

After this lesson, you will be able to:

- Specify a set in terms of **state, invariants, and operations**, independent of storage representation.
- Explain uniqueness in terms of an **equality relation** rather than merely by object address.
- Distinguish `Set` from `List`, `Multiset`, and `Map`, especially regarding ordering and multiplicity.
- Write operations for adding, removing, membership testing, union, intersection, difference, symmetric difference, and subset checking.
- Analyze the costs of different implementations and why a Hash Set only achieves **expected** `O(1)` for certain operations.
- Apply sets to deduplication, tracking visited states in graphs, and processing permission lists.

## 1. A Set Is an ADT, Not a Specific Array Type

In mathematics, a set `S` is a collection of elements in which each element is counted only **once**. For example:

\[
S=\{2,5,8\}.
\]

When we say "add `5` to `S`", we do not create a second `5` element:

\[
\{2,5,8\}\cup\{5\}=\{2,5,8\}.
\]

At the ADT level, a Set describes:

- **Observable state:** the collection of elements currently present.
- **Equality rule:** when two inputs are considered the same element.
- **Valid operations:** add, remove, membership check, get element count, combine multiple sets.
- **Guarantees to the user:** elements are unique and operations return results conforming to the specification.

The ADT **does not require** using a hash table. A `Set` can be stored using an unsorted list, a sorted array, a balanced search tree, or a bitset. Uniqueness is a **logical invariant**; how that invariant is maintained determines the complexity.

### 1.1. The Difference Between a Set and a Sequence

Consider two sequences:

```text
L1 = [2, 5, 2, 8]
L2 = [8, 2, 5]
```

As **sequences**, they are different: `L1` contains `2` twice and has a different order from `L2`. However, when interpreted as sets, both yield:

\[
\operatorname{set}(L1)=\operatorname{set}(L2)=\{2,5,8\}.
\]

"Contains no duplicate elements" means that occurrence counts are not recorded; it does not mean every language must display a set in a fixed order. If the problem requires **insertion/occurrence order** or **repetition counts**, a plain Set does not provide enough information.

### 1.2. The Equality Relation Is Part of the Contract

Suppose we have two records:

```text
User(id=42, name="Minh")
User(id=42, name="MINH")
```

Are they **the same element or two different elements**? This depends on the rule:

- If the user identifier is `id`, two records with the same `id=42` represent one user.
- If comparing the entire pair `(id,name)`, they may be considered different.
- If names are compared case-insensitively, **normalization** may be needed before determining equality.

For a Set, the relation recognizing "same element" must be consistent enough for checks and operations to preserve uniqueness. Mathematically, an equivalence relation typically requires **reflexivity, symmetry, and transitivity**. If equality changes over time or is inconsistent with how indexing is performed, an implemented set may behave unpredictably.

## 2. Formal Specification of the Set ADT

Let `U` be the universe of elements permitted in the set. The state of the ADT is a finite subset:

\[
S\subseteq U.
\]

In each operation, denote `S` as the **before** state and `S'` as the **after** state. A basic contract might be:

| Operation | Input precondition | Return value | After state |
| --- | --- | --- | --- |
| `empty()` | None | Empty set | `S' = ∅` |
| `contains(x)` | `x ∈ U` | `true` if and only if `x ∈ S` | `S' = S` |
| `add(x)` | `x ∈ U` | May return a "newly added" flag | `S' = S ∪ {x}` |
| `discard(x)` | `x ∈ U` | May return a "removed" flag | `S' = S ∖ {x}` |
| `size()` | None | Number of elements in `S` | `S' = S` |
| `is_empty()` | None | `true` when `S` has no elements | `S' = S` |
| `clear()` | None | Optional | `S' = ∅` |

Only `add`, `discard`, and `clear` mutate state. Read operations such as `contains` and `size` do not change the set.

### 2.1. Important Postconditions

For `add(x)`:

- After adding, `contains(x)` must be true.
- If `x` is already in `S`, the set does not change.
- If `x` is not yet in `S`, the size increases by exactly `1`.

For `discard(x)`:

- After removing, `contains(x)` must be false.
- If `x` is absent, the set does not change.
- If `x` is present, the size decreases by exactly `1`.

Therefore, these two operations are **idempotent** at the state level:

\[
\operatorname{add}(\operatorname{add}(S,x),x)
=\operatorname{add}(S,x),
\]

\[
\operatorname{discard}(\operatorname{discard}(S,x),x)
=\operatorname{discard}(S,x).
\]

Note: not all APIs use the same names or return types. In Python, `set.add(x)` returns `None`, `set.discard(x)` does not error if `x` is absent, whereas `set.remove(x)` raises `KeyError` when absent. In C++, `std::unordered_set::insert` returns information on whether the insertion succeeded or the element already existed. The **ADT contract** separates set semantics from specific API choices.

### 2.2. Representation Invariants and Logical Invariant

The **logical invariant** is:

\[
\forall x\in U,\quad \text{number of occurrences of }x\text{ in }S\in\{0,1\}.
\]

However, an implementation must express the invariant in terms of the representation being used:

- **Unsorted array:** no two positions `i ≠ j` contain two values considered equal.
- **Sorted array:** all elements are in key order and no two adjacent elements are equal.
- **Hash Set:** elements are placed into buckets by hash, with no two equal keys across the entire set.
- **Balanced search tree:** keys obey the tree ordering relation; there are no two equal keys.
- **Bitset:** bit `i` has only two states, `0` or `1`, naturally incapable of storing "three copies" of the `i`-th element.

Thus, "inserting a duplicate element into a Set" is not merely a display bug. It breaks the specification of `size`, `contains`, and set operations.

## 3. Algebraic Operations on Sets

Given two sets `A` and `B` sharing the same element identity rule, the basic operations include:

| Operation | Notation | Meaning |
| --- | --- | --- |
| **Union** | `A ∪ B` | Present in at least one set |
| **Intersection** | `A ∩ B` | Present in both sets |
| **Difference** | `A ∖ B` | Present in `A` but not in `B` |
| **Symmetric difference** | `A △ B` | Present in exactly one set |
| **Subset** | `A ⊆ B` | Every element of `A` also belongs to `B` |
| **Disjoint** | `A ∩ B = ∅` | No common elements |

Let:

\[
A=\{1,2,3,5\},\qquad B=\{3,4,5,7\}.
\]

We have:

```text
A = {1, 2, 3, 5}
B = {3, 4, 5, 7}

A ∪ B = {1, 2, 3, 4, 5, 7}
A ∩ B = {3, 5}
A ∖ B = {1, 2}
B ∖ A = {4, 7}
A △ B = {1, 2, 4, 7}
```

Because sets **do not contain duplicates**, in `A ∪ B` the elements `3` and `5` appear only once, even though they are present in both sets.

### 3.1. Laws to Remember

For sets `A`, `B`, `C`:

**Commutative:**

\[
A\cup B=B\cup A,\qquad A\cap B=B\cap A.
\]

**Associative:**

\[
(A\cup B)\cup C=A\cup(B\cup C).
\]

**Idempotent:**

\[
A\cup A=A,\qquad A\cap A=A.
\]

**Distributive:**

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

**Difference is non-commutative:** `A ∖ B` is generally **different** from `B ∖ A`.

**Size of the union of two sets:**

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

For example, `A` and `B` each have 4 elements and their intersection has 2 elements, so their union has `4+4-2=6` elements. This formula reflects the rule that common elements must not be counted twice.

### 3.2. Two Very Useful Checks

We have:

\[
A\subseteq B\quad\Longleftrightarrow\quad A\setminus B=\varnothing,
\]

\[
A\cap B=\varnothing\quad\Longleftrightarrow\quad
\text{A and B are disjoint}.
\]

These identities serve both as definitions and as automated tests for a Set implementation.

## 4. Python `set`: A Complete Semantics Example

Python provides `set` to store distinct elements and `frozenset` for an interface-level immutable set. By default, `set` uses the equality and hash of its elements.

```python
attendees = {"A17", "B04", "A17", "C12", "B04"}

assert len(attendees) == 3
assert attendees == {"A17", "B04", "C12"}
assert "A17" in attendees
assert "Z99" not in attendees

attendees.add("A17")     # Already present: do not add a second time.
assert len(attendees) == 3

attendees.add("D08")     # New code: increases by exactly one element.
assert len(attendees) == 4

attendees.discard("Z99") # Absent: does not raise an error.
attendees.remove("D08")  # Present: removes the element.
assert attendees == {"A17", "B04", "C12"}
```

**Do not rely on the iteration order of `set` in Python.** Printing a `set` might look consistent across some runs, but the API does not guarantee insertion order or sorted order. Similarly, the order of results from union/intersection is not part of the Set ADT.

### 4.1. Empty Set: An Easily Confused Syntax

```python
empty_set = set()
empty_dict = {}

assert isinstance(empty_set, set)
assert isinstance(empty_dict, dict)
assert len(empty_set) == 0
```

In Python, `{}` creates an empty **dictionary (map)** rather than an empty set; therefore, `set()` must be used.

### 4.2. Set Operations in Python

```python
a = {1, 2, 3, 5}
b = {3, 4, 5, 7}

assert a.union(b) == {1, 2, 3, 4, 5, 7}
assert a.intersection(b) == {3, 5}
assert a.difference(b) == {1, 2}
assert b.difference(a) == {4, 7}
assert a.symmetric_difference(b) == {1, 2, 4, 7}

assert {3, 5}.issubset(a)
assert a.issuperset({1, 5})
assert {8, 9}.isdisjoint(a)
assert a != b

# The methods above create new result sets without mutating a or b.
assert a == {1, 2, 3, 5}
assert b == {3, 4, 5, 7}
```

Methods are used here to avoid confusing bitwise operators with set operations, though Python `set` also supports the corresponding operators: `a | b` for union, `a & b` for intersection, `a - b` for difference, and `a ^ b` for symmetric difference. When writing these operators inside a **Markdown table**, the pipe character needs to be escaped so it is not misinterpreted as a new column.

### 4.3. Uniqueness Does Not Mean "Distinct Across All Types"

In Python:

```python
values = {1, True}
assert len(values) == 1
assert 1 == True

codes = {"a", "A"}
assert len(codes) == 2
```

`True` is considered equal to `1` under Python's comparison and compatible hashing semantics, so the set above has only one element. Meanwhile, the two strings `"a"` and `"A"` are considered different under default equality. If the business logic requires **case-insensitivity**, **normalize beforehand** when inserting into the set:

```python
raw_codes = ["AbC", "abc", "XYZ", "xYz"]
normalized = {code.casefold() for code in raw_codes}
assert normalized == {"abc", "xyz"}
```

For user codes, email addresses, product names, or Unicode strings, normalization rules must be designed according to domain requirements; `casefold()` is a case-insensitive matching technique, not an exact identity rule for every kind of identifier.

## 5. How Does a Set Without Duplicates Differ from List, Multiset, and Map?

Many design bugs stem from using a Set when the problem actually requires **order**, **frequency**, or **values associated with keys**.

| Abstract Data Type | Duplicate elements | Positional order required? | Primary information |
| --- | --- | --- | --- |
| **Set** | No, under chosen equality relation | No, under basic ADT | Whether an element belongs to the set |
| **List/Sequence** | Possible | Yes | Element at position `i`; occurrence order |
| **Multiset/Bag** | Yes, stores occurrence counts | Not required | **How many times** an element appears |
| **Map/Dictionary** | **Keys** are unique; values may duplicate | Not required under basic ADT | Mapping from each key to a value |

Consider the data:

```text
["red", "blue", "red", "green", "red"]
```

- `Set` keeps `{"red","blue","green"}`: there are 3 distinct colors.
- `List` keeps all 5 occurrences in order.
- `Multiset` records counts: `red:3`, `blue:1`, `green:1`.
- `Map` can store `{"red":3,"blue":1,"green":1}`; this is one way of **implementing frequency counting using a map**, which does not mean every Map is a Multiset.

### 5.1. Set and Map Are Related but Not Identical

A Map contains `(key,value)` pairs; each key has only one associated value at any point of observation. We can view the **set of keys** of a Map as a Set, but a Map additionally holds data for each key.

Python example:

```python
scores = {"Lan": 9, "Minh": 8, "Hoa": 9}
names = set(scores)  # Retrieve the keys of the map.

assert names == {"Lan", "Minh", "Hoa"}
assert len(names) == 3
assert scores["Lan"] == scores["Hoa"] == 9
```

Two identical values of `9` do not violate Map uniqueness: **only keys must be unique**. If you need to store multiple values for the same key, you can design a `Map<Key, List<Value>>` or a multimap according to requirements.

### 5.2. Deduplicating While Preserving Occurrence Order

If the output must preserve **first-seen order**, you should not simply convert a list to a `set` and rely directly on its iteration order. You can use a Set for fast membership checks while maintaining a List as the result:

```python
def unique_in_first_seen_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


data = ["A17", "B04", "A17", "C12", "B04"]
assert unique_in_first_seen_order(data) == ["A17", "B04", "C12"]
```

Assuming hash set lookup/insertion takes expected constant time, the whole operation takes `O(n)` expected time plus `O(k)` space for `k` distinct elements. It returns a **non-repeating sequence in occurrence order**, not an ordered Set itself.

## 6. Building a Set with a List: Seeing the Uniqueness Invariant Clearly

To understand Set as an ADT, we can implement a simple version using a dynamic array. This approach is **not optimal**, but it clearly illustrates the "add if absent" condition.

```python
class ListBackedSet:
    def __init__(self) -> None:
        self._items: list[int] = []

    def contains(self, x: int) -> bool:
        return x in self._items

    def add(self, x: int) -> bool:
        """Return True if newly added; False if already present."""
        if self.contains(x):
            return False
        self._items.append(x)
        return True

    def discard(self, x: int) -> bool:
        """Return True if actually removed; False if x is absent."""
        for i, value in enumerate(self._items):
            if value == x:
                self._items.pop(i)
                return True
        return False

    def size(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return self.size() == 0


my_set = ListBackedSet()
assert my_set.add(5) is True
assert my_set.add(2) is True
assert my_set.add(5) is False
assert my_set.size() == 2
assert my_set.contains(2) is True
assert my_set.discard(2) is True
assert my_set.discard(2) is False
assert my_set.size() == 1
```

**Invariant:** for all valid indices `i ≠ j`, `_items[i] != _items[j]` under the chosen equality relation.

**Why does `add` preserve the invariant?**

1. Before `add`, assume the list has no duplicate elements.
2. If `x` is found, the algorithm does nothing: the invariant still holds.
3. If `x` is not found, a new element distinct from all existing elements is appended: the invariant still holds.

**Why does `discard` preserve the invariant?** Removing an element from a duplicate-free list cannot create two new duplicate elements.

Costs: `contains` scans up to `n` elements so it is `O(n)`; `add` is also `O(n)` due to the existence check; `discard` searches and may shift array elements so it is `O(n)` worst-case. Memory to store `n` elements is `O(n)`, excluding dynamic array spare capacity. Although slow for large `n`, this is still a **correct Set implementation**.

## 7. Set Representations and Complexity

Let `n=|S|` be the number of distinct elements. The table below examines single operations under appropriate implementation and key comparison conditions.

| Representation | `contains(x)` | `add(x)` | `discard(x)` | Strengths / limitations |
| --- | --- | --- | --- | --- |
| Unsorted array/list | `O(n)` worst-case | `O(n)` worst-case to prevent duplicates | `O(n)` worst-case | Easy to implement; suitable for small sets |
| Sorted array, no duplicates | `O(log(n+1))` via binary search | `O(n)` worst-case due to shifting elements | `O(n)` worst-case | Ordered iteration, good cache locality; mid-array updates expensive |
| Hash Set with suitable hashing/distribution | `O(1)` expected | `O(1)` expected, amortized on resize | `O(1)` expected | Fast lookup; no guaranteed iteration order |
| Balanced search tree | `O(log(n+1))` worst-case | `O(log(n+1))` worst-case | `O(log(n+1))` worst-case | Ordered iteration and supports range queries |
| Bitset over numbered universe of `m` elements | `O(1)` bit access | `O(1)` set bit | `O(1)` clear bit | Space depends on universe: `Θ(m)` bits, even for sparse sets |

For a Hash Set, expected bounds depend on hash function quality, load management, and the key model. The **worst case** of an individual operation can be `O(n)` when many keys collide or the structure needs to resize; therefore, one must not say "every insertion or lookup in a Set is guaranteed `O(1)`".

In some hash tables that implement buckets using trees or employ collision-attack mitigations, worst-case bounds may differ. To state specific guarantees, one must rely on the contract of the library in use.

### 7.1. Memory Usage

- **Array holding `n` elements:** `O(n)` slots, possibly with reserved spare capacity.
- **Hash Set:** typically `O(n)` memory in the number of elements for a table with a controlled load factor; includes additional buckets, metadata, and empty slots.
- **Balanced tree:** `O(n)` nodes, each typically carrying pointers and balancing metadata.
- **Bitset:** `m` bits for the entire universe plus machine-word padding; suitable when `m` is manageable and bulk set operations are frequent.

Iteration order is a functional difference: an **ordered set** like C++ `std::set` iterates keys in comparison order; an **unordered set** like C++ `std::unordered_set` makes no such ordering guarantee. Do not rely on a "hash set appearing sorted" just because the input data is small.

### 7.2. Cost of Key Comparison

The `O(1)` notation for checking a key usually assumes hashing or comparing a key takes constant time. If keys are strings of length `L` characters, hashing and comparison can take time proportional to `L`; in that case, the cost of key processing must be accounted for.

Similarly, a search tree requires a consistent ordering comparison; with long keys and complex comparators, `O(log n)` steps in the tree do not imply `O(log n)` machine time independent of key size.

## 8. Hash Set: Equality, Hashing, and Mutable Elements

For a Set implemented with a hash table, the function `hash(x)` determines the expected region to look up `x`. To work properly, two **equal** elements must yield **equal** hash values:

\[
x=y\quad\Longrightarrow\quad hash(x)=hash(y).
\]

The converse is **not required**: two different values may collide in hash and must still be kept as two separate elements of the Set if they are not equal.

### 8.1. Why Must Keys Be Stable While Inside a Hash Set?

Suppose an object is placed into a hash table based on its `id` field. Later, the program modifies `id`, changing the hash or equality result. Upon lookup, the table might search the new bucket while the object remains in the old bucket. At that point, finding, deleting, or preventing duplicate elements may fail.

Therefore, a practical rule is **do not mutate properties that determine hash/equality of an element while it resides in a Hash Set**. If you need to change the key, remove it under the old key, create the new key, and re-insert it according to the library contract; alternatively, use immutable key objects.

In Python, `set` requires elements to be **hashable**. Lists and dictionaries are mutable and thus cannot be elements of a `set` by default:

```python
allowed = {(12, "read"), (15, "write")}
assert (12, "read") in allowed

# Raises TypeError if run because list is unhashable:
# bad = {[12, "read"]}
```

Not every tuple is hashable: if a tuple contains a list inside it, that tuple also cannot be hashed by default. Conversely, the mathematical Set ADT **does not require hashing**; that is a constraint of a particular implementation type.

### 8.2. Immutable Identifier Keys

For a user record, distinguish between **the identifier used as the Set key** and **mutable attributes**:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserKey:
    tenant_id: int
    user_id: int


registered: set[UserKey] = set()
registered.add(UserKey(1, 42))
registered.add(UserKey(1, 42))
registered.add(UserKey(2, 42))

assert len(registered) == 2
assert UserKey(1, 42) in registered
```

Here `UserKey(1,42)` and `UserKey(2,42)` are **two distinct keys** because `tenant_id` differs. An immutable key composite keeps hash and equality semantics stable; mutable profile fields should be stored separately, such as in a Map from `UserKey` to profile data.

### 8.3. Notes on Iterator Validity

A Set is **logically unordered** under its basic specification, yet every implementation still has an iteration mechanism. Adding/removing during iteration can invalidate iterators or raise errors, depending on the container.

In Python, changing the size of a `set` during direct iteration can raise `RuntimeError`. If conditional removal is needed, you can build a new result set:

```python
ids = {10, 11, 12, 13}
ids = {x for x in ids if x % 2 == 0}
assert ids == {10, 12}
```

In C++, `std::unordered_set` can invalidate iterators upon rehash; erasing an element invalidates iterators to that erased element. **You cannot deduce iterator rules solely from the fact that a Set has unique elements.**

## 9. Counting the Cost of Union, Intersection, and Difference

Let `n=|A|` and `m=|B|`. If `A` and `B` are stored as **Hash Sets** and membership checks take `O(1)` expected time, the operations can be implemented as follows:

| Operation | Method | Expected time | Space for result |
| --- | --- | --- | --- |
| `A ∪ B` | Insert all elements of `A` and `B` into a new Set | `O(n+m)` | `O(n+m)` worst-case |
| `A ∩ B` | Iterate the smaller set, check membership in the larger set | `O(min(n,m))` | `O(min(n,m))` |
| `A ∖ B` | Iterate `A`, keep elements not in `B` | `O(n)` | `O(n)` |
| `A △ B` | Take elements belonging to exactly one set | `O(n+m)` | `O(n+m)` |
| `A ⊆ B` | Check if each element of `A` is in `B` | `O(n)` | `O(1)` auxiliary |
| `A` and `B` disjoint | Iterate the smaller set, stop when a common element is found | `O(min(n,m))` worst-case under hash expectation | `O(1)` auxiliary |

The table assumes we only count element/key operations with appropriate hashing and comparison costs; result space bounds exclude the source data. A union/intersection creating a new Set must also allocate storage and may rehash.

**Note on the `O(min(n,m))` intersection bound:** the result is built by iterating over **the set with fewer elements** and looking them up in the other set. If the code always iterates over the larger set, the operation bound in terms of the larger size can become `O(max(n,m))`.

### 9.1. Same Operation, Different Representation Yields Different Cost

If two sets are stored as **two sorted arrays**, we can find the intersection using two pointers, each advancing forward at most the number of elements in its array:

```python
def intersect_sorted_unique(a: list[int], b: list[int]) -> list[int]:
    """Both input arrays are strictly increasing, without duplicates."""
    i = j = 0
    result: list[int] = []

    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            result.append(a[i])
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1

    return result


assert intersect_sorted_unique([1, 3, 5, 7], [2, 3, 4, 7, 9]) == [3, 7]
```

The complexity is `O(n+m)` time and `O(|A∩B|)` output space, excluding the two input arrays. This approach can leverage sequential access and array locality.

If sets have a finite universe `U={0,...,M-1}` represented by a **bitset** with `w` bits per machine word, union and intersection use word-wise bitwise OR/AND: time `O(⌈M/w⌉)`, not directly dependent on the actual number of elements present. That is why problems involving many set combinations over a small universe often consider bitsets.

### 9.2. Do Not Confuse the Cost of Building a Set with the Cost After Having the Set

If the initial data is a list of `n` elements, building a Hash Set by sequential insertion usually takes `O(n)` **expected** time, after which looking up a new key takes `O(1)` **expected** time. For strictly **one** query, the cost of building the Set may outweigh the benefit.

If there are `q` membership queries on the same set:

- Scanning linearly for each query has total worst-case cost `O(qn)`.
- Building a Hash Set once and then querying `q` times has total expected cost `O(n+q)`, assuming hashing and key comparisons are inexpensive.

However, if the data changes continuously, one must also account for update costs, synchronization, memory maintenance, and hash collision risks. Choose the structure based on the **overall workload**, not just a single `contains` call.

## 10. C++ Example: Two Different Implementations of Set

C++ has `std::set<T>`, typically implemented using a balanced search tree, and `std::unordered_set<T>`, based on a hash table. Both structures guarantee **unique keys**, but differ in ordering and complexity.

```cpp
#include <cassert>
#include <set>
#include <unordered_set>

int main() {
    std::set<int> ordered{5, 2, 5, 9, 2};
    std::unordered_set<int> hashed{5, 2, 5, 9, 2};

    assert(ordered.size() == 3);
    assert(hashed.size() == 3);
    assert(ordered.count(5) == 1);
    assert(hashed.count(7) == 0);

    auto [it, inserted] = hashed.insert(5);
    assert(!inserted); // 5 already exists, no duplicate added.

    ordered.insert(3);
    assert(*ordered.begin() == 2); // set is in ascending order by default.

    hashed.erase(9);
    assert(hashed.find(9) == hashed.end());
}
```

`std::set` can iterate keys in order, typically giving `O(log n)` for search/insert/erase. `std::unordered_set` has constant average time for these operations under suitable hashing assumptions, but makes no ordering guarantees. In `std::set`, disallowing direct modification of keys through iterators is also tied to protecting the tree's ordering invariant.

**Do not confuse the name `set` with a fixed complexity.** Python `set` and C++ `std::set` are not implemented with the same default strategy; you must identify the specific container type when analyzing.

## 11. Practical Applications of Uniqueness

### 11.1. Deduplicating Event IDs

If a system receives registration notifications that may be redelivered, a Set of registration IDs helps check whether an ID has already been processed:

```python
processed: set[str] = set()
events = ["evt-1", "evt-2", "evt-1", "evt-3", "evt-2"]

new_events: list[str] = []
for event_id in events:
    if event_id not in processed:
        processed.add(event_id)
        new_events.append(event_id)

assert new_events == ["evt-1", "evt-2", "evt-3"]
```

**Domain limitation:** An in-memory Set only tracks IDs processed **within the lifetime of the process and the stored scope**. A distributed system needing to prevent duplicate processing across multiple processes or after restarts must have appropriate persistent storage, synchronization, or transactions; a local `set` does not by itself guarantee "exactly-once processing".

### 11.2. Visited Vertex Set in Graphs

In graph traversal, `visited` is a Set so each vertex is added to the pending traversal list only once:

```python
def reachable(graph: dict[str, list[str]], start: str) -> set[str]:
    visited = {start}
    pending = [start]  # Use list as a LIFO stack.

    while pending:
        u = pending.pop()
        for v in graph.get(u, []):
            if v not in visited:
                visited.add(v)
                pending.append(v)

    return visited


graph = {
    "A": ["B", "C"],
    "B": ["C"],
    "C": ["A", "D"],
    "D": [],
}
assert reachable(graph, "A") == {"A", "B", "C", "D"}
```

Invariant of `visited`: a vertex once added will not be added a second time, thereby avoiding getting stuck in a cycle `A -> C -> A`. With an adjacency list representation and expected constant-time Set lookups, traversing the reachable vertices/edges takes `O(V+E)` expected time on the visited portion of the graph.

If the program needs to know **the number of paths to a vertex**, a `visited` Set is insufficient; path counting requires different algorithms and state. Uniqueness is a useful property, but it does not solve every graph requirement.

### 11.3. Comparing Two Permission Lists

Suppose group A has permissions `{"read","write","delete"}` and group B has `{"read","export"}`. Questions:

- **Common** permissions are `A ∩ B`: `{"read"}`.
- Permissions **only A has** are `A ∖ B`: `{"write","delete"}`.
- **Combined** permissions are `A ∪ B`: `{"read","write","delete","export"}`.
- Does A have all required permissions `required`: `required ⊆ A`.

A Set is suitable when each permission is uniquely identified and grant counts do not need to be recorded. If permissions involve time bounds, hierarchical roles, or deny policies, an additional model is needed rather than just set operations.

## 12. Common Mistakes When Using Sets

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Treating Set like a List that can store multiple copies | `size` and counting are misunderstood | Choose Multiset/frequency Map if occurrence counts are needed |
| Assuming Set always preserves insertion order | Output depends on implementation | Use a parallel result sequence if first-seen order is needed |
| Using `{}` to create an empty set in Python | Actually creates a dictionary | Use `set()` |
| Comparing two objects by address when domain requires ID comparison | "Domain duplicates" still appear | Define normalized keys and equality rules |
| Mutating fields involved in hash/equality while object is in Hash Set | Lookup/deletion may fail | Use immutable keys or remove and re-insert |
| Thinking two keys with the same hash must be the same element | Confuses collision with equality | Must still check equality after hashing |
| Claiming all Set operations are `O(1)` | Ignores implementation and worst case | Distinguish arrays, trees, hashes, and bitsets |
| Creating a Set for a single lookup on small data | May increase construction and allocation cost | Consider direct scan when appropriate |
| Modifying a Set while iterating without following the API | Iterators may become invalidated or error | Build a new result or use supported deletion methods |
| Mixing keys using different normalization rules | Union/intersection yield domain-incorrect results | Normalize keys before inserting into the Set |
| Using a local Set as proof of distributed exactly-once processing | State is lost across processes/restarts | Combine persistent storage and synchronization/transactions |
| Using a Set when multiple values must be associated with a key | Loses relational information | Use a Map or appropriate structure |

### 12.1. Representation Selection Checklist

1. **Define elements and equality:** does "duplicate" mean same ID, same content, or same normalized key?
2. **Identify primary operations:** membership testing, updates, union/intersection, ordered iteration, or range queries?
3. **Determine sizes:** how large is the number of present elements `n` compared to the universe size `m`?
4. **Evaluate costs:** do you need fast expected lookups, worst-case logarithmic guarantees, or contiguous storage with low overhead?
5. **Check key lifecycle:** can key attributes change, and will it be used with multiple threads or persistence?
6. **Check output:** does the result need to be a set, an order-preserving sequence, or a count table?

## 13. Practice Exercises

**Exercise 1 — Uniqueness.** Convert the list `[4,2,4,2,5,4]` into a set. How many elements does the set have? Does adding `5` again change the number of elements?

**Exercise 2 — Add/remove specification.** Given `S={1,3,5}`. Determine `S'` and the size changes after the operations `add(3)`, `add(7)`, `discard(2)`, and `discard(1)`, executed sequentially.

**Exercise 3 — Union, intersection, difference.** Given `A={1,2,3,5}` and `B={3,4,5,7}`, compute `A∪B`, `A∩B`, `A∖B`, `B∖A`, and `A△B`. Verify the union size formula.

**Exercise 4 — Choosing an ADT.** Choose List, Set, Multiset, or Map for each requirement: (a) keep a history of codes in the order received, including duplicate codes; (b) check whether a code has already appeared; (c) count how many times each code appears; (d) look up a score by student ID.

**Exercise 5 — Array-backed implementation.** Why does `add(x)` in `ListBackedSet` need to check `contains(x)` before appending? If that check is omitted, which invariant is broken? What is the worst-case cost?

**Exercise 6 — Hash/equality.** Two objects have equal `id` and equal `hash`, but different `name`. In a Hash Set, are they treated as one element? What else must you know to answer?

**Exercise 7 — Cost.** There are `n` distinct keys and `q` membership queries. Compare the cost of linear lookup on an array with building a Hash Set and querying `q` times. What conditions make the `O(n+q)` bound only expected?

**Exercise 8 — Order-preserving deduplication.** Given the sequence `["X","Y","X","Z","Y"]`, write logic that returns `["X","Y","Z"]` without relying on Set iteration order.

**Exercise 9 — Testing properties.** Propose four invariants/identities that can be used to test `add`, `discard`, `union`, `intersection`, and `size`.

<details>
<summary>Answer Hints</summary>

1. The set is `{2,4,5}`, element count `3`; adding `5` again does not change the set or `size`.
2. Starting with `{1,3,5}`: `add(3)` unchanged, size `3`; `add(7)` becomes `{1,3,5,7}`, size `4`; `discard(2)` unchanged; `discard(1)` becomes `{3,5,7}`, size `3`.
3. Union `{1,2,3,4,5,7}`; intersection `{3,5}`; differences `A∖B={1,2}` and `B∖A={4,7}`; symmetric difference `{1,2,4,7}`. `|A∪B|=4+4-2=6`.
4. (a) List; (b) Set; (c) Multiset or Map from code to count; (d) Map from ID to score.
5. If appended directly to the list, two positions could hold the same value, violating the uniqueness invariant. `contains` must scan `O(n)` elements in the worst case; `add` is therefore `O(n)`.
6. Not enough information: identical `hash` **does not prove** two objects are equal. You must know the equality rule used by the Set; if it only compares `id` they collide as duplicates, if it also compares `name` they may be two distinct elements.
7. Scanning the array `q` times is `O(qn)` worst-case; building a Hash Set and querying is `O(n+q)` expected when hashes distribute well and hashing/comparing keys have appropriate costs. Collisions, rehashing, and expensive keys change actual costs.
8. Iterate through the original sequence, keeping `seen=set()` and `result=[]`; only append to `result` and add to `seen` when the element is not in `seen`. Result is in first-seen order.
9. Examples: adding the same `x` twice leaves the set unchanged compared to adding it once; `size(add(S,x))` increases by at most one; after `discard(S,x)`, `x` is not in the set; `A∪A=A`; `A∩A=A`; `|A∪B|=|A|+|B|-|A∩B|`.

</details>

## 14. Key Takeaways

**A Set is an ADT of distinct elements; adding an element already present does not create a second copy.** The logical state of the set and operations `contains`, `add`, `discard`, `union`, `intersection`, or `difference` are defined independently of storage via array, hash table, tree, or bitset.

To use a Set properly, define the **equality rule**, **uniqueness invariant**, **required output type**, and **implementation cost**. A Set is well-suited for membership lookup, deduplication, and tracking visited objects; however, if you need **order, repetition counts, or values associated with keys**, use a List, Multiset, or Map respectively. Good data structure design always starts from the problem contract before choosing representations and algorithms.
