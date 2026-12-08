# Problem Hardness and the Cost of a Specific Algorithm

When hearing a remark such as **“This problem has O(n²) complexity”**, immediately ask: **are we talking about the problem itself, or just one algorithm being used to solve it?**

These two concepts are related but not identical:

- **The cost of a specific algorithm** is the number of computational steps, amount of memory, number of accesses, number of oracle queries, or other resources that **a defined procedure** consumes on an input of size n. For example, a brute-force algorithm that finds two elements summing to a target uses O(n²) pair checks in the worst case.
- **The computational hardness of a problem** considers the resources required to solve **every valid input of the problem**, allowing the choice of **any valid algorithm** within a specified model of computation. To prove that a problem truly requires significant resources, one usually needs a **lower bound** or a complexity-class result, not merely a slow implementation.

A problem having an O(n²) solution **does not mean** every algorithm solving that problem must take Ω(n²). If an O(n log n) or O(n) algorithm is found, we have improved the cost of the solution, while **the problem being solved remains the exact same problem**.

Conversely, finding a very slow algorithm for an easy problem does not make that problem NP-hard. For example, sorting n numbers by testing every permutation can take factorial time, yet we still have **O(n log n) merge sort**.

This lesson belongs to the **Problem Hardness** topic and rigorously presents the distinction between:

- Problem specification, an instance, an algorithm, and a run.
- Upper bounds / lower bounds, Big O / Ω / Θ, and optimality.
- Cost in time, memory, and model of computation.
- Worst-case, average-case, randomized expected, best-case, and amortized analysis.
- Scale n, input size in **bits**, number encoding, and pseudo-polynomial algorithms.
- Complexity classes **P, NP, NP-hard, NP-complete**, reductions, and the limits of what can be concluded.
- Examples of the same problem having multiple algorithms with different costs.
- A standalone **Java 17+** program comparing three algorithms for the Two Sum problem, handling integer edge cases, independent testing, and practical algorithm selection criteria.

**Reading principle:** never call an O(f(n)) cost the “inherent hardness of the problem” simply because it is the first algorithm that comes to mind.

## 1. Four entities to distinguish

### Problem

A problem is a **mapping rule from the set of valid inputs to the required output**. For example:

**TWO-SUM-EXISTS**: given an array of n integers and a target T, ask whether there exist **two distinct indices** i<j such that a[i]+a[j]=T.

The output is only **true/false**.

### Instance

An instance is **one concrete piece of input data** for the problem:

~~~text
array = [2, 7, 11, 15]
target = 9
answer = true
~~~

Another instance:

~~~text
array = [1, 2, 3]
target = 100
answer = false
~~~

Two instances follow the same problem rule, yet can lead to different numbers of steps in an algorithm.

### Algorithm

An algorithm is a finite procedure, specified clearly enough to produce the correct output for **every valid instance**.

TWO-SUM-EXISTS has multiple algorithms, for example:

- Check every pair i<j.
- Sort a copy of the array and use two pointers.
- Scan once, storing seen numbers in a HashSet.

### Run

A run is the application of **a specific algorithm** on **a specific instance**, in a specific execution environment. It has measurable costs such as number of comparisons, execution time, and heap usage.

**Do not equate** the runtime of a single run with the asymptotic complexity of the algorithm, or with the hardness of the entire problem.

## 2. A decision problem specification differs from search and enumeration problems

One topic can have multiple variants differing in their output:

| Problem | Input | Output |
| --- | --- | --- |
| Two Sum — decision | Array and T | Whether two distinct indices exist or not |
| Two Sum — find one solution | Array and T | One valid pair of indices or non-existence |
| Two Sum — count | Array and T | Number of index pairs i<j satisfying the sum |
| Two Sum — enumerate | Array and T | All pairs of indices |
| Two Sum — closest to target | Array and T | Pair whose sum is closest to T under a specific rule |

These variants **do not automatically have the same optimal cost**.

For example, if every element of an n-element array equals 0 and T=0, the number of pairs i<j is:

**n(n−1)/2**.

If one must **print all pairs**, the output alone has Θ(n²) elements. A program cannot output Θ(n²) pairs in o(n²) write operations under a model where each pair must be explicitly written.

However, the problem that **only decides whether a pair exists** can return true very early, and in general has solutions better than enumerating everything.

### Distinguishing values from indices

Two Sum in this lesson requires **two distinct positions**. Two elements with the same value can still form a pair if they are at two different positions.

~~~text
[3, 3], target=6 -> true
[3], target=6    -> false
~~~

A single value 3 must not be used twice to pair with itself.

## 3. The cost of an algorithm is a function of the input

Given an algorithm A and an instance x. Let:

**T_A(x)** be the number of steps (or an abstract time quantity) that A performs on x.

If n is the input size, the worst-case time is defined by taking the maximum over instances of the same size:

**T_A^worst(n)=max T_A(x) over x of size n**,

when the set of instances of size n is finite, or using supremum where appropriate.

Similarly:

**S_A(x)** is the memory used on instance x, and:

**S_A^worst(n)** is the worst case for size n.

### Clarifying what “n” is

- For an array of 32-bit integers: n is usually the **number of elements**, and the encoding size is Θ(n) words.
- For a graph: input size can be described by **V vertices and E edges**.
- For an integer N encoded in binary: the input size is **Θ(log N) bits**, not N.
- For a string: n is the number of characters, while byte size also depends on the encoding.
- For big-integer geometry problems: the time of coordinate multiplication also depends on the **bit-length** of the coordinates.

If O(n) is written without specifying what n represents, the analysis can be misleading.

## 4. Big O, Big Omega, and Big Theta

The three asymptotic notations have distinct meanings:

- **f(n)=O(g(n))**: an asymptotic **upper bound**; there exist constants c, n₀ such that f(n)≤c·g(n) for n≥n₀.
- **f(n)=Ω(g(n))**: an asymptotic **lower bound**; there exist c>0, n₀ such that f(n)≥c·g(n) for n≥n₀.
- **f(n)=Θ(g(n))**: simultaneously has matching upper and lower bounds.

For example:

**3n²+7n+10 = Θ(n²)**.

