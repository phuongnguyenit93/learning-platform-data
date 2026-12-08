# Tree Models, Graph Models, and Choosing Based on Real-World Relationships

A learning platform can organize its catalog **Programming → Computer Science → Algorithms** as a tree. Yet relationships between courses are different: the course **Algorithms** may require both **Data Structures** and **Discrete Mathematics**, meaning a course has multiple prerequisites. If we force every relationship into the same tree, we may have to duplicate courses, corrupt data, or fail to represent critical dependency paths.

**A data model** does not merely dictate how information is stored. It determines which relationships are represented faithfully, which invariants must be protected, and which algorithms can be applied. **Trees** fit hierarchical structures with a single unique path to each node. **Graphs** more broadly describe links, dependencies, connections, and paths among many objects.

This lesson belongs to the **Data Models** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity, while connecting models to programs, operating systems, networks, databases, and real-world problems.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **vertices/nodes**, **edges**, **paths**, **cycles**, **root**, **parent–child**, and **ancestor–descendant**.
2. Distinguish **trees**, **forests**, **directed graphs**, **undirected graphs**, and **directed acyclic graphs (DAGs)**.
3. Determine the conditions for a hierarchical model to truly be a tree: one root, every non-root node having exactly one parent, no cycles, and all nodes belonging to the same connected structure.
4. Distinguish **ownership/hierarchical structures** from **referential links**, **dependencies**, **membership**, and **many-to-many relationships**.
5. Choose appropriate representations: **parent pointer**, **adjacency list**, **edge list**, **adjacency matrix**, or relational tables in SQL.
6. Apply **DFS**, **BFS**, cycle detection, and topological sorting within valid scopes.
7. Analyze complexity in terms of vertex count **V**, edge count **E**, and depth **d**.
8. Design data invariants, tests, and update handling to avoid creating malformed structures or invalid relationships.

## 2. Start from Real-World Relationships, Not from Drawings

Before drawing a tree or graph, define:

- **What are the objects?** Courses, lessons, users, departments, documents, servers?
- **What are the object identifiers?** Immutable IDs or display names that can collide?
- **What does the relationship mean?** "Is a child of", "must be taken before", "links to", "belongs to group", "can access"?
- **Is the relationship directed?** "A requires B" differs from "B requires A"; "A is friends with B" may be symmetric per specification.
- **How many related objects can one object have?** One parent, multiple parents, unlimited members?
- **Are cycles allowed?** Network routes can loop; academic prerequisites generally should not loop.
- **Do relationships change over time?** Changing departments, updating course prerequisites, updating network routes?
- **What operations are needed?** Find parent, fetch all descendants, find a path, detect dependency cycles, answer many queries?

Choosing a tree or a graph must rest on **semantics and required operations**, not on whether data "looks like an org chart" or "is displayed indented".

### 2.1. Two Very Helpful Distinguishing Questions

**Question A:** Does every non-root element have **exactly one parent under the same relationship**, and can you reach every element from a single root without looping? If yes, a tree may fit.

**Question B:** Can an element have **multiple incoming links**, cross-links, or loops? If yes, a graph model or a **hybrid model** is needed: a tree for the primary hierarchy, plus reference edges for the remaining relationships.

Do not "force" a node with multiple parents into two duplicate nodes just to make a diagram look like a tree if the business requires them to be **the same object**.

## 3. Graphs: The General Model of Relationships

A graph is commonly written as:

\[
G=(V,E),
\]

where:

- \(V\): the set of **vertices (nodes)** representing objects.
- \(E\): the set of **edges** representing relationships between vertices.

### 3.1. Undirected Graphs

An edge between A and B is treated as an unordered pair:

\[
\{A,B\}.
\]

If a relationship is genuinely symmetric, such as "a direct physical cable connects two devices" without considering transmission direction, undirected edges can be used.

~~~mermaid
graph LR
    A["Device A"] --- B["Device B"]
    B --- C["Device C"]
    C --- A
~~~

The graph above contains a **cycle** A–B–C–A. For network connectivity, cycles can provide redundant paths. They are not automatically data errors.

### 3.2. Directed Graphs

A directed edge is an ordered pair:

\[
(u,v).
\]

It expresses direction from `u` to `v`. For example, if we adopt the convention **prerequisite → dependent course**, edge **A → B** means A must be taken before B.

~~~mermaid
flowchart LR
    L["Logic"] --> DS["Data Structures"]
    M["Discrete Mathematics"] --> AL["Algorithms"]
    DS --> AL
~~~

A → B **does not imply** B → A. If a relationship goes both ways, represent it according to model rules.

### 3.3. Vertices, Edges, and Identifiers

A course can change its name yet remain the same course. Therefore, an **ID** is usually a more stable identifier than a display name.

Example:

~~~text
Course ID = CS-120
Current Name = Data Structures
Previous Name = Basic Data Structures
~~~

If dependencies are stored by **name**, renaming can break links. If stored by **ID**, links stay intact while display attributes change.

Edges can also carry attributes: relationship type, weight, effective timestamp, creator, and status. We are then using a **property graph** or an equivalent representation in a relational database.

## 4. Trees: A Strongly Constrained Kind of Graph

### 4.1. Undirected Trees

An **undirected tree** is an undirected graph that is:

1. **Connected:** there is a path between every pair of vertices.
2. **Acyclic:** contains no cycles.

Key consequence: between any two vertices in a tree there is **exactly one simple path**. If there were two distinct simple paths, they would form a cycle; if there were none, the graph would be disconnected.

For a finite tree with \(V\) vertices:

\[
|E|=|V|-1.
\]

In a finite undirected graph, "connected and having \(V-1\) edges" is equivalent to "being a tree". However, **merely having \(V-1\) edges is not enough** if the graph is disconnected.

### 4.2. Rooted Trees

When one vertex is designated as the **root**, we organize relationships in the **parent → child** direction. Rooted trees typically define:

- **Root:** node with no parent.
- **Parent:** immediate predecessor.
- **Child:** immediate successor.
- **Ancestor:** predecessor across one or more levels.
- **Descendant:** successor across one or more levels.
- **Leaf:** node with no children.
- **Depth:** number of edges from the root to the node.
- **Height:** under the standard convention, longest edge count from the node down to a leaf below it.

Example:

~~~mermaid
flowchart TD
    R["Learning Platform"] --> C["Computer Science"]
    R --> D["Data Science"]
    C --> A["Algorithms"]
    C --> S["Data Structures"]
    D --> P["Data Analysis"]
~~~

Here:

