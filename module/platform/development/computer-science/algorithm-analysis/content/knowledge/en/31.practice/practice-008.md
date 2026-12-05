# Proving amortized cost for a full sequence of updates

An individual operation on a data structure can be very expensive, yet if that expensive operation only occurs after many cheap operations, the total cost of the entire sequence can still be small. *Amortized analysis* uses this observation to prove a bound for **every valid sequence of operations**, rather than looking only at the maximum cost of a single operation.

For example, appending an element to a dynamic array usually writes to a single slot. When the array is full, the next append must allocate a larger array and copy the old elements. That append can cost \(\Theta(n)\), yet doubling capacity makes large copies increasingly infrequent. The total cost of \(n\) appends remains \(O(n)\), giving an amortized cost of \(O(1)\) per append.

To prove such a result, we must identify the actual cost of each operation, describe the data structure's state after the operation, and apply one of three tools: the aggregate method, the accounting method, and the potential method. Each tool views the same update sequence differently, yet all must establish an inequality bounding the total cost.

This lesson belongs to the **Capstone Practice** chapter of module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module analyzes correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. Here, the focus is quantitative reasoning for the cost of maintaining a data structure across a full sequence of updates.

After this lesson, you can:

- Distinguish actual cost, amortized cost, and probabilistic average cost.
- State the goal of proving a total cost bound for every sequence of operations.
- Use the aggregate method to bound total cost directly.
- Use the accounting method to distribute costs across operations.
- Use a potential function to track accumulated work in the data state.
- Prove amortized bounds for a stack with PUSH, POP, and MULTIPOP operations.
- Prove \(O(1)\) amortized cost for appending to a capacity-doubling dynamic array.
- Analyze the number of bit flips when incrementing a binary counter.
- Identify initial conditions and nonnegativity of the potential function.
- Explain why an individual operation can still take linear time.
- Write a complete proof for a full sequence of updates, with clear constants and assumptions.

## 1. The problem of analyzing the cost of a sequence

Consider a data structure starting in state \(D_0\). The algorithm executes a sequence of \(n\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_n).
\]

After the \(i\)-th operation, the structure is in state \(D_i\). Let:

\[
c_i=c(op_i,D_{i-1})
\]

be the actual cost of operation \(op_i\) when the prior state is \(D_{i-1}\).

The total actual cost of the sequence is:

\[
\boxed{C(\sigma)=\sum_{i=1}^{n}c_i.}
\]

Cost \(c_i\) may count elementary operations, memory accesses, copied elements, or another specific cost unit. Choose the model before proving.

### Worst-case cost of a single operation

A single operation can have a large worst-case bound:

\[
c_i=O(n)
\]

if it must traverse or copy a structure containing \(O(n)\) elements. This bound answers: how expensive can a single call be?

### Amortized cost of an operation

Amortized analysis seeks a bound on total cost across every valid sequence of length \(n\):

\[
\boxed{C(\sigma)\le an+b}
\]

with constants \(a,b\) independent of the specific sequence and size \(n\). Then the average amortized cost per operation does not exceed:

\[
\frac{C(\sigma)}{n}\le a+\frac bn=O(1).
\]

For different operation types, we can assign a distinct amortized cost to each type and prove that the sum of those amortized costs bounds the total actual cost.

### The quantifier “every sequence” is crucial

An amortized proof must apply to every valid operation sequence under the model. The sequence may consist of many cheap operations, one expensive operation, or operations interleaved adversely.

One cannot pick a favorable sequence and generalize. If there are constraints on counts of PUSH, POP, APPEND, or other operations, those constraints must arise from the data structure's rules and be used explicitly in the proof.

## 2. Distinguishing amortized, average, and expected

These three concepts can all yield an expression like \(O(1)\), yet their meanings differ.

### Worst-case analysis

Considers the single most expensive operation possible:

\[
\max_{D,op}c(op,D).
\]

If one array expansion copies \(n\) elements, the worst-case cost of APPEND can be \(\Theta(n)\).

### Average-case analysis over an input distribution

