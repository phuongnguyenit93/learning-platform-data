# Measuring Throughput and Latency Percentiles Under Load

A reactive pipeline can complete rapidly in small tests yet degrade markedly when many requests arrive concurrently. To evaluate performance, measure at least two dimensions: how much work the system processes per unit of time, and how long callers wait per request. *Throughput* reflects processing rate; *latency* describes per-request response time. Under rising load, these two quantities must be read alongside error rates, active request counts, and resource utilization.

Averages alone fail to capture user experience. A system with low mean latency can still have a subset of very slow requests. Therefore, inspect percentiles such as p50, p90, p95, and p99, measured over a stable load window with a representative workload. In Project Reactor, measurement must also account for subscriptions, cancellation, backpressure, schedulers, connection pools, and queues sitting between asynchronous components.

## 1. Clearly define the quantities to measure

Before running load tests, define where each metric starts and ends. Without consistent definitions, two benchmark runs can measure different intervals and become incomparable.

| Quantity | Meaning | Interpretation |
| --- | --- | --- |
| Offered throughput | Rate at which the load generator sends requests | Requested load level |
| Achieved throughput | Requests the system completes per second | Rate the system actually handles |
| Successful throughput | Requests completing successfully per second | Useful service rate |
| Error rate | Fraction ending in error, timeout, or contract violation | Reliability under load |
| Latency | Time from defined start to defined completion | Wait time experienced by callers |
| In-flight requests | Requests concurrently being processed at an instant | Actual concurrency level |
| Queue depth | Tasks waiting inside queues | Indicator of work buildup |

For HTTP APIs, client-side latency is typically measured from when the client starts sending a request until the full response body is received. Server-side timers may measure only in-application processing, excluding DNS, TCP/TLS, gateways, network, or client body reading. Always state whether you are reporting end-to-end latency or internal service duration.

For streaming endpoints like NDJSON or SSE, a single request can stay open for a long time and emit many elements. In those cases, measure *time to first byte*, inter-element gaps, stream lifetime, and time to the final element separately. Never compare completion time of an infinite stream with latency of a finite JSON response.

## 2. Throughput is completed work per unit of time

Throughput is typically expressed in requests/second (RPS), operations/second, or messages/second. If 12,000 requests complete over a 60-second measurement window, achieved throughput is:

\[
\text{throughput} = \frac{12.000}{60} = 200\ \text{request/second}
\]

Report total throughput and successful throughput separately. If the load generator sends 300 RPS yet the service completes only 180 RPS successfully, the remainder may be waiting, timing out, rejected, or failing. Looking only at total sent requests overstates serving capacity.

During steady load, throughput can be computed from completion counters:

\[
\text{successful RPS} = \frac{\Delta\text{successful requests}}{\Delta t}
\]

Do not count in-flight requests as completed. With retries, decide whether metrics count a caller's logical request or individual attempts to dependencies. Both views are useful, but name them distinctly so retries are not double-counted as multiple successful user requests.

## 3. Read latency percentiles instead of averages alone

Percentile pX is the threshold below or equal to which X percent of samples fall. For example:

- p50 is the median: half of requests are faster than or equal to this value.
- p90 means 90% of requests finish within that threshold.
- p95 means 95% of requests finish within that threshold.
- p99 means 99% of requests finish within that threshold; the slowest 1% exceed it.

Suppose a test reports p50 = 45 ms, p95 = 180 ms, and p99 = 900 ms. Most requests respond quickly, yet a small slice experiences much higher delay. Reporting only a 70 ms mean obscures nearly one-second tail latency.

| Metric | Question answered |
| --- | --- |
| p50 | What is the typical experience in the middle of the distribution? |
| p90/p95 | Where do slower-than-normal requests sit? |
| p99 | Does tail latency threaten SLAs/SLOs? |
| max | Are there extreme outliers needing investigation? |
| mean | What is the overall average time per request? |

