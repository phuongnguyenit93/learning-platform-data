# Refresh Reuse Detection Metrics

## Objectives

Refresh tokens typically have a longer lifetime than access tokens and are used to obtain new access tokens. When an authorization server enforces **refresh token rotation**, each successful refresh consumes the old token and issues a successor token. If an already-consumed refresh token reappears in a new request, it may indicate token theft and replay.

**Refresh reuse detection metrics** help operations teams observe how often refresh token reuse is detected, the scope of impact, token family revocation actions, and abnormal changes over time. Metrics must support incident detection without turning tokens, users, or tenants into high-cardinality labels.

After this lesson, you will be able to:

- Describe how rotation and reuse detection generate security signals.
- Select metrics capturing refresh requests, rotations, reuse events, token family revocations, and latency.
- Design bounded-cardinality metric labels that exclude tokens or personal identifiers.
- Record security events sufficient for investigation without storing raw bearer or refresh tokens.
- Build dashboards and alerts based on rate, reuse ratio, and revocation actions.
- Distinguish true replay from concurrent requests, retries, or client misconfiguration.
- Test that reuse detection is recorded and token families are handled according to policy.

## 1. How Does Refresh Token Rotation Generate a Reuse Signal?

Refresh tokens allow a client to obtain new access tokens without requiring the user to sign in again. Because refresh tokens are high-value credentials, the authorization server must limit the impact of theft and reuse.

With rotation, each token is used only once in a normal flow:

1. The client sends the current refresh token, denoted `RT₀`.
2. The authorization server verifies the token, client binding, and token family state.
3. The server marks `RT₀` as consumed and issues a new access token along with the next refresh token `RT₁`.
4. The client stores `RT₁` and discards `RT₀`.
5. If `RT₀` is sent again after being consumed, the server detects the reappearance of the old token and records a reuse event.

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Family Store
    C->>AS: Refresh with RT0
    AS->>DB: Check RT0 and family state
    DB-->>AS: RT0 is valid
    AS->>DB: Atomically consume RT0, create RT1
    AS-->>C: New access token + RT1
    C->>AS: Resend consumed RT0
    AS->>DB: Look up RT0
    DB-->>AS: RT0 already consumed
    AS->>DB: Record reuse, apply revoke policy
    AS-->>C: Reject refresh
~~~

Once reuse is confirmed, the authorization server can revoke the refresh token family or related descendant tokens per policy. This limits an attacker's ability to keep using new tokens obtained by the legitimate client.

**A JWT with a valid signature does not by itself indicate whether it has already been used.** To detect replay of JWT refresh tokens, the system still requires server-side state, such as `jti`, token family, and consumed status. With opaque refresh tokens, the server typically stores a secure fingerprint/hash alongside token state. A purely stateless system cannot reliably determine whether a token was previously used once simply by checking its signature.

### Reuse Differs from Invalid Tokens

Not every failed refresh request is reuse:

| Case | Meaning | Increments Reuse Metric? |
| --- | --- | --- |
| Consumed token is resent and family is recognized | Replay signal present | Yes |
| Expired token | Past validity window | No |
| Explicitly revoked token | No longer permitted for use | No, unless policy classifies separately with evidence of reuse |
| Non-existent or malformed token | Token unrecognized | No |
| Invalid signature/token binding | Token failed authentication | No |
| Current token refreshed successfully | Normal rotation | No |
| Second request arrives concurrently with the first | Could be race/retry or replay | Classify according to atomic state transition result |

Event definitions must be strict. If every refresh failure is lumped into `reuse_detected`, dashboards will exaggerate risk and alerts will lose value.

## 2. Defining Events and Lifecycle States to Measure

Before creating metrics, align on refresh token states:

- `issued`: token has been issued.
- `active`: token is currently usable.
- `consumed`: token was used during a rotation.
- `revoked`: token was revoked per policy.
- `expired`: token has expired.
- `reuse_detected`: a token in the consumed state reappeared in a new request and was identified as reuse.

A token family links refresh tokens issued across rotations for the same grant session. For example:

~~~text
family F
  RT0: active → consumed
  RT1: active → consumed
  RT2: active → revoked  (after RT0 reuse is confirmed)
~~~

Key signals include:

1. Refresh request counts and their outcomes.
2. Successful rotations.
3. Confirmed reuse events.
4. Token families revoked due to reuse.
5. Latency of the refresh operation.
6. Token family store, transaction, or dependency errors affecting reuse detection capability.

Measure both the **security signal** and the **health of the detection mechanism**. If the database checking family state fails and the server fails closed, dependency-error metrics distinguish an infrastructure-driven wave of rejections from a real replay wave.

## 3. Recommended Metric Set

The metric names below follow Prometheus conventions. Depending on the instrumentation library, internal names may be transformed upon export.

| Metric | Type | Meaning |
| --- | --- | --- |
| `security_refresh_token_requests_total` | Counter | Total refresh requests, classified by outcome |
| `security_refresh_token_rotations_total` | Counter | Number of successful rotations |
| `security_refresh_token_reuse_detected_total` | Counter | Number of confirmed reuse events |
| `security_refresh_token_family_revocations_total` | Counter | Number of token families revoked, classified by reason |
| `security_refresh_token_family_revocation_failures_total` | Counter | Number of failed family revocations or transaction rollbacks |
| `security_refresh_token_validation_failures_total` | Counter | Non-reuse verification failures, e.g., expired or invalid binding |
| `security_refresh_token_store_errors_total` | Counter | Errors reading/writing token family state |
| `security_refresh_token_request_duration_seconds` | Histogram | Refresh request processing latency |
| `security_refresh_token_active_families` | Gauge | Number of active families, if accurately and affordably computable |

Counters increase monotonically during a process lifetime and may reset on restart. Use `rate()` or `increase()` for time-series analysis rather than subtracting raw values across scrapes.

### Bounded-Cardinality Metric Labels

Suitable labels usually have small, stable value sets:

| Label | Example Values | Notes |
| --- | --- | --- |
| `outcome` | `success`, `invalid`, `expired`, `reuse_detected`, `revoked`, `store_error` | Application-controlled enum |
| `client_class` | `web`, `mobile`, `service`, `unknown` | Normalized client group |
| `issuer` | `primary`, `partner_a` | Configured alias with bounded count |
| `reason` | `reuse`, `admin_revocation`, `logout`, `compromise_response` | Enum only |
| `environment` | `prod`, `staging` | May come from resource attributes |

Do not put the following values into labels:

- Raw refresh tokens, access tokens, JWTs, `jti`, or arbitrary `kid`s.
- Token family ID, session ID, request ID, or trace ID.
- User ID, email, subject, or unbounded tenant IDs.
- IP addresses, raw user-agents, or URLs with dynamic paths.
- Exception messages or reason strings supplied by external input.

Every new label value can create another time series. Using family ID or user ID as a label can grow series count with user population, putting pressure on Prometheus while exposing identifying data.

If you need to investigate a specific family, use structured security events or an access-controlled logging system; never use metric labels as a substitute for logs.

### Consistent Request and Reuse Counting

One design is for every refresh request to increment `security_refresh_token_requests_total` exactly once with its final outcome. A reuse event also increments `security_refresh_token_reuse_detected_total` separately to provide a dedicated security metric.

~~~text
successful refresh:
  requests_total{outcome="success"} += 1
  rotations_total += 1

expired token:
  requests_total{outcome="expired"} += 1
  validation_failures_total{reason="expired"} += 1

confirmed reuse:
  requests_total{outcome="reuse_detected"} += 1
  reuse_detected_total += 1
  family_revocations_total{reason="reuse"} += 1
~~~

Assign a single component to own metric emission so the same event is not incremented twice when exceptions propagate across layers. If a transaction fails to commit, do not record that the family was successfully revoked; keep a separate metric for revocation attempts/failures when needed.

## 4. Instrumentation with Micrometer

The example below illustrates recording metrics with Micrometer. `outcome`, `clientClass`, and `reason` must be enums or values normalized from an allowlist, never copied verbatim from requests.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

