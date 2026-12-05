# Exponentially growing dynamic arrays and cumulative copying cost

A dynamic array (*dynamic array*) provides a sequence of elements that can grow in size as the program adds data. Unlike fixed-capacity arrays, a dynamic array manages two separate quantities: **logical size**, which is the number of elements currently present, and **capacity**, which is the number of slots allocated. When the size reaches the capacity, the structure must allocate a larger memory region and move the old elements to the new region.

If adding one element only needs to write that element into the next empty slot, then the operation has constant cost. But at the moment capacity runs out, a single addition may have to copy all existing elements. Therefore, there are additions that take \(\Theta(n)\), even though the average cost across an entire sequence of operations is only constant.

A common strategy is to grow capacity exponentially, such as doubling: 1, 2, 4, 8, 16, ... Because the spacing between expansions grows progressively, the total number of elements that must be copied after n additions is only O(n), not O(n²). This analysis is an important example of **amortized analysis**: we evaluate the total cost of a sequence of operations and distribute the expensive expansion cost across many cheaper addition operations.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; at the same time we examine lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Amortized Analysis** chapter and focuses on exponentially growing dynamic arrays, cumulative copying cost, amortized cost per addition, and the trade-off between time and memory.

After the lesson, you can:

- Distinguish the logical size and the allocated capacity of a dynamic array.
- Describe the append operation and when the memory region needs to be expanded.
- Compute the total number of copied elements when capacity grows by a fixed factor greater than 1.
- Prove that the total cost of n additions is O(n) and the amortized cost per addition is O(1).
- Distinguish amortized cost from probabilistic average-case cost and the worst-case cost of an individual operation.
- Use the aggregate method, accounting method, and potential method for analysis.
- Compare growth factors and evaluate excess memory.
- Recognize the impact of expensive element copying, batch additions, and capacity shrinking policies.
- Design empirical measurements to observe cumulative copying cost.

## 1. Two quantities of a dynamic array

A dynamic array usually stores data in a contiguous memory region. The structure needs to track at least two values:

- **size**: number of logical elements currently present.
- **capacity**: maximum number of elements that can be held before having to allocate a larger memory region.

It always holds that:

\[
0\leq size\leq capacity
\]

For example, an array with size = 5 and capacity = 8 currently holds five elements but has room for three more elements without needing to expand.

    data = [A, B, C, D, E, _, _, _]
    size = 5
    capacity = 8

The unused slots do not belong to the logical element sequence. When traversing the array, the program only processes positions from 0 to size-1.

### 1.1. Static arrays and dynamic arrays

A static array has a predetermined capacity. Index access is usually O(1), but if more elements are needed than the initial capacity, another structure must be created or an error reported.

A dynamic array keeps an interface similar to a regular array while automatically expanding when full. It usually maintains a contiguous memory region to support O(1) index access, so expanding may require allocating a new region and copying data.

### 1.2. Why not allocate just one slot each time?

A simple option is that every time an element is added, allocate a new region larger by exactly one slot, copy all old data, and then add the new element.

After n additions, the number of copied elements is:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}2
\]

The total cost is \(\Theta(n^2)\). Almost every addition can end up copying nearly all existing data, so this approach is inefficient.

Growing capacity exponentially solves the problem by spacing expansions farther apart as the array grows larger.

## 2. The append operation and capacity expansion

Suppose a dynamic array has size = n and capacity = C. The append(x) operation adds x to the end of the sequence.

If \(n<C\), there is at least one empty slot. We write x at position n and increment size by one:

    function append(x):
        if size < capacity:
            data[size] = x
            size = size + 1
            return

If \(n=C\), the array is full. We need to:

1. Choose a new capacity greater than C.
2. Allocate a new memory region.
3. Copy the C existing elements.
4. Write x at position C.
5. Update the region pointer, size, and capacity.
6. Free the old region when required by memory management.

Pseudocode:

    function append(x):
        if size == capacity:
            new_capacity = choose_larger_capacity(capacity)
            new_data = allocate(new_capacity)

            for i = 0 to size - 1:
                new_data[i] = data[i]

            data = new_data
            capacity = new_capacity

        data[size] = x
        size = size + 1

