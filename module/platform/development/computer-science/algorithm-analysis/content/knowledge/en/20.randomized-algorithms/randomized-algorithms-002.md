# Las Vegas: guaranteed correctness with random running time

A Las Vegas algorithm uses random choices during execution, yet the result it returns is always correct. Randomness affects the execution path and running time without reducing the reliability of the answer. One run may be fast and another slow; therefore, we describe performance using the random variable \(T(x,R)\), where \(x\) is a fixed input and \(R\) represents the random choices.

Randomized Quicksort is a quintessential example. The algorithm chooses a pivot randomly, but regardless of which pivot is chosen, partitioning and the recursive calls still sort correctly. The expected running time on a fixed input is \(\Theta(n\log n)\), while a very bad sequence of pivot choices can still cause the time to reach \(\Theta(n^2)\). This is the core point of Las Vegas: guaranteed correctness is separated from execution time.

This lesson belongs to the **Randomized Algorithms** chapter of the course on analyzing algorithm correctness, time, and space. The course uses asymptotic notation, loop analysis, recurrences, amortized and probabilistic analysis, while also examining lower bounds, hardness, parallel algorithms, I/O costs, and empirical measurement. After this lesson, the learner can:

- Define a Las Vegas algorithm and model its running time using a random variable.
- Distinguish the correctness guarantee of Las Vegas from the error probability of Monte Carlo.
- Distinguish expectation over random choices from average over an input distribution.
- Analyze randomized Quicksort using an expectation recurrence and number of comparisons.
- Distinguish expected time from the worst-case bound of a single run.
- Read and use simple probability bounds for running time.
- Identify the roles of fixed-input assumptions, random number generators, and adversary models.

## 1. Where does randomness lie in an algorithm?

A deterministic algorithm always makes the same decisions when given the same input and the same initial state. A randomized algorithm can draw samples, pick a random index, shuffle data, or use a structure built with random choices.

We model:

- \(x\): input to the algorithm.
- \(R\): sequence of random bits or random draw outcomes.
- \(A(x;R)\): an execution of the algorithm on input \(x\) with random choices \(R\).
- \(T(x;R)\): running time of that execution.
- \(Y(x;R)\): result returned by the algorithm.

With input \(x\) held fixed, changing \(R\) can change the number of steps, the branches taken, or intermediate structures. Las Vegas guarantees that every returned result satisfies the problem specification; what varies between runs is the execution cost.

A Las Vegas algorithm needs the following properties:

1. **Correctness:** if the algorithm returns a result, that result is correct for the input.
2. **Termination:** the algorithm terminates with probability 1 under the probability model under consideration.
3. **Finite expected time:** in standard performance analysis, the expected running time is finite.

Some definitions allow probability-0 random sequences that cause the algorithm not to terminate. What matters is that the probability of non-termination is 0 and the expected time must be clearly stated. In practical implementations, pseudorandom number generators and resource limits must also be considered.

## 2. Las Vegas and Monte Carlo

The two common families of randomized algorithms differ in where the risk is placed:

| Property | Las Vegas | Monte Carlo |
|---|---|---|
| Result when returned | Always correct | May be wrong with bounded probability |
| Main random quantity | Time or number of steps | Correctness of the result |
| Analysis objective | Expected time, distribution tail | Error probability and time |
| Typical example | Randomized Quicksort | Miller–Rabin primality test with a finite number of rounds |

In Las Vegas, a slow run still returns the correct answer. In Monte Carlo, a run may be very fast, but the answer has a nonzero error probability.

### 2.1. Why is randomized Quicksort Las Vegas?

Quicksort picks a pivot, partitions the elements into those smaller than and larger than the pivot, and recursively sorts the two parts. For any pivot, if partitioning is correct and the recursive calls sort properly, the final result is still ordered.

A bad pivot only makes the two subproblems unbalanced, increasing the time. It does not cause the algorithm to return an incorrect order.

### 2.2. A randomized check is not necessarily Las Vegas

If an algorithm samples a few elements and then concludes a property without full verification, it can reach an incorrect conclusion. In that case, the algorithm may belong to Monte Carlo.

To turn a trial procedure into a Las Vegas algorithm, a deterministic and sufficiently strong verifier is needed to confirm every accepted result. If the verifier can only detect some errors or also has an error probability, the Las Vegas guarantee is not established.

## 3. Expected time on a fixed input

For a fixed input \(x\), the time \(T(x;R)\) is a random variable determined by \(R\). The expected time is:

\[
\mathbb{E}_R[T(x;R)]
=\sum_r \Pr(R=r)\,T(x;r)
\]

