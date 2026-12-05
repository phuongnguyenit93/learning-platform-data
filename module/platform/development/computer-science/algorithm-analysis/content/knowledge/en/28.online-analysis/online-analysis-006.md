# Ski-rental problem and waiting-versus-committing tradeoffs

In the COMPUTER_SCIENCE_ALGORITHM_ANALYSIS module, we analyze correctness, time, and memory of algorithms using asymptotic notation, loops, recurrence relations, amortized analysis, and probability. The content also includes lower bounds, hardness, parallel algorithms, I/O cost, and empirical measurement to evaluate solutions by input scale.

This lesson belongs to the **Online Analysis** chapter. Many algorithmic decisions must be made without knowing the entire future data. A system can choose to rent resources per unit of time or pre-purchase a long-term usage right; a cache can retain data or evict it; a service can pay small recurring costs or commit a large sum upfront. The common thread is that the current decision affects future costs, while the ending time or future demand is unknown.

The *ski-rental problem* is the standard model for studying this trade-off. One can rent at a low price per day or buy at a high price once. If the usage duration is known in advance, the optimal decision is very simple. However, in an online setting, the algorithm must decide without knowing how long the user will still need the service.

This lesson develops the threshold strategy, analyzes the competitive ratio, proves the limit of all deterministic strategies, and introduces the benefit of randomization. The model also helps analyze waiting for more information before making a hard-to-reverse commitment.

## 1. The ski-rental problem model

Suppose a person needs to use equipment or a service for a time duration T, but T is unknown in advance.

There are two options:

- **Rent:** pay r units of cost for each unit of usage time.
- **Buy:** pay B units of cost once to obtain usage rights for the remaining duration.

Basic assumptions:

1. B > 0 and r > 0.
2. Renting can start immediately, with no deposit or startup fee.
3. Buying is an irrevocable decision and allows using without further fees during the period considered.
4. There is no resale value or maintenance cost.
5. Demand ends at time T, yet the algorithm does not know T at the start.
6. Renting and buying provide the same level of service.

The assumptions make the model clear. When applying to real contracts, taxes, cancellation fees, discounts, minimum terms, and residual value must be added.

### 1.1. Standard case

For simplicity, first set r = 1, i.e., renting costs one unit per day. Buying costs B.

If T is known in advance:

- When T < B, renting the whole time costs T, cheaper than buying.
- When T > B, buying immediately costs B, cheaper than renting.
- When T = B, the two options have the same cost.

The algorithm knowing the future (*offline optimum*) has cost:

\[
\boxed{\operatorname{OPT}(T)=\min(T,B)}
\]

If a general rental rate r is used:

\[
\boxed{\operatorname{OPT}(T)=\min(rT,B)}
\]

This is the benchmark for all online algorithms.

### 1.2. Why is the decision difficult?

At the beginning, the algorithm does not know whether T will be very short or very long.

- Buy immediately: if demand ends early, the amount B is wasted.
- Rent forever: if demand lasts long, total rent far exceeds the purchase price.
- Wait a while and then buy: reduces the risk of buying too early, yet may still have paid significant rent.

No single fixed choice is always optimal for all T. The algorithm needs a decision rule balancing the cost of waiting and the cost of committing.

### 1.3. Online information and irrevocable decisions

The algorithm observes that demand still exists at elapsed time points. It is not allowed to see the future. Not having received a termination notice does not mean knowing how much longer demand will last.

Every decision to rent for an additional period increases the cost already paid. The decision to buy turns future rental payments into avoidable sunk costs, yet requires paying B immediately.

This is an example of an online problem: inputs or events arrive incrementally, and the algorithm must act before knowing the entire event sequence.

## 2. Cost of an online strategy

A deterministic strategy can be described by the time τ at which it decides to buy.

- If demand ends no later than τ, the algorithm only rents.
- If demand still exists after τ, the algorithm buys at τ.
- After buying, no further rent is paid in the basic model.

With rental rate r per unit of time, the cost of the strategy buying at τ when actual usage duration is T:

\[
C_\tau(T)=
\begin{cases}
    rT, & T\leq\tau,\\
    r\tau+B, & T>\tau.
\end{cases}
\]

