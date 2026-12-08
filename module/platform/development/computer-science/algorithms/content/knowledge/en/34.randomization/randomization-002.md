# Las Vegas Algorithms and Monte Carlo Algorithms

**Topic:** Computer Science Algorithms · Randomization

## 1. Introduction

A randomized algorithm makes random choices during execution: choosing a pivot, sampling, or testing with a randomly generated vector. The same input can lead to different execution paths and running times, and sometimes even different outputs.

There are two fundamental models:

- **Las Vegas:** if the algorithm returns an answer, the answer is **always correct** regardless of the random bits. The number of steps, running time, or number of attempts may depend on randomness.
- **Monte Carlo:** the algorithm has a fixed computational budget determined by input size and sample count, but has a **probability of returning an incorrect answer**. That probability must be clearly stated and proved.

Las Vegas example: randomized Quicksort, which uses a random pivot yet **always sorts correctly**. Monte Carlo example: Freivalds’ algorithm checking AB=C with a random vector. If AB≠C, a single check **may falsely accept**, but the error probability has a theoretical bound.

The core distinction is the **guarantee on output correctness**, not whether Random is called or not. Some Las Vegas algorithms like randomized Quicksort also have a finite worst-case time bound; Las Vegas should not be described as “always running unboundedly”.

## 2. Comparison table

| Aspect | Las Vegas | Monte Carlo |
|---|---|---|
| Correctness when returning an answer | Guaranteed correct | Can be wrong with bounded probability |
| Analyzed quantity | Expected time/trials and tail distribution | Error probability and cost per number of trials |
| Randomness affects | Execution path, step count; sometimes which of several valid answers is chosen | Can affect whether the answer itself is right or wrong |
| If unlucky choices are drawn | Slower or retries, never returns a wrong result | May return an incorrect answer |
| Examples | Randomized Quicksort, randomized Quickselect | Freivalds, polynomial identity testing, approximate sampling |
| How to increase confidence | Rely on proof and result verification | Independent repetitions, combining results via a proved rule |

**Las Vegas guarantee:** for a fixed input x and any valid random sequence R, if A(x;R) returns an answer, that answer is correct.

**Monte Carlo guarantee:** for each x, the probability over the choice of R that A(x;R) is wrong does not exceed a bound \(\delta\):

\[
\forall x:\quad \Pr_R[A(x;R)\text{ is wrong}]\le\delta.
\]

This is a bound **for each fixed input**, not “99% of inputs in a test suite give the right answer”. Empirical statistics are useful but do not replace a proof of the error bound.

## 3. Zero-error, one-sided, and two-sided error

**Zero-error:** no wrong answers. The algorithm may take a long time to answer. If there is a deadline, an UNKNOWN/TIMEOUT state must be distinguished from YES/NO; returning “unknown” is not returning a wrong answer.

**One-sided error:** only one type of answer can be wrong. Freivalds has the property:
- AB=C holds ⇒ every random vector satisfies A(Br)=Cr ⇒ always returns true.
- AB≠C ⇒ may fail to find a discrepancy after finitely many rounds ⇒ sometimes returns true by mistake.
- If a vector is found such that A(Br)≠Cr ⇒ definitely AB≠C, so returning false is never wrong.

Thus Freivalds’ error is a **false positive**, not a false negative, in the exact arithmetic model.

**Two-sided error:** both YES and NO can be wrong on different inputs. To reduce error, one typically uses sampling/repetition and a majority-vote rule suited to the proof. Do not blindly apply a two-sided majority-vote rule to Freivalds.

## 4. Las Vegas: randomized Quicksort

Quicksort partitions an array around a pivot, then recurses on both sides. If the pivot is always the first element, ascending inputs can cause repeated skewed partitions. Choosing the pivot **uniformly at random within the active range** yields good expected time.

To handle many duplicate elements, use **three-way partition** in the Dutch National Flag style, dividing into:
- region of elements **less than** pivot;
- region of elements **equal to** pivot;
- region of elements **greater than** pivot.

