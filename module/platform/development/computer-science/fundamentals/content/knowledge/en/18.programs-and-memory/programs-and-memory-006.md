# Shallow Copy, Deep Copy, and Effects on Shared Data

You have a list of orders, and you make a "copy" to test edits before saving. You change the price of one line item in the copy, yet the screen showing the original data updates too. There is no magic in the program: **two access paths lead to the same mutable object in memory**.

This issue appears at every scale: nested Python lists, JavaScript objects, C structs containing pointers, React state, server caches, objects shared across threads, and snapshots in operating systems or databases. Choosing how to copy is therefore not just picking a function; it is a decision about **identity, ownership, consistency, correctness, and memory cost**.

Within the **Programs and Memory** chapter of computer science fundamentals, this lesson clarifies:

- How **name assignment** differs from **creating a copy**.
- What **shallow copy** copies and what it keeps shared.
- How **deep copy** traverses reference structures, including cycles and repeated references.
- When **shared data** is intentional and when it causes unintended bugs.
- How to choose among copying, immutable structures, copy-on-write, ownership, and synchronization.

The primary examples use **Python** because differences among names, objects, and references are easy to observe; later sections compare JavaScript, C/C++, operating systems, networks, and databases. Language-dependent sizes and behaviors are stated explicitly rather than treated as universal rules.

## 1. Distinguishing value, identity, name, and reference

Before discussing copying, identify precisely **what is being copied**.

In Python, names can be bound to **objects**. An object has an identity, a type, and a value or state. Multiple names can point to **the same** object:

```python
orders = ["A", "B"]
alias = orders

print(orders == alias)  # True: equivalent values.
print(orders is alias)  # True: same object.

alias.append("C")
print(orders)           # ['A', 'B', 'C']
```

`alias = orders` **does not create a new list**. It only binds the name `alias` to the same object `orders` already references.

### Equality does not imply identical identity

```python
a = [1, 2, 3]
b = [1, 2, 3]

print(a == b)  # True
print(a is b)  # False
```

Two lists can contain identical values yet have **different identities**. This is the difference between:

- **Equality:** are the objects equivalent under the defined `==` comparison?
- **Identity:** do two expressions reference the exact same object?

Do not use `id(obj)` in Python as a "portable memory address": `id` is a unique identifier for a live object within an implementation-defined scope; how that value is produced depends on the runtime. Using `is` to check identity directly in examples is clearer.

### Rebinding a name differs from mutating an object

```python
first = ["A"]
second = first

second = ["B"]  # Rebinds second to a new list.
print(first)     # ['A']
print(second)    # ['B']
```

After rebinding `second`, the `["A"]` list itself is untouched. By contrast, `second.append("B")` while both names point to the same list causes both access paths to observe the change.

A rule worth remembering:

> **Assigning a name changes a reference relationship; operations on a mutable object change state visible to every reference path pointing to that object.**

## 2. Aliasing: the root cause of unintended edits

**Aliasing** is when multiple names, variables, fields, or access paths reference **one object**.

```text
                 name "orders"
                     |
                     v
                +----------+
                | List #1  | ----> "A"
                |          | ----> "B"
                +----------+
                     ^
                     |
                 name "alias"
```

Aliasing is not inherently a bug. Sharing a single object can save memory or let multiple parts of an application see updated state. However, when an object is mutable and **mutation authority is unmanaged**, data can easily be modified through an unexpected path.

### Example of a function with side effects

```python
def mark_processed(tasks: list[dict[str, object]]) -> None:
    for task in tasks:
        task["processed"] = True


original = [{"id": 1, "processed": False}]
mark_processed(original)

print(original[0]["processed"])  # True
```

The function receives a list and mutates **the inner dict**. The caller sees the change. If the function's contract is "read-only on input," this is a bug; if the contract is "mark in place on original data," this may be the intended behavior.

### Reference chain diagram

```mermaid
flowchart TD
    A["original"] --> L["List containing tasks"]
    B["parameter tasks"] --> L
    L --> D["Task dict id=1"]
    C["original[0]"] --> D
    E["tasks[0]"] --> D
```

Changing `tasks[0]["processed"]` affects **dict D**; every path from `original` to D sees the new state.

### Two kinds of mutation to distinguish

1. **Mutating the container:** adding/removing a `list` element, replacing a value at an index or key.
2. **Mutating a nested element:** keeping the container, while changing a `dict`/`list`/object the container references.

Shallow copying can isolate kind (1) at the outer level, yet **does not automatically isolate kind (2)** when inner elements remain shared.

## 3. Shallow copy: new container, kept references to elements

**Shallow copy** creates a new outer object/container and populates it with **direct component references or values** per the data type's direct copy rule. It **does not recursively create independent copies of all nested objects**.

In Python with `list`:

```python
original = [
    {"id": 1, "quantity": 2},
    {"id": 2, "quantity": 4},
]

shallow = original.copy()

print(original is shallow)        # False: two distinct lists.
print(original == shallow)        # True: initially equal values.
print(original[0] is shallow[0])  # True: same dict at index 0.
```

Diagram:

```text
original ──> List A ──┐
                      ├──> Dict X {"id": 1, "quantity": 2}
                      └──> Dict Y {"id": 2, "quantity": 4}

shallow ───> List B ──┐
                      ├──> Dict X (shared)
                      └──> Dict Y (shared)
```

### Modifying the outer list does not modify the other

```python
shallow.append({"id": 3, "quantity": 1})

print(len(original))  # 2
print(len(shallow))   # 3
```

`List A` does not contain the element just appended to `List B`.

### Modifying an inner dict is observed through both paths

```python
shallow[0]["quantity"] = 99

print(original[0]["quantity"])  # 99
print(shallow[0]["quantity"])   # 99
```

This does not happen because Python "syncs two lists," but because both lists still hold **a reference to the same dict**.

### Common shallow-copy idioms in Python

```python
import copy

source = [1, 2, 3]

a = source.copy()
b = list(source)
c = source[:]
d = copy.copy(source)
```

For ordinary `list`s, these four ways create a new list container without recursively copying elements. However, for **user-defined types**, `copy.copy(obj)` can invoke custom copy logic; do not apply "copy always creates a new list" to every object type.

## 4. Copying levels in table form

Suppose the structure:

```python
data = {
    "user": {"name": "Lan"},
    "scores": [8, 9],
}
```

We have three options:

```python
import copy

alias = data
shallow = copy.copy(data)
deep = copy.deepcopy(data)
```

| Check immediately after creation | `alias` | `shallow` | `deep` |
| --- | --- | --- | --- |
| Same outer object as `data`? | Yes | No | No, in this example |
| `["user"]` is the same inner dict? | Yes | Yes | No |
| `["scores"]` is the same inner list? | Yes | Yes | No |
| Editing `["scores"][0]` affects `data`? | Yes | Yes | No |
| Assigning `["new_key"]` on outer container affects `data`? | Yes | No | No |

The `deep` behavior in the table applies to graphs of **ordinary dicts, lists, strs, and ints**. For custom objects, system resources, or special types, `deepcopy` may retain a reference, run custom copy logic, or refuse to copy.

### Diagram of the three cases

```text
Alias assignment:
name A ----+
           +----> Outer ----> Inner mutable
name B ----+

Shallow copy:
name A ---------> Outer A ----+
                              +----> Inner mutable (shared)
name B ---------> Outer B ----+

Deep copy for copyable structures:
name A ---------> Outer A --------> Inner A
name B ---------> Outer B --------> Inner B
```

**Safest intuition:** always ask "**which mutable objects remain shared?**" instead of only asking "did we call `copy`?"

## 5. Deep copy: traversing the object graph

**Deep copy** generally attempts to build a new object graph matching the copyable components of the original graph. For common nested containers in Python, `copy.deepcopy` follows internal references and copies them according to each type's rules.

```python
import copy

original = {
    "profile": {"name": "Lan", "tags": ["member"]},
    "score": 10,
}

snapshot = copy.deepcopy(original)

print(snapshot is original)                        # False
print(snapshot["profile"] is original["profile"])   # False
print(snapshot["profile"]["tags"] is original["profile"]["tags"])  # False

snapshot["profile"]["tags"].append("vip")

print(original["profile"]["tags"])  # ['member']
print(snapshot["profile"]["tags"])  # ['member', 'vip']
```

### Deep copy does not mean every bit is recreated

**Immutable** values such as integers and strings can often be reused in `deepcopy` output because they cannot be mutated in place under ordinary operations:

```python
import copy

value = "hello"
cloned = copy.deepcopy(value)
print(value == cloned)  # True
```

Do not use `value is cloned` as a mandatory metric that deep copy "succeeded": for immutable types, keeping the same identity can be completely reasonable, with exact behavior depending on type/runtime.

The goal of deep copy is not "every node must have a different address at all costs," but creating **the degree of mutable-state independence matching the chosen copy rules**.

### Deep copy is not serialization

Deep copy creates new objects **in program memory**. Serialization encodes data into bytes or a transfer format; it can lose identity, custom types, circular references, and open resource state.

