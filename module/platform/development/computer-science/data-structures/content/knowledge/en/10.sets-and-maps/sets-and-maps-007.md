# Union, Intersection, Difference, and Subset Testing

## 1. Why Do We Need Set Operations?

Suppose a learning application needs to answer these questions:

- **Which students** belong to at least one of the two groups?
- Which students belong **simultaneously** to both groups?
- Who is in group A **but not** in group B?
- Are all permissions required by an action included in the **set of permissions granted to the user**?

These questions correspond to **union**, **intersection**, **difference**, and **subset** checks. The **set** data structure represents a collection of **non-repeating** elements; the **map/dictionary** structure associates **unique keys** with values and enables applying many set ideas to keys.

In the **Sets and Maps** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, understanding these operations helps you choose properly among hash sets, ordered sets, sorted arrays, and bit sequences. These trade-offs involve invariants, operations, and time–space costs, much like choosing among arrays, linked lists, stacks, queues, hash tables, trees, heaps, or graph representations.

**Lesson objectives:**

1. Write and explain `A ∪ B`, `A ∩ B`, `A \ B`, and `A ⊆ B` accurately.
2. Distinguish subset, proper subset, equality, and disjoint sets.
3. Implement using Python `set`/`frozenset` and understand the difference between **creating a new result** and **mutating an existing set**.
4. Analyze time and space by representation: hash tables, sorted data, trees, and bitsets.
5. Apply set operations to permission checks, data diffs, graph adjacency lists, and map keys.

## 2. Mathematical Model: Elements, Sets, and Universe

A set `A` consists of elements satisfying some condition. Notation:

- `x ∈ A`: element `x` belongs to set `A`.
- `x ∉ A`: element `x` does not belong to set `A`.
- `∅`: the empty set.
- `|A|`: number of **distinct** elements in `A`, also called set cardinality.
- `U`: the **universe**, the domain of elements under consideration.

Example:

\[
A=\{1,2,3,5\},\quad B=\{3,4,5,8\},\quad
U=\{1,2,3,4,5,6,7,8\}.
\]

We have `3 ∈ A`, `4 ∉ A`, `|A| = 4`, and `|B| = 4`.

A set **carries no occurrence counts**. For instance, `{1, 1, 2}` and `{1, 2}` represent the same set. Within a set, element `1` exists only **once**. To store counts per value, you need a **multiset/bag** or a `value → count` map.

