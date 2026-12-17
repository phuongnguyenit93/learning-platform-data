# Estimating In-Flight Requests from Throughput and Latency

## 1. Problem: How Many Concurrent Requests Does an HTTP Client Handle?

An Order Service calls Inventory Service over HTTP. A dashboard reports:

- On average, **120 Inventory calls per second**.
- Each call takes **250 milliseconds** from start to completion.
- The application uses connection pooling, timeouts, retries, and a circuit breaker to protect upstream.

Roughly how many Inventory calls are in progress at any given instant?

If the system is reasonably stable:

```text
Average requests in progress
    ≈ Throughput per second × Lifetime of one request

    ≈ 120 requests/second × 0.250 seconds
    ≈ 30 requests
```

The result **30 requests** does not mean exactly 30 at all times, does not mandate creating 30 TCP connections, and does not imply 30 OS threads. It is the **time-average count** of work items inside a defined measurement boundary, assuming the system is sufficiently stable.

This is a direct application of **Little's Law** in service and HTTP client performance analysis.

This lesson belongs to the **Performance** chapter of module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, focusing on designing reliable HTTP clients for service integration: URIs, headers, methods, responses, authentication, timeouts, retries, connection management; practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and abnormal network testing.

After this lesson, you will be able to:

1. Compute average concurrency from throughput and mean latency **within the same measurement boundary**.
2. Distinguish logical requests, HTTP attempts, in-flight items, pending queues, active connections, and threads.
3. Explain deviations caused by bursts, timeouts, retries, fan-out, and unstable systems.
4. Estimate initial pool/bulkhead needs without applying formulas mechanically.
5. Measure and reconcile estimates against active-request gauges, latency histograms, request counters, and pool metrics.
6. Design load experiments and diagnose slow or overloaded systems.

> **Scope:** The formulas below aid estimation and verification. They **do not** replace load tests, SLOs, provider limits, or real CPU/memory/network measurements. Java examples use Java 17+, Spring RestClient/WebClient, and Micrometer/Reactor Netty depending on the case; exact metric/config names depend on versions and instrumentation.

## 2. Four Concepts Before Plugging Into the Formula

| Symbol | Quantity | Unit | Example |
| --- | --- | --- | --- |
| `λ` (*lambda*) | Throughput: completions/unit time in steady state | requests/s | 120 req/s |
| `W` | Mean residence time: **average** time an item spends in the system | seconds/request | 0.25 s |
| `L` | **Time-average** number of items in that system | requests | 30 |
| `C` | Concurrency cap or configured resource slots | slots | 48 |

Little's Law:

\[
\boxed{L = \lambda W}
\]

Units cancel cleanly:

\[
\frac{\text{request}}{\text{second}} \times
\frac{\text{second}}{\text{request}}
= \text{request}
\]

**The word "average" is mandatory:**

- `λ` is measured over a representative observation window, not a random single-point spike.
- `W` is the **mean**, not median/p95/p99.
- `L` is the time-average count, not peak in-flight requests.
- The system must maintain steady long-term flow without unbounded queue growth.
- Inputs and outputs must refer to **the exact same set of work and the same boundary**.

### 2.1. Difference Between Offered Load and Achieved Throughput

Suppose a load generator sends 300 requests/s, yet the provider only completes 150 requests/s; the remaining 150 requests/s sit in queues, time out, or get rejected.

- **Offered arrival rate:** 300 requests/s.
- **Successful throughput:** Perhaps only 150 requests/s.
- **Completed attempt rate:** May exceed 150 if errors are included.
- **Admitted throughput:** Only requests that enter the measured boundary.

Never arbitrarily multiply 300 × the latency of the 150 successful requests and call it Little's Law. When queues grow continuously, the system is **not in equilibrium** and completion metrics miss stalled requests.

## 3. Choosing Boundaries: Where Is an "In-Flight Request"?

An outbound call involves more than just socket time:

```mermaid
flowchart LR
    A["Logical operation"] --> B["Bulkhead / queue"]
    B --> C["Token acquisition"]
    C --> D["Pool acquire"]
    D --> E["DNS / TCP / TLS"]
    E --> F["HTTP request + response"]
    F --> G["Decode / validate"]
    G --> H["Domain result"]
```

There are at least four valid ways to count, **provided each is clearly named**:

| Boundary | Starts Counting | Stops Counting | What Is Included |
| --- | --- | --- | --- |
| **Logical operation in-flight** | Caller starts a business action | Action completes/cancels | Queue, token, attempts, retry backoff, mapping |
| **HTTP attempts in-flight** | An attempt starts in HTTP layer | Attempt ends/errors/cancels | Attempt duration; includes pool wait depending on instrumentation |
| **Connection occupied** | Request/stream holds network resource | Resource is released | Socket/stream occupancy |
| **Pending-acquire requests** | Connection request waits | Slot granted or timeout/cancel | Waiting on connection pool |

A single logical operation may contain **multiple HTTP attempts** due to retries. One HTTP/2 connection can serve **multiple active streams**. A request waiting on the pool does not hold a socket at all. Therefore, before calculating `L`, answer: **L at which layer?**

### 3.1. Example: One Call with Multiple Measurement Scopes

```text
Call Inventory:
  50 ms waiting for token
  80 ms waiting for pool
  15 ms establishing connection (if new connection)
  200 ms server + transfer
  5 ms decode

Logical operation latency: 350 ms
HTTP attempt latency:      may be 295 ms or 215 ms,
                           depending on where the timer starts
Connection occupancy:      approx 215 ms
Pool wait:                 80 ms
```

At 100 logical calls/s:

- Average logical in-flight ≈ `100 × 0.350 = 35`.
- If each logical call makes one HTTP attempt and the attempt timer starts before the pool, attempt in-flight ≈ `100 × 0.295 = 29.5`.
- If measuring only 215 ms connection occupancy, average **request-stream occupancy** is roughly `100 × 0.215 = 21.5`.
- Average pending pool ≈ `100 × 0.080 = 8` if pool waiting occurs uniformly.

These numbers do not contradict each other: they measure **different segments of one journey**. Never use logical latency to directly deduce active TCP socket counts.

## 4. Why the Formula Holds: Time-Rectangle Intuition

Imagine each request as a horizontal bar spanning from start to completion:

```text
Time ---------->

Request A  [----------]
Request B     [-------------]
Request C          [--------]
Request D              [------------]

At each instant t: N(t) = number of bars covering position t.
```

The area under `N(t)` over observation interval `T` equals total request residence time **within that interval**:

\[
\bar L_T = \frac{1}{T}\int_0^T N(t)\,dt
\]

Over a sufficiently long observation with steady flow, completion count `n`, and total residence time `\sum_i W_i`, roughly:

\[
\bar L \approx \frac{n}{T}\,
              \frac{\sum_{i=1}^{n} W_i}{n}
       = \lambda\,\bar W
\]

Interpretation: if **100 requests per second** continually stay inside the measured boundary for **0.4 seconds**, there will be roughly **40 requests** inside on average at any instant. If latency doubles while throughput holds steady, average in-flight count also doubles.

### 4.1. Key Assumptions Often Misunderstood

Little's Law **does not require** Poisson arrivals, exponential service times, or FIFO ordering. It is a conservation law of work flow under stability and consistent measurement. Assumptions like Poisson/M/M/c are needed only when **predicting waiting times, queue length distributions, or tail probabilities** from extra parameters.

Over short windows, requests starting before or ending after the window create boundary errors. During rapid load shifts, `λ × W` from completed metrics diverges from live gauges; observe `N(t)` directly.

## 5. Manual Calculations with Consistent Units

### 5.1. Example 1: 120 RPS and Mean 250 ms

\[
\lambda = 120\ \mathrm{request/s}
\]

\[
W = 250\ \mathrm{ms} = 0.25\ \mathrm{s}
\]

\[
L = 120 \times 0.25 = 30\ \mathrm{requests}
\]

**Conclusion:** Roughly 30 HTTP attempts are in progress on average, **assuming** 120 RPS and 250 ms share the HTTP attempt boundary, flow is steady, and all outcomes in the population are counted.

### 5.2. Example 2: 75 RPS, Mean 800 ms

\[
L = 75 \times 0.8 = 60
\]

Longer latency yields higher concurrency despite lower RPS than Example 1.

### 5.3. Example 3: Inferring Throughput from Concurrency

A system averages 40 in-flight requests with mean 200 ms. In steady state:

\[
\lambda = \frac{L}{W} = \frac{40}{0.2}
= 200\ \mathrm{requests/s}
\]

This is inferred throughput for the **measured boundary**, not a guarantee the provider can handle 200 requests/s when load or p99 latency climbs.

### 5.4. Example 4: Converting Requests/Minute to RPS

The system receives 9,000 HTTP attempts/minute with mean 320 ms:

