# Distinguishing amortized cost from average-case over input distributions

## Distinguishing amortized cost from average-case over input distributions

When analyzing an algorithm with multiple operations, the cost of each operation can vary greatly. Some operations take only a few steps, while occasionally an operation must do a lot of work due to the data state accumulated beforehand. If we only look at the maximum cost of an individual operation, we may evaluate the performance of the entire sequence too pessimistically. Conversely, if we take an average using an unstated input distribution, we may give a guarantee that does not match real data.

Amortized analysis and average-case analysis over input distributions can both produce an average cost per operation, yet they answer two different questions. Average-case analysis takes an expectation over a probabilistic model of the inputs or of a random process. Amortized analysis proves that the total cost of every valid sequence of operations is bounded, typically without needing to assume how the sequence of operations is sampled.

This lesson belongs to the **Amortized Analysis** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. When evaluating a data structure or an update algorithm, one must specify whether the cost is being averaged probabilistically or amortized over a sequence of operations.

After this lesson, learners can:

- Distinguish average-case cost over an input distribution from amortized cost over an operation sequence.
- Identify the random variable and probability distribution used in average-case analysis.
- Describe a valid operation sequence, data state, and actual cost of each operation.
- State an amortized guarantee as a total bound for all operation sequences.
- Explain why an operation can cost O(n) while its amortized cost remains O(1).
- Prove amortized bounds using the aggregate method, accounting method, and potential method.
- Analyze the append operation of a dynamic array and operations on a stack with multipop.
- Distinguish expectation over inputs, expectation over algorithmic randomness, and amortized guarantees.
- Combine probabilistic analysis with amortized analysis when an algorithm has randomness.
- Choose the right analysis model and interpret the limits of the result.

## 1. Cost of a single operation and cost of the entire sequence

An operation can be executed on a data structure already in a certain state. The cost of the operation depends not only on the operation name but also on that state.

For example, appending an element to the end of a dynamic array usually only writes one new slot. However, when the array is full, the append operation must allocate a larger memory region and copy all old elements. If the current capacity is n, a single append can cost Θ(n).

If we only examine the worst case of a single append, we conclude O(n). That conclusion is true for an individual operation, yet it does not describe well the cost of a long sequence of many appends. Large copies do not occur after every insertion; they only occur when the capacity is full.

We need to distinguish three quantities:

- Actual cost \(c_i\): the number of work units of the i-th operation in the current state.
- Maximum cost of a single operation: an upper bound for an individual execution.
- Amortized cost \(\hat c_i\): the cost assigned to operation i in a sequence analysis, such that the sum of assigned costs controls the total actual cost.

Amortized cost is an analysis tool. It does not necessarily equal the number of operations executed at runtime.

### 1.1. Operation sequence

Suppose a data structure starts in state \(D_0\), and then executes m operations:

\[
\sigma=(op_1,op_2,\ldots,op_m)
\]

After the i-th operation, the structure transitions to state \(D_i\). The actual cost of that operation is:

\[
c_i=c(op_i,D_{i-1})
\]

Total cost of the sequence:

\[
C(\sigma)=\sum_{i=1}^{m}c_i
\]

Amortized analysis seeks a bound A such that for every valid sequence of length m:

\[
C(\sigma)\le mA
\]

or more generally:

\[
C(\sigma)\le mA+B
\]

where B is a constant independent of the operation sequence. Then, the amortized cost per operation is bounded by O(A).

The key point is the quantifier “every valid sequence”. This guarantee does not require the sequence to be chosen randomly, uniformly, or according to a favorable distribution.

### 1.2. State changes the cost

Example with a stack:

- PUSH adds one element.
- POP removes one element.
- MULTIPOP(k) removes at most k elements.

PUSH usually has constant cost. POP also has constant cost. However, MULTIPOP(k) can remove very many elements at once, so its actual cost is O(k).

If there is a stack containing n elements, MULTIPOP(n) can cost Θ(n). However, each element is only inserted via PUSH once and removed at most once. A long sequence cannot execute arbitrarily many large MULTIPOPs without additional PUSHes.

This is the kind of state dependence that amortized analysis exploits.

## 2. Average-case analysis over input distributions

Average-case analysis assigns a probability distribution to inputs of the same size, and then computes the expected cost under that distribution.

Let X be the input space and \(P(x)\) be the probability that input x occurs. If the cost of the algorithm on x is T(x), the average cost is:

\[
\mathbb{E}[T]=\sum_{x\in X}P(x)T(x)
\]

provided the probabilities sum to 1.

The result depends on P. If the distribution changes, the expected cost can also change.

### 2.1. Example: linear search

An array has n distinct elements. We search for key x by scanning from left to right and stopping when found.

If x is equally likely to be at any position from 1 to n, the expected number of comparisons when x is guaranteed to exist is:

\[
\mathbb{E}[C]
=\frac{1}{n}\sum_{i=1}^{n}i
=\frac{n+1}{2}
\]

Therefore, the average-case cost is Θ(n).

If the key usually appears near the front of the array, the expectation can be smaller. If the key usually appears near the end or often does not exist, the cost can approach n comparisons.