Mathematically, a set has **no element ordering**. Although an implementation may emit elements in some particular order, iteration order is not the essence of `∪`, `∩`, `\`, or `⊆`.

### 2.1. Result Comparison Table

| Operation | Notation | Result for `A`, `B` above |
| --- | --- | --- |
| Union | `A ∪ B` | `{1, 2, 3, 4, 5, 8}` |
| Intersection | `A ∩ B` | `{3, 5}` |
| Difference A minus B | `A \ B` | `{1, 2}` |
| Difference B minus A | `B \ A` | `{4, 8}` |
| Symmetric difference | `A △ B` | `{1, 2, 4, 8}` |

In the example, `A` is **not** a subset of `B` because `1 ∈ A` yet `1 ∉ B`. Similarly, `B` is not a subset of `A` because `4 ∈ B` yet `4 ∉ A`.

## 3. Union: Taking Every Element Present in at Least One Set

**Definition:**

\[
A\cup B=\{x\mid x\in A\ \lor\ x\in B\}.
\]

The condition `∨` is logical **or**: an element belongs to the result if it is in A, in B, **or in both**.

With `A = {1,2,3,5}` and `B = {3,4,5,8}`:

```text
A:            1  2  3  5
B:                  3  4  5  8
Union A ∪ B:  1  2  3  4  5  8
```

The numbers `3` and `5` appear in both A and B, yet are **not duplicated** in the result.

### Properties to Remember

1. **Commutative:** `A ∪ B = B ∪ A`.
2. **Associative:** `(A ∪ B) ∪ C = A ∪ (B ∪ C)`.
3. **Idempotent:** `A ∪ A = A`.
4. **Identity element:** `A ∪ ∅ = A`.
5. **Covering:** `A ⊆ A ∪ B` and `B ⊆ A ∪ B`.

In particular, union **does not increase element count by the sum of sizes** if the two sets overlap:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

In the example: `4 + 4 - 2 = 6` elements. Subtracting `|A ∩ B|` avoids double-counting elements present in both sets.

## 4. Intersection: Taking Elements Belonging to Both Sets Simultaneously

**Definition:**

\[
A\cap B=\{x\mid x\in A\ \land\ x\in B\}.
\]

The condition `∧` is **and**: only elements simultaneously present in both sets are kept.

With the initial example, `A ∩ B = {3,5}`.

**Properties:**

- `A ∩ B = B ∩ A`: commutative.
- `(A ∩ B) ∩ C = A ∩ (B ∩ C)`: associative.
- `A ∩ A = A`: idempotent.
- `A ∩ ∅ = ∅`.
- `A ∩ B ⊆ A` and `A ∩ B ⊆ B`.

### 4.1. Disjoint Sets

Two sets are **disjoint** when:

\[
A\cap B=\varnothing.
\]

For example, `{2,4,6}` and `{1,3,5}` are disjoint. **Disjoint differs from unequal**: two sets can be unequal yet still share elements, like A and B in the main example.

### 4.2. Applying Intersection to a Problem

Let `registered` be the set of registered people and `paid` be the set of people who have paid. To get the list of people **both registered and paid**, use `registered ∩ paid`. If you only need to check **whether there is any overlap**, a disjointness test can be used without storing the whole result set.

## 5. Difference: Elements in A but Not in B

**Definition:**

\[
A\setminus B=\{x\mid x\in A\ \land\ x\notin B\}.
\]

With the example:

\[
A\setminus B=\{1,2\},\qquad B\setminus A=\{4,8\}.
\]

**Difference is not commutative in general:** `A \ B ≠ B \ A`.

Some basic identities:

- `A \ ∅ = A`.
- `A \ A = ∅`.
- `∅ \ A = ∅`.
- `A \ B = A \ (A ∩ B)`.
- `A = (A \ B) ∪ (A ∩ B)` and the two sets on the right-hand side are disjoint.

Practical example: `before` is the set of IDs present before synchronization, and `after` is the set of IDs in the new snapshot.

- `after \ before`: **added IDs**.
- `before \ after`: **deleted IDs**.
- `before ∩ after`: **IDs still present in both versions**.

**Note:** the same ID appearing in both versions **does not mean the record contents are unchanged**. To check changed data fields, compare the corresponding values in a map or database.

### 5.1. Symmetric Difference: Bidirectional Membership Changes

**Symmetric difference** takes elements belonging to **exactly one of the two** sets:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

In the example, `A △ B = {1,2,4,8}`. In an ID synchronization problem, this is the set of IDs whose **existence status changed**, though it does not tell which IDs were added and which were removed without checking directional differences.

## 6. Subset, Proper Subset, and Equality

### 6.1. Non-Strict Subset: `A ⊆ B`

**Definition:**

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\ (x\in A\Rightarrow x\in B).
\]

Every element of A must be in B. **B is not required to have more elements than A.**

Example:

```text
C = {1, 3}
A = {1, 2, 3, 5}

