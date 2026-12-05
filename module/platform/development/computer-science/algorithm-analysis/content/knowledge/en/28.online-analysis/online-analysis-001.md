# Incremental input arrival and making decisions before seeing the full input

In many problems, an algorithm does not receive all the data upfront. Requests arrive over time, new jobs appear while the system is running, or a data stream can only be read once. The algorithm must decide based on what it has already observed, while the future part remains unknown. This is the setting of **online analysis** and **online algorithms**.

Unlike an offline algorithm, an online algorithm cannot use future information to choose the current action. A decision may be irrevocable: assigning a job to a machine, placing a page into a cache, renting or buying equipment, matching two vertices, or accepting a request. Therefore, simply proving that the algorithm always produces a valid action is not enough. We also need to evaluate the quality of decisions compared to an optimal strategy that knows the entire data sequence in advance.

An important tool is **competitive analysis**: comparing the cost of the online algorithm with the optimal offline cost on the same input sequence. This lesson constructs the online/offline model, defines the competitive ratio, analyzes adversaries and randomization, and then applies them to the ski rental problem, cache management, online matching, and scheduling. We also distinguish competitive analysis from amortized analysis and point out limitations when the model does not accurately reflect real-world data sources.

## 1. What is an online problem?

An online problem receives input as a sequence:

\[
\sigma=(x_1,x_2,\ldots,x_n).
\]

At time \(t\), the algorithm sees the prefix:

\[
\sigma_t=(x_1,x_2,\ldots,x_t)
\]

and must choose an action \(a_t\) without knowing \(x_{t+1},\ldots,x_n\).

The internal state after step \(t\) depends on the inputs that have arrived and the previous decisions:

\[
s_t=F(s_{t-1},x_t,a_t).
\]

The action is chosen according to:

\[
a_t=A(s_{t-1},x_t),
\]

or also depends on random bits if the algorithm uses randomization.

A valid online algorithm must make decisions based only on the currently available information. If it uses unrevealed future information, that algorithm is no longer online under the model being considered.

### 1.1. Examples of online decisions

- A cloud service receives requests and must choose a server to process them immediately.
- A cache receives page requests and must decide which page to evict.
- A transportation system receives orders over time and must dispatch vehicles.
- A data center receives jobs and must assign them to available machines.
- A user must decide whether to rent equipment or buy equipment when the usage duration is unknown.
- A data stream filter must update statistics without storing the entire history.

The common point is that data arrives incrementally and the current decision can affect the remaining choices.

## 2. Offline algorithms and the optimal offline solution

An offline algorithm is assumed to know the entire sequence \(\sigma\) before making a plan. It can reorder processing, choose when to act, or schedule based on the future, as long as it still obeys the problem's constraints.

Let:

- \(A(\sigma)\): the cost of online algorithm \(A\) on sequence \(\sigma\).
- \(OPT(\sigma)\): the minimum cost of an offline algorithm that knows the entire \(\sigma\).

The two algorithms must be compared on the same sequence and under the same resource model. If the offline algorithm is allowed to use more machines, know different information, or ignore a constraint, the comparison will be unfair unless that difference is explicitly described.

### 2.1. Why is a benchmark needed?

In an online environment, there does not always exist a single best action at the current moment. Renting today may save money if demand ends early, whereas buying immediately may be cheaper if demand lasts long. Keeping a page in the cache may be useful in the future, but we do not yet know which page will be requested next.

Comparing with \(OPT\) helps quantify the cost paid due to the lack of future information. This is a theoretical benchmark; it does not mean a real system can run \(OPT\).

## 3. Competitive ratio

For a cost-minimization problem, algorithm \(A\) is \(c\)-competitive if there exists an additive constant \(\beta\ge0\), independent of the input sequence, such that:

\[
\boxed{
A(\sigma)\le c\cdot OPT(\sigma)+\beta
}
\]

for all valid sequences \(\sigma\).

The constant \(c\) is called the competitive ratio. The additive constant \(\beta\) is often needed to handle startup costs or small cases.

