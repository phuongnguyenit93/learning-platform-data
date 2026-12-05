# Reachability relations in state-transition systems

In the **Computer Science Mathematical Foundations** module, relations help describe how states or objects relate to one another. For a system that changes over time, we often know which states a given state can transition to directly. However, many important questions require considering multiple consecutive steps: whether a target state can be reached from the current state, which states can appear after a sequence of operations, or whether an error state can occur from an initial state. The **reachability relation** precisely describes the ability to go from one state to another through zero or more transitions.

## 1. State-transition model

A basic state-transition model consists of:

- `S`: the set of possible states of the system.
- `T ⊆ S × S`: the one-step state-transition relation.
- `S₀ ⊆ S`: the set of initial states, if the problem specifies starting states.

If `(s, t) ∈ T`, we write `s → t` and read it as "the system can transition directly from state `s` to state `t`".

The relation `T` is not necessarily a function. A state may have multiple next states (a nondeterministic system), only one next state, or no next state at all. A state with no outgoing transitions is called a terminal state or a deadlock state, depending on the context.

For example, consider an order-processing workflow:

```text
New → Reviewed
Reviewed → Approved
Reviewed → Rejected
Approved → Shipped
Rejected → Closed
Shipped → Closed
```

The state set is `S = {New, Reviewed, Approved, Rejected, Shipped, Closed}`. Each arrow represents a direct transition. From `New`, the system does not transition directly to `Shipped`; it needs to go through `Reviewed` and `Approved`.

## 2. Paths and the reachability relation

A **path of length `n`** from state `s` to state `t` is a sequence of states:

```text
s₀, s₁, ..., sₙ
```

satisfying `s₀ = s`, `sₙ = t`, and `sᵢ → sᵢ₊₁` for all `i` from `0` to `n - 1`. The length of the path is the number of transitions, namely `n`.

We say that `t` is **reachable** from `s` if there exists a finite path from `s` to `t`. Notation for the reachability relation:

```text
s →* t
```

Here, paths of length `0` are allowed. Therefore, every state is reachable from itself:

```text
s →* s
```

This does not assert that the system performs a transition from `s` back to `s`; it is the empty path, with zero steps.

Sometimes we need to require at least one transition. In that case, we use the positive reachability relation:

```text
s →+ t
```

`s →+ t` means there is a path of length greater than or equal to `1`. If there is a cycle starting and ending at `s`, then `s →+ s` is true; if there is no such cycle, `s →+ s` is false even though `s →* s` is always true.

## 3. Reflexive and transitive closure

The reachability relation is constructed from the one-step state-transition relation by allowing multiple consecutive transitions to be composed. With `T` as the one-step relation on `S`, denote:

```text
T⁰ = Id_S = {(s, s) | s ∈ S}
T* = ⋃_{n ≥ 0} Tⁿ
T+ = ⋃_{n ≥ 1} Tⁿ
```

`Id_S` is the identity relation on `S`. `Tⁿ` describes pairs of states connected by exactly `n` transitions. Hence `T*` is the **reflexive and transitive closure** of `T`, while `T+` is the transitive closure with at least one step.

`T*` is the smallest relation that is reflexive, transitive, and contains `T`:

- **Reflexive:** for all `s ∈ S`, `s T* s` because there is a path of length `0`.
- **Transitive:** if `s T* t` and `t T* u`, concatenate the two paths at `t` to obtain `s T* u`.
- **Contains the initial transitions:** if `s T t`, the one-step path gives `s T* t`.

For example, if `A → B` and `B → C`, then `A →* C`, even though there is no direct transition `A → C`. This is the core difference between the one-step transition relation and the reachability relation.

## 4. Example of determining reachable states

Given the model:

```text
S = {A, B, C, D}
T = {(A, B), (B, C), (B, D), (C, C)}
```

The paths from `A` include:

- Length `0`: `A`.
- Length `1`: `A → B`.
- Length `2`: `A → B → C` and `A → B → D`.
- From `C`, it is possible to remain at `C` via the transition `C → C` any number of times.

Therefore, the set of states reachable from `A` is:

```text
Reach(A) = {A, B, C, D}
```

Some statements:

| Statement | True/False | Reason |
|---|---|---|
| `A →* A` | True | Path of length 0 |
| `A →+ A` | False | No positive path from A back to A |
| `A →* C` | True | Path `A → B → C` exists |
| `C →* D` | False | No path from C to D |
| `B →* D` | True | Direct transition `B → D` exists |

To check `s →* t`, we do not only check whether there is a direct edge. We must consider all transition sequences that can lead from `s` to `t`.

## 5. Properties of the reachability relation

### 5.1. Reflexive and transitive

The reachability relation `T*` is always reflexive and transitive by definition. Therefore, it is a **preorder relation** (preorder).

### 5.2. Not necessarily symmetric

