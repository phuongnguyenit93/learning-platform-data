# Defining Operational Questions to Answer with Observability Data

A system may emit thousands of metrics, logs, and traces while on-call engineers still do not know why users cannot complete a transaction. A dashboard may be colorful yet fail to answer which requests are failing, which release introduced the errors, which dependency is causing slowness, or whether a rollout should continue. The problem often starts with collecting data before defining the operational questions that need to be answered.

Observability is the ability to infer the internal state of a system from the signals it emits. In operations, the value of observability lies in helping the team answer specific questions: is the service meeting user needs, what changed, which component is causing the impact, what is the blast radius, what action is needed, and what evidence confirms recovery.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, defining operational questions to answer with observability data is the foundation for preparing dashboards, alerts, runbooks, and on-call handoff before production. The module focuses on ownership, SLI/SLO, system capacity, alerting, and incident response; therefore, every signal needs to be tied to an operational decision or action. The Operational Readiness Review (ORR) must confirm that the team can observe critical behavior, detect degradation early enough, investigate by scope, and prove recovery state.

## 1. Start from Questions, Not from Dashboards

Before choosing tools or creating metrics, describe the decision that the operator needs to make. A good question has a subject, scope, time window, and desired outcome.

Examples:

- Is the service completing user requests within SLO?
- Are errors increasing across the entire service or only for a single endpoint, region, or tenant group?
- Did the new version increase p99 latency or the failed transaction rate?
- Are slow requests waiting on the database, an HTTP provider, a queue, or an internal lock?
- Are consumers processing messages faster than the message arrival rate?
- Does the database still have enough connections, CPU, I/O, and storage capacity to handle peak traffic?
- Which certificates, tokens, or secrets are expiring soon, and which workloads depend on them?
- After recovering a dependency, have the backlog and business data returned to the correct state?
- Can the on-call engineer identify the owner and runbook for this signal?

A vague question like "is the system healthy?" is usually insufficient to define telemetry. Break it down into verifiable questions, for example: "Is the order creation API completing at least the committed percentage of valid requests, with p99 latency below the threshold over the last 5 minutes?"

### 1.1. Template for Describing an Operational Question

For each question, record the following components:

| Component | Question to Define |
|---|---|
| Decision/question | What does the operator need to know or decide? |
| Subject | Which service, operation, dependency, job, queue, or resource? |
| Scope | Which environment, region, zone, tenant, version, or cohort? |
| Time | Is real-time, windowed, scheduled, or transaction-lifecycle data needed? |
| Signal | Which metric, log, trace, event, profile, or state data can answer it? |
| Definition | What are the formula, unit, filter conditions, and semantics of the signal? |
| Threshold/context | When is the value concerning, and which baseline/SLO is it compared against? |
| Action | If the answer is bad, what does the on-call engineer need to do? |
| Owner | Who is responsible and who is in the escalation path? |
| Evidence | Which dashboard, query, trace, or test proves the conclusion? |

If an action or responsible owner cannot be identified, the signal may only be reference data rather than a useful operational alert.

### 1.2. Distinguish Detection, Diagnosis, and Verification Questions

- **Detect:** Is there a problem? Are users impacted?
- **Scope:** Which service, operation, region, or cohort is affected?
- **Diagnose:** Which component or change is likely causing the problem?
- **Decide:** Do we need to pause rollout, shed load, fail over, or escalate?
- **Verify:** After the action, have the SLI, data, and backlog recovered?

An aggregated metric can detect errors but is not enough for diagnosis. A trace can help diagnose a single request but does not by itself prove the entire service meets its SLO. Signals must be combined by purpose.

## 2. Build a Question Catalog Across the Service Lifecycle

Observability questions evolve across development and operations phases. Maintain a lifecycle-based catalog rather than creating just one generic dashboard.

### 2.1. Before Release

- Which services and dependencies have been instrumented?
- Which SLIs/SLOs will be used to evaluate readiness?
- What are the baseline throughput, latency, error rate, and saturation?
- Can canary traffic be distinguished from the stable cohort?
- Do migrations, rollouts, and rollbacks emit events or version markers for traceability?
- Do alerts and dashboards work in a production-like environment?
- Does the telemetry pipeline have sufficient capacity, retention, and access permissions?

### 2.2. During Normal Operations

