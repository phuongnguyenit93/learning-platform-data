# End-to-end capstone exercise from problem specification to complete performance argument

*Chapter: Capstone Practice*

A complete algorithm analysis begins before the first line of code and ends after we can explain why the algorithm is right, how much time and space it requires, which models those conclusions rest on, and whether experiments confirm expected behavior. Writing only \(O(n)\) or \(O(n^2)\) without stating specifications, assumptions, and counting methods is not yet a complete performance argument.

This lesson uses a small problem as a running case study: given an integer array and a target value \(K\), find two distinct positions whose sum equals \(K\). Starting from a natural-language prompt, we build an input/output contract, handle edge cases, design both brute-force and hash-table algorithms, prove correctness via loop invariants, construct exact cost functions, analyze time and space, and compare against sorting and empirical measurement.

This workflow applies across many problems:

1. Write a precise specification and define what counts as a valid solution.
2. Select the input model and cost model.
3. Propose algorithms, explaining data structures and assumptions.
4. Prove correctness and termination conditions.
5. Write cost functions from operation counts before simplifying asymptotically.
6. Analyze time, space, best/worst/average cases, and model limits.
7. Measure empirically following a repeatable protocol.

This lesson belongs to module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. The module studies correctness, time, and space of algorithms via asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also combines lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions across input scales. The running case study ties those tools into a single verifiable argument.

## 1. The problem and natural-language requirement

Given an integer array:

\[
A=[a_0,a_1,\ldots,a_{n-1}]
\]

and an integer \(K\). Find two elements at two distinct positions whose sum equals \(K\).

Example:

\[
A=[8,3,5,1,7],\qquad K=15.
\]

One valid answer is the pair of indices \(i=0,j=4\), because:

\[
A[0]+A[4]=8+7=15.
\]

Testing a concrete example catches confusion between element values and indices, and checks requirement phrasing before coding.

## 2. Writing the input and output specification

**Input**

- A finite array \(A\) of \(n\ge0\) integers.
- A target integer \(K\).
- Elements may be negative, zero, or positive.
- The array may contain duplicate elements.

**Output**

- Return a pair of indices \((i,j)\) if there exist \(0\le i<j<n\) such that \(A[i]+A[j]=K\).
- Return **NONE** if no such pair exists.

**Semantic constraints**

- The two indices must be distinct.
- Each element may be used at most once in the pair.
- Output indices are indices in the original array.
- Listing all pairs is not required; any single valid pair suffices.

The final point is crucial. If the prompt required listing all pairs, complexity would have to include output count \(P\), which can reach \(\Theta(n^2)\). An algorithm finding only one pair does not satisfy an all-pairs listing requirement.

## 3. Preconditions, postconditions, and feasibility

We can state the contract:

**Preconditions**

- \(A\) is a finite sequence of integers.
- \(K\) is an integer in the chosen representation domain.
- The algorithm is permitted to read elements of \(A\).

**Postconditions**

- If the result is \((i,j)\), then \(0\le i<j<n\) and \(A[i]+A[j]=K\).
- If the result is **NONE**, then for all \(0\le i<j<n\), \(A[i]+A[j]\ne K\).

The second postcondition is stronger than “not found during the scan.” It requires proving no valid pair was missed.

If using fixed-width integers, add the assumption that computing \(K-A[j]\) and checking the sum do not overflow. If that cannot be guaranteed, use a wider type, arbitrary-precision integers, or overflow-checked arithmetic.

## 4. Edge cases to specify upfront

| Input | Result or requirement to guarantee |
|---|---|
| \(n=0\) | NONE |
| \(n=1\) | NONE, since there are no two distinct indices |
| Two equal elements with \(K=2x\) | May use two occurrences of value \(x\) at two distinct indices |
| Only one element \(x\), \(K=2x\) | Must not use the same index twice |
| Negative numbers present | Complement lookup must still work |
| Many duplicate values | Must retain enough information to know a value appeared earlier |
| No valid pair | Must return NONE after exhausting all possibilities |
| Numbers near type limits | Must guard against overflow when computing complement or sum |