If the additive constant is omitted in asymptotic phrasing, we often write:

\[
\sup_{\sigma:OPT(\sigma)>0}
\frac{A(\sigma)}{OPT(\sigma)}\le c.
\]

For a benefit-maximization problem, the direction of the inequality is reversed. An algorithm with competitive ratio \(c\) under the maximization convention typically satisfies:

\[
A(\sigma)\ge c\cdot OPT(\sigma),
\]

where \(0\le c\le1\).

It must be stated clearly whether cost is being minimized or benefit is being maximized to avoid confusing the direction of the ratio.

### 3.1. A simple example

Suppose an online algorithm costs at most \(2OPT(\sigma)+5\) on every sequence. Then it is 2-competitive with an additive constant of 5.

If on a specific sequence the algorithm costs 20 while the offline optimum costs 10, the ratio on that sequence is 2. However, a single example does not prove a global competitive ratio; the inequality must be proved for all valid sequences.

### 3.2. Competitive ratio is not running time in terms of \(n\)

The competitive ratio measures decision quality relative to \(OPT\); it does not directly tell how many operations the algorithm runs in. An algorithm can:

- Have \(O(1)\) processing time per request, yet a very large competitive ratio.
- Have a good competitive ratio, yet require complex data structures and a lot of CPU time.
- Have both good processing time and a good competitive ratio.

A complete analysis needs to separate computational cost from decision quality.

## 4. Adversaries generating input sequences

To prove that an online algorithm has competitive ratio \(c\), we must consider the hardest input sequence in the model. A common line of reasoning is to construct an **adversary** that chooses inputs making the algorithm's decisions disadvantageous.

An adversary is not necessarily a malicious user. It is a mathematical tool to express that the algorithm cannot know the future in advance.

### 4.1. Fixed sequences and adaptive adversaries

There are two important models:

**Oblivious adversary:** chooses the entire input sequence before the algorithm flips coins or makes random decisions. The adversary knows the algorithm and its random distribution, but does not observe specific random outcomes to modify the sequence.

**Adaptive adversary:** can choose the next request based on the observed actions of the algorithm. This model is stronger, because the adversary can react to the state or random outcomes that have been revealed.

A randomized guarantee under an oblivious adversary does not automatically hold under an adaptive adversary. When stating the competitive ratio of a randomized algorithm, the adversary model must be specified.

### 4.2. Indistinguishable prefixes

A lower-bound technique is to construct multiple sequences that share the same prefix but have different continuations. At the common point in time, the algorithm must choose the same action because it cannot yet distinguish the futures.

Then, the adversary chooses a continuation that makes the chosen action costly. If every current choice leads to some unfavorable sequence, we obtain a lower bound for all online algorithms in the model.

## 5. The Ski Rental problem

This is the classic example of making a decision before knowing the usage duration.

A person needs to use equipment over a continuous period of time:

- Renting at a rate of 1 unit of cost per day of use.
- Buying the equipment costs \(B\) units.
- Once bought, the remaining usage time requires no rental fee.
- The total usage time \(T\) is unknown in advance and can be a real number.

The offline algorithm knows \(T\). It chooses the cheaper option:

\[
OPT(T)=\min(T,B).
\]

If \(T\le B\), renting for the entire duration costs \(T\). If \(T>B\), buying immediately costs \(B\).

### 5.1. A simple online strategy

The strategy is to rent for the first \(B\) units of time. If the equipment is still needed after that point, buy the equipment.

Cost:

\[
A(T)=
\begin{cases}
T,&T\le B,\\
2B,&T>B.
\end{cases}
\]

If \(T\le B\), the algorithm pays the exact optimal cost. If \(T>B\), the algorithm pays \(2B\), while \(OPT(T)=B\). Therefore:

\[
\boxed{A(T)\le2OPT(T).}
\]

This strategy is 2-competitive.

### 5.2. Why must we balance between renting and buying?

Buying too early can be wasteful if demand ends right afterward. Renting too long can pay rental fees exceeding the purchase price. The algorithm must choose a threshold balancing both risks.

