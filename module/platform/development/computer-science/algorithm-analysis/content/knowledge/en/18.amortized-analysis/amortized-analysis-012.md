# Initial potential, potential lower bound, and telescoping sums

The potential method analyzes amortized cost by assigning a potential value to each state of a data structure. Potential represents the amount of accumulated work or the portion of cost that can be used to offset expensive operations in the future. The amortized cost of an operation equals its actual cost plus the change in potential.

The core idea lies in the telescoping sum. When summing the amortized costs of consecutive operations, the potentials at intermediate states cancel pairwise. Only the initial potential and the final potential remain. Therefore, to derive an upper bound on the total actual cost, we must know the initial potential and a lower bound on the potential at the final state.

If the potential is always non-negative, the final potential cannot be less than 0. If the potential is only guaranteed to be greater than or equal to a constant \(L\), we must retain \(L\) in the calculation. Ignoring the initial potential or assuming the final potential is 0 without justification can invalidate the analysis conclusion.

This lesson belongs to the **Amortized Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson focuses on initial potential, the lower bound of a potential function, the telescoping sum formula, and how to use them to prove bounds for an entire sequence of operations.

## 1. Actual cost and states of the structure

Consider a data structure going through a sequence of \(m\) operations:

\[
\sigma_1,\sigma_2,\ldots,\sigma_m.
\]

Let:

- \(D_0\) be the initial state before the first operation.
- \(D_i\) be the state after executing operation \(\sigma_i\).
- \(c_i\) be the actual cost of operation \(\sigma_i\), measured under the chosen model.
- \(\Phi(D_i)\) be the potential assigned to state \(D_i\).

Actual cost may count comparisons, assignments, element moves, memory allocations, or a combination of primitive operations. What matters is defining the cost model consistently before analyzing.

The function \(\Phi\) is a mathematical tool. The data structure does not necessarily need to store a potential variable in the program. We can compute \(\Phi(D)\) from properties of the state, such as the number of elements in a stack, the number of 1-bits in a counter, or the number of elements exceeding a table's capacity threshold.

## 2. Definition of amortized cost via potential

For the \(i\)-th operation, the amortized cost is defined as:

\[
\boxed{
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1})
}
\]

Where:

- \(c_i\) is the actual operation cost.
- \(\Phi(D_{i-1})\) is the potential before the operation.
- \(\Phi(D_i)\) is the potential after the operation.
- \(\widehat{c_i}\) is the amortized cost used in the analysis.

If an operation increases the potential, the increase is added to the amortized cost. We can interpret this as the operation accumulating extra work for the future.

If an operation decreases the potential, the potential change is negative and the amortized cost is smaller than the actual cost. The decrease is used like credit accumulated from previous operations.

The amortized cost of an operation can be negative. That does not mean the actual operation has negative cost; it only means the operation is releasing more potential than the actual cost it consumes.

## 3. Telescoping sum

Summing the amortized cost formula for \(m\) operations:

\[
\sum_{i=1}^{m}\widehat{c_i}
=\sum_{i=1}^{m}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right).
\]

Splitting the sums:

\[
\sum_{i=1}^{m}\widehat{c_i}
=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}\Phi(D_i)
-\sum_{i=1}^{m}\Phi(D_{i-1}).
\]

Writing out the potential terms separately:

\[
\begin{aligned}
&[\Phi(D_1)+\Phi(D_2)+\cdots+\Phi(D_m)]\\
-&[\Phi(D_0)+\Phi(D_1)+\cdots+\Phi(D_{m-1})].
\end{aligned}
\]

Every intermediate state potential appears once with a plus sign and once with a minus sign. They cancel out, leaving only the two endpoints:

\[
\Phi(D_m)-\Phi(D_0).
\]

Therefore:

\[
\boxed{
\sum_{i=1}^{m}\widehat{c_i}
=\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0)
}
\]

Rearranging terms, we obtain the most important formula:

\[
\boxed{
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
}
\]

The total actual cost equals the total amortized cost plus the initial potential minus the final potential.

## 4. Why do we need a potential lower bound?

