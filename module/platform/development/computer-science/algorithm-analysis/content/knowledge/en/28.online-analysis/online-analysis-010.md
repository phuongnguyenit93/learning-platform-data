# Distinguishing competitive ratios from offline approximation guarantees

Competitive ratio and approximation guarantee both compare the quality of an algorithm's solution with the optimal solution. However, the two concepts answer two different questions because they place the algorithm in two different information models.

In an online problem, the algorithm must make decisions as data arrives incrementally and the entire future is not yet known. It may have to commit to a hard-to-reverse decision before knowing subsequent requests. The competitive ratio measures the maximum loss due to lacking future information by comparing the cost of the online algorithm with the optimal offline solution knowing the entire request sequence in advance.

In an offline problem, the algorithm is provided the complete representation of an instance before choosing a solution. If the problem is so hard that no polynomial-time algorithm is known to find the optimum in all cases, an approximation algorithm can be used. The approximation guarantee measures the quality of the solution produced by a polynomial-time algorithm compared to the optimum of that exact instance.

The two ratios have similar mathematical forms, yet cannot replace one another. The competitive ratio evaluates the price of having to decide without seeing the future; the approximation guarantee evaluates the price of accepting a near-optimal solution so it can be computed within allowed resources. When reading a result, one must determine what the algorithm knows, how the adversary is allowed to choose inputs, what quantity is optimized, and whether the guarantee applies per instance or per request sequence.

In the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module, we analyze correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; we also consider lower bounds, complexity, parallel algorithms, I/O cost, and empirical measurement. This lesson belongs to the **Online Analysis** chapter and focuses on distinguishing competitive ratios from approximation guarantees for offline problems.

After this lesson, you can:

- Describe the informational difference between online and offline algorithms.
- Define the competitive ratio for minimization and maximization problems.
- Explain the roles of the adversary, request sequence, and optimal offline solution.
- Distinguish per-instance approximation guarantees from competitive ratios over input sequences.
- Compute the competitive ratio of the rent-or-buy strategy in the ski rental problem.
- Prove the 2-approximation algorithm for the Vertex Cover problem.
- Read guarantees with additive constants, expected guarantees, and probabilistic guarantees.
- Distinguish an algorithm's upper bound from a problem's lower bound.
- Understand when PTAS and FPTAS are appropriate.
- Evaluate an algorithmic claim by checking the model, assumptions, and quantifiers in the definition.

## 1. Two information models

### 1.1. Online problems

An online problem receives input as a sequence of requests:

\[
\sigma=(r_1,r_2,\ldots,r_n)
\]

Upon receiving request \(r_i\), the algorithm must decide based on what it has seen:

\[
r_1,r_2,\ldots,r_i
\]

It does not yet know requests \(r_{i+1},\ldots,r_n\). Some decisions may be irrevocable or reversible only at a cost.

Examples:
- Renting or buying equipment when unsure how long it will be needed.
- Choosing which page leaves the cache without knowing which page will be accessed next.
- Accepting or rejecting a reservation request without knowing future requests.
- Assigning a new task to a server without knowing the incoming load.

An online algorithm can be evaluated over all valid request sequences, including sequences chosen to expose weaknesses in the strategy.

### 1.2. Offline problems

An offline problem receives the entire instance \(x\) before computing a solution. The algorithm can inspect all components of x before choosing actions or structuring the result.

Examples:
- Receiving the entire graph and then finding a vertex cover.
- Receiving the entire list of jobs and then scheduling.
- Receiving the entire set of items and then choosing a subset satisfying constraints.
- Receiving the entire data and then sorting.

Offline does not mean the problem is easy. A problem can know the entire input yet still be NP-hard, making finding the optimal solution in polynomial time unknown. In that case, an approximation algorithm can produce a good solution with feasible computation time.

### 1.3. Model comparison table

| Aspect | Online | Offline |
|---|---|---|
| Input information | Arrives incrementally over time | Entire instance available |
| Decision timing | Before seeing the future | After being able to inspect all data |
| Past decisions | May be irrevocable | Can use global information to plan |
| Comparison target | Usually OPT knowing the entire sequence | OPT of the same instance |
| Common guarantee | Competitive ratio | Approximation ratio |
| Main difficulty | Lack of future information | Cost of computing optimal solution |

An offline algorithm can use the optimal solution as a benchmark even though it itself cannot compute OPT. An online algorithm is also commonly compared against offline OPT as an ideal reference benchmark.

## 2. Optimal solution used as a benchmark

To define a ratio, the comparison target must be clearly specified.

### 2.1. OPT for an instance

For an offline instance x, let:

\[
OPT(x)
\]

be the objective value of the optimal solution for x.

For minimization problems, OPT(x) is the smallest cost. For maximization problems, OPT(x) is the largest value.

