# Choosing Appropriate Algorithms and Data Structures

## 1. Lesson Objectives

In the **Performance and Resources** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we learn how to choose algorithms and data structures based on **the operations that actually need to be performed**, rather than assuming the solution with the lowest theoretical complexity is always best.

The module aims to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. A sound engineering choice must simultaneously consider correctness, runtime, memory, testability, and the cost of future changes.

After this lesson, you will be able to:

- Analyze the dominant operations of a problem: lookup, insertion, deletion, ordered traversal, finding the maximum element, or retrieving the top `k` elements.
- Use `O(...)` notation to **compare cost growth rates**, while recognizing the limits of Big-O analysis.
- Compare `ArrayList`, `HashMap`, `HashSet`, `TreeMap`, `ArrayDeque`, and `PriorityQueue` based on required behavior.
- Design two approaches to find the **top K best-selling products** in Java 17: full sorting and a bounded-size priority queue.
- Verify results using boundary tests and differential comparisons of two implementations, then decide on appropriate performance measurement methods.

## 2. Start from Behavior, Not Data Structure Names

Suppose there are one million products and a requirement: **"Get the 10 best-selling products to display a leaderboard."** There are at least two ways to satisfy this:

1. Sort all one million products by units sold and take the first 10 rows.
2. Scan the data once, keeping only the 10 best candidates in a structure that supports evicting the worst candidate.

Both can return **the same result** if designed properly. However, processing cost and auxiliary memory can differ significantly. If the product later needs **the entire sorted list**, the first option might actually make more sense.

Before writing code, identify:

| Question | Examples of Needed Information | Why It Matters |
| --- | --- | --- |
| What operations are needed? | Membership check, lookup by key, top K, ordered traversal | Each data structure is optimized for a different set of operations. |
| How many elements are there? | Small `n`, a few thousand, or millions? | Initialization and extra structure overhead may not pay off for small `n`. |
| How many times is it repeated? | One-off ranking or thousands of lookups? | May require trading index-building work for query speed. |
| Are there ordering constraints? | Ascending, descending, stable on ties? | `HashMap` does not guarantee traversal order by rank. |
| Can there be duplicate elements? | One entry per SKU or multiple transactions with the same SKU? | Choosing `Set` or `Map` must not drop meaningful data. |
| Does the data change? | Read-only, continuously updated, multi-threaded? | Affects index maintenance cost and synchronization approach. |
| Where are resource limits? | CPU, RAM, allocation/GC, I/O, end-to-end latency | A faster algorithm may consume more memory. |

**Correctness comes first:** no matter how fast a result is, it is unacceptable if it drops duplicate records, breaks tie-breaking order, or mutates input data unexpectedly.

## 3. Reading Big-O Within Its Scope

**Big-O** describes an upper bound on cost growth relative to input size within a defined computation model. It is a useful tool for comparing scalability, not a guarantee of how many milliseconds the JVM will take.

Examples for `n` elements:

| Common Growth Rate | Intuition | Typical Example |
| --- | --- | --- |
| `O(1)` | Does not grow with `n` in the model considered | Reading an `ArrayList` element at a valid index. |
| `O(log n)` | Grows slowly when `n` multiplies | Lookup/write in a balanced search tree like `TreeMap`. |
| `O(n)` | Grows roughly linearly with elements inspected | Scanning an entire list for a condition. |
| `O(n log n)` | More costly than one scan, but typically better than comparing every pair | Comparison-based sorting. |
| `O(n²)` | Step count can grow with the square of `n` | Comparing each element against all others in nested loops. |

When we say "`HashMap` lookup is `O(1)` on average", we are assuming properties about hash codes and key distribution, not promising that **every** lookup takes constant time in all cases. With `TreeMap`, key lookup typically has an `O(log n)` bound, in exchange for keeping data ordered by key.

A responsible analysis must specify:

- **Which size is the variable?** In top-K ranking, there are both `n` (source element count) and `k` (number of elements to retrieve).
- **Which stage is being measured?** Building an index, a single query, an entire batch run, or also fetching data from the database?
- **Which case is being considered?** Average, worst case, or special pre-sorted input?
- **What is the auxiliary memory cost?** Do not count only CPU time; many small objects can increase GC pressure.

Therefore, `O(n log n)` and `O(n log k)` help formulate hypotheses about scalability; **benchmarks and real system measurements** answer which approach is faster in a specific environment.