If the rental threshold is \(t\), there are two situations:

- Demand ends before or at \(t\): renting may be a good choice.
- Demand extends past the threshold: the rent already paid plus the purchase price can be greater than \(B\).

There is no way to determine the exact ending time from the observed prefix alone.

### 5.3. Intuition for the lower bound on deterministic algorithms

In the standard ski rental model, no deterministic algorithm guarantees a ratio smaller than 2 over all usage durations.

If the algorithm buys before time \(B\), a sequence ending right after the purchase decision forces it to pay the purchase price while renting for the whole duration would still be cheaper. If the algorithm delays buying past time \(B\), a continuing sequence causes the rent already paid plus the purchase price to exceed \(2B\).

The adversary can choose the ending time to exploit the threshold that the algorithm chose. If the algorithm buys right at \(B\), a sequence continuing right after that moment makes the cost near \(2B\), while \(OPT=B\). The exact analysis is based on comparing the cost at the purchase time with the optimal cost knowing \(T\) in advance.

The result shows that 2 is not only the ratio of a simple strategy; it is also the limit of all deterministic algorithms in the standard model.

### 5.4. Randomization can improve the ratio

A randomized algorithm can choose the purchase time according to a distribution instead of a fixed threshold. In the standard continuous-time ski rental model against an oblivious adversary, the optimal expected competitive ratio is:

\[
\frac{e}{e-1}\approx1.582.
\]

The exact value depends on the time convention, when buying is allowed, and the adversary model. The main point is that randomization can reduce the worst-case expected cost, although it does not completely eliminate the lack of future information.

## 6. Online cache management (Paging)

A system has a cache holding at most \(k\) pages. When a program requests a page:

- If the page is already in the cache, a **hit** occurs, with page-loading cost 0 in the simple model.
- If the page is not present, a **fault** occurs, and the system must load the page.
- If the cache is full, a page must be chosen to evict.

The online algorithm must choose which page to evict without knowing the next request.

