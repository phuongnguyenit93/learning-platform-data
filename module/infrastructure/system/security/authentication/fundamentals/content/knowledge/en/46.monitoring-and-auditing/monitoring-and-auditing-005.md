# Session metric

## 1. What is a session metric?

**Session metrics** are indicators measuring the state, lifecycle, performance, and security posture of authenticated sessions. They help operations teams answer questions such as: how many sessions are currently active, is creating and refreshing sessions stable, do revoked sessions become invalid in time, do session lifetimes adhere to policy, and are there signs of session hijacking?

A session represents state maintaining authentication across multiple requests. For web apps, a session is typically referenced by a random cookie and stored server-side. For mobile or APIs, an application might use an access token, a refresh token, or a session handle. Some systems use self-contained JWTs; others use opaque tokens and look up state at the authorization server. These models have distinct observability characteristics, so metrics must reflect the exact kind of session being measured.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, session metrics connect authentication, cookies, tokens, sign-in/sign-out, step-up, revocation, credential lifecycle, and trust boundaries. The goal is not merely counting sessions, but verifying that controls such as idle timeout, absolute lifetime, rotation, concurrent-session policies, and revocation operate as designed.

After this lesson, learners can:

- Distinguish session metrics, application metrics, security events, and audit records.
- Model the session lifecycle and its observable states.
- Define active sessions, session creation, refresh, expiry, and revocation.
- Measure idle timeout, absolute timeout, session age, and concurrent sessions.
- Monitor errors, latency, and availability of the session store.
- Detect session anomalies, token replay, and signs of account takeover.
- Design bounded-cardinality metric labels and protect privacy.
- Distinguish server-side sessions from JWTs/self-contained tokens.
- Build dashboards, alerts, and SLOs for the session service.
- Test metrics, lifecycle events, revocation propagation, and clock behavior.

## 2. Sessions and the lifecycle to measure

A session represents authentication state or a reference to that state. Depending on architecture, a session may live on the server, inside a token, or both.

A typical lifecycle:

1. A user or workload completes authentication.
2. The server creates a session or issues tokens.
3. The client sends the cookie/token on subsequent requests.
4. The session is used and may be renewed according to policy.
5. The session expires due to idle timeout or absolute lifetime.
6. The session may be revoked on logout, credential change, detected compromise, or admin action.
7. The session is eventually purged from the store or no longer accepted.

~~~mermaid
stateDiagram-v2
    [*] --> Created: Authentication success
    Created --> Active: Session issued
    Active --> Active: Valid request / refresh
    Active --> Expired: Idle or absolute timeout
    Active --> Revoked: Logout / admin / incident
    Active --> Invalidated: Credential or policy change
    Expired --> [*]
    Revoked --> [*]
    Invalidated --> [*]
~~~

Metrics should reflect meaningful state transitions. Merely counting session records in Redis can include uncleaned expired sessions, undeleted revoked sessions, or orphan records. The definition of `active` must rely on whether the system would actually accept the session.

### 2.1. A session is not synonymous with an access token

An access token is usually short-lived and used to call resource servers. A refresh token is used to obtain a new access token. A session may represent a login state outlasting any single access token.

Do not add access tokens, refresh tokens, and session cookies into a single “session count” metric if they do not share semantics. For example, one user session might produce many access tokens via refreshes; counting tokens inflates user session counts.

### 2.2. Session state by architecture

| Model | Where State Lives | Metrics to Watch |
| --- | --- | --- |
| Server-side session | Session store or database | Active records, lookup latency, TTL, eviction, revocation |
| Opaque access token | Authorization server/introspection store | Active/revoked tokens, introspection latency, cache freshness |
| JWT access token | Claims and signature; optionally denylist/session registry | Issuance, expiry, validation failures, revocation propagation |
| Refresh token family | Token family state at authorization server | Rotation, reuse detection, family revocation |
| Mobile device session | Backend session paired with device/key reference | Device enrollment, refresh, revocation, concurrent devices |
| Federated SSO session | IdP and relying party may hold separate sessions | IdP session, RP session, logout propagation |

Metric naming must state explicitly whether it measures sessions, access tokens, or refresh tokens. When an architecture has multiple layers, dashboards should display them separately.

## 3. How metrics, logs, traces, and audits differ

Different telemetry types answer different questions:

| Type | Question Answered | Example |
| --- | --- | --- |
| **Metric** | How is the system behaving over time? | Session creation rate, active session gauge, refresh failure ratio |
| **Log/event** | What happened in a specific event? | Session created, expired, revoked, refresh token reuse |
| **Trace** | Which components did a request traverse and where is it slow? | Login → session service → Redis → API gateway |
| **Audit record** | Who performed what security action, when, and with what result? | Admin revoked principal X's session per incident ticket |

A rising revocation metric can signal an incident, yet it does not reveal which session was revoked or who initiated it. Audit records answer that. Conversely, detailed audit logs do not replace metrics for spotting unusual upward trends.

Do not rely on logging raw session IDs as the sole way to link events. Use protected references and correlation IDs.

## 4. Core session metric groups

### 4.1. Session creation

Measures new sessions created over time:
- Total session creations.
- Creation rate per minute/second.
- Session creation success ratio per successful login attempt.
- Latency from successful authentication to session availability.
- Session creation errors by cause.

Sudden spikes in creation can stem from traffic surges, client retries, session fixation bugs, bot logins, or refresh errors unintentionally minting new sessions. Distinguish new login sessions from refresh token rotations or session renewals.

### 4.2. Active sessions

An active session is one currently considered valid and usable under policy at the time of measurement. Track:
- Total active sessions.
- Active sessions by application/tenant/environment.
- Distribution of active sessions per principal.
- Active sessions by device category if needed.
- Active sessions by session type.

This is typically a gauge—a point-in-time value. Do not calculate active sessions by summing `session-created` events and subtracting `session-expired` events if events can be dropped, duplicated, or reordered. If using an event stream, reconcile with the source of truth.

### 4.3. Session refresh

Track:
- Refresh attempts.
- Refresh successes.
- Refresh failures.
- Refresh success ratio.
- Refresh latency.
- Refresh token reuse detections.
- Token family revocations.
- Successful refresh token rotations.
- Errors due to expired token, revoked token, invalid signature, or client mismatch.

Rising refresh failures can indicate an authorization server outage, clock skew, broken key rotation, refresh token reuse, revoked sessions, or clients sending stale tokens after rotation. Use structured internal reason codes.

### 4.4. Session expiry

Track:
- Sessions expired due to idle timeout.
- Sessions expired due to absolute lifetime.
- Sessions rejected for being past expiry.
- Session records lingering past expected TTL.
- Cleanup lag.
- Distribution of session age at termination.
- Ratio of sessions ending via expiry versus logout/revocation.

Idle expiry and absolute expiry have distinct semantics. Do not merge them into a generic “expired” event if you need to verify each policy individually.

### 4.5. Session revocation

Track:
- Revoke requests.
- Revoke successes/failures.
- Revoke latency.
- Time from when revocation is requested until every resource server stops accepting the session/token.
- Sessions revoked by logout, password reset, MFA reset, admin action, or incident.
- Requests attempting to use an already revoked session.
- Cross-region revocation propagation delay.

This group is critical for account takeover response. A revoke API returning HTTP 200 does not prove the token is invalidated everywhere. Measure actual enforcement at resource servers or introspection/cache layers.

### 4.6. Concurrent sessions

Concurrent sessions are the simultaneous active sessions of a principal or principal group. Track:
- Distribution of sessions per principal.
- Ratio of principals exceeding limits.
- New sessions rejected due to policy.
- Old sessions evicted/replaced.
- New devices registered.
- Concurrent sessions by user, service account, or device class.

Do not assume multiple sessions are inherently malicious: users log in on mobile, laptop, and tablet simultaneously. Thresholds must fit policy and use cases. For service accounts, one workload may validly run many instances; limits must account for autoscaling.

## 5. Metric definitions and formulas

Metrics require a name, unit, semantics, source, aggregation, labels, and owner. Clear definitions prevent dashboards and alerts from being misinterpreted.

| Metric | Typical Type | Definition |
| --- | --- | --- |
| `session_created_total` | Counter | Total sessions successfully created |
| `session_creation_failed_total` | Counter | Total failed session creations |
| `session_active` | Gauge | Active sessions per source of truth or snapshot |
| `session_refresh_total` | Counter | Total refresh attempts, classified by result |
| `session_refresh_duration_seconds` | Histogram | Refresh processing duration |
| `session_expired_total` | Counter | Total expired sessions, classified idle/absolute |
| `session_revoked_total` | Counter | Total successful session revocations, classified by reason |
| `session_revoke_propagation_seconds` | Histogram | Time until revocation takes effect everywhere |
| `session_store_request_duration_seconds` | Histogram | Session store operation latency |
| `session_store_errors_total` | Counter | Session store access errors |
| `session_validation_failed_total` | Counter | Failed session validations by reason |
| `session_concurrent_per_principal` | Histogram | Distribution of concurrent sessions per principal |
| `session_age_seconds` | Histogram | Session age at termination/observation event |

