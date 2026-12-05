# Credit invariant at the end of every operation prefix

In amortized analysis using the accounting method, each operation is assigned an amortized charge. This charge can be greater than the actual cost to accumulate credit for the future, or smaller than the actual cost to use credit accumulated earlier. An analysis is valid only when the credit account is non-negative after every prefix of the operation sequence.

This condition is important because the cost of an expensive operation can be paid using the credit left behind by preceding operations. We must not take credit from future operations to pay retroactively for an expense that has already occurred. If the account is non-negative only at the end of the entire sequence but negative at an intermediate prefix, the charging scheme has borrowed future credit in advance and is not a valid accounting proof with an initial balance of 0.

This lesson constructs the credit balance invariant, proves the cost bound for every prefix, distinguishes the end-of-sequence condition from the every-prefix condition, connects the accounting method with the potential function, and applies them to a stack and a capacity-doubling dynamic array.

## 1. Learning objectives

After this lesson, you can:

- Define actual cost, amortized charge, and credit balance.
- Write the balance formula after the \(t\)-th prefix.
- State the condition required for the credit account to be valid at every point when an operation finishes.
- Prove that the total actual cost of every prefix does not exceed the total amortized charge collected.
- Explain why checking only the end-of-sequence balance is not enough.
- Distinguish accumulated credit, consumed credit, and unauthorized debt.
- Design a charging scheme so that the balance is non-negative for every valid sequence of operations.
- Connect the credit balance with the potential function in the potential method.
- Analyze the stack and dynamic array examples using the balance invariant.
- Use the credit condition to derive amortized bounds for each operation and for the entire prefix.

## 2. Cost model and credit account

Consider a sequence of operations:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

For each operation \(op_i\), let:

- \(c_i\): actual cost of the \(i\)-th operation.
- \(\hat c_i\): amortized charge assigned to the \(i\)-th operation.
- \(B_i\): credit balance after completing the \(i\)-th operation.

We start with an empty account:

\[
B_0=0.
\]

After performing an operation, we collect the amortized charge \(\hat c_i\) and pay the actual cost \(c_i\). The new balance is:

\[
\boxed{B_i=B_{i-1}+\hat c_i-c_i}.
\]

There are three cases:

1. If \(\hat c_i>c_i\), the operation leaves credit behind.
2. If \(\hat c_i=c_i\), the operation pays for itself exactly.
3. If \(\hat c_i<c_i\), the operation must use credit already in the account.

Credit is not necessarily real money. It is a bookkeeping device to track the portion of cost that has been prepaid and reserved for future operations.

### 2.1. Validity condition at every prefix

A prefix of length \(t\) is the sequence consisting of the first \(t\) operations:

\[
\sigma_t=(op_1,\ldots,op_t).
\]

The accounting method is valid when:

\[
\boxed{B_t\ge 0\quad\text{for all }t=0,1,\ldots,m.}
\]

Substituting the balance formula gives:

\[
\boxed{
\sum_{i=1}^{t}\hat c_i
\ge
\sum_{i=1}^{t}c_i
\quad\text{for all }t.
}
\]

This is the condition that the credit balance be non-negative at the end of every operation prefix.

In other words, the total amortized charge collected up to time \(t\) must be sufficient to pay the entire actual cost incurred up to that time. The remaining difference is credit available for the future.

### 2.2. Why must every prefix be checked?

An operation with a large cost may need credit accumulated from many preceding operations. If the account has already gone negative before a future operation appears, we are spending funds that have not yet been collected.

The every-prefix condition prevents borrowing credit from the future. It ensures that every operation in the sequence is paid for by charges collected from that operation itself or earlier operations.

### 2.3. Balance invariant

An equivalent way to state this is by using an invariant:

> After every valid prefix, the credit balance equals the total amortized charge collected minus the total actual cost paid, and that balance is non-negative.

We prove the invariant by induction:

- Initially \(B_0=0\), so the invariant holds.
- Suppose after operation \(i-1\), \(B_{i-1}\ge0\).
- When operation \(i\) finishes, the balance is \(B_i=B_{i-1}+\hat c_i-c_i\).
- If the charging scheme ensures \(B_i\ge0\) for every valid operation, the invariant continues to hold.

