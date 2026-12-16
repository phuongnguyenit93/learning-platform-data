# Verifying That the Load Generator Does Not Become a Bottleneck

*Chapter: Workloads and Baselines*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, reliability testing must generate controllable load to observe SLIs/SLOs, long-running behavior, dependency fault tolerance, overload, failover, and data recovery. The load generator is part of the experiment: it creates requests or messages, measures response times, and collects results. If the load generator itself exhausts CPU, memory, network, sockets, or scheduling capacity, the load reaching the service will fall below configuration and latency figures may be skewed.

Therefore, before concluding that a service achieves a throughput target, handles peak load, or recovers under load, the team must prove that the load generator has enough capacity for the planned workload. This lesson focuses on recognizing generator bottlenecks, distinguishing them from limits of the system under test, comparing offered load versus achieved load, selecting load generation models, and gathering evidence from both sides.

## 1. Where Does the Load Generator Fit in the Experiment?

A load test has at least three components:

1. **Test controller:** configures scenarios, starts and stops workers, distributes load, tags run IDs, and stores results.
2. **Load generators:** construct requests/messages, manage connections, encode/decode payloads, measure latency, and record outcomes.
3. **System under test (SUT):** gateways, services, databases, brokers, and dependencies involved in business processing.

~~~mermaid
flowchart LR
    A["Test controller<br/>run ID / schedule"] --> B["Load generators"]
    B --> C["Network / gateway"]
    C --> D["Service under test"]
    D --> E["Dependencies"]
    D --> F["Metrics / logs / traces"]
    B --> G["Client-side metrics"]
    F --> H["Comparison"]
    G --> H
~~~

When the SUT slows down, the generator may have to keep more pending requests open, consuming additional memory and connections. When responses are large, the generator must also receive bytes, decode, parse, and potentially validate content. Over HTTPS, TLS handshakes and encryption/decryption also consume CPU. Thus, a generator does more than merely emit requests; it performs work that can hit limits before the SUT does.

A test is trustworthy only when generated load, SUT-received load, and SUT-completed work are clearly separated. A configured rate of 1,000 requests/second does not prove that 1,000 requests/second actually reached the service.

## 2. Distinguishing Generator Bottlenecks from SUT Bottlenecks

A **generator bottleneck** occurs when one or more resources on the load generator limit the rate at which requests are generated or measured. A **SUT bottleneck** occurs when the target system's processing capacity is the limiting factor. Both can occur simultaneously: a slow SUT causes pending requests on the generator to grow, which then exhausts generator resources as well.

### 2.1. Signs at the Load Generator

Signals to monitor:

- High generator CPU or frequent CPU throttling.
- Growing memory, heap, or garbage collection over time.
- Blocked event loops, worker threads, or schedulers.
- Sockets, file descriptors, or ephemeral ports approaching limits.
- Client connection pools running out of slots or rising connection wait times.
- Network transmit/receive approaching NIC or bandwidth limits.
- Unusual spikes in TLS handshakes, DNS lookups, or connection establishment.
- Growing internal generator queues; requests are scheduled but not yet sent.
- Loggers, serializers, parsers, or assertions consuming heavy CPU/I/O.
- Workers missing heartbeats, drifting off schedule, or falling behind pace.
- Rising client-side request drop rates even though the SUT reports no saturation.

Low CPU does not rule out a generator bottleneck. A generator can be constrained by bandwidth, socket counts, ephemeral ports, lock contention, an event loop, or a dependency it calls itself. Inspect multiple signals together.

### 2.2. Signs at the SUT

Common signals on the target side:

- Rising CPU, memory, disk I/O, or network usage on services/hosts.
- Saturated thread pools, connection pools, or worker pools on the SUT.
- Growing SUT queues, rising consumer lag, or lengthening oldest message age.
- Rising dependency latency and timeouts.
- Server-side p95/p99 climbing alongside error rates.
- Autoscaling adding replicas yet capacity remains insufficient or scales too slowly.
- Completed throughput plateauing even as received requests rise.
- Logs or traces showing processing time concentrated in a specific component.

Do not conclude the SUT is bottlenecked solely because the client sees high latency. Client-measured time can include wait time to be emitted, DNS, TCP/TLS, payload transfer, response processing, and queueing inside the generator. Cross-check with server-recorded timings.

### 2.3. Quick Diagnostic Comparison Table

