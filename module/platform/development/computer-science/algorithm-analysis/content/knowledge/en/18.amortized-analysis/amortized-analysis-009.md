# Accounting method and where prepaid credits are stored

Amortized analysis evaluates the total cost of a sequence of operations, even when an individual operation is occasionally very expensive. In the **accounting method**, we assign an amortized charge to each operation. This charge can be greater than the actual cost of the current operation; the surplus is kept as **credit** to pay for work arising in the future.

The core idea is to specify clearly where the credit is located and which operations are allowed to use it. Credit can be attached directly to an object, such as each element in a stack holding funds in advance for when it is popped; it can be attached to a state, such as each bit currently equal to 1 holding one credit to pay for when that bit flips back to 0; or it can be pooled into a shared account of the data structure.

A valid accounting analysis must ensure that the credit balance is non-negative after every prefix of the sequence of operations. Thanks to that, later expensive operations always have a valid prepaid reserve to pay with. This lesson builds that rule, proves it through a stack, a binary counter, and a dynamic array, and then shows how to choose where to store credit and common mistakes.

This lesson belongs to the **Amortized Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The focus here is proving a bound on total cost by charging part of the cost in advance and storing the prepaid amount at the exact place where it can be used.

## 1. Why do we need the accounting method?

An operation may be cheap in most cases but occasionally very expensive. For example:

- Pushing an element onto a stack usually takes only one step.
- Popping an element from a stack also takes one step.
- A multi-pop operation can remove many elements in a single call.
- Appending an element to a dynamic array usually only writes to one slot, but when the array is full it must allocate a new region and copy many elements.

If we only look at the worst-case cost of each individual operation, we might multiply a large bound by the number of calls and obtain a result that is far too loose. Amortized analysis examines the entire sequence of operations and exploits the pattern that expensive work usually occurs only after many cheap operations have created sufficient conditions or credit to pay for it.

The accounting method expresses this pattern like an income-and-expense ledger:

- Each operation is **charged** an amortized charge.
- The part of the charge used to pay the actual cost of the operation is paid immediately.
- The remaining part is **deposited** into a credit storage location.
- When a future operation incurs a cost, it can **withdraw** the accumulated credit.
- It is not allowed to withdraw more credit than is currently available.

Credit is not real money; it is a proof tool. Each credit represents one unit of work that has been prepaid in the cost model.

## 2. Actual cost, amortized charge, and credit balance

Consider a sequence of \(n\) operations:

\[
\sigma=(op_1,op_2,\ldots,op_n).
\]

Denote:

- \(c_i\): actual cost of operation \(op_i\).
- \(\hat c_i\): amortized charge collected for operation \(op_i\).
- \(B_i\): credit balance after completing the \(i\)-th operation.
- \(B_0\): initial credit balance.

The accounting rule is:

\[
B_i=B_{i-1}+\hat c_i-c_i.
\]

Interpretation:

- Collect \(\hat c_i\) credits from the current operation.
- Use \(c_i\) credits to pay for the actual work.
- Add the remainder to the balance; if the collected charge is lower than the actual cost, the shortfall must be withdrawn from the existing balance.

A valid accounting method must guarantee:

\[
\boxed{B_i\ge0\quad\text{for all }i=0,1,\ldots,n.}
\]

This condition must hold after **every prefix** of the sequence of operations, not only at the end of the sequence. If the balance is negative in the middle of the sequence, we have spent an amount not yet collected in advance; the accounting explanation is invalid, even if subsequent operations collect enough extra credit for the final balance to be positive.

### 2.1. Bounding total cost from the balance

Summing the balance formula over the entire sequence:

\[
B_n=B_0+\sum_{i=1}^{n}\hat c_i-\sum_{i=1}^{n}c_i.
\]

Rearranging:

\[
\sum_{i=1}^{n}c_i
=
\sum_{i=1}^{n}\hat c_i+B_0-B_n.
\]

