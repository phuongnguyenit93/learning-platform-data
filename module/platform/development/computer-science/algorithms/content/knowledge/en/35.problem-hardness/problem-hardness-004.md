# Decision Problems, Certificates, and Solution Verification

> **Topic:** Computer Science Algorithms → **Problem Hardness**.  
> **Goal:** Distinguish **decision** problems (YES/NO) from search and optimization problems; grasp the definition of a **certificate/witness** and a polynomial-time **verifier**; accurately understand the relationships among **P, NP, coNP, NP-hard, NP-complete**; distinguish *finding a solution yourself* from *verifying a provided solution*. The lesson includes **5 standalone Java 17 programs** verifying certificates for CNF-SAT, CLIQUE, SUBSET SUM, HAMILTONIAN CYCLE, and GRAPH COLORING, valid/forged examples, correctness proofs, analysis in binary input size, and exercises with answers.

## 1. What question does a decision problem answer?

A **decision problem** takes an **instance** x and returns exactly one of two outcomes:

- **YES:** the instance has the requested property.
- **NO:** the instance does not have that property.

Examples:

- “Does graph G have a **clique of size at least k**?”
- “Can some elements of the sequence be chosen to sum to **exactly T**?”
- “Does Boolean formula F have **an assignment making F true**?”
- “Does the graph have a cycle visiting **every vertex exactly once** and returning to the start?”
- “Can the graph be colored using **at most k colors** so that the endpoints of every edge have different colors?”

A YES/NO answer is usually much shorter than **finding** a concrete solution.

### 1.1. Decision, search, and optimization

Three related yet distinct types of questions:

| Type | CLIQUE example | Output |
|---|---|---|
| **Decision** | Is there a clique ≥k? | YES/NO |
| **Search** | Exhibit a clique ≥k, if one exists | Vertex set or notice of non-existence |
| **Optimization** | How many vertices are in the largest clique? | Optimal value ω(G), possibly with vertices |

Similarly, optimization TSP asks for the shortest tour length, whereas **decision TSP** asks “Is there a tour with total cost ≤B?”.

For many problems, one can reduce **optimization** to multiple **decision** queries via binary search on the objective value given suitable bounds and representations. However, one must account for the bit-length of the threshold, and a YES/NO oracle does not automatically output a **path certificate** without a recovery mechanism.

### 1.2. A decision problem is a language

In complexity theory, we fix a valid encoding of instance x into a binary string:

`enc(x)∈{0,1}*`.

The problem corresponds to its **YES language**:

`L = { enc(x) | the answer for x is YES }`.

An algorithm solving a decision problem must distinguish members from non-members of L.

Syntactically malformed inputs are conventionally **rejected**, yet format validation **differs** from concluding that a valid instance is NO. The demos in this lesson use a clear convention: if instance/certificate data is malformed, `verify` returns `false`.

### 1.3. “Can verify quickly” does not mean “can find quickly”

A completed Sudoku is usually easy to check compared to filling it in yourself. A given TSP tour is easy to sum up compared to finding the shortest tour. This is **useful intuition** for understanding NP, yet formal definitions must rely on **encoding length** and polynomial time bounds.

## 2. Input size is bit count, not just object count

Polynomial complexity is measured in **the length of the input encoding string**, denoted `N=|enc(x)|`, not necessarily the numeric values in the input.

For example, an integer T encoded in binary requires `Θ(log2(T+1))` bits when T≥0. An algorithm taking O(nT) time can run very long when T is large, and **is not** polynomial in `n+log T` in general.

### 2.1. Graph structures

An n-vertex graph:

- An adjacency matrix `boolean[n][n]` occupies Θ(n²) entries; validating format/symmetry can take O(n²).
- An edge list with m edges occupies roughly O(m log n) bits plus information on n and encoding overhead.
- A set of k vertex IDs in `[0,n)` requires O(k log n) bits, not O(k) bits in the standard bit model.

If an algorithm is analyzed in operations on bounded Java `int` indices, one can state O(n²) **word operations**; to claim theoretical polynomiality, representation sizes of all numbers involved must be accounted for.

### 2.2. Large numeric data

SUBSET SUM has n numbers a_i and target T. Input size relates to the **total bit count of the numbers**, not just n. A certificate consists only of **the selected positions**, so it has polynomial length even if the sum exceeds `long`.

### 2.3. Encodings must not hide giant information

Complexity-class definitions use “reasonable” encodings convertible in polynomial time. Arbitrarily allowing a field to store a giant number as a single special symbol makes “polynomial” time claims misleading. When analyzing algorithms, declare the **binary/unary** encoding and data types.

## 3. What is a certificate (witness)?

A **YES certificate** is additional information w, usually a concrete solution structure, enabling fast verification that instance x truly belongs to L.

Examples:

| Problem | Possible YES certificate |
|---|---|
| SAT | True/false values of the variables |
| CLIQUE | List of k pairwise adjacent vertices |
| SUBSET SUM | List of indices of chosen numbers |
| HAMILTONIAN CYCLE | Permutation of vertices in tour order |
| k-COLORING | Color label for each vertex |
| Decision TSP | Tour order with cost ≤B |
| VERTEX COVER | List of vertices covering every edge |
| INDEPENDENT SET | List of vertices with no edge between any pair |

A certificate must be **tied to a specific instance**. One cannot use an assignment for formula F1 to assert F2 is satisfiable without checking it on F2.

### 3.1. Two mandatory logical conditions

A verifier `V(x,w)` must satisfy:

- **Completeness:** If x is YES, there exists **at least one** valid w such that `V(x,w)=true`.
- **Soundness:** If `V(x,w)=true`, then x **truly is YES**; forged certificates must not pass.

Both are essential. A `verify` function that **always returns false** has soundness vacuously yet lacks completeness. One that **always returns true** has completeness yet fails soundness.

### 3.2. Rejection is insufficient to claim NO

If `V(x,w)=false`, the valid conclusion is:

> “**This certificate w** does not confirm YES for x.”

It **does not** mean:

> “No other certificate exists, so x is definitely NO.”

For example, a set of 3 vertices failing to form a clique does not prevent the graph from having **a different set of 3 vertices** forming a clique.

### 3.3. A certificate is not generated by the verifier

The verifier receives w from outside and merely checks it. It does not need to pick SAT variables, search for cliques, search for tours, or enumerate subsets. **Finding w** itself may be the hard part.

## 4. Defining NP via polynomial-time verifiers

A language L belongs to NP if there exist:

- A polynomial p(N).
- A **deterministic** algorithm V running in polynomial time in N (when w has length bounded by p(N)).

Such that for every valid x:

`x ∈ L ⇔ there exists w, |w|≤p(|x|) and V(x,w)=1`.

The definition has two independent components:

1. **Certificate length** is bounded by a polynomial in input size.
2. **Verification cost** of the certificate does not exceed polynomial time.

Merely saying “once given the answer, checking is fast” without specifying the check procedure and certificate length does not prove NP membership.

### 4.1. Why does “nondeterministic” appear in the name NP?

