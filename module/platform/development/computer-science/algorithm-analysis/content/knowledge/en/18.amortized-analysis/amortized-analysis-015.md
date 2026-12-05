# Amortized guarantees do not bound worst-case latency of individual operations

*Chapter: Amortized Analysis*

Amortized analysis shows how the total cost of a sequence of operations is bounded as the sequence grows longer. If every sequence of \(m\) operations has total cost \(O(m)\), we can conclude that the amortized cost per operation is \(O(1)\). However, this conclusion does **not** guarantee that each individual operation completes in constant time.

An Append operation on a dynamic array may have to allocate a new memory region and copy millions of elements. A MultiPop operation may pop the entire stack. A single increment of a binary counter may flip many bits at once. Those operations can still appear in a data structure with \(O(1)\) amortized cost, because the total work of the entire sequence is bounded.

This distinction matters when designing interactive systems, online services, and real-time systems. Good average throughput does not mean every request has low latency. If an operation must meet an individual deadline, one must analyze the worst-case cost of the operation or use deamortization techniques to spread the expensive work.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. This topic connects amortized analysis with worst-case analysis and the observed latency of individual operations.

## 1. Four quantities that must not be equated

Suppose a data structure receives a sequence:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Let \(c_i\) be the actual cost of the \(i\)-th operation. Total cost:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

When analyzing, four concepts must be separated:

| Quantity | Question answered |
|---|---|
| Actual cost \(c_i\) | How much work did the specific \(i\)-th call perform? |
| Worst-case cost of one operation | How expensive can a single call be for a valid input state? |
| Amortized cost | How is the total cost of every sequence of \(m\) operations bounded when divided by \(m\)? |
| Expected cost | What is the average cost under a specific probability distribution? |

If it is proved that:

\[
C(\sigma)\le am+b
\]

for every valid sequence of length \(m\), then:

\[
\frac{C(\sigma)}m\le a+\frac bm=O(1).
\]

That is an \(O(1)\) amortized guarantee. It does not imply:

\[
c_i=O(1)\quad\text{for all }i.
\]

Some \(c_i\) can still grow with the size of the data structure.

## 2. Why does a linear average not bound peak cost?

Consider a sequence of \(m\) operations in which the first \(m-1\) operations cost 1 unit and the last operation costs \(m\) units:

\[
c_1=c_2=\cdots=c_{m-1}=1,\qquad c_m=m.
\]

Total cost:

\[
C(m)=(m-1)+m=2m-1=O(m).
\]

The average cost over the sequence is less than 2:

\[
\frac{C(m)}m<2.
\]

Yet the last operation still costs:

\[
c_m=\Theta(m).
\]

Therefore, a linear bound on total cost only controls total work. It does not control the maximum value of individual \(c_i\).

Even if the total bound holds for every prefix:

\[
C(t)\le at+b\quad\text{for all }t,
\]

an operation at time \(t\) can still cost \(\Theta(t)\). The prefix bound limits the total accumulated up to that point, but does not prevent a large fraction of the total budget from being consumed in a single call.

## 3. Example: Append on a dynamic array

A dynamic array usually increases capacity exponentially. When space remains, Append only writes the new element. When the array is full, it allocates a larger memory region, copies the old elements, and then adds the new element.

Suppose the capacities are successively:

\[
1,2,4,8,16,\ldots
\]

If \(m\) Appends are performed from an empty array, the total number of elements that must be copied across all expansions is:

\[
1+2+4+\cdots+2^q<2m.
\]

Each Append also writes the new element once, so the total cost is \(O(m)\). The amortized cost per Append is \(O(1)\).

However, right before expanding from capacity \(2^q\) to \(2^{q+1}\), the array can hold \(2^q\) elements. The Append that triggers expansion must copy all of them:

\[
c_i=\Theta(2^q)=\Theta(n),
\]

where \(n\) is the current number of elements.

