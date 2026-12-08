# Reductions and the Direction of Hardness Arguments

## Learning Objectives

In the **Problem Hardness** group, a crucial question is not only “how long does my algorithm run?” but also “**how do we prove that one problem is at least as hard as another?**”. The central tool is the **reduction**.

A reduction from decision problem A to decision problem B is a way to transform every input x of A into an input f(x) of B such that the **YES/NO answer is preserved in both directions**. If the transformation runs in polynomial time, we write:

\[
\boxed{A\le_p B.}
\]

How to read it: “**A is polynomial-time reducible to B**” or “**A is no harder than B under this reduction**.”

Here is an easily confused point: to prove **B is NP-hard**, we usually take **a problem A already known to be NP-hard** and construct:

\[
\boxed{A\le_p B,}
\]

**not** B≤pA.

After this lesson, you should be able to:

1. Distinguish **decision problems**, search problems, and optimization problems.
2. State the exact definition of polynomial-time many-one / Karp reduction.
3. Understand why both the **“if and only if”** condition and polynomial-time construction of f are mandatory.
4. Read the arrow A≤pB correctly and infer which problem is **at least as hard as** which.
5. Distinguish **P**, **NP**, **NP-hard**, **NP-complete**, and the two separate steps for proving NP-completeness.
6. Apply **transitivity** of reductions.
7. Follow a standard reduction with a complete proof: **3-SAT ≤p CLIQUE**.
8. Test the example in Java 17+, including graph construction, clique verification, and brute-force oracles for small cases.
9. Know the additional reductions **CLIQUE ≤p INDEPENDENT SET ≤p VERTEX COVER**.
10. Spot common fallacies, especially **reversing the arrow**, proving only one direction, or treating P≠NP as proven.

---

## 1. Decision problems and input encoding

NP-completeness theory is usually stated for **decision problems**, whose answers are in:

```text
YES / NO
```

Examples:

**CLIQUE (decision):** given an undirected graph G and integer k, does G contain a set of at least k vertices such that **every pair of vertices in the set is adjacent**?

**3-SAT (decision):** given a Boolean formula in CNF where every clause has three literal positions (allowing repetition for padding), is there a variable assignment making the formula **true**?

**VERTEX COVER (decision):** given G and k, is there a set of **at most k vertices** such that every edge of G has at least one endpoint in the set?

### 1.1. Difference from optimization problems

**MAX-CLIQUE optimization:** find the size of the largest clique and/or the clique itself.

**CLIQUE decision:** only asks whether there is a clique of size **at least k**.

If a fast optimization algorithm for MAX-CLIQUE exists, we can answer decision CLIQUE quickly by comparing the optimal size with k. Yet the reverse direction requires describing an additional mechanism using the decision oracle, typically binary search over k to find the size, and **self-reduction** if recovering a concrete solution is needed.

One must not state conclusions about search/optimization hardness without clarifying the link to the decision version.

### 1.2. Using the language of strings

In complexity theory, a decision problem can be viewed as a language:

\[
A\subseteq\{0,1\}^*.
\]

An input string x has answer YES if and only if:

\[
x\in A.
\]

Graphs, Boolean formulas, numbers k, or other structures all require a **finite encoding** into bit strings. Notation |x| denotes the **input encoding length**, not merely vertex count or a number's magnitude.

When claiming an algorithm runs in polynomial time, understand that as polynomial in **encoding length**. For example, a binary-written integer N takes only O(log N) bits, so an O(N)-iteration algorithm is **pseudo-polynomial**, not necessarily polynomial in input length.

### 1.3. Invalid inputs

When a problem is defined as a language, invalid encodings are conventionally excluded from the language or given a clear handling rule. In a reduction, ensure f produces a **valid input** of problem B or handles invalid inputs consistently.

A valid reduction does not just work for a few cherry-picked examples; it must work on **every input in the domain of problem A**.

---

## 2. Definition of polynomial-time many-one reduction

We write:

\[
\boxed{A\le_p B}
\]

if there exists a function f **computable in time polynomial in |x|** such that for **every** input x:

\[
\boxed{
x\in A\iff f(x)\in B.
}
\]

Two indispensable requirements:

1. **Fast to compute:** construct f(x) in O(|x|^c) time for some constant c.
2. **Preserves YES/NO answers:** x is YES for A **if and only if** f(x) is YES for B.

### 2.1. The two-way condition

The logical equivalence:

\[
x\in A\iff f(x)\in B
\]

is equivalent to **two implications**:

- **Forward direction:** if x is YES for A, then f(x) is YES for B.
- **Reverse direction:** if f(x) is YES for B, then x is YES for A.

Or phrased on the NO side:

- If x is NO for A, then f(x) must be NO for B.

If only the forward direction is proven, a NO instance x could map to a YES instance f(x). Then an algorithm solving B could falsely return YES for A, so the transformation is **not** a valid many-one reduction.

### 2.2. Function f must not “solve A first”

A reduction may inspect and reshape input structure, yet must construct f(x) **in polynomial time**. A trick such as:

```text
If x is in A: output a YES-instance of B.
If x is not in A: output a NO-instance of B.
```

is not a useful proof when testing “is x in A?” is itself the hard problem to solve and lacks a polynomial algorithm.

A reduction must describe a **concrete, fast-to-compute input transformation**, independent of knowing A's answer beforehand.

### 2.3. Output size

If f(x) is output bit by bit in a standard computation model running in polynomial time, output length cannot exceed that runtime, so:

\[
|f(x)|\le\operatorname{poly}(|x|).
\]

When writing a proof, still verify that the **vertex count, edge count, variable count, clause count, and bit count** of the constructed instance are polynomial in the original instance's length.

If a transformation generates exponentially long data, it is not a polynomial-time reduction.

### 2.4. Diagram of using a reduction

```text
Input x of A
    |
    | f(x): transform in polynomial time
    v
Input y=f(x) of B
    |
    | Algorithm / oracle solving B
    v
YES/NO answer of B
    |
    | Directly gives YES/NO answer of A
    v
Result for A
```

Thus, **if B can be solved quickly, A can be solved quickly** by preprocessing x→f(x) and invoking B's algorithm.

---

## 3. Reading the direction A≤pB correctly

From:

\[
A\le_p B
\]