The offline algorithm knows the entire request sequence and can evict the page whose next use is furthest in the future (Belady's rule), achieving the optimal number of page faults in the standard paging model.

### 6.1. LRU

LRU (Least Recently Used) evicts the page that has gone unused for the longest time. The intuition is that a recently used page is likely to be used again soon.

~~~text
ON-REQUEST(page):
    if page is in cache:
        mark page as most recently used
    else:
        if cache is full:
            evict least recently used page
        load page
        mark page as most recently used
~~~

With a cache of \(k\) page frames, LRU is \(k\)-competitive in the standard paging model, possibly with an additive constant depending on the formulation.

### 6.2. Why does LRU have a bound in terms of \(k\)?

We divide the request sequence into phases, each phase being a maximal segment containing at most \(k\) distinct pages. Within one phase, LRU can fault at most \(k\) times because the phase has at most \(k\) different pages.

A phase analysis shows that the offline algorithm must also incur a number of faults proportional to the number of phases, because consecutive phases force the set of pages that need to be kept to change. Comparing LRU's fault count with \(OPT\)'s fault count leads to the ratio bound \(k\), together with an initial additive term.

The important point is that LRU has a worst-case ratio guarantee, even without knowing future requests.

### 6.3. Lower bound for paging

In the standard paging model with cache size \(k\), every deterministic online algorithm has a competitive ratio of at least \(k\) against an appropriate adaptive adversary. Therefore, LRU's bound of \(k\) is optimal in the class of deterministic algorithms under that model.

For randomized algorithms and an oblivious adversary, a better ratio can be achieved. Optimal randomized paging algorithms have an expected ratio given by the harmonic number:

\[
H_k=1+\frac12+\frac13+\cdots+\frac1k
=\Theta(\log k).
\]

This bound must not be applied if the adversary model or the definition of paging differs from the assumptions of the result.

## 7. Online Matching

Consider a bipartite graph \(G=(L,R,E)\). The vertex set \(L\) is known in advance, while vertices on the \(R\) side arrive one by one. When a vertex \(v\in R\) appears, the edges connecting \(v\) to vertices in \(L\) are revealed.

The algorithm must match \(v\) with an unmatched vertex \(u\in L\), or skip \(v\). Matching decisions are usually irrevocable.

The objective is to maximize the number of matched pairs. \(OPT\) knows all vertices on the \(R\) side and their edges before matching.

### 7.1. Simple greedy

The greedy algorithm matches a new vertex with an available neighbor if one exists. If there are no available neighbors, it skips.

The algorithm always produces a valid matching, but it may pick an important left-side vertex for the current request and thereby lose the opportunity to match a request that arrives later.

A basic greedy algorithm can only guarantee achieving at least half the size of the optimal matching:

\[
|M_{\mathrm{greedy}}|\ge\frac12|M^*|.
\]

This is a competitive ratio of \(1/2\) for the maximization problem.

### 7.2. The Ranking algorithm

Ranking improves the result by assigning a random ordering to the vertices on side \(L\) before processing requests. When a vertex \(v\) arrives, the algorithm matches it with the available neighbor that ranks highest according to the chosen order.

In the standard online bipartite matching model with an oblivious adversary, Ranking achieves the expected guarantee:

\[
\mathbb{E}[|M_{\mathrm{Ranking}}|]
\ge(1-1/e)|M^*|.
\]

The ratio \(1-1/e\) is approximately 0.632, better than greedy's guarantee of \(1/2\). The result relies on randomizing the order and the stated adversary model.

## 8. Online job scheduling

There are \(m\) identical machines. Jobs arrive one by one; job \(j\) has processing time \(p_j\) known upon arrival. The algorithm must immediately assign the job to a machine and cannot move it to another machine.

The objective is to minimize the makespan:

\[
C_{\max}=\max_{i=1,\ldots,m}L_i,
\]

where \(L_i\) is the total processing time assigned to machine \(i\).

The offline algorithm knows all \(p_j\), so it can plan a global assignment.

### 8.1. List Scheduling

List Scheduling assigns each new job to the machine currently having the smallest load:

~~~text
LIST-SCHEDULING(jobs, m):
    load[1..m] = 0

    for each arriving job j:
        i = an index with minimum load[i]
        assign j to machine i
        load[i] = load[i] + p[j]

    return max(load)
~~~

### 8.2. Proof of the competitive bound

Let \(j\) be the job that finishes last on the machine producing the makespan \(C_{\max}\). Before assigning \(j\), the load of the chosen machine is the smallest, not exceeding the average load:

\[
L_i^{\mathrm{before}}
\le\frac{\sum_{\ell\ne j}p_\ell}{m}.
\]

The total processing time of all jobs does not exceed \(mOPT\), because the optimal schedule has \(m\) machines and makespan \(OPT\). Therefore:

\[
L_i^{\mathrm{before}}
\le\frac{mOPT-p_j}{m}.
\]

After assigning job \(j\):

\[
C_{\max}
\le\frac{mOPT-p_j}{m}+p_j
=OPT+\left(1-\frac1m\right)p_j.
\]

Since an individual job cannot be longer than the optimal makespan:

\[
p_j\le OPT.
\]

It follows that:

\[
\boxed{
C_{\max}\le\left(2-\frac1m\right)OPT.
}
\]

List Scheduling is \((2-1/m)\)-competitive in the model with identical machines, processing times known upon job arrival, and no job migration.

### 8.3. When job information is incomplete

If processing times are unknown when jobs arrive, the algorithm must rely on estimates, learn from history, or use a different policy. The guarantee above no longer applies directly because it assumes \(p_j\) has been revealed.

When constructing a model, it must be clearly stated what the algorithm knows at assignment time: processing time, deadline, priority, resource requirements, or only partial information.

## 9. Why can an online algorithm not always be optimal?

The lack of future information creates a fundamental limit. Suppose two input sequences share the same prefix:

\[
(x_1,\ldots,x_t).
\]

At time \(t\), the online algorithm has the same observable state in both cases. Yet the continuation can differ:

\[
\sigma=(x_1,\ldots,x_t,y_1,\ldots)
\]

or:

\[
\sigma'=(x_1,\ldots,x_t,z_1,\ldots).
\]

If the best action for \(\sigma\) differs from the best action for \(\sigma'\), the algorithm must choose before knowing which case it is in. At least one future can make the current choice worse than the offline optimum.

This is the intuition behind competitive lower bounds. It does not say every online algorithm is bad; it says a certain amount of loss may be unavoidable in the chosen information model.

## 10. Competitive analysis with randomized algorithms

A randomized algorithm uses random bits to choose actions. For a fixed input sequence \(\sigma\), the cost becomes a random variable \(A(\sigma,R)\), where \(R\) represents the random choices.

Under an oblivious adversary, an expected guarantee has the form:

\[
\boxed{
\mathbb{E}_{R}[A(\sigma,R)]
\le c\cdot OPT(\sigma)+\beta
}
\]

for every fixed sequence \(\sigma\).

The expectation is taken only over the algorithm's randomness; the input sequence has already been fixed before the random outcome is known.

### 10.1. Do not confuse expectation with a per-run guarantee

An algorithm with good expected cost can still have some very expensive runs. If the system needs per-request latency bounds, high-probability guarantees or worst-case bounds are additionally needed.

For example, the statement:

\[
\mathbb{E}[A(\sigma,R)]\le2OPT(\sigma)
\]

does not mean:

\[
A(\sigma,R)\le2OPT(\sigma)
\]

for all random outcomes \(R\).

### 10.2. Adaptive adversaries and order of randomization

If the adversary can observe the random decision and then choose the next request, the input distribution will depend on the algorithm's actions. In that case, the expectation must be defined according to this interactive game.

An algorithm proved \(c\)-competitive against an oblivious adversary may not achieve the same ratio against an adaptive adversary. The adversary model is part of the theorem, not a minor detail.

## 11. Yao's principle and lower bounds for randomized algorithms

Yao's principle is a tool for proving lower bounds for randomized algorithms by analyzing deterministic algorithms over an input distribution.

The idea in intuitive form:

1. Choose a distribution \(D\) over valid input sequences.
2. Consider all deterministic algorithms.
3. Prove that under \(D\), each deterministic algorithm has expected cost at least some level relative to \(OPT\).
4. Deduce that every randomized algorithm also has an input sequence on which its expected cost cannot be lower than the corresponding bound, under the oblivious adversary model and the theorem's conditions.

The reason is that a randomized algorithm can be viewed as choosing a deterministic algorithm from a distribution over deterministic algorithms. If every deterministic algorithm has large expected cost under \(D\), mixing them randomly cannot make the expected cost lower than that bound.

Yao's principle does not say that picking any arbitrary random dataset immediately yields a lower bound. The distribution must be constructed and proved to fit the model.

## 12. Amortized analysis and competitive analysis

Both techniques examine a sequence of operations, but they answer different questions.

**Amortized analysis** distributes the cost of expensive operations across many operations in the same sequence. It is commonly used to prove the total cost of a data structure or algorithm after \(n\) operations.

**Competitive analysis** compares the total cost of an online algorithm with the cost of the optimal offline solution on the same input sequence.

For example, resizing a dynamic array may cost \(O(n)\), but if the capacity is doubled, the amortized cost per insertion is \(O(1)\). This is amortized analysis of the insertion operation.

If that structure is used in an online algorithm, we still need to compare the algorithm's decisions against \(OPT\) to obtain a competitive ratio. A small amortized cost does not by itself prove a good competitive ratio.

### 12.1. Using a potential function to compare with OPT

The two ideas can be combined using a potential function \(\Phi_t\) describing the relative state between the online algorithm and \(OPT\).

Suppose the actual cost of the algorithm at step \(t\) is \(c_t\). Define the amortized cost:

\[
\widehat c_t=c_t+\Phi_t-\Phi_{t-1}.
\]

Summing over \(n\) steps:

\[
\sum_{t=1}^{n}c_t
=\sum_{t=1}^{n}\widehat c_t+\Phi_0-\Phi_n.
\]

If \(\Phi_n\ge0\), we have:

\[
\sum_{t=1}^{n}c_t
\le\sum_{t=1}^{n}\widehat c_t+\Phi_0.
\]

In competitive analysis, we try to prove at each step:

\[
\widehat c_t
\le c\cdot c_t^{OPT},
\]

where \(c_t^{OPT}\) is the cost of the optimal adversary at the corresponding step. Summing up:

\[
\boxed{
A(\sigma)\le c\cdot OPT(\sigma)+\Phi_0.
}
\]

This is how a potential function is used to prove a competitive ratio. Choosing an appropriate \(\Phi\) is usually the hardest part.

## 13. Guarantees over input sequences and input distributions

An algorithm can be evaluated under several models:

- **Worst-case competitive:** the inequality holds for every valid sequence.
- **Expected competitive:** expectation over the algorithm's randomness on each fixed sequence.
- **Average-case:** expectation over a specified input distribution.
- **High-probability:** the probability that cost exceeds a threshold is bounded.

These models must not be substituted for one another. An algorithm with a good worst-case competitive ratio does not need distributional assumptions. An average-case algorithm may perform well on common data but poorly against adversarial sequences.

If the data source comes from users who can manipulate inputs, worst-case or adaptive-adversary analysis is often important. If the data is generated by a stable statistical process and the model can be justified, average-case analysis may provide more realistic predictions.

## 14. Limits when decisions can be undone

Many classical online definitions assume actions are irrevocable. However, some systems allow adjustments:

- Migrating a job to another machine.
- Changing pages in a cache.
- Canceling and rebooking a reservation.
- Rerouting a request to another service.
- Unmatching a pair and rematching.

The ability to revise decisions is called recourse. Recourse can improve solution quality, but the cost of changes must be accounted for:

- Time to migrate or copy data.
- Service disruption.
- Cancellation and rebooking costs.
- Risk of losing consistency.
- Maximum number of allowed changes.

A model allowing recourse cannot be directly compared with a model disallowing it without accounting for these costs.

## 15. Resource augmentation

In some analyses, the online algorithm is given extra resources compared to \(OPT\), such as:

- A larger cache.
- Faster processors.
- More machines.
- Higher bandwidth.
- Additional processing time or memory capacity.

This is **resource augmentation**. The goal is to see how much extra resource is needed for the online algorithm to achieve near-optimal quality.

For example, a scheduling algorithm may achieve a better competitive makespan if given machines that are faster by a small factor. A cache algorithm may reduce faults significantly if given a few extra page frames.

When reporting results, it must be clearly stated where the resources of the algorithm and \(OPT\) differ. The competitive ratio is meaningful when the benchmark is defined consistently.

## 16. Online algorithms and streaming algorithms

Online algorithms and streaming algorithms are related but not identical.

**Online algorithms** focus on decisions made as input arrives incrementally. Actions may be irrevocable, and quality is usually measured by the competitive ratio.

**Streaming algorithms** focus on processing large streams with small memory, typically allowed only one or a few passes. They maintain a small summary or state to answer queries about the entire stream.

For example:

- A scheduler assigning each arriving job to a machine is an online problem.
- An algorithm estimating the number of distinct elements using a sketch is a streaming problem.
- A system can be both streaming and online if it reads in one pass and must decide an action as each record arrives.

Streaming evaluation typically focuses on memory, number of passes, and approximation error. Online evaluation typically focuses on decision quality compared to \(OPT\). An algorithm may need both types of analysis.

## 17. Correctness in an online environment

An online algorithm must still satisfy its functional specification. Every decision must preserve the system's invariants.

For example:

- A matching algorithm must not match one vertex with two other vertices.
- A cache manager must not exceed \(k\) page frames.
- A scheduler must not assign one job to two machines if the model requires a single execution instance.
- A reservation algorithm must not grant the same exclusive resource to two clients.

Competitive analysis is meaningful only if the algorithm always produces feasible solutions. An algorithm with a good cost ratio that violates constraints is not a valid solution.

## 18. When is online analysis useful?

Online analysis is appropriate when:

- It is not possible to store the entire input before deciding.
- Data arrives continuously or has real-time latency constraints.
- The current decision changes the remaining resources.
- Future information cannot be reliably predicted.
- One wants to quantify the loss caused by the lack of future information.
- One needs to prove limits that every online algorithm must obey.

Some application areas:

| Domain | Online decision | Cost to evaluate |
|---|---|---|
| Cloud scheduling | Assign jobs to machines | Makespan, latency, energy |
| Cache | Choose page to evict | Page faults, I/O |
| Transportation | Match orders with vehicles | Distance, delivery time |
| Matching | Match newly arriving vertex | Number of matched pairs |
| Capacity management | Rent or buy resources | Total cost |
| Streaming | Update stream summary | Memory and error |

## 19. Limitations of the competitive ratio

The competitive ratio is a powerful tool, but it has several limitations:

1. **The adversary may be too strong compared to reality.** Worst-case sequences may be very rare or never appear in operational environments.
2. **OPT may be an unachievable benchmark.** It knows the future and can sometimes use information that real systems do not have.
3. **Ratios ignore absolute scale.** A ratio of 2 between very small costs may matter less than a ratio of 1.1 between huge costs.
4. **Additive constants can matter.** For short sequences, startup costs can dominate.
5. **The cost model may lack realism.** Bandwidth, latency, data movement, and failures may be ignored.
6. **Adaptive and oblivious adversaries yield different results.** Ratios cannot be compared if the adversary models differ.
7. **A good ratio does not guarantee fairness among users.** An algorithm may optimize total cost while causing high latency for one group of requests.

Therefore, competitive analysis should be combined with empirical measurement, data distribution modeling, and operational objectives.

## 20. Combining proofs with experiments

To evaluate an online algorithm in a real system, one should:

1. Clearly define the information the algorithm sees at each point in time.
2. Identify which decisions can be undone and the recourse cost.
3. Choose the cost model: total cost, makespan, page faults, latency, or benefit.
4. Define \(OPT\) with the same constraints and resources.
5. Prove competitive bounds or lower bounds in the theoretical model.
6. Create representative test sequences and intentional adversarial sequences.
7. Measure decision quality, CPU time, memory, and latency.
8. Test sensitivity to changes in distribution, load, and user behavior.
9. If randomized, record the seed, number of repetitions, and result distribution.
10. State the limitations of the model when transferring conclusions to deployment.

It is advisable to report the ratio against a practical baseline, such as the current policy, alongside the theoretical \(OPT\). That helps clarify both the theoretical limits and the improvements achievable in practice.

## 21. Comprehensive example: choosing a service cache policy

A service has a \(k\)-page cache. Requests arrive continuously from many users. We are considering LRU and an access-frequency-based policy.

**LRU** updates recency on every request and evicts the least recently used page. It has a \(k\)-competitive guarantee in the standard paging model.

**The frequency policy** keeps pages that are frequently requested within a historical window. It can suit a stable distribution, but tends to react slowly when the workload shifts abruptly.

Evaluation procedure:

- Define one page request as the unit of input.
- Define the cost of one cache miss.
- Define \(OPT\) as the policy knowing the entire sequence but having the same cache size.
- Compare fault counts on real traces, phased sequences, and adversarial sequences.
- Measure page-loading latency and the impact of out-of-cache I/O.
- Check whether one user generating many requests can skew the frequency policy.

LRU has a clear theoretical guarantee; the frequency policy may perform well on a specific distribution. The final choice depends on worst-case requirements, workload stability, and implementation cost.

## 22. Common mistakes

- **Using future information when describing an online algorithm.** Decisions must rely on the seen prefix.
- **Comparing against an \(OPT\) without the same constraints.** The offline benchmark must have the same resources and problem conditions, unless resource augmentation is explicitly stated.
- **Confusing the competitive ratio with running-time Big-O.** One quantity measures decision quality, the other measures computational cost growth.
- **Failing to state whether the problem is minimization or maximization.** The direction of the inequality differs.
- **Ignoring the additive constant.** Startup costs can dominate short sequences.
- **Using an oblivious-adversary bound for an adaptive adversary.** The adversary model is part of the result.
- **Interpreting expectation as a per-run guarantee.** Randomized algorithms can have heavy cost distribution tails.
- **Assuming randomization always improves every model.** Input distribution and adversary must be specified.
- **Confusing amortized analysis with competitive analysis.** Total amortized cost of a data structure does not yet compare against \(OPT\).
- **Forgetting to check feasibility.** A good ratio cannot save an algorithm that violates constraints.
- **Ignoring the cost of changing decisions.** Recourse can cost the system time and resources.
- **Testing only average data.** Hard sequences, phase shifts, and extreme load scenarios must also be tested.
- **Treating \(OPT\) as a deployable policy.** It is usually only a theoretical benchmark that knows the future.
- **Ignoring the algorithm's processing time.** Good decisions computed too slowly still fail online requirements.

## 23. Procedure for analyzing an online algorithm

When analyzing an online algorithm, follow these steps:

1. Define the input sequence and when each element is revealed.
2. List the information the algorithm knows at each moment.
3. Identify state, actions, and irrevocable decisions.
4. Identify the feasibility constraints that must be maintained after each step.
5. Define the cost function and the optimal offline solution \(OPT\).
6. Choose the adversary model: fixed, adaptive, or distributional.
7. Find a strategy and prove a competitive bound.
8. Find adversarial sequences to test lower bounds or limits.
9. If randomized, define the random variables and expectation.
10. Separate computational cost from decision quality.
11. Evaluate recourse, resource augmentation, and practical constraints.
12. Test on representative data, phase-changing data, and adversarial data.

## 24. Self-check exercises

**Question 1.** What makes an algorithm online?

**Answer:** It receives input incrementally and must decide based on the information that has already arrived, without knowing the future part.

**Question 2.** For a minimization problem, what form does the \(c\)-competitive condition take?

**Answer:** \(A(\sigma)\le c\cdot OPT(\sigma)+\beta\) for all valid sequences and an additive constant \(\beta\).

**Question 3.** What ratio does the strategy of renting for at most \(B\) units of time and then buying achieve in ski rental?

**Answer:** At most 2 compared to the offline solution that knows the usage duration in advance.

**Question 4.** Which page does LRU evict?

**Answer:** The page that has not been used for the longest time.

**Question 5.** Why is Ranking better than greedy in standard online bipartite matching?

**Answer:** It uses a random order of the vertices on the known side to reduce the risk of consuming early those vertices needed for later-arriving requests; the expected guarantee is \(1-1/e\) against an oblivious adversary.

**Question 6.** Which machine does List Scheduling assign a new job to?

**Answer:** The machine with the smallest current total load; in the standard model, the makespan is at most \((2-1/m)OPT\).

**Question 7.** Does the expected competitive ratio guarantee every single run?

**Answer:** No. It bounds the expectation over randomness, not every random outcome.

**Question 8.** How does amortized analysis differ from competitive analysis?

**Answer:** Amortized analysis bounds the total cost of a sequence of operations; competitive analysis compares the cost of an online algorithm with \(OPT\), which knows the entire sequence in advance.

---

An online algorithm must act while knowing only a prefix of the input, so it generally cannot achieve the offline optimal solution on every sequence. Competitive analysis quantifies the difference via the inequality \(A(\sigma)\le c\,OPT(\sigma)+\beta\) for minimization problems, while also requiring specification of the adversary model and source of randomness. Ski rental illustrates the ratio 2 of the rent-then-buy strategy; paging shows that LRU is \(k\)-competitive; online matching and scheduling illustrate different guarantees depending on the model. Amortized analysis can assist proofs but does not replace comparison against \(OPT\). In practice, worst-case proofs should be combined with empirical data, computational cost, revocability, and system resource limits.
