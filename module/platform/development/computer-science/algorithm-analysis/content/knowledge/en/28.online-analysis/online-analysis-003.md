# Optimal offline solver as the benchmark

An online algorithm must make decisions as data arrives incrementally. At decision time, it knows only the beginning of the request sequence; the future part has not yet appeared. A decision may be irrevocable, such as having bought equipment, rejected a request, or evicted a page from a cache.

To evaluate the quality of online decisions, we typically compare them against an optimal offline solver. The offline solver is allowed to know the entire input sequence from the start, so it can choose the best plan for that sequence. The optimal offline value is denoted by \(\mathrm{OPT}(\sigma)\), where \(\sigma\) is the request sequence.

The key point is that both solvers must be evaluated on the same input sequence, the same validity rules, the same resource limits, and the same objective function. The offline solver knows the future, but it is not allowed to use extra resources or violate rules that the online algorithm must obey. The difference in future information is precisely what competitive analysis aims to measure.

This lesson establishes \(\mathrm{OPT}\) as a benchmark, defines the competitive ratio, solves the ski rental and cache page replacement problems, and then shows how to use lower bounds or near-optimal solvers when \(\mathrm{OPT}\) cannot be computed exactly.

## 1. Learning objectives

After this lesson, you can:

- Distinguish an online algorithm from an offline solver.
- Define the optimal offline solution \(\mathrm{OPT}(\sigma)\).
- Identify the conditions for a fair comparison with OPT.
- State the competitive ratio for minimization and maximization problems.
- Explain the role of the additive constant in the competitive definition.
- Analyze the ski rental problem using OPT.
- Explain the optimal page replacement strategy when the request sequence is known in advance.
- Use OPT to construct lower bounds for online algorithms.
- Distinguish offline OPT from a distributionally optimal policy.
- Handle cases where OPT cannot be computed exactly.
- Recognize the limitations of competitive conclusions and empirical measurements.

## 2. Online and offline algorithms

### 2.1. Request sequence

An online problem receives requests in order:

\[
\sigma=(r_1,r_2,\ldots,r_n).
\]

When processing \(r_t\), the online algorithm is only allowed to use:

- The requests \(r_1,\ldots,r_t\) that have appeared.
- The current state produced by previous decisions.
- Fixed information announced beforehand, such as cache capacity or purchase price.

It must not rely on \(r_{t+1},\ldots,r_n\) if those requests have not yet arrived.

An online decision often must be executed immediately. If the system has already rejected a job, sent a packet, or evicted a page from the cache, it may not be able to revise the decision once more information becomes known.

### 2.2. Offline solver

An offline solver receives the entire sequence \(\sigma\) before deciding. It can choose a plan based on both the past and the future of the sequence.

Notation:

\[
\mathrm{OPT}(\sigma)
\]

is the objective value of the best offline plan for sequence \(\sigma\).

For a cost-minimization problem:

\[
\mathrm{OPT}(\sigma)
=
\min_{S\in\mathcal{F}(\sigma)}
\operatorname{Cost}(S),
\]

where \(\mathcal{F}(\sigma)\) is the set of valid plans for that request sequence.

For a benefit-maximization problem:

\[
\mathrm{OPT}(\sigma)
=
\max_{S\in\mathcal{F}(\sigma)}
\operatorname{Value}(S).
\]

The offline solver does not necessarily have to execute beforehand in the system. It can simply be a mathematical object used to evaluate the online algorithm.

### 2.3. Example of a decision with prior knowledge of the future

Suppose a system has one slot in a cache. Two pages A and B may be requested in the future.

When a page must be chosen for eviction:

- The online algorithm only knows the requests that have already occurred.
- The offline solver knows which page will be requested earliest in the remainder.
- The offline solver can keep the page about to be used and evict the page whose next use is furthest away.

It is future information that gives the offline decision its advantage.

## 3. OPT must use the same model

A comparison is meaningful only when the online algorithm and OPT solve the same problem.

### 3.1. Same input sequence

Both solvers must receive the same sequence \(\sigma\), the same request order, and the same data scale.

One must not give the online algorithm a hard sequence yet compare it with OPT on an easier sequence.