NP stands for *nondeterministic polynomial time*. In the nondeterministic Turing machine model, a machine can “guess” w along a nondeterministic branch and verify it in polynomial time.

The certificate definition above is **equivalent** to this model at the language-class level. One should not interpret it as “a computer running randomly a few times guesses right” — nondeterminism is **a mathematical model**, not a practical efficient randomized algorithm.

### 4.2. Short certificates are not required for NO by NP's definition

NP characterizes **YES certificates**. A NO instance might not have a short NO certificate easily verifiable by the same mechanism.

The class **coNP** contains languages whose **complements lie in NP**. For example, UNSAT (unsatisfiable formulas) is in coNP because its complement SAT is in NP. One must not conclude from this that polynomial-size NO certificates exist for every SAT formula.

### 4.3. The case of P

P is the class of decision problems solvable in polynomial time **by a deterministic algorithm**. We have:

`P ⊆ NP`.

Given a polynomial-time decision algorithm, a verifier can **ignore w** and run the algorithm itself; equivalently, the certificate can be the empty string.

Every problem in P also has its complement language in P, by flipping YES/NO; thus:

`P ⊆ NP ∩ coNP`.

This does not establish `NP=coNP`.

## 5. NP, NP-hard, and NP-complete are not the same

| Concept | Core definition | Consequence |
|---|---|---|
| **P** | Decidable in deterministic polynomial time | Has a theoretically fast decision algorithm |
| **NP** | Has polynomial-length YES certificate and polynomial verifier | **Not necessarily** known how to find w quickly |
| **coNP** | Complement language is in NP | Concerns witnesses for NO of the original problem |
| **NP-hard** | Every problem in NP polynomial-time reduces to this problem | At least as hard as every NP problem under the chosen reduction |
| **NP-complete** | **Both in NP and NP-hard** | Hardest representatives inside NP |

**Fast verification of YES certificates only proves membership in NP**, **not** NP-hardness or NP-completeness.

### 5.1. Can be NP-hard without being in NP

An optimization problem or a language outside NP can still be NP-hard. Thus “NP-hard” does not automatically tell you it has a polynomial YES certificate, nor must it even be a decision problem.

### 5.2. Classic examples

- SAT and 3-SAT: NP-complete.
- CLIQUE decision: NP-complete.
- VERTEX COVER decision: NP-complete.
- HAMILTONIAN CYCLE decision (general graphs): NP-complete.
- SUBSET SUM decision with binary-encoded positive integers: NP-complete.
- 3-COLORING: NP-complete; **2-COLORING** is solvable in polynomial time via bipartiteness check.
- TSP decision in an appropriate general standard form: NP-complete; **TSP optimization** is commonly called NP-hard, and an optimization variant is not called an NP-complete language without converting it to decision form.

### 5.3. P versus NP

The question `P=?NP` **has no accepted solution**. A verifier running fast does not answer this question.

Do not write “NP are problems that cannot be solved quickly” or “NP means non-polynomial.” Those statements are false: P is a **subset of NP**.

## 6. Structure of a safe verifier

A verifier receives:

`Instance x` and `Certificate w`.

It must:

1. **Validate the format** of the instance: dimensions, data, graph conventions, target value.
2. **Validate the format** of the certificate: length, value types, index ranges.
3. **Check for forged data**: out-of-range IDs, invalid duplicate elements, non-existent edges, sum overflow.
4. **Directly check the property** requested by the problem.
5. Return true only when **all conditions hold**.

Do not use a partial check to accept early before confirming that the entire input structure is valid.

### 6.1. A verifier is not a search program

Bad design:

```text
verify(graph, certificate):
    if certificate is invalid:
        enumerate all cliques until one succeeds
    return success
```

This turns **verification** into **solving**. To prove NP membership, the verifier must use the supplied witness directly, without trying countless other witnesses.

### 6.2. Length of w

If w is short yet the “check w” routine actually runs an exponential-time function, **NP membership is still not proven**.

Conversely, trying **all** w can take exponential time, yet that does not affect **each verification of a single w** taking polynomial time.

### 6.3. Untrusted data

In Java, a certificate may come from an untrusted file/API. Check for null, negative IDs, out-of-bounds IDs, duplicate elements, asymmetric matrices, self-loops, or integer overflow. An exception instead of false may be an API quality bug; either way, neither is a YES confirmation.

## 7. CNF-SAT: certificate is a Boolean assignment

A Boolean formula in conjunctive normal form (CNF) is an **AND** of **clauses**, where each clause is an **OR** of literals. A literal is a variable x_i or its negation ¬x_i.

Example:

`F = (x1 ∨ ¬x2 ∨ x3) ∧ (¬x1 ∨ x2) ∧ (x2 ∨ ¬x3)`.

Question: Is there an assignment `(x1,x2,x3)` making F true?

### 7.1. Certificate

An array `boolean[n]` describing values for n variables; length O(n) bits in the mathematical model. A verifier scans each clause and checks that **at least one literal is true**.

With:

`x1=true, x2=true, x3=false`,

all three clauses evaluate to true. Thus F is YES and this array is a valid certificate.

With:

`x1=false, x2=true, x3=false`,

the first clause `(x1 ∨ ¬x2 ∨ x3)` is false. This certificate is **invalid**, even though F still has another satisfying assignment.

### 7.2. Signed-literal encoding in Java

Integer literal convention:

- `+i` represents x_i.
- `-i` represents ¬x_i.
- i in `[1,n]`.
- `0` is not a valid literal.
- `Integer.MIN_VALUE` must be handled without overflow when taking absolute value; cast to `long` **before calling Math.abs**.

The `int[][]` component holds the array of clauses. The verifier checks **all literals** are in range before evaluating, preventing an early satisfied clause from masking malformed data later on.

### 7.3. Important empty cases

- **CNF with no clauses**: an empty AND is true by convention; **every assignment** satisfies it.
- **An empty clause**: an empty OR is false; **no assignment** satisfies it.
- Variables not appearing in F: can take any value; the verifier still checks the array has exactly n variables per schema.

### 7.4. Complexity

Let `L` be the total number of literal occurrences. Verification takes O(n+L) accesses/evaluations when the input is suitably represented; for bit complexity, include the cost of reading/decoding literals and indices. An n-bit certificate is polynomial in the input encoding n variables and the formula.

Auxiliary space can be O(1) beyond input/certificate for a two-loop implementation using only counter variables.

## 8. Java 17 — CNF-SAT verifier without solving SAT

Save **SatCertificateDemo.java**:

```java
public class SatCertificateDemo {
    record Cnf(int variables, int[][] clauses) {}

    static boolean verify(Cnf instance, boolean[] assignment) {
        if (instance == null || instance.variables() < 0
                || instance.clauses() == null
                || assignment == null
                || assignment.length != instance.variables()) {
            return false;
        }

        // Validate the entire formula before accepting any assignment.
        for (int[] clause : instance.clauses()) {
            if (clause == null) return false;
            for (int literal : clause) {
                long variable = Math.abs((long) literal);
                if (variable < 1 || variable > instance.variables()) {
                    return false;
                }
            }
        }

        for (int[] clause : instance.clauses()) {
            boolean satisfied = false;
            for (int literal : clause) {
                int index = (int) Math.abs((long) literal) - 1;
                boolean value = assignment[index];
                if (literal < 0) value = !value;
                if (value) {
                    satisfied = true;
                    break;
                }
            }
            if (!satisfied) return false;
        }
        return true;
    }

    public static void main(String[] args) {
        Cnf instance = new Cnf(3, new int[][] {
                {1, -2, 3}, {-1, 2}, {2, -3}
        });

        System.out.println("valid assignment: "
                + verify(instance, new boolean[] {true, true, false}));
        System.out.println("invalid assignment: "
                + verify(instance, new boolean[] {false, true, false}));
        System.out.println("another valid assignment: "
                + verify(instance, new boolean[] {false, false, false}));
        System.out.println("short certificate: "
                + verify(instance, new boolean[] {true, false}));

        System.out.println("empty conjunction: "
                + verify(new Cnf(2, new int[0][]),
                         new boolean[] {false, false}));
        System.out.println("empty clause: "
                + verify(new Cnf(1, new int[][] {{}}),
                         new boolean[] {false}));
        System.out.println("out-of-range literal: "
                + verify(new Cnf(1, new int[][] {{2}}),
                         new boolean[] {true}));
        System.out.println("zero literal: "
                + verify(new Cnf(1, new int[][] {{0}}),
                         new boolean[] {true}));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 SatCertificateDemo.java
java SatCertificateDemo
```

Stdout:

```text
valid assignment: true
invalid assignment: false
another valid assignment: true
short certificate: false
empty conjunction: true
empty clause: false
out-of-range literal: false
zero literal: false
```

**Interpretation:** The line `invalid assignment: false` **does not** prove F is UNSAT; the true lines show at least one assignment makes F true. Confirming an assignment does not mean an algorithm **found** that assignment.

## 9. CLIQUE: checking a set of pairwise adjacent vertices

Given a simple undirected graph G=(V,E) and an integer k≥0.

Decision problem:

> Does there exist a set S⊆V with `|S|≥k` such that every pair of distinct vertices in S is connected by an edge?

We only need to supply a certificate with **exactly k vertices**, because if a clique larger than k exists, picking any k vertices from it also forms a clique.

### 9.1. Certificate

A list `S=[v1,...,vk]` with:

1. Exactly k elements.
2. Each ID in `[0,n)`.
3. **Distinct** vertices.
4. For every i<j, edge `(vi,vj)` exists.

For example, if the graph has triangle `(0,1),(1,2),(0,2)`, the set `[0,1,2]` is a YES certificate for k=3.

The set `[0,1,4]` may fail, yet that **does not prove** the graph has no 3-clique.

### 9.2. Complexity and correctness

After checking that the graph data is simple/undirected, the verifier checks O(k²) pairs of vertices. If using matrix `boolean[n][n]` and validating the full graph, total is O(n²+k²)=O(n²) since k≤n.

- If returning true, all pairs in S are adjacent ⇒ S is a k-clique ⇒ YES instance (**soundness**).
- If G has a clique of size at least k, pick k vertices from that clique as the certificate ⇒ verifier returns true (**completeness**).

### 9.3. k=0 and special cases

The empty set is considered a clique of size 0. Hence **every valid graph** returns YES for k=0. If k>n, the answer is definitely NO. These conventions keep API edge handling consistent.

## 10. Java 17 — CLIQUE verifier

Save **CliqueCertificateDemo.java**:

```java
public class CliqueCertificateDemo {
    static void edge(boolean[][] graph, int a, int b) {
        graph[a][b] = true;
        graph[b][a] = true;
    }

    static boolean validGraph(boolean[][] g) {
        if (g == null) return false;
        int n = g.length;
        for (int i = 0; i < n; i++) {
            if (g[i] == null || g[i].length != n) return false;
        }
        for (int i = 0; i < n; i++) {
            if (g[i][i]) return false;
            for (int j = i + 1; j < n; j++) {
                if (g[i][j] != g[j][i]) return false;
            }
        }
        return true;
    }

    static boolean verify(boolean[][] g, int k, int[] vertices) {
        if (!validGraph(g) || k < 0 || k > g.length
                || vertices == null || vertices.length != k) {
            return false;
        }

        boolean[] seen = new boolean[g.length];
        for (int v : vertices) {
            if (v < 0 || v >= g.length || seen[v]) return false;
            seen[v] = true;
        }

        for (int i = 0; i < vertices.length; i++) {
            for (int j = i + 1; j < vertices.length; j++) {
                if (!g[vertices[i]][vertices[j]]) return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        boolean[][] g = new boolean[5][5];
        edge(g, 0, 1);
        edge(g, 0, 2);
        edge(g, 1, 2);
        edge(g, 1, 3);
        edge(g, 2, 3);
        edge(g, 3, 4);

        System.out.println("triangle certificate: "
                + verify(g, 3, new int[] {0, 1, 2}));
        System.out.println("missing edge: "
                + verify(g, 3, new int[] {0, 1, 4}));
        System.out.println("duplicate vertex: "
                + verify(g, 3, new int[] {0, 1, 1}));
        System.out.println("wrong certificate size: "
                + verify(g, 3, new int[] {0, 1}));
        System.out.println("empty clique k=0: "
                + verify(g, 0, new int[] {}));
        System.out.println("four-vertex certificate: "
                + verify(g, 4, new int[] {0, 1, 2, 3}));

        boolean[][] asymmetric = new boolean[3][3];
        asymmetric[0][1] = true;
        System.out.println("malformed graph: "
                + verify(asymmetric, 2, new int[] {0, 1}));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 CliqueCertificateDemo.java
java CliqueCertificateDemo
```

Stdout:

```text
triangle certificate: true
missing edge: false
duplicate vertex: false
wrong certificate size: false
empty clique k=0: true
four-vertex certificate: false
malformed graph: false
```

**Common point of confusion:** `missing edge: false` or `four-vertex certificate: false` only states that the current list does not prove YES. Concluding that G has no 4-clique requires a decision algorithm or additional proof, and cannot be deduced from a single rejected list.

## 11. VERTEX COVER and INDEPENDENT SET: two other graph certificates

### 11.1. Independent Set

An independent set S has **no pair of vertices** in S connected by an edge.

Decision problem: Is there an independent set of size **at least k**?

Certificate: k distinct vertex IDs with no edge connecting any two of those IDs. The verifier resembles CLIQUE with the edge condition inverted.

### 11.2. Vertex Cover

A set C⊆V is a **vertex cover** if every edge has **at least one endpoint** in C.

Decision problem: Is there a vertex cover of size **at most k**?

Certificate: vertex list C, possibly shorter than k, checking that **every edge** is covered. If using an edge list with m edges, checks take O(n+m+|C|) index operations in a suitable implementation. Maximum certificate size is n IDs.

### 11.3. An extremely useful complement relation

For the same graph G:

`C is a vertex cover ⇔ V\C is an independent set`.

Proof:

- If the complement V\C contains an edge with both endpoints outside C, that edge is **uncovered**, a contradiction.
- If V\C is independent, no edge has both endpoints outside C, so **every edge** has at least one endpoint in C.

Therefore:

`G has an independent set of size ≥k ⇔ G has a vertex cover of size ≤n−k`.

With the complement graph \u0305G (edges between distinct vertices are those pairs **without an edge** in G):

`G has a clique of size ≥k ⇔ \u0305G has an independent set of size ≥k`.

Combining:

`G has a clique ≥k ⇔ \u0305G has a vertex cover ≤n−k`.

This is the basis of a **polynomial-time reduction**, not merely a coincidental similarity in verifier code.

## 12. SUBSET SUM: checking index sets and avoiding overflow

Input:

- Sequence of integers `a0,a1,...,a(n−1)`.
- Target T.

Ask: Does there exist an index set S⊆{0,...,n−1} such that:

`Σ(i∈S) a_i = T`?

### 12.1. Why is the certificate positions, not just values?

If the sequence has two elements with **equal values** at two different positions, we are still allowed to pick them separately. Giving **indices** clearly defines that each element is used at most once in the 0/1 SUBSET SUM variant.

The certificate is a list of distinct indices. The verifier:

1. Confirms every index lies in `[0,n)`.
2. Ensures no duplicate indices.
3. Sums the corresponding values accurately.
4. Compares the sum with T.

### 12.2. Using BigInteger when accuracy is needed

In Java, the sum of `long` values can **overflow long** even when every number is valid. If overflow happens first and `BigInteger.valueOf(sum)` is called afterward, the true result cannot be recovered.

The right approach is converting each element to BigInteger **before addition**:

`sum=sum.add(BigInteger.valueOf(a[index]))`.

For example:

`Long.MAX_VALUE+Long.MAX_VALUE=18446744073709551614`

in exact integer arithmetic, exceeding the `long` limit.

### 12.3. Complexity

The certificate has at most n indices, each taking O(log n) bits. With numbers of bit length at most B and s selected elements, summing with BigInteger takes O(s·(B+log n)) bit operations under standard linear addition, plus O(n+s) index checking. Total time remains **polynomial in input length**.

Do not say “summing n numbers takes O(n) bit time” when numbers can have arbitrary length. In word-RAM with fixed `long`, each addition is O(1), yet overflow risk must be managed.

### 12.4. Pseudo-polynomial differs from polynomial

For SUBSET SUM with nonnegative numbers and T≥0, a dynamic programming algorithm typically takes O(nT) time. That is called **pseudo-polynomial**: T can be exponential in the number of input bits `log T`.

The existence of this DP does not contradict binary-encoded SUBSET SUM being NP-complete. The variant with negative numbers requires adjusting the DP model/value range; the verifier demo accepts negative numbers as well to highlight that checking a sum remains easy.

## 13. Java 17 — SUBSET SUM verifier using BigInteger

Save **SubsetSumCertificateDemo.java**:

```java
import java.math.BigInteger;

public class SubsetSumCertificateDemo {
    static boolean verify(long[] values, BigInteger target,
                          int[] selectedIndices) {
        if (values == null || target == null
                || selectedIndices == null) {
            return false;
        }

        boolean[] seen = new boolean[values.length];
        BigInteger sum = BigInteger.ZERO;
        for (int index : selectedIndices) {
            if (index < 0 || index >= values.length || seen[index]) {
                return false;
            }
            seen[index] = true;
            sum = sum.add(BigInteger.valueOf(values[index]));
        }
        return sum.equals(target);
    }

    public static void main(String[] args) {
        long[] values = {6, 10, 15, 21};
        BigInteger target = BigInteger.valueOf(31);

        System.out.println("valid subset: "
                + verify(values, target, new int[] {1, 3}));
        System.out.println("wrong sum: "
                + verify(values, target, new int[] {0, 2}));
        System.out.println("duplicate index: "
                + verify(values, target, new int[] {1, 1}));
        System.out.println("index out of range: "
                + verify(values, target, new int[] {8}));
        System.out.println("empty subset target zero: "
                + verify(values, BigInteger.ZERO, new int[] {}));

        long[] large = {Long.MAX_VALUE, Long.MAX_VALUE};
        BigInteger exact = BigInteger.valueOf(Long.MAX_VALUE)
                .multiply(BigInteger.TWO);
        System.out.println("beyond long sum: " + exact);
        System.out.println("beyond long verified: "
                + verify(large, exact, new int[] {0, 1}));

        long[] signed = {-3, 5, 8};
        System.out.println("signed subset: "
                + verify(signed, BigInteger.valueOf(2),
                         new int[] {0, 1}));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 SubsetSumCertificateDemo.java
java SubsetSumCertificateDemo
```

Stdout:

```text
valid subset: true
wrong sum: false
duplicate index: false
index out of range: false
empty subset target zero: true
beyond long sum: 18446744073709551614
beyond long verified: true
signed subset: true
```

**Important:** The wrong certificate `wrong sum` does not deny the existence of subset `{10,21}` summing to 31. The verifier only checks **the provided certificate**, without searching for a new subset.

## 14. HAMILTONIAN CYCLE: certificate is a vertex permutation

A **Hamiltonian cycle** visits **each vertex exactly once** and returns to the starting vertex via an edge. For a simple undirected graph under the convention that a cycle has at least **3 vertices**, the instance is YES if such a cycle exists.

### 14.1. Certificate

An array `order` of n vertex IDs, describing:

`order[0] → order[1] → ... → order[n−1] → order[0]`.

The verifier checks:

1. Exactly **n** IDs.
2. All in `[0,n)` with **no duplicates**.
3. Every consecutive edge exists.
4. The **closing edge from last to first** exists.
5. The graph satisfies the simple, undirected convention.
6. `n≥3`.

If step 4 is omitted, the code is only checking a **Hamiltonian path**, not a **Hamiltonian cycle**.

### 14.2. Distinguishing Hamilton and Euler

- **Hamilton:** visits each **vertex** exactly once in the cycle.
- **Euler:** traverses each **edge** exactly once in a path/cycle.

Verifying a Hamiltonian tour is straightforward once the vertex order is given, yet finding one in general graphs is NP-complete in decision form. Conversely, there is a polynomial-time algorithm deciding Eulerian cycle existence in undirected graphs via vertex degrees and appropriate connectivity.

### 14.3. Verification cost

With an adjacency matrix, checking graph validity is O(n²), checking the certificate is O(n), and checking every edge is O(n). Total is O(n²) matrix operations; certificate length is O(n log n) bits.

## 15. Java 17 — HAMILTONIAN CYCLE verifier

Save **HamiltonianCycleCertificateDemo.java**:

```java
public class HamiltonianCycleCertificateDemo {
    static void edge(boolean[][] g, int a, int b) {
        g[a][b] = true;
        g[b][a] = true;
    }

    static boolean validGraph(boolean[][] g) {
        if (g == null) return false;
        int n = g.length;
        for (int i = 0; i < n; i++) {
            if (g[i] == null || g[i].length != n) return false;
        }
        for (int i = 0; i < n; i++) {
            if (g[i][i]) return false;
            for (int j = i + 1; j < n; j++) {
                if (g[i][j] != g[j][i]) return false;
            }
        }
        return true;
    }

    static boolean verify(boolean[][] g, int[] order) {
        if (!validGraph(g) || g.length < 3 || order == null
                || order.length != g.length) {
            return false;
        }
        int n = g.length;
        boolean[] seen = new boolean[n];
        for (int v : order) {
            if (v < 0 || v >= n || seen[v]) return false;
            seen[v] = true;
        }

        for (int i = 0; i < n; i++) {
            int a = order[i];
            int b = order[(i + 1) % n];
            if (!g[a][b]) return false;
        }
        return true;
    }

    public static void main(String[] args) {
        boolean[][] square = new boolean[4][4];
        edge(square, 0, 1);
        edge(square, 1, 2);
        edge(square, 2, 3);
        edge(square, 3, 0);

        System.out.println("square cycle: "
                + verify(square, new int[] {0, 1, 2, 3}));
        System.out.println("missing consecutive edge: "
                + verify(square, new int[] {0, 2, 1, 3}));
        System.out.println("repeated vertex: "
                + verify(square, new int[] {0, 1, 1, 3}));

        boolean[][] path = new boolean[4][4];
        edge(path, 0, 1);
        edge(path, 1, 2);
        edge(path, 2, 3);
        System.out.println("path without closing edge: "
                + verify(path, new int[] {0, 1, 2, 3}));

        System.out.println("short certificate: "
                + verify(square, new int[] {0, 1, 2}));

        boolean[][] two = new boolean[2][2];
        edge(two, 0, 1);
        System.out.println("two-vertex convention: "
                + verify(two, new int[] {0, 1}));

        boolean[][] asymmetric = new boolean[3][3];
        asymmetric[0][1] = true;
        System.out.println("malformed graph: "
                + verify(asymmetric, new int[] {0, 1, 2}));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 HamiltonianCycleCertificateDemo.java
java HamiltonianCycleCertificateDemo
```

Stdout:

```text
square cycle: true
missing consecutive edge: false
repeated vertex: false
path without closing edge: false
short certificate: false
two-vertex convention: false
malformed graph: false
```

The `two-vertex convention` line illustrates the **simple undirected graph** convention: a pair of vertices does not form a simple cycle of length 2. For multigraphs or directed graphs, a different definition must be declared if length-2 cycles are to be accepted.

## 16. GRAPH COLORING: certificate is a color for each vertex

The k-COLORING decision problem:

> Can each vertex be assigned one of k colors so that the two endpoints of every edge have different colors?

A certificate is an array `colors[v]` of n color labels in `[0,k)`.

Verifier:

1. Check that the graph is valid under the simple, undirected convention.
2. Check there are exactly n color labels.
3. Check `0≤colors[v]<k`.
4. For every edge `(u,v)`, check `colors[u] != colors[v]`.

### 16.1. Using fewer colors is also valid

“Using at most k colors” allows a certificate to use only 2 colors even when k=3; all k labels do not have to appear.

### 16.2. A graph can be 3-colorable yet not 2-colorable

A triangle has three edges among three vertices. Three distinct colors must be used, so a 3-coloring certificate exists; no 2-coloring exists.

Yet if a **specific 2-coloring certificate** is rejected, that by itself **does not prove** the triangle cannot be 2-colored. Impossibility here follows from an **odd-cycle** argument; in general, 2-COLORING has a polynomial-time BFS/DFS bipartiteness check.

### 16.3. Complexity

With an n×n adjacency matrix, checking format and all edges is O(n²); certificate length is roughly O(n log(k+1)) bits under fixed label encoding. Using binary integer k remains polynomial in the input if the verifier validates the data properly.

### 16.4. Empty case

In the demo, a graph with no vertices and k=0 is accepted as vacuously validly colored. With n>0 and k=0, there are no valid color labels so it returns false. Another formal problem statement may restrict to k≥1; state the domain in the problem specification.

## 17. Java 17 — GRAPH COLORING verifier

Save **GraphColoringCertificateDemo.java**:

```java
public class GraphColoringCertificateDemo {
    static void edge(boolean[][] g, int a, int b) {
        g[a][b] = true;
        g[b][a] = true;
    }

    static boolean validGraph(boolean[][] g) {
        if (g == null) return false;
        int n = g.length;
        for (int i = 0; i < n; i++) {
            if (g[i] == null || g[i].length != n) return false;
        }
        for (int i = 0; i < n; i++) {
            if (g[i][i]) return false;
            for (int j = i + 1; j < n; j++) {
                if (g[i][j] != g[j][i]) return false;
            }
        }
        return true;
    }

    static boolean verify(boolean[][] g, int k, int[] colors) {
        if (!validGraph(g) || k < 0 || colors == null
                || colors.length != g.length) {
            return false;
        }
        for (int color : colors) {
            if (color < 0 || color >= k) return false;
        }
        for (int u = 0; u < g.length; u++) {
            for (int v = u + 1; v < g.length; v++) {
                if (g[u][v] && colors[u] == colors[v]) return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        boolean[][] triangle = new boolean[3][3];
        edge(triangle, 0, 1);
        edge(triangle, 1, 2);
        edge(triangle, 0, 2);

        System.out.println("triangle valid 3-coloring: "
                + verify(triangle, 3, new int[] {0, 1, 2}));
        System.out.println("triangle invalid 2-coloring: "
                + verify(triangle, 2, new int[] {0, 1, 0}));
        System.out.println("invalid color index: "
                + verify(triangle, 2, new int[] {0, 1, 2}));

        boolean[][] path = new boolean[4][4];
        edge(path, 0, 1);
        edge(path, 1, 2);
        edge(path, 2, 3);
        System.out.println("path valid 2-coloring: "
                + verify(path, 2, new int[] {0, 1, 0, 1}));

        System.out.println("empty graph k=0: "
                + verify(new boolean[0][0], 0, new int[] {}));
        System.out.println("triangle one-coloring: "
                + verify(triangle, 1, new int[] {0, 0, 0}));

        boolean[][] loop = new boolean[2][2];
        loop[0][0] = true;
        System.out.println("malformed loop graph: "
                + verify(loop, 2, new int[] {0, 1}));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 GraphColoringCertificateDemo.java
java GraphColoringCertificateDemo
```

Stdout:

```text
triangle valid 3-coloring: true
triangle invalid 2-coloring: false
invalid color index: false
path valid 2-coloring: true
empty graph k=0: true
triangle one-coloring: false
malformed loop graph: false
```

## 18. Decision TSP and other useful certificates

**Travelling Salesperson Problem** in decision form:

- Input: n cities, cost matrix/edge set, budget B.
- Question: Is there a tour visiting each city once, returning to the start, with **total cost ≤B**?

A YES certificate is a **permutation of n cities**. The verifier checks:

1. Every ID is valid, with no duplicates.
2. Every leg between consecutive vertices and from last→first is valid.
3. Sum the costs **including the closing leg**.
4. Total ≤B.

