# Limitations of worst-case guarantees when predicting real workloads

Worst-case analysis answers an important question: how bad can an algorithm be on any valid input? For online algorithms, the question is usually expressed via the competitive ratio: comparing the cost of an algorithm that does not know the future with the cost of an optimal algorithm knowing the entire request sequence in advance.

A worst-case guarantee creates a verifiable bound without needing to know the input distribution. This is a major advantage when a system must operate safely against unfavorable situations. However, that bound is often determined by a very special input sequence. That sequence may be rare in normal operations, so the competitive ratio does not directly predict response time, throughput, required capacity provisioning, or average cost of real workloads.

Conversely, relying solely on an average workload or a probabilistic model also carries risks: real data can shift, exhibit bursts, show temporal correlation, or be affected by the system's own policies. A good forecast on historical data does not automatically guarantee good results when the distribution changes.

This lesson distinguishes worst-case guarantees from load prediction; explains competitive ratios, adversaries, and optimal offline benchmarks; points out limitations when using those guarantees to predict operations; and then presents ways to supplement them with probabilistic models, empirical traces, distribution tail analysis, and algorithms with predictions. The goal is to know when a worst-case guarantee is needed, when a workload model is needed, and how to combine them without conflating the two types of conclusions.

This lesson belongs to the **Online Analysis** chapter of the **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS** module. The module studies correctness, time, and memory using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. Therefore, when evaluating online algorithms, one must distinguish mathematical guarantees, workload assumptions, operational costs, and measurement results on representative data. There are no additional notes for this lesson.

## 1. Online problems and request sequences

An online algorithm receives requests over time. When processing the current request, the algorithm only knows already-observed information and its current state; it does not yet know all future requests.

Let the request sequence be:

\[
\sigma=(r_1,r_2,\ldots,r_T).
\]

After receiving \(r_t\), the algorithm chooses decision \(a_t\) based on:

\[
a_t=A(r_1,\ldots,r_t,a_1,\ldots,a_{t-1}).
\]

Decisions may be irrevocable. Examples:

- Assigning an arriving job to a server.
- Accepting or rejecting a request.
- Placing a page into a cache and evicting another page.
- Renting resources or buying fixed resources.
- Choosing a data transmission route.
- Allocating capacity before knowing subsequent traffic.

### 1.1. Online algorithms and offline algorithms

An offline algorithm is allowed to know the entire sequence \(\sigma\) before deciding. An online algorithm lacks that information.

Let:

\[
ALG(\sigma)
\]

be the cost of the online algorithm on sequence \(\sigma\), and:

\[
OPT(\sigma)
\]

be the minimum cost of a valid offline algorithm knowing that entire sequence.

\(OPT\) is a strong benchmark: it is allowed to see the future yet must still obey the problem's constraints. Therefore, \(OPT\) is not necessarily a plan directly executable in an online system.

### 1.2. Cost must be defined upfront

Depending on the problem, cost may be:

- Total job completion time.
- Makespan, i.e., the time the last machine finishes.
- Number of cache misses.
- Total resource rental or purchase cost.
- Total request latency.
- Number of rejected requests.
- Penalty from SLA violations.

A competitive ratio is meaningful only when the cost function is clearly defined. If the system cares about p99 latency yet the analysis only optimizes total number of operations, the two objectives can differ.

## 2. Worst-case guarantees and competitive ratios

For a minimization problem, algorithm \(A\) is called \(c\)-competitive if there exists an additive constant \(\beta\) such that for every valid request sequence \(\sigma\):

\[
ALG(\sigma)\le c\cdot OPT(\sigma)+\beta.
\]

Where:

- \(c\) is the competitive factor.
- \(\beta\) is the additive constant, often needed to handle short sequences or the case \(OPT=0\).
- The proposition must hold for all sequences in the specified input domain.

If \(\beta=0\) and \(OPT(\sigma)>0\), we can write the ratio:

\[
\frac{ALG(\sigma)}{OPT(\sigma)}\le c.
\]

The worst-case competitive ratio is typically:

\[
CR(A)=\sup_{\sigma}
\frac{ALG(\sigma)}{OPT(\sigma)},
\]

with a convention handling cases of optimal cost equal to 0 according to the problem definition.

### 2.1. What does the guarantee say?

If \(A\) is 3-competitive, that means A's cost does not exceed three times the optimal offline cost on any valid sequence, ignoring or accounting separately for the additive constant per the definition.

