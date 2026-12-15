# Password Verification Metrics: Accurately Measuring KDF Performance, Auth Outcomes, and Security Signals

> **Chapter:** Logging and Telemetry
>
> **Module:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — mastering safe password storage and verification against offline guessing; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning computation costs, upgrading hashes, and securing login flows.
>
> **Objective:** Design a **metrics system for password verification** with clear definitions and denominators; accurately measure KDF executions, matches/mismatches, record/hash/backend errors, latency, RAM/CPU, and concurrency; track rate limiting, MFA, and login rates without conflating stages; use Prometheus/OpenTelemetry with low-cardinality labels without recording sensitive data; and set up alerting and instrumentation testing in multi-instance environments.

## 1. What Are "Verification Metrics"?

When a user logs in, the backend typically receives a candidate password, looks up the password credential, and calls the appropriate password-hashing algorithm to **verify the password**:

~~~text
Candidate password -> input profile handling -> matching verifier
                                              |
Stored credential: scheme/salt/cost/digest
                                              |
                                         match / mismatch / error
~~~

**Verification metrics** are aggregate measurements used to answer:

- How many times per minute does the server invoke **Argon2id/bcrypt/scrypt/PBKDF2 verify**?
- How many invocations match, mismatch, or fail to verify due to corrupted hashes or dependency errors?
- How long does each verification take; are **p95/p99** exceeding budget?
- How many KDF tasks are running concurrently, queued, or rejected due to CPU/RAM limits?
- Do error spikes coincide with **library deployments**, cost increases, region failovers, or Redis/KMS outages?
- Is a rise in login failures driven by **user typos**, brute-force, incomplete MFA, or auth-system errors?
- Are legacy bcrypt/PBKDF2 hashes being upgraded when verified during successful logins?

**Metrics must aid operations without becoming a leak channel for passwords or account data.** Passwords, digests, salts, peppers, reset tokens, and session cookies must never appear in telemetry labels or payloads.

### Distinguishing Metrics, Logs, and Traces

| Signal | Examples | Purpose |
| --- | --- | --- |
| **Metric** | `auth_password_verify_total` by scheme/result; `verify_duration_seconds` histogram. | Trends, alerts, SLOs, load and performance comparisons. |
| **Security event log** | Failed login flows, committed resets/password changes, protected correlation IDs. | Controlled investigations governed by permissions and retention. |
| **Trace** | Spans for credential lookup, KDF wait, verifier execution, MFA check, session creation. | Pinpointing latency and errors across services. |

Metrics generally have low cardinality and leave no per-user trail. Logs and traces can carry private metadata and therefore require independent ACLs, retention, and sanitization. **Never copy password-bearing request bodies into any signal for diagnostic convenience.**

## 2. Defining Measurement Points in the Login Flow

Not every HTTP login request reaches the KDF. A request may be rejected by throttling before reading credentials, while another may verify the password successfully yet **not complete MFA**.

~~~mermaid
flowchart TD
    A["POST /login over TLS"] --> B["Input bounds, policy, and rate limit"]
    B -->|"Throttled"| T["Count throttled requests"]
    B -->|"Admitted"| C["Load credential, account state"]
    C --> D["Select verifier and profile stored in DB"]
    D --> E["Wait for KDF CPU/RAM slot"]
    E -->|"Overloaded"| O["Count KDF capacity reject"]
    E -->|"Slot granted"| F["Verify password with stored salt/cost"]
    F -->|"Mismatch"| M["Count verify mismatch"]
    F -->|"Format/provider error"| X["Count verify error, issue no session"]
    F -->|"Match"| V["Count verify match"]
    V --> G["Check account state, revision, and MFA"]
    G -->|"Insufficient assurance"| H["Count step-up required"]
    G -->|"Eligible"| I["Issue appropriate session"]
    I --> J["Count session issued"]
~~~

**Two distinct metrics:**

1. **Password verify match:** the candidate password matched the credential hash during verification. This does not prove the account is allowed to sign in, MFA passed, a session was issued, or the hash was not just revoked in a race condition.
2. **Authentication success:** the authentication flow satisfied account policies and MFA/session requirements and finished issuing a session. Never divide matches by verify calls and label that the login success rate.

A verify match can still be blocked by **mandatory MFA, a locked account, a changed credential revision, or a session-store outage**. If dashboards label all matches "successful logins," operations can overlook severe incidents.

## 3. Defining a Metrics Suite with Clear Measurement Contracts

Every metric requires a name, type, unit, **increment point**, allowed labels, rules against double counting, and an owner.

| Illustrative Metric | Type | Emission Point | Low-Cardinality Labels |
| --- | --- | --- | --- |
| **`auth_password_verify_total`** | Counter | Exactly once when verification finishes or throws. | `scheme`, `result` |
| **`auth_password_verify_duration_seconds`** | Histogram | Wrapper duration measured with a monotonic clock. | `scheme` |
| **`auth_password_kdf_wait_seconds`** | Histogram | Semaphore/worker-pool wait time prior to verify. | `scheme` |
| **`auth_password_kdf_inflight`** | Gauge | Incremented upon entering verify; decremented even on exception. | `scheme` or unlabeled |
| **`auth_password_kdf_rejected_total`** | Counter | Denied a KDF slot due to overload/queue timeout. | `reason` |
| **`auth_login_request_total`** | Counter | Once per request upon completing request handling. | `outcome` |
| **`auth_login_flow_terminal_total`** | Counter | Once for **each logical flow** reaching a terminal state. | `result` |
| **`auth_session_issued_total`** | Counter | After a session/token is durably issued per policy. | normalized `assurance_level` if needed |
| **`auth_rate_limit_decision_total`** | Counter | After an allow/throttle/degraded decision. | `decision`, `control` |
| **`auth_mfa_stepup_total`** | Counter | When step-up is requested, confirmed, or denied. | `stage`, `outcome` |
| **`auth_password_rehash_total`** | Counter | Attempt/commit/conflict/failed for hash upgrades. | `source_scheme`, `result` |
| **`auth_password_verifier_dependency_error_total`** | Counter | Library, KMS/pepper, or storage errors by type. | `component`, `reason` |
| **`auth_password_credential_parse_error_total`** | Counter | Hash/metadata record cannot be safely parsed. | `scheme_family` |
| **`auth_password_policy_version_info`** | Gauge/info | Reflects deployed policy via fixed/allowlisted values. | bounded `version` |

