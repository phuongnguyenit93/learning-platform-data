# Failed login metric — Measuring and monitoring failed logins

> **Chapter:** Monitoring and auditing  
> **Topic:** Failed login metric

**Failed login metrics** are a set of indicators measuring the count, rate, frequency, and distribution of unsuccessful authentication attempts over a time period. These indicators help operations teams recognize credential stuffing, password spraying, brute force, account enumeration, identity provider misconfigurations, MFA incidents, and degrading login experiences.

A single “failed login” number alone is not enough to conclude an attack is occurring. Users may mistype passwords, forget to update saved passwords after a reset, use an old device, encounter TOTP clock drift, or experience network interruptions. Conversely, attackers can distribute a small volume of requests across many IPs and accounts to evade simple alert thresholds. Therefore, metrics require clear event definitions, separation of authentication failures from system errors, multi-dimensional analysis, and combination with baselines, context, and independent signals.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting authentication, passwords, MFA, passkeys, tokens, sessions, account lockout, risk-based authentication, and auditing. The focus is on building actionable metrics that detect anomalies without generating false alarms or leaking personal data, and verifying that telemetry accurately reflects authentication activity.

## 1. Learning Outcomes

After this lesson, learners can:

1. Precisely define a failed login event and distinguish it from application or network errors.
2. Build windowed count, rate, ratio, and unique-principal metrics.
3. Analyze failed logins by principal, client, source network, tenant, authentication method, and failure reason.
4. Detect brute force, password spraying, credential stuffing, and distributed low-and-slow attempts.
5. Design baselines, thresholds, alert severities, and controlled suppression.
6. Distinguish legitimate user behavior from attack signals using context and correlation.
7. Protect identifiers, IPs, credentials, and MFA data in logs and metrics.
8. Handle cardinality, sampling, event loss, duplicates, and clock skew in distributed telemetry.
9. Connect metrics to incident response, rate limiting, MFA, and account protection.
10. Build dashboards, test plans, and production checklists for failed login monitoring.

## 2. What is a failed login event?

A failed login event is an occurrence where an authentication attempt fails to achieve authentication according to policy. Before counting, the system must define where an attempt begins and ends.

For example, a user submits a username/password and password verification fails. Another attempt may fail at MFA after the password succeeded. Both involve logging in, yet their security implications and handling differ.

### 2.1. Distinguishing attempt, event, and request

- **HTTP request:** a request sent to a login endpoint or identity service.
- **Authentication attempt:** a logical authentication transaction initiated by a user/client.
- **Authentication event:** an outcome or step within an attempt, such as password rejected, MFA challenge failed, or login succeeded.
- **Session creation:** the event creating a session after authentication conditions are met.

One attempt may emit multiple requests/events due to retries, redirects, MFA challenges, or unstable networks. Counting every HTTP request as a separate login can inflate activity and trigger false alerts.

### 2.2. Defining failure

An attempt counts as a failed login when the system determines authentication did not succeed at the final outcome or at a defined failure stage.

Distinguish among:
- Password mismatch;
- Account ineligible to log in;
- MFA denied or expired;
- Invalid passkey assertion;
- Untrusted certificate;
- Invalid token/session during an interactive login flow; refresh-token rejections should have a separate metric;
- Authentication provider unavailable;
- Requests rate-limited or challenged before credentials are checked. These are control/rejection events and should not automatically be counted as credential failures.

Do not lump everything into “wrong password”. Classification reveals whether failures stem from attackers, users, policy, or infrastructure.

## 3. Why measure failed logins?

Failed login metrics serve multiple goals:

- Detecting password guessing or attempts using leaked credentials;
- Recognizing password spraying across many accounts;
- Detecting account enumeration and credential stuffing;
- Monitoring MFA, passkey, certificate, or IdP incidents;
- Separating attacks from deployment errors or outages;
- Evaluating the impact of UX/authentication policy changes;
- Tracking the effectiveness of rate limits, bot mitigation, and step-up controls;
- Providing evidence for investigations and audits.

Metrics are tools for observation and decision-making. They do not replace authentication controls, authorization, rate limiting, or incident response.

## 4. Foundational metrics

Never rely on a single indicator. A foundational metric set can include:

| Metric | Meaning | Usage |
| --- | --- | --- |
| **Failed attempts** | Number of failed attempts | Track volume |
| **Successful attempts** | Number of successful attempts | Serves as denominator and comparison |
| **Failure rate** | Ratio of failed attempts | Track changes in authentication quality |
| **Unique failed principals** | Number of distinct principals with failures | Spot spraying/distributed activity |
| **Failures per principal** | Number of failures on a single principal | Spot targeted brute force |
| **Failures per source** | Failures by IP/network/client | Spot sources with unusual activity |
| **MFA failure rate** | Ratio of failed MFA challenges | Track MFA abuse or usability issues |
| **Provider error rate** | Error rate caused by IdP/auth service | Separate outages from credential failures |
| **Lockout/throttle count** | Number of throttling/lock policy actions | Measure control impact and DoS risk |
| **Time to detect** | Time from first suspicious activity to alert | Evaluate monitoring responsiveness |

### 4.1. Failed attempt count

Over time window \(W\):

\[
F_W = \sum_{e \in W} \mathbf{1}(e.\text{outcome} = \text{failed})
\]

Where each \(e\) must be a normalized authentication attempt, not every raw HTTP request.

### 4.2. Failure rate

\[
FailureRate_W =
\frac{FailedAttempts_W}
{FailedAttempts_W + SuccessfulAttempts_W}
\]

Can be expressed as a percentage by multiplying by 100. If the denominator is 0, the metric must report `no_data` or `null`, not default to 0%.

The denominator should include only authentication attempts that resulted in `success` or `failure`. Provider outages, timeouts, malformed requests, and requests throttled prior to credential verification should be tracked separately so they do not distort user failure rates.

### 4.3. Failures per principal

\[
FailuresPerPrincipal(p,W) =
\sum_{e \in W,\ e.\text{principal}=p}
\mathbf{1}(e.\text{outcome}=\text{failed})
\]

This metric helps detect repeated attempts against a single account. However, unknown accounts or non-existent identifiers must also be handled via pseudonymous references to measure enumeration without exposing raw identifiers.

### 4.4. Unique failed principals

\[
UniqueFailedPrincipals_W =
\left|\{p \mid \exists e \in W,\ e.\text{principal}=p,\ e.\text{outcome}=\text{failed}\}\right|
\]

A rapid rise in distinct principals can indicate password spraying or credential stuffing. Interpret alongside total volume, source diversity, and success rates.

## 5. Defining time windows and counting units

Metrics are meaningful only when windows and counting units are consistently defined.

### 5.1. Common time windows

- 1 minute: detect bursts or high-speed bots;
- 5 minutes: detect short-term brute force;
- 15 minutes: detect patterns by source/account;
- 1 hour: monitor spraying and operational trends;
- 24 hours: track daily baselines;
- 7 or 30 days: long-term trends, seasonality, and policy changes.

Do not rely on a single window for all behaviors. Brute force can occur rapidly, whereas low-and-slow spraying can span hours or days.

### 5.2. Event time and ingest time

- `event_time`: when the authentication attempt actually occurred;
- `ingested_at`: when the telemetry pipeline received the event.

Behavioral analysis should prioritize UTC-normalized event time. Ingest time helps detect pipeline lag. Using only ingest time can cause queue delays or batch deliveries to produce phantom bursts.

### 5.3. Deduplication

A request may retry or resend due to timeouts. Use stable `event_id` or `attempt_id` values to deduplicate. Do not discard two genuinely distinct attempts simply because they share the same principal and close timestamps.

### 5.4. Final attempt and stage events

If a password is wrong, the attempt ends immediately. If the password is right but MFA fails, the attempt also fails, but the failure stage is MFA. An attempt generating multiple MFA push notifications should not automatically count as multiple login attempts; track challenge/push events with separate metrics.

## 6. Classifying failure reasons

Failure classification is essential for useful metrics.

| Failure Class | Example Reason Codes | Meaning |
| --- | --- | --- |
| Credential rejected | `INVALID_CREDENTIAL` | Wrong password or secret |
| Unknown principal | `PRINCIPAL_NOT_FOUND` | Identifier maps to no account |
| Account policy | `ACCOUNT_DISABLED`, `ACCOUNT_LOCKED` | Account not permitted to log in |
| MFA rejected | `MFA_DENIED`, `OTP_INVALID` | Invalid MFA proof |
| MFA expired | `MFA_EXPIRED` | Challenge expired |
| Passkey validation | `WEBAUTHN_INVALID_ASSERTION` | Assertion failed challenge/origin/signature |
| Certificate validation | `CERT_REVOKED`, `CERT_UNTRUSTED` | Certificate rejected |
| Token validation | `TOKEN_EXPIRED`, `TOKEN_AUDIENCE_INVALID` | Token invalid or expired in flow |
| Risk policy | `RISK_BLOCKED`, `STEP_UP_REQUIRED` | Policy requires extra proof or blocks |
| Rate limit | `THROTTLED` | Request throttled |
| Provider/system | `IDP_UNAVAILABLE`, `AUTH_BACKEND_ERROR` | Infrastructure fault, not wrong credentials |
| Client/protocol | `MALFORMED_REQUEST`, `UNSUPPORTED_FLOW` | Invalid request or protocol |

