# Aggregate method and bounding total sequence cost

*Chapter: Amortized Analysis*

In a sequence of operations on a data structure, some operations are very cheap, while occasionally an operation has to do a lot of work. For example, appending an element to the end of a dynamic array usually only needs to write one slot; however, when the array is full, the append operation must allocate a new memory region and copy many elements. If we only take the worst-case cost of a single operation and multiply by the number of operations, we can vastly overestimate the cost of the entire sequence.

The **aggregate method** directly analyzes the total cost of a sequence of \(m\) operations. We prove that for any valid sequence of length \(m\), the total cost does not exceed a function \(T(m)\). Then, the average amortized cost per operation is bounded by:

\[
\boxed{\hat c=\frac{T(m)}{m}.}
\]

If \(T(m)=O(m)\), the amortized cost is \(O(1)\) per operation, even when some individual operations may cost \(O(m)\). This guarantee holds for every valid sequence of operations in the analyzed model, without assuming random inputs.

The lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies the correctness, time, and memory of algorithms using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. The aggregate method is a tool for evaluating the cost of an entire sequence of operations rather than looking only at a single operation.

## 1. Cost of a sequence of operations

Suppose a data structure starts in a specified state and receives a sequence of \(m\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Let \(c_i\) be the actual cost of operation \(op_i\), measured according to a chosen cost model. The total cost of the sequence is:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

The cost of each operation may differ. Some operations only read or write a few slots; some operations must shift, copy, or restructure many elements.

With the aggregate method, we find a function \(T(m)\) such that:

\[
\boxed{
C(\sigma)\le T(m)
\quad\text{for every valid sequence }\sigma
\text{ of length }m.
}
\]

Then, the average amortized cost per operation is bounded by:

\[
\hat c_m=\frac{T(m)}m.
\]

If \(T(m)=am+b\), where \(a,b\) are non-negative constants, then:

\[
\hat c_m\le a+\frac bm=O(1).
\]

This is a conclusion about the worst-case average over a sequence, not a conclusion that each operation takes \(O(1)\).

## 2. Procedure for applying the aggregate method

A proof using the aggregate method typically consists of four steps:

1. **Choose a cost model.** Specify which basic operation counts as one unit: a comparison, writing an element, shifting, allocation, or another operation.
2. **Consider an arbitrary sequence.** Do not pick only a favorable sequence; take any valid sequence of \(m\) operations.
3. **Count the total work.** Use an invariant, a limit on the number of expensive events, or a finite sum to bound the total cost.
4. **Divide by the number of operations.** From \(C(\sigma)\le T(m)\), conclude that the amortized cost does not exceed \(T(m)/m\).

The hardest part is usually the third step. We need to find a quantity where each piece of expensive work can only occur after sufficient preconditions have accumulated, or each element can only undergo expensive processing a finite number of times.

## 3. Amortized cost is not the cost of each execution

Suppose there are \(m\) operations and the total cost never exceeds \(3m+5\). Then:

\[
\hat c_m\le\frac{3m+5}{m}=3+\frac5m.
\]

The amortized cost is bounded by a constant. However, an individual operation in the sequence can still cost hundreds or thousands of units. Earlier cheap operations created the conditions so that the total cost does not grow too fast.

For example, a single array resize can copy \(n\) elements, so that operation alone costs \(\Theta(n)\). But if capacity is doubled after each time it fills up, the copying operations across the entire sequence have a total cost linear in the number of appended elements.

One should not write “each operation has actual cost \(O(1)\)” when the proof only shows an amortized cost of \(O(1)\). The accurate statement is: **the total cost of any sequence of \(m\) operations is \(O(m)\), so the amortized cost per operation is \(O(1)\)**.

## 4. Example 1: stack with Push, Pop, and MultiPop

Consider a stack supporting three operations:

- **Push(x):** add element \(x\) onto the top.
- **Pop():** remove and delete the top element if the stack is non-empty.
- **MultiPop(k):** remove at most \(k\) elements from the top; stop when \(k\) elements have been removed or the stack is empty.

The cost of Push and Pop is constant. The cost of MultiPop depends on the number of elements actually removed:

\[
c_{\mathrm{MultiPop}}=\min(k,s),
\]

where \(s\) is the stack size before the operation.

A single MultiPop can cost \(\Theta(n)\) if the stack currently has \(n\) elements. Therefore, the worst-case bound for an individual operation is linear.

### 4.1. Counting the total number of pops

Suppose the stack is initially empty and we execute an arbitrary sequence of \(m\) operations.

Let:

- \(P\) be the number of Push operations.
- \(R\) be the total number of elements actually removed by Pop and MultiPop.

Each pushed element can be removed at most once. No operation creates elements in the stack other than Push. Therefore:

\[
R\le P.
\]

Since each Push is an operation in the sequence:

\[
P\le m.
\]

It follows that:

\[
\boxed{R\le m.}
\]

### 4.2. Bounding the total cost

If we count a constant amount of work for each operation call, plus one unit for each element added or removed, the total cost has the form:

\[
C(\sigma)\le a m+bP+dR
\]

where \(a,b,d\) are constants depending on the cost model.

Since \(P\le m\) and \(R\le P\le m\):

\[
C(\sigma)\le(a+b+d)m=O(m).
\]

Therefore:

\[
\boxed{\hat c=O(1).}
\]

A single MultiPop can take linear time, yet the entire sequence still has linear total cost because each element is added once and removed at most once.

### 4.3. Concrete example

Consider the sequence:

~~~text
Push(A)
Push(B)
Push(C)
MultiPop(2)
Push(D)
Pop()
~~~

Execution trace:

| Operation | Stack contents after operation | Number of elements popped |
|---|---|---:|
| Push(A) | [A] | 0 |
| Push(B) | [A, B] | 0 |
| Push(C) | [A, B, C] | 0 |
| MultiPop(2) | [A] | 2 |
| Push(D) | [A, D] | 0 |
| Pop() | [A] | 1 |

There are 4 Pushes and a total of 3 elements popped. There cannot be more than 4 pops in any sequence starting from an empty stack with 4 Pushes.

### 4.4. If the stack is initially non-empty

If there are initially \(s_0\) elements, the number of pops may include the pre-existing elements:

\[
R\le s_0+P.
\]

Thus the total cost is bounded by \(O(m+s_0)\). If \(s_0\) is constant or we account separately for the cost of building the initial state, the amortized cost over the operation sequence remains \(O(1)\).

## 5. Example 2: binary counter

Consider a binary counter starting from 0. Each Increment operation increases the counter value by 1.

A single increment can change multiple bits. Example:

| Value before | Value after | Bits flipped |
|---|---|---:|
| 0000 | 0001 | 1 |
| 0001 | 0010 | 2 |
| 0010 | 0011 | 1 |
| 0011 | 0100 | 3 |
| 0100 | 0101 | 1 |
| 0101 | 0110 | 2 |
| 0110 | 0111 | 1 |
| 0111 | 1000 | 4 |

A single Increment can change \(\Theta(b)\) bits on a \(b\)-bit counter, such as when the value ends with a long run of 1-bits.

We will prove that the total number of bit flips across \(m\) Increments is only \(O(m)\).

### 5.1. Flip frequency of each bit

Number the bits from 0 at the lowest position. Bit 0 changes after every increment, so it flips \(m\) times.

Bit 1 only flips once every 2 increments, so it flips at most:

\[
\left\lfloor\frac m2\right\rfloor
\]

times.

In general, bit \(j\) only flips once every \(2^j\) increments. Since the counter starts from 0 and we consider \(m\) increments without overflowing the representation range, the number of flips of bit \(j\) is:

\[
F_j=\left\lfloor\frac{m}{2^j}\right\rfloor.
\]

### 5.2. Summing the flips of all bits

The total number of bit flips is:

\[
\begin{aligned}
F
&=\sum_{j=0}^{b-1}\left\lfloor\frac{m}{2^j}\right\rfloor\\
&\le\sum_{j=0}^{\infty}\frac{m}{2^j}\\
&=m\sum_{j=0}^{\infty}\left(\frac12\right)^j\\
&=2m.
\end{aligned}
\]

Therefore:

\[
F<2m
\]

for the finite sum of bits considered, and the total bit-flip cost is \(O(m)\). If each call to Increment also has a fixed amount of work, the total cost is still \(O(m)\).

It follows that the amortized cost of an Increment is:

\[
\boxed{\hat c=O(1).}
\]

### 5.3. Intuition

Low bits flip frequently, but each time only costs one unit. High bits flip very rarely. A single increment may have to flip many bits at once, but such expensive events become exponentially sparser.

The aggregate method exploits this exact frequency: counting each type of work over the entire sequence instead of taking the maximum bits of a single increment and multiplying by \(m\).

## 6. Example 3: dynamic array with capacity doubling

A dynamic array maintains:

- Capacity \(capacity\): the number of allocated slots.
- Size \(size\): the number of elements currently stored.

When appending an element and the array has room, we write the element into the next slot. When the array is full, we allocate a new region of double the capacity, copy the old elements, and then add the new element.

Assume capacity starts at 1 and grows along the sequence:

\[
1,2,4,8,16,\ldots
\]

An Append when not full costs \(O(1)\). An Append that fills the array may have to copy all current elements, so that operation alone costs \(O(n)\).

### 6.1. Total number of copied elements

Suppose \(m\) Appends are executed from an empty array. The resizes copy the following numbers of elements in order:

\[
1,2,4,8,\ldots,2^q
\]

with \(2^q<m\) at the last resize that copies.

The total number of copied elements does not exceed:

\[
1+2+4+\cdots+2^q=2^{q+1}-1<2m.
\]

Thus the total copying cost is \(O(m)\).

### 6.2. Adding the cost of writing new elements

Each Append also writes the new element once. There are \(m\) Appends, so writing new elements costs \(O(m)\).

Total cost:

\[
C(m)\le 2m+m+O(1)=O(m).
\]

Therefore:

\[
\boxed{\hat c_{\mathrm{Append}}=O(1).}
\]

An Append that triggers a resize can still cost \(O(m)\), but the amortized cost of the Append sequence is constant.

### 6.3. Why is doubling important?

If capacity only increases by one slot each time it is full, the \(i\)-th insertion may have to copy \(i-1\) elements. Total copying cost:

\[
0+1+2+\cdots+(m-1)=\Theta(m^2).
\]

The amortized cost is then \(\Theta(m)\), no longer constant. An exponential capacity growth policy makes resizes fewer and keeps the total number of copied elements linear.

## 7. A proof pattern by counting events

The three examples above share the same structure:

1. Identify the expensive operation type or time-consuming work.
2. Find an event or resource required before the expensive operation occurs.
3. Prove that each event/resource can only be consumed a finite number of times.
4. Count the total number of events that can occur in \(m\) operations.

Examples:

| Structure | Expensive work | Quantity used to bound |
|---|---|---|
| Stack | Removing multiple elements in MultiPop | Each Pushed element is popped at most once |
| Binary counter | Flipping high bits | Bit \(j\) only flips every \(2^j\) increments |
| Dynamic array | Copying on resize | Total size of old arrays is a geometric series |

If the total expensive work is \(O(m)\), and each operation also has \(O(1)\) base work, the total cost of the sequence is \(O(m)\).

## 8. Bounding total cost by classifying operations

Another way is to partition operations into two groups:

- **Cheap operations:** cost does not exceed \(a\).
- **Expensive operations:** cost can be large, but their number of occurrences or total cost is bounded.

Suppose there are at most \(m\) cheap operations, each costing \(O(1)\). If the total cost of all expensive operations also does not exceed \(O(m)\), then:

\[
C(m)=O(m)+O(m)=O(m).
\]

Hence the amortized cost is \(O(1)\).

It is not necessary to count the number of expensive operations if their costs vary. One can directly bound the total size of copied data, total number of bit flips, or total number of removed elements.

## 9. Aggregate method with multiple operation types

A sequence may consist of several operation types with different costs. Let \(m_i\) be the number of times operation type \(i\) occurs, and \(C_i\) be the total cost of operations of that type. Then:

\[
C(\sigma)=\sum_i C_i.
\]

We can find separate bounds:

\[
C_i\le f_i(m_1,m_2,\ldots).
\]

Then sum them:

\[
C(\sigma)\le\sum_i f_i(m_1,m_2,\ldots).
\]

For example, with the Stack, the number of element pops is bounded by the number of Pushes. We do not need to know the exact number of Pops or MultiPops; we only need to use the relationship between total elements added and total elements removed.

For a data structure with query and update operations, one can separately count the number of structural changes, rebuilds, and queries. What matters is that the bounds all apply together to a valid sequence of operations.

## 10. The aggregate method does not require individual operation costs to be equal

Suppose the actual costs of a sequence are:

\[
1,1,1,1,100,1,1,1,1,1.
\]

The total cost is 109 for 10 operations. The average cost over the sequence is 10.9. One operation costs 100, yet that does not invalidate a linear total bound.

If in longer sequences, expensive operations appear increasingly sparsely and their total cost remains linearly bounded, the amortized cost continues to be constant.

Amortized analysis is useful when a data structure has accumulated state: cheap operations modify the state to prepare for a future expensive operation, or an expensive operation consumes work accumulated from many earlier operations.

## 11. Distinguishing total cost, average cost, and expected cost

These three concepts answer different questions:

| Concept | Quantity examined | Condition |
|---|---|---|
| Total cost | \(\sum_i c_i\) on a specific sequence | Depends on the operation sequence |
| Amortized cost | Total cost bound divided by number of operations | Guaranteed for every valid sequence in the model |
| Expected (average-case) cost over a distribution | Expectation of cost over random inputs or sequences | Must specify the probability distribution |

The aggregate method typically proves a deterministic bound for every valid sequence of operations. It does not need to assign probabilities to sequences.

Average-case analysis, by contrast, requires an input distribution model. An algorithm may have good expected time because the input is random, while having specific sequences that are very expensive.

Amortized analysis guarantees that regardless of how the operation sequence is chosen, the total cost will not exceed the proved bound. If an algorithm has randomness, one must clearly state whether the total cost is bounded for all random outcomes or whether the expectation is taken over random choices.

## 12. Do not take per-operation worst-case and multiply by m

A simple but potentially loose analysis is:

\[
C(m)\le m\cdot c_{\max},
\]

where \(c_{\max}\) is the worst-case cost of a single operation.

For MultiPop, \(c_{\max}=O(n)\). Multiplying by \(m\) gives a bound of \(O(mn)\), even though the total number of elements popped across the entire sequence is only \(O(m)\).

The aggregate method uses relationships between operations to obtain a tighter bound:

\[
C(m)=O(m).
\]

This does not mean the \(m\cdot c_{\max}\) bound is wrong. It is still a valid upper bound, just one that does not exploit the structure of the sequence.

## 13. Bounding total cost over prefixes

Sometimes we need a guarantee not only on the total cost of the entire sequence of length \(m\), but also on the cost of every prefix.

If one can prove:

\[
C(t)\le at+b
\quad\text{for all }t\ge1,
\]

then every prefix of length \(t\) also has an average amortized cost not exceeding:

\[
\frac{C(t)}t\le a+\frac bt.
\]

In many aggregate proofs, we consider an arbitrary sequence of length \(m\), and because \(m\) is arbitrary, the same argument applies to every prefix length.

This property is useful when the system can stop at any point. A bound that holds only for a special final length and not for all lengths would not be enough to conclude a uniform amortized cost over time.

## 14. Choosing the right cost model

The aggregate method is only accurate within the chosen cost model. For example:

- If each write of an element counts as 1, copying \(s\) elements has cost \(s\).
- If allocating a memory region of size \(s\) is assumed to be \(O(1)\), the model ignores initialization or page-commit costs.
- If allocation must initialize the entire new region, a cost proportional to the new capacity must be added.
- If elements are large records, copying one element might no longer be constant time.
- If operations access disk or network, I/O cost may dominate CPU operation counts.

For a doubling dynamic array, if allocating a new region has cost linear in capacity and copying is also linear, the total capacity allocated across resizes is still a geometric series with sum \(O(m)\). Therefore the overall linear conclusion still holds in that model.

## 15. A general aggregate example using a geometric series

Suppose a data structure occasionally has to perform work of sizes:

\[
1,2,4,8,\ldots,2^q,
\]

and we know \(2^q<m\). Total work is:

\[
\begin{aligned}
S
&=1+2+4+\cdots+2^q\\
&=\frac{2^{q+1}-1}{2-1}\\
&=2^{q+1}-1\\
&<2m.
\end{aligned}
\]

If in addition to this work there are \(m\) units of basic operations:

\[
C(m)\le m+S<3m.
\]

Thus the amortized cost is less than 3 units under this model:

\[
\hat c<3=O(1).
\]

This is a common proof template in analyzing dynamic arrays, hash tables with exponential rehashing, and capacity-growing structures.

## 16. Comparing the three main examples

| Example | Largest single-operation cost | Total cost of \(m\) operations | Amortized cost |
|---|---:|---:|---:|
| Stack with MultiPop | \(O(m)\) | \(O(m)\) | \(O(1)\) |
| \(m\) Increments of a binary counter | \(O(b)\) for one increment | \(O(m)\) bit flips | \(O(1)\) |
| \(m\) Appends on a doubling array | \(O(m)\) on resize | \(O(m)\) | \(O(1)\) |

The largest single-operation cost and amortized cost columns describe two different aspects. One must not use the second column to conclude that there are no expensive operations.

## 17. Common mistakes when using the aggregate method

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Analyzing only one operation | Ignores relationships between operations in the sequence | Take an arbitrary sequence of length \(m\) and sum |
| Taking per-operation worst-case and multiplying by \(m\) | Can produce a very loose bound | Count total expensive events or accumulated work |
| Dividing total cost by \(m\) without proving a total bound | Division does not create a new guarantee | Prove \(C(\sigma)\le T(m)\) first |
| Confusing amortized cost with actual cost | A single operation can still be very expensive | Distinguish \(c_i\) and \(\hat c\) |
| Using probability when there is no distribution | Cannot derive a valid expectation | Prove a bound for all sequences or state the distribution |
| Counting created elements while forgetting deleted ones | May misestimate resource consumption counts | Track the invariant of added and removed elements |
| Ignoring the initial state | Pre-existing resources can change the bound | State the initial state and add the corresponding cost term |
| Ignoring allocation or copying costs | Model does not reflect the chosen actual work | State the model and sum all cost components |
| Proving only for a special length \(m\) | Does not guarantee all prefixes | Prove for arbitrary \(m\) or for all \(t\) |

## 18. Procedure for solving a problem with the aggregate method

When analyzing a sequence of operations, one can follow this order:

1. **Describe the initial state.** State the number of elements, capacity, number of bits, or existing resources.
2. **List the operation types.** Identify which operations are cheap and which can be expensive.
3. **Choose the cost unit.** Count comparisons, writes, copies, bit flips, or processing steps.
4. **Set up a general sequence.** Let the number of operations be \(m\), without assuming a favorable order.
5. **Find conservation relationships.** For example, a popped element must have been pushed; high bits only flip periodically; resizing only happens when capacity is full.
6. **Count total events.** Bound the count or total size of expensive work.
7. **Add base work.** Each operation call usually still has a fixed cost.
8. **Write the total bound.** Prove \(C(\sigma)\le T(m)\) for all valid sequences.
9. **Divide by \(m\).** Derive the amortized cost bound.
10. **State model limitations.** Specify whether allocation, copying, I/O, or large data costs are counted.
11. **Distinguish individual operations.** Clearly state which operations can reach a large worst-case.
12. **Check with an example.** Trace a small sequence to confirm the count does not miss any work.

## 19. Self-check exercises

### Exercise 1

A sequence has \(m\) operations and total cost does not exceed \(5m+8\). What is the amortized cost bound per operation?

**Answer:**

\[
\hat c\le\frac{5m+8}{m}=5+\frac8m=O(1).
\]

### Exercise 2

A stack starts empty and has \(P\) Push operations. Why does the total number of elements popped by all Pop and MultiPop calls not exceed \(P\)?

**Answer:** Each element added by Push can exist in the stack only once and be popped at most once. Neither Pop nor MultiPop creates additional elements.

### Exercise 3

A sequence has \(m\) Increments on a binary counter starting from 0. At most how many times does the \(j\)-th bit flip?

**Answer:** At most \(\lfloor m/2^j\rfloor\) times.

### Exercise 4

What quantity bounds the total number of bit flips of a binary counter across \(m\) increments?

**Answer:**

\[
\sum_{j\ge0}\left\lfloor\frac m{2^j}\right\rfloor<2m.
\]

### Exercise 5

A dynamic array doubles its capacity. What is the order of the total number of elements that must be copied across \(m\) Appends?

**Answer:** \(O(m)\), because the numbers of copied elements form a geometric sum \(1+2+4+\cdots<2m\).

### Exercise 6

A single operation costs \(O(m)\). Does that contradict a conclusion of \(O(1)\) amortized cost?

**Answer:** No. Amortized cost is an average upper bound over the entire sequence; an expensive operation can be offset by many cheap operations, as long as the total cost of every sequence remains \(O(m)\).

### Exercise 7

A proof only shows that the total cost of one special sequence of length \(m\) is \(O(m)\). Is that enough to conclude the amortized cost of the data structure is \(O(1)\)?

**Answer:** Not yet. One must prove the total bound for every valid sequence of operations of length \(m\), not just a chosen sequence.

## 20. Conclusion

The aggregate method proves amortized cost by directly bounding the total cost of an arbitrary sequence of operations. If every sequence of \(m\) operations has a total cost of \(O(m)\), then the amortized cost per operation is \(O(1)\), even if some individual operations can be very expensive.

For the stack, each Pushed element is popped at most once; for the binary counter, high bits flip on increasingly long cycles; for the doubling dynamic array, the sizes of the copies form a geometric series. All three arguments turn expensive operations into a linear total amount of work across the entire sequence. When applying this method, state the cost model clearly, consider an arbitrary sequence, prove the total bound first and only then divide by the number of operations, and always distinguish amortized cost from the actual cost of an individual operation.
