# Throughput, Average Latency, Percentiles, and Distribution Tails

In the **Computer Science System Foundations** module, system performance is evaluated by observing how much work the system completes and how long users must wait. Two commonly used metrics are **throughput** and **latency**. However, looking only at throughput and average latency can miss abnormally slow requests. Percentiles such as p50, p95, and p99 help describe the latency distribution, especially the **tail** where the slowest requests cluster.

A service might process thousands of requests per second yet still force a subset of users to wait several seconds. Conversely, a service with low latency at light load can degrade sharply as queues build up. To evaluate accurately, you need to read metrics together, measure under representative conditions, and understand how the response-time distribution shifts with load.

## Learning Objectives

After this lesson, you will be able to:

- Define throughput and latency, and distinguish processing time from end-to-end response time.
- Calculate throughput from the amount of work completed over a time interval.
- Explain mean, median, and percentiles such as p50, p95, and p99.
- Read latency distribution charts and identify tail latency.
- Explain why a small number of slow requests can heavily affect user experience and distributed systems.
- Describe the relationship between load, queueing, throughput, and latency.
- Design performance measurements with sufficient sample sizes, clear measurement boundaries, and appropriate test loads.
- Avoid mistakes such as averaging percentiles, ignoring failed requests, or falling into coordinated omission during load testing.

## 1. Two Core Questions When Measuring Performance

When evaluating a system, first establish two things:

- How much work does the system complete per unit of time?
- How long does a single unit of work take from start to finish?

The first question leads to throughput; the second leads to latency. The two quantities are related, but neither can replace the other.

### Throughput

**Throughput** is the amount of work a system completes per unit of time. Depending on the system, a unit of work can be a request, transaction, message, task, byte, or record.

Examples of units:

- 800 requests/second (RPS): 800 requests completed every second.
- 120 transactions/second (TPS): 120 transactions completed every second.
- 250 MB/s: 250 megabytes of data processed or transferred every second.
- 40 jobs/minute: 40 jobs completed every minute.

If a system completes \(N\) requests over a time interval \(\Delta t\), the average throughput over that interval is:

\[
X = \frac{N}{\Delta t}
\]

For example, if a service completes 12,000 requests in 60 seconds:

\[
X = \frac{12,000}{60} = 200\ \text{requests/second}
\]

When reporting throughput, specify whether you are counting requests sent, requests admitted by the system, or requests completed successfully. For a service experiencing errors, counting only sent attempts can make throughput appear high even when many requests produce no useful result. You should report arrival rate, successful completion rate, and error rate together.

### Latency

**Latency** is the time from a defined start point until work finishes at a defined end point. For an API, latency is often measured from when the client begins sending a request until the client receives the full response. For an internal component, the measurement boundary might be from when a request enters a queue until processing finishes.

Latency can include many components:

- Time waiting in a queue.
- CPU time executing logic.
- Time waiting on locks or shared resources.
- Time reading/writing memory, caches, or storage devices.
- Time transmitting data over the network.
- Time spent on serialization, deserialization, and processing in downstream dependencies.

Therefore, a measurement that only captures CPU time inside a function does not represent the end-to-end latency perceived by the user. When comparing two latency figures, make sure they share the same start and end boundaries.

## 2. Average Latency and Its Limitations

**Mean latency** (*average latency*) is calculated by dividing the sum of all sample durations by the number of samples:

\[
\bar{t} = \frac{t_1 + t_2 + \cdots + t_n}{n}
\]

Suppose there are 5 requests with latencies of 20, 25, 30, 35, and 90 milliseconds. The mean latency is:

\[
\bar{t} = \frac{20 + 25 + 30 + 35 + 90}{5} = 40\ \text{ms}
\]

The mean is useful when you need a single summary number to compare overall time consumption under identical measurement conditions. However, it is sensitive to extreme values and does not show where the majority of requests fall.

Consider another example with 1,000 requests:

- 980 requests finish in 50 ms.
- 20 requests finish in 1,000 ms.

The mean latency is:

\[
\bar{t} = \frac{980 \times 50 + 20 \times 1,000}{1,000} = 69\ \text{ms}
\]

The figure 69 ms does not make it obvious that 2% of requests had to wait one full second. By reporting only the mean, an operations team can overlook an issue severely affecting a subset of users.

### Median (p50)

The **median** is the middle value after sorting samples in ascending order. Roughly half of the samples have latency less than or equal to the median, and roughly half have latency greater than or equal to it. The median is commonly referred to as **p50**.

In the 1,000-request example above, p50 is 50 ms. This indicates that the typical request in the middle of the distribution is quite fast, but does not imply that all requests are fast. To see the slow portion, higher percentiles are required.

## 3. What Is a Percentile?

