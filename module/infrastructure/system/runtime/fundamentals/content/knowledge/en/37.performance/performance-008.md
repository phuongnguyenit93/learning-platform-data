# Latency Percentiles, Outliers, and Run-to-Run Variation

## 1. Why is a single average latency figure not enough?

A service may answer most requests very quickly while a small subset of requests takes many seconds. Looking only at average latency can hide that slow group. Users hitting those tail requests perceive the service as very slow even though the dashboard displays a healthy-looking average.

Performance should therefore be viewed as a **distribution**, not a single number. Distributions show how executions spread out; percentiles show what fraction of observations fall below a latency threshold; outliers help locate anomalous cases; and run-to-run variation reveals whether benchmark results are stable.

For example, two versions with the same 100 ms mean latency can behave very differently:

| Version | p50 | p95 | p99 | Meaning |
| --- | ---: | ---: | ---: | --- |
| A | 80 ms | 150 ms | 220 ms | Most requests are relatively uniform |
| B | 50 ms | 300 ms | 1.8 s | Faster median, yet much slower tail |

Looking only at the mean erases this critical difference. Looking only at p99 can miss changes affecting most requests. Examine multiple points of the distribution alongside throughput, error rate, and load conditions.

In the **RUNTIME_FUNDAMENTALS** module, runtime means the runtime of **programs and software in general**, independent of a specific programming language. Concepts in this lesson apply to processes, services, workers, databases, storage, network operations, batch jobs, and distributed software.

### Learning objectives

After this lesson, learners can:

1. Distinguish latency, response time, service time, and queueing time.
2. Read mean, median, p90, p95, p99, and p99.9 accurately.
3. Recognize tail latency, outliers, and multimodal distributions.
4. Understand sample size, estimation error, and percentile confidence.
5. Distinguish histograms from precomputed summaries/quantiles.
6. Understand why percentiles cannot be arbitrarily summed or averaged.
7. Recognize coordinated omission in benchmarks.
8. Control workload, warm-up, environment, and run-to-run noise.
9. Compare two versions using reproducible methods.
10. Relate percentiles to SLOs, tail behavior, and real-world user experience.

## 2. Defining latency and measurement boundaries

Latency is the elapsed time between two clearly defined milestones. Before comparing two latency figures, verify they measure the same operation and identical boundaries.

### 2.1. Response time

Response time typically measures from when the system receives a request until the response finishes or is written to the caller. Depending on the system, the end milestone may be when the application finishes building the response, finishes writing the socket, or when the client receives all bytes.

### 2.2. Service time

Service time is the time a component actively spends serving the work within the chosen boundary. It may include CPU, lock waits, and internal dependency calls depending on instrumentation.

### 2.3. Queueing time

Queueing time is the time work waits before a worker or resource begins serving it. Rising queue time usually signals that the arrival rate approaches or exceeds processing capacity, or that scheduler/admission policies are delaying work.

### 2.4. Dependency time

Dependency time is the time spent waiting on another component such as a database, storage, broker, or remote service. Clarify whether the span includes network transit, connection acquisition, and retries.

### 2.5. End-to-end latency

End-to-end latency measures the full journey from the caller's perspective. It can include network, gateway, queues, application, dependencies, and response transfer.

### 2.6. Boundaries must be consistent

Two dashboards may both say "request latency," yet one starts before the gateway and the other starts after a worker picks up the request. Those figures cannot be compared directly without understanding their definitions.

### 2.7. Units and resolution

State units explicitly—ms, microseconds, or seconds. Timer, timestamp, and histogram resolution must be fine enough to distinguish values in the target range. Displaying many decimal places does not imply matching measurement precision.

## 3. Latency distributions

A latency distribution describes the values observed across a set of requests or operations.

~~~text
Observation count
  ^
  |            ####
  |          ########
  |        ############
  |      ##########
  |   #######
  |  ###
  +----------------------------------> Latency
      fast                 slow
~~~

This is a conceptual illustration. Real distributions can be right-skewed, multimodal, long-tailed, or clustered.

### 3.1. Distributions are usually asymmetric

Latency typically has a lower bound near minimum processing time while stretching upward due to queues, retries, scheduling, networking, or dependencies. Thus, distributions commonly exhibit a long right tail.

### 3.2. Multimodal distributions

