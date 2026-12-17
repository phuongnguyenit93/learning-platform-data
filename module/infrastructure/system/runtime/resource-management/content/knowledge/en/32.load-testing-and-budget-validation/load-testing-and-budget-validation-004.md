# Distinguishing Open Workload Models from Closed Workload Models

## 1. Two Load Generation Approaches Simulate Two Different Systems

In load testing, the workload model determines when new work is generated. Two common models are the **closed workload model** and the **open workload model**.

- A closed model keeps a fixed number of clients/virtual users. A user typically waits for the current operation to finish, pauses for think time, and only then starts the next operation. The request generation rate therefore depends on the system's response time.
- An open model schedules arrivals independently of when previous operations finish. New requests continue arriving at the configured arrival rate even when older requests are slow. The number of in-flight operations can grow as latency increases.

The most important distinction is **whether new load keeps arriving when the system slows down**. Choosing the wrong model can cause throughput, latency, queue, and resource utilization results to differ sharply from production.

## 2. Closed Workload Model

A closed model simulates a finite client population. Each virtual user executes a loop:

1. Send a transaction or request.
2. Wait for the response to complete.
3. Pause for a think time interval.
4. Start the next transaction.

With `N` users, each user has at most one transaction executing at a time. When the server responds slowly, waiting users do not issue new requests. Offered load drops automatically as response time increases.

```mermaid
sequenceDiagram
    participant U1 as Virtual user 1
    participant U2 as Virtual user 2
    participant S as Service
    U1->>S: Request A
    U2->>S: Request B
    Note over U1,U2: Both users wait for responses
    S-->>U1: Response A
    U1->>U1: Think time
    S-->>U2: Response B
    U2->>U2: Think time
    U1->>S: Request C
    U2->>S: Request D
```

This model fits workloads where clients genuinely wait for a response before issuing the next operation, such as interactive website users, desktop applications, or a finite set of clients operating sequentially.

### 2.1. Closed Model Throughput Formula

With a population of `N` users, average response/cycle time `R`, and average think time `Z`, transaction throughput is approximately:

\[
X = \frac{N}{R + Z}
\]

Where:

- `X`: completed transactions per second.
- `N`: concurrent users in the population.
- `R`: duration of one transaction, from start to completion within the chosen boundary.
- `Z`: think time between two transactions.

For example, with 100 users, each transaction taking an average of 0.4 seconds and a think time of 1.6 seconds:

\[
X = \frac{100}{0.4 + 1.6} = 50\ transactions/s
\]

If response time rises to 1.4 seconds while think time stays 1.6 seconds:

\[
X = \frac{100}{1.4 + 1.6} \approx 33.3\ transactions/s
\]

Throughput decreases because each user spends more time waiting. This is accurate behavior if production genuinely has 100 sequential users waiting for responses before proceeding.

If one transaction consists of multiple HTTP requests, `X` is transactions/second. Requests/second also depends on the average number of requests per transaction and which business branches execute. Always state measurement units clearly.

### 2.2. Think Time Must Reflect Client Behavior

Think time is the interval a user spends reading or performing actions outside the system between two transactions. It can be constant, randomly distributed, or dependent on operation type.

- Zero think time creates a workload where users send transactions back-to-back immediately after each response; this is still a closed model.
- Excessively long think time makes offered load lower than reality.
- Omitting think time when production users read pages, enter data, or switch screens can overload the service in testing.
- Fixed think time can induce artificial synchronization if all users start simultaneously. Use jitter or a distribution matching real data.

Base think time on observed behavior or workload specifications. Do not pick arbitrary values solely to hit a desired RPS number.

## 3. Open Workload Model

An open model defines an arrival schedule independent of previous operation response times. For example, a test generates 100 new requests every second for 5 minutes. If the service slows down, the generator continues scheduling arrivals at the chosen rate.

```mermaid
sequenceDiagram
    participant G as Arrival scheduler
    participant S as Service
    G->>S: Arrival 1
    G->>S: Arrival 2
    G->>S: Arrival 3
    Note over S: Requests remain in-flight
    G->>S: Arrival 4 (on schedule)
    S-->>G: Response 1
    G->>S: Arrival 5 (on schedule)
    S-->>G: Response 2
```

An open model fits traffic coming from an external population that does not wait for service responses to trigger the next arrival—such as an API ingress serving many independent clients, webhooks, event ingestion, message producers, or time-triggered job schedules.