Specifying edge cases upfront prevents writing an algorithm that works on normal data yet fails on duplicates or very short arrays.

## 5. Brute-force algorithm as baseline

The most direct approach checks every pair of indices \(i<j\):

~~~text
find_pair_bruteforce(A, K):
    n = length(A)
    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] + A[j] == K:
                return (i, j)
    return NONE
~~~

This algorithm makes a useful baseline because it is simple, easy to prove, and needs no auxiliary data structures. It also serves as a reference oracle on small arrays when developing faster algorithms.

## 6. Proving correctness of brute force

If the algorithm returns \((i,j)\), the condition in the if statement checked true, and the inner loop only tests \(j>i\). Hence:

\[
0\le i<j<n,\qquad A[i]+A[j]=K.
\]

The returned result is valid.

If the algorithm returns NONE, both loops have examined all pairs \(i<j\). No pair summed to \(K\), so no solution exists. Thus brute force is right on both output branches.

The outer loop advances \(i\) from 0 to \(n-1\); the inner loop checks \(j=i+1,\ldots,n-1\). Each loop has finite bounds and monotonically increasing control variables, so the algorithm terminates.

## 7. Writing the cost function for brute force

Number of pairs checked in the worst case:

\[
N_{\mathrm{pairs}}(n)
=\sum_{i=0}^{n-1}(n-i-1)
=\sum_{r=0}^{n-1}r
=\frac{n(n-1)}2.
\]

Assume:

- Initialization and return cost \(c_0+c_1\) total.
- Each pair check costs \(c_2\).
- Loop control costs are grouped into terms of order at most \(n^2\).

We can write:

\[
T_{\mathrm{brute}}(n)
=c_0+c_1+c_2\frac{n(n-1)}2+c_3n+c_4n^2.
\]

Where constants represent initialization, checking, updating, and termination costs under the chosen model. Because pair checks dominate:

\[
\boxed{T_{\mathrm{brute}}(n)=\Theta(n^2)}
\]

in the worst case. If the first pair matches, the algorithm can return after \(O(1)\) checks; that is the best-case of this early-exit version.

## 8. Designing the hash-table algorithm

We scan the array from left to right. At position \(j\), if value \(A[j]\) needs a complement:

\[
need=K-A[j],
\]

then a pair exists if that complement appeared at some index smaller than \(j\).

Use hash map **seen** mapping each encountered value to a prior index where it appeared. Storing only one index per value suffices because the problem asks for any single pair.

~~~text
find_pair_hash(A, K):
    seen = empty hash map

    for j = 0 to length(A) - 1:
        need = K - A[j]

        if seen contains need:
            return (seen[need], j)

        if seen does not contain A[j]:
            seen[A[j]] = j

    return NONE
~~~

We look up the complement before inserting the current element. As a result, the algorithm never uses the same index twice. If \(A[j]=K-A[j]\), a single occurrence is insufficient; the second occurrence finds the first inside **seen**.

## 9. Step-by-step execution example

Consider:

\[
A=[4,6,2,9],\qquad K=10.
\]

Initially **seen** is empty.

| \(j\) | \(A[j]\) | \(need=K-A[j]\) | Contents of seen before check | Action |
|---:|---:|---:|---|---|
| 0 | 4 | 6 | \(\{\}\) | 6 absent; store \(4\mapsto0\) |
| 1 | 6 | 4 | \(\{4\mapsto0\}\) | 4 present; return \((0,1)\) |

We have:

\[
A[0]+A[1]=4+6=10.
\]

The algorithm stops after two elements without reading the rest.

## 10. Loop invariant

To prove the hash-table algorithm correct, consider the following invariant at the start of each iteration for index \(j\):

