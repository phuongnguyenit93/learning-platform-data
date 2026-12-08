# Equality Comparison, Total Order, and Key Consistency

## 1. Why Is This Topic Important?

Suppose a warehouse receives two product codes **SP-001** and **sp-001**. Do they refer to the same product? If business rules decide that letter case does not distinguish codes, then the **hash map**, **hash set**, **search tree**, **sorting function**, and **indexer** must all follow the exact same rule. If the tree's comparator treats both keys as identical while the hash table's equality considers them distinct, data can be merged or duplicated unintentionally.

The **COMPUTER_SCIENCE_DATA_STRUCTURES** module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; focusing on invariants, operations, time complexity, and space complexity to select suitable structures. In the **Memory and Representation** chapter, the three concepts **equality**, **total order**, and **key consistency** connect in-memory data models to the correctness of those structures.

After this lesson, you will be able to:

1. Distinguish two references pointing to the same object, two objects equal by value, and two records sharing the same business key.
2. State the properties of an equivalence relation and a total order.
3. Explain the contract linking equality, hash functions, and order comparators.
4. Design immutable keys, perform deliberate canonicalization, and handle edge cases like NaN, Unicode, and null.
5. Build consistency tests and recognize impacts on hash maps, binary search, trees, heaps, and graphs.

## 2. Three Different Meanings of “Equal”

### 2.1. Identity and Value Equality

**Identity** asks whether two references point to the exact same object in memory. **Value equality** asks whether the contents of two objects are equal under the data type's rules.

~~~python
a = ["x", "y"]
b = ["x", "y"]
c = a

assert a == b       # Lists have equal contents
assert a is not b   # Yet they are two distinct objects
assert a is c       # The exact same object
~~~

In Python, the **is** operator checks identity; **==** invokes the data type's equality rule. One should not assume two objects with different identities have different keys, nor that two records sharing a display name represent the same entity.

### 2.2. Equality by Business Key

A product record may contain **tenant_id**, **sku**, **display_name**, and **stock**. The identifying key might simply be the pair **(tenant_id, sku)**. When updating the display name or stock count, the product retains the same identity.

Define a function **K(x)** returning the canonical key form. The “same key” relation is defined as:

\[
x \sim y \iff K(x)=K(y).
\]

To serve as **key equality**, this relation must be an **equivalence relation**:

| Property | Statement | Why Required |
| --- | --- | --- |
| Reflexive | \(x \sim x\) | A key must equal itself |
| Symmetric | \(x \sim y \Rightarrow y \sim x\) | Swapping operands does not change the result |
| Transitive | \(x \sim y\) and \(y \sim z\) imply \(x \sim z\) | Values can be grouped into consistent key equivalence classes |

**Counterexample:** Defining two numbers as equal when their difference is under 0.1 gives 0.00 close to 0.09 and 0.09 close to 0.18, yet 0.00 is not close to 0.18. This “approximately equal” relation is **not transitive**, so it is unsuitable as key equality for a hash map or set.

**Principle:** Define keys according to clear business rules. If rounding or normalization is needed, produce a **canonical key value** first, then apply equality on that value.

### 2.3. Equality Does Not Need to Compare Every Field

Two records sharing `user_id` with different `display_name`s can represent **the same user**. Two records sharing `display_name` with different `user_id`s can represent **two different users**. Good design therefore separates:

- **Key:** identifying fields, kept small and stable.
- **Value/record:** mutable domain fields.
- **Sort key:** fields governing display order, which may differ from the identifying key.

For example, an order's identifier is **(tenant_id, order_id)**; display sort order may use **(created_at, tenant_id, order_id)**. Never accidentally include `created_at` in identifying equality.

## 3. Total Order: When Is a Comparison Considered Valid?

A **less-than-or-equal** relation \(\le\) is a **total order** if it satisfies:

1. **Reflexive:** \(a\le a\).
2. **Antisymmetric:** if \(a\le b\) and \(b\le a\) then \(a=b\), under the equality in use.
3. **Transitive:** if \(a\le b\) and \(b\le c\) then \(a\le c\).
4. **Total (comparable for all pairs):** for all `a, b`, at least one of \(a\le b\) and \(b\le a\) holds.

Using a strict **less-than** relation \(<\), an equivalent formulation is **irreflexive**, **transitive**, and **trichotomous**: for all `a, b`, exactly one of \(a<b\), \(a=b\), or \(b<a\) holds.

Integers have a natural order. Multi-field keys can be compared via **lexicographical order**: compare the first field; if equal, compare the second field, continuing until two keys are distinguished. For instance, on **(tenant_id, sku)** with validly ordered fields, lexicographical order enables consistent searching and sorting.

### 3.1. Three-Way Comparators

Many libraries represent order via a function **compare(a, b)**:

| Return Value | Interpretation |
| --- | --- |
| Negative | `a` comes before `b` |
| 0 | `a` and `b` are equivalent **according to the comparator** |
| Positive | `a` comes after `b` |

Usually only the **sign** of the result matters; returning exact -1 and 1 is unnecessary. A valid comparator must reverse sign cleanly when operands swap, be transitive, and remain consistent on tied values. A comparison relying on randomness or changing over time breaks ordered-structure invariants.

### 3.2. Strict Weak Ordering and Tied Equivalence Groups

Some APIs, such as comparators for ordered containers in C++, require **strict weak ordering**, which may treat two distinct objects as **comparator-equivalent** if neither precedes the other. The comparison still establishes an order over **equivalence classes**, without forcing individual objects to be distinguished.

This suits **sorting a list by price**: two products with the same price can coexist. However, using that price-only comparator inside an **ordered set** that deduplicates keys can treat two equally priced products as the same key and drop one entry. To keep them as distinct keys, add a tie-breaking criterion such as **product_id**.

## 4. Three Contracts: Equality, Hash, and Comparator

### 4.1. Equal Keys Must Have Equal Hashes

The foundational contract of a hash table is:

\[
a=b \Rightarrow \operatorname{hash}(a)=\operatorname{hash}(b).
\]

This is a **one-way** condition. Two distinct keys may share the same hash due to **collisions**. A hash table must perform actual equality comparison after locating candidate storage slots; matching hashes alone never suffice to conclude matching keys.

If equality treats **ABC** and **abc** as equal, yet the hash is computed from the case-sensitive raw string, they can land in different buckets. Lookups, insertions, or deletions can then fail. Both equality and hash must operate on the same **canonical key**.

### 4.2. Relationship Between Comparator and Equality

When **one key type is shared** across a hash map and an ordered map/set with the expectation that both structures agree on identity, a verifiable design rule is:

\[
\operatorname{compare}(a,b)=0 \iff a=b.
\]

- If equality considers `a` and `b` the same key, the comparator must also return 0.
- If the comparator returns 0, the hash map and ordered map must agree it is a single logical key.
- If the comparator distinguishes two keys, they should be able to coexist when the container type permits distinct keys.

This is a **consistency convention to choose when sharing one key type**, not a mandatory rule for every **record sorting** operation. For instance, sorting by price is allowed to tie two products with different IDs. Problems arise when that price-only sort rule becomes the **sole key rule of an ordered set/map**.

### 4.3. Invariance Throughout Structure Lifetime

Keys must keep **stable equality/hash/order values** while stored. If a field participating in hashing changes after insertion into a hash set, the element stays in the old bucket while subsequent lookups probe the new hash. Mutating a BST node's key directly can leave the node in the wrong branch. Mutating a heap priority without re-heapifying can leave the root no longer highest priority.

When a key must change: **remove by old key → create new key → re-insert → update secondary indices**. If only non-key fields change, the value can be updated without altering identity.

~~~mermaid
flowchart TD
    A["Input data: tenant and SKU"] --> B["Validate types and business rules"]
    B --> C["Normalize into immutable key K"]
    C --> D["Equality based on K"]
    C --> E["Hash based on K"]
    C --> F["Order based on K"]
    D --> G["Hash map / hash set"]
    E --> G
    F --> H["BST / ordered map / binary search"]
    C --> I["Store canonical ID and rule version"]
