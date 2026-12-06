# Stack with multipop and element lifetime counting

In a stack, the push operation adds an element to the top, while pop takes an element out from the top. These two operations usually have \(O(1)\) cost. An extended operation is multipop(k), which removes at most \(k\) elements from the stack. If the stack currently has many elements, a single multipop can take time linear in the number of removed elements. Therefore, the worst-case bound of an individual operation can be \(O(n)\).

However, an \(O(n)\)-cost multipop cannot be performed arbitrarily repeatedly without push operations creating more elements. Each element pushed onto the stack can only be taken out once in that lifetime. Counting the number of times an element is created, exists, and is removed shows that the total cost of a sequence of \(m\) operations is \(O(m)\), if the stack is initially empty. This is a classic example of amortized analysis: one operation can be expensive, but the total cost of the whole sequence is linearly bounded.

This lesson belongs to the **Amortized Analysis** chapter of the module on analyzing the correctness, time, and memory of algorithms. The module combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; at the same time it considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After the lesson, learners can:

- Model push, pop, and multipop together with their actual costs.
- Explain why the worst-case bound of multipop does not represent the per-operation cost across the whole sequence.
- Prove the total cost by the aggregate method through element lifetimes.
- Use the accounting method to assign credits to each element.
- Use the potential method with potential equal to the stack size.
- Distinguish amortized analysis from probabilistic average-case analysis.
- Extend the argument when the stack has initial elements or uses a dynamic array.

## 1. Stack and its operations

A stack is a data structure following the Last In, First Out (LIFO) principle. The most recently added element will be the first element taken out.

Basic operations:

- **push(x):** add element \(x\) to the top of the stack.
- **pop():** take and remove the element at the top.
- **top():** read the element at the top without removing it.
- **multipop(k):** take and remove at most \(k\) elements at the top.

Suppose each time reading, writing, or removing an element has constant cost. Then:

| Operation | Number of removed elements | Actual cost |
|---|---:|---:|
| push | 0 | \(\Theta(1)\) |
| pop when non-empty | 1 | \(\Theta(1)\) |
| pop when empty | 0 | \(\Theta(1)\) if returning an error or empty state |
| multipop(k) | \(t=\min(k,s)\) | \(\Theta(1+t)\) |
| top | 0 | \(\Theta(1)\) |

In the table, \(s\) is the number of elements currently present before the operation. We use \(1+t\) for multipop to account for the cost of calling and checking the termination condition, even when no element is taken out.

## 2. Pseudocode for multipop

A simple implementation:

~~~text
MULTIPOP(S, k):
    count = 0
    while count < k and S is not empty:
        POP(S)
        count = count + 1
    return count
~~~

If before the operation there are \(s\) elements, the number of loop iterations is:

\[
t=\min(k,s)
\]

Each iteration removes one element, so:

\[
T_{\text{multipop}}(s,k)=\Theta(1+\min(k,s))
\]

If \(k\) is greater than or equal to the stack size, the operation empties the stack and takes \(\Theta(s)\). Because \(s\) can equal \(n\), the worst-case bound of a single multipop is \(O(n)\).

### 2.1. Why can we not always take k elements?

Multipop only takes at most \(k\) elements. If the stack only has 3 elements and multipop(100) is called, the algorithm only removes 3 elements and stops. It cannot perform 100 successful pops.

Therefore, the cost must be computed according to the number of elements actually removed, not just the parameter \(k\):

\[
t=\min(k,s)
\]

This condition is very important when proving the total cost of a sequence of operations.

## 3. Worst-case analysis of each individual operation

Suppose the stack can hold at most \(n\) elements. Then:

- push takes \(O(1)\).
- pop takes \(O(1)\).
- multipop can take \(O(n)\).

If there are \(m\) operations and we merely multiply the number of operations by the largest worst-case bound \(O(n)\), we obtain a coarse bound:

\[
O(mn)
\]

This bound is valid but can be very loose. It assumes every operation can remove \(n\) elements, whereas each removal makes the stack smaller. For a subsequent multipop to remove many elements, the program must push more elements beforehand.

We need to analyze the relationship between operations across the entire sequence, instead of treating each operation as an independent case.

## 4. Aggregate method: counting element lifetimes

Consider a sequence of \(m\) operations on an initially empty stack. Let:

- \(P\): number of push operations.
- \(Q\): number of regular pop operations that successfully remove an element.
- \(Q_0\): number of pop operations called when the stack is empty.
- \(R\): total number of elements removed by all multipop operations.
- \(M\): number of multipop calls.

