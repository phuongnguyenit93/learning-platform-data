# Measuring Verification Errors: Monitoring Password Verification Health in Operations

## 1. Objective of Measuring Verification Errors

**Password verification** is the step of checking whether a user-submitted password matches the stored password verifier. Applications typically use Argon2id, bcrypt, scrypt, or PBKDF2 to perform this intentionally expensive check; the verifier contains the algorithm metadata, parameters, salt, and derived output needed for subsequent verification.

In operations, an unsuccessful verification can mean many things:

- The user entered the wrong password.
- The request was blocked before the KDF ran.
- The verifier in the database is corrupted or uses an unsupported format.
- The KDF library, native backend, secret manager, or database encountered an error.
- The system is overloaded on CPU/RAM, queues, or connection pools.
- The account is locked, disabled, or requires step-up authentication.

If all of these are collapsed into a single "login failed" counter, operations cannot tell whether the system is under password guessing, users are mistyping passwords, credential data is corrupted, or a dependency is suffering an outage. **Measuring verification errors** distinguishes these scenarios, tracks KDF performance, and detects issues early before login availability degrades.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, the goal is to protect password verifiers against offline guessing and verify them safely during login. Telemetry must prove that the KDF is working properly, resource cost is controlled, verifiers are upgraded according to plan, and infrastructure errors are not misclassified as wrong passwords.

> **Principle:** Measure **verification outcomes**, **processing errors**, and **requests rejected before verification** separately. Never use logs or metrics to store passwords, full verifiers, salts, peppers, or tokens.

## 2. Distinguishing Password Verification Outcomes

A login API can terminate before or after the KDF. Outcomes must be clearly defined:

| Internal Outcome | Meaning | Did KDF Run? | Interpretation |
| --- | --- | --- | --- |
| `verified` | Password matches verifier | Yes | Verification succeeded; account/MFA checks still required |
| `mismatch` | Valid verifier but password does not match | Yes | User may have mistyped or an attacker is guessing |
| `rate_limited` | Request blocked by quota | No | No conclusion on whether password is right or wrong |
| `input_rejected` | Input has invalid structure/encoding/size | Usually no | Request is ineligible for verification |
| `account_not_allowed` | Account state/policy disallows authentication | Depends on design | Not synonymous with wrong password |
| `verifier_malformed` | Verifier string cannot be parsed | Cannot verify safely | Integrity or migration error |
| `verifier_unsupported` | Scheme/version/parameters unsupported by reader | Must not fall back | Requires controlled recovery or migration |
| `kdf_unavailable` | KDF backend/library unavailable | Did not complete | Operational failure |
| `kdf_resource_error` | Required resources unavailable or limited | Did not complete | May be overload or misconfiguration |
| `dependency_error` | DB, KMS, pepper store, or session dependency failed | May not reach KDF | System error |
| `timeout` / `cancelled` | Request timed out/cancelled | May be in flight | Resources and state must be handled carefully |
| `step_up_required` | Password may be correct but MFA/re-auth required | Yes | Login not yet complete |

**Do not count `rate_limited` as `mismatch`.** If a limiter blocks the request before the KDF, the password was never verified.

### Two Different Perspectives

- **Verification result:** Did the KDF complete and did the password match?
- **Authentication result:** After verification, do account state, MFA, risk policy, and session issuance permit login?

For example, a password may verify correctly while the account is suspended. That is an authentication rejection, not a password verification failure.

## 3. Processing Flow and Telemetry Emission Points

~~~mermaid
flowchart TD
    A["Login request"] --> B["Gateway: input and rate limit"]
    B --> C{"Request allowed?"}
    C -->|"No"| R["rate_limited / input_rejected"]
    C -->|"Yes"| D["Resolve account and credential record"]
    D --> E{"Credential record available?"}
    E -->|"No / DB error"| S["dependency_error"]
    E -->|"Yes"| F["Parse verifier and validate scheme/cost"]
    F --> G{"Verifier supported?"}
    G -->|"No"| T["verifier_malformed / unsupported"]
    G -->|"Yes"| H["Run Argon2id / bcrypt / scrypt / PBKDF2"]
    H --> I{"KDF completed?"}
    I -->|"No"| U["kdf_unavailable / resource_error / timeout"]
    I -->|"Yes"| J{"Password matches?"}
    J -->|"No"| V["mismatch"]
    J -->|"Yes"| K["Account state + MFA + risk policy"]
    K --> L{"Authentication allowed?"}
    L -->|"No"| W["account_not_allowed / step_up_required"]
    L -->|"Yes"| M["Issue session"]
    M --> N["verified + authenticated"]
    R --> O["Counters / logs / traces"]
    S --> O
    T --> O
    U --> O
    V --> O
    W --> O
    N --> O