`json.loads(json.dumps(obj))` is not a general deep-copy method: it supports only JSON-encodable values under library rules, and can alter types, keys, or sharing relationships. Keep the two concepts separate.

## 6. Reference graphs: an object can be shared in multiple places

When data has nested structure, a better model than a simple tree is an **object graph**:

- **Vertices:** objects.
- **Edges:** references from one object to another.
- **Multiple incoming edges to one vertex:** the same object is shared.
- **Cycle:** following references can lead back to the starting object.

Example:

```python
shared = {"visits": 0}
graph = {
    "left": shared,
    "right": shared,
}

print(graph["left"] is graph["right"])  # True
```

The two keys `left` and `right` do not hold two different dicts. They are **two paths to one dict**.

### Does deep copy preserve internal sharing?

With Python's `copy.deepcopy`, a **memo** mechanism recognizes objects already copied within **the same call**:

```python
import copy

cloned = copy.deepcopy(graph)

print(cloned["left"] is cloned["right"])  # True
print(cloned["left"] is shared)           # False

cloned["left"]["visits"] = 5
print(cloned["right"]["visits"])  # 5
print(shared["visits"])           # 0
```

This means two things:

1. `cloned` is detached from the original graph's `shared` dict.
2. **Aliasing inside the new graph is preserved**: `cloned["left"]` and `cloned["right"]` are the same new dict.

Therefore, the claim "deep copy makes every reference independent of one another" is **false**. It does not split two reference paths that pointed to the same object into two distinct copies within the same copied graph.

### Two separate deep-copy calls are a different story

```python
left_copy = copy.deepcopy(shared)
right_copy = copy.deepcopy(shared)

print(left_copy is right_copy)  # False: two separate copies.
```

Each ordinary `deepcopy` call creates its own memo. If you need **one consistent snapshot** of a multi-object graph with shared references, copy **the entire graph at once** rather than deep-copying each branch separately and reassembling them.

## 7. Reference cycles and why `deepcopy` needs memoization

A cyclic structure can point back to itself:

```python
import copy

node = []
node.append(node)

print(node[0] is node)  # True

cloned = copy.deepcopy(node)
print(cloned is node)         # False
print(cloned[0] is cloned)    # True
```

If a naive recursive copy algorithm encounters a self-referencing list, it tries to copy that list forever. `deepcopy` uses a **memo** to record already-processed objects and avoid infinite copying on supported structures.

### Diagram

```text
node ─────> List A ──┐
             ^       |
             └───────┘

cloned ────> List B ──┐
             ^       |
             └───────┘

List B is not List A, yet still points to itself.
```

### Do not hand-roll `deepcopy` with simple recursion

A custom `deep_clone(x)` traversing `dict`/`list` and creating new elements can hit:

- Cycles causing infinite recursion.
- Multiple references to the same object copied into distinct objects, **losing shared identity**.
- Uncopyable objects such as file handles, locks, sockets.
- Classes with special invariants/constructors.
- Excessive recursion depth or resource exhaustion.

When custom graph cloning is needed, design **identity and memo tables**, per-type rules, and resource handling. Use `copy.deepcopy` only when **the copy semantics of inner types match your needs**, without assuming it perfectly clones every system.

## 8. Common pitfall: multiplying nested lists

Someone wanting a three-row by four-column matrix of zeros might write:

```python
matrix = [[0] * 4] * 3
matrix[0][0] = 7

print(matrix)
# [[7, 0, 0, 0], [7, 0, 0, 0], [7, 0, 0, 0]]
```

Why did all three rows change? The multiplication operator on the outer list repeats **references to the same row list**, rather than creating three independent rows.

```python
print(matrix[0] is matrix[1])  # True
print(matrix[1] is matrix[2])  # True
```

### Creating independent rows

```python
rows, cols = 3, 4
matrix = [[0 for _ in range(cols)] for _ in range(rows)]

matrix[0][0] = 7
print(matrix)
# [[7, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
```

Each iteration of the list comprehension creates **a new row list**. Integer 0 values may still be shared as immutable objects, yet they do not cause in-place mutation bugs like a shared mutable `list` row.

### Replacing a row vs. mutating a row

```python
matrix = [[0] * 4] * 3
matrix[0] = [1, 2, 3, 4]

print(matrix)
# [[1, 2, 3, 4], [0, 0, 0, 0], [0, 0, 0, 0]]
```

`matrix[0] = ...` **replaces the reference in slot 0 of the outer list**, without mutating the original row shared by slots 1 and 2. This is the difference between **changing an edge of the reference graph** and **mutating a shared node**.

### Not unique to Python

Languages with arrays of references, objects, or pointers can also create multiple "slots" pointing to the same object when replicating or repeating references. To predict results accurately, understand the repetition semantics of **the specific container**, not merely syntax.

## 9. Mutable default argument pitfall and long-lived state

In Python, a function parameter's default expression is evaluated when the function is defined, not automatically recreated on every call.

```python
def add_tag(tag: str, tags: list[str] = []) -> list[str]:
    tags.append(tag)
    return tags


print(add_tag("A"))  # ['A']
print(add_tag("B"))  # ['A', 'B']
```

Both calls omitting `tags` use **the same default list**. This is a form of unintended shared data, even though `copy` never appears in the code.

### Creating a fresh list when needed

```python
def add_tag_safe(tag: str, tags: list[str] | None = None) -> list[str]:
    if tags is None:
        tags = []
    tags.append(tag)
    return tags


print(add_tag_safe("A"))  # ['A']
print(add_tag_safe("B"))  # ['B']
```

The second function still **mutates the passed list** if the caller supplies `tags`. If the contract requires not mutating the caller's data, add a copy step:

```python
def add_tag_without_mutation(
    tag: str, tags: list[str] | None = None
) -> list[str]:
    result = list(tags) if tags is not None else []
    result.append(tag)
    return result
```

Because `str` is immutable, a shallow copy of a list of strings suffices for **appending an element without mutating the input list**. If elements are mutable objects and the function mutates those objects, a shallow copy may be insufficient.

### Shared state can be intentional

An internal cache, statistics counter, or connection list kept across calls can be an intentional design. In that case, specify **lifetime, refresh rules, size limits, concurrency, and mutation rights** instead of relying on an undocumented mutable default parameter.

## 10. Immutability, in-place mutation, and value replacement

**Mutable objects** allow state changes in place. **Immutable objects** provide no way to modify their state under ordinary language semantics.

In Python:

```python
numbers = [1, 2]
numbers.append(3)  # Mutates list object in place.

name = "Lan"
name += " Anh"      # Binds name to a new string value.
```

String `str` is immutable; concatenation produces a new string value without editing characters of the original object.

### Why does immutability reduce risk?

If two parts of a program share a `tuple[int, ...]` or a `str`, neither side can call `append` or assign characters to mutate that value in place. Sharing immutable data is usually **easier to reason about**.

Yet note the distinction:

```python
inner = {"count": 0}
outer = (inner,)

outer[0]["count"] = 5
print(outer)  # ({'count': 5},)
```

`outer` is a tuple, yet contains **a reference to a mutable dict**. The tuple object cannot change which reference sits at position 0, while the dict at that position can still mutate.

### Shallow immutability vs. deep immutability

- **Shallow immutability:** the outer structure cannot be modified, yet child objects may be mutable.
- **Deep immutability:** no mutable state can be modified through the modeled reference paths.

A type marked `frozen`, `const`, or `readonly` in a language does not always guarantee deep immutability. For example, `dataclass(frozen=True)` in Python prevents ordinary field reassignment without automatically making a `list` inside a field immutable.

If a value must serve as a trustworthy snapshot, check both **inner data types** and **whether external references can still mutate state**.

## 11. Different copy operations in Python

Different objects expose different copying interfaces. You cannot summarize simply as "having the word `copy` is always deep" or "slicing `[:]` always separates all data."

| Approach | Common use | Key copy level |
| --- | --- | --- |
| `new = old` | Name binding | No object copied |
| `list_obj.copy()`, `list(list_obj)` | Lists | Copies outer list, shares elements |
| `dict_obj.copy()` | Dictionaries | Copies outer dict, shares keys/values |
| `set_obj.copy()` | Sets | Copies outer set; hashable elements referenced/reused |
| `copy.copy(obj)` | Objects supporting `copy` protocol | Shallow copy per object type |
| `copy.deepcopy(obj)` | Object graphs supporting `deepcopy` | Recursive copy with memo, per type rules |
| `dataclasses.replace(obj, ...)` | Dataclasses | Creates new instance via dataclass mechanism; does not deep-copy all fields |
| `list comprehension` | Builds list from expressions | Object creation depth determined by expression inside comprehension |

### `dataclasses.replace` is not a deep copy

```python
from dataclasses import dataclass, replace


@dataclass
class Settings:
    name: str
    flags: list[str]


base = Settings("service-A", ["read"])
next_settings = replace(base, name="service-B")

print(base is next_settings)                # False
print(base.flags is next_settings.flags)    # True

next_settings.flags.append("write")
print(base.flags)  # ['read', 'write']
```

