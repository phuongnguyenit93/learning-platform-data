# Intrusive Lists and Node Ownership

When implementing an ordinary linked list, we commonly create a `Node` class with `value` and `next`, then place the business object inside `Node.value`. An **intrusive list** takes a different approach: **the list's links live directly inside the business object itself**. For example, a `Task` object directly contains `prev` and `next` fields so a task list can link the `Task` objects directly to one another.

This representation can reduce separate wrapper-node allocations while allowing a known object to be inserted or unlinked with a few link assignments. However, it forces programmers to clarify **who creates and destroys the object, who may edit the links, whether an object currently belongs to any list, and when the object may be moved or reused**.

This lesson belongs to the **Linked Lists** chapter of the data structures module. The content connects knowledge about arrays, linked lists, stacks, queues, hash tables, trees, and heaps through three foundational questions: **which invariants must be preserved**, **how much time and memory operations cost**, and **where data lifetimes are managed**.

After this lesson, you can:

- Distinguish a **non-intrusive** linked list from an **intrusive list** using memory diagrams and code examples.
- Explain the differences among **object ownership**, **list membership**, and **link mutation authority**.
- Implement a small intrusive doubly linked list managing `head`, `tail`, `prev`, `next`, and link state.
- Identify the conditions for O(1) insertion/deletion or repositioning of an element, and why search remains O(n).
- Recognize bugs such as duplicate linking, destroying a node while still linked, unstable node addresses, invalid iterators, and sharing an object across multiple lists.
- Choose an intrusive list when allocation and element-management benefits outweigh ownership complexity.

## 1. What Does "Intrusive" Mean?

Consider a task-management application with `Task` objects.

### Non-Intrusive Linked List

The list stores **wrapper nodes**; each node holds links and points to a `Task`:

```text
head
 |
 v
[ Node A: value ---> Task A, next ] --> [ Node B: value ---> Task B, next ] --> None
   ^ node managed by list              ^ node managed by list
```

Conceptual example:

```python
class Node:
    def __init__(self, value, next_node=None):
        self.value = value      # Could be a Task.
        self.next = next_node

task_a = {"id": 1, "name": "A"}
task_b = {"id": 2, "name": "B"}
head = Node(task_a, Node(task_b))
```

Here, the **list node** and the **task object** are two separate entities. Depending on the API, `Node.value` may hold the object itself, a reference, a pointer, or a copy of the value.

### Intrusive List

The business object itself contains the linking fields:

```text
head
 |
 v
[ Task A: id, name, next ] --> [ Task B: id, name, next ] --> None
  ^ both the task and the linked element
```

```python
class Task:
    def __init__(self, task_id: int, name: str):
        self.task_id = task_id
        self.name = name
        self.next: Task | None = None
```

There is no longer a `Node` object wrapping each `Task`. The list points directly to the `Task` objects, and the links are part of their state.

**This is the meaning of "intrusive":** the element's data type must know about the linked structure it participates in. It does not mean the list automatically owns or is allowed to destroy the element.

| Criterion | Non-intrusive list | Intrusive list |
|---|---|---|
| Where are links stored? | In the container's separate `Node` object. | Inside `Task` or a *hook* field embedded in `Task`. |
| Must element type know about the list? | Not required. | Yes: must have a compatible hook or equivalent. |
| Allocate a wrapper node per insertion? | Normally yes, depending on allocator/container. | No separate wrapper needed if the object/hook already exists. |
| Moving an element between lists | May require operating on wrapper nodes or transferring node handles. | Can unlink and relink that exact object directly. |
| One object in two lists | Can use two wrapper nodes pointing to the same object. | **One hook** cannot belong to two lists simultaneously; **two independent hooks** are needed for dual membership. |
| Lifetime constraints | Container manages wrapper nodes per its contract. | Element lifetime must be closely coordinated with hook linking/unlinking. |

**Note:** `std::list<Task>` in C++ is a non-intrusive container owning `Task` objects inside container-managed nodes; `std::list<Task*>` is likewise a non-intrusive container storing pointers inside its own nodes. **Neither becomes an intrusive list** merely because elements are objects or pointers.

## 2. Hook: Linking Data Embedded Inside the Object

A *hook* is the set of fields needed to participate in a list. For a **singly linked list**, a hook may need only `next`; for a **doubly linked list**, a hook typically has `prev` and `next`.