A **percentile** is a value below which a given percentage of samples fall. For latency:

- **p50:** 50% of samples have latency no greater than this value.
- **p90:** 90% of samples have latency no greater than this value.
- **p95:** 95% of samples have latency no greater than this value.
- **p99:** 99% of samples have latency no greater than this value.
- **p99.9:** 99.9% of samples have latency no greater than this value.

For instance, if p95 = 180 ms, roughly 95% of requests completed in 180 ms or less, while the remaining ~5% were slower. If p99 = 900 ms, roughly 1% of requests were slower than 900 ms. Percentiles describe positions within a distribution, not an absolute guarantee for every request.

### Computing Percentiles from Samples

One simple calculation sorts \(n\) samples in ascending order and picks the sample at the corresponding rank. Under the *nearest rank* convention, the rank of percentile \(p\) (expressed between 0 and 1) is:

\[
r = \lceil p \times n \rceil
\]

With 1,000 samples, p95 takes the value at rank 950 and p99 takes the value at rank 990 under this convention. Statistical libraries may use different interpolation rules, especially when sample sizes are small. Therefore, when comparing reports across multiple tools, you need to know how each tool computes percentiles.

High percentiles require enough samples. With only 100 requests, p99 effectively reflects one of the very largest samples; with 1,000 requests, p99 is determined around the slowest 10 samples; with one million requests, p99 is anchored by roughly the slowest 10,000 samples. The deeper into the tail you want to observe—such as p99.9 or p99.99—the larger the sample count and the more stable the measurement must be.

### Illustrative Table

For the dataset with 980 requests at 50 ms and 20 requests at 1,000 ms, the values under the nearest-rank convention are:

| Metric | Value | Interpretation |
|---|---:|---|
| Mean | 69 ms | Average duration across all requests |
| p50 | 50 ms | At least half the samples do not exceed 50 ms |
| p95 | 50 ms | 95% of samples do not exceed 50 ms |
| p99 | 1,000 ms | 99% of samples do not exceed 1,000 ms; rank 990 lies in the slow group |
| p99.9 | 1,000 ms | The very slow tail remains clearly visible |

In this dataset, p95 shows the experience of most requests, while p99 exposes the slow group. Both numbers are needed to understand the distribution more completely.

## 4. Distribution Tails and Tail Latency

**Tail latency** is the latency at the slow tail of a distribution, typically observed via p95, p99, p99.9, or higher percentiles. Tail latency matters because a small number of slow requests can create a poor user experience, cause queues to accumulate, or prolong the completion time of a larger job.

Latency in real-world systems is rarely symmetrically distributed like a simple bell curve. Most requests may finish quickly, while a small fraction encounter adverse conditions and drag out much longer. Common causes include:

- **Queue growth:** load approaching or exceeding processing capacity forces requests to wait.
- **Cache misses:** data is absent from cache and must be fetched from a slower memory tier.
- **Resource contention:** multiple threads wait on locks, CPU, memory, disk, or network connections.
- **Garbage collection or pauses:** the runtime pauses part of the work to reclaim memory or perform housekeeping tasks.
- **Slow I/O:** certain disk reads, dependency calls, or network transfers take longer than usual.
- **Network retransmissions:** packet loss triggers retransmission mechanisms and increases completion time.
- **Noisy neighbors:** another workload on the same host, VM, or infrastructure contends for resources.
- **Load-amplifying retries:** slow requests trigger retries, adding extra traffic and pushing the system further into overload.

A system can have an excellent p50 yet a terrible p99. In such cases, further optimizing the common fast path may yield less benefit than finding and fixing the causes of the slow samples.

### Latency Distribution Illustration

```text
Request count
  ^
  |       ******
  |      *********
  |     ***********
  |    *************
  |   ***************
  |  *****************                    *
  | *******************                  **
  +------------------------------------------------> Latency
       fast       p50      p95        p99     very slow
```

This is a conceptual illustration: most samples lie in the low-latency region, while a small number stretch out to the right, forming a tail. The length and shape of the tail depend on the workload, architecture, and system state.

## 5. Why Tail Latency Matters in Distributed Systems

An end-to-end request may need to call multiple sub-services in parallel. If the system only returns a result after all sub-services complete, the response time depends on the slowest sub-service.

Suppose one request calls 100 independent sub-services. Each sub-service has a 99% probability of completing within a given time threshold. The probability that all 100 services complete within that threshold is:

\[
P(\text{all on time}) = 0.99^{100} \approx 0.366
\]

Thus, only about 36.6% of end-to-end requests have all sub-services finish within the threshold; roughly 63.4% have at least one sub-service exceed it. This calculation assumes independent services with identical probabilities; in practice, correlated failures or shared infrastructure can yield different numbers.

