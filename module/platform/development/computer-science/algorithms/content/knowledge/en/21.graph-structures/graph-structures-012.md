# Solving 2-SAT via Implication Graphs and Strongly Connected Components

**2-SAT (2-satisfiability)** is the problem of deciding whether there exists a **true/false** assignment to Boolean variables such that **every clause** in a logical formula is simultaneously true, given that **each clause contains at most two literals**. This is an important special case of SAT: general SAT is far harder, yet **2-SAT can be solved in linear time** in the number of variables and clauses using an **implication graph** and **Strongly Connected Components (SCCs)**.

Core idea:

1. Convert each clause `(a ∨ b)` into two implications `¬a → b` and `¬b → a`.
2. Represent every literal `x` and `¬x` as **two distinct vertices** of a directed graph.
3. Compute SCCs using **Kosaraju** or **Tarjan**.
4. The formula is **unsatisfiable** if and only if some variable `x` has both vertices `x` and `¬x` in the **same SCC**.
5. If no such contradiction exists, a satisfying assignment can be recovered from the **topological order of the SCC condensation DAG**.

This lesson belongs to **Graph Structures**, focusing on encoding logic faithfully into directed edges, understanding why SCCs detect contradictions, how SCC numbering affects the assignment formula, and implementing **Java 17+ with iterative DFS** to avoid call stack depth limits. The complete program is independently verified by brute-forcing every assignment across **8,580 small formulas**, covering both satisfiable and unsatisfiable cases.

## 1. From Boolean SAT to 2-SAT

A **Boolean variable** `x_i` takes exactly one of two values: `true` or `false`. A **literal** is:

- Positive literal `x_i`: true when variable `x_i=true`;
- Negative literal `¬x_i`: true when variable `x_i=false`.

A **clause** is the OR of literals; clause `(a∨b)` is true if **at least one** of `a` or `b` is true. A formula in **CNF (Conjunctive Normal Form)** is the AND of multiple clauses.

2-CNF formula example:

```text
F = (x1 ∨ x2)
  ∧ (¬x1 ∨ x2)
  ∧ (x1 ∨ ¬x2)
  ∧ (¬x2 ∨ ¬x3)
```

We require **all four clauses** to be true simultaneously; if even one clause is false, the whole formula is false.

In this example, a satisfying assignment is:

```text
x1 = true
x2 = true
x3 = false
```

Verification:

| Clause | Evaluation under assignment | Result |
| --- | --- | --- |
| `x1 ∨ x2` | `true ∨ true` | True |
| `¬x1 ∨ x2` | `false ∨ true` | True |
| `x1 ∨ ¬x2` | `true ∨ false` | True |
| `¬x2 ∨ ¬x3` | `false ∨ true` | True |

In fact, the first three clauses force `x1=true` and `x2=true`, and the last forces `x3=false`; this assignment is **unique**. However, **standard 2-SAT only asks whether a solution exists**, and if so returns **one** assignment. The SCC algorithm does not automatically count all solutions.

### What Does "At Most Two Literals" Include?

- Two-literal clause: `(x1∨¬x2)`;
- Single-literal clause `(x1)` can be encoded as `(x1∨x1)`;
- Repeated-literal clause `(a∨a)` is equivalent to a single literal;
- Tautology clause `(x1∨¬x1)` imposes no restriction on solutions;
- A formula with zero clauses is **true under every assignment**; if there are also zero variables, there is one empty assignment.

**Never blindly apply 2-SAT to formulas containing a three-literal clause** such as `(x1∨x2∨x3)`. That is not a 2-CNF clause, and cannot simply be "split into two two-literal clauses" while preserving solutions without auxiliary variables and a proven reduction.

## 2. Implications Equivalent to an OR Clause

The key lies in the logical equivalence:

```text
(a ∨ b) ≡ (¬a → b) ≡ (¬b → a)
```

Therefore, a clause `(a∨b)` is equivalent to **both** implications:

```text
¬a -> b
¬b -> a
```

### Truth Table Check

| `a` | `b` | `a∨b` | `¬a→b` | `¬b→a` |
| --- | --- | --- | --- | --- |
| False | False | False | False | False |
| False | True | True | True | True |
| True | False | True | True | True |
| True | True | True | True | True |

Thus we can replace `(a∨b)` with **two implication edges** without changing which assignments satisfy the formula.

**Do not flip implication direction:** For `a∨b`, the two correct edges are `¬a→b` and `¬b→a`, never `a→b` and `b→a`. Incorrect edges mean the graph no longer represents the clause.

### Graph Traversal Meaning

A directed edge `u→v` states:

> If literal `u` is true, then literal `v` **must be true**.

If `u` is false, the edge places no requirement on whether `v` is true or false. Thus **an edge's existence is not a Boolean assignment**, but a constraint every satisfying assignment must obey.

A directed path:

```text
u -> p -> q -> v
```

represents transitive implication: if `u` is true, then `v` must also be true.

### Clause Conversion Example

Clause:

```text
(x1 ∨ ¬x2)
```

generates two edges:

```text
¬x1 -> ¬x2
 x2 ->  x1
```

If `x2=true` then `x1` must be true, because if `x1=false`, both literals in the clause would be false. Conversely, if `x1=false` then `x2` must be false. The two directions are **contrapositives** of the same condition.

## 3. Two Vertices per Variable: Accurate Literal Mapping

With `n` variables `x1,...,xn`, the implication graph has exactly **`2n` vertices**, because each variable needs nodes for both opposite literals.

Convention used in the Java program:

```text
x1 = true  -> node 1
x1 = false -> node 0  (literal ¬x1)

x2 = true  -> node 3
x2 = false -> node 2  (literal ¬x2)

...
xi = false -> node 2*(i-1)
xi = true  -> node 2*(i-1)+1
```

With 1-based variables `i=1..n`, we use **signed integer literals**:

- `+i` represents `x_i`;
- `−i` represents `¬x_i`;
- `0` is **invalid**, as there is no variable `x0` in this convention.

Example:

| Literal | Integer | Node |
| --- | ---: | ---: |
| `¬x1` | −1 | 0 |
| `x1` | +1 | 1 |
| `¬x2` | −2 | 2 |
| `x2` | +2 | 3 |
| `¬x3` | −3 | 4 |
| `x3` | +3 | 5 |