If demand ends right at T = τ, the convention is that it ends before the purchase operation; the algorithm only buys when demand still exists after τ. This boundary convention makes clear that at T = τ, the cost is rτ and equals the offline cost when τ = B/r.

### 2.1. Competitive ratio

The *competitive ratio* compares the cost of the online algorithm with the optimal cost knowing T in advance:

\[
R_\tau(T)=\frac{C_\tau(T)}{\operatorname{OPT}(T)}
\]

For a deterministic strategy, the worst-case competitive ratio is:

\[
\operatorname{CR}(\tau)
=\sup_{T>0}R_\tau(T)
\]

The closer the ratio is to 1, the closer the algorithm is to the offline optimum across all durations. A ratio of 2 means that for all T, the online cost does not exceed twice the optimal cost.

The competitive ratio measures quality in the most disadvantageous case. It is not the average cost over a specific distribution of T.

### 2.2. Two different evaluation approaches

A strategy may have low expected cost on common workloads yet a high worst-case competitive ratio. Conversely, a strategy with a good competitive ratio may not be the cheapest option on a specific demand distribution.

The goal must be identified:
- Want to guarantee no input makes cost exceed a certain factor: use competitive analysis.
- Know or assume a duration distribution: can minimize expected cost under that distribution.
- Have a forecast with uncertainty: can combine the forecast with a worst-case protection mechanism.

One should not call a strategy "optimal" without stating the optimality criterion.

## 3. Threshold strategy: rent until rent equals purchase price

A natural idea is to rent while total rent is still below B. When cumulative rent reaches the purchase price, buy.

The time threshold is:

\[
\boxed{\tau^*=\frac Br}
\]

With r = 1, the threshold is B units of time.

Algorithm:

~~~text
RENT-OR-BUY(B, r):
    threshold = B / r
    rented_time = 0

    while service_is_needed:
        if rented_time < threshold:
            rent for the next time unit
            rented_time += one time unit
        else:
            buy
            continue using the service

    stop
~~~

In the continuous-time model, the algorithm rents until τ* and then buys if demand still exists. In the per-day model, a threshold rounding rule and purchase timing must be defined, as in the discrete variant section later.

### 3.1. Analysis when demand ends early

If T ≤ τ*, the algorithm has not bought. Cost:

\[
C(T)=rT
\]

Because \(rT\leq B\), offline also chooses to rent:

\[
\operatorname{OPT}(T)=rT
\]

Therefore:

\[
R(T)=1
\]

The algorithm is completely optimal in the case where demand ends before the threshold.

### 3.2. Analysis when demand continues

If T > τ*, the algorithm has rented for τ* units of time and then bought:

\[
C(T)=r\tau^*+B
\]

Substituting \(\tau^*=B/r\):

\[
C(T)=r\frac Br+B=2B
\]

Because T > τ*, offline's immediate purchase cost is no greater than renting the whole way:

\[
\operatorname{OPT}(T)=B
\]

Hence:

\[
R(T)=\frac{2B}{B}=2
\]

### 3.3. Competitive guarantee

Combining both cases:

\[
\boxed{C(T)\leq2\operatorname{OPT}(T)\quad\forall T>0}
\]

The strategy of renting until rent equals the purchase price has a competitive ratio of at most 2.

This does not say it always pays double. If T ≤ τ*, the ratio equals 1. Ratio 2 only appears at durations long enough that the algorithm rented up to the threshold and then still had to pay the purchase price.

## 4. Numerical example for the threshold strategy

Suppose rental rate r = 10 currency units per day and purchase price B = 300.

Threshold:

\[
\tau^*=\frac{300}{10}=30\text{ days}
\]

### 4.1. Demand lasting 12 days

Rent 12 days:

\[
C=10\cdot12=120
\]

Offline also rents because 120 < 300:

\[
\operatorname{OPT}=120
\]

Competitive ratio equals 1.

### 4.2. Demand lasting exactly 30 days

Renting 30 days costs:

\[
C=10\cdot30=300
\]

Offline can rent or buy, both costing 300. Ratio equals 1.

If an implementation rule buys right at the 30-day mark, one must agree on whether the 30th day's rent has already been charged. The continuous model avoids ambiguity by specifying the exact transition moment.

### 4.3. Demand lasting 45 days

Rent 30 days, then buy:

\[
C=10\cdot30+300=600
\]

