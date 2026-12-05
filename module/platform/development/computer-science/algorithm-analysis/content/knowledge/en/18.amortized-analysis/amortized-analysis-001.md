# An expensive single operation whose sequence cost remains low

In many data structures, a single operation can be very expensive, but that expensive operation only occurs occasionally. If we consider an entire sequence of operations, the total cost can be much smaller than taking the worst-case cost of a single operation multiplied by the number of calls. **Amortized analysis** provides a way to prove a bound on the total cost of any valid sequence of operations.

A familiar example is appending an element to a dynamic array. Most insertions simply write the element into the next slot and take \(O(1)\). When the array is full, the program must allocate a larger memory region and copy all existing elements; that single insertion costs \(O(n)\). However, if the capacity is doubled every time it becomes full, the large copy operations become spaced farther and farther apart. Over \(m\) insertions, the total copying cost is only \(O(m)\), so the amortized cost per insertion is \(O(1)\).

Amortized analysis does not rely on probability and does not claim that every operation is cheap. It proves that the total cost of the entire sequence is bounded, even when the sequence contains some expensive operations. This lesson presents three common methods: the aggregate method, the accounting method, and the potential method. We use a dynamic array, a stack with a multi-element operation, and a binary counter to see how each method is applied, and then distinguish amortized cost from expected cost.

## 1. Cost of a single operation and cost of the entire sequence

