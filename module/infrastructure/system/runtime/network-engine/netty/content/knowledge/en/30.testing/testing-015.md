# Setting Measurement Criteria and Limits for Load Testing

## Objective

Load testing answers a specific operational question: **what type of traffic can a Netty service handle, at what rate, for how long, and at what acceptable latency and error rate?** A result like "achieved 8,000 requests/second" is insufficient to conclude the system meets requirements. You must know whether that is offered load or successfully completed requests, what p95 and p99 latencies look like, how many concurrent connections existed, whether resources approached saturation, and whether the system sustained that service level over the entire run.

This lesson guides you in turning performance requirements into a workload model, metrics, acceptance thresholds, and safety abort limits for Netty-based clients and servers. Numbers in the examples merely illustrate how to write criteria; when applying them, substitute your system's real SLOs, deployment configuration, and traffic characteristics.

## 1. Distinguishing test targets and test limits

Test targets describe what the system must achieve. Test limits describe the maximum load permitted to be generated and the stop conditions that protect the environment.

Example:

- **Target:** stably process 4,000 requests/second for 30 minutes, with p99 at most 250 ms and error rate at most 0.1%.
- **Limit:** generate no more than 6,000 requests/second, 2,000 concurrent connections, or exceed the agreed bandwidth budget; abort if error rate exceeds 5% for one minute or memory approaches container limits.

These two criteria serve different purposes. A system may not have met its target yet, while the test still must stop because it hit a safety limit. Conversely, staying within safety limits does not mean the system met its SLO.

Before running, explicitly define:

1. **Scope:** server, client, or both; TCP or UDP; TLS enabled or not; which dependencies sit on the request path.
2. **Load units:** requests/second, messages/second, new connections/second, concurrent connections, or bytes/second.
3. **Pass criteria:** thresholds for throughput, latency, errors, and resources that must all be satisfied simultaneously.
4. **Stop conditions:** thresholds protecting the target system, test environment, and load generators.
5. **Duration:** startup, ramp-up, steady state, peak, and cool-down durations.

Do not collapse load units into a single number. A server might handle many small requests smoothly over persistent connections yet struggle when establishing many new connections or transmitting large messages.

## 2. Building a reproducible workload model

The workload model must reflect how real clients use the service. At minimum, describe:

| Factor | Question to answer |
|---|---|
| Send rate | How many requests or messages are issued per second? |
| Concurrency | How many requests are in flight and how many Channels are active? |
| Payload size | What are the average, p95, and maximum payload sizes in bytes? |
| Request mix | What is the ratio across message types, read/write operations, and processing paths? |
| Connection lifecycle | Are connections long-lived or churned constantly? How many reconnects occur? |
| Run duration | How long does load ramp up and stay steady? |
| Protocol | Which TCP, UDP, TLS, framing, and codecs are used? |

### Send rate and concurrent requests

By Little's Law, in steady state:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests inside the system.
- \(\lambda\) is the average request completion rate, in requests/second.
- \(W\) is the average time a request spends inside the system, in seconds.

For example, if the system completes 2,000 requests/second and average processing time is 0.05 seconds, the average number of requests being processed or queued is roughly 100. This relationship serves as a sanity check for the model, not a substitute for measuring real concurrency.

Distinguish **offered load** from **completed throughput**. When a server slows down, a closed-loop load generator may automatically throttle its own send rate because it waits for each response before sending the next request. That unintentionally lowers load right when the system starts overloading. To verify a fixed send rate, use a schedule independent of response time (open-loop) or a tool capable of controlling send rate and recording latency from the moment the request was scheduled.

If using a closed-loop model, record the concurrent client count and think time between requests. Never compare open-loop and closed-loop results directly without converting and explaining the difference.

### Load phases

A scenario typically includes these phases:

1. **Smoke:** send a small volume of requests to verify endpoints, test data, and telemetry paths work.
2. **Warm-up:** raise load gradually so JVM JIT, connection pools, allocators, and caches stabilize.
3. **Ramp-up:** increase load in defined steps, such as 25%, 50%, 75%, and 100% of target.
4. **Steady state:** hold target load long enough to measure throughput, latency, and resource trends.
5. **Peak or spike:** simulate peak traffic or a sudden surge if that behavior needs validation.
6. **Cool-down:** reduce load, let queues and connections drain, then verify resources return to normal baselines.

Test types also serve distinct objectives:

| Test type | Purpose |
|---|---|
| Load test | Verify SLOs at expected load |
| Stress test | Push load past expected levels to locate saturation and degradation behavior |
| Spike test | Verify reaction to sudden load jumps |
| Soak test | Uncover memory growth, resource leaks, or degradation over time |
| Capacity test | Determine the highest load that still meets all criteria |

## 3. Selecting metrics to measure

Metrics must be captured on both client and server sides. Measuring only the server misses network queuing or client-side delays; measuring only the client makes it hard to pinpoint which component caused latency.

### Throughput and load level

- **Offered rate:** requests scheduled or sent per second.
- **Completed throughput:** responses completed per second.
- **Successful throughput:** requests completed with expected results per second.
- **Active connections:** active `Channel` count over time.
- **Connection churn:** rates of connection opens, closes, and reconnects; track each event type separately.
- **Bytes in/out:** inbound and outbound byte rates per second.

Track successful, failed, and timed-out requests separately. Never report total calls as successful throughput. For UDP, also measure lost, duplicated, and out-of-order datagrams along with latency/jitter if the application cares about those properties.

### Latency

Capture latency histograms and report at least:

- p50: typical level for half of all requests.
- p95: level within which 95% of requests complete.
- p99: captures the latency tail, often critical in high-concurrency systems.
- p99.9: useful when strict requirements apply to rare slow outliers.

You may include min, max, and mean for reference, but never use the mean as the sole criterion. A small number of very slow requests can be hidden by a low average.

Define start and end measurement points clearly. For client-side latency, measure from the instant a request is scheduled to send until a valid response arrives. This captures waiting time caused by load-generator backlogs. Measuring only from actual socket write skips pre-send queuing.

### Error rate and response quality

Classify errors so root causes can be investigated:

- Client-side or server-side timeouts.
- Refused, reset, or unexpectedly closed connections.
- Decoding errors, framing mismatches, or protocol violations.
- Invalid response payloads or wrong business outcomes.
- Intentional rejections caused by load shedding or backpressure.
- Downstream dependency errors.

A common calculation:

\[
\text{Error rate} =
\frac{\text{Failed requests}}{\text{Total attempted requests}}
\times 100\%
\]

Align on how canceled, timed-out, and malformed responses are counted. Never exclude timeouts from total attempted requests simply because the client received no reply. If the system performs intentional load shedding, report shed rejections separately to distinguish controlled overload from unexpected errors.

### Server and load generator resources

Monitor at minimum:

- Process and container CPU; per-core utilization if available.
- Heap, direct memory, allocation rates, and memory trends.
- GC frequency and pause durations, especially long pauses.
- Thread counts, file descriptors/sockets, and connection counts.
- Network bandwidth, retransmissions, packet drops, and interface errors.
- Downstream dependency resources such as databases, brokers, or called services.
- CPU, network, and socket usage on load generators.

Load generators themselves can become bottlenecks. If a generator's CPU or NIC saturates, results no longer represent server capacity. You may need to distribute load across multiple generators and verify actual emitted traffic.

## 4. Adding Netty-specific metrics

Netty processes I/O via `EventLoop` and `Channel`. Consequently, aggregate CPU utilization can mask a single overloaded `EventLoop` while other `EventLoop` threads sit idle. When designing tests, observe these signals:

| Component | Metrics to watch | Signs requiring investigation |
|---|---|---|
| `EventLoop` | Per-thread CPU, task scheduling delay, queued task count if observable | One `EventLoop` stays busy, tasks queue up, or handler times climb |
| `Channel` | Active `Channel` count, open/close rates, connect and disconnect errors | Connections grow unexpectedly, constant reconnects, or abnormal closes |
| Outbound buffer | Non-writable transitions, pending write bytes, time spent non-writable | Write queue grows continuously or fails to drain after load drops |
| `ByteBuf` | Heap/direct memory, allocation rate, unbalanced retain/release counts, leak warnings | Direct memory fails to return to baseline or leak warnings appear |
| TLS | Handshake latency, handshakes/sec, CPU spent encrypting/decrypting | Handshakes or encryption become the bottleneck |
| Codec/handler | Time spent decoding, encoding, and handling per message group | One handler dominates processing time or stalls the `EventLoop` |

Some internal signals are not exposed by Netty as built-in metrics across every version or `EventLoop` implementation. Add instrumentation at executors, handlers, or task-submission points where needed. Never assume a queue-depth API exists on every implementation.

### EventLoops must never be blocked

Handlers running on an `EventLoop` must finish fast so the `EventLoop` keeps serving other Channels. During tests, observe:

- Delay from submitting a task to the `EventLoop` until execution starts.
- Handler execution duration.
- Pending task counts and queue growth trends.
- Load balance across `EventLoop` threads.

If a handler runs synchronous queries, waits on blocking I/O, or performs heavy CPU work, one `EventLoop` becomes monopolized. Latency across multiple Channels climbs even when overall host CPU is below capacity. Never rely solely on aggregate CPU to assume `EventLoop` threads are healthy.

### Backpressure and outbound buffers

Netty exposes Channel writability so applications detect outbound buffer pressure. Configure watermarks and monitor this state. On clients using `Bootstrap`, configure via `option`; on servers using `ServerBootstrap`, configure accepted connections via `childOption`:

~~~java
WriteBufferWaterMark watermark =
    new WriteBufferWaterMark(32 * 1024, 64 * 1024);

clientBootstrap.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    watermark
);

serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    watermark
);
~~~

The low/high values in the example are 32 KiB and 64 KiB; choose them based on message size, Channel count, and real memory budgets. When pending write bytes cross the high watermark, the Channel becomes non-writable; when they drop below the low watermark, it becomes writable again.

Applications need a policy when a Channel turns non-writable: pause accepting new work, bound application queues, throttle send rate, or reject requests per contract. Never accumulate `ByteBuf` instances unboundedly just because `writeAndFlush` was called. Measure writability transitions, non-writable duration, queue depth, and delayed or rejected requests.

~~~java
if (!channel.isWritable()) {
    // Apply bounded backpressure policy:
    // pause accepting new work, queue within budget,
    // or reject work per service contract.
    recordBackpressure();
    return;
}

channel.writeAndFlush(message);
~~~

This snippet illustrates where to check; real applications must process or reject messages per policy and release `ByteBuf` lifecycles properly. Never drop messages silently or skip `release()` just because a Channel is busy.

### ByteBuf and direct memory

Measure both heap and direct memory. An application with stable heap can still suffer direct memory pressure from `ByteBuf` allocations. Track usage over time and after load drops, while watching leak detector warnings.

You can enable strict leak detection during a dedicated diagnostic run to catch retain/release bugs. High detection levels add overhead, so document configurations clearly when comparing performance runs. Never compare throughput from a heavy-diagnostic run directly against a baseline benchmark.

### What role does EmbeddedChannel play?

`EmbeddedChannel` is useful for testing handlers, codecs, inbound/outbound handling, and error cases in isolation. It validates logic before bringing components into real network load tests. However, it does not replicate OS sockets, TCP congestion control, real TLS handshakes, NICs, packet loss, or concurrent network load. Therefore, `EmbeddedChannel` results are component-level evidence; they never replace end-to-end load measurements in a production-like environment.

## 5. Setting acceptance and abort thresholds

A solid criteria set has three layers:

- **Service thresholds:** throughput, latency, error rate, and response quality expected by users or callers.
- **Resource thresholds:** CPU, memory, network, `EventLoop`, and queue budgets the system may consume.
- **Safety thresholds:** maximum limits the test may apply before throttling down or aborting.

Thresholds must be evaluated within the same measurement window. For instance, if throughput passes while p99 breaches the SLO, the test still fails. Low CPU paired with steadily growing `EventLoop` task queues also signals instability.

### How to choose thresholds

1. Derive throughput, latency, and error-rate targets from SLOs or business requirements.
2. Derive CPU, heap, direct memory, connection, and bandwidth budgets from production deployment specs.
3. Use a baseline run to understand resource usage at low and normal load.
4. Ramp load carefully to find where latency, errors, or queues begin climbing rapidly.
5. Reserve headroom for traffic spikes, background jobs, unhealthy nodes, and test-vs-production gaps.
6. Document measurement windows, sustained durations, and repetition counts before declaring a pass.

Determine capacity as **the highest load where all criteria stay satisfied over the required sustained duration**. The point where throughput stops rising while p99 and error rate climb sharply marks the saturation zone.

If measured capacity is \(C\) and expected peak load is \(P\), expected capacity utilization is:

\[
\text{Capacity utilization} = \frac{P}{C} \times 100\%
\]

For example, if verified capacity is 5,000 requests/second and expected peak load is 3,500 requests/second, utilization is 70%. The remaining headroom buffers growth and variance. Organizations must pick headroom ratios matching service criticality; no single ratio fits every system.

### Example criteria set

