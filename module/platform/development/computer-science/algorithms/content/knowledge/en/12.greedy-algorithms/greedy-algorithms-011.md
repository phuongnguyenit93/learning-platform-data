# Greedy Choice on Matroids and Applicability Conditions

## 1. Why Are Some Greedy Problems Always Correct?

A **greedy algorithm** typically decides like this: at each step, pick the highest-priority element that still preserves validity, without ever backtracking to revise prior choices. This approach is often simple and fast, yet not always optimal.

For example, when selecting an acyclic set of edges, we can prioritize the edge with the highest weight and skip edges that create a cycle. Why does that method find a **maximum-weight spanning forest**? Answering requires more than the intuition "pick good edges first": we need the **exchange** property of the collection of valid solutions.

A **matroid** is the mathematical structure that abstracts that exact property. Given a finite matroid and weights defined for each element, the rule "scan in descending weight order, adding if still independent" finds a **maximum-weight basis**. If the goal is an arbitrary independent set rather than necessarily a basis, special care is needed when negative weights exist.

This lesson explains the matroid definition, how to verify a selection system is a matroid, the exchange-based proof of greedy, implementation on a **graphic matroid** via Kruskal's algorithm, and cases where the theorem cannot be applied.

## 2. Formal Definition: Ground Set and Family of Independent Sets

A finite matroid is a pair **M = (E, I)**:

- **E** is a finite **ground set** of selectable elements.
- **I** is a family of subsets of E, called **independent sets**.

Family I must satisfy three axioms:

**(M1) Non-empty:** the empty set is independent.

~~~text
∅ ∈ I
~~~

**(M2) Hereditary:** removing elements from an independent set never destroys independence.

~~~text
If B ∈ I and A ⊆ B, then A ∈ I.
~~~

**(M3) Exchange / augmentation:** if A and B are independent and B has more elements than A, there exists **at least one** element of B not in A that can be added to A while keeping independence.

~~~text
If A, B ∈ I and |A| < |B|,
then there exists e ∈ B \ A such that A ∪ {e} ∈ I.
~~~

Condition (M3) is the decisive distinction. Every matroid is a **hereditary independence system**, yet not every hereditary independence system is a matroid.

### Related Terminology

| Term | Meaning |
| --- | --- |
| Independent set | Set S belonging to I |
| Dependent set | Set S not belonging to I |
| Basis | An independent set **maximal under element inclusion** in E |
| Rank r(F) | Maximum cardinality of an independent set contained in F ⊆ E |
| Circuit | Minimal dependent set: removing any single element makes it independent |
| Independence oracle | Operation testing whether a set is independent |
| Weight w(e) | Weight or benefit attached to each element e |

"Maximal" does not mean "largest" in an arbitrary set system. Thanks to the exchange axiom, however, **every basis of a matroid has the exact same cardinality r(E)**. If two bases A, B had |A|<|B|, the exchange axiom would let us add an element from B into A, contradicting A's maximality. This is why weights of bases can be compared fairly without worrying that one basis has fewer elements than another.

## 3. Three Representative Types of Matroids

### 3.1. Uniform Matroid: Select at Most k Elements

Given E of n elements and integer 0 ≤ k ≤ n. Consider:

~~~text
I = {S ⊆ E : |S| ≤ k}
~~~

Clearly the empty set is valid; removing elements preserves validity. If |A|<|B|≤k, adding any element of B\A into A keeps |A|+1≤k. Thus this is a matroid.

- Wanting **exactly k elements** with maximum total weight: pick the k highest-weight elements, even if the last ones have negative weights.
- Wanting **at most k elements** with maximum total weight: pick only **positive**-weight elements in descending order; zero-weight elements may be skipped without reducing total weight.

Both problems share the same independence structure yet have **different output contracts**. For k=2 and weights [7, −1, −3], the optimal basis sums to 6 (choosing 7 and −1), whereas the optimal independent set is {7}, summing to 7.

### 3.2. Partition Matroid: Limiting Choices per Group

Partition E into disjoint groups E₁, E₂, ..., Eₜ. Each group i has a non-negative quota cᵢ. A set S is independent if:

~~~text
|S ∩ Eᵢ| ≤ cᵢ  for every i.
~~~

