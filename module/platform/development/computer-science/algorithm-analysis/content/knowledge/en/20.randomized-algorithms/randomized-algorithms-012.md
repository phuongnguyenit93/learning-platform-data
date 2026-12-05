# Cost of random bit generation and stating assumptions

*Chapter: Randomized Algorithms*

Analysis of a randomized algorithm often begins by assuming that each sampling step, coin flip, or pivot selection has constant cost. This assumption is useful for focusing on algorithmic structure, yet it does not always fully reflect implementation. Generating a random number in a large range can require many random bits, transformations to avoid bias, generator state, operating system calls, or interaction with an entropy source.

For analysis results to be verifiable and reproducible, we must state the **randomness generation model** along with the **accounted cost**. For example, the random-word model may treat drawing a random integer within one machine word as \(O(1)\); the random-bit model counts each bit individually; and the implementation model must state the cost of the actual pseudorandom generator or entropy source.

A conclusion such as “Randomized QuickSort has expected running time \(O(n\log n)\)” is complete only when it states how pivot selection is modeled, whether pivot selection cost is counted, and whether the choices are assumed independent and uniform over the current subarray. If randomness generation is omitted from the model, it should be noted explicitly as an abstracted-away cost.

This lesson belongs to the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies algorithm correctness, time, and memory using asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; while combining lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale. Stating randomness generation assumptions helps readers understand which model the time, memory, and probability bounds rely on.

## 1. Randomness generation is part of the algorithm

A randomized algorithm may call a generator to:

- Choose a pivot in QuickSort or Quickselect.
- Choose a bucket or hash function in a hash table.
- Sample a subset of the data.
- Decide a branch by flipping a coin.
- Choose a trial order in randomized search.
- Create a fingerprint or random value for verification.

Each randomness generation call may involve multiple steps: drawing bits, converting bits into an integer in the required range, checking range validity, retrying if rejected, updating generator state, and sometimes drawing additional entropy from the system.

If the analysis model treats that entire sequence of work as a single primitive operation, that assumption must be stated explicitly. Otherwise, these steps must be included in the total cost.

## 2. Three commonly used models

### 2.1. The random-bit model

The random-bit model treats drawing a single independent, fair bit as a primitive operation of cost 1. Generating \(k\) bits costs \(O(k)\).

This model is appropriate when the number of bits needed depends on the numerical size of the input. For instance, choosing a number uniformly from 0 to \(N-1\) typically requires a number of bits proportional to \(\log N\).

### 2.2. The random-word model

The random-word model assumes a random machine word can be drawn in a single \(O(1)\) operation. If a machine word has \(w\) bits, operations on a single word are typically treated as constant cost.

This model is convenient when the target range fits within a machine word or when drawing an integer in that range is treated as primitive. If \(N\) exceeds the representable range of one word, one cannot implicitly assume a single word suffices to represent every outcome.

### 2.3. The implementation model

The implementation model accounts for the cost of a specific generator:

- Initializing and storing state.
- Updating state to produce the next value.
- Obtaining a seed.
- Drawing entropy from the operating system or hardware.
- Converting generator output into the required integer range.
- Synchronization when multiple threads access the generator concurrently.

In many applications, a pseudorandom number generator (PRNG) can produce many values after a single initialization at a small cost per value. Drawing initial entropy or synchronizing state can have a vastly different cost from normal generation cost.

## 3. Distinguishing random bits, random words, and random integers in a range

The following assumptions are not identical:

1. Each bit is independent and has equal probability of 0 and 1.
2. Each \(w\)-bit word is uniform over \(2^w\) values.
3. An integer is chosen uniformly over \(\{0,1,\ldots,N-1\}\).

From the first assumption, one can construct a uniform word by concatenating \(w\) independent bits. However, a uniform word does not automatically yield a uniform number in an \(N\)-element range if \(N\) does not divide \(2^w\).

For example, if we take a uniform 3-bit number from 0 to 7 and take the remainder modulo 6, the outcomes 0 and 1 can arise from two input values, whereas the outcomes 2, 3, 4, 5 each have only one corresponding input value. The distribution is therefore biased.

When a proof requires uniform selection over a range of size \(N\), one must ensure the transformation truly produces a uniform distribution or explicitly state the accepted level of bias.

## 4. Uniform integer selection via rejection sampling