### 5.1. Refresh success ratio

~~~text
refresh_success_ratio =
    successful_refreshes / total_refresh_attempts
~~~

Compute within the same time window and client/issuer scope. If the denominator is 0, display no data rather than 0% success. Separate errors caused by clients submitting stale tokens from system errors so alerts do not misfire.

### 5.2. Revoke success ratio

~~~text
revoke_success_ratio =
    successful_revoke_operations / revoke_attempts
~~~

This metric measures revoke operations accepted by the service. It does not yet measure how long until all verifiers stop accepting the token. Complement with propagation latency and post-revoke synthetic validation for end-to-end assessment.

### 5.3. Session churn

~~~text
session_churn_rate =
    (sessions_created + sessions_ended) / average_active_sessions
~~~

High churn can indicate sessions being created and destroyed continuously, token refreshes creating new sessions, clients failing to persist cookies, or bot login/logout activity. Define which states count as “ended” and avoid double-counting a session that was both revoked and expired.

### 5.4. Session age

~~~text
session_age_seconds = ended_at - created_at
~~~

Session age distribution helps evaluate timeout policies and spot overly long-lived sessions. For still-active sessions, current age can be sampled via snapshots while avoiding untrusted clocks. Do not use averages alone; histograms/percentiles reveal long tails.

### 5.5. Concurrent session distribution

You can measure active sessions per principal and emit histograms or quantiles. Avoid creating a separate time series per user ID due to cardinality and privacy. When investigating a specific principal, run access-controlled audit queries instead of using metric labels.

## 6. Idle timeout, absolute timeout, and session age

Session policies usually enforce at least two limits:

- **Idle timeout:** the session expires if no valid activity occurs within the specified period.
- **Absolute timeout:** the session expires after a maximum total duration since creation, regardless of activity or refreshes.

For example, an app has a 30-minute idle timeout and a 12-hour absolute lifetime. An active user avoids idle timeout yet must still re-authenticate after 12 hours.

Metrics should track:
- Sessions expired due to idle timeout.
- Sessions expired due to absolute timeout.
- Sessions rejected for exceeding age limits.
- Sessions extended after valid activity.
- Sessions kept alive by requests lacking business meaning.
- Session age distribution at logout/expiry.
- Sessions exceeding limits due to cleanup or clock bugs.

Do not let background polling or health checks automatically reset the idle timer if policy defines idle as human user activity. Explicitly define which requests count as activity.

### 6.1. Sliding expiration

Sliding expiration extends the idle deadline on qualifying activity. Monitor renewal counts, session store write frequency, and abnormally long-lived sessions.

If every request updates TTL, background traffic can keep sessions alive indefinitely. Consider throttling updates or extending only past a threshold, while ensuring timeout semantics never exceed policy.

### 6.2. Clock skew and expiry

Nodes with skewed clocks may evaluate session expiry differently. Use synchronized system time, monitor clock drift, and standardize units/timezones. For internal timeouts, monotonic clocks are suited for measuring elapsed time; cross-node timestamps usually require UTC wall clocks.

Clock offset and expiry rejection metrics help spot synchronization errors. Never inflate global timeouts to mask a single node with a drifting clock.

## 7. Session validation and errors

Track failed session validations:
- Missing cookie/session ID.
- Session does not exist.
- Session expired.
- Session revoked.
- Invalid signature/token.
- Wrong issuer/audience.
- Session binding or device key mismatch.
- CSRF validation failure on cookie-authenticated requests.
- Session store unavailable.
- Malformed token or cookie.

Internal reason-code classification aids root-cause analysis. Do not return detailed errors to callers if doing so could disclose account/session state.

Rising validation failures can stem from:
- Users returning with stale cookies.
- A deployment changing the session format.
- Clock skew.
- Cache/session store outages.
- Broken token signing key rotations.
- Credential stuffing or replay.
- Client apps sending old tokens after refresh rotation.

### 7.1. Do not treat every invalid session as an attack

Expired sessions or cleared cookies are normal behavior. Establish baselines by client, browser, release version, and time. Alert on spikes, distributions, and corroborating signals—not on every individual invalid session.

### 7.2. Validation latency