Suppose inputs or operation sequences are drawn from a probability distribution. We compute:

\[
\mathbb{E}[C(\sigma)].
\]

The result depends on the distribution. Changing the distribution can change the average result.

### Amortized analysis

We prove a deterministic bound for total cost of every valid sequence:

\[
\forall \sigma,\quad |\sigma|=n
\implies C(\sigma)\le an+b.
\]

No assumption that the sequence is randomly drawn is needed. Even an adversarially chosen sequence must satisfy the bound if it is valid.

### Comparison table

| Method | Object considered | Requires probability distribution? |
|---|---|---|
| Worst-case | Most unfavorable operation or input | No |
| Input average-case | Average result over chosen distribution | Yes |
| Amortized | Total cost over every valid operation sequence | No |
| Randomized expected | Average cost over random bits | Yes |

Therefore, \(O(1)\) amortized cost should not be called “every operation always runs in \(O(1)\).” An individual operation can still cost \(\Theta(n)\); the guarantee applies to total sequence cost.

## 3. Three methods for proving amortized bounds

There are three standard ways to prove a bound on an update sequence.

### Aggregate method

Directly compute the total cost of \(n\) operations:

\[
C(n)=\sum_{i=1}^{n}c_i.
\]

If we prove \(C(n)\le an+b\), then amortized cost is \(O(1)\) per operation.

### Accounting method

Assign each operation type an amortized fee. The fee may exceed the actual cost of the current operation. The surplus is stored as **credit** to pay for expensive operations occurring later.

The crucial condition is that the credit bank must never become negative at any point.

### Potential method

Assign each state \(D_i\) a potential value \(\Phi(D_i)\), representing accumulated work or prepaid cost stored in the structure. The amortized cost of the \(i\)-th operation is defined as:

\[
\boxed{
\widehat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
}
\]

When summed over the whole sequence, intermediate potential terms telescope away. If the final potential is nonnegative, total actual cost is bounded by total amortized cost plus initial potential.

The three methods are three ways to structure the same argument. Some problems admit direct total counting; others make credit intuitive; others require a potential function to express state.

## 4. Aggregate method: prove the total first

The aggregate method does not assign fees to individual operations. We count the total units of work the entire sequence can generate.

Suppose each type-A operation costs one unit, while certain operations incur extra element copying or deletion costs. We seek to prove each element can undergo expensive processing only a bounded number of times.

### Principle example: each element is deleted at most once

If an element is inserted into a structure once and subsequently removed at most once, then in a sequence of \(n\) operations, both insertion count and removal count are at most \(n\). Total element-processing events from those two actions are \(O(n)\).

This is useful for data structures where expensive operations delete, move, or mark elements as processed.

### How to write the proof

A clear aggregate proof should follow these steps:

1. Choose the cost unit: write, copy, comparison, or another primitive operation.
2. Partition total cost into easily counted groups.
3. Prove the occurrence count of each group is bounded.
4. Sum the bounds to get \(C(n)\le an+b\).
5. Divide by \(n\) if reporting amortized cost per operation.

Exact total cost need not be computed when an upper bound suffices for the asymptotic order. Still, verify that every actual operation is counted in at least one group.

## 5. Aggregate example: capacity-doubling dynamic array

Consider a dynamic array with initial capacity 1. Each APPEND(x) inserts one element. If the array is full, allocate a buffer of double capacity and copy old elements to the new buffer before writing the new element.

Assume writing or copying one element costs 1.

### Cost of a single append

- If space remains: only write the new element, cost 1.
- If array of capacity \(m\) is full: copy \(m\) elements, then write the new element, cost \(m+1\).

Thus, a single APPEND can cost \(\Theta(m)\), linear in current size.

### Total number of elements copied

Capacities grow as:

\[
1,2,4,8,\ldots
\]

Expansions before reaching at least \(n\) elements copy respectively:

\[
1+2+4+\cdots+2^j
\]

with \(2^j<n\) (ignoring a constant difference at the final step).

Geometric sum:

\[
1+2+4+\cdots+2^j
=2^{j+1}-1
<2n.
\]

Hence, total copies are strictly less than \(2n\).

### Total cost of n APPENDs

There are exactly \(n\) new element writes. Copies are less than \(2n\). Thus:

\[
C(n)<n+2n=3n.
\]

Therefore:

\[
\boxed{C(n)=O(n)}
\]

and the amortized cost of each APPEND is:

\[
\boxed{O(1).}
\]

### What this result says and does not say

The result states that the total cost of \(n\) appends is linear. It does not say that an append triggering expansion takes constant time. Expanding at large capacity still copies many elements.

The result also depends on the growth policy. If each full expansion adds only one slot, total elements copied can be:

\[
1+2+\cdots+(n-1)=\Theta(n^2),
\]

so the amortized cost of APPEND is no longer \(O(1)\).

## 6. Accounting method: using credit to pay future costs

In the accounting method, we charge an amortized fee \(\widehat c_i\) for each operation. Any unspent fee is stored in a credit bank.

For each operation:

\[
\text{new credit}
=
\text{old credit}
+\widehat c_i-c_i.
\]

For the proof to be valid, we must ensure:

\[
\text{credit after each operation}\ge0.
\]

Summing over the whole sequence:

\[
\sum_{i=1}^{n}\widehat c_i
=
\sum_{i=1}^{n}c_i+\text{final credit}.
\]

Since final credit is nonnegative:

\[
\boxed{
\sum_{i=1}^{n}c_i
\le
\sum_{i=1}^{n}\widehat c_i.
}
\]

If every operation is charged at most a constant \(a\), total actual cost does not exceed \(an\).

### Credit must be tied to a potential future cost

One cannot simply say “save some credit.” One must specify:

- Which operation creates the credit.
- Which element or structure holds the credit.
- Which expensive operation the credit pays for.
- That after spending, the bank remains nonnegative.

Concrete accounting prevents double-counting or spending the same credit multiple times.

## 7. Accounting example: stack with PUSH and POP

Consider a stack supporting two operations:

- PUSH(x): places element x on top.
- POP(): removes the top element if the stack is nonempty.

Assume pushing or popping one element has actual cost 1. We assign amortized fees as follows:

| Operation | Actual cost | Amortized fee | Credit change |
|---|---:|---:|---:|
| PUSH | 1 | 2 | +1 |
| Valid POP | 1 | 0 | -1 |

On PUSH, one unit pays for the current operation and one unit of credit is attached to the newly pushed element.

On POP, the credit attached to the removed element pays for removing that element.

### Why is the bank never negative?

Every element currently in the stack arrived via a PUSH, and that PUSH created one credit on the element. An element can be POPped only while still in the stack, so its credit still exists.

Once removed, its credit is spent once. Credit from an already removed element cannot be reused to pay for another POP.

### Total cost

Each PUSH is charged 2, each POP is charged 0. For a sequence of length \(n\), total amortized fee is at most \(2n\). Since the bank is nonnegative:

\[
C(n)\le2n.
\]

Hence, the amortized cost per operation is \(O(1)\).

If the model adds a constant cost for function calls or empty-stack checks, simply add that constant to each operation's fee; the asymptotic conclusion stays unchanged.

## 8. Accounting example: MULTIPOP

Extend the stack with MULTIPOP(k): removes up to \(k\) top elements, stopping when \(k\) elements are removed or the stack is empty.

The actual cost of this operation can be:

\[
c=\min(k,s)
\]

where \(s\) is current element count, counting only element removals.

We keep the previous accounting scheme:

- PUSH is charged amortized fee 2: 1 unit pays the operation, 1 unit attaches to the element.
- POP or each element removed by MULTIPOP uses the 1 credit attached to that element.

### Why does MULTIPOP not break the bound?

A single MULTIPOP(k) call can remove many elements and cost \(\Theta(k)\). Yet each element is PUSHed once and can be removed at most once.

If a MULTIPOP removes \(r\) elements, it spends \(r\) credits previously deposited by \(r\) PUSH operations. No element is charged for removal a second time.

