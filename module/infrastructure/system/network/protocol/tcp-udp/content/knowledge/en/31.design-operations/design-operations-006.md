# Setting Up Actionable Metrics, Logs, and Alerts

## Objectives

When operating services using TCP or UDP, engineering teams need quick answers to three questions: Is the system experiencing an issue? Which users or data streams are impacted? What is the next diagnostic step? Metrics, logs, and alerts complement each other to answer those questions. Metrics reveal trends and severity; logs record events with context; alerts route a selected signal to the right responder.

This lesson belongs to the **Design and Operations** chapter of the `NETWORK_PROTOCOL_TCP_UDP` module. The module contrasts TCP's connection-oriented byte stream with UDP's lightweight datagrams, explores trade-offs in ordering, reliability, and latency, and uses handshakes, ACKs, retransmissions, flow/congestion control, sockets, and packet analysis tools for network diagnosis. Accordingly, observability must capture both application health and protocol behavior.

After this lesson, you will be able to:

- Select appropriate metrics to track reliability, latency, load, and errors for TCP connections and UDP flows.
- Design structured logs with enough context to correlate an incident with the relevant request, socket, or endpoint.
- Build impact-driven alerts with clear actionable steps.
- Combine dashboards, logs, socket statistics, and packet captures to narrow down root causes.

## 1. Start from Operational Questions

Do not start by enabling every metric exposed by the OS or libraries. Start from what operations teams need to know:

1. **Availability:** is the service accepting and processing connections or datagrams?
2. **Latency:** are connection setup, request processing, or data transfer times increasing?
3. **Reliability:** are there timeouts, resets, retransmissions, lost datagrams, or send/receive errors?
4. **Capacity:** are connections, sockets, queues, throughput, or resource utilization approaching limits?
5. **Blast radius:** are failures occurring service-wide, on a single instance, in one network region, or for a subset of clients?

Every question should map to a measurable signal, an appropriate threshold or target, and an investigation path. For example, if users report slow requests, dashboards should clarify whether latency increased at the application layer or in network wait time; logs should carry request IDs and endpoints; alerts should identify the affected service and instance group.

## 2. Choosing Metrics: Application First, Protocol Second

Metrics are numeric data collected over time. Three common types:

| Type | Meaning | Examples |
|---|---|---|
| Counter | Monotonically increasing, used to count cumulative events | Failed connections, dropped datagrams |
| Gauge | Value that can go up or down | Open sockets, queue depth |
| Histogram | Distribution of a quantity, commonly latency or size | Request processing duration, datagram size |

For counters, watch the rate of change over a window rather than raw totals since process start. For histograms, inspect percentiles such as p50, p95, and p99 alongside sample counts; averages can mask a subset of very slow requests. For gauges, know normal baselines and real resource ceilings.

### 2.1. Application-Layer Metrics

This layer usually reflects user experience most directly. At minimum, track:

- Requests or messages received, completed, and failed.
- Error rates by category: timeout, rejection, authentication error, processing error, dependency error.
- Processing latency percentiles broken down by critical operations.
- In-flight requests, queue depth, and queue wait time.
- Bytes or messages sent/received, where throughput matters to the service.

For TCP, separate connection setup time from post-connect processing time. A connection can complete its handshake while requests still stall due to the application, target server, or database. For UDP, the application usually defines what constitutes a valid, successfully processed message; a successful socket send does not prove the datagram reached the destination or was processed.

### 2.2. TCP Metrics

TCP provides a connection-oriented byte stream, ordering guarantees, and retransmissions upon detected loss. These signals help observe those mechanisms:

| Signal | What to look for | Interpret cautiously |
|---|---|---|
| New and open connections | Connection creation rate, concurrent connections | Spikes may stem from real load, retries, or clients failing to reuse connections |
| Connect time and connect timeout rate | Ability to complete TCP handshakes | Increases can involve network paths, firewalls, backlogs, servers, or prior DNS steps |
| Connection resets and abnormal closes | Unexpected connection closures | Correlate which side closed, application timeouts, and logs at both ends |
| Retransmissions and duplicate ACKs | Signs TCP had to resend or saw duplicate data | Sustained rises may suggest packet loss or congestion; a single value is inconclusive |
| RTT and ACK wait times | Round-trip latency and peer responsiveness | Compare by region, endpoint, and time; high RTT alone does not prove packet loss |
| Sockets by state | ESTABLISHED, SYN-SENT, TIME-WAIT, and other states | Many sockets in one state may indicate abnormal lifecycle behavior or high load |
| Listen backlog and queue overflow errors | Capacity to accept new connections | Check accept rate, CPU load, and socket limit settings |

Metric names depend on OS, kernel, exporter, and tool version. Some Linux systems expose TCP counters via SNMP or tools such as `nstat`; do not assume every host exports identical metric names. Document sources, units, calculations, and versions in operational docs.

