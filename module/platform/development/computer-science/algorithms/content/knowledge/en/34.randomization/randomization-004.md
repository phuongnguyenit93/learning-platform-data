# Uniform Shuffling with Fisher–Yates

## 1. Problem: random permutation with a uniform distribution

Given an array of n elements, we want to **shuffle** the elements to produce a random permutation. The most critical property is not just “looking jumbled”, but that **every permutation of the n distinct positions must have the exact same probability**.

Initial example:

~~~text
a = [0, 1, 2]

Possible permutations:
[0, 1, 2]
[0, 2, 1]
[1, 0, 2]
[1, 2, 0]
[2, 0, 1]
[2, 1, 0]
~~~

There are 3!=6 permutations. An ideal **uniform shuffle** must give each permutation probability 1/6. For n distinct elements, the total number of permutations is:

~~~text
n! = n * (n-1) * ... * 2 * 1
P(each specific permutation) = 1 / n!
~~~

**Fisher–Yates** (also called the Knuth shuffle in some literature) achieves this exact model using **n−1 bounded random index draws and swaps**, rather than generating n! possibilities and picking one randomly.

Problem statements typically ask for one of the following forms:

- Shuffle an existing array in place.
- Return a shuffled copy without modifying the original array.
- Shuffle a list of indices, cards, questions, or UI items.
- Generate a random permutation of 0..n−1.
- Select k distinct elements by taking the first k positions after a shuffle, when k is close to n.

In this lesson, `a[i]` denotes the element at position i, **without requiring array values to be distinct numbers**. The random selection process operates on *positions*; duplicate values are analyzed separately.

### Conditions to specify

- Shuffle **uniformly over positional permutations**, not merely preserving element counts.
- The unit of randomness is **a valid and uniform index** within the specified range.
- Know whether the API mutates the original array or returns a new array.
- Know whether seed-based reproducibility or unpredictability in a security context is required.
- Both empty arrays and single-element arrays are valid inputs, requiring no random draws.
- If the input contains duplicate values, multiple positional permutations can display as the same value sequence.

## 2. Why is “swapping randomly many times” not necessarily uniform?

A very common implementation that is distributionally wrong is:

~~~text
for i = 0..n-1:
    j = randomInteger(0,n-1)
    swap(a[i],a[j])
~~~

In each step, j is drawn from the **entire array**, including positions that already participated earlier. The code preserves the multiset of elements, yet is **not uniform over all permutations**.

### Exact counterexample for n=3

For n=3, the flawed algorithm has **3 choices for j per iteration and 3 iterations**, totaling 3³=27 equiprobable choice sequences if draws are independent and uniform. Enumerating all 27 index sequences and counting output permutations gives:

| Output permutation | Choice sequence count | Probability |
| --- | ---: | ---: |
| [0,1,2] | 4 | 4/27 |
| [0,2,1] | 5 | 5/27 |
| [1,0,2] | 5 | 5/27 |
| [1,2,0] | 5 | 5/27 |
| [2,0,1] | 4 | 4/27 |
| [2,1,0] | 4 | 4/27 |

Meanwhile, the ideal probability of each permutation is 1/6, or 4.5/27. Because 27 is not divisible by 6, a mapping from **27 equiprobable branches** to 6 outcomes **cannot** assign the exact same number of branches to each outcome.

The difference between 4/27 and 5/27 may be hard to spot across a few random examples, yet it suffices to prove the algorithm is **non-uniform**.

### The problem is not the swap operation

Swapping is a completely valid operation. The bug lies in the **range from which j is drawn** and the failure to “lock” completed positions. Fisher–Yates restricts j to the unshuffled portion, ensuring each choice has a unique role in constructing the permutation.

### Another wrong approach: sorting with a random comparator

Do not write a comparator returning −1,0,+1 randomly and pass it to `sort` to “shuffle”. A sort comparator must satisfy appropriate **consistency, reflexivity, and transitivity** contracts; a random comparator can violate them and produce unreliable results.

Assigning each element a random key and sorting also requires handling **ties**, key independence, and RNG resolution, and usually costs O(n log n). Direct O(n) Fisher–Yates is simpler for uniform permutation requirements.

## 3. Back-to-front Fisher–Yates algorithm

Idea: when processing position i, choose **a random element from positions 0..i** to place at i. Then treat position i as fixed and continue with 0..i−1.

Standard pseudocode:

~~~text
fisherYates(a):
    n = length(a)

    for i = n-1 downTo 1:
        j = uniformRandomInteger(0, i) // inclusive
        swap(a[i], a[j])

    return a
~~~

**Mandatory point:** j is chosen uniformly in the closed interval **[0,i] inclusive of i**. This means there are i+1 choices, where j=i is the case of **leaving the element at i unchanged**.

In Java:

~~~java
int j = rng.nextInt(i + 1);
~~~

By Java’s `nextInt(bound)` contract, the returned value is from **0 inclusive** to **bound exclusive**. Since `bound=i+1`, j runs from 0 to i, matching the requirement.