If `node` encodes a literal, the code of its **negated literal** is simply:

```java
int negatedNode = node ^ 1;
```

This works because the two nodes of the same variable are consecutive **even/odd** pairs: `0↔1`, `2↔3`, ... . XOR with 1 flips just the lowest bit.

### Why Must One Convention Be Used Consistently?

Multiple valid mappings exist. Some implementations use `2*i` for **true** and `2*i+1` for **false**, while others swap them. Either works as long as **the entire program is consistent**.

In this lesson:

```text
nodeFalse(i) = 2*i
nodeTrue(i)  = 2*i+1

where i is the 0-based variable index in Java.
```

Hence:

```java
int node = 2 * (absLiteral - 1)
         + (literal > 0 ? 1 : 0);
```

**Never copy the mapping half from one tutorial and the assignment-recovery half from another.** A `>` vs. `<` sign in assignment recovery depends on both SCC numbering order and true/false mapping.

### Avoiding the `Math.abs(Integer.MIN_VALUE)` Bug

`Math.abs(Integer.MIN_VALUE)` on `int` still yields a negative number due to overflow. To validate a literal safely, cast to `long` first:

```java
long index = Math.abs((long) literal);
if (index < 1 || index > variableCount) {
    throw new IllegalArgumentException("literal out of range");
}
```

Only after confirming `index≤n` with `n` already bounds-checked for allocation should you cast to `int` to compute the node.

## 4. Building the Implication Graph and Transpose Graph

For each clause `(a∨b)`:

1. Obtain nodes for `a` and `b`.
2. Add edge `neg(a)→b`.
3. Add edge `neg(b)→a`.

A clause may produce **two identical edges**, e.g. `(x1∨x1)` adds `¬x1→x1` twice. This does not break SCC algorithms; it just adds extra adjacency entries. Deduplication can save memory if desired, though it is unnecessary for correctness.

Suppose there are `m` clauses (each with two literals, possibly identical). The graph has:

```text
V = 2*n nodes
E = 2*m added edges, including possible duplicates
```

Both **Kosaraju** and **Tarjan** find SCCs in **`O(V+E)=O(n+m)`** using adjacency lists.

### Transpose Graph

To run Kosaraju, besides the original graph `G`, we need `Gᵀ` with **all edges reversed**:

```text
If G contains u -> v
then Gᵀ contains v -> u.
```

When adding an edge `u→v`, we can simultaneously update both:

```java
graph.get(u).add(v);
reversed.get(v).add(u);
```

Reversing edges **does not mean negating literals**. These are two completely separate operations:

- `node ^ 1`: flips `x` to `¬x` or vice versa;
- `Gᵀ`: keeps nodes identical while reversing **every edge's direction**.

Confusing these two operations is a very common mistake.

### Contrapositive Symmetry of Edges

For clause `a∨b`, edge `¬a→b` is always paired with `¬b→a`. Those two edges obey:

```text
u -> v  paired with  ¬v -> ¬u.
```

This skew-symmetry is a fundamental structural property of 2-SAT implication graphs. It ensures that assigning literals by SCC topological order satisfies **all implications**.

## 5. Strongly Connected Components: Detecting Contradictions

In a directed graph, two vertices `u` and `v` share an **SCC** when:

```text
A directed path exists from u to v
and
a directed path exists from v to u.
```

An SCC is a maximal set under **mutual reachability**.

Specifically, if `x` and `¬x` share an SCC, both paths exist:

```text
x  -> ... -> ¬x
¬x -> ... ->  x
```

If we set `x=true`, the first path forces `¬x=true`, a contradiction. If we set `x=false` (meaning `¬x=true`), the second path forces `x=true`, also a contradiction.

Thus:

```text
If SCC(x) == SCC(¬x)
then the formula has no satisfying assignment.
```

And the full 2-SAT theorem states the converse holds as well:

```text
F is 2-CNF satisfiable
    if and only if
for every variable x_i:
    SCC(x_i) != SCC(¬x_i)
```

The "if no shared SCC then a valid assignment exists" half is not obvious from one example alone; it relies on the **topological ordering of the SCC DAG**. We prove it and construct the assignment in Sections 7–9.

### Unsatisfiable Single-Variable Example

Formula:

```text
(x1 ∨ x1) ∧ (¬x1 ∨ ¬x1)
```

equivalent to:

```text
x1 ∧ ¬x1
```

The graph has two implications:

```text
¬x1 -> x1
 x1 -> ¬x1
```

Both literals lie in the same SCC. Whether testing true or false, one clause always fails. The algorithm returns **UNSAT**.

### Self-Loops Do Not Imply Contradiction

Clause `(x1∨¬x1)` is a **tautology**. It produces self-loops:

```text
x1  -> x1
¬x1 -> ¬x1
```

These are self-loops on **two distinct nodes**, **not** creating any path `x1↔¬x1`. The SCCs of the literal and its negation stay distinct; this formula is **SAT**.

**Never treat just any cycle in an implication graph as UNSAT.** A cycle among distinct literals simply means they are logically equivalent by implication. UNSAT happens strictly when **a literal and its own negation** land in the same SCC.

## 6. Kosaraju: Two DFS Passes to Decompose SCCs

Kosaraju is an SCC algorithm consisting of two DFS passes:

1. Run DFS on the **original graph `G`**, recording vertices in **finish order** (*postorder*).
2. Reverse the finish order, then run DFS on the **transpose graph `Gᵀ`**. Each new DFS started from an unassigned node finds **one complete SCC**.

### Pass 1: Finish Order

Recursive DFS sketch:

```text
dfs1(u):
    visited[u] = true
    for v in G[u]:
        if not visited[v]:
            dfs1(v)
    finishOrder.add(u)   // After processing all outgoing edges

for u = 0..2n-1:
    if not visited[u]:
        dfs1(u)
```

**Not discovery order.** Adding a node to `finishOrder` upon entering DFS breaks Kosaraju's SCC grouping. It must be added only after all recursive child calls finish.

### Pass 2: Transpose Graph, Reverse Finish Order

