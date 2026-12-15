# Measuring Verify Time: Monitoring Password KDF Verification Latency

## 1. Why Measure Verify Time?

Every time a user logs in, the system must fetch the credential record, read the stored algorithm and parameters, and run the password hashing/key derivation function (KDF) to verify the candidate password. For Argon2id, bcrypt, scrypt, and PBKDF2, the computation is intentionally resource-intensive to increase the cost of offline guessing. Therefore, verify time directly affects login experience and the serving capacity of the authentication service.

Without measuring KDF time separately, a slow login endpoint might be misattributed to the database, network, MFA, or session store. Conversely, if only total request time is measured, the operations team will not know whether a new Argon2id profile, legacy bcrypt records, the KDF queue, or a failing backend is causing the latency.

**Measuring verify time** means recording the actual elapsed time from the start to the end of a password verification operation, then aggregating it by algorithm, profile, and outcome at a non-identifying level. The measurement must be accurate enough to detect regressions, yet must never expose passwords, hash records, salts, peppers, or tokens.

The lesson **"Measuring Verify Time"** belongs to the **Operational Monitoring** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. This module covers storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from general encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, and practicing salting, cost tuning, hash upgrades, and login flow protection. This lesson focuses on **measuring, analyzing, and alerting on password verification latency** in production environments.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish KDF verify duration from queue wait, database lookup, rehash, MFA, and end-to-end login latency.
- Use a monotonic clock to measure the processing time of a verification operation.
- Design histograms, buckets, and p50/p95/p99 percentiles.
- Tag metrics with low-cardinality scheme/profile/outcome labels.
- Instrument Argon2id, bcrypt, scrypt, and PBKDF2 without logging secret data.
- Compare benchmarks with production telemetry and detect regressions.
- Measure rehash, admission wait, KDF execution, and overall login flow separately.
- Set up SLO-based dashboards, alerts, and runbooks.
- Test instrumentation correctness, including mismatch and exception branches.

## 2. Precisely Defining the Interval to Measure

Verify time is the duration the KDF library spends verifying a candidate password against a credential record. For the measurement to be meaningful, the start and end points must be clearly defined.

\[
T_{\text{verify}} = T_{\text{KDF end}} - T_{\text{KDF start}}
\]

For example:

1. The application has read the credential record and validated its format.
2. The application calls the library's verify function.
3. The library parses the record, extracts the salt and parameters, runs the KDF, and compares the verifier.
4. The verify function returns a result or throws an exception.
5. The application records the duration and then processes the result.

Measurement can include library parse/dispatch overhead if that is the natural boundary of the verify API. What matters is keeping the boundary consistent across measurements and clearly documenting the definition in the metric documentation.

### Do Not Lump All Times into One Metric

| Interval | Start / End | Recommended Metric |
| --- | --- | --- |
| Credential lookup | Query start until record retrieved or not found. | credential lookup duration. |
| KDF admission wait | Start waiting for semaphore/slot until slot acquired or timeout. | KDF queue wait duration. |
| KDF verify | Verifier call until verifier returns result/exception. | password verify duration. |
| Rehash | Start generating verifier using writer profile until generation finishes. | password rehash duration. |
| Credential write | Start update/CAS until commit or conflict. | credential update duration. |
| MFA | Start verifying factor until result is obtained. | MFA verify duration. |
| Login end-to-end | Start processing request in service until internal response completes. | login request duration. |

For example, a login might take 350 ms, consisting of 20 ms database lookup, 40 ms queue wait, 180 ms KDF verify, 70 ms rehash, and 40 ms remaining processing. If only one login duration metric is recorded, the operations team cannot tell whether the KDF or the queue accounts for most of the time.

### When KDF Does Not Run

If the account does not exist and the system does not run dummy verification, the request has no KDF verify duration. Record the login outcome in the login flow metric; do not create a synthetic 0-second KDF observation.

If the system uses dummy verification to mitigate account enumeration, that is an actual KDF job. Its duration can be measured with an allowlisted dummy profile and an appropriate internal outcome, without revealing account status through responses or broadly accessible telemetry.

## 3. Use a Monotonic Clock, Not a Wall Clock

To measure duration, use a **monotonic clock**: a clock that only moves forward and is unaffected by NTP synchronization, manual clock adjustments, or timezone changes.

