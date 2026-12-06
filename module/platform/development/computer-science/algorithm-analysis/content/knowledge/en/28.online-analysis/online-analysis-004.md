# Competitive ratio and additive constants in guarantee statements

## Competitive ratio and additive constants in guarantee statements

An online algorithm must make decisions as data arrives incrementally, while not yet knowing the entire future input. To evaluate decision quality, we compare the cost of the online algorithm with the cost of the optimal offline algorithm (offline optimum), which knows the entire request sequence in advance.

For a minimization problem, let \(\operatorname{ALG}(\sigma)\) be the cost of the online algorithm on request sequence \(\sigma\), and \(\operatorname{OPT}(\sigma)\) be the minimum cost an offline algorithm can achieve on that very sequence. A competitive guarantee has the form:

\[
\boxed{
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
}
\]

for all sequences \(\sigma\), where \(c\ge1\) is the competitive ratio and \(\beta\ge0\) is an additive constant, independent of the length or content of the input sequence.

The factor c indicates at most how many times the algorithm's cost grows compared to the optimum when the problem scale is large. The additive constant \(\beta\) allows the guarantee to still hold when there are startup costs, initial states, or certain small input cases that a pure ratio does not describe well. If \(\beta\) grows with the input length, it is no longer an additive constant in this guarantee.

For example, the statement:

\[
\operatorname{ALG}(\sigma)
\le 3\operatorname{OPT}(\sigma)+8
\]

states that on every request sequence, the online cost does not exceed three times the optimal cost plus eight fixed units. When \(\operatorname{OPT}\) is large, the eight units become less important; for small inputs, it can have a significant impact.

This lesson belongs to the **Online Analysis** chapter of the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. The competitive ratio adds an evaluation method based on request sequences and the information the algorithm is allowed to know at decision time.

After this lesson, learners can:

- Distinguish online and offline algorithms.
- Define the cost \(\operatorname{ALG}\) and the offline optimum \(\operatorname{OPT}\).
- Write competitive guarantees for minimization problems.
- Distinguish strict competitive ratio from guarantees with an additive constant.
- Explain the role of factor c and constant \(\beta\).
- Check whether \(\beta\) is truly independent of the input sequence.
- Analyze cases where \(\operatorname{OPT}=0\) or is very small.
- Interpret the asymptotic meaning of the competitive inequality.
- Write guarantees for maximization problems under a consistent convention.
- Use the ski rental example to compute the competitive ratio.
- Understand how an adversary chooses request sequences in worst-case analysis.
- Distinguish deterministic guarantees from expected guarantees of randomized algorithms.
- State a competitive theorem with complete quantifiers and assumptions.

## 1. Context of online analysis

In an offline problem, the algorithm receives the entire input before deciding. It can use information about future requests to choose the best strategy.

In an online problem, input appears over time. After receiving a request, the algorithm must process or decide immediately; that decision may be irrevocable. The algorithm does not know what the next request is.

Examples:

- An operating system must allocate resources when a new process arrives.
- A router must choose a transmission path when a packet appears.
- A cache must decide which page to evict when a new request occurs.
- A cloud service must decide whether to rent more machines when load increases.
- An equipment rental system must choose whether to keep renting or buy.
- A scheduler must choose the next job as jobs arrive incrementally.

In these situations, the algorithm cannot wait until it sees the entire future before acting. Decision quality must be evaluated under incomplete information.

### 1.1. Request sequence

Denote:

\[
\sigma=(r_1,r_2,\ldots,r_n)
\]

as a sequence of n requests. The algorithm receives \(r_1\), outputs an action, then receives \(r_2\), and continues in that manner.

The state after the i-th request can depend on:

- The initial state.
- The requests \(r_1,\ldots,r_i\) already seen.
- Previous decisions.
- Internal randomness if the algorithm uses randomization.

The algorithm must not directly use \(r_{i+1},\ldots,r_n\) when deciding at time i.

### 1.2. Optimal offline algorithm

\(\operatorname{OPT}(\sigma)\) is the smallest cost that a valid offline algorithm can achieve when knowing the entire sequence \(\sigma\) from the start.

OPT is a benchmark, not necessarily an algorithm deployable online. It can choose the first decision based on knowing the last requests.

