# Choosing set, relation, function, or graph models

In the **Computer Science Mathematical Foundations** module, mathematical models help turn a real-world situation into a structure that can be analyzed and processed algorithmically. Four common foundational tools are **sets**, **relations**, **functions**, and **graphs**. They are related to one another yet represent different kinds of structures: sets describe elements and grouping; relations describe pairs or tuples of elements that are linked; functions describe rule-based output assignments; graphs represent objects together with the connections between them. Choosing the right model starts from the question to be answered, the constraints to be maintained, and the operations the system needs to perform.

## 1. Starting from the structure of the problem

Before choosing a model, describe the data and behavior with concrete questions:

- What objects exist? What identifier and type does each object have?
- Do we only need to know whether an object belongs to a group?
- Do we need to describe which objects are related to one another?
- Does each input have exactly one output, or can it have multiple outputs?
- Do we need to describe paths, dependency chains, connectivity, or flows between objects?
- What does the system need to query, update, or compute frequently?

For example, in a course registration system:

- Sets describe the set of students and the set of courses.
- Relations describe which student is enrolled in which course.
- Functions describe mapping a student ID to a unique student profile.
- Graphs describe prerequisite courses or dependencies between subjects.

A real-world problem may require multiple models at the same time. The goal is to use each model for the exact structure it represents well.

## 2. Modeling with sets

A **set** is an unordered collection of distinct elements. If `x` is an element of set `A`, write `x∈A`; if not, write `x∉A`.

Example:

```text
Students = {sv01, sv02, sv03}
Courses  = {CS101, CS202, MA105}
```

Sets are suitable when the question concerns whether an element belongs to a group, or when combining, comparing, or filtering groups.

### 2.1. Set operations

For two sets `A` and `B`:

| Operation | Notation | Meaning |
|---|---|---|
| Union | `A∪B` | Elements belonging to `A` or `B` or both |
| Intersection | `A∩B` | Elements belonging to both `A` and `B` |
| Difference | `A\B` | Elements belonging to `A` but not to `B` |
| Complement | `Aᶜ` | Elements of the universal set not belonging to `A` |
| Subset | `A⊆B` | Every element of `A` belongs to `B` |

For example, if `A` is the set of students enrolled in databases and `B` is the set of students enrolled in computer networks, then `A∩B` is the group enrolled in both courses, while `A\B` is the group enrolled only in databases among the two groups under consideration.

### 2.2. Sets and multisets

By mathematical definition, a set does not contain duplicate elements. If data must retain multiplicity or counts, we need another structure such as a multiset, list, or frequency table.

For example, the set `{a,a,b}` equals `{a,b}`. However, the list `[a,a,b]` keeps two occurrences of `a`. Confusing a set with a list can lose information about order or repetition counts.

### 2.3. When to choose a set?

Choose a set when:

- Membership in a group is what matters.
- Order does not matter.
- Each element only needs to appear once.
- You need to perform union, intersection, difference, subset checks, or deduplication.

Example: the set of user permissions `{read, write, export}` is suitable for describing which permissions a user has. If you need to know who granted a permission, when it was granted, or which group it was inherited from, a single permission set is not enough; relations or structured data are needed.

## 3. Modeling with relations

Given two sets `A` and `B`. A **binary relation** from `A` to `B` is a subset of the Cartesian product:

```text
R ⊆ A×B
A×B = {(a,b) | a∈A và b∈B}
```

If `(a,b)∈R`, we say `a` is related to `b` by `R`, and can write `aRb`.

Unlike a function, an element of `A` may be related to zero, one, or multiple elements of `B`. Multiple elements in `A` may also be related to the same element in `B`.

### 3.1. Course enrollment relation example

Given:

```text
S = {sv01, sv02, sv03}
C = {CS101, CS202}
```

The relation `Enroll⊆S×C` can be:

```text
Enroll = {
  (sv01, CS101),
  (sv01, CS202),
  (sv02, CS101),
  (sv03, CS202)
}
```

`sv01` is enrolled in two courses; `CS101` has two students enrolled. This is a many-to-many relation, not a function from students to courses.

### 3.2. Domain and range of a relation

For a relation `R⊆A×B`:

- The domain of the relation is the set of elements `a∈A` appearing in at least one pair of `R`.
- The range (image) is the set of elements `b∈B` appearing in at least one pair of `R`.

Not every element of `A` or `B` has to appear in the relation.

### 3.3. Relations on a set

A binary relation **on** set `A` is a subset `R⊆A×A`. Examples include the “less than” relation on integers, the “same class” relation on students, or the “can access” relation on resources.

Some commonly used properties:

- **Reflexive:** `aRa` for all `a∈A`.
- **Symmetric:** if `aRb` then `bRa`.
- **Antisymmetric:** if `aRb` and `bRa` then `a=b`.
- **Transitive:** if `aRb` and `bRc` then `aRc`.

An equivalence relation is a reflexive, symmetric, and transitive relation. It partitions a set into disjoint equivalence classes. A partial order relation is a reflexive, antisymmetric, and transitive relation.

For example, “has the same birthday” is an equivalence relation on the set of people; “is a subset of” is a partial order relation on a collection of sets.

### 3.4. N-ary relations

Not every relation connects only two sets. A ternary relation has the form:

```text
R ⊆ A×B×C
```

For example, an assignment record might consist of `(employee, project, role)`. In databases, a table with multiple columns typically represents an n-ary relation among domains.

### 3.5. When to choose a relation?

Choose a relation when:

- One object can relate to multiple other objects.
- The relation does not necessarily determine a unique result.
- Symmetry, transitivity, ordering, or equivalence needs to be described.
- Pairings, enrollments, access permissions, dependencies, or compatibility need to be represented.

If relational data has attributes such as timestamp, status, or role, each link can be modeled as a record with keys and additional attributes.

## 4. Modeling with functions

A **function** `f:A→B` assigns to each element `a∈A` exactly one element `b∈B`, denoted `f(a)=b`.

Two requirements form the definition of a function:

1. **Existence (totality):** every element in the domain `A` has an output.
2. **Uniqueness:** each input has only one output.

A function does not require distinct inputs to have distinct outputs. Multiple inputs may map to the same output.

### 4.1. A function is a special relation

The graph of a function `f:A→B` is the set of pairs:

```text
Graph(f) = {(a,f(a)) | a∈A}
```

This is a sub-relation of `A×B`, where each `a∈A` appears exactly once in the first position. Therefore every total function is a relation satisfying existence and uniqueness on inputs.

For example, `studentIdToEmail` is a function if every valid student ID has exactly one primary email address defined at the time considered. If a student has multiple emails, that model is a relation or a function into a set of emails, depending on the question.

### 4.2. Total functions and partial functions

A total function `f:A→B` must be defined for every element of `A`. A partial function may be undefined at some inputs.

For example, division `f(x,y)=x/y` on real numbers is undefined when `y=0`. It can be modeled as a partial function on the domain:

```text
D = {(x,y)∈ℝ² | y≠0}
f: D → ℝ
```

Or the function can be designed with a return type indicating possible failure, such as `Option<Result>` or `Either<Error, Value>` in programming.

### 4.3. Injective, surjective, and bijective

For `f:A→B`:

- **Injective:** `f(a₁)=f(a₂)` implies `a₁=a₂`. Distinct inputs are never merged into the same output.
- **Surjective:** for every `b∈B`, there exists `a∈A` such that `f(a)=b`. Every element of the codomain is reached.
- **Bijective:** both injective and surjective; every element of `B` corresponds to exactly one element of `A`.

A bijection has an inverse function `f⁻¹:B→A`. An injection that is not surjective can have an inverse from the image `f(A)` to `A`, whereas a surjection that is not injective has no single-valued inverse function over all of `B`.

### 4.4. Function composition

If `f:A→B` and `g:B→C`, the composition is:

```text
(g∘f)(a)=g(f(a))
```

Composition allows chaining transformation steps. For example, a student ID maps to a profile, and the profile maps to the managing department. It is necessary to ensure the output of the previous function lies in the domain of the next function.

### 4.5. When to choose a function?

Choose a function when:

- Each input must determine exactly one result.
- A deterministic transformation, lookup, or computation needs to be described.
- Injectivity, surjectivity, bijectivity, or invertibility needs to be analyzed.
- Multiple processing steps need to be composed by clear rules.

If one input can yield multiple valid results, do not force the data into a single-valued function unless there is a rule to pick one result. Use a relation or a function returning a set of results.

## 5. Modeling with graphs

A **graph** is a structure consisting of a set of vertices and a set of edges connecting the vertices. A graph is suitable when the primary concern is connection structure, paths, cycles, connected components, or flows.

A simple undirected graph is typically defined as:

```text
G=(V,E)
E ⊆ {{u,v} | u,v∈V, u≠v}
```

A general directed graph is typically defined as:

```text
G=(V,E)
E ⊆ V×V
```

In a directed graph, the edge `(u,v)` goes from `u` to `v`; in general `(u,v)` differs from `(v,u)`. In an undirected graph, the edge `{u,v}` has no direction.

### 5.1. Vertices, edges, and degree