Therefore, it is also true that this function is O(n³) and Ω(n), but those two loose labels are **not tight**.

### Big O does not automatically mean “worst-case”

Big O notation only states an asymptotic relationship. One can write:

- T_worst(n)=O(n²).
- T_average(n)=O(n).
- E[T_random(n)]=O(n log n).

What matters is stating **which cost function** is being bounded by Big O.

### Do not confuse two kinds of lower bounds

A lower bound on **the cost of algorithm A** is not equivalent to a lower bound on **all algorithms solving problem P**. To prove that a problem truly requires Ω(g(n)) in model M, one must prove that every valid algorithm in M needs at least that amount of resources in a defined sense.

## 5. Problem hardness: optimal over all valid algorithms

Suppose we choose a model of computation M and a cost metric. One conceptual way to view the **time hardness** of problem P is to consider:

**T*_P(n) = inf over all algorithms A solving P of T_A^worst(n)**,

noting that this is a **conceptual description**, while formal complexity theory usually studies **complexity classes, upper/lower bounds, machine models, and asymptotic time** rather than an immediately computable concrete expression T*.

Key points:

- Proving that **there exists an O(f(n)) algorithm** establishes an **upper bound** on the problem's hardness.
- Proving that **every algorithm requires Ω(g(n))** establishes a **lower bound** for the problem under the chosen model.
- If upper and lower bounds match up to a constant factor, one can state an optimal complexity **Θ(f(n))** in that model.
- Without a matching lower bound, **one should not claim that an existing algorithm is optimal**.

### A slow algorithm is not evidence that a problem is hard

If someone searches for an element in an array using an algorithm that checks every permutation, that is merely an inefficient solution. There is no reason to conclude that simple search is a hard problem based solely on this implementation.

Similarly, an O(2^n) algorithm for a problem does not prove that the problem **cannot** be solved in polynomial time.

## 6. Central example: three solutions to the same Two Sum problem

Fixed specification:

**Input:** an array a of signed 32-bit integers of length n, and a target T of type long.

**Output:** true if there exist i<j such that **(long)a[i]+(long)a[j]=T**, and false otherwise.

The following three algorithms answer **the exact same question**, yet their costs differ.

| Algorithm | Time | Auxiliary Space | Conditions |
| --- | --- | --- | --- |
| Brute force all pairs | O(n²) worst-case | O(1) | No extra data structures needed |
| Merge sort copy + two pointers | O(n log n) worst-case | O(n) | Preserves original array, uses copy memory |
| HashSet of seen values | O(n) **expected** | O(n) | Depends on hashing cost/distribution assumptions |

None of the algorithms alters the meaning of the problem: all three must use **two distinct indices** and handle integer sums accurately.

### Distinguishing complexity from the result on a single input

With [2,7,11,15] and T=9, brute force can find the pair on the very first check. A fast best-case does not turn the **worst-case** complexity of brute force into O(1) for all instances.

## 7. Algorithm A: try all pairs

Simple approach:

~~~text
for i = 0 .. n-1:
    for j = i+1 .. n-1:
        if a[i]+a[j] == T:
            return true

return false
~~~

### Proof of correctness

If the algorithm returns true, it has just found i<j whose sum equals T, so the answer is correct.

If it returns false, the algorithm has examined **every** pair of indices i<j without finding a valid pair. Therefore no solution exists.

### Cost

The number of distinct pairs is:

**n(n−1)/2**.

If no pair satisfies the condition, the algorithm checks all of them, so:

**T_worst(n)=Θ(n²)** for n≥2 under the model where each word comparison/addition costs O(1).

Auxiliary space is O(1) excluding the input array.

### When to choose it?

- n is very small.
- Simple code and easy verification are needed.
- Insufficient RAM for additional data structures.
- Used as a **brute-force oracle** to test more optimal algorithms.

**Do not conclude that Two Sum has Θ(n²) hardness** merely from the brute-force solution.

## 8. Algorithm B: sort then two pointers

First copy the array and sort it in non-decreasing order:

**b₀≤b₁≤...≤bₙ₋₁**.

Set:

**left=0**, **right=n−1**.

While left<right:

- Compute **sum=(long)b[left]+b[right]**.
- If sum=T, return true.
- If sum<T, increment left.
- If sum>T, decrement right.

If the two pointers meet without finding a pair, return false.

### Why discard the left pointer when sum<T?

Because the array is sorted in non-decreasing order, for all j≤right:

**b[left]+b[j] ≤ b[left]+b[right] < T**.

Thus the element at left cannot form a valid pair with any remaining element in the candidate range. Discarding it is safe.

### Why discard the right pointer when sum>T?

Symmetrically, for all i≥left:

**b[i]+b[right] ≥ b[left]+b[right] > T**.

Therefore the element at right cannot participate in a valid pair within the current range.

### Cost and space

- Merge sort: **O(n log n)** worst-case, O(n) auxiliary space.
- Two pointers: **O(n)** time, O(1) auxiliary space beyond the sorted array.
- Total: **O(n log n)** worst-case time and **O(n)** auxiliary space.

A **custom merge sort** is used in the Java program so that the O(n log n) worst-case bound is explicit, rather than assuming an unproven worst-case bound for every QuickSort variant.

### Preserve the input or not?

If modifying the input is permitted, one can sort in place with a suitable algorithm and save copy memory depending on the choice. In this lesson, the program **sorts a copy** to preserve the input, because that is a design requirement that can affect cost.

## 9. Algorithm C: hash table

Scan elements from left to right, storing seen values in a HashSet.

For the current element x, we need to know whether the number:

**need=T−x**

appeared earlier.

~~~text
seen = empty set

for each x in array:
    if (T-x) is in seen:
        return true
    add x to seen

return false
~~~

### Proof of correctness

When examining index j, the set `seen` contains exactly the values at indices i<j (duplicate values may be collapsed while still representing existence).

If `need` is in `seen`, there is an i<j such that a[i]=T−a[j], meaning a[i]+a[j]=T.

If the entire scan finishes without finding one, no pair i<j exists; because every pair has a larger index and was checked when visiting that larger index.

### Why check before adding x?

With the input:

~~~text
[3], T=6
~~~

