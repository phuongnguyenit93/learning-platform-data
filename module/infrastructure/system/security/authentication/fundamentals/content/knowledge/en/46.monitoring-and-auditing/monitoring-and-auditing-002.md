# Login metric — Measuring login activity

## Learning Objectives

A login system may still return HTTP 200 while users fail to complete authentication because the MFA provider is slow, the OIDC callback fails, the session is not created, or the token is not issued. Conversely, a rising login failure rate might be caused by users mistyping passwords, bots trying leaked credentials, or the authentication service experiencing an outage. If operations only count HTTP requests or total successful logins, it is hard to distinguish user experience, service availability, and signs of an attack.

**Login metrics** are quantitative measurements describing the volume, outcomes, timing, and operational characteristics of steps in the login flow. They help track user experience, pinpoint bottlenecks, evaluate SLIs/SLOs, and detect anomalous behavior. Metrics are aggregated data; to investigate a specific login attempt, a system also needs security events, audit records, and controlled traces.

This lesson belongs to the **Monitoring and auditing** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity federation, and account recovery. Login metrics monitor these flows so operators understand how the system is behaving, where users encounter friction, and when risks need investigation.

After this lesson, you will be able to:

- Identify the steps and measurement points within a login transaction.
- Distinguish counters, gauges, histograms, events, logs, traces, and audit records.
- Define login success rate, failure rate, completion rate, latency, and MFA conversion.
- Design metrics for passwords, passkeys, MFA, SSO, token refresh, and account recovery.
- Build SLIs/SLOs aligned with user experience and authentication service availability.
- Instrument applications with bounded-label metrics that contain no PII or secrets.
- Analyze credential stuffing, password spraying, MFA fatigue, and provider errors.
- Design dashboards, alerts, baselines, and correlation with security events.
- Control telemetry cardinality, privacy, retention, and quality.
- Build Java/Micrometer examples, PromQL queries, and a metric test suite.

## 1. What problems do login metrics solve?

Logging in is a sequence of operations spanning multiple components: client, API gateway, authentication service, credential verifier, MFA provider, Identity Provider (IdP), token service, and session store. A failure at any step can prevent users from accessing the application.

Metrics help answer operational questions:

- How many login transactions started and how many completed?
- How does the authentication success rate vary by method?
- How long does it take a user to complete login?
- At what rates are MFA challenges issued, completed, denied, or expired?
- Do passkeys and passwords have different completion rates?
- Is there a spike in OIDC/SAML callback or token exchange errors?
- Are refresh tokens failing due to expiration, reuse detection, or provider outage?
- Are there signs of credential stuffing, password spraying, or MFA fatigue?
- Is the login service error rate violating SLOs?
- Is telemetry being dropped, delayed, or double-counted?

### Three perspectives to separate

| Perspective | Question | Example Metrics |
| --- | --- | --- |
| **Product/experience** | Are users completing login smoothly? | Completion rate, abandonment, MFA completion, client-perceived latency |
| **Reliability/operations** | Is the authentication service available and responding on time? | Service error rate, timeout rate, p95/p99 latency, SLO |
| **Security/risk** | Is there anomalous behavior or abuse of the login flow? | Failure burst, credential stuffing signals, lockout rate, MFA denial/replay |

Do not use a single number to represent all three perspectives. A rising login failure rate can be a sign of an attack, but it can also be caused by a failing IdP or an application release sending malformed requests.

### Metrics are not audits

Aggregated metrics show trends and magnitude. They typically do not retain enough detail to answer who performed a specific action, at what time, and with what decision. Audit records and security events serve a different purpose: recording security-relevant events, actor, target, outcome, and reason under a controlled schema.

A dashboard might show MFA denials tripling; the audit/event pipeline is what supports investigating a specific challenge. Do not try to cram every audit detail into metric labels.

## 2. Modeling a login transaction before measuring

To measure accurately, you must first define a single login. A user may click a button multiple times, a client may retry on timeout, a browser may open multiple tabs, and a transaction may traverse multiple MFA steps. If every HTTP request is counted as an independent login, metrics will be inflated.

### Login transaction

A login transaction is a deliberate execution to establish or restore authentication state for a subject/client context. A transaction may include:

1. Initiating from the client.
2. Creating the authentication request.
3. Checking primary credentials or receiving an assertion from an IdP.
4. Performing MFA/step-up if required by policy.
5. Verifying the callback, token, or assertion.
6. Creating a session or issuing a token.
7. Concluding with `success`, `failure`, `blocked`, `cancelled`, or `timeout`.

A transaction has a random ID/correlation ID to tie steps together across logs and traces. This ID is not a metric label due to high cardinality.

### Flow diagram and measurement points

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Auth Service
    participant V as Credential Verifier
    participant M as MFA / IdP
    participant T as Token / Session Store
    C->>G: Start login
    G->>A: Authentication request
    A->>V: Verify primary credential
    V-->>A: Valid / invalid
    opt MFA or federation required
        A->>M: Challenge / redirect
        M-->>A: Assertion / result
    end
    A->>T: Create session or issue token
    T-->>A: Stored / issued
    A-->>C: Login result
