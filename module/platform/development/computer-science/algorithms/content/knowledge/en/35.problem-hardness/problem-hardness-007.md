# Recognizing Patterns Such as SAT, Clique, and Set Cover

## 1. Why recognize hardness patterns?

In real-world problems, a prompt rarely states directly: “This is SAT,” “solve Clique,” or “solve Set Cover.” Instead, it tells a story: choosing options with logical constraints, finding many mutually compatible items, removing conflicting items, or picking the fewest resources to satisfy all requirements. **Pattern recognition** means identifying objects, constraints, and objectives, and then mapping them onto a standard problem with corresponding theory and algorithms.

Three major groups in hardness theory:

- **SAT / 3SAT:** Does there exist a TRUE/FALSE assignment to variables such that all logical constraints hold?
- **CLIQUE:** Does there exist a set of at least k vertices in a graph where **every pair** among them is connected by an edge?
- **SET COVER:** Can at most k subsets be chosen so that **every element** in the universe is covered?

Two closely related graph models are **INDEPENDENT SET** — no edge between any two chosen vertices — and **VERTEX COVER** — every edge has at least one endpoint chosen. The term “tập phủ” in many Vietnamese texts usually refers to **Set Cover** and should not be silently equated with **Vertex Cover**.

**What to determine before modeling:** does the problem ask **yes/no** (decision), finding one satisfying configuration (search), counting configurations (counting), or finding the best configuration (optimization)? The decision form is standard for NP-completeness classification; the optimization form is usually called NP-hard.

## 2. Distinguishing P, NP, NP-hard, and NP-complete

**P** is the class of decision problems having polynomial-time solving algorithms in input size. **NP** is the class of decision problems where a valid *certificate/witness* can be verified in polynomial time; NP does not mean “non-polynomial.”

A problem is **NP-hard** if every problem in NP can be polynomial-time reduced to it. A decision problem is **NP-complete** when it is (i) in NP and (ii) NP-hard. The decision problems SAT, 3SAT, CLIQUE, VERTEX COVER, and SET COVER are all NP-complete.

The optimization forms **maximum clique**, **minimum vertex cover**, and **minimum set cover** are NP-hard. Do not call an optimization problem “NP-complete” without specifying a decision version or an appropriate complexity-class definition.

Verifying a SAT assignment, a clique, a vertex cover, or a chosen family of sets all have polynomial-time algorithms. **Verifying a configuration easily** does not mean **finding a configuration** is also easy.

### 2.1. Verifiable certificates

| Decision problem | Certificate | Polynomial-time check |
|---|---|---|
| SAT: is formula satisfiable? | Value of each variable | Evaluate the formula |
| 3SAT: all clauses true? | TRUE/FALSE assignment | Each clause has ≥1 true literal |
| CLIQUE(G,k) | List of k vertices | Check every pair has an edge |
| INDEPENDENT SET(G,k) | List of k vertices | Check every pair has no edge |
| VERTEX COVER(G,k) | Set of ≤k vertices | Every edge has an endpoint in the set |
| SET COVER(U,S,k) | Indices of ≤k chosen sets | Union of sets contains U |

When specifying a certificate, account for representation size. For example, if sets are listed explicitly, a list of set indices no longer than the number of input sets is a polynomial certificate.

### 2.2. Reduction in the right direction

Write `A ≤p B` when there exists a polynomial-time computable transformation from instance x of A to instance f(x) of B such that:

**x is YES for A if and only if f(x) is YES for B.**

Hence, if A is already NP-hard and A ≤p B, then B is at least as hard as A. Do not reverse the conclusion. A polynomial-time algorithm for B would imply a polynomial-time algorithm for A by transforming and then solving B.

To prove B is NP-complete, one must normally prove **B belongs to NP** and reduce **from** a known NP-complete problem **to B**. Reducing B to an already hard A is insufficient to prove B is also hard.

## 3. SAT and 3SAT: spotting logical constraints

A Boolean variable x takes TRUE/FALSE. A literal is x or negation ¬x. A clause is an OR of literals; a CNF formula is an AND of clauses.

Example:

**F=(x₁∨x₂∨x₃) ∧ (¬x₁∨x₂∨¬x₃) ∧ (x₁∨¬x₂∨x₃).**

This is a 3SAT instance because every clause has three literal positions. Assigning x₁=TRUE, x₂=FALSE, x₃=FALSE makes every clause true, so this is YES.

Another instance:

**(x₁∨x₁∨x₁) ∧ (¬x₁∨¬x₁∨¬x₁)**

is NO, because the first clause requires x₁=TRUE while the second requires x₁=FALSE. Repeating literals within a clause is a common convention permitted when converting to exact three-position form; if a problem requires **three distinct literals**, a different appropriate transformation must be used.

### 3.1. Signs of SAT in real-world problem statements

- “Each feature is turned on or off.”
- “If A is chosen then B must be chosen” → A⇒B, equivalent to (¬A∨B).
- “Cannot choose both A and B together” → (¬A∨¬B).
- “At least one of A, B, C must be chosen” → (A∨B∨C).
- “Exactly one of the options” → an “at least one” clause plus “not both chosen” clauses.
- “All rules must be satisfied” → AND of the constraints.

Not every problem involving Booleans is automatically hard SAT. **2SAT**, where every clause has at most two literals, is solvable in polynomial time (e.g., via implication graph and strongly connected components). General **3SAT** is NP-complete. Clause literal count and constraint structure change the nature of hardness.