\[
\lambda = 9,000 / 60 = 150\ \mathrm{requests/s}
\]

\[
L = 150 \times 0.320 = 48
\]

Never multiply 9,000 × 0.320 to get 2,880 requests; that mixes units (requests/min × seconds).

### 5.5. Quick Reference Table

| Throughput (req/s) | Mean Latency | Estimated Mean In-Flight |
| ---: | ---: | ---: |
| 20 | 50 ms | 1 |
| 50 | 200 ms | 10 |
| 100 | 300 ms | 30 |
| 120 | 250 ms | 30 |
| 200 | 500 ms | 100 |
| 500 | 80 ms | 40 |
| 1,000 | 1.5 s | 1,500 |

Do not round up to an integer when **reporting the mean**: e.g., `L=17.6` is completely valid as a time average, even though instantaneous `N(t)` is always an integer. Only round up with headroom when sizing slot limits.

## 6. Mean Latency Differs from Median, p95, and p99

An especially common error:

```text
RPS = 100
p95 latency = 900 ms

100 × 0.9 = 90
```

**90 is not a Little's Law estimate for mean in-flight** because p95 **is not the mean**. The product `λ × p95` can serve as a sensitivity check to imagine tail duration, yet it gives neither p95 concurrency nor proof that the pool needs exactly 90 connections.

### 6.1. Heavy-Tail Example

Among 100 HTTP attempts:

- 95 requests take 100 ms.
- 5 requests take 2,000 ms.

Mean latency:

\[
W = \frac{95 \times 0.1 + 5 \times 2}{100}
  = \frac{19.5}{100}
  = 0.195\ \mathrm{s}
\]

At `100 attempts/s`:

\[
L = 100 \times 0.195 = 19.5
\]

Meanwhile median is near 100 ms; calculating with median yields only 10 in-flight, **underestimating average workload by nearly half**. Long tails can dominate total residence time.

### 6.2. Never Add Percentiles Mechanically

Total latency comprises pool wait, connect, server processing, transfer, and decode. `p95(pool wait) + p95(server)` generally **does not** equal `p95(total)` because percentiles may come from different requests and phases correlate. For means, **mean phase durations over the same population can be summed** (linearity of expectation), provided phases are measured consistently without double-counting.

### 6.3. Measure Mean Alongside Percentiles

| Metric | Used For |
| --- | --- |
| Mean latency | Little's Law and total resource occupancy |
| p50 latency | Typical experience |
| p95/p99 latency | Tail SLO, slow requests, variability |
| Active gauge | Real-time processing count at measurement instant |
| Max/p99 active requests | Observing bursts/capacity risks |
| Queue wait / pool pending | Detecting admission/pool bottlenecks |

Percentiles are vital for sizing and SLOs, yet must never replace the mean in Little's Law.

## 7. Sensitivity Test: What Happens When Latency Increases?

Hold throughput steady at 100 attempts/s:

| Mean Attempt Latency | Estimated Mean In-Flight |
| ---: | ---: |
| 100 ms | 10 |
| 200 ms | 20 |
| 400 ms | 40 |
| 800 ms | 80 |
| 1.6 s | 160 |

When upstream slows 4x, concurrency needed to hold the workload increases 4x **to maintain 100 attempts/s**. This explains why a service that is "just slow" rapidly escalates into pool saturation, pending-queue growth, and timeouts.

However, in concurrency-capped systems, throughput **drops** rather than staying flat. The next section examines queues, retries, bursts, and capacity bounds.

## 8. Stable Systems, Saturation, and Unbounded Queues

Little's Law describes a stable system; it does not imply a system can always accept whatever work callers send.

Suppose an integration adapter has a bulkhead capping **40 concurrent attempts**. Each attempt holds a slot for 200 ms on average, ignoring overhead for illustration:

\[
\text{Rough throughput upper-bound}
\approx \frac{40}{0.2} = 200\ \mathrm{attempts/s}
\]

At steady traffic of 120 attempts/s, the adapter has room. If traffic jumps to 300 attempts/s while service time stays 200 ms, **unconstrained demand** would be 60 active attempts per `L=λW`, yet the bulkhead allows only 40. In reality:

- Attempts wait for permits/queues.
- Attempts fail fast if the queue is bounded.
- Requests miss deadlines before being processed.
- Actual throughput falls short of offered load.
- Mean **end-to-end** latency climbs due to queue wait.

### 8.1. Why Can't 60 Requests Be "Forced" Into 40 Slots?

At any instant, at most 40 attempts are active. The excess is **pending** or rejected, not running in those 40 slots. Little's Law still applies if you **shift the boundary**:

```text
Boundary A: active attempts
  L_active ≈ throughput_processed × mean_active_service_time

Boundary B: whole adapter (queue + active)
  L_system ≈ throughput_processed × mean_total_residence_time

Boundary C: rejected requests
  Excluded from A if rejected before admission.
```

Keeping an unbounded queue when arrivals are 300/s and throughput is 200/s grows the backlog by roughly **100 requests every second** during the mismatch: there is no steady state, so a single fixed mean pair cannot predict concurrency.

### 8.2. Approximate Capacity Bound Is Not Guaranteed Throughput

\[
X \lesssim \frac{C}{S}
\]

With `C` as **parallel service slots** and `S` as **mean occupancy duration** under those conditions, `C/S` is a rough upper bound when slots stay 100% busy. It omits:

- Upstream quotas/rate limits.
- CPU/network bottlenecks.
- HTTP/2 streams per connection.
- Connection handshakes, auth refreshes, retries, and pool wait.
- Service time degrading under load, queueing, payload size, and lock contention.
- Fairness, timeouts, tail latency, and backpressure.

If a provider enforces a 100 RPS quota, a pool technically capable of 200 RPS will still hit 429s at 200 RPS; quota limits are independent of concurrency.

## 9. One Logical Request Can Generate Multiple HTTP Attempts

Suppose an application receives **100 logical operations/s**. Each operation calls Inventory once, yet 10% encounter transient failures and retry once. Ignoring multi-layer retries:

```text
100 logical calls/s
  + 10 retry attempts/s
  = 110 HTTP attempts/s
```

If mean attempt occupancy is 250 ms:

\[
L_\text{attempt} = 110 \times 0.25 = 27.5
\]

**Do not** calculate `100 × 0.25 = 25` when sizing pools for physical HTTP attempts. Conversely, mean **logical operation latency** may include 100–500 ms of retry backoff; plugging that into physical connection sizing counts time when no connection is held.

### 9.1. Retry Amplification Factor

Define:

\[
A = \frac{\text{HTTP attempts}}
         {\text{logical calls}}
\]

Then:

\[
\lambda_\text{attempt} \approx
\lambda_\text{logical} \times A
\]

With a single retry on fraction `p` of logical calls:

\[
A = 1+p
\]

With independent retry probability `p` per attempt and unlimited retries, a geometric model gives:

\[
E[\text{attempts}] = \frac{1}{1-p}
\]

**This is purely a hypothetical model**: real systems cap attempts, suffer correlated outages, and enforce deadlines, so amplification must be measured from live counters. Never treat retries as a way to raise successful throughput; retries amplify load precisely when upstream is failing.

### 9.2. Does Backoff Count as In-Flight?

Depends on the boundary:

- A logical call waiting in backoff **remains logically in-flight**.
- The previous HTTP attempt has ended: it no longer holds that attempt's slot.
- If a wrapper holds a bulkhead permit across retry/backoff, it **may** still occupy an application permit; instrument at the exact boundary.
- Cancellation/deadlines must cancel pending backoff and unstarted attempts.

```mermaid
sequenceDiagram
    participant Caller
    participant Adapter
    participant Provider
    Caller->>Adapter: Logical call starts
    Adapter->>Provider: Attempt 1
    Provider-->>Adapter: 503
    Note over Adapter: Backoff, no socket necessarily occupied
    Adapter->>Provider: Attempt 2
    Provider-->>Adapter: 200
    Adapter-->>Caller: Result
```

### 9.3. Multi-Layer Retries Multiply

If the HTTP client retries up to 3 attempts, the service mesh retries 2 attempts per attempt, and the caller retries twice, worst-case logical operations can trigger up to `3 × 2 × 2 = 12` backend attempts (depending on implementation). Designate **one primary retry owner**, enforce an overall attempt budget/cap, and guarantee clear idempotency; measure attempts right where network capacity is consumed.

## 10. Fan-Out: One Inbound Request Calls Multiple Downstream Providers

An Order request may call:

- Inventory to check stock.
- Billing for pricing, on a subset of requests.
- Shipping to estimate fees if the user selects delivery.

Never take inbound RPS and assume every provider sees the same RPS. Compute request rates per dependency.

Example for 80 order operations/s:

| Provider | Expected Calls / Order | Retry Amplification | Physical Attempts/s | Mean Attempt Occupancy |
| --- | ---: | ---: | ---: | ---: |
| Inventory | 1.00 | 1.10 | 88.00 | 200 ms |
| Billing | 0.35 | 1.03 | 28.84 | 650 ms |
| Shipping | 0.10 | 1.02 | 8.16 | 1,250 ms |

Estimates:

\[
L_\text{inventory} = 88 \times 0.2 = 17.6
\]
\[
L_\text{billing} = 28.84 \times 0.65 = 18.746
\]
\[
L_\text{shipping} = 8.16 \times 1.25 = 10.2
\]

Total average active attempts across all three downstream boundaries is roughly **46.546**. This is not active inbound HTTP requests, not thread count, and not maximum concurrency. If fan-out runs in parallel, total concurrency exceeds any single provider's concurrency; if sequential, inbound request duration stretches out.

### 10.1. General Per-Provider Formula

Let:

- `λ_\text{in}`: inbound operations/s.
- `f_i`: mean number of logical calls to provider `i` per inbound operation.
- `a_i`: mean attempts per logical call to provider `i`.
- `s_i`: mean physical attempt occupancy in seconds.

In steady state:

\[
\lambda_i \approx \lambda_\text{in} f_i a_i
\]
\[
L_i \approx \lambda_i s_i
\]

If each inbound request calls provider `i` multiple times per business rules, `f_i` can exceed 1. Early failures, retries, or caching shift actual fan-out; measure live call counts rather than relying solely on architecture diagrams.

### 10.2. Never Arbitrarily Sum Provider Latencies into Inbound Mean

For **sequential** calls, total latency roughly sums phase means plus overhead. For **parallel** calls, workflow latency tracks the maximum of the branches rather than their sum; conditional branches and circuit breakers complicate this further. Measure inbound response-time distributions directly.

## 11. Peak RPS and Bursts Differ from Long-Term Averages

Inventory example:

```text
5-minute average: 100 attempts/s
Mean attempt latency: 200 ms
5-min average L ≈ 20

During a 2-second flash sale: 400 attempts/s
Latency may climb to 600 ms
Demand if 400/s sustained at 600 ms mean ≈ 240
```

The figure 240 is a **what-if** for steady load at that rate/latency, not a guarantee peak concurrency actually reaches 240 during a 2-second burst. Over short windows, onset time, queueing, warm connections, and upstream throttling heavily influence peak counts.

### 11.1. Sliding Windows

Compare:

- 5–10 seconds: catch sharp bursts and admission/backpressure reactions.
- 1 minute: current operational trend.
- 5–15 minutes: baseline capacity smoothing short noise.
- Peak/percentile active gauges: real workload variability.

Choose window width according to traffic and mean latency. At 10 requests/minute, 1-second windows hold mostly zeros; at 10,000 requests/s, 5-minute windows mask brief bursts.

### 11.2. Why Cannot Capacity Equal Exact Mean?

If mean in-flight = 30 and concurrency cap = 30, even a tiny burst or a few slow requests force the 31st request to wait or fail. You need:

- Headroom grounded in observed peaks/variance.
- Rate/bulkhead limits aligned with provider quotas and app SLOs.
- Bounded pending queues instead of unbounded ones.
- Timeouts/deadlines so work never accumulates forever.
- Load tests to check tail latencies near saturation.

A multiplier like `1.5×` or `2×` is merely a **starting hypothesis**, not a universal rule. Systems with heavy tails, 429 quotas, or tight memory/CPU may need different tuning or load shedding instead of larger pools.

## 12. Mean In-Flight Differs from Connection Count and Thread Count

| Resource/Metric | Equals `L = λW`? | Reason |
| --- | --- | --- |
| Active logical operations | Estimable if `W` uses logical boundary | Includes queue/retry/backoff |
| Active HTTP attempts | Estimable if `W` uses attempt boundary | May include pool wait if timer starts early |
| Pending pool waiters | Calculable separately as `λ × mean pool wait` when stable | Do not hold connections yet |
| Open TCP connections | **Not directly** | Idle keep-alive, handshakes, HTTP/2 multiplexing |
| HTTP/2 active streams | Close to active network exchanges | Multiple streams share one connection |
| Java platform threads | **Not directly** | Blocking vs reactive/virtual threads |
| Buffered body memory | **Not directly** | Payloads/codec buffering vary per request |
| Provider quota RPS | **No** | Rate limits are an independent dimension |

### 12.1. Blocking RestClient

With synchronous `RestClient`, the caller thread typically blocks during the request, so **threads waiting on calls** may approximate logical in-flight calls within that boundary. Still, this depends on threading model and measurement point: threads may also block on app queues, token refreshes, caches, locks, or local processing.

With virtual threads, concurrent blocking tasks can far outnumber platform threads; CPU/network resources remain finite. Never scale pool sizes to match virtual thread counts just because virtual threads are cheap to create.

### 12.2. Reactive WebClient

`WebClient`/Reactor Netty does not dedicate a platform thread per HTTP request. One event-loop thread handles many I/O events; 500 active attempts do not require 500 event-loop threads.

Yet each request still consumes:

- State machine/subscription and metadata.
- A connection or HTTP/2 stream.
- Header/body buffers per flow control.
- Backpressure/queueing capacity and deadlines.

Reactive I/O avoids tying up a platform thread per waiting request; **it does not eliminate concurrency limits**.

### 12.3. HTTP/1.1 vs HTTP/2

In HTTP/1.1, concurrent in-flight HTTP exchanges typically need separate connections without pipelining; pooled idle connections persist even when `L=0`. In HTTP/2, many concurrent streams can share one TCP connection, capped by negotiated `SETTINGS_MAX_CONCURRENT_STREAMS`, client/transport behavior, and provider policies.

Therefore, choosing `maxConnections` requires knowing:

- Actual negotiated HTTP protocol.
- HTTP/2 streams/connection limits.
- Pool acquisition logic and max pending requests.
- Upstream limits/connections per IP.
- Payload streaming, cancellation, and connection reuse.

**Little's Law for attempts does not directly tell you how many TCP sockets to create.**

## 13. Gathering Input Telemetry: Counters, Timers, and Gauges

For proper estimation, collect **at least three signals**:

1. **Request/attempt count:** Total attempts completed in the window, including success/error/timeout per definition.
2. **Total duration or mean latency:** Residence time across the exact same attempt population.
3. **Active in-flight gauge:** Instantaneous active count to verify steady-state assumptions and deviations.

Add **pending acquires, busy/idle connections, rejected requests, and cancellation counts** to pinpoint where time is held.

### 13.1. Why Counting Only Successes Is Insufficient

Suppose in 1 minute:

- 6,000 attempts succeed, mean 100 ms.
- 600 attempts time out, taking 2 seconds each.

Measuring only successful calls:

\[
L_\text{success-only} =
\frac{6000}{60} \times 0.1 = 10
\]

Counting all completed attempts at the same boundary:

\[
\lambda = \frac{6600}{60} = 110\ \mathrm{attempts/s}
\]
\[
\bar W = \frac{6000 \times 0.1 + 600 \times 2}{6600}
= \frac{1800}{6600} \approx 0.2727\ \mathrm{s}
\]
\[
L \approx 110 \times 0.2727 = 30
\]

Measuring only successes estimates 10 in-flight instead of 30. Timed-out requests consume **two-thirds of total occupancy time**, even though they are only ~9% of completed attempts.

**Note:** Hung attempts that haven't timed out or finished yet do not appear in completed-request timers at all; active gauges and in-flight age metrics are vital when upstream hangs.

### 13.2. HTTP Client Instrumentation Must Share Start and End Points

An HTTP timer might:

- Start before connection pool acquisition.
- Start once a socket is leased.
- Stop at response headers.
- Stop after consuming the entire body.
- Exclude token refresh.

Read docs/test the instrumentation of your running client rather than guessing from metric names. If a timer stops at headers, using it to estimate **connection occupancy during body downloads** will be wrong. Long body streams hold connections long after headers arrive.

## 14. Writing an Estimator Function in Java

Example small utility taking completed attempt count, observation window, and mean latency:

```java
import java.time.Duration;

public record AttemptWindow(
        long completedAttempts,
        Duration window,
        Duration meanAttemptLatency) {

    public AttemptWindow {
        if (completedAttempts < 0 || window == null
                || window.isZero() || window.isNegative()
                || meanAttemptLatency == null
                || meanAttemptLatency.isNegative()) {
            throw new IllegalArgumentException(
                    "Invalid attempt metrics");
        }
    }

    private static double seconds(Duration d) {
        return d.getSeconds() + d.getNano() / 1_000_000_000.0;
    }

    public double attemptsPerSecond() {
        return completedAttempts / seconds(window);
    }

    public double estimatedMeanInFlight() {
        return attemptsPerSecond() * seconds(meanAttemptLatency);
    }
}
```