### 2.2. OPT for a request sequence

In an online problem, let:

\[
OPT(\sigma)
\]

be the cost of the optimal strategy if the entire sequence \(\sigma\) were known in advance, while still obeying the problem's validity rules.

OPT can be computed by a specialized offline algorithm or exist merely as a mathematical benchmark. The online algorithm must not use OPT's future information when making decisions; OPT is only used for evaluation after the sequence ends.

### 2.3. Same sequence, two ways of deciding

Suppose a store must decide whether to hold inventory or order more stock as demand arrives day by day. An online strategy sees only demand up to the present. An offline strategy knowing the entire month's demand in advance can place orders at better times.

When comparing, both are evaluated on the same demand sequence. The difference is the information available at decision time.

### 2.4. Do not compare across two different instances

A competitive guarantee must compare the algorithm's cost and OPT on the same sequence \(\sigma\). An approximation guarantee must compare the algorithm's value and OPT on the same instance x.

Taking the algorithm's cost on one sequence and OPT of another sequence causes the ratio to no longer describe the algorithm's quality on the examined input.

## 3. Competitive ratio for minimization problems

Consider an online algorithm A for a cost-minimization problem. For request sequence \(\sigma\), A's cost is:

\[
Cost_A(\sigma)
\]

The competitive ratio of A is the smallest constant c such that, for all valid sequences \(\sigma\):

\[
Cost_A(\sigma)\leq c\cdot OPT(\sigma)
\]

In many general definitions, an additive constant \(\beta\) is additionally allowed:

\[
\boxed{
Cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
}
\]

for all \(\sigma\).

The constant \(\beta\) can absorb initialization costs or small-OPT cases. When \(\beta=0\), we have a pure ratio guarantee.

### 3.1. Important quantifier

The phrase "A is c-competitive" means there exists a constant c and possibly \(\beta\), such that the inequality holds for all valid input sequences.

This is a worst-case guarantee. Proving on a few sample sequences or on average data is insufficient.

### 3.2. Per-sequence ratio and worst-case ratio

For a specific sequence, one can compute:

\[
R_A(\sigma)=
\frac{Cost_A(\sigma)}{OPT(\sigma)}
\]

if OPT is positive. The worst-case competitive ratio is the upper bound of this ratio over all valid sequences, under the definition being used.

An easy sequence may give \(R_A(\sigma)=1\), yet that does not prove the algorithm is 1-competitive. Unfavorable sequences must also be considered.

### 3.3. The case where OPT equals 0

If OPT(\(\sigma\)) = 0 while A has positive cost, the pure ratio may not be finite. A definition using an additive constant:

\[
Cost_A(\sigma)\leq cOPT(\sigma)+\beta
\]

can handle this case if \(\beta\) is appropriate. When reporting results, state clearly the convention regarding OPT equal to 0 and startup costs.

### 3.4. Maximization problems

For benefit-maximization problems, a common convention is:

\[
ALG_A(\sigma)\geq \frac{OPT(\sigma)}{c}
\]

for all sequences \(\sigma\), where c ≥ 1.

Equivalently, when ALG is positive:

\[
\frac{OPT(\sigma)}{ALG_A(\sigma)}\leq c
\]

Some sources use the reciprocal convention or a different definition depending on the problem. Therefore, read the inequality clearly rather than looking only at the name "competitive ratio".

## 4. Adversaries in online analysis

The adversary models how request sequences are chosen to test the algorithm.

### 4.1. Adversary knows the algorithm

In worst-case analysis, the adversary can choose a valid sequence disadvantageous to the known algorithm. This is not random guessing; it is a way to express that the guarantee must hold for all sequences.

For a deterministic algorithm, the adversary can construct a sequence exposing the algorithm's prior decisions.

### 4.2. Oblivious adversary

An oblivious adversary chooses the entire input sequence before seeing the outcomes of the randomized algorithm's coin flips. The sequence does not depend on specific random outcomes.

This is the model commonly used when analyzing randomized online algorithms.

### 4.3. Adaptive adversary

An adaptive adversary can choose the next request based on what has been observed, potentially including the algorithm's behavior or state.

This model is stronger and can make guarantees for randomized algorithms harder to achieve. It must be stated what the adversary is allowed to observe: public actions, internal state, or random outcomes.

### 4.4. Do not omit the adversary model

A claim such as "the algorithm achieves competitive ratio 2" is incomplete without knowing:
- Deterministic or randomized algorithm.
- Oblivious or adaptive adversary.
- Worst-case or expected guarantee.
- Whether an additive constant is present.
- Whether inputs are restricted by any assumptions.

A result holding in a weaker adversary model does not automatically hold in a stronger adversary model.

## 5. Randomized online algorithms

