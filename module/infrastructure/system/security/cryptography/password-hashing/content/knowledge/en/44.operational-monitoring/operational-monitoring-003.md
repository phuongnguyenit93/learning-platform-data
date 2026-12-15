# Measuring Failed Logins: Operational Monitoring for Password Authentication Flows

## 1. Why Measure Failed Logins?

Failed logins are a vital operational and security signal. Occasional mistyped passwords are normal user behavior: forgotten passwords, Caps Lock left on, or legacy clients sending expired credentials. However, an unusual surge can signal brute force, password spraying, credential stuffing, bots, or a post-deployment regression.

Looking solely at HTTP 401 counts leaves operations blind to what is happening. A rejected request could stem from a wrong password, disabled account, rate limit, incomplete MFA, corrupted verifier, or unavailable KMS/database. Each scenario has different causes and remediation steps.

The lesson **"Measuring Failed Logins"** belongs to the **Operational Monitoring** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. This module focuses on storing and verifying passwords securely against **offline guessing** threats while distinguishing password hashing from general encryption. Accordingly, monitoring must help detect password-guessing activity and verification incidents without exposing passwords, password verifiers, or secrets.

> **Principle:** Count events accurately, classify causes accurately, choose proper denominators, and keep identifying data in access-controlled stores. Metrics show trends; security logs/events support investigation; alerts fire only on signals reliable enough to act upon.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish password mismatches from account policy, rate limit, and dependency errors.
2. Define metrics for login attempts, failed verifications, failure ratios, and verify latency.
3. Design event schemas that exclude passwords, verifiers, tokens, or peppers.
4. Select low-cardinality labels and protect identifying data.
5. Build dashboards segmented by service, region, auth method, and KDF.
6. Detect brute force, password spraying, credential stuffing, and distributed attack sources.
7. Establish baselines, thresholds, and alerts accounting for normal traffic.
8. Monitor KDF latency, CPU/RAM, queues, KMS, and databases to tell attacks apart from infrastructure incidents.
9. Handle distributed metrics/events, sampling, duplicates, and data loss.
10. Write runbooks and tests to verify telemetry works properly.

## 2. Classifying Login Outcomes Before Measuring

A single "login failed" metric is rarely sufficient. First, align outcome definitions across the auth service, gateway, dashboards, and SIEM.

| Internal Outcome | Meaning | Counts as Password Mismatch? | Handling Direction |
| --- | --- | --- | --- |
| **success** | Password verified and required policy steps completed | No | Monitor successful logins and risk signals |
| **invalid_credentials** | Identifier/password failed to prove identity | Yes | Count failed verification, apply rate limit/risk policy |
| **throttled** | Request rate-limited before or during verification | Not necessarily | Track abuse and capacity; do not label as wrong password |
| **account_policy_denied** | Account disabled, suspended, or ineligible | No | Track policy decisions separately |
| **mfa_failed** | Password may be right, but MFA step did not complete | No | Track MFA failures separately |
| **invalid_verifier** | Stored verifier malformed, corrupted, or has invalid parameters | No | Fail closed; alert on data/deployment error |
| **dependency_unavailable** | KMS, pepper provider, database, or KDF service unavailable | No | Monitor availability and incidents |
| **validation_rejected** | Request missing fields, wrong types, or exceeding input limits | No | Monitor API abuse/input quality |
| **cancelled/abandoned** | User abandoned flow or request cancelled | No | Separate from password mismatch |

The outcome names above are an illustrative contract. A system may use different enum values, provided it maintains the distinction between **invalid credentials** and **inability to verify credentials**.

### 2.1. HTTP Status Alone Is Insufficient for Classification

Many applications return 401 for wrong passwords, non-existent accounts, and missing tokens. Some gateways return 429 on rate limits. Do not infer causes solely from HTTP status codes:

- An HTTP 401 may encompass password mismatches or missing authentication headers;
- An HTTP 403 may represent an account policy denial after a valid password;
- An HTTP 429 may occur before the KDF runs;
- An HTTP 500/503 may be a KMS/database/KDF dependency failure;
- A client-timed-out request may have already finished server-side processing.

Instrument at the auth service layer where the verification outcome is known, then link requests with gateway/edge telemetry via a correlation ID.

### 2.2. Do Not Mix Mismatches with Corrupted Verifiers

If the password is wrong against a valid verifier, that is a normal mismatch. If the PHC string is truncated, cost exceeds bounds, or the adapter does not support the format, that is a verifier error. Merging both into one metric destroys visibility into corruption, migration bugs, or tampered data.

Similarly, a KMS timeout fetching a pepper is not a wrong password. The system cannot prove the password is valid so it must fail closed while emitting an availability signal.

### 2.3. Public Responses and Internal Outcomes Can Differ

To mitigate account enumeration, public responses may return the same message for non-existent identifiers and wrong passwords. Internal telemetry still needs to distinguish causes in access-restricted stores.

Never include account existence, usernames, or verifier status in client responses. Only internal security events/logs may retain details needed for investigation under dedicated policies.

## 3. Defining What to Measure

Do not start with dashboards. Write metric definitions first so every service calculates consistently.

### 3.1. Login Attempt

A login attempt is a single authentication request received by the server under the chosen contract. Define where counting starts:

- Counting at edge: measures all requests hitting the gateway, including those blocked before reaching the auth service;
- Counting at auth service: measures requests reaching login logic;
- Counting at verifier: measures actual KDF/verify executions.

These three numbers are not identical. Maintain separate metrics when measuring traffic, auth decisions, and KDF workload.

### 3.2. Failed Verification Count

Counts how many times the password verifier returned a mismatch:

```text
failed_verification_count =
    count(outcome == invalid_credentials
          AND credential_verification_was_attempted)
```

If a non-existent identifier goes through a dummy verifier, it may be grouped under `invalid_credentials` in public/internal metrics to avoid leaking account existence. An access-restricted investigative event can additionally record the lookup result if required.

Do not add requests throttled before the KDF into the failed verification count. Those requests are rate-limited attempts, not failed password verifications.

### 3.3. Failure Ratio

A useful definition is the ratio of mismatches among completed credential verifications:

\[
\text{verification failure ratio} =
\frac{\text{invalid credential verifications}}
{\text{successful verifications}+\text{invalid credential verifications}}
\]

Exclude throttled requests, malformed requests, MFA failures, or KMS outages from this denominator. Those groups have separate metrics.

If you need to measure the overall ratio of unsuccessful login requests, name it differently—such as request rejection ratio:

\[
\text{request rejection ratio} =
\frac{\text{all rejected login requests}}
{\text{all login requests}}
\]

The two ratios answer different questions. Never use a vague "failure rate" label without stating the exact numerator and denominator.

### 3.4. Failure Rate Over Time

Measures event velocity, such as mismatches per minute:

\[
\text{failed verifications per minute} =
\frac{\text{mismatch events in window}}{\text{window minutes}}
\]

Rate is useful for spotting spikes, but must be viewed alongside traffic volume. 100 mismatches/minute means something very different for a system receiving 120 versus 100,000 verifications/minute.

### 3.5. Distinct Principals and Distinct Sources

To detect spraying or credential stuffing, you need to know:

- How many distinct account pseudonyms are targeted;
- From how many distinct sources a single account receives attempts;
- How many accounts a single source attempts;
- Whether a device/client fingerprint is reused across many accounts;
- Whether credential success follows a series of failures.

This is typically analyzed on a security event stream/SIEM or via controlled log queries, rather than Prometheus labels per username/IP.

## 4. Choosing Instrumentation Points in the Login Flow

To count accurately, instrument distinct stages:

1. **Request received:** request arrives at edge or auth endpoint;
2. **Input validation:** whether the request structure is valid;
3. **Rate-limit decision:** allow, challenge, or throttle;
4. **Principal lookup:** locate record by identifier;
5. **Verifier parse:** whether format, algorithm, and cost are valid;
6. **Password verify:** KDF returns MATCH/MISMATCH or error;
7. **Account policy:** account status and MFA requirements;
8. **Session issue:** session/token issuance succeeds or fails;
9. **Audit publish:** whether the event was written to the pipeline.

```mermaid
flowchart TD
    A["Request received"] --> B["Validate input"]
    B --> C{"Rate limit"}
    C -- "Blocked" --> D["throttled event"]
    C -- "Allowed" --> E["Lookup principal / dummy path"]
    E --> F["Parse bounded verifier"]
    F --> G["Run password KDF"]
    G --> H{"Verify result"}
    H -- "Mismatch" --> I["invalid_credentials event"]
    H -- "Verifier error" --> J["invalid_verifier event"]
    H -- "Dependency error" --> K["dependency_unavailable event"]
    H -- "Match" --> L["Account policy / MFA"]
    L --> M{"Allowed?"}
    M -- "No" --> N["account_policy_denied or mfa_failed"]
    M -- "Yes" --> O["Issue session"]
    O --> P["success event"]
```

### 4.1. Counting One Attempt Exactly Once

A login request may traverse multiple services or retries. If every layer increments the same counter, numbers get multiplied. Assign one owner per metric:

- Edge owns request ingress/rejection;
- Auth service owns credential verification outcomes;
- Session service owns session issuance;
- KDF worker owns execution latency/resource metrics.

Use a request ID/event ID to correlate events, without putting unique IDs into metric labels.

### 4.2. Retries and Idempotency

If a client retries after a timeout, the server may have already processed the prior request. Distinguish:

- New request attempt;
- Retry of the same logical request;
- Internal retry when calling database/KMS;
- Duplicate event due to message broker redelivery.

Ingress metrics can count every HTTP request. Logical outcome events need an idempotency key or deduplication to avoid double-counting a single authentication decision.

## 5. Designing Low-Cardinality Metrics

Metric labels must have finite, stable value sets. High-cardinality labels inflate memory, increase query costs, and can cause monitoring data loss.

### 5.1. Suitable Labels

Examples:

- `service`;
- `environment`;
- `region`;
- `auth_method` (`password`, `passkey`, `client_credential`);
- `outcome` (`success`, `invalid_credentials`, `throttled`, `system_error`);
- `algorithm_family` (`argon2id`, `bcrypt`, `scrypt`, `pbkdf2`, `unknown`);
- `client_type` (`web`, `mobile`, `service`);
- `tenant_tier` if group counts are strictly bounded.

### 5.2. Avoid Unbounded Labels

Never use the following as metric labels:

- username/email;
- raw account ID;
- raw IP address;
- session ID;
- request/correlation ID;
- raw user-agent;
- unique device ID;
- password, token, or verifier.

These values produce massive cardinality, and several are sensitive data.

### 5.3. Separating Metrics and Security Events

| Data | Purpose | Storage |
| --- | --- | --- |
| Aggregate counter | Dashboards, alerts, trends | Metrics backend, finite labels |
| Histogram | Latency, KDF duration | Metrics backend, deliberate buckets |
| Security event | Investigating account/source patterns | Access-restricted logs/SIEM, explicit retention |
| Trace | Analyzing cross-service latency | Trace backend, credential attributes scrubbed |
| Audit record | Evidence of authentication actions | Audit store with integrity/access controls |

If you need to investigate an account receiving repeated attempts, use an event store/SIEM with a pseudonymized account reference or controlled internal ID. Never move account IDs into labels just for query convenience.

### 5.4. Pseudonymization

In security events, an account reference can be created by computing an HMAC over the canonical identifier using a telemetry-only key:

```text
principal_ref = HMAC-SHA-256(telemetry_key, canonical_identifier)
```

Do not use plain `SHA-256(identifier)` when identifiers are guessable; attackers can run dictionary attacks to recover emails/usernames. The HMAC key must be managed separately with rotation and restricted access.

Pseudonymization does not make data completely anonymous. Restrict readers, retention, exports, and usage purposes. Never put canonical identifiers or HMAC keys into metrics.

## 6. Event Schema for Failed Logins

An event should contain enough context for analysis without carrying credentials.

### 6.1. Safe Event Example

```json
{
  "event_name": "auth.login.failed",
  "event_id": "evt-unique-id",
  "timestamp": "2026-11-29T10:30:00Z",
  "service": "auth-api",
  "environment": "production",
  "region": "ap-southeast",
  "outcome": "invalid_credentials",
  "auth_method": "password",
  "algorithm_family": "argon2id",
  "principal_ref": "hmac:v3:opaque-value",
  "source_network": "203.0.113.0/24",
  "client_type": "web",
  "request_id": "req-opaque-id",
  "verify_duration_ms": 184,
  "rate_limit_decision": "allowed"
}
```

Example values are synthetic. In production, evaluate whether storing source networks is needed, use appropriate subnets/buckets, and enforce access controls/retention. Request IDs belong only in logs/events, not metric labels.

### 6.2. Fields That Must Never Be Logged

- Candidate passwords, whether correct or wrong;
- Password verifiers/PHC strings/modular crypt strings;
- Full salts or digests unless explicitly approved for a justified need;
- Peppers, HMAC keys, KMS responses containing key material;
- Authorization headers, API keys, bearer tokens;
- Session cookies, refresh tokens, reset tokens;
- Full request bodies of login endpoints.

Never log password values after hashing or encoding. A hashed password remains a sensitive credential verifier usable for offline guessing.

### 6.3. Event Outcomes and Detailed Reasons

Public outcomes can remain grouped while detailed failure reasons stay in a restricted internal field:

| Public/Metric Outcome | Restricted Event Reason |
| --- | --- |
| `invalid_credentials` | `password_mismatch` / `principal_not_found_dummy_path` |
| `system_error` | `verifier_parse_error` / `kdf_library_error` / `pepper_kms_timeout` |
| `throttled` | `source_bucket_limit` / `principal_risk_limit` / `global_kdf_capacity` |
| `account_policy_denied` | `account_disabled` / `account_suspended` |

Never allow restricted reasons to reach API clients. Constrain fields and enums; avoid logging raw exception messages that might contain inputs or secrets.

## 7. Application Instrumentation

The examples below illustrate counting outcomes in the auth service layer using the Python Prometheus client. Adapt to your framework and telemetry standards.

### 7.1. Declaring Counters and Histograms

```python
from contextlib import contextmanager
from prometheus_client import Counter, Gauge, Histogram

LOGIN_ATTEMPTS = Counter(
    "auth_login_attempts_total",
    "Login requests classified by outcome",
    ["service", "environment", "region", "auth_method", "outcome"],
)

PASSWORD_VERIFY_DURATION = Histogram(
    "auth_password_verify_duration_seconds",
    "Time spent verifying a stored password verifier",
    ["service", "algorithm_family", "outcome"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0),
)

PASSWORD_VERIFICATIONS = Counter(
    "auth_password_verifications_total",
    "Completed password verifier outcomes",
    ["service", "region", "algorithm_family", "outcome"],
)

KDF_VERIFY_STARTED = Counter(
    "auth_kdf_verify_started_total",
    "Number of KDF verification operations started",
    ["service", "algorithm_family"],
)

KDF_IN_FLIGHT = Gauge(
    "auth_kdf_in_flight",
    "Number of KDF verification operations currently running",
    ["service", "region"],
)


@contextmanager
def track_kdf_in_flight(service, region):
    current = KDF_IN_FLIGHT.labels(service=service, region=region)
    current.inc()
    try:
        yield
    finally:
        current.dec()
```

Counters only increase; never use a counter to hold the current number of running requests. For in-flight concurrency, use a Gauge and increment/decrement via a context manager or instrumentation guaranteeing cleanup.

### 7.2. Recording Outcomes After Classification

```python
ALLOWED_OUTCOMES = {
    "success",
    "invalid_credentials",
    "throttled",
    "account_policy_denied",
    "mfa_failed",
    "invalid_verifier",
    "dependency_unavailable",
    "validation_rejected",
}


def record_login_outcome(
    *,
    service,
    environment,
    region,
    auth_method,
    outcome,
):
    safe_outcome = (
        outcome if outcome in ALLOWED_OUTCOMES else "system_error"
    )
    LOGIN_ATTEMPTS.labels(
        service=service,
        environment=environment,
        region=region,
        auth_method=auth_method,
        outcome=safe_outcome,
    ).inc()
```

Accept only application-controlled enums; never put exception text or client-provided values into labels. If a new error has no dedicated metric outcome label, map it to `system_error` and record the reason in a restricted event.

In this example, the `success` outcome of `LOGIN_ATTEMPTS` indicates the entire login flow completed policy/MFA checks; the `match` outcome of `PASSWORD_VERIFICATIONS` indicates only that the password KDF matched. These two concepts are not interchangeable.

### 7.3. Measuring Duration Only When KDF Actually Runs

```python
import time


def verify_with_metrics(hasher, parsed_verifier, candidate, algorithm, region):
    KDF_VERIFY_STARTED.labels(
        service="auth-api",
        algorithm_family=algorithm,
    ).inc()
    started = time.perf_counter()
    outcome = "error"
    try:
        with track_kdf_in_flight(service="auth-api", region=region):
            matched = hasher.verify(parsed_verifier, candidate)
        outcome = "match" if matched else "mismatch"
        PASSWORD_VERIFICATIONS.labels(
            service="auth-api",
            region=region,
            algorithm_family=algorithm,
            outcome=outcome,
        ).inc()
        return matched
    except PasswordMismatch:
        outcome = "mismatch"
        PASSWORD_VERIFICATIONS.labels(
            service="auth-api",
            region=region,
            algorithm_family=algorithm,
            outcome="mismatch",
        ).inc()
        return False
    finally:
        elapsed = time.perf_counter() - started
        PASSWORD_VERIFY_DURATION.labels(
            service="auth-api",
            algorithm_family=algorithm,
            outcome=outcome,
        ).observe(elapsed)
```

Exception names here are placeholders to illustrate the adapter. This snippet assumes the verifier was already parsed/validated and the pepper retrieved successfully before calling; hence the KDF counter increments right before KDF execution. Production code must catch exact exceptions from the pinned library and catch mismatch before broad exceptions. Never catch all errors and return `False`; doing so corrupts metrics and masks dependency outages.

If verifier parsing fails before the KDF runs, do not record duration into the password verify histogram as if the KDF executed. Maintain a separate parse metric instead.

### 7.4. Use a Monotonic Clock for Duration

Measure elapsed processing time using a monotonic clock such as `perf_counter`, not a wall clock that NTP can step backward or forward. Event timestamps use UTC wall clock; durations use a monotonic clock.

## 8. Minimal Metric Set

A practical monitoring suite should cover these groups:

| Metric | Type | Purpose |
| --- | --- | --- |
| `auth_login_requests_total` | Counter | Login requests arriving at service |
| `auth_login_attempts_total` | Counter | Classified outcomes |
| `auth_password_verifications_total` | Counter | Completed KDF results: `match`/`mismatch` |
| `auth_password_verify_duration_seconds` | Histogram | Verify KDF latency |
| `auth_kdf_verify_started_total` | Counter | KDF verification operations started |
| `auth_kdf_in_flight` | Gauge | Currently running KDFs |
| `auth_kdf_queue_depth` | Gauge | Queued tasks waiting |
| `auth_kdf_rejected_total` | Counter | Tasks rejected due to capacity/rate policy |
| `auth_verifier_parse_errors_total` | Counter | Malformed/unsupported verifiers |
| `auth_pepper_provider_errors_total` | Counter | Pepper/KMS retrieval errors |
| `auth_session_issue_failures_total` | Counter | Password matched but session issuance failed |
| `auth_rate_limit_decisions_total` | Counter | Allowed/throttled/challenged |
| `auth_login_event_publish_failures_total` | Counter | Event pipeline failed to receive events |
| `auth_login_event_lag_seconds` | Gauge | Age of the oldest unprocessed event |

Metric names must follow system conventions. Avoid creating multiple similar metrics with conflicting definitions.

### 8.1. Counter

Counters fit cumulative event counts: requests, mismatches, throttles, parse errors. On process restarts, counters may reset; metrics backends compute rates over counters per system semantics.

### 8.2. Gauge