In Python, use:

- **time.perf_counter_ns()** to measure intervals with high resolution.
- **time.perf_counter()** if seconds as a float are needed.

Do not use **time.time()** to compute duration because the wall clock can jump forward or backward. Wall clock time remains appropriate for timestamping events, but it is not a source for measuring elapsed time.

Example:

~~~python
from time import perf_counter_ns


started_ns = perf_counter_ns()
# Execute one verification operation.
elapsed_seconds = (perf_counter_ns() - started_ns) / 1_000_000_000
~~~

A monotonic clock does not indicate real-world calendar time. It is only used to compute elapsed intervals within the same process/clock domain.

### Measurement Rules

- Start immediately before calling the verifier.
- End immediately after the verifier returns or throws an exception.
- Measure both mismatches and execution errors; classify outcomes separately.
- Do not start the timer before waiting on a semaphore if the metric is intended to measure only the KDF.
- If queue wait needs to be measured, use a separate timer.
- Do not subtract timestamps from two different processes or two different machines.
- Use the same unit across the entire metric, preferring seconds in telemetry.
- Do not round prematurely before recording into a histogram.

## 4. Verify Time Across Algorithms

Algorithms differ in how they use CPU, RAM, and parameters. All of them should not be merged into a single latency line without scheme/profile labels.

| Algorithm | Parameters That Can Affect Duration | What to Monitor |
| --- | --- | --- |
| **Argon2id** | Memory cost m, time cost t, parallelism p, version, and implementation. | Duration, peak RSS, memory pressure, CPU throttling, and concurrency. |
| **bcrypt** | Cost factor, variant, implementation, and input limit. | Duration by cost/legacy profile, CPU, and worker saturation. |
| **scrypt** | N, r, p, max memory, and implementation. | Duration, peak memory, allocation failure, and CPU/memory bandwidth. |
| **PBKDF2** | PRF, iteration count, derived-key length, and implementation. | Duration by iteration profile and CPU saturation. |

### There Is No Single Time Threshold for All Systems

An Argon2id profile can take different amounts of time across a developer machine, a production container, different CPU quotas, or differently built libraries. Higher bcrypt cost generally makes verification slower; more PBKDF2 iterations also increase time. For scrypt, N/r/p and how the implementation schedules work affect both memory and time.

Determine the active profile according to security guidance, then benchmark on hardware and resource limits close to production. **Do not lower the KDF cost just because a dashboard reports slowness** before finding the root cause and evaluating the risk.

### Legacy Records

A credential database may simultaneously contain a new Argon2id profile, an old Argon2id profile, bcrypt, scrypt, and PBKDF2. The verifier must use the parameters stored in the validated record. Therefore, latency can exhibit multiple distribution clusters.

Tag the metric with an internal profile ID, such as `argon2id_current` or `bcrypt_legacy`. Do not put the raw PHC/MCF string or arbitrary parameters extracted from the record into labels.

## 5. Instrumentation: Measuring the Exact Verifier Boundary

The following example illustrates this with Python, the Prometheus client, and the `argon2-cffi` library. The profile ID must be classified from a validated allowlist; do not accept arbitrary labels from requests or hash records.

~~~python
from time import perf_counter_ns

from argon2 import PasswordHasher, exceptions
from prometheus_client import Histogram


VERIFY_SECONDS = Histogram(
    "auth_password_verify_duration_seconds",
    "Time spent inside the password verifier.",
    labelnames=("scheme", "profile", "outcome"),
    buckets=(
        0.01, 0.025, 0.05, 0.075, 0.1,
        0.15, 0.2, 0.3, 0.5, 0.75, 1.0, 2.0,
    ),
)

hasher = PasswordHasher()
ALLOWED_ARGON2_PROFILES = {
    "argon2id_current",
    "argon2id_legacy",
}


