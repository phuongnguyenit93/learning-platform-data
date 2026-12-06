# Defining Latency Targets, Error Rates, and Incident Response Procedures

## Lesson Objectives

An RSocket service can maintain many active connections while users miss responses on time, streams lag behind, or requests fail. To operate responsibly, teams must define what counts as good service, which thresholds trigger alerts, and who acts when quality degrades.

After this lesson, you will be able to:

- Choose Service Level Indicators (SLIs) reflecting actual client experience.
- Define Service Level Objectives (SLOs) for latency, error rates, and availability.
- Compute error budgets and error budget consumption speeds (burn rates).
- Design multi-window alerts rather than relying solely on CPU thresholds or brief spikes.
- Distinguish targets for request-response, fire-and-forget, request-stream, and request-channel.
- Organize incident response with clear roles, severities, communication channels, and runbooks.
- Mitigate impact first, find root causes while stabilized, and verify recovery using SLIs.
- Write blameless postmortems and convert lessons into owned action items.

## SLI, SLO, and SLA

These three concepts go together but carry distinct meanings:

| Concept | Meaning | Example |
|---|---|---|
| SLI (Service Level Indicator) | Metric measuring actual user-perceived quality | Share of valid requests completing successfully within 200 ms |
| SLO (Service Level Objective) | Internal target for an SLI over a time window | 99.9% of eligible requests complete successfully within 200 ms over 30 days |
| SLA (Service Level Agreement) | Customer-facing commitment, potentially with penalties or service credits | Contract stipulating minimum monthly availability |

SLOs guide engineering decisions and reliability prioritization. SLAs are external commitments with commercial/legal consequences. Never rely on an SLA number as the sole operational target if it is too coarse to catch degradation early.

~~~mermaid
flowchart TD
    A[User experience] --> B[SLI: measure quality]
    B --> C[SLO: set windowed target]
    C --> D[Error budget]
    D --> E{Enough budget remaining?}
    E -->|Yes| F[Continue controlled changes]
    E -->|Low or exhausted| G[Prioritize reliability and reduce risk]
~~~

A good SLI needs an unambiguous measurement definition: which events count, start/end timestamps, the denominator, any exclusions from the denominator, and the authoritative data source. If two dashboards compute the same SLI with different denominators, operations cannot use them for consistent decisions.

## Defining SLIs for RSocket

RSocket has multiple interaction models and long-lived streams. Therefore, do not apply a single latency metric across every interaction type.

| Interaction | Appropriate Latency SLI | Appropriate Outcome SLI |
|---|---|---|
| Request-response | Time from server receiving request to response completion; cross-check with client end-to-end latency | Share of requests completing successfully |
| Fire-and-forget | Time for server to accept or persist command, if measurable | Share of commands accepted/processed per application contract |
| Request-stream | Time-to-first-item and inter-event latency/freshness | Share of streams established successfully; share of events arriving on time |
| Request-channel | Per-message response time or time-to-first-response; channel duration is a separate lifecycle metric | Share of messages processed/acknowledged per contract |

### Request-Response Latency

Define an eligible request as one received by the server on the measured route whose outcome can be determined. Measure:

- Client end-to-end: from when the client sends the request until receiving the response/error.
- Server duration: from when the server starts handling the request until the handler finishes.
- Dependency duration: time spent calling databases or external services inside the handler.

Client latency and server latency answer different questions. If clients see 500 ms while the server handler takes only 30 ms, investigate transport, proxies, client queues, or encode/decode overhead. If both are high, server-side traces pinpoint the slow step.

### Stream Latency and Freshness

A request-stream may remain open for hours. Using total stream duration as a latency SLO creates a meaningless metric: the healthier and longer-lived a stream is, the higher its duration climbs.

Instead, measure:

- Time-to-first-item: time from stream request acceptance to the first emitted event.
- Inter-event delay: gap between consecutive events if the application requires a steady update cadence.
- Data freshness: age of data when the client receives it, usually derived from event or source timestamps.
- Stream termination rate: rate at which streams end abnormally or get reset.

A stream can keep its connection healthy while emitting no fresh updates. When business logic demands real-time updates, freshness matters more than whether the socket stays open.