Since \(B_n\ge0\), it follows that:

\[
\boxed{
\sum_{i=1}^{n}c_i
\le
B_0+\sum_{i=1}^{n}\hat c_i.
}
\]

If the data structure starts in an empty state with no initial credit, \(B_0=0\), we have:

\[
\boxed{
\text{Total actual cost}
\le
\text{Total amortized charge}.
}
\]

This is the main result of the accounting method. If each operation is charged at most \(K\) units, then:

\[
\sum_{i=1}^{n}c_i\le Kn+B_0,
\]

and with \(B_0=0\), the total cost is \(O(n)\).

### 2.2. An operation can be charged more or less than its actual cost

The amortized charge does not have to equal the actual cost of that operation itself.

- If \(\hat c_i>c_i\), the operation deposits the surplus into the reserve.
- If \(\hat c_i=c_i\), the operation pays its exact own cost.
- If \(\hat c_i<c_i\), the operation withdraws the shortfall from the existing reserve.

For example, an operation has actual cost 8 but is only charged an amortized charge of 2. This is still valid if before the operation there are at least 6 credits and after payment the balance is non-negative.

It is not necessary for every operation to have an amortized charge greater than its actual cost. What is required is that **the entire ledger always has enough credit**.

## 3. Where must credit be stored?

An accounting analysis needs to state clearly where credit is stored. There are three common ways.

### 3.1. Attaching credit to objects

Each object in the data structure carries its own amount of credit. When an object is created, the operation that creates it can deposit credit onto that object itself. When the object is deleted or transformed, the credit is used to pay the corresponding cost.

For example:

- Each element in a stack holds one credit to pay for its future pop.
- Each bit currently equal to 1 in a binary counter holds one credit to pay for when that bit flips from 1 back to 0.

This approach is easy to verify because where the money is stored is tied to the object that will cause the future cost.

### 3.2. Storing in a shared account

Credit can be pooled into a shared reserve of the data structure. Each operation updates the account balance; an expensive operation withdraws from the reserve when needed.

This approach is suitable when future work is not naturally tied to a single object, or when multiple operations jointly contribute toward an expansion/allocation.

When using a shared account, one must clearly define:

- Which data structure the account belongs to.
- The initial balance.
- How much each operation deposits.
- Which operations are allowed to withdraw and how much they withdraw.
- Why the balance is non-negative after each operation.

### 3.3. Attaching credit to states or positions

Sometimes credit is attached to a specific state instead of a separate object. For example, each 1-bit of a counter holds one credit; each element currently located in a data region can carry part of the future copying cost.

This storage method is useful when a state transition clearly determines who will pay for the upcoming work.

### 3.4. Principles for choosing a storage location

Credit should be placed where it can directly explain the future cost:

| Credit storage location | Suitable when | Example |
|---|---|---|
| On each object | Each object will cause a piece of work when deleted or modified | Stack element |
| On each bit/state | Each state has one expensive transition in the future | 1-bit of a counter |
| Shared account | A future operation requires aggregate work over many objects | Copying when a dynamic array expands |
| On a group of objects | A group is processed or moved together | Batch of elements in a buffer |

One must not vaguely write that "enough credit has been accumulated" without indicating where the credit resides and under what condition it is allowed to be used.

## 4. Example 1: Stack with Push, Pop, and multi-pop operation

Consider an initially empty stack supporting three operations:

- **Push(x):** add an element.
- **Pop():** remove an element at the top if the stack is not empty.
- **MultiPop(k):** remove up to \(k\) elements at the top, stopping when the stack is empty.

Assume each push or pop of one element has actual cost 1. A MultiPop operation that removes \(t\) elements has actual cost \(t\), with:

\[
0\le t\le k.
\]

### 4.1. Charging and credit-storage rules

Choose amortized charges:

| Operation | Actual cost | Amortized charge | Credit change |
|---|---:|---:|---|
| Push | 1 | 2 | Deposit 1 credit onto the new element |
| Pop removing one element | 1 | 0 | Use 1 credit attached to the element |
| MultiPop removing \(t\) elements | \(t\) | 0 | Use \(t\) credits, one credit per element |
| Pop on an empty stack | 0 | 0 | Unchanged |

On Push(x):

1. Charge 2 units.
2. Use 1 unit to pay the cost of pushing the element.
3. Deposit the remaining 1 unit onto the new element itself.

On Pop():

1. The element being removed already carries 1 credit.
2. Use that credit to pay the cost of popping the element.
3. No additional amortized charge needs to be collected.

When MultiPop(k) removes \(t\) elements, each removed element carries its own credit. The total of \(t\) credits pays for the \(t\) removals.

### 4.2. Why is the balance non-negative?

Every element currently in the stack was created by a Push operation. That Push operation deposited exactly 1 credit onto that element.

An element can be removed at most once. When it is removed, its own credit is used to pay the pop cost. After the element leaves the stack, there are no other pops that need to be paid for that element.

Therefore:

- An element currently in the stack has exactly one credit reserved for its future removal.
- An element that has been removed has already used its credit.
- No operation uses another element's credit or uses the same credit twice.

The balance is always non-negative.

### 4.3. Bound on total cost

Each Push operation is charged 2 units; Pop and MultiPop are charged 0. If there are \(p\) push operations, the total amortized charge is:

\[
\sum_i\hat c_i=2p.
\]

By the accounting result:

\[
\boxed{
\text{Total actual cost}\le2p.
}
\]

Since \(p\le n\), where \(n\) is the total number of operations, we have:

\[
T(n)=O(n).
\]

A single MultiPop can take \(O(k)\), but the total cost of a sequence of \(n\) operations is still \(O(n)\). Multiple MultiPop calls cannot all remove the same element; each element is pushed once and popped at most once.

### 4.4. Concrete balance example

Start with an empty stack and balance 0.

| Operation | Actual cost | Charge collected | Credit action | Balance after operation |
|---|---:|---:|---|---:|
| Push(A) | 1 | 2 | Deposit 1 onto A | 1 |
| Push(B) | 1 | 2 | Deposit 1 onto B | 2 |
| Push(C) | 1 | 2 | Deposit 1 onto C | 3 |
| Pop() | 1 | 0 | Use credit of C | 2 |
| MultiPop(2) | 2 | 0 | Use credits of B and A | 0 |

The total actual cost is \(1+1+1+1+2=6\). The total amortized charge is \(2+2+2=6\). The final balance is 0.

This example shows that amortized charges are collected at operations that create elements and held on those elements to pay for deletion operations later.

## 5. Example 2: Binary counter and credit on 1-bits

Consider a binary counter starting in the all-0 state. An Increment operation increases the counter's value by 1.

The actual cost of the operation is the number of flipped bits. One increment may flip only one bit, but it may also flip many consecutive bits.

Example:

~~~text
0111 -> 1000
~~~

In this example, all four bits change. If we only use the worst-case bound \(O(b)\) per increment for a \(b\)-bit counter, we might evaluate the total of \(n\) increments as \(O(nb)\). The accounting method shows that the total number of flips is only \(O(n)\).

### 5.1. Credit-storage rule

Assign one credit to each bit currently equal to 1.

When performing Increment:

1. The trailing consecutive 1-bits are flipped back to 0. Each such bit uses the credit attached to it to pay the flip cost.
2. The first 0-bit immediately to the left of the run of 1-bits is flipped to 1.
3. Deposit one new credit onto the bit that just changed to 1.

Suppose there are \(t\) consecutive trailing 1-bits. A typical increment flips:

- \(t\) bits from 1 to 0.
- 1 bit from 0 to 1.

The actual cost is:

\[
c=t+1.
\]

The chosen amortized charge is:

\[
\hat c=2.
\]