```text
Task
+-----------------------+
| task_id               |
| name                  |
+-----------------------+
| HOOK for ready_list   |
|   prev                |
|   next                |
+-----------------------+
```

A doubly linked list is represented as:

```mermaid
flowchart LR
    H["head"] --> A["Task A"]
    A --> B["Task B"]
    B --> C["Task C"]
    C --> N["None"]
    T["tail"] --> C
```

Each object also has a backward `prev` link, though the diagram draws only the `next` direction for readability. Two links per node allow **unlinking a known node in O(1)**, since both predecessor and successor are directly available. With a **singly** linked list holding only `next`, removing a middle node without knowing its predecessor normally requires finding the predecessor in O(n).

In systems environments like C/C++, a hook can be a struct member (*member hook*) or provided by inheriting from a hook base class (*base hook*). The element type must maintain a stable address while linked; carelessly copying or moving objects can invalidate internal pointers.

### No Separate "Pointer to Wrapper Node"

When adding an existing `Task` to an intrusive list, the operation typically just connects links without allocating a new `Node`. Still, **the `Task` must be created somewhere**, and hook fields still consume memory. Intrusive lists eliminate a **wrapper layer** and related allocation costs in some designs; they do not make elements or metadata free.

## 3. Three Ownership Concepts Often Conflated

The phrase "the list owns the node" can mean several things. When reading an API or designing an intrusive list, separate at least three concerns:

| Concern | Question to answer | Example |
|---|---|---|
| **Lifetime ownership** | Who creates, destroys, and frees the memory of `Task`? | A pool/arena or task manager may be responsible; the list only links. |
| **Membership management** | Which list does `Task` currently belong to, and is it linked? | A hook may be in state `unlinked` or belong to `ready_list`. |
| **Mutation authority** | Which component may modify `prev`/`next` and `head`/`tail` fields? | Only the container's `append`, `remove`, and `move` methods. |

With a C++-style intrusive list using **non-owning pointers**, `remove(task)` usually only **unlinks** without automatically calling `delete task`. The object can remain alive for further use or linking into another list. Yet **actual destruction contracts depend on the library and hook mode**; consult the specific documentation to see if container destructors auto-unlink hooks, require the list to be empty, or impose other conditions.

Conversely, in Python, `head` and `next` fields are ordinary **strong references**, so the list can keep an object alive via garbage-collector reachability. This does not automatically define the business rule "who is allowed to destroy it," nor is it equivalent to non-owning pointers in C++.

### An Example of Ownership Boundaries

Suppose a task system has three components:

- **TaskStore** creates and manages the lifetime of `Task` objects.
- **ReadyList** is an intrusive list of tasks waiting for execution.
- **Worker** takes tasks from ReadyList to process.

A sound rule is: TaskStore owns lifetime; ReadyList owns **membership links** while a task waits; Worker receives the task once it has been **unlinked from ReadyList**. If TaskStore destroys a task while it is still linked in a raw-pointer intrusive list, `head` or `prev/next` can become dangling pointers.

```mermaid
flowchart TD
    A["TaskStore creates Task"] --> B["Task in unlinked state"]
    B --> C["ReadyList.append(Task)"]
    C --> D["Task belongs to ReadyList"]
    D --> E["ReadyList.remove(Task)"]
    E --> F["Task returns to unlinked"]
    F --> G["TaskStore can destroy or reuse Task"]
```

The **unlinked** state is a prerequisite in this example design before moving an element to another list or freeing it. In some libraries, lifetime/destruction contracts may be more detailed; never infer them solely from the name "intrusive."

## 4. Invariants of an Intrusive Doubly Linked List

To operate cleanly, let us establish a simple representation contract. Suppose the list stores `head`, `tail`, `size`, and each `Task` has `prev`, `next`, `owner`, where `owner` records the current list or `None`.

| Invariant | Meaning |
|---|---|
| Empty list | `head is None`, `tail is None`, `size == 0`. |
| Non-empty list | `head.prev is None` and `tail.next is None`. |
| Bidirectional links | If `a.next is b`, then `b.prev is a`; if `b.prev is a`, then `a.next is b`. |
| Valid member links | Every element reachable from `head` via `next` has `owner is list`. |
| No duplicate linking | One hook participates in at most one list at a time. |
| Element count | `size` equals the number of elements reachable via `next` from `head`. |
| Acyclic linear representation | Following `next` from `head` eventually hits `None`. |
| After unlinking a Task | `task.prev is None`, `task.next is None`, and `task.owner is None`. |

