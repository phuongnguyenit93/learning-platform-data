# Detecting Cycles and Distinguishing Valid Rings from Link Bugs

A typical singly linked list ends at `null`/`None`. Sometimes, however, the `next` path from a node leads back to a node already visited. This is a **cycle**: traversing with a "walk until null" loop may never terminate. Notably, a cycle **is not always a bug**. A circular linked list is designed so the last node connects back to the first node, suited for round-robin scheduling or certain queue implementations. Conversely, if a list supposed to end at null has a node linking back into the middle of the list, that is a bad link that can cause infinite loops and make data unreachable as expected.

This lesson belongs to the **Linked Lists** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, studying invariants, operations, and time/memory complexity to pick the right structure. We will detect cycles using a **visited-node set** and **Floyd's two-pointer algorithm**, find the cycle entry and length, and then apply **structural contracts** to decide whether the cycle is valid or reflects a link bug.

## 1. Learning Objectives

After this lesson, you can:

1. Precisely describe a cycle along a linked list's `next` path, distinguishing the **prefix path leading to the cycle** from the **looping portion**.
2. Detect cycles using a set of **visited node identities** in O(n) time and O(n) auxiliary memory; explain why comparing node data values alone does not work.
3. Implement and explain **Floyd's algorithm (slow/fast pointers)** in O(n) time and O(1) auxiliary memory.
4. Determine the **cycle entry node**, **cycle length**, and **number of nodes before the cycle** without infinite traversal.
5. Distinguish **linear**, **circular singly**, **circular doubly**, and **sentinel** lists; state the invariants defining a valid cycle.
6. Spot bugs such as `tail.next` mistakenly pointing to a middle node, buggy self-links, asymmetric `next/prev` links, and dangling pointers.
7. Propose safe traversal, insertion, deletion, verification, and debugging practices matching the chosen structure.

## 2. Cycles Are a Property of Links, Not Values

### 2.1. Definition Along the `next` Path

Given a `head` and a chain following `next`:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D] -> null
~~~

This is an **acyclic linear list**: each node is visited at most once; after the last node, `next` is null. If D's link is changed to point back to B:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D]
        ^             |
        |_____________|
~~~

We get the traversal path `A, B, C, D, B, C, D, ...`. Nodes B, C, and D form a cycle. A lies on the **prefix path before the cycle**, not inside the loop. Thus "the list has a cycle" **does not mean** "every node lies on the loop."

In a finite singly linked list, each node has **at most one `next` link**. Starting from a valid `head`, repeatedly following `next` has only two outcomes:

- Hit null: the link chain terminates, **no cycle reachable from head**.
- Revisit an already-visited node: the link chain has a **cycle**; from that point onward, following `next` loops forever without another stopping condition.

"Reachable" means **reachable from head via `next`**. A cycle among a group of nodes completely disconnected from head will not be detected by an algorithm starting at head. Checking all allocated nodes requires an external list or node registry beyond the chain starting at head.

### 2.2. Three Quantities to Distinguish

In a singly linked list model with a path leading to a loop, let:

- \(\mu\) (mu): number of edges/nodes **before the first node of the cycle**, starting from head; also called the prefix length.
- \(\lambda\) (lambda): **cycle length**, equal to the number of distinct nodes in the loop.
- \(n=\mu+\lambda\): number of **distinct nodes reachable from head**.

~~~text
          Prefix (μ = 2)      Cycle (λ = 3)
head
 |
 v
[A] -> [B] -> [C] -> [D] -> [E]
               ^             |
               |_____________|

Cycle entry = C
Distinct reachable nodes = A, B, C, D, E
n = 2 + 3 = 5
~~~

For a valid circular singly linked list whose `head` lies on the ring itself, \(\mu=0\). If \(\mu>0\), the list still contains a cycle, yet **does not** form a closed ring starting and ending at head under standard circular list contracts.

### 2.3. Duplicate Values Do Not Create a Cycle

~~~text
[7] -> [4] -> [7] -> null
~~~

Both nodes hold the value `7`, yet they are **two distinct node objects**. The `next` path still ends at null, so there is no cycle. Conversely:

~~~text
[7] -> [4] -> [9]
        ^      |
        |______|
~~~