An online algorithm can use randomness to avoid certain fixed disadvantageous sequences.

### 5.1. Expected guarantee

With a randomized algorithm A and an oblivious adversary, an expected guarantee for a minimization problem may take the form:

\[
\mathbb{E}[Cost_A(\sigma)]
\leq c\cdot OPT(\sigma)+\beta
\]

for all sequences \(\sigma\) chosen independently of A's random outcomes.

Expectation is taken over the algorithm's random choices. This guarantee does not mean every run achieves ratio c.

### 5.2. High-probability guarantee

A stronger result may state:

\[
\Pr\left[
Cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
\right]\geq 1-\delta
\]

with error parameter \(\delta\). It must be specified which randomness the probability is computed over and whether the guarantee applies per sequence or simultaneously to a set of sequences.

### 5.3. Expectation is not per-run worst-case

If the average cost over randomness is small, there may still exist some random outcomes making the algorithm pay a large cost. One must not turn an expected guarantee into a certain guarantee.

### 5.4. Adversary and randomness analysis

With an oblivious adversary, we typically:
1. Fix sequence \(\sigma\).
2. Take the expectation of A's cost over random choices.
3. Compare with OPT(\(\sigma\)).
4. Prove the inequality for all fixed sequences.

This quantifier order matters. If the adversary can observe randomness and adjust the sequence, the analysis problem changes.

## 6. Online example: ski rental

Ski rental is a classic example of how lacking future information creates a competitive ratio.

### 6.1. Model

A person needs to use ski equipment for T days, without knowing T in advance.

- Renting each day costs 1 unit.
- Buying the equipment costs B units once.
- Once bought, no rent is needed on subsequent days.
- The user must decide to rent or buy before knowing the total number of usage days.

This is a cost-minimization problem.

### 6.2. Offline OPT

If T is known in advance:
- If T ≤ B, renting T days costs T.
- If T > B, buying immediately costs B.

Therefore:

\[
\boxed{OPT(T)=\min(T,B)}
\]

OPT knows the usage duration in advance, whereas the online strategy does not.

### 6.3. Threshold strategy

A simple deterministic strategy is:
- Rent for the first B days if still needed.
- If needed further after that threshold, buy the equipment the next day.

If the season ends before or right at the purchase threshold, the cost is T. If the season extends past the threshold, rental cost approximately B plus purchase cost B totals no more than 2B under the purchase-timing convention.

Hence:

\[
Cost_A(T)\leq 2\min(T,B)
\]

and:

\[
\boxed{Cost_A(T)\leq 2OPT(T)}
\]

This strategy is 2-competitive under the stated model.

### 6.4. Two cases

**Case 1: T ≤ B**

The algorithm only rents:

\[
Cost_A(T)=T=OPT(T)
\]

Ratio equals 1.

**Case 2: T > B**

The algorithm rents up to the threshold and then buys:

\[
Cost_A(T)\leq 2B
\]

While:

\[
OPT(T)=B
\]

so:

\[
\frac{Cost_A(T)}{OPT(T)}\leq2
\]

### 6.5. Meaning

The algorithm cannot always achieve OPT because it does not know T. If it buys too early, the season may end right afterward and buying is wasteful. If it rents too long, total rent can exceed the purchase price.

Threshold B balances the two risks. The competitive ratio measures the maximum cost of that missing information.

### 6.6. Lower-bound intuition

No deterministic strategy can know the exact time the season ends. If a strategy buys early, a sequence ending right before or after the purchase decision can make it pay nearly purchase price plus rent. If a strategy waits long, a prolonged sequence can make rent significantly larger than buying immediately.

Formal lower-bound analysis must model precisely the timing of renting, buying, and day conventions. In the standard continuous-time model, ratio 2 is optimal for deterministic algorithms. If time is measured in integer days, discrete purchase-timing conventions may allow refining the threshold; for instance renting B−1 days and then buying gives upper bound 2−1/B when B is a positive integer. The point to remember here is that the competitive bound stems from future-information limits, not from the offline problem being hard to compute.

## 7. Approximation guarantees for offline problems

Consider a minimization problem with instance x and offline algorithm A. A receives the entire x and returns a valid solution of cost \(ALG(x)\).

A is an \(\alpha\)-approximation algorithm if:

\[
\boxed{
ALG(x)\leq\alpha\cdot OPT(x)
}
\]

for all instances x in the considered scope, where \(\alpha\geq1\).

This is a per-instance worst-case guarantee. The algorithm may not find the optimal solution, yet always returns a valid solution with cost not exceeding \(\alpha\) times the optimum.

### 7.1. Minimization problems

For minimization:
- OPT is the smallest cost.
- ALG is the cost returned by the algorithm.
- The approximation ratio is typically ALG/OPT.
- Values closer to 1 are better.

