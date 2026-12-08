# Impact of Equality Rules and Comparators on Duplicate Keys

A system has two codes `"ABC"` and `"abc"`. Are they **two distinct keys** or **the same key**? The answer lies not just in how the two strings are written, but also in the **equality rule** of the structure storing them. A case-sensitive hash map may retain two entries; a tree map with a case-insensitive comparator may treat them as **one key**, causing the second insertion not to create a new entry.

Similarly, if a key consists of `(department code, employee ID)` yet the comparator checks only **department**, two different employees in the same department may be treated by the structure as **duplicate keys**. This is a matter of **data model correctness**, not merely key display order.

This lesson belongs to the **Sets and Maps** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. The course builds a data structures foundation through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs; emphasizing invariants, operations, and time/space complexity to select suitable structures. This lesson explains in depth how **equality, hashing, and comparators** define the boundary between a **new key** and an **existing key**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **object identity**, **value equality**, and **comparator equivalence**.
2. State the unique-key invariant of sets/maps based on a **specific equivalence relation**, not merely key surface form.
3. Explain the contract **`a == b ⇒ hash(a) == hash(b)`** and why two keys with the same hash can still differ.
4. Understand why tree maps typically treat two keys as equivalent when `!less(a,b) && !less(b,a)`.
5. Spot broken comparators that inspect only one field, violate transitivity, or depend on mutable state.
6. Identify risks around case folding, Unicode normalization, numeric types, composite keys, and mutable keys.
7. Choose appropriate key rules, handle duplicate records, and test required properties of equality/hash/comparators.

## 2. Uniqueness Must Be Understood Under a Rule

A **Map** maps a **logical key** to at most one **value** at a time. A **Set** stores at most one representative per logical element. The word "logical" is crucial: the structure must know **which two key expressions are regarded as the same key**.

Consider the data:

```text
("ABC", 100)
("abc", 200)
("Abc", 300)
```

If string comparison is case-sensitive, these are **three distinct keys**. If a case-insensitive rule applies, all three may belong to the **same equivalence class**, and a standard map will store only one entry for that group.

### Equivalence Relation

We write `a \sim b` when two keys are treated as the same key. A proper **equivalence relation** must satisfy three properties:

1. **Reflexive:** `a \sim a`.
2. **Symmetric:** if `a \sim b` then `b \sim a`.
3. **Transitive:** if `a \sim b` and `b \sim c` then `a \sim c`.

This relation partitions the key domain into **equivalence classes**. In a map forbidding duplicate keys, each equivalence class has **at most one entry**. For example, under a case-ignoring rule, `{"ABC", "abc", "Abc"}` can form one class.

Choosing the equivalence relation **is not a library minor detail**. It determines which records can coexist, which records can overwrite others, and the outcome of `get(key)` lookups.

> Note: there exist special values or comparison rules, such as floating-point `NaN` or invalid comparators, that violate ordinary mathematical assumptions. In those cases, do not apply the equivalence-class model without checking the contract of the specific language and structure.

## 3. Three Easily Confused Concepts

| Concept | Question answered | Example |
|---|---|---|
| **Identity** | Do two references point to the exact same object? | `a is b` in Python |
| **Equality** | Are two objects permitted to count as the same value/key? | `a == b` or `equals` |
| **Ordering** | Which key comes before which; or are two keys comparator-equivalent? | `less(a,b)` or `compare(a,b)` |

Two distinct objects in memory may be value-equal. Two values differing in some fields may still be **comparator-equivalent** if the comparator intentionally ignores those fields.

In Python:

```python
a = "".join(["id", "-007"])
b = "id-007"

print(a == b)       # True: equal content.
# Do not rely on (a is b) to check duplicate keys:
# 'is' is object identity, not content comparison.

mapping = {a: "first value"}
mapping[b] = "second value"
print(len(mapping))   # 1
print(mapping[a])     # second value
```

Keys are identified through the **comparison semantics** defined by the type and map. Do not use memory addresses of two strings to infer whether they are two distinct keys.

## 4. Hash Maps: Equality Decides Duplicate Keys, Hash Chooses Where to Look

In a hash table, insertion/lookup generally proceeds as follows:

1. Compute the hash code `h(k)` of key `k`.
2. Select a region to inspect in the table based on hash code and collision policy.
3. Compare `k` against candidate keys using the **equality rule**.
4. If an equivalent key is found, handle as an existing key.
5. If no equivalent key exists, add a new entry.