### 3.2. Same validity rules

If a request must be processed before a deadline, both plans must respect that deadline.

If a job cannot be split, OPT must not split the job just to achieve a lower cost either.

If a request cannot be rejected, OPT must also process it.

### 3.3. Same resource limits

For example, if the cache has capacity k pages, OPT is also allowed to keep at most k pages.

If the online algorithm has P processors, it should not be compared against an OPT with infinite processors unless the research goal intentionally uses a relaxed model and explicitly states so.

A benchmark with more resources can be useful for measuring distance to an ideal limit, but that is a different comparison.

### 3.4. Same objective function

If the online algorithm is evaluated by total cost, OPT must also minimize the corresponding total cost.

If the objective is the number of completed requests, one cannot use an OPT minimizing wait time and call that result the same benchmark.

### 3.5. Differing only in future information

In the standard model, OPT's advantage is knowing the entire request sequence before deciding. It still must obey the operational rules of the problem.

The comparison can be summarized as follows:

| Component | Online algorithm | Offline OPT |
|---|---|---|
| Request sequence | Same \(\sigma\) | Same \(\sigma\) |
| Processing order | By request order | By request order if the problem requires |
| Future information | Unknown | Fully known |
| Resource limits | Per model | Same limits |
| Validity rules | Must obey | Must obey |
| Objective | Minimize or maximize | Same objective |

## 4. Competitive ratio

### 4.1. Minimization problems

Suppose online algorithm A has cost:

\[
A(\sigma).
\]

An algorithm A is called c-competitive if there exists a constant \(\beta\ge0\), independent of the sequence \(\sigma\), such that for all valid sequences:

\[
\boxed{
A(\sigma)\le c\cdot\mathrm{OPT}(\sigma)+\beta.
}
\]

Here:

- \(c\) is the competitive ratio.
- \(\beta\) is the additive constant.
- \(\mathrm{OPT}(\sigma)\) is the optimal offline cost.

If \(\beta=0\), we have the pure ratio form:

\[
A(\sigma)\le c\cdot\mathrm{OPT}(\sigma).
\]

The smaller the competitive ratio, the closer the online algorithm is to OPT in the worst-case sense.

### 4.2. Ratio on an individual sequence

When \(\mathrm{OPT}(\sigma)>0\), one can consider:

\[
R_A(\sigma)=
\frac{A(\sigma)}{\mathrm{OPT}(\sigma)}.
\]

The pure competitive ratio in the case without an additive constant is:

\[
\boxed{
c_A=\sup_{\sigma:\mathrm{OPT}(\sigma)>0}
\frac{A(\sigma)}{\mathrm{OPT}(\sigma)}.
}
\]

Taking the supremum over all valid sequences means considering the sequence that is most disadvantageous to the algorithm.

An algorithm having ratio 1 on some sequences is not necessarily online-optimal. All sequences in the input domain must be considered.

### 4.3. Why is an additive constant needed?

There are cases where OPT is very small or equal to 0, making the ratio undefined or overly sensitive to a fixed initialization cost.

For example, the online algorithm must pay a startup cost of 5 units, while OPT on an empty sequence has cost 0. There exists no finite c satisfying:

\[
5\le c\cdot0.
\]

However, one can use:

\[
A(\sigma)\le c\cdot\mathrm{OPT}(\sigma)+5.
\]

The additive constant allows ignoring a fixed cost that does not grow with sequence length.

\(\beta\) must not be chosen to depend on \(\sigma\), because doing so can make the inequality meaningless.

### 4.4. Maximization problems

For benefit-maximization problems, A is often called c-competitive if:

\[
A(\sigma)\ge
\frac{\mathrm{OPT}(\sigma)}{c}
-\beta.
\]

When \(\beta=0\), this is equivalent to:

\[
\frac{\mathrm{OPT}(\sigma)}{A(\sigma)}
\le c
\]

when \(A(\sigma)>0\).

The convention must be stated clearly because some sources define the ratio for maximization problems in the inverted direction.

## 5. Worst-case analysis and adversaries

### 5.1. An adversary choosing the sequence