`replace` creates a new dataclass using supplied fields and takes the rest from the prior instance; it does not recursively copy every object in the fields. To separate `flags`, make an explicit choice:

```python
next_settings = replace(base, flags=list(base.flags))
```

This suffices here because elements are immutable `str`s; with nested mutable elements a different strategy may be needed.

### Dict comprehensions can transform selectively

```python
original = {
    "A": {"price": 100, "tags": ["new"]},
    "B": {"price": 200, "tags": ["sale"]},
}

updated = {
    key: {**item, "price": item["price"] + 10}
    for key, item in original.items()
}
```

In this example:

- `updated` is a new outer dict.
- Each `{**item, ...}` creates a new row dict.
- `price` fields are recomputed.
- `tags` lists **remain shared** because the expression did not copy them.

This is **selective copying along changed levels**, not a full deep copy. It can fit when only prices are edited, tags are not edited, and the contract for shared mutable data is clear.

## 12. JavaScript: spread, `Object.assign`, and `structuredClone`

In JavaScript, ordinary objects and arrays are accessed via references. Assigning one object variable to another does not create a new object:

```javascript
const original = { profile: { name: "Lan" }, tags: ["member"] };
const alias = original;
alias.profile.name = "Minh";

console.log(original.profile.name); // "Minh"
```

### Spread creates a shallow copy

```javascript
const original = {
  profile: { name: "Lan" },
  tags: ["member"],
};

const shallow = { ...original };
console.log(shallow === original);         // false
console.log(shallow.profile === original.profile); // true

shallow.profile.name = "Minh";
console.log(original.profile.name); // "Minh"

shallow.tags = ["new"]; // Replaces top-level property on shallow.
console.log(original.tags); // ["member"]
```

`Object.assign({}, original)` is also a shallow copy of **own enumerable properties** per JS rules; it can invoke getters on the source and setters on the target, differing from spread in specific details. Thus do not treat every object-copying syntax as completely identical for objects with accessors and special behavior.

### Copying an array via `slice` or spread is still shallow

```javascript
const rows = [{ count: 1 }];
const copied = rows.slice();

copied[0].count = 5;
console.log(rows[0].count); // 5
```

`rows.slice()` creates a different array while keeping **the same element objects**.

### `structuredClone` creates a structured copy

In JavaScript environments supporting the **structured clone algorithm**, you can write:

```javascript
const shared = { count: 1 };
const source = { a: shared, b: shared };

const cloned = structuredClone(source);
console.log(cloned !== source);          // true
console.log(cloned.a === cloned.b);      // true
console.log(cloned.a !== shared);        // true

cloned.a.count = 9;
console.log(source.a.count); // 1
```

`structuredClone` handles many nested structures, cycles, and built-ins such as `Map`, `Set`, `Date` per the platform algorithm. However:

- **Not every value is cloneable**; for example, functions typically throw `DataCloneError`.
- It **is not a tool that preserves every prototype, descriptor, getter/setter, or private class field** of custom objects.
- Types tied to host resources or environments have separate rules.
- For *transferable* objects, the transfer option can **transfer resource ownership** instead of copying bytes normally.

Do not substitute `deepcopy` and `structuredClone` as if their semantics were identical; they are two ecosystems with two different rule sets.

### JSON round-trip is not a general deep clone

```javascript
const original = {
  createdAt: new Date("2026-01-01T00:00:00Z"),
  optional: undefined,
};

const restored = JSON.parse(JSON.stringify(original));
console.log(typeof restored.createdAt); // "string"
console.log("optional" in restored);     // false
```

`Date` turns into a string and the `undefined` property is dropped in this example. JSON also does not directly encode object cycles; other data types and serialization rules can lose identity or change representation.

### `Object.freeze` is shallow immutability

```javascript
const config = Object.freeze({
  db: { timeout: 5 },
});

config.db.timeout = 10; // Inner db object remains mutable.
console.log(config.db.timeout); // 10
```

`Object.freeze` blocks top-level property modifications on `config` per JS rules, yet **does not automatically freeze referenced objects recursively**.

## 13. C: assigning a struct with pointers normally copies only addresses

In C, distinguish **values directly inside the struct** from **objects residing in memory pointed to by pointers**.

```c
#include <stdio.h>

typedef struct {
    int id;
    int *score;
} Record;

int main(void) {
    int shared_score = 10;
    Record a = {1, &shared_score};
    Record b = a;  /* Struct assignment: copies struct members. */

    b.id = 2;
    *b.score = 99;

    printf("%d %d\n", a.id, b.id);     /* 1 2 */
    printf("%d\n", *a.score);          /* 99 */
    return 0;
}
```

`Record b = a` copies **field `id`'s value** and **pointer `score`'s value**, without allocating a new `int` for `b.score`. Since `a.score` and `b.score` both point to `shared_score`, modifying `*b.score` makes `*a.score` observe the change.

### Deep copy in C must be designed explicitly

For a pointer to dynamic memory, you must decide:

- Who owns the memory region?
- To separate regions, how many bytes must be allocated?
- Can the entire contents be copied?
- If allocation fails, what state are source/destination in?
- Who frees each region and when?

Example illustrating an independent copy of the `score` field:

```c
#include <stdlib.h>

typedef struct {
    int id;
    int *score;
} Record;

int copy_record(const Record *src, Record *dst) {
    if (src == NULL || dst == NULL || src->score == NULL) {
        return 0;
    }
    int *new_score = malloc(sizeof *new_score);
    if (new_score == NULL) {
        return 0;
    }
    *new_score = *src->score;
    dst->id = src->id;
    dst->score = new_score;
    return 1;
}

int main(void) {
    int value = 10;
    Record source = {1, &value};
    Record destination;
    if (!copy_record(&source, &destination)) {
        return 1;
    }
    *destination.score = 20;
    /* source.score still points to value=10. */
    free(destination.score);
    return 0;
}
```

This function has semantics only for **one pointed-to `int`**, not a general deep copy of any C graph. It assumes `dst` does not already own memory needing freeing, `src` is valid, and `dst` does not alias `src`. For structs with multiple pointers, cycles, or variable-length strings, more elaborate ownership and error-cleanup protocols are needed.

### Dangerous bug: freeing twice

If two shallow-copied structs both point to **one `malloc` region**, and both call `free` on that pointer, the program hits **double free** and undefined behavior under C semantics. Thus in manual memory-management languages, copy choices directly affect **memory safety**, not merely unintended data edits.

## 14. C++ and Rust: copying depends on type and ownership

In C++, a `std::vector<int>` has value-owning element semantics; copying a vector normally creates separate element storage:

```cpp
#include <vector>

int main() {
    std::vector<int> a = {1, 2};
    std::vector<int> b = a;
    b[0] = 99;
    // a[0] is still 1.
}
```

However, a `std::vector<std::shared_ptr<Record>>` holds **shared pointers**. Copying the vector creates a new container and **copies the `shared_ptr`s**, leaving the pointers co-owning **the original `Record`s**.

```cpp
#include <memory>
#include <vector>

struct Item { int value; };

int main() {
    auto item = std::make_shared<Item>(Item{1});
    std::vector<std::shared_ptr<Item>> a{item};
    auto b = a;

    b[0]->value = 9;
    // a[0]->value is also 9.
}
```

`shared_ptr` manages **owner count**, not automatically deep-copying pointed-to objects. Nor does it make writes to `Item` concurrency-safe just because reference counts are properly managed.

### Rust: `Clone` does not mean deep clone

`Clone` is a **trait** describing cloning behavior defined by each type:

```rust
fn main() {
    let a = vec![1, 2, 3];
    let mut b = a.clone();
    b[0] = 9;
    assert_eq!(a[0], 1);
}
```

For `Vec<i32>`, `clone` creates a vector with its own element buffer. Yet `Rc<T>::clone` or `Arc<T>::clone` primarily creates **another owner of the same allocation** and increments the reference count, without deep-copying `T`.

Thus in Rust you must also ask **which type's clone**, rather than assuming the word `clone` means "separate every object."

### Move differs from copy

A **move** operation transfers ownership or puts the source in a state no longer permitted for use per language rules, instead of creating an independent copy. Passing a `Vec<T>` to an ownership-taking function in Rust can **avoid copying the vector's payload**.

This is another strategy for avoiding copy overhead while tracking who is permitted to use data. The ownership and borrow type system helps the compiler enforce part of those constraints in **safe Rust**, though it does not eliminate all logic bugs or deadlocks.

## 15. View, slice, and copy: easily confused terms

A **view** may be an object providing a window into **the same underlying data region**, without creating a new payload. Conversely, a **copy** may create new storage. This depends on the library.

### Slicing a Python list

```python
values = [[1], [2], [3]]
slice_copy = values[0:2]

print(slice_copy is values)        # False
print(slice_copy[0] is values[0])  # True
```

`list` slicing creates a **new list** while nested elements remain shared — i.e., a shallow copy of the selected positions.

### Slice/view in NumPy

In NumPy, many **basic slicing** operations create a view of the same payload region:

```python
import numpy as np

a = np.array([10, 20, 30, 40])
view = a[1:3]
view[0] = 99

print(a.tolist())  # [10, 99, 30, 40]
```

