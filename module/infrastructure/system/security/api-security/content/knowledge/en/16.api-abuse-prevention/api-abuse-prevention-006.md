# Tracking Abuse Patterns Over Time

API abuse often cannot be recognized from a single isolated request. One data-read request may be completely valid, yet thousands of similar requests within minutes can indicate scraping. One wrong login may simply be a typo, yet multiple attempts across many accounts from the same device can indicate credential stuffing. One `404` access may be a mistyped URL, yet a sequence probing consecutive object IDs can reveal enumeration.

Therefore, API Security must track behavior over time and correlate events across users, services, tenants, devices, network addresses, endpoints, and resources. The goal is to detect anomalous patterns early enough, evaluate risk levels, apply appropriate measures, and preserve evidence for investigation. Tracking must rely on structured data, clear policies, and privacy protections.

## 1. Why Track Over Time?

Single-request security checks answer: is the current request valid? Tracking over time additionally answers: is a subject's sequence of requests creating anomalous behavior or posing risk to the system?

A request can pass authentication, authorization, and validation yet still belong to an abusive pattern. For example, an account authorized to read a product catalog can send valid requests continuously to harvest the entire catalog. A search API can return only permitted data, yet be queried with broad keywords and pagination to generate heavy load or copy datasets.

Tracking over time helps uncover:

- **Abnormal volume:** sudden spikes in requests, logins, order creations, or downloaded data volume.
- **Abnormal velocity:** many actions occurring too quickly compared to normal behavior or business limits.
- **Enumeration:** probing many different user IDs, order IDs, invoice IDs, OTP codes, or resources to discover data.
- **Scraping:** reading large volumes of records, continuous pagination, or broad queries within a short time.
- **Credential attacks:** password spraying, credential stuffing, brute force, or refresh token abuse.
- **Business-flow abuse:** creating many reservations, payment retries, transfers, publishes, or sequential actions to evade quotas.
- **Distributed abuse:** one actor spreading requests across many IPs, or multiple accounts operating from one suspicious infrastructure/device.
- **Resource exhaustion:** sending heavy queries, large payloads, huge batches, or repeating operations expensive in CPU, database, and external services.

Not all high traffic is malicious. A legitimate campaign, a scheduled sync, or a feature launch can also create spikes. Detection systems must combine identity, permissions, endpoint type, history, and business context.

## 2. Architecture for Tracking Abuse Patterns

A common pipeline comprises the following layers:

```mermaid
flowchart LR
    A[API Gateway / Middleware] --> B[Structured security events]
    B --> C[Queue or event stream]
    C --> D[Time-window aggregation]
    D --> E[Rules / Baselines / Risk scoring]
    E --> F{Risk level}
    F -->|Low| G[Metrics and dashboards]
    F -->|Medium| H[Alerts or heightened monitoring]
    F -->|High| I[Controlled rate limit / Step-up / Block]
    H --> J[Security case and investigation]
    I --> J
    J --> K[Audit, feedback, and rule updates]
```

**API gateway or middleware** collects generic context such as route, method, status, latency, and authenticated principal. **Applications/services** enrich this with business events such as reservation creation, order state transitions, authorization denials, or completed transfers. The **event stream** delivers events to analytics for time-window aggregation. The **detection engine** evaluates rules, baselines, or risk models. The **response layer** raises alerts, requests verification, or triggers appropriate limits.

Do not place all detection logic at the gateway. The gateway lacks full visibility into ownership relationships, order states, transaction values, or business semantics. Services owning the data must emit business events and enforce security decisions where sufficient context exists.

## 3. Designing Structured Security Events

Free-text logs are difficult to aggregate and prone to missing key fields. Define a stable event schema so services record events consistently.

A security event may include:

| Field | Meaning | Notes |
| --- | --- | --- |
| `event_id` | Unique event identifier | Supports deduplication and correlation. |
| `occurred_at` | Timestamp when the event occurred | Normalized to UTC; distinguish event time from ingest time. |
| `service` | Service emitting the event | Use registered service name, never arbitrary request values. |
| `route_template` | Route template, e.g., `/api/orders/{id}` | Avoid raw URLs containing IDs or sensitive data as primary dimensions. |
| `method` / `action` | HTTP method and business action | E.g., `GET`, `order.read`, `transfer.create`. |
| `actor_ref` | Authenticated user or workload | Use internal identifier or appropriate pseudonymous reference. |
| `tenant_ref` | Verified tenant/organization | Never take directly from unverified request bodies. |
| `client_ref` | OAuth client or integration identity | Useful for machine-to-machine traffic. |
| `source_signal` | IP, ASN, device/session reference, or network zone | Restrict access and retention; never assume IP equals identity. |
| `resource_type` / `resource_ref` | Resource type and identifier | Can hash/pseudonymize when raw IDs are unnecessary. |
| `decision` | Allow, deny, challenge, throttle | Record reason using stable codes. |
| `status_code` | HTTP status | Analyze error rates and probing behavior. |
| `latency_ms` | Processing time | Helps spot heavy requests or service degradation. |
| `request_size` / `response_size` | Data sizes | Helps detect abnormal payloads or responses. |
| `business_value` | Necessary business counts/values | Never log full payment or personal data intact. |
| `correlation_id` | Links steps within a flow | Generated or verified by trusted infrastructure; never used as identity. |

Abbreviated JSON event example:

```json
{
  "event_id": "evt-01JXYZ8K3M",
  "occurred_at": "2026-11-18T09:30:15.120Z",
  "service": "orders-api",
  "route_template": "/api/orders/{orderId}",
  "method": "GET",
  "action": "order.read",
  "actor_ref": "usr-hash-7a91",
  "tenant_ref": "tenant-a",
  "source_signal": {
    "ip_prefix": "203.0.113.0/24",
    "device_ref": "device-hash-31b"
  },
  "resource_type": "order",
  "resource_ref": "order-hash-91c",
  "decision": "DENY",
  "reason_code": "OBJECT_OUT_OF_SCOPE",
  "status_code": 404,
  "latency_ms": 18,
  "correlation_id": "corr-01JXYZ8K"
}
```

This event illustrates an order read denied under a resource-hiding policy. Multiple similar events within a time window can signal enumeration. Avoid recording bearer tokens, cookies, passwords, OTPs, full request bodies, or responses containing personal data inside security events.

### 3.1. Distinguishing Access Logs, Audit Logs, and Security Events

- **Access logs** capture operational request/response metadata: route, status, latency, and caller origin.
- **Audit logs** record critical actions and state changes: who did what, to which resource, and with what outcome.
- **Security events** capture detection and investigation signals: denials, validation failures, quota exhaustion, anomalous tokens, enumeration patterns, or risk decisions.

All three data types may share a pipeline, yet have distinct purposes, access controls, and retention periods. Audit trails demand integrity and traceability; operational metrics demand efficient aggregation; security events demand enough detail for detection without over-collection.

## 4. Choosing Analysis Dimensions and Time Windows

No single grouping key fits every abuse type. Analyze across multiple dimensions and combine them:

- By actor: verified user, service principal, OAuth client, or API key.
- By tenant: is an organization generating unusual traffic or being impacted by a specific actor?
- By source: IP prefix, ASN, network reputation, device/session reference.
- By endpoint/action: route template, method, function, and sensitivity level.
- By resource: distinct object count, attempts against the same object, parent-child relationships.
- By outcome: ratios of `2xx`, `401`, `403`, `404`, `409`, `429`, and validation errors.
- By time: seconds, minutes, hours, days, or business cycles.

For example, grouping by IP can spot multiple accounts logging in from one source. Grouping by actor can spot a single account probing many objects despite rotating IPs. Grouping by tenant helps identify an integration key exhausting the whole organization's quota. Grouping by route reveals a search or export endpoint being called abnormally.

### 4.1. Choosing Appropriate Windows

