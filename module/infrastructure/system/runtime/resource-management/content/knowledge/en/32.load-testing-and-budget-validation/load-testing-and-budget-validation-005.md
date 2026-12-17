# Measuring Latency Percentiles and Avoiding Coordinated Omission Bias

## Why Measure Latency Properly?

A load test needs more than just knowing how many requests per second the system can process. You need to know how long callers wait, especially in the tail of the distribution where some requests are vastly slower than the majority. A benchmark reporting a low p99 while omitting requests that should have been sent when the system was congested can create a false sense of security.

This lesson explains how to compute and interpret latency percentiles, how to store distributions using histograms, how to choose open-loop or closed-loop load generation models, and how to avoid coordinated omission. The objective is to produce measurements that reflect the wait times clients actually experience under a defined arrival pattern.

## 1. Latency and Percentiles

### 1.1. What Is Latency?

Latency is the elapsed time from a defined start point to a completion point. For request-response interactions, explicitly specify whether you are measuring:

- Client-observed latency: from when the client begins sending the request until the full response is received.
- Scheduled-to-completion latency: from when the request was scheduled to be issued until the response is received; this can include generator scheduling lag.
- Queue wait: time a request waits for a worker, connection, or slot.
- Server processing time: time the server spends processing after receiving the request.
- Dependency latency: time spent calling a database, HTTP service, broker, or filesystem.

These markers answer different questions. User-facing SLOs typically care about client-observed end-to-end latency. Scheduled-to-completion is useful in open-loop load tests because it does not hide delays caused by the load generator falling behind schedule.

### 1.2. What Is a Percentile?

The p-th percentile is the value at or below which p percent of observations fall, under the chosen quantile convention. For example, p95 = 240 ms means roughly 95% of requests in the sample set completed in 240 ms or less; roughly 5% took longer.

| Percentile | Interpretation | Operational question |
|---|---|---|
| p50 | Median | How long does a typical request take? |
| p90 | 90% of samples do not exceed this value | Where does the slower portion begin? |
| p95 | 95% of samples do not exceed this value | Is tail latency affecting a significant group? |
| p99 | 99% of samples do not exceed this value | Where is the slowest 1% of requests? |
| p99.9 | 99.9% of samples do not exceed this value | Is the far tail violating deadlines/SLOs? |

A percentile is always tied to a specific sample set, endpoint/operation, workload, time window, and environment. The p99 of the login endpoint during 5 peak minutes cannot substitute for the p99 of the entire service over 24 hours.

### 1.3. Simple Nearest-Rank Calculation

Given N latency values sorted in ascending order, the nearest-rank percentile p has rank:

    rank = ceil(p * N)

Where p is expressed as a proportion from 0 to 1, and rank is 1-indexed. The value at position `rank` is the nearest-rank percentile. Libraries may use interpolation or different estimators, so two tools can produce slightly different results on the same data.

For example, 10 requests with sorted latencies:

    10, 12, 14, 15, 16, 18, 20, 25, 40, 100 ms

p90 has rank `ceil(0.90 * 10) = 9`, so p90 = 40 ms. p99 has rank `ceil(0.99 * 10) = 10`, so p99 = 100 ms. With very small samples, tail percentiles reflect almost exclusively the last few data points; never use 10 requests to draw conclusions about production p99.

### 1.4. A Good p50 Does Not Mean a Good Tail

Suppose 99 requests take 20 ms and one request takes 2 seconds. The median stays near 20 ms, while the slowest request severely impacts its caller. If that request holds a connection, worker, or lock for a long time, it can also raise latency for other requests.

Therefore, dashboards should display at least p50, p95, and p99 alongside throughput and error rate. For systems with strict deadlines or heavy fan-out, p99.9 can be useful if sample counts and histogram resolution are sufficient.

### 1.5. Max Does Not Replace Percentiles

The maximum depends heavily on sample count and is often dominated by a single outlier. As traffic grows, the probability of observing an extreme value rises even if the underlying distribution has not changed. Use max as a supplementary signal, not as a stable representation of tail latency.

### 1.6. Sample Size Determines Tail Reliability

High percentiles are only reliable when there are enough observations in the tail. The expected number of samples above percentile p is:

    tailSamples = N * (1 - p)