What needs to be proved in a specific analysis is precisely the final step: every operation that can occur leaves a non-negative balance.

## 3. Bound on total cost for each prefix

From the formula:

\[
B_t=\sum_{i=1}^{t}(\hat c_i-c_i)
\]

and the condition \(B_t\ge0\), we deduce:

\[
\boxed{
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i
}
\]

for all \(t\).

This is the main result of the accounting method. It states that the total actual cost of any prefix is upper-bounded by the total amortized charge assigned to that prefix.

If each operation has an amortized charge not exceeding a constant \(a\):

\[
\hat c_i\le a,
\]

then:

\[
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i
\le at.
\]

Hence the total cost of every prefix of length \(t\) is:

\[
O(t),
\]

and the average amortized cost per operation does not exceed \(a\).

### 3.1. An amortized bound is not a per-operation worst-case bound

An individual operation can have an actual cost greater than \(a\). That does not contradict the amortized bound if the account already has sufficient credit.

For example, an operation with actual cost 8 but assigned charge 3 can be valid if at least 5 credits were accumulated beforehand. Upon completing the operation, the balance remains non-negative.

Therefore, an amortized bound limits the average cost of every prefix, rather than claiming that every operation has an actual cost not exceeding \(a\).

### 3.2. Guarantee for every sequence of operations

When analyzing a data structure, we usually want a guarantee for every valid sequence of operations, not just one specific sequence.

In that case, the charging scheme must be accompanied by an argument that the balance is non-negative after every operation that can appear in any valid sequence.

A balance table for one example only proves the validity of that sequence. To obtain a general theorem, one must describe the state of the data structure and prove the balance invariant from the initial state to every reachable state.

## 4. End-of-sequence condition differs from every-prefix condition

Checking only \(B_m\ge0\) at the end of the sequence is not enough. An account can be negative for a period of time and then become positive again thanks to charges collected later.

Consider two operations with actual costs and amortized charges as follows:

| Operation | Actual cost \(c_i\) | Amortized charge \(\hat c_i\) | Balance after operation |
|---|---:|---:|---:|
| 1 | 8 | 3 | -5 |
| 2 | 1 | 6 | 0 |

The total actual cost is:

\[
8+1=9.
\]

The total amortized charge is also:

\[
3+6=9.
\]

The final balance is 0, but after the first operation:

\[
B_1=3-8=-5.
\]

This charging scheme is invalid when the initial account is 0. The first operation needed to borrow 5 credits from the second operation's charge.

### 4.1. Why cannot future charges pay for the past?

In the accounting model, actual cost is incurred when the operation executes. Credit can only be accumulated from charges already collected.

If the balance is negative after a prefix, we cannot explain the cost of that prefix using uncollected charges. A charge in the future can make the end-of-sequence balance positive, but it cannot fix the deficit that occurred at an earlier time.

### 4.2. When can we start with initial credit?

Some analyses allow the data structure to start with a reserve credit \(B_0>0\). Then the condition becomes:

\[
B_0+\sum_{i=1}^{t}(\hat c_i-c_i)\ge0
\]

for every prefix \(t\).

The corresponding total cost bound is:

\[
\sum_{i=1}^{t}c_i
\le
B_0+\sum_{i=1}^{t}\hat c_i.
\]

The initial credit must be stated explicitly and included in the bound. One must not implicitly assume an initial reserve if the problem model does not provide one.

## 5. Procedure for designing a valid charging scheme

When constructing the accounting method for a data structure, one can follow these steps:

1. **Define actual cost.** Choose an operation-counting model such as number of element writes, number of copies, number of comparisons, or weighted sum of operations.
2. **List the operation types.** For example, insert, delete, search, expand capacity, or merge data.
3. **Choose amortized charges.** Assign a charge to each operation type or to each specific state.
4. **Determine where credit is held.** Credit can reside in a shared account or be attached to specific objects.
5. **Specify how credit is consumed.** Every future cost must be paid using already-existing credit.
6. **Write the balance update formula.** Use \(B_i=B_{i-1}+\hat c_i-c_i\).
7. **Choose a state invariant.** Describe the balance in terms of the number of elements, capacity, number of 1-bits, or another state of the structure.
8. **Prove the base case.** Check that the initial balance is non-negative.
9. **Prove the maintenance step.** For each operation type, prove that the balance after the operation remains non-negative.
10. **Derive the prefix bound.** Sum the balance formula to bound the total actual cost by the total amortized charge.

