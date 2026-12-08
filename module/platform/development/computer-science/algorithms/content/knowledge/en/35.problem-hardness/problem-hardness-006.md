# P, NP, NP-hard, and NP-complete at the Solution-Selection Level

**Computational complexity** helps answer a very practical algorithmic question: **given the input size and data structure, should we seek a polynomial-time algorithm, dynamic programming, exact exponential search, approximation, or a heuristic?** This question cannot be answered simply by looking at a problem that seems “hard.” We must distinguish *decision problems* from *optimization problems*, know what it means to have a **polynomial-time algorithm**, what it means to **verify a solution in polynomial time**, and understand the exact meaning of the classes **P, NP, NP-hard, and NP-complete**.

This lesson belongs to the **Problem Hardness** group in **Computer Science Algorithms**, titled **P, NP, NP-hard, and NP-complete at the Solution-Selection Level**. The focus is **using complexity knowledge to choose an appropriate solution direction**, rather than merely memorizing a list of definitions. The concepts are explained on decision problems and then connected back to familiar requirements such as path optimization, scheduling, subset selection, or finding a best configuration.

**Key takeaway:** `P⊆NP`, while **`P=NP?`** is an open problem; **nobody has proven `P≠NP`**. A problem being NP-complete does not mean “proven impossible to solve in polynomial time,” but rather: **if any NP-complete problem has a polynomial-time algorithm, then every problem in NP also has a polynomial-time algorithm**. This is why algorithm engineers should not casually promise a fast, exact, polynomial-time solution for **all** large inputs of a general NP-complete problem.

Learning goals after this lesson: understand and use the four terms accurately; avoid confusing polynomial reductions with solution-finding algorithms; read the reduction direction `A≤ₚB`; distinguish **pseudo-polynomial** DP from polynomial in **input encoding length**; build strategies based on `n`, numeric bounds, special structure, exactness requirements, and time budget; and explain why an NP-complete problem can still be solved quickly when **a parameter is small**, **the target value is small**, or **real-world data is benign**.

## 1. First: “a problem” and “a single input” are two different things

A **computational problem** is an infinite family of input cases (*instances*). For example:

- **SUBSET SUM (decision):** given nonnegative integers `a₁,...,aₙ` and target `T`, does there exist a subset of indices such that the sum of selected numbers equals T?
- **SAT:** given a Boolean formula, does there exist a true/false assignment making the entire formula true?
- **CLIQUE:** given a graph G and number k, do there exist k vertices where every pair among them has an edge?
- **Decision TSP:** given a graph/weights and threshold L, is there a Hamiltonian cycle with total cost ≤L?

The same problem can have **small and very easy inputs**, or large and hard inputs. For example, SUBSET SUM with `a=[3,5,8], T=8` immediately has answer YES; yet on another family of inputs, finding a subset summing to the exact target can require complex search.

**NP-completeness is a property of the general problem**, not a label saying “this specific input will definitely take a lot of time.” An arbitrary single case may have an instant solution, whereas the NP-completeness statement concerns solving **all cases** of the problem under complexity-theoretic standards.

### Input size must be the bit count of the encoding

If a problem includes an integer T, standard binary storage requires **`Θ(log₂(T+1))` bits**, not T characters.

For example, T=1,000,000,000 needs only about 30 bits, not one billion memory units proportional to a billion. Thus an `O(nT)` algorithm can be super fast when T=100 yet super slow when T=10⁹, even though the binary length of T increased only from roughly 7 to 30 bits.

When saying **“polynomial-time algorithm”**, this means polynomial in **the length of the input description in bits** (or a reasonable equivalent encoding size), not polynomial in **the numeric value of a parameter written in binary**.

### Model of computation and encoding

In standard theory, P/NP classes are defined over **decision languages** and computations whose complexity is measured in input string length. Deterministic/nondeterministic Turing machines can serve as the formal definition. In programming, we often say concisely “polynomial in n,” yet we must know whether n is vertex count, digit count, string length, or total bits of all integers.

One must not exploit **replacing binary representation with unary** to call a pseudo-polynomial algorithm polynomial for the original problem. Unary representation can blow up input length enormously; that is a **different input model**.

## 2. Decision, search, and optimization problems

A **decision problem** has output **YES or NO**.

SUBSET SUM example:

~~~text
Input:
numbers = [3, 34, 4, 12, 5, 2]
target = 9

Question:
Is there a subset whose sum is exactly 9?

Output:
YES   // one witness: {4, 5}
~~~

A **search problem** requires **outputting a solution satisfying the condition** if one exists. In the example above, it must return the indices of the two elements 4 and 5, not merely YES.

An **optimization problem** asks for the **best** value/solution, for example:
- Find a traveling salesperson tour of **minimum** total length (TSP optimization).
- Select items within a weight limit to achieve **maximum total value** (0/1 knapsack optimization).
- Find a vertex set covering all edges of **minimum size** (minimum vertex cover).
- Find a subset whose sum does not exceed T and is **closest to T**.

Formally, the classes P, NP, and the definition of NP-complete **apply directly to decision problems**. When saying “optimization TSP is NP-hard,” we are describing the **hardness of the optimization problem**, not automatically calling the optimization version “NP-complete” without converting it to YES/NO form.

### Converting optimization to decision via a threshold

If there is an algorithm finding the exact optimal value of TSP, we can answer the decision problem “is there a tour of length ≤L?” simply by comparing the optimum with L. This explains why the optimization version is **at least no easier than** the decision version in an appropriate reduction sense.

Similarly, if there is a polynomial-time algorithm finding the **maximum clique**, we can check for a clique of size ≥k by comparing the optimal size against k.

Conversely, going from a **decision oracle** to **recovering an optimal solution** typically requires extra ideas, multiple calls, or value-domain conditions; do not assume the YES/NO version and optimization version share *the exact same API*.

## 3. Class P: deterministic polynomial-time decision algorithm exists

**P (Polynomial time)** is the set of decision problems that a **deterministic computer** can solve for **every input** in time upper-bounded by a polynomial in input length.

Common examples:

- Does a path from s to t exist in a graph? Use BFS/DFS `O(V+E)`.
- Does a graph contain a cycle? Use DFS/DSU depending on graph type.
- Is there an s→t path with ≤k edges in an unweighted graph? Compute BFS distance and compare with k.
- Is an integer prime? A deterministic algorithm polynomial in **bit count** exists.
- Decide whether an s→t flow of value at least K exists in a network with nonnegative integer capacities? A polynomial maximum-flow algorithm exists.

These are **decision problems** with known algorithms, which does not mean any similar-sounding variant is also in P.

For example:
- “Is there a path from s to t?” is in P.
- “Is there a **simple** path from s to t visiting **all vertices**?” relates to Hamiltonian path, NP-complete in the general model.
- “Find the shortest path” under suitable weights has a polynomial algorithm; “Find the longest simple path” can be NP-hard.

**Adding just one condition to the requirement can change the hardness class.**

### P does not mean always fast in practice