In deterministic competitive analysis, an online algorithm is evaluated over all valid sequences. One can imagine an adversary that knows what the algorithm will do and chooses the most disadvantageous sequence.

The adversary does not necessarily have to change requests after each step. In deterministic analysis, we only need to prove there exists a fixed sequence making the cost ratio large.

### 5.2. Why does knowing OPT still not help A?

During analysis, the prover can know the entire sequence and compute OPT. However, the online algorithm A does not receive that information at decision time.

One must separate clearly:

- The analyst gets to see the complete sequence for evaluation.
- The offline solver gets to see the complete sequence to choose a plan.
- The online algorithm only sees the arrived prefix.

If A is inadvertently given knowledge of the future during execution, the problem model has been changed.

### 5.3. Competitive is not average over a distribution

The standard competitive ratio typically considers the worst-case sequence, rather than averaging over an input distribution.

An algorithm can run very well on common data yet have a poor competitive ratio on a rare sequence. Conversely, an algorithm with a good competitive guarantee may not be the fastest choice on a real-world workload.

Competitive analysis and probabilistic evaluation answer two different questions.

## 6. Example 1: The ski rental problem

The ski rental problem is a classic example of the advantage of knowing the future.

### 6.1. Model

A person needs to use equipment for T days, without knowing T in advance.

There are two options:

- Rent at price r per day.
- Buy at fixed price B and afterward pay no rent.

Assume B and r are positive numbers. The user must satisfy demand on all days.

The online algorithm does not know T. The offline solver knows the total number of usage days in advance.

### 6.2. Offline OPT

If T is known in advance:

- If renting the whole way rT is less than B, OPT rents for T days.
- If buying costs no more than renting, OPT buys right from the start.

Therefore:

\[
\boxed{
\mathrm{OPT}(T)=\min(rT,B).
}
\]

This is the benchmark for every online strategy in this model.

### 6.3. A simple online strategy

A strategy is:

1. Rent for about \(B/r\) days.
2. If the equipment is still needed after that period, buy the equipment.
3. Do not rent further after having bought.

Assume \(B/r\) is an integer so the formulas are easy to present. Let \(m=B/r\).

If T does not exceed m:

\[
A(T)=rT.
\]

If T is greater than m:

\[
A(T)=rm+B=2B.
\]

### 6.4. Proof of the competitive ratio

Consider two cases.

**Case 1: \(T\le m\).**

Since \(rm=B\), we have:

\[
rT\le B.
\]

OPT rents the whole way:

\[
\mathrm{OPT}(T)=rT.
\]

The online algorithm also rents the whole way:

\[
A(T)=rT=\mathrm{OPT}(T).
\]

The ratio equals 1.

**Case 2: \(T>m\).**

The online algorithm rented for m days and then bought:

\[
A(T)=rm+B=B+B=2B.
\]

OPT knows T in advance, so it buys immediately:

\[
\mathrm{OPT}(T)=B.
\]

Therefore:

\[
\frac{A(T)}{\mathrm{OPT}(T)}
=
\frac{2B}{B}=2.
\]

Combining both cases:

\[
\boxed{A(T)\le2\cdot\mathrm{OPT}(T).}
\]

This strategy is 2-competitive in the stated model.

### 6.5. Numerical example

Suppose:

- Daily rental price \(r=10\).
- Purchase price \(B=100\).
- Rental threshold \(m=B/r=10\) days.

If needed for only 4 days:

\[
A=4\cdot10=40,\qquad OPT=40.
\]

If needed for 30 days:

\[
A=10\cdot10+100=200,
\qquad OPT=100.
\]

The ratio in the second case equals 2.

### 6.6. Why can the strategy not know the exact best time?

If it buys earlier, the algorithm can lose money when demand ends right afterward. If it buys later, it can pay too much rent when demand lasts long.

At decision time, two sequences with the same prefix can continue in two different ways:

- One sequence ends immediately, so renting is good.
- One sequence lasts very long, so buying early is good.

The online algorithm must choose the same decision for two sequences with the same prefix. This is the source of the trade-off.

### 6.7. If B/r is not an integer