Offline buys immediately:

\[
\operatorname{OPT}=300
\]

Ratio equals 2.

### 4.4. Demand lasting very long

Whether T is 100 days, 1,000 days, or longer, the algorithm only pays:

\[
C=300+300=600
\]

After buying, increased usage duration does not increase cost in the basic model. The ratio remains equal to 2.

### 4.5. Summary table

| Duration T | Online decision | Online cost | OPT | Ratio |
|---:|---|---:|---:|---:|
| 5 days | Rent | 50 | 50 | 1 |
| 12 days | Rent | 120 | 120 | 1 |
| 29 days | Rent | 290 | 290 | 1 |
| 30 days | Rent until threshold | 300 | 300 | 1 |
| 45 days | Rent 30 days, buy | 600 | 300 | 2 |
| 100 days | Rent 30 days, buy | 600 | 300 | 2 |

The key point is that the strategy does not need to predict T accurately. It only uses cumulative cost and a threshold determined from B, r.

## 5. Proof that every deterministic strategy has limit 2

We have constructed a strategy with ratio at most 2. To know whether one can do better with another deterministic strategy, a lower bound must be proved.

Consider an arbitrary deterministic algorithm. If the algorithm never buys, an adversary can extend demand arbitrarily. Then rent grows without bound while OPT = B, so the competitive ratio is unbounded.

Therefore, the algorithm must have a finite purchase time τ.

Set the break-even threshold:

\[
\tau^*=\frac Br
\]

We consider two cases.

### 5.1. Algorithm buys before the threshold

If \(\tau<\tau^*\), consider a duration T greater than τ by a very small amount ε:

\[
T=\tau+\varepsilon<\tau^*
\]

The algorithm has already bought, so its cost is:

\[
C=r\tau+B
\]

Yet because T < τ*, offline only rents:

\[
\operatorname{OPT}=r(\tau+\varepsilon)
\]

Ratio:

\[
R=
\frac{r\tau+B}{r(\tau+\varepsilon)}
\]

As ε approaches 0:

\[
R\longrightarrow
\frac{r\tau+B}{r\tau}
=1+\frac{B}{r\tau}
\]

Since \(\tau< B/r\), we have:

\[
1+\frac{B}{r\tau}>2
\]

Thus, a strategy buying before the threshold can have its ratio pushed above 2 by a duration ending right after the purchase time.

### 5.2. Algorithm waits until or after the threshold

If \(\tau\geq\tau^*\), consider a duration T greater than τ by a small amount. The algorithm has rented for τ units of time and then bought:

\[
C=r\tau+B
\]

Offline buys immediately because T > τ ≥ τ*:

\[
\operatorname{OPT}=B
\]

Therefore:

\[
R=\frac{r\tau+B}{B}
=1+\frac{r\tau}{B}\geq2
\]

### 5.3. Lower-bound conclusion

Every deterministic strategy can face a duration T making the competitive ratio at least 2, or have an unbounded ratio if it does not buy.

Combining with the threshold strategy achieving ratio at most 2:

\[
\boxed{\operatorname{CR}_{\mathrm{det}}^*=2}
\]

Therefore, 2 is the optimal competitive ratio of the ski-rental problem in the basic continuous model for deterministic algorithms.

The argument uses an adversary choosing the duration after knowing the deterministic strategy. It does not mean the adversary sees the private randomness of a randomized algorithm; that case requires a different analysis model.

## 6. Randomization: not buying at a fixed threshold

A deterministic strategy always buys at the same time τ*. An adversary knowing the strategy can choose T right after the purchase time, forcing the algorithm to pay both rent and the purchase price.

Randomization varies the purchase time across runs. The adversary does not know the specific random outcome when choosing duration T in the *oblivious adversary* model.

We consider the continuous-time model and choose the purchase time X according to the distribution:

\[
f(x)=\frac{e^{x/\tau^*}}{\tau^*(e-1)},
\qquad 0\leq x\leq\tau^*
\]

The density is 0 outside this interval. Cumulative distribution function:

\[
F(x)=\frac{e^{x/\tau^*}-1}{e-1}
\quad (0\leq x\leq\tau^*)
\]

Algorithm:
- Randomly choose X according to the distribution above.
- Rent until X if demand still exists.
- If demand remains at X, buy.
- If demand ends before X, pay only rent up to the ending time.

