# Distinguishing Missing Keys from Valid Empty Values

A quiz scoring system stores a mapping `studentId → score`. If querying student `S01` returns `0`, that can be a **valid score**. If no grade has been entered yet, the system might represent that as `None` or `null`. However, if **the key `S01` does not exist at all**, that is a distinct state: perhaps the student is not enrolled, has no record yet, or the data has not been loaded. Conflating these three states causes programs to miscalculate averages, overwrite settings, ignore existing data, or create unintended records.

This lesson belongs to the **Sets and Maps** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** course. Along the learning path of arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, choosing a data structure must be grounded in **invariants, operations, and time/space complexity**. Here, the focus is a key invariant of **maps/dictionaries**: **whether a key is present in the structure must be determined independently of the value stored at that key**.

## 1. Does the Key Exist? Is the Value Empty? Those Are Two Questions

A **map** is a structure storing `key → value` pairs, where each key identifies at most one value under key equality. Mathematically, a map can be seen as a **partial function**:

\[
M : K \rightharpoonup V,
\]

with the set of present keys `dom(M)` (*domain*) being a subset of `K`. A key `k` has two fundamental states:

\[
\operatorname{lookup}(M,k)=
\begin{cases}
\operatorname{Missing}, & k\notin\operatorname{dom}(M),\\
\operatorname{Present}(M[k]), & k\in\operatorname{dom}(M).
\end{cases}
\]

**The value `M[k]` can be `null`, `None`, `0`, `false`, `""`, `[]`, or an empty set**, if the data type and language allow it. None of those values by itself proves that the key is absent.

Observe the logical map:

```text
scores = {
    "An":    0,
    "Bình":  9,
    "Châu":  None
}

Query            Key exists?      Value
------------------------------------------------
"An"             YES              0
"Bình"           YES              9
"Châu"           YES              None
"Dũng"           NO               no value
```

The first three rows are all **present keys** in the map. The last row has no record. If one checks only `if value` or `value != None`, multiple distinct situations are easily merged by mistake.

### 1.1. How Do Sets and Maps Differ Here?

A **set** stores **membership** (*belongs / does not belong*) in a collection; there is no value attached to each element. For a set `S`, the basic question is `k in S`.

A **map** stores **both a key set** and **the value corresponding to each key**. One can regard `keys(M)` as a set, yet `lookup(M,k)` also needs to return the value if the key exists. Confusing `containsKey(k)` with `get(k) != null` loses this exact distinction.

### 1.2. Minimum State Table

| State | `contains(k)` | Stateful lookup result | Example meaning |
| --- | --- | --- | --- |
| Key absent | `false` | `Missing` | Grade record not yet created |
| Key has value `null`/`None` | `true` | `Present(null)` | Record exists, score undetermined |
| Key has value `0` | `true` | `Present(0)` | Graded and scored 0 |
| Key has value `false` | `true` | `Present(false)` | Recorded option Off |
| Key has value `""` | `true` | `Present("")` | Empty string entered |
| Key has empty list `[]` | `true` | `Present([])` | Record exists with no sub-items |

**The data contract determines the meaning of `null`.** It may mean "unknown", "user intentionally cleared the value", "not applicable", or even be disallowed. Yet even when `null` is treated as *domain-empty*, it remains distinct from **the key not being stored at all**.

## 2. Why Truthiness Checks Do Not Replace Presence Checks

Many languages convert values to Boolean inside conditional statements. That is **truthiness**, not **key membership**.

```python
scores = {"An": 0, "Bình": None, "Châu": 8}

if scores.get("An"):
    print("Has score")       # Not printed: 0 is falsy

if scores.get("Bình"):
    print("Has score")       # Not printed: None is falsy

if scores.get("Dũng"):
    print("Has score")       # Not printed: key missing
```

Three branches do not execute, yet they represent **three different states**: a score of 0, a `None` value, and a missing key. Hence:

1. **Presence check**: "Is there a key–value pair stored under key `k`?"
2. **Value check**: "If present, what is the value / is it `None` / is it valid?"
3. **Domain condition check**: "Has the grade been published? Is there enough info to grade?"

A map cannot decide the third question by itself; it needs the application's schema and rules.

In JavaScript, `false`, `0`, `""`, `null`, and `undefined` are all *falsy*. In Python, `None`, `False`, `0`, `""`, `[]`, and `{}` are also *falsy*. **The set of falsy values varies across languages**, but the shared hazard is using a **value's** Boolean truthiness to infer **key existence**.

## 3. Python `dict`: `in`, `get`, and a Private Sentinel