```mermaid
flowchart TD
    A["Insert (key, value) pair"] --> B["Compute hash(key)"]
    B --> C["Locate candidate region"]
    C --> D{"Key equal to target?"}
    D -->|"Yes"| E["Apply existing-key policy: update/reject"]
    D -->|"No"| F["Create new entry"]
    E --> G["Preserve uniqueness"]
    F --> G
```

Contract to maintain:

\[
\boxed{a \equiv b\ \Longrightarrow\ h(a)=h(b).}
\]

That means **two keys deemed equal by equality must have compatible hashes**. However, the converse is **false**:

\[
h(a)=h(b)\ \not\Longrightarrow\ a \equiv b.
\]

Two different keys can collide on hash code or land in the same bucket. **A hash collision is not a duplicate key.** A hash table must apply equivalence comparison to decide whether two entries may coexist.

### Example: Custom Hash That Collides Heavily Yet Equality Still Distinguishes

```python
class ConstantHashKey:
    def __init__(self, code):
        self.code = code

    def __hash__(self):
        return 1  # Every key shares the same hash: intentional collision demo.

    def __eq__(self, other):
        return (
            isinstance(other, ConstantHashKey)
            and self.code == other.code
        )


first = ConstantHashKey("A")
second = ConstantHashKey("B")
same_as_first = ConstantHashKey("A")

index = {first: 10, second: 20}
index[same_as_first] = 99

print(len(index))      # 2: "A" and "B" are two distinct keys.
print(index[first])   # 99: key "A" was updated.
```

Intentionally returning the same hash increases collisions and can ruin performance; it **does not** turn `"A"` and `"B"` into the same key. This is a pedagogical example, not a hash implementation to use in production.

## 5. Python: Contract Between `__eq__` and `__hash__`

In Python, a custom key class can define `__eq__` to express its equality rule and `__hash__` to support using instances as `dict` keys or `set` elements.

An example treating codes case-insensitively:

```python
from dataclasses import dataclass


@dataclass(frozen=True, eq=False)
class CaseInsensitiveCode:
    raw: str

    def canonical(self):
        return self.raw.casefold()

    def __eq__(self, other):
        return (
            isinstance(other, CaseInsensitiveCode)
            and self.canonical() == other.canonical()
        )

    def __hash__(self):
        # Same normalization rule as __eq__.
        return hash(self.canonical())


first = CaseInsensitiveCode("AbC")
second = CaseInsensitiveCode("abc")
third = CaseInsensitiveCode("XYZ")

print(first == second)      # True
print(hash(first) == hash(second))  # True

prices = {first: 100, third: 300}
prices[second] = 200

print(len(prices))          # 2
print(prices[first])       # 200
```

Here, `raw` cannot be mutated via ordinary assignment because of `dataclass(frozen=True)`, preventing modification of comparison fields after the key is inserted. Both `__eq__` and `__hash__` use the exact same canonical form `casefold()`.

**Warning:** writing only `__eq__` without implementing a matching hash contract does not make a type automatically a valid key. In many cases Python sets `__hash__ = None` for classes defining custom equality, making instances unhashable. Do not restore identity-based hashing when equality is content-based.

### Mistake: Content-Based Equality, Different-Attribute Hash

```python
class BrokenKey:
    def __init__(self, text):
        self.text = text

    def __eq__(self, other):
        return (
            isinstance(other, BrokenKey)
            and self.text.casefold() == other.text.casefold()
        )

    def __hash__(self):
        return hash(self.text)  # WRONG: missing casefold.


a = BrokenKey("ABC")
b = BrokenKey("abc")
print(a == b)  # True, yet hash(a) and hash(b) are not guaranteed equal.
```

The bug is **violating the contract**, regardless of whether in a specific run two hashes happen to match. When using this class as a key, hash table lookups can behave inconsistently and store entries that ought to collide as duplicates. Fix `__hash__` to compute from the same canonical form used in `__eq__`.

## 6. Tree Maps: The Comparator Creates Key Equivalence

An **ordered map** is typically implemented using a balanced search tree. It must know **which key precedes which**, so it uses a **comparator**.

In C++ `std::map` semantics, comparator `comp(a,b)` returns `true` when `a` is considered strictly before `b`. Two keys are **comparator-equivalent** when:

\[
\boxed{a \sim_{\text{comp}} b
\iff
\neg comp(a,b)\ \land\ \neg comp(b,a).}
\]

This **need not match `a == b`** of the key type.

Example comparator considering only string length:

```text
key A = "cat"   (length 3)
key B = "dog"   (length 3)

comp(A, B) = (3 < 3) = false
comp(B, A) = (3 < 3) = false

⇒ A and B are equivalent under the length comparator.
```

If this comparator serves as the key-identity rule of a standard map, `"cat"` and `"dog"` can be treated as **duplicate keys**, even though the two strings clearly differ in content.

**A map's comparator does more than dictate key print order.** It also affects **whether a new key can be inserted**. To sort by one field while still distinguishing full records, add secondary tie-breaking criteria to distinguish keys per domain rules.

## 7. C++: A Comparator Omitting ID Accidentally Merges Keys

Suppose keys consist of `(department, employee ID)`. If the comparator checks only department, all employees in the same department are equivalent.

```cpp
#include <iostream>
#include <map>
#include <string>

struct EmployeeKey {
    std::string department;
    int employee_id;
};

struct CompareDepartmentOnly {
    bool operator()(const EmployeeKey& a,
                    const EmployeeKey& b) const {
        return a.department < b.department;
    }
};

int main() {
    std::map<EmployeeKey, std::string, CompareDepartmentOnly> names;
    names[{"ENG", 101}] = "An";
    names[{"ENG", 102}] = "Binh";

    std::cout << names.size() << '\n';           // 1, not 2.
    std::cout << names.begin()->second << '\n'; // Binh.
}
```

**Exact interpretation:** the second assignment finds an **existing comparator-equivalent key** and therefore updates the **value** of that existing entry. It does not necessarily replace the stored key object with `{"ENG", 102}`; to know which exact key object is retained, check the API contract for insert/assignment. `std::map::operator[]` keeps the existing key object when an equivalent entry is found.

To distinguish two employees, the comparator must also check `employee_id` when `department` is equal:

```cpp
struct CompareDepartmentAndId {
    bool operator()(const EmployeeKey& a,
                    const EmployeeKey& b) const {
        if (a.department != b.department) {
            return a.department < b.department;
        }
        return a.employee_id < b.employee_id;
    }
};

// With this comparator, {"ENG",101} and {"ENG",102} are not
// equivalent, so both can coexist in std::map.
```

The final criterion depends on **true domain identity**. If each `employee_id` is already globally unique, using ID alone as the key can be simpler. If IDs are unique only within a department, a composite key is appropriate.

## 8. A Comparator Must Be a Valid Strict Weak Ordering

Not every function returning `true/false` is a valid comparator for an ordered search structure. A comparator of the form `less(a,b)` must typically satisfy **strict weak ordering**.

Key properties:

1. **Irreflexive:** `less(a,a) = false`.
2. **Transitivity of less-than:** if `less(a,b)` and `less(b,c)` then `less(a,c)`.
3. **Transitivity of equivalence** induced by `!less(a,b) && !less(b,a)`.

These properties let a tree structure organize keys consistently into ordered equivalence classes.

### Wrong Example: Using <= Instead of <

```cpp
struct BadCompare {
    bool operator()(int a, int b) const {
        return a <= b;  // INVALID for strict weak ordering comparator.
    }
};
```

Because `a <= a` is `true`, **irreflexivity** is broken. Using a comparator violating the contract of `std::map`/`std::set` is invalid; insertion, search, and tree invariants are no longer guaranteed by the specification.

### Wrong Example: Non-Transitive Cycle

Suppose a comparator says `A < B`, `B < C`, yet `C < A`. This relation cannot arrange all elements on a consistent ordered line. A search tree relying on comparison results will have no reliable left/right navigation rule.

### Other Comparison Bugs

- **Comparing by integer subtraction:** `return a.id - b.id` in fixed-width integer arithmetic can **overflow** or misbehave for value ranges; use relational comparisons or dedicated comparison helpers.
- **Depending on changing time/context:** the same two keys returning different comparison outcomes over time can corrupt structural invariants.
- **Comparator inspecting only display fields:** accidentally treats distinct IDs as the same key when display names/groups match.
- **Comparing partially ordered values directly with `<`** (e.g., floats containing `NaN`) without a clear policy for incomparable cases.