Measure latency by stage:
- Cookie/token parsing.
- Signature verification.
- Session store lookup.
- Introspection.
- Revocation check.
- Policy evaluation.

If p95/p99 spikes, users may experience login loops or API timeouts. Traces pinpoint slow dependencies; aggregate metrics track trends.

## 8. Session stores and infrastructure

For server-side sessions, the session store is a critical security and availability dependency. Monitor:
- Read/write latency.
- Error rate.
- Connection pool saturation.
- Timeouts/retries.
- Memory usage.
- Evictions.
- Expired key cleanup.
- Replication lag.
- Persistence/backup status if applicable.
- Failover and recovery time.

Unexpected evictions in the session store drop valid sessions prematurely. Stale replicas retaining revoked sessions allow requests to keep succeeding. A store outage causing verifiers to fail-open lets attackers bypass session validation.

### 8.1. Caches and source of truth

If local/distributed caches exist, clarify the source of truth. Revocation must invalidate caches or check sufficiently fresh version/status state. Measure propagation lag and stale acceptance.

Do not measure Redis availability alone; run synthetic checks that create a session, validate it, revoke it, and confirm all verifiers reject it.

### 8.2. Fail-open vs. fail-closed

For session authentication, store unavailability should normally result in temporary rejection or policy-driven retries, especially for sensitive operations. Failing open lets unverified requests pass through.

If the system has a degraded mode, define which endpoints may operate, which data is permitted, and maximum duration. Measure requests entering degraded mode and alert immediately if thresholds are crossed.

## 9. JWTs and session metrics

JWT access tokens are self-contained with claims and can be verified locally. Without a session registry or denylist, the server does not necessarily know how many tokens are currently valid or how to revoke issued tokens immediately.

JWT metrics can include:
- Access tokens issued.
- Token validation successes/failures.
- Expired/not-before rejections.
- Issuer/audience mismatches.
- Signature verification failures.
- Unknown Key IDs or signing key rotation issues.
- Refresh token rotation/reuse detections.
- Denylist lookup latency.
- Revocation event propagation.
- Token lifetime distribution.

Do not equate issued JWT count with active sessions. One session can have many access tokens; one token can serve many requests.

### 9.1. Token expiry and revocation

A signed JWT remains valid until `exp` unless verifiers check revocation state. For early revocation, systems can use:
- Short access token lifetimes.
- Opaque tokens with introspection.
- Session/version claims checked against state.
- Denylists or revocation registries.
- Sender-constrained tokens per profile.
- Event propagation to verifiers/caches.

Each option trades off latency, availability, privacy, and revocation speed. Metrics must measure the time from a revoke event to the first rejected verification.

### 9.2. Refresh token rotation

Monitor token families:
- Rotation successes.
- Reuse detections.
- Family revocations.
- Refreshes after revocation.
- Concurrent refresh races.
- Client retries after timeouts.

Reuse can indicate a copied token, or legitimate races/retries if clients mishandle rotation. Correlate by protected token family reference; never log raw refresh tokens.

## 10. Event schema for session lifecycle

Aggregate metrics must be backed by events with clear semantics. A lifecycle event can contain:
- Event type.
- UTC timestamp.
- Unique event ID.
- Pseudonymized session reference.
- Principal reference.
- Client/application reference.
- Session type.
- Authentication method/context category.
- Device category or workload reference if needed.
- Expiry mode.
- Reason code.
- Region/instance.
- Correlation/trace ID.
- Policy version.

Illustrative event example:

~~~json
{
  "event_type": "session.revoked",
  "event_id": "evt-8f2c",
  "occurred_at": "2026-11-22T08:30:00Z",
  "session_ref": "hmac:v3:7c91...",
  "principal_ref": "usr-ref:31a...",
  "client_id": "web-portal",
  "session_type": "server_side",
  "reason": "credential_reset",
  "region": "ap-southeast",
  "correlation_id": "req-19ac"
}
~~~

This is an illustrative schema. Do not include raw session IDs, cookies, tokens, or secrets in events. To link events, use keyed references with managed key versions and access controls.

### 10.1. Event time and processing time

Event time is when the event actually occurred; processing time is when the pipeline receives/processes it. Large gaps can signal queue lag, network delays, or clock skew.

Dashboards should distinguish the two. When computing session lifetimes, use trusted source timestamps and handle late/out-of-order events.

### 10.2. Event deduplication and ordering

An event may be resent due to retries or broker delivery semantics. Use event IDs and idempotent consumers to avoid counting a session revocation twice. Never assume an event stream is strictly exactly-once.