def verify_argon2id(
    stored_phc: str,
    candidate_password: str,
    profile_id: str,
) -> bool:
    # profile_id is classified from the validated record using an allowlist.
    if profile_id not in ALLOWED_ARGON2_PROFILES:
        raise ValueError("unsupported_profile")
    started_ns = perf_counter_ns()
    outcome = "backend_error"

    try:
        hasher.verify(stored_phc, candidate_password)
        outcome = "matched"
        return True
    except exceptions.VerifyMismatchError:
        outcome = "mismatch"
        return False
    except exceptions.InvalidHashError:
        outcome = "invalid_record"
        raise
    except exceptions.VerificationError:
        outcome = "backend_error"
        raise
    finally:
        elapsed_seconds = (
            perf_counter_ns() - started_ns
        ) / 1_000_000_000

        try:
            VERIFY_SECONDS.labels(
                scheme="argon2id",
                profile=profile_id,
                outcome=outcome,
            ).observe(elapsed_seconds)
        except Exception:
            # Telemetry failure must not replace the authentication result.
            # Report it through a separate, non-blocking health path.
            pass
~~~

### Why Use finally?

If duration is only observed on successful verification, dashboards will miss password mismatches and backend exceptions. Those branches still consume time and can signal credential stuffing, corrupted records, or infrastructure failures.

In this example, mismatch is a normal verification outcome; invalid records and backend errors are re-raised after the metric is recorded. A real application needs to map exceptions accurately for its library version and preserve the semantics of the authentication flow.

### What Must Be Hardened in Production

- Classify the profile before calling the function, using a bounded parser/allowlist.
- Never log `stored_phc`, `candidate_password`, salt, or digest.
- Only use fixed label values.
- Register the histogram once at module/process level.
- Avoid creating new metric objects per request.
- Ensure the metric exporter does not expose endpoints publicly to unauthorized users.
- Verify that metrics backend failures do not alter the authentication result.

## 6. Measuring Queue Wait and KDF Duration Separately

If the service uses a semaphore to cap KDF concurrency, requests may have to wait before starting verification. This wait time is not password hash computation time.

~~~python
from time import perf_counter_ns


def acquire_kdf_slot(semaphore, queue_wait_histogram, timeout_seconds):
    started_ns = perf_counter_ns()
    acquired = semaphore.acquire(timeout=timeout_seconds)

    elapsed_seconds = (
        perf_counter_ns() - started_ns
    ) / 1_000_000_000

    try:
        queue_wait_histogram.observe(elapsed_seconds)
    except Exception:
        # A metrics failure must not lose or leak an acquired semaphore slot.
        pass
    return acquired
~~~

A request may show:

- Low queue wait, high KDF duration: the KDF profile or CPU/memory behavior needs inspection.
- High queue wait, stable KDF duration: concurrency or traffic exceeds capacity.
- Both queue wait and KDF duration increasing together: likely resource contention or CPU throttling.
- Stable KDF duration but increasing login duration: investigate DB, MFA, session, network, or downstream services.

Do not wrap a single timer around both the semaphore and the KDF and label it as password verify duration. Doing so distorts analysis of algorithm cost.

## 7. Histograms and p50/p95/p99 Percentiles

A duration metric should use a **histogram** to preserve the distribution of observations. A histogram records observation counts into buckets, from which the telemetry system can estimate percentiles over a time window.

- **p50:** half of verifications are faster than or equal to this level.
- **p95:** approximately 95% of verifications are at or below this level.
- **p99:** approximately 99% of verifications are at or below this level; useful for tracking tail latency.
- **max:** the slowest sample in the measurement set, very sensitive to outliers and does not replace percentiles.
- **count/rate:** number of verify operations and rate at which observations occur.

For example, a p50 of 80 ms alongside a p99 of 900 ms can indicate that most requests are normal while a small subset experiences queueing, throttling, or contention.

### Buckets Must Be Based on Actual Profiles

An illustrative bucket set might span from 10 ms to 2 seconds, but that is not a default configuration for every service. Do the following:

1. Benchmark the active KDF profile on the target runtime.
2. Inspect the production baseline distribution.
3. Place denser buckets around the SLO region and where regressions must be detected.
4. Include large enough buckets to identify outliers.
5. Keep bucket structure stable for comparison over time.
6. Check observation counts and traffic before drawing conclusions from percentiles.

If buckets are too wide in the typical latency region, p95/p99 will be inaccurate. If there are too many buckets, telemetry and storage costs increase.

### Illustrative Prometheus Queries

p95 by scheme/profile:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme, profile) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

p99:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, scheme, profile) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
~~~