Percentiles cannot be accurately summed or averaged across machines. For instance, you cannot average instance A's p99 and instance B's p99 to get cluster-wide p99. To aggregate percentiles across instances, collect mergeable histogram buckets and compute quantiles from the combined histogram, or use a centralized distribution measurement system.

p99 also requires sufficient sample counts. With only a few hundred requests, the top 1% tail contains just a handful of observations, causing p99 to swing wildly. Run long enough and generate enough requests for reliable tail percentiles, and always report sample count alongside measurement duration.

## 4. Choose an appropriate workload model

Two common load models are closed workload and open workload.

A **closed workload** uses a fixed number of virtual users. Each user sends a request, waits for the response, and then sends the next request. When the service slows down, the generator's own emission rate slows down too. This suits modeling a fixed group of users who wait for results before acting again.

An **open workload** generates requests at a predefined arrival rate without slowing down just because responses slow down. For example, a system receives an average of 500 requests per second from many independent clients. This suits testing capacity under a target arrival rate and observing what happens when arrivals exceed processing capacity.

| Model | Control | Strengths | Risk if misused |
| --- | --- | --- | --- |
| Closed | Fixed user/concurrency count | Matches users waiting for responses before continuing | Can drop offered load when the service slows, masking overload |
| Open | Fixed arrival rate or requests/second | Reveals how the system reacts to independent request rates | Requires bounding the generator and handling tool-side backlogs |

In an open workload, if the system completes only 300 RPS while the generator keeps sending 500 RPS, waiting requests can climb continuously. That indicates the system is not in steady state at that load. Never record latency only for completed requests while ignoring queued or dropped requests.

## 5. Avoid coordinated omission in load tests

Coordinated omission happens when a load generator sends a new request only after the prior one finishes, or skips scheduled send times while the system is slow. When the service pauses or saturates, the generator slows down alongside it and fails to record all requests that would have waited. Reported latencies can look artificially better than reality.

To reduce this distortion:

- Use open workloads when user arrival rates are independent of response times.
- Record offered load, achieved throughput, and waiting request counts simultaneously.
- Pick tools supporting scheduled arrival-rate pacing and proper latency accounting; verify how the tool handles delayed sends.
- Do not exclude timeouts or failed requests from tail latency reports without reporting failure/drop rates explicitly.
- Monitor generator send delays; an under-paced generator skews measurements too.

Closed workloads remain valid for workflows where real users genuinely wait for responses. When using them to size capacity, recognize that incoming request rates shrink as latency grows and do not simulate steady external arrival streams.

## 6. Design phases of a load test

A load test can include multiple phases, each answering a different question:

1. **Baseline:** low load to verify functional correctness and capture baseline latency.
2. **Warm-up:** moderate load long enough for JVM JIT, connection pools, caches, and lazy components to stabilize.
3. **Ramp-up:** gradually increasing arrival rate or concurrency to observe trends.
4. **Steady state:** holding a load level long enough to observe throughput, latency, and resources under relatively stable conditions.
5. **Stress:** pushing past expected targets to find saturation points and overload behavior.
6. **Spike:** sudden load jumps to test burst absorption and recovery.
7. **Soak:** sustained load over longer durations to expose memory leaks, creeping queues, unreturned connections, or time-based degradation.
8. **Cool-down:** dropping load and checking whether backlogs, connections, and resources recover.

Never treat warm-up intervals as primary results before JIT, caches, or pools stabilize. Document phase durations, ramp profiles, arrival rates/concurrency, generator worker counts, and stop conditions. Repeat test runs to gauge natural variance instead of concluding from one run.

## 7. Choose tools matching the measurement type

Load tests and microbenchmarks answer different questions:

| Tool/category | Appropriate scope | Not suitable for concluding |
| --- | --- | --- |
| Gatling, k6, JMeter, or equivalent HTTP load tools | API throughput and latency under realistic workloads | Nanosecond cost of an isolated method |
| wrk/vegeta or equivalent HTTP benchmarks | Quick endpoint and server capacity checks | Accurate multi-step business flows if scripts omit them |
| JMH | Microbenchmarking JVM methods, codecs, mappers, or algorithms | End-to-end system capacity involving networks/databases |
| WebTestClient/StepVerifier | Verifying publisher semantics and behavior | Replacing a load generator for production-like load |