The same algorithm and the same size n with different key position distributions yield different average-case results.

### 2.2. The distribution must be stated explicitly

A statement such as “linear search takes n/2 comparisons on average” is only meaningful when stating appropriate assumptions, such as that the key is guaranteed to exist and its position is uniformly distributed.

If the probability that the key is at position i is \(p_i\), with the \(p_i\) summing to 1, then:

\[
\mathbb{E}[C]=\sum_{i=1}^{n}i p_i
\]

There is no reason for this result to equal (n+1)/2 if the \(p_i\) are non-uniform.

If the key might not exist, one must add the failure case and its corresponding probability. The failure case usually scans all n elements.

### 2.3. Average is not a bound for all inputs

If the expectation is O(n), there can still exist a specific input causing the algorithm to cost Θ(n), or a rare but very expensive group of inputs. Expectation does not eliminate bad cases; it weights them by probability.

A good average-case analysis needs to answer:

- Which cases make up the input space?
- Which inputs are considered to have the same size?
- What is the probability distribution?
- Does the randomness come from the data, from the algorithm, or from both?
- Which use cases is the expected result used to predict?

## 3. Amortized analysis over operation sequences

Amortized analysis does not start by assigning probabilities to inputs. Instead, we examine a valid sequence of operations and prove that the total cost of the sequence has a bound.

For a sequence \(\sigma\) of m operations, we want to prove:

\[
\forall \sigma\text{ valid},\quad
\sum_{i=1}^{m}c_i\le mA+B
\]

If B is a constant, the average cost per operation in the sequence does not exceed A plus a quantity that decreases as 1/m.

### 3.1. One expensive operation does not break the amortized guarantee

Suppose a sequence has 100 operations. One operation might cost 100 units, while the other 99 operations each cost only one unit. The total cost is 199, meaning the actual average cost is 1.99 units per operation.

An amortized bound can assign each operation a fixed level, such as 3 units, as long as the sum of assigned costs suffices to pay the total actual cost.

That does not mean the 50th operation actually runs in 3 units. It can consume work that was “accumulated” or prepaid by earlier operations.

### 3.2. No distribution assumption needed

An amortized proof holds for all valid sequences, including sequences chosen intentionally to be adversarial.

For example, if a dynamic array doubles its capacity each time it is full, the O(1) amortized bound for append still holds even if the user knows the exact times the array will fill up and deliberately executes operations at those times.

However, this guarantee applies to operation sequences within the analyzed model. If the operations differ, the allocation rule differs, or the actual costs differ, a new proof is required.

### 3.3. Amortized cost is not per-operation runtime

One must avoid the misconception that every actual operation costs at most \(\hat c_i\). A single resize of a dynamic array can copy millions of elements, even though the amortized cost assigned to append is constant.

The meaning of the guarantee is that the total actual cost of the entire sequence does not exceed the total amortized budget, after accounting for the initial conditions of the proof.

## 4. Direct comparison of the two analysis approaches

| Criterion | Average-case over input distribution | Amortized analysis |
|---|---|---|
| Averaging subject | Inputs or random variables | Operations within a sequence |
| Basis | Explicitly stated probability distribution | State structure and sequence constraints |
| Question | What is the expected cost on data under the model? | How is the total cost of any valid sequence bounded? |
| Needs an input distribution? | Yes | Not necessarily |
| Can an individual operation be very expensive? | Yes | Yes |
| Guarantee for every input? | No, unless a separate bound exists | Total guarantee for every valid sequence if proved from worst-case bounds |
| Example | Linear search with uniformly distributed target position | Dynamic array append, MULTIPOP on a stack |
| Typical result | Expectation \(\mathbb{E}[T]\) | Total bound \(C(\sigma)\le mA+B\) |

### 4.1. Both results can hold simultaneously

A data structure can have both an average-case analysis and an amortized analysis.

For example, a hash table may have O(1) expected lookup time under assumptions about the hash function and key distribution. If the table automatically expands when the load factor exceeds a threshold, an insertion can also incur a large per-operation rehashing cost, yet the expansion cost can be O(1) amortized over a sequence of insertions.

The two proofs address two different sources of cost:

- Expected O(1) for finding a bucket or handling collisions under probabilistic assumptions.
- Amortized O(1) for rehashing cost distributed across many insertions.

One must not combine them into an O(1) worst-case guarantee without proving that.

## 5. Amortized analysis via the aggregate method

The aggregate method directly proves the total cost of a sequence of m operations. If:

\[
C(\sigma)\le f(m)
\]

then the average amortized cost per operation is bounded by:

\[
\frac{f(m)}{m}
\]

This method is often simple when we can count the total number of times a unit of work occurs across the entire sequence.

### 5.1. Steps to follow

1. Identify the allowed set of operations and the initial state.
2. Let m be the number of operations in the sequence.
3. Determine the actual cost of each operation type.
4. Count how many times expensive events can occur.
5. Use sequence constraints to bound the total number of events.
6. Sum the costs and derive a bound in terms of m.
7. Divide by m to interpret the amortized cost per operation.