For a fair comparison:

- ALG and OPT process the same request sequence.
- Both obey the same validity rules of the problem.
- Both count the same specified cost items.
- Both use the same assumptions on initial state, resources, and cost model.

If the two algorithms use different initial states or compute costs differently, the competitive ratio may lose its meaning.

### 1.3. Why not only measure average time?

An online algorithm may perform very well on common request sequences yet very poorly on an adversely arranged sequence. Competitive analysis usually examines the worst-case sequence to give a guarantee that does not depend on predictions about the future.

This evaluation method is useful when:

- There is no reliable probability distribution for requests.
- The system must have a guarantee in unfavorable situations.
- A wrong decision has high cost.
- One wants to compare algorithms without assuming average inputs.

## 2. ALG and OPT costs in minimization problems

First consider cost-minimization problems, such as total request-serving cost, number of data loads, or total resource rental time.

For a sequence \(\sigma\), define:

\[
\operatorname{ALG}(\sigma)
\]

as the total cost the online algorithm must pay, and:

\[
\operatorname{OPT}(\sigma)
\]

as the total cost of the optimal offline solution.

Both are functions of the same request sequence.

### 2.1. Ratio on a sequence

If \(\operatorname{OPT}(\sigma)>0\), the cost ratio on that sequence is:

\[
R(\sigma)=
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
\]

- \(R(\sigma)=1\): the online algorithm achieves cost equal to the optimum.
- \(R(\sigma)=2\): the online cost is double the optimum.
- \(R(\sigma)<1\): usually indicates that the cost model or action sets of the two sides were not defined consistently, since OPT is optimal within the same solution set.

This ratio varies with the input sequence. An easy sequence can yield a ratio near 1, whereas an unfavorable sequence can produce a large ratio.

### 2.2. Strict competitive ratio

The strict competitive ratio of a deterministic algorithm is usually defined as:

\[
\boxed{
c_{\mathrm{strict}}=
\sup_{\sigma:\operatorname{OPT}(\sigma)>0}
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
}
\]

It is the worst ratio over all valid input sequences with positive OPT.

If \(c_{\mathrm{strict}}\le c\), we have:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)
\]

for all sequences with positive OPT.

This is a purely multiplicative guarantee: there is no fixed additive term.

### 2.3. The issue when OPT equals 0

If \(\operatorname{OPT}(\sigma)=0\), the ratio ALG/OPT is undefined. Even when OPT is very small, a fixed startup cost can make the ratio very large.

For example, suppose:

\[
\operatorname{OPT}(\sigma)=1,\qquad
\operatorname{ALG}(\sigma)=6
\]

then the ratio equals 6. If the algorithm has an additional startup cost of 5 units and the input only induces an optimal cost of 1 unit, the startup part dominates the result.

The additive constant helps describe guarantees even on cases with small OPT, provided the excess cost is bounded by a constant independent of the input.

## 3. Competitive guarantees with an additive constant

An algorithm is called c-competitive with additive constant \(\beta\) for a minimization problem if:

\[
\boxed{
\forall\sigma,\quad
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
}
\]

where:

- \(c\ge1\) is the competitive factor.
- \(\beta\ge0\) is the additive constant.
- \(\beta\) does not depend on sequence length, request values, or input content.
- The inequality must hold for all valid sequences, including short sequences.

This phrasing is sometimes called an asymptotic competitive guarantee.

### 3.1. Meaning of factor c

c controls the portion of cost that grows with OPT. When OPT is large, the term \(c\operatorname{OPT}\) is the dominant component.

If two algorithms have guarantees:

\[
\operatorname{ALG}_A\le2\operatorname{OPT}+100
\]

and:

\[
\operatorname{ALG}_B\le3\operatorname{OPT}+1
\]

then algorithm A has a better multiplicative factor, but a larger additive term. For small inputs, B may have a tighter bound; for large inputs, A's factor of 2 is advantageous.

One cannot look at only one of the two constants to conclude which algorithm is always better.

### 3.2. Meaning of additive constant beta

\(\beta\) can absorb fixed costs such as:

- Data structure initialization.
- Loading initial state.
- Certain mandatory operations at session start.
- Connection setup cost.
- Discrepancies from a few initial requests.
- A fixed difference between the algorithm's cost accounting and the optimal bound.

