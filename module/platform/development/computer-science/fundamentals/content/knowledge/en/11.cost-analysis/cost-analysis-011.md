# Practical Feasibility and Introductory Meaning of P, NP, NP-complete, and NP-hard

## 1. From "Has a Solution" to "Solvable Within Allowed Time"

A learning platform needs to handle very different requests:

- Finding a path connecting two servers in a network.
- Sorting one million quiz scores.
- Assigning instructors to rooms and time slots with no schedule conflicts.
- Selecting a minimum set of servers that still meets all storage demands.
- Generating an exam from thousands of questions subject to dozens of topic, difficulty, and ordering constraints.

Many of these problems have **exact algorithms that always terminate** on finite inputs. Yet execution costs can differ enormously. One problem handles millions of items within reasonable time, whereas another with just a few dozen choices forces a brute-force algorithm to test far too many cases.

In computer science, **cost analysis** asks not only "how many seconds does this code take on my machine?" but also:

> As input size grows, how do required time, memory, and resources grow? Which problems have algorithms considered efficient in theory, and which problems have hard structures we need to recognize before deploying?

The four concepts **P, NP, NP-complete, and NP-hard** provide foundational language to answer the second part. However, they are **not** four absolute performance labels for individual programs. They describe mathematical relationships between **problems** under a computation model and an input-size measure.

### 1.1. Two Questions That Must Be Kept Separate

1. **Does a correct, always-terminating decision algorithm exist?** This is the question of *decidability*.
2. **If an algorithm exists, how does its cost grow and is it solvable on real data?** This is the question of *complexity and feasibility*.

For example, on a finite weighted graph, finding the shortest traveling tour can be solved by enumerating all valid tours and picking the best one. That algorithm **definitely terminates** on any appropriate finite input, yet the number of candidates can grow factorially.

Conversely, the general halting problem for arbitrary programs has no decision procedure that is always right and always halts on every input in the Turing machine model. Do not call SAT or TSP "generally unsolvable" merely because no polynomial algorithm is currently known for them; those are **two different kinds of limitations**.

### 1.2. Learning Objectives

After this lesson, learners will be able to:

1. Interpret input size, polynomial time, exponential time, and memory cost accurately.
2. Distinguish **decision**, **search**, and **optimization** versions of the same problem family.
3. Understand what P is, what NP is, and why `P⊆NP`.
4. Understand the definitions of NP-hard and NP-complete, their meaning, and the **direction of reductions**.
5. Recognize what is known vs. what **remains unproved** in the `P=?NP` question.
6. Choose practical techniques: exact algorithms, dynamic programming, exploiting structure, approximation, heuristics, parameterization, and solvers.
7. Assess feasibility on CPU, RAM, disk, network, and real systems instead of jumping to conclusions from a complexity label alone.

## 2. State the Problem Properly Before Classifying Complexity

The classes P, NP, and NP-complete are defined standardly for **decision problems**: for each valid input, the program must answer **Yes** or **No**.

A real-world problem often has multiple variants:

| Problem type | Scheduling example | Output |
| --- | --- | --- |
| **Decision** | Is there a way to schedule all classes with no room/instructor conflicts? | Yes / No |
| **Search** | If so, produce a valid schedule | A concrete schedule or conclude none exists |
| **Optimization** | Find a schedule with minimum total room-change cost | Best schedule and cost value |
| **Counting** | How many valid schedules exist? | A nonnegative integer |

They are related yet **do not automatically share the same complexity-class definition**. For instance, P and NP are defined over decision problems; counting problems have classes such as `#P` and should not be labeled NP just because the sought result is a number.

### 2.1. Example: Converting Optimization to Decision

**Traveling Salesperson Problem (TSP)**, optimization version:

> Given cities and travel costs between pairs, find a tour visiting each city exact once and returning to the origin with minimum total cost.

Decision version:

> Does there exist such a tour with total cost **at most threshold B**?

The decision version answers Yes/No and is the proper object for stating NP-completeness under standard encodings. The **optimization** version is typically called **NP-hard**, because finding the optimal value also answers threshold questions.

### 2.2. Inputs Must Be Finitely and Clearly Encoded

In standard models, data is represented as a **finite bit string**. If `x` encodes an input, the notation:

\[
n=|x|
\]

usually denotes the **bit length of the input encoding**.

For example, positive integer `N` written in binary requires:

\[
\lfloor\log_2 N\rfloor+1
\]

bits. `N=2^{100}` takes only 101 bits in binary, yet an algorithm running `N` steps performs an enormous amount of work.

If an algorithm runs in `O(N)` where `N` is an **input numeric value**, do not automatically conclude it runs in **polynomial time in input bit length**. Notably, this is the crux of *pseudo-polynomial* time.

### 2.3. Problem Constraints Can Change Difficulty

A scheduling problem can be simple when only maximizing non-overlapping intervals, yet become harder when adding weights or instructor, resource, and precedence constraints.

Similarly:

- **2-SAT** is solvable in polynomial time.
- General **3-SAT** is NP-complete.
- Shortest path on a graph with suitable weights has efficient algorithms.
- Hamiltonian cycle (visiting every vertex exact once) in decision form is NP-complete.

Hence you must check the **exact input scope, constraints, and outputs** before assigning a label.

## 3. Measuring Algorithm Cost by Input Size

Given algorithm `A` and input size `n`, we may examine:

- `T_A(n)`: number of computational steps in the model, typically worst case over inputs of size `n`.
- `S_A(n)`: memory cells or bits of auxiliary space needed.
- Real costs like disk reads/writes, network bytes, memory accesses, allocations, energy consumption, and latency.

**Big-O** describes an asymptotic upper bound:

\[
T(n)=O(f(n))
\]

if there exist constants `c>0` and `n_0` such that `T(n)≤cf(n)` for all `n≥n_0`.

Similarly:

- `Ω(f(n))` expresses an asymptotic lower bound.
- `Θ(f(n))` expresses both upper and lower bounds of the same order.

Distinguish an **upper bound of one algorithm** from a **lower bound of all algorithms solving the problem**. Finding an `O(2^n)` solution only proves we have **an algorithm halting in exponential-style time**; it does not prove no faster solution can exist.

### 3.1. Common Growth Orders

| Illustrative time order | Description | Example |
| --- | --- | --- |
| `O(1)` | Constant in `n` in suitable model | Reading array cell by index |
| `O(\log n)` | Grows slowly as data scales | Binary search on sorted array |
| `O(n)` | Linear growth | Visiting every element once |
| `O(n\log n)` | Near-linear | Mergesort, heapsort |
| `O(n^2)` | Quadratic growth | Comparing all pairs in a set |
| `O(n^3)` | Cubic growth | Floyd–Warshall shortest paths in standard model |
| `O(2^n)` | Exponential growth | Trying all subsets |
| `O(n!)` | Factorial growth | Trying all permutations of `n` elements |

Algorithms can also have complexities `O(n^{100})`, `O(1.01^n)`, `O(n\sqrt n)`, or depend on multiple parameters. **Polynomial does not mean always fast**, and **exponential does not mean no value of n can be handled**.

### 3.2. Numbers Illustrating Combinatorial Explosion

| Size `n` | `n^2` | `2^n` |
| ---: | ---: | ---: |
| 10 | 100 | 1,024 |
| 20 | 400 | 1,048,576 |
| 30 | 900 | 1,073,741,824 |
| 40 | 1,600 | 1,099,511,627,776 |
| 50 | 2,500 | 1,125,899,906,842,624 |
| 60 | 3,600 | 1,152,921,504,606,846,976 |

Suppose **each candidate** is checked in one idealized operation and hardware checks `10^8` cases per second; scanning `2^{60}` cases still takes roughly **365 years**. This is only an estimate at a fixed rate, **not a real software benchmark**.

In reality, building configurations, checking constraints, memory access, and storing outputs add further cost. Increasing `n` by just 1 **doubles** `2^n` subsets.