Verify throughput by profile:

~~~promql
sum by (scheme, profile) (
  rate(auth_password_verify_duration_seconds_count[5m])
)
~~~

These queries are examples for Prometheus classic histograms. Metric names and labels must match the actual instrumentation.

### Histogram vs. Summary

| Type | Characteristics | When Appropriate |
| --- | --- | --- |
| Histogram | Stores bucket counts; can be aggregated across multiple instances. | Usually appropriate for service-wide percentiles. |
| Summary | Can compute quantiles on the client/process. | Useful for local observation, but quantiles cannot be simply summed across replicas. |

If a service has multiple replicas, do not average or sum per-pod Summary p99 values to infer fleet-wide p99. Use histogram bucket counts and compute quantiles after aggregation.

## 8. OpenTelemetry: Use Seconds Unit and Bounded Attributes

If the system uses OpenTelemetry, create a Histogram instrument with unit `s` and document the boundary. Pseudo-code example:

~~~python
meter = meter_provider.get_meter("auth-service")

verify_duration = meter.create_histogram(
    name="auth.password.verify.duration",
    unit="s",
    description="Duration of a password verification operation",
)

verify_duration.record(
    elapsed_seconds,
    attributes={
        "auth.scheme": "argon2id",
        "auth.profile": "argon2id_current",
        "auth.outcome": "mismatch",
    },
)
~~~

Exact API names depend on the SDK and language. What matters is that attributes have low cardinality, are standardized, and contain no user data.

### Do Not Put These Fields into Attributes

- Password, password fragment, or password-derived digest.
- PHC/MCF record, salt, or pepper.
- Username, email, account ID, or phone number.
- Session ID, access/refresh token, or reset token.
- Raw IP or user-agent unless governed by a dedicated policy and purpose.
- Exception message or request body.
- Arbitrary cost parameters from unvalidated records.

Use an allowlisted profile ID instead of the raw hash string. If a specific account needs to be investigated, use a separately authorized audit workflow; do not turn account identifiers into metric labels.

## 9. Measuring by Outcome Without Revealing Identity

Verify duration can be aggregated across a small set of outcomes:

| Outcome | Meaning | Has KDF Duration? |
| --- | --- | --- |
| matched | Password matches the record. | Yes. |
| mismatch | Password does not match; KDF ran. | Yes. |
| invalid_record | Record is corrupted or invalid. | May be very short if rejected before KDF; separate parser metric recommended. |
| backend_error | KDF library/resource/backend raised an error. | Yes if the error occurred after starting the verifier. |
| capacity_rejected | No slot available or admission rejected before KDF. | No; record admission/queue metric. |
| account_not_found | No credential record and dummy KDF did not run. | No; record login flow outcome. |

Do not use username, email, or account ID as labels to see who regularly experiences slow logins. Those labels create huge cardinality and increase the risk of exposing personal data.

If the system uses dummy verification, it is a real KDF operation and can be measured using an allowlisted dummy profile. Even so, metrics must not expose account state into broadly accessible telemetry.

## 10. Separating Verify Duration from Rehash Duration

When a valid password is verified using an old profile, the application may generate a new verifier with the current profile. Such a login performs two KDF operations:

1. Verify the password using the scheme/profile in the old record.
2. Rehash the newly verified password using the current writer profile.
3. Update the credential record via a transaction or CAS.

Separate metrics should exist:

- `auth_password_verify_duration_seconds`
- `auth_password_rehash_duration_seconds`
- `auth_credential_update_duration_seconds`
- `auth_login_duration_seconds`

If rehash is folded into verify duration, the old profile may appear slower than it actually is. Conversely, if only verify is measured, dashboards may miss that rehash is increasing login latency.

### When Rehash Is Deferred

If password verification and MFA complete but rehash is deferred by policy due to capacity, record a separate migration outcome such as `rehash_deferred`. Do not record it as a verifier error or password mismatch.

If KDF verification cannot run due to backend/capacity issues or an unreachable pepper, never simulate a successful verification result. Metrics must accurately reflect the failing stage.

## 11. Comparing Production Telemetry with Benchmarks

Benchmarks answer: how fast/slow does a profile run under controlled test conditions? Production telemetry answers: what are real users experiencing under current traffic, concurrency, and infrastructure?