Usage:

```java
AttemptWindow data = new AttemptWindow(
        1_200,
        Duration.ofSeconds(10),
        Duration.ofMillis(250));

System.out.println(data.attemptsPerSecond());   // 120.0
System.out.println(data.estimatedMeanInFlight()); // 30.0
```

This is a **mean estimation** function; it does not auto-generate pool sizes or peak capacity. `meanAttemptLatency` must come from **the same population** of 1,200 attempts; never plug p95 into mean. In production, durations/windows may be floating-point seconds; validate finite values, window bounds, and counters per your metrics pipeline.

### 14.1. Compute Mean from Total Duration, Never Unweighted Average of Means

Suppose two worker replicas:

```text
Replica A: 1,000 attempts, mean 100 ms
Replica B:   100 attempts, mean 900 ms

Correct mean:
  (1000 × 0.1 + 100 × 0.9) / 1100
  = 190/1100 ≈ 172.7 ms

Wrong mean:
  (100 ms + 900 ms)/2 = 500 ms
```

To estimate cluster-wide, sum `attempts` and sum `duration` at the same boundary; never take a simple average of per-pod averages when traffic is uneven.

### 14.2. Version Using Count and Duration Sum

Given `count=N` and `totalDurationSeconds=D` over a `T`-second window:

\[
\lambda = N/T,\qquad W = D/N
\]

Hence:

\[
\boxed{L \approx D/T}
\]

That is total **processing seconds of completed attempts** per second of observation. This algebraic simplification of Little's Law is convenient when metrics already export timer count/sum. Under steady state and consistent boundaries, `rate(duration_sum)` estimates **mean concurrent attempts**; when backlogs build and completions drop, an active gauge prevents misinterpretation.

## 15. Verifying the Utility with JUnit

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class AttemptWindowTest {
    @Test
    void estimatesThirtyRequests() {
        AttemptWindow metrics = new AttemptWindow(
                1_200,
                Duration.ofSeconds(10),
                Duration.ofMillis(250));

        assertEquals(120.0,
                metrics.attemptsPerSecond(), 1e-9);
        assertEquals(30.0,
                metrics.estimatedMeanInFlight(), 1e-9);
    }

    @Test
    void zeroCompletedRequestsEstimateZero() {
        AttemptWindow metrics = new AttemptWindow(
                0,
                Duration.ofSeconds(10),
                Duration.ofMillis(0));

        assertEquals(0.0,
                metrics.estimatedMeanInFlight(), 1e-9);
    }

    @Test
    void rejectsInvalidWindow() {
        assertThrows(IllegalArgumentException.class,
                () -> new AttemptWindow(
                        10, Duration.ZERO,
                        Duration.ofMillis(100)));
    }
}
```

**Caution on the zero test:** zero completed attempts only makes the **completed-request-based estimator** equal zero. During an outage, 500 requests could still be stuck; the active gauge must expose them. That is why operations cannot rely on formulas alone.

### 15.1. Testing Unit Conversions

```text
120 req/s × 250 ms / 1000 = 30
  60 req/s ×   1 s        = 60
  30 req/s ×  80 ms / 1000 = 2.4
```

Test sub-millisecond means, very high RPS, zero throughput, negative/NaN metrics from ingestion bugs, and short windows. Do not cast `L` to `int` before displaying or comparing against gauges; round only when picking capacity slots.

## 16. Counting Active Attempts Directly in Java

Little's Law yields expected values; production should maintain a live **active attempts gauge** to catch spikes, stuck requests, and boundary mismatches.

### 16.1. Micrometer Gauge for Synchronous HTTP Attempts

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class InventoryAttemptTracker {
    private final AtomicInteger active = new AtomicInteger();

    public InventoryAttemptTracker(MeterRegistry registry) {
        Gauge.builder(
                "outbound.http.attempts.active",
                active,
                AtomicInteger::get)
            .description("HTTP attempts currently active")
            .tag("provider", "inventory")
            .register(registry);
    }

    public <T> T aroundAttempt(Supplier<T> work) {
        active.incrementAndGet();
        try {
            return work.get();
        } finally {
            active.decrementAndGet();
        }
    }
}
```

Usage around an HTTP attempt:

```java
public Stock findStock(String sku) {
    return inventoryTracker.aroundAttempt(
            () -> inventoryRestClient.get()
                    .uri("/v1/stocks/{sku}", sku)
                    .retrieve()
                    .body(Stock.class));
}
```

**Important:**

- This tracker spans from before building/sending the request through reading the body and mapping `Stock`: it may include pool wait/decode depending on exact code. Name the metric and document its boundary accurately; do not call it connection occupancy.
- If a retry wrapper sits outside `aroundAttempt`, the tracker counts each retry; if placed outside the entire retry loop, it counts logical operations. Choose the exact boundary deliberately.
- `finally` guarantees decrementing on success or exception. For APIs returning futures/publishers, **never** decrement immediately when returning the future because network I/O is still running.
- The gauge registry must hold a live reference to `active`; the tracker should be a singleton bean sharing the client's lifecycle.
- If an attempt method returns before the response body is consumed/released, the wrapper metric may drop before the network resource is freed; test body consumption.

### 16.2. Why Not Rely Solely on Timers?

Timers usually record duration **when an attempt finishes**. During an outage, many requests stuck in pools/tokens/network may not have emitted a single timer sample yet. The active gauge rises immediately as attempts start, exposing the backlog before completed timers react.

### 16.3. Counting by Provider and Operation

A service calling multiple providers should attach **bounded tags**:

```text
provider = inventory | billing | shipping
operation = get-stock | create-invoice | get-shipping-rate
phase = whole-adapter | http-attempt | pool-pending
```

Never put raw SKUs, orderIds, customerIds, or full URLs on gauges—metric cardinality will explode. Authorization/API keys/tokens must never appear in metric attributes.

## 17. Reactive WebClient: Increment on Subscribe, Decrement on Terminate/Cancel

Reactive `Mono` is lazy. Creating a pipeline sends no HTTP request; increment the gauge only upon subscription.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryReactiveAdapter {
    private final WebClient client;
    private final AtomicInteger activeAttempts;

    public InventoryReactiveAdapter(
            WebClient client, AtomicInteger activeAttempts) {
        this.client = client;
        this.activeAttempts = activeAttempts;
    }

    public Mono<Stock> findStock(String sku) {
        return Mono.defer(() -> client.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class))
            .doOnSubscribe(subscription ->
                    activeAttempts.incrementAndGet())
            .doFinally(signalType ->
                    activeAttempts.decrementAndGet());
    }
}
```

With this placement:

- Each subscription is counted when it starts.
- `doFinally` runs on completion, error, or cancellation.
- If `retryWhen` wraps the returned `Mono`, re-subscription creates a new attempt; the tracker accurately counts multiple attempts.
- To measure the whole logical operation (including retry backoff), place the tracker **outside** the retry publisher under a distinct metric name.
- If the client auto-retries/redirects at the transport layer **inside** one subscription, reactive-publisher instrumentation misses internal physical attempts; use transport-level attempt metrics or disable/track hidden retries.

### 17.1. Placement of `doFinally` Defines the Measurement Boundary

```java
import reactor.util.retry.Retry;
import java.time.Duration;

Mono<Stock> perAttempt =
        Mono.defer(() -> inventoryCall())
            .doOnSubscribe(s -> activeAttempts.incrementAndGet())
            .doFinally(s -> activeAttempts.decrementAndGet());

Mono<Stock> withRetry = perAttempt.retryWhen(
        Retry.fixedDelay(1, Duration.ofMillis(100)));