| Observation | Likely Generator Bottleneck | Likely SUT Bottleneck |
|---|---|---|
| Generator CPU | High, throttled, or workers falling behind | Typically normal |
| SUT CPU | May have headroom | High or throttled |
| Scheduled requests | Rising, while start/send is delayed | Emitted on schedule |
| Requests received by SUT | Lower than offered load | Close to offered load, unable to process in time |
| Queue at generator | Growing | May grow due to slow responses |
| Queue at SUT | May not grow if requests never arrive | Typically grows if service accepts faster than it processes |
| Client latency | May rise due to client-side waiting | Rises alongside server-side latency |
| Server-side latency | Normal or minimal variance | Rises noticeably |
| Scaling out generators | Achieved throughput increases | Typically no improvement if SUT is the limit |
| Scaling out SUT | Little impact if generator remains bottlenecked | Can increase throughput or reduce latency |

These are diagnostic indicators, not absolute rules. For example, a slow SUT can force the generator to hold many connections and spend more CPU parsing responses, saturating both sides. Use timelines and metrics from both sides to pinpoint where degradation started.

## 3. Measuring Offered Load, Achieved Load, and Completed Output

These three concepts must be recorded separately:

- **Offered load:** the volume of requests/messages the scenario intends to send to the system over a period of time.
- **Achieved load:** the volume of requests/messages the generator actually sends or the SUT actually receives, depending on the measurement point.
- **Completed throughput:** the volume of requests/messages processed to completion per business criteria over a period of time.

In a stable system, these values may be close. Under overload, faults, or generator bottlenecks, they can diverge significantly.

### 3.1. Tracking the Request Lifecycle

A useful set of counters should distinguish:

1. Scheduled: requests due per schedule.
2. Started: workers actually begin handling the request.
3. Sent: requests transmitted over the client/network.
4. Received: SUT or gateway confirms receipt.
5. Completed: final outcome obtained per measurement criteria.
6. Failed: requests ending in error.
7. Timed out: deadline exceeded.
8. Dropped/skipped: requests not emitted or discarded per generator policy.
9. Queued: requests waiting for resources on either the generator or SUT side.

Not every tool provides all these counters. If only sent and completed are available, document that limitation. Never lump unsent requests into SUT failures.

### 3.2. Example of Divergence Between Configured and Actual Load

Suppose a scenario specifies 800 requests/second for 10 minutes. As planned, expected requests total 480,000. Observed results:

| Measurement Point | Count in 10 Minutes | Average Rate |
|---|---:|---:|
| Scheduled | 480,000 | 800 requests/second |
| Started | 420,000 | 700 requests/second |
| Sent | 414,000 | 690 requests/second |
| SUT received | 410,000 | 683.3 requests/second |
| Completed | 390,000 | 650 requests/second |
| Failed or timed out after send | 20,000 | 33.3 requests/second |
| Unsent or dropped | 66,000 | 110 requests/second |

In this example, the SUT received only about 683 requests/second despite configuring 800. A major gap appeared before requests were even sent. Reporting only 650 completed requests/second could cause the team to mistake a generator limit for a SUT limit.

Analyze the unsent portion: did workers lack CPU, connections, or sockets; did requests queue inside the generator; or could the scheduler not sustain the arrival rate? Meanwhile, the 20,000 post-send failures still need classification by response, timeout, and server-side telemetry.

### 3.3. Defining Consistent Denominators

Error rates must specify their denominator. Different ratios can be computed:

- Error rate over requests received by the SUT.
- Error rate over requests sent by the generator.
- Rate of requests not emitted on schedule.
- Rate of uncompleted business transactions.

Do not use a single ratio for every purpose. For instance, an API SLI may be computed over valid requests reaching the gateway, whereas load-test validity also requires examining requests scheduled that the generator failed to emit.

## 4. Choosing the Right Load Model and Avoiding Coordinated Omission

The load generation model governs how requests are scheduled when the system slows down.

### 4.1. Open Workload

An open workload generates requests at a defined arrival rate, relatively independent of prior response times. For example, the generator attempts to emit 500 requests/second even as responses begin slowing down.

Suitable when testing:

- Can the SUT handle a defined arrival rate?
- When latency climbs, how do queues and error rates behave?
- How does the system react to bursts or peaks?
- Do circuit breakers, backpressure, and admission control engage?