## 4. Common Java Data Structures and Matching Needs

| Structure | Strengths | Caveats | Use When |
| --- | --- | --- | --- |
| `ArrayList<E>` | `O(1)` index access, cache-friendly sequential traversal, amortized `O(1)` append | Middle insert/remove can be `O(n)` due to shifting; linear value search is `O(n)` | Position-ordered data, mostly iteration or index access |
| `HashSet<E>` | Average `O(1)` contains/add/remove | No guaranteed iteration order; extra hash table storage; duplicates dropped | Need a unique set of values with frequent membership checks |
| `HashMap<K,V>` | Average `O(1)` lookup and update by key | No guaranteed ranking order; hash table memory; duplicate-key rules must be clear | Lookup by ID/code, mapping keys to values |
| `TreeMap<K,V>` | Maintains key order and supports range queries; `O(log n)` key operations | Typically higher structural overhead than hash tables; order determined by comparator | Need sorted key traversal or floor/ceiling range queries |
| `ArrayDeque<E>` | Amortized `O(1)` add/remove at both ends | No random index access like a list; disallows `null` | Single-threaded FIFO queue or LIFO stack |
| `PriorityQueue<E>` | `O(1)` peek at highest-priority item, `O(log n)` offer/poll | Iterating the queue does **not** yield sorted order; no fast arbitrary lookup/removal | Priority job scheduling, maintaining top K candidates |

These complexities reflect standard models for the stated operations; actual performance depends on size, element type, key distribution, and usage. `HashMap`/`HashSet` are not safe for concurrent writes across threads; if concurrency exists, explicitly consider consistency, synchronization, or suitable concurrent structures. Nor should you assume `ConcurrentHashMap` solves every multi-step transaction.

### Asking the Right Questions for Your Needs

- **Only need to know whether a code has appeared?** `HashSet` is usually better than calling `List.contains` repeatedly. However, for a very short list or a one-time check, set creation overhead may not pay off.
- **Need information by SKU?** `HashMap<String, Product>` can help; if you must retain all duplicate-SKU transactions, a single `SKU → Product` map loses data unless there is an explicit aggregation step per contract.
- **Need all keys in ascending order?** `TreeMap` can beat re-sorting keys on every traversal; if you only export once, sorting a list once may be simpler.
- **Repeatedly need the highest-priority item?** `PriorityQueue` gives the head element according to the comparator; to get **all results in order**, repeatedly `poll` or sort the selected items.

A practical rule: **choose based on the most frequent operations and data guarantees**, not by the data structure name that sounds most powerful.

## 5. Java 17 Example: Finding Top K Best-Selling Products

Suppose the system has already aggregated daily sales per product. The input is a list of records with **a single row per SKU**. If the source contains multiple transaction lines for the same SKU, they must be **aggregated first**; both algorithms below rank *records*, and do not automatically sum quantities by SKU.

Output contract:

1. `unitsSold` is a non-negative integer; `sku` is a non-blank string.
2. Return **at most `k` products**, with `k >= 0`. If `k = 0`, return an empty list; if `k` exceeds the product count, return all products.
3. Rank by `unitsSold` **descending**. On ties in units sold, rank by `sku` **ascending** for deterministic results.
4. Do not modify the input list; the returned list must be unmodifiable via the API.
5. During the call, no other thread mutates the source list; `Sale` instances are immutable values.

The **tie-breaker** is crucial: if you only compare units sold, two runs could pick different products for the `k`-th slot, especially when reading from an unordered source.

### 5.1. Defining the Value Type and Ranking Order

```java
// SaleRankings.java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.PriorityQueue;

public final class SaleRankings {
    private SaleRankings() {}

    public record Sale(String sku, long unitsSold) {
        public Sale {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() || unitsSold < 0) {
                throw new IllegalArgumentException(
                        "sku must not be blank and unitsSold must be >= 0");
            }
        }
    }

    // Best product first: more units sold, then SKU ascending.
    private static final Comparator<Sale> BEST_FIRST =
            Comparator.comparingLong(Sale::unitsSold)
                    .reversed()
                    .thenComparing(Sale::sku);

    // Worst product first: fewer units sold, then SKU descending.
    private static final Comparator<Sale> WORST_FIRST =
            BEST_FIRST.reversed();

    private static void checkParameters(List<Sale> sales, int k) {
        Objects.requireNonNull(sales, "sales");
        if (k < 0) {
            throw new IllegalArgumentException("k must not be negative");
        }
    }

    // The two methods topKFullSort and topKHeap are shown below,
    // placed inside this same SaleRankings class.
}
```