This is a universal guarantee over sequences. It does not need to know:

- Which requests appear frequently.
- How often high load occurs.
- Which data users tend to access.
- Which sequences have high probability.
- Whether the system is at peak or off-peak hours.

### 2.2. A guarantee is not a prediction

A competitive ratio does not directly tell:

- How many requests per second the system can handle.
- Mean or p99 latency.
- How many servers need to be turned on.
- Probability of a queue exceeding a threshold.
- Average daily cost.
- When a specific request will finish.

It only compares the algorithm's cost against the offline benchmark on the same sequence.

### 2.3. Factor and additive constant

Suppose:

\[
ALG(\sigma)\le 2OPT(\sigma)+100.
\]

For a sequence with \(OPT=10\), the bound allows \(ALG\le120\), so the actual ratio can be larger than 2. For very long sequences, the constant 100 may matter less.

When reading a theorem, keep both \(c\) and \(\beta\). Writing only "2-competitive" can obscure behavior on short inputs if the additive constant is substantial.

## 3. Why are worst-case guarantees often pessimistic for real workloads?

The competitive ratio takes the supremum over all valid sequences. If even a single family of sequences causes the algorithm to approach the worst-case bound, the guarantee factor must account for that family.

### 3.1. Rare sequences can determine the factor

Suppose in operation, 99.9% of request sequences have favorable structure, yet there still exists a very unfavorable valid sequence. The worst-case guarantee must cover that rare sequence too.

As a result, the competitive factor may reflect a very rare situation, not the commonly observed cost ratio.

### 3.2. Guarantees ignore probability

Worst-case does not assign probabilities to sequences. A sequence appearing once a year and a sequence appearing millions of times both belong to the same domain of valid sequences.

This is beneficial for robustness, yet insufficient for predicting expected cost.

### 3.3. Guarantees can ignore real data structure

A real workload can have:

- Temporal locality: recent requests are likely to be repeated.
- Spatial locality: related requests appear close together.
- Skew: a small group of objects receives most of the traffic.
- Periodicity: load varies by hour or day.
- Bursts: many requests arrive in a short interval.
- Correlation: one request increases the probability of subsequent requests appearing.

General worst-case models do not exploit these characteristics unless they are introduced as formal assumptions.

### 3.4. Correct bounds that are not tight

A bound can be completely correct yet loose. For example, an algorithm may be proved \(O(n^2)\), while real workloads typically make it close to \(O(n)\). The worst-case bound remains useful to guarantee a limit, yet is not an average prediction.

One must distinguish:

- **Correct:** every valid input satisfies the bound.
- **Tight:** there exist inputs achieving the same order or near the bound.
- **Representative:** the bound describes the workload of interest well.

These three properties are not synonymous.

## 4. Adversaries in online analysis

Competitive analysis often models the input sequence as if chosen by an adversary. The adversary type affects the meaning of the guarantee.

### 4.1. Oblivious adversary

The adversary chooses the entire sequence before knowing the coin-flip outcomes of the randomized algorithm. Then the algorithm runs on the chosen sequence.

For randomized algorithms, one form of guarantee is:

\[
E[ALG(\sigma)]\le c\cdot OPT(\sigma)+\beta
\]

for every fixed sequence \(\sigma\).

Expectation is taken over the algorithm's internal randomness.

### 4.2. Adaptive adversary

The adversary can choose the next request based on observed behavior or outcomes of the algorithm. This is a stronger model in some problems.

It must be stated clearly whether the adversary observes:

- The algorithm's decisions.
- Cache state or resource allocation.
- Random outcomes.
- Response time.
- Any other internal information.

A guarantee against an oblivious adversary is not automatically a guarantee against every adaptive adversary.

### 4.3. Why does the adversary model matter?

In public systems, users or external agents may deliberately generate unfavorable load. Then worst-case or adaptive-adversary guarantees carry security and robustness significance.

In internal systems with workloads arising from stable processes, distributional models may be more useful for predicting performance. However, if users can manipulate inputs, relying solely on historical distributions is risky.

## 5. Example: the resource rent-or-buy problem

The ski rental problem is a classic example of online decision-making.

Each day equipment is needed:

- Renting equipment costs 1 unit per day.
- Buying equipment costs \(B\) units once.
- We do not know in advance how many days the equipment will be needed.

### 5.1. Online algorithm