A system can have fast cache-hit requests and slow cache-miss requests; small and large requests; local and remote-dependency requests. Multimodal histograms suggest heterogeneous workloads or execution paths.

### 3.3. Mixing groups can hide problems

If 99% of requests are fast health checks and 1% are slow critical transactions, overall percentiles fail to reflect transaction experience. Group by meaningful operation or workload class.

### 3.4. Distributions shift with load

As concurrency increases, queueing delay and contention can widen the latency tail faster than the median. Measuring only at low load does not reliably predict tail behavior under high load.

## 4. Mean, median, and percentiles

These statistics answer different questions.

| Statistic | Meaning |
| --- | --- |
| Mean/average | Sum of values divided by observation count |
| Median/p50 | Middle value of the sorted distribution |
| p90 | Roughly 90% of observations do not exceed this threshold |
| p95 | Roughly 95% of observations do not exceed this threshold |
| p99 | Roughly 99% of observations do not exceed this threshold |
| p99.9 | Roughly 99.9% of observations do not exceed this threshold |
| Maximum | Largest value in the collected sample |

### 4.1. Mean is sensitive to extreme values

A handful of extremely slow requests can pull the mean upward substantially. This helps when measuring average total cost per operation, yet mean fails to describe typical requests or the tail well.

### 4.2. Median is more robust to outliers

The median resists isolated extreme values. It shows the midpoint, yet reveals nothing about how bad the tail gets.

### 4.3. A percentile is a threshold, not an improvement ratio

If p99 is 800 ms, roughly 99% of samples had latency at or below 800 ms under the percentile definition in use. It does not mean every request takes 800 ms or that 99% are faster by a fixed margin.

### 4.4. Maximum depends on sample size

The larger the sample, the greater the chance of observing an extreme case. Maximum is unstable when request counts differ between runs and rarely works as a sole comparison metric.

### 4.5. Inspect multiple percentiles

p50 describes the middle; p90/p95 exposes slower tiers; p99/p99.9 reveals deeper tails when samples suffice. Pick percentiles based on business impact and sample volume, not merely because a higher number sounds stricter.

## 5. How are percentiles calculated?

A simple method sorts N values in ascending order and picks the position matching the percentile.

With the nearest-rank method:

\[
rank = \lceil p \times N \rceil
\]

Where p is the proportion from 0 to 1. The value at position `rank` is the percentile under this method, using 1-based indexing.

For example, given 10 sorted latencies:

~~~text
10, 12, 14, 15, 17, 20, 22, 30, 45, 100 ms
~~~

- p50 has rank ceil(0.50 × 10) = 5, value 17 ms.
- p90 has rank ceil(0.90 × 10) = 9, value 45 ms.
- p99 has rank ceil(0.99 × 10) = 10, value 100 ms.

### 5.1. Multiple percentile conventions exist

Some libraries interpolate between adjacent ranks, some use nearest-rank, and some use approximate streaming sketches. Two tools can therefore return slightly different numbers on identical data.

### 5.2. Document the algorithm and conventions

When comparing across tools, verify the quantile estimator, tie handling, rounding, and small-sample behavior.

### 5.3. Do not over-interpret displayed precision

A dashboard showing p99 = 123.456 ms does not mean the tail is accurate to the microsecond. Sampling error, bucket widths, and approximation algorithms can dwarf the trailing decimal digits.

## 6. Tail latency and outliers

Tail latency refers to latencies in the slow tail of the distribution, commonly tracked via p95, p99, or p99.9.

### 6.1. Why does the tail matter?

A slow request can hold a connection, worker, or transaction open longer; it can also sit on the critical path of a composite operation. In systems with parallel or sequential dependencies, one slow component can dictate end-to-end completion time.

### 6.2. Outliers are observations, not automatic error conclusions

Outliers can arise from scheduling pauses, network retransmissions, cold caches, GC/cleanup, disk flushes, noisy neighbors, retries, or special inputs. Investigate before discarding them from statistics.

### 6.3. Outliers can be the most important part

If users suffer from tail latency, stripping slow requests from benchmarks as "abnormal" produces flattering numbers unrepresentative of production.

### 6.4. Distinguish errors from high latency

Timed-out or failed requests should not automatically be dropped from measurement. Record latency up to timeout and classify outcomes separately. Counting only successful requests can make a version with many timeouts appear artificially faster.

