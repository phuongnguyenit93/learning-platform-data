# Growth and shrink thresholds to avoid allocation thrashing

A dynamic array holds elements in a contiguous memory region of capacity \(C\), while the number of elements currently in use is \(n\). When \(n=C\), adding a new element requires allocating a larger region and copying the old elements. When the number of elements decreases, the program may want to shrink the memory region to avoid keeping too much empty space. If capacity grows and shrinks at the same threshold, a short add–delete sequence can cause the array to continuously reallocate and copy data.

A common policy is to double capacity when the array is full, yet only halve capacity when the number of elements drops to one-quarter of the current capacity. The gap between the two thresholds creates a buffer zone (hysteresis): after changing capacity, many additions or deletions are needed before triggering the next change. Amortized analysis shows that even though a single capacity change takes linear time, a sequence of \(m\) add and delete operations still has total cost \(O(m)\), assuming the cost of copying each element is constant.

This lesson belongs to the **Amortized Analysis** chapter of the module on analyzing the correctness, time, and memory of algorithms. The module combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; at the same time it considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After the lesson, learners can:

- Model the logical size \(n\) and allocated capacity \(C\) of a dynamic array.
- Explain why growing and shrinking at the same threshold causes allocation thrashing.
- Design a shrink threshold lower than the growth threshold to create a safety margin.
- Analyze the policy of doubling, and halving when the number of elements is at most one-quarter of capacity.
- Prove \(O(1)\) amortized cost for add and delete operations using a potential function.
- Distinguish the cost of one reallocation from the total cost of the whole sequence.
- Evaluate the impact of element size, data copying, peak memory, and latency.

## 1. Two quantities of a dynamic array

A dynamic array has two quantities to distinguish:

- \(n\): number of elements currently stored.
- \(C\): number of slots that can be stored without reallocating.

It always holds that:

\[
0\leq n\leq C
\]

The capacity utilization ratio (load factor) can be written as:

\[
\lambda=\frac{n}{C}
\]

When \(\lambda\) is close to 1, the array is nearly full. When \(\lambda\) is very small, most of the allocated region is unused.

Two basic operations:

- **append(x):** add an element to the end of the array.
- **removeLast():** delete the last element of the array.

If space remains, append only writes one element and has \(O(1)\) cost. If the array is full, append must allocate a new region, copy \(C\) old elements, and then write the new element; the cost of that call is \(\Theta(C)\).

Similarly, regular removeLast only decreases logical size \(n\), having \(O(1)\) cost. If the shrink policy is triggered, the program allocates a smaller region and copies the remaining elements; that deletion can take \(\Theta(n)\).

## 2. Why are two different thresholds needed?

Suppose an array has capacity \(C\). If a policy both grows capacity when full and shrinks capacity as soon as the element count is at most half, the following sequence can occur:

1. The array has capacity \(C\) and \(C/2\) elements.
2. One deletion leaves \(C/2-1\) elements, and the policy shrinks capacity to \(C/2\).
3. The new array is nearly or already full depending on threshold convention.
4. A subsequent addition triggers capacity growth.
5. Another deletion triggers capacity shrinking again.

If the two thresholds are placed too close together, alternating additions and deletions can continuously cause reallocation. Each reallocation must copy a number of elements proportional to capacity, so a sequence of only \(m\) operations can cost \(\Theta(mC)\) in this thrashing case.

### 2.1. Thrashing example with a half threshold

Suppose the current capacity is 16 and the policy halves when the element count after deletion is 8:

- Delete one element to leave 8; the array shrinks capacity from 16 down to 8.
- The new array is full. Adding one element forces the array to grow from 8 up to 16.
- Delete one element to leave 8; the array shrinks again from 16 down to 8.

If alternating additions and deletions continue, nearly every operation triggers copying an array of size proportional to 8 or 16. The cost per operation is no longer constant.

### 2.2. Creating a buffer zone between two thresholds

Instead of shrinking immediately when the array has half capacity left, we only shrink when the number of elements is at most one-quarter of capacity. When halving capacity, the new array has utilization approximately one-half:

\[
\frac{C/4}{C/2}=\frac12
\]

After shrinking, the array has room for many additions before becoming full. Conversely, after doubling, the array also has substantial room before needing to grow again.

This gap is called hysteresis, which can be understood as a lag zone between the growth trigger threshold and the shrink trigger threshold.

## 3. Double-and-halve policy

Consider a dynamic array whose capacity is a power of 2, at least 4. Use the policy:

- **Grow:** if append is called when \(n=C\), allocate new capacity \(C'=2C\), copy \(C\) old elements, and then add the new element.
- **Shrink:** after removeLast, if the new element count \(n'\leq C/4\) and \(C\) is greater than minimum capacity, allocate \(C'=C/2\) and copy the \(n'\) remaining elements.
- **Unchanged:** if no threshold is hit, only update the element or logical size.

Pseudocode:

~~~text
APPEND(A, x):
    if A.size == A.capacity:
        newCapacity = 2 * A.capacity
        B = allocate(newCapacity)
        copy A[0 .. A.size) into B
        A.buffer = B
        A.capacity = newCapacity

    A.buffer[A.size] = x
    A.size = A.size + 1

REMOVE_LAST(A):
    if A.size == 0:
        report empty
        return

    A.size = A.size - 1

    if A.capacity > MIN_CAPACITY
       and A.size <= A.capacity / 4:
        newCapacity = A.capacity / 2
        B = allocate(newCapacity)
        copy A.buffer[0 .. A.size) into B
        A.buffer = B
        A.capacity = newCapacity
~~~

In this policy, minimum capacity equal to 4 ensures one-quarter thresholds are integers during shrink steps. In a general implementation, rounding can be used and the new capacity clamped by the minimum capacity.

### 3.1. State right after growing

Before append, the array is full:

\[
n=C
\]

After allocating double and adding the element:

\[
C'=2C,\qquad n'=C+1
\]

For sufficiently large \(C\), the new load factor is approximately:

\[
\lambda'=\frac{C+1}{2C}\approx\frac12
\]

Therefore, about \(C-1\) more additions are needed before it is full again.

### 3.2. State right after shrinking

Suppose after one deletion:

\[
n'=\frac C4
\]

The policy shrinks capacity to:

\[
C'=\frac C2
\]

The new load factor is:

\[
\lambda'=\frac{C/4}{C/2}=\frac12
\]

The array has space to accept \(C/4\) more elements before becoming full. To shrink again, the element count must drop from \(C/4\) to about \(C/8\), which also takes a number of deletions proportional to \(C\).

## 4. Hysteresis prevents consecutive reallocations

After shrinking capacity from \(C\) down to \(C/2\), the logical size is \(C/4\):

- To grow back, about \(C/4\) elements must be added.
- To shrink again, about \(C/8\) elements must be deleted.

Both gaps are \(\Omega(C)\) operations for fixed thresholds.

After growing capacity from \(C\) up to \(2C\), the logical size is approximately \(C\):

- For the array to become full again, about \(C\) elements must be added.
- To drop to the threshold \(2C/4=C/2\), about \(C/2\) elements must be deleted.

Thus, between two consecutive reallocations there is a number of regular operations proportional to capacity. The \(\Theta(C)\) copying cost is amortized over \(\Omega(C)\) operations, producing a constant average amortized cost.

### 4.1. General conditions for two thresholds

A general policy can be described by constants:

- Grow capacity from \(C\) to \(\gamma C\), with \(\gamma>1\).
- Shrink capacity from \(C\) to \(\beta C\), with \(0<\beta<1\).
- Trigger shrinking when \(n\leq\alpha C\).

So that after shrinking it does not fall immediately into a full state, we need:

\[
\alpha<\beta
\]

So that after growing it does not immediately touch the new shrink threshold, a sufficient condition is:

\[
\alpha\gamma<1
\]

With fixed constants satisfying the conditions, the distance to the next growth or shrink remains proportional to \(C\). A familiar choice is:

\[
\gamma=2,\qquad\beta=\frac12,\qquad\alpha=\frac14
\]

What matters is not these exact fractions, but having a large enough gap between the growth threshold and the shrink threshold.

## 5. Actual cost of operations

We use a simple model:

- Append without capacity change: write one element, cost 1.
- Append causing growth: copy \(C\) elements and write new element, cost \(C+1\).
- RemoveLast without capacity change: decrease logical size, cost 1.
- RemoveLast causing shrink: remove logical element and copy remaining elements, cost \(1+n'\), where \(n'\) is size after deletion.

Memory allocation cost is treated as constant aside from copying cost. If the environment must initialize the entire new memory region, that cost is proportional to the new capacity; the amortized proof still holds by multiplying the potential function by a sufficiently large constant.

An individual append or removeLast can have worst-case bound:

\[
T_{\text{single}}(n)=\Theta(n)
\]

because many elements must be copied. The goal of amortized analysis is to prove the total cost of the operation sequence, not to erase the large cost of a specific reallocation.

## 6. Potential function for the grow-and-shrink policy

Let the array state be \((n,C)\), with \(0\leq n\leq C\). Choose the potential function:

\[
\Phi(n,C)=
\begin{cases}
2n-C,&n\geq C/2\\
C/2-n,&n<C/2
\end{cases}
\]

This function has two branches:

- When the array uses at least half of capacity, potential increases with element count. Additions accumulate credit for capacity growth.
- When the array uses less than half of capacity, potential increases as element count decreases. Deletions accumulate credit for capacity shrinking.

At \(n=C/2\), both expressions equal 0. Therefore, the function is continuous at the branch transition point. For every valid state:

\[
\Phi(n,C)\geq0
\]

We use the amortized cost:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

where \(c_i\) is actual cost, \(\Phi_{i-1}\) is potential before the operation, and \(\Phi_i\) is potential after the operation.

## 7. Analysis of append without growing capacity

The actual cost of a regular append is:

\[
c_i=1
\]

If both states before and after are in the \(n<C/2\) branch, append increases \(n\) by one, so:

\[
\Delta\Phi=-1
\]

Therefore:

\[
\hat c_i=1-1=0
\]

If the state is in the \(n\geq C/2\) branch, append increases potential by 2:

\[
\Delta\Phi=2
\]

and:

\[
\hat c_i=1+2=3
\]

When append crosses the \(C/2\) boundary, the potential change is still bounded by a constant. Therefore, every non-reallocating append has \(O(1)\) amortized cost.

## 8. Analysis of append causing capacity growth

Before the operation, the array is full:

\[
n=C
\]

Potential before the operation:

\[
\Phi_{\text{before}}=2C-C=C
\]

The algorithm allocates capacity \(2C\), copies \(C\) elements, and adds the new element. State afterward:

\[
n'=C+1,\qquad C'=2C
\]

Because \(n'\geq C'/2=C\), potential afterward:

\[
\Phi_{\text{after}}=2(C+1)-2C=2
\]

Therefore:

\[
\Delta\Phi=2-C
\]

Actual cost is:

\[
c_i=C+1
\]

Amortized cost:

\[
\hat c_i=(C+1)+(2-C)=3
\]

Even though this append copies \(C\) elements, the amortized cost is only constant. Potential accumulated from previous appends is released to pay for copying.

## 9. Analysis of removeLast without shrinking capacity

Actual cost is 1. If the operation stays completely within the \(n\geq C/2\) branch, decreasing element count by one reduces potential by 2:

\[
\Delta\Phi=-2
\]

Amortized cost:

\[
\hat c_i=1-2=-1
\]

A negative value means the operation releases more potential than its actual cost.

If the state lies in the \(n<C/2\) branch, deleting one element increases potential by 1:

\[
\Delta\Phi=1
\]

and:

\[
\hat c_i=1+1=2
\]

When crossing the \(C/2\) boundary, the potential increase also does not exceed a constant. Therefore, every non-reallocating delete operation has \(O(1)\) amortized cost.

## 10. Analysis of removeLast causing capacity shrink

Suppose before the operation, the element count is \(C/4+1\). Deleting one element leaves:

\[
n'=\frac C4
\]

The policy shrinks capacity from \(C\) down to \(C/2\). Before deleting, potential is:

\[
\Phi_{\text{before}}=
\frac C2-\left(\frac C4+1\right)
=\frac C4-1
\]

After shrinking, \(n'=C/4=C'/2\), so:

\[
\Phi_{\text{after}}=0
\]

Change in potential:

\[
\Delta\Phi=1-\frac C4
\]

Actual cost consists of deleting the element and copying the \(C/4\) remaining elements:

\[
c_i=1+\frac C4
\]

Therefore:

\[
\hat c_i=
\left(1+\frac C4\right)
+\left(1-\frac C4\right)
=2
\]

A deletion causing linear copying still has constant amortized cost. Earlier deletions raised the potential as the array became sparse, and the capacity shrink consumes this potential.

## 11. Total cost of the operation sequence

With \(m\) append and removeLast operations, each operation has amortized cost bounded by a constant \(K\). Summing the costs:

\[
\sum_{i=1}^{m}\hat c_i=O(m)
\]

By definition:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

So total actual cost:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m
\]

Because final potential is non-negative:

\[
\sum_{i=1}^{m}c_i
\leq O(m)+\Phi_0
\]

If the array starts with fixed minimum capacity and fixed initial size, \(\Phi_0=O(1)\). Then:

\[
\boxed{T(m)=O(m)}
\]

The average amortized cost per operation is \(O(1)\). If the array starts in a larger state, initial potential must be added; a simple bound is \(O(m+C_0)\), where \(C_0\) is initial capacity.

## 12. Cost summary table

| Operation | Condition | Actual cost | Amortized cost |
|---|---|---:|---:|
| Regular Append | \(n<C\), no capacity change | \(1\) | At most \(3\) |
| Growing Append | \(n=C\), \(C'=2C\) | \(C+1\) | \(3\) |
| Regular RemoveLast | Shrink threshold not hit | \(1\) | At most \(2\) |
| Shrinking RemoveLast | \(n'=C/4\), \(C'=C/2\) | \(1+C/4\) | \(2\) |

Numbers in the table use the cost model where copying each element equals 1 and allocation constants are ignored. If copying or initializing the memory region is another constant, the potential function can be multiplied by a sufficiently large fixed factor; asymptotic bounds do not change.

## 13. Allocated capacity and auxiliary memory

The policy of doubling and halving at the one-quarter threshold also keeps capacity of the same order as the element count.

After a shrink, the new capacity \(C\) equals twice the element count:

\[
C=2n
\]

Before shrinking, if the threshold has not been hit then \(n>C/4\), therefore:

\[
C<4n
\]

After a growth, new capacity is \(2C\), while new size is \(C+1\); thus capacity remains less than a constant times the element count. At minimum capacity, memory is constant even when the array is empty.

Therefore:

\[
M_{\text{buffer}}=O(n+1)
\]

This is the memory bound of the dynamic array's primary storage region. If counting both old and new regions coexisting during reallocation, temporary peak memory can be near \(C+2C=3C\), yet still \(O(n+1)\).

## 14. Copying cost depending on element size

The analysis above treats each element copy as having constant cost. If each element has fixed size \(s\) bytes, copying \(C\) elements moves about \(Cs\) bytes. For fixed \(s\), the bound is still \(\Theta(C)\).

If elements are large objects:

- The array may only copy references, so per-element cost is constant.
- If deep copying of the entire object is required, cost depends on the object's content size.
- If the element holds external non-memory resources, moving it may require extra operations.

Then the unit of analysis should be the number of bytes or total data size copied, not just element count. The threshold policy still limits the number of reallocations, yet the time bound must be multiplied by the corresponding data movement cost.

## 15. Comparison of several policies

| Policy | Behavior | Risk or benefit |
|---|---|---|
| Grow only, never shrink | Capacity is not reclaimed after deletion | Simple append, but can hold much unused memory |
| Double, shrink at one-half | Two thresholds too close | Can cause allocation thrashing under alternating add–delete |
| Double, shrink at one-quarter | Clear lag zone | \(O(1)\) amortized cost, \(O(n+1)\) capacity |
| Grow by another fixed factor, shrink at lower threshold | Tunable to workload | Must prove gap between resizes |
| Shrink to exact logical size on every delete | Tight allocation continuously | Can copy linearly on nearly every deletion |

No single growth factor or shrink threshold is optimal for every application. A large factor reduces growth frequency but leaves more empty memory; a small factor saves memory yet may increase allocation and copying counts.

## 16. Per-operation latency and amortized cost

Amortized analysis guarantees the total cost of the sequence, not that every operation is fast. An append causing capacity growth can still copy millions of elements and create large latency.

This matters in:

- Real-time systems needing bounded maximum latency.
- Interactive applications needing steady responsiveness.
- Services with strict tail latency requirements.
- Large data pipelines needing to avoid long pauses.

One latency-reduction technique is incremental migration: after allocating the new region, each subsequent operation moves only a fixed number of elements from the old region to the new region. During migration, the structure must track which region each element resides in and ensure consistent reads/writes.

This technique can spread copying work across many operations to reduce per-call time spikes, but complicates the structure and needs a separate proof for correctness, time, and memory.

## 17. Implementation and empirical measurement

When measuring a dynamic array, record:

- Number of append and removeLast calls.
- Capacity \(C\) before and after each change.
- Number of elements copied in each growth or shrink.
- Total number of bytes moved.
- Number of memory allocations and deallocations.
- Time of each individual operation and latency percentiles.
- Peak capacity when old and new regions coexist.

Different operation sequences should be tested:

1. Append only to observe doublings.
2. Append to a large size and then delete gradually to observe shrinks.
3. Alternate append and removeLast around the half threshold.
4. Alternate operations around the quarter threshold and full threshold.
5. Repeat multiple grow-and-shrink cycles to compare a policy with hysteresis against one without a lag zone.

When comparing, separate allocation time, copying time, and logical size update time. Measuring a regular append does not represent an append causing resize; conversely, measuring only resizes exaggerates the average cost of the entire sequence.

## 18. Threshold design procedure

When building a structure that can grow and shrink capacity, answer:

1. What condition triggers capacity growth?
2. What multiple of the old capacity is the new capacity?
3. What condition triggers capacity shrink?
4. What is the new capacity after shrinking?
5. After resizing, does the new load factor lie far enough from the next resize threshold?
6. How many additions or deletions are needed to reach a threshold again?
7. How many elements or bytes must each resize copy?
8. Can a potential function be chosen reflecting accumulated work in both the full and sparse regimes?
9. Is the potential non-negative on every valid state?
10. Do peak memory and single-operation latency meet application requirements?

With the policy of doubling and halving when element count reaches one-quarter, the function:

\[
\Phi(n,C)=
\begin{cases}
2n-C,&n\geq C/2\\
C/2-n,&n<C/2
\end{cases}
\]

enables proving constant amortized cost for both append and removeLast in the per-element copy model.

## 19. Common mistakes

- **Growing and shrinking at the same threshold.** Alternating add–delete operations can trigger continuous resizes.
- **Looking only at regular append cost.** An append when full can copy the entire array.
- **Assuming deleting an element always frees memory.** Reducing logical size does not mean allocated capacity has decreased.
- **Shrinking too early.** If the new array is nearly full, the next addition can immediately grow capacity.
- **Ignoring the state after resize.** One must compute the new load factor to determine the distance to the next resize.
- **Confusing the amortized bound with the worst-case bound.** A resize operation can still take \(\Theta(n)\).
- **Using a potential function suited only for growth.** When shrinking also exists, potential must be accounted for in the sparse array regime.
- **Not accounting for the initial state.** If the array starts with large capacity, the total bound must add initial potential.
- **Ignoring memory initialization cost.** An allocator may have to initialize the entire new region, not just copy active elements.
- **Measuring only average time.** Resize latency can matter even though amortized cost is constant.

## 20. Practice exercises

**Exercise 1.** An array has capacity \(C=64\), and the element count drops to 16. Under the policy of halving when \(n\leq C/4\), what is the new capacity and what is the load factor after shrinking?

**Solution hint:** New capacity is 32. Load factor is \(16/32=1/2\). The array can accept 16 more elements before becoming full.

**Exercise 2.** Why can a policy that shrinks capacity immediately when \(n=C/2\) and reduces capacity to \(C/2\) cause thrashing?

**Solution hint:** After shrinking, the new array is full. One append must grow capacity; a subsequent remove brings size back to the shrink threshold. An alternating sequence can cause resizes and copy \(\Theta(C)\) elements on nearly every operation.

**Exercise 3.** With the given potential function, compute the amortized cost of an append that grows the array from capacity \(C\) to \(2C\).

**Solution hint:** Before the operation \(n=C\), so \(\Phi_{\text{before}}=C\). After the operation \(n'=C+1,C'=2C\), so \(\Phi_{\text{after}}=2\). Actual cost is \(C+1\), therefore amortized cost is \((C+1)+(2-C)=3\).

**Exercise 4.** If each element is a variable-sized object, why might an \(O(1)\) amortized bound in operation count not fully reflect data movement time?

**Solution hint:** The per-element bound assumes the cost of copying one element is constant. If variable-sized objects must be deep-copied, the cost depends on total bytes or content size moved. Analysis by bytes or a fixed element-size assumption is needed.

## Conclusion

A dynamic array needs two distinct thresholds to avoid alternating additions and deletions from continuously triggering reallocations. The policy of doubling when full and halving when the element count is at most one-quarter of capacity creates a sufficiently large lag between resizes. The potential function increases when the array is near full or becomes sparse, so regular operations accumulate credit to pay copying costs at the next growth or shrink. A resize operation can still take linear time, yet the total cost of a sequence of \(m\) operations is \(O(m)\) given fixed initial state and bounded per-element move cost. When implementing, one must additionally consider element size, allocator cost, peak memory, and single-operation latency requirements.