A simple strategy is to rent for \(B-1\) days, then buy if still needed.

If demand ends before buying is required, cost equals the number of rental days. If demand continues, total rent and purchase cost does not exceed roughly \(2B\).

### 5.2. Optimal offline algorithm

Knowing the total number of days \(T\) in advance, OPT chooses:

- Rent if \(T<B\).
- Buy if \(T\ge B\).

Therefore:

\[
OPT(T)=\min(T,B).
\]

### 5.3. Competitive guarantee

The deterministic strategy above can be proved 2-competitive:

\[
ALG(T)\le 2OPT(T)
\]

under standard threshold settings and cost conventions.

### 5.4. Limitations when predicting real load

The 2-competitive guarantee is useful when there is no information about usage duration. However, if the system has accurate history showing equipment is almost always used longer than \(B\) days, an early-buy strategy can reduce average cost.

Conversely, if an abrupt change causes demand to end early, an early-buy forecast can cause waste.

Worst-case guarantees protect against bad forecasts. Workload forecasting can improve average cost when the model is reliable, yet a mechanism to limit losses when forecasting fails is needed.

## 6. Example: online job assignment to servers

There are \(m\) identical servers. Jobs arrive one by one, each with processing time \(p_j\). When a job arrives, the algorithm must immediately assign it to a server and cannot migrate it again.

The objective is to reduce makespan:

\[
C_{\max}=\max_{i=1,\ldots,m}L_i,
\]

where \(L_i\) is the total load assigned to server \(i\).

### 6.1. Greedy least-loaded

The algorithm assigns a new job to the server currently having the smallest load:

~~~text
ONLINE_LIST_SCHEDULING(jobs, m):
    load[1..m] = 0

    for each arriving job j:
        i = argmin(load[1..m])
        assign job j to machine i
        load[i] = load[i] + size(j)

    return max(load)
~~~

The algorithm does not need to know future jobs.

### 6.2. Worst-case guarantee

With identical machines and non-splittable jobs, list scheduling has the bound:

\[
C_{\max}^{ALG}
\le
\left(2-\frac1m\right)C_{\max}^{OPT}.
\]

This bound guarantees that greedy is no worse than a factor of \(2-1/m\) compared to the optimal schedule knowing all jobs in advance.

### 6.3. What the bound does not predict

The bound does not tell:

- Which server will reach the highest load on a specific day.
- How many jobs arrive during peak hours.
- Whether job sizes have a skewed distribution.
- Queueing latency under bursts.
- Whether additional standby servers need to be spun up.

To predict those quantities, models of arrival rate, job size distribution, correlation, and provisioning policy are needed.

### 6.4. Assumptions to maintain

The upper bound relies on the model of identical machines, processing time known upon job arrival, non-splittable jobs, and irrevocable assignment decisions. If machines have different speeds, memory limits, or jobs have dependencies, a different model and theorem must be used.

## 7. Worst-case, average-case, and expected cost

These three analyses answer different questions.

### 7.1. Worst-case

\[
T_{\max}(n)=\max_{x\in I_n}T(x).
\]

It considers the worst input among inputs of size \(n\), without assigning probabilities.

### 7.2. Average-case

If inputs have distribution \(D\), expected time is:

\[
E_{x\sim D}[T(x)]
=
\sum_x P_D(x)T(x).
\]

Results depend directly on \(D\). If the distribution does not represent real data, predictions can be wrong.

### 7.3. Expected competitive ratio

For randomized algorithms, one can consider:

\[
E[ALG(\sigma)]
\]

for each fixed sequence, and then compare against \(OPT(\sigma)\).

This is still a guarantee over all sequences, yet taking expectation over the algorithm's internal randomness.

### 7.4. Expectation over workload

If request sequences are generated from distribution \(D\), we can measure:

\[
E_{\sigma\sim D}[ALG(\sigma)].
\]

This is a different quantity from the worst-case competitive ratio. It describes average performance under a specific workload model.

### 7.5. Do not equate ratio of expectations with expectation of ratios

In general:

\[
\frac{E[ALG]}{E[OPT]}
\ne
E\left[\frac{ALG}{OPT}\right].
\]

The two quantities apply different weights across sequences. When reporting expected competitive ratio or average cost ratio, state the exact formula used.

## 8. Why is average load insufficient to predict queues?