- **Vertex:** represents an object.
- **Edge:** represents a connection between two vertices.
- **Degree of a vertex:** number of edges incident to the vertex in an undirected graph.
- **In-degree:** number of edges entering a vertex in a directed graph.
- **Out-degree:** number of edges leaving a vertex in a directed graph.

A graph can have weights on edges, such as distance, cost, time, or capacity. We can then model weights with a function `w:E→ℝ`.

### 5.2. Paths and cycles

A path is a sequence of vertices in which any two consecutive vertices are joined by an edge consistent with the graph's direction. A closed path whose start and end vertices coincide is a cycle.

Example:

```text
A → B → D
A → C → D
```

If edges have weights, the path cost is the sum of edge weights along the path. The shortest path problem finds a path with minimum total weight among valid paths.

### 5.3. Directed acyclic graphs

A directed acyclic graph (DAG) is a directed graph containing no directed cycles. DAGs are suitable for representing dependency orders:

- One task must finish before another task.
- One course is a prerequisite for another course.
- One software build step depends on the output of a previous step.

A DAG has a topological ordering: an arrangement of vertices such that every edge `u→v` places `u` before `v`. If the graph has a cycle, no topological ordering exists.

### 5.4. When to choose a graph?

Choose a graph when:

- A network of connections among objects needs to be described.
- Paths, cycles, connected components, or shortest paths need to be found.
- Dependency relations form a network rather than just a single chain.
- Global connectivity structure needs to be analyzed.

Directed graphs usually suit asymmetric relations such as dependencies or directional flows. Undirected graphs suit bidirectional connections such as symmetric friendships or two-way roads.

## 6. How are relations and graphs connected?

A binary relation `R⊆A×A` can be represented as a directed graph:

- Each element of `A` is a vertex.
- Each pair `(a,b)∈R` is a directed edge `a→b`.

Thus, a directed graph is a visualization of a binary relation on a vertex set. However, in practice, the term “graph” usually emphasizes network structure and network algorithms, while “relation” emphasizes logical conditions that pairs of elements must satisfy.

For example, the prerequisite relation `Prereq⊆Courses×Courses` can be represented as a directed graph. If `CS101` is a prerequisite for `CS202`, we have the edge `CS101→CS202`.

For an equivalence relation, the corresponding graph has self-loops and bidirectional edge pairs due to symmetry; for an order relation, the directed graph represents comparison pairs. Using graph algorithms can help test properties such as reachability or cycles.

## 7. Quick comparison of the four models

| Model | Core structure | Typical question | Example |
|---|---|---|---|
| Set | Distinct elements | Which elements belong to the group? | Set of users with `read` permission |
| Relation | Set of pairs/tuples of elements | Which objects relate to which objects? | Students enrolled in courses |
| Function | Each input has exactly one output | What result does this input give? | Student ID → profile |
| Graph | Vertices and edges | How do connections, paths, or dependencies work? | Computer network, task DAG |

These are not four mutually exclusive choices. Sets often form vertex sets; relations can form edges; functions can assign attributes or weights to vertices/edges; graphs organize connections into a structure for analysis.

## 8. Integrated example: course system

Suppose a system needs to manage students, courses, enrollments, and prerequisites.

**Object sets:**

```text
Students = {sv01, sv02, sv03}
Courses  = {CS101, CS202, MA105}
```

**Enrollment relation:**

```text
Enroll ⊆ Students × Courses
Enroll = {(sv01,CS101), (sv01,MA105), (sv02,CS101)}
```

**Profile lookup function:**

```text
studentProfile: Students → Profiles
```

Each student ID determines exactly one profile in the set `Profiles`.

**Prerequisite graph:**

```text
V = Courses
E = {(CS101,CS202), (MA105,CS202)}
```

The directed graph shows that `CS101` and `MA105` must be completed before `CS202`. If the graph is a DAG, a valid course order can be found by topological sorting.

In this model, the question “who is enrolled in which course?” is answered by the relation `Enroll`; the question “which profile does this ID belong to?” is answered by the function; the question “which courses must be taken first?” is answered by the dependency graph.

## 9. Integrated example: resource access permissions

Consider a set of users `U`, a set of resources `R`, and a set of permissions `P={read,write,delete}`.

- The set `Editors⊆U` describes the group of users with the editor role.
- The relation `Grant⊆U×R×P` describes which user has which permission on which resource.
- The function `owner:R→U` assigns each resource to a unique owner if policy requires it.
- A directed graph can describe role inheritance or dependencies among permission groups.

Do not use a function `user→resource` to describe permission grants because one user can access multiple resources and one resource can be accessed by multiple users. The natural structure here is a many-to-many relation with a permission attribute.