### 2.3. UDP Metrics

UDP sends independent datagrams with no transport handshake, ACK, or retransmission. Therefore, kernel and socket counters must be supplemented by application-generated metrics:

- Datagrams and bytes sent/received per second.
- Invalid datagrams, dropped datagrams, no-listening-socket errors, or receive queue overflows.
- Socket send/receive errors and application buffer-full counts.
- Datagram sizes, observable fragmentation rates, and size-related errors.
- If the application protocol uses sequence numbers or request IDs: missing, duplicate, out-of-order, or late messages, plus application-level retries.
- Application-layer response or acknowledgement rate, if the protocol is request/response.

Never interpret successful socket datagram sends as datagrams received by the remote machine. UDP does not confirm delivery itself. If the application needs delivery visibility, it must build replies, sequence numbers, timeouts, or acknowledgements and measure those mechanisms at the application layer.

### 2.4. Putting Metrics in Context

Useful metrics need just enough labels to narrow down scope. Valuable dimensions include service, environment, region, instance, protocol, operation, and outcome. Avoid using arbitrary IP addresses, ephemeral ports, request IDs, user IDs, or free-form error strings as metric labels: each new value creates a new time series, exploding cardinality and storage costs.

If you need per-client or per-request analysis, place those identifiers in access-controlled logs or traces. Metrics answer overall trends; logs and traces support individual case investigation.

## 3. Designing Structured Logs

Logs record discrete events that occurred. Good logs answer: what happened, where, when, for which request or connection, what the outcome was, and what to check next.

### 3.1. Fields to Include

A log entry typically needs a timestamp with timezone or UTC, severity level, service name, environment, instance, event name, outcome, duration, and correlation ID. For network activity, add protocol, operation, policy-approved peer address/port, socket or connection ID, byte count, message count, timeout, and error code.

Illustrative JSON log entry for a TCP connect timeout:

~~~json
{
  "timestamp": "2026-12-11T10:15:32.481Z",
  "level": "WARN",
  "service": "gateway",
  "instance": "gateway-03",
  "event": "tcp_connect_failed",
  "protocol": "tcp",
  "peer": "api.internal:443",
  "operation": "create_session",
  "duration_ms": 3000,
  "timeout_ms": 3000,
  "error_code": "connect_timeout",
  "request_id": "req-example-42"
}
~~~

This is a structural example, not a record from a real system. Request IDs tie related logs together; stable event names and error codes enable querying without parsing free-form prose. Never log payloads, tokens, cookies, secret keys, or sensitive personal data. Peer addresses and request IDs must also comply with organizational security, retention, and access-control policies.

### 3.2. Logging Events at the Right Granularity

Log meaningful milestones such as connection open/close, timeouts, resets, parse errors, dropped messages, queue full events, and significant state transitions. Avoid writing a log line for every packet on the normal hot path: high traffic generates massive log volume, drives up cost, and buries important entries. Packet capture is better suited for inspecting headers, TCP flags, sequence numbers, retransmissions, or individual datagrams; enable captures only within needed scope and duration.

Use log levels consistently:

- DEBUG: detailed diagnostics for targeted troubleshooting, usually disabled or sampled in routine operations.
- INFO: lifecycle milestones and normal events with operational value.
- WARN: anomalies that may self-recover or have not caused clear impact yet.
- ERROR: an important operation failed or data could not be processed.
- FATAL/CRITICAL: the process or component can no longer continue serving.

Do not log ERROR for every normal client disconnect, and do not downgrade data-loss errors to DEBUG. Distinguish intentional closes, client cancellations, policy timeouts, and unexpected failures.

### 3.3. Connecting Logs with Metrics and Traces

Metrics show when timeout rates spiked. From the dashboard, the on-call engineer selects the affected service and instance, then queries logs for the matching time window, operation, and error code. If tracing is available, trace IDs or request IDs allow following execution across services. Clock synchronization across hosts is essential: skewed timestamps can make event sequences appear out of order.

## 4. Creating Actionable Alerts

A good alert includes four components:

1. **Symptom:** what is abnormal, and which metric measures it?
2. **Impact:** which users, requests, or data flows could be affected?
3. **Threshold and duration:** at what level and for how long does it warrant intervention?
4. **Action:** which dashboard, log query, socket check, or packet capture should the responder examine first?

Prioritize alerts by service impact or SLOs. For example, rising request error rates and p99 latency on a critical service usually matter more than a minor uptick in a TCP counter without user impact. Alerts on protocol metrics should be corroborated with application-layer symptoms to reduce false alarms.

### 4.1. Choosing Thresholds and Time Windows