```text
component[0..2n-1] = -1
componentCount = 0

for u in reverse(finishOrder):
    if component[u] != -1:
        continue

    dfs2(G_transpose, u):
        assign every reachable unassigned node
        the same component ID = componentCount

    componentCount++
```

Notice pass 2 uses **reversed edges**, not the original graph. Running both passes on the same graph does not yield Kosaraju's SCC partition.

### Why Doesn't Pass 2 Leak Incorrectly into Other SCCs?

Contracting each SCC of `G` into a super-vertex gives the **SCC condensation graph**. This graph is always a DAG: any cycle among SCCs would make those SCCs mutually reachable and force them into one SCC.

The finish order from pass 1 ensures pass 2 (on the transpose) visits SCCs in an order that prevents DFS from "spilling" into another unassigned SCC. Each collected group is therefore an exact SCC.

Under the exact **convention of the program below**—pass 1 DFS **on `G`**, pass 2 on **`Gᵀ`** in decreasing finish order, numbering SCCs upward from 0—SCC IDs follow a topological order **from sources to sinks** in the condensation graph of `G`:

```text
If an edge u -> v connects two distinct SCCs:
    component[u] < component[v]
```

This detail is critical when recovering the assignment. If you swap the two Kosaraju passes or use Tarjan with different numbering, the inequality direction in the true/false assignment check may need to be **flipped**.

### Why Use Iterative DFS in Java?

Implication graphs can contain hundreds of thousands of vertices. With a very long implication chain, recursive Java calls can trigger `StackOverflowError`. Consider:

```text
x1 -> x2 -> x3 -> ... -> xN
```

A recursive DFS from `x1` reaches depth near `N`.

The sample code uses:

- **`Frame(vertex, nextIndex)`** for pass 1 DFS to record exact finish order;
- **`ArrayDeque<Integer>`** for pass 2 on the transpose, since pass 2 only collects component members and needs no new finish order.

Both remain linear `O(n+m)` while storing stacks on the heap instead of relying on the JVM call stack.

## 7. From SCCs to a Boolean Assignment

After computing SCCs, check every variable `i`:

```text
falseNode = 2*i
trueNode  = 2*i+1

If component[falseNode] == component[trueNode]:
    UNSAT
```

If no contradiction exists, choose true or false for each variable to satisfy **every implication edge**.

With Kosaraju component numbering from Section 6 (smaller IDs toward sources, larger IDs toward sinks), a valid assignment is:

```java
values[i] = component[2 * i + 1] > component[2 * i];
```

That means selecting the **literal in the SCC with the larger ID** out of the pair `x_i`/`¬x_i` to be true.

### Unit Clause Example

Formula `(x1∨x1)` adds edge `¬x1→x1`. The two SCCs differ, and since the edge runs from the negation to the positive literal:

```text
component[¬x1] < component[x1]
```

Hence `component[x1]>component[¬x1]`, so the algorithm assigns `x1=true` as required.

Conversely, `(¬x1∨¬x1)` adds `x1→¬x1`; the negation's component is larger, so the algorithm assigns `x1=false`.

### Why Is This Formula More Than Just a Trick?

In the SCC condensation DAG, we pick whichever literal of an opposite pair lies in the topologically **later** SCC. Suppose for contradiction an edge `u→v` were violated, meaning `u=true` yet `v=false`.

By the "larger SCC ID" rule:

```text
component[u]  > component[¬u]
component[¬v] > component[v]
```

Because contrapositive edges always coexist:

```text
u  -> v
¬v -> ¬u
```

And by topological ordering of SCCs:

```text
component[u]  <= component[v]
component[¬v] <= component[¬u]
```

Chaining these inequalities yields:

```text
component[u] > component[¬u]
             >= component[¬v]
             > component[v]
             >= component[u]
```

Contradiction. Thus **no implication edge is violated**, so every clause (equivalent to its edges) is satisfied.

This constructively produces a valid assignment whenever **no variable and its negation share an SCC**, completing the reverse direction of the 2-SAT theorem.

**Note:** Inequalities between two SCCs allow `≤` in the proof when an edge connects two vertices in the same SCC; for edges between distinct SCCs the order is strict. The contradiction holds either way.

## 8. End-to-End Implication Graph Walkthrough

Revisit the three-variable formula:

```text
F = ( x1 ∨  x2)
  ∧ (¬x1 ∨  x2)
  ∧ ( x1 ∨ ¬x2)
  ∧ (¬x2 ∨ ¬x3)
```

Node mapping:

```text
¬x1:0, x1:1, ¬x2:2, x2:3, ¬x3:4, x3:5
```

Implication edges per clause:

| Clause | Edge 1 | Edge 2 |
| --- | --- | --- |
| `x1∨x2` | `¬x1→x2` (0→3) | `¬x2→x1` (2→1) |
| `¬x1∨x2` | `x1→x2` (1→3) | `¬x2→¬x1` (2→0) |
| `x1∨¬x2` | `¬x1→¬x2` (0→2) | `x2→x1` (3→1) |
| `¬x2∨¬x3` | `x2→¬x3` (3→4) | `x3→¬x2` (5→2) |

Observe:

- `x1` and `x2` share an SCC, because `x1→x2` and `x2→x1`.
- `¬x1` and `¬x2` share an SCC, because `¬x1→¬x2` and `¬x2→¬x1`.
- Edges from the negated SCC to the positive SCC, and from `x2` to `¬x3`, force `x1=true`, `x2=true`, `x3=false`.

Running Kosaraju with ascending node order and edge-insertion adjacency order yields SCC array:

```text
Node index:       [0, 1, 2, 3, 4, 5]
Literal:          [¬x1,x1,¬x2,x2,¬x3,x3]
Component ID:     [1, 2, 1, 2, 3, 0]
```

Comparing:

```text
x1: component[true]=2 > component[false]=1 -> true
x2: component[true]=2 > component[false]=1 -> true
x3: component[true]=0 < component[false]=3 -> false
```

That yields assignment:

```text
[true, true, false]
```

**SCC IDs are internal sequence numbers**, not fixed mathematical labels of components. Changing DFS or adjacency order can change unconstrained SCC IDs, while the returned assignment remains valid. The sample program preserves insertion order for deterministic output.

## 9. Completeness, Soundness, and Termination Proofs

### Proposition A — The Graph Faithfully Encodes 2-CNF

