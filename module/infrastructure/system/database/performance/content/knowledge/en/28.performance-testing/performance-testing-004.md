# Open Workload, Closed Workload, and Coordinated Omission Bias

In the **Performance Testing** chapter of the **DATABASE_PERFORMANCE** module, the load model determines how the testing tool issues requests while the system is processing work. The two common models are the **closed workload model** and the **open workload model**. A closed workload keeps the number of concurrent users or clients at a fixed level; each client typically waits for its current request to finish before sending the next one. An open workload generates requests according to a predetermined arrival rate, independent of whether previous requests have completed.

Choosing the wrong model can produce benchmark results that do not reflect production. In particular, a closed workload can introduce **coordinated omission**: when the system slows down, the load generator itself slows down request issuance, causing wait intervals that incoming requests would have endured to go unrecorded. Reported latency can then look better than real-world user experience under a fixed arrival rate.

To evaluate database capacity accurately, you must determine whether production behaves by concurrent client count or independent request arrival rate; measure requested load, actually issued load, completed load, queues, and latency; and ensure the load generator itself has sufficient capacity. The objective is to test the system under an arrival model matching the workload, locate saturation points, and distinguish whether latency stems from the database, application, or load generator.

## 1. Two Different Ways to Generate Load

### 1.1. Closed Workload: Fixing Concurrent Clients

In a closed workload model, the tool maintains a fixed number of clients or virtual users. Each client repeats a cycle:

1. Send a request.
2. Wait for the response to complete.
3. Optionally pause for think time.
4. Send the next request.

If a request takes longer, that client cannot start its next request yet. The active client count stays constant, while the request submission rate drops as system latency grows.

Example: 100 virtual users continuously browse an order list. Each user waits for the response, spends 1 second reading results, and then sends the next request. When API latency climbs from 100 ms to 1 second, each user sends requests less frequently. Load hitting the database therefore drops right as the database slows down.

A closed workload suits workloads where concurrent user count or a finite worker count is the defining characteristic, such as interactive applications with think time, bounded worker pools, or clients holding connections and sending sequential requests.

### 1.2. Open Workload: Fixing Request Arrival Rate

In an open workload model, the tool schedules requests at a chosen arrival rate—such as 200 requests/second. The dispatch schedule does not depend on whether earlier requests have finished.

Example: a system ingests events from many devices at an average rate of 200 events/second. Even if some requests take 2 seconds, the system continues receiving new events at the scheduled rate. Queued or in-flight requests grow when service capacity is insufficient.

An open workload fits when the request source is independent of database response time, for example:

- APIs receiving webhooks or events from external systems.
- Telemetry streams sending data on a schedule.
- Ordering systems receiving traffic driven by user arrivals and marketing campaigns.
- Queue consumers receiving messages at the producer's publishing rate.
- Scheduled background workloads or batches dispatched at a target rate.

In an open workload, distinguish between the **scheduled** rate, **actually started** rate, **server-accepted** rate, and **completed** rate. If the load generator lacks enough VUs, connections, or CPU to dispatch requests on schedule, it may drop iterations; the test then no longer produces the declared arrival rate.

### 1.3. Quick Comparison

| Characteristic | Closed Workload | Open Workload |
|---|---|---|
| What is held constant | Number of concurrent clients/virtual users | Request arrival rate or arrival schedule |
| When responses slow down | Clients wait; next requests are delayed | New requests continue being scheduled |
| Concurrency | Typically varies with response time and think time | Grows/shrinks with arrival rate and processing time |
| Queueing under overload | Can be masked because clients self-throttle | Usually surfaces clearly via growing queues, rising latency, or dropped requests |
| Best suited for | Interactive users, fixed workers, sequential clients | Event streams, webhooks, independent incoming traffic, ingestion rates |
| Measurement risk | Coordinated omission when the system slows down | Generator failing to keep up with schedule or creating unbounded queues |

Neither model is universally superior. Choose based on how the real system generates requests; for many applications, test both to answer different questions.

## 2. Relationship Between Concurrency, Throughput, and Response Time

### 2.1. Closed Workload and the Interactive Response Time Formula

For a simple closed-loop model with (N) concurrent clients, average response time (R), and average think time (Z), approximate throughput is:

\[
X = \frac{N}{R + Z}
\]

Where (X) is completed cycles per second. The formula assumes each client has only one outstanding request at a time and cycles can be described using average times.

For example, with 100 clients, each request taking 0.2 seconds, and 0.8 seconds of think time:

\[
X = \frac{100}{0.2 + 0.8} = 100\ requests/s
\]

If response time rises to 1.2 seconds while think time stays unchanged:

\[
X = \frac{100}{1.2 + 0.8} = 50\ requests/s
\]

Issued load drops by half even though client count remains 100. This is the natural self-throttling behavior of a closed model.

### 2.2. Open Workload and Arrival Rate

In an open-loop model, arrival rate λ is configured independently of response time. If the system has service capacity μ requests/second and λ stays below μ in steady state, the system can handle the load without unbounded queue growth.

If the arrival rate remains higher than service capacity, a backlog accumulates. With an unbounded queue, wait times and in-flight requests can grow indefinitely; with a bounded queue, the system must eventually reject, time out, drop, or apply backpressure to requests.

For example, a producer sends 900 requests/second while the system sustainably completes only 750 requests/second. Every second, the backlog grows by roughly 150 requests on average while load stays constant. A 10-second test may not reveal the full impact; a longer soak test will show queues and latency continuing to climb.

### 2.3. Little's Law

Little's Law relates average requests inside a system, completion throughput, and average time a request spends in the system:

\[
L = \lambda W
\]

Where:

- (L): average number of requests inside the measurement boundary, including both waiting and in-service requests if defined that way.
- λ: average completion throughput in steady state.
- (W): average time a request spends inside the measurement boundary.

For example, if a system completes 500 requests/second and each request spends an average of 0.1 seconds in the system, approximately 50 requests are present on average.

In a stable system, long-term arrival rate and completion rate must balance if the backlog does not grow. Under overload, do not plug offered arrival rate into Little's Law in place of completion throughput while ignoring a growing backlog. Define measurement boundaries clearly and use consistent definitions across quantities.

## 3. What Is Coordinated Omission?

Coordinated omission is a measurement bias that occurs when a load generator records latency only for requests it actually sends, while sending the next request depends on the previous response. When the system pauses or suffers prolonged slowness, the generator stops issuing requests during that period. Requests that should have arrived during the slowdown never appear in the histogram, causing tail latency to be underestimated.

### 3.1. Example of a Pausing System

Suppose production has an arrival rate of 100 requests/second, or one request every 10 ms. The database or application pauses for 2 seconds due to GC, an I/O stall, or another event.

During those 2 seconds, an open workload model expects about 200 new arrivals. Those requests must wait in queues, get rejected, or time out. Measured from their scheduled arrival time to completion, their latency includes waiting through the 2-second pause.

With a closed-loop load generator of 100 clients:

1. Clients send requests.
2. In-flight requests slow down or receive no response for 2 seconds.
3. Clients wait for responses and do not send next requests.
4. During the pause, the generator fails to produce new requests at 100 requests/second.
5. Histograms record only requests that were sent, omitting most of the wait time a steady arrival rate would have experienced.

Results may show far fewer requests, and recorded latencies of issued requests fail to reflect the delays continuous incoming traffic actually suffers.

### 3.2. Timeline Illustration

```text
Time:             0 ms        100 ms                 2,100 ms
                  |------------|------------------------|
Fixed arrivals:   x x x x x x x x x x x x x x x x x ...
System:           normal work  |    2-second PAUSE     | recovery
Open generator:   keeps scheduling requests; queues/timeouts grow
Closed generator: clients wait for responses; new requests slow or stop
```

This is not merely a percentile calculation issue. Unsent requests have no latency samples in the histogram at all. If the generator records actual dispatch time instead of scheduled arrival time, pre-send wait time is also omitted.

### 3.3. Why Can Percentiles Look Artificially Good?

Suppose 10,000 sent requests have latencies mostly between 20–80 ms, while a pause forces many scheduled arrivals to wait 2 seconds. If those arrivals are never generated—or are not timed from their scheduled arrival timestamp—the p99 of recorded samples may remain under 100 ms. Operators may conclude the system meets its SLO even though real users or producers waited much longer.

Coordinated omission is especially dangerous when:

- The system experiences long pauses or latency spikes.
- Load tests use a fixed number of virtual users where each user waits for responses.
- The tool times requests only from actual send time rather than scheduled arrival time.
- Production targets a fixed arrival rate while the test slows down whenever the server slows down.
- p99/p99.9 evaluations rely on histograms missing samples during overload periods.

## 4. Distinguishing Response Time and Pre-Dispatch Wait Time

To avoid bias, separate these timestamps:

1. **Scheduled arrival time:** when the request was supposed to be generated per the load schedule.
2. **Actual start/dispatch time:** when the load generator actually starts sending the request.
3. **Server receive time:** when the server receives the request.
4. **Service completion time:** when the server finishes processing.
5. **Client completion time:** when the client receives the complete response.

Two latencies can be defined:

\[
L_{service} = t_{client\ completion} - t_{actual\ dispatch}
\]

\[
L_{end-to-end} = t_{client\ completion} - t_{scheduled\ arrival}
\]

`L_service` measures time from actual dispatch to receiving the full response. `L_end-to-end` also includes time the request waited inside the load generator before being dispatched on schedule. If the generator never dispatches delayed requests and drops iterations instead, record dropped/missed arrivals separately; you cannot infer dropped-request latency from remaining samples.

For API diagnostics, server receive-to-completion time helps analyze service time. For user experience or fixed-arrival event systems, end-to-end latency from scheduled arrival usually provides a more complete picture.

## 5. How to Mitigate Coordinated Omission

### 5.1. Use an Open Workload Model When Arrival Rate Is Independent

If production receives requests at a rate independent of response time, use an open workload generator. Schedule arrivals at the target rate and keep generating requests while earlier ones are still running, up to configured concurrency limits.

This exposes queues and rising latency when the system cannot keep up. However, monitor dropped arrivals and ensure the load generator has enough CPU, network, connections, and VUs to maintain the schedule.

### 5.2. Measure from Scheduled Arrival Time

For every request, keep both scheduled and actual timestamps. If dispatch is delayed, end-to-end latency must include that queue delay. If a request is skipped, record it as a missed/dropped arrival and include it in availability or load-generator capacity metrics rather than silently excluding it from reports.

Do not inject a fabricated latency value for dropped requests without stating the rule. Report separately:

- Offered arrivals.
- Started requests.
- Completed requests.
- Rejected/failed requests.
- Dropped/missed iterations at the generator.
- Pre-dispatch queue delay.
- Service latency and end-to-end latency.

### 5.3. Correcting Histograms When Only Closed-Loop Data Exists

Some histogram libraries, such as HDR Histogram, support coordinated-omission correction by filling in synthetic values based on an expected interval. This helps estimate the impact of missed requests when the intended request cadence is known.

For example, if one request takes 100 ms in a workload expecting one request every 10 ms, correction inserts samples representing arrivals skipped during that stall. Yet this is an assumption-based correction—it does not fully recreate real queues, concurrency, timeouts, or server behavior. It is no substitute for a proper open-loop test.

### 5.4. Do Not Confuse Correction with Reducing Latency

Coordinated-omission correction makes histograms better reflect wait intervals that were otherwise skipped; it does not make the system faster. If corrected percentiles look worse, that reveals latency hidden by the initial measurement model.

Never arbitrarily subtract think time, pauses, or a constant from response times to polish results. Exclude time only when metric definitions and measurement objectives explicitly require it, and state clearly what was excluded.

## 6. Closed and Open Workload Examples in k6

k6 provides different executors to simulate both models. The examples below use illustrative endpoints; replace them with your test environment's endpoints and safe test data.

### 6.1. Closed Workload with Fixed Virtual Users

```javascript
import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  scenarios: {
    closed_workload: {
      executor: 'constant-vus',
      vus: 50,
      duration: '5m',
    },
  },
};

export default function () {
  http.get('https://test.example.internal/orders');
  sleep(1); // think time after response
}
```

Each virtual user runs an iteration, waits for the response, sleeps one second, and only then starts the next iteration. When the endpoint slows down, iteration rate drops. This accurately models 50 interactive users with think time, but does not guarantee a fixed arrival rate.

### 6.2. Open Workload with Fixed Arrival Rate

