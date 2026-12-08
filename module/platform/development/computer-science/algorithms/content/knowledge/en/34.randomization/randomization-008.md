# Karger’s Algorithm for Minimum Cut

**Karger’s algorithm** is a **randomized** algorithm for finding the **global minimum cut** of an undirected graph. Instead of enumerating all vertex partitions, the algorithm repeatedly **picks an edge connecting two distinct vertex groups uniformly at random and contracts that edge**. When two vertex groups (two supernodes) remain, the number of edges crossing between them is a candidate cut value. A single run may fail to hit the optimum, yet multiple independent runs rapidly drive down failure probability.

This lesson **“Karger’s Algorithm for Minimum Cut”**, belonging to the **Randomization** group of Computer Science Algorithms, thoroughly explains edge contraction on **multigraphs**, the role of parallel edges and self-loops, uniform edge selection via reservoir sampling, DSU, the proof of minimum success probability **2/[n(n−1)]** on connected undirected graphs, repetition to amplify probability, time bounds of practical implementations, a failing K4 example, and independent verification via exhaustive search.

The Java 17+ section is a standalone program checking outputs alongside two-sided cut witnesses. Practical checks pass **1,098 exhaustive simple graphs** and **1,600 seeded multigraphs** with parallel edges and self-loops.

## 1. What is a global cut?

Given an undirected graph G=(V,E). Choose a set S such that:

~~~text
S is nonempty.
V\S is nonempty.
~~~

The cut δ(S) is the set of **edge copies** having exactly one endpoint in S and the other endpoint in V\S. The cut value is the number of crossing edges:

~~~text
cut(S) = |δ(S)|.

λ(G) = min cut(S)
       over all nonempty S, S != V.
~~~

The value λ(G) is called the **global min-cut**. If G has n≥2 vertices yet is disconnected, λ(G)=0: we can pick one connected component as S. For n=0 or n=1, no partition into two nonempty groups exists; the API in this lesson adopts the convention of returning 0, clearly noting this is a software convention.

**Do not confuse global min-cut with s–t min-cut:** in the s–t problem, vertex s must lie on one side and t on the other, whereas basic Karger here is free to choose any two sides.

## 2. Multigraphs: parallel edges must be preserved

Karger’s algorithm operates naturally on **multigraphs**: there may be multiple edges between the same pair of endpoints. Each edge is a separate entry in list E.

Example:

~~~text
V={0,1}.
E={(0,1),(0,1),(1,0)}.

Global min-cut = 3.
~~~

All three edge copies cross the cut {0}|{1}; edge (1,0) is a separate undirected copy, not discarded merely because its endpoints are written in reverse order.

If two self-loops (0,0) and (1,1) are added, they **do not cross any cut**. When contracting edges, edges that previously connected two vertices can become self-loops once both endpoints belong to the same supernode; they must be excluded from eligible edges for future contractions.

**Serious mistake:** turning List<Edge> into Set<Edge> drops parallel edge copies, altering both the cut value and the algorithm’s probability distribution.

## 3. What is contracting an edge?

Pick an edge (u,v) such that u,v currently belong to **two different supernodes**. Contracting the edge means merging the two supernodes, treating all original vertices in both groups as one new group. Edges connecting the new group to other supernodes remain, including multiple edges between the same two supernodes.

~~~text
Before:
A -- B   and   A -- C, B -- C.

Contract A--B:
{A,B} -- C has two edge copies.
A--B becomes an internal edge (self-loop).
~~~

One valid contraction **decreases the number of supernodes by exactly one**. Picking an edge that has already become a self-loop does not reduce the supernode count and breaks the progress invariant.

In the Java implementation, there is no need to mutate the original edge list. A DSU tracks each endpoint’s group; if both endpoints share a root, the edge is treated as a self-loop in the contracted graph; if they have different roots, it remains an eligible edge.

## 4. Triangle example

Given a triangle:

~~~text
V={0,1,2}.
E={(0,1),(1,2),(2,0)}.
~~~

Every nontrivial partition cuts two edges, so λ(G)=2. If Karger picks edge (0,1) to contract, two supernodes A={0,1} and B={2} remain. Both old edges (1,2) and (2,0) become A–B edges.

The counted value is **2**. Picking any first edge in the triangle yields the same outcome; the actual success probability on a triangle is 1. This **does not contradict** the general lower bound 2/[3·2]=1/3: a lower bound is not the exact probability for every graph.

## 5. Single-run Karger pseudocode