A standard way to choose an integer uniformly in:

\[
\{0,1,\ldots,N-1\}
\]

is **rejection sampling**.

For \(N>1\), set:

\[
k=\lceil\log_2N\rceil.
\]

In each trial:

1. Generate \(k\) independent bits, forming an integer \(X\) uniform in \([0,2^k-1]\).
2. If \(X<N\), return \(X\).
3. If \(X\ge N\), reject the result and retry.

Every valid value \(0,\ldots,N-1\) has exactly one \(k\)-bit representation, so upon acceptance, the result is uniform over the target range.

### 4.1. Acceptance probability

The probability that a single trial is accepted is:

\[
p=\frac{N}{2^k}.
\]

For \(N>1\), since \(2^{k-1}<N\le2^k\), we have:

\[
\frac12<p\le1.
\]

The number of trials \(R\) follows a geometric distribution with expectation:

\[
\mathbb E[R]=\frac1p=\frac{2^k}{N}<2.
\]

Each trial uses \(k\) bits, so the expected number of random bits is:

\[
\mathbb E[B]=\frac{k}{p}
=\frac{k2^k}{N}<2k
=O(\log N).
\]

If \(N\) is a power of 2, every sample is valid and only one trial is needed.

### 4.2. Example with \(N=6\)

We have:

\[
k=\lceil\log_2 6\rceil=3.
\]

A single trial generates a uniform number from 0 to 7. Values 0 through 5 are accepted; 6 and 7 are rejected.

Acceptance probability:

\[
p=\frac68=\frac34.
\]

Expected number of trials:

\[
\mathbb E[R]=\frac43.
\]

Each value from 0 to 5 has equal probability after conditioning on the acceptance event. There is no modulo bias.

## 5. Expected cost is not the worst-case bound of rejection sampling

Rejection sampling has an expected number of trials less than 2 when choosing \(k=\lceil\log_2N\rceil\). However, the number of trials has no fixed upper bound: an unfavorable sequence of bits can keep producing rejected values.

The probability of needing more than \(t\) trials is:

\[
\Pr(R>t)=(1-p)^t.
\]

Since \(p>1/2\):

\[
\Pr(R>t)<\left(\frac12\right)^t.
\]

Therefore:

- The expected number of trials is \(O(1)\).
- The expected number of bits is \(O(\log N)\).
- The worst-case number of trials is not bounded by any fixed constant.

This is a clear example of the difference between an expected bound and a worst-case bound. If a system requires a maximum time per selection, one needs a primitive with a guaranteed time bound, an alternative method, or a protocol that allows reporting failure when the budget is exhausted.

## 6. Why can the modulo operation introduce bias?

Suppose \(X\) is uniform on \(\{0,\ldots,M-1\}\) and we return:

\[
Y=X\bmod N.
\]

If \(M=qN+r\), with \(0\le r<N\), then:

- The first \(r\) values of \(Y\) have \(q+1\) preimages.
- The remaining \(N-r\) values have \(q\) preimages.

When \(r\ne0\), the values do not have equal probabilities. Only when \(N\) divides \(M\) does the modulo operation produce a uniform distribution.

Example \(M=8\), \(N=6\):

| Value \(X\) | \(X\bmod6\) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 4 |
| 5 | 5 |
| 6 | 0 |
| 7 | 1 |

Values 0 and 1 each have probability \(2/8\), while 2 through 5 each have probability \(1/8\). This is modulo bias.

If an algorithm only needs a nearly uniform distribution and it has been proved that the deviation does not affect the conclusion, modulo may be acceptable. However, if the proof requires an exact uniform sample, one must use rejection sampling or a guaranteed uniform generation method.

## 7. Pseudorandom number generators (PRNGs)

A PRNG is a deterministic algorithm that generates a sequence of values that appear random. It typically maintains an internal state \(s_t\), updated via:

\[
s_{t+1}=G(s_t),
\]

and outputs a value:

\[
r_t=H(s_t).
\]

With the same initial state (seed), a PRNG determines the same output sequence. This property is very useful for reproducing experiments and debugging.

In theoretical models, we usually assume independent and fair random bits. A concrete PRNG does not automatically satisfy that mathematical assumption exactly. Using a PRNG in an implementation must be based on the generator's properties, period length, initialization method, and application requirements.