### 6.5. Tail amplification

When a request fans out to multiple dependencies, the probability that at least one dependency is slow grows with fan-out count. Higher fan-out makes end-to-end tails more sensitive to individual branch tails.

## 7. Why does the latency tail spike under high load?

As a system nears capacity limits, small fluctuations in arrival or service times can create much longer queues.

### 7.1. Queueing delay

When work arrives faster than it completes over a window, queues grow. At high utilization, the system lacks headroom to absorb bursts or service-time variance.

### 7.2. Service-time variance

Long requests can occupy workers or connections, forcing short requests to wait. Service-time variance therefore drives tail latency even when the mean stays unchanged.

### 7.3. Head-of-line blocking

If slow work sits ahead of fast work in a queue or holds a shared resource, subsequent requests stall. Splitting queues by class or deadline mitigates this.

### 7.4. Retries and timeouts

When requests slow down, callers may retry. Retries add load to an already struggling system, inflating the tail further. Use backoff, jitter, retry budgets, and deadline propagation.

### 7.5. Shared dependencies

Multiple services may share a single database or storage system. One slow dependency creates tails across many callers; optimizing one service process alone may not clear the bottleneck.

## 8. Sample size and percentile confidence

Tail percentiles require sufficient observations. A deep percentile calculated from too few points fluctuates wildly and misleads.

### 8.1. Observations in the tail

With N samples, p99 leaves roughly 1% of samples above the threshold. If N = 100, the tail is roughly one observation. If N = 10,000, roughly 100 observations sit in the top 1% tail.

### 8.2. Deeper percentiles need more samples

p99.9 leaves only about 0.1% of observations in the tail. A benchmark with a few thousand requests lacks enough data for a stable p99.9 estimate.

### 8.3. No single sample size fits every case

Required sample size depends on variance, percentile depth, desired precision, and minimum detectable difference. Report N alongside percentiles and avoid strong claims when tail counts are tiny.

### 8.4. Confidence intervals

Confidence intervals quantify estimator uncertainty. Bootstrapping or statistical methods suited to the distribution and sampling scheme can help. With time-correlated data, naive per-request random bootstrapping can underestimate uncertainty; consider block/time-window resampling.

### 8.5. Compare distributions and sample counts together

Two different p99 figures with vastly different sample sizes may lack evidence to declare a winner. Inspect histograms, confidence intervals, and repeated runs.

## 9. Histograms and summaries/quantiles

Histograms and summaries both describe distributions yet store different information.

| Data form | Contents | Aggregation capability |
| --- | --- | --- |
| Raw samples | Individual latency observations | Any statistic can be recomputed if data is kept |
| Histogram | Observation counts per bucket | Compatible buckets can be summed to approximate quantiles |
| Summary | Pre-computed quantiles at source plus count/sum | Quantiles generally cannot be merged accurately |
| Precomputed percentile | A single computed percentile value | Loses most distribution information |

### 9.1. Histograms

A histogram partitions the latency range into buckets and counts observations falling into each bucket. Better bucket alignment around the region of interest yields more useful quantile estimates.

### 9.2. Cumulative histograms

Some systems store cumulative buckets: bucket at threshold X counts all observations with latency less than or equal to X. When aggregating, follow system semantics to avoid erroneous double counting.

### 9.3. Bucket resolution

Overly wide tail buckets make p99 approximations coarse. Overly dense buckets raise storage/cardinality and telemetry cost. Design buckets around SLOs and key latency zones.

### 9.4. Summaries

Summaries typically compute quantiles locally per process/instance and emit calculated values. They can be convenient on local dashboards, yet you cannot average per-instance p99 values to get fleet-wide p99.

### 9.5. Raw samples

Raw samples preserve the most detail at higher storage, processing, and privacy costs. Use sampling or short retention windows for deep investigation.

## 10. Why can you not average percentiles?

A percentile is a position in a distribution, not a linearly additive quantity.

Example:

| Instance | Request count | p99 |
| --- | ---: | ---: |
| A | 99,000 | 100 ms |
| B | 1,000 | 2,000 ms |

The simple average of the two p99 values is 1,050 ms, which is not the p99 of all 100,000 requests. The combined distribution must be built from raw data or compatible histograms from both instances.