enum RefreshOutcome {
    SUCCESS,
    INVALID,
    EXPIRED,
    REUSE_DETECTED,
    REVOKED,
    STORE_ERROR
}

final class RefreshTokenMetrics {

    private final MeterRegistry registry;

    RefreshTokenMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recordRequest(
        RefreshOutcome outcome,
        String clientClass,
        Duration duration
    ) {
        String safeClientClass = normalizeClientClass(clientClass);
        String safeOutcome = outcome.name().toLowerCase();

        Counter.builder("security.refresh.token.requests")
            .tag("outcome", safeOutcome)
            .tag("client_class", safeClientClass)
            .register(registry)
            .increment();

        Timer.builder("security.refresh.token.request.duration")
            .tag("outcome", safeOutcome)
            .tag("client_class", safeClientClass)
            .register(registry)
            .record(duration);
    }

    void recordReuse(String clientClass) {
        Counter.builder("security.refresh.token.reuse.detected")
            .tag("client_class", normalizeClientClass(clientClass))
            .register(registry)
            .increment();
    }

    void recordFamilyRevocation(String reason) {
        Counter.builder("security.refresh.token.family.revocations")
            .tag("reason", normalizeReason(reason))
            .register(registry)
            .increment();
    }

    private String normalizeClientClass(String value) {
        if ("web".equals(value)) return "web";
        if ("mobile".equals(value)) return "mobile";
        if ("service".equals(value)) return "service";
        return "unknown";
    }

    private String normalizeReason(String value) {
        if ("reuse".equals(value)) return "reuse";
        if ("logout".equals(value)) return "logout";
        if ("admin_revocation".equals(value)) return "admin_revocation";
        return "other";
    }
}
~~~

Micrometer metric names are exported according to registry rules. For example, dot-separated names may be converted to Prometheus names with underscores and a `_total` suffix for counters. Verify actual names on the scrape endpoint or via the registry before writing PromQL.

Example usage in the handler layer:

~~~java
try {
    RefreshResult result = refreshService.rotate(rawRefreshToken);
    metrics.recordRequest(
        RefreshOutcome.SUCCESS,
        clientClass,
        elapsedSince(startedAt)
    );
    return result;
} catch (RefreshTokenReuseException ex) {
    metrics.recordReuse(clientClass);
    metrics.recordRequest(
        RefreshOutcome.REUSE_DETECTED,
        clientClass,
        elapsedSince(startedAt)
    );
    throw ex;
}
~~~

This is a condensed illustration. In a real application, ensure metrics are recorded only once at the request handling boundary. If the service already recorded reuse and the controller records it again when catching the exception, the counter will double-count. Metric names and labels must be standardized inside a single instrumentation component.

## 5. Security Events for Investigating Reuse

Metrics answer **how often an event happens and its trend**. When you need to know which event occurred, which family was affected, and what action took place, structured security events are required.

Example event:

~~~json
{
  "event.name": "oauth.refresh_token.reuse_detected",
  "event.outcome": "failure",
  "event.severity": "high",
  "timestamp": "2026-11-23T10:15:30Z",
  "issuer_alias": "primary",
  "client_class": "mobile",
  "token_family_ref": "hmac:rotating-reference",
  "token_generation": 2,
  "action": "family_revocation_committed",
  "correlation_id": "request-correlation-id"
}
~~~

These fields illustrate structure; include only data the system actually has and is permitted to store. `token_family_ref` should be a pseudonymous reference generated using HMAC with a separately managed key rotatable per policy. Do not use a raw hash of the token as a metric label or public ID. Pseudonymous references can still be sensitive data and require restricted access and retention limits.

**Never log:**

- `Authorization` headers or cookies containing tokens.
- Raw access tokens, refresh tokens, or complete JWTs.
- Private keys, client secrets, passwords, or verification codes.
- Unnecessary sensitive claims such as email, real name, or profile data.
- Request/response bodies that may contain tokens.