we know **A is no harder than B** under the reduction used. One can think of B as expressive enough to represent every instance of A after a polynomial-time conversion.

**A sentence worth memorizing:**

> To prove problem B is hard, transform a **known hard** problem A into B: A≤pB.

### 3.1. Reasoning about fast algorithms

If:

\[
A\le_p B,\qquad B\in P,
\]

then:

\[
\boxed{A\in P}.
\]

Because we can construct f(x) quickly, solve f(x) with B's polynomial algorithm, and return A's answer.

This is the **easiness** propagation direction:

```text
B easy  ==>  A easy
when A <=p B
```

### 3.2. Reasoning about hardness

If:

\[
A\text{ is NP-hard},\qquad A\le_p B,
\]

then:

\[
\boxed{B\text{ is NP-hard}.}
\]

Reason: for every L∈NP, since A is NP-hard, L≤pA. Combining with A≤pB and transitivity:

\[
L\le_p A\le_p B.
\]

Hence every NP problem reduces to B.

This is the **hardness** propagation direction:

```text
A hard  ==>  B hard
when A <=p B
```

### 3.3. Never reverse the arrow

From `A≤pB`, one **cannot automatically infer `B≤pA`**.

Similarly:

- From A∈P and A≤pB, one **cannot** infer B∈P.
- From B NP-hard and A≤pB, one **cannot** infer A is NP-hard.
- From A NP-hard and B≤pA, one **cannot** infer B is NP-hard.

Even a trivial problem can be reduced to a very hard problem. Therefore the arrow direction is **vital**.

### 3.4. Table of valid and invalid inferences

| Known | Valid conclusion |
| --- | --- |
| `A≤pB`, B∈P | A∈P |
| `A≤pB`, B∈NP | A∈NP |
| `A≤pB`, A NP-hard | B NP-hard |
| `A≤pB`, A NP-complete | B NP-hard |
| `A≤pB`, A NP-complete, B∈NP | B NP-complete |
| `A≤pB`, A∈P | **Does not** imply B∈P |
| `A≤pB`, B NP-hard | **Does not** imply A NP-hard |
| `A≤pB`, A NP-hard | **Does not** imply B∈NP |
| `A≤pB` | **Does not** imply `B≤pA` |

The row “B∈NP ⇒ A∈NP” holds because one can take the NP certificate for f(x) and run its verification algorithm after computing f(x), which is polynomial.

---

## 4. Review of P, NP, NP-hard, and NP-complete

### 4.1. Class P

P is the class of **decision** problems having a deterministic algorithm running in polynomial time in input length.

Example under standard representations: checking whether two vertices are connected by a path in an undirected graph can be done with DFS/BFS in polynomial time.

### 4.2. Class NP

NP is the class of decision problems where a **YES certificate can be verified** in polynomial time, with the certificate having length polynomial in the input.

For CLIQUE(G,k), the certificate is **k vertices**. Checking distinctness and that all:

\[
\binom{k}{2}
\]

pairs have edges is a polynomial procedure.

**NP does not mean “not polynomial.”** NP stands for *nondeterministic polynomial time*. We know:

\[
\boxed{P\subseteq NP}.
\]

Whether P=NP or P≠NP remains an open question in modern complexity theory.

### 4.3. NP-hard

A problem B is **NP-hard** under polynomial-time many-one reductions if:

\[
\boxed{\forall L\in NP,\quad L\le_p B.}
\]

This definition **does not require B∈NP**. An NP-hard problem can lie outside NP; for non-decision problems, clarify the reduction/definition used.

### 4.4. NP-complete

A problem B is **NP-complete** if:

\[
\boxed{B\in NP}
\]

and:

\[
\boxed{B\text{ is NP-hard}.}
\]

To prove a new problem B is NP-complete, there are **two separate tasks**:

1. **Prove B∈NP:** exhibit a YES certificate and a polynomial-time verifier.
2. **Prove B is NP-hard:** pick a known NP-complete (or NP-hard) problem A and construct `A≤pB`.

Proving NP-hardness without proving B∈NP is **insufficient** to conclude NP-completeness.

### 4.5. Does not by itself prove P≠NP

If an NP-hard problem B belongs to P, then P=NP. Therefore when proving B is NP-hard, we typically state:

> If B has a polynomial-time algorithm, then P=NP.

**Do not** unconditionally say “B cannot have a polynomial-time algorithm” merely from NP-hardness, because that assumes or requires proving P≠NP.

---

## 5. General recipe for proving a problem NP-complete

Suppose the goal is to prove **B is NP-complete** and we already know **A is NP-complete**.

### Step 1 — Define the decision version of B

Must have an exact YES/NO question, input, and clear encoding. For example, “does a solution of cost ≤K exist?” differs from “find the optimal solution” without a conversion.

### Step 2 — Prove B∈NP

Propose a short certificate and a verification algorithm:

```text
Input instance I
Certificate C (polynomial length)
Verify(I,C) runs in polynomial time
Verify accepts if and only if I is a YES-instance
```

For problems asking about existence of a structure, the certificate is usually that structure itself.

### Step 3 — Choose a known hard source problem A

Standard choices: SAT, 3-SAT, CLIQUE, INDEPENDENT SET, VERTEX COVER, 3-COLORING, HAMILTONIAN CYCLE, SUBSET SUM (each version must be precisely defined).

Pick a problem **structurally close to B** so the transformation is natural and easy to prove.

### Step 4 — Construct f from A to B

For every instance x of A, construct f(x) as an instance of B. Do not invoke an A-solver during construction.

### Step 5 — Prove both directions

\[
x\in A\Rightarrow f(x)\in B
\]

and:

\[
f(x)\in B\Rightarrow x\in A.
\]

One direction alone is insufficient.

### Step 6 — Prove polynomial time and size

Explicitly count the structures created and construction work. E.g., O(m) vertices, O(m²) edges ⇒ building adjacency table takes O(m²).

### Step 7 — Conclude in the right direction

Since A is NP-hard and A≤pB, deduce B is NP-hard. Combined with B∈NP, deduce:

\[
\boxed{B\text{ is NP-complete}.}
\]

---

## 6. Standard example: 3-SAT ≤p CLIQUE

This is a classic reduction that clearly illustrates the **direction of hardness arguments**.