In the basic analysis model, copying one element and writing one new element have constant cost. If the array is full with C elements, a single append causes C copies and one new write, so the cost of that call is \(\Theta(C)\).

### 2.1. Actual cost of one append

There are two types of operations:

| State before append | Main work | Cost |
|---|---|---:|
| Empty slot available | Write new element, increment size | \(\Theta(1)\) |
| Full | Allocate, copy C elements, write new element | \(\Theta(C)\) |

Therefore, the statement "append is always O(1)" is inaccurate if speaking about the worst-case cost of each individual operation. The accurate statement is that append has **amortized cost O(1)** when capacity grows exponentially and a suitable sequence of operations is considered.

### 2.2. Structure invariants

After each successful append operation:

- size increases by exactly one.
- All old elements keep their original order.
- The new element lies at the old size index.
- \(size\leq capacity\).
- Logical data is not lost when the memory region is expanded.

These conditions both describe the correctness of the operation and help determine the exact number of elements that must be copied: only the size logical elements, not the entire unused capacity.

## 3. Exponential capacity growth

Choose a growth factor \(g>1\). When the array is full with capacity C, the new capacity is approximately:

\[
C_{\text{new}}=gC
\]

Because capacity must be an integer, an implementation may use ceiling rounding or an equivalent rule, while ensuring the new capacity is strictly greater than the old capacity.

For example, with g = 2 and initial capacity 1:

\[
1,2,4,8,16,32,\ldots
\]

This is a geometric progression. After each expansion, the number of empty slots grows substantially, so more appends must occur before the next expansion.

### 3.1. Example with 13 elements

Suppose we start with capacity = 1 and double when full. When adding 13 elements, the expansions have capacities:

| Capacity before expansion | Capacity after expansion | Number of elements to copy |
|---:|---:|---:|
| 1 | 2 | 1 |
| 2 | 4 | 2 |
| 4 | 8 | 4 |
| 8 | 16 | 8 |
| Total | | 15 |

Besides the 15 element copies, the algorithm writes 13 new elements. The total units of work in this model is 28.

If allocating one slot at a time, the same 13 additions would copy:

\[
0+1+\cdots+12=78
\]

The doubling dynamic array needs only 15 copies in this example.

### 3.2. Number of expansions

After k expansions with factor g, the capacity is approximately:

\[
C_k=C_0g^k
\]

To hold n elements, we need:

\[
C_0g^k\geq n
\]

Which implies:

\[
k\geq\log_g\left(\frac{n}{C_0}\right)
\]

Therefore, the number of expansions is:

\[
O(\log_g n)=O(\log n)
\]

for constant g greater than 1 and fixed initial capacity.

The number of expansions grows very slowly with n. When size doubles, the number of expansions increases by only one if g = 2.

## 4. Total copying cost by geometric progression

Suppose capacity starts at C0 and grows by factor g. The old capacities that must be copied form the sequence:

\[
C_0,\ C_0g,\ C_0g^2,\ldots,C_0g^k
\]

The total number of copied elements is the sum of the old capacities at each expansion.

For a geometric series, the finite sum has the formula:

\[
1+g+g^2+\cdots+g^k
=\frac{g^{k+1}-1}{g-1}
\]

Multiplying by C0:

\[
S=C_0\frac{g^{k+1}-1}{g-1}
\]

Because g is a constant greater than 1, this sum is proportional to the largest term:

\[
S=O(C_0g^k)
\]

Since the capacity before the last expansion is less than n and the new capacity is larger by only a fixed factor, the total number of copied elements is O(n).

### 4.1. Proof by reverse sum

A more direct view is to let \(C_k\) be the largest old capacity that had to be copied. Earlier capacities are smaller geometrically:

\[
C_k,\frac{C_k}{g},\frac{C_k}{g^2},\ldots
\]

Therefore:

\[
\begin{aligned}
S
&\leq C_k\left(1+\frac1g+\frac1{g^2}+\cdots\right)\\
&=C_k\frac{1}{1-\frac1g}\\
&=C_k\frac{g}{g-1}
\end{aligned}
\]