Suppose we have proved that the total amortized cost does not exceed a bound \(A\):

\[
\sum_{i=1}^{m}\widehat{c_i}\leq A.
\]

To bound the total actual cost, we use:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
\]

If we know that every valid state satisfies:

\[
\Phi(D)\geq L,
\]

then in particular:

\[
\Phi(D_m)\geq L.
\]

It follows that:

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq A+\Phi(D_0)-L.
}
\]

This is why the lower bound of the potential must be stated explicitly. We do not need to know the exact final potential; only a sufficiently good lower bound is needed.

The most common case is \(\Phi(D)\geq0\). Then \(L=0\) and:

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\widehat{c_i}+\Phi(D_0).
}
\]

If the initial state has potential equal to 0, the formula simplifies further:

\[
\sum_{i=1}^{m}c_i
\leq\sum_{i=1}^{m}\widehat{c_i}.
\]

However, one must not assume \(\Phi(D_0)=0\) by default. That holds only when the potential function and the initial state actually give the value 0.

## 5. Non-negative potential is a sufficient condition, not a necessary one

A potential function can take negative values. What is required to use the amortized formula is that the potential must have a lower bound over every state that can appear in the sequence being analyzed.

For example, if:

\[
\Phi(D)\geq -5
\]

for all valid states, we choose \(L=-5\) and deduce:

\[
\sum c_i
\leq
\sum\widehat{c_i}+\Phi(D_0)+5.
\]

We can also normalize the potential function by shifting it upward:

\[
\Psi(D)=\Phi(D)-L.
\]

Then \(\Psi(D)\geq0\). At the same time:

\[
\Psi(D_i)-\Psi(D_{i-1})
=\Phi(D_i)-\Phi(D_{i-1}),
\]

so the amortized costs do not change. The initial potential after normalization is:

\[
\Psi(D_0)=\Phi(D_0)-L.
\]

Therefore, the core requirement is having a finite lower bound and including the distance from the initial potential to the lower bound in the result.

## 6. Distinguishing potential lower bound from complexity lower bound

Two concepts have similar names but different meanings:

- **Potential lower bound:** a number \(L\) such that \(\Phi(D)\geq L\) for all valid states. It helps turn total amortized cost into an upper bound on total actual cost.
- **Complexity lower bound:** a statement such as \(\Omega(n)\), indicating that a problem or algorithm requires at least an amount of work growing as \(n\) in a specific model.

A potential lower bound does not say that the algorithm needs at least \(L\) operations. It is a bound on the state analysis function, not a complexity lower bound on the problem.

## 7. Numerical example of a telescoping sum

Suppose three operations have actual costs:

\[
c_1=3,\qquad c_2=7,\qquad c_3=2.
\]

Potentials at the four states:

\[
\Phi(D_0)=4,\quad
\Phi(D_1)=6,\quad
\Phi(D_2)=3,\quad
\Phi(D_3)=2.
\]

Compute amortized costs:

\[
\widehat{c_1}=3+(6-4)=5,
\]

\[
\widehat{c_2}=7+(3-6)=4,
\]

\[
\widehat{c_3}=2+(2-3)=1.
\]

Total amortized cost:

\[
5+4+1=10.
\]

Total actual cost:

\[
3+7+2=12.
\]

By the telescoping formula:

\[
10+\Phi(D_0)-\Phi(D_3)
=10+4-2=12.
\]

The intermediate potentials 6 and 3 canceled completely. If we know the potential is always non-negative, we only need to use the bound:

\[
\sum c_i\leq10+4=14.
\]

The bound 14 is not as tight as the actual cost 12, but it is still a valid upper bound. If we know the potential is always at least 2, we get a better bound:

\[
\sum c_i\leq10+4-2=12.
\]

## 8. Initial potential does not have to be 0

The initial state may already contain data or work accumulated beforehand. Then the initial potential can be positive.

Suppose a structure starts with:

\[
\Phi(D_0)=p_0
\]

and the potential is always non-negative. If every operation has amortized cost at most \(a\), then:

\[
\sum_{i=1}^{m}\widehat{c_i}\leq ma.
\]