### 3.3. Memory Cost Can Also Be the Bottleneck

An algorithm using `O(n^2)` memory to store a pairwise matrix of `n` objects:

\[
n=100\,000\Rightarrow n^2=10^{10}\text{ cells}.
\]

If each cell needs 8 bytes, raw data alone is roughly **80 GB** (decimal), excluding overhead and copies. A polynomial-time algorithm can still be infeasible due to RAM.

Thus you must analyze **time, memory, and data structures together**, not merely a P or NP label.

## 4. Theoretical "Polynomial Time" Is Not "A Few Seconds" on Real Hardware

An algorithm is **polynomial time** if there exist a constant `k≥0` and other constants such that runtime is bounded by `O(n^k)` in **input encoding length**.

This concept serves as the theoretical standard for *efficient solvability* because it:

- Is relatively invariant when switching between reasonable computation models.
- Composes multiple polynomial steps into a polynomial pipeline.
- Clearly separates from enumerating combinations growing like `2^n` or `n!`.

Yet from the definition you cannot infer "every polynomial algorithm runs fast":

\[
T(n)=n^{40}
\]

is polynomial yet astronomically large even at modest `n`. An `O(1.001^n)` algorithm can beat `O(n^{40})` across many practical input sizes despite their different long-run asymptotics.

### 4.1. Do Not Drop Constants in Practical Evaluation

An algorithm with time:

\[
T_1(n)=1000n
\]

and another with:

\[
T_2(n)=n^2
\]

can swap faster/slower positions depending on `n`. When `n=100`, `T_1=100\,000` while `T_2=10\,000`. When `n=10\,000`, `T_1=10^7` while `T_2=10^8`.

Big-O describes **long-run trends**, yet choosing an implementation also requires:

- Knowing actual input sizes and distributions.
- Estimating constants, operation costs, caches, I/O, and allocations.
- Benchmarking on representative hardware and data.
- Accounting for memory, latency, budget limits, and concurrent load.

### 4.2. "Polynomial" Must Account for Large-Number Operations

An algorithm performing `O(n)` additions on integers millions of bits long does not necessarily run in `O(n)` real machine time units. Arithmetic cost depends on operand bit count. In standard complexity models, binary encoding processing costs must be included, especially when numeric values grow rapidly during computation.

Likewise, comparing strings can take time proportional to **string length**, not always `O(1)`.

## 5. P: Decision Problems Solvable in Polynomial Time

**P** is the class of decision problems having a **deterministic algorithm** that always terminates with the right answer and runs in **polynomial time** in input length on a deterministic Turing machine.

Briefly:

> `P` describes Yes/No problems solvable in general by a polynomial-time algorithm.

### 5.1. Example: Checking Graph Path Existence

Given a finite graph `G=(V,E)` and two vertices `s,t`:

> Does a path from `s` to `t` exist?

We can traverse the graph using **BFS** or **DFS**. With adjacency lists, the algorithm visits each vertex/edge a bounded number of times in `O(V+E)` time and `O(V)` memory for visited markers and traversal structures, excluding graph storage.

~~~python
from collections import deque

def co_duong_di(adj: list[list[int]], s: int, t: int) -> bool:
    n = len(adj)
    if not (0 <= s < n and 0 <= t < n):
        raise ValueError("Invalid vertex")

    seen = [False] * n
    seen[s] = True
    queue = deque([s])

    while queue:
        u = queue.popleft()
        if u == t:
            return True

        for v in adj[u]:
            if not (0 <= v < n):
                raise ValueError("Edge has out-of-range vertex")
            if not seen[v]:
                seen[v] = True
                queue.append(v)

    return False


print(co_duong_di([[1], [2], [], []], 0, 2))  # True
print(co_duong_di([[1], [2], [], []], 0, 3))  # False
~~~

The function always returns True or False for valid finite graphs; this is a problem in P.

### 5.2. Other Problems in P

- **Checking connectivity** of a finite graph.
- **Finding a minimum spanning tree** or its decision version "is there a spanning tree with total weight ≤ `B`?" on finitely weighted graphs under standard encoding.
- **Testing whether a directed graph contains a cycle**.
- **2-SAT** on CNF formulas with at most two literals per clause.
- **Primality testing** via known polynomial algorithms.

They differ in implementation and detailed complexity, yet share polynomial-time algorithms.

### 5.3. Why Does P Contain Only Decision Problems by Definition?

A search or optimization problem can have a polynomial algorithm, yet to use the formal language of `P`, we typically examine its corresponding **decision version**.

For example, "find MST" is an optimization task; "is there an MST with total weight ≤ B?" is a decision task. Having a polynomial algorithm for MST also yields a polynomial decider for the threshold question.

Complexity theory defines dedicated classes for **functions**, **search**, and **counting**; do not casually label every output type as P without stating conventions.

## 6. NP: Yes Instances Can Be Verified Quickly

**NP** is the class of decision problems where a **certificate for a Yes answer can be verified in polynomial time**.

It can be stated with two conditions:

1. For every input `x` with a **Yes** answer, there exists a **certificate** `y` whose length is bounded by a polynomial in `|x|`.
2. There is a deterministic algorithm `V(x,y)` running in polynomial time in the appropriate size, accepting **if and only if** certificate `y` genuinely proves input `x` has a Yes answer.

An equivalent definition is being solvable in polynomial time by a **nondeterministic Turing machine**. The certificate phrasing is usually closer to practice.

### 6.1. Example: Verifying a Shift Schedule

Input comprises shifts, staff, shift constraints, required headcounts, and hour caps. Question:

> Does a schedule satisfying all constraints exist?

A **certificate** is a concrete assignment table. We verify:

- Each shift has enough staff.
- Nobody is assigned to overlapping shifts.
- Nobody's hours exceed the cap.
- Assigned staff have required skills.
- All extra conditions hold.

If the assignment table has polynomial size and these checks run in polynomial time in the data, the decision version **belongs to NP**. Yet **finding** an assignment satisfying all conditions can be very hard.

### 6.2. Hamiltonian Cycle Example

Given a finite undirected graph. Question:

> Is there a cycle visiting every vertex exact once and returning to the start vertex?

A certificate is an ordered list of vertices in the cycle. To verify, check:

1. The list contains each vertex exact once.
2. Each consecutive pair is connected by an edge.
3. The last vertex connects back to the first.

This can be verified in polynomial time. Verifying a candidate cycle **differs** from having to find a valid cycle yourself.

### 6.3. Not Every "Fast Check" Suffices for NP

The definition requires:

- Input is a **decision problem**.
- Certificate length **does not exceed a polynomial** in input length.
- The **verification algorithm** is polynomial in the stated model.
- For No inputs, **no certificate** can make the verifier accept.

A proof that "a human can check quickly" without specifying encoding size and cost is insufficient for a mathematical conclusion.

### 6.4. NP Does Not Mean "Non-Polynomial"

`NP` stands for **Nondeterministic Polynomial time**, **not** "Non-Polynomial".

Every problem in P belongs to NP: if a polynomial algorithm already decides Yes/No directly, the verifier can simply run that algorithm, even **without needing a special certificate**.

\[
P\subseteq NP.
\]

This inclusion is **proved**, not a conjecture.

## 7. P vs. NP: What Is Known, and What Is Unknown?

The famous question:

\[
P\stackrel{?}{=}NP.
\]

In words:

> If a Yes answer can be verified quickly, does there always exist a way to **find or decide** its existence quickly in the general case?

In standard context, "quickly" means **polynomial time** in input encoding length.

Within current established theory, **there is no accepted proof that `P=NP` or `P≠NP`**. Therefore, you must not assert:

- "Every NP problem is definitely unsolvable in polynomial time."
- "SAT definitely requires exponential time for every algorithm."
- "All currently hard problems cannot be improved theoretically."

Those claims go beyond proved knowledge.

