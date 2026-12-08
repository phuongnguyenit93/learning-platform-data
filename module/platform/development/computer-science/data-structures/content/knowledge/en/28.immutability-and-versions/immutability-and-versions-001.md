# Structural Immutability After Creation and Immutability of Inner Elements

A data structure is called **immutable** when its state cannot be modified after creation. Instead of modifying an existing list, tree, or map directly, an update operation creates a new version containing the result; the old version remains intact. This organization allows multiple parts of a program to read data concurrently without worrying that another place will silently mutate it.

It is important to distinguish between two things often loosely called "immutability." **Structural immutability** means that the set of elements, their order, or the links of a container do not change. **Element immutability** means that the objects referenced by the container themselves cannot change. A tuple can be structurally immutable while still containing a mutable list. Therefore, an immutable container does not necessarily form a deeply immutable value.

This lesson belongs to the **Immutability and Versions** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while teaching invariants, operations, and time/space complexity to choose the right structure. This lesson focuses on **structural immutability after creation and immutability of inner elements**, along with aliasing, version-creating updates, and structural sharing across versions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain data immutability and distinguish it from algorithmic invariants.
2. Distinguish structural (container) immutability from the immutability of inner elements.
3. Identify shallow immutability and deep immutability.
4. Explain why an immutable container can still observe changing data.
5. Analyze aliasing and the impact of multiple variables referencing the same object.
6. Distinguish in-place updates from updates that create a new version.
7. Describe persistent data structures and structural sharing.
8. Implement a simple immutable linked list in Python.
9. Explain path copying when updating a branch of an immutable tree.
10. Evaluate the time, memory, and trade-offs of immutable structures.
11. Determine when deep freeze, snapshots, or copy-on-write are needed.
12. Choose an immutable or mutable structure suited to a problem.

## 2. What Is Data Immutability?

An immutable object has its state fixed after creation. If a different value is desired, the program creates another object:

```text
Version V0: [10, 20, 30]
          |
       update index 1 to 99
          |
          v
Version V1: [10, 99, 30]

V0 is still [10, 20, 30]
```

With mutable data, an operation can modify the very object referenced by many places. With immutable data, an update is modeled as a transformation from an old value to a new value.

This does not mean a program cannot change state. The program can still reassign a variable to a new version:

```python
values = (10, 20, 30)
next_values = values[:1] + (99,) + values[2:]

print(values)       # (10, 20, 30)
print(next_values)  # (10, 99, 30)
```

The variable `values` is not modified; `next_values` points to the new value.

## 3. Data Immutability Differs from Algorithmic Invariants

In data structures, the word "invariant" also means a condition that must always hold true throughout operations, for example:

- In a min-heap, the key at a parent node is no greater than the keys of its children.
- In a BST, every key in the left subtree is smaller than the node's key according to the ordering convention.
- In a queue, elements are dequeued in FIFO order.

Those are **algorithmic/structural invariants**: conditions that operations must preserve. A mutable heap still has a heap invariant; it is allowed to swap elements, but after each operation it must restore the heap order.

In contrast, **immutability** is a property concerning the ability to change state after creation. An immutable tree does not modify old nodes when inserting; it creates a new version of the tree while preserving the nodes of the previous version.

The two concepts are related but not synonymous:

| Concept | Question to answer | Example |
|---|---|---|
| Structural invariant | What condition must always hold? | Heap parent ≤ child |
| Immutability | Can the old object be modified after creation? | Tuple forbids reassigning elements |
| Persistence | Is the old version still usable after an update? | Two roots share unchanged tree branches |

## 4. Two Layers of Immutability to Distinguish

A structure typically has at least two layers:

**Container layer (outer structure)**

- Which elements are inside the container?
- Does the order of elements change?
- Do links between nodes change?
- Can elements be added, removed, or replaced?

**Element layer (inner objects)**

- Can the value of each element be modified?
- Can the object's attributes change?
- Does the object hold references to other mutable data?
- Can another place modify an object held by the container?

For example, a tuple forbids replacing the element at index 0, but if that element is a list, the contents of the list can still change.

## 5. Four Combinations of Container and Elements

| Container | Elements | Example | Deeply immutable? |
|---|---|---|---|
| Mutable | Mutable | list containing modifiable objects | No |
| Immutable | Mutable | tuple containing a list or mutable object | No |
| Mutable | Immutable | list of integers or strings | No; the container can still change |
| Immutable | Immutable | tuple of immutable integers/strings | Yes, if the entire reference graph is immutable |