- Are users receiving correct and timely results?
- What is the current status of the SLO and error budget?
- Have traffic, workload mix, and data changed compared to the baseline?
- Do resources still have headroom for peaks and autoscaling?
- Are queues, replication, and background jobs keeping up?
- Are any dependencies or certificates approaching a risk state?

### 2.3. During an Incident

- When did the incident start, and what was the first signal?
- Which requests or workflows are impacted?
- What is the scope by region, tenant, version, and dependency?
- Are errors occurring at the network, TLS, authentication, application, or data layer?
- What changes occurred right before the signal degraded?
- Are any workarounds or mitigations active?
- Did the action just taken improve the SLI?

### 2.4. Post-Incident and During Continuous Improvement

- How long did it take the team to detect and confirm the incident?
- How long did it take to isolate the scope and recover?
- Which signals arrived late, were missing, or caused noise?
- Was any part of the impact not captured by telemetry?
- Which alerts did not lead to action or lacked an owner?
- Does the runbook contain enough evidence for another on-call engineer to repeat the investigation?
- What instrumentation additions, SLI changes, or retention adjustments are needed?

## 3. Prioritize Questions by Criticality

Not every question needs to be answered in seconds. Classify them by impact, deadline, and associated decision.

| Priority Group | Examples | Expectation |
|---|---|---|
| Critical/user-impacting | Incorrect transactions, data loss, essential API down | Fast detection, alert with clear escalation and runbook |
| SLO guardrail | Success rate, latency, freshness, or completion | Continuous tracking by SLO window and burn rate |
| Capacity/protection | Connection pool, CPU, queue, storage, and quota | Detect before headroom is exhausted |
| Security/operational risk | Abnormal access denied, secret expiry, audit gap | Has owner and handling process by risk level |
| Diagnostic | Slow query, lock contention, retry path | Queried during investigation, not necessarily alerted directly |
| Planning/trend | Growth, seasonality, cost, and capacity forecast | Aggregated daily/weekly/monthly |

Prioritization should be based on impact and actionability. A metric can be technically interesting yet not need an alert if no decision changes when it fluctuates.

## 4. Translate Questions into Appropriate Signals

Telemetry types complement one another. Choose the signal type based on the question to answer and the required level of detail.

### 4.1. Metrics — Trends and Magnitude

Metrics are structured measurements over time, usually aggregated into time series. They are well suited to answer:

- How many requests arrive or complete per second?
- How are error rates and latency changing?
- How many connections are active or pending?
- Are queue depth, oldest age, and consumer lag increasing?
- Do CPU, memory, disk, and network still have headroom?

Common metric types:

| Type | Meaning | Examples |
|---|---|---|
| Counter | Monotonically increasing value per event; use rate/delta for analysis | `http_requests_total`, `db_errors_total` |
| Gauge | Value that can increase or decrease | `active_connections`, `queue_depth`, `memory_used_bytes` |
| Histogram | Distribution of observations across buckets/count/sum | Request duration, query duration, payload size |
| Summary | Quantiles calculated at the instrumentation point per library semantics | Local latency quantiles |

For latency, histograms are generally more suitable for aggregating percentiles across multiple instances than pre-calculated quantiles, depending on the metrics system. Verify how the backend handles buckets, histogram schemas, and queries before using them as SLIs.

### 4.2. Logs — Events and Detailed Context

Logs are suited to answer:

- At which step did a specific request fail?
- Why did validation or authorization reject a request?
- Which status/error code did a dependency return?
- Which records did a migration or background job process?
- When was a configuration change loaded?

Prefer structured logs with timestamp, severity, service, environment, version, operation, trace ID, request/correlation ID, and error classification. Avoid logging full payloads or secrets. A log line should aid investigation without exposing sensitive data.

### 4.3. Traces — Request Paths

A distributed trace shows which services/spans a request or workflow passes through, how long each step takes, and where errors occur. Traces are suited to answer:

- Is the request slow because of the gateway, application, database, or provider?
- How many times does an operation call a dependency?
- Are there retries, fan-outs, or queue waits?
- How does an asynchronous workflow link producer and consumer?

Traces are not a complete statistical sample if sampling is enabled. Use metrics to detect overall trends and traces to investigate specific paths. For rare errors or high latency, tail sampling or error-retention rules can be used depending on backend capabilities.

