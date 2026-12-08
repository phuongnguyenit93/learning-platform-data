# Distinguishing Immutable Structures from Read-Only Views

> **Chapter:** Immutability and Versions
> **Module:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

An **immutable** data structure retains its value after creation. When a change is needed, the program creates a new version; the old version stays intact. A **read-only view** only restricts the operations that the holder of the view is allowed to call. The object or memory behind the view can still be modified through another reference.

The two concepts may look similar because both prevent a piece of code from writing data directly. However, they provide different guarantees. Immutability concerns the state and lifecycle of the data itself; a read-only view concerns access permissions through a specific reference path.

This lesson places this distinction in the context of data structures in `COMPUTER_SCIENCE_DATA_STRUCTURES`: arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. We will examine aliasing, ownership, versions, structural sharing, time/memory complexity, and the impact on correctness when multiple parts of a program read data concurrently.

## 1. The Two Concepts and Their Guarantees

### 1.1. Immutable Structure

An immutable structure has an abstract value that does not change after creation. If an operation requires an update, it returns a new structure:

- The old version continues to represent the old value.
- The new version represents the value after the update.
- A reference to the old version does not suddenly see new contents.
- Versions can share unchanged parts of the data.

For example, the tuple `(4, 7, 9)` does not allow reassigning the element at index 1. To replace 7 with 8, a new tuple `(4, 8, 9)` is created. The original tuple remains `(4, 7, 9)`.

### 1.2. Read-Only View

A read-only view is an interface or reference that permits reading while providing no write operations. It can simply be a wrapper around a data region owned by another object.

For example, a read-only view of a list may reject `append`, `remove`, or element assignment. Nevertheless, the owner of the list can still mutate the underlying list. The view will then see the new contents if it is a live view.

### 1.3. Core Differences

| Question | Immutable structure | Read-only view |
|---|---|---|
| What is guaranteed? | The value of the structure does not change | Cannot write through that view |
| Who can mutate the backing data? | No one is allowed to change a published value | The owner or an alias with write access still can |
| Reading after another alias writes | The immutable value remains as before | May see new data |
| Does it create a copy? | Not required; can share immutable nodes | Usually not; the view typically points to original data |
| Does it have stable versions? | Yes, each version retains its own value | Not necessarily |
| What is it used for? | Stable snapshots, safe sharing, preserving history | Restricting write access, exposing a read API |

Rule of thumb: **immutability is a guarantee about the data; read-only is a restriction on write permissions through a reference**.

## 2. Aliasing and Ownership

Aliasing occurs when multiple variables or objects reference the same data region. This is why a read-only view does not by itself make the backing data immutable.

Consider a list `items` and a view pointing to it. If the view lacks mutating methods while the original list can still change, both observe the same data region. The holder of the view cannot write directly, yet can still observe changes made by the owner.

### 2.1. Alias Diagram

```text
owner ───────────────┐
                     v
                [ backing data ]
                     ^
read_only_view ──────┘

owner has write permission.
read_only_view only has read permission.
Both look at the same data region.
```

If the owner modifies the data, the view can observe the new state. Therefore, a read-only view is not synonymous with a snapshot.

### 2.2. Python Example: MappingProxyType Is a Live View

Python's `types.MappingProxyType` creates a read-only view of a dictionary. Assignments through the proxy fail, but changes to the underlying dictionary are reflected in the proxy.

```python
from types import MappingProxyType

source = {"mode": "draft"}
view = MappingProxyType(source)

# Cannot write through the view:
try:
    view["mode"] = "published"
except TypeError:
    pass

# The owner can still modify the underlying dictionary.
source["mode"] = "published"

# The live view observes the new value.
assert view["mode"] == "published"
```

This code shows that the view restricts the view user's write permissions, rather than freezing the underlying dictionary.

### 2.3. Snapshot Using a Shallow Copy

If an independent snapshot of the key set and value mappings at creation time is needed, you can copy the dictionary and wrap the copy:

```python
from types import MappingProxyType

source = {"count": 2}
snapshot = MappingProxyType(dict(source))

source["count"] = 3

assert source["count"] == 3
assert snapshot["count"] == 2
```

`dict(source)` creates a new dictionary. The proxy wraps that copy, so modifying `source` does not affect `snapshot`. However, this is a **shallow copy**: if a value is a list or mutable object, `snapshot` and `source` can still reference the same value object.

## 3. Shallow Immutability and Deep Immutability

A structure can prevent modifying outer slots while still containing mutable objects. In that case, the structure has only *shallow immutability*.

### 3.1. Tuples Do Not Automatically Make Elements Immutable

```python
values = ([1, 2],)

# Cannot replace the reference at index 0:
try:
    values[0] = [8, 9]
except TypeError:
    pass

# But the inner list is still mutable:
values[0].append(3)

assert values == ([1, 2, 3],)
```

The tuple keeps the references at its slots unchanged, but the referenced list object can still change. Thus, this tuple is not a deep snapshot of all the data.

### 3.2. A Frozen Dataclass Can Also Contain Mutable Fields

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    tags: list[str]

settings = Settings(tags=["stable"])

# Cannot reassign the field:
try:
    settings.tags = ["new"]
except AttributeError:
    pass

# But we can mutate the inner list:
settings.tags.append("changed")

assert settings.tags == ["stable", "changed"]
```

`frozen=True` prevents attribute reassignment through the dataclass interface. It does not convert the inner list into a tuple or an immutable structure.

### 3.3. What Conditions Does Deep Immutability Require?

For a value to be *deeply immutable*, all data observable from that value must remain stable:

- Fields and elements cannot be replaced.
- Child objects are also immutable or protected from all aliases that could mutate them.
- No mutable references leak outward.
- Caches or auxiliary state must not alter the observable value.

A practical approach is to build structures from immutable values like numbers, strings, tuples containing only immutable values, and immutable nodes. If mutable objects must be held, clarify the contract: does immutability apply only to the outer wrapper or to the entire object graph?

## 4. Live Views, Snapshots, and Copies

These three concepts are often confused:

- **Live view:** reads the backing data directly; changes by the owner may appear on the very next read.
- **Snapshot:** represents the state at a point in time; subsequent updates do not alter the snapshot.
- **Copy:** a technique for creating a new storage region. A copy can be shallow or deep; copying alone does not guarantee immutability.

| Creation method | Is backing data shared? | Sees subsequent updates from owner? | Deep guarantee? |
|---|---|---|---|
| Live read-only view | Yes | Yes | No |
| Read-only wrapper around a shallow copy | Shares child objects only | Does not see membership/slot changes on original container; may see child object changes | No |
| Deep copy | Does not share objects copied per copy rules | No | Depends on object types and copy rules |
| Immutable structure with structural sharing | Can share immutable nodes | No | Yes, if all observable nodes and payloads are immutable |

### 4.1. Snapshots Do Not Necessarily Require Full Copying

A persistent data structure can create a new version by allocating only nodes on the modified path and sharing the rest. This is *structural sharing*. Because shared nodes are immutable, versions cannot corrupt one another.

Therefore, a stable snapshot does not mean copying every byte. A good persistent design can create snapshots at a lower cost than a full copy.

## 5. Persistent Structures and Versions

Persistent structures preserve old versions after updates. Instead of mutating in place, an operation creates a new root representing the new state. The old root remains valid.

A persistent structure typically relies on immutability and structural sharing. Persistent does not mean every operation always copies all data.

### 5.1. Example: Immutable Linked List

A singly linked list is a simple example. The prepend operation creates a new node pointing to the old head:

```text
Version 0:  20 ──> 30 ──> 40 ──> None
             ^
             |
Version 1:  10 ─┘