For instance, in a curriculum with multiple topic groups, allow at most two items from group A and at most one from group B. This is a matroid: empty set is valid and removing items never violates quotas; if independent sets A, B have |A|<|B|, there must be at least one group where B has more items than A, so adding an item from B\A in that group into A still respects the quota.

Greedy by score picks the highest-scoring items fitting remaining quotas if the goal is maximizing total score of a **basis** or following weight rules for an independent set.

Do not invoke the theorem automatically if groups **overlap** and elements are subject to multiple quotas not forming a partition matroid as above. Then the exchange axiom must be checked separately.

### 3.3. Graphic Matroid: Acyclic Edge Sets

Given an undirected graph G=(V,E). Ground set E is the set of **edges**, and:

~~~text
I = {F ⊆ E : (V,F) has no cycle}
~~~

Each independent F is a **forest**. A basis is a **spanning forest**: within every connected component of the original graph, selected edges connect all vertices of that component without cycles.

- The empty set has no cycles.
- Removing an edge from a forest creates no cycles.
- If A, B are forests and |A|<|B|, there must exist an edge in B connecting **two different connected components of (V,A)**. If every edge of B only connected vertices already in the same component of A, each s-vertex component could hold at most s−1 edges of B since B is also a forest; summing gives |B|≤|A|, a contradiction. Adding an edge joining two components of A creates no cycle.

Hence the graphic matroid satisfies (M3). **Kruskal** is greedy executed on a graphic matroid using a *disjoint-set union* (DSU) structure.

A self-loop is not independent even alone, as it forms a length-1 cycle. Parallel edges may be considered individually, yet two edges joining the same vertex pair cannot both be chosen as they form a length-2 cycle in a multigraph. This remains consistent with the graphic matroid.

### 3.4. Linear Matroid: Linear Independence

Given a finite set of vectors over a fixed field. A subset of vectors is independent if those vectors are **linearly independent**. Removing a vector keeps independence; the linear exchange theorem ensures (M3). Thus linearly independent vector sets form a matroid.

In implementation, the independence oracle can use Gaussian elimination / rank testing. The oracle no longer costs O(1), and with real numbers floating-point error must be managed: exact linear independence over a field differs from near-zero checks in floating point. Matroid theory guarantees **optimal choices given an exact oracle**, not that a numerical oracle works accurately.

## 4. Greedy Optimizes Weighted Bases on a Matroid

Assume E is finite, M=(E,I) is a matroid, weight function w:E→ℝ (or exact comparable values), and objective:

~~~text
Find a basis B ∈ I maximizing the sum of w(e) over e∈B.
~~~

General algorithm:

~~~text
G = ∅
Sort all e ∈ E by w(e) descending.

for each e in sorted order:
    if G ∪ {e} ∈ I:
        G = G ∪ {e}

return G
~~~

It never backtracks. Each time it adds an element only if independence holds. Since all of E is scanned, the final set is **maximal**: elements rejected earlier for creating dependence with the set chosen at that moment cannot suddenly become valid after adding even more elements, by heredity. Hence G is a **basis**.

### Mandatory Conditions Before Invoking the Theorem

1. The valid subset system truly satisfies all three axioms (M1), (M2), (M3), not merely "validity is checkable."
2. Weights contribute **additively and independently per element**: a set's total is ∑w(e), independent of selection order or non-linear interactions among elements.
3. The objective is an **optimal basis**; if any independent set is allowed, negative weights must be handled as in Section 6.
4. All elements belong to a **fixed finite ground set**; the independence test returns exact answers.
5. Priority order is **non-increasing** weight. Ties may be ordered arbitrarily; optimal total weight is guaranteed even if the chosen element subset differs.
6. The goal is **maximizing** total weight. For minimizing, reverse the sort order or negate weights accordingly, still requiring a matroid.

All weights need not be positive when finding a **basis**: a basis must reach full rank r(E), so negative-weight elements may be required to complete a basis.

## 5. Why Greedy on a Matroid Is Right: The Exchange Property

We can prove this via step-by-step replacement or via prefix ranks. The **prefix rank** view is very clean.

Sort E in non-increasing weight order:

~~~text
w(e₁) ≥ w(e₂) ≥ ... ≥ w(eₘ)
Fⱼ = {e₁, e₂, ..., eⱼ}
~~~