C ⊆ A        true
A ⊆ A        true
∅ ⊆ A        true
```

The rule **the empty set is a subset of every set** holds because no element of the empty set violates `x ∈ A ⇒ x ∈ B`. This is also called *vacuous truth*.

### 6.2. Proper Subset: `A ⊂ B`

By the **convention used in this lesson**, `A ⊂ B` means **proper subset**:

\[
A\subset B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ A\ne B.
\]

Thus `C ⊂ A`, whereas `A ⊂ A` is **false**. Note that some texts use `⊂` for non-strict subset; to avoid ambiguity, write `A ⊊ B` explicitly for proper subset.

For finite sets:

\[
A\subset B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ |A|<|B|.
\]

For infinite sets, comparing sizes does not capture every proper subset relation. For example, `{2,4,6,...}` is a proper subset of positive integers, even though both are countably infinite.

### 6.3. Three Equivalent Ways to Test Subset

For all sets A and B:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\setminus B=\varnothing
\quad\Longleftrightarrow\quad
A\cap B=A
\quad\Longleftrightarrow\quad
A\cup B=B.
\]

Algorithmically, the most direct approach is usually: **iterate every element of A and check whether each belongs to B**. Upon encountering one missing element, you can **return false immediately** without constructing an intersection or difference set.

### 6.4. Equality and Two-Way Inclusion

\[
A=B\quad\Longleftrightarrow\quad
A\subseteq B\ \land\ B\subseteq A.
\]

Two equal sets **do not need the same iteration order**. For finite sets, `A ⊆ B` and `|A| = |B|` also suffice to conclude `A = B`.

For instance, `{1,2,3} = {3,2,1}` in set terms, even though lists `[1,2,3]` and `[3,2,1]` are two sequences with different orders.

## 7. Truth Table and Useful Transformation Laws

To tell whether an element `x` belongs to a result, consider the two states `x ∈ A` and `x ∈ B`:

| `x ∈ A` | `x ∈ B` | `x ∈ A∪B` | `x ∈ A∩B` | `x ∈ A\B` | `x ∈ A△B` |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 0 | 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 0 | 1 |
| 1 | 0 | 1 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 0 | 0 |

Identities useful for optimizing or verifying set expressions:

**Distributive:**

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C)
\]

\[
A\cup(B\cap C)=(A\cup B)\cap(A\cup C).
\]

**Difference and intersection:**

\[
A\setminus(B\cup C)=(A\setminus B)\cap(A\setminus C).
\]

**De Morgan's laws**, once the universe `U` and complement `A^c = U\setminus A` are specified:

\[
(A\cup B)^c=A^c\cap B^c,\qquad
(A\cap B)^c=A^c\cup B^c.
\]

**Never take a complement without specifying universe `U`.** Given the universe of registered users, "users not in A" means `U \ A`, not every imaginable object in the system.

### Short Element-Wise Proof

To prove `A \ B = ∅` is equivalent to `A ⊆ B`:

1. If `A \ B = ∅`, no element belongs to A while being absent from B. Hence every element of A belongs to B, i.e., `A ⊆ B`.
2. Conversely, if `A ⊆ B`, every element in A is also in B; there cannot be any element in `A \ B`. Therefore `A \ B = ∅`.

This **membership-condition proof style** is often simpler than drawing Venn diagrams for multi-set expressions.

## 8. Python Practice: `set`, `frozenset`, and Operators

Python provides `set` for **mutable** sets and `frozenset` for **membership-immutable** sets. Elements in both types must be **hashable** under Python's rules.

```python
A = {1, 2, 3, 5}
B = {3, 4, 5, 8}
C = {1, 3}

print(sorted(A | B))          # [1, 2, 3, 4, 5, 8]  union
print(sorted(A & B))          # [3, 5]              intersection
print(sorted(A - B))          # [1, 2]              difference A \ B
print(sorted(B - A))          # [4, 8]              difference B \ A
print(sorted(A ^ B))          # [1, 2, 4, 8]        symmetric difference

print(C <= A)                 # True: subset
print(C < A)                  # True: proper subset
print(A <= A)                 # True
print(A < A)                  # False
print(A == {5, 3, 2, 1})     # True: order ignored
print(A.isdisjoint({6, 7}))   # True: empty intersection
```

In the example, `sorted(...)` is solely to **print results in an easily verifiable order**; a `set` itself is not a sorted sequence.

### 8.1. Corresponding Operators and Methods

| Purpose | Operator between sets | Method |
| --- | --- | --- |
| Union | `A \| B` | `A.union(B)` |
| Intersection | `A & B` | `A.intersection(B)` |
| Difference | `A - B` | `A.difference(B)` |
| Symmetric difference | `A ^ B` | `A.symmetric_difference(B)` |
| Subset | `A <= B` | `A.issubset(B)` |
| Proper subset | `A < B` | `A < B` |
| Superset | `A >= B` | `A.issuperset(B)` |
| Disjoint sets | No need to build intersection | `A.isdisjoint(B)` |

**Parameter difference:** methods such as `union`, `intersection`, `difference`, and `issubset` accept any appropriate **iterable** such as a list or generator, whereas binary operators `|`, `&`, `-`, `^` generally require operands from the set/set-like family supporting them.

```python
A = {1, 2}

print(A.union([2, 3]))       # {1, 2, 3}
print(A.issubset([1, 2, 3]))  # True

# A | [2, 3]                 # TypeError: list is not a set operand
print(A | set([2, 3]))       # {1, 2, 3}
```

### 8.2. Creating a New Set vs. Modifying an Existing Set

Expressions `A | B`, `A & B`, `A - B` normally create **a new result set** without mutating A.

```python
original = {1, 2}
other = {2, 3}

merged = original | other
print(sorted(merged))        # [1, 2, 3]
print(sorted(original))      # [1, 2]: unchanged

original.update(other)       # Updates original in place
print(sorted(original))      # [1, 2, 3]
```

In-place update methods:

- `A.update(B)` or `A |= B`: adds all elements from B.
- `A.intersection_update(B)` or `A &= B`: keeps only common elements.
- `A.difference_update(B)` or `A -= B`: removes elements belonging to B.
- `A.symmetric_difference_update(B)` or `A ^= B`: toggles membership against B.

With `frozenset`, there are no membership-mutating methods; create a new set from the result if needed.

### 8.3. Empty Set and Duplicate Elements

```python
empty_set = set()
not_a_set = {}                       # This is an empty dict!
print(type(empty_set).__name__)     # set
print(type(not_a_set).__name__)     # dict