There is no need to allocate a budget to each individual operation in this method. What matters is proving the total.

### 5.2. Example: stack with MULTIPOP

Consider a stack supporting three operations:

- PUSH(x): add x to the top.
- POP(): remove one element from the top if the stack is non-empty.
- MULTIPOP(k): remove at most k elements from the top, stopping when the stack is empty.

Assume the cost of pushing or popping one element is constant. When MULTIPOP removes r elements, the cost is O(r+1), including the termination check cost.

A single MULTIPOP operation can take O(n) if the stack has n elements.

### 5.3. Counting total element removals

Consider any sequence of m operations. Let P be the number of PUSH operations and R be the total number of elements removed by POP and MULTIPOP.

Each removed element must have been placed into the stack earlier by a PUSH operation. An element cannot be removed twice without being pushed again.

Therefore:

\[
R\le P\le m
\]

The total cost of the sequence consists of:

- O(m) for the fixed cost of each operation call.
- O(P) for the PUSH operations.
- O(R) for the removed elements.

Since both P and R do not exceed m:

\[
C(\sigma)=O(m)
\]

Hence, the amortized cost per operation is O(1), even when a single MULTIPOP can cost O(n).

### 5.4. Why can't a sequence have too many expensive MULTIPOPs?

After a MULTIPOP removes all existing elements, a subsequent MULTIPOP cannot remove any more elements without intervening PUSHes.

To remove r elements, the sequence must have at least r prior PUSHes to create them. The work of removing elements is therefore bounded by the number of insertions.

This is a relationship between operations in the sequence, not a probability that a MULTIPOP removes few elements.

### 5.5. A concrete bound

If we count each operation call as having a fixed cost of at most a and each element processed as having a cost of at most b, then:

\[
C(\sigma)\le am+bP+bR
\]

Since P ≤ m and R ≤ m:

\[
C(\sigma)\le(a+2b)m
\]

Thus the average cost per operation does not exceed a+2b in this cost model.

The exact constant bound depends on how empty checks and pointer updates are counted. The asymptotic bound O(m) does not depend on those coefficients.

## 6. Important example: appending to a dynamic array

A dynamic array maintains a contiguous memory region of size capacity. When the number of elements reaches capacity, the next append operation must allocate a new larger region and copy the existing elements.

Assume:

- Initially the array has capacity 1.
- When full, capacity is doubled.
- Each write or copy of an element costs O(1).
- Only append sequences are considered, without deletion or shrinking yet.

A normal append costs O(1). An append that increases the array capacity from k to 2k may copy k elements and write the new element, costing Θ(k).

### 6.1. The resizes

The capacities are successively:

\[
1,2,4,8,16,\ldots
\]

If m appends are performed, the number of resizes is O(log m). The number of elements copied across all resizes is bounded by:

\[
1+2+4+\cdots+2^j
\]

with \(2^j<m\). The geometric sum:

\[
1+2+\cdots+2^j=2^{j+1}-1<2m
\]

Therefore, the total number of copied elements is less than 2m. In addition, m appends write m new elements.

Total cost:

\[
C(m)=O(m)+O(m)=O(m)
\]

It follows that the amortized cost of one append is:

\[
\frac{C(m)}{m}=O(1)
\]

### 6.2. A single append can still be O(n)

When the array has n elements and is full, the next append can copy n elements. The worst-case bound of an individual operation remains O(n).

The O(1) amortized result only says that the total cost of m appends is O(m), not that every append takes constant time.

### 6.3. Concrete capacity example

Start with capacity = 1 and append 9 elements:

| Append # | Capacity before operation | Action | Old elements to copy |
|---:|---:|---|---:|
| 1 | 1 | Write directly | 0 |
| 2 | 1 | Expand to 2, then write | 1 |
| 3 | 2 | Expand to 4, then write | 2 |
| 4 | 4 | Write directly | 0 |
| 5 | 4 | Expand to 8, then write | 4 |
| 6 | 8 | Write directly | 0 |
| 7 | 8 | Write directly | 0 |
| 8 | 8 | Write directly | 0 |
| 9 | 8 | Expand to 16, then write | 8 |

The total number of old elements copied is 1+2+4+8 = 15. The total number of new element writes is 9. Total work is linear in 9, even though the 9th append has a much larger cost than a typical append.

### 6.4. Growth factor affects the bound

If capacity grows by a fixed factor g > 1 instead of doubling, the copies have sizes:

\[
1,g,g^2,\ldots,g^j
\]

The geometric sum is bounded by a constant times the final capacity, so the total cost of m appends remains O(m) for fixed g.

The factor g affects the time constant and the amount of spare memory:

- g close to 1: less wasted memory, but resizes more frequently.
- large g: fewer resizes, but may hold more unused capacity.

If g approaches 1 as a function of input size, one cannot automatically apply the same proof as for a fixed factor.

## 7. Three methods for proving amortized bounds

The three common methods are:

1. Aggregate method.
2. Accounting method.
3. Potential method.

All three can prove the same total bound, but they organize the argument differently.