The reachability relation is in general not symmetric. If `s →* t`, it does not mean `t →* s`. For example, in the order workflow, `New` can reach `Shipped`, but from `Shipped` one cannot go back to `New`.

### 5.3. Not necessarily antisymmetric

The reachability relation is also not necessarily antisymmetric. If there is a cycle between two distinct states, we can reach `t` from `s` and reach `s` from `t`, even though `s ≠ t`.

For example, `A → B` and `B → A` give `A →* B` and `B →* A`. Thus, one cannot assume the reachability relation is a partial order relation.

### 5.4. Mutual reachability and strongly connected components

Define the relation:

```text
s ~ t  ⇔  (s →* t và t →* s)
```

The relation `~` is an equivalence relation:

- Reflexive because `s →* s`.
- Symmetric because the two-way condition does not change when swapping `s` and `t`.
- Transitive because paths can be concatenated in both directions.

The equivalence classes of this relation are precisely the **strongly connected components** (SCC) in a directed graph. Every state in the same SCC can reach one another. When each SCC is contracted into a single vertex, the resulting graph has no directed cycles between distinct vertices.

## 6. Set of states reachable from an initial set

If a system has an initial state set `S₀`, the set of all states that can appear after a finite number of steps is:

```text
Reach(S₀) = {t ∈ S | tồn tại s₀ ∈ S₀ sao cho s₀ →* t}
```

This set can be constructed layer by layer:

```text
R₀ = S₀
Rₖ₊₁ = Rₖ ∪ Post(Rₖ)
Reach(S₀) = ⋃_{k ≥ 0} Rₖ
```

`Post(X)` is the set of states directly reachable from at least one state in `X`:

```text
Post(X) = {t ∈ S | tồn tại s ∈ X sao cho s → t}
```

We start from the initial states, add their next states, and then continue adding the next states of the newly found states. The process stops when there are no new states left.

If `S` is finite, this process is guaranteed to stabilize after a finite number of update rounds, because each round either adds new states or adds nothing; the total number of new states cannot exceed `|S|`.

## 7. Searching for reachable states with BFS and DFS

For a finite state graph explicitly represented by an adjacency list, we can use breadth-first search (BFS) or depth-first search (DFS). Both find all states reachable from a source state if visited states are marked.

### 7.1. BFS

BFS uses a queue and traverses by the number of edges from the source. It is suitable when finding a path with the fewest transitions in an unweighted graph.

```text
BFS(G, source):
    visited = {source}
    queue = [source]
    parent[source] = NONE

    while queue không rỗng:
        s = queue.pop_front()
        for each t trong neighbors(s):
            if t không thuộc visited:
                visited.add(t)
                parent[t] = s
                queue.push_back(t)

    return visited, parent
```

`visited` is the set of states reachable from `source`. The `parent` array stores the predecessor state so that a path to each discovered state can be reconstructed.

### 7.2. DFS

DFS uses a stack or recursive calls to go deep along one branch before backtracking. It is suitable when only reachability needs to be determined or the entire state region needs to be traversed; the traversal order does not guarantee finding the shortest path.

```text
DFS(G, source):
    visited = empty set
    stack = [source]

    while stack không rỗng:
        s = stack.pop()
        if s thuộc visited:
            continue
        visited.add(s)
        for each t trong neighbors(s):
            if t không thuộc visited:
                stack.push(t)

    return visited
```

### 7.3. Complexity

For a finite graph stored as an adjacency list, BFS and DFS have time complexity:

```text
O(|S| + |T|)
```

where `|S|` is the number of states (vertices) and `|T|` is the number of transitions (edges). Auxiliary memory is typically `O(|S|)` for the visited set, queue/stack structure, and parent information. If the state space is generated dynamically rather than stored explicitly, the cost also depends on the cost of generating next states and the number of states actually explored.

## 8. Proving a state is unreachable

To prove a target state `bad` is unreachable from the initial set, one can use a **state invariant**. Find a property `I(s)` such that:

1. Every initial state satisfies `I`.
2. If `I(s)` is true and `s → t`, then `I(t)` is also true.
3. Every state satisfying `I` is not the `bad` state, or specifically `bad` does not satisfy `I`.

Then every reachable state satisfies `I`, so `bad` is unreachable.

For example, a controller has variables `doorOpen` and `motorOn`. If the initial state satisfies `¬doorOpen`, and every transition is designed such that `motorOn ⇒ ¬doorOpen`, we can use the proposition `motorOn ⇒ ¬doorOpen` as a safety invariant. If the hazardous state is defined as `motorOn ∧ doorOpen`, the hazardous state violates the invariant and therefore cannot be reached from the initial state, provided that initialization and every transition have been proved to preserve the invariant.

This is a commonly used line of reasoning in model checking and proving safety properties.

## 9. Reachable does not mean guaranteed to happen

