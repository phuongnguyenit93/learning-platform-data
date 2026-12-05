# Amortized cost over a sequence of operations

An individual operation of a data structure can be very expensive, yet that operation does not necessarily occur frequently. For example, appending an element to a dynamic array usually only requires writing to the next free slot. When the array is full, the program must allocate a larger memory region and copy all old elements. A single append can take time linear in the number of existing elements, whereas many consecutive appends can still have total cost linear in the number of operations.

**Amortized analysis** evaluates the cost of an entire sequence of operations to determine an amortized bound per operation in that sequence. This analysis technique helps explain data structures that have infrequent expensive operations, such as stacks with MULTIPOP, binary counters, and dynamic arrays with capacity growth.

This lesson belongs to the **Types of Guarantees** chapter of the course on analyzing correctness, time, and memory of algorithms. After the lesson, learners can:

- Distinguish the actual cost of an operation from the amortized cost assigned to that operation.
- Explain why amortized analysis is not probabilistic average-case analysis.
- Apply the aggregate method, accounting method, and potential method.
- Prove the total cost of a sequence of operations and deduce the amortized cost per operation.
- Analyze examples of stacks, binary counters, and dynamic arrays.
- Clearly state assumptions regarding initial state, cost model, and limitations of the result.

## 1. Actual Cost and Amortized Cost

Suppose a data structure receives a sequence of \(m\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_m)
\]

Let \(c_i\) be the actual cost of the \(i\)-th operation, measured in a suitable unit such as number of primitive operations, number of elements moved, or number of memory accesses. The total actual cost of the sequence is:

\[
C(\sigma)=\sum_{i=1}^{m}c_i
\]

Analyzing each operation individually may yield a large worst-case bound. For instance, if appending to a dynamic array can copy \(n\) elements, we have an \(O(n)\) worst-case bound for a single append. However, that bound neither says every append costs \(O(n)\), nor describes how often copying occurs.

Amortized analysis assigns each operation an amortized cost \(\hat c_i\). This cost may be greater than or less than the actual cost of the corresponding operation. The goal is to choose amortized costs such that:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
\]

If each operation has amortized cost at most a constant \(a\), then:

\[
C(\sigma)\leq am
\]

Therefore, the total cost of \(m\) operations is \(O(m)\), and the amortized cost per operation is \(O(1)\).

Crucially, this bound applies to every valid sequence of operations under the stated assumptions, including sequences chosen adversarially. An individual operation can still cost \(\Theta(n)\). Amortized analysis guarantees total cost, rather than claiming every single operation runs in constant time.

## 2. Amortized Analysis Is Not Probabilistic Average-Case Analysis

Both concepts may mention an average value, yet they rest on different assumptions.

| Aspect | Amortized analysis | Probabilistic average-case analysis |
|---|---|---|
| Subject | A valid sequence of operations | A probability distribution over inputs or a random process |
| Source of guarantee | Structure and state transition rules | Specified probability distribution |
| Requires random input assumption? | No | Yes |
| Interpretation | Total cost over the sequence is bounded | Expected cost is bounded |
| Worst case | Can guarantee over all valid sequences | Expectation can obscure some very expensive cases |

For example, in a dynamic array that doubles capacity when full, copying occurs at times determined by the number of elements. No assumption is needed that the user picks the number of appends randomly. We can prove that any sequence of \(m\) appends, starting from an empty array, needs only \(O(m)\) total work.

Conversely, average-case analysis of a search algorithm may assume the target element's position is chosen uniformly in the array. The expected number of comparisons depends on that distribution assumption.

Therefore, amortized cost should not be called “the average time of a random run”. It is a way of distributing cost across a sequence of operations, typically providing a worst-case guarantee for the entire sequence.

## 3. Aggregate Method

The aggregate method directly computes the total cost of \(m\) operations and divides by \(m\) to obtain an amortized bound.

Suppose for every valid sequence of length \(m\):

\[
C(\sigma)\leq am+b
\]

where \(a,b\) are constants independent of \(m\). Then:

\[
\frac{C(\sigma)}{m}\leq a+\frac{b}{m}=O(1)
\]

We can say the amortized cost per operation is \(O(1)\). This is a bound on total cost, not necessarily the actual cost of each operation.

### 3.1. Example: Stack with MULTIPOP Operation

Consider a stack supporting three operations:

- PUSH(x): push an element onto the top of the stack.
- POP(): pop and remove the top element if the stack is non-empty.
- MULTIPOP(k): pop up to \(k\) elements from the top, stopping when \(k\) elements have been removed or the stack is empty.

Suppose each push or pop of one element costs 1. The cost of PUSH is 1; the cost of POP is 1 if the stack is non-empty; the cost of MULTIPOP(k) is the number of elements actually removed:

\[
c_{\text{MULTIPOP}}=\min(k,s)
\]

where \(s\) is the stack size before the operation.

A single MULTIPOP(k) can remove \(k\) elements, so its individual cost can be \(O(k)\), and if \(k\) is as large as the stack size it can be \(O(n)\).

However, suppose the stack is initially empty and consider a sequence of \(m\) operations. Each element added by a PUSH operation can be removed only once. An already removed element cannot be popped by POP or MULTIPOP again. Therefore:

\[
\text{Total number of deletions}\leq\text{Total number of PUSHes}\leq m
\]

Each PUSH costs 1; the total cost of all deletion operations also does not exceed the number of PUSHes. Hence:

\[
C(\sigma)\leq
\text{number of PUSHes}+\text{number of deletions}
\leq2m
\]

Thus the total cost of \(m\) operations is \(O(m)\), and the amortized cost is \(O(1)\) per operation.

If the stack initially has \(s_0\) elements, those existing elements can also be removed. In that case the general bound is \(O(m+s_0)\). Stating the initial state clearly helps avoid overlooking work accumulated prior to the sequence under analysis.

### 3.2. When Is the Aggregate Method Useful?

The aggregate method fits well when one can count the total number of times an expensive event occurs over the whole sequence. For example:

- Each element is popped from the stack only once.
- Each bit of a binary counter flips from 1 to 0 a number of times bounded by the number of increments.
- Copies in a dynamic array whose size grows geometrically have sizes forming a geometric series with bounded sum.

This method often yields concise proofs. However, it may not explicitly show how cost is allocated to individual operations. The next two methods provide alternative perspectives.

## 4. Accounting Method

The accounting method assigns an amortized cost charge to each operation. If the actual operation is cheaper than the assigned charge, the excess is stored as **credit**. This credit will pay for expensive operations occurring later.

The crucial rule is that accumulated credit must never become negative. If a proof needs to use more credit than has been accumulated, that allocation does not guarantee the total cost.

### 4.1. Example: Stack

For the stack with PUSH, POP, and MULTIPOP, we can assign:

| Operation | Actual cost | Assigned amortized cost | Credit change |
|---|---:|---:|---:|
| PUSH | 1 | 2 | Increase by 1 |
| POP on non-empty stack | 1 | 0 | Spend 1 credit |
| MULTIPOP removing \(k\) elements | \(k\) | 0 | Spend \(k\) credits |

When pushing an element, we pay 1 unit for the insertion and store 1 credit associated with the newly pushed element. When that element is removed, its credit pays for the deletion cost.

Every element currently in the stack holds exactly one credit. Thus there is always enough credit to pay for every element removed by POP or MULTIPOP. Credit is non-negative at every point in time.

The total amortized cost of the sequence does not exceed \(2m\), so the total actual cost also does not exceed \(2m\). A single MULTIPOP can remove many elements, yet earlier PUSH operations have already accumulated credit to pay for this work.

If fixed function-call overhead for POP or MULTIPOP must be included, we can add a constant to the amortized cost of each call. The \(O(1)\) per-operation conclusion remains unchanged.

### 4.2. How to Construct an Accounting Allocation

When using this method:

1. Identify which operations have high actual cost.
2. Find cheaper operations that can accumulate credit beforehand.
3. Assign cheap operations an amortized charge greater than their actual cost.
4. Associate credit with specific elements, objects, or future work that will need payment later.
5. Prove credit is non-negative after every prefix of the sequence of operations.

Credit does not have to be attached to individual elements. It can represent future work already prepaid, as long as the interpretation is consistent and non-negativity is proven.

## 5. Potential Method

The potential method models accumulated credit using a function of the data structure's state.

Let \(D_i\) be the state after the \(i\)-th operation, and \(c_i\) be the actual cost of that operation. Choose a potential function:

\[
\Phi(D_i)\geq0
\]

The potential function is usually chosen so that \(\Phi(D_0)=0\) at the initial state. The amortized cost of the \(i\)-th operation is defined as:

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})
\]

Interpretation:

- If the operation increases the potential, the amortized cost exceeds the actual cost. The increase acts as credit saved for the future.
- If the operation decreases the potential, the amortized cost is less than the actual cost. The decrease in potential pays for the current operation.

### 5.1. Sum of Amortized Costs

Summing the formula across \(m\) operations:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}
(\Phi(D_i)-\Phi(D_{i-1}))
\]

The potential terms telescope in pairs, leaving only:

\[
\sum_{i=1}^{m}\hat c_i
=C(\sigma)+\Phi(D_m)-\Phi(D_0)
\]

Hence:

\[
C(\sigma)
=\sum_{i=1}^{m}\hat c_i
+\Phi(D_0)-\Phi(D_m)
\]

If \(\Phi(D_0)=0\) and \(\Phi(D_m)\geq0\), we obtain:

\[
C(\sigma)\leq\sum_{i=1}^{m}\hat c_i
\]

Therefore, if each \(\hat c_i\leq a\), the total actual cost does not exceed \(am\). If the initial potential is nonzero yet still non-negative, we have the bound:

\[
C(\sigma)\leq\sum_{i=1}^{m}\hat c_i+\Phi(D_0)
\]

When \(\Phi(D_0)\) is constant or accounted for separately, we still obtain the corresponding total bound. The telescoping sum formula is why this method works: potential built up during cheap operations can be spent to offset later expensive operations.

### 5.2. Choosing a Potential Function

There is no universal potential function formula for all data structures. It needs to reflect the amount of accumulated work or proximity to a state with an expensive operation.

Some common choices:

- Number of elements currently in the stack.
- Number of 1-bits in a binary counter.
- Fullness of a dynamic array relative to its current capacity.
- Number of elements inserted into a structure that have not yet been processed in the next phase.

A useful potential function typically has three properties: easy to compute from the state, non-negative on all reachable states, and yielding small bounds on the amortized cost of each operation.

## 6. Potential Method Example: Stack

Choose the potential equal to the number of elements in the stack:

\[
\Phi(D)=|D|
\]

Suppose the stack is initially empty, so \(\Phi(D_0)=0\).

**PUSH operation.** The actual cost is \(c_i=1\). Size increases by one, so \(\Delta\Phi=1\). Thus:

\[
\hat c_{\text{PUSH}}=1+1=2
\]

**POP operation on non-empty stack.** The actual cost is 1. Size decreases by one, so \(\Delta\Phi=-1\). Thus:

\[
\hat c_{\text{POP}}=1-1=0
\]

**MULTIPOP(k) operation.** Let \(q=\min(k,|D|)\) be the number of elements actually removed. The actual cost is \(q\), and the potential drops by \(q\), so:

\[
\hat c_{\text{MULTIPOP}}=q-q=0
\]

Under the cost model counting elements added or removed, every operation has amortized cost at most 2. Hence the total cost of \(m\) operations is \(O(m)\).

If each operation call also incurs a constant control overhead, simply add a constant to each amortized cost. The bound remains \(O(1)\) per call.

## 7. Example: Binary Counter

Consider a binary counter with enough bits to perform the increment sequence under consideration without overflowing. The INCREMENT operation increases the counter value by 1. When incrementing, trailing consecutive 1-bits turn into 0, and then the next 0-bit turns into 1.