At p99, 10,000 requests yield only about 100 samples in the 1% tail. At p99.9, 10,000 requests yield only about 10 samples in the 0.1% tail. Getting roughly 1,000 observations in the 0.1% tail requires approximately 1,000,000 requests.

| Request count | Expected samples above p99 | Expected samples above p99.9 |
|---:|---:|---:|
| 1,000 | 10 | 1 |
| 10,000 | 100 | 10 |
| 100,000 | 1,000 | 100 |
| 1,000,000 | 10,000 | 1,000 |

This is an expected value calculation, not a confidence interval guarantee. With low traffic, tail percentiles can jump wildly between windows. Extend test duration or raise request count in a controlled manner; do not interpret p99.99 from a small sample.

## 2. Histograms and Storing Latency Distributions

### 2.1. Why Are Histograms Needed?

If you store only averages or precomputed percentiles, you cannot accurately reconstruct the underlying distribution to recompute percentiles when changing windows or merging multiple instances. Histograms retain observation counts across buckets or bins, enabling quantile estimation and distribution comparison.

A histogram should include:

- Bucket boundaries or bin structure matching the latency range.
- Counts within each bucket/bin.
- Total observation count and optionally the sum to compute the mean.
- Sufficient resolution around SLO thresholds and the tail region of interest.

### 2.2. Choosing Appropriate Buckets

With cumulative bucket histograms, each bucket typically represents the count of observations with latency less than or equal to the upper bound. Buckets should be denser in regions with critical transitions, such as around 100 ms, 250 ms, 500 ms, and 1 s if those are SLO milestones.

Buckets that are too wide produce coarse quantile quantization; buckets that are too dense increase cardinality, memory, and telemetry cost. Select boundaries from real latency distributions and operational thresholds.

### 2.3. HDR Histograms and Precision

HDR Histogram stores latencies over a wide range with controlled precision, making it suitable for benchmarks examining p99/p99.9. Configure `highestTrackableValue`, `lowestDiscernibleValue`, and significant digits appropriate to the measurement unit.

For instance, if latency is recorded in microseconds, the range must accommodate valid timeouts and outliers. If `highestTrackableValue` is too low, out-of-range samples may be rejected or inaccurately represented depending on the API; do not let a 30-second timeout be truncated because the histogram only tracks up to 5 seconds.

You can retrieve counts and percentiles from HdrHistogram after recording samples:

    long sampleCount = histogram.getTotalCount();
    long p99Micros = histogram.getValueAtPercentile(99.0);
    long p999Micros = histogram.getValueAtPercentile(99.9);

Returned values are in the same unit used when recording. Always report `sampleCount` alongside percentiles so readers can judge tail reliability.

### 2.4. Merge Histograms, Do Not Average Percentiles

Suppose instance A has 10,000 requests with p99 = 100 ms, and instance B has 100 requests with p99 = 2 seconds. Averaging the two p99s into 1.05 seconds is not the p99 of the overall system. It ignores sample counts and the distribution shape of each instance.

To compute an aggregate percentile:

1. Collect histograms/bucket counts from each instance using the same unit and compatible structure.
2. Sum counts per bucket or merge histograms via the library API.
3. Compute percentiles from the merged distribution.

Never directly add histograms with different units, boundaries, or ranges. If conversion is unavoidable, normalize before merging and explicitly document the approximation error.

### 2.5. Separate Distributions by Operation and Status

Do not merge every endpoint into a single histogram if their latency profiles differ. Split by bounded-cardinality operation/route, workload class, or dependency. Also track successes and failures; timed-out requests must not be omitted from reports simply because they lack a successful response.

## 3. Coordinated Omission

### 3.1. Definition

Coordinated omission occurs when a load generator sends the next request only after the previous request finishes or a worker becomes free. When the service slows down, the load generator itself slows down its request emission. Arrivals that should have occurred while the service was busy are never generated and thus produce no corresponding latency samples.

As a result, the benchmark can report lower latency than clients experience in an environment whose arrival rate is independent of response time. This is a bias caused by load generation coordinating with system state.

### 3.2. Example of a Single Closed-Loop Virtual User