Python `dict` allows `None` as a **valid value**. Separate the operations clearly:

```python
scores = {
    "An": 0,
    "Bình": None,
    "Châu": 8,
}

assert "An" in scores
assert "Bình" in scores
assert "Dũng" not in scores

assert scores["An"] == 0
assert scores["Bình"] is None

assert scores.get("Bình") is None   # Key present
assert scores.get("Dũng") is None   # Key absent
```

`dict.get(k)` returns `None` when the key is not found if no default is specified. Because `None` can also be stored, **the result of `get` alone does not distinguish the two cases**.

### 3.1. Simple Way: Check Membership First

```python
def describe_score(scores: dict, student: str) -> str:
    if student not in scores:
        return "No student key yet"

    score = scores[student]
    if score is None:
        return "Record exists but no score yet"
    return f"Score: {score}"  # Includes score 0

assert describe_score({"An": 0}, "An") == "Score: 0"
```

This is clear in sequential processing. However, in an environment where **multiple threads or agents modify the map concurrently**, `student in scores` and `scores[student]` could observe **two different states** without synchronization. This issue will be analyzed in Section 13.

### 3.2. Unique Sentinel for the Missing-Key Case

If you want a **single lookup**, create a sentinel that cannot be confused with real data:

```python
MISSING = object()

scores = {"An": 0, "Bình": None, "Châu": 8}

value = scores.get("Bình", MISSING)
assert value is None              # Present(None)
assert value is not MISSING

value = scores.get("Dũng", MISSING)
assert value is MISSING          # Missing

value = scores.get("An", MISSING)
assert value == 0                # Present(0)
```

**Use `is`, not `==`, to check the sentinel**: `is` checks identity against that exact unique object. The sentinel must be an object **never used as a valid data value** under the same contract.

Avoid choosing strings like `"__missing__"`, `-1`, `0`, or `None` as sentinels when the application permits storing those values. A private `object()` sentinel works in memory within a single Python process; if data must be **serialized** to JSON or sent over a network, use a result type with an explicit status field rather than trying to pass a sentinel object.

### 3.3. Returning a Stateful Result

```python
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class LookupResult:
    found: bool
    value: Any = None

def lookup(mapping: dict, key: str) -> LookupResult:
    marker = object()
    value = mapping.get(key, marker)
    if value is marker:
        return LookupResult(found=False)
    return LookupResult(found=True, value=value)

assert lookup({"a": None}, "a") == LookupResult(True, None)
assert lookup({"a": None}, "b") == LookupResult(False, None)
```

The two result objects remain distinct due to **`found`**, even though `value` is `None` in both. With stricter static typing, this can be modeled as a **discriminated union**, so the missing-key branch does not carry a `value`.

### 3.4. APIs That Can Mutate the Map

- `scores[k]`: if the key is absent, `dict` normally raises `KeyError`; it **does not auto-insert** the key.
- `scores.get(k, default)`: returns the default when missing without **inserting** the key.
- `scores.setdefault(k, default)`: if the key is missing, **inserts** `k → default` and returns the value; if `k → None` is already present, keeps `None`.
- `collections.defaultdict(factory)[k]`: looking up a missing key via `[]` can **invoke the factory and create the key**; `get(k)` does not trigger the factory that way.
- `del scores[k]`: removes the **key–value pair**; unlike assigning `scores[k] = None`, which **retains the key**.

Choosing a lookup API requires considering **side effects**, not just the return value.

## 4. JavaScript: `Map.has` Differs from `Map.get`

JavaScript `Map` can store `undefined` as a **valid value**, yet `get` also returns `undefined` when a key does not exist.

```javascript
const scores = new Map();
scores.set("An", 0);
scores.set("Bình", null);
scores.set("Châu", undefined);

console.log(scores.get("An"));          // 0
console.log(scores.get("Bình"));        // null
console.log(scores.get("Châu"));        // undefined
console.log(scores.get("Dũng"));        // undefined

console.log(scores.has("Châu"));        // true
console.log(scores.has("Dũng"));        // false
```

**Do not use `map.get(key) === undefined` to assert a key is missing** if the map allows `undefined` values. Use `map.has(key)`, or an API returning a stateful result.

### 4.1. Plain `Object` and Inherited Properties

For a plain object used as a map, one must further distinguish **own properties** from **properties on the prototype chain**:

```javascript
const record = { score: null, passed: false, count: 0 };

console.log(Object.hasOwn(record, "score"));   // true
console.log(Object.hasOwn(record, "missing")); // false
console.log("toString" in record);            // usually true via inheritance
console.log(Object.hasOwn(record, "toString"));// false
```