duplicates = set([1, 1, 2, 2, 3])
print(sorted(duplicates))           # [1, 2, 3]
print(len(duplicates))              # 3

print(empty_set.issubset({1, 2}))   # True
print(empty_set < {1, 2})           # True
print(empty_set < empty_set)        # False
```

This directly impacts **proper subset** checks: two empty sets are **equal**, so neither is a proper subset of the other.

## 9. Designing a Subset-Checking Algorithm

Given sets `A` and `B`. To know if `A ⊆ B`, there is a direct solution:

```text
IS_SUBSET(A, B):
    for each element x in A:
        if x not in B:
            return false
    return true
```

**Loop invariant:** before checking the next element, every element of A already inspected belongs to B. Finding one element not in B suffices to conclude **not a subset**. If the loop finishes without a counterexample, all elements of A satisfied the condition, so return true.

### 9.1. Simple Optimization When Sizes Are Available

For two **finite** sets:

```text
if |A| > |B|:
    return false
```

A finite set with more elements cannot be a subset of a set with fewer elements. This condition is a **fast filter**, not a replacement for membership checks.

For example, `A = {1, 2}` and `B = {3, 4, 5}` have `|A| < |B|`, yet `A ⊆ B` is still **false**.

### 9.2. Python Function Returning Both Result and Counterexample

```python
def subset_with_witness(required, available):
    """
    required, available: finite sets.
    Return (is_subset, missing_element).
    When true, missing_element is None.
    """
    if len(required) > len(available):
        # Simple way: still find one missing element to explain the result.
        for item in required:
            if item not in available:
                return False, item
        raise AssertionError("Inconsistent set sizes")

    for item in required:
        if item not in available:
            return False, item

    return True, None


required = {"read", "export"}
granted = {"read", "write"}

ok, missing = subset_with_witness(required, granted)
print(ok)                       # False
print(missing)                  # export
print(required <= granted)      # False
```

In real permission-checking code, `None` might be a set element; to avoid ambiguity between "no counterexample" and element `None`, return a struct with a dedicated `ok` flag like the example or use a separate sentinel object.

**Why not always compute `required - granted`?** If you only need to know whether permissions suffice, checking element-by-element can **stop immediately at the first missing element**, avoiding allocating a new set. If a **complete list of missing permissions** is needed, set difference is more suitable.

## 10. Complexity: Depends on How the Set Is Stored

Let `a = |A|`, `b = |B|`, and `u` be the finite index-universe size if using a bitset. A set operation on paper does not dictate a single algorithm; cost depends on the underlying structure.

### 10.1. Hash Set

A hash set maps elements via a hash function into a table with collision handling. With well-distributed hashes and appropriate load management, membership check, insertion, or deletion of one element is usually **`O(1)` expected**, not a constant-time guarantee in every case.

Suppose we use a hash set as the result:

- **Union:** copy or iterate all elements of A, then add each element of B; **`O(a+b)` expected**.
- **Intersection:** iterate the smaller set and check membership in the other set; **`O(min(a,b))` expected**, plus space for the result.
- **Difference A \ B:** iterate A and check each element in B; **`O(a)` expected** if B supports expected constant-time membership checks.
- **Checking A ⊆ B:** iterate A and check each element in B; **`O(a)` expected**, can terminate early.
- **Disjoint check:** iterate the smaller set and look up in the other; **`O(min(a,b))` expected**, can terminate as soon as a common element is seen.

These bounds reflect **reference algorithms** and do not necessarily match every detail of every library. With poor hashes or adversarial collisions, single-element lookups can degrade, even to `O(n)` in simple implementations, degrading total time.

### 10.2. Sorted Lists

If both `A` and `B` are stored as **sorted sequences without duplicate elements**, **two pointers** can advance left to right:

```text
left[i] and right[j]

If the two values are equal:
    intersection: emit value to result
    increment both i and j
If left[i] < right[j]:
    difference A\B: this element belongs to A but not B
    increment i
If left[i] > right[j]:
    difference B\A: this element belongs to B but not A
    increment j