Names are **illustrative teaching suggestions**, not mandatory standards. Pick one consistent convention—for instance, Prometheus recommends **seconds** and the **`_total`** suffix for counters—and avoid creating duplicate aliases with overlapping meanings.

**Not every metric needs to be built on day one.** Start with verify outcomes, duration, concurrency, throttling, session issuance, MFA, and dependency errors, then expand as needed.

### Counting Invariants

- A verify call finishes → increment **`verify_total` exactly once**, whether match, mismatch, or exception.
- A request is rate-limited before KDF → increment **`login_request_total`/`rate_limit`**, and **do not** increment `verify_total` or KDF histograms if the KDF never ran.
- A retried request → can trigger **two verify invocations**; those are two real executions, not two independent users.
- A multi-request MFA login → counts as one **terminal flow** only when backed by an explicit flow-state/idempotency model.
- A rehash computed in memory whose DB transaction rolls back → increments attempt/failed, **never committed**.
- The `inflight` gauge must return to 0 on an instance once all KDF operations end; forgetting to decrement on error produces false signals.

## 4. Label Design: Useful Signals Without Leaking Data

Prometheus/OTel use labels to slice measurements. Each unique label combination creates a time series. **Cardinality must never grow per user, per request, or per password.**

### Commonly Safe Labels