With pointers low,lt,i,gt,high, maintain:

~~~text
[low .. lt-1]   < pivot
[lt .. i-1]     = pivot
[i .. gt]       unclassified
[gt+1 .. high]  > pivot
~~~

If a[i] is less than pivot: swap with a[lt], increment lt and i. If greater than pivot: swap with a[gt], decrement gt and **do not increment i** because the newly swapped element has not been inspected yet. If equal: increment i.

After each iteration, the number of unclassified elements shrinks. When i>gt, all elements equal to pivot are in their proper region; the two outer regions are sorted recursively. This proof holds for **any pivot chosen as an element of the current subarray**, so randomness does not affect correctness.

### 4.1. Running time

With uniformly chosen pivots and distinct keys, the expected complexity is:

\[
\mathbb E[T(n)]=O(n\log n).
\]

With duplicate keys, three-way partition groups all keys equal to the pivot in one pass, avoiding the worst case caused by an all-equal array. Nevertheless, on distinct keys there still exist very skewed pivot sequences giving **worst-case O(n²)**.

This is an **expected bound over random choices** for a fixed input, and does not mean every single run is O(n log n).

The Java implementation always recurses on the smaller side and processes the larger side via a while loop, keeping stack depth **O(log(n+1))** in the worst case, excluding the input array itself. Each partition eliminates at least one element equal to the pivot, so the algorithm always terminates.

### 4.2. Example

~~~text
Input: [9, 1, 7, 3, 3, -2, 0, 9]
Seed 17: [-2, 0, 1, 3, 3, 7, 9, 9]
Seed 29: [-2, 0, 1, 3, 3, 7, 9, 9]
~~~

The two execution paths may differ, yet the answer is identical. For [5,5,5,5], three-way partition collects all four values equal to the pivot; for an empty array, the result remains empty.

**Randomized Quickselect** is also Las Vegas: a random pivot gives expected O(n) time to find the k-th element, yet the returned element must still be exact and the worst-case can still be O(n²).

## 5. Monte Carlo: Freivalds’ algorithm

Given square integer matrices A,B,C of size n×n. We want to test:

\[
AB=C\;?
\]

Direct matrix multiplication takes O(n³) arithmetic operations. Freivalds picks a random binary vector \(r\in\{0,1\}^n\) and compares:

\[
\boxed{A(Br)\stackrel{?}{=}Cr}.
\]

One round does:
1. Choose each r[j] independently, equal to 0 or 1 with probability 1/2.
2. Compute u=Br.
3. Compute v=Au.
4. Compute w=Cr.
5. If v differs from w: return **false** immediately, proving AB≠C.
6. If v equals w: this round **did not detect** an error. If rounds remain, pick a new vector; return true only if all rounds pass.

Three matrix-vector multiplications take **O(n²)** operations per round; t rounds take **O(tn²)**. It can terminate early when a discrepancy is detected.

### 5.1. Why is it one-sided?

If AB=C, associativity gives:

\[
A(Br)=(AB)r=Cr
\]

for **all** r, so there are no false negatives.

If AB≠C, let D=AB−C≠0. Then a round falsely accepts when Dr=0.

Pick a row i of D with at least one nonzero entry, and a column j such that D[i][j]≠0. Hold all bits r[k] for k≠j fixed. The equation:

\[
D[i][j]r[j]+\sum_{k\ne j}D[i][k]r[k]=0
\]

has **at most one** solution r[j] in {0,1}. Because r[j] is drawn with equal probability, the chance row i equals 0 is at most 1/2; Dr=0 also requires all other rows to be 0, so it cannot have a larger probability.

Therefore:

\[
\boxed{\Pr[\text{one round falsely accepts}\mid AB\ne C]\le1/2}.
\]

This is a mathematical guarantee for any fixed wrong matrix under the assumption that bits of r are independent and uniform; not a rate estimated from a few test runs.

## 6. A concrete false positive on a 2×2 matrix

Consider:

\[
A=\begin{pmatrix}1&2\\3&4\end{pmatrix},
\quad B=\begin{pmatrix}5&6\\7&8\end{pmatrix}.
\]

Exact product:

\[
AB=\begin{pmatrix}19&22\\43&50\end{pmatrix}.
\]

Let the correct candidate be C=AB and the wrong candidate be:

\[
C_{\mathrm{bad}}=\begin{pmatrix}20&22\\43&50\end{pmatrix}.
\]

Difference:

\[
D=AB-C_{\mathrm{bad}}=\begin{pmatrix}-1&0\\0&0\end{pmatrix}.
\]

For r=(r0,r1), we have Dr=(−r0,0). The check **falsely accepts** precisely when r0=0:
- r=(0,0) or (0,1): falsely accepts.
- r=(1,0) or (1,1): detects discrepancy.

The rate is **2/4=1/2**, hitting the exact upper bound of the theorem.

With r=(1,0):

~~~text
B*r        = (5,7)
A*(B*r)    = (19,43)
Cbad*r     = (20,43)
=> detects wrong product
~~~

However, with r=(0,0), both sides equal the zero vector, so Freivalds **falsely returns true**. The all-zero vector is a valid draw outcome, not an exception that code is allowed to discard after applying the probability proof over the original vector space.

In the Java 17 program:
- Random(4472026L) generates r=(0,0) on the first round. With t=1, Cbad is falsely accepted.
- Continuing for **16 rounds** on the same random stream produces a round with r0=1, so Cbad is caught.
- Random(7L) catches Cbad on the very first round.

The fixed seed for the example makes the execution path reproducible; it is **not** the basis of the probability proof.

## 7. Reducing error probability by independent repetition

For a wrong matrix, each round of Freivalds has false-acceptance probability at most 1/2. If t vectors are generated **independently**, and we accept only when **all** rounds pass, then:

\[
\boxed{\Pr[\text{false positive after t rounds}]\le(1/2)^t=2^{-t}}.
\]

| t | Error bound |
|---:|---:|
| 1 | 1/2 |
| 2 | 1/4 |
| 5 | 1/32 |
| 10 | 1/1024 |
| 16 | 1/65536 |
| 20 | 1/1048576 |
| 30 | 1/1073741824 |

To make the error bound at most \(\delta\), choose t≥ceil(log₂(1/δ)). As t increases, verification time grows as O(tn²) while the error bound shrinks exponentially.

**Do not regenerate the exact same vector t times.** If the first r fails to detect the error, every copy fails too. Repeating like that **does not** yield the 2^-t bound.

**Do not switch to a majority-vote rule** and keep the same Freivalds bound: the 2^-t proof relies on the “all rounds must pass” rule.

### 7.1. Multiple queries and union bound

If there are N separate verifications, each wrong case having error bound 2^-t, the probability of **at least one error across the batch** is bounded by:

\[
\Pr[\text{error in batch}]\le N2^{-t}.
\]

This is the union bound, which does not require queries to be independent to sum the bounds. Therefore, t must be chosen based on **system-wide reliability**, not just a single individual test.

### 7.2. Pseudorandomness in Java

Java’s util.Random is a **seeded pseudorandom** generator: once the seed is known, the entire nextBoolean sequence is deterministic. It is good for illustration and reproducible testing; it is not a cryptographic source of randomness and does not guarantee ideal distribution against an adversary who observes/controls the seed.

Freivalds’ \(2^{-t}\) bound is a theorem in the model of uniformly and independently drawn vectors. For applications with an active adversary, one must review the **threat model, how randomness is kept secret or chosen, and seed control**. A source like SecureRandom may be more suitable for unpredictability, though sampling rounds must still be designed properly.

Do not instantiate a new Random with the same seed **inside every loop iteration**, as that will repeat the first vector instead of advancing the sequence.

## 8. When applying time limits or verifiers