### 4.4. Events — Changes and Timelines

Events help answer "what changed and when did it happen?". Examples:

- Release started/finished, traffic stage changed.
- Feature flag toggled on/off.
- Config revision loaded.
- Database failover or schema migration started.
- Certificate/secret rotated.
- Autoscaler scaled replicas up/down.
- Incident started, mitigation applied, and recovery confirmed.

Placing events onto the same timeline as metrics/logs/traces helps identify correlation. Temporal correlation is evidence for investigation, but it does not by itself prove causation.

### 4.5. Profiles — Where Resources Are Consumed in Code

Profiling helps answer which functions, call paths, or allocation types consume CPU/memory. Use it when metrics show CPU/heap pressure but the offending code path is unknown. Profiles must be collected in a controlled manner, considering overhead, access permissions, and sensitive data.

## 5. Choose a Signal Model for Each Question

### 5.1. Golden Signals

Four signal groups commonly used to evaluate a service:

- **Latency:** processing time for successful and failed requests; distinguish them because fast failures can make average latency look better.
- **Traffic:** rate of incoming requests or work.
- **Errors:** rate or count of errors under a meaningful definition.
- **Saturation:** how close resources or queues are to their limits.

Golden Signals help detect service degradation from an overall perspective. They must be supplemented with correctness, freshness, and completion for asynchronous or business-critical systems.

### 5.2. RED for Request-Driven Services

RED is commonly used per service/operation:

- Rate: requests per second.
- Errors: count or rate of failed requests.
- Duration: distribution of processing time.

RED answers how many requests a service is receiving, how many fail, and how long they take. Valid requests, client/server error types, and measurement start/end points must be clearly defined.

### 5.3. USE for Resources

USE focuses on each resource:

- Utilization: percentage/amount of resource used.
- Saturation: amount of queued work or demand exceeding capacity.
- Errors: resource-related errors.

For example, for disk: utilization/throughput, queue depth/latency, and I/O errors. For a connection pool: active/total, pending wait, and acquire timeout. USE helps detect resource limits before inferring root causes at the application layer.

### 5.4. SLIs for Workflows and Data

For asynchronous systems, questions beyond RED are needed:

- What percentage of messages are processed before the deadline?
- What is the age of the oldest message?
- Is the data fresher than the required watermark?
- How many workflows are overdue in a pending/unknown state?
- How many events are duplicated, lost, or sent to the DLQ?

A consumer may process steadily yet slower than the message arrival rate. Looking only at processing rate without comparing against arrival rate and backlog will miss degradation.

## 6. Define SLIs from User Questions

An SLI (Service Level Indicator) is a measurement of service quality from a defined perspective. Start from user behavior or business commitments, then choose technical metrics to explain it.

### 6.1. Examples of Translating Questions into SLIs

| Question | Usable SLI | Diagnostic Signals |
|---|---|---|
| Can users create orders successfully? | Ratio of valid order creation requests completed properly | HTTP errors, DB query, provider latency, validation failure |
| Can users look up fresh status? | Freshness/age of order status | Consumer lag, projection delay, cache age |
| Do payments complete on time? | Completion rate before deadline | Provider status, retry, queue age, reconciliation mismatch |
| Do jobs process all due data? | Completion ratio and oldest job age | Worker concurrency, queue depth, DB pool wait |
| Does the API respond fast? | p95/p99 latency by operation | CPU, GC, query duration, downstream spans |

### 6.2. Define Unambiguous SLIs

For each SLI, document:

- Eligible events included in the denominator.
- Events counted as successful.
- How timeouts, cancellations, and client errors are handled.
- Unit, window, aggregation, and percentile.
- Service/operation/region/tenant scope.
- Data source and telemetry latency.
- Exclusion criteria and rationale.

For example, when measuring request availability, define which requests are valid requests. Do not exclude server errors just because they occurred after a gateway timeout; do not count retry attempts as new business requests if the SLI is defined per business transaction.

### 6.3. SLI, SLO, and Alert Are Three Different Concepts

- An SLI is a measurement.
- An SLO is the target or desired quality threshold over a window.
- An alert is a notification mechanism when an actionable condition occurs.

Not every metric needs an SLO, and not every metric needs an alert. A diagnostic metric can be useful on a dashboard without waking up on-call if there is no corresponding action.

