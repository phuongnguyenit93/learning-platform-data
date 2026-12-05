# Two pointers, sliding windows, and nested while loops

Many algorithms on arrays and strings need to examine pairs of positions, contiguous segments, or successive elements satisfying a condition. The direct way of writing them usually uses two nested loops, leading to \(O(n^2)\) time. In some problems, we can use **two pointers** or a **sliding window** to avoid re-examining already-known elements, thereby reducing the time to \(O(n)\).

The crucial point is not whether the program has two index variables or a while loop nested inside a while loop. What determines complexity is **how many times each pointer moves**, whether it backtracks or resets, and whether the problem conditions allow safely discarding part of the search space. A nested while loop can still have linear total time if the inner pointer only moves forward throughout the entire algorithm. Conversely, if the pointer is reset at every outer iteration, the total number of steps can be quadratic.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, where learners analyze correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability. The learning scope also combines lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. This lesson focuses on organizing pointers, identifying invariants, and counting total moves to analyze loops.

## 1. What is a pointer in algorithms?

In this lesson, a **pointer** is usually an index variable identifying a current position in an array or string. It is not necessarily a memory pointer in a programming language.

Examples:

- **left** indicates the starting position of a segment under consideration.
- **right** indicates the ending position or the position of the element just added to the segment.
- **slow** moves one step per iteration.
- **fast** moves two steps per iteration.
- **i** and **j** traverse two sorted sequences.

A two-pointer algorithm uses two positions to narrow, expand, or synchronize the processing region. This pattern typically exploits one of the following characteristics:

1. The data is already sorted.
2. The two pointers move in only one direction.
3. When the condition fails, one can prove a region of candidates does not need to be re-examined.
4. The current window maintains a property that can be updated quickly when adding or removing elements.

Without such characteristics, simply using two index variables does not automatically make an algorithm faster.

## 2. Two pointers at opposite ends of a sorted sequence

### 2.1. The problem of finding a pair summing to a target

Given an increasing array \(A[0\ldots n-1]\) and an integer \(K\), find two indices \(i<j\) such that:

\[
A[i]+A[j]=K.
\]

The brute-force approach trying all pairs uses two loops, taking \(O(n^2)\) time and \(O(1)\) auxiliary memory.

Because the array is sorted, we can place one pointer at the start and one pointer at the end:

~~~text
left = 0
right = n - 1

while left < right:
    total = A[left] + A[right]

    if total == K:
        return (left, right)
    else if total < K:
        left = left + 1
    else:
        right = right - 1

return NOT_FOUND
~~~

Each step eliminates at least one index from the search space.

### 2.2. Why is the movement rule correct?

Suppose \(A[left]+A[right]<K\). Since \(A\) is increasing, for all \(j\le right\):

\[
A[left]+A[j]\le A[left]+A[right]<K.
\]

Therefore, **left** cannot pair with any element from **left+1** to **right**. We can increment **left** without missing a solution. In real implementations, use a numeric type wide enough for **total** so addition does not overflow the representation range.

Similarly, if \(A[left]+A[right]>K\), for all \(i\ge left\):

\[
A[i]+A[right]\ge A[left]+A[right]>K.
\]

Hence, **right** cannot form a valid pair with any element in the remaining range; we decrement **right**.

If the sum equals \(K\), we have found a valid pair.

### 2.3. Complexity analysis

**left** only increases and **right** only decreases. Each pointer moves at most \(n\) times, and each loop iteration performs a constant number of operations. Therefore:

\[
T(n)=O(n),\qquad S(n)=O(1).
\]

This is linear time once the array is sorted. If the initial input is unsorted and must be sorted first, total time is usually \(O(n\log n)\), not even counting the choice of sorting algorithm and any requirement to preserve original indices.

### 2.4. Example

Given:

\[
A=[1,2,4,6,8,9],\qquad K=10.
\]