if 3 is added first and then `need=3` is checked, the algorithm could use **the same single element twice** and falsely return true.

The correct order is **`contains(need)` first, `add(x)` after**.

### Cost

If HashSet operations cost **O(1) expected** under the chosen model and hashing assumptions, total expected time is **O(n)**.

Auxiliary space holds at most n distinct values: **O(n)**.

Do not call this O(n) cost a **hashing-independent worst-case** guarantee. Hash collisions, key distributions, table structure, and allocation overhead can affect real-world behavior.

### Why can it be faster yet consume more RAM?

HashSet requires object/bucket metadata, allocated memory, and hash computation. Brute force only needs two loops and a few variables. When n is small, the constant overhead of HashSet can make it run slower despite better asymptotic complexity.

## 10. Why the three algorithms do not prove the optimal hardness of Two Sum

The three algorithms provide **upper bounds** for the Two Sum problem in their respective models:

- O(n²) via brute force.
- O(n log n) via merge sort.
- O(n) expected via hashing.

A better upper bound **supersedes** an older upper bound under the same applicability conditions. However, a table of algorithms does not by itself prove a **matching lower bound**.

We must inspect the **model of computation**:

- On word-RAM with 32-bit integers, techniques exploiting a finite key universe or radix/counting-based methods may exist.
- In a comparison-only model, problem structure and lower bounds must be analyzed separately.
- If numbers are arbitrary-precision integers, subtraction and hashing depend on the bit-length of the numbers; operations are no longer automatically O(1).

One cannot deduce that **Two Sum has Θ(n) hardness** merely from seeing a HashSet version run in O(n) expected time without stating the corresponding assumptions and required lower bound.

### Input-reading lower bound

For a problem that must distinguish many different inputs, one can prove that a minimum amount of information must be read in the worst case under a specific model. Yet an Ω(n) claim must come with an **adversary/decision-tree argument or access model**, not merely “the array has n elements so every algorithm must touch every cell on every run.”

## 11. Example of a matching lower bound: comparison-based sorting

The problem of sorting n distinct keys using **two-key comparison** queries is a standard example of a lower bound.

There are **n!** input permutations to distinguish. A deterministic comparison algorithm can be represented as a **binary decision tree**; to determine the correct order in the worst case, the tree needs enough leaves to distinguish all permutations.

Therefore the worst-case depth is at least:

**ceil(log₂(n!))=Ω(n log n)**.

Merge sort achieves the upper bound:

**O(n log n)** comparisons in the worst case.

Thus, in the **comparison sorting model**, the problem has complexity:

**Θ(n log n)** in worst-case comparisons.

### Why doesn't Counting Sort contradict this?

Counting sort for n integers within a range of K possible values can run in:

**O(n+K)**.

It **does not use comparisons only**, but directly exploits value structure to build a frequency table. It also depends on K and uses O(n+K) or O(K) memory depending on the variant.

The Ω(n log n) lower bound of **comparison sorting** does not apply to an algorithm outside the pure comparison model.

This is a prime example showing that **hardness must be tied to the model of computation and the input contract**.

## 12. Input restrictions change the problem

Compare two problems:

- **Sorting-A:** sort n keys that can only be compared, with no knowledge of internal representation.
- **Sorting-B:** sort n integers in 0..255.

Sorting-B has additional value-range structure; Counting Sort only needs 256 counters and n output slots if stability is required. Sorting-A lacks the ability to index into a table by value in that way.

Similarly:

- Shortest path on an **unweighted graph** can be solved with BFS.
- Shortest path with **nonnegative weights** can use Dijkstra with a suitable data structure.
- If negative edges are allowed without negative cycles affecting the destination, an algorithm valid under different assumptions such as Bellman–Ford is needed.

Changing input constraints can change the **problem class**, not merely an implementation detail. One must not apply a faster algorithm that is only valid on a subset of inputs and claim to have solved the **general problem**.

## 13. Worst-case, average-case, expected, and best-case

For the same algorithm, there are several kinds of cost:

**Best-case:** the most favorable input for a given n.

**Worst-case:** the most unfavorable input for a given n.

**Average-case:** average over **a specified probability distribution on inputs**. One cannot state average-case O(n) without specifying the distribution or assumptions.

**Expected runtime of a randomized algorithm:** expectation over the **internal randomness of the algorithm**, which can be evaluated on a fixed input.

### Distinguishing expected from average-case

- Randomized QuickSort has an **expected O(n log n)** comparison analysis under a proper random pivot mechanism.
- Deterministic QuickSort can hit O(n²) worst-case if pivot choices are poor for a family of inputs.
- HashSet is commonly analyzed as O(1) expected per operation under hash-table assumptions; that is not a proof that every run uses O(1) operations.

On a single input, two runs of a randomized algorithm can take different amounts of time. Average-case over inputs and expected over internal randomness are not the same statement.

## 14. Amortized complexity

**Amortized complexity** examines the total cost of a **sequence of operations** so that occasional large costs are spread across many cheap operations.

For example, a dynamic array that doubles its capacity when full:

- A single append may need to copy O(n) elements.
- Yet with a capacity-doubling strategy and standard runtime contracts, **n appends** take O(n) total copy/insert operations.
- Therefore append takes **O(1) amortized**.

This does not mean:

- Every actual append takes O(1).
- Simply randomizing inputs makes append O(1) expected.
- Amortized O(1) is a lower bound of the problem.

Amortized is a method for **analyzing cost across multiple operations of an algorithm/data structure**, not a new problem hardness class.

## 15. Time and space: one solution has multiple kinds of cost

The same algorithm can be evaluated by:

- **Time**: number of steps or operations.
- **Auxiliary space**: beyond the input data, excluding output depending on convention.
- **Data read/written**: number of I/O operations or cache misses.
- **Number of comparisons**, **number of hashes**, **number of oracle queries**, **network cost**.
- **Parallelizability**: span depth, total work, number of machines.
- **Accuracy and success probability** for randomized/approximation algorithms.

Brute-force Two Sum uses O(1) auxiliary space; merge sort uses O(n); hash set also uses O(n). If RAM is severely constrained, a slower-time algorithm can be the sensible choice.