Once greedy finishes examining Fⱼ, its selected set Gⱼ is **a maximal independent subset of Fⱼ**. Any previously rejected element cannot be added later because dependence only grows as the chosen set grows. In a matroid, every maximal independent subset of Fⱼ has the same size r(Fⱼ), by the exchange axiom. Hence:

~~~text
|G ∩ Fⱼ| = r(Fⱼ)   for all j.
~~~

For any other basis B, B∩Fⱼ is also independent, so:

~~~text
|B ∩ Fⱼ| ≤ r(Fⱼ) = |G ∩ Fⱼ|.
~~~

Meanwhile, every basis has size r(E). We can decompose total weight of any basis S across prefixes:

~~~text
w(S) = w(eₘ)·r(E)
     + Σ[j=1..m-1] (w(eⱼ) - w(eⱼ₊₁)) · |S ∩ Fⱼ|.
~~~

This is summation by weight differences: each element eᵢ is summed from w(eₘ) plus the differences from i to m−1. Because the sequence is descending, every difference `w(eⱼ)−w(eⱼ₊₁)` is **non-negative**. The term `w(eₘ)·r(E)` is identical for every basis. Every prefix count of G is at least B's, so:

~~~text
w(G) ≥ w(B) for every basis B.
~~~

This proves greedy produces a **maximum-weight** basis, even when negative weights exist. The crucial mathematical point is (M3), because it ensures a maximal subset of every prefix attains the prefix's rank.

An equivalent explanation is the **exchange argument**: if an initial optimal basis lacks an element greedy just chose, another element can be swapped out for the greedy choice without decreasing total weight, while preserving independence and cardinality; repeating yields a basis matching greedy.

**Never rely solely on "greedy picks best at each step" as a proof:** without the exchange property, a locally best choice can block a combination with higher total benefit.

## 6. Optimal Basis vs. Optimal Independent Set with Negative Weights

Compare two problems:

- **Maximum-weight basis:** must return a **basis** of the matroid, so cardinality equals r(E). Greedy scans **all of E**, adding any element keeping independence, even with negative weights.
- **Maximum-weight independent set:** returns any independent set S, not required to be maximal. If weight is negative, **do not add negative elements**, because omitting them preserves independence and increases total weight.

For the arbitrary independent set problem, a correct approach considers only elements with **positive weight** in non-increasing order, adding while independent. Zero-weight elements can be skipped without hurting the objective; if another optimal solution is wanted, zeros may be accepted under an explicit convention. Reason: restricting the ground set to positive elements still yields a matroid (matroid restriction); on this restricted set every added element increases the sum, and an optimal independent set can be extended to a basis of the restricted matroid without lowering weight.

### Uniform Matroid Example

E={a,b,c}, pick at most 2 elements (rank-2 uniform matroid):

~~~text
w(a)=7, w(b)=-1, w(c)=-3
~~~

- Maximum-weight basis: {a,b}, total 6, because exactly 2 elements are needed.
- Maximum-weight independent set: {a}, total 7, because reaching full rank is not forced.
- If a basis-finding algorithm stops upon seeing −1, it returns **not a basis**. If an independent-set algorithm picks −1 just to "fill capacity," it returns a **suboptimal** answer.

For a **graphic matroid**, maximum-weight basis corresponds to maximum-weight spanning forest, which may include negative edges to connect each component of the original graph. Maximum-weight independent set is merely an acyclic forest of highest total weight and **might not span completely**, especially when connecting edges have negative weights.

## 7. Graphic Matroid and Descending-Order Kruskal

The matroid theorem yields a **maximum spanning forest** version of Kruskal:

1. List all edges in the undirected graph, including negative edges, parallel edges, and self-loops if any.
2. Sort edges by **descending** weight.
3. Maintain an acyclic set of chosen edges.
4. Scan each edge (u,v); select it if u and v currently belong to **different components** of the chosen forest, skip if already in the same component.
5. Finish after scanning all edges; the result is a **spanning forest** across each original connected component, with maximum total weight among all spanning forests.

To minimize total weight, reverse to **ascending** order: that is the familiar minimum spanning forest / Kruskal's algorithm.

### DSU as the Independence Oracle

Disjoint Set Union (Union-Find) supports:

- `find(u)`: finds the representative of u's component.
- `union(u,v)`: merges two components if distinct; returns true when adding the edge creates no cycle, false if it creates a cycle.

