# Choosing Online Processing or Offline Query Reordering

## 1. The problem: do questions arrive one by one or are all known up front?

In **query algorithm design**, there are two very different ways to organize processing:

- **Online:** when a query arrives, the algorithm must process it and may need to return the result **immediately**, before knowing the next query. Subsequent queries may also depend on previous answers.
- **Offline:** all queries in a **batch** are known up front. The algorithm can **reorder the processing sequence**, group queries, scan the data once, or perform batch preprocessing, as long as the results are returned for the **exact original queries**.

The difference is not whether there is an Internet connection. "Online" and "offline" here refer to **when the queries are known and whether you have permission to change the processing order**, not network connectivity.

### An easy-to-visualize example

Given a fixed array:

~~~text
a = [1, 2, 1, 3, 2, 1]
~~~

There are queries counting the number of **distinct values** in the closed range [L,R]:

~~~text
Query 0: [3,5] -> 3  (3,2,1)
Query 1: [0,2] -> 2  (1,2,1)
Query 2: [0,5] -> 3
Query 3: [2,2] -> 1
Query 4: [1,4] -> 3  (2,1,3,2)
~~~

If all queries are known up front, we can **sort by increasing R** to scan the array from left to right once. Then we place the answers at the original query indices:

~~~text
answer[0..4] = [3,2,3,1,3]
~~~

If the second query is only generated after the user views the answer to the first query, we **do not know the entire batch from the start**, so we cannot simply apply this exact offline workflow.

### Lesson objectives

Understand how to determine the **enabling conditions** for offline processing, choose data structures for online processing, preserve result ordering, and analyze trade-offs in time, memory, and latency. The main examples are:

1. **Online:** updating an element and querying a range sum using a **Fenwick Tree**.
2. **Offline:** counting distinct elements in a range of a **static array**, processing queries by right endpoint R using **last occurrence + Fenwick Tree**.

The two examples intentionally have **different requirements**: the first example has updates and requires immediate answers, while the second example uses a batch of queries on an immutable array. Do not take the second offline algorithm and assume it automatically supports every kind of update.

## 2. Online: the answer must be ready before the next query

Imagine a system maintaining an array of scores and receiving a sequence of operations:

~~~text
SUM(0,5)
SET(2,5)
SUM(1,3)
SET(0,4)
SUM(0,2)
~~~

Each `SUM` must see every update **that occurred before it** and must not see future updates. The operation order is part of the problem semantics.

With the initial array `[1,2,1,3,2,1]`:

~~~text
SUM(0,5) = 10
SET(2,5)    -> [1,2,5,3,2,1]
SUM(1,3) = 10
SET(0,4)    -> [4,2,5,3,2,1]
SUM(0,2) = 11
~~~

You cannot arbitrarily move `SET(2,5)` before `SUM(0,5)` and still expect to get 10. Doing so changes the **data state seen by the query**.

### Adaptive queries

An even stricter form of online: a new query is generated from the previous result.

~~~text
answer1 = query(2,7)
L2 = answer1 % n
answer2 = query(L2, n-1)
~~~

Before knowing `answer1`, `L2` cannot be determined. Therefore, the full set of queries cannot be available upfront for sorting.

Contest problems sometimes use an XOR mechanism with the previous answer:

~~~text
L = inputL XOR lastAnswer
R = inputR XOR lastAnswer
~~~

In that case, even though the entire **encoded input stream** has been read into memory, the actual queries still depend on previous results and must be processed in order. Simply seeing the entire input file does not make it a valid offline batch.

### Online does not mean no preprocessing

Online processing can still build a structure from the initial data: prefix sums, Fenwick Tree, segment tree, sparse table, or persistent structures. The condition is that **you do not need to know future queries** to build the structure, and each answer must be available at the time it is requested.

## 3. Offline: allowed to change processing order, not allowed to change query meaning

Suppose all q queries `(L_i,R_i)` are known up front and ask about the same **fixed** array. Then we can:

1. Tag each query with its **original ID**.
2. Sort the queries by a useful key (e.g., R, L, value threshold, segment size).
3. Carry a data state from one query to the next economically.
4. Write `answer[id] = result`.
5. Output `answer[0],answer[1],...,answer[q-1]` in the original order.

Example:

~~~text
Original order:
 id0:[3,5]  id1:[0,2]  id2:[0,5]  id3:[2,2]  id4:[1,4]

Order by R:
 id1:[0,2]  id3:[2,2]  id4:[1,4]  id0:[3,5]  id2:[0,5]
~~~

Note that **only the computation order changes**. We must not alter `L_i,R_i`, modify the original array, or make one query's result depend incorrectly on another query.

### Answers by ID differ from processing order

A very common mistake:

~~~text
for query in sortedQueries:
    print(compute(query)) // wrong answer order
~~~

In the example, printing immediately during processing will output:

~~~text
2, 1, 3, 3, 3
~~~

whereas the required answers in the original order are:

~~~text
3, 2, 3, 1, 3
~~~

**Always attach an ID** if results must match the input order.

### Offline is only valid when operations are independent enough to reorder

If queries only read **the same snapshot of the data**, computation order does not affect values. If there are updates, temporal queries, or mutual dependencies, timestamps must be preserved; there are offline algorithms that support updates, but they must incorporate **time** into the model rather than sorting arbitrarily.

## 4. Checklist for choosing online or offline

Before choosing an algorithm, answer these questions:

| Question | Favors online | Favors offline |
| --- | --- | --- |
| Does the next query depend on the current answer? | Yes | No |
| Must each question be answered immediately? | Yes | Can wait to process the entire batch |
| Are all queries known up front? | No | Yes |
| Does data change between queries? | Needs an updatable structure | Needs timestamp handling / specialized algorithm |
| Is changing computation order allowed? | Usually no | Yes, if semantics are preserved |
| Is Q very large and sorting enables a one-way sweep? | Might still be online | Offline is often attractive |
| Is memory to store q queries limited? | Can stream | Must account for O(q) memory |
| Is per-query latency a hard requirement? | Prefer online | Batching may not fit |
| Only need a single final output dump? | Can be online, not required | Easy to leverage offline |
| Can later parts be processed based on earlier parts? | Must preserve dependencies | Must not invert dependencies |

### A pragmatic rule

**Do not choose offline just because you see many queries.** First, prove that reordering does not change the result set. Then compare the total cost of both approaches.