| Window | Suited to Detect | Limitations |
| --- | --- | --- |
| 10–60 seconds | Bursts, fast brute force, request spikes | Prone to false alarms during brief legitimate traffic increases. |
| 5–15 minutes | Enumeration, scraping, retry storms, abnormal velocity | Can miss slow and distributed behaviors. |
| 1–24 hours | Password spraying, quota abuse, periodic repetitive activity | Slower reaction if used as the sole window. |
| 7–30 days | Baselines, seasonal behavior, long-term shifts | Must account for seasonality and product changes. |

Combine short windows for rapid response with long windows for baseline context. Rules can use rolling or sliding windows to avoid boundary-burst artifacts of fixed windows.

### 4.2. Event Time and Late Events

In distributed systems, events can arrive at queues late or out of order. `occurred_at` is when the event happened; `ingested_at` is when the pipeline received it. Detection engines must define watermarks or lateness tolerance windows and update results when late events arrive. Using ingest time alone allows a delayed log batch to create false spikes.

Node clocks must be properly synchronized. Never rely on client-sent timestamps as trusted time; the server or infrastructure records event timestamps.

## 5. Common Abuse Patterns

### 5.1. Enumeration and Object ID Probing

Enumeration occurs when a caller tries many identifiers to discover existing or accessible objects. Signals may include:

- An actor calling the same route template with many different `resource_ref` values in a short time.
- High ratio of `403`/`404` responses relative to successful requests.
- Sequential or low-entropy IDs paired with consecutive attempts.
- An actor accessing objects belonging to many different owners or tenants.
- Multiple requests sharing identical structure while changing only the object ID.

Not every sequence of `404`s is an attack. An app might poll a deleted resource or users might open stale links. Combine distinct object count, rate, denial ratio, tenant relationships, and historical behavior.

### 5.2. Scraping and Data Harvesting

Scraping can use valid endpoints to harvest data at scale. Signals include sequential pages, distinct record counts, query breadth, response bytes, export frequency, and number of data endpoints invoked. A client may maintain a low rate continuously over many hours; thus a one-minute window alone will miss it.

Distinguish legitimate integration clients via identity, scopes, contractual quotas, and registered usage patterns. For sensitive data, track actual returned record counts and data types, not just request counts.

### 5.3. Credential Stuffing and Password Spraying

- **Credential stuffing:** testing leaked username/password pairs across many accounts.
- **Password spraying:** testing one or a few common passwords across many accounts to avoid locking out any single user too quickly.
- **Brute force:** testing many passwords against one or a few accounts.

Track failures by account, IP/ASN, device reference, client, normalized user-agent, and time window. Detect distributed patterns too: each IP tries a few accounts, yet a cluster of sources collectively targets many accounts. Never log attempted passwords or credentials.

### 5.4. Token and Session Abuse

Signals include refresh tokens used from mismatched devices/sources, old tokens reused after rotation, repeated refresh failures, unusual scopes/audiences, or a client exceeding baseline traffic. With refresh token rotation, reuse detection helps uncover copied tokens; responses must follow token-family revocation policies while accounting for false positives.

### 5.5. Resource Consumption and Retry Storms

Track requests with high latency, large responses, expensive queries, large batches, large uploads, retry counts, downstream timeouts, and concurrency. Some actors send syntactically valid requests that repeatedly trigger resource-heavy tasks. A slow downstream service can also trigger retry storms from many normal clients.

When seeing a spike, determine whether the cause is abuse, an application bug, a dependency outage, or legitimate traffic. Rate limits and circuit breakers mitigate impact, but do not replace root-cause analysis.

### 5.6. Business-Flow Abuse

Track sequences such as cart creation → reservation → payment abandonment, beneficiary creation → high-value transfer, or submit → reject → resubmit similar content. Signals may include rising expired-reservation rates, frequent idempotency conflicts, abnormal pending transfers, repeated moderation rejections, or an actor repeatedly attempting invalid state transitions.

Business services should emit events at critical milestones so the detection engine observes outcomes and states rather than inferring everything from HTTP status codes.