| Append type | Work | Individual cost |
|---|---|---:|
| Array has space | Write the new element | \(O(1)\) |
| Array is full | Allocate, copy \(n\) elements, write the new element | \(O(n)\) |

Therefore:

- Total cost of \(m\) Appends: \(O(m)\).
- Amortized cost per Append: \(O(1)\).
- Worst-case of a single Append: \(O(n)\).

These three statements are simultaneously true. There is no contradiction because they measure different quantities.

## 4. Example: MultiPop on a stack

A stack supports Push, Pop, and MultiPop. MultiPop(k) pops at most \(k\) elements from the top.

If the stack has \(n\) elements and MultiPop(n) is called, that operation has cost:

\[
c_i=\Theta(n).
\]

However, if the stack is initially empty, each pushed element can be popped only once. In a sequence of \(m\) operations, the total number of popped elements does not exceed the total number of Pushes, and the number of Pushes does not exceed \(m\).

Thus the total cost of the entire sequence is \(O(m)\), so the amortized cost of Push, Pop, and MultiPop is \(O(1)\).

An application may still experience large latency during a MultiPop that removes millions of elements. The amortized guarantee does not split that operation into multiple calls; it only proves that the total number of elements popped in the whole sequence is bounded.

## 5. Example: binary counter

One Increment on a binary counter can flip many bits. When the value has the form:

\[
01111111_2,
\]

the next increment produces:

\[
10000000_2.
\]

For a \(b\)-bit counter, this increment flips \(b\) bits, so the individual cost is \(\Theta(b)\).

However, in \(m\) increments starting from 0, the \(j\)-th bit flips only once every \(2^j\) increments. The total number of flips is bounded by:

\[
\sum_{j\ge0}\left\lfloor\frac{m}{2^j}\right\rfloor<2m.
\]

Therefore the total cost is \(O(m)\) and the amortized cost per Increment is \(O(1)\), while an individual Increment can still cost \(O(b)\).

## 6. What is guaranteed by an amortized bound?

Suppose every operation has non-negative cost and every sequence of length \(m\) satisfies:

\[
C(m)\le am+b.
\]

We can deduce several consequences about the **sum**:

- Total cost does not exceed linear in the number of operations.
- Average cost over the entire sequence is bounded by \(a+b/m\).
- If many operations are very expensive, their total cost must still fit within the linear budget.

But we cannot deduce:

- Every operation has worst-case \(O(1)\).
- All operations have nearly equal execution time.
- There are no latency spikes.
- The 95th or 99th percentile of latency is bounded by a constant.
- The system always meets an individual deadline for each request.

This is the core limitation of an amortized guarantee.

## 7. Can the number of occurrences of expensive operations be bounded?

One can derive a bound on the **number** of expensive operations, if "expensive" is clearly defined.

Suppose the total cost of \(m\) operations does not exceed \(am+b\). Let \(q\) be the number of operations with cost at least \(L>0\). Because costs are non-negative:

\[
qL\le C(m)\le am+b.
\]

Therefore:

\[
\boxed{q\le\frac{am+b}{L}.}
\]

For example, if the total cost does not exceed \(3m+10\), the number of operations costing at least 100 units does not exceed:

\[
\frac{3m+10}{100}.
\]

This result shows that the number of very expensive operations is limited relative to the sequence length. However, it still allows an expensive operation to occur at a critical moment. If per-request deadlines are strict, merely knowing that violations may be rare is not enough.

## 8. Amortized cost and tail latency

In online systems, users usually care about the time of individual requests. Metrics such as p50, p95, and p99 describe latency percentiles:

- p50: half of the requests have latency not exceeding this value.
- p95: 95% of the requests have latency not exceeding this value.
- p99: 99% of the requests have latency not exceeding this value.

A data structure with \(O(1)\) amortized cost can produce a latency distribution where most operations are very fast and some operations are noticeably slow. If array expansions or hash table rehashes are infrequent but each lasts a long time, p99 can still be affected depending on frequency and data size.