"Deep immutability" requires examining every object reachable from the container, not just the outermost layer. If an element holds a reference to another mutable object, that object is also within scope.

## 6. Shallow Immutability: Immutable Container, Mutable Elements

In Python, a tuple is a structurally immutable container:

```python
items = ([1, 2], [3, 4])

# Cannot replace an element of the tuple:
# items[0] = [9, 9]  # TypeError

# But we can mutate the list that the tuple references:
items[0].append(5)

print(items)
# ([1, 2, 5], [3, 4])
```

The tuple still holds the same two references in the exact same order, but the first list object has changed its contents. This is **shallow immutability**: the container layer forbids modifying the structure directly, while the inner objects remain mutable.

Similarly, a `@dataclass(frozen=True)` prevents reassigning fields, but does not automatically freeze the objects referenced by those fields.

## 7. Example: A Frozen Dataclass Is Not a Deep Freeze

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class UserProfile:
    user_id: int
    tags: list[str]


profile = UserProfile(7, ["student"])

# Cannot reassign a field:
# profile.user_id = 8  # FrozenInstanceError

# But the tags list is still mutable:
profile.tags.append("mentor")
print(profile.tags)
# ["student", "mentor"]
```

`frozen=True` protects against field reassignment on the instance via the dataclass mechanism; it does not convert a list into a tuple, nor does it protect objects referenced by fields. When designing an API, the label `frozen` is not enough to conclude that the data is deeply immutable.

## 8. Aliasing: Multiple Variables Referencing One Object

Aliasing occurs when multiple variables or containers hold references to the same object:

```python
source = [1, 2]
alias = source

alias.append(3)

print(source)  # [1, 2, 3]
```

No copy is created in the assignment `alias = source`. Both names point to the same list. Therefore, changes through one name are observed through the other.

Aliasing becomes harder to spot when references lie deep inside a structure:

```python
shared_tags = ["new"]
left = (shared_tags,)
right = (shared_tags,)

shared_tags.append("reviewed")

print(left)   # (["new", "reviewed"],)
print(right)  # (["new", "reviewed"],)
```

Both tuples are structurally immutable, yet both observe the same mutable list. Freezing the container does not eliminate aliasing of its elements.

## 9. In-Place Updates vs. Version-Creating Updates

There are two ways to model an update operation:

| Approach | Behavior | Old version |
|---|---|---|
| In-place mutation | Modifies the existing object | Changed |
| Immutable update | Creates an object representing the new state | Preserved |

Example with a list:

```python
mutable_values = [4, 8, 12]
mutable_values[1] = 80
# The original list itself has changed.

immutable_values = (4, 8, 12)
updated_values = (
    immutable_values[:1] + (80,) + immutable_values[2:]
)
# immutable_values is still (4, 8, 12).
```

An immutable update does not require copying everything. Persistent data structures can share unchanged parts between old and new versions.

## 10. Deep Immutability

A deeply immutable value must satisfy:

1. Elements cannot be added, removed, reordered, or have links replaced in the container after creation.
2. All referenced elements are also immutable.
3. Objects nested further inside elements remain immutable.
4. There is no reference path allowing external code to mutate internal state.

A simple example of deeply immutable data in Python:

```python
record = (
    42,
    "active",
    ("math", "algorithms"),
    frozenset({"reader", "editor"}),
)
```

The components here are integers, strings, tuples, and frozensets; they are all immutable. If the tuple contained a mutable custom object, the deep immutability conclusion would no longer hold.

Deep immutability is a property of the entire reachable object graph, not a single configuration flag.

## 11. Converting Mutable Data to an Immutable Representation

An application may need to accept a list/dict from outside and create an immutable snapshot. For data consisting only of primitives and standard containers, recursive conversion can be used:

```python
def deep_freeze(value):
    if value is None or isinstance(value, (bool, int, float, str, bytes)):
        return value

    if isinstance(value, bytearray):
        return bytes(value)

    if isinstance(value, (list, tuple)):
        return tuple(deep_freeze(item) for item in value)

    if isinstance(value, (set, frozenset)):
        return frozenset(deep_freeze(item) for item in value)

    if isinstance(value, dict):
        return frozenset(
            (deep_freeze(key), deep_freeze(item))
            for key, item in value.items()
        )

    raise TypeError(
        f"Unsupported mutable or custom type: {type(value).__name__}"
    )