## 7. Map Questions and Signals Across System Layers

To investigate end-to-end, map questions to the relevant layers.

| Layer | Operational Question | Appropriate Observability Data |
|---|---|---|
| User/client | Where do users see errors or slowness? | RUM/synthetic, client errors, journey completion |
| Edge/gateway | Are requests rejected, rate-limited, or timed out at the edge? | Access logs, status codes, route, WAF/rate-limit metrics |
| Application | Which operation is failing or slow? | RED metrics, structured logs, traces, exception class |
| Runtime | Are threads, heap, GC, or scheduler congested? | Runtime metrics, thread dump, profile |
| Data store | Are there query, lock, connection, or replication issues? | DB metrics, slow query, lock wait, pool metrics |
| Messaging | Are producers/consumers keeping up and preserving ordering? | Publish/consume rate, lag, oldest age, DLQ, trace context |
| Network | Are there DNS, TLS, route, or socket errors? | DNS/TLS errors, flow logs, connection metrics |
| Platform | Are there node, container, storage, or autoscaling issues? | CPU/memory pressure, restarts, disk/network, scheduler events |
| External provider | Is the provider meeting quota and contract? | Client metrics, status/latency, provider request ID |

An incident can span multiple layers. The map helps on-call move from "are users impacted?" to "which layer is causing the impact?" without randomly opening every dashboard.

## 8. Correlation and Context Across Requests

To link metrics, logs, and traces, a consistent set of context attributes is required.

Useful attributes:

- Service name and service namespace.
- Environment, region, zone, and deployment/version.
- Operation or route template.
- Trace ID and span ID in logs/traces.
- Request/correlation ID if it has its own lifecycle.
- Tenant class or workload class in a safe, low-cardinality form.
- Dependency name and outcome classification.
- Release ID/config revision or feature flag cohort when appropriate.

Do not use raw URLs containing IDs, emails, tokens, or user IDs as metric labels. Use route templates such as `/orders/{orderId}` to reduce cardinality. Traces/logs can contain more detailed identifiers when access control and retention are enforced.

### 8.1. Context Propagation

In distributed systems, trace context must be propagated across HTTP/gRPC, message headers, and asynchronous boundaries. When a consumer processes a message, it can create a span linked to the producer context rather than assuming every message always belongs to a single long parent-child trace.

If context is lost at a gateway, scheduler, or message broker, traces will fragment. Propagation must be tested across critical paths, including retry and dead-letter paths.

### 8.2. Correlation ID Does Not Replace Tracing

A correlation ID is useful for finding all logs of a workflow. A trace ID describes span relationships and timing of a single execution. A workflow may generate multiple traces across retries or async steps; rules are needed to link business IDs to traces without exposing sensitive information.

## 9. Design Dashboards to Answer Questions

Dashboards should be organized around operational decisions, not around a list of metrics each team happens to have.

### 9.1. Service Overview Dashboard

Should answer:

- What is the state of critical SLIs?
- Is the SLO/error budget at risk of burning rapidly?
- Are traffic and throughput abnormal?
- Is any incident or release currently in progress?
- Are any critical dependencies degraded?
- Who is the owner and where is the runbook?

### 9.2. Investigation Dashboard

Should support drill-down by:

- Operation/route.
- Region/zone/instance/version.
- Canary/stable cohort.
- Dependency.
- Error class/status code.
- Tenant/workload class at a safe segmentation level.
- Time before/after an event or release.

### 9.3. Capacity Dashboard

Should answer:

- What are the current load and forecasted peak?
- Do CPU, memory, storage, network, and connections still have headroom?
- Which pools/queues are waiting or hitting limits?
- Is autoscaling adding replicas fast enough?
- What quotas or capacity ceilings do dependencies have?
- How long will the backlog take to drain if the current rate holds?

### 9.4. Incident/Recovery Dashboard

Should display the incident timeline, dependency state, release/config changes, mitigations, SLIs, retries, queue backlog, and action owners. On-call needs to see which action was just taken and which signal confirms the action is effective.

### 9.5. Presentation Rules