Gauges track current state: running KDFs, queue depth, healthy workers, connection pool usage. Never use a gauge in place of cumulative failed login counts.

### 8.3. Histogram

Histograms fit distributions of durations and sizes. For KDFs, buckets should span expected latency and tail latency to catch queueing or regressions.

Do not inspect only the average. A small number of requests with very high p99 can ruin login experience or create DoS conditions even while the average appears healthy.

## 9. Computing Ratios and Querying Metrics

The PromQL examples below use finite labels such as `service`, `region`, and `outcome`.

### 9.1. Mismatches per Minute

```promql
sum by (service, region) (
  rate(auth_password_verifications_total{outcome="mismatch"}[5m])
) * 60
```

This is the average mismatch rate over a 5-minute window. It is not the number of unique accounts or distinct attackers.

### 9.2. Verification Failure Ratio

```promql
sum by (service, region) (
  rate(auth_password_verifications_total{outcome="mismatch"}[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(auth_password_verifications_total{outcome=~"match|mismatch"}[5m])
  ),
  1e-9
)
```

The denominator contains only match and mismatch verification outcomes. Throttled requests, MFA, policy denials, and dependency errors are excluded from this ratio.

### 9.3. Verify Latency p95

```promql
histogram_quantile(
  0.95,
  sum by (le, service, algorithm_family) (
    rate(password_verify_duration_seconds_bucket[5m])
  )
)
```

Histograms can be broken down by algorithm family because the value set is bounded. Never split by account ID or IP.

### 9.4. KDF Concurrency and Queue

```promql
max by (service, region) (auth_kdf_in_flight)

max by (service, region) (auth_kdf_queue_depth)
```

These two metrics show whether a failure spike coincides with saturation. If queues grow, latency climbs, and throttling rises, KDF overload or traffic abuse may be occurring.

### 9.5. Event Pipeline Lag

```promql
max by (service, region) (auth_login_event_lag_seconds)
```

If event lag grows, security dashboards may lag even while the auth service processes requests. Alert on the telemetry pipeline separately to avoid mistaking "no alerts" for "no attacks."

## 10. Failed Login Dashboard

Dashboards should answer operational questions within minutes, rather than displaying every collectible field.

### 10.1. Overview Row

Display:

- Login requests/minute;
- Successful verifications/minute;
- Invalid credentials/minute;
- Verification failure ratio;
- Throttled/challenged requests;
- System errors and verifier parse errors;
- p50/p95/p99 password verify latency;
- KDF in-flight, queue depth, worker availability.

### 10.2. Breakdown Row

Segment by:

- Service/region/environment;
- Auth method;
- Algorithm family;
- Client type;
- Outcome;
- Source/network buckets inside SIEM (not raw metric labels).

### 10.3. Dependency Row

Display:

- Pepper/KMS latency and errors;
- Database lookup latency/errors;
- Session issuer failures;
- Rate-limit backend availability;
- Event publish failures/lag;
- CPU, memory, worker pool, and container restarts.

### 10.4. Time Comparison Row

Compare:

- Last 5 minutes vs. 1 hour ago;
- Same time window yesterday;
- Same day last week;
- Baseline by service/region;
- Before and after deploy;
- Before and after changing KDF cost or library.

A failure surge right after deployment may stem from encoding bugs, password normalization, or client compatibility; do not assume brute force by default.

## 11. Baselines: What Counts as Abnormal?

There is no single failed-login threshold for all systems. Consumer apps, admin portals, and service-to-service logins have different traffic, user behavior, and risk profiles.

### 11.1. Segmented Baselines

Establish separate baselines for:

- Production/staging;
- Web/mobile/service accounts;
- Regions;
- Login endpoints or tenant tiers;
- Auth methods;
- Time of day/business days;
- Sensitive account groups (via security event analytics, not metric labels).

Aggregating all traffic together lets a large service mask spikes on a small admin portal.

### 11.2. Combining Absolute Counts and Ratios

A 90% mismatch ratio across 10 requests may just be one user mistyping repeatedly. A 5% ratio across millions of requests represents huge event volume. Alerts should combine:

- Absolute mismatch rate;
- Failure ratio;
- Distinct principals/sources;
- Rate of increase relative to baseline;
- KDF/CPU/queue signals;
- Sustained duration;
- Login success rate following failure sequences.

### 11.3. Seasonal Baselines

Traffic can jump at shift starts, Mondays, or after announcements. Use seasonal baselines or time-of-day comparisons rather than relying on a single 24-hour average.

### 11.4. Illustrative Initial Thresholds

The thresholds below illustrate how to begin tuning, not universal standards:

| Signal | Illustrative Initial Condition | What to Check |
| --- | --- | --- |
| Mismatch spike | Mismatch rate 3x above baseline for 5 minutes with minimum volume | Whether a deploy/client outage occurred |
| Many accounts from one source | Dozens of distinct principal pseudonyms in a short window | Whether NAT/shared proxy or authorized scanner explains it |
| One account from many sources | Multiple source networks trying the same principal within minutes | Whether distributed credential stuffing is underway |
| Rising verify latency | Clear p95 jump alongside KDF queue/memory pressure | Whether cost changed, noisy neighbor, or DoS is present |
| Dependency errors | Pepper/KMS/database errors exceed baseline | Whether outage or wrong key/version config occurred |

Tune thresholds from real traffic, load tests, and incident history. Never use illustrative numbers as default lockout rules.

## 12. Identifying Attack Types via Failure Patterns

A single metric rarely distinguishes attack types. Analyze patterns across principal, source, time, and outcome.

### 12.1. Single-Account Brute Force

Typical traits:

- One principal receives many mismatches;
- Intervals between attempts are short or regular;
- One or more sources concentrate on the account;
- Many distinct candidate passwords tried, though plaintext is never logged.

Signals: mismatch count per principal pseudonym, source diversity, and rate-limit decisions.

### 12.2. Password Spraying

Attackers try a few common passwords across many accounts to stay under per-account lockout thresholds.

Typical traits:

- One source/device tries many principals;
- Each principal sees only one or a few mismatches;
- Pattern appears within a time window;
- May focus on a specific tenant or domain.

Signals: distinct principal count per source bucket, failure rate, and attempts/account distribution.

### 12.3. Credential Stuffing

Attackers replay username/password pairs leaked from other services:

- Many principals targeted;
- Sources may be distributed via proxies/botnets;
- Some logins may succeed;
- User-agent/device/network attributes may shift;
- Traffic often arrives in batches.

Signals: distinct principals, source/device reuse, success-after-failure, risk score, and anomalous geography. Never store candidate passwords to determine which breach list was used.

### 12.4. Distributed Brute Force

One principal is targeted from many IPs/ASNs/devices. IP-only rate limiting misses the pattern. Correlation by principal pseudonym, source diversity, tenant, and time is needed.