```

With the code above, the attempts gauge drops during backoff between retries. Wrapping a `doOnSubscribe/doFinally` pair **after** `retryWhen` measures the logical subscription including backoff and all retries.

### 17.2. Cancellation and Resource Cleanup

When a caller times out/cancels, `doFinally(CANCEL)` decrements the application-layer gauge, yet does not by itself prove sockets/response buffers were freed. Verify pool active/pending counts, DataBuffer release, and absence of lingering requests after cancellation.

### 17.3. Double Subscription

A cold publisher can be subscribed twice, firing two HTTP calls. The gauge increments independently per subscription; if business logic expects a single call, design appropriate lifecycle/caching. Never assume "one method invocation = one network request" in reactive code.

## 18. Micrometer and Prometheus: Computing from Duration Sum

Suppose the adapter exports a custom Timer named `outbound.http.attempt.duration` with tag `provider`, covering **all finished attempts** within a defined boundary. In Prometheus, this typically exports time series similar to:

```text
outbound_http_attempt_duration_seconds_count{provider="inventory"}
outbound_http_attempt_duration_seconds_sum{provider="inventory"}
```

Exact names depend on naming conventions, registries, instrumentation, and versions. Inspect your live metrics endpoint; the queries below illustrate usage when these two series exist.

### 18.1. Attempt Throughput per Second

```promql
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_count[5m])
)
```

### 18.2. Mean Duration in Seconds/Attempt

```promql
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_sum[5m])
)
/
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_count[5m])
)
```

Dashboards must handle division by zero cleanly when completions are zero (no data, never assume mean=0). All statuses/outcomes are covered if the Timer wraps every finished attempt.

### 18.3. Little's Law Estimate from a Single Rate

\[
\lambda \times W \equiv
\frac{\text{completed count}}{\text{second}}\times
\frac{\text{duration sum}}{\text{completed count}}
\]

Therefore:

```promql
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_sum[5m])
)
```

This value has units **request-seconds/second** (arithmetically, average number of attempts), suitable for reconciling against the active-request gauge provided:

1. The Timer covers the exact period an attempt is "considered active."
2. Attempt population, outcomes, and scope tags match.
3. Throughput/durations are reasonably steady within the window.
4. No large batch of unfinished attempts is missing from the sample.

### 18.4. Live Active Gauge for Reconciliation

With the gauge exported to Prometheus:

```promql
sum by (provider) (
  outbound_http_attempts_active
)
```

If predicted `L ≈ 30` while measured active consistently exceeds 150, check:

- Is the time window smoothing out a burst?
- Are hung/uncompleted requests missing from the timer?
- Does `duration_sum` cover body/pool wait identically to the gauge?
- Are all pods and outcomes summed?
- Are there duplicate request attempts/retries?
- Does the gauge decrement properly on errors/cancellations?

Meanwhile, if the active gauge is near zero while the pool holds many open sockets, most sockets are simply **idle pooled connections**, not a Little's Law bug.

### 18.5. Histograms Answer a Different Question

Latency histograms and `histogram_quantile(0.95, ...)` reveal tail response times; they do not directly report p95 concurrent requests. To find p95/max of an active gauge over time, sample active counts at sufficient scrape frequency or instrument a high-water mark/concurrency histogram; spikes shorter than the scrape interval can be missed.

## 19. Spring RestClient, JDK HttpClient, and Measurement Conditions

With `RestClient`:

```java
public InventoryResult readInventory(String sku) {
    return inventoryTracker.aroundAttempt(() ->
            inventoryRestClient.get()
                    .uri("/v1/items/{sku}", sku)
                    .retrieve()
                    .body(InventoryResult.class));
}
```

Timers/gauges around this call span from before build/retrieve until after body conversion, yet **do not** directly measure how long a physical TCP connection stayed busy. If an interceptor/token provider runs inside the call, its duration is included too.

### 19.1. Synchronous JDK HttpClient

```java
HttpResponse<String> response = tracker.aroundAttempt(
        () -> {
            try {
                return jdkHttpClient.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());
            } catch (java.io.IOException error) {
                throw new java.io.UncheckedIOException(error);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "HTTP request interrupted", error);
            }
        });
```

Note that `BodyHandlers.ofString()` can buffer the entire response body; production needs bounded body sizes and proper content handling. For streamed bodies, the HTTP exchange may still hold network resources after headers arrive; measure through body consumption/close to reflect occupancy.

### 19.2. JDK HttpClient sendAsync

For async, never write:

```java
// WRONG: finally runs before the request future completes.
active.incrementAndGet();
try {
    return httpClient.sendAsync(request, handler);
} finally {
    active.decrementAndGet();
}
```

Decrement when the future completes/cancels, aligning instrumentation with the actual exchange lifecycle. If timing stops at future completion while a body publisher still streams, the timer misses full-body residency. Also verify whether cancellation propagates to the exchange and cleans up sockets/buffers on your JDK version.

### 19.3. Separating Provider Latency from Application Latency

Surrounding a call may be:

- Client-side rate limiter/bulkhead waits.
- Token refresh, serialization, connection pool acquisition.
- DNS/TLS, socket I/O, server processing.
- Downloading/decoding the body, domain model mapping.

If dashboards show outbound latency = 900 ms while server access logs show only 200 ms, 700 ms may be spent in client-side queues/tokens/pools/networks. Measure by phase; never assume the provider spent 900 ms.

## 20. Separating Pool Wait Time from Attempt Execution Time

In practice, an application has both HTTP concurrency and queueing:

```text
HTTP adapter request
    |
    +-- waiting for bulkhead
    +-- waiting for token
    +-- waiting for connection pool
    +-- active network exchange
    +-- consuming response body
    +-- mapping result
```

To estimate individual phases:

\[
L_\text{phase} \approx
\lambda_\text{passes phase} \times
W_\text{mean phase}
\]

Note `λ_\text{passes phase}` can differ per phase if attempts get rejected/cancelled earlier. When measuring **mean phase duration across all attempts**, calls skipping the phase contribute 0 duration; overall throughput × overall mean phase duration still yields that phase's average active count.

### 20.1. Example: 150 Attempts/s

Suppose 150 steady HTTP attempts/s:

- 20% of attempts wait 200 ms for the pool; 80% do not wait.
- Mean pool wait **across all attempts** = `0.2 × 0.2 = 0.04 s`.
- Mean active network/body occupancy = 220 ms/attempt.

Estimates:

\[
L_\text{pool-pending} = 150 \times 0.04 = 6
\]
\[
L_\text{network-active} = 150 \times 0.22 = 33
\]

Within a boundary covering only pool wait + active network, mean requests in the system are roughly `6 + 33 = 39` if phases are sequential, not double-counted, and steady.

Do not confuse **6 pending** with **6 idle connections**. With a max 32-connection HTTP/1.1 pool, network concurrency ~33 indicates saturation; under HTTP/2, mapping active streams to TCP connections differs entirely.

### 20.2. Distinguishing Pending, Active, and Rejections

For pools, measure at minimum:

| Metric | Meaning |
| --- | --- |
| Connections allocated | Currently open (may include idle) |
| Connections active/leased | Currently in use, semantics per transport |
| Connections idle | Available for reuse |
| Pending acquire | Waiting for a connection/slot |
| Acquire duration | Time spent waiting to lease a connection |
| Pending-acquire timeouts | Failed to lease a slot in time |
| HTTP request attempts active | Attempts in progress per instrumentation |

Never expect `active attempts = active connections` under HTTP/2 or when attempt metrics include pool wait. Build dashboards showing phases side-by-side to locate bottlenecks.

### 20.3. Queueing Causes Non-Linear Latency Growth

As utilization nears capacity, slight variance in arrivals or service times pushes many requests into queues, spiking p95/p99. Little's Law reveals queues building up, yet **cannot precisely predict queue wait distributions from λ and mean latency alone**.

Predicting distributions requires appropriate queueing models plus interarrival/service-time distributions, server counts, scheduling, batching, and traffic burstiness. For production HTTP clients, empirical load testing is usually more reliable than forcing ill-fitting M/M/c assumptions.

## 21. From Mean In-Flight to Bulkhead and Connection Pool Sizing

A responsible sizing workflow:

1. Measure `λ_\text{attempt}` at meaningful peaks, not just daily averages.
2. Measure `W_\text{attempt}` or **mean network occupancy** at the exact boundary.
3. Compute `L_\text{mean} = λ W` as baseline demand.
4. Directly measure active-attempt and pending-queue histograms/time-series.
5. Account for HTTP/1.1 vs HTTP/2, provider quotas, and max streams/connections.
6. Choose initial bulkhead/pool limits with bounded queues, headroom, and deadlines.
7. Load-test and refine against SLOs, error rates, and resource usage.

### 21.1. Example: 200 RPS, Mean 180 ms

\[
L = 200 \times 0.18 = 36
\]

An initial trial value for the **HTTP attempt concurrency limit** might exceed 36, e.g., 48 or 64; yet this is **not a universal recommendation** and must be tested under peaks/bursts. If the provider caps at 160 RPS, raising the pool to 64 does not make 200 RPS valid; you need rate limiting, caching, batching, load shedding, or quota negotiation.

With HTTP/2 multiplexing, fewer than 48 TCP connections may suffice; if the pool also carries large streaming bodies or multiple origin hosts, size more carefully.

### 21.2. Never Use `Math.ceil(λW)` as `maxConnections`

The calculated figure is merely **time-average in-flight**. Setting a pool strictly equal to the mean risks:

- Pending-queue growth during bursts.
- Tail timeouts whenever a few calls run long.
- Head-of-line effects and fairness issues.
- Token/connection acquisition variability.

Connection pools also involve idle capacity/keep-alive policies, max idle, max lifetime, and server-advertised concurrency. Configure by protocol, workload, and empirical tests; never convert a mean calculation into a hard limit.

### 21.3. Bulkheads and Pools Do Not Replace Each Other

A **bulkhead** bounds how many logical calls/attempts may target a dependency. A **connection pool** manages network resources. Capping only the connection pool while letting thousands of callers wait indefinitely still exhausts app heap/threads/deadlines. Conversely, setting the bulkhead too low rejects calls before the pool is utilized.

Separate cleanly:

```text
Inbound admission/rate limit
  -> provider bulkhead
  -> bounded pending queue
  -> connection pool/HTTP2 streams
  -> upstream quota