### Fixed and unfixed regions

At each iteration i:

~~~text
[ 0 ............ i | i+1 ..... n-1 ]
   unfixed region      fixed region
~~~

After swapping a[i] with a[j] (j≤i), position i holds the element chosen from all unfixed elements. Positions >i are never touched again because j cannot exceed i.

### Why does the loop stop at i=1?

After locking positions n−1,n−2,…,1, only one element remains at position 0. There is no real choice left to make: j would necessarily be 0 if an iteration i=0 were run.

Therefore the loop from n−1 down to 1 performs **n−1 bounded index draws and n−1 swaps**, for n≥1. For n=0 or n=1, the loop does not execute.

### Why must j=i be allowed?

If j=i is forbidden, the element currently at position i is forced to leave that position during this iteration. Then many permutations, such as the identity permutation, become unreachable. That is a different variant (related to Sattolo’s algorithm), **not uniform Fisher–Yates over all n! permutations**.

## 4. Step-by-step trace on a five-element array

Initial array:

~~~text
a = [0,1,2,3,4]
n = 5
~~~

For testing, we can **prescribe** valid choices in advance (not a real RNG source):

~~~text
When i=4, choose j=1
When i=3, choose j=0
When i=2, choose j=2
When i=1, choose j=0
~~~

State table:

| Step | i | j | Before swap | After swap | Fixed positions |
| ---: | ---: | ---: | --- | --- | --- |
| 1 | 4 | 1 | [0,1,2,3,4] | [0,4,2,3,1] | 4 |
| 2 | 3 | 0 | [0,4,2,3,1] | [3,4,2,0,1] | 3,4 |
| 3 | 2 | 2 | [3,4,2,0,1] | [3,4,2,0,1] | 2,3,4 |
| 4 | 1 | 0 | [3,4,2,0,1] | [4,3,2,0,1] | 1,2,3,4 |

Final result:

~~~text
[4,3,2,0,1]
~~~

The element at position 0 is automatically the remaining element. Having j=i in step three is **not a bug or “not random enough”**; it is a required branch for permutations to achieve their right probabilities.

### What is prescribing j good for?

In tests and documentation, this helps trace execution and obtain exact stdout. However, **a fixed sequence of j does not produce a random permutation**; it only tests the swap mechanism, bounds, and loop. In production code, each j must be generated by an RNG with the right distribution in [0,i].

## 5. Proof of uniform shuffling

Consider n **distinctly labeled elements**. In the first iteration i=n−1, the algorithm uniformly chooses one of the n elements to place at the last position, each with probability 1/n.

After the last position is chosen, only n−1 unfixed elements remain. In the next iteration, j is uniform on [0,n−2], so each remaining element has probability 1/(n−1) of being placed at position n−2, **conditioned on all prior choices**.

Continuing down to position 1, for a specific permutation:

~~~text
P(specific permutation)
  = 1/n * 1/(n-1) * ... * 1/2
  = 1/n!
~~~

This is a direct proof by the **chain rule of conditional probability**. It requires each draw of j to actually be uniform over the active range and conform to the conditional distribution (typically independent draws from a suitable RNG).

### Each choice sequence produces exactly one permutation

At iteration i there are i+1 choices; the total number of valid index sequences is:

~~~text
n * (n-1) * ... * 2 = n!
~~~

Each sequence of j yields a permutation. Conversely, given a target permutation and an initial sequence of distinct elements, the last position forces choosing the exact target element in the first iteration; then position n−2 also has a forced choice, and so on. Hence there is **exactly one choice sequence** leading to a given permutation.

When branches at iteration i each have probability 1/(i+1), every choice sequence has probability 1/n!, so every permutation is uniform.

### Loop invariant

Right before processing iteration i:

1. The suffix a[i+1..n−1] is fixed and will not be modified again.
2. The prefix a[0..i] contains exactly the elements not yet placed in the suffix.
3. Conditioned on the already chosen suffix, every remaining element has an equal chance of appearing at position i.

Picking j uniformly in [0,i] places an arbitrary remaining element at i while preserving the first two properties. This forms the basis for proving by induction that the algorithm returns a uniform permutation.

### Do not confuse per-branch probability with full-path probability

Iterations have different domain sizes for j: n, n−1, ..., 2. Not every iteration has probability 1/n. You must multiply **conditional probabilities per iteration**, rather than taking 1/n for all.

## 6. Why is the result always a valid permutation?

Each step only **swaps two existing elements**. Swapping never creates new elements, deletes elements, or alters the multiplicity of any value.

Therefore, even if the RNG is completely biased, the algorithm still always returns a **valid permutation** as a multiset. However, this **does not prove uniformity**.

Two properties must be separated:

- **Permutation correctness:** output contains the exact input elements with the same multiplicities.
- **Distribution correctness:** every permutation of distinct positions has probability 1/n!.

A test suite that only compares two arrays after sorting to verify the multiset will catch dropped-element bugs, yet **will fail to catch** a biased shuffle. Thus tests must include both range boundary checks and mapping checks from j-sequences to permutations.

