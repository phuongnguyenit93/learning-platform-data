# Sets, Maps, and Contracts for Uniqueness and Ordering

A learning platform must answer seemingly simple questions: "Does this lesson ID already exist?", "Which profile corresponds to each learner ID?", "Which courses has this learner enrolled in?", and "In what order should courses be displayed?" The same list of data requires **different contracts** for **uniqueness**, **lookup**, and **ordering**.

A **set** represents a collection of **non-duplicate** elements under a chosen equality rule. A **map** (or dictionary) represents **key → value** pairs, where **each key has at most one associated value** at a given time. Both reduce search work across many problems. However, **no duplicates** does not mean **ordered**; **unique keys** likewise does not mean **unique values**.

This lesson belongs to the **Data Structures** chapter of computer science fundamentals: moving from mathematical sets and functions, through data structures and algorithms, to API design, databases, integrity, and real bugs under concurrent data processing.

## Learning Objectives

After this lesson, you can:

1. Distinguish **list**, **set**, **multiset**, and **map** by meaning, not merely by syntax.
2. Explain accurately the contracts: **unique elements in a set**, **unique keys in a map**, **repeatable values**, **insertion order**, and **sorted order**.
3. Use `set` and `dict` in Python for membership checks, deduplication, grouping, lookup, and key validation.
4. Understand the roles of **equality**, **hashing**, **hash collisions**, and requirements for keys in hash-based structures.
5. Analyze average complexity, hash table resizing costs, worst cases, and when ordered structures are needed.
6. Translate uniqueness and ordering rules to **JSON**, **SQL**, APIs, and concurrent data designs.
7. Prove an order-preserving deduplication algorithm and design contract-aligned test cases.

## 1. Four Distinct Structure Types: List, Set, Multiset, and Map

Before choosing a data structure, answer: "Can an element appear twice?" and "Does position carry meaning?"

| Structure | What is stored | Duplicates allowed? | Is order part of the contract? | Use when |
| --- | --- | --- | --- | --- |
| **Sequence / list** | Elements by position | Yes | **Yes** for a sequence | Lesson order, event logs, display lists |
| **Set** | Distinct elements | **No**, per equality relation | **No** by set definition | Membership tests, permission sets, unique IDs |
| **Multiset / bag** | Elements with occurrence counts | Yes, **counts carry meaning** | Not necessarily | Frequency stats, occurrence counts |
| **Map / dict** | `key → value` pairs | **Keys unique**, values may repeat | Depends on map type and contract | Profile lookup by ID, counting by code |

Example:

```text
List:     [7, 8, 7]                  three positions, 7 appears twice
Set:      {7, 8}                     two distinct elements
Multiset: {7: 2 times, 8: 1 time}    records frequencies
Map:      {101: "Lan", 102: "Minh"}  each ID maps to one value
```

Do not blindly convert an **enrollment list** into a set if business rules need to know **how many times a learner re-enrolled**. Also do not use a list out of habit when the core operation is checking whether a key has appeared.

### 1.1. Data Structures and Data Contracts

A **contract** states explicitly what must always hold. For example:

- Course codes must be **unique across the entire system**.
- Each learner ID always maps to **at most one active profile**.
- A learner has **at most one active enrollment per course**.
- Lesson lists must render in **ascending `thu_tu`**, not an arbitrary order.

Contracts are **business rules**, while `set`, `dict`, SQL tables, or indices are **implementation tools**. A data structure enforces only the rules it defines itself.

## 2. Mathematical Sets: Membership and Uniqueness

A set `A` consists of distinct elements; `x∈A` means "`x` belongs to `A`." Listing order and repeating an element do not alter the set:

$$
\{1,2,1\}=\{2,1\}=\{1,2\}.
$$

Two sets are equal when they contain **the exact same elements**:

$$
A=B
\quad\Longleftrightarrow\quad
\forall x,\ (x\in A\Leftrightarrow x\in B).
$$

Common operations:

| Operation | Notation | Meaning |
| --- | --- | --- |
| Union | `A∪B` | In `A` or `B` |
| Intersection | `A∩B` | In both `A` and `B` |
| Difference | `A\setminus B` | In `A` but not in `B` |
| Symmetric difference | `A△B` | In exactly one of the two sets |
| Subset | `A⊆B` | Every element of `A` is in `B` |

Example with required and completed lesson IDs:

```text
required = {71, 72, 73}
done     = {71, 73, 90}

required ∩ done = {71, 73}      completed and required lessons
required \ done = {72}          missing lessons
done \ required = {90}          completed outside required list
```

A set's **uniqueness contract** answers only "is it a member?" It **stores neither why it appeared**, **nor how many times it appeared**, **nor a first/last position by set definition**.

## 3. Maps as Sets of Pairs with Unique Keys

Mathematically, a finite map can be viewed as a set of `(k,v)` pairs where **no two distinct pairs share a key with different values**.

Given key set `K` and value domain `V`, a partial map `M` can be written:

$$
M:K\rightharpoonup V.
$$

The harpoon arrow indicates that **not every key in `K` must have a value assigned**. Once a key appears in the map, it associates with **exactly one value**.

Example:

```text
M = {
  101 -> "Lan",
  102 -> "Minh",
  103 -> "Lan"
}
```

