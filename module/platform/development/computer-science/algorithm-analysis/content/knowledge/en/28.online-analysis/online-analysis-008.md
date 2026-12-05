# Phase analysis and potential functions in competitive proofs

An online algorithm must make decisions as data arrives incrementally and future requests are not yet known. Because it does not have the entire input from the start, the algorithm may choose a reasonable decision at the present moment yet pay extra cost later. Competitive analysis evaluates that decision quality by comparing the online algorithm's cost with the cost of an optimal offline algorithm knowing the entire request sequence in advance.

Two commonly used proof techniques are phase analysis and the potential function method. Phase analysis partitions the request sequence into structured segments and then compares the faults or costs of the online algorithm against a lower bound that every offline algorithm must incur. The potential function method assigns a non-negative value to the system state; this value records accumulated advantage or disadvantage and allows offsetting a large cost at one step using potential accumulated from previous steps.

This lesson belongs to the **Online Analysis** chapter of the module analyzing correctness, time, and memory of algorithms. The module combines asymptotic notation, loop analysis, recurrence relations, amortized analysis, and probability; it also considers lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement. After this lesson, learners can:

- Define the competitive ratio and parameter-dependent additive term.
- Distinguish an online algorithm from an optimal offline algorithm.
- Partition a request sequence into phases according to a deterministic rule.
- Prove upper and lower bounds by pairing phases.
- Construct a potential function to track the advantage between two states.
- Use amortized cost inequalities and telescoping sums.
- Recognize assumptions regarding adversaries, initial state, and cost models.

## 1. Online problems

An online algorithm receives requests one by one:

\[
\sigma=(r_1,r_2,\ldots,r_n)
\]

When processing request \(r_t\), the algorithm only knows requests from \(r_1\) to \(r_t\), along with its current state. It must not look ahead at \(r_{t+1},\ldots,r_n\).

An offline algorithm is allowed to know the entire sequence \(\sigma\) before making decisions. Because it has future information, the optimal offline algorithm can choose the best strategy for the whole sequence.

Let:

- \(A\) be the online algorithm being evaluated.
- \(OPT\) be the optimal offline algorithm.
- \(cost_A(\sigma)\) be the total cost of \(A\) on sequence \(\sigma\).
- \(OPT(\sigma)\) be the minimum achievable cost knowing the entire sequence.

Competitive analysis does not require the online algorithm to know how to make the same choices as OPT. The goal is to prove its cost always stays within a multiplicative factor and an additive constant relative to OPT.

## 2. Competitive ratio

An algorithm \(A\) is called \(c\)-competitive if there exists a constant \(\beta\geq0\), independent of request sequence length, such that for all valid sequences \(\sigma\):

\[
\boxed{
cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
}
\]

Where:

- \(c\) is the competitive factor.
- \(\beta\) is the additive term, usually handling initialization costs or some short cases.

If \(\beta=0\), we have the pure competitive inequality:

\[
cost_A(\sigma)\leq c\cdot OPT(\sigma)
\]

For a sequence with \(OPT(\sigma)>0\), the empirical ratio is:

\[
\frac{cost_A(\sigma)}{OPT(\sigma)}
\]

However, a competitive proof must hold for all sequences in the model, not just for a benchmark set.

### 2.1. Why is an additive term needed?

An algorithm may have to pay startup costs before OPT pays a corresponding cost. For example, an initially empty online cache may have to load some pages on the first few requests. If the sequence is too short, a pure multiplicative ratio may not describe that initial cost well.

The additive term \(\beta\) allows accounting for that finite discrepancy. It must be independent of sequence length; if \(\beta\) grows with \(n\), it is no longer an additive constant in the standard definition.

### 2.2. The case where OPT equals 0

If a sequence has optimal cost 0, the inequality still needs to be checked:

\[
cost_A(\sigma)\leq\beta
\]

Therefore, one should not rely solely on dividing by OPT when OPT can equal 0. The inequality form with an additive term covers this case as well.

## 3. Adversary models

An adversary generates the request sequence to test the online algorithm. The adversary model is part of the problem definition.

### 3.1. Fixed adversary

The adversary chooses the entire request sequence before the algorithm flips coins or makes random decisions. This is typically called an oblivious adversary.

