# Trade-offs Between Worst-Case, Expected, and Amortized Guarantees

When choosing a data structure or algorithm, looking at only a single complexity number can lead to the wrong decision. One operation may be very fast in most cases yet occasionally slow; another may be individually slow yet cheap when considering an entire sequence of operations. Therefore, three types of guarantees must be distinguished:

- **Worst-case guarantee:** bounds the cost of the most expensive case.
- **Expected guarantee:** bounds the average cost with respect to an explicitly stated source of randomness or probability distribution.
- **Amortized guarantee:** bounds the average cost per operation over a sequence of operations, even when individual operations are very expensive.

These three concepts answer different questions. Worst-case sets an upper bound on latency; expected describes performance when assumptions about randomness or data are met; amortized explains why a rare expensive operation can still leave an entire sequence of operations cheap. An algorithm can hold multiple guarantees simultaneously; for example, appending/inserting into a hash table can have amortized O(1) cost for table expansion and expected O(1) time for collision handling when the hash function distributes well.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while practicing reading invariants and evaluating time and memory complexity to select suitable structures. Understanding these three guarantee types helps select structures based on real-world requirements: latency bounds, throughput, stability, and full lifecycle cost.

## 1. Three Different Questions When Reading Complexity

Suppose an application executes m operations on a data structure. We should ask:

1. **What is the most a single operation can cost?** This is the worst-case question.
2. **Given randomness or a specific input distribution, what is the average cost?** This is the expected or average-case question.
3. **How is the total cost of the entire sequence of m operations bounded?** This is the amortized question.

Do not substitute the answer to one question for another. An operation with expected O(1) does not mean every call takes O(1). An operation with amortized O(1) can still take O(n) on a specific call. Conversely, worst-case O(log n) per operation is a stronger per-call latency guarantee, though structures achieving it may require extra metadata or more complex update steps.

### 1.1. Intuitive Example: Dynamic Array

A dynamic array holds a contiguous memory block of capacity `capacity`. While space remains, append simply writes a new element. When the array is full, it allocates a larger block, copies the old elements, and adds the new element.

~~~text
Before full:
capacity = 4
[A, B, C, D]

Append E:
capacity = 8
[A, B, C, D, E, _, _, _]
~~~

The append that fills the array may have to copy n elements, so its individual cost is O(n). However, expansions occur only after exponentially increasing numbers of appends. Over a sequence of appends, the total number of elements copied is O(m), making the amortized cost per append O(1).

This example illustrates why the guarantee type must be stated explicitly. Writing only that append is O(1) can mislead readers into thinking it is worst-case per call.

## 2. Worst-Case Guarantee

The worst-case of an operation is the maximum cost that can occur within the scope of inputs and states under consideration. For an input of size n, if an operation has worst-case O(log n), we have a logarithmic growth bound even in the most unfavorable case.

### 2.1. When Does Worst-Case Matter?

- Control or real-time systems requiring bounded latency.
- Public APIs that must resist inputs crafted deliberately to slow down the system.
- Systems with strict deadlines, SLAs, or time budgets.
- Tasks running inside loops where a long pause must be avoided.
- Cases where performance must be proven independent of input distribution.

Worst-case does not guarantee identical real-world runtime on every execution. It only bounds growth under the analytical model. Constant factors, cache misses, allocations, I/O, and scheduling still affect measured time.

### 2.2. Example: Balanced Search Trees

AVL trees and Red-Black trees maintain balance invariants so height stays O(log n). Search, insertion, and deletion have worst-case O(log n), counting tree operations and rebalancing in the standard model.

An unbalanced binary search tree can degenerate into a chain:

~~~text
10
  \
   20
     \
      30
        \
         40
~~~

In that case, searching may traverse n nodes, i.e., O(n). Balanced trees pay extra rotation and metadata maintenance costs to avoid this degenerate case.

### 2.3. Worst-Case Is Not Always the Fastest Option

A structure with good worst-case bounds may have:

- Larger nodes and more metadata.
- More conditional branches per operation.
- Higher allocation or update costs.
- Worse memory locality than a simpler structure.

For example, hash tables typically offer very fast expected access, while balanced trees provide a steady O(log n) bound. With a suitable key set and no adversarial inputs, a hash table can be faster in practice. When inputs are untrusted or explicit bounds are needed, a balanced tree may be a better fit.

