# The Role of Data Representation in Solution Design

In algorithm design, **data representation** is the way a problem's objects and relationships are translated into state that can be stored, accessed, and transformed in a program. Given the same input data, we can choose an array, set, hash table, adjacency list, matrix, intervals, bits, or other structures. Each choice makes certain operations convenient, while potentially making others slower, more memory-intensive, or harder to keep correct.

In the "algorithms map," three layers should be distinguished:
- **Problem model:** which objects exist, which relationships matter, and what result must be returned.
- **Data representation:** how state is encoded, what information is retained, and which read, update, and check operations are supported.
- **Algorithm:** the sequence of steps on that representation to return the right result.

Representation does not alter the mathematical requirements of the problem. It changes **execution cost**, which algorithms can be applied, and which conditions must be maintained for the solution to remain correct.

## 1. From Real-World Data to Algorithmic State

Suppose the input is the sequence `4, 1, 4, 7, 2` and the task is to answer "does `x` appear in the sequence?".

- If we keep an **array**, we preserve order, occurrence counts, and can traverse elements sequentially.
- If we convert to a **set**, we represent exactly the "present/absent" information; membership checks are usually faster across many queries, but original order and multiplicity are lost.
- If we **sort a copy of the array**, we can use binary search while keeping multiplicities in the copy; in exchange, we pay the sorting cost and lose the original input order in the sorted copy.

No single representation is best for every goal: if the first occurrence index is required, a set alone is insufficient; if only repeated membership checks are needed, a set may be ideal.

A good representation must simultaneously satisfy:
1. **Sufficient information:** does not discard facts needed by the output or subsequent steps.
2. **Suitable operations:** speeds up the most frequently repeated operations.
3. **Clear invariants:** state always satisfies the rules the algorithm relies upon.
4. **Acceptable cost:** includes structure construction, conversion, queries, updates, and memory.
5. **Verifiability:** easy to test on boundary data and explain why the representation accurately reflects the problem model.

## 2. Representation Determines Operation Costs

When choosing a representation, do not merely ask "which data structure should I use?", but list the actual operations: lookup by value, lookup by index, iterating neighbors, checking edges, inserting/deleting, counting occurrences, retrieving the minimum element, range queries, or merging groups.

For example, with `n` values and `q` membership queries:

| Representation | Preparation | One Query | Typical Total Time | Extra Memory |
| --- | --- | --- | --- | --- |
| Unsorted array, linear scan | `O(1)` if array already exists | `O(n)` | `O(nq)` | `O(1)` |
| `HashSet` | `O(n)` expected to build index | `O(1)` average | `O(n + q)` expected | `O(n)` |
| Sorted array + binary search | `O(n log n)` to sort | `O(log n)` | `O(n log n + q log n)` | depends on sort/copy |
| `TreeSet` | `O(n log n)` to build | `O(log n)` | `O(n log n + q log n)` | `O(n)` |

These figures assume queries only ask **whether an element exists**. They do not claim `HashSet` is always fastest: when `n` or `q` is very small, indexing overhead, memory allocation, and `Integer` boxing can outweigh the benefit. A hash table's `O(1)` complexity is **average/expected**, not a guarantee against all key-collision scenarios.

An algorithm's budget can be expressed as:

**Total time = representation conversion/build time + total cost of operations on that representation.**

With many queries, the initial build cost can be "amortized/recovered" through cheaper lookups. For a single scan, an intermediate structure may be unnecessary.

## 3. Java 17 Example: From Array to Set

The following program keeps the original array while building a `HashSet` to answer multiple queries. Both approaches answer the same question with different costs.

~~~java
import java.util.HashSet;
import java.util.Set;

public class RepresentationDemo {
    static boolean containsLinear(int[] values, int target) {
        for (int value : values) {
            if (value == target) {
                return true;
            }
        }
        return false;
    }

    public static void main(String[] args) {
        int[] values = {4, 1, 4, 7, 2};
        int[] queries = {4, 6, 2};

        Set<Integer> membership = new HashSet<>();
        for (int value : values) {
            membership.add(value);
        }

        for (int query : queries) {
            boolean fromArray = containsLinear(values, query);
            boolean fromSet = membership.contains(query);
            if (fromArray != fromSet) {
                throw new AssertionError("Inconsistent representation");
            }
            System.out.println(query + ": " + fromSet);
        }

        System.out.println("originalCount=" + values.length);
        System.out.println("distinctCount=" + membership.size());
    }
}
~~~

Save in **`RepresentationDemo.java`**, then run:

~~~bash
javac RepresentationDemo.java
java RepresentationDemo
~~~

Standard output:

~~~text
4: true
6: false
2: true
originalCount=5
distinctCount=4
~~~

**Why is it correct?** For any integer `x`, `x` is in the `HashSet` after construction if and only if at least one element of the array equals `x`. The two checks therefore return identical answers for existence queries. The value `4` appears twice in the array but once in the set; the differing counts are intentional. If the problem requires **counting occurrences**, using a `Map<Integer, Integer>` for frequencies, or keeping the array and counting, is the appropriate representation.