For randomized algorithms, one can prove:

\[
\mathbb E[cost_A(\sigma)]
\leq c\cdot OPT(\sigma)+\beta
\]

for every fixed sequence \(\sigma\), where expectation is taken over the algorithm's internal randomness.

### 3.2. Adaptive adversary

An adaptive adversary can choose the next request based on behavior or state it observes of the algorithm. For randomized algorithms, this is a stronger model because the adversary can react to revealed random choices.

A guarantee holding against a fixed adversary does not automatically hold against an adaptive adversary. When stating a competitive ratio, the adversary type and the information the adversary can observe must be clearly stated.

## 4. Example: the paging problem

Paging is the problem of managing a cache with capacity \(k\) pages. The request sequence consists of pages that need to be accessed. If the requested page is already in the cache, we have a cache hit with cost 0. If the page is not present, a cache miss occurs with cost 1; the algorithm must load the page and may have to evict another page if the cache is full. The standard model assumes pages are only loaded upon request, with no free prefetching operation.

The online algorithm does not know which page will be requested next. OPT knows the entire sequence and can choose which pages to keep to reduce total cache misses.

Example with a cache of \(k=3\), sequence:

\[
A,B,C,A,D,B,C,A
\]

A page replacement algorithm must decide which page is evicted when a request for a new page arrives while the cache is full. That decision affects subsequent cache misses.

Paging is a suitable setting to illustrate phase analysis because the request sequence can be partitioned into segments based on the number of distinct pages.

## 5. Partitioning the sequence into phases

Suppose the cache has capacity \(k\). We partition the request sequence into maximal phases such that each phase contains at most \(k\) distinct pages.

Partitioning rule:

1. Start a new phase at the first unassigned request.
2. Continue adding requests to the current phase while the total number of distinct pages in the phase does not exceed \(k\).
3. If the next request is the \((k+1)\)-th distinct page, end the current phase right before that request.
4. The request causing the limit to be exceeded becomes the first request of the next phase.

Call the phases:

\[
P_1,P_2,\ldots,P_m
\]

Every phase except the last has exactly \(k\) distinct pages. The last phase may contain fewer than \(k\) pages because the sequence ends before the next distinct page appears.

### 5.1. Example of phase partitioning

With \(k=3\), consider the sequence:

\[
A,B,C,A,\ D,A,B,\ C,D,A
\]

The phases under the rule above:

- \(P_1=(A,B,C,A)\), having three distinct pages.
- \(P_2=(D,A,B)\), starting with D, a page not appearing in \(P_1\).
- \(P_3=(C,D,A)\), starting with C, a page not appearing in \(P_2\).

The last phase does not need to end with a request that exceeds the limit.

## 6. Upper bound for LRU within one phase

LRU (Least Recently Used) replaces the least recently used page when the cache is full.

Within a phase having at most \(k\) distinct pages, LRU incurs at most \(k\) cache misses.

Reason:

- Each distinct page can cause one cache miss on its first appearance in the phase if it is not yet in the cache.
- Once a page has been requested in the phase, it cannot be evicted before the phase ends: within the phase there are at most \(k-1\) other distinct pages that can be requested after its most recent access.
- Therefore, a page does not cause a second cache miss within the same phase.

Since there are at most \(k\) distinct pages:

\[
\boxed{
faults_{\mathrm{LRU}}(P_i)\leq k
}
\]

Across \(m\) phases:

\[
\boxed{
cost_{\mathrm{LRU}}(\sigma)\leq km
}
\]

This is an upper bound for the online algorithm. To prove competitiveness, we also need a lower bound for OPT in terms of the number of phases.

## 7. Lower bound for OPT by pairing phases

Every complete phase \(P_i\), except the last phase, has exactly \(k\) distinct pages. The first request of the next phase \(P_{i+1}\) is a page that did not appear in \(P_i\), because if it had appeared then phase \(P_i\) would not have ended under the partitioning rule.

Therefore, the union of two consecutive phases \(P_i\) and \(P_{i+1}\) has at least:

\[
k+1
\]

distinct pages.

A cache only holds \(k\) pages. Hence, in that request interval consisting of those two phases, any algorithm must incur at least one cache miss. If there were no miss, the cache at the beginning of the interval would already have to contain all \(k+1\) requested pages, which is impossible.