## 3. Expected Guarantee

Expected complexity is the mathematical expectation of cost with respect to a defined source of randomness. Randomness can come from:

- An algorithm randomly choosing a pivot or processing order.
- A structure built using random levels.
- A probabilistic model of input data.
- A hash function or random seed assumed to distribute well.

If T is the random variable representing cost, the expectation is:

~~~text
E[T] = sum over outcomes (probability(outcome) × cost(outcome))
~~~

An expected O(f(n)) bound states that the mean under the probabilistic model grows no faster than f(n). It does not rule out an individual outcome with a much higher cost.

### 3.1. How Expected Differs from Average-Case

These two terms are often used interchangeably, but the variable being averaged should be stated clearly:

- **Expected over algorithm randomness:** keep the input fixed and take the expectation over the algorithm's random choices.
- **Average-case over input distribution:** average over a chosen input distribution; the algorithm itself may be completely deterministic.

For example, randomized quicksort has expected O(n log n) for any fixed input if pivots are chosen independently at random according to a suitable rule. The average-case of deterministic quicksort instead depends on the input ordering distribution and pivot selection rule.

Without stating probabilistic assumptions, “average O(1)” is not precise enough to evaluate a data structure.

### 3.2. Example: Hash Table

With chaining, each bucket holds a list of elements sharing the same hash index. Let n be the number of keys and m the number of buckets; the load factor is:

~~~text
alpha = n / m
~~~

If the hash function distributes keys fairly evenly, expected bucket length is proportional to alpha. Keeping alpha bounded by a constant gives expected O(1) time for lookup, insert, and delete.

However, if all keys land in the same bucket, an operation may have to scan n elements, giving worst-case O(n). Thus:

- Expected O(1) relies on an appropriate hash distribution assumption.
- Worst-case can still be O(n).
- Keeping load factor low and expanding the table maintains typical performance, but does not by itself prove worst-case O(1).

With user-controlled data, keys can be chosen to cause many collisions if the hash function is weak or the seed is public. Keyed or randomized hash functions reduce the risk of deliberate attacks, though appropriate libraries and policies must be chosen; they should not be treated as an absolute proof that collisions cannot occur.

### 3.3. Example: Randomized Quicksort

Quicksort chooses a pivot, partitions the array into elements smaller and larger than the pivot, and recurses on both parts.

- If pivots split the array nearly evenly, recursion depth is around O(log n).
- If the pivot is repeatedly the smallest or largest element, total work can be O(n²).
- If pivots are chosen randomly, for any fixed input, the expected number of comparisons is O(n log n).

A good expectation does not eliminate the worst case. A specific run can still encounter an unfavorable sequence of pivots.

### 3.4. Expected Does Not Fully Describe Tail Latency

Two systems with the same expected latency can differ widely at p99 or p99.9. For instance, an operation that usually takes 1 ms yet occasionally takes 2 seconds can have a low mean under light workloads while causing timeouts on some requests.

When evaluating interactive systems or services, examine latency percentiles, timeout rates, and the frequency of slow occurrences. Expectation is a useful metric, but it does not replace worst-case or tail-latency analysis.

## 4. Amortized Guarantee

Amortized analysis examines the total cost of a sequence of operations rather than a single isolated operation. If every sequence of m operations has total cost O(m), we say the amortized cost is O(1) per operation.

~~~text
total_cost(operation_1, ..., operation_m) = O(m)
amortized_cost_per_operation = O(1)
~~~

Crucially, amortized analysis requires no probabilistic assumptions. It can hold for every valid sequence of operations, including sequences chosen by an adversary, provided the invariants and cost model are well defined.

An individual operation can still cost O(n). An amortized guarantee states that such expensive operations cannot happen too often without being offset by many cheap operations before or after them.

### 4.1. Amortized Is Not Average-Case

Average-case averages over a probability distribution. Amortized averages over a sequence of operations and typically gives a total bound valid for all sequences.

For example:

- Dynamic array append has amortized O(1) even without assuming users append according to any random distribution.
- Hash table lookup has expected O(1) under hash distribution assumptions.
- Hash table resizing can have amortized O(1) expansion cost over a sequence of inserts, independent of whatever probability distribution individual lookups follow.

A system can possess both kinds of guarantees simultaneously, yet each source of cost must be analyzed separately.