These are examples of possible origins of \(\beta\), not an excuse to arbitrarily pick a sufficiently large number. In a proof, one must show that the portion of cost not bounded by \(c\operatorname{OPT}\) truly does not exceed a fixed constant.

### 3.3. Beta must be independent of the input sequence

A statement such as:

\[
\operatorname{ALG}(\sigma)
\le
2\operatorname{OPT}(\sigma)+n
\]

is not a guarantee with an additive constant if n is the sequence length. n varies with the input, so the additive part is not fixed.

Similarly, expressions \(\log n\), \(\sqrt n\), or \(n/100\) are not additive constants when n is the input size.

Conversely, a fixed number \(\beta=12\) may depend on the algorithm or pre-fixed system parameters, as long as it does not change with the sequence \(\sigma\).

### 3.4. The inequality must hold for all sequences

It is not enough to prove:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

only for long sequences or average sequences. A guarantee with beta must hold for all valid sequences, including the empty sequence if the model allows it, single-request sequences, and sequences with OPT equal to 0.

If the proof only holds from a length threshold \(n_0\) onward, we need to check the finitely many smaller cases and choose a beta large enough to cover them, provided the costs in those cases have a finite bound.

## 4. Strict competitive ratio and asymptotic competitive ratio

Two common phrasings differ in whether an additive constant is allowed.

### 4.1. Strict competitive ratio

A strict guarantee has the form:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)
\]

for all sequences \(\sigma\) in the considered domain. It has no additive term to absorb fixed costs.

An algorithm may fail to achieve a good strict bound because of a small initialization term, even though for long sequences that term is negligible.

### 4.2. Asymptotic competitive ratio

An asymptotic guarantee allows:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

with a finite and fixed \(\beta\). The factor c is called the asymptotic competitive ratio.

The asymptotic competitive ratio is the infimum of values c such that there exists a finite beta satisfying the inequality above for all sequences; this infimum does not necessarily have to be attained by a specific c.

### 4.3. Relationship between the two guarantees

If an algorithm satisfies a strict guarantee with factor c, it also satisfies the additive-constant guarantee with the same c and \(\beta=0\).

The converse does not always hold: an algorithm may need a positive beta to handle small cases or initialization costs.

Therefore, the set of algorithms satisfying a strict guarantee with a given c is usually a subset of those satisfying a guarantee with non-negative beta and the same c.

### 4.4. Perspective via the ratio as OPT grows

From:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

with \(\operatorname{OPT}(\sigma)>0\), divide both sides by OPT:

\[
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
\le
c+\frac{\beta}{\operatorname{OPT}(\sigma)}
\]

If OPT grows without bound, the term:

\[
\frac{\beta}{\operatorname{OPT}(\sigma)}
\to0
\]

Thus, the ratio approaches the bound c when the optimal cost is large. This is the intuition behind the word "asymptotic".

However, if OPT is always small or equal to 0, beta cannot be dropped. The underlying guarantee remains the inequality with beta, not the pure ratio.

## 5. Example of interpreting a guarantee with an additive constant

Suppose an online system has request-serving costs and a fixed startup fee. We prove:

\[
\operatorname{ALG}(\sigma)
\le2\operatorname{OPT}(\sigma)+7
\]

for all request sequences.

### 5.1. Sequences with large OPT

If \(\operatorname{OPT}(\sigma)=1000\), then:

\[
\operatorname{ALG}(\sigma)\le2007
\]

The ratio is bounded by:

\[
2007/1000=2.007
\]

The additive term 7 only increases the ratio by 0.007.

If OPT equals 1,000,000:

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
\le2+\frac7{1,000,000}
\]

The ratio is much closer to 2.

### 5.2. Sequences with small OPT

If \(\operatorname{OPT}(\sigma)=2\), the guarantee only gives:

\[
\operatorname{ALG}(\sigma)\le11
\]

The ratio upper bound is 5.5. One cannot say that the cost on this small sequence is only double OPT.

This is not a contradiction. The guarantee is controlling the cost component that scales with OPT by a factor of 2, while allowing up to 7 units of fixed cost.

### 5.3. Sequences with OPT equal to 0

If \(\operatorname{OPT}(\sigma)=0\), we have:

\[
\operatorname{ALG}(\sigma)\le7
\]

The inequality still makes sense, whereas the ratio ALG/OPT is undefined.

This example illustrates why an additive constant is useful when the input domain can contain sequences whose optimal cost is very small.

## 6. Classic example: the ski rental problem

The ski rental problem illustrates how to compute a competitive ratio for an online algorithm.

A person needs to use equipment for an unknown number of days:

- Renting equipment costs 1 unit per day.
- Buying equipment costs B units once.
- Once bought, subsequent days require no rent.
- The user does not know the last day of the usage season in advance.

We assume B is a positive integer and the user needs the equipment continuously from day 1 to day T.

### 6.1. Online algorithm

A simple strategy:

1. Rent equipment for the first B days.
2. If still needed on day B+1, buy the equipment on that day.
3. Use the purchased equipment for the remaining days.

The algorithm does not need to know T in advance. It only observes whether there is a usage request on the next day.

### 6.2. Optimal offline cost

The offline algorithm knows T in advance, so it can choose between renting the entire season and buying right from the start:

\[
\boxed{
\operatorname{OPT}(T)=\min(T,B)
}
\]

- If T≤B, renting for T days has cost T.
- If T>B, buying immediately has cost B.

### 6.3. Online algorithm cost

There are two cases.

If \(T\le B\), the algorithm only rents:

\[
\operatorname{ALG}(T)=T
\]

If \(T>B\), the algorithm rents for B days and then buys:

\[
\operatorname{ALG}(T)=B+B=2B
\]

Therefore:

\[
\operatorname{ALG}(T)=
\begin{cases}
T,&T\le B\\
2B,&T>B
\end{cases}
\]

### 6.4. Proof of the competitive ratio

If T≤B:

\[
\operatorname{ALG}(T)=T=\operatorname{OPT}(T)
\]

If T>B:

\[
\operatorname{ALG}(T)=2B
=2\operatorname{OPT}(T)
\]

Therefore, for all T:

\[
\boxed{
\operatorname{ALG}(T)\le2\operatorname{OPT}(T)
}
\]

The algorithm achieves a strict 2-competitive guarantee in this model; no additive constant is needed.

### 6.5. Numerical example

Suppose B=10:

| Number of days T | Online cost | Optimal cost | Ratio |
|---:|---:|---:|---:|
| 3 | 3 | 3 | 1 |
| 8 | 8 | 8 | 1 |
| 10 | 10 | 10 | 1 |
| 11 | 20 | 10 | 2 |
| 15 | 20 | 10 | 2 |
| 100 | 20 | 10 | 2 |

For short seasons, the online algorithm can achieve optimality. When the season lasts longer than B days, it costs at most twice OPT's immediate purchase cost.

### 6.6. Role of future information

OPT buys right from the start because it knows for sure the usage season is longer than B days. The online algorithm lacks that information. If it buys immediately and the season ends after one day, it pays B while OPT pays only 1. If it keeps renting too long, total rent can exceed the purchase price.

The competitive ratio quantifies the price paid for not knowing the future.

## 7. Adversaries in competitive analysis

One way to prove worst-case bounds is to view the request sequence as chosen by an adversary. The adversary seeks a sequence making the online algorithm expensive compared to OPT.

### 7.1. An adversary knows a deterministic algorithm

For a deterministic algorithm, the algorithm's action is determined by the seen request prefix. When proving a lower bound, we can construct a request sequence based on the algorithm's decision rule.

The goal is to show that for every algorithm in the considered class, there exists at least one sequence making the ratio no smaller than a certain threshold.

### 7.2. The adversary is not OPT

The adversary is a tool for constructing unfavorable inputs, while OPT is the best solution knowing the entire generated sequence.

The two roles should not be confused:

- The adversary chooses or constructs the request sequence.
- The online algorithm reacts step by step.
- OPT is computed after the complete sequence has been determined.

### 7.3. Proving upper and lower bounds

To prove an algorithm has factor c:

- Upper bound: prove the inequality \(\operatorname{ALG}\le c\operatorname{OPT}+\beta\) for all sequences.
- Lower bound: prove no algorithm in the model can achieve a factor smaller than a certain value, according to the adversary definition and class of algorithms considered.