Amortized analysis does not directly give p99. To predict latency percentiles, one must model when expensive operations occur, the structure size at that time, hardware costs, and load distribution. Empirical measurement under representative load can provide additional information, but does not replace a worst-case proof when hard deadlines exist.

## 9. Distinguishing amortized, average-case, and worst-case

| Analysis type | Main guarantee | Needs a probability distribution? |
|---|---|---|
| Per-operation worst-case | Bounds the maximum cost of a single call | No |
| Amortized | Bounds total cost of every valid sequence of operations divided by operation count | No, if the structure and algorithm are deterministic |
| Average-case | Average cost over an input distribution | Yes |
| Expected amortized | Expectation of total cost or amortized cost when the algorithm uses randomness | Yes, over random choices |

For example, a doubling dynamic array can have \(O(1)\) amortized cost for every sequence of Appends without assuming appended elements are random. However, that does not turn the worst-case of a single Append into \(O(1)\).

A randomized algorithm can simultaneously have a sequence-level amortized guarantee and an expectation guarantee over random choices. In that case, the quantifier order must be stated clearly: whether the bound holds for every input sequence or only after taking expectation over internal randomness.

## 10. Why do real-time systems need a different guarantee?

A real-time system often must meet a deadline for each job. A slow operation can miss a deadline, causing:

- Dropped frames in audio/video processing.
- Network requests exceeding response limits.
- Industrial control cycles failing to finish on time.
- A high-priority task blocked by memory allocation or a lock.

Knowing only that total amortized cost is \(O(m)\) does not tell us whether a specific call will finish before its deadline.

For hard deadlines, one must consider the worst-case execution time (WCET) of each operation, including memory, synchronization, OS, and I/O costs if they lie on the execution path. An algorithmic bound in operation counts is a foundation, but is not automatically a real-time hardware bound.

## 11. What is deamortization?

**Deamortization** is a technique that converts a total/amortized guarantee into a per-operation work limit by spreading the expensive work across multiple operations.

Instead of waiting until the structure is full and copying everything at once, we begin moving data earlier and each operation moves only a bounded amount. The idea typically includes:

1. Identifying the event that causes a cost spike.
2. Starting preparation before the event must immediately complete.
3. Splitting the large job into small steps.
4. Performing a fixed number of steps in each normal operation.
5. Maintaining an intermediate representation so queries and updates stay correct during the transition.
6. Proving that the transition work finishes before the old structure can no longer serve new operations.

Not every data structure is easy to deamortize. Spreading copying can increase read, write, memory, and implementation complexity.

## 12. Illustrating deamortization of array expansion

For a doubling dynamic array, one design direction is to move data gradually from the old region to the new region:

- When expansion begins, allocate a new region of larger capacity.
- Keep the old region during the transition period.
- Maintain a pointer indicating the next position to move.
- Each Append operation moves a fixed number of old elements to the new region.
- The new element is written into the new region.
- When reading an index, check whether that index has already been moved to choose the region holding the right data.
- When all old elements have been moved, free the old region.

If the number of elements to move is \(n\) and at least \(n\) operations remain before the new region becomes full, moving one old element per operation can finish on time. In a specific design, moving more than one element per call may be needed to account for newly generated work.

This is only a sketch of the idea. A correct implementation must also handle:

- Append during the transition.
- Reading and writing elements not yet moved.
- Preserving element order.
- Multiple consecutive expansions.
- State when a transition is interrupted.
- Cost of allocating the new region.

If the allocator must initialize the entire memory region in one linear-cost step, allocation alone can still create a latency spike. For a tight time guarantee, one must include the allocation model or use a segmented representation that avoids a single large allocation.

## 13. Other ways to avoid spike operations

Depending on the data structure, one may choose:

- **Preallocation:** allocate expected capacity before entering the deadline-sensitive request path. Allocation still has a cost, but is shifted to a preparation phase.
- **Chunked storage:** store elements in small blocks, avoiding copying the entire array when growing capacity. In return, indexed access may need an extra mapping step.
- **Incremental rehashing:** move buckets gradually from an old hash table to a new one across multiple operations.
- **Background maintenance:** use a background thread to perform part of the maintenance work, if synchronization and resources are controlled.
- **Bounded batches:** limit the number of elements processed in a single call and leave the rest for the next call.
- **Immutable or persistent structures:** create new versions via structural sharing to avoid full copying, at the expense of node allocation and different access costs.

Each approach has its own trade-offs. One should not focus solely on reducing the worst-case of one operation while ignoring read cost, memory, synchronization, or total work.

## 14. What must deamortization prove?

A deamortized design must prove at least four things:

1. **Per-step work bound:** each operation performs at most \(K\) maintenance units, where \(K\) is a constant or the required bound.
2. **Progress:** after each operation, the amount of remaining work decreases fast enough.
3. **Timely completion:** before the old structure runs out of capacity or becomes unusable, the transition has finished.
4. **Correctness in intermediate states:** all queries and updates return the right result whether data resides in one region or two.

If one proves only that each operation copies one element without proving progress, the transition may never catch up with the rate of incoming data.

In addition, the bound \(K\) must include all synchronization work associated with the maintenance step, not only the main copy operation.

## 15. When should an amortized guarantee be kept?

Deamortization makes implementation more complex. If the application cares about overall throughput and tolerates some slow operations, a structure with an amortized guarantee is often a reasonable choice:

- Batch data processing.
- Background jobs without per-item deadlines.
- Interactive tasks that can tolerate occasional latency spikes.
- Measurable systems with throttling mechanisms when expensive operations occur.

If each operation must have a clear latency bound, such as in a control loop or a request path with hard deadlines, consider:

- Structures with better per-operation worst-case bounds.
- Deamortization with proofs of progress and per-step bounds.
- Preallocation and pre-preparation.
- Bounding input size to produce a useful WCET bound.

There is no single best choice for every application. The decision depends on latency requirements, throughput, memory, and implementation cost.

## 16. Empirical measurement and limits of averages

When measuring a data structure, recording only the average time across the entire benchmark can hide expensive operations. One should also collect:

- Time of individual operations or operation groups.
- Number of allocations, copies, and restructurings.
- p50, p95, p99, and the observed maximum value.
- Structure size at the moment expensive operations occur.
- Number of expansion or rehashing events.
- GC, lock, allocator, and I/O costs if present.

Measuring p99 does not prove an absolute worst-case bound. A very rare event might not appear in the benchmark. Conversely, amortized analysis does not accurately predict observed latency, because it usually counts operations in an abstract model.

A good evaluation combines:

1. Proving total cost or amortized cost.
2. Analyzing the worst-case of individual operations.
3. Measuring the latency distribution under representative load.
4. Checking system cost sources outside the algorithmic model.

## 17. Decision table by requirement

| Primary requirement | What to analyze | Design direction |
|---|---|---|
| Overall throughput | Total cost of the sequence | Amortized bound may be acceptable |
| Average latency | Load distribution and average cost | Measure average and model load |
| Low p99 | Frequency and size of expensive operations | Measure tail latency; reduce or spread spikes |
| Soft deadline | Practical worst-case and recoverability | Some controlled spikes may be acceptable |
| Hard deadline | Per-operation WCET and all dependent costs | Worst-case bound or proven deamortization needed |

## 18. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Seeing amortized \(O(1)\) and concluding each operation is \(O(1)\) | The amortized bound applies to the sequence total | Compute the individual worst-case of each operation |
| Using average cost to commit to a deadline | Average does not bound peaks | Analyze WCET or deamortize |
| Thinking one expensive operation invalidates an amortized proof | Total cost can still be linear | Check the sum over every sequence |
| Using p99 as an absolute guarantee | Rare events may not have appeared in the sample | Combine analysis and empirical measurement |
| Deamortizing without keeping intermediate representation correct | Queries may inconsistently read old or new data | Prove invariants throughout the transition |
| Counting only copied elements | Ignores allocation, locks, and index updates | Define a complete cost model |
| Splitting work without proving progress | Maintenance may fail to keep up with new data | Bound remaining work after each operation |
| Thinking every amortized structure needs deamortization | Adds unnecessary complexity | Choose according to actual latency requirements |