**Analysis:** building the set takes `O(n)` expected time and `O(n)` memory; `q` lookups take `O(q)` average time. Scanning the array takes `O(nq)` worst-case time, but only `O(1)` extra memory. This small example cross-checks results to illustrate equivalence; differential testing does not replace a correctness argument.

In Java, if keys are custom objects, `HashSet`/`HashMap` also depend on the `equals()` and `hashCode()` contract. Mutating fields used in hashing after inserting a key into the set can cause lookups to fail; immutable keys should be preferred.

## 4. Crucial Example: One Graph, Three Representations

Given a graph with `V` vertices and `E` edges. What does the algorithm need: iterating a vertex's neighbors, checking whether two vertices are directly connected, or just scanning all edges?

| Representation | Space | List Neighbors of `u` | Check Edge `(u, v)` | Well-Suited For |
| --- | --- | --- | --- | --- |
| Edge list | `O(V + E)` if vertex set stored | `O(E)` when scanning edges | `O(E)` via linear scan | Reading/writing edge lists, iterating all edges |
| Adjacency list | `O(V + E)` | `O(deg(u))` | `O(deg(u))` via linear search | Sparse graphs, BFS/DFS |
| Adjacency matrix | `O(V²)` | `O(V)` | `O(1)` | Frequent edge-existence queries, moderate vertex counts |

In an undirected graph, each edge is typically recorded in the adjacency lists of both endpoints; the degree `deg(u)` is the number of adjacent entries for `u`. For a directed graph, add only in the specified direction. With weights, adjacency entries must store both **target vertex and weight**; if parallel edges are allowed, a single Boolean cell in an adjacency matrix loses that information.

When using **BFS/DFS**:
- On an adjacency list, each vertex and adjacency entry is visited a constant number of times: **`O(V + E)`**.
- On an adjacency matrix, finding neighbors usually requires scanning all `V` columns for each vertex: **`O(V²)`**.

With `V = 100,000` and `E` roughly proportional to `V`, an adjacency list is far more feasible in memory. A matrix has `V² = 10,000,000,000` cells, before even counting element types and overhead; you cannot blindly pick a matrix just for `O(1)` edge checks. Conversely, if `V` is small and the problem asks "is there an edge `(u, v)`?" very frequently, a matrix can be simpler and faster.

**Design consequence:** an apparently identical "iterate over neighbors" idea has different costs depending on how the graph is encoded. Thus representation and algorithm must be chosen together.

## 5. Representation Also Determines Correctness

Correctness does not reside only in loops; it depends on whether the encoding preserves the semantics of the data.

### 5.1. Duplicates, Ordering, and Identity
- `Set` keeps a **set of distinct values**; `List` or arrays can retain order and multiplicity.
- A `Map` from key to a single value overwrites on duplicate keys; if one key maps to multiple results, use `Map<K, List<V>>` or an equivalent structure.
- Two objects with identical attributes may count as the same key or two distinct entities depending on requirements. Define the equality relation before using a lookup structure.

### 5.2. Missing State, Default Values, and Edge Cases
- In a weighted matrix, **`0` does not automatically mean "no edge"**, because a zero-weight edge may be valid. An explicit representation of missing edges is needed, such as a presence flag or a sentinel value proven outside the data domain.
- 0-based vs. 1-based indexing must be consistent with array sizes and vertex ID conversions.
- Closed intervals **`[l, r]`** including `r` differ from half-open intervals **`[l, r)`**. Half-open notation often simplifies computing length `r - l` and concatenating adjacent segments, but only works when the convention is applied consistently.
- Encoding counts as `int` can overflow if sums, products, or ranges are large; switch to `long` or `BigInteger` when needed and guard intermediate arithmetic.

### 5.3. Invariants After Every Operation
A sorted structure only supports correct binary search if **the sorted order remains maintained**. An undirected graph's adjacency list must update both sides when adding an edge if the invariant requires it. A frequency map must increment/decrement accurately on insertions/deletions. If an update breaks the invariant, a theoretically sound algorithm still yields wrong results.

**Verification rule:** state one sentence answering "in what aspect does the current state correspond to the original data?" and verify that aspect is preserved through construction, every update, and result readout.

## 6. Common Representation Transformations

**Sorting:** arranges a sequence in ascending/descending order to enable binary search, two pointers, or interval processing. Keep `(value, original index)` pairs if the output needs original indices.

**Indexing:** builds a `value → position` map, element set, or `key → record list` map to answer queries quickly. Indices must stay synchronized when the source data changes.

**Coordinate compression:** given many large integers with only `k` distinct values, sort the distinct values and map them to indices `0` to `k-1`. This supports counting arrays or Fenwick/segment trees over the number of distinct values rather than a huge numeric range. Ascending compression preserves comparison ordering; if original values must be recovered, keep a reverse mapping table.

**Prefix sums:** from array `a`, build `prefix` such that `prefix[0] = 0` and `prefix[i + 1] = prefix[i] + a[i]`. Then the sum of half-open range `[l, r)` is `prefix[r] - prefix[l]`. Construction is `O(n)`, each query `O(1)`, extra memory `O(n)`; updating a single element invalidates many `prefix` entries, making it unsuitable for frequent dynamic updates.