### 10.1. Weighting is still not enough

A request-count-weighted average of percentiles still fails to reconstruct the quantile of the combined distribution. Weighting by request count does not fix this.

### 10.2. Merging histograms

If bucket boundaries and semantics match, per-bucket counts can be summed across instances and an approximate percentile calculated on the merged histogram.

### 10.3. Merging raw samples

If all samples are available under identical measurement definitions, merge the samples and recompute percentiles using a consistent estimator.

### 10.4. Do not merge histograms with mismatched boundaries arbitrarily

If bucket boundaries or units differ, apply controlled re-binning or appropriate aggregation. Never equate buckets by index if schemas differ.

## 11. Coordinated omission in benchmarks

Coordinated omission occurs when how requests are generated skips intervals during which the system is slow, making reported latency look better than real experience.

### 11.1. Closed-loop load generators

In a closed-loop model, the client sends the next request only after the previous one finishes. When the server slows down, send rate drops automatically. Intervals where new requests should have arrived while the server stalled are not properly measured.

### 11.2. Example

A generator targets 100 requests/second yet sends the next request only after receiving the previous response. When the server pauses for 2 seconds, the generator stops sending too; once the server recovers, samples miss the requests that would have queued during those 2 seconds.

### 11.3. Open-loop load

Open-loop issues requests on an arrival schedule independent of prior response completion. It exposes queueing and latency under fixed offered load, though backlogs and generator overload must be bounded.

### 11.4. Coordinated omission correction

Some tools adjust latencies based on expected arrival intervals. Corrections help when assumptions hold, yet they do not replace picking the right workload model.

### 11.5. Report the load model

Benchmarks should specify closed-loop vs. open-loop, arrival schedule, concurrency, pacing, timeouts, and handling of missed requests. Otherwise, identical p99 figures may come from vastly different workloads.

## 12. Workload models and load generation

The load model determines what the benchmark actually measures.

### 12.1. Fixed concurrency

Holds concurrent in-flight requests constant. Useful for studying concurrency behavior, while arrival rate fluctuates with response time.

### 12.2. Fixed arrival rate

Sends requests at a predetermined arrival rate. Useful for seeing how the system handles a steady offered load, though queues grow if capacity falls short.

### 12.3. Burst workload

Generates brief bursts to test headroom, queue capacity, backpressure, and recovery.

### 12.4. Steady-state workload

Holds relatively steady load long enough to measure behavior after warm-up and after transients settle.

### 12.5. Mixed workload

Combines requests of varying sizes, paths, and frequencies to mirror production. Document class proportions.

### 12.6. Open-loop is not automatically better

Open-loop controls arrival rate well, provided the generator has sufficient capacity, stable clocks, and bounded backlogs. If the generator misses its schedule, the benchmark breaks too.

## 13. Warm-up, cold start, and steady state

First-run results often differ from subsequent ones because the runtime and system need preparation time.

### 13.1. Warm-up

Warm-up can include module loading, connection pool creation, cache population, JIT compilation, adaptive optimization, page cache warming, and autoscaling. This period can be part of real production experience after restarts.

### 13.2. Cold start

Cold-start latency measures time from an unready state until the workload can be served. It is a distinct metric and should not be blended into steady-state latency when goals differ.

### 13.3. Steady state

Steady state is the phase where key metrics stabilize under the chosen load and configuration. Do not define it solely by a fixed elapsed duration without checking convergence.

### 13.4. Too-short warm-up

Measuring before caches or connection pools settle reflects startup transients rather than steady performance.

### 13.5. Too-long warm-up

Measuring only after long runs can miss cold-start issues or leaks appearing after specific workload cycles. Measure startup, warm-up, and steady state separately when all matter.

## 14. Run-to-run variation

Two runs of the same benchmark can yield different results even when code does not change.

Sources of variation:

- CPU frequency, thermal throttling, and power management.
- Noisy neighbors or co-located workloads on the host.
- Background I/O, backups, antivirus, or scheduled tasks.
- Cache state and filesystem page cache.
- Network path, congestion, and remote dependencies.
- Autoscaling, load balancing, and placement.
- Randomized inputs, request ordering, and data locality.
- Garbage collection, memory reclaim, and scheduler behavior.
- Load generator constrained by CPU/network.

### 14.1. Variation is part of the result