- Starting at 1 and 9: sum is 10, pair found.
- If \(K=11\), starting at 1 and 9 gives sum 10 less than 11, increment **left**.
- Then 2 and 9 have sum 11, pair found.

This approach avoids trying all pairs because monotonicity allows eliminating an entire row or column of candidates in the pair space.

## 3. Two pointers moving in the same direction

Not every two-pointer pattern starts at opposite ends. A common pattern has both pointers moving from left to right.

### 3.1. Two sorted sequences

Given two increasing sequences \(A\) and \(B\), with \(n\) and \(m\) elements respectively, we want to merge them into one increasing sequence.

Use **i** for sequence A and **j** for sequence B:

~~~text
i = 0
j = 0
result = empty array

while i < n and j < m:
    if A[i] <= B[j]:
        append A[i] to result
        i = i + 1
    else:
        append B[j] to result
        j = j + 1

while i < n:
    append A[i] to result
    i = i + 1

while j < m:
    append B[j] to result
    j = j + 1
~~~

In each iteration, we pick the smaller of the two unused front elements. Because both sequences are sorted, the chosen element is guaranteed to be no greater than any remaining element in either sequence.

Each element is placed into the result exactly once. Total time is:

\[
O(n+m),
\]

and the result array requires \(O(n+m)\) memory.

### 3.2. Fast and slow

Another pattern uses two pointers moving at different speeds. For example, in a linked list:

~~~text
slow = head
fast = head

while fast != null and fast.next != null:
    slow = slow.next
    fast = fast.next.next

return slow
~~~

After each iteration, **slow** advances one node and **fast** advances two nodes. When **fast** reaches the end of the list, **slow** lies near the middle of the list.

If the list has \(n\) nodes, the number of iterations is \(O(n)\), and auxiliary memory is \(O(1)\). This pattern is useful when finding the middle node without counting the list length beforehand.

### 3.3. Floyd's cycle detection

A linked list may contain a cycle. Use two pointers starting at the head of the list; **slow** takes one step and **fast** takes two steps. If there is a cycle, the two pointers will eventually meet inside the cycle. If there is no cycle, **fast** or **fast.next** will become null.

~~~text
slow = head
fast = head

while fast != null and fast.next != null:
    slow = slow.next
    fast = fast.next.next

    if slow == fast:
        return HAS_CYCLE

return NO_CYCLE
~~~

The algorithm takes \(O(n)\) time and \(O(1)\) auxiliary memory. To prove the cycle-detection part, one can consider the relative position of the two pointers inside the cycle: in each iteration, the directed distance between them changes by one unit modulo the cycle length, so it eventually reaches 0.

The condition **fast != null** must be checked before accessing **fast.next**; checking order is part of program safety.

## 4. What is a sliding window?

A sliding window is a contiguous segment of an array or string, defined by two boundaries. Instead of recomputing a property of the segment from scratch after each shift, we update the state by:

- Adding a new element at the right boundary.
- Removing an old element at the left boundary.
- Maintaining a summary such as sum, count, frequency, or current set of elements.

We often represent the window as a half-open interval:

\[
[left,right),
\]

containing indices from **left** to **right-1**. This notation makes the window length equal to **right-left**, and the window empty when **left == right**.

There are two common categories:

1. **Fixed-size window:** the window length is always \(k\).
2. **Variable-size window:** expands or shrinks to maintain a condition.

## 5. Fixed-size sliding window

### 5.1. Maximum sum of a segment of length k

Given a numeric array \(A\) of \(n\) elements and an integer \(k\), with \(1\le k\le n\), find the maximum sum of a contiguous segment of exactly \(k\) elements.

Directly computing the sum for every segment can take \(O(nk)\). A sliding window keeps the current sum:

~~~text
window_sum = sum(A[0 .. k-1])
best = window_sum

for right = k to n - 1:
    window_sum = window_sum - A[right - k]
    window_sum = window_sum + A[right]
    best = max(best, window_sum)

return best
~~~