### 7.1. What Happens If P = NP?

If `P=NP`, every problem in NP, including NP-complete problems, has a polynomial-time decision algorithm. This is an **existence statement**, not promising the algorithm has a small exponent or runs in one second.

### 7.2. What Happens If P ≠ NP?

If `P≠NP`, there exist problems in NP **outside P**. Specifically, no NP-complete problem lies in P.

However, that still does not mean concrete practical instances cannot be solved fast, nor that good approximations, parameterized methods, or effective solvers on certain input families cannot exist.

### 7.3. What Is Known for Sure: P Differs from EXPTIME

The Time Hierarchy Theorem tells us:

\[
P\subsetneq EXPTIME,
\]

where `EXPTIME` consists of decision problems solvable in `2^{poly(n)}` time on a deterministic Turing machine.

Thus **decidable problems are known to exist** that lack polynomial algorithms. This **does not settle** `P=?NP`, because we do not know whether all those problems lie inside NP.

## 8. Polynomial Reductions: Transferring Hardness from Problem A to B

To compare problem difficulty, we need a tool beyond timing existing algorithms: **reduction**.

Given two decision problems `A` and `B`, a **polynomial-time many-one reduction** from `A` to `B` is a function `f`:

1. `f(x)` is computable in polynomial time in `|x|`.
2. `x` is a Yes instance of `A` **if and only if** `f(x)` is a Yes instance of `B`.

Written:

\[
A\le_p B.
\]

Picture:

~~~text
Input x of problem A
          |
          v
Polynomial transform f
          |
          v
Input f(x) of problem B
          |
          v
      Solver for B
          |
          v
    Yes / No answer
          |
          v
  Deduce answer for A
~~~

If `B` has a polynomial decider then `A` does too: just compute `f(x)` and invoke `B`'s solver.

### 8.1. Direction of Reduction Matters Greatly

`A≤ₚB` means:

> Use a solver for `B` to solve `A`, after a cheap transformation step.

It expresses that `B` is **at least as hard as `A`** under this comparison, **not** that `A` is at least as hard as `B`.

Hence, to prove a new problem `B` is NP-hard, reduce a **known NP-hard problem** `A` **to `B`**:

\[
A\le_p B.
\]

Proving only `B≤ₚA` does not prove `B` is NP-hard.

### 8.2. Reductions Must Preserve Yes/No, Not Just Intuition

A valid transformation must prove both directions:

- If `x` is a Yes instance of `A`, then `f(x)` is a Yes instance of `B`.
- If `f(x)` is a Yes instance of `B`, then `x` is a Yes instance of `A`.

Showing "this problem looks quite similar to that one" is not enough.

You must also show `f(x)` grows at most polynomially and the transformation runs in polynomial time. A transformation that itself tests `2^n` cases is not a polynomial reduction usable for NP-hardness.

## 9. NP-hard: At Least as Hard as Every Problem in NP

A problem `B` is **NP-hard** if **every** decision problem in NP reduces in polynomial time to `B`, under the appropriate reduction definition.

Intuition: if you built a polynomial algorithm for `B`, you could combine it with reductions to solve **every problem in NP** in polynomial time.

Here "hard" means **relative hardness via reduction**, not claiming:

- Problem `B` has no halting algorithm.
- Problem `B` definitely has no polynomial algorithm.
- Every practical input to `B` takes a long time.
- `B` must belong to NP.

### 9.1. NP-hard Need Not Belong to NP

NP is a class of **decision problems** with polynomial-time verifiable Yes certificates. Meanwhile, **NP-hard** is also applied to:

- **Optimization** problems, like finding an optimal TSP tour.
- **Search** problems, depending on conventions and reduction type.
- Decision problems **outside NP**.
- Even some **undecidable** problems, under appropriate hardness relations.

Hence you cannot infer:

\[
NP\text{-hard}\Rightarrow NP.
\]

Nor can you infer:

\[
NP\text{-hard}\Rightarrow\text{undecidable}.
\]

Many NP-hard problems in practice are **decidable** by finite search, possibly costing huge resources.

### 9.2. A Problem Can Be Hard Even Without Being a Decision Problem

For TSP optimization, if a tool returns the optimal tour in polynomial time, you can:

1. Run the tool to find optimal value `OPT`.
2. Check `OPT≤B`.
3. Answer Yes or No for decision TSP with threshold `B`.

Since general decision TSP is NP-complete, the optimization version is at least as hard as that problem, and is therefore called NP-hard.

**Notation note:** standard many-one reductions `A≤ₚB` are defined between decision problems. When `B` is optimization or search, an appropriate function/optimization reduction (such as Turing reduction) is used; state which reduction type is meant rather than mixing definitions.

## 10. NP-complete: Both in NP and NP-hard

A decision problem `B` is **NP-complete** when it satisfies **both**:

\[
B\in NP
\]

and

\[
B\text{ is NP-hard}.
\]

In other words, it both has **polynomially verifiable Yes certificates** and can solve every problem in NP after a polynomial reduction.

### 10.1. Why Is NP-completeness Important?

A foundational result shows **SAT** is NP-complete. Once a root NP-complete problem exists, many others can be proved NP-complete via chains of reductions.

For example, in standard decision variants, the following are NP-complete:

- SAT and 3-SAT.
- Hamiltonian cycle in graphs.
- CLIQUE: is there a set of `k` mutually adjacent vertices?
- INDEPENDENT SET: is there a set of `k` vertices with no edges between any pair?
- VERTEX COVER: is there a set of at most `k` vertices covering every edge?
- Subset Sum with binary-encoded integers.
- Decision version of general TSP.

These problems look different on the surface, yet are **linked by reductions**, showing that a polynomial algorithm for any one NP-complete problem would resolve `P=?NP` in favor of `P=NP`.

### 10.2. Procedure for Proving a New Problem Is NP-complete

Suppose you want to prove a new problem `B` is NP-complete:

**Step 1 — prove `B∈NP`:** construct a polynomial-size Yes certificate and show how to verify it in polynomial time.

**Step 2 — prove NP-hard:** pick a known NP-complete problem `A`, construct a polynomial reduction `A≤ₚB`, and prove answer equivalence.

Only after completing both steps can you conclude `B` is NP-complete.

Merely having a slow brute-force algorithm or failing benchmarks does **not** prove NP-completeness. Proving NP-hardness alone is also **not enough**, because `B` might not be in NP.

### 10.3. Concrete Reduction Example: CLIQUE and Independent Set

Given a simple undirected graph `G=(V,E)`. Its **complement graph** \(\overline G\) has the same vertex set, and two distinct vertices share an edge in \(\overline G\) **if and only if** they share no edge in `G`.

For any `k`:

\[
CLIQUE(G,k)
\iff
INDEPENDENT\_SET(\overline G,k).
\]

**Proof:**

- If `S` has `k` pairwise adjacent vertices in `G`, no pair in `S` is adjacent in the complement graph, so `S` is an independent set in \(\overline G\).
- If `S` is a `k`-vertex independent set in the complement graph, every pair of distinct vertices in `S` has an edge in `G`, so `S` is a clique in `G`.

Constructing the complement graph takes polynomial time in the graph encoding size. Hence:

\[
CLIQUE\le_p INDEPENDENT\_SET.
\]

Since CLIQUE is known NP-complete and Independent Set is in NP, this reduction is one way to prove Independent Set is NP-complete.

**Core point:** the transformation is concrete, efficient, and answer-preserving, not merely a remark that two problems "look alike".

## 11. Relationship Map: Do Not Turn an Open Question into a Theorem

Keep two different categories clear:

- `P` and `NP` are **classes of decision problems**.
- "NP-hard" is a **hardness property under reductions**, applying beyond NP.
- `NP-complete` is the **intersection** of NP and NP-hard problems.

We know for sure:

\[
P\subseteq NP,
\]

\[
NP\text{-complete}=NP\cap NP\text{-hard}.
\]