If all queries are range sums on a **static** array, an O(n) prefix sum built once and answering each query in O(1) can be **faster and simpler** than storing and sorting q queries offline.

If point updates are interleaved with range sums, an online Fenwick or Segment Tree is usually more natural.

If the queries ask for the **number of distinct values in a range** and the array does not change, sorting by R together with Fenwick/last occurrence is a very effective offline approach.

## 5. Online range sums: prefix sums and Fenwick Tree

### Static array case

Define the prefix sum:

~~~text
prefix[0] = 0
prefix[i+1] = prefix[i] + a[i]

sumInclusive(L,R) = prefix[R+1] - prefix[L]
~~~

Building the prefix takes O(n), each range sum query takes O(1), and it uses O(n) memory. If there are no updates, this is a very strong baseline.

### When SET(index,value) updates exist

A `SET` command changes many prefixes from `index+1` onward. Updating the entire prefix array directly can take O(n) per update. We can use:

- **Fenwick Tree (Binary Indexed Tree):** O(log n) point update, O(log n) prefix sum, O(log n) range sum.
- **Segment Tree:** O(log n) range sum and point update, easily extensible to other associative merges/lazy propagation variants, at higher implementation/memory cost.
- **Sqrt decomposition:** block balancing in some problems, typically O(√n) per operation when designed appropriately.

Example online operation sequence:

~~~text
a = [1,2,1,3,2,1]

SUM(0,5) -> 10
SET(2,5)
SUM(1,3) -> 10
SET(0,4)
SUM(0,2) -> 11
SUM(0,5) -> 17
SUM(4,5) -> 3
~~~

A Fenwick Tree only maintains group sums that are updated when an element changes. It does not need to know where the next `SUM` will query.

## 6. Fenwick Tree: how to update and query sums

In a 1-indexed Fenwick Tree, define:

~~~text
lowbit(i) = i & (-i)
~~~

`bit[i]` stores the sum of the range:

~~~text
[i-lowbit(i)+1, i]  (in 1-based indexing)
~~~

Examples:

~~~text
bit[1] -> a[1]
bit[2] -> a[1]+a[2]
bit[3] -> a[3]
bit[4] -> a[1]+a[2]+a[3]+a[4]
~~~

Here `a[1]` in the Fenwick example is a 1-based element, different from `a[0]` in a Java array. In the Java code, external data uses 0-based indexing, and Fenwick internally adds 1 to the index.

### Point increment update

To increase `a[index]` by `delta`:

~~~text
i = index + 1
while i <= n:
    bit[i] += delta
    i += lowbit(i)
~~~

Because each step moves up to a larger cumulative parent node, O(log n) nodes are updated.

### Prefix sum

To compute the sum of `[0,endExclusive)`:

~~~text
i = endExclusive
sum = 0

while i > 0:
    sum += bit[i]
    i -= lowbit(i)

return sum
~~~

Therefore:

~~~text
sumInclusive(L,R)
    = prefixExclusive(R+1)
    - prefixExclusive(L)
~~~

**R is inclusive**, so `R+1` must be passed to `prefixExclusive`.

### SET instead of ADD

If the API is `SET(index,newValue)`, we must know the current value to compute:

~~~text
delta = newValue - oldValue
~~~

Then the Fenwick Tree is updated by `delta` and the new value is stored in the array. If you only add `newValue` into the Fenwick Tree without subtracting `oldValue`, you have implemented **ADD** rather than **SET**.

### Computing with negative values

Fenwick summation still works with negative numbers. However, if you use a Fenwick Tree to find a prefix position by threshold via binary lifting, prefix monotonicity is usually required, such as nonnegative frequencies. Do not assume every "find index by prefix" algorithm remains valid when values can be negative.

### `long` for sums

Even if every element is an `int`, the sum of many elements can exceed `Integer.MAX_VALUE`. The Java demo stores the Fenwick Tree in `long`, computing `delta` by casting to `(long)` before subtracting to avoid overflow.

## 7. Offline distinct element counting: exact formulation

Given a **static array** of n integers `a[0..n−1]` and q queries:

~~~text
distinct(L,R)
= number of distinct values appearing
  in a[L], a[L+1],...,a[R]
~~~

Indices are **0-based**, the range is **closed** `[L,R]`, subject to:

~~~text
0 <= L <= R < n
~~~

A simple approach scans each range, inserts into a `HashSet`, and returns its size. Total time is O(Σ(R−L+1)) expected under hashing; worst case can be roughly O(nq).

If queries are known up front, we can sort by R and use a Fenwick Tree to answer in:

~~~text
O(n log n + q log n + q log q)  (expected hash operations)
~~~

with O(n+q) memory.

### Idea: avoid storing frequencies of every value for every range

Instead of recomputing the distinct set for each query, we sweep the prefix `[0..R]` and mark **at most one position** for each value that has appeared: its **last occurrence not exceeding R**.

When the sweep reaches R, mark:

~~~text
mark[i] = 1
    iff i is the last occurrence of a[i]
        in a[0..R]
mark[i] = 0 otherwise
~~~

Thus, the sum `mark[L..R]` equals the number of distinct values in `[L,R]`.

### Why process in increasing R order?

When R increases by one, we only add the new value `a[R]`, and possibly unmark the previous occurrence of that exact value. This is a state that can be updated **incrementally**, without reinitializing from scratch for each query.

To avoid sweeping R from 0 to n−1 for each query, we **sort the entire batch by R** and maintain a sweeping pointer.

## 8. The "last occurrence" invariant and operations

Maintain:

~~~text
lastSeen[value] = most recent occurrence index
                  in the scanned prefix
~~~

and a Fenwick Tree over a 0/1 marker array.

When scanning position R:

~~~text
value = a[R]

if value was seen before:
    old = lastSeen[value]
    fenwick.add(old, -1)    // remove old mark

fenwick.add(R, +1)         // mark latest occurrence
lastSeen[value] = R
~~~

After the update, every value that has appeared in `[0,R]` has **exactly one position marked 1**: its last occurrence. Every other position has mark 0.

When answering query `(L,R)` right when the sweep reaches R:

~~~text
answer = fenwick.sumInclusive(L,R)
~~~

### Proof that each value is counted exactly once

Consider any value x.