A Las Vegas algorithm can re-run until a solution satisfies an **exact verifier**. If the budget runs out:
- Return UNKNOWN/TIMEOUT: gives no wrong answer, though unsolved.
- Return a solution already certified correct: preserves zero-error.
- Guess an answer to meet the deadline: **loses the zero-error guarantee**; the error probability of guessing must be analyzed.

For non-negative runtime T with finite expectation, Markov’s inequality:

\[
\Pr[T\ge k\mathbb E T]\le 1/k
\]

(for k>1) gives a coarse bound on the probability of exceeding the budget, **not** directly an error probability if the algorithm returns TIMEOUT instead of guessing.

One can convert a “random proposal + deterministic verifier” scheme into Las Vegas by outputting a solution only after the verifier certifies it. Conversely, a Monte Carlo test only saying “looks right” is insufficient for absolute certification when the proof still allows a nonzero false-positive probability.

## 9. Decision Monte Carlo vs. estimation Monte Carlo

Freivalds is a **decision algorithm** with one-sided error: it returns a boolean. Not all Monte Carlo algorithms return a boolean.

In **sample-based estimation**, one can estimate a probability p via \(\hat p=(X_1+\dots+X_t)/t\), with independent Bernoulli variables having expectation p. Success must then be defined by a **maximum error \(\epsilon\)**, rather than demanding \(\hat p\) equal a real number exactly.

For example, Hoeffding’s inequality:

\[
\Pr[|\hat p-p|\ge\epsilon]\le2e^{-2t\epsilon^2}.
\]

The formula relies on independence and value-domain assumptions of the samples. It cannot be applied verbatim to correlated or biased samples.

Choosing the number of rounds always depends on: problem type, error model, random distribution, and computational budget.

## 10. Complete Java 17 code

Save as **RandomizedAlgorithmsDemo.java**. The code includes:
- Randomized three-way Quicksort: always correct, time influenced by random pivot.
- Freivalds on square long matrices with **BigInteger** intermediate arithmetic to avoid overflow.
- Exact O(n³) matrix multiplication oracle to verify small examples.
- Error checks for empty matrices, non-square matrices, and round count t≤0.
- Seeds demonstrating a single Monte Carlo false positive and how multiple rounds catch it.