If the upper bound and lower bound match, the optimal competitive factor in that model is determined.

### 7.4. Role of initial state

The adversary and OPT must use the same initial state. If the online algorithm starts with an empty cache while OPT starts with a full cache, the comparison is unfair unless the model explicitly permits it.

The initial state can create a fixed cost. If this difference is bounded independently of the input sequence, it can appear in beta.

## 8. Maximization problems

Not every online problem minimizes cost. Some problems maximize profit, number of served requests, or obtained value.

Let:

- \(\operatorname{ALG}(\sigma)\): profit or value achieved by the online algorithm.
- \(\operatorname{OPT}(\sigma)\): optimal offline profit.

Since larger values are better, the inequality direction flips.

A common convention is to require:

\[
\boxed{
\operatorname{ALG}(\sigma)
\ge
\frac{\operatorname{OPT}(\sigma)}{c}-\beta
}
\]

with c≥1 and beta≥0.

This states that the online value is at least a \(1/c\) fraction of the optimum, minus a fixed amount.

It can be written equivalently as:

\[
\operatorname{OPT}(\sigma)
\le c\operatorname{ALG}(\sigma)+c\beta
\]

If another convention is used, such as \(\operatorname{OPT}\le c\operatorname{ALG}+\beta'\), it must be made clear that beta' is the additive constant under that convention. One should not change the formula while keeping the exact numerical meaning of beta unchanged.

### 8.1. Example

Suppose a maximization algorithm satisfies:

\[
\operatorname{ALG}(\sigma)
\ge
\frac{\operatorname{OPT}(\sigma)}{2}-5
\]

If OPT=100, the algorithm guarantees achieving at least 45 units of value. If OPT=1, the lower bound is -4, providing no useful value guarantee yet the inequality can still hold.

The additive constant again adjusts the behavior on small cases.

### 8.2. Choosing the right inequality direction

| Objective | Guarantee with additive constant |
|---|---|
| Minimize cost | \(\operatorname{ALG}\le c\operatorname{OPT}+\beta\) |
| Maximize profit | \(\operatorname{ALG}\ge \operatorname{OPT}/c-\beta\) |

Always clearly identify which quantity is better when smaller and which is better when larger before writing a guarantee.

## 9. Additive constants and asymptotic analysis

An additive constant plays a role similar to a constant term in many asymptotic analyses: it does not grow with input size. However, in a competitive guarantee, it appears in an inequality that must hold for all sequences, rather than merely describing the growth rate of a function.

### 9.1. From an all-sequence bound to a ratio bound when OPT is large

If:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

then for positive OPT:

\[
\frac{\operatorname{ALG}(\sigma)}
{\operatorname{OPT}(\sigma)}
\le
c+\frac{\beta}{\operatorname{OPT}(\sigma)}
\]

For sequences where OPT approaches infinity, the term beta/OPT approaches 0. Hence, the ratio is asymptotically bounded by c.

### 9.2. Beta cannot be dropped on small inputs

Suppose:

\[
\operatorname{ALG}(\sigma)\le2\operatorname{OPT}(\sigma)+10
\]

When OPT=1, the upper bound is 12. One cannot deduce ALG≤2.

Dropping beta makes the statement stronger and potentially false. When stating a theorem, the additive term must be kept if the proof requires it.

### 9.3. Beta can depend on fixed parameters

Suppose an algorithm runs with a fixed cache capacity M. An initialization cost depending on M but not on the request sequence can be absorbed into beta:

\[
\beta=\beta(M)
\]

When analyzing as a function of M, it must be stated clearly whether beta depends on M. If a theorem requires a uniform beta for all M, one cannot silently use a function that grows with M.

The key is to identify which variables are treated as inputs and which are fixed in the model.

## 10. How to prove a guarantee with an additive constant

A proof can often split the cost into two parts:

\[
\operatorname{ALG}(\sigma)
=
C_{\mathrm{main}}(\sigma)+C_{\mathrm{extra}}(\sigma)
\]

We prove:

\[
C_{\mathrm{main}}(\sigma)
\le c\operatorname{OPT}(\sigma)
\]

and:

\[
C_{\mathrm{extra}}(\sigma)\le\beta
\]

where beta is a constant independent of the sequence. Adding the two inequalities gives:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

This is a common proof pattern, though not the only one. Potential functions, event matching, or induction on request prefixes can be used.

### 10.1. Separating startup costs

If an algorithm has a startup cost K and the post-startup service part is bounded by cOPT:

\[
\operatorname{ALG}(\sigma)
=K+C(\sigma)
\]

with:

\[
C(\sigma)\le c\operatorname{OPT}(\sigma)
\]

then:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+K
\]