The map has **three unique keys** (`101, 102, 103`), yet two keys share the **same value** `"Lan"`. This is completely valid.

### 3.1. Unique Keys Do Not Imply Unique Values

| Condition | Guaranteed by a standard map? |
| --- | --- |
| Each key has at most one currently bound value | **Yes** |
| Two distinct keys cannot share the same value | **No** |
| Every value must be used by some key | **No** |
| Keys are always emitted in ascending order | **No** |
| Map contains every valid key that could exist | **No** |

If a problem requires **every value to be unique too**, it demands an **injective** map over stored keys. That is an **additional constraint**, not inherent to every map.

For example, "each learner ID has one display name" does not mean "each display name belongs to only one learner." Using display names as keys instead of IDs easily loses data when two learners share a name.

### 3.2. A Map Is Not Necessarily a Total Function

In a system with `K={101,102,103,104}`, a map holding only the first three IDs has no entry for ID `104`. Therefore, distinguish:

- **Key absent:** no pair exists for `104`.
- **Key present, value is null/None:** a pair exists whose value is explicitly missing/unknown per contract.
- **Key present, empty value:** a pair exists with an empty string, empty set, or empty list depending on type.

These three states can lead to different business logic.

### 3.3. One Key Can Point to a Collection of Values

A standard map requires **one value per key**, yet **that value can be a set or list**:

```text
course_to_learners = {
  7 -> {101, 102},
  8 -> {101}
}
```

This represents a **one-to-many** mapping from course to learner set in memory. It does not violate the map contract: keys `7` and `8` each still bind to **one set value**.

## 4. "Order" Has at Least Three Meanings to Distinguish

In data design, saying "an ordered structure" is not specific enough. Typically distinguish:

1. **Sequence positional order:** first, second, third element positions carry meaning.
2. **Insertion order:** iterating elements/keys in the order they were first inserted into the structure.
3. **Sorted order:** iterating by comparison rules such as ascending ID, collated name, or descending timestamp.

The latter two **are not the same**:

```text
Key insertion order: 30, 10, 20
Ascending sort order: 10, 20, 30
```

### 4.1. Contracts of Python Structures

| Structure | Uniqueness | Observed / iteration order |
| --- | --- | --- |
| `list` | Does not deduplicate | **Preserves positional order** |
| `tuple` | Does not deduplicate | **Preserves positional order** |
| `set` | Unique by equality/hash | **Guarantees neither insertion nor sorted order** |
| `dict` (Python 3.7+) | Unique keys | **Preserves key insertion order** on iteration |
| `sorted(...)` | Does not deduplicate | Returns list **by sorted key** |

In modern Python, **`dict` preserving insertion order** is a language guarantee (since Python 3.7). Reassigning an **existing key** **does not move** its iteration position to the end. Deleting a key and re-inserting it places it at the end of insertion order.

In contrast, `set` promises no order; never rely on `print(my_set)` output order as business order, even if one run happens to look sorted.

### 4.2. When Both Uniqueness and Insertion Order Are Needed

One way to keep the **first appearance** of each element is maintaining an **output list** and a **seen set**. For values usable as dict keys, Python can also use:

```python
ids = [30, 10, 30, 20, 10]

giu_lan_dau = list(dict.fromkeys(ids))
print(giu_lan_dau)  # [30, 10, 20]

sap_xep_tang = sorted(set(ids))
print(sap_xep_tang)  # [10, 20, 30]
```

These two results differ because they serve **two different contracts**. Do not sort a lesson list if the requirement is preserving **author-defined order**, nor rely on insertion order when the UI requires **sorting by publication date**.

### 4.3. Ordering Must Be Defined by Business Attributes

If a lesson has `thu_tu`, a course has `published_at`, and a user has `ten_hien_thi`, pick the right display rule:

- `ORDER BY thu_tu ASC`: content-defined lesson sequence.
- `ORDER BY published_at DESC, id DESC`: newest first, with ID tie-breaker on equal timestamps.
- Sorting by name: also requires specifying **collation rules**, case sensitivity, Vietnamese diacritics, and locale.

Insertion order in a `dict` or list **does not replace** business sorting criteria when data arrives from multiple sources or across runs.

## 5. Equality and Hashing Decide What "Duplicate" Means

In **hash sets/hash maps**, determining whether an element or key already exists usually relies on:

1. A **hash function** converting a key into a hash value to locate storage regions.
2. An **equality check** deciding whether two keys are truly the **same key**.

Core Python contract:

> If `a == b` and both are used as keys/hashable, then `hash(a) == hash(b)` must hold.

The converse **is not required**: `hash(a) == hash(b)` **does not imply** `a == b`. Two distinct keys can have a *hash collision*; the hash table still compares equality to tell them apart.

### 5.1. Not Every Value Can Be Used Directly as a Key

```python
ok = {(101, 7), (101, 8)}  # Tuples of hashable integers.

# List values are mutable and therefore unhashable:
# khong_duoc = {[101, 7]}
# TypeError: unhashable type: 'list'

# A tuple containing a list is still unhashable:
# khong_duoc = {([101], 7)}
```

In Python, `str`, `int`, and tuples of hashable components generally work as keys; `list`, `dict`, and `set` generally cannot be used directly as keys. `frozenset` works if its components are hashable.