This example explains why tail latency can be amplified by fan-out. A sub-service with a good p99 does not guarantee an end-to-end request will achieve a comparable p99 when it must wait on many services.

Ways to mitigate the impact of tail latency include:

- Reducing the number of dependency calls on the critical path.
- Running independent operations in parallel rather than sequentially.
- Setting end-to-end deadlines and propagating remaining time budgets to sub-services.
- Using caches or fallback data when appropriate.
- Using controlled hedged requests for certain read operations, while canceling or ignoring slow duplicates once a valid result arrives.
- Eliminating causes of queueing and resource contention.

Hedged requests can lower latency in some cases, but they also generate extra load. You must cap extra requests and monitor their impact on the system.

## 6. Relationship Between Throughput, Latency, and Load

Throughput and latency change with load. At low load, a system can process requests almost as soon as they arrive. As load increases, CPU, memory, network, or storage devices become busier, and requests may begin queueing. Near saturation, a small increase in load can cause latency to spike rapidly.

A system typically passes through three regimes:

1. **Low load:** spare resources are available; throughput scales roughly with arrival rate and latency remains relatively flat.
2. **High but stable load:** resources are heavily utilized, queues form, and latency rises; throughput may still increase.
3. **Saturation or overload:** completed throughput plateaus or drops, queues grow, and latency and error rates rise sharply.

```text
Throughput                         Latency
    ^                                  ^
    |              ______              |                 /
    |           __/                     |              __/
    |        __/                        |           __/
    |     __/                           |        __/
    |____/                              |_______/
    +--------------------> Load         +--------------------> Load
           saturation                           saturation
```

These two curves only illustrate common trends, not a mandatory shape for every system. A system can lose throughput under overload due to timeouts, retries, thrashing, or cascading failures.

### Little's Law

In a stable system, **Little's Law** relates the average number of items in the system, throughput, and the average time spent in the system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of requests in the system, including both waiting and in-processing requests.
- \(\lambda\): average throughput, measured in requests per second.
- \(W\): average time a request spends in the system, measured in seconds.

For example, a service completes an average of 200 requests per second and each request stays in the system for an average of 0.25 seconds. The average number of requests waiting or being processed is:

\[
L = 200 \times 0.25 = 50\ \text{requests}
\]

Little's Law applies to stable systems with consistent measurement boundaries. It does not claim that increasing concurrent requests always increases throughput; when a system is overloaded, queues can grow without a corresponding increase in throughput.

## 7. Measuring Latency and Throughput Properly

A measurement is useful only when you know exactly what is being measured. Before running a benchmark or load test, specify:

- **Measurement boundary:** measured from when the client sends, when the server receives, when entering a queue, or when processing starts?
- **Unit of work:** incoming requests, completed requests, successful transactions, or bytes processed?
- **Time window:** measured over 10 seconds, one minute, or one hour? Is the warm-up phase excluded?
- **Load conditions:** concurrent clients, arrival rate, data sizes, and read/write ratio.
- **System state:** hot or cold cache, data resident in RAM or fetched from disk, other workloads running concurrently?
- **Error rate:** are timeouts, application errors, and rejected requests tracked separately?

### Using the Right Clock

When measuring durations on the same machine, use a monotonic clock or performance counter, such as `time.perf_counter_ns()` in Python. A calendar clock (*wall clock*) can be adjusted and is unsuitable for accurately taking time differences in benchmarks.

Example of timing an operation:

```python
import time

start_ns = time.perf_counter_ns()
result = perform_request()
end_ns = time.perf_counter_ns()

latency_ms = (end_ns - start_ns) / 1_000_000
```

If measured from the client, the result can include round-trip network time, client-side waiting, server processing, and response receipt time. If measured inside the server, it may exclude network transit time or waiting before the request reaches the server. Both perspectives are useful, provided the boundaries are clearly documented.

### Capturing Distributions Instead of Storing Only Averages

For individual latency samples, store a histogram or dataset to calculate mean, p50, p95, p99, and p99.9. In long-running systems, histograms reduce memory usage compared to storing every sample, but you must choose buckets or structures with adequate resolution in the tail region.

Do not compute p99 on each server and then average those p99 values to produce a cluster-wide p99. Percentiles are not linearly additive. To obtain an aggregate percentile, merge compatible histograms or combine raw samples under the same rules and recompute the percentile.

Similarly, an average of averages is accurate only if each average is weighted by its corresponding sample count. If machine A measured 10 requests and machine B measured 10,000 requests, taking a simple average of their two means will produce a misleading result.

## 8. Coordinated Omission in Load Testing