In an open model, concurrency is not fixed. If arrival rate stays constant while response time rises, the number of waiting or in-flight operations grows. This is a critical signal for evaluating queues, threads, connection pools, memory, and load resilience.

### 3.1. Arrival Rate and Throughput Are Distinct Quantities

- **Offered arrival rate:** operations scheduled or emitted at the load generation point per second.
- **Admitted/accepted rate:** operations accepted into the system through admission control.
- **Completion throughput:** operations completed per second.
- **Dropped/rejected rate:** operations dropped, rejected, or unable to start on schedule.

When the system is stable without drops or rejections, arrival rate, accepted rate, and completion throughput align closely over a sufficiently long window. Under overload, they diverge. For example, the generator schedules 200 requests/s while the service completes only 120 requests/s; the difference may sit in queues, be rejected, time out, or be dropped by the generator.

Do not report throughput of 120 requests/s as though the test only sent 120 requests/s if the actual offered load was 200 requests/s. Record offered, accepted, completed, and dropped rates together to explain how the system handled the load.

## 4. Little’s Law: Linking Arrival, Latency, and Concurrency

Little’s Law describes a stable system:

\[
L = \lambda W
\]

Where:

- `L`: average number of operations inside the system (in-flight/WIP).
- `λ`: average throughput across the same boundary, in operations/second.
- `W`: average time an operation spends inside that boundary.

For example, if the system steadily receives and completes 80 requests/s with an average latency of 0.25 seconds:

\[
L = 80 \times 0.25 = 20\ requests
\]

On average, roughly 20 requests are in-flight inside the measured boundary. If average latency rises to 2 seconds while throughput remains 80 requests/s:

\[
L = 80 \times 2 = 160\ requests
\]

Concurrent requests rise to roughly 160. This can increase request contexts, queue entries, threads/virtual threads, buffers, and connection leases.

Little’s Law applies to averages across the same boundary under sufficiently steady-state conditions. Do not substitute p95 latency for average `W`, and do not pair ingress arrival rate with latency measured solely at a downstream stage as if they belonged to the same system boundary. During periods where queues are rapidly growing or draining, the system is not in steady state; use the formula as a trend check rather than an exact instantaneous predictor.

## 5. Direct Comparison

| Characteristic | Closed model | Open model |
|---|---|---|
| Load generation | Fixed user population repeating transactions | Arrivals scheduled independently of completion |
| Trigger for new operation | Previous operation completes, usually plus think time | Follows arrival schedule/rate |
| Concurrency | Usually bounded by user count and requests per user | Varies with arrival rate and processing time |
| When latency increases | Offered load drops naturally | Offered load continues on schedule; in-flight count can rise |
| Think time | Typically part of the user cycle | Does not govern arrival rate; may be modeled inside business logic, while arrival scheduler stays independent |
| Visibility into saturation | Throughput can drop without generating real-world equivalent backlogs | Clearly exposes queue growth, overload, rejections, and tail latency when rate exceeds capacity |
| Suitable workloads | Finite users/clients waiting for responses | Traffic/event arrivals independent of service responses |
| Modeling risk | Underloads when production arrivals do not depend on responses | Generator may lack enough VUs/CPU/network to maintain the arrival schedule |

Neither model is universally superior. The right model is the one that reflects how real workloads arrive at the system under test.

## 6. When the Service Slows Down: Divergent Results

Suppose a service initially processes requests in 100 ms.

- With a 100-VU closed model and 900 ms think time, each VU generates roughly one transaction per second. Total offered load is approximately 100 transactions/s.
- When response time rises to 1 second, each VU only starts a new transaction after roughly 1 second response plus 0.9 seconds think time. Offered load drops to roughly 52.6 transactions/s.
- With an open model set to 100 arrivals/s, arrivals continue at 100/s when response time rises to 1 second. Average in-flight requests can climb toward 100 if the system still sustains 100 completions/s; if the service cannot sustain that throughput, backlog or rejections appear.

The closed model throttles itself when the service slows down. The open model continues applying pressure, closer to an ingress with independent arrivals. Consequently, a closed model may show fairly stable latency and throughput at the exact point where an equivalent open workload has already begun accumulating queues or timeouts.

## 7. Queue Growth and Instability Thresholds