The `in` operator asks whether a property exists **on the object or its prototype chain**. If we want to check **direct data keys** stored by the application on the object, `Object.hasOwn(obj, key)` is more appropriate. In older JavaScript environments lacking `Object.hasOwn`, `Object.prototype.hasOwnProperty.call(obj, key)` can be used.

With arbitrary external keys, especially keys like `"__proto__"` or `"constructor"`, using a plain object as a dictionary requires attention to **prototype pollution** and property access; `Map` or a prototype-less object like `Object.create(null)` is often easier to control depending on requirements.

### 4.2. Neither `||` Nor `??` Fully Replaces Existence Checks

```javascript
const options = { retries: 0, enabled: false, label: "", owner: null };

console.log(options.retries || 3);        // 3: loses value 0
console.log(options.retries ?? 3);        // 0: preserves 0
console.log(options.enabled || true);    // true: loses value false
console.log(options.enabled ?? true);    // false
console.log(options.owner ?? "default"); // "default": treats null as empty
```

`??` (*nullish coalescing*) applies the default only when the left-hand side is `null` or `undefined`, so it is **better than `||`** for `0`, `false`, and `""`. However, if `null` is a valid value meaning "intentionally cleared", even `??` loses that meaning. When you need to distinguish **missing property** from **present null value**, use `Object.hasOwn(options, "owner")`.

### 4.3. Returning a Stateful Union in TypeScript

```typescript
type Lookup<V> =
  | { found: false }
  | { found: true; value: V };

function lookup<K, V>(map: Map<K, V>, key: K): Lookup<V> {
  if (!map.has(key)) return { found: false };
  return { found: true, value: map.get(key) as V };
}

const config = new Map<string, string | null>();
config.set("theme", null);

const result = lookup(config, "theme");
if (result.found) {
  console.log(result.value); // null: key is present
}
```

This example assumes the map is not modified asynchronously between `has` and `get` within the same sequential code. In programs with state shared across agents, appropriate synchronized/transactional APIs should be applied. The strength of union types is that the compiler forces callers to handle the **missing-key branch** before accessing `value`.

## 5. The Same Problem in Go, Java, C++, and Rust

Different languages offer different APIs, yet the essential questions remain **membership** and **value**.

### 5.1. Go: The `value, ok := map[key]` Syntax

```go
package main

import "fmt"

func main() {
    scores := map[string]int{
        "An": 0,
        "Bình": 9,
    }

    x, exists := scores["An"]
    fmt.Println(x, exists) // 0 true

    y, exists := scores["Dũng"]
    fmt.Println(y, exists) // 0 false
}
```

With `map[string]int`, looking up a missing key returns the **zero value** of `int`, which is `0`. One must use the **two-value form** (*comma-ok*) to distinguish a missing key from `Present(0)`. If the value is a pointer, `nil` can also be a present value in the map, so `ok` remains essential.

Assigning to a `nil map` causes a runtime panic, whereas reading from a `nil map` is valid and returns the zero value with `ok=false`. Do not infer that a map is initialized just because a read did not error.

### 5.2. Java: `containsKey` Alongside `get`

```java
import java.util.HashMap;
import java.util.Map;

class Demo {
    public static void main(String[] args) {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("An", 0);
        scores.put("Bình", null);

        System.out.println(scores.get("Bình"));          // null
        System.out.println(scores.get("Dũng"));          // null
        System.out.println(scores.containsKey("Bình"));  // true
        System.out.println(scores.containsKey("Dũng"));  // false
    }
}
```

`HashMap` allows `null` as a value, so `get(k) == null` is **not** equivalent to `!containsKey(k)`. Other implementations such as `ConcurrentHashMap` **disallow** `null` keys or values; distinguish the **interface rules** from per-implementation constraints.

Note: `computeIfAbsent` in Java treats a key that is **absent or mapped to `null`** as a condition to recompute. If `null` means "a valid result was already cached", using this API may cause the task to be recomputed unexpectedly multiple times.

### 5.3. C++: `find` Differs from `operator[]`

```cpp
#include <cassert>
#include <string>
#include <unordered_map>

int main() {
    std::unordered_map<std::string, int> scores{
        {"An", 0}, {"Binh", 9}
    };

    auto it = scores.find("An");
    assert(it != scores.end());
    assert(it->second == 0);      // Present(0)

    assert(scores.find("Dung") == scores.end());

    // operator[] inserts key Dung with default int 0!
    int value = scores["Dung"];
    assert(value == 0);
    assert(scores.find("Dung") != scores.end());
}
```