### 11.1. Reference Table to Prevent Misunderstandings

| Label | Introductory definition | Necessarily a decision problem? | What to remember |
| --- | --- | --- | --- |
| **P** | Decidable in deterministic polynomial time | Yes, by standard definition | Class of problems with general polynomial algorithms |
| **NP** | Yes answers have short certificates verifiable in polynomial time | Yes | Includes P; does not mean "definitely slow" |
| **NP-hard** | Every NP problem reduces in polynomial time to it | Not required, depends on task | Does not require being in NP or decidable |
| **NP-complete** | Both NP and NP-hard | Yes | If any NP-complete problem is in P then `P=NP` |

### 11.2. Do Not Draw P and NP-complete as Proved Disjoint Sets

If `P=NP`, NP-complete problems also lie inside P. If `P≠NP`, every NP-complete problem lies outside P.

Because `P=?NP` is unsolved, an illustration showing NP-complete completely outside P can give the **false impression that this has already been proved**.

A safer text diagram:

~~~text
                  NP-hard
       (not necessarily inside NP)
                  /      \
                 /        \
                v          v
      NP-complete       NP-hard problems
     (both NP and       outside NP / or
       NP-hard)         optimization tasks

P always lies inside NP.
Whether P equals NP is unknown.
~~~

### 11.3. Decidable Problems Outside NP

Being decidable does not automatically place a problem in NP. There are classes and problems solvable with larger resource bounds, for example:

\[
P\subseteq NP\subseteq PSPACE\subseteq EXPTIME.
\]

`PSPACE` is the class of decision problems using polynomial space; `EXPTIME` is the class of decision problems using exponential time `2^{poly(n)}`.

The Time Hierarchy Theorem proves `P≠EXPTIME`. Yet exact relationships among several intermediate classes remain open; do not conclude every inclusion is strict.

## 12. SAT and 3-SAT: Exhaustive Search Works, Yet Costs Can Be Huge

**SAT (Boolean Satisfiability Problem)** asks:

> Is there a True/False assignment to variables of a finite logic formula making the entire formula true?

Example:

\[
F=(a\lor b)\land(\neg a\lor c)\land(\neg b\lor\neg c).
\]

Assigning `a=True`, `b=False`, `c=True` satisfies every clause, so `F` is **satisfiable**.

With `n` Boolean variables, there are `2^n` assignments. Since assignments are finite, SAT is **decidable by brute force**. A Yes certificate is an assignment; evaluating the formula takes polynomial time in formula size, so `SAT∈NP`.

A classic theoretical theorem establishes SAT as **NP-complete**.

### 12.1. Python Brute-Force Illustration of Decidability

~~~python
from itertools import product

def sat_vet_can(so_bien: int, danh_gia) -> bool:
    """danh_gia takes a Boolean tuple and returns True/False."""
    if so_bien < 0:
        raise ValueError("Number of variables must be non-negative")

    for values in product((False, True), repeat=so_bien):
        if danh_gia(values):
            return True
    return False


def f(values):
    a, b, c = values
    return (a or b) and ((not a) or c) and ((not b) or (not c))

print(sat_vet_can(3, f))  # True
~~~

This code merely illustrates exhaustive search; for large `n`, `2^n` assignments may be infeasible. It does not represent the efficiency of modern **SAT solvers**, nor prove SAT must take exponential time for every algorithm.

### 12.2. 2-SAT vs. 3-SAT

Consider formulas in Conjunctive Normal Form (CNF), an **AND** of clauses where each clause is an **OR** of literals.

- **2-SAT:** each clause has **at most two literals**; has a polynomial algorithm using implication graphs and strongly connected components.
- **3-SAT:** each clause has **at most three literals** in the usual definition; the general problem is **NP-complete**.

The two problems differ by **structural input constraints**. This shows you should not hear "uses Boolean formulas" and jump to a difficulty conclusion.

### 12.3. Practical SAT Solvers Can Handle Many Large Cases

SAT solvers exploit:

- Formula simplification.
- Constraint propagation.
- Variable-selection heuristics.
- Conflict-driven clause learning.
- Search restart strategies.
- Data structure and symmetry.

A solver can efficiently handle huge formulas belonging to **favorable input families**, even though general SAT is NP-complete. Conversely, a smaller formula with hard structure can still exhaust resources.

**NP-completeness is not a runtime-in-seconds predictor.** It expresses relative hardness in the general case.

## 13. TSP: Distinguishing Decision, Optimization, and Certificates

Suppose there are `n` distinct cities and a complete graph with finitely encoded nonnegative integer weights.

**TSP decision version:**

> Is there a tour starting at one city, visiting each remaining city exact once, and returning to the start with cost ≤`B`?

A certificate is the **order of cities** in the tour. Verifying each city appears exact once and summing edge weights are polynomial steps in the input. Thus this version is in NP; and in the general model it is known NP-complete.

**TSP optimization version:**

> Find a tour with minimum total cost.

If solved optimally, comparing against `B` solves the decision version; hence this optimization task is NP-hard.

### 13.1. Basic Brute Force

Fix a starting city to avoid counting cyclic rotations of the same tour. Try every ordering of the remaining `n−1` cities.

Number of candidate orderings:

\[
(n-1)!.
\]

For `n=10`, there are `9!=362\,880` candidates. For `n=20`, there are `19!` candidates, over `10^{17}`.

If roads are directed or traversal direction matters, do not arbitrarily halve the path count by reversing tours. If the graph is undirected and symmetric, a tour and its reverse share the same cost, yet brute-force orderings may overlap depending on solution definitions.

### 13.2. An Exact Algorithm Better Than Factorial Brute Force

The **Held–Karp** dynamic programming algorithm for TSP runs in roughly:

\[
O(n^2 2^n)
\]

time and roughly:

\[
O(n2^n)
\]

space in standard models. It dramatically improves over `n!`, though it still grows exponentially.

This is an important example of **algorithmic improvement within a hard problem class**: you do not need a polynomial algorithm to achieve major practical progress.

### 13.3. Watch Out When Using "Metric TSP"

The **metric TSP** variant requires distances to satisfy the **triangle inequality**. This unlocks guaranteed approximation algorithms in suitable models.

Do not take metric TSP approximation guarantees and apply them to arbitrary-weight TSP; changing **data constraints** changes which theorems apply.

## 14. Subset Sum: Decidable, NP-complete, Yet Has Pseudo-Polynomial DP

**Subset Sum** problem:

> Given `n` integers and target `T`, can we pick a **subset of positions** whose chosen numbers sum to exact `T`?

With `n` elements, there are exact `2^n` position subsets; testing all always finds the right answer, so the problem is **decidable**.

In general with binary-encoded integers, this decision version is **NP-complete**. A Yes certificate merely lists chosen indices; summing those numbers and comparing to `T` is polynomial in input encoding size.

### 14.1. Exact Dynamic Programming When Numbers Are Nonnegative

If **all input numbers are nonnegative** and `T≥0`, we can use a Boolean array `dp[s]` for `0≤s≤T`.

`dp[s]=True` means a subset of **already-processed** elements can sum to `s`.

~~~python
def subset_sum_nonnegative(nums: list[int], target: int) -> bool:
    if target < 0 or any(x < 0 for x in nums):
        raise ValueError("Require non-negative nums and target")

    dp = [False] * (target + 1)
    dp[0] = True  # empty subset has sum 0

    for x in nums:
        # Iterate downward to avoid using current element more than once.
        for s in range(target, x - 1, -1):
            dp[s] = dp[s] or dp[s - x]

    return dp[target]


print(subset_sum_nonnegative([3, 7, 11], 10))  # True
print(subset_sum_nonnegative([3, 7, 11], 12))  # False
~~~

Complexity in Boolean updates is:

\[
O(nT)\text{ time},\qquad O(T)\text{ space}.
\]