These invariants **do not arise automatically** merely from having `prev` and `next`. Every operation must be designed to restore them before returning control to the caller.

**Note on the `owner` convention:** This is a choice in this teaching example to check membership in O(1). Real-world intrusive lists may use *sentinels*, status bits, special hooks, or custom mechanisms; not every implementation stores an `owner` pointer on every element. Without stored membership info, checking which list owns a node can cost O(n) or rely on API preconditions.

## 5. Linking and Unlinking: Why Can Splices Be O(1)?

### Appending a Node at the End

Given current `tail` `B` and an `unlinked` new element `C`:

```text
Before:
head -> [A] <-> [B] <- tail          [C] (unlinked)

After:
head -> [A] <-> [B] <-> [C] <- tail
```

We need to:

1. Check that `C` does not belong to any list.
2. Set `C.prev = tail`, `C.next = None`.
3. If the list is non-empty, set `tail.next = C`; if empty, set `head = C`.
4. Set `tail = C`, `C.owner = list`, and increment `size`.

No traversal from the front, no shifting array elements, and no creating a new wrapper node. **Appending is O(1)** when `tail` is available and the element already exists.

### Unlinking a Known Node

Given `B` between `A <-> B <-> C`:

```text
Before:
[A] <-> [B] <-> [C]
         ^
       removed

After:
[A] <----------> [C]        [B] (unlinked)
```

Let `previous = B.prev` and `following = B.next`. Update:

- If `previous` exists, `previous.next = following`; otherwise, `head = following`.
- If `following` exists, `following.prev = previous`; otherwise, `tail = previous`.
- Clear `B.prev`, `B.next`, `B.owner`, and decrement `size`.

Because `B` already holds both previous and next links, **unlinking is O(1)**. However, if the caller only knows "remove the task with ID 42" without a reference to `Task`, it must **locate it** by traversing or querying a hash table; traversing an intrusive list itself remains O(n).

For an **intrusive singly linked list** holding only `next`, deleting a known node is not automatically O(1) in the general case: it needs the **predecessor** or a different linked structure supporting that operation.

## 6. Illustrative Python Implementation

Python does not expose raw pointers like C++, yet we can model the exact same **membership and link-mutation protocol** using object references. This example uses a **doubly linked** list to show that `remove(task)` can run in O(1) once `task` itself is held.

```python
from __future__ import annotations


class Task:
    """Business object directly embedding the intrusive list hook."""

    __slots__ = ("task_id", "name", "prev", "next", "owner")

    def __init__(self, task_id: int, name: str) -> None:
        self.task_id = task_id
        self.name = name
        self.prev: Task | None = None
        self.next: Task | None = None
        self.owner: IntrusiveTaskList | None = None

    def __repr__(self) -> str:
        return f"Task({self.task_id}, {self.name!r})"


class IntrusiveTaskList:
    def __init__(self) -> None:
        self.head: Task | None = None
        self.tail: Task | None = None
        self.size = 0

    def append(self, task: Task) -> None:
        if task.owner is not None:
            raise ValueError("Task already belongs to a list")

        task.prev = self.tail
        task.next = None
        task.owner = self

        if self.tail is None:
            self.head = task
        else:
            self.tail.next = task

        self.tail = task
        self.size += 1

    def remove(self, task: Task) -> Task:
        if task.owner is not self:
            raise ValueError("Task does not belong to this list")

        previous = task.prev
        following = task.next

        if previous is None:
            self.head = following
        else:
            previous.next = following

        if following is None:
            self.tail = previous
        else:
            following.prev = previous

        task.prev = None
        task.next = None
        task.owner = None
        self.size -= 1
        return task

    def pop_front(self) -> Task:
        first = self.head
        if first is None:
            raise IndexError("List is empty")
        return self.remove(first)

    def names(self) -> list[str]:
        result: list[str] = []
        current = self.head
        while current is not None:
            result.append(current.name)
            current = current.next
        return result


ready = IntrusiveTaskList()
running = IntrusiveTaskList()

a = Task(1, "compile")
b = Task(2, "test")
c = Task(3, "deploy")

ready.append(a)
ready.append(b)
ready.append(c)
assert ready.names() == ["compile", "test", "deploy"]
assert ready.size == 3

# Cannot link the same hook into two lists.
try:
    running.append(b)
except ValueError:
    pass
else:
    raise AssertionError("Must reject duplicate hook insertion")

# Unlink from ready before moving to running.
ready.remove(b)
running.append(b)

assert ready.names() == ["compile", "deploy"]
assert running.names() == ["test"]
assert b.owner is running

assert running.pop_front() is b
assert b.owner is None
assert b.prev is None and b.next is None
assert running.size == 0
```