A custom object may or may not be hashable depending on how `__eq__` and `__hash__` are defined. **Value immutability is an important design condition, though not a complete description of all hash rules in every Python class.**

### 5.2. Equality Equivalence Can Surprise You

In Python, the following values compare equal:

```python
print(True == 1)   # True
print(1 == 1.0)    # True

s = {1, True, 1.0}
print(len(s))      # 1
```

If business logic must **distinguish data types**—such as numeric ID `1` vs. boolean flag `True`—design keys with **type tags** or validate/normalize inputs before inserting:

```python
keys = {("course", 1), ("feature_flag", True)}
print(len(keys))  # 2
```

Conversely, for IDs restricted to **non-negative integers**, check types at the application boundary instead of letting `True` slip past an `int` check because Python makes `bool` a subclass of `int`.

### 5.3. Keys Based on Mutable Objects Are Dangerous

If a key's hash or equality changes **after being placed into a set/dict**, the structure may fail to look it up properly. Therefore:

- Prefer keys **stable in value**, such as immutable IDs or tuples of immutable identifying fields.
- Never include mutable attributes (display name, enrollment status) in keys if mutating them changes key identity.
- If a key must change, it is usually safer to **remove the old binding and insert the new binding** per contract.

## 6. Set Operations in Python

### 6.1. Creation, Lookup, Insertion, and Deletion

```python
required = {71, 72, 73}
done = {71, 73, 90}

print(71 in required)      # True
print(75 in required)      # False

required.add(72)           # Already present: set does not add a second copy.
print(len(required))       # 3

required.add(74)
print(74 in required)      # True

required.discard(999)      # No error if absent.
# required.remove(999)     # KeyError if element does not exist.
```

Here `add` is **idempotent** on set contents: inserting the same value repeatedly does not increase element count. However, that **does not mean** every operation using a set in a system is idempotent; if it also writes logs, sends notifications, or mutates other state, those side effects may still fire repeatedly.

### 6.2. Sets for Tracking Learning Progress

```python
required = {71, 72, 73}
done = {71, 73, 90}

missing = required - done
completed_required = required & done
extra = done - required

print(sorted(missing))             # [72]
print(sorted(completed_required))  # [71, 73]
print(sorted(extra))               # [90]

print(required <= done)  # False: not all required lessons completed yet.
```

`required <= done` checks **subset inclusion**. This is much clearer than counting "how many lessons completed" and assuming "all completed," because equal counts do not mean the **matching IDs** align.

### 6.3. Sets Do Not Store Occurrence Counts

```python
events = [7, 8, 7, 7, 8]

print(len(events))       # 5 events
print(len(set(events)))  # 2 distinct values
```

If the goal is "how many **events**," calling `len(set(events))` is wrong. It only returns the count of **distinct** values.

## 7. Maps in Python: Insert, Lookup, Update, and Missing Keys

### 7.1. Basic `dict` Operations

```python
student_names: dict[int, str] = {
    101: "Lan",
    102: "Minh",
}

student_names[103] = "Lan"      # Duplicate values are valid.
student_names[101] = "Lan Anh"  # Overwrites value for existing key.

print(student_names[101])       # Lan Anh
print(101 in student_names)     # True: checks KEYS.
print("Lan" in student_names)   # False: does not check values.
print(len(student_names))       # 3 keys.
print(list(student_names))      # [101, 102, 103] in insertion order.
```

The `in` operator on a dict checks **keys**, not values. To check values, one can inspect `student_names.values()`, though value lookup does not share the same complexity or contract as key lookup.

### 7.2. Duplicate Key Assignment: Overwrite Rather Than Second Record

```python
data = {"A": 1}
data["A"] = 2

print(data)       # {'A': 2}
print(len(data))  # 1
```

This behavior is right if the requirement is **updating the current value**. Yet if importing a course catalog where **duplicate IDs are forbidden**, direct assignment **silently erases traces of the earlier record**.

Hence a "unique ID" contract must choose among:

- **Reject:** raise an error when the ID already exists.
- **Replace:** newer record replaces earlier record.
- **Merge:** combine by rule, e.g., summing quantities or merging attribute sets.
- **Keep first:** retain the first record and ignore subsequent ones.

These are four **different** policies, none automatically implied by using `dict`.

### 7.3. Missing Keys vs. `None` Values

`dict.get(key)` returns `None` when a key is absent if no default is passed. Yet a key might **legitimately store `None`**:

```python
profiles: dict[int, str | None] = {
    101: None,
    102: "Studying algorithms",
}

print(profiles.get(101))  # None: key EXISTS.
print(profiles.get(999))  # None: key DOES NOT EXIST.

print(101 in profiles)    # True
print(999 in profiles)    # False
```

To distinguish both cases, use `key in mapping` or a dedicated **sentinel**:

```python
missing = object()
value = profiles.get(999, missing)

if value is missing:
    print("Key not found")
elif value is None:
    print("Key exists but has no profile yet")
else:
    print(value)
```

**Never** use `if not mapping.get(key):` to decide whether a key exists: empty strings, `0`, `False`, and `None` can all be **valid values** that evaluate false in Boolean checks.