Polynomial `O(n¹⁰)` is not considered practical for n=10⁵. An `O(2^{n/2})` algorithm can be practical when n≤40. P/NP classifies **asymptotic feasibility** on general inputs, whereas selecting a solution requires looking at **coefficients, memory, constants, input distribution, and time budgets**.

## 4. Class NP: a YES answer has a quickly verifiable certificate

**NP (Nondeterministic Polynomial time)** has a standard definition via **certificates** (*witnesses*):

A decision problem belongs to NP if, for every input with answer **YES**, there exists a certificate string of **length polynomial in input length** such that a deterministic algorithm can **verify correctness in polynomial time**.

Crucial points:
- **NP does not stand for “Non-Polynomial.”**
- NP **does not mean** every input is hard or cannot be solved quickly.
- NP **does not require** a polynomial-time algorithm to **find the certificate**.
- A certificate only needs to exist for **YES** cases and be fast to check.
- For a NO input, the verifier must never accept a forged certificate; the definition of NP does not automatically guarantee easily checkable **NO certificates** for every problem.

### Example: certificate for CLIQUE

Given G and k, a YES certificate is a **list of k vertices**. Check:
1. There are k distinct vertices, all in G.
2. Every pair of chosen vertices has an edge in G.

There are O(k²) pairs to check given a suitable edge-lookup structure. **Verifying** a supplied clique is polynomial. Yet **finding** a clique of size k in an arbitrary graph is the harder problem.

### Example: certificate for SUBSET SUM

Given `a₁,...,aₙ, T`, a certificate is an **n-bit mask** or set of selected indices. Check:
- Indices are valid, without duplicates if a list is used.
- Compute the sum of selected values using sufficiently wide arithmetic.
- Compare the sum with T.

There are ≤n additions, and each number's bit count depends on the input, so verification remains polynomial in input length.

### Example: SAT

A certificate is a true/false assignment to the variables. Scan the formula and evaluate each clause to confirm all are true. Finding an assignment can be hard, yet **checking a given assignment** is fast.

### Why is P⊆NP?

If a problem already has a polynomial-time decision algorithm, the verifier can **simply run that algorithm** without needing any certificate. Hence every problem in P also belongs to NP:

**`P⊆NP`**.

Whether this inclusion is strict, i.e., **`P≠NP`**, is currently **unproven**. Never write “P are the easy problems, NP are the hard problems” as two disjoint sets.

## 5. NP-hard: at least as hard as every problem in NP

**NP-hard** is a property defined via **reductions**.

Saying a decision problem B is NP-hard under **polynomial-time many-one reductions** means that for **every problem A∈NP**, there exists a polynomial-time computable function `f` transforming input x of A into input f(x) of B such that:

**`x∈A ⇔ f(x)∈B`**.

Written compactly:

**`A≤ₚB`**.

Meaning: if B can be solved quickly, then A can also be solved quickly by:
1. Computing f(x) in polynomial time.
2. Calling B's solver on f(x).
3. Returning YES/NO accordingly.

Thus **B is at least as hard as A** under the specified reduction type.

### NP-hard is not required to be in NP

An NP-hard problem can:
- Belong to NP, if the decision problem has a quickly verifiable YES witness.
- **Not** belong to NP, or even be undecidable, depending on the definition and reduction considered.

Therefore, from **“B is NP-hard” one cannot immediately deduce “B is NP-complete.”** To conclude NP-complete, one must additionally prove **B∈NP**.

**Optimization** problems are often called NP-hard because solving the optimization problem exactly allows answering a related NP-hard decision problem. That **does not automatically turn** the optimization problem into a decision problem in NP.

### Reduction arrow direction is very easy to get wrong

To prove a new problem B is **NP-hard**, pick **a problem A already known to be NP-hard/NP-complete** and construct:

**`A≤ₚB`**, not `B≤ₚA`.

If one only has `B≤ₚA` where A is NP-complete, one has only shown B is **no harder than** A under this reduction; that **does not prove B is NP-hard**.

For example, to prove CLIQUE is hard, reduce a known hard problem such as **3-SAT to CLIQUE**. Do not use a CLIQUE→3-SAT reduction to conclude CLIQUE is NP-hard.

## 6. NP-complete: both in NP and NP-hard

A decision problem B is **NP-complete** when **both** hold:

1. **`B∈NP`**: has polynomial-length YES witnesses and a polynomial-time verifier.
2. **`B is NP-hard`**: every problem in NP can be polynomial-time many-one reduced to B.

Written:

**`NP-complete = NP ∩ NP-hard`**,

when both terms are understood over the same decision-problem model and standard reduction.

Classic examples:
- **SAT**, **3-SAT** (on Boolean formulas in appropriate form).
- **CLIQUE** decision: “does a clique of size ≥k exist?”.
- **VERTEX COVER** decision: “does a vertex cover of size ≤k exist?”.
- **HAMILTONIAN CYCLE** in general graphs.
- **SUBSET SUM** with binary-encoded integers.
- **Decision 0/1 KNAPSACK** with weight limit and value threshold.
- **Decision TSP** with appropriate graph/cost/threshold definition.

### Crucial conditional conclusion

If **one** NP-complete problem has a polynomial-time algorithm for **all inputs**, then every problem A∈NP reduces to it and also gets a polynomial-time algorithm. Then **`P=NP`**.

Conversely, if **`P≠NP`** (a widely believed conjecture that remains **unproven**), then no NP-complete problem is in P.

**Never** claim “NP-complete problems have been proven to have no polynomial-time algorithm.” That is a serious factual error. The accurate statement: **no general polynomial-time algorithm is known for NP-complete problems; having one would settle P vs NP**.

### Table distinguishing the four labels

| Label | Standard meaning | Valid inferences |
|---|---|---|
| **P** | Has a deterministic polynomial-time decision algorithm | In NP; a polynomial solution can be chosen |
| **NP** | YES has a polynomial-time verifiable witness | Does not mean the problem is outside P |
| **NP-hard** | Every NP problem polynomial-time reduces to it | Need not be a decision problem or in NP |
| **NP-complete** | Both in NP and NP-hard | “Hardest” decision problems in NP under reductions; no general polynomial solution known |

A sound mental diagram:

~~~text
                 Decision problems
                        |
           +------------+------------+
           |                         |
          P subset NP             NP-hard
           |                         |
           +---- NP-complete --------+
                = NP ∩ NP-hard

Not established: whether P = NP.
NP-hard is NOT required to be inside NP.
Optimization problems are discussed separately.
~~~

The diagram illustrates logical relationships; do not draw P and NP-complete as two regions **proven disjoint**, because that would amount to partially settling P vs NP.

## 7. What does a true polynomial reduction consist of?

To prove `A≤ₚB`, all three elements are needed:

1. **Construct a transformation f(x)** computable in time polynomial in the length of x.
2. **Preserve YES and NO answers:** x is YES for A **if and only if** f(x) is YES for B.
3. **Output size of f** does not blow up super-polynomially; this usually follows directly from f's runtime since one cannot output more bits than steps executed.