A threshold based on total rent paid can be used. The algorithm rents until cumulative rent reaches or exceeds B, and then buys if demand remains.

The exact analysis depends on the convention for when buying occurs and when daily rent is charged. The convention must be defined before writing the inequality; the 2-competitive conclusion can still be achieved with an appropriate threshold setting.

## 7. Example 2: OPT in the cache page replacement problem

### 7.1. Paging model

Suppose a cache has capacity k pages. The system receives a page request sequence:

\[
\sigma=(p_1,p_2,\ldots,p_n).
\]

When a page is requested:

- If the page is already in the cache, it is a cache hit.
- If the page is not present, it is a cache miss.
- If the cache is full, the system must choose a page to evict before loading the new page.

The objective is to minimize the number of cache misses.

### 7.2. Online algorithm

An algorithm like LRU (Least Recently Used) evicts the page that has not been accessed for the longest time.

LRU relies only on access history. It does not know which page will be requested in the future.

### 7.3. Optimal offline solver

In the standard paging model, the optimal offline algorithm is often called MIN or Belady.

When a page needs to be evicted, MIN evicts the page whose next use is furthest in the future. If that page is never requested again, it can be regarded as having its next use time at infinity.

This rule uses future information to avoid evicting a page about to be accessed.

### 7.4. Example

Suppose a cache has capacity 2 pages, initially empty, and the request sequence:

\[
A,\ B,\ C,\ A,\ B,\ D,\ A,\ B.
\]

We trace the two strategies separately. In the cache column, order does not indicate priority; notes after the table explain replacement decisions.

| Request | LRU: cache after request | MIN: cache after request |
|---|---|---|
| A | A (miss) | A (miss) |
| B | A, B (miss) | A, B (miss) |
| C | B, C (miss) | A, C (miss) |
| A | C, A (miss) | A, C (hit) |
| B | A, B (miss) | A, B (miss) |
| D | B, D (miss) | A, D (miss) |
| A | D, A (miss) | A, D (hit) |
| B | A, B (miss) | A, B (miss) |

At request C, MIN knows A will be used right afterward while B is used later, so it evicts B. When B is requested, MIN evicts C because C no longer appears in the remainder. When D is requested, MIN keeps A because A is requested before B, so it evicts B.

LRU does not know the future. It sequentially evicts A, B, C, A, B, and D in least-recently-used order, so all 8 requests are misses. MIN has 6 misses and 2 hits. This example shows that future information can reduce the number of page loads on the same sequence.


### 7.5. Competitive ratio

For standard paging with cache capacity k, LRU has a k-competitive guarantee compared to OPT in the deterministic competitive model:

\[
\operatorname{Miss}_{LRU}(\sigma)
\le
k\cdot
\operatorname{Miss}_{OPT}(\sigma)
\]

under the standard convention and the same appropriate initial state.

This result shows that an online algorithm can have more cache misses than OPT, yet the worst-case ratio is still bounded by k.

This formula should not be applied if the model is changed—such as having different page costs, multi-level caches, prefetching, or the ability to load multiple pages at once—without adjusting the proof.

## 8. OPT is a benchmark, not always a deployable algorithm

### 8.1. OPT can be expensive

Some problems can compute optimal offline solutions in polynomial time. Other problems can be NP-hard or require exponential time.

Even so, OPT can still be defined mathematically. We can use it as a theoretical benchmark without needing to implement an efficient optimal solver for every input size.

### 8.2. Exact solvers for small inputs

In experiments, OPT can be computed exactly on short sequences or small datasets using:

- Dynamic programming.
- State-space search.
- Integer programming.
- Exhaustive enumeration of valid plans.
- Specialized optimization solvers.

As size grows, the cost of computing OPT can become too large. Then lower bounds, near-optimal algorithms, or other benchmarks must be used.

### 8.3. OPT is not necessarily a feasible online algorithm

OPT knows the entire future. If implemented directly in a system, it would require storing or receiving the request sequence beforehand, which may not be feasible.

Therefore, OPT's role is mainly quality evaluation, bound analysis, and understanding the loss due to missing information.

## 9. Using OPT to prove lower bounds