### 6.1. Separating credential failures from system failures

If an identity provider suffers an outage, failure rates can spike even with no attacker present. Dashboards need a dedicated `system_error_rate` or provider availability metric. Do not count database timeouts or JWKS errors as password failures.

### 6.2. Separating unknown principals from invalid credentials

These two reason codes are valuable for internal analysis, but they should not be exposed separately in public responses when account enumeration is a risk. The metric pipeline can retain controlled classification within a secured boundary.

### 6.3. Standardizing reason codes

Services must share a common vocabulary. Do not let one backend log `BAD_PASSWORD`, another log `401`, and a third log free-text messages that cannot be grouped. Version schemas and maintain mappings when implementations change.

## 7. Dimensions for analysis

Overall metrics show volume, while dimensions uncover patterns.

| Dimension | Analytical Question |
| --- | --- |
| Authentication method | Password, TOTP, passkey, certificate, or federation? |
| Failure stage | Password, MFA, token validation, or policy? |
| Principal reference | Are one or many accounts being targeted? |
| Source network | Single IP/ASN or many sources? |
| Client application | Web, mobile, API client, or legacy app? |
| Tenant | Single organization or multiple organizations? |
| Device/risk context | New, managed, or suspicious device? |
| Provider | Is a specific IdP or region failing? |
| Endpoint | Login, refresh, MFA challenge, or recovery? |
| Geography | Are there unusual regional shifts at an approximate level? |
| User agent family | Single automation pattern or diverse browsers? |

Not every dimension belongs directly in metric labels. High-cardinality values like user ID, email, IP, or raw user agent can overload metrics systems and increase privacy risk. Use aggregations, top-N queries, secured event stores, or appropriate pseudonymous references.

## 8. Analysis by principal and source

### 8.1. Multiple failures on one principal

May indicate:
- A user forgot their password;
- A password manager submitting outdated credentials;
- An attacker brute-forcing a single account;
- A bot trying a password list against one account.

Also inspect source diversity, device history, MFA outcomes, and recent history.

### 8.2. Multiple principals from one source

May indicate:
- Password spraying;
- Credential stuffing;
- Bots or proxies;
- Shared NAT, office, or campus network;
- A misconfigured internal application.

Do not automatically block an entire IP if legitimate users share NAT. Combine ASN, network reputation, request patterns, and client identity.

### 8.3. One principal from multiple sources

May indicate:
- A user switching between Wi-Fi and mobile networks;
- VPNs or corporate proxies;
- Distributed attacker requests;
- Shared sessions or credentials.

Analyze across time, device context, authentication method, and risk signals; do not treat IP as device identity.

### 8.4. Low-and-slow

Attackers may try a single password across many accounts at a low rate to evade per-account thresholds. Metrics must measure unique principals, source distributions, and patterns over longer windows.

## 9. Detecting attack patterns

| Pattern | Metric Indicators | Additional Signals |
| --- | --- | --- |
| Brute force | Many failures on one principal in a short window | Single source/device, rapid password attempts |
| Password spraying | One or a few passwords tried across many principals | Many accounts, same source or pattern |
| Credential stuffing | Interleaved failures and successes across many accounts | Automation sources, credential reuse patterns |
| Distributed guessing | Failures spread across many sources | Unusual ASN/device/network diversity |
| Account enumeration | Many identifiers probed, many unknown principals | Response/timing probes |
| MFA fatigue | Many challenges/pushes denied or timed out | Single principal, repeated push requests |
| Legacy protocol abuse | Rising failures on legacy endpoints | Unsupported clients/protocols |
| Service misconfiguration | Simultaneous failures from one client/workload | Release/config change, provider errors |

### 9.1. Do not infer attacks from volume alone