| Method | Idea | Key question |
|---|---|---|
| Aggregate | Directly sum the cost of the whole sequence | What limits the total amount of expensive work? |
| Accounting | Pre-collect or allocate credits to operations | Which cheap operations accumulate enough credit to pay expensive ones? |
| Potential | Assign a value to the structure's state | How does the operation change the amount of latent work? |

### 7.1. When to use which method?

- Use aggregate when it is easy to count the total number of times an element is processed.
- Use accounting when one can intuitively describe some operations prepaying for future operations.
- Use potential when the state has a quantitative measure representing accumulated work or ability to pay for later work.

A good proof must show clearly why credits are non-negative or why the final potential cannot break the total bound.

## 8. The accounting method

The accounting method assigns each operation an amortized cost \(\hat c_i\). If the amortized cost is greater than the actual cost, the difference is kept as credit. If the actual operation is more expensive, it spends previously accumulated credit.

Let:

- \(c_i\): actual cost of operation i.
- \(\hat c_i\): amortized cost assigned to operation i.
- \(credit_i\): total credit remaining after operation i.

A simple accounting model is:

\[
credit_i=credit_{i-1}+\hat c_i-c_i
\]

To prove the total bound, we must ensure:

\[
credit_i\ge0
\]

for all i in every valid sequence.

Then, summing the equations:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i-credit_m+credit_0
\]

If initial credit equals 0 and final credit is non-negative:

\[
\sum_{i=1}^{m}c_i\le\sum_{i=1}^{m}\hat c_i
\]

If each amortized cost does not exceed A, the total actual cost does not exceed mA.

### 8.1. Accounting example for the stack

Consider PUSH and POP, with a cost of one unit for each element added or removed.

We assign:

- PUSH has amortized cost 2.
- POP has amortized cost 0, aside from a constant check cost if counted by the model.
- Each PUSH pays 1 unit for the current push and stores 1 credit on the newly added element.

When an element is removed by POP or MULTIPOP, the credit on that element is used to pay the removal cost.

Each element:

1. Is PUSHed once and creates one credit.
2. Can be removed at most once.
3. Cannot be removed again without being PUSHed again.

Therefore, credit is non-negative. Total assigned cost is at most 2 per PUSH plus a constant per operation call.

If initialization, checks, and loop control costs are counted, one can assign an additional constant per operation. The bound remains O(1) amortized.

### 8.2. Per-element credit example

Suppose we execute:

    PUSH(A)
    PUSH(B)
    PUSH(C)
    MULTIPOP(2)
    POP()

After three PUSHes, each element has one reserved credit:

| Element | Remaining credit |
|---|---:|
| A | 1 |
| B | 1 |
| C | 1 |

MULTIPOP(2) removes C and B, using each element's credit to pay its removal cost. The next POP removes A and uses A's remaining credit.

No removal operation needs to borrow credit from the future. This proves the total assigned budget suffices for the entire sequence.

### 8.3. Accounting example for a dynamic array

For a doubling array, we can assign a fixed credit to each normal append. Part of the credit pays the cost of writing the new element; the remainder is kept to pay copying work when the array fills up.

There are multiple exact ways to allocate depending on the operation-counting model. An accounting proof must state:

- Which elements or which state the credit is attached to.
- On resize, which credits are used to pay for each copy.
- After resize, whether remaining credit suffices to maintain the invariant.

If one cannot point out where credit is stored and how it is spent, the argument is only intuition, not yet a complete accounting proof.

## 9. The potential method

The potential method assigns a non-negative number \(\Phi(D)\) to state D of the data structure. Potential represents the amount of accumulated work or resources available for future operations.

For the i-th operation transitioning from \(D_{i-1}\) to \(D_i\), the amortized cost is defined as:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

In other words:

- If the operation increases the potential, the amortized cost is greater than the actual cost; the increase is viewed as accumulation.
- If the operation decreases the potential, the amortized cost is less than the actual cost; the operation uses what was accumulated.

### 9.1. Telescoping sum

Summing amortized costs over m operations:

\[
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+
\sum_{i=1}^{m}(\Phi(D_i)-\Phi(D_{i-1}))
\]

The potential terms cancel in a telescoping manner:

\[
\sum_{i=1}^{m}\hat c_i
=
C(\sigma)+\Phi(D_m)-\Phi(D_0)
\]

It follows that:

\[
C(\sigma)=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m)
\]

If \(\Phi(D_m)\ge0\) and initial potential \(\Phi(D_0)=0\), we have:

\[
C(\sigma)\le\sum_{i=1}^{m}\hat c_i
\]

Therefore, if each amortized cost is bounded by A, the total actual cost does not exceed mA.

### 9.2. Conditions for choosing a potential function

A useful potential function needs to:

- Be well-defined on all reachable states.
- Usually be non-negative.
- Have a known initial value, usually chosen as 0.
- Change in a way that reflects work that may arise in the future.
- Make the amortized cost of each operation type easy to bound.

Simply picking a function that looks related to the structure's size is not enough. One must compute the difference \(\Phi(D_i)-\Phi(D_{i-1})\) accurately for each operation.

## 10. Potential of the stack

For the stack, choose the potential equal to the current number of elements:

\[
\Phi(D)=size(D)
\]

The potential is non-negative and initially equals 0 if the stack is empty.

Assume:

- PUSH has actual cost 1.
- POP has actual cost 1 when removing an element.
- MULTIPOP(k) has actual cost r if it removes r elements; a constant can be added for the call.

### 10.1. PUSH

PUSH increases the size by one:

\[
\Delta\Phi=+1
\]

Amortized cost:

\[
\hat c=1+1=2
\]

One unit pays the current operation, and one unit is accumulated in the potential.

### 10.2. POP

If POP removes one element, the size decreases by one:

\[
\Delta\Phi=-1
\]

Amortized cost:

\[
\hat c=1-1=0
\]

If one unit of control cost is also counted, the amortized cost is a constant.

### 10.3. MULTIPOP

If MULTIPOP removes r elements:

\[
\Delta\Phi=-r
\]

The actual cost of processing the elements is r. Therefore:

\[
\hat c=r-r=0
\]

If a fixed call cost is added, the amortized cost remains O(1).

This result shows that MULTIPOP can cost O(r) in a single run, yet the amortized cost remains O(1) per call because the stack's potential decreases correspondingly.

## 11. Potential of a doubling dynamic array

We can prove append has O(1) amortized cost using the potential method.

Let:

- n: current number of elements.
- C: capacity of the array.
- The array starts with capacity = 1 and n = 0.
- When full, capacity doubles.
- The cost of writing or copying one element is 1.

Choose the potential function:

\[
\Phi(D)=2n-C+1
\]

For states reachable under the stated doubling rule, the potential is non-negative and the initial state has potential 0.

### 11.1. Append without resizing

If n < C, append writes the new element:

- Actual cost \(c=1\).
- Size increases by one.
- Capacity stays the same.

Therefore:

\[
\Delta\Phi=2
\]

Amortized cost:

\[
\hat c=1+2=3
\]

### 11.2. Append that fills the array and must resize

If n = C, append must:

1. Allocate a new array of capacity 2C.
2. Copy C old elements.
3. Write the new element.

Under the cost model, the actual cost:

\[
c=C+1
\]

Before the operation:

\[
\Phi_{\mathrm{before}}=2C-C+1=C+1
\]

After the operation, size is C+1 and capacity is 2C:

\[
\Phi_{\mathrm{after}}=2(C+1)-2C+1=3
\]

Therefore:

\[
\Delta\Phi=3-(C+1)=2-C
\]

Amortized cost:

\[
\hat c=(C+1)+(2-C)=3
\]

Both normal append and resize-causing append have an amortized cost of at most 3 under this model.

### 11.3. Conclusion

For m appends:

\[
\sum_{i=1}^{m}\hat c_i\le3m
\]

The final potential is non-negative and initially 0, so:

\[
C(\sigma)\le3m
\]

Therefore, append has O(1) amortized cost.

The factor 3 depends on how costs are counted and the chosen potential function. What matters is that there exists a constant independent of m to bound the total cost.

## 12. Comparing the three methods on the same example

Consider a stack with PUSH, POP, and MULTIPOP.

| Proof method | Argument |
|---|---|
| Aggregate | Total number of popped elements does not exceed total number of PUSHes |
| Accounting | Each PUSH accumulates credit to pay for the corresponding element removal |
| Potential | Choose \(\Phi=size\); PUSH increases potential, POP and MULTIPOP decrease potential |

All three yield a total bound of O(m) for m operations, hence O(1) amortized per operation.

### 12.1. Different strengths

- Aggregate is concise when total work is easy to count.
- Accounting intuitively explains the source of credit paying for expensive operations.
- Potential has a general algebraic form and easily extends to structures with multiple state components.

### 12.2. Not necessary to use all three

A problem only needs one correct and clear proof. Presenting all three can be useful for deep understanding or comparison, but does not make the asymptotic bound stronger if the assumptions are the same.

## 13. Role of the worst case in amortized analysis

Amortized analysis often uses the worst-case actual cost of each operation in the corresponding state, and then proves the sum of the sequence is bounded. Thus, it can provide a strong guarantee without probability.

For example, with dynamic array append:

- A resize operation can copy many elements.
- We do not assume resize operations are rare according to a probability distribution.
- We prove that the number of elements copied across the entire append sequence is O(m).

Even if a user knows when resizes happen and intentionally acts right at those moments, total work remains bounded.

### 13.1. Adversarial sequences

An adversarial sequence is a sequence chosen to inflict high cost on the algorithm. If an amortized proof holds for all valid sequences, adversarial sequences are also covered by the guarantee.

This differs from average-case analysis, where a very expensive sequence may have small probability and not raise the expectation much.

### 13.2. Amortized bounds do not eliminate per-operation worst-case bounds

Both should be reported when important:

| Quantity | Doubling dynamic array append |
|---|---|
| Worst-case cost of one append | O(n) |
| Amortized cost of append | O(1) |
| Total cost of m appends | O(m) |
| Capacity memory after m appends | O(m) |

A system with strict per-operation latency requirements still needs to care about expensive resizes. A good amortized bound does not guarantee every operation has low latency.