```

Place metrics at meaningful boundaries: transaction started, primary verification completed, MFA challenge issued/completed, token/session created, and transaction ended. Do not add the same result at both the gateway and the auth service if they describe the same transaction.

### Outcome taxonomy

Use a finite set of outcomes with stable semantics:

| Outcome | Meaning |
| --- | --- |
| `success` | Authentication and session/token establishment completed |
| `invalid_credential` | Primary credential invalid |
| `mfa_denied` | User or authenticator denied the challenge |
| `mfa_expired` | Challenge expired |
| `policy_denied` | Policy rejected, e.g., account suspended or risk block |
| `rate_limited` | Request throttled before authentication completed |
| `provider_error` | IdP/MFA/token provider encountered a technical error |
| `timeout` | Transaction exceeded processing deadline |
| `cancelled` | User or client actively cancelled |
| `internal_error` | Uncategorized internal error |

Do not lump invalid credentials, rate limits, and provider errors into a single failure category. They mean very different things for security, support, and reliability.

### Started, completed, and abandoned

A started transaction may never emit a final outcome because the user closes the browser or loses connectivity. Measure `started` and `completed` separately. Abandonment can be inferred by cohort or via timeout state after a waiting period; do not mark a transaction abandoned the moment a request starts simply because there is no response in the same second.

## 3. Metric types and when to use them

| Type | Description | Login Example |
| --- | --- | --- |
| **Counter** | Monotonically increasing, typically for occurrence counts | Logins completed, MFA denied |
| **Gauge** | Value that can go up or down | Pending challenges, active workers |
| **Histogram** | Value distribution across buckets | Login duration, MFA latency |
| **Summary** | Computes client-side quantiles by implementation | Latency quantiles, with aggregation limits |
| **Event** | A point-in-time occurrence with context | `login_succeeded`, `credential_revoked` |
| **Log** | Structured or text record | Redacted token exchange error |
| **Trace** | Chain of spans across services | Browser callback to auth service and token endpoint |
| **Audit record** | Record serving accountability | Admin revokes a user's session |

Counters are suited for computing rates over time. Histograms are suited for inspecting latency distributions and computing quantiles in the monitoring backend. Gauges are useful for backlogs/pending states, not for counting cumulative events.

Events and audit records can store individual occurrences; metrics usually aggregate many occurrences. Do not replace events/audits with counters when post-incident investigation is required.

## 4. Defining core login metrics

Metrics require a name, unit, increment point, denominator, scope, and exclusion rules. If two dashboards share a name but use different denominators, they can lead to wrong decisions.

### Login attempts started

Number of newly initiated login transactions. Increment once when the server accepts the start of a transaction, after passing format and basic anti-spam checks.

Do not increment this counter on every HTTP retry of the same transaction. If the client generates a new transaction ID on every retry, deduplicate via idempotency/correlation semantics or track retry requests separately.

### Login attempts completed

Number of transactions that reached a final outcome. Separate by finite outcomes such as `success`, `invalid_credential`, `mfa_denied`, `policy_denied`, `provider_error`, or `timeout`.

Do not treat every HTTP 4xx as a login failure. A request missing a field or violating the protocol may be rejected before a valid authentication transaction even exists.

### Login success rate

A usable definition:

```text
success_rate =
    successful_completed_transactions
    /
    (successful_completed_transactions + failed_authentication_transactions)
```

The denominator includes only transactions that reached an authentication `success` or `failure` outcome. `blocked`, `cancelled`, and `provider_error` should be reported separately to avoid distorting the meaning. If an organization wants to include `blocked` in another metric, it must name it clearly and publish its semantics.

Do not calculate success rate by dividing currently active sessions by login attempts in the same window; sessions can live for days and belong to a different cohort.

### Login failure rate

Can be calculated over the same denominator as success rate:

```text
failure_rate =
    failed_authentication_transactions
    /
    (successful_completed_transactions + failed_authentication_transactions)