## 7. Time and space complexity

For an array of n elements with O(1) indexed access and swap:

- The loop runs **max(0,n−1)** iterations.
- Each iteration draws one bounded random index and swaps two values.
- Total time **O(n)**.
- Auxiliary space of the in-place version consists of only a few variables i,j,temp: **O(1)**.
- No auxiliary O(n) array or sorting is needed.

If the API requires **preserving the input**, the array must be copied before shuffling, requiring **O(n) output space** and O(n) copy time. The shuffle loop on the copy remains O(n) time / O(1) extra space beyond the copied array.

### Number of random draws and swaps

For n≥1:

~~~text
Random bounded draws: n-1
Swap calls:           n-1
~~~

When j=i, swapping an element with itself leaves the array unchanged; calling swap anyway keeps code simple. Skipping the swap when j=i is a micro-optimization that does not alter the distribution provided the draw of j is unchanged.

For n=0 or n=1, the iteration count is 0. Do not call `nextInt(0)` because Java throws an exception for non-positive bounds.

### Cost of the data-access API

O(n) assumes an array or O(1) random-access structure. With a `LinkedList`, repeated `get(i)`/`set(i)` calls can cost O(n) each, leading to O(n²). When shuffling a List, prefer `ArrayList`/arrays or use a library API appropriate for the data structure rather than mechanically applying indexed access to a linked list.

## 8. Uniform index selection and avoiding modulo bias

The key requirement of Fisher–Yates is:

~~~text
j uniform in {0,1,...,i}
~~~

Not every way of turning a random number into an index yields a uniform distribution. For example:

~~~text
j = randomBits() % (i+1)
~~~

**can suffer bias (modulo bias)** if the number of uniform source states is not divisible by i+1.

### Example: source has 8 values, 6 choices needed

Suppose an RNG outputs integers uniformly in {0,1,2,3,4,5,6,7}. Taking `%6` gives:

~~~text
Source:       0 1 2 3 4 5 6 7
After modulo: 0 1 2 3 4 5 0 1
~~~

Values 0 and 1 have probability **2/8** each; the four values 2,3,4,5 only have **1/8** each. The result cannot be called uniform on [0,5].

### Using Java’s bounded API

With `java.util.random.RandomGenerator` (Java 17):

~~~java
int j = rng.nextInt(i + 1);
~~~

This requests a value from 0 to i per the API’s distribution contract, instead of manually applying `%` to an arbitrary integer. Bounded sampling implementations can use bias-avoiding techniques such as **rejection sampling**.

### Rejection sampling conceptually

If a source has R equiprobable outcomes and b choices are needed, one can accept only a number of outcomes equal to the **largest multiple of b not exceeding R**, reject excess outcomes, and then take modulo b. Each remainder then has the exact same number of preimages, making the distribution uniform.

This is the theoretical explanation; when using the JDK, leverage `nextInt(bound)` rather than rolling an implementation that could suffer overflow or RNG range bugs.

### A common off-by-one mistake

~~~java
int j = rng.nextInt(i);     // WRONG for Fisher-Yates
~~~

This only produces values from 0 to i−1 and **cannot equal i**, eliminating the branch that keeps the current element. Moreover `nextInt(0)` is invalid. Write `nextInt(i+1)` properly as i runs from n−1 down to 1.

## 9. RNGs, seeds, and security requirements

A good shuffle algorithm only guarantees uniformity if the **index selection source** satisfies the assumptions. Distinguish the permutation algorithm from the quality or predictability of the RNG.

### `Random` for simulations and reproducible tests

~~~java
import java.util.Random;

Random rng = new Random(2026L);
~~~

With the same seed and same call sequence under `Random`’s algorithm contract, results repeat. This helps for tests, demos, and reproducing bugs.

However, `java.util.Random` is not designed to resist prediction in security-sensitive settings. A shuffle may be nearly uniform in distribution yet remain **predictable** if the seed is exposed.

### `SplittableRandom` for non-security-sensitive work

`java.util.SplittableRandom` provides an efficient pseudorandom source suitable for many simulations and test-data generation tasks. It is not a cryptographic generator. Algorithms and reproducibility guarantees must be read from the specific class/JDK contract if bit-exact identity across systems is required.

### `SecureRandom` for sensitive cases

~~~java
import java.security.SecureRandom;

SecureRandom secure = new SecureRandom();
~~~

When shuffling requires unpredictability, such as certain card-dealing or selection mechanisms with security impact, consider a cryptographic RNG like `SecureRandom`.

**Fisher–Yates does not create extra entropy**: if the RNG is weak or the seed is guessable, the shuffle algorithm cannot fix that by itself. For systems with real fairness/audit/security requirements, you also need logging, RNG source verification, and proper seed management.

### Do not recreate the RNG on every iteration

Avoid creating `new Random(seed)` or a fresh RNG inside **every iteration i**; repeating a seed can regenerate the start of the sequence and break the independence assumption. Typically create one RNG once and use it across the entire shuffle.