~~~java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class RandomizedAlgorithmsDemo {
    private RandomizedAlgorithmsDemo() {
    }

    // LAS VEGAS: randomized 3-way Quicksort

    private static void swap(int[] a, int i, int j) {
        int temp = a[i];
        a[i] = a[j];
        a[j] = temp;
    }

    public static void randomizedQuickSort(int[] a, Random rng) {
        Objects.requireNonNull(a, "array");
        Objects.requireNonNull(rng, "rng");
        quickSort(a, 0, a.length - 1, rng);
    }

    private static void quickSort(
            int[] a, int low, int high, Random rng) {
        while (low < high) {
            int pivot = a[low + rng.nextInt(high - low + 1)];
            int lt = low;
            int i = low;
            int gt = high;

            // [low,lt) < pivot, [lt,i) = pivot,
            // [i,gt] unknown, (gt,high] > pivot.
            while (i <= gt) {
                if (a[i] < pivot) {
                    swap(a, lt, i);
                    lt++;
                    i++;
                } else if (a[i] > pivot) {
                    swap(a, i, gt);
                    gt--;
                } else {
                    i++;
                }
            }

            // Recurse on smaller branch; handle larger branch via while.
            if (lt - low < high - gt) {
                quickSort(a, low, lt - 1, rng);
                low = gt + 1;
            } else {
                quickSort(a, gt + 1, high, rng);
                high = lt - 1;
            }
        }
    }

    // MONTE CARLO: Freivalds test of A*B == C.

    private static int squareSize(long[][] matrix, String name) {
        if (matrix == null || matrix.length == 0) {
            throw new IllegalArgumentException(
                    name + " must be nonempty");
        }
        int n = matrix.length;
        for (long[] row : matrix) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException(
                        name + " must be square");
            }
        }
        return n;
    }

    private static int sameSize(
            long[][] a, long[][] b, long[][] c) {
        int n = squareSize(a, "A");
        if (squareSize(b, "B") != n
                || squareSize(c, "C") != n) {
            throw new IllegalArgumentException(
                    "Matrices must have the same size");
        }
        return n;
    }

    private static BigInteger[] matrixVector(
            long[][] matrix, BigInteger[] vector) {
        int n = matrix.length;
        BigInteger[] result = new BigInteger[n];

        for (int i = 0; i < n; i++) {
            BigInteger sum = BigInteger.ZERO;
            for (int j = 0; j < n; j++) {
                sum = sum.add(
                        BigInteger.valueOf(matrix[i][j])
                                .multiply(vector[j]));
            }
            result[i] = sum;
        }
        return result;
    }

    // True can be a false positive; false proves A*B != C.
    public static boolean freivalds(
            long[][] a, long[][] b, long[][] c,
            int rounds, Random rng) {
        int n = sameSize(a, b, c);
        if (rounds <= 0) {
            throw new IllegalArgumentException(
                    "rounds must be positive");
        }
        Objects.requireNonNull(rng, "rng");

        for (int trial = 0; trial < rounds; trial++) {
            BigInteger[] r = new BigInteger[n];
            for (int j = 0; j < n; j++) {
                r[j] = rng.nextBoolean()
                        ? BigInteger.ONE : BigInteger.ZERO;
            }
            BigInteger[] br = matrixVector(b, r);
            BigInteger[] left = matrixVector(a, br);
            BigInteger[] right = matrixVector(c, r);
            if (!Arrays.equals(left, right)) {
                return false;
            }
        }
        return true;
    }

    // Exact O(n^3) oracle, never called by freivalds.
    public static BigInteger[][] exactProduct(
            long[][] a, long[][] b) {
        int n = squareSize(a, "A");
        if (squareSize(b, "B") != n) {
            throw new IllegalArgumentException(
                    "Matrices must have the same size");
        }
        BigInteger[][] result = new BigInteger[n][n];
        for (int i = 0; i < n; i++) {
            for (int j = 0; j < n; j++) {
                BigInteger sum = BigInteger.ZERO;
                for (int k = 0; k < n; k++) {
                    sum = sum.add(
                            BigInteger.valueOf(a[i][k])
                                    .multiply(BigInteger.valueOf(
                                            b[k][j])));
                }
                result[i][j] = sum;
            }
        }
        return result;
    }

    public static boolean exactProductEquals(
            long[][] a, long[][] b, long[][] c) {
        int n = sameSize(a, b, c);
        BigInteger[][] expected = exactProduct(a, b);
        for (int i = 0; i < n; i++) {
            for (int j = 0; j < n; j++) {
                if (!expected[i][j].equals(
                        BigInteger.valueOf(c[i][j]))) {
                    return false;
                }
            }
        }
        return true;
    }

    public static void main(String[] args) {
        int[] source = {9, 1, 7, 3, 3, -2, 0, 9};
        int[] first = source.clone();
        int[] second = source.clone();
        randomizedQuickSort(first, new Random(17));
        randomizedQuickSort(second, new Random(29));

        System.out.println("Las Vegas seed 17: "
                + Arrays.toString(first));
        System.out.println("Las Vegas seed 29: "
                + Arrays.toString(second));
        System.out.println("Las Vegas outputs agree: "
                + Arrays.equals(first, second));

        int[] duplicates = {5, 5, 5, 5};
        randomizedQuickSort(duplicates, new Random(19));
        System.out.println("Las Vegas duplicates: "
                + Arrays.toString(duplicates));

        int[] empty = {};
        randomizedQuickSort(empty, new Random(23));
        System.out.println("Las Vegas empty: "
                + Arrays.toString(empty));

        long[][] a = {{1, 2}, {3, 4}};
        long[][] b = {{5, 6}, {7, 8}};
        long[][] good = {{19, 22}, {43, 50}};
        long[][] bad = {{20, 22}, {43, 50}};

        System.out.println("Exact product: "
                + Arrays.deepToString(exactProduct(a, b)));
        System.out.println("Exact correct: "
                + exactProductEquals(a, b, good));
        System.out.println("Exact incorrect: "
                + exactProductEquals(a, b, bad));

        System.out.println("Freivalds correct (16): "
                + freivalds(a, b, good,
                        16, new Random(4472026L)));
        System.out.println("Freivalds bad (1): "
                + freivalds(a, b, bad,
                        1, new Random(4472026L)));
        System.out.println("Freivalds bad (16): "
                + freivalds(a, b, bad,
                        16, new Random(4472026L)));
        System.out.println("Freivalds bad (seed 7): "
                + freivalds(a, b, bad,
                        16, new Random(7L)));

        boolean wrong = !exactProductEquals(a, b, bad);
        boolean accepted = freivalds(
                a, b, bad, 1, new Random(4472026L));
        System.out.println("False positive demonstrated: "
                + (wrong && accepted));
        System.out.println(
                "Error bound after 16 rounds: 1/65536");

        try {
            freivalds(a, b, good, 0, new Random(1));
            System.out.println("Reject zero rounds: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject zero rounds: true");
        }

        try {
            long[][] ragged = {{1, 2}, {3}};
            freivalds(ragged, b, good, 1, new Random(1));
            System.out.println("Reject ragged matrix: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject ragged matrix: true");
        }

        try {
            long[][] none = new long[0][0];
            freivalds(none, none, none, 1, new Random(1));
            System.out.println("Reject empty matrix: false");
        } catch (IllegalArgumentException expected) {
            System.out.println("Reject empty matrix: true");
        }
    }
}
~~~

