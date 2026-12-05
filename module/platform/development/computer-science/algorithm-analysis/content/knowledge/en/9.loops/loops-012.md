# Elements entering and leaving a structure finitely many times and total cost

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. We also examine lower bounds, problem hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Loops** chapter. A nested loop may make us think that time is always the product of the outer loop's iteration count and the inner loop's maximum iteration count. However, that conclusion is false if the inner loop shares a monotonically progressing state: an element already removed from the structure will not return, or a pointer moves only in one direction. When each element is inserted and removed a finite number of times bounded by a constant, the total number of events across the entire process can be merely linear.

The core idea is **counting the total number of times an element is processed**, rather than looking only at the maximum iterations in a single outer loop iteration. This line of reasoning is often called aggregate analysis. It explains why many algorithms using two pointers, monotonic stacks, or queues can run in \(O(n)\), even though an individual while loop sometimes executes many steps.

## 1. From per-loop iterations to total events

Suppose the input has n elements. The algorithm maintains a data structure storing some elements, such as:

- A window consisting of contiguous elements of an array.
- A stack storing indices not yet processed.
- A queue containing waiting elements.
- A candidate set maintained by the algorithm during a scan.

An element may undergo events such as:

1. Entering the structure.
2. Being inspected or compared.
3. Leaving the structure.
4. Being recorded as finished processing.

If each element experiences a number of events bounded by a constant, the total number of events over n elements is \(O(n)\).

Specifically, suppose each element enters at most a times and leaves at most b times, where a and b do not depend on n. If each entry or exit has \(O(1)\) cost, the number of operations associated with those events does not exceed:

\[
an+bn=(a+b)n=O(n)
\]

If outside these events the algorithm scans each element a constant number of times, total time remains \(O(n)\).

What must be proven is not that every while loop runs only once. A while loop may run many times in one outer iteration. We need to prove that **the total number of executions of the while body across the entire algorithm** is linearly bounded.

### 1.1. Aggregate counting model

Let:

- n be the number of input elements.
- \(e_i\) be the number of times element i enters the structure.
- \(r_i\) be the number of times element i leaves.
- \(c_{\text{in}}\) and \(c_{\text{out}}\) be the cost per entry and exit event.

If each event has constant cost, this portion of the cost is:

\[
C(n)=
c_{\text{in}}\sum_{i=1}^{n}e_i+
c_{\text{out}}\sum_{i=1}^{n}r_i
\]

If \(e_i\leq a\) and \(r_i\leq b\) with constants a and b, we have:

\[
C(n)\leq
c_{\text{in}}an+c_{\text{out}}bn
=O(n)
\]

One can add initialization, checking, and output costs. If those parts are also \(O(n)\) or smaller, the entire algorithm still takes \(O(n)\) time.

### 1.2. Why must the entire process be examined?

One outer iteration may remove many elements from the structure. If we only look at the maximum inner loop iterations in a single iteration, we might get an \(O(n)\) bound for the inner loop, multiply by n outer iterations, and conclude \(O(n^2)\).

That multiplication is valid only if the inner loop can actually execute \(O(n)\) steps in **each** outer iteration. If every step permanently removes one element and each element can be removed only once, the total number of removal steps cannot exceed n. Summing across the entire outer loop gives the right bound.

This is a form of reasoning similar to counting how many times a coin is spent: the same element cannot generate infinitely many expenditures if it is allowed to leave the structure only a bounded number of times.

## 2. Two pointers advancing forward together

A common pattern uses two indices left and right to describe a contiguous segment of an array.

- right expands the segment by bringing in new elements.
- left shrinks the segment by removing elements from the front.
- Both only increase, never backtracking.

If right starts at 0 and increases to n - 1, it increases exactly n times. If left starts at 0 and only increases, it likewise cannot increase more than n times to traverse the array indices.

Therefore, even though each increment of right can trigger many increments of left, the total number of increments of both pointers is at most \(2n\).

### 2.1. Example: longest subarray with sum at most K

Given an array A of non-negative numbers, find the maximum length of a contiguous subarray with sum at most K, where \(K\geq 0\).

We use window [left,right]. When expanding the right end, the window sum increases or stays the same because elements are non-negative. If the sum exceeds K, we repeatedly drop front elements until the window is valid.