```

Track failures by method and category. High invalid credential rates may indicate typos or credential stuffing; high provider errors typically indicate a technical incident.

### Completion rate and abandonment

Completion rate measures transactions started and completed within the same cohort. With windowed rate metrics, `started` and `completed` in the same 5-minute window do not necessarily belong to the same set of transactions because transactions can span multiple windows.

To measure funnels/abandonment accurately, use events or warehouse cohorts keyed by transaction ID and start time. Abandonment can be defined as transactions without an outcome after the policy timeout that were not intentionally cancelled.

### Login latency

Measures elapsed time from when the server accepts the start of a transaction until completion. Separate into:

- Primary credential verification latency.
- MFA challenge wait/verification latency.
- Federation redirect/callback latency.
- Token issuance/session creation latency.
- End-to-end server processing latency.
- Client-perceived latency if client telemetry is collected in a controlled manner.

Use histograms to inspect p50, p90, p95, and p99. Averages can hide a small group of users waiting much longer. Do not include user OTP entry wait time in server processing latency if the metric is defined as backend processing time; measure user wait time separately.

### Sample metrics

| Metric | Type | Unit | When Recorded |
| --- | --- | --- | --- |
| `auth_login_started_total` | Counter | transaction | When transaction starts |
| `auth_login_completed_total` | Counter | transaction | When transaction reaches final outcome |
| `auth_login_duration_seconds` | Histogram | seconds | When transaction ends |
| `auth_primary_verification_total` | Counter | attempts | After checking primary credential |
| `auth_primary_verification_duration_seconds` | Histogram | seconds | After primary verification |
| `auth_mfa_challenges_issued_total` | Counter | challenge | When issuing challenge |
| `auth_mfa_challenges_completed_total` | Counter | challenge | When challenge reaches final outcome |
| `auth_mfa_duration_seconds` | Histogram | seconds | When MFA verification ends |
| `auth_token_issuance_total` | Counter | token issuance | Upon issuance or failure |
| `auth_session_creation_total` | Counter | session | Upon session creation success/failure |
| `auth_rate_limit_decisions_total` | Counter | decision | When rate limit policy decides |
| `auth_recovery_requests_total` | Counter | request | By recovery stage/outcome |

Exact names and labels depend on the telemetry stack. What matters is that each metric has a single point of emission and documented semantics.

## 5. Metrics by authentication method

Not all login methods share the same steps. A dashboard must distinguish methods to isolate bottlenecks without creating thousands of series.

### Password

Can measure:

- Primary verification attempts and outcomes.
- Password hash verification latency.
- Invalid credential rate.
- Password resets initiated/completed.
- Rate-limit decisions and account lockouts.
- Credential stuffing signals by normalized network/device risk bucket.

Do not put passwords, password hashes, usernames, or emails into metric labels. Do not use exception strings from the password verifier as reason labels.

### Passkey/WebAuthn

Can measure:

- Registration ceremony started/completed/failed.
- Authentication assertion started/completed/failed.
- Challenge expiry and challenge replay detected.
- User verification required/satisfied.
- Signature verification latency.
- Credential not found, revoked, or invalidated outcomes.

Do not put challenges, credential IDs, public key fingerprints, or user handles into metric labels. Such values can be referenced in controlled security events if genuinely required.

### MFA

Useful metrics:

- Challenges issued.
- Challenges completed.
- User denied.
- Challenge expired.
- Verification invalid.
- Delivery provider error.
- Push delivery latency.
- Number of prompts per transaction.
- MFA fallback selected.
- MFA fatigue/risk policy interventions.

Challenge completion rates must distinguish issued challenges from challenges that reached an outcome. A pending challenge is not yet a failure. A successfully sent push notification does not mean the user approved it.

### Federation: OIDC and SAML

Measure separately:

- Authorization requests initiated.
- Callbacks received.
- State/nonce validation failures.
- Token exchange successes/failures.
- ID token validation failures.
- SAML response signature/issuer/audience/destination failures.
- IdP timeouts and metadata/JWKS fetch failures.
- Federation end-to-end latency.

Do not log authorization codes, states, nonces, ID tokens, or SAML assertions in metrics or logs. To trace a flow, use a random correlation ID and keep secrets only in processing memory.

### Token refresh and sessions

Track:

- Refresh attempts/successes/failures.
- Refresh token reuse detections.
- Revocation request outcomes.
- Session create/renew/revoke.
- Concurrent session count as an aggregated gauge or event-derived metric.
- Session invalidation propagation delay.
- Token provider latency/errors.

Refresh token reuse can signal compromise, but also check for race conditions from multiple tabs or concurrent refresh requests. Do not automatically treat every duplicate refresh as an attacker; rotation/reuse detection policies should distinguish legitimate concurrency from reuse after a token family has transitioned state.

## 6. MFA and login funnels

Funnels show where users drop out of the process. Steps must be defined as events within the same transaction, without counting retries as new users.

### Illustrative funnel

| Step | Event | Metric |
| --- | --- | --- |
| 1 | `login_started` | Number of transactions started |
| 2 | `primary_auth_succeeded` | Primary credential pass rate |
| 3 | `mfa_challenge_issued` | Transactions requiring MFA |
| 4 | `mfa_succeeded` | MFA completion rate |
| 5 | `token_issued` | Token issuance rate |
| 6 | `session_created` | Session creation rate |
| 7 | `login_completed` | End-to-end completion rate |

If policy does not require MFA, the transaction can proceed from primary auth directly to token/session. Do not count transactions not requiring MFA as MFA failures.

### MFA conversion

Can be defined by cohort:

```text
mfa_completion_rate =
    mfa_challenges_completed
    /
    mfa_challenges_issued_that_reached_outcome