Suppose a client sends a request, waits for the response, and then sends the next request. When the server normally takes 10 ms, the client can emit roughly 100 requests/second. If the server pauses for 1 second, the client sends only one request during that second and waits. During the server pause, subsequent arrivals are skipped.

If the real workload is 100 requests/second from many independent users, roughly 100 requests should have arrived during that 1-second pause. Those requests would have queued behind the pause once the server recovered, yet a closed-loop generator never creates them and therefore fails to measure the resulting queueing latency.

### 3.3. Why Is It Called Coordinated?

The load generator and the system under test are both paced by response progress: a slow service slows the generator's emission. The missing samples coincide precisely with the periods of worst latency, so the histogram omits the exact interval that needed measuring.

### 3.4. Impact on Results

Coordinated omission can:

- Make p95/p99/p99.9 lower than the latency a fixed-arrival workload would experience.
- Mask queue buildup and wait times following GC pauses, lock contention, or dependency stalls.
- Make the system appear to meet target throughput even though the target arrival rate was not sustained.
- Skew comparisons between two versions if one version exhibits different long pauses or latency spikes.

This does not mean all closed-loop tests are useless. Closed-loop testing is appropriate for answering questions about a fixed number of concurrent users with think time; bias occurs when interpreting those results as a fixed arrival-rate workload or ignoring the omitted requests.

### 3.5. Timeline Example

    Time:          0 ms        10 ms        20 ms       ... 1000 ms
    Expected load: req req req req req req req req req ... req
    Closed-loop:   req ---- waiting for response (server stalled) ---- next req

During the stall, expected arrivals keep arriving on schedule; the closed-loop generator does not create those requests. When the server resumes, the real workload has a backlog whereas the closed-loop test may have only a single waiting request.

## 4. Choosing a Load Generation Model

### 4.1. Closed-Loop Workload

Closed-loop tests typically have a fixed virtual user count. Each user sends a request, waits for a response, possibly pauses for think time, and sends the next request. Request rate drops automatically when latency increases.

Appropriate when reality consists of an interactive group of users whose pace depends on responses, such as users waiting for a page to load before clicking again. Report concurrency, throughput, and latency together; do not infer fixed arrival-rate capacity from closed-loop runs.

### 4.2. Open-Loop Workload

Open-loop tests issue requests according to an arrival schedule independent of response times, such as 500 requests/second or Poisson arrivals. When the server slows down, arrivals continue on schedule and queueing/backlog appear in the results.

Appropriate for validating whether a service handles a target arrival rate, bursts, deadlines, and saturation points. Bound outstanding requests and define behavior when the generator cannot keep up so the load generator itself does not exhaust its resources.

### 4.3. Constant-Rate and Poisson Arrivals

Constant-rate generation creates nearly uniform inter-arrival spacing, useful for capacity testing and controlled comparisons. Poisson arrivals create exponentially distributed random inter-arrival times, often used to model more independent arrivals in certain systems.

Choose the distribution according to production traffic. Do not assume Poisson is always accurate; real traffic can be bursty, seasonal, correlated, or batched. You can replay anonymized arrival traces when reliable data exists.

### 4.4. Closed-Loop and Open-Loop Can Be Complementary

Use closed-loop to understand the experience of a given concurrency/user population. Use open-loop to test the system at a defined arrival rate and observe queueing under overload. Clearly state the model in reports so measurements with different assumptions are not compared directly.

## 5. Avoiding and Correcting Coordinated Omission

### 5.1. Prefer Independent Scheduled Load Generation

With an open-loop generator, determine the scheduled arrival time before sending. Record at least:

- Scheduled time: when the request was supposed to be issued.
- Actual start time: when the generator actually began sending.
- Completion time: when the full response was received or timed out.
- Scheduling lag: actual start minus scheduled time.
- End-to-end latency: completion minus scheduled time.

Scheduled-to-completion latency includes time lost when the generator falls behind schedule. Measuring only completion minus actual start lets an overloaded generator make metrics look better by silently emitting fewer requests than targeted.

### 5.2. Using Correction for Closed-Loop Histograms

Some histogram libraries can compensate for coordinated omission by recording synthetic fill-in values over the interval where scheduled arrivals would have occurred. In Java's HdrHistogram, `recordValueWithExpectedInterval(value, expectedIntervalBetweenValueSamples)` records the measured value along with compensating values spaced by the expected interval.