If `session.created` arrives after `session.revoked` due to reordering, consumers must respect event timestamps/versions and source-of-truth state—never resurrecting a session due to a late old event.

## 11. Metric naming, labels, and cardinality

Good metrics have stable names, explicit units, and bounded-value labels.

Examples:
- `session_events_total` with label `event_type`.
- `session_validation_total` with labels `result` and `reason_class`.
- `session_store_duration_seconds` with label `operation`.
- `session_active` with labels `application` and `environment`.
- `session_refresh_total` with labels `outcome` and `client_type`.

Avoid unbounded-value labels:
- `session_id`.
- `user_id`/email.
- IP address.
- Full URL or resource ID.
- Raw user-agent.
- Token ID or credential ID.
- Free-text error messages.

High cardinality raises storage costs, degrades query performance, and introduces personal data into the monitoring system.

### 11.1. Categorize instead of recording raw values

Instead of a raw user-agent label, use normalized browser or platform groups if genuinely needed. Instead of IP, use network class/region per policy. Instead of email, use client/tenant tier or aggregates.

To investigate a specific principal, query the audit store using authorized permissions and protected references. Metrics systems are not storage for identifying details.

### 11.2. Histograms and percentiles

Use histograms for latency, session age, and revocation propagation. Percentiles such as p50, p95, and p99 expose tail behavior; averages hide very slow requests.

Do not arbitrarily average percentiles across instances. Use histogram buckets or native histograms supported by the backend to compute population-wide percentiles.

## 12. Instrumentation and telemetry pipeline

A common pipeline:

~~~mermaid
flowchart LR
    A[Auth / Session Service] --> B[Metrics + Structured Events]
    A --> C[Trace Context]
    B --> D[Collector / Agent]
    C --> D
    D --> E[Metrics Backend]
    D --> F[Log / Event Store]
    D --> G[Trace Backend]
    F --> H[SIEM / Detection]
    E --> I[Dashboard / Alert]
    H --> I
~~~

### 12.1. Instrument where state is decided

The session service is the right place to record:
- Session creation.
- Session rotation.
- Refresh.
- Expiry.
- Revocation.
- Validation results.
- Store dependency results.

Do not instrument solely at the API gateway, because the gateway may not know when a session is renewed, revoked, or deleted in the backend.

### 12.2. OpenTelemetry and metrics backends

OpenTelemetry can standardize metrics, logs, and traces before exporting to observability backends. Keep instrument names, units, and attributes consistent. Do not put secrets or high-cardinality identifiers into span attributes.

Metrics backends like Prometheus excel at counters, gauges, and histograms; log/event stores or SIEMs handle detailed event queries. Choose backends based on retention, access controls, and auditability.

### 12.3. Sampling

Trace sampling cuts costs but can miss rare requests or failures. Use tail sampling favoring errors/high latency, or emit dedicated security events for critical actions like token reuse/revocation failures.

Do not rely on sampled traces to prove every session revocation was audited. Critical audits require dedicated delivery and retention mechanisms.

## 13. Session dashboards

Dashboards should answer operational questions rather than just displaying charts.

A layout can include:

**Overview**
- Current active sessions.
- Session creation rate.
- Refresh success ratio.
- Session validation failure ratio.
- Revoke success ratio.
- Session service availability.

**Lifecycle**
- Created, refreshed, expired, revoked over time.
- Idle vs. absolute expiry.
- Session age p50/p95/p99.
- Concurrent sessions distribution.

**Performance**
- Create/refresh/validate latency p50/p95/p99.
- Session store latency/errors/evictions.
- Introspection/cache latency.
- Revoke propagation delay.

**Security**
- Refresh token reuse.
- Invalid session spikes.
- Concurrent session anomalies.
- Login/session creation bursts.
- Revoked sessions still used.
- Session policy/config drift.

**Privacy and data quality**
- Event ingestion lag.
- Duplicate/out-of-order events.
- High-cardinality label count.
- Redaction test status.
- Retention/deletion job status.

### 13.1. Behavioral baselines

No single active session or refresh failure count fits every product. Baselines must be segmented by:
- Application/client.
- Environment.
- Region.
- User-facing vs. service-to-service.
- Peak hours and batch cycles.
- Client version.
- Session/token type.

Do not slice so finely that cardinality explodes or individual user activity can be inferred. Use aggregates and appropriate access controls.

## 14. Alerting and detection

Alerts must tie to impact, baselines, and actionability. Do not alert on routine session expirations, as expiry is normal behavior.