The statement `s →* t` means **there exists at least one path** from `s` to `t`. It does not assert that every execution leads to `t`.

For example, from state `Reviewed`, the system has two choices: `Approved` or `Rejected`. If there is a path to `Approved`, we say `Approved` is reachable. However, that does not mean every order is approved; another path may go to `Rejected`.

One must distinguish:

- **Reachable:** there exists a path that takes the system to the target state.
- **Inevitable (eventually reached):** every execution path under consideration must reach the target state under fairness conditions or additional model assumptions.

The second property is stronger and requires a separate specification. It cannot be inferred solely from finding a single path.

## 10. Labeled state-transition models

In a real system, transitions can be associated with actions or events. In that case, a labeled transition relation is used:

```text
s ──a──> t
```

This means the system transitions from `s` to `t` when executing action `a`. A labeled state-transition model typically has the form `S`, an action label set `Act`, and a transition relation `→ ⊆ S × Act × S`.

A labeled path records both states and actions. If we only care about which states are reachable, we can ignore the labels and examine pairs of states that have at least one transition action. If the problem requires a specific sequence of actions, the labels must be kept in the path condition.

For example, in a network protocol, states might be `Disconnected`, `Connecting`, `Connected`; action labels might be `connect`, `accept`, or `timeout`. The reachability relation indicates which states can appear through the modeled events.

## 11. Applications in computer science

**Protocol and state-machine verification.** We check whether an error state can be reached from the initial state. If not, a safety property can be guaranteed by exhaustive search or by an invariant.

**Program analysis.** Each state can represent variable values and execution location. The one-step relation describes one instruction or execution step; the reachability relation describes states that can appear after multiple instructions.

**Dependency and graph analysis.** In a directed graph, the reachability relation tells whether there is a path from one vertex to another. It is used to analyze dependencies, ancestors/descendants, accessibility, and strongly connected component structure.

**Checking terminal states.** A terminal state is reachable from the initial state if there exists a finite execution path leading to it. To prove that every execution terminates, additional analysis of cycles, fairness, or a ranking/decreasing function is needed; simply having a path to a terminal state is not enough.

## 12. Common mistakes

1. **Confusing one step with multiple steps:** `s → t` only says there is a direct transition; `s →* t` allows a sequence of transitions.
2. **Forgetting paths of length 0:** by the convention of `→*`, every state reaches itself.
3. **Using `→*` when at least one step is required:** if an actual transition is required, use `→+`.
4. **Assuming reachability is symmetric:** directed paths usually cannot be reversed.
5. **Assuming the existence of a path means every run passes through it:** reachability is an existential statement about a path.
6. **Ignoring cycles:** a cycle can make two distinct states reach each other, so the reachability relation is not necessarily antisymmetric.
7. **Stopping BFS/DFS too early:** if the goal is to enumerate all reachable states, one must continue until the frontier structure is empty.
8. **Not marking visited states:** graphs with cycles can cause the algorithm to loop infinitely or process the same state multiple times.
9. **Applying explicit-graph complexity to an implicit model:** if the state space is generated dynamically, one must account for the cost of generating states and the potentially huge size of the space.

## 13. Reachability relation analysis procedure

When solving a problem, proceed step by step:

1. Identify the state set `S` and the meaning of each state.
2. List or precisely describe the one-step transition relation `T`.
3. Determine whether paths of length `0` are allowed or at least one step is required.
4. Write the reachability condition using a state sequence or using the closure `T*`/`T+`.
5. If reachable states need to be enumerated, choose BFS or DFS and mark visited states.
6. If unreachability needs to be proved, find an invariant that is properly initialized and preserved across every transition.
7. Distinguish the question "is there a path" from "must every execution path reach it".

## 14. Self-check

1. If `s → t` and `t → u`, what can we conclude? Answer: `s →* u`, because concatenating the two transitions forms a two-step path.
2. Why is `s →* s` always true? Because the reachability relation allows paths of length `0`.
3. When is `s →+ s` true? When there exists a path with at least one transition going from `s` back to `s`.
4. Which properties of the reachability relation `T*` are always true? Answer: reflexive and transitive.
5. Two states that reach each other form what kind of relation? Answer: an equivalence relation; the equivalence classes are strongly connected components.
6. How do BFS and DFS differ when finding paths? BFS finds the path with the fewest edges in an unweighted graph; DFS does not guarantee the shortest path.
7. If a path to an error state is found, what does that prove? The error state is reachable; it does not say that every execution reaches that state.
8. To prove an error state is unreachable, what method can be used? Answer: find an invariant that is true at the initial states, preserved across all transitions, and excludes the error state.

The reachability relation extends the one-step transition relation into the ability to traverse a finite sequence of states. Clearly distinguish `T` from `T*`, empty paths from positive paths, and existential possibility from inevitability. These distinctions are foundational for graph analysis, protocol verification, and proving program safety.
