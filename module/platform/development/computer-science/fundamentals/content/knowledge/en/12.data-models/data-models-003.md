# Object Identity and Value Equality

A learning platform has two records with the same title "Introduction to Algorithms". Are they **the same course**? Do two variables in a program both holding the list `[1, 2, 3]` point to **the same list in memory**? After a course is renamed in an update, is it still **the same course as before**?

These questions sound similar, yet require three distinct concepts: **object identity**, **business identity**, and **value equality**. Confusing them can cause modifying the wrong data, cache bugs, deleting the wrong record, incorrect deduplication results, or authorization-check vulnerabilities.

In the *Data Models* chapter of Computer Science Fundamentals, we build these concepts from logic and data structures, test them in Python, and connect them to **algorithms, databases, networks, and distributed systems**. The goal is to choose the right "are these two things the same?" rule for **each situation**, instead of mechanically applying a single comparison operator.

## 1. Three "Are They the Same?" Questions Are Actually Different

Suppose an application manages three records:

| Record | `course_id` | `title` | `level` |
| --- | --- | --- | --- |
| A | `CS-101` | Introduction to Algorithms | Beginner |
| B | `CS-102` | Introduction to Algorithms | Beginner |
| C | `CS-101` | Introduction to Algorithms — Updated | Beginner |

We can ask:

1. **Do A and B have the same values in the selected content fields?** Yes, if comparing only `title` and `level`.
2. **Do A and B represent the same course entity?** No, if `course_id` is the unique, stable identifier of a course.
3. **Do A and C represent the same entity?** Yes, if they are two versions of course `CS-101`, even though the titles differ.
4. **Are A and C literally the exact same object in the program's memory?** That cannot be concluded from the table data alone. Two variables could point to the same object or be two separate objects.

There are three layers to keep distinct:

| Concept | Question | Usually Based On |
| --- | --- | --- |
| **Reference / memory identity** | Do two references point to **the exact same living object in an execution environment**? | Reference relationship, not data fields. |
| **Domain entity identity** | Do two representations talk about **the same entity managed over time**? | Stable key, such as `course_id`. |
| **Value equality** | Are the values alike according to a **defined comparison rule**? | Selected attributes, structure, normalization, units. |

**Key takeaway:** two objects can have **different references yet equal values**; two data snapshots can share **the same business identity yet have different values**.

## 2. Formal Concepts: Identity and Equality Relations

In an object model, **identity** is the ability to distinguish "this object" from "that object", even when their current attributes match. Depending on the environment, identity can be observed via references, abstract addresses, or identifying keys.

Suppose \(x,y\) are two references within the same program:

\[
\operatorname{sameObject}(x,y)
\]

is true when they point to **the exact same object** in the memory model under consideration.

Another relation:

\[
\operatorname{equalValue}(x,y)
\]

is true when the data type's value-equality rule considers the two values equivalent.

In many ordinary data types, the same object at the same point in time equals itself by value; however, the converse **does not hold**:

\[
\operatorname{sameObject}(x,y)
\quad\not\Longleftarrow\quad
\operatorname{equalValue}(x,y).
\]

That is, **value equality does not imply being the same object**.

### 2.1. An Object Can Change Values Without Changing Identity

Suppose an object represents the number of enrolled learners:

~~~text
Object Counter #A
    value = 8

After increment operation:
Object Counter #A
    value = 9
~~~

The object is still **Counter #A**, yet the state of its `value` attribute changed. This differs from creating a new object `Counter #B` with `value = 9`.

This concept matters for **mutable** data: identifying an entity **over time** does not mean all of its attributes are immutable.

### 2.2. "Equal" Always Needs to Specify According to Which Criterion

Two lessons can be:

- Equal in **title**.
- Equal in **normalized text content**.
- Equal in **identifier code**.
- Equal across **all fields of a snapshot**.

No default rule guarantees all four interpretations yield the same result. The phrase "two courses are equal" should be replaced by a testable statement with explicit criteria, such as "two records share the same `course_id`" or "two configurations have the same key-value pairs after normalization".

## 3. Python: Distinguishing Operators `is` and `==`

In Python, two familiar comparisons are:

- `a is b`: checks **object identity** — whether two references point to the same object.
- `a == b`: performs **equality comparison** according to the data type's semantics, typically via `__eq__`.

~~~python
a = [1, 2, 3]
b = [1, 2, 3]
c = a

assert a == b       # Two lists have equal elements
assert a is not b   # Two distinct list objects

assert a == c
assert a is c       # c references the very list a
~~~

The two lines creating `a` and `b` build two separate lists. Assigning `c = a` **does not copy the list**: it creates another name referencing the object that `a` references.

### 3.1. Do Not Use `is` to Compare Strings or Numbers by Value

~~~python
left = "CS-101"
right = "".join(["CS", "-101"])

assert left == right

# Do not use: left is right to check if two codes are equal.
# Object identity is not a code-comparison rule.
~~~

Python and its interpreter may **reuse certain immutable objects** such as strings or small integers for optimization. Therefore, the result of `is` between two strings/numbers constructed in different ways **is not a value contract**, even if the result happens to be `True` at times.

Use `==` to compare **values** of numbers, strings, or data structures; use `is` when genuinely asking **whether it is the same object**.

### 3.2. Classic Use Case for `is`: The Singleton `None`

~~~python
def display_title(title):
    if title is None:
        return "(no title yet)"
    return title


assert display_title(None) == "(no title yet)"
assert display_title("") == ""
~~~

`None` is a singleton object in Python semantics, so `is None` is the appropriate check. At the same time, `None` and the empty string `""` are **two different data states**: no value provided versus an empty string provided.

### 3.3. Role and Limits of `id()`

`id(obj)` returns an integer representing **the identity of the object during the current Python execution**. This value is unique among objects **alive simultaneously**; after an object is destroyed, the identifier value may be reused.

~~~python
first = []
alias = first
second = []