A school starting the school day can generate many simultaneous logins. A password reset campaign can raise failures due to outdated password managers. Metrics must be compared against baselines by hour/day, tenant, client, and seasonality.

### 9.2. Failures followed by success

A burst of failures followed by a success does not necessarily indicate compromise, but it may indicate an attacker eventually guessing right or using a leaked credential. Track `success_after_failures`, especially when accompanied by new sources/devices or unusual post-login behavior.

## 10. Baselines and thresholds

### 10.1. Contextual baselines

Baselines can be built by:
- Hour of day and day of week;
- Tenant and user population size;
- Authentication method;
- Client application/version;
- Region/availability zone;
- Active user count;
- Product events such as start of semester or payroll day.

Do not compare a 100-user tenant to a 100,000-user tenant using the same absolute threshold.

### 10.2. Absolute and relative thresholds

You can combine:
- Absolute count: at least \(N\) failures in \(W\) minutes;
- Rate: failure rate exceeding a threshold;
- Deviation: \(X\)-times increase over baseline;
- Unique principal count: many distinct accounts affected;
- Source concentration/diversity: concentrated or distributed sources;
- Success-after-failure: successful login following an attempt sequence.

A good alert typically requires a minimum volume floor to avoid noise plus an unusual increase relative to baseline.

### 10.3. Do not set thresholds on intuition alone

Use historical data, staging load tests, and incident simulations to tune thresholds. Track false positives/false negatives and tune per authentication flow. Every threshold change should have an owner, rationale, version, and audit trail.

### 10.4. Cold start

New tenants or clients have limited baseline history. Use conservative global baselines, absolute floors, and risk-based policies; do not equate “no history” with “no risk”.

## 11. Alert severity and actions

Metrics must map to concrete actions.

| Level | Example | Action |
| --- | --- | --- |
| Informational | Slight failure rise within baseline | Dashboard only, no paging |
| Low | One principal has multiple failures | Light throttling, monitor |
| Medium | One source tries many principals | Risk challenge, rate limit, investigate |
| High | Spraying/stuffing with clear volume and pattern | Tighten protections, selectively block source, notify security |
| Critical | Failures with suspicious success, compromise signals, or admin target | Incident response, revoke related sessions/credentials, step-up/deny |

Do not automatically lock all accounts solely from an aggregate metric. Doing so can cause denial of service. Select actions based on confidence, scope, and impact.

### 11.1. Alert suppression

Suppression prevents alert storms, but it must not hide a new pattern or discard evidence. You can group by principal/source/tenant over a short window while preserving counts and event references.

### 11.2. Escalation

Alerts need owners, severities, runbooks, response SLAs, and closure criteria. If an alert leads to no decision or action, review the quality of the metric.

## 12. Failed login dashboards

An effective operational dashboard should answer:
- Is volume rising or falling?
- Where is the failure rate shifting?
- How many unique principals are affected?
- Are failures concentrated in password, MFA, passkey, or provider?
- Is one source targeting many accounts or are many sources targeting one account?
- Are there successes after failure bursts?
- Did changes start after a specific deployment or IdP configuration change?
- How many requests did controls throttle/challenge/block?

### 12.1. Suggested layout

| Panel | Content |
| --- | --- |
| Overview | Failed/successful attempts and failure rate over time |
| Failure reason | Distribution of reason codes/stages |
| Principal impact | Unique principals, top affected pseudonymous refs |
| Source analysis | Top networks/sources and source diversity |
| Authentication method | Password/MFA/passkey/certificate/SSO |
| Tenant/client | Tenants and clients with spikes |
| Provider health | IdP latency, timeouts, and error rates |
| Controls | Throttle, challenge, deny, and lockout counts |
| Correlation | Success after failures, suspicious session creation |

### 12.2. Do not expose PII broadly

General dashboards should use aggregates and pseudonymous references. Raw emails, phone numbers, IPs, or detailed user-agents belong only to investigators with authorized permissions and legitimate purpose.

## 13. Telemetry event schema

A standardized event can follow this structure:

~~~json
{
  "event_id": "evt_01JQ9F2A",
  "attempt_id": "att_01JQ9F29",
  "event_time": "2026-11-22T08:15:00Z",
  "ingested_at": "2026-11-22T08:15:01Z",
  "event_type": "authentication_attempt",
  "outcome": "failure",
  "failure_class": "credential_rejected",
  "failure_reason": "INVALID_CREDENTIAL",
  "principal_ref": "principal_hmac_7f3a",
  "tenant_ref": "tenant_42",
  "client_id": "web-portal",
  "auth_method": "password",
  "failure_stage": "primary_credential",
  "source_network_ref": "network_ref_19",
  "device_ref": "device_ref_88",
  "provider": "first_party",
  "risk_action": "none",
  "policy_version": "auth-policy-12"
}
~~~