Because the largest old capacity \(C_k\) is smaller than n at the moment expansion is needed, we have:

\[
\boxed{S<\frac{g}{g-1}n}
\]

This inequality shows that the total number of copied elements is only O(n) for every fixed factor g greater than 1.

### 4.2. The doubling case

With g = 2:

\[
S<\frac{2}{2-1}n=2n
\]

So after n appends, the total number of old elements that must be copied is less than 2n under the model starting from constant capacity.

In addition, each append writes one new element, for a total of n writes. Therefore:

\[
T(n)\leq n+2n=3n
\]

Ignoring other constant cost terms:

\[
\boxed{T(n)=O(n)}
\]

### 4.3. Lower bound and tight conclusion

Each element in n appends must be written at least once into the array. Thus the total cost has lower bound \(\Omega(n)\).

Combined with the upper bound O(n):

\[
\boxed{T(n)=\Theta(n)}
\]

This is the total cost of n appends, not the worst-case cost of a single append.

## 5. Amortized cost per append

Amortized cost (*amortized cost*) analyzes a sequence of operations and computes a guaranteed average cost per operation in the sequence. It does not require every individual operation to have the same cost.

With n appends and total cost \(\Theta(n)\):

\[
\frac{T(n)}{n}=\Theta(1)
\]

Therefore, the amortized cost of append is:

\[
\boxed{O(1)}
\]

This means a sequence of n appends has linear total cost. A specific append can still take \(\Theta(n)\) when it must expand and copy the array.

### 5.1. Not every addition is cheap

With capacity doubling:

- Most additions only write into an empty slot.
- A small number of additions must copy the entire array.
- The number of expensive calls is O(log n).
- The total number of copied elements is O(n).

If one observes only a single append right when the array is full, time can be seen growing with the current size. If one observes the entire sequence of operations, the cost per addition is bounded by an amortized constant.

### 5.2. Amortized is not probabilistic expectation

Probabilistic average-case cost depends on a probability distribution of inputs or states. For example, one might assume added values are random and compute expected time.

Amortized analysis does not need a randomness assumption. It proves a bound on the total cost of every valid operation sequence under the stated model.

Therefore:

- **Worst-case of one append:** can be \(\Theta(n)\).
- **Amortized of append:** O(1) over an append sequence with geometric growth.
- **Expected of append:** is a different concept, requiring a specific probability model.

## 6. Aggregate method (aggregate analysis)

The aggregate method directly computes the total cost of a sequence of n operations and divides by n to obtain the amortized bound.

For a doubling dynamic array:

1. There are n writes of new elements.
2. Expansions copy old capacities 1, 2, 4, 8, ...
3. The sum of copied old capacities is less than 2n.
4. Total cost is less than a constant times n.

Therefore:

\[
T(n)<3n
\]

in the model that counts writing or copying one element as one unit.

The average amortized cost per append is less than 3 units in this model:

\[
\hat c\leq 3
\]

The notation \(\hat c\) represents amortized cost, while \(c_i\) is the actual cost of the i-th operation.

### 6.1. Why not divide the cost of expansions by the number of expansions?

If we only take the total copying cost and divide by the number of expansions, we do not get the cost per append. The number of expansions is only O(log n), whereas the sequence has n addition operations.

The denominator must be the number of operations we are analyzing, namely n appends. Then the O(n) total cost yields an O(1) amortized bound per operation.

### 6.2. Aggregate for any growth factor

For g > 1, the total number of copied elements is less than:

\[
\frac{g}{g-1}n
\]

Adding n writes of new elements:

\[
T(n)<\left(1+\frac{g}{g-1}\right)n
\]

Because g is constant, the coefficient in front of n is also constant. Therefore the total cost is still O(n) and the amortized cost per append remains O(1).

## 7. Accounting method (accounting method)

The accounting method assigns an amortized fee to each operation. When an operation is cheaper than its assigned fee, the surplus is kept as credit to pay for future expensive operations.

For a doubling array, we can charge 3 units for each append:

- 1 unit pays the cost of writing the new element.
- 2 units go into the credit fund to pay for future copies.