## 8. Deduplicating While Preserving First-Seen Order

**Problem:** given a list of potentially repeated IDs, build a duplicate-free list retaining **first-appearance order**.

```text
Input:  [8, 7, 8, 9, 7, 10]
Output: [8, 7, 9, 10]
```

### 8.1. Algorithm Using a List and Set

```python
def unique_in_first_seen_order(values: list[int]) -> list[int]:
    seen: set[int] = set()
    result: list[int] = []

    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)

    return result


print(unique_in_first_seen_order([8, 7, 8, 9, 7, 10]))
# [8, 7, 9, 10]

print(unique_in_first_seen_order([]))        # []
print(unique_in_first_seen_order([5, 5, 5])) # [5]
```

`seen` handles **fast lookup**, while `result` preserves **positional order**. Returning `list(seen)` instead of `result` **loses the first-seen order guarantee**.

### 8.2. Trace Table

| Read # | `value` | Already in `seen`? | `result` after read |
| ---: | ---: | --- | --- |
| 1 | 8 | No | `[8]` |
| 2 | 7 | No | `[8,7]` |
| 3 | 8 | Yes | `[8,7]` |
| 4 | 9 | No | `[8,7,9]` |
| 5 | 7 | Yes | `[8,7,9]` |
| 6 | 10 | No | `[8,7,9,10]` |

### 8.3. Proof via Invariant

After processing the first `i` elements:

1. `seen` holds the **exact set of distinct values** appearing in that prefix.
2. `result` holds each such value **exactly once**, in **first-appearance order**.

**Initialization:** before reading any element, both are empty, so the invariant holds.

**Maintenance:** if `value` is already in `seen`, skip it, keeping both the set and first-seen order unchanged. If absent, add it to `seen` and append it to `result`, valid because this is its **first** appearance.

**Termination:** after reading the entire list, the invariant guarantees `result` matches the specification.

With a hash set having constant-cost hashing and average lookup, expected time under appropriate hash assumptions is **`O(n)`**, with auxiliary memory **`O(u)`** for `u` distinct values, `u≤n`. This **is not a worst-case `O(n)` guarantee** under adversarial hash collisions.

### 8.4. What If Elements Are Unhashable?

If the list holds lists or dicts, they cannot go straight into a `set`. Options include:

- Choosing a **hashable identifying key**, such as `record["id"]`, if that defines uniqueness.
- Transforming into a stable canonical representation before lookup, if the transform preserves semantics.
- Using linear pairwise comparisons for small datasets lacking suitable hashable keys; this can cost **`O(n²)`**.

Avoid arbitrarily stringifying complex objects if distinct objects can produce identical strings or one object can serialize to different strings.

## 9. Building a Map Index Without Swallowing Duplicate IDs

**Problem:** a collection of course records should have unique `id`s. We need lookup by ID, yet input might contain two records with the same ID due to an integration bug.

### 9.1. Record Definition

```python
from dataclasses import dataclass
from collections.abc import Iterable


@dataclass(frozen=True)
class Course:
    id: int
    title: str


def index_courses(rows: Iterable[Course]) -> dict[int, Course]:
    result: dict[int, Course] = {}

    for course in rows:
        if type(course.id) is not int or course.id <= 0:
            raise ValueError("Course ID must be a positive integer")
        if course.id in result:
            raise ValueError(f"Duplicate course code: {course.id}")
        result[course.id] = course

    return result


catalog = index_courses([
    Course(7, "CS Fundamentals"),
    Course(8, "Data Structures"),
])
print(catalog[7].title)  # CS Fundamentals
```

The check `if course.id in result` enforces the **reject-duplicates policy**, while `result[course.id] = course` builds the lookup index.

If instead writing:

```python
catalog = {course.id: course for course in rows}
```

on a `rows` containing duplicate IDs, the later record silently **replaces** the earlier one. Dict comprehension syntax is concise yet **fails to implement a contract requiring an error on duplicates**.

### 9.2. When Is "Keep the Later Record" Actually Right?

If data represents **state updates over time**, a "keep latest" policy may be valid. However, define **latest by which timestamp or version field**, rather than relying solely on packet arrival order.

Consider two events:

```text
version=12, status="ACTIVE"
version=11, status="PENDING"
```

If version 11 arrives **after** version 12, overwriting by arrival order **regresses** the state. In such cases compare versions and retain the record with the **higher version** per a specified rule.

## 10. One-to-Many and Many-to-Many Mappings

In a learning platform:

- One course can contain **many lessons**.
- One learner can enroll in **many courses**.
- One course can have **many learners**.

A `key → scalar` map cannot hold **multiple values per key**. Use `dict[int, list[int]]` or `dict[int, set[int]]` according to the contract.

### 10.1. Grouping While Preserving Lesson Order

```python
lessons = [
    (7, 72),
    (7, 71),
    (8, 81),
    (7, 73),
]

by_course: dict[int, list[int]] = {}
for course_id, lesson_id in lessons:
    by_course.setdefault(course_id, []).append(lesson_id)

print(by_course[7])  # [72, 71, 73] in input source order.
```

Each inner list **preserves order and allows duplicates**. If the desired order is lesson `thu_tu`, **sort by that attribute** or feed pre-ordered input; never assume ingestion order equals teaching order.