JMH handles warm-up, forks, and JVM microbenchmark pitfalls far better than hand-rolled `System.nanoTime()` loops. Still, method benchmarks exclude connection pools, HTTP transport, databases, gateways, and load distribution. To measure a reactive API under load, run external load generators speaking real protocols.

## 8. Measuring application-side latency with Micrometer

Micrometer `Timer` can record durations and completions. Create samples inside `Mono.defer` so each subscription gets its own timer sample:

```java
Timer requestTimer = Timer.builder("orders.lookup.duration")
    .description("Order lookup processing duration")
    .publishPercentileHistogram()
    .serviceLevelObjectives(
        Duration.ofMillis(50),
        Duration.ofMillis(100),
        Duration.ofMillis(250),
        Duration.ofSeconds(1)
    )
    .register(registry);

Counter completed = registry.counter("orders.lookup.completed");
Counter failed = registry.counter("orders.lookup.failed");
Counter cancelled = registry.counter("orders.lookup.cancelled");

Mono<Order> measuredLookup(String id) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(registry);
        return orderService.findById(id)
            .doFinally(signal -> {
                sample.stop(requestTimer);
                switch (signal) {
                    case ON_COMPLETE -> completed.increment();
                    case ON_ERROR -> failed.increment();
                    case CANCEL -> cancelled.increment();
                    default -> { }
                }
            });
    });
}
```

`Timer` measures from sample creation until `doFinally` runs. This example includes time up to cancellation; separate counters distinguish completions, errors, and cancellations. If SLAs track only successful responses, define dedicated success metrics or filter outcomes appropriately instead of mixing all terminal events into one unexplained number.

In real code, `registry` is an injected `MeterRegistry`. Metrics should use low-cardinality names and tags such as `operation`, `route`, `dependency`, or `outcome` with bounded value sets. Never tag with `userId`, `orderId`, email, or URLs containing dynamic IDs, as time-series counts can explode uncontrollably.

Service-level timers do not replace end-to-end load generator measurements. Use both: client-side latency reflects caller experience; server-side timers pinpoint time spent inside the service.

## 9. Configure histograms and percentiles intentionally

Micrometer can publish histogram buckets or compute client-side percentiles per process. The two behave differently:

- Histogram buckets count observations in latency intervals. Buckets can be summed across instances and quantiles computed in histogram-capable backends.
- Client-side percentiles are computed per meter/process over a sliding window. Per-instance percentiles cannot be averaged across a cluster to produce valid service-wide percentiles.

For multi-instance services, histograms are usually preferred for service-wide p95/p99. Configure bucket/SLO boundaries covering meaningful SLA thresholds and actual latency ranges; overly coarse buckets yield inaccurate quantile estimates. If using per-instance percentiles, be clear whether dashboards show single instances or invalid aggregates.

Example Prometheus query using `histogram_quantile` over aggregated histogram buckets. Exact metric names depend on registry and exporter configuration:

```promql
histogram_quantile(
  0.99,
  sum by (le) (rate(orders_lookup_duration_seconds_bucket[5m]))
)
```

Throughput can be derived from the rate of a completed-request counter:

```promql
sum(rate(orders_lookup_completed_total[1m]))
```

Verify exact exported metric names in your environment; these queries illustrate query structure rather than guaranteeing identical metric names under every configuration.

## 10. Monitor the whole system, not just endpoint timers

When latency climbs or throughput plateaus, correlate multiple signals to find the saturated resource:

| Group | Metrics to watch | Warning signs |
| --- | --- | --- |
| JVM | CPU, heap, allocation rate, GC pauses, thread count | CPU near limit, long GC pauses, steadily rising heap |
| Reactor/scheduler | Active workers, queued tasks, rejected tasks, scheduler delay | Growing queues, task rejections, long-held workers |
| Database | Connection pool active/idle/pending, query latency, lock waits | Pool exhausted, pending acquire rising, slow queries/locks |
| HTTP client | Connection pool, pending acquire, response time, timeouts | Requests waiting for connections, rising timeouts |
| Network | Throughput, retransmissions, connection count, TLS cost | Bandwidth or connections becoming limiting |
| Application | In-flight requests, queue depth, error rate, per-route latency | One route or dependency driving tail latency |
| Load generator | CPU, network, event loop, dropped/late requests | Generator unable to sustain configured workload |

In Reactor, a non-blocking pipeline does not mean the system is queue-free. `flatMap` concurrency, `prefetch`, `onBackpressureBuffer`, scheduler queues, connection pools, and client queues can all hold pending work. Tracking where queues grow locates the bottleneck instead of blindly raising threads or concurrency.

## 11. How backpressure and concurrency affect measurements

Reactive Streams lets downstream control demand via `request(n)`, yet backpressure does not automatically bound all application resources. Example:

```java
Flux<Result> results = requests.flatMap(
    request -> remoteClient.call(request),
    16
);
```

Concurrency 16 limits active inner publishers inside `flatMap`. If each inner calls two further dependencies, active downstream calls can exceed 16. If internal buffers or client connection pools sit underneath, data can still queue at those layers.

During benchmarks, test controlled concurrency levels—for instance 1, 4, 8, 16, and 32—recording throughput, p95/p99, error rate, and resource usage. Raising concurrency can boost throughput while resources have slack, yet past saturation it usually drives queues and tail latency up. Pick settings in the region achieving useful throughput while keeping latency and errors within budget.

Never use `onBackpressureBuffer()` as a default overload cure. Unbounded buffers convert overload into heap and GC growth; bounded buffers need explicit full policies such as drop, error, or throttling upstream. Every benchmark should report dropped items, overflows, and rejected requests if any occur.

## 12. Using Little's Law for consistency checks

In a steady-state system, Little's Law relates average work in the system (L), average throughput (λ), and average residence time (W):

\[
L = \lambda \times W
\]

For example, if a system completes an average of 200 requests/second with an average response time of 0.25 seconds, average in-flight requests are roughly:

\[
L = 200 \times 0.25 = 50\ \text{requests}
\]

This relationship holds in steady state using averages; do not plug p95 or p99 into the formula to derive exact request counts. If in-flight requests or queue depths climb continuously without throughput rising, the system is not in steady state at that offered load. Lower load or investigate the bottleneck instead of quoting a short snapshot as capacity.

## 13. Example arrival-rate load test scenario

An open-workload scenario must keep request emission independent of response times. The example below uses k6 syntax to illustrate an HTTP test with a configured arrival rate:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    orders: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 300,
    },
  },
};

export default function () {
  const response = http.get('http://localhost:8080/orders/42');
  check(response, {
    'status is 200': (r) => r.status === 200,
  });
}
```

This scenario instructs the generator to start 200 iterations per second for five minutes, scaling virtual users within configured bounds to maintain the arrival rate. Watch metrics for dropped iterations or unscheduled sends; if the generator lacks VUs, CPU, or network bandwidth, actual offered load will fall short of the target.

This is only an endpoint example. A valid benchmark uses representative data and request distributions, validates response bodies as needed, manages tokens/sessions if applicable, avoids single-cache-key skew, and runs the generator on sufficiently provisioned hardware. Never conclude whole-business-system capacity from a trivial single-URL script.

## 14. Analyzing throughput and latency curves

As offered load climbs, a healthy system generally shows throughput rising roughly proportionally in the unsaturated region. Once a resource hits its limit, throughput slows or plateaus while latency, queue depth, and error rates can surge rapidly.

```text
Throughput
   ^                         ________  <- saturation region
   |                    ____/
   |               ____/
   |          ____/
   |     ____/
   +----------------------------------> Offered load

Latency
   ^                              /
   |                           __/
   |                       ___/
   |                  ____/
   |_________________/
   +----------------------------------> Offered load