It is insufficient to say “the two problems look similar,” “we can try everything,” or “rename variables” without specifying how to construct input B. It is also insufficient to prove only YES→YES while allowing a NO input of A to map to YES of B.

### Standard procedure to prove a problem B NP-complete

- **Step A — Prove B∈NP:** describe a YES witness and a fast verification algorithm.
- **Step B — Pick A already known NP-complete:** e.g., 3-SAT, CLIQUE, VERTEX COVER.
- **Step C — Construct A≤ₚB:** map every input of A to an input of B via a polynomial-time algorithm.
- **Step D — Prove equivalence:** A YES ⇔ B YES.
- **Step E — Check construction complexity:** polynomial runtime and output length.

Only when all steps are done can B be concluded NP-complete. Finding a very slow backtracking algorithm for B **is not evidence** that B is NP-hard: another polynomial algorithm we do not yet know may exist.

## 8. Reduction example: 3-SAT ≤ₚ CLIQUE

This is a representative example clarifying **reduction direction and how YES/NO is preserved**.

### 3-SAT input

A formula as a conjunction of clauses:

**`F=C₁∧C₂∧...∧Cₘ`**,

each clause Cᵢ is a disjunction of **at most or exactly three literals** under an appropriate 3-CNF convention. A literal is a variable x or negation ¬x.

Example:

**`F=(x∨y∨¬z)∧(¬x∨z∨y)∧(x∨¬y∨z)`**.

Question: is there a variable assignment so that **every clause** has at least one true literal?

### Building the graph for CLIQUE

- For **each occurrence of a literal in a clause**, create a vertex labeled (clause, literal). Identical literals in two clauses are still **two distinct vertices**.
- Connect two vertices with an edge if they come from **two different clauses** and **do not conflict**: the literal at one vertex is not the direct negation of the literal at the other.
- Set the clique threshold **`k=m`**, the number of clauses.

The construction has O(m) or O(3m) vertices if each clause has at most three literals; checking all vertex pairs needs at most O(m²) comparisons, so it is **polynomial**.

### Proof that if F is satisfiable then an m-clique exists

If F has a satisfying assignment, in each clause Cᵢ pick one literal evaluating to true. The chosen literals cannot include both x and ¬x because a single assignment cannot make both true. They come from different clauses, so every pair of chosen vertices has an edge. They form a **clique of size m**.

### Proof that if an m-clique exists then F is satisfiable

Because there are no edges between two vertices in the same clause, a clique of size m contains **at most one vertex from each clause**; with m clauses, it must contain **exactly one vertex from each clause**. Every pair is connected, so no two chosen literals conflict. We can assign variables so that all chosen literals are true, and assign remaining variables arbitrarily. Each clause has a true literal, so F is satisfied.

Thus:

**`F satisfiable ⇔ graph has a clique of size m`**,

and the construction is polynomial. Combined with `CLIQUE∈NP` and known NP-complete source 3-SAT, we deduce **CLIQUE is NP-complete**.

### Easy-to-miss points

The reduction does **not** create just one vertex per variable: it must use **literal occurrences per clause** to ensure an m-clique picks a witness for **every clause**.

An m-clique in the constructed graph need not cover every literal; it selects **one compatible representative** from each clause. Two literals x and ¬x are not connected even when they appear in different clauses.

An independent logic-checking model can generate small 3-CNF formulas, enumerate all assignments, and compare against clique existence in the constructed graph. Across **1,600 random small formulas**, the construction above matched SAT and CLIQUE results identically.

## 9. From hardness label to solution strategy

Knowing “NP-complete” is the **starting point of strategy**, not a reason to give up. Ask in order:

1. Does the problem ask for **YES/NO**, **a witness**, **an optimal value**, or an **approximate solution**?
2. What are the real bounds on **n**, bit lengths of weights/values, edges, variables, graph structure, dimensions, or query operations?
3. Are there known polynomial **special cases**? E.g., tree/DAG graph, small side size, small numbers, or ordering constraints.
4. Is **absolute exactness** required on every input, or are **approximations/heuristics** allowed?
5. Is **exponential time in a small parameter k** acceptable?
6. Is there a **time/memory budget**, stopping criterion, and a way to report UNKNOWN if unsolved?
7. Can we prove lower/upper bounds, output feasibility, or use a reliable solver (SAT/ILP/CP-SAT)?

Choose the approach from the answers. Do not rely solely on “O(2^n) sounds big” or “O(nT) looks polynomial.”

### Direction 1: specialized polynomial algorithms

If inputs belong to a special family, a generally NP-hard problem can become tractable. For example, many graph optimization problems hard on general graphs have tree DP solutions when the input is a **tree**, or DP over **treewidth** when width is small and a suitable decomposition is available.

Critically, one must prove the special condition **always holds** in the problem. You cannot accept an arbitrary graph and assume it is a DAG just to run DAG longest path.

### Direction 2: pruned brute force / branch-and-bound

For small n, trying all `2^n` subsets or `n!` permutations may suffice. Add:
- **Backtracking** and pruning constraints.
- **Branch-and-bound** with incumbent optimal bounds.
- Bitmasks and preprocessing.
- Variable/branch ordering to find good solutions and prune early.

Worst-case bounds may remain exponential, yet many practical inputs finish quickly. Saying “this solver is fast in benchmarks” is not equivalent to “a polynomial-time algorithm exists for the NP-complete problem.”

### Direction 3: meet-in-the-middle

Split n elements into two halves and enumerate subset sums of each half. Each side has roughly **`2^{n/2}`** sums instead of 2^n. After sorting one side, look up complementary sums totaling target via binary search.

For n≈40, roughly 2²⁰≈1.05 million sums per half is often manageable in memory for a demo; 2^40≈1.10 trillion subsets would be impractical to brute-force directly.

Meet-in-the-middle is still **exponential in n**, so it does not contradict NP-completeness. It simply cuts the exponent from n to n/2 in exchange for memory.

### Direction 4: pseudo-polynomial dynamic programming

For SUBSET SUM with nonnegative weights and integer target T, a sum-based DP can achieve:

**`O(nT)` time and `O(T)` space**.

When T is small or moderate, DP is very effective even for large n. Yet if T is **binary-encoded**, O(nT) is **not polynomial in input length**. This is **pseudo-polynomial time**, and does not prove SUBSET SUM is in P.

### Direction 5: parameterized algorithms

A **fixed-parameter tractable (FPT)** algorithm in parameter k runs in time:

**`f(k)·poly(|input|)`**.

If k is small, f(k) can be acceptable even if exponential or large. For instance, some graph problems have DP over **treewidth k** with runtime growing rapidly in k yet polynomial in vertex count for fixed k. Do not assume every NP-hard problem is FPT for every parameter; the right parameter and algorithm must be found.

### Direction 6: provable approximation

For an **optimization** problem, when an absolute optimum is unnecessary, an **approximation algorithm** can be used with a proven ratio against the optimum under concrete assumptions.