### 6.1. Expected cost when T does not exceed the threshold

For T ≤ τ*, there are two possibilities:

- X < T: the algorithm rents for X units of time and then buys, cost rX+B.
- X ≥ T: demand ends before buying, cost rT.

Therefore:

\[
\mathbb E[C(T)]
=\int_0^T(rx+B)f(x)\,dx
+rT(1-F(T))
\]

Substituting density f and distribution function F, or differentiating with respect to T, we get:

\[
\frac{d}{dT}\mathbb E[C(T)]
=Bf(T)+r(1-F(T))
\]

Since B = rτ*:

\[
Bf(T)
=\frac{r e^{T/\tau^*}}{e-1}
\]

and:

\[
r(1-F(T))
=\frac{r(e-e^{T/\tau^*})}{e-1}
\]

Adding the two expressions:

\[
\frac{d}{dT}\mathbb E[C(T)]
=\frac{re}{e-1}
\]

Expected cost equals 0 at T = 0, so:

\[
\boxed{
\mathbb E[C(T)]=\frac{e}{e-1}rT
\quad\text{when }T\leq\tau^*
}
\]

Offline rents at cost rT, so the expected ratio is e/(e−1).

### 6.2. Expected cost when T is greater than the threshold

If T ≥ τ*, every purchase time X is no greater than T. The algorithm is guaranteed to buy before demand ends. Expected cost does not increase with T:

\[
\mathbb E[C(T)]
=\mathbb E[C(\tau^*)]
=\frac{e}{e-1}r\tau^*
=\frac{e}{e-1}B
\]

Offline buys at cost B. The ratio remains:

\[
\frac{\mathbb E[C(T)]}{\operatorname{OPT}(T)}
=\frac{e}{e-1}
\]

### 6.3. Randomization result

In the standard continuous model with an oblivious adversary, the strategy above achieves:

\[
\boxed{
\operatorname{CR}_{\mathrm{rand}}
=\frac{e}{e-1}\approx1.582
}
\]

This is an expected competitive ratio; a specific run can still pay a cost higher than this ratio. The result does not mean the randomized algorithm is always cheaper than the deterministic strategy for every T and every seed.

Randomization improves the expected worst-case guarantee by spreading out the commitment time, instead of letting a fixed purchase time become a target for the adversary.

## 7. Discrete per-day model

In practice, rent is often charged per day, month, or turn. When time is an integer, the threshold may not be divisible by the rental unit.

Suppose renting costs r per day and buying costs B. Let:

\[
K=\left\lceil\frac Br\right\rceil
\]

be the maximum number of rental days before switching to buying under a discrete rule. If the algorithm rents K days and buys at the start of the next day, the cost when demand lasts longer than K days is:

\[
C=rK+B
\]

Since \(rK<B+r\), we have:

\[
C<2B+r
\]

The ratio can be bounded by an expression near 2, yet with an additional error due to one rental unit. If B/r is an integer and the switching time is placed precisely after K rental units, we obtain the exact bound of 2 under the corresponding time convention.

### 7.1. Billing timing must be agreed upon

A contract billing at start-of-day, end-of-day, or every 24-hour interval can produce different outcomes right at the threshold.

For example, if one day's rent is charged right at the start of the day, the algorithm needs to decide whether to buy before or after the next charge. One should not apply continuous-time formulas and ignore rounding fees.

### 7.2. Rental fees can vary

If rental rate r(t) varies over time, total rent up to time τ is:

\[
R(\tau)=\int_0^\tau r(t)\,dt
\]

In an undiscounted continuous model, the commitment time can be chosen when cumulative rental cost reaches B:

\[
R(\tau)=B
\]

If rental rates are non-negative and the cumulative sum grows continuously, the threshold can be determined by finding the first time reaching B. If total rental cost never reaches B, the strategy can keep renting; one should check whether there is a finite bound on duration or future value.

If rental rates vary seasonally, have startup fees, or have discounts, merely using a fixed time B/r may no longer be valid.

## 8. Waiting-versus-committing trade-offs

The ski-rental problem is a concrete example of a broader principle: waiting creates more information yet also accumulates cost; committing early reduces future costs yet risks investing in short-lived demand.