~~~text
KargerOnce(G):
    Initially each vertex is its own supernode.

    while number of supernodes > 2:
        Pick uniformly an edge copy e
        whose endpoints lie in different supernodes.

        If no eligible edges remain:
            Remaining graph is disconnected.
            Stop, a cut of 0 can be formed.

        Contract the two supernodes at endpoints of e.

    Choose one supernode as side A,
    all remaining original vertices as side B.

    Count original edge copies of G
    with endpoints in different sides.

    Return cut size along with both sides A and B.
~~~

If n≥2 and the graph is connected, an edge connecting different supernodes always exists whenever more than one supernode remains, so the algorithm can contract down to two supernodes.

For **disconnected** graphs, you must handle running out of eligible edges before reaching two supernodes. The program exits the loop and returns a partition of cut size 0, instead of sampling randomly from an empty set.

## 6. Edge selection must be uniform over surviving edge copies

Suppose after contraction, three supernodes A,B,C have:

~~~text
5 edges connecting A-B.
1 edge connecting A-C.
2 edges connecting B-C.

Total 8 eligible edges.
~~~

Standard Karger picks an edge copy **uniformly among all 8 copies**, so the probabilities of picking types A-B, A-C, and B-C are 5/8, 1/8, and 2/8 respectively.

If you pick uniformly among the three **supernode pairs** A-B, A-C, B-C, each type gets probability 1/3. That **is no longer standard Karger’s distribution**; the success probability proof cannot be applied directly.

Similarly, picking a random vertex and then a random incident edge does not necessarily select edges uniformly, because vertices have varying degrees. To obtain the classic Karger bound, you must genuinely select uniformly over surviving edge copies.

## 7. Reservoir sampling and DSU

An easy-to-audit approach scans all original edges, skips edges whose endpoints share a DSU root, and uses **reservoir sampling** to pick uniformly among surviving eligible edges:

~~~text
selected = none.
seen = 0.

for each edge copy e:
    if find(e.u) != find(e.v):
        seen++
        with probability 1/seen:
            selected = e.
~~~

Proof: after k eligible edges, each edge seen so far has probability 1/k of being held. The k-th edge is picked with probability 1/k; an earlier edge surviving from step k−1 with probability 1/(k−1) is not replaced with probability (k−1)/k, multiplying to 1/k.

In Java:

~~~java
candidates++;
if (random.nextInt(candidates) == 0) {
    selected = i;
}
~~~

The DSU includes `find` with **path compression** and `union` by **size**. It represents each supernode as a set of original vertex labels and tracks `components`. Each selected eligible edge decreases `components` by one.

## 8. K4 example that can fail

The complete graph K4 has four vertices 0,1,2,3 and 6 edges. Every vertex has degree 3, so the global min-cut is **3**: separating one vertex from the other three.

Suppose the first contraction picks (0,1), forming supernode A={0,1}. Then the three supernodes A,2,3 have:

~~~text
A--2: 2 copies.
A--3: 2 copies.
2--3: 1 copy.
Total: 5 edges.
~~~

If the next contraction picks (2,3), we obtain two supernodes {0,1} and {2,3}; **4 edges** cross between them. This Karger run returns **4**, larger than the true min-cut 3.

If the second contraction picks one of the **4** edges linking A to 2 or 3, we obtain a 1-vs-3 vertex partition with cut=3. Thus in K4, the single-run success probability is **4/5**, and the probability of returning 4 is 1/5.

This example illustrates **one-sided Monte Carlo**: a single run always returns **a valid cut**, yet may return a non-optimal cut.

## 9. Partition invariant and output witnesses

At all times, every original vertex belongs to **exactly one supernode**. The supernodes form a partition of V. Each valid `union` merges two groups without losing or creating vertices.

An original edge is internal if its endpoints share a root, or surviving if they have different roots. All parallel edges appear separately in the list, preserving multiplicity during counting.

Once two sides A,B are formed, `partition` counts over the original edge list:

~~~text
crossing = 0
for each Edge(u,v) in G.edges:
    if side(u) != side(v):
        crossing++
~~~

This is a **verifiable witness**: `Cut` stores `size`, `sideA`, `sideB`. One can re-count directly without trusting intermediate state or the randomness that produced the result.

## 10. A single run can never return less than the true min-cut

By definition, λ(G) is the **minimum over all valid partitions**. One Karger run returns a valid partition when n≥2, hence:

~~~text
cut(KargerOnce(G)) >= λ(G).
~~~