If `T` is small, this can be a very practical algorithm. Yet when `T` is represented in binary, bits for `T` are only about `\log_2 T`. Thus `O(nT)` is **not polynomial time in the bit length of the entire input**.

Such an algorithm is called **pseudo-polynomial**.

### 14.2. Example of Divergence Between Value and Encoding Length

- `T=1\,000`: `dp` array has ~1,000 elements, very tiny.
- `T=10^{12}`: `dp` array in the code above needs over one trillion elements, infeasible on normal RAM.
- Yet `10^{12}` needs only about **40 bits** in binary integer representation.

Hence you cannot look at `O(nT)` and conclude polynomial merely because it looks like a product of two parameters.

### 14.3. Using Bitsets and Meet-in-the-Middle When Suitable

For moderate `T`, **bitsets** can represent achievable sums and update via bit shifts, exploiting machine-word parallelism. Bit-level cost and memory sizes still must be accounted for properly.

Another method when `n` is modest yet numeric values are huge is **meet-in-the-middle**:

1. Split the sequence into two halves.
2. Compute subset sums of each half.
3. Find two sums adding up to `T`.

Each half has about `2^{n/2}` sums, dramatically shrinking search space compared to `2^n` in some implementations, trading off storage and merging cost. Both methods remain limited when `n` is very large.

### 14.4. A Small Requirement Change Can Alter the Problem

The function above treats the **empty subset as valid**, so `T=0` returns Yes even on an empty list. If business rules require **picking at least one element**, states or conditions must change.

If **reusing an element multiple times** is allowed, that is a different variant; if negative numbers exist, DP indexed from 0 to `T` no longer covers the reachable sum range. Complexity always attaches to the **stated problem**, not merely the short label "Subset Sum".

## 15. A Hard Problem Does Not Mean Every Instance Is Hard

A problem NP-complete in the **general case** can have special input classes with polynomial algorithms.

Examples:

| General problem | Specially structured case |
| --- | --- |
| SAT | 2-SAT is polynomial |
| TSP | Certain graph families / path structures or small sizes have efficient algorithms |
| Subset Sum | Small target `T` allows pseudo-polynomial DP |
| Multi-constraint scheduling | Dropping constraints or fixing resource counts can unlock specialized algorithms |
| Set Cover | Special set families or small parameters enable better strategies |
| Graph optimization | Trees, paths, or bounded-treewidth graphs can often be exploited |

### 15.1. Example: Unweighted vs. Weighted Interval Scheduling

Selecting the **maximum number of non-overlapping intervals** has a greedy algorithm: sort activities by finish time and pick compatible ones, in `O(n\log n)` time.

If each activity has a **weight** and the goal is maximum total weight, "earliest finish time" is no longer optimal. Yet **weighted interval scheduling** still has polynomial dynamic programming, typically `O(n\log n)` when finding compatible predecessors via binary search.

This illustrates that **a greedy algorithm failing does not mean the problem is NP-hard**. You must analyze structure further to see whether efficient DP exists.

### 15.2. General Hardness Is Not a Fixed Label for Every Dataset

Some inputs let a solver find a Yes certificate immediately; others force extensive branching. An NP-complete problem can handle large `n` nicely when constraints are tight, yet struggle at smaller `n` when branches compete intricately.

Resource predictions should therefore rest on **data size, structure, and distribution**, alongside complexity classification.

## 16. "Finding a Solution" vs. "Verifying a Solution" Have Different Costs

A popular saying is "NP is the class of problems hard to solve yet easy to check". This has intuitive value, yet must be understood properly:

- **NP** only requires **the existence of a short certificate verifiable in polynomial time for Yes cases**.
- It **does not prove** finding a certificate must be slow.
- If `P=NP`, NP-complete problems also have polynomial decision algorithms.
- **Search** versions can be analyzed via appropriate transformations, yet not every search problem should be equated with a decision problem.

### 16.1. Illustrative Example: Constrained Exam Assembly

A system has 200 questions and must pick 20 satisfying:

- Exact 5 questions on algorithms.
- At least 6 questions on networking.
- Exact 4 high-difficulty questions.
- No two overlapping-content questions picked together.
- Total exam time at most 60 minutes.

A **chosen question set** can be checked quickly by counting questions and conditions. Yet **finding** a 20-question set satisfying every constraint can be hard, depending on constraint structure and formulation.

**You cannot** just look at this example and declare it "NP-complete" without a formal proof. Still, it shows why designers must separate **verifying a candidate** from **finding a valid candidate**.

### 16.2. No Certificates Can Be Harder to Verify

For SAT, an assignment making the formula true is a short Yes certificate. Yet "**no assignment makes the formula true**" is not certified simply by showing one failing assignment; every other assignment must be ruled out as well.

This leads to **coNP**, the class of problems whose **No instances** have polynomially verifiable certificates under the corresponding definition. The relationship between `NP` and `coNP` is a deeper theoretical question; do not assume they have been proved distinct.

In practice, a solver may emit an **unsatisfiability** proof checkable by a proof checker, yet certificate length or generation cost cannot be assumed polynomial from the definition of NP.

## 17. Exact Algorithms Remain Valuable on NP-hard Problems

An **exact algorithm** aims to return the optimal answer or exact conclusion per specification, rather than merely a good candidate.

For NP-hard problems, common approaches include:

- **Brute force:** test every valid candidate.
- **Backtracking:** build candidates incrementally, undoing choices upon violating constraints.
- **Branch-and-bound:** prune branches incapable of improving the best known solution.
- **Dynamic programming over subsets:** share subproblem states to avoid recomputation.
- **Meet-in-the-middle:** split the search space into halves and combine.
- **SAT/SMT/ILP/CP solvers:** encode constraints so tools exploit propagation, pruning, clause learning, and search strategies.

These techniques can run **far faster than brute force on many real cases**, even though they usually lack polynomial worst-case guarantees across **all inputs** of an NP-complete problem.

### 17.1. Branch-and-Bound: Using Bounds to Prune Futile Cases

Suppose minimizing total cost. While constructing a solution:

- We already know a valid solution of cost `U`: an **upper bound** on the optimum.
- For a branch under consideration, compute `L`, a **lower bound** on the cost of any completion from that branch.

If:

\[
L\ge U,
\]

then the branch cannot yield a better solution than the incumbent. We can **prune the branch** while still preserving optimality.

The crucial point is that `L` must genuinely be a **valid lower bound** over all completions in the branch. A "plausible estimate" lacking that property can accidentally prune the optimal solution.

### 17.2. Solver Statuses Must Be Clearly Distinguished

| Status | Meaning to clarify |
| --- | --- |
| **OPTIMAL** | Optimal solution found with proof of optimality in the model |
| **FEASIBLE** | A valid solution found; not necessarily optimal |
| **INFEASIBLE** | Proved no valid solution exists in the model |
| **TIME_LIMIT** | Time budget expired; a solution may or may not exist |
| **UNKNOWN** | Insufficient evidence to conclude as requested |
| **ERROR** | Model, data, resource, or tool encountered an error |

For example, a scheduling solver finds a valid schedule after 3 seconds and times out at 30 seconds. Without proving no better schedule exists, the honest result is **feasible solution found** and **optimality unproved**, not "optimal schedule".

### 17.3. One Large Solved Case Does Not Establish Worst-Case Difficulty

A solver may handle millions of variables given tight constraints and favorable structure; it may also struggle on a few thousand variables when distinguishing hard branches. Benchmarks aid operations, yet **do not replace complexity conclusions**.

When selecting solvers, test on **realistic data distributions**, while keeping adversarial or edge cases to avoid overly optimistic estimates.

## 18. Approximation Algorithms and Heuristics: Trading Requirements for Feasibility

When exact optimization is too expensive, we can adjust the goal:

> Instead of requiring the exact optimum, find a valid solution with controlled quality or good enough within the time budget.

### 18.1. Guaranteed Approximation Algorithms

