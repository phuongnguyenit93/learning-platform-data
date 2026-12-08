# Separating Mathematical Models from Machine Storage

In algorithm design, we must distinguish **the mathematical object a problem talks about** from **how a computer represents that object**. Graphs, sets, sequences, relations, integers, intervals, and functions are abstract concepts; arrays, linked lists, hash tables, matrices, bitsets, Java objects, and files are concrete storage mechanisms.

A right model defines **what counts as a valid solution** and **the required output**. A fitting representation enables implementing the algorithm **correctly, fast, and resource-efficiently**. You can swap representations to improve performance, provided the problem's meaning remains unchanged.

## 1. Three Layers to Keep Separate

| Layer | Questions to Answer | Path-Finding Example |
| --- | --- | --- |
| **Problem specification** | What is the input? What is the output? When is an answer right? | Given an unweighted directed graph G and two vertices s and t; return the shortest path length in edges, or "unreachable." |
| **Mathematical model** | Which objects, constraints, and relations model the world to solve? | G = (V, E), where V is the vertex set and E is the set of ordered pairs (u, v); a path is a sequence of consecutive vertices satisfying the edge relation. |
| **Machine representation** | How is the data encoded and organized? | Number vertices 0..n−1; store E as an adjacency list, adjacency matrix, or edge list. |

The **algorithm** sits between the specification and the representation: it must compute what is specified on the model, yet actual time and memory depend on how data is accessed in the chosen representation.

For example, the abstract operation "get all outgoing neighbors of u" has the same meaning in both an adjacency list and an adjacency matrix. However, with an adjacency matrix, finding neighbors typically requires scanning a row of n cells; with an adjacency list, you only traverse the edges leaving u.

### Do Not Equate an Object with Its Container

- Set **S = {2, 5, 9}** has no order and contains no duplicates. A computer can store it using HashSet, TreeSet, a sorted array, or a bitset, under appropriate value-domain conditions.
- Sequence **(2, 5, 9)** has order. Sequence (9, 5, 2) is a different sequence, even though both share the same element set.
- Edge relation **E = {(0, 1), (0, 2)}** is logical information. An adjacency list can store rows in different orders while still representing the same E, if edge ordering is not part of the problem.
- A matrix of 0s and 1s is not automatically a graph: one must agree on which row/column indices map to which vertices and what 1 means.

Define **semantics** clearly first before deciding data formats.

## 2. Representation-Independent Specifications

A problem description should be clear enough for readers to solve without knowing whether Java, Python, SQL, or a particular data structure is used.

For example, specifying the problem on an unweighted directed graph:

- **Mathematical input:** G = (V, E), s ∈ V, t ∈ V.
- **Output:** d(s, t), the fewest edges on any directed path from s to t. If no path exists, return an "unreachable" state.
- **Correctness conditions:** If s = t then d(s, s) = 0. For every path from s to t of length k edges, d(s, t) ≤ k; if a path exists, at least one path achieves length d(s, t).
- **Assumptions:** Every edge has unit length; this conclusion does not directly apply to graphs with arbitrary weights.

There is no need yet to mention how many arrays are allocated, 0-based indexing, or what sentinel value marks "unreachable." Those are decisions at the representation or implementation-interface layer.

Good specifications for other problems follow the same flow: **objects → constraints → outputs → correctness criteria → assumptions**. When changing storage layout, these conditions remain intact.

## 3. Formal Relationship Between Model and Data

Suppose **M** is the set of valid objects in the mathematical model, and **R** is the set of data states a program can hold.

An **abstraction function** α maps a valid representation state r ∈ R to the mathematical object it stands for: **α(r) = m ∈ M**.

We also need a **representation invariant**, written **RI(r)**, to identify which states r are actually permissible. For example:

- For an array storing a set in ascending order, RI requires elements to be **sorted and duplicate-free**.
- For an adjacency matrix of a simple undirected graph, RI may require **A[u][v] = A[v][u]** and, if self-loops are forbidden, **A[u][u] = false**.
- For encoding vertices as array indices, RI requires every vertex appearing in edges to lie in **0..n−1**.