## 14. Average-case and amortized analysis in hash tables

A hash table is a useful example because it can require both types of analysis.

Suppose a hash table uses chaining or open addressing and automatically increases capacity when the load factor exceeds a threshold.

There are at least two sources of cost:

1. Finding a bucket or probing slots due to collisions.
2. Expanding the table and redistributing elements.

### 14.1. Expectation due to hash distribution

If the hash function distributes keys appropriately and the load factor is controlled, the expected number of elements to inspect in a bucket or the expected number of probes can be O(1).

This is an expected-case analysis under probabilistic assumptions on the hash function or keys.

If the hash function is bad or data is chosen to create collisions, lookup time can rise to O(n) in the worst case of some implementations.

### 14.2. Amortization due to rehashing

When the table reaches the load threshold, it creates a new table and reinserts the old elements. An insertion that triggers rehashing can cost O(n).

If capacity grows by a fixed factor greater than 1, the total number of elements moved across multiple rehashes can be linearly bounded in the number of insertions. Thus, the rehashing cost is amortized to O(1) per insertion.

### 14.3. Combining the two results

A conditional phrasing is:

- Collision handling cost: O(1) expected under hashing assumptions.
- Expansion cost: O(1) amortized over an insertion sequence.
- If a conclusion about overall expected amortized cost is needed, one must combine the two models and clearly state both the probabilistic assumptions and the capacity growth policy.

One must not conclude hash table operations are always O(1) in all cases merely because both separate analyses have a constant result.

## 15. Algorithmic randomness and input randomness

An algorithm can use internal randomness even when the input is fixed. This creates another source of probability distinct from the data distribution.

For example, randomized quicksort chooses pivots randomly. For a fixed input array, the running time is a random variable over the pivot choices.

There are three models to distinguish:

1. **Average over inputs:** input x is drawn from distribution P; the algorithm may be completely deterministic.
2. **Expectation over a randomized algorithm:** input is fixed; internal random choices create a random variable for cost.
3. **Combined expectation:** both input and random choices vary under probabilistic models.

If an algorithm has cost T(x,r), where x is the input and r is internal randomness, the combined expectation can be written:

\[
\mathbb{E}_{x,r}[T(x,r)]
\]

One must state which variables are being averaged over and which are fixed.

### 15.1. Can amortized analysis apply to randomized algorithms?

Yes. If each operation has a random cost, we can analyze the total cost in expectation, or find an amortized bound for all possible random outcomes.

Two different goals:

- A deterministic amortized bound for all sequences and all random outcomes is a strong guarantee.
- An expected amortized bound only bounds the expectation of total cost under a probabilistic model.

When presenting, one must specify the type of guarantee.

## 16. Distinguishing types of “average”

In practice, the word “average” is often used for many different quantities.

### 16.1. Empirical average

Running a program on a dataset measures average time. The result depends on the dataset, number of runs, environment, and sampling method.

This is empirical evidence; it does not by itself prove an asymptotic bound or a guarantee for all sequences.

### 16.2. Average over a theoretical distribution

We define P(x), compute \(\mathbb{E}[T]\), and prove a bound. This is probabilistic analysis with an explicit model.

### 16.3. Amortized average

We divide the total actual cost of a sequence by the number of operations, and prove that bound for every valid sequence. There is no expectation over an input distribution.

### 16.4. Expected running time of a randomized algorithm

We fix the input and take the expectation over internal random choices of the algorithm.

| Phrase | Source of average | Needs a probabilistic model? |
|---|---|---|
| Empirical average | Measured run samples | Has a sampling procedure, not necessarily a theoretical model |
| Average-case | Input distribution | Yes |
| Expected running time | Random variables of the algorithm or data | Yes |
| Amortized cost | Operation sequence and state | Not necessarily |

## 17. How to state an amortized result accurately

A result should state completely:

- The data structure and initial state.
- The allowed operations.
- The cost model for each operation.
- The total bound in terms of sequence length.
- Whether or not there are randomness assumptions.
- The amortized cost per operation.
- The individual worst-case bound if there are expensive operations.

Example of a good statement:

“For a dynamic array starting with capacity equal to 1 and doubling when full, any sequence of m appends performs a total of O(m) element writes and copies. Therefore append has O(1) amortized cost, even though an append that triggers expansion can cost O(n). The result does not depend on any input distribution.”

This statement specifies the structure, sequence, total bound, and limitation of the per-operation bound.

### 17.1. Incomplete statement

“Append is O(1) on average” is not clear enough. The reader does not know:

- Average over what distribution?
- Is it the expected cost of one append?
- Is it the amortized cost over an append sequence?
- By what rule does the array increase capacity?
- Is copying cost included?

Using accurate terminology prevents readers from mistaking an amortized guarantee for a probabilistic assumption.

## 18. Limitations of amortized analysis

Amortized analysis is powerful, but it does not answer every performance question.

### 18.1. Does not guarantee per-operation latency

If an operation requires O(n), an O(1) amortized bound does not make that operation run in O(1) real time. Applications with per-request deadlines must consider the single-operation worst-case bound or use structures with suitable latency bounds.