Thresholds should reflect baselines, SLOs, system capacity, and normal variance. For counters, measure rate of change over a window. For error rates, examine both numerator and denominator: 100% errors out of one request means something very different from 5% errors across thousands of requests. For histograms, track percentiles alongside sample volume. Use a sustained duration (`for`) to filter brief spikes, without making it so long that severe outages are detected late.

Illustrative Prometheus-style expression assuming the application exports the matching counters:

~~~promql
sum(rate(app_requests_total{result="error"}[5m]))
/
clamp_min(sum(rate(app_requests_total[5m])), 1)
~~~

This expression estimates the 5-minute request error ratio. Metric and label names are examples; replace them with real service metrics. A production rule also needs SLO-aligned thresholds, minimum traffic guards, and an appropriate sustained duration. Never copy a single threshold blindly across every service.

### 4.2. Suggested TCP and UDP Alert Groups

| Group | Combined signals | First investigation direction |
|---|---|---|
| TCP connection failures | Connect timeouts rising, connection success rate dropping | Check DNS if applicable, network path, firewall, listener, SYN backlog, and logs at both ends |
| TCP quality degradation | Retransmissions or RTT rising alongside p95/p99 latency | Compare across instances/regions; check packet loss, congestion, NICs, and routing |
| TCP resource exhaustion | Sockets, file descriptors, or queues near limits; accept errors rising | Check socket states, accept/close rates, OS limits, and connection leaks |
| UDP datagram loss/drops | Receive error/drop counters rising, messages reaching app dropping | Check receive buffers, socket read rate, MTU, packet captures, and receiver load |
| UDP missing app responses | App response/ACK rate dropping, sender timeouts rising | Correlate sender/receiver, sequence numbers, endpoints, queues, and retry logic |

An alert for lost UDP datagrams is only possible if there is a way to measure loss, such as application-layer sequence numbers or relevant drop counters. You cannot reliably infer dropped datagram counts solely from sent byte totals.

### 4.3. Severity Tiers and Notification Content

- **Page/on-call:** ongoing or imminent disruption requiring immediate responder action.
- **Ticket/warning:** trend needing investigation during business hours without waking on-call.
- **Dashboard only:** signals for analysis and planning with no immediate action needed.

Alert notifications should state the service, environment, region/instance, symptom, current value, threshold, window, dashboard link, and runbook. The runbook must list verification steps, commands/tools, blast-radius scoping, escalation conditions, and closure criteria. Avoid vague alerts like "TCP issue detected."

Group alerts sharing a common root cause to avoid paging hundreds of times during a regional network outage. Use inhibition or dependency rules if the alerting platform supports them, while keeping enough signal to assess blast radius.

## 5. Dashboards for Investigation

A network operations dashboard should progress from overview to detail:

1. **Service health:** request rate, error rate, p95/p99 latency, availability, or SLO burn.
2. **Connections:** new connections, active connections, connect latency, timeouts, and resets.
3. **TCP health:** RTT, retransmissions, socket states, and listener queues.
4. **UDP traffic:** datagrams/bytes sent and received, receive errors/drops, message sizes, and app-layer responses.
5. **Host resources:** CPU, memory, file descriptors, NIC drops/errors, and queue depth.
6. **Breakdowns:** by region, instance, protocol, operation, and normalized endpoint.

Charts must display clear units, time ranges, and shared dimension filters across panels. Place application metrics next to protocol metrics so responders can see whether rising retransmissions align with rising latency. Link logs and traces directly from panels where supported.

## 6. Investigation Workflow When an Alert Fires

Move from impact toward root cause, increasing detail step by step:

~~~mermaid
flowchart TD
    A[Alert received] --> B{Are users affected?}
    B -->|Yes| C[Identify service, region, instance, and timestamp]
    B -->|Unclear| D[Check SLO, request rate, and error rate]
    D --> C
    C --> E[Compare app metrics with TCP/UDP metrics]
    E --> F{Which layer shows stronger signals?}
    F -->|Application| G[Query logs and traces by request/operation]
    F -->|TCP| H[Check sockets, RTT, retransmissions, backlog]
    F -->|UDP| I[Check drops, buffers, sequences, and app responses]
    G --> J[Narrow root cause and remediate]
    H --> K[Targeted packet capture if needed]
    I --> K
    K --> J
    J --> L[Verify metrics recover and document incident]
~~~

Example: an alert fires for rising p99 latency alongside rising retransmissions in one region. First identify which requests are affected and since when. If only one instance is affected, compare its NIC, CPU, sockets, and network path against healthy instances. Use request-ID logs to pinpoint slow operations. If packet capture is needed, filter tightly by host/port and short duration to check retransmissions, duplicate ACKs, or response times. After remediation, confirm both network metrics and request experience return to baseline.