### What Makes This Example Intrusive?

Each `Task` object directly stores **`prev`, `next`, `owner`**. The two lists `ready` and `running` do not create an extra `Node(Task)` wrapper on every insertion. On `ready.remove(b)`, object `b` still exists and can join `running`; this is **detaching membership**, not deleting the business object.

The implementation intentionally exposes fields for learning purposes. In real applications, restrict external code from editing `task.prev`/`task.next`/`task.owner`; direct edits allow callers to break invariants beyond what `append` and `remove` control.

### Method Costs

| Method | Time | Auxiliary memory |
|---|---|---|
| `append(task)` with an existing unlinked Task | **O(1)** | **O(1)**; no new wrapper node created |
| `remove(task)` when Task is known to be in list | **O(1)** | **O(1)** |
| `pop_front()` | **O(1)** | **O(1)** |
| `names()` | **O(n)** | **O(n)** for the output list |
| Find Task by `task_id` via traversal only | **O(n)** worst case | **O(1)** if holding only current variable |
| Move a known Task between two lists | **O(1)** for unlink and relink | **O(1)** |

Each Task still needs to store business data plus **three hook references** in this example, so storing `n` Tasks still costs **Θ(n)** space. In a system with many Tasks, hook fields may already be baked into the objects upfront; the main savings come from **not allocating a separate wrapper node per link operation**.

## 7. Why Can One Hook Join Only One List?

Suppose a `Task` has a single `prev` and `next`, currently in list A:

```text
List A:
[A1] <-> [Task] <-> [A2]
```

If we link that same `Task` into list B by overwriting `Task.prev` and `Task.next`, those two fields are replaced by neighbors in B. List A may still hold a reference from `A1.next` to `Task`, yet `Task.next` now points into B. **List A's chain can be misrouted into B**, and deleting `Task` from one side can corrupt both lists.

The safety rule for **a single hook** is:

> **One hook may be linked into at most one list at a time. To move it, unlink from the old list first.**

The unlinked state in the example is detected via `owner is None`. Checking only `prev is None` or `next is None` is **insufficient**: a valid head node has `prev is None`, a tail node has `next is None`, and a single-element list has both equal to `None`.

### What If a Task Must Belong to Multiple Lists?

A Task may need to appear simultaneously in:

- A task list ordered by **scheduling order**.
- A task list grouped by **priority**.

The intrusive solution uses **two separate hooks**, each with independent links and membership state:

```text
Task
+------------------------------+
| task_id, priority, payload   |
+------------------------------+
| scheduling_hook: prev, next  |
+------------------------------+
| priority_hook: prev, next    |
+------------------------------+
```

The two lists must be designed to access **their own designated hook**; they must never write to the same `prev/next` pair. This allows one object to hold multiple memberships while increasing per-object size and lifetime-management complexity. From a hook, the system must also know how to retrieve the enclosing object per the chosen library contract or representation.

An alternative is a **non-intrusive list** with multiple separate wrapper nodes pointing to the same Task; that approach is often more convenient when decoupling business types from indexing structures.

## 8. Ownership, Lifetimes, and Address Stability in C/C++

Systems using intrusive lists with direct pointers must solve a problem Python obscures via object management: **a pointer is valid only while the object's memory is alive and at the expected address**.

Illustrative C++ structure:

```cpp
struct Job {
    int id;
    Job* prev = nullptr;
    Job* next = nullptr;
    // Job payload...
};

struct JobList {
    Job* head = nullptr;
    Job* tail = nullptr;
};
```

These pointers can point directly from one `Job` object to another. Yet two `Job*` pointer types do not indicate who **owns the memory** or who has the right to `delete` it. Rules outside this struct are required.

### Mandatory Lifetime Conditions