Suppose a Netty TCP server handles short requests over persistent connections inside a fixed container profile. Illustrative criteria:

| Category | Steady-state pass criteria |
|---|---|
| Offered load | 4,000 requests/second for 30 minutes |
| Connections | 2,000 concurrent TCP connections |
| Successful throughput | At least 3,996 requests/second |
| Latency | p95 ≤ 120 ms; p99 ≤ 250 ms |
| Errors | Error rate ≤ 0.1%; zero unexplained protocol errors or bad responses |
| CPU | Average ≤ 75% of allocated CPU budget and no single `EventLoop` saturated continuously |
| Memory | Heap and direct memory remain within budget; no continuous upward trend |
| `EventLoop` | Task delay p99 ≤ 10 ms; task queues do not grow continuously |
| Backpressure | Outbound queues bounded without continuous growth; non-writable counts within expected range |
| Stability | After load drops, connections and resources gradually return to baseline |

CPU, task delay, and throughput numbers in the table illustrate how to format criteria. Validate them against real hardware, workloads, and SLOs. If a metric cannot be measured directly, document the observability gap and pick a verifiable proxy signal.

### Illustrative abort thresholds

| Condition | Action |
|---|---|
| Error rate exceeds 5% for 1 minute | Stop ramping, reduce to safe level, and investigate failures |
| p99 exceeds 1 second across 3 consecutive windows | Stop the current load phase to prevent prolonged overload |
| CPU stays above 95% of allocated budget | Shed load or stop per test plan |
| Heap/direct memory nears container limit or OOM risk | Abort immediately and preserve metrics |
| Outbound or app queues exceed budget | Stop ramping; inspect backpressure and rejection policies |
| Load generator saturates | Do not use results to claim server capacity; lower load or add generators |

Pre-define window lengths, consecutive window counts, and who triggers aborts. For OOM risks, data corruption, or shared-system impact, abort immediately without waiting for the full window.

## 6. Executing a load test workflow

### Step 1: Write hypothesis and criteria

Example: "At 4,000 requests/second across 2,000 open connections with the defined message mix, the server maintains p99 below 250 ms and error rate below 0.1% for 30 minutes."

This statement specifies load, concurrency, latency, errors, and duration. Omitting any element makes results hard to reproduce or act upon.

### Step 2: Prepare the environment

Record application version, Netty/JDK versions, `EventLoop` setup, vCPU count, memory limits, OS, socket options, TLS, codecs, and dependencies. Use test payloads matching real sizes and distributions; avoid a single tiny payload representing all traffic when production carries diverse message types.

Isolate the environment and cap connection counts, send rates, bandwidth, runtime, and written data. Never run load tests against shared or production systems without an agreed operational plan and safeguards.

### Step 3: Verify measurement tooling

Before ramping load, check clock sync between generators and servers, histograms, metric labels, logs, and dashboards. Confirm generators can produce more than target load without saturating themselves. Run a small smoke load to confirm sent requests, received responses, and error counts reconcile.

### Step 4: Run baseline and ramp up

Run at low load to capture baseline numbers. Then step up load through planned stages, allowing each step to stabilize before sampling metrics. If latency or queues spike, halt at that step and investigate before pushing higher.

Never change multiple parameters simultaneously between runs. If adjusting `EventLoop` count, watermarks, allocators, or pool sizes, document the change and rerun the exact same workload for a valid comparison.

### Step 5: Hold steady load and check for degradation over time

During steady state, record metrics across uniform windows, such as every minute. Compare start, middle, and end of the phase. If throughput holds steady while direct memory, GC pauses, p99, or queue depths creep upward, the system is degrading even if the overall run averages look acceptable.

For soak tests, choose a duration long enough to observe connection lifecycles, caches, allocators, and background tasks. Record resource recovery after cool-down as well.

### Step 6: Repeat and compare

Repeat the scenario to assess stability. If runs diverge significantly, check noise from servers, generators, dependencies, background jobs, and environment config. Never cherry-pick the single best run to report.

### Step 7: Conclude per criterion

Mark each criterion as passed, failed, or unmeasured. Attach time windows, configs, charts, and representative errors. Conclusions must clearly state proven load levels, untested boundaries, and applicable environment conditions.

## 7. Example scenario spec and interpreting results

A scenario specification can be stored like this. This is a documentation template, not a config automatically parsed by Netty:

~~~yaml
scenario: netty-tcp-steady
protocol: tcp
tls: true