Emit events after critical actions have a clear outcome. For instance, emit `family_revocation_committed` only after the revocation transaction commits; if it has only started, use `family_revocation_attempted` and record the final outcome afterward. This avoids dashboards reporting revocation as completed when the database rolled back.

### Distinguishing Metrics, Logs, and Traces

| Signal | Question Answered | Appropriate Data |
| --- | --- | --- |
| Metric | How many reuse events? Is there an abnormal spike? | Counters, histograms, enum labels |
| Security log/event | Which family was affected? What action committed? | Events with pseudonymous reference, reason, outcome |
| Trace | Which services did the request traverse and where was it slow? | Spans and correlation ID, never carrying tokens |

Trace attributes must also follow data protection rules. Never attach raw tokens to spans, baggage, or exceptions. If a trace must link to a security event, use a server-generated correlation ID with proper access and retention policies.

## 6. Dashboards for Monitoring Refresh Reuse

A useful dashboard should answer four groups of questions.

### Event Magnitude

- Reuse detections per minute/hour.
- Number of token families revoked due to reuse.
- Reuse ratio over total refresh requests.
- Breakdown by low-cardinality issuer alias and client class.

### Refresh Flow Health

- Total refresh requests and success/failure rates.
- Successful rotations.
- p50, p95, p99 latency.
- Token family store read/write errors.
- Timeouts or database errors preventing the server from determining token state.

### Response Effectiveness

- Family revocation attempts versus committed revocations.
- Revocation failures or transaction rollbacks.
- Time from reuse detection to revocation commit.
- Subsequent rejected requests from already-revoked families, if measurable.

### Group Breakdown

Compare `client_class`, issuer alias, environment, or deployment version. Do not drill down by adding user ID, token family ID, or IP to metric labels; use access-controlled security events when specific investigation is required.

## 7. PromQL and Alerting

The examples below assume the exporter produces the Prometheus metric names shown earlier. Adjust names to match your actual scrape output.

### 5-Minute Reuse Rate

~~~promql
sum by (issuer, client_class) (
  rate(security_refresh_token_reuse_detected_total[5m])
)
~~~

This graph highlights sudden spikes. If the metric does not carry an `issuer` label, omit it from the grouping clause.

### Reuse Ratio over Refresh Requests

~~~promql
sum by (client_class) (
  rate(security_refresh_token_reuse_detected_total[5m])
)
/
clamp_min(
  sum by (client_class) (
    rate(security_refresh_token_requests_total[5m])
  ),
  0.000001
)
~~~

This ratio is meaningful when the request and reuse counters share the same scope, counting semantics, and time window. Use `clamp_min` to avoid division by zero; do not treat ratios at extremely low traffic as stable estimates.

### Failed Revocations

~~~promql
sum by (reason) (
  rate(security_refresh_token_family_revocation_failures_total[5m])
)
~~~

If the system lacks a dedicated revocation-failure counter, add one rather than inferring failures because revoked families are fewer than reuse events. Those two metrics can have different scopes or commit timing.

### Example Alert Rules

~~~yaml
groups:
  - name: refresh-token-security
    rules:
      - alert: RefreshTokenReuseDetected
        expr: |
          sum by (issuer, client_class) (
            increase(security_refresh_token_reuse_detected_total[5m])
          ) >= 3
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Refresh token reuse detected"
          description: "Reuse events crossed the configured threshold."

      - alert: RefreshTokenFamilyRevocationFailure
        expr: |
          sum(rate(security_refresh_token_family_revocation_failures_total[5m])) > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Refresh token family revocation is failing"
          description: "Investigate token-store or transaction failures."
~~~

The threshold of `3` in the example is solely to illustrate syntax. Low-user environments may need to alert on a single confirmed event; high-client systems may need dedicated thresholds and baselines. Even a single confirmed reuse is a security signal worth reviewing when it has not crossed an aggregate paging threshold.

Separate alerts into two categories:

- **Security alert:** confirmed reuse occurred, especially when a family was revoked.
- **Reliability alert:** state checks or family revocation are failing, preventing the server from enforcing safe policy.

Do not use a single alert for both replay and database outages because on-call responders must take different actions.