For a **minimization** problem, an algorithm has approximation ratio `\alpha≥1` if, under the proper definition, it returns a valid solution with cost:

\[
ALG\le\alpha\cdot OPT
\]

across all inputs in the considered class, for `OPT>0` (handling `OPT=0` by specific convention).

For **maximization**, a common statement is:

\[
ALG\ge\frac{OPT}{\alpha}.
\]

An `\alpha` guarantee is a **theorem under stated assumptions**, not an average benchmark result.

### 18.2. Example: Set Cover

Given a finite universe `U` of requirements to cover and a family of subsets `S_1,\ldots,S_m`. Pick the **fewest sets** whose union equals `U`.

Common greedy algorithm:

1. Start with all elements of `U` uncovered.
2. Pick the set covering the **most uncovered elements**.
3. Mark newly covered elements.
4. Repeat until everything is covered.

Greedy can be **suboptimal**. Consider:

\[
U=\{1,2,3,4,5,6\},
\]

\[
A=\{1,2,3,4\},\qquad
B=\{1,2,5\},\qquad
C=\{3,4,6\}.
\]

Greedy picks A first since it covers 4 elements, then must pick both B (for 5) and C (for 6): **3 sets**. Yet picking B and C covers all of `U` with just **2 sets**.

Even so, for unweighted Set Cover assuming all elements are coverable, greedy has the approximation guarantee:

\[
ALG\le H_{|U|}\cdot OPT,
\quad
H_m=\sum_{i=1}^{m}\frac{1}{i}
\le 1+\ln m.
\]

**Correctness here is the quality guarantee**, not always finding the exact optimum.

### 18.3. Heuristics: Pragmatic Solutions Possibly Lacking Guarantees

A **heuristic** is a practical search rule, such as:

- Prioritizing short-duration tasks.
- Choosing the most constrained variable first.
- Iteratively making local edits to an existing schedule.
- Running multiple random restarts and keeping the best result.

Heuristics can be very useful, yet **do not inherently carry a proved approximation ratio** across all inputs.

If a solver returns a good schedule in 5 seconds, that is operationally helpful; however, report it as "best schedule found" rather than claiming "optimal schedule" without proof.

### 18.4. Upper Bounds, Lower Bounds, and Optimality Gap

For a **minimization** problem, suppose a valid solution of cost `U` is found and every solution is proved to cost at least `L`, with `0<L≤U`. Then:

\[
L\le OPT\le U.
\]

We can report a relative gap such as:

\[
gap=\frac{U-L}{U}
\]

or another solver-defined convention. State the **formula** so readers understand how it is measured. When `L=U`, the current solution is proved optimal.

For maximization, the roles of upper and lower bounds reverse accordingly.

## 19. Parameterized Algorithms: Large Data with Small Structural Parameters

Input size `n` is not the only metric. A problem may contain a small structural parameter `k`, such as:

- Number of edges to delete to repair a graph.
- Number of special instructors.
- Maximum allowed conflicts.
- Desired solution size.

**Fixed-parameter tractability (FPT)** studies algorithms running in time:

\[
f(k)\cdot n^{O(1)},
\]

where `f` depends only on `k`.

For example, `2^k n^2` can be very fast when `k=10` even if `n` is large, yet infeasible when `k=100`.

### 19.1. Vertex Cover Parameterized by k

**VERTEX COVER** asks: given a finite undirected graph `G=(V,E)`, can we choose at most `k` vertices so that **every edge has at least one chosen endpoint**?

The general decision problem is NP-complete. Yet we can branch on `k`:

1. If no edges remain, return Yes.
2. If `k=0` while edges remain, return No.
3. Pick an uncovered edge `(u,v)`.
4. Every vertex cover must include **u or v**, so try two branches:
   - Pick `u` and remove edges incident to `u`.
   - Or pick `v` and remove edges incident to `v`.
5. Each branch reduces `k` by one.

The search tree has at most roughly `2^k` leaves; each node updates the edge list in polynomial time. This is an FPT example in solution-size parameter `k`.

~~~python
def vertex_cover_at_most_k(
    edges: list[tuple[int, int]], k: int
) -> bool:
    """
    Simple undirected graph, no self-loops.
    Returns True if a vertex cover of size <= k exists.
    Illustrates branching on parameter k, not optimized.
    """
    if k < 0:
        return False
    if not edges:
        return True
    if k == 0:
        return False

    u, v = edges[0]
    without_u = [e for e in edges if u not in e]
    without_v = [e for e in edges if v not in e]

    return (
        vertex_cover_at_most_k(without_u, k - 1)
        or vertex_cover_at_most_k(without_v, k - 1)
    )


print(vertex_cover_at_most_k([(0, 1), (1, 2)], 1))  # True
print(vertex_cover_at_most_k([(0, 1), (2, 3)], 1))  # False
~~~

**Branching proof:** an edge `(u,v)` is covered only if at least one endpoint is chosen; thus every valid solution appears in at least one branch. Neither branch discards all valid solutions. Checked branches decrease `k`, guaranteeing termination within `k` levels deep.

### 19.2. FPT Does Not Prove P = NP

A `2^k n^2` algorithm helps only when `k` is small. If `k` can grow linearly with `n`, runtime remains exponential in `n`.

FPT offers another lens: problems hard in general can be **tractable on data with small structural parameters**. This is a vital tool when designing practical solutions.

## 20. Randomization: Changes Expected Performance, Does Not Settle P vs. NP

An algorithm may use random choices, such as picking pivots in quicksort or randomizing branch order.

Two common guarantee types:

- **Las Vegas:** when the algorithm outputs an answer, it is exact, though runtime depends on randomness; termination and expectation must be analyzed.
- **Monte Carlo:** runtime/budget is controlled yet a nonzero error probability is accepted; error type and probability bound must be specified.

For example, random-pivot quicksort has **expected time `O(n\log n)`** under standard assumptions, yet does not guarantee `O(n\log n)` for every possible pivot sequence.

### 20.1. Classifications Are Not "Either P or NP-hard"

Theory also studies probabilistic classes and other complexity forms. Yet an algorithm **running well on average** or **using randomness** does not make it a deterministic polynomial-time algorithm for all inputs of an NP-complete problem.

In real systems, randomization can dodge some bad inputs or diversify search. When reporting, distinguish:

- Worst-case runtime.
- Expected runtime over **internal algorithm randomness**.
- Average runtime over **input distribution**.
- Probability of finding a solution within budget.
- Probability of returning an error if errors are allowed.

A "0.1-second average" result does not replace a guarantee that **every request finishes within 1 second**.

## 21. Practical Feasibility Is Not Just CPU Time

Complexity is **one layer of evidence** for design decisions. In real deployments, many other factors can dominate costs.

### 21.1. Memory and Representation

A graph problem with `V` vertices and `E` edges:

- **Adjacency matrix** needs `Θ(V^2)` cells, convenient for direct edge checks.
- **Adjacency list** needs roughly `Θ(V+E)` entries in common models, helpful for sparse graphs.

With `V=100\,000`, a full adjacency matrix has `10^{10}` cells. At 1 byte per cell, raw data alone is ~**10 GB**; at 8 bytes, ~**80 GB**. Meanwhile, a sparse graph fits far more compactly in adjacency lists.

Even an `O(V+E)` algorithm is meaningful only when the representation supports efficient neighbor traversal.

### 21.2. Disk/Network I/O

An API may use a near-linear algorithm yet still be slow because of:

- Loading huge payloads over the network.
- Repeating many database queries (*N+1 queries*).
- Random disk reads.
- Waiting on transaction locks.
- Synchronizing multiple services.

Optimizations like **batching queries**, **adding indexes**, or **trimming transferred data** can matter more than swapping algorithms of the same Big-O.

### 21.3. Concurrent Load and Tail Latency

If a request averages 20 ms on a test box yet exhibits a huge tail under concurrency, the system may still violate SLAs.

Relevant metrics include:

- **Latency:** delay per request.
- **Throughput:** completed requests per second.
- **p95/p99:** latency percentiles.
- **Memory footprint:** memory usage.
- **CPU utilization:** CPU usage level.
- **I/O, network, lock wait:** resource wait times.

These numbers complement asymptotic analysis; they are **not** definitions of P, NP, or NP-complete.

### 21.4. Distributed Computing Does Not Eliminate Combinatorial Hardness

Splitting `2^n` candidates across `p` machines can cut runtime by roughly `p`× under ideal conditions. Yet increasing `n` by 10 multiplies candidates by `2^{10}=1024`×.

Parallelism can be very useful, yet does not turn an exponential algorithm into a polynomial one in `n` when machine count `p` is polynomially bounded in input size.

Data transfer, synchronization, and per-node memory limits also keep speedups from scaling strictly linearly with added machines.

## 22. Evaluating an Algorithm in Real Projects

Do not decide purely from labels like "in P" or "NP-hard". A pragmatic evaluation has multiple layers.

### 22.1. Identify What Actually Needs Solving

- Is an **absolute optimal answer** needed?
- Is **any valid solution** enough?
- Is a **guaranteed approximation** acceptable?
- What are the **time, RAM, service-cost, or energy** limits?
- Which constraints are hard vs. relaxable?
- Must we **prove infeasibility**, or just report none found within the time limit?

A course-schedule recommender may accept a good-enough option; a balance-checking system requires correctness guarantees rather than arbitrary heuristics.

### 22.2. Estimate Data Shape

Instead of merely knowing "input has 10,000 records", identify:

- Number of decision variables, choices per variable.
- Number of constraints and coupling density between them.
- Maximum magnitude of numeric parameters.
- Graph edge density.
- Repeated similar queries?
- Special structures like trees, intervals, sparse graphs, or small thresholds?

These traits can determine whether DP, a solver, or a specialized algorithm applies.

### 22.3. Create Representative Benchmarks and Track Scaling

A useful benchmark should:

1. Fix versions of the algorithm, language, libraries, and hardware.
2. Pick representative datasets, not just favorable cases.
3. Scale input size and track time/memory.
4. Record medians and appropriate percentiles, not one run.
5. Compare against expected growth curves, e.g., `n\log n` or `2^n`.
6. Check risks if data grows several times beyond current scale.
7. Record timeouts, out-of-memory errors, and functional failures **separately**.

Do not deduce formal complexity order from a few benchmark points. Empirical data informs **operational forecasting**, while algorithm analysis provides **structural explanation**.

### 22.4. Distinguish "Found" from "Proved"

For optimization solvers, a useful output structure might look like:

~~~text
status: FEASIBLE
best_cost: 124
proven_lower_bound: 118
time_limit_seconds: 30
optimality_proved: false
~~~

This means a valid solution of cost 124 was found and no solution can cost under 118, yet it **has not proved** whether a solution of cost 118–123 exists. Do not report 124 as optimal.

Structured reporting prevents integrating software and users from mistaking **feasible found** for **optimal** or **infeasible**.

## 23. Common Misconceptions About P, NP, NP-hard, and Feasibility

| Inaccurate or incomplete claim | Better understanding |
| --- | --- |
| "NP means Not Polynomial." | NP = *Nondeterministic Polynomial time*; `P⊆NP`. |
| "Any NP problem is definitely hard." | NP includes all P problems; `P=?NP` is open. |
| "NP-complete means undecidable." | NP-complete problems are **decidable**, e.g., via finite certificate search. |
| "NP-hard is always inside NP." | NP-hard can be optimization, outside NP, or even undecidable. |
| "A `2^n` program means the problem has no polynomial algorithm." | That is only one known algorithm; not a lower bound for all algorithms. |
| "Fast Yes verification means fast certificate finding." | That touches P vs. NP itself; cannot be inferred. |
| "No solution found in 30s means none exists." | Could be a timeout; distinguish `UNKNOWN` from `INFEASIBLE`. |
| "Finite input means brute force is always feasible." | Finite does not mean within resource budgets. |
| "A polynomial algorithm always beats every exponential one." | At concrete sizes, large constants and exponents can reverse speed rankings. |
| "Parameter `T` and `O(nT)` time means polynomial." | If `T` is binary-encoded, this may be only **pseudo-polynomial**. |
| "Prove NP-hard by reducing the new problem to SAT." | To prove new problem NP-hard, reduce **SAT or a known NP-hard problem to the new problem**. |
| "Proving NP-hard suffices for NP-complete." | Must also prove the decision problem **belongs to NP**. |
| "SAT solver solves a million-variable case fast so SAT is in P." | A benchmark does not prove worst-case polynomial time over all inputs. |
| "Many machines eliminate exponential complexity." | Parallelism divides work across resources; it does not change complexity class. |
| "Good Big-O guarantees meeting SLA." | RAM, I/O, cache, network, concurrency, bad inputs, and fixed costs still apply. |
| "Optimization TSP is NP-complete." | Standardly, the **decision version** is NP-complete; the **optimization task** is NP-hard. |

### 23.1. One Fast Run Does Not Refute General Hardness

Suppose a SAT solver answers a 100,000-variable formula in 0.2 seconds. This proves **the solver is effective on that formula**, not that SAT is in P.

Similarly, when a program processes 10 million elements in seconds, check whether it:

- Solved the **exact general problem**?
- Skipped hard constraints?
- Returned optimal vs. merely feasible solutions?
- Used a specially easy dataset?
- Handled infeasible cases completely?
- Timed setup, data transfer, and outputs vs. core compute only?

These questions keep claims within the evidence.

### 23.2. No Counterexample or Timeout Yet Is Not a Proof

One million successful runs boost empirical confidence. Yet to conclude **general correctness**, a specification and proof are needed; to conclude **worst-case complexity order**, step/space analysis in input encoding is needed.

Testing and benchmarking are vital, yet they answer **empirical questions**, not replacing theorems on P, NP, or correctness.

## 24. Applied Exercises with Hints and Solutions

### Exercise 1. Distinguishing P from NP

**Prompt:** A decision problem has an always-halting `O(n^3)` algorithm in input length. Which class does it belong to?

**Solution:** It belongs to **P**, having a deterministic polynomial-time algorithm. Since `P⊆NP`, it also belongs to **NP**. Do not say it is "outside NP" just because it has a fast algorithm.

### Exercise 2. Verifying Certificates

**Prompt:** Given graph `G` and number `k`. Why is "are there `k` pairwise adjacent vertices?" in NP?

**Solution:** A Yes certificate is a list of `k` vertices. Check that the list has exact `k` distinct vertices and an edge exists between every pair in the list. At most `k(k−1)/2` pairs are checked, and edge checks are polynomial under suitable representations. Hence certificates have polynomial size and polynomial verification, placing CLIQUE in NP.

### Exercise 3. Solvable Yet Too Costly

**Prompt:** A problem has `2^{55}` candidate solutions. If an ideal machine checks `10^8` candidates/sec, how long to check all?

**Solution:** There are `2^{55}=36\,028\,797\,018\,963\,968` candidates. Ideal time:

\[
\frac{2^{55}}{10^8}
\approx 360\,287\,970\text{ seconds}
\approx 11.4\text{ years}.
\]

This is an ultra-optimistic estimate omitting the real cost per check. Yet the case count is **finite**, so the problem cannot be called undecidable.

### Exercise 4. Reduction Direction

**Prompt:** Given `A` is NP-complete, reduction `A≤ₚB` holds, and `B∈NP`. What can we conclude?

**Solution:** Since `A` is NP-complete, every problem in NP reduces to `A`. Composing with `A≤ₚB` reduces every NP problem to `B`, making `B` NP-hard. Combined with `B∈NP`, conclude **`B` is NP-complete**.

### Exercise 5. Reverse Reduction

**Prompt:** Given `A` is NP-complete and only `B≤ₚA` is proved. Can we conclude `B` is NP-hard?