## 10. Java 17: standalone program with comprehensive tests

The program uses `java.util.random.RandomGenerator` so the shuffle interface accepts multiple RNG sources. Functions:

- `shuffle(int[], RandomGenerator)`: shuffles an array **in place**, choosing `j=rng.nextInt(i+1)`.
- `shuffledCopy`: creates a copy to leave the original array untouched.
- `scriptedShuffle`: takes a list of valid j values **solely for tracing/testing**, never pretending to be an RNG.
- `sameMultiset`: verifies output retains all values including duplicates.
- `enumerateAllChoices`: tests every valid j sequence for n=6, confirming **720 branches yield 720 distinct permutations**.
- `enumerateWrongAllIndex`: verifies the flawed-algorithm counterexample on n=3 with 27 branches.
- Examples with seeded `Random`, `SecureRandom`, empty array, single element, duplicate elements, and invalid j choices.

Uses no libraries outside JDK 17. The program does not print actual random shuffle contents so stdout is **independent of seed, platform, or OS**; instead it prints reproducibility and array-preservation properties.

**Save the entire code to `FisherYatesDemo.java`:**

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.random.RandomGenerator;

public class FisherYatesDemo {

    // Production algorithm: all j in [0,i] are allowed.
    public static void shuffle(
            int[] values, RandomGenerator rng) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(rng, "rng");

        for (int i = values.length - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            swap(values, i, j);
        }
    }

    public static int[] shuffledCopy(
            int[] values, RandomGenerator rng) {
        Objects.requireNonNull(values, "values");
        int[] copy = values.clone();
        shuffle(copy, rng);
        return copy;
    }

    private static void swap(int[] values, int i, int j) {
        int temp = values[i];
        values[i] = values[j];
        values[j] = temp;
    }

    // Deterministic trace helper; NOT a random sampler.
    // choices[0] is j for i=n-1, then i=n-2, ..., i=1.
    public static void scriptedShuffle(
            int[] values, int[] choices) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(choices, "choices");

        if (choices.length != Math.max(0, values.length - 1)) {
            throw new IllegalArgumentException(
                    "invalid choice count");
        }

        // Validate the entire script before changing input.
        for (int i = values.length - 1, t = 0;
                i > 0; i--, t++) {
            if (choices[t] < 0 || choices[t] > i) {
                throw new IllegalArgumentException(
                        "choice out of range");
            }
        }

        for (int i = values.length - 1, t = 0;
                i > 0; i--, t++) {
            swap(values, i, choices[t]);
        }
    }

    public static boolean sameMultiset(int[] left, int[] right) {
        if (left.length != right.length) {
            return false;
        }
        int[] a = left.clone();
        int[] b = right.clone();
        Arrays.sort(a);
        Arrays.sort(b);
        return Arrays.equals(a, b);
    }

    private static class Counts {
        int paths;
        int collisions;
    }

    // Exhaustive enumeration of every valid Fisher-Yates choice.
    private static void enumerateAllChoices(
            int[] current, int i,
            Set<String> outputs, Counts counts) {
        if (i <= 0) {
            counts.paths++;
            if (!outputs.add(Arrays.toString(current))) {
                counts.collisions++;
            }
            return;
        }

        for (int j = 0; j <= i; j++) {
            int[] next = current.clone();
            swap(next, i, j);
            enumerateAllChoices(next, i - 1, outputs, counts);
        }
    }

    // Deliberately wrong shuffle for a counterexample.
    // Each i swaps with any j in the whole array.
    private static void enumerateWrongAllIndex(
            int[] current, int i,
            Map<String, Integer> frequency) {
        if (i == current.length) {
            StringBuilder key = new StringBuilder();
            for (int value : current) {
                key.append(value);
            }
            frequency.merge(key.toString(), 1, Integer::sum);
            return;
        }

        for (int j = 0; j < current.length; j++) {
            int[] next = current.clone();
            swap(next, i, j);
            enumerateWrongAllIndex(next, i + 1, frequency);
        }
    }

    public static void main(String[] args) {
        int[] original = {0, 1, 2, 3, 4};
        int[] scripted = original.clone();

        scriptedShuffle(scripted, new int[] {1, 0, 2, 0});
        System.out.println("original = "
                + Arrays.toString(original));
        System.out.println("scripted = "
                + Arrays.toString(scripted));
        System.out.println("scripted is permutation = "
                + sameMultiset(original, scripted));

        int[] seededFirst = shuffledCopy(
                original, new Random(2026L));
        int[] seededSecond = shuffledCopy(
                original, new Random(2026L));
        System.out.println("same seed repeatable = "
                + Arrays.equals(seededFirst, seededSecond));
        System.out.println("original unchanged = "
                + Arrays.equals(
                        original, new int[] {0, 1, 2, 3, 4}));

        int[] empty = {};
        int[] single = {9};
        shuffle(empty, new Random(1L));
        shuffle(single, new Random(1L));
        System.out.println("empty = "
                + Arrays.toString(empty));
        System.out.println("single = "
                + Arrays.toString(single));

        int[] duplicates = {7, 7, 9};
        scriptedShuffle(duplicates, new int[] {1, 0});
        System.out.println("duplicates scripted = "
                + Arrays.toString(duplicates));

        int[] secure = {4, 5, 6, 7, 8};
        int[] secureOriginal = secure.clone();
        shuffle(secure, new SecureRandom());
        System.out.println("secure keeps multiset = "
                + sameMultiset(secureOriginal, secure));

        try {
            scriptedShuffle(
                    new int[] {1, 2, 3},
                    new int[] {3, 0});
        } catch (IllegalArgumentException exception) {
            System.out.println("invalid choice: "
                    + exception.getMessage());
        }

        int[] six = {0, 1, 2, 3, 4, 5};
        Set<String> allOutputs = new HashSet<>();
        Counts counts = new Counts();

        enumerateAllChoices(
                six, six.length - 1, allOutputs, counts);

        if (counts.paths != 720
                || allOutputs.size() != 720
                || counts.collisions != 0) {
            throw new AssertionError(
                    "Fisher-Yates enumeration failed");
        }

        System.out.println(
                "all 6! paths = " + counts.paths);
        System.out.println(
                "all 6! distinct permutations = "
                + allOutputs.size());
        System.out.println(
                "one-to-one paths = "
                + (counts.collisions == 0));

        Map<String, Integer> wrong = new TreeMap<>();
        enumerateWrongAllIndex(
                new int[] {0, 1, 2}, 0, wrong);
        System.out.println("wrong n=3 counts = " + wrong);
    }
}
~~~