A request-processing system has a finite service rate. If the arrival rate approaches the service rate, latency can grow very rapidly.

### 8.1. The M/M/1 queueing model

In the M/M/1 model:

- Requests arrive according to a Poisson process at rate \(\lambda\).
- Service time follows an exponential distribution with rate \(\mu\).
- There is one server.
- The system is stable when \(\lambda<\mu\).

Utilization:

\[
\rho=\frac{\lambda}{\mu}.
\]

Mean sojourn time in the system is:

\[
E[T]=\frac1{\mu-\lambda}.
\]

This is a result of the M/M/1 model, not a formula applicable to every workload.

### 8.2. Load approaching capacity

Suppose \(\mu=100\) requests per second.

- If \(\lambda=50\), mean sojourn time under the model is \(1/50\) second.
- If \(\lambda=90\), mean sojourn time is \(1/10\) second.
- If \(\lambda=99\), mean sojourn time is 1 second.

Arrival rate increases only modestly near capacity, yet mean sojourn time increases sharply.

### 8.3. Burstiness

Two workloads with the same average arrival rate can have different latencies:

- Workload A arrives evenly over time.
- Workload B has large bursts interspersed with quiet periods.

Identical average load does not mean identical queue lengths, p95, or p99. One must examine inter-arrival time distributions, correlation, and variability.

### 8.4. Limitations of the queueing example

M/M/1 assumes a single server and specific distributions. Real systems may have multiple servers, non-exponential service times, priority queues, buffer limits, or autoscaling. In such cases, an appropriate model must be used or real traces measured.

## 9. Choosing metrics matching operational objectives

A worst-case guarantee pertains only to the chosen cost function. If the cost function does not match product goals, the conclusion may not be useful.

### 9.1. Common metrics

| Objective | Metrics to examine |
|---|---|
| Process many requests | Throughput, requests/second |
| Fast response | Mean latency, median latency |
| Limit slow tail | p95, p99, p99.9 latency |
| Avoid overload | Queue length, utilization, rejection rate |
| Reduce cost | CPU-hours, memory-hours, cost/request |
| Ensure fairness | Latency or service rate per group |
| Reliability | Timeouts, error rate, SLO violations |

### 9.2. Total cost can hide the tail

Suppose 99 requests finish in 10 ms and one request takes 10 seconds. The average may still look acceptable depending on counts, yet p99 or p99.9 may violate targets.

An algorithm optimizing total time may not optimize tail latency.

### 9.3. Multi-criteria objectives

Real systems may have to balance:

- Throughput.
- Latency.
- Resource cost.
- Fairness.
- Error rate.
- Energy consumption.

An algorithm with a good competitive ratio for total cost is not necessarily good for every metric. Objectives must be defined before selecting an analysis model.

## 10. Real workloads have structure

To predict performance, the workload must be described instead of merely saying "random input".

### 10.1. Size distribution

For example, jobs may have:

- Most jobs small.
- A few very large jobs.
- Heavy-tailed distribution.
- A few distinct size classes.

Using only average size can hide the number of large jobs causing tail latency.

### 10.2. Locality and skew

In cache or data-access workloads:

- A small group of keys may account for most accesses.
- Recent data may be accessed again.
- Certain tenants may generate most of the load.
- Certain endpoints may suddenly become popular.

These characteristics directly affect cache hits, load balancing, and resource allocation.

### 10.3. Temporal correlation

Requests are not necessarily independent. One event can trigger many related requests. For example, a software release can increase load simultaneously across multiple services.

Models assuming independent requests can underestimate burst risk.

### 10.4. Distributions can shift

Workloads change due to:

- Growing user count.
- New features deployed.
- Seasonality or campaigns.
- Changing user behavior.
- Attacks or abuse.
- Client retry policies.
- Infrastructure changes.

A distribution fitting last month's data may no longer hold next month.

## 11. Using empirical traces to supplement worst-case analysis

A trace is a record of observed events or requests. Traces can help evaluate real workloads, yet their scope must be understood.

### 11.1. Trace replay

Basic procedure:

1. Collect requests with timestamps and necessary attributes.
2. Remove or anonymize sensitive information per data policies.
3. Standardize the format.
4. Replay the trace in chronological order.
5. Measure throughput, latency, queue length, and resources.
6. Compare multiple algorithms on the same trace.

Replay helps compare designs under the exact same request sequence.

### 11.2. Traces do not represent every future