**Bitset/bitmask:** encodes Boolean flags or a small set of indices as bits for fast checks, unions, and intersections. Bit count must stay within the storage type's width, and each bit position must map clearly to an object.

**Sparse representation:** replaces a mostly-zero matrix with a list of non-zero entries or a `coordinate → value` map; saves memory when populated cells are far fewer than total cells, at the cost of less direct random lookups.

A transformation is worthwhile only when downstream operational savings outweigh conversion costs and all information needed for the output remains intact.

## 7. Process for Choosing a Representation When Solving a Problem

1. **Identify output and semantics.** Do we need existence, counts, positions, paths, range sums, or ordering? Do duplicates and input order matter?
2. **Extract data domains and constraints.** What are `n`, `V`, `E`, query count, value bounds, sparsity/density, mutability, and memory limits?
3. **List operations and frequencies.** Indexed access, key lookup, neighbor retrieval, updates, deletions, full scans—how often does each occur?
4. **Propose several pairs of representation and algorithm.** Do not pick a data structure just by familiarity. Compare options based on actual operations.
5. **Calculate total cost.** Include building structures, sorting, re-encoding, all queries/updates, and memory. Distinguish average from worst case.
6. **State invariants and conversion rules.** Specify what facts are kept, what are discarded, and conditions under which operations on the representation match the original problem.
7. **Test boundaries and benchmark when needed.** Empty data, single element, heavy duplicates, negative/`0` values, disconnected graphs, very sparse/very dense data, repeated queries, data mutations; benchmark if competing options have close theoretical costs.

### A Quick Decision Table

| Dominant Need | Candidates to Consider | Check Question |
| --- | --- | --- |
| Positional access | Array, `List` | Are frequent middle insertions/deletions needed? |
| Frequent existence checks | `HashSet`, boolean array, bitset | Is the value domain small and are keys stable? |
| Counting occurrences | `key → frequency` `Map`, counting array | Does appearance order also need to be kept? |
| Always-ordered data | Sorted array, `TreeSet`/`TreeMap` | Are there dynamic updates or duplicate values? |
| Neighbor traversal on sparse graph | Adjacency list | Are there weights, parallel edges, or direction? |
| Many edge-check queries, small `V` | Adjacency matrix | Is `O(V²)` memory acceptable? |
| Many range sums, few updates | Prefix sum | Is the boundary convention `[l, r]` or `[l, r)`? |
| State of a few Boolean flags | Bitmask/bitset | Are the bit count and mapping order clear? |

This table is a prompt for asking questions, not a rigid selection rule. For example, a boolean array is great when keys are integers in a small range, yet massively wasteful if keys are sparse across billions of values.

## 8. Common Mistakes and How to Avoid Them

- **Picking the structure first, thinking about the problem later:** start from the operations that must be fast and the constraints.
- **Confusing average case with guarantees:** `HashMap`/`HashSet` typically look up in `O(1)` average time; do not treat that as a worst-case proof.
- **Forgetting build and conversion costs:** `O(n log n)` sorting for a single query may not pay off.
- **Losing required information:** using a `Set` when duplicates must be counted, a single-value map when one key has multiple records, or dropping original indices before needing to return positions.
- **Ignoring sparsity/density:** using a `V × V` matrix for a graph with huge `V` and tiny `E` can exhaust memory.
- **Wrong representation conventions:** mixing 0-based/1-based indexing, closed/half-open intervals, undirected/directed edges, or sentinels colliding with valid values.
- **Failing to maintain structures after updates:** modifying source data while forgetting to refresh indices, prefix sums, or sorted invariants.
- **Conflating mathematical models with Java storage:** element counts, primitive vs. boxed types, `equals`/`hashCode`, and numeric type bounds all affect correctness and actual cost.

## 9. Two Self-Check Scenarios

**Scenario A.** There are 200,000 product IDs (possibly with duplicates), and we must answer 100,000 questions of "has ID `x` ever appeared?", with no need for order or frequency. Reasonable choice: keep source data if needed and build a `HashSet` of IDs for fast average lookups. If the problem changes to "how many times does ID `x` appear?", switch to a frequency map; counts cannot be inferred from a deduplicated `Set`.

**Scenario B.** A graph has 50,000 vertices and 80,000 edges, and asks for all vertices reachable from a starting vertex. Reasonable choice: adjacency list + BFS/DFS at `O(V + E)` cost; even if disconnected, it visits only the component reachable from the start vertex. An adjacency matrix would allocate `O(V²)` cells and make neighbor scanning cost `O(V)`, making it generally unsuitable under these constraints.

In both scenarios, the decisive reason is not the name of the structure, but that **the representation retains the exact required information and makes the dominant operation cheap**.

## Conclusion

Solution design can be viewed as a chain of decisions: **problem model → data representation → algorithm → correctness proof → cost analysis**. You often revisit the representation upon noticing that the algorithm requires overly expensive operations or an invariant is hard to maintain. A well-placed change in representation sometimes improves a solution far more than syntax or loop tweaks—but only when it faithfully preserves all data semantics required by the problem.
