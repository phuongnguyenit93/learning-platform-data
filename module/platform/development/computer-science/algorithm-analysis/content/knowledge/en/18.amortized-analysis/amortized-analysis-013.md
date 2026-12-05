# Choosing a potential function based on accumulated pending work

Amortized analysis evaluates the average cost over a sequence of operations, even when an individual operation can be very expensive. The potential method achieves this by assigning a value \(\Phi(D)\) to the state \(D\) of the data structure. This value represents the work that has already been accumulated or the cost that has been prepaid to compensate for expensive operations that may occur later.

Choosing the potential function is the most important step of the method. A good function must accurately reflect the pending work remaining in the current state: the number of 1-bits that may be flipped when incrementing a binary counter, the number of elements that may have to be copied when an array increases its capacity, or the number of elements currently in the input stack that will have to be moved to the output stack of a queue. When a cheap operation increases the pending work, the potential increases; when an expensive operation consumes the accumulated work, the potential decreases.

With the state after the \(i\)-th operation being \(D_i\), the actual cost being \(c_i\), and the potential being \(\Phi(D_i)\), the amortized cost is defined as:

\[
\boxed{\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).}
\]

Summing over \(m\) operations:

\[
\boxed{
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
}
\]

If the initial potential is \(0\) and the potential is always non-negative, the total actual cost does not exceed the total amortized cost. Therefore, we can prove an upper bound for the entire sequence of operations by choosing a suitable potential function.

This lesson belongs to the course **Computer Science Algorithm Analysis**, focusing on analyzing the correctness, time, and memory of algorithms. We will construct potential functions from accumulated pending work, identify the required conditions, follow the selection procedure, and apply it to a binary counter, a dynamic array, and a two-stack queue. Each example shows which state holds the work, which operation consumes it, and why the potential expression yields a useful amortized bound.

After this lesson, you will be able to:

- State the amortized cost formula under the potential method.
- Explain potential as the amount of accumulated work or credit in the state.
- Choose state variables that reflect work that will have to be paid in the future.
- Construct a non-negative potential and check its initial value.
- Compute the amortized cost of each type of operation.
- Analyze a binary counter, a dynamic array, and a two-stack queue.
- Combine multiple potential components when a structure has multiple types of pending work.
- Identify potential functions that are too weak, too strong, or unsuitable.
- Distinguish an amortized bound from the actual cost of an individual operation.

## 1. Reviewing the potential method

Consider a data structure going through a sequence of operations:

\[
D_0\xrightarrow{op_1}D_1\xrightarrow{op_2}\cdots
\xrightarrow{op_m}D_m.
\]

- \(D_i\) is the state of the data structure after the \(i\)-th operation.
- \(c_i\) is the actual cost of operation \(op_i\).
- \(\Phi(D_i)\) is the potential associated with state \(D_i\).
- \(\hat c_i\) is the amortized cost of operation \(op_i\).

The amortized cost is:

\[
\hat c_i=c_i+\Delta\Phi_i
\]

where:

\[
\Delta\Phi_i=\Phi(D_i)-\Phi(D_{i-1}).
\]

There are two intuitive cases:

- If an operation accumulates unprocessed work, the potential increases and the amortized cost is greater than the actual cost.
- If an operation consumes accumulated work, the potential decreases and the amortized cost is smaller than the actual cost.

The difference is accounted for across the operations in the sequence. Cheap operations can "prepay" for an expensive operation later.

### Why is a non-negative potential needed?

From the definition:

\[
\sum_{i=1}^{m}\hat c_i
=
\sum_{i=1}^{m}c_i+\Phi(D_m)-\Phi(D_0).
\]

Rearranging terms:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m).
\]

If \(\Phi(D_m)\geq0\), we have:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i+\Phi(D_0).
\]

If the initial state has potential \(0\):

\[
\boxed{
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i.
}
\]

Therefore, an upper bound on the total amortized cost is also an upper bound on the total actual cost.

If the initial potential is not \(0\), the value \(\Phi(D_0)\) must be retained in the inequality. One must not arbitrarily drop an initial amount of credit that can affect the conclusion.

## 2. Inspecting the state to find accumulated pending work

A data structure often has operations that are cheap at present but create future processing obligations. To choose a potential, first ask:

1. After this operation, what does the structure retain?
2. Which part could cause a future operation to do extra work?
3. Can we count the number of waiting units of work?
4. How much cost does each unit of work need to be processed?
5. Which operations increase or decrease the number of waiting units?

Examples:

| Structure | Accumulated pending work | Operation that consumes work |
|---|---|---|
| Binary counter | 1-bits that may be flipped to 0 | Incrementing the counter |
| Dynamic array | Elements occupying slots that will be copied upon expansion | Expanding capacity |
| Two-stack queue | Elements currently in the input stack and not yet moved | Moving to the output stack |
| Hash table with tombstones | Deleted slots that still increase probing cost | Reorganizing or rebuilding the table |
| Write buffer | Records waiting to be written to the device | Flushing the buffer |

This table suggests state variables, but it does not automatically produce a valid potential function. We still need to choose coefficients, check every operation type, and prove that the total amortized cost is bounded.

## 3. Procedure for choosing a potential function

A practical procedure consists of six steps.

### Step 1 — List the operations and their actual costs

Identify which operations are cheap and which may be expensive. The cost model must fit the problem: number of bit writes, number of copied elements, number of element moves, or number of memory accesses.

If only part of the cost is counted, state it clearly. For example, for a dynamic array, one may count one unit for each new element write and one unit for each old element copy.

### Step 2 — Identify the state that causes future work

Find the quantity directly related to the expensive operation. Helpful questions include:

- How many bits are currently equal to \(1\)?
- How many elements lie in the region that will be copied?
- How many items are waiting to be moved?
- How many slots are marked deleted?
- How many data units are waiting to be written?

This quantity is usually the state variable \(q(D)\).

### Step 3 — Estimate the processing cost per unit

If each pending unit requires at most \(k\) steps in the future, one can try the potential:

\[
\Phi(D)=kq(D).
\]

The coefficient \(k\) represents the number of cost units to reserve in advance for each unit of work. If an element must be read and written when moved, two units of credit may be needed instead of one.

A single coefficient is not always enough. When there are multiple types of work, use a weighted sum.

### Step 4 — Check the initial potential and non-negativity

It is necessary to prove:

\[
\Phi(D)\geq0
\]

for every reachable state, and determine \(\Phi(D_0)\).

If the initial state may contain pending work, we must compute the initial potential or normalize the function so that the starting state has value \(0\) without losing the non-negativity condition.

### Step 5 — Compute the change for each operation

For each type of operation, compute:

\[
\Delta\Phi=\Phi(D_{\mathrm{after}})-\Phi(D_{\mathrm{before}}).
\]

Then add the actual cost:

\[
\hat c=c+\Delta\Phi.
\]

Both typical cases and boundary cases must be examined, such as an operation that triggers array expansion or causes the counter to flip many bits.

### Step 6 — Prove a uniform upper bound

The goal is usually to prove:

\[
\hat c_i\leq K
\]

for every operation \(i\), with a constant \(K\), or another appropriate bound if operations have different cost types.

Then:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)
\leq Km+\Phi(D_0).
\]

If \(\Phi(D_0)=O(1)\), the total cost is \(O(m)\), meaning the average amortized cost is \(O(1)\) per operation.

## 4. How to choose coefficients in a potential function

Simply counting the pending work may not be enough. We need to determine how many units of future cost one unit of potential must represent.

Suppose state \(D\) has \(q(D)\) units of unprocessed work. A trial form is:

\[
\Phi(D)=\alpha q(D)
\]

with \(\alpha\geq0\).

If each unit of work costs \(k\) when processed, we usually need to choose \(\alpha\) large enough so that the potential decrease can offset that cost. However, if \(\alpha\) is increased too much, operations that increase \(q\) may have an excessively large amortized cost.

Therefore, choose the coefficient by examining both sides simultaneously:

- **Accumulation:** by how much can the cheapest operation increase the potential?
- **Consumption:** by how much does the most expensive operation decrease the potential, and is the decrease enough to offset the cost?

The condition for an operation \(op\) can be written as:

\[
\hat c(op)
=
c(op)+\alpha\big(q(D')-q(D)\big).
\]

We want to choose \(\alpha\) so that this expression is bounded by a constant or a target cost function.

### Reasoning with inequalities

Suppose a cheap operation increases \(q\) by at most \(a\) units and has actual cost at most \(c_s\). Its amortized cost does not exceed:

\[
c_s+\alpha a.
\]

Suppose an expensive operation has cost \(c_e\) and decreases \(q\) by at least \(b\) units. Its amortized cost does not exceed:

\[
c_e-\alpha b.
\]

To bound both by \(K\), we need:

\[
c_s+\alpha a\leq K
\]

and:

\[
c_e-\alpha b\leq K.
\]

These two inequalities show that choosing \(\alpha\) must reflect both the accumulation rate and the work consumption capacity. In practical problems, more inequalities may be needed because there are multiple types of operations.

## 5. Example 1 — Binary counter

Consider an unbounded binary counter, initially equal to \(0\). An INCREMENT operation increases the counter value by \(1\). The actual cost is the number of bits flipped.

If the trailing end of the representation has \(t\) consecutive 1-bits, the increment flips those \(t\) 1-bits to 0 and flips the next 0-bit to 1. The actual cost is:

\[
c=t+1.
\]

A single increment can flip many bits, but not every increment is expensive.

### Choosing the state variable

After each operation, the bits currently equal to \(1\) are the bits that may be flipped to \(0\) in a future increment. We choose:

\[
q(D)=\text{number of 1-bits in the counter}.
\]

Each 1-bit represents one unit of work that can be consumed when a carry passes through it. Choose the potential function:

\[
\boxed{\Phi(D)=\text{number of 1-bits in the counter}.}
\]

This function is non-negative, and in the initial state \(0\), the potential is \(0\).

### Computing the potential change

In one INCREMENT:

- \(t\) 1-bits change to 0, decreasing the potential by \(t\).
- One 0-bit changes to 1, increasing the potential by \(1\).

Therefore:

\[
\Delta\Phi=1-t.
\]

Amortized cost:

\[
\hat c=c+\Delta\Phi
=(t+1)+(1-t)=2.
\]

Thus each increment has an amortized cost equal to \(2\):

\[
\boxed{\hat c=2=O(1).}
\]

For \(m\) increments:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
=2m.
\]

The total number of bit flips is \(O(m)\), even though an individual operation can flip \(\Theta(\log m)\) bits.

### Meaning of the choice

If the potential is chosen as \(0\) for all states, an increment can cost many bits without any accumulated part to offset it. If the potential is chosen equal to the number of 1-bits, each bit is counted as one unit of credit: a bit created in one increment will pay for flipping that bit back to 0 in a later operation.

## 6. Example 2 — Doubling dynamic array

Consider a dynamic array with capacity \(C\) currently containing \(n\) elements, with:

\[
0\leq n\leq C.
\]

When appending an element:

- If \(n<C\), write the new element into an empty slot, cost \(1\).
- If \(n=C\), allocate a new array of capacity \(2C\), copy the \(C\) old elements, and then write the new element. The cost is \(C+1\) under the model of one unit per copied or written element.

An append when full can cost \(\Theta(C)\). We want to prove that a sequence of \(m\) appends has total cost \(O(m)\).

### Choosing the state and accumulated work

The state consists of the number of elements \(n\) and the capacity \(C\). The future work is copying the currently held elements when the array must increase capacity.

When the array is nearly full, there are many elements that will have to be copied in the next expansion. When the array is sparse, fewer elements need to be copied. We choose the function:

\[
\boxed{\Phi(n,C)=\max(0,2n-C).}
\]

This function is non-negative for every valid state. For an initially empty array with \(C=1,n=0\), we have \(\Phi=0\).

### Case 1 — Appending without expansion

When \(n<C\), the actual cost is:

\[
c=1.
\]

The capacity is unchanged and the new size is \(n'=n+1\). Since \(\max(0,2n-C)\) increases by at most \(2\) when \(n\) increases by \(1\):

\[
\Delta\Phi\leq2.
\]

Therefore:

\[
\hat c=1+\Delta\Phi\leq3.
\]

### Case 2 — Array is full and must expand

Before the operation:

\[
n=C,\qquad \Phi_{\mathrm{before}}=2C-C=C.
\]

After the operation, the new capacity is \(2C\) and the new number of elements is \(C+1\):

\[
\Phi_{\mathrm{after}}
=
\max(0,2(C+1)-2C)=2.
\]

Therefore:

\[
\Delta\Phi=2-C.
\]

The actual cost is \(C+1\), so:

\[
\hat c=(C+1)+(2-C)=3.
\]

Both cases have:

\[
\boxed{\hat c\leq3.}
\]

For \(m\) appends, with initial potential \(0\) and non-negative final potential:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\hat c_i
\leq3m.
\]

Thus the amortized cost of an append is \(O(1)\).

### Why does the factor of 2 appear?

When the array is near full, each normal append increases the number of elements by one. The potential increases by at most \(2\) units. When the array is full, the potential before the operation is \(C\), large enough to pay for the \(C\) elements that must be copied during expansion. After the capacity doubles, the new state retains only a potential of \(2\).

The potential function is designed to gradually accumulate credit as the array approaches the full state and release most of the credit when the copying cost occurs.

### Limitations of the model

The above analysis considers only append and doubling expansion. If element deletion and array shrinking are included, the shrinking threshold must also be analyzed and the potential function adjusted to avoid repeated expansion/shrinking. One should not apply this exact formula to every capacity management policy without re-checking.

## 7. Example 3 — Queue using two stacks

A queue can be implemented using two stacks:

- \(S_{in}\): receives new elements via ENQUEUE.
- \(S_{out}\): provides the oldest element via DEQUEUE.

ENQUEUE pushes an element onto \(S_{in}\). When DEQUEUE is called and \(S_{out}\) is empty, all elements are transferred from \(S_{in}\) to \(S_{out}\), and then the top element of \(S_{out}\) is popped.

Transferring \(k\) elements requires \(k\) pop operations and \(k\) push operations. Therefore, one DEQUEUE can cost \(\Theta(k)\).

### Choosing the state variable

Elements in \(S_{in}\) have not yet been moved to the output stack. Each of these elements will require exactly one pop from \(S_{in}\) and one push onto \(S_{out}\) during the transfer.

Therefore, each element in \(S_{in}\) carries a transfer obligation of cost \(2\). Choose:

\[
\boxed{\Phi(D)=2|S_{in}|.}
\]

The potential is non-negative and equals \(0\) when \(S_{in}\) is empty.

### ENQUEUE

The actual cost is \(1\) push onto \(S_{in}\). The number of elements in \(S_{in}\) increases by one, so:

\[
\Delta\Phi=2.
\]

Amortized cost:

\[
\hat c=1+2=3.
\]

### DEQUEUE when \(S_{out}\) is non-empty

The actual cost is \(1\) pop. \(S_{in}\) does not change, so:

\[
\Delta\Phi=0,\qquad \hat c=1.
\]

### DEQUEUE when \(S_{out}\) is empty

Suppose \(S_{in}\) has \(k\) elements. Transferring \(k\) elements takes \(2k\) stack operations, and then popping the front element of the queue takes \(1\) more operation:

\[
c=2k+1.
\]

After the transfer, \(S_{in}\) is empty. The potential decreases:

\[
\Delta\Phi=0-2k=-2k.
\]

Therefore:

\[
\hat c=(2k+1)-2k=1.
\]

Every operation has an amortized cost of at most \(3\). For \(m\) queue operations:

\[
\sum c_i\leq3m
\]

when the initial potential is \(0\). Therefore, both ENQUEUE and DEQUEUE have amortized cost \(O(1)\), even though an individual DEQUEUE may have to transfer many elements.

### Why are elements in \(S_{out}\) not counted?

Elements already in \(S_{out}\) no longer need to be transferred from input to output. The transfer obligation has already been paid. When DEQUEUE takes an element from \(S_{out}\), the cost is just one pop; no dedicated potential is needed for it.

## 8. Combining multiple potential components

A data structure can accumulate several different kinds of work. In that case, a single counter variable does not fully describe the state.

Suppose there are two types of work:

- \(q_1(D)\): number of items waiting to be copied.
- \(q_2(D)\): number of items waiting to be written.

One can try the function:

\[
\boxed{\Phi(D)=\alpha q_1(D)+\beta q_2(D)}
\]

with \(\alpha,\beta\geq0\).

The amortized cost of operation \(op\):

\[
\hat c
=
c
+\alpha\Delta q_1
+\beta\Delta q_2.
\]

We choose \(\alpha\) to offset the copying cost and \(\beta\) to offset the writing cost. Then we check whether any operation causes one component to increase more sharply than the paid cost.

### Example of a two-stage structure

Suppose each new element is added to a buffer. Then:

1. The element may have to be compressed before writing.
2. The compressed element is written to the device.

We can set:

- \(q_c\): number of uncompressed elements.
- \(q_w\): number of elements compressed but not yet written.

A trial potential form:

\[
\Phi(D)=\alpha q_c+\beta q_w.
\]

If an append operation increases \(q_c\) by one, the potential increases by \(\alpha\). If a compression operation moves one element from \(q_c\) to \(q_w\), the change is \(-\alpha+\beta\). If a write operation removes one element from \(q_w\), the change is \(-\beta\).

The coefficients must reflect the actual costs of compression and writing. Writing out the total potential makes it clear how work moves from one stage to the next.

### Do not double-count an obligation

If a unit of work is already counted in \(q_1\) and then moves to \(q_2\), \(q_1\) must be decreased when \(q_2\) is increased. If one only increases \(q_2\) without decreasing \(q_1\), one may count the same obligation twice and create a credit model that does not reflect the true state.

## 9. When to use a non-linear potential function?

Not all pending work has a cost proportional linearly to quantity. There are cases where future cost depends on a threshold or interactions between components.

Some forms that can be tried:

### Linear function

\[
\Phi(D)=\alpha q(D).
\]

Suitable when each pending unit has roughly the same processing cost.

### Threshold function

\[
\Phi(D)=\alpha\max(0,q(D)-q_0).
\]

Suitable when work only begins to create a significant obligation after a threshold \(q_0\), or when credit needs to accumulate in a specific state region.

### Quadratic function

\[
\Phi(D)=\alpha q(D)^2.
\]

May be suitable when future cost grows rapidly with the pending quantity, but it must be proved that the change of the function does not make the amortized cost of operations too large. One should not choose a quadratic function merely to make the potential grow fast.

### Multivariable function

\[
\Phi(D)=\alpha q_1(D)+\beta q_2(D)+\gamma q_1(D)q_2(D).
\]

The product term can model interaction between two types of work, but usually makes computing changes more complex. Add it only when justified by the structure's operating mechanism.

The more complex the potential function, the more clearly one must explain which obligation each component represents. A simple, meaningful, and easy-to-check function is usually more useful than an expression that is hard to interpret.

## 10. Checking whether a potential function is suitable

After proposing \(\Phi\), check the following conditions one by one.

### Non-negativity

For every valid state:

\[
\Phi(D)\geq0.
\]

If the function can be negative, the total actual cost can exceed the total amortized cost without a proper bound from the final potential.

### Initial value

Compute explicitly:

\[
\Phi(D_0).
\]

If it is \(0\), the total cost proof is more direct. If not, retain this value in the inequality.

### Coverage of future work

Each unit of potential must correspond to an explainable obligation. If an expensive operation needs to copy \(k\) elements while the state only accumulates \(k/2\) units of credit, the function may be too weak.

### Do not make accumulation operations too expensive

An overly large function can make \(\Delta\Phi\) strongly positive when a cheap operation accumulates work. In that case, the amortized cost of that operation may no longer be bounded by a constant.

### Check all branches

If the structure has insert, delete, expand, shrink, transfer, or reorganization operations, each branch must be examined. A function that works only for the common operation may fail on boundary cases.

### Check the sum over the sequence

Finally, rewrite:

\[
\sum_{i=1}^{m}c_i
=
\sum_{i=1}^{m}\hat c_i+\Phi(D_0)-\Phi(D_m)
\]

and use the proven conditions to deduce the total bound.

## 11. Too-weak and too-strong potential functions

### Too weak

A too-weak function does not accumulate enough credit to pay for the expensive operation.

For example, for the binary counter, if we choose \(\Phi(D)=0\), the amortized cost of an increment equals the number of flipped bits. There are states where one increment costs \(\Theta(\log n)\), so a constant bound per operation cannot be deduced.

### Too strong

A too-strong function can give cheap operations a large amortized cost because the potential increases too rapidly.

For example, if we choose \(\Phi(D)=1000q(D)\) for a structure where each insertion creates only one unit of work, the amortized cost of insertion can increase by \(1000\). This is still a constant if the coefficient is fixed, but may not yield a sharper proof. If the coefficient depends on input size, the amortized bound can become too large.

A function with large potential is not automatically wrong. What needs to be checked is non-negativity, initial potential, and the bound on each amortized cost.

### There is no single unique function

Many potential functions can prove the same bound. We prefer a function that:

- Is meaningful in terms of state.
- Has easy-to-compute changes.
- Is non-negative.
- Gives a sufficiently tight amortized bound.
- Is easy to extend when adding operations.

## 12. Comparing the potential method with the accounting method

The two amortization methods are often presented differently:

- **Accounting method:** attaches credit directly to objects or elements; cheap operations deposit extra credit, and expensive operations spend existing credit.
- **Potential method:** attaches a single overall value to the state of the entire structure; the potential change represents the amount of credit gained or spent.

In essence, both distribute cost across operations. The potential method is often convenient when the state can be described by a mathematical function.

| Question | Accounting | Potential |
|---|---|---|
| Where is credit attached? | Elements or objects | State of the entire structure |
| Tracking work | Remaining credit | Value \(\Phi(D)\) |
| Main formula | Deposited and spent credit | \(c_i+\Phi_i-\Phi_{i-1}\) |
| Suitable when | Easy to point out which element holds credit | Easy to express state with variables |

A potential function can be understood as the total credit attached to elements or substates, though there is not always such a simple decomposition.

## 13. Template for solving potential-function selection problems

When presenting an analysis, the following template can be used:

**Structure model:** state the state variables and supported operations.

**Actual cost:** specify the cost of normal and expensive operations.

**Accumulated work:** describe which part of the state will force the algorithm to do extra work in the future.

**Proposed potential function:**

\[
\Phi(D)=\text{expression in terms of the state variables}.
\]

**Conditions:** prove \(\Phi(D)\geq0\) and compute \(\Phi(D_0)\).

**Per-operation analysis:** compute \(c_i\), \(\Delta\Phi_i\), and \(\hat c_i\).

**Amortized bound:** prove \(\hat c_i\leq K\) or an appropriate bound.

**Total bound:** use telescoping of potential changes to deduce:

\[
\sum c_i\leq Km+\Phi(D_0).
\]

### Template analysis table

| Operation type | Actual cost \(c\) | Potential change \(\Delta\Phi\) | Amortized cost |
|---|---:|---:|---:|
| Accumulating work | \(c_s\) | Positive | \(c_s+\Delta\Phi\) |
| Unchanged work | \(c_n\) | \(0\) | \(c_n\) |
| Consuming work | \(c_e\) | Negative | \(c_e+\Delta\Phi\) |

Not all operations need to have the same amortized cost. It suffices that the total amortized cost of the sequence has an appropriate bound and the final potential satisfies the condition.

## 14. Common mistakes

**Choosing a function just for a simple expression.** The function must be tied to accumulated pending work, not merely an easy-to-count state variable.

**Not stating clearly what the future work is.** Explain which operation each unit of potential will pay for and why.

**Forgetting the initial potential.** If \(\Phi(D_0)\neq0\), this term must be kept in the total inequality.

**Failing to prove non-negativity.** A negative function in the final state can invalidate the upper bound on total actual cost.

**Getting the sign of the change wrong.** When work is consumed, the potential decreases and \(\Delta\Phi\) must be negative. The formula is \(c+\Phi_{\mathrm{after}}-\Phi_{\mathrm{before}}\).

**Analyzing only normal operations.** Array expansion, stack transfer, long carries, or reorganization must also be examined.

**Double-counting obligations.** When work moves from one stage to another, decrease the old counter variable and increase the new counter variable.

**Choosing too small a coefficient.** Credit is insufficient to pay for the cost of the expensive operation.

**Choosing too large a coefficient without checking accumulating operations.** Rapidly growing potential can cause the amortized cost of cheap operations to grow with input size.

**Equating amortized cost with actual cost.** An operation can be very expensive in reality while having a small amortized cost thanks to accumulated credit.

**Concluding an average without specifying the sequence.** An amortized bound applies to every valid sequence of operations starting from a state with a computed potential.

## 15. Self-check exercises

### Exercise 1 — Potential formula

Write the amortized cost formula for the \(i\)-th operation.

**Answer:**

\[
\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

### Exercise 2 — Non-negativity condition

Why does the condition \(\Phi(D)\geq0\) help deduce an upper bound for the total actual cost?

**Answer:** Because the total actual cost equals the total amortized cost plus \(\Phi(D_0)-\Phi(D_m)\). If the final potential is non-negative, then the total actual cost does not exceed the total amortized cost plus the initial potential.

### Exercise 3 — Binary counter

A counter has \(t\) consecutive trailing 1-bits. How many bits does one increment flip, and what is the actual cost?

**Answer:** It flips \(t\) 1-bits to 0 and the next 0-bit to 1, for a total of \(t+1\) bits.

### Exercise 4 — Choosing potential for a counter

With the potential equal to the number of 1-bits, what is the potential change in an increment that has \(t\) trailing 1-bits?

**Answer:** \(t\) 1-bits are cleared and one 0-bit becomes 1, so \(\Delta\Phi=1-t\).

### Exercise 5 — Counter amortized cost

From the results of Exercise 3 and Exercise 4, compute the amortized cost.

**Answer:** \((t+1)+(1-t)=2\). Each increment has a constant amortized cost.

### Exercise 6 — Dynamic array

An array has capacity \(C\), is full with \(n=C\), then doubles and appends one element. With \(\Phi(n,C)=\max(0,2n-C)\), what are the potentials before and after?

**Answer:** Before is \(C\). After \(C'=2C,n'=C+1\), the potential is \(2\). The change is \(2-C\).

### Exercise 7 — Dynamic array and amortized cost

The actual cost of the append that triggers expansion is \(C+1\). Compute the amortized cost according to Exercise 6.

**Answer:** \((C+1)+(2-C)=3\).

### Exercise 8 — Two-stack queue

Why choose \(\Phi=2|S_{in}|\) for the two-stack queue?

**Answer:** Each element in \(S_{in}\) will require one pop and one push when transferred to \(S_{out}\), totaling two units of work. The potential reserves two credits per element.

### Exercise 9 — Multiple types of work

A structure has \(q_1\) elements waiting to be copied and \(q_2\) elements waiting to be written. Write a linear potential function that can be used.

**Answer:**

\[
\Phi=\alpha q_1+\beta q_2
\]

with \(\alpha,\beta\geq0\), chosen according to the processing cost of each type of work.

### Exercise 10 — Diagnosing a potential function

A potential function is non-negative, but the amortized cost of a work-accumulating operation grows with \(n\). Can we conclude constant amortized cost?

**Answer:** No. The bound on each operation type must be checked. A non-negative function only guarantees the relation between total actual cost and total amortized cost; it does not automatically guarantee that each amortized cost is bounded by a constant.

## 16. Lesson completion criteria

You have mastered how to choose a potential function based on accumulated pending work when you can:

- Identify state \(D_i\), actual cost \(c_i\), and potential \(\Phi(D_i)\).
- Correctly use the formula \(\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1})\).
- Explain why the sum of potential changes telescopes to the two endpoints.
- Check non-negativity of the potential and its initial value.
- Identify deferred work in the state of a data structure.
- Choose counting variables and coefficients according to future processing costs.
- Compute the amortized cost of work-accumulating and work-consuming operations.
- Analyze a binary counter with potential equal to the number of 1-bits.
- Analyze a doubling dynamic array with a potential in terms of size and capacity.
- Analyze a two-stack queue with a potential in terms of the number of input elements.
- Combine multiple potential components without double-counting obligations.
- Identify potential functions that are too weak, too strong, or missing conditions.

Choosing a potential function is the process of modeling unpaid work in a data structure. Start from the state, find the units of work that will have to be processed in the future, determine the cost of each unit, and choose coefficients so that the potential accumulates enough credit. Then compute the change for each operation and verify that the potential is always non-negative. When the model accurately reflects accumulated pending work, the potential method turns individually expensive operations into a provable total bound for the entire sequence of operations.