### 3.2. What are variables, clauses, and solutions?

Specify clearly: one Boolean decision corresponds to one variable; each rule translates faithfully into a clause or group of clauses; an assignment satisfying all clauses is a solution. A flawed model can be too strict (forbidding valid solutions) or too loose (allowing rule-violating solutions). Always verify both directions: valid configuration ⇒ satisfying assignment, and satisfying assignment ⇒ valid configuration.

## 4. CLIQUE: all pairs mutually compatible

Given a simple undirected graph G=(V,E). A set C⊆V is a **clique** if for every two distinct vertices u, v in C, edge {u,v} belongs to E. Decision CLIQUE(G,k) asks whether a clique of size **at least k** exists.

For example, G has V={0,1,2,3} and E={(0,1),(1,2),(2,3),(3,0),(0,2)}. Vertices {0,1,2} form a clique of size 3 since all three edges (0,1), (0,2), (1,2) exist. There is no 4-clique because pair (1,3) lacks an edge.

The hardness of CLIQUE does not come from checking a given group: checking k vertices via O(k²) pairs is easy. The difficulty lies in choosing which group among candidate subsets.

### 4.1. When to use Clique?

If an edge represents **two objects that are compatible and can be selected together**, requiring a group where every pair is compatible → clique. E.g., finding k researchers where every pair has collaborated, or picking k configurations with no pairwise conflicts.

If an edge represents a **conflict**, picking k conflict-free objects is **Independent Set**, not Clique on the same graph. One can switch to the **complement graph** and then look for a Clique.

### 4.2. Complement graph

The complement graph `Ḡ` has the same V; for u≠v, edge {u,v} belongs to Ḡ **if and only if** it does not belong to G. No self-loops are added.

- C is a clique in G ⇔ C is an independent set in Ḡ.
- C is an independent set in G ⇔ C is a clique in Ḡ.

The complement graph is not reversing edge directions; we are working on undirected graphs and **adding all missing edges** between distinct vertices.

## 5. INDEPENDENT SET and VERTEX COVER

**Independent Set**: a set S with no edge connecting any two vertices in S. **Vertex Cover**: a set T such that every edge has at least one endpoint in T.

Key equivalence:

**T is a vertex cover of G ⇔ V\\T is an independent set of G.**

Proof: if V\\T contains an edge uv, neither u nor v is in T, so edge uv is uncovered. Conversely, if an edge uv has neither endpoint in T, then u, v both lie in V\\T, making it non-independent.

Hence:

- `INDEPENDENT SET(G,k) ⇔ VERTEX COVER(G, |V|-k)`.
- If α(G) is the largest independent set size and τ(G) is the smallest vertex cover size, **α(G)+τ(G)=|V|**.

Combining CLIQUE with the complement graph:

**CLIQUE(G,k) ⇔ VERTEX COVER(Ḡ, |V|-k).**

This is a very short, right-direction reduction from Clique to Vertex Cover: build the complement graph and change threshold k to n-k. **Never** falsely infer that a clique in G corresponds to a vertex cover of size n-k on G itself.

### 5.1. Models requiring removing the fewest items

If each edge is a pair of items that **cannot both be kept**, wanting to remove as few items as possible so no conflicting pair remains: pick a minimum vertex cover of the conflict graph. Remaining vertices form a maximum independent set.

If an edge is a pair “needing at least one supervisor,” choosing the fewest supervisors so every edge has a person at an endpoint is also Vertex Cover.

### 5.2. Why maximal is not maximum?

A **maximal** independent set cannot have any new vertex added while staying independent. A **maximum** independent set has the largest size among all independent sets. Likewise, a maximal clique need not be a maximum clique. Greedy algorithms that stop when no more additions are possible usually give only maximal, **not** guaranteed optimal.

## 6. SET COVER: covering all requirements with the fewest sets

Given a universe U of elements to cover and a family of subsets S₁, S₂, ..., S_m of U. Decision SET COVER(U,S,k) asks whether **at most k sets** can be chosen so that their union equals U.

Real-world example: skills {Java, SQL, Docker, Testing, Security} are needed on a team. Each candidate has a set of skills. Picking the fewest candidates to cover all five skills: **Set Cover**. Chosen candidates do not need to be pairwise compatible unless the prompt adds another constraint.

### 6.1. Example where Greedy is suboptimal

Let U={1,2,3,4,5,6} and three sets:

- A={1,2,3,4}
- B={1,2,5}
- C={3,4,6}

The union B∪C=U, so only **2 sets** are needed. Yet greedy picking the set covering the most uncovered elements chooses A first (4 elements), then needs B for 5 and C for 6, totaling **3 sets**. This is a concrete example showing “pick largest set first” is not an exact algorithm.

### 6.2. Greedy and approximation ratio

Greedy Set Cover picks at each step the set covering the most **currently uncovered** elements, updates remaining uncovered items, until full coverage or no progress is possible. For unweighted Set Cover, this algorithm has an approximation ratio guarantee of **H_|U| ≤ 1+ln |U|** in the standard model (when a solution exists). This guarantees the ratio between greedy's set count and the optimum, not that it always equals the optimum.

If sets have different costs, weighted set cover typically selects by minimum cost / newly covered elements ratio; do not blindly take the largest set ignoring cost.

### 6.3. Set Cover differs from Vertex Cover

- **Set Cover:** elements of U are **requirements**, and each choice is a set of satisfied requirements.
- **Vertex Cover:** elements to cover are **edges**, and each choice is a **vertex** “covering” its incident edges.