1. **The object stays alive for the entire duration it is linked.** Destroying a `Job` while `head`, `tail`, or other nodes still hold pointers to it creates dangling references and can cause undefined behavior upon access.
2. **Unlink nodes before freeing or reusing memory.** Prevent links from continuing to point into storage reused for another object.
3. **Keep addresses stable while linked.** If objects live in a buffer that can move when expanding, pointers to old addresses become invalid.
4. **Never copy a linked hook as an independent value and assume the copy is a member.** The copied `prev/next` may point to the old object's neighbors while those neighbors have never linked to the copy.
5. **Have a clear lifetime owner.** This can be an allocation pool, an arena with a release policy, or an object managed by an owning pointer such as `std::unique_ptr`; the intrusive list only holds links under a separate contract.

For example, a `std::vector<Job>` can reallocate and **move `Job` objects** when growing capacity. If links between Jobs use `Job*` pointing to old slots, the structure risks corruption. A design with stable element addresses allocates each `Job` separately and manages lifetimes via suitable owners; moving the **`unique_ptr` object itself** does not move the `Job` object it manages.

**Crucial point:** this is why you cannot look only at `unlink`'s O(1) complexity and ignore lifetime-management costs and constraints. Memory constraints are **part of correctness**.

### Ownership vs. Membership in Code

One component may use `std::unique_ptr<Job>` to own jobs, while an intrusive list uses `Job*` to link them. The list **does not assume object ownership** merely by being allowed to link it. Before the owner allows `unique_ptr` to destroy `Job`, all of `Job`'s hooks must be safely unlinked per contract.

In Rust, building safe intrusive lists is further complicated by coordinating **pinning, aliasing, and lifetimes**; you cannot assume an ordinary reference remains allowed after an object moves. Intrusive libraries typically define explicit constraints; prefer battle-tested APIs when the structure is genuinely needed.

## 9. Allocators, Costs, and Practical Trade-Offs

Both intrusive and non-intrusive lists can deliver **O(1)** insertion/deletion at known positions. Differences go beyond Big-O.

| Aspect | Intrusive list | Non-intrusive linked list |
|---|---|---|
| Allocation when adding an existing object | Usually just connects hooks, no wrapper needed. | Usually creates/allocates a node wrapper, unless pooling or reusing existing node handles. |
| Memory for links | Embedded inside the object; may include `prev/next/owner`. | Inside the container's node wrapper. |
| Data ownership | Usually designed outside container; library-dependent. | Container usually manages nodes; value/object ownership still depends on stored type. |
| Reusing elements | Can unlink and relink the exact object without allocating wrappers. | May need to transfer node handles or allocate new nodes per API. |
| Business-type independence | Type containing hook is coupled to the structure. | Business type need not know about the container. |
| Bug risks | Duplicate hooks, lifetime, address stability, direct mutation, membership confusion. | Mostly node/iterator manipulation bugs and container ownership contracts. |
| Indexed access capability | O(n) with links only. | O(n) with links only. |

Both representations use **Θ(n)** space to store `n` elements and links. An intrusive list can reduce **wrapper objects and allocator calls**, yet there is no guarantee it always uses less RAM or runs faster in every program. `Task` memory layout, hook size, pool allocation, conditional branches, and CPU cache locality all influence real behavior.

### Comparison with Dynamic Arrays

Dynamic arrays store elements/references in a contiguous region, access `a[i]` in O(1), and typically enjoy good memory locality. Order-preserving mid-array insert/delete usually takes O(n) due to shifting data. Intrusive lists allow **O(1) insert/delete when the element or link site is already known**, yet indexed access and value search still cost O(n).

Therefore, intrusive lists pay off most when the system **already holds handles/pointers to Tasks**, needs to move many Tasks across queues/lists, and wants to cut wrapper-node allocations. If the primary operations are indexed access or scanning large datasets continuously, a dynamic array may fit better.

## 10. Application Scenario: Work Queues and Schedulers

Consider a scheduler with **ready**, **blocked**, and **running** queues. Each Task lives independently in a lifetime-management store.

With **one hook** on Task, it can belong to **at most one** queue at a time:

```text
TaskStore owns Task
         |
         v
ready_list --remove(task)--> task unlinked --append(task)--> blocked_list
         |                                                 |
         +---------------- keeps the exact same Task ------+
```

A Task transition workflow:

1. The scheduler already holds a reference to the Task to move.
2. Verify the Task belongs to `ready_list`.
3. Call `ready_list.remove(task)`: unlink in O(1) with a valid doubly linked hook.
4. Call `blocked_list.append(task)`: append to the other list's tail in O(1).
5. Update the Task's business state to stay consistent with the new list.

Note that steps 3–5 must be coordinated carefully: if updating business state fails midway or multiple threads act concurrently, the system can observe an inconsistent Task. For transactional or concurrent requirements, use appropriate **locks/atomic update protocols** rather than relying solely on a few link assignments.

### What If a Task Must Be Both "Ready" and "In Deadline Order"?

If each Task must simultaneously appear in the **ready queue** and a **deadline index**, one hook is not enough. You can use:

- Two independent hooks if both indices are intrusive lists.
- One intrusive list for ready, plus a heap or tree ordered by deadline holding **handles to Tasks**.
- Non-intrusive or hybrid structures depending on dominant operations.

The heap maintains priority invariants, a map/hash table supports looking up Tasks by ID, and the intrusive list enables fast unlinking/moving of a known Task. **Not every structure needs to be intrusive**, and the same object can be referenced across multiple indices if lifetime and synchronization rules are clearly designed.

## 11. Safety When Traversing, Deleting, and Updating Concurrently

### Unlinking Mid-Traversal

A common mistake is deleting `current` and immediately reading `current.next` to advance. If `remove` sets `current.next = None`, traversal stops prematurely; if memory is freed in a raw-pointer environment, reading `current.next` is dangerous.

When the API permits deleting during traversal, save **the next node before unlinking the current node**:

```python
current = ready.head

while current is not None:
    following = current.next
    if current.name.startswith("x-"):
        ready.remove(current)
    current = following
```

This snippet assumes no other component concurrently mutates `ready` and only `current` is unlinked; under that assumption, `following` is the next node captured before `current`'s links are cleared. In C/C++, if the element is destroyed, never hold or use pointers after its lifetime ends; follow the library's iterator rules or safe-removal APIs.

### Iterators/Handles Are Not Always Automatically Valid

An intrusive list can preserve **stable pointers to Tasks** as long as the Task lives, yet that **does not** mean an iterator or traversal cursor still belongs to the old list once the Task is unlinked. Libraries specify precisely which iterators remain valid after `erase`, `splice`, container destruction, or relinking. If implementing your own, document the contract clearly so callers do not misread an altered link path.

### Multi-Threading

If two threads simultaneously mutate `head`, `tail`, `prev`, or `next` without synchronization, the list can lose links, create cycles, or corrupt the `size` counter. The **O(1)** guarantee of link operations does not provide thread safety. Use locks, restrict writes to a single thread, or adopt specialized concurrent structures suited to system requirements.

## 12. Selection and Verification Checklist

Before adopting an intrusive list, answer in sequence:

1. **Do objects exist independently of the list?** If Tasks live in a pool/store and migrate across multiple queues, an intrusive list may fit.
2. **Who manages lifetimes?** Identify where Tasks are created/destroyed and when every hook must be unlinked.
3. **How many lists must a Task join simultaneously?** One hook per membership; use multiple hooks if multiple independent memberships are needed.
4. **Do we already have handles to Tasks?** If searching by ID through the list each time, it still costs O(n); a Map may be needed for fast lookup.
5. **Are Task addresses stable?** If using pointers, verify allocation, moving, copying, and destruction do not invalidate links.
6. **Who has authority to mutate hooks?** Encapsulate link operations and check owner/membership when needed.
7. **Is removal during traversal or multi-threading needed?** Define iterator and synchronization contracts.
8. **Were all memory costs counted?** Compare hook size, node wrappers, pools, metadata, and allocator behavior under realistic workloads.

### Bugs to Watch For