### 18.2. Depends on the valid sequence model

A proof for append-only sequences does not automatically apply to sequences with append, delete, shrink, and reallocation if the capacity-change policy differs.

One must analyze all operation types and all possible state transitions.

### 18.3. Constant factors still matter

Two structures may both be O(1) amortized, yet one may copy more bytes, allocate more often, or use more memory. Asymptotic notation ignores constant factors and system overhead.

### 18.4. Does not replace benchmarking

Amortized analysis proves the trend of total cost with sequence size. Empirical measurement reveals constant factors, cache misses, allocation times, and environmental effects.

## 19. Combining amortized analysis with probabilistic analysis

An algorithm can have both state-dependent costs and random choices.

In that case, it may be necessary to prove:

\[
\mathbb{E}[C(\sigma)]\le mA+B
\]

with the expectation over defined random choices. This is an expected bound for total sequence cost.

If one can prove more strongly that:

\[
C(\sigma,r)\le mA+B
\]

for every valid sequence and every random outcome r, then one has a deterministic bound without needing to take expectations.

### 19.1. An expected bound is not a high-probability bound

From a small expectation, one cannot automatically conclude every run is fast or the probability of exceeding a threshold is very low. To obtain a high-probability guarantee, additional tools such as Markov's inequality, Chernoff bounds, or concentration arguments matching the assumptions are needed.

Amortized analysis and probabilistic analysis can complement each other, but each conclusion must preserve its proper type of guarantee.

## 20. Procedure for choosing an analysis method

When encountering an algorithm with some unusually expensive operations, ask in order:

1. Does the operation's cost depend on the prior state?
2. Is there a valid operation sequence whose total work can be counted directly?
3. Is there an element or unit of work created only once and consumed at most once?
4. Can credits be assigned to pay for future expensive operations?
5. Can a non-negative potential be defined on the state?
6. If averaging over data is desired, what is the specific input distribution?
7. If the algorithm has internal randomness, over which random variable is expectation taken?
8. Is a total bound over all sequences, an expected bound, or a high-probability bound needed?
9. Does the user care about per-operation latency or total sequence throughput?
10. Is empirical measurement needed to determine constant factors and memory cost?

### 20.1. Decision diagram

    Start
       |
       v
    Does cost depend on state and operation sequence?
       |
       +-- Yes --> Can total work be bounded over all sequences?
       |              |
       |              +-- Yes --> Amortized analysis
       |              |
       |              +-- Unclear --> Identify state invariants and constraints
       |
       +-- No ---> Is there an input distribution or source of randomness?
                      |
                      +-- Yes --> Average-case / expected analysis
                      |
                      +-- No ---> Worst-case analysis

In many problems, multiple branches may be needed at once. For example, a hash table requires expected-case analysis for collisions and amortized analysis for rehashing.

## 21. Common mistakes

1. **Calling O(1) amortized O(1) for each operation.** A single resize can still cost O(n).
2. **Using average-case without stating a distribution.** An average result lacks full meaning without a probabilistic model.
3. **Assuming amortized requires random inputs.** Amortized bounds can hold for every valid sequence.
4. **Dividing a large cost by the number of operations without proof.** One must show why the total cost of every sequence is bounded.
5. **Forgetting the initial state.** The potential method must account for \(\Phi(D_0)\).
6. **Using a negative potential without handling the initial constant.** Conditions must be ensured to deduce the total bound.
7. **Accumulating credit without proving credit is non-negative.** Otherwise one may have spent a budget not yet earned.
8. **Counting an element as removed multiple times.** For a stack, each removal needs a prior PUSH.
9. **Confusing amortized cost with empirically measured time.** Amortized cost is a proof tool, not individual runtime.
10. **Combining expectation and amortized into an unconditional conclusion.** One must clearly state which part relies on probability and which relies on the sequence.
11. **Ignoring other operations in the sequence.** A proof for append does not automatically cover delete or shrink.
12. **Not counting control costs.** Checks and calls can add constants, though without changing the asymptotic order.
13. **Inferring worst-case latency from an amortized bound.** A sequence total bound does not limit each operation individually.
14. **Not stating the cost model.** One must clearly state how copying an element, allocating, or updating is counted.

## 22. Self-check exercises

### Exercise 1: Linear search

A key is guaranteed to be in an n-element array and its position is uniformly distributed. What is the expected number of comparisons?

**Answer:**

\[
\mathbb{E}[C]=\frac{1+2+\cdots+n}{n}=\frac{n+1}{2}
\]

The result relies on the assumption of a uniformly distributed position.

### Exercise 2: Changing the distribution

If the key in linear search is always at the end of the array, what is the number of comparisons?

**Answer:**

The algorithm must inspect all n elements, so the cost is n. The result differs from the uniform case because the input distribution changed.

### Exercise 3: Stack MULTIPOP

A sequence has m PUSH, POP, and MULTIPOP operations. Why does the total number of removed elements not exceed the number of PUSHes?

**Answer:**