~~~

Instrumentation points should sit at the boundary of each step. Measuring only at the outer controller can lump a DB or KDF failure into a generic login failure.

## 4. Designing a Stable Error Taxonomy

Define a finite, versioned, and owned set of error classes:

| Group | Example Error Classes | Safe to Retry Automatically? |
| --- | --- | --- |
| Verification outcome | `mismatch` | Do not retry KDF with the same input |
| Input | `malformed_input`, `too_large`, `unsupported_encoding` | No; client must fix request |
| Limiter | `rate_limited` | Possibly after waiting period |
| Verifier | `malformed_verifier`, `unsupported_scheme`, `cost_rejected` | Do not auto-downgrade; requires data remediation |
| KDF runtime | `backend_unavailable`, `resource_exhausted`, `operation_failed` | Depends on error and quota; use backoff |
| Dependency | `credential_store_timeout`, `kms_unavailable`, `session_store_error` | Bounded retries may be possible |
| Account policy | `locked`, `disabled`, `suspended`, `step_up_required` | Per state/policy, no unbounded retries |
| Request lifecycle | `timeout`, `cancelled` | Retry only if operation is safe and idempotent |

Do not use free-form exception messages as metric labels. Map library errors into stable error classes, and keep redacted exception details in access-restricted logs.

### Do Not Expose Internal Errors as a Public API Contract

Clients typically only need to know that authentication failed, step-up is required, they are rate-limited, or the service is temporarily unavailable. Do not return malformed verifier details, table names, internal schemes, or stack traces. Internally, exact classification is still required for operations to investigate.

## 5. Foundational Metrics for Password Verification

A minimal metric set may include:

| Conceptual Metric | Type | Suggested Finite Labels | Purpose |
| --- | --- | --- | --- |
| `password_verify_started_total` | Counter | `scheme_family`, `service` | Number of verifications started |
| `password_verify_completed_total` | Counter | `scheme_family`, `outcome` | Number of verifications completed |
| `password_verify_errors_total` | Counter | `error_class`, `scheme_family` | KDF/format/dependency errors |
| `password_verify_duration_seconds` | Histogram | `scheme_family`, `cost_bucket`, `outcome` | Latency distribution |
| `password_kdf_in_flight` | Gauge | `operation`, `service` | Number of currently running KDF operations |
| `password_kdf_queue_wait_seconds` | Histogram | `operation`, `pool` | Time spent waiting for a KDF slot |
| `password_kdf_queue_depth` | Gauge | `pool` | Waiting backlog |
| `password_verifier_parse_errors_total` | Counter | `error_class`, `scheme_family` | Errors reading verifiers |
| `password_rehash_needed_total` | Gauge/derived | `scheme_family`, `cost_bucket` | Aggregate count of records needing upgrade |
| `password_rehash_attempts_total` | Counter | `source_scheme`, `target_scheme`, `result` | Progress of verifier upgrades |
| `password_rehash_duration_seconds` | Histogram | `target_scheme` | Upgrade cost |
| `auth_login_attempts_total` | Counter | `outcome`, `auth_method` | Overall authentication outcomes |
| `auth_rate_limited_total` | Counter | `limiter_scope` | Requests blocked before KDF |
| `auth_dependency_errors_total` | Counter | `dependency`, `error_class` | Health of DB/KMS/session |

Metric names here are conceptual; a system may use different conventions. What matters is keeping units, counter increment timing, and label meanings consistent.

## 6. Defining Denominators: Measuring Error Rates Accurately

A percentage is only meaningful when numerator and denominator share the same scope.

### Mismatch Rate Over Completed Verifications

\[
\text{Mismatch Rate} =
\frac{\text{Completed verifies with outcome=mismatch}}
{\text{All completed verifies}}
\]