### 12.5. Enumeration

Attackers probe identifiers to discover existing accounts. Observable traits may include:

- Differences in response status/body/size;
- Timing differences;
- Differences in challenges or redirects;
- Differences in rate-limit behavior.

Monitoring should track identifier lookup miss ratios and request volume in restricted telemetry while keeping public responses neutral.

### 12.6. Password Reset Abuse

A spike in login failures may accompany unusual reset requests. Correlate events:

- Login mismatch;
- Reset request;
- Reset token issuance/consumption;
- Password changed;
- New device/session.

Do not fold reset failures into password mismatches; keep separate metrics and correlate via event ID/pseudonymous principal.

## 13. Time-Windowed Event Analysis

To spot patterns, aggregate events over windows. Illustrative SQL assuming an event store with pseudonymized `principal_ref` and `source_network`:

```sql
SELECT
    source_network,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT principal_ref) AS distinct_principals,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM auth_security_events
WHERE event_time >= NOW() - INTERVAL '5 minutes'
  AND outcome = 'invalid_credentials'
GROUP BY source_network
HAVING COUNT(*) >= 30
   AND COUNT(DISTINCT principal_ref) >= 10;
```

This query illustrates one form of spraying signal. Tune it for your database, volume, privacy policy, NAT behavior, and traffic baseline. Avoid indexing or building dashboards on raw account identifiers unless strictly needed.

### 13.1. One Account from Many Sources

```sql
SELECT
    principal_ref,
    COUNT(*) AS failed_attempts,
    COUNT(DISTINCT source_network) AS distinct_sources
FROM auth_security_events
WHERE event_time >= NOW() - INTERVAL '10 minutes'
  AND outcome = 'invalid_credentials'
GROUP BY principal_ref
HAVING COUNT(*) >= 15
   AND COUNT(DISTINCT source_network) >= 5;
```

This is a distribution signal, not automatic proof of account compromise. Combine with device, success, MFA, and known network behavior.

### 13.2. Success After Multiple Failures

A successful login right after a series of mismatches could be a user remembering their password, or an attacker guessing correctly. Correlate:

- Principal reference;
- Time gap between failures and success;
- Source/device changes;
- MFA outcome;
- Session risk;
- Sensitive post-login actions.

Do not conclude compromise from a single success alone. Emit a risk event or enforce step-up policies per threat model.

## 14. Alerting: From Signal to Action

A good alert should include:

- Clear condition and window;
- Severity;
- Affected service/region/environment;
- Links to dashboards and runbooks;
- Aggregated data with no credentials;
- Owning team/recipient;
- Guidance on verifying false positives.

### 14.1. Alert Categories

| Alert | Suggested Severity | Meaning |
| --- | --- | --- |
| Invalid credential spike | Warning | Mismatches elevated above baseline |
| Password spraying suspected | High | One source/bucket trying many principals |
| Distributed attack suspected | High | One principal targeted from many sources |
| Successful login after suspicious failures | High | Review risk of guessed credentials |
| KDF saturation | Warning/Critical | KDF queue, RAM, or latency exceeds SLO |
| Verifier parse errors | High | Possible corruption, incompatible migration, or input manipulation |
| Pepper/KMS outage | Critical | Unable to fully verify peppered credentials |
| Auth event pipeline lag/loss | Warning/High | Security telemetry unreliable or delayed |
| Login success collapse after deploy | High | Possible auth/KDF/encoding regression |

### 14.2. Multi-Window Alerts

To avoid alerting on brief spikes, use multi-window conditions:

- A short window detects sudden spikes;
- A longer window confirms sustained trends;
- A minimum volume floor avoids alerts on just a few requests;
- Per-service/region baselines avoid applying one threshold universally.

Example: failure ratio exceeds baseline over a 5-minute window while mismatch rate remains elevated over a 30-minute window. This is a design pattern; choose windows and thresholds based on real SLOs and traffic.

### 14.3. Alert Fatigue

If every user mistyping a password paged someone, operations would ignore alerts. Use:

- Aggregated metrics for dashboards;
- Warning for unverified anomalies;
- High/Critical for risky patterns or availability impact;
- Incident grouping/deduplication;
- Time-bounded suppression for known maintenance;
- Post-incident reviews of false positives and false negatives.

Never suppress alerts indefinitely merely because "wrong logins are normal."

## 15. Avoiding Turning Monitoring into a DoS Tool

A flawed response is permanently locking accounts after a few mismatches. Attackers can deliberately send wrong passwords to lock out victims' accounts.

### 15.1. Risk-Based Responses

You can combine:

- Rate limits by source and account bucket;
- Progressive delays;
- CAPTCHA/challenges when appropriate bot signals appear;
- MFA/step-up for risky actions;
- High-confidence source blocking;
- Temporary request throttling by tenant/service capacity;
- Alerts for analyst investigation.

Do not rely solely on IP, as NAT/proxies/VPNs group many legitimate users. Never lock accounts just because an attacker generated many mismatches.

### 15.2. Do Not Reveal Internal State to Clients

Keep public responses minimal. Never return:

- "Account locked due to 17 wrong attempts";
- "Username exists but password is wrong";
- "Verifier uses bcrypt cost 10";
- "Pepper key K3 unreachable";
- "Account has an active reset token."

These details belong strictly in controlled internal telemetry.

## 16. Monitoring KDF and Verification Resources

Password KDFs are intentionally expensive to slow offline guessing. Consequently, failed logins can impose heavy CPU/RAM load even when an attacker never succeeds.

### 16.1. Metrics to Track

- Verify duration by algorithm family;
- p50/p95/p99;
- KDF in-flight concurrency;
- Worker pool utilization;
- Queue depth and wait time;
- CPU utilization/throttling;
- Process/container RSS and peak memory;
- OOMs/restarts;
- KDF timeouts/errors;
- Rehash operations separately;
- Pepper/KMS latency and errors.

### 16.2. Distinguishing Attacks from Regressions

| Observation | Likelihood | What to Verify |
| --- | --- | --- |
| Mismatches rise, latency stable, queue low | Guessing / normal traffic | Principal/source patterns and baseline |
| Mismatches rise, queue/RAM/CPU rise | KDF DoS or overload | Source distribution, request rate, cost profile |
| Success drops sharply right after deploy | Auth regression | Version, encoding, KDF adapter, client compatibility |
| Verifier parse errors rise | Corrupt data/migration or input manipulation | Deployments, DB changes, malformed record rate |
| KMS errors rise alongside login failures | Dependency outage | KMS health, IAM policies, key version, network |
| Latency rises while attempts stay flat | Infrastructure contention or cost change | CPU throttling, noisy neighbor, KDF config |

### 16.3. Do Not Automatically Lower KDF Cost Under Load

