# Dependency orders and linear extensions

In the **Orders and Lattices** chapter, this lesson presents how to model “must occur before” constraints using a partial order relation, and then construct a linear extension to list objects in a concrete sequence. A dependency relation typically specifies only certain pairs that must be ordered; the remaining pairs may be independent and can be arranged in multiple different ways.

This lesson belongs to the `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS` module. The module builds the mathematical foundation for computer science through logic, sets, relations, functions, proofs, induction, and discrete mathematics; while honing the ability to reason about correctness, analyze algorithm growth, and model problems with mathematical notation and structures. Dependency orders and linear extensions are used in task scheduling, topological sorting of graphs, software dependency management, building execution plans, and analyzing steps that can execute independently.

After this lesson, the learner can:

- Model a “must come before” relation using a partial order.
- Distinguish partial orders, total orders, and pairs of incomparable elements.
- Define a linear extension and explain its meaning.
- Prove that every finite partial order has at least one linear extension.
- Identify when a linear extension is unique or has multiple choices.
- Relate a linear extension to a topological ordering of a directed acyclic graph.
- Use a topological sorting algorithm to generate a valid order and detect dependency cycles.
- Distinguish a valid ordering from an execution schedule that accounts for durations, resources, and parallel execution capability.

## 1. Partial order relations

A relation `≤` on a set `P` is a **partial order** if it has three properties:

1. **Reflexivity:** `x ≤ x` for all `x ∈ P`.
2. **Antisymmetry:** if `x ≤ y` and `y ≤ x` then `x=y`.
3. **Transitivity:** if `x ≤ y` and `y ≤ z` then `x ≤ z`.

The set `P` together with the partial order relation is called a **partially ordered set** (*poset*).

In dependency problems, we often use the strict order symbol `≺`, meaning “x must precede y”. The corresponding strict relation is a **strict partial order**, having the properties:

- **Irreflexivity:** there is no `x ≺ x`.
- **Transitivity:** if `x ≺ y` and `y ≺ z` then `x ≺ z`.

An irreflexive and transitive relation also cannot have both `x≺y` and `y≺x` simultaneously, because then transitivity leads to `x≺x`, contradicting irreflexivity.

The two notations can be converted back and forth:

\[
x\prec y\quad\Longleftrightarrow\quad x\le y\land x\ne y.
\]

When interpreting dependencies, `x≺y` usually means task `x` must finish before `y` starts. This relation does not necessarily compare every pair of tasks.

## 2. Total orders and incomparable elements

A partial order is a **total order** (or linear order) if every pair of elements is comparable:

\[
\forall x,y\in P,\quad x\le y\;\lor\;y\le x.
\]

In a strict order, for any two distinct elements `x,y`, we must have `x≺y` or `y≺x`.

If there is no relation between two elements in either direction, they are called **incomparable**:

\[
x\parallel y
\quad\Longleftrightarrow\quad
\neg(x\le y)\land\neg(y\le x).
\]

Being incomparable does not mean the two elements are equal, nor does it mean we have not yet found the right order. It indicates that the constraints of the current relation do not require either element to precede the other.

For example, if two tasks `A` and `B` do not depend on each other, the dependency relation determines neither `A≺B` nor `B≺A`. A concrete plan may still place `A` before `B` or `B` before `A`, yet that choice comes from constructing a linear extension, not from the original dependency.

## 3. Modeling dependency relations

Let `P` be the set of tasks. Define:

\[
x\prec y
\]

 if task `x` must finish before task `y` is executed. If `x≺y` and `y≺z`, then `x` must also finish before `z`; hence the dependency relation is transitive.

In input data, we usually list only direct dependencies. Then an edge `x→y` represents a direct constraint; indirect dependencies are inferred from directed paths. The partial order relation `≺` includes both these direct and indirect pairs, i.e., the reachability relation (transitive closure) of the dependency graph.

A valid dependency model must not require a task to finish before itself, directly or indirectly. Therefore the “must come before” relation needs to be a strict partial order. In a graph representation, this corresponds to a directed acyclic graph.

### Example: software build steps

Suppose there are four tasks:

- `A`: download source code.
- `B`: download required libraries.
- `C`: compile program.
- `D`: package product.

The constraints are:

\[
A\prec C,\qquad B\prec C,\qquad C\prec D.
\]

By transitivity, we also have `A≺D` and `B≺D`. There is no constraint between `A` and `B`; these two tasks are incomparable in the dependency relation.

Dependency diagram:

```mermaid
flowchart LR
    A[Tải mã nguồn] --> C[Biên dịch]
    B[Tải thư viện] --> C
    C --> D[Đóng gói]
```