A clause `(a∨b)` evaluates to false iff `a=false` and `b=false`. In that case, `¬a=true` while `b=false`, violating edge `¬a→b` (and likewise the other edge). Whenever the clause is true, both equivalent implications hold.

Hence **an assignment satisfies all clauses if and only if it respects every edge of the implication graph**.

### Proposition B — An SCC Containing Both `x` and `¬x` Implies UNSAT

Sharing an SCC means both implication chains `x⇒¬x` and `¬x⇒x` exist. Every assignment sets either `x` or `¬x` true; the corresponding chain forces the opposite literal true, a contradiction. Thus no satisfying assignment exists.

### Proposition C — No Contradictory Pair Implies SAT

The SCC condensation graph is a DAG. Under the specified Kosaraju numbering, all inter-SCC edges run from smaller ID to larger ID. Setting the literal in the larger-ID SCC of each opposite pair true guarantees by the contradiction proof in Section 7 that **no implication edge** goes from true to false. By Proposition A, all clauses hold.

### Proposition D — Termination

- The graph has finitely many `2n` nodes and `2m` edges.
- In pass 1 DFS, each node is marked visited **before being pushed**, so it is never pushed twice.
- In pass 2, each node receives its component ID **before being pushed**, preventing duplicate pushes or reassignments.
- Each frame inspects finitely many neighbors and pops once exhausted.
- The final loop inspects exactly `n` literal pairs.

Thus both DFS passes and assignment recovery terminate.

### Four Outcome Types to Distinguish