Conceptual example:

    long measuredMicros = elapsedMicros;
    long expectedIntervalMicros = 10_000;

    histogram.recordValueWithExpectedInterval(
            measuredMicros, expectedIntervalMicros);

If a request takes 100 ms while the workload expects one arrival every 10 ms, correction inserts observations representing the arrivals skipped during the wait. Verify the exact API/version and time units of your library.

### 5.3. Correction Is an Estimate, Not Replayed Requests

Histogram correction only adjusts the latency distribution based on an assumed expected arrival interval. It does not actually send the skipped requests, create queues, consume corresponding workers/connections/memory, or reproduce backlog-induced contention.

Therefore:

- Use open-loop load when verifying capacity at a fixed arrival rate.
- Use correction to reduce bias when analyzing existing closed-loop results.
- Clearly label raw and corrected histograms; do not overwrite raw data in a way that hides how numbers were produced.
- Do not apply correction if the expected interval does not reflect the real workload.

### 5.4. Do Not Double-Correct

If the generator already measures latency from the scheduled arrival time, that value already includes scheduling delay/queueing prior to sending. Do not apply coordinated-omission correction on top of it as if the data were raw closed-loop data, as that would double-count delays.

When using a tool with automatic correction, check the report to see whether percentiles are raw or corrected and where the expected interval came from.

### 5.5. Choose Expected Interval Carefully

The expected interval must be based on the arrival pattern, not average latency. At a constant rate of 200 requests/second, the expected interval is roughly 5 ms. Under Poisson arrivals, actual intervals vary; correction based on a single fixed interval is only an approximation.

For bursty workloads or multiple classes with different arrival rates, split histograms by class/arrival stream or use a matching open-loop schedule. A single shared expected interval can mis-compensate.

## 6. Measuring Time Accurately

### 6.1. Use a Monotonic Clock

In Java, use `System.nanoTime()` to measure duration:

    long start = System.nanoTime();
    Response response = client.execute(request);
    long elapsedNanos = System.nanoTime() - start;

Do not use `System.currentTimeMillis()` to compute elapsed latency because wall clocks can jump due to NTP, clock adjustments, or system time changes. Wall-clock timestamps can be used to place events on a timeline, but durations must come from a monotonic clock.

### 6.2. Maintain Consistent Units

Pick a standard unit for histograms and metrics, such as microseconds or nanoseconds. Convert at the recording boundary and include the unit in metric names. Avoid mixing milliseconds and microseconds when merging histograms or computing percentiles.

Rounding too early can collapse many short latency samples into zero or the same bucket. If sub-millisecond measurement is needed, preserve microsecond/nanosecond precision in the recorder and format only at display time.

### 6.3. Define Start and End Points Precisely

For HTTP clients, decide whether latency ends at the first byte or after receiving the full response body. For streaming, measure time-to-first-byte and total response duration separately. For async operations, measure from scheduled submission to the completion callback if that reflects caller experience.

Record queue wait, connection acquisition, DNS/connect/TLS, and server processing separately when root-cause analysis is needed. Do not sum phases if they overlap or are already included within end-to-end duration.

### 6.4. Timeouts and Unfinished Requests

Timed-out requests must not be dropped from reports as if they never happened. If a request times out after 2 seconds, observed latency is at least 2 seconds and the outcome is timeout. Report:

- Latency of successfully completed requests.
- Latency of failed requests by error class.
- Timeout count/rate and configured timeout.
- Canceled/rejected request counts.
- Scheduled arrivals that were unsent or dropped.

Recording only successful request latencies makes p99 look artificially better whenever the slowest requests time out and drop out of the histogram. You can record timeout durations into the latency histogram while keeping a separate outcome counter; document this convention in the report.

### 6.5. Generator Scheduling Lag

For open-loop tests, measure the difference between actual start and scheduled arrival. If generator CPU, network, or thread pools cannot keep up, scheduling lag rises and the target arrival rate is no longer achieved.

Report target arrival rate, achieved arrival rate, scheduling lag percentiles, dropped/late arrivals, and outstanding request counts. Do not claim a test met its target if the achieved rate was significantly lower without explanation.

## 7. Designing an Open-Loop Load Generator

### 7.1. Independent Arrival Scheduling