assert id(first) == id(alias)
assert first is alias
assert first is not second
~~~

Never use `id()` as a **key stored in a database**, a cross-process identifier, an identifier across restarts, or a security token. Reference identity in RAM is not designed to serve as a persistent business identifier.

## 4. Aliasing: Multiple Names Pointing to One Object

**Aliasing** occurs when multiple variables, fields, or access paths reference **the same mutable object**.

~~~text
Variable first  ----+
                    +----> List L: [10, 20]
Variable second ----+

Variable third ----------> List M: [10, 20]
~~~

With this diagram:

- `first is second` is true.
- `first == third` can be true.
- `first is third` is false.

### 4.1. A Modification Can Be Observed Through Another Name

~~~python
first = [10, 20]
second = first
third = first.copy()

first.append(30)

assert second == [10, 20, 30]
assert third == [10, 20]

assert first is second
assert first is not third
~~~

`first.append(30)` **mutates the list object**. `second` sees that change because it references that exact object. `third` is a new list created by `copy()` and is unaffected by this direct append.

### 4.2. Rebinding a Variable Differs from Mutating an Object

~~~python
a = [1, 2]
b = a

a = [7, 8]       # a is rebound to a new reference

assert a == [7, 8]
assert b == [1, 2]
assert a is not b
~~~

Rebinding `a` **does not mutate** the old list; it only makes `a` point to a new object. Distinguishing `a = other_list` from `a[:] = new_values` or `a.append(...)` is especially important when multiple parts of a program hold references.

### 4.3. Why Does Aliasing Affect Algorithm Correctness?

Suppose an algorithm takes a list intending to "return a sorted version **without modifying the input**". If it calls `values.sort()`, the original list object is mutated, so other places holding a reference to it will observe the changed data. The algorithm may sort accurately yet still **violate the postcondition of not mutating the input**.

Conversely, `sorted(values)` creates a new result list. When the input contains nested mutable objects, remember that inner elements **may still be shared references**; creating a new outer list does not mean deep-copying the entire structure.

## 5. Shallow Copy and Deep Copy

A data structure can contain **references to other structures**. Therefore, "copying" must specify the depth.

**Shallow copy:** creates a new outer container object, yet usually **keeps references to child objects**.

**Deep copy:** attempts to recursively copy child objects according to library and data type mechanisms, while tracking already-processed objects to avoid infinite copying loops in object graphs.

~~~python
import copy

original = {
    "course": "CS-101",
    "lessons": ["Variables", "Functions"],
}

shallow = copy.copy(original)
deep = copy.deepcopy(original)

assert shallow is not original
assert deep is not original

assert shallow["lessons"] is original["lessons"]
assert deep["lessons"] is not original["lessons"]

original["lessons"].append("Recursion")

assert shallow["lessons"] == ["Variables", "Functions", "Recursion"]
assert deep["lessons"] == ["Variables", "Functions"]
~~~

### 5.1. Comparison Table

| Operation | Is outer object new? | Are mutable child objects new? |
| --- | --- | --- |
| `alias = original` | No | No |
| `copy.copy(original)` | Yes, for structures supporting copying | Usually no |
| `copy.deepcopy(original)` | Usually yes | Usually yes, per type rules |
| Creating new immutable structure from values | Depends on representation | Immutable parts can be safely shared |

**Warning:** `deepcopy` is not a promise that every object can be "cloned" in a business sense. Open files, network connections, locks, database objects, or objects with custom copy methods require dedicated handling rules. For a **business entity**, cloning data while keeping the same identifying key can create two representations with the same identity, rather than creating a new entity.

### 5.2. Cost of Copying

Counting only an outer list of \(n\) elements, a shallow copy typically takes \(O(n)\) time to copy references. A deep copy can traverse an **object graph** with many nodes and edges; cost depends on the reachable structure size and copy rules.

In large data systems, deep-copying a structure solely to "avoid aliasing" can substantially increase memory and time usage. Alternatives include:

- **Immutable objects** at appropriate layers.
- **Copy-on-write**: copying only the parts actually modified.
- **Controlled updates** in a single place owning the data.
- **Read-only interfaces** or clear contracts stating whether a function may mutate its inputs.

The choice must fit data semantics and performance requirements, not merely whether `a is b` is true or false.

## 6. Structural Equality and Semantic Equality

For **structured values** like lists, tuples, records, and trees, a common comparison is **structural equality**: comparing corresponding components according to a recursive rule.

~~~python
left = {"title": "Databases", "tags": ["SQL", "Query"]}
right = {"tags": ["SQL", "Query"], "title": "Databases"}

assert left == right
assert left is not right

assert [1, 2] != [2, 1]  # Order is part of a list's value
assert {1, 2} == {2, 1}  # Order is not part of a set's semantics
~~~

Crucially: **structural equality depends on the data type**. Lists are ordered; sets are semantically unordered; dictionaries compare by key-value pairs, not insertion order.

### 6.1. Semantic Equality Is Not Always Field-by-Field Comparison

Suppose two course codes are:

~~~text
"cs-101"
"CS-101"
~~~

They are **not equal as strings** under case-sensitive comparison. However, if the system specifies codes are case-insensitive, they can be considered **equivalent codes after normalization**.

~~~python
def normalize_course_code(code: str) -> str:
    return code.strip().casefold()


assert "cs-101" != "CS-101"
assert normalize_course_code("cs-101") == normalize_course_code("CS-101")
~~~

Do not automatically apply this normalization in every system. If codes **are** case-sensitive per the specification, the two codes must be treated as different. Normalization rules are **domain decisions** that must be applied consistently on input, storage, lookup, and deduplication.

### 6.2. Comparing All Attributes Is Not Always Right

Two records having:

~~~text
{course_id: "CS-101", title: "Intro", updated_at: "T1"}
{course_id: "CS-101", title: "Intro", updated_at: "T2"}
~~~