With integer costs of finite bit length, sum using exact arithmetic such as BigInteger to prevent overflow; checking cost takes polynomial time in input length.

For example, a tour with cost 11 and B=12 is a YES certificate. With B=10, **that same tour** fails, yet that does not prove no other tour of cost ≤10 exists.

### 18.1. Optimal value differs from a YES witness

To prove a tour is **optimal**, checking that it is a valid tour is not enough. To conclude no better tour exists, one needs an argument/evidence for a NO statement at a lower threshold, or a **lower bound** matching the tour's cost.

Similarly, a k-vertex clique only proves existence of a clique ≥k, **not that k is the maximum size**.

### 18.2. Other problems

- **PATH ≤k:** An s→t path with at most k edges; certificate is a vertex list; check connecting edges and both endpoints. Many shortest-path variants are solvable in polynomial time and are **not** NP-complete merely for having a witness.
- **PARTITION:** Certificate splits the set into two parts with equal sums, if the input variant is defined that way.
- **MAX-CUT decision:** Certificate assigns each vertex to one of two sides; sum cut-edge weights and compare against threshold.
- **VERTEX COVER:** Vertex list; scan every edge to verify an endpoint is in the set.
- **INDEPENDENT SET:** List of distinct vertices with no adjacent pair.

The common thread is that **verifying a supplied structure** differs from **generating that structure yourself**.

## 19. Proving a verifier correct: do not just show code

An NP membership proof typically has three parts:

1. **Certificate definition:** e.g., SAT has an n-variable assignment; CLIQUE has k IDs; HAMILTON has a permutation of n IDs.
2. **Size analysis:** assignment O(n), ID list O(k log n), permutation O(n log n); bit counts are all polynomial in the instance.
3. **Verification algorithm and soundness/completeness:** checks all defining conditions in polynomial time.

### 19.1. CNF-SAT

If the verifier accepts, every clause has a true literal ⇒ entire CNF is true ⇒ YES. If CNF is satisfiable, supply the satisfying assignment as w ⇒ verifier accepts.

### 19.2. CLIQUE

If the verifier accepts, k distinct IDs and every pair has an edge ⇒ S is a k-clique. If a clique ≥k exists, take k of its vertices ⇒ verifier accepts.

### 19.3. SUBSET SUM

If the verifier accepts, valid/distinct indices and exact sum T ⇒ a subset reaches T. If a subset reaches T, list the selected indices ⇒ verifier accepts.

### 19.4. HAMILTONIAN CYCLE

If the verifier accepts, the permutation lists every vertex once and all edges including the closing leg exist ⇒ a Hamiltonian cycle. If a cycle exists, list the vertices in traversal order ⇒ verifier accepts.

### 19.5. k-COLORING

If the verifier accepts, every label is in `[0,k)` and every edge connects two different colors ⇒ a valid coloring. If such a coloring exists, provide each vertex's color label ⇒ verifier accepts.

**Valid conclusion:** all five decision problems have polynomial-time certificate verifiers and therefore belong to **NP**. That conclusion **does not by itself prove** any problem is NP-hard; the reduction step is needed.

## 20. Polynomial-time reductions: proving a problem hard

A **polynomial-time Karp reduction** from A to B, written:

`A ≤p B`,

is a polynomial-time computable transformation `f` from instance x of A to instance f(x) of B such that:

`x is YES for A ⇔ f(x) is YES for B`.

If a polynomial-time solver for B already exists, we obtain a polynomial-time solver for A: compute f(x), then run B's solver.

### 20.1. Reduction direction is crucial

To prove **B is NP-hard**, pick a problem **A already known to be NP-hard/NP-complete** and construct:

`A ≤p B`.

If you only construct `B ≤p A`, you have **not** proven B is as hard as A. This is a common reasoning error.

### 20.2. To prove B is NP-complete

Two independent obligations:

1. **B ∈ NP:** supply certificate, verifier, length/time bounds.
2. **B is NP-hard:** give a polynomial-time reduction from a known NP-hard problem and prove **both directions of YES equivalence**.

Do not skip proving that the reduction's output length is polynomial in the input.

## 21. Reduction example: CNF-SAT → CLIQUE

Suppose a CNF has m clauses `C1, C2, ..., Cm`, each an OR of literals.

Construct graph H:

1. Create **one vertex per literal occurrence** in a clause. A variable appearing multiple times creates **distinct vertices per occurrence**.
2. **Do not connect** two vertices from the same clause.
3. For two vertices in **two different clauses**, add an edge if the two literals are **not complementary** (not x_i and ¬x_i of the same variable).
4. Set the CLIQUE parameter `k=m`.

The construction has vertices equal to total literal occurrences L, and at most O(L²) edges. It can be built in time polynomial in the CNF size.

### 21.1. If CNF is satisfiable ⇒ H has an m-clique

Take a satisfying assignment for the formula. In each clause pick **one true literal**. Under the same assignment, both x_i and ¬x_i cannot be true, so chosen literals from different clauses are **not complementary**.

The graph has edges between all pairs of selected vertices; picking one from each clause forms an **m-clique**.

### 21.2. If H has an m-clique ⇒ CNF is satisfiable

Since there are no edges between vertices in the same clause, an m-clique must select **exactly one vertex from each of the m clauses**.

The selected literals are pairwise non-complementary, so variables can be assigned to make **all selected literals true**. Unconstrained variables can be assigned arbitrarily. Every clause has one true literal ⇒ the entire CNF is true.

### 21.3. Edge cases

- If a clause is empty, it produces no vertices, so no m-clique can exist when m>0; the CNF is also UNSAT.
- If the formula has no clauses (m=0), CNF is true; an empty vertex set is a 0-clique, matching the convention.
- Two occurrences of the same variable **with the same sign** in different clauses do not conflict and may have an edge.
- Two literals x_i and ¬x_i in different clauses **are not connected**, since they cannot both be true under one assignment.

Since SAT is NP-complete and the reduction above holds, CLIQUE is NP-hard. Combined with the CLIQUE verifier in section 9 ⇒ **CLIQUE is NP-complete**.

### 21.4. Reduction CLIQUE → VERTEX COVER

Use the complement graph \u0305G on the same vertex set:

`G has a clique ≥k`
`⇔ \u0305G has an independent set ≥k`
`⇔ \u0305G has a vertex cover ≤n−k`.

Constructing the complement graph and changing the threshold to n−k runs in polynomial time. This is how VERTEX COVER is deduced to be NP-hard from CLIQUE; to call it NP-complete, add a polynomial-time vertex cover verifier.

## 22. Mistakes in NP membership proofs

### Mistake 1 — Omitting the definition of a valid instance

Is the graph directed or undirected? Are self-loops allowed? Does HAMILTON require cycles of length at least 3? A verifier and a definition that differ will validate the wrong problem.

### Mistake 2 — Confusing “finding quickly” with “verifying quickly”

A SAT verifier only checks an assignment; it does not prove a polynomial-time algorithm exists to find one.

### Mistake 3 — Treating a false certificate as a NO proof