The denominator includes `verified` and `mismatch`; it excludes rate-limited requests or incomplete KDF executions.

### KDF Processing Error Rate

\[
\text{KDF Error Rate} =
\frac{\text{Started verifies ending in KDF/runtime error}}
{\text{Started verifies}}
\]

Exact definitions must be agreed upon: whether timeouts/cancellations are included, whether malformed verifiers are included, or whether pre-KDF DB lookup errors are included. It is best to track error classes separately and document one composite SLI.

### Authentication Rejection Rate

\[
\text{Auth Rejection Rate} =
\frac{\text{Login requests not authenticated}}
{\text{Login requests processed}}
\]

This metric is broader than mismatch: it can increase due to MFA, disabled accounts, policies, rate limits, or dependencies.

**Never use a single "login failure" rate to conclude that the password verifier is broken.**

## 7. Counters and Events Must Have Clear Semantics

Avoid incrementing counters twice when a request passes through multiple middlewares. Define:

- Does the attempt counter increment when the request enters the verifier or when the KDF begins?
- Does the completed counter increment when the KDF finishes or when overall authentication finishes?
- Does an internal retry count as one attempt or multiple KDF operations?
- How is a request timeout after KDF execution has already started recorded?
- Does client disconnect actually cancel the KDF?
- Where are duplicate events from retries/outboxes deduplicated by event ID?

A clean approach is to separate:

- `password_verify_started_total`
- `password_verify_completed_total`
- `password_verify_errors_total`

Then reconcile started against completed/error over a window and monitor in-flight operations. If there is only a single counter incremented at the end, hung requests or process crashes can disappear from measurements.

## 8. Monitoring Latency by Scheme and Cost Bucket

KDFs are designed to consume resources to slow password guessing. Therefore, latency should be measured by scheme family (Argon2id, bcrypt, scrypt, PBKDF2), cost bucket or policy version, operation (hash, verify, rehash), outcome, and deployment version/region/service when useful and low-cardinality.

Track p50, p95, and p99 instead of only the average. A small number of slow requests can degrade user experience or build up a backlog even when the average looks fine.

### Separating Queue Wait from KDF Execution

Total latency can be decomposed:

\[
\text{Total Verify Time} =
\text{Queue Wait} + \text{KDF Execution} + \text{Other Processing}
\]

If queue wait rises while KDF execution stays stable, the issue may be concurrency/capacity. If KDF execution rises across the board, inspect CPU throttling, memory pressure, cost policy, or the native backend.

Do not set a single latency target across all schemes and costs. Argon2id memory cost and scrypt memory parameters change resource profiles; bcrypt and PBKDF2 have different profiles. Benchmark on production-like hardware and concurrency.

## 9. Monitoring KDF Resources and Overload Risk

Password KDFs consume CPU and/or memory. Verify endpoints can be abused to cause DoS without quotas, concurrency limits, and parameter controls.

Monitor CPU utilization/throttling/run queue, RSS/working set/memory pressure/OOMs, KDF concurrency/queue depth, queue wait p95/p99, request rate by outcome/limiter scope, KDF timeouts/cancellations/resource errors, DB connection pool/query latency, worker saturation, and thread pool starvation.

### Do Not Let Verifiers Dictate Unbounded Cost

When parsing an encoded verifier, validate scheme and cost against a **reader allowlist** before running the KDF. A tampered record with extreme memory/time cost could exhaust worker resources.

Metrics should distinguish `cost_rejected` from `mismatch`. Do not attempt to run an out-of-bounds verifier before recording an error.

## 10. Establishing Baselines Before Setting Alert Thresholds

Login mismatches vary by hour, seasonality, rollouts, UX, and traffic sources. Before setting alerts, measure aggregate mismatch rate by day/hour and tenant; success/failure rate by auth method; password resets/changes; KDF latency by scheme/cost; KDF/dependency errors; queue depth/concurrency/CPU/RAM/OOM; malformed/unsupported verifiers; and rehash-needed counts.

Baselines must mark incidents, deployments, and migration windows. If a prolonged attack is absorbed into the baseline, the system may learn to treat abnormal traffic as normal.