- **Learning Platform** is the root.
- **Computer Science** is the parent of **Algorithms** and **Data Structures**.
- **Algorithms** is a leaf, at depth 2 if root depth is 0.
- The path from the root to **Algorithms** is unique.

### 4.3. One Parent, Multiple Children

In a rooted tree, **every non-root node has exactly one parent**. A parent node can have **0, 1, or many children**, unless the specification limits child count.

A "binary tree" is a special case where each node has **at most two children**, and in an ordered binary tree the **left/right** positions carry meaning. A category tree is not a binary tree by default.

### 4.4. Subtrees and Hierarchies

The **subtree** rooted at node `u` consists of `u` and all descendants of `u`. Extracting subtrees is useful for:

- Displaying the entire catalog under "Computer Science".
- Counting lessons inside a branch.
- Applying hierarchical permission inheritance, if system policy allows.
- Identifying which branch will be affected when moving or deleting a node.

## 5. How Do Forests, DAGs, and General Graphs Differ?

### 5.1. Forest

A **forest** is an undirected acyclic graph that **may be disconnected**. Each connected component of a forest is a tree.

In hierarchical data, if there are multiple roots such as "Program A" and "Program B", we have a **forest of rooted trees**. A **virtual root** can be added if a unified display interface is genuinely needed, yet keep virtual roots distinct from real business data.

### 5.2. DAG — Directed Acyclic Graph

A **DAG (directed acyclic graph)** is a directed graph with no directed cycles.

~~~mermaid
flowchart LR
    A["Discrete Mathematics"] --> C["Advanced Algorithms"]
    B["Data Structures"] --> C
    D["Intro Programming"] --> B
~~~

**Advanced Algorithms** has **two incoming edges** from different prerequisites. This DAG **is not a rooted tree under parent–child**, because a node can have multiple dependency sources.

A DAG can have multiple vertices with zero incoming edges and multiple distinct paths from one vertex to another. **Acyclicity** alone is not enough to make a graph a tree.

### 5.3. General Graphs

General graphs permit more complex relationships:

- **Multiple links** into the same object.
- **Cycles** when valid.
- **Bidirectional edges** or symmetric relationships.
- **Weighted edges**.
- **Multiple edge types**, such as "follows", "owns", "depends on", "same group".

| Property | Rooted Tree | Forest of Trees | DAG | General Graph |
| --- | --- | --- | --- | --- |
| Cycles along primary structure? | No | No | No directed cycles | Possible |
| Can one node have multiple parents under same relation? | No | No | Possible | Possible |
| Exactly one global root? | Yes | Not necessarily | Not necessarily | Not required |
| Unique path from root to every node? | Yes | Yes within each tree from its root | Not guaranteed | Not guaranteed |
| Used for | Strict hierarchical catalogs | Multiple independent catalogs | Prerequisites, dependencies | Networks, links, diverse relations |

## 6. End-to-End Example: A Learning Platform

Suppose a system has:

1. Topic categories, each subcategory sitting under **one parent category**.
2. Courses, where each course can appear in **multiple learning paths**.
3. Prerequisites, where a course can require **multiple other courses**.
4. Learners enrolling in many courses, and a course having many learners.
5. Lessons containing materials and cross-reference links across many topics.
6. Knowledge groups sharing a topic without a hierarchical relationship.

Forcing all six relationship types into one tree corrupts data or makes it unwieldy.

### 6.1. Analysis by Relationship Type

| Relationship | Meaning | Suitable Model | Reason |
| --- | --- | --- | --- |
| Parent–child category | A category has one parent in primary hierarchy | Tree or forest | Unique hierarchical path |
| Course in learning path | A course can belong to many paths | Many-to-many / bipartite graph | No single parent |
| Course A prerequisite of B | A must precede B, usually no cycles allowed | DAG | A course can have multiple prerequisites |
| Learner enrolls in course | Many learners and many courses | Many-to-many relationship | Edges carry attributes: enroll date, status |
| Document references document | Cross-links | Directed graph | Reference cycles may exist |
| Course tagging | Many courses share the same tags | Many-to-many relationship | Tags are reusable objects |

**A product typically needs multiple relationship models in parallel.** Trees are not competitors to graphs; mathematically, a tree is a kind of graph, while in software design we can use a tree for one relationship and general graphs for others.

## 7. When to Choose a Tree?

A tree is a good choice when data has **a clear ownership or containment hierarchy**:

- Every child node has exactly one parent under the primary relation.
- There are no cycles like "A belongs to B, and B belongs to A".
- You want breadcrumbs from the root to a node.
- You frequently query ancestors, descendants, depth, and subtrees.
- A branch can move as a single unit if business rules allow.

### 7.1. Category Model Example

~~~text
Platform
├── Software Development
│   ├── Computer Science
│   └── Web
└── Data
    ├── Data Analysis
    └── Machine Learning
~~~

If **Computer Science** has only **Software Development** as its parent, this structure fits a tree.

Yet if the lesson **Algorithmic Complexity** must appear under both **Computer Science** and **Optimization**, do not create two separate-ID content copies without a business reason. One design approach is:

- **Category tree** holds navigation hierarchy.
- **Lesson–category junction table** allows the same lesson to attach to multiple categories.

### 7.2. Caution from Filesystems

A directory tree is a very useful mental image. However, real filesystems can support **symbolic links, hard links, mount points**, or other reference types. When accounting for those links, path models can form graphs or reference structures that are no longer pure trees.

Thus, saying "a filesystem is a tree" usually describes **basic directory navigation**, not a claim that every link and object in every filesystem obeys tree invariants.

## 8. When Is a Graph Needed Instead of a Tree?

Consider a graph when:

1. **A node can have multiple parents or dependency sources.**
2. **Cross-links** exist across branches.
3. **Cycles are permitted** and carry business meaning.
4. You need to find **paths**, shortest hop counts, connectivity, connected components, or propagation impact.
5. Edges carry **weights, relationship types, status, or effective timestamps**.
6. Multiple object types and link types must be managed.

### 8.1. Prerequisites Are a DAG, Not a Tree

~~~mermaid
flowchart LR
    P["Intro Programming"] --> S["Data Structures"]
    M["Discrete Mathematics"] --> A["Algorithms"]
    S --> A
    A --> O["Optimization"]
    M --> O
~~~

Under the convention **prerequisite → dependent course**, **Optimization** can depend on both **Algorithms** and **Discrete Mathematics**. One cannot force each course to have only one incoming edge while preserving the same information.

If a cycle is created:

~~~text
A is a prerequisite of B
B is a prerequisite of C
C is a prerequisite of A
~~~

then no study order satisfies all conditions. **Cycles** are errors under strict prerequisite rules, even though cycles may be valid in network graphs or document cross-links.