For example, a 2-approx algorithm guarantees:

\[
ALG(x)\leq2OPT(x)
\]

### 7.2. Maximization problems

For maximization, a common convention is:

\[
ALG(x)\geq\frac{OPT(x)}{\alpha}
\]

Meaning the algorithm obtains at least \(1/\alpha\) of the optimal value.

For example, a 2-approx algorithm for a maximization problem guarantees achieving at least half of OPT.

Some sources express the ratio as OPT/ALG. Read the inequality to avoid flipping directions.

### 7.3. The solution must be valid

An approximation guarantee does not only speak of objective value. The algorithm must return a solution satisfying all constraints of the instance.

A solution with low cost that violates constraints is not a valid approximate solution.

### 7.4. The guarantee applies to all instances

A 2-approx algorithm does not mean every instance achieves exactly half of optimum. Many instances may yield the optimal solution; the definition only requires the bound to hold for every instance in the domain of applicability.

## 8. Offline example: 2-approx Vertex Cover

Vertex Cover is a problem on an undirected graph \(G=(V,E)\). We need to select a vertex set C such that every edge has at least one endpoint in C.

The objective is to minimize the number of selected vertices.

This problem is NP-hard in general, yet has a simple factor-2 approximation algorithm.

### 8.1. Algorithm using a maximal matching

A matching is a set of pairwise vertex-disjoint edges. A matching is maximal if no other edge can be added while preserving pairwise disjointness.

Algorithm:
1. Initialize empty matching M.
2. Scan the edges; if both endpoints of an edge do not yet belong to any edge in M, add that edge to M.
3. For each edge in M, add both endpoints to C.
4. Return C.

Pseudocode:

    function approximate_vertex_cover(G):
        M = empty set
        matched = empty set

        for each edge (u, v) in E:
            if u not in matched and v not in matched:
                add (u, v) to M
                add u and v to matched

        C = empty set
        for each edge (u, v) in M:
            add u to C
            add v to C

        return C

This is one way to build a maximal matching in edge-scan order. Time can be O(|V|+|E|) with appropriate marking structures.

### 8.2. Proof that C is a vertex cover

Suppose there exists an edge (u,v) such that neither u nor v belongs to C.

Because C contains both endpoints of every edge in M, this means u and v do not belong to any edge of M. When the algorithm inspected edge (u,v), both endpoints were unmarked, so this edge could have been added to M.

That contradicts the fact that the algorithm scanned all edges and formed a maximal matching.

Thus every edge has at least one endpoint in C. C is a valid vertex cover.

### 8.3. Proof of factor 2

Matching M consists of pairwise vertex-disjoint edges.

Any valid vertex cover must select at least one endpoint of each edge in M. Because edges in M share no vertices, these selections are distinct vertices.

Therefore:

\[
OPT(G)\geq |M|
\]

The algorithm selects exactly two endpoints for each matching edge:

\[
|C|=2|M|
\]

Combining the two inequalities:

\[
|C|=2|M|\leq2OPT(G)
\]

Hence:

\[
\boxed{|C|\leq2OPT(G)}
\]

The algorithm is a 2-approx for Vertex Cover.

### 8.4. Example

Consider the graph with edges:

\[
E=\{(a,b),(b,c),(c,d),(d,e)\}
\]

A possible matching is:

\[
M=\{(a,b),(c,d)\}
\]

The algorithm selects:

\[
C=\{a,b,c,d\}
\]

This is a valid vertex cover, yet not necessarily optimal. An optimal vertex cover is \(\{b,d\}\), which has size 2. In this example, the algorithm returns 4 vertices and reaches the exact factor-2 bound.

The example illustrates that the 2-approx guarantee is a worst-case upper bound; on some instances the algorithm may return a worse answer than OPT, yet never exceeding twice OPT.

### 8.5. What makes this example offline?

The algorithm has the entire edge set E to scan and construct the matching before returning the vertex cover. It does not have to decide whether to accept a vertex or an edge without knowing the rest of the graph.

The ratio 2 here is an approximation guarantee of an offline algorithm, not a competitive ratio of an online algorithm.

## 9. Two types of ratios: similar formulas, different meanings

For minimization, two common forms appear:

**Online:**

\[
Cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
\]

**Offline approximation:**

\[
ALG_A(x)\leq\alpha\cdot OPT(x)
\]

Both compare a solution produced by an algorithm against the optimum. However:

| Question | Competitive ratio | Approximation guarantee |
|---|---|---|
| What does the algorithm know? | Only the current request prefix | Knows the entire instance |
| Comparison benchmark | OPT knowing the entire sequence | OPT of the instance |
| Main source of discrepancy | Lack of future information | Not finding optimal solution within compute limits |
| Adversary | Chooses disadvantageous request sequence | Chooses disadvantageous instance |
| Guarantee | Over all valid sequences | Over all valid instances |
| Objective | Bound loss from early decisions | Bound quality lost from approximation |
| Parameters | c, possibly plus \(\beta\) | \(\alpha\), possibly with additive or probabilistic form |
| Examples | Ski rental, paging | Vertex Cover, Set Cover, metric TSP |

One cannot deduce one guarantee from the other merely because the two formulas have the same ratio form.

## 10. The same problem can have both online and offline models

An application topic can be modeled in multiple ways.

### 10.1. Scheduling

**Offline:** knows the entire job list and durations, then assigns machines to minimize makespan. If the problem is hard, an approximation algorithm can be designed.

**Online:** jobs arrive incrementally and must be assigned immediately to a machine. The future is unknown; evaluated by competitive ratio against the optimal schedule knowing all jobs in advance.

Same makespan objective, yet information and decision rules differ.

### 10.2. Caching

**Offline:** knows the access sequence in advance, can compute the optimal page replacement strategy (e.g., Belady in the standard paging model).

**Online:** only knows the page currently being requested, must choose a page to evict without knowing the next access. LRU or other policies are analyzed via competitive ratio in the corresponding model.

### 10.3. Reservations

**Offline:** knows all reservation requests, can select the optimal subset of requests within capacity.

**Online:** must accept or reject each request when it arrives. An acceptance decision may occupy resources needed for a higher-value future request. The competitive ratio evaluates the strategy against disadvantageous request sequences.

### 10.4. Inventory and procurement

**Offline:** knows the entire projected demand and optimizes the purchasing schedule.

**Online:** future demand is unknown; ordering decisions must rely on current data. Competitive guarantees measure the cost of lacking perfect forecasts.

## 11. Approximation guarantees with additive constants

Not every approximation definition has the pure form \(\alpha OPT\). Some results allow an additive constant:

\[
ALG(x)\leq\alpha OPT(x)+\beta
\]

This is useful when OPT is small or equals 0, or when there are unavoidable fixed costs.

However, one must explain:
- Does \(\beta\) depend on input size?
- Is \(\beta\) a global constant or dependent on problem parameters?
- Does the guarantee apply to all instances or only when OPT exceeds a threshold?
- Can the objective be transformed or normalized to eliminate \(\beta\)?

If \(\beta\) grows with N, it can significantly weaken the guarantee and is no longer an independent additive constant.

Similarly, in competitive analysis, an additive constant can handle startup costs or cases where OPT equals 0. It should not be ignored when comparing two definitions.

## 12. Approximation and computational complexity

Approximation algorithms are usually studied when an optimization problem is hard to solve exactly in polynomial time.

### 12.1. Polynomial time and quality

An approximation algorithm needs to state all of:
- Running time in terms of instance size.
- Memory.
- Solution validity.
- Approximation factor.
- Input assumptions and computation model.

A good factor whose algorithm runs in exponential time may not be useful for the goal of designing polynomial-time algorithms.

### 12.2. PTAS

A Polynomial-Time Approximation Scheme (PTAS) is a family of algorithms: for each fixed \(\varepsilon>0\), the algorithm produces a near-optimal solution with factor approaching 1, and running time is polynomial in input size when \(\varepsilon\) is fixed.

For minimization, typically required is:

\[
ALG(x)\leq(1+\varepsilon)OPT(x)
\]

Running time may be \(n^{f(1/\varepsilon)}\), meaning the exponent depends on \(\varepsilon\).

### 12.3. FPTAS

A Fully Polynomial-Time Approximation Scheme (FPTAS) requires time polynomial in both input size and \(1/\varepsilon\), typically:

\[
poly(n,1/\varepsilon)
\]

FPTAS is stronger than PTAS in how running time depends on the accuracy parameter. An FPTAS for minimization usually guarantees a solution with cost not exceeding \((1+\varepsilon)OPT\), according to the specific problem definition.

### 12.4. Class APX

APX is the class of optimization problems having constant-factor approximation algorithms in polynomial time, under the corresponding complexity classification convention.

A problem belonging to APX does not mean it has a PTAS. Hardness-of-approximation results can show that a given factor cannot be improved under stated complexity assumptions.

### 12.5. Do not confuse factor with running time

A 1.1-approx algorithm may run significantly slower than a 2-approx algorithm. When choosing an algorithm, balance:
- Solution quality.
- Running time.
- Memory.
- Instance size.
- Stability and deployability.

## 13. Expected guarantees for approximation algorithms

An offline algorithm can use randomness to produce an approximate solution.

For minimization, an expected guarantee takes the form:

\[
\mathbb{E}[ALG(x)]\leq\alpha OPT(x)
\]

