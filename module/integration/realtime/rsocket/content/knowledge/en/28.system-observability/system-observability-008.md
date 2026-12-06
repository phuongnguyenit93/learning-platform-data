# Designing Alerts for Connection Loss, Overload, and Resource Leaks

RSocket maintains long-lived connections and multiplexes multiple interactions over a single session. Consequently, failures do not appear solely as failing HTTP requests: connections may repeatedly drop and reconnect, streams may stall, requesters may consume slowly, event loops may become busy, or direct-buffer memory may climb steadily even while heap stays flat.

A well-designed alerting setup should detect three classes of issues before users suffer major impact:

- **Connection loss**: connection or SETUP failures, surges in abnormal disconnects, failing reconnects, or interrupted realtime streams.
- **Overload**: rising latency, rejected requests, growing in-flight tasks and queues, or downstream services exhausting connection pools.
- **Resource leaks**: connections, streams, buffers, threads, or file descriptors failing to be released and climbing continuously over time.

Do not alert on every single client disconnect. Mobile networks, closed browser tabs, and deployments cause normal disconnects. Alerts should be grounded in error rates, impact severity, sustained duration, and resource trends; every alert needs clear thresholds, severity levels, and concrete investigation steps.

## 1. Starting from SLIs and User Impact

Before picking metrics, define what users rely on and how to measure it. SLIs suited for an RSocket service:

| SLI | Measurement | Meaning |
|---|---|---|
| Connection success ratio | Successful connections/SETUP divided by total attempts | Can clients open sessions to use the service? |
| Request success ratio | Requests completed successfully divided by total requests | Are business operations being served? |
| Request latency | p50, p95, p99 by route and interaction | How long must users wait? |
| Stream continuity | Number of abnormally terminated or interrupted streams | Is realtime data delivery sustained? |
| Rejection ratio | Rejected requests divided by total requests | Is the service under-provisioned or blocking valid traffic? |
| Resource headroom | Usage of heap, direct memory, threads, and file descriptors relative to limits | How much capacity remains before resource exhaustion? |

Set SLOs around real requirements, such as 99.9% connection establishment success over 30 days or 99% of read requests finishing under 300 ms. Do not apply one blanket number to every route: fast lookup routes and report-generation routes have different SLAs.

For SLOs, alerting on error-budget burn rate is often more effective than a single static error threshold. A severe spike over 5 minutes demands rapid response; a smaller error rate persisting for hours must also be caught. Combining short and long windows reduces false positives.

## 2. Metrics to Collect

Collect metrics across transport, RSocket interactions, the application, and the JVM/OS. The names below are illustrative conventions for custom metrics; Spring Boot/Micrometer does not automatically provide all RSocket metrics under these exact names. JVM metrics come from Micrometer binders, while connection/stream/request metrics require instrumentation at servers, clients, gateways, or appropriate interceptors.

| Group | Suggested Metric | Type | Recommended Labels |
|---|---|---|---|
| Connection | `rsocket_connection_attempts_total` | Counter | `result`, `transport`, `endpoint` |
| Connection | `rsocket_connections_active` | Gauge | `instance`, `transport` |
| Connection | `rsocket_connections_closed_total` | Counter | `reason`, `transport` |
| Connection | `rsocket_setup_duration_seconds` | Histogram | `result`, `transport` |
| Request | `rsocket_server_requests_total` | Counter | `route`, `interaction`, `outcome` |
| Request | `rsocket_server_request_duration_seconds` | Histogram | `route`, `interaction`, `outcome` |
| Load | `rsocket_server_inflight_requests` | Gauge | `instance` |
| Load | `rsocket_server_rejected_requests_total` | Counter | `reason`, `route` |
| Stream | `rsocket_server_streams_active` | Gauge | `instance`, `interaction` |
| Stream | `rsocket_server_streams_orphaned` | Gauge | `instance` |
| Buffer | `rsocket_server_buffered_bytes` | Gauge | `instance`, `buffer_type` |
| JVM | `jvm_memory_used_bytes` | Gauge | `area`, `id` |
| JVM | `jvm_buffer_memory_used_bytes` | Gauge | `id` (e.g., `direct`) |
| JVM | `jvm_threads_live_threads` | Gauge | — |
| Process | `process_files_open_files`, `process_files_max_files` | Gauge | — |