Key signals:
- Sudden session creation spikes inconsistent with traffic.
- Refresh failure ratio exceeding thresholds.
- Session store latency/errors rising.
- Revoke propagation slower than SLA.
- Revoked sessions still being accepted.
- Rising refresh token reuse.
- Unusual concurrent sessions.
- Session age exceeding absolute lifetime.
- Cleanup lag leaving expired records behind long-term.
- Event ingestion delayed or dropped.
- Invalid sessions spiking alongside credential stuffing signals.

### 14.1. Illustrative alert logic

~~~text
alert RefreshFailureHigh:
    refresh_attempts >= minimum_sample
    AND refresh_failure_ratio > configured_threshold
    FOR sustained_window

alert RevokePropagationSlow:
    p95(revoke_propagation_seconds) > revoke_slo
    FOR sustained_window

alert RevokedSessionAccepted:
    accepted_request_with_revoked_session > 0
~~~

Conditions and thresholds are templates only. Tune for traffic, SLOs, false positives, and risk level. For a revoked session being accepted, even a single occurrence may warrant an incident depending on the API.

### 14.2. Detection does not mean automatic account lockout

A concurrent session spike may just be a user switching devices or a retrying client. Detections should combine multiple signals and risk policies:
- Trigger an alert or step-up.
- Revoke a specific session.
- Revoke all sessions when evidence of compromise exists.
- Require reauthentication.
- Temporarily restrict sensitive actions.
- Send a security notification.

Never permanently lock an account solely from one new IP or device.

## 15. SLOs for the session service

The service can define SLIs/SLOs:
- Availability of session create/validate/refresh.
- p95/p99 latency for validation.
- Refresh success ratio under healthy dependency conditions.
- Revoke propagation time.
- Rate of requests falsely rejected due to session store errors.
- Event delivery completeness/lag.
- Session expiry enforcement correctness.

Internal targets might require p95 validation below a threshold and p99 revocation propagation within a time limit. Specific numbers depend on architecture and risk acceptance, never a single global constant.

### 15.1. Security SLIs differ from availability SLIs

A session service can achieve high availability yet remain insecure if revocation is slow or sessions outlive policy. Therefore, measure all four:
- **Availability:** can sessions be created/verified?
- **Correctness:** are valid sessions accepted and expired/revoked sessions rejected?
- **Security effectiveness:** do revocation, rotation, and timeouts take effect within required timeframes?
- **Privacy:** does telemetry avoid leaking credentials and identifiers?

## 16. Privacy and auditing in session telemetry

Session metrics and audits can reveal when users log in, which devices they use, where they are, and how they use services. Ensure:
- Never log raw session IDs or tokens.
- Use pseudonymous references with keyed HMACs for correlation.
- Never use user ID/email/IP as metric labels.
- Reduce location precision when unnecessary.
- Restrict retention and read permissions.
- Separate aggregate metrics from audit details.
- Redact cookies and Authorization headers at the source.
- Never log biometric templates or OTPs.
- Maintain deletion/retention workflows for logs, traces, and event stores.
- Audit accesses to audit data.

### 16.1. Minimal audit event

An audit record for revocation may include:
- Actor: user, admin, or security automation.
- Affected subject/session reference.
- Action: revoke session.
- Reason category.
- Timestamp.
- Result.
- Correlation/incident reference.
- Policy version or approval reference if required.

There is no need to store session cookies to prove revocation occurred. Use protected references and store mappings separately when legitimate investigative needs exist.

### 16.2. Integrity and access control

Critical audit records should be protected from unauthorized modification or deletion via append-only write paths, storage policies, retention locks, or appropriate integrity mechanisms. Never allow an application service account that writes audit records to also delete its own history.

## 17. Distributed sessions and multi-region

In multi-instance or multi-region deployments, session state and revocation must be consistent enough to meet security requirements.

Challenges:
- Session created in region A while requests arrive in region B.
- Cache B has not yet received the revoke event.
- Events arrive late or out of order.
- Clock skew causes inconsistent expiry evaluation.
- Replication lag skews active gauges.
- Session store failover drops or resurrects state.
- Retries produce duplicate events.

### 17.1. Revoke propagation

Measure elapsed time from when revocation commits at the source of truth until:
- Caches are invalidated.
- Introspection returns inactive.
- Resource servers reject the token/session.
- All regions have received the event.

Synthetic sessions can be used: create, revoke, then send verification requests from multiple regions. This verifies actual enforcement rather than just measuring how fast the revoke API responded.