Each element is placed into the stack by a push operation. After being removed, that element is no longer in the stack and cannot be popped or multipopped a second time. If the same value is pushed again later, that is a new entry of an element into a stack lifetime.

Because the stack is initially empty:

\[
Q+R\leq P
\]

Each push creates at most one successful removal in the future. An element may still remain on the stack when the sequence ends, so the inequality can be strict.

Suppose:

- Each push has cost not exceeding constant \(c_p\).
- Each successful pop has cost not exceeding \(c_r\).
- Each pop call on an empty stack has cost not exceeding \(c_e\).
- Each element removed by multipop has cost not exceeding \(c_m\).
- Each multipop call has an additional constant check cost \(c_0\).

The total cost is bounded by:

\[
T\leq c_pP+c_rQ+c_eQ_0+c_mR+c_0M
\]

Substituting \(Q+R\leq P\):

\[
T\leq c_pP+\max(c_r,c_m)(Q+R)+c_eQ_0+c_0M
\]

\[
T=O(P+Q_0+M)
\]

Since \(P,Q_0,M\leq m\):

\[
\boxed{T(m)=O(m)}
\]

If every push, pop, or multipop operation has at least a constant call cost and there are \(m\) operations, the total cost also has a lower bound \(\Omega(m)\). Therefore, with an initially empty stack and the cost model stated above:

\[
\boxed{T(m)=\Theta(m)}
\]

This is a conclusion for the entire sequence of operations. It does not say each individual multipop is \(O(1)\).

### 4.1. If the stack initially already has elements

Suppose before the operation sequence there are already \(n_0\) elements. These elements can also be removed once. Then:

\[
Q+R\leq n_0+P
\]

It follows that:

\[
T(m)=O(m+n_0)
\]

The \(n_0\) part reflects the work of removing elements that already existed before starting the sequence being analyzed. If the cost of building the initial stack is also counted, that building cost must be added separately.

## 5. Lifetime counting example

Consider the sequence of operations:

~~~text
push(A)
push(B)
push(C)
multipop(2)
push(D)
pop()
~~~

Stack state:

| Step | Operation | State after operation | Number of removed elements |
|---:|---|---|---:|
| 1 | push(A) | A | 0 |
| 2 | push(B) | A, B | 0 |
| 3 | push(C) | A, B, C | 0 |
| 4 | multipop(2) | A | 2 |
| 5 | push(D) | A, D | 0 |
| 6 | pop() | A | 1 |

There are 4 pushes, 1 multipop, and 1 pop. The total number of removed elements is 3:

\[
Q+R=1+2=3\leq4=P
\]

Element A still remains in the stack at the end of the sequence. B, C, and D are each removed only once. Multipop took time to remove two elements, but did not create work that could be repeated on the same elements already removed.

## 6. Why can the worst-case bound not repeat arbitrarily?

A multipop can take all \(n\) elements and cost \(\Theta(n)\). But after that operation, the stack is empty. To have another multipop costing \(\Theta(n)\), the sequence must perform about \(n\) pushes to refill elements.

For example:

~~~text
repeat r times:
    push n elements
    multipop(n)
~~~

Each round consists of \(n\) pushes and one multipop removing \(n\) elements. The round cost is \(\Theta(n)\), but the number of operations is also \(n+1\). Over \(r\) rounds:

\[
T=\Theta(rn),\qquad m=r(n+1)
\]

Therefore:

\[
T=\Theta(m)
\]

There is no contradiction between a multipop costing linear time in the stack size and the total cost of the operation sequence being linear in the number of operations.

## 7. Accounting method: storing credit on each element

The accounting method assigns an amortized fee to each operation. The amortized fee can be larger or smaller than the actual cost of the operation. The unused portion is kept as credit to pay for future work.

We choose the accounting scheme:

- Each push is charged an amortized fee of 2 units.
- One unit pays for the actual cost of the push.
- The remaining one unit is stored on the newly pushed element.
- When pop or multipop removes an element, use the credit attached to that element to pay the removal cost.
- Each multipop call also has a constant check cost; this amount can be charged directly to the call.

Every element in the stack always carries one unused credit. When the element is removed, the credit is used exactly once. Because an element cannot be removed a second time in the same lifetime, the total credit is never negative.

With \(P\) pushes, \(M\) multipops, and \(Q_0\) pops on an empty stack, the total amortized fee does not exceed:

\[
2P+M+Q_0
\]

Since all of these counts do not exceed \(m\):

\[
T(m)=O(m)
\]

### 7.1. Intuition about credit