An open workload keeps offered load stable, but the generator must have enough capacity to keep pace with the schedule. If workers fall behind, measure scheduled-versus-started lag and dropped requests.

### 4.2. Closed Workload

A closed workload uses a fixed number of clients or virtual users. Each client typically sends the next request after the prior one completes, optionally with think time.

Suitable when simulating user behavior or a fixed number of concurrent sessions. When the SUT slows down, each client waits longer, so aggregate request rates may decline.

Closed workloads are not wrong; they answer a different question. If the goal is simulating sequential user behavior, this model fits. If the goal is holding incoming request rates constant while the system degrades, an open workload or equivalent arrival-rate model is needed.

### 4.3. Coordinated Omission

**Coordinated omission** occurs when a load generator sends the next request only after the previous request completes, meaning intervals where the system slows down are also intervals where the generator stops creating new requests. Requests that should have arrived during that period never appear in the latency sample.

For example, a client sends one request per second. When the SUT hangs for 10 seconds, the client waits for the response before sending the next request. The report may record only one request taking 10 seconds, even though the system should have received roughly 10 more requests during that span. The latency distribution can understate the impact of an outage under a fixed arrival rate.

Mitigations:

- Choose an open workload if the question requires an arrival rate independent of response times.
- If using a closed workload, explicitly state the model and interpret results in terms of fixed client count.
- Use tools or histograms supporting coordinated omission correction where appropriate.
- Record scheduled timestamps alongside actual start timestamps.
- Report both latency of emitted requests and delays relative to the schedule.
- Never use a closed workload to conclude the SUT handles a fixed arrival rate higher than the actual rate generated.

## 5. Resources That Can Turn a Generator into a Bottleneck

### 5.1. CPU and Scheduling

Generator CPU handles request construction, TLS, serialization/deserialization, response parsing, assertions, logging, and statistics. A scenario with large JSON responses or heavy assertions can consume substantial client-side CPU.

Monitor:

- Overall CPU and per-process/worker CPU.
- CPU throttling when running in containers.
- Run queues and context switches.
- Event-loop lag or scheduler delay.
- Worker busy/idle ratios and queued tasks.
- Garbage collection and pause times.
- Serialization/parsing or assertion times if exposed by the tool.

If CPU rises alongside scheduled-to-start lag, the generator may be falling behind. However, high CPU alone does not prove the generator is the bottleneck; verify using achieved load, NIC, worker queues, and scaling out generators.

### 5.2. Memory and Garbage Collection

Each pending request can hold connections, buffers, response bodies, metadata, and trace context. When latency increases, in-flight requests grow, driving memory pressure. If the generator retains full responses or detailed logs in memory, consumption scales with request count.

Monitor:

- Working set, heap, and memory limits.
- In-flight request counts and response sizes.
- Allocation rates and GC pauses.
- Internal queues and buffers.
- OOM events, restarts, or memory growth over time.

Do not retain large response bodies if only status codes, latency, and a few validation fields are needed. If content checks are required, use minimal assertions or deliberate sampling, and document the percentage of requests fully inspected.

### 5.3. Network and Bandwidth

The generator must transmit requests and receive responses. With large responses, network receive can hit limits before CPU does. A simple payload estimate:

Payload bandwidth ≈ request rate × (request size + response size).

For example, 500 requests/second with 2 KB requests and 10 KB responses:

- Total payload per request: ~12 KB.
- Total payload per second: ~6 MB/s.
- Equivalent to roughly 48 Mbit/s before protocol overhead, TLS, retransmissions, and other streams.

This is only a rough estimate. Measure actual NIC throughput, packet drops, retransmissions, RTT, and network queues. If the generator and SUT share a host or network segment, internal traffic can also contend for resources on both sides.

### 5.4. Sockets, Ephemeral Ports, and File Descriptors

Opening too many short-lived connections can exhaust ephemeral ports, file descriptors, or socket limits. `TIME_WAIT` and connection churn can become issues when the generator continuously opens new connections.

Monitor:

- Open connections and new connections per second.
- Socket counts by state.
- File descriptor usage.
- Ephemeral port range and bind/connect errors.
- Connection pool wait times and keep-alive reuse.
- DNS lookup and TLS handshake rates.

If the test aims to simulate clients reusing connections, enable appropriate keep-alive settings. If the aim is testing connection establishment overhead, build a dedicated scenario and mark it explicitly as a test variable.