When shifting the window one position to the right, we only subtract the old front element and add the new back element. Each step takes \(O(1)\), with \(n-k\) steps, so:

\[
T(n)=O(n),\qquad S(n)=O(1).
\]

### 5.2. Invariant of a fixed window

Before each update, **window_sum** equals the sum of the exact \(k\) elements in the current window.

- Base: the initial sum is computed from \(A[0]\) to \(A[k-1]\).
- Maintenance: removing the old front element and adding the new back element updates the sum accurately for the next window.
- Termination: all windows of length \(k\) have been examined and **best** is the maximum sum.

The invariant helps prove the algorithm misses no segment and never miscomputes a sum.

### 5.3. Example

Given \(A=[2,1,5,1,3,2]\) and \(k=3\).

Window sums:

- \([2,1,5]\): 8.
- \([1,5,1]\): 7.
- \([5,1,3]\): 9.
- \([1,3,2]\): 6.

The result is 9.

## 6. Variable-size sliding window

With a variable window, **right** expands the segment and **left** shrinks the segment when the condition is no longer satisfied. General pattern:

~~~text
left = 0
state = initial_state

for right = 0 to n - 1:
    add A[right] to state

    while left <= right and window is invalid:
        remove A[left] from state
        left = left + 1

    if left <= right:
        update answer using window [left, right]
~~~

This construct usually has two nested loops. However, if **right** increases from 0 to \(n-1\) and **left** only increases, the total number of executions of the while loop body does not exceed \(n\). Hence total time is \(O(n)\), provided each add, remove, and validity check operation costs \(O(1)\).

The "window is invalid" condition must have an appropriate property. When removing the left element, we need to know that shrinking will restore the condition or keep moving closer to a valid window.

## 7. Example: longest segment with sum at most K

Suppose the array contains non-negative integers and we need to find the longest contiguous segment with sum not exceeding \(K\), where \(K\ge0\).

~~~text
left = 0
window_sum = 0
best_length = 0

for right = 0 to n - 1:
    window_sum = window_sum + A[right]

    while window_sum > K:
        window_sum = window_sum - A[left]
        left = left + 1

    best_length = max(best_length, right - left + 1)

return best_length
~~~

### 7.1. Why are non-negative numbers needed?

With non-negative elements, expanding the window to the right never decreases the sum. Removing an element on the left never increases the sum. Therefore, if the sum exceeds \(K\), shrinking from the left is an appropriate way to restore the condition.

If the array contains negative numbers, this monotonicity is lost. For instance, a window whose sum exceeds \(K\) could become valid upon adding a negative number on the right. Conversely, removing a negative element on the left could increase the sum. Thus, the pattern above no longer guarantees finding the longest segment when negative numbers are present.

For data with negative numbers, one may need prefix sums combined with data structures such as a monotonic deque, balanced tree, or another technique depending on the specification.

### 7.2. Invariant and correctness

After the while loop, window \([left,right]\) has sum at most \(K\), or is an empty window if the current element exceeds \(K\).

With non-negative numbers, every starting point smaller than **left** has been eliminated because the sum exceeded \(K\). If a starting point was eliminated during the current **right** iteration, the sum from that point to **right** already exceeded \(K\) right before removing the left element. If it was eliminated in an earlier iteration, the corresponding segment sum back then already exceeded \(K\); extending the right endpoint to the current **right** can only keep the sum the same or increase it because elements are non-negative. Hence, no starting point smaller than **left** produces a valid segment ending at **right**.

Therefore, **right-left+1** is the maximum length of a valid segment ending at **right**. Taking the maximum over all **right** gives the global answer.

### 7.3. Analyzing total iteration count

The for loop runs \(n\) times. Each element is added to **window_sum** once. Pointer **left** only increases, never decreases, and increases at most up to \(n\). Each iteration of while increases **left** by one unit.

Hence, the total number of while body executions across the entire algorithm is at most \(n\), even though one for iteration may make while run many times. Total time is \(O(n)\), auxiliary memory \(O(1)\).

