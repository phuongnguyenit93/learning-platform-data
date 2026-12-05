# Comparison lower bound for finding the maximum element

Given a sequence of \(n\) elements with keys comparable under a total order. The maximum-finding problem requires returning an element whose key is no smaller than the key of any remaining element. In a model allowing only comparisons between two keys, every correct algorithm in the worst case requires at least \(n-1\) comparisons when \(n\geq1\). A linear scan uses exactly \(n-1\) comparisons, so this lower bound is tight and the scan algorithm is optimal with respect to comparison count.

The core argument relies on candidates that can still be the maximum. Initially all \(n\) elements can be the maximum. A comparison between two candidates only proves that the smaller element cannot be the maximum; the winning element can still be the maximum. Thus, each comparison eliminates at most one candidate. To leave exactly one candidate certified as the maximum, at least \(n-1\) candidates must be eliminated.

This lesson belongs to the **Lower Bounds** chapter of the course on analyzing correctness, time, and memory of algorithms. The course combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also covers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, the learner can:

- State the comparison model for the maximum-finding problem.
- Prove the \(n-1\) lower bound by counting undefeated candidates.
- Interpret the proof using an adversary and decision trees.
- Design a scan algorithm achieving exactly \(n-1\) comparisons.
- Distinguish comparison count from overall running time.
- Identify assumptions on distinct keys, total order, and input size.
- Use lower bounds to evaluate the optimality of an algorithm.

## 1. Problem statement

Given a sequence:

\[
A=(a_1,a_2,\ldots,a_n)
\]

Each element has a key \(key(a_i)\). We need to find an index \(j\) such that:

\[
key(a_j)\geq key(a_i)
\quad\text{for all }1\leq i\leq n
\]

If keys are distinct, the maximum element is unique. If duplicate keys exist, any element whose key equals the maximum value can be returned.

In this lesson, we consider \(n\geq1\). If \(n=0\), an empty sequence has no maximum element; the algorithm must report an empty state or handle it according to a separate specification. If \(n=1\), the sole element is the maximum and no comparisons are needed.

### 1.1. The comparison model

The comparison model assumes the algorithm can:

- Read and hold the input elements.
- Pick two elements \(a_i,a_j\) and ask which key is larger.
- Use outcomes of earlier comparisons to decide the next comparison.
- Return the index of the maximum element.

Each comparison between two keys has unit cost. The algorithm is not permitted to directly exploit numeric encodings, bit operations, value-domain lookup tables, or other special key structures.

This model fits when keys are general objects supporting only comparisons, such as strings, dates/times, records ordered by a priority field, or objects with a comparator function.

### 1.2. Goal of the lower bound

We want to prove that every correct algorithm in the comparison model requires at least:

\[
\boxed{n-1}
\]

comparisons.

This is a lower bound on the worst-case number of comparisons. It does not assert that every input forces the algorithm to perform exactly \(n-1\) comparisons; an implementation can stop early if a specification or side information permits. The bound states that no general comparison algorithm guarantees using fewer than \(n-1\) comparisons for all inputs with distinct keys.

## 2. Linear scan algorithm

A simple algorithm maintains the largest element seen in the prefix of the sequence:

~~~text
FIND-MAX(A, n):
    if n == 0:
        report "no maximum"
        return NONE

    currentMax = A[0]

    for i = 1 to n - 1:
        if A[i] > currentMax:
            currentMax = A[i]

    return currentMax
~~~

The algorithm performs one comparison for each element from position 1 to position \(n-1\). Therefore:

\[
C(n)=n-1
\]

for \(n\geq1\).

Running time measured by comparison count is:

\[
T(n)=\Theta(n)
\]

Auxiliary memory is \(O(1)\), if storing only the current maximum element or index.

## 3. Correctness proof of the scan algorithm

We use a loop invariant:

> After finishing processing index \(i\), the element currentMax is the maximum element in the segment \(A[0..i]\).

### 3.1. Initialization