source = {
    "name": "Ada",
    "scores": [90, 95],
    "labels": {"math", "science"},
}
snapshot = deep_freeze(source)

source["scores"].append(100)
source["labels"].add("computing")

print(snapshot)
```

This function creates a new representation using tuples/frozensets and retains no references to the original list, set, or dict. It intentionally rejects custom objects without freeze rules. In a general implementation, one must define how to freeze each type, handle reference cycles, preserve dict order if order is significant, and retain required data types.

`frozenset` does not preserve order. If the order of key-value pairs matters, use a tuple of pairs in a deterministic order instead of `frozenset`.

## 12. Copying Does Not Automatically Create Immutability

A copy can be independent at the outer layer while still sharing child objects:

```python
import copy

original = {"scores": [10, 20]}
shallow = original.copy()
deep = copy.deepcopy(original)

original["scores"].append(30)

print(shallow["scores"])  # [10, 20, 30]
print(deep["scores"])     # [10, 20]
```

A shallow copy copies the outer container while keeping references to the inner list. A deep copy attempts to recursively copy the object graph, but:

- Not every object can be copied.
- Some objects intentionally share resources.
- Deep copy takes time and memory proportional to the size of the object graph.
- The copy may still be mutable; copy does not mean immutable.

If the goal is an immutable snapshot, copying must be combined with an appropriate immutable representation.

## 13. Persistent Data Structures and Versions

A **persistent data structure** preserves previous versions after updates. Each update returns a new root or handle. Old versions remain valid and can continue to be queried or used as starting points for another update branch.

```text
                 V0
                /  \
         update A  update B
              /      \
             V1      V2
             |        |
          update C  update D
             |        |
             V3      V4

V1 and V2 are both created from V0.
V3 and V4 are two independent history branches.
```

This is a natural representation for undo/redo, edit history, configuration snapshots, and queries that need to inspect state at an earlier point in time.

Persistent does not mean every version is copied in full. Versions can share unchanged parts of the structure.

## 14. Structural Sharing

**Structural sharing** is a technique where a new version reuses immutable nodes or data regions from an old version.

For example, an immutable linked list:

```text
V0: A -> B -> C -> D

prepend X:
V1: X -> A -> B -> C -> D
     \_____________________/
       shares suffix A-B-C-D
```

Only node X needs to be created; the A-B-C-D part is shared. Because the old nodes are immutable, sharing causes no conflicts where one version mutates another version's nodes.

If a structure shares mutable nodes, one version can accidentally alter another version. Therefore, safe structural sharing relies on the immutability of the shared parts.

## 15. Path Copying When Updating a Tree

In an immutable search tree, when changing a key, only the nodes on the path from the root to the update location need to be recreated. Subtrees not on the path are shared.

Example:

```text
Before:
          8
        /   \
       3     12
      / \    / \
     1   6  10  14

Creating a new version when replacing node 6:
          8'             node 8 is recreated
        /    \
       3'     12         right subtree is shared
      / \    /  \
     1   6' 10  14

Nodes 12, 10, 14 are unchanged and thus shared.
```

When the tree is balanced, a path-copying update creates O(log U) nodes per operation, where U is the number of keys. If the tree is skewed, the path can be O(U) long. Balancing an immutable tree requires recreating nodes affected by rotations or splits/merges, while still keeping nodes outside the update region unchanged.

## 16. Implementing an Immutable Linked List

A singly linked list is an easy example to observe structural sharing. Each node holds a value and a reference to the next node. We use a frozen dataclass so that neither field can be reassigned after the node is created.

```python
from dataclasses import dataclass
from typing import Generic, Iterator, Optional, TypeVar


T = TypeVar("T")


@dataclass(frozen=True)
class Cons(Generic[T]):
    value: T
    next: Optional["Cons[T]"] = None


def prepend(value: T, tail: Optional[Cons[T]]) -> Cons[T]:
    return Cons(value, tail)


def head(node: Optional[Cons[T]]) -> T:
    if node is None:
        raise IndexError("empty list")
    return node.value


def tail(node: Optional[Cons[T]]) -> Optional[Cons[T]]:
    if node is None:
        raise IndexError("empty list")
    return node.next


def get(node: Optional[Cons[T]], index: int) -> T:
    if index < 0:
        raise IndexError("negative index")

    current = node
    for _ in range(index):
        if current is None:
            raise IndexError("index out of range")
        current = current.next

    if current is None:
        raise IndexError("index out of range")
    return current.value