differ in their update timestamp. They are **not equal across the whole snapshot**, yet can still represent **the same course** by `course_id`. To compare configurations while ignoring metadata, define a comparison that considers only configuration fields.

That is why API design often benefits from clearly named functions like `same_course_identity(a, b)` and `same_course_content(a, b)` rather than an ambiguous "equals" concept.

## 7. Domain Modeling: Entity and Value Object

In **domain-driven design**, two very useful concepts are **Entity** (an object with identity) and **Value Object**.

### 7.1. Entity: Identity Persists Through Change

A course can change its title, update its content, add lessons, or transition from draft to published. If the application needs to track that it is still **the same course**, the model should have a **stable identifier**.

~~~text
Course entity
  course_id = "CS-101"      <-- business identity
  title     = "Intro"
  status    = "DRAFT"

After update:
  course_id = "CS-101"      <-- still the same entity
  title     = "Introduction to Algorithms"
  status    = "PUBLISHED"
~~~

Two different courses can still share **the same title**. Conversely, changing a title **does not automatically create a new course**.

### 7.2. Value Object: The Attributes Themselves Define the Value

A **coordinate** \((x,y)\), **date range**, or **monetary amount with currency** is usually modeled as a value. Two different objects in memory having the same relevant components can be treated as equal.

~~~python
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str


a = Money(Decimal("150000"), "VND")
b = Money(Decimal("150000"), "VND")
c = Money(Decimal("150000"), "USD")

assert a == b
assert a is not b
assert a != c
~~~

Here both `amount` and `currency` belong to the value. One must not compare `150000 VND` and `150000 USD` by amount alone. For monetary business logic, dedicated rules are also needed for minor units, rounding, exchange rates, and currency-code validity.

### 7.3. A Way to Model Entities in Python

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class CourseSnapshot:
    course_id: str
    title: str
    version: int


old = CourseSnapshot("CS-101", "Intro", 1)
new = CourseSnapshot("CS-101", "Introduction to Algorithms", 2)
another = CourseSnapshot("CS-102", "Intro", 1)

# By default dataclass compares all fields:
assert old != new

# Business identity must compare via the defined key:
assert old.course_id == new.course_id
assert old.course_id != another.course_id
~~~

This is an **immutable snapshot of entity data**, not a self-mutating Entity object. Two snapshots sharing `course_id` with different `version` values can describe **the same entity at two points in time**.

**Do not assume every `dataclass` automatically implements equality by business identity.** By default, `@dataclass` with `eq=True` generates equality across configured fields—comparing **snapshot values**, without inherently understanding the significance of `course_id`.

### 7.4. When to Choose Entity vs. Value Object?

| Question | Favors Entity | Favors Value Object |
| --- | --- | --- |
| Need to track one thing **across multiple changes**? | Yes | Usually no |
| Are two objects with identical attributes necessarily the same thing? | No | Usually yes, by value rules |
| Is there a stable key referenced by other systems? | Usually yes | Usually unnecessary |
| Is "change" viewed as updating the entity itself or creating a new value? | State update | Creating a new value is usually clearer |
| Examples | Course, learner, enrollment | Money, time interval, coordinates |

This is a **modeling choice**, not a rule based solely on class names. An "address" can be a Value Object when merely describing a shipping destination, yet become an Entity in a property-management system with a stable location ID.

## 8. What Logical Properties Does Valid Equality Need?

In mathematics, an **equivalence relation** satisfies three properties:

1. **Reflexivity:** \(x\sim x\).
2. **Symmetry:** if \(x\sim y\) then \(y\sim x\).
3. **Transitivity:** if \(x\sim y\) and \(y\sim z\) then \(x\sim z\).

For an "equality" rule used to partition data into groups or serve as keys in a collection, these three properties are critical. They allow data to belong to well-defined **equivalence classes**.

### 8.1. Why Does Transitivity Matter?

Suppose a system decides two numeric values are "nearly equal" if their distance is at most \(0.1\):

\[
a\approx b\iff |a-b|\le0.1.
\]

We have:

\[
1.00\approx1.08,\qquad
1.08\approx1.16,
\]

yet:

\[
1.00\not\approx1.16.
\]

The "within threshold" relation **is not transitive**. If used directly as "equality" to merge records, results can depend on **merge order** and how the algorithm iterates through the data.

When stable grouping is needed, choose an explicit **normalization or quantization rule** (e.g., mapping into predefined buckets), or properly model it as a **proximity clustering** problem rather than pretending an ideal equivalence relation exists.

### 8.2. Comparing Floating-Point Numbers

~~~python
import math

computed = 0.1 + 0.2
expected = 0.3

assert computed != expected
assert math.isclose(computed, expected,
                    rel_tol=1e-9, abs_tol=0.0)
~~~

Floating-point arithmetic involves rounding, so `==` equality does not always align with ideal real-number arithmetic expectations. `math.isclose` is a **tolerance-based closeness check**, very useful in numerical testing, but should not be used by default to define `__eq__` for keys in `dict` or `set` because closeness is not necessarily transitive.

### 8.3. NaN: A Non-Reflexive Case Under Numeric Comparison

~~~python
nan_value = float("nan")

assert nan_value != nan_value
~~~

Under standard floating-point comparison rules, **NaN does not equal itself**. This demonstrates that not every `==` on every type forms a mathematical equivalence relation.

If business data permits NaN, specify how to handle this value before grouping, comparing, indexing, or running algorithms requiring a total order. A particular implementation may have internal optimizations when comparing objects containing NaN; do not rely on such edge behaviors to infer desired arithmetic semantics.

## 9. String Normalization: Same Visual Content May Not Mean Same Bytes

Unicode strings can represent visually identical characters in multiple ways, such as a precomposed accented character versus a base letter combined with a combining mark.

~~~python
import unicodedata

a = "\u00e9"       # Single precomposed e with acute accent
b = "e\u0301"      # e followed by combining acute accent