A common way to prove that online algorithms cannot have a competitive ratio better than a certain threshold is to construct a disadvantageous request sequence.

### 9.1. Adversarial argument

Basic procedure:

1. Consider an arbitrary online algorithm A.
2. Construct a request sequence such that A's decisions incur high cost.
3. Compute or upper-bound OPT's cost on that exact sequence.
4. Take the ratio between A's cost and OPT's cost.
5. Prove the ratio can reach or approach a value c.

If for every online algorithm there exists a sequence making the ratio at least c, then no algorithm can guarantee a ratio smaller than c in that model.

### 9.2. Distinguishing an algorithm's lower bound from a problem's lower bound

- A lower bound of a specific algorithm describes the worst case of that algorithm itself.
- A competitive lower bound of a problem applies to all online algorithms in a model class.

To prove a problem lower bound, it is not enough merely to present one poorly performing algorithm. One must argue that every online algorithm can be placed in a disadvantageous situation.

### 9.3. The same sequence is mandatory

When computing the ratio:

\[
\frac{A(\sigma)}{OPT(\sigma)},
\]

both numerator and denominator must correspond to the same \(\sigma\). If two different sequences are used, the ratio no longer reflects the advantage from knowing the future.

## 10. When OPT cannot be computed exactly

There are several ways to continue evaluating the algorithm.

### 10.1. Using a lower bound on OPT

Suppose a lower bound \(L(\sigma)\) is found such that:

\[
L(\sigma)\le OPT(\sigma).
\]

If it is proved that:

\[
A(\sigma)\le cL(\sigma)+\beta,
\]

then:

\[
A(\sigma)\le cOPT(\sigma)+\beta.
\]

Since \(L\le OPT\), this is a valid way to deduce a competitive guarantee, provided bound L is proved for all sequences.

### 10.2. Using a near-optimal solution

Suppose an offline solver returns value \(\widetilde{OPT}\) with guarantee:

\[
OPT(\sigma)\le\widetilde{OPT}(\sigma)
\le\alpha OPT(\sigma)
\]

for \(\alpha\ge1\).

If the online algorithm satisfies:

\[
A(\sigma)\le c\widetilde{OPT}(\sigma),
\]

then:

\[
A(\sigma)\le c\alpha OPT(\sigma).
\]

The guarantee relative to OPT is multiplied by factor \(\alpha\). The accuracy of the near-optimal benchmark must be clearly reported.

### 10.3. Using an empirical benchmark

If no mathematical bound exists, the best available solver can be used on small or medium datasets. However, in that case the result is only an empirical comparison, not a competitive proof.

One should report:

- Dataset and how sequences were generated.
- Input sizes.
- Solver version and parameters.
- Benchmark running time.
- Gap between the benchmark solution and known lower bounds, if any.
- Cases not solved to optimality within the time limit.

## 11. OPT and distributionally optimal policies

Do not confuse the following two objects.

### 11.1. OPT knows the specific sequence

\(\mathrm{OPT}(\sigma)\) knows the entire specific sequence and chooses the best plan for that sequence.

It is a per-sequence benchmark.

### 11.2. Distributionally optimal policy

If the probability distribution D of input sequences is known, one can choose a policy minimizing expected cost:

\[
\min_A \mathbb{E}_{\sigma\sim D}[A(\sigma)].
\]

This policy does not necessarily know the specific sequence in advance. It only knows the distribution or probabilistic model.

The expected value of the optimal policy under D differs from the expectation of offline OPT:

\[
\min_A\mathbb{E}[A(\sigma)]
\quad\text{and}\quad
\mathbb{E}[\mathrm{OPT}(\sigma)]
\]

are two different quantities.

Because OPT is allowed to choose a plan after knowing the sequence, it can achieve a lower cost than a policy that must decide before knowing the sequence.

## 12. Randomized algorithms and OPT

An online algorithm can use randomness to reduce the chance of being exploited by an adversary.

Let \(A(\sigma,\omega)\) be the cost of algorithm A when using sequence \(\sigma\) and random variable \(\omega\).

A randomized competitive guarantee typically has the form:

\[
\mathbb{E}_{\omega}[A(\sigma,\omega)]
\le
c\cdot OPT(\sigma)+\beta.
\]

