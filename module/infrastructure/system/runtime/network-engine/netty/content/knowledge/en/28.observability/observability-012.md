# Alerting on Saturation and User Impact in Netty Systems

## 1. Context and Learning Objectives

In a Netty application, high CPU does not always mean users are experiencing errors; conversely, a service can respond painfully slowly even when average CPU looks modest. A blocked `EventLoop`, an accumulating `ChannelOutboundBuffer`, or stalled HTTP/2 streams can inflate tail latency and drop connections long before host-wide CPU alarms fire.

The **Observability** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module focuses on observing asynchronous clients and servers built with `EventLoop`, `Channel`, pipeline handlers, codecs, TCP/UDP, `ByteBuf`, backpressure, TLS, and `EmbeddedChannel` testing. This lesson teaches how to design alerts linking **resource saturation** signals to **real user impact**, helping on-call teams catch problems early, know when to intervene, and pick the right remediation.

After this lesson, you will be able to:

- Explain the difference between resource utilization, saturation, queueing, and user-facing symptoms.
- Select key Netty signals: `EventLoop` lag, `Channel` writability, queues, direct memory, connections, protocol errors, and response latency.
- Design SLIs/SLOs and alerts accounting for traffic volume, latency, error ratios, impact segmentation, and **error budgets**.
- Separate urgent paging alerts from planned capacity warnings.
- Write illustrative PromQL queries, build dashboards, and follow a triage runbook under load.
- Avoid noisy alerts, missed outages, or metrics that mask overload.

## 2. Two Signal Layers: Resources and User Experience

**Saturation** occurs when a component approaches or exceeds sustainable capacity, forcing work to wait, reject, or consume memory in queues. **User impact** is what clients actually observe: failed requests, high latency, failed handshakes, unacknowledged messages, or dropped sessions.

Consider a request's path through Netty:

```mermaid
flowchart LR
    A["Client"] --> B["LB / TLS"]
    B --> C["Channel + EventLoop"]
    C --> D["Decoder / Handler"]
    D --> E["Business / Downstream"]
    E --> F["Outbound Buffer"]
    F --> G["Network / Client"]
    C -. "lag, pending tasks" .-> H["Saturation signals"]
    E -. "queues, timeouts" .-> H
    F -. "writability, pending bytes" .-> H
    G -. "success, latency, disconnects" .-> I["Impact signals"]
```

A simple mapping:

| Internal Symptom | Potential External Impact | Interpretation Notes |
| --- | --- | --- |
| Rising `EventLoop` scheduling delay | Slow HTTP/WebSocket responses, delayed heartbeats | Can also stem from GC pauses, CPU scheduling, or thread blocking |
| Rising fraction of non-writable channels | Delayed responses/messages, slow client consumption | May be slow clients or network congestion rather than server CPU shortage |
| Steadily growing work queues | Higher latency, timeouts, or rejections | Know which queue is growing and whether it is bounded |
| Rising direct memory and unreleased `ByteBuf`s | OOM, dropped connections, degraded throughput | Distinguish traffic growth, queued backlog, and actual leaks |
| Rising connection accept/handshake failures | New users cannot connect | Can be TLS, network, OS limits, or traffic attacks |
| Slow downstream | Higher response times even with idle `EventLoop`s | Inspect dependency latency and executor offloading |

Never infer causality merely because two charts climb together. Good alerts pair **user-impact signals** with **diagnostic saturation signals**, while still catching outages that surface in only one layer.

## 3. Defining Netty-Specific Saturation Metrics

### 3.1. `EventLoop` Lag and Task Processing Duration

A Netty `EventLoop` normally serves many `Channel`s and executes callbacks in an event-driven loop. If one handler makes a blocking call (e.g., synchronous JDBC, synchronous HTTP client, `Thread.sleep`) or runs long CPU work, every other channel on that `EventLoop` must wait.

Separate two distinct signals:

- **Scheduling delay / event-loop lag:** how late an observed task actually runs compared to its scheduled deadline. This directly signals when the `EventLoop` is falling behind.
- **Callback/handler execution time:** how long callbacks hold the `EventLoop`. Use tracing or per-handler timing to pinpoint culprits without expensive per-event logging.