| Label | Allowlisted Examples | Analytical Value |
| --- | --- | --- |
| **`scheme`** | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2`, `unsupported` | Compare performance and errors by algorithm. |
| **`result`** | `match`, `mismatch`, `hash_invalid`, `provider_error`, `internal_error` | Categorize verification outcomes. |
| **`operation`** | `verify`, `hash_new`, `rehash` | Separate KDF operations. |
| **`flow`** | `login`, `password_change`, `reset` | Source of workload if classified reliably. |
| **`dependency`** | `db`, `rate_limiter`, `kms`, `session_store` | Pinpoint infrastructure failure layers. |
| **`policy_version`** | `argon2id-v3`, `legacy-bcrypt` | Use only a finite reviewed set, never client-supplied versions. |
| **`mode`** | `normal`, `degraded` | Monitor degraded limiter/failover states. |

**Never use as labels:** `username`, `email`, `user_id`, high-cardinality `tenant_id`, full IP, `session_id`, `reset_token`, `access_token`, `request_id`, raw exception text, normalized passwords, full encoded hashes, or peppers. Putting a random string into a label creates a new series on every request, driving up costs and leaking data.

**Do not copy arbitrary `m/t/p` values into labels when legacy databases or untrusted inputs can produce unbounded combinations.** To compare costs, group them into a few **approved profiles** (`current`, `known_legacy`, `other`), and handle detailed figures via controlled inventories/assessments. Never allow clients to select `scheme`, `cost`, or `error reason` labels.

### Mind Account-Enumeration Risks

On public endpoints, **different responses or latencies for existing vs. nonexistent accounts** help attackers enumerate usernames. Telemetry should be readable only on the backend by authorized staff; never return `"user_missing"`, `"bcrypt cost=10"`, or `"MFA enabled"` in API responses.

Internally, nonexistent-account events can be recorded for anti-abuse when truly needed, while avoiding per-user metric labels and overly small cohorts. Never use metric naming as an excuse to expose account state to browsers.

## 5. Classifying Verification Outcomes Before Computing Ratios

**A mismatch is not a system error.** It can reflect a user typo, a password-guessing bot, or a test call. **`provider_error`** and **`hash_invalid`** usually indicate issues requiring separate investigation.

| Outcome | Definition | Operational Handling |
| --- | --- | --- |
| **`match`** | Verifier API confirmed candidate matches stored hash. | Proceed to account state, MFA, session/revision guards; not yet login success. |
| **`mismatch`** | Library verified and found the password did not match. | Monitor brute force, credential stuffing, user errors; apply rate limits. |
| **`hash_invalid`** | Encoded hash/metadata is malformed or unsupported. | Fail closed, alert on data integrity, inspect migration/libraries. |
| **`provider_error`** | KDF backend, native binding, KMS/pepper, or dependency failed to respond. | Fail closed, investigate infrastructure outage; never fall back to fast SHA-256. |
| **`internal_error`** | Unexpected application bug inside verify wrapper. | Alert by severity; return an appropriate generic response. |
| **`not_invoked`** | KDF skipped due to throttling, invalid request, or blocked account flow. | Count in request/rate-limit metrics, **never** in `verify_total`. |

When library APIs throw exceptions, **map exceptions according to the specific library and version contract**. For example, `argon2-cffi` distinguishes wrong-password exceptions from invalid-hash exceptions; never catch every exception and report `"invalid credentials."` Doing so hides outages and can wrongly lock out users.

**Corrupted hashes must never "fall back" to plaintext comparison, guessing bcrypt/PBKDF2, or dropping the pepper.** If valid verification material is missing, reject safely and offer an appropriate recovery path.

### Different Denominators

- **KDF verify error rate** = `(hash_invalid + provider_error + internal_error)` / **verify invocations**.
- **Password mismatch share** = `mismatch` / **verify invocations**; an increase alone does not prove an attack since user behavior shifts.
- **Rate-limit rate** = `requests throttled` / **requests reaching the rate-limit decision point**.
- **Login flow success rate** = `terminal flows with session issued` / **determined terminal flows**.
- **End-to-end request availability** = `requests meeting SLO` / `total requests` as measured at gateway and policy.

Never divide **`session_issued`** by **`verify_total`** and call it "success rate" when users go through multi-step MFA, retries, or passwordless sessions. They do not measure the same unit.

## 6. Verification Duration Histograms: Separating KDF, Queue, and Full Flow

Login latency has at least three layers:

~~~text
total_login_latency
  = request/network overhead
  + limiter / credential lookup
  + KDF queue wait
  + KDF verify execution
  + MFA / session issuance / other work
~~~

Because parts may run concurrently or asynchronously, this sum is an **explanatory model**, not always strictly additive span-by-span in every implementation. For diagnostics, measure each point of interest **separately**.

### Where to Measure

1. Use a **monotonic clock** around the verifier call to avoid jumps from system-clock adjustments.
2. Measure **KDF semaphore/worker-pool wait time** separately from execution time; lumping both into one histogram hides whether slowness comes from the algorithm or queueing.
3. Measure **HTTP/login end-to-end** separately, covering database, MFA, and session creation.
4. Measure **KDF `rehash`/`hash_new`** separately from `verify`, as signup/change/reset carry different load and risk profiles.
5. Tag histograms by **`scheme`** to separate memory-hard Argon2id from bcrypt costs and PBKDF2 iterations.
6. Inspect latency on **failed-over instances/regions**, not just cluster-wide averages.

### What Do p50, p95, and p99 Mean?

- **p50:** 50% of verify operations complete at or below this threshold.
- **p95:** roughly 95% complete at or below this threshold; exposes slow tail requests.
- **p99:** roughly 99% complete at or below this threshold; sensitive to contention and overload.

**Histogram buckets must be tuned to observed latencies.** Overly coarse buckets make p95/p99 interpolation inaccurate; overly dense buckets inflate series and storage. Bucket values shown in later code examples **are not mandatory SLOs**.

### KDF Cost and Resource Surface

| KDF | Cost-Determining Parameters | Additional Measurements to Track |
| --- | --- | --- |
| **Argon2id** | `m` (KiB), `t` (passes), `p` (parallelism). | Verify duration, peak RAM/RSS, in-flight, queue, OOMs. |
| **bcrypt** | Work factor `cost`; many implementations enforce a 72-byte input cap. | Duration per policy bucket, CPU saturation, verification errors. |
| **scrypt** | `N`/`r`/`p` and `maxmem`/provider. | Estimated/peak RAM, duration, blocked queue, `maxmem` errors. |
| **PBKDF2-HMAC** | PRF (e.g., SHA-256), iterations, `dklen`. | CPU utilization, duration, legacy verifier traffic. |

**Fast verification is not a security win.** Lowering cost improves latency at the expense of cheaper offline guessing; any policy change must be reviewed and benchmarked rather than auto-tuning `m/t/p` down from a dashboard.

## 7. Observing KDF Concurrency and Memory Limits

Memory-hard KDFs like Argon2id/scrypt consume substantial RAM per verification. Traffic spikes or node failures can cause concurrent verifications to exhaust resources.

Example for Argon2id with **`m = 65536 KiB` ≈ 64 MiB**, counting KDF-configured memory alone:

| Concurrent KDF Verifications | Estimated Memory for `m` |
| ---: | ---: |
| 4 | 256 MiB |
| 8 | 512 MiB |
| 16 | 1024 MiB, roughly 1 GiB |
| 32 | 2048 MiB, roughly 2 GiB |

**These are estimates** excluding Python/Node/Java heaps, thread stacks, native allocators, DB connections, and other services. Measure **actual RSS/peak memory** on the production image and benchmark under representative load.

Metrics to combine:

- **KDF inflight gauge** per process, plus cluster sum.
- **KDF queue length and queue wait histogram**.
- **KDF capacity rejection counter** when semaphores/queues fill up.
- **RSS/working set, OOM kills, CPU utilization** per instance/container.
- **Auth p95/p99** at the gateway to observe user impact.
- **Per-instance/region metrics** to catch imbalanced load after failover.

A per-process gauge **is not a cluster-wide quota**. Shared limiters and gateway overload protections can help, yet each worker still needs a **local semaphore** as a safety boundary even if Redis loses state on failover.

### Overload Protection Model

~~~mermaid
flowchart TD
    A["Login request"] --> B["Rate limit by IP/account"]
    B -->|"Throttled"| C["Count 429, KDF not called"]
    B -->|"Admitted"| D["Wait on bounded KDF semaphore"]
    D -->|"Queue timeout/full"| E["Count KDF capacity reject, return proper error"]
    D -->|"Slot acquired"| F["Verify with stored salt/cost, never weaken policy"]
    F --> G["Record result counter and duration histogram"]
    G --> H["MFA/account state/session policy"]
~~~

**Bounded rejection/queueing beats weakening cryptographic strength.** Abnormally long KDF times should trigger capacity, timeout, or reviewed policy adjustments—never falling back to SHA-256 or dropping Argon2id.

## 8. Python Practice: Instrumenting Argon2id with Prometheus

Example using **`argon2-cffi`** and **`prometheus-client`**. The goal is demonstrating metrics emitted accurately **every time the verify wrapper finishes**, using fixed labels free of user data.

~~~bash
pip install argon2-cffi prometheus-client
~~~

In real applications, pin dependencies in a lockfile, configure exporters/scrapes, and add rate limiters and concurrency controls at the orchestration layer. Never run this command directly in production outside your deployment process.

### Defining Counters, Histogram, and Gauge

~~~python
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from prometheus_client import Counter, Gauge, Histogram


VERIFY_TOTAL = Counter(
    "auth_password_verify_total",
    "Password hash verification invocations by result",
    ("scheme", "result"),
)

VERIFY_DURATION = Histogram(
    "auth_password_verify_duration_seconds",
    "Time spent in password hash verification wrapper",
    ("scheme",),
    buckets=(
        0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8,
        1.5, 3.0, 6.0, 12.0
    ),
)

KDF_INFLIGHT = Gauge(
    "auth_password_kdf_inflight",
    "KDF verification invocations active in this process",
    ("scheme",),
)

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; illustrative only.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


class StoredCredentialUnavailable(Exception):
    """Unable to verify credential from current record or infrastructure."""


def verify_argon2id_with_metrics(
    stored_phc: str, candidate_password: str
) -> bool:
    # Scheme fixed by adapter, NEVER taken from the request.
    scheme = "argon2id"
    result = "internal_error"
    started = time.monotonic()

    KDF_INFLIGHT.labels(scheme=scheme).inc()
    try:
        try:
            matched = hasher.verify(
                stored_phc, candidate_password
            )
        except VerifyMismatchError:
            result = "mismatch"
            return False
        except InvalidHashError as exc:
            result = "hash_invalid"
            raise StoredCredentialUnavailable(
                "Invalid stored password hash"
            ) from exc
        except VerificationError as exc:
            result = "provider_error"
            raise StoredCredentialUnavailable(
                "Password verification failed"
            ) from exc

        result = "match" if matched else "mismatch"
        return bool(matched)

    finally:
        VERIFY_DURATION.labels(scheme=scheme).observe(
            time.monotonic() - started
        )
        VERIFY_TOTAL.labels(
            scheme=scheme, result=result
        ).inc()
        KDF_INFLIGHT.labels(scheme=scheme).dec()
~~~

**What this example gets right:**

- **`result`** is assigned from a **fixed status set**, never from exception messages or client-supplied input.
- **`VERIFY_TOTAL`** increments inside `finally` covering match, mismatch, and errors without double-counting across return branches.
- **`time.monotonic()`** measures duration using a monotonic clock in **seconds**.
- **`KDF_INFLIGHT`** decrements in `finally` even when the verifier throws an exception.
- `InvalidHashError` and `VerificationError` are separated in telemetry. Public responses must still return an appropriate generic message without disclosing hashes, account existence, or KDF parameters.
- **KDF cost and salt already reside in the PHC string**, which the verify API reads from the record. Never compute a new hash and compare strings, because the salt would differ.
- Callers invoke this only after the scheme/profile has been selected, resource parameters bounded, and rate limits/KDF budgets satisfied.

**Important limitations:** the histogram above measures **wrapper execution time**, which includes hash parsing and may record very fast durations on corrupted records that never run the KDF. Never call it "pure Argon2id CPU time." Measuring queue wait or memory requires separate instrumentation. This is an API-illustration snippet, **not a runnable or production-reviewed application**.

### Counting Stages Outside the KDF

~~~python
from prometheus_client import Counter

LOGIN_REQUEST_TOTAL = Counter(
    "auth_login_request_total",
    "Requests to password-login entrypoint",
    ("outcome",),
)

SESSION_ISSUED_TOTAL = Counter(
    "auth_session_issued_total",
    "Sessions issued after all required auth checks",
)

RATE_LIMIT_TOTAL = Counter(
    "auth_rate_limit_decision_total",
    "Rate limit decisions on authentication endpoints",
    ("decision",),
)


def record_login_request_outcome(outcome: str) -> None:
    # Caller MUST invoke exactly once upon request completion.
    allowed = {
        "invalid_credentials",
        "rate_limited",
        "mfa_pending",
        "session_issued",
        "dependency_error",
        "policy_denied",
    }
    if outcome not in allowed:
        raise ValueError("Unknown login outcome")
    LOGIN_REQUEST_TOTAL.labels(outcome=outcome).inc()
~~~

A request returning `"MFA pending"` has not issued a session. **`SESSION_ISSUED_TOTAL`** increments only after a session is successfully created per policy, never immediately upon password match.

**Every metric call must be placed cleanly within the framework.** The pseudocode omits routes/controllers, so callers must avoid counting requests in both middleware and handlers. Define clear semantics for client retries, request timeouts, and dropped connections.

## 9. PromQL: From Counters and Histograms to Operational Dashboards

Below are **illustrative** queries assuming a single service using the example metric names. If a real deployment includes `job`, `namespace`, or `service` labels, filter them appropriately to avoid summing across unrelated systems.

### Verifications per Second by Outcome

~~~promql
sum by (result) (
  rate(auth_password_verify_total[5m])
)
~~~

Results may include `match`, `mismatch`, `hash_invalid`, `provider_error`, and `internal_error`. **`rate()`** handles counter resets on process restarts; never subtract raw counter values directly when resets can occur.

### Technical Error Share Among Verifications

~~~promql
sum(
  rate(auth_password_verify_total{
    result=~"hash_invalid|provider_error|internal_error"
  }[5m])
)
/
sum(rate(auth_password_verify_total[5m]))
~~~

When the denominator is 0, charts should display **insufficient data / N/A**, rather than rendering 0% or 100%. Break down further by `scheme` when hunting library or format bugs. Low-traffic windows need a **minimum traffic gate** to avoid noisy alerts.

### p95 Verify Wrapper Duration by Scheme

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

This applies to **classic Prometheus histograms**. p95 is a **bucket-interpolated estimate**, not an exact percentile over raw requests. If using native histograms, adjust syntax and metric types to match your exporter and Prometheus version.

### Mean Verify Duration by Scheme

~~~promql
sum by (scheme) (
  rate(auth_password_verify_duration_seconds_sum[5m])
)
/
sum by (scheme) (
  rate(auth_password_verify_duration_seconds_count[5m])
)
~~~

Averages help compare resource budgets yet can hide **p99 tails**. Dashboards should show histogram percentiles, errors, and throughput together—never just an average.

### Active KDFs Across the Cluster

~~~promql
sum by (scheme) (
  auth_password_kdf_inflight
)
~~~

This gauge shows **active tasks per process at scrape time**, not every slot occupied between scrapes. With multi-process workers, verify how the exporter aggregates gauges; never assume each worker reports the cluster total.

### Committed Rehashes and Quality Metrics

~~~promql
sum by (source_scheme) (
  increase(auth_password_rehash_total{result="committed"}[1h])
)
~~~

This query assumes the application **actually emits `rehash_total`** only after the CAS/transaction commits. Incrementing when `hash()` returns is insufficient; ambiguous commits or outbox replays must be deduplicated or reconciled against the DB.

## 10. Counting Verifications and Logins with Multi-Step MFA

A password verification match does not guarantee a session; hence no single "success percentage" answers every question.

### Three Distinct Ratios

| Indicator | Numerator | Denominator | What It Measures |
| --- | --- | --- | --- |
| **Password match ratio** | Verify matches | All verify invocations | Share of candidates matching during KDF checks. |
| **KDF technical error ratio** | `hash_invalid`/`provider`/`internal` errors | All verify invocations | Technical reliability of verifiers and dependencies. |
| **Terminal login success ratio** | Logical flows ending with session issued | **All terminated flows** (deduplicated) | Ability to complete login per account/MFA/session policy. |

When MFA spans multiple HTTP requests, **`auth_login_request_total`** is not a reliable denominator for "did each user attempting login succeed?" Define a **logical auth flow** with expiration, terminal outcomes, and idempotency. Each flow ends exactly once: `session_issued`, `invalid`, `policy_denied`, `expired`, or `system_error`.

Illustrative internal instrumentation:

~~~text
auth_login_flow_terminal_total{result="session_issued"}
auth_login_flow_terminal_total{result="invalid"}
auth_login_flow_terminal_total{result="policy_denied"}
auth_login_flow_terminal_total{result="expired"}
auth_login_flow_terminal_total{result="system_error"}
~~~

**Use flow IDs for deduplication in a protected store, never as metric labels.** A flow can change state, time out, or be abandoned; define clearly when it becomes terminal. Request counts, verify counts, MFA challenges, and issued sessions can all differ substantially.

### Example Pitfall to Avoid

In a simulated hour:

- **1,200** password verify calls returned `match`.
- **500** returned `mismatch`.
- **20** hit provider/hash errors.
- Only **850** sessions were actually issued due to MFA, account state, timeouts, or abandonment.

Never report "1,200 successful logins" simply because the KDF matched. To compute the true login success rate, **count matching terminal flows**, rather than dividing 850 by 1,720 verify calls and calling it the login rate.

## 11. Connecting Rate Limiting, Account Enumeration, and Attack Signals

A rise in mismatches may indicate credential stuffing or brute force, yet **is insufficient by itself to conclude an attack**.

Signals to combine:

- **Verify mismatch rate** by scheme and trend over time.
- **Rate limit allow/throttle/degraded** by normalized control type.
- **HTTP 401/429/503** at the gateway, aligned with accurate request outcomes.
- **Requests skipping KDF** due to throttling or pre-KDF rejection.
- **KDF queue pressure**: online attacks may intentionally aim to exhaust RAM/CPU rather than guess passwords.
- **MFA challenge failures, lockout/step-up decisions**, and issued sessions.
- **Client versions/regions** when kept to vetted low-cardinality cohorts.
- **Dedicated security audits** when analyzing a specific IP or account; never put those identifiers into metric labels.

### Account Enumeration

If nonexistent accounts skip the KDF while existing accounts run Argon2id, attackers can observe **timing differences**. Some systems run a **dummy verification** of comparable cost to narrow timing discrepancies, while accounting for DoS budgets and rate limits.

Telemetry must reflect reality accurately:

- When dummy KDF executes, it still consumes CPU/RAM and should be counted in **workload metrics** without exposing account existence publicly.
- Never emit labels like **`username_exists=true/false`** on metrics visible to unauthorized readers.
- Analyzing login security events requires dedicated access controls and retention, never exporting lists of probed usernames in Prometheus.
- Never differentiate public responses between "wrong password" and "account does not exist" just to make a dashboard look cleaner.

**MFA is a complementary control and does not solve offline guessing if DB hashes leak.** For hash storage, random salts and strong costs in Argon2id/scrypt/bcrypt/PBKDF2 remain central. Mismatch metrics primarily reflect **online** activity at authentication endpoints.

## 12. Observing Rehash-on-Login and Cost Upgrades

A migrating system may hold legacy bcrypt/scrypt/PBKDF2 records alongside the new Argon2id policy.

~~~text
Login with legacy hash
  -> pick historical verifier/salt/cost/input profile
  -> password verifies true
  -> check policy: needs rehash?
  -> Argon2id.hash(newly verified password, fresh salt)
  -> CAS update credential revision/hash
  -> COMMIT
  -> record rehash_committed
~~~

**Metric read profiles must not equate "weak" with a naive parameter comparison.** A hash with higher `m` and lower `t` may not share a simple total ordering against the current policy. Use a versioned policy classifier and an allowlist of supported legacy formats.

### Migration Metrics Suite Paired with Verification

| Metric | Meaning |
| --- | --- |
| **`legacy_verify_total{scheme}`** | Verification volume still hitting legacy KDFs/formats. |
| **`rehash_eligible_total`** | Password matched and policy determined upgrade eligibility. |
| **`rehash_started_total`** | Began computing KDF for the new hash; may still fail. |
| **`rehash_committed_total`** | DB CAS update + commit succeeded. |
| **`rehash_cas_conflict_total`** | Credential was concurrently changed/reset by another request. |
| **`rehash_failed_total{reason}`** | KDF/DB error or policy prevented completion. |
| **`credential_compliance_gauge`** | DB snapshot of credentials actually meeting the target policy. |

**Never treat `rehash_started` as migration progress.** A newly computed Argon2id hash can roll back. Check actual DB stock by credential revision and policy version; events only explain rates of change.

When a logout/reset races with a rehash, **never issue a session from a verify result on a revoked credential**. Instrument **CAS conflicts** and session-guard states, and never treat every conflict as a fatal error requiring a blind overwrite retry.

## 13. Tracing, Logging, and Protecting Sensitive Data

Tracing spans can follow these steps:

~~~text
auth.login_request
  auth.rate_limit_check
  auth.credential_lookup
  auth.kdf_queue_wait
  auth.password_verify
  auth.account_policy_check
  auth.mfa_assurance_check
  auth.session_issue
~~~

These names are **illustrative span examples**, not mandatory semantic conventions. Span attributes should be allowlisted:

~~~text
auth.kdf.scheme = "argon2id"
auth.kdf.policy_class = "current"
auth.verify.outcome = "match"
auth.rate_limit.mode = "normal"
auth.session.issue_outcome = "issued"
~~~

### Never Attach Secrets to Spans or Logs

- Raw passwords or post-NFC/encoded password bytes.
- Full bcrypt/Argon2id/scrypt/PBKDF2 PHC strings, detailed salts/digests.
- Peppers, key handles capable of exposing secrets, reset tokens, recovery codes.
- Session/access/refresh tokens, cookies, `Authorization` headers.
- Raw HTTP request bodies for **`/login`**, **`/password-change`**, **`/reset`**.
- Exception objects or SQL query strings capable of containing raw credentials.
- Emails, usernames, or account IDs in trace attributes without appropriate privacy controls.

**Operational metadata** can retain event IDs, non-sensitive request correlation IDs, and enum error reasons. Correlation IDs can link to sensitive audits, so they still require ACLs and retention; never assume they are completely harmless.

### Never Rely Solely on Post-Collection Redaction

Sensitive data can already appear in APM agents, proxies, log collectors, or crash reports **before** reaching filters in the telemetry backend. You must:

1. Disable request/response body capture on auth endpoints.
2. Allowlist fields emitted from instrumentation.
3. Never print objects containing `candidate_password` or `encoded_hash` via default `repr`/stringify mechanisms.
4. Restrict monitoring access and encrypt in transit/at rest per policy.
5. Set retention and incident deletion workflows; audit exporters, sidecars, and storage backends.
6. Test deliberately with **synthetic secrets** to verify pipelines do not leak data.

**Sampled traces cannot compute total verification counts.** Use counters and histograms for aggregate metrics; use sampled tracing to inspect latency and error paths. Never extrapolate matched-password counts from sampled spans without knowing the sampling policy.

## 14. Multi-Instance, Failover, and Telemetry Reliability

In distributed systems, metrics arrive from **multiple processes**, so you must understand how each metric behaves.

### Common Issues

| Situation | Distortion Introduced | Handling |
| --- | --- | --- |
| Process restart | Counter resets to 0 on the new instance. | Use `rate()`/`increase()`; monitor target churn. |
| Pod scaling up/down | Sum across active instances shifts. | Correlate with throughput and replica count; never treat gauges like historical totals. |
| Prometheus scrape miss | Data gaps; alerts can misfire. | Monitor exporter `up`, data freshness, and rule readiness. |
| Multi-process workers | Gauges/histograms aggregate wrongly if misconfigured. | Use library-supported multiprocess instrumentation modes. |
| Region failover | KDF load shifts onto surviving regions. | Watch per-region latency, RSS, queues/rejections—not just global sums. |
| Redis rate-limit failover | Some limiter counters lost; quotas may drift up. | Track degraded mode, fallback/edge throttling, and KDF budgets. |
| KMS/pepper unavailable | Verifies fail even when PHCs are readable. | Alert on `provider_error`; **never** drop the pepper. |
| Replica credential lag | Old hash may match while state changed. | Measure stale revision conflicts; check authoritative state. |
| Mixed library upgrade | Older nodes cannot parse new hash/PHC formats. | Monitor `hash_invalid` and policy/version distribution; roll out read-before-write. |
| Metrics backend outage | Blindness to ongoing state. | Keep auth controls active; alert independently on telemetry freshness. |

The metrics backend **must never sit on the critical path of deciding whether a password matched** if metric failures could block logins or create bypasses. Design exporters for loose coupling and appropriate asynchrony. Nonetheless, prolonged loss of observability is an operational incident requiring its own alert.

### Metric Split-Brain

If two database leaders concurrently accept credential writes, adding metrics from both regions will not reveal **which credential is authoritative**. You must resolve leader election/fencing and reconcile the DB before declaring success—never treat "lots of success events" as proof of consistency.

During failover, stale replicas may serve old password hashes. Metrics may show **verify matches rising**, yet those are not valid logins if sessions are rejected due to revoked revisions. Measure or audit **revision conflicts and session-epoch rejections**, and test this invariant.

## 15. Dashboards and Alerts: Connecting SLOs to Action

A dashboard should display **volume, correctness, latency, and resource limits** side-by-side.

### Sample Operations Board

| Group | Widget/Chart | Operational Question |
| --- | --- | --- |
| **Volume** | Verify ops/s by scheme/result. | Where is real verification volume rising? |
| **Correctness** | Technical error ratio: `hash_invalid`/`provider`/`internal`. | Are dependencies/formats failing or are more users mistyping? |
| **Latency** | Verify p50/p95/p99 and queue p95. | Is the KDF slow or are requests just waiting for slots? |
| **Capacity** | Inflight, KDF rejected, RSS, CPU, OOM. | Could memory-hard KDF overload cause an auth outage? |
| **Abuse** | Rate-limit decisions, mismatch trends, 429s. | Are there signs of online password guessing? |
| **Authentication** | MFA step-up, session issuance, terminal login success. | Are valid passwords converting into valid sessions? |
| **Migration** | Legacy verify, rehash committed/conflicts, compliant stock. | Are old hashes upgrading toward target policy? |
| **Resilience** | Region, replica lag, KMS errors, degraded limiters. | Does failover preserve adequate protection? |
| **Telemetry health** | Exporter up, scrape age, dropped metrics. | Are missing data causing falsely green dashboards? |

### Illustrative SLO Definitions

**SLOs require operational measurements and approved policy.** Below are interpretations, not imposed thresholds:

- **KDF verify technical error SLO:** percentage of verify calls failing due to system/record errors stays within the error budget.
- **Authenticated session issuance SLO:** share of **terminal login flows** finishing with an issued session under normal policy conditions.
- **Latency SLO:** login or verify p95/p99 stays below thresholds grounded in KDF cost and the production environment.
- **Capacity SLO:** rejections from KDF pool overload stay within approved budget; track RSS/OOM.
- **Security control SLO:** MFA, anti-abuse, and session-epoch checks stay active with zero bypasses during dependency failovers.

### Four Useful Alert Categories

1. **Provider/hash errors rising:** e.g., after an Argon2id library upgrade or new native binding deployment. Inspect formats, input profiles, pepper KMS, and rollback compatibility; never assume users are mistyping passwords.
2. **p95/p99 and queue wait rising together:** overload or semaphore contention. Add capacity or tune limits per review; never silently lower KDF cost.
3. **Correlated spikes in mismatches and throttling:** possible credential stuffing or brute force. Inspect complementary security signals and enforce anti-abuse policy without storing passwords or usernames in metrics.
4. **Normal verify matches while session issuance drops:** check MFA providers, account policies, session stores, and revision/epoch guards; never label all of them KDF errors.

**Alerts must avoid noise during low traffic or missing data.** Define lookback windows, minimum request counts, error budgets, sustained anomaly durations, reliable service/region labels, and runbook actions. Never copy fixed numeric thresholds blindly across systems.

## 16. Instrumentation Test Matrix

### Logic and Security Tests

| Case | Correct Metric Emitted | What Must Never Happen |
| --- | --- | --- |
| Correct Argon2id password | `verify_total{result="match"}` +1; duration observed. | Never increment `session_issued` before MFA completes. |
| Wrong password | `verify_total{result="mismatch"}` +1. | Never return differing public responses exposing account state. |
| Corrupted encoded PHC | `hash_invalid` +1; no session issued. | Never fall back to SHA-256 or log the PHC string. |
| Native KDF/provider error | `provider_error`/`internal_error` +1; fail closed. | Never misclassify as mismatch and lock users out. |
| Request IP/account-throttled before KDF | Rate-limit/request counter +1; `verify_total` **unchanged**. | Never measure a KDF call that did not run. |
| KDF semaphore full | `kdf_rejected` +1; queue/reject metrics reflect accurately. | Never run KDFs beyond RAM budget. |
| Password match while MFA pending | Verify match +1, `mfa_pending` +1, `session_issued` unchanged. | Never treat match as full login success. |
| Password match while account reset mid-verify | Revision guard denies session; appropriate event emitted. | Never issue a session based on a stale hash. |
| Legacy bcrypt hash verified successfully | Metric `scheme=bcrypt`, accurate latency. | Never label `argon2id` simply because of the new policy. |
| Rehash-on-login builds new PHC but hits CAS conflict | `rehash_conflict` +1, `committed` unchanged. | Never overwrite a newer reset. |
| Rehash CAS + DB commit succeeds | `rehash_committed` +1 after commit; DB stock compliant. | Never count `hash()` returning as migration success. |
| KMS pepper disconnected | Dependency error +1; peppered credentials fail verify. | Never drop the pepper or use a default key. |
| Redis limiter down | Degraded mode and fallback recorded; anti-abuse still active. | Never let all logins bypass rate limiting. |
| Pod restart | Counter restarts at 0 per process; `rate` queries handle resets. | Never compute broken raw deltas across resets. |
| Multi-process workers | Gauges/counters aggregate cleanly per exporter mode. | Never mis-sum via broken metric registration/scraping. |
| Username with sensitive or huge characters | Username never appears in metric labels or logs. | Never spawn per-account series. |
| Synthetic secret in password input | Absent from telemetry backend, APM, logs, traces. | Never rely solely on dashboard UI redaction. |
| Zero traffic in interval | Query cleanly returns no-data/N/A. | Never interpret a 0 denominator as success. |
| Scrape data loss | Telemetry freshness alert and visible gap on dashboard. | Never claim KDF errors are zero due to missing series. |
| Region failover | Per-region KDF latency/queue/resources observed. | Never ignore user-visible auth SLO degradation because global totals look fine. |

### Pseudocode for Testing Counters and Results

~~~python
# pytest pseudocode — requires fixture hasher and isolated registry
# so tests do not pollute suite-wide counters/histograms.

def test_match_is_not_full_login_success(
    verifier, credential, auth_metrics, session_metrics
):
    before_verify = auth_metrics.snapshot()
    before_sessions = session_metrics.snapshot()

    assert verifier.verify(credential, "test-passphrase") is True

    assert auth_metrics.delta(before_verify, "match") == 1
    # MFA/session issuance has not run yet:
    assert session_metrics.delta(before_sessions, "issued") == 0


def test_invalid_hash_fails_closed(
    verifier, auth_metrics
):
    before = auth_metrics.snapshot()
    try:
        verifier.verify("not-an-argon2-phc", "test")
    except StoredCredentialUnavailable:
        pass
    else:
        raise AssertionError("Expected failure")

    assert auth_metrics.delta(before, "hash_invalid") == 1
~~~

**Pseudocode describes expected invariants only**, not runnable tests against existing fixtures; no code was executed in this lesson. Beyond unit tests, inspect **actual exporter outputs** and intermediate collectors: clean app instrumentation duplicated in a gateway or dropped in a monitoring backend will still yield broken dashboards.

## 17. Practice Scenario: When KDF p99 Spikes After Increasing Cost

**Context:** A system using Argon2id recently raised memory cost for **new** password hashes. Some legacy credentials still retain older `m/t/p` values. After rollout, login p99 climbs, 503 rates spike intermittently, and several users complain "my password is right but I got rejected."

### Investigating via Metrics

1. **Separate failures:** did verify `mismatch` actually rise, or did `provider_error`, `rate_limited`, `KDF capacity rejected`, or MFA/session errors climb?
2. **Inspect workload:** check `KDF verify_total` by scheme, policy cohort, and old/new hash profiles; never emit labels from user-supplied input.
3. **Separate queue wait from execution:** did verify p99 rise because the algorithm itself ran longer or because requests waited on the semaphore?
4. **Cross-check RAM/CPU:** does `new memory_cost × inflight` exceed node capacity? Are there OOMs or restarts?
5. **Verify reader compatibility:** do all instances and regions support the new hashes? Rising `hash_invalid` can point to deployment skew.
6. **Check rehash-on-login:** is `hash_new` for upgrades running **in-request** and adding KDF load, or looping on CAS conflicts?
7. **Inspect dependencies:** DB leader/replica lag, Redis limiter degraded mode, KMS pepper timeouts, MFA/session providers?
8. **Compare synthetic logins with test credentials** across old/new runtimes without touching real user passwords.
9. **Decide action:** cap queues/concurrency, scale compute, pause background rehashes, or roll out write-new gradually; never auto-lower Argon2id or drop salts/peppers.
10. **Monitor everything back to normal:** track latency, terminal login outcomes, and security-control availability—not just one p99 line.

**A common diagnostic mistake:** seeing 503s rise and concluding "Argon2id is broken" when most requests were actually **rejected before the KDF because the Redis limiter or queue filled up**. Without separating requests, KDF calls, and full auth flows, decisions rest on the wrong denominator.

### Acceptance Questions

| Question | Required Evidence |
| --- | --- |
| Did the new KDF weaken security? | Policy/PHC metadata and cost review, not latency alone. |
| Which step drove the p99 increase? | KDF duration + queue wait + end-to-end spans. |
| Did errors hit every account? | Aggregates by scheme/policy/region, never exposing individual users. |
| Are wrong passwords separated from backend errors? | Verify outcome counters + redacted logs. |
| Were MFA or rate limits accidentally bypassed under overload? | MFA/limiter mode metrics and security tests. |
| Can the rollback image still verify newly created hashes? | Fixture compatibility on the rollback image and canary. |
| Does telemetry leak secrets? | Synthetic canary secret tests across gateway/APM/logs/traces/metrics. |

## 18. Checklist for Deploying Verification Metrics to Production

1. **Separate three layers:** KDF verify, HTTP login request, and full authentication flow / session issuance.
2. **Lock down counter increment points:** count once when a verify call ends; never count before the KDF or double-count across middleware and handlers.
3. **Use fixed enum result labels:** `match`/`mismatch`/`hash_invalid`/`provider_error`/`internal_error`; never exception text.
4. **Keep metric labels low-cardinality:** zero user/email/IP/request ID/password/hash/pepper/token labels.
5. **Measure duration with a monotonic clock** in seconds; separate verify, queue wait, and end-to-end login.
6. **Monitor KDF inflight, rejected, queue, and RSS/CPU/OOM** alongside latency, especially for memory-hard Argon2id/scrypt.
7. **Verify hashes using each record's salt/cost/input profile**, never substituting creation policy for historical metadata.
8. **Measure MFA/session/account state separately**; password match does not equal login success.
9. **Instrument rate limits and dummy verification** without exposing account existence; never drop limiters when Redis fails.
10. **Track rehash-on-login** attempts/commits/conflicts/failures reconciled with DB snapshots; never increment committed prior to transaction commit.
11. **In multi-instance/region deployments**, distinguish targets/processes and handle counter resets in `rate()` and gauge aggregations properly.
12. **Use appropriate buckets for PromQL histogram percentiles**, with traffic gates and N/A display when traffic is zero.
13. **Redact logs/traces/collectors at the source**, never capturing login request bodies or credential fields.
14. **Maintain runbook-backed alerts** for provider/hash errors, p95/p99, capacity overload, limiter/KMS outages, auth SLOs, and missing telemetry.
15. **Test error paths**: wrong password, malformed hash, rate-limited, MFA pending, CAS conflict, region failover, and exporter outages.
16. **Reconcile metrics against reality** with synthetic accounts/fixtures, never production passwords in tests.
17. **Review access/retention** for security logs/audits, metrics, and traces; govern every correlation ID with an access policy.
18. **Never use telemetry results as grounds to weaken the KDF** or accept unverified credentials.

**Takeaway:** **Verification metrics** must accurately count password KDF invocations, match/mismatch/error outcomes, verify durations, queue waits, and KDF resource usage. They **do not equal the login success rate** until account state, MFA, session issuance, and consistency checks all pass. The most useful measurements have **clear denominators, explicit boundaries, and strong privacy guarantees**: rich enough to expose brute force, Argon2id/bcrypt/scrypt/PBKDF2 library bugs, overload, and migration issues, yet never leaking passwords or weakening authentication.