The diagram shows that both `A` and `B` must finish before `C`, while `D` is only executed after `C`. The diagram does not mandate that `A` must occur before `B`.

## 4. What is a linear extension?

Given a partially ordered set `(P,≤)`. A total order relation `≤_L` on `P` is called a **linear extension** of `≤` if it preserves every existing relation:

\[
\forall x,y\in P,\quad
x\le y\Rightarrow x\le_L y.
\]

With strict notation, the corresponding condition is:

\[
x\prec y\Rightarrow x\prec_L y.
\]

Thus, a linear extension adds an order to incomparable pairs, while not reversing any constraint of the original partial order.

A linear extension can be written as a sequence:

\[
x_1,x_2,\ldots,x_n,
\]

in which every element of `P` appears exactly once and if `x≺y` in the original relation then `x` appears before `y` in the sequence.

In the software build example, both of the following sequences are linear extensions:

\[
A,B,C,D
\]

and

\[
B,A,C,D.
\]

They differ in the order of `A` and `B`, yet both preserve the necessary dependencies.

## 5. Why is a linear extension useful?

A partial relation often describes precisely what is mandatory, yet an execution process or a sorted list needs a concrete sequence. A linear extension provides a way to move from partial constraints to a complete sequence.

Representative applications:

- **Task scheduling:** ordering tasks so that every prerequisite task finishes before dependent tasks.
- **Software compilation and building:** compiling a module after the required modules are ready.
- **Package management:** installing dependent libraries before packages that use them.
- **Course analysis:** taking prerequisite courses before advanced courses.
- **Data pipelines:** generating input data before running processing steps that depend on that data.
- **Expression ordering:** performing computations according to dependency relations among intermediate values.

A linear extension gives a valid sequence. It is not necessarily an optimal sequence in terms of time, cost, or resource usage.

## 6. Every finite partial order has a linear extension

A foundational result states: **every finite partially ordered set has at least one linear extension**.

We prove this by induction on the number of elements in the set `P`.

**Base case:** if `P` is empty, the empty sequence is a linear extension. If `P` has only one element, the sequence consisting of that element is a linear extension.

**Inductive step:** assume every poset with fewer than `n` elements has a linear extension. Consider a finite poset `P` with `n` elements.

First, `P` has at least one minimal element `m`. A minimal element is an element with no element preceding it under the strict order. The existence of `m` can be seen by starting from an arbitrary element and repeatedly moving down to a smaller element if any exists; because `P` is finite and has no cycles, the process must stop at a minimal element.

Remove `m` from the set `P`. The order relation restricted to `P\{m}` is still a partial order. By the inductive hypothesis, the remaining set has a linear extension:

\[
x_1,x_2,\ldots,x_{n-1}.
\]

Place `m` at the beginning of the sequence:

\[
m,x_1,x_2,\ldots,x_{n-1}.
\]

Because `m` is minimal, no element in the remaining set is required to precede `m`. All relations among the remaining elements are already preserved by the sequence from the inductive hypothesis. Therefore, the new sequence preserves the entire original order and is a linear extension of `P`.

By induction, every finite poset has at least one linear extension.

**Meaning:** if dependency constraints form a finite partial order relation, there always exists at least one sequential arrangement satisfying all constraints. This result does not claim that such an order is unique.

## 7. When is a linear extension unique?

For a finite poset, the linear extension is unique if and only if the original partial order is already a total order.

**If the original order is total:** every pair of elements is already comparable. A linear extension must retain all those relations, so no pair can swap places. Hence there is only one linear extension.

**If the original order is not total:** there exist two incomparable elements `x,y`. We can add the constraint `x≺y` without creating a cycle, because if there were already a path `y≺...≺x` then transitivity would make `y≺x`, contradicting the incomparability of the two elements. The extended relation is still a finite partial order, so there exists a linear extension placing `x` before `y`.

Similarly, adding the constraint `y≺x` also creates no cycle and gives a linear extension placing `y` before `x`. Thus there are at least two distinct linear extensions.

Conclusion:

\[
\boxed{\text{Unique linear extension}
\Longleftrightarrow\text{the partial order is total}}
\]

For a dependency problem, if there is at least one pair of independent tasks, there will usually be multiple valid arrangements. Choosing a specific order can be based on priority, readiness time, or operational policy, but those are additional criteria.

## 8. Topological ordering of a directed acyclic graph

A **directed acyclic graph** (DAG) is a directed graph containing no directed cycles.

In a dependency graph:

- Each vertex represents a task or an event.
- An edge `u→v` represents the constraint that `u` must occur before `v`.
- A directed path from `u` to `v` indicates an indirect dependency; thus `u` must also precede `v`.

A **topological ordering** is a sequence listing every vertex exactly once such that for every edge `u→v`, vertex `u` appears before `v`.

The reachability relation in a DAG forms a strict partial order. A topological ordering is precisely a linear extension of that relation. We only need to check direct edges to confirm a topological ordering; transitivity ensures indirect dependencies are also preserved.

For the example graph:

```mermaid
flowchart LR
    A[A] --> C[C]
    B[B] --> C
    C --> D[D]
```

the topological orderings are `A,B,C,D` and `B,A,C,D`. Each topological ordering is a way of linearizing the dependencies.

## 9. Kahn's algorithm to generate a linear extension

Kahn's algorithm constructs a topological ordering by repeatedly selecting a vertex currently having no incoming edges, placing that vertex into the result, and removing its outgoing edges.

```text
topologicalSort(G = (V, E)):
    indegree[v] = số cạnh đi vào v
    ready = tất cả đỉnh có indegree bằng 0
    result = danh sách rỗng

    while ready không rỗng:
        lấy một đỉnh u từ ready
        thêm u vào result

        for mỗi cạnh u -> v:
            indegree[v] = indegree[v] - 1
            if indegree[v] == 0:
                thêm v vào ready

    if số đỉnh trong result < |V|:
        báo đồ thị có chu trình
    else:
        trả về result
```

A vertex with in-degree 0 is a task that currently has no unprocessed prerequisite tasks remaining. Therefore it can be placed at the front of the remaining order.

### Why is the algorithm correct?

When selecting a vertex `u` with in-degree 0, there is no edge from an unprocessed vertex going into `u`. Therefore, no unprocessed task is required to precede `u`.

After placing `u` into the result, we delete the edges `u→v`, equivalent to marking `u` as completed and updating the remaining prerequisite count of `v`. The invariant of the algorithm is that every vertex already placed in the result comes after its prerequisites and the generated order violates no edges.

If the algorithm processes all vertices, the result is a topological ordering. If vertices remain yet no vertex has in-degree 0, the remaining part of the graph has a cycle: if one keeps following an incoming edge backward from each vertex, because the number of vertices is finite, one must eventually repeat a vertex. When a cycle exists, it is impossible to arrange all vertices so that every edge goes from an earlier position to a later position.

### Complexity

If using an adjacency list and a standard queue, each vertex is enqueued and dequeued at most once, and each edge is processed once. Therefore the running time is:

\[
O(|V|+|E|).
\]

Auxiliary space for in-degrees, queue, and result is `O(|V|)`; the adjacency list representation of the graph requires `O(|V|+|E|)`.

If selecting ready vertices according to a specific priority using a priority queue, the time may increase due to priority-structure operation overhead. In return, the algorithm can produce a topological ordering according to a secondary criterion such as task ID or priority level.

## 10. Multiple valid orderings and choosing among them

When multiple vertices have in-degree 0, Kahn's algorithm can choose any of them. Each valid choice can lead to a different topological ordering.

In the example `A→C`, `B→C`, `C→D`, initially both `A` and `B` have in-degree 0. If `A` is chosen first, the result can be `A,B,C,D`; if `B` is chosen first, the result can be `B,A,C,D`.

If a deterministic result across multiple runs is desired, a tie-breaking criterion can be specified, such as:

- Prioritizing task IDs in lexicographic order.
- Prioritizing tasks with higher priority.
- Prioritizing earlier readiness times.

A tie-breaking criterion selects a specific linear extension among multiple valid orderings. It does not alter the original dependency relation and does not turn independent tasks into business-dependent tasks.

## 11. Dependency cycles and infeasibility

Suppose there are constraints:

\[
A\prec B,\qquad B\prec C,\qquad C\prec A.
\]

By transitivity, we deduce `A≺A`, contradicting irreflexivity. No linear order can simultaneously place `A` before `B`, `B` before `C`, and `C` before `A`.

In the graph, the constraints form a directed cycle. A graph with a cycle has no topological ordering. Kahn's algorithm will stop when unprocessed vertices still remain yet the queue of vertices with in-degree 0 is already empty.

A dependency cycle usually indicates a modeling error or a process that needs modification:

- Task A waits for B, while B waits for A.
- Two software modules circularly depend on each other.
- Two workflow states require completion before each other.

To fix it, one must identify which edge is incorrect, split a task into smaller steps, or change conditions to break the dependency loop. A cycle cannot be resolved merely by choosing a different linear order.