Track p95/p99, recent max over a sensible window, and lagged loops alongside GC pauses, CPU throttling, connection counts, and traffic. A single stalled `EventLoop` in a multi-loop pool gets hidden if you look only at service-wide averages.

### 3.2. `Channel.isWritable()` and Outbound Backpressure

Netty uses **write-buffer watermarks** to reflect outbound buffer capacity. When pending outbound bytes exceed the *high watermark*, `Channel.isWritable()` can flip to `false`; once drained below the *low watermark*, it can flip back to `true`. Beyond buffer limits, writability also depends on custom writability flags; always verify semantics for your API/version.

Track:

- **Count and percentage of active channels currently non-writable**, broken down by instance, listener, or protocol.
- **Duration spent non-writable** and state transition counts, rather than transition counts alone.
- **Pending write bytes** and their trend over time, provided collection is accurate and low-cost.
- **Rejected/throttled data volume**, producer rates, and flush completion rates.

Note: `Channel.isWritable()` **does not mean the socket delivered all data to the client application**. Write future success normally indicates transport-level write progress; if business guarantees require delivery confirmation, implement application-layer ACKs.

### 3.3. Memory, CPU, Queues, and Connection Capacity

| Component | Suggested Metrics or Measurements | Why It Matters |
| --- | --- | --- |
| CPU | Process CPU, per-thread CPU where possible, container CPU throttling | Diagnoses heavy compute and resource caps |
| Heap/GC | Heap used, GC pause duration, allocation rate | Separates GC pauses from slow callbacks |
| Direct/native memory | Direct memory, allocator pools, allocation failures or `OutOfDirectMemoryError` | `ByteBuf` and native transports consume off-heap memory |
| Queues | Executor pending tasks, queue wait, rejected tasks; business queue depth | Growing queues signal mismatch between arrival and completion rates |
| Connections | Active/new/closed channels, accept rate, connection refusals | Catches connection limits, traffic spikes, and client reconnect storms |
| TLS | Handshake latency, failure ratio by broad category | Detects inability to establish secure sessions |
| Network | Inbound/outbound bytes, retransmissions/drops from reliable sources | Separates network congestion from app logic stalls |

Choose metrics supported by your runtime setup; not every `EventLoop` or transport exposes `pendingTasks` via a common API. Before probing internal structures, weigh performance cost and cross-version stability.

### 3.4. When Do Queues Signal Saturation?

When work arrives at average rate \(\lambda\) faster than completion rate \(\mu\) for long enough, queues grow. Intuitively:

\[
\Delta Q \approx (\lambda - \mu)\,\Delta t \quad \text{when } \lambda > \mu
\]

In relatively steady systems, Little's Law \(L=\lambda W\) relates average in-flight requests \(L\) to throughput \(\lambda\) and average time in system \(W\). That explains why rising wait times increase concurrent in-flight requests even without higher throughput. Formulas never replace direct measurement, especially under drops, timeouts, retries, or bursty traffic.

**Rule:** alert on **queue growth rate, wait time, and impact**, not an arbitrary raw queue length alone.

## 4. Measuring Impact from the User's Perspective

Internal metrics matter only when tied to user experience. For each critical endpoint, protocol, or business flow, define **unit of work**, **success**, **failure**, and **latency**.

| Service Type | Unit of Work | Success / Failure | Latency to Measure |
| --- | --- | --- | --- |
| HTTP/1.1, HTTP/2 | Request | Contract-valid response; 5xx/timeouts usually server errors | From request receipt to response completion per defined boundary |
| Custom TCP | Message or RPC with request ID | Valid result/ACK, timeout, invalid frame | From message receipt to business confirmation |
| WebSocket | Business message or session | Late ACK, send failure, abnormal disconnect | End-to-end message delivery/ACK or handshake |
| UDP | Datagrams and app transactions | Lost response, timeout, or invalid result | Request-response when protocol supports confirmation |
| TLS | Connection/handshake | Handshake success vs. categorized errors | Handshake duration |

**Do not treat open socket count as healthy served users.** Connected WebSockets with stalled message queues cause severe user outages. Conversely, high HTTP 4xx rates from invalid client input may be legitimate behavior and should not automatically count as server errors.