We pair the phases into disjoint pairs:

\[
(P_1,P_2),\quad(P_3,P_4),\quad\ldots
\]

These pairs do not share requests. Each pair requires at least one cache miss from OPT. Therefore:

\[
\boxed{
OPT(\sigma)\geq\left\lfloor\frac m2\right\rfloor
}
\]

It follows that:

\[
m\leq2OPT(\sigma)+1
\]

Combining with LRU's upper bound:

\[
cost_{\mathrm{LRU}}(\sigma)
\leq km
\leq2k\cdot OPT(\sigma)+k
\]

Thus this simple phase proof yields:

\[
\boxed{
cost_{\mathrm{LRU}}(\sigma)
\leq2k\cdot OPT(\sigma)+k
}
\]

LRU is \(2k\)-competitive with additive term \(k\) by the phase-pairing argument above. This is a valid bound yet not optimal; finer proofs can achieve factor \(k\) for LRU.

## 8. Meaning of the phase proof

The preceding proof has two halves:

**Upper bound for the online algorithm**

\[
cost_A(\sigma)\leq U(m)
\]

We analyze the number of faults or cost the algorithm can incur in each phase.

**Lower bound for the optimal algorithm**

\[
OPT(\sigma)\geq L(m)
\]

We prove the structure of the phases forces every algorithm, including one knowing the future, to pay at least a certain amount of cost.

Then eliminate the intermediate variable \(m\) to obtain the competitive inequality:

\[
cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
\]

This is the general pattern of phase analysis. For problems other than paging, phases can be defined by the number of direction changes, number of requests belonging to a group, number of times a resource is used, or another structural condition. What matters is that each phase helps establish both an upper bound and a lower bound.

## 9. When is phase analysis useful?

Phase analysis is particularly useful when:

- The request sequence can be naturally divided into segments.
- The cost within each segment can be bounded by a fixed parameter.
- Two or more consecutive phases contain enough structure to force OPT to pay cost.
- Paired segments can be chosen disjointly to avoid double-counting the same OPT cost.

A common mistake is proving that each phase or each pair of phases requires an OPT fault while the request intervals used in the proof overlap. Then a single cache miss can be counted multiple times. One must clearly show that the segments used to compute the lower bound are disjoint or have a non-overlapping cost-charging rule.

## 10. The potential function method

The potential function method is a way of proving competitiveness by assigning a non-negative value to the system's state. This value is called the potential:

\[
\Phi_t\geq0
\]

At time \(t\), the potential can measure:

- How much the online algorithm's state differs from OPT's.
- Future work the algorithm has already prepared in advance.
- The number of resources currently in favorable or unfavorable states.
- A mathematical credit used to pay for expensive steps later.

Potential is not necessarily physical energy or money already paid. It is an analytical quantity designed to reflect state relevant to future costs.

## 11. Amortized cost in competitive analysis

Let:

- \(c_t^A\) be the actual cost of the online algorithm on the \(t\)-th request.
- \(c_t^{OPT}\) be the cost of OPT on the corresponding request.
- \(\Phi_{t-1}\) be the potential before the request.
- \(\Phi_t\) be the potential after the request.

Set the amortized cost:

\[
\boxed{
\widehat c_t^A
=c_t^A+\Phi_t-\Phi_{t-1}
}
\]

Or:

\[
\widehat c_t^A=c_t^A+\Delta\Phi_t
\]

If we prove for all requests:

\[
\boxed{
\widehat c_t^A\leq c\cdot c_t^{OPT}
}
\]

then summing over all requests:

\[
\sum_{t=1}^{n}
\left(c_t^A+\Phi_t-\Phi_{t-1}\right)
\leq
c\sum_{t=1}^{n}c_t^{OPT}
\]

The potential terms cancel in pairs (telescope):

\[
\Phi_1-\Phi_0+\Phi_2-\Phi_1+\cdots+\Phi_n-\Phi_{n-1}
=\Phi_n-\Phi_0
\]

Therefore:

\[
cost_A(\sigma)+\Phi_n-\Phi_0
\leq c\cdot OPT(\sigma)
\]

Hence:

\[
cost_A(\sigma)
\leq c\cdot OPT(\sigma)+\Phi_0-\Phi_n
\]