assert a != b
assert unicodedata.normalize("NFC", a) == \
       unicodedata.normalize("NFC", b)
~~~

When designing string identifiers or search, determine:

- Should Unicode normalization be applied, and which form?
- Is comparison case-sensitive or case-insensitive?
- Should leading/trailing whitespace be preserved?
- Should Vietnamese diacritics be distinguished?
- Is the display string an identity key, or merely a **label** for users to read?

**Warning:** over-normalization can **erase meaningful distinctions**. For instance, one cannot arbitrarily strip all Vietnamese accents when comparing people's names or titles if the product needs to distinguish them.

### 9.1. Normalization Rules Must Be Consistent Across All Layers

If the UI treats `"CS-101"` and `"cs-101"` as the same code, while the database uses case-sensitive comparison, duplicate records from the user's perspective can occur. Conversely, if the database merges strings that the application defines as distinct, a write operation can be unexpectedly rejected.

Equality rules must be applied consistently in:

1. **API specification**.
2. **Input normalization**.
3. **Unique constraints and indexes** in storage.
4. **Search, grouping, and deduplication algorithms**.

Whenever normalization rules change, review legacy data, key-collision possibilities, and data migration procedures.

## 10. Equality and Hash Functions: Requirements of `dict` and `set`

A **hash table** uses a **hash function** to place keys into storage slots or buckets, then uses equality comparison to distinguish keys within the same bucket.

In Python:

~~~python
courses = {"CS-101": "Intro"}

assert courses["CS-101"] == "Intro"
assert "CS-102" not in courses

codes = {"CS-101", "CS-101", "CS-102"}
assert len(codes) == 2
~~~

### 10.1. Mandatory Contract Between Equality and Hash

For objects used as hash keys, it must hold that:

\[
\boxed{x==y\ \Longrightarrow\ \operatorname{hash}(x)
=\operatorname{hash}(y).}
\]

The converse **is not required**: two different objects may share the same hash code (**hash collision**). A correct hash table handles collisions via an appropriate mechanism.

Specifically, the values determining `hash(x)` and equality **must not change while the object is being used as a key**. If they change, key lookup can fail or the data structure can enter an unpredictable state.

### 10.2. Safe Example with an Immutable Value Object

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Point:
    x: int
    y: int


p = Point(3, 5)
q = Point(3, 5)

assert p == q
assert p is not q
assert hash(p) == hash(q)

locations = {p: "Classroom A"}
assert locations[q] == "Classroom A"
~~~

`@dataclass(frozen=True)` helps prevent **field reassignment** on an instance through normal interfaces and, for suitably hashable fields, can generate a hash based on the equality fields.

**Yet `frozen=True` does not guarantee deep immutability.** If a field holds a mutable list, the list itself can still mutate and is usually **unhashable**. Choose data components compatible with the key contract.

### 10.3. Why Lists Are Not Dictionary Keys by Default

~~~python
try:
    invalid = {[1, 2]}
except TypeError:
    invalid = None

assert invalid is None
~~~

`list` has element-wise equality semantics and can be mutated in place; Python intentionally disallows using it directly as a hash key. `tuple` is immutable in outer structure, yet is only hashable if **its inner components are also hashable**.

### 10.4. Do Not Overassign Meaning to Hash Codes

A hash code:

- Is not a guaranteed collision-free unique identifier.
- Cannot replace a database primary key.
- May depend on configuration, runtime, or execution run.
- Does not prove two objects have equal values just because their hashes match.

When persistent object identification is needed, use **an identifier mechanism designed for that domain**. When content verification is needed, cryptographic hashes can be used within a proper workflow, though even cryptographic hashes are not absolute proof of "never colliding" or "trusted data" without source authentication.

## 11. Equality Affects Algorithms and Complexity

Reference identity comparison and value comparison differ not only in meaning, but can also differ in **computational cost**.

Suppose two lists have length \(n\):

~~~python
a = list(range(1000))
b = list(range(1000))

assert a is not b
assert a == b
~~~

In the typical Python operation model:

- Checking **reference identity** is a constant-time operation with respect to list size: \(O(1)\).
- Checking **content equality** of two lists may inspect up to \(n\) pairs of elements; worst-case cost is \(O(n)\) **if comparing each element takes \(O(1)\)**.
- Comparing nested objects or long strings can be more expensive, depending on how many elements are actually inspected and element-comparison cost.

### 11.1. Membership Checks Across Different Structures

| Structure and Operation | Typical Cost | Assumptions |
| --- | --- | --- |
| `x in list_values` | \(O(n)\) worst case | Comparing each element has constant cost. |
| `x in set_values` | Typically expected \(O(1)\) | Efficient hashing/key comparison, suitable hash distribution. |
| `mapping[key]` | Typically expected \(O(1)\) | Key has stable hash, hash table operates normally. |
| Lookup by key in sorted array | \(O(\log n)\) | Efficient comparison and indexed access. |
| Lookup via DB index | Depends on index and I/O | Query plan, key size, buffer cache, and storage. |

If key comparison involves comparing a structure of size \(m\), calling it "\(O(1)\)" without stating assumptions can lead to wrong cost analysis.

### 11.2. Deduplicate by Which Criterion?

Consider three snapshots:

~~~python
records = [
    {"course_id": "CS-101", "title": "Intro"},
    {"course_id": "CS-102", "title": "Intro"},
    {"course_id": "CS-101", "title": "Intro — updated"},
]
~~~

If deduplicating **by title**, record `CS-102` could be dropped despite being a distinct course. If deduplicating **by all fields**, both versions of `CS-101` may remain. If the goal is **one record per course**, choose the `course_id` key and specify **which version** to keep.

~~~python
latest_by_id = {}

for record in records:
    latest_by_id[record["course_id"]] = record

assert len(latest_by_id) == 2
assert latest_by_id["CS-101"]["title"] == "Intro — updated"
~~~