```

The entire scan takes `O(a+b)` time. **Prerequisite:** the data is already sorted under the **same comparison order**. If unsorted, prior sorting cost must be included in the problem.

```python
def intersect_sorted_unique(left, right):
    """Both sequences are ascending, with no duplicate elements."""
    i = j = 0
    result = []

    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            result.append(left[i])
            i += 1
            j += 1
        elif left[i] < right[j]:
            i += 1
        else:
            j += 1

    return result


print(intersect_sorted_unique([1, 2, 3, 5], [3, 4, 5, 8]))
# [3, 5]
```

If inputs **contain duplicates**, the code above may emit an element multiple times; deduplicate or adjust the loop to preserve **set** semantics.

### 10.3. Balanced Search Tree (*Ordered Set*)

An ordered set can typically be implemented with a **self-balancing search tree**. Lookup, insertion, and deletion of an element are **`O(log n)` worst-case** when the balance invariant is maintained. Iterating `a` elements and looking up in a tree of `b` elements takes roughly `O(a log(b+1))` to check subset, excluding initial tree construction.

Distinctive benefits are **ascending iteration, range queries, and nearest-element lookups**. Trees are not always faster than hash sets: tree nodes have pointers/metadata, often incurring overhead and different memory locality.

### 10.4. Selection Comparison Table

| Representation | Membership check | Intersection of two sets | Notable memory | Suitable when |
| --- | --- | --- | --- | --- |
| Hash set | `O(1)` expected | `O(min(a,b))` expected by checking against the other set | Table with spare capacity, buckets/metadata, element objects | Frequent lookups, insertions/deletions |
| Sorted sequence | `O(log n)` binary search | `O(a+b)` via two pointers | Contiguous array buffer, low metadata | Heavy reads/scans; rarely changing data |
| Balanced tree | `O(log n)` | Iterate/look up elements or merge two sorted iterators | Nodes, pointers, balance metadata | Need ordering and range queries |
| Bitset over universe of `u` elements | `O(1)` word-wise | `O(ceil(u/w))` word operations | Near `u` bits + padding bits | Dense, stable index universe |

Complexities in the table assume **processing one key or one fixed-width machine word is constant-time**. With very long string keys, hashing or comparing keys adds cost proportional to key length; with arbitrary-width integers, bitwise operations also incur cost proportional to representation size.

## 11. Bitset: Union, Intersection, and Subset via Bitwise Operations

When the universe consists of indices `0,1,...,u-1` and `u` is not too large, we can dedicate **one bit per element**:

```text
Universe:     7  6  5  4  3  2  1  0
A = {0,2,5}   0  0  1  0  0  1  0  1   = 00100101
B = {2,3,5}   0  0  1  0  1  1  0  0   = 00101100
```

On words sharing the same index mapping:

- **Union**: bitwise **OR** (`|`).
- **Intersection**: bitwise **AND** (`&`).
- **Difference A \ B**: `A & ~B`, masked to the universe bounds when needed.
- **Symmetric difference**: bitwise **XOR** (`^`).
- **Subset A ⊆ B**: `(A & B) == A` or `(A & ~B) == 0` within the defined universe.

Example using Python integers as an 8-element bitmask:

```python
U_SIZE = 8
U_MASK = (1 << U_SIZE) - 1

def encode_set(items):
    mask = 0
    for x in items:
        if not 0 <= x < U_SIZE:
            raise ValueError(f"Element {x} out of range")
        mask |= 1 << x
    return mask

def decode_set(mask):
    return {i for i in range(U_SIZE) if mask & (1 << i)}

A = encode_set({0, 2, 5})
B = encode_set({2, 3, 5})

print(sorted(decode_set(A | B)))                # [0, 2, 3, 5]
print(sorted(decode_set(A & B)))                # [2, 5]
print(sorted(decode_set((A & ~B) & U_MASK)))    # [0]
print(sorted(decode_set(A ^ B)))                # [0, 3]
print((A & B) == A)                            # False
print((encode_set({2, 5}) & B) == encode_set({2, 5}))  # True
```

**Why is `U_MASK` needed?** Python `int` has arbitrary width, and `~` does not produce an "8-bit word" but returns an integer with unlimited sign-bit semantics. When taking complement `~A`, mask with `U_MASK` if you want the **complement within universe 0..7**.

If a bitset spans multiple `w`-bit words, AND/OR/XOR must be applied **word-by-corresponding-word**, handling padding bits in the final word. Subset can be checked by verifying **no word has a bit set in A that is cleared in B**. This model costs `O(ceil(u/w))` for whole-array operations and roughly `u/8` bytes of space, though it can be wasteful when the universe is huge and active elements are very sparse.

**Important limitation:** using a huge Python integer to simulate a bitset is an algorithmic choice, **not proof** that operations on million-bit integers are `O(1)`. Only in a bitset implemented over fixed-width word arrays can each machine-word operation be treated as an `O(1)` unit.

## 12. Connecting with Maps: Set Operations on Keys

A **map/dictionary** stores `key → value` pairs, where each key appears at most once. The set of keys of a map is a **set**, while the map also stores **values attached to each key**.

For example, two snapshots of task statuses:

```python
before = {
    "frontend": "done",
    "api": "pending",
    "worker": "done",
}