- Place SLIs and impact level at the top.
- Clearly state units, aggregation, windows, and timezone.
- Use consistent filters/service identity across related panels.
- Include links to relevant logs/traces/runbooks.
- Annotate deploys, config changes, failovers, and incident events.
- Do not rely on color as the sole signal; include specific labels and values.
- Avoid dashboards overcrowded with panels unrelated to questions.

## 10. From Questions to Actionable Alerts

Alerts must reflect conditions where the recipient can or must act. Do not turn every metric into a notification.

### 10.1. Alerts Should Have Sufficient Context

An operational alert should provide:

- What is happening and which service/operation is affected.
- Severity and scope.
- Observed value, threshold, window, and sample size.
- Threatened SLI/SLO or deadline.
- Dashboard/query for investigation.
- Owner, escalation, and runbook.
- Condition to confirm recovery or close the alert.

### 10.2. Symptom Alerts and Cause Alerts

- **Symptom alert:** users or workflows are impacted, e.g., success rate drops or oldest message age exceeds deadline.
- **Cause alert:** a component shows signs of causing a problem, e.g., database connection pool pending waits or certificate nearing expiry.

Symptom alerts help prioritize impact. Cause alerts aid early detection and diagnosis. Avoid firing multiple alerts for the same incident without grouping or dependency context.

### 10.3. Threshold, Duration, and Sample Size

Choose thresholds based on baseline/SLO, with a sustained duration and minimum sample size where appropriate. Hard invariants such as incorrect transactions or confirmed unauthorized access may require immediate response. At low traffic, percentiles from a few samples are unreliable; insufficient-data states should be represented separately.

### 10.4. Alert Fatigue

Evaluate alerts via:

- Percentage of alerts leading to action.
- Number of duplicate alerts during an incident.
- False positives/false negatives.
- Time from trigger to acknowledgement.
- Alerts lacking an owner or runbook.
- Alerts silenced for too long.

Alerts that no longer lead to decisions should be fixed, downgraded, or removed under change control. Do not silently mute alerts protecting a critical flow.

## 11. Observe Dependencies and End-to-End Flows

A service map and dependency inventory help answer "what does this service need to operate?" and "where can failures propagate?".

For each dependency, identify:

- Owner and criticality.
- Operations/endpoints called.
- Request rate, error rate, and latency.
- Timeouts, retries, and circuit breaker state.
- Connections/pools/queues and quotas.
- Health/readiness and how to verify functionality.
- Required SLI or freshness.
- Fallback/degraded mode and runbook.

An automatic service map generated from traces may miss dependencies that only appear during backups, secret rotation, scheduled jobs, or disaster recovery. Cross-check traces against the inventory/architecture and confirm owners.

### 11.1. Verify End-to-End Business Flows

An order creation request may traverse the edge, API, database, broker, payment provider, and notification worker. Every service may individually appear green while the workflow still fails if events are not published or consumers do not complete. Create SLIs for the final outcome and link traces/events using a safe business transaction reference.

### 11.2. Observe Degraded Mode

If a dependency is not mandatory for every behavior, the service may operate in degraded mode. Clearly measure which functions are disabled, fallback rates, delayed data, and recovery conditions. Do not let fallbacks silently return stale data or inaccurate results.

## 12. Measure Capacity and Performance

Capacity questions focus on trends and limits, not just instantaneous state.

- How much does traffic grow daily/weekly/seasonally?
- Does completion throughput scale proportionally with arrival rate?
- How do p95/p99 change as concurrency increases?
- Which pool, thread, queue, or storage becomes the first bottleneck?
- Is there headroom for replica surges during rollouts?
- Does background/batch load compete with user traffic?
- How long is the backlog drain time if a dependency operates at partial capacity?

Combine real-time metrics with trends, capacity models, and load tests. Production observability shows real behavior; load tests reveal limits under test conditions; forecasts predict future demand. Do not use one type of evidence as a complete substitute for the other two.

## 13. Ensure Telemetry Quality

Observability is only useful when data is accurate, complete, timely, and accessible.

### 13.1. Completeness

- Are critical instances and versions instrumented?
- Are there metric gaps during pod restarts or exporter failures?
- Is trace context lost at gateways, queues, or schedulers?
- Are logs dropped when buffers fill or sinks are unavailable?
- Are any workloads not emitting telemetry due to different libraries/code paths?

### 13.2. Freshness and Latency