Essential impact signals:

1. **Availability / success ratio:** successful units divided by total eligible units over a time window.
2. **Latency SLI:** fraction of requests finishing within a threshold, or p95/p99 tail quantiles; state exact calculation rules.
3. **Error/timeout/disconnect ratio:** reflects failures felt by clients; classify errors by service responsibility.
4. **Synthetic checks and external probes:** catch cases where zero traffic reaches the app due to DNS, load balancer, routing, or ingress failures.
5. **Impact segmentation:** critical endpoints, regions, client versions, protocols, and safe aggregate tenant tiers.

### 4.1. Tail Latency and Per-Endpoint Segmentation

If p50 holds steady while p99 climbs from 100 ms to 1.5 seconds, a subset of requests is slow yet real users are hurt. Never sum or average per-instance p99 values to report a system-wide p99. With histograms, sum bucket counts across instances before estimating quantiles. Ensure buckets have sufficient resolution near SLO boundaries.

Evaluate by *route template* like `/orders/{id}` rather than raw URLs with entity IDs; aggregating an entire service lets one high-volume healthy endpoint mask failures on a low-volume critical endpoint.

## 5. Building SLIs, SLOs, and Error Budgets

An **SLI** (*Service Level Indicator*) measures service quality; an **SLO** (*Service Level Objective*) sets the target for that SLI over a window. **Error budget** is the allowed volume or share of non-compliant work before breaching the SLO.

Suppose an HTTP gateway has an availability SLO:

> Over a rolling 30-day window, at least **99.9%** of valid requests must complete successfully per service definition.

With 1,000,000 requests in the window assuming equal weight:

- Error budget = \(1-0{,}999=0{,}001\) = **0.1%**.
- Allowed failed requests = \(1.000.000\times0{,}001=1.000\).
- 3,000 failed requests consumes 300% of the budget, breaching the objective.

Define **burn rate** from observed failures:

\[
\text{burn rate} =
\frac{\text{observed error ratio}}{1-\text{target SLO}}
\]

At a 99.9% SLO, a **1%** error ratio is a **10×** burn rate since \(0{,}01/0{,}001=10\). A **1.44%** error ratio equals **14.4×**. Under steady traffic, burning at 14.4× for one hour consumes roughly \(14{,}4\times1/720=2\%\) of a 30-day error budget (720 hours). This illustration assumes steady traffic over time; with uneven traffic, actual failed request counts govern budget consumption.

Pair with a latency SLO: **99% of requests finish within 250 ms**. If the histogram includes a 250 ms bucket, requests in that bucket divided by total eligible requests form a clean SLI. Keep latency and availability SLIs separate, since a fast error is still a bad user experience.

### 5.1. Decisions Required Before Setting Thresholds

- **Denominator:** gateway requests, eligible requests, or business transactions? Exclude health checks, internal traffic, or client cancellations?
- **Errors:** 5xx, timeouts, overload rejections, handshake failures, or bad responses? How is client vs. server fault assigned?
- **Window:** rolling 30 days, calendar month, or release window?
- **User boundary:** end users, gateway, upstream, or internal service? Do synthetic probes cover failures before the gateway?
- **Scope:** service, critical routes, tenant tiers, regions, or protocols? Ensure small high-value segments are not drowned out.

Two "error rate" charts cannot be compared if their denominators and error rules differ.

## 6. Choosing Alert Types and Response Urgency

Good alerts answer: **who is impacted, how severely, whether immediate action is needed, and what the responder should do?**

### 6.1. Separating Impact Pages from Saturation Warnings

| Type | Primary Signals | Action |
| --- | --- | --- |
| **Page / wake on-call** | Fast error-budget burn, high error/timeout rates, critical endpoint outage, or synthetic probe failure | Immediate response, verify impact and runbook |
| **Warning / ticket** | Rising `EventLoop` lag, prolonged non-writable channels, growing queues, or direct memory nearing caps without visible user impact yet | Planned capacity investigation, tuning, or scaling |
| **Informational / dashboard** | Traffic, connections, normal hourly/daily resource curves | Trend observation and capacity planning |