after = {
    "api": "done",
    "worker": "done",
    "docs": "new",
}

old_keys = set(before)
new_keys = set(after)

added = new_keys - old_keys
removed = old_keys - new_keys
common = old_keys & new_keys

print(sorted(added))         # ['docs']
print(sorted(removed))       # ['frontend']
print(sorted(common))        # ['api', 'worker']

changed_values = {
    key for key in common if before[key] != after[key]
}
print(sorted(changed_values)) # ['api']
```

Here, **key intersection** identifies tasks present in both snapshots; the **value comparison** step then detects that task `api` changed from `pending` to `done`.

### 12.1. Key Union Does Not Define Value Merging Rules

If two maps share key `"api"` with **different values**, writing "union of two key sets" does not specify which value should be kept.

In Python 3.9+, `dict | dict` performs a **mapping merge**, normally taking the value from the **right-hand operand** on duplicate keys:

```python
left = {"x": 1, "shared": "old"}
right = {"y": 2, "shared": "new"}

merged = left | right
print(merged)
# {'x': 1, 'shared': 'new', 'y': 2}
```

This is **not** a plain set union over `(key,value)` pairs. In real applications, duplicate-key resolution policies may prefer the newer version, prefer the older version, reject conflicts, or combine values by custom rules.

### 12.2. Subset Relation on Keys and Business Requirements

Suppose a function requires keys `required_keys`. The **sufficient fields** check is:

```python
required_keys = {"id", "timestamp"}
payload = {"id": 12, "timestamp": 170, "source": "mobile"}

print(required_keys.issubset(payload.keys()))  # True
missing = required_keys.difference(payload.keys())
print(missing)                         # set()
```

This condition **only** verifies that keys exist, not types or valid values. If `timestamp` must be non-negative, an independent validation step is still needed. The distinction between **map key set** and **map values** is crucial in data processing.

## 13. Application Scenarios

### 13.1. Access Permission Checking

Let `required` be the permissions an operation needs and `granted` be the permissions the account holds:

```python
required = {"read", "export"}
granted = {"read", "write", "export"}

allowed = required.issubset(granted)
print(allowed)                 # True
```

**Domain invariant:** allow only when **every required permission** belongs to the granted permission set. Checking for non-empty intersection (`required & granted`) is wrong if the user holds only **one** of several required permissions.

If `required = ∅`, the subset condition is mathematically true. Security systems may also enforce other conditions such as authentication, account status, resource ownership, or default-deny policies; subset checks model **only one part** of the decision.

### 13.2. Mutual Friends and Common Neighbors in Graphs

An undirected graph can store each vertex's adjacency list as a set if fast edge lookup is needed. **The intersection of two neighbor sets** gives vertices adjacent to both vertices:

```python
neighbors = {
    "A": {"B", "C", "D"},
    "B": {"A", "C", "E"},
    "C": {"A", "B", "D"},
    "D": {"A", "C"},
    "E": {"B"},
}

common = neighbors["A"] & neighbors["B"]
print(sorted(common))          # ['C']

is_neighbor = "C" in neighbors["A"]
print(is_neighbor)             # True
```

If the graph is stored using **neighbor lists**, intersecting two lists does not automatically behave like set intersection unless converted to sets or handled by a suitable algorithm. Converting each list to a set has time and memory cost; the choice must depend on **common-neighbor query frequency**, duplicate-edge possibility, and ordering needs.

### 13.3. Detecting Added and Removed Records During Sync

Two ID sets `snapshot_before` and `snapshot_after` enable:

```python
snapshot_before = {11, 12, 15}
snapshot_after = {12, 15, 20, 25}

added_ids = snapshot_after - snapshot_before
removed_ids = snapshot_before - snapshot_after
kept_ids = snapshot_before & snapshot_after