```

Also report pending/expired challenges and wait times. With push MFA, delivery success, prompt displayed, and user approval are three distinct steps.

### Prompt count and fatigue

Track average prompts per login transaction, consecutive denied prompts, and user denial rates. Unusual prompt repetition may indicate a retry bug or an MFA fatigue attack. Aggregated metrics spot trends; investigating specific accounts requires security events with restricted access.

### Do not optimize completion by lowering security

If MFA completion drops, do not automatically disable MFA or downgrade assurance to boost conversion. Analyze the delivery provider, UX, devices, wait times, and authenticator options. Policy changes must be based on risk assessment and formally approved.

## 7. Login metrics for SSO and identity federation

SSO can speed up user experience but introduces dependencies on IdPs and callback flows.

### Metrics to track

- Authorization requests by issuer/provider class.
- Callback successes/failures.
- State mismatches and nonce mismatches.
- Token endpoint timeouts/errors.
- ID token validation failures by category.
- SAML response validation failures.
- IdP discovery/JWKS/metadata refresh errors.
- Federation round-trip latency.
- Fallback rate to local authentication if policy allows.

Provider labels must be bounded. If each tenant can configure arbitrary URLs/issuers, do not put issuer URLs or tenant IDs into metric labels. Use finite provider classes, allowlisted aliases, or aggregate in the analytics layer.

### Separating application errors from IdP errors

If a callback never arrives, it may be a browser/network issue or the IdP. If token exchange times out, it may be the IdP or the network. If an ID token is invalid, it may be clock skew, key rotation, issuer mismatch, or a forged token.

Use traces/spans and event reason categories to isolate the component. Do not treat every federation failure as a user error.

## 8. Reliability: SLIs and SLOs for login

Login is a critical flow, yet SLOs must measure what the service controls. The rate of users mistyping passwords is not a service availability failure.

### Login availability SLI

An SLI can measure the proportion of eligible transactions processed without technical errors:

```text
login_service_availability =
    eligible_login_transactions_without_service_error
    /
    eligible_login_transactions
```

The definition of `eligible` must be explicit. You can exclude `invalid_credential`, `policy_denied`, `user_cancelled`, and `rate_limited` from the availability numerator and denominator, while reporting them separately. Provider outages, internal errors, and service-side timeouts typically count as service errors within the SLO scope.

### Latency SLI

Example:

```text
login_latency_sli =
    eligible_transactions_completed_within_target
    /
    eligible_completed_transactions