We already know 3-SAT is NP-complete from foundational NP-completeness results. This example aims to prove **CLIQUE is NP-hard**, then prove CLIQUE∈NP to conclude NP-completeness.

### 6.1. Definition of 3-SAT

A 3-CNF formula:

\[
F=C_1\land C_2\land\cdots\land C_m,
\]

each clause `C_i` is the OR of **exactly three literal positions**:

\[
C_i=(\ell_{i,1}\lor\ell_{i,2}\lor\ell_{i,3}).
\]

A literal is a variable x or negation ¬x. Repeated literals inside one clause are permitted when padding clauses shorter than three literals.

Question: is there a true/false assignment to variables making F true?

### 6.2. Definition of CLIQUE

Input is a simple undirected graph `G=(V,E)` and an integer k.

A k-vertex clique is a set:

\[
S\subseteq V,\quad |S|=k
\]

such that every two distinct vertices in S are connected by an edge.

The decision version asks whether a clique of size **at least k** exists. If a clique larger than k exists, taking any k vertices from it is a clique of size k, so we can witness it with exactly k vertices.

### 6.3. Constructing the graph from formula F

With m clauses, create **three vertices per clause**, corresponding to the three literal positions:

\[
v_{i,1},v_{i,2},v_{i,3}.
\]

Total:

\[
\boxed{|V|=3m}.
\]

Create an edge between `v_{i,a}` and `v_{j,b}` **if and only if**:

1. `i\ne j`: the two vertices belong to **two different clauses**.
2. The two corresponding literals are **not a negated pair**.

That is, never connect x and ¬x, and **never connect two vertices in the same clause**.

Set the clique threshold:

\[
\boxed{k=m}.
\]

Function f sends formula F to:

\[
f(F)=(G_F,m).
\]

### 6.4. Meaning of edges

If two literals come from different clauses and do not conflict, they can simultaneously be assigned true in at least one assignment consistent with those two literals.

The graph only connects **compatible** choices. A clique of size m will select compatible literals from m different clauses.

### 6.5. Concrete example

Given:

\[
F=
(x_1\lor x_2\lor x_3)
\land
(\neg x_1\lor x_2\lor x_3)
\land
(\neg x_2\lor\neg x_3\lor x_1).
\]

Here m=3, so build 9 vertices and ask whether the graph has a clique of size k=3.

Number vertices from 0:

| ID | Clause | Literal |
| ---: | ---: | --- |
| 0 | C1 | x1 |
| 1 | C1 | x2 |
| 2 | C1 | x3 |
| 3 | C2 | ¬x1 |
| 4 | C2 | x2 |
| 5 | C2 | x3 |
| 6 | C3 | ¬x2 |
| 7 | C3 | ¬x3 |
| 8 | C3 | x1 |

There are 27 vertex pairs across different clauses, of which 6 are complementary literal pairs and lack edges; the graph retains:

\[
\boxed{21\text{ edges}.}
\]

A satisfying assignment for F:

```text
x1=true
x2=true
x3=false
```

We pick:

- v0 = x1 from C1.
- v4 = x2 from C2.
- v8 = x1 from C3.

These literals can all be true together, belong to three distinct clauses, and have no negated pair. Hence:

\[
\boxed{\{0,4,8\}\text{ is a clique of size }3}.
\]

### 6.6. NO example

Given:

\[
F_{\mathrm{NO}}=
(x_1\lor x_1\lor x_1)
\land
(\neg x_1\lor\neg x_1\lor\neg x_1).
\]

This formula is equivalent to `x_1\land\neg x_1`, hence **unsatisfiable**.

The graph has six vertices, target k=2. There are no edges between the two clauses because every literal in the first clause is x1 and every literal in the second is ¬x1 — always conflicting.

Thus:

\[
|V|=6,\quad |E|=0,\quad k=2,
\]

no clique of size 2 exists. Both sides return **NO**.

---

## 7. Proof of correctness for 3-SAT ≤p CLIQUE

We must prove precisely:

\[
\boxed{
F\text{ is satisfiable}
\iff
G_F\text{ has a clique of size }m.
}
\]

### 7.1. Forward direction: SAT ⇒ CLIQUE

Suppose there exists a variable assignment making F true.

Since:

\[
F=C_1\land\cdots\land C_m
\]

is true, **each clause has at least one true literal**.

For each C_i, choose **one true literal** and its corresponding vertex v_(i,a). We have m selected vertices.

Any two selected vertices:

- Belong to different clauses since only one is picked per clause.
- Cannot be x and ¬x, because one assignment cannot make both x and ¬x true.

By the edge construction rule, **every pair of selected vertices is adjacent**. Thus they form a clique of size m.

### 7.2. Reverse direction: CLIQUE ⇒ SAT

Suppose G_F has a clique S of size m.

Because **there are no edges between vertices in the same clause**, a clique cannot contain two vertices from the same clause.

There are exactly m clauses and S has m vertices, so **S contains exactly one vertex from each clause**.

The corresponding literals contain no x and ¬x pair, because if a complementary pair were present, those two vertices **would have no edge**, contradicting that S is a clique.

Therefore the chosen set of literals is **consistent**. We build an assignment:

- If literal x_i is chosen, set x_i=true.
- If literal ¬x_i is chosen, set x_i=false.
- Unconstrained variables may be assigned arbitrarily.

No x_i and ¬x_i are both chosen, so this assignment is valid. Each clause has a chosen literal assigned true. Thus all clauses are true, meaning F is satisfiable.

### 7.3. Polynomial time of the construction

With m clauses:

- Create 3m vertices: **O(m)**.
- Examine at most:
  \[
  \binom{3m}{2}=O(m^2)
  \]
  pairs to decide whether an edge exists.
- Each comparison of two literals by variable and sign is a finite operation on the given representation.
- Adjacency list/matrix size is at most O(m²), polynomial in the input formula size.

Thus f is constructed **in polynomial time**.

### 7.4. Conclusion on hardness

Because 3-SAT is NP-complete, and in particular NP-hard, and:

\[
3\text{-SAT}\le_p\text{CLIQUE},
\]

therefore:

\[
\boxed{\text{CLIQUE is NP-hard}.}
\]

Yet to conclude CLIQUE is **NP-complete**, we still need CLIQUE∈NP.

### 7.5. CLIQUE belongs to NP