`unordered_map::find(k)` checks without **inserting the key**; `at(k)` accesses the value and throws `std::out_of_range` if absent. Conversely, `operator[]` can **create a new element** with a default-initialized value when the key does not exist. This is a dangerous side effect if you only intended to "peek".

In modern C++, `contains(k)` (since C++20 on associative containers) lets you check presence directly. When you need to operate on a found element, an iterator from `find` avoids a second lookup in sequential scenarios.

### 5.4. Rust: `Option` Distinguishes Absent `None` from `Some`

```rust
use std::collections::HashMap;

fn main() {
    let mut scores: HashMap<&str, Option<i32>> = HashMap::new();
    scores.insert("An", Some(0));
    scores.insert("Binh", None);

    assert_eq!(scores.get("An"), Some(&Some(0)));
    assert_eq!(scores.get("Binh"), Some(&None));
    assert_eq!(scores.get("Dung"), None);
}
```

The two layers of `Option` have distinct meanings:

- The **outer** `Option` returned by `get`: `None` means **key absent**.
- The **inner** `Option` stored as the value: `None` means **key present, value not yet set**.

An `Option<Option<T>>` type is not pointless redundancy when the domain genuinely has three states.

## 6. Key-Set Invariants and Update Operations

A map must maintain these invariants:

1. Under the key equality rule, **each key appears at most once**.
2. `contains(k)` is true **if and only if** `k` belongs to the stored key set, independent of value.
3. Assigning `M[k] = v` for a new key **increases the key count by one**; assigning to an existing key **does not increase the key count** (unless the structure has special semantics).
4. Deleting `k` makes `k` absent, distinct from **assigning `k → null`**; deleting a nonexistent key either leaves the map unchanged or returns an error status depending on the API.
5. A default value returned on a missing lookup **is not necessarily inserted into the map**; only operations with an insertion contract change `dom(M)`.

Python example:

```python
status = {}
assert len(status) == 0

status["job-1"] = None
assert len(status) == 1
assert "job-1" in status

status["job-1"] = False
assert len(status) == 1
assert status["job-1"] is False

del status["job-1"]
assert len(status) == 0
assert "job-1" not in status
```

### 6.1. Distinguishing `set`, `insert-if-absent`, and `remove`

| Logical operation | If key is absent | If key has value `null` | If key has a normal value |
| --- | --- | --- | --- |
| `contains(k)` | `false` | `true` | `true` |
| `lookup(k)` | `Missing` | `Present(null)` | `Present(v)` |
| `set(k, x)` | Create `k → x` | Overwrite `null` with `x` | Overwrite `v` with `x` |
| `insert_if_absent(k, x)` | Create `k → x` | **Keep `null`** | Keep `v` |
| `remove(k)` | No element to delete | Delete key | Delete key |

Method names and how success is reported depend on the library. However, a **true `insert-if-absent`** must be based on **key presence**, not on "value differs from `null`".

## 7. Default Values: When Are They Permissible?

A default value can be a **valid business rule**, for example treating the visit count of a page not yet in a counter table as `0`. Still, a default value **does not create key presence**.

```python
visits = {"home": 0}

assert visits.get("home", 0) == 0
assert visits.get("not-found", 0) == 0
assert "home" in visits
assert "not-found" not in visits
```

If a counter uses `count = visits.get(k, 0) + 1`, that design is sensible **because the domain defines an unseen key as equivalent to 0 for increment arithmetic**, not because missing always means 0.

Conversely, in a student grade record, `score=0` is a valid result; `get(student, 0)` makes a student with no record look as if they were graded 0. When computing completion rates, academic statistics, or reports, that confusion has serious consequences.

### 7.1. When Using a Default Still Requires Knowing Its Origin

A configuration object has an optional `timeout_ms`:

```text
Key timeout_ms absent   → inherit timeout from parent config
timeout_ms = 0          → disable timeout (if schema allows)
timeout_ms = null       → user intentionally cleared value (if schema defines)
timeout_ms = 5000       → wait 5 seconds
```

In this design, even `??` can be wrong if it treats `null` as a missing key. The system must clarify **which state triggers fallback** and which state expresses an intentional choice.

### 7.2. Pitfall of Using `get` to Assign a Default

```python
settings = {"retries": 0}

# Wrong when wanting to preserve 0:
retries = settings.get("retries") or 3
assert retries == 3

# Preserves 0, but still cannot distinguish Present(None) from Missing:
retries = settings.get("retries", 3)
assert retries == 0

# To know accurately:
if "retries" not in settings:
    retries = 3
else:
    retries = settings["retries"]
assert retries == 0
```