## 12. A linear extension is not an optimal execution schedule

A linear extension only determines the relative positions of tasks. It does not by itself describe:

- The duration of each task.
- The number of processors or available resources.
- Whether two tasks can run concurrently.
- Deadlines, costs, or priority levels.
- Actual start and finish times.

If `A` and `B` are incomparable, the dependency relation allows both orders `A,B` and `B,A`. If the system has sufficient resources, the two tasks can also run in parallel. A linear extension is a way to linearize constraints, not proof that the tasks must run sequentially.

To find a time-optimal schedule, additional duration data, resources, and an optimization model are required. For instance, the critical path problem analyzes dependency paths with the greatest total duration; it answers a different question than merely finding a topological ordering.

## 13. Dependency order and priority order

Dependency relations must not be confused with priority relations. If `A≺B`, that means `A` is a prerequisite of `B`; it does not mean `A` is more important than `B` or must be prioritized for resources in every situation.

A task can have high priority yet still have to wait for a prerequisite task. Conversely, a task may be unimportant yet must finish first because it provides input data.

In a poset, a minimal element is an element with no element preceding it. A least element is an element preceding or equal to every other element. A poset can have multiple minimal elements yet at most one least element. When scheduling, vertices with in-degree 0 correspond to minimal elements in the remaining part of the graph; there is not necessarily only one ready vertex.

This distinction explains why Kahn's algorithm can have multiple choices at each step: multiple tasks can simultaneously have no remaining unprocessed prerequisites.

## 14. Common mistakes

| Mistake | Why is it wrong or insufficient? | How to fix |
|---|---|---|
| Treating a dependency relation as a total order | Independent tasks do not need a mandatory order | Use a partial order to accurately describe the constraints |
| Thinking two incomparable elements have no business connection | They simply have no before-after order constraint | Distinguish order independence from other kinds of relationships |
| Viewing every topological ordering as unique | A DAG can have multiple ready vertices at once | Check incomparable pairs and tie-breaking choices |
| Adding an arbitrary order and treating it as an original dependency | A linearization choice is not an original constraint | Explicitly note which order is mandatory and which is by convention |
| Ignoring indirect dependencies | A task might be placed before a transitive prerequisite | Use reachability or ensure every direct edge is respected |
| Accepting cycles in a “must come before” relation | No linear order satisfies all edges | Detect cycles and fix the dependency model |
| Confusing topological ordering with an optimal schedule | Topological ordering ignores durations and resources | Add a scheduling model when optimization is needed |
| Selecting any vertex without updating in-degrees | A task might be added before prerequisites finish | Decrement in-degrees of adjacent vertices after each vertex removal |

## 15. Procedure to construct and check a linear extension

When needing to create a sequence from dependency constraints, proceed as follows:

1. **Identify the set of elements:** list the tasks, events, or objects to be ordered.
2. **Identify relation direction:** clearly establish the convention `x≺y` meaning `x` must occur before `y`.
3. **List direct dependencies:** record mandatory pairs per business requirements.
4. **Check consistency:** search for cycles; if present, the constraints cannot be satisfied simultaneously.
5. **Generate a topological ordering:** use Kahn's algorithm or DFS to construct a linear extension.
6. **Verify the result:** confirm every vertex appears exactly once and every edge `u→v` has `u` before `v`.
7. **Handle multiple choices:** if a deterministic result is needed, specify the tie-breaking rule.
8. **Distinguish from scheduling:** if optimizing time or resources is needed, add the corresponding optimization model and criteria.

Before concluding, ask yourself:

- Is the relation properly reflexive/irreflexive, transitive, and antisymmetric for the notation being used?
- Are all indirect dependencies preserved?
- Are incomparable pairs being assigned an arbitrary order without noting it clearly?
- Is there a cycle making the problem unorderable?
- Is the found order a valid ordering or is it being mistakenly claimed as optimal?

## 16. Takeaways

- A partial order only compares constrained pairs; incomparable elements have no mandatory order between them.
- A total order compares every pair of distinct elements.
- A linear extension is a total order that preserves every relation of the original partial order.
- Every finite poset has at least one linear extension; if the poset is not total, there is more than one linear extension.
- A topological ordering of a DAG is precisely a way to linearize dependencies.
- Kahn's algorithm generates a topological ordering in `O(|V|+|E|)` time with an adjacency list and a standard queue.
- A dependency cycle makes a topological ordering nonexistent and must be resolved in the constraint model.
- A linear extension is a valid sequence, not automatically an optimal execution schedule or a requirement that independent tasks run sequentially.