## 9. Java: HashMap and TreeMap Can Yield Different Key Counts

In Java, `HashMap` identifies keys via the `equals`/`hashCode` contract; `TreeMap` uses **natural ordering** or a supplied `Comparator`.

Example:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.TreeMap;

public class Demo {
    public static void main(String[] args) {
        Map<String, Integer> hashMap = new HashMap<>();
        hashMap.put("ABC", 10);
        hashMap.put("abc", 20);

        Map<String, Integer> treeMap =
            new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        treeMap.put("ABC", 10);
        treeMap.put("abc", 20);

        System.out.println(hashMap.size()); // 2
        System.out.println(treeMap.size()); // 1
        System.out.println(treeMap.get("AbC")); // 20
    }
}
```

There is no contradiction: **the two maps use two different key-identity relations**. A string hash map compares using case-sensitive `String.equals`; the tree map in the example is configured for case-insensitive comparison.

If a `TreeMap`'s `Comparator` is **inconsistent with `equals`**, the map can still execute operations according to its comparator, yet properties tied to the **general `Map` contract** compared to equality-based structures require careful attention. In public APIs, explicitly document the equivalence relation used to identify keys.

## 10. Comparing for Key Identity vs. Comparing for Display?

A very common mistake is using the same criterion for **display order** and **key identity**.

For instance, we want to **display products by ascending price** yet **identify products by `product_id`**. If **price** is used as the sole comparator of an ordered map, two products with the same price will be treated as the same key. That is a broken design when product ID is the true identifier.

Two clean solutions:

1. **Map by ID:** store `product_id → Product`, and at display time take the values and **sort** by `(price, product_id)`. Display order is independent of key equality.
2. **Ordered index by pair:** if frequent queries by price are needed, build an index keyed by `(price, product_id)` so multiple products at the same price can coexist.

```python
products_by_id = {
    "P01": {"price": 100, "name": "Pen"},
    "P02": {"price": 100, "name": "Ruler"},
    "P03": {"price": 80, "name": "Eraser"},
}

# Source data remains identified by ID.
ordered = sorted(
    products_by_id.items(),
    key=lambda pair: (pair[1]["price"], pair[0]),
)

print([product_id for product_id, _ in ordered])
# ['P03', 'P01', 'P02']
```

A **sort key** can intentionally omit the ID field when simply sorting a sequence: two equal-price elements can still coexist in the sorted list. By contrast, an **ordered map/set comparator** participates in duplicate-key detection, so omitting the ID can prevent new elements from being added.

## 11. String Normalization: Each Choice Produces a Different Key Set

User-supplied strings can differ in:

- Letter casing: `"AbC"` and `"abc"`.
- Leading/trailing whitespace: `"  ABC  "` and `"ABC"`.
- Unicode representation: precomposed `"é"` code point vs. `"e"` + combining acute accent.
- Characters that **look identical** yet are different Unicode characters.

To treat two strings as one key, define a **key normalization function** `c(k)` and compare canonical forms:

\[
\boxed{a \sim b \iff c(a)=c(b).}
\]

Python example with Unicode:

```python
import unicodedata


def canonical_key(text: str) -> str:
    # Illustrative rule: NFC Unicode normalization and case-insensitivity.
    normalized = unicodedata.normalize("NFC", text)
    folded = normalized.casefold()
    return unicodedata.normalize("NFC", folded)


print(canonical_key("Straße"))     # strasse
print(canonical_key("STRASSE"))    # strasse

composed = "\u00e9"       # é, single code point.
decomposed = "e\u0301"    # e + combining acute accent.
print(composed == decomposed)  # False
print(canonical_key(composed) == canonical_key(decomposed))  # True

index = {}
index[canonical_key("Straße")] = "data A"
index[canonical_key("STRASSE")] = "data B"
print(len(index))   # 1
```

**This is only an illustrative policy**, not a universal formula for all identifiers. `casefold` may merge strings the application needs to keep separate. `NFC` does not automatically resolve every visually confusable character, and locale-specific or legal/business rules may differ. When handling accounts, transaction IDs, or sensitive data, agree on an **identity policy** beforehand to prevent wrongly merging or failing to merge keys.

### A Useful Invariant for Normalization Functions

A normalization function should be **stable and deterministic**: the same input under the same rule version must yield the same output. Ideally it is **idempotent**:

\[
c(c(k))=c(k).
\]

Thus, normalizing multiple times does not keep changing the key. Verify this when designing multi-step normalization pipelines, especially with Unicode transforms or complex domain rules.

## 12. Numeric Keys and Surprising Edge Cases

### Python: True and 1 Are Equivalent Keys

```python
data = {True: "boolean"}
data[1] = "integer"