### 10.2. Grouping When Only Unique Membership Is Needed

```python
enrollments = [
    (101, 7),
    (101, 8),
    (101, 7),
    (102, 8),
]

courses_by_student: dict[int, set[int]] = {}
students_by_course: dict[int, set[int]] = {}

for student_id, course_id in enrollments:
    courses_by_student.setdefault(student_id, set()).add(course_id)
    students_by_course.setdefault(course_id, set()).add(student_id)

print(courses_by_student[101] == {7, 8})  # True
print(students_by_course[8] == {101, 102})  # True
```

Here `(101,7)` appears twice in the source yet is stored **once as membership**. If the domain treats each record as a **meaningful separate enrollment event**, this representation **loses information**.

### 10.3. A Junction Table Is Still Needed When Relationships Have Attributes

If an enrollment carries `ngay_dang_ky`, `trang_thai`, `diem`, or `dot_hoc`, storing only `student_id → set(course_id)` is insufficient. Design:

```text
DangKy(
    student_id,
    course_id,
    term_id,
    status,
    enrolled_at
)
```

The uniqueness key might then be `(student_id, course_id, term_id)` **if** each learner may enroll at most once per term. No single uniqueness rule fits all systems, especially when re-enrollment history must be kept.

## 11. Ordering Contracts When Exchanging JSON and Querying SQL

An ordered structure in **Python memory** does not mean that order automatically persists across every **system boundary**.

### 11.1. JSON: Arrays Are Ordered, Objects Are Named-Field Maps

JSON provides two useful forms:

```json
{
  "courseId": 7,
  "title": "CS Fundamentals",
  "lessonIds": [72, 71, 73]
}
```

- `lessonIds` is an **array**: element order carries meaning in JSON representation.
- The outer object contains **named members**; semantically in JSON, business logic should not depend on the **appearance order of field names**.
- Field names in a JSON object **should be unique**; duplicate keys are handled inconsistently by parsers (first wins, last wins, or error), causing interoperability bugs.
- JSON object keys are **strings**, not automatically preserving integer key types from Python dicts. To exchange maps with complex keys, specify an array of key–value record objects.

Example **never to emit**:

```json
{
  "courseId": 7,
  "courseId": 8
}
```

This is not a valid way to represent "a course with two IDs." Duplicate field names may overwrite or be rejected depending on the parser; model data properly, e.g., an **array of IDs** when multiple exist.

### 11.2. SQL: Table Rows Have No Implicit Default Order

In relational databases, a table holds rows, yet **query result order is not guaranteed without `ORDER BY`**:

```sql
SELECT id, title
FROM course
ORDER BY published_at DESC, id DESC;
```

If several courses share `published_at`, adding `id` as a tie-breaker yields **deterministic** order when `id` is unique. This matters for pagination, caching, exports, and testing.

### 11.3. SQL Can Retain Duplicate Rows

SQL generally uses **multiset (*bag*) semantics** for query results:

```sql
SELECT course_id
FROM enrollment;
```

If multiple learners take the same course, `course_id` repeats. To obtain the set of **distinct course IDs**:

```sql
SELECT DISTINCT course_id
FROM enrollment
ORDER BY course_id;
```

`DISTINCT` applies to selected result columns. It does not replace **`UNIQUE`/primary key** constraints on underlying tables to prevent invalid duplicate association rows.

### 11.4. Uniqueness Constraints in the Database

Example enrollment schema:

```sql
CREATE TABLE learner (
    id BIGINT PRIMARY KEY
);

CREATE TABLE course (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollment (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    PRIMARY KEY (learner_id, course_id),
    FOREIGN KEY (learner_id) REFERENCES learner(id),
    FOREIGN KEY (course_id) REFERENCES course(id)
);
```

`PRIMARY KEY (learner_id, course_id)` ensures **only one row per pair**, while foreign keys ensure referenced IDs exist. If multiple historical enrollments are allowed, the primary key must change according to the **definition of one enrollment**.

For nullable columns, the meaning of "unique" also depends on DBMS rules. Avoid assuming all DBMSs treat multiple `NULL` values identically in `UNIQUE` constraints.

## 12. Performance: Why Are Sets and Maps Usually Fast for Lookups?

A common implementation of sets and maps is the **hash table**. From a key's hash, the structure locates storage slots and resolves collisions when distinct keys share hashes or map to the same bucket.

Assuming a **well-distributed hash function**, managed load factor, and constant-cost key hashing/comparison:

| Operation | List | Hash set | Hash dict/map |
| --- | --- | --- | --- |
| Check item/key existence | `O(n)` linear | `O(1)` average/expected | `O(1)` average/expected by key |
| Add item/key | `O(1)` amortized appending to dynamic list | `O(1)` average, may resize | `O(1)` average, may resize |
| Delete by value/key | `O(n)` to find/shift in many cases | `O(1)` average | `O(1)` average |
| Iterate all `n` items | `O(n)` | `O(n)` | `O(n)` |
| Get item at position `i` | `O(1)` | No positional index in set contract | No arithmetic positional index like list |
| Output sorted data | Usually `O(n log n)` when sorting | Usually `O(n log n)` when sorting | Usually `O(n log n)` when sorting keys |