When stating an analysis, one may write:

- The proof uses the independent, fair random-bit model.
- The implementation uses a specific PRNG with a provided seed.
- Experimental results are reproducible with that seed.
- Theoretical guarantees rely on the ideal randomness model; substituting a PRNG is a separate implementation assumption.

## 8. Entropy sources and initialization cost

A PRNG requires an initial state. A seed may be obtained from:

- A fixed value to reproduce an experiment.
- A clock or environmental data, if only avoiding identical runs at the application level is needed.
- An operating system or hardware entropy source, when unpredictability is required.

These sources have different costs and properties. Drawing entropy from the operating system can be time-consuming, may block when the system lacks sufficient entropy, and may incur synchronization cost. Therefore, one should not count every PRNG call as an entropy-source call if the application seeds once and then generates many values.

Conversely, if every request reinitializes the generator from a system source, initialization cost can become a substantial fraction of each request.

A cost model can separate:

\[
C_{\mathrm{random}}
=C_{\mathrm{seed}}
+qC_{\mathrm{next}}
+C_{\mathrm{range}},
\]

where:

- \(C_{\mathrm{seed}}\): state initialization cost.
- \(q\): number of random values to generate.
- \(C_{\mathrm{next}}\): cost to produce one PRNG output.
- \(C_{\mathrm{range}}\): cost to map the output into the required range, including retries if any.

Separating the components helps identify which cost is paid once, which repeats per value, and which has a probabilistic tail.

## 9. Standard PRNGs vs. CSPRNGs

A PRNG for simulations or ordinary randomized algorithms needs statistical properties suited to the analysis model and sufficiently good performance.

In adversarial applications, such as generating tokens, keys, or secrets, a cryptographically secure pseudorandom number generator (CSPRNG) is required. A CSPRNG is designed so that outputs are hard to predict when an adversary knows partial information about the sequence.

One must not replace a CSPRNG with a fast but insecure generator when unpredictability is a security requirement. Conversely, a CSPRNG is not needed for every simulation if there is no security requirement; a PRNG with a fixed seed can be more convenient for reproducibility.

Cryptographic security and ideal independence in algorithmic proofs are two related but non-identical properties. When using a CSPRNG to instantiate a randomized model, one must state the security assumption and the scope to which the proof applies.

## 10. Example: pivot selection cost in QuickSort

QuickSort chooses a pivot in a subarray of \(m\) elements. If a uniform selection in the subarray is assumed to cost \(O(1)\), partitioning still costs \(O(m)\), and the expected recurrence is commonly written:

\[
T(m)=m-1+\frac1m
\sum_{k=0}^{m-1}\left(T(k)+T(m-1-k)\right).
\]

However, to implement uniform selection, the algorithm must generate an integer in a range of \(m\) values.

If using the random-word model and treating uniform selection within one word's range as \(O(1)\), pivot cost is \(O(1)\) per call. The total number of Quicksort partition calls is \(O(n)\), so the total pivot selection cost is \(O(n)\), smaller than the \(O(n\log n)\) order of partitioning and recursion in the expected analysis.

If using the random-bit model and rejection sampling, one pivot selection requires \(O(\log m)\) expected bits. Across the recursion tree, the total expected number of bits must be summed over the sizes of partitioned subarrays:

\[
\mathbb E[B_{\mathrm{pivot}}]
=O\left(\mathbb E\left[\sum_{\text{call }v}
\log m_v\right]\right).
\]

One cannot automatically replace this sum with \(O(n)\) or ignore it without justification. However, because each call has expected pivot selection cost \(O(\log m_v)\), while partitioning already costs \(\Theta(m_v)\), for \(m_v\ge2\) we have \(\log m_v=O(m_v)\). The total pivot generation cost is therefore absorbed into the total partitioning cost, giving the \(O(n\log n)\) expected bound.

This example shows that the random-word model makes formulas cleaner, whereas the random-bit model allows describing index-generation costs more accurately.

## 11. Example: selecting a uniform element for sampling

Suppose we need to draw one random element from an array of \(N\) elements.

An exact uniform selection must give each index probability:

\[
\Pr(I=i)=\frac1N,\qquad 0\le i<N.
\]