If we choose \(\Phi_0=0\) and always ensure \(\Phi_n\geq0\), we obtain:

\[
\boxed{
cost_A(\sigma)\leq c\cdot OPT(\sigma)
}
\]

If the initial potential is bounded by a constant \(\Phi_0\leq\beta\), we obtain a bound with additive term \(\beta\).

## 12. Intuition on increasing and decreasing potential

When:

\[
\Delta\Phi_t>0
\]

the potential increases. Amortized cost is greater than actual cost at that step. We are recording a portion of disadvantage or work accumulated in the state.

When:

\[
\Delta\Phi_t<0
\]

the potential decreases. Amortized cost is smaller than actual cost. The drop in potential contributes toward paying for a step with high actual cost.

The key point is that not every online step needs to be cheap. We only need total cost after accounting for the potential change to be controlled relative to OPT.

### 12.1. Example of a potential ledger

The following table illustrates how amortized summation works for a sequence of three requests. This is an arithmetic example of telescoping summation, not a specific algorithm:

| Step | Online cost \(c_t^A\) | OPT cost \(c_t^{OPT}\) | \(\Phi_{t-1}\) | \(\Phi_t\) | \(\widehat c_t^A\) |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 1 | 0 | 1 | \(1+1=2\) |
| 2 | 3 | 1 | 1 | 0 | \(3-1=2\) |
| 3 | 1 | 1 | 0 | 1 | \(1+1=2\) |

At each step:

\[
\widehat c_t^A\leq2c_t^{OPT}
\]

The total actual cost of the online algorithm is:

\[
cost_A=1+3+1=5
\]

The total OPT cost is:

\[
OPT=1+1+1=3
\]

Initial potential is 0 and final potential is 1. Total amortized cost:

\[
5+(1-0)=6=2\cdot3
\]

Therefore:

\[
cost_A=5\leq2\cdot OPT=6
\]

The example shows that a step with actual cost 3 still has amortized cost 2 because potential drops from 1 down to 0.

## 13. Choosing a potential function

A good potential function needs to satisfy the conditions:

1. **Non-negativity:** \(\Phi(s)\geq0\) for all valid states \(s\).
2. **Determined from state:** computable from the algorithm's state and information allowed in the proof.
3. **Reflects future cost:** states with large or small potential must have meaning for remaining work or discrepancy with OPT.
4. **Easy to update:** \(\Delta\Phi\) can be bounded after each request.
5. **Produces a useful inequality:** \(c_t^A+\Delta\Phi_t\) needs to be bounded by the competitive factor times OPT's cost.

In competitive proofs, the potential typically depends simultaneously on the online algorithm's state and OPT's state. OPT is an analysis object; we can assume it chooses an optimal schedule for the sequence for comparison.

One should not choose a potential merely because its formula looks simple. If it does not help control high-cost steps or does not maintain non-negativity, the proof will not close.

## 14. Procedure for building a potential proof

A practical procedure:

1. Describe the online algorithm's state after each request.
2. Describe OPT's corresponding state.
3. Identify the source of cost difference between the two states.
4. Choose \(\Phi_t\) to measure the relevant discrepancy or credit.
5. Check \(\Phi_t\geq0\) and determine \(\Phi_0\).
6. Classify the cases of a new request.
7. Compute \(c_t^A\), \(c_t^{OPT}\), and \(\Delta\Phi_t\) in each case.
8. Prove \(\widehat c_t^A\leq c\,c_t^{OPT}\).
9. Sum the inequalities and cancel the potential terms.
10. Use \(\Phi_n\geq0\) to deduce the total bound.

If there is a case where the inequality fails, adjust the potential or the competitive factor; do not ignore that case just because it is rare.

## 15. Comparing phase analysis and the potential method

| Criterion | Phase analysis | Potential method |
|---|---|---|
| Unit of analysis | A phase or group of phases | A request or a step |
| Primary tool | Sequence partitioning and cost counting | State function \(\Phi\) |
| Upper bound | Online cost in each phase | Amortized cost per step |
| OPT lower bound | Phase structure forces OPT to pay cost | OPT cost appears in the per-step inequality |
| Strength | Intuitive when the sequence has natural stages | Flexible when state can be measured by a quantity |
| Risk | Double-counting costs across overlapping segments | Choosing a potential that fails non-negativity or has uncontrolled variation |