To detach the numeric data region:

```python
independent = a[1:3].copy()
independent[0] = 77
print(a.tolist())  # [10, 99, 30, 40]
```

This example requires **NumPy** and uses ordinary numeric arrays. With **advanced indexing**, NumPy typically returns a copy rather than a view; special layouts and `object`-dtype arrays require separate analysis. `np.copy` of an `dtype=object` array creates new element storage without **recursively cloning every referenced Python object**.

### An important check

Do not assume:

```text
slice == copy == view
```

Read the container's API contract: does reading/writing through the result affect the original region, and does the operation allocate extra memory?

## 16. Copy-on-write: deferring copies until a write occurs

**Copy-on-write (COW)** is a strategy to **share data while only reading** and split into a separate copy only when a mutating operation needs two independent versions.

Conceptual diagram:

```text
Initially:  Snapshot A ─┐
                        ├──> Data region X (read-only/shared)
            Snapshot B ─┘

When B writes and COW must split:

            Snapshot A ─────> Region X
            Snapshot B ─────> Region X' (new copy for B to edit)
```

COW can reduce snapshot creation cost if most data is **never modified**. Yet it does not make writes free: on write, the system must split the relevant region, update references or metadata, and maintain change tracking.

### Operating-system-level example

On many operating systems, after a process calls `fork()` under POSIX semantics, parent and child have corresponding **virtual address spaces**. The OS may use COW for eligible memory pages: both processes initially share **physical pages** under permitted conditions, and when one writes, page-protection mechanisms trigger making a private copy.

This does not mean **every byte** in the process is deep-copied, or every resource splits: **file descriptors, sockets, shared mappings, external buffers, and kernel resources** have their own rules.

### COW is not magic for ordinary shared data

If two ordinary mutable variables point to one Python list, modifying the list **does not automatically** cause Python to split off a separate copy just because two variables exist. COW only works in structures and layers explicitly **designed with copy-on-write**.

### Costs to evaluate

- **At version creation:** can be cheap since only metadata/references are added.
- **On first write:** may have to copy a page or block.
- **Writing across many regions:** split costs can accumulate.
- **Many long-lived snapshots:** retains more memory versions than expected.
- **Concurrency:** still must define write authority and visibility rules across parties.

**COW is a strategy for deferring copies**, not synonymous with shallow copy or deep copy. Read the contract and mechanism of the runtime, library, or storage system.

## 17. Defensive copying: keeping control at API boundaries

**Defensive copying** creates a copy so the API receiver or provider is not inadvertently affected by external modifications.

### Copying when accepting data

Suppose a configuration object accepts a list of servers:

```python
class EndpointConfig:
    def __init__(self, endpoints: list[str]) -> None:
        if not all(isinstance(x, str) and x for x in endpoints):
            raise ValueError("Danh sách endpoint không hợp lệ")
        self._endpoints = tuple(endpoints)

    @property
    def endpoints(self) -> tuple[str, ...]:
        return self._endpoints
```

`tuple(endpoints)` creates an outer immutable sequence of references. Because elements in the example are **immutable `str` strings**, the caller mutating `endpoints` after object creation does not alter the endpoints inside `EndpointConfig`:

```python
external = ["https://a.example"]
config = EndpointConfig(external)
external.append("https://b.example")

print(config.endpoints)  # ('https://a.example',)
```

### Copying when returning data

`endpoints` returns the stored tuple; since both the tuple and its string elements are immutable in this model, returning directly is reasonable. If the object stored **a list of mutable dicts**, merely returning `tuple(list_of_dicts)` would not isolate the child dicts.

Another option is returning **immutable DTOs** or **validated values** instead of exposing the internal model, depending on the problem.

### Defensive copying does not replace validation

`copy.deepcopy(user_input)` does not make schema-invalid data valid. If a user submits a negative price, bad identifier, or unvalidated string, the copy still holds that invalid data. An API needs all three:

1. **Validate values** and business rules.
2. **Define ownership and sharing boundaries**.
3. **Document result types and degree of independence**.

## 18. Snapshot: a "copy" as of what point in time?

In an application that mutates data, the word **snapshot** often means a view of state at one point in time or a consistent version. However, not every copy operation guarantees an **atomic** view.

### State with two coupled fields

Suppose an object stores:

```python
account = {
    "balance_minor": 1000,
    "version": 7,
}
```

Another thread updates **both balance and version**. If a reader makes two separate reads/copies while data is changing, it may observe:

```text
balance_minor = 1000  (old version)
version       = 8     (new version)
```

That is a state **inconsistent with business invariants**, even though each individual value has the right type. A deep copy is not automatically an atomic transaction over concurrently mutated data.

### Consistent snapshots require coordination

Depending on the model, you can use:

- **Locks** wrapping both updates and snapshot creation.
- **Versioned immutable state:** construct a complete new state and publish a reference/version via a synchronized mechanism.
- **MVCC** in databases: read a consistent version according to isolation policy.
- **Seqlocks or version checks:** retry reads if the version changed, under suitable memory/synchronization conditions.

Calling `deepcopy` **without synchronizing against writers** can copy a combination of state that was never valid at any single instant.

### Snapshot under a lock in Python

```python
import copy
import threading


class SharedDocument:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data = {"title": "Draft", "tags": ["new"]}

    def update_title(self, title: str) -> None:
        with self._lock:
            self._data["title"] = title

    def add_tag(self, tag: str) -> None:
        with self._lock:
            self._data["tags"].append(tag)

    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._data)
```

In this example, **every public write operation exposed by the class acquires the same lock**, and `snapshot` copies while holding that lock. Thus those operations cannot interleave while the snapshot is taken.

**Important limitation:** if external code can access `_data` or references to inner objects and mutate them without the lock, the guarantee breaks. If objects have uncopyable resources or callbacks with side effects, `deepcopy` can fail. Snapshotting under a lock can also hold the lock too long if the graph is huge, hurting throughput.

## 19. Copying is not a synchronization mechanism

If two threads mutate a mutable object without proper synchronization, making a copy in one thread **does not fix race bugs**.

Example:

```text
Thread A: reads counter = 10
Thread B: reads counter = 10
Thread A: writes counter = 11
Thread B: writes counter = 11

Two increments yet result is only 11.
```

That is a **lost update**, depending on execution model and how operations are implemented. If Thread A takes a shallow copy of an outer dict while both dicts still reference the same mutable counter object, contention persists.

### Handling strategies

| Strategy | When useful | Things to watch |
| --- | --- | --- |
| Lock or transaction | Multiple steps must update consistently | Contention, deadlock, lock scope |
| Immutable values + version swap | Many readers, few writers | Publishing versions must be synchronized and may need CAS |
| Partitioned ownership | Each worker owns a distinct data region | Must not write regions owned by others |
| Message passing | Send data or messages to one state owner | Message copy/transfer semantics |
| Synchronized snapshot | Reading a consistent dataset | Cost of creating snapshots and retaining versions |

### Reading the real meaning of thread safety

A library may guarantee **each single operation** is thread-safe yet not guarantee **a sequence of two operations** is atomic. Example:

```text
if inventory.available() >= 1:
    inventory.reserve(1)
```

If two threads run together, both may see stock available and both reserve, unless `reserve` **atomically combines the check and update** or callers use an appropriate transaction/lock.

Copying inputs or outputs does not automatically enforce "sell only the last unit."

### Avoid uncontrolled copying of sensitive data

Making many copies of objects increases **the number of places secrets live** in RAM, snapshots, logs, or core dumps. For sensitive data, apply retention, clearing/access, encryption, and memory-protection policies. Do not assume deleting one Python variable immediately wipes all copies of the value in runtime-managed memory.

## 20. Time and memory cost of each strategy

Copying can require allocation, traversing elements, copying bytes, and updating metadata. The more objects created, the higher the cost.

### Cost model

Let:

- `n` be the number of slots in the outer container.
- `V` be the number of objects traversed in the graph.
- `E` be the number of references/edges among objects.
- `B` be the payload bytes that must actually be duplicated independently.

In a simple model with constant-cost object operations and excluding unusual GC costs:

| Operation | Illustrative time | Auxiliary memory | Isolation level |
| --- | --- | --- | --- |
| Name/reference assignment | `O(1)` | `O(1)` | Creates no new object |
| Shallow copy of `n`-ref list | `O(n)` | `O(n)` references | Separates outer container |
| Deep copy of supported graph with memo | Roughly `O(V+E+B)` including copied bytes and assuming suitable component ops | Proportional to copied objects/bytes + memo | Separates mutable parts per type contract |
| COW snapshot | Can be near `O(1)` for a root/reference, depending on structure | Initial metadata | Splits blocks on write |
| Path-copying a modified branch | Depends on depth and nodes along edit path | Only regions needing splitting | Intentionally shares unmodified parts |
| Ownership transfer/move | Can be cheap if payload not copied | Often little data copied | Changes owner instead of making independent copy |

`V+E+B` is an **illustrative model**, not an exact bound for every `deepcopy`: an object with constructors, custom methods, allocations, or exception handling incurs different costs; payloads can include BigInts/huge strings, and some types are uncopyable.