Two representations r₁ and r₂ are **semantically equivalent** for the model when **α(r₁) = α(r₂)**. If vertices are consistently relabeled, one may need to compare **equivalence up to relabeling** rather than demanding identical internal IDs.

If the mathematical query is **F(m, q)**, an implementation on representation r must return a result with the same meaning as **F(α(r), q)**. For queries with a unique answer, such as shortest path length, two equivalent representations must yield the same value. For "find any solution" queries, two algorithms may return **two different yet equally valid solutions**; in that case, character-by-character equality checks are insufficient to test correctness.

**Practical takeaway:** Changing only a data structure, traversal algorithm, or access method must never silently alter the feasible set, comparison rules, or result definition.

## 4. One Object, Multiple Representations

### 4.1. Set, Sequence, and Multiset

A **set** model does not store element multiplicities; a **multiset** model stores counts; a **sequence** model also carries order.

Example input [2, 2, 5]:

| Model to Express | Information to Retain | Result/Meaning |
| --- | --- | --- |
| Set {2, 5} | Each distinct value | Cardinality is 2 |
| Multiset {2×2, 5×1} | Values and multiplicities | Total elements including repeats is 3 |
| Sequence (2, 2, 5) | Position and value | First and second positions are two distinct elements |

Putting sequence [2, 2, 5] into a HashSet and getting {2, 5} is a **lossy** transformation if the problem needs positions or frequencies. Conversely, if the specification cares only about distinct values, it may be an appropriate representation.

Never assume iterating a HashSet returns elements in ascending or insertion order. If the problem requires stable ordered output, include sorting in the specification or choose a structure maintaining that order.

### 4.2. Graphs and Three Common Formats

For a directed graph **G = (V, E)**, let **n = |V|** vertices and **m = |E|** edges:

- **Edge list:** Stores each pair (u, v). Good for reading input, scanning all edges, and some batch edge-processing algorithms.
- **Adjacency list:** For each u, stores vertices v such that (u, v) ∈ E. Usually suits sparse graphs and algorithms frequently querying neighbors.
- **Adjacency matrix:** Uses n×n cells, where A[u][v] is true when edge u → v exists. Useful when checking existence of an edge frequently and n is small enough.

| Simple Representation | Storage Space | Traverse All Outgoing Edges of u | Direct Check u → v |
| --- | --- | --- | --- |
| Array-based edge list | O(m) | O(m) if scanning all | O(m) if scanning |
| Array-of-lists adjacency list | O(n + m) | O(deg⁺(u)) | O(deg⁺(u)) if linear search |
| Boolean adjacency matrix | O(n²) | O(n) to scan one row | O(1) |

The complexities above assume vertex labels are mapped to appropriate indices and standard array structures are used; alternative designs such as hash sets per adjacency row have different costs.

**Not every graph model has its meaning preserved by a boolean matrix.** If the problem is a **multigraph** (with parallel edges) or a weighted graph, boolean A[u][v] only indicates at least one edge exists and loses the remaining information. In such cases another representation is needed, such as a list of edge objects, a weight matrix paired with edge presence flags, or an edge-count structure. When using a weight matrix, **never assume weight 0 means no edge**, because a 0-weight edge can be valid.

### 4.3. Array Indices and Object Names

A problem may define vertices **V = {Ha Noi, Hue, Da Nang}** or V = {A, B, C}. To store in arrays, one can define a bijection **id: V → {0, 1, ..., n−1}**.

- In Java code, the element at index 0 is a **computer code** for a vertex, not the mathematical essence of that vertex.
- If you change id while consistently updating all edge endpoints, source, target, and related data, structural graph results remain unchanged.
- If you relabel only part of the data, the program computes on a different graph.

The same applies when mathematical formulas use 1..n indexing while Java arrays use 0..n−1. Index translation requires clear conventions and bounds checks.

### 4.4. Numbers, Intervals, and Strings