## 19. Procedure for evaluating an amortized guarantee

When reading or designing a data structure, ask in order:

1. **Which quantity is the bound about?** Total cost, amortized cost, expected cost, or per-operation worst-case?
2. **Over which sequences is it quantified?** Every valid sequence or only sequences under a probability distribution?
3. **Are there expensive operations?** Identify the exact trigger condition and individual cost.
4. **How often does the expensive cost occur?** Use invariants or accumulation relations to bound the sum.
5. **Does the application have per-operation deadlines?** If so, an amortized bound is insufficient.
6. **Is deamortization needed?** Identify which work can be spread out.
7. **What is the per-step bound after deamortization?** Count all computations, writes, allocations, and synchronization.
8. **Are intermediate states correct?** Check queries and updates during the transition.
9. **Does the model include system costs?** Allocators, GC, I/O, locks, and cache can affect latency.
10. **Do empirical measurements reflect the tail?** Record percentiles and the maximum value, not just the average.

## 20. Self-check exercises

### Exercise 1

A data structure has total cost at most \(4m+7\) for every sequence of \(m\) operations. Can we conclude that the worst-case of each operation is \(O(1)\)?

**Answer:** No. We can only conclude that the amortized cost per operation is at most \(4+7/m=O(1)\). An individual operation can still cost \(\Theta(m)\).

### Exercise 2

A doubling dynamic array has \(O(1)\) amortized Append cost. How much can an Append that triggers expansion cost when the array has \(n\) elements?

**Answer:** \(\Theta(n)\), because it must copy \(n\) old elements, in addition to allocating and writing the new element.

### Exercise 3

A single MultiPop pops \(n\) elements. Why does this not contradict the \(O(1)\) amortized cost of a Stack?

**Answer:** Each pushed element is popped at most once. The total number of elements popped in the sequence does not exceed the number of Pushes, so the total cost of the entire sequence is linear.

### Exercise 4

If the total cost of \(m\) operations does not exceed \(3m\), at most how many operations can have cost at least 100?

**Answer:** Let the number of such operations be \(q\). Then \(100q\le3m\), so \(q\le3m/100\).

### Exercise 5

A system requires every operation to complete within 2 ms. Is proving \(O(1)\) amortized cost enough to satisfy this requirement?

**Answer:** No. A per-operation worst-case bound under an appropriate time model is needed, including allocation, synchronization, and I/O if present. An amortized bound only limits the total cost.

### Exercise 6

What must deamortizing array expansion via incremental data movement prove besides the number of elements moved per call?

**Answer:** It must prove that the transfer finishes before the new region becomes full, that all queries and updates are correct during the transition state, and that allocation/synchronization costs also fall within the per-operation bound.

### Exercise 7

Does a low p99 latency prove there are no very slow worst-case operations?

**Answer:** No. p99 is a statistic over a sample or measured distribution; a rare event may not have appeared. For an absolute guarantee, worst-case analysis or a per-operation limiting mechanism is required.

## 21. Conclusion

An amortized guarantee limits the total cost of a sequence of operations and the average cost allocated to each operation. It does not bound the worst-case of an individual call, does not eliminate latency spikes, and does not automatically guarantee p99 or real-time deadlines.

A dynamic array may copy all elements in a single Append; MultiPop may pop the entire stack; a binary counter may flip many bits in a single Increment. These operations remain compatible with \(O(1)\) amortized cost because the total work of the sequence is linearly bounded. When an application needs per-operation latency limits, one must perform separate worst-case analysis or use deamortization to spread the work, while proving progress and correctness in all intermediate states.