### Do not treat Big O as a concrete number of seconds

O(n log n) does not tell you:

- How long one comparison takes.
- How many objects HashSet allocates or how much GC it triggers.
- Whether the data fits in CPU cache.
- Whether the JVM JIT has warmed up.
- I/O speed and environment configuration.

Big O describes **asymptotic trends**, and cannot replace empirical benchmarking and profiling.

## 16. Input size in bits and operation cost

A crucial theoretical mistake is using the numeric value **N** as the input size even though N is written using only:

**L=Θ(log₂ N)** bits.

For example, an algorithm looping i from 1 to N takes O(N) steps. Yet if the input is just N encoded in binary, then:

**N can be roughly 2^L**.

Hence O(N) is **exponential in the bit length L**, not polynomial in L.

### The word-RAM model

When elements are 32-bit ints and addition/comparison on a fixed word are counted as O(1), familiar O(n) or O(n²) tables have their standard meaning.

### Bit complexity

When integers have B bits, addition/subtraction may require Θ(B) bit operations, while multiplication/division depends on the arithmetic algorithm used. If n numbers have varying bit-lengths, the costs of reading, comparing, hashing, and summing must also account for bit size.

**You cannot switch all numbers from int to BigInteger and keep all O(1) claims for arithmetic operations** without changing the model.

## 17. Pseudo-polynomial: Subset Sum and Knapsack examples

Given **nonnegative** integers a₁,...,aₙ and a target S, the **SUBSET SUM** decision problem asks whether there is a subset summing to exactly S.

A basic dynamic programming algorithm marks reachable sums from 0 to S:

**O(nS) time**, **O(S) space** for an appropriate 1D variant.

Viewed in terms of n and the numeric value S, this looks polynomial.

However, S is encoded in binary using:

**Θ(log(S+1)) bits**.

When S is large, on the order of 2^n, O(nS) is **exponential in the number of bits representing S**. Therefore we call this algorithm **pseudo-polynomial**, not a general polynomial-time algorithm in the input length.

### Connection to hardness

The decision problem SUBSET SUM with general binary input is **NP-complete**. The existence of an O(nS) DP **does not contradict** that result, because O(nS) is not necessarily polynomial in the input bit length.

The 0/1 Knapsack problem also has pseudo-polynomial DP algorithms by capacity or total value depending on the variant, though the variant and value domain must be clearly stated.

### When is DP still useful?

If S is small (for example tens of thousands) even with moderate n, O(nS) DP can be very fast in practice. A problem being NP-complete does not mean **every instance is hard**.

## 18. Class P: at least one polynomial-time algorithm exists

In complexity theory, **P** is the class of **decision problems** solvable by a deterministic Turing machine in polynomial time with respect to **input length**.

An important condition:

> A problem belongs to P if **there exists an algorithm correct for every instance** that runs in polynomial time in the input size.

Not every algorithm solving that problem has to be polynomial.

For example:

- An inefficient brute-force algorithm might take O(2^n).
- If another O(n³) algorithm exists, the problem is still in P.

Therefore, **“algorithm A takes exponential time” does not prove that the problem is not in P**.

### Two Sum as an example in P

With an int array and a long target, merge sort + two pointers runs in O(n log n) on word-RAM, demonstrating a polynomial solution. It can be expressed in the corresponding standard machine model to show this decision problem is in P.

Even if someone writes a version trying all pairings that takes huge time, that does not change the conclusion that a polynomial-time solution exists.

## 19. Class NP: a polynomial-time verifiable certificate exists

**NP** is the class of decision problems whose **YES certificates** can be verified in polynomial time by a deterministic verifier, with the certificate size also polynomial in the input.

Equivalently, it is the class of decision problems solvable in polynomial time by a nondeterministic Turing machine.

### SAT example

Given a Boolean formula. Is there a true/false assignment to the variables that makes the formula true?

A YES certificate is a **variable assignment**. We can substitute the variable values and evaluate the formula in time polynomial in the formula length.

Thus SAT belongs to NP.

This **does not say every NO certificate can also be checked in the same way**, nor does it automatically imply a deterministic polynomial-time algorithm exists to find an assignment.

### P is a subset of NP

If a decision problem can be solved in polynomial time, we can use the solver itself as the verifier, so:

**P ⊆ NP**.

Whether **P equals NP** remains an open problem. One must not claim that P≠NP has been proven.

## 20. NP-hard and NP-complete

**NP-hard** (under an appropriate polynomial-time reduction, usually many-one reductions) means every problem in NP can be reduced to the problem in question in polynomial time.

**NP-complete** means both:

1. The problem belongs to **NP**.
2. The problem is **NP-hard**.

### Examples

- **SAT** (decision) is NP-complete.
- **3-SAT** is NP-complete.
- **SUBSET SUM decision** with general binary data is NP-complete.
- **Hamiltonian Cycle decision** is NP-complete.
- **Traveling Salesperson decision** (whether there is a tour of total cost ≤B, under a suitable input encoding) is NP-complete.

These examples must be understood with the proper **decision** variant and encoding assumptions.

### NP-hard does not automatically mean “in NP”

An optimization problem, a non-decision problem, or even an undecidable problem can be NP-hard under an appropriate reduction definition. Therefore:

**NP-hard does not imply NP-complete.**

### NP-complete does not automatically mean every instance is hard

Some SAT instances are very easy; for instance, a formula containing x∧¬x immediately reveals a contradiction. Complexity-class hardness is a statement about **the entire family of instances and resource bounds**, typically worst-case, and does not predict the runtime of an arbitrary single input.

## 21. The direction of reduction matters greatly

To prove a new problem B is **NP-hard**, a standard approach is to pick a known NP-hard problem A and construct a polynomial-time reduction:

**A ≤ₚ B**.

This means: **every instance of A** can be transformed into an instance of B in polynomial time such that the YES/NO answer is preserved.

If B has a polynomial-time algorithm, we apply the reduction and then run B's algorithm to solve A in polynomial time. Since A is already NP-hard, B is at least as “hard” in the sense of the reduction.

### Common wrong-direction error

If one only proves:

**B ≤ₚ A**

with A being NP-hard, one only shows that B is **no harder than A** under that type of reduction. This is **not sufficient** to prove B is NP-hard.