### 5.2. Checking the credit ledger

Before the operation, the \(t\) bits about to change from 1 back to 0 hold \(t\) credits. We use them to pay for the \(t\) flips.

The bit that newly changes from 0 to 1 receives one new credit. Therefore, the balance changes by:

\[
\Delta B=1-t.
\]

By the accounting formula:

\[
\hat c=c+\Delta B
=(t+1)+(1-t)=2.
\]

Thus, charging 2 units for each increment is sufficient to pay for both the current cost and the change in credit balance.

### 5.3. Why does no bit have its credit used twice?

A bit receives credit when it transitions from 0 to 1. That credit stays on the bit for as long as the bit holds the value 1.

When the bit transitions from 1 back to 0, the credit is used to pay for exactly one flip. Afterward, the bit has no credit left. If another increment causes the bit to transition from 0 to 1, the bit receives a new credit.

Therefore, each credit pays for at most one transition from 1 to 0.

The analysis assumes the counter grows within a representation domain that allows extending with additional bits when needed, or that the operation sequence stops before overflowing a fixed-width counter. As a result, every increment has a 0-bit to turn into 1 and receive a new credit.

### 5.4. Bound on total cost

Each increment is charged 2 units. For \(n\) increments:

\[
\sum_i\hat c_i=2n.
\]

The number of credits on the 1-bits is always non-negative, so:

\[
\boxed{
\text{Total number of bit flips}\le2n.
}
\]

The amortized cost per Increment is \(O(1)\), and the total cost of \(n\) increments is \(O(n)\), even though a single operation can flip \(O(\log n)\) bits.

## 6. Example 3: Dynamic array and a shared credit account

A dynamic array automatically increases its capacity when the number of elements reaches its current capacity. A common policy is to double the capacity.

Assume:

- The current capacity is \(m\).
- The number of stored elements is \(n\).
- Appending an element without needing expansion has actual cost 1.
- When the array is full, allocate a new array of capacity \(2m\), copy the \(m\) old elements, and write the new element; the actual cost is \(m+1\).

An append that triggers expansion costs \(O(m)\), but the expansions are spaced exponentially far apart.

### 6.1. Storing credit in a shared account

In this example, credit is kept in a shared account of the array. We charge 3 units for each append operation.

Set the account balance to:

\[
B=2n-m+1,
\]

where \(n\) is the number of elements and \(m\) is the capacity. Initially choose capacity \(m=1\) and number of elements \(n=0\), so:

\[
B=2(0)-1+1=0.
\]

Under the doubling policy, this balance is non-negative in every reachable state.

### 6.2. Appending an element without needing expansion

If the array is not yet full:

- Actual cost is 1.
- Collect amortized charge 3.
- The number of elements increases from \(n\) to \(n+1\), and capacity stays unchanged.

The new balance:

\[
B'=2(n+1)-m+1=B+2.
\]

The account pays 1 unit for the current write and keeps 2 additional credits. The balance increases by exactly 2.

### 6.3. Appending an element that causes the array to expand

If the array is full, \(n=m\). We allocate an array of capacity \(2m\), copy \(m\) elements, and write the new element.

Actual cost:

\[
c=m+1.
\]

Before expanding, the balance is:

\[
B_{\text{before}}=2m-m+1=m+1.
\]

After expanding and adding the element, the number of elements is \(m+1\) and the capacity is \(2m\). New balance:

\[
\begin{aligned}
B_{\text{after}}
&=2(m+1)-2m+1\\
&=3.
\end{aligned}
\]

The account has \(m+1\) credits before the operation. Use \(m\) credits to pay the copying cost, leaving 1. The amortized charge of 3 of the current operation pays 1 unit for the new write and deposits 2 units into the account. The final balance is \(1+2=3\), matching the formula.

### 6.4. Amortized bound of the append operation

For an operation without expansion:

\[
\hat c=1+(B'-B)=1+2=3.
\]

For an operation with expansion:

\[
\hat c
=(m+1)+(3-(m+1))
=3.
\]

Therefore, every append operation has amortized charge 3, regardless of whether expansion occurs:

\[
\boxed{\hat c_{\text{append}}=3=O(1).}
\]

With \(n\) appends, the total actual cost does not exceed \(3n\), so:

\[
T(n)=O(n).
\]

An append that causes expansion still costs \(O(m)\). The \(O(1)\) result is the amortized cost per operation over the entire sequence, not a claim that every single append runs in constant time.

### 6.5. What work is the shared account paying for?

The credit in the shared account is a prepayment for copying elements when the array becomes full. Non-expanding appends generate credit; an expansion withdraws credit to pay for the copying work.

This interpretation shows why the storage location of funds must be specified. The copying cost involves the entire data region, so a shared account of the array is a natural model.

## 7. Comparing the three examples on credit storage location

| Structure | Credit storage location | Future work prepaid | Amortized charge |
|---|---|---|---|
| Stack | On each element currently in the stack | Popping that element | Push 2, Pop/MultiPop 0 |
| Binary counter | On each bit currently equal to 1 | Flipping the bit from 1 back to 0 | Increment 2 |
| Dynamic array | Shared account of the array | Copying elements on expansion | Append 3 |

The three examples use the same accounting rule, but the credit storage locations differ because the future work differs.

- For the stack, each element is popped at most once, so credit should follow the element.
- For the counter, each 1-bit can be flipped back to 0 once before receiving new credit, so credit should follow the bit.
- For the dynamic array, one expansion copies the entire data region, so credit can be pooled in a shared account.

## 8. Procedure for constructing an accounting proof

When analyzing a new data structure, one can follow this procedure.

### Step 1: Choose the cost unit

Determine what actual cost is measured in:

- Number of comparisons.
- Number of element writes/reads.
- Number of moves or copies.
- Number of primitive operations.
- Another cost model specified by the problem.

All amortized charges and credits must use the same unit as the actual cost.

### Step 2: Identify the expensive future work

Find which operation can cause a large cost and determine the condition that triggers it.

Examples:

- An element being popped.
- A 1-bit being flipped back to 0.
- The array becoming full and needing copying.
- A group of elements being moved or freed.

### Step 3: Choose where to store credit

Ask which object or which state will bear that work. Attach credit to the corresponding object, state, or shared account.

### Step 4: Assign amortized charges to each operation

Choose \(\hat c_i\) so that cheap operations can collect a surplus to fund the later expensive operation.

It is not necessary to choose the smallest possible charge. A simple charge that is easy to prove and still yields a good asymptotic bound is usually more useful than a complicated rule.

### Step 5: Write deposit and withdrawal rules

For each operation type, state clearly:

- How much credit is charged.
- How much actual cost is paid.
- How much credit is deposited and where.
- Where credit is withdrawn from when needed.
- Which object or state holds the credit after the operation.

### Step 6: Prove the balance is non-negative

Prove this by one of the following ways:

- Every existing object holds enough credit for its future work.
- Every state has a well-defined amount of credit and each transition spends exactly that amount.
- A global balance formula is always non-negative.

If this cannot be proved for every prefix, the analysis is incomplete.

### Step 7: Sum the amortized charges

Compute the total charge:

\[
\sum_{i=1}^{n}\hat c_i.
\]

If each operation has charge at most \(K\), the total charge is at most \(Kn\). Combine with the non-negative balance to deduce the bound on total actual cost.

## 9. Distinguishing the accounting method from the aggregate method and the potential method

The three amortized analysis methods share the same goal but differ in presentation.

### 9.1. Aggregate method

The aggregate method directly counts the total number of times work can occur over the entire sequence. For example, in a stack, each element is pushed once and popped at most once, so the total number of pops does not exceed the total number of pushes.

This method does not need to assign specific credits to individual elements.

### 9.2. Accounting method

The accounting method assigns an amortized charge to each operation and specifies where credit is stored. Proving a non-negative balance explains why expensive operations can be paid for.

This is the right approach when wanting to answer the question: which operation prepaid for which work?

### 9.3. Potential method

The potential method uses a function \(\Phi(D)\) on the data structure state \(D\). This function represents the amount of latent work or accumulated credit.

If the state before the operation is \(D_{i-1}\) and after the operation is \(D_i\), the amortized cost is defined as:

\[
\hat c_i
=
c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

If \(\Phi(D_0)=0\) and \(\Phi(D_i)\ge0\) for every reachable state, the total actual cost does not exceed the total amortized cost.

The shared credit account in the accounting method can be viewed as an intuitive interpretation of potential. However, the accounting method typically emphasizes storage locations and credit usage rules; the potential method emphasizes a numerical function measuring the amount of credit of a state.

## 10. How should amortized charges be chosen?

There is no single formula for choosing charges. Start from the future work that needs to be paid for.

### 10.1. Prepaying exactly one unit

In a stack, each element needs at most one pop. Therefore, each push collects one extra unit to reserve for that pop.

### 10.2. Prepaying by number of state transitions

In a binary counter, each bit receives one credit when transitioning from 0 to 1. The credit is held until the 1-to-0 transition.

### 10.3. Prepaying into a fund for batched work

In a dynamic array, each append charges 3 units. The surpluses accumulate in the shared account and are used to copy many elements during an expansion.

### 10.4. Absolute optimal amortized charge is not required

If one rule charges 4 units instead of 3 but still proves an \(O(1)\) bound per operation, that rule is still valid. A higher charge gives a looser constant bound, but does not necessarily change the asymptotic order.

The goal is to find a simple charging scheme that guarantees a non-negative balance and yields the desired bound on total cost.

## 11. Common mistakes when using the accounting method

- **Checking only the final balance.** The balance must be non-negative after every prefix; credit cannot be borrowed from the future.
- **Not indicating where credit is stored.** One must specify whether credit resides on elements, bits, groups of objects, or a shared account.
- **Using the same credit twice.** One credit is allowed to pay for only one unit of work.
- **Letting credit become detached from the object that needs it.** If credit is attached to an element and the element is moved, one must specify that the credit moves with the element.
- **Deleting an object while forgetting the rule for handling its credit.** Remaining credit may be discarded, but it must not continue to be counted as available elsewhere unless a transfer has been defined.
- **Charging insufficiently for an expensive operation.** If the balance before the operation is not enough to cover the shortfall, the balance will become negative and the proof fails.
- **Confusing the amortized charge with the actual cost of a single operation.** An expensive operation can have a low charge because it uses previously accumulated credit.
- **Counting the number of calls instead of actual work.** An operation removing multiple elements has cost equal to the number of elements actually removed, not always 1.
- **Not specifying the initial state.** If the initial structure already contains elements or credit, \(B_0\) and initialization costs must be accounted for.
- **Ignoring cost units.** One cannot add credit measured in number of writes with cost measured in number of allocations without converting to the same model.
- **Claiming every operation takes constant time.** A constant amortized charge only guarantees a bound on the sequence total, not on the actual cost of each individual operation.
- **Confusing amortized analysis with probabilistic expectation.** Amortized analysis requires no probability distribution over the operation sequence; it proves a bound for every valid sequence under the model.

## 12. When credit is carried along or transferred

Some data structures change the position or identity of objects. In such cases, the credit-storage rule must keep up with the structure.

For example:

- If an element holding credit is moved from one array region to a new region, the credit can move with the element if it still pays for the element's future work.
- If a tree node is replaced by another node, one cannot automatically transfer the old node's credit to the new node if their future work differs.
- If a group of objects is merged, their credits can be summed into the group account, provided there is no double-counting.

The safe rule is: credit can move when the proof clearly shows that the right to use the credit and the prepaid work are still preserved. Otherwise, treat the old credit as discarded and collect a new charge according to the defined rule.

## 13. Handling the initial state

Analysis is usually most convenient when the structure starts empty and the credit balance is 0. However, not every problem has such an initial state.

If the structure starts with \(q\) elements, it may be necessary to:

- Assign initial credit to each element.
- Record the initial balance \(B_0\).
- Count the cost to create the initial state if that cost is within the scope of the analysis.

The general formula remains:

\[
\sum_{i=1}^{n}c_i
\le
B_0+\sum_{i=1}^{n}\hat c_i.
\]

One must not ignore \(B_0\) if the solution uses credit that already existed before the sequence of operations being analyzed.

If the goal is to prove the cost of a sequence of operations starting from a pre-existing structure, state clearly whether the initialization cost and initial credit are included.

## 14. Self-check exercises

1. In the accounting method, what do \(c_i\) and \(\hat c_i\) represent?
2. According to what formula is the credit balance \(B_i\) updated?
3. Why must the balance be non-negative after every prefix of the operation sequence?
4. If an operation has actual cost 7 but is only charged an amortized charge of 3, what is the minimum credit needed before the operation so that the balance is non-negative?
5. In a stack, why should credit be attached to each individual element?
6. If MultiPop removes \(t\) elements, how much credit is needed to pay the removal cost?
7. In a binary counter, what is the credit storage location and which bit receives credit?
8. Why does each 1-bit only need to hold one credit for its transition back to 0?
9. In a doubling dynamic array, why can a shared account be used?
10. With an amortized charge of 3 for each append, what is the upper bound on the total cost of \(n\) appends?
11. How does the accounting method differ from the aggregate method?
12. What is the relationship between the credit balance and the potential function?
13. If the structure starts with credit balance \(B_0>0\), how does the bound formula for total cost change?
14. Why does a constant amortized charge not mean every actual operation runs in constant time?

**Suggested answers**

1. \(c_i\) is the actual cost; \(\hat c_i\) is the amortized charge collected for the operation.
2. \(B_i=B_{i-1}+\hat c_i-c_i\).
3. Because all work performed must be paid for using credit collected in advance; borrowing from future operations is not allowed.
4. At least 4 credits are needed before the operation; after collecting 3 and paying 7, the balance is non-negative.
5. Each element is popped at most once; the credit attached to the element pays its exact pop cost.
6. \(t\) credits, with each removed element using one credit.
7. Each bit currently equal to 1 holds one credit; the bit newly transitioning from 0 to 1 receives credit.
8. Credit is used precisely when the bit transitions from 1 to 0; afterward the bit has no credit until it transitions to 1 again.
9. The expansion cost copies the entire array region, so prepayments can be pooled and withdrawn at the whole-structure level.
10. At most \(3n\), under the stated cost model and an initial state with balance 0.
11. The aggregate method directly counts total work; the accounting method assigns per-operation charges and specifies where credit is stored.
12. The credit balance can be represented by a potential function of the state; the change in potential is precisely the extra charge collected or the amount withdrawn beyond the actual cost.
13. \(\sum c_i\le B_0+\sum\hat c_i\).
14. An expensive operation can use credit accumulated from many previous operations; the constant bound applies to the amortized charge and the sequence total.

## 15. Summary

The accounting method assigns an amortized charge to each operation. The unused portion of the charge is kept as credit to pay for future work. If the balance after every prefix is always non-negative, we have:

\[
\sum_{i=1}^{n}c_i
\le
B_0+\sum_{i=1}^{n}\hat c_i.
\]

Always specify where the credit resides: on stack elements, on 1-bits of a counter, or in the shared account of a dynamic array. Each credit may be used only once and must pay for the exact intended work. When every operation is charged a constant amortized charge, the total cost of the sequence of operations is linear, even though some individual operations can be very expensive.