Thus, all removal costs across the entire sequence are paid by credits. Total amortized fee remains 2 per PUSH and 0 per removed element.

If a constant cost per MULTIPOP call is included, total calls do not exceed \(n\), so that overhead totals \(O(n)\).

### Conclusion

For a sequence of \(n\) operations consisting of PUSH, POP, and MULTIPOP:

\[
\boxed{C(n)=O(n).}
\]

Hence, the amortized cost per operation is \(O(1)\), even though an individual MULTIPOP can take linear time in the number of removed elements.

## 9. Potential method: measuring accumulated work in state

The potential method replaces the credit bank with a mathematical function over the data structure's state.

Let \(D_i\) be the state after the \(i\)-th operation. Choose a function:

\[
\Phi(D_i)\ge0
\]

on all reachable states. This function is called the **potential function**.

The amortized cost of the \(i\)-th operation is:

\[
\boxed{
\widehat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
}
\]

Interpretation:

- If an operation produces a higher-potential state, part of the fee is recorded as accumulated work.
- If an operation lowers the potential, the accumulated work offsets current actual cost.
- Potential need not correspond to a physical quantity; it only needs to make the proof valid.

### Telescoping sum

Summing amortized costs over \(n\) operations:

\[
\begin{aligned}
\sum_{i=1}^{n}\widehat c_i
&=
\sum_{i=1}^{n}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=
\sum_{i=1}^{n}c_i
+\Phi(D_n)-\Phi(D_0).
\end{aligned}
\]

Intermediate potentials cancel out:

\[
+\Phi(D_1)-\Phi(D_1),\quad
+\Phi(D_2)-\Phi(D_2),\quad\ldots
\]

It follows that:

\[
\boxed{
C(n)
=
\sum_{i=1}^{n}\widehat c_i
+\Phi(D_0)-\Phi(D_n).
}
\]

If:

\[
\Phi(D_0)=0,\qquad \Phi(D_n)\ge0,
\]

then:

\[
\boxed{
C(n)\le\sum_{i=1}^{n}\widehat c_i.
}
\]

Therefore, if every amortized cost is bounded above by a constant \(a\), we have:

\[
C(n)\le an.
\]

### Nonzero initial potential

If \(\Phi(D_0)\) is a nonnegative constant, the formula still gives:

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i+\Phi(D_0)
\]

since \(\Phi(D_n)\ge0\). The initial term only adds a constant to the total bound.

If final potential could be negative, the above argument no longer automatically holds. Thus, nonnegativity is a vital part of standard proofs.

## 10. How to choose a potential function?

A useful potential function typically measures latent work stored within the data structure.

Useful cues:

- Number of elements waiting to be processed.
- Number of 1-bits in a binary counter.
- Number of elements exceeding a load threshold.
- Number of items sitting in a region that may need copying.
- Free space or utilization level of a data structure.
- Number of merges or restructurings that may be needed in the future.

A workflow for choosing a potential function:

1. Identify which operations are expensive.
2. Find the condition in the current state enabling that expensive operation.
3. Assign potential to the accumulating condition or latent work.
4. Compute \(\Delta\Phi=\Phi(D_i)-\Phi(D_{i-1})\) for each operation type.
5. Verify \(\Phi\ge0\) on every valid state.
6. Prove amortized cost \(c_i+\Delta\Phi\) is bounded.

The potential function need not be unique. Different functions can prove the same bound; choose one that makes calculations short and easy to verify.

## 11. Potential example: stack with MULTIPOP

For the stack, choose:

\[
\boxed{\Phi(D)=\text{number of elements currently in the stack}.}
\]

Potential is nonnegative because element count is nonnegative. Initially the stack is empty, so \(\Phi(D_0)=0\).

### PUSH operation

PUSH has actual cost 1. Element count increases by one, so:

\[
\Delta\Phi=+1.
\]

Amortized cost:

\[
\widehat c=1+1=2.
\]

### POP operation

If the stack is nonempty, POP has actual cost 1 and decreases element count by one:

\[
\Delta\Phi=-1.
\]

Hence:

\[
\widehat c=1-1=0.
\]

If POP on an empty stack has constant check cost, the state stays unchanged and amortized cost equals that check cost, still \(O(1)\).

### MULTIPOP operation

Suppose the operation removes \(r=\min(k,s)\) elements, where \(s\) is stack size prior to the call. Actual cost is \(r\), while potential drops by \(r\):

\[
\Delta\Phi=-r.
\]

Therefore:

\[
\widehat c=r-r=0.
\]

If there is a constant function-call cost, amortized cost increases only by that constant.

### Conclusion

Each operation has amortized cost bounded by a constant. For a sequence of \(n\) operations:

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i
=O(n).
\]

This is a potential-based proof yielding the same result obtained via the accounting method.

## 12. Potential example: capacity-doubling dynamic array

Consider a dynamic array with capacity \(m\) containing \(n\) elements, where \(0\le n\le m\). When the array is full, APPEND allocates an array of capacity \(2m\), copies the \(m\) old elements, and inserts the new element.

Choose the potential function:

\[
\boxed{
\Phi(D)=\max(0,\,2n-m).
}
\]

This function measures how full the array is beyond half capacity. When the array is sparse, potential is 0; as it nears full, potential grows to prepay for expansion.

Potential is always nonnegative. Starting with capacity 1 and empty:

\[
\Phi(D_0)=\max(0,0-1)=0.
\]

### Case 1: APPEND without expansion

Actual cost is:

\[
c_i=1.
\]

Capacity \(m\) stays fixed, size grows from \(n\) to \(n+1\). Since \(\max(0,x)\) increases by at most the increase in its argument:

\[
\Delta\Phi
=
\max(0,2(n+1)-m)-\max(0,2n-m)
\le2.
\]

Thus:

\[
\widehat c_i=c_i+\Delta\Phi\le1+2=3.
\]

### Case 2: APPEND with expansion

Before the operation, the array is full:

\[
n=m.
\]

Actual cost consists of copying \(m\) elements and writing the new element:

\[
c_i=m+1.
\]

After the operation, new size is \(m+1\) and new capacity is \(2m\). Potential before and after:

\[
\Phi(D_{i-1})=2m-m=m,
\]

\[
\Phi(D_i)=\max(0,2(m+1)-2m)=2.
\]

Hence:

\[
\Delta\Phi=2-m.
\]

Amortized cost:

\[
\widehat c_i
=(m+1)+(2-m)=3.
\]

### Conclusion

In both cases:

\[
\widehat c_i\le3.
\]

Initial potential is 0 and always nonnegative, so for \(n\) appends:

\[
\boxed{C(n)\le3n.}
\]

Therefore, APPEND has \(O(1)\) amortized cost, even though an expansion has \(\Theta(m)\) actual cost.

### Why choose factor 2?

The function \(2n-m\) is designed so that when the array is full, potential is large enough to offset copying. After doubling capacity, potential drops sharply; that drop pays for the copying cost in the current append.

If the capacity-growth policy changes, the potential function may need to change. Do not reuse a familiar potential function without checking \(\Delta\Phi\) across all cases.

## 13. Potential example: binary counter

Consider an unbounded binary counter. Each INCREMENT increases the counter value by 1. When incrementing, consecutive trailing 1-bits flip to 0, then the first subsequent 0-bit flips to 1.

Actual cost is the number of flipped bits.

Choose potential:

\[
\boxed{\Phi(D)=\text{number of 1-bits in binary representation}.}
\]

Potential is nonnegative and initially 0 if the counter starts at 0.

### Analyzing one increment

Suppose the counter ends with \(k\) consecutive 1-bits, preceded by a 0-bit. When incremented:

- \(k\) 1-bits flip to 0.
- One 0-bit flips to 1.

Actual cost:

\[
c_i=k+1.
\]

The 1-bit count decreases by \(k\) and increases by 1, so:

\[
\Delta\Phi=1-k.
\]