Never automatically reduce Argon2id memory/time cost, scrypt cost, or bcrypt cost just to cut latency during an attack. That weakens password storage and creates a downgrade path. Instead:

- Rate-limit before the KDF;
- Cap KDF concurrency;
- Apply budgeted backpressure/queues;
- Validate verifier parameters before allocation;
- Isolate KDF worker pools from general request workers;
- Scale capacity or shed traffic per policy;
- Preserve approved security profiles.

### 16.4. Tracking Algorithms in Stored Data

Count verifiers by algorithm family/version/cost bucket to track migrations. Do not attach individual users to metrics. If legacy bcrypt/PBKDF2 records remain numerous, dashboards help track post-login rehash velocity and plan decommissioning.

## 17. Distinguishing User Errors from System Errors

Dashboards must place failed logins alongside dependency health:

| Signal | Is It a Password Mismatch? | Action |
| --- | --- | --- |
| Wrong password against valid verifier | Yes | Count mismatch, apply risk policy |
| Non-existent account, dummy verify returns mismatch | Publicly grouped as `invalid_credentials` | Use restricted internal events for enumeration analysis |
| Malformed verifier | No | Alert on data integrity/security |
| KDF library exception | No | Track runtime errors, fail closed |
| Pepper/KMS unavailable | No | Alert on dependency, never drop pepper |
| Database timeout | No | Alert on DB/service availability |
| Rate limit blocks before verify | No | Count `throttled` |
| Account disabled after correct password | No | Policy denied |
| Wrong MFA after correct password | No | MFA failure |
| Session store fails after successful verify | No | Session issuance failure |

If all of these were counted as failed passwords, dashboards could scream "brute force" when a KMS outage is actually breaking every login.

## 18. Distributed Measurement and Telemetry Reliability

Auth services usually run across multiple instances, regions, and workers. Metrics and events need clear semantics to avoid undercounting or double-counting.

### 18.1. Aggregating Counters Across Instances

Each instance maintains its own counters; the metrics backend aggregates rate/sum across series sharing labels. Never sum raw counter values across restarts without handling resets per backend semantics.

### 18.2. Event Delivery

If events flow through a queue:

- Events carry a unique `event_id`;
- Consumers deduplicate by idempotency key;
- Retries use backoff;
- Dead-letter queues are monitored;
- Event lag has a metric;
- Broker failures never cause the login service to fail open;
- A policy covers durable auditing when security events fail to send.

### 18.3. Sampling

Do not randomly sample security failure events if accurate counting and detecting rare attacks are goals. If volume is overwhelming:

- Use aggregated counters at the source;
- Retain all high-severity/security anomaly events;
- Apply sampling only to auxiliary telemetry with explicit weights/estimates;
- Record sampling rates and timestamps;
- Never treat sampled logs as exact absolute counts.

### 18.4. Event Loss

Monitor:

- Publish failures;
- Queue lag;
- Consumer errors;
- Dropped events;
- Backpressure;
- Dead-letter counts;
- Gaps between auth counters and security event counts.

If metrics show 10,000 mismatches while the SIEM receives only 1,000 events, determine whether the pipeline is intentionally sampling or dropping data.

### 18.5. Timestamps and Clock Skew

Use UTC for timestamps and synchronize clocks across services. Use monotonic clocks for durations. When correlating multi-region patterns, clock skew can reorder events; store an ingestion timestamp when comparing against event timestamps.

## 19. Privacy and Access Control for Telemetry

Login events can reveal user behavior, account existence, and source networks. Monitoring data must be governed by policy.

### 19.1. Data Minimization Principles

- Collect only fields needed for detection/operations;
- Pseudonymize principal references;
- Bucket or truncate source networks when sufficient for the purpose;
- Never log passwords/verifiers/tokens;
- Restrict raw IPs and identifiers;
- Enforce purpose-bound retention;
- Encrypt logs/events at rest and in transit;
- Audit access and exports;
- Separate permissions for aggregate dashboards from detailed security event queries.

### 19.2. Access Permissions

| Role | Appropriate Access |
| --- | --- |
| On-call SRE | Aggregate dashboards, service health, alerts |
| Security analyst | Pseudonymized security events, incident-scoped queries |
| Identity operations | Detailed account events as required by duty |
| Developer | Service metrics/logs needed for debugging, redacted |
| Auditor | Evidence/audits within approved scope and timeframe |

Do not grant everyone read access to all authentication events merely because logs reside in the same observability platform.

## 20. SLOs and Login Quality Indicators

Do not set an SLO requiring "low wrong-password rate." Users mistyping passwords is valid behavior driven by factors outside the system. Set SLOs for the system's ability to process requests accurately and promptly:

- Login endpoint availability;
- Password verification latency;
- System error rate (KMS/DB/KDF);
- Event pipeline delivery rate;
- Anomaly detection time;
- Alert handling time;
- Synthetic test account login success rate.

### 20.1. Separating Success Rate from Failure Ratio

Login success rate fluctuates with bot traffic. Monitor concurrently:

- User-facing login availability;
- Credential verification failure ratio;
- System error ratio;
- Throttled ratio;
- MFA completion ratio.

Do not use success rate alone as an SLO because attack traffic can pull it down even while legitimate users are served normally.

### 20.2. Synthetic Monitoring

Use dedicated synthetic accounts in appropriate environments:

- One scheduled valid login;
- One intentional wrong login to verify mismatch events;
- Confirm no session is issued on wrong password;
- Confirm the event pipeline receives the outcome;
- Never use privileged production accounts or real user passwords;
- Prevent synthetic failures from triggering false attack alerts; tag synthetic traffic using a finite label or explicit event category.

## 21. Runbook for Handling a Failed Login Spike

When an invalid credential spike or suspicious login pattern alerts:

1. Confirm the alert has fresh data and the telemetry pipeline is not lagging/dropping;
2. Inspect login request rate, mismatch rate, and failure ratio;
3. Compare against baselines by service, region, client type, and time of day;
4. Check deployments/configs/KDF cost changes near onset time;
5. Separate mismatches from verifier parse, KMS, DB, and session errors;
6. Inspect principal/source patterns in the authorized security event store;
7. Identify brute force, spraying, stuffing, or legitimate behavior;
8. Check login successes following failure sequences and MFA outcomes;
9. Apply rate limits/challenges/network controls based on risk; avoid mass account lockouts solely from failure counts;
10. If credential compromise is suspected, coordinate with incident response to revoke sessions/reset credentials per impact;
11. Document timeline, scope, actions, and evidence;
12. Post-incident, refine baselines, detection rules, and runbooks.

### 21.1. Quick Diagnostic Questions

