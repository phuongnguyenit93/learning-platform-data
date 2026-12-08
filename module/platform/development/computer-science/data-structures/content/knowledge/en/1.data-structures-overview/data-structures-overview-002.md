# Data, Relationships Between Data, and Operations to Support

A data structure is not just a place to put values. It also specifies **how relationships between values are represented**, **which operations can be performed**, and the **cost** of those operations. To choose the right data structure, you must first understand what the problem stores, how elements relate to each other, and what the system frequently needs to do with them.

This is the foundation for learning arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Those structures address different needs regarding ordering, lookup, updates, priority, and connectivity. Correctness depends on **invariants** (conditions that must always be maintained); performance depends on **time** and **memory** complexity.

## 1. Three Questions Before Choosing a Data Structure

Suppose we are building a task management application. A task may have ID `T2`, title `"Build API"`, priority `2`, and status `todo`. Tasks may also depend on one another: testing can only start after the API is complete.

We need to separate three concerns:

| Question | Meaning | Example in the task app |
| --- | --- | --- |
| **What is the data?** | Identify entities, attributes, value types, and identity. | A task has `id`, `title`, `priority`, `status`. |
| **How does the data relate?** | Identify ordering, containment, dependencies, connections, or key–value mappings. | `T1` must finish before `T2`; multiple tasks belong to one project. |
| **Which operations must be supported?** | Identify actions, frequencies, correctness requirements, and acceptable costs. | Find task by ID, add task, get highest-priority task, list dependent tasks. |

**The same dataset may need multiple structures working together.** For example, a hash table for fast lookup by ID and a heap to fetch the highest-priority task. There is no single structure that is always optimal for every operation.

## 2. Understanding Data Properly

**Data** is a structured representation of information that a program can store and process. At the basic level there are values such as integers, floating-point numbers, strings, and booleans; at the application level, they are grouped into records, objects, or entities.

Example of a task record:

```json
{
  "id": "T2",
  "title": "Build API",
  "priority": 2,
  "status": "todo"
}
```

When modeling data, clearly determine:

- **Identity:** Is `id` unique? Are two records with the same title two tasks or one? An identifier key distinguishes *two entities* from *two equal values*.
- **Types and value domains:** Which levels can `priority` take? Does `status` only have `todo`, `doing`, `done`, or other states as well?
- **Scale:** Does the system store dozens, millions, or billions of elements? Does the count change frequently?
- **Lifecycle:** Are elements created, edited, deleted, persisted long-term, or do they exist only temporarily during computation?
- **Duplicates and emptiness:** Are two equal values allowed? Can there be zero tasks? Can an attribute be missing?

A list of ID strings and a full task record may both be called "data", but they serve two different purposes. Many algorithms only need to store a **reference/ID** to an entity to avoid copying the entire record.

### Logical Data and Physical Storage

At the **logical** level, we describe "a set of tasks" or "a dependency network among tasks". At the **implementation** level, we choose an array, linked nodes, a hash table, or an adjacency list to store that representation.

Two implementations can represent the same logical model while yielding different operation costs. For instance, a task collection can be stored in an array for fast sequential iteration, or in a hash table keyed by `id` for fast lookup. Therefore, the **data model** must be clarified before **choosing a data structure**.

## 3. Relationships Between Data Elements

A set of values on its own does not tell you which element comes first, belongs to another, or connects to another. Relationships are the part of data organization that reflects problem rules.

| Relationship type | How to understand it | Commonly used structures | Suitable cases |
| --- | --- | --- | --- |
| **Sequential / positional** | Elements have an order and may have an index. | Array, linked list | Search result lists, event sequences. |
| **Last-In, First-Out (LIFO)** | The most recently added element is taken first. | Stack | Undo, depth-first traversal, call stack. |
| **First-In, First-Out (FIFO)** | The element entering the queue earlier is taken first. | Queue | Serving requests in turn, breadth-first traversal. |
| **Key → value** | A key identifies the value to retrieve. | Hash table, search tree | Looking up users or tasks by ID. |
| **Parent – child** | Nodes form a hierarchy; in a tree, each node (except root) has one parent. | Tree | Categories, directory trees, expression trees. |
| **Priority** | Processing order is based on comparison criteria, not necessarily insertion time. | Heap, priority queue | Scheduling, picking smallest/largest value. |
| **General connectivity** | Vertices have edges between them, possibly directed, cyclic, or multi-path. | Graph | Road networks, social networks, dependency relations. |

Distinguish **ordering** from **priority**. A list sorted by score has a total order; a heap only guarantees that the root element has extreme priority under the heap rule, not that all internal elements are sorted.