## 8. Example: longest substring without repeating characters

Given a string \(s\) of length \(n\), find the length of the longest contiguous substring containing no repeating characters.

Use window \([left,right]\) and a map **last** storing the most recent index of each character:

~~~text
left = 0
best = 0
last = empty map

for right = 0 to n - 1:
    ch = s[right]

    if ch in last:
        left = max(left, last[ch] + 1)

    last[ch] = right
    best = max(best, right - left + 1)

return best
~~~

When encountering a character that has already appeared in the window, we move **left** past that character's old position. Using max ensures **left** does not step backward to the left if the previous occurrence lies outside the current window.

Each character is traversed once. With a hash table having expected \(O(1)\) operations, expected time is \(O(n)\), and memory is \(O(\min(n,|\Sigma|))\) according to the number of distinct characters stored. If using a fixed-alphabet-size array table, lookups can be \(O(1)\) in that model.

Invariant: the current window contains no repeating characters. When adding a new character, if the character already occurred in the window, moving **left** past the most recent previous position removes the conflict; then the latest position and window length are updated.

## 9. Counting segments instead of finding the longest segment

A sliding window can also count segments satisfying a condition. Given a non-negative integer array and \(K\ge0\), we want to count contiguous segments whose sum does not exceed \(K\).

~~~text
left = 0
window_sum = 0
count = 0

for right = 0 to n - 1:
    window_sum = window_sum + A[right]

    while window_sum > K:
        window_sum = window_sum - A[left]
        left = left + 1

    count = count + (right - left + 1)

return count
~~~

Once the window ending at **right** is validly shrunk, every segment ending at **right** and starting at a position from **left** to **right** is valid. There are exactly **right-left+1** such segments. Adding this count for each **right** counts every segment exactly once by its endpoint.

If the array has negative numbers, this argument no longer holds because sum monotonicity is lost.

With non-negative integers, one can count segments whose sum equals \(K\) using the formula:

\[
\operatorname{exactly}(K)
=\operatorname{atMost}(K)-\operatorname{atMost}(K-1),
\]

where **atMost(K)** is the number of segments with sum at most \(K\). If \(K<0\), take **atMost(K) = 0** because elements are non-negative so no segment has negative sum. The formula relies on all sums being integers: segments with sum at most \(K\) but not at most \(K-1\) are precisely those with sum equal to \(K\). The count can reach \(n(n+1)/2\), so use a sufficiently wide integer type.

## 10. Why is a nested while loop sometimes still O(n)?

Code with a while loop inside a for loop does not necessarily have \(O(n^2)\) complexity. We must count the total number of times the inner loop body runs across the entire program.

Consider:

~~~text
left = 0

for right = 0 to n - 1:
    while left <= right and not valid(left, right):
        left = left + 1
~~~

If **left** never decreases and each iteration of the while loop increases **left** by at least one unit, then:

- The outer loop runs \(n\) times.
- The inner loop runs at most \(n\) times in total, because **left** starts at 0 and does not exceed \(n\).
- Each outer iteration also has a constant checking cost.

Thus total time is \(O(n)\), assuming **valid** has \(O(1)\) cost.

This is amortized analysis or the method of counting total moves. It is not required that every outer iteration run the inner loop only once; what is required is that the total number of runs is linearly bounded.

### 10.1. Proof by charging cost

One can charge each increment of **left** to an element that the pointer just passed over. Each element is passed over only once, so there are at most \(n\) increments of **left**.

Similarly, each increment of **right** corresponds to one new element entering the window, at most \(n\) times. Total steps of the two pointers do not exceed \(2n\), plus constant operations in each iteration.

### 10.2. Proof by potential function

To count iterations of the while loop, a simple potential quantity can be used:

\[
\Phi=left
\]