Before the loop, currentMax equals \(A[0]\). The processed segment contains only one element, so that element is trivially the maximum in the segment.

### 3.2. Maintenance

Suppose before the iteration at index \(i\), currentMax is the maximum element in \(A[0..i-1]\).

We compare \(A[i]\) with currentMax:

- If \(A[i]\) is larger, update currentMax to \(A[i]\). Then the new element is larger than all previous elements.
- If \(A[i]\) is not larger, keep currentMax unchanged. The maximum element in the old segment remains the maximum after adding \(A[i]\).

Thus, the invariant continues to hold for the segment \(A[0..i]\).

### 3.3. Termination

When the loop finishes, every element from \(A[0]\) to \(A[n-1]\) has been processed. By the invariant, currentMax is the maximum element of the entire sequence. The algorithm returns the correct result.

## 4. Proving the lower bound via undefeated candidates

We call an element an **undefeated candidate** if up to the current moment no comparison has proved it smaller than another element.

Initially no comparisons have occurred, so every element is a candidate:

\[
|\mathcal C_0|=n
\]

where \(\mathcal C\) is the set of undefeated candidates.

When comparing two elements:

- If both are candidates, the outcome shows one element is smaller and eliminates that element from the candidate set.
- If one element has already lost earlier, comparing with it cannot eliminate any additional undefeated candidate.
- If both elements have already lost, the comparison also does not reduce the number of candidates.

Therefore, one comparison eliminates at most one undefeated candidate:

\[
|\mathcal C_{t+1}|\geq|\mathcal C_t|-1
\]

To determine the maximum element with certainty, only one candidate may remain at the end:

\[
|\mathcal C_{\text{final}}|=1
\]

Initially there are \(n\) candidates and each comparison reduces the number of candidates by at most one. Hence at least \(n-1\) comparisons are needed:

\[
n-C\leq1
\]

or:

\[
\boxed{C\geq n-1}
\]

This is a lower bound for every correct algorithm in the comparison model on inputs with distinct keys.

### 4.1. Why do two undefeated candidates prevent the algorithm from stopping?

Suppose two candidates \(x\) and \(y\) remain, neither having ever lost in a comparison. The observed outcomes prove neither \(x<y\) nor \(y<x\).

We can choose values consistent with all prior comparison outcomes such that \(x\) is larger than all other elements. We can also choose another consistent value assignment such that \(y\) is larger than all other elements. Because both cases are compatible with the information the algorithm has gathered, the algorithm cannot yet know whether to return \(x\) or \(y\).

Therefore, a correct algorithm cannot terminate while at least two undefeated candidates remain.

## 5. Adversary perspective

The proof can be interpreted via an adversary answering the algorithm's comparisons.

The adversary maintains the set of elements that have not yet lost. When the algorithm compares two undefeated elements, the adversary chooses an outcome consistent with a total order in which the winner is larger than the loser. The losing element is eliminated from the candidate set; the winning element can still be the maximum.

If the algorithm compares a candidate with an element that has already lost, the adversary can answer according to a compatible order without losing any additional candidate. Each comparison still eliminates at most one candidate.

The adversary can maintain at least:

\[
n-t
\]

candidates after \(t\) comparisons. If \(t<n-1\), at least two candidates remain. The algorithm does not yet have enough information to determine the maximum.

The adversary argument does not need to know in advance which pair the algorithm will compare. It answers adaptively at each comparison, while preserving consistency of outcomes with at least one valid key order.

## 6. Decision tree perspective

A comparison algorithm can be represented by a decision tree:

- Each internal node is a comparison between two keys.
- Each outgoing branch corresponds to a comparison outcome.
- Each leaf is a conclusion the algorithm can return.

With distinct keys, the maximum element can be any one of the \(n\) elements. The decision tree must distinguish these possibilities.

Merely counting leaves yields a weak bound:

\[
2^h\geq n
\quad\Rightarrow\quad
h\geq\log_2 n
\]