Version 2:   5 ──> (head of Version 0)
```

Both new versions share the immutable tail of Version 0. No node in the shared portion is modified.

### 5.2. Implementing a Persistent Linked List in Python

The example uses `slots=True` syntax available since Python 3.10.

```python
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True, slots=True)
class Node:
    value: int
    next: Optional["Node"] = None


def prepend(head: Optional[Node], value: int) -> Node:
    """Create a new version; the old head does not change."""
    return Node(value=value, next=head)


v0 = Node(20, Node(30, Node(40)))

v1 = prepend(v0, 10)
v2 = prepend(v0, 5)

assert v0.value == 20
assert v1.value == 10
assert v2.value == 5

# Both versions share the exact same old tail.
assert v1.next is v0
assert v2.next is v0
```

`Node` is a frozen dataclass, and the payload in the example is `int`, an immutable type. If `value` were a mutable list, the node structure would still be only shallowly immutable; the payload would need protection or an immutable payload should be used.

### 5.3. Cost of Prepend

For a list of n nodes:

| Approach | Time | New memory | Old version |
|---|---:|---:|---|
| Mutate head in place | `O(1)` | `O(1)` | Altered |
| Full copy then prepend | `O(n)` | `O(n)` | Preserved |
| Persistent prepend | `O(1)` | `O(1)` nodes | Preserved, shares tail |

When keeping multiple versions, shared nodes only need to be stored once. Memory grows with the number of newly created nodes still referenced by versions, not necessarily by full size multiplied by version count.

## 6. Copy-on-Write Is Not Synonymous with Immutability

Copy-on-write (COW) defers copying until one party wants to write. Multiple references can share a memory region when only reading; when one party writes, the system creates a copy to isolate the change.

COW can help implement snapshots efficiently, but the COW mechanism itself does not mean objects are always immutable. After splitting, a version may be mutated in place according to its contract.

Distinguish between:

- Persistent immutable: updates create a new version and the old version stays unchanged.
- Read-only view: only restricts write operations through a reference.
- Copy-on-write: shares memory until a write is needed, then copies to isolate the change.

A COW API can provide snapshot semantics, but you must check its specific contract and alias management.

## 7. Read-Only View Examples Across Languages

### 7.1. Java: Unmodifiable View and Immutable Copy

`Collections.unmodifiableList(source)` creates a wrapper that forbids modification through the wrapper. If `source` changes, the wrapper still sees those changes.

```java
List<String> source = new ArrayList<>();
source.add("red");

List<String> view = Collections.unmodifiableList(source);

try {
    view.add("blue"); // UnsupportedOperationException
} catch (UnsupportedOperationException expected) {
    // The view blocks write operations through itself.
}

source.add("green");
assert view.size() == 2; // The live view sees the new element.
```

`List.copyOf(source)` creates a list that cannot be modified by the caller and does not reflect subsequent additions/removals on `source`. However, it is a shallow copy with respect to element references: if the elements are mutable objects, their internal state can still change.

`List.copyOf` has been available since Java 10. The example above assumes the necessary types from `java.util` are imported.

### 7.2. C++: `const` Span Is a Read-Only View

`std::span<const int>` provides a view that forbids writing elements through the span. It does not own the memory and does not freeze the underlying vector.

`std::span` is available since C++20. The example assumes the vector remains alive and does not reallocate while the view is used.

```cpp
#include <cassert>
#include <span>
#include <vector>

std::vector<int> values{1, 2, 3};
std::span<const int> view(values);

// Cannot write through the view:
// view[0] = 9; // compilation error