For counters, record outcomes from a small value set such as `success`, `error`, `rejected`, `cancelled`. For disconnects, use normalized reasons like `normal`, `client_close`, `transport_error`, `protocol_error`, `server_shutdown`. Never use exception messages as labels.

### Avoiding High Cardinality

Do not attach the following values as metric labels:

- `connectionId`, `streamId`, `sessionId`.
- `userId`, email, tokens, or full IP addresses.
- `orderId`, `deviceId`, correlation IDs, or event IDs.
- Dynamic routes containing IDs like `orders.ORD-1001.watch`.

Instead, normalize routes to template names such as `orders.find` or `orders.watch`, and use only bounded dimensions like `tenant_tier`, `region`, `transport`, `interaction`, or outcome. Specific IDs belong in controlled logs/traces, not metric labels.

## 3. Instrumenting RSocket with Micrometer

Spring Boot Actuator and Micrometer export JVM, process, and application-registered metrics. To observe RSocket, instrument connection boundaries, handlers, or interceptors:

- When connections open/close, update the active connections gauge and increment counters by close reason.
- When SETUP succeeds/fails, record counters and setup duration.
- When handlers start/finish, record in-flight requests, duration, and outcome.
- When streams subscribe/cancel/complete/error, update active stream counts and lifetimes.
- When rejecting requests due to quotas, record a dedicated counter with a normalized reason.

Example instrumenting a reactive handler with Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.messaging.handler.annotation.Payload;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

@Controller
class OrderController {

    private final OrderService orderService;
    private final MeterRegistry registry;

    OrderController(OrderService orderService, MeterRegistry registry) {
        this.orderService = orderService;
        this.registry = registry;
    }