### Example: Task Dependency Relationships

Consider the rule `A → B`: task `A` must finish before `B` can begin.

```mermaid
flowchart LR
    T1["T1: Requirements analysis"] --> T2["T2: Build API"]
    T2 --> T3["T3: Testing"]
    T2 --> T4["T4: Write documentation"]
    T3 --> T5["T5: Release"]
    T4 --> T5
```

This is a **directed graph**. `T5` has *two* prerequisites (`T3` and `T4`), so a simple parent–child tree model cannot faithfully represent all of these relationships. If business rules forbid circular dependencies, the graph must be a **directed acyclic graph** (DAG).

Example representation using prerequisite sets:

```python
depends_on = {
    "T1": set(),
    "T2": {"T1"},
    "T3": {"T2"},
    "T4": {"T2"},
    "T5": {"T3", "T4"},
}

completed = {"T1", "T2", "T3"}

def can_start(task_id):
    return depends_on[task_id].issubset(completed)

print(can_start("T4"))  # True
print(can_start("T5"))  # False: T4 is not completed yet
```

The `dict` maps a task ID to its set of prerequisite IDs; `set` makes membership checks efficient under normal conditions. This example assumes `task_id` exists and the dependency data is valid. When adding or deleting tasks, the program must also check references and cycles.

### Logical Relationships Do Not Uniquely Determine Storage Structure

A graph can be stored using an **adjacency list** or an **adjacency matrix**:

- An adjacency list stores the neighbors of each vertex, typically needing `O(V + E)` memory for `V` vertices and `E` edges.
- An adjacency matrix stores a cell for each vertex pair, needing `O(V²)` memory, but checks whether an edge exists between two vertices by matrix cell access in `O(1)`.

If the graph is sparse, an adjacency list usually saves memory; if the graph is dense and edge-existence queries are very frequent, an adjacency matrix may fit. One logical relationship has multiple physical representations, each favoring different operations.

## 4. Operations to Support: From Business Questions to Concrete Actions

During design, do not stop at vague requirements like "manage tasks". Turn them into **operations with clear inputs and outputs**.

| Operation group | Question to answer | Example |
| --- | --- | --- |
| **Access** (`access`) | Do we need to get an element at a position? | Get record at index `i`. |
| **Lookup / search** (`lookup/search`) | Search by key or by condition? | Find task with `id = T2`. |
| **Insert / add** (`insert`) | Add at the end, front, arbitrary position, or in order? | Add a new task to the list. |
| **Delete / remove** (`delete/remove`) | Delete by key, position, or known node? | Delete task `T3`. |
| **Update** (`update`) | Does changing a value affect order, index, or priority? | Change priority from `3` to `1`. |
| **Traverse / filter** (`traverse/filter`) | Need to inspect every element or just one branch? | List all incomplete tasks. |
| **Order / range** (`sort/range`) | Need ascending/descending order or range queries? | Tasks due this week. |
| **Extreme value** (`min/max`, `peek`) | Need to repeatedly get the highest-priority item? | Get the task with highest priority. |
| **Push / pop** (`push/pop`) | Need exact LIFO semantics? | Undo the last edit step. |
| **Enqueue / dequeue** (`enqueue/dequeue`) | Need exact FIFO semantics? | Process tasks in order received. |
| **Neighbors / path** (`neighbors/reachability`) | Which nodes are related? Is there a path from `A` to `B`? | List tasks impacted if `T2` is delayed. |

An **operation specification** should include: preconditions, expected outcome, error cases, data side effects, and invariants to preserve after execution. For example:

> `add_task(id, title)` succeeds only if `id` does not already exist; after insertion, each ID still identifies exactly one task. If the ID is duplicated, the operation must report an error or apply the specified update policy.

**Operation frequency matters too.** If 90% of requests are lookups by ID, optimizing lookup is usually more valuable than optimizing sorted traversal. Conversely, if the system continuously outputs lists sorted by deadline, ordering structures or secondary indexes can strongly impact performance.

## 5. Invariants: What Keeps Operations Keeping Data Valid

A **data structure invariant** is a condition that must hold before and after every valid public operation. Invariants help us prove an operation correct and catch bugs when data is modified.

Examples:

- **Array:** elements have valid index positions from `0` to `n - 1`; if the array is declared sorted, ordering is also an application invariant.
- **Linked list:** `next` pointers (and `prev` in doubly linked lists) must connect nodes properly; `head`/`tail` must match the front/back of the list.
- **Stack / queue:** removal operations must respect LIFO/FIFO respectively; elements must not be popped/dequeued from an empty structure without a defined handling policy.
- **Hash table:** the same key must have consistent hashing and equality rules; records must reside in locations retrievable under the collision-resolution rule.
- **Binary search tree:** left keys are smaller and right keys are larger than the current node under the chosen comparison and duplicate-key rule; operations must preserve that condition.
- **Min-heap:** a parent's key is no greater than its children's keys; hence the root holds an element with a minimum key.
- **DAG dependency graph:** edges must reference existing tasks and must not form directed cycles.

Suppose `T5` depends on `T3` and `T4`. Marking `T5` as "ready" when only `T3` is finished violates the business rule, even though the storage structure is uncorrupted. This shows there are both **structural invariants** (e.g., valid node links) and **domain invariants** (e.g., not starting while prerequisites remain).

When updating data stored across multiple structures, they must be kept **synchronized**: changing priority in a record while forgetting to update its corresponding position in the heap can cause the highest-priority lookup to return the wrong result. Solutions include updating both places, marking stale entries invalid, or maintaining a single source of truth depending on system requirements.

## 6. Time and Memory Cost of Operations

Let `n` denote the number of stored elements, `V` the number of vertices, and `E` the number of edges in a graph. Big-O complexity describes how cost grows as data size increases; it does not directly tell how many milliseconds an operation takes on a specific machine.

| Structure / storage | Notable operations | Typical cost | Trade-offs |
| --- | --- | --- | --- |
| **Dynamic array** | Get by index; append; insert/delete in middle | Access `O(1)`; append `O(1)` **amortized**; middle insert/delete `O(n)` | Relatively contiguous memory, good iteration; shifts elements on position change. |
| **Linked list** | Insert/delete at node when needed references are known | `O(1)` at known position; find position/index access `O(n)` | Pointer memory overhead; no direct index access. |
| **Stack / queue** | Add and remove at the designated end | `O(1)` with suitable implementation | Optimized for LIFO/FIFO, unsuitable for random search. |
| **Hash table** | Lookup, insert, delete by key | `O(1)` **average/expected**; worst case can be `O(n)` | Uses extra memory; does not inherently provide sorted key order. |
| **Self-balancing search tree** | Lookup, insert, delete key; in-order traversal | `O(log n)` for search/insert/delete | Must maintain balance; node and pointer overhead. |
| **Binary heap** | Peek min/max; insert; extract root | Peek root `O(1)`; insert/extract root `O(log n)` | Cannot quickly search an arbitrary key without a secondary index. |
| **Graph via adjacency list** | Traverse whole graph with BFS/DFS | `O(V + E)` time; graph storage `O(V + E)` memory | Good for traversing connectivity, while other queries depend on neighbor representation. |

These results come with specific assumptions. For example:

1. A dynamic array occasionally allocates and copies when growing capacity, so a single append can take `O(n)`; across a sequence of many appends, the **amortized** cost remains typically `O(1)`.
2. Deleting a node in a linked list is `O(1)` **only after locating the node and the links to update**; searching for a node by value is still typically `O(n)`.
3. A hash table can encounter key collisions, must rehash when resizing, and does not guarantee `O(1)` in all situations.
4. An **unbalanced** binary search tree can degenerate into a chain and make search/insert/delete take `O(n)`; the table above refers to self-balancing trees.
5. A graph using array-based adjacency lists must scan neighbors to check for an edge; if each adjacency list is a hash set, average edge-check cost can drop at the expense of extra memory.

**Memory is also a design cost.** A hash table typically needs empty slots to reduce collisions; a linked list needs pointers on every node; an adjacency matrix needs `O(V²)` cells even when there are few edges. Conversely, arrays often benefit from memory locality during traversal, so a solution with the same Big-O can still run faster in practice.

### Comparison Example by Need

Suppose there are `100,000` tasks and most requests look up by ID:

- Stored in an **unsorted array**: lookup by sequential scan takes up to `O(n)`.
- Stored in a **hash table by ID**: lookup typically achieves `O(1)` average with a good hash function and load factor.
- Stored in an **array sorted by ID**: binary search achieves `O(log n)`, but inserting a task while keeping the array sorted can take `O(n)` due to shifting elements.
- Stored in a **self-balancing search tree**: both lookup and maintaining order are `O(log n)`; suitable if you frequently need ordered key traversal or range queries.

If you also frequently need the highest-priority task, a heap can be added. However, each insertion, deletion, or priority change will require updating both the ID index and the priority structure, so write cost and consistency must be factored into the design.

## 7. Combined Design Example: Task Management System