Never pick only the fastest run. Report run count, inter-run distribution, and degree of variation.

### 14.2. Independent repetitions

Run multiple trials with reset state or defined starting conditions. If cache state is retained to mimic production, apply identical treatment across all versions.

### 14.3. Randomize trial order

When comparing A and B, run in randomized or interleaved order to mitigate thermal, host-load, and time drift.

### 14.4. Paired comparisons

A and B can run back-to-back on the same host/conditions in close pairs, comparing per-pair differences. This reduces shared noise, though multiple repetitions are still needed.

### 14.5. Report run-level median and spread

Report the median of per-run p99 values alongside range/min-max or suitable intervals. Distinguish within-run percentiles from percentiles across run-level results.

## 15. Statistical significance and practical significance

A small observed difference is not automatically meaningful.

### 15.1. Statistical significance

Statistical significance evaluates whether an observed difference could be explained by sampling variation under a chosen model and threshold.

### 15.2. Practical significance

Practical significance asks whether the difference is large enough to matter to users, cost, capacity, or SLOs. A 1% gain may matter at massive scale while being negligible for a small workload.

### 15.3. Confidence intervals

Comparing metric intervals across runs clarifies uncertainty. Do not judge solely by whether two intervals overlap while ignoring statistical design and data dependencies.

### 15.4. Effect size

Report both absolute and relative changes. p99 dropping from 2.0 s to 1.8 s is a 200 ms reduction, or 10%; both expressions help assess impact.

### 15.5. Avoid p-hacking

Do not slice data multiple ways after the fact and report only the flattering view. Lock primary metrics, workloads, exclusion rules, and run counts before benchmarking.

## 16. Common pitfalls when comparing benchmarks

Benchmark results can mislead when:

- Comparing p99 against mean.
- Using different latency units or boundaries.
- Running one version on an idle host and the other on a busy host.
- Using sample sizes too small for p99.9.
- Keeping only the fastest run.
- Dropping timeouts or errors from the dataset.
- Failing to verify the load generator sustained offered load.
- Running closed-loop yet interpreting as fixed arrival rate.
- Skipping warm-up or applying inconsistent warm-up.
- Changing multiple configuration flags simultaneously between runs.
- Aggregating per-instance percentiles via averaging.
- Changing histogram buckets while comparing as identical measurements.

### 16.1. Apples-to-apples comparisons

Keep hardware class, OS, runtime, dependencies, input distributions, cache policies, concurrency, and arrival models identical when isolating one code change.

### 16.2. Document intentional differences

If comparing realistic deployments, resource limits or instance counts may differ; document them clearly since results reflect those differences too.

### 16.3. Separate microbenchmarks and system-level benchmarks

Microbenchmarks measure isolated operations. System benchmarks measure full pipelines including queues, I/O, and dependencies. Micro results do not automatically predict end-to-end latency.

## 17. Percentiles in distributed systems

End-to-end latency typically spans multiple spans and parallel or sequential components.

### 17.1. Percentiles are not additive

You cannot add service A's p99 and service B's p99 to get the p99 of requests traversing A then B. Percentiles may come from different requests and distributions are correlated.

### 17.2. Critical path

With parallel branches, completion time is usually governed by the slowest branch on the critical path. Traces pinpoint which branch dictates response time.

### 17.3. Fan-out

If one request invokes many dependencies, the probability that at least one branch is slow rises. Inspect latency by request ID and trace rather than looking only at isolated per-service percentiles.

### 17.4. Clock skew

Timestamps from separate hosts can drift. Measure intra-process durations with monotonic clocks; distributed tracing needs clock synchronization and span interpretation via parent/child relations alongside durations.

### 17.5. Sampling

Trace sampling can miss rare but very slow requests. Tail-based sampling or retaining high-latency/error traces improves debuggability, while requiring cost and privacy controls.

## 18. Histogram design and bucket selection

Bucket boundaries determine the granularity of quantiles estimated from histograms.

### 18.1. Linear buckets

Evenly spaced buckets are easy to read across a narrow latency range, yet require many buckets over wide ranges.

### 18.2. Exponential buckets

Geometrically scaled buckets cover wide latency ranges with moderate bucket counts. Absolute resolution widens in the tail.

### 18.3. Buckets around SLOs