A YES certificate is a list of k vertices.

Verification algorithm:

1. Check that all IDs exist and are distinct.
2. For every pair of IDs in the list, check that they share an edge.
3. Accept when there are k vertices and all pairs are adjacent.

There are O(k²) edge checks using an adjacency matrix, and certificate length is O(k log|V|) bits; since k≤|V| in any YES instance, the verification procedure is polynomial.

Hence:

\[
\boxed{\text{CLIQUE}\in NP}.
\]

Combined:

\[
\boxed{\text{CLIQUE is NP-complete}.}
\]

---

## 8. Java 17+: building the 3-SAT → CLIQUE reduction

The code below demonstrates **both the transformation and the verification steps**. The reduction part only builds the graph from the formula and does not search for a SAT solution.

The code also includes two **brute-force oracles**, used only on small instances to verify examples:

- `bruteSat`: checks up to 2^v assignments.
- `bruteClique`: finds a target clique via backtracking.

**The two oracles are not part of the reduction algorithm**, have exponential worst-case runtime, and must not be used as evidence that f builds in polynomial time.

File: **`ThreeSatToCliqueDemo.java`**.

```java
import java.util.Arrays;
import java.util.Objects;

public final class ThreeSatToCliqueDemo {

    // Variables are numbered from 0 to variables-1.
    public record Literal(int variable, boolean positive) {
        public boolean valueUnder(boolean[] assignment) {
            boolean value = assignment[variable];
            return positive ? value : !value;
        }
    }

    // Exactly three literal occurrences per clause.
    public record Formula(int variables, Literal[][] clauses) {
    }

    public record Vertex(
            int clauseIndex,
            int literalIndex,
            Literal literal) {
    }

    public record CliqueInstance(
            Vertex[] vertices,
            boolean[][] edges,
            int target) {
    }

    private static Literal pos(int variable) {
        return new Literal(variable, true);
    }

    private static Literal neg(int variable) {
        return new Literal(variable, false);
    }

    private static boolean complementary(
            Literal a, Literal b) {

        return a.variable() == b.variable()
                && a.positive() != b.positive();
    }

    // Polynomial-time reduction: 3-SAT -> CLIQUE.
    public static CliqueInstance reduce(Formula formula) {
        Objects.requireNonNull(formula, "formula");

        if (formula.variables() < 1
                || formula.clauses() == null
                || formula.clauses().length < 1) {
            throw new IllegalArgumentException(
                    "Need variables and nonempty clauses");
        }

        for (Literal[] clause : formula.clauses()) {
            if (clause == null || clause.length != 3) {
                throw new IllegalArgumentException(
                        "Every clause must have exactly 3 literals");
            }

            for (Literal literal : clause) {
                if (literal == null
                        || literal.variable() < 0
                        || literal.variable() >= formula.variables()) {
                    throw new IllegalArgumentException(
                            "Invalid literal");
                }
            }
        }

        int m = formula.clauses().length;

        if (m > Integer.MAX_VALUE / 3) {
            throw new IllegalArgumentException(
                    "Too many clauses for array indexing");
        }

        Vertex[] vertices = new Vertex[3 * m];
        int out = 0;

        for (int c = 0; c < m; c++) {
            for (int p = 0; p < 3; p++) {
                vertices[out++] =
                        new Vertex(c, p, formula.clauses()[c][p]);
            }
        }

        boolean[][] edge = new boolean[vertices.length]
                                      [vertices.length];

        for (int i = 0; i < vertices.length; i++) {
            for (int j = i + 1; j < vertices.length; j++) {
                Vertex a = vertices[i];
                Vertex b = vertices[j];

                boolean compatible =
                        a.clauseIndex() != b.clauseIndex()
                        && !complementary(
                                a.literal(), b.literal());

                edge[i][j] = compatible;
                edge[j][i] = compatible;
            }
        }

        return new CliqueInstance(vertices, edge, m);
    }

    public static boolean satisfies(
            Formula formula,
            boolean[] assignment) {

        if (assignment.length != formula.variables()) {
            throw new IllegalArgumentException(
                    "Assignment length must match variables");
        }

        for (Literal[] clause : formula.clauses()) {
            boolean clauseTrue = false;

            for (Literal literal : clause) {
                if (literal.valueUnder(assignment)) {
                    clauseTrue = true;
                    break;
                }
            }

            if (!clauseTrue) {
                return false;
            }
        }

        return true;
    }

    // Polynomial-time verification of a clique certificate.
    public static boolean isClique(
            CliqueInstance graph, int[] selected) {

        if (selected == null
                || selected.length != graph.target()) {
            return false;
        }

        int n = graph.vertices().length;

        for (int i = 0; i < selected.length; i++) {
            int a = selected[i];

            if (a < 0 || a >= n) {
                return false;
            }

            for (int j = 0; j < i; j++) {
                int b = selected[j];

                if (a == b || !graph.edges()[a][b]) {
                    return false;
                }
            }
        }

        return true;
    }

    public static int countEdges(CliqueInstance graph) {
        int count = 0;
        int n = graph.vertices().length;

        for (int i = 0; i < n; i++) {
            for (int j = i + 1; j < n; j++) {
                if (graph.edges()[i][j]) {
                    count++;
                }
            }
        }

        return count;
    }

    // Exponential oracle: SMALL examples only.
    private static boolean bruteSat(Formula formula) {
        int variables = formula.variables();

        if (variables > 20) {
            throw new IllegalArgumentException(
                    "Brute SAT demo limited to 20 variables");
        }

        boolean[] assignment = new boolean[variables];
        int combinations = 1 << variables;

        for (int mask = 0; mask < combinations; mask++) {
            for (int v = 0; v < variables; v++) {
                assignment[v] = (mask & (1 << v)) != 0;
            }

            if (satisfies(formula, assignment)) {
                return true;
            }
        }

        return false;
    }

    // Exponential oracle: SMALL graphs only.
    private static boolean bruteClique(
            CliqueInstance graph) {

        int[] chosen = new int[graph.target()];
        return searchClique(graph, 0, chosen, 0);
    }

    private static boolean searchClique(
            CliqueInstance graph,
            int start,
            int[] chosen,
            int depth) {

        if (depth == chosen.length) {
            return true;
        }

        int n = graph.vertices().length;
        int stillNeeded = chosen.length - depth;

        for (int v = start; v <= n - stillNeeded; v++) {
            boolean valid = true;

            for (int i = 0; i < depth; i++) {
                if (!graph.edges()[chosen[i]][v]) {
                    valid = false;
                    break;
                }
            }

            if (valid) {
                chosen[depth] = v;

                if (searchClique(
                        graph, v + 1, chosen, depth + 1)) {
                    return true;
                }
            }
        }

        return false;
    }

    public static void main(String[] args) {
        // F = (x1|x2|x3) & (!x1|x2|x3)
        //   & (!x2|!x3|x1).
        Formula yes = new Formula(3, new Literal[][] {
                {pos(0), pos(1), pos(2)},
                {neg(0), pos(1), pos(2)},
                {neg(1), neg(2), pos(0)}
        });

        CliqueInstance graph = reduce(yes);
        boolean[] assignment = {true, true, false};
        int[] selected = {0, 4, 8};

        System.out.println(
                "Assignment satisfies: "
                        + satisfies(yes, assignment));
        System.out.println(
                "Graph vertices: " + graph.vertices().length);
        System.out.println(
                "Graph edges: " + countEdges(graph));
        System.out.println(
                "Target clique size: " + graph.target());
        System.out.println(
                "Selected vertices: " + Arrays.toString(selected));
        System.out.println(
                "Selected is clique: " + isClique(graph, selected));
        System.out.println(
                "YES SAT oracle: " + bruteSat(yes));
        System.out.println(
                "YES CLIQUE oracle: " + bruteClique(graph));

        // (x1|x1|x1) & (!x1|!x1|!x1).
        Formula no = new Formula(1, new Literal[][] {
                {pos(0), pos(0), pos(0)},
                {neg(0), neg(0), neg(0)}
        });

        CliqueInstance noGraph = reduce(no);

        System.out.println(
                "NO graph vertices: "
                        + noGraph.vertices().length);
        System.out.println(
                "NO graph edges: " + countEdges(noGraph));
        System.out.println(
                "NO target clique size: " + noGraph.target());
        System.out.println(
                "NO SAT oracle: " + bruteSat(no));
        System.out.println(
                "NO CLIQUE oracle: " + bruteClique(noGraph));

        boolean invalidClauseRejected = false;

        try {
            reduce(new Formula(2, new Literal[][] {
                    {pos(0), pos(1)}
            }));
        } catch (IllegalArgumentException ex) {
            invalidClauseRejected = true;
        }

        System.out.println(
                "Invalid clause rejected: "
                        + invalidClauseRejected);
    }
}
```