### 10.1. Compile and run

With JDK 17 or later:

~~~bash
javac -encoding UTF-8 RandomizedAlgorithmsDemo.java
java RandomizedAlgorithmsDemo
~~~

**Expected stdout with fixed seeds in code:**

~~~text
Las Vegas seed 17: [-2, 0, 1, 3, 3, 7, 9, 9]
Las Vegas seed 29: [-2, 0, 1, 3, 3, 7, 9, 9]
Las Vegas outputs agree: true
Las Vegas duplicates: [5, 5, 5, 5]
Las Vegas empty: []
Exact product: [[19, 22], [43, 50]]
Exact correct: true
Exact incorrect: false
Freivalds correct (16): true
Freivalds bad (1): true
Freivalds bad (16): false
Freivalds bad (seed 7): false
False positive demonstrated: true
Error bound after 16 rounds: 1/65536
Reject zero rounds: true
Reject ragged matrix: true
Reject empty matrix: true
~~~

### 10.2. Explaining key points in Java

**randomizedQuickSort:** picks a pivot using rng.nextInt over valid indices, performs three-way partition, and recurses on the smaller side. It always sorts the array correctly; the seed only changes the execution trace. You do not need to compare the result with a probabilistic certificate to trust the array is sorted.

**freivalds:** only calls matrixVector with B*r, A*(B*r), C*r. Never computes the full matrix A*B. Returns false immediately on a discrepancy, and true only when all rounds pass. Guaranteeing false is never wrong requires exact integer arithmetic.

**exactProduct:** computes the actual O(n³) matrix, separated as an oracle for small examples; calling it inside Freivalds would lose the O(tn²) advantage.

**BigInteger:** intermediate products/sums can exceed long even when each input entry is a long. The code uses BigInteger for products and sums, so it never suffers false negatives/errors from integer overflow.

**Random and seed:** Random(4472026L) is created fresh **for separate demonstration calls**, while inside a single freivalds call, vectors are drawn **sequentially from the same rng**. That differs from the bug of creating a new Random with the same seed inside each trial.

**Input preconditions:** matrices must be square, nonempty, and the same size; rounds must be positive. These conditions must hold before claiming a result with a probabilistic bound.

## 11. Independent testing

### 11.1. Oracle for Las Vegas