Vertex Cover is a special case expressible as Set Cover: set U=E, and each vertex v corresponds to the set of edges incident to v. Thus **VERTEX COVER ≤p SET COVER**. However, depending on the problem, the direct graph representation can allow stronger specialized algorithms, such as a 2-approximation via maximal matching.

### 6.4. Set Cover, Exact Cover, Hitting Set

**Set Cover** allows chosen sets to overlap; it only requires every element to be covered **at least once**. **Exact Cover** requires each element to be covered **exactly once**. **Hitting Set** selects a group of elements intersecting every set in the family; it is the dual via transposing the incidence matrix, yet do not swap elements and sets without performing the transformation.

## 7. 3SAT → Clique reduction: construction structure

This is a classic reduction proving CLIQUE is NP-hard.

Input is a 3CNF formula with m clauses C₀, ..., C_(m-1), **each clause having exactly three literal positions** (duplicates allowed). Build the graph:

1. For each literal position in each clause, create a vertex. Total **3m vertices**.
2. **Do not connect** vertices belonging to the same clause.
3. Between two vertices from **two different clauses**, connect an edge if and only if the two literals **do not contradict** each other (no x and ¬x pair).
4. Ask whether the graph has a clique of size **m**.

We call a pair of literals **compatible** when they are not negations of each other. Same-sign literals or literals of different variables are compatible; e.g., x₁ and x₁ are compatible, whereas x₁ and ¬x₁ are not.

### 7.1. Proof of “SAT ⇒ Clique”

If the formula is satisfiable, each clause has at least one TRUE literal. Pick **one vertex** corresponding to a TRUE literal in each clause. Two TRUE literals under the same assignment cannot negate each other, so every pair of picked vertices is connected by an edge. Hence they form an m-clique.

### 7.2. Proof of “Clique ⇒ SAT”

Because **there are no edges within a clause**, a clique contains at most one vertex per clause. A clique of size m in a graph with m clauses forces selecting **exactly one literal from each clause**. All selected literals are pairwise non-conflicting; assign them TRUE consistently, and assign remaining variables arbitrarily. Every clause has a TRUE literal, so the formula is satisfied.

Because 3m vertices are created and pairs across different clauses are checked, runtime and graph size are polynomial in input size. The **yes/no** statement is preserved identically.

### 7.3. Why not connect vertices within the same clause?

If literals in the same clause were connected, an m-clique could pick multiple literals from one clause and skip another clause entirely; then the clique would no longer represent choosing **one satisfied literal from every clause**. That is a common mistake when constructing the reduction from memory.

### 7.4. Unsatisfiable formula example

F=(x₁∨x₁∨x₁) ∧ (¬x₁∨¬x₁∨¬x₁).

Here m=2 and 6 vertices, three per clause. There are no edges between clauses because every cross-clause pair is x₁ versus ¬x₁; within each clause there are also no edges. The largest clique has size only 1, so CLIQUE(G,2) is NO, matching SAT being NO.

### 7.5. Zero-clause case

A formula that is the AND of an empty set of clauses is true by logical convention (TRUE). The reduction graph has 0 vertices and asks for a 0-clique; the empty set is a clique of size 0. If an API forbids k=0, handle it separately in preprocessing to preserve YES.

## 8. Chaining reductions: 3SAT → Clique → Vertex Cover → Set Cover

Logical diagram of the transformations:

```text
3SAT (m clauses, 3 literals each)
    | create 3m literal vertices and compatibility edges
    v
CLIQUE(G, m)
    | take complement graph G' and threshold n-m
    v
VERTEX COVER(G', n-m)
    | U = E(G'); each vertex maps to set of incident edges
    v
SET COVER(U, {Inc(v)}, n-m)
```

Each arrow is a **polynomial-time** transformation preserving YES/NO. Because 3SAT is NP-complete, this reduction chain shows the downstream problems are NP-hard; combining with NP membership of the decision versions yields NP-completeness.

**Threshold note:** in transforming CLIQUE(G,k) to VERTEX COVER(Ḡ,n-k), n is the number of **vertices of G**, not the number of clauses, unless they happen to be equal. For the 3SAT reduction on 3m vertices, the vertex cover threshold of the **complement graph** is 3m−m=2m.

## 9. Recognizing by asking “What am I choosing?”

| Cue in the prompt | Model worth testing | What to verify |
|---|---|---|
| On/off variables, if-then rules, OR/AND | SAT/3SAT | Can constraints be written as equivalent clauses? |
| Pick k items where **every pair gets along** | Clique | Do edges truly mean compatibility? |
| Pick k items where **no pair conflicts** | Independent Set | Do edges mean conflict? |
| Remove fewest vertices to eliminate all conflict edges | Vertex Cover | Does every edge have at least one endpoint removed? |
| Pick fewest resources to cover all requirements | Set Cover | Does every requirement appear in at least one set? |
| Pick disjoint sets covering each item exactly once | Exact Cover | Is there an “exactly once” condition? |
| Pick elements hitting every constraint group | Hitting Set | Picking elements or picking whole sets? |

### 9.1. Modeling workflow from natural language