### 8.1. Compiling and running

Using **JDK 17+**:

```bash
javac ThreeSatToCliqueDemo.java
java ThreeSatToCliqueDemo
```

**Expected stdout:**

```text
Assignment satisfies: true
Graph vertices: 9
Graph edges: 21
Target clique size: 3
Selected vertices: [0, 4, 8]
Selected is clique: true
YES SAT oracle: true
YES CLIQUE oracle: true
NO graph vertices: 6
NO graph edges: 0
NO target clique size: 2
NO SAT oracle: false
NO CLIQUE oracle: false
Invalid clause rejected: true
```

### 8.2. Vertex and edge definitions in code

Each `Vertex` stores:

- `clauseIndex`: which clause it belongs to.
- `literalIndex`: which position in that clause.
- `literal`: variable and negation sign.

Vertex IDs are assigned in clause order, three consecutive IDs per clause.

`complementary` returns true when two literals share the same variable with opposite signs.

In `reduce`:

```java
boolean compatible =
        a.clauseIndex() != b.clauseIndex()
        && !complementary(a.literal(), b.literal());
```

Both conditions must hold **simultaneously**. Omitting the different-clause constraint lets a clique pick multiple literals from one clause, breaking the “clique ⇒ one literal per clause” direction. Omitting complementary literal avoidance lets a clique pick contradictory choices.

### 8.3. Reduction does not call oracles

The `reduce` method only:

1. Checks that the input has exactly 3 literals per clause.
2. Creates 3m vertices.
3. Builds edges for pairs across different clauses without conflict.
4. Returns threshold k=m.

**It never calls `bruteSat` or `bruteClique`.** The two brute-force methods are invoked only inside `main` to illustrate results and test.

Having exponential oracles in the demo program **does not** alter the conclusion: **the reduction itself still runs in polynomial time**.

### 8.4. Verifying the CLIQUE certificate

`isClique` takes a graph and exactly k IDs:

- Rejects out-of-range IDs.
- Rejects duplicate IDs.
- Rejects when any two vertices lack an edge.

This is a **certificate verification** algorithm, not a clique-finding algorithm. Since the number of certificate pairs is O(k²), it demonstrates polynomial-time verifiability.

### 8.5. Limitations and contract

- The code only accepts formulas with **at least one clause**, at least one variable, and each clause having exactly **three literal positions**; 3-CNF allowing shorter clauses can pad literals before calling.
- Literals contain variable IDs in `0..variables−1`.
- Demo inputs use small m. `boolean[3m][3m]` needs O(m²) memory and might not fit in RAM if m is huge, though that is a practical resource issue and does not negate the polynomial bound.
- `bruteSat` is capped at 20 variables to avoid huge enumeration. It serves only for testing and is not part of the reduction.
- `bruteClique` backtracks over subsets, exponential in the worst case; not a polynomial algorithm.
- Java `record` retains array references, so if used as a general library add defensive copying against array mutation. The demo builds the graph and does not mutate arrays after reducing.
- The CLIQUE version uses simple undirected graphs, with no self-loops in the adjacency matrix.

---

## 9. Chained reductions: CLIQUE → INDEPENDENT SET → VERTEX COVER

Another easy-to-visualize reduction that helps practice arrow direction.

### 9.1. Definition of independent set

A set I is an **independent set** if no two distinct vertices in I are connected by an edge.

The **INDEPENDENT SET** decision problem asks: does graph G have an independent set of size **at least k**?

### 9.2. Complement graph

Given a simple undirected graph G=(V,E), the **complement graph** `\overline G` has the same vertices V and an edge between u≠v **if and only if G lacks that edge**.