Example:

~~~text
0111
1000
~~~

In this increment, four bits change: three 1-bits turn into 0 and the 0-bit on the left turns into 1. A single increment can flip many bits, so the worst-case cost of one increment on a \(b\)-bit counter is \(O(b)\).

### 7.1. Aggregate Method

Over \(m\) consecutive increments starting from 0:

- The lowest bit changes on every increment, so at most \(m\) times.
- The second bit changes at most \(\lfloor m/2\rfloor\) times.
- The third bit changes at most \(\lfloor m/4\rfloor\) times.
- In general, bit \(j\), indexed from 0, changes at most \(\lfloor m/2^j\rfloor\) times.

The total number of bit flips is bounded by:

\[
\sum_{j\geq0}\left\lfloor\frac{m}{2^j}\right\rfloor
<m\sum_{j\geq0}\frac{1}{2^j}
=2m
\]

Therefore, the total number of bit flips is \(O(m)\), and the amortized cost per increment is \(O(1)\). An individual increment can still flip \(\Theta(b)\) bits.

### 7.2. Potential Method

Choose the potential equal to the current number of 1-bits:

\[
\Phi(D)=\text{number of 1-bits in the counter}
\]

Suppose prior to the increment there are \(t\) trailing consecutive 1-bits. One subsequent 0-bit changes to 1, while \(t\) 1-bits change to 0. Therefore:

- Actual cost: \(c_i=t+1\) bit flips.
- Potential change: \(\Delta\Phi=1-t\).

The amortized cost is:

\[
\hat c_i=(t+1)+(1-t)=2
\]

Thus each increment has amortized cost exactly 2 in the model counting changed bits. Since the potential is always non-negative and initially 0, the total number of bit flips across \(m\) increments does not exceed \(2m\).

This result does not rely on a probability distribution over counter values. It holds for the entire sequence of consecutive increments from state 0, provided the counter has enough bits not to overflow.

## 8. Example: Dynamic Array Doubling Capacity

A dynamic array has logical size \(n\) and allocated capacity \(C\), with \(0\leq n\leq C\). When appending an element:

- If \(n<C\), write the new element into the next free slot.
- If \(n=C\), allocate a new array of capacity \(2C\), copy the \(C\) old elements, and then write the new element.

Suppose the array starts empty with capacity 1. The cost of one append is:

\[
c_i=
\begin{cases}
1,&n<C,\\
C+1,&n=C.
\end{cases}
\]

In the full case, \(C\) units of cost are used to copy the old elements and 1 unit to write the new element.

### 8.1. Aggregate Method

After \(m\) appends, capacity increases only at sizes:

\[
1,2,4,8,\ldots,2^j
\]

The total number of elements copied across all capacity increases is less than:

\[
1+2+4+\cdots+2^{j-1}<2^j
\]

Since the final capacity \(2^j\) does not exceed a constant multiple of \(m\), the total number of copied elements is \(O(m)\). In addition, there are exactly \(m\) writes of new elements. Therefore:

\[
C(\sigma)=O(m)
\]

The amortized cost per append is \(O(1)\), even though an append triggering capacity growth can cost \(\Theta(m)\) in a sequence of length \(m\) operations.

### 8.2. Potential Method

Let \(n\) be the current number of elements and \(C\) be the capacity. For an array starting empty with capacity 1 and performing only append operations, choose:

\[
\Phi(n,C)=2n-C+1
\]

The initial potential equals 0. On states reachable after starting appends, the potential is non-negative: when the array is full, \(n=C\); after doubling capacity, \(n=C/2+1\) in terms of the new capacity \(C\), and then \(n\) continues increasing until full. In those states \(2n-C+1\geq0\).

**Not full case.** One append costs \(c_i=1\), capacity is unchanged, and size increases by 1. The potential increases by:

\[
\Delta\Phi=
[2(n+1)-C+1]-(2n-C+1)=2
\]

Therefore:

\[
\hat c_i=1+2=3
\]