| Thresholding Approach | Pros | Limitations |
| --- | --- | --- |
| Static thresholds | Easy to explain and test | Does not adapt to traffic changes |
| Baseline comparison | Detects cyclical deviations | Baseline can be poisoned or drift |
| SLO/error budget | Tied to user experience and reliability | Does not replace security detection |
| Multi-signal combination | Reduces single-signal noise | Requires an owner, review, and tuning |

## 11. SLIs/SLOs for Password Verification

An SLI should measure a clear user behavior or operational capability:

| SLI | Suggested Definition |
| --- | --- |
| **Verification availability** | Proportion of eligible requests completed by the verifier service, excluding mismatches as unavailable |
| **KDF runtime reliability** | Proportion of KDF operations ending in `verified`/`mismatch` rather than runtime error |
| **Verification latency** | p95/p99 verify time by scheme/cost bucket |
| **Credential read availability** | Proportion of credential lookups succeeding |
| **Rehash reliability** | Proportion of needed rehashes completing or safely retried |
| **Session issuance availability** | Proportion of successful verifications that can proceed to session issuance when account policy permits |

### Illustrative SLO Examples

- 99.9% of eligible verifications complete within a monthly window.
- 99% of verifications in a given scheme/cost bucket stay below the benchmarked latency objective.
- Zero unclassified or unmonitored verifier integrity errors.

These are examples of how to phrase objectives, **not commitments or standards suitable for every system**. Choose SLOs based on workload, architecture, login criticality, and operational capacity.

**Do not count password mismatches as availability errors** if the KDF completed. A user entering an incorrect password is a normal business outcome. Conversely, do not omit `verifier_malformed` from dashboards: this may indicate an integrity error requiring investigation.

## 12. What Should an Operational Dashboard Include?

| Panel | Question to Answer |
| --- | --- |
| **Verification volume** | How many verifications started/completed/errored? |
| **Outcome distribution** | How are verified, mismatch, rate-limited, and policy rejections distributed? |
| **KDF errors** | Are backend, resource, malformed verifier, and unsupported scheme errors rising? |
| **Latency** | What are p50/p95/p99 by scheme/cost bucket? |
| **Capacity** | CPU, RAM, concurrency, queue wait/depth, OOMs? |
| **Dependency health** | Are DB, KMS/pepper, or session store failing? |
| **Verifier inventory** | How many legacy schemes/costs and rehash-needed records remain? |
| **Migration progress** | Rehash successes, failures, conflicts, and retries? |
| **Security signals** | Mismatch bursts, spraying, distributed sources, and success-after-failure? |
| **Telemetry health** | Event lag/drops, metric scrape failures, exporter errors? |

Never use email, account ID, password, verifier, token, or raw IP as metric labels. When investigating specific accounts, use an access-controlled event store and pseudonymous references.

## 13. Alert: Sudden Mismatch Spike

An elevated mismatch rate can stem from user UX/keyboard/layout issues, inconsistent password change/reset rollouts, clients sending wrong encoding/normalization, password spraying/credential stuffing, or an application version using the wrong verifier adapter.

Alerts should combine mismatch rate relative to baseline, sufficient verification volume, aggregate distribution by source cluster/tenant/region, login success rate, KDF latency/errors, and recent password policy/normalization rollouts.

**Increased mismatches do not mean the KDF is broken.** If the KDF completes and returns mismatch, investigate credential traffic, client behavior, and migrations before concluding the backend is at fault.

## 14. Alert: Rising KDF Runtime Errors

This is a more direct signal of service health than mismatches. Monitor backend/library unavailable, native module load failures, resource exhaustion/OOM, operation timeouts/cancellations, unsupported parameters/internal KDF errors, and unavailable pepper/KMS dependencies.

Alert when the rate or count exceeds baseline/error budget, while examining scope by scheme/cost bucket, host/cluster, deployment, CPU/RAM pressure, queue growth, and dependencies.

If KDF errors increase, **do not fall back to SHA-256 or a fast algorithm** to keep logins working. Fail closed on untrusted verifications, protect capacity, and fix the dependency.

## 15. Alert: Malformed or Unsupported Verifier

Common cases:

- Encoded string missing fields or delimiters.
- Unrecognized prefix/scheme.
- Salt/derived key decoding failure.
- Negative, too low, or out-of-allowlist cost.
- Unsupported version.
- Truncated DB column.
- Migration/serialization corrupting the record.