With path compression and union-by-size/rank, each DSU operation takes near-constant amortized time, formally **O(α(n))** via the inverse Ackermann function. The algorithm also needs one edge sort.

When the graph is disconnected, the result is a **forest**, not a single tree spanning all n vertices. If the graph has n vertices and c connected components (counting isolated vertices), every basis of the graphic matroid has exactly n−c edges.

### Why Skip a Self-Loop Even with High Weight?

Edge (v,v) forms a cycle by itself, so it belongs to no independent set of the graphic matroid. Greedy must **reject** that edge even if it carries the highest weight. Likewise, an edge connecting two vertices already connected via chosen edges creates a cycle and must be rejected.

The selection rule is "**preserve independence**," not "always take high weight."

## 8. Hand-Traced Example: Negative Edges and Self-Loop

Graph has 5 vertices V={0,1,2,3,4} and edges:

| Name | Endpoints | Weight |
| --- | --- | ---: |
| loop | (4,4) | 12 |
| AB | (0,1) | 9 |
| AC | (0,2) | 8 |
| BC | (1,2) | 7 |
| BD | (1,3) | 6 |
| CD | (2,3) | 5 |
| DE | (3,4) | −2 |
| CE | (2,4) | −4 |

Scan descending by weight:

| Step | Edge | Choice | Explanation |
| ---: | --- | --- | --- |
| 1 | loop, 12 | Skip | (4,4) is a self-loop, always forms a cycle |
| 2 | AB, 9 | Select | Connects 0 and 1, independent |
| 3 | AC, 8 | Select | Connects vertex 2 into 0's component |
| 4 | BC, 7 | Skip | 1 and 2 already connected via 0 |
| 5 | BD, 6 | Select | Connects vertex 3 into selected component |
| 6 | CD, 5 | Skip | 2 and 3 already connected |
| 7 | DE, −2 | Select | Connects vertex 4; despite negative weight, needed for basis |
| 8 | CE, −4 | Skip | 2 and 4 already connected |

Result:

~~~text
Chosen edges: [AB, AC, BD, DE]
Total = 9 + 8 + 6 - 2 = 21
Selected edge count = 4 = n - c = 5 - 1
~~~

The original graph is connected, so a basis has 4 edges. Dropping DE solely because of its negative weight leaves an independent set that is not a basis (vertex 4 remains disconnected), **failing the spanning forest objective**.

Another spanning tree `[AB, AC, BD, CE]` totals 9+8+6−4=19, lower than 21. The main algorithm need not test all trees: matroid theory guarantees greedy optimality. Still, for small graphs, **enumerating all spanning forests** is a great independent test.

## 9. Java 17+: Complete Maximum Spanning Forest Program

The example below sorts edges by descending weight; on equal weights, ascending edge name breaks ties so demo output is deterministic. DSU checks independence. Negative weights are considered because the objective is a **basis**.

Contract:

- n is vertex count, numbered 0 to n−1; n=0 is permitted when there are no edges.
- `edges` is a non-null list; each edge and edge name is non-null; endpoints must lie in [0,n).
- Graph is undirected; self-loops and parallel edges are allowed and may be skipped by DSU.
- Returns a new structurally unmodifiable edge list, `long` total weight, and final component count.
- The input list is not sorted or mutated.
- n<0 or invalid endpoints throw `IllegalArgumentException`; nulls throw `NullPointerException`; if total weight overflows `long`, `Math.addExact` throws `ArithmeticException` instead of silently wrapping.