If S is a clique in G, every pair of vertices in S has an edge in G, so **none have an edge** in `\overline G`; S is an independent set of the complement graph.

The converse also holds.

Therefore:

\[
\boxed{
(G,k)\in\text{CLIQUE}
\iff
(\overline G,k)\in\text{INDEPENDENT SET}.
}
\]

Building the complement graph takes O(|V|²) by scanning all pairs, so:

\[
\boxed{
\text{CLIQUE}\le_p\text{INDEPENDENT SET}.
}
\]

Note: keep **k** unchanged and complement edges only between **distinct** vertices, adding no self-loops.

### 9.3. Independent set and vertex cover

A **vertex cover** C is a set of vertices such that every edge of G has at least one endpoint in C.

For the same graph G, set I is independent if and only if the vertex complement `V\setminus I` is a vertex cover.

Proof:

- If I is independent, no edge has both endpoints in I. Thus every edge has at least one endpoint in `V\setminus I`, making it a vertex cover.
- If C is a vertex cover, no edge has both endpoints in `V\setminus C`, so `V\setminus C` is independent.

With `N=|V|`:

\[
\boxed{
(G,k)\in\text{INDEPENDENT SET}
\iff
(G,N-k)\in\text{VERTEX COVER},
}
\]

within the valid range of k (or under a consistent convention when k<0 or k>N).

The reduction simply keeps G and changes parameter k to N−k:

\[
\boxed{
\text{INDEPENDENT SET}
\le_p
\text{VERTEX COVER}.
}
\]

### 9.4. Chain of hardness arrows

```text
3-SAT
  |
  | polynomial reduction
  v
CLIQUE
  |
  | complement graph, keep k
  v
INDEPENDENT SET
  |
  | same graph, new threshold |V|-k
  v
VERTEX COVER
```

Since 3-SAT is NP-hard and reductions are transitive:

\[
3\text{-SAT}\le_p
\text{CLIQUE}\le_p
\text{INDEPENDENT SET}\le_p
\text{VERTEX COVER},
\]

all three downstream graph problems are NP-hard. To call each NP-complete, one must also show they **belong to NP**; clique/independent set/vertex cover certificates are all easy to verify in polynomial time.

---

## 10. Transitivity and equivalence

### 10.1. Transitivity

If:

\[
A\le_p B
\]

via function f, and:

\[
B\le_p C
\]

via function g, then:

\[
\boxed{A\le_p C}
\]

via function:

\[
h(x)=g(f(x)).
\]

Because both f and g are computable in polynomial time and the size of f(x) grows only polynomially, their composition h is also computable in polynomial time.

As for answers:

\[
x\in A
\iff f(x)\in B
\iff g(f(x))\in C.
\]

### 10.2. Why does intermediate size matter?

Suppose |f(x)|≤|x|^a and g runs in O(|y|^b) time; when y=f(x), g's cost in |x| is O(|x|^{ab}). Added to f's cost, it remains polynomial.

If f produced exponentially long output, this argument would fail. Hence the **polynomial-time f** requirement is essential.

### 10.3. Two-way reductions

If:

\[
A\le_p B
\quad\text{and}\quad
B\le_p A,
\]

the two problems are equivalent under polynomial-time many-one reductions, often denoted:

\[
A\equiv_p B.
\]

These are two **separate** proofs. One direction is insufficient to claim equivalence.

### 10.4. Reductions with P and NP

When A≤pB:

- If B∈P then A∈P.
- If B∈NP then A∈NP.
- If B is NP-hard and we only know A≤pB, we cannot conclude A is NP-hard.
- If A is NP-hard then B is NP-hard, regardless of whether B∈NP.

A mnemonic: a reduction A→B builds a **way to solve A via B**; therefore **easiness pulls backward**, while **hardness pushes forward**.

---

## 11. Many-one reductions vs Turing reductions

In standard NP-completeness proofs, `≤p` usually denotes a **Karp / many-one reduction**:

- Builds **one** instance f(x) of B.
- B's answer on f(x) is directly A's answer on x.
- The conversion runs in polynomial time.

Another type is a **polynomial-time Turing reduction**, denoted e.g.:

\[
A\le_T^p B.
\]

The algorithm solving A can query a **B-oracle multiple times, adaptively based on answers**, while total time outside the oracle remains polynomial.

This is a stronger notion of access to B. One must not silently use a proof that only gives a **Turing reduction** and claim to have established NP-hardness under the standard **many-one** definition if the problem/course requires Karp reductions.

### 11.1. When algorithm B returns more than YES/NO

A **search** problem can serve as an oracle to solve a decision problem, yet when proving NP-hardness for decision problem B one must clearly specify how to convert a search oracle into a YES/NO condition or construct the corresponding decision version.

### 11.2. When extra input restrictions exist

A reduction to a **specially restricted** problem must ensure every f(x) satisfies the target problem's restrictions. For instance, if problem B only accepts graphs with vertex degree ≤3, the 3-SAT→CLIQUE reduction above **does not automatically** yield graphs of degree ≤3. That proof cannot be reused directly for the restricted version without a new gadget/reduction.

### 11.3. Approximation-preserving reductions

Some approximation or optimization problems need reductions that preserve approximation ratios or solution structure. A many-one reduction for **YES/NO decision problems** is insufficient to deduce all approximation results for the optimization problem.

---

## 12. Common logical errors

### 12.1. Reversing the arrow

Wanting to prove B is NP-hard, yet proving:

\[
B\le_p A
\]

with A already known NP-hard. That only says B can be solved using A; it **does not** say B is hard.

**Correct:** prove `A≤pB`, with A NP-hard.

### 12.2. Proving only the YES direction

Constructing f so that:

\[
x\in A\Rightarrow f(x)\in B,
\]

without proving the converse. NO inputs of A could also map to YES of B. This proof is incomplete.

**Correct:** must have `x∈A⇔f(x)∈B`.

### 12.3. Proving only NP-hard and claiming NP-complete

Without proving B∈NP, concluding B is NP-complete **lacks foundation**. An NP-hard problem might not belong to NP.

### 12.4. Using an exponential algorithm inside the conversion

A transformation f is called a polynomial reduction only if the **time to build f** is polynomial in input size. One cannot brute-force SAT and then emit a corresponding YES or NO instance and call that a valid NP-hardness proof.