### 5.5. TLS, DNS, and Response Processing

TLS handshakes, certificate validation, DNS resolution, gzip decompression, JSON parsing, and response validation all incur costs on the generator side.

Define what the test needs to measure:

- If measuring end-to-end user latency, TLS and DNS overhead may legitimately belong in the result.
- If measuring service processing capacity after connection establishment, standardize connection reuse and isolate connection setup overhead.
- If responses are large, measure both bytes received and parsing duration.
- If the test validates payloads, do not strip assertions to lighten the generator without documenting that change.

Do not compare two runs with differing TLS, keep-alive, compression, or response validation configurations without treating those differences as independent variables.

### 5.6. Logging, Tracing, and Statistics

Writing a detailed log entry for every request can generate heavy I/O and CPU overhead. Tracing at 100% sampling or synchronous exporting can also slow down the generator. Percentile reporting can consume large amounts of memory if the tool retains raw samples for too long.

Countermeasures:

- Use aggregated metrics for all requests and detailed logs for errors or representative samples.
- Write logs asynchronously or in batches if supported by the tool.
- Configure sampling explicitly and keep the same rate across runs.
- Monitor disk I/O and log exporter queues.
- Ensure the tool does not log full response bodies unnecessarily.
- Decouple measurement overhead from the workload where possible, while documenting the setup.

## 6. Estimating Generator Capacity Before Running

Do not pick generator counts based purely on guesswork or available machines. Estimate resources from the workload and validate via a calibration run.

### 6.1. Estimating Concurrency

Under relatively steady conditions, Little's Law provides an estimate of in-flight requests:

Average concurrency ≈ arrival rate × average response time.

For example, if the generator emits 400 requests/second and average response time is 0.25 seconds:

Average concurrency ≈ 400 × 0.25 = 100 in-flight requests.

If latency rises to 1 second during treatment, in-flight requests can climb to roughly 400 at the same arrival rate. The generator must have sufficient connections, memory, and workers to sustain that load. This formula estimates steady-state conditions; when queues grow or traffic shifts rapidly, measure actual concurrency.

### 6.2. Estimating Network Usage

Sum request bytes and response bytes according to the request mix. Add protocol overhead, TLS, retransmissions, and telemetry traffic. Compare against NIC and network path capacity, leaving margin for bursts.

If response sizes follow a wide distribution, do not rely solely on average size. A small percentage of very large responses can trigger spikes in memory and network receive.

### 6.3. Calibration Across Load Levels

Run stepped trials, e.g., 10%, 25%, 50%, 75%, and 100% of the target load. At each step, record:

- Offered rate and achieved rate.
- Scheduled-to-start lag.
- Sent, received, and completed throughput.
- CPU, memory, network, sockets, and worker queues.
- Client-side latency and server-side latency.
- Errors, timeouts, and dropped requests.

The goal is finding a region where the generator sustains the workload with ample headroom. No single CPU or memory threshold applies universally across all tools; safe limits depend on burst capability, duration, GC, network, and workload variability. Establish operational thresholds for your specific test environment and validate them with data.

### 6.4. Capacity Headroom

A generator should not run near saturation during a control run, because a treatment may slow responses, increase in-flight requests, and increase response-processing costs. Maintain headroom for:

- Higher latency and more pending requests.
- Larger response bodies or higher error volumes.
- TLS reconnects and retries.
- Statistics, logging, and export overhead.
- Short bursts or shifts in request mix.

If multiple generators are needed, distribute the workload evenly and record each worker's configuration. One weak or disconnected worker can produce less load than expected even when the aggregate config appears right.

## 7. Distributing Load Across Multiple Generators

When one machine lacks capacity, multiple independent generators can be run. Ensure total offered load, emission schedules, and data are distributed properly.

### 7.1. Splitting Rates

If the total target is 1,000 requests/second across 4 generators, 250 requests/second can be assigned per machine. However, actual totals must be computed from each machine's observed metrics, not merely by summing configured allocations.

Record:

- Generator ID and host.
- Per-worker target rate.
- Actual started/sent/completed rates.
- Per-worker CPU, memory, network, and sockets.
- Worker heartbeats and start/end timestamps.
- Request ID ranges or seeds to avoid data collisions.

### 7.2. Synchronizing Start Times and Schedules

If generators start at staggered times, total load may ramp gradually instead of producing the intended burst. Use a barrier mechanism or shared start schedule, and measure actual skew.