### Byte calculation example

Suppose there is a dense array of one million 64-bit integers stored directly:

\[
1\,000\,000\times8=8\,000\,000\ \text{bytes}.
\]

An independent copy of this payload region needs **roughly 8 decimal MB** more data, excluding container metadata, alignment, and peak allocation overhead.

For a Python `list` containing one million `int` references, shallow copying the list usually needs **space for the reference array** rather than copying every integer object. Hence do not assume 8 MB is the exact size for both models.

### Speed is not determined by Big O alone

Two `O(n)` copy operations can differ dramatically:

- Copying a contiguous byte array can exploit caches, vectorization, and memory bandwidth.
- Copying one million scattered objects can incur many small allocations, pointer chasing, and GC work.
- Copying a large dict may need to reallocate hash tables or internal metadata.
- Creating short-lived copies increases allocator/GC pressure.

Measuring **wall-clock time, peak RAM, allocation counts, and copied bytes** on representative workloads is more informative than claiming "deep copy is always slow."

### Peak memory risk

If a program holds a large graph and must build a full deep copy **before releasing the old version**, peak memory can spike sharply. In RAM-constrained systems, copying can trigger:

- Allocator failure.
- More frequent garbage collection.
- Increased page faults or paging if working set exceeds RAM.
- Unpredictable API latency.

Do not call `deepcopy` on entire application state on every request just to change one small field, unless measurements and correctness requirements justify it.

## 21. Selective copying and structural sharing

Between the extremes of "share everything" and "deep copy everything" lies **copying only the regions that change**, while keeping parts treated as immutable shared.

### Example: updating one branch of a configuration

```python
original = {
    "service": {"name": "catalog", "timeout": 5},
    "features": {"search": True, "recommend": False},
}

updated = {
    **original,
    "service": {
        **original["service"],
        "timeout": 10,
    },
}

print(original["service"]["timeout"])  # 5
print(updated["service"]["timeout"])   # 10
print(original["features"] is updated["features"])  # True
```

Here:

- `updated`'s outer dict is a new object.
- The `service` dict is a new object isolating the edited branch.
- The `features` dict **remains shared**.

This design is safe for edits on the detached `service` branch, yet if a caller later runs `updated["features"]["search"] = False`, `original` changes too.

### Structural sharing requires an immutability contract

**Persistent data structures** use structural sharing intentionally: creating new versions while reusing unchanged nodes, under rules forbidding in-place edits to shared nodes.

Example of an immutable tree:

```text
Old version:             New version:

        R                       R'
       / \                     /  \
      A   B                   A    B'
         / \                      /  \
        C   D                    C    D'

A and C can be shared; nodes along
the update path must be newly created.
```

With a balanced tree of height `O(\log n)`, a single update may only need `O(\log n)` new nodes under appropriate conditions, instead of copying `O(n)` nodes. Exact cost depends on structure and operation.

### Distinguishing from ordinary shallow copy

A shallow copy of a mutable dict **does not turn nested objects into immutable ones**. Persistent structures intentionally enforce **copy-on-update versioning** to keep shared nodes safe.

If two versions need arbitrary imperative mutation of inner objects independently, structural sharing cannot satisfy that unless backed by COW or tight operation constraints.

## 22. How custom types define copy semantics

Not every Python class wants default `deepcopy` behavior.

Suppose a `Document` object has:

- `_sections`: editable business data that must be separated on clone.
- `_repository`: a shared service/connection pool that **must not be deep-copied like data**.

You can define custom `__copy__` and `__deepcopy__`:

```python
import copy


class Document:
    def __init__(self, sections: list[dict], repository) -> None:
        self._sections = sections
        self._repository = repository

    def __copy__(self):
        # New sections container, yet element dicts remain shared.
        return type(self)(list(self._sections), self._repository)

    def __deepcopy__(self, memo):
        # Register copy in memo before traversing nested objects.
        duplicate = type(self).__new__(type(self))
        memo[id(self)] = duplicate
        duplicate._sections = copy.deepcopy(self._sections, memo)
        duplicate._repository = self._repository
        return duplicate
```

Here, "deep-copying `Document`" is designed to:

- Separate **the `sections` data**.
- Share **the repository** since it is an infrastructure dependency.
- Use the same `memo` to preserve aliasing and prevent infinite recursion across supported related objects.

### This is a business decision, not absolute deep copy

If code assumes `copy.deepcopy(document)` produces a copy detached from **everything**, it may be surprised that both documents still call the same repository. Yet copying a connection pool usually **makes no sense** the way copying a content list does.

To prevent confusion, an API can state explicitly:

```text
clone_document_data():
  - creates an independent copy of document data;
  - continues sharing repository;
  - does not create a transaction or database copy.
```

### Warning about `__new__` and invariants

The example uses `__new__` to allocate the instance before traversing nested data. That bypasses normal `__init__` logic, so **the class author must ensure all fields/invariants are initialized properly**. Types with slots, descriptors, C/native resources, complex subclasses, or mandatory constructors may need different handling.

### Objects that should not be blindly deep-copied

| Object | Why a dedicated contract is needed |
| --- | --- |
| File handle | Has read offset, descriptor ownership, and OS state |
| Socket/connection | Connection and protocol state belong to external resources |
| Lock/condition | Copying lock state does not create a fresh synchronization primitive |
| Thread/task | Execution lifecycle cannot be duplicated like a data list |
| Database transaction | Bound to connection session, consistency, and DBMS |
| Shared cache | May need to stay shared or create a new cache with different policy |
| Object holding callbacks | Correctness depends on referenced functions and environment constraints |

A program may be **unable to copy** such objects or may only share references. Specify clearly what level of copying is supported.

## 23. Case study: editing a shopping cart without corrupting original data

Suppose a storefront UI displays a shopping cart:

```python
cart = {
    "customer_id": "C-101",
    "lines": [
        {"sku": "BOOK", "quantity": 2, "unit_price_minor": 1200},
        {"sku": "PEN", "quantity": 3, "unit_price_minor": 200},
    ],
    "metadata": {"source": "web", "tags": ["new"]},
}
```

The user wants to **test increasing book quantity** and preview the total; if clicking "Cancel," the original cart must remain intact.

### Wrong approach 1: name assignment only

```python
draft = cart
draft["lines"][0]["quantity"] = 5

print(cart["lines"][0]["quantity"])  # 5
```

No copy exists. `draft` and `cart` are the same outer dict.

### Wrong approach 2: shallow copy of outer dict only

```python
draft = cart.copy()
draft["lines"][0]["quantity"] = 5

print(cart["lines"][0]["quantity"])  # 5
```

The outer dict is separate, yet `lines` and line-item dicts remain shared. Setting `draft["lines"] = []` would not modify `cart["lines"]`, yet editing a field inside a line item does.

### Right approach in a simple model: deep copy the data

```python
import copy

draft = copy.deepcopy(cart)
draft["lines"][0]["quantity"] = 5

print(cart["lines"][0]["quantity"])   # 5 if cart was already mutated in prior snippets
print(draft["lines"][0]["quantity"])  # 5
```

**Note on example sequence:** if you actually run all three snippets sequentially on **the same `cart` variable**, the two buggy approaches already mutated `cart` to 5. `deepcopy` cannot roll back to the state before a bug happened. To compare independently, **reinitialize the original data** before each approach.

With a fresh `cart` starting at book quantity 2:

```python
fresh_cart = {
    "lines": [{"sku": "BOOK", "quantity": 2}]
}

draft = copy.deepcopy(fresh_cart)
draft["lines"][0]["quantity"] = 5

assert fresh_cart["lines"][0]["quantity"] == 2
assert draft["lines"][0]["quantity"] == 5
```

This is the desired guarantee: editing the draft leaves **the original data object in memory** unchanged.

### More economical approach: copy only the updated path

Suppose only quantity in the first line changes, without editing `metadata`:

```python
fresh_cart = {
    "customer_id": "C-101",
    "lines": [
        {"sku": "BOOK", "quantity": 2, "unit_price_minor": 1200},
        {"sku": "PEN", "quantity": 3, "unit_price_minor": 200},
    ],
    "metadata": {"source": "web", "tags": ["new"]},
}

draft = {
    **fresh_cart,
    "lines": [
        {**fresh_cart["lines"][0], "quantity": 5},
        *fresh_cart["lines"][1:],
    ],
}

assert draft is not fresh_cart
assert draft["lines"] is not fresh_cart["lines"]
assert draft["lines"][0] is not fresh_cart["lines"][0]
assert draft["lines"][1] is fresh_cart["lines"][1]
assert draft["metadata"] is fresh_cart["metadata"]
```

Here, the first line gets a new object; the remaining lines and metadata are **intentionally shared**. If you later want to edit `tags` or the second line, split that branch before writing too.

### Problems when saving to the database

Even a deep-copied draft **does not make saving safe** if two customers/clerks edit the same order in the database simultaneously:

1. A reads order version 5.
2. B reads order version 5.
3. A saves version 6.
4. B overwrites using data from version 5, losing A's edit.