### 12.5. Saying “NP-hard means cannot be solved quickly”

NP-hard means every NP problem reduces to it. If an NP-hard problem is in P, then P=NP. Because P≠NP is unproven, one should not unconditionally assert that **no polynomial-time algorithm exists** for NP-hard problems.

### 12.6. Confusing “exactly k” with “at least k”

CLIQUE usually asks for a clique of **at least k**. If a clique larger than k is found, we can pick k vertices as a size-k clique. This is why the proof picks exactly k vertices without contradiction.

For other problems, switching between “exact,” “at least,” and “at most” requires re-proving equivalence rather than assuming it.

### 12.7. Failing to check gadget size

A reduction building extra structure per input element must count that the new vertices/edges/variables are polynomial. Saying “easily constructed” without counting size can miss exponential gadget blowup.

### 12.8. Ignoring special cases

Empty formulas, empty graphs, invalid threshold k, clauses with duplicate literals, graphs with self-loops, or inconsistent representations can alter definitions. Set a clear input contract and state how they are handled; do not ignore them so the two-way equivalence holds only on “nice” data.

### 12.9. Using the wrong class of reduction

Do not claim standard many-one NP-completeness when only a polynomial Turing reduction has been shown, unless the specific definition permits it and the consequence is appropriately proven.

### 12.10. Mixing decision problems with optimization

An NP-hardness proof for a decision version often implies hardness for the optimization problem via a simple transformation, yet one must **write out the threshold relation and how to use the optimal solution**. Do not treat the two versions as identical in input/output.

---

## 13. Reduction verification checklist

Before claiming A≤pB, answer all these questions:

1. **What are A and B?** Do both have clear inputs and YES/NO questions?
2. **How hard is A already known to be?** Is NP-hardness/NP-completeness established or only conjectured?
3. **Which problem am I proving hard?** Does the arrow point into the **target problem**?
4. **Is f(x) defined for every valid x of A?**
5. **Does f invoke solvers for A or B internally?** If so, must prove cost remains polynomial.
6. **Is YES ⇒ YES fully proven?**
7. **Is target YES ⇒ source YES fully proven?**
8. **Does NO ⇒ NO follow from the two-way equivalence?**
9. **Is the size of f(x) polynomial in |x|?**
10. **Is the time to construct f(x) polynomial?**
11. **Does the target instance satisfy all input restrictions of B?**
12. **If concluding NP-complete, is B∈NP proven separately?**
13. **Am I accidentally relying on P≠NP as a proven theorem?**
14. **Am I confusing Karp reduction with Turing reduction?**
15. **Have I tested small YES/NO cases to catch gadget bugs?**

Missing an element affecting correctness leaves only a **reduction idea**, not a complete proof.

---

## 14. Testing and counterexamples

### 14.1. Checking a reduction with independent oracles

For small 3-CNF instances, one can test:

1. Enumerate all variable assignments to determine whether F is satisfiable.
2. Build G_F and k=m using `reduce`.
3. Enumerate vertex sets of size k to determine whether G_F has a clique.
4. Compare the two Boolean results.

We require:

```text
bruteSat(F) == bruteClique(reduce(F))
```

for every test.

**A necessary condition for a valid reduction** is equivalence on every instance, not merely a few hundred tests. Brute force only helps catch implementation bugs; the **two-way proof** guarantees all inputs.

### 14.2. Important test cases

| Case | Expectation |
| --- | --- |
| Satisfiable formula with multiple clauses | G has a clique of size m |
| NO formula such as padded `x∧¬x` | G has no clique of size m |
| A clause with repeated literals | Still builds three vertices for the three positions |
| A clause containing both x and ¬x | Do not auto-delete clause; build strictly by rule |
| Two literals in the same clause | **No** edge created between them |
| Two complementary literals in different clauses | **No** edge created |
| Two compatible literals in different clauses | Edge present |
| Clause lacking three positions in the demo API | Rejected or pre-padded per contract |
| CLIQUE threshold from m clauses | Exactly k=m |

### 14.3. A counterexample if the different-clause rule is forgotten

If two vertices **in the same clause** are connected, a clique of size m could pick multiple vertices from one clause while picking no literal from another clause. The reverse direction “clique ⇒ every clause satisfied” breaks.

This is why the edge rule simultaneously requires **different clauses** and **no conflict**.

### 14.4. A counterexample if checking complementary literals is forgotten

If x and ¬x in different clauses are connected, a clique could pick two literals that cannot both be true. Then no satisfying assignment can be derived.

### 14.5. Limitations of random tests

Random tests may skew toward easily satisfiable formulas (many literals, few clauses) or easily UNSAT depending on distribution. Supplement with explicitly constructed NO cases, duplicate literals, unused variables, clauses containing both x and ¬x, and tightly constrained formulas.

---

## 15. Frequently asked questions about reduction direction

### “Does A≤pB mean B is easier than A?”

**No.** It means A can be converted into B quickly. If B has a polynomial-time algorithm, A does too. Hence in hardness reasoning, **B is at least as hard as A**.

### “To prove B is NP-hard, we transform B into 3-SAT, right?”

**Wrong direction.** One must transform **3-SAT or another NP-hard problem into B**:

\[
3\text{-SAT}\le_p B.
\]

### “If B is already NP-hard, is proving B≤pC enough for C to be NP-hard?”

**Yes**, provided B≤pC is polynomial-time many-one and preserves YES/NO in both directions. Then every NP problem reduces to B and onward to C.

### “If A≤pB and A has a polynomial algorithm, must B be polynomial?”

**Cannot be concluded.** A could be vastly simpler than B.

### “If A≤pB and B∈NP, is A in NP?”

**Yes.** Compute f(x) in polynomial time and use the NP certificate of f(x) to verify input A.

### “Is proving B is NP-hard enough to call B NP-complete?”

**Not yet.** B∈NP is also required.

### “If B is proven NP-complete, has it been proven B has no polynomial algorithm?”

**Not yet.** The accurate conclusion is: if B has a polynomial algorithm, then P=NP.

### “Can a reduction build multiple instances of B and query an oracle multiple times?”

That can be a **Turing reduction**. It is not automatically a **many-one** reduction used in the standard NP-complete definition.

---

## 16. Self-check exercises

### Exercise 1 — Definition
State precisely the two necessary conditions for A≤pB.