A cycle occurs because a link points back to the **same node** holding 4, regardless of node value labels. When detecting cycles, compare **node identity / reference** (`is` in Python), never content equality (`==`), as nodes can hold duplicate values.

## 3. When Is a Cycle Valid, and When Is It a Bug?

The answer depends on **the structure the program commits to maintaining**. Detecting a loop only tells you the shape of the link path; it is **not enough** to judge right from wrong.

| Designed structure type | Link invariants | How is a `next` cycle interpreted? |
| --- | --- | --- |
| Linear singly linked list | `tail.next is None`; traversing from head ends at null | Any reachable cycle violates the contract |
| Sentinel-free circular singly linked list | Empty: `head is None`; non-empty: stepping `size` times from head returns to head | A cycle whose entry is head and whose node count equals size is necessary for validity |
| Circular doubly linked list | Cyclic in next/prev; `x.next.prev is x` and `x.prev.next is x`; accurate size | A `next` cycle is valid only if backward links and head/tail conventions also hold |
| Linear list with sentinel | Sentinel connects to start/end per custom convention | Must verify convention; cannot infer validity from cycle presence alone |
| Circular doubly linked list with sentinel | Sentinel points to itself when empty; data nodes form a ring including sentinel when non-empty | Cycle is intentional, though sentinel must not be counted as a data element |

**Example of a valid cycle** in a circular singly linked list:

~~~text
head
 |
 v
[A] -> [B] -> [C]
 ^             |
 |_____________|

size = 3
tail = C
tail.next = head
~~~

**Example of a link bug** in a circular singly linked list expected to have head A:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D]
        ^             |
        |_____________|

Floyd finds a cycle, yet the entry is B, not A.
Cannot traverse from A and return to A.
~~~

**Example of a bug even when a loop returns to head:** a circular doubly linked list can have valid `next` links while one `prev` points to the wrong node. Thus, **bidirectional invariants** must be checked as well, not merely cycle existence.

An application may intentionally have cycles in a general **graph**, such as a road network. Here, however, we examine a list's **one-way `next` chain**; the list's own contract is the evaluation criterion.

## 4. Detecting Cycles Using a Visited-Node Set

The simplest approach keeps a set of **already seen nodes**. If following `next` hits the exact same node again, a cycle exists.

### 4.1. Complete Python Example

To avoid content comparisons between distinct nodes, the sample below uses `@dataclass(eq=False)`. Nodes are compared by identity and can serve as keys in a `set`.

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: int
    next: "Node | None" = None


def first_repeated_node(head):
    """First node encountered a second time; returns None if reaching end of list."""
    seen = set()
    current = head

    while current is not None:
        if current in seen:
            return current

        seen.add(current)
        current = current.next

    return None


# Linear list: A -> B -> C -> None
a = Node(7)
b = Node(4)
c = Node(7)  # Same value as a, yet a distinct node.
a.next = b
b.next = c
assert first_repeated_node(a) is None

# C -> B forms cycle: A -> B -> C -> B -> ...
c.next = b
assert first_repeated_node(a) is b

# Empty list has no cycle.
assert first_repeated_node(None) is None
~~~

In this example, `set` stores **references to the nodes themselves**, not `node.value`. For node types that define content-based hashing/equality, actively choose an identity-based mechanism; never assume a `set` of data values will detect cycles properly.

### 4.2. Costs and Benefits

Let n be the number of distinct nodes reachable from head:

- **Expected O(n) time** if hash-set lookup/insertion is expected O(1).
- **O(n) auxiliary memory** to retain up to n references to visited nodes.
- When a cycle is found, **the first revisited node is the cycle entry** for paths with one `next` link per node.
- The visited set can be reused to display the unique node list for inspection, at the cost of extra memory.

This method fits when **clarity and ease of debugging** take priority. However, if lists are millions of nodes long and only cycle detection is needed, O(n) memory may be too large; use the two-pointer algorithm instead.

## 5. Floyd's Algorithm: Tortoise and Hare (Slow/Fast Pointers)

**Floyd's cycle detection algorithm** uses two references starting at head:

- `slow` advances **one** `next` step per iteration.
- `fast` advances **two** `next` steps per iteration.
- If either path hits null, no reachable cycle exists.
- If `slow is fast` at some node, a cycle exists.