| Aspect | Benchmark | Production Telemetry |
| --- | --- | --- |
| Goal | Compare profiles and capacity. | Detect regressions and ongoing incidents. |
| Workload | Can fix synthetic passwords and test records. | Real traffic without collecting passwords. |
| Hardware | Must document CPU/RAM/runtime explicitly. | Reflects multiple host classes and contention. |
| Concurrency | Controlled by the test harness. | Varies with traffic and autoscaling. |
| Measurements | p50/p95/p99, throughput, RSS, CPU. | Duration histograms, queues, errors, resource metrics. |
| Limitations | Not fully representative of all production conditions. | Cannot prove root cause on its own without breakdown. |

### Repeatable Benchmark Procedure

- Run warm-up iterations so the library and runtime stabilize.
- Use synthetic passwords and synthetic credential records.
- Test each legacy and current scheme/profile.
- Keep CPU quota, memory limit, runtime, and dependency versions consistent.
- Measure single-job latency, normal load, and bursts.
- Separate verify mismatch, verify matched, and rehash.
- Record p50/p95/p99, throughput, peak RSS, CPU throttling, and errors.
- Repeat sufficiently, documenting build version and environment.
- Do not run overly heavy memory-hard profiles on shared production without capacity approval.

Do not use a benchmark number from a laptop as a production SLO.

## 12. Root Cause Analysis When Verify Is Slow

When p95/p99 rises, inspect in order to isolate the cause:

| Observation | Likely Cause to Investigate | Correlating Metrics |
| --- | --- | --- |
| Verify duration increases, queue wait stable | CPU quota, memory bandwidth, profile cost, library build. | CPU throttling, RSS, profile distribution. |
| Queue wait increases, verify duration stable | KDF concurrency cap, traffic burst, worker pool. | In-flight jobs, queue depth, admission rejection. |
| Only one profile is slow | Different legacy cost, parser, implementation, or record population. | Scheme/profile histogram. |
| Only one region is slow | Host class, node pressure, network dependency, or deployment drift. | Region/instance class, CPU/RAM, build. |
| Verify normal, login slow | DB lookup, MFA, session, downstream services. | Component durations, end-to-end latency. |
| Rehash increases, login p99 increases | Ratio of legacy records or heavier new writer profile. | Rehash count/duration, profile age. |
| Errors increase alongside duration | KDF allocation failure, malformed records, dependency errors. | Outcome counts, exception code, OOM. |
| Duration has discrete spikes | GC, noisy neighbor, autoscaling, cold start. | Runtime pauses, node metrics, deployment events. |

Do not immediately lower time/memory cost. First determine whether the latency stems from the profile, queue, CPU/RAM contention, legacy records, or dependencies outside the KDF.

## 13. Operational Dashboard for Password Verify

A useful dashboard can be organized into four rows:

**Row 1 — Latency**
- KDF verify p50/p95/p99 by scheme/profile.
- Login end-to-end p50/p95/p99.
- Queue wait p95/p99.
- Rehash duration and credential update duration.

**Row 2 — Volume and Outcome**
- Verify operations/second.
- Matched, mismatch, invalid record, and backend error rates.
- Admission rejected and queue timeout.
- Rehash needed, committed, deferred, and CAS conflict.

**Row 3 — Resources**
- CPU utilization and throttling.
- Process RSS/peak RSS and container memory working set.
- OOM/restarts.
- KDF jobs in-flight and queue depth.
- Worker/thread pool saturation.

**Row 4 — Change Context**
- Release/build version.
- KDF writer profile version.
- Proportion of legacy records by scheme/profile.
- Region and instance class.
- Timestamps of rollouts, config changes, and autoscaling.

Keep dashboards aggregated. Do not build per-account panels or display password records in exemplars/traces.

## 14. Alerting and SLOs

Alerts should be based on the authentication service's SLO and measured baseline. There is no single p95/p99 threshold right for every application.

Illustrative policy examples:

- Verify p95 exceeds the approved threshold continuously over a sufficiently long window.
- Login p99 increases alongside queue wait or CPU throttling.
- KDF admission rejections spike abnormally.
- OOM or memory allocation failures appear.
- Backend error rate rises by scheme/profile.
- Rate of deferred rehashes stays elevated for an extended period.
- A legacy profile generates higher tail latency than baseline.
- Metrics stop arriving or histogram counts drop to 0 abnormally while login traffic persists.