It follows that:

\[
\boxed{
\sum_{i=1}^{m}c_i\leq ma+p_0.
}
\]

The term \(p_0\) is the credit already available in the initial state under the analysis model. It can offset actual operations that are more expensive than the amortized level.

If \(p_0=O(1)\), this term does not change the asymptotic order when \(m\) is large. If \(p_0=O(n)\), it must not be dropped when concluding a bound in terms of \(n\).

### 8.1. Example of a stack not empty at the start

Suppose the stack initially has \(s_0\) elements and the potential function is the current number of elements:

\[
\Phi(D)=|S|.
\]

Then:

\[
\Phi(D_0)=s_0.
\]

If we perform \(p\) pushes and pop or multipop operations, we will prove that the amortized cost of each push is at most 2, while each removal operation has amortized cost at most 0. Since the final potential is non-negative:

\[
T_{\mathrm{total}}\leq2p+s_0.
\]

If we forget the initial potential, we only prove the bound \(2p\) for the case of an initially empty stack. For a stack that already has elements, that bound can miss the cost needed to remove the initial elements.

### 8.2. Initialization cost must be accounted for

Initial potential is not a free resource. If the initial structure was created by a process with a cost that the problem requires counting from the beginning, that construction cost must be added:

\[
T_{\mathrm{end-to-end}}
=T_{\mathrm{init}}+T_{\mathrm{operations}}.
\]

An analysis starting only at \(D_0\) can treat \(D_0\) as a pre-supplied state, but then the conclusion applies only to the operation sequence after the starting point. If the potential \(p_0\) reflects work already paid during initialization, one must not count that credit as though it appeared for free.

## 9. Classic example: stack with multipop

Consider a stack supporting three operations:

- **PUSH(x):** add an element to the top.
- **POP():** remove an element at the top if the stack is not empty.
- **MULTIPOP(k):** remove up to \(k\) elements at the top, stopping when \(k\) elements are removed or the stack is empty.

If counting each addition or removal of an element as one unit of cost:

- PUSH has actual cost 1.
- POP has actual cost 1 if the stack is not empty.
- MULTIPOP(k) has actual cost equal to the number of elements actually removed.

A single MULTIPOP(k) can take \(\Theta(k)\), so the individual worst-case bound is not constant.

Choose the potential function:

\[
\boxed{\Phi(D)=\text{number of elements currently in the stack}.}
\]

We have:

\[
\Phi(D)\geq0
\]

and if the stack is initially empty then \(\Phi(D_0)=0\).

### 9.1. Analysis of PUSH

A push operation:

- Incurs actual cost \(c_i=1\).
- Increases the number of elements by 1, so \(\Delta\Phi=+1\).

Amortized cost:

\[
\widehat{c_i}=1+1=2.
\]

Each push loads one extra unit of potential so that it can pay for a future removal.

### 9.2. Analysis of POP

If the stack is not empty:

- Actual cost \(c_i=1\).
- Number of elements decreases by 1, so \(\Delta\Phi=-1\).

Amortized cost:

\[
\widehat{c_i}=1-1=0.
\]

The pop operation uses one unit of potential accumulated when the element was inserted.

If the stack is empty and the operation is defined to return immediately, the actual cost is 0, the potential is unchanged, and the amortized cost is also 0.

### 9.3. Analysis of MULTIPOP

Suppose the operation actually removes \(r\) elements, with:

\[
r=\min(k,|S|).
\]

Then:

- Actual cost \(c_i=r\).
- The number of elements in the stack decreases by \(r\), so \(\Delta\Phi=-r\).

Amortized cost:

\[
\widehat{c_i}=r-r=0.
\]

A multipop can take a lot of actual time, but it consumes exactly the amount of potential accumulated from previous pushes.

### 9.4. Bound for the entire sequence

Let \(p\) be the number of pushes. The total amortized cost does not exceed \(2p\). For an initially empty stack:

\[
\sum c_i
\leq\sum\widehat{c_i}
\leq2p.
\]

If the initial stack has \(s_0\) elements, the initial potential is \(s_0\), so:

\[
T(m)\leq2p+s_0.
\]

The result shows that a sequence of push, pop, and multipop operations has total cost linear in the number of operations plus the initial number of elements, even though an individual multipop operation can cost linear in the number of removed elements.

## 10. Example: binary counter

Consider a binary counter incremented by one unit at a time. On each increment, trailing 1-bits are changed to 0, and then the first 0-bit to the left is changed to 1.

Example:

~~~text
0111
1000
~~~

This increment flips four bits: three 1-bits become 0 and one 0-bit becomes 1.

If each increment is analyzed independently, one increment can flip many bits. For a \(b\)-bit counter, one increment can take \(O(b)\) operations.

Choose the potential:

\[
\boxed{\Phi(D)=\text{number of 1-bits in the counter}.}
\]

The potential is non-negative and equals 0 when the counter is initially 0.

### 10.1. Actual cost and potential change

Suppose an increment has \(t\) consecutive trailing 1-bits, followed by a 0-bit changed to 1:

- \(t\) bits are changed from 1 to 0.
- One bit is changed from 0 to 1.
- The number of flipped bits is \(t+1\).
- The number of 1-bits decreases by \(t\), then increases by 1.

Therefore:

\[
c_i=t+1,
\]

\[
\Delta\Phi=1-t.
\]

Amortized cost:

\[
\widehat{c_i}
=(t+1)+(1-t)=2.
\]

Each increment has amortized cost exactly 2 in the bit-flip counting model, provided the counter does not overflow the allocated number of bits.

### 10.2. Bound for many increments

For \(m\) increments and the counter starting from 0:

\[
\sum_{i=1}^{m}\widehat{c_i}=2m.
\]

The final potential is non-negative, so:

\[
\sum_{i=1}^{m}c_i
=2m-\Phi(D_m)
\leq2m.
\]

Hence the total number of bit flips in \(m\) increments is \(O(m)\), even though a single increment can flip \(O(\log m)\) bits.

If the counter starts at a value having \(q_0\) 1-bits:

\[
\Phi(D_0)=q_0,
\]

and:

\[
\sum c_i\leq2m+q_0.
\]

The initial number of 1-bits is available potential; it must be retained in the bound.

## 11. A potential can rise and then fall

Potential does not need to decrease monotonically over time. It can rise during cheap operations to accumulate credit and fall during expensive operations to release credit.

For example, with a stack:

- Push increases potential by 1.
- Pop decreases potential by 1.
- Multipop decreases potential by the number of elements removed.

A sequence might look like:

\[
0\to1\to2\to3\to1\to2\to0.
\]

Both rising and falling segments are valid. The required condition for the total bound is that the potential never goes below the chosen lower bound.

One does not need to prove that potential always increases or always decreases. One needs to prove it is lower-bounded across every state that can appear.

## 12. Segment-wise telescoping sum

Sometimes we analyze only a segment of operations from time \(a+1\) to \(b\), rather than from the start of the entire process. Then:

\[
\sum_{i=a+1}^{b}\widehat{c_i}
=\sum_{i=a+1}^{b}c_i
+\Phi(D_b)-\Phi(D_a).
\]

It follows that:

\[
\sum_{i=a+1}^{b}c_i
=\sum_{i=a+1}^{b}\widehat{c_i}
+\Phi(D_a)-\Phi(D_b).
\]

If \(\Phi(D)\geq L\), we get:

\[
\sum_{i=a+1}^{b}c_i
\leq
\sum_{i=a+1}^{b}\widehat{c_i}
+\Phi(D_a)-L.
\]

Thus, an analysis can start at any state, as long as the potential of the starting state is computed accurately. One must not substitute the initial potential of the entire system for the potential at the starting point of the segment under consideration.

## 13. Input-size-dependent potential bounds

The lower bound may depend on problem parameters. For example, for each size \(n\), the potential function might satisfy:

\[
\Phi_n(D)\geq L(n).
\]

Then:

\[
\sum c_i
\leq
\sum\widehat{c_i}+\Phi_n(D_0)-L(n).
\]

