# Potential method and the amortized cost formula

A data structure can perform operations with widely varying costs. Some operations require only a few assignments, while others must copy many elements or update a large part of the structure. To analyze a sequence of operations, we need to capture the fact that earlier cheap operations may have created a favorable state or accumulated enough "reserve" for expensive work later.

The **potential method** models that reserve using a function assigned to each state of the data structure. When an operation increases the potential, its amortized cost is greater than its actual cost; the difference is treated as a prepayment. When an operation decreases the potential, the amortized cost can be smaller than the actual cost; the difference is compensated by the accumulated reserve.

This lesson derives the amortized cost formula from the states before and after an operation, proves why the potential terms cancel out when summed over the entire sequence, and then guides how to choose a potential function. Examples of a stack, a binary counter, and a dynamic array demonstrate how to turn the intuition "expensive operations are paid by accumulated work" into a quantitative proof. The content belongs to the scope of **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, where we evaluate the time and memory of algorithms according to input size, cost model, and sequence of operations.

## 1. Modeling a sequence of operations

Consider a data structure starting in state \(D_0\). After the \(i\)-th operation, the state becomes \(D_i\). A sequence of \(m\) operations has the form:

\[
D_0\xrightarrow{op_1}D_1
\xrightarrow{op_2}D_2
\cdots
\xrightarrow{op_m}D_m.
\]

Denote:

- \(c_i\): actual cost of operation \(op_i\).
- \(\Phi(D_i)\): potential of the data structure after the \(i\)-th operation.
- \(\Delta\Phi_i=\Phi(D_i)-\Phi(D_{i-1})\): change in potential caused by the \(i\)-th operation.
- \(\widehat{c_i}\): amortized cost of the \(i\)-th operation.

The total actual cost of the sequence is:

\[
C_m=\sum_{i=1}^{m}c_i.
\]

The goal is to find an upper bound for \(C_m\) in terms of the number of operations \(m\) and appropriate size parameters. When the total cost is \(O(m)\), the amortized cost per operation of the sequence is \(O(1)\), even though some individual \(c_i\) may be large.

## 2. Definition of amortized cost

For each operation, define:

\[
\boxed{\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1})}
\]

or:

\[
\widehat{c_i}=c_i+\Delta\Phi_i.
\]

This is the central formula of the potential method.

- If \(\Delta\Phi_i>0\), the operation increases the potential. Then \(\widehat{c_i}>c_i\): we add an extra amount to the amortized cost to record the reserve created.
- If \(\Delta\Phi_i<0\), the operation decreases the potential. Then \(\widehat{c_i}<c_i\): the operation is using the accumulated reserve.
- If \(\Delta\Phi_i=0\), the amortized cost equals the actual cost.

Amortized cost is a quantity used in proofs, not necessarily the actual runtime of the program or an amount of money that the program must store.

## 3. Sum formula over the entire sequence

Substitute the definition of amortized cost into the sum:

\[
\begin{aligned}
\sum_{i=1}^{m}\widehat{c_i}
&=\sum_{i=1}^{m}
\left(c_i+\Phi(D_i)-\Phi(D_{i-1})\right)\\
&=\sum_{i=1}^{m}c_i
+\sum_{i=1}^{m}\Phi(D_i)
-\sum_{i=1}^{m}\Phi(D_{i-1}).
\end{aligned}
\]

Write out the two potential sums separately:

\[
\begin{aligned}
\sum_{i=1}^{m}\Phi(D_i)
&=\Phi(D_1)+\Phi(D_2)+\cdots+\Phi(D_m),\\
\sum_{i=1}^{m}\Phi(D_{i-1})
&=\Phi(D_0)+\Phi(D_1)+\cdots+\Phi(D_{m-1}).
\end{aligned}
\]

The intermediate terms cancel pairwise. Only the final potential and initial potential remain:

\[
\boxed{
\sum_{i=1}^{m}\widehat{c_i}
=C_m+\Phi(D_m)-\Phi(D_0)
}
\]

Rearranging:

\[
\boxed{
C_m=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m)
}
\]

This is the general formula relating total actual cost to total amortized cost. The cancellation of intermediate terms is called a telescoping sum.

## 4. Total cost bound theorem

Suppose the potential function satisfies:

\[
\Phi(D)\ge0
\]

for every reachable state, and the initial state has:

\[
\Phi(D_0)=0.
\]

From the sum formula:

\[
C_m=\sum_{i=1}^{m}\widehat{c_i}-\Phi(D_m).
\]