Measure the time from when an event occurs until the metric/log/trace is queryable. Alert evaluation is only reliable if data arrives before the decision deadline. For streaming pipelines, track ingest lag, export failures, queue backlog, and storage indexing delay.

### 13.3. Accuracy and Semantics

Specify units, aggregation, counter reset behavior, histogram buckets, and error definitions. Counter resets after restarts can distort rate queries if the backend does not handle them properly. A retried request may be counted once or multiple times depending on the SLI. Instrumentation must be tested with known traffic.

### 13.4. Coverage

Cross-check the service inventory, deployment inventory, and telemetry resource attributes to detect services lacking signals. Alert when a critical service stops sending telemetry within an expected interval. Distinguish a service with no traffic from a failed exporter or collector.

## 14. Cardinality, Sampling, and Cost

Collecting more data does not equal better observability. Telemetry design must balance granularity, storage cost, queryability, and privacy.

### 14.1. Cardinality

Cardinality increases when metric labels take many distinct values. Labels such as request ID, user ID, email, raw URL, or timestamp can generate millions of time series and exhaust backend resources.

Good practices:

- Use route templates instead of raw paths.
- Do not put user/request/transaction IDs into metric labels.
- Standardize error classes instead of free-form messages.
- Choose a small, stable, purposeful label set.
- Use logs/traces for detailed identifiers with access control.

### 14.2. Sampling

Head sampling decides whether to capture a trace at the start of a request; tail sampling decides after span/outcome information is available. Tail sampling can prioritize errors or high latency but requires buffering and capacity at the collector/backend.

Document the sampling policy and retention rate. If traces are sampled, do not use captured trace counts as total request counts. Use metric counters/histograms as the source for aggregate statistics.

### 14.3. Retention and Cost

Define retention by purpose:

- Aggregated metrics may need long retention for trend and SLO analysis.
- Detailed logs typically require retention by severity/domain and investigation requirements.
- Traces can be kept shorter, prioritizing errors or requests needing investigation.
- Audit/security events follow organizational policies and legal requirements.

Monitor ingest volume, storage growth, query cost, dropped data, and budget. Do not shorten retention or reduce sampling during an incident if doing so destroys needed evidence without approval.

## 15. Security and Privacy of Observability Data

Telemetry may contain URLs, queries, payloads, user identifiers, IPs, tokens, or business data. Before emitting it, define what data is permitted to be collected and who can view it.

Principles:

- Do not log passwords, access tokens, private keys, session cookies, or secrets.
- Mask/tokenize personal data and payment data according to policy.
- Do not put sensitive payloads into span attributes or exception messages.
- Apply RBAC by team, environment, and data type.
- Encrypt in transit and at rest per organizational standards.
- Audit queries/exports of sensitive observability data.
- Set retention and delete data according to policy.
- Separate production telemetry from development environments when necessary.

A trace may be shared in an incident channel; therefore, do not assume traces are harmless technical data. Only collect attributes needed to answer operational questions.

## 16. Instrumentation and Attribute Standardization

To answer questions across services, consistent instrumentation conventions are needed.

### 16.1. Resource Attributes

Resource-identifying attributes typically include service name, service version, deployment environment, namespace, region, and instance identity according to the telemetry standard in use. Follow semantic conventions suited to the SDK/backend and avoid inventing different names across services for the same concept.

### 16.2. Span and Log Attributes

Spans should describe meaningful operations, duration, outcomes, and dependencies. Do not create spans for every small function if it bloats traces without aiding investigation. Logs should have standard timestamps, severity, event names, service/version, and correlation context.

### 16.3. Structured Log Example

```json
{
  "timestamp": "2026-12-01T10:15:30.125Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "service.version": "2026.12.01-rc2",
  "deployment.environment": "production",
  "operation": "create_order",
  "dependency.name": "payment-provider",
  "error.type": "upstream_timeout",
  "trace_id": "[trace-id]",
  "correlation_id": "[safe-correlation-reference]"
}
```

The example contains no payloads, tokens, or user-identifying information. Actual field names must align with the log schema and backend.

### 16.4. Example of Tracing an Operation

```mermaid
flowchart LR
    C[Client] --> G[API Gateway]
    G --> A[Order API]
    A --> DB[(Order DB)]
    A --> P[Payment Provider]
    A --> Q[Message Broker]
    Q --> W[Notification Worker]
```