### 17.2. Eventual consistency

When using eventual consistency, define a maximum stale window. Sensitive APIs may require online status or version checks. Lower-risk content may tolerate a brief propagation window under policy.

Never describe a system as having “instant revocation” if caches or replicas still accept tokens for several minutes.

### 17.3. Session cleanup and orphan records

Cleanup jobs can periodically purge expired records. Track:
- Cleanup duration.
- Records scanned/deleted.
- Cleanup failures.
- Oldest expired record age.
- Orphan record count.
- Job last-success timestamp.

Records surviving past expiry do not mean the session is valid, yet they can skew active counts or bloat storage. Validation must rely on expiry/state, never on mere record existence.

## 18. Incident response based on session metrics

When session metrics flag an anomaly:

1. Identify the metric, scope, start time, and impact.
2. Check deployments, traffic spikes, client versions, and dependencies.
3. Correlate lifecycle events and audit records.
4. Identify affected principals/clients/regions using controlled references.
5. Check for refresh token reuse, session replay, and revoked-session acceptance.
6. Revoke sessions/tokens/device keys when signs of compromise exist.
7. Verify revocation propagation across all verifiers.
8. Assess side effects and accessed data.
9. Restore the session service or store per runbook.
10. Add regression tests, tune alerts, and document an incident review.

Never put raw session IDs or tokens into tickets/chats. Share correlation references and restrict lookup permissions.

## 19. Example: detecting session hijacking

A SaaS application observes concurrent sessions rising rapidly across a group of accounts, refresh token reuse increasing, and some requests still succeeding after session revocation.

Investigation:
1. Dashboards show session creation spiking without a matching rise in login successes.
2. The refresh service records token family reuse from a different client/device context.
3. Audits show several sessions were revoked following password resets.
4. Synthetic validation reveals one region still accepts revoked sessions due to un-invalidated caches.
5. The team isolates the faulty region/cache and revokes affected token families.
6. The backend re-verifies session status before sensitive actions.
7. Notifications are sent to affected users.
8. Regression tests validate concurrent refresh, replay, and multi-region revocation.

~~~mermaid
flowchart TD
    A[Concurrent sessions rise] --> B[Refresh token reuse rises]
    B --> C[Correlate lifecycle events and audits]
    C --> D{Verifier still accepts revoked session?}
    D -- Yes --> E[Isolate cache/region and revoke]
    D -- No --> F[Investigate client retries or legitimate behavior]
    E --> G[Verify all regions via synthetic requests]
    F --> H[Tune baseline/risk rules]
    G --> I[Assess side effects and notify]
    H --> J[Regression tests and incident review]
    I --> J
~~~

Metrics are detection signals and do not by themselves conclude which accounts are compromised. Combine audits, traces, threat intelligence, and business impact verification.

## 20. Testing session metrics

| Test Case | Expected Result |
| --- | --- |
| Login creates session successfully | Counter increments strictly once |
| Login fails | No active session created |
| Session refresh succeeds | Refresh success rises; not counted as a new session unless one is created |
| Refresh token reuse | Reuse event/metric rises and family policy is enforced |
| Idle timeout | Session ends per idle policy |
| Absolute timeout | Session expires despite continuous activity |
| Logout | Session revoke/end event recorded |
| Password reset | Related sessions revoked per policy |
| Admin revoke | Actor, reason, and outcome audited |
| Revoke propagation | Verifiers reject within SLA |
| Revoked session request | Rejected with corresponding metric |
| Session store timeout | Error/latency rises, does not fail-open outside policy |
| Cache eviction | Does not resurrect or accept invalid sessions |
| Duplicate lifecycle event | Consumer does not double-count |
| Out-of-order event | Session is not resurrected by an older event |
| Clock skew | Expiry handled consistently with telemetry |
| Concurrent sessions exceed limit | Policy and alert trigger properly |
| Multi-region revoke | All regions reject the session after propagation |
| JWT access token refresh | Each access token not counted as a session |
| Session cleanup | Expired records purged and cleanup lag measured |
| Metric label audit | No user ID, session ID, email, or raw IP |
| Log/trace inspection | No raw cookies or tokens present |
| Dashboard empty traffic | Does not display misleading success ratio when denominator is 0 |
| Low-sample alert | Does not fire on a few isolated requests below minimum conditions |
| Synthetic session check | Create → validate → revoke → reject verified end-to-end |

### 20.1. Testing metric accuracy