Since \(\Phi(D_m)\ge0\), it follows that:

\[
\boxed{
C_m\le\sum_{i=1}^{m}\widehat{c_i}
}
\]

If we further prove that:

\[
\widehat{c_i}\le K
\]

for all valid operations, where \(K\) is a constant, then:

\[
C_m\le Km=O(m).
\]

Thus the total actual cost of every sequence of \(m\) operations is linear in \(m\). This is how the potential method turns an upper bound on each amortized cost into an upper bound on total actual cost.

### 4.1. Case of non-zero initial potential

Not every structure starts in a state with potential equal to 0. If \(\Phi(D_0)=P_0\) and the final potential remains non-negative, we have:

\[
C_m\le\sum_{i=1}^{m}\widehat{c_i}+P_0.
\]

If \(P_0=O(1)\), or is bounded by a known input parameter, we include that part in the total bound. One must not arbitrarily drop \(\Phi(D_0)\) when the initial state contains significant data or reserve.

### 4.2. Case where potential is only lower-bounded

The non-negativity condition can be replaced by a fixed lower bound:

\[
\Phi(D)\ge L.
\]

Then:

\[
C_m\le\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-L.
\]

We can also add the same constant to all potential values to shift the lower bound to 0. Because the formula only uses the difference \(\Phi(D_i)-\Phi(D_{i-1})\), this shift does not change the amortized costs.

## 5. Meaning of potential

Think of potential as a reserve account:

- A cheap operation can take an amortized cost higher than its actual cost and make the account grow.
- An expensive operation can use the accumulated account to offset its cost.
- The account must not be negative if we want to prove that total amortized cost always suffices to pay total actual cost.

Potential does not necessarily correspond to a memory region or a variable in the program. It is a mathematical function of the data structure's state. Choosing an appropriate function reveals the relationship between operations in the sequence.

A good potential function typically has three characteristics:

1. It can be computed from the current state without knowing the entire history of operations.
2. It increases at states that have accumulated work that may make a later operation expensive.
3. It decreases when the structure performs the accumulated work, and the decrease is large enough to offset the corresponding cost.

## 6. Distinguishing actual cost and amortized cost

| Quantity | How it is determined | Role |
|---|---|---|
| \(c_i\) | Count actual operations in the \(i\)-th call | Describes the work the program actually did |
| \(\Delta\Phi_i\) | Potential after minus potential before | Measures the amount of reserve created or used |
| \(\widehat{c_i}\) | \(c_i+\Delta\Phi_i\) | Allocates cost to the operation in the proof |
| \(C_m\) | \(\sum c_i\) | Total actual cost of the sequence |
| \(\sum\widehat{c_i}\) | Sum of amortized costs | Upper bound for \(C_m\) when initial/final potentials satisfy conditions |

The amortized cost of an operation can be 0 or even negative in some models. That does not mean the operation runs for free or creates negative time. It only means the operation consumes more accumulated potential than its own actual cost.

## 7. Example 1: stack with PUSH, POP, and MULTIPOP

Consider an initially empty stack supporting:

- PUSH(x): add an element, actual cost 1.
- POP(): remove an element if the stack is not empty, actual cost 1.
- MULTIPOP(k): remove up to \(k\) elements; if \(r\) elements are removed, the actual cost is \(r\).

We choose the potential function:

\[
\Phi(D)=\text{number of elements currently in the stack}.
\]

The initial potential is 0 and it is never negative.

### 7.1. PUSH

One element is added, so:

\[
c_i=1,\qquad \Delta\Phi_i=+1.
\]

Amortized cost:

\[
\widehat{c_i}=1+1=2.
\]

The PUSH operation charges 2 units: one unit pays for adding the element, one unit increases the potential.

### 7.2. POP

If the stack is not empty, one element is removed:

\[
c_i=1,\qquad \Delta\Phi_i=-1.
\]

Hence:

\[
\widehat{c_i}=1-1=0.
\]

If the stack is empty, the operation only checks the condition and has constant control cost; the potential does not change. This cost part is still \(O(1)\).

### 7.3. MULTIPOP

Suppose the operation removes \(r\) elements. Then:

\[
c_i=r,\qquad \Delta\Phi_i=-r.
\]

It follows that:

\[
\widehat{c_i}=r-r=0.
\]

If loop-checking and return costs are included, each call has an \(O(1)\) term; the sum of this term over \(m\) calls is \(O(m)\). The cost proportional to the number of removed elements has been offset by the drop in potential.

### 7.4. A concrete sequence