## 5. Three Methods of Amortized Analysis

Three common techniques are the aggregate method, the accounting method, and the potential method.

### 5.1. Aggregate Method

Directly compute the total cost of m operations and divide by m. If total cost is always O(m), the amortized cost per operation is O(1).

This method is often straightforward when you can count how many times each element is moved or processed.

### 5.2. Accounting Method

Assign each operation an amortized charge. Cheap operations can pay more than their actual cost and save the surplus as credit; expensive operations spend accumulated credit.

Total credit must never become negative. Therefore, total amortized charges always suffice to pay for total actual costs.

### 5.3. Potential Method

Define a potential function Phi reflecting the amount of stored work or latent cost accumulated in the structure. The potential must be chosen to remain non-negative, or have an appropriate constant lower bound.

With state D_i after operation i:

~~~text
amortized_cost_i = actual_cost_i + Phi(D_i) - Phi(D_(i-1))
~~~

Summing over m operations:

~~~text
sum(amortized_cost_i)
  = sum(actual_cost_i) + Phi(D_m) - Phi(D_0)
~~~

If Phi(D_m) is never below a fixed lower bound, total actual cost is bounded by total amortized cost plus an initial constant. A cheap operation can increase potential; an expensive operation decreases potential to pay for accumulated work.

## 6. Full Example: Append on a Dynamic Array

Suppose an array has capacity C and size n. When n is less than C, append writes the new element at cost O(1). When n = C, the array allocates capacity 2C, copies the C old elements, and writes the new element.

### 6.1. Total Elements Copied

Starting with capacity 1 and performing m appends, expansions occur at sizes:

~~~text
1, 2, 4, 8, 16, ...
~~~

Total elements copied before reaching size m is bounded by:

~~~text
1 + 2 + 4 + ... + 2^k < 2^(k+1) = O(m)
~~~

Each append also writes one new element, totaling O(m). Hence total cost of m appends is O(m), and amortized cost per append is O(1).

### 6.2. Potential Analysis

Let C be capacity and n be the current element count. Choose the potential function:

~~~text
Phi(n, C) = max(0, 2n - C)
~~~

When append does not require expansion:

- Actual cost is 1 write.
- n increases by 1, C stays unchanged.
- Potential increases by at most 2.
- Amortized cost does not exceed 3.

When the array is full, n = C:

- Actual cost includes C copies and 1 write, i.e., C + 1.
- After expansion, new capacity is 2C and size is C + 1.
- Old potential is C; new potential is 2.
- Amortized cost is (C + 1) + 2 - C = 3.

Thus, the amortized cost of append is bounded by a constant in this model, even though an individual expansion costs O(n).

### 6.3. What Amortized O(1) Does Not Say

Amortized O(1) does not mean:

- Every append finishes in the same amount of time.
- There are no large allocations or allocator pauses.
- There are no memory spikes from increased capacity.
- Every append API in every language shares the same capacity growth policy.

It only describes total work under the analytical model. If a request has a hard deadline, the O(n) latency of a resize can still be unacceptable.

## 7. Example: Stack with Multipop

A stack supports:

- `push(x)`: add one element.
- `pop()`: remove the top element.
- `multipop(k)`: remove up to k elements from the top.

A single `multipop(k)` can remove k elements, so its individual cost is O(k), at most O(n).

However, over a sequence of operations starting from an empty stack, each element is pushed once and can be popped at most once. Therefore, total elements removed across all multipops cannot exceed total pushes:

~~~text
total_push_work <= m
total_pop_work <= total_push_work
total_cost = O(m)
~~~

The amortized cost of push, pop, and multipop is O(1) per operation. This conclusion holds for every valid operation sequence without needing probabilistic assumptions on multipop calls.

### 7.1. Potential Analysis

Choose Phi = current number of elements in the stack.

- `push` has actual cost 1 and increases Phi by 1, so amortized cost is 2.
- `pop` has actual cost 1 and decreases Phi by 1, so amortized cost is 0.
- `multipop` removing k elements has actual cost k and decreases Phi by k, so amortized cost is 0.

Potential is non-negative because stack size is non-negative. The work of removing elements was prepaid by the push operations.

## 8. Guarantee Examples Across Data Structures