A charging scheme that merely looks reasonable on a few examples is not enough. The most important step is proving that the balance invariant is maintained for every valid operation.

## 6. Shared credit and object-attached credit

There are two common ways to organize the credit ledger.

### 6.1. Shared credit account

All credits are placed into a shared reserve. An expensive operation can use any credit accumulated earlier.

The advantage is that the proof usually only needs to track a single balance:

\[
B_t\ge0.
\]

This approach is suitable when credits are interchangeable and do not depend on the identity of the element that created them.

### 6.2. Object-attached credit

Credit is placed on each element or each component of the data structure. When a future operation acts on that object, it uses the credit attached to that object.

For example, each element in a stack can hold one credit to pay the cost of popping that element from the stack.

This approach helps explain why a future operation can be paid for. However, one must ensure:

- Each credit is consumed only once.
- A deleted object does not carry already-consumed credit to another operation.
- Credit is attached to the exact object that can incur the cost.
- The sum of credits across all objects equals the balance used in the proof.

If credit cannot be transferred between objects, a non-negative total account may not be enough to prove that each object can pay for itself. In that case, credit-allocation constraints must also be checked.

## 7. Example 1: Stack with PUSH, POP, and MULTIPOP

Consider a stack supporting three operations:

- PUSH: add an element to the top.
- POP: remove an element from the top if the stack is not empty.
- MULTIPOP(k): remove up to \(k\) elements from the top.

Use the cost model that counts the number of elements written or removed:

- PUSH has actual cost 1.
- POP removing one element has cost 1.
- MULTIPOP removing \(r\) elements has cost \(r\).
- POP or MULTIPOP on an empty stack is an operation that does not modify data and has cost 0 in this model.

### 7.1. Assigning credits

We assign amortized charges:

| Operation | Actual cost | Amortized charge |
|---|---:|---:|
| PUSH | 1 | 2 |
| POP removing one element | 1 | 0 |
| MULTIPOP removing \(r\) elements | \(r\) | 0 |

Each PUSH pays 2 units:

- 1 unit pays the cost of pushing the element.
- 1 unit is attached to the new element as credit reserved for when the element is removed.

When POP or MULTIPOP removes an element, the credit attached to that element is used to pay the removal cost.

### 7.2. Balance invariant

Let \(s_i\) be the number of elements in the stack after the \(i\)-th prefix.

We have the invariant:

\[
\boxed{B_i=s_i.}
\]

Initially, the stack is empty and \(B_0=0\), so the invariant holds.

- For PUSH: actual cost is 1, amortized charge is 2. The balance increases by 1; the number of elements also increases by 1.
- For POP: actual cost is 1, amortized charge is 0. The balance decreases by 1; the number of elements also decreases by 1. The credit on the removed element pays the cost.
- For MULTIPOP removing \(r\) elements: actual cost is \(r\), amortized charge is 0. The balance decreases by \(r\); the number of elements also decreases by \(r\). Each removed element uses one credit.

Hence the invariant is always maintained. Since the number of elements is non-negative:

\[
B_i=s_i\ge0
\]

after every operation prefix.

### 7.3. Bound on total cost

For a sequence with \(p\) PUSH operations, the total amortized charge is:

\[
2p.
\]

Since the balance is non-negative, the total actual cost of every prefix does not exceed the total amortized charge of that prefix:

\[
\sum c_i\le2p.
\]

Every PUSH, POP, or MULTIPOP operation has an amortized charge of at most 2. If there are \(t\) operations, we also have the simple bound:

\[
\sum_{i=1}^{t}c_i\le2t.
\]

This explains why MULTIPOP can remove many elements at once while the amortized cost remains constant per operation. A single MULTIPOP can take \(O(n)\) in an individual case, but the removed elements were pushed earlier and each element can be removed only once.

## 8. Example 2: Capacity-doubling dynamic array

Consider a dynamic array with initial capacity 1. When the array is full and an element needs to be added, we allocate a new array of double the capacity and copy all old elements into the new memory region.

Cost model:

- Writing the new element: 1 unit.
- Copying an old element during expansion: 1 unit.
- When not full, appending only needs to write the new element.
- When full at capacity \(m\), appending needs to copy \(m\) elements and then write the new element, for a total cost of \(m+1\).

An append at the time of expansion has a large cost, but previous appends have paid amortized charges to accumulate credit.

### 8.1. Assigning an amortized charge of 3

We assign each append operation an amortized charge of:

\[
\hat c_i=3.
\]

Each append:

- 1 unit pays for writing the new element.
- The remaining 2 units are placed into the shared credit account.

When expansion is needed, the account uses accumulated credit to pay for copying the old elements.

### 8.2. Proving a non-negative balance for every prefix

After \(t\) appends, the total actual cost consists of:

\[
C_t=t+M_t,
\]

where \(M_t\) is the total number of elements copied in the expansions occurring in that prefix.

The capacity grows as powers of 2. The expansions copy respectively:

\[
1,2,4,\ldots,2^r
\]

elements, if the last expansion in the prefix had old capacity \(2^r\).

The total number of elements copied is:

\[
M_t=1+2+4+\cdots+2^r
=2^{r+1}-1.
\]

An expansion with old capacity \(2^r\) can only occur when the number of appends has reached at least \(2^r+1\). Therefore:

\[
t\ge2^r+1.
\]

It follows that:

\[
M_t=2^{r+1}-1<2t.
\]

If the prefix has had no expansions yet, then \(M_t=0\), and the inequality still holds.

Therefore, for every prefix:

\[
C_t=t+M_t<3t.
\]

The total amortized charge collected is \(3t\), so:

\[
B_t=3t-C_t>0
\]

after every prefix with at least one operation. For the empty prefix, \(B_0=0\).

Thus, assigning a charge of 3 to each append is valid at every prefix.

### 8.3. Viewing via the credit balance

The shared credit account does not need to attach each credit coin to a specific element. On each append, the account receives 2 units after paying the cost of writing the new element.

During expansion, the account pays the cost of copying the existing elements. The summation proof above shows that the credit accumulated from earlier appends is always enough to pay the copying cost at every expansion.

The important point is that credit is accumulated before the expansion occurs. We do not need to assume that the append causing the expansion can use charges from future operations.

## 9. Connection with the potential method

The potential method describes the same principle using a function attached to the state of the data structure.

Let \(S_i\) be the state after the \(i\)-th operation. Choose a potential function:

\[
\Phi(S_i)\ge0
\]

for every reachable state, and usually choose:

\[
\Phi(S_0)=0.
\]

Define the amortized cost:

\[
\boxed{
\hat c_i=c_i+\Phi(S_i)-\Phi(S_{i-1}).
}
\]

If the potential increases, the operation accumulates energy for the future. If the potential decreases, the operation uses the accumulated energy to pay for the actual cost.

### 9.1. Proof via telescoping sum

Summing the amortized costs of \(t\) operations:

\[
\begin{aligned}
\sum_{i=1}^{t}\hat c_i
&=\sum_{i=1}^{t}
\left(c_i+\Phi(S_i)-\Phi(S_{i-1})\right)\\
&=\sum_{i=1}^{t}c_i+\Phi(S_t)-\Phi(S_0).
\end{aligned}
\]

The intermediate potential terms cancel out. If \(\Phi(S_0)=0\) and \(\Phi(S_t)\ge0\), we have:

\[
\sum_{i=1}^{t}c_i
=
\sum_{i=1}^{t}\hat c_i-\Phi(S_t)
\le
\sum_{i=1}^{t}\hat c_i.
\]

Since the condition \(\Phi(S_t)\ge0\) holds for every reachable state, the inequality holds for every prefix.

### 9.2. The credit balance is the potential

In the accounting interpretation, we can set:

\[
B_i=\Phi(S_i).
\]

Then the balance formula:

\[
B_i=B_{i-1}+\hat c_i-c_i
\]

becomes:

\[
\hat c_i=c_i+\Phi(S_i)-\Phi(S_{i-1}).
\]

Therefore, the accounting method and the potential method are two ways of describing the same principle:

- Accounting tracks accumulated credit.
- Potential assigns a value to the state to represent that amount of credit.

### 9.3. Non-negativity condition of the potential function