> **seen** contains, for every value that appeared in \(A[0\ldots j-1]\), one index smaller than \(j\) where that value occurred.

We prove all three parts.

**Initialization:** Before iteration \(j=0\), the processed prefix is empty and **seen** is empty. The invariant holds.

**Maintenance:** Assume the invariant holds at the start of iteration \(j\).

- If **need** is in **seen**, there exists \(i<j\) such that \(A[i]=K-A[j]\). Therefore \(A[i]+A[j]=K\), and the algorithm returns a valid pair.
- If **need** is absent, no element in the prior prefix pairs with \(A[j]\).
- Next, if \(A[j]\) is not in **seen**, we store \(A[j]\mapsto j\). If already present, we keep the old index. Thus after processing \(j\), the map holds a prior index for every value in \(A[0\ldots j]\). The invariant holds at the start of iteration \(j+1\).

**Termination:** If the loop finishes without returning a pair, every position \(j\) was checked against all values appearing before it. If there existed a pair \(i<j\) summing to \(K\), when processing \(j\) the map would contain \(A[i]=K-A[j]\) and the algorithm would have returned a pair—contradiction. Hence NONE is returned only when no pair exists.

## 11. Why store only one index per value?

When processing \(j\), we only need to know whether at least one index \(i<j\) holds the complement. If value \(x\) appeared at multiple earlier positions, keeping the first index still forms a valid pair.

Example:

\[
A=[5,5,5],\qquad K=10.
\]

At \(j=0\), the map stores \(5\mapsto0\). At \(j=1\), complement 5 already exists, returning \((0,1)\). Storing all three positions is unnecessary.

If the specification changed to “list all pairs,” we would need to store lists of indices or counts and additionally analyze output-emission costs. Data structures must follow the exact specification, not habit.

## 12. Proving termination

The loop uses index \(j\) starting at 0, incrementing by 1 each iteration, and stopping at \(j=n\). There are at most \(n\) iterations.

Each lookup, insertion, or return is assumed to terminate under the hash-table model used. Because the loop is finite and there is no unbounded recursion, the algorithm terminates.

## 13. Explicit cost function for the hash-table algorithm

Let:

- \(c_0\): cost of creating the map.
- \(c_1\): cost of computing the complement.
- \(c_2\): cost of looking up the complement.
- \(c_3\): cost of checking the current key.
- \(c_4\): cost of inserting when the value has not appeared.
- \(c_5\): cost of finishing/returning the result.

When the loop runs all \(n\) iterations, each iteration performs one complement computation, one complement lookup, and at most one check/insert of the current key. The cost function in dictionary operations has the form:

\[
T_{\mathrm{hash}}(n)
=c_0+
\sum_{j=0}^{n-1}
\left(c_1+c_2+c_3I_j+c_4J_j\right)
+c_5,
\]

where \(I_j,J_j\in\{0,1\}\) indicate checking and inserting the current key at iteration \(j\). We have:

\[
 \sum_j I_j=n,\qquad
0\le\sum_j J_j\le n.
\]

If each hash-table operation has expected \(O(1)\) cost under hashing assumptions, then:

\[
\mathbb E[T_{\mathrm{hash}}(n)]=O(n).
\]

When no pair is found, the algorithm executes all \(n\) iterations and inserts at most \(n\) keys. Under an expected \(O(1)\)-per-operation model, expected running time is \(\Theta(n)\).

## 14. Expected time is not worst-case time

Hash-table lookup is typically described as expected \(O(1)\) when:

- The hash function distributes keys well enough under the assumed model.
- Load factor \(\alpha=\text{number of keys}/\text{table capacity}\) stays bounded.
- Collision resolution and resizing work properly.

If many keys collide into the same slot, a single operation can cost \(O(n)\). When each element triggers hash-table operations, worst-case can reach:

\[
T_{\mathrm{hash,worst}}(n)=O(n^2).
\]