The generator must compute scheduled arrival times according to the target rate. For example, constant-rate:

    intervalNanos = 1_000_000_000 / targetRequestsPerSecond
    nextScheduled = monotonicNow()

    while (testIsRunning()) {
        scheduled = nextScheduled
        nextScheduled += intervalNanos
        submitAtScheduledTime(scheduled)
    }

This is pseudocode; real implementations need an accurate scheduler, drift handling, and must ensure the load-emitting loop is never blocked by responses.

### 7.2. Bounding In-Flight Requests and Handling Generator Overload

Do not allow an unbounded request queue in the load generator. Set max in-flight limits, memory budgets, and timeouts. When limits are hit, record missed/rejected arrivals along with their scheduled timestamps; never silently shift the schedule or lower the target rate.

If the generator lacks capacity, add generator workers/hosts or lower the target rate and explicitly document the limit. The generator must have CPU, network, socket, ephemeral port, and memory headroom so it does not skew results.

### 7.3. Computing Achieved Arrival Rate

Count requests that actually started within the window, keeping separate counts for:

- Scheduled arrivals: requests scheduled per target rate.
- Started arrivals: requests the generator actually began sending.
- Completed responses: requests reaching a final outcome.
- Rejected/dropped arrivals: requests not emitted due to generator limits or policy.
- In-flight at end: requests still running when the window closes.

Do not use completed response rate as arrival rate when the system has a backlog. Completed throughput can be lower than arrival rate, with the gap reflecting growing backlog.

### 7.4. Closed-Loop Tests Must Record Concurrency and Think Time

When using closed-loop tests, record virtual user count, think-time distribution, connection reuse, pacing policy, and concurrency limits. When latency increases, achieved request rate drops; this is a property of the workload model, not proof that the service sustains a fixed arrival rate.

### 7.5. Open-Loop Overload and Backpressure

When arrival rate exceeds service capacity, queues grow until bounds are reached. The test must define expected behavior:

- Bounded queues and maximum wait time.
- Admission rejection or load shedding when capacity runs out.
- Request deadlines and timeout propagation.
- Retry policy with backoff/jitter, or retries disabled during benchmarking.
- How dropped/rejected requests and user-visible errors are measured.

Do not let the generator immediately retry every rejected request, as a retry storm alters the arrival pattern and creates a different workload.

## 8. Aggregating Percentiles in Metrics Systems

### 8.1. Histograms Are Aggregatable

With Prometheus-style classic histograms, each bucket is a cumulative count per upper bound. You can sum bucket counts across instances sharing the same metric/label dimensions and apply a quantile function to the combined histogram to estimate percentiles. Results remain estimates bounded by bucket resolution.

Never sum or average precomputed per-instance percentiles. If an exporter only exposes summary quantiles like per-process p95/p99 without distribution buckets, those quantiles cannot be accurately merged into a service-wide quantile.

### 8.2. Histogram Buckets and SLO Boundaries

If an SLO requires 99% of requests under 300 ms, place a bucket boundary at or near 300 ms to count SLO compliance directly. If buckets only exist at 250 ms and 500 ms, quantile estimates around 300 ms will be coarse.

Native histograms or HDR histograms can provide different bin structures. Understand whether your exporter outputs bucket counts, native histograms, or summary quantiles before writing queries.

### 8.3. Do Not Mix Incompatible Dimensions

When aggregating, preserve meaningful dimensions such as service, operation, status class, region, and workload class. Mixing a fast endpoint with a slow batch endpoint can hide the tail of a critical operation in the combined percentile. Mixing regions with different network latencies requires showing both global and per-region views.

### 8.4. Percentile Windows and Traffic Volume

Percentiles over 1-minute windows can swing wildly when request volume is low. Longer windows are more stable but smooth out brief spikes. Display request counts alongside percentiles and trigger tail alerts only when sample counts satisfy policy thresholds.

Never average 1-minute p99s to compute a 1-hour p99. Merge histograms/counts across the full window or recompute quantiles from raw observations if available.

## 9. Repeatable Percentile Benchmarking Process

### 9.1. Preparing the Workload

Before running, define:

- Operations/endpoints and request mix matching production traffic.
- Payload sizes, response sizes, cache hit/miss rates, and test data.
- Arrival model: constant-rate, Poisson, trace replay, or closed-loop user population.
- Target arrival rate, concurrency cap, think time, and ramp profile.
- Timeouts, retries, connection reuse, TLS, and protocol version.
- Latency percentile SLOs and deadlines to verify.

Keep request mix and data consistent across compared versions. If payloads or cache states change, document them because they alter CPU, memory, I/O, and latency distributions.

### 9.2. Test Phases

1. **Warm-up:** initialize JIT, connection pools, caches, and runtime; do not mix warm-up with steady-state results.
2. **Ramp-up:** increase arrival rate by steps or slope to observe the onset of queueing/saturation.
3. **Steady-state:** hold target arrival rate long enough to collect sufficient samples and observe GC, pools, queues, CPU, and memory.
4. **Burst:** apply a timed spike to test headroom, queues, and recovery.
5. **Soak:** sustain steady load over an extended period to detect memory/resource leaks and latency drift.
6. **Cool-down:** stop new arrivals, wait for in-flight requests to finish or time out, and observe queues/resources returning to baseline.

Exclude ramp-up, warm-up, and cool-down data from steady-state percentiles when measuring steady-state capacity. Those phases can still be reported separately because they reflect startup and recovery behavior.

### 9.3. Environmental Conditions

Record CPU/memory limits, replica count, instance type, JDK/runtime version, GC, heap size, thread/connection pool sizes, network path, database/dataset, and monitoring overhead. Verify no other jobs or tests compete for resources on the same hosts.

Keep load generator and server setups consistent. If the generator sits in another region or traverses a proxy/WAF unlike production, measured latency includes that network path; do not compare it directly with a same-host benchmark.

### 9.4. Repetitions and Comparison

Run multiple repetitions with identical configuration and adequate cooldowns for the system to return to baseline. Report the median across runs along with variability; do not cherry-pick the run with the lowest p99.

If results differ significantly, check noisy neighbors, GC phases, cache state, database background activity, autoscaling, and generator lag. Never merge histograms from runs with different workloads or configurations into a single distribution.

## 10. Validating Resource Budgets Using Latency Distributions

### 10.1. Plotting the Load Curve

Run increasing arrival rate levels and record at each level:

- Scheduled/achieved arrival rate and completed throughput.
- p50, p95, p99, and p99.9 if sample counts permit.
- Error, timeout, reject, and dropped-arrival rates.
- CPU usage/throttling, post-GC heap, and RSS/cgroup memory.
- Active workers, queue depth/age, connection pool pending, and FD/socket usage.

Saturation typically appears when throughput stops scaling proportionally with arrival rate, queues/latencies rise sharply, or errors/rejections climb. Do not determine capacity solely from CPU usage or completed request counts.

### 10.2. Capacity Must Be Tied to Latency Objectives

A configuration meets its capacity budget only if it sustains the target arrival rate for the specified duration, percentiles stay within latency SLOs, errors/timeouts stay within budget, and resources retain sufficient headroom for bursts and recovery.

For example, a service might complete 2,000 requests/second while p99 jumps from 180 ms to 4 seconds above 1,500 requests/second. Peak throughput is not useful capacity if deadlines/SLOs are already violated.

### 10.3. Checking Queueing and Little's Law

In steady state, Little's Law states:

    AverageInFlight = ArrivalRate * AverageTimeInSystem

If arrival rate is 500 requests/second and average time in system is 200 ms, average in-flight requests are roughly 100. When latency rises, in-flight/queued work also increases if arrival rate remains constant.

This is an average relationship in a stable system—do not use it to derive p99 or make exact predictions while the system is destabilizing. When backlog grows continuously, the steady-state assumption no longer holds.

### 10.4. Separating Percentiles by Phase and Workload Class

Report latencies separately for interactive, background, read/write, cache hit/miss, or critical request classes. High-volume slow workloads can degrade aggregate percentiles even while critical operations stay fast; conversely, high-volume lightweight traffic can mask the tail of interactive operations when looking only at averages or totals.

### 10.5. Example Results Table by Load Level