To conclude that the total cost is \(O(f(n))\), one must check all three components:

- Whether the total amortized cost has an \(O(f(n))\) bound.
- What order of growth the initial potential has.
- How the lower bound \(L(n)\) changes the potential correction term.

If \(\Phi_n(D_0)-L(n)=O(f(n))\), the correction term does not raise the order above the target bound. If it is larger, that term must be retained in the conclusion.

## 14. Using a constant shift to normalize potential

Suppose a potential function \(\Phi\) has lower bound \(L\); we can define:

\[
\Psi(D)=\Phi(D)-L.
\]

Then \(\Psi(D)\geq0\) and:

\[
\begin{aligned}
\widehat{c_i}^{\,\Psi}
&=c_i+\Psi(D_i)-\Psi(D_{i-1})\\
&=c_i+[\Phi(D_i)-L]-[\Phi(D_{i-1})-L]\\
&=c_i+\Phi(D_i)-\Phi(D_{i-1})\\
&=\widehat{c_i}^{\,\Phi}.
\end{aligned}
\]

Every amortized cost stays unchanged. Only the absolute potential values are shifted; the potential differences remain unchanged.

Therefore, if a potential function is easy to compute but takes negative values, we do not necessarily have to redesign the entire function. We can find a lower bound and shift the function upward to apply the standard non-negative form.

## 15. Connection to the accounting method

The accounting method assigns an amortized charge to each operation type. The portion of the amortized charge exceeding the actual cost is treated as credit saved to pay for future expensive operations.

The potential method describes that credit using a function of the state:

- The accounting method tracks credit assigned to individual objects or elements.
- The potential method pools credit into a single quantity \(\Phi(D)\) of the entire state.

If each element in a stack carries one unit of credit, the total credit is simply the number of elements in the stack. Then the potential of the stack and the total credit in the accounting method have the same value.

The potential method is often convenient when the state has a natural aggregate quantity, such as the number of 1-bits or the number of stored elements. The accounting method can be more intuitive when wanting to show clearly which object holds the credit.

## 16. Connection to the aggregate method

The aggregate method directly bounds the total cost of \(m\) operations:

\[
\sum_{i=1}^{m}c_i\leq A(m).
\]

The potential method often produces a structured aggregate proof:

1. Choose a function \(\Phi(D)\).
2. Compute the amortized cost of each operation.
3. Bound the total amortized cost.
4. Use the lower bound on final potential and the initial potential to deduce the total actual cost.

The three amortized analysis methods can prove the same result but organize the argument differently. The potential method is useful when an expensive operation decreases a state quantity accumulated over many cheap operations.

## 17. How to design a potential function

A useful potential function generally has the following characteristics:

1. **State-dependent:** the value is determined from the current structure, without needing to know the future.
2. **Lower-bounded:** usually choose \(\Phi(D)\geq0\), or identify a finite bound \(L\).
3. **Reflects accumulated work:** states with many pending elements or many 1-bits can carry a large potential.
4. **Decreases when an expensive operation occurs:** an operation with high cost should release potential so the amortized cost is not too large.
5. **Increases in a controlled way when a cheap operation occurs:** cheap operations can accumulate credit for the future.
6. **Easy to compute the change:** one needs to be able to compute \(\Phi(D_i)-\Phi(D_{i-1})\) by operation type.

A practical procedure:

- List the operations and identify which ones can be expensive.
- Find a state quantity that decreases when the expensive operation executes.
- Define the potential in terms of that quantity.
- Check the minimum reachable value.
- Compute the amortized cost for each operation type.
- Sum the bounds and check the initial/final terms.

One should not choose a function merely because it is always non-negative. The function must also make the amortized costs small enough to prove the desired bound.

## 18. Example of designing a bad potential function

Consider a stack with PUSH and MULTIPOP. If we choose:

\[
\Phi(D)=-|S|,
\]

then the potential decreases on push and increases on multipop. An expensive multipop operation can increase the potential, making the amortized cost even larger than the actual cost.

This function still has a lower bound if the number of stack elements is bounded, but it does not support the desired analysis goal. If the stack is unbounded in size, the function \(-|S|\) does not even have a lower bound over all states.