print(True == 1)       # True
print(hash(True) == hash(1))  # True
print(len(data))       # 1
print(data[True])      # integer
```

If an application treats booleans and integer IDs as two separate key domains, encode the **key type** as part of a composite key:

```python
typed = {("bool", True): "boolean", ("int", 1): "integer"}
print(len(typed))  # 2
```

### Floating-Point Numbers: NaN and -0.0

Operations with floating-point numbers have special values:

- In many languages, `NaN == NaN` is **false**, violating the intuition `a == a`.
- `0.0 == -0.0` is usually **true** numerically, even though bit patterns differ.
- Behavior when using `NaN` as a key varies across **languages and structures**; do not extrapolate from `==` directly to all key-identity mechanisms.

For example, JavaScript `Map` uses **SameValueZero**, where `NaN` values are treated as the same key and `+0`/`-0` are also the same key; two separately created `{}` objects remain two distinct keys because they are compared by identity:

```javascript
const m = new Map();
m.set(NaN, "first");
m.set(NaN, "second");
m.set(+0, "plus");
m.set(-0, "minus");
m.set({}, "object A");
m.set({}, "object B");

console.log(m.size); // 4
console.log(m.get(NaN)); // "second"
console.log(m.get(0));   // "minus"
```

Therefore, when data includes `NaN`, special floats, or mixed numeric types, **verify specific rules and APIs** before designing keys. With an ordered map requiring strict weak ordering, never casually use `<` across the whole float domain containing `NaN` without an explicit handling policy.

## 13. Composite Keys: Compare All Identity-Defining Components

Suppose employee ID `"007"` is unique only **within each branch**. Two records:

```text
("HN", "007")  → Employee A
("HCM", "007") → Employee B
```

If a map uses only `employee_id` as key, they merge. If an ordered map uses a comparator comparing only `employee_id` and ignoring branch, they are also treated as equivalent. A proper key can be the tuple `(branch, employee_id)`.

```python
employees = {
    ("HN", "007"): "Employee A",
    ("HCM", "007"): "Employee B",
}
print(len(employees))  # 2
```

**Notes on key components:**

1. If codes `"007"` and `"7"` are distinct, do not coerce both to integers.
2. If branches are case-insensitive, normalize **only the branch component** per the chosen rule.
3. If using a comparator, compare every component determining uniqueness, e.g., `branch` first, then `employee_id`.
4. If a key component must change, the safe operation is usually **delete old key and insert new key**, after verifying the new key causes no conflict.

In particular, **a key used for sorting** can differ from **a record-identifying key**. You can maintain a primary map keyed by `(branch,id)` and build secondary indexes by name/score/priority to serve different queries.

## 14. Mutating a Key After Insertion Can Corrupt the Structure

A hash map locates candidate slots using the key's hash; a tree map locates positions in the tree using the comparator. If **attributes participating in equality/hashing or ordering of a key change after insertion**, the structure may no longer find the entry as expected.

Anti-pattern example:

```python
class MutableEmployee:
    def __init__(self, employee_id):
        self.employee_id = employee_id

    def __hash__(self):
        return hash(self.employee_id)

    def __eq__(self, other):
        return (
            isinstance(other, MutableEmployee)
            and self.employee_id == other.employee_id
        )


employee = MutableEmployee("E001")
records = {employee: "An"}