### 8.2. Graphs Do Not Always Require a Graph Database

The logical model can be a graph while stored in:

- SQL **nodes** and **edges** tables.
- In-memory adjacency lists.
- Files listing edges.
- A specialized graph DBMS.

**Logical relationship model and storage technology are two distinct choices.** Evaluate query operations and scale before choosing a storage technology.

## 9. Distinguishing Relations, Direction, and Degree/Cardinality

### 9.1. Direction Is Not a Decorative Detail

A relationship:

~~~text
Course A -> Course B
~~~

must have an explicitly defined meaning. In this lesson, for prerequisites, edge **A → B** means **A must be studied before B**.

If you flip the edge convention to "B stores a list of its prerequisites", data and algorithms can still be correct, yet **topological-sort code must use the direction consistently**. Flipping an edge can reverse recommended order or break dependency checks.

### 9.2. One-to-One, One-to-Many, Many-to-Many

| Property | Example | Common Model |
| --- | --- | --- |
| One-to-one | One account has one primary profile in a given spec | Unique key or 1–1 relation |
| One-to-many | One parent category has many subcategories | Parent ID on child node |
| Many-to-many | Learners enroll in many courses; courses have many learners | Junction table or graph edges |
| Multiple link types | One document can "reference" and "supersede" another | Typed edges with attributes |

"Degree/cardinality of a relation" in this table means **cardinality in data modeling**, distinct from **vertex degree in graph theory**, which is the count of edges incident to a vertex per convention.

### 9.3. Edges with Multiple Attributes

An enrollment relationship is not just "learner linked to course":

~~~text
enrollment:
    student_id
    course_id
    enrolled_at
    status
    progress
~~~

If the business allows re-enrolling multiple times, a `student_id–course_id` pair can appear across **multiple cohorts**. Then the edge's identifying key must include cohort/enrollment ID, rather than mechanically placing a unique constraint on `(course_id, student_id)`.

## 10. Representing Trees via Parent Pointers

A simple approach stores each node with its parent ID:

~~~text
id       parent_id    name
root     NULL         Platform
dev      root         Development
cs       dev          Computer Science
web      dev          Web
data     root         Data
~~~

Each row has **at most one `parent_id`**, so the physical structure naturally fits the single-parent rule.

### 10.1. Python Example Building Child Lists

~~~python
parent_of = {
    "root": None,
    "dev": "root",
    "cs": "dev",
    "web": "dev",
    "data": "root",
}

children_of = {node: [] for node in parent_of}
for node, parent in parent_of.items():
    if parent is not None:
        children_of[parent].append(node)

print(children_of["dev"])  # ['cs', 'web']
~~~

Here **`parent_of`** stores the child → parent direction, while **`children_of`** stores parent → child list. The two representations serve different operations:

- Finding immediate parent via `parent_of`: `O(1)` average with a hash map.
- Listing immediate children via `children_of`: `O(number of children)`, once the index is built.
- Finding all descendants: traverse nodes in the subtree.

### 10.2. Parent ID Alone Does Not Guarantee a Valid Tree

A `parent_id` table can still contain:

- Non-existent parent, if referential constraints are missing.
- A node acting as its own parent.
- A cycle A → B → C → A.
- Multiple nodes with no parent, creating a forest or invalid data depending on requirements.
- Nodes disconnected from the main tree.

Therefore, **having a `parent_id` column is not proof** that the data satisfies all tree invariants.

## 11. Verifying Whether a Parent–Child Model Is Truly a Tree

Suppose each node is a key in a dictionary whose value is its parent or `None`. We want to verify:

1. Every non-`None` parent must exist.
2. There is **exactly one root**.
3. There are no cycles.
4. Every node is reachable from the root following parent → child edges.

### 11.1. Verification Code in Python

~~~python
def validate_rooted_tree(parent_of):
    if not parent_of:
        return False, "No nodes"

    nodes = set(parent_of)
    roots = [u for u, p in parent_of.items() if p is None]

    if len(roots) != 1:
        return False, "Exactly one root required"

    for u, p in parent_of.items():
        if p is not None and p not in nodes:
            return False, f"Parent {p} of {u} does not exist"
        if p == u:
            return False, f"Node {u} is its own parent"

    children = {u: [] for u in nodes}
    for u, p in parent_of.items():
        if p is not None:
            children[p].append(u)

    root = roots[0]
    visited = set()
    stack = [root]

    while stack:
        u = stack.pop()
        if u in visited:
            return False, "Cycle or duplicate link"
        visited.add(u)
        stack.extend(children[u])

    if visited != nodes:
        return False, "Unreachable node(s) from root"

    return True, "Valid tree"


print(validate_rooted_tree({
    "root": None,
    "A": "root",
    "B": "A",
}))
# (True, 'Valid tree')

print(validate_rooted_tree({
    "root": None,
    "A": "B",
    "B": "A",
}))
# (False, 'Unreachable node(s) from root')
~~~

In a structure enforcing **at most one parent per node**, a cycle detached from the root leaves at least one node unreachable; the function catches that via the `visited` check.

### 11.2. Complexity

For \(V\) nodes and \(V-1\) parent–child links in a valid tree, building the child lists and traversing takes **\(O(V)\)** time and **\(O(V)\)** auxiliary memory for `children`, `visited`, and `stack`.

For large datasets, building a full structural copy is not always required if indexes and other checks exist. Still, **preserve business invariants**, rather than merely optimizing speed.

### 11.3. A Tree May Be a Forest per Specification

If a product allows multiple independent training programs, each with its own root, do not impose **exactly one root** across the whole dataset. You can verify **each component is a tree** and accept a **forest**. The problem must decide this constraint before validation is written.

## 12. Adjacency Lists, Edge Lists, and Adjacency Matrices

### 12.1. Adjacency List

Stores each vertex along with its directly reachable neighbors:

~~~python
graph = {
    "Logic": ["DataStructures"],
    "Programming": ["DataStructures"],
    "DataStructures": ["Algorithms"],
    "DiscreteMath": ["Algorithms"],
    "Algorithms": [],
}
~~~

This example uses **prerequisite → dependent course** edges. Adjacency lists usually take **\(O(V+E)\)** memory and suit sparse graphs. Iterating over all neighbors of `u` costs proportional to the out-degree of `u`.

### 12.2. Edge List

~~~text
Logic -> DataStructures
Programming -> DataStructures
DataStructures -> Algorithms
DiscreteMath -> Algorithms
~~~

Edge lists are convenient for import/export, relational storage, batch processing, or network transfer. However, to quickly find **all outgoing edges from a vertex**, an index or conversion to an adjacency list is usually needed.