### Fire-and-Forget Requires an Explicit Measurement Contract

Fire-and-forget returns no business response to the requester. Publisher completion on the sender does not prove the command was durably saved or successfully processed.

To set an SLO for fire-and-forget, measure a milestone the server can verify:

- Command received by the handler.
- Command persisted to a durable queue/database.
- Command processed to completion.

Pick the milestone matching your contract. To prove durable acceptance, the application needs a separate acknowledgement, receipt, outbox, or queryable command status.

## Defining Latency and Error-Rate SLOs

A practical SLO template for a request-response route:

> Over a 30-day window, at least 99.9% of eligible requests to route `inventory.lookup` must complete successfully within 200 ms.

This definition combines success and latency into a single good event:

- Denominator: all eligible requests received by the server.
- Numerator: requests that succeed with duration at or below 200 ms.
- Failed requests, timeouts, and successful requests exceeding 200 ms are all bad events.

You can define a separate error-rate SLO:

> The ratio of requests ending in application or system errors must not exceed 0.1% over 30 days.

Error definitions must stay consistent. For example, client-input validation errors can be classified separately from server errors. However, never exclude errors simply because they are hard to fix or worsen the SLO. If an error prevents users from completing their intended action, decide inclusion based on user experience and service contracts.

### Ratio SLI Example

For a 99.9% SLO, compute the SLI as:

~~~text
SLI = (Good events / Eligible events) x 100%
~~~

Where a good event is a successful request within the defined latency threshold.

~~~text
Error budget ratio = 1 - 0.999 = 0.001 = 0.1%
~~~

With 1,000,000 eligible requests in the window, the budget permits at most 1,000 bad events. This is an event-ratio budget over the window, not a promise that every hour gets a fixed allowance of errors.

### Starter Target Examples

The numbers below are conversation starters only; tune them with load data, user expectations, and product commitments.

| SLI | Example 30-Day SLO | Notes |
|---|---:|---|
| Request-response success within 200 ms | 99.9% | Counts both errors and slow requests as bad events |
| Request-response error rate | At most 0.1% | Classify errors per contract |
| Stream time-to-first-item within 500 ms | 99.5% | Measured per stream route |
| Event freshness under 2 seconds | 99% of events | Suited to state update feeds |
| Command durably accepted within 300 ms | 99.9% | Use only when a post-commit receipt exists |

Do not apply the same 200 ms threshold to every route. A cache-read route, a fan-out aggregation route, and a reporting route have different profiles. Set targets according to business criticality and required client experience.

## Choosing Denominators and Classifying Errors

An SLI becomes misleading if the denominator is carelessly defined.

| Case | Decision Required |
|---|---|
| Server receives request and returns 5xx equivalent | Usually counted as a bad event |
| Handler timeout | Counted as a bad event if the user does not receive a timely result |
| Request rejected by service quota | Usually a bad event for the service's SLO |
| Client sends nonexistent route | May be classified as a client/contract error; document explicitly whether it counts toward the SLO |
| Client cancels request before server processes it | Define per contract; track cancellations separately |
| Client network drops before server receives request | Absent from server-side denominator; use client-side SLI if end-to-end experience must include this |
| Test/health-check requests | Exclude only if explicitly specified, and never use synthetic health checks to dilute real traffic |

For user-experience SLOs, client-side SLIs typically paint a fuller picture than server-side SLIs. You can track both: client SLIs as the user target, server SLIs to isolate service responsibility.

## Error Budgets and Burn Rates

The error budget is the share of bad events allowed during the SLO window.

With a 99.9% SLO, the error budget ratio is 0.1%. Once a service consumes its full budget, the team has missed that window's reliability objective.

Burn rate measures how fast budget is being consumed relative to the sustainable rate:

~~~text
Burn rate = Observed error ratio / Allowed error ratio
~~~

Example:

- A 99.9% SLO permits a 0.1% error ratio.
- Observed error ratio in a window is 0.5%.
- Burn rate is 0.5% / 0.1% = 5x.

If this rate persists, the service burns its error budget five times faster than the window allows.

### Budget Calculation Example

Suppose there are 10 million eligible requests over 30 days:

| Item | Value |
|---|---:|
| SLO | 99.9% |
| Error budget ratio | 0.1% |
| Eligible events | 10,000,000 |
| Max bad events in budget | 10,000 |
| Observed bad events | 2,000 |
| Budget consumed | 20% |

Do not look solely at remaining budget. Watch recent consumption speed: 2,000 errors spread evenly across a month differ drastically from 2,000 errors occurring in 10 minutes.

## Multi-Window Burn-Rate Alerting

Alerting on raw error rates alone generates false positives during low traffic or brief spikes. Burn-rate alerting combines:

- A long window to confirm significant budget consumption.
- A short window to confirm the problem is still active.
- A burn-rate threshold to determine urgency.

The Google SRE Workbook provides sample configurations for a 99.9% SLO, such as:

| Alert Level | Long Window | Short Window | Sample Burn Rate | Meaning |
|---|---:|---:|---:|---|
| Page | 1 hour | 5 minutes | 14.4x | Rapid consumption; page on-call immediately |
| Page | 6 hours | 30 minutes | 6x | Sustained ongoing degradation |
| Ticket | 3 days | 6 hours | 1x | Long-term issue to investigate via normal workflow |

These are starting points, not universal thresholds for every service. Adjust for SLO window length, traffic volume, criticality, and on-call staffing.

### Illustrative PromQL

Suppose instrumentation exports:

- `rsocket_server_requests_total{outcome="success"}` and `rsocket_server_requests_total{outcome="error"}` (two distinct tag values)
- `rsocket_server_request_duration_seconds_bucket{route="..."}`

5-minute error ratio:

~~~promql
sum(rate(rsocket_server_requests_total{outcome="error"}[5m]))
/
sum(rate(rsocket_server_requests_total[5m]))
~~~

Request rate:

~~~promql
sum(rate(rsocket_server_requests_total[5m]))
~~~

p95 latency by route from a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(rsocket_server_request_duration_seconds_bucket[5m])
  )
)
~~~

For a good-event-ratio latency SLO, count successful requests under the threshold bucket. For instance, with a 0.2-second threshold:

~~~promql
sum(rate(rsocket_server_request_duration_seconds_bucket{le="0.2",outcome="success"}[5m]))
/
sum(rate(rsocket_server_requests_total[5m]))
~~~

Metric and tag names in these queries are illustrative. Check actual names in your registry/Prometheus; Micrometer may normalize names and units on export. If the histogram lacks a bucket matching your threshold, configure appropriate buckets before adopting this SLI.

Never average per-instance p95 values to estimate cluster-wide p95. For Prometheus histograms, sum buckets across the dimensions you want to keep before calling `histogram_quantile`.

### Sample Alert Rule

Example 14.4x burn-rate expression across both 1-hour and 5-minute windows:

~~~yaml
groups:
  - name: rsocket-slo
    rules:
      - alert: RSocketHighErrorBudgetBurn
        expr: |
          (
            (
              sum(rate(rsocket_server_requests_total{outcome="error"}[1h]))
              /
              sum(rate(rsocket_server_requests_total[1h]))
            ) > (14.4 * 0.001)
          )
          and
          (
            (
              sum(rate(rsocket_server_requests_total{outcome="error"}[5m]))
              /
              sum(rate(rsocket_server_requests_total[5m]))
            ) > (14.4 * 0.001)
          )
        for: 2m
        labels:
          severity: page
        annotations:
          summary: "RSocket is burning its error budget rapidly"
          description: "Error ratio is above the 14.4x burn-rate threshold."
~~~

This rule is illustrative only. Add minimum traffic guards, handle zero denominators, group by appropriate service/route labels, and test alerts in staging before paging production. For SLOs other than 99.9%, recalculate thresholds from that target's error budget ratio.

## RSocket SLO Dashboard

A dashboard serving both on-call engineers and service owners should include these panels:

| Panel | Contents |
|---|---|
| SLO status | Current SLI, target, and distance to SLO |
| Error budget | Remaining budget and consumed share in the window |
| Burn rate | Burn rate across 5m, 1h, 6h, and 24h windows |
| Latency | p50/p95/p99 by route and interaction model |
| Success/error | Request rate, error ratio, and error breakdown |
| Streams | Active streams, time-to-first-item, event freshness, cancellations |
| Connections | Open connections, connects/disconnects, and resumes |
| Saturation | CPU, heap, direct memory, GC pauses, event-loop pending tasks |
| Dependencies | Latency, errors, retries, and pool wait times of databases/dependencies |

Place SLI panels at the top. CPU, heap, or connection counts are diagnostic signals, not substitutes for user targets. A service with low CPU can still violate its latency SLO due to slow databases or network congestion.

## Classifying Incident Severity

Severity must reflect user impact and blast radius, not merely a single technical metric.

| Level | Impact | RSocket Example | Action |
|---|---|---|---|
| SEV-1 | Widespread outage or severe data/security risk | Most routes unreachable; critical commands lost or misprocessed | Activate incident command, page immediately, continuous updates |
| SEV-2 | Major degradation in critical functionality or customer segment | p99 far exceeds SLO, high error rate on payment/order routes | Page on-call and dependency owners, urgent mitigation |
| SEV-3 | Limited impact with workaround | A secondary route is slow or one region sees errors | Open incident/ticket, handle during business hours or per SLA |
| SEV-4 | Minor issue with no material user impact | Isolated metric anomaly, early capacity warning | Log and address via backlog |

Each organization must define response times, who can declare severity, and escalation/de-escalation criteria. If an incident impacts security or data integrity, do not classify it low merely because a small fraction of requests was affected.

## Incident Response Procedure

~~~mermaid
flowchart TD
    A[Alert or user report] --> B[Confirm and triage]
    B --> C[Declare incident, assign roles]
    C --> D[Assess scope and timeline]
    D --> E[Mitigate: reduce impact]
    E --> F{Has SLI recovered stably?}
    F -->|No| E
    F -->|Yes| G[Recover and monitor]
    G --> H[Resolve incident]
    H --> I[Postmortem and action items]
~~~

### 1. Detection and Verification

- Check whether the alert reflects a real SLI breach or a telemetry flaw.
- Identify affected routes, interaction models, regions, tenants, or versions.
- Compare client latency against server handler latency.
- Check error ratio, burn rate, and minimum traffic.
- Find the start time and most recent deployment changes.

Do not spend time debating root causes before establishing scope and impact.

### 2. Declare Incident and Assign Roles

An incident can use these roles:

| Role | Responsibility |
|---|---|
| Incident Commander (IC) | Coordinates, prioritizes, delegates, sets severity, and closes the incident |
| Operations/Tech Lead | Leads technical investigation, selects mitigations, monitors SLIs |
| Communications Lead | Provides status updates to customers, support, and stakeholders |
| Scribe | Records timeline, decisions, evidence, and action items |
| Subject Matter Expert | Deep expertise in RSocket, databases, networking, security, or dependencies |

In small incidents, one person may wear multiple hats. For SEV-1/SEV-2, separating roles keeps investigators from simultaneously fixing systems and managing communications.

### 3. Impact Assessment

Answer quickly:

- Who is affected: all customers, one tenant, one region, or one client type?
- Which capabilities are affected: request-response, stream, channel, or fire-and-forget?
- How many requests, streams, or commands are impacted?
- Is there risk of lost, duplicated, or corrupted data?
- How fast are the SLO and error budget burning?
- Were there recent changes to code, config, certificates, routing, or dependencies?

Record detection time, start time, change timestamps, and data sources.

### 4. Mitigate Before Fixing Root Cause

Prioritize actions that reduce impact quickly and are reversible:

- Roll back a just-deployed release or config if strongly correlated.
- Lower admission/concurrency for overloaded routes.
- Temporarily disable non-essential features or failing routes.
- Cap payload sizes and producer rates to protect consumers.
- Shift traffic to healthy instances/regions if architecture permits.
- Open circuit breakers or bulkheads for failing dependencies.
- Increase timeouts only after understanding side effects; longer timeouts hold streams and resources longer.
- Temporarily curb load-amplifying retries or tune backoff/jitter.
- Serve fallbacks/cached responses when business rules allow.
- Protect commands with idempotency keys if replaying after errors.