Save file **MatroidGreedyExample.java**:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class MatroidGreedyExample {
    private MatroidGreedyExample() {}

    public record Edge(String name, int u, int v, long weight) {}

    public record Forest(
            List<Edge> chosen, long totalWeight, int components) {}

    private static final class DSU {
        private final int[] parent;
        private final int[] size;
        private int components;

        DSU(int n) {
            parent = new int[n];
            size = new int[n];
            components = n;
            for (int i = 0; i < n; i++) {
                parent[i] = i;
                size[i] = 1;
            }
        }

        int find(int x) {
            while (x != parent[x]) {
                parent[x] = parent[parent[x]];
                x = parent[x];
            }
            return x;
        }

        boolean union(int a, int b) {
            int rootA = find(a);
            int rootB = find(b);

            if (rootA == rootB) {
                return false;
            }
            if (size[rootA] < size[rootB]) {
                int temp = rootA;
                rootA = rootB;
                rootB = temp;
            }

            parent[rootB] = rootA;
            size[rootA] += size[rootB];
            components--;
            return true;
        }

        int components() {
            return components;
        }
    }

    /**
     * Maximum-weight spanning forest of an undirected graph.
     * Considers negative edges when needed to complete a basis.
     * Supports parallel edges and self-loops.
     */
    public static Forest maximumSpanningForest(
            int vertices, List<Edge> edges) {
        if (vertices < 0) {
            throw new IllegalArgumentException("vertices < 0");
        }
        Objects.requireNonNull(edges, "edges");

        List<Edge> ordered = new ArrayList<>(edges);
        for (Edge e : ordered) {
            Objects.requireNonNull(e, "edge");
            Objects.requireNonNull(e.name(), "edge.name");
            if (e.u() < 0 || e.u() >= vertices
                    || e.v() < 0 || e.v() >= vertices) {
                throw new IllegalArgumentException("invalid endpoint");
            }
        }

        ordered.sort(
                Comparator.comparingLong(Edge::weight)
                        .reversed()
                        .thenComparing(Edge::name));

        DSU dsu = new DSU(vertices);
        List<Edge> chosen = new ArrayList<>();
        long total = 0L;

        for (Edge e : ordered) {
            if (dsu.union(e.u(), e.v())) {
                chosen.add(e);
                total = Math.addExact(total, e.weight());
            }
        }

        return new Forest(
                List.copyOf(chosen), total, dsu.components());
    }

    private static List<String> names(Forest forest) {
        return forest.chosen().stream()
                .map(Edge::name)
                .toList();
    }

    public static void main(String[] args) {
        List<Edge> graph = List.of(
                new Edge("loop", 4, 4, 12),
                new Edge("AB", 0, 1, 9),
                new Edge("AC", 0, 2, 8),
                new Edge("BC", 1, 2, 7),
                new Edge("BD", 1, 3, 6),
                new Edge("CD", 2, 3, 5),
                new Edge("DE", 3, 4, -2),
                new Edge("CE", 2, 4, -4));

        Forest result = maximumSpanningForest(5, graph);
        System.out.println("Selected: " + names(result));
        System.out.println("Total weight: " + result.totalWeight());
        System.out.println("Components: " + result.components());
        System.out.println("Original edge count: " + graph.size());

        List<Edge> negative = List.of(
                new Edge("X", 0, 1, -2),
                new Edge("Y", 1, 2, -3),
                new Edge("Z", 0, 2, -4));
        Forest neg = maximumSpanningForest(3, negative);
        System.out.println("Negative basis edges: " + names(neg));
        System.out.println("Negative basis weight: " + neg.totalWeight());

        Forest empty = maximumSpanningForest(0, List.of());
        System.out.println("Empty graph components: "
                + empty.components());

        try {
            maximumSpanningForest(
                    2, List.of(new Edge("bad", 0, 2, 3)));
        } catch (IllegalArgumentException ex) {
            System.out.println("Invalid endpoint: IllegalArgumentException");
        }
    }
}
~~~

Compile with JDK 17 or newer:

~~~bash
javac MatroidGreedyExample.java
java MatroidGreedyExample
~~~

Exact stdout:

~~~text
Selected: [AB, AC, BD, DE]
Total weight: 21
Components: 1
Original edge count: 8
Negative basis edges: [X, Y]
Negative basis weight: -5
Empty graph components: 0
Invalid endpoint: IllegalArgumentException
~~~

In the three-negative-edge graph, the algorithm still picks `[X,Y]` to connect all three vertices. Total −5 is optimal **among spanning trees** of that graph; the empty set with total 0 would beat it if the goal were **maximum-weight independent edge set** instead of a spanning tree. This directly tests the difference between the two contracts.

The output list is created fresh via `List.copyOf`; the code does not sort or modify the input `List<Edge>`. `Edge` instances are immutable records. Edge names are purely for display and tie-breaking, having no effect on independence checks.

## 10. Complexity Analysis and Computational Assumptions

Let n=|V| and m=|E|:

| Step | Time | Auxiliary memory |
| --- | --- | --- |
| Copy/validate edge list | O(m) | O(m) |
| Sort edges | O(m log m) | Depends on sort library and data structure |
| Initialize DSU | O(n) | O(n) |
| m independence checks/unions via DSU | O(m α(n)) amortized | O(n) for DSU arrays |
| Store result edge set | O(m) space max | O(m) |
| Total | O(m log m + m α(n) + n) | O(m+n) |