Traces only record the past. They may lack:

- Unprecedented peak days.
- Rare failures.
- Distribution shifts.
- Adversarial behavior.
- Load growing beyond observed ranges.

Therefore, traces do not replace worst-case guarantees or stress testing.

### 11.3. Chronological splitting

If using historical data to tune a forecasting model, do not randomly shuffle all records when the goal is forecasting the future. One can split:

- Training phase: past.
- Validation phase: next period.
- Test phase: newer period.

Chronological splitting helps detect models that merely memorize the past or leak future information.

### 11.4. Testing synthetic workloads

Alongside traces, controlled synthetic workloads should be generated:

- Steady load.
- Short bursts.
- Sustained bursts.
- Heavy skew.
- Skewed job sizes.
- Correlated load.
- Load exceeding capacity.
- Unfavorable sequences per adversarial models.

Synthetic workloads help test cases that real traces have not yet covered.

## 12. Probabilistic analysis and risk levels

If distributional assumptions are accepted, expected cost and threshold-exceedance probability can be evaluated.

### 12.1. Expectation

For a random cost \(C\):

\[
E[C]=\sum_c cP(C=c)
\]

in the discrete case, or using an integral in the continuous case.

Expectation is useful for long-term average cost, yet can hide rare events with severe consequences.

### 12.2. Threshold-exceedance probability

An operational requirement may be:

\[
P(Latency>L_{\max})\le\delta.
\]

This is a tail-probability statement. It differs from a requirement bounding only mean latency.

### 12.3. Quantiles

p99 latency is the value that roughly 99% of requests do not exceed in latency, under the percentile convention used.

Estimating p99 stably requires sufficient samples and appropriate statistical methods. For rarer events, more data is needed.

### 12.4. Worst-case and probability complement each other

- Worst-case: bounds what can happen under the model.
- Expected cost: average cost level under a distribution.
- Tail bound: probability of exceeding a threshold.
- Empirical percentile: percentile measured on observed data.

A reliable system usually needs multiple perspectives, not just one ratio.

## 13. Randomized online algorithms

Randomized online algorithms use internal randomness to avoid certain input patterns disadvantageous to deterministic algorithms.

### 13.1. Expectation on a fixed sequence

With an oblivious adversary, sequence \(\sigma\) is fixed beforehand. The guarantee can be written:

\[
E_R[ALG(\sigma,R)]
\le
cOPT(\sigma)+\beta,
\]

where \(R\) is internal randomness.

This is still a worst-case guarantee over \(\sigma\), yet cost is taken in expectation over randomness.

### 13.2. Randomness does not create load forecasts

A randomized algorithm can avoid being exploited by specially structured sequences, yet it does not know in advance when load will spike. It does not replace arrival-rate forecasting models or capacity planning.

### 13.3. Expectation does not bound every run

A good expected bound does not mean every run is good. If the system needs to limit timeout probability, tail analysis or high-probability guarantees are needed.

### 13.4. Choice of adversary

If the adversary can observe random outcomes and then choose the next request, the guarantee may differ. Always clearly state the adversary type in theorems and when applying to systems.

## 14. Smoothed analysis and near-realistic input models

Smoothed analysis lies between pure worst-case and average-case under a fixed distribution.

The idea is to start from a potentially unfavorable input, and then allow small noise or perturbation according to a defined model. We analyze expected performance or a bound under that perturbation.

### 14.1. Why is it useful?

An exact bad input may be very rare in natural data. Small noise can make adversarial structure vanish, so the algorithm usually performs better.

### 14.2. Limitations

Smoothed results are meaningful only when the perturbation model fits the data source. If real load has discrete structure, bursts, or adversaries can actively choose inputs, independent noise assumptions may be inappropriate.

Smoothed analysis is not automatically a real workload model; one must explain why the chosen perturbation makes sense.

## 15. Load forecasting and algorithms with predictions

A system may receive forecasts about future requests, such as:

- Arrival rate in the next few minutes.
- Job sizes.
- Likelihood a key will be accessed again.
- How long a resource will still be needed.
- Load levels by tenant or region.

Algorithms using predictions can achieve better performance on common workloads, yet must control risk when predictions are wrong.

### 15.1. Consistency and robustness

A design with predictions typically needs two goals:

- **Consistency:** when predictions are accurate or nearly accurate, the algorithm has good performance.
- **Robustness:** when predictions are wrong, cost remains bounded at an acceptable level.