- **Linking the same hook twice:** one Task appears in two lists while having only one `prev/next` pair.
- **Destroying a Task while still linked:** leaves dangling pointers in a non-owning intrusive list.
- **Moving a Task in memory:** pointers to its previous address become invalid.
- **Copying a linked hook verbatim:** the copy retains links mismatched with neighbors and owner.
- **Forgetting to update ends:** removing first/last element while `head` or `tail` still points to the old object.
- **Reading hooks after unlinking:** `remove` may clear `prev/next`; save the next node first when deleting during traversal.
- **Confusing identity with value:** two Tasks with the same name are not the same object; membership must track actual objects/hooks.
- **Assuming `prev is None` means unlinked:** a valid head node also has `prev is None`.
- **Treating Python references and C++ raw pointers as having identical lifetime semantics:** Python keeps objects alive via strong references; C++ raw pointers do not own memory.
- **Calling deletion O(1) while forgetting the search step:** knowing an ID differs from already holding a pointer to the node.
- **Mutating hooks from outside the container:** breaks forward/backward and `size` invariants.
- **Ignoring concurrency:** multiple threads acting without a safe protocol can corrupt the structure.

## 13. Self-Check

**Question 1.** In a non-intrusive list holding `Task*` pointers, how do the node wrapper and Task differ? What changes when switching to an intrusive list?

**Question 2.** Why can a Task with only one `prev/next` pair not belong to `ready_list` and `blocked_list` simultaneously? Propose two solutions.

**Question 3.** An intrusive doubly linked list has a known reference `task`. State the updates when unlinking `task` from the middle of the list, and analyze the time complexity.

**Question 4.** A C++ system stores Jobs directly in a `std::vector<Job>` and links them together via `Job*`. When the vector grows capacity and moves elements, what is the risk?

**Question 5.** In Python, after `ready.append(task)` and then `del task`, can we conclude the Task object has been destroyed? Why? How does this differ from an intrusive list using non-owning raw pointers?

**Question 6.** Why is `remove(task)` in the example O(1), whereas "remove the Task with ID 123" by only traversing the intrusive list remains O(n)?

**Question 7.** When traversing a list and deleting some elements, why must `following = current.next` be saved before unlinking `current`? What condition makes this traversal unsafe?

**Question 8.** A system needs Tasks to belong simultaneously to a processing list and a deadline list. If using intrusive lists, how many hooks does each Task need, and where should Task lifetime ownership reside?

### Answer Hints

1. A non-intrusive list has a **separate node wrapper** holding a pointer or value of Task; Task does not need to know about links. An intrusive list stores hook fields **right inside Task**, and the container links Tasks directly.
2. Both lists would overwrite the same `prev/next` of a Task, breaking the structures. Either **unlink from the old list before linking into the new list**, or use **two independent hooks** if the Task must be in both at once.
3. Let `p=task.prev`, `q=task.next`; set `p.next=q` and `q.prev=p` (handling front/back cases too), update `head`/`tail` if needed, clear the hook, and decrement size. With a known task and valid membership, these updates are **O(1)**.
4. When the vector reallocates, element addresses can change while linked pointers still point to the old region; accessing them causes undefined behavior. Keep addresses stable or redesign links using valid indices/handles.
5. No. `ready.head` and links can still hold strong references to Task, so deleting a **variable name** does not necessarily destroy the object. In C++, a non-owning `Job*` **does not** extend `Job`'s lifetime; if the owner destroys Job while linked, dangling pointers appear.
6. `remove(task)` directly uses existing `prev/next` to splice the two neighbors, O(1). Searching by ID without an index must scan up to `n` Tasks, O(n); a hash table can be paired for ID lookup.
7. After remove, `current.next` may have been set to `None` or the object may no longer be alive. Saving ahead allows continuing under the assumption of no other mutations and that `following` stays valid. If another thread mutates links or destroys nodes, synchronization and lifetime contracts are needed.
8. If both lists are intrusive lists and a Task must hold two simultaneous memberships, **two separate hooks** are needed. A TaskStore/pool or independent owner manages lifetimes and ensures both hooks are unlinked before freeing.

## Takeaways

**Intrusive lists** embed links directly inside business objects, allowing a **known element** to be linked/unlinked without separate node wrappers. With doubly linked hooks and `head/tail`, appending, unlinking a node, and moving elements between lists can be **O(1)**.

In exchange, this list type demands strict discipline over **lifetime ownership, membership, address stability, and hook mutation authority**. One hook should belong to **only one list at a time**; joining multiple lists concurrently requires independent hooks. In systems using non-owning pointers, **always unlink before destroying or reusing an object**.

Choose an intrusive list when saving node wrappers and allocations delivers real benefit and invariants can be firmly upheld. When a simpler API, fewer constraints on element types, or easier lifetime management is preferred, non-intrusive lists or dynamic arrays are usually more convenient.