    @MessageMapping("orders.find")
    Mono<OrderView> find(@Payload FindOrderRequest request) {
        return Mono.defer(() -> {
            Timer.Sample sample = Timer.start(registry);
            return orderService.findById(request.orderId())
                .doOnSuccess(value -> registry.counter(
                    "rsocket.server.requests", "route", "orders.find",
                    "interaction", "request_response", "outcome", "success").increment())
                .doOnError(error -> registry.counter(
                    "rsocket.server.requests", "route", "orders.find",
                    "interaction", "request_response", "outcome", "error").increment())
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        registry.counter("rsocket.server.requests", "route", "orders.find",
                            "interaction", "request_response", "outcome", "cancelled").increment();
                    }
                    sample.stop(Timer.builder("rsocket.server.request.duration")
                        .tag("route", "orders.find")
                        .tag("interaction", "request_response")
                        .register(registry));
                });
        });
    }
}
```

This is a handler-level example, not complete connection-lifecycle instrumentation. In production, use a shared helper/interceptor to avoid code duplication and ensure `cancelled`/`rejected` outcomes are recorded separately. The Timer here measures from handler subscription until completion; it excludes connection establishment or SETUP wait time.

For Timers, enable histograms/percentiles appropriately if Prometheus needs to calculate p95/p99. Enable only necessary buckets because histograms generate additional series. Do not register gauges backed by short-lived request/connection objects that accidentally retain references; manage gauge lifecycles so instrumentation itself does not leak memory.

## 4. Observing Connections and SETUP

A single disconnect does not equal an outage. Distinguish among:

- Normal closes when a client closes a tab or backgrounds an app.
- Planned disconnects during deployments or server shutdowns.
- Transport errors, TCP resets, and abnormal WebSocket closes.
- SETUP failures caused by authentication, MIME types, protocol versions, or incompatible configurations.
- Repeated reconnects (connection flapping) preventing users from maintaining stable sessions.

Key metrics include connection attempts by outcome, setup duration, active connections, and close reason. With client-side telemetry, also track reconnect success rates and time from disconnect to recovery.

Do not alert merely because `active_connections` drops during deploys or overnight hours. Combine with synthetic probes, request success ratios, or abnormal connection error counts. In low-traffic services, a few errors can produce a high ratio; enforce minimum sample counts or rely on independent probes.

## 5. Alerting on Connection Loss

Connection alerts should focus on impactful failures:

1. Connection/SETUP failure ratio exceeding a threshold over a time window.
2. Sharp surge in abnormal disconnects.
3. Synthetic clients unable to open a session or run a health-check request.
4. Reconnects failing to recover within the allowed SLO window.

Example PromQL assuming counter `rsocket_connection_attempts_total` has `result="failed"` or `result="success"`:

```promql
sum(rate(rsocket_connection_attempts_total{result="failed"}[5m]))
/
clamp_min(sum(rate(rsocket_connection_attempts_total[5m])), 0.001)
> 0.05
```

This expression alerts when more than 5% of connection attempts fail over a 5-minute window. Set thresholds per SLO and trigger only with sufficient traffic; for low-traffic services, pair with synthetic probes rather than relying solely on ratios.

Detecting abnormal disconnects:

```promql
sum(increase(rsocket_connections_closed_total{
  reason=~"transport_error|protocol_error"
}[5m])) > 30
```

The threshold `30` is illustrative. Adjust for scale, normal connection counts, and deployment schedules. To account for deploys, add annotations or time-bounded silences from the deployment pipeline; never suppress all errors over extended windows.

### Separating Server Outages from Client Network Issues

If clients across many regions fail simultaneously, suspect the server, load balancer, DNS, or certificates. If only one mobile carrier or client version is affected, investigate client networks and versions first. Capture transport, region, and client version in logs/traces or low-cardinality labels to isolate failure domains.

## 6. Alerting on Overload

Overload typically shows up simultaneously across latency, rejection rate, in-flight requests, and queues. Do not alert solely on high CPU: CPU can be high during a valid batch job while latency stays within SLO; conversely, a service can be overloaded waiting on databases or connection pools even with low CPU.

Track at minimum:

- p95/p99 request duration by route/interaction.
- Ratio of `REJECTED` or quota/concurrency errors.
- In-flight requests relative to capacity.
- Queue depth and age of the oldest waiting item.
- Event-loop lag, thread pool saturation, and GC pauses.
- Database/HTTP client connection pools.
- CPU, heap, direct memory, and network throughput.

Example p99 exceeding 1 second over 10 minutes:

```promql
histogram_quantile(
  0.99,
  sum by (le) (rate(rsocket_server_request_duration_seconds_bucket[5m]))
) > 1
```

This expression requires the Timer to export histogram buckets. Filter by route or interaction when isolating affected request groups; never create separate alerts per dynamic ID.

Alerting on rejected request ratio:

```promql
sum(rate(rsocket_server_requests_total{outcome="rejected"}[5m]))
/
clamp_min(sum(rate(rsocket_server_requests_total[5m])), 0.001)
> 0.02
```

Example alerting when rejections exceed 2%. If `rejected` is a separate counter rather than an outcome label on the total counter, adjust the denominator accordingly; the denominator must represent total observed requests.

### Monitoring Capacity Utilization

If the application exposes a capacity gauge:

```promql
rsocket_server_inflight_requests
/
clamp_min(rsocket_server_inflight_capacity, 1)
> 0.90
```

Sustained utilization above 90% provides early warning before requests start getting rejected. Never hardcode capacity as a constant that drifts from runtime config; update the gauge whenever slot limits change.

## 7. Alerting on Resource Leaks

Leaks rarely appear as short spikes. The telltale sign is resources failing to return to baseline after load subsides, or climbing steadily across load cycles even when traffic and connection counts remain flat.

### Heap and Garbage Collection

Monitor heap used after GC, old generation, allocation rate, and GC pauses. A heap spike during heavy load is normal; leak alerts should look for rising baselines across multiple GC cycles or after traffic drops.

### Direct Memory and Netty Buffers

RSocket on Netty can allocate off-heap direct buffers. Low heap does not guarantee direct memory is safe. Monitor `jvm_buffer_memory_used_bytes{id="direct"}` alongside the direct-memory limit assigned to the JVM/container. Micrometer tags buffer pool names using `id`; if your exporter or naming convention differs, verify the actual label. Where Netty allocator metrics are available, watch active buffers, allocation/deallocation counts, and arena usage for your runtime version.

### Retained Connections and Streams

Track active connections, active streams, oldest stream age, and idle/orphaned streams. If clients have disconnected while streams/listeners persist, inspect cancellation propagation and cleanup inside `doFinally`, `usingWhen`, or corresponding lifecycle hooks.

### Threads and File Descriptors

Gradually rising thread counts can point to thread leaks or unshut-down schedulers/executors. File descriptors nearing limits can prevent new sockets from opening even while CPU and heap remain low.

## 8. PromQL Examples for Leak Alerts

Direct memory trending upward and projected to exceed 90% of its limit within one hour:

```promql
predict_linear(jvm_buffer_memory_used_bytes{id="direct"}[30m], 3600)
> on(instance) (0.90 * rsocket_direct_memory_limit_bytes)
```

`rsocket_direct_memory_limit_bytes` is an application gauge exported from the actual JVM/container limit and must share the `instance` label with the direct-buffer metric so `on(instance)` matches. `predict_linear` only performs linear extrapolation over recent data and does not prove a leak; use `for` and cross-check against traffic, GC, buffer pools, and deployments.

File descriptors nearing limit:

```promql
process_files_open_files
/
clamp_min(process_files_max_files, 1)
> 0.85
```

Process file-descriptor metrics depend on the OS binder/runtime; if the environment does not export them, use a node exporter or equivalent OS metrics.

Continuously rising active streams:

```promql
rsocket_server_streams_active > 500
and
deriv(rsocket_server_streams_active[30m]) > 0.2
```

This is a suspect indicator rather than proof of a leak: rising traffic also raises active streams. Cross-check against active connections, new request rates, stream lifetimes, and idle/orphaned streams. Threshold `500` and slope `0.2` must be calibrated to normal service load.

## 9. Sample Prometheus Alert Rules

The example below demonstrates `for` duration, severity, and runbooks. The `rsocket_*` metrics are custom metrics instrumented as described above; replace thresholds to match your real SLOs and capacity.

```yaml
groups:
  - name: rsocket-availability
    rules:
      - alert: RSocketConnectionFailureRatioHigh
        expr: |
          sum(rate(rsocket_connection_attempts_total{result="failed"}[5m]))
          / clamp_min(sum(rate(rsocket_connection_attempts_total[5m])), 0.001) > 0.05
        for: 5m
        labels:
          severity: warning
          service: integration-realtime-rsocket
        annotations:
          summary: "RSocket connection attempts are failing"
          description: "More than 5% of connection attempts failed for 5 minutes."
          runbook_url: "https://runbooks.example.invalid/rsocket/connection-failures"

      - alert: RSocketRequestLatencyP99High
        expr: |
          histogram_quantile(0.99,
            sum by (le) (rate(rsocket_server_request_duration_seconds_bucket[5m]))) > 1
        for: 10m
        labels:
          severity: warning
          service: integration-realtime-rsocket
        annotations:
          summary: "RSocket p99 request latency is high"
          description: "p99 request duration exceeded 1 second for 10 minutes."

      - alert: RSocketRequestRejectionRatioHigh
        expr: |
          sum(rate(rsocket_server_requests_total{outcome="rejected"}[5m]))
          / clamp_min(sum(rate(rsocket_server_requests_total[5m])), 0.001) > 0.02
        for: 5m
        labels:
          severity: critical
          service: integration-realtime-rsocket
        annotations:
          summary: "RSocket requests are being rejected"
          description: "More than 2% of observed requests were rejected for 5 minutes."

      - alert: RSocketDirectMemoryProjectedHigh
        expr: |
          predict_linear(jvm_buffer_memory_used_bytes{id="direct"}[30m], 3600)
          > on(instance) (0.90 * rsocket_direct_memory_limit_bytes)
        for: 10m
        labels:
          severity: critical
          service: integration-realtime-rsocket
        annotations:
          summary: "RSocket direct memory may be exhausted"
          description: "Recent direct-memory growth projects usage above 90% of its limit."