in the case where \(R\) has a discrete domain. For continuous random variables, the sum is replaced by an integral.

A commonly desired guarantee is:

\[
\max_{x\in\mathcal I_n}
\mathbb{E}_R[T(x;R)]
=O(f(n))
\]

where \(\mathcal I_n\) is the set of inputs of size \(n\). This formula means: for every input of size \(n\), take the expectation over the algorithm's randomness, and then consider the most unfavorable input. This is the worst-case expected time bound over inputs.

Do not confuse that formula with:

\[
\mathbb{E}_{X,R}[T(X;R)]
\]

where \(X\) is also a random variable following an input distribution. The second expression depends on the input distribution and is a form of average-case analysis over inputs.

### 3.1. Fixed-input example

An array already sorted in ascending order is still a fixed input. Randomized Quicksort picks a pivot randomly from the current positions. Because the pivot is not forced to be the first or last element, the expected time remains \(\Theta(n\log n)\) on a sorted array.

Deterministic Quicksort that always picks the first element as the pivot can run in \(\Theta(n^2)\) on that exact same input. Randomization changes the distribution of runs without requiring the assumption that the user provides random data.

## 4. Randomized Quicksort

Quicksort sorts the subarray \(A[lo..hi]\) by picking a pivot, partitioning the subarray, and handling both sides.

Pseudocode:

~~~text
RANDOMIZED-QUICKSORT(A, lo, hi):
    if lo >= hi:
        return

    p = random integer from lo to hi
    swap A[p] with A[hi]
    q = PARTITION(A, lo, hi)

    RANDOMIZED-QUICKSORT(A, lo, q - 1)
    RANDOMIZED-QUICKSORT(A, q + 1, hi)
~~~

The partition procedure uses the pivot at the end of the subarray, moves elements less than or equal to the pivot to one side, and places the pivot in its final position in the sorted order.

If the keys are distinct, the pivot is chosen uniformly from \(n\) elements so each element has probability \(1/n\) of becoming the pivot. After partitioning, the pivot no longer belongs to either subproblem.

For data with many duplicate keys, an appropriate partitioning rule must be specified, usually three-way partitioning: less than, equal to, and greater than the pivot. An unsuitable two-way partition can produce severely unbalanced subarrays when many keys are equal. Whichever method is used, the correctness of partitioning must be proved separately.

## 5. Correctness independent of the pivot

Suppose the input subarray to be sorted is \(A[lo..hi]\). After partitioning, the pivot \(p\) lies at position \(q\), and:

- Every element to the left of the pivot is no greater than the pivot.
- Every element to the right of the pivot is no smaller than the pivot.
- The two subarrays contain exactly the remaining elements, without losing or duplicating elements.

If the two recursive calls sort the two subarrays correctly, the result of the left subarray precedes the pivot and the result of the right subarray follows the pivot. Concatenating these three parts produces a sorted subarray.

The base case is a subarray with at most one element, which is already ordered. Induction on the subarray length proves Quicksort is correct.

The key point is that the argument does not assume the pivot must lie near the median. The pivot can be the smallest or largest element; in that case performance is poor, yet the partition conditions and correctness still hold.

## 6. Time recurrence conditioned on the pivot

Assume the keys are distinct and the current subarray has \(n\) elements. If the pivot has rank \(r\), with \(r\) ranging from 0 to \(n-1\), the two subarrays have sizes:

\[
r\quad\text{and}\quad n-1-r
\]

Partitioning takes \(\Theta(n)\). If \(T(n)\) is the expected time on a fixed input with \(n\) elements, since the pivot is uniformly random:

\[
T(n)=
\frac1n\sum_{r=0}^{n-1}
\left(T(r)+T(n-1-r)\right)
+cn
\]

with \(T(0)=T(1)=\Theta(1)\) and \(c>0\) being the constant partitioning cost per element.

Because the two sums have the same indices in reverse order:

\[
T(n)=
\frac2n\sum_{r=0}^{n-1}T(r)+cn
\]

This is an expectation recurrence. We cannot choose a fixed subproblem size such as \(n/2\), because the actual sizes depend on the random pivot.

## 7. Solving the expectation recurrence by expansion

From:

\[
T(n)=\frac2n\sum_{r=0}^{n-1}T(r)+cn
\]

multiply both sides by \(n\):

\[
nT(n)=2\sum_{r=0}^{n-1}T(r)+cn^2
\]

Write the analogous formula for \(n-1\):

\[
(n-1)T(n-1)
=2\sum_{r=0}^{n-2}T(r)+c(n-1)^2
\]

Subtract the second equation from the first equation:

\[
nT(n)-(n-1)T(n-1)
=2T(n-1)+c(2n-1)
\]

Rearranging:

\[
nT(n)=(n+1)T(n-1)+c(2n-1)
\]

Divide by \(n(n+1)\):

\[
\frac{T(n)}{n+1}
=\frac{T(n-1)}n
+c\frac{2n-1}{n(n+1)}
\]

The sum of the terms on the right-hand side forms a harmonic sum. Since:

\[
H_n=\sum_{i=1}^{n}\frac1i
=\Theta(\log n)
\]

it follows that:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

The result shows that the expected time of randomized Quicksort is \(O(n\log n)\), while the \(\Omega(n\log n)\) lower bound comes from the algorithm partitioning across levels and having to process the elements. Therefore the expected order is \(\Theta(n\log n)\).

## 8. Analysis by number of comparisons

There is another, often more intuitive perspective. Label the elements in ascending order:

\[
z_1<z_2<\cdots<z_n
\]

Consider the pair \(z_i,z_j\), with \(i<j\). These two elements are compared with each other in Quicksort if and only if one of them becomes the first pivot in the set:

\[
\{z_i,z_{i+1},\ldots,z_j\}
\]

If an element between \(z_i\) and \(z_j\) is chosen first, it splits the two elements into two different subproblems; then \(z_i\) and \(z_j\) will never be compared directly.

Each element in the set above has an equal probability of becoming the first pivot. There are \(j-i+1\) elements, of which the two endpoints are \(z_i,z_j\). Therefore:

\[
\Pr(z_i\text{ is compared with }z_j)
=\frac{2}{j-i+1}
\]

Let \(X_{ij}\) be the indicator variable equal to 1 if that pair is compared, and 0 otherwise. The total number of comparisons is:

\[
X=\sum_{1\leq i<j\leq n}X_{ij}
\]

By linearity of expectation:

\[
\mathbb E[X]
=\sum_{1\leq i<j\leq n}\mathbb E[X_{ij}]
=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}
\]

Grouping by distance \(d=j-i\):

\[
\mathbb E[X]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
\]

Simplifying:

\[
\mathbb E[X]=2(n+1)H_n-4n
=\Theta(n\log n)
\]

Therefore, the expected number of comparisons is also \(\Theta(n\log n)\).

## 9. Worst-case time is still quadratic

If the pivot is always the smallest or largest element of the current subarray, one side has \(n-1\) elements and the other side is empty. The recurrence becomes:

\[
T_{\text{worst}}(n)
=T_{\text{worst}}(n-1)+cn
\]

Expanding:

\[
T_{\text{worst}}(n)
=c(n+(n-1)+\cdots+2)+O(1)
=\Theta(n^2)
\]

Randomization does not eliminate the possibility of a bad pivot sequence. It makes such a choice sequence rarer when pivots are chosen uniformly and independently of the data order.

For a fixed input with distinct keys, a specific pivot ordering can still occur. Therefore, one must not state that randomized Quicksort has an \(O(n\log n)\) worst-case bound for every run.

## 10. Expectation does not mean every run is fast

Suppose the expected time is \(cn\log n\). That does not prevent some runs from taking time close to \(n^2\). Slow runs can be rare enough that they still do not push the expectation above order \(n\log n\).

When reporting a Las Vegas algorithm, one should state at least:

- The worst-case bound of a single run.
- The expected time on a fixed input.
- The probability condition used to take the expectation.
- If available, the probability that the time exceeds a specific threshold.

A single expected value does not fully describe system latency if the application is sensitive to tail cases.

## 11. Tail probability and Markov's inequality

For a non-negative random variable \(T\) with finite expectation, Markov's inequality gives:

\[
\Pr(T\geq a)\leq\frac{\mathbb E[T]}a
\]

for all \(a>0\).

If we know:

\[
\mathbb E[T]\leq cn\log n
\]

then for \(k>0\):

\[
\Pr(T\geq kcn\log n)\leq\frac1k
\]

This bound is valid but usually quite loose. It provides a general guarantee without needing details of the time distribution. To obtain a stronger tail bound, one needs a deeper analysis of the algorithm's random structure and may use Chernoff bounds, Hoeffding's inequality, or tools suited to the random variable under consideration.

One must not infer a very small probability of a slow run solely from an expectation of \(O(n\log n)\). To draw such a conclusion, a specific probability bound must be proved.

## 12. Expected time and number of retries

Some Las Vegas algorithms generate a candidate and then check the candidate using a deterministic procedure. If the candidate does not meet the condition, the algorithm retries.

Suppose each trial is independent:

- The probability of accepting a valid candidate is \(p>0\).
- The cost of each trial is bounded above by \(c\).
- The verifier never accepts an invalid candidate.