## 10. Integrated example: computer network

Given a set of devices `V` and network connections `E`.

- If a link between two devices can transmit in both directions, use an undirected graph.
- If flow goes in only one direction, use a directed graph.
- If each link has latency or bandwidth, attach weights or attributes to edges.
- If you only need to know which devices exist, the set `V` suffices.
- If you need to map an IP address to a unique internal device at a given time, you can use a function from addresses to devices, provided the addressing rule guarantees uniqueness.

Shortest paths, connectivity, and maximum flow are graph structure questions; checking whether a device belongs to the network is a set question; address mapping is a function question.

## 11. Translating mathematical models into data structures

The mathematical model describes the meaning; the data structure determines how it is stored and queried. One model can have multiple implementations.

| Model | Commonly used data structures | Suitable operations |
|---|---|---|
| Set | Hash set, balanced tree, bitset | Membership test, union/intersection, deduplication |
| Relation | Pair table, multi-column table, two-way index | Enumerating pairs, querying by one side or multiple attributes |
| Function | Array, hash map, lookup table | Single-input lookup, updating values |
| Graph | Adjacency list, adjacency matrix, edge list | Traversal, pathfinding, connectivity checks |

### 11.1. Sets

A hash set typically supports average membership testing near `O(1)` under a suitable hash model; a balanced tree typically supports `O(log n)` and maintains order; a bitset is efficient when the element domain is a small, finite index set.

### 11.2. Relations

A relation can be stored as a table of pairs `(a,b)`. If queries frequently filter by `a`, build an index on column `a`; if querying by `b`, an index on `b` is needed. A table without an appropriate index may have to scan many rows.

### 11.3. Functions

A hash map is suitable when mapping keys to values. An array is suitable if the key domain consists of contiguous integer indices of moderate size. Policies must be clearly defined when a key does not exist or a value changes.

### 11.4. Graphs

- **Adjacency list:** stores the neighbors of each vertex; usually memory-efficient for sparse graphs.
- **Adjacency matrix:** stores `A[i][j]` indicating whether an edge exists; suitable for dense graphs or when fast edge existence checks are needed.
- **Edge list:** stores all edges; convenient for certain weighted-edge algorithms.

With `|V|=n` and `|E|=m`, an adjacency list typically needs `O(n+m)` memory, while an adjacency matrix needs `O(n²)`. Choose the structure based on edge density and primary queries.

## 12. Choosing a model based on queries

The same dataset can be modeled in multiple ways. Look at which operations are central:

| Need | Model to consider |
|---|---|
| Check whether an element belongs to a group | Set |
| Find all pairs satisfying a condition | Relation |
| Compute a unique output from an input | Function |
| Find a path between two objects | Graph |
| Check for dependency cycles | Directed graph |
| Partition objects into equivalent groups | Equivalence relation and equivalence classes |
| Determine before-after ordering | Order relation or DAG |
| Assign weights/attributes to each connection | Weighted graph or attributed relation |

For example, if an application mainly asks “who can reach which server?”, a reachability relation or a directed graph can be used. If specific transmission paths and costs also need to be found, a graph is the more natural model.

## 13. A model selection process

1. **Identify objects:** list the element types and corresponding universal sets.
2. **Identify questions:** state clearly the results the system must answer.
3. **Identify structure:** is there only membership, linked pairs, single-valued mapping, or a connected network?
4. **Check uniqueness:** must every input have exactly one output? If not, avoid a single-valued function model.
5. **Check direction:** is the relation symmetric? If direction matters, use ordered pairs or directed edges.
6. **Check attributes:** do links have timestamps, weights, roles, or statuses?
7. **State invariants:** what must always hold, such as each student ID mapping to one profile, or the prerequisite graph having no cycles.
8. **Choose storage structure:** consider the number of elements, number of links, and query/update frequencies.
9. **Choose algorithms:** use set operations, relational queries, function lookups, or graph algorithms according to the question.
10. **Test with small examples:** try empty cases, duplicates, no links, multiple results, and cycles if applicable.
11. **Evaluate limitations:** identify what information the model omitted and whether that affects the question.

## 14. Invariants that help validate the model

A good model needs verifiable rules:

- **Set:** no duplicate elements; every element belongs to the proper universal domain.
- **Enrollment relation:** each pair appears only once if duplicate enrollment makes no sense; both ends of a pair must belong to the proper sets.
- **Function:** every input in the domain has exactly one output.
- **Graph:** every edge connects valid vertices; direction and weights follow conventions.
- **DAG:** no directed cycle exists.

These invariants can be expressed logically and used as data validation rules or postconditions of update operations.

