# Multisets and Storing Occurrence Counts

Suppose a shopping cart contains **three apples and two oranges**. With a standard *set*, we only know the cart has two kinds of items: **{apple, orange}**. However, when calculating the bill, checking inventory, or reconciling orders, the fact that **apple appears three times and orange appears two times** is what matters. The data structure that models this scenario accurately is a **multiset** (also called a *bag*).

A multiset stores **the number of occurrences of each value**, rather than treating identical copies as separate keys. A natural implementation uses a **map from element to count** (*frequency map*). Thinking in terms of count management helps solve problems such as comparing sequences regardless of order, finding string permutations, analyzing logs, counting sliding-window states, managing inventory, and representing parallel edges in graphs.

This lesson belongs to the **Sets and Maps** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. We study the specification, invariants, operations, implementations, and time/space costs of multisets, while distinguishing them from arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs to choose the right structure for each operation.

## 1. How Do Set, List, Map, and Multiset Differ?

Consider the input sequence:

~~~text
Input:       [A, B, A, C, A, B]

List:        [A, B, A, C, A, B]
             Preserves order and every occurrence.

Set:         {A, B, C}
             Keeps only distinct values.

Frequency map:
             A -> 3
             B -> 2
             C -> 1

Multiset:    {A×3, B×2, C×1}
             Cares only about copy counts, not order.
~~~

| Structure | Allows duplicates? | Preserves occurrence order? | Primary query served |
| --- | --- | --- | --- |
| **Array / list** | Yes | Yes | Element at index, positional operation sequences |
| **Set** | Does not store multiplicity | Depends on API; not part of mathematical set semantics | Whether a value exists |
| **Map** | Unique keys | Depends on map type | Value associated with a key |
| **Multiset** | Yes, via counts | No | How many times a value appears |

**A map is a representation; a multiset is an abstract data type.** When represented by a map, the keys are each distinct value, and the map values are positive integers recording multiplicities. A product price map (item code → price) is not a multiset, because prices are not occurrence counts.

Nor is a multiset necessarily a **sorted list**. A sorted list still stores every copy at its own index; a count map can collapse one million copies of A into a single entry **A → 1,000,000**.

## 2. Mathematical Specification: Multiplicity Function

Given a value universe \(U\), a multiset \(M\) is described by a function:

\[
c_M: U\to\mathbb{N}_0,\qquad
c_M(x)=\text{number of occurrences of }x,\qquad
\mathbb{N}_0=\{0,1,2,\ldots\}.
\]

A finite multiset has only finitely many values with positive counts. For example:

\[
M=\{a,a,a,b,c,c\},\quad
c_M(a)=3,\ c_M(b)=1,\ c_M(c)=2,\ c_M(z)=0.
\]

Three quantities to distinguish:

- **Support:** \(\operatorname{supp}(M)=\{x:c_M(x)>0\}\), i.e., the set containing all distinct values.
- **Total size counting duplicates:** \(|M|=\sum_x c_M(x)\).
- **Number of distinct values:** \(d=|\operatorname{supp}(M)|\).

For M above, **|M| = 6**, whereas **d = 3**. When a problem asks **how many elements**, you must clarify whether it asks for **total copies** or **number of distinct kinds**.

Two multisets are equal if **every value has the same count**:

\[
M=N \iff \forall x,\ c_M(x)=c_N(x).
\]

Thus the two sequences **[a, b, a, c]** and **[c, a, a, b]** represent the same multiset, whereas **[a, b, c]** does not. A multiset discards **occurrence order**, while retaining **multiplicity**.

## 3. Invariants When Storing a Multiset as a Frequency Map

Common representation:

~~~text
counts = {
    "apple": 3,
    "orange": 2,
    "banana": 1
}

total    = 6  (number of copies)
distinct = 3  (number of distinct keys)
~~~

A **canonical** storage scheme establishes these invariants:

1. Every stored key has a **positive integer count**, i.e., **count > 0**.
2. **Absence of a key** means an occurrence count of **0**.
3. When a count drops to **0**, the **key must be completely deleted** rather than keeping an entry with value 0.
4. If a **total** variable is maintained, **total = sum of all counts** always holds.
5. **The number of distinct elements** equals the **number of keys** in the map.