employee.employee_id = "E002"  # Key's hash/equality was mutated.
# Do not rely on lookup results after this mutation.
```

Similarly, with an ordered map, if a key object is mutated in a way that alters its ordering without going through structure update operations, the search invariant can break.

**Safe practice:** use immutable keys such as `str`, `int`, tuples of immutable parts, or an immutable key value type. Mutable business data belongs in the **value**. When key identity truly changes, perform delete/reinsert via valid APIs.

### Fields Not Participating in Identity Can Change

Not every attribute mutation is forbidden. For example, an employee object may have immutable key `employee_id` and updatable `display_name`: changing `display_name` does not alter `hash/equality` of `employee_id`. Clearly separate **identity** from **state**.

## 15. Original Key Value After Inserting an Equivalent Key

Not all APIs replace both the **key object** and the **value** when encountering an equivalent key.

Example in Python:

```python
d = {"ABC": 1}
d["ABC"] = 2
print(d)  # {'ABC': 2}
```

This case is obvious because both key literals look identical. Yet with a case-insensitive comparator, two objects `"ABC"` and `"abc"` may be recognized as the same key; assignment usually only **updates the value** on the existing entry and does not guarantee changing the stored key's display casing.

This matters greatly when an application stores:

- **Canonical lookup key:** e.g., `"abc"`.
- **Original user-entered string:** e.g., `"AbC"`.

A clean design is to **normalize keys at the API boundary**, while storing the original string as a field in **value** if needed for display or auditing. Do not rely on "which insertion retains which key representative" if the library contract does not promise it.

## 16. Policies When Equivalent Keys Are Detected

Even after choosing the right equivalence relation, the system must decide **what to do when an existing key is encountered**:

| Policy | Behavior | When appropriate |
|---|---|---|
| **Overwrite / upsert** | Update value of existing entry | Config updates, caches, latest value |
| **Insert only / reject** | Reject new record when equivalent key exists | Identifiers must be unique, prevent data loss |
| **Keep first** | Keep first record and discard later ones | Data with clear precedence rules |
| **Aggregate** | Combine records into a set/count value | Grouping by code, frequency counting |
| **Multimap** | Allow multiple pairs under the same key group | One key with multiple independent values |

When applying **canonicalization**, check duplicates **after normalization**:

```python
def build_unique_index(records, normalize):
    result = {}

    for row_no, record in enumerate(records, start=1):
        raw_key = record["id"]
        key = normalize(raw_key)
        if key in result:
            raise ValueError(
                f"Duplicate key after normalization at row {row_no}: {raw_key!r}"
            )
        result[key] = record

    return result


records = [
    {"id": "AbC", "value": 10},
    {"id": "abc", "value": 20},
]

# build_unique_index(records, str.casefold)
# ValueError: Duplicate key after normalization at row 2: 'abc'
```

In multi-threaded systems or databases, a two-step **check-then-insert** can suffer a **race condition**. If uniqueness is a hard constraint, use **atomic insertion** or **storage-level unique constraints** with the same comparison/normalization rule. An application-level check cannot replace storage-layer concurrency guarantees.

## 17. How Do Equality and Comparators Affect Complexity?

Uniqueness affects not just correctness: **comparison cost** also impacts operation time.

Suppose a map contains `n` keys, each a string of length up to `L` characters:

| Representation | Typical hash/comparison counts | Cost when processing long keys |
|---|---|---|
| Hash map | Expected finite number of hashes and candidate checks under good load/hashing | String hashing is typically `O(L)`; comparison when needed can be `O(L)` |
| Balanced search tree | `O(\log n)` comparator calls | If each comparator reads `O(L)` chars, total can be `O(L\log n)` |
| Unsorted key array | Up to `n` equality checks | Can be `O(nL)` for long keys |

These bounds assume string processing without special caching where each comparison may read nearly the entire key. For fixed-size integers or bounded-length normalized IDs, each comparison is usually counted as `O(1)`.

**Key normalization also has a cost.** If every `get` must `casefold`/normalize the whole string, that can add `O(L)` prior to lookup. You can normalize at the ingestion boundary, store the immutable canonical form, and reuse it, balancing memory, rule versioning, and consistency.

**Hash collision vs. comparator equivalence:** hash collisions can increase candidate checks, yet must never drop distinct keys. A comparator intentionally treating two keys as equivalent **directly affects how many entries may coexist**.

## 18. Special Cases Requiring Explicit Specification

### Usernames and Case-Insensitive Rules

A system may require usernames to be case-insensitive. Then `"Alice"` and `"alice"` must be recognized as the same identifier, while the display name may preserve original capitalization. Store the **canonical key** separately from the **display name**.

### Emails and Network Addresses

Do not assume **all parts of an email** or all network identifiers share identical case-insensitivity rules. Address components can have specific standards; applications must pick an accepted policy consistent with service providers. Over-normalization can wrongly merge two identities.

### Databases and Collation

In relational databases, uniqueness of string indexes/constraints can be affected by **collation**, case sensitivity, accents, and normalization. If the application uses one rule while the database uses another, data may:

- Be seen as distinct by the application yet rejected by the database as a unique-constraint violation.
- Be seen as identical by the application yet stored as two rows by the database.

Check the **exact definition of the collation and unique index**, rather than guessing from column type `VARCHAR` or a programming language's behavior.

### Keeping Multiple Indexes Synchronized

A system may have a primary map by ID and a secondary index by normalized name. When a name changes, update the secondary index without corrupting primary identity. If the secondary index is **one-to-many**, a map from normalized name to `set[ID]` is usually more suitable than keeping a single ID.

## 19. How to Test Key Rules

On a representative set of key values, test the following properties.

### For Equality and Hashing

1. For every ordinary valid key `a`, verify `a == a` under the chosen semantics.
2. If `a == b`, verify `b == a`.
3. If `a == b` and `b == c`, verify `a == c`.
4. If `a == b`, verify `hash(a) == hash(b)`.
5. Verify keys do not change hash/equality while inside a map.

Python test pattern:

```python
def check_hash_contract(keys):
    for a in keys:
        assert a == a
        for b in keys:
            assert (a == b) == (b == a)
            if a == b:
                assert hash(a) == hash(b)
            for c in keys:
                if a == b and b == c:
                    assert a == c