This is an illustrative schema, not a rigid requirement. Include only fields needed for detection and auditing. Do not log passwords, OTPs, recovery codes, access tokens, refresh tokens, session cookies, or private keys.

### 13.1. Event identity

`event_id` is unique to the telemetry event; `attempt_id` links stages belonging to the same authentication attempt. Do not use emails or raw usernames as event IDs.

### 13.2. Pseudonymous principal references

References can be generated using a keyed HMAC over a canonical identifier or internal subject ID. HMAC keys must be protected and have a rotation plan. Do not use unkeyed email hashes as pseudonyms because attackers can run dictionary lookups. Restrict access to mappings from pseudonyms back to real identities.

### 13.3. Schema versioning

Include `schema_version` or contract version so consumers understand field semantics. When changing failure reasons or event definitions, update dashboards, alerts, and queries together.

## 14. Privacy and data minimization

Authentication telemetry can reveal user habits, devices, approximate locations, and identities. Over-collecting increases risk if log stores or analytics are breached.

### 14.1. Principles

- Collect minimal fields needed for detection and investigation;
- Prefer aggregated/pseudonymized references;
- Never log authentication secrets;
- Restrict raw IPs and identifiers by purpose;
- Limit retention and access permissions;
- Separate operational dashboards from detailed investigative data;
- Audit access to sensitive data;
- Define deletion and legal hold policies.

### 14.2. IP and geography

IP addresses are sensitive data in many contexts and may indicate egress location rather than the user's true location. If only pattern detection is needed, use network/ASN references or coarse regions. Do not infer GPS coordinates from IPs.

### 14.3. Never log credentials

Strictly avoid logging:
- Passwords or password fragments;
- OTP/TOTP values;
- Recovery codes;
- Authorization headers;
- Access/refresh tokens;
- Session cookies;
- Private keys or secrets;
- Full WebAuthn challenges/responses if linkable or replayable unnecessarily.

If protocol metadata must be stored, store only minimized fields containing no material usable for authentication.

## 15. Cardinality and metrics backend design

Prometheus-like metrics usually use labels with bounded value sets. Adding email, user ID, or raw IP directly as labels can cause cardinality to explode, raising costs and degrading the metrics backend.

### 15.1. Suitable labels

Examples:
- `auth_method`: `password`, `totp`, `webauthn`, `certificate`;
- `failure_class`: `credential`, `mfa`, `token`, `provider`, `policy`;
- `client_type`: `web`, `mobile`, `api`;
- `environment`: `prod`, `staging`;
- `tenant_tier`: `standard`, `enterprise` if the set of values is small;
- `provider`: a predefined set of IdPs.

### 15.2. Avoid high-cardinality labels

Avoid labels such as:
- Email;
- Username;
- Raw IP;
- Session ID;
- Token ID;
- Arbitrary user-agent;
- Unbounded resource IDs.

Details per principal/source belong in a secured event store, log analytics, or constrained queries—not in unbounded time-series labels.

### 15.3. Top-N and sketches

To analyze unique principals or sources at scale, use approximate distinct sketches (such as HyperLogLog) or query aggregations. Approximations must be clearly documented; do not use approximate counts as the sole evidence for locking accounts.

### 15.4. Sampling

Sampling can reduce event store costs, but exact metric counts must be updated before or independently of sampling. Do not compute total failed logins from sampled logs without adjustment.

## 16. Distributed telemetry and data quality

A distributed system may emit events from gateways, identity services, MFA providers, and backends. The same attempt might be recorded in multiple places.

### 16.1. Avoiding double-counting

Pick one authoritative source for the final outcome of an authentication attempt. Other stage events remain useful for analysis, but must link via `attempt_id` and not be summed into multiple failed attempts.

### 16.2. Late/out-of-order events

Events may arrive out of order due to queue retries or network delays. Order by event time and version/stage semantics; retain ingest time to monitor pipeline lag.

### 16.3. Event loss

Monitor telemetry drops, queue lag, producer errors, and consumer lag. A failed login dashboard reading zero while the pipeline is broken does not mean there are no login failures.