Use UTC timestamps to align across machines. For measuring durations within a single machine, prefer monotonic clocks. If clock skew is significant, do not merge time series across multiple generators without adjustment or stating the uncertainty.

### 7.3. Avoiding Making the Coordinator a Bottleneck

A central controller can become a bottleneck if it continuously dispatches commands, distributes payloads, or receives per-request results. Prefer letting workers execute their assigned schedule autonomously and send batched aggregated metrics. Monitor controller CPU, network, queues, and heartbeats.

Avoid routing entire responses through the controller if workers can aggregate locally. That reduces orchestration load and shields measurements from collection-channel interference.

### 7.4. Checking for Uneven Distribution

Some generators may receive heavier workloads due to data, tenant, or payload distributions. Compare achieved rates and resource usage per worker. If one worker saturates while others sit idle, total load will be capped by the overloaded worker or the distribution strategy.

Distribute requests via hash, round-robin, or sharding depending on the objective. Record the algorithm and seed for reproducibility. When testing hot keys, unevenness may be an intentional part of the simulated workload rather than a distribution bug.

## 8. Measuring Latency Accurately on Both Client and Server

### 8.1. Client-Side Latency

Client-side latency typically measures from when the client initiates a request until it receives the complete response per tool definition. It may include:

- Waiting for a worker or connection pool slot.
- DNS, TCP, and TLS if establishing a new connection.
- Request transmission time.
- Transit and SUT processing time.
- Response transmission time.
- Decompression, parsing, or response validation if timed by the tool.

Clearly document start and stop boundaries. If generator-internal queue time is excluded, reports may omit delays occurring before the request is actually transmitted.

### 8.2. Server-Side Latency

Server-side latency is measured at the gateway or service based on internal processing milestones. It typically excludes portions of client-side time such as DNS or queueing on the generator.

Comparing client and server:

- Client latency rises, server latency stays steady: inspect generator queues, network, DNS, TLS, or response transfer.
- Both rise similarly: SUT or dependencies may be slowing down.
- Server receives fewer requests than offered rate: inspect generator, network, and gateway ingress.
- Server completes fewer requests than received: inspect internal processing, queues, and dependencies.

The two measurements need not match due to different boundaries and scopes. Use traces or request IDs to correlate corresponding observations.

### 8.3. Recording Scheduled and Actual Start Times

For open workloads, record both the scheduled emission time and the actual send start time. The difference is schedule lag.

If schedule lag climbs steadily, the generator is failing to keep up with the arrival schedule or the scheduler is delayed. In that case, latency measured from actual start might still look healthy, even though experience relative to the arrival schedule has degraded.

Reports should capture:

- Scheduled-to-start delay.
- Client request duration.
- Server processing duration.
- End-to-end business completion time.

Do not sum or directly compare these durations if they use different start/end boundaries without explanation.

## 9. Process for Verifying the Generator Is Not a Bottleneck

### Step 1: Define Workload and Criteria

Record target arrival rate, request mix, payloads, response sizes, concurrency, duration, open/closed model, and SLIs to measure. Define acceptable offered-versus-achieved deviation upfront.

### Step 2: Inspect Generator Machines and Tools

Verify CPU, memory, network, sockets, file descriptors, connection pools, event loops, logging, and telemetry. Record tool version, runtime, worker configuration, and OS/container limits.

### Step 3: Run Low-Load Calibration

Start at low load to confirm requests succeed, responses are valid, data reconciles, and metrics are collected on both sides. Gradually step up load and watch for when the generator begins exhibiting schedule lag or approaching resource limits.

### Step 4: Check the Path and Client Overhead

Determine whether DNS, TLS, keep-alive, compression, response parsing, and assertions belong within measurement scope. Standardize configurations across runs. If generator overhead must be isolated, run an appropriate client benchmark or test endpoint and note its limitations.

### Step 5: Execute a Control Run

Inject no target faults. Sustain the planned workload and record offered, started, sent, SUT-received, completed, failed, and dropped counts. Monitor both the generator and SUT over the same time window.

### Step 6: Verify Headroom and Stability

Confirm the generator does not saturate, schedule lag does not grow unboundedly, network has margin, and workers maintain heartbeats. For soak runs, monitor memory, GC, sockets, and log queues over time.

### Step 7: Test with Multiple Generators if Needed