```

Optimal limits at each tier must factor in caller SLAs and backpressure, not just mean concurrency.

## 22. Timeouts and Cancellation Alter In-Flight Request Counts

Suppose Inventory runs 120 attempts/s, the provider suddenly shifts from 250 ms mean to nearly 2 seconds, and almost every call times out:

```text
Before incident:
  L ≈ 120 × 0.25 = 30

After incident, if 120 attempts/s continue
and each attempt expires after ~2 s:
  L ≈ 120 × 2 = 240
```

This is a **hypothetical steady-state estimate once timeouts trigger**, not an instantaneous peak or certainty since rate limits/bulkheads may block admission. Still, it shows how long timeouts inflate resource occupancy.

### 22.1. Shorter Timeouts Do Not Mean Higher Success

Slashing timeout from 2 s to 200 ms drops measured in-flight from 240 to 24 at the same offered attempt rate, yet most requests may fail. Never optimize in-flight counts by aggressively chopping timeouts:

- Check success/error/cancellation rates.
- Check business SLOs and provider latency distributions.
- Check actual attempt counts from retries.
- Verify resources are released on timeout.

### 22.2. Enforce an Overall Operation Deadline

If each attempt has a 2 s timeout with 4 attempts and backoff, the logical operation can live over 8 s. A 3 s caller deadline must propagate down and shrink by remaining budget. Once expired, start no new attempts; propagate cancellation to the transport where supported.

### 22.3. Logical Gauge May Drop While Connections Still Leak

If a reactive publisher times out and `doFinally` decrements the logical active gauge, yet the body publisher/socket isn't cancelled/released, real network occupancy stays high. Cross-check gauges against pool active/idle counts, open connections, socket states, and memory buffers; test cleanup across partial bodies, remote resets, cancellations, and retries.

### 22.4. Timeouts Misrecorded in Duration Metrics

An HTTP client Timer may stop when a future times out even while the socket exchange keeps running, or transport-level attempts go uncounted. Then `rate(duration_sum)` underestimates **network occupancy**. During incidents, prioritize observed live resources and verify instrumentation semantics rather than forcing numbers to fit Little's Law.

## 23. How Much Memory Does Each Request Hold?

Concurrency does not merely consume connection slots; each request can retain:

- Metadata, URIs, headers, authentication state.
- Request/response body buffers.
- Deserialized DTO/object graphs.
- Retry/backoff/circuit-breaker state.
- Pending subscriptions, callbacks, or blocked stack frames.

Suppose each active request holds 128 KiB of buffers in a phase where `L = 60`:

\[
60 \times 128\ \mathrm{KiB} = 7,680\ \mathrm{KiB}
\approx 7.5\ \mathrm{MiB}
\]

This covers only hypothetical buffers, excluding object overhead, TLS, pools, Netty allocators, heap fragmentation, or GC. If an endpoint accidentally buffers **2 MiB**/request across **1,000 concurrent requests**, body buffers alone total roughly **2,000 MiB (≈ 1.95 GiB)**.

### 23.1. Streaming Does Not Mean Zero Memory

Streaming responses/backpressure can cap bytes held in memory at any instant, provided:

- Consumers process quickly or demand is bounded.
- Max in-memory size and max response bytes are capped.
- Backpressure works cleanly between network and downstream processing.
- Cancellation cleans up and full streams are never logged.

A response lasting many seconds also holds the HTTP stream/connection longer, raising average occupancy even with low heap usage.

### 23.2. When Raising Concurrency Hurts Performance

Higher concurrency can trigger:

- More context switching/blocking threads.
- GC pressure and allocation spikes.
- Connection churn or TLS handshake overhead.
- Upstream 429/503/rate-limiting.
- Head-of-line blocking and queue latency.
- Retry storms raising effective arrival rates.

Then `W` grows as `C` grows; you cannot assume a fixed 200 ms mean latency and project linear capacity forever.

## 24. Designing Load Tests to Verify Little's Law

Calculating from metrics is a starting point; run load tests to observe behavior as traffic climbs, upstream slows, and retries/cancellations fire.

### 24.1. Test Setup

An Inventory HTTP client test can be phased as:

| Phase | Offered Rate | Simulated Upstream Mean | What to Observe |
| --- | ---: | ---: | --- |
| Warm-up | 20 attempts/s | 150 ms | Pool, JIT, TLS/keep-alive stabilize |
| Baseline | 100 attempts/s | 200 ms | Predicted mean in-flight ≈ 20 |
| Valid peak | 200 attempts/s | 200 ms | Predicted ≈ 40 if steady |
| Slow dependency | 100 attempts/s | 800 ms | Predicted ≈ 80 if capacity suffices |
| Burst | 400 attempts/s for 3 s | Variable | Peak gauge/queue; do not blindly apply steady state |
| Failure | 100 attempts/s | Timeouts/503 | Retry amplification and resource cleanup |

All rates/latencies here are hypothetical test designs. Phases must run long enough to observe stability, ramp-up/ramp-down, and warm connections. For workloads involving TLS/proxies/DNS, configure mock server transports realistically when assessing resource capacity.

### 24.2. Open-Loop vs Closed-Loop Load Generation

**Open-loop** emits arrivals on a schedule largely independent of prior request completion, maintaining offered load until the generator hits limits. This exposes queueing/backpressure under traffic bursts.

**Closed-loop** runs `N` virtual users, each sending its next request after the previous completes (plus optional think time). When the server slows down, the generator drops its offered rate; thus fixed-user closed-loop tests can hide overloads that occur when real-world arrivals keep coming.

For closed-loop with think time `Z` and mean response time `R`, a fundamental steady-state relation is:

\[
X \approx \frac{N}{R+Z}
\]

This is the **interactive response-time law** for a fixed population; it does not replace arrival-rate measurements nor mean the client generates infinite work on its own.

### 24.3. Coordinated Omission

If a load generator measures only sent requests and pauses sending new ones whenever prior requests stall, histograms **miss the wait times real users would experience**. This phenomenon is called coordinated omission.

When benchmarking:

- Record **scheduled arrival time**, actual send time, response completion, and rejections.
- Report offered RPS, achieved RPS, and queueing inside the generator.
- Never export latency solely for successful completions.
- Ensure the load generator does not hit CPU/network bottlenecks before the system under test.

Never conclude a provider handles 300 RPS merely because 300 requests/s was configured in the test script; confirm actual offered/accepted/completed counts.

### 24.4. Metrics to Collect in Load Tests

```text
Arrival:
  scheduled_offered_rate
  actual_sent_attempts_rate
  rejected_before_client_rate

HTTP:
  completed_attempts_rate
  success_rate / error_rate / timeout_rate
  mean / p50 / p95 / p99 attempt latency
  logical operation mean / p95 / p99
  retry attempts per logical call

Resources:
  active_attempts gauge
  pending-acquire gauge + wait duration
  active/idle/allocated connections, HTTP/2 streams
  bulkhead permits, pending queue, rejects
  CPU, heap, GC, network bytes, TLS handshakes

Protection:
  deadline_exceeded count
  cancellation count
  provider 429/503
  open circuit breaker events
```

Reconcile `L_\text{estimated} = λ W` against the time-average active gauge during **each steady load phase**, not from a single screenshot taken right after traffic stops.

## 25. Geometric Verification via a Test Timeline

No network is needed to illustrate the nature of time-average counts. Suppose three requests fall completely inside `[0, 500 ms)`:

```text
Request A: [  0, 300) ms
Request B: [100, 400) ms
Request C: [200, 500) ms

Time t      Active N(t)
  0..100       1
100..200       2
200..300       3
300..400       2
400..500       1
```

Area:

\[
\int_0^{500\mathrm{ms}} N(t)dt
  = 100(1+2+3+2+1)
  = 900\ \mathrm{request\cdot ms}
\]

\[
\bar L = 900/500 = 1.8
\]

Counting completed requests:

\[
\lambda = 3/0.5 = 6\ \mathrm{requests/s}
\qquad W = 0.3\ \mathrm{s}
\]
\[
\lambda W = 6\times0.3=1.8
\]

In this finite example, every request starts and ends inside the window, so area equals total duration **exactly**. Over sliding production windows, requests start before or end after the window, requiring **window overlap** rather than using full durations to expect exact equality in short windows.

### 25.1. JUnit Verification of Both Calculations

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LittleLawTimelineTest {
    @Test
    void timeAverageMatchesThroughputTimesMean() {
        // [startMillis, endMillis), all inside [0, 500).
        long[][] intervals = {
            {0, 300}, {100, 400}, {200, 500}
        };

        long totalOccupiedMillis = 0;
        for (long[] interval : intervals) {
            totalOccupiedMillis +=
                    interval[1] - interval[0];
        }

        double observedTimeAverage =
                totalOccupiedMillis / 500.0;
        double throughput = 3 / 0.5;  // requests/s
        double meanResidence = 0.3;   // s

        assertEquals(1.8, observedTimeAverage, 1e-9);
        assertEquals(observedTimeAverage,
                throughput * meanResidence, 1e-9);
    }
}
```