~~~text
LONGEST-WINDOW(A, n, K):
    left = 0
    windowSum = 0
    best = 0

    for right = 0 to n - 1:
        windowSum = windowSum + A[right]

        while left <= right and windowSum > K:
            windowSum = windowSum - A[left]
            left = left + 1

        best = max(best, right - left + 1)

    return best
~~~

The for loop runs exactly n iterations. At first glance, the while loop sits inside and could run up to n iterations in each outer iteration. Yet left never decreases. Each time the while body runs, it increments left by one unit and removes one element from the window. The total number of increments of left across the entire program does not exceed n.

Therefore:

- There are n additions of new elements into the window.
- There are at most n removals of elements from the window.
- Each update of the sum and window length has \(O(1)\) cost.

Total time is:

\[
T(n)=O(n)+O(n)=O(n)
\]

If every element must be read at least once, time also has lower bound \(\Omega(n)\), so with this implementation:

\[
T(n)=\Theta(n)
\]

Auxiliary memory is \(O(1)\).

### 2.2. Why is the non-negative condition important?

The correctness of the window technique in the example above relies on elements being non-negative. When adding an element on the right, the sum never decreases; when removing an element on the left, the sum never increases. Thus, if the window exceeds K, gradually removing from the left is an appropriate way to restore the condition.

If the array contains negative numbers, the window sum can decrease when adding a new element. A current window exceeding K might become valid after expanding. Then the left-removal rule above no longer guarantees finding the longest segment. The linear time bound of the code snippet can still hold because both pointers still only advance, yet the algorithm's result can be wrong for the general problem with negative numbers.

This is an important distinction: proving the total number of operations is finite does not automatically prove the algorithm returns the right result. Both a complexity argument and a correctness argument are needed.

## 3. Monotonic stack: each element enters once, leaves once

A monotonic stack is a structure often used to maintain candidates in increasing or decreasing order. An element is pushed onto the stack when it becomes a candidate. When a newly arriving element renders some old candidates no longer needed, we pop them.

Consider the problem: for each element A[i], find the first element greater than it to its right; if none exists, record -1.

~~~text
NEXT-GREATER(A, n):
    answer = array of n values, initialized to -1
    stack = empty stack

    for i = 0 to n - 1:
        while stack is not empty
              and A[stack.top] < A[i]:
            j = stack.pop()
            answer[j] = A[i]

        stack.push(i)

    return answer
~~~

Each index i is pushed onto the stack exactly once. Once popped, that index has found the first greater element to its right and is never pushed back.

Therefore:

- Total pushes equal n.
- Each index is popped at most once, so total pops do not exceed n.
- Each successful while condition check corresponds to one pop.
- Each for loop iteration has a constant number of additional operations.

Total time is \(O(n)\), not \(O(n^2)\). The stack can contain up to n indices, so auxiliary memory is \(O(n)\).

### 3.1. One iteration can pop very many elements

With the array:

\[
A=[9,7,5,3,8]
\]

when processing the last element 8, the stack can successively pop the indices containing 3, 5, and 7. A single outer iteration executes many pops.

Looking only at that single iteration, the cost can be linear in the number of elements currently in the stack. Yet each element is popped only once across the entire process. Elements already popped in this iteration cannot be popped again.

Hence, total pops across all iterations do not exceed n. One operation can be expensive, yet the total sequence of operations still has a linear bound.

### 3.2. Variant finding the next smaller element

If we want to find the next smaller element to the right, we can flip the comparison condition to maintain a monotonic stack in the appropriate direction. The total-operations argument does not change as long as each index is still pushed once and popped at most once.

What needs to be determined accurately is whether the candidate-elimination rule matches the specification. Changing the comparison sign can change how equal elements are handled and the distinction between "greater than" and "greater than or equal to." Time analysis must be based on the concrete code, while correctness must be based on the concrete specification.

## 4. Queues and graph traversal

A queue typically supports two operations:

- enqueue(x): inserts element x at the back of the queue.
- dequeue(): removes the element at the front of the queue.

If each element is enqueued at most once and dequeued at most once, total queue operations over n elements are \(O(n)\).

In breadth-first search (BFS), we mark a vertex as visited immediately upon placing it into the queue:

~~~text
BFS(G, source):
    mark source as visited
    enqueue(source)

    while queue is not empty:
        u = dequeue()

        for each neighbor v of u:
            if v is not visited:
                mark v as visited
                enqueue(v)
~~~

Marking before enqueueing ensures a vertex is not added to the queue repeatedly from multiple different edges. Each vertex is enqueued and dequeued at most once.

Besides queue operations, the algorithm traverses adjacency lists. The total number of edge checks is \(O(E)\) for an undirected graph stored as bidirectional adjacency lists, or \(O(E)\) in the number of arcs in a directed graph. Hence total time is:

\[
T(V,E)=O(V+E)
\]

Auxiliary memory for visited and the queue is \(O(V)\), excluding memory storing the graph.

If a vertex is not marked immediately upon enqueueing, the same vertex could be added multiple times before being dequeued the first time. Then the number of enqueue calls could increase substantially. The queue's linear bound in the number of vertices relies on the invariant "each vertex is enqueued at most once."

## 5. Double-ended queues and monotonic windows

A stronger variant of the sliding window uses a double-ended queue (deque). It supports insertion and deletion at both ends.

In the problem of finding the maximum value of every window of length k, we can keep indices with decreasing values in the deque. The index at the front of the deque is the maximum candidate for the current window.

For each position i:

1. Remove from the front indices that have fallen outside the window.
2. Remove from the back indices whose values are no greater than A[i], because they cannot be the maximum of the current or future windows while A[i] still exists.
3. Push i to the back of the deque.
4. Once the window has reached k elements, record the value at the front of the deque.

~~~text
SLIDING-WINDOW-MAX(A, n, k):
    deque = empty deque
    result = empty list

    for i = 0 to n - 1:
        while deque is not empty and deque.front <= i - k:
            deque.pop_front()

        while deque is not empty
              and A[deque.back] <= A[i]:
            deque.pop_back()

        deque.push_back(i)

        if i >= k - 1:
            result.append(A[deque.front])

    return result
~~~

Each index is pushed into the deque exactly once. After being removed from the front or back, that index does not return. Therefore:

- There are n push_back operations.
- Total pop_front operations do not exceed n.
- Total pop_back operations do not exceed n.

Total deque operations are \(O(n)\). Each window after the first needs only a constant number of operations beyond the deletions already accounted for. Overall time is \(O(n)\), and auxiliary memory is at most \(O(k)\).

A single insertion can trigger many pop_back operations, yet those deletions are amortized over indices that were previously inserted. That is why total time remains linear.

## 6. General lemma on entry and exit counts

We can formulate the reasoning above as a reusable lemma.

**Lemma.** An algorithm processes n elements. Each element enters a structure at most a times and leaves at most b times, where a and b are constants independent of n. Suppose:

- Each entry or exit costs \(O(1)\).
- Each element has at most d additional local processing operations, with constant d.
- Initializing and finalizing the structure costs \(O(n)\) or less.

Then the total time associated with these events is \(O(n)\).

**Proof.** There are n elements. Total entries do not exceed \(an\), total exits do not exceed \(bn\), and total local operations do not exceed \(dn\). Each operation has constant cost, so total cost does not exceed a constant times:

\[
an+bn+dn=(a+b+d)n
\]

Therefore total time is \(O(n)\).

The lemma does not require each outer iteration to perform only one operation. It only requires that the total number of events per element be bounded by a constant.

### 6.1. If each element's entry-exit count grows with n

Suppose each element can enter and leave at most \(O(\log n)\) times. Then the total number of events can be:

\[
O(n\log n)
\]

If each element can be processed \(O(n)\) times, the total can reach \(O(n^2)\).

Thus, the phrase "finitely many times" is not enough to conclude linearity. For any finite n, a finite loop always executes finitely many times. What matters is whether **each element's entry-exit count is bounded by a constant independent of n**.

### 6.2. When the cost per event is not constant

If each insertion into a structure takes \(O(\log n)\), while each element enters once and leaves once, total cost can be:

\[
O(n\log n)
\]

For example, insertions and deletions in a balanced search tree usually cost \(O(\log n)\). Linearly many operations does not mean linear total time if each operation does not have constant cost.