Generate arrays containing negatives, positives, 0, repeated elements, ascending arrays, descending arrays, empty arrays, and extreme integer values. For each seed:
1. Copy the input array.
2. Use Arrays.sort as the oracle.
3. Run randomizedQuickSort.
4. Compare the resulting array element-by-element against the oracle.
5. Verify length and element multiset remain unchanged.

The Las Vegas guarantee is always-correct output, so **a single wrong-sort counterexample** suffices to refute the implementation’s correctness, without excusing it as “rare probability”.

### 11.2. Oracle for Monte Carlo

For small n:
1. Generate small integer A,B.
2. Compute AB via BigInteger exactProduct.
3. Create C=AB and a Cbad by altering at least one entry.
4. Correct C: freivalds must **always return true** for every seed and positive round count.
5. Cbad: some true returns from freivalds are permitted false positives; however, every false must correspond to an actual discrepancy.

One can **enumerate all 2^n vectors** to measure the exact single-round false-acceptance rate for Cbad. For small n, the rate must not exceed 1/2. For example, D=[[-1,0],[0,0]] has two accepted vectors out of four length-2 binary vectors.

### 11.3. Distinguishing testing from proof

Seeded random tests only check specific execution paths. The \(2^{-t}\) error bound must be proved from the bit distribution mechanism, not inferred from 16 trials passing on one sample.

When finding a bug:
- Save input, seed, round count, and relevant vectors.
- Minimize the counterexample if possible.
- Add a non-random regression test.
- Check overflow, termination conditions, and RNG resets.

## 12. Choosing a strategy by requirement

| Need | Suitable approach |
|---|---|
| Strictly never return a wrong answer | Deterministic or Las Vegas with certifier |
| Need fast result, small error probability acceptable | Monte Carlo with explicit error bound and round count |
| Sort an array, avoid bad inputs for fixed pivot | Randomized three-way Quicksort |
| Quickly verify matrix AB=C | Freivalds: O(tn²), one-sided error |
| Must prove AB=C with certainty | Exact deterministic multiplication/verification |
| Many Monte Carlo queries | Increase t per union bound N2^-t |
| Active adversary observing seed | Examine random source and threat model |
| Need to debug a randomized algorithm | Fixed seed, small oracle, and regression tests |
| Out of time but cannot return wrong answer | Return TIMEOUT/UNKNOWN, do not guess |
| Estimate probability/continuous value | State error tolerance epsilon and corresponding probability bound |

## 13. Common mistakes

1. Assuming any use of Random makes an algorithm Monte Carlo.
2. Assuming Las Vegas is always fast in every run.
3. Confusing expected O(n log n) with worst-case O(n log n) for Quicksort.
4. Thinking a random pivot can “legitimately” cause quicksort to return an unsorted array.
5. Not grouping keys equal to the pivot, making duplicate-heavy sequences slow.
6. Incrementing i after swapping with gt in three-way partition, skipping the uninspected element.
7. Failing to shrink the subproblem size, causing infinite loops/recursion.
8. Calling every Monte Carlo algorithm two-sided error, ignoring Freivalds’ one-sidedness.
9. Thinking Freivalds returning true proves AB=C absolutely.
10. Thinking Freivalds returning false can be wrong when AB=C in exact arithmetic.
11. Computing AB directly inside Freivalds and still claiming O(tn²).
12. Comparing B(Ar) or rA instead of A(Br), Cr.
13. Multiplying/adding with long causing overflow before comparing vectors.
14. Using rounds=0 and treating true as a reliable result.
15. Forgetting to check square, same-size, and nonempty matrices.
16. Repeating one vector t times while still claiming the 2^-t error bound.
17. Resetting Random with the same seed in each trial, repeating the vector.
18. Using majority vote without re-proving the error probability.
19. Using Java Random for adversarial applications without seed analysis.
20. Seeing one false positive and concluding the Monte Carlo algorithm is buggy, even when permitted.
21. Taking the accuracy rate on a test suite as the maximum error probability across all inputs.
22. Running multiple times with the same seed and treating them as independent statistical trials.
23. Not using an independent oracle during testing.
24. Treating an error of 1/65536 as absolute 0.
25. Ignoring the aggregate error bound when performing millions of checks.
26. Returning a guess after TIMEOUT while still claiming zero-error Las Vegas.
27. Confusing fixed-seed reproducibility with a probability proof.
28. Applying Hoeffding to dependent samples without satisfying assumptions.
29. Failing to record seed/input when a bug is discovered.
30. Ignoring the actual cost of BigInteger multiplication when analyzing performance.