// The owner can still modify elements:
values[0] = 9;
assert(view[0] == 9);
```

A span also depends on the lifetime of the underlying memory. If the vector is destroyed or reallocates to a new address, the span can become dangling or invalid. Read-only does not equate to ownership or lifetime safety.

### 7.3. Meaning of `const`

In C++, `const` restricts what can be done through a specific access path. It does not automatically guarantee there is no other mutable alias. Similarly, a Java `final` reference only prevents reassigning the reference variable; it does not make the referenced object immutable.

When reading an API, ask: is the object truly immutable, or is there simply a handle that provides no write operations?

## 8. Impact on Correctness and Concurrency

Immutability is useful because readers can rely on the value not changing after receiving a reference. This reduces certain aliasing bugs and makes sharing data between components easier to reason about.

### 8.1. A Read-Only View Can Still Change Between Reads

If one thread holds a live view while another thread modifies the backing collection, a subsequent read may see a different state than the previous read. If a writer and reader run concurrently without proper synchronization, the program can encounter data races, iterator errors, or inconsistent state observations depending on the language and library.

Do not conclude "a read-only API is thread-safe." Write permissions through a view and concurrency safety are two separate issues.

### 8.2. Immutable Snapshots Support Multiple Readers

If a snapshot is truly deeply immutable and safely published across threads, multiple readers can read the same version without needing locks to guard against writes to that data itself, because no valid writes to that version exist.

Even so, immutability does not automatically solve all concurrency issues: creating new versions, publishing references, lazy caches, counters, or auxiliary state still require proper synchronization design.

### 8.3. Versions Enable Consistent Reads

A task can hold version root `V_1` throughout its processing. Meanwhile, a writer creates `V_2` from `V_1` and publishes the new root. Old readers continue reading `V_1`; new readers receive `V_2`. No reader sees half of the old state and half of the new state if all shared nodes are immutable.

## 9. Cost Comparison

| Operation | Read-only live view | Full snapshot copy | Persistent structure |
|---|---:|---:|---:|
| Create view/version | Usually `O(1)` | `O(n)` | Depends on operation; usually copies only path |
| Read element | Per underlying structure | Per underlying structure | Per underlying structure |
| Update backing data | Owner can do it | Does not change snapshot container | Creates a new version |
| Extra memory | Usually `O(1)` | `O(n)` | Number of changed nodes |
| Old value stable | No | Yes for copied container; payload may be mutable | Yes if structure and payload are deeply immutable |
| Writable aliases | Can exist | Can exist in child objects | Must not mutate shared nodes |

Specific costs depend on the structure:

- Copying an array or vector in full typically takes `O(n)` time and memory.
- Deep copying can cost extra proportional to the total size of the copied object graph, not just the number of container elements.
- Persistent linked list prepend takes `O(1)` new nodes.
- Persistent balanced tree updates typically recreate `O(log n)` nodes along the path from root to changed location.
- A live view usually needs only a wrapper or reference pair, but does not provide a stable snapshot.

## 10. Choosing the Right Contract

### 10.1. Use an Immutable Structure When

- Multiple components need to read the same stable version.
- Undo/redo, history, or snapshots are needed.
- You want to prevent one caller from silently mutating another caller's data.
- Structural sharing can be leveraged to reduce version creation costs.
- Easy testing is desired because inputs do not change during processing.

### 10.2. Use a Read-Only View When

- You want to expose internal data without granting mutation rights via the API.
- The backing data is owned by another component.
- Callers accept that the view reflects owner updates.
- You want to avoid copying a large collection just for reading.

### 10.3. Use a Snapshot Copy When

- The caller needs a stable state at a point in time.
- The original collection may change while the caller is processing.
- Copy cost fits the data size.
- Shallow vs. deep copying for payloads must be clarified.

If both stable snapshots and low update costs are needed, consider a persistent data structure. If only restricting write permissions is needed, a live read-only view is usually sufficient and cheaper.

## 11. Common Mistakes

| Confusion | Consequence | How to check |
|---|---|---|
| Treating a read-only view as immutable | Data can change due to owner | Try mutating backing collection then re-read the view |
| Treating a tuple/frozen object as deep immutable | Mutable payload still changes | Inspect the entire object graph |
| Assuming snapshots are always deep copies | Child objects can still be shared | Verify shallow/deep copy contract |
| Assuming `const` protects an object from all aliases | Other aliases can write | Check ownership and aliases |
| Assuming immutable always copies everything | Misses structural sharing | Check which nodes are actually created new |
| Treating read-only as thread-safe | Writer can cause races or changes between reads | Check synchronization and lifetime |
| Using a view after owner frees memory | Dangling reference or access error | Manage lifetime/ownership |
| Using a persistent structure with mutable payloads | Old versions can observe payload changes | Use immutable payloads or copy appropriately |

## 12. Practice Exercises and Hints

**Exercise 1 — Classification.** A wrapper has no `add` method, but the owner still adds elements to the original collection. Is this an immutable structure or a read-only view?

*Hint:* Read-only view; write access is restricted through the wrapper, while the backing collection remains mutable.

**Exercise 2 — Live view.** Why does `MappingProxyType` see updates to the original dictionary?

*Hint:* The proxy holds a reference to that dictionary rather than creating an independent snapshot.

**Exercise 3 — Shallow immutability.** Is a tuple containing a list deeply immutable?

*Hint:* No; the tuple forbids replacing the element reference, but the inner list is still mutable.

**Exercise 4 — Shallow snapshot.** Copy a dictionary and wrap it in a read-only proxy. If a value is a list, what can still change?

*Hint:* The list's contents can change if the copy and the source hold references to the same list.

**Exercise 5 — Persistent list.** Why does prepending to an immutable linked list need only one new node?

*Hint:* The new node points to the old head; the entire tail is shared because it is not modified.

**Exercise 6 — Structural sharing.** What condition allows two versions to share a node?

*Hint:* The node and all data observable through that node must be immutable.

**Exercise 7 — Copy-on-write.** Is COW synonymous with structures always being immutable?

*Hint:* No; it only defers copying until a write occurs. After splitting, a version may be mutable.

**Exercise 8 — Java.** Distinguish `Collections.unmodifiableList(source)` from `List.copyOf(source)`.

*Hint:* The first is a live wrapper; the second is a shallow unmodifiable copy that does not reflect subsequent structural changes to `source`.

**Exercise 9 — C++.** Can a `std::span<const int>` see the original vector change its elements?

*Hint:* Yes, if the memory remains valid; the span only prevents writing through the span itself.

**Exercise 10 — Concurrency.** Why does a thread reading a live view while another thread writes still require synchronization?

*Hint:* The view does not lock backing data and does not create a snapshot; the reader may observe changes or races.

**Exercise 11 — Cost.** For an array of n elements, how much time and extra memory does a full snapshot copy usually take?

*Hint:* `O(n)` for both.

**Exercise 12 — Persistent tree.** If updating one node in a persistent balanced tree, why are usually only `O(log n)` new nodes created?

*Hint:* Only nodes on the path from the root to the update position need to be recreated; other branches are shared.

**Exercise 13 — API design.** When returning an internal collection to a read-only caller, should you use a live view or a snapshot?

*Hint:* It depends on whether the caller needs to see new updates or needs a fixed state at call time.

**Exercise 14 — Checking deep immutability.** State two questions to ask when an object is called immutable.

*Hint:* Are child payloads mutable? Are there any external aliases that still hold permission to mutate observable data?

**Exercise 15 — Choosing a structure.** A system needs to retain multiple configuration versions so running requests read stably, while new requests receive updated configurations. What organization fits?

*Hint:* Use immutable snapshots/persistent versions; publish the new root while keeping old roots for active readers.

---

**Key Points:** An immutable structure guarantees that a version's value does not change; a read-only view only blocks write operations through a single reference. A live view can still see the owner mutate backing data, whereas a snapshot must isolate state at creation time. A shallow copy does not make mutable payloads deeply immutable. Persistent structures preserve old versions by creating new nodes for changed parts and sharing the remaining immutable parts. Clarify ownership, aliases, lifetime, shallow/deep semantics, and concurrency requirements before choosing among immutable structures, read-only views, and snapshot copies.