One can choose \(\beta=K\).

If the actual startup cost depends on sequence length, this reasoning cannot be used to call it a constant.

### 10.2. Using a threshold for short sequences

Sometimes a multiplicative inequality is proved for all sequences of length at least n0:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)
\quad\text{when }|\sigma|\ge n_0
\]

To obtain a guarantee for all sequences, shorter sequences must be handled. If there are finitely many configurations or the cost of short cases is bounded by a fixed number, a sufficiently large beta can be chosen to cover them.

One must not assume beta exists if requests can have unbounded values causing the cost of short sequences to also be unbounded.

### 10.3. Proving beta is finite

A clear presentation:

1. Identify the portion of cost compared against OPT.
2. Prove that portion does not exceed cOPT.
3. List the remaining terms.
4. Prove the sum of remaining terms is bounded by beta.
5. Show that beta does not depend on n or sequence \(\sigma\).
6. Check edge cases and the initial state.

If steps 4 and 5 are not proved, the statement with an additive constant has not been established.

## 11. Randomized algorithms and expected competitive ratio

An online algorithm can use randomness to avoid the worst-case behavior of deterministic algorithms. In that case, the cost ALG is a random variable.

A common guarantee for minimization problems is:

\[
\boxed{
\mathbb{E}[\operatorname{ALG}(\sigma)]
\le c\operatorname{OPT}(\sigma)+\beta
}
\]

for every fixed sequence \(\sigma\), where the expectation is taken over the algorithm's internal randomness.

### 11.1. Expectation is not a guarantee for every run

The expected inequality bounds the average cost across many randomized runs. It does not say that every individual run has cost below cOPT+beta.

A single run may cost much more, as long as the cost distribution still satisfies the expected guarantee.

### 11.2. Oblivious and adaptive adversaries

In randomized algorithm analysis, it must be stated what the adversary is allowed to know.

- **Oblivious adversary:** chooses the entire sequence before seeing the algorithm's random outcomes.
- **Adaptive adversary:** can choose the next request based on part of the observed behavior, depending on the model.

These definitions can yield different competitive factors. A theorem proved only against an oblivious adversary does not automatically apply to an adaptive adversary.

### 11.3. Order of taking expectation and supremum

The following two quantities are not in general equal:

\[
\sup_\sigma \mathbb{E}[\operatorname{ALG}(\sigma)]
\]

and:

\[
\mathbb{E}\left[\sup_\sigma
\operatorname{ALG}(\sigma)\right]
\]

When stating a guarantee, it must be stated clearly whether the sequence is chosen before or after knowing the randomness. This is part of the model, not an omissible detail.

### 11.4. Additive constant in expected guarantees

Beta must still be a constant independent of the input sequence:

\[
\mathbb{E}[\operatorname{ALG}(\sigma)]
\le c\operatorname{OPT}(\sigma)+\beta
\]

Expectation only changes how ALG is measured; it does not turn an additive term growing with n into a constant.

## 12. Common mistakes when stating competitive ratios