| Question | If "Yes" |
| --- | --- |
| Mismatches rising while KDF latency/queues normal? | Inspect source/principal patterns to identify guessing |
| Mismatches and KDF saturation rising together? | Check KDF DoS/traffic surge and capacity |
| System errors rising faster than mismatches? | Check KMS/DB/library/deployments |
| Success drops right after release? | Check client/encoding/verifier compatibility regressions |
| One source targeting many principals? | Investigate password spraying |
| One principal targeted from many sources? | Investigate distributed brute force |
| Success after failure chain from new source/device? | Assess credential compromise and step-up |
| Event pipeline lagging/dropping? | Fix telemetry integrity before concluding there is no attack |

## 22. Testing the Monitoring System

Monitoring needs testing too. If events are missing or metrics misclassify, alerts can fail silently even while dashboards appear populated.

### 22.1. Unit Tests for Classifiers

```python
def classify_login_result(result):
    if result == "MATCH":
        return "success"
    if result == "MISMATCH":
        return "invalid_credentials"
    if result == "THROTTLED":
        return "throttled"
    if result == "INVALID_VERIFIER":
        return "invalid_verifier"
    if result in {"KMS_UNAVAILABLE", "DB_UNAVAILABLE"}:
        return "dependency_unavailable"
    return "system_error"


def test_password_mismatch_is_not_system_error():
    assert classify_login_result("MISMATCH") == "invalid_credentials"


def test_kms_failure_is_not_password_mismatch():
    assert classify_login_result("KMS_UNAVAILABLE") == "dependency_unavailable"


def test_throttled_request_is_not_counted_as_verify_failure():
    assert classify_login_result("THROTTLED") == "throttled"
```

Illustrative mapping example; real adapters must classify specific exceptions and ensure mismatches are never caught into the error group.

### 22.2. Integration Tests for Events

Create a test account fixture and execute:

1. Log in with wrong password;
2. Verify auth service rejects;
3. Verify `invalid_credentials` counter increments exactly once;
4. Verify security event has `event_id` and correct outcome;
5. Verify no session/token is issued;
6. Verify event contains no candidate password/verifier;
7. Verify KDF duration is recorded if KDF actually ran;
8. Verify event publish failure is reported if broker errors are simulated.

### 22.3. Non-Double-Counting Tests

- Send a request through gateway and auth service;
- Trigger internal retries;
- Redeliver the same event via broker;
- Verify request counters, verify counters, and logical outcome counters follow documented semantics;
- Confirm consumers deduplicate events where required.

### 22.4. Cardinality Tests

Generate many synthetic account IDs, IPs, request IDs, and user-agents:

- Metric series count does not grow with account/request counts;
- Labels contain only bounded enums/groups;
- Detailed identifiers appear only in pseudonymized security events;
- No secrets appear in labels, exemplars, or trace attributes.

### 22.5. Alert Tests

Use synthetic event streams to confirm:

- A normal mismatch does not page on-call;
- A spike with sufficient volume and duration fires a warning;
- Many principals from one source trigger a spraying alert;
- One principal from many sources triggers a distributed attack alert;
- KMS outage fires a separate dependency alert;
- Event pipeline lag fires a telemetry alert;
- Recovery conditions close alerts once signals return to baseline.

## 23. Operational Scenario Matrix

| Scenario | Expected Metric/Event | Response |
| --- | --- | --- |
| User mistypes password once | Slight `invalid_credentials` bump | No paging needed |
| Old client sends wrong password en masse post-deploy | Mismatch spike by client/version bucket | Investigate compatibility/release |
| Password spraying | One source bucket, many `principal_ref` | Security alert, rate limit/challenge |
| Distributed brute force | One `principal_ref`, many source buckets | Per-principal risk response |
| Credential stuffing | Many principals, distributed sources, some successes | Investigate successes/MFA/sessions |
| Account enumeration | Lookup miss/mismatch pattern, uniform responses | Reduce side channels and rate-limit |
| KDF cost raised after config change | Verify latency/RAM rises | Check benchmarks/capacity |
| KDF queue saturation | Queue/in-flight/throttles rise | Backpressure/capacity, never lower cost |
| Malformed verifier | `invalid_verifier` rises | Inspect DB/migration/restore |
| Pepper KMS outage | `dependency_unavailable` rises | Dependency incident |
| DB outage | Lookup errors rise | Database incident |
| Session store outage | Session issuance failures rise | Session infrastructure incident |
| Event broker lag | Event lag/publish failures rise | Telemetry pipeline incident |
| Duplicate delivery | Repeated event IDs | Consumer deduplicates |
| Raw identifier appears in metrics | Abnormal cardinality growth | Fix instrumentation and review access |
| Synthetic test wrong password | Event carries synthetic classification | Do not fire false attack alerts |

## 24. Common Monitoring Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting all 401s as wrong passwords | Inaccurate mismatch counts, missed system errors | Instrument outcomes at the auth service |
| Counting `throttled` as failed verify | Inflated failure ratio | Separate metric for `throttled` |
| Using total requests as verify failure denominator | Meaningless ratio | Denominator includes only completed verifications |
| Labeling by username/IP/request ID | Cardinality explosion, data leaks | Finite labels, separate event store |
| Logging passwords or verifiers | Creates an offline guessing target | Redact at the source |
| Measuring only average latency | Misses tail latency | Histograms p50/p95/p99 |
| Rate-limiting solely by IP | Misses distributed attacks | Correlate principal/source/device |
| Locking accounts after a few wrong tries | Attackers can DoS victims | Risk-based throttling/challenges |
| Alerting on every mismatch | Alert fatigue | Baselines, aggregation, severities |
| Lowering KDF cost under load | Weakens password storage | Rate limits, concurrency, capacity |
| Treating KMS timeout as wrong password | Masks dependency outages | Outcome `dependency_unavailable` |
| Scanning dashboards without checking event delivery | Telemetry silently lost | Monitor publish failures/lag |
| Arbitrary sampling of security events | Misses rare attacks | Aggregate counters, keep anomaly events |
| Unsynchronized timestamps | Broken cross-region correlation | UTC, clock sync, ingestion time |
| No post-deploy monitoring | Missed login regressions | Deploy annotations and release correlation |

## 25. Practice Scenarios with Solutions

### Exercise 1 — Sudden HTTP 401 Spike

**Prompt:** Dashboard shows 401s jumped 5x. Can you conclude brute force?

**Solution:** Not yet. Classify outcomes at the auth service; inspect mismatches, missing tokens, account policies, throttling, and dependency errors. Compare with deployments/client versions and baselines.

### Exercise 2 — Failure Ratio Rises with Low Request Volume

**Prompt:** Failure ratio jumped from 20% to 90% with only 10 attempts in 5 minutes. Should this page Critical?

**Solution:** Usually insufficient. Combine absolute volume, duration, distinct principals/sources, and risk. Thresholds must be calibrated per service.

### Exercise 3 — One Source Probes Many Accounts

**Prompt:** One source network tries 50 distinct principals once each. Which pattern is this?