Never purge queues or mass-reset sessions without knowing where data resides. RSocket resumption helps continue sessions under suitable conditions, yet does not replace durable queues or event logs. When restarts are necessary, drain connections cleanly and ensure clients have reconnect/replay policies.

### 5. Recovery and Verification

After mitigation:

- Confirm error ratios and latency return within thresholds.
- Watch burn rates across both short and long windows.
- Check that active streams, connections, and queue depths fall back to normal levels.
- Confirm dependencies recovered and retries stopped climbing.
- Verify data integrity: unprocessed commands, duplicate events, sequence gaps, or outbox backlogs.
- Monitor long enough to catch regressions before resolving.

Do not close an incident just because an alert auto-cleared for a few minutes. Confirm sustained SLI recovery and backlog clearance.

## RSocket Response Runbooks

A solid runbook specifies concrete actions, dashboards to open, safe commands, and stop conditions. The table below is a starting template; fill in your environment's service names, owners, dashboards, and real commands.

| Symptom | First Checks | Candidate Mitigations |
|---|---|---|
| Request-response p99 spikes | Client/server duration, route, dependency spans | Roll back, cap concurrency, fallback |
| Error rate jumps after deploy | Release markers, exception groups, new routes | Roll back version or config |
| Streams stop emitting events | Time-to-first-item, source lag, subscription state | Restore producer, replay from cursor |
| Mass connection resets | TCP/WebSocket close codes, proxy, certs, server restarts | Fix proxy/certs, shift traffic |
| Resume failures spike | Session retention, resume buffer, process restarts | Reconnect and recover from durable cursor |
| Queue/outbox backlog grows | Publish rate, consumer lag, downstream health | Lower admission, scale consumers within capacity |
| Memory/direct buffer climbs | Heap, direct memory, connection/stream counts | Bound streams/payloads, check leaks, controlled rollout |
| Dependency timeouts | Pool wait time, remote p95/p99, circuit breakers | Bulkhead, cache/fallback, reduce retries |

### When Latency SLO Is Breached

1. Open the SLO dashboard and identify which route/interaction is breaching.
2. Compare client end-to-end latency with server duration.
3. Inspect sample traces to tell whether the handler or a dependency is slow.
4. Check release/configuration markers.
5. If a correlated change exists, evaluate rolling back.
6. If a dependency is slow, apply bulkheads/circuit breakers and cap concurrency.
7. Monitor burn rates until stable.

### When Error Rate Rises

1. Group errors across transport, setup, decode, authorization, application, and dependency layers.
2. Check whether errors concentrate on one route or one client version.
3. Determine whether errors leave commands partially processed or with unknown outcomes.
4. Shed load or roll back if caused by a release/config change.
5. For commands with unknown outcomes, look up status by command ID before retrying.
6. Check outbox/inbox, duplicates, and event sequences after recovery.

### When Streams or Connections Surge Abnormally

1. Compare active streams against connection counts and traffic.
2. Inspect stream durations, cancellations, and time-to-first-item.
3. Look for clients failing to cancel subscriptions or failing to read data.
4. Check event-loop pending tasks, direct memory, and buffers.
5. Cap streams/connections per tenant or client if necessary.
6. Use drain/graceful close so clients reconnect cleanly.

## Incident Communication

Status updates should be brief, consistent, and impact-focused.

Internal update template:

~~~text
Incident: RSocket inventory latency
Severity: SEV-2
Status: Investigating / Mitigating / Monitoring / Resolved
Started: 10:05 UTC
Impact: 18% of inventory.lookup requests in region A exceed 200 ms
Current evidence: Server handler p95 steady; pricing dependency p99 elevated
Mitigation: Enabled bulkhead and fallback cache
Next update: 10:20 UTC
Owner: Incident Commander
~~~

Customer notice template:

~~~text
We are investigating elevated response times for inventory queries in some regions.
Some requests may take longer than usual or require retrying.
Recorded inventory data has not been impacted based on current checks.
We are applying mitigations and will update as soon as more details are confirmed.
~~~

Make claims about data integrity or impact scope only when backed by evidence. Never publish unverified root-cause guesses as final conclusions.