If input data can be modified by another agent, the check and retrieval should be placed inside appropriate synchronization or use an atomic lookup operation provided by the API.

## 8. JSON and Update APIs: `null` Is Not the Same as an Omitted Property

JSON has a `null` value, but **no `undefined` value**. Compare two payloads:

```json
{"displayName": null}
```

and:

```json
{}
```

In the first case, the property `displayName` **is present** and holds `null`. In the second case, the property **is absent**. Whether the two documents mean the same thing depends entirely on the schema/API.

Example of an application-specific update convention:

| Update payload | Example rule |
| --- | --- |
| `{}` | Keep existing name unchanged |
| `{"displayName":null}` | Intentionally clear display name |
| `{"displayName":""}` | Set name to empty string, if allowed |
| `{"displayName":"An"}` | Set name to "An" |

**This is an illustrative convention, not a universal rule across all APIs.** In particular, **JSON Merge Patch (RFC 7396)** defines `null` in a patch object to **delete a member**. If you genuinely need to store a `null` value rather than delete the property, you must choose a different update mechanism, such as a **JSON Patch** operation with appropriate semantics or an endpoint whose schema clearly distinguishes the behaviors.

In JavaScript, `JSON.stringify({a: undefined})` normally omits property `a`, while `JSON.stringify({a: null})` keeps `"a":null`. Thus serialization can alter **property presence**. Do not use `undefined` as a "JSON value" transferable over the network.

### 8.1. Reading an Update That Can Have Three States

```typescript
type FieldPatch<T> =
  | { kind: "unchanged" }
  | { kind: "set"; value: T }
  | { kind: "clear" };

// "unchanged": no change requested
// "set": set new value
// "clear": clear field according to business rules
```

A result type with **three explicit branches** is usually safer than leaving every system layer to guess the meaning of `null`, especially when a payload passes through forms, APIs, message queues, and databases.

## 9. SQL: No Row and a Row with `NULL` Are Also Different

When moving from in-memory maps to databases, the distinction remains necessary:

```sql
-- Student S01 has a data row, but score is undetermined:
SELECT score FROM grades WHERE student_id = 'S01';
-- Result: one row, score = NULL

-- Student S99 has no data row:
SELECT score FROM grades WHERE student_id = 'S99';
-- Result: no rows
```

**A row containing SQL `NULL` differs from finding no row.** Moreover, SQL's three-valued logic (`TRUE`, `FALSE`, `UNKNOWN`) has its own rules: `score = NULL` is not the right comparison to find `NULL`; normally one must use `score IS NULL`.

```sql
SELECT student_id
FROM grades
WHERE score IS NULL;
```

This query finds **rows that actually exist and have `score IS NULL`**; it cannot automatically list students who have no row at all in the `grades` table. To find students missing grade records, one usually needs to reference the student set and use an appropriate join/exclusion query, such as `NOT EXISTS`.

When an API converts SQL results to dict/JSON, preserve **whether a row exists** instead of returning a generic `score: null` for both cases.

## 10. Cache: Distinguishing Unqueried, Queried-Not-Found, and Present Empty Value

**Caching** makes the problem more complex. We may need to distinguish **three classes of states**:

1. **Cache miss**: not yet queried or entry expired; need to query the data source.
2. **Cache hit with source result "not found"**: queried and known that the source currently has no record, often called a **negative cache**.
3. **Cache hit with result "record found"**: may have a valid `null` value or a concrete value.

```text
                            CACHE
                              │
              ┌───────────────┼──────────────────┐
              ▼               ▼                  ▼
          No entry       Entry NOT_FOUND    Entry FOUND
              │               │                  │
         Query data       No need to query   Value may be
         source           while within TTL   null/0/false
```

If you only store `cache[key] = None` for both "no source data" and "source has value None", they become indistinguishable. If you use `get(key) is None` to test cache hit, even **cache misses** get lumped in, causing the system to repeatedly re-query empty results.

### 10.1. Designing a State-Distinguishing Entry

```python
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class CacheEntry:
    source_found: bool
    value: Any = None

cache = {}

# No entry yet:
assert "user-1" not in cache

# Queried source and confirmed no record exists:
cache["user-1"] = CacheEntry(source_found=False)
assert "user-1" in cache
assert cache["user-1"].source_found is False

# Queried source, record exists, but main data field is None:
cache["user-2"] = CacheEntry(source_found=True, value=None)
assert cache["user-2"].source_found is True
```