## 6. Detection Using Rules, Baselines, and Behavioral Sequences

### 6.1. Threshold Rules

Simple rules are easy to explain and fit hard limits. Example:

```text
If an actor has more than N denied object lookups
across at least M distinct objects within window T
then emit security signal ENUMERATION_SUSPECTED.
```

Thresholds `N`, `M`, and `T` must be calibrated per endpoint and real traffic. Do not apply one threshold across login, search, file download, and purchase. Rules can require multiple simultaneous conditions to curb false positives.

### 6.2. Normal Behavior Baselines

A naturally high-traffic endpoint requires different thresholds than a rarely used admin endpoint. Baselines can be built by:

- Hour of day and day of week.
- Tenant, client type, route template, or account cohort.
- Request counts, distinct resources, bytes, latency, and error rates.
- Seasonality, campaigns, billing dates, or release schedules.

Medians and percentiles reduce outlier distortion; EWMA tracks gradual shifts; z-scores apply when data distribution and stability permit. For skewed data, seasonality, or sparse samples, avoid relying mechanically on mean and standard deviation. Baselines must be guarded against poisoning so an active attack period is not learned as normal behavior.

### 6.3. Event Sequence Analysis

Some abuse only surfaces when inspecting action order. Example:

```text
LOGIN_SUCCESS
  -> MANY_OBJECT_LOOKUPS
  -> HIGH_DOWNLOAD_VOLUME
  -> TOKEN_REFRESH_FROM_NEW_SOURCE
```

Or:

```text
BENEFICIARY_CREATED
  -> TRANSFER_CREATED
  -> STEP_UP_FAILED
  -> TRANSFER_RETRIED_WITH_NEW_KEYS
```

Sequence detection can use stateful stream processing, event correlation, or a rule engine. Bound state retention times, handle late-arriving events, and avoid drawing conclusions from incomplete sequences alone.

### 6.4. Cross-Entity Correlation

Attackers can rotate IPs or create multiple accounts. Signals can be linked across entities such as device references, client credentials, ASNs, tokenized payment instruments, beneficiaries, tenants, or request correlation. Links must rely on authorized signals with appropriate confidence levels.

Never automatically assume two users are the same actor merely because they share a public IP. NAT, corporate networks, schools, or carriers cause many legitimate users to share network origins. Combine multiple signals and track relationship confidence.

## 7. Time-Window Aggregation Example

Suppose the API emits an `object_access` security event with fields `actor_ref`, `resource_ref`, `decision`, and `occurred_at`. An analytical query can group by actor over 5 minutes:

```sql
SELECT
    actor_ref,
    COUNT(*) AS request_count,
    COUNT(DISTINCT resource_ref) AS distinct_resources,
    SUM(CASE WHEN decision = 'DENY' THEN 1 ELSE 0 END) AS denied_count
FROM security_events
WHERE event_type = 'object_access'
  AND occurred_at >= CURRENT_TIMESTAMP - INTERVAL '5 minutes'
GROUP BY actor_ref
HAVING COUNT(DISTINCT resource_ref) >= 30
   AND SUM(CASE WHEN decision = 'DENY' THEN 1 ELSE 0 END) >= 20;
```

This query merely illustrates aggregation; interval syntax and sliding-window support depend on the database. In production, filter by route/resource type, exclude authenticated test traffic, deduplicate events, and calibrate thresholds against baselines. An actor owning many valid objects might still exceed this count; thus the output is a signal for evaluation, not an automatic verdict that the actor is malicious.

### 7.1. Application-Level Counter Example

At the application layer, emit an event after an authorization decision:

```java
public void recordObjectAccess(
        ApiPrincipal actor,
        String routeTemplate,
        String resourceType,
        String resourceRef,
        AccessDecision decision) {

    securityEventPublisher.publish(new ObjectAccessEvent(
        clock.instant(),
        actor.pseudonymousId(),
        actor.tenantId(),
        routeTemplate,
        resourceType,
        resourceRef,
        decision.name()
    ));
}
```