def replace_at(
    node: Optional[Cons[T]], index: int, value: T
) -> Cons[T]:
    if index < 0 or node is None:
        raise IndexError("index out of range")

    if index == 0:
        return Cons(value, node.next)

    return Cons(node.value, replace_at(node.next, index - 1, value))


def iter_values(node: Optional[Cons[T]]) -> Iterator[T]:
    current = node
    while current is not None:
        yield current.value
        current = current.next
```

`replace_at` creates new nodes from the head of the list to the position to be replaced. The suffix after that position is shared because `node.next` references the old chain of immutable nodes.

## 17. Observing Two Coexisting Versions

```python
v0 = None
for value in reversed([10, 20, 30, 40]):
    v0 = prepend(value, v0)

v1 = prepend(5, v0)
v2 = replace_at(v0, 1, 99)

print(list(iter_values(v0)))  # [10, 20, 30, 40]
print(list(iter_values(v1)))  # [5, 10, 20, 30, 40]
print(list(iter_values(v2)))  # [10, 99, 30, 40]
```

`v1` shares the entire `v0` list as its suffix. `v2` recreates the first two nodes (10 and 99), then shares the suffix starting at 30. All three versions can be read independently.

Note: a frozen dataclass only makes the node shallowly immutable. If `value` is a list or mutable object, anyone holding a reference to `value` can still mutate it. To guarantee deep immutability, the value `T` must also be immutable or copied/frozen upon insertion into the structure.

## 18. Implementing Path Copying for an Immutable Search Tree

The following example is an immutable BST representing a set of unique integers. When inserting, the function returns a new root; nodes not on the search path are shared with the old version.

```python
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class BSTNode:
    key: int
    left: Optional["BSTNode"] = None
    right: Optional["BSTNode"] = None


def bst_contains(node: Optional[BSTNode], key: int) -> bool:
    current = node
    while current is not None:
        if key == current.key:
            return True
        if key < current.key:
            current = current.left
        else:
            current = current.right
    return False


def bst_insert(node: Optional[BSTNode], key: int) -> BSTNode:
    if node is None:
        return BSTNode(key)

    if key == node.key:
        return node

    if key < node.key:
        new_left = bst_insert(node.left, key)
        if new_left is node.left:
            return node
        return BSTNode(node.key, new_left, node.right)

    new_right = bst_insert(node.right, key)
    if new_right is node.right:
        return node
    return BSTNode(node.key, node.left, new_right)


def inorder(node: Optional[BSTNode]):
    if node is None:
        return
    yield from inorder(node.left)
    yield node.key
    yield from inorder(node.right)