Amortized cost:

\[
\widehat c_i
=(k+1)+(1-k)=2.
\]

### Conclusion

For \(n\) increments:

\[
C(n)\le2n.
\]

Total bit flips are \(O(n)\), even though a single increment can flip \(\Theta(\log n)\) bits when the counter has many trailing 1-bits.

This example clearly illustrates the role of potential: 1-bits created during earlier increments represent latent work to be paid when later increments flip them back to 0.

## 14. Choosing among the three methods

All three methods can apply to the same problem. Which one to choose depends on how you see the total cost structure.

| Method | Use when | Must prove |
|---|---|---|
| Aggregate | You can directly count how often expensive events occur | Total work units are \(O(n)\) |
| Accounting | You can attach credit to specific elements or tasks | Credit bank stays nonnegative |
| Potential | State has a natural accumulated quantity | Potential stays nonnegative and amortized cost is bounded |

### One problem, three proofs

For a stack with MULTIPOP:

- Aggregate: each element is pushed and popped at most once.
- Accounting: each PUSH leaves one credit to pay for its removal.
- Potential: the number of elements in the stack is the potential.

All three proofs yield \(O(n)\) total cost, yet each highlights a different aspect.

### When the aggregate method is hard to use

If operation costs depend intricately on state, or one operation alters multiple resource types, direct counting can get messy. A potential function can fold those effects into a single \(\Delta\Phi\) term.

### When a potential function is hard to choose

If no natural state quantity comes to mind, the accounting method can be easier to explain. One can attach credits directly to individual elements, nodes, or data items.

## 15. Complete amortized proof template

A proof can be structured using the following template.

### Part A: cost model

- Define state \(D_i\).
- Define actual cost \(c_i\).
- State the valid sequence of \(n\) operations.
- State clearly which costs are counted and which are omitted.

### Part B: choose the method

For aggregate, identify cost groups and count occurrences.

For accounting, specify amortized fees and credit storage rules.

For potential, define \(\Phi(D)\) and verify its value domain.

### Part C: prove the step-by-step bound

- If using aggregate: prove each cost group is bounded.
- If using accounting: prove the bank stays nonnegative after every operation.
- If using potential: prove \(\widehat c_i\le a\) for every operation type.

### Part D: sum over the sequence

With the potential method:

\[
\begin{aligned}
C(n)
&=\sum_{i=1}^{n}c_i\\
&=\sum_{i=1}^{n}\widehat c_i
+\Phi(D_0)-\Phi(D_n)\\
&\le an+\Phi(D_0).
\end{aligned}
\]

With the accounting method:

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i\le an.
\]

With the aggregate method, use the directly proved bound:

\[
C(n)\le an+b.
\]

### Part E: state the properly scoped conclusion

State clearly:

- Total cost is \(O(n)\).
- Amortized cost per operation is \(O(1)\).
- An individual operation can still have a larger worst-case bound.
- The conclusion holds for every valid sequence of operations in the stated model.

## 16. Common mistakes in amortized proofs

**Confusing amortized with probabilistic average.** Amortization does not require assuming random operation sequences.

**Looking only at the most expensive operation.** An operation can be expensive yet occur infrequently enough that total cost remains linear.

**Dividing total cost by n without proving the total bound.** One must prove \(C(n)\le an+b\) before concluding \(O(1)\) amortized cost.

**Using negative credit.** In the accounting method, uncreated credit cannot pay for current costs.

**Failing to tie credit to specific elements.** If one credit is spent multiple times, the allocation is invalid.

**Choosing a potential that can become negative.** If \(\Phi(D_n)\) can be unboundedly negative, the final term cannot be dropped arbitrarily.

**Forgetting initial potential.** If \(\Phi(D_0)\ne0\), this term must be kept in the total bound.

**Getting the sign of \(\Delta\Phi\) wrong.** Amortized cost is \(c_i+\Phi(D_i)-\Phi(D_{i-1})\). Decreasing potential offsets actual cost.

**Proving only one operation case.** Every operation type and every edge case must be checked.