## 15. Wrong models often stem from wrong assumptions

**Forcing a many-to-many relation into a function:** if a student enrolls in multiple courses, a function `student→course` cannot represent all enrollments unless the output type is changed to a set of courses or a relation is used.

**Using a set when order matters:** the set `{A,B,C}` cannot represent the processing order `A` before `B` before `C`. A list, an order relation, or a dependency graph is needed.

**Using an undirected graph for a directed relation:** if `A` depends on `B`, it cannot be inferred that `B` depends on `A`. Use directed edges to preserve the true meaning.

**Omitting link attributes:** if one person has `read` permission on a document while another has `write` permission, storing only person-document edges loses the permission type. A ternary relation or labeled edges are needed.

**Not specifying domain and codomain of a function:** a mapping may appear unique on current data yet violate totality when a new key appears. The applicable domain must be stated clearly.

**Ignoring time:** enrollment relations or access permissions may change by semester or timestamp. If time affects the answer, time must be included as an attribute or index of the model.

## 16. Complexity and scalability

No single model is always fastest. Cost depends on representation and operations:

- Membership testing in a hash set typically has `O(1)` average cost; worst-case cost can be higher depending on the hash function and collision handling.
- Key lookup in a hash map typically has `O(1)` average cost; a balanced tree is typically `O(log n)`.
- Scanning an entire relation with `m` pairs takes at least `O(m)` time.
- BFS or DFS on a graph stored as an adjacency list runs in `O(|V|+|E|)`.
- Checking an edge in an adjacency matrix is typically `O(1)`, but requires `O(|V|²)` memory.

Analysis must be based on actual data sizes and query patterns. If the number of vertices is large while the number of edges is small, an adjacency matrix can waste memory. If edge queries are extremely frequent on a dense graph, an adjacency matrix may be worth considering.

## 17. Self-check with design questions

Before finalizing a model, answer:

1. Are elements distinct or can they repeat?
2. Is the order among elements meaningful?
3. Can one input relate to multiple outputs?
4. Is the relation symmetric?
5. Are paths or cycles needed?
6. Does each link have a weight, label, or timestamp?
7. Are there any uniqueness conditions that must be guaranteed?
8. Which operations occur most frequently?
9. To what scale might the data grow?
10. Does the model retain enough information to answer the application's questions?

## 18. Self-check exercises

**Exercise 1.** A group consists of non-repeating user IDs where order does not matter. Which model should be chosen?

Answer: a set. Each user is an element; membership testing and union/intersection are the natural operations.

**Exercise 2.** A student can enroll in multiple courses and a course has multiple students. Which model should be chosen?

Answer: a many-to-many relation `Enroll⊆Students×Courses`.

**Exercise 3.** Each employee ID determines exactly one employee profile. Which model should be chosen?

Answer: a function `profile:EmployeeId→Profile`, assuming every valid ID has exactly one profile.

**Exercise 4.** Tasks depend on one another; execution order must be known and dependency cycles must be detected. Which model should be chosen?

Answer: a directed graph. If a valid workflow has no dependency cycles, the structure is a DAG and can be topologically sorted.

**Exercise 5.** What properties must the “same class” relation on students satisfy in order to form groups?

Answer: reflexive, symmetric, and transitive; it is then an equivalence relation and partitions students into equivalence classes.

**Exercise 6.** One IP address may map to multiple devices in a NAT system across different ports. Is the function `IP→Device` sufficient?

Answer: no, if IP alone does not uniquely identify a device. Port/protocol/timestamp must be included in the key, or it must be modeled with an appropriate relation.

**Exercise 7.** A road network has lengths on each edge and the shortest route needs to be found. Which model should be chosen?

Answer: a weighted graph; edge weights represent lengths and a shortest path algorithm returns a route with minimum total weight.

**Exercise 8.** A resource can be accessed by multiple users with different permissions. Which model retains sufficient information?

Answer: a ternary relation `Grant⊆Users×Resources×Permissions`, or a graph with edges carrying permission labels.

## 19. Selection summary

- Use a **set** when only representing membership in an unordered, duplicate-free group.
- Use a **relation** when recording pairs or tuples of related objects, especially when one element can relate to multiple others.
- Use a **function** when each input must determine exactly one output and a single-valued assignment or transformation needs to be described.
- Use a **graph** when connection structure, direction, paths, cycles, or dependencies are central.

Models can be combined: sets define vertices and domains; relations define links; functions assign attributes; graphs organize links for network analysis. Start from the question to be answered, verify assumptions about output multiplicity and link direction, identify invariants, and only then choose storage structures and algorithms. A fitting model preserves the right information and makes key operations clear.