The function:

\[
\Phi(D)=|S|
\]

is more appropriate: push accumulates one unit of potential, and pop and multipop release the exact corresponding number of units.

This example shows that two conditions must be examined separately:

- The function has a lower bound so that the aggregate transformation is valid.
- The change in the function must help bound the amortized costs of the operations.

## 19. When amortized cost is negative

There is no requirement that every \(\widehat{c_i}\) must be non-negative. For instance, an operation might incur actual cost 1 while decreasing the potential by 3:

\[
\widehat{c_i}=1-3=-2.
\]

This means the operation released three units of potential, of which one unit paid for the operation itself and the remaining two units reduced the total amortized cost.

An individual negative amortized cost causes no contradiction. What must be checked is that the total potential cannot decrease forever below the bound \(L\). The lower bound prevents the system from using unlimited credit out of nowhere.

## 20. Proving a bound for every prefix of a sequence

Not only for the entire sequence, we can apply the formula to every prefix consisting of \(j\) operations:

\[
\sum_{i=1}^{j}c_i
=\sum_{i=1}^{j}\widehat{c_i}
+\Phi(D_0)-\Phi(D_j).
\]

If \(\Phi(D_j)\geq L\) for all \(j\), then:

\[
\sum_{i=1}^{j}c_i
\leq
\sum_{i=1}^{j}\widehat{c_i}+\Phi(D_0)-L.
\]

This is useful when needing to prove a bound at every point in time, such as that the total number of element moves after any number of operations never exceeds a given function.

## 21. Actual cost must be defined consistently

A potential proof is only meaningful within a specific cost model. For a data structure, one can choose:

- One unit for each element read or write.
- One unit for each comparison.
- One unit for each allocation or deallocation.
- One unit for each element move.
- Weighted costs for different operations.

If a multipop removes \(r\) elements, we must count all \(r\) removals if the cost model counts by number of elements. If we only count one function call, we hide the work inside.

Similarly, if an operation can allocate a new array or copy data, those steps must be inside \(c_i\). Potential cannot compensate for a cost that was omitted from the model.

## 22. Potential and memory

Potential is a tool for analyzing amortized time, and is not automatically the amount of memory in use. A function such as the number of 1-bits can relate to the state but is not the number of allocated bytes.

If wanting to analyze both time and memory:

- Use a potential function to analyze time cost if appropriate.
- Separately analyze storage capacity, auxiliary memory, and peak memory usage.
- If potential is interpreted as storage credit, state clearly which resource each unit corresponds to.

One must not conclude \(O(m)\) memory merely because the potential has value \(O(m)\). The two quantities can be related in a specific model but are not identical by definition.

## 23. Empirical measurement and model verification

When checking an amortized analysis empirically, one can record:

- The actual cost of each operation.
- The potential value before and after the operation.
- The amortized cost computed from the formula.
- The total actual cost and total amortized cost.
- The initial potential, final potential, and chosen lower bound.

After a sequence, verify the equality:

\[
\sum c_i
=\sum\widehat{c_i}+\Phi(D_0)-\Phi(D_m).
\]

If the two sides are not equal in the chosen counting model, there may be an error in computing an operation cost or potential change.

Empirical testing only checks the sequences that were run. Proving the lower bound of the potential and the upper bound on amortized cost is what guarantees the result for every valid sequence in the model.

## 24. Procedure for applying the potential method

When analyzing a data structure:

1. **Describe the state:** specify \(D_i\) after each operation.
2. **Define actual cost:** state clearly which primitive operations are counted.
3. **Choose the potential function:** represent accumulated work or credit.
4. **Prove the lower bound:** find \(L\) such that \(\Phi(D)\geq L\) for all valid states.
5. **Compute the initial potential:** determine \(\Phi(D_0)\) accurately, without defaulting to 0.
6. **Compute amortized costs:** use \(\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})\).
7. **Bound each operation type:** find an appropriate upper bound for \(\widehat{c_i}\).
8. **Sum the entire sequence:** use the telescoping sum to eliminate intermediate potentials.
9. **Substitute endpoint bounds:** derive \(\sum c_i\leq\sum\widehat{c_i}+\Phi(D_0)-L\).
10. **Retain input-dependent terms:** if the initial potential or \(L\) depends on \(n\), do not drop it when determining the asymptotic order.
11. **Separate initialization cost:** add it separately if the problem requires counting from before the structure is created.
12. **Verify with example sequences:** check the sum equality to detect discrepancies in the counting model.