A clique candidate missing an edge does not rule out another clique.

### Mistake 4 — Omitting the witness size proof

A certificate whose length scales with numeric value T, even if easy to check piece by piece, may **not** be polynomial in input bit count.

### Mistake 5 — Using exponential search inside a verifier

If the verifier brute-forces all assignments when w is wrong, it is no longer checking a polynomial-size certificate.

### Mistake 6 — Calling every problem in NP NP-complete

Membership is only half the requirement; NP-hardness must be proven.

### Mistake 7 — Reducing in the wrong direction

To show B is hard, a known hard A must **reduce to B**, not merely B reduce to A.

### Mistake 8 — Proving only one direction of the reduction

`YES(A) ⇔ YES(B)` is needed to preserve the decision; only `⇒` can produce false positives.

### Mistake 9 — Ignoring transformation time

A graph construction with exponentially many vertices in the input is not a polynomial-time reduction.

### Mistake 10 — Confusing NP with “non-polynomial”

NP is nondeterministic polynomial time; P⊆NP.

### Mistake 11 — Asserting P≠NP as already proven

This question has not been settled with an accepted proof.

### Mistake 12 — Saying no NO instance has a short certificate

The NP definition **does not require** NO certificates, yet some problems/instances can still have easily checkable NO evidence; NP must be distinguished from coNP.

### Mistake 13 — Calling an optimization problem directly NP-complete

NP-complete applies to **decision languages**; optimization forms are normally called NP-hard.

### Mistake 14 — Failing to distinguish 2-COLORING and 3-COLORING

2-COLORING is polynomial-time solvable, whereas general 3-COLORING is NP-complete.

### Mistake 15 — Forgetting k=0 in CLIQUE

The empty set is a 0-clique; if the input is valid, this is YES.

### Mistake 16 — Allowing duplicate vertex IDs

The list [0,1,1] is not a set of three vertices.

### Mistake 17 — Not checking all pairs in CLIQUE

Checking only that vertices connect along a path is insufficient; a clique requires **all pairs**.

### Mistake 18 — Not checking the closing edge in HAMILTONIAN CYCLE

That only checks a Hamiltonian path.

### Mistake 19 — Confusing HAMILTON and EULER

One checks vertices, the other checks edges; their decision complexities differ.

### Mistake 20 — Checking coloring while forgetting color range

A label `-1` or `k` does not belong to palette `[0,k)`.

### Mistake 21 — Rejecting a coloring for not using all k colors

k-COLORING is “**at most** k colors”; using fewer colors is still valid.

### Mistake 22 — Reusing an index in SUBSET SUM

A 0/1 sequence allows choosing each **position** at most once.

### Mistake 23 — Overflowing long while summing

BigInteger is needed if sums can exceed `long`; convert each element before addition.

### Mistake 24 — Treating O(nT) as always polynomial

Binary-encoded T has O(log T) bits; O(nT) can be exponential in input size.

### Mistake 25 — Ignoring malformed literals

Taking `Math.abs(Integer.MIN_VALUE)` as `int` can stay negative; cast to `long` before `abs` and check range.

### Mistake 26 — Stopping SAT checks early before validating the whole formula

Can miss malformed literals in later clauses. Validate the instance before accepting a certificate.

### Mistake 27 — Confusing empty AND with empty OR

A CNF with no clauses is true; an empty clause is false.

### Mistake 28 — Forgetting the closing leg in TSP

The tour sum is invalid if the cycle-closing cost is omitted.

### Mistake 29 — Summing TSP costs in int/long and overflowing

Check large sums using exact arithmetic proportional to input bit length.

### Mistake 30 — Treating a single feasible tour as an optimality certificate

A feasible tour does not prove it is the shortest tour.

### Mistake 31 — Not checking undirected graph symmetry

A matrix with g[u][v] but lacking g[v][u] is a different instance by definition.

### Mistake 32 — Assuming Java int is an unbounded mathematical integer

Analyze bit complexity and check overflow when accepting external data.

### Mistake 33 — Confusing 0-based and 1-based indexing

SAT signed literals typically use 1-based, while graph vertices typically use 0-based. Conventions must be stated.

### Mistake 34 — “Not found” ⇒ “does not exist”

Timing out, trying a few witnesses, or a failed heuristic **does not** prove NO.

### Mistake 35 — Testing only successful examples

One must test forged certificates, duplicates, out-of-range values, missing edges, wrong sums, empty inputs, and malformed instances.

### Mistake 36 — Ignoring soundness/completeness

A verifier that is merely true-when-correct is broken if it also rejects valid YES cases or accepts invalid ones.

## 23. Summary table of certificates and verification times

| YES Problem | Certificate | Main check | Demo time |
|---|---|---|---|
| CNF-SAT | n Boolean values | Every clause has a true literal | O(n+L) accesses |
| CLIQUE ≥k | k distinct vertex IDs | All pairs adjacent | O(n²+k²) |
| SUBSET SUM=T | Positions of elements | No duplicates, sum equals T | Polynomial in total input bits |
| HAMILTONIAN CYCLE | Permutation of n vertices | All edges and closing leg | O(n²) |
| k-COLORING | n colors | Color range, edge endpoints differ | O(n²) |
| TSP tour≤B | Permutation of cities | Tour sum including closing leg ≤B | Polynomial in input bits |
| VERTEX COVER≤k | Vertex set | Every edge has a chosen endpoint | O(n+m) with edge list |
| INDEPENDENT SET≥k | Vertex set | No edges inside the set | O(n²) if matrix |

**General condition:** Costs in the table assume the input is suitably encoded/structured and **no brute-force certificate search is performed**. With an adjacency matrix, O(n²) includes graph validation. For large numbers, bit operations differ from word operations.

## 24. Exercises with answers

### Exercise 1 — Decision vs search

How does “Does the graph have a clique of size ≥4?” differ from “List a 4-clique”?

**Answer:** the first returns YES/NO; the second must output a set of vertices (or state none exists).

### Exercise 2 — Optimization

Is “How many vertices are in the largest clique?” directly a YES/NO problem?

**Answer:** no; it asks for an optimal numeric value.

### Exercise 3 — Definition of NP

What is required for a YES certificate?

**Answer:** a certificate of length polynomial in input bits and a deterministic polynomial-time verifier satisfying soundness/completeness.

### Exercise 4 — Rejecting a certificate

Does `verify(F,w)=false` prove F is UNSAT?

**Answer:** no; another w may exist.

### Exercise 5 — SAT certificate

For F=(x1∨x2)∧(¬x1∨x2), is assignment x1=false, x2=true valid?

**Answer:** yes; every clause has x2=true.

### Exercise 6 — An empty clause

Is a CNF containing clause `()` satisfiable?

**Answer:** no; an empty OR is false.

### Exercise 7 — No clauses

Is a CNF with zero clauses satisfiable?

**Answer:** yes, by any valid assignment; an empty AND is true.

### Exercise 8 — Simple clique

G has triangle 0,1,2; is w=[0,1,2] valid for k=3?

**Answer:** valid.