One must multiply the number of events by the cost of each event or sum the actual costs.

## 7. Aggregate counting differs from per-iteration counting

A clear proof method is establishing two bounds:

- A bound on the outer loop's iteration count.
- A bound on the inner loop's total iteration count across the entire program.

Example:

~~~text
for i = 1 to n:
    while condition:
        remove one previously inserted element
~~~

If each while iteration removes one previously inserted element, and each element is inserted only once, then the total number of while iterations does not exceed n.

We can write:

\[
C(n)=C_{\text{outer}}(n)+C_{\text{inner-total}}(n)
\]

where:

\[
C_{\text{outer}}(n)=O(n)
\]

and:

\[
C_{\text{inner-total}}(n)=O(n)
\]

It follows that:

\[
C(n)=O(n)
\]

Do not write:

\[
C_{\text{inner-total}}(n)
= n\cdot O(n)
\]

when the \(O(n)\) bound is only the maximum iterations of the inner loop in a single isolated iteration, while those iterations jointly consume a finite set of elements. Multiplying would double-count elements already removed from the structure.

### 7.1. A checking technique using global counters

When unsure about total iterations, one can add counters to pseudocode to understand the structure:

~~~text
totalPush = 0
totalPop = 0

for each element x:
    structure.push(x)
    totalPush = totalPush + 1

    while structure must discard an element:
        structure.pop()
        totalPop = totalPop + 1
~~~

If each element is pushed once and popped at most once, we have:

\[
totalPush=n,\qquad totalPop\leq n
\]

Total push and pop operations do not exceed \(2n\). These counters are merely a reasoning tool; there is no need to add counter variables to the actual program if they serve no functional purpose.

## 8. How to use a charging argument

An equivalent interpretation is assigning a "credit" (or charge) to each element.

When an element enters the structure, we record enough credit to pay for its entry and its future exit. When the element is removed, we spend the credit attached to it to account for the cost of that operation.

Example with the monotonic stack:

- Each index pays one credit for its push.
- The remaining credit is reserved for at most one pop.
- No index ever has to pay for a second pop because the index has permanently left the stack.

This is an intuitive presentation of aggregate counting. We do not actually need to store money or credit variables in the program; charging is purely a proof device.

If an element can enter multiple times, enough credit must be allocated for the proven maximum number of entries and exits. If that count depends on n, total credit can also grow faster than linearly.

## 9. Distinguishing total cost from the cost of a single operation

A sequence of operations may contain a few very expensive individual operations yet still have a small total cost.

For instance, in a monotonic stack, processing one new element can remove hundreds of old elements. The individual cost of that iteration is large. Yet across all n elements, each index is removed only once, so total removals do not exceed n.

If a sequence has m operations and total cost \(O(m)\), we say the average cost per operation of the sequence is \(O(1)\) in the amortized sense:

\[
\frac{O(m)}{m}=O(1)
\]

This **does not mean every individual operation runs in \(O(1)\)**. A single operation can still cost \(O(n)\); the amortized bound only restricts the total cost of the sequence.

Nor is there any need to assume operations are chosen randomly. This is a structural guarantee of the sequence of operations, distinct from expectation in average-case or probabilistic analysis.

## 10. When does the bounded entry-exit argument not apply?

A linear bound cannot be applied if one of the core assumptions is violated.

### 10.1. Elements re-enter multiple times

If an element is removed and then re-inserted in later iterations, the event count can exceed a constant. The total number of re-entries must be counted.

### 10.2. Pointers backtrack or reset

If left can decrease or be reset to 0 multiple times, an index can be re-scanned. Then the "each index is traversed once" argument no longer holds.

### 10.3. A single entry or exit has high cost

If deleting an element requires shifting the entire array, each deletion can cost \(O(n)\). Even with only n deletions, the total can still be \(O(n^2)\).

### 10.4. One element spawns multiple copies

If each element generates multiple copies and each copy continues generating more copies, the total number of objects can grow exponentially. One must count the generated objects, not just the initial elements.

### 10.5. Loops doing work other than entry-exit

A while loop may re-scan the entire structure without removing any element. Then each iteration does not consume a finite event attached to an element. The number of scans and inspected elements must be analyzed separately.