### Avoiding Alert Noise

- Use time windows long enough to filter out brief spikes.
- Combine latency with traffic/error/resource signals.
- Split alerts per region when needed to isolate scope.
- Never alert by username or account ID.
- Include no-data alerts for critical telemetry pipelines.
- Include runbook links and first actions for every alert.
- Never automatically downgrade KDF cost just because of a latency alert.

## 15. Timing and Security: Do Not Turn Metrics into a Leak Channel

Processing time can depend on algorithm, cost profile, cache state, CPU load, and record type. If detailed metrics are exposed publicly, an attacker may infer details about the system or account state.

Principles:

- Metrics endpoints are accessible only from authorized monitoring networks/identities.
- Do not expose per-account verify latency.
- Do not return profile IDs or internal reasons to the client.
- Keep public login failure messages generic per policy.
- Do not allow duration to distinguish existing vs. non-existing usernames in public responses.
- If using dummy verification to reduce account enumeration, control KDF budget and measure internally.
- Use constant-time comparison when the application compares derived keys itself.
- Do not expect the entire login flow to be strictly constant-time; reduce timing signals according to the threat model and avoid direct information leaks.

A KDF may take different times when records use different profiles. That is not a reason to alter parameters inside stored records. The verifier must verify according to the stored, allowlisted profile.

## 16. Sampling, Overhead, and Metric Reliability

Histogram metrics typically record one observation per verification; this volume is usually appropriate if instrumentation is lightweight. Trace sampling can be used to reduce tracing cost, but trace sampling should not be relied upon as the sole source for KDF percentiles.

- Histograms are the primary aggregated source for latency distributions.
- Traces help break down a specific request when needed, with appropriate sampling and access controls.
- Log events can record outcome/profile without needing to log every duration if histograms suffice.
- If sampling logs, never sample by password or account ID.
- Measure instrumentation overhead in benchmarks; do not serialize large objects on the hot path.
- Do not make synchronous network exporter calls on the thread executing the KDF.
- Use batch exporters/async pipelines with safe configurations.
- When the metrics backend fails, authentication must not change its outcome just because a metric failed to send.

### Cardinality Is Part of Reliability

If each account creates a separate label, the metric store can bloat and become unqueryable. Use a small, stable set of scheme/profile/outcome values; do not put raw parameters or request identifiers into labels.

## 17. Testing Instrumentation

Both timer accuracy and metric contents must be verified.

| Test | How to Verify | Expected Result |
| --- | --- | --- |
| Monotonic timer | Mock clock or measure a stub function with controlled delay. | Non-negative duration close to the delay within test tolerance. |
| Success | Verify a correct password. | One observation with `matched` outcome. |
| Mismatch | Verify an incorrect password. | One observation with `mismatch` outcome. |
| Invalid record | Supply a malformed record. | `invalid_record`/parser error outcome classified properly. |
| Backend exception | Simulate a KDF library error. | Observation recorded in `finally`; exception still handled properly. |
| Capacity reject | Deny a KDF slot. | Queue/admission metric increments; no synthetic KDF observation. |
| Queue wait | Hold semaphore in test. | Queue wait measured separately from verify duration. |
| Rehash | Old profile needs upgrade. | Verify and rehash have separate metrics. |
| CAS conflict | Concurrent credential update. | Rehash conflict metric incremented, not counted as verify mismatch. |
| Legacy profile | Verify record from old scheme. | Profile label matches allowlist. |
| Label validation | Supply profile/outcome outside allowlist. | No arbitrary new labels created. |
| Secret hygiene | Search for canary values in metrics/logs/traces. | No password, PHC, salt, pepper, or token found. |
| Multi-replica aggregation | Aggregate histograms from multiple instances. | p95/p99 computed from aggregated buckets. |
| No traffic | No verify operations. | Dashboard clearly shows no data/zero count. |
| Exporter failure | Force metrics exporter failure in test. | Authentication still follows verifier result and policy. |

Do not test timers using long sleeps in the unit suite. Use fake clocks or stubs with controllable timing; performance benchmarking is a separate test category.