In this notation, sequence \(\sigma\) is fixed and the expectation is taken over A's random decisions.

The adversary model must be stated:

- An oblivious adversary chooses the sequence before knowing A's random outcomes.
- An adaptive adversary can observe part of A's behavior or state and then choose the next request, depending on the specific model.

Guarantees against an oblivious adversary do not automatically apply to an adaptive adversary.

OPT in the formula is still the offline solution on the same sequence \(\sigma\), under the same rules and resource limits.

## 13. Limitations of the offline benchmark

### 13.1. Gap due to missing information

The competitive ratio measures the gap between online decisions and a solution that knows the future. It does not necessarily measure the absolute quality of the algorithm in terms of CPU time or memory.

An algorithm with a good competitive ratio can still be very slow if each decision requires heavy computation.

### 13.2. OPT can be too strong compared to reality

OPT has the advantage of knowing the entire sequence. That is appropriate when we want to measure the price of not knowing the future.

However, in some applications, partial forecast information is available. In such cases, benchmarks with predictions, distributional benchmarks, or models with side information may be needed instead of using only an all-knowing OPT.

### 13.3. Incorrect modeling leads to incorrect conclusions

If OPT is allowed to use more memory, ignore deadlines, or process a request that A is not allowed to process, the comparison result is unfair.

A pretty competitive ratio in a wrong model does not prove the algorithm is good in a real system.

### 13.4. Competitive ratio ignores the cost of computing OPT

Competitive analysis usually compares only the objective values of plans, without counting the time an analyst needs to find OPT.

If a benchmark is used in a real system, the cost of computing OPT must be reported separately. One should not implicitly treat finding the optimal solution as free if the goal is to compare deployment time.

## 14. Procedure for building an OPT benchmark

When analyzing an online algorithm, one can follow this procedure.

**Step 1: Define the input sequence.**

State what a request is, the arrival order, and how sequence length is bounded.

**Step 2: Define the state.**

Describe the cache, resources, waiting job set, or system state.

**Step 3: Define the online decisions.**

State what information the algorithm knows at decision time and which decisions are irrevocable.

**Step 4: Define the set of valid plans.**

Determine precisely the constraints that both A and OPT must obey.

**Step 5: Choose the objective function.**

State clearly whether minimizing cost, fault count, latency, or maximizing benefit.

**Step 6: Define OPT.**

Write the offline optimization problem on the same sequence and the same resource limits.

**Step 7: Choose the competitive form.**

Use pure ratio or add an additive constant if fixed startup costs make the pure ratio unsuitable.

**Step 8: Prove bounds.**

Analyze the ratio over all sequences or construct adversarial sequences to prove a lower bound.

**Step 9: Check edge cases.**

Handle empty sequences, OPT equal to 0, initial state, and cost-timing conventions.

**Step 10: Compare empirically.**

Compare against exact OPT, lower bounds, or near-optimal solvers and clearly state the guarantee level of the benchmark.

## 15. Common mistakes

- **Thinking OPT is a best online algorithm.** OPT knows the entire future of a specific sequence.
- **Comparing on two different sequences.** Numerator and denominator must use the same \(\sigma\).
- **Giving OPT extra resources.** A standard benchmark must use the same resource limits.
- **Allowing OPT to violate constraints.** Knowing the future does not mean being allowed to ignore validity rules.
- **Confusing OPT with a distributionally optimal policy.** One knows the specific sequence; the other optimizes expectation before knowing the sequence.
- **Testing only a few favorable sequences.** The competitive ratio is a guarantee over all valid sequences.
- **Ignoring the additive constant.** Fixed initialization costs can make a pure ratio undefined when OPT equals 0.
- **Treating a near-optimal solution as exact.** The approximation factor must be stated and conclusions adjusted.
- **Treating empirical results as a competitive proof.** Benchmarking on a dataset does not cover all sequences.
- **Ignoring the cost of computing OPT.** A benchmark can consume significant time or memory.
- **Failing to state the adversary model for randomized algorithms.** Guarantees may differ between oblivious and adaptive adversaries.
- **Confusing competitive ratio with running time.** The ratio measures objective quality, not CPU cost by itself.