A single saturation signal should not page by default unless imminent outage risk exists and urgent action is possible. However, **hard resource-exhaustion signals can warrant exceptions**: e.g., memory allocation failures or saturated queues may demand immediate intervention before formal SLIs finish degrading.

### 6.2. Signal Correlation Matrix

| Saturation | User Impact | Interpretation | Priority Response |
| --- | --- | --- | --- |
| High | High | Strong evidence of capacity or downstream bottleneck | Page; locate bottleneck, shed load, recover |
| High | Low / not yet seen | System nearing limits or SLI gaps | Warning; check queues, slow clients, short-window latency |
| Low | High | Logic bug, dependency, network, TLS, or missing saturation instrumentation | Page on impact; do not wait for CPU/queues to cross limits |
| Low | Low | Healthy per current metrics | Monitor and audit instrumentation coverage |

### 6.3. Alerts Need Time Windows and Minimum Confidence

**Hypothetical reference thresholds**—calibrate against real baselines:

| Rule Name | Illustrative Condition | Severity | Rationale |
| --- | --- | --- | --- |
| `HighErrorBudgetBurn` | Burn rate >= 14.4× on both 1h and 5m windows | Page | Protects error budget while filtering brief spikes |
| `LatencySloBreached` | Share of requests > 250 ms breaches latency budget over 15m with enough samples | Page or warning by criticality | Captures user slowness even with zero 5xx errors |
| `EventLoopLagElevated` | p99 lag > 100 ms for 10m | Warning | Signals slow callbacks, GC, or CPU throttling |
| `NonWritableChannelsHigh` | > 20% active channels non-writable for 10m with sufficient channel count | Warning | Outbound backlog building or slow clients |
| `DirectMemoryRisk` | Direct memory climbing near operational cap with allocation failures | Page if near exhaustion; else warning | Prevents OOM and mass connection drops |
| `ConnectivityDrop` | Synthetic handshake/transaction checks fail consecutively across probes | Page | Catches total ingress loss even if app traffic drops to 0 |

Numbers like 100 ms, 20%, 10 minutes, or 250 ms are **examples**, not Netty standards. Low-latency real-time apps may find 100 ms far too high, while batch pipelines may find it too sensitive.

### 6.4. Multi-Window, Multi-Burn-Rate Alerting

Error-budget alerts commonly combine:

- **Long window:** confirms meaningful budget consumption.
- **Short window:** confirms the incident is still active, stopping pages promptly after recovery.
- **Multiple burn-rate pairs:** a fast pair (e.g., 1h/5m at 14.4×) and a slower pair (e.g., 6h/30m at 6×) to catch sustained, lower-intensity outages.

Under the same 30-day assumption, 6× sustained for six hours consumes about 5% of the error budget: \(6\times6/720=5\%\). Two pairs are a common pattern, not automatically right for every SLO. Validate sensitivity, low-traffic behavior, and actual page volume before enabling in production.

## 7. Instrumentation and PromQL Examples

### 7.1. Designing Clear Metric Names and Labels

Assume the application explicitly emits **custom-defined** metrics not built into Netty:

| Illustrative Metric | Type | Key Labels | Semantics |
| --- | --- | --- | --- |
| `netty_server_requests_total` | Counter | `service`, `route`, `protocol`, `outcome` | Requests; `outcome=server_error` marks agreed server failures |
| `netty_server_request_duration_seconds` | Histogram | `service`, `route` | Latency from arrival to completion per contract |
| `netty_event_loop_schedule_delay_seconds` | Histogram | `service`, `instance` | Delay running periodic `EventLoop` probe tasks |
| `netty_active_channels` | Gauge | `service`, `instance`, `protocol` | Total active channels |
| `netty_non_writable_channels` | Gauge | `service`, `instance`, `protocol` | Channels currently reporting non-writable |
| `netty_business_queue_depth` | Gauge | `service`, `instance`, `queue` | Queued business tasks |
| `netty_tls_handshakes_total` | Counter | `service`, `outcome` | Successful vs. failed TLS handshakes |