### 25.2. Requests Crossing Window Boundaries

Suppose request D starts at -100 ms and finishes at +200 ms inside window `[0, 500)`. Total request duration is 300 ms, yet its contribution to the window area is only **200 ms**. Clip each interval:

\[
\text{overlap}_i =
\max(0,\min(end_i,T)-\max(start_i,0))
\]

This is one reason `rate(duration_sum)` of completed attempts over short intervals can diverge noticeably from the live active gauge; boundary-crossing requests are not yet fully reflected in completed-sample durations.

## 26. Reading Dashboards from Live Data

Inspect panels together:

```text
Panel 1: Offered logical calls/s
Panel 2: Completed HTTP attempts/s (by provider)
Panel 3: Attempt mean, p95, p99 latency
Panel 4: Estimated mean active attempts = rate(duration_sum)
Panel 5: Actual active attempts gauge
Panel 6: Pool active/idle/pending + acquire latency
Panel 7: Retries, timeouts, cancellation, 429/503
Panel 8: CPU/memory/GC/network
```

### 26.1. Signs of a Relatively Stable System

- Offered rate ≈ admitted/completed rate (accounting for rejects/response classes).
- Active gauge fluctuates around estimated mean.
- Pool pending stays low with no upward trend.
- p95/p99 and retries do not climb continuously.
- Latency/resource usage satisfies SLOs.

### 26.2. Signs of Impending Saturation

- Active gauge hugs the bulkhead limit or pool/stream limit.
- Pending acquires and queue waits climb.
- p95/p99 jump rapidly while throughput fails to follow offered rate.
- Timeouts/rejects/cancels climb and successful throughput flattens.
- Attempts per logical call rise due to retry amplification.

### 26.3. Signs of Faulty Instrumentation

- Estimate is very low while active gauge is high and requests fail to finish.
- Active gauge goes negative or climbs permanently after traffic stops: mismatched increments/decrements.
- `rate(duration_sum)` counts only 2xx while the gauge counts 4xx/5xx/timeouts.
- Timer stops at headers while the network body stream continues.
- One metric sums across pods while another reads a single replica.
- Metric label `route` uses raw URIs, exploding cardinality and breaking aggregation.

### 26.4. Alert on Multiple Signals, Not a Single `L` Value

A useful alert might combine:

- Provider-specific error/timeout rate exceeding acceptable bounds.
- Sustained high pending queue or active-to-limit ratio.
- p95 latency violating SLO.
- Completed throughput significantly trailing offered/admitted rate.
- Elevated retry amplification.

For example, active ≈ 90% of limit for 1 second may not merit a critical alert if the burst clears quickly. Sustaining that ratio for minutes with growing pending backlogs and breached p99 SLO is a clear signal.

## 27. Runbook: RPS Increases Yet Throughput Stalls

**Illustrative incident:** Normal Inventory dashboard:

```text
Inbound logical operations: 180/s
Inventory attempts: 180/s
Mean attempt latency: 180 ms
Estimated mean active: 32.4
HTTP attempt bulkhead: 64 slots
```

After a rollout, provider response time jumps near **1.2 seconds**. Suppose attempts continued admitting at 180/s; demand would become:

\[
L_\text{hypothetical} = 180 \times 1.2 = 216
\]

Yet the bulkhead holds only 64 slots, so **216 is not the actual active count**. If active service duration stays 1.2 seconds, ideal throughput upper bound is roughly:

\[
X_\text{slots} \lesssim 64/1.2 \approx 53.3\ \mathrm{attempts/s}
\]

The incident therefore creates pending queues, rejections, and rising deadline-exceeded errors instead of completing 180/s. If 25% of logical calls retry once, offered HTTP attempts might reach 225/s in a simple model; in practice, many retries are blocked by queues/deadlines. Never multiply `225/s × 1.2 s` to claim 270 active attempts exist when the limit is 64.

### 27.1. Investigation Order

1. **Verify units:** Is RPS logical calls, admitted HTTP attempts, or completed attempts? Is W mean or p95?
2. **Check boundaries:** Does the timer stop at headers, full body, or include pool wait/retries?
3. **Inspect active gauge:** Is it hitting the bulkhead limit? Are very old attempts stuck?
4. **Inspect pending queues:** Are bulkhead queues and pool pending growing or rejecting?
5. **Inspect retry amplification:** How much have attempts/operation risen? Are meshes/gateways retrying silently?
6. **Inspect upstream status:** 429, 503, latency distribution, and provider quota?
7. **Inspect client resources:** HTTP/1.1 vs HTTP/2, active streams/connections, TLS, heap, GC, event loops?
8. **Inspect caller deadlines:** Do timeouts cancel actual requests? Does backoff hold permits?
9. **Decompose latency:** Token refresh, pool acquire, connect/TLS, server, body, mapping.
10. **Mitigate per policy:** Bounded queues, load shedding, rate limiting, caching/async work, and fail-fast for noncritical dependencies.
11. **Avoid unfounded fixes:** Never raise pools indefinitely to "fix" slow upstreams or 429s.
12. **Measure after changes:** Achieved throughput, success rate, p95/p99, active/pending, memory, and retry attempts.

### 27.2. Opposite Mitigations for Opposite Causes

| Observation | Hypothesis | Mitigation to Evaluate |
| --- | --- | --- |
| High pool pending, stable provider latency, few sockets | Pool limit too low, poor connection reuse | Adjust pool/protocol, check leaks |
| Rising provider 429s, moderate active count | Rate quota exceeded | Rate limit, batch/cache, cut retries |
| Rising 503/timeouts and rising retry attempts | Retry storm | Cut attempts, jitter, breaker, deadlines |
| High event-loop CPU, rising tail latency | Blocking code on reactive event loops | Remove blocking, profile |
| Rising inbound app threads, low active HTTP | Waiting on token/lock/queue before HTTP | Split phases and fix bottleneck |
| High active gauge, near-zero completed throughput | Requests stuck / missing duration samples | Timeout/cancel, inspect resources, fix instrumentation |
| Low active yet many open pool sockets | Idle keep-alive/oversized pool | Check idle/max lifetime; do not treat as active overload |

## 28. Common Misconceptions

| False Statement | Correct Understanding |
| --- | --- |
| "100 RPS × p95 500 ms = p95 concurrency 50." | Little's Law requires mean W; multiplying by p95 does not give p95 concurrency. |
| "L=30 means always 30 running requests." | L is a time average; instantaneous count fluctuates. |
| "L=30 means exactly 30 TCP connections." | Idle pools, HTTP/2 streams, and pool waits make counts differ. |
| "L=30 means 30 event-loop threads." | Reactive I/O multiplexes many requests per thread. |
| "Every logical call has one HTTP request." | Retries, redirects, fan-out, and token calls add attempts. |
| "Backoff holds a connection." | It may hold a logical operation/permit, not necessarily a socket. |
| "Measuring only successful latencies is enough." | Failed/timed-out attempts can dominate total occupancy. |
| "0 completed RPS means zero in-flight." | Thousands of requests could be hung. |
| "Combine two pods' means by averaging both means." | Must weight by count or sum total durations. |
| "`rate(duration_sum)` always equals the live gauge." | Close only in steady state with matching boundaries/populations. |
| "Adding pool connections always raises throughput." | Upstream quota/CPU/network may be the bottleneck. |
| "Setting concurrency limit to `ceil(λW)` is optimal." | Mean ignores bursts, tails, and SLOs. |
| "HTTP/2 uses one connection so only one request runs." | One TCP connection carries multiple concurrent streams. |
| "Shorter timeouts are always more efficient." | Can spike failure rates and retry amplification. |
| "Reactive needs no concurrency/backpressure limits." | Nonblocking still uses memory, streams, and provider capacity. |
| "Open-loop and closed-loop tests yield identical results." | Closed-loop lowers offered load when the server slows, masking overload. |
| "Size capacity from means without load tests." | Mean is only a baseline; verify peaks, p99, and resource limits. |
| "One latency histogram tells socket occupancy." | Must separate body consumption, pooling, and connection/stream occupancy. |

## 29. Operations and Capacity Planning Checklist