- If x **does not appear** in `[L,R]`, then `lastSeen[x]` in prefix `[0,R]` either does not exist or lies **before L**. There is no mark of 1 for x in `[L,R]`.
- If x **appears** in `[L,R]`, the last occurrence of x in prefix `[0,R]` must lie within `[L,R]`. The Fenwick Tree has exactly one mark of 1 for x at that position.

Hence each distinct value in the range contributes exactly 1 to the sum, and values outside the range contribute 0. The Fenwick sum returns the exact distinct count.

### Important notes

- You can use `HashMap<Integer,Integer>` for `lastSeen`; negative values, 0, or extreme integers are all valid.
- If the value domain is small, you can use an array for `lastSeen` initialized with sentinel −1; indices must be mapped properly with enough memory.
- **Coordinate compression** replaces integer values with IDs `0..d−1`, enabling frequency/`lastSeen` arrays; this adds sorting and mapping overhead.
- If `a[R]` previously appeared at index 0, `old=0` is a **valid** index; do not confuse it with "unseen".
- The update must **remove the old mark and then add the new mark**, never just add +1, which would double-count repeated occurrences of the same value.

## 9. Full simulation on a six-element array

Given:

~~~text
a = [1,2,1,3,2,1]
~~~

We sweep R from 0 to 5. Let `active` denote the indices currently marked 1 in the Fenwick Tree:

| R after processing | a[R] | Old mark removed | Active positions | Values at active |
| ---: | ---: | ---: | --- | --- |
| 0 | 1 | None | {0} | {1} |
| 1 | 2 | None | {0,1} | {1,2} |
| 2 | 1 | 0 | {1,2} | {2,1} |
| 3 | 3 | None | {1,2,3} | {2,1,3} |
| 4 | 2 | 1 | {2,3,4} | {1,3,2} |
| 5 | 1 | 2 | {3,4,5} | {3,2,1} |

Original queries (must not be sorted in output):

~~~text
id0 [3,5] -> 3
id1 [0,2] -> 2
id2 [0,5] -> 3
id3 [2,2] -> 1
id4 [1,4] -> 3
~~~

Processor sorted by R:

~~~text
R=2: id1 [0,2], id3 [2,2]
R=4: id4 [1,4]
R=5: id0 [3,5], id2 [0,5]
~~~

At R=2, active is {1,2}, so:

~~~text
distinct(0,2) = 2
distinct(2,2) = 1
~~~

At R=4, active is {2,3,4}, so `distinct(1,4)=3`. At R=5, active is {3,4,5}, so `distinct(3,5)=3` and `distinct(0,5)=3`.

Recorded by ID:

~~~text
answer[0] = 3
answer[1] = 2
answer[2] = 3
answer[3] = 1
answer[4] = 3

Result = [3,2,3,1,3]
~~~

### Why is no information lost when unmarking index 0?

At R=2, value 1 has appeared at 0 and 2. The mark at 0 is removed because **index 2 represents value 1** for every range ending at R=2. If a range contains 0 but **not** 2, such as [0,0], it must have already been processed at **R=0**, not R=2. That is precisely why offline processing by increasing R preserves results.

## 10. Correctness proof of the offline algorithm

We prove this with exact integer arithmetic in the Fenwick Tree.

**Invariant after processing index R:** for each value x present in prefix `[0,R]`, the Fenwick Tree has exactly one mark 1 at `lastSeen[x]`; all other indices with that value have mark 0.

**Base case R=0:** no index is marked yet. Processing `a[0]` via `add(0,+1)`, `lastSeen[a[0]]=0`. The invariant holds.

**Inductive step:** assume it holds after R−1. At R, let `x=a[R]`:

- If x has not appeared yet, add a mark 1 at R; all older values keep their last representative.
- If x has appeared before, remove the old mark 1 at `lastSeen[x]` and add a mark 1 at R. Value x continues to have exactly one representative, and it is the newest index. Other values are unchanged.

The invariant holds after R.

**Query correctness:** for query `[L,R]`, each value x appearing in the range is counted once by the mark 1 at the last occurrence of x in `[0,R]`, which lies in `[L,R]`. Values not appearing in the range have no marks in the range. The Fenwick Tree sums these marks and therefore returns the exact distinct count.

**Output order:** sorting only determines processing time; values are stored in `answer[query.originalIndex]`, so output order is unchanged. Hence the entire algorithm is correct for every static array and valid query batch.

### Where not to overgeneralize

The proof above relies on **one snapshot of the array**. If an update changes `a[i]` between two queries, the invariant "lastSeen of values in the scanned prefix" may no longer reflect the state at the query's time. Do not directly apply the same single-pass sweep to an operation sequence containing updates.

## 11. Query sorting, indexing, and memory

An offline query structure typically needs:

~~~text
Query {
    left
    right
    originalIndex
}
~~~

We sort by:

~~~text
(right ASC, originalIndex ASC)
~~~

`originalIndex` is used to place the answer at the right slot; tie-breaking by ID makes processing order deterministic when two queries share the same R. Correctness **does not depend** on whether the sort is stable or unstable as long as each query retains its ID.

### Conventions to standardize

- **0-based or 1-based?** The Java demo takes 0-based indices, with both L and R inclusive.
- **Closed or half-open?** The demo uses `[L,R]`, so Fenwick computes `prefix(R+1)-prefix(L)`.
- **Are empty queries valid?** The demo **does not support queries with L>R**; reject them before sorting.
- **Empty array?** There can be **0 queries**, returning an empty answer array. There is no valid nonempty range when n=0.
- **L or R out of bounds?** Reject immediately; do not silently clamp bounds.
- **Duplicate queries?** Valid; the corresponding IDs still receive the same answer.
- **Negative / duplicate / extreme int values?** `HashMap` supports them as normal keys.

### Should we sort the value array `a` itself?

**No.** We only sort the query list by R, never the array. Sorting `a` changes positional ranges and the questions being asked. This is one of the most serious mistakes when learning offline queries.

### Store all answers first, then output in input order

When sequential output is required, the algorithm should return `int[] answer` of size q. If q is very large and memory is tight, batching or streaming solutions may be needed; however, **do not** split into batches arbitrarily when the strategy requires knowing all queries to optimize ordering.

## 12. Complexity analysis and key trade-offs

Let n be the number of array elements, q the number of queries, and d the number of distinct values.

### Online point update + range sum with Fenwick