1. Underline the **selectable objects**, the **mandatory constraints**, and the **objective** (at least k, at most k, minimize, maximize).
2. Define variables/vertices/elements/sets and state their exact meanings.
3. Translate constraints into Boolean clauses or edge/covering relations.
4. Prove both directions: a valid original solution yields a valid model solution, and a model solution recovers a valid original solution.
5. Check small examples, empty cases, duplicate keys, and inequality directions on thresholds.
6. After pattern recognition, choose an algorithm based on sizes and exactness vs approximation needs; **do not** always run brute force merely because a problem is NP-complete.

### 9.2. A prompt may carry multiple constraints

For example: pick the fewest suppliers to cover all products **but** two competing suppliers cannot both be selected. This is not pure Set Cover; an additional conflict constraint is present. SAT/Integer Programming or a Set Cover with conflicts variant may be used. Recognizing part of the structure does not permit ignoring the rest of the prompt.

## 10. From pattern recognition to an appropriate algorithm

For small instances, brute force can verify or serve as an oracle: SAT checks 2^n assignments; Clique checks 2^|V| vertex sets; Vertex Cover checks 2^|V| vertex sets; Set Cover checks 2^m subfamilies of sets.

For larger inputs:

- **SAT:** DPLL/CDCL, propagation, clause learning, specialized SAT solvers. 2SAT solves via SCC in linear time in formula size.
- **CLIQUE:** branch-and-bound, pruning via coloring/upper bounds, dedicated maximum clique algorithms; worst case remains exponential.
- **VERTEX COVER:** for small k, parameterized algorithms exist, e.g., branching on an edge (u,v): a vertex cover must contain u **or** v; depth at most k, yielding O(2^k) branches plus polynomial work.
- **SET COVER:** greedy approximation, branch-and-bound, integer programming, branching on uncovered elements, and specialized solvers.
- **When near-optimal suffices:** Vertex Cover has a 2-approximation from a maximal matching; greedy Set Cover has O(log |U|) ratio. For general Clique, do not assume a simple heuristic has a strong approximation ratio.

### 10.1. Small cases and special structure

A general problem being NP-complete **does not mean every instance is hard**, nor does it mean P≠NP is proven. One can exploit tree graphs, small treewidth, Horn clauses, few variables, small k, or an exponential-time oracle on small n. Distinguish **worst-case of the problem family** from **hardness of a concrete instance**.

### 10.2. Optimization differs from decision

For example, CLIQUE(G,k) asks YES/NO, whereas maximum clique asks for the largest size. Given a decision algorithm, one can find the optimum by testing multiple thresholds k (and tracing solutions if the solver provides witnesses) with polynomial overhead. Yet an optimization algorithm does not thereby belong to NP under the standard decision-class definition.

## 11. Data types and scale of the Java demo

The Java 17 code in this lesson uses `int` bitmasks to demonstrate **exact** oracles for small data:

- SAT has at most 18 variables; literals are encoded as signed integers: `+i` for x_i, `-i` for ¬x_i (1-based i).
- Each 3SAT clause has **exactly 3 literal positions**, duplicates allowed; at most 6 clauses so the reduction graph has at most 18 vertices.
- Simple undirected graphs have at most 18 vertices, stored via adjacency matrix.
- Set Cover has at most 18 elements and 18 sets; bit j of an `int` represents element j (0-based). Empty sets are valid though they contribute no coverage.
- The program returns -1 for **uncoverable** Set Cover; decision k≤... must interpret -1 as NO, not blindly compare -1<=k.

These small caps keep brute-force oracles fast and are **not** limits of the theoretical models. For larger n, specialized solvers/algorithms are required.

## 12. Complete Java 17: checking SAT, Clique, Vertex Cover, Set Cover

The following program includes four **exact solvers for small instances**: enumerating SAT assignments, Clique vertex sets, Vertex Cover vertex sets, and Set Cover subfamilies. In addition, it constructs the 3SAT → Clique reduction graph and complement graphs to verify two NP-hard equivalences. For Set Cover, the code uses **an independent dynamic-programming oracle over the bitmask of covered elements**, rather than comparing two identical subset-enumeration loops.

Save to `SatCliqueCoverDemo.java`. Runs on Java 17 or later; no libraries outside the JDK required.