The snippet keeps **the record appearing last in the input list** for each code; it **does not automatically know which is the newest update chronologically**. If "newest" is required, there must be a reliable `version` or timestamp and conflict resolution under defined rules.

## 12. Cyclic Objects and Graph Structures

For nested lists or trees, structural comparison is usually straightforward. However, in **object graphs**, multiple paths can reference the same node, and **cycles** can exist.

~~~text
       A ------> C <------ B
       |                   |
       +------> D <--------+

Two different paths can lead to the exact same node C.
~~~

This raises two questions:

1. **Are the values of the nodes equal?**
2. **Is the reference-sharing structure the same?**

Two graphs can contain nodes with identical labels and "similar" edges, yet one graph shares a single node while the other uses two distinct nodes carrying the same label. If an algorithm mutates one node, the difference in shared references becomes critical.

### 12.1. An Aliasing Example in a Graph

~~~python
shared = {"value": 10}
graph_a = {"left": shared, "right": shared}

graph_b = {
    "left": {"value": 10},
    "right": {"value": 10},
}

assert graph_a == graph_b  # Equal by value across nested dicts
assert graph_a["left"] is graph_a["right"]
assert graph_b["left"] is not graph_b["right"]

graph_a["left"]["value"] = 20
assert graph_a["right"]["value"] == 20
~~~

Value comparison on nested structures **does not necessarily preserve information about whether nodes share reference identity**.

### 12.2. Comparing Graphs with Cycles

A custom recursive comparison function can run forever if it follows cyclic edges without recording visited node pairs. Clearly define the desired comparison:

- Compare **labels and edges** under a specific rule?
- Compare **the same identity-sharing structure**?
- Test **graph isomorphism** (whether there is a bijection between nodes preserving edges)?

These problems are not equivalent and can differ substantially in complexity. Do not take a data type's default `==` and assume it solves every notion of "two graphs are alike".

## 13. When Data Crosses JSON, APIs, or Networks

Within a single process, a program can hold **references to the same object**. However, when transmitting data via JSON, HTTP, or a message queue, systems typically send **value representations**, not RAM references directly usable in another process.

~~~python
import json

original = {"course_id": "CS-101", "title": "Intro"}
encoded = json.dumps(original)
restored = json.loads(encoded)

assert restored == original
assert restored is not original
~~~

`restored` has equivalent content, yet is a new object in Python memory. If the receiver needs to know **which course** the record refers to, it must rely on an **identifier inside the data** (such as `course_id`), not on `is`.

### 13.1. Reference Identity Does Not Cross Process Boundaries

~~~text
Service A                            Service B
  Object in RAM                        Object in RAM
  course_id="CS-101"                    course_id="CS-101"
          |                                   ^
          +--- JSON / message / network ------+

RAM objects are different.
Domain identity can be the same course.
~~~

This is why APIs need clear **resource identification** rules. Display names are not durable enough, while a "reference address" in one service's memory is meaningless to another service.

### 13.2. JSON Does Not Automatically Represent Arbitrary Reference Graphs

Standard JSON represents arrays, objects, strings, numbers, booleans, and null as value structures. It **has no built-in concept of shared references or object cycles**.

For example, two fields pointing to the same child object in memory may be encoded as two similar structural fragments. When decoded, the **shared reference** relationship may not be preserved. For cyclic graphs, standard JSON encoders typically raise an error.

If **node identity and links** must be reconstructed, use a data layout with **IDs and ID-based references**, for example:

~~~json
{
  "nodes": [
    {"id": "A", "next_id": "C"},
    {"id": "B", "next_id": "C"},
    {"id": "C", "next_id": null}
  ]
}
~~~

Upon decoding, the application creates the nodes and connects relationships by `next_id`. Thus, it restores the fact that A and B **both reference the same model node C**, even though concrete RAM reference identities in the two processes remain distinct.

## 14. Databases: Primary Keys Differ from Comparing All Attributes

In a relational database, a record is typically identified by a **primary key** or chosen business identifying key. This key enables referencing, updating, and linking data.

Example:

~~~sql
CREATE TABLE courses (
    course_id VARCHAR(40) PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    version INTEGER NOT NULL
);

INSERT INTO courses (course_id, code, title, version)
VALUES ('course-001', 'CS-101', 'Introduction to Algorithms', 1);
~~~

In this example, `course_id` is the stable technical identifier of a course, while `code` is a business code required to be unique at storage time. `title` is a mutable attribute. **Design must decide** whether `code` can change; if so, do not assume it is a permanent identity key.

### 14.1. Natural Keys and Surrogate Keys

| Key Type | Example | Pros | Considerations |
| --- | --- | --- | --- |
| **Natural key** | Lesson code with business meaning | Easily recognized by users, may already have uniqueness rules | May change under business workflows, be reused, or change standards. |
| **Surrogate key** | `course-001`, system-issued UUID | Decouples identity from mutable attributes | Requires allocation workflow, storage, and uniqueness protection. |
| **Composite key** | (`course_id`, `lesson_no`) | Describes multi-dimensional identity | Must stay consistent across all foreign keys and APIs. |

No single key type is best for all systems. A good key must **serve the domain's identity rules**, have a mechanism guaranteeing uniqueness, and fit how data is updated, merged, or migrated.

### 14.2. Are Two Rows with Identical Content One Entity?

Suppose two courses have the same title, instructor, credit hours, and level. If they have two different `course_id` values, the system can treat them as **two separate entities**, such as two independent class offerings. Do not delete a row merely because descriptive fields match without a valid deduplication rule.

Conversely, two snapshots from two different queries may share the same `course_id` yet differ in `version`. They may be **the same entity in two states**, not two courses.

### 14.3. SQL `NULL` Differs from Python `==`

In standard SQL, the condition:

~~~sql
WHERE some_column = NULL
~~~

is not how to check for `NULL` values. Comparisons with `NULL` generally yield **UNKNOWN** in three-valued logic, so the `WHERE` clause does not select those rows. Write:

~~~sql
WHERE some_column IS NULL
~~~

This is especially important during data cleaning: whether "two fields both missing" count as equal is a **business rule**, whereas SQL `NULL` comparison semantics are a **query language rule**.

DBMSs may differ regarding **unique constraints**, handling of multiple `NULL`s, and null-safe comparisons. In real implementations, rely on the semantics of the DBMS in use rather than extrapolating from Python `None`.

## 15. Same Identity, Different Versions: Data Over Time

A large application often keeps multiple **snapshots** of the same entity, such as cached data in the app and fresh data in the database.

~~~text
Snapshot X
  course_id = "course-001"
  version = 5
  title = "Intro"

Snapshot Y
  course_id = "course-001"
  version = 6
  title = "Introduction to Algorithms"
~~~

The two snapshots have **the same entity identity**, yet **not the same state**. Comparing only `course_id` to decide "the data is the same" while ignoring `version` can cause the app to treat stale data as fresh or overwrite newer changes.

### 15.1. Controlling Updates with Versions

One technique is **optimistic concurrency control**: each record has a `version`; only update if the current version still matches the version the user read.

~~~sql
UPDATE courses
SET title = :new_title,
    version = version + 1
WHERE course_id = :course_id
  AND version = :expected_version;
~~~

The application checks **the number of rows actually updated**:

- If 1 row: the update passed the version check within the transaction and related constraints.
- If 0 rows: the record may no longer exist, changed version, or another condition no longer holds; handle conflict per design.

**Identity** answers "which **entity** to update"; **version** answers "update based on **which state**". Do not treat these two checks as interchangeable.

### 15.2. Equality and Caching

If a cache is keyed by `course_id`, two reads with the same key point to **the same logical cache entry**. Yet the data inside the cache may be stale. Cache strategy must also consider:

- Version, ETag, or a trustworthy update timestamp.
- Expiration and invalidation rules.
- Required consistency level.
- Whether a cached object can be mutated in place and shared across multiple callers.

When mutating a shared object in place, other places referencing it can see the change without experiencing a "cache miss". This is an interaction between **aliasing in RAM** and **managing state over time**.

## 16. Identity in Distributed Systems

A multi-service system can hold multiple copies of the same course or enrollment. Reference identity of objects inside each service **cannot be used to determine they are the same entity** across the network.

Example:

~~~text
Course Service:
  course_id = "course-001"

Enrollment Service:
  enrollment_id = "enrollment-742"
  course_id = "course-001"
  learner_id = "learner-509"

Learning Progress Service:
  learner_id = "learner-509"
  course_id = "course-001"
  completed_lessons = 4
~~~

Here `course_id` lets the services **refer to the same course**. `enrollment_id` is the identity of **an enrollment**, not the identity of the course or learner. If someone can re-enroll after canceling, two enrollments can involve the same person and course yet still be **two distinct enrollment entities**.

### 16.1. Does a UUID Automatically Guarantee Identity?

UUIDs or distributed ID generators help reduce coordination overhead when issuing IDs. However, ID generation:

- Does not replace **unique constraints** at the authoritative store.
- Does not prove a request **is authorized** to access a resource.
- Does not automatically resolve two pre-existing data sources accidentally talking about the same entity.
- Does not automatically provide business **entity merging/splitting** rules.

An ID is a tool to represent **an identity decision**, not a substitute for business logic.

### 16.2. Message Identity Differs from Entity Identity

An event:

~~~json
{
  "event_id": "evt-908",
  "event_type": "CourseRenamed",
  "course_id": "course-001",
  "version": 6,
  "new_title": "Introduction to Algorithms"
}
~~~

contains three distinct pieces of information:

- `event_id`: identity of **the message/event**.
- `course_id`: identity of **the course entity** being referenced.
- `version`: state or version sequence of the entity, per system convention.

If infrastructure delivers the same event multiple times, the receiver can use `event_id` as part of an **idempotent processing** strategy, provided there is suitable storage scope, processed-marking mechanism, and transaction handling.

Two events with **different `event_id`s** can still carry the same content and refer to the same course. Conversely, two deliveries with **the same `event_id`** are not two new business changes if they are duplicates of one event. Never conflate message identity with entity identity.

### 16.3. Idempotency Keys and Business Logic

For a course-enrollment API, a client might retry a request due to a timeout. An **idempotency key** helps the server recognize retries of **the same logical operation**, preventing unintended duplicate transactions, provided the server persists outcome records under the right key and scope.

This is not the identity key of **the learner**, **the course**, or even **all future enrollments**. Clearly specify: which endpoint/user the key applies to, how long it remains valid, how to handle the same key with a different payload, and whether saving the result is atomic.

## 17. Identifying Users and Checking Permissions: A Data-Security Application

Confusing "same attributes" with "same identity" is especially dangerous in security.

For example:

> "Two accounts have the same display name and date of birth, so they must be the same person."

This conclusion is **invalid**: multiple people can share matching attributes. Similarly, email addresses can change, be reclaimed, or be verified under different rules. If a system defines account identity via a stable `account_id`, authorization must rely on **trusted identity and authentication/authorization state**, not on matching display names.

### 17.1. An Illustrative Business Rule

Suppose learning progress belongs to an account with `learner_id`. When a client sends:

~~~text
GET /learners/learner-509/progress
~~~

the server must authenticate the caller and check **whether the caller is permitted to view `learner-509`'s progress**. The fact that the `learner_id` string in the path **equals** a string in the data does not prove the caller has access rights.

A stable identifier is a convenient way to **specify the target object for permission checking**, not proof of authorization.

### 17.2. Do Not Arbitrarily Expose Internal Identity

Do not expose `id()` or RAM object addresses as public IDs. When exposing IDs via APIs, consider scope, guessability, authorization, and information-disclosure policies. An unpredictable ID does not replace permission checks; nor is a sequential ID inherently insecure if permissions are checked properly, though it may leak information about scale or entity creation order.