### 12.3. Adjacency Matrix

For \(V\) vertices indexed `0` to `V−1`, matrix \(M\) has:

\[
M[i][j]=
\begin{cases}
1,& \text{edge exists from } i \text{ to } j,\\
0,& \text{no edge}.
\end{cases}
\]

An adjacency matrix uses **\(O(V^2)\)** memory. Querying "is there an edge `i → j`?" can be \(O(1)\), yet iterating all neighbors of one vertex usually scans \(V\) entries, costing \(O(V)\).

### 12.4. Comparison

| Representation | Typical Memory | Check Edge `u → v` | Iterate Neighbors of `u` | When Useful |
| --- | --- | --- | --- | --- |
| Adjacency list using `list` | `O(V+E)` | `O(out-degree(u))` | `O(out-degree(u))` | Sparse graphs, BFS/DFS |
| Adjacency list using `set` | `O(V+E)` average | `O(1)` average | `O(out-degree(u))` | Frequent edge-existence queries |
| Unindexed edge list | `O(V+E)` | `O(E)` worst case | `O(E)` to filter | Import/export, sequential edge scans |
| Adjacency matrix | `O(V²)` | `O(1)` | `O(V)` | Dense graphs, frequent edge queries |

The table describes standard models. In real applications, object allocation, hashing, data formats, and machine memory can alter actual usage.

## 13. Traversing Trees and Graphs: DFS and BFS

### 13.1. Depth-First Search — DFS

**DFS** explores deep down one branch before backtracking to unvisited branches. It fits:

- Traversing subtrees and nested structures.
- Discovering connected components.
- Certain cycle-detection methods.
- Constructing topological orders or recursive processing on directed graphs under appropriate invariants.

DFS can use **recursion** or an **explicit stack**.

### 13.2. Breadth-First Search — BFS

**BFS** explores in layers of edge distance:

- Nodes 1 edge from the source.
- Then 2 edges away.
- Continuing across everything reachable.

In **unweighted graphs**, BFS finds paths with the **fewest edges**. When edges carry varying weights, "fewest edges" does not necessarily mean "lowest cost".

### 13.3. Python BFS Code for Shortest Path

~~~python
from collections import deque

def shortest_path_unweighted(graph, start, goal):
    # graph: node -> list of outgoing neighbor nodes.
    if start == goal:
        return [start]

    queue = deque([start])
    parent = {start: None}

    while queue:
        u = queue.popleft()

        for v in graph.get(u, []):
            if v in parent:
                continue

            parent[v] = u

            if v == goal:
                path = []
                cur = goal
                while cur is not None:
                    path.append(cur)
                    cur = parent[cur]
                return list(reversed(path))

            queue.append(v)

    return None


graph = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["D", "E"],
    "D": [],
    "E": ["F"],
    "F": [],
}

print(shortest_path_unweighted(graph, "A", "D"))
# ['A', 'B', 'D']

print(shortest_path_unweighted(graph, "D", "A"))
# None
~~~

Notes:

- **Directed graph:** A reaching D does not imply D reaches A.
- **`parent`** reconstructs the path.
- Start from `start` and mark upon discovery to avoid enqueueing the same vertex multiple times.

The example assumes `start` and `goal` are valid identifiers in the graph; real applications should validate inputs if the contract requires.

### 13.4. Python DFS Code Using a Stack

~~~python
def dfs_reachable(graph, start):
    stack = [start]
    visited = set()

    while stack:
        u = stack.pop()
        if u in visited:
            continue

        visited.add(u)
        for v in graph.get(u, []):
            if v not in visited:
                stack.append(v)

    return visited


print(dfs_reachable(graph, "A"))
# {'A', 'B', 'C', 'D', 'E', 'F'} as a set of elements.
~~~

**Do not use a `set`'s display order to infer DFS traversal order**, since sets do not record a fixed visitation sequence in the example above.

### 13.5. Why Is `visited` Needed?

If a graph has a cycle A → B → C → A and an algorithm keeps pushing neighbors **without recording already-processed vertices**, it can loop indefinitely or reprocess vertices excessively.

On a **rooted tree** traversed strictly parent → child, every node has only one parent so `visited` is not needed to prevent cycles if data genuinely obeys the invariant. Yet for external input data or general graphs, `visited` is crucial to avoid infinite loops.

### 13.6. Complexity

With an adjacency list, DFS/BFS visiting the reachable component takes **\(O(V+E)\)** time and **\(O(V)\)** auxiliary space for `visited`, stack/queue, or `parent`. For a tree of \(V\) nodes, \(E=V-1\), so time becomes \(O(V)\).

Using an adjacency matrix and scanning \(V\) entries to find each vertex's neighbors can cost \(O(V^2)\).

## 14. Finding Ancestors, Descendants, Paths, and Depth

On a rooted tree, many queries are simpler than on general graphs.

### 14.1. Finding a Node's Ancestors

Given `parent_of`:

~~~python
def ancestors(parent_of, node):
    if node not in parent_of:
        raise KeyError(node)

    result = []
    current = parent_of[node]

    while current is not None:
        result.append(current)
        current = parent_of[current]

    return result


parent_of = {
    "root": None,
    "dev": "root",
    "cs": "dev",
    "algo": "cs",
}

print(ancestors(parent_of, "algo"))
# ['cs', 'dev', 'root']
~~~

Time is \(O(h)\) where \(h\) is node depth; output memory is \(O(h)\). **Condition:** parent–child data must be valid, acyclic, and free of missing parents. Otherwise, infinite loops or lookup errors can occur.

### 14.2. Finding Descendants

A node can have many children, so finding all descendants typically requires DFS/BFS over **`children_of`**. Cost is proportional to the visited subtree size once child lists are indexed.

### 14.3. Unique Path in a Tree

In a tree, there is exactly one simple path between two nodes. One can find the **lowest common ancestor (LCA)** and join the two path segments.

With infrequent queries, walking upward from each node's parent suffices. For high-volume LCA queries on static trees, preprocessing techniques like **binary lifting** answer faster in exchange for extra memory and preprocessing cost.

There is no need to implement complex structures if a system has only a few hundred nodes and rare queries.

## 15. Cycle Detection: When Is a Cycle an Error?

Cycles carry different meanings depending on the relationship:

| Relationship | Can a Cycle Be Valid? | Why |
| --- | --- | --- |
| Parent–child category | No | A node would become its own ancestor |
| Strict prerequisites | No | Cannot order courses to satisfy all dependencies |
| Module build dependencies | Usually no | No valid topological build order exists |
| Links between doc pages | Yes | Two pages can cross-reference each other |
| Network connections | Yes | Can provide redundant routes |
| User follow graph | Yes | Two users can follow each other |