```

Set targets by flow type and product experience. Password logins without MFA may have different targets than SSO flows with redirects and push MFA. Do not combine all methods if doing so masks an issue in one branch.

### SLOs and error budgets

SLOs may include:

- Proportion of login transactions without technical errors over a 28-day window.
- Proportion of backend transactions completing below a latency threshold.
- Token/session issuance success rate after authentication.
- Availability of MFA provider integrations.

There is no universal threshold for all systems. Product and operations teams must choose targets based on criticality, historical data, and service commitments. Error budgets help decide whether reliability work should take priority before shipping new features.

### Dependency SLOs

A login flow may depend on an IdP, email/SMS provider, push service, database, KMS, and session store. Track each dependency to isolate where errors originate. Do not mechanically sum independent latencies if dependencies execute in parallel.

## 9. Security metrics and detecting login abuse

Security metrics look for anomalous signals at scale. A single metric rarely proves an attack; it must be combined with multiple signals, baselines, and investigative events.

### Credential stuffing

Credential stuffing uses usernames/passwords leaked from other services to attempt logins en masse.

Signals may include:

- Rising invalid credentials across many accounts.
- Many accounts attempted from one network/device fingerprint bucket.
- Attempts distributed across many IPs with similar client characteristics.
- Unusual success rates following a series of failures.
- Many accounts tried with the same password pattern or automation pattern.

Do not collect passwords to detect patterns. Use request telemetry, risk engines, and authorized threat intelligence; do not put raw IPs/device fingerprints into metric labels.

### Password spraying

Password spraying tries a small number of common passwords across many accounts to evade per-account lockouts. Looking solely at failure counts per account can miss it.

Track aggregates by network/device/risk bucket and the count of affected accounts. Use appropriate time windows, multi-dimensional rate limits, and baseline-driven alerts.

### MFA fatigue

Attackers repeatedly send push prompts hoping the user becomes fatigued and accidentally approves. Useful metrics:

- Push challenge count per transaction/account risk bucket.
- Deny/timeout streaks.
- Prompt rate exceeding policy.
- Approvals occurring after multiple denials.
- MFA challenges sent when no valid primary auth transaction exists.

Aggregated metrics should not contain account ID labels. Account-specific rules can run on the event/risk store with proper access control and retention.

### Account enumeration

If responses differ between existing and non-existing accounts, attackers can probe for user lists. Track recovery/login request counts per endpoint, response code/category ratios, and probing patterns. Public responses should avoid revealing account state.

### Lockouts and denial of service

Rising account lockouts may indicate an attacker intentionally locking user accounts. Track lockout rates, affected account counts, unlock/recovery volumes, and rate-limit actions. Do not use lockout as the sole defense because attackers can cause denial of service to victims.

### Metrics do not automatically prove an attacker

An unfamiliar IP, new ASN, unusual geography, or new user-agent is only a signal. Users may be traveling, using a VPN, on mobile networks, or on a new device. Combine risk scoring, device context, velocity, credential outcomes, and step-up policies; avoid locking accounts based on a single signal alone.

## 10. Designing safe metric names and labels

Prometheus-style metrics often attach labels for grouping. Uncontrolled labels can cause cardinality explosions, drive up costs, and destabilize monitoring systems.

### Bounded labels

Example labels usable if the taxonomy is controlled:

- `method`: `password`, `passkey`, `totp`, `push`, `oidc`, `saml`.
- `result`: `success`, `invalid_credential`, `denied`, `timeout`, `provider_error`.
- `client_type`: `web`, `ios`, `android`, `service`.
- `factor`: `totp`, `push`, `security_key`, `platform_authenticator`.
- `provider_class`: `enterprise_idp`, `social_idp`, `internal`, `other`.
- `environment`: `production`, `staging`.

Only use labels with finite, managed value sets. If labels come from tenant configs or user-defined providers, normalize them into fixed buckets before emitting to metrics.

### Do not use as labels

Never put these values into metric labels:

- Username, email, phone number, or subject ID.
- Raw IP address or full user-agent.
- Session ID, transaction ID, or correlation ID.
- Access token, refresh token, authorization code, state, or nonce.
- Unbounded credential ID, device ID, or certificate serial number.
- URLs/paths with dynamic IDs or exception messages.
- Arbitrary tenant IDs when the tenant count is large.

These values can contain PII, secrets, or generate millions of time series. When investigation is needed, use schema-bound events/logs with dedicated access controls, redaction, and retention.

### Cardinality

Cardinality is the number of distinct label combinations. A metric with 5 methods, 6 results, and 3 client types has at most 90 series for those labels. Adding a user ID with millions of values causes series count to explode.

Keep label sets small, use enums, and check cardinality in code reviews. Do not add new labels just to answer an ad-hoc investigative question; use log/event analytics for detailed queries.

## 11. Privacy, security, and data minimization

Login telemetry contains sensitive information about access behavior. Collect enough to operate and detect risks, without retaining authentication secrets or unnecessary personal data.

### Strictly never log

- Passwords or password hashes.
- OTPs, TOTP seeds, or recovery codes.
- Access tokens, refresh tokens, ID tokens, or authorization codes.
- Private keys, client secrets, or signing keys.
- Raw assertions, full SAML responses, or WebAuthn challenges/proofs.
- Session cookies or bearer authorization headers.

### Limiting identifying data

If events must be linked over a period, use a pseudonymous subject reference or keyed hash with rotation/retention and appropriate access controls. Hashing an email does not automatically make it anonymous; the email space is susceptible to dictionary attacks. Do not put pseudonymous subject references into metric labels.

IP addresses and device signals may be personal or sensitive data under laws/policies. Process them only with a clear purpose, bounded retention, access controls, masking/aggregation, and an appropriate legal basis.

### Retention by purpose

- Aggregated metrics can be kept longer than detailed events.
- Security events need retention aligned with threat models, investigations, and legal obligations.
- Audit records require retention policies and tamper resistance.
- Traces can be sampled; do not sample away all rare errors if investigation requires them.
- When retention expires, delete or aggregate data per policy.

## 12. Event schema and correlation

Metrics show trends; events connect the steps of a transaction. A stable event schema prevents services from inventing divergent names and meanings.

### Suggested event fields

| Field | Meaning | Rules |
| --- | --- | --- |
| `event_name` | `login_started`, `mfa_denied`, `login_succeeded` | Stable enum |
| `event_time` | Occurrence timestamp | UTC, appropriate precision |
| `observed_time` | Collector receipt timestamp | Useful for measuring ingest delay |
| `transaction_ref` | Correlation reference | Random, not used as metric label |
| `subject_ref` | Pseudonymous subject reference | Only in controlled event store |
| `client_type` | `web`, `ios`, `android`, `service` | Enum |
| `auth_method` | `password`, `passkey`, `oidc`, `saml` | Enum |
| `factor` | `totp`, `push`, `security_key` | Nullable, enum |
| `outcome` | `success`/`failure`/`blocked`/`timeout` | Enum |
| `reason_category` | `invalid_credential`, `provider_error` | No exception text |
| `duration_ms` | Step duration | Non-negative, clear unit |
| `issuer_class` | Issuer group | Do not store arbitrary URLs |
| `policy_version` | Policy version | Helps explain decisions |
| `trace_id` | Trace link | Contains no credentials |
| `schema_version` | Event schema version | Supports migration |

Not every event needs every field. Event collectors must validate schemas, enforce size limits, normalize timestamps, and strip secrets. Do not trust client-asserted `subject`/`role`/`tenant` fields; the backend must construct them from verified context.

### Cross-service correlation

Use a trace ID or random transaction reference to link the gateway, auth service, MFA provider adapter, and token service. Do not use tokens or session IDs as correlation IDs. When passing context across federation redirects, keep references server-side or in protected transaction state; never put sensitive data in query strings.

### Event delivery and duplicates

Telemetry pipelines can be at-least-once, meaning consumers can receive duplicate events. Use event IDs and deduplication when exact counts are required. Metrics are incremented once at the source service per transaction lifecycle; do not re-increment them when replaying events in analytics.

Monitor dropped events, queue lag, schema rejections, and ingest delay. If telemetry is lost, dashboards may look normal while the system fails to record an incident.

## 13. Dashboards and alerts

Dashboards should help on-call engineers grasp the situation in seconds, then drill down by method/provider/outcome. Do not cram too many charts or labels onto one screen.

### Login operations dashboard

Suggested panels:

1. Logins started/completed per second.
2. Success/failure rates by method.
3. p50/p95/p99 login duration.
4. Primary verification and MFA latency.
5. Provider errors/timeouts by provider class.
6. Token issuance/session creation errors.
7. Rate-limit and policy-deny decisions.
8. Recovery request volume and completion trend.
9. Telemetry ingest delay/dropped events.
10. SLO burn rate and remaining error budget.

### Security dashboard

- Invalid credential velocity.
- Failure rates across aggregated account/risk buckets.
- MFA deny/timeout/prompt bursts.
- Lockout and recovery surges.
- Refresh-token reuse detections.
- Challenge replay detections.
- Logins from unusual risk buckets.
- Session creation/revocation anomalies.
- Admin/security actions involving accounts or authenticators.

Security dashboards do not need to display raw emails/IPs to every viewer. Detailed investigations must go through an access-controlled workflow.

### Alerts need context

A good alert includes:

- Specific metric and condition.
- Evaluation window.
- Absolute or baseline threshold.
- Impact scope.
- Owner/on-call team.
- Related dashboard/runbook.
- Safe first action.
- How to distinguish a provider incident from an attack.

Do not alert on every brief spike. Use duration, multi-window, or burn-rate alerts to reduce noise. For credential stuffing, combine failure thresholds, affected account counts, and source/risk buckets; do not rely solely on total failures.

### No universal thresholds

Do not apply a single login failure rate or p95 latency across all systems. Use baselines by hour/day, method, region, client version, and seasonality; set thresholds based on actual data, SLOs, and risk consequences.

## 14. Illustrative Prometheus and PromQL

Assume the system exports metrics with bounded labels `method`, `result`, and `client_type`.

### Completed login rate

```promql
sum by (method) (
  rate(auth_login_completed_total[5m])
)
```

### Success rate on authentication outcomes

```promql
sum(rate(auth_login_completed_total{result="success"}[5m]))
/
(
  sum(rate(auth_login_completed_total{result=~"success|invalid_credential|mfa_denied"}[5m])) > 0
)
```

In this example, `provider_error`, `timeout`, `blocked`, and `cancelled` are reported separately; the denominator includes only authentication `success` or `failure` outcomes. If the taxonomy differs, update both the expression and the definition docs.

### Provider error rate

```promql
sum(rate(auth_login_completed_total{result="provider_error"}[5m]))
/
(
  sum(rate(auth_login_completed_total[5m])) > 0
)
```

### p95 login latency

```promql
histogram_quantile(
  0.95,
  sum by (le, method) (
    rate(auth_login_duration_seconds_bucket[5m])
  )
)
```

### MFA denial rate

```promql
sum(rate(auth_mfa_challenges_completed_total{result="denied"}[10m]))
/
(
  sum(rate(auth_mfa_challenges_completed_total{result=~"approved|denied|expired|invalid"}[10m])) > 0
)
```

These queries are illustrative only. Metric names, labels, and result enums must match actual instrumentation. Comparing the denominator against 0 prevents emitting a ratio when there is no traffic; dashboards should show “no data” rather than misleading viewers into thinking the rate is 0%. Do not replace the denominator with a constant like 1, which distorts ratios when request rates are below one request per second.

## 15. Java: instrumenting login with Micrometer

The example below illustrates recording counters and timers with bounded labels. Do not put usernames, emails, IPs, tokens, transaction IDs, or exception messages into tags.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

enum LoginMethod {
    PASSWORD("password"),
    PASSKEY("passkey"),
    OIDC("oidc"),
    SAML("saml");

    private final String metricValue;

    LoginMethod(String metricValue) {
        this.metricValue = metricValue;
    }

    String metricValue() {
        return metricValue;
    }
}

enum LoginResult {
    SUCCESS("success"),
    INVALID_CREDENTIAL("invalid_credential"),
    MFA_DENIED("mfa_denied"),
    POLICY_DENIED("policy_denied"),
    RATE_LIMITED("rate_limited"),
    CANCELLED("cancelled"),
    PROVIDER_ERROR("provider_error"),
    TIMEOUT("timeout"),
    INTERNAL_ERROR("internal_error");

    private final String metricValue;

    LoginResult(String metricValue) {
        this.metricValue = metricValue;
    }

    String metricValue() {
        return metricValue;
    }
}

final class LoginMetrics {
    private final MeterRegistry registry;

    LoginMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void started(LoginMethod method) {
        Counter.builder("auth.login.started")
                .tag("method", method.metricValue())
                .register(registry)
                .increment();
    }

    void completed(
            LoginMethod method,
            LoginResult result,
            long durationNanos) {

        Counter.builder("auth.login.completed")
                .tag("method", method.metricValue())
                .tag("result", result.metricValue())
                .register(registry)
                .increment();

        Timer.builder("auth.login.duration")
                .tag("method", method.metricValue())
                .tag("result", result.metricValue())
                .register(registry)
                .record(durationNanos, TimeUnit.NANOSECONDS);
    }
}
```