Why delete zero-count keys? Because if depleted keys are kept, **len(counts)** will no longer equal the number of currently present values; algorithms inspecting distinct count or iterating the support can easily break. On the other hand, if the goal is to **keep an SKU catalog even when out of stock**, you might intentionally store SKU → 0. In that case the map represents a **catalog and inventory**, no longer adhering to the sparse storage invariant of a canonical multiset.

**Note:** values like **None**, **0**, or an empty string can still be **elements being counted** if the key type and contract permit. They differ from a **count of 0**.

## 4. Basic Operations

For \(M=\{A\times2,B\times1\}\):

| Operation | Meaning | Example |
| --- | --- | --- |
| **add(x)** | Add one copy | add(A) changes count(A) from 2 to 3 |
| **add(x, k)** | Add k copies, k > 0 | add(C, 3) creates C×3 |
| **count(x)** | Get occurrence count | count(A) = 2 before adding |
| **contains(x)** | Check count(x) > 0 | contains(B) = True |
| **remove(x, k)** | Remove exact k copies; error if insufficient | remove(A, 2) removes key A |
| **discard(x, k)** | Remove up to k copies, no error if short | discard(B, 5) removes 1 copy |
| **remove_all(x)** | Remove all copies of x | Leaves {B×1} after remove_all(A) |
| **total()** | Total multiplicity | 3 in initial state |
| **distinct_count()** | Number of keys with count > 0 | 2 in initial state |
| **elements()** | Iterate all copies | A, A, B in an unspecified order |

Each API must clearly state behavior when **x is absent**, **k is non-positive**, or the requested removal amount **exceeds the current count**. In particular, **remove** and **discard** are not necessarily synonymous: one method errors if insufficient, while the other removes as many as are available.

## 5. Implementing Multiset with a Python Dictionary

The following example uses an **element → count** map and maintains a total variable so **total() is O(1)**. Added/removed amounts are positive integers, and no key has a non-positive count.

~~~python
class MultiSet:
    def __init__(self, iterable=()):
        self._counts = {}
        self._total = 0
        for item in iterable:
            self.add(item)

    @staticmethod
    def _require_positive(amount):
        if type(amount) is not int or amount <= 0:
            raise ValueError("amount must be a positive integer")

    def add(self, item, amount=1):
        self._require_positive(amount)
        self._counts[item] = self._counts.get(item, 0) + amount
        self._total += amount

    def count(self, item):
        return self._counts.get(item, 0)

    def contains(self, item):
        return self.count(item) > 0

    def remove(self, item, amount=1):
        self._require_positive(amount)
        old = self.count(item)
        if old < amount:
            raise ValueError("Not enough copies to remove")
        new = old - amount
        if new == 0:
            del self._counts[item]
        else:
            self._counts[item] = new
        self._total -= amount

    def discard(self, item, amount=1):
        self._require_positive(amount)
        removed = min(amount, self.count(item))
        if removed == 0:
            return 0
        new = self._counts[item] - removed
        if new == 0:
            del self._counts[item]
        else:
            self._counts[item] = new
        self._total -= removed
        return removed

    def remove_all(self, item):
        removed = self._counts.pop(item, 0)
        self._total -= removed
        return removed

    def total(self):
        return self._total

    def distinct_count(self):
        return len(self._counts)

    def elements(self):
        for item, times in self._counts.items():
            for _ in range(times):
                yield item

    def assert_invariants(self):
        assert all(
            type(c) is int and c > 0 for c in self._counts.values()
        )
        assert self._total == sum(self._counts.values())
        assert self._total >= len(self._counts)


bag = MultiSet(["apple", "orange", "apple"])
bag.add("apple", 2)
assert bag.count("apple") == 4
assert bag.count("orange") == 1
assert bag.total() == 5
assert bag.distinct_count() == 2

bag.remove("apple", 3)
assert bag.count("apple") == 1
assert bag.discard("orange", 10) == 1
assert not bag.contains("orange")
bag.assert_invariants()