```

This BST is not self-balancing. For a balanced tree, `bst_contains` and `bst_insert` take O(log U); in the worst case of a skewed tree, they take O(U). `bst_insert` creates new nodes along the path and shares the remaining subtrees. An immutable AVL or red-black tree needs additional logic to recreate nodes during rotations to maintain balance.

## 19. A New Version Does Not Mean a Full Copy

Suppose a structure has U elements. If every update copies everything, we get:

- Version creation time O(U).
- Additional memory O(U) for each live version.

With a persistent structure using structural sharing, the cost usually depends on the changed portion of the structure:

| Structure | Version-creating update | Typically shared part |
|---|---:|---|
| Immutable linked list | prepend O(1), replace O(U) | Unchanged suffix |
| Immutable BST | O(h) new nodes | Subtrees off the update path |
| Persistent balanced tree | Typically O(log U) new nodes | Most of the tree unaffected |
| Persistent vector trie | Typically O(log_B U) new nodes | Unchanged vector branches |

`h` is tree height; `B` is the branching factor of the vector trie. Exact costs depend on the variant and operation.

## 20. Types of Persistence

Persistence can be classified by how versions are allowed to be updated:

- **Ephemeral:** only the current state is kept; updates replace the old state.
- **Partially persistent:** any created version can be queried, but new versions can only be created from the latest version.
- **Fully persistent:** any old version can be queried and updated to create a new version, forming a branching history.
- **Confluently persistent:** in addition to branching, two versions can be merged into a new version (if the structure supports a well-defined merge operation).

Partially persistent structures allow keeping history for reading but disallow branching updates from an older version. An immutable linked list with `prepend` supports creating multiple branches from any old head, making it a simple example of a fully persistent structure. Not every persistent structure supports merging two versions; confluent persistence is a stronger requirement.

## 21. Copy-on-Write and Immutable Updates

**Copy-on-write (COW)** defers copying until a party attempts to write to the data. Multiple versions can initially share the same memory region; before writing, the system creates a copy to isolate the change.

Key differences:

| Immutable/persistent | Copy-on-write |
|---|---|
| API forbids mutating published state | Can share memory and copy only on write |
| New version is an explicit result of an update | Copying may be performed by the runtime/OS |
| Structural sharing relies on immutable nodes | Sharing is protected by the COW mechanism |
| Easy to reason about when all references are immutable | Must account for copy cost and trigger points |

COW is a memory-management technique; it does not automatically guarantee a deeply immutable object graph. If a data region is shared via a mutable pointer outside the COW mechanism, unexpected mutations can still occur.

## 22. Benefits of Immutability

**Easy to reason about:** once a version is created, read results cannot be altered by another function mutating the underlying data.

**Safe sharing:** multiple threads or tasks can read the same immutable structure without needing locks solely to prevent mutating that data. Creating a new version still needs to be safely published according to the language/runtime memory model.

**Snapshots and history:** undo/redo, audit logs, and point-in-time queries can hold onto version roots.

**Caches and hash keys:** deeply immutable values can be hashed stably, making them suitable as keys in maps or caches. A container that is only shallowly immutable while holding mutable elements usually cannot be used safely as a hash key.

**Reproducibility:** the same input version and the same pure operation produce the same result, making testing and replay easier.

## 23. Costs and Limitations

Immutability is not free:

- Creating new versions can allocate nodes and put pressure on the garbage collector.
- Persistent structures may require more pointers and metadata than in-place mutable structures.
- Some sequential operations, such as accessing the i-th element in a linked list, remain O(i).
- If too many versions are retained, shared nodes remain alive and memory is not reclaimed.
- Deep freeze or deep copy can cost O(S), where S is the number of objects in the reference graph.
- Updating many elements at once can be more expensive than batch mutation on a mutable structure.

Choose immutability when the benefits of snapshots, sharing, history, or predictability outweigh the cost of version creation.

## 24. Hashability and Keys in Hash Tables

A key in a hash table needs a stable hash for the entire duration it is stored. If a mutable object changes a field participating in its hash calculation after being inserted, it may end up in a bucket that no longer matches its current hash.

Conceptual example:

```text
hash(key) = 17
key is placed in bucket 17

Later, a field used for hashing changes:
hash(key) = 42