### 8.1. Two types of costs

**Cost of waiting:**
- Rent already paid.
- Missed savings opportunities.
- Delay while lacking long-term usage rights.
- Risk of rising rental prices or resource exhaustion.

**Cost of committing:**
- Upfront purchase or setup fee.
- Cost of capital and opportunity cost.
- Cancellation fees or switching costs.
- Risk that the purchased resource is not used long enough.

An online strategy needs to balance both cost groups based on available information.

### 8.2. Threshold rule as a stopping policy

The purchase decision can be viewed as a stopping problem. At each point in time, the algorithm chooses:
- Continue waiting and pay the rental cost for the next interval.
- Stop waiting, make the commitment, and no longer pay rent in the model.

The threshold B/r is the time when total rent already equals purchase cost. Before the threshold, renting further can still be reasonable because total rent is still below B. After the threshold, continuing to rent makes cumulative cost exceed purchase cost.

In the basic model, the threshold does not depend on history other than total rental time because the rental price is fixed and there is no other new information.

### 8.3. Sunk costs and future decisions

Rent already paid is a sunk cost: it cannot be recovered by buying today. The decision at the current moment should compare the future costs of options, not try to "recover" money already paid.

Even so, in the ski-rental problem, total elapsed rental time still matters because it tells how close the algorithm has come to the commitment threshold. We do not buy to make up for old rent; we buy to avoid continuing to pay rent in the future.

### 8.4. Commitment may not be completely irrevocable

A contract may be resold, canceled, or transferred. If there is a salvage value S or exit fee F, the effective cost of committing can change. In that case, the OPT model and algorithm cost must be modified.

One must not use the standard ski-rental ratio-2 result if the purchase decision has resale value or payments vary over time without re-proving it.

## 9. Applications in computer systems

### 9.1. Renting cloud servers by the hour vs. buying servers

A development team can:
- Rent cloud servers by the hour at price r.
- Buy or reserve long-term resources at an equivalent cost B.

The demand duration of a workload is unknown in advance. Flexible renting avoids committing for a short job; buying or reserving is beneficial if the workload lasts long.

The ski-rental model is an initial approximation. Real contracts may have term discounts, operational costs, resale ability, autoscaling, and multiple machine types. These factors must be incorporated into the model if they affect decisions.

### 9.2. Recomputing vs. caching results

A system can recompute a result at cost c per query or store the result in a cache with setup cost B and maintenance cost.

If the number of future queries is unknown:
- Recomputing each time is like renting.
- Caching is like buying.
- Waiting until cumulative recomputation cost is large enough and then caching.

In cases where the cache has limited capacity, multiple competing keys, and possible evictions, the model is more complex than simple ski-rental. However, the idea of comparing recurring cost against setup cost remains useful.

### 9.3. Opening a service or initializing a data structure

A service may incur a large initialization fee yet a small per-query cost afterward. Or an algorithm may build an expensive index to speed up future queries.

If the number of remaining queries is unknown, the decision to build an index can be modeled as rent-or-buy:
- Scanning data each time is renting.
- Building the index once is buying.
- The number of future queries is the unknown duration T.

The break-even threshold is approximately the index build cost divided by the savings per query.

### 9.4. Turning on a standby resource

A system can pay a small cost to handle load with existing resources, or spin up a standby cluster with a startup fee. If load persists, the standby cluster may be cheaper; if load disappears early, spinning up is wasteful.

Startup time, wait-time cost, shutdown cost, and SLA requirements must be determined. The decision may not be a single purchase, but rather an on/off sequence.

### 9.5. Comprehensive example

Suppose building an index takes 600 CPU seconds, while each sequential scan saves 20 seconds compared to the slower query method. The query count threshold is:

\[
q^*=\frac{600}{20}=30
\]

If there are fewer than 30 queries, building the index may not pay off under the simple model. If query count exceeds 30, the setup cost is offset by recurring savings.

This is a break-even calculation with workload information if query count is known. When query count is unknown, we return to the online problem: having to choose when to build the index without knowing when the workload ends.

## 10. Forecasts, demand distributions, and competitive analysis

Not every environment lacks future information completely. Duration forecasts, workload history, or probability distributions may exist.

### 10.1. When the distribution of T is known

If the probability distribution of T is known, one can choose purchase time τ to minimize:

\[
\mathbb E[C_\tau(T)]
\]

This is a distributionally optimal problem. The best strategy may differ from threshold B/r, because certain durations have higher occurrence probabilities than others.

For example, if almost all workloads finish within 5 days while the break-even threshold is 30 days, an early-buy strategy is unnecessary. Conversely, if almost all workloads last for years, buying early can have low expected cost.

### 10.2. Distribution-free competitive analysis

The worst-case competitive ratio does not require knowing the probability of T. It asks what cost factor a strategy guarantees for all T.

This is an advantage when distributions shift or historical data is unreliable. In return, a strategy optimal in competitive ratio may not be optimal in expectation on the current workload.

### 10.3. Forecasts with error

Suppose the system forecasts duration \(\hat T\). If the forecast is accurate, one can choose to rent or buy according to \(\hat T\). However, if the forecast is wrong, the decision can incur high cost.

One design approach is:
- Use the forecast to choose an initial commitment time.
- Bound the deviation from a safe threshold strategy.
- Track forecast error and update the policy.
- Report performance separately when the forecast is accurate and when it is wrong.

In research on online algorithms with predictions, assumptions about error must be clearly stated. A policy should not be called "guaranteed" if the guarantee holds only when the forecast is accurate.

### 10.4. Oblivious and adaptive adversaries

In randomized analysis, how the adversary chooses the input matters greatly:

- **Oblivious adversary:** chooses T without knowing the specific random outcome of the algorithm.
- **Adaptive adversary:** can observe actions or information about the random state and then decide the next step, according to the specified model.

The ratio e/(e−1) in the earlier section applies to the continuous ski-rental model against an oblivious adversary. If the adversary is allowed to adapt to randomness, it must be re-analyzed and the same result cannot be applied automatically.

## 11. Procedure for designing a rent-or-buy policy

When encountering a problem with recurring costs and commitment costs, one can follow:

1. **Identify demand:** what is being used and what event ends demand?
2. **Identify information:** what does the algorithm know at decision time, and what is unknown?
3. **Quantify rental cost:** r per unit of time or per use.
4. **Quantify commitment cost:** B, duration, setup fee, and exit cost.
5. **Determine offline optimum:** if T is known in advance, what is the cheapest option?
6. **Choose objective:** worst-case competitive ratio or expected cost under a distribution?
7. **Design threshold:** find the point where cumulative cost and commitment cost balance.
8. **Analyze cases:** demand ending before the threshold and continuing past the threshold.
9. **Prove lower bound:** check if any adversary forces every deterministic policy to suffer a certain ratio.
10. **Consider randomization:** if randomization is allowed and the adversary does not know random outcomes.
11. **Handle variants:** varying prices, discrete time, discounts, resale value, and cancellation fees.
12. **Measure empirically:** use many durations and workload distributions; record both cumulative rental cost and commitment cost.
13. **Report assumptions:** state clearly the conditions under which the competitive guarantee holds.

### 11.1. Decision table template

| Question | Value to record |
|---|---|
| Rental price per time unit | r |
| Purchase or setup price | B |
| Actual duration | T, unknown at decision time |
| Break-even threshold | B/r |
| Offline cost | min(rT, B) |
| Strategy cost | rT if not bought; rτ+B if bought |
| Objective | Competitive ratio or expected cost |
| Assumptions | Continuous/discrete time, fixed prices, no resale |

## 12. Common mistakes

**Buying immediately because total rent could be large.** When demand ends early, purchase amount B can be more expensive than renting. Unknown duration must be considered, not only the prolonged scenario.

**Renting forever because unsure demand will last.** If T is large, total rent is unbounded whereas buying has fixed cost B.

**Confusing offline optimum with an online algorithm.** OPT is allowed to know T beforehand; the online algorithm has no access to that future information.

**Using the wrong threshold.** With rental rate r and purchase price B, the time threshold is B/r, not B if r differs from 1.

**Thinking ratio 2 means always paying double.** For T before the threshold, the threshold strategy has ratio 1; 2 is a worst-case guarantee.

**Proving only the upper bound.** A strategy achieving ratio 2 does not yet prove 2 is optimal. A lower bound for all strategies in the considered class is also needed.