**Coordinated omission** is a measurement bias that can occur when a load-testing tool only sends a new request after the previous request finishes. When the system slows down, the tool automatically slows its sending rate as well. Right when the system is slowest, the measurement collects fewer samples, making the latency histogram look better than reality under a fixed arrival rate.

For example, suppose a tool aims to generate 100 requests per second using a sequential sender thread. If one request takes 500 ms, the tool waits half a second before sending the next request. During that interval, it fails to generate the requests that an independent traffic source would still have sent. The waiting time of those omitted requests never appears in the statistics.

To reduce this bias:

- Use an **open-loop** load model when simulating an arrival rate independent of response time.
- Schedule send times according to the target rate and record latency even when requests fall behind schedule.
- If using a **closed-loop** load model with a fixed number of clients, explicitly state that this is the load model being measured.
- Monitor send rate, completion rate, in-flight requests, and error counts together.

An open-loop model can generate request rates exceeding processing capacity and cause queues to grow rapidly. Set safety limits for test loads and monitor system health.

## 9. Reading Percentiles Alongside Error Rates and SLOs

A single latency metric does not describe overall service quality. For example, a service might report p99 = 100 ms while rejecting 30% of requests under overload. If latency is computed only over successful requests, the report ignores the portion of users who received no valid result.

When evaluating a service, combine:

- Incoming request throughput and successful completion throughput.
- Error, timeout, and rejection rates.
- p50, p95, p99, or percentiles aligned with service objectives.
- Resource metrics such as CPU, memory, I/O, network, and queue depth.
- Load level, concurrency, and operation mix.

An **SLO** (*Service Level Objective*) is a service-quality target defined by an indicator and a measurement window. For example: 99% of successful read requests over 30 days have latency not exceeding 300 ms. This phrasing must clearly define which requests count, whether errors count as failures against the objective, how sampling is performed, and how percentiles are computed.

SLOs are typically applied to a specific endpoint or operation group. Lumping requests with completely different characteristics into one percentile can mask issues in critical paths. Group metrics by endpoint, transaction type, or region when operationally meaningful.

## 10. Common Misconceptions

**Assuming high throughput implies low latency.** A system can process many requests per second while individual requests wait a long time in queues. Read both metrics together.

**Reporting only average latency.** The average can obscure the tail. Check the median and high percentiles aligned with your service goals.

**Assuming p99 is the maximum latency.** p99 only states that roughly 99% of samples do not exceed that value; the remaining ~1% can be much slower.

**Comparing percentiles from sample sets that are too small.** A handful of samples cannot reliably estimate p99 or p99.9. Use enough samples and an appropriate measurement window.

**Averaging p99 values.** The percentile of an overall dataset is not equal to the average of per-host percentiles. Merge compatible histograms or raw samples and recompute.

**Ignoring failed or timed-out requests.** Counting only successful samples can make latency appear better while actual user experience degrades. Report errors and successful throughput alongside latency.

**Running benchmarks only at low load.** Low-load results do not predict behavior near saturation. Measure across multiple load levels and identify where throughput levels off while latency rises.

**Using calendar wall-clock time to measure durations.** Clock adjustments can skew measurements. Use a monotonic clock or performance counter.

## 11. Performance Evaluation Workflow

A practical workflow can include:

1. **Define objectives:** what throughput is needed, what maximum p95/p99 is acceptable, and what error rate is tolerated?
2. **Select a representative workload:** specify read/write ratios, payload sizes, key distributions, client counts, and access patterns.
3. **Define measurement boundaries:** agree on start points, end points, and how failed requests are handled.
4. **Run across multiple load levels:** start low and step up rate toward saturation; observe throughput, latency, and queues.
5. **Collect distributions:** record histograms and p50/p95/p99; collect enough samples and avoid coordinated omission.
6. **Identify tail causes:** correlate slow requests with logs, traces, GC pauses, cache misses, retries, I/O, and resource contention.
7. **Change one variable in a controlled manner:** re-measure under the same workload, environment, and duration for a fair comparison.
8. **Evaluate trade-offs:** verify that higher throughput does not push latency or error rates past targets.

When investigating the root cause of a slow request, distributed tracing can connect timing across the client, gateway, and each downstream service. Histograms reveal the overall distribution; traces help locate the specific hop responsible for the tail.

## Key Takeaways

Throughput measures the amount of work completed per unit of time; latency measures the time a unit of work takes to complete within chosen boundaries. The mean provides a general summary but can hide very slow requests. Percentiles such as p50, p95, and p99 show positions in the distribution, while tail latency focuses on the slowest requests. As load increases, queueing can cause latency to rise rapidly even as throughput approaches its ceiling. Accurate evaluation requires sufficient samples, a monotonic clock, error tracking, avoiding coordinated omission, and reading throughput, percentiles, and resource states together under consistent workload conditions.