### Exercise 9 — Forged clique

Is w=[0,1,1] for k=3 a clique of size 3?

**Answer:** no; only two distinct vertices.

### Exercise 10 — Clique k=0

Does a valid graph have a clique of size 0?

**Answer:** yes, the empty set.

### Exercise 11 — Independent set and cover

C is a vertex cover if and only if which set is independent?

**Answer:** V\C.

### Exercise 12 — Complement graph

G having a clique of size ≥k is equivalent to the complement graph having what?

**Answer:** an independent set of size ≥k, or a vertex cover of size ≤n−k.

### Exercise 13 — Subset sum

Sequence [6,10,15,21], T=31, what is the position certificate?

**Answer:** [1,3] (0-based), since 10+21=31.

### Exercise 14 — Duplicate index

Is certificate [1,1] valid for the sequence above?

**Answer:** no, it picks the same position twice.

### Exercise 15 — Overflow

What is the mathematical sum of two Long.MAX_VALUE values?

**Answer:** 18446744073709551614; exceeds `long`.

### Exercise 16 — Pseudo-polynomial

Why is O(nT) not necessarily polynomial in input size?

**Answer:** Binary-encoded T only requires Θ(log T) bits.

### Exercise 17 — Hamiltonian cycle

Is order [0,1,2,3] sufficient if the graph only has edges 0-1, 1-2, 2-3?

**Answer:** no; edge 3-0 is missing.

### Exercise 18 — Hamilton vs Euler

Does Hamilton constrain vertices or edges?

**Answer:** every vertex exactly once; Euler constrains every edge exactly once.

### Exercise 19 — Graph coloring

Can a triangle be colored with 2 colors?

**Answer:** no; odd cycle, three pairwise adjacent vertices need three distinct colors.

### Exercise 20 — Unused colors

Input k=4, is a certificate using only colors 0,1,2 valid if all edges connect different colors?

**Answer:** yes; “at most k colors.”

### Exercise 21 — TSP tour

Must a verifier check the edge from last back to first?

**Answer:** yes, if it is a closed tour.

### Exercise 22 — TSP optimality

Does a tour of cost 10 with budget 12 prove the optimum is 10?

**Answer:** no; it only proves there is a tour ≤12.

### Exercise 23 — NP-complete

A problem has a polynomial-time verifier; is it NP-complete yet?

**Answer:** not yet; only NP membership is proved, NP-hardness is still needed.

### Exercise 24 — Reduction direction

To prove B is NP-hard from A already NP-complete, which direction do we reduce?

**Answer:** A≤pB.

### Exercise 25 — Hamilton certificate length

With n vertices, roughly what is the bit length of listing the IDs?

**Answer:** O(n log n), under standard binary ID encoding.

### Exercise 26 — SAT→CLIQUE

A CNF has m clauses; what clique size does the graph reduction require?

**Answer:** m.

### Exercise 27 — SAT→CLIQUE soundness

Why can an m-clique not contain two complementary literals?

**Answer:** the construction puts no edge between complementary occurrences.

### Exercise 28 — SAT→CLIQUE completeness

Why does an assignment satisfying the CNF yield an m-clique?

**Answer:** pick one true literal per clause; all chosen literals are true so none are complementary.

### Exercise 29 — P inside NP

Why is P⊆NP?

**Answer:** a verifier can ignore the certificate and run the polynomial decision algorithm.

### Exercise 30 — coNP

In which class does UNSAT lie by the complement definition of SAT?

**Answer:** coNP.

### Exercise 31 — Concluding NO

Does an algorithm trying 1000 witnesses without finding a valid one prove NO?

**Answer:** no, unless the search range is proven exhaustive and decides the instance.

### Exercise 32 — When verifying a certificate is easy while finding can be hard

**Answer:** SAT, CLIQUE, SUBSET SUM, HAMILTONIAN CYCLE in general form are classic examples; a polynomial verifier does not imply a polynomial finder exists.

### Exercise 33 — 2-coloring

Should general 2-COLORING be regarded as NP-complete?

**Answer:** no; bipartiteness check via BFS/DFS is polynomial-time.

### Exercise 34 — Validations

If an undirected matrix is asymmetric, how do the demo verifiers handle it?

**Answer:** reject the instance per the simple undirected graph convention.

### Exercise 35 — One invalid witness yet still YES

The SAT demo has `invalid assignment=false` and `valid assignment=true`. What is the instance's answer?

**Answer:** YES, because there **exists** a valid assignment; another invalid witness does not alter that existence.

## 25. Checklist for building an NP membership proof

1. Has the problem been stated as a **YES/NO decision question**?
2. Are the input encoding and bit size declared?
3. Are search and optimization distinguished?
4. Is what constitutes a valid instance precisely specified?
5. Is the structure of a YES certificate stated?
6. Is the **certificate bit length** bounded by a polynomial in the input?
7. Does the verifier accept **both x and w**?
8. Does the verifier reject invalid data before accepting?
9. Are all defining conditions of a solution checked?
10. Are out-of-range IDs, duplicates, and nulls rejected?
11. Are directed/undirected, self-loops, and parallel edges considered?
12. Are 1-based SAT variable IDs and 0-based vertex IDs checked?
13. Is overflow in sums/thresholds prevented?
14. Are empty input/certificate cases checked?
15. Is **soundness** proven?
16. Is **completeness** proven?
17. Is verification runtime analyzed in input bit length?
18. Does the verifier avoid **finding w via brute force**?
19. Is `verify=false` distinguished from “NO instance”?
20. Is NP distinguished from NP-hard/NP-complete?
21. If claiming NP-complete, is B∈NP proven?
22. If claiming NP-hard, is there a right-direction reduction from a known hard A?
23. Are the reduction's runtime and output size polynomial?
24. Does the reduction prove **YES iff YES** in both directions?
25. Are k=0, k>n, and empty graph checked?
26. Are empty clauses and empty CNF checked?
27. Are duplicate indices checked in SUBSET SUM?
28. Is the **closing edge** checked in Hamilton?
29. Are colors in `[0,k)` and all edges checked?
30. Is the **full tour sum** including the closing edge checked in TSP?
31. Is pseudo-polynomial O(nT) distinguished from polynomial in input bits?
32. Are P⊆NP, coNP, and open P=?NP understood?
33. Are both valid **and** invalid witnesses tested on the same YES instance?
34. Are malformed inputs/certificates tested without crashing?
35. Can at least one reduction example and its proof be explained?
36. Is the problem confirmed to match the exact standard version before citing NP-completeness?

**Summary:** A decision problem asks **yes/no**, while a certificate provides a **concrete YES example**. The essence of NP is having **polynomial-length YES certificates** and a **deterministic polynomial-time verifier**. Verifying a provided solution **does not mean being able to find one**, and rejecting one witness **does not prove NO**. A verifier alone only yields **membership in NP**; concluding **NP-completeness** requires adding a **right-direction polynomial-time reduction with two-way equivalence**. Even when Java implementations use arrays/`long`/`BigInteger`, theoretical analysis must adhere to **input and certificate encoding bit counts**.