**Integers:** The mathematical integer model has unbounded magnitude. Java's int has a finite range; so does long. If counts can reach 2^n, analyze bounds and consider BigInteger. Overflow is not just a "technical detail": it can flip signs, break comparisons, and change problem answers.

**Real numbers:** Most decimal numbers cannot be represented exactly in binary double. If a specification requires exact monetary amounts in decimal units, consider integers in the smallest unit or BigDecimal with explicit rounding rules. Floating-point algorithms must also specify allowed error tolerances; one cannot infer from floating-point representation alone that two approximate values should count as equal.

**Intervals:** Closed interval **[a, b]** includes both endpoints; half-open interval **[a, b)** excludes b. For discrete integers, [2, 5] and [2, 6) contain the same integers 2, 3, 4, 5, yet they are **not equal sets over real numbers**. When converting a closed integer interval to half-open by adding 1 to the right endpoint, avoid overflow and stay within domain bounds.

**Strings:** A "character" may be a UTF-16 code unit, a Unicode code point, or a user-perceived grapheme cluster. In Java, String.length() counts **UTF-16 code units**, not always code points or visible glyphs. If a problem asks to compare, count, or slice "characters," clarify which unit is meant before choosing storage and traversal.

## 5. Java 17 Example: One Algorithm, Two Graph Representations

Consider a simple, unweighted directed graph with five vertices numbered 0..4 and edges:

**E = {(0, 1), (0, 2), (1, 3), (2, 3), (3, 4)}**.

We want the **minimum number of edges** from s to t. BFS operates through an **abstract interface** with two operations: getting the vertex count and listing outgoing neighbors of a vertex. Two storage classes implement that interface in their own way.

The standalone program below uses the exact same BFS for an adjacency list and an adjacency matrix. In this example all edge endpoints are valid and there are no parallel edges.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public class GraphModelDemo {
    interface DirectedGraph {
        int vertexCount();
        Iterable<Integer> successors(int u);
    }

    static final class AdjacencyListGraph implements DirectedGraph {
        private final List<List<Integer>> adjacency;

        AdjacencyListGraph(int n, int[][] edges) {
            adjacency = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                adjacency.add(new ArrayList<>());
            }
            for (int[] edge : edges) {
                adjacency.get(edge[0]).add(edge[1]);
            }
        }

        @Override
        public int vertexCount() {
            return adjacency.size();
        }

        @Override
        public Iterable<Integer> successors(int u) {
            return adjacency.get(u);
        }
    }

    static final class AdjacencyMatrixGraph implements DirectedGraph {
        private final boolean[][] adjacency;

        AdjacencyMatrixGraph(int n, int[][] edges) {
            adjacency = new boolean[n][n];
            for (int[] edge : edges) {
                adjacency[edge[0]][edge[1]] = true;
            }
        }

        @Override
        public int vertexCount() {
            return adjacency.length;
        }

        @Override
        public Iterable<Integer> successors(int u) {
            List<Integer> result = new ArrayList<>();
            for (int v = 0; v < adjacency.length; v++) {
                if (adjacency[u][v]) {
                    result.add(v);
                }
            }
            return result;
        }
    }

    // Returns fewest edges; -1 denotes unreachable by convention.
    static int shortestDistance(DirectedGraph graph, int source, int target) {
        int[] distance = new int[graph.vertexCount()];
        Arrays.fill(distance, -1);

        ArrayDeque<Integer> queue = new ArrayDeque<>();
        distance[source] = 0;
        queue.addLast(source);

        while (!queue.isEmpty()) {
            int u = queue.removeFirst();
            if (u == target) {
                return distance[u];
            }

            for (int v : graph.successors(u)) {
                if (distance[v] == -1) {
                    distance[v] = distance[u] + 1;
                    queue.addLast(v);
                }
            }
        }

        return -1;
    }

    public static void main(String[] args) {
        int[][] edges = {
            {0, 1}, {0, 2}, {1, 3}, {2, 3}, {3, 4}
        };

        DirectedGraph listGraph = new AdjacencyListGraph(5, edges);
        DirectedGraph matrixGraph = new AdjacencyMatrixGraph(5, edges);

        System.out.println("List 0->4: " +
                shortestDistance(listGraph, 0, 4));
        System.out.println("Matrix 0->4: " +
                shortestDistance(matrixGraph, 0, 4));
        System.out.println("List 4->0: " +
                shortestDistance(listGraph, 4, 0));
        System.out.println("Matrix 4->0: " +
                shortestDistance(matrixGraph, 4, 0));
    }
}
~~~