After n appends, total fees collected are 3n. One unit per write has used n units; the remaining fund has 2n units to pay for copying.

By the aggregate proof, the total number of copied elements is less than 2n. Therefore, the credit fund is always enough to pay copying costs throughout the entire sequence.

### 7.1. Meaning of credit

Credit is not real money or extra memory. It is a bookkeeping device to prove that the cost of expansions has already been distributed across earlier appends.

A normal append operation does not spend its entire 3-unit fee. The unused part accumulates, and then pays for an append that has to copy many elements.

### 7.2. When the growth factor differs from 2

With factor g, the total copy bound is less than \(g n/(g-1)\). One can choose a constant fee large enough to cover both new writes and copying. A convenient bound in the basic model is:

\[
\hat c\leq 1+\frac{g}{g-1}
\]

This coefficient depends on g but does not depend on n if g is fixed greater than 1.

## 8. Potential method (potential method)

The potential method tracks a quantity \(\Phi\) representing accumulated work or remaining credit in the data structure.

The amortized cost of operation i is defined as:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

Where:

- \(c_i\) is the actual cost of operation i.
- \(\Phi_{i-1}\) is the potential before the operation.
- \(\Phi_i\) is the potential after the operation.

Summing over n operations:

\[
\begin{aligned}
\sum_{i=1}^{n}\hat c_i
&=\sum_{i=1}^{n}c_i+
\sum_{i=1}^{n}(\Phi_i-\Phi_{i-1})\\
&=\sum_{i=1}^{n}c_i+\Phi_n-\Phi_0
\end{aligned}
\]

Intermediate potential terms telescope. If \(\Phi_0=0\) and potential is always non-negative, total actual cost does not exceed total amortized cost:

\[
\sum c_i\leq\sum\hat c_i
\]

### 8.1. Choosing potential for a doubling array

Let:

- n be size.
- C be capacity.
- \(0\leq n\leq C\).

With the doubling strategy, choose:

\[
\boxed{\Phi=2n-C}
\]

On states reachable in an append sequence starting from an empty array and expanding when full, this potential is non-negative:

- Immediately after expansion, n is nearly half of C so \(\Phi\) is small.
- Each append without expansion increases n by one, keeps C unchanged, and increases potential by 2.
- When the array is full, \(\Phi=C\), large enough to pay for the next copy.

### 8.2. Append without expansion

The actual cost is only one write:

\[
c_i=1
\]

Size increases by one, capacity is unchanged. Because \(\Phi=2n-C\), potential increases by 2:

\[
\Delta\Phi=2
\]

Amortized cost:

\[
\hat c_i=1+2=3
\]

### 8.3. Append that doubles the array

Suppose before the operation, the array is full:

\[
n=C
\]

The operation must copy C old elements, write the new element, and set new capacity to 2C.

Actual cost:

\[
c_i=C+1
\]

Potential before the operation:

\[
\Phi_{\text{old}}=2C-C=C
\]

After the operation, new size is C+1 and new capacity is 2C:

\[
\Phi_{\text{new}}=2(C+1)-2C=2
\]

Therefore:

\[
\Delta\Phi=2-C
\]

Amortized cost:

\[
\begin{aligned}
\hat c_i
&=(C+1)+(2-C)\\
&=3
\end{aligned}
\]

Even though the actual cost is C+1, the amortized cost still equals 3 under the model.

### 8.4. The first addition

If an empty array has capacity = 0, the first addition must allocate one slot. We can handle this separately: actual cost is constant and potential after the operation is constant. Therefore, the amortized cost of the first call is also O(1).

If an implementation initializes capacity = 1 with size = 0, the initial formula gives \(\Phi=-1\). A constant 1 can be added to the potential function so initial potential equals 0; adding a constant does not change \(\Delta\Phi\) or the amortized cost of operations.

### 8.5. Conclusion from potential

Each append has amortized cost not exceeding 3 units in the basic doubling model. Therefore, for n appends:

\[
\sum_{i=1}^{n}\hat c_i\leq 3n+O(1)
\]

Because the final potential is non-negative, the total actual cost is also O(n). The potential method gives the same conclusion as the aggregate method while explaining how cost is accumulated and released across structure states.