Classic Prometheus histograms export `_bucket`, `_count`, and `_sum` series. Here names and labels represent an **instrumentation contract defined by your team**, so implement them consistently before running queries.

Never put `channelId`, IPs, tokens, URLs with entity IDs, session IDs, or user IDs into labels: high cardinality and data-leak risks. Use route templates, bounded error codes, and operationally meaningful groupings.

### 7.2. Error Ratio and Latency Queries

Assume `netty_server_requests_total` counts all requests and `outcome="server_error"` counts errors charged to the availability SLO.

```promql
# Gateway error ratio over the last 5 minutes.
sum(rate(netty_server_requests_total{
  service="gateway", outcome="server_error"
}[5m]))
/
clamp_min(
  sum(rate(netty_server_requests_total{service="gateway"}[5m])),
  1e-9
)
```

Tiny denominators are guarded against division by zero via `clamp_min`; **never interpret near-zero-traffic output as healthy**. Pair with `absent`/synthetic monitoring or historical "unexpected traffic drop" alerts.

Latency histogram, assuming bucket `le="0.25"` exists:

```promql
# Fraction of requests completing within 250 ms.
sum(rate(netty_server_request_duration_seconds_bucket{
  service="gateway", le="0.25"
}[5m]))
/
clamp_min(
  sum(rate(netty_server_request_duration_seconds_count{
    service="gateway"
  }[5m])),
  1e-9
)
```

For diagnostic p99:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(netty_server_request_duration_seconds_bucket{
      service="gateway"
    }[5m])
  )
)
```

Note `histogram_quantile` interpolates from buckets rather than computing exact per-request p99. If using native histograms, queries and aggregations differ.

### 7.3. Fast Error-Budget Burn Alert

At a 99.9% SLO, 14.4× burn equals error ratio > **0.0144**. Example combining two windows and minimum traffic:

```promql
(
  sum(rate(netty_server_requests_total{
    service="gateway", outcome="server_error"
  }[1h]))
  /
  clamp_min(
    sum(rate(netty_server_requests_total{service="gateway"}[1h])),
    1e-9
  )
) > 0.0144
and
(
  sum(rate(netty_server_requests_total{
    service="gateway", outcome="server_error"
  }[5m]))
  /
  clamp_min(
    sum(rate(netty_server_requests_total{service="gateway"}[5m])),
    1e-9
  )
) > 0.0144
and
sum(rate(netty_server_requests_total{service="gateway"}[5m])) > 1
```

The `> 1` req/s clause merely illustrates a **minimum sample volume**; tune to real traffic and pair with synthetic checks for low-traffic paths. In larger deployments, precompute window error ratios with recording rules, then build tested alert rules carrying `severity`, `service`, `team`, and `runbook_url` labels.

### 7.4. Alert Expressions for Channel Writability and `EventLoop` Lag

```promql
# Ratio of currently non-writable channels.
sum by (service) (netty_non_writable_channels{service="gateway"})
/
clamp_min(
  sum by (service) (netty_active_channels{service="gateway"}),
  1
)
> 0.20
```

```promql
# EventLoop scheduling delay p99, in seconds.
histogram_quantile(
  0.99,
  sum by (le, service) (
    rate(netty_event_loop_schedule_delay_seconds_bucket{
      service="gateway"
    }[5m])
  )
) > 0.10
```

Add **`for: 10m`** on alert rules to suppress transients, verify active channel volume, and avoid over-aggregating across instances. Also verify **metrics are actually being scraped**; disappearing metrics do not mean the system recovered.

### 7.5. Measuring Scheduling Delay Without Blocking the `EventLoop`

The Java example below schedules a lightweight task per `EventLoop` and measures lag via a monotonic clock. It demonstrates minimal instrumentation logic rather than a complete production metric recorder:

```java
import io.netty.channel.EventLoop;
import java.util.concurrent.TimeUnit;
import java.util.function.LongConsumer;

public final class EventLoopLagProbe {
    private static final long PERIOD_MS = 100;

    private EventLoopLagProbe() {}