### 16.4. Clock skew

Skewed clocks can distort windows, bursts, and correlation. Use time synchronization, store UTC, and detect anomalous timestamps. Do not rely on untrusted client timestamps as the sole source.

### 16.5. Cross-service correlation

Use correlation IDs/trace IDs to link the gateway, IdP, and backend. Trace IDs serve observability, not identity or authorization proof. Do not allow clients to control correlation metadata to overwrite audit identities.

## 17. Metrics and account lockout/rate limiting

Failed login metrics can trigger controls, but they must avoid lockout DoS.

### 17.1. Progressive controls

Can escalate gradually:
- Rate limits per account reference;
- Rate limits per source/network/client;
- Progressive delays;
- CAPTCHAs or risk challenges;
- Requiring step-up authentication;
- Temporarily blocking a high-confidence bad source;
- Revoking sessions when evidence of compromise exists.

### 17.2. Avoiding hard locks based solely on error counts

Attackers can send repeated wrong passwords to lock a victim's account. Distinguish:
- Request throttling;
- Request challenging;
- Temporary source blocking;
- Policy-driven account lock;
- Compromise-driven account suspension.

Different actions carry different impacts and recovery paths.

### 17.3. Control feedback

Record `risk_action` or control outcomes to know what metrics triggered. Monitor false positives, user friction, support tickets, and challenge pass rates for tuning.

## 18. Combining with other signals

A failed login is a signal, not a verdict.

Combine with:
- Login success after multiple failures;
- Unusual MFA push denials/approvals;
- New devices or changed device posture;
- Impossible travel or new networks;
- Refresh token reuse;
- Password resets/recovery near login time;
- Unusual post-login API behavior;
- Privileged accounts or sensitive operations;
- Multiple accounts sharing the same credential failure pattern.

### 18.1. Avoid double-counting evidence

A rate-limited request might simultaneously produce `throttled`, `risk_blocked`, and `login_failed` events. Define which metric counts attempts, which counts control actions, and which counts policy decisions. Do not add them up into three failed logins.

### 18.2. Risk scores

Scores can combine volume, rate, unique principals, source diversity, and corroborating signals. Scores need calibration and explainability. Do not let a single metric automatically lock accounts or revoke all sessions.

## 19. Normalization and metric-update pseudocode

~~~text
process_authentication_result(event):
    require valid_event_schema(event)
    require event.event_time_is_acceptable
    require event.event_id is unique

    normalized = normalize_auth_event(event)
    if duplicate(normalized.event_id):
        return DUPLICATE_IGNORED

    if normalized.type == AUTHENTICATION_STAGE:
        store_stage_event(normalized)
        update_attempt_state(normalized.attempt_id)
        return STAGE_RECORDED

    if normalized.type != AUTHENTICATION_ATTEMPT_FINAL:
        return NON_LOGIN_EVENT

    if normalized.outcome == FAILURE:
        increment_counter(
            auth_attempts_total,
            labels = bounded_labels(normalized)
        )
        increment_counter(
            auth_failures_total,
            labels = bounded_failure_labels(normalized)
        )
        update_window_aggregates(
            principal_ref = pseudonymize(normalized.principal),
            source_ref = normalize_network_ref(normalized.source),
            tenant_ref = normalized.tenant_ref,
            event_time = normalized.event_time
        )
    else if normalized.outcome == SUCCESS:
        increment_counter(auth_attempts_total, bounded_labels(normalized))
        increment_counter(auth_successes_total, bounded_labels(normalized))
        correlate_with_recent_failures(normalized)

    evaluate_alert_rules()
    return METRIC_UPDATED
~~~

The pseudocode illustrates the logic. Production implementations need transactions/idempotency, event-time windowing, bounded labels, late-event handling, queue retries, sampling semantics, and protection of pseudonymization keys.

## 20. Metric analysis example

Suppose over 5 minutes a tenant experiences:
- 1,000 authentication attempts;
- 180 failures;
- 820 successes;
- 140 distinct principals with failures;
- 90% of failures at the password stage;
- 70% of failures originating from a handful of new networks;
- 6 successes after failure sequences on accounts with previously unseen devices.

We compute:

\[
FailureRate = \frac{180}{1000} \times 100 = 18\%
\]

An 18% rate may be high compared to that tenant's baseline, yet insufficient on its own to prove compromise. High unique principals and new networks are consistent with spraying; `success-after-failures` on new devices raises suspicion. Inspect client versions, time of day, password policy changes, IdP health, and whether this coincides with a semester start event.