## 18. Practical Scenarios

**Scenario A — Login p99 increases while KDF p99 remains stable.** Users report slow logins after adding an MFA step.

*Analysis:* KDF is not the primary cause. Compare end-to-end login with MFA duration, session lookup, and downstream latency.

**Scenario B — Argon2id verify duration increases after raising memory cost.** CPU does not rise much, but container memory pressure is high.

*Analysis:* Check the new profile, concurrency, RSS, cgroup memory, and node placement. Confirm KDF admission still enforces the cap; do not multiply memory cost by lanes for basic estimation.

**Scenario C — Queue wait rises while KDF duration stays unchanged.** Many requests wait on the semaphore during peak hours.

*Analysis:* Traffic/concurrency exceeds capacity. Check queue depth, in-flight jobs, rate limits, replicas, and node capacity; do not conclude the KDF profile is slow.

**Scenario D — Legacy bcrypt has high tail latency.** A subset of records uses an older higher cost factor than the rest.

*Analysis:* Separate profile distributions, verify records at their stored cost, and plan rehashing after successful login. Do not edit costs directly in stored records.

**Scenario E — Dashboard only records duration on correct passwords.** Wrong-password rate spikes sharply, yet KDF load does not show up.

*Analysis:* Instrumentation skips mismatches. Record duration in `finally` whenever the verifier actually runs; classify mismatches separately.

**Scenario F — Metric labels contain username.** Every login creates a new time series.

*Analysis:* High cardinality and personal data leakage. Remove username/email/account ID from labels; use profile/outcome enums.

**Scenario G — Metric records 0 ms when KDF slots are full.** The system records duration as 0 for requests that did not run verify.

*Analysis:* This is not a verification operation. Record admission rejection and queue wait; do not inject synthetic observations into the KDF histogram.

**Scenario H — Rehash increases login duration while verify dashboard stays unchanged.** Legacy users all rehash after login.

*Analysis:* This is expected behavior when metrics are properly separated. Check rehash duration, proportion of records needing upgrade, and credential update latency.

**Scenario I — One region is slower after a rollout.** Other regions remain at baseline.

*Analysis:* Compare build, CPU class, quota, memory limit, profile config, and node pressure. Do not aggregate fleet-wide immediately if isolation is needed.

**Scenario J — p99 jumps due to low traffic.** Only a few requests occurred in the 5-minute window.

*Analysis:* Percentiles from small samples are unstable. Check histogram count, widen the window, and use no-data/low-volume handling in alerts.

**Scenario K — Non-existent accounts have shorter login latency.** The system does not run a dummy KDF.

*Analysis:* May create a timing signal about account existence. Evaluate threat model, response uniformity, and controlled dummy verification; do not expose per-account timing.

**Scenario L — Metrics exporter failure causes logins to fail.** Instrumentation code throws an exception when the metrics backend is unavailable.

*Analysis:* Telemetry must fail independently per policy. Catch exporter errors in the adapter, without changing the KDF result or issuing invalid sessions.

## 19. Operational Test Matrix

| ID | Test Case | Expected Result |
| --- | --- | --- |
| VM-01 | Verify correct Argon2id password | Duration recorded with profile and `matched` outcome. |
| VM-02 | Verify wrong Argon2id password | Duration recorded with `mismatch` outcome. |
| VM-03 | Verify legacy bcrypt | Duration tagged with correct legacy profile. |
| VM-04 | Verify scrypt | Duration recorded; resource metrics tracked separately. |
| VM-05 | Verify PBKDF2 | Duration reflects iteration profile. |
| VM-06 | Malformed credential record | No synthetic duration recorded if KDF did not start; parser error tracked separately. |
| VM-07 | Backend exception after starting | Duration still observed; error classified. |
| VM-08 | KDF capacity rejection | No KDF duration observation; admission metric increments. |
| VM-09 | Controlled queue wait | Queue duration separated from verify duration. |
| VM-10 | Rehash after verify | Verify, rehash, and update have separate metrics. |
| VM-11 | Multi-replica histogram | Percentiles aggregated from bucket counts. |
| VM-12 | Low traffic | Dashboard displays count/no-data to prevent false conclusions. |
| VM-13 | Profile rollout | Before/after comparison possible by profile and build. |
| VM-14 | CPU throttling | Correlates with verify duration and queue wait. |
| VM-15 | Memory pressure/OOM | Appropriate resource alerts and runbook exist. |
| VM-16 | Mismatch burst | Duration, outcome, and rate-limit metrics reflect the load. |
| VM-17 | Account not found | Login metric recorded; no KDF observation created if KDF did not run. |
| VM-18 | Dummy verification | KDF duration recorded only when dummy KDF actually runs. |
| VM-19 | Label cardinality | No username, email, token, or raw record in labels. |
| VM-20 | Exporter outage | Authentication still adheres to verifier result and security policy. |
| VM-21 | Monotonic clock | Duration unaffected by wall-clock adjustments. |
| VM-22 | Metrics endpoint access | Accessible only by authorized monitoring identities/networks. |
| VM-23 | p95/p99 alert | Alert triggers only per approved thresholds and windows. |
| VM-24 | Secret scan | No password, PHC/MCF, salt/digest pair, pepper, or token found. |