**Compile and run** on JDK 17:

~~~bash
javac FisherYatesDemo.java
java FisherYatesDemo
~~~

**Exact deterministic stdout:**

~~~text
original = [0, 1, 2, 3, 4]
scripted = [4, 3, 2, 0, 1]
scripted is permutation = true
same seed repeatable = true
original unchanged = true
empty = []
single = [9]
duplicates scripted = [9, 7, 7]
secure keeps multiset = true
invalid choice: choice out of range
all 6! paths = 720
all 6! distinct permutations = 720
one-to-one paths = true
wrong n=3 counts = {012=4, 021=5, 102=5, 120=5, 201=4, 210=4}
~~~

### Meanings to read carefully

- `scripted` is only **a fixed path for testing**, not a random outcome.
- `same seed repeatable` checks two `java.util.Random` instances with the same seed and same call sequence.
- `secure keeps multiset` does not claim a secure sample always differs from the input; it only verifies element preservation while using `SecureRandom`.
- `all 6! paths` and `all 6! distinct permutations` both equal 720, meaning each valid choice sequence j yields a distinct permutation when initial elements are distinct.
- The `wrong n=3 counts` table shows swapping with j over the entire array has a **non-uniform** distribution, even though it always returns a valid permutation.

### Why does this Java code work even on empty arrays?

The outer loop condition is `i>0`, so for n=0 or n=1 there are no RNG calls. This avoids `nextInt(0)` and negative index errors. `scriptedShuffle` requires `max(0,n−1)` choices and validates each j before swapping.

### Why accept `RandomGenerator` while the demo uses `Random` and `SecureRandom`?

`RandomGenerator` is the standard Java 17 interface for random number sources. `Random` provides repeatable results with a seed, while `SecureRandom` serves cases needing an unpredictable source. The shuffle interface only needs the ability to generate bounded indices in [0,i], independent of concrete class.

## 11. Duplicate values and uniformity

If the input is `[A,A,B]`, there are **3!=6 permutations of three labeled positions**:

~~~text
A1, A2, B
A1, B,  A2
A2, A1, B
A2, B,  A1
B,  A1, A2
B,  A2, A1
~~~

Dropping labels and keeping only displayed values gives three distinct sequences:

~~~text
[A,A,B]
[A,B,A]
[B,A,A]
~~~

Each sequence corresponds to exactly **2** positional permutations, so each value sequence has probability:

~~~text
2/6 = 1/3
~~~

In general, if a multiset has n elements with duplicate value groups of sizes c₁,c₂,…,cₖ, the number of distinct value sequences is:

~~~text
n! / (c1! * c2! * ... * ck!)
~~~

Each distinct value sequence corresponds to **c1!·c2!·...·ck!** label permutations, identical for every sequence. Because Fisher–Yates is uniform on labels, it is also uniform on distinct value sequences when duplicate elements are treated as indistinguishable.

### What to avoid

Do not conclude the algorithm is buggy because an array of identical values always returns the original array. For `[7,7,7]`, there are 3!=6 **positional** permutations, yet all display as a single value sequence.

If a real problem needs to treat records with identical display values yet distinct IDs differently, treat them as distinct objects by ID, even if content fields match.

## 12. Front-to-back Fisher–Yates variant

A distributionally equivalent correct implementation:

~~~text
for i = 0..n-2:
    j = uniformRandomInteger(i, n-1)
    swap(a[i], a[j])
~~~