### 20.1. Another example: outage

If 500 failures in 5 minutes primarily carry reason `IDP_UNAVAILABLE`, multiple tenants and clients are simultaneously affected, provider latency spikes concurrently, and no per-principal/source pattern emerges, this points to an outage. Alerts should route to identity provider operations rather than defaulting to brute force.

### 20.2. Low-and-slow example

If 300 distinct accounts each see one failure over 24 hours, total volume stays low in a 1-minute window. Long-window unique principal metrics and source/device patterns can catch spraying that burst thresholds miss.

## 21. Testing failed login metrics

Test in staging using synthetic accounts and credentials. Never run password spraying or brute force against production systems.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Invalid password | One wrong-password attempt | Increments failed attempt strictly once |
| Unknown principal | Non-existent identifier | Classified internally, not exposed in public response |
| MFA failure | Password valid, MFA fails | Counts MFA failure stage, does not double-count attempt |
| MFA push | Multiple pushes in one attempt | Separate challenge events, does not multiply login attempts |
| Passkey failure | Assertion fails challenge/origin | Records WebAuthn failure class |
| Certificate failure | Expired/revoked cert | Distinguishes certificate/policy failure |
| Provider outage | IdP timeout | Increments provider error metric, not labeled wrong password |
| Duplicate event | Same `event_id` sent twice | Counted only once |
| Multiple stages | One attempt emits multiple stage events | Only one final attempt count |
| Retry | Client retries on timeout | Deduplicated by attempt/event contract |
| Brute force pattern | Many failures on one principal | Alerts on per-principal window |
| Password spraying | One source tries many principals | Alerts on unique principal/source |
| Distributed low-and-slow | Few failures per account, many accounts | Detected via long window/unique principals |
| Success after failures | Login success after failure streak | Correlated and risk elevated with context |
| Shared NAT | Many legitimate users share a source | Source not blocked on volume alone |
| Account lockout DoS | Attacker generates failures for victim | Controls do not easily lock victim account |
| Clock skew | Skewed event timestamps | Quality flagged/detected; no phantom burst |
| Late event | Event arrives late | Updates correct event-time window |
| Event loss | Queue/consumer drops events | Telemetry health warns of incomplete metrics |
| Cardinality | Highly diverse identifiers/IPs | Metric labels remain bounded |
| Privacy | General dashboard | No raw emails/phones/tokens exposed |
| Retention | Event reaches expiration | Purged/pseudonymized per policy |
| Threshold change | Baseline or threshold updated | Version and audit recorded |
| Sampling | Event details sampled | Exact counters preserved |
| Tenant imbalance | Large vs. small tenants | Thresholds/baselines scaled appropriately |

### 21.1. Security and data invariants

- A final authentication attempt is counted strictly once;
- Provider/system failures are never misclassified as invalid passwords;
- MFA stage events never inflate login attempt counts;
- Metrics never contain raw credentials or tokens;
- High-cardinality identifiers never become time-series labels;
- Pipeline drops/lag are observed independently;
- A zero metric is never interpreted as no failures while telemetry is unhealthy;
- Alerts never automatically lock accounts on volume alone;
- Events and metrics have versioned schemas, time windows, and reason semantics.

## 22. Common implementation errors

| Error | Consequence | Remedy |
| --- | --- | --- |
| Counting every HTTP 401 as a failed login | API authorization failures miscounted | Use authentication event semantics |
| Counting every retry as a new attempt | Volume inflated | Attempt IDs and deduplication |
| Mixing provider outages with wrong passwords | False attack alerts | Separate failure classes |
| Measuring only total volume | Misses spraying/distributed patterns | Principal/source/tenant dimensions |
| Using only per-IP thresholds | Misses distributed attacks and blocks NATs | Multi-dimensional detection |
| Using only per-account lockouts | Attackers cause DoS | Progressive controls and risk-based policies |
| Metric labels containing email/IP | Cardinality and privacy risk | Bounded labels, pseudonymous event store |
| Computing rates when denominator is 0 | NaN or misleading figures | No-data/null semantics |
| Ignoring event time | Queue delays cause phantom bursts | UTC event-time windowing |
| Not monitoring telemetry lag | False zero metrics when pipeline breaks | Pipeline health metrics |
| Fixed alert thresholds | Seasonal/tenant false positives | Contextual baselines and thresholds |
| Not separating MFA challenges | One login counted as multiple failures | Attempt/stage model |
| Computing counters from sampled raw logs | Lost counts | Counters independent of sampling |
| Not auditing threshold changes | Hard to explain alert drift | Versioning, owners, and change audits |