An algorithm optimized solely for perfect predictions can fail catastrophically when distributions shift.

### 15.2. Safe ways to use predictions

Predictions can be combined with protective mechanisms:

- Limit the amount of resources allocatable based on forecasts.
- Keep a portion of reserve capacity.
- Use a fallback when error exceeds a threshold.
- Update forecasts on new data.
- Allow adjusting decisions when the system supports recourse.
- Monitor error and detect distribution shift.

### 15.3. Do not measure only average error

An arrival-rate forecast with low average error can still miss bursts. One should measure:

- MAE or RMSE by horizon.
- Error during peak hours.
- Coverage of prediction intervals.
- Conditional error by workload group.
- Ability to detect spikes.
- Cost consequences when forecasts deviate.

The ultimate goal is reducing system cost, not merely optimizing a forecast metric.

## 16. Competitive ratio and regret

Competitive ratio and regret are two related concepts using different benchmarks.

### 16.1. Competitive ratio

Competitive analysis compares an online algorithm with offline OPT on the same request sequence:

\[
ALG(\sigma)\quad\text{vs.}\quad OPT(\sigma).
\]

OPT knows the entire future and optimizes for that exact sequence.

### 16.2. Regret

In online learning or online optimization, regret typically compares the total cost of chosen decisions against a fixed reference decision or policy chosen after seeing the data:

\[
Regret(T)=
\sum_{t=1}^{T}c_t(a_t)
-
\min_{a\in\mathcal A}\sum_{t=1}^{T}c_t(a).
\]

Specific definitions depend on the decision class and comparator.

### 16.3. Two different benchmarks

- OPT in competitive analysis can change decisions across the entire sequence and typically knows the future.
- The comparator in regret may be a fixed decision or a restricted policy class.
- Small regret does not necessarily give a small competitive ratio.
- Good competitive ratio does not necessarily give small regret relative to the chosen comparator.

When using a result to predict a system, determine which benchmark reflects the operational question.

## 17. How to build a workload model for prediction

A workload model can be built following this procedure:

1. Identify the unit of request: request, job, cache access, packet, or session.
2. Collect timestamps, sizes, request types, and relevant attributes.
3. Determine the forecast horizon and target metrics.
4. Analyze arrival rate, burstiness, skew, and correlation.
5. Choose an appropriate model: probability distribution, trace replay, time-series model, or scenario.
6. Split data chronologically for out-of-sample testing.
7. Estimate mean load and high quantiles.
8. Test distribution shift and unseen bursts.
9. Feed forecasts into algorithms or queueing models.
10. Evaluate both average cost and tail risk.
11. Keep worst-case guardrails for out-of-model situations.
12. Update the model as operational data changes.

### 17.1. State assumptions clearly

A workload-aware result should state:

- Data source.
- Collection time span.
- Sampling unit.
- How missing data is handled.
- Assumed distribution or model.
- Forecast horizon.
- Metrics and errors.
- System stability conditions.
- Out-of-scope cases.

Without stating these assumptions, results are hard to reproduce and hard to transfer to other environments.

## 18. Designing guarantees combining worst-case and workload-aware

A good design can use worst-case as a safety layer and a workload model to optimize everyday performance.

### 18.1. Safety layer

- Maximum resource limits.
- Maintain reserve capacity.
- Set timeouts and quotas.
- Ensure no violation of safety constraints.
- Have fallback when forecasts are unreliable.

### 18.2. Workload optimization layer

- Use locality to improve caching.
- Forecast arrival rate to adjust capacity.
- Use job-size distribution to balance load.
- Optimize for p95/p99 instead of only the mean.
- Adjust batch size and concurrency according to load.

### 18.3. Check interactions

A prediction-based policy can change the request sequence the system sees. For example, automatic retries when latency rises can increase load further, creating a positive feedback loop.

Therefore, closed-loop systems must be evaluated, not only exogenous load forecasts. Algorithmic decisions can affect client behavior, queues, and subsequent arrival rates.

## 19. Empirical evaluation: from traces to stress tests

An evaluation plan should include multiple types of data.

### 19.1. Historical traces

Used to test performance on observed workloads. Chronological order and key attributes must be preserved.

### 19.2. Synthetic workloads

Used to control individual characteristics: steady load, bursts, skew, large jobs, correlation, and heavy-tailed distributions.

