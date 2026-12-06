# Queue implemented with two stacks and element moves

A queue follows the FIFO principle: the element added first will be taken out first. A stack follows LIFO: the element added last is taken out first. Although the two principles seem opposite, we can combine two stacks to implement a queue with correct FIFO behavior.

The implementation uses one stack to receive new elements and one stack to supply the oldest element. When the supply stack is empty, we transfer all elements from the receiving stack to the supply stack. A single transfer can take \(O(n)\) operations, but each element is transferred at most once during its entire lifetime. Therefore, the total cost of a sequence of m operations is \(O(m)\), corresponding to \(O(1)\) amortized cost per operation.

This lesson belongs to the **Amortized Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module analyzes correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also examines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson uses the two-stack queue to illustrate how to analyze the cost of an entire sequence of operations rather than only looking at the single most expensive operation.

## Learning objectives

After the lesson, you can:

- Distinguish the FIFO principle of a queue from the LIFO principle of a stack.
- Design a queue using two stacks and explain why the removal order remains correct.
- Write pseudocode for enqueue, dequeue, and peek.
- Distinguish the worst-case cost of one operation from the amortized cost of a sequence of operations.
- Prove that each element is moved between the two stacks at most once.
- Use the aggregate method, accounting method, and potential method to derive \(O(1)\) amortized cost.
- Identify the assumptions of the cost model and the impact of the underlying stack implementation.

## 1. Queue and stack have different orders

### FIFO queue

A queue supports two basic operations:

- **enqueue(x):** add x to the rear of the queue.
- **dequeue():** take and remove the element at the front of the queue.

If A, then B, then C are added, the removal order must be A, B, C.

~~~text
enqueue(A), enqueue(B), enqueue(C)

front                         rear
  |                             |
  v                             v
 [A] -> [B] -> [C]

dequeue() returns A
~~~

### LIFO stack

A stack supports:

- **push(x):** place x onto the top of the stack.
- **pop():** take and remove the element at the top of the stack.
- **top():** inspect the element at the top without removing it.

If A, then B, then C are pushed, the elements are popped in the order C, B, A.

~~~text
push(A), push(B), push(C)

       top
        |
        v
       [C]
       [B]
       [A]

pop() returns C
~~~

A single stack cannot directly provide the oldest element when newer elements sit on top. The two-stack implementation reverses the order once so that the oldest element becomes the top element of the second stack.

## 2. Two-stack structure

We use:

- **in:** receiving stack; every enqueue pushes new elements here.
- **out:** removal stack; dequeue takes the element at the top of this stack.

Important rules:

1. Enqueue always pushes into in.
2. Dequeue takes from out if out is non-empty.
3. Only when out is empty are all elements transferred from in to out.
4. If both stacks are empty, the queue is empty.

### Why transfer all elements?

Suppose A, B, C are enqueued in that order. Stack in has C at the top:

~~~text
in:
top -> C
       B
       A
~~~

Transfer one by one by popping in and pushing into out:

~~~text
Lần 1: pop C, push C vào out
Lần 2: pop B, push B vào out
Lần 3: pop A, push A vào out

out:
top -> A
       B
       C
~~~

The oldest element A is now at the top of out. Subsequent dequeues take A, B, C in turn without needing to transfer again.

## 3. Representation invariant and FIFO correctness

To prove the two-stack queue is correct, we need to determine the logical order of the stored elements.

Let:

- out be the sequence of elements read from top to bottom of stack out.
- in be the sequence of elements read from bottom to top of stack in.

The logical order of elements in the queue is always:

\[
Q = \operatorname{topToBottom}(out)
\;\Vert\;
\operatorname{bottomToTop}(in)
\]

The notation \(\Vert\) denotes concatenation of two sequences.

For example, if out has A at the top then B, and in has D at the bottom then E at the top, the logical queue is:

~~~text
out (top -> bottom): A, B
in  (bottom -> top): D, E

queue front -> rear: A, B, D, E
~~~

Elements in out are always older than elements in in. This happens because while out still has elements, new enqueues only add to in; the algorithm does not transfer new elements over ahead of older elements remaining in out.

### Preserving the invariant on enqueue

Enqueue(x) pushes x onto the top of in. The bottom-to-top sequence of in gains x at the end. Thus, the logical queue sequence also gains x at the end, matching the definition of enqueue.