## 25. Common mistakes

- **Defaulting initial potential to 0:** valid only if the state and potential function yield that value.
- **Dropping final potential without a lower bound:** to drop \(-\Phi(D_m)\), one must know the final potential is no smaller than a specified value.
- **Assuming potential must be non-negative:** potential can be negative if it has a finite lower bound; one can shift the function up to normalize it.
- **Confusing potential lower bound with complexity lower bound:** one bounds the value of the state function, the other bounds the amount of required work.
- **Counting intermediate potentials multiple times:** intermediate terms cancel out; only the two endpoints remain.
- **Requiring every amortized cost to be non-negative:** some operations can have negative amortized cost.
- **Ignoring initialization cost:** initial potential can represent prepaid work; if counting the entire process, the cost of creating the state must be added.
- **Using a potential function that does not reflect expensive operations:** the function has a lower bound yet can still make the amortized cost too large.
- **Undercounting operation costs:** removals, comparisons, moves, or allocations must be counted according to the model.
- **Concluding a per-operation bound from a sequence bound:** amortized analysis bounds the sum or average over a sequence, not necessarily the actual cost of each individual operation.
- **Dropping terms depending on \(n\):** if \(\Phi(D_0)-L(n)\) grows with \(n\), it must be kept in the total bound.
- **Treating potential as actual memory:** it is an analytical quantity, unless a specific model ties it to a storage resource.

## 26. Self-check

**Question 1.** How is the amortized cost of the \(i\)-th operation defined?

**Answer:** \(\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})\), equal to actual cost plus the change in potential.

**Question 2.** Why does the sum of potential changes telescope?

**Answer:** Each intermediate state appears once with a plus sign in the preceding operation and once with a minus sign in the following operation; only the final potential minus the initial potential remains.

**Question 3.** What is the formula for total actual cost in terms of total amortized cost?

**Answer:** \(\sum c_i=\sum\widehat{c_i}+\Phi(D_0)-\Phi(D_m)\).

**Question 4.** If the potential is always at least \(L\), what is the upper bound for the total actual cost?

**Answer:** \(\sum c_i\leq\sum\widehat{c_i}+\Phi(D_0)-L\).

**Question 5.** Why must initial potential not be defaulted to 0?

**Answer:** A structure may start with pre-existing data or accumulated work; then \(\Phi(D_0)\) can be positive and must be retained in the bound.

**Question 6.** Can potential take negative values?

**Answer:** Yes, provided it has a finite lower bound on all valid states. One can shift the function up by subtracting the lower bound to obtain a non-negative function without changing amortized costs.

**Question 7.** Why can multipop have a large actual cost yet an amortized cost of 0?

**Answer:** It removes \(r\) elements at cost \(r\), while decreasing the potential by \(r\); the decrease offsets the actual cost exactly.

**Question 8.** Is a large initial potential a free resource?

**Answer:** No. If the initial state is created within the scope of the problem, its creation cost must be counted separately. Initial potential is only an analytical credit for a sequence starting from that state.

## Conclusion

The potential method defines amortized cost as actual cost plus the change in potential. When summed over a sequence, all intermediate potentials cancel out and only the initial potential and final potential remain. If the potential is always at least \(L\), the total actual cost does not exceed the total amortized cost plus \(\Phi(D_0)-L\). The non-negative potential case is the special case with \(L=0\), while the initial potential is 0 only when the initial state actually satisfies that. The stack and binary counter examples show that expensive operations can be paid by potential accumulated from earlier operations. A complete proof must specify the cost model, prove the potential lower bound, compute the initial value accurately, and not omit endpoint terms in the telescoping sum.