This is a **lost update** at the storage layer. A practical design can use a `version` column and optimistic concurrency control:

```sql
UPDATE carts
SET payload = :new_payload, version = version + 1
WHERE cart_id = :cart_id AND version = :expected_version;
```

After the statement, the application checks **the number of rows actually updated**: 1 means a row matched the expected version (under appropriate transaction/driver conditions); 0 means the data changed or no longer exists. Do not ignore this distinction.

**Lesson:** deep copy solves **in-memory draft independence**, whereas preventing database overwrites requires **versioning/transaction control**.

## 24. Impact of copying on modules, caches, networks, and databases

### 24.1. Module boundaries and ownership contracts

An API may declare:

```text
get_config() -> Config
```

Users need to know whether the returned `Config` is:

- A reference to shared global configuration?
- A shallow copy of a container?
- A deep copy of mutable fields?
- An immutable snapshot?
- A view tied to a resource?

If the API does not state sharing boundaries, callers can **alter system-wide configuration** merely because they assumed what they received was their own copy.

A clearer interface might be:

```text
get_config_snapshot() -> ImmutableConfig
update_config(command) -> Result
```

It separates **versioned reading** from **controlled updating**. Snapshot independence and concurrency handling still need explicit definition, not just renaming functions.

### 24.2. Caches and shared objects

A cache may hold a `Profile` object. Returning a direct mutable reference to every request:

```python
cached = {"id": "U1", "preferences": {"theme": "light"}}

request_a = cached
request_b = cached

request_a["preferences"]["theme"] = "dark"
print(request_b["preferences"]["theme"])  # dark
```

One request mutated the **shared cached object**; other requests observe edits that never went through the cache update mechanism.

Options:

1. Cache only **immutable values**.
2. Return **defensive copies** to the needed depth.
3. Expose a cache API returning read-only objects or versioned snapshots.
4. Forbid direct mutation; route updates through a single component.

Each option has different CPU, RAM, and complexity costs.

### 24.3. Networks: serialization normally creates format-level values

When sending data over HTTP as JSON, the receiver normally parses it into **objects in another process**. It does not preserve pointer addresses from the sending process's memory.

Example:

```text
Process A:
  object -> JSON bytes -> network

Process B:
  JSON bytes -> new objects per B's parser
```

However, this does not mean all business types or aliasing relationships are preserved. Basic JSON does not directly represent object graphs with shared references; two places pointing to one object on the sender can become two independent objects unless encoded using **explicit reference IDs**.

For graphs, a protocol can use:

```json
{
  "nodes": [{"id": "N1", "name": "Lan"}],
  "left_id": "N1",
  "right_id": "N1"
}
```

The receiver can reconstruct the "two edges to the same node" relationship via ID `N1` instead of relying on sender memory addresses.

### 24.4. Database snapshots do not mean deep-copying objects

A database can use **MVCC (Multi-Version Concurrency Control)** so transactions read data versions consistent with their isolation level. A snapshot query does not necessarily create **deep copies of every object** in application memory; it is a consistency and versioning mechanism at the database layer.

Similarly, **storage backups/snapshots** can use COW or block-level snapshots, with recovery and consistency criteria different from Python's `copy.deepcopy`.

Whenever saying "copy data," always ask:

- **Level:** object, RAM region, virtual page, SQL row, file record, or storage block?
- **Goal:** avoid aliasing, recovery, history, network transfer, or concurrency?
- **Consistency point:** what rules govern visibility of concurrent changes?
- **Durability:** does the copy live only in RAM or survive process shutdown?

## 25. Workflow for choosing the right copy strategy

Instead of reaching for deep copy by reflex, decide based on **what the software must guarantee**.

```mermaid
flowchart TD
    A["Is an independent state needed?"] -->|No| B["Share under an ownership contract"]
    A -->|Yes| C{"Which part will be modified?"}
    C -->|"Outer container only"| D["Shallow copy may suffice"]
    C -->|"A few branches"| E["Copy modified paths + keep shared parts immutable"]
    C -->|"Arbitrary mutable branches"| F["Deep copy or specialized clone design"]
    D --> G{"Are there concurrent writes?"}
    E --> G
    F --> G
    B --> G
    G -->|Yes| H["Add locks / versioning / transactions"]
    G -->|No| I["Test invariants and measure cost"]
    H --> I
    I --> J["Document sharing level and ownership in API"]
```

### Step 1 — Write postconditions for original data

Example:

> "After testing edits on a draft, the original order's state must stay unchanged even when modifying deep into `lines[i].discount`."

This differs from merely "appending an item to the outer list without altering the original list."

### Step 2 — Draw mutable reference paths

Mark:

- Outer containers.
- Nested lists/dicts/objects.
- Objects shared across multiple branches.
- Caches, connections, locks, or uncopyable resources.
- References still held outside the structure being copied.

If only immutable values reside inside, **shallow copy may suffice**. If multiple mutable layers are edited independently, a deeper solution is needed.

### Step 3 — Choose the right mechanism

- **No copy:** when sharing is intentional and all parties obey the contract.
- **Shallow copy:** when modifying only the outer container or elements are immutable.
- **Selective/path copy:** when modifying a few branches while treating the rest as immutable/read-only.
- **Deep copy:** when separating multiple mutable structures that support cloning.
- **COW/persistent structures:** when many versions exist with small changes.
- **Move/ownership transfer:** when one side stops using data after transferring authority.
- **Serialization/DTO:** when moving data across process/system boundaries.

### Step 4 — Handle resources and concurrency separately

Do not try to deep-copy locks/sockets/transactions. Decide whether to **share, create new resources, or omit from the copy** per contract. If concurrent writes exist, add consistent snapshotting or locking; if persisting to a DB, use versioning/transactions as required.

### Step 5 — Test and measure

Check:

1. Does the copy preserve **initial values** properly?
2. Does the outer container have a different **identity** as expected?
3. Are nested objects meant to be separated truly **distinct in identity**?
4. Do intentionally shared parts still **share identity**?
5. Does mutating the copy leave the original unchanged?
6. How are cycles, repeated aliases, or special objects handled?
7. If allocation/copy fails midway, are state and resources kept safe?
8. Are peak RAM and latency acceptable for real data sizes?

**Correct results** and **acceptable cost** are two goals to verify together.

## 26. Common confusions that corrupt data

### "Assigning `b = a` copies it"

False for ordinary Python objects: `b` merely gets another reference path to the object. Check assignment semantics for **the specific language and data type**, especially in C/C++ and Rust.

### "Shallow copy prevents two lists from affecting each other"

True only for **mutating the outer container** in ordinary cases. Nested lists/dicts/objects can remain shared.

### "Deep copy makes every reference path independent"

No. An original graph with two branches pointing to one object can be deep-copied into a new graph that **still has two branches pointing to one new object**, via the memo.

### "Deep copy means every object gets a different address"

No. Immutable values can be reused; resources and custom types have their own clone semantics. What matters is **which mutable parts must be independent**.

### "`copy.deepcopy` can clone anything"

No. File handles, locks, connections, callbacks, and native objects may not be supported or require separate policies.

### "Deep copy is rollback"

No. Deep copy snapshots **the current state**. If the original was already mutated via aliasing, deep-copying afterward does not restore old state. Rollback requires saving earlier versions, transactions, or dedicated history mechanisms.

### "`[[0] * M] * N` creates N independent rows"

No. It can create `N` references to **the same row list**. Editing one cell of the row appears in the other slots too.

### "Tuples or frozen dataclasses are always deeply immutable"

No. The outer container may be unmodifiable, while nested mutable objects can still change.

### "Always calling `copy.deepcopy` is good API design"

No. It can hide unclear ownership contracts, create large copies, and raise RAM/latency. Sometimes you only need to copy one branch or choose immutable structures.

### "Replacing the object via another name mutates the old object"

No. `name = other_object` normally changes only **a name binding**. `name.attr = ...` or `name.append(...)` is what mutates the object the name points to.

### "An array view is like a copy"

No. A view can write directly into the original array's payload. Rules also depend on container: `list` slicing and NumPy basic slicing behave differently.

### "`NewType`, `Protocol`, or type hints solve aliasing automatically"

No. Ordinary type hints describe supported operations and value types, without automatically creating new objects or enforcing exclusive write rights. Ownership type systems provide stronger guarantees in languages that support them.

### "Copying values means thread safety"

No. Snapshotting while another party writes can read inconsistent state; multi-step updates still need synchronization or transactions.

### "COW is built into every multi-referenced object"

No. COW must be implemented at a specific layer such as virtual memory or persistent containers; a shared Python list does not split on write automatically.

### "Serialization equals `deepcopy`"

No. Serialization produces a storable/transmittable representation; it may lose types, cycles, identity, special objects, or connections.

### "Copying a database object means having a backup"

No. An object in RAM may hold only keys and data read at one moment. Backups require **durability, completeness, recovery policies, and consistency** at the storage layer.

### "Seeing `a == b` means memory is separated"

No. Two equal values may be the exact same object. To check Python object identity, use `is`; then inspect **child nodes** depending on your goal.