for each fixed instance x.

This means the average over the algorithm's randomness is bounded. Not every run necessarily achieves factor \(\alpha\).

A high-probability guarantee takes the form:

\[
\Pr[ALG(x)\leq\alpha OPT(x)]\geq1-\delta
\]

where \(\delta\) is the allowable failure probability.

One must distinguish:
- Expectation of objective value.
- Probability a single run achieves the factor.
- Probability the algorithm returns a valid answer.
- Guarantee for each instance vs. average over an instance distribution.

If the algorithm always returns a valid answer yet quality is random, expected cost can be analyzed. If the algorithm has a failure probability of not returning a valid answer, that case must be explicitly stated.

## 14. Lower bounds and approximation limits

An approximation algorithm with upper bound \(\alpha\) shows an algorithm achieving that quality exists. A hardness result can prove no better factor is achievable in a model or under specific complexity assumptions.

### 14.1. Upper bounds

Proving algorithm A is \(\alpha\)-approx typically involves:
1. Proving A always returns a valid answer.
2. Relating ALG's value to an intermediate quantity.
3. Proving OPT must be at least or at most a corresponding amount.
4. Combining inequalities to obtain factor \(\alpha\).

In Vertex Cover, maximal matching gives:
\[
OPT\geq|M|
\]
and the algorithm returns:
\[
ALG=2|M|
\]
so ALG ≤ 2OPT.

### 14.2. Approximation lower bounds

A hardness-of-approximation result typically states that, if a complexity assumption holds, there exists no polynomial-time algorithm achieving a factor better than a threshold for that problem.

This result does not say current algorithms are slow in experiments. It is a theoretical limit for every algorithm in the considered model and time class.

### 14.3. Competitive lower bounds

In online settings, competitive lower bounds typically construct a sequence or family of sequences forcing every online algorithm to incur cost at least a certain ratio relative to OPT.

This bound stems from hidden future information. It differs from hardness of approximation for offline problems.

### 14.4. Bound distinction table

| Result | Constrained subject | Main reason |
|---|---|---|
| Approximation upper bound | A specific offline algorithm | Proves solution quality |
| Hardness of approximation | All algorithms in the considered time model | Complexity assumptions |
| Competitive upper bound | A specific online algorithm | Analysis over all sequences |
| Competitive lower bound | All online algorithms in the model | Adversary exploits missing information |

## 15. How to read a guarantee claim

When reading papers, books, or algorithm documentation, do not stop at the sentence "achieves factor 2". Identify every component.

### 15.1. Input object

- A full instance or a request sequence?
- Does input arrive over time?
- Is sequence length known in advance?
- Are there value-domain or distributional constraints?

### 15.2. Decision model

- Does the algorithm see all data or only a prefix?
- Can previous decisions be revised?
- Can decisions be delayed?
- Is randomness allowed?

### 15.3. Adversary or quantifier

- Guarantee for all instances or all sequences?
- Oblivious or adaptive adversary?
- Deterministic or randomized algorithm?
- Over which random variables is expectation taken?

### 15.4. Objective function

- Minimization or maximization?
- Cost, benefit, makespan, or element count?
- Are there startup costs?
- Can OPT equal 0?

### 15.5. Factor and additive part

- Is the ratio ALG/OPT or OPT/ALG?
- Is there an additive constant \(\beta\)?
- Does the factor depend on input parameters?
- Is \(\varepsilon\) required to be fixed or an input?

### 15.6. Computational complexity

- Does the algorithm run in polynomial or pseudo-polynomial time?
- Is memory bounded?
- Is there preprocessing?
- Are online updates required?
- Does the guarantee apply to the whole pipeline or only the core?

## 16. Comparison via a scheduling example

Suppose there are P identical machines and jobs with durations \(p_1,\ldots,p_n\). The goal is to minimize makespan, i.e., the completion time of the last-finishing machine.

### 16.1. Offline

If all job durations are known, the algorithm can sort or assign based on the entire list. An approximation algorithm can guarantee makespan not exceeding \(\alpha OPT\).

All jobs are available before scheduling.

### 16.2. Online

If jobs arrive one by one and must be assigned immediately to a machine, the algorithm only knows jobs that have arrived. A strategy such as assigning a new job to the machine currently having the smallest load can be analyzed via competitive ratio.

A large job arriving at the end can expose weaknesses of earlier decisions. The algorithm cannot revert old assignments if the model disallows job migration.

### 16.3. Cannot swap labels for the same result

An offline schedule with a 1.5-approximation guarantee is not automatically a 1.5-competitive online algorithm. To turn it into an online algorithm, one must specify how decisions are made with only an input prefix, and re-prove the guarantee over all sequences.