The number of trials \(N\) follows a geometric distribution:

\[
\Pr(N=k)=(1-p)^{k-1}p
\]

and:

\[
\mathbb E[N]=\frac1p
\]

Since the expected number of trials is \(1/p\) and each trial costs at most \(c\), the expected time is bounded by:

\[
\mathbb E[T]\leq\frac cp
\]

The accepted result is always correct because the verifier is deterministic and sound. An invalid candidate may be rejected, but cannot be returned as the final result.

If the verifier can miss an invalid candidate, the argument above is no longer sufficient to prove Las Vegas. There would still be a probability of returning an incorrect result.

## 13. Another example: randomized skip list

A skip list is a data structure with multiple linked levels. Each element is promoted to higher levels via coin flips or geometric sampling. Higher levels help skip over many elements during search.

Randomness determines the height of each node and the shape of the structure. However, search still compares keys by order and returns the exact position or concludes the key is absent. Insertion and deletion also maintain links according to deterministic rules.

With an appropriate geometric height choice:

- The expected height of a node is constant.
- The expected number of levels is of order \(O(\log n)\).
- Search, insertion, and deletion have expected time \(O(\log n)\) in the standard model.
- An unfavorable structure can still degenerate into a long list, causing an operation to take \(O(n)\).

A skip list is a Las Vegas example because randomness affects the shape and operation time, while key ordering and link correctness are maintained. When implementing, one must set a level cap or handle the case where a random height exceeds resource limits.

## 14. Space of randomized Quicksort

In-place Quicksort requires only a few auxiliary variables for partitioning, but recursive calls require stack space.

- The worst-case depth can be \(O(n)\) when splits are repeatedly skewed.
- The expected depth is \(O(\log n)\) with uniformly random pivots on distinct keys.
- The data array is partitioned in place without creating two new subarrays in the standard implementation.

If worst-case stack space must be bounded, one can always recurse on the smaller subarray and iterate on the larger subarray:

~~~text
QUICKSORT-BOUNDED-STACK(A, lo, hi):
    while lo < hi:
        q = RANDOMIZED-PARTITION(A, lo, hi)

        if q - lo < hi - q:
            QUICKSORT-BOUNDED-STACK(A, lo, q - 1)
            lo = q + 1
        else:
            QUICKSORT-BOUNDED-STACK(A, q + 1, hi)
            hi = q - 1
~~~

Each recursive call processes the side of size at most half of the current subarray. Therefore, the stack depth is bounded by \(O(\log n)\) even when partitioning time hits the worst case. This technique bounds stack space; it does not turn Quicksort's worst-case time into \(O(n\log n)\).

## 15. Adversary and assumptions on choice order

An expected guarantee must always state clearly who knows what and when:

- Is the input fixed before the algorithm flips its coins?
- Is the pivot chosen independently and uniformly from the current subarray?
- Does the adversary observe the random choices before selecting subsequent data?
- Does the number generator actually provide the nearly uniform distribution assumed?

Standard randomized Quicksort analysis considers a fixed input and independent, uniform pivot choices. Expectation is taken over the pivot choices.

If an adaptive adversary can observe random choices and then alter the input or state to force the algorithm into a worst case, proofs based on a fixed input may no longer apply. This is not a flaw in the expectation calculation; it is a change in the adversary model.

## 16. Reproducibility and random number generators

In implementations, seeds can be used to reproduce a sequence of choices:

- The same input and the same seed usually produce the same pivot sequence with the same generator.
- Different seeds produce different runs.
- Recording the seed helps reproduce bugs or slow runs.

A fixed seed is useful for debugging and performance measurement, but a benchmark using only one seed does not represent the running time distribution. One should run multiple independent seeds, report the median, high quantiles, and maximum observed value, and record the data size and type.

Pseudorandom generators produce deterministic sequences from a seed. Mathematical analysis typically assumes independent and uniform choices; when using a pseudorandom generator, one must consider generator quality and security requirements. For algorithms without adversarial requirements, a good pseudorandom generator is usually sufficient for testing; security systems need a random source appropriate to the threat model.

## 17. Comparing Las Vegas, Monte Carlo, and deterministic algorithms

| Criterion | Deterministic | Las Vegas | Monte Carlo |
|---|---|---|---|
| Execution decisions | Fixed by input | Uses randomness | Uses randomness |
| Returned result | Correct per specification | Always correct | May be wrong with bounded probability |
| Time | Non-random if input model is fixed | Is a random variable | May be random |
| Commonly reported guarantee | Worst-case or average-case over input | Expected time and single-run worst-case | Error probability and runtime |
| Main risk | Unfavorable input | Slow run | Incorrect result with small probability |