Consider the sequence:

~~~text
PUSH(a), PUSH(b), PUSH(c), MULTIPOP(2), POP()
~~~

Ignoring constant control overhead and counting cost by the number of elements added/removed:

| Operation | Actual cost \(c_i\) | Potential before | Potential after | \(\Delta\Phi_i\) | Amortized cost |
|---|---:|---:|---:|---:|---:|
| PUSH(a) | 1 | 0 | 1 | +1 | 2 |
| PUSH(b) | 1 | 1 | 2 | +1 | 2 |
| PUSH(c) | 1 | 2 | 3 | +1 | 2 |
| MULTIPOP(2) | 2 | 3 | 1 | -2 | 0 |
| POP() | 1 | 1 | 0 | -1 | 0 |
| **Total** | **6** |  |  | **-1** | **6** |

We have:

\[
C_5=6,\qquad
\sum_{i=1}^{5}\widehat{c_i}=6.
\]

Because both the initial and final potentials are 0, the two sums are equal. In another sequence, if it ends with elements still in the stack, the total amortized cost will be greater than the total actual cost by exactly the remaining potential.

## 8. Example 2: binary counter

Consider a binary counter starting from 0. Each INCREMENT operation increases the counter by 1. The actual cost is the number of flipped bits.

Example:

~~~text
0111
  +1
----
1000
~~~

This operation flips four bits. If the counter has many trailing 1-bits, a single increment can take \(\Theta(\log n)\).

Choose the potential:

\[
\Phi(D)=\text{number of 1-bits in the binary representation of }D.
\]

The potential is always non-negative and equals 0 in the initial state.

Suppose an increment has \(t\) trailing consecutive 1-bits. Those bits change from 1 to 0, and the next 0-bit changes to 1. Without considering overflow of a fixed-width counter:

\[
c_i=t+1.
\]

The potential decreases by \(t\) units due to the cleared 1-bits and increases by 1 unit due to the new 1-bit:

\[
\Delta\Phi_i=1-t.
\]

Therefore:

\[
\widehat{c_i}
=(t+1)+(1-t)=2.
\]

Each increment has amortized cost 2 in the bit-flip counting model. For \(m\) increments:

\[
C_m\le2m.
\]

Thus the total number of bit flips is \(O(m)\), even though an individual operation can flip many bits.

If a fixed-width modulo counter is used and an operation overflows from all 1-bits back to all 0-bits, all 1-bits are cleared and no 0-bit is turned on. Then \(c_i=w\), \(\Delta\Phi_i=-w\), so \(\widehat{c_i}=0\). The amortized bound still holds. If the counter saturates at the maximum value, subsequent operations do not change any bits and have constant cost under the model.

## 9. Example 3: dynamic array with doubling capacity

Consider a dynamic array starting with capacity \(C=1\), with no deletion operations performed. Let:

- \(n\): current number of elements.
- \(C\): current capacity.

When the array is full, allocate a new array of capacity \(2C\), copy \(C\) elements, and write the new element. We count copying one element and writing one element as cost 1; allocation and reference-updating costs are treated as constant.

Choose the potential function:

\[
\boxed{\Phi(D)=2n-C+1.}
\]

In the initial state \(n=0,C=1\), we have \(\Phi=0\). After the array expands, the number of elements is at least about half the new capacity; across reachable states, the potential function is non-negative.

### 9.1. Adding an element without needing expansion

When \(n<C\), the operation only writes the new element:

\[
c_i=1.
\]

Capacity is unchanged, the number of elements increases by 1:

\[
\Delta\Phi_i
=\left(2(n+1)-C+1\right)
-(2n-C+1)=2.
\]

Hence:

\[
\widehat{c_i}=1+2=3.
\]

### 9.2. Adding an element that causes the array to expand

Before the operation, the array is full so \(n=C\). The cost of copying and writing is:

\[
c_i=C+1.
\]

After the operation, the number of elements is \(C+1\), and the new capacity is \(2C\). New potential:

\[
\Phi(D_i)=2(C+1)-2C+1=3.
\]

Potential before the operation:

\[
\Phi(D_{i-1})=2C-C+1=C+1.
\]

Therefore:

\[
\Delta\Phi_i=3-(C+1)=2-C.
\]

Amortized cost:

\[
\widehat{c_i}
=(C+1)+(2-C)=3.
\]

Both cases have amortized cost at most 3. It follows that \(m\) appends have total actual cost \(O(m)\), meaning the amortized cost per append is \(O(1)\). A single expansion still has worst-case \(\Theta(n)\).