### Preserving the invariant when transferring stacks

When out is empty, the entire current queue lies in in. The bottom-to-top sequence of in is in oldest-to-newest order. Popping each element from in and pushing it into out reverses that order, so the top-to-bottom sequence of out becomes the exact oldest-to-newest order.

After transferring, the logical queue does not change; only the storage location changes.

### Preserving the invariant on dequeue

If out is non-empty, the element at the top of out is the first element of the logical queue sequence. Popping it removes the exact oldest element.

If out is empty but in is non-empty, transfer all of in to out. By the argument above, the top of out is the oldest element. Popping the top also removes the exact front element.

Therefore, enqueue adds at the rear and dequeue takes from the front. The two-stack structure implements exact FIFO semantics.

## 4. Algorithm and pseudocode

### Enqueue

~~~text
enqueue(x):
    in.push(x)
~~~

Only one push operation into in is needed.

### Preparing elements for removal

~~~text
prepare_out():
    if out.is_empty():
        while not in.is_empty():
            out.push(in.pop())
~~~

The function only transfers elements when out is empty. If out still has elements, leave them unchanged so as not to invert the order between old and new elements.

### Dequeue

~~~text
dequeue():
    prepare_out()

    if out.is_empty():
        error "queue is empty"

    return out.pop()
~~~

If the queue is empty, the operation reports an error or returns a value indicating no element, depending on the program's interface.

### Peek

~~~text
peek():
    prepare_out()

    if out.is_empty():
        error "queue is empty"

    return out.top()
~~~

Peek also needs to prepare out when out is empty, but does not pop the element. After the first transfer, subsequent peeks can read the top of out directly.

## 5. Step-by-step execution example

Consider the operation sequence:

~~~text
enqueue(A)
enqueue(B)
enqueue(C)
dequeue()
enqueue(D)
enqueue(E)
dequeue()
dequeue()
dequeue()
dequeue()
~~~

We represent stacks in bottom-to-top order:

| Operation | in (bottom → top) | out (bottom → top) | Result |
| --- | --- | --- | --- |
| Initial | empty | empty | — |
| enqueue(A) | A | empty | — |
| enqueue(B) | A, B | empty | — |
| enqueue(C) | A, B, C | empty | — |
| dequeue() | empty | C, B | A |
| enqueue(D) | D | C, B | — |
| enqueue(E) | D, E | C, B | — |
| dequeue() | D, E | C | B |
| dequeue() | D, E | empty | C |
| dequeue() | empty | E | D |
| dequeue() | empty | empty | E |

On the first dequeue, the three elements A, B, C are transferred from in to out; A is removed immediately afterward. While out still holds B and C, D and E are only added to in. After out becomes empty, D and E are transferred to out.

The dequeue results are A, B, C, D, E, strictly FIFO.

## 6. Cost of a single operation and cost of the entire sequence

Suppose each stack push or pop takes one unit of time. Ignore the allocation cost of the underlying stacks to focus on the number of element operations.

### Worst-case cost of enqueue

Enqueue only pushes one element into in:

\[
T_{\mathrm{enqueue}}=O(1)
\]

In the model of a stack with \(O(1)\) push. If the stack is implemented with a dynamic array, a push can trigger a resize and take \(O(n)\) in the worst case; that resize cost is analyzed separately.

### Worst-case cost of dequeue

If out is non-empty, dequeue only pops one element, taking \(O(1)\).

If out is empty and in contains k elements, the algorithm performs:

- k pops from in.
- k pushes into out.
- One pop from out to return the result.

The number of stack operations is \(2k+1\), so:

\[
T_{\mathrm{dequeue,worst}}=O(k)=O(n)
\]

An individual dequeue can take time linear in the number of waiting elements.

### Why not conclude every dequeue is O(n)?

After transferring k elements to out, they reside there and are taken out one element at a time. Each subsequent dequeue only pops once until out is empty.

Transferring the same k elements cannot be repeated: each element has left in and will not return to in. Therefore, the large transfer cost happens at most once per element in its entire lifetime.

To analyze accurately, we must examine a sequence of operations instead of multiplying the \(O(n)\) worst-case bound of dequeue by the number of dequeues.

## 7. Aggregate method: counting how many times each element moves

Consider any sequence of m queue operations, starting from an empty queue. Let N be the number of successful enqueues in the sequence.