```

This graph is conceptual. Saturation can stem from CPU, database, connection pools, network, scheduler queues, or external dependencies. Correlate metrics to pinpoint the first resource hitting its limit. Never pick capacity solely by maximum throughput if p99 or error rates already breach SLOs.

A solid capacity report identifies the safe operating zone: successful throughput meets targets, p95/p99 stay within bounds, error rates remain low, queues do not climb endlessly, and resources retain burst headroom. Maximum stress-test peak is rarely the load level to operate at continuously.

## 15. Common mistakes that skew measurements

- Measuring too briefly, skipping JVM warm-up, or failing to wait for steady state.
- Reporting only average latency while omitting p95/p99.
- Failing to distinguish offered throughput from achieved/successful throughput.
- Using closed workloads to claim capacity for independent-arrival systems without stating model limits.
- Dropping timeouts, dropped iterations, or errors from distributions without reporting their rates.
- Concluding the server hit its limit while the load generator is CPU- or network-saturated.
- Comparing two runs with differing data, caches, JVM flags, connection pools, or environments.
- Averaging percentiles across multiple instances.
- Measuring internal processing time and labeling it end-to-end latency.
- Sending one identical request or cache key, creating unrepresentative cache hit rates.
- Increasing `flatMap` concurrency or buffers without measuring queues and tail latency.
- Using JMH to claim end-to-end HTTP/database throughput.

## 16. Workflow for running and recording a repeatable benchmark

Before running, record application version, commit, JVM, CPU/memory limits, container settings, database, connection pools, schedulers, instance count, and load generator configuration. Use identical environments and datasets when comparing two builds.

During each run:

1. Verify health checks, test data, and dependency connectivity.
2. Warm up until JIT, pools, and caches stabilize.
3. Run ramp-up according to the defined profile.
4. Hold steady state long enough to gather enough samples for tail percentiles.
5. Record offered/achieved/successful RPS, p50/p95/p99, max, error/timeout rates, and dropped requests.
6. Record CPU, heap/GC, in-flight counts, scheduler queues, connection pools, and queue depth.
7. Repeat runs to observe variance across executions.
8. Run stress or soak tests separately to find limits and time-dependent issues.

A minimal results table might look like:

| Offered RPS | Successful RPS | p50 | p95 | p99 | Error rate | CPU | Notes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 100 | 99 | 35 ms | 70 ms | 110 ms | 0.1% | 35% | Unsaturated |
| 200 | 198 | 42 ms | 95 ms | 170 ms | 0.2% | 58% | Stable region |
| 300 | 275 | 80 ms | 320 ms | 900 ms | 4.0% | 92% | Saturation begins |

These numbers merely illustrate table reading, not a real application benchmark. In real reports, include measurement duration, sample counts, workload configuration, and metric sources so others can reproduce results.

## 17. Choosing tools and metrics by question

| Question | Appropriate measurement |
| --- | --- |
| How many requests/second can an endpoint sustain? | Open/closed load test tracking offered and achieved RPS |
| What do the slowest users experience? | End-to-end p95/p99 latency and error rate |
| Is the blocking scheduler congested? | Active workers, queued tasks, rejected tasks, and blocking stage latency |
| Is the database the bottleneck? | Pool active/pending, query latency, lock waits, and database throughput |
| Is an operator CPU-expensive? | JMH microbenchmark or controlled profiling |
| Does a stream respond early or buffer everything? | Time-to-first-element, inter-arrival gaps, memory, and cancellation |
| Does long load leak resources? | Soak test, heap trends, connection/queue trends, and GC |

Measuring throughput and latency is not running a single benchmark command and grabbing the highest number. Choose the right workload, control the environment, observe the full request path, and read tail percentiles alongside error rates. In Reactor applications, measure demand/concurrency as well as queues in schedulers, clients, and databases; a non-blocking pipeline still saturates when work arrives faster than it finishes. Only with well-defined metrics and repeatable runs can a team size concurrency, pool limits, and load caps on evidence.