```javascript
import http from 'k6/http';

export const options = {
  scenarios: {
    open_workload: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250', 'p(99)<500'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  http.get('https://test.example.internal/orders');
}
```

This executor schedules 100 iterations per second for 5 minutes, regardless of how long earlier iterations take. Each iteration in this example sends one HTTP request; if an iteration sends multiple requests, HTTP requests/second will exceed iteration arrival rate.

`preAllocatedVUs` pre-warms VUs to reduce runtime allocation overhead; `maxVUs` caps scaling. If no VU is free when an arrival occurs, k6 records `dropped_iterations`. The `count==0` threshold requires zero dropped iterations. If this metric is nonzero, verify generator capacity before concluding the database cannot handle the load.

### 6.3. Comparing Results of Both Models

Assuming the same endpoint:

| Metric | Closed Workload | Open Workload |
|---|---|---|
| Core configuration | 50 VUs, 1-second think time | 100 iterations/second |
| When response rises from 100 ms to 1 s | Throughput drops because VUs wait | Arrivals keep being scheduled |
| Active concurrency | Roughly bounded by VU count | Can climb as responses lengthen |
| Server-side queue | May stay modest because clients self-throttle | Grows if arrivals exceed service capacity |
| Key metrics to watch | VUs, iteration rate, response time | Scheduled/started/completed, dropped iterations, queues, and latency |

The two results answer different questions. Do not compare latencies from both runs as though they used the same workload model.

## 7. Open Workload Example Using Arrival Rate in JMeter

A standard JMeter Thread Group behaves closely to a closed model: each thread runs a sampler, waits for completion, executes any timers, and only then begins the next loop. When the server slows down, threads issue new requests more slowly.

To sustain an independent arrival rate, use the Open Model Thread Group or a plugin/element supporting arrival rates in your JMeter version. Configuration should specify:

- Target arrival rate and time unit.
- Ramp-up and hold duration.
- Maximum threads/workers.
- Behavior when insufficient threads exist to dispatch on schedule.
- Queueing or dropped samples if applicable.
- How scheduled time and actual start time are recorded.

JMeter's Constant Throughput Timer can pace sampler throughput as configured, but do not assume it builds a true open-loop model. Check the semantics of timers, thread groups, schedulers, and whether new requests can fire while prior samplers are still running. Consult documentation for your exact version/plugin and verify with actual timestamps.

## 8. Selecting a Model by Workload Type

| Workload | Preferred Model | Rationale |
|---|---|---|
| Web users sending requests, waiting, then acting next | Closed | Concurrent users and think time define behavior |
| API receiving webhooks at partner-driven rates | Open | Arrivals do not wait for prior responses |
| Periodic device telemetry ingestion | Open | Event arrival rate is largely independent |
| Queue consumer with fixed worker pool | Closed per worker, combined with open at producer/queue | Workers wait for messages to finish; producers keep enqueuing |
| Scheduled batch ETL | Open or scheduled/batch workload | Must simulate ingestion timing and rate |
| Worker pool processing background tasks | Closed at worker pool; open at input queue | Workers are finite while backlog can grow |
| Reporting system with interactive users | Closed for users, optionally open for scheduled reports | Two load sources behave differently |
| Campaign traffic with bursts | Open with time-varying arrival profile | Must test queueing and burst absorption |

In practice, systems are often hybrids. For example, an API ingests orders at an open arrival rate and pushes events onto a queue; a closed pool of workers drains the queue. Testing should model producer arrivals, queue depth, and consumer throughput to reveal end-to-end backlogs.

## 9. Impact of the Load Model on the Database

### 9.1. Connection Pools and Concurrent Requests

In a closed workload, a fixed client count tends to create a relatively stable number of connections if each VU holds one or uses a matching pool. In an open workload, rising response times can rapidly increase queued requests; if each request holds a connection while waiting, the pool can exhaust and create application-level queues.

One HTTP request does not always map one-to-one to one database connection. Connection pools, transaction boundaries, async processing, and caching alter this relationship. Measure separately:

- Active HTTP requests.
- Requests waiting for application workers.
- Requests waiting on the connection pool.
- Active vs. idle database sessions.
- Open transactions and held locks.

### 9.2. Queues Can Form at Multiple Layers

As load increases, requests may wait at:

1. The load generator before dispatch.
2. The network or load balancer.
3. The web server/application worker pool.
4. The application connection pool.
5. Database admission control or worker queues.
6. The lock manager, I/O queue, or log flush.

Looking solely at database CPU misses where total delay occurs. Trace requests and queue metrics per layer to see where time is spent.

### 9.3. Database Saturation and Backlogs

If an open arrival rate exceeds sustainable capacity, queues grow. As requests wait longer, transactions may hold connections, memory, or locks longer; client retries can push arrival rates even higher. This creates an overload amplification loop.

Configure timeouts, queue caps, admission control, and backpressure by design. Once queues exceed limits, early rejection protects the system and preserves latency for accepted requests. Load tests must record rejections and timeouts—not just latency of succeeded requests.

## 10. Designing Load Profiles for a Test

Do not run only a single constant rate. A complete profile often spans multiple phases:

### 10.1. Warm-Up

Apply light load to initialize connection pools, JIT compilation, caches, prepared statements, and required structures. Separate warm-up from the main measurement window so startup overhead does not distort steady state.

### 10.2. Ramp-Up

Increase arrival rate or VUs in steps. The goal is to observe when throughput stops tracking load, p95/p99 climb, and queues form. Ramp arrival rate for open models; ramp VUs for closed models.

### 10.3. Steady-State

Hold target load long enough to measure throughput, latency, CPU, I/O, logs, memory, and replication. Avoid overly short windows where caches or storage bursts hide problems.

### 10.4. Spike/Burst

Surge load briefly to test burst absorption, queue caps, and recovery time. Record how long it takes for backlogs to return to normal after the burst ends.

### 10.5. Soak

Hold load for an extended period to uncover memory leaks, connection leaks, cache churn, autovacuum/purge backlogs, checkpointing, log growth, and storage thermal/GC behavior.

### 10.6. Overload and Recovery

In controlled test environments, push load past capacity to observe self-protection mechanisms: rejections, timeouts, backpressure, queue caps, circuit breakers, and recovery. Never run overload tests in production without approved scope, stop thresholds, and protection plans.

## 11. Measuring Offered Load, Achieved Load, and Full Latency

A benchmark report should separate these quantities:

| Metric | Meaning |
|---|---|
| Offered arrival rate | Rate at which requests are scheduled or submitted to the system |
| Started/dispatch rate | Rate at which the generator actually begins sending requests |
| Accepted rate | Rate at which the server or queue admits requests |
| Completion throughput | Rate at which requests finish successfully or complete processing |
| Error/reject rate | Requests failed, rejected, or timed out |
| Dropped/missed arrivals | Arrivals not dispatched on schedule due to generator or concurrency limits |
| Queue delay | Wait time before processing at a layer |
| Service latency | Time from processing start to completion per measurement definition |
| End-to-end latency | Time from scheduled arrival or user initiation to result |

Do not lump errors, rejections, and dropped arrivals into one bucket. Server rejections from overload are a system outcome; generator skipped iterations due to insufficient VUs are a test harness limitation. Both require different actions.

### 11.1. Histograms and Percentiles

Record latency histograms instead of only averages. For each time window, report p50, p90, p95, p99, and sample count. When aggregating across multiple instances or workers, merge histograms preserving full distributions and counts—never average individual p99 values.

Percentiles over small sample sets can be unstable. For example, p99 over 100 samples corresponds roughly to a single tail sample. Ensure sufficient requests and window lengths before drawing tail-latency conclusions.

### 11.2. Separating Generator Latency from Server Latency

Measure CPU, memory, network, sockets, and event loops on the load generator. If the generator saturates, requests dispatch late or histograms skew. Scale out across multiple generator nodes when needed, synchronizing clocks and summing offered load accurately.

When comparing timestamps across machines, keep clocks tightly synchronized; clock drift can make end-to-end latency negative or wrong. Measure intervals using monotonic clocks within a single process and use wall-clock timestamps only to correlate traces across hosts.

## 12. Detecting Coordinated Omission in Results

Warning signs:

- The test configures a fixed VU count while production has an independent arrival rate.
- When the server slows down, generator requests/second drop sharply without corresponding queues.
- Histograms only measure from actual request send time.
- Request timestamps show gaps during server latency spikes.
- Throughput drops as latency climbs, yet reports list zero missed arrivals.
- Load test p99 looks unusually low compared to production experience during pause events.
- The load generator uses a "send request and wait before sending next" loop while results are interpreted as continuous arrival load.

Compare arrival schedules, dispatch timestamps, completion timestamps, and dropped request counts. Where feasible, re-run at the same arrival rate using an open model and compare queues, throughput, error rates, and end-to-end latency.

## 13. Limitations of Open Workloads

An open model prevents arrival rates from dropping when the server slows down, yet it can also generate massive load if arrival rate exceeds capacity. An unbounded generator can cause queues and memory to grow without limit, triggering cascading timeouts or destabilizing test environments.

### 13.1. Bounding Concurrency and Queues

Cap in-flight requests, VUs, queue length, and wait times. When limits hit, record dropped arrivals or rejections explicitly. That itself is a key finding: the system cannot serve full offered load within defined bounds.

### 13.2. Choosing an Arrival Distribution

Production traffic does not always arrive evenly. It may exhibit Poisson-like arrivals, campaign bursts, per-minute batches, or periodic device ticks. A steady schedule of 100 requests/second behaves differently from 100 requests bursting at the start of every second, even though both share the same average.

Use an arrival distribution or temporal profile matching observed data. If the distribution is unknown, test multiple shapes: steady, randomized with matching mean, bursts, and peaks. Save seeds or traffic generation scripts so tests stay reproducible.

### 13.3. Avoiding Unintended Self-Inflicted DDoS

Run only against authorized test environments and endpoints. Enforce caps on arrival rate, duration, concurrency, and stop conditions. Watch free disk space, logs, connections, and queues. For systems connected to real downstreams, use synthetic data or sandboxes so tests never create unintended orders, payments, or external events.

## 14. Combining Open and Closed Loads in One Scenario

A system may accept requests via an open model at its edge while draining work through a closed worker pool internally. For example:

```text
Producer arrival (open, 500 events/s)
              |
              v
         Ingress API
              |
              v
         Message queue ----> backlog/queue age
              |
              v
     40 database workers (closed)
              |
              v
       Primary database
```

Producers keep publishing events at the arrival rate. Workers pull messages, execute transactions, and only then pick up the next message. If the database slows down, worker throughput drops and queue backlog grows. A test modeling only 40 workers reveals consumer throughput but fails to evaluate backlog accumulation from continuous producer arrivals.

The scenario should measure:

- Producer offered rate and accepted rate.
- Queue depth and oldest message age.
- Worker concurrency and processing rate.
- Database transaction throughput, p95/p99, and lock waits.
- Consumer errors/retries and dead-letter counts.
- Queue drain time after slowing or stopping producers.

## 15. Controlled Test Execution Workflow

1. **Describe production:** identify request sources, arrival patterns, client counts, think time, and query mix.
2. **Choose model:** closed, open, or hybrid matching real behavior.
3. **Set SLOs:** throughput, p95/p99, error/reject rates, replication lag, and queue age.
4. **Prepare data:** size, skew, indexes, cache state, and database state close to production.
5. **Verify generator:** sufficient CPU, memory, network, VUs, connections, and duration; prevent generator bottlenecks.
6. **Capture baseline:** run main workload at low load and verify metrics/traces work.
7. **Warm-up:** prime caches, connections, and runtime before the measurement window.
8. **Ramp load:** increase VUs for closed models or arrival rate for open models.
9. **Steady-state:** hold load long enough to capture throughput, latency, queues, errors, and resources.
10. **Spike/soak/overload:** test bursts, long-term stability, and recovery in safe environments.
11. **Reconcile timestamps:** scheduled arrival, dispatch, server receive, and completion.
12. **Check for coordinated omission:** inspect model choice, request gaps, dropped arrivals, and histogram construction.
13. **Analyze database:** execution plans, logical/physical reads, CPU, memory, I/O, log flushes, locks, and connection pools.
14. **Repeat after changes:** keep identical model, data, arrival profile, and conditions for fair comparison.
15. **Archive report:** generator configuration, versions, seeds, query mix, sample counts, percentiles, errors, and test limits.

## 16. Example Result Analysis

An API logs roughly 300 requests/second in production during peak hours. The team tests both models on the same environment.