Compare metrics against the source of truth in a test environment:
- Create \(N\) known sessions.
- Refresh a subset of sessions.
- Revoke a subset.
- Let a subset hit idle timeout.
- Let a subset reach absolute lifetime.
- Inject duplicate/out-of-order events.
- Reconcile active counts and lifecycle counters.

Never use production accounts or real sessions as test fixtures. Tests must also cover dropped events and store unavailability.

## 21. Review checklist

| Question | Sign of Good Design |
| --- | --- |
| Are sessions clearly defined? | Separates sessions, access tokens, and refresh tokens |
| Do active sessions have clear semantics? | Counts only states actually accepted by verifiers |
| Are lifecycle events emitted? | Create, refresh, expire, revoke, invalidate |
| Are idle/absolute timeouts separated? | Metrics distinguish each policy |
| Is refresh reuse monitored? | Token families and client retries are analyzed |
| Is revocation effectiveness measured? | Propagation to all verifiers/regions |
| Are concurrent sessions baselined? | Segmented by principal class/use case, no single global threshold |
| Is the session store monitored? | Latency, errors, evictions, replication, and cleanup |
| Are JWTs counted properly? | Token issuance not equated to session creation |
| Is the event schema standardized? | Timestamps, event ID, reason, and correlation |
| Are duplicate/out-of-order events handled? | Idempotency and state versioning |
| Do metric labels have bounded cardinality? | No session/user IDs or raw IPs |
| Is privacy protected? | Pseudonymous references, retention, and access controls |
| Do dashboards answer operational questions? | Lifecycle, latency, security, and data quality |
| Are alerts actionable? | Baselines, sample thresholds, owners, and runbooks |
| Do SLOs cover security correctness? | Revocation, expiry, and validation correctness |
| Do audits have integrity? | Write/delete permissions separated with traceability |
| Is multi-region tested? | Revoke propagation and clock consistency |
| Is there an incident response workflow? | Triage, revoke, verify, notify, and review |
| Are there regression tests? | Replay, timeouts, outages, duplicates, and privacy |

### Self-check scenarios

**Scenario 1:** A user has one login session but has received 10 access tokens via refreshes. Should the dashboard show 10 active sessions?

**Answer:** No. Access tokens and sessions have different lifecycles. Dashboards must count sessions according to system semantics rather than counting each access token as a user session.

**Scenario 2:** The revoke API returns success. Can you conclude all regions immediately reject the session?

**Answer:** No. Measure revocation propagation and check verifiers/caches in each region via synthetic requests or equivalent telemetry.

**Scenario 3:** A session record still exists in Redis after its idle timeout. Is the session still active?

**Answer:** Not necessarily. Active status must rely on expiry/state and validation decisions, not merely record existence.

**Scenario 4:** A metric uses `user_id` as a label to count sessions per user. What is the problem?

**Answer:** Cardinality explodes and the metrics system stores personal identifiers. Use histograms/aggregates; investigate a specific principal via the audit store using protected references and access controls.

**Scenario 5:** Refresh failures spike after a new client release. Should all user sessions be revoked immediately?

**Answer:** Not automatically. Check client version, reason codes, token rotation, and dependencies first. It may be a retry bug or stale-token bug; perform broad revocation only with evidence of compromise or policy mandate.

**Scenario 6:** A JWT has a future `exp`, but the account was just disabled. Which metric helps verify the lock took effect?

**Answer:** Monitor revocation/status propagation and run synthetic requests against resource servers. If verifiers check only signatures/`exp`, the JWT may remain accepted until expiry.

**Scenario 7:** A service account has hundreds of sessions due to autoscaling. Can the same concurrent session threshold as user accounts be used?

**Answer:** No. Baselines and policies must distinguish human principals from workload identities and account for legitimate instance counts.

## 22. Key Takeaways

**Session metrics measure the lifecycle, state, performance, and security effectiveness of authenticated sessions.** Distinguish sessions from access tokens/refresh tokens; define active sessions by what verifiers actually accept; measure creation, refresh, idle/absolute expiry, revocation, concurrent sessions, validation, and session-store health.

Metrics reveal trends; lifecycle events explain occurrences; traces pinpoint paths and latency; audits record actor, action, result, and reason for investigation. Crucially, a successful revoke API call is not enough: measure propagation across all verifiers. Keep label cardinality bounded, never log raw session IDs/tokens, protect audit integrity, and enforce appropriate retention. Dashboards, alerts, SLOs, and synthetic tests must validate both availability and the correctness of timeouts, rotation, and revocation in distributed environments.