```java
import java.util.Arrays;
import java.util.Random;

public final class SatCliqueCoverDemo {
    private SatCliqueCoverDemo() {}

    static final class Graph {
        final boolean[][] edge;

        Graph(int n) {
            if (n < 0 || n > 18) {
                throw new IllegalArgumentException("graph n must be 0..18");
            }
            edge = new boolean[n][n];
        }

        int n() {
            return edge.length;
        }

        void addEdge(int u, int v) {
            if (u < 0 || v < 0 || u >= n() || v >= n() || u == v) {
                throw new IllegalArgumentException("invalid edge");
            }
            edge[u][v] = edge[v][u] = true;
        }

        Graph complement() {
            Graph other = new Graph(n());
            for (int u = 0; u < n(); u++) {
                for (int v = u + 1; v < n(); v++) {
                    if (!edge[u][v]) other.addEdge(u, v);
                }
            }
            return other;
        }
    }

    // Literal = +i or -i, referring to 1-based Boolean variable i.
    // Return one satisfying assignment mask or -1 if UNSAT.
    static int findSatAssignment(int variables, int[][] clauses) {
        if (variables < 0 || variables > 18 || clauses == null) {
            throw new IllegalArgumentException("invalid SAT domain");
        }
        for (int[] clause : clauses) {
            if (clause == null) {
                throw new IllegalArgumentException("null clause");
            }
            for (int literal : clause) {
                if (literal == 0 || literal == Integer.MIN_VALUE
                        || Math.abs(literal) > variables) {
                    throw new IllegalArgumentException("invalid literal");
                }
            }
        }

        for (int assignment = 0; assignment < (1 << variables);
                assignment++) {
            boolean all = true;

            for (int[] clause : clauses) {
                boolean any = false;
                for (int literal : clause) {
                    int bit = Math.abs(literal) - 1;
                    boolean value = (assignment & (1 << bit)) != 0;
                    if (literal < 0) value = !value;
                    if (value) {
                        any = true;
                        break;
                    }
                }
                if (!any) {
                    all = false;
                    break;
                }
            }
            if (all) return assignment;
        }
        return -1;
    }

    // 3SAT -> CLIQUE: three vertices for each clause.
    static Graph from3Sat(int variables, int[][] clauses) {
        if (variables < 0 || variables > 18
                || clauses == null || clauses.length > 6) {
            throw new IllegalArgumentException("invalid 3SAT size");
        }

        for (int[] clause : clauses) {
            if (clause == null || clause.length != 3) {
                throw new IllegalArgumentException(
                    "each clause must contain 3 literal positions"
                );
            }
            for (int lit : clause) {
                if (lit == 0 || lit == Integer.MIN_VALUE
                        || Math.abs(lit) > variables) {
                    throw new IllegalArgumentException("invalid literal");
                }
            }
        }

        Graph g = new Graph(3 * clauses.length);
        for (int a = 0; a < clauses.length; a++) {
            for (int b = a + 1; b < clauses.length; b++) {
                for (int i = 0; i < 3; i++) {
                    for (int j = 0; j < 3; j++) {
                        if (clauses[a][i] != -clauses[b][j]) {
                            g.addEdge(3 * a + i, 3 * b + j);
                        }
                    }
                }
            }
        }
        return g;
    }

    // Exact maximum clique size by exhaustive vertex subsets.
    static int maxCliqueSize(Graph g) {
        int n = g.n(), best = 0;
        for (int mask = 0; mask < (1 << n); mask++) {
            int count = Integer.bitCount(mask);
            if (count <= best) continue;

            boolean valid = true;
            for (int u = 0; u < n && valid; u++) {
                if ((mask & (1 << u)) == 0) continue;
                for (int v = u + 1; v < n; v++) {
                    if ((mask & (1 << v)) != 0 && !g.edge[u][v]) {
                        valid = false;
                        break;
                    }
                }
            }
            if (valid) best = count;
        }
        return best;
    }

    // Exact minimum vertex cover size by exhaustive subsets.
    static int minVertexCoverSize(Graph g) {
        int n = g.n(), best = n;
        for (int mask = 0; mask < (1 << n); mask++) {
            if (Integer.bitCount(mask) >= best) continue;

            boolean valid = true;
            for (int u = 0; u < n && valid; u++) {
                for (int v = u + 1; v < n; v++) {
                    if (g.edge[u][v]
                            && (mask & (1 << u)) == 0
                            && (mask & (1 << v)) == 0) {
                        valid = false;
                        break;
                    }
                }
            }
            if (valid) best = Integer.bitCount(mask);
        }
        return best;
    }

    private static void checkCoverInput(int universeSize, int[] sets) {
        if (universeSize < 0 || universeSize > 18
                || sets == null || sets.length > 18) {
            throw new IllegalArgumentException("invalid cover size");
        }
        int full = (1 << universeSize) - 1;
        for (int set : sets) {
            if (set < 0 || (set & ~full) != 0) {
                throw new IllegalArgumentException("set outside universe");
            }
        }
    }

    // Exact Set Cover optimum, -1 if no covering family exists.
    static int minSetCoverSize(int universeSize, int[] sets) {
        checkCoverInput(universeSize, sets);
        int full = (1 << universeSize) - 1;
        int best = sets.length + 1;

        for (int selection = 0; selection < (1 << sets.length);
                selection++) {
            int chosen = Integer.bitCount(selection);
            if (chosen >= best) continue;

            int covered = 0;
            for (int i = 0; i < sets.length; i++) {
                if ((selection & (1 << i)) != 0) {
                    covered |= sets[i];
                }
            }
            if (covered == full) best = chosen;
        }
        return best == sets.length + 1 ? -1 : best;
    }

    // Independent Set Cover oracle: DP on the COVERED universe mask.
    static int minSetCoverDp(int universeSize, int[] sets) {
        checkCoverInput(universeSize, sets);
        int full = (1 << universeSize) - 1;
        int infinity = sets.length + 1;
        int[] dp = new int[1 << universeSize];
        Arrays.fill(dp, infinity);
        dp[0] = 0;

        for (int set : sets) {
            int[] next = dp.clone();
            for (int covered = 0; covered <= full; covered++) {
                if (dp[covered] == infinity) continue;
                int combined = covered | set;
                next[combined] = Math.min(
                    next[combined], dp[covered] + 1
                );
            }
            dp = next;
        }
        return dp[full] == infinity ? -1 : dp[full];
    }

    // Greedy picks the set covering most currently uncovered items.
    static int greedySetCoverSize(int universeSize, int[] sets) {
        checkCoverInput(universeSize, sets);
        int full = (1 << universeSize) - 1;
        int covered = 0, chosen = 0;

        while (covered != full) {
            int best = -1, maxGain = 0;
            for (int i = 0; i < sets.length; i++) {
                int gain = Integer.bitCount(
                    sets[i] & (full & ~covered)
                );
                if (gain > maxGain) {
                    maxGain = gain;
                    best = i;
                }
            }
            if (best < 0) return -1;
            covered |= sets[best];
            chosen++;
        }
        return chosen;
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        int[][] yes = {
            {1, 2, 3},
            {-1, 2, -3},
            {1, -2, 3}
        };
        int[][] no = {
            {1, 1, 1},
            {-1, -1, -1}
        };

        System.out.println(
            "3SAT satisfiable: " +
            (findSatAssignment(3, yes) >= 0)
        );
        System.out.println(
            "3SAT-to-Clique k=3: " +
            (maxCliqueSize(from3Sat(3, yes)) >= 3)
        );
        System.out.println(
            "UNSAT satisfiable: " +
            (findSatAssignment(1, no) >= 0)
        );
        System.out.println(
            "UNSAT-to-Clique k=2: " +
            (maxCliqueSize(from3Sat(1, no)) >= 2)
        );

        Graph g = new Graph(4);
        g.addEdge(0, 1);
        g.addEdge(1, 2);
        g.addEdge(2, 3);
        g.addEdge(3, 0);
        g.addEdge(0, 2);

        System.out.println("Graph max clique: " + maxCliqueSize(g));
        System.out.println(
            "Graph min vertex cover: " +
            minVertexCoverSize(g)
        );
        System.out.println(
            "Complement min VC: " +
            minVertexCoverSize(g.complement())
        );

        // Universe 1..6: A={1,2,3,4}, B={1,2,5},
        // C={3,4,6}. B + C cover all, while greedy takes 3.
        int[] sets = {0b001111, 0b010011, 0b101100};
        System.out.println(
            "Set cover optimum: " + minSetCoverSize(6, sets)
        );
        System.out.println(
            "Set cover greedy: " + greedySetCoverSize(6, sets)
        );

        Random rng = new Random(465L);

        for (int trial = 0; trial < 650; trial++) {
            int vars = 1 + rng.nextInt(5);
            int m = rng.nextInt(5);
            int[][] clauses = new int[m][3];

            for (int c = 0; c < m; c++) {
                for (int j = 0; j < 3; j++) {
                    int literal = 1 + rng.nextInt(vars);
                    clauses[c][j] = rng.nextBoolean()
                        ? literal : -literal;
                }
            }

            boolean sat = findSatAssignment(vars, clauses) >= 0;
            boolean clique = maxCliqueSize(
                from3Sat(vars, clauses)
            ) >= m;

            check(sat == clique,
                "3SAT reduction trial=" + trial);
        }

        for (int trial = 0; trial < 800; trial++) {
            int n = rng.nextInt(9);
            Graph randomGraph = new Graph(n);
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    if (rng.nextBoolean()) {
                        randomGraph.addEdge(u, v);
                    }
                }
            }

            Graph complement = randomGraph.complement();
            check(
                maxCliqueSize(randomGraph)
                    + minVertexCoverSize(complement) == n,
                "clique -> complement VC trial=" + trial
            );
            check(
                minVertexCoverSize(randomGraph)
                    + maxCliqueSize(complement) == n,
                "vertex cover <-> independent trial=" + trial
            );
        }

        for (int trial = 0; trial < 650; trial++) {
            int universe = rng.nextInt(9);
            int count = rng.nextInt(10);
            int full = 1 << universe;
            int[] candidateSets = new int[count];

            for (int i = 0; i < count; i++) {
                candidateSets[i] = rng.nextInt(full);
            }

            int optimum = minSetCoverSize(
                universe, candidateSets
            );
            int dpOptimum = minSetCoverDp(
                universe, candidateSets
            );
            int greedy = greedySetCoverSize(
                universe, candidateSets
            );
            check(optimum == dpOptimum,
                "SetCover DP trial=" + trial);
            check(
                optimum == -1
                    ? greedy == -1
                    : greedy >= optimum,
                "SetCover greedy trial=" + trial
            );
        }

        System.out.println(
            "3SAT-to-Clique tests: 650 PASS"
        );
        System.out.println(
            "Clique/complement-VC tests: 800 PASS"
        );
        System.out.println(
            "SetCover exact-vs-DP tests: 650 PASS"
        );
    }
}
```