assert list(bag.elements()) == ["apple"]
bag.remove_all("apple")
assert bag.total() == bag.distinct_count() == 0
bag.assert_invariants()
~~~

**Key assumption:** elements must be usable as dict keys, meaning they have **stable, consistent hash/equality** while stored. Python lists are unhashable; if you need to count a sequence as a key, you can convert it to a tuple of hashable values, provided that matches the problem's identity rule.

### Why Have the _total Variable?

Without storing the total, every total query must sum all counts, taking O(d) for d keys. The **_total** variable makes querying O(1), but it must be updated **accurately** on every operation. This is a common trade-off: **auxiliary data reduces query cost at the expense of maintaining an extra invariant**.

### Removing an Invalid Amount Must Not Partially Mutate State

If only one apple remains, **remove("apple", 100)** must raise an error and **leave both count and total unchanged**. In the example, the condition **old < amount** is checked prior to updating, so it does not produce a negative count. By contrast, **discard("apple", 100)** removes up to the available amount and returns the actual count removed.

## 6. collections.Counter: Convenient but More Flexible Than a Standard Multiset

Python provides **collections.Counter**, a dictionary subclass specialized for frequency counting:

~~~python
from collections import Counter

events = ["A", "B", "A", "C", "A", "B"]
freq = Counter(events)

assert freq["A"] == 3
assert freq["B"] == 2
assert freq["C"] == 1
assert freq["Z"] == 0  # Missing key reads as count 0.

freq.update(["B", "B"])
assert freq["B"] == 4
assert sum(freq.values()) == 8
assert freq.most_common(1) == [("B", 4)]
~~~

However, **Counter can retain zero and negative counts**, and does not automatically enforce the positive-integer-only invariant of a standard multiset:

~~~python
from collections import Counter

counts = Counter({"A": 2, "B": 1})
counts.subtract(["A", "A", "A", "B"])

assert counts["A"] == -1
assert counts["B"] == 0
assert len(counts) == 2       # Both keys still exist.
assert list(counts.elements()) == []

normalized = +counts          # Keep only positive counts.
assert normalized == Counter()
~~~

Distinguish carefully:

- **counter[x]** returns 0 for missing keys without inserting a new key.
- **len(counter)** counts keys still **stored**, including 0/negative counts; it does not always equal the number of values with positive multiplicity.
- **sum(counter.values())** or **Counter.total()** (available since Python 3.10) is an algebraic sum; if counts are negative, this is **not the cardinality of a valid multiset**.
- **elements()** yields only elements with **positive** counts.

Thus, Counter is convenient both for **multisets** and for **signed delta maps**. When non-positive counts must be eliminated, normalize or enforce the invariant yourself.

## 7. Operations on Multisets: Sum, Union, Intersection, Difference

Given:

\[
A=\{a\times2,b\times1\},\qquad B=\{a\times1,c\times2\}.
\]

| Operation | Count formula for each x | Result |
| --- | --- | --- |
| **Bag sum** | \(c_{A+B}(x)=c_A(x)+c_B(x)\) | {a×3, b×1, c×2} |
| **Union by max** | \(c_{A\cup B}(x)=\max(c_A(x),c_B(x))\) | {a×2, b×1, c×2} |
| **Intersection by min** | \(c_{A\cap B}(x)=\min(c_A(x),c_B(x))\) | {a×1} |
| **Truncated difference** | \(c_{A\setminus B}(x)=\max(c_A(x)-c_B(x),0)\) | {a×1, b×1} |
| **Inclusion** | \(A\subseteq B\iff \forall x,c_A(x)\le c_B(x)\) | False: A has two a's, B has only one a |

**Bag sum and union are not the same.** With a having multiplicity 2 in A and 1 in B, sum gives **3 copies**, while union gives **2 copies**. To combine the demand of two orders, **sum the counts**; to know the maximum quantity needed to satisfy **either of the two orders**, **union by max** can be used.

Counter provides the corresponding operations:

~~~python
from collections import Counter

a = Counter({"a": 2, "b": 1})
b = Counter({"a": 1, "c": 2})