Therefore, the accurate statement is “expected \(O(n)\) under assumptions on hash function and load factor,” not “always runs in \(O(n)\).”

If deterministic worst-case guarantees are needed, a balanced search tree yields \(O(\log n)\) per operation, leading to \(O(n\log n)\), or sorting followed by two pointers.

## 15. Amortized cost when the hash table resizes

A dynamic hash table can expand capacity when key count exceeds a load threshold. Resizing typically allocates a larger table and rehashes old keys to new positions. A single resize can cost \(O(n)\).

However, if capacity grows geometrically, such as doubling, data-migration cost across \(n\) insertions is analyzed via a geometric series:

\[
1+2+4+\cdots+2^k=O(n).
\]

Total resizing cost across \(n\) insertions is \(O(n)\), so amortized cost per insertion is \(O(1)\).

This is amortized analysis: it bounds total cost of an operation sequence, without saying every individual insertion costs constant time. An insertion triggering a resize can still be expensive.

Amortized resizing analysis also does not eliminate worst-case collision costs. Two cost sources must be examined separately:

- Resizing and table migration costs.
- Lookup/insertion costs from key distribution and collisions.

## 16. Space analysis

Map **seen** stores at most one entry per distinct value encountered. If there are \(d\) distinct values:

\[
0\le d\le n.
\]

Stored entries are \(O(d)\), so auxiliary space is:

\[
S_{\mathrm{aux}}(n)=O(n).
\]

The output is a single index pair, requiring \(O(1)\) output space. Excluding the input array, total auxiliary space remains \(O(n)\).

If including input space, clarify whether data is already provided or must be loaded/stored. For an array already in memory, input size is \(O(n)\); the hash table is the extra memory.

## 17. Word-RAM model vs. bit complexity

The \(O(n)\) analysis above typically uses the word-RAM model: integers and indices fit in one machine word, and word subtraction, comparison, and hash operations have expected constant cost.

If integers have \(b\) bits and \(b\) grows with the input:

- Computing \(K-A[j]\) can take \(O(b)\) bit operations.
- Comparing two keys can take \(O(b)\).
- Hashing can require reading \(O(b)\) bits.
- Storing \(n\) keys takes \(O(nb)\) bits, excluding table overhead.

In a simple model where reading and hashing a \(b\)-bit key costs \(O(b)\) per step, the algorithm has expected bit complexity around:

\[
O(nb)
\]

plus data-structure management overhead. If bit length varies per element, use \(b_i\) and the sum \(\sum_i b_i\).

## 18. Overflow and correctness of complement arithmetic

The algorithm computes:

\[
need=K-A[j].
\]

With fixed-width integers, subtraction can overflow even when both \(K\) and \(A[j]\) are valid values. If overflow occurs, the looked-up key no longer equals the mathematical complement.

Mitigations:

- Use a wider integer type large enough to hold the difference.
- Use arbitrary-precision integers.
- Use overflow-checked subtraction and handle out-of-range cases.
- Switch to safe comparisons tailored to the problem's value range.

Proof correctness depends on program operations faithfully implementing the specified mathematical operations. Proofs over mathematical integers cannot be used to ignore machine-type overflow.

## 19. Deterministic alternative: sorting and two pointers

Another approach:

1. Create records \((A[i],i)\) to preserve original indices.
2. Sort records by value.
3. Place pointer **left** at the start and **right** at the end.
4. If sum is less than \(K\), advance **left**.
5. If sum is greater than \(K\), retreat **right**.
6. If sum equals \(K\), return the two original indices.

~~~text
find_pair_sort(A, K):
    items = [(A[i], i) for i = 0 to n - 1]
    sort items by value

    left = 0
    right = n - 1

    while left < right:
        s = items[left].value + items[right].value
        if s == K:
            return (min(items[left].index, items[right].index),
                    max(items[left].index, items[right].index))
        if s < K:
            left = left + 1
        else:
            right = right - 1

    return NONE