### 12.1. Compiling and running

```bash
javac -encoding UTF-8 SatCliqueCoverDemo.java
java SatCliqueCoverDemo
```

**Expected output:**

```text
3SAT satisfiable: true
3SAT-to-Clique k=3: true
UNSAT satisfiable: false
UNSAT-to-Clique k=2: false
Graph max clique: 3
Graph min vertex cover: 2
Complement min VC: 1
Set cover optimum: 2
Set cover greedy: 3
3SAT-to-Clique tests: 650 PASS
Clique/complement-VC tests: 800 PASS
SetCover exact-vs-DP tests: 650 PASS
```

### 12.2. Code reading table

| Component | Function | Conditions/limits |
|---|---|---|
| `findSatAssignment` | Finds a satisfying SAT assignment, -1 if none | Max 18 variables; O(2^n × literal count) |
| `from3Sat` | Builds 3m vertices from m clauses, connects compatible literals from **two different clauses** | Exactly three literal positions per clause, max 6 clauses |
| `maxCliqueSize` | Enumerates all vertex subsets to find largest clique | Max 18 vertices |
| `minVertexCoverSize` | Enumerates all vertex subsets covering all edges | Max 18 vertices |
| `Graph.complement` | Adds missing edges between distinct vertices | Generates no self-loops |
| `minSetCoverSize` | Enumerates all set selections, returns minimum count or -1 | U and set count ≤18 |
| `minSetCoverDp` | DP oracle over covered element mask | Uses each set at most once |
| `greedySetCoverSize` | Picks set with largest new coverage gain until U is covered | Does not guarantee optimum |