In a real application, you can cache Counter/Timer references or use the Observation API to reduce repeated lookups. Call `started` once per transaction and `completed` strictly once when a final outcome is reached. If requests retry, deduplicate at the lifecycle layer or define a separate retry metric.

### Instrumenting at the processing boundary

```java
long startNanos = System.nanoTime();
metrics.started(method);

LoginResult result = LoginResult.INTERNAL_ERROR;
try {
    result = authenticationService.authenticate(request);
    return result;
} catch (ProviderUnavailableException ex) {
    result = LoginResult.PROVIDER_ERROR;
    throw ex;
} finally {
    long elapsed = System.nanoTime() - startNanos;
    metrics.completed(method, result, elapsed);
}
```

This pseudocode must be adapted for real flows: `result` must be safely initialized for every branch, and the metric must complete only once. If an exception occurs before a valid transaction exists, record a separate request-validation metric rather than treating it as a login attempt. Do not put exception messages into labels.

### Metrics for MFA

```java
void recordMfaOutcome(
        MeterRegistry registry,
        String factor,
        String result) {

    // factor/result must come from bounded enums, never request text.
    Counter.builder("auth.mfa.challenges")
            .tag("factor", factor)
            .tag("result", result)
            .register(registry)
            .increment();
}
```

In production, use enums or allowlists for `factor`/`result`; never pass raw strings directly from requests. Challenge issued and challenge outcome should be two separate events/metrics to properly measure pending and completion states.