Save as **GraphModelDemo.java**, then run with JDK 17 or later:

~~~bash
javac GraphModelDemo.java
java GraphModelDemo
~~~

Output:

~~~text
List 0->4: 3
Matrix 0->4: 3
List 4->0: -1
Matrix 4->0: -1
~~~

**Why are the results identical?** Both objects represent the same E. BFS expands layer by layer in distance: from 0 to 1 or 2 takes one edge, to 3 takes two edges, and to 4 takes three edges. No outgoing edges leave 4 in the example, so 0 is unreachable. The representation classes differ in traversal order and operation costs, yet leave the edge set unchanged.

**Why can performance differ?** With an adjacency list, standard BFS runs in **O(n + m)** time; each vertex is enqueued at most once and each edge is scanned in its corresponding list. With the matrix class in the example, each visited vertex must scan n columns to build the neighbor list, giving a time bound of **O(n²)**. Graph storage takes O(n + m) and O(n²) respectively; BFS itself uses an extra O(n) for distances and the queue. Building a temporary list inside the matrix's successors method also allocates temporary memory.

The mathematical problem does not dictate which storage to use. Changing representations can reduce memory or speed up operations while preserving results. In production code, add input index checks, invariant enforcement, and, depending on requirements, restrict mutation of internal data structures.

## 6. Changing Representation Without Changing the Problem

A safe transition process consists of the following steps:

1. **Lock down the model:** Write down objects and relations. For example, directed or undirected graph, parallel edges allowed, negative weights allowed, distinct vertex labels?
2. **Lock down output specification:** Return one solution, all solutions, a count, an optimal value, or true/false? Is output order required?
3. **Choose storage structure:** Base it on vertex/edge counts, memory limits, query types, and update operations. If fast "is edge u → v present?" checks are needed, a matrix or adjacency hash set fits better than scanning an edge array.
4. **Define abstraction mapping and invariants:** State how a stored value represents the mathematical object; define invalid states and how they are handled.
5. **Decouple algorithm from data when useful:** Build an API around logical operations—such as successors(u), contains(x), neighbors(u), weight(u, v)—instead of having the algorithm read internal storage structures directly everywhere.
6. **Verify equivalence:** Run the same query suite on both representations of the same object and compare results per specification; also check invariants after initialization and updates.

**Example of swapping storage:** An application storing unique IDs in an ascending list might switch to a HashSet to speed up average lookups. However, if users expect ascending display order, a sorting step on output must be kept. The display requirement belongs to the interface/specification; it cannot be silently entrusted to HashSet iteration order.

## 7. Common Mistakes When Mixing the Two Layers

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using **0** to represent "no edge" in a graph allowing 0-weight edges | Collapses two distinct logical states into one code | Use a type with explicit presence state or an out-of-domain sentinel |
| Treating HashSet as a sorted sequence | Assigns ordering semantics to a set structure | Put ordering in the specification and sort when needed |
| Using a boolean array/matrix for a multigraph | Drops edge multiplicity | Use a list of edge objects or edge counts |
| Treating consecutive 0..n−1 vertices as original names | Confuses storage IDs with labels/objects | Maintain a bidirectional mapping and use it consistently |
| Using int for huge combinatorial counts | Overflow corrupts answers | Determine upper bounds; use long, BigInteger, or modulo if allowed |
| Using double for exact monetary comparisons | Binary representation rounding error | Use integer minor units or BigDecimal and rounding rules |
| Confusing [l, r] with [l, r) | Adds/drops boundary elements | State conventions explicitly, convert endpoints accurately for the domain |
| Sorting data and treating the sorted result as "the same sequence" | Changes the object if order is part of the model | Sort only if permitted by the problem or store a position mapping |
| Using BFS for shortest paths with arbitrary weights | Algorithm solves a different model | Use an algorithm matching weight properties, e.g., Dijkstra for nonnegative weights |
| Coupling algorithm code directly to file formats | Format changes force logic edits, easily introducing bugs | Separate parse/validate, model, and algorithm layers |