This inequality is **deterministic**: independent of random luck. A run can return more than λ(G), yet cannot return less than λ(G) unless there is a bug in the implementation or oracle.

When running multiple trials and taking the minimum:

~~~text
best = min(cut_1, cut_2, ..., cut_T).
best >= λ(G).
~~~

As soon as even one run hits the true min-cut, `best` equals λ(G). Thus the algorithm reduces error probability **in the direction of overestimation**, never risking underestimation.

## 11. Proof of the 2/[n(n−1)] probability bound

Suppose G is undirected and **connected**, n≥2, and k=λ(G)>0. Fix **one minimum cut** C consisting of k edge copies.

If the entire process **never contracts any edge belonging to C**, the two sides of C are never merged. When two supernodes remain, the algorithm returns C exactly.

Suppose contraction has reached r supernodes without touching C yet. Each supernode corresponds to a nonempty proper subset of original vertices, so the boundary of each supernode has at least k edge copies (since k is the global min-cut). The total degree of the contracted graph is at least rk, so the number of eligible edges m_r satisfies:

~~~text
m_r >= r*k/2.
~~~

Exactly **k edges belonging to C** still cross between the two sides of the fixed cut. Because surviving edges are chosen uniformly:

~~~text
P(contract edge of C at step r | C intact)
     = k/m_r
     <= 2/r.

P(avoid C at step r | C intact)
     >= (r−2)/r.
~~~

Multiplying the **conditional** probabilities as r decreases from n down to 3:

~~~text
P(C survives intact)
 >= product_(r=3)^n [(r−2)/r]
 = [1*2*...*(n−2)]/[3*4*...*n]
 = 2/[n(n−1)].
~~~

Thus the probability **a single run returns the min-cut** is at least 2/[n(n−1)]. This is a lower bound, not meaning every graph succeeds with that exact probability.

The proof depends on **uniform selection over surviving edges** and multigraphs keeping exact multiplicities; changing the sampling distribution can invalidate the k/m_r steps.

## 12. Amplifying probability via T trials

Suppose one run has success probability at least p=2/[n(n−1)]. Run T **independent** trials, each starting with a fresh DSU, and keep the smallest cut.

The probability all T trials fail is bounded by:

~~~text
P(miss all T)
 <= (1−p)^T
 <= exp(−p*T).
~~~

To ensure failure probability at most δ for 0<δ<1, pick:

~~~text
T >= [n(n−1)/2] * ln(1/δ).
~~~

Hence O(n² log(1/δ)) trials suffice under the **classic bound**. For n=2, there are only two vertices so a single run already yields the sole cut.

`java.util.Random` in the demo is a seeded **PRNG** for reproducible testing; the independence proof above models ideal uniform independent draws. Do not assume a fixed seed supplies probabilistic guarantees or makes Karger deterministic.

## 13. Why take the minimum rather than the average?

Karger can return values that are too large; the average of observed cuts is not the min-cut and can exceed λ(G) even if several runs found the optimum.

Proper repetition loop:

~~~text
best = none.
random = Random(seed).

for t=1..T:
    current = KargerOnce(G, random).
    if best is none or current.size < best.size:
        best = current.

return best.
~~~

In the actual code, on ties in size, `repeated` breaks ties using **lexicographical order of sideA** for reproducible output. This tie-breaking rule **does not affect the probability of hitting the min-cut value**.

Always preserve both sides of `best` when witnesses are required. Storing only an integer cut size without recovering the partition makes verification and downstream usage difficult.

## 14. Disconnected graphs

If G has two or more connected components, pick one component as S and the remaining components as V\S; no edges cross between them, so the global min-cut equals **0**.

Example:

~~~text
V={0,1,2,3}.
E={(0,1),(2,3)}.

Two components: {0,1} and {2,3}.
S={0,1}, V\S={2,3}.
cut(S)=0.
~~~

Karger cannot contract two groups from different original components because no edges link them. When no surviving edges remain while supernode count is still >2, the program stops, picks the group containing vertex 0 as A and the rest as B. Both sides still form cut=0.

This case is crucial: a `while components>2` loop that fails to check for an empty eligible-edge set can crash or hang on disconnected inputs.

## 15. Degenerate cases