## 16. Metric quality and testing instrumentation

Inaccurate metrics can be as dangerous as having no metrics: dashboards create a false sense of security or alerts cause on-call engineers to ignore real signals.

### Failure modes to check

- Counters incremented twice on retries or duplicate callbacks.
- Transactions started that never record an outcome.
- Login success recorded before the session/token is actually created.
- Provider timeout misclassified as `invalid_credential`.
- MFA challenge issuance treated as MFA success.
- Latency including user wait time while dashboards label it server processing.
- Labels containing user IDs or dynamic URLs.
- Result enum changed without updating PromQL queries.
- A backend service incrementing the same metric for the same transaction as the gateway.
- Metrics lost when collectors or exporters fail.
- Clock skew between services corrupting event ordering.
- Trace sampling dropping rare errors without aggregated counters.

### Test matrix

| Case | Action | Expected Result |
| --- | --- | --- |
| Login success | Valid credentials and session created | Started +1, completed success +1, timer recorded once |
| Invalid password | Wrong credential | Completed `invalid_credential`, not classified as `provider_error` |
| MFA denied | User denies | MFA denied and login outcome match policy |
| MFA pending | New challenge issued | Issued increments; approved/denied not yet incremented |
| MFA expired | Challenge expires | Expired increments; transaction ends per policy |
| Provider outage | IdP/MFA timeout | Provider error/timeout separated from invalid credential |
| Token issuance failure | Primary auth passes but token service errors | Login not counted as success |
| Session store failure | Mandatory session cannot be created | Transaction does not succeed |
| Client cancellation | User exits flow | Cancelled/abandoned per definition, not invalid credential |
| Retry duplicate | Same transaction callback arrives twice | Completed recorded only once |
| Concurrent request | Two nodes process the same transaction | Counter not doubled under semantics |
| Unknown method | Request carries method outside allowlist | Rejected/normalized; no arbitrary label created |
| High-cardinality input | User ID, IP, dynamic URL passed to tag | Instrumentation rejects the label |
| Secret redaction | Inspect logs and metrics | No token, OTP, password, or challenge present |
| Latency buckets | Fast and slow requests | Histogram records right units and buckets |
| Clock skew | Event times drift across services | Observed time and event time distinguished |
| Telemetry outage | Exporter/collector unavailable | Application still enforces policy; telemetry alert fires |
| Schema change | New outcome added | Dashboards/alerts updated in a controlled way |
| No traffic | No login transactions | Dashboard shows no data, not a misleading 0% |
| Passkey failure | Credential missing or revoked | Clear category, not lumped into internal error |
| OIDC state mismatch | Callback state wrong | Security event emitted; raw state not logged |
| Refresh token reuse | Token family detects reuse | Risk metric rises and event includes correlation |
| Credential stuffing simulation | Many accounts tried rapidly | Detection rule triggers against baseline |
| Password spraying simulation | Few tries across many accounts | Aggregate detector spots distributed pattern |
| MFA fatigue simulation | Many prompts denied/timed out | Alerts on prompt velocity and deny streak |
| Account enumeration | Probes checking account existence | Public response does not reveal account state |
| Event duplicate | Collector receives duplicate event | Deduplicated or counted per defined semantics |
| Metric label audit | Inspect all labels | No PII/secrets or unbounded IDs |

### Testing alerts

Do not test only metric recording functions. Use simulated data to verify queries, thresholds, no-data handling, alert durations, routing, and runbooks. Also test false-positive scenarios such as peak hours, login campaigns, app version changes, and IdP maintenance.