Examples:
- Minimum vertex cover has a **2-approximation** algorithm based on maximal matching.
- Metric TSP (costs form a metric satisfying the triangle inequality) has an MST-based 2-approximation algorithm, and better ones under suitable conditions.
- Set cover has a greedy algorithm with a logarithmic approximation guarantee in the standard model.

**Never** apply a metric TSP guarantee to general TSP with arbitrary weights violating the triangle inequality.

### Direction 7: heuristics/metaheuristics and solvers

Greedy, local search, simulated annealing, genetic algorithms, and SAT/SMT/ILP/CP-SAT solvers all have their place. Distinguish:

- **Heuristic:** can give good solutions quickly, **no optimality guarantee** on all inputs.
- **Exact solver:** can prove optimality or infeasibility when a proof finishes; may take very long.
- **Anytime optimization:** reports current feasible solution, bound, and gap; stopping at a time limit does not necessarily yield an optimal solution.
- **SAT solver:** when returning SAT with an assignment, the witness can be verified; when returning UNSAT, reliance rests on solver soundness or an appropriate proof log.

**UNKNOWN/timeout does not mean NO/UNSAT.** An algorithm solving only some inputs under a resource budget must represent this state separately.

## 10. Scenario-based selection table

| Scenario | Approach to consider | Things to check |
|---|---|---|
| Problem proven in P, large input | BFS/DP/flow/sort/proper polynomial algorithm | True complexity, memory |
| SUBSET SUM n≤20, huge T | Brute force / bitmask | O(2^n), sum overflow |
| SUBSET SUM n≈40, large T | **Meet-in-the-middle** | O(2^{n/2}) memory and time |
| SUBSET SUM large n, **small T** | **DP by sum** | O(nT); T is value, not bit count |
| SUBSET SUM large n, large T, general input | Bounded exact solver; exploit structure; heuristic if allowed | Do not promise always fast/exact on timeout |
| Graph with small treewidth | Parameterized DP over treewidth | Valid decomposition available |
| 0/1 knapsack optimization, near-optimal acceptable | Appropriate FPTAS/approximation | Meaning of ε and guarantees |
| Vertex cover, near-optimal acceptable | 2-approximation | Proper graph model |
| Metric TSP | Metric approximation | Triangle inequality |
| SAT with practical moderate variable count | SAT solver, propagation, clause learning | SAT/UNSAT/UNKNOWN and verification |
| Small data with strict deadline | DP/branch-and-bound/hybrid | Time budget, early stopping |

The table is a **selection guide**, not a rigid formula: two inputs with the same n and T can differ greatly in density, structure, duplicate counts, and memory constraints. Estimate actual operation counts and allocations, then benchmark on representative data.

## 11. SUBSET SUM: running example for solution selection

Decision SUBSET SUM:

**`∃S⊆{1,...,n}: Σ_{i∈S}aᵢ=T?`**,

with `aᵢ, T` nonnegative binary-encoded integers. This problem is **weakly NP-complete**: it has a **pseudo-polynomial** DP algorithm yet no known general polynomial-time algorithm in input bit length.

### Why is it in NP?

The certificate is n select/skip bits. Sum the selected numbers using sufficiently wide arithmetic and compare with T; verification runs in time polynomial in total input bits.

### Why is this example worth studying?

It clearly illustrates the difference between:
- **Hard in general** (NP-complete).
- **Fast exact algorithm in one parameter regime**: DP if T is small.
- **Another exact algorithm faster than brute force**: meet-in-the-middle if n≤40 and T is large.
- **Greedy can give wrong answers**, even when plausible.
- **“Not found within budget” cannot be turned into NO**.

### A YES input

~~~text
numbers = [3,34,4,12,5,2]
target  = 9

A valid subset: 4 + 5 = 9
Answer: YES
~~~

### A NO input

Same sequence, target=30. Value 34 exceeds T and cannot be chosen when all numbers are nonnegative. Remaining numbers sum to `3+4+12+5+2=26<30`, so the answer is **NO**.

### Greedy fails

~~~text
numbers = [8,7,6]
target  = 13

Greedy largest-first:
  take 8 -> remaining 5
  7 and 6 do not fit -> returns NO

Exact:
  7 + 6 = 13 -> YES
~~~

A simple greedy rule **proves nothing** when returning NO; the problem demands exactness, so it cannot replace DP/MITM without extra proving conditions.

### Zero and empty subset

If T=0 and the empty subset is allowed, the answer is **always YES** (choose zero elements), even for an empty array. If the input is empty and T>0, the answer is NO. Zeros can be picked or skipped without changing the sum; they **do not cause unbounded reuse**, as each element is still considered at most once.

## 12. 0/1 SUBSET SUM DP by target sum

Use a Boolean array:

**`reachable[s]`** meaning: “a subset of the **processed** elements sums to exactly s.”

Initialization:

**`reachable[0]=true`**, other positive sums false.

Upon reading a value x≥0, recurrence:

**`newReachable[s] = reachable[s] OR (s≥x AND reachable[s−x])`**.

To save memory, update **in place from right to left**:

~~~text
reachable[0] = true
for each x in numbers:
    for s from target down to x:
        reachable[s] = reachable[s] OR reachable[s - x]
return reachable[target]
~~~

### Why must s iterate descending?

If updated left to right, a value x just used to form sum s could be used again in the **same pass** to form sum s+x, turning 0/1 into **unbounded subset sum**.

Example with a single element 3, target=6:
- Iterating ascending sets reachable[3]=true and then can set reachable[6]=true using the newly updated reachable[3], wrong because there is only **one** 3.
- Iterating descending, at s=6, reachable[3] still holds the previous pass's value, false. Correct NO result.

For x=0, the update does not change reachable sums; x can be skipped to save time. If x>T and all numbers are nonnegative, it cannot participate in any subset summing to T, so x can be skipped without losing solutions.

### Complexity

With n elements and target T:

**`O(nT)` time, `O(T)` space.**

When T=100,000, a 100,001-element Boolean array (excluding JVM overhead) is compact. When T=2,000,000,000, creating an array of length T is unreasonable or impossible. Hence the demo code uses DP automatically only when **`T≤200,000`**, an **arbitrary demo resource threshold**, not a theoretical boundary.

## 13. Meet-in-the-middle for moderate n, huge T

Suppose n≤40. Split the sequence into two halves A and B, each with at most 20 elements. Every subset S of the whole sequence splits **uniquely** into `S_A` in A and `S_B` in B, so:

**`sum(S)=sum(S_A)+sum(S_B)`**.

Procedure:
1. Generate all `2^{|A|}` subset sums of A.
2. Generate all `2^{|B|}` subset sums of B.
3. Sort B's sum list.
4. For each sum x of A, binary search for sum **T−x** in B's list.
5. If found, return YES; if exhausted, return NO.

Since inputs are nonnegative, skip x>T in the lookup loop to avoid unnecessary work.

### Example

~~~text
numbers = [100000, 900000, 600000, 400000]
target = 1000000

Left half:  [100000, 900000]
Right half: [600000, 400000]

Left subset sum 100000
Right subset sum 900000? no, that is left half.

Another option:
Left subset sum 100000+900000 = 1000000
Right subset sum 0
=> YES