| Operation | Time | Notes |
| --- | ---: | --- |
| Initialize with n `add` calls | O(n log n) | Can build Fenwick in O(n) via a linear build |
| SET one element | O(log n) | Uses delta new−old |
| Range SUM | O(log n) | Two prefix sums |
| Memory | O(n) | Original array + Fenwick |

Answers are returned immediately after each operation. Total runtime depends on the number of updates and queries, with no cost to sort q queries.

### Offline distinct by R + Fenwick

| Task | Time | Memory |
| --- | ---: | --- |
| Tag q queries with ID | O(q) | O(q) |
| Sort queries by R | O(q log q) | Depends on sort implementation; possibly O(q) buffer |
| Scan n positions | O(n) outer loop work | O(n) Fenwick |
| Unmark/mark each position | O(log n) | `lastSeen` O(d) |
| Range sum per query | O(log n) | `answer` O(q) |
| Expected total with HashMap | O(q log q+(n+q)log n) | O(n+q+d) |

Using `HashMap<Integer,Integer>` means `lastSeen` map operations take **expected** O(1) time under appropriate hashing assumptions. If deterministic worst-case bounds are needed for all inputs, you can **coordinate-compress** values beforehand and use a `lastSeen` array; this adds about O(n log n) for sorting/mapping.

### When should you avoid offline?

If q is very small, sorting and auxiliary structure overhead may not be worthwhile compared to processing each query directly. If data is too large to buffer a batch or low-latency response is required, online is better. If answers must be returned for queries that cannot be known in advance, single-batch offline cannot meet the requirement.

### Compare matching complexity units

Do not directly compare "O(log n) online" against "O((n+q)log n) offline" while ignoring that they solve **different query types** in the example. To decide practically, compare them under the **same functionality, update model, and constraints**.

## 13. Other offline techniques and applicability conditions

Sorting by R is just one common offline pattern. Depending on the problem, other sort keys may be chosen.

### Coordinate sweep line

For example, counting points in coordinate queries or intervals containing a point. If events and queries have coordinates, sort all by coordinate, then update a structure as each event is passed.

**Tie order** is crucial: for closed segments `[L,R]`, queries at exact L or R require add/remove events to run at the right moment; wrong tie sorting can undercount or overcount boundary points.

### Sorting by threshold

For "how many elements in `[L,R]` are greater than K?", you can sort elements by value and queries by threshold K, then use a Fenwick Tree to mark qualifying positions. Be consistent about `>` vs `>=` because elements equal to K behave differently.

### Offline connectivity and DSU

If a problem only **deletes edges** over time and asks connectivity queries, you can reverse time: turn deletions into **edge additions** and use DSU, since DSU merges components efficiently. When reversing, you must maintain the exact final state, actually existing edges, and original query order.

If there are arbitrary edge additions and deletions, you may need **rollback DSU + segment tree over time**; do not assume ordinary DSU has a native "ungroup" operation.

### Parallel binary search

Multiple queries simultaneously finding the smallest threshold satisfying a monotone property can use **parallel binary search**: group queries by midpoint, sweep updates/checks in batches, and repeat over rounds. It is only valid when the condition is monotone and state is properly reset/rebuilt between rounds.

### CDQ divide-and-conquer

In some pair-counting or multidimensional query problems, you can split by time or index and solve contributions from the first half to the second half via sort+Fenwick. This is an offline algorithm based on dependency structure, not simply "sorting all queries."

### General observation

Offline algorithms often transform **many independent queries** into a sequence of state transitions that are monotone or require only small updates between consecutive queries. The essence is **exploiting prior knowledge of questions to choose a cheaper computation order**.

## 14. Mo's algorithm: another offline example

**Mo's algorithm** handles range queries on a **static array** by choosing an order so that L and R move relatively little between consecutive queries.

Usually choose block size B≈√n and sort by:

~~~text
block(L) = floor(L / B)
then R (increasing or alternating by block)
~~~

Maintain the current window `[curL,curR]`. When moving to `[L,R]`, add or remove elements at both ends until the two ranges match.

~~~text
while curL > L: add(--curL)
while curR < R: add(++curR)
while curL < L: remove(curL++)
while curR > R: remove(curR--)
answer[id] = currentStatistic
~~~

If the statistic updates in O(1) when adding/removing one element, total time is typically bounded by **O(n√n + q√n)** for block size √n (plus sorting cost), under standard assumptions with q queries.

### How does Mo's differ from sweeping by R?

- Sweeping by R with last occurrence only scans **increasing R**, knowing how to encode distinct answers via last positions.
- Mo's allows L/R to move **in both directions**, typically for statistics with efficient add/remove operations.
- For **static array distinct count**, sweeping last occurrence + Fenwick usually has better asymptotic complexity than Mo's.
- For statistics hard to express via a single sweep but easy to maintain on a window, Mo's can be useful.

### Does Mo's automatically support updates?

Basic Mo's assumes a **static array**. There is a **Mo's with modifications / time dimension** variant to handle offline updates, but it requires incorporating **time** of queries/updates into the state, carefully applying/rolling back updates, and a different cost analysis. Do not take static Mo's or snapshot last-occurrence code and expect it to understand interleaved updates.

## 15. Java 17: both online and offline processing in one program

The following program runs directly with JDK 17 without external libraries.

**Online API**:

- `OnlineRangeSum` accepts `int[]`, keeps a copy, and maintains a Fenwick Tree storing `long` sums.
- `set(index,value)` updates the exact value at one position using delta.
- `sum(left,right)` returns the closed-range sum under the current state.
- Caller input remains untouched when constructing `OnlineRangeSum`.

**Offline API**:

- `RangeQuery(left,right)` is a closed range on the original array.
- `offlineDistinctCounts(int[] values, RangeQuery[] queries)` accepts the entire batch, validates all ranges, tags IDs, sorts by R, sweeps `lastSeen`, and returns answers in **original query order**.
- Caller value and query arrays are **not sorted or modified**.
- Supports negative values, duplicates, and both `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.

**Testing**:

- Compares offline distinct against brute-force `HashSet` on all arrays of length 0..6 with elements in {−1,0,1}, totaling **1,093 arrays and 19,956 range queries**.
- Compares online Fenwick against direct summation on all arrays of length 0..5, after deterministic SET updates: **364 arrays and 26,655 range sum checks**.
- Tests empty arrays, extreme integer values, out-of-bounds queries, and out-of-bounds SETs.

**Save the entire program to `QueryChoiceDemo.java`:**

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class QueryChoiceDemo {

    public record RangeQuery(int left, int right) {}
    private record IndexedQuery(int left, int right, int id) {}

    // Internal Fenwick works with 0-based API indices.
    // Prefix endpoint is exclusive.
    private static final class Fenwick {
        private final long[] bit;

        Fenwick(int n) {
            if (n < 0) {
                throw new IllegalArgumentException("negative size");
            }
            this.bit = new long[n + 1];
        }

        int size() {
            return bit.length - 1;
        }

        void add(int index, long delta) {
            if (index < 0 || index >= size()) {
                throw new IllegalArgumentException(
                        "index out of bounds");
            }
            for (int i = index + 1; i < bit.length;
                    i += i & -i) {
                bit[i] += delta;
            }
        }

        long prefixExclusive(int end) {
            if (end < 0 || end > size()) {
                throw new IllegalArgumentException(
                        "prefix out of bounds");
            }
            long total = 0;
            for (int i = end; i > 0; i -= i & -i) {
                total += bit[i];
            }
            return total;
        }

        long sumInclusive(int left, int right) {
            if (left < 0 || right >= size() || left > right) {
                throw new IllegalArgumentException(
                        "range out of bounds");
            }
            return prefixExclusive(right + 1)
                    - prefixExclusive(left);
        }
    }

    // Online: point SET and range SUM, current array state.
    public static final class OnlineRangeSum {
        private final int[] values;
        private final Fenwick fenwick;

        public OnlineRangeSum(int[] initial) {
            Objects.requireNonNull(initial, "initial");
            this.values = initial.clone();
            this.fenwick = new Fenwick(initial.length);
            for (int i = 0; i < values.length; i++) {
                fenwick.add(i, values[i]);
            }
        }

        public void set(int index, int newValue) {
            if (index < 0 || index >= values.length) {
                throw new IllegalArgumentException(
                        "index out of bounds");
            }
            // Cast BEFORE subtraction to avoid int overflow.
            long delta = (long) newValue - values[index];
            fenwick.add(index, delta);
            values[index] = newValue;
        }

        public long sum(int left, int right) {
            return fenwick.sumInclusive(left, right);
        }
    }

    // Offline: immutable array, all queries available up front.
    public static int[] offlineDistinctCounts(
            int[] values, RangeQuery[] queries) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(queries, "queries");
        int n = values.length;
        int q = queries.length;

        IndexedQuery[] sorted = new IndexedQuery[q];
        for (int i = 0; i < q; i++) {
            RangeQuery query = Objects.requireNonNull(
                    queries[i], "query");
            int left = query.left();
            int right = query.right();
            if (left < 0 || left > right || right >= n) {
                throw new IllegalArgumentException(
                        "range out of bounds");
            }
            sorted[i] = new IndexedQuery(left, right, i);
        }

        Arrays.sort(sorted,
                Comparator.comparingInt(IndexedQuery::right)
                          .thenComparingInt(IndexedQuery::id));

        Fenwick marks = new Fenwick(n);
        Map<Integer, Integer> lastSeen = new HashMap<>();
        int[] answers = new int[q];
        int nextQuery = 0;

        for (int right = 0; right < n; right++) {
            Integer old = lastSeen.put(values[right], right);
            if (old != null) {
                marks.add(old, -1L);
            }
            marks.add(right, 1L);

            // Every query whose right endpoint is 'right'.
            while (nextQuery < q
                    && sorted[nextQuery].right() == right) {
                IndexedQuery query = sorted[nextQuery++];
                answers[query.id()] = Math.toIntExact(
                        marks.sumInclusive(
                                query.left(), query.right()));
            }
        }

        if (nextQuery != q) {
            throw new AssertionError("unprocessed query");
        }
        return answers;
    }

    // Oracle independent of the last-occurrence sweep.
    private static int naiveDistinct(
            int[] values, int left, int right) {
        Set<Integer> unique = new HashSet<>();
        for (int i = left; i <= right; i++) {
            unique.add(values[i]);
        }
        return unique.size();
    }

    private static int checkAllOnlineRanges(
            OnlineRangeSum online, int[] expected) {
        int count = 0;
        for (int left = 0; left < expected.length; left++) {
            long direct = 0;
            for (int right = left;
                    right < expected.length; right++) {
                direct += expected[right];
                if (online.sum(left, right) != direct) {
                    throw new AssertionError(
                            "online sum mismatch");
                }
                count++;
            }
        }
        return count;
    }

    private static int[] verifyOnlineExhaustive() {
        int arrays = 0;
        int rangeChecks = 0;

        for (int n = 0; n <= 5; n++) {
            int cases = 1;
            for (int i = 0; i < n; i++) {
                cases *= 3;
            }

            for (int code = 0; code < cases; code++) {
                int[] values = new int[n];
                int value = code;
                for (int i = 0; i < n; i++) {
                    values[i] = value % 3 - 1;
                    value /= 3;
                }

                int[] original = values.clone();
                int[] expected = values.clone();
                OnlineRangeSum online = new OnlineRangeSum(values);
                rangeChecks += checkAllOnlineRanges(
                        online, expected);

                // Update each index to 2, one by one.
                for (int index = 0; index < n; index++) {
                    online.set(index, 2);
                    expected[index] = 2;
                    rangeChecks += checkAllOnlineRanges(
                            online, expected);
                }

                if (!Arrays.equals(values, original)) {
                    throw new AssertionError(
                            "input array was mutated");
                }
                arrays++;
            }
        }

        if (arrays != 364 || rangeChecks != 26655) {
            throw new AssertionError(
                    "online exhaustive count mismatch");
        }
        return new int[] {arrays, rangeChecks};
    }

    private static int[] verifyOfflineExhaustive() {
        int arrays = 0;
        int rangeChecks = 0;

        for (int n = 0; n <= 6; n++) {
            int cases = 1;
            for (int i = 0; i < n; i++) {
                cases *= 3;
            }

            for (int code = 0; code < cases; code++) {
                int[] values = new int[n];
                int value = code;
                for (int i = 0; i < n; i++) {
                    values[i] = value % 3 - 1;
                    value /= 3;
                }

                List<RangeQuery> queries = new ArrayList<>();
                for (int left = 0; left < n; left++) {
                    for (int right = left;
                            right < n; right++) {
                        queries.add(
                                new RangeQuery(left, right));
                    }
                }

                int[] original = values.clone();
                RangeQuery[] batch =
                        queries.toArray(new RangeQuery[0]);
                int[] answers = offlineDistinctCounts(
                        values, batch);

                if (answers.length != batch.length) {
                    throw new AssertionError(
                            "answer count mismatch");
                }

                for (int i = 0; i < batch.length; i++) {
                    RangeQuery query = batch[i];
                    int expected = naiveDistinct(
                            values, query.left(), query.right());
                    if (answers[i] != expected) {
                        throw new AssertionError(
                                "offline distinct mismatch");
                    }
                    rangeChecks++;
                }

                if (!Arrays.equals(values, original)) {
                    throw new AssertionError(
                            "offline input was mutated");
                }
                arrays++;
            }
        }

        if (arrays != 1093 || rangeChecks != 19956) {
            throw new AssertionError(
                    "offline exhaustive count mismatch");
        }
        return new int[] {arrays, rangeChecks};
    }

    public static void main(String[] args) {
        int[] input = {1, 2, 1, 3, 2, 1};
        OnlineRangeSum online = new OnlineRangeSum(input);

        System.out.println(
                "online initial [0,5] = " + online.sum(0, 5));
        online.set(2, 5);
        System.out.println(
                "online after index2=5 [1,3] = "
                + online.sum(1, 3));
        online.set(0, 4);
        System.out.println(
                "online after index0=4 [0,2] = "
                + online.sum(0, 2));
        System.out.println(
                "online final [0,5] = " + online.sum(0, 5));
        System.out.println(
                "online final [4,5] = " + online.sum(4, 5));
        System.out.println(
                "input unchanged = "
                + Arrays.equals(input,
                        new int[] {1, 2, 1, 3, 2, 1}));

        RangeQuery[] batch = {
                new RangeQuery(3, 5),
                new RangeQuery(0, 2),
                new RangeQuery(0, 5),
                new RangeQuery(2, 2),
                new RangeQuery(1, 4)
        };
        System.out.println(
                "offline answers (original query order) = "
                + Arrays.toString(
                        offlineDistinctCounts(input, batch)));

        System.out.println(
                "offline no queries on empty = "
                + Arrays.toString(offlineDistinctCounts(
                        new int[0], new RangeQuery[0])));

        OnlineRangeSum wide = new OnlineRangeSum(
                new int[] {
                    Integer.MAX_VALUE,
                    Integer.MAX_VALUE,
                    Integer.MIN_VALUE
                });
        System.out.println(
                "wide long sum [0,1] = "
                + wide.sum(0, 1));
        System.out.println(
                "wide long sum [0,2] = "
                + wide.sum(0, 2));

        try {
            offlineDistinctCounts(input,
                    new RangeQuery[] {
                        new RangeQuery(4, 6)
                    });
        } catch (IllegalArgumentException error) {
            System.out.println("invalid offline query: "
                    + error.getMessage());
        }

        try {
            online.set(6, 1);
        } catch (IllegalArgumentException error) {
            System.out.println("invalid online index: "
                    + error.getMessage());
        }

        int[] offlineTest = verifyOfflineExhaustive();
        int[] onlineTest = verifyOnlineExhaustive();
        System.out.println(
                "exhaustive offline arrays = "
                + offlineTest[0]);
        System.out.println(
                "exhaustive offline queries = "
                + offlineTest[1]);
        System.out.println(
                "exhaustive online arrays = "
                + onlineTest[0]);
        System.out.println(
                "exhaustive online sum checks = "
                + onlineTest[1]);
        System.out.println("all checks passed = true");
    }
}
~~~

### Compile and run

~~~bash
javac QueryChoiceDemo.java
java QueryChoiceDemo
~~~

**Exact expected stdout from the example and exhaustive counts:**

~~~text
online initial [0,5] = 10
online after index2=5 [1,3] = 10
online after index0=4 [0,2] = 11
online final [0,5] = 17
online final [4,5] = 3
input unchanged = true
offline answers (original query order) = [3, 2, 3, 1, 3]
offline no queries on empty = []
wide long sum [0,1] = 4294967294
wide long sum [0,2] = 2147483646
invalid offline query: range out of bounds
invalid online index: index out of bounds
exhaustive offline arrays = 1093
exhaustive offline queries = 19956
exhaustive online arrays = 364
exhaustive online sum checks = 26655
all checks passed = true
~~~

### Meaning of each part of stdout

- `SUM` queries reflect **the state after the exact SET updates that occurred**, not reordered.
- `input unchanged=true` confirms `OnlineRangeSum` copies the initial array.
- Offline answers `[3,2,3,1,3]` match **the original query order**, even though internally sorted by R.
- Empty array with **0 queries** is valid; do not try to construct a range with a negative right endpoint.
- The sum of two `Integer.MAX_VALUE`s is 4,294,967,294, exceeding `int` but fitting within `long`.
- Out-of-bounds queries are rejected instead of silently clamping bounds.
- The exhaustive suite verifies both approaches using independent oracles, not just comparing two outputs from the same algorithm.

### Limitations of the demo

`OnlineRangeSum` **does not return distinct counts**; it returns **sums** with online updates. `offlineDistinctCounts` **does not support updates**; it counts distinct values on the initial snapshot array. The two APIs illustrate **two models and two ways of organizing queries**, not interchangeable solutions for the same workload.

For `int` values and practical Java array sizes, element sums are computed in `long` to avoid 32-bit overflow. For wider ranges or accumulations that could exceed `long`, consider `BigInteger` or overflow checks according to data requirements.

## 16. Independent testing: do not reuse the algorithm under test

### Offline: brute-force with HashSet

Generate all arrays of length n=0..6 with each element in `{−1,0,1}`. Total arrays:

~~~text
3^0 + 3^1 + 3^2 + 3^3
+ 3^4 + 3^5 + 3^6
= 1093
~~~

For each array of length n, there are `n(n+1)/2` closed ranges `[L,R]`. Total comparisons:

~~~text
n=0:   1*0  =     0
n=1:   3*1  =     3
n=2:   9*3  =    27
n=3:  27*6  =   162
n=4:  81*10 =   810
n=5: 243*15 =  3645
n=6: 729*21 = 15309

Total = 19956
~~~

The oracle for each range **directly scans the elements**, adds them to a `HashSet`, and compares the size. This oracle does not use `lastSeen`, does not sort queries by R, and does not need a Fenwick Tree; therefore it can catch bugs in the offline algorithm.

### Online: direct summation after each SET

Generate all arrays with n=0..5, also with values in `{−1,0,1}`:

~~~text
Total arrays = 3^0+...+3^5 = 364
~~~

For each array:

1. Build a Fenwick Tree from the original array.
2. Check every range `[L,R]` by summing directly from L to R.
3. Sequentially SET each position i to 2.
4. After each SET, check **all ranges again** by direct summation.

Deterministic check count:

~~~text
SUM_{n=0..5}
    (3^n) * (n+1) * n*(n+1)/2
= 26655
~~~

The formula has `(n+1)` checking rounds per array of length n: one round before updates and n rounds after each SET.

### Edge case checks

- Array n=0, batch q=0 must return `[]`.
- Query `[i,i]` must return 1 distinct when i is valid.
- An array of all identical values has distinct=1 for every nonempty range.
- An array of all distinct values has distinct=R−L+1.
- Negative values, 0, and extreme `int` values must not break the `lastSeen` HashMap.
- Queries with R=n, L<0, L>R must all be rejected.
- UPDATE index outside `[0,n−1]` is rejected.
- Duplicate queries must give the same answer at different IDs.
- You can add a reversed-order query batch to verify the code answers by **original ID**, not sorted R.
- After every online update, the caller's original array must remain unchanged if the API promised a copy.

### Random tests are not enough to prove correctness

Random tests on large inputs are useful for performance and rare bugs, but for small n, **exhaustive testing + an oracle with a different idea** provides clearer independent verification. Invariant proofs are still necessary to guarantee correctness for all n.

## 17. Comparing options for common query types

| Workload | Preferred approach | Reason |
| --- | --- | --- |
| Range sum, static array | Online prefix sum | O(n) build, O(1) query |
| Range sum + point SET | Online Fenwick/Segment Tree | O(log n) per operation |
| Static range min/max | Sparse table for suitable RMQ | Preprocess upfront, fast queries; depends on operation |
| Range min/max + updates | Online Segment Tree | Supports updates and merging |
| Static distinct count, full batch known | Offline sweep by R + BIT | Roughly O((n+q) log(n+q)) |
| Static distinct count, queries arrive one by one | Persistent structure or other online method | Cannot reorder future queries |
| Statistic with O(1) add/remove | Offline Mo's for static batch | Sorting reduces window movement |
| Count elements >K in range | Offline sort by K + Fenwick | Maintains threshold-marked state |
| Connectivity queries with deletions only | Offline reversed time + DSU | Turns deletions into unions |
| Dynamic connectivity with additions/deletions | Offline time segment tree + rollback DSU, if batch known | Tracks edge active intervals |
| Queries depending on `lastAnswer` | Online or order-preserving algorithm | Next query unknown before answering |
| Very small Q, small N | Brute force may be better | Avoids unnecessary overhead |

### Is online distinct on a static array possible?

There are static data structures using **persistent segment trees**, wavelet-like structures, or specialized preprocessing to answer distinct queries **without knowing queries up front**. One approach builds persistent versions across prefixes with marks at last occurrences and queries on version R.

The difference:

- Offline sweep keeps only **one current state** and sorts queries to match state R.
- Persistent versions keep many **historical snapshots**, allowing any R query when it arrives, trading off extra memory and build cost.

Needing online **does not mean** every distinct count must be O(n) per query; it simply means we must choose a structure that supports answering without waiting for the entire batch.

## 18. Latency, memory, and correctness with updates

### Total time differs from per-answer latency

An offline algorithm may have **good total runtime**, yet must wait to receive q queries before processing; interactive users may experience unacceptable latency.

Conversely, an online API with Fenwick answers each query in O(log n), while total time for q operations remains O(q log n). When comparing production options, measure:

- **Latency:** how long a single query takes to get an answer.
- **Throughput:** how many queries per second are processed.
- **Batch waiting time:** accumulated before running offline.
- **Peak memory:** to store queries, IDs, answers, and structures.
- **Update visibility:** which changes a query must see.
- **Reproducibility:** when sorting has ties and query identification data.

### An update-and-query sequence cannot be sorted arbitrarily

Consider:

~~~text
a = [5, 5]
Q1 distinct(0,1) = 1
SET(1,7)
Q2 distinct(0,1) = 2
~~~

If `Q1,Q2` are sorted by the same R=1 and run on a **single snapshot**, both answers will be identical, violating the requirement.

Offline algorithms with updates must also represent timestamps, for example each query having `(L,R,T)` where T is the number of preceding updates. Mo's with modifications or timeline/rollback structures handle these three dimensions; that is a separate advanced topic.

### Do updates commute?

Two `ADD` operations at different positions may commute with respect to the final state, but **cannot necessarily be moved across an intermediate SUM query**. Preserving the final state is not enough to preserve intermediate answers.

Similarly, if a query has side effects such as consuming an item, placing a reservation, or mutating a counter, reordering is only valid when commutativity/independence is proven accordingly.

### Memory for very large batches

Offline distinct stores q queries and q answers, usually O(q) besides the array/BIT. If q exceeds RAM limits, batching, external sorting, or online/persistent solutions may be considered; however, total I/O cost and correctness conditions must be re-analyzed. Do not treat "enough CPU time" as sufficient if memory does not fit.

## 19. Common mistakes and how to spot them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Interpreting "offline" as no network | Wrong model choice | Base on whether the batch is known up front |
| Answering in sorted order | Wrong output | Store ID and write `answer[id]` |
| Sorting the original array as well | Changes range questions | Sort only queries/events |
| Reordering UPDATE and QUERY arbitrarily | Wrong point-in-time state | Preserve time or use time-aware algorithms |
| Treating entire encrypted input stream as offline | Queries may depend on `lastAnswer` | Check for adaptiveness |
| Using Fenwick SUM to answer distinct | Wrong operation | Choose the right invariant |
| Using snapshot offline distinct with interleaved updates | Stale answers | Need modification-aware algorithm |
| `lastSeen` does not unmark old position | Double-counts a value | `add(old,-1)` before `add(R,+1)` |
| Confusing `old=0` with unseen | Bug when previous occurrence is at index 0 | Use `null` or explicit sentinel −1 |
| Using `prefix(R)-prefix(L)` for closed range | Omits `a[R]` | `prefix(R+1)-prefix(L)` |
| Mixing 0-based with 1-based Fenwick | Off-by-one | Convert API indices properly |
| SET implemented as just `add(newValue)` | Accumulates values | Update by `new-old` |
| Computing int delta before casting to long | 32-bit overflow | Cast `(long)` before subtracting |
| Silently clamping invalid queries | Hides input bugs | Validate and reject |
| Calling `sum(0,0)` on empty array | Index out of bounds | Zero queries valid, ranges invalid |
| Sorting queries and using sorted index as ID | Writes answers to wrong slots | Keep `originalIndex` from the start |
| Ignoring tie events in sweep | Wrong coordinate boundaries | Define event/query tie ordering |
| Assuming offline is always faster than online | Sort/memory overhead | Compare same workload and constraints |
| Assuming a single sweep handles every statistic | No suitable invariant | Consider Mo's/persistent/segment tree |
| Wrong key/type in `lastSeen` HashMap | Loses value distinction | Use native `int` values / coordinate compression |
| Treating HashMap expected O(1) as worst-case | Overly strong complexity claim | State hashing assumptions |
| Testing only a few non-duplicate queries | Misses last-occurrence bugs | Test duplicates, singletons, exhaustive cases |
| Testing against an oracle reusing BIT | Shared bugs go uncaught | Use `HashSet` / direct summation |
| Comparing only Big-O runtime and ignoring latency | Wrong system choice | Measure batch waiting time too |
| Using static Mo's with updates | State lacks time dimension | Mo's with modifications or different design |

### Critical sanity question

For any offline idea, ask: "If we swap the computation order of two consecutive queries, does each query's result stay **completely identical**?" If the answer is uncertain, identify dependencies, snapshots, timestamps, or side effects before sorting.

## 20. Exercises and summary

### Exercises from basic to advanced

1. Distinguish online and offline by when queries are known, not by Internet connectivity.
2. Given a system needing immediate replies for each question, explain why batch sorting may be unsuitable.
3. Construct an example where the next query depends on `lastAnswer`.
4. Write a checklist distinguishing static arrays from arrays with updates.
5. Compute prefix sums of `[1,2,1,3,2,1]`.
6. Use prefix sums to answer `[1,4]` when there are no updates.
7. Explain why SET invalidates many prefix sums.
8. Write `lowbit(i)=i&-i` for i=1..8.
9. Draw the ranges stored by Fenwick `bit[1]`, `bit[2]`, `bit[4]`.
10. Implement Fenwick `add` and `prefixExclusive`.
11. Explain the formula `sum(L,R)=prefix(R+1)-prefix(L)`.
12. Implement `SET(index,value)` using delta without confusing it with ADD.
13. Given `Integer.MAX_VALUE` values, explain why sums need `long`.
14. Define `distinct(L,R)` for a closed range.
15. Compute `distinct` for every query in the six-element example.
16. Sort queries by right endpoint R and record original IDs.
17. Trace `lastSeen` after each R from 0 to 5.
18. List the active positions after R=2,4,5.
19. Prove that `a[R]` has only one final representative mark.
20. Prove that the sum of marks in `[L,R]` equals the distinct count.
21. Implement a `lastSeen` HashMap with negative and extreme `int` keys.
22. Create `[0,0]` and `[n−1,n−1]` queries and verify answers.
23. Write input validation rejecting L>R, R≥n, L<0.
24. Write a program printing answers in original ID order after sorting.
25. Prove the complexity of the offline sweep including sorting queries.
26. If q=1 and n is small, compare direct HashSet vs. offline sorting.
27. If querying SUM on a static array, prove online prefix sum is O(1)/query.
28. With point SETs, choose between Fenwick and Segment Tree and explain.
29. Give a workload suited for Mo's algorithm.
30. Present the four window-moving operations on `[curL,curR]` in Mo's.
31. Explain why basic Mo's does not handle temporal updates.
32. Construct a `Q1;SET;Q2` example where both queries share R yet have different answers.
33. Give a sweep problem sorting by threshold K instead of R.
34. Propose offline time-reversal when only deleting edges and querying connectivity.
35. Explain what else is needed when both adding and deleting edges offline.
36. Compare snapshots against persistent versions when online distinct is required.
37. Implement an offline distinct oracle using HashSet.
38. Enumerate arrays of length n≤4 over alphabet {−1,0,1} and check all queries.
39. Exhaustively enumerate n≤6 and confirm 1,093 arrays and 19,956 queries.
40. Exhaustively enumerate n≤5 and deterministic SETs, verifying 26,655 online range sums.
41. Explain why HashMap expected O(1) is not an absolute worst-case bound.
42. Replace HashMap with coordinate compression + a `lastSeen` array.
43. Design an online distinct query solution using persistent prefix versions.
44. Design tests ensuring the query array and input array are not mutated.
45. Compare throughput, latency, and peak memory in streaming vs. batch systems.
46. Explain why you cannot conclude "offline is always better than online" from a single example.
47. Build an algorithm decision table for a dataset with specific n, q, updates, and SLA.
48. Prove a new sort/reorder idea preserves semantics before implementing it.

### Final checklist

- Are **all queries known up front**?
- Does a new query depend on **previous answers**?
- Do updates change each query's meaning over **time**?
- Must each query be answered **immediately** or can it wait for batch processing?
- If offline, have you attached **original IDs** and output by ID?
- If sweeping, is the invariant proven for every sweep state?
- If queries are closed ranges, is **R+1** handled correctly in Fenwick?
- Are all inputs, empty/invalid ranges, negative values, duplicates, and large values tested?
- Did you include preprocessing, sorting, RAM, latency, updates, and readback costs in your choice?
- Are there independent brute-force tests on small instances?
- Did you distinguish solving a static snapshot from handling a time-varying sequence of operations?
- Did you consider a simple baseline like prefix sum before using complex offline techniques?

**Conclusion:** **online** processing fits when questions arrive sequentially, immediate responses are required, or later queries depend on earlier answers; **offline** processing excels when the full batch is known and computation can be reordered without altering semantics. For range sums with point updates, an online Fenwick Tree handles each operation in **O(log n)**. For distinct counting on a **static array**, sorting queries by R, marking the **last occurrence** of each value, and summing with a Fenwick Tree runs in **O(q log q + (n+q) log n)** expected time and returns answers in original ID order. The right decision comes not from a generic "faster" label, but from **query independence, data state, time/memory budgets, and a correctness proof for each approach**.