A push operation prepays part of the cost of its future removal. When multipop removes many elements, it does not need to collect a large new fee for each element; each element already has its own credit.

Credit is a proof tool, not a requirement that the program store an actual monetary balance. What must be ensured is that the total fees collected are always sufficient to pay the total actual cost.

## 8. Potential method

The potential method assigns to the data structure a non-negative value, called potential. The potential represents the amount of potential work already accumulated that can be used to pay for future operations.

For a stack, the natural choice is the current size:

\[
\Phi(D)=|D|
\]

Where \(D\) is the stack state. The potential is always non-negative:

\[
\Phi(D)\geq0
\]

Let:

- \(c_i\): actual cost of the \(i\)-th operation.
- \(\Phi_i\): potential after the \(i\)-th operation.
- \(\Phi_{i-1}\): potential before the \(i\)-th operation.

Amortized cost of the operation:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

If the operation makes the stack larger, the potential increases and the amortized cost is higher than the actual cost. If the operation makes the stack smaller, the potential decreases and can offset the actual cost.

### 8.1. Push

Suppose push has actual cost \(c_i=1\). The stack size increases by one:

\[
\Delta\Phi=+1
\]

Therefore:

\[
\hat c_{\text{push}}=1+1=2
\]

The amortized cost is constant.

### 8.2. Pop

When the stack is non-empty, pop has actual cost \(c_i=1\) and decreases the size by one:

\[
\Delta\Phi=-1
\]

Therefore:

\[
\hat c_{\text{pop}}=1-1=0
\]

If pop on an empty stack only checks and returns the empty state, the potential does not change and the amortized cost equals the constant check cost.

### 8.3. Multipop

Suppose multipop removes \(t\) elements, with:

\[
t=\min(k,|D|)
\]

The actual cost consists of the constant call and check cost plus the cost of removing each element:

\[
c_{\text{multipop}}=1+t
\]

The potential decreases by exactly \(t\):

\[
\Delta\Phi=-t
\]

Therefore:

\[
\hat c_{\text{multipop}}
=(1+t)-t=1
\]

The amortized cost of multipop is constant, regardless of whether it takes 0, 1, or many elements. The cost of removing \(t\) elements is offset by the amount of potential accumulated when those elements were pushed in.

### 8.4. Total cost of the sequence

Summing the amortized costs of \(m\) operations:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0
\]

Rearranging:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m
\]

Since \(\Phi_m\geq0\):

\[
\sum_{i=1}^{m}c_i
\leq\sum_{i=1}^{m}\hat c_i+\Phi_0
\]

If the stack is initially empty then \(\Phi_0=0\). Each operation has amortized cost at most a constant, so:

\[
\boxed{\sum_{i=1}^{m}c_i=O(m)}
\]

If the stack initially has \(n_0\) elements, \(\Phi_0=n_0\), and the bound becomes \(O(m+n_0)\).

## 9. Three perspectives on the same proof

| Method | How it counts | What keeps the total cost bounded |
|---|---|---|
| Aggregate | Counts the number of pushes and removed elements | Each element is removed at most once |
| Accounting | Collects fees in advance and keeps credit on elements | An element's credit pays for its removal |
| Potential | Uses stack size as potential | Push accumulates potential, multipop releases potential |

The three methods give the same conclusion \(O(m)\), but emphasize different aspects. The aggregate method is usually shortest for lifetime counting problems. The accounting method clarifies how future costs are allocated. The potential method gives a general formula to compute the amortized cost of each operation.

## 10. Amortized is not probabilistic average-case

Amortized analysis and average-case analysis can both conclude that the cost per operation in a sequence is small. But the basis of the two conclusions is different.

**Probabilistic average-case analysis** requires a probability distribution over inputs or states. We compute the expectation:

\[
\mathbb{E}[T]
\]

The result depends on the chosen probability model.

**Amortized analysis** does not need a random input assumption. We prove that for every valid sequence of operations of length \(m\), the total cost is bounded:

\[
T_{\text{sequence}}=O(m)
\]

The operation sequence can be chosen by an adversary, as long as it obeys the rules of the data structure. Multipop can always empty the entire stack, but to do that many times, the sequence must have enough pushes to recreate elements.

Therefore, an amortized bound is a guarantee for every valid operation sequence, not an average result based on assuming users usually call multipop with small parameters.

## 11. Worst-case cost, amortized cost, and sequence cost

For multipop on a stack with at most \(n\) elements:

| Quantity | Bound |
|---|---|
| One push | \(O(1)\) |
| One pop | \(O(1)\) |
| One individual multipop | \(O(n)\) |
| Total of \(m\) operations, initially empty stack | \(O(m)\) |
| Amortized cost per operation | \(O(1)\) |