For example, an easy problem can be reduced to a hard problem; that direction does not make the easy problem NP-hard.

### To prove NP-complete

Two independent parts are needed:

- Prove **B ∈ NP** via a polynomial-time certificate/verifier.
- Prove **A ≤ₚ B** from a known NP-hard problem A.

Writing “since no polynomial-time algorithm has been found for B, B is NP-hard” is **invalid**.

## 22. Why “no fast algorithm yet” is not a lower bound

A problem can be studied for years without anyone knowing an optimal O(n²) or O(n log n) algorithm. That does not by itself prove faster algorithms are impossible.

Establishing a **lower bound** requires a rigorous argument:

- Decision trees in a comparison model.
- Adversary arguments on the amount of information that must be read.
- Reductions from problems with established lower bounds or hardness classes.
- Algebraic, information-theoretic, or specialized complexity techniques.

For many problems, **a gap still remains between the best upper bound and the known lower bound**.

### Running fast in a benchmark is not a proof either

If we run 10,000 cases and observe near-linear scaling, we have an empirical result. It does not prove worst-case O(n), because rare inputs causing O(n²) may exist.

Similarly, if an O(n log n) algorithm measures slower than O(n²) at n=20, that does not refute asymptotic analysis.

## 23. Classification results depend on the variant

A topic can have:

- A **decision** version.
- A **find-one-solution** version.
- An **optimization** version.
- A **solution-counting** version.
- A **full-enumeration** version.
- An **approximation within tolerance** version.

Variants may be related via reductions, yet classification results cannot be transferred **arbitrarily**.

For example:

- SAT: asks whether a satisfying assignment exists (decision).
- #SAT: counts the number of satisfying assignments; this is a counting problem and should not be labeled “NP-complete” like a decision problem without explaining the transformation.
- An optimization TSP can be NP-hard, while the decision variant with a suitable threshold B is NP-complete.

### Output size can be a lower bound

If a problem requires printing 2^n subsets, the output alone has size at least Ω(2^n), even though checking whether a subset satisfying a simple condition exists might be fast.

One must not compare an enumeration algorithm against a decision algorithm and claim the faster decision algorithm solves the entire enumeration requirement.

## 24. Practical scale, parameters, and FPT algorithms

An algorithm running in time:

**O(2^k · n³)**

is **fixed-parameter tractable (FPT)** with respect to parameter k if n is the remainder of the input size and k is treated as a distinguished parameter.

It can be efficient when k is small, even though the algorithm is exponential in k. Conversely, if k grows with n, the 2^k factor can dominate completely.

### Why doesn't this contradict classical hardness?

Classical complexity typically measures all inputs by total bit length. Parameterized complexity introduces a **structural parameter** that can reflect why many practical instances are easier than the general worst case.

For example, some hard graph problems have fast algorithms when **treewidth, solution size, number of outlier vertices, or another parameter** is small. One must not claim an NP-hard problem has become P merely because an FPT algorithm in k exists.

### Small numbers and pseudo-polynomiality

The “small S” condition in Subset Sum DP is a form of exploiting numeric structure in the input. The general problem can still be NP-complete.

## 25. Reading complexity accurately in graph problems

On a graph with V vertices and E edges:

**BFS:** O(V+E) with an adjacency list and suitable queue operations. However, if the input provides a **V×V adjacency matrix**, merely scanning edges can require O(V²) in that representation.

**Dijkstra:** on nonnegative weights, cost depends on the priority queue structure, e.g., O((V+E) log V) with a binary heap under the appropriate model and implementation.

**Bellman–Ford:** typically O(VE), capable of handling negative edges and detecting negative cycles reachable from the source in the standard way.

One cannot say “shortest-path hardness is O(VE)” merely from writing Bellman–Ford, or say “Dijkstra solves every graph faster” when negative weights invalidate its applicability condition.

### Input and solution definitions must stay fixed

When comparing two algorithms, ensure they solve for the **same output** on the **same class of valid inputs**. If a fast algorithm only solves a narrower case, that is an input-assumption tradeoff, not automatically an improvement for the general problem.

## 26. Standalone Java 17+ code: same problem, three different costs

The program demonstrates **TWO-SUM-EXISTS** on an int array and a long target.

It includes:

1. **bruteForce:** exhaustively checks pairs i<j, O(n²) worst-case, O(1) auxiliary space.
2. **mergeSortTwoPointers:** copies input, runs O(n log n) worst-case merge sort then O(n) two pointers, O(n) auxiliary space.
3. **hashSetOnePass:** single pass, checks before adding to HashSet, O(n) expected time, O(n) space.
4. Thirteen input cases including negative numbers, duplicate values, empty array, two Integer.MIN_VALUE/MAX_VALUE values, and Long.MIN_VALUE target.
5. Cross-checks the results of all three methods in each example; if they differ, throws an AssertionError.

### Overflow protection

The sum of two int values can exceed int:

**Integer.MAX_VALUE + Integer.MAX_VALUE = 4294967294**.

Therefore brute force and two-pointer cast to **long before addition**.

The HashSet algorithm computes need=T−x. To prevent overflow when target is an extreme long, the program first checks:

**2·Integer.MIN_VALUE ≤ T ≤ 2·Integer.MAX_VALUE**.

If T lies outside this interval, no two ints can sum to T; return false immediately. After this check, T−(long)x has a bounded range and is guaranteed to fit in long; `need` is cast to int only after checking the int range.

**Save file: ProblemVsAlgorithmCostDemo.java**