With this flow, a trace or set of related traces should help answer whether the request stopped at the DB, provider, or message publish. Metrics show whether errors/latency are widespread; logs show the specific outcome; release/config events place incidents onto a timeline.

## 17. Practical Example: Designing Observability for Checkout

Suppose a checkout service receives a request, writes an order, calls a payment provider, and publishes an event for a worker to send notifications.

### 17.1. Priority Questions

1. Is checkout completing at the committed rate and within the committed time?
2. If checkout fails, did the failure happen before or after payment was recorded?
3. Do provider timeouts create uncertain transactions or duplicate retries?
4. Are post-order events published and consumed on time?
5. Does the database have enough connections/capacity during peak?
6. Did a new release make the canary worse than stable?

### 17.2. Mapping Questions to Telemetry

| Question | Primary Signal | Drill-Down |
|---|---|---|
| Is checkout completing on time? | Checkout completion SLI, p95/p99 | Operation, region, client cohort |
| Where did payment fail? | Payment outcome/error rate | Trace span, provider response class, safe payment reference |
| Are there uncertain transactions? | Unknown/pending payment count and age | Structured log, provider status query, reconciliation record |
| Are events being processed? | Publish success, consumer lag, oldest message age | Broker partition, worker version, DLQ |
| Does the database have headroom? | Active/pending pool, query latency, DB saturation | Pool metrics, slow query, lock wait |
| Did the release regress? | Canary vs. stable SLI/error/latency | Release event, version, trace sample |

### 17.3. Alerts and Actions

- Checkout completion drops: alert service on-call; check provider, DB, and application spans.
- Unknown payments rise: hard business alert to payment owner; hold pending state and run reconciliation per procedure.
- Oldest message age exceeds deadline: alert messaging/worker owner; check consumer capacity and dependencies.
- DB pool pending rises alongside p99: check queries/transactions/locks before increasing pool size.
- Canary correctness violation: pause rollout and trigger the release runbook.

This example shows that a single question may require multiple signals. Do not build a separate dashboard per metric; build paths from SLIs to diagnostics and actions.

## 18. From Observability to Runbooks

A signal is only complete when the on-call engineer knows how to use it.

An alert runbook should state:

1. The question the alert answers and the potential impact.
2. Metric/query definition, unit, threshold, window, and sample size.
3. Dashboard and filters to open.
4. Log/trace queries or event timelines for drill-down.
5. Common causes and how to distinguish between them.
6. First safe actions and operations requiring approval.
7. Service/dependency owners and escalation path.
8. Signals confirming recovery.
9. How to record incident evidence and follow-ups.

For example, a "consumer lag increasing" alert needs to show partition/group, oldest message age, arrival/processing rate, DLQ, and dependencies. Mitigation steps might include throttling producers, increasing consumer concurrency within downstream limits, pausing non-essential workloads, or handling poison messages. The runbook must specify when not to replay the entire queue.

## 19. Testing Observability Questions Before Production

Do not just check whether exporters send data. Prove that the team can answer questions and make decisions.

Test cases:

- Generate known successful and failed requests; verify metrics/logs/traces reflect them accurately.
- Inject controlled latency; verify p95/p99 and alerts.
- Force a dependency timeout; verify traces point to the right span and error class.
- Create a test queue backlog; verify oldest age and completion SLI.
- Deploy a test canary; verify version/cohort differentiation.
- Disconnect an exporter/collector; verify telemetry health alerts.
- Test context propagation across HTTP, brokers, and workers.
- Verify masking, RBAC, and absence of secrets in logs/traces.
- Rehearse runbooks with on-call engineers who did not design the dashboards.

### 19.1. Test Answerability, Not Just Data Arrival

Ask the on-call engineer: "In the last 5 minutes, which operation was affected?", "Which release is running on the failing cohort?", "Where did the slowest sample request wait?", "Who owns the dependency?", and "After mitigation, which signal confirms recovery?". If the on-call cannot answer using dashboards/queries and runbooks, instrumentation or UI design is incomplete.

## 20. Observability Question Catalog Template

A catalog can be maintained per service or operation.