The two methods are not mutually exclusive. One can use phases to split the sequence, and then use potential to analyze states within each phase. Conversely, a potential function can be designed so that it rises or drops at phase boundaries.

## 16. Adversaries and competitive lower bounds

To prove that a competitive ratio is good, besides an upper bound for the algorithm, we often need a disadvantageous request sequence to prove no smaller factor is possible in the model.

Such a sequence is called an adversarial sequence. It can be constructed based on decisions the online algorithm has just made.

Example in paging:

- Cache has \(k\) pages.
- Adversary requests a page not in the cache.
- After the algorithm loads the page and evicts one, the adversary can choose the just-evicted page if the model allows observing that decision.

For randomized algorithms, how the adversary is constructed must match the chosen model. If the adversary is allowed to observe randomness, the lower bound can be stronger than against a fixed adversary.

A complete competitive proof should clearly state:

- Valid request sequence.
- Initial state.
- Information the adversary is allowed to observe.
- Cost the online algorithm must pay.
- Cost OPT can achieve.
- How the ratio or additive term is deduced.

## 17. Randomized algorithms and expectation

For randomized algorithms, cost depends on both the request sequence and internal random outcomes. A commonly used definition against a fixed adversary is:

\[
\boxed{
\mathbb E[cost_A(\sigma)]
\leq c\cdot OPT(\sigma)+\beta
}
\]

Expectation is taken over the algorithm's randomness, while \(\sigma\) is held fixed.

If using the potential method in randomized analysis, one can prove an expected inequality:

\[
\mathbb E[c_t^A+\Delta\Phi_t]
\leq c\cdot c_t^{OPT}
\]

for each request or for the full sequence. When summing, linearity of expectation and potential telescoping still apply.

If the adversary is adaptive, the request sequence can depend on observed random outcomes. In that case, \(\sigma\) cannot simply be treated as fixed independent of randomness. Information conditions must be stated clearly and proved in that exact model.

## 18. Competitive factor and parameter scale

The competitive factor can depend on fixed problem parameters, such as cache capacity \(k\), number of servers, or number of resources.

For paging, a result of the form:

\[
cost_A(\sigma)\leq c(k)\,OPT(\sigma)+\beta(k)
\]

is understood as a competitive bound parameterized by \(k\). When \(k\) changes, the competitive factor may also change.

One should not call \(c(k)\) an absolute constant if the problem considers a whole family of instances with growing \(k\). It must be made clear whether we are measuring:

- Competitiveness for fixed \(k\).
- Growth rate of the factor with respect to \(k\).
- Possibility of a factor independent of \(k\).

This is similar to multi-parameter complexity analysis: notation must indicate which parameters are treated as fixed and which grow.

## 19. Limitations of competitive analysis

The competitive ratio is a strong criterion because it examines the most disadvantageous sequence. Yet it is not the sole measure of practical quality:

- Adversarial sequences may be rare in real workloads.
- The competitive factor may be large even when the algorithm works well on common data.
- Additive terms can be significant for short sequences.
- Unit-cost models may ignore latency, data size, and I/O.
- OPT may be an undeployable theoretical benchmark because it requires knowing the future.
- For randomized algorithms, expected results do not automatically guarantee low tail percentiles.

Therefore, competitive proofs should be combined with empirical measurement on representative workloads, while reporting the adversary model and parameters clearly.

## 20. Competitive analysis procedure

When solving an online problem:

1. Identify the order in which requests arrive and what information the algorithm is allowed to know.
2. Identify state, actions, and cost of each action.
3. Define OPT on the same request sequence and same initial conditions.
4. Choose the adversary model: fixed or adaptive.
5. Choose the proof goal: upper bound, lower bound, or both.
6. If using phase analysis, define the phase partitioning rule and check whether paired phases are disjoint.
7. Compute the maximum cost of the online algorithm in one phase.
8. Prove that the number of phases or phase groups forces OPT to pay at least some cost.
9. If using potential, define \(\Phi\), prove non-negativity, and compute \(\Delta\Phi\) by cases.
10. Sum the inequalities and handle initial and final potentials.
11. Separate multiplicative factor and additive term.
12. Check short sequences, initial state, and the case OPT equals 0.
13. Compare assumptions with practical applications and benchmarks.