| Input | API meaning / behavior |
| --- | --- |
| n=0 | By convention returns cut=0, both sides empty |
| n=1 | By convention returns cut=0, A=[0], B=[] |
| n=2 with t parallel edges | Cut equals exactly t |
| Only self-loops | Cut=0 |
| No edges, n≥2 | Cut=0 |
| Connected path graph | Min-cut=1 |
| Disconnected graph n≥2 | Min-cut=0 |
| Endpoints outside [0,n) | IllegalArgumentException |
| Calling repeated with T≤0 | IllegalArgumentException |

For n=0/1, no two nonempty sides exist, so clearly state that returning 0 is a **convention for API generality**, not the result of optimization over valid partitions.

The Graph edge list is copied immutably via `List.copyOf`. The code validates vertex labels and never mutates the original Graph object across runs.

## 16. Complexity of the edge-scanning DSU implementation

Let n=|V|, m=|E| counting every **edge copy**, including self-loops. Each valid contraction reduces supernode count by 1, so there are at most **n−2** contraction steps.

At each step, the code scans all m original edges, performing two `find` calls to test if still alive. With path compression and union by size, average DSU cost is bounded by the inverse Ackermann function α(n).

Therefore:

~~~text
Single run:
    O(n*m*α(n) + n) time.
    O(n) auxiliary space beyond edge list.

Treating DSU/find as nearly constant:
    O(n*m) time.

T runs:
    O(T*n*m*α(n) + T*n).
~~~

The graph itself takes O(n+m) including edge list and DSU. `bruteMinCut` is an independent oracle taking **O(m·2^n)** time on small inputs.

Do not report this code as O(n+m), nor cite **Karger–Stein** bounds for basic Karger. Faster improved min-cut algorithms exist but require separate structures and proofs.

## 17. Deterministic exhaustive oracle

To test the probabilistic algorithm, use an oracle returning the **certain** answer on small inputs. Every cut S|V\S duplicates the cut flipping the two sides, so fix vertex 0 in S and enumerate choices for the remaining vertices.

~~~text
S must contain vertex 0.
Each vertex 1..n−1 either enters S or not.
Exclude only the S=V case.

Number of partitions to test:
2^(n−1) − 1.
~~~

For each partition, scan all edges to count copies with endpoints on opposite sides. Taking the minimum yields the exact **global min-cut**.

This oracle uses no randomness, no DSU, and no edge contraction. In the demo, `bruteMinCut` caps n≤15 to avoid 2^n explosion; it is for testing, not as a main algorithm on large inputs.

## 18. Cut witnesses and checking both sides

The Java code returns `Cut(size, sideA, sideB)`.

A valid witness must satisfy:

- Every input vertex belongs to **exactly one side**, with none missing or duplicated.
- For n≥2, both sides are **nonempty**.
- Vertex 0 belongs to side A (by `partition`’s convention).
- Recounting original edges crossing the boundary equals `size` exactly.
- Self-loops are always same-side edges and never counted.
- Multiple parallel copies crossing the boundary are counted multiple times.

Given a valid witness, we get a definite upper bound on the true min-cut: λ(G)≤size. When repeating and obtaining multiple witnesses, keep the witness with smallest `size`.

`checkWitness` in the test suite performs these checks independently of the edge-sampling process.

## 19. Complete Java 17+ program

Save the full code below to **KargerMinimumCut.java**. Contents include:

- `Edge(u,v)`: an undirected edge copy.
- `Graph(vertices, edges)`: immutable data, validates endpoints.
- `DSU`: union by size and path compression.
- `kargerOnce`: single run selecting **uniform surviving edges** via reservoir sampling.
- `partition`: converts DSU into two sides and recounts cut over original edges.
- `repeated`: runs T trials, selects smallest, breaks ties deterministically.
- `bruteMinCut`: iterates all partitions as an oracle.
- `checkWitness` and `verify`: validates inputs, partitions, true min-cuts, and boundary cases.

**Note:** the Karger core never calls the oracle. Brute force is used solely in testing to catch bugs. `Random` uses fixed seeds so stdout and tests are reproducible on the same code version.

~~~java
import java.util.*;

public final class KargerMinimumCut {
    private KargerMinimumCut() { }

    public record Edge(int u, int v) { }

    public record Graph(int vertices, List<Edge> edges) {
        public Graph {
            if (vertices < 0 || edges == null) {
                throw new IllegalArgumentException("invalid graph");
            }
            for (Edge edge : edges) {
                if (edge == null || edge.u() < 0 || edge.u() >= vertices
                        || edge.v() < 0 || edge.v() >= vertices) {
                    throw new IllegalArgumentException("invalid endpoint");
                }
            }
            edges = List.copyOf(edges);
        }
    }