## 14. Self-check questions

**Question 1.** How does Las Vegas differ from Monte Carlo?

**Answer:** Las Vegas returns an always-correct answer; Monte Carlo has an analyzed error probability in exchange for potential computational savings.

**Question 2.** Why is randomized Quicksort still Las Vegas when the pivot is chosen randomly?

**Answer:** The partition invariant holds for any chosen pivot; randomness only affects running time.

**Question 3.** Expected and worst-case time of randomized Quicksort?

**Answer:** Expected O(n log n), worst-case O(n²) on distinct keys.

**Question 4.** Which vectors does Freivalds compute?

**Answer:** Br, A(Br), and Cr.

**Question 5.** Why does Freivalds never falsely reject a correct product?

**Answer:** AB=C implies A(Br)=Cr for every r.

**Question 6.** What kind of error can Freivalds make?

**Answer:** False positive: AB≠C yet the check fails to detect it.

**Question 7.** Why is the single-round error bound at most 1/2?

**Answer:** For D=AB−C nonzero, a nonzero entry D[i][j] leaves at most one choice of bit r[j] that satisfies row i’s equation when all other bits are fixed.

**Question 8.** Error bound after t independent rounds?

**Answer:** 2^-t.

**Question 9.** With 16 rounds, what is the error bound?

**Answer:** 1/65536 for a fixed wrong matrix under the model of uniformly and independently drawn bits.

**Question 10.** Why does the all-zero vector r easily cause Freivalds to falsely accept?

**Answer:** Because any matrix multiplied by the zero vector gives the zero vector.

**Question 11.** Can you reset the same seed between rounds?

**Answer:** Not if you want fresh vectors; resetting repeats the first vector.

**Question 12.** What is BigInteger needed for?

**Answer:** Avoiding overflow during matrix-vector multiplication/addition in integer arithmetic.

**Question 13.** Does a false result from Freivalds prove AB≠C?

**Answer:** Yes, if arithmetic is exact and data is not mutated during verification.

**Question 14.** What should be done on timeout in Las Vegas if wrong answers are forbidden?

**Answer:** Return a distinct UNKNOWN/TIMEOUT or only return an already-verified solution.

**Question 15.** If there are N checks, what is the bound on having at least one false positive?

**Answer:** At most N2^-t by the union bound.

**Question 16.** Can you use the pass rate of a single seed to prove the 2^-t bound?

**Answer:** No. You need a proof of bit distribution and independence.

**Question 17.** How does estimation Monte Carlo differ from boolean Monte Carlo?

**Answer:** It returns an approximate value; guarantees typically state the probability of exceeding an error tolerance epsilon, rather than exact equality.

**Question 18.** How do you test the two algorithms in this lesson?

**Answer:** Compare Quicksort against Arrays.sort, compare Freivalds against exact BigInteger matrix multiplication on small examples, and enumerate all vectors for small n.

**Summary:** **Las Vegas** guarantees a correct answer even when running time depends on randomness; **Monte Carlo** has a proved error probability reduced via independent repetition. Randomized Quicksort is correct for any pivot, expected O(n log n). Freivalds checks AB=C via A(Br)=Cr in O(tn²) operations with false-positive bound \(2^{-t}\), yet **true is not an absolute certificate**. Always distinguish ideal randomness from a fixed seed, test results from theorems, and exact arithmetic from overflow.