Publishers should write to a queue/outbox so the main request path does not block on a slow analytics system. For events mandatory to auditing or transaction decisions, use appropriate durability; never silently drop critical events. Event publishers must avoid placing raw tokens or sensitive payloads into messages.

## 8. Risk Scoring and Response Decisions

Multiple signals can be combined into a risk score or risk tier. For instance, an actor probing many distinct object IDs with a high denial rate, rapidly accelerating velocity, and a new origin can be rated higher risk than an actor showing a single isolated signal.

Illustrative model:

| Signal | Illustrative Score |
| --- | ---: |
| Request rate above baseline | +1 |
| Many distinct objects in short window | +2 |
| High deny/404 ratio | +2 |
| Multiple distinct tenants or owners | +3 |
| Registered client/workload with stable behavior | -1 |
| Traffic within verified maintenance window | -2 |

These scores merely illustrate combining signals, not universal thresholds. Never let a weak signal like IP reputation alone trigger an account lockout.

Responses should escalate with confidence and impact:

1. **Observe:** record and surface on dashboards without affecting users.
2. **Alert:** notify operations/security teams.
3. **Throttle:** slow down or restrict specific endpoints/resources.
4. **Step-up:** require MFA, re-verification, or use-case-appropriate proof-of-work.
5. **Temporary hold:** pause a risky transaction or action for review.
6. **Block/revoke:** block an actor, client, or credential when strong evidence meets policy.

Never automatically lock accounts permanently based on a single heuristic rule. For financial or irreversible actions, pause side effects for verification. For routine reads, throttling can be less disruptive.

## 9. Alerting and Managing False Positives

A useful alert must answer: what happened, who/what is impacted, during which timeframe, which rule fired, what evidence supports it, and what the responder should do next.

Alerts should include:

- Pattern name and severity.
- Related actor/client/tenant or entity group in appropriately protected form.
- Route template and resource type.
- Time window, event counts, and baseline comparison.
- Allow/deny ratio, distinct resources, and relevant business value.
- Correlation ID or link to the access-controlled event set.
- Automated actions already taken and current status.

To reduce false positives:

- Calibrate thresholds by endpoint, tenant, and client type.
- Separate production traffic, synthetic monitoring, batch jobs, and verified maintenance.
- Require multiple independent signals before blocking.
- Configure cooldown periods to avoid firing hundreds of identical alerts.
- Track precision, false-positive rate, and time to detect.
- Let analysts label outcomes to refine rules, without automatically granting broad whitelists from a single label.

Allowlists must have an owner, scope, reason, and expiration date. Even a legitimate integration can have its credentials compromised or change behavior; therefore never exempt an entity from all controls solely because it was once trusted.

## 10. Protecting Telemetry Data and Privacy

Security monitoring requires enough data to detect abuse, yet telemetry itself can become a leakage vector. Apply data minimization and access controls:

- Never log passwords, OTPs, access tokens, refresh tokens, session cookies, API secrets, or private keys.
- Never store full request/response bodies by default. Log only selected fields assessed for sensitivity.
- Pseudonymize user/device/payment references when direct identifiers are unnecessary.
- Mask or truncate IPs per legal requirements and retention policies; restrict who can access raw data.
- Use route templates instead of raw URLs that may contain emails, object IDs, or sensitive query parameters.
- Enforce authorization on dashboards, alerts, and event stores; audit access to investigative data.
- Set retention periods by purpose, risk, and organizational obligations; delete or aggregate expired data.
- Protect the integrity of audit/security events and restrict ordinary services from altering or deleting their own trails.

Metric labels must maintain low cardinality. Never place user IDs, request IDs, emails, or resource IDs as labels in time-series metrics because unbounded label cardinality exhausts memory and degrades monitoring systems. Detailed identifiers belong in access-controlled event stores; metrics use route templates, services, status classes, and appropriate tenant/client groupings.

## 11. Testing Detection and Response

Detection rules must be tested as part of the security system. Test input events, aggregation outputs, alerts, and response actions.