1. **SAT, one witness:** suffices to answer the 2-SAT decision problem and prove satisfiability.
2. **UNSAT:** at least one `x` and `¬x` share an SCC.
3. **SAT, multiple solutions:** the algorithm outputs **one** solution without claiming uniqueness.
4. **Counting all solutions:** a different problem. Although 2-SAT feasibility is polynomial, **counting solutions (#2-SAT)** is far harder in general; never treat SCC count or variable count as the solution count.

To test whether a specific variable is forced true or false, add the negated or affirmed unit clause and re-run 2-SAT on the augmented formula. Specifically, when `F` is SAT, `x` is forced true iff `F∧¬x` is UNSAT. This works yet costs more than finding a single solution; never infer whether a variable is forced solely from the first assignment returned.

## 10. Real-World Constraint Patterns in 2-SAT

Suppose each variable `x_i` represents a yes/no choice. The following rules encode directly as clauses of at most two literals:

| Requirement | 2-CNF clause | Meaning |
| --- | --- | --- |
| Pick at least one of A, B | `A∨B` | Both cannot be false |
| Pick at most one of A, B | `¬A∨¬B` | At most one |
| A implies B | `¬A∨B` | If A is true, B is true |
| A and B must match | `(¬A∨B)∧(¬B∨A)` | `A↔B` |
| Exactly one of A, B | `(A∨B)∧(¬A∨¬B)` | Two-variable XOR |
| Force A | `(A∨A)` | Unit clause |
| Force not A | `(¬A∨¬A)` | Unit clause |
| A or not A | `(A∨¬A)` | Tautology; adds no constraint |

Note **exactly one of two** differs from "at least one":

```text
ExactlyOne(A,B)
= (A∨B) ∧ (¬A∨¬B)
```

This formula has two solutions: `(A=true,B=false)` and `(A=false,B=true)`. With only `(A∨B)`, `(true,true)` would also satisfy it.

### Constraints That Do Not Directly Encode as Single 2-SAT Clauses

"At least one of three `A∨B∨C`" is a three-literal clause, not a 2-SAT clause. "Pick exactly two out of ten people" is a cardinality constraint lacking a direct two-literal clause encoding.

Some constraints can be rewritten using **auxiliary variables** and special gadgets, yet you must prove the transformation is **equivalent or equisatisfiable** with all clauses having length `≤2`. Never assume arbitrary Boolean constraints solve linearly just by introducing helper variables.

### 2-SAT and Scheduling

If `x_i=true` means morning shift and `false` means afternoon shift, pairwise conflicts encode directly as two-literal clauses. For example, "A cannot take morning while B takes afternoon" writes:

```text
¬A ∨ B
```

since `B=false` means B takes afternoon. When modeling, write out the **variable truth table first**, then translate rules into clauses; most practical bugs come from mixing up "pick A" vs. "don't pick A" rather than bugs in SCC itself.

## 11. Complexity and Usage Boundaries

For `n` variables and `m` two-literal clauses:

| Step | Time | Space |
| --- | --- | --- |
| Create two nodes per variable | `O(n)` | `O(n)` |
| Add two edges per clause | `O(m)` | `O(m)` |
| Kosaraju pass 1 on graph | `O(n+m)` | `O(n)` aux |
| Kosaraju pass 2 on reversed graph | `O(n+m)` | `O(n)` aux |
| Check opposite pairs and recover values | `O(n)` | `O(n)` |
| Total | **`O(n+m)`** | **`O(n+m)`** |

The `O(n+m)` space includes both adjacency lists `G` and `Gᵀ` (each storing `2m` edge entries, counting duplicates), visited flags, finish order, component IDs, and stacks.

**Do not confuse with topological DFS on the original graph:** An implication graph may **contain cycles** while the formula remains SAT, e.g., `x1↔x2` creates a multi-node SCC. We do not topologically sort **individual literals directly** in a cyclic graph; we **compute SCCs first**, and those SCCs form a DAG. Recovery relies on the **topological order of the SCC DAG**, not on assuming the raw graph is a DAG.

### For Large Graphs in Java

- Use adjacency lists; never build a `(2n)×(2n)` matrix as space becomes `O(n²)`.
- Use **iterative DFS** when implication chains may be deep, avoiding recursive `StackOverflowError`.
- `ArrayList<Integer>` incurs boxing and object overhead; for millions of edges, consider CSR arrays or `head/to/next`.
- Check that `2*n` does not overflow `int` before allocating, and mind actual heap RAM limits.
- Do not sort edges unless deterministic tie-breaking is required: SCC correctness is independent of neighbor order.
- If only SAT/UNSAT is required, no proof chain needs to be retained; if an UNSAT witness is wanted, you can extract two paths `x⇒¬x` and `¬x⇒x` within the conflicting SCC as an optional extension.

## 12. Complete Java 17+ Code: 2-SAT via Iterative Kosaraju

**TwoSatSccDemo.java** below implements the exact formulation:

- Each clause is `int[]{a,b}` with literals `±i` for `1≤i≤n`.
- Even node `2i` (0-based variable) represents **false**, odd node `2i+1` represents **true**.
- Builds both the implication graph and the reversed graph.
- Pass 1 DFS uses a **frame stack** to record true finish order.
- Pass 2 DFS on the reversed graph assigns SCCs in decreasing finish order.
- If `component[falseNode]==component[trueNode]`, returns `satisfiable=false`.
- Otherwise, returns the assignment using `component[trueNode]>component[falseNode]`.
- Includes `satisfies` verifying the assignment by **evaluating each real clause**, independent of SCC traversal.
- Includes a brute-force oracle checking all true/false assignments on tiny inputs and an exhaustive formula generator.

**Data contract:** `n` must be nonnegative and `2n` must fit in `int`; literals must be nonzero with absolute value `1..n`. The solver does not modify the input `clauses` array. On UNSAT formulas, `values[]` is empty while `component[]` still holds the SCC decomposition for diagnostics.

### Source Code: TwoSatSccDemo.java

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class TwoSatSccDemo {
    record Answer(
        boolean satisfiable,
        boolean[] values,
        int[] component,
        int componentCount
    ) {}

    record Counts(int formulas, int sat, int unsat) {}

    // Frame for pass 1 DFS, tracking next neighbor index.
    static final class Frame {
        final int vertex;
        int nextIndex;

        Frame(int vertex) {
            this.vertex = vertex;
        }
    }

    static final class MutableCounts {
        int checked, sat, unsat;

        Counts result() {
            return new Counts(checked, sat, unsat);
        }
    }

    // Literal +i => x_i, -i => ¬x_i, for i=1..n.
    // False node for x_i = 2*(i-1), true = false+1.
    static int nodeOf(int literal, int n) {
        long index = Math.abs((long) literal);
        if (index < 1 || index > n) {
            throw new IllegalArgumentException(
                "literal outside variables");
        }
        return 2 * ((int) index - 1) + (literal > 0 ? 1 : 0);
    }

    static void addImplication(
            List<List<Integer>> graph,
            List<List<Integer>> reversed,
            int source, int target) {
        graph.get(source).add(target);
        reversed.get(target).add(source);
    }

    static Answer solve(int n, int[][] clauses) {
        if (n < 0 || n > Integer.MAX_VALUE / 2
                || clauses == null) {
            throw new IllegalArgumentException("bad variable count");
        }

        int nodes = 2 * n;
        List<List<Integer>> graph = new ArrayList<>(nodes);
        List<List<Integer>> reversed = new ArrayList<>(nodes);

        for (int i = 0; i < nodes; i++) {
            graph.add(new ArrayList<>());
            reversed.add(new ArrayList<>());
        }

        // (a ∨ b) is equivalent to (¬a -> b) and (¬b -> a).
        for (int[] clause : clauses) {
            if (clause == null || clause.length != 2) {
                throw new IllegalArgumentException(
                    "each clause needs exactly two literals");
            }
            int a = nodeOf(clause[0], n);
            int b = nodeOf(clause[1], n);
            addImplication(graph, reversed, a ^ 1, b);
            addImplication(graph, reversed, b ^ 1, a);
        }

        // Kosaraju pass 1: DFS on original graph.
        boolean[] seen = new boolean[nodes];
        List<Integer> finishOrder = new ArrayList<>(nodes);

        for (int root = 0; root < nodes; root++) {
            if (seen[root]) {
                continue;
            }

            ArrayDeque<Frame> stack = new ArrayDeque<>();
            seen[root] = true;
            stack.push(new Frame(root));

            while (!stack.isEmpty()) {
                Frame top = stack.peek();
                List<Integer> out = graph.get(top.vertex);

                if (top.nextIndex == out.size()) {
                    finishOrder.add(top.vertex);
                    stack.pop();
                    continue;
                }

                int v = out.get(top.nextIndex++);
                if (!seen[v]) {
                    seen[v] = true;
                    stack.push(new Frame(v));
                }
            }
        }

        // Kosaraju pass 2: reverse finishOrder on transposed graph.
        int[] component = new int[nodes];
        Arrays.fill(component, -1);
        int componentCount = 0;

        for (int i = finishOrder.size() - 1; i >= 0; i--) {
            int root = finishOrder.get(i);
            if (component[root] != -1) {
                continue;
            }

            ArrayDeque<Integer> stack = new ArrayDeque<>();
            component[root] = componentCount;
            stack.push(root);

            while (!stack.isEmpty()) {
                int u = stack.pop();

                for (int v : reversed.get(u)) {
                    if (component[v] == -1) {
                        component[v] = componentCount;
                        stack.push(v);
                    }
                }
            }
            componentCount++;
        }

        // x_i and ¬x_i in the same SCC => UNSAT.
        for (int variable = 0; variable < n; variable++) {
            int falseNode = 2 * variable;
            int trueNode = falseNode + 1;

            if (component[falseNode] == component[trueNode]) {
                return new Answer(
                    false, new boolean[0],
                    component, componentCount);
            }
        }

        // SCC IDs increase topologically from source to sink.
        boolean[] values = new boolean[n];
        for (int variable = 0; variable < n; variable++) {
            values[variable] =
                component[2 * variable + 1]
                    > component[2 * variable];
        }
        return new Answer(true, values, component, componentCount);
    }

    static boolean literalValue(int literal, boolean[] values) {
        int index = (int) Math.abs((long) literal) - 1;
        return literal > 0 ? values[index] : !values[index];
    }

    // Witness oracle: evaluate clauses directly without the graph.
    static boolean satisfies(boolean[] values, int[][] clauses) {
        for (int[] clause : clauses) {
            if (!literalValue(clause[0], values)
                    && !literalValue(clause[1], values)) {
                return false;
            }
        }
        return true;
    }

    // Independent oracle: try all 2^n assignments for n<=20.
    static boolean bruteSatisfiable(int n, int[][] clauses) {
        if (n < 0 || n > 20) {
            throw new IllegalArgumentException(
                "brute force is only for small n");
        }
        for (int mask = 0; mask < (1 << n); mask++) {
            boolean ok = true;

            for (int[] clause : clauses) {
                int a = clause[0], b = clause[1];
                int ai = (int) Math.abs((long) a) - 1;
                int bi = (int) Math.abs((long) b) - 1;

                boolean av = ((mask & (1 << ai)) != 0) == (a > 0);
                boolean bv = ((mask & (1 << bi)) != 0) == (b > 0);
                if (!av && !bv) {
                    ok = false;
                    break;
                }
            }
            if (ok) {
                return true;
            }
        }
        return false;
    }

    static void checkFormula(
            int n, int[][] clauses, MutableCounts counts) {
        Answer result = solve(n, clauses);
        boolean expected = bruteSatisfiable(n, clauses);

        if (result.satisfiable() != expected) {
            throw new AssertionError(
                "SAT classification differs from brute force");
        }
        if (expected && (result.values().length != n
                || !satisfies(result.values(), clauses))) {
            throw new AssertionError(
                "solver returned invalid assignment");
        }
        if (!expected && result.values().length != 0) {
            throw new AssertionError(
                "UNSAT must return empty values");
        }

        counts.checked++;
        if (expected) {
            counts.sat++;
        } else {
            counts.unsat++;
        }
    }

    static void checkCombinations(
            int n, List<int[]> types,
            int[] selected, int depth,
            int start, MutableCounts counts) {
        if (depth == selected.length) {
            int[][] clauses = new int[selected.length][];
            for (int i = 0; i < selected.length; i++) {
                clauses[i] = types.get(selected[i]);
            }
            checkFormula(n, clauses, counts);
            return;
        }

        int last = types.size() - (selected.length - depth);
        for (int i = start; i <= last; i++) {
            selected[depth] = i;
            checkCombinations(
                n, types, selected, depth + 1, i + 1, counts);
        }
    }

    // All clause types (a∨b) ignoring order of a,b.
    // n<=2: all clause subsets; n=3: all subsets up to 4 clauses.
    static Counts verifySmallFormulas() {
        MutableCounts counts = new MutableCounts();

        for (int n = 0; n <= 3; n++) {
            List<Integer> literals = new ArrayList<>();
            for (int lit = -n; lit <= n; lit++) {
                if (lit != 0) {
                    literals.add(lit);
                }
            }

            List<int[]> types = new ArrayList<>();
            for (int i = 0; i < literals.size(); i++) {
                for (int j = i; j < literals.size(); j++) {
                    types.add(new int[]{
                        literals.get(i), literals.get(j)
                    });
                }
            }

            if (n <= 2) {
                // n=0: 1 formula, n=1: 2^3,
                // n=2: 2^10 formulas.
                int total = 1 << types.size();
                for (int mask = 0; mask < total; mask++) {
                    List<int[]> selected = new ArrayList<>();
                    for (int i = 0; i < types.size(); i++) {
                        if ((mask & (1 << i)) != 0) {
                            selected.add(types.get(i));
                        }
                    }
                    checkFormula(
                        n, selected.toArray(new int[0][]), counts);
                }
            } else {
                // n=3 has 21 clause types.
                // Choose 0..4 distinct clause types.
                for (int k = 0; k <= 4; k++) {
                    checkCombinations(
                        n, types, new int[k], 0, 0, counts);
                }
            }
        }
        return counts.result();
    }

    public static void main(String[] args) {
        int[][] sample = {
            {1, 2}, {-1, 2}, {1, -2}, {-2, -3}
        };
        Answer sat = solve(3, sample);
        System.out.println("SAT: " + sat.satisfiable());
        System.out.println("Assignment: "
                           + Arrays.toString(sat.values()));
        System.out.println("Satisfies clauses: "
                           + satisfies(sat.values(), sample));
        System.out.println("SCC ids: "
                           + Arrays.toString(sat.component()));

        int[][] contradiction = {
            {1, 1}, {-1, -1}
        };
        Answer unsat = solve(1, contradiction);
        System.out.println("Contradiction SAT: "
                           + unsat.satisfiable());
        System.out.println("Opposites same SCC: "
                           + (unsat.component()[0]
                              == unsat.component()[1]));

        int[][] xor = {{1, 2}, {-1, -2}};
        Answer xorResult = solve(2, xor);
        System.out.println("XOR SAT: "
                           + xorResult.satisfiable());
        System.out.println("XOR assignment: "
                           + Arrays.toString(xorResult.values()));
        System.out.println("XOR witness valid: "
                           + satisfies(xorResult.values(), xor));

        Answer free = solve(2, new int[0][]);
        System.out.println("No clauses assignment: "
                           + Arrays.toString(free.values()));

        Answer zero = solve(0, new int[0][]);
        System.out.println("Zero variables SAT: "
                           + zero.satisfiable() + ", values="
                           + Arrays.toString(zero.values()));

        Answer tautology = solve(1, new int[][]{{1, -1}});
        System.out.println("Tautology SAT: "
                           + tautology.satisfiable());

        boolean rejected = false;
        try {
            solve(2, new int[][]{{1, 0}});
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        System.out.println("Zero literal rejected: " + rejected);

        Counts checked = verifySmallFormulas();
        System.out.println(
            "Exhaustive 2-SAT formulas n<=3: "
            + checked.formulas() + " OK ("
            + checked.sat() + " SAT, "
            + checked.unsat() + " UNSAT)");
    }
}
```

### Compiling and Running

Requires **JDK 17 or later**, since the example uses `record`:

```bash
javac -encoding UTF-8 TwoSatSccDemo.java
java TwoSatSccDemo
```

**Expected stdout:**

```text
SAT: true
Assignment: [true, true, false]
Satisfies clauses: true
SCC ids: [1, 2, 1, 2, 3, 0]
Contradiction SAT: false
Opposites same SCC: true
XOR SAT: true
XOR assignment: [false, true]
XOR witness valid: true
No clauses assignment: [false, false]
Zero variables SAT: true, values=[]
Tautology SAT: true
Zero literal rejected: true
Exhaustive 2-SAT formulas n<=3: 8580 OK (6887 SAT, 1693 UNSAT)
```

### Explaining the Outputs

- **`SAT: true`** and assignment `[true,true,false]` satisfies all four clauses of the Section 1 example.
- **`SCC ids:`** array `[1,2,1,2,3,0]` corresponds to nodes `[¬x1,x1,¬x2,x2,¬x3,x3]`. Every variable has its literal and negation in **two distinct SCCs**.
- **`Contradiction SAT: false`:** unit clauses `x1` and `¬x1` conflict, placing nodes 0 and 1 in the same SCC.
- **`XOR`:** `(x1∨x2)∧(¬x1∨¬x2)` has two satisfying assignments; the solver picks `[false,true]` and the clause evaluator confirms it.
- **`No clauses`:** every assignment is valid; under the Kosaraju order in code, both free variables get `false,false`. Never conclude they are forced false.
- **`Zero variables`:** an empty formula has a valid empty assignment, returning `SAT=true` with `values=[]`.
- **`Tautology`:** `(x1∨¬x1)` is always true, creating no contradiction between nodes.
- **`Zero literal rejected`:** `0` is not a valid variable encoding and is rejected rather than silently indexing a wrong node.

### What Does Exhaustive Testing Across 8,580 Formulas Mean?

The test suite builds **clause types ignoring literal order** (since `a∨b` and `b∨a` are equivalent). With `n` variables giving `2n` literals, the number of two-literal clause types (allowing repetition) is:

```text
T(n) = (2n)*(2n+1)/2
```

Specifically:

| Variables | Clause types | Formulas checked |
| ---: | ---: | ---: |
| `n=0` | 0 | 1 empty formula |
| `n=1` | 3 | All `2³=8` clause sets |
| `n=2` | 10 | All `2¹⁰=1024` clause sets |
| `n=3` | 21 | All sets of **at most 4 distinct clause types**: `C(21,0)+C(21,1)+...+C(21,4)=7547` |
| **Total** | — | **8,580 formulas** |

Among these:

```text
SAT:   6,887
UNSAT: 1,693
Total: 8,580
```

Each formula is evaluated by **two methods sharing no decision core**:

1. 2-SAT via implication graph, Kosaraju, and SCCs.
2. Brute force testing all `2^n` assignments by evaluating logical OR on every clause directly.

If both disagree on SAT/UNSAT, testing halts with `AssertionError`. Whenever the solver reports SAT, the checker also verifies that **its returned assignment** satisfies every clause, not merely the boolean flag.

**Testing scope:** For three variables, the generator tests sets of **at most four distinct clause types**, not all `2²¹` subsets. Formulas with duplicate identical clauses are not listed separately as combinations, though repeating clauses **does not alter satisfiability** and the code supports duplicate edges. The SCC theorem proofs in Sections 5–9 establish general correctness for arbitrary `n/m` within memory limits.

## 13. Edge Cases That Must Be Handled Properly

### Zero Variables and Zero Clauses

`n=0`, no clauses. Exactly one empty assignment exists. Result is **SAT**, assignment `[]`. Both graphs (original and reversed) have zero nodes; Kosaraju is valid and runs zero DFS loops.

### Variables Present with Zero Clauses

For example `n=2`, `clauses=[]`. All four assignments satisfy it. The algorithm returns **one** of the four assignments. Never claim that assignment is unique or that any variable is forced true/false.

### Unit Clause

`(x1)` encodes as `(x1∨x1)`, forcing `x1` true. `(¬x1)` encodes as `(¬x1∨¬x1)`, forcing `x1` false. If both appear, the formula is UNSAT. Even though the two implication edges duplicate, Kosaraju handles them properly.

### Tautology Clause

`(x1∨¬x1)` does not restrict the solution set. It generates self-loops, yet **a self-loop on one literal** is not a contradiction between a literal and its negation.

### Same Variable in Both Polarities

Clause `(x1∨¬x1)` is always true, whereas the two-clause set `(x1∨x1)∧(¬x1∨¬x1)` is unsatisfiable. Simply noticing both signs appear in the formula **is insufficient** to conclude UNSAT; you must check **connectivity via implications**.

### Implication Graph with Many SCCs

A satisfiable formula can generate many SCCs, including many pairs of SCCs with no edges between them. Numbering depends on DFS order and graph structure; **never use the SCC count to compute the number of solutions**.

### Long Implication Chains

If an implication chain spans hundreds of thousands of nodes, recursive DFS risks overflowing the JVM stack. Iterative DFS using `ArrayDeque` solves the **call stack** issue, though you still need sufficient heap memory for adjacency lists, reversed graph, frames, and state arrays.

### Absolute-Value Overflow on Literals

Never write `Math.abs(literal)` directly on `int` if a literal could be `Integer.MIN_VALUE`. Cast to `long`, validate variable bounds, and only then compute the node. Any variable index outside `1..n` must throw an error rather than inferring wrong nodes.

## 14. Common Mistakes When Solving 2-SAT via SCCs

**1. Generating wrong edges from a clause.** `(a∨b)` must yield `¬a→b` and `¬b→a`. Wrong negation signs corrupt the formula.

**2. Using one node for both `x` and `¬x`.** Each variable needs **two separate nodes**; you cannot detect them sharing an SCC if they were merged upfront.

**3. Wrong `^1` node rule.** XOR 1 works only when opposite pairs are consecutive even/odd numbers. With any other mapping, update node negation accordingly.

**4. Calling `Math.abs(int)` without guarding `Integer.MIN_VALUE`.** Cast to `long` before taking `abs` and validating bounds.

**5. Confusing graph transpose with literal negation.** `Gᵀ` reverses edge orientation; `literal^1` flips polarity. They are not interchangeable.

**6. Running Kosaraju pass 2 on the original graph.** Under this convention, pass 1 uses `G` and pass 2 uses **`Gᵀ`** in decreasing finish order.

**7. Recording finish on discovery instead of completion.** Kosaraju requires DFS **postorder**, not preorder.

**8. Launching DFS only from node 0.** Implication graphs may not be reachable from one root; loop over **all `2n` nodes**, including literals absent from all clauses.

**9. Checking for any cycle and declaring UNSAT.** Cycles between compatible literals can be completely satisfiable. Only **`SCC(x)==SCC(¬x)`** means UNSAT.

**10. Using `component[true] < component[false]` without checking numbering convention.** With our Kosaraju passes and IDs, the right assignment is **`component[true]>component[false]`**. Many tutorials number SCCs in reverse, flipping the comparison sign.

**11. Treating an SCC directly as a truth assignment.** An SCC groups mutually implying literals, yet you must pick **true/false values consistently across the entire SCC DAG**, not simply assign every SCC true.

**12. Dropping single-literal clauses.** Encode `(a)` as `(a∨a)`. Never ignore them thinking 2-SAT requires two distinct literals.

**13. Using SCC count to count solutions.** SCCs carry one-way constraints and negation duality; solution count does not equal SCC count or `2^(SCC/2)` in general.

**14. Skipping verification of the returned assignment.** Once an assignment is constructed, evaluate every original clause directly. That catches SCC inequality or node-mapping bugs.

**15. Confusing OR with AND inside a clause.** `(a∨b)` requires at least one true; the overall formula `F=clause1∧clause2∧...` requires all clauses true.

**16. Confusing "at least one" with "exactly one."** Exactly one of A,B requires both `A∨B` and `¬A∨¬B`.

**17. Trying to force a three-literal clause into 2-SAT by dropping a literal.** That alters the solution set and solves a different problem.

**18. Ignoring self-loops and parallel edges when reasoning about correctness.** Self-loops are not automatically UNSAT, and duplicate edges only add adjacency entries. `visited` still prevents infinite loops in SCC search.

**19. Failing to validate inputs before allocating.** Negative `n`, literal `0`, out-of-range indices, or wrong clause sizes must be rejected cleanly. Overflowing `2*n` on `int` can allocate wrong array sizes.

**20. Assuming every unsatisfiable formula contains an opposing unit-clause pair.** Contradictions can run through **multi-variable implication chains**; SCCs catch all such chains.

## 15. Practice Exercises and Checklist

**Exercise 1 — Building the graph:** For `(x1∨¬x2)`, write down the node numbers of both literals and both implication edges under even=false, odd=true.

**Exercise 2 — Truth table:** Build the truth table for `(a∨b)`, `(¬a→b)`, and `(¬b→a)`. Explain why all three expressions are equivalent.

**Exercise 3 — Unit clauses:** Encode `(x1)` and `(¬x1)` as two-literal clauses. Predict component order and assignment when only one is present; what happens when both are present?

**Exercise 4 — Tautology:** For `(x1∨¬x1)`, draw the two implication self-loops. Why does this not create a contradiction between `x1` and `¬x1`?

**Exercise 5 — Same-value:** Express `x1↔x2` with two clauses; build the implication graph and find the SCCs. Are both variables forced true, or do multiple solutions exist?

**Exercise 6 — Exactly-one:** Express "exactly one of A, B" with two 2-SAT clauses. List all assignments and identify the two satisfying ones.

**Exercise 7 — Implication chain:** Construct clauses so `x1⇒x2⇒x3⇒¬x1` alongside a reverse implication path `¬x1⇒x1`. By the SCC criterion, what is the result?

**Exercise 8 — Kosaraju:** On a small implication graph, trace pass 1 finish order, reverse it, run pass 2 on the reversed graph, and assign SCC IDs. Why must assignment recovery match the exact two-pass order?

**Exercise 9 — Tracing a contradiction:** Whenever `x` and `¬x` share an SCC, find two paths `x⇒¬x` and `¬x⇒x` using DFS/BFS restricted to that SCC. Concatenate them as a concrete UNSAT certificate.

**Exercise 10 — Brute-force oracle:** For `n≤3`, generate small formulas, iterate all assignments `0..2^n−1`, and compare SAT/UNSAT against SCCs. Also verify the actual assignment whenever SAT is reported.

**Exercise 11 — Large graphs:** Generate a long implication chain with tens of thousands of literals. Compare stack overflow risk between recursive Kosaraju and frame-based iterative DFS; measure memory of both graphs.

**Exercise 12 — Scheduling:** Let each `x_i` represent morning vs. afternoon shift. Write clauses for "A morning implies B afternoon" and "A and B cannot both take morning," then combine into a satisfiable formula.

**Exercise 13 — Forced variables:** Given a satisfiable formula `F`, to test whether `x1` is forced true, add clause `(¬x1∨¬x1)` and re-run 2-SAT. Interpret what happens if the new formula is UNSAT.

**Exercise 14 — Two SCC numbering orders:** Implement Tarjan or a Kosaraju variant with a different SCC numbering order. Derive the corresponding assignment recovery rule; never blindly copy the old `>` check if IDs reverse.

**Pre-submission checklist:**

1. **Right problem type:** Does every clause have at most two literals, or are there non-2-SAT constraints?
2. **Variables and literals:** Two opposing nodes per variable, consistent positive/negative encoding?
3. **Graph:** Does `(a∨b)` emit both `¬a→b` and `¬b→a`?
4. **Reversed graph:** Did you reverse edge directions, without confusing it with node negation?
5. **Pass 1 DFS:** Does it cover all `2n` nodes and record genuine **finish order**?
6. **Pass 2 DFS:** Does it run on the reversed graph in decreasing finish order?
7. **Contradiction check:** For every variable, `SCC(true)!=SCC(false)`?
8. **Assignment recovery:** Does the ID comparison sign match **your own code's SCC numbering order**?
9. **SAT witness:** Does the returned assignment actually satisfy every clause of the original input?
10. **Edge cases:** `n=0`, no clauses, unit clauses, tautologies, duplicate clauses, self-loops, out-of-range literals?
11. **Resources:** `O(n+m)` time/space, iterative DFS for deep chains, avoiding `O(n²)` adjacency matrices?
12. **Independent verification:** Checked SAT/UNSAT and witnesses against brute force on tiny formulas, not just comparing two SCC solvers sharing the same bug?

**Completion criteria:** You can encode 2-CNF into an **implication graph**, create two nodes per variable, compute **SCCs via Kosaraju**, detect contradictions between literals and their negations, recover a satisfying assignment via the **topological order of the SCC condensation DAG**, explain why the criterion is both necessary and sufficient, and verify a Java 17+ implementation against an independent brute-force oracle.