### Exercise 2 — Direction
To prove B is NP-hard from NP-complete A, should the arrow be A≤pB or B≤pA?

### Exercise 3 — Easiness pulls backward
From A≤pB and B∈P, what is deduced about A?

### Exercise 4 — Hardness pushes forward
From A NP-hard and A≤pB, what is deduced about B?

### Exercise 5 — NP membership
From A≤pB and B∈NP, can we conclude A∈NP?

### Exercise 6 — Insufficient information
From A≤pB and B NP-hard, can we conclude A is NP-hard?

### Exercise 7 — NP-complete
What two parts are required to prove B is NP-complete?

### Exercise 8 — P vs NP
If an NP-complete problem has a polynomial algorithm, what follows?

### Exercise 9 — The iff condition
Why is proving only A YES ⇒ B YES insufficient?

### Exercise 10 — Size
Why does generating exponentially many gadgets keep a reduction from being polynomial-time?

### Exercise 11 — Transitivity
If A≤pB and B≤pC, what is concluded?

### Exercise 12 — 3-SAT formula
A 3-CNF has m clauses; how many vertices are built in the reduction to CLIQUE?

### Exercise 13 — Threshold
What is the clique threshold k set to in the 3-SAT reduction?

### Exercise 14 — Edges
When are two vertices representing literals connected?

### Exercise 15 — SAT ⇒ CLIQUE
Explain how to pick a clique from a satisfying assignment.

### Exercise 16 — CLIQUE ⇒ SAT
Why must a clique of size m contain exactly one vertex from each clause?

### Exercise 17 — Contradictions
Why can the literals of a clique not contain both x and ¬x?

### Exercise 18 — Cost
With 3m vertices, why is checking all pairs to build edges polynomial?

### Exercise 19 — Certificate
What is a YES certificate for CLIQUE and how is it verified?

### Exercise 20 — YES example
For the three-clause formula in section 6, is `{0,4,8}` a clique?

### Exercise 21 — NO example
For `(x∨x∨x)∧(¬x∨¬x∨¬x)`, does the graph have a clique of size 2?

### Exercise 22 — Complement
By what transformation does CLIQUE(G,k) reduce to INDEPENDENT SET?

### Exercise 23 — Vertex cover
Why is an independent set of size ≥k equivalent to a vertex cover of size ≤|V|−k?

### Exercise 24 — Reverse reduction
Knowing CLIQUE≤pINDEPENDENT SET, does INDEPENDENT SET≤pCLIQUE follow automatically?

### Exercise 25 — Turing reduction
What is the main difference between a Karp reduction and a Turing reduction?

### Exercise 26 — Optimization problems
Why must one clarify optimization vs decision when proving NP-hardness?

### Exercise 27 — From pseudo-polynomial
Is an O(N) algorithm with N input in binary necessarily polynomial-time in the input?

### Exercise 28 — Restriction
Why does the 3-SAT→CLIQUE reduction above not prove CLIQUE is NP-hard on graphs of degree ≤3?

### Exercise 29 — Testing
Name an independent oracle for testing the 3-SAT→CLIQUE reduction on small instances.

### Exercise 30 — Counterexample
If edges are added between two vertices in the same clause, which step of the proof breaks?

### Suggested answers

1. There exists f computable in polynomial time and `x∈A⇔f(x)∈B` for all x.
2. `A≤pB`. The arrow **points into the problem being proven hard**.
3. A∈P.
4. B is NP-hard.
5. Yes, A∈NP via computing f and using the certificate for f(x).
6. No; that direction only shows A is no harder than B.
7. B∈NP and B is NP-hard.
8. P=NP; not a proven contradiction.
9. Because a NO-instance of A could map to a YES-instance of B.
10. The cost of writing/creating the output is already exponential in input length.
11. `A≤pC` via composition of the two reductions.
12. `3m` vertices.
13. `k=m`.
14. Different clauses **and** the two literals are not negations of each other.
15. Pick one true literal from each clause; true literals do not conflict so they form a clique.
16. There are no edges within the same clause, there are m clauses, and the clique has m vertices.
17. A complementary pair of literals has no edge by construction.
18. At most O(m²) vertex pairs; compatibility is checked for each pair.
19. A list of k vertex IDs; check distinctness and all pairwise edges in O(k²).
20. Yes; the three literals x1, x2, x1 are all compatible and come from three clauses.
21. No; the graph has six vertices and zero cross edges, so no 2-clique exists.
22. Take the complement graph `\overline G`, keeping k.
23. The vertex complement of an independent set is a vertex cover and vice versa.
24. It does not follow automatically without an argument; the reverse direction can be proven separately by taking the complement graph again.
25. Karp produces **one** target instance; Turing can query an oracle multiple times adaptively.
26. Because outputs differ; one must specify how to convert an optimization/search algorithm into a YES/NO solver.
27. No; binary representation length is only O(log N).
28. The constructed graph can have vertices of degree greater than 3, violating the input restriction.
29. Brute-force all Boolean assignments of the formula and all k-vertex subsets of the graph, comparing the two Boolean results.
30. The direction “clique ⇒ picking exactly one literal per clause” can fail.

---

## Key Summary

**Definition:** A≤pB if there exists a polynomial-time computable transformation f such that:

\[
\boxed{x\in A\iff f(x)\in B.}
\]

**Reading the direction right:**

```text
A <=p B

If B is easy (in P), then A is easy.
If A is hard (NP-hard), then B is hard.
```

**To prove B is NP-complete:**

1. Prove **B∈NP** using a certificate and polynomial-time verification algorithm.
2. Pick A already known NP-hard, construct **A≤pB**.
3. Prove **YES⇔YES** in both directions and that f runs in **polynomial time**.
4. Conclude B is NP-hard, combine with B∈NP to obtain B is NP-complete.

Standard example:

\[
\boxed{
3\text{-SAT}\le_p\text{CLIQUE}
\le_p\text{INDEPENDENT SET}
\le_p\text{VERTEX COVER}.
}
\]

**Things never to forget:** never reverse the arrow; never prove only one direction; never invoke an A-solver inside f without proving polynomial time; never call NP-hard NP-complete without showing NP membership; never assert P≠NP as proven; and never confuse many-one reductions with Turing reductions.