### 12.3. Meaning of the test suites

The code tests **650** random 3CNF formulas with 0..4 clauses, 1..5 variables; each clause has three literal positions allowing duplicates. It compares **direct SAT result** with **CLIQUE(G,m)** on the constructed graph. The m=0 case is also checked per the empty-AND clause convention.

Next, **800** random graphs with 0..8 vertices are checked against two identities:

- `maxClique(G)+minVertexCover(Ḡ)=n`.
- `minVertexCover(G)+maxClique(Ḡ)=n`.

Finally, **650** Set Cover instances with universes of 0..8 elements and 0..9 subsets compare **brute-force set selection** against **DP over covered element masks**. When coverable, greedy must never return less than optimum; when uncoverable, both must detect no solution exists.

These tests aim to catch edge-building, complement-graph, threshold-sign, and bitmask bugs. Random tests **are not an NP-completeness proof**; the reduction proof in sections 7–8 handles that.

### 12.4. Bitmasks and Java pitfalls

In the SAT algorithm, bit i−1 of `assignment` corresponds to variable x_i. A literal −i evaluates to TRUE when that bit **equals 0**. When varCount=0 and there are no clauses, the empty assignment is a solution, so it returns 0, not -1.

In graphs, bit i of `mask` indicates whether vertex i is selected; Clique checks **all distinct vertex pairs**, whereas Vertex Cover checks **every edge has a selected endpoint**. These are different conditions and cannot be swapped.

In Set Cover, bit j is element j of U; ORing chosen set bitmasks produces `covered`. Only when `covered==full` is coverage complete. The program allows U=∅, where choosing **0 sets** is optimal. When uncoverable, it returns -1 and **must not** interpret -1 as a size smaller than threshold k.

To avoid overflowing `1<<n`, the program caps n≤18; all bit shifts stay safely within `int`. For larger problems, `BitSet` can be used, though changing representation does not make an NP-hard problem easy.

## 13. Short proofs and common reduction mistakes

**Wrong reduction direction:** finding A ≤p B where A is already NP-complete helps prove B is NP-hard. Never conclude A is NP-hard merely because B is hard, nor conclude B∈NP without providing a polynomial-time verifiable certificate.

**Wrong condition in Clique:** one vertex connected to many others does not make the group a clique. Clique requires **every pair**; finding one vertex covering many targets is a different problem.

**Confusing conflict edges with compatibility edges:** if edges in G represent conflict, picking a conflict-free group is Independent Set, equivalent to Clique in Ḡ, not Clique in G.

**Wrong complement threshold:** Clique(G,k) is equivalent to Vertex Cover(Ḡ,n−k). Do not use n+k, k, or n−k on G without proof.

**Wrong cover definition:** Vertex Cover covers **edges with vertices**; Set Cover covers **universe elements with subsets**. In the VC → SC reduction, each edge is a universe element and each vertex forms a set of its incident edges.

**Confusing “at most k” with “exactly k”:** Clique usually asks ≥k; Vertex Cover/Set Cover usually ask ≤k. From a clique larger than k, one can take any k vertices to make a k-clique. For a cover ≤k, there is no need to add extra elements up to k; reductions use the exact threshold relationship without forcing exact size k when not required.

**Treating Greedy as exact:** greedy Set Cover can take three sets when the optimum is only two sets. When exact optimal solutions are needed, use an exact method or prove correctness specifically for a special structure.

**Over-relying on brute force:** a 2^n enumeration program works for small n yet is unsuitable for n=100. Analyze complexity and choose algorithms according to input limits.

## 14. Quick pattern-recognition practice prompts

1. There are 30 on/off features and rules “if A then B,” “do not pick A with C.” **Hint:** SAT; if every clause has at most two literals, check 2SAT.
2. Given a friendship graph, pick at least 10 people where every pair knows each other. **Hint:** Clique(G,10).
3. Given a schedule-conflict graph, keep as many jobs as possible so no conflict edge connects two kept jobs. **Hint:** Maximum Independent Set.
4. Same conflict graph, cancel the fewest jobs so no conflict pair remains. **Hint:** Minimum Vertex Cover; max kept = n−min canceled.
5. Given 12 requirements, each software package solves a set of requirements; use at most three packages to cover all. **Hint:** Set Cover(U,S,3).
6. Assign each task to exactly one person and each person to at most one task. **Hint:** matching/assignment; do not jump straight to NP-complete if the structure is bipartite matching.
7. A CNF formula has only size-2 clauses. **Hint:** 2SAT, polynomial-time solvable; do not equate with general 3SAT.
8. Pick a group of employees where every pair has **no** conflict, edges mean “no conflict.” **Hint:** Clique on the compatibility graph.
9. Require every constraint to be satisfied **exactly once**, allowing no overlap. **Hint:** Exact Cover, distinct from Set Cover.
10. Two models are both NP-complete yet have different instance sizes. **Hint:** pick the representation that is more compact and propagates constraints better; NP-completeness does not directly compare constant factors across solvers.

## 15. Exercises with answers

**Ex 1.** What does SAT ask? *Answer:* whether there is a Boolean assignment making the formula true.