## 16. Self-check exercises

### Exercise 1: Definition of OPT

An online algorithm and an offline solver both process sequence \(\sigma\). What is the core difference between them?

**Solution.** The online algorithm knows only the arrived prefix when making decisions. The offline solver knows the entire sequence \(\sigma\) before choosing a plan.

### Exercise 2: Checking a fair benchmark

An online cache has capacity 4 pages, while OPT is given 8 pages. Can that ratio be used as a standard competitive ratio?

**Solution.** No. The two plans do not have the same resource limits. A separate resource augmentation model can be studied, but it must be explicitly stated that OPT is given extra resources and not called a standard same-model comparison.

### Exercise 3: Competitive ratio

An algorithm has cost \(A(\sigma)=36\), while OPT has cost 24 on the same sequence. What is the cost ratio?

**Solution.**

\[
\frac{A(\sigma)}{OPT(\sigma)}
=
\frac{36}{24}=1.5.
\]

### Exercise 4: Additive constant

Why might the competitive definition need \(\beta\) in:

\[
A(\sigma)\le cOPT(\sigma)+\beta?
\]

**Solution.** The additive constant handles fixed startup costs or cases where OPT equals 0. It must be independent of the input sequence.

### Exercise 5: Ski rental

Daily rent is 8 units, purchase price is 80. How many days is the rental threshold before buying?

**Solution.**

\[
m=B/r=80/8=10\text{ days}.
\]

### Exercise 6: Long-term ski rental

With \(r=8\), \(B=80\), if equipment is needed for 25 days, what are the costs of the rent-10-days-then-buy strategy and of OPT?

**Solution.**

\[
A=10\cdot8+80=160,
\qquad
OPT=80.
\]

The ratio is 2.

### Exercise 7: Paging

In the standard paging model, by what rule does MIN choose a page to evict?

**Solution.** MIN evicts the page whose next use is furthest in the future; a page that is never used again can be regarded as having its next use at infinity.

### Exercise 8: Lower bound on OPT

A lower bound L satisfies \(L(\sigma)\le OPT(\sigma)\). If \(A(\sigma)\le 3L(\sigma)\) is proved, what do we deduce?

**Solution.**

\[
A(\sigma)\le3L(\sigma)\le3OPT(\sigma).
\]

Therefore A is 3-competitive in that model.

### Exercise 9: OPT and expectation

Does \(\mathbb{E}[OPT(\sigma)]\) necessarily equal the expected cost of the distributionally optimal online policy?

**Solution.** No. OPT knows each specific sequence in advance, whereas the online policy must decide without knowing the future. The two optimizations occur at two different information moments.

### Exercise 10: Near-optimal benchmark

An offline solver returns \(\widetilde{OPT}\) satisfying \(OPT\le\widetilde{OPT}\le1.2OPT\). If A has \(A\le2\widetilde{OPT}\), what is the bound relative to OPT?

**Solution.**

\[
A\le2\widetilde{OPT}
\le2.4OPT.
\]

Therefore A has a guarantee of at most 2.4 times OPT under the stated assumptions.

## 17. Conclusion

The optimal offline solver is a natural benchmark for online algorithms because it knows the entire request sequence before deciding. The value \(\mathrm{OPT}(\sigma)\) must be computed on the same sequence, same resource limits, same validity rules, and same objective function as the algorithm being evaluated.

In minimization problems, a competitive guarantee typically takes the form:

\[
A(\sigma)\le cOPT(\sigma)+\beta.
\]

The factor c measures the worst-case proportional gap; the additive constant \(\beta\) handles fixed costs and boundary cases. The ski rental problem shows that a simple online strategy can achieve a ratio of 2, while paging's MIN algorithm uses future information to minimize cache misses.

OPT may be only a mathematical benchmark and not necessarily efficiently computable. When an exact solution cannot be found, one can use a proved lower bound or a near-optimal solver with a clearly stated error factor. Finally, the competitive ratio must be distinguished from empirical performance: an algorithm with a good guarantee still needs to be measured for time, memory, and operational cost on real workloads.