workload:
  offered_rate_per_second: 4000
  concurrent_connections: 2000
  payload_bytes:
    typical: 512
    p95: 2048
    maximum: 8192
  warmup: 5m
  steady_duration: 30m
  ramp_steps:
    - 25%
    - 50%
    - 75%
    - 100%

acceptance:
  successful_throughput_per_second: ">= 3996"
  latency_p95_ms: "<= 120"
  latency_p99_ms: "<= 250"
  error_rate_percent: "<= 0.1"
  cpu_percent_of_allocated: "<= 75"
  event_loop_task_delay_p99_ms: "<= 10"
  memory_trend: "stable"

abort:
  error_rate_percent: "> 5 for 1m"
  latency_p99_ms: "> 1000 for 3 consecutive windows"
  cpu_percent_of_allocated: "> 95 sustained"
  memory: "approaching container limit"
  outbound_queue: "exceeds configured budget"
~~~

Suppose results show offered rate hit 4,000 requests/second, successful throughput reached only 3,900 requests/second, p99 was 480 ms, and non-writable transitions climbed steadily. Even with average CPU at 60%, the scenario fails. Investigate write paths, peer consumption speed, outbound queues, and backpressure policies. Low average CPU does not prove server headroom if the bottleneck lies in the network, a dependency, or a single `EventLoop`.

If throughput hits 4,000 requests/second and p99 stays under 250 ms while direct memory climbs steadily over 30 minutes, results still cannot confirm long-term stability. Extend soak testing, inspect `ByteBuf` lifecycles, and check whether memory returns to baseline after cool-down.

## 8. Common mistakes

- **Reporting only requests/second:** hides whether requests succeeded, responses were accurate, or latency met SLOs.
- **Measuring only averages:** masks tail latency and slow outlier cohorts.
- **Omitting offered load:** makes it impossible to tell whether the server lagged or the generator failed to send enough traffic.
- **Using tiny payloads or a single request type:** misses real codec costs, `ByteBuf` allocations, and diverse code paths.
- **Ignoring new connections and TLS handshakes:** overestimates capacity of a server that only performs well on warm, long-lived connections.
- **Looking only at aggregate CPU:** misses individual stalled `EventLoop` threads, congested write queues, or saturated dependencies.
- **Skipping direct memory metrics:** misses `ByteBuf` pressure even when heap looks steady.
- **Leaving queues unbounded:** throughput can look fine temporarily while latency and memory climb until collapse.
- **Using `EmbeddedChannel` to claim network load capacity:** handler tests do not model real sockets or network infrastructure.
- **Failing to record environment and configs:** renders results impossible to compare or reproduce.

## 9. Result report template

Each test run should capture:

| Field | Details to record |
|---|---|
| Scenario ID & timestamp | Scenario name, date/time, application version |
| Environment | CPU, memory, JDK, Netty, OS, container config |
| Workload | Protocol, TLS, payloads, request mix, offered rate, concurrency |
| Timeline | Warm-up, ramp-up, steady state, soak/peak, and cool-down |
| Load results | Offered rate, completed throughput, successful throughput |
| Latency & errors | p50, p95, p99, p99.9, error rate, and error breakdown |
| Netty | `EventLoop`, `Channel`, outbound buffer, backpressure, `ByteBuf`/direct memory |
| Resources | CPU, heap, direct memory, GC, network, and dependencies |
| Conclusion | Pass/fail/unmeasured per criterion; highest proven load |
| Next actions | Causes to investigate, tuning changes to try, and retests needed |

A useful conclusion reads like: "At 4,000 requests/second across 2,000 TLS TCP connections, the server maintained p99 at 230 ms and a 0.05% error rate for 30 minutes. Service criteria passed; however, outbound queues grew at the 4,500 requests/second step, leaving headroom above 12.5% unverified. Run applies to 4 vCPU / 8 GiB configuration and the documented workload."

## 10. Pre-run self-check

Before starting, confirm:

1. Are offered load and successful throughput measured separately?
2. Are p95/p99, error rates, and calculation formulas defined?
3. Do payloads, request mixes, connection counts, and connection lifecycles mirror production?
4. Do load generators have sufficient capacity and monitored resources?
5. Are `EventLoop`, Channel writability, outbound queues, and direct memory instrumented?
6. Do pass and abort thresholds include concrete values, time windows, and actions?
7. Can the run be reproduced from the saved config, version, and report?

When these answers are clear, the test produces credible evidence to size capacity, plan headroom, and prioritize optimizations for Netty applications.