The comparator here is part of the **output semantics**: `BEST_FIRST` and `WORST_FIRST` are exact reverses of the same total order. As a result, on tied sales, both algorithms must pick the **smaller SKU** for the top K.

Example data:

| SKU | Units Sold |
| --- | ---: |
| `B` | 8 |
| `A` | 8 |
| `C` | 12 |
| `D` | 2 |

With `k = 2`, the expected result is **`C (12)`, `A (8)`**. `B` comes after `A` under the tie-breaking rule.

### 5.2. Approach A: Copy, Sort Everything, Then Take `k` Elements

The following method goes **inside** the `SaleRankings` class above:

```java
public static List<Sale> topKFullSort(List<Sale> sales, int k) {
    checkParameters(sales, k);
    if (k == 0) {
        return List.of();
    }

    List<Sale> copy = new ArrayList<>(sales);
    for (Sale sale : copy) {
        Objects.requireNonNull(sale, "sale");
    }

    copy.sort(BEST_FIRST);
    return List.copyOf(copy.subList(0, Math.min(k, copy.size())));
}
```

This implementation is straightforward:

1. Create a copy so we **do not alter the input order**.
2. Sort according to the published ranking criteria.
3. Take the required number of elements and return an unmodifiable list.

For `n` records, comparison sorting has the standard bound **`O(n log n)`**, though favorably structured inputs may run faster depending on the sort algorithm. Auxiliary memory requires **`O(n)`** for the copy, excluding temporary workspace used by the sort implementation.

**When is it suitable?** When `n` is small or moderate, the entire ordered result is needed, ranking happens infrequently, or readability is prioritized with no measurable performance issue.

### 5.3. Approach B: Keep Only `k` Candidates Using a Min-Heap

Java's `PriorityQueue` keeps the **smallest element according to the comparator** at the head. Using `WORST_FIRST`, the head is the **worst candidate currently kept**. As each new element is scanned:

- If fewer than `k` candidates have been kept, add it to the heap.
- If the heap already has `k` items and the new element is better than the worst one, remove the worst and add the new element.
- After scanning, the heap holds the top K items, but **without a guaranteed iteration order**. Extract them, sort them by `BEST_FIRST`, and return the result.

The method below also belongs inside `SaleRankings`:

```java
public static List<Sale> topKHeap(List<Sale> sales, int k) {
    checkParameters(sales, k);
    if (k == 0) {
        return List.of();
    }

    int initialCapacity = Math.max(1, Math.min(k, sales.size()));
    PriorityQueue<Sale> heap = new PriorityQueue<>(
            initialCapacity, WORST_FIRST);

    for (Sale sale : sales) {
        Objects.requireNonNull(sale, "sale");
        if (heap.size() < k) {
            heap.add(sale);
        } else if (WORST_FIRST.compare(sale, heap.peek()) > 0) {
            heap.remove(); // Drop the worst candidate.
            heap.add(sale); // Keep the better candidate.
        }
    }

    List<Sale> result = new ArrayList<>(heap);
    result.sort(BEST_FIRST);
    return List.copyOf(result);
}
```

For `n` source elements and `k` retained candidates (`1 <= k <= n`), typical cost is:

- Scanning `n` elements, where each insert or replacement can cost `O(log(k+1))`: **`O(n log(k+1))`** total.
- Sorting up to `k` results: an additional **`O(k log(k+1))`**.
- Auxiliary memory: **`O(k)`** for the heap and result list, **excluding the already-allocated source list**.

When `k` is very small compared to `n`, Approach B can substantially reduce comparisons and memory allocations compared to copying and sorting everything. When `k` approaches `n`, this advantage shrinks, and heap maintenance overhead can make it slower. When `k > n`, the heap holds at most `n` records and still sorts all of them at the end.

**Easy-to-miss detail:** the `> 0` sign in the comparison uses `WORST_FIRST`. Flipping the sign would cause the program to retain the *worse* elements. Testing multiple items with equal sales but different SKUs is essential to protect the order.

## 6. Comparing Both Options Under the Same Contract