## 23. Production checklist

1. **Event definition:** Are failed logins defined at the attempt level or request level?
2. **Outcome:** Are success, failure, challenge, throttle, and provider error distinguished?
3. **Stage:** Do password, MFA, passkey, certificate, and federation have distinct reason codes?
4. **Deduplication:** Are retries, duplicates, and multi-stage events properly linked?
5. **Time:** Are UTC event time, ingest lag, clock skew, and late events handled?
6. **Metrics:** Do count, rate, unique principal, per-principal/source, and success-after-failures exist?
7. **Dimensions:** Are method, stage, tenant, client, provider, and network analyzed?
8. **Baseline:** Do thresholds reflect scale, seasonality, and operating hours?
9. **Detection:** Are there rules for brute force, spraying, stuffing, low-and-slow, and MFA fatigue?
10. **False positives:** Are shared NATs, mobile networks, password resets, and buggy clients accounted for?
11. **Controls:** Do rate limits, challenges, step-up, and revocations have clear severities/owners?
12. **DoS resistance:** Can failed login metrics be easily abused to lock victim accounts?
13. **Privacy:** Are identifiers pseudonymized; do raw IPs/PII have access controls and retention?
14. **Cardinality:** Do metric labels use a bounded vocabulary?
15. **Pipeline:** Do queue lag, dropped events, sampling, and consumer health have dedicated metrics?
16. **Dashboard:** Are there panels for volume, reasons, principals, sources, providers, and control outcomes?
17. **Audit:** Are alerts, thresholds, policy versions, and actions logged?
18. **Testing:** Have duplicates, outages, spraying, NAT, late events, and telemetry loss been tested?

## 24. Case study exercise

A learning platform has 20,000 users. After updating the login service, the dashboard records a fourfold increase in failed logins over 15 minutes. The current metric only counts HTTP 401 responses from the gateway. Some requests are wrong passwords, some are expired MFA challenges, and some are IdP timeouts. Mobile clients retry on weak networks. Simultaneously, a group of admin accounts shows login successes after multiple failures from new devices.

**Requirements:**

1. Identify at least **eight reasons** why the current metric is distorted or insufficient to draw conclusions.
2. Design an attempt/stage/final outcome schema and reason codes.
3. Define failed count, failure rate, unique principals, and per-source metrics.
4. Propose how to deduplicate mobile retries and multi-stage MFA.
5. Design a dashboard separating a provider outage from a credential attack.
6. Build alerts for brute force, spraying, and success-after-failures.
7. Propose rate limits/challenges without causing lockout DoS.
8. Determine what data to retain for investigation and what data must be avoided.

**Reference hints:** Do not use HTTP 401 as the sole definition; normalize authentication attempts; separate provider failures, password failures, and MFA stages; use event IDs/attempt IDs; monitor unique principals/sources and baselines; investigate admin successes on new devices; never lock accounts on volume alone.

## 25. Key Takeaways

- **Failed login metrics** measure unsuccessful authentication attempts under a consistent definition; not every HTTP error is a login failure.
- Measure counts, rates, unique principals, per-principal/source counts, MFA failures, and provider errors separately.
- Distinguish password rejections, unknown principals, MFA failures, policy blocks, and system outages.
- Use attempt IDs, event IDs, UTC event times, and deduplication to avoid double-counting.
- Analyze by principal, source, tenant, client, method, and failure stage to recognize brute force, spraying, and low-and-slow attacks.
- Baselines and thresholds must match scale, seasonality, and authentication context; volume alone does not prove an attack.
- Do not let metrics automatically trigger account lockouts easily abused for DoS; choose throttling/challenges/step-up based on confidence.
- Protect privacy through data minimization, pseudonymous references, bounded metric labels, and retention.
- Monitor telemetry health so a zero metric is never mistaken for zero failures.
- Alerts need owners, runbooks, severities, and feedback loops to reduce false positives.

Failed login monitoring is effective when **each number accurately reflects one authentication attempt, each failure has a clear actionable reason, and observability data is properly protected**. Combining metrics with baselines, context, pipeline health, and other authentication signals detects attacks without turning ordinary login errors into false incidents.