**Full case.** Before the operation, \(n=C\). After copying and appending the element, the new size is \(n'=C+1\), and the new capacity is \(C'=2C\). The actual cost is \(C+1\). The potential changes by:

\[
\begin{aligned}
\Delta\Phi
&=[2(C+1)-2C+1]-[2C-C+1]\\
&=3-(C+1)\\
&=2-C
\end{aligned}
\]

Therefore:

\[
\hat c_i=(C+1)+(2-C)=3
\]

In both cases, the amortized cost of an append does not exceed 3. By the potential sum formula, the total actual cost of \(m\) appends does not exceed \(3m\). Thus, APPEND has \(O(1)\) amortized cost.

This analysis assumes the cost of allocating the new memory region is at most a constant multiple of the new capacity, or that allocation cost is modeled separately. If the system has a different allocation, initialization, or reclamation policy, that cost must be included in the model. The conclusion above describes the copying and element-writing costs of the dynamic array under the stated model.

## 9. Comparing the Three Methods

| Method | Style of reasoning | Convenience |
|---|---|---|
| Aggregate | Directly bounds total cost of the entire sequence | Concise when total event counts can be tallied |
| Accounting | Assigns amortized cost and accumulates credit | Easy to explain which operation prepays for which |
| Potential | Uses a state function to represent accumulated credit | Clear telescoping formula, flexible for complex states |

All three methods can prove the same result. They differ in how the argument is organized, not in the final type of guarantee. When choosing a method, prefer the one that makes checking the total bound and initial state clearest.

## 10. How to Construct an Amortized Proof

A complete proof should make these steps clear:

1. **Specify the operation sequence.** State the number of operations \(m\), allowed operations, and validity conditions of the sequence.
2. **Choose the cost model.** Define how an insertion, deletion, comparison, copy, or bit flip is counted.
3. **State the initial state.** For example, empty stack, counter at 0, or empty array with capacity 1.
4. **Identify expensive operations.** Find operations that can have high cost in a single step.
5. **Find the cost-offsetting source.** Show why expensive operations cannot happen frequently or why earlier operations have accumulated credit.
6. **Prove the bound for all prefixes.** In the accounting method, credit must be non-negative after every prefix. In the potential method, potential must be non-negative at every reachable state.
7. **Sum the costs.** Use the telescoping/summation inequality to deduce the bound in \(m\).
8. **Interpret the guarantee accurately.** Clearly state the total bound, amortized cost per operation, and the possibility that an individual operation remains expensive.

One should not merely say “expensive operations happen rarely”. One must prove how the number of occurrences or amount of expensive work is bounded in every valid sequence.

## 11. Relationship to Worst-Case and Average-Case Bounds

Suppose an operation has an \(O(n)\) worst-case bound, yet amortized analysis shows the total cost of every sequence of \(m\) operations from a specified initial state is \(O(m)\). The two conclusions do not contradict:

- The worst-case bound of an operation answers the maximum cost of an individual step.
- The amortized bound answers the total cost of a sequence of operations and the per-step allocation.

An operation can cost \(O(n)\) yet occur only after enough cheap operations have accumulated the necessary conditions. For example, a dynamic array may have to copy all \(n\) elements during one append, yet subsequent capacity doublings require exponentially growing numbers of appends.

Amortized cost is not a probabilistic average-case bound. If every valid sequence has total cost \(O(m)\), we have a strong guarantee without needing a probability model. Conversely, if one only proves expectation \(O(m)\) under a random distribution, one cannot automatically conclude an amortized bound for all sequences.

## 12. Limitations and Assumptions That Must Be Disclosed

Amortized analysis results depend on the model and initial state. When presenting, state:

- Which state the data structure starts in and how many elements are already present.
- Whether the sequence is allowed to delete, reset, or perform any special operations.
- Whether operation cost is measured in operations, elements moved, bits, or another resource.
- Whether capacity doubles, grows by another factor, or follows a non-fixed policy.
- Whether allocation, initialization, deallocation, or I/O costs are included.
- Whether the bound is guaranteed for all valid sequences or only for a described class of sequences.