Each added element can undergo the following events:

1. One push into in upon enqueue.
2. At most one pop from in when transferred to out.
3. At most one push into out during that same transfer.
4. At most one pop from out when dequeued.

An element cannot return to in after being transferred to out. Thus, it cannot be transferred a second time. An element that has never been dequeued may not have been transferred yet; that only makes the actual number of operations smaller.

Therefore, each element causes at most four stack operations: one push into in, one pop from in, one push into out, and one pop from out.

With N enqueued elements, the total number of stack operations is bounded by:

\[
T_{\mathrm{total}}\leq 4N+O(m)=O(m)
\]

The \(O(m)\) part includes checking conditions, calling queue operations, and other constant work in each operation. Since \(N\leq m\), the total time of m operations is \(O(m)\).

Average amortized cost per operation:

\[
\frac{T_{\mathrm{total}}}{m}=O(1)
\]

This is the aggregate proof: we sum all the work of the sequence and divide by the number of operations. There is no need to assume the number of elements in the queue is always small or that every dequeue is cheap.

### A direct counting example

If 5 elements are enqueued and all 5 are dequeued:

- 5 pushes into in.
- 5 pops from in to transfer.
- 5 pushes into out.
- 5 pops from out to return results.

In total 20 stack operations, i.e. 4 operations per element. If each dequeue is measured individually, the first one may bear the cost of transferring 5 elements; the next four only pop. The total is still linear in the number of elements.

If 5 elements are enqueued without dequeuing, there are only 5 pushes into in. The elements have not needed to be transferred yet, so the cost is smaller than the upper bound.

## 8. Accounting method: saving credit for the later transfer

The accounting method assigns an amortized charge to each operation. The unused portion of the charge is kept as credit to pay for future work.

In the model where each push/pop costs one unit:

- Each enqueue charges 3 units: use 1 unit to pay for pushing into in and keep 2 units on the element.
- Each dequeue charges 1 unit: use 1 unit to pay for popping from out.

The two credits stored on each element in in will pay for one pop of the element from in and one push of the element into out. When transferring the element, we spend the two credits reserved for it. Afterward, the element sits in out waiting for a dequeue; the fee of the dequeue operation pays for the final pop.

At no point is it necessary to spend more credit than has been accumulated:

- An element in in always carries enough two credits to be transferred.
- An element in out has already been transferred and does not need to be transferred again.
- An element is taken out of out using the fee of dequeue itself.

Therefore, the total amortized charge of the operation sequence is no less than the total actual cost. Enqueue has amortized fee 3, dequeue has amortized fee 1, both constant.

If peek is included:

- Peek when out is non-empty only reads top, taking constant time.
- Peek when out is empty can trigger a transfer; the two credits on each element in in pay for the two pop/push operations of the transfer.
- Peek does not remove the element, so there is no need to pay the final pop cost.

Thus peek also has amortized cost \(O(1)\).

## 9. Potential method

The potential method assigns to the data structure state a non-negative value, called potential. The potential represents the amount of future work that has already been accumulated or prepaid.

Let:

- \(c_i\) be the actual cost of the i-th operation.
- \(\Phi_i\) be the potential after the i-th operation.
- \(\Phi_0\) be the initial potential.

The amortized cost of operation i is defined as:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1}
\]

If an operation increases the potential, the amortized cost is higher than the actual cost because we are saving credit for the future. If an operation decreases the potential, the amortized cost is lower than the actual cost because the operation is using accumulated credit.

### Choosing the potential function

For the two-stack queue, future transfer work is proportional to the number of elements currently in in. Each element in in will need one pop from in and one push into out, for a total of two stack operations. Therefore, choose:

\[
\boxed{\Phi=2|in|}
\]

Where \(|in|\) is the number of elements currently in the receiving stack.

The potential function is always non-negative and equals 0 in the initial state. Each element currently in in contributes two units of potential, enough to pay for two operations when it is transferred.

### Case 1: enqueue

Enqueue performs one push into in:

- Actual cost: \(c=1\).
- Number of elements in in increases by one, so \(\Delta\Phi=+2\).

Amortized cost:

\[
\hat c_{\mathrm{enqueue}}=1+2=3
\]

Each enqueue has constant amortized cost.

### Case 2: dequeue when out is non-empty