~~~

**Core design:** one single place produces the canonical key; equality, hash, and comparator all derive from its output, preventing three independently written normalizations from silently diverging.

## 5. Python Example: Immutable and Self-Consistent Key Type

Suppose business rules define SKUs as identical if they differ only in **leading/trailing whitespace**, **letter case**, or **equivalent Unicode representations**. This is a specific policy for this example, not a universal rule for all code types.

~~~python
from dataclasses import dataclass
import unicodedata

def canonical_sku(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("SKU must be a string")
    normalized = unicodedata.normalize("NFC", raw.strip())
    return unicodedata.normalize("NFC", normalized.casefold())

@dataclass(frozen=True, order=True)
class ProductKey:
    tenant_id: int
    sku: str

    def __post_init__(self):
        if type(self.tenant_id) is not int:
            raise TypeError("tenant_id must be an integer")
        object.__setattr__(self, "sku", canonical_sku(self.sku))

a = ProductKey(7, "  ÁO-01 ")
b = ProductKey(7, "áo-01")
c = ProductKey(8, "Áo-01")

assert a == b
assert hash(a) == hash(b)
assert a != c
assert sorted([c, a]) == [a, c]

stock = {a: 15}
assert stock[b] == 15
assert len({a, b, c}) == 2
~~~

Design explanation:

- **frozen=True** prevents normal reassignment of key fields.
- **order=True** generates ordering comparisons from declared fields; **equality** and **hash** likewise derive from those fields.
- Because **int** and **str** are immutable types, components of `ProductKey` cannot silently change while used as a key.
- Checking **type(tenant_id) is int** prevents Python from treating boolean `True` as equal to integer `1` in contexts where identity requires distinguishing types.
- SKU is canonicalized upon key creation; in this example, hash, equality, and ordering all see **the exact same canonical value**.

**Limitation:** Freezing the outer class **is insufficient** if an inner field holds a mutable object participating in equality/hash. Additionally, Python hashes for strings and composite values can vary across processes due to hash randomization; never persist runtime hashes as durable identifiers.

## 6. When Keys Are Mutable: Memory and Index Bugs

Suppose an object is hashed by its **sku** field. After inserting into a set with `sku = A`, the application changes `sku` to `B`. The element was placed under the old hash; looking it up with the new hash can fail to find it.

~~~text
Before: sku = "A"  -> hash(A) -> bucket 3
Object stored in bucket 3
After:  sku = "B"  -> hash(B) -> bucket 9
Lookup by B probes bucket 9, while the object sits in bucket 3
~~~

Bucket numbers merely illustrate differing hashes, not actual runtime values. Even if two hashes occasionally collide into the same bucket, mutable keys **violate the contract**.

In a **search tree**, changing a node's key directly can break the rule that left is smaller than root and right is larger than root. In a **heap**, changing priority directly can violate parent–child relationships. Thus APIs typically perform **remove + insert**, **decrease/increase key** with structural restoration, or maintain **secondary indices** to relocate positions properly.

Keep a clear boundary between identity and data values: changing a product's **stock** does not change **ProductKey**; changing **sku** itself changes identity and impacts every relationship referencing that product.

## 7. Special Floating-Point Values: NaN, -0.0, and Precision Error

### 7.1. NaN Lacks Ordinary Numeric Order

Under IEEE 754 floating-point semantics, **NaN (Not a Number)** does not equal itself in standard arithmetic comparisons. Less-than and greater-than comparisons with NaN also both evaluate to false:

~~~python
import math

x = float("nan")
assert x != x
assert not (x < 10.0)
assert not (x > 10.0)
assert math.isnan(x)
~~~

Therefore, default floating-point comparison **does not form a total order** over sets containing NaN. Search trees and heaps cannot safely rely on that ordering if inputs may contain NaN.

Remedies:

1. **Reject NaN** when the domain accepts only valid numeric values.
2. Or **define an explicit NaN policy**: e.g., collapse all NaNs into one equivalence class placed after all ordinary numbers; apply this policy consistently across equality, hash, and comparator.

Do not assume from one library's NaN behavior that every language and data structure behaves identically.

### 7.2. +0.0 and -0.0

In numeric comparison, **+0.0 equals -0.0**, even though their bit representations may differ. If business keys treat them as the same number, the hash function must produce the **same result**. A custom hash function operating on raw bytes without normalization can violate this contract.

### 7.3. Never Use Approximate Comparison as Equality

The relation “absolute difference under epsilon” can be **non-transitive**, making it unfit as hash-key equality. When grouping values at a fixed precision, define a **quantization/rounding rule** and use the quantized result as the key. Document boundary tie-breaking explicitly. For currency, prefer **integer minor units** or decimal types with explicit rounding rules.

## 8. Unicode, Letter Case, and Locale-Sensitive Ordering

### 8.1. Visually Identical Strings Can Differ in Code Point Sequences

An accented Unicode character can use a **precomposed code point** or a **base letter with combining mark**. Both forms look identical yet differ at the byte and string level unless normalized:

~~~python
import unicodedata

composed = "\u00e9"      # é: single code point
decomposed = "e\u0301"   # e plus combining acute accent

assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == \
       unicodedata.normalize("NFC", decomposed)
~~~

**NFC** is commonly used to normalize canonically equivalent Unicode forms. **NFKC** additionally merges compatibility characters and can erase distinctions the business logic wants to preserve. Do not automatically strip accents, remove internal spaces, or replace look-alike characters unless specified.

### 8.2. Case Folding Is a Business Decision

Some SKUs are case-insensitive between **ABC** and **abc**; passwords or technical tokens may need to remain case-sensitive. **casefold** supports broader Unicode case-insensitive comparison than simple **lowercase**, though it may merge strings that a domain needs distinct.

Specifications must answer: is comparison case-sensitive, should outer whitespace be trimmed, are empty strings permitted, is Unicode normalized, and is uniqueness scoped per tenant? If the user's original spelling must be preserved for display, store the **raw string** separately and use the **canonical key** for lookup.

### 8.3. Code Point Order Is Not Linguistic Order

Sorting by Unicode code points can differ from sorting names in Vietnamese or other locales. Linguistic **collation** rules may also rank distinct byte sequences as tied.

Distinguish:

- **Identifier/index order:** deterministic and stable; used to uphold BST or index invariants.
- **Display order:** uses linguistic collation, optionally adding ID as a final tie-breaker for stability.

Changing a comparator or collation version on a populated tree without rebuilding leaves nodes in invalid positions. Ordering rule changes therefore require **index migration or rebuilds**.

## 9. Null, Mixed Types, and Multi-Field Ordering

A total order is only meaningful over a **well-defined data domain**. If a field can be a number, string, or null, comparison rules must handle every permitted case.

| Case | Decision to Record in Spec |
| --- | --- |
| **null/None** | Reject, or order before/after all valid values? |
| **Mixed numbers and strings** | Validate and reject wrong types, or coerce to a common canonical type? |
| **Empty string** | Valid identifier or data error? |
| **Multi-field keys** | Which field compares first, and which acts as tie-breaker? |
| **Duplicate keys** | Update, reject, or retain multiple records per key? |
| **Timestamps** | How are time zones, units, and precision normalized? |

For example, suppose a system sorts orders by **created_at_utc**, then by tenant and ID to stay deterministic when timestamps tie:

~~~python
orders = [
    {"tenant": 2, "id": 9, "created_at_utc": 100},
    {"tenant": 1, "id": 5, "created_at_utc": 100},
    {"tenant": 1, "id": 2, "created_at_utc": 90},
]

by_time = sorted(
    orders,
    key=lambda x: (x["created_at_utc"], x["tenant"], x["id"])
)
assert [x["id"] for x in by_time] == [2, 5, 9]
~~~

The order's **identifying key** can remain **(tenant, id)**. The timestamped triple is the **sort key**, not necessarily equality. When both ID lookup and chronological listing are required, maintain a hash map and a separate sorted index, updating both whenever relevant fields change.

## 10. Impact on Individual Data Structures

| Structure | Contract to Uphold | Consequence if Broken |
| --- | --- | --- |
| **Array** | Accurate equality for search/deduplication; for binary search, same comparator used to sort | Misses elements even when present in data |
| **Linked list** | Accurate equality when locating nodes to inspect/delete | Modifies or deletes the wrong node |
| **Stack/queue** | LIFO/FIFO needs no total order; secondary ID indices still need equality/hash | Index drifts out of sync with elements |
| **Hash map/set** | Equivalence equality; equal keys give equal hashes; stable keys | Failed lookups or duplicate logical keys |
| **BST/ordered map/set** | Transitive, consistent comparator; clear handling of tied keys | Searches wrong branch or merges distinct keys |
| **Heap/priority queue** | Consistent priority rule; heap property restored after updates | Fails to extract the highest-priority element |
| **Graph using map/set for vertices** | Consistent vertex identity across maps and `visited` | Splits one logical vertex into multiple vertices |

### 10.1. Binary Search Must Use the Same Order as Sort

If an array was sorted case-insensitively while binary search compares case-sensitively, the precondition “data is sorted under the search's comparator” no longer holds. The algorithm can discard the half containing the target. Always share the same **key extractor/comparator** between sort and search, and re-sort if rules change.

### 10.2. Ordered Maps and Hash Maps Can Disagree on Keys

If equality uses **user_id** while an ordered map's comparator uses only **display_name**, two people with different IDs and identical names form two keys in a hash map yet may be treated as a single key in the ordered map.

For both containers to hold the same set of identities, include **ID** to distinguish keys. To sort by name, build a separate display index with ID as tie-breaker. If business rules want matching names merged, specify the merge policy explicitly.

### 10.3. Heaps Can Permit Multiple Elements with Equal Priority

A heap does not necessarily need **ID** distinction to compare priorities. To preserve stability on ties, append a **sequence number** to the priority key:

~~~python
import heapq

pending = []
heapq.heappush(pending, (2, 0, "task-A"))
heapq.heappush(pending, (1, 1, "task-B"))
heapq.heappush(pending, (2, 2, "task-C"))

assert heapq.heappop(pending)[2] == "task-B"
assert heapq.heappop(pending)[2] == "task-A"
assert heapq.heappop(pending)[2] == "task-C"
~~~

**(priority, sequence)** is the ordering key, while **task_id** is the identifying key. If an in-heap element's priority changes, relocate it properly or insert a new version and skip the stale entry to preserve the heap property.

### 10.4. Graphs Also Depend on Vertex Identifier Equality

A graph stores adjacency lists in a hash map and BFS/DFS uses a **visited set**. If variants like **Node-A** and **node-a** are treated as the same vertex when adding edges yet distinct during traversal, results break even though complexity remains O(V + E). The exact same canonical key rule must apply when creating vertices, adding edges, and checking `visited`.

## 11. Memory, Representation, and Cross-System Consistency

### 11.1. The Same Logical Value Can Have Different Byte Representations

When sending keys over a network, persisting to a database, or passing across programming languages, specify representation details:

| Component | Rule to Specify | Risk if Omitted |
| --- | --- | --- |
| Integers | Bit width, signed/unsigned, byte order | Overflow or misread values |
| Strings | UTF-8 vs. other encoding, Unicode normalization, casing | Systems treat variants as separate keys |
| Floats | NaN, ±0.0, infinity, rounding mode | Equality, hash, or order mismatch |
| Datetimes | Time zone, precision, format | Equivalent instants compare as distinct |
| Multi-field keys | Field order, types, field boundaries | Distinct field tuples produce identical concatenated bytes |
| Normalization rules | Version and upgrade path | Old and new data disagree on identity |

**Ambiguity example:** Concatenating two strings without lengths or delimiters turns **("ab", "c")** and **("a", "bc")** both into **"abc"**. Use typed tuples, structured fields, or serialization formats explicitly delimiting each field.

When canonicalization rules for stored data must change, plan a **migration**: re-canonicalize keys, detect newly colliding logical keys, and rebuild hash or ordered indices. You cannot merely change the reader's comparator and assume old indices remain valid.

### 11.2. Runtime Hashes Are Not Persistent IDs

Some runtimes randomize hash seeds or alter algorithms across versions. Consequently, **default hash** outputs can vary across processes for identical logical keys.

- For **in-memory lookups**, use library-managed hashes and obey equality/hash contracts.
- For **persistent identifiers**, store the canonical key itself or a durable domain ID.
- For **deterministic cross-machine partitioning**, define explicit serialization, hash algorithms, and versioning. Never use default object hashes as a cross-service protocol.

Hash-table hashes also do not provide authentication or data integrity protection. Security requirements demand proper cryptographic mechanisms, outside the scope of data-structure hashing in this lesson.

### 11.3. Complexity Also Depends on Key Cost

With fixed-size integer keys, hashing and comparison are typically treated as **O(1)**. When keys are strings of length **L**, normalization, hashing, and comparison can cost **O(L)**. Thus, **expected O(1)** hash-map lookup implicitly assumes constant-cost key operations or accounts for `L` separately.

Similarly, in a balanced BST, searches traverse O(log n) levels; if each string comparison costs up to O(L), worst-case total cost in a simple model is **O(L log n)**. When selecting structures, include **key representation and manipulation costs**, especially for large string keys.

## 12. Property Testing for Equality, Hash, and Order

For the **ProductKey** class in Section 5, a sample matrix can verify contracts. Finite test suites only prove selected samples pass; they do not substitute for general proofs or **property-based testing**.

~~~python
from itertools import product

samples = [
    ProductKey(1, " SP-01 "),
    ProductKey(1, "sp-01"),
    ProductKey(1, "SP-02"),
    ProductKey(2, "SP-01"),
]

for a, b in product(samples, repeat=2):
    assert a == a                        # Reflexive
    assert (a == b) == (b == a)           # Symmetric
    if a == b:
        assert hash(a) == hash(b)        # Hash contract
    assert sum((a < b, a == b, a > b)) == 1  # Trichotomy

for a, b, c in product(samples, repeat=3):
    if a == b and b == c:
        assert a == c                    # Equality transitivity
    if a < b and b < c:
        assert a < c                     # Order transitivity

assert len(set(samples)) == 3
assert sorted(set(samples))[0] == ProductKey(1, "sp-01")
~~~

### 12.1. Important Edge Cases

| Case | What to Verify |
| --- | --- |
| Two objects with different identities, same ID | Collapse to one key in map/set |
| Two different IDs, same display name | Do not merge if name is outside identity |
| Precomposed Unicode vs. combining marks | Match/differ per normalization rule |
| Uppercase/lowercase | Consistent across equality, hash, and comparator |
| Null, empty string, wrong type | Rejected or handled per specification |
| NaN, ±0.0, extreme numbers | Never silently corrupt ordering |
| Updating non-key fields | Does not alter key lookup results |
| Actual key change | Performs remove/insert and syncs indices |
| Serialize then deserialize | Canonical form and version preserved |
| Sort then binary search | Shared comparator finds stored keys |

Do not write tests asserting **distinct keys must always have distinct hashes**, since hash collisions are valid. Instead, verify that **equal keys have equal hashes** and that map/set operations remain correct even under collisions.

## 13. Mini Project: Multi-Access Product Index

**Context:** A multi-tenant application searches products by SKU, lists SKUs in ascending order, and updates names or stock counts. The system must retain original display spelling while preventing duplicate SKUs per business rules.

**Phase 1 — Identity Spec.** Choose key **(tenant_id, canonical sku)**; specify tenant type, whitespace, Unicode, casing, and empty-string rules. Store **display_sku** separately if preserving original spelling for display.

**Phase 2 — Hash Map.** Build a map from `ProductKey` to product record. Test adding the same code in two tenants; adding two SKUs differing only by case; verify duplicate-key rejection/update rules. Analyze expected O(1) lookup, noting key string length.

**Phase 3 — Ordered Queries.** Maintain a sorted key list using the comparator on `ProductKey`, or a balanced BST if insertions/deletions and range queries are frequent. Note the O(n log n) cost to build a sorted list vs. O(log n) balanced-tree updates under constant-time key comparison assumptions.

**Phase 4 — Updates.** Changing `display_name` or `stock` leaves keys intact. Changing SKU must delete the old key, create the new key, and synchronize both map and ordered index. If new rules merge two legacy codes into one, establish a business collision-resolution policy.

**Phase 5 — Verification.** Write tests for Unicode, two tenants, key changes, round-trip persistence, and edge-case distinguishing pairs. Confirm stored data and search algorithms share the exact same comparison rule.

**Completion criteria:** Justify the key definition against alternatives, clearly separate equality/hash/order, preserve every index's invariants after updates, and explain accompanying time/memory costs.

## 14. Common Mistakes

- **“Different objects mean different keys.”** Confuses identity with value equality and business identity.
- **“Matching hashes mean matching keys.”** Overlooks hash collisions.
- **“Comparator returning 0 means two records are completely identical.”** A price-only or name-only comparator groups multiple IDs into one equivalence tier.
- **“Epsilon can define floating-point key equality.”** Approximate equality can fail transitivity.
- **“All floats have a default total order.”** NaN breaks ordinary comparison properties.
- **“Mutating a key field inside a map is fine.”** Mutating fields used in hash/order can break lookup reachability.
- **“Visually identical strings are always equal.”** Unicode has multiple representations; normalization policy is needed.
- **“Changing comparison rules needs no index rebuild.”** BSTs or arrays sorted under old rules become invalid.
- **“Language hashes persist across restarts.”** Not a general runtime guarantee.

## 15. Self-Assessment Questions

1. Why can two user records with different object identities yet the same `user_id` still count as the same key?
2. What are the three properties of an equivalence relation? Which property does epsilon proximity violate?
3. What are the four properties of a total order? How can a price-only comparator create tied groups?
4. State the exact relationship between equality and hash. Why does the converse not hold?
5. If a hash map and an ordered map disagree on whether two SKUs collide, which components should be inspected?
6. Why can binary search fail on an array that is already sorted?
7. What distinct problems do NaN and -0.0 create for floating-point keys?
8. When should record identifier, sort key, and display string be separated?
9. Why should Python's default hash not be stored as a long-term ID?
10. In an application maintaining both a hash map and a BST, what must be done when changing a key's value?

## 16. Key-Consistency Design Checklist

1. **Identity:** Is there an explicit definition of when two items share the same key?
2. **Equality:** Is it reflexive, symmetric, transitive, and independent of mutable state?
3. **Hash:** Do all equal keys produce equal hashes; are collisions handled validly?
4. **Comparator:** Is ordering transitive, consistent, with clear tie handling?
5. **Shared containers:** Does `compare == 0` align with equality when the same identity set is expected?
6. **Invariance:** Are keys immutable while stored in hash maps, BSTs, heaps, or secondary indices?
7. **Canonicalization:** Are Unicode, casing, types, null, empty strings, and special numbers handled consistently?
8. **Representation:** Are serialization, encoding, multi-field boundaries, and versioning specified?
9. **Updates:** Do key edits remove/re-insert and update all related indices?
10. **Testing:** Are edge cases, algebraic properties, and real container operations covered?

**Conclusion:** Deciding **when two keys are equal** is part of data specification. Equivalence relations define identity; hashing must respect that relation; comparators must provide consistent ordering for trees and sorting algorithms. Canonicalized, immutable, contract-tested keys uphold data structure invariants, prevent lookup mismatches, and keep cost analyses meaningful.