Keep fine resolution near thresholds important to users or SLOs. If an SLO is 300 ms while buckets jump from 250 to 500 ms, estimates around that zone will be coarse.

### 18.4. Overflow buckets

Know how histograms handle latencies exceeding the largest bucket. If all very slow requests land in one overflow bucket, deeper tails cannot be resolved from that histogram.

### 18.5. Consistent schemas

Instances must share identical bucket schemas to aggregate accurately. When changing schemas, separate metric versions on dashboards or handle migrations deliberately.

## 19. Complementary statistics beyond percentiles

Percentiles do not describe every aspect of performance.

- **Count:** number of observations in the window.
- **Sum:** total latency across observations.
- **Mean:** average latency.
- **Standard deviation:** dispersion around the mean, useful for certain distributions.
- **Median absolute deviation:** a dispersion measure more robust to outliers.
- **Maximum:** largest observed value in the sample.
- **Error rate:** fraction of failed operations.
- **Timeout rate:** fraction exceeding deadlines or timeouts.
- **Throughput:** completed operations per second.
- **Queue age:** age of the oldest waiting item or queue age distribution.

### 19.1. Count is a prerequisite for interpretation

A p99 backed by a low count is a weak estimate. Dashboards should display sample counts alongside percentiles.

### 19.2. Pair error rates with latency

If slow requests time out, successful request latency can drop because hard requests were dropped. Inspect error/timeout rates alongside latency.

### 19.3. Throughput and latency are coupled

Increasing concurrency boosts throughput up to a point, after which queues and contention drive latency up sharply. Measure both to find the healthy operating zone.

## 20. Percentiles and SLOs

A Service Level Objective (SLO) defines service quality targets over a measurement window.

Example:

~~~text
Over a 30-day window:
    99% of valid requests complete in <= 300 ms
    Error rate < 0.1%
~~~

This is an illustrative example, not a universal threshold for every system.

### 20.1. SLOs require defining the request population

Define which requests are counted, which are excluded, start/end boundaries, timeouts, and error accounting. Otherwise, percentiles lack stable operational meaning.

### 20.2. Percentiles vs. good-event ratios

Latency SLOs can be expressed as the proportion of requests completing below a threshold. This is often more direct than tracking p99 over short windows.

### 20.3. Error budgets

An error budget is the permitted SLO violation allowance over the window. When budget burns fast, prioritize reliability and curb risky changes.

### 20.4. Tails do not replace error rates

Requests can fail fast with low latency. SLOs must cover both latency and availability/errors per contract.

### 20.5. Time windows

1-minute percentiles swing wildly at low traffic. Long-term SLOs and short-term alerts need windows matched to request volume and detection goals.

## 21. Alerting on tail latency

Alerts should detect user impact without excessive false positives.

### 21.1. Threshold alerts

For example, p99 exceeding a threshold across consecutive windows. Combine with a minimum request count to avoid paging on a few samples.

### 21.2. SLO burn-rate alerts

Tracking error budget consumption rate detects severe violations faster than a single percentile threshold.

### 21.3. Trend alerts

Rising tail latency, growing queue age, and falling throughput can warn of overload before timeouts surge.

### 21.4. Grouping alerts

Grouping by operation, region, tenant class, or dependency narrows root causes better. Avoid high-cardinality labels such as request IDs.

### 21.5. Alerts must be actionable

Alerts should link to dashboards or runbooks showing latency distributions, counts, error rates, queues, resource usage, and sample traces. A bare "p99 high" page is rarely enough to investigate.

## 22. Repeatable benchmarking workflow

A controlled benchmark workflow:

1. Define the question and primary comparison metrics.
2. Define latency boundaries and counted outcomes.
3. Choose workload model, input mix, and offered load.
4. Record hardware, OS, runtime, dependencies, and resource limits.
5. Verify the benchmark generator is not a bottleneck.
6. Prepare datasets and cache state per scenario.
7. Run warm-up or measure cold start separately.
8. Run long enough to collect adequate sample counts.
9. Repeat multiple runs, randomizing order when comparing versions.
10. Store raw samples or histograms alongside schemas and metadata.
11. Report mean, p50, p95, p99, count, throughput, and error rate.
12. Evaluate uncertainty, run-to-run variation, and practical impact.
13. Save artifacts/configs/commands for reproducibility.

### 22.1. Lock primary metrics beforehand