## 18. Common Design Mistakes

| Mistake | Example | Why Is It Dangerous? | How to Handle |
| --- | --- | --- | --- |
| Using `is` instead of `==` | Checking two course-code strings | Result depends on RAM identity, not value. | Compare values per normalization rules. |
| Thinking assignment copies | `b = a` then mutate `a` | `b` may point to the same mutable object. | Clarify ownership; copy or use immutability when needed. |
| Thinking shallow copy is completely independent | `copy.copy` on dict with child list | Child objects still share references. | Choose copy depth as required. |
| Using content in place of identity | Two courses with same title get merged | May delete/overwrite distinct entities. | Use stable entity keys. |
| Using mutable business key as permanent ID | Using course title as foreign key | Renaming breaks links or history. | Separate stable keys from display attributes. |
| Using all fields for Entity equality | Changing `title` makes it "no longer the same course" | Confuses state with identity. | Compare `course_id` separately; compare snapshots separately. |
| Using approximate comparison for hash keys | Comparing floats with tolerance in `__eq__` | May be non-transitive and break hash contract. | Normalize/quantize or use stable keys. |
| Mutating hash-determining field while key is stored | Changing code used for hashing | Hash table lookups may fail. | Use immutable keys, update by rebuilding structure. |
| Comparing display names to identify users | Two people with same name | Wrong authorization, accidental data merging. | Use account IDs and check permissions. |
| Using `id()` across processes | Storing Python ID in database | Unstable over time/restarts. | Issue persistent business or system IDs. |
| Using `== NULL` in SQL | Finding records missing title | May fail to select desired rows. | Use `IS NULL` and understand three-valued logic. |
| Merging snapshots with same ID ignoring version | Overwriting new data with stale cache | Lost updates, reading stale state. | Use versions, conditional updates, or consistency mechanisms. |
| Conflating event ID with entity ID | Treating all `CourseRenamed` as one event | Dropped events or duplicate processing. | Distinguish event identity, entity identity, and version. |
| Assuming hashes never collide | Using hash value as unique key | Can merge distinct values. | Check equality on collision; use guaranteed-unique keys. |

### 18.1. Pitfall When Using `@dataclass` by Default

~~~python
from dataclasses import dataclass


@dataclass
class Course:
    course_id: str
    title: str


first = Course("course-001", "Intro")
second = Course("course-001", "Intro — new")

assert first != second   # dataclass compares both course_id and title
assert first.course_id == second.course_id
~~~

If business code requires "equality by `course_id`", write a dedicated `same_entity` function or design custom comparison rules. **Do not alter `__eq__`** solely to make one test more convenient if other structures (hashes, sets, caches, ORMs) depend on the original semantics.

### 18.2. Pitfall When Treating Display Attributes as Identity

For example, a lesson is renamed from "Functions" to "Functions and Calls". If the app uses `title` as the key for progress data, renaming can **break the link** to learning history. Using a stable `lesson_id` leaves title as a mutable attribute.

Conversely, in a system handling only a **lookup dictionary** where the "word" itself is the domain object, a normalized string can be a valid **natural key**. The issue is not "never use strings as IDs", but rather **whether that string is genuinely durable identity under domain rules**.

## 19. Process for Deciding Equality Criteria in a Problem

When designing a data model, proceed in order:

**Step 1 — Determine what you want to distinguish.** Two **memory locations**, two **business entities**, two **state snapshots**, or two **values**?

**Step 2 — Determine the time/scope horizon.** Comparing within a single run, across two DB reads, or across services and years of data?

**Step 3 — Specify participating fields.** When comparing values, which fields are content and which are metadata like `updated_at` or `version`?

**Step 4 — Define normalization.** When comparing strings, floats, money, or timestamps, how must units, timezones, casing, or Unicode be normalized?

**Step 5 — Check logical properties.** Is the relation reflexive, symmetric, transitive? Are there special values like NaN, NULL, or missing data?

**Step 6 — Check the data contract.** If used as a hash key, is the value immutable/durable and does it satisfy "equal implies same hash"?

**Step 7 — Check identity across boundaries.** If data is copied, serialized, cached, or sent over the network, which key identifies the entity?

**Step 8 — Define update/version policies.** Same ID with different versions: merge, overwrite, or detect conflict?

**Step 9 — Assess cost.** Does comparing field-by-field cost \(O(n)\)? Are hashing or index lookups suitable for the data and workload?

**Step 10 — Write tests.** Include cases for equal value / different reference, same ID / different content, different ID / same content, NULL data, Unicode, floats, and old/new snapshots.

### 19.1. Quick Selection Table

| Need | Suitable Comparison |
| --- | --- |
| Check if two Python variables point to the same object | `a is b` |
| Check if lists have the same elements in order | `a == b` with list semantics |
| Check if two monetary amounts have the same value | Compare amount **and currency unit** after required normalization |
| Check if two snapshots refer to the same course | Compare `course_id` |
| Check if two snapshots have the same state | Compare designated fields, possibly including `version` |
| Check if an update request is still valid | Compare ID **and expected version**, via consistency mechanism |
| Check if two delivered events are the same event | Compare `event_id` within defined scope/source |
| Deduplicate records by content | Use normalization rules and dedicated value criteria |
| Check if caller has access rights | **Authentication and authorization**, not just comparing ID strings |

## 20. Practice Exercises with Guided Solutions

### Exercise 1 — `is` and `==`

**Problem:** Determine the outputs:

~~~python
a = [3, 5]
b = [3, 5]
c = a

print(a == b)
print(a is b)
print(a == c)
print(a is c)
~~~

**Guided solution:** `True`, `False`, `True`, `True` respectively. `a` and `b` are two distinct lists that are equal element-wise; `c` references the same object as `a`.

### Exercise 2 — Rebinding and In-Place Mutation