print(sorted(added_ids))        # [20, 25]
print(sorted(removed_ids))      # [11]
print(sorted(kept_ids))         # [12, 15]
```

To detect content edits for **IDs that still exist**, you must compare `id → record` maps, content hashes, or record versions. Having only ID sets is insufficient to detect internal record changes.

## 14. Common Mistakes

### 14.1. Confusing Intersection with Checking All Required Elements

`required & granted` only lists **overlapping** permissions. If the result is non-empty, it proves **at least one** common permission exists, not that all required permissions are granted. Use `required <= granted`.

### 14.2. Confusing Subset with Proper Subset

`A <= A` is always true. `A < A` is always false. Do not use `<` if the problem permits the two sets to be equal.

### 14.3. Swapping Operands of Difference

`A - B` and `B - A` generally differ. When comparing two versions, name variables clearly as `added`, `removed` and verify subtraction direction with a small example.

### 14.4. Counting Duplicates as in a Multiset

`set([1,1,2])` has only two elements. If the problem counts **how many times** a student attended or how many rows share an ID, use a frequency map/`collections.Counter` instead of deduplicating with a set.

### 14.5. Putting Unhashable Elements into a Python `set`

Mutable `list` and `dict` cannot serve as standard `set` elements. A tuple is hashable only if its inner elements are hashable as well.

```python
ok = {(1, "A"), (2, "B")}
print(len(ok))               # 2

# bad = {[1, 2]}             # TypeError: unhashable type: 'list'
```

Keys or elements of a hash set must not be mutated in a way that alters **hash/equality** while inside the structure. Otherwise, lookup invariants can break.

### 14.6. Modifying a Set While Iterating Over It

Changing the size of a Python `set` inside a direct loop can raise `RuntimeError`. To filter, build a new set or iterate over a snapshot:

```python
items = {1, 2, 3, 4, 5}
items = {x for x in items if x % 2 == 0}
print(sorted(items))        # [2, 4]
```

### 14.7. Relying on the Print Order of a `set`

A set is not an ordered sequence under Python's contract. Do not write tests comparing the string representation of a set when order is meaningless. Use direct set comparison or `sorted(...)` for comparable elements.

### 14.8. Confusing Set Operations with Map Operations

`set(map_a) | set(map_b)` only takes the union of **keys**. It does not decide which value wins when keys collide. Do not use key results alone to infer which records changed content.

### 14.9. Omitting the Universe When Taking a Complement

"Not in set A" must be understood within a defined **universe U**: `U - A`. In finite-length bitsets, mask bitwise NOT so bits outside the universe are not set.

### 14.10. Claiming Hash Set Operations Are Always `O(1)`

`O(1)` is an **expected** cost under good hashing and appropriate load factors. Processing long keys, collisions, or adversarial inputs can yield higher costs. Measure empirically and review worst-case requirements before choosing.

## 15. Testing and Verifying Invariants

Set operations have many **algebraic properties** usable for property-based testing:

1. `A | B == B | A` and `A & B == B & A`.
2. `A | A == A`; `A & A == A`.
3. `A - A == set()`.
4. `(A - B).isdisjoint(B)`.
5. `(A & B) <= A` and `(A & B) <= B`.
6. `(A - B) | (A & B) == A`.
7. `A <= B` if and only if `not (A - B)`.
8. `len(A | B) == len(A) + len(B) - len(A & B)`.

```python
def check_set_laws(a, b):
    assert (a | b) == (b | a)
    assert (a & b) == (b & a)
    assert (a | a) == a
    assert (a & a) == a
    assert (a - a) == set()
    assert (a - b).isdisjoint(b)
    assert ((a - b) | (a & b)) == a
    assert (a <= b) == (not (a - b))
    assert len(a | b) == len(a) + len(b) - len(a & b)