Increase worker count and partition total load. Compare total achieved rate, SUT resources, and latency. If adding generators substantially raises achieved load while the SUT remains unsaturated, a single generator was likely the bottleneck.

### Step 8: Post-Run Reconciliation

Inspect request counts across stages, client/server latency, errors, drops, data, and queues. Classify the run as valid, invalid, or inconclusive. Never use invalid results to draw conclusions about SUT capacity.

## 10. Diagnosing via Metric Patterns

| Observed Pattern | Potential Cause to Investigate | Verification Step |
|---|---|---|
| High scheduled rate, low started rate; high generator CPU | Generator unable to schedule or construct requests fast enough | Profile workers, reduce parse/log overhead, scale generators |
| Adequate started rate, low sent rate; high connection wait | Connection pool, sockets, or client networking | Inspect pools, ephemeral ports, DNS, and connection reuse |
| Adequate sent rate, low SUT received | Network path, gateway ingress, or sent/received counting differences | Match request IDs, check packet/ingress metrics |
| SUT received near offered, low completed; rising server latency | SUT or dependency saturated | Check queues, CPU, pools, and dependencies |
| High client latency, normal server latency | Generator queue, network, TLS, or response transfer | Compare schedule lag and traces |
| Adding generators increases throughput while SUT has spare resources | Previous generator was the limit | Repeat with fixed total load and configuration |
| Adding generators does not increase throughput; high SUT saturation | SUT is likely the limit | Scale or optimize SUT in a separate experiment |
| Generator network saturated, low CPU | NIC or network path is the limit | Measure byte rates, packet drops, and response distributions |
| Generator memory grows over time, GC pauses increase | Accumulated buffers/responses/logs | Profile allocations, cap response retention, check for leaks |
| Latency report looks clean yet scheduled-to-start lag grows | Latency measured from actual send, ignoring prior delay | Report schedule lag and check for coordinated omission |

Each pattern only suggests an investigative direction. Confirm with corresponding data and avoid changing multiple factors simultaneously while diagnosing.

## 11. Acceptance Criteria for a Load Test Run

A run is valid for evaluating the SUT once the generator has proven sufficient capacity and telemetry is complete.

Pre-defined criteria should include:

- Achieved arrival rate falls within the allowed tolerance of offered load.
- Scheduled-to-start lag stays within defined limits.
- Requests dropped/skipped by the generator equal 0 or remain within an explainable threshold.
- Generator experiences no CPU, memory, network, socket, or worker saturation.
- All workers maintain heartbeats and complete the run window.
- SUT received rate is measured or reliably reconciled.
- Client-side and server-side latencies have distinct definitions.
- Sampling rates and metric collection remain consistent.
- Request mix, payloads, and data match the plan.
- Transaction outcomes are reconciled.
- No background events invalidate the run.

If the generator fails these criteria, mark the run invalid or inconclusive for measuring SUT capacity. The data may still help diagnose the generator, but should not be interpreted as a service limitation.

### 11.1. Quantitative Criteria Example

Suppose the target is 600 requests/second during the steady-state window. A team might define illustrative criteria:

| Metric | Example Criterion |
|---|---|
| Achieved start rate | At least 99% of offered rate during measurement window |
| Schedule lag p99 | Not exceeding 20 ms |
| Dropped before send | 0 |
| Generator CPU | Below calibrated operational threshold |
| Generator network | Not exceeding 70% of verified capacity |
| Worker availability | All workers active throughout measurement window |
| SUT received rate | Deviation explained and reconciled with ingress |
| Data reconciliation | No missing/duplicate records outside business criteria |

Thresholds are illustrative, not universal standards. Choose thresholds based on tools, environment, burst profiles, and required precision. In particular, do not apply one fixed CPU limit to every generator.

## 12. Generator Configuration and Report Template

The YAML template below helps document generator capacity and observations. Replace placeholders with actual values:

~~~yaml
load_test:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  scenario: "<workload-scenario>"
  model: "open | closed"
  duration: "<steady-state duration>"

workload:
  offered_rate_per_second: "<target>"
  concurrency_target: "<target>"
  request_mix: "<business-flow ratios>"
  request_bytes_profile: "<size distribution>"
  response_bytes_profile: "<size distribution>"
  connection_policy: "<keep-alive or connection-per-request>"
  tls: "<enabled and handshake policy>"
  think_time: "<if applicable>"