At each iteration i, we randomly select an element from the **unfixed suffix [i,n−1]** to place at a[i], then advance to i+1.

What it shares with the backward variant is: **j is chosen only from the unfixed region and must include the current position i**.

### Bounded implementation in Java

To draw j uniformly in [i,n−1], with n>i:

~~~java
int j = i + rng.nextInt(n - i);
~~~

`nextInt(n-i)` returns a number in [0,n-i−1]; adding i yields [i,n−1]. This formula does not apply when `n-i=0`, so the proper loop condition is i<n−1.

### Do not mix the two variants

- **Backward:** i from n−1 down to 1, j in [0,i].
- **Forward:** i from 0 up to n−2, j in [i,n−1].

Keeping the backward loop while using the forward range for j, or vice versa, breaks the probability argument and easily introduces bias.

## 13. Distinguishing from Sattolo’s algorithm

A variant that looks very similar to Fisher–Yates:

~~~text
for i = n-1 downTo 1:
    j = uniformRandomInteger(0,i-1)
    swap(a[i],a[j])
~~~

The sole difference: **j=i is not allowed**. For n>1 and distinct elements, this **Sattolo** variant creates a **single cycle of length n** in permutation representation and has only **(n−1)!** possible outputs, rather than all n!.

For example n=3, Fisher–Yates yields 6 permutations; Sattolo yields only 2 3-cycle permutations. It can be useful when intentionally wanting a single cyclic permutation, yet it is **not a uniform shuffle over all n! permutations**.

### “No element in its original position” differs from standard shuffle

A **derangement** is a permutation with no fixed points. Sattolo produces a single cycle, so for n>1 it has no fixed points, yet it is **not uniform over all derangements** for sufficiently large n. Do not use Sattolo if the problem requires “every derangement has equal probability” without proving the appropriate distribution.

### When is keeping the original order valid?

The identity permutation (input unchanged) is one of the n! permutations and must have probability 1/n!, not a bug to discard or re-shuffle. If a product requirement forbids returning the original order, that is a **different conditional distribution problem**; custom sampling must be designed rather than dropping j=i inside Fisher–Yates.

## 14. Exhaustive testing and statistical testing

### Exhaustive for small n

For n=6, the number of valid Fisher–Yates paths is:

~~~text
6 * 5 * 4 * 3 * 2 = 720
~~~

We can traverse every choice of j at each step instead of using an RNG:

~~~text
enumerate(a,i):
    if i <= 0:
        record(copyOf(a))
        return

    for j=0..i:
        next=copyOf(a)
        swap(next[i],next[j])
        enumerate(next,i-1)
~~~

If the input has six distinct labels, there are **720 distinct outcomes** with zero duplicates. This is a strong check for the **permutation mechanism and range of j**, complementing the probability proof.

Note: exhaustive enumeration **does not itself test RNG quality**. It proves every valid path occurs structurally once, yet if the RNG is biased, path probabilities can still differ.

### Empirical distribution checks

One can shuffle n=3 or n=4 many times and count occurrences of each permutation. Expectation is near T/n! after T trials when the RNG is good enough and trials are sufficiently independent. Use statistical tests like chi-squared when needed, with sensible thresholds.

**Never** assert `count == T/n!` strictly: even an ideal random source has frequency fluctuations. A statistical test failing its threshold does not immediately pinpoint the cause, and a passing test **is not a mathematical proof** of uniformity.

### Reproducible tests

Use fixed seeds to test invariants/edge cases. Log the seed or j-sequence on failure so the exact path can be replayed. If testing rare edge paths, prefer a **scripted RNG** generating the exact choices under test rather than relying on a “lucky” seed.

## 15. Invariants and testing properties

A good test suite includes at least:

1. **Length preserved:** output.length == input.length.
2. **Multiset preserved:** after sorting or frequency counting, elements match before shuffling.
3. **No elements added/removed**: total count unchanged.
4. **Valid path:** at iteration i, 0≤j≤i.
5. **Fixed positions remain unchanged** in subsequent iterations.
6. **Both j=0 and j=i** are valid choices.
7. **n=0, n=1** never call bounded random with bound 0.
8. **n=2** has exactly two permutations with probability 1/2 each.
9. **n=3** has exactly six permutations from valid j sequences.
10. **n=6** exhaustive enumeration yields 720 paths, 720 distinct outputs.
11. **In-place** mutates the input array directly without O(n) copy allocation.
12. **Copy API** leaves input untouched and returns a new array.
13. **Same seed** and same call flow for `Random` give identical output.
14. **Different seeds do not guarantee different outputs**: identical permutations still have nonzero probability.
15. **Arrays with duplicates** preserve exact frequencies of each value.
16. **Never invoke `%` directly** on a source that could cause modulo bias without handling the condition.
17. **Never exclude j=i** unless intentionally wanting a different algorithm.
18. **Never require output != input** in a standard uniform shuffle.
19. **A strong RNG** must be chosen separately if output must be hard to predict.
20. **O(1) access** must hold if claiming O(n) total time for a general container.