```

Do not copy the placeholder `runbook_url` verbatim into production. Replace it with your organization's real runbook URL. For critical alerts, add notification routing, owners, and escalation policies in Alertmanager or your incident management system.

## 10. Choosing Severity and `for` Duration

Severity should reflect user impact and required response time:

| Level | When to Use | Examples |
|---|---|---|
| Critical / page | Broad user impact or risk of outage within minutes | Connection success near 0%, direct memory nearing limit, severe request rejections |
| Warning / ticket | SLI degraded while capacity/headroom still remains | Rising p99, slight uptick in reconnects, in-flight nearing capacity |
| Info / dashboard | Trends to watch without immediate action | Streams, traffic, or buffers growing during peak hours |

Use `for` to filter out brief oscillations. Connection-loss alerts may require 3–5 minutes; projected direct-memory alerts typically need a 10–15 minute trend. Avoid setting `for` too long on failures that can take down the service in minutes.

Set thresholds from baselines and SLOs. Alerts should also include minimum sample conditions or synthetic probes for low-traffic systems. If an alert joins two metrics, verify both carry data and matching label sets so PromQL operations do not produce empty results.

## 11. Multi-Window and Burn-Rate Alerting

For availability or request-success SLOs, multiple windows detect both sudden outages and slow degradation:

- Short window, e.g., 5 minutes: catches large bursts of errors needing immediate response.
- Medium window, e.g., 1 hour: catches sustained moderate error rates.
- Long window, e.g., 6 or 24 hours: tracks error-budget consumption.

Burn rate is calculated as the actual error rate divided by the error rate allowed by the SLO. If an SLO allows 0.1% errors, a 1% error rate corresponds to a burn rate of 10. A multi-window alert can require high burn rates in both short and long windows to avoid paging on a very brief spike.

Do not apply one identical burn-rate formula to every service. Select windows, thresholds, and budget consumption rules based on desired response time, SLO window length, and service criticality.

## 12. Distinguishing Normal Disconnects from Incidents

Different disconnect causes require different alert handling:

| Cause | Signals | Alert Handling |
|---|---|---|
| Client closes tab/app | Normal close reasons, evenly scattered | Record metrics, do not page per event |
| Mobile network handoff | Successful reconnect after a brief interval | Monitor reconnect success and recovery time |
| Planned deployment | Disconnects clustered at rollout time | Time-bounded silence; keep alerting if errors persist post-deploy |
| Load balancer timeout | Multiple connections closed at similar ages | Check idle timeouts, pings/keepalive, and proxy config |
| Server overload | Disconnects paired with latency/rejections/CPU or pool saturation | Group overload and connection failures under one incident |
| DNS/TLS/certificate | SETUP/connect failures across many clients | Check DNS, certificate chain, expiry, and endpoints |

If clients use keepalive or heartbeats, track timeouts and missed heartbeats by protocol/client version. Never build metric labels from connection IDs; use sampled logs/traces to investigate individual sessions.

## 13. Runbook for Connection-Loss Alerts

When `RSocketConnectionFailureRatioHigh` or a disconnect surge fires:

1. Determine scope: one instance, one region, one transport, or system-wide.
2. Check start time against deployments, scaling events, DNS changes, certificates, or load balancers.
3. Compare connection attempts, setup failures, close reasons, synthetic probes, and request success ratios.
4. Verify the server listens on the expected port/path, gateways are healthy, and upstreams remain reachable.
5. Inspect TLS, WebSocket upgrades, protocol versions, MIME types, and authentication if SETUP is failing.
6. If only a single instance is failing, drain traffic and perform a controlled restart per operational procedures.
7. After remediation, confirm connection success and request success return to baseline and no reconnect storm remains.

Do not mass-restart instances immediately on seeing a disconnect spike. If the root cause is clients reconnecting simultaneously, restarts can worsen connection load.

## 14. Runbook for Overload Alerts

When latency, rejections, or in-flight utilization exceed thresholds:

1. Identify which route/interaction shows elevated p95/p99 and rising error rates.
2. Inspect in-flight requests, active streams, queue depth, event-loop lag, and CPU.
3. Check downstreams: database pools, HTTP connection pools, broker lag, and timeouts.
4. Determine whether load grew due to valid traffic, a retry storm, oversized batches, or one expensive route.
5. Apply load shedding/rate limiting or reduce concurrency if tested policies exist.
6. Scale out if the bottleneck is horizontally scalable; do not scale out when a shared dependency is already out of capacity.
7. Confirm latency, rejections, and queue depth drop before closing the incident.

Do not reflexively expand thread pools or queues unboundedly. That increases context switching and memory consumption, making incidents worse.

## 15. Runbook for Suspected Resource Leaks

When direct memory, heap, active streams, or file descriptors rise steadily:

1. Compare trends against traffic, active connections, and deployment timestamps.
2. Check heap after GC, direct buffer pools, thread counts, open file descriptors, and container memory limits.
3. Inspect stream/connection lifetimes and idle/orphaned streams; verify cancel/close hooks release resources.
4. Capture heap dumps or native memory diagnostics safely within size limits.
5. Audit Netty `ByteBuf` retain/release, callbacks/listeners, schedulers/executors, and resource cleanup.
6. If nearing limits, drain the instance and perform a controlled restart per runbook; preserve artifacts for post-incident analysis.
7. Run a soak test after fixing to confirm resource usage returns to baseline and stops climbing.

Do not declare a leak from a single high heap/direct-memory reading. Caches can grow to a steady plateau; leaks manifest as unrecovered or monotonically rising baselines after load and active objects return to prior levels.

## 16. Reducing False Positives and Alert Fatigue

An alert is useful only when the recipient knows what action to take. These principles reduce noise:

- Alert on error ratios and SLIs rather than individual exceptions or disconnects.
- Use `for`, multi-length windows, and minimum sample counts.
- Exclude normal close reasons from abnormal disconnect rules.
- Use time-bounded silences with owners during deploys; never disable alerts indefinitely.
- Group alerts sharing a root cause into one incident, e.g., overload triggering disconnects.
- Use inhibition rules so secondary symptoms do not page alongside root-cause alerts.
- Attach a runbook, service owner, dashboard, and severity to every alert.
- Review alerts post-incident: which fired too late, and which required no action.

Avoid alerting on metrics with no owner or no concrete action. Dashboards can hold many metrics; alerts should highlight threats to SLOs and the first place to check.

## 17. Testing Alerts

Do not wait for a production outage to discover whether alerts fire. Test with controlled load and fault injection:

1. Drop transport for a small percentage of clients and confirm the connection failure alert triggers at the right threshold.
2. Trigger SETUP failures via endpoint or auth misconfiguration in a test environment.
3. Drive load past concurrency limits and confirm rejection/latency alerts fire.
4. Slow down a downstream dependency to verify queue, in-flight, and timeout alerts.
5. Create long-lived streams, then cancel/disconnect to confirm active streams return to baseline.
6. Run soak tests with buffer/connection churn to observe heap, direct memory, threads, and file descriptors.
7. Simulate direct memory or file descriptors approaching limits in an isolated environment.
8. Verify Alertmanager routing, deduplication, inhibition, silences, and runbook links.
9. Confirm alerts auto-resolve once metrics return to normal.
10. Measure detection delay from fault start until the alert reaches on-call responders.

Run fault injection in staging or isolated environments with load caps and a kill switch. Never intentionally exhaust memory or file descriptors in production to test alerts.

## 18. What Should an Operational Dashboard Include?

An RSocket overview dashboard can be organized into rows:

| Row | Panels |
|---|---|
| Availability | Connection success, setup failures, abnormal disconnects, synthetic probes |
| Traffic | Request rate by interaction/route, active connections, active streams |
| Latency/errors | p50/p95/p99, outcome ratios, rejections, and application errors |
| Capacity | In-flight/capacity, queue depth, event-loop lag, downstream pool utilization |
| JVM/OS | Heap after GC, direct memory, GC pauses, live threads, open file descriptors |
| Stream lifecycle | Stream duration, cancel/complete/error, orphaned/idle streams |
| Deployment | Version, instance restarts, rollout markers, and transport configuration |

Dashboards must allow filtering from overview down to bounded-cardinality instance/route/transport views. Keep specific IDs in logs and traces to inspect individual requests or connections.

## 19. Production Alert Design Checklist

- [ ] SLIs exist for connection success, request success, latency, and stream continuity.
- [ ] Metrics exist for setup, active connections, disconnect reasons, and reconnects.
- [ ] Request counters, duration histograms, in-flight counts, rejections, and active streams are tracked.
- [ ] Heap, direct buffers, threads, file descriptors, and queue metrics are collected.
- [ ] Custom RSocket metrics have clear lifecycles and do not retain leaking references.
- [ ] Labels use route templates and finite outcomes; no connection/user/request IDs.
- [ ] Connection-loss alerts exclude normal close reasons and include synthetic probes.
- [ ] Overload alerts combine latency, rejections, concurrency, and dependency saturation.
- [ ] Leak alerts look at trends across GC/load drops rather than single high data points.
- [ ] `for`, severity, owner, runbook, and notification routing are defined.
- [ ] Multi-window/burn-rate alerts cover critical SLOs.
- [ ] Time-bounded silences/inhibitions handle deploys and secondary symptoms.
- [ ] Connection loss, overload, cancellation, and resource leaks have been rehearsed in staging.
- [ ] Alert auto-resolution and time-to-detect have been verified.

Designing RSocket alerts requires watching both long-lived connections and underlying streams and resources. Connection-loss alerts should focus on setup/reconnect failure ratios and user impact; overload alerts should combine latency, rejections, in-flight load, and dependencies; leak alerts must track trends in heap, direct memory, streams, threads, and file descriptors across load cycles. With low-cardinality metrics, SLO-aligned thresholds, and clear runbooks, operations teams can catch incidents early without drowning in noisy pages.

## References

- [Spring Boot — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — JVM Metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