assert a + b == Counter({"a": 3, "b": 1, "c": 2})
assert a | b == Counter({"a": 2, "b": 1, "c": 2})
assert a & b == Counter({"a": 1})
assert a - b == Counter({"a": 1, "b": 1})
~~~

With Counter's multiset operators, the result retains only entries with positive counts. Specifically, **a - b** drops non-positive counts, whereas **a.subtract(b)** is an in-place delta subtraction that can leave 0/negative values. Do not mix these two semantics in one algorithm.

## 8. Why Are Invariants Preserved After add/remove?

We prove this briefly by induction over the sequence of operations:

**Initialization:** empty map, total = 0. No key carries a non-positive count, and the total is accurate.

**Adding k > 0 copies of x:** if x is absent, create key with count = k; if present with count = c > 0, replace with c + k > 0. Increase total by exactly k. The invariant continues to hold.

**Removing k copies of x when sufficient:** if c > k, keep key with count = c - k > 0; if c = k, delete the key. Decrease total by exactly k. If **c < k**, raise an error **before updating**, preserving the old state.

**Sum/union/intersection/difference:** compute new counts using the formulas in Section 7; insert only keys with positive results into the map. The result remains a valid multiset.

**Edge case:** when removing the last copy of the last key, **total = 0** and **distinct_count = 0**. If an entry with count = 0 remained, the total count might be 0 yet the representation would no longer be canonical.

## 9. Counting Arrays, Hash Maps, and Balanced Trees

Let **N** be the total elements processed, **d** be the number of currently distinct values, and **U** be the size of a known finite ID universe (e.g., integers 0..U−1).

| Representation | Query count(x) | Add/remove one copy | Space for counts | Suitable when |
| --- | --- | --- | --- | --- |
| **Frequency array** of length U | O(1) if ID valid | O(1) | O(U) | Small, dense, known integer IDs |
| **Hash map** key → count | O(1) expected | O(1) expected | O(d) entries + hash overhead | Diverse keys, large or sparse universe |
| **Balanced search tree** key → count | O(log d) | O(log d) | O(d) nodes + links | Need ordered key iteration, bound lookups |
| **Sorted array of (key, count) pairs** | O(log d) via binary search | O(d) due to shifting | O(d) | Few updates, mostly read-heavy data |
| **Unsorted list of pairs** | O(d) | O(d) to locate key | O(d) | Very small d, simplicity prioritized |

**Hash maps do not guarantee O(1) worst-case for all inputs.** Hash collisions, key distribution, or implementation details can slow operations down; use **O(1) expected** and state appropriate assumptions. Balanced trees typically offer **O(log d)** guarantees under comparisons, in exchange for node and pointer storage overhead.

A frequency array fits well when **U = 256** for byte values. If U reaches billions while only a few hundred IDs exist, allocating an array of length U is wasteful; use a map or map IDs to a contiguous range.

~~~python
data = [1, 3, 1, 4, 3, 3]
universe_size = 5
freq = [0] * universe_size

for item in data:
    if not (0 <= item < universe_size):
        raise ValueError("ID out of range")
    freq[item] += 1

assert freq == [0, 2, 0, 3, 1]
assert sum(freq) == 6
assert sum(value > 0 for value in freq) == 3
~~~

In a counting array, **slots with count 0 can always exist** because the structure allocates all U positions. This is a different convention from a **sparse map storing only positive keys**, so **len(freq)** cannot be taken as the number of distinct kinds observed.

## 10. Processing Cost: Distinguishing N and d

With a hash map and assuming expected O(1) hash/equality costs:

| Task | Typical cost |
| --- | --- |
| Build map from N elements | O(N) expected |
| count, add, remove a single key | O(1) expected |
| Query distinct via map size | O(1) |
| Query total via maintained variable | O(1) |
| Recompute total by summing d counts | O(d) |
| Iterate all distinct keys | O(d) |
| Yield all copies sequentially via elements() | O(N) time, O(1) iterator state space beyond source data |
| Build a list of all N copies | O(N) time and O(N) result space |
| Merge two count maps | Typically O(d₁ + d₂) expected |

A multiset with **one million copies of "A"** may take only **one entry** in the map, yet if the user asks to **print all one million elements**, the program must still perform at least one million units of work. Compressing copies via a counter saves storage, not output work.