## 10. How to design a potential function

The main difficulty of the potential method usually lies not in the summation, but in finding a suitable function \(\Phi\). One can begin by identifying the expensive operation and which state causes that operation to occur.

### Step 1: Identify the event causing large cost

Examples:

- The array becoming full, forcing elements to be copied.
- The stack having many elements, forcing MULTIPOP to remove many nodes.
- The counter having many trailing 1-bits, forcing INCREMENT to flip many bits.
- An unbalanced structure, forcing an operation to traverse many nodes.

### Step 2: Find a quantity that accumulates before the event

Ask what in the state indicates how much work has been prepaid:

- The number of elements currently in the stack.
- The number of 1-bits in the counter.
- The gap between the number of elements and the capacity of the array.
- The number of elements in unfavorable positions or the number of nodes with large height.

### Step 3: Choose the direction of change

The potential should increase after cheap operations that can accumulate future work. It should decrease when the expensive operation performs that work.

If the expensive operation does not decrease the potential, the chosen function may not properly capture the needed reserve.

### Step 4: Check lower-boundedness

Prove:

\[
\Phi(D)\ge0
\]

for all valid states, or determine a lower bound \(L\). Do not check only the states in illustrative examples; every state reachable under the operation rules must be checked.

### Step 5: Compute the amortized cost of each operation type

For each operation type, compute:

\[
\widehat{c_i}=c_i+\Delta\Phi_i.
\]

If an operation type still has an amortized cost growing with size, revisit the potential function or accept that the amortized bound of that operation type is not constant.

### Step 6: Sum and conclude

Use the sum formula:

\[
C_m=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
\]

Substitute the proved bounds and properly handle the initial and final potentials. This is the step that turns local calculations into a guarantee for the entire sequence.

## 11. Checklist for a potential function

| Check item | Question | Consequence if not met |
|---|---|---|
| State dependence | Can it be computed from the current state? | Not a state potential function under the current model |
| Initial value | What is \(\Phi(D_0)\)? | Must keep this term in the total bound |
| Lower bound | Does \(\Phi(D)\ge L\) hold for all states? | Cannot drop the final potential without an alternative bound |
| Cheap operations | Which operations increase the potential? | May not have accumulated enough reserve |
| Expensive operations | By how much does the expensive operation decrease potential? | Need to recheck ability to offset cost |
| Amortized cost | What bound does each operation type have? | The total bound may still depend on size |
| Cost model | Have copying, updates, and control been counted? | Result is valid only for the stated cost model |

## 12. Potential can be chosen in multiple ways

There is no single unique potential function for every structure. The same structure sometimes has several different functions that prove the same bound.

Some common patterns:

| Structure state | Potential candidate | Intuition |
|---|---|---|
| Stack | Number of elements | Each element is added before being removed |
| Binary counter | Number of 1-bits | Trailing 1-bits may be cleared in a later increment |
| Dynamic array | Function of element count and capacity | Used capacity accumulates reserve for expansion |
| Queue using two stacks | Number of elements in the input stack | Elements are moved to the output stack at most once per lifetime |
| Self-adjusting search tree | Function of structure and subtree sizes | Structural state reflects traversal cost across nodes |

The rows in the table are hints for finding a function, not substitutes for a proof. For each structure, one must precisely define the state, operations, and cost model before concluding.

## 13. Potential method and accounting method

The two methods describe the same idea from two perspectives:

- The accounting method attaches credit to specific operations or elements.
- The potential method aggregates credit into a single value of the entire state.

In the stack example, the accounting method attaches one unit of credit to each pushed element. The potential method uses the number of elements in the stack as the total credit. Each removal consumes one unit of reserve.

| Aspect | Accounting | Potential |
|---|---|---|
| Object storing reserve in proof | Credit attached to elements or operations | Value \(\Phi(D)\) of the state |
| Crucial condition | Non-negative ledger | Lower-bounded potential |
| How the sequence sums | Total collected charges suffice to pay total cost | Potential differences cancel out |
| Advantage | Easy to explain who pays for which work | Easy to write general formulas and algebraic proofs |

If a potential function is inconvenient, we can try expressing the same argument with accounting credit. Conversely, if credit is hard to attach to individual elements, a potential function can describe the whole reserve more concisely.

## 14. Multiple operation types in the same sequence

A sequence often contains multiple operation types with different amortized bounds. Suppose there are \(q\) operation types. For type \(j\), prove:

\[
\widehat{c_i}\le K_j
\]

for every execution of that type. Let \(m_j\) be the number of executions of type \(j\); then:

\[
\sum_{i=1}^{m}\widehat{c_i}
\le\sum_{j=1}^{q}K_jm_j.
\]

If the initial potential is 0 and the final potential is non-negative:

\[
C_m\le\sum_{j=1}^{q}K_jm_j.
\]

For example with the stack, PUSH has amortized cost 2, while POP and MULTIPOP have amortized cost 0 under the element-counting model. If constant control cost is added for each call, we add an \(O(m)\) term to the total bound.

It is not required that all operations share the same \(K\). What matters is that the sum of amortized costs bounds the total actual cost.

## 15. Handling the end-of-sequence potential

In the formula:

\[
C_m=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m),
\]

the final potential carries a minus sign. Thus, the larger the final potential, the smaller the total actual cost compared to the total amortized cost. This makes sense: the structure retains a portion of unused reserve.

For example, if a sequence only performs many PUSH operations and ends while the stack is still full, the total amortized cost collected is greater than the total actual cost because each element still holds one unit of credit. The difference equals exactly the number of elements remaining in the stack.

If the final potential has no lower bound, it cannot be dropped to conclude a bound solely in terms of \(m\). Therefore, proving \(\Phi(D)\ge0\) or a fixed lower bound is a mandatory part of the argument.

## 16. Initial state and preprocessing

A proof applies only to a specified initial state. One must answer:

- Does the structure start empty or already contain data?
- Is the cost of building the initial state included in the operation sequence?
- Is the initial potential counted in the budget?
- Were any operations executed before measurement began that still created reserve?

If the structure starts with \(n_0\) elements, a total bound may contain an extra \(O(n_0)\) or \(\Phi(D_0)\). If the cost of building the initial structure is omitted, one must explicitly state that it is preprocessing outside the scope of analysis.

For example, a stack already containing \(n_0\) elements without counting earlier PUSHes: the initial potential is \(n_0\). A MULTIPOP removing everything can take \(\Theta(n_0)\), so one cannot prove the total cost is only \(O(m)\) when \(m=1\) without accounting for \(n_0\) or the initial potential.

## 17. Can amortized cost be negative?

By definition:

\[
\widehat{c_i}=c_i+\Delta\Phi_i.
\]

If the potential decreases by more than the actual cost, \(\widehat{c_i}\) can be negative. This does not break the sum formula, provided the potential is consistently defined and has an appropriate lower bound.

In many basic examples, amortized costs are non-negative:

- PUSH: equals 2.
- POP: equals 0.
- MULTIPOP: equals 0 under the element-counting model.
- INCREMENT: equals 2 in the counter example.

However, non-negativity of each individual \(\widehat{c_i}\) is not a mandatory condition of the method. The required conditions for a total bound are an upper bound on the total amortized cost and a lower bound on the final potential.

## 18. Precision of the cost model

When applying the formula, one unit of cost must be clearly defined:

- One assignment or one element copy?
- One bit read or one bit write?
- One node traversal or one pointer update?
- Are condition checks, memory allocation, and function returns counted?

For example, a MULTIPOP removing \(r\) elements has \(r\) element removals, but also has constant control cost for the call. We can use the model \(c_i=r\) to analyze the part of the work proportional to the number of elements, and then add \(O(1)\) per call. Or use \(c_i=r+1\) from the start; then the amortized cost is 1 instead of 0. Both approaches yield a total of \(O(m)\), as long as the model is applied consistently.

If each element has size \(s\) bytes and copying takes \(O(s)\), one cannot treat copying cost as constant when \(s\) grows with the input. Then \(s\) must be included in the model or total bytes copied must be analyzed.

## 19. Distinguishing amortization from expectation

The potential method requires no randomness assumptions. A proof typically holds for every valid operation sequence, even a sequence chosen to make the data structure as expensive as possible within the model.

Expected analysis requires a probability distribution and computes the average under that distribution. Both types of analysis can appear in the same system, but they do not replace each other.

| Question | Appropriate tool |
|---|---|
| How expensive can a single operation be? | Worst-case |
| What is the maximum total cost of any sequence of \(m\) operations? | Amortized |
| Under a specific input distribution, what is the average cost? | Expected |
| Which accumulated state offsets an expensive operation? | Potential function |

For example, a structure can have \(O(1)\) amortized cost for insertion, while a lookup operation has \(O(1)\) expected cost under a hashing assumption. When reporting, the two guarantees and the assumptions of each guarantee must be stated separately.