## 8. Distinguishing Replay from Race Conditions and Retries

A client can send two nearly simultaneous refresh requests due to:

- Two threads reading the same refresh token concurrently.
- A mobile app retrying when the first response was lost.
- A proxy or gateway unexpectedly retrying the request.
- Multiple client instances sharing one session.
- A user opening multiple tabs where each tab attempts to refresh.

Under strict rotation, the first request may consume `RT₀` and issue `RT₁`; the second request arriving immediately afterward sees `RT₀` already consumed. In terms of state, this is a repeat usage; in terms of root cause, it could be a legitimate race or a stolen token. Metrics alone cannot prove who the attacker is.

### Ensure Atomic State Transitions

Token validation and consumption must be atomic. Conceptual example:

~~~sql
UPDATE refresh_token
SET status = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE token_id = :token_id
  AND status = 'ACTIVE';
~~~

If the updated row count is 1, that request won the right to consume the token. If 0, the server must read authoritative state to distinguish `expired`, `revoked`, `unknown`, and `previously consumed`. Never use an unlocked read-then-write operation because two concurrent requests could both see the token as active and fork the token family into two branches.

### Choose Concurrency Policies Deliberately

- Use transactions/compare-and-set or equivalent storage primitives so only one request wins.
- Avoid automatic refresh retries across multiple layers without an idempotency contract.
- Consider client-side single-flight: only one refresh request in flight per session at a time.
- If idempotent retries are needed, design an idempotency key and safe result replay; do not allow arbitrary reuse of old tokens within a broad grace period.
- Record observable race/retry signals without automatically labeling every reuse as malicious.
- Family revocation policies must match the threat model and impact on legitimate users.

A grace period may reduce false positives, but it also widens the replay window. Use one only after analyzing risks, client constraints, and how idempotent responses are protected. Never add a grace period solely to make a dashboard look quieter.

## 9. From Metrics to Response Workflow

When reuse is confirmed, a response workflow can include:

1. Identify the event and associated issuer/client class.
2. Verify whether family revocation has committed.
3. Correlate security events sharing the pseudonymous reference and correlation ID.
4. Check for retry/race indicators via client version, request timing, or deployments.
5. Inspect subsequent requests from the revoked family.
6. If compromise is indicated, execute incident response: revoke related sessions, require re-authentication, and investigate the leak source.
7. Document root cause and update policies, clients, or alerts.

Do not automatically lock out an entire user or tenant merely because a metric rose. Scope response actions based on evidence, the affected token family, and authorization server policy.

### Metrics Serve Investigation, Not Final Verdict

A spike in reuse can stem from an attack, a client bug, multiple instances sharing a token, or retries after timeouts. Combine metrics with events, traces, client versions, and deployment schedules to determine root cause. Never infer an attacker's identity or address from a single counter alone.

## 10. Testing Instrumentation and Reuse Detection

Tests must cover both token state and telemetry. Do not assert only a `401` response; verify that metrics are accurate and other errors are not misrecorded as reuse.

| Scenario | Expected State | Metric/Event |
| --- | --- | --- |
| Active refresh token used for the first time | Rotation succeeds, next token issued | `requests` success + `rotations` increment |
| Consumed refresh token used again | Rejected; family revoked per policy | `reuse_detected` increments; `family_revocation` committed increments if commit succeeds |
| Expired token | Rejected | Outcome `expired`; `reuse` does not increment |
| Admin-revoked token | Rejected | Outcome `revoked`; reason `admin_revocation` |
| Non-existent token | Rejected | Outcome `invalid`; `reuse` does not increment |
| Two concurrent requests | Only one request consumes successfully | One rotation; the other classified per concurrency policy |
| Database error reading state | Fail closed | `store_error` increments; do not record `reuse` if unconfirmed |
| Database rollback during revocation | Do not report revocation committed | `revocation_failure` increments or attempted/failed event emitted |
| Retry request after timeout | Per idempotency/concurrency policy | Telemetry indicates retry/race if signal exists |

### Verifying No Token Leakage

In log-capture and metric-registry tests, verify:

- No raw refresh tokens in messages, tags, or attributes.
- No `Authorization` headers or cookies.
- No token family ID, user ID, or tenant ID in metric labels.
- `outcome`, `client_class`, and `reason` labels accept only allowlisted values.
- Security events store only pseudonymous references when correlation is needed, with retention rules applied.
- Reuse counter increments exactly once per confirmed event.
- Revocation committed counter increments only after the transaction commits.

### Testing Alerts

Use test metric fixtures or rule tests to verify:

- A reuse burst crossing the threshold fires an alert.
- A single reuse remains discoverable in dashboards/events even below the paging threshold.
- Revocation failures trigger a separate reliability alert.
- Low traffic does not produce infinite ratios from a zero denominator.
- Labels do not proliferate series per user, token, or request.

## 11. Common Observability Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Merging all refresh failures into reuse | False alerts and inaccurate metrics | Separate `invalid`, `expired`, `revoked`, `reuse`, `store_error` |
| Measuring only requests without measuring family revocation | Unknown whether security response completed | Measure attempt, committed, and failure |
| Using token ID/user ID as labels | High cardinality and identity leakage | Use enum labels; correlate in security events |
| Logging raw refresh tokens for debugging | Tokens can be harvested from logs | Log only event metadata and pseudonymous references |
| Counting reuse across multiple layers | Counter increments multiple times | Choose a single owning emission point |
| Recording revocation before commit | Dashboards report false success | Emit `committed` after transaction commit |
| Not measuring token store errors | Replay detection can silently degrade | Dedicated dependency error counter and alert |
| Ignoring race conditions | Legitimate clients unexpectedly locked out | Atomic updates, single-flight/idempotency, and telemetry analysis |
| Using a broad grace period | Widens replay window | Constrain and evaluate against threat model |
| Stateless JWT refresh tokens claiming reuse detection | No state to tell whether token was already used | Store `jti`/family state or choose stateful opaque tokens |

## 12. Production Deployment Checklist

- [ ] Rotation consumes the old token and issues the successor token in an atomic operation.
- [ ] Token families maintain the state and relationships needed to detect reused tokens.
- [ ] Reuse is recorded only when there is evidence a consumed token was resent.
- [ ] Counters exist for requests, rotations, reuse, family revocations, and token store errors.
- [ ] A refresh latency histogram is present.
- [ ] Metric labels are finite sets containing no token/user/session/family IDs.
- [ ] Security events contain no raw tokens, cookies, or `Authorization` headers.
- [ ] Events distinguish revocation attempted, committed, and failed.
- [ ] Dashboards cover reuse rate, family revocation, and store health.
- [ ] Security alerts are separated from reliability alerts.
- [ ] Concurrency and retry policies handle legitimate races.
- [ ] Tests cover expired, revoked, unknown, replay, concurrent refresh, and rollback.
- [ ] Retention, access controls, and protection are configured for security events.
- [ ] Incident response runbooks cover revoking families and forcing re-authentication.

## Key Takeaways

- Refresh token rotation links old and new tokens; a consumed token reappearing is a reuse signal.
- Metrics measure trends and magnitude; security events support investigating a specific detection.
- Never put raw tokens, user IDs, or token family IDs into metric labels.
- Reuse detection requires server-side state; a valid JWT signature does not prove a token has never been used.
- Concurrent requests and retries can mimic replay signals; atomic state transitions and concurrency policies are essential.
- Record family revocation as successful only after the transaction has committed.
- Monitor both detection capability and revocation execution; store failures can undermine the entire mechanism.

### Reference Standards

- **RFC 6749 — OAuth 2.0 Authorization Framework:** role of refresh tokens at the token endpoint.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token rotation, sender-constrained refresh tokens, and reuse detection.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation mechanism.
- **OpenTelemetry Metrics:** instruments, attributes, and telemetry cardinality rules.
- **Prometheus documentation:** counters, histograms, `rate()`, alerting rules, and time-series management.
- **Micrometer documentation:** `Counter`, `Timer`, `MeterRegistry`, and metric naming conventions.