**Adversary choosing duration after seeing randomness.** The randomized ski-rental result stated here uses an oblivious adversary. Changing the adversary model can change the result.

**Confusing expected competitive ratio with the ratio of every run.** The ratio e/(e−1) is an expected guarantee over the algorithm's randomness, not a bound for each seed.

**Ignoring time rounding fees.** Daily or monthly contracts can create an extra rental unit upon switching.

**Ignoring resale value.** If the purchased asset can be sold or transferred, the effective commitment cost is lower than B and the model needs adjustment.

**Treating forecasts as truth.** A duration forecast can be wrong; guarantees depend on assumptions about error.

**Using competitive ratio to replace all operational objectives.** A system may need to optimize latency, SLA, cash-flow risk, or throughput; the competitive ratio measures only one criterion.

**Ignoring startup and post-purchase operating costs.** If buying still requires maintenance or fixed fees, post-commitment cost is not 0.

**Evaluating with a single duration.** A benchmark at very large T only shows one side of the trade-off; T below, near, and above the threshold must all be tested.

## 13. Self-check exercises

**Exercise 1.** With daily rent r and purchase price B, write the optimal offline cost in terms of duration T.

**Exercise 2.** Find the rent-or-buy threshold in the continuous model.

**Exercise 3.** Prove the strategy of renting up to threshold B/r has competitive ratio at most 2.

**Exercise 4.** A service rents at 8 units per hour and sells long-term usage rights for 240. How many hours is the break-even threshold?

**Exercise 5.** With r = 10, B = 300, and T = 45 days, compute the online cost of the threshold strategy and the offline cost.

**Exercise 6.** Why can a deterministic strategy buying before B/r have an adversary choose a duration right after the purchase time?

**Exercise 7.** Why does a strategy that never buys have an unbounded competitive ratio when T is unbounded?

**Exercise 8.** State the adversary assumption required to use the ratio e/(e−1) of the randomized ski-rental algorithm in the lesson.

**Exercise 9.** Distinguish competitive analysis from minimizing expected cost under a distribution of T.

**Exercise 10.** If rent is charged in integer days, why is it necessary to state the rounding rule for the purchase time?

**Exercise 11.** An index costs 900 seconds to build and saves 30 seconds per query. How many queries is the break-even threshold?

**Exercise 12.** Name three practical factors that cause the basic ski-rental model to need extension.

### Answer hints

1. \(\operatorname{OPT}(T)=\min(rT,B)\).
2. \(\tau^*=B/r\).
3. If T ≤ τ*, the algorithm rents and pays rT = OPT. If T > τ*, the algorithm pays rτ*+B = 2B, while OPT = B. Therefore C(T) ≤ 2OPT(T).
4. \(240/8=30\) hours.
5. Rent 30 days costing 300 then buy 300, total 600; offline buys immediately at cost 300.
6. The algorithm has already paid rent beforehand and then still pays B; offline can simply rent if duration ends before the threshold. The ratio approaches \(1+B/(r\tau)>2\) when duration ends right after purchase time τ < B/r.
7. Rental cost is rT growing without bound, while OPT ≤ B.
8. Oblivious adversary, choosing duration without knowing the algorithm's specific random outcome; standard continuous-time model.
9. Competitive analysis examines the worst-case ratio against OPT for all T; expected optimization requires a probability distribution of T.
10. Because rent is charged in discrete units, deciding before or after the billing tick can incur an extra day or unit of rent.
11. \(900/30=30\) queries.
12. Examples: varying rental rates, startup or cancellation fees, resale value, minimum contract terms, discounts, maintenance, and startup time.

## Conclusion

The ski-rental problem describes an online decision when balancing small recurring costs against a large commitment while not knowing when demand ends. With rental rate r and purchase price B, the deterministic strategy of renting up to threshold B/r and then buying achieves competitive ratio 2; the lower bound shows no deterministic strategy can guarantee a better ratio in the basic continuous model.

If randomization is allowed and the adversary does not observe random outcomes, the purchase time can be spread out to achieve expected ratio e/(e−1). When applying to servers, caches, or index building, setup costs, recurring costs, maintenance fees, discrete time, and workload information must be modeled accurately. Distinguish worst-case guarantees from distributional optimality, and clearly state assumptions before concluding that a waiting or committing policy is good.