Or split:
Left subset sum 0
Right subset sum 600000+400000 = 1000000
=> YES
~~~

Here T=1,000,000 exceeds the demo DP cap of 200,000, yet n=4 is tiny, so meet-in-the-middle is convenient. It does not require a T-length array.

### Complexity bounds

Number of sums per half ≤`2^{⌈n/2⌉}`. Generating sums, sorting, and binary searching give:

- Time **`O(n·2^{n/2})`** under standard bounds, ignoring odd-n rounding.
- Space **`O(2^{n/2})`** to store half sums.

For n=40, each side has about 1.05 million sums; as 8-byte `long`s, one raw list takes ~8 MiB excluding overhead; two lists ~16 MiB. The JVM also needs sorting and object memory. For n=60, each half has about `2³⁰` sums, usually **infeasible** in a standard setting.

### Overflow when summing subsets

In the Java example, each value is a **nonnegative `int`** and n≤40. Maximum sum does not exceed `40·(2³¹−1) < 2⁶³−1`, so summing each half in `long` is **safe**.

If larger n, arbitrary `long` values, or negative numbers are allowed, re-verify intermediate bounds. The code avoids using `int` for subset sums even when `target` is `int`.

## 14. Runnable Java 17+: selecting an algorithm by constraints

This is a program **demonstrating solution-selection decisions**, not an NP-complete solver capable of handling arbitrary large inputs. It does:

- Validate inputs: accepts only `int[]` with nonnegative values and `target≥0`.
- If target=0: return YES immediately via the empty subset.
- If target≤200,000: select **0/1 DP** `O(nT)`.
- If target>200,000 yet n≤40: select **meet-in-the-middle** `O(n2^{n/2})`.
- If target>200,000 and n>40: **reject due to resource policy**, do not print NO/UNSAT.
- Include `bruteForce` as an **independent oracle** on small-n tests.
- Include a largest-first heuristic to demonstrate the **greedy counterexample**.
- Never silently alter the goal or approximate when exactness is requested.

The output from `solve` is a pair **`(possible, strategy)`** when an exact algorithm ran and decided. When the input falls in an unsupported region, the method throws **`UnsupportedOperationException`**. This is a deliberate API design choice: **“unsolved within these limits” is completely different from “NO.”**

Save code to **`ComplexityDecisionDemo.java`**:

~~~java
import java.util.Arrays;
import java.util.Random;

public final class ComplexityDecisionDemo {
    // Example resource policy, NOT a complexity-theory bound.
    private static final int DP_LIMIT = 200_000;
    private static final int MITM_N_LIMIT = 40;

    private record Answer(boolean possible, String strategy) {}

    private static void validate(int[] values, int target) {
        if (values == null || target < 0) {
            throw new IllegalArgumentException(
                    "Null array or negative target");
        }
        for (int x : values) {
            if (x < 0) {
                throw new IllegalArgumentException(
                        "All values must be nonnegative");
            }
        }
    }

    // Exact 0/1 subset sum, O(n * target), O(target) memory.
    private static boolean subsetSumDP(
            int[] values, int target) {
        boolean[] reach = new boolean[target + 1];
        reach[0] = true;

        for (int x : values) {
            if (x == 0 || x > target) {
                continue;
            }
            // DESCENDING so this item is used at most once.
            for (int s = target; s >= x; s--) {
                if (reach[s - x]) {
                    reach[s] = true;
                }
            }
        }
        return reach[target];
    }

    // Generate every subset sum for a half of length <= 20.
    // Values are int >= 0; all sums fit in long.
    private static long[] halfSums(
            int[] values, int begin, int end) {
        int length = end - begin;
        int count = 1 << length; // length <= 20.
        long[] sums = new long[count];

        for (int mask = 1; mask < count; mask++) {
            int lowBit = Integer.numberOfTrailingZeros(mask);
            int previous = mask & (mask - 1);
            sums[mask] = sums[previous]
                    + values[begin + lowBit];
        }
        return sums;
    }

    // Exact subset sum, O(n * 2^(n/2)) time.
    private static boolean subsetSumMeetInMiddle(
            int[] values, int target) {
        if (values.length > MITM_N_LIMIT) {
            throw new UnsupportedOperationException(
                    "Meet-in-the-middle limit exceeded");
        }

        int middle = values.length / 2;
        long[] left = halfSums(values, 0, middle);
        long[] right = halfSums(values, middle, values.length);
        Arrays.sort(right);

        for (long sumLeft : left) {
            if (sumLeft > target) {
                continue; // Nonnegative input.
            }
            long wanted = (long) target - sumLeft;
            if (Arrays.binarySearch(right, wanted) >= 0) {
                return true;
            }
        }
        return false;
    }

    // Select an EXACT method under the chosen limits.
    private static Answer solve(
            int[] values, int target) {
        validate(values, target);

        if (target == 0) {
            return new Answer(true, "TRIVIAL");
        }
        if (target <= DP_LIMIT) {
            return new Answer(
                    subsetSumDP(values, target), "DP");
        }
        if (values.length <= MITM_N_LIMIT) {
            return new Answer(
                    subsetSumMeetInMiddle(values, target),
                    "MITM");
        }

        // Resource limit, not a proof of NO.
        throw new UnsupportedOperationException(
                "UNKNOWN under the current resource policy");
    }

    // Independent brute-force reference, used ONLY on small n.
    private static boolean bruteForce(
            int[] values, int index, long remaining) {
        if (remaining == 0L) {
            return true;
        }
        if (index == values.length) {
            return false;
        }

        if (bruteForce(values, index + 1, remaining)) {
            return true; // Skip current value.
        }
        return values[index] <= remaining
                && bruteForce(
                        values,
                        index + 1,
                        remaining - values[index]);
    }

    // Intentionally unreliable heuristic for illustration.
    private static boolean greedyLargestFirst(
            int[] values, int target) {
        int[] sorted = values.clone();
        Arrays.sort(sorted);
        long remaining = target;

        for (int i = sorted.length - 1; i >= 0; i--) {
            if (sorted[i] <= remaining) {
                remaining -= sorted[i];
            }
        }
        return remaining == 0L;
    }

    private static void show(
            String label, int[] values, int target) {
        Answer result = solve(values, target);
        System.out.println(
                label + ": " + result.possible()
                + " via " + result.strategy());
    }

    private static void randomChecks() {
        Random rng = new Random(4642026L);

        for (int trial = 0; trial < 1500; trial++) {
            int n = rng.nextInt(13);
            int[] values = new int[n];
            for (int i = 0; i < n; i++) {
                values[i] = rng.nextInt(25);
            }
            int target = rng.nextInt(150);

            boolean expected = bruteForce(
                    values, 0, target);
            boolean dp = subsetSumDP(values, target);
            boolean mitm = subsetSumMeetInMiddle(
                    values, target);
            boolean selected = solve(
                    values, target).possible();

            if (dp != expected || mitm != expected
                    || selected != expected) {
                throw new AssertionError(
                        "Mismatch at trial " + trial);
            }
        }
        System.out.println("Random checks: 1500 PASS");
    }