for a binary tree of height \(h\). This bound is insufficient to prove \(n-1\), because it only counts the number of outcomes to distinguish.

The undefeated-candidate argument adds the special structure of the maximum-finding problem: every non-maximum element must have at least one losing witness. Each comparison creates a witness for at most one element. There are \(n-1\) non-maximum elements, so at least \(n-1\) comparisons are needed.

This is an example showing that leaf counting in a decision tree does not always yield the strongest bound. One must exploit the structure of what information a comparison can provide.

## 7. The lower bound is tight: an algorithm achieving \(n-1\)

We now have two results:

- Every correct comparison algorithm needs at least \(n-1\) comparisons in the worst case.
- The linear scan algorithm finds the maximum in exactly \(n-1\) comparisons.

Therefore:

\[
\boxed{C_{\min}(n)=n-1}
\]

This is the exact optimal number of comparisons, not merely the same asymptotic order.

For \(n\geq2\):

\[
C_{\min}(n)=\Theta(n)
\]

The scan algorithm is optimal in the comparison model under the comparison-count criterion.

### 7.1. Example with eight elements

For \(n=8\), the scan algorithm requires:

\[
8-1=7
\]

comparisons.

The lower bound also requires at least 7 comparisons. No comparison algorithm can guarantee finding the maximum of eight distinct keys in 6 comparisons or fewer.

## 8. Interpretation table by input size

| Number of elements \(n\) | Lower bound | Scan algorithm comparisons |
|---:|---:|---:|
| 1 | 0 | 0 |
| 2 | 1 | 1 |
| 3 | 2 | 2 |
| 8 | 7 | 7 |
| 100 | 99 | 99 |
| 1.000.000 | 999.999 | 999.999 |

At every size \(n\geq1\), the scan algorithm achieves the exact lower bound.

## 9. Why cannot group comparisons use fewer?

In the basic comparison model, one comparison takes two keys and returns the relation between them. The result only proves the smaller element cannot be the maximum. Even though a comparison can help deduce many order relations via transitivity, it still creates at most one new direct loser.

For example:

\[
a>b,\qquad b>c
\]

From this we deduce \(a>c\), yet element \(c\) was already eliminated when compared with \(b\); the second comparison does not eliminate any undefeated candidate other than \(c\). To prove both \(b\) and \(c\) are not the maximum, two distinct losers are needed and hence two appropriate comparison outcomes are needed.

If hardware supports taking the maximum of a vector in a single SIMD instruction, that instruction can execute multiple hardware comparisons in parallel. Then the counting unit is no longer a scalar comparison. The \(n-1\) lower bound still speaks about the total number of binary comparison relations needed in the defined model; wall-clock time can differ when multiple comparisons run concurrently.

## 10. Duplicate keys

Lower bound proofs usually assume distinct keys so that the loser in a comparison is unambiguously defined. This is a sufficient assumption for a worst-case lower bound: the algorithm must also handle inputs where all keys are distinct.

If keys can repeat:

- A comparison can return equality.
- Multiple elements can simultaneously attain the maximum value.
- The algorithm can return any element in the maximum group.

Equality cases do not make the scan algorithm require more than \(n-1\) comparisons. And to prove a worst-case lower bound, it suffices to consider the input subset with distinct keys. Because the algorithm must be correct on that subset as well, the \(n-1\) bound still applies.

If the problem requires returning all positions with the maximum value, the specification has changed. The algorithm must identify the maximum and also find every element equal to the maximum; bounds and comparison counts need to be analyzed under the new requirement.

## 11. Finding the maximum value versus finding the maximum index

Two common ways to return the result:

- Return the maximum value.
- Return the index or reference to the maximum element.

In the comparison model, the scan algorithm can store the index `bestIndex` instead of copying the value. The number of comparisons remains \(n-1\), and auxiliary memory remains \(O(1)\).

If elements are large records, storing the index can reduce data copying cost. However, key reads and element accesses must be accounted for under the specific memory model.

## 12. Comparison-count lower bound and time lower bound