For example, a proof for an append-only dynamic array does not automatically apply to a structure supporting both appends and deletions if deletions can trigger shrinking capacity. To support deletions, one must analyze the shrinking rule and choose a suitable potential function to prevent overly frequent allocations and copies.

Similarly, if an operation handles variable-length elements, copying or comparison costs are not necessarily constant. Amortized analysis may still apply, but cost units must reflect content size or an additional length parameter is needed.

## 13. Common Pitfalls

- **Calling amortized cost the worst-case cost of an individual operation.** An individual operation can still be expensive.
- **Confusing amortization with expectation.** There is no averaging over a probability distribution in the basic definition.
- **Not stating the initial state.** Pre-existing elements can create deletion or processing work during the sequence.
- **Using negative credit in the accounting method.** When credit is negative, the proof no longer has a source to pay for expensive operations.
- **Choosing a negative potential at a reachable state.** Then the summation inequality may not yield the desired bound.
- **Summing individual worst-case bounds too loosely.** If each append has an \(O(n)\) bound, summing directly can yield \(O(m^2)\) even when total actual cost is only \(O(m)\).
- **Forgetting normal operation costs.** Counting only copying while forgetting writing the new element or control overhead.
- **Not checking all operation types.** A proof for PUSH and POP does not automatically cover another operation that alters the state.
- **Extending results beyond assumptions.** An append-only array does not represent an array with appends, deletions, and shrinking.

## 14. Practice Exercises

**Exercise 1.** An initially empty stack receives \(m\) PUSH, POP, and MULTIPOP operations. Each pushed element can be deleted only once. Prove that the total number of deletions does not exceed the number of pushes.

**Suggested Answer:** Pair each deletion with the specific element being deleted. That element must have been pushed before being deleted and is no longer in the stack afterward. No element is paired with two deletions. Therefore, the number of deletions does not exceed the number of PUSHes, and total cost is \(O(m)\).

**Exercise 2.** For a binary counter, choose the potential equal to the number of 1-bits. If an increment turns \(t\) trailing 1-bits into 0 and one 0-bit into 1, compute the actual cost, potential change, and amortized cost.

**Suggested Answer:** Actual cost is \(t+1\); potential change is \(1-t\). Hence amortized cost equals \((t+1)+(1-t)=2\).

**Exercise 3.** A dynamic array starts empty with capacity 1 and doubles when full. Why cannot one conclude that the total number of elements copied after \(m\) appends is \(O(m^2)\) just by multiplying the \(O(m)\) bound of one copy by \(m\)?

**Suggested Answer:** The \(O(m)\) bound is the worst-case bound of a single append near the end of the sequence, not the cost of every append. Copies happen at capacities 1, 2, 4, 8, ... so the total number of copied elements is a geometric series whose sum is less than a constant multiple of \(m\). Total copying cost is \(O(m)\).

**Exercise 4.** A potential function \(\Phi\) satisfies \(\Phi(D)\geq0\) for all reachable states and \(\Phi(D_0)=0\). If the amortized cost of each operation is at most 5, deduce a bound on the total actual cost of \(m\) operations.

**Suggested Answer:** From the summation formula:

\[
C(\sigma)=\sum_{i=1}^{m}\hat c_i-\Phi(D_m)
\]

Since \(\Phi(D_m)\geq0\) and each \(\hat c_i\leq5\), we have \(C(\sigma)\leq5m\). Total actual cost is \(O(m)\), corresponding to an amortized cost of \(O(1)\) per operation.

## Conclusion

Amortized analysis evaluates a sequence of operations by controlling total cost, thereby handling structures that have some individually very expensive operations which cannot occur frequently. The aggregate method directly counts the work of the whole sequence; the accounting method accumulates credit from cheap operations; the potential method represents credit as a function of state. All three require explicitly stating the cost model, initial state, and proving the bound for all valid sequences. Amortized results provide an overall guarantee, while still allowing an individual operation to have a large worst-case cost.