For small n,m such as 0 or 1, one can write O(m log(m+1)+m α(n+1)+n) to avoid interpreting log 0. On typical graphs, sorting dominates time. If edges arrive already sorted descending and copying to sort is unneeded, sorting cost can be excluded from the greedy phase, though DSU stays.

**The independence oracle dictates actual cost.** The general matroid greedy algorithm scans O(|E|) elements after sorting; each independence test can cost far more than DSU, e.g., matrix rank checks for linear matroids. Never assert an algorithm on every matroid runs in O(m log m) without specifying oracle cost.

With m edges stored for sorting, O(m) memory is natural. For huge weights, the code uses `Math.addExact` to catch `long` overflow; the mathematical algorithm works on exact sums while finite-integer implementations need explicit overflow policies. If sums can exceed `long`, switch to `BigInteger` and include big-integer arithmetic cost.

## 11. Counterexample: 0/1 Knapsack Is Usually Not a Matroid

Consider selecting items with **weights** such that total weight does not exceed capacity 4:

| Item | Weight | Value |
| --- | ---: | ---: |
| a | 3 | 4 |
| b | 2 | 3 |
| c | 2 | 3 |

The family of valid selection sets contains the empty set and is hereditary. Yet take:

~~~text
A = {a}     : weight 3, |A|=1
B = {b,c}   : weight 4, |B|=2
~~~

Both A and B are valid, yet neither b nor c can be added to A: weight 3+2=5 exceeds 4. There is no e∈B\A such that A∪{e} is valid. Thus the **exchange axiom fails**, so this set system is not a matroid.

If greedy only prioritizes **descending item value**, it picks a first (value 4), then cannot pick b or c, total 4. A better solution is `{b,c}`, total 6. One cannot invoke "greedy is right on matroids" to justify this problem.

Even greedy by **value/weight** fails general 0/1 knapsack: capacity 50, items (weight, value)=(10,60),(20,100),(30,120). By descending ratio, it picks (10,60) and (20,100), total 160; picking (20,100),(30,120) achieves total 220. The ratio rule is optimal for **fractional knapsack** where taking fractions is allowed, not automatically for 0/1 knapsack.

## 12. Counterexample: Interval Scheduling and Matroid Boundaries

Given half-open intervals:

~~~text
a = [0,4)
b = [0,2)
c = [2,4)
~~~

Non-overlapping intervals may be selected together. The family of conflict-free schedules is hereditary. Consider:

~~~text
A = {a},          |A| = 1
B = {b, c},       |B| = 2
~~~

Both sets are valid. Yet adding b to A conflicts with a; adding c to A also conflicts with a. Thus the **exchange axiom is violated** and it is not a matroid.

Nevertheless, the **earliest-finish** rule is still optimal for selecting the **maximum number of non-overlapping intervals** with equal weights. That greedy algorithm is right thanks to a **problem-specific exchange proof**, not because the schedule family is a matroid.

If jobs carry varying weights and we want maximum total weight, picking purely by earliest finish usually fails; classic **weighted interval scheduling** uses dynamic programming after sorting by finish time. Lesson: **not being a matroid does not mean every greedy algorithm fails**, yet you must not cite the matroid theorem without verifying its axioms.

## 13. Other Conditions Breaking the Greedy Guarantee

Beyond missing (M3), other failure sources include:

### Interacting Weights

If "group benefit" is not the sum of fixed w(e), e.g., picking two elements together creates synergy or cancellation, the linear maximum-weight basis theorem does not apply directly. Formulate the actual objective function and seek another theorem if greedy is desired.

### Multiple Simultaneous Matroid Constraints

An independent set required to lie in the **intersection of two matroids** need not form a matroid itself. Specialized algorithms exist for **matroid intersection**; one cannot simply apply a single-matroid greedy pass to every two-constraint intersection problem.

### Faulty Independence Oracle

If cycle detection is wrong—e.g., checking only whether the new edge shares both endpoints with one prior edge without checking multi-edge paths—the algorithm can pick cycles. If using linear independence over floating-point numbers with a bad tolerance, the oracle can misclassify independence. The theorem holds only when independence is tested accurately.