Looking up via bucket 42 may fail to find the object sitting in bucket 17.
```

Therefore, keys should generally be deeply immutable values or have hashes based on immutable fields. A Python tuple is hashable only if all elements inside it are hashable; a tuple containing a list cannot be used as a dict key.

Not every immutable object is automatically hashable. Hashability and immutability are related, but they are two separate language contracts.

## 25. Immutability Across Programming Languages

Different languages have different mechanisms:

| Language | Common mechanism | Limitations to remember |
|---|---|---|
| Python | tuple, frozenset, frozen dataclass | tuple/frozen dataclass can contain mutable objects |
| JavaScript | Object.freeze() | Shallow freeze by default; child objects can still change |
| Java | final fields, record, unmodifiable collections | `final` fixes the reference; referenced objects are not guaranteed immutable |
| C++ | const, shared_ptr<const T> | Constness depends on access path and member types; proper deep const design is needed |
| Rust | immutable bindings and `&T` borrows | Interior mutability like `Cell`/`RefCell` still allows mutation via specialized APIs |

Do not infer deep immutability from a single keyword such as `final`, `const`, `frozen`, or `freeze`. Always check all references and the API contract.

## 26. Common Mistakes

| Mistake | Consequence | Proper approach |
|---|---|---|
| Assuming a tuple makes all elements immutable | Child objects still change | Check the entire object graph |
| Assuming a frozen dataclass is deeply immutable | Lists/dicts in fields remain mutable | Use immutable types or freeze/copy inputs |
| Confusing assignment with copying | Multiple variables alias one object | Distinguish reference, shallow copy, and deep copy |
| Sharing mutable nodes across versions | Mutating one version alters another | Only structurally share immutable nodes |
| Deep copying and calling it immutable | The copy can still be mutated | Convert to an immutable representation |
| Using mutable objects as hash keys | Hash/bucket inconsistency | Use keys immutable across hashed fields |
| Keeping all versions forever | Memory grows despite shared nodes | Define snapshot lifecycles and reclaim versions |
| Thinking persistent is always O(log U) | Linked lists or skewed trees can be slower | Analyze by height and structure type |
| Thinking COW and persistent are identical | Missing copy triggers on write | Distinguish immutable APIs from page/buffer management |
| Ignoring reference cycles during deep freeze | Infinite recursion or error | Use memoization/ID tracking or reject cyclic graphs |
| Calling a container immutable while exposing mutable references | External code mutates internal state | Defensive copy or return immutable view/value |

## 27. Practice Exercises

**Exercise 1 — Classification.** Is a tuple containing a list structurally immutable or deeply immutable?

**Hint:** A tuple is structurally immutable; the inner list is still mutable, so it is not deeply immutable.

**Exercise 2 — Aliasing.** After the assignment `b = a` where `a` is a list, will appending via `b` appear when reading `a`?

**Hint:** Yes, because both names reference the same list.

**Exercise 3 — Frozen dataclass.** Why can a list field still be mutated inside a `frozen=True` dataclass?

**Hint:** Frozen blocks field reassignment, not freezing the object referenced by the field.

**Exercise 4 — Deep freeze.** Can a tuple containing only integers, strings, and frozensets be deeply immutable?

**Hint:** Yes, if all elements and all nested values inside are immutable.

**Exercise 5 — Copy.** How does a shallow copy differ from a deep copy?

**Hint:** A shallow copy creates a new outer container but shares child objects; a deep copy recursively copies according to library rules.

**Exercise 6 — Persistence.** Why does a persistent structure preserve old versions after an update?

**Hint:** Updates create new nodes/paths without modifying old nodes.

**Exercise 7 — Structural sharing.** When prepending to an immutable linked list, which part can be shared?

**Hint:** The entire old list becomes the suffix of the new version.

**Exercise 8 — Path copying.** Updating a leaf in a balanced BST creates how many new nodes in big-O terms?

**Hint:** O(log U) nodes on the path from root to leaf.

**Exercise 9 — Hash key.** Why is a mutable key dangerous in a hash table?

**Hint:** Changing a field involved in hashing can cause the new hash to no longer match the old bucket.

**Exercise 10 — COW.** When does COW typically copy?

**Hint:** When a party attempts to write to a shared region.

**Exercise 11 — Versioning.** How does fully persistent differ from partially persistent?

**Hint:** New versions can be created from any old version, creating a branching history.

**Exercise 12 — Design.** A system needs multi-step undo and must allow users to open two edit branches from the same snapshot. Which property should be considered?

**Hint:** A persistent structure, or even better, a fully persistent one with structural sharing.

## 28. Immutable Data Design Checklist

Before publishing a structure as immutable, check:

1. **Container:** can elements be added, removed, or replaced after creation?
2. **Elements:** are the inner elements mutable?
3. **Nested references:** do elements point to deeper mutable objects?
4. **Aliasing:** are there external references to internal state?
5. **Construction:** are inputs copied or frozen when needed?
6. **Accessors:** do getters directly return mutable references?
7. **Updates:** do operations create a new version or mutate in place?
8. **Sharing:** are nodes shared between versions truly immutable?
9. **Version lifetime:** when can old snapshots be freed?
10. **Hashing:** are fields involved in equality/hash stable?
11. **Concurrency:** is publishing a new root/version safe according to the runtime?
12. **Cycles:** does deep freeze/copy handle cyclic reference graphs?
13. **Complexity:** how many new nodes does an update create?
14. **Memory:** how much does structural sharing save compared to full copy?
15. **Interop:** do the language/libraries provide shallow or deep freeze mechanisms?
16. **Workload:** are snapshots, undo, caching, or read sharing worth the cost?

## 29. Summary

**Structural immutability and immutability of inner elements are two different requirements.** A tuple or frozen dataclass can prevent container modifications while still referencing mutable lists, dicts, or objects. To achieve deeply immutable data, the entire object graph must be protected, aliasing must be controlled, and no references capable of mutating internal state may be exposed.

With persistent data structures, updates create new versions while old versions continue to exist. Structural sharing and path copying reuse unchanged nodes, reducing costs compared to full copying. An immutable linked list can prepend in O(1); a persistent balanced tree typically creates O(log U) nodes per update. In return, immutable structures can incur extra allocations, pointers, and memory if many versions are retained.

Distinguish immutability from algorithmic invariants, shallow copy from deep copy, and persistent updates from copy-on-write. **A structure is only safe to share as an immutable value when both the container and all data it references are protected from unexpected modification.**