## 11. Procedure for proving linear total time

When encountering an algorithm with nested loops, follow these steps:

1. **Identify the set of objects:** which n elements are processed or placed into the structure?
2. **List events:** how many times can an element be added, removed, marked, compared, or change state?
3. **Choose a progress invariant:** does a pointer only increase, can popped elements return, can visited elements be enqueued again?
4. **Prove per-element limits:** does each element have at most a entries and b exits with constants a, b?
5. **Count cost per event:** what do push, pop, comparison, update, and output cost?
6. **Sum global costs:** sum events over all elements plus other fixed work.
7. **Check lower bounds if needed:** must the algorithm read or process every element?
8. **Separate correctness:** prove that the data structure and elimination rule still preserve the desired result.

A counting table can make the argument transparent:

| Event type | Maximum count | Cost per event | Total cost |
|---|---:|---:|---:|
| Read each element | n | \(O(1)\) | \(O(n)\) |
| Enter structure | n | \(O(1)\) | \(O(n)\) |
| Leave structure | n | \(O(1)\) | \(O(n)\) |
| Update result | n | \(O(1)\) | \(O(n)\) |
| Total | \(O(n)\) | — | \(O(n)\) |

This table is valid only if the operations truly have the stated costs. If the data structure has \(O(\log n)\) operations, replace the corresponding cost column and recompute the sum.

## 12. Self-check exercises

**Exercise 1.** A for loop traverses n elements. In each iteration, a while loop pops elements from a stack until a stopping condition holds. Each element is pushed once and popped at most once. Find the total number of executions of the while body.

**Exercise 2.** An algorithm uses two pointers left and right. Both only increase and do not exceed n. Prove that the total number of pointer increments does not exceed \(2n\).

**Exercise 3.** In the next-greater-element algorithm, each index is pushed once and popped at most once. Why is the time \(O(n)\), even though one outer iteration can pop many elements?

**Exercise 4.** An element can enter a structure at most 3 times and leave at most 2 times. If each operation has constant cost, what is the order of total cost over n elements?

**Exercise 5.** A queue stores vertices in BFS. Why must a vertex be marked visited immediately upon enqueueing to preserve the limit that each vertex enters at most once?

**Exercise 6.** An algorithm deletes n elements from an array by shifting the entire tail after each deletion. Each element is deleted only once. Why can we not conclude the total time is \(O(n)\)?

**Exercise 7.** An algorithm has m operations with total cost \(O(m)\), yet a single operation can cost \(O(m)\). Can we say the amortized cost per operation is \(O(1)\)? Does that mean every individual operation is \(O(1)\)?

### Answer hints

1. Each while body execution pops one element. There are n elements and each element is popped at most once, so total while body iterations do not exceed n.
2. Each pointer only increases from 0 up to at most n. Each pointer increases at most n times; summing both pointers gives at most \(2n\) increments.
3. There are n pushes and at most n pops. Each pop is tied to a previously pushed index and that index never returns to the stack. Summing events yields \(O(n)\) total.
4. Each element has at most 3 entries and 2 exits, i.e., at most 5 events. Total events do not exceed \(5n\), so total cost is \(O(n)\).
5. If marked only upon dequeueing, a vertex could be enqueued by multiple neighbors before it is popped the first time. Marking immediately at enqueue prevents duplicate additions.
6. Each deletion can shift a number of remaining elements, so per-deletion cost is not constant. The total number of shifted elements can be of order \(\Theta(n^2)\).
7. Yes, total cost over m operations is \(O(m)\), so amortized cost is \(O(1)\) per operation. One cannot conclude each operation is \(O(1)\); an individual operation can still cost \(O(m)\).

## Conclusion

When an element enters and leaves a structure a number of times bounded by a constant, we can count total events across all n elements to prove an \(O(n)\) bound. Thus, nested loops do not automatically have quadratic time. What decides is whether the inner loop consumes a finite set of events or repeats the same work many times.

Two pointers, monotonic stacks, queues, and sliding windows are classic examples. To argue correctly, prove monotonicity or bounds on entries and exits, determine the cost of each event, and sum over the entire process. At the same time, check the correctness of the update rule separately; a good time bound is meaningful only when the algorithm still solves the problem correctly.