The operation only pops one element from out. The number of elements in in does not change:

- Actual cost: \(c=1\).
- Potential change: \(\Delta\Phi=0\).

Therefore:

\[
\hat c_{\mathrm{dequeue}}=1
\]

### Case 3: dequeue when out is empty and in has k elements

The algorithm transfers k elements:

- k pops from in.
- k pushes into out.
- One pop from out to return the front element of the queue.

Actual cost:

\[
c=2k+1
\]

Before the operation, the potential is \(2k\). After transferring everything and popping one element, in is empty so the potential equals 0. Therefore:

\[
\Delta\Phi=0-2k=-2k
\]

Amortized cost:

\[
\hat c=(2k+1)-2k=1
\]

Although the actual cost is \(O(k)\), the amortized cost equals only one unit in this model. The transfer work was paid gradually through earlier enqueues.

### Case 4: dequeue when the queue is empty

If both in and out are empty, the operation only checks and reports an empty queue. Actual cost is \(O(1)\), potential does not change, so amortized cost is also \(O(1)\).

### Peek

If out is non-empty, peek reads top in constant cost and does not change potential. If out is empty and in has k elements, peek transfers k elements using \(2k\) stack operations, then reads top. Potential decreases by \(2k\), offsetting the transfer cost; the remaining amortized cost is constant.

More precisely, in the case of transferring k elements, the actual cost is \(2k+1\) if counting the top read; the potential change is \(-2k\). The amortized cost is:

\[
\hat c_{\mathrm{peek}}=(2k+1)-2k=1
\]

### Potential summary table

| Operation | Actual cost c | Potential change \(\Delta\Phi\) | Amortized cost \(\hat c\) |
| --- | ---: | ---: | ---: |
| enqueue | 1 | +2 | 3 |
| dequeue, out non-empty | 1 | 0 | 1 |
| dequeue, transfer k elements | \(2k+1\) | \(-2k\) | 1 |
| peek, out non-empty | 1 | 0 | 1 |
| peek, transfer k elements | \(2k+1\) | \(-2k\) | 1 |
| dequeue/peek when queue empty | \(O(1)\) | 0 | \(O(1)\) |

### Total amortized cost

With m operations, the total amortized cost is:

\[
\sum_{i=1}^{m}\hat c_i
=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0
\]

Rearranging:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m
\]

Since \(\Phi_0=0\) and \(\Phi_m\geq0\):

\[
\sum_{i=1}^{m}c_i
\leq \sum_{i=1}^{m}\hat c_i
=O(m)
\]

Thus the total actual cost of m operations is \(O(m)\), and the amortized cost per operation is \(O(1)\).

## 10. Worst-case cost and amortized cost table

In the model with unit-cost push/pop and ignoring underlying allocation:

| Operation | Worst-case cost of one call | Amortized cost |
| --- | --- | --- |
| enqueue(x) | \(O(1)\) | \(O(1)\) |
| dequeue() | \(O(n)\) if n elements must be transferred | \(O(1)\) |
| peek() | \(O(n)\) if n elements must be transferred | \(O(1)\) |
| is_empty() | \(O(1)\) | \(O(1)\) |

Amortized cost is an upper bound on the total cost of any valid sequence of operations, divided by the number of operations. It does not claim every single dequeue runs in constant time. One dequeue can still be slow when many elements must be transferred.

### Amortized is not probabilistic average-case

These two concepts are different:

- **Amortized analysis:** bounds the total cost of a sequence of operations. Guaranteed true for every valid operation sequence, including sequences chosen by an adversary, without needing probability assumptions.
- **Average-case or expected analysis:** takes an average over a probability distribution on inputs or operations. The result depends on that probability model.

The two-stack queue has amortized cost \(O(1)\) because each element is transferred at most once. There is no need to assume users call enqueue and dequeue according to a random distribution.

### A sequence with an expensive operation

If n elements are enqueued and then dequeue is called once, that dequeue must transfer n elements and take \(\Theta(n)\). The cost of the sequence consisting of n enqueues and one dequeue:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n)
\]

The number of queue operations is \(n+1\), so the amortized cost is still \(O(1)\) per operation. Amortized analysis does not eliminate the latency spike of a single operation; it describes total work across the sequence.

## 11. Why is each element transferred at most once?

The core property of the structure lies in the rule to transfer only when out is empty:

1. When an element is enqueued, it enters in.
2. While out still has elements, no operation transfers in to out.
3. When out is empty, all waiting elements in in are transferred to out.
4. After transferring, those elements are only popped from out; no operation moves them back to in.

Therefore, an element has a directional storage state:

~~~text
chưa tồn tại
     |
     v
    in
     |
     | chuyển đúng một lần khi out rỗng
     v
    out
     |
     | dequeue loại bỏ
     v
  đã lấy ra
~~~

There is no edge in the state flow going from out back to in. This is why the number of moves of each element is bounded by a constant.

If implemented wrongly by transferring in to out on every dequeue, elements can be shuffled back and forth multiple times. Then the argument "each element transfers only once" no longer holds and the total cost can increase.

### Transferring when out is empty is a necessary condition

Suppose out currently holds A, B in removal order, while in holds newly added C, D. If in is transferred to out right now, C and D will sit above A and B, causing dequeue to take D or C before A. That violates FIFO.

Waiting until out is empty guarantees all old elements in out are removed before new elements from in are transferred over.

## 12. Memory and underlying implementation of the two stacks

Let n be the number of elements currently in the queue. Each element resides in exactly one of the two stacks:

\[
|in|+|out|=n
\]

The two stacks do not create logical copies of elements when transferring. Elements are popped from in and pushed into out. Thus, the number of active data storage slots is \(O(n)\), plus metadata of the two stacks.

### Implementing stacks with linked lists

If each stack uses a linked list, push and pop at the head of the list usually take \(O(1)\) pointer operations. The implementation does not need to shift other elements when the stack grows or shrinks.

Actual cost also includes allocating and freeing each node. An allocator can have non-constant cost in a more detailed model, but in the basic data structures model, push/pop is usually treated as \(O(1)\).

### Implementing stacks with dynamic arrays

If each stack uses a dynamic array, push is usually \(O(1)\) amortized and can be \(O(n)\) on a resize. Pop is usually \(O(1)\), unless the library shrinks the array under its own policy.

The two-stack queue still performs only \(O(m)\) push/pop operations of the two stacks in m queue operations. If each stack uses a dynamic array that grows capacity exponentially and does not shrink continuously, the total resize cost of each array over the push sequence is also linear in the number of pushes. Since the total number of pushes into both stacks is \(O(m)\), the additional amortized cost is still \(O(m)\).

If the implementation shrinks the array automatically, growth and shrink thresholds with a sufficiently large gap must be used to avoid repeated resizing when size oscillates. This is a separate layer of amortized analysis of the underlying stack.

### Peak memory during transfer

During transfer, in shrinks gradually and out grows gradually. The total number of logical elements still does not exceed n. With two dynamic arrays, allocated capacity can be larger than the number of used elements and two memory regions can coexist. Memory is still \(O(n)\) if each stack's capacity is managed proportionally to the number of elements or has a reasonable growth bound.

## 13. Cost model and proof assumptions

The proof \(\Phi=2|in|\) uses a model in which each push and pop has unit cost. The model must be stated clearly because a real program can also incur costs from:

- Empty checks, function calls, and exception handling.
- Memory allocation or deallocation.
- Object copying if elements are not small data types.
- Resizing the stack's backing container.
- Cache misses when the two stacks use different memory regions.

If each element transfer actually has to copy an object of size s bytes, the transfer cost is \(O(s)\) for that element. Then the total transfer cost across the entire sequence is \(O(Ns)\), not \(O(N)\) in bytes. If objects are moved by reference or pointer, the structural move cost can be constant, though object ownership and lifetime management are required.

Amortized analysis does not require the CPU time of every push/pop to be strictly equal. It requires a consistent cost model; if an underlying operation has extra cost, that layer of cost must be added or analyzed separately.

## 14. When is a two-stack queue useful?

A two-stack queue is useful when:

- Stacks are available in the programming environment, but no queue is available.
- You want to implement a queue using simple push/pop operations.
- You need to demonstrate or practice amortized analysis on an easy-to-understand structure.
- Some dequeues or peeks with linear latency are acceptable, as long as the total cost over the sequence is linear.

For example, an event handler may receive many consecutive requests and process them in FIFO order. New requests are pushed into in. When the next request is needed and out is empty, the system transfers a batch to out and processes them sequentially.