**Problem:** After the code:

~~~python
x = [1, 2]
y = x
x.append(3)
x = [8]
~~~

What are the values of `x` and `y`? Is `x is y` true?

**Guided solution:** `x == [8]`, `y == [1, 2, 3]`, `x is y` is false. `append` mutated the old object that `y` points to; afterward `x = [8]` rebound only `x` to a new list.

### Exercise 3 — Shallow Copy

**Problem:** Given:

~~~python
import copy
data = [[1], [2]]
other = copy.copy(data)
data[0].append(9)
~~~

What is the value of `other`?

**Guided solution:** `other == [[1, 9], [2]]`. Shallow copy creates a new outer list, yet the two inner lists remain shared references.

### Exercise 4 — Entity or Value Object?

**Problem:** Classify: (a) a learner account, (b) a 2D point \((x,y)\), (c) a course enrollment, (d) an amount of money with currency.

**Guided solution:** in a typical learning-management model, (a) and (c) are **Entities** with stable identities; (b) and (d) are **Value Objects** comparable by value. Final decisions depend on the domain: if a system tracks each "measurement point" with its own history, the point might need Entity identity.

### Exercise 5 — Same ID, Different Content

**Problem:** Two records have `course_id="CS-101"`, yet `title` and `version` differ. By what criterion are they equal?

**Guided solution:** they share **business identity** if `course_id` is the stable key. They are not equal across **the full snapshot value**. Deciding which record is newer requires relying on reliable version rules, not ID alone.

### Exercise 6 — Equality and Hash

**Problem:** Why must two equal keys have the same hash code, yet two equal hash codes do not necessarily mean the same key?

**Guided solution:** hash tables use hash codes to locate storage buckets. If two keys considered equal produced different hash codes, lookups could land in the wrong bucket. Conversely, **collisions** allow distinct keys to share a hash code; the structure must check equality to distinguish them.

### Exercise 7 — Approximate Float Comparison

**Problem:** Why should one not define equality for all floats via \(|a-b|\le0.1\) and use them as keys in a `set`?

**Guided solution:** this rule is not **transitive**. For instance, 1.00 is close to 1.08; 1.08 is close to 1.16; yet 1.00 is not close to 1.16 within threshold 0.1. The relation lacks the property needed for stable equivalence classes and breaks hash contracts.

### Exercise 8 — Unicode

**Problem:** Two Unicode strings look identical visually, yet `==` returns `False`. What could be the cause?

**Guided solution:** the same character can be represented by a precomposed code point or a base character combined with a diacritic mark. A Unicode standard such as NFC can be applied before comparing, **if the domain specification permits**. Do not strip accents or transform content by default outside an agreed policy.

### Exercise 9 — Serializing Over the Network

**Problem:** Service A sends JSON representing a course to Service B. Why can B not use A's RAM reference identity to identify the course?

**Guided solution:** upon decoding JSON, B creates **a new object in B's memory**. A's RAM reference does not exist in the same sense on B. A **business identifier** like `course_id` must be transmitted along with rules for interpreting it.

### Exercise 10 — Natural Keys and Title Changes

**Problem:** A system stores learning progress keyed by `lesson_title`. When a lesson is renamed, progress data loses its link. What is a better model?

**Guided solution:** use a stable `lesson_id` as the referencing key and keep `title` as an updatable attribute. If rules exist for renaming/merging/splitting lessons, design an appropriate progress migration policy rather than just renaming a column.

### Exercise 11 — Distinguishing Events and Entities

**Problem:** Two `CourseRenamed` messages share the same `course_id`, yet have different `event_id`s. Are they necessarily the same event?

**Guided solution:** no. Sharing `course_id` only shows they refer to **the same course** within the identity scope; different `event_id`s can represent **two distinct events**. Check `version`, content, and event policy to decide how to process them; do not automatically merge them.

### Exercise 12 — Deduplicating for the Right Goal

**Problem:** A dataset has two courses with different IDs but the same title, plus three snapshots of one course sharing an ID but with different versions. If the requirement is "one latest record per course", what should be done?

**Guided solution:** group **by stable ID**, not by title; within each group select the record with **the latest version according to system rules**. Handle conflicts and ensure versions carry trustworthy meaning. Without reliable versions or timestamps, "latest" cannot be inferred from accidental record order.

## 21. End-of-Lesson Summary Checklist

~~~text
[ ] I know whether I am asking about same reference, same entity, or same value.
[ ] I do not use "is" to check whether two strings/numbers have equal values.
[ ] I understand reference assignment differs from copying.
[ ] I know shallow copy can still share child objects.
[ ] I state equality criteria appropriate to each data type.
[ ] I distinguish entity ID from state, version, and display name.
[ ] I check reflexivity, symmetry, and transitivity when grouping.
[ ] I have clear rules for floats, NaN, Unicode, NULL, and missing data.
[ ] If using dict/set, equality and hash are consistent and stable.
[ ] I do not use Python's id() as a persistent storage ID.
[ ] I do not assume serialization preserves reference identity.
[ ] I distinguish course_id, enrollment_id, event_id, and idempotency keys.
[ ] I have a version-control mechanism when updating shared data.
[ ] I use identifiers to specify resources, yet still check permissions.
[ ] I weigh the costs of value comparison, hashing, copying, and DB queries.
~~~

**Conclusion:** **Identity** answers *"Is this the exact same object/entity?"*, whereas **value equality** answers *"Are two values equivalent under a defined rule?"*. Two objects can share values while having different identities; an entity can retain identity across many value changes; and reference identity in RAM cannot replace persistent IDs across networks or databases.

Properly separating these layers is the foundation of **reliable data models**. It directly impacts algorithmic correctness, comparison and lookup complexity, hash data structures, copying/immutability, versioning, database transactions, idempotency, and permission checks in real systems. The rule to remember is: **define precisely "equal in what sense" before choosing an operator, key, or algorithm to test it.**