Real applications also need **TTL**, cache updates or invalidation when source data changes, and source-error handling policies. Negative caching for too long can prevent a newly created record from **appearing immediately**, even though the source has it; TTL or invalidation must fit the domain.

### 10.2. Using Caches in Data Structure Problems

- **Memoization:** valid results can be `0`, `False`, `""`, or `None`; we must know whether the call has already been computed. Otherwise, the function may recompute repeatedly.
- **BFS/DFS:** `visited` should generally be a **set** storing visited members, rather than a map returning `None` for all vertices, because all we need to know is **visited or not**.
- **Hash tables with failing keys:** a special "not found" entry can be used to reduce fruitless lookups, provided that entry has a state distinct from valid values.

## 11. Practical Problems: Student Scores and Graph Adjacency Lists

### 11.1. Computing Average Score Only from Graded Submissions

Suppose a grade mapping contains:

```python
scores = {
    "s1": 0,       # Graded: 0 points
    "s2": 10,      # Graded: 10 points
    "s3": None,    # Record exists but ungraded
    # s4 has no key at all
}
```

Under an illustrative business rule, only values that are **not `None`** are counted as graded:

```python
graded = [score for score in scores.values() if score is not None]
average = sum(graded) / len(graded) if graded else None
assert average == 5.0
```

**Do not filter with `if score`**, because that drops score `0` as well and wrongly calculates the average as `10.0`. If the domain needs to treat students without records as a separate data category, combine with the **target student set** rather than inferring solely from `scores.values()`.

### 11.2. Adjacency Lists in Graphs

A graph can store `adjacency: vertex → list[neighbors]`:

```python
adjacency = {
    "A": ["B"],
    "B": [],       # B is an existing vertex, but has no outgoing edges
}

assert "B" in adjacency
assert adjacency["B"] == []
assert "C" not in adjacency
```

In a directed graph, `B → []` means vertex `B` **exists in the representation** and has out-degree 0. Meanwhile, lacking key `C` may indicate **a vertex not in the vertex set** or a storage convention that omits vertices without edges; check the representation's specification to know.

Using `adjacency.get(v, [])` during traversal can be **convenient** to avoid errors on vertices without neighbors, yet at the same time it **hides** the difference between "vertex exists with an empty adjacency list" and "vertex was not declared". Input-validation algorithms may need `v in vertices` or `v in adjacency` rather than just defaulting to `[]`.

### 11.3. Permission and Feature Configuration

```python
flags = {"export_enabled": False}

assert "export_enabled" in flags
assert flags["export_enabled"] is False
assert "admin_enabled" not in flags
```

`False` can be **an explicit permission denial**, whereas a missing key might trigger **policy inheritance**. Mixing the two states risks unintentionally granting permissions if the fallback is misconfigured. When handling access rights, specify a safe missing-data policy, preferring **not to grant permissions automatically** unless proven valid.

## 12. Time and Space Costs of the Options

Distinguishing missing keys from empty values **does not require scanning the whole map** if the structure supports appropriate lookups.

| Structure / operation | Presence check | Value retrieval | Notes |
| --- | --- | --- | --- |
| Standard hash map | Expected average `O(1)` | Expected average `O(1)` | Worst case can be larger, depending on collisions and implementation |
| Balanced search tree map | `O(log n)` | `O(log n)` | Can maintain key order, support range queries |
| Unsorted key–value pair array | `O(n)` | `O(n)` when searching by key | Must scan to locate key |
| Key-sorted key–value pair array | `O(log n)` via binary search | `O(log n)` to locate position | Mid-array insert/delete can be `O(n)` due to shifting |
| Hash-backed set | Expected average `O(1)` | No separate value | Only checks membership |
| Stateful-result map | Underlying lookup cost | Underlying retrieval cost | `found` flag/tag usually adds constant metadata per result |

With hash maps, saying "`O(1)`" typically means **average/expected**, not an absolute worst-case promise. With balanced trees, typical cost is `O(log n)`. **Checking `contains(k)` then `get(k)` may perform two lookups**, still the same Big-O but with a higher constant factor. If both presence and value are needed, using `find` returning an iterator or `get` with a sentinel/stateful result avoids duplicate lookups when the API supports it.

Regarding space:

- A map of `n` key–value pairs typically uses **`O(n)`** space, excluding the size of data referenced by keys/values.
- A single lookup sentinel requires only **`O(1)`** extra object space.
- Each `{found, value}` result adds one tag/flag, not changing Big-O memory per result.
- A cache storing "not found" results adds entries for negative keys; memory can grow with the number of cached keys, so quota/TTL/eviction is needed.