If a potential function is negative at a reachable state, it cannot be directly interpreted as a non-negative amount of credit in an account with initial balance 0.

A potential function may still produce a useful algebraic identity, but to use it as a standard amortized proof, one must ensure:

\[
\Phi(S_0)=0,\qquad \Phi(S)\ge0
\]

for every reachable state.

If a non-zero initial potential is used, that initial potential amount must be included in the bound:

\[
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i+\Phi(S_0).
\]

This initial constant should not be omitted when interpreting the result.

## 10. How to construct a potential function from credit

One way to find a potential function is to start from the credit ledger of the accounting method.

1. Identify the future costs that the data structure may have to pay.
2. Identify the current operations that can collect credit in advance for those costs.
3. Count the remaining amount of credit in each state.
4. Express the total credit as a function of the state.
5. Check the function against the initial condition and non-negativity.
6. Substitute the function into the amortized cost formula.
7. Prove that the amortized cost of each operation type has the desired bound.

For example, in a stack, each element currently in the stack holds one credit. The total credit equals the number of elements, so choose:

\[
\Phi(S)=|S|.
\]

For a doubling dynamic array, a suitable potential function can be expressed in terms of the number of elements \(n\) and capacity \(m\):

\[
\Phi(n,m)=2n-m+1
\]

with the initial state having capacity 1 and \(n=0\). This function is non-negative on reachable states of the doubling strategy. It yields an amortized cost of 3 for each append under the stated model.

### 10.1. Checking the potential function of the dynamic array

We verify the formula above for the append operation. Let \(n\) be the current number of elements and \(m\) be the array capacity.

The initial state has \(n=0,m=1\), so:

\[
\Phi(0,1)=2\cdot0-1+1=0.
\]

The potential function is also non-negative at every reachable state. When capacity is 1, the number of elements can only be 0 or 1. After each expansion from capacity \(m/2\) to \(m\), the number of elements immediately after expansion is \(m/2+1\), then increases gradually to \(m\). Therefore for \(m\ge2\), we have \(n\ge m/2+1\), which implies:

\[
\Phi(n,m)=2n-m+1\ge3.
\]

Consider the two cases of the append operation:

**No expansion needed.** The actual cost is \(c=1\), the number of elements increases from \(n\) to \(n+1\), and capacity stays unchanged. Therefore:

\[
\Delta\Phi=2(n+1)-m+1-(2n-m+1)=2.
\]

Amortized cost:

\[
\hat c=c+\Delta\Phi=1+2=3.
\]

**Expansion needed.** Before the operation, the array is full so \(n=m\). We copy \(m\) elements and write the new element, so the actual cost is \(c=m+1\). After the operation, the number of elements is \(m+1\) and the new capacity is \(2m\). The potential before and after are respectively:

\[
\Phi_{\text{before}}=2m-m+1=m+1,
\]

\[
\Phi_{\text{after}}=2(m+1)-2m+1=3.
\]

Therefore:

\[
\Delta\Phi=3-(m+1)=2-m,
\]

and the amortized cost:

\[
\hat c=(m+1)+(2-m)=3.
\]

Both cases have amortized cost 3, and the potential is non-negative at every reachable state. By telescoping sum, the total actual cost of every prefix does not exceed \(3t\), matching the credit account proof in the previous section.

## 11. Prefix-by-prefix balance example

Suppose a sequence of operations has actual costs:

\[
(c_1,c_2,c_3,c_4)=(1,4,1,3)
\]

and we assign amortized charges:

\[
(\hat c_1,\hat c_2,\hat c_3,\hat c_4)=(2,2,2,3).
\]

We compute the balances successively:

\[
B_0=0.
\]

\[
B_1=0+2-1=1.
\]

\[
B_2=1+2-4=-1.
\]

\[
B_3=-1+2-1=0.
\]

\[
B_4=0+3-3=0.
\]

Although the final balance is 0, the balance after the second prefix is negative. Hence this charging scheme is invalid with an initially empty account.

If we want the second operation to have cost 4, we need at least 2 credits after the first operation when the second operation's amortized charge is 2. We can increase the charge of the first operation or change how charges are distributed among operations, as long as the non-negativity invariant is maintained for every prefix.

This example shows that looking only at total cost and total charge over the whole sequence can miss a violation in the middle.