## Blameless Postmortems

Once the incident is resolved, hold a postmortem to uncover the systemic conditions that allowed the failure and why detection/mitigation was not fast enough.

A postmortem should cover:

1. **Summary:** what happened and who was impacted.
2. **Impact:** affected request counts, duration, regions, tenants, data, or revenue.
3. **Detection:** which alert fired, whether it lagged, or what signals were missing.
4. **Timeline:** detection, declaration, mitigation, recovery, and resolution timestamps.
5. **Contributing factors:** code, configuration, capacity, dependencies, processes, or missing guardrails.
6. **What went well:** mechanisms that helped limit impact.
7. **What made it harder:** missing signals, unclear ownership, outdated runbooks.
8. **Action items:** concrete steps, owners, due dates, and verification methods.

Avoid writing "operator forgot to check" as a root cause. Ask why the process, tooling, or design allowed a single mistake to cause wide impact. For example: "A route could open unbounded streams because no per-tenant quota existed" describes an improvable systemic condition.

Good action items have verifiable outcomes, such as:

- Add a time-to-first-item SLI for the event stream route.
- Add 1h/5m and 6h/30m burn-rate alerts.
- Enforce per-tenant active stream limits.
- Add reconnect and replay tests after server restarts.
- Add release markers to latency dashboards.
- Update runbooks to inspect outbox backlogs and unknown-outcome commands.

## Incident Drills and Process Verification

Do not wait for a production outage to test runbooks. Run game days or chaos exercises in test/staging environments:

| Scenario | Outcome to Verify |
|---|---|
| Dependency latency spike | SLO alert fires; bulkhead/fallback limits impact |
| Server restart | Clients reconnect, resume, or replay per design |
| Expired certificate / bad chain | Alert catches issue; runbook isolates TLS failure |
| One route returns elevated errors | Dashboard distinguishes route and error type |
| Slow stream consumer | Backpressure/limits engage; memory does not grow unboundedly |
| Outbox publisher stalls | Backlog detected; zero events lost |
| Release causes regression | Release marker and burn-rate alert trigger early rollback |

After drills, record Mean Time to Detect (MTTD), Time to Mitigate (TTM), and Mean Time to Recover (MTTR) to identify improvements. Never use MTTR to evaluate individuals; use it to evaluate system and process capability.

## SLO and Incident Response Checklist

### SLO

1. Do SLIs reflect actual client experience?
2. Are denominators and good events clearly defined?
3. Do request-response, stream, and fire-and-forget have tailored SLIs?
4. Are latency thresholds grounded in data and business needs?
5. Is error classification consistent across client and server?
6. Have SLO windows and error budgets been published to owners?
7. Do histograms have buckets matching latency objectives?
8. Are dashboards broken down by route, interaction, and region with bounded cardinality?

### Incident Response

1. Are alerts actionable and paired with runbooks?
2. Are severities and declaration authorities clear?
3. Can Incident Commander, Tech Lead, and Communications Lead be assigned?
4. Are there steps for impact assessment and data verification?
5. Are mitigations reversible without dropping commands/events?
6. Do client retries enforce backoff/jitter and idempotency?
7. Are recovery verification criteria required before resolving?
8. Do postmortems assign owners and due dates to action items?
9. Have runbooks been rehearsed recently?

SLOs turn RSocket quality into measurable, manageable targets. Error budgets balance release velocity with reliability; burn-rate alerts detect rapid budget depletion early. During incidents, prioritize assessing impact, assigning clear roles, mitigating user pain, and verifying SLI recovery. Postmortems and game days convert incidents into concrete improvements to architecture, telemetry, and operational processes.

## References

- [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/)
- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [Google SRE Book: Being On-Call](https://sre.google/sre-book/being-on-call/)
- [Google SRE Book: Managing Incidents](https://sre.google/sre-book/managing-incidents/)
- [Google SRE Book: Postmortem Culture](https://sre.google/sre-book/postmortem-culture/)
- [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus: Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [OpenTelemetry: Semantic conventions for RPC metrics](https://opentelemetry.io/docs/specs/semconv/rpc/rpc-metrics/)
- [Spring Boot: Metrics and Micrometer](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