### 19.3. Stress tests

Push load beyond expected levels to determine saturation points, queue behavior, error rates, and how the system recovers.

### 19.4. Adversarial tests

Generate sequences per adversary models or known bad cases. The goal is to test guardrails and validate assumptions of worst-case guarantees.

### 19.5. Measure multiple metrics

Record:

- Throughput.
- Mean, median, p95, p99 latency.
- Queue length.
- CPU, memory, and network utilization.
- Rejection/timeout/error rates.
- Resource cost.
- SLO violation levels.
- Recovery time after bursts.

### 19.6. Report uncertainty

A benchmark should not report only a single number. Report run counts, median, quantiles or appropriate confidence intervals, and environmental conditions.

## 20. Comprehensive example: choosing a server provisioning policy

A service can use two policies:

- **Policy A:** provision servers by worst-case thresholds, always keeping large reserve capacity.
- **Policy B:** forecast load for the next 10 minutes and adjust server count based on the forecast.

A may cost more resources yet retains the ability to handle unfavorable situations. B may save costs under stable workloads yet risks insufficient capacity when bursts arrive faster than server startup time.

### 20.1. Quantities to measure

| Quantity | Policy A | Policy B |
|---|---|---|
| Reserve capacity | High, fixed or threshold-based | Based on forecast and safety margin |
| Average cost | May be higher | May be lower when forecasts are good |
| Burst risk | Usually has a larger buffer | Depends on error and scaling speed |
| p99 latency | Depends on reserve level | Sensitive to under-forecasting load |
| Shift resilience | Within design limits | Needs fallback and updates |
| Worst-case guarantee | Possible if capacity and admission policy are proved sufficient | Only if the policy has proved guardrails |

One cannot conclude A is always better or B is always better without specifying costs, SLOs, and load domain.

### 20.2. Hybrid design

B can be used in the reliable forecast load region, while setting:

- Minimum capacity.
- Reserve capacity for error.
- Emergency scale-up threshold.
- Admission control when load exceeds limits.
- Priority policies for critical requests.
- Fallback mechanism when the model loses calibration.

Then test with traces, synthetic bursts, and adversarial scenarios.

## 21. Common mistakes when using worst-case to predict load

- **Treating competitive ratio as running time.** It is a cost ratio relative to OPT on the same sequence.
- **Assuming worst-case factors describe the average.** Supremum assigns no probabilities to sequences.
- **Ignoring the additive constant.** For short sequences, \(\beta\) can dominate.
- **Not checking the OPT benchmark.** OPT knows the future in advance and may not be a direct operational target.
- **Using the wrong metric.** Total cost does not represent p99 latency or fairness.
- **Assuming average load suffices.** Bursts and correlation can cause queues to grow sharply.
- **Believing historical traces cover every future.** Traces do not contain events that have never occurred.
- **Using independent distributions when data is correlated.** The model can underestimate tails.
- **Using expectation to conclude every run is safe.** Expected cost is not a high-probability guarantee.
- **Omitting the adversary model.** Oblivious and adaptive adversaries can give different guarantees.
- **Using randomized guarantees as forecasts.** Algorithm randomness does not provide future information.
- **Using forecasts without fallbacks.** Errors or distribution shifts can cause resource shortages.
- **Optimizing only forecast error.** A forecast model good on MAE does not necessarily optimize cost or p99.
- **Ignoring feedback loops.** Retries, autoscaling, and admission control can alter load themselves.
- **Comparing on different traces.** Two algorithms must be tested on the same sequence and conditions.
- **Not stress testing.** Normal workloads do not test limits when load exceeds capacity.

## 22. Procedure for choosing the type of guarantee

When analyzing an online system, one can use the following order:

1. Define the request sequence and online decisions.
2. Identify the cost function and constraints.
3. Choose an appropriate offline benchmark.
4. Prove worst-case or competitive guarantees if robustness is needed.
5. State clearly the adversary and deterministic/randomized algorithm type.
6. Collect representative workload traces.
7. Build distributional or forecasting models if the goal is operational cost.
8. Evaluate means, quantiles, and threshold-exceedance probabilities.
9. Check bursts, correlation, and distribution shift.
10. Design fallbacks or guardrails.
11. Benchmark on the same workloads and configurations.
12. Report theoretical guarantees, empirical results, and assumptions separately.

### 22.1. When to choose worst-case?