Track `password_verifier_parse_errors_total` by `error_class` and `scheme_family`, without putting account IDs in labels.

Investigate by identifying relevant deployments/migrations, checking schema column length/encoding, writer/reader compatibility, aggregate count of affected records, and verified recovery/reset for affected accounts.

Do not dump full verifiers into logs/alerts for debugging. Log a pseudonymous record reference and parser error category, then inspect the record through an authorized investigation tool.

## 16. Monitoring Rehashing and Parameter Upgrades

A legacy verifier can be upgraded opportunistically after successful password verification. Telemetry should measure record counts by scheme/cost bucket, needs-rehash counts, rehash attempted/succeeded/failed/conflicted, new hash and old verify durations, and requests affected by the new KDF writer.

### Rehash Failure Is Not Password Mismatch

Typical rehash flow:

1. Verify password using the current verifier's metadata.
2. If the password is correct and policy requires it, generate a new verifier using writer config.
3. Update via CAS based on credential revision.
4. On conflict due to concurrent reset/change, do not overwrite; re-read and handle per the new state.

If rehash fails after the password verified successfully, policy may allow login to proceed with the old verifier **only if that verifier is still accepted and rehashing is best-effort**. If the reader/cost is no longer safe or policy mandates an upgrade, there must be a clear recovery flow. Never pretend rehash succeeded when the write failed.

## 17. Monitoring Scheme and Cost Distribution