**Do not apply a "forbid all cycles" rule to every graph.** That is a business decision.

### 15.1. Watch Edge Direction

In a **directed graph**, a cycle is a directed edge sequence returning to its starting vertex, e.g., A → B → C → A. Two vertices connected by edge A → B do not form a cycle unless there is a path from B back to A.

In an **undirected graph**, during traversal, the edge leading immediately back to the parent we just arrived from is normally not counted as a cycle. Undirected cycle-detection algorithms must track parent information appropriately.

## 16. DAGs and Topological Sorting

If a dependency graph is a **DAG**, we can find a **topological order** such that for every edge `u → v`, `u` appears before `v`.

Example:

~~~text
Intro Programming -> Data Structures -> Algorithms
Discrete Math -------------------------> Algorithms
~~~

One valid order is:

~~~text
Intro Programming, Discrete Math, Data Structures, Algorithms
~~~

Another order can also be valid:

~~~text
Discrete Math, Intro Programming, Data Structures, Algorithms
~~~

This is a **partial order**: the data does not force a single unique ordering between independent courses.

### 16.1. Kahn's Algorithm

1. Compute the **in-degree** of every vertex.
2. Enqueue all vertices with in-degree 0.
3. Dequeue a vertex, append it to the result, and "remove" its outgoing edges by decrementing target in-degrees.
4. Whenever a target's in-degree reaches 0, enqueue it.
5. If all \(V\) vertices are output, a topological order is found. If unprocessed vertices remain, a directed cycle exists.

~~~python
from collections import deque

def topo_sort(graph):
    # Convention: prerequisite -> directly dependent courses.
    nodes = set(graph)
    for outgoing in graph.values():
        nodes.update(outgoing)

    indegree = {u: 0 for u in nodes}
    for u, outgoing in graph.items():
        for v in outgoing:
            indegree[v] += 1

    queue = deque(u for u in nodes if indegree[u] == 0)
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in graph.get(u, []):
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)

    if len(order) != len(nodes):
        raise ValueError("Dependency graph contains a cycle")

    return order


prerequisites = {
    "Programming": ["DataStructures"],
    "DiscreteMath": ["Algorithms"],
    "DataStructures": ["Algorithms"],
    "Algorithms": [],
}

order = topo_sort(prerequisites)
print(order)  # Exact order may vary, yet every edge points forward.
~~~

**Important note:** Because the code uses a **set** to collect vertices, initial queue order can vary across runs or environments. That is not a logic error because multiple topological orders can exist. If the product needs **deterministic** output, use a stable priority mechanism, such as a min-heap by ID with a defined tie-breaking rule.

### 16.2. Complexity

With an adjacency list and a `deque`, Kahn's algorithm runs in **\(O(V+E)\)** time and **\(O(V)\)** memory beyond the stored graph. Adding a min-heap to prioritize vertices by key can add a \(\log V\) factor from heap operations.

### 16.3. Topological Order Does Not Automatically Pick the Best Study Plan

Topological sorting guarantees only **valid dependency ordering**. It does not optimize a study schedule for:

- Learner availability.
- Workload per course.
- Currently open sections.
- Enrollment capacity.
- Learning goals.

Those requirements may need optimization algorithms, time constraints, or richer data models.

## 17. Storing Trees in a Relational Database

A simple schema uses the **adjacency list model**: each row stores a foreign key to its parent.

~~~sql
CREATE TABLE categories (
    category_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    parent_id BIGINT NULL REFERENCES categories(category_id),
    CHECK (parent_id IS NULL OR parent_id <> category_id)
);
~~~

This table expresses the parent–child relationship. Constraints:

- **PRIMARY KEY** keeps IDs unique.
- **FOREIGN KEY** ensures `parent_id` (if present) points to an existing ID, when the DB enforces foreign keys.
- **CHECK** forbids a node from being its own direct parent.

However, the schema **does not forbid longer cycles** like A → B → C → A and does not enforce having only one root. To keep trees valid during updates, validate at the appropriate layer inside a **transaction**, or use constraint mechanisms supported by the DBMS.

### 17.1. Querying Descendants with a Recursive CTE

Example using common SQL syntax in DBMSs supporting **`WITH RECURSIVE`**:

~~~sql
WITH RECURSIVE subtree(category_id, name, depth) AS (
    SELECT category_id, name, 0
    FROM categories
    WHERE category_id = :root_id

    UNION ALL

    SELECT child.category_id, child.name, parent.depth + 1
    FROM categories AS child
    JOIN subtree AS parent
        ON child.parent_id = parent.category_id
)
SELECT category_id, name, depth
FROM subtree
ORDER BY depth, category_id;
~~~

Meaning:

1. Start from the requested `category_id`.
2. Select children whose `parent_id` matches the found parent ID.
3. Repeat down subsequent levels.
4. Return the whole subtree along with relative depth.

**Safety condition:** data must be acyclic under parent–child, or the query must include loop-prevention / depth-limit safeguards. If data is corrupted with a cycle, a CTE using `UNION ALL` can recurse indefinitely or be terminated by DBMS limits.

### 17.2. Deleting and Moving Branches

When deleting a parent category, decide whether to:

- Delete the entire subtree?
- Promote children to the deleted category's parent?
- Reject deletion while children exist?
- Keep lessons while removing category links?

No single choice fits every product. **`ON DELETE CASCADE`** can be convenient yet can also delete far more data than intended if applied with the wrong semantics.

When **moving a node** to a new parent, verify the new parent **is not inside the moving node's own subtree**, otherwise a cycle is created. Checks and updates must be designed so concurrent contention cannot break the invariant.

## 18. Other Tree Storage Approaches: When to Use Which?

### 18.1. Parent Pointer / Adjacency List

Each node stores `parent_id`.

**Pros:** Simple, easy to express single-parent edge updates, fits many applications.

**Cons:** Multi-level descendant queries typically require recursive CTEs or multiple round-trips if unsupported.

### 18.2. Materialized Path

Stores the path from root to node, for example:

~~~text
/root/dev/cs/algo
~~~

**Pros:** Certain prefix path queries can work conveniently with appropriate indexes and encoding rules.

**Cons:** Moving a whole branch may require updating paths across many nodes; must handle delimiters, special characters, and avoid prefix collisions (e.g., `/a/` vs. `/ab/`).

### 18.3. Closure Table

Stores **ancestor–descendant** pairs along with distance:

~~~text
ancestor_id   descendant_id   distance
root          dev             1
root          cs              2
dev           cs              1
cs            cs              0
~~~