One should not replace the bound of a single operation with the amortized bound when the application requires a maximum latency bound for each individual call. A multipop can still pause the program for time proportional to the number of elements removed.

If every operation is required to finish in constant time, a different API can be designed, such as limiting the number of elements taken in each call, splitting multipop into small steps, or processing background work. Then the semantics and total number of calls change, so it must be re-analyzed.

## 12. Element lifetime and applicability conditions

The proof relies on the following conditions:

1. Elements only enter the stack through the push operation.
2. A removal takes the top element and removes it from the stack.
3. An element already removed cannot be removed again unless it has been pushed back.
4. Each push and each removal of one element has constant cost.
5. Multipop does not remove more than the number of elements currently present.

If an operation can copy, move, or re-insert multiple elements in one step, the cost and new lifetimes must be accounted for. If destroying an element triggers expensive side work, such as freeing a large substructure, the removal cost is no longer constant and must be analyzed separately.

An element can have the same value multiple times in the stack. What is counted is each specific push, not the logical value. Two pushes of value A create two independent occurrences and each can be removed once.

## 13. Stack implemented with a dynamic array

In practice, a stack is often implemented with a dynamic array. Push may need to expand the array when full; one expansion copies \(O(n)\) elements. If push is analyzed only by worst-case bound, one push can be seen to take linear time.

With an exponential capacity growth strategy, the total expansion cost over \(P\) pushes is \(O(P)\), so the amortized push cost is \(O(1)\). This is a separate amortized proof for the capacity growth mechanism.

If combined with multipop, both sources of cost must be counted:

- The cost of removing each element in multipop.
- The cost of copying when the array expands or shrinks.

One should not use the stack-size potential \(\Phi=|S|\) alone to prove the dynamic array expansion cost. That potential pays for element removal, but does not necessarily accumulate enough credit to pay for copying the entire array upon capacity growth. A different potential function or accounting analysis for capacity and stored element count is needed.

If the dynamic array also shrinks automatically after multipop reduces the element count, choosing the shrink threshold must avoid repeatedly growing and shrinking capacity around the same threshold. A policy with a gap between the growth threshold and the shrink threshold (hysteresis) is commonly used to prove constant amortized reallocation cost.

## 14. Variant: bounded multipop

An API can limit each call to take at most \(K\) elements, where \(K\) is a constant:

\[
t=\min(K,|S|)
\]

Then an individual operation has cost \(O(K)=O(1)\). However, if \(K\) is an input parameter and not bounded by a constant, the bound still depends on \(K\).

This limit can be useful in interactive systems or time-sliced processing, where the latency of a single call must be bounded. Amortized analysis is still helpful to bound total work across many calls, though now the worst-case bound of each operation is also bounded by \(K\).

## 15. Example of computing cost with potential

Consider the sequence:

~~~text
push(A)
push(B)
push(C)
multipop(2)
push(D)
pop()
~~~

Choose \(\Phi=|S|\), actual cost of push and pop is 1, and cost of multipop taking \(t\) elements is \(1+t\).

| Operation | Size before | Size after | Actual cost \(c_i\) | \(\Delta\Phi\) | Amortized cost \(\hat c_i\) |
|---|---:|---:|---:|---:|---:|
| push(A) | 0 | 1 | 1 | +1 | 2 |
| push(B) | 1 | 2 | 1 | +1 | 2 |
| push(C) | 2 | 3 | 1 | +1 | 2 |
| multipop(2) | 3 | 1 | 3 | -2 | 1 |
| push(D) | 1 | 2 | 1 | +1 | 2 |
| pop() | 2 | 1 | 1 | -1 | 0 |

Total actual cost:

\[
1+1+1+3+1+1=8
\]

Total amortized cost:

\[
2+2+2+1+2+0=9
\]

Initial potential is 0, final potential is 1. By the identity:

\[
\sum c_i=\sum\hat c_i+\Phi_0-\Phi_m=9+0-1=8
\]

Total actual cost equals 8, not exceeding total amortized cost. Part of the cost was already accounted for before the elements were removed.

## 16. Extension to queues or structures with element lifetimes

The lifetime counting idea does not apply only to stacks:

- In a queue, each element is enqueued once and dequeued at most once.
- In a double-ended queue, each insertion creates an element that can be removed from one end.
- In graph traversal algorithms, a vertex is marked to avoid putting it into the queue multiple times.
- In an event buffer, each event is created, processed, and removed according to a defined lifetime.