| Structure / Operation | Worst-Case | Expected or Average-Case | Amortized |
|---|---:|---:|---:|
| Dynamic array: get(i) | O(1) | O(1) | O(1) |
| Dynamic array: append | O(n) on resize | No random assumption needed | O(1) |
| Singly linked list: access position i | O(n) | O(n) for arbitrary positions without special distribution | Does not improve from amortization alone |
| Hash table: key lookup | O(n) | O(1) under suitable hashing and bounded load factor | Does not turn worst-case collisions into O(1) |
| Hash table: insert with expansion | O(n) during a rehash or collision | O(1) expected if hashing distributes well | Geometric expansion has O(1) amortized cost |
| AVL / Red-Black tree: search, insert, delete | O(log n) | O(log n) | O(log n) |
| Treap / Skip list: search | O(n) | O(log n) by structural randomness | Not amortized O(log n) from expected bound alone |
| Binary heap: insert / extract-min | O(log n) | O(log n) | O(log n) |
| Union-Find with union by rank and path compression | A single operation can traverse O(log n) nodes by rank invariant | No random assumption needed | O(alpha(n)) amortized per operation in standard sequence bounds |

This table uses standard cost models and the assumptions noted in each cell. One must not infer that an operation holds all three guarantees merely because one column has a small complexity.

### 8.1. AVL and Red-Black Trees

Balanced trees have worst-case O(log n) for search and updates. This is a deterministic guarantee, independent of random seeds or key distributions.

### 8.2. Treaps and Skip Lists

Treaps and Skip lists use randomness to achieve good expected height or level structures. Operations generally have expected O(log n), though an unfavorable random configuration can still produce a degenerate structure and O(n) cost.

### 8.3. Union-Find

Union-Find with union by rank/size and path compression has total cost O((n + m) alpha(n)) when counting n initialization operations and m union/find operations; when n is already included in the operation count, it is often written O(m alpha(n)). This is a very strong amortized guarantee, not an expected bound based on random data. The alpha function is the inverse Ackermann function and grows extremely slowly.

### 8.4. Binary Heap

For a heap array of n elements, insert and extract-min have worst-case O(log n) because each operation traverses at most the tree height. Peek-min is O(1). Neither randomness nor amortized analysis is needed to achieve these bounds.

## 9. Algorithm Example: Choosing QuickSort, MergeSort, or HeapSort

Sorting algorithms clearly illustrate trade-offs among typical speed, worst-case bounds, and auxiliary memory.

| Algorithm | Worst-Case Time | Expected / Average Time | Typical Auxiliary Memory |
|---|---:|---:|---:|
| Randomized QuickSort | O(n²) | O(n log n) expected with random pivot | O(log n) expected stack; can be O(n) in worst case |
| MergeSort | O(n log n) | O(n log n) | O(n) for auxiliary array in common implementations |
| HeapSort | O(n log n) | O(n log n) | O(1) beyond array if implemented in-place |

If fast performance across many workloads is desired and rare probabilities are acceptable, randomized QuickSort can be appealing. If clear worst-case bounds and predictable auxiliary memory are needed, HeapSort or MergeSort may be more suitable.

Some libraries use Introsort: starting with quicksort, tracking recursion depth, and switching to heapsort when degeneration risk appears. This hybrid preserves quicksort's typical performance while guaranteeing worst-case O(n log n) for the sorting phase. Exact implementation details and algorithm choices depend on the library.

### 9.1. Quickselect

Quickselect finds the k-th element without sorting the entire array:

- Expected O(n) if pivots are chosen randomly under the standard model.
- Worst-case O(n²) if partitions are repeatedly highly skewed.

Median of Medians can achieve worst-case O(n), though constant factors and implementation complexity are typically higher. If inputs are untrusted and worst-case bounds matter, this is a trade-off worth considering.

## 10. When One Operation Has Both Expected and Amortized Guarantees

A hash table typically combines multiple mechanisms:

1. A hash function distributes keys across buckets or slots.
2. Load factor is monitored to keep the table from getting too full.
3. When a threshold is exceeded, a larger table is allocated and keys are reinserted.

We can analyze the two cost sources separately:

- **Collisions:** lookup or insert is expected O(1) assuming good hash distribution and bounded load factor.
- **Expansion:** a single rehash can cost O(n), yet exponential growth keeps total rehash cost over m inserts at O(m), i.e., O(1) amortized per insert.