**Ex 2.** What does Clique ask? *Answer:* whether there is a set of at least k vertices with every pair adjacent.

**Ex 3.** What does decision Set Cover ask? *Answer:* whether at most k sets can be chosen to cover all of U.

**Ex 4.** Does Vertex Cover cover vertices or edges? *Answer:* pick vertices so that every **edge** has a chosen endpoint.

**Ex 5.** Why is Clique in NP? *Answer:* certificate is k vertices, checking all pairs in O(k²).

**Ex 6.** Does NP mean “cannot be solved in polynomial time”? *Answer:* no; it means having a polynomial-time verifiable certificate.

**Ex 7.** To prove B is NP-hard from NP-hard A, which direction is needed? *Answer:* A ≤p B.

**Ex 8.** In the classic reduction, how many vertices does 3SAT with m clauses create? *Answer:* 3m.

**Ex 9.** Are there edges between two literals in the same clause in that reduction? *Answer:* no.

**Ex 10.** Do two literals x and ¬x in different clauses have an edge? *Answer:* no, because they conflict.

**Ex 11.** What does a clique of size m in the reduction graph say? *Answer:* one consistent literal can be picked from every clause, so the formula is SAT.

**Ex 12.** Is (x∨x∨x)∧(¬x∨¬x∨¬x) satisfiable? *Answer:* no.

**Ex 13.** If G has a k-clique, what size vertex cover does the complement graph have? *Answer:* n−k.

**Ex 14.** An Independent Set of size k in G corresponds to a vertex cover of what size? *Answer:* a vertex cover of size n−k.

**Ex 15.** If α(G)=7 and n=10, what is τ(G)? *Answer:* 3.

**Ex 16.** Is a maximal clique necessarily maximum? *Answer:* no.

**Ex 17.** In the Set Cover example U={1..6}, how many sets does B∪C cover U with? *Answer:* two sets.

**Ex 18.** Greedy in that example picks A first; then how many sets does it need? *Answer:* three sets.

**Ex 19.** Converting Vertex Cover to Set Cover, what does U consist of? *Answer:* the edges of the graph.

**Ex 20.** What does the set corresponding to vertex v contain? *Answer:* the edges incident to v.

**Ex 21.** What is the minimum Set Cover of an empty universe? *Answer:* 0.

**Ex 22.** When all sets combined still fail to cover U, what is the decision answer for Set Cover(U,S,k)? *Answer:* NO for all valid k.

**Ex 23.** How do 2SAT and general 3SAT differ in hardness? *Answer:* 2SAT is in P, 3SAT is NP-complete.

**Ex 24.** Is Maximum Clique optimization or decision? *Answer:* optimization; CLIQUE(G,k) is decision.

**Ex 25.** Does greedy Set Cover guarantee the optimum? *Answer:* no; it has a general logarithmic approximation.

**Ex 26.** If edges represent conflicts, what is picking a conflict-free group? *Answer:* Independent Set on that graph.

**Ex 27.** Why not connect vertices within the same clause when reducing 3SAT to Clique? *Answer:* so that an m-clique must pick one vertex from each clause.

**Ex 28.** Can we deduce SAT is unsatisfiable merely because greedy failed to find a Set Cover? *Answer:* no; a valid reduction and an exact decision solver are required.

## 16. Recognition and verification checklist

1. Does the prompt ask for **decision**, finding one solution, counting, or optimization?
2. Are the items chosen Boolean variables, vertices, edges, or subsets?
3. Do edges mean compatibility or conflict?
4. Is the condition “every pair,” “no pair,” “every edge,” or “every element”?
5. Is the threshold inequality ≥k or ≤k?
6. Distinguished Clique, Independent Set, Vertex Cover, and Set Cover?
7. Does CNF have clauses of length at most 2 or length 3?
8. If reducing 3SAT→Clique, are there 3m vertices connecting only **different-clause, non-complementary** literals?
9. If reducing Clique→VC, used the **complement graph** and threshold n−k?
10. If reducing VC→SC, is the universe the **edge set** and each set the edges incident to a vertex?
11. Proven both directions YES⇔YES, not just one?
12. Verified polynomial certificate size and checking when claiming NP membership?
13. Labeled optimization forms NP-hard instead of mislabeling them NP-complete?
14. Handled empty universe, empty clauses, duplicate values, and infeasible configurations?
15. Distinguished greedy/heuristics from exact algorithms?
16. Considered n, k bounds, special structure, and resources before choosing a solver?
17. If using Java brute-force bitmasks, capped bit width and interpreted -1 correctly?
18. Cross-checked against an independent oracle on small inputs and tested counterexamples?

## Conclusion

**SAT** models Boolean logical constraints; **Clique** models groups where **every pair** is compatible; **Independent Set** models groups with no conflict edges; **Vertex Cover** picks the fewest vertices touching every edge; **Set Cover** picks the fewest sets covering every requirement.

The reduction chain **3SAT → Clique → Vertex Cover on the complement graph → Set Cover** is a standard illustration of proving NP-hardness. Reductions must be constructed in polynomial time and preserve satisfiability in **both directions**; recognizing the right pattern does not replace verifying the mapping's correctness.

For small instances, brute-force and DP solvers make strong oracles. For real-world instances, use SAT solvers, branch-and-bound, parameterized algorithms, or approximations depending on the goal. The purpose of pattern recognition is to **select the right mathematical language and solving tools**, not to conclude that every instance of an NP-complete problem is intractable.