## 9. Comparing growth factors

The factor g affects both the number of copies and the amount of unused memory.

Bound on total copied elements:

\[
S<\frac{g}{g-1}n
\]

Bound on total work including n new writes and copies:

\[
T(n)<\left(1+\frac{g}{g-1}\right)n
\]

Some common factors:

| Factor g | Copy bound in n | Write and copy bound in n | Excess capacity right after expansion, approx. |
|---:|---:|---:|---:|
| 1.25 | 5n | 6n | 20% |
| 1.5 | 3n | 4n | 33% |
| 2 | 2n | 3n | 50% |
| 3 | 1.5n | 2.5n | 67% |

The factors in the table give bounds in the ideal model and approximate excess ratios right after capacity increases. Actual implementations also depend on rounding, minimum capacity, and the allocator.

### 9.1. Factor close to 1

When g is close to 1, the new capacity is only slightly larger than the old capacity. The array has little empty space after expansion, but expansions happen more frequently.

The coefficient g/(g-1) grows rapidly as g approaches 1. Therefore, the total number of copied elements has a larger constant, though it is still O(n) if g is fixed greater than 1.

### 9.2. Large factor

When g is large, each expansion creates a lot of empty space and reduces the number of copies needed. However, capacity can be substantially larger than size, increasing excess memory.

A large factor can be suitable when copying cost is high and memory is plentiful. It is less suitable when RAM limits are strict or many large dynamic arrays exist simultaneously.

### 9.3. No single factor is optimal for every environment

Choosing g is a trade-off between:

- Total number of copied elements.
- Amount of unused memory.
- Allocation cost.
- Element move cost.
- Behavior of the allocator and operating system.
- Frequency of additions, deletions, and accesses.

Regardless of which factor is chosen, the condition that g must be greater than 1 and independent of n guarantees the O(1) amortized bound for append in the standard model.

## 10. Memory of a dynamic array

After the most recent expansion, capacity can be larger than size. With a fixed growth factor g, capacity remains linearly proportional to the number of elements:

\[
capacity=O(n)
\]

Therefore, total memory allocated for the dynamic array is O(n), including unused slots.

With g = 2, immediately after expansion, size is nearly half of capacity. As additions continue, utilization rises gradually until the array is full.

### 10.1. Excess memory is not copying cost

Two quantities need to be analyzed separately:

- **Cumulative copying cost:** number of times elements are moved across expansions.
- **Excess memory:** number of allocated slots not yet containing logical elements, equal to capacity-size.

A large growth factor can reduce the number of copies while making excess memory larger. A strategy cannot be evaluated solely by append time.

### 10.2. Allocating and freeing the old region

The analysis model usually charges one unit for copying one element. Allocating the new region and freeing the old region also have costs.

If allocating or initializing a new memory region has cost proportional to the new capacity, total capacity allocated across geometric growths is still O(n), because:

\[
C_0+C_1+\cdots+C_k=O(C_k)=O(n)
\]

If the allocator has other costs, such as system locks or garbage collection, actual time may differ from the unit model. The amortized bound of element moves remains a useful analysis, though it does not replace empirical measurement.

## 11. Element copying cost is not necessarily constant

The proofs above assume copying one element costs O(1). This is reasonable when each slot holds a fixed integer or a fixed-size reference.

If each element has variable size or copying cost, the model must be extended.

Let \(w_i\) be the cost of copying the i-th element. The total data movement cost across expansions is the sum of \(w_i\) for elements copied at each step.

If every element has copying cost not exceeding W, we have the bound:

\[
T_{\text{copy}}=O(Wn)
\]

The amortized cost per append is O(W), plus the cost of writing the new element.

### 11.1. Arrays holding references vs. arrays holding objects

An array holding references usually only needs to copy pointers or reference handles when expanding. The cost of moving each slot can be treated as constant.

A structure storing objects directly may have to invoke the object's copy or move function. If an object contains large data and copying is deep (*deep copy*), the cost can depend on content size.

Some languages or libraries use move operations, ownership transfer, or indirect object management to reduce cost. Analysis needs to reflect the actual operation the implementation performs.