## 13. Check-Then-Access: Pitfalls When a Map Is Mutated Concurrently

In sequential code, checking `k in map` and then reading `map[k]` is straightforward. However, in environments with **multiple threads, processes, or transactions**, the two steps may not observe the same state:

```text
Thread A: contains("job-1") → true
Thread B: remove("job-1")
Thread A: get("job-1")      → missing
```

This is a **check-then-act** (*time-of-check to time-of-use*, TOCTOU) bug. How to handle it depends on needs:

- Use a **single lookup operation** returning status + value if the API supports it and concurrency semantics guarantee it.
- Use a **lock** guarding the entire check–read–modify operation on the shared structure.
- Use **atomic insert-if-absent / compare-and-set / transaction** operations if updating only when the key is absent.
- With databases, use **UNIQUE constraints, transactions, and conditional upserts** instead of merely checking in the application before inserting.

A single `get` call is not automatically linearizable across every library and language. Know the specific **thread-safety** contract. In Python, the sequential examples above must not be assumed safe for all concurrent programs.

### 13.1. "Insert If Absent" Must Depend on Presence

A memoization or configuration management API often requires:

```text
If the key does not exist:
    insert default value
If the key already exists:
    preserve existing value, including null/false/0
```

In a concurrent environment, if two threads both see the key missing and then compute and insert, duplicate work, wasted effort, or overwrites can occur. **Checking and inserting** should be executed as an operation guaranteed atomic by the structure/platform, not merely two sequential statements at the application level.

## 14. Testing Invariants and Edge Cases

A test suite must include both **missing keys** and **various valid empty values**. Do not test only `"A" → 10`.

| Data in map | Query | `found` result | Value / expectation |
| --- | --- | --- | --- |
| `{}` | `k` | `false` | `Missing` |
| `{k: None}` | `k` | `true` | `Present(None)` |
| `{k: 0}` | `k` | `true` | `Present(0)` |
| `{k: False}` | `k` | `true` | `Present(False)` |
| `{k: ""}` | `k` | `true` | `Present("")` |
| `{k: []}` | `k` | `true` | `Present([])` |
| `{k: None}` then delete `k` | `k` | `false` | Key truly disappears |
| `{k: 0}` then reassign `k: None` | `k` | `true` | Key does not disappear |

Python test example:

```python
MISSING = object()

cases = [
    ({}, "k", False, None),
    ({"k": None}, "k", True, None),
    ({"k": 0}, "k", True, 0),
    ({"k": False}, "k", True, False),
    ({"k": ""}, "k", True, ""),
    ({"k": []}, "k", True, []),
]

for mapping, key, expected_found, expected_value in cases:
    value = mapping.get(key, MISSING)
    found = value is not MISSING
    assert found is expected_found
    if found:
        assert value == expected_value

mapping = {"k": None}
assert len(mapping) == 1
del mapping["k"]
assert len(mapping) == 0
```

For multi-threaded programs, add contention tests and verify the library's atomic semantics. For network APIs, test JSON **missing property**, **with `null`**, **with `false`**, **with `0`**, along with update/serialize/deserialize behaviors.

## 15. Confusions to Avoid

1. **"`map.get(k) is None` means no key."** Wrong if `None` is a valid value. Use membership or a separate sentinel.
2. **"`if map.get(k)` is how to check a key."** Wrong when values can be `0`, `False`, `""`, `None`, etc.
3. **"Assigning `k → null` is the same as deleting `k`."** Wrong. Assigning retains the key; deleting removes the key from the domain.
4. **"Getting a default value added the key to the map."** Not true for Python's `dict.get`; however, some APIs like `setdefault` or `defaultdict[key]` do have an insertion side effect.
5. **"JavaScript's `Map.get(k) === undefined` suffices to check a missing key."** Wrong if `undefined` is stored as a value.
6. **"`k in obj` checks only own properties of an object."** Wrong in JavaScript: it can see inherited properties; use `Object.hasOwn` when needed.
7. **"The `??` operator distinguishes all cases."** Wrong if present `null` has its own meaning; `??` still falls back on `null`.
8. **"In C++, use `map[k]` to peek without modifying the map."** Wrong if the key is missing: `operator[]` can insert an element.
9. **"In Go, returning a zero value means the key exists."** Wrong; must also read the `ok` flag.
10. **"An SQL query returning `NULL` is the same as returning no rows."** Wrong. One has a row with a null field; the other returns no row.
11. **"A cache storing `None` has only one state."** Wrong if you need to distinguish cache miss, source not found, and found-null.
12. **"Checking `contains` then accessing is always thread-safe."** Wrong if another agent can delete/insert between the two steps.
13. **"Defaults always make systems easier to use with no risk."** Wrong when missing values carry meaning for security, permissions, ungraded data, or validation requirements.