**Never read `O(1)` as guaranteeing every lookup takes one operation.** Hash tables can collide, resize storage, and spend time hashing key objects. Adversarial cases can push lookup/insertion cost up to `O(n)`.

### 12.1. "Average," "Amortized," and "Worst-Case" Mean Different Things

- **Average/expected for hash tables** depends on hash behavior, key distribution, and analytical assumptions.
- **Amortized** considers **total cost across a sequence of operations**, e.g., when a hash table occasionally grows capacity.
- **Worst-case per operation** can still be high due to collisions or resizing.

Thus "dict lookup is `O(1)`" should be understood **within typical models and conditions**, not as an absolute fixed-latency promise. If inputs come from untrusted actors, account for **hash-flooding collision attacks** and runtime mitigations.

### 12.2. When Range or Ordered Queries Are Needed

Hash maps excel at **exact-key** lookup, but lack natural support for:

- "List all keys in range `[100,200]`."
- "Get the smallest current key."
- "Iterate keys in sorted order without re-sorting."

A **balanced search tree** supports `O(log n)` worst-case key lookup/insert/delete and `O(n)` ordered traversal, depending on model and implementation. DBMSs commonly use **B-tree/B+tree** indices to support both key lookup and range scans.

Standard Python `dict` preserves **insertion order**, yet **provides no built-in general `O(log n)` sorted map**. If frequent sorted access and updates are needed, pick an appropriate structure/library rather than calling `sorted(mapping)` before every operation without counting its cost.

### 12.3. Memory Cost Is Also a Design Contract

Hash sets/maps must store lookup tables, spare buckets/slots, and key data; they usually consume **more auxiliary memory than a plain list** of the same items. In return, membership/key lookup is faster in many workloads.

A system serving millions of IDs should measure **peak memory**, **key/value size distribution**, **resize latency**, and **lookup patterns**, not just Big-O.

## 13. In-Memory Uniqueness Differs from Concurrent Write Uniqueness

A `set` in one process prevents **duplicate values inside that single set**. Yet it **does not synchronize** across other processes, servers, or databases.

### 13.1. Race Condition During Course Enrollment

Two HTTP requests simultaneously receive enrollment `(learner_id=101, course_id=7)`:

```text
Request A: SELECT -> pair (101,7) not found.
Request B: SELECT -> pair (101,7) not found.
Request A: INSERT (101,7).
Request B: INSERT (101,7).
```

Checking only `if key not in local_seen` makes results depend on **instances and stale copies**. Software can create duplicate rows if the storage layer lacks proper constraints.

A `PRIMARY KEY` or `UNIQUE` constraint on the business key forces the database to **reject duplicate records**, even under concurrent execution. The application must handle conflicts: report "already exists," return an equivalent idempotent retry result, or ask the user to confirm if two actions carry different intent.

### 13.2. Idempotency Depends on Operation Semantics

- "Ensure learner is in the course membership set" can be designed **idempotently**: repeating the request does not add another membership.
- "Record a new payment" must never treat similar payloads as the same transaction without a **transaction identifier**.
- "Increment view count" may need to **count every event**, not deduplicate similar-looking events with a set.

Therefore define the **unit of uniqueness**: user, user–course pair, `event_id`, payment session, or time window.

### 13.3. Idempotency Keys Have Scope and Expiration

APIs often accept an `Idempotency-Key` or equivalent identifier to prevent duplicate execution on retries. However, "same key" is only meaningful after specifying:

- Which **user/tenant** it belongs to?
- Which **operation type** it covers?
- How long the key and cached response are retained?
- If the same key arrives with a **different payload**, should the system error or how should it respond?

An in-app cache map alone cannot enforce system-wide uniqueness unless operations and checks coordinate with durable storage writes.

## 14. Data Normalization: What Counts as the Same Key?

Even with the right `set` or `dict`, results go wrong if **equality semantics** do not match domain definitions.

### 14.1. Whitespace and Case Sensitivity

Two strings:

```text
"CS101"
" cs101 "
```

may count as the **same course code** if the system specifies **case-insensitive codes with outer whitespace trimmed**. Yet in domains where case **carries meaning**, never blindly lowercase every key.

Illustrative policy:

```python
def normalize_course_code(code: str) -> str:
    if not isinstance(code, str):
        raise TypeError("Course code must be a string")
    normalized = code.strip().casefold()
    if not normalized:
        raise ValueError("Course code cannot be empty")
    return normalized


print(normalize_course_code(" CS101 "))  # cs101
print(normalize_course_code("cs101"))    # cs101
```

This is valid **only when the contract defines it so**. Never apply this rule by default to arbitrary identifiers, passwords, tokens, or external system IDs.

### 14.2. Unicode and Visually Identical Values

Two strings can look identical yet be encoded as **different code point sequences**, such as accented characters in precomposed vs. decomposed forms. Some domains need Unicode normalization such as NFC before comparison; others must preserve exact original bytes or identifiers.

Normalization must be driven by **specifications and interoperability**, not the assumption "if it looks alike to users, it must be the same key."

### 14.3. Numeric or String Identifiers?

If `"0012"` has different business meaning from `"12"`, converting both to integer `12` **destroys the distinction**. When codes have leading zeros or special characters, keep **string types** and apply appropriate normalization rules.