    // Call once per EventLoop; recorder writes only in-memory stats,
    // never synchronous I/O or blocking operations on the EventLoop.
    public static void start(EventLoop loop, LongConsumer recordLagNanos) {
        if (loop.isShuttingDown()) {
            return;
        }

        long scheduledAtNs = System.nanoTime();
        long expectedNs = scheduledAtNs
                + TimeUnit.MILLISECONDS.toNanos(PERIOD_MS);

        loop.schedule(() -> {
            long nowNs = System.nanoTime();
            long lagNs = Math.max(0L, nowNs - expectedNs);
            recordLagNanos.accept(lagNs);

            // Reschedule only after observation to avoid piling up tasks.
            if (!loop.isShuttingDown()) {
                start(loop, recordLagNanos);
            }
        }, PERIOD_MS, TimeUnit.MILLISECONDS);
    }
}
```

`recordLagNanos` must convert to seconds when exporting `*_seconds` metrics. This measures task execution delay including scheduling, GC, and CPU; it does not directly name which handler blocked. Production systems must manage probe lifecycles on shutdown, bound instrumentation overhead, and supplement with callback timings if needed.

To track backpressure, a `ChannelDuplexHandler` can watch `channelWritabilityChanged` and forward via `ctx.fireChannelWritabilityChanged()`. Maintaining a non-writable channel gauge requires synchronized updates on channel active, state change, and inactive so gauges never go negative or retain closed connections.

## 8. Choosing Thresholds from Baselines and Load Profiles

Static thresholds fail easily under diurnal traffic shifts. Sample low, normal, and peak loads to build an operational profile:

1. Record p95/p99 latency, error ratios, event-loop lag, active connections, non-writable ratio, and queue waits together.
2. Identify normal operating bands, queue-buildup onset, SLI-degradation onset, and instability thresholds.
3. Run ramp and spike tests in isolation; watch for retry storms, reconnect storms, OOM, or drops.
4. Place warnings ahead of user-impact zones; place pages on SLO burn/impact and imminent resource exhaustion.
5. Document rationale and refine thresholds after real incidents, architecture changes, and traffic shifts.

If a single `EventLoop` saturates while host CPU remains low, average-CPU autoscaling reacts too slowly. Inspect channel-to-loop distribution, long tasks on loops, and offloading of blocking work to dedicated executors.

## 9. Designing Dashboards and Alert Payloads

On-call dashboards should put **user experience first**, followed by root-cause signals:

| Dashboard Row | Recommended Panels | Purpose |
| --- | --- | --- |
| 1. User impact | Success/error ratios, request volume, latency SLIs, synthetic availability, abnormal disconnects | Gauge blast radius and severity |
| 2. Netty runtime | Event-loop scheduling delay, callback duration, channel writability, active connections | Spot saturation in the network runtime |
| 3. Resources | CPU/thread CPU, direct memory, GC pauses, executor/queue waits | Diagnose CPU, memory, or queues |
| 4. Network/dependencies | TLS handshakes, downstream latency, timeouts, network retransmits/drops | Separate internal bugs from dependencies |
| 5. Changes | Deploy timeline, release/build IDs, config, rollouts, traffic shifts | Correlate anomalies with recent changes |

Alert payloads should provide enough context to act immediately:

```yaml
alert: GatewayHighErrorBudgetBurn
severity: page
service: gateway
environment: production
region: region-a
slo: "availability 99.9% / rolling 30d"
window: "1h AND 5m"
observed_burn_rate: "e.g. 17x"
impact: "request server_error rising; check affected endpoints and tenant tiers"
links:
  dashboard: "<real dashboard url>"
  runbook: "<real runbook url>"
  traces: "<trace query by service/time window>"