Conversely, an online strategy with a good competitive ratio is not necessarily the best offline approximation algorithm when given all the data.

## 17. Empirical evaluation and the role of benchmarks

Competitive ratios and approximation guarantees are worst-case theoretical results. Benchmarks answer how an algorithm performs on specific datasets and environments.

### 17.1. For online algorithms

One should test:
- Short and long request sequences.
- Sequences with abrupt phase shifts.
- Repeating pattern sequences.
- Adversarial sequences built around the algorithm's decisions.
- Multiple seeds if the algorithm is randomized.

Record:
- Algorithm cost.
- Offline OPT computed on the same sequence as a baseline.
- Empirical ratio.
- Number of irrevocable decisions.
- Processing time per request and state memory.

OPT can be computed by an offline solver or a problem-specific optimal algorithm.

### 17.2. For offline approximation algorithms

One should test:
- Small instances where OPT can be computed exactly.
- Large instances with lower bounds or strong baselines.
- Diverse input structures.
- Sparse, dense, skewed, or degenerate cases depending on the problem.

Record:
- ALG value.
- OPT if known exactly.
- ALG/OPT or OPT/ALG ratio according to convention.
- Running time.
- Memory.
- Fraction of instances on which the algorithm returns a valid solution.
- Preprocessing and postprocessing time.

### 17.3. Benchmarks do not prove worst-case bounds

If all tested instances give ratio 1.05, one cannot conclude the algorithm is 1.05-approx without a proof for all instances.

If all tested sequences give competitive ratio 1.2, one cannot conclude the worst-case competitive ratio is 1.2.

Benchmarks can uncover implementation bugs, evaluate practical constants, and find hard instances, yet do not replace proofs.

### 17.4. Fair comparison

When comparing two algorithms, keep:
- Same instance or same sequence.
- Same cost-calculation rules.
- Same time and memory limits.
- Same OPT definition.
- Same randomization conditions or seeds if appropriate.

Do not compare one algorithm's result on a small instance against OPT of another instance.

## 18. Procedure for determining the guarantee type

When encountering an optimization problem, follow these steps:

1. **Identify when data is known.** Is the entire input available before deciding or does data arrive incrementally?
2. **Identify whether decisions are revocable.** If not, missing future information may be the primary factor.
3. **Define OPT.** OPT of the complete instance or OPT knowing the entire sequence?
4. **Choose the metric.** Minimization or maximization? What specific cost or benefit?
5. **If online, identify the adversary.** Oblivious or adaptive? Deterministic or randomized algorithm?
6. **If offline, identify the approximation target.** Factor \(\alpha\), PTAS, or FPTAS?
7. **Write the inequality.** State clearly the ratio direction and additive constant if present.
8. **Prove validity.** Does the algorithm always produce a solution satisfying constraints?
9. **Prove the factor.** Use invariants, matching, charging, potential, or appropriate adversary arguments.
10. **Analyze time and memory.** Quality guarantees do not replace resource analysis.
11. **Check lower bounds.** Does the bound apply to the algorithm, the problem, or the information model?
12. **Benchmark.** Compute empirical ratios on the same instances or sequences, and state clearly that this is an observation rather than a worst-case proof.

## 19. Common confusions

### 19.1. Thinking every ratio against OPT is the same concept

Formulas may look alike, yet information models differ. Competitive ratios involve online decision-making; approximation guarantees usually consider offline algorithms receiving the full instance.

### 19.2. Thinking online OPT also does not know the future

In the standard competitive definition, OPT is an offline benchmark knowing the entire sequence. If OPT were also information-limited like A, the comparison would no longer measure the price of missing information.

### 19.3. Thinking approximation algorithms do not need all the data

Offline approximation algorithms are provided the entire instance. If data arrives incrementally, an online model and competitive proof are additionally required.

### 19.4. Flipping the ratio direction for maximization problems

For minimization, ALG ≤ αOPT. For maximization, ALG ≥ OPT/α is commonly used. Flipping directions can turn a good guarantee into a meaningless statement.

### 19.5. Confusing upper bounds with lower bounds

An algorithm achieving 2-approx does not prove factor 2 is best possible. A separate hardness result or lower bound is needed to say no improvement is possible.

### 19.6. Using benchmarks to claim worst-case factors

A finite set of instances does not represent all instances. Worst-case guarantees require mathematical proof.

### 19.7. Ignoring initialization costs

If OPT is small, a fixed cost can make a pure ratio very large. Check whether the definition has an additive constant or conventions excluding degenerate instances.

### 19.8. Failing to state the adversary model

A randomized algorithm may have a guarantee against an oblivious adversary yet not the same guarantee against an adaptive adversary. Missing the adversary description makes the claim insufficiently clear.

## 20. Self-check exercises

### Exercise 1: Information model