With UDP, suppose receive drop counters rise while the sender reports successful sends. Check socket read speed, receive buffer size, CPU load, and receiver queues. If the application uses sequence numbers, measure gaps and duplicates to quantify application-observed loss. Short simultaneous captures at sender and receiver can distinguish datagrams leaving the sender without reaching the receiver from datagrams arriving on the host but missed by the application.

## 7. Supporting Tools and Limitations of Each Source

- **Metrics backends and dashboards:** track long-term trends, rates, and percentiles.
- **Log search:** query events, errors, and context by request or instance.
- **ss:** inspect sockets, connection states, and selected TCP info on Linux.
- **nstat or netstat:** read OS-exposed network counters; names and support vary by platform.
- **ethtool:** inspect NIC properties and counters where supported by drivers.
- **tcpdump or Wireshark:** inspect packets for handshakes, TCP flags, retransmissions, sizes, and datagrams.

Every source has limits. Kernel counters are typically host- or network-namespace-wide aggregates and do not tie to an individual request. Logs capture only what the application chose to emit. Packet captures observe only traffic passing the capture point and can drop packets if the machine is overloaded or the wrong interface is captured. Correlate multiple sources, state observation points explicitly, and avoid drawing conclusions beyond the evidence.

When running packet captures, restrict interface, host/port, and duration; protect capture files because headers or payloads may hold sensitive data. Prefer header-only captures when diagnosing TCP/UDP behavior alone, restrict access permissions, and purge files per retention policy.

## 8. Minimal Configuration and Operations Examples

A TCP service can start with these metrics:

~~~text
app_requests_total{service, operation, result}
app_request_duration_seconds{service, operation}
tcp_connections_open{service, instance}
tcp_connect_failures_total{service, instance, reason}
tcp_retransmissions_total{instance}
tcp_rtt_seconds{service, instance}
~~~

A UDP service can start with:

~~~text
udp_datagrams_received_total{service, instance}
udp_datagrams_sent_total{service, instance}
udp_receive_errors_total{service, instance, reason}
udp_receive_queue_drops_total{instance}
app_messages_processed_total{service, operation, result}
app_message_sequence_gaps_total{service, stream}
app_response_timeout_total{service, operation}
~~~

These are suggested metric names, not mandatory standards. Follow your system's naming conventions and clearly document counter/gauge/histogram types, units, labels, and collection points. Never attach unbounded labels such as request IDs to these metrics.

Before putting alerts on call, test them with realistic traffic or controlled simulations: trigger a timeout, ramp load, fill a test queue, or inject observable errors; verify that metrics shift, logs carry required fields, alerts fire accurately, and runbooks guide responders to useful checks. Afterward, track false positives, missed alerts, and detection latency to tune thresholds.

## 9. Common Design Mistakes

- **Monitoring only CPU and memory:** misses connect timeouts, socket exhaustion, full queues, or UDP drops.
- **Looking only at cumulative counters:** a high total retransmission count after days of uptime does not indicate an active incident; look at rates and ratios.
- **Alerting on a single protocol metric:** a slight retransmission bump or sockets in TIME-WAIT does not prove service degradation on its own.
- **Not measuring at the application layer:** successful UDP sends do not prove datagrams were processed; successful TCP connects do not prove requests succeeded.
- **Logging without correlation IDs:** makes it hard to tie events across components or trace a specific request.
- **Putting high-cardinality data into labels:** explodes time-series counts and drives up costs.
- **Alerts without runbooks or owners:** responders know something failed without knowing where to start.
- **Overly broad or long-lived packet captures:** increases cost and data exposure risk.

## 10. Pre-Operations Checklist

- [ ] Application-layer request/message rate, error rate, and latency metrics exist.
- [ ] Protocol-appropriate metrics exist: connect/reset/retransmission/socket for TCP; datagram/drop/buffer and application-layer signals for UDP.
- [ ] Counters are evaluated as rates; latencies are observed with histograms and percentiles.
- [ ] Label cardinality is bounded; metrics have explicit units and definitions.
- [ ] Logs include timestamp, service, instance, event, result, duration, and correlation ID where appropriate.
- [ ] Logs exclude payloads or secrets outside policy.
- [ ] Every critical alert defines impact, threshold, sustained window, owner, dashboard, and runbook.
- [ ] Alerts are tested and include deduplication and false-positive controls.
- [ ] An investigation workflow combines dashboards, logs, socket stats, and targeted packet captures.
- [ ] Access controls and retention limits are defined for logs, traces, and packet captures.

## Conclusion

Effective observability starts from operational questions and user experience. Metrics show trends and severity, logs supply events with context, and alerts deliver critical signals to accountable responders with clear next steps. For TCP, monitor connections, RTT, retransmissions, sockets, and queues; for UDP, monitor datagrams, drops, buffers, and add application-layer acknowledgements when business logic demands them. Combining these signal layers lets operations teams detect incidents early, isolate root causes with evidence, and verify recovery.