keys = [
    CaseInsensitiveCode("ABC"),
    CaseInsensitiveCode("abc"),
    CaseInsensitiveCode("XYZ"),
]
check_hash_contract(keys)
```

This snippet assumes `CaseInsensitiveCode` from Section 5 and that **keys belong to a domain where equality is expected to be an equivalence relation**. A finite sample does not prove validity across all inputs; in production, combine with property-based testing.

### For Strict Weak Ordering Comparators

For comparator `less`, verify:

- `less(a,a)` is `false`.
- `less(a,b)` and `less(b,a)` cannot both be true.
- If `less(a,b)` and `less(b,c)` then `less(a,c)`.
- Equivalence `equiv(a,b) = !less(a,b) && !less(b,a)` must be transitive.

```python
def check_ordering(keys, less):
    def equivalent(a, b):
        return not less(a, b) and not less(b, a)

    for a in keys:
        assert not less(a, a)
        for b in keys:
            assert not (less(a, b) and less(b, a))
            for c in keys:
                if less(a, b) and less(b, c):
                    assert less(a, c)
                if equivalent(a, b) and equivalent(b, c):
                    assert equivalent(a, c)


check_ordering(
    [("ENG", 1), ("ENG", 2), ("HR", 1)],
    lambda a, b: a < b,  # Lexicographical tuple order.
)
```

Test functions do not prove correctness over the entire domain, yet help catch common bugs with domain-realistic keys, especially ties, composite keys, and edge values.

## 20. Common Misconceptions and Mistakes

| Misconception/mistake | Why is it wrong? | How to handle |
|---|---|---|
| "Different objects are definitely different keys" | Equality can hold despite distinct object identity | Rely on the container's key-identity relation |
| "Equal hash means duplicate key" | Hash collisions are normal | Apply equality after hashing |
| "As long as `__eq__` is right, `__hash__` does not matter" | Equal keys must have compatible hashes | Define hash from the same canonical information |
| "Comparator only affects print order" | In ordered maps, comparator also determines equivalence | Compare all identity-defining fields |
| "`a <= b` is a valid comparator for `std::map`" | `less(a,a)` becomes true, violating strict weak ordering | Use strict less-than relation |
| "If two products differ in price, price can be the unique key" | Multiple products can share a price | Use ID, or composite `(price,id)` for an index |
| "Lower/casefold is always safe for all IDs" | Some domains are case-sensitive | Specify policy per domain |
| "Two identical-looking strings always compare equal" | Unicode forms and confusable chars may differ | Choose normalization and test explicitly |
| "Fields used for hashing can be edited after insertion" | Breaks lookup consistency | Immutable keys; update via delete/insert |
| "Always overwrite on duplicate key" | May lose records that must be preserved | Specify upsert/insert-only/aggregate explicitly |
| "Map and database always identify keys by the same rule" | Collation/comparator may differ | Align contracts across layers |
| "A comparator passing three examples is enough" | Transitivity bugs may surface on other key sets | Test properties across diverse inputs and edge cases |

## 21. Practice Exercises

**Exercise 1 — Case-sensitive vs. case-insensitive.** Insert `("ABC",1)`, `("abc",2)`, `("AbC",3)` into two maps: map A is case-sensitive, map B treats all casing as equivalent. How many keys does each map have?

**Hint:** A has **3 keys**; B has **1 key**. Under an upsert policy, the final value of the key group in B is `3`.

**Exercise 2 — Hash collision.** Two keys `k1` and `k2` have `hash(k1) == hash(k2)` yet `k1 != k2`. Can both be stored in a hash map?

**Hint:** Yes, provided the structure handles collisions properly and equality distinguishes them. Hash collision is not a duplicate key.

**Exercise 3 — Single-field comparator.** Keys `("ENG",101)` and `("ENG",102)` are inserted into a tree map whose comparator compares only `department`. How many entries result? How should the comparator be fixed?

**Hint:** The two keys are equivalent, so the map has only **1 entry**. Compare `employee_id` next when departments match to distinguish them properly.

**Exercise 4 — Invalid comparator.** Why does `less(a,b) = (a <= b)` violate the contract of an ordered map requiring strict weak ordering?

**Hint:** `less(a,a)` evaluates to `true`, violating irreflexivity.

**Exercise 5 — Hash/equality contract.** A class compares strings using `casefold()` yet computes hash from the raw string. What is the problem?

**Hint:** Two equality-matching strings can produce different hashes, violating the contract. Hash must likewise be computed from the canonical form.

**Exercise 6 — Unicode.** Two strings `"\u00e9"` and `"e\u0301"` can render identically. Why might a map comparing strings directly retain two keys? What rule can merge them?

**Hint:** They have different code-point sequences. Apply Unicode NFC normalization before comparison if appropriate for the application policy.

**Exercise 7 — Numeric keys.** Why does `{True: "a", 1: "b"}` in Python have one key? What design change is needed to distinguish booleans from integers?

**Hint:** `True == 1` and compatible hashes. Use type-tagged keys such as `("bool",True)` and `("int",1)`.

**Exercise 8 — Sorting vs. key identity.** An application stores products by ID yet displays them by price. Why should you not use a price-only comparator as the key-identity rule of the map?

**Hint:** Two products with different IDs can have the same price and be conflated as duplicate keys. Keep the primary map by ID; when needed, sort the result list by price or build a composite `(price,id)` index.

**Exercise 9 — Duplicate input after normalization.** A source has two codes `" Alice "` and `"alice"`. The system trims surrounding whitespace and ignores case. On import, should two records be inserted?

**Hint:** No, because they are the same key under the normalization policy. Handle explicitly: report duplicate, merge, or keep one record per approved policy.

**Exercise 10 — Checking transitivity.** If a comparator yields `A < B`, `B < C`, yet `C < A`, why is it unsuitable for building a search tree?

**Hint:** The less-than relation is non-transitive and forms an ordering cycle, so a tree cannot maintain a consistent search rule.

## 22. Key Rule Design Checklist

Before putting a key type or comparator into a set/map, ask:

1. **What is the true identity?** A single code, a composite key, or a group of fields?
2. **Under what equality rule?** How are casing, accents, numeric types, and Unicode handled?
3. **Is hashing compatible?** If equality deems two keys equal, do they always have equal hashes?
4. **Is the comparator valid?** Is it irreflexive, transitive, and does it induce transitive equivalence?
5. **Does the comparator compare all ID fields?** Does it accidentally merge two records merely for sharing a name, price, or group?
6. **Is the key immutable?** Can fields participating in equality/hashing/ordering change while inside the container?
7. **What happens on duplicate-key insertion?** Overwrite, keep old, error, or aggregate multiple values?
8. **Is the original form stored for display?** When normalizing, must the raw input be retained?

## 23. Summary

**Key uniqueness in sets and maps depends directly on the chosen equality rule, hashing contract, or comparator.** Hash collisions do not create duplicate keys, whereas an overly coarse comparator or aggressive normalization can wrongly merge distinct records. Use immutable keys, verify the `a == b ⇒ hash(a) == hash(b)` and strict weak ordering contracts, separate display sorting from key identity, and align key-matching rules across application code and databases.