    public record Cut(int size, List<Integer> sideA, List<Integer> sideB) { }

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
            if (parent[x] != x) {
                parent[x] = find(parent[x]);
            }
            return parent[x];
        }

        void union(int a, int b) {
            int rootA = find(a), rootB = find(b);
            if (rootA == rootB) return;
            if (size[rootA] < size[rootB]) {
                int t = rootA;
                rootA = rootB;
                rootB = t;
            }
            parent[rootB] = rootA;
            size[rootA] += size[rootB];
            components--;
        }
    }

    private static Graph graph(int n, int... endpoints) {
        if (endpoints.length % 2 != 0) {
            throw new IllegalArgumentException("odd number of endpoints");
        }
        List<Edge> edges = new ArrayList<>();
        for (int i = 0; i < endpoints.length; i += 2) {
            edges.add(new Edge(endpoints[i], endpoints[i + 1]));
        }
        return new Graph(n, edges);
    }

    private static Cut partition(Graph graph, DSU dsu) {
        int n = graph.vertices();
        if (n == 0) return new Cut(0, List.of(), List.of());
        List<Integer> sideA = new ArrayList<>();
        List<Integer> sideB = new ArrayList<>();
        int rootZero = dsu.find(0);
        for (int i = 0; i < n; i++) {
            if (dsu.find(i) == rootZero) {
                sideA.add(i);
            } else {
                sideB.add(i);
            }
        }

        int crossing = 0;
        for (Edge edge : graph.edges()) {
            if ((dsu.find(edge.u()) == rootZero)
                    != (dsu.find(edge.v()) == rootZero)) {
                crossing++;
            }
        }
        return new Cut(crossing, List.copyOf(sideA), List.copyOf(sideB));
    }

    public static Cut kargerOnce(Graph graph, Random random) {
        if (graph == null || random == null) {
            throw new IllegalArgumentException("null graph or random");
        }
        DSU dsu = new DSU(graph.vertices());
        while (dsu.components > 2) {
            int selected = -1;
            int candidates = 0;
            List<Edge> edges = graph.edges();

            for (int i = 0; i < edges.size(); i++) {
                Edge edge = edges.get(i);
                if (dsu.find(edge.u()) != dsu.find(edge.v())) {
                    candidates++;
                    if (random.nextInt(candidates) == 0) {
                        selected = i;
                    }
                }
            }
            if (selected == -1) {
                // All remaining components are disconnected.
                break;
            }
            Edge picked = edges.get(selected);
            dsu.union(picked.u(), picked.v());
        }
        return partition(graph, dsu);
    }

    private static int compareIntLists(List<Integer> a, List<Integer> b) {
        int size = Math.min(a.size(), b.size());
        for (int i = 0; i < size; i++) {
            int cmp = Integer.compare(a.get(i), b.get(i));
            if (cmp != 0) return cmp;
        }
        return Integer.compare(a.size(), b.size());
    }

    public static Cut repeated(Graph graph, int trials, long seed) {
        if (graph == null || trials <= 0) {
            throw new IllegalArgumentException("graph or trials invalid");
        }
        Random random = new Random(seed);
        Cut best = null;
        for (int t = 0; t < trials; t++) {
            Cut candidate = kargerOnce(graph, random);
            if (best == null
                    || candidate.size() < best.size()
                    || (candidate.size() == best.size()
                        && compareIntLists(candidate.sideA(),
                                           best.sideA()) < 0)) {
                best = candidate;
            }
        }
        return best;
    }

    public static int bruteMinCut(Graph graph) {
        if (graph == null || graph.vertices() > 15) {
            throw new IllegalArgumentException(
                    "brute force requires at most 15 vertices");
        }
        int n = graph.vertices();
        if (n < 2) return 0;
        int best = Integer.MAX_VALUE;
        int masks = 1 << (n - 1);
        for (int mask = 0; mask < masks - 1; mask++) {
            boolean[] sideA = new boolean[n];
            sideA[0] = true;
            for (int vertex = 1; vertex < n; vertex++) {
                sideA[vertex] = (mask & (1 << (vertex - 1))) != 0;
            }
            int crossing = 0;
            for (Edge edge : graph.edges()) {
                if (sideA[edge.u()] != sideA[edge.v()]) {
                    crossing++;
                }
            }
            best = Math.min(best, crossing);
        }
        return best;
    }

    private static void checkWitness(Graph graph, Cut result) {
        int n = graph.vertices();
        boolean[] seen = new boolean[n];
        boolean[] sideA = new boolean[n];
        for (int v : result.sideA()) {
            if (v < 0 || v >= n || seen[v]) {
                throw new AssertionError("duplicate/invalid vertex in A");
            }
            seen[v] = true;
            sideA[v] = true;
        }
        for (int v : result.sideB()) {
            if (v < 0 || v >= n || seen[v]) {
                throw new AssertionError("duplicate/invalid vertex in B");
            }
            seen[v] = true;
        }
        for (boolean present : seen) {
            if (!present) throw new AssertionError("missing vertex");
        }
        if (n >= 2
                && (result.sideA().isEmpty() || result.sideB().isEmpty())) {
            throw new AssertionError("nontrivial cut must split vertices");
        }
        if (n >= 1
                && (result.sideA().isEmpty() || result.sideA().get(0) != 0)) {
            throw new AssertionError("vertex 0 must belong to A");
        }
        int crossing = 0;
        for (Edge edge : graph.edges()) {
            if (sideA[edge.u()] != sideA[edge.v()]) {
                crossing++;
            }
        }
        if (result.size() != crossing) {
            throw new AssertionError("cut weight differs from witness");
        }
    }

    private static void checkGraph(Graph graph,
                                   int trials, long seed) {
        int exact = bruteMinCut(graph);
        Cut single = kargerOnce(graph, new Random(seed));
        Cut best = repeated(graph, trials, seed + 9);
        checkWitness(graph, single);
        checkWitness(graph, best);
        if (single.size() < exact) {
            throw new AssertionError("random contraction beat true optimum");
        }
        if (best.size() != exact) {
            throw new AssertionError("repeated failed: graph=" + graph
                    + " best=" + best.size() + " oracle=" + exact);
        }
    }

    public static void verify() {
        int simpleGraphs = 0;
        for (int n = 2; n <= 5; n++) {
            List<Edge> possible = new ArrayList<>();
            for (int u = 0; u < n; u++) {
                for (int v = u + 1; v < n; v++) {
                    possible.add(new Edge(u, v));
                }
            }
            int subsets = 1 << possible.size();
            for (int mask = 0; mask < subsets; mask++) {
                List<Edge> edges = new ArrayList<>();
                for (int bit = 0; bit < possible.size(); bit++) {
                    if ((mask & (1 << bit)) != 0) {
                        edges.add(possible.get(bit));
                    }
                }
                Graph graph = new Graph(n, edges);
                checkGraph(graph, 160, 4532026L + n * 10000L + mask);
                simpleGraphs++;
            }
        }

        Random random = new Random(4532026L);
        int randomGraphs = 0;
        for (int trial = 0; trial < 1600; trial++) {
            int n = 2 + random.nextInt(5);
            int m = random.nextInt(23);
            List<Edge> edges = new ArrayList<>();
            for (int i = 0; i < m; i++) {
                int u = random.nextInt(n);
                int v = random.nextInt(n);
                edges.add(new Edge(u, v));
            }
            checkGraph(new Graph(n, edges), 256, 880000L + trial);
            randomGraphs++;
        }

        Graph triangle = graph(3, 0, 1, 1, 2, 2, 0);
        Graph parallel = graph(2, 0, 1, 0, 1, 1, 0,
                                 0, 0, 1, 1);
        Graph disconnected = graph(4, 0, 1, 2, 3);
        Graph withLoops = graph(3, 0, 0, 1, 1, 2, 2,
                                   0, 1, 1, 2);
        for (Graph graph : List.of(triangle, parallel,
                                   disconnected, withLoops,
                                   graph(0), graph(1), graph(4))) {
            checkGraph(graph, 200, 123456L);
        }
        if (repeated(parallel, 20, 11L).size() != 3
                || repeated(disconnected, 20, 11L).size() != 0) {
            throw new AssertionError("parallel/disconnected boundary");
        }

        boolean rejected = false;
        try {
            graph(3, 0, 3);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) throw new AssertionError("endpoint not validated");
        rejected = false;
        try {
            repeated(triangle, 0, 9L);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) throw new AssertionError("trial count not validated");

        System.out.println("Exhaustive simple graphs: "
                           + simpleGraphs + " PASS");
        System.out.println("Seeded multigraphs: "
                           + randomGraphs + " PASS");
        System.out.println("Cut witnesses and boundary checks: PASS");
    }

    public static void main(String[] args) {
        Graph triangle = graph(3, 0, 1, 1, 2, 2, 0);
        Graph path = graph(4, 0, 1, 1, 2, 2, 3);
        Graph parallel = graph(2, 0, 1, 0, 1, 1, 0,
                                 0, 0, 1, 1);
        Graph disconnected = graph(4, 0, 1, 2, 3);
        System.out.println("Triangle min cut: "
                + repeated(triangle, 120, 453L).size());
        System.out.println("Path min cut: "
                + repeated(path, 120, 453L).size());
        System.out.println("Parallel-edge min cut: "
                + repeated(parallel, 120, 453L).size());
        System.out.println("Disconnected min cut: "
                + repeated(disconnected, 120, 453L).size());
        System.out.println("Empty graph min cut: "
                + repeated(graph(0), 1, 453L).size());
        System.out.println("One-vertex graph min cut: "
                + repeated(graph(1), 1, 453L).size());
        verify();
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac KargerMinimumCut.java
java KargerMinimumCut
~~~

**Exact observed stdout:**

~~~text
Triangle min cut: 2
Path min cut: 1
Parallel-edge min cut: 3
Disconnected min cut: 0
Empty graph min cut: 0
One-vertex graph min cut: 0
Exhaustive simple graphs: 1098 PASS
Seeded multigraphs: 1600 PASS
Cut witnesses and boundary checks: PASS
~~~

The lines triangle=2, path=1, parallel=3, disconnected=0, empty=0, and one-vertex=0 all match analysis. Every PASS line prints after the program completes all cross-checks, throwing AssertionError on any mismatch.

## 20. Testing 1,098 simple graphs exhaustively

For an undirected simple graph with n labeled vertices, the number of possible edges is n(n−1)/2. Since each edge can be present or absent, the number of labeled graphs is:

~~~text
2^[n(n−1)/2].
~~~

The test suite iterates n=2..5:

| n | Potential edges | Number of graphs |
| ---: | ---: | ---: |
| 2 | 1 | 2 |
| 3 | 3 | 8 |
| 4 | 6 | 64 |
| 5 | 10 | 1024 |
| **Total** | | **1098** |

For each graph, the code uses `bruteMinCut` to compute the true min-cut, runs one Karger trial confirming it **never returns less than the optimum**, and then runs **160 trials** comparing the best outcome against the oracle. Both runs check witness validity.

Tested graphs include connected, disconnected, edgeless, graphs with bridges, cycles, and complete graphs. Execution showed **1,098/1,098 PASS** for the chosen seeds.

## 21. Testing 1,600 random multigraphs

The test suite with seed `Random(4532026L)` generates 1,600 graphs, each having:

~~~text
n from 2 to 6.
m from 0 to 22.

For each edge:
    u = random.nextInt(n).
    v = random.nextInt(n).
~~~

This generation **allows u=v** (self-loops) and **duplicate edges** (parallel edges). Hence it tests Karger’s most critical features rather than only simple graphs.

For each graph, the code cross-checks:

- Exact oracle over all partitions.
- Single Karger run with two-sided witness.
- **256 Karger trials** keeping the minimum.
- Checking single-run cut≥oracle and best cut equals oracle under the test seed.

Result: **1,600 multigraphs PASS**. This proves the test suite passed on these instances, not a guarantee that every random run on any arbitrary graph finds the min-cut.

## 22. Common mistakes

1. Selecting uniformly over **vertex pairs** instead of uniformly over **surviving edge copies**.
2. Collapsing parallel edges into one, breaking both cut values and edge-selection probabilities.
3. Continuing to pick self-loops after contraction, failing to shrink `components`.
4. Failing to handle running out of eligible edges on disconnected graphs.
5. Forgetting to reinitialize DSU for the next trial.
6. Keeping only the cut integer without keeping both sides as a witness.
7. Counting boundary-crossing edges on an unintentionally duplicated adjacency list.
8. Stopping before two supernodes remain on a connected graph.
9. Confusing picking a random edge with picking a random vertex and an incident edge.
10. Assuming one run always finds the global min-cut.
11. Interpreting the 2/[n(n−1)] bound as an **exact probability** rather than a lower bound.
12. Multiplying conditional probabilities wrongly when proving min-cut survival.
13. Not taking the **min** across T trials.
14. Treating a fixed seed as a probability proof or determinism.
15. Taking the average of trial cuts instead of the minimum.
16. Failing to handle n=0/1 and degenerate conventions.
17. Confusing global min-cut with s–t min-cut having fixed source/sink.
18. Applying undirected Karger directly to directed graphs without an appropriate variant and proof.
19. Applying directly to general weights without adjusting edge-selection probabilities.
20. Failing to count edge copies individually in the oracle.
21. Testing only complete graphs while ignoring bridges, paths, disconnected graphs, and multi-edges.
22. Reporting O(n+m) for a single run even though m edges are scanned per contraction.
23. Attributing Karger–Stein complexity to basic Karger.
24. Failing to verify both witness sides partition all of V.
25. Treating a contracted edge as alive even though both endpoints share a DSU root.
26. Not validating endpoints lie in [0,n).
27. Using `Random` for security when secret randomness is required.

## 23. Weights, directed min-cut, and related algorithms

For **small nonnegative integer weights**, an edge of weight w can be represented as w edge copies. Cut values and contraction probabilities then correspond to total copy counts. However, large w makes duplicating edges memory-heavy; efficient algorithms pick edges **proportional to weight** and maintain bounds per an appropriate variant.

For **directed edges**, the problem differs in how boundary-crossing edges and symmetry are defined. Do not apply undirected Karger verbatim.

If a **deterministic** solution for undirected global min-cut with nonnegative weights is needed, study **Stoer–Wagner**. If min-cut between fixed source and sink is needed, use **max-flow/min-cut**. The **Karger–Stein** family uses recursive random contractions to improve cost/success probability over repeating basic Karger.

Karger is a strong lesson in **one-sided randomization**: every result has a valid witness, and only whether it hits the optimum depends on randomness.

## 24. Practice exercises

**Exercise 1:** List all cuts of triangle K3 and verify λ=2.

**Exercise 2:** Two vertices have 5 parallel edges and 3 self-loops. What is the min-cut? Why must parallel edges not be merged?

**Exercise 3:** After contracting (0,1) in K4, list the 5 surviving edges and compute the probabilities of getting 3 or 4 on the next contraction.

**Exercise 4:** Prove reservoir sampling gives each edge probability 1/k after scanning k eligible edges.

**Exercise 5:** Trace DSU parent/size/components when contracting multiple edges in a 5-vertex graph.

**Exercise 6:** Prove each union maintains a partition of original vertices and why counting edges across the partition always yields a valid cut.

**Exercise 7:** From the minimum degree k of every supernode while a fixed min-cut is untouched, derive m_r≥rk/2.

**Exercise 8:** Simplify the product of fractions (r−2)/r from r=3 to n to obtain 2/[n(n−1)].

**Exercise 9:** Given single-run success probability p, derive how many trials suffice for failure probability at most δ.

**Exercise 10:** Draw an n=4 graph with two edges (0,1),(2,3); explain min-cut=0 and the loop exit condition.

**Exercise 11:** Implement an oracle checking 2^(n−1)−1 partitions by fixing vertex 0 on side A.

**Exercise 12:** Generate all labeled simple graphs for n=2..5 and compare the best of repeated Karger runs against the exact oracle.

**Exercise 13:** Generate multigraphs allowing loops and parallel copies; verify edge multiplicity across the partition.

**Exercise 14:** Measure DSU.find calls as n,m grow to see the cost of edge selection by full m-scan.

**Exercise 15:** Compare results and runtime of Karger, brute-force, and a deterministic algorithm on a small graph suite.

## 25. Checklist and conclusion

Before using Karger, verify the task asks for **global min-cut on an undirected graph**; store parallel edges as **separate copies**; exclude self-loops from contraction; select **uniformly among surviving edges**; reset DSU per run; stop at two supernodes or handle zero eligible edges; store both sides and **recount crossing edges**. On disconnected graphs, cut 0 is detected; for n=0/1 establish a clear convention.

One Karger run yields a valid cut never below the optimum, yet may overestimate. On connected graphs with n≥2, the probability of preserving a fixed min-cut is at least **2/[n(n−1)]**, so repeating T trials and taking the minimum drives failure probability down as **(1−p)^T**. The full-edge-scanning DSU implementation runs in **O(nm·α(n)) per run**, not the bound of optimized variants.

**Conclusion:** Karger’s algorithm combines three core ideas: **deterministic partition invariants**, **uniform random sampling over edge copies**, and **conditional probability analysis**. Verifying against an exact oracle on small graphs, including self-loops, parallel edges, and disconnected cases, turns a concise description into a reliable and analyzable Java program.