Similarly, since JSON object keys are strings, using integer key `1` in a Python dict and serializing to JSON object fields may not preserve full **key-type semantics** across systems.

## 15. Contract Testing Instead of Testing Just One Happy Path

### 15.1. Set Contract

For a set `S`:

1. After `S.add(x)`, `x in S` must hold.
2. Adding `x` again (per the structure's equality) **does not increase size**.
3. Insertion order must not be inferred from iterating `S`.

### 15.2. Map Contract

For a map `M`:

1. Each key has at most one bound value.
2. Assigning a new value to an existing key **replaces** the old value under the `dict` contract.
3. Two distinct keys **may** map to the same value.
4. `M.get(k) is None` is **insufficient** to conclude `k` is absent.
5. Python 3.7+ `dict` iteration order is insertion order, **not** ascending key order.

### 15.3. Small Yet Edge-Focused Test Cases

| Input | What to verify |
| --- | --- |
| `[]` | Empty result, no out-of-bounds access |
| `[7]` | Single element |
| `[7,7,7]` | Set has size 1, multiset still records count 3 |
| `[30,10,30,20]` | Order-preserving deduplication returns `[30,10,20]` |
| Map with keys `1` and `True` | Treated as same key in Python unless type-normalized |
| Map containing `101: None` | Distinguish key with value `None` from missing key |
| Two records with same ID, different data | Per policy, raise error, overwrite, or resolve conflict cleanly |
| Inserted in `[30,10,20]` order | Do not confuse insertion order with sorted order |
| Same enrollment submitted twice concurrently | Storage-layer uniqueness constraint still holds |

### 15.4. Automated Checks

```python
def check_unique_stable():
    cases = [
        ([], []),
        ([7], [7]),
        ([7, 7, 7], [7]),
        ([30, 10, 30, 20], [30, 10, 20]),
    ]

    for values, expected in cases:
        actual = unique_in_first_seen_order(values)
        assert actual == expected
        assert len(actual) == len(set(actual))
        assert set(actual) == set(values)


# Call after unique_in_first_seen_order is defined.
```

These checks catch implementation bugs, though a finite test suite **does not replace** an invariant proof across **all valid inputs**.

## 16. Choosing Structures by Required Operations

Instead of asking "is set or map better?", start from **the contract and operation types**:

| Need | Structure to consider | Questions to clarify |
| --- | --- | --- |
| Check if ID already exists | Set | Unique by which ID, over what scope? |
| Look up profile by ID | Map `ID → Record` | On duplicate ID, error or update? |
| Keep lesson order allowing duplicate IDs | List | Are duplicates actually valid? |
| Deduplicate while keeping first appearance | List + set, or insertion-ordered dict | Are equality rules clear? |
| Count occurrences | Multiset / `Counter` or `key → count` map | Does every occurrence count? |
| Group multiple values per key | Map `key → list/set` | Does the inner collection need order and duplicates? |
| Iterate all keys in ascending order | Ordered structure or sort keys on export | Update frequency vs. read frequency? |
| Search by key range | Ordered index / tree | Are worst-case latency guarantees needed? |
| Enforce unique ID pairs across machines | `UNIQUE`/`PRIMARY KEY` in storage layer | How are transactions and retries handled? |
| Export ordered API payload | JSON array with specified order | Sorted by which column, how are ties broken? |

### Decision Flow

```mermaid
flowchart TD
    A["Identify the meaning of each record"] --> B{"Must occurrence counts be kept?"}
    B -- "Yes" --> C["List / multiset / event log"]
    B -- "No" --> D{"Need lookup by key?"}
    D -- "No" --> E["Set for membership"]
    D -- "Yes" --> F["Map: key -> value"]
    C --> G{"Is order required?"}
    E --> G
    F --> G
    G -- "Yes" --> H["Specify insertion / positional / sorted order"]
    G -- "No" --> I["Do not rely on accidental observed order"]
    H --> J["Storage constraints, testing, and concurrency"]
    I --> J
```

This diagram is a **decision framework**: in practice, a system often uses **multiple structures simultaneously** for different views—for instance, a database as the source of truth, a map as an in-memory index, a set for membership checks, and a list to build an ordered response.

## 17. Practice Exercises with Suggested Answers

### Exercise 1 — Distinguishing List and Set

Given `values=[4,2,4,3,2]`, write the set of distinct values and the list deduplicated in first-appearance order. Do both results share the same contract?

**Answer:** Distinct set is `{2,3,4}`; first-seen list is `[4,2,3]`. By membership they are equivalent, yet **the list is ordered**, whereas the set carries no ordering contract.

### Exercise 2 — Unique Keys, Repeated Values

How many keys and how many distinct values does `{101:"Lan",102:"Minh",103:"Lan"}` have? Does it violate map rules?

**Answer:** 3 keys; 2 distinct values. No violation, because a map requires only **unique keys**, not unique values.

### Exercise 3 — Set Operations

Given `required={1,2,3,4}` and `done={1,3,5}`, compute the missing lessons, completed lessons not required, and whether all required lessons are finished.

**Answer:** Missing `{2,4}`, extra `{5}`; `required <= done` is `False`.

### Exercise 4 — Maps and `None`

Given `profiles={101:None,102:"I love algorithms"}`, write a condition distinguishing `101` from `999` even though `profiles.get(...)` returns `None` for both.

**Answer:** Use `101 in profiles` (True), `999 in profiles` (False), or `.get` with a dedicated sentinel.

### Exercise 5 — Overwriting Duplicate Data

Input list has `Course(7,"A")` then `Course(7,"B")`. Using `catalog[course.id]=course` in a loop, what is the final stored record? If the contract requires each ID appear only once, what must change?

**Answer:** ID 7 receives `"B"`; the code does not create two keys. If **duplicate input records are forbidden**, check `if course.id in catalog: raise ...` before assigning.

### Exercise 6 — Hash and Equality

Why cannot `[101,7]` be added directly to a Python `set`? Do two distinct keys with equal hashes have to be the same key?

**Answer:** Lists are unhashable. Two distinct values **can collide in hash**; the structure uses equality to distinguish them. For stable integer ID pairs, tuple `(101,7)` is a suitable choice.

### Exercise 7 — Insertion Order vs. Sorted Order

Given:

```python
d = {30: "c", 10: "a", 20: "b"}
d[10] = "A"
```

Predict `list(d)` and `sorted(d)` in Python 3.7+.

**Answer:** `list(d)` is `[30,10,20]`; `sorted(d)` is `[10,20,30]`. Updating the value for key 10 does not move key 10 to the end.

### Exercise 8 — N:M and Uniqueness

Input pairs `(101,7),(101,7),(101,8),(102,7)`. If the model only needs the **set of learners per course**, build `course_id → set(learner_id)`. If **every enrollment event** must be preserved, is the set result sufficient?

**Answer:** `{7:{101,102},8:{101}}`. A set discards duplicate `(101,7)` counts, so it is insufficient if both occurrences are valid distinct events.

### Exercise 9 — Counting Properly in SQL

Table `enrollment` has three rows with `course_id` values `7,7,8`. How many rows does `SELECT course_id FROM enrollment` return; how many IDs does `SELECT DISTINCT course_id FROM enrollment` return? How do you request ascending order?

**Answer:** The first query returns 3 rows; `DISTINCT` returns 2 distinct IDs. Add `ORDER BY course_id` to specify ascending order.

### Exercise 10 — Concurrent Validation

Two requests simultaneously check that `(learner_id, course_id)` is absent and both insert rows. Why is an in-process set per instance insufficient? What database constraint is needed?

**Answer:** Local sets are unsynchronized across instances and check-then-insert is non-atomic. A uniqueness constraint like `PRIMARY KEY (learner_id, course_id)` is needed if duplicates are forbidden; the app handles conflict outcomes cleanly.

### Exercise 11 — Complexity Analysis

Compare finding an ID in a list of length `n` against checking membership in a hash set. What conditions must be stated when claiming `O(1)` for a set?

**Answer:** Lists typically scan linearly in `O(n)`, while hash sets have **`O(1)` average/expected** lookup under suitable hash and comparison assumptions. Never claim worst-case `O(1)` unconditionally.

### Exercise 12 — Key Normalization

A system defines course codes as **case-insensitive** with leading/trailing spaces stripped. How many keys should `" CS101 "` and `"cs101"` produce? If another system defines case-sensitive IDs, can the same normalization be reused?

**Answer:** Under the first contract, both normalize to `"cs101"`, yielding **one key**. Do not apply it to the second system, as it would merge two valid distinct IDs.

## 18. Checklist Before Using a Set or Map in a System

1. **Unit of uniqueness:** when are two elements, keys, ID pairs, or events considered duplicates?
2. **Equality relation:** are key types, Unicode normalization, case sensitivity, and whitespace properly specified?
3. **Structure choice:** do you need list, set, multiset, map, or a combination?
4. **Keys vs. values:** did you remember that **map keys are unique while values may repeat**?
5. **Duplicate policy:** on colliding input keys, reject, replace, merge, or keep first?
6. **Missing vs. empty/null:** do you distinguish absent keys from keys holding `None`/null/empty values?
7. **Order:** do you need positional order, first-seen order, insertion order, or sorted order?
8. **System interoperability:** do JSON arrays/objects and SQL `ORDER BY`/`DISTINCT` obey the contract across boundaries?
9. **Multi-valued data:** does `map → set` lose frequency, status, timestamps, or history?
10. **Performance:** did you distinguish average `O(1)` hashing from worst cases, sort times, and memory overhead?
11. **Durability and concurrency:** are `UNIQUE`/`PRIMARY KEY` constraints enforced at the source of truth, not merely in memory?
12. **Verification:** did you test empty inputs, duplicates, distinct keys sharing values, missing keys, unsorted orders, and concurrent updates?

**Remember:** a **set** answers "which elements belong to the collection" and eliminates duplicates per equality; a **map** answers "which value is bound to this key" and keeps **at most one value per key**, while **not forbidding distinct keys from sharing values**. **Uniqueness** and **ordering** are independent contracts: specify what counts as duplicate and whether to keep insertion order or sort by a specific attribute, then enforce them consistently across data structures, algorithms, JSON, SQL, and concurrent updates.