1. **Not defining ALG and OPT.** It must be stated clearly whether they measure cost or profit.
2. **Comparing on two different sequences.** ALG and OPT must be evaluated on the same request sequence.
3. **Forgetting offline information.** OPT knows the entire sequence; the online algorithm only sees the prefix.
4. **Using the wrong inequality direction.** Minimization puts ALG on the smaller side; maximization needs its own convention.
5. **Calling beta a constant when it depends on n.** A term of n, log n, or \(\sqrt n\) is not an additive constant.
6. **Proving only for long sequences.** Shorter cases must be handled if the theorem says all sequences.
7. **Ignoring OPT equal to 0.** The pure ratio is undefined in this case.
8. **Confusing strict bounds with asymptotic bounds.** Asymptotic bounds may need a positive beta.
9. **Saying beta is unimportant in all cases.** When OPT is small, beta can dominate the entire bound.
10. **Choosing beta after knowing the sequence.** Beta must be a fixed constant for the entire class of sequences.
11. **Forgetting the initial state.** ALG and OPT must be compared under the same conditions.
12. **Not stating the adversary type for randomized algorithms.** Guarantees against an oblivious adversary may differ from an adaptive adversary.
13. **Confusing expectation with a per-run guarantee.** An expected guarantee does not bound every individual outcome.
14. **Equating competitive ratio with offline approximation ratio.** Competitive analysis considers online information restrictions and request sequences.
15. **Giving only examples without proving for all sequences.** A few illustrative cases do not establish a worst-case bound.
16. **Not stating cost assumptions.** Cost units, initial state, and validity rules must be clearly recorded.

## 13. Procedure for writing a competitive theorem

When writing a guarantee for an online algorithm, one can use the following order:

1. **State the problem.** Identify whether the objective is minimization or maximization.
2. **Define the input sequence.** State the order in which requests arrive.
3. **Define online information.** State what prefix the algorithm knows at decision time.
4. **Define ALG.** Specify precisely which cost or profit items are counted.
5. **Define OPT.** State the optimal offline solution on the same sequence.
6. **State the initial state.** Ensure both sides start under the same conditions.
7. **Choose the guarantee type.** Strict or asymptotic; determine whether beta is present.
8. **State the quantifier.** The inequality must hold for all valid sequences.
9. **Define c and beta.** State clearly which fixed parameters the constants depend on.
10. **Prove the upper bound.** Analyze the cost of the online algorithm.
11. **Check boundary sequences.** Examine empty, short, small-OPT, or zero-OPT sequences if allowed.
12. **State adversary and lower bound if needed.** Specify adversary type and algorithm class.
13. **If randomized, state expectation.** Note whether the adversary is oblivious or adaptive.
14. **Interpret the meaning.** Explain what c says when OPT is large and how beta affects when OPT is small.

### 13.1. Statement template for minimization problems

> For every valid request sequence \(\sigma\), online algorithm A has cost satisfying
>
> \[
> \operatorname{ALG}_A(\sigma)
> \le c\operatorname{OPT}(\sigma)+\beta,
> \]
>
> where c≥1 and beta≥0 are constants independent of \(\sigma\). Therefore, A is c-asymptotically competitive.

If the algorithm is deterministic and beta=0, a strict competitive guarantee can be stated.

### 13.2. Statement template for randomized algorithms

> For every sequence \(\sigma\) chosen in advance by an oblivious adversary, the expected cost of randomized algorithm A satisfies
>
> \[
> \mathbb{E}[\operatorname{ALG}_A(\sigma)]
> \le c\operatorname{OPT}(\sigma)+\beta.
> \]

It must be stated clearly that the expectation is taken over A's random choices and beta is independent of the sequence.

## 14. Self-check exercises

### Exercise 1: Identifying ALG and OPT

An online algorithm processes requests in arrival order. On what data are ALG and OPT computed?

**Answer:**

Both are computed on the same request sequence \(\sigma\). ALG obeys online information; OPT is the optimal offline solution knowing the entire sequence.

### Exercise 2: Interpreting a guarantee

Explain:

\[
\operatorname{ALG}(\sigma)
\le3\operatorname{OPT}(\sigma)+4
\]

**Answer:**

For all valid sequences, the online cost does not exceed three times the optimal cost plus four fixed units. The number 4 does not depend on sequence length or content.

### Exercise 3: Is beta a constant?

Does the inequality:

\[
\operatorname{ALG}(\sigma)
\le2\operatorname{OPT}(\sigma)+|\sigma|
\]

have an additive constant?

**Answer:**

No. \(|\sigma|\) is the sequence length and changes with the input.

### Exercise 4: Ratio on one sequence

If ALG=18 and OPT=6, what is the cost ratio on that sequence?

**Answer:**

\[
18/6=3
\]

The ratio on this sequence equals 3; it does not by itself prove the algorithm's worst-case competitive ratio equals 3.

### Exercise 5: Strict or asymptotic?

An algorithm is only proved to satisfy:

\[
\operatorname{ALG}\le2\operatorname{OPT}+5
\]

What type of guarantee is this?

**Answer:**

An asymptotic competitive guarantee with factor 2 and additive constant 5. One cannot drop 5 to call it a strict guarantee without proving the stronger inequality.

### Exercise 6: OPT equals 0

Why cannot the ratio ALG/OPT be used when OPT=0?

**Answer:**

Division by 0 is undefined. The inequality with an additive constant can still be stated and requires ALG≤beta on that sequence.

### Exercise 7: Effect of beta

Given ALG≤2OPT+10. If OPT=1000, what is the ratio bound?

**Answer:**

\[
\frac{\operatorname{ALG}}{\operatorname{OPT}}
\le2+\frac{10}{1000}=2.01
\]

### Exercise 8: Small input

With the same guarantee ALG≤2OPT+10 and OPT=2, what is the upper bound on ALG?

**Answer:**

\[
\operatorname{ALG}\le2\cdot2+10=14
\]

The additive term dominates the result.

### Exercise 9: Ski rental

Purchase price B=12, daily rental price is 1. The algorithm rents for the first 12 days and buys if needed the next day. If the season lasts 20 days, what is the online cost?

**Answer:**

Renting 12 days costs 12; buying costs 12. The total is 24.

### Exercise 10: OPT in ski rental

With B=12 and a season lasting T=20 days, what is the optimal offline cost?

**Answer:**

\[
\operatorname{OPT}=\min(20,12)=12
\]

OPT buys right from the start.

### Exercise 11: Ski rental ratio

Using the results of the previous two exercises, what is the cost ratio?

**Answer:**

\[
24/12=2
\]

### Exercise 12: Short season sequence

With B=12 and T=5, what is the cost of the algorithm that rents for the first 12 days? What is OPT?

**Answer:**

Both rent for 5 days, so ALG=OPT=5 and the ratio equals 1.

### Exercise 13: Maximization problem

Write the guarantee with an additive constant under the convention \(\operatorname{ALG}\ge\operatorname{OPT}/c-\beta\).

**Answer:**

\[
\operatorname{ALG}(\sigma)
\ge
\frac{\operatorname{OPT}(\sigma)}c-\beta
\]

with c≥1, beta≥0, and the inequality holding for all valid sequences.

### Exercise 14: Adversary and OPT

Do the adversary and OPT have the same role?

**Answer:**

No. The adversary constructs an unfavorable sequence; OPT is the best offline solution on that complete sequence.

### Exercise 15: Expected guarantee

For a randomized algorithm, what does the expression \(\mathbb{E}[\operatorname{ALG}]\le c\operatorname{OPT}+\beta\) say?

**Answer:**

The expected cost of the algorithm, taken over internal randomness, is bounded by c times OPT plus beta for each fixed sequence under the stated adversary model. It does not guarantee that every individual run achieves the bound.

### Exercise 16: Checking quantifiers

Is a proof considering only sequences of length at least 100 sufficient to conclude a guarantee for all sequences?

**Answer:**

Not sufficient. Shorter sequences must be checked and a finite, fixed beta covering those cases must be proved to exist.

## 15. Conclusion on competitive ratio and additive constants in guarantee statements

Competitive analysis evaluates an online algorithm by comparing its cost with the optimal offline solution on the same request sequence. For minimization problems, a guarantee with an additive constant has the form:

\[
\operatorname{ALG}(\sigma)
\le c\operatorname{OPT}(\sigma)+\beta
\]

The factor c controls the cost component scaling with OPT; beta absorbs fixed remainders and must be independent of sequence length as well as content. When OPT is large, beta/OPT approaches 0; when OPT is small or equal to 0, beta still needs to be retained in the statement.

Strict guarantees have no beta, whereas asymptotic guarantees allow a finite additive constant. For maximization problems, the inequality direction must be flipped according to the stated convention. For randomized algorithms, expectation and adversary type must be clearly recorded.

The ski rental example shows how to compute ALG, OPT, and prove a ratio of 2 over all usage durations. When writing a competitive theorem, specify the information model, initial state, cost function, universal quantifier over all sequences, and independence of the constants. A clear statement must indicate precisely what the algorithm is guaranteed and under what conditions.