If keys are very long strings or objects with expensive hashing/comparison, lookup cost must also include **key length/complexity**. The O(1) notation here does not mean every key comparison is free.

## 11. Example: Do Two Sequences Have the Same Multiset?

Problem: are two sequences **permutations of each other**, ignoring order? This is a problem of comparing **occurrence counts**, not merely comparing key sets.

~~~text
A = [1, 2, 2, 3]
B = [2, 3, 2, 1]  -> Same multiset.
C = [1, 2, 3, 3]  -> Different multiset.

set(A) == set(C)  -> True, but A and C have different counts.
~~~

~~~python
from collections import Counter

def same_multiset(first, second):
    return Counter(first) == Counter(second)


assert same_multiset([1, 2, 2, 3], [2, 3, 2, 1])
assert not same_multiset([1, 2, 2, 3], [1, 2, 3, 3])
~~~

Building the maps from N total elements takes **O(N) expected** time and O(d) space for distinct keys. Comparing by **sorting both sequences** can also work, though it typically takes O(N log N) time in a comparison model and requires orderable values. With unhashable keys or specific ordering requirements, representation choices must change accordingly.

### Anagrams and Unicode

For two Unicode strings, **Python's Counter counts code points**, not automatically **perceived characters (grapheme clusters)**. When domain logic treats two canonically equivalent Unicode forms as the same character, normalize before counting:

~~~python
import unicodedata
from collections import Counter

def same_code_point_multiset(a, b):
    left = unicodedata.normalize("NFC", a)
    right = unicodedata.normalize("NFC", b)
    return Counter(left) == Counter(right)


assert same_code_point_multiset("éa", "ae\u0301")
~~~

This rule compares **multisets of code points after NFC**, not Vietnamese lexical collation, nor does it handle every grapheme cluster automatically. If the requirement is truly anagrams by user-perceived characters, use a proper grapheme segmentation algorithm and count each cluster.

## 12. Example: Shopping Cart and Inventory Management

Suppose inventory has **5 size-M shirts**, **2 size-L shirts**, and an order needs **3 size-M shirts**, **1 size-L shirt**:

~~~python
from collections import Counter

inventory = Counter({"shirt-M": 5, "shirt-L": 2})
order = Counter({"shirt-M": 3, "shirt-L": 1})

def can_fulfill(in_stock, requested):
    return all(
        amount > 0 and in_stock[item] >= amount
        for item, amount in requested.items()
    )


assert can_fulfill(inventory, order)

remaining = inventory - order
assert remaining == Counter({"shirt-M": 2, "shirt-L": 1})
~~~

For different orders, pick the right operation:

- **Sum counts** to compute total items requested across all orders.
- **Intersection by min** if asking how much of each item overlaps across both carts.
- **Truncated difference at 0** when computing remaining stock **after confirming sufficient supply**.
- **Union by max** if asking the maximum quantity of each item needed to fulfill **either of two orders**, not both simultaneously.

In real systems, **negative/zero** quantities in orders must be validated according to business rules. An SKU with 0 stock may still need to be stored in the product catalog; a product SKU catalog **differs** from a canonical multiset that keeps only keys with remaining copies.

**Concurrency note:** when two customers simultaneously read stock 2 and both order 2, without transactions/atomicity the system can oversell actual inventory. A frequency map alone does not guarantee consistency across threads or machines.

## 13. Example: Sliding Window with at Most k Distinct Values

Given a sequence, find the **longest contiguous segment** containing at most **k distinct values**. Here we must increment counts as an element enters the window and decrement counts as an element leaves the window.

~~~text
items = [A, B, A, C, C, B], k = 2

[A, B, A] has 2 distinct values, length 3.
[B, A, C] has 3 distinct values, invalid.
[C, C, B] has 2 distinct values, length 3.
~~~