Let `λ` be the arrival rate admitted into a queue and `μ` be the rate the service can complete work. When:

- `λ < μ`: the queue can stabilize provided workload and service time do not fluctuate excessively.
- `λ ≈ μ`: the system has thin headroom; small bursts or service-time increases can sharply elevate queue depth and latency.
- `λ > μ` sustained: backlog grows until the queue fills, requests time out, load shedding triggers, or resources exhaust.

An unbounded queue turns an arrival/service mismatch into memory retention. A bounded queue protects memory but requires an explicit full-queue policy: reject, drop, pause producer, or backpressure. In load tests, measure queue depth/bytes, enqueue wait, rejections, and time-in-queue—not just CPU utilization.

Open models are highly effective for finding sustainable arrival rates and testing behavior past thresholds. Do not run tests solely below capacity, as those tests fail to verify overload behavior.

## 8. Coordinated Omission and Underestimated Latency

Coordinated omission occurs when a load generator emits the next operation only after the previous one finishes, whereas production keeps generating arrivals while the service is slow.

For example, a closed-model VU sends a request, waits 2 seconds due to a server stall, and then sends the next request. During those 2 seconds, the VU skips the arrivals that an open source would have generated. Latency reports contain only actually sent requests and may omit the experience of arrivals that should have occurred during the stall.

To reduce bias:

- Choose an open model when production arrivals are independent of completion.
- Record both scheduled arrival time and actual operation start time.
- Track generator delay, missed/dropped iterations, and client-side generator queues.
- Distinguish latency from scheduled time, from actual send time, and from server receipt time.
- Apply histogram/correction techniques when supported by tools, though post-processing is no substitute for the right arrival model.

A closed model is not wrong when modeling sequential interactive users. Bias arises when using it to represent an independent arrival source without accounting for offered load shrinking as latency grows.

## 9. Selecting a Model Based on Real Workload

### 9.1. Closed Model Fits When

- There is a finite, relatively stable number of concurrent clients/users.
- Clients wait for a response before sending the next transaction.
- Think time is a real part of user behavior.
- The goal is to measure the experience of a specific user population.
- Example: users logging in, opening pages, reading content, filling forms, and submitting.

### 9.2. Open Model Fits When

- Arrival rate is determined externally to the service under test.
- Many independent clients continue sending requests even while prior requests are slow.
- There are event streams, webhooks, scheduled batches, or rate-driven message producers.
- The goal is to verify capacity at a defined offered rate and overload behavior.
- Example: an API gateway receiving traffic from thousands of clients, telemetry ingestion, webhook bursts, or an event consumer pulling from a broker.

### 9.3. Hybrid Workloads

Production often mixes multiple workload classes. For example, a system may have sequential interactive users, independent webhooks, and scheduled batch jobs. You can combine:

- Closed scenarios to simulate user populations and think time.
- Open scenarios to emit webhooks/events according to an arrival profile.
- Separate quotas, priorities, and resource budgets per workload class.

When combining them, state the rate and concurrency of each class explicitly. Avoid adding closed-scenario VUs to an open-scenario arrival rate and calling the sum a single concurrency target.

## 10. k6 Example: Closed Model with `constant-vus`

In k6, `constant-vus` is a closed executor: it maintains a fixed number of VUs running iterations continuously. Each VU starts the next iteration only after the current one finishes.

```javascript
import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  scenarios: {
    interactive_users: {
      executor: 'constant-vus',
      vus: 50,
      duration: '5m',
    },
  },
};

export default function () {
  http.get('https://service.example.test/catalog');
  sleep(1.5); // Think time after response completes.
}
```

In this example, there are 50 VUs; each waits for the request to finish and sleeps 1.5 seconds before the next iteration. If the endpoint slows down, iterations/second drops naturally.

`constant-vus` bounds VUs, not a fixed RPS. Measured RPS depends on response time, think time, and the number of requests per iteration.

## 11. k6 Example: Open Model with `constant-arrival-rate`

`constant-arrival-rate` schedules iteration starts according to a rate and time unit, independent of when earlier iterations finish. k6 uses available VUs to execute those iterations.

```javascript
import http from 'k6/http';

export const options = {
  scenarios: {
    api_arrivals: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
};

export default function () {
  http.get('https://service.example.test/catalog');
}
```