An algorithm may simultaneously have a deterministic worst-case bound for time and use randomness elsewhere, but classification should be based on the correctness guarantee and the role of random bits, not just the name.

## 18. Procedure for analyzing a Las Vegas algorithm

When analyzing a Las Vegas algorithm, follow this sequence:

1. Identify the input \(x\) and random choices \(R\).
2. Write the running time random variable \(T(x;R)\).
3. Prove that every returned result is correct.
4. Prove that the algorithm terminates with probability 1 and has finite expected time.
5. Determine the distribution of the random choice at each step.
6. Set up an expectation recurrence or use indicator variables to count events.
7. Compute the expectation on a fixed input, then examine the worst-case input if needed.
8. Analyze the worst-case bound of an individual run.
9. If the application is latency-sensitive, analyze the tail probability.
10. State assumptions about the adversary, number generator, and observability of random bits.

For Quicksort, step 3 comes from partition correctness and induction; step 5 is the uniform pivot; step 6 uses a recurrence by pivot rank or pair indicator variables; step 8 gives the \(\Theta(n^2)\) bound.

## 19. Common errors

- **Saying a Las Vegas algorithm can return a wrong answer rarely.** If a wrong answer has nonzero probability, it is not a Las Vegas guarantee.
- **Confusing expected time with worst-case bound.** Randomized Quicksort has expected time \(\Theta(n\log n)\), but a single run can still take \(\Theta(n^2)\).
- **Assuming the input must be random.** The expected guarantee of randomized Quicksort applies to fixed inputs when pivots are chosen independently and randomly.
- **Using the balanced recurrence \(2T(n/2)\) for all pivots.** The sizes of the two subarrays are random variables; one must average over the pivot rank.
- **Assuming small expectation implies very small probability of a slow run.** A separate tail bound is needed to make that conclusion.
- **Ignoring correctness of the partitioning step.** Randomness does not automatically ensure a correct result; the underlying algorithm must still be correct for all choices.
- **Failing to state the adversary model.** An adaptive adversary can change the conditions of a fixed-input proof.
- **Measuring only a single seed.** One run cannot represent the running time distribution.
- **Assuming stack bounding improves worst-case time.** Recursing on the smaller side only bounds stack space; it does not eliminate skewed partitions.
- **Treating a pseudorandom generator as a perfect random source.** Theoretical analysis and practical generator properties are two layers of assumptions that must be distinguished.

## 20. Self-practice exercises

**Exercise 1.** An algorithm chooses a pivot randomly but always partitions properly and recurses on both sides. Why does the algorithm still return the correct order even though the pivot could be the smallest element?

**Answer hint:** Partitioning places the pivot in its correct position relative to both sides; the two subarrays contain exactly the remaining elements. By induction, if the two recursive calls sort properly then the entire subarray is sorted. The pivot position only affects subproblem sizes, not correctness.

**Exercise 2.** For randomized Quicksort on \(n\) distinct keys, what is the probability that the pivot is the smallest or largest element in a call?

**Answer hint:** There are two extreme elements among \(n\) keys and each element is chosen as the pivot with probability \(1/n\). The probability of choosing one of the two extremes is \(2/n\) when \(n>1\).

**Exercise 3.** If running time \(T\) is non-negative and \(\mathbb E[T]\leq 100\), use Markov to bound \(\Pr(T\geq1000)\).

**Answer hint:** \(\Pr(T\geq1000)\leq\mathbb E[T]/1000\leq100/1000=0.1\). This is a general upper bound, not necessarily tight.

**Exercise 4.** An algorithm generates a random candidate, then uses a deterministic verifier to accept only valid candidates. If the probability that a single trial generates an accepted candidate is \(p>0\), what is the expected number of trials?

**Answer hint:** The number of trials has a geometric distribution, so \(\mathbb E[N]=1/p\). Because the verifier does not accept invalid candidates, the returned result is always correct; if each trial has expected cost at most \(c\), the expected time is at most \(c/p\).

## Conclusion

A Las Vegas algorithm uses randomness to choose how to execute while guaranteeing that every returned result is correct. The quantity to analyze is the running time as a random variable on a fixed input. Randomized Quicksort has expected time \(\Theta(n\log n)\) thanks to uniform pivots, even though the worst-case time of a single run remains \(\Theta(n^2)\). Expectation does not replace worst-case or tail probability analysis; nor does it mean the same thing as averaging over an input distribution. A complete report must state assumptions about random bits, inputs, adversary, termination, and how correctness is guaranteed.