### 11.2. Exceptions and safety during expansion

If copying an element can fail or throw an exception, the expansion operation must ensure the structure does not fall into a half-updated state.

A common procedure is to allocate and construct the new region first, switching the data pointer only after all elements have been moved successfully. This is a correctness and memory-safety issue; it can increase temporary memory cost because both old and new regions coexist during expansion.

### 11.3. Peak memory during expansion

If the new region has capacity gC and the old region has capacity C, during copying it may be necessary to hold both regions simultaneously. Peak memory is approximately:

\[
C+gC=(1+g)C
\]

After transferring completes and the old region is freed, only the new region remains. Therefore, peak memory during resize can be larger than memory after the operation; systems with tight RAM limits must account for this temporary phase.

## 12. The reserve operation and batch additions

Many libraries provide a reserve(k) operation to request capacity of at least k before adding data. If the program knows the number of elements to be added in advance, reserve can avoid multiple expansions.

For example:

    data.reserve(expected_count)

    for each item in input:
        data.append(item)

If expected_count is close to accurate, the program may allocate only once. However, reserve does not necessarily change size; it only guarantees capacity.

### 12.1. Calling exact reserve every time can lose the geometric benefit

If a program repeatedly requests reserve(size+1) and the library allocates the exact requested capacity each time, allocation and copying can happen at every step. The total cost can become \(\Theta(n^2)\).

One must distinguish the reserve API from append's automatic growth policy. One should not call exact reserve per element without a clear reason.

### 12.2. Batch additions

If k elements must be added at once, it is possible to expand once to fit size+k. The cost then includes:

- Copying size old elements if expansion is needed.
- Writing k new elements.

The cost is O(size+k) in the unit model. If k is large, the cost of writing the input is already \(\Omega(k)\); expanding once is usually better than many small expansions.

A capacity policy can choose max(gC, size+k) to both preserve geometric growth and immediately satisfy the batch demand.

### 12.3. Knowing input size in advance

If the number of input elements is known beforehand, allocating suitable capacity right at the start can eliminate copying cost during additions. This is an optimization based on input information, though one must weigh whether overestimating wastes memory.

## 13. Deleting elements and shrinking capacity

Append analysis usually assumes only adding elements. If the structure also supports pop or deletion, a shrink policy must be defined.

If the array doubles when full and halves capacity as soon as size drops below half of capacity, an addition/deletion sequence can cause **thrashing**: repeatedly expanding and shrinking as size oscillates around the threshold.

A common policy is:

- Expand when the array is full.
- Shrink to half when size drops to one-quarter of capacity.
- Maintain a minimum capacity to avoid shrinking to 0 too early.

The gap between the growth threshold and the shrink threshold creates a buffer zone (*hysteresis*), helping prevent two large capacity changes from happening consecutively from just a few operations.

### 13.1. One-quarter threshold example

Suppose capacity = C and size drops to \(C/4\). When shrinking capacity to C/2, the array still has relative empty space. Many subsequent appends are needed before it becomes full and must expand again.

If shrinking immediately when size < C/2, a sequence of pops and appends around the boundary can trigger resizes much more frequently.

### 13.2. Mixed append and pop analysis

To prove O(1) amortized cost for sequences having both append and pop, one must choose a potential function reflecting both empty space and usage level, and prove the bound for each operation type.

A proof meant only for append does not automatically cover pop, middle deletion, or reserve. Each operation type can change size, capacity, and potential differently.

If only additions are required, there is no need to include a shrink policy in the model. If both additions and deletions must be supported, define thresholds clearly and then analyze the corresponding operation sequences.

## 14. Worst-case, amortized, and expected

These three analyses answer different questions.

| Concept | Question | Dynamic array |
|---|---|---|
| Worst-case of one append | How much can the single most expensive addition cost? | \(\Theta(n)\) when n elements must be copied |
| Amortized of append | How is the total cost of any sequence of n additions bounded? | O(1) per call |
| Expected cost | What is the expected cost under a probability distribution? | Needs a specific probability model; not needed to prove amortized |

One must not use the word "average" without clarifying whether it refers to an average over an operation sequence or a probabilistic expectation.