Another important distinction is **traversal order**. If the problem only asks for a shortest path, two representations may select two different paths of the same minimum length. If the problem asks for "the lexicographically smallest among shortest paths," selection order becomes **a specification condition** that the algorithm must enforce.

## 8. Verifying Correctness When Changing Storage

Do not compare two runs on just a single favorable example. Your test suite should cover:

- **Base cases:** Empty sets, edgeless graphs, single vertex, s = t, nonexistent paths.
- **Boundary cases:** Min/max IDs, large vertex/edge counts, zero values, negative numbers (if permitted), overflow-prone numbers.
- **Special semantics:** Directed vs. undirected; parallel edges, self-loops, 0 weights; element order and duplicates.
- **Properties to preserve:** After encoding and decoding, the object retains the same meaning; query results are independent of storage except where permitted by specification.
- **Model-preserving transformations:** Permuting input edge order does not change a simple graph problem; consistently relabeling vertices does not change distances between corresponding vertices.

For problems with a **unique answer**, direct value comparison is appropriate. For problems with **multiple valid solutions**, verify each returned solution satisfies constraints and achieves the required criterion, without forcing both algorithms to pick the exact same solution. For enumeration problems, also verify **completeness and no duplicates** under the solution-counting convention.

When testing automatically on small data, you can build a simple representation as a reference model and compare results against the optimized representation before scaling up. This is a highly effective way to catch storage-conversion bugs.

## 9. Self-Check Questions

**Question 1.** Set S = {3, 7, 9} is stored as array [9, 3, 7] and array [3, 7, 9]. Do both arrays represent the same S?  
**Answer:** Yes, **if** the specification treats the array as a set representation and each value appears once. If the model is a sequence, the two arrays are different sequences.

**Question 2.** A graph has n = 10,000 vertices but only m = 20,000 edges. Is an adjacency list or a boolean adjacency matrix typically better suited for running BFS?  
**Answer:** An adjacency list usually saves memory and enables O(n + m) BFS, whereas an adjacency matrix stores O(n²) cells and usually causes BFS to take O(n²) time.

**Question 3.** A program relabels vertex 1 to 0, 2 to 1, ... without updating the endpoints in the edge list. Is this merely a storage change?  
**Answer:** No. Parts of the data are no longer consistent; the program may now represent a different graph or an invalid state.

**Question 4.** Two BFS runs find two different shortest paths both of length 5. Is there a contradiction with correctness?  
**Answer:** No, if the problem only requires one shortest path; multiple optimal solutions may exist. If the problem specifies a tie-breaker, such as lexicographically smallest, that rule must be satisfied.

**Question 5.** A weight matrix uses 0 for "no edge," yet the problem permits 0-weight edges. Where is the flaw?  
**Answer:** The representation cannot distinguish **no edge** from **an edge existing with weight 0**. Change the encoding or add a presence flag.

## 10. Takeaways to Apply

Before writing data structures, answer five questions:

1. **What is the mathematical object?** Set, sequence, multiset, graph, relation, interval, number, or another state?
2. **What is right/wrong at the specification layer?** Which assumptions and solution conditions cannot change?
3. **What information does the representation retain, and does it lose anything?** Are duplicates, order, direction, weights, precision, and labels intact?
4. **Which invariants ensure valid data?** Can they be expressed and checked after updates?
5. **Which operations are needed for efficiency?** Indexed access, membership lookup, neighbor traversal, updates, or ordered queries?

**Core principle:** The specification decides **what the problem must answer**; the mathematical model decides **what objects and relations mean**; the machine representation decides **how we store and access them**. Changing representation is valid when it maintains invariants and preserves key model semantics while trading off time, memory, and implementation details.