action: "Confirm scope; inspect deploys, EventLoop lag, writability, downstream"
```

Field values above should be populated dynamically by the alerting engine, never hardcoded. When an alert aggregates across instances, surface top contributing instances/routes along with error counts and denominators to avoid misreading low-traffic spikes.

## 10. Runbook for Handling a User-Impact Alert

**Step 1 — Confirm impact.** Check error ratios, latency SLIs, synthetic probes, disconnect rates, or protocol ACK delays. Determine whether the issue is ongoing or recovered, which regions are affected, and which client segments suffer.

**Step 2 — Place in traffic context.** Compare current request/connection rates against baseline, healthy instance counts, load balancing across instances, and changes in the preceding minutes (deploys, config edits, limits, downstream outages).

**Step 3 — Locate the bottleneck layer.**

- High `EventLoop` lag: look for long/blocking handlers, GC pauses, thread throttling, and executor handoffs.
- Rising non-writable channels: compare inbound/outbound rates, pending writes, client read speed, network health, and producer pacing.
- Growing queues with low lag: inspect worker pools, database/downstream latency, concurrency caps, and rejected tasks.
- Rising TLS failures/connection drops: check certificates/configs, limits, file descriptors, load balancers, and network errors.
- Degraded SLIs with zero saturation signals: check app logic, recent deploys, dependency correctness, ingress timeouts, and instrumentation gaps.

**Step 4 — Mitigate impact before long-term tuning.** Depending on verified cause, roll back faulty deploys, rate-limit traffic, throttle producers based on writability, apply controlled load shedding, scale capacity, or isolate slow dependencies. Enforce **bounded** queues; never keep accepting unbounded `ByteBuf`s when outbound clients cannot drain.

**Step 5 — Verify recovery.** Error-budget burn drops, latency SLIs recover, queues stop growing, writability stabilizes, allocation errors cease, and synthetic checks pass. Only then perform deep root-cause analysis and tune alerts.

> **Caution with backpressure:** `channel.config().setAutoRead(false)` temporarily pauses automatic reads on a channel; define when to re-enable it, handle buffered data, and ensure protocol compatibility. It is not a universal fix for every overload. Flow control, buffering, and delivery semantics differ across HTTP/2, TCP, and UDP.

## 11. Illustrative Scenario: An Overloaded Gateway

Consider a Netty gateway serving HTTP/1.1 and WebSockets under a 99.9% 30-day availability SLO. Hypothetical 10-minute metrics:

| Metric | Normal | During Incident |
| --- | ---: | ---: |
| Requests/sec | 800 | 1,100 |
| `server_error` ratio | 0.03% | 2.0% |
| p99 request latency | 120 ms | 1,200 ms |
| p99 `EventLoop` delay | 8 ms | 180 ms |
| Non-writable channels | 1% | 28% |
| Business queue | Oscillates 5–30 | Climbs 200 to 4,000 |
| WebSocket ACK p99 | 70 ms | 2,100 ms |

A 2% error ratio against a 99.9% SLO equals \(0{,}02/0{,}001=20\times\) budget burn rate. If sustained across both the 1h and 5m rule windows, it meets the 14.4× paging rule; 10-minute data alone **is not enough to confirm the 1h window also breached**, so check historical series.

Triage compares competing hypotheses side by side:

1. **Handler blocking `EventLoop`:** delay climbs before error rate rises; thread dumps catch callbacks waiting on synchronous I/O. Fix: remove blocking calls from the loop and offload to bounded executors.
2. **Slow outbound clients:** non-writable ratio climbs before ACK latency degrades; producers keep calling `writeAndFlush`. Fix: pause/throttle producers by writability and isolate whether clients or network congested.
3. **Unresponsive downstream:** queues and timeouts climb while `EventLoop` stays healthy. Fix: bound concurrency, tune timeouts/circuit breakers, and coordinate dependency recovery.

Multiple causes often overlap in practice. Use onset timestamps, per-request traces, per-instance metrics, and the effect of targeted mitigations to isolate them rather than guessing from one summary table.

### 11.1. Easily Missed Edge Case: Traffic Drops Near Zero

If a load balancer cannot open connections to the gateway, app request counters stop incrementing. Pure error-ratio queries with zero denominators miss total outages where users cannot reach the service. Pair them with external black-box/synthetic checks, historical traffic-drop rules, and missing-scrape alerts. **Zero recorded errors** does not mean **zero incidents**.

### 11.2. Early Warning Without Paging Yet

A WebSocket cluster shows 25% non-writable channels for 10 minutes, yet ACK latency and success rates remain within SLO. This warrants a business-hours capacity warning to inspect slow client cohorts and pending-byte trends. If queues climb continuously or direct memory nears exhaustion, escalate before the SLO actually breaches.

## 12. Practical Operational Issues with Alerting

### 12.1. Keeping Alerts Reliable

- Use `for` durations to require sustained conditions, without delaying immediate paging on sweeping outages.
- Reduce noise by grouping alerts by service/region/route to reflect blast radius rather than paging per instance for one shared outage.
- Assign clear **owners**, severities, dashboard links, runbooks, and first-response actions. Unowned alerts get ignored.
- Guard against telemetry blind spots: monitor `up`, missing series, synthetic probes, and metric export pipelines.
- Audit `alert firing` behavior after deploys, canaries, and topology shifts; update rules whenever labels or metric names change.

### 12.2. Telemetry Cost and Sensitive Data

Too many metrics or high-cardinality labels bloat RAM and observability backend load. Export metrics asynchronously or via local buffering; **never export logs, traces, or metrics via blocking I/O directly on the `EventLoop`**. Redact identifiers and secrets (tokens, cookies, sensitive bodies) when collecting stack traces, TCP/HTTP details, or TLS metadata. Enforce sampling and size limits on traces and logs.

### 12.3. Monitoring the Monitoring System

Scrape failures, clogged exporters, clock drift, counter resets on restarts, or expired retention can distort dashboards. `rate()` handles normal counter resets, yet cannot recover completely missing data. Include timestamps, instance IDs, and versions, and validate metric quality before automating remediation.

## 13. Practice Exercises

**Exercise 1 — Choosing SLIs.** For a Netty HTTP gateway and a WebSocket server, define one availability SLI and one latency SLI per service. Specify numerator/denominator, measurement boundaries, timeout accounting, and critical user segments.

**Exercise 2 — Picking thresholds.** Load tests show p99 ACK latency climbs once non-writable channels exceed 15%, and direct memory grows continuously above 30%. Propose warning, page, `for` duration, supporting dashboard panels, and production verification steps. Explain why host-wide CPU might still look low.

**Exercise 3 — Computing burn rate.** A service has a 99.95% availability SLO and an observed 0.5% error ratio. What is the burn rate? If sustained for 1 hour under steady traffic, roughly what percentage of the 30-day budget does it consume? Hint: error budget 0.05%, burn = 0.5%/0.05% = 10×; budget share ~\(10/720\approx1{,}39\%\).

**Exercise 4 — Triaging incidents.** Incident A: error ratio spikes while `EventLoop` lag stays low. Incident B: event-loop lag climbs while only a subset of WebSocket clients see late ACKs. For each incident, propose three diagnostic measurements and one conditional mitigation.

**Review questions**

1. Why is `EventLoop` lag a saturation signal that does not automatically prove users are impacted?
2. What does `Channel.isWritable()` tell you, and what does it not guarantee?
3. Why can error-budget burn paging be more useful than paging solely on CPU > 80%?
4. What happens to error-ratio alerts if all traffic stops reaching the application?
5. How do you avoid bogging down the `EventLoop` when collecting metrics and traces?

**Answer hints:** (1) Lag measures delayed loop execution; pair with success, latency, ACKs, and timeouts to gauge user impact. (2) Writability reflects internal buffer limits and flags, not client receipt. (3) Burn ties directly to service quality and error budgets, whereas CPU is only one possible cause. (4) The denominator vanishes, requiring synthetic probes, traffic-drop alerts, and scrape health checks. (5) Use lightweight in-memory updates, batching/sampling, and zero synchronous I/O in callbacks.

## 14. References and Further Reading

- [Netty — Channel API](https://netty.io/4.1/api/io/netty/channel/Channel.html): semantics of `isWritable()`, `bytesBeforeUnwritable()`, and channel lifecycle.
- [Netty — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html): high/low thresholds for outbound buffers.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): error budgets, burn rates, and multi-window alerting.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): designing actionable rules and notifications.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): bucket selection, quantiles, and latency aggregation.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): semantic conventions and organizing telemetry to trace requests.

A sustainable alerting program for Netty starts with **user SLIs**, adds **saturation indicators to explain and forecast**, and ties both to SLOs, runbooks, and operational response. The goal is timely detection, clear actionable steps, and end-to-end verification of recovery.