### Independent multiset check

For an n-element array, comparing two copies after sorting takes O(n log n) for the check. That **does not change the shuffle algorithm’s complexity**, as it is external test cost.

If the value domain is narrow, frequencies can be counted in a map; however, exact occurrence counts must be compared, not just sums or XORs. Two different arrays can have identical sum and XOR.

## 16. In-place, immutable API, and data types

### In-place shuffling of `int[]`

Suitable when callers allow mutating the input. A function can return `void` and operate directly on the array. Auxiliary space O(1).

### Shuffling on a copy

~~~java
int[] copy = source.clone();
shuffle(copy, rng);
return copy;
~~~

Suitable when the original list must be reused or a function is designed to avoid side effects. Total memory must include the O(n) copy.

### For objects or generic elements

Swapping two elements does not require copying entire objects; only **references** are swapped. One can implement Fisher–Yates for `T[]` with the same loop or use the library:

~~~java
Collections.shuffle(list, random);
~~~

When using large lists, pay attention to structures with good random access like `ArrayList`. For `List<T>` APIs, if using `get(i)`/`set(i)`, especially avoid assuming LinkedList provides O(1) access.

`Collections.shuffle` is a convenient Java API often described as generating permutations with near-uniform likelihood based on a pseudorandom source. However, when a problem asks to **prove the algorithm**, implementing the Fisher–Yates loop directly clarifies the draw domain of j.

### Empty inputs or null references

- Empty: return empty, do not call RNG.
- Single element: leave unchanged.
- `null`: the demo program throws `NullPointerException` via `Objects.requireNonNull`.
- `null` RNG: also throws `NullPointerException`, even for empty input, keeping the API contract consistent.

No need to specially exclude negative values, 0, or duplicates; the algorithm only swaps positions and does no arithmetic on values.

## 17. Partial Fisher–Yates and selecting k elements

If you need **k distinct elements** from n positions with k≤n, you can run just **k iterations** of Fisher–Yates without shuffling the rest.

### Selecting k elements placed at the end of the array

~~~text
for i=n-1 downTo n-k:
    j=uniformRandomInteger(0,i)
    swap(a[i],a[j])

selected = a[n-k..n-1]
~~~

After k iterations, the elements placed into the last k positions form an **ordered sample without replacement**. If order does not matter, the chosen set of k elements is uniform over k-combinations under the same RNG assumptions as Fisher–Yates.

Time O(k) for the swaps, O(1) auxiliary memory if mutating the array directly and excluding output. If k elements must be returned in a separate array, output is O(k).

### Care when k=0 or k=n

- k=0: no swaps, empty selection.
- k=n: performs n iterations per the formula above, where iteration i=0 has the sole choice j=0. The last iteration can be omitted to use n−1 iterations like standard shuffle.
- k>n or k<0: must reject input or follow a separate convention; never use negative indices.

### Compared with reservoir sampling

**Reservoir sampling** solves picking k elements from a **data stream** when n is unknown beforehand or not stored entirely in memory. Fisher–Yates is usually natural when an n-element array is already in RAM. Both can produce uniform random samples, yet data access conditions and storage constraints differ.

### Taking the first k from a full shuffle

Another simple approach is shuffling everything in O(n), then taking the first k elements. It is distributionally right, though it does more work than needed when k is very small and n is very large.

## 18. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Drawing j randomly from [0,n−1] every step | Biased permutation distribution | Choose [0,i] in backward loop |
| Writing `nextInt(i)` | Excludes j=i, not uniform over all permutations | `nextInt(i+1)` |
| Calling `nextInt(0)` when i=0 | Java throws exception | Stop at i>0 |
| Intentionally picking j from [0,i−1] yet calling it Fisher–Yates | Produces Sattolo variant | Name the right algorithm |
| Omitting the j=i branch | Misses identity permutation | Allow self-swaps |
| Doing `randomInt % bound` manually | Modulo bias | Use bounded RNG |
| Sorting with random comparator | Violates comparator contract | Use Fisher–Yates |
| Not locking selected region | Can re-swap fixed positions | Restrict j to unfixed region |
| Using forward loop with backward j range | Breaks uniformity proof | Keep standard loop/range pairs |
| Creating new RNG each step with same seed | Abnormal choice dependence | Create RNG once |
| Thinking same seed is secure | Shuffle is predictable | SecureRandom for security needs |
| Thinking every shuffle must differ from input | Excludes a valid permutation | Accept identity |
| Treating duplicate values as lack of uniformity | Confuses position with value | Label elements during proof |
| Testing only multiset and claiming uniformity proved | Misses bias | Prove/test distribution |
| Testing only one seed | Fails to cover all branches | Scripted choices and exhaustive checks |
| Asserting exact equal frequencies | Random tests suffer false failures | Allow statistical fluctuations |
| Using LinkedList with indexed get/set | Can become O(n²) | ArrayList/array or suitable API |
| Copy function mutating original array | Side effect | Clone before shuffling |
| Allowing j to exceed i | Modifies fixed suffix | Validate j∈[0,i] |
| Not checking k in partial shuffle | Out of range | Require 0≤k≤n |
| Treating `Random` as cryptographic | Not unpredictable | SecureRandom/secure design |
| Assuming shuffle alone ensures application fairness | Ignores RNG source and operations | Audit RNG, process, operations |