generators:
  - id: "generator-1"
    host: "<host-id>"
    worker_count: "<count>"
    cpu_limit: "<limit>"
    memory_limit: "<limit>"
    network_capacity: "<verified capacity>"
    target_rate_per_second: "<assigned rate>"

generator_observation:
  scheduled_requests: "<count>"
  started_requests: "<count>"
  sent_requests: "<count>"
  dropped_requests: "<count>"
  schedule_lag_p99: "<duration>"
  cpu_peak: "<value>"
  memory_peak: "<value>"
  network_tx_rx: "<bytes per second>"
  open_connections_peak: "<count>"
  file_descriptors_peak: "<count>"
  worker_heartbeat_gaps: "<count>"

sut_observation:
  received_requests: "<count>"
  completed_requests: "<count>"
  server_latency_p95_p99: "<values>"
  error_rate: "<value>"
  queue_depth_peak: "<value>"
  dependency_latency: "<summary>"

assessment:
  generator_capacity_valid: "pass | fail | inconclusive"
  offered_vs_achieved_deviation: "<value>"
  sut_result_valid: "pass | fail | inconclusive"
  limitations: ["<known evidence gaps>"]
~~~

Each generator needs its own record if workers differ in host, limits, or workload. Total rate must be computed from actual per-worker observations, not merely by summing target rates.

## 13. Common Mistakes

- **Looking only at SUT CPU:** misses a generator exhausting network or sockets. Collect metrics on both sides.
- **Trusting the target rate:** configuring 1,000 requests/second does not prove it was emitted. Compare scheduled, started, sent, received, and completed counts.
- **Looking only at client latency:** fails to show whether time was spent in the generator, network, or SUT. Correlate client metrics with server metrics and traces.
- **Using a closed workload for a fixed arrival rate:** request rate drops when the SUT slows down, potentially masking tail latency. Choose the model per the question and document coordinated omission.
- **Not measuring schedule lag:** latency measured from send time can look good even when requests waited long beforehand. Record scheduled-to-start delay.
- **Logging every response:** the generator wastes CPU, memory, and disk writing logs. Use aggregated metrics and selective detailed logging.
- **Ignoring response size:** receiving and parsing large responses on the client can be the bottleneck. Record byte rates and response-processing costs.
- **Creating too many short-lived connections:** exhausts sockets or ephemeral ports. Standardize keep-alive or design a dedicated connection-churn test.
- **Scaling generators without recording distribution:** one worker may carry most of the load. Monitor achieved rate and resources per worker.
- **Letting a central controller process every response:** the controller becomes a bottleneck. Aggregate on workers and send batches where appropriate.
- **Skipping data verification:** high throughput yet incorrect or duplicate transactions. Reconcile business outcomes.
- **Using a generator-invalid run to evaluate the SUT:** leads to false capacity conclusions. Mark invalid/inconclusive and rerun after calibration.

## 14. Pre-Acceptance Results Checklist

- [ ] Load target, request mix, payloads, and open/closed model are clearly documented.
- [ ] Offered load and scheduled, started, sent, received, completed stages are separated.
- [ ] Generator has sufficient CPU, memory, network, sockets, file descriptors, and worker capacity.
- [ ] Schedule lag and dropped requests are measured.
- [ ] TLS, DNS, keep-alive, compression, and response parsing are standardized.
- [ ] Client-side latency and server-side latency have separate definitions.
- [ ] Coordinated omission is accounted for appropriately according to the load model.
- [ ] Load generator did not become a bottleneck during calibration.
- [ ] Multiple generators are properly distributed and synchronized if used.
- [ ] Controller and telemetry pipeline do not constrain the experiment.
- [ ] Two-sided metrics share the same run ID and time window.
- [ ] Data and transactions are reconciled after the run.
- [ ] Valid/invalid/inconclusive criteria are pre-defined.
- [ ] Artifacts and configuration are sufficient to reproduce the run.

A load test result is only trustworthy when the generator delivers the planned workload and the SUT receives and processes that load under observable conditions. By measuring offered load, achieved load, schedule lag, generator resources, and two-sided latency; checking for coordinated omission; and calibrating and scaling workers in a controlled manner, the team can separate generator limits from service limits. This ensures conclusions regarding throughput, SLIs/SLOs, fault injection, and fault tolerance reflect the true behavior of the system under test.