If we take a \(w\)-bit random word and reduce modulo \(N\), the distribution can be biased when \(N\) does not divide \(2^w\). If we use rejection sampling with \(k=\lceil\log_2N\rceil\), we get an exact uniform distribution and \(O(\log N)\) expected bits.

If only one element is drawn, array access cost may be \(O(1)\), yet index generation cost under the random-bit model is \(O(\log N)\) expected bits. If the random-word model treats drawing a number in the range as primitive, the total cost is written as \(O(1)\).

The two conclusions do not contradict each other; they use two different units of cost.

## 12. Randomness generation cost in multi-element sampling algorithms

Suppose we need to sample \(s\) elements from \(N\) elements.

There are several methods:

- Draw \(s\) independent indices with replacement.
- Sample without replacement using reservoir sampling.
- Shuffle the array and take the first \(s\) elements.
- Use a data structure to select among unselected elements.

Each method has a different number of generator calls, memory cost, and number of data accesses.

For example, reservoir sampling over a data stream can process \(N\) elements using \(O(s)\) memory. At the \(i\)-th element (\(i>s\)), the algorithm generates an index in \([0,i]\); if the index is less than \(s\), it replaces the corresponding element in the reservoir.

If each index selection costs \(O(1)\) under the random-word model, randomness processing time is \(O(N)\). Under the random-bit model, selecting in a range of size \(i+1\) requires \(O(\log i)\) expected bits, so the total expected number of bits is bounded by:

\[
O\left(\sum_{i=s+1}^{N}\log i\right)
=O(N\log N).
\]

This is a coarse bound on the number of bits if each selection uses direct rejection sampling. The actual bound can be improved with better sampling algorithms or generators. When reporting, one must state whether integer selections or random bits are being counted.

## 13. Randomness generation cost and memory

Not all modeling choices affect only time.

A PRNG with internal state requires memory. If each thread has its own generator, state memory grows with the number of threads. If the entire random sequence is stored before processing, memory grows with the number of generated values.

Conversely, if values are generated sequentially and consumed immediately, extra memory can be \(O(1)\) for generator state, outside the algorithm's data space.

For parallel algorithms, each thread may need an independent random stream or a controllable stream-splitting method. Sharing one PRNG state can cause lock contention and degrade performance. Creating separate states increases memory and requires ensuring threads do not accidentally use identical sequences.

## 14. Synchronization cost in parallel randomness generation

In multithreaded programs, there are two common designs:

**One shared PRNG:** multiple threads access a single state. If locking is required to update state, each generation may need synchronization. Lock wait time can exceed the cost of the generation operation itself.

**Per-thread PRNG:** each thread has its own state. This reduces contention but requires initializing and managing multiple states, while avoiding threads accidentally producing correlated or duplicate sequences.

Parallel analysis should separate:

- Total number of random values to generate.
- Generation work per thread.
- State initialization cost.
- Synchronization or stream-splitting cost.
- Memory for state.

An algorithm with \(O(n)\) generator calls in the sequential model does not automatically achieve \(O(n/p)\) parallel time if a shared generator becomes lock-bound.

## 15. Reproducibility and seeds

A seed is data that initializes a PRNG's state. Using the same generation algorithm and the same seed, a program usually reproduces the same output sequence.

Reproducibility is useful for:

- Debugging a failed run.
- Comparing two versions of an algorithm on the same sequence of random choices.
- Reproducing benchmarks.
- Recording the conditions of an experiment.
- Checking stability when changing compilers or data structures.

An experimental report should record:

1. Generator name and version.
2. How seeds are generated or the fixed seed values.
3. How random streams are split if running in parallel.
4. Number of runs and input sizes.
5. Input distribution and sampling parameters.
6. Whether initialization cost is included in the measured time.

A fixed seed helps reproduce an experiment, but does not prove the algorithm is correct for all random sequences. To assess sensitivity, one should run multiple seeds or use appropriate probabilistic analysis.

## 16. Stating assumptions in a theoretical analysis

An analysis of a randomized algorithm should state at minimum:

| Component | Question to answer |
|---|---|
| Randomness space | What are the possible bits, words, or choices? |
| Distribution | Uniform, independent, conditional, or another specific distribution? |
| Generator | Ideal randomness model or a concrete PRNG? |
| Cost | How much does each bit, each word, or each ranged integer cost? |
| Range conversion | Is modulo, rejection sampling, or another transformation used? |
| Initialization | Are seeding and entropy counted in running time? |
| Resources | How are time, memory, I/O, and synchronization accounted for? |
| Guarantee | Worst-case, expected, high-probability, or error probability bound? |
| Reproducibility | Are seed, generator version, and stream splitting disclosed? |