**Solution:** **No.** That only shows `B` can be solved using `A`'s solver after transformation. To prove `B` is NP-hard, you must reduce a known NP-hard problem **to `B`**, not the reverse direction.

### Exercise 6. Decision vs. Optimization in TSP

**Prompt:** Distinguish "is there a tour of cost ≤100?" from "find the minimum-cost tour".

**Solution:** The first is a **decision** problem and general decision TSP is **NP-complete**. The second is an **optimization** task, commonly called **NP-hard**. With an optimization solver, comparing optimal cost against 100 answers the first question.

### Exercise 7. Subset Sum and Binary Encoding

**Prompt:** A Subset Sum program runs in `O(nT)` time and `O(T)` memory, where `T` is a binary-encoded input integer. Is it polynomial time in input bit count?

**Solution:** **Not necessarily.** `T` can be huge even when represented in `O(\log T)` bits. `O(nT)` is **pseudo-polynomial** complexity; when `T` is small it can be efficient, yet cannot be called polynomial in general input bit length.

### Exercise 8. Memory Limits

**Prompt:** An algorithm uses a `100\,000\times100\,000` matrix, 8 bytes per cell. Estimate raw data memory.

**Solution:**

\[
100\,000^2\times8=80\,000\,000\,000\text{ bytes}\approx80\text{ GB}.
\]

Excluding overhead, buffers, and copies. Even if polynomial in time, this design may be **RAM-infeasible** on target hardware.

### Exercise 9. Commenting on a Fast Solver

**Prompt:** A SAT solver solves 100 test instances under 1 second each. Can we claim "SAT is in P"?

**Solution:** No. That is **empirical performance evidence on 100 inputs**. Proving SAT is in P requires a polynomial-time decision algorithm **for all inputs** by definition. If proved, that would imply `P=NP`.

### Exercise 10. Approximation Differs from Optimal

**Prompt:** A minimization algorithm guarantees `ALG≤2OPT`. For `OPT=50`, what is known for sure about `ALG` if it always returns valid solutions?

**Solution:** A valid solution cannot cost less than `OPT` by definition of optimum; combined with the guarantee:

\[
50\le ALG\le100.
\]

You cannot conclude `ALG=50` or that the algorithm always finds the optimum.

### Exercise 11. Parameter Size

**Prompt:** An algorithm takes `O(2^k n^2)` time. If `k=8` is fixed, what kind of time in `n` is it? What if `k=n`?

**Solution:** With `k=8`, `2^8=256` is constant, so growth in `n` is `O(n^2)`. If `k=n`, time is `O(2^n n^2)`, exponential. The algorithm is **FPT in parameter k**, not necessarily polynomial in input size when `k` scales with `n`.

### Exercise 12. Certifying Infeasibility

**Prompt:** A scheduling solver runs 60 seconds, finds no schedule, and returns `TIME_LIMIT`. Can the software display "no valid schedule exists"?

**Solution:** No. Timing out only shows **none was found** within budget. Without an infeasibility proof, show `UNKNOWN` or `TIME_LIMIT` with an appropriate description.

### Exercise 13. Weighted Interval Scheduling

**Prompt:** The greedy rule "pick earliest-finishing activity" is suboptimal with weights. Is weighted interval scheduling NP-hard?

**Solution:** That cannot be inferred. **Weighted interval scheduling** has polynomial dynamic programming on modeled intervals, e.g., `O(n\log n)` after sorting and binary-searching compatible predecessors. Failure of **one greedy choice** does not prove a problem hard.

### Exercise 14. Special Cases vs. General Proofs

**Prompt:** An NP-complete problem can be solved very quickly when input graphs are trees. Does this contradict NP-completeness?

**Solution:** No. NP-completeness applies to the **entire input domain** of the defined problem. Restricting inputs to a specially structured family examines a **narrower problem**, which can have efficient algorithms. Each specific problem must be analyzed to confirm a tree algorithm.

### Exercise 15. Counting Problems

**Prompt:** Users ask to "count valid schedules" instead of asking whether a valid schedule exists. Can we automatically say the counting problem is in NP?

**Solution:** No. NP is defined standardly for **decision problems**. Counting solutions is analyzed using classes like `#P` in appropriate contexts. Re-check output type and algorithm class before labeling.

## 25. Pre-Deployment Feasibility Checklist

When encountering a new problem, follow these 15 short steps:

1. **What output is needed?** Yes/No, one solution, optimal solution, or solution count?
2. **What is the input domain?** Finite, weighted, negative values allowed, directed graph?
3. **How is size measured?** Bits, vertices, edges, variables, numeric values, or constraints?
4. **Is a polynomial algorithm known?** BFS, DFS, sorting, structured DP, spanning trees?
5. **If not, is the problem in NP?** What is a Yes certificate and how fast is verification?
6. **Are there reliable NP-hard/NP-complete results?** Check exact problem version and reduction direction.
7. **Is "hard" proved or merely lacking a known fast algorithm?** Never implicitly settle `P=?NP`.
8. **Are there special conditions to exploit?** Trees, intervals, sparse graphs, few hard constraints, small parameters?
9. **Is there a pseudo-polynomial algorithm?** Is `T` small or large on real data?
10. **Is an exact answer needed or good enough?** If good enough, are approximation guarantees available?
11. **Can a solver or branch-and-bound help?** Need bounds, optimality proof, or just feasibility?
12. **Checked memory and I/O?** Will big matrices blow RAM? Will data cross the network repeatedly?
13. **Benchmarked on hard and real data?** Inspect tail latency and timeouts too.
14. **How are results reported?** Distinguish `FEASIBLE`, `OPTIMAL`, `INFEASIBLE`, `UNKNOWN`.
15. **What happens at 2–10× data scale?** Have monitoring and resource caps ready?

### 25.1. Solution-Selection Flowchart

~~~text
                 Clear problem statement
                           |
                           v
                  Identify output type
               /           |          \
           Yes/No        Search     Optimize/Count
               \           |          /
                \          |         /
                 v         v        v
                 Analyze input size
                           |
                           v
          Suitable polynomial algorithm exists?
                    /               \
                  Yes               Unknown/No
                  |                     |
                  v                     v
          Implement + measure     Examine special structure
          CPU, RAM, I/O            and small parameters
                                        |
                                        v
                              Pick right objective:
                              - exact / solver
                              - pseudo-poly / FPT
                              - approx / heuristic
                              - revise constraints
                                        |
                                        v
                           Report status and guarantee
                               scope accurately
~~~

Do not read "Unknown/No" as proved nonexistence of a polynomial algorithm: most often we simply **do not yet know a suitable algorithm or lack resources**, and must stay precise about certainty levels.

## 26. Summary: Complexity Classes Are a Map, Not a Stopwatch

Three key points:

**First, `P` concerns decision problems with deterministic polynomial-time algorithms; `NP` concerns decision problems whose Yes certificates are verifiable in polynomial time.** We know `P⊆NP`, yet do not know whether `P=NP` or `P≠NP`.

**Second, `NP-hard` is a claim of relative hardness via reductions, while `NP-complete` means both NP-hard and in NP.** Optimization tasks can be NP-hard without being decision problems; an NP-complete problem remains **decidable** and exactly solvable by finite algorithms.

**Third, "practical feasibility" depends on specifications, data size and structure, chosen algorithms, CPU/RAM/I/O/network budgets, and required guarantee levels.** A problem in P can still be too expensive at large scale; an NP-complete problem can still be solved quickly by solvers on many real-world instances.

When designing a system, combine **theoretical analysis** with **edge cases, measurements, and business constraints**, and clearly report whether you proved optimality, found a valid solution, or could not conclude within the current time limit. Properly understanding P, NP, NP-complete, and NP-hard helps learners choose algorithms on solid foundations, avoid claims beyond the evidence, and allocate engineering resources more effectively.