This example schedules 100 iterations per second for 5 minutes. Since each iteration performs a single HTTP request, expected offered request rate is 100 requests/s when the generator has enough capacity. If an iteration issues three requests, a 100/s iteration rate does not mean 100 requests/s; emitted requests may be roughly 300/s if all three always run.

`preAllocatedVUs` is the pre-allocated VU count; `maxVUs` caps the maximum VUs the executor can use. If iterations run slowly and no VUs remain available, k6 can record `dropped_iterations`. When this metric appears, the test failed to sustain the full arrival schedule; increase generator capacity or lower target rate after diagnosing the cause, then rerun. Do not report results as if the service received full offered load.

## 12. Do Not Confuse Iteration Rate with Request Rate

Load tools may define arrivals in terms of iterations, transactions, messages, or HTTP requests. For example, one iteration might:

1. Call a token endpoint.
2. Read the catalog.
3. Send a cart update.
4. Check out.

If the arrival rate is 20 iterations/s and each iteration fires 4 requests, total request rate may be near 80 requests/s depending on branches, retries, and skipped calls. For multi-step transactions, measure:

- Iterations/transactions scheduled, started, and completed.
- Request count per endpoint.
- Arrival rate at ingress.
- Retry and redirect counts.
- Dropped iterations and client-side errors.

Document units clearly in the test plan and dashboards. Never compare `transactions/s` from one tool directly with `requests/s` from another.

## 13. The Generator Also Has Resource Limits

An open model needs a generator capable of maintaining the arrival schedule even when the target slows down. If the generator lacks CPU, memory, sockets, ephemeral ports, or VUs, results will reflect generator limits rather than the service.

Monitor on the generator side:

- CPU utilization and throttling.
- Memory/RSS, GC, and allocation rate if the generator runs on a JVM.
- Active VUs/workers and maximum limits.
- Socket/FD counts, ephemeral ports, and connection reuse.
- Network bandwidth, packet loss, and DNS/connect latency.
- Scheduled vs. actual iteration starts, dropped iterations, and local queues.

If the generator hits max VUs or 100% CPU, you cannot conclude the service has capacity matching the configured offered rate. You may need to distribute generators across multiple hosts, optimize script overhead, or use a more production-like network topology.

## 14. Designing Arrival Profiles for Open Models

Not every open workload is a flat constant. Arrival profiles can be:

| Profile | Characteristic | Used for |
|---|---|---|
| Constant rate | Steady arrivals over time | Determining sustainable rate and steady-state resource budgets |
| Ramp-up | Rate increases gradually on schedule | Finding saturation onset and headroom |
| Step load | Rate rises in discrete steps and holds steady | Comparing latency/queues/resources at each level |
| Spike/burst | Sharp increase over a short duration | Testing queue capacity, backpressure, and recovery |
| Periodic wave | Rate rises and falls cyclically | Simulating hourly/daily traffic or batch schedules |
| Randomized arrival | Arrivals with random inter-arrival variation | Simulating dispersed traffic, avoiding artificial pacing |

Constant arrival is easy to analyze but may miss production bursts and correlations. Use real arrival traces/histograms where available, after stripping sensitive information and normalizing data.

## 15. Comparing Two Models in an Experiment

When comparing, hold essential factors fixed:

- Same endpoint/request mix and payload distribution.
- Same dataset, cache state, database, and dependency capacity.
- Same warm-up duration and steady-state window.
- Same SLOs and latency measurement boundaries.
- Same service version, JVM flags, container CPU/memory limits.
- Explicit think time/closed population or arrival schedule/open rate.

Do not compare two tests simply because both say "100 users." 100 closed VUs are not equivalent to 100 open arrivals/s. One drives load via a user loop; the other drives arrivals by schedule. Compare based on workload semantics and actual offered rate/throughput.

## 16. Using Closed Models to Validate Resource Budgets

Closed models help measure the resource cost of a given user population:

- CPU per transaction and total CPU as user count grows.
- Heap allocation rate and live set by in-flight transaction count.
- Threads/virtual threads, worker pools, and queues.
- Connection pool active/idle/pending.
- File descriptor/socket counts and connection reuse.
- GC pauses and response time versus population.

Increase VUs gradually to observe the point where throughput stops scaling proportionally, latency begins breaching SLOs, or pools/queues hit limits. Because users wait for responses, closed models may not create backlogs like open traffic; use them to answer "how many sequential users experience SLO-compliant performance?"