~~~

Because **left** and **right** are always two distinct positions in the record list, the two original indices are also distinct. Sorting by value preserves original position metadata.

## 20. Proving the two-pointer idea

The list is sorted in nondecreasing order.

At a step, consider the sum of elements at **left** and **right**:

- If the sum is less than \(K\), holding **right** fixed while increasing **left** cannot make the sum smaller than the current value. Every pair using the current **left** with an element at a position no greater than **right** has a sum no greater than the sum under consideration, so it cannot reach \(K\). We can discard **left**.
- If the sum is greater than \(K\), holding **left** fixed while decreasing **right** cannot make the sum larger than the current value. Every pair using the current **right** with an element at a position no smaller than **left** has a sum at least equal to the sum under consideration, so it cannot reach \(K\). We can discard **right**.
- If the sum equals \(K\), the two values form a valid pair and we return their original indices.

Each step eliminates at least one end of the list, so the loop terminates in \(O(n)\) steps. If no pointer pair remains without finding sum \(K\), no valid pair exists.

## 21. Comparing the two approaches

| Criterion | Hash table | Sort + two pointers |
|---|---|---|
| Typical/expected time | \(O(n)\) under hash assumptions | \(O(n\log n)\) |
| Worst-case | Possibly \(O(n^2)\) under bad collisions | \(O(n\log n)\) with matching sort guarantee |
| Auxiliary space | \(O(n)\) for table | \(O(n)\) if building records to retain indices |
| Determinism | Depends on structure and hash function | Can be deterministic |
| Preserving input order | No need to modify array | Needs to store original indices |
| Points to note | Hash assumptions, resizing, collisions | Sort cost, copies, duplicate handling |

No single option is best in every setting. If linear expected time is desired and hashing assumptions are acceptable, a hash table fits well. If a clear worst-case bound is needed and hash dependence must be avoided, sorting plus two pointers is worth considering.

## 22. Case requiring listing all pairs

If the specification changes to returning all pairs \(i<j\) summing to \(K\), output count \(P\) can be:

\[
P=\Theta(n^2).
\]

For example, if every element equals \(x\) and \(K=2x\), every pair of indices is valid:

\[
P=\binom n2=\Theta(n^2).
\]

No algorithm can explicitly emit \(P\) pairs in less than \(\Omega(P)\) time. Therefore, an \(O(n)\) bound for the single-pair problem cannot carry over intact to the all-pairs listing problem.

This is why the output contract must be fixed before analyzing.

## 23. I/O analysis when data is too large

If the array does not fit in RAM, data-reading cost can dominate.

In the external-memory model, let:

- \(N\): number of elements.
- \(B\): elements per I/O block.
- \(M\): main memory capacity in elements.

Reading the whole array sequentially requires at least \(\Omega(N/B)\) block reads. A hash table larger than RAM can cause random accesses and excessive I/O; external sorting can exhibit better I/O behavior via block-aligned accesses.

Thus, an \(O(n)\) conclusion in the RAM model is insufficient to predict time when data resides on disk. State the storage model and measure block transfers or I/O time.

## 24. Parallelizability

The single-pass hash-table algorithm has sequential dependencies: before processing \(A[j]\), we need to know which values appeared at smaller positions. A parallel version can be designed by partitioning data, building local tables, and merging, yet pairs spanning two different partitions must be handled.

The sorting approach can use parallel sorting. After sorting, the basic two-pointer scan remains sequential, though other parallel techniques can locate thresholds or check pairs. Analyze separately:

- Work: total work across all processors.
- Depth: longest dependency path.
- Communication: data exchanged between workers.
- Synchronization: coordination overhead.

One cannot divide loop count by core count and call it parallel time; overhead, load imbalance, and data dependencies all affect results.

## 25. Benchmarks to test the model

Experiments do not replace proof, yet help check constants and real behavior.

A useful benchmark should include diverse data types:

- Random arrays with various value distributions.
- Ascending, descending, and nearly sorted arrays.
- Arrays with many duplicate values.
- Arrays with a single repeated value.
- Cases guaranteed to have a pair at the front, at the back, or no pair.
- Negative, zero, positive, and near-limit values.
- Sizes \(n\) growing geometrically to observe trends.

For hash tables, also test key distributions prone to collisions under the hash function used, while respecting security and practical deployment models.

Measure separately:

- Data-structure construction time.
- Core processing time.
- Peak memory.
- Lookup/insertion counts or comparison counts.
- Resize counts if applicable.
- Ratio of NONE vs. pair-found cases.

## 26. Measurement and reporting procedure

1. Fix code version, compiler/runtime, and configuration.
2. Pre-generate datasets and save seeds if data is randomly generated.
3. Verify every output against postconditions.
4. Run warm-up if measuring steady-state; if measuring cold-start, record separately.
5. Repeat sufficiently many times per design.
6. Randomize algorithm execution order to reduce cache bias.
7. Report median, mean, quantiles, and appropriate dispersion.
8. Report timeouts, errors, and anomalous runs.
9. Compare running times against asymptotic predictions across multiple sizes.
10. Archive raw data, seeds, run commands, and environment for reproducibility.

If the hash table is noticeably faster on test data, that is empirical evidence for that environment and dataset. It does not prove the hash table's worst-case is \(O(n)\).

## 27. From specification to complete argument

An analysis report for this problem can be structured as follows:

**Specification:** input is an array of \(n\) integers and target \(K\); output is one index pair \(i<j\) summing to \(K\), or NONE.

**Assumptions:** word-RAM model; word-sized integer operations cost \(O(1)\); hash table has expected \(O(1)\) lookup/insert with bounded load factor; no overflow.

**Algorithm:** scan left to right, look up complement in a map of seen values, then store the first index of the current value.

**Correctness:** invariant states the map holds one prior index for every encountered value. If complement is found, a valid pair is returned; if scan completes, no pair was missed.

**Termination:** index increments from 0 to \(n-1\), so at most \(n\) iterations occur.

**Time:** at most \(n\) iterations, each doing an expected constant number of hash-table operations; total expected time \(O(n)\). Worst-case under collisions can be \(O(n^2)\).

**Space:** map holds at most \(n\) distinct values, so \(O(n)\) machine words, excluding input.

**Model limits:** if integers are \(b\) bits long, subtraction, hashing, and key storage depend on \(b\); overflow must be guarded.

**Comparison:** brute force has \(\Theta(n^2)\) worst-case, while sort + two pointers has \(O(n\log n)\) worst-case with a suitable sort and \(O(n)\) auxiliary space if storing records.

**Experiments:** test diverse data distributions, multiple sizes, correctness, time, and memory; report configs clearly and do not infer worst-case guarantees from benchmarks.

## 28. Verification checklist for any problem

Before concluding an algorithm has complexity \(f(n)\), answer:

| Category | Question to answer |
|---|---|
| Specification | What are inputs, outputs, constraints, and edge cases? |
| Correctness | What condition must always hold? Is there an invariant or inductive argument? |
| Termination | What quantity decreases or what control variable reaches a bound? |
| Model | RAM, bit, I/O, or parallel model? |
| Size | One parameter or multiple parameters like \(n,m,V,E,b\)? |
| Cost function | How often does each operation run? Does the loop body have fixed cost? |
| Case | Best, worst, average, or expected? Where does distribution or randomness lie? |
| Time | What is the cost function or recurrence before simplifying? |
| Space | How are input, output, and auxiliary space counted? |
| Assumptions | Do hashing, randomization, word size, cache, or input distributions affect results? |
| Experiments | What are data, seeds, repetitions, baselines, and statistics? |
| Conclusion | What is proved and what is only observed? |

## 29. Common mistakes in capstone analyses