| Target arrivals/s | Achieved arrivals/s | Completed/s | p50 | p95 | p99 | Error/timeout | Resource note |
|---:|---:|---:|---:|---:|---:|---:|---|
| 500 | 500 | 500 | 35 ms | 80 ms | 140 ms | 0.01% | Low queue, CPU has headroom |
| 1,000 | 1,000 | 998 | 42 ms | 110 ms | 260 ms | 0.05% | Brief pool pending |
| 1,500 | 1,500 | 1,430 | 70 ms | 450 ms | 1.8 s | 1.2% | Queue growing, CPU throttling |

Figures above only illustrate presentation format. Actual reports must include request counts, measurement windows, arrival model, raw/corrected histograms, and sufficient metadata to reproduce.

## 11. Common Latency Measurement Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Reporting only average | Masks tail latency | Report p50/p95/p99 and counts |
| Using closed-loop to claim fixed arrival capacity | Skips arrivals when service slows | Use open-loop or state workload model clearly |
| Recording latency only for successes | Dropped timeouts/errors make p99 look falsely good | Record failure outcomes and latencies separately |
| Averaging p99 across instances | Does not produce valid aggregate p99 | Merge histograms/bucket counts |
| Using p99.9 with few samples | Unstable tail estimates | Increase sample size and publish counts |
| Histogram range too low | Timeouts/outliers overflow or get dropped | Set `highestTrackableValue` large enough |
| Buckets too wide around SLO | Inaccurate quantile estimates | Place bucket boundaries near SLO thresholds |
| Generator emits below target | Benchmark underestimates load | Measure scheduled/started/achieved and lag |
| Measuring only from actual send time | Hides generator scheduling lag | Also measure scheduled-to-completion |
| Applying both correction and scheduled latency | Double-compensates coordinated omission | Pick one approach and document clearly |
| Mixing warm-up into steady-state | Percentiles do not represent target phase | Separate histograms by phase |
| Using wall clock for duration | Clock adjustments corrupt latency | Use a monotonic clock |
| Merging diverse endpoints/workload classes | Masks tails of critical operations | Keep meaningful dimensions |
| Looking only at max | Outliers and sample count drive volatility | Use percentiles and sample counts |

## 12. Load Test Result Review Checklist

Before concluding a service meets latency/resource budgets, verify:

1. Are latency start/end points clearly defined?
2. Are durations measured with a monotonic clock and consistent units?
3. Are p50/p95/p99/p99.9 supported by adequate sample counts?
4. Are request counts and histogram resolution/range sufficient for the tail?
5. Are histograms merged properly without averaging percentiles across instances/runs?
6. Is the arrival model open-loop or closed-loop, and does it match the question being answered?
7. Was coordinated omission checked or the correction policy explicitly documented?
8. Are scheduled-to-completion, actual start, and generator scheduling lag measured?
9. Are target, achieved, completed, dropped, and in-flight request counts complete?
10. Are timeouts, errors, rejections, and cancellations included in the report?
11. Are warm-up, ramp, steady-state, burst, soak, and cool-down separated?
12. Does the generator have sufficient CPU/network/socket/memory headroom?
13. Are resource metrics and service SLOs aligned over the same measurement window?
14. Are configuration, dataset, request mix, JDK, replicas, and runtime limits recorded for reproducibility?
15. Are capacity conclusions based on latency SLOs and error budgets rather than peak throughput?

## Conclusion

Percentiles describe the tail of a latency distribution, but are meaningful only when sample set, window, workload, and quantile methodology are clearly defined. p99/p99.9 require adequate samples; histograms need appropriate range and resolution; aggregating across instances requires merging bucket counts/histograms rather than averaging percentiles.

Coordinated omission occurs when a load generator waits for responses before sending the next request, omitting arrivals that should have occurred while the service was slow. Independent open-loop scheduling measures fixed arrival rates and real queueing; histogram correction can reduce bias in existing closed-loop data but cannot recreate missing backlogs or resource contention. Never apply double correction when latency is already measured from scheduled arrival time.

A trustworthy benchmark measures using a monotonic clock, accounts for timeouts/errors/dropped arrivals, verifies the generator meets target rates, and separates load phases. Combine latency percentiles with throughput, queueing, CPU, heap/native memory, threads, connection pools, and SLOs to find useful capacity. Capacity is achieved only when the system sustains the target arrival rate within latency/error budgets with adequate headroom and recovery capability.