- Inputs can be adversarially manipulated.
- Constraint violations cause severe consequences.
- A distribution-free guarantee is needed.
- New workloads lack sufficiently reliable data.
- The system must maintain safety bounds on every valid sequence.

### 22.2. When to choose workload-aware?

- Historical data of sufficient quality exists.
- The goal is average cost or performance on a defined workload.
- Distributions can be modeled and validated.
- Drift can be monitored and models updated.
- Protective mechanisms exist when forecasts fail.

### 22.3. Usually best combined

Worst-case creates safety bounds; workload-aware helps optimize the common operating region. A good system states clearly which region is guaranteed, which is forecasted, and how to handle when assumptions no longer hold.

## 23. Self-check exercises

1. In what information do online algorithms differ from offline algorithms?
2. What does \(OPT(\sigma)\) represent in competitive analysis?
3. State the definition of a \(c\)-competitive algorithm with an additive constant.
4. Why does the competitive ratio not directly predict requests/second?
5. Why can a rare sequence still determine the worst-case ratio?
6. Distinguish an oblivious adversary from an adaptive adversary.
7. In ski rental, what is OPT's cost in terms of number of days \(T\)?
8. What competitive guarantee does the standard ski rental strategy have?
9. What bound does list scheduling assigning jobs to \(m\) identical machines have?
10. Why does the list scheduling bound not tell the p99 latency of a service?
11. Distinguish worst-case from average-case.
12. Why does \(E[ALG]/E[OPT]\) not necessarily equal \(E[ALG/OPT]\)?
13. In M/M/1, what is the stability condition?
14. Why does mean latency increase rapidly as \(\lambda\) approaches \(\mu\)?
15. Why can two workloads with the same average arrival rate have different p99?
16. Name at least four metrics that should be measured besides total cost.
17. What limitations do historical traces have when predicting the future?
18. What do consistency and robustness mean in algorithms with predictions?
19. How does regret differ from competitive ratio in its benchmark?
20. Propose a plan combining worst-case, workload models, and stress tests for an online system.

**Suggested answers**

1. Online knows only current and past requests; offline knows the entire sequence before deciding.
2. The optimal cost of a valid offline algorithm knowing the entire sequence \(\sigma\).
3. \(ALG(\sigma)\le cOPT(\sigma)+\beta\) for all valid sequences \(\sigma\).
4. It compares cost with OPT on the same sequence, rather than measuring absolute serving capacity.
5. Worst-case takes the supremum over all valid sequences, without weighting by probability.
6. Oblivious chooses the sequence before seeing randomness; adaptive can rely on observed behavior of the algorithm.
7. \(OPT(T)=\min(T,B)\).
8. The standard strategy achieves 2-competitive under the basic ski rental model.
9. \(C_{\max}^{ALG}\le(2-1/m)C_{\max}^{OPT}\).
10. Because the cost function is the makespan of jobs, not the per-request latency distribution.
11. Worst-case examines the worst input; average-case takes expectation over a stated distribution.
12. Taking ratios and taking expectations do not commute in general.
13. \(\lambda<\mu\).
14. Because \(E[T]=1/(\mu-\lambda)\) in the M/M/1 model.
15. Burstiness, correlation, and inter-request spacing distributions differ.
16. Throughput, mean/median/p95/p99 latency, queue length, utilization, error/rejection rate, cost, and SLO violations.
17. Do not contain unseen events, distribution shifts, or new adversaries; collection methods can be biased.
18. Consistency is good performance when forecasts are accurate; robustness is bounded loss when forecasts are wrong.
19. Competitive ratio compares against OPT knowing the entire sequence; regret compares against a defined fixed comparator or reference policy.
20. Specify worst-case guardrails, collect traces, model load, measure tail metrics, run stress/adversarial tests, configure fallbacks, and establish update procedures on drift.

## 24. Key takeaways

Worst-case guarantees answer how bad an algorithm can be on any valid sequence. The competitive ratio compares online cost against offline OPT on the same sequence; it is not a load, throughput, or latency prediction for a specific workload.

To predict operations, one must supplement with request distributions, traces, burstiness, correlation, tail metrics, and out-of-sample testing. Expected cost and predictions are useful when assumptions fit, yet guardrails against unfavorable sequences and distribution shifts are needed. The soundest evaluation keeps three types of conclusions separate: mathematical guarantees, workload-model predictions, and empirical benchmark results.