## 17. Common implementation pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Measuring only HTTP status | Unknown whether authentication actually completed | Measure transaction outcomes in the auth lifecycle |
| Counting every HTTP request as a login | Retries inflate volume | Transaction IDs and deduplication semantics |
| Lumping all failures together | Cannot distinguish attacks, user errors, and provider outages | Outcome taxonomy |
| Counting invalid passwords as availability errors | SLOs distort availability | Separate auth outcomes from service errors |
| Recording success before session/token issuance | Dashboard reports success while user has no session | Record success only after defined completion point |
| Treating MFA issue as MFA success | Misjudges MFA effectiveness | Separate issued, delivered, approved, denied, and expired |
| Using average latency | Hides tail latency | Histograms and p95/p99 |
| Putting user ID/IP into labels | High cardinality and privacy risk | Enum labels; controlled event store |
| Using exception messages as reasons | Label explosion and data leakage | Bounded reason categories |
| Using metrics instead of audits | Insufficient investigative evidence | Separate events/audit records |
| Static alert thresholds without baselines | High false positives/negatives | Baselines, multi-window, and context |
| Auto-locking on aggregate failures | Attackers can cause denial of service | Risk-based throttling and multi-signal correlation |
| Ignoring telemetry pipeline health | Blank dashboards mistaken for zero incidents | Monitor dropped events, queue lag, and scrape health |
| Unversioned schemas | Dashboards break when taxonomies change | Schema versioning and migration |
| Traces containing tokens | Credentials leak via observability backend | Redaction and attribute allowlists |
| Conflating user wait with server latency | Optimizing the wrong bottleneck | Measure separate spans |
| Re-counting events during collector replay | Corrupted volume counts | Event IDs and deduplication |
| Using success rate as a security verdict | A good ratio can still hide account takeover | Combine events, risk, and incident signals |

## 18. Login metric design checklist

Before shipping dashboards or alerts, answer:

1. **Transaction:** Where does a login transaction start and end?
2. **Semantics:** How are `started`, `completed`, `success`, `failure`, `blocked`, `cancelled`, and `timeout` defined?
3. **Denominator:** Does each ratio have a clear denominator from the same cohort?
4. **Method:** Are password, passkey, MFA, federation, and service logins distinguished?
5. **Latency:** Are you measuring server processing, provider wait, or client-perceived time?
6. **Reliability:** Do SLIs properly exclude invalid credentials and user cancellations?
7. **Security:** Are there signals for credential stuffing, spraying, MFA fatigue, replay, and enumeration?
8. **Labels:** Do all labels have bounded values and zero PII/secrets?
9. **Cardinality:** Are series counts bounded and reviewed before adding labels?
10. **Audit:** Are there events/audit records for detailed investigation beyond aggregated metrics?
11. **Correlation:** Do transaction/trace references link services without using tokens as IDs?
12. **Privacy:** Are retention, masking, access controls, and processing purposes defined?
13. **Telemetry health:** Are dropped events, ingest lag, scrape failures, and schema rejections monitored?
14. **Alerting:** Are thresholds based on baselines/SLOs with owners and runbooks?
15. **Testing:** Have retries, duplicates, concurrency, no traffic, provider outages, and high-cardinality inputs been tested?
16. **Change management:** When taxonomies or schemas change, are dashboards, queries, and alerts updated together?

## 19. Applied exercise

An enterprise application supports passwords, passkeys, and OIDC SSO. After releasing a new version, login failures rise 40%, MFA completion drops 18%, and p95 login latency rises from 700 ms to 2.4 seconds. Simultaneously, requests from the Android client surge. The current dashboard shows only total login successes/failures; all errors are lumped into a single category. Logs contain usernames and raw IPs; metric labels include user IDs. Operations does not yet know whether the issue comes from the app, the MFA provider, or credential stuffing.

**Requirements:**

1. Design an outcome taxonomy separating invalid credentials, policy denials, MFA denials/expiries, provider errors, timeouts, and internal errors.
2. Identify instrumentation points from `login_started` to `session_created`.
3. Define success rate, failure rate, completion rate, and MFA completion rate with exact denominators.
4. Propose histograms and dashboards splitting method, client type, and provider class.
5. Design SLIs/SLOs so wrong passwords are not counted as service outages.
6. Propose metrics/rules distinguishing an Android regression, an MFA provider outage, and credential stuffing.
7. Remove user IDs from metric labels; design event correlation and pseudonymous references with retention.
8. Propose baseline-driven alerts and an investigation path when p95 rises.
9. Write tests for duplicate callbacks, provider timeouts, MFA pending, high-cardinality labels, and telemetry loss.
10. Identify data that must strictly never be recorded in logs or metrics.

**Self-assessment hints:** Total failures do not reveal root cause. Break down by method, client version, provider class, and bounded outcomes. Rising p95 must be decomposed across spans. Raw user IDs/IPs do not belong in metric labels. Security detection requires aggregating across many accounts and signals; never lock accounts from a single spike.

---

**Key Takeaway:** Login metrics are valuable when **transactions and denominators are precisely defined, meaningful steps are measured, experience/reliability/security are separated, and labels remain bounded with no PII or secrets**. Success rates do not replace SLOs; failure spikes do not automatically prove an attack; metrics do not replace audits. Combining counters, histograms, events, traces, and audit records enables operations to detect issues while protecting authentication data.