If each comparison has constant cost, a lower bound on comparison count implies a time lower bound:

\[
T(n)=\Omega(n)
\]

The scan algorithm has \(n-1\) comparisons and linear auxiliary operations, so:

\[
T(n)=\Theta(n)
\]

However, the two statements are not completely synonymous:

- The comparison lower bound measures how many times the algorithm asks to compare two keys.
- The time lower bound measures total work in the machine model, which may include reading data, memory access, loop control, and writing results.

In a model where comparisons do not have constant cost, such as comparing two long strings, total time depends on key length and the number of characters that must be inspected. The \(n-1\) bound remains a bound on comparator calls, yet does not fully describe character-level cost.

## 13. The input must be examined completely

For general keys, an algorithm cannot skip an unchecked element and still guarantee finding the maximum. An uncompared element could have a value larger than every element examined so far.

For the scan algorithm, every element after the first is compared with the current maximum once. The first element serves as the initial baseline and does not need to be compared with itself.

If data resides on disk or arrives from a stream:

- Every element may have to be read to rule out the possibility that it is larger than the current maximum.
- The comparison-count lower bound remains \(n-1\) in the comparison model.
- The I/O lower bound depends on block size, storage layout, and sequential reading capability.

One should not deduce the number of disk reads solely from comparison count if the I/O model has not been defined.

## 14. Can finding the maximum be parallelized?

An algorithm can divide the sequence into groups, find local maxima, and then compare local maxima. This creates a tree structure and can reduce dependency depth (span).

For example, if splitting into pairs:

1. Compare elements pairwise.
2. Keep the winner of each pair.
3. Repeat on the winning elements.

When \(n\) is a power of 2, the number of rounds is \(\log_2 n\). Comparisons in the same round can run in parallel, yet the total number of comparisons remains:

\[
\frac n2+\frac n4+\cdots+1=n-1
\]

If \(n\) is not a power of 2, elements can be paired level by level with an odd element carried forward to the next level; total comparisons remain \(n-1\).

Therefore:

- **Work:** total number of comparisons is \(n-1=\Theta(n)\).
- **Span:** with a balanced tree, the number of comparison rounds is \(\Theta(\log n)\).
- **Number of processors:** given enough resources, a level can run many comparisons concurrently.

Parallelization reduces time along the critical path; it does not eliminate the lower bound on total comparisons in the binary model.

## 15. Distinguishing finding the maximum from finding the two largest elements

Finding one maximum element needs \(n-1\) comparisons. If required to find the second-largest element as well, the problem is harder because one must identify the elements that lost directly to the maximum.

A tournament-style algorithm can record the list of opponents defeated by the ultimate winner. The second-largest element must be the largest element in that list of opponents.

With a balanced tournament and \(n\) a power of 2, the maximum has defeated \(\log_2 n\) opponents. Finding the second largest requires an extra \(\log_2 n-1\) comparisons after finding the maximum. Total number of comparisons is:

\[
n-1+\log_2 n-1
\]

This extension shows that changing output requirements can change the lower bound. One must not use the \(n-1\) bound of single-maximum finding to conclude for multi-rank finding problems.

## 16. When is the comparison bound not the whole story?

Some key domains have structure allowing information outside comparisons:

- Keys are integers in a small range, allowing marker tables or direct structures.
- Data is already preprocessed or has metadata guaranteeing one element is the maximum.
- Hardware has vector operations processing multiple lanes simultaneously.
- Data is organized as a tree already having the maximum at the root node.

In these cases, the input model or cost unit has changed. The \(n-1\) bound applies to the general problem in the comparison model, not as a law for every data representation and every piece of hardware.

Even without using comparisons, if an algorithm must read an arbitrary sequence lacking metadata, it still needs to inspect enough information not to miss a maximum element. Time or I/O bounds for the data-reading requirement must be proved in the corresponding model.

## 17. Procedure for proving a lower bound

When analyzing a problem using a lower bound, one can follow this sequence:

1. Specify the exact output to return.
2. State the computation model, here binary comparisons between two keys.
3. Identify the input possibilities the algorithm must distinguish.
4. Choose a progress quantity, here the number of undefeated candidates.
5. Prove each operation changes that quantity by only a bounded amount.
6. Determine the stopping condition necessary for the algorithm to be correct.
7. From initial and final states, deduce the minimum number of operations.
8. Find an algorithm achieving the bound to prove tightness.
9. Check assumptions such as distinct keys, total order, and comparator cost.
10. Distinguish comparison-count bounds from bounds on time, memory, and I/O.

For maximum finding, the appropriate quantity is the number of undefeated candidates. It starts at \(n\), must end at 1, and each comparison eliminates at most one candidate.

## 18. Common mistakes

- **Using the \(\Omega(\log n)\) bound from decision tree leaf counting and stopping there.** That bound is too weak for maximum finding; one must exploit the number of elements that must lose.
- **Assuming one comparison eliminates two candidates.** For two compared candidates, only the loser is eliminated; the winner can still be the maximum.
- **Forgetting to show an algorithm matching the bound.** A lower bound only gives a limit; an algorithm with \(n-1\) comparisons is needed to conclude optimality.
- **Confusing the worst-case lower bound with every input.** Some inputs can be handled with fewer comparisons if side information exists.
- **Not stating the comparison model.** The \(n-1\) bound does not automatically apply to models exploiting bits, key domains, or vector operations.
- **Ignoring cases \(n=0\) and \(n=1\).** An empty sequence has no maximum; one element needs 0 comparisons.
- **Assuming parallelization reduces total work.** A tournament tree still uses \(n-1\) total comparisons, even though span drops to \(O(\log n)\).
- **Applying the single-maximum bound to finding multiple ranks.** Different outputs may require extra comparisons.
- **Treating one comparator call as always constant time.** Comparing strings or large keys may depend on representation size.
- **Confusing comparison count with data reads or I/O count.** Those quantities require separate models.

## 19. Practice exercises

**Exercise 1.** A comparison algorithm has performed 6 comparisons on 10 elements with distinct keys. By the undefeated-candidates argument, at least how many candidates can still be the maximum?

**Suggested answer:** Initially there are 10 candidates. Each comparison eliminates at most one candidate, so after 6 comparisons at least \(10-6=4\) undefeated candidates remain. The algorithm cannot yet certify one element as the maximum.

**Exercise 2.** Prove the left-to-right scan algorithm uses exactly \(n-1\) comparisons when \(n\geq1\).

**Suggested answer:** The first element is assigned as the current maximum without any comparison. Each of the \(n-1\) remaining elements is compared once with the current maximum. Total comparisons are \(n-1\).

**Exercise 3.** A tournament tree finds the maximum of 16 elements. What is the total number of comparisons? If comparisons at the same level run in parallel, how many rounds are there?

**Suggested answer:** Total work is \(16-1=15\) comparisons. A balanced tree has \(\log_2 16=4\) levels, so span in rounds is 4.

**Exercise 4.** Why does the \(\Omega(\log n)\) bound from decision tree leaf counting fail to prove the \(\Omega(n)\) bound for maximum finding?

**Suggested answer:** Leaf counting uses only the fact that there are \(n\) possibilities for the maximum element, yielding a \(\log_2 n\) bound. It does not exploit that every non-maximum element must lose at least one comparison and each comparison creates at most one new loser. Counting candidates or losing witnesses yields the \(n-1\) bound.

## Conclusion

In the comparison model with \(n\) distinct keys, each comparison can eliminate at most one undefeated candidate from being the maximum element. Initially there are \(n\) candidates and at termination only one may remain, so every correct algorithm requires at least \(n-1\) comparisons in the worst case. The linear scan algorithm uses exactly \(n-1\) comparisons, thus matching the lower bound and achieving exact optimality in comparison count. When interpreting the result, preserve the comparison model, input assumptions, and distinguish total work from time, span, memory, or I/O cost.