## 12. Condition by operation type

In practice, a data structure often has multiple operation types. We can build a checklist table for each type.

| Operation type | Actual cost | Amortized charge | Effect on balance |
|---|---|---|---|
| Cheap operation | Small | May be greater than cost | Accumulates credit |
| Comparable-cost operation | Close to charge | Equal or close to cost | Balance changes little |
| Expensive operation | Large | May be smaller than cost | Consumes previous credit |
| Non-mutating operation | May be 0 or constant | Depends on model | May accumulate or leave credit unchanged |

For each operation type, one must check:

\[
B_{\text{new}}=B_{\text{old}}+\hat c-c\ge0.
\]

If the operation cost depends on the state, the amortized charge can also depend on the state. In that case, the inequality must be proved for every valid state, not just for one specific input size.

## 13. Can credit be consumed multiple times?

No. A credit can only pay once for one unit of cost.

If an operation needs 5 units of cost and we use 3 credits to pay, the balance must decrease by exactly 3 units. One cannot continue using those same 3 credits to pay for another operation.

When credit is attached to an element, deleting the element usually simultaneously consumes or cancels the credit attached to it. If the element is copied, one must specify whether credit is transferred to the copy or not. Credit must not be duplicated merely because data is duplicated.

When credit is in a shared account, one only needs to track the total balance, but still must ensure that no expense makes the balance negative.

### 13.1. Credit does not represent future operations guaranteed to happen

An element may be added and then never deleted in the operation sequence under consideration. The credit attached to it remains in the account when the sequence ends.

That does not make the proof wrong. The amortized method only requires that total actual cost not exceed total collected charge. Remaining credit can be kept for future operations outside the current prefix.

### 13.2. Sequence ending with a surplus in the account

There is no requirement that the final balance must be 0. The validity condition only requires:

\[
B_t\ge0.
\]

A positive balance means more amortized charge was collected than actual cost needed in the prefix. The surplus is a valid reserve.

## 14. Distinguishing amortized analysis and expected analysis

Both amortized analysis and expected analysis can yield a small average cost, but they rely on different arguments.

| Aspect | Amortized analysis | Expected analysis |
|---|---|---|
| Foundation | Total cost of every valid operation sequence | Expectation under a probability distribution |
| Main condition | Non-negative credit balance at every prefix or non-negative potential | Well-defined probability model |
| Distribution dependence | No probability distribution needed | Yes |
| Guarantee | Total bound for every valid sequence if proved correctly | Average bound under the probability model |
| Individual expensive operation | Can be paid using prior credit | Can occur with small probability |

A sequence of operations can contain an expensive operation yet still have a small amortized bound because prior operations accumulated credit. There is no need to assume the expensive operation happens rarely.

Conversely, an expected analysis can give a small average cost due to low occurrence probability, even without any credit invariant guaranteeing a bound for every sequence.

## 15. Common mistakes

- **Checking only the end-of-sequence balance.** The balance must be checked after every prefix.
- **Allowing a temporarily negative balance.** That means the current operation is borrowing future credit.
- **Not stating the initial balance.** One must specify whether the account starts at 0 or has a pre-granted reserve.
- **Assigning charges without defining actual cost.** The balance cannot be proved without a cost model.
- **Not specifying where credit is stored.** One must know whether credit is a shared fund or attached to individual elements.
- **Using one credit multiple times.** Each unit can be consumed only once.
- **Assuming an expensive operation must have an amortized charge as high as its actual cost.** Prior credit can pay the difference.
- **Assuming the amortized charge must always equal the actual cost.** Accumulating or consuming the difference is the core mechanism.
- **Using finite examples instead of a general proof.** One must prove the balance is non-negative for every valid operation.
- **Confusing the amortized bound with the per-operation worst-case bound.** An individual operation can still be expensive.
- **Ignoring the initial state in the potential method.** If initial potential is non-zero, that amount must be included in the bound.
- **Using a negative potential function while still calling it credit.** Credit must be non-negative; one must normalize or include an initial reserve in the model.
- **Confusing amortized analysis with expected analysis.** Amortization needs no probability distribution to guarantee total cost for every valid sequence.

## 16. Self-check exercises

### Exercise 1: Balance condition