Hence, in the standard model, insertion is expected amortized O(1). This statement must explicitly state both assumptions: hash distribution for collision cost and geometric capacity growth for expansion cost.

If an attacker can engineer many collisions, the expected hashing bound may no longer apply. The amortized bound on table expansion may still hold, yet it cannot rescue the O(n) cost of scanning a long bucket.

## 11. Randomized Guarantees and Adversaries

The expected bound of a randomized algorithm depends on how the adversary is modeled.

- **Oblivious adversary:** selects the input before knowing the algorithm's random choices.
- **Adaptive adversary:** can observe prior behavior or outputs and then choose the next step.

An expected O(log n) proof for a Skip list or Treap generally assumes levels or priorities are chosen randomly and independently of input key order. If an adversary knows the seed or can manipulate priorities, that assumption can be broken.

Some systems use secret seeds or periodic re-randomization to make crafting adversarial inputs harder. Even so, if absolute latency bounds are required, structures with deterministic worst-case bounds are usually easier to reason about.

### 11.1. Randomization Does Not Fix Every Worst Case

Randomized quicksort has a very low probability of hitting a bad pivot sequence when n is large, yet that probability is non-zero. Expected O(n log n) is not a promise that every single run takes O(n log n) time.

If a system must meet hard deadlines, you can choose an algorithm with good worst-case bounds, use a deterministic fallback, or bound input sizes.

## 12. Per-Call Latency, Throughput, and Amortized Cost

The three guarantee types carry different operational implications:

- **Worst-case per operation:** useful when every request has a deadline.
- **Expected per operation:** useful when assessing average performance under a probabilistic model.
- **Amortized over a sequence:** useful when rare expensive operations are offset by many cheap ones.

A dynamic array can achieve high append throughput due to low total cost, yet a single resize can make one request slow. If appends sit on a real-time request path, you may need to:

- Reserve capacity before entering a deadline-sensitive phase.
- Spread data migration across multiple steps (incremental migration).
- Use a structure that does not require resizing the entire dataset at once.
- Accept extra metadata or worse locality in exchange for tighter per-operation bounds.

Incremental migration spreads copying across many operations, yet increases access complexity because data may reside in both the old and new regions during transition. Invariants and lookup rules across both regions must be defined.

## 13. Trade-offs in Memory and Implementation Complexity

Achieving good worst-case bounds often requires maintaining metadata or structural invariants. Expected bounds may require random seeds, random number generators, or carefully chosen hash functions. Amortized bounds may rely on spare capacity, credits, or auxiliary storage structures.

| Goal | Benefit | Cost or Limitation |
|---|---|---|
| Tight worst-case | Bounds latency and easy to prove | May add metadata, balancing operations, or constant factors |
| Good expected | High average performance under suitable model | Depends on probabilistic assumptions; slow tail still exists |
| Good amortized | Low total sequence cost | Some individual operations remain expensive |
| Combine multiple guarantees | Fits complex workloads | Harder to analyze and implement |

Do not choose structures purely by O-notation. Measure constant factors, allocations, cache locality, I/O counts, tail latency, and metadata memory on representative data.

## 14. Process for Choosing the Right Guarantee

1. **Identify deadlines:** are per-operation time bounds needed, or only average throughput?
2. **Identify randomness sources:** does expectation come from the algorithm, data, or hash function? Who controls the seed and inputs?
3. **Identify operation sequences:** are there periodic resize, rebuild, compaction, or batch operations creating large spikes?
4. **Separate cost sources:** lookup, update, allocation, resize, collisions, and I/O must be analyzed individually.
5. **Assess adversaries:** could inputs be crafted deliberately to degrade performance?
6. **Evaluate memory:** how much do spare capacity, metadata, temporary copies, and auxiliary structures cost?
7. **Measure tail latency:** beyond the mean, inspect p95, p99, p99.9, and timeout rates.
8. **Select structure:** balanced tree for worst-case, hash table for expected lookup under suitable assumptions, dynamic array for amortized append, or hybrid structures.
9. **Validate assumptions:** test sorted data, colliding keys, burst workloads, and long operation sequences.

### 14.1. Decision Matrix