An algorithm receives reservation requests one by one and must accept or reject immediately. Which model is this?

**Reference answer:** Online, because decisions are made before knowing all future requests.

### Exercise 2: Online OPT

In competitive analysis, what is OPT typically allowed to know?

**Reference answer:** Knows the entire request sequence in advance, yet still obeys the validity rules of the problem.

### Exercise 3: Competitive ratio

For a minimization problem, what form does the c-competitive statement take?

**Reference answer:**

\[
Cost_A(\sigma)\leq cOPT(\sigma)+\beta
\]

for all valid sequences \(\sigma\), where \(\beta=0\) can be chosen if the definition does not need an additive constant.

### Exercise 4: Maximization problem

What does a 3-approx algorithm for a maximization problem typically guarantee?

**Reference answer:**

\[
ALG(x)\geq OPT(x)/3
\]

under the ratio convention stated in the lesson.

### Exercise 5: Ski rental

Daily rent is 1 and purchase price is B. What is OPT if T usage days are known in advance?

**Reference answer:**

\[
OPT(T)=\min(T,B)
\]

### Exercise 6: Ski rental strategy

What competitive guarantee does the strategy of renting up to threshold B and then buying have in the standard model?

**Reference answer:** 2-competitive, because cost does not exceed 2 min(T,B).

### Exercise 7: Matching

Why does every vertex cover have size at least |M| for a matching M?

**Reference answer:** M has pairwise vertex-disjoint edges; a vertex cover must pick at least one endpoint of each edge, and the chosen endpoints must be distinct vertices.

### Exercise 8: 2-approx Vertex Cover

What is the size of the algorithm that picks both endpoints of every edge in a maximal matching?

**Reference answer:** \(|C|=2|M|\leq2OPT\), so it is a 2-approx.

### Exercise 9: Validity

An algorithm returns a small vertex set yet misses one uncovered edge. Is it an approximate solution?

**Reference answer:** No. It is not a valid vertex cover; approximation guarantees require solutions satisfying constraints.

### Exercise 10: Oblivious adversary

When does an oblivious adversary in randomized algorithm analysis choose the sequence?

**Reference answer:** Chooses the entire sequence before seeing the algorithm's random outcomes.

### Exercise 11: Expectation

If \(\mathbb{E}[Cost_A(\sigma)]\leq2OPT(\sigma)\), does it mean every run costs at most 2OPT?

**Reference answer:** No. This is only an expected guarantee over randomness; some runs may exceed the threshold.

### Exercise 12: PTAS and FPTAS

What is the main difference in running time?

**Reference answer:** PTAS is polynomial in input size when \(\varepsilon\) is fixed; FPTAS is polynomial in both input size and \(1/\varepsilon\).

### Exercise 13: Lower bound

Does a 2-approx algorithm prove every polynomial-time algorithm must be worse than factor 2?

**Reference answer:** No. A separate hardness-of-approximation result is needed.

### Exercise 14: Same problem, two models

Where do scheduling jobs arriving incrementally and scheduling when knowing the entire list differ?

**Reference answer:** The online version must assign jobs immediately upon arrival; the offline version gets to inspect the entire list beforehand. Therefore one uses competitive ratio, while the other can use approximation guarantees.

### Exercise 15: Benchmark

If 1,000 tested instances all have ratio 1.1, can we claim the algorithm is 1.1-approx?

**Reference answer:** No. Benchmarks only describe the tested set; a guarantee must be proved for all instances in the domain of applicability.

## 21. Key takeaways

The competitive ratio evaluates an online algorithm when it must decide before knowing the future. For minimization problems, one guarantee form is:

\[
Cost_A(\sigma)\leq cOPT(\sigma)+\beta
\]

over all valid request sequences. OPT is an offline benchmark knowing the entire sequence in advance. The adversary, determinism vs. randomness, and how expectation is taken are all part of the model.

The approximation guarantee evaluates an offline algorithm provided the entire instance. For minimization, \(ALG(x)\leq\alpha OPT(x)\) is typically written; for maximization, \(ALG(x)\geq OPT(x)/\alpha\) is typically written. The algorithm must return a valid answer and achieve the factor for all instances in the considered scope.

Ski rental illustrates a competitive ratio of 2 due to not knowing future usage duration. Vertex Cover illustrates a 2-approximation guarantee: maximal matching gives lower bound \(|M|\leq OPT\), while the algorithm chooses both endpoints of each edge so \(|C|=2|M|\leq2OPT\).

The two types of guarantees can have similar formulas yet measure two different limits: lack of future information and computational limits on finding the optimal solution. When presenting results, state the information model, adversary, objective function, ratio direction, additive constant, randomized guarantee, and running time. Benchmarks help observe performance on real data, yet do not replace worst-case proofs.