~~~java
import java.util.Arrays;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public class ProblemVsAlgorithmCostDemo {

    static final long MIN_PAIR_SUM =
            2L * Integer.MIN_VALUE;

    static final long MAX_PAIR_SUM =
            2L * Integer.MAX_VALUE;

    // A: O(n^2) worst-case time, O(1) extra memory.
    static boolean bruteForce(int[] values, long target) {
        Objects.requireNonNull(values, "values");

        for (int i = 0; i < values.length; i++) {
            for (int j = i + 1; j < values.length; j++) {
                long sum = (long) values[i] + values[j];

                if (sum == target) {
                    return true;
                }
            }
        }

        return false;
    }

    // Stable merge sort on a COPY of the input array.
    // The sorting phase has O(n log n) worst-case time.
    static int[] sortedCopy(int[] values) {
        int[] sorted = Arrays.copyOf(values, values.length);
        int[] buffer = new int[sorted.length];

        mergeSort(sorted, buffer, 0, sorted.length);
        return sorted;
    }

    // [from,to) is a half-open interval.
    static void mergeSort(
            int[] a, int[] buffer, int from, int to) {

        if (to - from <= 1) {
            return;
        }

        int middle = from + (to - from) / 2;

        mergeSort(a, buffer, from, middle);
        mergeSort(a, buffer, middle, to);

        int i = from;
        int j = middle;
        int k = from;

        while (i < middle && j < to) {
            if (a[i] <= a[j]) {
                buffer[k++] = a[i++];
            } else {
                buffer[k++] = a[j++];
            }
        }

        while (i < middle) {
            buffer[k++] = a[i++];
        }

        while (j < to) {
            buffer[k++] = a[j++];
        }

        System.arraycopy(
                buffer, from, a, from, to - from);
    }

    // B: O(n log n) worst-case time, O(n) extra memory.
    static boolean mergeSortTwoPointers(
            int[] values, long target) {

        Objects.requireNonNull(values, "values");

        int[] sorted = sortedCopy(values);
        int left = 0;
        int right = sorted.length - 1;

        while (left < right) {
            long sum = (long) sorted[left] + sorted[right];

            if (sum == target) {
                return true;
            }

            if (sum < target) {
                left++;
            } else {
                right--;
            }
        }

        return false;
    }

    // C: O(n) expected time under hashing assumptions,
    // O(n) extra memory; worst-case hashing is distinct.
    static boolean hashSetOnePass(
            int[] values, long target) {

        Objects.requireNonNull(values, "values");

        // Any pair of int values must sum to this range.
        // The check also keeps target - value within long.
        if (target < MIN_PAIR_SUM
                || target > MAX_PAIR_SUM) {
            return false;
        }

        Set<Integer> seen = new HashSet<>();

        for (int value : values) {
            long needed = target - (long) value;

            if (needed >= Integer.MIN_VALUE
                    && needed <= Integer.MAX_VALUE
                    && seen.contains((int) needed)) {
                return true;
            }

            // Add AFTER checking to require distinct indices.
            seen.add(value);
        }

        return false;
    }

    static void show(
            String label, int[] values, long target) {

        boolean brute = bruteForce(values, target);
        boolean merge = mergeSortTwoPointers(values, target);
        boolean hash = hashSetOnePass(values, target);

        if (brute != merge || brute != hash) {
            throw new AssertionError(
                    "Methods disagree on " + label);
        }

        System.out.println(label
                + ": target=" + target
                + ", brute=" + brute
                + ", merge=" + merge
                + ", hash=" + hash);
    }

    public static void main(String[] args) {

        show("Basic",
                new int[] { 2, 7, 11, 15 }, 9L);

        show("Duplicate pair",
                new int[] { 3, 3 }, 6L);

        show("Single item",
                new int[] { 3 }, 6L);

        show("Negative values",
                new int[] { -4, 10, 6 }, 2L);

        show("Two max ints",
                new int[] {
                        Integer.MAX_VALUE,
                        Integer.MAX_VALUE
                },
                2L * Integer.MAX_VALUE);

        show("Two min ints",
                new int[] {
                        Integer.MIN_VALUE,
                        Integer.MIN_VALUE
                },
                2L * Integer.MIN_VALUE);

        show("Impossible",
                new int[] { 1, 2, 3 }, 100L);

        show("Opposite extremes",
                new int[] {
                        Integer.MAX_VALUE,
                        Integer.MIN_VALUE
                },
                -1L);

        show("Empty",
                new int[] {}, 0L);

        show("Three zeroes",
                new int[] { 0, 0, 0 }, 0L);

        show("Opposite values",
                new int[] { 8, -8 }, 0L);

        show("Single max",
                new int[] { Integer.MAX_VALUE },
                2L * Integer.MAX_VALUE);

        show("Out of range",
                new int[] { 10, 2, -3, 1 },
                Long.MIN_VALUE);
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac -encoding UTF-8 ProblemVsAlgorithmCostDemo.java
java ProblemVsAlgorithmCostDemo
~~~

**Expected stdout of the program:**

~~~text
Basic: target=9, brute=true, merge=true, hash=true
Duplicate pair: target=6, brute=true, merge=true, hash=true
Single item: target=6, brute=false, merge=false, hash=false
Negative values: target=2, brute=true, merge=true, hash=true
Two max ints: target=4294967294, brute=true, merge=true, hash=true
Two min ints: target=-4294967296, brute=true, merge=true, hash=true
Impossible: target=100, brute=false, merge=false, hash=false
Opposite extremes: target=-1, brute=true, merge=true, hash=true
Empty: target=0, brute=false, merge=false, hash=false
Three zeroes: target=0, brute=true, merge=true, hash=true
Opposite values: target=0, brute=true, merge=true, hash=true
Single max: target=4294967294, brute=false, merge=false, hash=false
Out of range: target=-9223372036854775808, brute=false, merge=false, hash=false
~~~

### Key takeaways from the code

**Same output, different procedures.** All three methods follow the same Two Sum specification and return boolean, so their results must agree.

**Brute force is a good oracle.** An O(n²) algorithm should not be discarded entirely: on small tests, checking all pairs is very easy to verify and serves as an independent reference solution.

**Merge sort has a worst-case bound.** The code implements merge sort on a copy itself, so the O(n log n) worst-case label does not depend on assumptions about a particular library sort variant.

**HashSet is expected.** Do not casually write “guaranteed O(n) worst-case” without a proof of hashing bounds and implementation details.

**Using two distinct indices.** Brute force takes j>i, two pointers operates only while left<right, and HashSet checks before adding.

**Preserving the input.** Merge sort works on a copy and does not modify the values or ordering of the original array. None of the three methods mutates the input.

**Target bounds.** Two int values sum within the range from 2·Integer.MIN_VALUE to 2·Integer.MAX_VALUE; any target outside this range is guaranteed false, avoiding subtraction that risks overflow.

**Mind real-world costs.** HashSet may incur more RAM/GC overhead, merge sort allocates an auxiliary array, and brute force can run very fast for small n. There is no single “absolute best” for every time, RAM, and data requirement.

## 27. Testing with an independent oracle

When three algorithms are available, a strong verification strategy is to use **brute force** as an oracle and generate many small inputs to compare merge sort and hashing against it.

### Test families

1. Empty array, single-element array.
2. Two equal elements where both positions are needed.
3. Multiple copies of the same value.
4. Negative numbers, 0, positive numbers.
5. Arrays already sorted ascending, descending, or all equal.
6. Negative, zero, and positive targets.
7. Targets equal to Integer.MIN_VALUE or Integer.MAX_VALUE.
8. Targets at the boundaries of two-int sums: −4294967296 and 4294967294.
9. Targets outside the two-int sum range: Long.MIN_VALUE or Long.MAX_VALUE.
10. Valid pair at the beginning, at the end, or absent.
11. Random arrays of lengths from 0 to a few dozen, containing duplicates, extreme values, and targets formed by summing two chosen elements.
12. Verify **the input is unmodified** by the merge sort version.

### Useful invariants

- For n<2, the answer is always false.
- Permuting the array does not change the **existence** of a pair.
- If a valid pair already exists, adding another element does not destroy that pair.
- If all elements are 0, the answer is true if and only if n≥2 and T=0.
- If target is outside the sum range of two ints, the answer is false.
- Every algorithm must return the same boolean for the same valid input data.

### Avoiding circular QA

Do not compare two nearly identical hashing functions; they may share the same bug in handling duplicates or overflow.

Brute force uses nested loops i<j, merge sort uses order monotonicity, and HashSet uses complements and a set of seen values. These are three sufficiently distinct perspectives to make cross-testing meaningful.

## 28. Empirical analysis: when is a benchmark meaningful?

A meaningful benchmark must:

- State the size n and the input distribution.
- State the data types/target and the fraction of solvable instances.
- Measure multiple times, with JVM JIT warm-up where appropriate.
- Reasonably control variance from GC, CPU, and environment.
- Report both time and memory when tradeoffs exist.
- Avoid mixing data-generation/output-printing time into the measured region unless that is the measurement goal.
- When benchmarking hashing, do not test only one value pattern and generalize to all distributions.
- For correctness testing, compare results before comparing timings.

### Why benchmarks do not prove Big O

If measuring n=100, 1000, 10000 shows slow growth, that is only empirical evidence at those values of n. Cache effects and warm-up can overshadow asymptotic behavior at small scales.

To prove worst-case time, one must analyze loop counts, recursive calls, data structures, and adversarial inputs, not merely fit a curve through measured points.

### Can brute force be chosen for n=15?

Yes. The maximum number of pairs is only:

**15·14/2=105**.

The cost of allocating a HashSet and objects may not be worthwhile compared to 105 additions/comparisons. This is a **practical** optimization decision and does not change the asymptotic O(n²) bound of brute force.

## 29. Common reasoning fallacies

1. **“I have O(n²) code, so the problem's hardness is Θ(n²).”** False: you only have an upper bound from one algorithm.
2. **“An exponential algorithm ⇒ the problem is NP-hard.”** False: hardness must be proved via reduction or an appropriate argument.
3. **“Nobody has found a polynomial algorithm yet ⇒ the problem is not in P.”** False: there is no lower-bound proof.
4. **“NP means non-polynomial.”** False: NP is the class with polynomial-time verifiable YES certificates, and P⊆NP.
5. **“NP-hard means in NP.”** False: NP-hard does not automatically guarantee membership.
6. **“NP-complete proves no P algorithm exists.”** False: the P=NP question remains open.
7. **“To prove B is NP-hard, just reduce B to an NP-hard problem A.”** Wrong direction: typically you need A≤ₚB.
8. **“Big O is actual wall-clock time in seconds.”** False: Big O is an asymptotic relation.
9. **“Big O always describes the worst case.”** False: you must specify which cost function is being analyzed.
10. **“HashSet's expected O(n) is a worst-case O(n) guarantee.”** False without specific hashing assumptions and analysis.
11. **“Faster at small n ⇒ better asymptotic complexity.”** False: constant factors and memory affect small n.
12. **“An O(n log n) algorithm is always better than O(n²) for every n.”** False at small sizes.
13. **“Just use Dijkstra and it solves any negative edges.”** False: violates input preconditions.
14. **“The sorting lower bound Ω(n log n) forbids O(n+K) Counting Sort.”** Wrong model.
15. **“O(nS) is polynomial in the binary input of S.”** False: S can be exponential in the number of bits.
16. **“For an NP-complete problem, every instance is hard.”** False: worst-case refers to a family of instances.
17. **“An enumeration problem with Θ(n²) output can print in O(n) time.”** Not in an explicit-output model.
18. **“An easily verifiable YES certificate means finding a solution is also easy.”** Does not imply a P algorithm.
19. **“A few benchmarks prove an algorithm is optimal.”** No lower bound is established.
20. **“Time cost is the only metric.”** Ignores RAM, I/O, latency, and constraints.
21. **“HashSet space is O(1) because there is only one variable `seen`.”** False: the set holds O(n) values.
22. **“Sorting the original array has no side cost.”** Can violate input-preservation requirements.
23. **“If the array contains a single 3, it can be used twice to make 6.”** False when two indices must be distinct.
24. **“Java `int+int` automatically promotes to `long` when assigned to a `long`.”** False: addition happens in `int` first.
25. **“T−x is always safe in `long`.”** False when T is near Long.MIN_VALUE and x is positive, or T is near Long.MAX_VALUE and x is negative.
26. **“HashSet should insert the current element first, then check.”** False: risks reusing the same index.
27. **“Just comparing values and ignoring negatives/duplicates is enough.”** Fails on many edge cases.
28. **“All similar-looking problems have the same hardness.”** False: changing constraints or output can change the class.
29. **“If an algorithm uses BigInteger, each multiplication is still O(1).”** False in the bit model.
30. **“O(n) array reading time cannot be affected by input encoding.”** False if word/byte layout changes.
31. **“Amortized O(1) means every operation takes O(1).”** False: a resize operation can take O(n).
32. **“Average-case does not need an input distribution.”** False: a probabilistic model is required.
33. **“Randomized expected and input average are the same thing.”** False: the sources of randomness differ.
34. **“An FPT algorithm in k means the general problem is in P.”** False: 2^k can be huge.
35. **“A decision problem has the same output size as enumeration.”** False: enumeration can output many results.
36. **“A new O(n log n) algorithm proves an Ω(n log n) lower bound.”** False: it only adds an upper bound.
37. **“A lower bound for one algorithm suffices for a lower bound on the problem.”** False: a statement about all algorithms in the model is required.
38. **“If an algorithm cannot run for n=10^9, the problem is infeasible.”** False: another algorithm, structure, or model may exist.
39. **“A problem in P must have every implementation run in polynomial time.”** False: membership only requires one such algorithm to exist.
40. **“A reverse-direction reduction can substitute for an NP membership proof.”** False: membership and hardness are two separate conditions.

## 30. Practice exercises with answers

**Q1.** Brute-force Two Sum runs in O(n²). Can we conclude the problem requires Ω(n²)?  
**A:** No; the O(n²) of brute force is only an upper bound from one algorithm.

**Q2.** An O(n²) solution and an O(n log n) solution solve the same problem. What changes?  
**A:** The algorithm and the best known upper bound; the problem specification does not change.

**Q3.** When can we assert that Θ(n log n) is optimal for sorting?  
**A:** When specifying the comparison-based sorting model, with an Ω(n log n) lower bound and an O(n log n) upper bound.

**Q4.** Does O(n+K) Counting Sort contradict the comparison sorting lower bound?  
**A:** No, because it uses value structure and depends on K, and is not restricted to comparisons only.

**Q5.** Does Two Sum on [3,3], T=6 have a solution?  
**A:** Yes, because there are two distinct indices.

**Q6.** Does Two Sum on [3], T=6 have a solution?  
**A:** No, because there is only one index.

**Q7.** Why must HashSet check the complement before adding?  
**A:** So as not to use the same element twice.

**Q8.** Why must target and the sum of two ints use `long`?  
**A:** Two maximum ints sum to 4294967294, exceeding Integer.MAX_VALUE.

**Q9.** Is a problem with an O(n³) algorithm in P?  
**A:** If it is a decision problem and the algorithm runs in polynomial time in input size for every instance, then yes.

**Q10.** Can a problem in P have an exponential algorithm?  
**A:** Yes; a slow algorithm does not change the problem's P membership.

**Q11.** What are the conditions to prove NP-completeness?  
**A:** NP membership and NP-hardness under an appropriate polynomial-time reduction.

**Q12.** To prove B is NP-hard from a known NP-hard problem A, which direction is the reduction?  
**A:** A≤ₚB.

**Q13.** Why is SAT in NP?  
**A:** A YES assignment can be verified in polynomial time.

**Q14.** Is P definitely different from NP?  
**A:** Not yet proven; it is an open question.

**Q15.** Is O(nS) with binary-encoded S necessarily polynomial in input length?  
**A:** No; S can be exponential in log₂ S bits.

**Q16.** If a problem requires printing all index pairs of an all-zero array, what is the output cost?  
**A:** Θ(n²) pairs when T=0.

**Q17.** Does expected O(n) hashing imply worst-case O(n)?  
**A:** No; expected depends on hashing operation assumptions/distributions.

**Q18.** Does amortized O(1) append mean every append takes O(1)?  
**A:** No; a resize can take O(n) for a single operation.

**Q19.** Why does BigInteger analysis differ from int?  
**A:** Arithmetic operations also have bit-length costs and are no longer arbitrarily O(1) word operations.

**Q20.** When choose O(n²) brute force over O(n) expected hashing?  
**A:** When n is small, RAM is tight, or a simple oracle is needed; still consider the data and environment.

## 31. Problem-solving checklist and conclusion

Before stating **“problem hardness”** or **“algorithm complexity”**, ask:

1. **What is the exact problem specification?** Decision, search, optimization, counting, or enumeration?
2. **What constitutes a valid instance?** Are there negatives, duplicates, negative weights, large integers, or sorted data?
3. **How is input size measured?** n elements, V and E, or L bits?
4. **Are we analyzing one specific algorithm or all algorithms?**
5. **Which cost matters?** Time, space, comparisons, I/O, queries, or output size?
6. **What is the model of computation?** Word-RAM, comparison, bit operations, random access, or external memory?
7. **Which cost function is Big O bounding?** Worst-case, average, randomized expected, or amortized?
8. **Is there a proof that the algorithm is correct for all valid inputs?** Not just benchmarks.
9. **What does an upper bound prove?** There exists a solution using at most that level of resources.
10. **What does a lower bound prove?** Every algorithm in the model needs at least what level?
11. **Is there a lower bound matching the upper bound?** If not, do not call the current solution optimal.
12. **Does adding assumptions change the problem?** E.g., bounded integers, nonnegative graph weights, or sorted input.
13. **If mentioning P/NP/NP-hard/NP-complete, are the decision variant and reduction direction right?**
14. **Is a pseudo-polynomial algorithm truly polynomial in bit-length?**
15. **If using HashSet, are expected and worst-case separated?**
16. **If the output has many elements, is output-writing cost accounted for?**
17. **If RAM is constrained, is there a time-space tradeoff to evaluate?**
18. **If benchmarking, were adversarial inputs, warm-up, memory, and correctness tested?**
19. **Is there an independent oracle for faster algorithms?**
20. **Do conclusions clearly state the scope of proof and assumptions?**

**Conclusion:** the cost of an algorithm is a property of **the running procedure**, whereas the hardness of a problem is a question about **what is achievable across all valid algorithms within a defined model and input class**. Finding a faster solution for the same problem establishes a **better upper bound**, and does not by itself supply a lower bound. Understanding this distinction properly is the foundation for analyzing algorithms, proving optimality, using P/NP classes accurately, and choosing solutions suited to both time and memory.