~~~python
def longest_at_most_k_distinct(items, k):
    if k < 0:
        raise ValueError("k must be non-negative")

    counts = {}
    left = 0
    best_start = best_end = 0

    for right, value in enumerate(items):
        counts[value] = counts.get(value, 0) + 1

        while len(counts) > k:
            departing = items[left]
            counts[departing] -= 1
            if counts[departing] == 0:
                del counts[departing]
            left += 1

        if right + 1 - left > best_end - best_start:
            best_start = left
            best_end = right + 1

    return best_start, best_end  # Half-open interval.


data = ["A", "B", "A", "C", "C", "B"]
start, end = longest_at_most_k_distinct(data, 2)
assert data[start:end] == ["A", "B", "A"]
assert end - start == 3
assert longest_at_most_k_distinct(data, 0) == (0, 0)
~~~

**Invariant:** after each shrinking step, the map holds the exact occurrence counts of items in **items[left:right+1]**; counts are positive and **len(counts) ≤ k**. A key reaching count 0 must be deleted. Otherwise, keys seen in the past accumulate even though the current window no longer contains them, making **len(counts) > k** wrong.

Each element enters the window once and exits at most once. Thus total time is **O(N) expected**, and map space is **O(min(d,k+1))** during updates if there are d distinct keys overall. The result holds only two indices, avoiding copying all elements of the best segment.

This connects directly to **arrays**: arrays preserve order and allow two indices left/right, while the count map supplies **how many distinct values are currently in the segment**.

## 14. Example: Most Frequent Element and Top-k

After counting, we can ask:

- **Mode:** a value with the highest frequency.
- **Top-k frequent:** the k values with the most occurrences.

~~~python
from collections import Counter

labels = ["bug", "feature", "bug", "task", "feature", "bug"]
counts = Counter(labels)

assert counts.most_common(1) == [("bug", 3)]
top_two = counts.most_common(2)
assert top_two[0] == ("bug", 3)
assert len(top_two) == 2
~~~

After building the map in O(N) expected time:

| Need | Solution | Cost over d keys |
| --- | --- | --- |
| A single value with max count | Scan map, track best candidate | O(d) |
| Top-k, small k | Min-heap of size k | O(d log k) typical, O(k) auxiliary space |
| Sort all keys by frequency | Sort d (key,count) pairs | O(d log d) in comparison model |
| Query count of a specific key | Hash map | O(1) expected, no heap needed |

Distinguish **count by key** from **selecting values by priority**. A map optimizes finding count(x); a heap helps pick the highest-count values when there are many keys.

If multiple items tie in frequency, top-k results need a **tie-breaking** rule: by key, first occurrence order, ID, or business rule. Do not assume every map type returns the same order on frequency ties.

## 15. Example: Multigraphs with Parallel Edges

In a **multigraph**, there can be **multiple parallel edges** between the same pair of vertices:

~~~text
A --e1--> B
A --e2--> B
A --e3--> C

Edge count map:
    (A, B) -> 2
    (A, C) -> 1
~~~

If we only need to know **how many edges** connect u to v, we can use a frequency map keyed by **(u,v)**. If each edge has its own weight, label, timestamp, or identifier, storing only a count loses information; in that case, an **edge list/object** or composite structure is needed.

For an **undirected** graph, pairs (u,v) and (v,u) usually need to be normalized into the same key; for a **directed** graph, the two pairs can be two distinct edge types. Rules for **self-loops** and **vertex degree** must also be specified: in an undirected graph, a self-loop typically contributes 2 to vertex degree.

In BFS/DFS, a **visited set** only needs to answer "visited yet?", not a multiset. However, if we need to count **parallel edges, traversals, or event occurrences**, a count map can be suitable supplementary data.

## 16. Key Identity and the Semantics of "Same"

A multiset does not decide on its own whether two values are the same. Counting depends on the **key construction rule**.

### Counting Events by ID

~~~python
from collections import Counter

events = [
    {"user_id": 101, "action": "open"},
    {"user_id": 202, "action": "open"},
    {"user_id": 101, "action": "open"},
]

per_user = Counter(event["user_id"] for event in events)
assert per_user[101] == 2
assert per_user[202] == 1
~~~

Event dicts cannot be used directly as hash keys, whereas **user_id** is a stable key for "how many times did each user open?". If the question changes to "how many times did each (user_id, action) pair occur?", the key must be the tuple **(user_id, action)**. Choosing the wrong key produces **counts that are technically accurate yet business-incorrect**.