| Mistake | Why insufficient | Fix |
|---|---|---|
| Prompt says only “find two numbers” | Unclear whether indices are needed, reuse is allowed, or all pairs are wanted | Write an input/output contract |
| Omitting duplicate handling | May miss pairs using two occurrences of the same value | Require distinct indices and store history |
| Proving only “returned pairs are right” | Fails to prove NONE is right | Prove no solutions are missed |
| Using hash table yet writing worst-case \(O(n)\) | Collisions can make operations linear | State expected bound and assumptions |
| Calling resize worst-case \(O(1)\) | A single resize can cost \(O(n)\) | Use amortized analysis for insertion sequences |
| Ignoring bit length | Big integers lack constant-time ops | Analyze in terms of \(b\) |
| Skipping overflow checks | Machine programs differ from math integers | Use wider types or checked arithmetic |
| Counting time while omitting space | Fails to evaluate full resource usage | Form \(S(n)\) separately |
| Comparing algorithms on different data | Differences may stem from instances | Use identical instances or paired designs |
| Treating benchmarks as proof | Only tests a finite set | Separate experiments from guarantees |
| Omitting output cost | Listing problems may need \(\Omega(P)\) | Account for output size |
| Stating Big-O without a cost function | Cannot verify execution counts | Write sums or recurrences first |

## 30. Self-check exercises

### Exercise 1

In the pair-finding specification, why require \(i<j\)?

**Answer:** To guarantee two distinct positions and that each element is used at most once. This convention also avoids double-counting pairs in reverse order.

### Exercise 2

With \(A=[5]\) and \(K=10\), can the hash-table algorithm return pair \((0,0)\)?

**Answer:** No. Complement lookup happens before inserting the current element; no prior index exists, so NONE is returned.

### Exercise 3

With \(A=[5,5]\) and \(K=10\), why does the algorithm find a pair?

**Answer:** At index 0, \(5\mapsto0\) is stored. At index 1, complement 5 is already present, returning \((0,1)\).

### Exercise 4

Why does expected \(O(n)\) for a hash table not mean worst-case \(O(n)\)?

**Answer:** If many keys collide, each lookup/insert can cost \(O(n)\); total can be \(O(n^2)\). Expected bounds rest on hash-distribution and load-factor assumptions.

### Exercise 5

A hash table doubles capacity when full. Why is total resizing cost across \(n\) insertions \(O(n)\)?

**Answer:** Elements moved across expansions form a geometric sum \(1+2+4+\cdots+2^k=O(n)\). Thus amortized resizing cost per insertion is \(O(1)\).

### Exercise 6

If required to list all pairs and there are \(P\) valid pairs, what is the minimum time bound for emitting outputs?

**Answer:** \(\Omega(P)\), because at least \(P\) outputs must be written.

### Exercise 7

List three indispensable parts of a complete performance argument.

**Answer:** A valid answer must include a cost model and cost function, correctness/termination proof, and time/space analysis under explicit assumptions. Experiments add evidence on practical behavior.

## 31. Conclusion

A complete performance argument starts from a verifiable specification: what inputs consist of, what conditions outputs must meet, how edge cases are handled, and what arithmetic models assume. From there, choose algorithms and data structures, prove correctness via invariants or equivalent reasoning, prove termination, and build cost functions from operation counts before simplifying with asymptotic notation.

In the problem of finding a pair summing to \(K\), brute force has \(\Theta(n^2)\) worst-case; a hash table achieves expected \(O(n)\) under suitable hashing assumptions using \(O(n)\) auxiliary space; sorting plus two pointers gives \(O(n\log n)\) worst-case with corresponding record-storage cost. These conclusions hold accurately only when stating the word-RAM model, hash assumptions, bit lengths, and overflow handling. Finally, benchmarks verify constants and behavior on real data, yet never replace proof. Clearly separating specification, correctness, cost functions, assumptions, and measurements turns a complexity remark into a complete engineering argument.