If an assumption is not stated, the reader may not know whether an \(O(1)\) bound for generation is per machine word, per bit, or simply an abstract operation.

## 17. Sample assumption statements

A report can use a template such as:

> The algorithm uses independent and fair random bits. The analysis model charges cost 1 per generated bit and separately accounts for the cost of converting a bit string into an integer in the required range. Uniform sampling uses rejection sampling; the number of trials has expectation less than 2 but no fixed worst-case bound. Expected bounds are taken over internal randomness with the input held fixed. Entropy source initialization cost is excluded from the main loop's time bound and reported separately.

If using the random-word model, one can substitute:

> Each call generating a uniform \(w\)-bit word is treated as an \(O(1)\) operation. Pivot choices are assumed independent and uniform over current positions. The target range fits within one machine word; the cost of converting randomness into a valid index is treated as part of the primitive. The time bound is in expectation over pivot choices, not a worst-case bound over all random sequences.

These are illustrative templates; they must be adapted to the actual generator and implementation.

## 18. Vague assumptions to avoid stating

The following statements are insufficiently clear:

- “Choose a random pivot” without saying whether uniform by position or by value.
- “Independent random numbers” while sharing a single state or reusing the same sample.
- “Generate an integer in \(O(1)\)” when the range can exceed one machine word.
- “Use `random()`” without saying whether the transformation has modulo bias.
- “The algorithm runs in \(O(n)\)” without distinguishing expected from worst-case.
- “Fast generator” without disclosing initialization, synchronization, and measurement method.
- “Reproducible results” without saving the seed or generator version.

A good assumption must be specific enough that others can determine whether it fits their model and implementation.

## 19. Verifying correctness of ranged generation

When an algorithm requires uniform selection among \(N\) choices, one must verify:

1. Every value from 0 to \(N-1\) can be generated.
2. Every value has the same probability after the transformation step.
3. Calls have the independence relation required by the proof.
4. No out-of-range value is returned.
5. If retries exist, termination probability and expected cost are analyzed.
6. If there is a retry limit, behavior when the budget is exhausted is defined.

With rejection sampling, the output distribution upon acceptance is uniform. However, the number of trials has a geometric tail and no fixed worst-case bound. If a cap of \(t\) trials is set and failure is returned when all are rejected, the probability of failure due to budget exhaustion is:

\[
\Pr(R>t)=(1-p)^t.
\]

When \(p>1/2\), this value is less than \(2^{-t}\). This is a time-bounded design that introduces a probability of failing to produce a result; it must be described explicitly rather than silently falling back to a biased modulo value.

## 20. Distinguishing randomness cost from error probability

Randomness generation cost and algorithm error probability are two different quantities:

- Randomness generation cost measures the number of bits, words, calls, or time to produce choices.
- Error probability measures the likelihood that the output disagrees with the right answer.

One algorithm may generate many bits yet always answer correctly. Another algorithm may generate only a few bits yet use them to make a conclusion with a small error probability.

When increasing repetitions to reduce error probability, randomness generation cost usually increases with the number of trials. Both should be presented:

\[
\text{Resources}(n,r)
\quad\text{and}\quad
\Pr(\text{wrong}\mid n,r).
\]

One cannot deduce the error probability solely from the number of generated bits without knowing how the algorithm uses those bits.

## 21. Common mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Treating a random integer in any range as always \(O(1)\) | May require many bits or retries | State random-word or random-bit model |
| Using modulo without checking divisibility | Can produce a biased distribution | Use rejection sampling or prove the bias bound |
| Treating rejection sampling retry count as constant worst-case | Rejected sequence can be arbitrarily long | State expected bound and tail bound separately |
| Equating a PRNG with ideal independent bits | A PRNG is deterministic given its seed | State theoretical model and implementation assumptions |
| Counting every PRNG draw as an entropy-source call | Can overcount initialization cost | Separate seeding, state update, and range conversion |
| Ignoring synchronization cost of a shared PRNG | Multiple threads may contend on locks | Analyze per-thread generator and synchronization cost |
| Thinking a fixed seed proves randomness | A fixed seed only reproduces one sequence | Use seed for reproducibility; use multiple runs and proofs for probabilistic guarantees |
| Not recording the randomness source in reports | Cannot verify independence/uniformity assumptions | Describe sample space, distribution, and source |
| Confusing generation cost with error probability | One measures resources, the other measures reliability | Report both functions separately |
| Omitting behavior when retry budget runs out | Algorithm may fail to return a result or break uniformity | Clearly define failure status or proper fallback mechanism |