| Criterion | Full Sort (A) | Top-K Heap (B) |
| --- | --- | --- |
| Result | Full order computed upfront, take first `k` | Keep only `k` candidates, sort final `k` |
| Typical time complexity | `O(n log n)` | `O(n log(k+1) + k log(k+1))` for `k >= 1` |
| Auxiliary memory | `O(n)` | `O(min(k,n))` |
| Case `k = 0` | Returns empty list immediately | Returns empty list immediately |
| Clarity | Fewer branches, very easy to review | Requires explaining reversed comparator and candidate replacement |
| If full ranked list is needed | Naturally suitable | No advantage from keeping only a subset |
| If source is huge, only a few rows needed | Wastes work on unreturned items | Clearer potential advantage |
| Boundary conditions | `k`, empty list, tied scores | Those cases **plus** keep/drop worst-element logic |

Complexity analysis only reflects the **in-memory ranking algorithm**. If 90% of time is spent on database queries or network transfer, optimizing the heap may not noticeably improve end-to-end latency. Conversely, if the database efficiently supports `ORDER BY units_sold DESC, sku ASC LIMIT k` with proper data and indexes, solving it at the source may beat both Java approaches; inspect query plans and real requirements.

### Large Inputs Already Materialized in a `List`

In the example, the signature accepts `List<Sale>`, meaning the **source list is already in memory**. Thus, claiming "the heap uses `O(k)` memory" only holds for **auxiliary algorithm memory**, not total application RAM usage.

If you need to read millions of rows without holding them all, you can switch the input to a record-by-record source such as `Iterator<Sale>` or a stream with a clear lifecycle contract. The heap can then process items sequentially with memory scaling with `k`, provided you manage:

- Reading from the database or file in batches and closing resources properly.
- Stopping and reporting errors appropriately if the data source is interrupted.
- Avoiding mutating data mid-scan if that breaks snapshot consistency.
- Preserving or reconstructing source context to investigate anomalous rankings.

**Memory optimization must never silently trade away data correctness or resource lifecycles.**

## 7. Test Before Benchmarking

Before evaluating which option is faster, verify that both **solve the exact same problem**. Otherwise, a buggy implementation may run faster simply because it skips work.

JUnit 5 example; assume both methods live in the same `SaleRankings` class:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import org.junit.jupiter.api.Test;

class SaleRankingsTest {
    @Test
    void usesDescendingSalesThenAscendingSkuAtTies() {
        var sales = List.of(
                new SaleRankings.Sale("B", 8),
                new SaleRankings.Sale("A", 8),
                new SaleRankings.Sale("C", 12),
                new SaleRankings.Sale("D", 2));
        var expected = List.of(
                new SaleRankings.Sale("C", 12),
                new SaleRankings.Sale("A", 8));

        assertEquals(expected, SaleRankings.topKFullSort(sales, 2));
        assertEquals(expected, SaleRankings.topKHeap(sales, 2));
        assertEquals("B", sales.get(0).sku()); // Source order is not mutated.
    }

    @Test
    void handlesEmptyResultsAndKGreaterThanInput() {
        var sales = List.of(
                new SaleRankings.Sale("C", 4),
                new SaleRankings.Sale("A", 6));
        var all = List.of(
                new SaleRankings.Sale("A", 6),
                new SaleRankings.Sale("C", 4));

        assertEquals(List.of(), SaleRankings.topKFullSort(sales, 0));
        assertEquals(List.of(), SaleRankings.topKHeap(sales, 0));
        assertEquals(all, SaleRankings.topKFullSort(sales, 9));
        assertEquals(all, SaleRankings.topKHeap(sales, 9));
        assertEquals(List.of(), SaleRankings.topKHeap(List.of(), 3));
        assertThrows(IllegalArgumentException.class,
                () -> SaleRankings.topKHeap(sales, -1));
    }