## 19. Practice exercises

1. List all permutations of [0,1,2].
2. Compute the probability of each permutation when n=3 and shuffling uniformly.
3. Trace backward Fisher–Yates on [0,1,2,3,4] with j=[1,0,2,0].
4. Explain why the trace output is [4,3,2,0,1].
5. Prove position n−1 is chosen uniformly from n elements.
6. Prove each permutation has probability 1/n! via conditional probability.
7. State the invariant of the fixed suffix.
8. Explain why j=i must be valid.
9. Compare `rng.nextInt(i+1)` with `rng.nextInt(i)`.
10. Show `nextInt(0)` is never called for n=0,1.
11. Construct a counterexample for “each step picks j across the whole array”.
12. Enumerate all 27 paths of the flawed algorithm for n=3 and count each outcome.
13. Explain why mapping 8 uniform states to 6 values via modulo is biased.
14. Explain rejection sampling to eliminate modulo bias.
15. Implement `shuffle(int[],RandomGenerator)` with O(1) auxiliary space.
16. Implement `shuffledCopy` without modifying input.
17. Implement a scripted picker accepting a j sequence and rejecting invalid indices.
18. Test empty, single-element, and two-element arrays.
19. Verify the multiset after shuffling an array with negative numbers and duplicates.
20. Enumerate all paths for n=5; verify 120 permutations.
21. Enumerate all paths for n=6; verify 720 permutations.
22. Write a test ensuring the already-chosen suffix is never touched again.
23. Create two `new Random(2026L)` RNGs and verify repeatable outputs.
24. Explain why matching outputs for the same seed do not prove an RNG is secure.
25. Replace `Random` with `SecureRandom` and explain how the goal changes.
26. For [A,A,B], compute the probability of each distinct value sequence.
27. Generalize the proof for c₁,c₂,… groups of duplicate elements.
28. Implement the forward Fisher–Yates variant j∈[i,n−1].
29. Implement Sattolo and compare the output set with Fisher–Yates for n=4.
30. Distinguish Sattolo from uniform sampling over all derangements.
31. Use a fixed seed for reproducible tests and log the j sequence on failure.
32. Run a statistical test for n=3 with many samples; do not assert strictly equal counts.
33. Compare O(n) Fisher–Yates with O(n log n) random-key sorting.
34. Analyze why indexed LinkedList access can turn shuffle into O(n²).
35. Implement shuffle on an object array `T[]` preserving original references.
36. Perform partial shuffle selecting k=3 from n=10, verifying no repeated positions.
37. Prove selecting the last k positions via partial Fisher–Yates gives a uniform k-combination.
38. Compare partial shuffle with reservoir sampling for streaming data.
39. Explain why two independent shuffles can produce the same permutation.
40. Distinguish testing permutation correctness from distribution correctness.

## 20. Checklist and summary

Before using Fisher–Yates, verify:

- Does the task require a **uniform permutation** or special constraints (no identity, no fixed points...)?
- Are elements distinguished by **position/ID** or only by displayed value?
- Does the backward loop run i from n−1 down to 1?
- At iteration i, is j uniform in **[0,i] inclusive of i**?
- Does the bounded API use `nextInt(i+1)` rather than `nextInt(i)`?
- Have modulo bias and improper RNG re-creation been avoided?
- Does the completed suffix remain untouched after iteration i?
- For n=0,1, are calls to bounded random with bound 0 avoided?
- Is it clear whether the function mutates in place or returns a copy?
- Does the RNG match the goal: seeded reproducibility, simulation, or security?
- Have duplicate-value arrays, multiset preservation, and exhaustive small paths been tested?
- Are proofs of uniformity distinguished from finite statistical tests?
- If using a list, is indexed access O(1)?
- If selecting k instead of shuffling all n, are partial shuffle/reservoir more suitable?
- Have you avoided confusing Fisher–Yates with Sattolo or random-comparator sort?

**Conclusion:** Fisher–Yates places a random element into the end of the unfixed region via a draw **j uniform in [0,i]** and a swap. The fixed region is never modified again. Iterations have n,n−1,…,2 choices respectively, so any specific permutation has probability:

~~~text
1/n * 1/(n-1) * ... * 1/2 = 1/n!
~~~

With an O(1)-access array, the algorithm runs in **O(n) time** and **O(1) auxiliary space** in place. Uniformity depends on **how indices are chosen** and the **RNG source**, not merely on results looking random. In Java 17, `rng.nextInt(i+1)` expresses the exact choice domain; seeded `Random` supports reproducible tests, while `SecureRandom` is better suited when unpredictability is required. Separating **permutation correctness**, **probabilistic uniformity**, and **random-source security** is the key to applying Fisher–Yates properly.