### Input Mutating During Execution

A matroid is defined over a fixed ground set and family I. If edges/quotas/weights change partway through selections without updating the model, the original greedy proof no longer matches the new objective.

### Tied Weights

Tie-breaking order can yield **different solution sets** while total optimal weight stays the same. If a problem demands the "lexicographically smallest solution" or a specific secondary criterion, design an appropriate tie-breaker and prove it meets the extra objective. The Java example uses ascending names for reproducible output, without claiming uniqueness.

## 14. Testing and Independent Verification

### 14.1. Mandatory Scenarios

| Input or model | Condition to verify |
| --- | --- |
| Sample graph 5 vertices, 8 edges | Selects [AB,AC,BD,DE], total 21 |
| High-weight self-loop | Does not select self-loop |
| Edge forming a cycle | Skipped if endpoints already connected |
| Negative edge needed to join components | Still selected for spanning forest |
| Three negative edges on a triangle | Picks two edges −2,−3; total −5 for **basis** |
| Disconnected graph | Returns forest, edge count n−c |
| Graph n=0, m=0 | Empty selection list, 0 components |
| Isolated vertex | Kept as its own component, no spurious edges |
| Parallel edges | Does not pick two edges forming a cycle |
| Two equal-weight edges | Total correct; selected set may vary by tie-break |
| Endpoint outside [0,n) | IllegalArgumentException |
| Null edges or null Edge | NullPointerException |
| Long total weight overflow | ArithmeticException via Math.addExact |
| Rank-2 uniform matroid with weights [7,−1,−3] | Optimal basis sums to 6; optimal independent set sums to 7 |

### 14.2. Exhaustive Enumeration Oracle for Small Graphs

To test Kruskal independently, for small enough m edges enumerate all 2^m subsets:

1. Find the number of connected components c of the **original graph** (ignoring self-loops when connecting components).
2. For each subset F, verify F has no cycles.
3. Keep only F with exact size **n−c edges**; those are the bases of the graphic matroid.
4. Compute total weight of each basis and take the maximum.
5. Compare against Kruskal's total; also verify selected edges are acyclic and count equals n−c.

For large m this is unusable due to 2^m scaling; it is a **small-input test oracle**, not a production solver.

One can also test maximum-weight independent set by enumerating **all** acyclic edge sets (without forcing n−c edges) and comparing against greedy run only on positive-weight edges. The two objectives can differ in total weight when negative edges exist.

### 14.3. Testing the Exchange Axiom on Small Ground Sets

When building a new family I suspected of being a matroid, on a small ground set:

- Check ∅ belongs to I.
- For every independent B and every A⊆B, check A is independent.
- For every independent A, B with |A|<|B|, verify there exists at least one e∈B\A such that A∪{e} is independent.

Finite testing does not replace a general proof for all sizes, yet can catch counterexamples early. Finding **one pair A, B violating (M3)** suffices to conclude the model is **not a matroid**.

## 15. Checklist for Applying Matroid Greedy

- [ ] Have ground set E and independence condition I been defined precisely?
- [ ] Is ∅ valid and does the hereditary property hold?
- [ ] Is the **exchange** axiom proved or solidly justified?
- [ ] Is the goal an **optimal basis** or an **optimal independent set**?
- [ ] If a basis, are negative-weight elements included when needed to reach full rank?
- [ ] If any independent set, are negative/zero weights handled appropriately?
- [ ] Is the objective truly the sum of fixed per-element weights?
- [ ] Is the sort ascending vs. descending matching minimization vs. maximization?
- [ ] Does the independence oracle check accurately while preserving input data?
- [ ] Are sorting and independence-test costs included in complexity?
- [ ] For graphs, are self-loops, parallel edges, disconnected graphs, and negative edges handled?
- [ ] If the system is not a matroid, have you avoided invoking the greedy theorem without a separate proof?
- [ ] Have both a passing example and an exchange counterexample been tested?

**Conclusion:** the power of greedy choice on a matroid comes from **heredity and the exchange axiom**, not merely from picking high-scoring elements. On a matroid, scanning elements in descending weight order and adding while independent yields a **maximum-weight basis**. To find an arbitrary independent set, account for negative weights; to apply greedy to other constraints like knapsack or interval scheduling, verify the axioms or build a problem-specific proof instead of assuming greedy is always right.