check_set_laws({1, 2, 3, 5}, {3, 4, 5, 8})
check_set_laws(set(), set())
check_set_laws({1}, set())
check_set_laws({1, 2}, {1, 2})
```

**Edge cases to test:** two empty sets; one empty set; two equal sets; two disjoint sets; a proper subset; inputs containing **duplicates before converting to a set**; and keys with identical hashes yet different values if implementing a hash table yourself.

If implementing a hash set yourself, beyond these laws you must also test **collision-handling invariants**, deletion/slot marking, resizing, element count, and consistency between the hash function and equality.

## 16. Representation Selection Process

When encountering a problem needing union, intersection, difference, or subset checks:

1. **Determine semantics:** do you need unique elements or occurrence counts as well? If counts are needed, use a multiset/count map.
2. **Determine domain:** are keys contiguous IDs in a small universe, strings, or objects? Are ordering or range queries required?
3. **Identify dominant operations:** membership checks, intersecting two large sets, finding added/deleted IDs, or continuous insertions/deletions?
4. **Determine independence and mutability:** are snapshots needed, can keys/objects mutate, is data shared across components?
5. **Estimate complexity:** in terms of `a`, `b`, query count, hash/comparison costs, and universe `u` if using a bitset.
6. **Account for actual memory:** hash tables have spare capacity, trees have nodes, bitsets have padding bits; union/intersection/difference results also need space if constructing a new set.
7. **Use algebraic laws for testing:** especially `∅`, equal sets, proper subsets, and disjoint sets.

A **hash set** is usually convenient when data is distinct, additions/deletions are frequent, and fast expected lookups matter. A **sorted sequence** suits rarely changing data needing ordered scans/intersections. A **balanced tree** suits ordering or range-query requirements. A **bitset** suits dense, fixed universes and bulk bitwise operations. No single structure is best for all data.

## 17. Self-Check Exercises

**Exercise 1 — Manual computation.** Given `A = {2,4,5,7}`, `B = {1,4,6,7}`. Compute `A ∪ B`, `A ∩ B`, `A \ B`, `B \ A`, and `A △ B`. Verify the `|A∪B|` formula.

**Exercise 2 — Subset or not?** Given `C = {2,5}`, `A = {2,4,5,7}`, and `E = ∅`. Are `C ⊆ A`, `C ⊂ A`, `A ⊂ A`, `E ⊆ C`, and `E ⊂ E` true or false?

**Exercise 3 — Counterexample.** Find two finite sets with `|A| < |B|` yet `A ⊆ B` is **false**. Explain why comparing sizes alone is insufficient for subset checking.

**Exercise 4 — Change detection.** The prior snapshot has IDs `{10,11,15,20}`, and the new snapshot has `{11,20,21}`. Determine added IDs, removed IDs, and common IDs. Can you tell whether ID `11` changed value from the two ID sets alone?

**Exercise 5 — Python API.** Use `set` and operators to check whether `required = {"read", "write"}` is a subset of `granted = {"read", "export"}`. Print the list of missing permissions in lexicographical order.

**Exercise 6 — Ordered sets.** Two strictly ascending duplicate-free sequences are `[1,3,5,8]` and `[2,3,6,8]`. Use two pointers to compute the intersection and explain why each pointer only advances and never moves backward.

**Exercise 7 — Bitset.** With universe `U = {0,1,...,7}`, `A = {0,2,5}`, and `B = {2,3,5}`, encode as 8-bit bitmasks. Compute masks for union, intersection, and difference A \ B.

**Exercise 8 — Cost.** If A has 1,000 elements and B has 1,000,000 elements in hash sets, what is an efficient way to compute the intersection? Why iterate over the smaller set?

**Exercise 9 — Map.** Two maps share key `"user-1"` with different values. What does intersecting their key sets answer, and what does it **not** answer? Propose how to detect cases where values changed.

**Exercise 10 — Choosing a structure.** Consider two applications: (a) processing vertex sets with contiguous IDs from 0 to 10,000,000 with heavy intersection of state sets; (b) storing a few thousand IDs scattered across a universe of several billion IDs. Compare bitset and hash set in memory and operation cost.

### Reference Hints

- **Exercise 1:** `A∪B = {1,2,4,5,6,7}`, `A∩B = {4,7}`, `A\B = {2,5}`, `B\A = {1,6}`, `A△B = {1,2,5,6}`. `|A∪B| = 4+4-2 = 6`.
- **Exercise 2:** true, true, false, true, false.
- **Exercise 4:** added `{21}`, removed `{10,15}`, common `{11,20}`; not enough information to know whether `11`'s value changed.
- **Exercise 5:** insufficient permissions; missing permission set is `{"write"}`.
- **Exercise 7:** `A = 0b00100101`, `B = 0b00101100`, union `0b00101101`, intersection `0b00100100`, difference A \ B `0b00000001`.

## 18. Key Takeaways

**Union** `A ∪ B` takes elements in **at least one** set; **intersection** `A ∩ B` takes elements in **both**; **difference** `A \ B` takes elements in A **but not** in B; **subset** `A ⊆ B` means **every element of A lies in B**. Subset **permits equality**, whereas proper subset does not. In programming, `set` carries **duplicate-free element** semantics and `map` adds **values per key**, so set operations on keys do not automatically resolve value conflicts. Time and space of operations depend on **hash set, sorted sequence, balanced tree, or bitset**; select the representation based on invariants, query types, and domain characteristics.