```yaml
observability_questions:
  - id: OBS-001
    question: "Is checkout completing within SLO?"
    scope:
      service: checkout-api
      operation: create_checkout
      environment: production
    signal:
      type: sli
      name: checkout_completion_rate
      definition: "Valid checkout operations completed successfully within deadline"
      window: "5m and SLO window"
    dimensions:
      - region
      - service_version
      - outcome_class
    threshold:
      source: approved_slo
      insufficient_data: unknown
    action:
      pause_release_if: "approved release guardrail is breached"
      runbook: "[runbook reference]"
      owner: "checkout-oncall"
    evidence:
      dashboard: "[dashboard reference]"
      query: "[versioned query reference]"

  - id: OBS-002
    question: "Are consumers processing messages before the deadline?"
    scope:
      service: notification-worker
      workload: notification-events
    signal:
      type: freshness_and_completion
      metrics:
        - consumer_lag
        - oldest_message_age
        - completion_rate
    dimensions:
      - consumer_group
      - partition
      - region
    action:
      runbook: "[queue recovery runbook]"
      owner: "messaging-oncall"
```

This is a catalog template, not a configuration for a specific telemetry product. Metric names, queries, thresholds, and owners must be linked to actual systems. Do not store personal data or secrets in the catalog.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Collecting metrics before defining questions | Data-rich dashboards that do not support decisions | Build a question catalog and attach actions/owners |
| Monitoring only CPU/memory | Misses correctness, freshness, and workflow failures | Start from user behavior and business outcomes |
| Having only aggregate metrics | Cannot isolate by version/region/operation | Choose safe dimensions with controlled cardinality |
| Using logs as the sole statistical source | Expensive queries and metrics may be incomplete due to sampling/drops | Use metrics for aggregates, logs for details |
| Using sampled traces to compute availability | Results are skewed by sampling | Use counter/histogram SLIs and traces for investigation |
| Missing context propagation | Traces break between services/queues | Standardize trace context and test end-to-end |
| Alerts without owners/runbooks | On-call receives notifications without knowing how to act | Attach ownership, escalation, and recovery evidence |
| Alerting on every metric | Alert fatigue and missed critical signals | Alert only when actionable; use dashboards for diagnostics |
| Uncontrolled cardinality | Backend exhausts resources and queries slow down | Avoid IDs/raw URLs in metric labels |
| Not observing the telemetry pipeline | Empty dashboards mistaken for healthy systems | Add telemetry health, freshness, and dropped-data signals |
| Logs/traces containing secrets or sensitive data | Security and privacy risks | Masking, data minimization, RBAC, and retention |
| Not rehearsing questions with on-call | Dashboards only understood by their creators | Test runbooks and independent answerability |

## 22. ORR Checklist for Observability

Reviewers must verify:

1. Key operational questions are clearly documented across detect, scope, diagnose, decide, and verify.
2. Each question has a service/operation, scope, time window, signal, owner, and action.
3. SLIs/SLOs reflect user behavior or business commitments.
4. Golden Signals/RED/USE and freshness/completion are applied appropriately for the workload.
5. Metrics, logs, traces, events, and profiles are selected purposefully rather than collected indiscriminately.
6. Context propagation and correlation work across critical boundaries.
7. Dashboards support drill-down by operation, region, version, dependency, and cohort.
8. Alerts include thresholds, windows, sample sizes, severity, owners, and runbooks.
9. Telemetry completeness, freshness, accuracy, and coverage are tested.
10. Cardinality, sampling, retention, ingest cost, and storage are managed.
11. Secrets and sensitive data are removed/masked; access permissions and auditing are appropriate.
12. Telemetry covers dependencies, capacity, queues, data correctness, and recovery.
13. On-call has practiced answering questions using dashboards/queries and executing runbooks.
14. Verification evidence exists after mitigation/release/rollback, not just "exporter healthy" status.

Release-blocking gaps may include: inability to measure critical SLIs; inability to distinguish canary/stable or error scope; missing signals for critical dependencies/workflows; alerts lacking owners or runbooks; unreliable telemetry; and observability data exposing secrets or sensitive information. Exceptions require an authorized risk acceptor, mitigations, and an expiration date.

When starting from operational questions and tying each question to signals, context, thresholds, and actions, observability becomes a decision-support tool rather than a disconnected data warehouse. This is the basis for teams to detect degradation, investigate systematically, verify recovery, and hand over production operational responsibility based on evidence.