Each removed element must have been placed into the stack earlier, and one PUSH only creates one element that can be removed once. Therefore, the total number of removed elements does not exceed the number of PUSHes.

### Exercise 4: Total bound of the stack

If the total number of PUSHes is P and the total number of removed elements is R, with P,R ≤ m, what order is the total sequence cost?

**Answer:**

The cost consists of O(m) call cost, O(P) push cost, and O(R) removal cost. Since P,R ≤ m, the total is O(m), hence O(1) amortized per operation.

### Exercise 5: Dynamic array append

An array doubles its capacity. Why is the total number of copied elements after m appends O(m)?

**Answer:**

The copies have sizes 1, 2, 4, ..., 2^j with 2^j < m. The geometric sum is less than 2m, so total copying is linear in m.

### Exercise 6: Cost of one append

An array currently has n elements and is full. How much can the next append cost?

**Answer:**

If it must allocate a new array and copy all n old elements, the cost is Θ(n), plus a constant cost to write the new element.

### Exercise 7: Aggregate method

What does the aggregate method require proving?

**Answer:**

Directly proving that the total actual cost of every valid sequence of m operations is bounded by a function f(m), and then dividing by m to obtain the average amortized cost.

### Exercise 8: Accounting credit

In the accounting method, why must we prove that credit is always non-negative?

**Answer:**

Non-negative credit guarantees that expensive operations have been paid by the budget accumulated from earlier or current operations. If credit is negative, the proof has spent a budget not yet created.

### Exercise 9: Potential formula

With potential \(\Phi(D_i)\), what is the amortized cost formula for operation i?

**Answer:**

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Increasing potential increases the assigned cost; decreasing potential allows using what was accumulated.

### Exercise 10: Stack potential

Choose \(\Phi(D)=size(D)\). PUSH has actual cost 1. What is the amortized cost of PUSH?

**Answer:**

PUSH increases size by one, so \(\Delta\Phi=1\). The amortized cost is 1+1=2.

### Exercise 11: Distinguishing guarantees

A proof shows that append has O(1) amortized. Can we conclude every append is O(1) in the worst case?

**Answer:**

No. An append causing a resize can still copy n elements and cost O(n). The proof only bounds the total cost over an append sequence.

### Exercise 12: Hash table

In a self-resizing hash table, what two sources of cost do O(1) expected lookup and O(1) amortized insertion refer to?

**Answer:**

O(1) expected lookup addresses collision cost under hashing assumptions. O(1) amortized insertion distributes rehashing cost over an insertion sequence. One must keep the two assumptions separate and not automatically deduce an O(1) worst-case bound.

### Exercise 13: Expectation over algorithm

An algorithm chooses pivots randomly, while the input is fixed. Over which source is the expected time taken?

**Answer:**

The expectation is taken over the algorithm's random pivot choices. This is expectation over internal randomness, not average-case over an input distribution.

### Exercise 14: Choosing a method

A structure has a deletion operation that can delete multiple items, yet each item is only created by one insertion and deleted at most once. Which methods can prove a linear total cost?

**Answer:**

The aggregate method can count each item as added and deleted at most once. The accounting method can assign credit upon insertion; the potential method can use the current number of items as the potential.

## 23. Procedure for writing an analysis conclusion

When presenting the performance of an operation or data structure, write in sequence:

1. Identify the input size and initial state.
2. State the worst-case cost of an individual operation.
3. If using average-case, state the probability distribution and random variable.
4. If using amortized analysis, state the valid operation sequence and number of operations m.
5. Prove the total bound via aggregate, accounting, or potential.
6. State the amortized cost per operation.
7. Keep the per-operation worst-case bound and sequence total bound separate.
8. If there is internal randomness, specify which source expectation is taken over.
9. Clearly state assumptions about allocation, copying, collisions, or memory cost.
10. Compare the results against the application's latency and throughput requirements.

### 23.1. Statement templates

A clear conclusion can follow these templates:

- “In the input model ... with distribution ..., the expected cost is ...”
- “For any valid sequence of m operations starting from state ..., the total cost does not exceed ...; therefore the amortized cost is ...”
- “An individual operation can still cost ..., so the amortized bound is not a per-operation latency bound.”
- “The expected result depends on assumption ..., whereas the amortized result requires no probability distribution ...”

## 24. Conclusion on amortized and average-case over input distributions

Average-case analysis over input distributions computes expected cost based on a probabilistic model. The result depends on how inputs are sampled; the same algorithm can have different average costs under different distributions. If the algorithm uses internal randomness, one must distinguish expectation over data from expectation over the algorithm's random choices.

Amortized analysis examines total cost over a valid sequence of operations. It proves that even though some individual operations are very expensive, those operations cannot occur too frequently or must be prepared by earlier operations. The result often takes the form of O(m) total cost, yielding O(1) amortized per operation, without assuming the sequence is drawn from a favorable distribution.

The three methods—aggregate, accounting, and potential—provide different ways to prove the same kind of guarantee. When reporting results, keep the single-operation worst-case bound, the sequence amortized bound, and the probabilistic expectation separate. This distinction helps accurately assess single-operation latency, sequence throughput, and dependence on real data.