## 20. Common mistakes when using the potential method

- **Reversing the sign of the potential difference.** One must use potential after minus potential before: \(\Phi(D_i)-\Phi(D_{i-1})\).
- **Summing the formula incorrectly.** The remaining term is \(\Phi(D_m)-\Phi(D_0)\), because the intermediate terms cancel out.
- **Dropping the initial potential.** If the initial state does not have potential 0, \(\Phi(D_0)\) must be kept in the bound.
- **Ignoring the lower bound of the potential.** One cannot conclude that the actual total is bounded if the final potential can decrease without bound.
- **Choosing a function that does not reflect expensive operations.** If an expensive operation does not decrease the potential, check whether the function properly describes the reserve.
- **Checking only a few states.** The function must satisfy the condition on every reachable state.
- **Confusing amortized cost with execution time.** This is an allocation tool in a proof, not a runtime measurement.
- **Requiring every amortized cost to be non-negative.** That condition is unnecessary; what matters is the total bound and the potential lower bound.
- **Ignoring control overhead.** If the model only counts processed elements, a constant term per call must be added.
- **Mixing multiple cost models.** The same convention must be used when computing \(c_i\) across all operations.
- **Concluding the worst-case of a single operation from an amortized bound.** An amortized bound is a guarantee over a sequence, and does not turn an expensive operation into a constant worst-case operation.

## 21. Procedure for presenting a complete proof

A clear solution can follow this order:

1. Describe the state of the data structure and the allowed operations.
2. Choose the actual cost model \(c_i\).
3. Define the potential function \(\Phi(D)\).
4. Prove the initial value and lower bound of the potential.
5. For each operation type, compute \(c_i\) and \(\Delta\Phi_i\).
6. Derive \(\widehat{c_i}=c_i+\Delta\Phi_i\).
7. Prove an upper bound for each amortized cost.
8. Sum the amortized costs over \(m\) operations.
9. Use the sum formula to derive a bound for the total actual cost.
10. State clearly the worst-case of each operation, the amortized cost, and the assumptions about the initial state.

It is not necessary to write out every simple algebraic manipulation at length, but there must be enough information for the reader to check signs, potential conditions, and conclusions.

## 22. Self-check exercises

**Question 1.** What is the amortized cost formula for the \(i\)-th operation?

**Answer:** \(\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1})\), where \(D_{i-1}\) and \(D_i\) are the states before and after the operation.

**Question 2.** When summing the amortized costs of \(m\) operations, which potential terms remain?

**Answer:** Only \(\Phi(D_m)-\Phi(D_0)\) remains, because the terms at intermediate states cancel pairwise.

**Question 3.** What condition allows concluding that the total actual cost does not exceed the total amortized cost?

**Answer:** Initial potential equals 0 and final potential is non-negative; more generally, a lower bound on the final potential is needed and the initial potential must be kept in the formula.

**Question 4.** Why choose the number of elements as the potential for a stack?

**Answer:** Each PUSH increases the potential by one unit, while each POP or MULTIPOP removing an element decreases the potential by exactly one unit. The reserve created earlier compensates for the work of removing elements.

**Question 5.** Why is the number of 1-bits a suitable potential for a binary counter?

**Answer:** An increment clears trailing 1-bits and turns on the next 0-bit. The actual cost \(t+1\) is offset by the potential change \(1-t\), giving an amortized cost of 2.

**Question 6.** Does a negative amortized cost invalidate the sum formula?

**Answer:** No. Negative amortized cost can occur when the potential drops sharply. The sum formula remains valid if the potential function is consistently defined and has the necessary lower bound.

**Question 7.** If a structure starts with potential \(P_0>0\), how must it be handled?

**Answer:** Keep the \(P_0\) term in the bound: \(C_m\le\sum_i\widehat{c_i}+P_0\), when the final potential is non-negative.

---

The potential method defines amortized cost as actual cost plus the change in potential of the data structure. When summed over the entire sequence, intermediate potential terms cancel out, leaving the relation \(C_m=\sum_i\widehat{c_i}+\Phi(D_0)-\Phi(D_m)\). If the initial potential is accounted for and the final potential is lower-bounded, an upper bound on amortized cost becomes an upper bound on total actual cost. Choosing an appropriate potential function is the decisive step: it must reflect reserve accumulated by cheap operations and used when expensive operations occur. This approach allows accurate analysis of operation sequences without confusing amortized cost with the worst-case of a single operation or expected cost.