With **left** initialized to 0, each iteration of the while loop increases \(\Phi\) by exactly 1. Since **left** never decreases and does not exceed \(n\), the potential increases by at most \(n\) in total, so the while loop executes at most \(n\) iterations. The outer loop has \(n\) iterations, so total time is \(O(n)\) if loop body operations have constant cost.

In simple sliding-window problems, counting moves directly is usually clearer and tighter than constructing a complex potential function.

## 11. When is a nested while loop genuinely O(n²)?

If the inner pointer is reset on each outer iteration, it can traverse the same data region many times.

Example:

~~~text
for i = 0 to n - 1:
    j = 0
    while j < n:
        process(A[i], A[j])
        j = j + 1
~~~

For each **i**, **j** runs from 0 to \(n-1\), so there are \(n\) outer iterations and \(n\) inner iterations:

\[
T(n)=n\cdot n=\Theta(n^2).
\]

Another example:

~~~text
for i = 0 to n - 1:
    j = i
    while j < n:
        j = j + 1
~~~

The total iteration count is:

\[
n+(n-1)+\cdots+1
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

Here **j** is re-initialized in terms of **i**, so one cannot use the argument "the pointer increases at most \(n\) times across the entire algorithm."

### 11.1. Checklist rule

When seeing two nested loops, ask:

1. Where does the inner pointer start each time the outer loop runs?
2. Does it continue from its old position or get reset?
3. Does it move in one direction only or can it backtrack?
4. Does each inner iteration reduce a finite quantity?
5. What bounds the total number of reductions of that quantity across the whole program?

If each outer iteration creates a scan of length near \(n\), the total is usually \(O(n^2)\). If pointers pass each element a constant number of times across the whole program, the total is usually \(O(n)\).

## 12. Conditions for using a sliding window

A sliding window is effective when window state can be updated quickly and validity has an appropriate structure.

### 12.1. Monotonicity condition

In the sum-at-most-\(K\) problem with non-negative elements:

- Expanding to the right does not decrease the sum.
- Shrinking from the left does not increase the sum.

Monotonicity allows safely discarding old starting points. With negative numbers, these two properties no longer hold.

### 12.2. Updatable properties

A window can maintain:

- Sum of elements.
- Product or maximum/minimum value under suitable conditions.
- Occurrence count of each character.
- Number of distinct elements.
- Number of elements satisfying a condition.

If updating state takes \(O(\log n)\) instead of \(O(1)\), total time can be \(O(n\log n)\), even if each pointer passes through the sequence only once.

For example, finding the maximum of every window of length \(k\) can use a monotonic deque to achieve \(O(n)\), yet the deque structure must be analyzed separately: each index is added and removed at most once.

### 12.3. Validity condition must be checked at the right time

A common pattern is adding the right element, then shrinking until the window is valid. However, some problems require a non-empty window, or require handling cases separately when a single element already violates the condition.

One must clearly determine whether the segment under consideration is \([left,right]\) or \([left,right)\), whether an empty window is valid, and whether the answer is updated before or after the while loop.

## 13. Common mistakes

- **Assuming two nested loops are always \(O(n^2)\).** One must count total inner loop body executions.
- **Assuming using two pointers is always \(O(n)\).** If pointers backtrack or reset multiple times, running time can be higher.
- **Applying a sum window to arrays with negative numbers without proving monotonicity.** When negative numbers exist, shrinking rules are no longer guaranteed.
- **Forgetting the sorted condition.** Two pointers for pair sums rely on ascending order; if the array is unsorted, sorting cost must be included or another method used.
- **Failing to update state when shifting the window.** Sums, frequencies, or distinct counts can become wrong if entering/leaving elements are missed.
- **Using a character's old position without taking the maximum with the current boundary.** The left boundary can slip back before the current window; use max to keep the boundary monotonic.
- **Out-of-bounds access.** Check index bounds and null nodes before reading elements.
- **Ignoring auxiliary structure update costs.** Two pointers only guarantee the number of moves; operations on maps, heaps, or trees can add extra time.
- **Confusing processing time with preprocessing time.** If sorting or indexing beforehand is required, add that cost to the total.

## 14. Procedure for analyzing a two-pointer algorithm

When designing or evaluating an algorithm, follow these steps:

1. **Determine the data domain.** Is the array sorted? Can elements be negative? Is the data an array, string, or linked list?
2. **Clearly define both pointers.** What position does each pointer indicate and which elements belong to the current segment?
3. **State the invariant.** What property must the window or search space satisfy before and after each iteration?
4. **Prove the movement rule.** Why does incrementing or decrementing a pointer not miss the answer?
5. **Determine monotonicity.** Do pointers only advance in one direction? Can they backtrack or reset?
6. **Count total moves.** At most how many times is each element added, removed, or examined?
7. **Compute auxiliary operation costs.** How much does updating a map, deque, tree, or other structure cost?
8. **Compute memory.** Are a result array, frequency table, or auxiliary deque needed?
9. **State applicability conditions.** If conditions such as "non-negative array" or "sorted sequence" are violated, is the algorithm still correct?

## 15. Self-check exercises

1. Given an increasing array and needing to find two elements summing to \(K\), why can we increment the left pointer if the current sum is less than \(K\)?
2. How much time is needed to merge two sorted sequences of lengths \(n\) and \(m\)?
3. A fixed window has length \(k\). Why can the sum be updated in \(O(1)\) when shifting the window by one position?
4. Why does the sliding-window algorithm for finding the longest segment with sum at most \(K\) require the assumption of non-negative elements?
5. In the non-repeating substring algorithm, why must the left boundary be updated to the larger of the current boundary and the position after the old occurrence?
6. A for loop runs \(n\) times and an inner while loop increments a monotonic pointer from 0 to \(n\). What is the maximum total number of while body iterations?
7. Code sets **j = 0** at the start of each for **i** iteration, then runs **j** up to \(n-1\). What is the complexity?
8. If each pointer move requires updating a balanced tree in \(O(\log n)\), what can the total time of two pointers be?
9. How much auxiliary memory does Floyd's cycle detection use?
10. When should prior sorting cost be added to the analysis of a two-pointer algorithm?

**Suggested answers**

1. Because the sequence is increasing, the left element plus any remaining element does not exceed the current sum; if the current sum is already less than \(K\), the left pointer cannot form a solution with any element in the domain.
2. \(O(n+m)\), because each element is placed into the result once.
3. Subtract the old front element and add the new back element; only two updates are needed.
4. Because non-negative numbers make the sum non-decreasing when expanding and non-increasing when shrinking from the left; negative numbers break monotonicity.
5. So as not to move the left boundary backward when the old position lies outside the current window, ensuring the window still only moves forward.
6. At most \(n\) increments, because the pointer only increases and does not exceed \(n\).
7. \(\Theta(n^2)\), because the inner loop runs nearly \(n\) times for each outer iteration.
8. \(O(n\log n)\), if there are \(O(n)\) total moves and each tree update costs \(O(\log n)\).
9. \(O(1)\) auxiliary memory, because only a fixed number of pointers are used.
10. When the input data is not yet sorted and the correctness of the two-pointer rule depends on ordering; sorting usually costs \(O(n\log n)\).

## 16. Takeaways

Two pointers and sliding windows are traversal-organization techniques, not automatic complexity guarantees. They achieve linear time when each pointer moves monotonically and the total number of element additions, removals, or inspections is bounded by a constant times \(n\). A while loop nested inside a for loop can still run \(O(n)\) times in total if the inner pointer is not reset; if it re-scans the entire sequence on each outer iteration, the cost can be \(O(n^2)\).

Before using these techniques, identify data conditions, window invariants, why pointer movement is safe, and state update costs. In particular, sum-based windows usually rely on non-negative elements, while opposite-end two pointers for pair sums rely on sorted arrays. Stating assumptions clearly and counting total moves will help prove both correctness and complexity.