If strict worst-case latency is required for every single dequeue, the two-stack queue does not guarantee \(O(1)\) worst-case because a transfer can take \(O(n)\). In that case, a circular queue, deque, or another queue structure with suitable guarantees can be considered.

## 15. Empirical measurement and latency interpretation

Amortized analysis speaks about total cost, so a benchmark that measures only a single dequeue can produce misleading conclusions. If the measurement happens right when out is empty and in has many elements, the result will reflect a large transfer rather than the average cost of the entire sequence.

### Benchmark sequences to include

1. Enqueue n elements and then dequeue all n elements.
2. Interleave enqueue and dequeue to create many small transfer bursts.
3. Enqueue many elements, call peek many times, and then dequeue.
4. Enqueue many elements but stop while some elements still remain in in.
5. Repeat the operation sequence many times with increasing sizes.

### What should be recorded

- Total time of the whole sequence and number of queue operations.
- Longest time of a single dequeue or peek.
- Number of elements transferred from in to out.
- Total number of pushes and pops on each stack.
- Allocated capacity of the two stacks and peak memory.
- Number of resizes if the underlying stack uses a dynamic array.
- Element size and whether passing by value or by reference.

When n doubles, the total number of pushes/pops of the enqueue-all-then-dequeue-all sequence also grows linearly with n. Yet the time of the first dequeue can double because that call transfers all n elements. This is not a contradiction; the two measurements answer two different questions.

## 16. Common mistakes

- **Concluding dequeue is always \(O(1)\):** a single dequeue can transfer k elements and take \(O(k)\).
- **Concluding dequeue is always \(O(n)\):** many dequeues only pop one element; transfers only happen when out is empty.
- **Confusing amortized with probabilistic average-case:** the amortized guarantee holds for every operation sequence, with no random assumption needed.
- **Transferring in to out on every dequeue:** this is both wasteful and can invert the order wrongly if out still has elements.
- **Transferring when out is not yet empty:** new elements can jump ahead of old elements, breaking FIFO.
- **Forgetting to count two operations for each transferred element:** each transfer consists of one pop from in and one push into out.
- **Using potential \(|in|\) without checking the coefficient:** transferring one element needs two stack operations; \(\Phi=2|in|\) is needed to provide enough potential drop to pay the transfer cost.
- **Assuming potential can be negative:** to deduce total actual cost does not exceed total amortized cost, a non-negative potential function and defined initial potential are needed.
- **Ignoring the underlying stack:** if the stack uses a dynamic array, resize cost needs additional analysis.
- **Benchmarking a single isolated operation:** measuring one dequeue does not reflect the amortized cost of the sequence.
- **Ignoring peek:** peek can also trigger a transfer when out is empty, yet does not remove the element.

## 17. Procedure for analyzing an amortized data structure

The following procedure can be applied to the two-stack queue and many other structures:

1. Precisely identify the public operations and data structure state.
2. Choose a cost model, such as each push/pop being one unit.
3. Find operations that can cause a large cost in a single call and identify the trigger condition.
4. Track the lifetime of each element to find a bound on the number of moves or changes.
5. Use the aggregate method to bound the total cost of m operations.
6. If needed, design a potential function representing the amount of prepaid work.
7. Compute the amortized cost for each operation type and prove potential is always non-negative.
8. Distinguish the amortized bound from the worst-case bound and expected bound.
9. Account for memory and the cost of the underlying data structure.
10. Measure both total sequence time and single-operation latency on representative workloads.

## Conclusion

A queue with two stacks implements FIFO by pushing new elements into in and only transferring all of in to out when out is empty. Reversing the order once places the oldest element at the top of out; the representation invariant proves enqueue adds at the rear and dequeue removes from the front.

A single dequeue can take \(O(n)\) when n elements must be transferred. However, each element is pushed into in once, transferred to out at most once, and popped from out at most once. The aggregate method therefore gives a total cost of \(O(m)\) over m operations.

With potential function \(\Phi=2|in|\), enqueue has amortized cost 3; dequeue has amortized cost 1, even when that operation transfers many elements. Thus the two-stack queue has \(O(1)\) amortized cost for enqueue, dequeue, and peek in the unit-cost stack push/pop model. This guarantee applies to every valid sequence of operations, though it does not eliminate the linear latency of an individual transfer.