## 17. Using Open Models to Validate Capacity and Overload Budgets

Open models help test the service at defined offered arrival rates:

- CPU utilization/throttling at each rate.
- Heap/direct memory and allocation as in-flight grows.
- Queue depth/bytes, pending tasks, and backpressure.
- Active workers/platform threads and virtual threads.
- Connection pool pending/acquire timeouts.
- FD/socket counts, TCP states, and connection churn.
- Completed throughput relative to offered/accepted rate.
- p50/p95/p99 latency, timeouts, rejections, and error rates.

Step up the rate, hold long enough for queues/resources to stabilize, and test one controlled step past capacity to verify admission control, load shedding, and recovery. Do not ramp endlessly once queues/memory cross safety thresholds.

## 18. Essential Load Test Phases

A test plan can include:

1. **Warm-up:** initialize JIT, connection pools, caches, and runtime; exclude this phase from steady-state results.
2. **Baseline:** low load to verify functionality and baseline resource usage.
3. **Ramp/step:** increase VUs or arrival rate according to the chosen model.
4. **Steady state:** hold a load level long enough to measure latency, throughput, and resource plateaus.
5. **Peak/burst:** simulate traffic spikes or higher-than-normal arrival profiles.
6. **Overload:** test rejection/backpressure/timeouts past sustainable capacity.
7. **Recovery:** reduce or stop arrivals and measure time for queues, memory, pools, and threads to return to baseline.
8. **Soak:** sustain load over a long period to uncover leaks, resource accumulation, and time-based degradation.

Do not use a short test to conclude there are no leaks. Leaks usually appear via gradual upward trends across multiple cycles or long durations.

## 19. Analyzing Results by Model

Dashboards should separate metrics by model:

| Group | Closed model | Open model |
|---|---|---|
| Load driver | VU count, think time, transaction cycle | Scheduled arrival rate, actual start rate, dropped iterations |
| Service input | Request rate emitted by VUs | Offered/admitted arrival rate |
| Completion | Transaction/request throughput | Completion throughput and ratio to offered rate |
| Concurrency | Active VUs and in-flight requests | In-flight operations, queues, and active workers |
| Latency | Response/cycle latency of actually sent requests | Scheduled-to-start, client latency, and server latency |
| Saturation | Slowing VU cycles, dropping throughput, pool/CPU/GC | Queue growth, rising in-flight, timeouts/rejections, and resource saturation |

For both models, measure p50/p95/p99, error rate, timeouts, CPU, heap, GC, threads, FDs, sockets, pools, and queues. For open models, also record offered rate and dropped arrivals; for closed models, record population and think time.

## 20. Example: Determining Capacity with an Open Model

Suppose a test ramps arrival rate upward:

| Offered rate | Completed rate | p95 latency | Queue depth | CPU |
|---:|---:|---:|---:|---:|
| 50 req/s | 50 req/s | 120 ms | 0–2 | 35% |
| 100 req/s | 99 req/s | 180 ms | 1–5 | 58% |
| 150 req/s | 145 req/s | 420 ms | 5–20 | 78% |
| 200 req/s | 160 req/s | 1.8 s | Growing continuously | 95% |

Numbers are illustrative only. At 200 req/s, completion throughput fails to keep pace with offered rate and the queue grows continuously. This indicates load has exceeded sustainable capacity under the test conditions. Do not declare capacity to be 200 req/s merely because the generator was configured at that rate. Choose a lower operating point with headroom, then re-verify SLOs and resource budgets.

In production, sustainable capacity also depends on request mix, payloads, dependencies, replica count, cache hit ratio, and traffic bursts. An RPS figure without a workload definition lacks sufficient meaning.

## 21. Example: Analyzing a Closed Model

Suppose VU count steps upward while think time stays 1 second:

| VUs | Transaction throughput | Average latency | CPU |
|---:|---:|---:|---:|
| 20 | 18 txn/s | 100 ms | 20% |
| 50 | 42 txn/s | 180 ms | 45% |
| 100 | 65 txn/s | 540 ms | 82% |
| 150 | 68 txn/s | 1.2 s | 96% |