From the three initial questions, we can build a design step by step.

**Data to store:** a task has a unique ID, title, status, priority, and deadline; tasks are added and modified over time.

**Relationships to store:** tasks belong to a project; one task can be a prerequisite for another; ready tasks may wait for processing in arrival order or priority order.

**Common operations:** find by ID, change status, return list of tasks affected by a delayed task, get next ready task, list tasks by deadline.

| Need | Initial representation | Reason |
| --- | --- | --- |
| Look up task by ID | Hash table `tasks_by_id` | Fast key lookup in the typical case. |
| Know dependent tasks | Directed graph via adjacency list | Represents multiple dependency relations and supports traversal. |
| Process tasks in arrival order | Queue | Guarantees FIFO. |
| Always pick highest-priority task | Heap | Fast peek of extreme element, insert/extract in `O(log n)`. |
| View all tasks by deadline | Sort on demand or maintain ordered structure | Choose based on read count, update count, and range query needs. |

The small example below illustrates **listing tasks directly or indirectly affected** by a task. The adjacency list holds edges from prerequisite tasks to dependent tasks; a queue supports breadth-first traversal (BFS), and a set avoids revisiting a task:

```python
from collections import deque

tasks_by_id = {
    "T1": "Requirements analysis",
    "T2": "Build API",
    "T3": "Testing",
    "T4": "Write documentation",
    "T5": "Release",
}

dependents = {
    "T1": {"T2"},
    "T2": {"T3", "T4"},
    "T3": {"T5"},
    "T4": {"T5"},
    "T5": set(),
}

def affected_tasks(start_id):
    if start_id not in tasks_by_id:
        raise KeyError(start_id)

    visited = {start_id}
    queue = deque([start_id])

    while queue:
        current = queue.popleft()
        for next_id in dependents[current]:
            if next_id not in visited:
                visited.add(next_id)
                queue.append(next_id)

    return visited - {start_id}

print(sorted(affected_tasks("T2")))  # ['T3', 'T4', 'T5']
```

With an adjacency list representation and standard hash set, a single traversal of the reachable subgraph takes at most `O(V + E)` time and uses `O(V)` auxiliary memory for `visited` and the queue. The snippet assumes every ID in `dependents` exists and the graph is kept consistent. `sorted(...)` on the print line is only for readable output; it is not part of the BFS algorithm.

Note: **dependency reachability** differs from **allowed execution order**. BFS lists potential impact propagation; to schedule tasks satisfying all prerequisites, you must check readiness conditions or use topological sorting on a DAG.

## 8. Process for Choosing a Data Structure for a New Problem

1. **List entities and attributes.** Identify IDs, data types, duplicate values, missing values, and expected scale.
2. **Sketch logical relationships.** Is there a linear sequence, hierarchy, dependency, or many-to-many connection? Can cycles occur?
3. **Write a concrete list of operations.** What does each operation take, return, how often does it occur, and what latency bounds apply?
4. **State the invariants.** What must always hold after insertion, deletion, and updates? What are the policies for empty data, duplicate keys, and invalid data?
5. **Compare time and memory costs.** Consider average, worst-case, and amortized costs; weigh trade-offs among fast lookup, fast updates, and ordered traversal.
6. **Choose a representation and test with realistic operations.** If multiple indexes are needed, define how to keep them synchronized; measure performance with sizes and read/write ratios close to the expected system.

### Self-Check Scenarios

**Scenario 1.** An application frequently retrieves elements by index and rarely inserts in the middle. Why is an array usually more suitable than a linked list?  
*Hint:* compare `O(1)` index access in an array with `O(n)` node traversal in a linked list.

**Scenario 2.** A system needs to add tasks and continuously pick the task with the smallest priority score. Should it use a queue or a heap?  
*Hint:* a queue serves arrival order; a heap serves extreme priority values. If two tasks share the same score, tie-breaking rules must also be specified.

**Scenario 3.** A dependency network allows one task to wait on multiple other tasks. Why might a simple tree be unsuitable?  
*Hint:* a node in a tree (except the root) usually has only one parent, whereas a graph allows multiple incoming edges into the same vertex.

**Scenario 4.** A single system uses a hash table for ID lookup and a heap for priority. When priority changes, what bug can arise?  
*Hint:* if you only edit the record without updating the heap, the highest-priority retrieval can return the wrong result.

---

**Takeaways:** Start with **what data**, **what relationships**, **which operations**, and **which invariants**. Only then choose a structure that delivers the right behavior at an appropriate time and memory cost. This is how to read, analyze, and select arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs in upcoming problems.