### "Shallow copy is always `O(1)` because it doesn't deep-copy"

No. Shallow-copying an `n`-element list normally allocates storage and copies `n` references, which is `O(n)` in standard models.

### "Once cloned, the new data has the same security guarantees"

Not automatically. Copies may be placed in less-protected places, live longer, or get logged/dumped. Access control and data-lifecycle policies must cover **every copy**.

### "A `shared_ptr` makes the target object concurrency-safe"

No. Safely managing owner counts does not protect **mutable fields inside the pointed-to object** from races.

## 27. Practice exercises

For each exercise, predict **values**, **identities**, and **which mutable objects remain shared**. When performance or concurrency is involved, state assumptions rather than claiming absolute speeds.

**Exercise 1 — Name assignment.** In Python:

```python
a = [1, 2]
b = a
b.append(3)
```

What is `a`? What is `a is b`?

**Exercise 2 — Equality and identity.** Given `a = [1,2]` and `b = [1,2]` created with two separate literals. What are `a == b` and `a is b`?

**Exercise 3 — Shallow copy of a nested list.** Given `a = [[1], [2]]` and `b = a.copy()`. After `b.append([3])`, what are the lengths of `a` and `b`? After `b[0].append(9)`, what is `a[0]`?

**Exercise 4 — Reassigning an element.** Starting fresh with `a = [[1],[2]]` and `b = a.copy()`. After `b[0] = [7]`, what is `a[0]`? Does `b[0]` share identity with `a[0]`?

**Exercise 5 — Deep copy of a nested dict.** Given `a = {"x": {"count": 1}}` and `b = copy.deepcopy(a)`. After `b["x"]["count"] = 8`, what is `a["x"]["count"]`?

**Exercise 6 — Repeated references.** Given `shared = []`; `a = [shared, shared]`; `b = copy.deepcopy(a)`. What are `b[0] is b[1]` and `b[0] is shared`? Why?

**Exercise 7 — Cycles.** Given `a = []`; `a.append(a)`; `b = copy.deepcopy(a)`. What are `b[0] is b` and `b is a`?

**Exercise 8 — Matrix.** With `m = [[0]*2]*3`, execute `m[1][0] = 5`. What is `m`? Write one line of Python creating three independent rows.

**Exercise 9 — Default parameter.** `def add(x, items=[]): items.append(x); return items` is called as `add(1)` then `add(2)`. What are the two results, and why?

**Exercise 10 — Nested tuple.** Given `inner = {"n": 1}`, `outer = (inner,)`. Is `outer[0]["n"] = 2` valid? Does that mean `outer` is a mutable tuple?

**Exercise 11 — JavaScript spread.** With `a = { profile: { name: "Lan" } }` and `b = {...a}`, after `b.profile.name = "Minh"`, what is `a.profile.name`?

**Exercise 12 — `structuredClone`.** If an object has properties `left` and `right` pointing to the same child object, will `structuredClone` in a supported environment preserve `clone.left === clone.right`? Is the clone's child still the original object?

**Exercise 13 — C and pointers.** Two structs have field `int *p`. After `b = a` and `*b.p = 9`, why can `*a.p` also be 9? When does freeing both pointers risk double free?

**Exercise 14 — C++ `shared_ptr`.** Does copying a `std::vector<std::shared_ptr<Item>>` deep-copy each `Item`? Explain.

**Exercise 15 — Rust `clone`.** Distinguish `Vec<i32>::clone` from `Arc<T>::clone` regarding ownership of newly created vs. shared data.

**Exercise 16 — NumPy view.** Given `a=np.array([1,2,3])`, `b=a[1:]`, then `b[0]=9`. What is `a`? How do you detach the payload for that slice?

**Exercise 17 — Cost.** A Python list holds one million references. Is shallow copy `list.copy()` `O(1)` or `O(n)` in element count? What additional costs can deep-copying a graph incur?

**Exercise 18 — Selective copy.** A dict contains `settings` and `cache`, both mutable dicts. You only need to change `settings["timeout"]` in a new version, while `cache` is specified as read-only. Which copy level should you use and what else must be guaranteed?

**Exercise 19 — Defensive copy.** A class receives a list of endpoints and stores the reference directly. The caller modifies the list afterward. What happens? With immutable string elements, propose a defensive storage approach.

**Exercise 20 — Concurrent snapshot.** One thread modifies two fields of an object while another thread concurrently calls `copy.deepcopy` without a lock. Can you guarantee the copy holds a consistent state? List at least two safeguards.

**Exercise 21 — Cache.** Two requests receive direct references to the same dict in cache. One request mutates a nested dict. What does the other request see, and how should the cache contract change?

**Exercise 22 — Database.** Two users both read version 4 of a record, then both edit and save. Does deep-copying each user's draft prevent lost updates? What is an appropriate control mechanism?

**Exercise 23 — JSON.** Why isn't `JSON.parse(JSON.stringify(obj))` a general deep copy for JavaScript objects containing `Date`, `undefined`, functions, or cycles?

**Exercise 24 — Resource lifecycle.** A class holds `sections` (mutable list) and `connection` (open socket). What should a `clone` operation do with these two fields? Answer by contract rather than blindly cloning the socket.

**Exercise 25 — COW.** A COW snapshot starts cheap yet later writes to most data pages. Why can final RAM/cost increase significantly? Does assignment-based sharing of a Python list trigger COW automatically?

**Exercise 26 — System design.** An API serves application configuration to many plugins. You need plugins to read without modifying global configuration; data may include nested dicts and lists. Propose an interface, copy/immutability strategy, and a test suite verifying the boundary.

## 28. Answers and explanations

### Exercise 1 — Name assignment

`a` becomes `[1, 2, 3]` and `a is b` is **True**. `a` and `b` point to one list; `append` mutates that list in place.

### Exercise 2 — Equality and identity

`a == b` is **True**, because both lists hold equal values in order. `a is b` is **False**, because they were created as two separate lists in the example. Never use `==` to verify whether objects are shared.

### Exercise 3 — Shallow copy of nested list

After `b.append([3])`, `len(a)=2`, `len(b)=3`. After `b[0].append(9)`, `a[0] == [1,9]` because both outer containers still point to the same inner list.

### Exercise 4 — Reassigning an element

`a[0] == [1]`; `b[0] == [7]`. `b[0] is a[0]` is **False**. Assignment only changes the reference inside outer container `b`, without altering the original list held by `a`.

### Exercise 5 — Deep copy of nested dict

`a["x"]["count"]` stays **1**. In this simple dict/list graph, `deepcopy` creates a new outer dict and a new `x` dict; editing the child dict in the copy does not affect the original.

### Exercise 6 — Preserving internal aliasing

`b[0] is b[1]` is **True**, `b[0] is shared` is **False**. `deepcopy` creates one new copy of `shared` and uses memoization to **reuse that same new copy** in both slots of the cloned graph.

### Exercise 7 — Cycles

`b[0] is b` is **True** and `b is a` is **False**. The original graph's cycle is preserved in the copy thanks to memoization.

### Exercise 8 — Matrix

Result:

```python
[[5, 0], [5, 0], [5, 0]]
```

Because all three slots in the outer list reference one row. To create independent rows:

```python
m = [[0] * 2 for _ in range(3)]
```

### Exercise 9 — Mutable default argument

The first call returns `[1]`; the second returns **that exact list**, now `[1,2]`. Note that if you saved `first_result = add(1)`, after the second call `first_result` also shows `[1,2]`. This results from **sharing the default list**. Use `None` as default and create a new list when needed.

### Exercise 10 — Tuple holding a mutable dict

`outer[0]["n"] = 2` is **valid** because it mutates the child dict. `outer` remains a tuple and slot `outer[0]` itself cannot be rebound ordinarily. This is **shallow immutability**, not deep immutability.

### Exercise 11 — JavaScript spread

`a.profile.name` becomes **"Minh"** because spread only creates a new outer object; `b.profile` and `a.profile` still point to the same `profile` object.

### Exercise 12 — Structured clone and repeated references

For plain objects supported by the algorithm, `clone.left === clone.right` is **true**, because two paths pointing to the same child object are preserved. `clone.left !== source.left` is also **true**, because the cloned child is detached from the original object.

### Exercise 13 — Struct containing pointers

Struct assignment copies the **pointer value**, so `a.p` and `b.p` hold the same address; writing through one pointer is observed through the other if memory is valid. If that region was `malloc`ed and each struct `free`s the same address, double free and undefined behavior occur.

### Exercise 14 — C++ `shared_ptr`

Copying the vector creates a new container with copied `shared_ptr`s; they still **co-own each `Item`**. It does not deep-copy `Item`s by default. To create independent `Item`s, clone/construct new objects per type rules.

### Exercise 15 — Rust `clone`

`Vec<i32>::clone` creates a vector with its own element buffer and copies/clones the `i32`s; modifying an element of `b` does not affect `a`. `Arc<T>::clone` increments the owner count of the same allocation without cloning the inner `T`. Distinguish **cloning a value** from **sharing a reference-counted resource**.

### Exercise 16 — NumPy view