Write the balance formula after the \(t\)-th prefix if the initial account is 0.

**Solution.**

\[
B_t=\sum_{i=1}^{t}(\hat c_i-c_i).
\]

The validity condition is \(B_t\ge0\) for all \(t\).

### Exercise 2: Checking a charging scheme

A sequence has two operations with actual costs 6 and 2. The amortized charges are 4 and 4 respectively. Is the charging scheme valid?

**Solution.**

After the first operation:

\[
B_1=4-6=-2.
\]

Since the balance is negative, the charging scheme is invalid with an initial balance of 0, even though the final balance is 0.

### Exercise 3: Bound on total cost

If every operation has an amortized charge not exceeding 5 and the balance is non-negative at every prefix, what is the upper bound on the total actual cost of \(t\) operations?

**Solution.**

\[
\sum_{i=1}^{t}c_i
\le
\sum_{i=1}^{t}\hat c_i
\le5t.
\]

### Exercise 4: Stack

In the stack model, each PUSH has actual cost 1 and amortized charge 2. Each POP has actual cost 1 and amortized charge 0. What quantity equals the remaining credit after a prefix?

**Solution.** The remaining credit equals the number of elements currently in the stack. Each element in the stack holds one credit to pay when it is removed.

### Exercise 5: Dynamic array

A dynamic array doubles its capacity when full. If each append is charged an amortized charge of 3, part pays for writing the new element and what is the remaining part used for?

**Solution.** One unit pays for writing the new element; the remaining two units accumulate in the shared account to pay the cost of copying elements when expanding capacity.

### Exercise 6: Potential method

Write the amortized cost formula in terms of the potential function.

**Solution.**

\[
\hat c_i=c_i+\Phi(S_i)-\Phi(S_{i-1}).
\]

If \(\Phi(S_0)=0\) and \(\Phi(S_i)\ge0\) for every reachable state, the total actual cost of every prefix does not exceed the total amortized cost.

### Exercise 7: Initial credit

If the account has \(B_0=4\) initial credits, how do the validity condition and total cost bound change?

**Solution.**

\[
B_0+\sum_{i=1}^{t}(\hat c_i-c_i)\ge0.
\]

Hence:

\[
\sum_{i=1}^{t}c_i
\le
4+\sum_{i=1}^{t}\hat c_i.
\]

The initial reserve must be counted explicitly in the bound.

### Exercise 8: Amortized or expected?

An algorithm has its total cost proved not to exceed \(7t\) for every valid sequence of operations. Is this an amortized or expected result?

**Solution.** This is an amortized bound if the proof is based on a valid charging scheme or a non-negative potential function. No probability distribution is needed to have a guarantee for every operation sequence.

## 17. Checklist for verifying a credit proof

Before concluding that a charging scheme is valid, verify:

- What balance does the account start with?
- Has the actual cost of each operation been clearly defined?
- At what point is the amortized charge collected?
- Is the balance update formula consistent?
- Is the balance after the first operation non-negative?
- For each operation type, can the new balance be proved non-negative?
- Is any consumed credit reused?
- Does object-attached credit remain valid when the object is deleted or moved?
- Is the condition proved for every reachable state or only one example?
- Is the total cost of every prefix genuinely bounded by the total charge collected?
- If using a potential function, have the initial value and non-negativity on all states been checked?

If all conditions are satisfied, the charging scheme provides a valid amortized proof.

## 18. Conclusion

In the accounting method, credit accumulates when the amortized charge exceeds the actual cost and is consumed when an operation is more expensive than its own charge. The core condition is that the balance must be non-negative at the end of every operation prefix:

\[
B_t=\sum_{i=1}^{t}(\hat c_i-c_i)\ge0.
\]

This condition guarantees that the total actual cost of every prefix does not exceed the total amortized charge collected. Checking only the end-of-sequence balance is insufficient because a negative balance in the middle of the sequence represents borrowing credit from the future.

The potential method expresses the same principle using a non-negative function over every reachable state. The stack example shows that credit can be attached to individual elements; the dynamic array example shows that a shared account can pay a large copying cost when capacity increases. When designing a proof, one must clearly define actual cost, amortized charge, initial balance, and how credit is stored and consumed, and then prove the invariant for all valid operations.