### Unicode Strings and Normalization

Two strings looking like "é" can be encoded differently as **U+00E9** or **U+0065 U+0301**. If the task needs to treat them as the same key, choose a normalization form like NFC before adding and looking up. If case differences must be ignored, add appropriate folding rules; however, do not strip accents/casefold arbitrarily if the domain needs to distinguish them.

### Mutable Keys

Hash maps require hash/equality to stay **stable while the key is stored**. Mutating an attribute affecting the hash can prevent looking up the key in its slot. Usually use **IDs, tuples, strings, or immutable key values** rather than references to objects whose identifying attributes can mutate.

### Floating-Point Numbers and Special Rules

For floats, understand **NaN**, negative zero, and language comparison rules. If two "nearly equal" numbers should belong to the same bucket, choose an explicit **quantization** rule (such as bucketing by value intervals) or another clear identifier, instead of expecting float hashing to handle that requirement.

## 17. Negative Counts, Integer Overflow, and Concurrency

### Negative Counts Do Not Belong in a Standard Multiset

A delta map can store:

~~~text
delta[A] = +3  (added three times)
delta[B] = -2  (reduced two times)
~~~

This is a **signed frequency map**, not a mathematical multiset because B's multiplicity is negative. It is useful for tracking net changes, though when applied to physical stock, non-negativity must be enforced per the data contract.

### Integer Overflow

In environments storing counts as 32-bit integers, very large occurrence counts can exceed the type range. Python int supports arbitrary-precision integers up to available memory, whereas in many languages you must choose **64-bit**, check before addition, or use arbitrary-precision integers. If a count overflows to negative, the multiset invariant breaks and financial/statistical results can be severely wrong.

### Race Condition Under Concurrent Updates

Incrementing a count typically involves multiple steps:

~~~text
counts[x] = counts.get(x, 0) + 1

Initially count(A) = 5.
Thread 1 reads 5      Thread 2 reads 5
Thread 1 computes 6   Thread 2 computes 6
Thread 1 writes 6     Thread 2 writes 6

Result 6 instead of 7 -> lost one increment.
~~~

In-memory Dictionary/Counter does not automatically make the **entire read–compute–write sequence** an atomic transaction. Under concurrent updates, you need locks, atomic operations, database transactions, or routing events through a queue to a single state-owning processor.

In distributed systems, you must also handle **duplicate events, late events, idempotency, and partial failures**; a plain frequency map only stores the result and does not solve event processing semantics.

## 18. Large Data: Exact vs. Approximate Counting?

A frequency map requires O(d) entries, where d is the number of distinct keys. With **N = 10 million events but only d = 100 types**, the map is usually small. If most events have unique keys, d approaches N and memory can grow sharply.

Some approaches:

- **Counting array:** use when the key universe maps onto a small, dense integer range.
- **Batch counting then merge:** each thread/partition builds a local map, then corresponding counts are summed. Batch boundaries must be clear to avoid missing or double-counting events.
- **Out-of-core counting:** write key–count pairs to storage supporting aggregation queries when d exceeds RAM capacity.
- **Approximate structures:** Count–Min Sketch and heavy-hitter tracking methods use bounded memory to estimate frequencies or find top keys, trading exactness for algorithmic error bounds.

**Trade-off:** exact multisets/count maps give exact counts if updated properly without overflow. Approximate structures are unsuitable for domains requiring **exact unit-level accuracy** such as billing, auditing, or non-negative inventory constraints.

## 19. Typical Mistakes and How to Avoid Them