### 5.1. Standard Implementation, No Hash Set Needed

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: int
    next: "Node | None" = None


def floyd_meeting_node(head):
    """Return a meeting node inside the cycle; None if no cycle."""
    slow = head
    fast = head

    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            return slow

    return None


a = Node(1)
b = Node(2)
c = Node(3)
d = Node(4)

a.next = b
b.next = c
c.next = d

assert floyd_meeting_node(a) is None

d.next = b
assert floyd_meeting_node(a) is not None

one = Node(99)
one.next = one
assert floyd_meeting_node(one) is one

assert floyd_meeting_node(None) is None
~~~

The guard `while fast is not None and fast.next is not None` protects reading `fast.next.next` on a **valid Python node list**, including 0- or 1-element lists. If the list is acyclic, `fast` reaches the end and the loop stops. If a cycle exists, once both enter the cycle, `fast`'s relative speed to `slow` is one step per iteration; they will meet.

**Do not use `slow == fast` if the node class compares by value.** The problem requires both references to point to the **same node**, so use `is` in Python or pointer comparison in C/C++.

### 5.2. Why Are They Guaranteed to Meet When a Cycle Exists?

Suppose the cycle has \(\lambda\) nodes. After both `slow` and `fast` enter the cycle, examine the distance between the two pointers' positions **modulo \(\lambda\)**:

- Each step, `slow` advances by one.
- Each step, `fast` advances by two.
- Thus their relative distance advances by one modulo \(\lambda\) on each iteration.

After at most \(\lambda\) iterations once both are inside the cycle, the relative distance becomes 0, meaning **the two pointers meet**. If a linear list has n nodes, `fast` hits null after O(n) steps.