When one can prove each object undergoes only a constant-bounded number of expensive operations, the total cost of the sequence can be bounded by the number of created objects plus the number of basic operations.

However, not every structure has the rule "each element is deleted at most once." An element may be moved or updated many times. Then another quantity must be found to measure accumulated work, such as the number of state changes, tree height, unused capacity, or number of stored entries.

## 17. How to construct an amortized proof for multi-element operations

When encountering an operation that can process multiple elements, follow this procedure:

1. Write the actual cost in terms of the number of processed elements, e.g. \(c_i=1+t_i\).
2. Identify the condition determining the number of elements that can be processed next time.
3. Choose the counted unit: element, node, edge, credit, or capacity.
4. Find a bound on how many times each unit can incur the expensive cost.
5. Sum the total cost across the operation sequence.
6. If using the accounting method, prove that credit is non-negative.
7. If using the potential method, choose a non-negative function and compute \(\Delta\Phi\) for each operation type.
8. Distinguish the total-sequence bound from the worst-case bound of a single operation.
9. Check assumptions about the initial state and the cost of processing one element.
10. If the structure performs allocation or reallocation, analyze that cost source separately.

With multipop, the natural unit is each push: each push creates an element that can be removed at most once. This is why the aggregate method is very concise for this problem.

## 18. Common mistakes

- **Multiplying the number of operations by the worst-case bound of multipop.** The \(O(mn)\) bound ignores that each element removal makes the stack smaller.
- **Using the parameter \(k\) instead of the number of elements actually taken.** The cost depends on \(t=\min(k,|S|)\).
- **Forgetting initial elements.** If the stack is non-empty at the start, the total number of elements that can be removed also depends on the initial size.
- **Assuming a value is pushed only once.** What matters is that each specific push creates an occurrence with its own lifetime.
- **Confusing the amortized bound with the per-operation worst-case bound.** A single multipop can still take \(O(n)\).
- **Calling amortized probabilistic average-case.** An amortized proof needs no probability distribution over the operation sequence.
- **Choosing an unsuitable potential.** Stack size pays for element removal costs, but does not automatically pay for all array reallocation costs.
- **Ignoring the check cost when the stack is empty.** Each call can still take constant time even if no element is removed.
- **Assuming element destruction is always constant.** If destroying an object triggers side work, that cost must be added.
- **Omitting the initial state.** The \(O(m)\) bound requires an empty stack or else \(O(n_0)\) must be added.

## 19. Practice exercises

**Exercise 1.** A sequence has \(m\) operations on an initially empty stack. There are \(P\) pushes and a total of \(R\) elements removed by all pops and multipops. Prove that \(R\leq P\).

**Solution hint:** Every removed element must have been created by an earlier push. One push creates only one occurrence in the stack, and that occurrence can only be removed once. Matching each removal with the push that created the corresponding element gives a one-to-one mapping into the set of pushes; therefore \(R\leq P\).

**Exercise 2.** If the stack initially has \(n_0\) elements, how does the total cost bound of \(m\) push, pop, and multipop operations change?

**Solution hint:** The total number of removed elements does not exceed \(n_0+P\), because each element initially present or pushed during the sequence is removed only once. Adding the call cost of at most \(m\) operations, the total is \(O(m+n_0)\).

**Exercise 3.** Use the potential \(\Phi(S)=|S|\) to compute the amortized cost of multipop taking \(t\) elements, if the actual cost is \(1+t\).

**Solution hint:** The potential decreases by \(t\), so \(\Delta\Phi=-t\). The amortized cost is \(\hat c=(1+t)-t=1=O(1)\).

**Exercise 4.** Why is the proof \(\Phi(S)=|S|\) not enough to conclude that push on a dynamic array always has amortized cost \(O(1)\)?

**Solution hint:** Push can fill the array and trigger allocating a larger region along with copying many elements. A potential equal only to stack size does not necessarily accumulate enough to pay the copying cost. Another potential function that considers capacity and used slots is needed, or a separate amortized analysis for the growth strategy.

## Conclusion

Multipop can take \(O(n)\) in a single call because it removes many elements, but each element can only be removed once after being pushed. Counting element lifetimes shows that the total number of removals does not exceed the number of pushes plus the initial stack size, so a sequence of \(m\) operations has total cost \(O(m+n_0)\). The accounting method stores credit on each element; the potential method uses stack size to explain how push accumulates and multipop consumes prepaid work. The amortized conclusion applies to the total over a valid sequence of operations, while the worst-case bound of an individual multipop can still be linear.