| Metric | Closed: 100 VUs | Open: 300 arrivals/s |
|---|---:|---:|
| Completed throughput | 260 requests/s | 275 requests/s |
| p95 service latency | 180 ms | 420 ms |
| p99 service latency | 350 ms | 1,400 ms |
| End-to-end p99 from schedule | No independent arrival schedule | 1,650 ms |
| Dropped/missed arrivals | Not measured on fixed schedule | 0 in this phase |
| Connection wait queue | Low | Clearly rising |
| Database CPU | 62% | 88% |

The two results do not contradict each other. The closed model self-throttles as responses slow down, applying less pressure; the open model keeps driving 300 arrivals/s and exposes higher queueing and latency. If production genuinely receives 300 requests/s regardless of response time, the open model results better evaluate capacity.

Next, inspect connection queues, query plans, and database waits. If database CPU is high and top queries consume heavy CPU, SQL tuning or scaling CPU may be needed. If time is mostly spent in connection pool or lock waits, adding vCPUs will not fix the root cause. After applying fixes, re-run the identical arrival profile and verify that p95/p99, throughput, errors, and queues all improve.

## 17. Common Mistakes

- **Using fixed VUs to simulate fixed-arrival traffic:** when the server slows, VUs self-throttle and mask overload.
- **Assuming the open model is always right:** if production consists of interactive users with think time, a closed model may capture behavior better.
- **Reporting only average latency:** hides p95/p99 and rare but severe pauses.
- **Counting only completed successful requests:** ignores rejections, timeouts, and dropped arrivals.
- **Measuring from actual dispatch while calling it end-to-end:** omits time requests should have waited per schedule.
- **Applying histogram correction without stating expected interval:** makes results uninterpretable or incomparable.
- **Treating HDR correction as a substitute for open workloads:** correction relies on assumptions and does not recreate real queueing systems.
- **Setting arrival rates above capacity with unbounded queues:** can crash the test generator or test environment.
- **Ignoring dropped iterations:** the generator may fail to issue the declared load.
- **Not monitoring the generator:** load generator CPU, sockets, or network may be the bottleneck.
- **Confusing request rate with iteration rate:** one iteration can issue multiple HTTP/SQL requests.
- **Omitting think time in closed models:** causes simulated load to diverge from real user behavior.
- **Comparing both models as the same workload:** concurrency, arrivals, and queues differ, so latencies cannot be compared directly.
- **Skipping post-overload recovery checks:** the system may stay slow from backlogs even after offered load drops.

## 18. Load Model and Coordinated Omission Checklist

- [ ] Identified whether production request generation follows user concurrency or independent arrival rate.
- [ ] Selected appropriate closed, open, or hybrid model.
- [ ] For closed models, documented VUs, think time, and how each VU loops requests.
- [ ] For open models, documented arrival rate, distribution, ramp, duration, and concurrency caps.
- [ ] Distinguished scheduled arrival, actual dispatch, accepted, and completed metrics.
- [ ] Tracked dropped/missed arrivals without silently dropping them from reports.
- [ ] Checked for coordinated omission when using closed-loop generators.
- [ ] Measured queue delay and end-to-end latency when requests can queue before dispatch.
- [ ] Reported p50/p95/p99 with sample counts, throughput, and error/reject rates.
- [ ] Verified load generator is not constrained by CPU, memory, network, or VUs.
- [ ] Configured queue caps, timeouts, backpressure, and safe stop criteria.
- [ ] Executed appropriate warm-up, ramp-up, steady-state, and soak phases.
- [ ] Verified bursts, overload, and queue drain time in permitted environments.
- [ ] Collected connection pool, worker, database wait, I/O, log, and replication metrics concurrently.
- [ ] Preserved identical workload model and conditions when comparing before/after optimizations.

Closed workloads answer how many concurrent clients a system can serve given a specific think time; open workloads answer what independent request arrival rate a system can sustain before queues and latencies breach limits. Coordinated omission occurs when a generator stops creating requests while the system slows down, omitting wait times continuous arrivals would endure. Choosing a model matching production, measuring offered load alongside completions, tracking dropped requests, and monitoring the load generator ensure benchmarks accurately reflect saturation points and real-world experience.