## 16. Practice Exercises and Hints

**Exercise 1.** Given `d = {"a": 0, "b": None, "c": False}`. Determine the results of `"a" in d`, `d.get("b")`, `d.get("z")`, and why the latter two `get` calls are insufficient to tell whether a key exists.

*Hint:* `"a" in d` is `True`; both `d.get("b")` and `d.get("z")` return `None`, yet `"b"` is in the dict while `"z"` is not.

**Exercise 2.** A `get_score` function returns `0` if a student has no record. In what case does this design cause confusion with valid data? Propose a clear return type.

*Hint:* A student graded `0` cannot be distinguished from a student missing a key. Use `(found, value)`, union `Missing | Present(score)`, or raise a missing-key error per contract.

**Exercise 3.** In JavaScript, explain the output:

```javascript
const m = new Map([["a", undefined], ["b", null], ["c", false]]);
console.log(m.get("a") === m.get("z"));
console.log(m.has("a"), m.has("z"));
```

*Hint:* Both `get` calls return `undefined`, so the first comparison is `true`; `has("a")` is `true`, `has("z")` is `false`.

**Exercise 4.** In C++, a program uses `counts[key]` merely to inspect the value of a key that might not exist. What can happen to the element count of `unordered_map`? Which API should be used instead?

*Hint:* `operator[]` may insert a new key with a default value, causing `size` to increase. Use `find` or `at` depending on the desired behavior when the key is missing.

**Exercise 5.** A setting has three states: missing `notification_enabled` means inherit; `false` means off; `true` means on. Why is `value || default` wrong? If `null` is allowed to mean "clear setting", is `value ?? default` sufficient?

*Hint:* `||` skips `false`; `??` still merges `null` with missing. Must check key presence and have a schema clearly defining each state.

**Exercise 6.** A cache stores `None` when the data source has no record, yet the source can also return `None` for an existing record. Design three cache states and a lookup example.

*Hint:* Separate `Uncached`, `Cached(NotFound)`, `Cached(Found(value))`; `Found(None)` differs from `NotFound`. Key presence in the cache can represent the `Uncached` state.

**Exercise 7.** A graph uses `adj = {"A":["B"], "B":[]}`. Why can an algorithm validating vertices not rely solely on `adj.get(v, [])`?

*Hint:* Both `v="B"` and `v="C"` return an empty list by default, yet only `B` is a declared vertex in this structure. Membership must be checked.

**Exercise 8.** Write a Python function `remove_if_present(mapping, key)` returning a result with `found` and `value`, even when the old value is `None`. State how to protect it if the map is mutated concurrently by multiple threads.

*Hint:* Use a unique sentinel with `mapping.pop(key, MISSING)`; when `value is MISSING`, return key missing, otherwise return `Present(value)`. If thread-safety/atomicity is needed across the system, use locks/transactions or a container with an appropriate concurrency contract.

## 17. Key Takeaways

- **Missing key** is a state of the **key set**; **empty value** is a state of the **stored value**. The two states are not identical.
- For a map, the accurate mental model is `Missing` or `Present(value)`; `Present(null)`, `Present(0)`, and `Present(false)` are all **present keys**.
- **Python:** use `key in dict`, `get(key, MISSING)` with a dedicated sentinel, or an API returning a stateful result.
- **JavaScript:** `Map.has` distinguishes `Map.get === undefined`; `Object.hasOwn` checks own properties; `||` and `??` are **default-selection operators**, not general presence checks.
- **Go:** use `value, ok`; **Java:** `containsKey` when the map allows `null`; **C++:** `find` when you do not want to insert an element; **Rust:** the outer `Option` distinguishes a missing key from `Some(value)`.
- **JSON, SQL, and caches** must likewise distinguish "no field/row/entry" from "present but empty", while defining normalization/serialization and update policies.
- In hash-based or tree-based maps, lookup preserves the typical complexity of the **underlying structure**. Checking presence does not necessarily require scanning all data.
- When multiple agents operate on a map, check-then-modify is a **concurrency problem**; atomic operations or synchronization are required when the contract demands it.

When designing a map, do not immediately ask "what is the value?"—ask first **"is the key stored?"**. Only then interpret the value according to business rules. This small distinction is foundational for building reliable hash tables, ordered maps, caches, configurations, and APIs without losing empty yet completely valid values.