Suppose a data structure starts in an initial state \(D_0\), and then receives a sequence of \(m\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Let \(c_i\) be the actual cost of operation \(op_i\), measured in the number of basic operations or a defined cost model. The total actual cost of the sequence is:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

If each operation has worst-case \(O(n)\), multiplying directly by \(m\) gives a bound of \(O(mn)\). This bound can be very loose if the expensive operation only appears when the structure is in certain special states.

Amortized analysis seeks a bound of the form:

\[
C(\sigma)\le K m
\]

for every valid sequence of operations of length \(m\), where \(K\) is a constant independent of \(m\). Then the average amortized cost per operation does not exceed \(K\):

\[
\frac{C(\sigma)}{m}\le K.
\]

This is a guarantee over the entire sequence. A single operation can still cost \(\Theta(n)\).

## 2. Amortized analysis differs from expected-case analysis

Two concepts are often confused:

- **Amortized analysis:** considers every valid sequence of operations and proves that the total cost of the sequence is bounded. It does not require assuming that operations are chosen randomly.
- **Expected-case analysis:** defines a probability distribution over inputs or operations, and then computes the average cost under that distribution.

For example, appending an element to a dynamic array with capacity doubling has an amortized cost of \(O(1)\) per insertion, even if a user chooses an adversarial sequence of operations in advance. The argument does not need to know the probability that the array is full at a given time.

Conversely, hash table lookup is often described as having expected time \(O(1)\) under an assumption of a suitable hash function distribution. That is a result based on a probabilistic model, not automatically an amortized guarantee.

| Concept | Subject of analysis | Requires probabilistic assumption? | Can individual operations be expensive? |
|---|---|---|---|
| Worst-case per operation | A single operation | No | Possibly |
| Expected cost | Expectation over a distribution | Yes | Possibly |
| Amortized cost | Total cost of a sequence | No | Yes |

## 3. Three methods for proving amortized cost

The three commonly used methods are:

1. **Aggregate:** directly compute the total cost of \(m\) operations and divide by \(m\).
2. **Accounting:** assign an amortized charge to each operation; the unused portion is kept as credit to pay for future expensive operations.
3. **Potential:** assign a potential value to the state of the data structure. Cheap operations may increase the potential, while expensive operations use the accumulated potential.

These methods are different ways of organizing the same argument. The final result must ensure that the total amortized cost is no less than the total actual cost of the sequence.

## 4. Central example: appending to a dynamic array

Suppose a dynamic array has capacity \(C\) and currently stores \(n\) elements with \(0\le n\le C\). When appending an element:

- If \(n<C\), write the element to the next slot and increment the size by 1.
- If \(n=C\), allocate a new array of capacity \(2C\), copy the \(C\) old elements, and then write the new element.

Suppose the initial capacity is 1. We count the cost of copying one element as 1 and the cost of writing the new element as 1. Memory allocation is modeled as a constant cost or counted separately; the dominant part is copying the old elements.

~~~text
append(x):
    if size == capacity:
        newCapacity = max(1, 2 * capacity)
        newArray = allocate(newCapacity)
        for i = 0 to size - 1:
            newArray[i] = array[i]
        array = newArray
        capacity = newCapacity

    array[size] = x
    size = size + 1
~~~

An append that does not trigger a resize has constant cost. An append that triggers a resize when the array has \(C\) elements must copy \(C\) elements, so the cost of that operation alone is \(\Theta(C)\).

## 5. Aggregate method for a dynamic array

Consider \(m\) consecutive appends starting from an empty array with initial capacity 1. Resizes occur when the current capacity is full:

\[
1,2,4,8,\ldots,2^k.
\]

If the last resize copies \(2^k\) elements, then \(2^k<m\), because there must have been at least \(2^k\) appends before that capacity became full and the next append triggered the copy. The total number of copied elements is bounded by a geometric series:

\[
1+2+4+\cdots+2^k
=2^{k+1}-1
<2m.
\]

In addition to copying, each append writes exactly one new element, so there are \(m\) writes. Total cost:

\[
C(m)<2m+m=3m.
\]

Therefore:

\[
C(m)=O(m).
\]

Average amortized cost per append:

\[
\widehat{c}(m)=\frac{C(m)}{m}=O(1).
\]

This conclusion does not say that every append takes \(O(1)\). A resize can still copy \(\Theta(m)\) elements; however, the total number of elements that must be copied across \(m\) appends is linear.

### 5.1. Why is doubling the capacity important?

If each time the array is full the capacity only increases by 1, the \(i\)-th append may have to copy \(i-1\) elements. The total number of copies after \(m\) appends is:

\[
0+1+2+\cdots+(m-1)
=\frac{m(m-1)}{2}
=\Theta(m^2).
\]

The amortized cost per append is then \(\Theta(m)\), no longer \(O(1)\). Increasing capacity exponentially creates increasingly large gaps between resizes and makes the total copying cost a geometric series bounded by \(O(m)\).

## 6. Accounting method: paying in advance with credits

In the accounting method, we assign an amortized charge \(\widehat{c_i}\) to each operation. This charge may be greater than or less than the actual cost \(c_i\).

- If \(\widehat{c_i}>c_i\), the surplus is deposited into a bank as credit.
- If \(\widehat{c_i}<c_i\), the operation uses accumulated credit to cover the shortfall.

The key condition is that the credit balance must never become negative at any time. Then, the total charges collected are sufficient to pay for all actual costs incurred:

\[
\sum_{i=1}^{m}c_i
\le
\sum_{i=1}^{m}\widehat{c_i}.
\]

If each operation is assigned an amortized charge of at most \(K\), we have:

\[
C(\sigma)\le Km=O(m).
\]

Credit is not real money or data that must be stored in the program. It is a proof tool showing that earlier cheap operations have reserved enough cost for later expensive operations.

## 7. Accounting for a stack with a multi-element operation

Consider a stack supporting three operations:

- PUSH: add an element to the top, actual cost 1.
- POP: remove the top element, actual cost 1 if the stack is non-empty.
- MULTIPOP(k): remove at most \(k\) top elements; actual cost equals the number of elements actually removed.

Assume the stack is initially empty, so that every element that can be popped in the sequence was created by an earlier PUSH operation and given credit.

A single call to MULTIPOP(k) can take \(\Theta(n)\) if the stack currently has \(n\) elements. Therefore, the worst-case of a single call is not \(O(1)\).

We assign amortized charges:

- PUSH: charge 2 units.
- POP: charge 0 units.
- MULTIPOP: charge 0 units.

Here we count cost by the number of elements pushed or popped. Each call also has a constant control cost such as checking conditions and returning; adding this part for at most \(m\) calls only adds \(O(m)\), so it does not affect the conclusion.

On a PUSH, one unit pays for the actual push operation, and one unit is attached as credit to the newly added element. Each element is added only once and removed at most once. When POP or MULTIPOP removes an element, the credit attached to that element is used to pay the removal cost.

The credit balance is non-negative because an element cannot be removed if it has not been pushed onto the stack. If the sequence has \(p\) PUSH operations, the total amortized charge is \(2p\le2m\), where \(m\) is the total number of calls. Therefore, the total actual cost of any sequence of \(m\) operations is \(O(m)\).

A single MULTIPOP call can still cost \(O(n)\), but there cannot be many such calls where each removes the same elements that were already popped earlier. Each element only pays its removal cost once across the entire sequence.

## 8. Aggregate method for the stack

We can also prove this directly without assigning credits.

In a sequence of \(m\) operations:

- Each PUSH adds exactly one element.
- Each added element can be removed by POP or MULTIPOP at most once.
- Therefore, the total number of element removals does not exceed the total number of element insertions.

Let \(P\) be the number of element pushes and \(R\) be the total number of elements actually removed. We have:

\[
R\le P\le m.
\]

The cost of all removal operations is \(O(R)=O(m)\). The cost of the PUSH operations is \(O(P)=O(m)\). Calls that check for an empty stack or terminate a loop incur an additional constant cost per call, totaling \(O(m)\).

It follows that:

\[
C(\sigma)=O(m).
\]

Hence the amortized cost per call in the sequence is \(O(1)\), even though an individual MULTIPOP can be \(O(n)\).

## 9. The potential method

The potential method assigns to each state of the data structure a non-negative number \(\Phi(D)\), called the potential. The potential represents the amount of future work that has been accumulated or can be used to pay costs.

Suppose the state before operation \(i\) is \(D_{i-1}\), the state after the operation is \(D_i\), and the actual cost is \(c_i\). Define the amortized cost:

\[
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

If an operation increases the potential, the amortized cost is greater than the actual cost: we are setting aside credit in advance for the future. If an operation decreases the potential, the amortized cost can be smaller than the actual cost: the shortfall is covered by the accumulated potential.

Summing over \(m\) operations:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat{c_i}
&=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}\left(\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=C(\sigma)+\Phi(D_m)-\Phi(D_0).
\end{aligned}
\]

The intermediate potential terms cancel out; this is a telescoping sum.

If:

\[
\Phi(D_0)=0,\qquad \Phi(D_i)\ge0
\]

for all reachable states, then:

\[
C(\sigma)
\le\sum_{i=1}^{m}\widehat{c_i}.
\]

Therefore, if we prove each \(\widehat{c_i}\le K\), the total actual cost does not exceed \(Km\).

## 10. Potential for the stack

Choose the potential of the stack to equal the current number of elements:

\[
\Phi(D)=|D|.
\]

The potential is always non-negative and equals 0 when the stack is empty.

### 10.1. PUSH operation

The actual cost is \(c=1\). The stack size increases by 1, so:

\[
\Delta\Phi=+1.
\]

Amortized cost:

\[
\widehat{c}=1+1=2.
\]

### 10.2. POP operation

If the stack is non-empty, the actual cost is \(c=1\), and the size decreases by 1:

\[
\Delta\Phi=-1.
\]

Therefore:

\[
\widehat{c}=1-1=0.
\]

If the stack is empty, the operation only checks and returns the empty state. The actual cost is constant and the potential does not change, so the amortized cost is still \(O(1)\).

### 10.3. MULTIPOP(k) operation

Suppose the operation removes \(r=\min(k,|D|)\) elements. The actual cost is \(c=r\), while the potential decreases by \(r\):

\[
\Delta\Phi=-r.
\]

Therefore:

\[
\widehat{c}=r-r=0.
\]

Every operation has an amortized cost of at most a constant. Over \(m\) operations, the total actual cost is \(O(m)\).

The notable point is: a MULTIPOP can remove thousands of elements and have a large actual cost, but it also decreases the potential by exactly the number of elements removed. The potential accumulated from earlier PUSHes pays for this work. The cost of loop checks and function calls remains \(O(1)\) per call, so the total control overhead is \(O(m)\).

## 11. Potential for a binary counter

Consider a binary counter starting at 0. Each INCREMENT operation increases the counter value by 1. The actual cost is measured by the number of flipped bits.

Example:

~~~text
0111
  +1
----
1000
~~~

This increment flips four bits: the three lowest 1-bits become 0 and the next 0-bit becomes 1. A single operation can cost \(\Theta(\log n)\) if the counter has many consecutive trailing 1-bits.

Choose the potential:

\[
\Phi(D)=\text{number of 1-bits in the binary representation of }D.
\]

The potential is non-negative and equals 0 in the initial state of 0.

Suppose an increment has \(t\) consecutive trailing 1-bits. Those bits are flipped from 1 to 0; the next 0-bit is flipped to 1. Actual cost:

\[
c=t+1.
\]

The potential decreases by \(t\) due to the cleared 1-bits, and then increases by 1 due to the new 0-bit becoming 1:

\[
\Delta\Phi=1-t.
\]

Amortized cost:

\[
\widehat{c}
=(t+1)+(1-t)=2.
\]

Each increment has an amortized cost equal to 2 in the bit-flip counting model. Therefore \(m\) increments have a total actual cost of \(O(m)\), even though some individual increments flip many bits.

## 12. Aggregate method for the binary counter

The same result can be proved by counting how many times each bit changes.

Number the bits starting from 0 on the right. In \(m\) increments from 0, bit 0 flips at most \(m\) times; bit 1 flips at most \(\lfloor m/2\rfloor\) times; bit 2 flips at most \(\lfloor m/4\rfloor\) times; in general bit \(i\) flips at most:

\[
\left\lfloor\frac{m}{2^i}\right\rfloor
\]

times.

Total number of bit flips:

\[
\begin{aligned}
C(m)
&\le \sum_{i=0}^{\lfloor\log_2 m\rfloor}
\left\lfloor\frac{m}{2^i}\right\rfloor\\
&\le m\sum_{i=0}^{\infty}\frac{1}{2^i}\\
&=2m.
\end{aligned}
\]

Therefore \(C(m)=O(m)\), and the amortized cost per increment is \(O(1)\).

This result assumes the counter has enough bits to represent the values after \(m\) increments, or uses appropriate bit expansion. If the counter has a fixed width and overflows, the overflow behavior must be clearly specified in the operation model.

## 13. Comparing the three methods

| Method | Style of argument | Key question |
|---|---|---|
| Aggregate | Directly sum the cost of all operations | What is the total work across \(m\) operations? |
| Accounting | Collect amortized charges and hold credits | Which cheap operations prepay for the expensive ones? |
| Potential | Assign a value to states and track changes | How much work does the state accumulate or release? |

**Aggregate** is often concise when it is easy to directly count the total number of copies, bit flips, or element removals.

**Accounting** is useful when there is a concrete way to attach credits to elements or future work. One must ensure the same credit is not used twice and the credit balance stays non-negative.

**Potential** is useful when the state has a natural quantity such as the number of elements in a stack, the number of 1-bits, the number of unmoved elements, or the degree of imbalance. The telescoping sum formula turns per-operation bounds into a bound over the entire sequence.

No single method is always best. Choose the method that makes clearest why expensive operations cannot happen too frequently.

## 14. How to choose a potential function

A good potential function should satisfy:

1. Defined from the current state of the data structure.
2. Easy to compute at the initial value, usually chosen as \(\Phi(D_0)=0\).
3. Non-negative on all reachable states, if using the standard argument to derive an upper bound on actual cost.
4. Increases when cheap operations accumulate latent work.
5. Decreases when expensive operations perform the accumulated work.
6. When summing amortized costs, the potential terms cancel so only the endpoint difference remains.

The potential does not have to equal the exact number of operations to be performed in the future. It only needs to be a mathematical quantity that helps prove the total bound.

For example:

- Stack: current number of elements.
- Binary counter: number of 1-bits.
- Dynamic array: reserve amount related to usage relative to capacity.
- Disjoint-set union structure: a quantity reflecting tree balance or structure, depending on the algorithm and proof.

If the chosen potential function is too small, it will not be enough to offset the cost of expensive operations. If chosen poorly, the amortized cost may be hard to bound or fail to yield a useful result.

## 15. Potential for a dynamic array with capacity doubling

We can construct a specific potential function for a dynamic array. Assume initial capacity is 1 and it always doubles when full. Let \(n\) be the current number of elements and \(C\) be the capacity. Choose:

\[
\Phi(D)=2n-C+1.
\]

For the initial state \(n=0,C=1\), we have \(\Phi=0\). Among reachable states, after the array is expanded, \(n\) is at least roughly half the capacity; before expansion, \(n=C\). Hence the potential is non-negative.

We consider two cases.

### 15.1. Appending without resizing

The actual cost is \(c=1\). The capacity stays the same, and the size increases by 1:

\[
\Delta\Phi=2.
\]

Therefore:

\[
\widehat{c}=1+2=3.
\]

### 15.2. Appending with resizing

Before the operation, the array is full: \(n=C\). We copy \(C\) elements and write the new element, so:

\[
c=C+1.
\]

After the operation, the new size is \(C+1\), and the new capacity is \(2C\). New potential:

\[
\Phi_{\mathrm{new}}=2(C+1)-2C+1=3.
\]

Old potential:

\[
\Phi_{\mathrm{old}}=2C-C+1=C+1.
\]

Therefore:

\[
\Delta\Phi=3-(C+1)=2-C.
\]

Amortized cost:

\[
\widehat{c}
=(C+1)+(2-C)=3.
\]

Both normal append and resize-triggering append have an amortized cost of at most 3. Hence \(m\) appends have a total actual cost of \(O(m)\).

This potential function depends on the cost convention and the initial capacity. If an implementation uses a different initial capacity or a different growth rule, the function must be adjusted and non-negativity re-proved.

## 16. From amortized bounds to total time bounds

Suppose it has been proved that for every state before operation \(i\):

\[
\widehat{c_i}\le K.
\]

Then:

\[
\sum_{i=1}^{m}c_i
\le\sum_{i=1}^{m}\widehat{c_i}
\le Km.
\]

If each operation also has an \(O(1)\) base cost, that part is included in \(K\) as well. If an operation has multiple components, such as copying elements, updating pointers, and allocating memory, those components must be included in \(c_i\) or a unified cost model must be used.

From a total cost of \(O(m)\), we get an amortized cost of \(O(1)\) per operation in the sequence. If the sequence consists of multiple operation types, different bounds can be assigned to each type, for example PUSH has amortized cost 2 while MULTIPOP has cost 0 in the stack model above.

## 17. Amortized cost is not always constant

Amortized analysis does not default to a result of \(O(1)\). It can prove bounds of \(O(\log n)\), \(O(\alpha(n))\), or another function depending on the structure.

For example, a sequence of operations on a data structure may have:

\[
C(m,n)=O(m\log n).
\]

Then the amortized cost per operation is \(O(\log n)\). The goal of the method is to find the right bound for the sequence, not always to turn every operation into a constant.

If an operation can generate a large amount of work without earlier operations accumulating enough credit or potential, the amortized cost of that operation may still be large. A valid proof must cover all valid sequences of operations, not just a convenient sequence.

## 18. Operation sequences and initial state

Amortized results depend on the initial state and the types of sequences permitted:

- Does the dynamic array start empty or already contain many elements?
- Can the stack already hold elements before the operation sequence?
- Does the counter start from 0 or an arbitrary value?
- Are delete, decrement, or undo operations allowed?

In the potential method, the sum formula is:

\[
C(\sigma)
=\sum_{i=1}^{m}\widehat{c_i}
-\Phi(D_m)+\Phi(D_0).
\]

If \(\Phi(D_0)\ne0\), this endpoint term must be kept. A large initial potential can represent credit accumulated before the analyzed sequence; it must not be arbitrarily dropped.

If the initial state is unbounded, a bound depending only on \(m\) may not hold. For example, MULTIPOP can remove many elements that existed prior to the sequence; in that case one must account for the initial size or charge an amortized cost for building the initial state.

## 19. Amortized bounds do not eliminate per-operation worst-case complexity

When reporting a data structure, one should distinguish:

| Quantity | Meaning |
|---|---|
| Worst-case of a single operation | Maximum cost of a single call |
| Total worst-case of a sequence | Upper bound on total cost of any sequence of length \(m\) |
| Amortized cost | Bound allocated per operation so that total amortized charge covers total actual cost |
| Expected cost | Expected cost under a probability distribution |

For a doubling dynamic array:

- Worst-case of a single append: \(O(n)\) when resizing.
- Amortized cost of append: \(O(1)\).
- Total cost of \(m\) appends: \(O(m)\).

For a stack:

- Worst-case of MULTIPOP(k): \(O(k)\), at most \(O(n)\).
- Amortized cost of a call in the sequence: \(O(1)\) by the proof given above.

One should not write “append worst-case \(O(1)\)” merely because the amortized cost is \(O(1)\).

## 20. Effect of the dynamic array growth factor

Capacity does not have to double. Suppose each time it is full, the new capacity is \(rC\), with a constant \(r>1\). The copied sizes form:

\[
C_0,\ rC_0,\ r^2C_0,\ldots,r^kC_0.
\]

Total number of elements copied:

\[
C_0(1+r+r^2+\cdots+r^k).
\]

This is a geometric series with sum:

\[
C_0\frac{r^{k+1}-1}{r-1}.
\]

Since \(r^kC_0\) does not exceed the scale of the number of appended elements (up to a constant factor), total copying is \(O(m)\) when \(r\) is a constant greater than 1. Thus the amortized cost per append remains \(O(1)\).

However, the factor \(r\) affects trade-offs:

- Larger \(r\) results in fewer resizes but may leave more unused memory.
- \(r\) close to 1 reduces unused memory but may increase the number of copies and time constant factors.

Asymptotic analysis gives the \(O(1)\) order, while choosing a practical factor requires considering memory limits and workload.

## 21. Deleting elements and shrinking the array

Some dynamic arrays reduce capacity when the number of elements drops too low. If the array shrinks immediately when half full, an alternating sequence of insertions and deletions can repeatedly expand and then shrink, causing repeated copying.

A common policy is:

- Expand when the array is full.
- Shrink when the number of elements is at most one-quarter of the capacity.
- When shrinking, halve the capacity while still ensuring enough room for the current elements.

The gap between the expansion threshold and the shrinking threshold creates a buffer, preventing a single operation from causing the structure to resize continuously. The potential method can be used to prove that insert/delete sequences have constant amortized cost.

If expanding at full load and shrinking as soon as load drops below half, a single insertion or deletion can cause the very next operation to reverse direction and force copying again. When analyzing a shrink/expand policy, one must consider adversarial sequences of operations, not only insert-only sequences.

## 22. Assumptions in the cost model

The proofs above use a simplified model:

- Copying an element costs \(O(1)\).
- Writing or reading a slot costs \(O(1)\).
- Flipping a bit costs \(O(1)\).
- Operating on a stack node costs \(O(1)\).

In real programs, if elements have variable size, copying an element might not be constant time. If memory allocation has a cost depending on region size, that cost must be included in the model. If data resides outside main memory, copying may incur I/O cost in number of blocks.

Amortized analysis still applies when operation costs are non-constant, provided we properly model \(c_i\) and prove that the total amortized cost is bounded.

## 23. Procedure for carrying out an amortized proof

When a single operation can be expensive but seems rare, follow these steps:

1. **Identify the operation sequence.** How many operations are there and what is the initial state?
2. **Define the actual cost.** Count copies, comparisons, bit flips, node updates, or I/O.
3. **Find the event causing high cost.** For example, a full array, a stack removing many elements, or a counter with many trailing 1-bits.
4. **Identify what prevents the event from repeating too often.** This might be exponential capacity growth, each element being removed only once, or high bits flipping only after many increments.
5. **Choose a method.** Use aggregate if directly countable; accounting if credits can be attached; potential if the state has a natural accumulated quantity.
6. **Prove the credit or potential condition.** Non-negative balance or \(\Phi(D)\ge0\).
7. **Compute the amortized cost of each operation type.** Do not omit base costs.
8. **Sum over the entire sequence.** Use total charges or a telescoping sum.
9. **Derive the per-operation bound.** Divide the total bound by \(m\) when appropriate.
10. **State the scope of the guarantee clearly.** Single-operation worst-case, sequence amortized, expected, or a specific assumption.

## 24. Common mistakes

- **Calling amortized cost the average cost under probability.** Amortized is a guarantee over a sequence, requiring no random distribution.
- **Assuming every operation has amortized cost equal to actual cost.** Amortized charge can be higher or lower than actual cost.
- **Using negative credit in the accounting method.** If the balance goes negative, the proof has not guaranteed enough funds to pay for operations that already happened.
- **Choosing a negative potential while still dropping the final term.** To deduce that total actual cost does not exceed total amortized cost via the standard argument, one must control \(\Phi(D_m)\) and \(\Phi(D_0)\).
- **Forgetting the initial potential.** The sum formula always includes the difference \(\Phi(D_m)-\Phi(D_0)\).
- **Computing the copy count of a dynamic array as \(O(m^2)\).** When capacity doubles, the copies have exponentially growing sizes and sum to \(O(m)\).
- **Assuming a single array resize is \(O(1)\).** A single resize can still copy \(\Theta(n)\) elements.
- **Confusing the number of MULTIPOP calls with the number of elements removed.** One call can remove many elements, but each element is removed at most once after being pushed.
- **Using a potential that does not reflect the state.** A potential function must be consistently defined for all states and help bound the cost.
- **Ignoring the initial state or initialization operations.** If the structure already holds data, the initial cost must be accounted for or bounded.
- **Concluding \(O(1)\) amortized from a few examples.** One must prove it for all valid sequences of operations.
- **Failing to state the cost model.** If copying large elements or I/O operations are expensive, the constant-cost assumption may not hold.

## 25. Self-check

**Question 1.** Can an operation with \(O(n)\) worst-case have \(O(1)\) amortized cost?

**Answer:** Yes. This happens when the expensive operation can only appear sparsely enough in every valid sequence so that the total cost of the sequence is linear in the number of operations.

**Question 2.** Why does appending \(m\) elements to a doubling dynamic array have a total copying cost of \(O(m)\)?

**Answer:** The copies have sizes \(1,2,4,\ldots,2^k\). The geometric sum is less than \(2m\), so total copying is \(O(m)\); adding \(m\) writes is still \(O(m)\).

**Question 3.** In the accounting method, what condition guarantees that amortized charges suffice to pay actual costs?

**Answer:** The credit balance must be non-negative at all times; total charges collected must be at least the total actual cost incurred.

**Question 4.** For a stack with PUSH, POP, and MULTIPOP, what potential should be chosen?

**Answer:** The current number of elements in the stack. PUSH increases the potential by one unit; POP and MULTIPOP decrease it by exactly the number of elements removed.

**Question 5.** For a binary counter, why does a potential equal to the number of 1-bits give constant amortized cost?

**Answer:** If \(t\) trailing 1-bits are flipped to 0 and one 0-bit is flipped to 1, the actual cost is \(t+1\) and the potential change is \(1-t\), so the amortized cost equals 2.

**Question 6.** Does an amortized cost of \(O(1)\) for append mean every insertion runs in \(O(1)\)?

**Answer:** No. An insertion that triggers a resize can still cost \(O(n)\); \(O(1)\) amortized is a bound distributed over the entire sequence of operations.

---

Amortized analysis explains why a data structure can contain expensive operations while still handling a long sequence efficiently. The aggregate method directly counts total work; the accounting method uses credits collected from cheap operations to pay for expensive ones; the potential method uses state differences to form the same argument as an equation. For a doubling dynamic array, a stack with MULTIPOP, and a binary counter, the total cost of \(m\) operations is \(O(m)\), so the amortized cost per operation is \(O(1)\). This conclusion does not eliminate the worst-case of individual operations and does not rely on probability.