### 14.1. Why is amortized still a guaranteed bound?

Aggregate analysis uses the very adversarial sequence of operations that can occur. For any n appends, the number of copied elements is still bounded by a constant times n.

Therefore, the O(1) amortized bound does not depend on data being chosen randomly or having a special order. Element values do not affect the number of copies in the standard dynamic array model.

### 14.2. Per-operation latency

If an application has strict response-time requirements for each operation, O(1) amortized cost may not be enough. A single resize can still cause large latency because many elements must be allocated and copied at once.

Latency-sensitive systems may need to:

- Reserve capacity in advance.
- Split data migration work across multiple steps if the structure allows.
- Use a different data structure that does not require moving all elements.
- Accept trade-offs in memory contiguity or access speed.

Amortized describes total work; it does not guarantee a latency bound for each individual addition.

## 15. Practical implementations and influencing factors

Dynamic array libraries may use different growth factors or allocation policies depending on the current size. One should not assume every language doubles exactly.

Factors to check in library documentation or implementations:

- Growth factor or rule.
- Initial minimum capacity.
- Rounding of new capacity.
- Whether the old memory region is kept during transfer.
- Copying values vs. moving references/objects.
- How reserve and shrink behave.
- Whether pointers or references to elements become invalidated after resize.

### 15.1. Pointers and references

If a dynamic array allocates a new region, the address of the old region can change. Pointers, iterators, or references pointing to old elements may become invalidated after expansion.

This is a consequence of contiguous memory storage. Code using dynamic arrays must follow the library's reference validity rules.

### 15.2. In-place expansion capability

An allocator may sometimes expand a memory region in place without copying data. This can make a specific resize faster.

However, standard analysis does not rely on that capability. It assumes a new region must be allocated and all old elements must be moved, yielding a safe bound for the operation sequence.

### 15.3. Size limits and overflow

When computing new capacity as gC, multiplication can overflow integer types or exceed address limits. Implementations must check limits before allocating and return an appropriate error if unable to expand.

If maximum capacity has already been reached, append success can no longer be guaranteed merely by increasing capacity. This is a system resource limit, not a case solved by amortized analysis.

## 16. Empirical measurement of copying cost

To test the model, measure both time and the number of copied elements. Measuring only total time can obscure expensive resizes due to system noise.

A useful measurement records:

- Number of appends.
- Capacity sequence after each expansion.
- Number of elements copied at each step.
- Total number of copied elements.
- Number of allocations.
- Time of each individual append.
- Total time.
- Peak memory if measurement tools allow.

### 16.1. Doubling experiment

Run n appends with increasing n, such as 1,000, 2,000, 4,000, 8,000, and 16,000. Count the total number of copied elements.

With the doubling strategy, the total number of copies must grow linearly with n. The ratio of copies to n will be bounded by a constant; the specific value depends on initial capacity and where n sits in the capacity cycle.

### 16.2. Sawtooth time plot

The time of each individual append typically takes the form:

- Many short operations while capacity remains.
- A tall spike when the array is full and must copy.
- A longer stretch of cheap append operations.
- Another tall spike at the next expansion.

Latency spikes grow with array size at resize time, yet the spacing between spikes also grows exponentially.

This is the empirical picture of the difference between per-operation worst-case and sequence-wide amortized cost.

### 16.3. Comparing growth factors

One can simulate factors 1.5, 2, and 3 on the same data sequence. Compare:

- Total number of copied elements.
- Final capacity.
- Excess memory.
- Number of resizes.
- Total time.

Ensure the same measurement method and element type are used. If the allocator or runtime has its own policies, measured results reflect those policies too; the environment must be documented so others interpret correctly.

## 17. Procedure for analyzing a dynamic array

When evaluating a dynamic array structure, follow this sequence:

1. **Identify size and capacity.** Do not confuse logical element count with allocated slot count.
2. **Describe append.** Clearly state the case with space remaining and the case requiring resize.
3. **Determine growth factor g.** If capacity does not grow by a fixed factor, analyze the actual policy.
4. **List copied old capacities.** For example 1, 2, 4, 8, ...
5. **Sum the geometric series.** Prove total copies are O(n).
6. **Add new write cost.** There are n writes for n elements.
7. **Separate per-operation cost.** Resize can be \(\Theta(n)\), regular append O(1).
8. **Compute amortized cost.** Total O(n) divided by n operations gives O(1).
9. **Examine excess memory.** Capacity remains O(n), though growth factor affects unused space.
10. **Examine element cost.** If copy or move is not O(1), include that cost in the model.
11. **Examine other operations.** Pop, deletion, reserve, and shrink need separate analysis.
12. **Measure empirically.** Record copy counts and per-operation times to observe both total cost and latency spikes.

## 18. Self-check exercises

### Exercise 1: Distinguishing size and capacity

An array has size = 9 and capacity = 16. How many more elements can it add without needing to resize?

**Reference answer:** It can add 7 elements. After each addition, size increases by one; when size reaches 16, the array is full.

### Exercise 2: Counting copies when doubling

An array starts with capacity = 1 and has 13 elements added. What are the old capacities at the expansions and what is the total number of copied elements?

**Reference answer:** Old capacities are 1, 2, 4, and 8. Total number of copies is \(1+2+4+8=15\).

### Exercise 3: Total cost of slot-by-slot allocation

If every addition allocates exactly one new slot and copies all old elements, how many copies do n additions cause?

**Reference answer:**

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}2=\Theta(n^2)
\]

### Exercise 4: Total copy bound

With growth factor g > 1, by what expression in n is the total number of copied elements bounded?

**Reference answer:**

\[
S<\frac{g}{g-1}n
\]

under the exponential capacity growth model with fixed factor and constant initial capacity.

### Exercise 5: Amortized cost

Why can append have O(1) amortized cost even though an individual append can take \(\Theta(n)\)?

**Reference answer:** Because the total cost of n appends is O(n). Cheap appends accumulate unused cost to pay for the few expensive resizes.

### Exercise 6: Amortized and probability

Is it necessary to assume added elements are random to prove append has O(1) amortized cost?

**Reference answer:** No. Amortized analysis is based on a bound on the total cost of the operation sequence, needing no probability distribution over data.

### Exercise 7: Potential

With the doubling strategy, choose \(\Phi=2n-C\). If an append does not resize, how much does potential change?

**Reference answer:** Size increases by one and capacity stays unchanged, so potential increases by 2. Actual cost is 1, amortized cost is \(1+2=3\).

### Exercise 8: Append causing resize

An array is full with size = capacity = C. After append, capacity becomes 2C and size becomes C+1. What is the actual cost in the copy-and-write model?

**Reference answer:** Copying C old elements and writing one new element, so the cost is C+1.

### Exercise 9: Growth factor trade-off

How does a larger growth factor g generally change copy count and excess memory?

**Reference answer:** Larger g gives a smaller constant for total copies but leaves more empty slots right after resize. g close to 1 saves excess capacity but copies more frequently.

### Exercise 10: Sawtooth phenomenon

Why can the time of individual appends show tall spikes spaced farther and farther apart?

**Reference answer:** Spikes appear when the array is full and must copy all elements. With doubling, capacity doubles so the number of cheap appends between two resizes also grows exponentially.

## 19. Key takeaways

A dynamic array separates logical size from allocated capacity. When space remains, append only writes the new element in O(1) cost. When full, a single append may have to allocate a new region and copy \(\Theta(n)\) elements.

If capacity grows by a fixed factor \(g>1\), the old capacities form a geometric progression. The total number of copied elements is bounded by:

\[
S<\frac{g}{g-1}n
\]

With doubling, total copies are less than 2n. Adding n writes of new elements, the total cost of n appends is O(n), so the amortized cost per call is O(1). An individual operation can still take \(\Theta(n)\); amortized is a bound on a sequence of operations, not a promise on the latency of each single addition and not a probabilistic expectation.

A large growth factor reduces the number of copies while increasing excess memory. When analyzing a real implementation, one must consider size, capacity, element copy/move cost, reserve, deletion operations, shrink policy, and allocation cost. Measuring copied element counts, total time, and per-append latency separately helps reconcile the amortized model with real behavior.