## 20. Production Deployment Checklist

- [ ] Clearly define the boundary of password verify duration.
- [ ] Use a monotonic clock to measure elapsed time.
- [ ] Measure queue wait, credential lookup, verify, rehash, MFA, and end-to-end separately.
- [ ] Record duration for matched, mismatch, and exceptions after the verifier has started.
- [ ] Do not create synthetic KDF observations for account not found or capacity reject.
- [ ] Tag metrics with scheme/profile/outcome from a low-cardinality allowlist.
- [ ] Never put username, email, account ID, IP, token, password, PHC string, or salt in labels.
- [ ] Use histograms and buckets based on real benchmarks/SLOs.
- [ ] Aggregate histogram buckets before calculating fleet-wide percentiles.
- [ ] Read p50/p95/p99 alongside count, throughput, queue wait, and error rate.
- [ ] Measure rehash duration and credential updates separately.
- [ ] Benchmark under production-like CPU/RAM quotas, runtime, and library builds.
- [ ] Compare legacy/current profiles before and after rollout.
- [ ] Monitor CPU throttling, RSS, memory pressure, in-flight jobs, and OOMs.
- [ ] Have dashboards by region/instance class/build without exposing personal identities.
- [ ] Alert based on SLOs and baselines, not a single threshold across all KDFs.
- [ ] Account for low traffic/no-data to avoid misleading percentiles.
- [ ] Metrics exporter failures must not alter authentication results.
- [ ] Protect metrics endpoints with network/identity controls.
- [ ] Have tests covering success, mismatch, malformed record, exception, capacity reject, and rehash.
- [ ] Have a runbook distinguishing KDF slowdown, queue saturation, and downstream latency.
- [ ] Never lower work factors or modify record parameters just to make dashboards green.

## 21. Key Takeaways

**Measuring verify time must isolate the KDF operation, use a monotonic clock, and aggregate using histograms with low-cardinality scheme/profile/outcome labels.** Queue wait, database lookup, rehash, MFA, and total login duration are distinct intervals; mixing them makes it difficult for operations to pinpoint root causes when latency rises.

Monitor p50/p95/p99 alongside throughput, count, resource pressure, and error rates. Benchmark profiles in a production-like environment, but rely on telemetry to understand actual load. Never log passwords, salts, PHC/MCF records, peppers, or tokens in metrics/logs/traces; never create per-account labels. When verify is slow, check profile, queue, CPU/RAM, and downstream dependencies before considering cost changes. **The goal is to detect and explain latency while preserving the security of password verifiers.**

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, salt, pepper, and work factors.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id and KDF parameters.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters.
- Prometheus, [Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — histograms, buckets, and percentiles.
- Prometheus, [Metric types](https://prometheus.io/docs/concepts/metric_types/) — counters, gauges, histograms, and summaries.
- OpenTelemetry, [Metrics API](https://opentelemetry.io/docs/specs/otel/metrics/api/) — histogram instrument, attributes, and units.
- Python, [time — Time access and conversions](https://docs.python.org/3/library/time.html) — monotonic/performance counter clocks.
- Python, [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API for creating and verifying Argon2id hashes.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting password verifiers and authentication.