| Mistake | Why is it wrong? | How to prevent |
| --- | --- | --- |
| Comparing only **sets** to conclude two sequences are permutations | Sets discard multiplicities | Compare frequency maps/Counters |
| Using **len(map)** as total copies | Map length is the number of keys | Maintain total or sum(counts.values()) |
| Leaving count = 0 keys and treating len(map) as distinct | Depleted entries are still counted | Delete count-0 keys or count only positive keys |
| Removing more than present making count negative | Breaks multiset invariant | Check beforehand, distinguish remove/discard |
| Confusing multiset union and bag sum | Union uses max, sum uses addition | Write out count formulas explicitly |
| Using **Counter.subtract** and assuming all counts are positive | Can produce 0 and negative values | Normalize or assert invariants |
| Using mutable/unhashable keys | Lookup errors or changing key hashes | Extract immutable, consistent keys |
| Counting unnormalized strings when domain wants merging | Two Unicode forms become two keys | Define normalization rules |
| Assuming hash map is always O(1) worst-case | Can encounter collisions | State expected assumptions, consider balanced trees |
| Assuming elements() yielding N copies is O(d) | Output itself has N items | Account for O(N) output work |
| Updating counts from multiple threads without sync | Lost update | Use locks/atomics/transactions |
| Using a multiset for data requiring strict order | Positional information is lost | Pair list/queue with map or choose another structure |

## 20. Design and Testing Process

When a problem includes phrases like **"how many times"**, **"duplicate elements"**, or **"count by kind"**, follow these steps:

1. **Identify requirements:** do you only need existence or occurrence counts; are order and positions required?
2. **Define elements/keys:** ID, normalized string, tuple, or object with a comparator? Which two values count as equal?
3. **Choose representation:** small/dense universe uses counting array; sparse/diverse keys use hash map; need order uses balanced tree or suitable structure.
4. **Lock down invariants:** positive integer counts for stored keys; missing keys mean 0; total equals sum of counts.
5. **Design operations:** add/count/remove/discard; specify handling for removing more than present and removing the last copy.
6. **Write correct combinations:** sum, max, min, or truncated difference as needed.
7. **Analyze costs:** total items N, distinct keys d, universe size U, hash/equality costs, and query count.
8. **Test realistic loads:** frequency skew, hot keys, concurrent updates, large counts, and data lifecycle.

### Reference-Model Testing

For small scales, a list can store each occurrence. Although list deletion is slower, it is easy to use as a test oracle for a multiset implementation:

~~~python
from collections import Counter

bag = MultiSet()
reference = []

for item in ["A", "B", "A", "C", "A"]:
    bag.add(item)
    reference.append(item)
    bag.assert_invariants()
    assert Counter(bag.elements()) == Counter(reference)

bag.remove("A")
reference.remove("A")
bag.assert_invariants()
assert Counter(bag.elements()) == Counter(reference)

bag.remove_all("B")
reference = [item for item in reference if item != "B"]
bag.assert_invariants()
assert Counter(bag.elements()) == Counter(reference)
~~~

For stronger tests, verify **after every operation**: copy count for every key, total count, distinct value count, deletion of keys reaching count = 0, and that **insufficient remove** leaves state unchanged.

### Self-Check Questions

1. For **[A, B, A, C, A, B]**, what are total and distinct respectively?
2. Why is the set **{A, B, C}** insufficient to describe an order of **3 A and 2 B**?
3. Why should a key be removed from a frequency map when its count reaches 0?
4. Given A = {a×2, b×1}, B = {a×1, c×2}. Compute **sum, union, intersection, and difference**.
5. How does **Counter.subtract** differ from **Counter subtraction with -** when results would be negative?
6. When the ID universe consists only of bytes 0..255, why can an array of 256 counters be preferable to a hash map?
7. Why is a count query in a hash map called O(1) **expected**?
8. In a sliding window, not deleting a key when its count hits 0 breaks which condition?
9. Why must outputting one million copies of value A take at least O(1,000,000) time even if the map has only one key?
10. When should a heap be used alongside a frequency map?
11. If two threads concurrently increment a count from 5 without synchronization, what outcome can occur?

**Remember:** a multiset preserves **multiplicity**, not **order**. A frequency map represents it as **key → positive integer**, with invariants **no zero-count keys stored**, **sum of counts equals total elements**, and **key count equals distinct values**. Use a counting array for small universes, a hash map for diverse keys needing expected O(1) operations, or a balanced tree when ordered iteration is needed. Every insertion, deletion, and combination must stay consistent with counts; thus inventory checks, sequence matching, sliding windows, statistics, and graph problems can be solved accurately, analyzed cleanly, and tested thoroughly.