**Pros:** Ancestor/descendant queries can be fast with proper indexes.

**Cons:** Extra row count can grow large; updates, branch moves, and correctness maintenance are more complex.

### 18.4. Nested Sets

Assigns left/right traversal index intervals so subtree nodes fall within a parent's interval.

**Pros:** Efficient range-based subtree queries on relatively static trees.

**Cons:** Insertions or branch moves can force renumbering many intervals.

**Do not pick a tree storage method just because the technique sounds clever.** Evaluate **read/write ratio, node count, target queries, branch sizes, and concurrent update needs**.

## 19. Storing Graph Relationships in SQL

Suppose there is a courses table:

~~~sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL
);
~~~

We store dependency edges in a join table:

~~~sql
CREATE TABLE course_prerequisites (
    prerequisite_id BIGINT NOT NULL REFERENCES courses(course_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    PRIMARY KEY (prerequisite_id, course_id),
    CHECK (prerequisite_id <> course_id)
);
~~~

Under the edge convention:

~~~text
prerequisite_id -> course_id
~~~

This table allows:

- One course to be a prerequisite of many courses.
- One course to have many prerequisites.
- No duplicate edges for **the same ID pair**.
- No self-loops of length 1.

However, **`PRIMARY KEY` and `CHECK` do not prevent cycles of two or more vertices**. Validate when adding or editing edges if academic rules require a DAG.

### 19.1. Checking Dependency Cycles When Adding an Edge

To add edge `u → v` to an existing DAG:

> If the current graph already has a path **v → … → u**, adding `u → v` creates a cycle.

Therefore, before adding an edge, check **whether `u` is reachable from `v`**. If yes, reject it. For `u=v`, the cycle is immediate.

The check can use DFS/BFS in \(O(V+E)\) worst-case time. Under heavy updates, advanced structures, caches, or batch checking can reduce cost.

**Concurrency issue:** If two transactions concurrently add two different edges, each transaction may check against a snapshot that does not yet include the other's edge. Hence check-and-write requires strong enough **isolation or synchronization** to protect the invariant, not merely frontend checks.

### 19.2. Graphs with Multiple Edge Types

A general table might look like:

~~~text
relations:
    relation_id
    source_id
    target_id
    relation_type
    created_at
    valid_from
    valid_to
~~~

This design helps when many object and relationship types share infrastructure, yet constraints must be specified per **`relation_type`**: `"prerequisite"` edges may forbid cycles, whereas `"reference"` edges allow cycles.

Dumping every relationship into one untyped edge pool makes it very hard to distinguish **fetching descendants** from **finding related documents**.

## 20. Categories, Tags, and Intentional Duplication

A lesson can belong to:

- One primary position in a category tree.
- Multiple topic tags.
- Multiple learning paths.
- Multiple "next", "related", or "further reading" recommendations.

Example:

~~~text
Lesson ID: L-075
Title: Algorithmic Complexity
Primary category: Computer Science / Cost Analysis
Tags: algorithms, optimization, Big-O
Learning paths: CS Intro, Backend Development
~~~

An architecture might keep:

- **Category tree** for breadcrumbs and primary navigation.
- **`lesson_tags` table** for attaching multiple tags.
- **`path_lessons` table** for multiple learning paths.
- **`lesson_relations` table** for reference or dependency links.

Avoid duplicating identical lesson content records just because a lesson appears in multiple places. If the business genuinely requires **separate versions** per path, assign distinct IDs and explicit versioning deliberately.

## 21. When Relationships Change Over Time

An org chart today may be a tree, yet tomorrow an employee transfers departments. If the system keeps **history**, the same employee can have multiple "belongs to department" links across different periods.

Looking at **a single effective timestamp**, the relationship may be a tree. Aggregating all historical records without filtering by time makes one person appear to have multiple parents.

### 21.1. Effective-Dated Relationships

A record might contain:

~~~text
employee_id
department_id
valid_from
valid_to
~~~

The rule could be: **at any point in time, an employee belongs to exactly one primary department**. Yet across different periods, they can belong to different departments.

Therefore, before deciding "single parent or multiple parents", clarify **whether you are modeling a current snapshot or full history**.

### 21.2. Matrix Organization Relationships

An employee may report to a **line manager** while collaborating with a **project manager**. When two relationships carry different semantics, do not treat them as "illegal two parents" in the same tree:

- **`line_manager`** can form a management tree or forest.
- **`project_assignment`** can form a many-to-many graph.
- **`approver`** can be another edge with temporal conditions.

Separating distinct relationship types usually yields a clearer model than forcing everything into one hierarchy.

## 22. Complexity and Query Scale

### 22.1. Comparison by V and E

| Task | Model / Representation | Typical Cost |
| --- | --- | --- |
| Get immediate parent of node | Parent ID with key lookup | `O(1)` average in hash map; SQL also depends on indexes/I/O |
| List immediate children | Indexed `children_of` | `O(number of children)` |
| Get entire subtree | DFS/BFS on child lists | `O(subtree node count)` |
| Traverse whole graph | DFS/BFS on adjacency list | `O(V+E)` |
| Check path `u → v` | DFS/BFS | `O(V+E)` worst case |
| Topological sort of DAG | Kahn with `deque` | `O(V+E)` |
| Lookup arbitrary edge | Adjacency matrix | `O(1)`, yet costs `O(V²)` memory |
| Iterate neighbors | Adjacency matrix | `O(V)` per vertex |
| Iterate neighbors | Adjacency list | `O(out-degree)` |

For a **tree** with \(V\) vertices, \(E=V-1\), so full traversal is \(O(V)\). For a **dense graph**, \(E\) can be \(\Theta(V^2)\), so full traversal can be \(\Theta(V^2)\).

### 22.2. Depth and Stack

In very deep trees, recursive DFS can need \(O(d)\) call frames, where \(d\) is maximum depth. If \(d\) is large, runtimes can hit recursion or stack limits.

Using an **explicit stack** keeps traversal under control without removing overall memory limits. For very wide trees, **BFS** can require a queue holding a huge number of nodes on one level. Choosing DFS vs. BFS therefore depends on **data shape** and query goals.

### 22.3. Indexes and Workload

A representation suitable for hundreds of nodes may not be optimal for hundreds of millions of edges. Consider:

- Dominant queries: immediate parent, descendants, paths, neighbors, connectivity?
- Read/write ratio and edge churn frequency.
- Typical number of relationship hops queried.
- Does data fit in RAM or must it be read from disk?
- Need queries over the network or executed close to storage?
- Need a consistent result at a single **snapshot** while data changes?

There is no reason to pick a graph database for every many-to-many relationship, nor to force deep multi-hop traversals into simple SQL queries if the workload suits specialized graph traversal engines.

## 23. Authorization and Data Safety

Model selection directly impacts **access control**.

### 23.1. Tree-Based Authorization

A system might define:

> A user permitted to view a parent category is permitted to view its subcategories, unless an override rule specifies otherwise.

This rule leverages ancestor–descendant relations in a tree. Yet "inherited permission" **is not an automatic mathematical property of trees**; it is an **application policy**.

### 23.2. Cross-Links Can Alter Access Paths

If a lesson belongs to two categories, or one document links to another, the system must distinguish:

- **Permission to see the link**.
- **Permission to read the target content**.
- **Permission to edit the target content**.

Never assume a user has access to document B merely because they can see link A → B. If internal links could expose sensitive data, APIs must check permissions at **the target object**, not only along the navigation path.

### 23.3. Resource Limits During Graph Traversal

Untrusted data can create many edges, cycles, or extreme depth. An API querying relationships should consider:

- Traversal depth limits.
- Maximum returned node/edge counts.
- Pagination or streaming.
- Timeouts.
- Protection against multi-hop query amplification.
- How to report when results are capped: **complete** vs. **partial**.

This is where graph models connect to CPU, RAM, database, and network-bandwidth limits.

## 24. Process for Choosing a Data Model

~~~mermaid
flowchart TD
    A["Define objects and relationship types"] --> B{"Does each node have exactly one parent in the primary relation?"}
    B -->|Yes| C{"Acyclic and clear single root?"}
    C -->|Yes| T["Tree or forest"]
    C -->|No| G["Graph or fix invariants"]
    B -->|No| D{"Directed relation with cycles forbidden?"}
    D -->|Yes| DAG["DAG"]
    D -->|No| G2["General graph"]
    T --> Q["Choose representation and queries"]
    DAG --> Q
    G --> Q
    G2 --> Q
    Q --> R["Data constraints, transactions, and testing"]
~~~

### 24.1. Decision Questions

1. **Which relationship is primary?** Parent–child or dependency/path?
2. **Can an object appear in multiple branches while remaining one object?**
3. **Are edges directed or undirected?**
4. **Are cycles valid or errors?**
5. **Do we need parents, descendants, paths, ordering, or connected sets?**
6. **Do edges carry attributes and effective timestamps?**
7. **Do object identifiers stay durable across renames?**
8. **Which invariants must be protected at the DB/transaction layer?**
9. **What are node count, edge count, depth, and query frequency?**
10. **Does data change concurrently; is a consistent snapshot needed?**

**The answer is often a hybrid model**: a tree for primary hierarchy, plus junction tables or graph relations for other connections.

## 25. Common Misconceptions

| Misconception | Why Is It Wrong? | Fix |
| --- | --- | --- |
| "Hierarchical data means only a tree is needed" | Secondary relations and cross-links may exist | Classify each relationship type |
| "A DAG is a tree" | A DAG vertex can have multiple parents and paths | Check single-parent and unique-path rules |
| "Having `V−1` edges makes a tree" | The graph may be disconnected | Require connectedness and acyclicity |
| "Parent ID guarantees no cycles" | Foreign keys don't block A → B → C → A | Check invariants on add/move |
| "Node in two categories means two copies" | Loses identity and causes data drift | Store one object and multiple links |
| "Edge A → B equals B → A" | Directed relationships are asymmetric | Define direction semantics clearly |
| "All cycles are errors" | Network and reference graphs have valid cycles | Forbid cycles by **relationship type** |
| "DFS/BFS always finds lowest-cost path" | BFS minimizes hop count, not arbitrary weights | Pick algorithms matching edge weights |
| "No `visited` needed since data is tree-like" | Bad data or cross-links can cause loops | Validate inputs, use `visited` appropriately |
| "SQL cannot store graphs" | Edge tables represent graphs cleanly | Choose storage by queries and scale |
| "Many edges always require a graph DB" | Scale and workload may fit SQL well | Benchmark realistic queries |
| "Topological order is unique" | Independent vertices can swap order | Add a tie-breaker if determinism is needed |
| "Having a link means having access rights" | Permissions are an independent policy | Check authorization on the target object |
| "Tree queries can ignore time" | Relations can change during traversal | Use appropriate snapshots/transactions |

## 26. Practice Exercises

### Exercise 1 — Identifying Models

Given the cases:

1. Course categories, each having exactly one parent except the root.
2. Each course can have two or more prerequisites, with cycles disallowed.
3. Device network with bidirectional connections and redundant routes.
4. Learners enrolling in many courses, each course having many learners.

Choose tree, DAG, general graph, or many-to-many relational model for each case, with a brief explanation.

### Exercise 2 — Counting Edges in a Tree

A finite undirected tree has 15 nodes. How many edges does it have? If a graph has 15 nodes and 14 edges, is it guaranteed to be a tree? What additional condition is needed?

### Exercise 3 — Identifying Parent–Child Structure

Given:

~~~text
A -> NULL
B -> A
C -> A
D -> B
E -> C
~~~

Identify the root, leaves, ancestors of D, and depth of E if the root has depth 0.

### Exercise 4 — Cycles in Category Relationships

Given:

~~~text
A -> B
B -> C
C -> A
~~~

Here arrows mean **child → parent**. Why can this not be a rooted tree? If an external `root` node is added, does that cycle automatically vanish?

### Exercise 5 — Tree or DAG?

"Advanced Algorithms" requires both "Data Structures" and "Discrete Mathematics". Can the prerequisite relationship be treated as a tree? If you want a category navigation tree while keeping dependencies, how should you design it?

### Exercise 6 — Representation Complexity

Compare memory usage of adjacency list vs. adjacency matrix on a graph with \(V\) nodes and \(E\) edges. With \(V=10,000\) and \(E\approx20,000\), which representation is typically more compact in asymptotic growth?

### Exercise 7 — BFS and DFS

Given the directed graph:

~~~text
A -> B, A -> C
B -> D
C -> D, C -> E
D -> (no outgoing edges)
E -> F
F -> (no outgoing edges)
~~~

1. What fewest-edge path to D can BFS from A find?
2. Is there a directed path from D back to A?
3. Why should `visited` be used when graphs have cycles?

### Exercise 8 — Topological Sort

Given edges:

~~~text
Programming -> DataStructures
DiscreteMath -> Algorithms
DataStructures -> Algorithms
~~~

Write two different topological orders and explain why both are valid.

### Exercise 9 — Adding a Cycle-Creating Edge

A graph has edges A → B, B → C. Is adding C → A valid if the graph must be a DAG? What path query can check validity before adding it?

### Exercise 10 — SQL and Invariants

A table has `category_id`, `name`, `parent_id` with `parent_id` as a self-referencing foreign key. Which invariants remain unguaranteed by `FOREIGN KEY` and a `CHECK` forbidding `parent_id = category_id` alone?

### Exercise 11 — Temporal Data

Employee P belonged to department A from January to June, then department B from July onward. A query aggregating history sees P had two departments. Can you conclude the current department relationship cannot be a tree? Why or why not?

### Exercise 12 — Real Application Design

A learning platform has hierarchical categories, courses appearing in multiple learning paths, prerequisites, topic tags, and learner enrollments. Propose the necessary tables/structures, specifying which relationships use trees and which are many-to-many or DAGs.

### Exercise 13 — Consistency on Update

Two concurrent transactions add edges to a prerequisite graph. Each checks that its own edge creates no cycle before writing. Why can a cycle still appear once both transactions complete? At what layer must the invariant be protected?

### Exercise 14 — Permission and Resource Risks

An API returns "all related documents" by traversing a reference graph. List at least four risks involving access control, cycles, oversized results, or changing data, and propose handling mechanisms.

## 27. Solution Hints

**Exercise 1.** (1) Tree or forest depending on root count; (2) DAG because multiple prerequisites are allowed and cycles are forbidden; (3) general undirected graph if links are treated as symmetric and cyclic; (4) many-to-many relationship, representable as a bipartite graph or junction table.

**Exercise 2.** A 15-node tree has 14 edges. Yet 14 edges alone is insufficient; **connectedness** (or equivalently acyclicity plus the right edge count) is needed.

**Exercise 3.** A is the root. D and E are leaves. Ancestors of D are B, A. Depth of E is 2.

**Exercise 4.** A, B, C form a parent–child cycle, so there is no ancestor chain terminating at a root. Adding a root without breaking or fixing the cycle does not turn the structure into a tree.

**Exercise 5.** Not a tree under prerequisites because a course can receive incoming edges from multiple courses. Use a separate **category tree** and a **prerequisite edge table** forming a DAG.

**Exercise 6.** Adjacency list is \(O(V+E)\); adjacency matrix is \(O(V^2)\). With \(V=10,000\) and \(E\approx20,000\), the graph is very sparse relative to \(V^2\), so an adjacency list is typically much more compact in asymptotic growth and practical representation.

**Exercise 7.** BFS can return A → B → D (or A → C → D under a different neighbor order), both 2 edges long. There is no path D → A since D has no outgoing edges. `visited` prevents infinite loops on cycles and avoids reprocessing vertices.

**Exercise 8.** Two examples: `Programming, DiscreteMath, DataStructures, Algorithms`; or `DiscreteMath, Programming, DataStructures, Algorithms`. Both satisfy `u` appearing before `v` for every edge `u → v`.

**Exercise 9.** Invalid because adding C → A creates cycle A → B → C → A. Before adding `u → v`, check whether **`v` has a path to `u`**; here check path A → C, which exists, so reject.

**Exercise 10.** Does not guarantee a single root, no cycles of length > 1, reachability of all nodes from the root, or branch move/delete policies. Those rules must be enforced at an appropriately designed layer.

**Exercise 11.** No. At **any single point in time**, P can belong to exactly one department. Multiple links across full history do not mean multiple parents simultaneously; an effective-time model is needed.

**Exercise 12.** Table `categories(id,parent_id)` for the tree; `courses` and `lessons` with their own IDs; `course_paths` and `path_courses` for many-to-many; `course_prerequisites(prerequisite_id,course_id)` for the DAG; `tags` and `course_tags/lesson_tags` for tagging; `enrollments(student_id,course_id,...)` for learner enrollments. Do not use a single `parent_id` to replace all relationships.

**Exercise 13.** The two transactions can check against different snapshots, neither seeing the edge being added by the other. Each individual edge appears acyclic, yet both combined form a cycle. Checking and writing must use **transactions / isolation / locking or synchronization** strong enough to protect the joint invariant.

**Exercise 14.** Risks include cycles causing infinite loops; leaking target documents the user lacks permission to view; overly deep/wide graph queries causing overload; data updating mid-traversal yielding inconsistent results. Use **`visited`**, per-target permission checks, depth/result/timeout limits, pagination, and appropriate snapshots; explicitly state whether results are complete or truncated.

## 28. Pre-Implementation Self-Check List

- [ ] Defined **objects** and **stable IDs** for every node?
- [ ] Separated **relationship types** instead of lumping everything into "parent"?
- [ ] Defined edge direction, symmetry, and semantics for each relationship?
- [ ] Does each node have **one parent or multiple parents** under the primary relationship?
- [ ] Is there one root, multiple roots, or no root required?
- [ ] Specified whether **cycles are valid or forbidden** per relationship type?
- [ ] Distinguished trees, forests, DAGs, and general graphs?
- [ ] Selected representation by query needs: parent pointer, adjacency list, edge list, or matrix?
- [ ] Identified invariants to protect when adding, deleting, or moving nodes/edges?
- [ ] Added appropriate foreign-key, unique, check, and cycle constraints?
- [ ] When data updates concurrently, are checking and writing **consistent**?
- [ ] When using DFS/BFS, is `visited` used to prevent cycles?
- [ ] When using topological sort, is the graph verified to be a DAG?
- [ ] Analyzed cost in terms of **V, E, d**, memory, and data characteristics?
- [ ] Added depth/node limits for external query requests?
- [ ] Enforced target-object permissions when traversing links?
- [ ] Distinguished **current** relationships from **historical** ones?
- [ ] Tested cycles, multiple parents, duplicate edges, orphan nodes, multiple roots, and very large datasets?

## 29. Summary

**Trees** model hierarchical relationships well: one root, one parent per non-root node, no cycles, and a unique path from the root to every node. **Forests** allow multiple independent trees. **DAGs** model directed acyclic dependencies that may have multiple dependency sources. **General graphs** express links, paths, weights, multiple edge types, and practically meaningful cycles.

Choosing the right model means choosing **the right relationships**, not merely choosing a neat structure to draw in a UI. A product may simultaneously need a **category tree**, a **prerequisite DAG**, and **many-to-many relationships** for learners, learning paths, tags, and materials. Data storage can rely on SQL, adjacency lists, or a graph DBMS depending on queries and operational cost.

When designing, always ask: **"What does this relationship mean, which structures does it allow, what queries are needed, and which invariants must always hold as data changes?"** Answering those questions ensures models reflect reality, algorithms run correctly, and systems scale safely.