**Omitting initialization or function-call costs.** If constant per call, they can be folded into the bound; if non-constant, analyze separately.

**Assuming \(O(1)\) amortized means \(O(1)\) worst-case latency.** Dynamic arrays still have linear expansions; MULTIPOP can still remove many elements in one call.

**Using a potential function without checking valid states.** Prove nonnegativity on all reachable states, not just a few examples.

## 17. Self-check exercises

### Exercise 1 — Goal of amortized analysis

What must be proved to conclude a sequence of \(n\) operations has \(O(1)\) amortized cost per operation?

**Answer:** Prove that total actual cost of every valid sequence of length \(n\) is bounded by \(an+b\), where \(a,b\) are constants.

### Exercise 2 — Distinguishing expectation

An algorithm has \(O(1)\) average cost when inputs are drawn uniformly at random. Does that automatically prove \(O(1)\) amortized cost?

**Answer:** No. Average-case depends on a distribution; amortized analysis requires a total bound over every valid sequence.

### Exercise 3 — Dynamic array total cost

Array capacity grows by powers of 2. What is the order of total elements copied across \(n\) APPENDs?

**Answer:** The geometric sum \(1+2+4+\cdots\) is less than \(2n\), hence \(O(n)\).

### Exercise 4 — Amortized cost of APPEND

If the total cost of \(n\) appends is less than \(3n\), what is the amortized bound per append?

**Answer:** Less than 3 under the chosen cost model, therefore \(O(1)\).

### Exercise 5 — Accounting for a stack

Why can we charge amortized fee 2 for PUSH and 0 for POP?

**Answer:** One unit pays for PUSH itself, and the remaining unit stays on the element to pay when that element is POPped.

### Exercise 6 — MULTIPOP

An element is PUSHed once and removed at most once. How does this help prove total removals?

**Answer:** Total removed elements cannot exceed total inserted elements, hence cannot exceed PUSH count, at most \(n\).

### Exercise 7 — Potential formula

Write the amortized cost formula in terms of potential.

**Answer:**

\[
\widehat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

### Exercise 8 — Telescoping sum

If \(\Phi(D_0)=0\), \(\Phi(D_n)\ge0\), and every \(\widehat c_i\le4\), what is the total cost bound?

**Answer:**

\[
C(n)\le\sum_{i=1}^{n}\widehat c_i\le4n.
\]

### Exercise 9 — Binary counter

An increment has \(k\) consecutive trailing 1-bits. What are the actual cost and potential change if potential equals the number of 1-bits?

**Answer:** Actual cost \(k+1\), potential change \(1-k\), so amortized cost equals 2.

### Exercise 10 — Worst-case vs. amortized

A single MULTIPOP deleting \(r\) elements costs \(\Theta(r)\). Does this contradict \(O(1)\) amortized bound?

**Answer:** No. Amortized bounds apply to total sequence cost; each element can only be deleted after being added and at most once.

## 18. Lesson completion criteria

You have mastered proving amortized cost for a full sequence of updates when you can:

- Write total actual cost \(C(n)=\sum_i c_i\).
- Distinguish worst-case, probabilistic average, and amortized bounds.
- Prove total bounds for every valid sequence of operations.
- Use geometric sums to analyze a capacity-doubling dynamic array.
- Assign credits and prove a nonnegative bank in the accounting method.
- Use one credit for exactly one future cost.
- Choose a nonnegative potential function over valid states.
- Compute the sign of potential change accurately.
- Apply telescoping summation to obtain a total bound.
- Prove amortized costs of PUSH, POP, and MULTIPOP.
- Prove total bit flips in a binary counter are linear in the number of increments.
- State clearly that an amortized bound is not a worst-case per-operation latency bound.

Amortized analysis shifts focus from a single isolated operation to an entire update sequence. Identify actual costs, find a way to count or store accumulated work, and prove total cost does not exceed a linear function of operation count. When assumptions and states are clearly specified, amortized bounds provide a rigorous proof of data-structure maintenance cost, even when occasional operations are very expensive.