Numbers are illustrative only. Increasing from 100 to 150 VUs barely raises throughput while latency jumps sharply. The system may have hit saturation; adding users merely lengthens wait times. A closed model answers how a growing user population experiences the system, but does not directly tell you how the service would handle arrivals continuing at 150 transactions/s regardless of response time.

## 22. Combining with JVM/Container Resource Budgets

When testing runtime resource management modules, define limits and metrics before running:

- **CPU:** quota/cores, throttling, process CPU, and CPU per operation.
- **Heap:** `Xmx`, live set, allocation rate, GC pauses, and old-gen occupancy.
- **Off-heap/native:** direct buffers, NMT, RSS/PSS, and container memory.
- **Threads:** platform/virtual thread counts, executor workers, queues, and PID limits.
- **Files/sockets:** open FDs, TCP states, connection churn, and ephemeral ports.
- **Connection pools:** max, active, idle, pending, acquire latency, and timeouts.
- **Queues/buffers:** item count, retained bytes, wait time, rejections/drops, and backpressure.
- **Deadlines:** request timeouts, queue wait, downstream timeouts, and cleanup reserves.

Closed models illuminate per-user/per-transaction resource cost and scaling by population. Open models illuminate aggregate resource behavior when arrivals continue while the service slows down. Both perspectives complement each other when validating resource budgets.

## 23. Common Mistakes

- **Treating 100 VUs as 100 requests/s:** closed VUs also depend on response time and think time. Measure actual throughput.
- **Using a closed model for independent arrivals:** slow service causes offered load to drop automatically. Use an open model if production arrivals continue.
- **Using an open model for sequential users:** can create overlapping requests unlike real clients. Model think time and concurrency to match user behavior.
- **Confusing offered rate with completed throughput:** under overload these diverge. Report scheduled, accepted, completed, and dropped rates.
- **Ignoring dropped iterations:** the generator fails to emit full arrivals while dashboards still show target rate. Monitor generator metrics.
- **Failing to measure think time:** closed models can become far too heavy or far too light.
- **Comparing models by identical VU counts:** the two models have different semantics. Compare by workload definition and actual rates.
- **Looking only at average latency:** tail latency may breach SLOs. Monitor p95/p99 and histograms.
- **Applying Little’s Law outside steady state or across mismatched boundaries:** inferred concurrency becomes meaningless. Use consistent boundaries and averages.
- **Failing to check the generator:** CPU/network/VU limits can delay the arrival schedule.
- **Failing to check queues:** CPU may not be at 100% yet queues are already growing due to downstream bottlenecks or thread/connection limits.
- **Using short tests to rule out leaks:** soak and recovery tests are required.
- **Failing to simulate bursts:** constant rates can miss peak traffic and queue pressure.

## 24. Model Selection and Test Execution Checklist

- Do production arrivals depend on client responses?
- Do clients wait for responses and pause for think time before the next transaction?
- Is the target a user population, request arrivals, transaction arrivals, or message arrivals?
- Was closed, open, or hybrid chosen according to actual semantics?
- Are think times and request mixes backed by data?
- Is the open arrival rate maintained independently of completion?
- Does the generator have enough CPU, memory, network, VU, and socket capacity?
- Are scheduled/actual starts and offered/accepted/completed/dropped rates measured?
- Are in-flight counts, queue count/bytes, workers, connection pools, and tail latency measured?
- Have warm-up, steady state, peak, overload, recovery, and soak phases been defined?
- Were JVM/container resource limits and SLOs defined before testing?
- Do results clearly state units: iterations/transactions/requests/messages?
- Have coordinated omission and generator delay been checked?
- Was a sustainable rate with headroom identified rather than looking only at peak throughput?

## 25. Conclusion

A closed model maintains a fixed client population and issues the next transaction only after the previous one completes, usually plus think time. When the service slows down, offered load decreases automatically. An open model schedules arrivals independently of completion; when the service slows down, in-flight operations and queues can grow, exposing saturation, backpressure, and overload behavior.

Choose the model based on how the real workload reaches the system. Use a closed model to simulate finite users/clients waiting for responses; use an open model to verify capacity under an independent arrival rate; combine them in a hybrid model when production mixes traffic types. Always distinguish offered arrival rate from accepted/completed throughput, measure latency against explicit boundaries, track dropped iterations, and monitor generator capacity. Combine results with CPU, heap/off-heap, thread, FD/socket, connection pool, and queue metrics to establish sustainable load and headroom for the service.