**Solution:** Likely password spraying or enumeration. Correlate source bucket, principal diversity, response/timing, and rate limits; do not immediately lock each account.

### Exercise 4 — One Account Probed from Many IPs

**Prompt:** Account A receives 30 mismatches from 12 source networks. IP rate limits miss it. What metric is needed?

**Solution:** Distinct source count per principal pseudonym and mismatch rate over a window. Use security event analytics, not an account ID metric label.

### Exercise 5 — KMS Outage Breaks Logins

**Prompt:** All peppered logins fail, and dashboards report `invalid_credentials`. What is wrong?

**Solution:** Misclassification. KMS unavailable must emit `dependency_unavailable`, never be counted as mismatch. Create a separate availability alert.

### Exercise 6 — KDF Queue Grows

**Prompt:** Mismatch rate rises alongside CPU/RAM and queues. Should Argon2id memory cost be lowered immediately?

**Solution:** No. Rate-limit before the KDF, cap concurrency, apply backpressure, and scale capacity per policy. Cost changes require security review and benchmarking.

### Exercise 7 — Logs Contain Candidate Passwords

**Prompt:** A developer logged request bodies to debug login failures. What should be done?

**Solution:** Stop logging bodies, purge/restrict copies per incident/privacy policy, rotate credentials if real secrets could be exposed, and add redaction tests.

### Exercise 8 — Metric Cardinality Surges

**Prompt:** After a release, series count grows with the number of usernames. What is the cause?

**Solution:** Username was used as a label. Replace with bounded enums/labels; move principal correlation into access-controlled pseudonymized security events.

### Exercise 9 — No Attack Visible in SIEM

**Prompt:** Metrics report 20,000 mismatches while the SIEM shows only 500 events. Conclude there is no attack?

**Solution:** No. Check sampling, event publish failures, queue lag, consumer drops, and deduplication. Telemetry integrity is unverified.

### Exercise 10 — Success After Multiple Failures

**Prompt:** An account shows 25 mismatches followed by success from a new device. Automatically conclude compromise?

**Solution:** No. This is a strong risk signal requiring correlation with MFA, source/device, session, and post-login actions. Require step-up or analyst review per policy.

### Exercise 11 — Synthetic Tests Trigger Alerts

**Prompt:** A synthetic monitor intentionally logs in wrong every minute, constantly firing spraying alerts. How to fix?

**Solution:** Tag synthetic traffic with a finite classification/label, exclude it from production user detection while still verifying the event pipeline. Never use a per-username metric label.

### Exercise 12 — Client Retries Double-Count

**Prompt:** Clients retry the same request after timeouts; `invalid_credentials` increments twice. What needs clarifying?

**Solution:** Separate HTTP request counts from logical authentication decisions. Use request/event IDs and deduplication for outcome events; document semantics for every counter.

### Exercise 13 — New Deploy Drops Success Rate

**Prompt:** Mismatches jump right after upgrading the KDF library. Investigate attack or regression first?

**Solution:** Check release annotations, verifier compatibility, encoding, input length, exception behavior, and KDF config. Correlate source/principal patterns before classifying as an attack.

### Exercise 14 — Account Lockouts Surge

**Prompt:** Many accounts are locked after a wave of failed logins from the same source. What is the risk?

**Solution:** Attackers may be abusing lockouts for DoS. Adjust policy to risk-based controls, avoid permanent lockouts from external input, and investigate source patterns.

### Exercise 15 — Skewed Event Timestamps

**Prompt:** Events from two regions arrive out of order, breaking correlation. How to handle?

**Solution:** Sync clocks, use UTC, retain ingestion timestamps alongside monotonic durations. Allow correlation windows with tolerance suited to clock skew.

## 26. Checklist for Measuring Failed Logins

- [ ] Defined login attempts and counting points at edge/auth/verifier.
- [ ] Defined separate outcomes for `success`, `invalid_credentials`, `throttled`, policy denied, MFA failure, invalid verifier, and dependency error.
- [ ] Failure ratio has clear numerator/denominator; excludes throttled requests and system errors from mismatch.
- [ ] Included counters, histograms, and gauges for requests, verify duration, KDF concurrency, and queues.
- [ ] Metric labels are low-cardinality; exclude username, IP, request ID, token, or verifier.
- [ ] Security events carry event ID, UTC timestamp, outcome, service, and pseudonymized principal reference.
- [ ] Never log candidate passwords, password verifiers, sensitive salts/digests, peppers, tokens, or request bodies.
- [ ] Dashboards show volume, ratios, p95/p99, throttling, system errors, and dependency health.
- [ ] Baselines are segmented by service, region, auth method, and client type.
- [ ] Alerts combine absolute counts, ratios, distinct principals/sources, and sustained duration.
- [ ] Detections cover brute force, spraying, stuffing, distributed attempts, and success-after-failure.
- [ ] Account enumeration is monitored without leaking account existence in responses.
- [ ] Rate limits/challenges cannot be abused into account-lockout DoS.
- [ ] KDF latency, memory, CPU, queues, worker pools, and KMS are monitored.
- [ ] KDF cost is never lowered automatically under load or attack.
- [ ] Event pipeline monitors publish failures, lag, drops, dead-letters, and duplicates.
- [ ] Sampling is deliberate; critical anomaly/security events are never dropped.
- [ ] SLOs cover login availability, latency, system errors, and event delivery.
- [ ] Synthetic valid/invalid logins are isolated from attack detection while still verifying telemetry.
- [ ] Runbooks, owners, severities, and false-positive verification steps exist.
- [ ] Unit/integration tests cover classifiers, events, counters, cardinality, dedupe, and alerts.
- [ ] Retention, encryption, access controls, and auditing are defined for telemetry.
- [ ] Dashboards show deploy and KDF migration annotations to correlate changes with failure spikes.

**Completion Criteria:** You can measure failed logins accurately without confusing password mismatches with rate limits or dependency outages; track ratios, trends, latency, and KDF resources; detect brute force, password spraying, and credential stuffing from appropriate patterns; and protect identity and credential data in metrics/logs. Alerts must lead to clear operational actions, backed by runbooks and tested so they neither create lockout DoS nor miss telemetry failures.

### References

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): error messages, account enumeration, and login controls.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data not to log and audit protection.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): detecting and mitigating credential stuffing.
- [OWASP Automated Threats to Web Applications](https://owasp.org/www-project-automated-threats-to-web-applications/): classifying automated behaviors and abuse.
- [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication requirements and authenticator management.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metrics, counters, gauges, histograms, and PromQL.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): metrics, logs, traces, and instrumentation.
- [Google SRE Workbook](https://sre.google/workbook/alerting-on-slos/): designing SLO-based alerts and reducing alert fatigue.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, peppers, and work factors.