1. **Name the boundary:** logical operations, HTTP attempts, pool pending, or network occupancy?
2. **Verify units:** RPS = requests/s, mean latency converted from ms to seconds?
3. **Match populations:** Do timer count/sum and gauge share provider, route, status outcomes, and pods?
4. **Mean vs p95:** Did you use mean W in `L=λW`?
5. **Steady state:** Do offered, admitted, and completed rates balance within the window?
6. **Include failures:** Are timeouts, cancellations, and errors counted in durations?
7. **Active gauge:** Are in-flight counts measured directly and decremented across success/error/cancel?
8. **Cross-window:** Do unfinished samples or window-crossing calls introduce bias?
9. **Retries:** Do you know actual attempts/logical call, including mesh/gateway retries?
10. **Fan-out:** Does each downstream have its own arrival/attempt rate?
11. **Bulkheads:** Are concurrency slots and bounded queues scoped per provider?
12. **Pools:** Are active/idle/allocated/pending metrics tracked?
13. **HTTP version:** Are HTTP/1.1 connections distinguished from HTTP/2 streams?
14. **Timeouts:** Are connect, response, pool acquire, and overall deadlines separated?
15. **Cleanup:** Do timeouts/cancellations free sockets/body buffers?
16. **Capacity:** Is headroom grounded in peaks/variance/provider quotas rather than mean alone?
17. **SLOs:** Do p95/p99, error rate, and throughput meet targets?
18. **Backpressure:** Are pending queues bounded with explicit reject/load-shedding behavior?
19. **Metrics:** Are labels bounded without raw URLs, request IDs, or secrets?
20. **Testing:** Do you test open-loop load, slow bodies, errors, bursts, retries, and cancellations?
21. **Memory:** Is `body buffering × in-flight count` bounded?
22. **Change management:** After changing timeouts/pools/retries, do you re-measure active/pending and latency?

## 30. Comprehensive Exercise: Traffic Surge and Slow Upstream

**Context:** An HTTP integration adapter uses Spring `WebClient` to call Inventory. Current metrics:

```text
Inbound logical operations:       160/s
Inventory calls per operation:      1
Normal retry rate:                  0%
Mean HTTP attempt latency:       175 ms
p95 HTTP attempt latency:        850 ms
Bulkhead max active attempts:       64
Bounded pending queue:              32
Client/protocol:                  HTTP/2
Overall caller deadline:          3 s
```

Later, provider latency increases to a 1.2 s mean and 12% of logical operations need one retry. Operations considers raising `maxConnections` from 8 to 64.

**Questions:**

1. What is normal mean Inventory in-flight attempts?
2. Can you multiply `160 × 0.850` and call it p95 in-flight?
3. When 12% of logical calls retry once while maintaining 160 logical calls/s, what is the expected attempt rate?
4. If mean attempt occupancy stays 175 ms, what is the estimated mean active attempts after retries?
5. If attempt mean climbs to 1.2 s, what is the unconstrained theoretical demand?
6. With a 64-attempt bulkhead and 1.2 s mean occupancy, what is the rough slot-capacity upper bound in attempts/s?
7. If offered attempts exceed processed attempts, where does the excess go?
8. Will increasing TCP connections from 8 to 64 necessarily improve HTTP/2 throughput?
9. If the active gauge stays at 64 continuously while `rate(duration_sum)` equals only 10, what must be investigated?
10. Why could cutting response timeout from 3 s to 100 ms lower dashboard in-flight counts while worsening business SLOs?
11. Name three signals to inspect before changing pool/bulkhead settings and three tests to run afterward.
12. If some requests are payment POSTs rather than Inventory GETs, how must the retry policy change?

### 30.1. Step-by-Step Solutions

**Question 1:** No retries, 160 HTTP attempts/s, 0.175 s mean:

\[
L_\text{baseline} = 160 \times 0.175 = 28
\]

Estimated **28 average active HTTP attempts** within the attempt timer's boundary.

**Question 2:** No. p95 is a latency percentile, not a mean; `160 × 0.850 = 136` is merely a what-if multiplication, **not p95 active requests**. Knowing peak/p95 concurrency requires time series/histograms of the active count.

**Question 3:** Retry amplification `A = 1 + 0.12 = 1.12` when 12% of logical calls issue one extra attempt:

\[
\lambda_\text{attempt} = 160 \times 1.12
= 179.2\ \mathrm{attempts/s}
\]

**Question 4:** Keeping the 175 ms mean occupancy assumption:

\[
L_\text{after retries} =
179.2 \times 0.175 = 31.36
\]

This is mean theoretical demand, not a required integer at each instant.

**Question 5:** If true latency rises to 1.2 s and all attempts are still admitted:

\[
L_\text{unconstrained} = 179.2 \times 1.2
= 215.04
\]

Roughly 215 active attempts would be needed to sustain that throughput **if the provider/network could actually serve it** and service time stayed constant under load.

**Question 6:** With `C = 64`:

\[
X_\text{bound} \lesssim 64/1.2
\approx 53.3\ \mathrm{attempts/s}
\]

This is a rough upper bound on attempt slots, not successful business throughput.

**Question 7:** Attempts wait in the 32 pending slots, get rejected by the bulkhead, expire past deadlines, or get cancelled by callers. Unbounded queues grow backlogs sharply; bounded queues raise rejections while protecting the system.

**Question 8:** Not necessarily. HTTP/2 multiplexes many streams on one connection; the bottleneck may be provider processing, max streams, quotas, bulkheads, memory, or queues. Adding connections can raise overhead/upstream pressure without improving SLOs.

**Question 9:** Check mismatched populations, stuck unfinished requests, timers stopping at headers, excluded statuses/errors, gauge decrement bugs, per-pod aggregation, and time windows. If active remains 64 continuously, inspect cancellation/network resources and per-attempt age.

**Question 10:** A 100 ms response timeout fails valid calls taking 175 ms or longer; lower in-flight comes from aborting requests early at the cost of surging failures/retries. The SLO measures end-to-end outcomes, not minimizing `L` at any cost.

**Question 11:** Before changing: active/pending gauges, success/error/timeout + p95/p99, provider 429/503/attempt throughput; also CPU/memory. After changing: baseline/burst load tests, slow-response/timeout tests, and cancellation/retry/connection cleanup tests.

**Question 12:** Payment POSTs require stable idempotency keys and contract/provider replay semantics, especially when timeouts leave outcomes unknown. Never apply GET's retry policy to POSTs merely because the provider returned 503.

### 30.2. Extension Exercise

Design a dashboard for three providers (Inventory/Billing/Shipping) given:

```text
Inventory: 160 attempts/s × 175 ms
Billing:    35 attempts/s × 900 ms
Shipping:   12 attempts/s × 1.4 s
```

Compute estimated mean concurrency per provider, compare against observed gauges, and explain why total in-flight HTTP attempts differ from total inbound requests. Suggested solution:

```text
Inventory: 160 × 0.175 = 28.0
Billing:    35 × 0.9   = 31.5
Shipping:   12 × 1.4   = 16.8
Total expected mean attempts across providers = 76.3
```

The total is the **sum of per-provider mean attempt occupancies** in a stable population; it does not describe peaks, dictate thread/connection counts, and may involve parallel fan-out.

## 31. Summary

An effective HTTP client must track **how fast work arrives** and **how long each item stays**. Fundamental formula:

\[
\boxed{\text{Mean in-flight} \; L
= \text{Throughput}\; \lambda
\times \text{Mean residence time}\; W}
\]

At `120 requests/s` with a `250 ms` mean on the same boundary, roughly **30 requests are in progress on average**. Yet applying the formula properly matters more than memorizing it:

- **Pick the right boundary:** logical operations, HTTP attempts, pending pools, and active network exchanges are distinct quantities.
- **Use means and matching units:** convert ms to s; never plug p95/p99 into `W` and claim p95 concurrency.
- **Verify steady state:** read offered arrivals, admitted/completed throughput, and backlogs together; bursts and overload require live active gauges.
- **Account for retries/fan-out:** one logical request can spawn multiple HTTP attempts across providers, raising network throughput and occupancy.
- **Do not confuse resource counts:** active HTTP attempts do not automatically equal TCP sockets, HTTP/2 streams, blocked threads, or heap buffers.
- **Measure rather than guess:** timer count/sum, `rate(duration_sum)`, active gauges, pool pending, failure/timeout/cancellation counts, and latency distributions validate assumptions together.
- **Protect the system:** bounded queues, bulkheads, overall deadlines, rate limits, idempotent retries, and cancellation cleanup matter far more than infinitely growing pools.
- **Test empirically:** open-loop/burst load tests measuring achieved throughput, p95/p99, and resource usage are essential before finalizing capacity.

In module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, Little's Law bridges **HTTP traffic**, **dependency latency**, and **in-progress work**. Use it to form hypotheses, confirm them with instrumentation, and size concurrency, pooling, and backpressure according to each provider's SLO and true capacity.