    @Test
    void heapMatchesSortingOnRepeatableGeneratedSamples() {
        Random random = new Random(20261116L);
        List<SaleRankings.Sale> sales = new ArrayList<>();
        for (int i = 0; i < 2_000; i++) {
            // Distinct SKUs; sales frequently tie to exercise tie-breaker.
            sales.add(new SaleRankings.Sale(
                    "SKU-" + i, random.nextInt(100)));
        }

        for (int k : new int[]{0, 1, 10, 100, 2_000, 2_500}) {
            assertEquals(
                    SaleRankings.topKFullSort(sales, k),
                    SaleRankings.topKHeap(sales, k),
                    "Mismatch at k=" + k);
        }
    }
}
```

**Explanation of test reliability:**

- The first test has **independent expectations** derived from the sorting policy, specifically guarding the SKU selection rule on tied sales.
- The second test verifies `k = 0`, `k > n`, empty lists, and `k < 0`.
- The last test is **differential testing** between the two implementations on a repeatable sample produced with a fixed seed. It catches many discrepancies that a few example tests might miss, though if **both share a buggy comparator**, they can still agree on the wrong answer. Therefore, tests with independent expectations remain essential.

You should also add cases such as a single-element input, all sales tied, zero sales, very large quantities, and unmodifiable source lists. If inputs can contain duplicate SKUs, add tests for the **aggregation step** per contract rather than silently expecting the ranking method to sum rows itself.

Do not assert exact nanosecond timings in unit tests. Execution times depend on the JVM, data, OS, and machine load; such tests are prone to flakiness.

## 8. Measuring Performance Without Fooling Yourself

Once correctness is verified, compare alternatives on representative data and clearly define the **winning criteria**.

### 8.1. Choose Metrics Based on Need

| Goal | Appropriate Metric |
| --- | --- |
| Return a top-10 table quickly | Per-call latency, percentiles under appropriate load |
| Continuously process large lists | Throughput or total batch completion time |
| Reduce memory pressure | Peak memory, bytes allocated, GC activity |
| Optimize infrastructure cost | CPU, RAM, machine time, and I/O across the entire flow |

The same algorithm will not win across every metric. For example, the heap approach may allocate less for small `k`, yet for a list of a few dozen rows, full sorting can be faster and simpler.

### 8.2. Designing Meaningful Benchmarks

1. **Create representative inputs:** test small, medium, and large `n`; `k = 1`, `k = 10`, `k` near `n`; uniform sales, many ties, and already-sorted inputs.
2. **Define the measurement scope:** include copying the list, initializing the heap, and sorting results; do not measure only selection while omitting real setup cost.
3. **Keep conditions identical:** same JDK version, JVM flags, hardware, dataset, and input generation. Minimize unrelated work inside the measured region.
4. **Account for JVM behavior:** warm-up, JIT, allocation, GC, and dead-code elimination can skew results in naive hand-written benchmarks.
5. **Use appropriate tools:** for Java microbenchmarks, **JMH** handles warm-up, forking, data setup, and result consumption; profilers locate bottlenecks before optimizing.
6. **Repeat and analyze variance:** do not decide based on a single run or tiny differences within noise.
7. **Verify end-to-end:** if the system spends most of its time in the database or network, Java-level optimization only matters if it improves the metrics users care about.

Do not rig `topKHeap` to "win" using huge inputs and `k = 1` if the real product usually needs the whole list; nor use `n = 10` to dismiss heap benefits for million-record workloads.

## 9. Trade-Offs Beyond Big-O

### 9.1. Memory, Boxing, and GC

A `HashMap<String, Long>` can be convenient for lookups, but it adds objects, references, hash tables, and potential `Long` boxing overhead. A `long[]` array stores contiguous primitives and typically saves memory for index-based math, yet lacks built-in SKU key mapping or the map's flexibility.

Choose types and structures according to **actual access patterns**. Do not rewrite everything into primitive arrays merely assuming "arrays are always faster" if doing so obscures business logic, complicates key lookups, or fails to address a measured bottleneck.

### 9.2. Ordered Data, Stability, and Repeatability

Ranking results may feed pagination, caches, or comparisons across runs. If multiple products share the same sales count and the system defines no secondary order, rankings can shift unpredictably, breaking pagination or causing flaky tests.

Adding ascending `sku` as a tie-breaker in the example is not just cosmetic: it is an **output contract decision**. If SKUs carry different comparison semantics (e.g., numeric ID order instead of string order), the comparator must reflect that requirement.

### 9.3. Modifiability and Maintenance Ownership

A solution with lower theoretical complexity that relies on multiple intermediate structures, obscure comparators, and scattered state updates can be harder to modify than a simpler approach. Before adding an index or cache, consider:

- Who builds, refreshes, and releases the data structure?
- Does mutating source data invalidate the old index?
- Is there a risk of two sources of truth for the same information?
- Are there tests protecting duplicate-key, ordering, and concurrency rules?
- Does the measured benefit justify the maintenance cost?

An appropriate data structure should be **placed behind a clear responsibility boundary**, rather than introduced simply because a snippet looks faster.

## 10. Common Mistakes

**"`HashMap` is always faster than `ArrayList`."** For a single scan of a short list, creating the map can cost more than it saves. Consider lookup count, size, and memory.

**"`O(1)` means an operation takes constant time in all cases."** Big-O relies on a model and assumptions. Hashing, collisions, allocations, and machine load can all have significant impact.

**"`PriorityQueue` returns all elements in priority order when using `for-each`."** False. A heap guarantees the head has highest priority per the comparator; iterator order is not sorted order.

**"Using a set to deduplicate never loses information."** Only true if duplicates carry no meaning. For transactions sharing an SKU, you must aggregate or keep all records according to the contract.

**"Better time complexity means better overall."** You may be trading CPU for RAM, raising GC overhead, losing order, hurting testability, or introducing complex refresh logic.

**"Green benchmarks are enough."** A fast implementation with the wrong tie-breaker or one that mutates inputs violates the contract. Verify behavior before comparing performance.

**"Optimize whenever you see a loop."** A loop is not necessarily a bottleneck. Use profilers and end-to-end metrics to locate where investment actually pays off.

**"A benchmark on a developer machine represents all environments."** Results depend on JDK, CPU, GC, data, and configuration; measure under conditions representative of the decision being made.

## 11. Checklist for Choosing Algorithms and Data Structures

Before submitting an approach for code review, ask yourself:

1. **What is the output contract?** Which ordering, duplicates, edge cases, or error conditions must hold?
2. **What is the primary operation?** Key lookup, sequential scan, insert/delete, peak priority extraction, or top K only?
3. **Are data scale and distribution representative?** How many elements, how many queries, and how many ties on keys/scores?
4. **Which variables drive time and memory analysis?** Are setup, copying, updates, and result processing included?
5. **Does the structure have lifecycle constraints?** Where are indexes, caches, heaps, or streams built and released?
6. **Can inputs mutate or be accessed by multiple threads?** Who manages consistency and race conditions?
7. **Is there evidence of correctness?** Boundary tests, differential tests, and verified data source assumptions?
8. **Has the real bottleneck been measured?** Are there reliable benchmarks/profilers and end-to-end signals?
9. **Is the solution still understandable and modifiable?** Can someone else explain the comparator, selection logic, and data synchronization rules?

If the problem is simple and has no performance issue, a **clear, correct, and easily testable solution** is usually the best starting point. When requirements or metrics show optimization is needed, switch data structures deliberately and guard output semantics with tests.

## 12. Self-Check

**Question 1.** A list has 50 SKUs and you only need to check whether one SKU exists a single time. Should you always build a `HashSet` before searching? Why or why not?

**Question 2.** With one million products and `k = 10`, what is the theoretical cost of the top-K heap compared to full sorting? Why is that number insufficient to conclude Approach B is guaranteed to be faster?

**Question 3.** In the `SaleRankings` example, if two SKUs tie in sales right at the top-K cutoff, what criterion decides the winner? What could happen if that criterion is omitted?

**Question 4.** Why should you not use `PriorityQueue` and return `new ArrayList<>(heap)` directly for an API promising a sorted result?

**Question 5.** If `List<Sale>` contains two records with the same SKU but different quantities, why does switching from sort to heap fail to solve ranking **by product**?

**Question 6.** When differential tests between two algorithms are green, what other evidence of correctness is still needed?

**Hints:** (1) Not necessarily; scanning directly can be simpler with lower overhead. (2) Full sort is roughly `O(n log n)` with `O(n)` auxiliary memory; heap is roughly `O(n log(k+1) + k log(k+1))` with `O(k)` auxiliary memory, but JVM, data, I/O costs, and the real system still matter. (3) Ascending SKU; without a tie-breaker, results become non-deterministic and can shift pagination. (4) The heap iterator does not guarantee fully sorted order. (5) Both rank **records**; sales must be aggregated by SKU first. (6) Independent expectations from the contract, boundary tests, and verified source-data rules are still needed.

## 13. Key Takeaways

**The right algorithm and data structure serve the right operations, the right scale, and the right data contract.** Big-O helps predict cost trends, but it is not enough to determine real wall-clock time, memory, or reliability. Start with business rules and resource constraints, choose an understandable approach, verify behavior on edge cases, and only optimize using measured evidence. A sound choice keeps source code **efficient enough, reliable, and still easy to change as requirements evolve**.