## 22. Procedure for analyzing and reporting randomness generation cost

When designing or evaluating a randomized algorithm:

1. **List points where randomness is used.** Mark every call to choose pivots, sample, hash, or flip coins.
2. **Choose the model.** Random-bit, random-word, or implementation model.
3. **Define the distribution.** Clearly state uniform, independent, conditional, or specific distribution.
4. **Check range conversion.** Determine whether modulo bias, rejection sampling, or another transformation is present.
5. **Separate initialization cost.** Are seeding, entropy, and PRNG state included in main running time?
6. **Count calls.** Number of bits, words, and trials as a function of input size.
7. **Analyze expected and worst-case.** If retries exist, compute both expectation and tail probability.
8. **Account for memory.** PRNG state, stored samples, and per-thread state.
9. **Account for I/O and synchronization.** Entropy source, locks, and inter-thread communication if any.
10. **Tie to the algorithmic proof.** Confirm the randomness generation assumptions suffice to derive the stated probability bounds.
11. **Disclose reproducibility.** Record seed, generator version, and stream-splitting method for experiments.
12. **State limitations.** Distinguish the mathematical model from the guarantees of the implemented generator.

## 23. Self-check exercises

### Exercise 1

To uniformly choose a number in \(\{0,\ldots,9\}\), how many bits are needed per rejection sampling trial?

**Answer:**

\[
k=\lceil\log_2 10\rceil=4.
\]

### Exercise 2

With \(N=10\), what is the acceptance probability of a 4-bit trial?

**Answer:**

\[
p=\frac{10}{16}=\frac58.
\]

### Exercise 3

With rejection sampling and acceptance probability \(p\), what is the expected number of trials?

**Answer:**

\[
\mathbb E[R]=\frac1p.
\]

### Exercise 4

Why does taking a 3-bit number and taking modulo 6 not yield a uniform distribution?

**Answer:** There are 8 input values. Two outcomes, remainders 0 and 1, have two preimages, while remainders 2, 3, 4, 5 each have only one preimage, so the probabilities are unequal.

### Exercise 5

What is a PRNG with a fixed seed useful for in experiments?

**Answer:** It helps reproduce the same sequence of choices for debugging and comparing versions. It does not prove that every random sequence gives good results.

### Exercise 6

If each pivot generation using rejection sampling needs \(O(\log m)\) expected bits, why can we not always write the pivot cost as \(O(1)\) in the random-bit model?

**Answer:** The number of bits needed grows with the number of bits required to represent a range of \(m\) positions. Only in the random-word model or when treating ranged selection as a primitive can the cost be viewed as \(O(1)\).

### Exercise 7

A uniform selection has acceptance probability \(p=3/4\). If at most 5 trials are allowed and failure is reported when all are rejected, what is the probability of failing due to exhausting the budget?

**Answer:**

\[
(1-p)^5=\left(\frac14\right)^5=\frac1{1024}.
\]

## 24. Conclusion

The cost of randomness generation depends on the model: random-bit counts each bit, random-word treats a machine word as a constant-time operation, and the implementation model must account for the generator, seed, entropy, range conversion, and synchronization. Uniformly selecting within a range is not always just drawing a word and taking modulo; if the range does not divide the source space size, modulo can introduce bias. Rejection sampling yields an exact uniform distribution with a small expected number of trials, yet has no fixed worst-case bound.

A reliable analysis must disclose the randomness source, distribution, independence assumption, ranged number generation method, cost unit, initialization cost, time/memory budget, and type of guarantee being claimed. PRNGs support performance and reproducibility, while CSPRNGs are appropriate when unpredictability against an adversary is needed; both must be placed in the right model. Separating randomness generation cost from error probability helps readers evaluate both the performance and reliability of an algorithm.