| Scenario | Test Data | Expected Result |
| --- | --- | --- |
| Enumeration | One actor probes many object IDs with repeated denials in 5 minutes | Emits enumeration signal per route threshold. |
| Slow scraping | One client reads many pages at low rate over hours | Long window or baseline detects abnormal volume. |
| Credential stuffing | Multiple accounts incur login failures from a source cluster | Emits signal by source and account cluster, not just single user. |
| Distributed password spraying | Multiple sources try a few passwords across many accounts | Correlation detects distributed pattern once signals suffice. |
| Retry storm | Downstream timeout causes many clients to retry | Detects retry spike and distinguishes from malicious actors. |
| Business abuse | Expired reservations or pending transfers surge abnormally | Emits business signal and appropriate alert. |
| Late/out-of-order events | Events arrive late or out of sequence | Results update per event-time policy; no false spikes. |
| Duplicate events | Same event delivered multiple times | Deduplicated by `event_id` or handled idempotently. |
| False positive | Legitimate batch job during maintenance window | Not blocked; scoped, time-bound exemption recorded. |
| Monitoring outage | Queue or detection engine unavailable | Health alert fires, durable buffer engages, no data leaks. |

Use synthetic data or anonymized fixtures. Never test with real credentials or production personal data. Verify detection latency, alert deduplication, full-queue behavior, and event replay after pipeline recovery.

## 12. Operations and Incident Handling

Once an alert is confirmed, the handling workflow may include:

1. Identify affected actors, clients, tenants, endpoints, resources, and timeframe.
2. Review related events, authorization decisions, state transitions, and executed side effects.
3. Distinguish abuse from application bugs, legitimate traffic, batch jobs, or dependency outages.
4. Mitigate impact via rate limits, quotas, step-up, holding operations, or revoking credentials according to confidence level.
5. Determine what data was read, what transactions were created, what resources changed, and which downstream services were affected.
6. Remediate root cause, add regression tests, and tune rules/baselines.
7. Record decisions, responders, timestamps, evidence, and outcomes for auditability.

The monitoring pipeline itself must also be monitored. Track event ingestion lag, queue depth, dropped events, detection latency, rule evaluation errors, alert delivery failures, and clock synchronization status. If detection suffers an outage, operations must know which time intervals lacked sufficient telemetry for assessment.

## 13. Abuse Pattern Tracking Checklist

- [ ] Gateways and services emit security events with a stable schema.
- [ ] Events include actor/workload, tenant, route template, action, decision, and trusted timestamp.
- [ ] Credentials, tokens, and full sensitive payloads are never logged.
- [ ] Events can be grouped by actor, tenant, client, source, endpoint, and resource.
- [ ] Both short and long windows exist to catch bursts as well as slow behavior.
- [ ] Event time, ingest time, late events, and duplicate events are handled distinctly.
- [ ] Rules cover enumeration, scraping, credential attacks, token abuse, resource consumption, and business-flow abuse.
- [ ] Baselines account for time-of-day/week, tenant, client type, seasonality, and product changes.
- [ ] Detection combines multiple signals; never block solely on one weak signal.
- [ ] Alerts include severity, evidence, impact scope, and remediation guidance.
- [ ] Responses span observe, alert, throttle, step-up, hold, and block/revoke.
- [ ] False positives, allowlists, and exemptions have owners, reasons, and expirations.
- [ ] Event stores, dashboards, and audits enforce authorization, integrity protection, and retention.
- [ ] Metrics avoid high cardinality from user IDs or resource IDs.
- [ ] Tests cover abuse patterns, late/duplicate events, pipeline outages, and responses.
- [ ] Procedures exist to investigate and assess telemetry gaps during monitoring outages.

Tracking abuse patterns over time uncovers behaviors that single-request checks cannot see. When APIs emit structured security events, pipelines aggregate across multiple dimensions, detection blends rules with baselines, and responses scale with risk, organizations can catch scraping, enumeration, credential attacks, and business-flow abuse early while controlling false positives and protecting telemetry data.