If a benchmark has too many primary metrics, analysts may cherry-pick flattering results after the run. Lock primary metrics and guardrails upfront.

### 22.2. Monitor the load generator

Measure generator CPU, memory, network, and request scheduling. If the generator cannot sustain offered load, the target appears faster than reality.

### 22.3. Record the workload mix

Document payload sizes, operation types, cache hit ratios, read/write mix, connection reuse, and dependency behavior.

### 22.4. Keep raw data

Retain histograms or raw samples so percentiles can be recomputed if estimators change or specific windows need inspection.

### 22.5. Report limitations

State run count, sample count, percentile method, bucket schema, warm-up, exclusion rules, and environment. Readers need to know under what conditions results hold.

## 23. Comparing two versions

When evaluating changes A and B, separate version effects from environmental noise.

### 23.1. Keep conditions equivalent

Use identical workloads, inputs, target platforms, resource limits, dependencies, and load models when isolating a code change's impact.

### 23.2. Interleave or randomize

Do not always run A before B if the host warms up or background load shifts over time. Interleaving reduces temporal bias.

### 23.3. Compare across multiple percentiles

A change may improve p50 while worsening p99. Set guardrails to catch tail or error-rate regressions.

### 23.4. Inspect histogram differences

Two versions can share the same p99 while one has a bimodal distribution or more outliers. Histograms reveal shifts single percentiles miss.

### 23.5. Conclude using effect and uncertainty

Report absolute/relative changes, inter-run spread, and confidence intervals if available. If uncertainty exceeds the effect, stay cautious or gather more runs.

## 24. Example: better mean yet worse p99

Suppose version B speeds up typical processing using a cache yet occasionally triggers synchronous cache refreshes that stall concurrent requests.

| Metric | Version A | Version B |
| --- | ---: | ---: |
| Mean | 110 ms | 85 ms |
| p50 | 90 ms | 55 ms |
| p95 | 180 ms | 240 ms |
| p99 | 260 ms | 1.2 s |

### 24.1. Interpretation

B is faster for most requests yet worse in the tail. Mean and p50 are insufficient to declare B better for all users.

### 24.2. Evidence to gather

Group requests by cache hit/miss, inspect traces around refresh instants, lock wait, queue age, and concurrent affected requests.

### 24.3. Improvement direction

Consider background refreshes, bounded single-flight, stale-while-revalidate, or cache sharding depending on semantics. Re-benchmark throughput, p50, and tails afterward.

## 25. Example: p99 fluctuates across runs

A benchmark on the same artifact yields p99 values of 400 ms, 900 ms, 450 ms, and 1.1 s.

### 25.1. Do not pick the fastest run

These numbers reveal substantial measurement or system instability. Reporting only 400 ms hides that volatility.

### 25.2. Check the environment

Correlate CPU throttling, host contention, network, cache state, dependency latency, autoscaling, and the benchmark generator.

### 25.3. Improve reproducibility

Keep workloads identical, randomize run order, standardize warm-up, control background load, and increase repetitions.

### 25.4. Report run-level distributions

Report median p99 across runs and spread while preserving within-run percentiles. These two statistical layers answer different questions.

## 26. Example: fleet-wide percentile miscomputed

Three instances report different p99 values. A dashboard averages the three p99s and calls it the service-wide p99.

### 26.1. Problem

Instances handle different request counts and distributions. Averaging percentiles does not yield the quantile of combined requests.

### 26.2. Proper approach

Aggregate histograms sharing identical bucket boundaries or raw samples, then recompute percentiles. With summary quantiles alone, exact combined distributions cannot be recovered.

### 26.3. Additional checks

Ensure instances share units, latency boundaries, time windows, and outcome policies.

## 27. Common misconceptions

**Misconception 1 — "Mean latency represents all requests."**  
Means can hide tails and multimodal distributions.

**Misconception 2 — "p99 is the latency of the slowest request."**  
p99 is the threshold not exceeded by roughly 99% of observations; maximum is the largest sample value.

**Misconception 3 — "Lower p99 always means a better system."**  
Check sample count, error rate, workload, SLO, and other percentiles too.

**Misconception 4 — "Averaging per-instance p99 gives cluster p99."**  
Quantiles cannot be merged by averaging; compatible histograms or raw samples are required.