## 21. Common mistakes

- **Comparing against an arbitrary offline algorithm.** Comparison must be with optimal cost \(OPT\), or the offline algorithm used must be proved truly optimal.
- **Not stating the adversary model.** Results for a fixed adversary do not automatically apply to an adaptive adversary.
- **Dropping the additive term.** Initial requests and startup state can create a finite discrepancy.
- **Non-maximal phase partitioning.** If phase boundaries do not follow the defined rule, the property that the previous phase has a full \(k\) distinct pages may be false.
- **Double-counting OPT's cache misses.** Intervals used for the lower bound must be disjoint or have a non-overlapping charging rule.
- **Claiming LRU is only \(k\)-competitive from the simple pairing proof.** The pairing argument in this lesson only gives bound \(2k\) with additive term \(k\); achieving the tighter bound requires a finer proof.
- **Choosing a negative potential.** Non-negativity at the end is necessary to drop the final potential term.
- **Forgetting initial potential.** If \(\Phi_0\ne0\), it appears as an additive term in the total bound.
- **Summing amortized costs without proper cancellation.** \(\Phi_t-\Phi_{t-1}\) must be used consistently so intermediate terms cancel.
- **Using a potential that does not reflect relevant state.** When \(\Delta\Phi\) cannot offset expensive steps, the per-step inequality cannot be proved.
- **Equating expectation with a guarantee for every run.** An expected bound is not automatically a high-probability bound.
- **Ignoring parameters.** Factors depending on cache size or resource count must be clearly recorded.

## 22. Practice exercises

**Exercise 1.** An online algorithm has cost at most \(3m\) across \(m\) phases. OPT is proved to have cost at least \(\lfloor m/2\rfloor\). Deduce a competitive bound with an additive term.

**Answer hint:** From \(OPT\geq\lfloor m/2\rfloor\), it follows that \(m\leq2OPT+1\). Therefore:

\[
cost_A\leq3m\leq6OPT+3
\]

The algorithm is 6-competitive with additive term 3 under the given assumptions.

**Exercise 2.** For paging with cache capacity \(k=4\), each phase has at most 4 distinct pages. Pair the phases into disjoint pairs. At least how many distinct pages does each pair have and why must OPT have at least one cache miss in that pair?

**Answer hint:** Every phase except the last has exactly 4 distinct pages; the first request of the next phase does not belong to that set. The union of the pair has at least 5 distinct pages. The cache only holds 4 pages, so it cannot serve the whole pair without a miss.

**Exercise 3.** A potential proof has online cost \(c_t^A\), OPT cost \(c_t^{OPT}\), and proves:

\[
c_t^A+\Phi_t-\Phi_{t-1}\leq3c_t^{OPT}
\]

for all \(t\). If \(\Phi_0=2\) and \(\Phi_n\geq0\), what total bound is deduced?

**Answer hint:** Summing the inequalities:

\[
cost_A+\Phi_n-\Phi_0\leq3OPT
\]

Therefore:

\[
cost_A\leq3OPT+2-\Phi_n\leq3OPT+2
\]

The algorithm has multiplicative factor 3 and additive term 2.

**Exercise 4.** Why does an expectation proof against a fixed adversary not automatically prove the same bound against an adaptive adversary?

**Answer hint:** An adaptive adversary can choose the next request based on observed random outcomes. Then the request sequence depends on the algorithm's randomness, so it is no longer a fixed sequence independent of the expectation. It must be re-analyzed according to the adversary's information model.

## Conclusion

Competitive analysis evaluates online algorithms via the inequality \(cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta\) over all request sequences in a specified model. Phase analysis partitions the sequence into structured segments, proving an upper bound for the algorithm and a lower bound for OPT on disjoint phase groups. For paging, a simple pairing argument gives LRU the bound \(2k\cdot OPT+k\). The potential method defines amortized cost \(c_t^A+\Phi_t-\Phi_{t-1}\); when the per-step inequality holds, potential terms cancel and yield a total bound. Both techniques require clearly describing initial state, parameters, adversary, cost model, and non-double-counting conditions.