| Primary Requirement | Typical Suitable Direction |
|---|---|
| Hard per-operation deadline | Favor tight worst-case, avoid uncontrolled resizes or rebuilds |
| Many key queries, trusted input | Hash table with managed hashing and load-factor assumptions |
| Many key queries, strict bounds needed | AVL, Red-Black tree, or B-tree |
| Continuous appends, high throughput needed | Dynamic array with amortized O(1) |
| Sequential updates with periodic compaction/rebalancing | Amortized analysis, consider incremental work |
| Potentially adversarial data | Avoid relying on unprotected distributional assumptions |
| Low tail latency needed | Measure p99/p99.9 and pick a structure with suitable per-operation bounds |

The matrix is only a starting point. The final structure must fit primary operations, data size, key distribution, and memory constraints.

## 15. Common Mistakes

### Calling Amortized O(1) Worst-Case O(1)

A dynamic array append can copy the entire array during a resize. Explicitly state O(1) amortized and worst-case O(n) for an individual append.

### Calling Expected O(1) Unconditional O(1)

Hash tables depend on hash distribution and load factor. If assumptions are not guaranteed, explicitly note worst-case O(n).

### Confusing Average-Case with Amortized

Average-case depends on an input distribution; amortized analyzes total cost over an operation sequence. An amortized guarantee can hold for every valid sequence without any probability distribution.

### Reporting Only Mean Values

A low expected latency can hide rare slow occurrences. Report percentiles and worst-case appropriate to system requirements.

### Ignoring Adversary Assumptions

Randomized structures can lose their advantage if seeds leak or inputs are controlled adaptively. State the adversary model and source of randomness explicitly.

### Adding Guarantees Incorrectly

An operation with expected O(1) lookup cost and amortized O(1) resize cost does not automatically have worst-case O(1). Total cost must be analyzed according to the proper probabilistic model and operation sequence.

### Using Big-O Instead of Benchmarks

Two structures both at O(log n) can differ markedly in allocations, cache misses, and constant factors. Theoretical analysis and empirical measurement complement each other.

## 16. Self-Check Exercises

### Exercise 1

A dynamic array has n elements. The next append doubles capacity and must copy n elements. State the worst-case and amortized cost of append over a sequence of operations.

**Answer:** The worst-case of the resizing append is O(n). Over a sequence of m appends with geometric capacity growth, total elements copied is O(m), so amortized cost is O(1) per append.

### Exercise 2

A hash table has n keys and every key lands in the same bucket. What is the cost of searching for a key?

**Answer:** Worst-case O(n) with chaining. Expected O(1) holds only under suitable hash distribution assumptions and constant-bounded load factor.

### Exercise 3

A stack supports `multipop(k)`. A single multipop can take O(n). Why is the amortized cost per operation still O(1)?

**Answer:** Each element is pushed once and popped at most once. Total removals across all multipops cannot exceed total pushes; total work for m operations is O(m).

### Exercise 4

Randomized quicksort has expected O(n log n). Can we conclude that every run takes O(n log n) time?

**Answer:** No. Expected is the average over random pivot choices. An unfavorable pivot sequence can still yield worst-case O(n²).

### Exercise 5

A system has a 5 ms deadline per append operation. A dynamic array has amortized O(1), yet resizing can copy millions of elements. Is the amortized guarantee sufficient?

**Answer:** Insufficient to guarantee per-operation deadlines. You must reserve capacity, use incremental migration, or pick a structure with suitable worst-case bounds.

### Exercise 6

Union-Find with union by rank and path compression has O(alpha(n)) amortized cost per operation in standard sequences. Must keys be assumed to be chosen randomly?

**Answer:** No. This is an amortized result based on structure and operation sequences, not an expected bound based on input distribution.

## 17. Takeaways

Worst-case bounds the cost of the worst case for each operation or input. Expected is the expectation under an explicitly stated source of randomness or probability distribution. Amortized bounds the total cost over a sequence of operations and requires no probabilistic assumptions; an individual operation can still be very expensive.

Dynamic array append is an example of amortized O(1) with worst-case O(n) on resize. Hash table lookup is expected O(1) under suitable hashing assumptions with worst-case O(n). Balanced trees have worst-case O(log n); Treaps and Skip lists typically have expected O(log n); Union-Find has amortized O(alpha(n)) for standard operation sequences. When designing, state assumptions clearly, separate cost sources, and choose guarantee types according to the deadlines, workload, adversarial risk, memory, and tail latency your system requires.