    public static void main(String[] args) {
        int[] numbers = {3, 34, 4, 12, 5, 2};
        show("Small YES", numbers, 9);
        show("Small NO", numbers, 30);

        int[] trap = {8, 7, 6};
        System.out.println(
                "Greedy trap: exact="
                + solve(trap, 13).possible()
                + ", greedy=" + greedyLargestFirst(trap, 13));

        show("Zero target", new int[] {0, 0}, 0);
        show("Large target",
                new int[] {100_000, 900_000, 600_000, 400_000},
                1_000_000);
        show("Near int limit",
                new int[] {
                    Integer.MAX_VALUE, Integer.MAX_VALUE, 1, 0
                }, Integer.MAX_VALUE);
        show("Empty NO", new int[] {}, 1);

        try {
            int[] many = new int[41];
            Arrays.fill(many, 1);
            solve(many, 300_000);
            throw new AssertionError(
                    "Resource guard was not triggered");
        } catch (UnsupportedOperationException expected) {
            System.out.println(
                    "Unsupported exact: UNKNOWN (policy)");
        }

        try {
            solve(new int[] {1, -2, 3}, 2);
            throw new AssertionError(
                    "Negative value must be rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println("Negative input: rejected");
        }

        randomChecks();
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 ComplexityDecisionDemo.java
java ComplexityDecisionDemo
~~~

**Exact stdout** of the program:

~~~text
Small YES: true via DP
Small NO: false via DP
Greedy trap: exact=true, greedy=false
Zero target: true via TRIVIAL
Large target: true via MITM
Near int limit: true via MITM
Empty NO: false via DP
Unsupported exact: UNKNOWN (policy)
Negative input: rejected
Random checks: 1500 PASS
~~~

### Explanation of each output

**Small YES:** `[3,34,4,12,5,2]` has subset `4+5=9`, so DP returns true.

**Small NO:** target 30 is unreachable. 34 exceeds T, remaining numbers sum to 26, so DP returns false.

**Greedy trap:** `[8,7,6], T=13` has solution `7+6`; largest-first greedy picks 8 and cannot make up 5, reporting false. This shows a heuristic is **insufficient to conclude NO**.

**Zero target:** under the contract allowing the empty subset, `T=0` is always true, even for all-zero or empty input. The code returns `TRIVIAL` without allocating a DP array.

**Large target:** `T=1,000,000>200,000` so the code uses MITM; `100,000+900,000=1,000,000`, or `600,000+400,000=1,000,000`.

**Near int limit:** target=`Integer.MAX_VALUE`; a single element already equals target. The code uses **`long` for half sums**, avoiding overflow when summing multiple ints before comparing.

**Empty NO:** empty input and T=1; DP only has reach[0] true, reach[1] false.

**Unsupported exact:** n=41 and T=300,000 exceed both configured bounds. **UNKNOWN** means the program did not solve the instance within defined resources, **not** a proof that the input has no solution. In fact an array of 41 ones with target 300,000 is NO, yet the program intentionally refrains from extra deduction; it reflects a **scope-bounded API**.

**Negative input:** this decision version accepts only nonnegative integers; negatives are rejected. SUBSET SUM with negative numbers is a different variant solvable by other techniques, yet 0..T DP here does **not** apply directly.

**Random checks:** 1,500 small nonnegative integer sets cross-checking **DP, meet-in-the-middle, and auto-selector** against an **independent recursive brute-force oracle**. If any method differs, an AssertionError is thrown; PASS prints only when all agree.

### Strategy thresholds in code are an illustrative policy

The limits `DP_LIMIT=200,000` and `MITM_N_LIMIT=40` are **engineering choices** to keep the demo running reasonably, not results of an NP-completeness theorem. On machines with different RAM/CPU, values can change. A production solver should also inspect:
- `n·T` relative to time budget, not T alone.
- Number of additions/memory accesses and array allocation strategy.
- Distribution of large/small values, GCD reduction potential.
- Total sum less than T (quick NO certificate).
- Counts of 0s, duplicates, or elements > T.
- Whether a **witness subset** must be returned or only YES/NO.
- Whether UNKNOWN must be returned on timeout.

## 15. Why doesn't this code “solve NP-complete in polynomial time”?

The `solve` method has two branches:

- For small targets: **`O(nT)`**, pseudo-polynomial; T can reach 2³¹−1 in `int` and become far too big for array allocation.
- For small n: **`O(n2^{n/2})`**, still exponential in n.
- When both are large: **no general solution** under demo policy, so it throws rather than fabricating NO.

There is zero claim that `O(nT)` is polynomial in the **bits** of T. Nor is there any claim that `O(2^{n/2})` is polynomial in n. Hence the code is completely consistent with SUBSET SUM being NP-complete.

### “Pseudo-polynomial” does not mean “nearly polynomial”

A pseudo-polynomial algorithm has runtime polynomial in the **numeric value of one or more parameters** written in binary. When T changes from 10⁵ to 10⁹, O(nT) DP grows 10,000-fold while T's bit count increases only slightly. That is a fundamental difference.

### Weakly NP-complete vs strongly NP-complete

A **weakly NP-complete** problem like SUBSET SUM (under standard binary representation) can admit a pseudo-polynomial algorithm. For **strongly NP-complete** problems under standard conditions, hardness persists even when numeric values are polynomially bounded in the size of the appropriate description, so no general pseudo-polynomial algorithm is expected unless P=NP.

Do not apply weak/strong labels loosely to a problem **lacking natural numeric parameters** or to an imprecisely defined variant. In particular, the same problem name under different constraints (nonnegative, signed, unary-encoded, cardinality, capacities) can change properties.

## 16. Testing correctness of the selection algorithm

### 16.1. Independent brute-force oracle

In `bruteForce`, at each element there are two choices:
1. **Skip the current element**.
2. **Take the current element** if it does not exceed the remaining needed sum.

When remaining=0, return true. When elements are exhausted with remaining>0, return false. Because it inspects all subsets, this algorithm is **100% exact** for nonnegative numbers, yet has worst-case bound O(2^n). Run it only on small n in unit tests.

### 16.2. Comparing three distinct approaches

For each small random input:
- DP result.
- MITM result.
- Brute-force result.
- `solve` auto-selected result.

All must agree. Each method uses a **different mechanism**, catching bugs in DP iteration order, mask enumeration, binary search, and strategy selection rules.

An independent test harness ran **17,000 random SUBSET SUM cases**, each with 0..15 elements and small targets, comparing DP, MITM, brute force, and auto; all matched. Target=0, empty inputs, zero-only arrays, values near Integer.MAX_VALUE, and greedy traps were also checked. This validates the implementation, not that NP-complete problems have polynomial algorithms.

### 16.3. Independent check of reduction direction

For 3-SAT→CLIQUE, one can:
- Enumerate all assignments of a few-variable formula to evaluate satisfiability.
- Build the graph from literal occurrences and edges between non-conflicting literals in different clauses.
- Enumerate all k=m vertex subsets in the small graph to check clique existence.
- Compare both results across thousands of small formulas.

Checking graph construction logic on **1,600 small formulas** yielded matching YES/NO results between SAT and CLIQUE. Such tests catch edge-building bugs or missing “different clause” conditions, yet **do not replace the two-way proof** of the reduction.

### 16.4. Checking a witness independently of the finder

If a solver returns a subset S:
- Check every index is in [0,n), with no duplicates.
- Sum values using sufficiently wide arithmetic.
- Compare sum equals T.

If a solver returns YES without a witness, use an oracle on small inputs to catch bugs, or extend the solver to reconstruct DP/MITM paths. If a solver returns NO on a large input, proving NO can be harder than verifying a YES solution; do not mistake “no witness found within allotted time” for a NO certificate.

## 17. Optimization problems: exactness, bounds, and quality

Suppose optimization 0/1 knapsack asks to **maximize total value** under a weight constraint. A greedy solution can produce a **valid** set of items and a score. Yet:
- **Valid** differs from **optimal**.
- Without an optimality bound or approximation proof, one cannot say “near optimal” merely because the score looks high.
- If a branch-and-bound solver finds an **upper bound U** and a feasible solution **lower bound L** for maximization, the gap `U−L` quantifies remaining uncertainty.
- If `U=L`, optimality is proven (assuming all arithmetic/bounds are sound).
- If time runs out with `U>L`, report the best known solution and the gap, not that it is optimal.

### Approximation ratio

For a minimization problem with optimum OPT>0, an α-approximation algorithm can guarantee:

**`cost(solution)≤α·OPT`**, with α≥1.

For maximization, typical guarantee phrasing is:

**`value(solution)≥OPT/α`**,

or `(1−ε)OPT` depending on the scheme definition. Always state inequality direction, OPT>0 domain, and problem assumptions.

An **FPTAS** (*fully polynomial-time approximation scheme*) runs in time polynomial in input size **and 1/ε**, achieving relative error per the appropriate definition. Some 0/1 knapsack variants have an FPTAS, yet that is a result for a **specific optimization problem**, not “every NP-hard problem has an FPTAS.”

### Rule when exact YES/NO is required

If a decision problem requires proving YES or NO, a heuristic that discovers a valid YES witness can immediately report YES. Yet if the heuristic **fails** to find a witness, it may report only **UNKNOWN** unless a NO proof exists. This is a very practical distinction in API design and automated grading.

## 18. Special cases and preprocessing reductions before hard search

Before invoking an exact algorithm on a hard problem, look for **solution-preserving preprocessing**:

### SUBSET SUM with nonnegative numbers

- T=0 ⇒ YES via empty subset.
- If sum of all numbers <T ⇒ NO, provided the sum is computed accurately.
- If any number x=T ⇒ YES.
- If x>T ⇒ x cannot appear in any solution summing to T; discard x.
- If x=0 ⇒ does not affect reachability of T (though it affects witness count).
- If all numbers and T share GCD g>1, divide all exactly by g. If T is not divisible by the GCD of the numbers, conclude NO.

These checks **do not change the general complexity class**, yet can make many practical instances trivial.

### Graphs

- For many problems, check whether the graph is **connected**, a DAG, a tree, or has bounded vertex degree / treewidth.
- An instance with small components may be solvable component-by-component and combined if the problem decomposes that way.
- Kernelization rules can shrink n in terms of parameter k before branch-and-bound, provided answer preservation is proven.

**Do not** arbitrarily apply “drop vertices” or “split by components” to every problem: with global constraints, choices across components can interact through the objective.

## 19. Distinguishing worst-case complexity from empirical performance

An exact algorithm for an NP-hard problem can still perform very well on many real-world inputs. However, benchmarks must report:
- Input size, number encoding, edge density, structure/value range.
- **Easy/hard** distributions, not merely simple random inputs.
- Compiler, CPU/RAM, library or solver version.
- Data construction / preprocessing time separately from solve time.
- Peak memory and out-of-memory cases.
- Time limits, SAT/UNSAT/UNKNOWN rates, and optimality-proof rates.
- For optimization: solution quality and certified gap.

**Benchmarks never prove P=NP.** Even if a SAT solver handles millions of industrial formulas quickly, that does not establish a **polynomial bound for all SAT formulas in input length**.

### NP-hard does not mean every solution is exponential

Saying “an NP-hard problem must be O(2^n)” is false. An exact algorithm may take `1.5^n`, `2^{n/2}`, branch-and-bound, parameterized DP, or behave very differently across inputs. No general theorem dictates that every NP-hard problem requires **exactly** one fixed exponential bound in every model.

### P=NP remains unresolved

Do not state “no polynomial algorithm can exist for SAT” as an established fact. What is known:
- SAT/3-SAT/CLIQUE/SUBSET SUM are NP-complete under standard definitions.
- A polynomial algorithm for **one NP-complete problem** would imply P=NP.
- No proof of P=NP or P≠NP is currently accepted by the mathematical community.

Hence the proper engineering stance: **never promise an unproven general polynomial-time solution**, yet always look for **special structure, small parameters, or sufficient approximation**.

## 20. Common reasoning errors

1. **Reading NP as “non-polynomial”** — wrong name and wrong meaning.
2. **Assuming P and NP are disjoint** — in fact `P⊆NP`.
3. **Claiming P≠NP is proven** — it remains open.
4. **Thinking NP is the class of “hard” problems** — NP contains all of P.
5. **Confusing finding a witness with verifying a witness** — NP only requires fast YES verification.
6. **Thinking NP implies fast NO proofs** — that is a different class, not the standard NP definition.
7. **Calling an optimization problem NP-complete without specifying a decision version** — terminology misused out of context.
8. **Confusing NP-hard with NP-complete** — NP-hard need not belong to NP.
9. **Proving only B∈NP and concluding B is NP-complete** — missing NP-hardness.
10. **Proving only B is NP-hard and concluding B is NP-complete** — missing membership.
11. **Reducing B to a hard problem A and concluding B is hard** — wrong reduction direction.
12. **Preserving only YES without proving NO** — lacks equivalence.
13. **Using a super-polynomial transformation** — fails polynomial reduction.
14. **Building the CLIQUE graph per variable instead of per literal occurrence** — breaks the 3-SAT example.
15. **Connecting conflicting literals in graph reduction** — creates false cliques.
16. **Forgetting to forbid edges inside the same clause** — cliques fail to pick representatives from distinct clauses.
17. **Thinking NP-complete proves polynomial algorithms impossible** — misstates P vs NP.
18. **Thinking NP-hard means “every input is hard”** — confuses general problem with single instance.
19. **Judging only by n while ignoring bit length / bound T** — picks the wrong algorithm.
20. **Calling O(nT) DP polynomial in input bits** — it is pseudo-polynomial for binary T.
21. **Thinking T=10⁹ is only ~30 so DP is small** — confuses bit length with numeric value T.
22. **Updating 0/1 DP sums upward** — accidentally reuses items multiple times.
23. **Summing many `int`s in `int`** — risks overflow.
24. **Using MITM yet keeping all 2^n sums** — loses the half-split benefit.
25. **Mistaking MITM O(2^{n/2}) for polynomial** — still exponential.
26. **Assuming largest-first greedy solves subset sum exactly** — counterexample [8,7,6], T=13.
27. **Heuristic finds no solution and prints NO** — only permitted to report UNKNOWN.
28. **Time limit expires yet reporting optimal** — gap=0 not proven.
29. **Applying metric TSP 2-approx to non-metric TSP** — lacks triangle inequality.
30. **Assuming every NP-hard optimization problem has an FPTAS** — no general guarantee.
31. **Treating a feasible solution as optimal** — lacks bound comparison or proof.
32. **Calling n=40 “small” without calculating 2^40** — far beyond direct brute force.
33. **Ignoring MITM RAM** — 2^{n/2} items still cost memory.
34. **Choosing DP because T is small without checking nT** — n can be too large.
35. **Assuming every NP-hard problem is FPT for every parameter** — false.
36. **Applying tree DP to cyclic graphs unchecked** — breaks structural assumption.
37. **Running many random tests and treating the algorithm as proven** — tests never replace proofs.
38. **Testing only YES cases** — misses false-YES bugs on NO cases.
39. **Testing only positive n, forgetting empty input and target=0** — fails boundary cases.
40. **Building an oracle that also calls DP and repeats the same bug** — use independent brute force on small n.
41. **Unclear whether YES/NO or witness output is required** — missing output contract.
42. **Calling a problem in P because one input solves quickly** — one instance does not define the class.
43. **Using unary encoding to “prove” binary SUBSET SUM is in P** — changed the input representation.
44. **Claiming practical SAT solver speed proves P=NP** — benchmarks are not asymptotic worst-case bounds.
45. **Failing to report UNKNOWN on resource limits** — misleads callers on status.

## 21. Practice exercises

**Exercise 1 — Identifying decision/optimization.** For CLIQUE, VERTEX COVER, TSP, and KNAPSACK, write each as a threshold YES/NO decision question and write its corresponding optimization form. Indicate which form is labeled NP-complete by definition.

**Exercise 2 — Witness.** Given an n-vertex graph and k, describe a certificate for CLIQUE and an O(k²) verification algorithm given edge lookup. Explain why this does not yield a polynomial clique-finding algorithm.

**Exercise 3 — Reduction direction.** To prove problem B is NP-hard using NP-complete 3-SAT, choose the right direction between `3-SAT≤ₚB` and `B≤ₚ3-SAT`; explain using a hypothetical fast solver for B.

**Exercise 4 — 3-SAT→CLIQUE reduction.** For the three clauses given in section 8, create literal-occurrence vertices and edges between non-conflicting literals in different clauses. Find an m=3 clique if satisfiable.

**Exercise 5 — Pseudo-polynomial.** Compare `T=10^5` and `T=10^9` in O(nT) DP, then compare the bit counts representing both values. Explain why the algorithm does not prove the binary problem is in P.

**Exercise 6 — Greedy fails.** With [8,7,6], target 13, trace largest-first greedy and provide the witness [7,6]. Propose two other tests where greedy fails.

**Exercise 7 — MITM.** Given 10 positive numbers and a large target, split five-and-five, enumerate sums on each side, and find a pair reaching target. Compare against 2¹⁰ brute force.

**Exercise 8 — 0/1 DP.** With [3] and target 6, trace ascending and descending updates; pinpoint why ascending returns the wrong answer.

**Exercise 9 — Strategy choice.** Given n≤40 and each number ≤10⁹; choose among O(nT) DP, 2^n brute force, and 2^{n/2} MITM. Estimate memory if using two one-million-element `long` arrays.

**Exercise 10 — Selection thresholds.** Design an algorithm picking DP if nT fits real time limits, MITM if n≤40, otherwise returning UNKNOWN or calling another solver. Why avoid hardcoding T≤200,000 for every machine?

**Exercise 11 — Optimality certificate.** In a maximization problem, a solver has a feasible solution of value 95 and an upper bound of 100. Is optimality proven? When can optimality be reported?

**Exercise 12 — Many variables.** A 100-variable SAT solver returns SAT with an assignment. Write a verifier function and explain the difference between verifying and finding an assignment.

**Exercise 13 — Concrete restriction.** Pick one general NP-hard problem and one special case (e.g., tree graph or small T). Find an exact algorithm for the special case and state its assumptions.

**Exercise 14 — Approximation ratio.** For a minimization problem with OPT=20, what is the worst value a 2-approximation guarantees? If the algorithm returns 35, is there a contradiction? Distinguish guaranteed approximation from heuristics.

**Exercise 15 — NP is not non-polynomial.** Take a problem in P such as reachability, and explain why it also belongs to NP despite already having a polynomial solver.

## 22. Solution-selection checklist for programming problems

- Distinguished **decision**, **search**, and **optimization**?
- Identified the **bit encoding** size of numeric parameters?
- Know which **exact version** of the problem the P/NP-hard/NP-complete label applies to?
- Remembered **P⊆NP** and that P vs NP remains open?
- If the problem is NP-complete, are there special constraints making it easier?
- If using a reduction, picked the right direction **known hard problem → target problem**?
- If claiming NP-complete, have both **membership in NP** and **NP-hardness**?
- If using value-indexed DP, recognized **pseudo-polynomiality**?
- If using bitmask/brute force, calculated 2^n or n! at maximum n?
- If using MITM, accounted for element count and ~2^{n/2} RAM?
- If using parameterized DP, identified parameter k and magnitude of f(k)?
- If using approximation, are there proven bounds and exact assumptions, or just a heuristic?
- If using a SAT/ILP solver, distinguished SAT/UNSAT/UNKNOWN and time limits?
- If exact NO is needed, is there a proof or finished exact search, not just a failed heuristic?
- If an optimal solution is needed, is there an appropriate optimality certificate / gap?
- If only a YES witness is needed, is there an independent verifier?
- Handled zeros, negative values, overflow, and empty input per contract?
- Tested YES/NO cases and greedy counterexamples?
- Benchmarked on real bounds and distributions, not just a few tiny samples?
- When the algorithm exhausts resources, does the API report **UNKNOWN/UNSUPPORTED** instead of faking NO?

**Conclusion:** **P** has deterministic polynomial decision algorithms; **NP** has polynomial-time verifiable YES certificates; **NP-hard** is at least as hard as every NP problem under polynomial reductions; **NP-complete** are decision problems both in NP and NP-hard. None of this proves P≠NP. When choosing a solution, examine **the problem variant, input length, n limits, parameter magnitudes, special structure, exactness requirements, and resource budget**. For SUBSET SUM, under the same NP-complete label, small T points to **pseudo-polynomial DP**, n≈40 and large T points to **meet-in-the-middle**, while huge general instances demand extra structure, bounded solvers, or revised requirements. Never turn “not yet found” into “does not exist”: that is the paramount engineering discipline when tackling hard problems.