There is no risk of `fast` "jumping over" `slow": movement happens over discrete node positions of a finite ring, and changing distance modulo \(\lambda\) forces them to coincide at a position.

### 5.3. Complexity

With \(\mu\) nodes before the cycle and \(\lambda\) nodes in the cycle:

- Floyd detects a cycle in **O(\(\mu+\lambda\))** steps, i.e., **O(n)** where n is the number of distinct reachable nodes.
- Holding only a fixed number of `slow`, `fast` references keeps auxiliary memory **O(1)**.
- It tells you whether a cycle exists and yields a **meeting node**, though the meeting node **is not necessarily the cycle entry** when a prefix exists.

The O(1) memory advantage does not make the algorithm automatically confirm a "valid ring": structural contract verification is still needed.

## 6. Finding the Cycle Entry and Cycle Length

### 6.1. The Meeting Node Can Differ from the Entry Node

Given the list:

~~~text
head
 |
 v
[A] -> [B] -> [C] -> [D] -> [E]
               ^             |
               |_____________|

μ = 2, λ = 3
Entry node = C
~~~

Floyd's pointers may meet at any of `C, D, E`. To find the **exact entry node**, once the two pointers meet:

1. Place one pointer at `head`, and keep the other at the **meeting node**.
2. Advance both **one step per iteration**.
3. Where they meet again is the **cycle entry node**.

### 6.2. Computing All Three Quantities Boundedly

The following example provides a complete algorithm; the result is `(entry, prefix_length, cycle_length)`, or `None` when the list has no cycle:

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: int
    next: "Node | None" = None


def cycle_details(head):
    slow = head
    fast = head

    # Step 1: find a meeting point inside the cycle.
    while fast is not None and fast.next is not None:
        slow = slow.next
        fast = fast.next.next

        if slow is fast:
            break
    else:
        return None

    # Step 2: two pointers at equal speed to locate entry.
    left = head
    right = slow
    prefix_length = 0

    while left is not right:
        left = left.next
        right = right.next
        prefix_length += 1

    entry = left

    # Step 3: walk one full loop to measure cycle length λ.
    cycle_length = 1
    current = entry.next

    while current is not entry:
        cycle_length += 1
        current = current.next

    return entry, prefix_length, cycle_length


a = Node(10)
b = Node(20)
c = Node(30)
d = Node(40)
e = Node(50)

a.next = b
b.next = c
c.next = d
d.next = e

assert cycle_details(a) is None

e.next = c
entry, mu, lam = cycle_details(a)
assert entry is c
assert (mu, lam) == (2, 3)

# Full circular list, head lies on the ring.
e.next = a
entry, mu, lam = cycle_details(a)
assert entry is a
assert (mu, lam) == (0, 5)

# Single node pointing to itself: cycle of length 1.
one = Node(1)
one.next = one
entry, mu, lam = cycle_details(one)
assert entry is one and (mu, lam) == (0, 1)
~~~

**Short proof for Step 2:** let t be the number of steps `slow` took when meeting `fast`. Then `fast` took 2t steps; the difference is t, which must be a multiple of \(\lambda\). `slow`'s meeting position on the cycle is at offset \((t-\mu)\bmod\lambda\) from entry. After the pointer from head walks \(\mu\) steps and the pointer from the meeting point also walks \(\mu\) steps, the second pointer sits at position \((t-\mu+\mu)\bmod\lambda = t\bmod\lambda=0\): both meet at entry.

The length-counting step starts at `entry.next` and stops upon **returning to the same entry**, so it cannot loop indefinitely once data is confirmed cyclic. All three steps combined remain **O(\(\mu+\lambda\)) time, O(1) auxiliary memory**.

## 7. Validating Linear and Circular Singly Linked Lists

Detecting **a cycle** is only the first step. Assessing right vs. wrong requires knowing how the list was designed and its expected logical node count.

### 7.1. Linear Lists

A valid linear singly linked list requires:

- Empty: `head is None`, usually `size == 0`.
- Non-empty: the `next` path from head visits each node once and **terminates at None**.
- If `tail` is stored, `tail.next is None` and `tail` must be the last reachable node.
- If `size` is stored, that value must equal the number of distinct nodes reachable from head.

If `cycle_details(head)` returns non-None, that **is a structural error** for a linear list, regardless of whether the cycle starts at head. Once confirmed acyclic, you can count nodes and verify tail by walking to null. Simply finding no cycle, however, **is not enough** to prove size or tail are right.

### 7.2. Sentinel-Free Circular Singly Linked Lists

For a **circular singly linked list with head and size**, the contract typically specifies:

1. Empty: `head is None`, `size == 0` (and `tail is None` if kept).
2. Non-empty: `next` links from head form **one cycle containing exactly size distinct nodes**.
3. After exactly size `next` steps from head, the pointer returns to **head**; it must not revisit head earlier.
4. If `tail` is kept, `tail.next is head`, and tail is the node preceding head on the ring.
5. No node on the valid `next` path is null; all nodes exist.

With `cycle_details`, we need `entry is head`, `prefix_length == 0`, and `cycle_length == size`. This is a strong check over **nodes reachable from head**; if detached nodes exist outside the ring yet are still considered list elements elsewhere, an ownership/node registry must also be checked to catch them.

~~~python
# Uses Node and cycle_details from section 6.

def is_valid_simple_ring(head, expected_size):
    if expected_size < 0:
        return False

    if expected_size == 0:
        return head is None

    if head is None:
        return False

    details = cycle_details(head)
    if details is None:
        return False

    entry, prefix_length, cycle_length = details
    return (
        entry is head
        and prefix_length == 0
        and cycle_length == expected_size
    )


a = Node(1)
b = Node(2)
c = Node(3)

a.next = b
b.next = c
c.next = a

assert is_valid_simple_ring(a, 3)
assert not is_valid_simple_ring(a, 2)

# Bad link: cycle returns to B, not head A.
c.next = b
assert not is_valid_simple_ring(a, 3)

# Empty and valid single-node ring.
assert is_valid_simple_ring(None, 0)
single = Node(9)
single.next = single
assert is_valid_simple_ring(single, 1)
~~~

Note: the verification code above assumes `next` fields are **valid Python references or None**. It cannot inspect freed memory regions of a C/C++ program; see section 10.

### 7.3. Traversing a Circular Singly List Requires a Stopping Rule

Do not use:

~~~python
# Wrong for circular lists: never sees None when structure is valid.
current = head
while current is not None:
    print(current.value)
    current = current.next
~~~

For a **verified-valid** circular list with `size`, you can traverse the exact number of elements:

~~~python
# Uses is_valid_simple_ring from above.

def ring_values(head, size):
    if not is_valid_simple_ring(head, size):
        raise ValueError("Links violate circular singly invariants")

    result = []
    current = head

    for _ in range(size):
        result.append(current.value)
        current = current.next

    return result


a.next = b
b.next = c
c.next = a
assert ring_values(a, 3) == [1, 2, 3]
~~~

If you know for certain that head lies on the ring and the list is non-empty, a `do...while`-style `current = current.next` stopping upon returning to head is also reasonable. However, **if a buggy list has an entry in the middle**, a "until returning to head" loop will never halt. A step limit or verifying invariants prior to traversal prevents hanging when inspecting suspect data.

## 8. Doubly Linked Lists: A `next` Cycle Does Not Prove Correct Links

A doubly linked list node typically has both `next` and `prev`:

~~~text
A <-> B <-> C
~~~

In a linear doubly linked list, `A.prev == None` and `C.next == None`. In a circular doubly linked list:

~~~text
head = A
A.next = B, B.next = C, C.next = A
A.prev = C, B.prev = A, C.prev = B
~~~

Beyond following `next` back to head, we must preserve:

\[
x.next.prev \equiv x,\quad x.prev.next \equiv x
\]

for each node x in the ring, where \(\equiv\) means **the same node object**, not equal value.

### 8.1. Validating a Circular Doubly List with Known Node Count

The example below uses `expected_size` to terminate in a finite number of steps and verifies both directions:

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class DNode:
    value: int
    next: "DNode | None" = None
    prev: "DNode | None" = None


def valid_doubly_ring(head, expected_size):
    if expected_size < 0:
        return False

    if expected_size == 0:
        return head is None

    if head is None:
        return False

    current = head

    for i in range(expected_size):
        if current is None:
            return False
        if current.next is None or current.prev is None:
            return False

        if current.next.prev is not current:
            return False
        if current.prev.next is not current:
            return False

        current = current.next

        # Returning to head before size steps is invalid.
        if current is head and i < expected_size - 1:
            return False

    return current is head


a = DNode(1)
b = DNode(2)
c = DNode(3)

a.next, a.prev = b, c
b.next, b.prev = c, a
c.next, c.prev = a, b

assert valid_doubly_ring(a, 3)

# Break backward link while next still forms a valid ring.
c.prev = a
assert not valid_doubly_ring(a, 3)
~~~

Running Floyd along `next` alone on the buggy case at the end still finds a cycle, yet **fails to report the `prev` bug**. For doubly linked lists, proper validation must check both relations simultaneously.

One subtle confusion: going `A.next = B` and `B.prev = A` brings you "back to A" in two steps, yet that is **not** a cycle along **a single `next` relation**. When applying Floyd, follow only `next` or a single clearly defined link direction.

### 8.2. Sentinel Variant

Some circular doubly linked list implementations use a **sentinel node** holding no business data. When empty:

~~~text
sentinel.next = sentinel
sentinel.prev = sentinel
size = 0
~~~

When holding two elements:

~~~text
sentinel <-> A <-> B <-> sentinel
size = 2  (excluding sentinel)
~~~

Floyd along `next` will detect a cycle even when the sentinel list is empty; that is **intended behavior by design**. Validation must follow its own contract: the sentinel is always present, the number of data nodes from `sentinel.next` back to sentinel must equal size, and `next/prev` must be symmetric. **Do not** apply `is_valid_simple_ring(None, 0)` from sentinel-free circular lists directly to this structure.

## 9. Edge Cases to Keep in Mind

| Case | Expected Floyd result | Correct/buggy verdict depends on |
| --- | --- | --- |
| `head = None` | No cycle | Valid empty linear or sentinel-free circular list |
| One node, `next = None` | No cycle | Valid 1-node linear; invalid 1-node circular |
| One node, `next = self` | Cycle of length 1 | Valid 1-node circular; error for 1-node linear |
| Two nodes A → B → null | No cycle | Valid linear if size/tail match |
| Two nodes A → B → A | Cycle of length 2, entry A | Valid circular if size = 2, tail B, and other invariants hold |
| A → B → C → B | Cycle, entry B, \(\mu=1\) | Error if contract expects a ring starting and returning to A |
| A → B → C → A yet size says 4 | Cycle of length 3, entry A | Size metadata bug, even though next ring is closed |
| Two distinct nodes with same `value` | Not necessarily a cycle | Must compare **node identity**, not content |
| Valid `next` ring yet wrong `prev` | Cycle along next | Invalid in circular doubly linked list |
| Detached node unreachable from head | Algorithm from head misses it | Requires ownership/node registry for full verification |

Another practical case is a **self-pointing node caused by an insertion bug**. For instance, if code in a linear list accidentally executes `new.next = new`, Floyd detects a cycle of length 1 when `head` leads to `new`. Yet if it is a circular singly linked list with a single element, `node.next = node` is the exact valid invariant.

## 10. Avoiding Bugs During Traversal, Insertion, Deletion, and Memory Handling

### 10.1. Inserting into a Circular Singly Linked List

A circular singly linked list typically stores `head`, `tail`, `size`. When non-empty, to append a new node at the end:

~~~text
Before:
head=A                 tail=C
  |                      |
  v                      v
[A] -> [B] -> [C] -----+
 ^                     |
 +---------------------+

Append D at the end:
new.next  = head
tail.next = new
tail      = new
size      = size + 1
~~~

If empty, the new node must point to itself:

~~~text
new.next = new
head = new
tail = new
size = 1
~~~

Forgetting `tail.next = new` or setting `new.next` wrongly can detach nodes, break the ring, or create a mid-list cycle. Operations must maintain invariants on head, tail, size, and `tail.next is head` **together**.

### 10.2. Removing the Front Node in a Circular Singly Linked List

Handle two cases separately:

- **One element:** set `head = tail = None`, `size = 0`; ensure no external reference continues assuming the removed node belongs to the list.
- **Two or more elements:** move `head = head.next`, update `tail.next = head`, decrement size; forgetting to update `tail.next` leaves the ring looping back to the removed old head.

In a circular doubly linked list, you must also update `prev` on adjacent nodes, especially at the head/tail boundary. When a structure supports transactions or multi-threaded operations, invariants must be protected at valid observation points; un-synchronized multi-link updates can let another thread see a half-updated state.

### 10.3. Dangling Pointers and Corrupted Memory Are Not "Fixed" by Floyd

In C/C++, a list pointer may point to `free`d memory, uninitialized data, or an out-of-bounds address. **Floyd's algorithm assumes following `next` is valid.** It cannot safely dereference a dangling pointer and then report "no cycle."

Example bug to avoid:

~~~c
/* Buggy example for analysis: DO NOT run. */
struct Node {
    int value;
    struct Node *next;
};

void broken(struct Node *head) {
    struct Node *current = head;
    while (current != NULL) {
        current = current->next; /* Can hang if cyclic. */
    }
}
~~~

On a valid circular list, that `while` loop **does not** halt. On a list whose `next` points to freed memory, `current->next` causes **undefined behavior**, regardless of cycles.

Practical safeguards include: clear node ownership/lifetime rules, proper initialization of `next`, no access after free, controlled deletion, safe containers/RAII in C++ where suitable, and memory-checking tools during debugging. Checking `pointer != NULL` prevents only one failure mode; it **does not prove** the pointer is still valid.

### 10.4. Do Not Infinitely Traverse While "Counting How Many Nodes There Are"

A common mistake when wanting `size` is writing `while current is not None: count += 1`. If a cycle exists, this counter never terminates.

Pick a strategy with a clear stopping condition:

1. **Use a hash set** to stop before revisiting a node while counting distinct nodes seen.
2. **Use Floyd** to check for a cycle first and measure \(\mu+\lambda\).
3. **If the circular structure is already known valid**, take exactly `size` steps.
4. **When diagnosing suspect data**, apply a step cap or inspect shape before displaying.

A step cap only prevents hangs; if it stops because the cap was hit, do not conclude "no cycle" without completing verification.

## 11. Complexity and Method Trade-Offs

Let n be the number of distinct nodes reachable from head; if cyclic, n = \(\mu+\lambda\).

| Method | Purpose | Time | Auxiliary memory | Notes |
| --- | --- | --- | --- | --- |
| Traverse to null | Traverse known-valid linear list | **O(n)** | **O(1)** | May not terminate if a cycle exists |
| Hash set of visited **nodes** | Detect cycle and entry node | **Expected O(n)** | **O(n)** | Easy to explain/debug, uses extra memory |
| Floyd slow/fast | Detect cycle | **O(n)** | **O(1)** | Returns meeting node, not necessarily entry |
| Floyd + pointer reset | Find entry node | **O(n)** total | **O(1)** | Advance both from head and meeting point by 1 |
| Walk one loop from entry | Measure length \(\lambda\) | **O(\(\lambda\))** | **O(1)** | Only after cycle presence is established |
| Verify circular singly by size | Verify entry=head, \(\lambda=size\) | **O(n)** | **O(1)** | Does not catch detached nodes outside reachable set |
| Verify circular doubly by size | Verify next/prev and return to head | **O(size)** | **O(1)** | Must check link symmetry |

**Floyd does not find shortest paths** or solve general multi-branch graph traversal. It is an algorithm for a deterministic successor relation where each state/node has **one** `next` (or single transition function). Graphs with multiple edges per vertex require proper traversal algorithms like DFS/BFS with visited tracking; finding a cycle in a graph carries different implications than in a linear linked list.

## 12. Diagnostic Workflow When Suspecting a Link Bug

Suppose an application hangs while traversing a list of employee records, or a size tracker reports a mismatched count. A diagnostic workflow can include:

1. **Clarify the contract:** is this linear, circular singly, circular doubly, or sentinel circular? Are head, tail, and size stored?
2. **Pause mutating operations** on the structure when possible, so link shape is not modified by another thread mid-inspection.
3. **Verify safe access:** in manually pointer-managed languages, verify lifetimes and memory regions before traversing; use memory checkers if dangling pointers are suspected.
4. **Detect cycles:** use Floyd when O(1) memory is needed, or a hash set when logging visited nodes is helpful.
5. **Find entry and length:** if cyclic, determine \(\mu\), \(\lambda\), and entry.
6. **Compare against contract:** linear demands no cycle; circular singly typically requires entry=head and \(\lambda=size\); circular doubly additionally requires `next/prev` rules; sentinels require their specific convention.
7. **Check metadata and unreachable nodes:** cross-check tail, size, and owner registries; nodes may have dropped off the `next` chain.
8. **Fix the buggy operation:** inspect insert/delete branches at head, tail, single-node, and empty-to-non-empty transitions. Then re-verify invariants.
9. **Record edge cases:** empty list, one node, two nodes, valid ring, mid-list loop, duplicate values, broken backward links, concurrent edits.

Steps 4–6 only detect and classify **link shape**; they do not automatically pinpoint allocation bugs or race conditions. Once an anomalous entry is located, inspect whichever operation last wrote to the `next` field of the node preceding entry to narrow down the investigation.

## 13. Common Misconceptions

**Misconception 1 — "Finding a cycle means the list is buggy."** False for circular singly, circular doubly, or sentinel lists; check the structural contract.

**Misconception 2 — "Two nodes with the same value form a cycle."** Cycles are defined by **a revisited node along `next`**, not duplicate data values.

**Misconception 3 — "Floyd works only when `size` is known beforehand."** Floyd needs no size, only valid `next` traversal; O(1) auxiliary memory.

**Misconception 4 — "The node where `slow` meets `fast` is the cycle entry."** The meeting point can be anywhere in the loop. To get the entry, perform the pointer-reset step from section 6.

**Misconception 5 — "Having a cycle with the right node count means it's a valid ring."** If the cycle starts at a middle node, head sits outside the cycle; for a standard circular singly list that is a bug. For circular doubly lists, `prev` and `tail` must also be checked.

**Misconception 6 — "Traversing with `while current != null` is safe for every linked list."** That traversal is guaranteed to halt only when the list is genuinely linear and free of link bugs.

**Misconception 7 — "A doubly linked list has `next` then `prev` going back, so it always has a cycle."** Floyd requires one fixed `next` direction; stepping backward via `prev` does not count as a `next` edge.

**Misconception 8 — "Storing `value` in a hash set is enough."** Two distinct nodes can have equal values; node identity must be stored.

**Misconception 9 — "Floyd protects the program from dangling pointers."** Floyd can still dereference invalid pointers in C/C++; it is not a memory-safety verifier.

**Misconception 10 — "Checking from `head` surely finds every allocated node."** Detached unreachable nodes will not appear in traversal; ownership info or a registry is needed.

## 14. Guided Practice Exercises

### Exercise 1 — Cycle or Repeated Value?

Given `A(value=2) -> B(value=5) -> C(value=2) -> None`. Nodes A and C share the same value. Does the list have a cycle?

**Answer:** No. A and C are two distinct objects; the `next` path ends at None. Comparing values to detect cycles yields the wrong answer.

### Exercise 2 — Compute μ and λ

Given `A -> B -> C -> D -> E -> F -> C`. Identify entry, \(\mu\), \(\lambda\), and the number of distinct reachable nodes.

**Answer:** entry C; A and B precede the cycle so \(\mu=2\); the cycle C–D–E–F has four nodes so \(\lambda=4\); total n=6.

### Exercise 3 — Circular List with Broken Head

A structure requires a circular singly list with `head=A`, `size=4`. Actual state is `A -> B -> C -> D -> B`. Floyd detects a cycle. Should it be accepted?

**Answer:** No. Entry is B, \(\mu=1\), \(\lambda=3\). A does not lie on the cycle, so after any positive number of steps you can never return to A; this violates the contract of a circular singly list with head on the ring.

### Exercise 4 — Single Node with Loop

A node has `X.next = X`. When is this valid, and when is it a bug?

**Answer:** Valid for a 1-node circular singly linked list, `head=tail=X`, `size=1`. Buggy for a 1-node linear list, where `X.next` must be None.

### Exercise 5 — Doubly Linked Trap

Given A, B, C with `next`: A→B→C→A. However `C.prev=A` when it should be B. Will Floyd find a cycle? Is the circular doubly structure valid?

**Answer:** Floyd following `next` still finds a cycle of length 3. However `C.prev` is asymmetric with `B.next=C`, so it is **invalid** under circular doubly contracts.

### Exercise 6 — Why Use `is`?

In Python, class `Node` implements `__eq__` comparing two nodes solely by `value`. Why can `slow == fast` report a false positive when the list has no cycle?

**Answer:** Two pointers can sit on **two distinct nodes with equal values**, so content comparison returns `True`. You need `slow is fast` to verify the exact same object, or compare node addresses in C/C++.

### Exercise 7 — Memory Comparison

You must check a singly linked list with millions of nodes, under very tight auxiliary memory. Choose a hash set or Floyd? If you need to log all encountered nodes, how does the choice change?

**Hint:** Floyd uses O(1) auxiliary memory, suited solely for detecting/measuring a cycle. A hash set takes O(n) memory yet conveniently records visited nodes for debugging.

### Exercise 8 — Safe Traversal When `size` Exists

A valid circular list has `size=5`. Why can stepping exactly five times be safe regarding termination, yet merely "trusting `size=5`" is insufficient when suspecting corrupted data?

**Answer:** `for _ in range(5)` halts after a finite number of iterations, yet with broken links it may visit a node repeatedly, skip another, or hit None early. You must verify entry=head, cycle length equals 5, and appropriate invariants.

## 15. Summary

**Cycle detection** and **valid-ring evaluation** are two related yet distinct problems:

- **Hash set** stores visited node identities to detect revisiting a node: **expected O(n) time, O(n) auxiliary memory**.
- **Floyd** uses slow/fast pointers to detect a cycle in **O(n) time, O(1) auxiliary memory**. From the meeting point, entry and length \(\lambda\) can be found without allocating auxiliary structures.
- **Linear lists** must terminate at null: any cycle reachable from head violates this contract.
- **Circular singly linked lists** require returning to the exact head after `size` nodes, without a prefix leading into a mid-list cycle.
- **Circular doubly linked lists** also require checking **symmetric `next/prev` links**; sentinel-based structures have their own conventions and can contain a cycle even when empty.

A correct program must protect **link invariants**, **node lifetimes**, and **traversal stopping rules**. Identify the expected structure first, choose an appropriate detection algorithm, and compare entry, length, and links against the design contract. This distinguishes an intentional data-structure cycle from a link bug that breaks correctness.