After `b = a[1:]` and `b[0] = 9`, array `a` becomes `[1,9,3]` because basic slicing produces a view in the example. To detach the payload, use `b = a[1:].copy()` **before mutating**.

### Exercise 17 — Cost

Shallow-copying a list with one million references is typically **`O(n)`** in element count, not `O(1)`. Deep copy can incur allocations for child containers/nodes, graph traversal, memoization, payload copying, GC work, and higher peak memory.

### Exercise 18 — Selective copy

You can create a new outer dict and a new `settings` dict, then edit `timeout` in the new settings; `cache` continues to be shared if **specified as read-only/immutable for the relevant duration**. Ensure no path mutates `cache`, or use an immutable structure/COW mechanism.

### Exercise 19 — Defensive copy

If the class stores the list directly, calling `append`/`remove` after initialization mutates class state outside the API. With immutable `str` endpoints, store `tuple(endpoints)` and expose only the tuple after validating endpoints.

### Exercise 20 — Concurrent snapshot

You **cannot guarantee** a consistent snapshot when copying can interleave with writes. Hold a shared lock across both updates and snapshots, publish immutable versions atomically via a suitable mechanism, or use transactions/MVCC if data resides in a database.

### Exercise 21 — Shared cache

The other request sees the edit in the nested dict because both reference the cached object. Return immutable snapshots, defensive copies, or forbid mutating returned data and require updates through a version-controlled API. Document **exact sharing level and write authority**.

### Exercise 22 — Database

Deep-copying drafts does not prevent lost updates when both users save from the same version. Use **optimistic concurrency control** with `version` in the update predicate and check affected rows, or use appropriate transactions/locking.

### Exercise 23 — JSON round-trip

It can convert `Date` to string, omit `undefined` properties, omit/fail on functions as ordinary JSON data, and error on cycles; other values have limitations too. Hence it does not preserve **types, identity, and graph structure** in all cases.

### Exercise 24 — Data and resources

You can **clone `sections` to the required independence level** while sharing `connection` under explicit rules or opening a new connection via a factory if business logic needs one. Do not automatically deep-copy a socket. The API must document who owns, who closes, whether concurrent use is allowed, and what happens if the connection breaks.

### Exercise 25 — Copy-on-write

If most shared pages/blocks are eventually written, COW must create many separate copies; cumulative RAM and copy cost can approach or exceed eager copying depending on metadata/strategy. Assigning two names to one Python list **does not trigger COW** when the list is mutated.

### Exercise 26 — API for plugins

One design:

1. Interface `get_config_snapshot()` returns a validated **deeply immutable** structure / read-only DTO.
2. Snapshot data is produced under an appropriate consistency mechanism; either deep copy then freeze structures, or use persistent data structures/immutable versions.
3. Plugins have no API to mutate the original object; configuration changes go through `request_config_update(command)` with authorization and validation.

Tests:

- Snapshot has expected values at definition time.
- Outer container cannot be mutated via ordinary APIs.
- Nested lists/dicts cannot be mutated to alter global configuration.
- Creating a new snapshot does not alter older snapshots.
- Valid system updates are versioned and handle concurrency per rules.

If returning only a `tuple` containing dicts, trying to edit a child dict exposes that **deep immutability was not achieved**. Returning only a deep copy lets plugins edit **their own copy** without affecting the original — which can also work if the contract permits independent drafts.

## 29. A small test suite before publishing a copy API

An effective check verifies **both value and identity** after copying. The code below uses a structure with two branches referencing the same mutable object:

```python
import copy


def check_shallow_and_deep_copy() -> None:
    shared = {"score": [10, 20]}
    original = {"left": shared, "right": shared}

    shallow = copy.copy(original)
    deep = copy.deepcopy(original)

    # Outer containers of both copies differ from the original.
    assert shallow is not original
    assert deep is not original

    # Shallow copy keeps references to child dicts.
    assert shallow["left"] is original["left"]
    assert shallow["right"] is original["right"]

    # Deep copy creates new child dicts yet preserves internal aliasing.
    assert deep["left"] is not original["left"]
    assert deep["left"] is deep["right"]
    assert deep["left"]["score"] is not original["left"]["score"]

    # Mutating deep copy does not touch the original.
    deep["left"]["score"][0] = 99
    assert original["left"]["score"] == [10, 20]

    # Mutating via shallow copy affects the shared child object.
    shallow["left"]["score"][0] = 77
    assert original["right"]["score"][0] == 77
    assert deep["right"]["score"][0] == 99


check_shallow_and_deep_copy()
```

This test suite only confirms behavior for **ordinary dicts/lists/ints** under Python semantics. It does not prove that `deepcopy` on a class holding sockets, locks, or custom logic produces an independent copy in every respect.

### Contract-driven testing mindset

When an API promises `clone()` returns an "independent copy," specify concretely:

- Independence of **the outer container**, or of **all nested mutable objects**?
- Does it preserve **internal aliasing relationships** in the graph?
- Does it keep **caches, connections, callbacks, or shared resources** shared?
- Does the result have **the same type, schema, and initial values**?
- If cloning fails partway, does it **clean up memory/resources** or preserve original state?
- Is it a **consistent snapshot** under concurrent writers?

A contract that cannot be tested clearly is usually a sign the word "copy" is being used **too vaguely**.

## 30. Checklist for choosing copy depth and managing shared data

Before writing `copy`, `deepcopy`, or passing an object to another component, ask:

1. **Where does the real data live?** In Python objects, C memory, NumPy arrays, caches, databases, files, or shared memory?
2. **Are we binding a name, creating a container, cloning a payload, or transferring ownership?** Do not infer meaning mechanically from syntax.
3. **Which mutable objects exist?** Lists, dicts, class instances, buffers, sockets, connections?
4. **How many reference paths reach them?** Do two keys point to the same object? Are external references kept outside the graph?
5. **Are we mutating only the outer container or deep inside elements?** This decides whether shallow copy suffices.
6. **Are there cycles or repeated aliases?** Does the clone algorithm use a memo and preserve desired identity relationships?
7. **Are there uncopyable components?** Locks, threads, files, network handles, transactions, callbacks?
8. **Who is permitted to modify data after copying?** Is there a clear ownership/read-only policy?
9. **Must the copy preserve schema, types, or prototypes?** Do serialization or structured clone satisfy that?
10. **Can immutable values replace repeated copying?** Is shallow or deep immutability needed?
11. **Can only the modified branch be copied?** Do structural sharing or COW fit the update pattern?
12. **Do multiple threads/processes write concurrently?** Does copying need locks, version checks, or transactions for a consistent snapshot?
13. **Does the data belong to a shared cache?** Is the API returning raw mutable objects to callers?
14. **Is there a database lost-update risk?** Deep-copying a draft does not replace optimistic locking or transactions.
15. **Does copying duplicate sensitive data?** Do access-control and lifecycle policies cover every copy?
16. **How large is the copy?** Are `O(n)`/`O(V+E+B)` costs and allocation counts within time/RAM budgets?
17. **Does peak memory exceed limits?** Must both old and new graphs coexist during cloning?
18. **Have `==` and `is` been checked for the right purposes?** Value equality does not prove identity independence.
19. **Are there tests for deep mutation, cycles, and failure paths?** At least test the mutable branches the API promises to detach.
20. **Has the copy contract been measured and documented?** Do users know which parts stay shared and when data can change?

### Quick reference table

| Strategy | Newly created | Kept shared | Use when |
| --- | --- | --- | --- |
| Reference assignment | Does not necessarily create new data | Same object | Want intentional sharing/joint access |
| Shallow copy | Outer container/top-level per type | Referenced child objects | Modifying only outer container or elements are immutable |
| Deep copy | Recursively cloned supported components | May share immutables/resources per contract; internal aliases within clone | Need to separate multiple mutable branches |
| Selective copy | Branches along update path | Unmodified branches | Drafts/snapshots with local edits, other data read-only |
| Copy-on-write | Initially minimal; writes allocate separate blocks | Unwritten blocks | Many reads, few edits |
| Immutable/persistent state | New versioned state per rules | Shared immutable nodes | History, undo, concurrent reads, state management |
| Move/transfer | May avoid copying payload | Usage rights transferred to receiver | Want to avoid copying and manage ownership |
| Serialization | Byte/format representation; receiver reconstructs per schema | Does not preserve RAM pointers/identity by default | Files, networks, cross-language communication |

### Lesson summary

**Shallow copy** creates a new outer layer while typically keeping **references to nested elements**. **Deep copy** attempts to create separate copies for mutable parts of the **object graph**, while potentially preserving internal aliasing and following per-type rules. **Name assignment** merely adds another reference path, whereas **copy-on-write, immutable structures, and ownership transfer** are distinct strategies that can reduce copying costs.

No single option is best for all data. To protect correctness, establish **which objects are shared, who may mutate, whether snapshots are consistent, and what copy depth the API guarantees**. To protect performance, consider **object counts, bytes copied, lifetimes, and peak memory**. Mastering both views lets you modify data structures, design modules, handle concurrency, and exchange data across systems without a small edit unexpectedly rippling into unrelated parts.