**Misconception 5 — "100 requests are enough for a stable p99."**  
At p99, only about one observation sits in the tail; uncertainty is huge.

**Misconception 6 — "Drop timed-out requests from benchmarks to measure successful latency."**  
Doing so can make a worse system look faster. Outcomes and timeouts must be reported separately under clear policy.

**Misconception 7 — "Closed-loop benchmarks represent all traffic."**  
Closed-loop slows offered load when the server slows and can mask coordinated omission.

**Misconception 8 — "One fast run proves an optimization."**  
Run-to-run variation, caches, thermals, and noisy neighbors can yield lucky runs.

**Misconception 9 — "Warm-up should always be discarded."**  
Cold start can be a critical user experience. Measure cold-start and steady-state separately.

**Misconception 10 — "Per-service percentiles add up to end-to-end percentiles."**  
Distributions and correlations across spans disallow simple percentile addition.

**Misconception 11 — "Any histogram buckets can be summed."**  
Direct aggregation works only when boundaries, units, and semantics match.

**Misconception 12 — "Many decimal places mean accurate measurement."**  
Sample uncertainty, bucket resolution, and timer precision limit true accuracy.

## 28. Knowledge self-check

### Scenario A: mean and tail

Version B has a lower mean yet four times higher p99 than A. Can you conclude B is faster?

**Hint:** B is faster for part of the distribution yet worse in the tail. Check workload classes, SLOs, error rates, and outlier causes.

### Scenario B: sample size

A benchmark has 200 requests and reports p99.9. Is the result trustworthy?

**Hint:** Very weak because the 0.1% tail expects less than one observation. Gather more samples and report uncertainty.

### Scenario C: aggregate percentiles

Three instances report p99 values of 100, 200, and 900 ms. Does averaging yield cluster p99?

**Hint:** No. Merge histograms with identical schemas or raw samples.

### Scenario D: coordinated omission

A generator sends a new request only after the previous response finishes. The server pauses 2 seconds and the generator pauses too. What problem can happen?

**Hint:** Requests that should have arrived during the pause are not properly recorded, understating tail latency.

### Scenario E: run-to-run variation

The same binary shows wide p99 differences across runs. What should you inspect?

**Hint:** Host contention, thermal/throttling, cache state, network, dependencies, generator, workload, and warm-up.

### Scenario F: histograms and summaries

You have per-instance p99 summaries without histograms or raw samples. Can you compute exact cluster-wide p99?

**Hint:** Usually no. Isolated quantile summaries do not retain enough information to reconstruct the combined distribution.

### Scenario G: request timeouts

A new version shows lower p99 because many slow requests timed out early. Can this count as an improvement?

**Hint:** Not if looking only at successful latency. Inspect timeout/error rates and contract outcomes.

### Scenario H: cold start

A new version is faster in steady state yet slower at startup. How should it be reported?

**Hint:** Separate cold-start latency from steady-state distribution and evaluate against actual deployment needs.

## 29. Core takeaways

**Latency is a distribution. Percentiles illuminate different regions of the distribution, but only carry meaning when measurement definitions, sample sizes, and aggregation methods are explicit.**

- Mean describes the average; median/p50 describes the midpoint; p95/p99/p99.9 describe tail regions.
- Tail latency and outliers strongly impact user experience even when most requests are fast.
- Percentiles depend on estimator algorithms and sample sizes; report counts and uncertainty.
- Histograms preserve distribution info for aggregation; summary quantiles usually cannot be merged accurately.
- Never average percentiles across instances or sum dependency percentiles to infer end-to-end percentiles.
- Coordinated omission can cause closed-loop benchmarks to understate latency during pauses or congestion.
- Workload models, offered load, concurrency, warm-up, caches, and generators all influence results.
- Run-to-run variation is part of measurement; repeat trials, control the environment, and report spread.
- Statistical significance and practical significance are distinct questions.
- Comparisons require identical boundaries, workloads, units, outcome policies, and histogram schemas.
- Read percentiles alongside throughput, error rates, timeouts, queue age, and SLOs.
- Measure cold start and steady state separately whenever both matter.

Reliable performance measurement is not about chasing the prettiest single number, but understanding **latency distributions, measurement uncertainty, and the conditions producing the results**. This is a universal principle of program and software runtimes, independent of programming language.