| Dimension | Example Values |
| --- | --- |
| Scheme family | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2` |
| Policy generation | `legacy`, `current`, `migration_candidate` |
| Cost bucket | `below_target`, `at_target`, `above_target`, `rejected` |
| Reader support | `supported`, `deprecated_supported`, `unsupported` |
| Rehash state | `not_needed`, `needed`, `attempted`, `completed`, `conflict`, `failed` |

Cost buckets must be computed from a safe parser and policy version; there is no need to put full encoded verifiers into telemetry. Avoid labels containing high-cardinality free-form values.

An operational objective can be gradually reducing the ratio of legacy verifiers without causing large waves of login failures. Never batch-rehash by attempting to guess passwords from verifiers; only upgrade when a valid password is present or via verified reset.

## 18. Checking Consistency Between Database and Telemetry

Metrics can drift if counters increment before transaction commit, events emit successfully while DB rolls back, retries create duplicate events, requests time out after commit before responding, or nodes emit metrics under a scheme different from the stored record.

Define clear semantics:

- KDF operation metrics reflect actual operations started/completed.
- Credential change/rehash success events emit only after commit or via transactional outbox.
- Events carry an ID for deduplication.
- Rehash conflict is a separate outcome, not counted as success or KDF error.
- Dashboards periodically reconcile event counts with DB aggregates.

Never treat telemetry as an authoritative data source replacing database credential state.

## 19. Do Not Leak Secrets in Metrics, Logs, and Traces

Never record plaintext passwords or normalized bytes, full PHC/bcrypt verifiers or derived keys, pepper/HMAC/KMS keys, reset/session/access/refresh tokens, OTP/MFA seeds/recovery codes, Authorization/Cookie headers, or full request bodies.

Structured logs should include event name, request ID, pseudonymous account reference if needed, scheme family, outcome, error class, duration, and service version.

Never use email, username, account ID, full IP, device ID, or session ID as metric labels. If events must be correlated, use an HMAC reference with a dedicated telemetry key, rotation policy, and controlled mapping permissions. Never reuse the password pepper.

## 20. Timing and Analyzing Success/Mismatch Differences

KDF verification typically has similar cost for correct and wrong passwords given the same verifier/config, though the full login path can differ due to account lookup, dummy verification, MFA, or account state.

Measure KDF execution duration separately from total request duration, check distribution by scheme/cost bucket, verify whether error paths return early before KDF, whether unknown account paths follow an appropriate dummy verification policy, and whether large differences between account states leak account enumeration.

Do not demand identical absolute latency for every request. Inspect branches capable of producing noticeable timing signals and apply mitigations matching the threat model.

## 21. Illustrative PromQL Examples

The queries below assume the metrics and labels from earlier sections. Adjust them for actual metric names, scrape intervals, histogram buckets, and backends.

### Mismatch Rate Over Completed Verifications

~~~promql
sum(rate(password_verify_completed_total{outcome="mismatch"}[5m]))
/
clamp_min(
  sum(rate(password_verify_completed_total{outcome=~"verified|mismatch"}[5m])),
  1
)
~~~

### KDF Runtime Error Rate

~~~promql
sum(rate(password_verify_errors_total[5m]))
/
clamp_min(
  sum(rate(password_verify_started_total[5m])),
  1
)
~~~

The second query is valid only if `password_verify_errors_total` shares the same semantics as started operations and excludes errors before the KDF starts. In production systems, split error classes and match the denominator precisely.

### p95 Verify Latency by Scheme

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme_family) (
    rate(password_verify_duration_seconds_bucket[5m])
  )
)
~~~

### Queue Depth

~~~promql
max by (pool) (password_kdf_queue_depth)
~~~

Do not add account ID, email, or token to labels simply to make queries easier to write.

## 22. Python Illustration: Classifying Outcomes and Recording Metrics

The example below uses a hypothetical metrics interface. Its goal is to demonstrate recording only **finite labels**, without passing passwords/verifiers into metrics.

~~~python
from enum import Enum


class VerifyOutcome(str, Enum):
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    RATE_LIMITED = "rate_limited"
    INPUT_REJECTED = "input_rejected"
    VERIFIER_MALFORMED = "verifier_malformed"
    VERIFIER_UNSUPPORTED = "verifier_unsupported"
    KDF_UNAVAILABLE = "kdf_unavailable"
    KDF_RESOURCE_ERROR = "kdf_resource_error"
    DEPENDENCY_ERROR = "dependency_error"


ALLOWED_SCHEMES = {"argon2id", "bcrypt", "scrypt", "pbkdf2"}


def record_verify_result(
    metrics,
    *,
    scheme_family: str,
    outcome: VerifyOutcome,
    duration_seconds: float,
) -> None:
    safe_scheme = (
        scheme_family if scheme_family in ALLOWED_SCHEMES else "unknown"
    )

    metrics.verify_attempts.labels(
        scheme_family=safe_scheme,
        outcome=outcome.value,
    ).inc()

    metrics.verify_duration.labels(
        scheme_family=safe_scheme,
        outcome=outcome.value,
    ).observe(duration_seconds)


def test_metric_labels_do_not_accept_account_or_secret():
    # Contract test: metric adapter accepts only finite scheme/outcome values.
    assert set(VerifyOutcome) == {
        VerifyOutcome.VERIFIED,
        VerifyOutcome.MISMATCH,
        VerifyOutcome.RATE_LIMITED,
        VerifyOutcome.INPUT_REJECTED,
        VerifyOutcome.VERIFIER_MALFORMED,
        VerifyOutcome.VERIFIER_UNSUPPORTED,
        VerifyOutcome.KDF_UNAVAILABLE,
        VerifyOutcome.KDF_RESOURCE_ERROR,
        VerifyOutcome.DEPENDENCY_ERROR,
    }
    assert ALLOWED_SCHEMES == {"argon2id", "bcrypt", "scrypt", "pbkdf2"}
~~~

This is an illustrative example, not complete production code. In a real application, the metric adapter must also validate duration bounds, operation type, error mapping, and prevent callers from passing arbitrary fields.

## 23. Testing Instrumentation

| Scenario | Expected Metric / Event |
| --- | --- |
| Correct password | One verify completed with `verified` |
| Wrong password | One verify completed with `mismatch` |
| Rate limited before KDF | `rate_limited`, do not increment KDF started |
| Input too large | `input_rejected`, do not increment KDF completed |
| Malformed verifier | Separate parse error, do not count as mismatch |
| Unsupported scheme | Separate unsupported error, no fallback |
| KDF backend error | KDF error, do not count as mismatch |
| DB timeout before lookup | Dependency error, do not count as verify completed |
| Account suspended after correct password | Verify `verified`, auth outcome `account_not_allowed` |
| MFA step-up required | Verify `verified`, auth outcome `step_up_required` |
| Rehash CAS conflict | Rehash conflict, verify outcome unchanged |

Additional tests:

- Counters do not double-increment when both middleware and service emit metrics.
- Histogram observes exactly once per KDF operation.
- Started/completed/error counts reconcile within a window.
- Metric labels remain strictly within allowlists.
- Metric exporters never emit password/token markers.
- No new labels are created from exception messages or account identifiers.

## 24. Runbook: Mismatch Increases While KDF Is Healthy

If mismatch rate rises while KDF latency/errors remain stable:

1. Confirm metric denominators and event pipelines have not changed.
2. Compare traffic against baseline by hour/tenant/region.
3. Check for password spraying/credential stuffing and source clusters.
4. Check client rollouts, keyboard/input issues, Unicode normalization, or SSO integrations.
5. Check recent password changes/resets and writer/reader migrations.
6. If attack signals exist, apply rate limits/challenges/MFA per policy.
7. Never lower KDF cost or fall back to fast algorithms.
8. Monitor success rate, support reports, and false positives after mitigation.

## 25. Runbook: KDF Errors or Latency Increase

If KDF runtime errors, queues, or p99 rise:

1. Identify scope by scheme, cost bucket, host, region, and deployment version.
2. Check CPU throttling, memory pressure, OOMs, concurrency, and queue wait.
3. Check native library loads, runtime versions, and KDF configurations.
4. Check DB lookups, KMS/pepper providers, and connection pools.
5. Pause new cost rollouts or rehash batches if causing saturation.
6. Protect the endpoint with limiters/concurrency caps; never bypass KDF.
7. Shed load using approved throttling or degraded responses; never issue sessions without completed verification.
8. Restore dependencies/capacity, then perform bounded replay/retries if safe.
9. Verify started/completed/error counters converge and queue backlog shrinks.
10. Document the incident, root cause, and regression tests.

If errors are confined to malformed/unsupported verifiers, do not blindly expand allowlists. Inspect record creation sources and use verified recovery for affected accounts.

## 26. Controlled Cost and Capacity Rollouts

Increasing the work factor makes every hash/verify operation more resource-intensive. Before rollout:

- Benchmark on production-like hardware and concurrency.
- Measure p50/p95/p99, memory per operation, and throughput.
- Define concurrency caps and queue capacities.
- Canary on a subset of traffic or tenants.
- Monitor KDF errors, latency, CPU/RAM, OOMs, and login completion.
- Have a rollback to the previous writer policy if readers remain compatible and rollback does not render newly created verifiers unreadable.

### Rollback Does Not Mean Downgrading Verifiers

If a new writer creates verifiers unsupported by an old reader, rolling back the application could lock out newly enrolled users. Before rollout, prepare a backward/forward compatibility plan:

1. Deploy readers first so they understand the new format.
2. Enable the new writer only after sufficient reader coverage.
3. If rolling back the writer, keep readers supporting the new verifier.
4. Never alter cost metadata on already-created verifiers.

## 27. Common Mistakes

**"Every login failure is a wrong password."** False. There are rate limits, input rejections, account policies, and dependency errors.

**"KDF errors can be reported as mismatches in metrics."** False. That hides infrastructure failures and distorts SLIs.

**"The lower the mismatch rate, the healthier the system."** Not necessarily. Abnormally low mismatches can indicate broken instrumentation or bypassed KDF checks.

**"Include rate-limited requests in the mismatch denominator."** False. The password was never verified.

**"Monitor only average latency."** False. p95/p99 and queue wait reveal tail latency and saturation.

**"Cost inside a verifier can be run directly without validation."** False. Unbounded costs can cause DoS.

**"Rehash failure means wrong password."** False. It is a separate operation; the old verifier may still be valid depending on policy.

**"We can fall back to SHA-256 if Argon2id fails."** False. Fail closed when verification cannot run safely.

**"Use account ID as a metric label for debugging."** False. Cardinality and privacy risks escalate; use controlled event stores.

**"Availability SLOs should count mismatches as errors."** False. Mismatch is a normal business result when the KDF completes.

**"Rolling back the writer is enough to roll back a migration."** False. Old readers may fail to read newly created verifiers.

**"If the dashboard is green, telemetry must be accurate."** False. Instrumentation, denominators, and pipeline delivery must be tested.

## 28. Verification Error Measurement Checklist

- [ ] Define separate outcomes for verified, mismatch, rate limited, input rejected, account policy, malformed verifier, unsupported scheme, KDF error, and dependency error.
- [ ] Distinguish password verification results from authentication/session results.
- [ ] Define started/completed/error metrics and the denominator for each ratio.
- [ ] Exclude requests blocked before KDF from mismatch counts.
- [ ] Include counters, histograms, and gauges for verify volume, latency, concurrency, and queue.
- [ ] Track p50/p95/p99 by scheme/cost bucket.
- [ ] Monitor CPU, memory, OOMs, throttling, and DB/KMS/session dependencies.
- [ ] Validate scheme and cost using a reader allowlist before running KDF.
- [ ] Maintain baselines over time and by tenant/region, marking incidents and rollouts.
- [ ] Separate mismatch spikes from KDF runtime errors and verifier integrity errors.
- [ ] Track scheme/cost distribution, needs-rehash, and rehash success/failure/conflict.
- [ ] Never record passwords, full verifiers, salts, peppers, OTPs, or tokens in telemetry.
- [ ] Keep metric labels finite-cardinality; exclude account/email/IP/session identifiers.
- [ ] Define SLIs/SLOs separating mismatches from availability errors.
- [ ] Set alerts for KDF errors, latency, saturation, malformed verifiers, and dependency outages.
- [ ] Test instrumentation for every outcome, counter semantics, and duplicate events.
- [ ] Build dashboards covering volume, outcomes, latency, capacity, migration, and telemetry health.
- [ ] Prepare runbooks for mismatch spikes and KDF/dependency degradation.
- [ ] Roll out cost changes with canaries, benchmarks, concurrency caps, and reader compatibility.
- [ ] Never fall back to fast hashes or issue sessions when verification fails to complete.
- [ ] Monitor event/metric pipeline lag, dropped samples, and exporter failures.
- [ ] Add regression tests for classification and denominator bugs that previously caused incidents.

## 29. Self-Check Questions

1. **How does mismatch differ from a KDF error?** Mismatch means the KDF completed and the password did not match; a KDF error means verification could not complete reliably.
2. **Is a request rate-limited before KDF a wrong password?** No, the password was not checked.
3. **How is a correct password on a suspended account classified?** Verification succeeded; authentication rejected due to account policy.
4. **Why have started/completed/error counters?** To spot hung requests, process crashes, or operations without outcomes.
5. **What denominator should the mismatch rate use?** Completed verifications, typically `verified` and `mismatch`.
6. **Should mismatches count against the availability SLO?** No, if the KDF completed; it is a business outcome.
7. **Why are p95/p99 more important than averages in many situations?** They reveal tail latency affecting a subset of requests.
8. **What does rising queue wait with stable KDF execution suggest?** Concurrency/capacity or worker pool bottlenecks.
9. **Why validate cost before running the KDF?** A tampered verifier could request excessive resources and cause DoS.
10. **Is a rehash conflict a password mismatch?** No; it is a verifier update that lost a CAS race.
11. **Why not use account ID as a metric label?** High cardinality and exposure of personal data.
12. **If KDF errors rise, can we fall back to SHA-256?** No; fail closed and fix the dependency/capacity issue.
13. **Why monitor scheme/cost distribution?** To see legacy verifiers, migration progress, and writer policy impact.
14. **What problem can rolling back a writer cause?** Old readers may not be able to read newly created verifiers.
15. **If mismatches rise while KDF latency is stable, what should you investigate?** Guessing traffic, client/encoding issues, reset/change rollouts, and normalization.
16. **If a DB lookup fails before KDF, which metric should increment?** Dependency error; not verify mismatch or completed verify.
17. **Why test for duplicate counters?** Middleware/service retries can count a single request multiple times and skew dashboards.
18. **Does a green dashboard prove instrumentation is correct?** No; semantics, denominators, pipeline, and event delivery must be tested.

**Takeaway:** Measuring verification errors must distinguish **password mismatch** from **input/rate limits, verifier integrity, KDF runtime, and dependency errors**. Use metrics with clear semantics, accurate denominators, latency histograms by scheme/cost, and queue/resource metrics to detect saturation. **Mismatch is not an availability error** if the KDF completed; rate-limited requests were never verified. Track legacy/rehash verifiers, validate costs via allowlists, and keep telemetry free of passwords, full verifiers, peppers, or tokens. During incidents, diagnose by error class and fail closed; never weaken the KDF or skip verification just to make dashboards look better.
