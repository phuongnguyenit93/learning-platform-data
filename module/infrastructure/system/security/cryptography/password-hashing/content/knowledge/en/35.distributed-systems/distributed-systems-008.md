# Measuring System-Wide Latency

A single login might take only **150 ms to verify a password with Argon2id**, yet users wait **800 ms** before seeing a response. The cause can lie in networking, API gateways, verification queues, database queries, MFA checks, session stores, or contended server resources. Measuring only `hash`/`verify` execution misses most of the real experience and leads teams to optimize the wrong bottleneck.

The article **"Measuring System-Wide Latency"** belongs to the **Distributed Systems** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. We will measure from the user's perspective down through every component in the login flow, combining **distributed tracing, metrics, p95/p99, queues, monotonic clocks, concurrency bounds**, and cost measurements for **Argon2id, bcrypt, scrypt, and PBKDF2**. It also explains how to evaluate work-factor increases, hash upgrades, and anti-guessing protections without leaking secrets through observability tooling.

> **Principle:** Authentication request latency is the time along the **path to the outcome the user receives**, not just password KDF computation time. Measure **end-to-end** and **per-stage**, using statistics meaningful under distributed load; always record **failures, throttled requests, and distribution tails** rather than optimizing averages alone.

## 1. Which Latencies Must Be Measured?

Before measuring, define the **start point**, **end point**, **units**, and **request population**. The exact same system can report wildly different figures without anyone measuring inaccurately.

| Metric | Start | End | Question Answered |
| --- | --- | --- | --- |
| **User-perceived latency** | User clicks Login / submits form | UI receives response and updates state | How long does the user wait? |
| **Network / edge latency** | Request leaves browser | Gateway receives / response reaches client | Are network, TLS, or edge slow? |
| **API/server request latency** | Server receives request at defined boundary | Server finishes sending response | How long is the backend responsible? |
| **Authentication service latency** | Auth service receives request | Auth service returns result | Where inside the auth service is time spent? |
| **Repository/DB latency** | Credential query starts | Data or error received | Are credential lookups/updates slow? |
| **KDF verification latency** | Argon2id/bcrypt/scrypt/PBKDF2 call starts | Verifier finishes or throws | How long does each verification take? |
| **Queue wait** | Request enters queue / admission | Permitted to begin work | How long does it wait for CPU/RAM/workers? |
| **MFA/IdP latency** | External auth step called | Step result returned | How do external dependencies affect time? |
| **Session persistence latency** | Session creation/storage starts | Session confirmed per policy | Is the session store / DB slow? |

### 1.1. Measurement Scope Must Be Explicit

A chart labeled "Login p95 = 400 ms" remains ambiguous:

- Measured at the **browser**, gateway, or auth service?
- Does it include **MFA** or only the **password step**?
- Does it count only **successful** logins, or also wrong passwords, non-existent accounts, and `429` rejections?
- Does it include **queue time**, connection setup, and waiting for Argon2id capacity?
- Is data from **one instance** or aggregated across all regions/instances?
- Is the sampling window 5 minutes, one day, or an entire deployment?

Good metric names require **fixed semantic definitions**. Never shift start/end boundaries between releases and compare p95s as if the numbers remain comparable.

### 1.2. Different Flows Take Different Paths

Password login, registration, password change, password reset, and SSO/passkey login do not traverse the same steps.

```text
Password login:
  rate limit -> credential lookup -> KDF verify
    -> account policy -> MFA if required -> session

Registration:
  validate policy -> check breached password
    -> new KDF hash -> account/invitation creation transaction

Password change:
  re-auth with current password -> check new password
    -> new hash -> compare-and-swap -> session policy

Reset:
  verify one-time reset token -> check new password
    -> new hash -> consume token + update credential

SSO/passkey:
  identity provider / passkey protocol
    -> account linking -> session
```

Therefore define **per-flow SLIs**—or at least **standardized route/operation labels**—rather than lumping everything into one "auth latency" metric.

## 2. Mapping the End-to-End Path

A distributed web application might follow this flow:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant E as Edge / Gateway
    participant A as Auth Service
    participant R as Redis / Limiter
    participant D as Credential DB
    participant K as Password KDF
    participant M as MFA / Risk
    participant S as Session Store
    U->>E: POST /auth/login (TLS)
    E->>A: Forward / trace context
    A->>R: Check rate limit / backoff
    R-->>A: Allow / deny
    A->>D: Load credential + version
    D-->>A: Encoded hash / account state
    A->>K: Verify with stored scheme and cost
    K-->>A: Match / mismatch / error
    opt Password matched, further checks required
      A->>M: Account risk / MFA decision
      M-->>A: Result
      A->>S: Create or persist session
      S-->>A: Commit / acknowledgement
    end
    A-->>E: Authentication response
    E-->>U: HTTP response / cookie
```

Real paths also include DNS lookups, TLS handshakes, load balancers, reverse proxies, service meshes, inter-service DNS, connection pools, caches, retries, and **pre-KDF queues**. Each can affect end-to-end latency.

### 2.1. Example Login Without an MFA Step

The numbers below are **hypothetical** and strictly for analytical practice:

| Stage on Sequential Path | Illustrative Duration |
| --- | ---: |
| Browser sends request and receives response over network (round-trip combined) | 70 ms |
| Edge/gateway handling and routing | 8 ms |
| Waiting for admission/worker at auth service | 34 ms |
| Limiter check and credential DB read | 22 ms |
| Argon2id verify | 145 ms |
| Internal account/risk policy | 10 ms |
| Persist session and prepare response | 13 ms |
| Browser updates UI after response | 35 ms |
| **Total along illustrative path** | **337 ms** |

Here, measuring Argon2id alone reports **145 ms**, while users wait **337 ms**. Nor does the system automatically need to shrink 145 ms: the **34 ms queue wait** can spike sharply under overload and impact p99 far more.

**Measurement note:** this table folds two-way networking into one row while assuming steps convert into a **non-overlapping sequential path** so addition makes sense. In real tracing, inspect parent–child relationships, parallel steps, and the true **critical path**.

## 3. Critical Path: Do Not Sum Every Span

In distributed systems, operations often run **in parallel**. Summing child span durations can **exceed** how long the user actually waited.

Suppose after credential lookup, the service runs two steps concurrently:

```text
                          ┌── Verify Argon2id: 160 ms ──┐
DB lookup: 20 ms ─────────┤                             ├── Session: 12 ms
                          └── Risk service: 90 ms ───────┘

Total elapsed after lookup (ignoring overhead):
  20 + max(160, 90) + 12 = 192 ms

Wrong if summed:
  20 + 160 + 90 + 12 = 282 ms
```

The **critical path** is the chain of work determining when the request finishes. Spans off the critical path still consume CPU/RAM and cause resource contention, yet adding all durations together causes **double counting**.

### 3.1. Three Types of Time Often Conflated

1. **Wall-clock elapsed:** real time elapsed from start to finish of an operation.
2. **CPU time:** total CPU execution time; can be lower than wall-clock when waiting on I/O, or higher across multiple threads.
3. **Cumulative service time:** sum of child span durations; can exceed end-to-end time due to overlap, nesting, or concurrency.

To answer "how long did the user wait?", use **elapsed time at the boundary**. To analyze "how much CPU/RAM was used?", use dedicated resource metrics. To pinpoint causes, combine **trace spans + queueing + resource metrics**.

## 4. Which Clock Should Measure?

### 4.1. In-Process Durations: Use a Monotonic Clock

Never subtract two wall-clock system timestamps to measure durations:

```python
# Do not use for benchmarking elapsed time:
duration = time.time() - started_at_wall_clock
```

Wall-clock time can jump due to NTP adjustments, time-setting changes, or system step adjustments. Measure in-process intervals with a **monotonic clock** such as Python's `time.perf_counter_ns()` or `time.monotonic_ns()`.

```python
import time

start_ns = time.perf_counter_ns()
try:
    # call_password_verifier(...)  # Illustrates measurement placement only.
    pass
finally:
    elapsed_seconds = (
        time.perf_counter_ns() - start_ns
    ) / 1_000_000_000
```

`elapsed_seconds` measures duration; wall-clock timestamps remain useful to log **when an event happened**, not as the primary source for local processing durations.

### 4.2. Cross-Host Tracing and Clock Skew

Two services on two hosts can have skewed clocks. Comparing start/end timestamps across **two hosts** can make a child trace appear to start **before** its parent or yield negative network latency.

Mitigations:

- Use monotonic clocks to compute **durations inside each process**.
- Synchronize host clocks operationally so trace timelines align better.
- Remember **monotonic clocks on two processes/hosts share no common epoch**; never subtract values across hosts.
- Record trace context / correlation IDs rather than computing network latency from timestamps on different hosts.
- To measure RTT, place timers on one side of the call covering the **full request–response**.

Monitor clock skew; **never** "fix" span durations by adding uncalibrated manual offsets.

## 5. Instrumentation: Spans Per Stage, Metrics for All Traffic

Systems typically need all of these together:

- **Metrics:** aggregatable across requests for SLI/SLO tracking and alerting.
- **Distributed traces:** span trees for specific requests to debug critical-path causes.
- **Logs / audit events:** internal outcomes, errors, and business events scrubbed of sensitive data.
- **Resource telemetry:** CPU, RAM, in-flight KDFs, queue depths, and pool saturation.

Never pick "metrics only" or "tracing only". Metrics show problems **happening system-wide**; traces explain **why** a class of requests is slow.

### 5.1. Suggested Stage Names

```text
auth.login.total
auth.login.rate_limit
auth.login.credential_lookup
auth.login.kdf_queue_wait
auth.login.password_verify
auth.login.account_policy
auth.login.mfa_or_risk
auth.login.session_commit
auth.login.rehash_after_match
auth.login.rehash_cas
```

You do not need these exact names; what matters is **bounded, consistent, semantically clear names**. Never embed `verify_alice@example.com`, passwords, encoded hashes, or reset tokens into span names or attributes.

### 5.2. Python: Measuring Stages With `perf_counter_ns`

This example is a **test-friendly helper**. Framework-agnostic, its `observe_seconds` callback can record durations into an application-level histogram.

```python
from contextlib import contextmanager
from time import perf_counter_ns
from typing import Callable, Iterator


ALLOWED_STAGES = frozenset({
    "rate_limit",
    "credential_lookup",
    "kdf_queue_wait",
    "password_verify",
    "account_policy",
    "session_commit",
    "rehash_after_match",
    "rehash_cas",
})


@contextmanager
def measure_stage(
    stage: str,
    observe_seconds: Callable[[str, float], None],
) -> Iterator[None]:
    if stage not in ALLOWED_STAGES:
        raise ValueError("Unsupported telemetry stage")
    started = perf_counter_ns()
    try:
        yield
    finally:
        duration_seconds = (perf_counter_ns() - started) / 1e9
        observe_seconds(stage, duration_seconds)


# Fake collector for learning, containing no passwords or account IDs.
measured: list[tuple[str, float]] = []

with measure_stage(
    "credential_lookup",
    lambda label, seconds: measured.append((label, seconds)),
):
    fake_database_lookup = {"scheme": "argon2id"}  # Synthetic data.

assert measured[0][0] == "credential_lookup"
assert measured[0][1] >= 0
```

The `finally` block ensures duration is recorded even when operations **raise exceptions**. Production should also classify **outcomes/error categories** into a bounded enum without logging full exceptions containing passwords, hashes, or SQL parameters. If the telemetry backend fails, authentication must not accidentally alter outcomes because a helper threw an exception; observability adapters need their own error contract.

### 5.3. Wrapping Scopes Accurately

Pseudocode example:

```text
start total_request_timer
  record rate_limit timer
  read credential with DB timer
  wait for KDF permit with queue_wait timer
  verify encoded hash with password_verify timer
  classify result
  on MATCH:
      account/MFA timers
      optionally rehash timer + CAS timer
      session_commit timer
end total_request_timer
```

If `password_verify` includes semaphore wait time, it no longer measures **pure KDF** time. Start the computation timer **after acquiring the permit**, and track **queue wait separately**. Always measure total user wait as well so stage breakdowns never obscure end-to-end latency.

## 6. Distributed Tracing: Connecting Services Without Leaking Secrets

A request can cross edge, auth service, Redis, database, IdP, and session stores. **Trace IDs and span IDs** connect work across services; standard propagation headers like `traceparent` can follow organization-approved tracing configs.

### 6.1. An Illustrative Trace

```text
Trace: <opaque-trace-id>

POST /auth/login                     420 ms
├── edge.forward                      12 ms
└── auth.login                       396 ms
    ├── limiter.read                    5 ms
    ├── credentials.lookup             24 ms
    ├── kdf.admission_wait             85 ms
    ├── password.verify              170 ms
    ├── account.policy                14 ms
    ├── session.persist               18 ms
    └── remaining time:
        application scheduling, marshaling, transport ...
```

Numbers above are illustrative and do not sum to 420 ms due to boundaries/overhead and potential overlapping spans. They frame hypotheses: **85 ms queue wait** may deserve operational priority before shrinking Argon2id from 170 ms to 130 ms.

### 6.2. Context Configuration and Sampling

- Propagate standard trace contexts across services with **fixed span names** and normalized routes like `/auth/login`.
- Parse/trust context strictly at **trust boundaries** per policy; never treat client-supplied trace headers as identity or authorization proofs.
- Record **metric histograms for every request** where feasible; tracing may sample due to storage costs.
- With sampled tracing, consider tail-based/policy sampling of **slow, errored, or rejected requests** without exposing sensitive fields.
- Never infer cluster p99 from an **unrepresentative** trace sample.

One slow trace only proves **that single request was slow**; it does not prove 20% of users are slow. Cross-check against histograms and traffic volume.

### 6.3. Securing Login Telemetry

**Never** attach these fields to spans, logs, or metrics:

- Current/new passwords, confirmation passwords, temporary passwords.
- Encoded hashes, raw digests, salts/pepper, or HMAC secrets.
- Reset/activation tokens, session cookies, authorization headers, refresh tokens.
- Full `POST /auth/login` bodies, query strings containing tokens, SQL bind parameters.
- Emails/usernames, full IPs, or device fingerprints as **metric labels**.

Controlled attributes that can be useful:

```json
{
  "operation": "auth.login",
  "outcome_class": "credential_mismatch",
  "scheme": "argon2id",
  "cost_profile": "approved-v2",
  "region": "example-region",
  "kdf_queue_bucket": "50-99ms"
}
```

This is **synthetic** data. Allow only labels from bounded lists. For account-specific investigations, use separate access-controlled audit logs with strict retention; never turn account identifiers into high-cardinality metric labels.

## 7. Percentiles: Why p95/p99 Matter More Than Averages

Latency is a **distribution**, not a single number. Users across networks, accounts with differing hash costs, and overloaded server windows experience very different speeds.

Suppose 100 logins occur:

- 95 take ~200 ms.
- 4 take ~800 ms.
- 1 takes 4,000 ms.

An average hides that **4-second** request and conceals what tail users experienced. Inspect at least **median (p50)**, **p95**, and **p99**, alongside **error rates and throughput**.

| Measure | Interpretation | Limitation |
| --- | --- | --- |
| **p50** | Half of observations are at or below this value | Hides tail latency |
| **p95** | 95% of observations are at or below this value | Slowest 5% can still be severely slow |
| **p99** | 99% of observations are at or below this value | Needs sufficient sample size; sensitive to load and sampling |
| **Mean** | Total duration divided by count | Masks long tails |
| **Max** | Slowest observation | Outlier-sensitive, noisy |
| **Error rate** | Share of requests failing per definition | Low latency with high errors is not success |
| **Throughput** | Requests completed per second | Must read alongside queues, saturation, and error rates |

### 7.1. Percentiles Depend on the Observed Population

**p95 of successful logins** differs from **p95 of all login requests**. Limiter-rejected requests fail fast; mixing lots of `429`s into one chart can make overall p95 **look better** while legitimate users struggle to log in.

Group by **outcome class** (success, mismatch, rate-limited, infra-error), **route, region, and cost profile** under bounded labels. Keep a global total metric too so odd requests never go unseen.

### 7.2. Never Average Percentiles

Suppose instance A handles 10 requests with p95 = 200 ms, while instance B handles 10,000 requests with p95 = 600 ms. Calculating:

```text
(200 + 600) / 2 = 400 ms
```

**is not the cluster-wide p95**. Percentiles are neither additive nor averageable like counts and sums. To aggregate across instances, merge **histogram buckets or mergeable distribution summaries** and compute percentiles over the combined distribution, accounting for estimation error.

### 7.3. Choose Sensible Histogram Buckets

A histogram measuring latency in **seconds** might use illustrative boundaries:

```text
0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8, 1.5, 3, 5, +Inf seconds
```

If most logins take 300–500 ms, a histogram having only `0.1` and `10` second buckets **cannot resolve** slowdowns around the SLO target. Tailor buckets to actual distributions and critical thresholds without creating too many high-cardinality histograms.

### 7.4. Prometheus: Cluster-Wide p95

Suppose the app exports a **classic histogram** `auth_login_duration_seconds_bucket` with an `outcome_class` label and bounded labels.

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(auth_login_duration_seconds_bucket{
      outcome_class="success"
    }[5m])
  )
)
```

In classic histograms, `le` marks bucket upper bounds; `sum by (le)` merges buckets across all instances before computing the quantile. Output is in **seconds** and represents a **bucket-interpolated estimate**, not an exact per-request quantile.

To chart by region, preserve the `region` label:

```promql
histogram_quantile(
  0.99,
  sum by (region, le) (
    rate(auth_login_duration_seconds_bucket{
      outcome_class="success"
    }[5m])
  )
)
```

Never compute `avg(auth_login_p95_by_instance)` to approximate global p95. With native histograms or other telemetry systems, aggregation syntax differs; the principle stays **merge distributions, never average percentiles**.

## 8. Defining SLIs/SLOs for Login

A **Service Level Indicator (SLI)** measures service behavior. A **Service Level Objective (SLO)** sets a target for an SLI over a time window.

**Illustrative** example, not a universal standard:

> Over 30 days, at least 99% of policy-eligible password login requests **admitted by the system** and completing successfully receive an API response within 800 ms, measured at the gateway.

The `800 ms` threshold, `99%` target, and 30-day window are learning examples only; measure baselines before committing.

### 8.1. Define Denominators and Exclusions

A well-defined SLO answers:

- Which requests enter the **denominator**?
- Are multi-step MFA logins measured as **one workflow** or **separate requests**?
- Are `401` wrong passwords, `429` limiter blocks, and `503` infra errors tracked separately?
- Are aborted/timed-out requests recorded or dropped from metrics?
- Do timers start at the browser, edge, or service?
- How are synthetic, bot, and real production traffic classified?

Never silently **exclude slow or failed requests from the denominator**. Returning `503` in 10 ms does not make a good login experience just because p95 latency looks low.

### 8.2. Pair SLIs Together

| SLI | Meaning |
| --- | --- |
| **Latency SLI** | Share of requests finishing within time target |
| **Availability / correctness SLI** | Share of eligible operations served properly without infra errors |
| **Authentication outcome metrics** | Success, wrong password, rate-limited, MFA required |
| **Capacity SLI** | KDF queue wait, in-flight runs, overload rejections |
| **User journey SLI** | Total duration across multi-step flows like MFA/reset |

Never use latency alone. Under overload, admission controllers reject quickly; watch **rejection rates** alongside **wait times**.

## 9. Queuing, Concurrency, and Tail Latency

Password KDFs are intentionally resource-heavy. As request arrival approaches capacity, queue waits climb sharply even while **individual KDF execution times stay constant**.

### 9.1. Distinguish Queue Wait From Service Time

```text
Request arrives
    |
    v
Admission / semaphore
    |---- queue wait:  120 ms
    v
CPU/RAM running Argon2id
    |---- KDF time:    180 ms
    v
Verification result

Subtotal for this segment: 300 ms
```

If dashboards plot only **180 ms** KDF time, they miss the **120 ms permit wait**. As traffic rises, queue wait can jump from 10 to 300 ms while KDF time stays near 180 ms.

### 9.2. Little's Law for Estimating In-Flight Load

In steady state, Little's law states:

\[
L=\lambda W.
\]

Where:

- `L`: average number of items inside the defined **system**.
- `λ`: average steady-state arrival/completion rate.
- `W`: average time each item spends in that system.

Hypothetical example: an auth service receives a steady **40 requests/sec**, each spending an average **0.25 seconds** in a segment:

\[
L = 40\times0.25=10.
\]

On average, roughly **10 requests** sit concurrently in that segment—**which is not a guarantee that peak concurrency stops at 10**. Under bursty traffic, p99 and backlogs can be far larger; measure real distributions/peaks before sizing pools or semaphores.

### 9.3. RAM Footprint of Argon2id and scrypt

Suppose an illustrative Argon2id config sets `memory_cost = 65536 KiB`, or **64 MiB** working memory per hash. With **20** concurrent runs:

\[
20\times64\,\text{MiB}=1280\,\text{MiB}\approx1.25\,\text{GiB}.
\]

This figure **excludes** runtime, buffers, DB clients, HTTP workers, and overhead. Argon2id `parallelism=p` does not automatically multiply total memory cost by `p`; follow the exact parameter/library semantics in use.

Scrypt also scales memory by `N` and `r`, with `p` affecting work and execution. Bcrypt/PBKDF2 lean more CPU-bound yet still queue under saturation. Benchmark every algorithm **on target hardware at real concurrency**.

### 9.4. Throttle With Admission Control, Not `sleep`

Sound designs typically combine:

- **Rate limiters** by actor/account/source to curb online guessing.
- **Capped backoff** stored via deadlines, never tying up HTTP workers with `sleep`.
- **Semaphores / admission control** capping active KDF executions.
- **Bounded queues** with timeouts or controlled rejections upon saturation.
- **Observability** dedicated to queue depth, wait times, in-flight KDFs, memory, and rejections.

Never push plaintext passwords into a durable message broker queue to "process later", as that turns user secrets into stored and relayed messages across systems unnecessarily. If requests exceed budget, return an appropriate response and ask users to retry over protected flows.

## 10. Argon2id, bcrypt, scrypt, and PBKDF2 Latency: Measure the Right Operation

Password KDFs exist to raise **offline guessing cost**, so server latency is part of the security trade-off. Never compare algorithms with a single isolated benchmark.

| Algorithm | Parameters to Track per Profile | Primary Cost | Separate in Telemetry |
| --- | --- | --- | --- |
| **Argon2id** | `m/t/p`, version, hash/salt length | RAM + CPU, memory-hard | Queue, KDF duration, RAM, concurrency |
| **scrypt** | `N/r/p`, `dklen` | RAM + CPU, memory-hard | Queue, memory limits, derived-key duration |
| **bcrypt** | Cost, prefix/version | Mostly CPU; input byte limit in many implementations | CPU/KDF duration, >72-byte behavior |
| **PBKDF2-HMAC** | PRF, iterations, digest length | Mostly CPU | Derivation duration, CPU saturation |

### 10.1. Hash Creation and Verification Can Have Different Distributions

`hash_new` uses **current parameters** and generates a fresh salt. `verify_existing` uses **stored per-record parameters**, so in the same minute:

- An older Argon2id account verifies under profile `v1`.
- A newer account verifies under profile `v2`.
- A legacy account runs bcrypt or PBKDF2.
- A successful login may also add a **rehash** post-verify.

Therefore never look at a single cluster-wide p95 and conclude "new Argon2id is too slow". Break down by **named bounded cost profile**, operation type, concurrency, RAM/CPU, and legacy account share.

### 10.2. Validate Cost Metadata Before Verification

A stored Argon2id hash can declare abnormal `m/t/p` if the DB is corrupted or tampered with. Never let verifiers blindly execute arbitrary parameters. Enforce **parsers/allowlists/cost bounds** pre-KDF; otherwise one record with a massive memory cost can DoS a node.

Classify outcomes distinctly:

- `MISMATCH`: password did not match during valid verification.
- `INVALID_HASH` / `UNSUPPORTED_SCHEME`: cannot verify this format/scheme.
- `KDF_RESOURCE_ERROR`: failed to allocate or execute within resource limits.
- `CREDENTIAL_STORE_UNAVAILABLE`: DB/credential store failed.

Never collapse all failures into "password incorrect". Abnormally fast or slow infra errors must be tracked separately to avoid skewing SLIs and triggering false lockouts.

## 11. Rehash-on-Login and Its Impact on p95/p99

When migrating from an older profile to a newer one, a valid login may run:

```text
Verify password against old hash     140 ms
Check policy needs_rehash              1 ms
Rehash with new Argon2id profile     230 ms
CAS update DB                         12 ms
                                    -------
Upgrade overhead                     243 ms
Total two KDFs + CAS                 383 ms
```

Numbers are **illustrative only**. Because the share of accounts needing rehash changes over time, p95 can spike **right after enabling a new policy**, then taper down as accounts migrate. Without splitting traces by `rehash_needed` or `cost_profile`, operations may mistake a **normal migration wave** for a network outage.

### 11.1. Checking Upgrade Need Differs From Performing It

A library's `check_needs_rehash` merely checks whether parameters **differ from current config**, without proving the old profile is weaker. Application policy must decide whether **to upgrade or keep**, preventing downgrades of stronger records.

Rehash only from the **just-verified `MATCH` plaintext password**; never re-hash the old encoded hash. Write the new hash with **compare-and-swap** on `credential_version` / old hash so it never overwrites concurrent changes/resets.

### 11.2. Observe Rehashes Separately

Suggested separate metrics:

```text
auth_password_verify_duration_seconds
auth_password_rehash_duration_seconds
auth_password_rehash_cas_duration_seconds
auth_password_rehash_needed_total
auth_password_rehash_outcome_total{outcome="success|conflict|error"}
```

Keep counter labels **bounded**, never attaching account IDs. Still monitor **total login latency**, since prettier verify charts do not help users waiting on rehashes.

### 11.3. Never "Push Passwords to a Queue to Hash Later"

Because rehashes cost resources, someone often suggests enqueueing plaintext passwords for background workers. **Do not do this**: durable queues/logs/buses create hard-to-control plaintext copies.

Policy-compliant alternatives:

- Rehash **in-request** when RAM/CPU budget permits, with CAS.
- Cap concurrent rehashes or roll out gradually by percentage.
- When budget is tight, **leave the old hash** within acceptable limits and retry on a future valid login.
- If an old hash **is no longer permitted**, guide the user through an authenticated reset/password-change flow per policy.

Avoid infinite KDF retries on resource errors; track rehash errors separately from mismatches.

## 12. Network, Multi-Region, and Dependency Latency

In distributed systems, geography and network paths create sharp differences across user populations.

### 12.1. Network Segments to Inspect

| Path | Typical Issues | How to Measure |
| --- | --- | --- |
| Browser ↔ edge | RTT, packet loss, TLS handshake, cellular networks | Browser Navigation/Resource Timing and controlled synthetic tests |
| Edge ↔ auth service | Cross-region routing, load balancers, service mesh | Gateway spans, upstream latency, route/region labels |
| Auth ↔ credential DB | Connection pools, cross-AZ/region hops, replica lag | DB spans, pool wait, server-side query latency |
| Auth ↔ Redis/limiter | Extra round-trips, timeouts, cluster failovers | Limiter duration, error rates, pool saturation |
| Auth ↔ MFA/IdP | External services, network, retries | Dedicated dependency spans, timeout budgets |
| Auth ↔ session store | Slow commits, quorums, failovers | Commit latency, contention, store health |

### 12.2. Never Optimize Latency by Dropping Credential Consistency

Reading hashes from a nearby cache or replica may be fast or slow depending on topology. Yet after a **password change/reset**, lagging copies can keep matching the old hash. Treating a `MATCH` against a stale hash as sufficient for issuing a session is an **authentication security flaw**, not just performance tuning.

Evaluate carefully:

- Which data source is **fresh** enough for credential verification?
- Is `credential_version` checked at session issuance?
- How are old sessions revoked on password reset/change?
- Does rehash CAS on the primary catch concurrent credential edits?
- Do timeouts/partitions **fail closed** or silently fall back to stale copies?

Never cache **"password valid" outcomes or plaintext passwords** to shave KDF latency. Speeding up while sacrificing credential freshness is not a valid optimization.

### 12.3. Reading Near Users Does Not Mean Writing Locally

Geo-distributing services reduces RTT, while credential updates demand consistency. Separating **read paths** and **write authorities** requires explicit architecture handling conflicts/resets and tracking commit latency. Performance SLOs must pair with **never accepting revoked passwords** per policy.

## 13. Retries, Timeouts, and Deadline Propagation

A login request can multiply across stacked retry layers:

```text
Browser retries 2×
  × Gateway retries 2×
  × Auth DB client retries 3×
  = many downstream calls generated
```

Do not treat that multiplication literally for every scenario, yet it illustrates how **retry amplification** causes load explosions.

### 13.1. Timeout Budgets

Rather than letting every service wait multiple seconds independently, define an **overall deadline** and sub-budgets for dependencies.

```text
Overall auth request budget (example): 1.2 s
  - limiter/database: dedicated deadline
  - KDF: bounded admission + execution budget
  - risk/MFA: policy timeout
  - session commit: timeout and result confirmation
```

**Never mechanically add all maximum timeouts**; requests contain parallel branches and overhead. Propagate deadlines while remembering that a native KDF call **may not cancel instantaneously** when an HTTP client disconnects. Track concurrency and in-flight work lingering past cancellation.

### 13.2. Retrying When Commit Outcome Is Unknown

During password change/reset, a transaction may **COMMIT** even though the app never got the ACK. Never blindly retry and count success twice; use **idempotency / operation IDs** or reconciliation mechanisms. For rehash-on-login, CAS on hash/version stops delayed writes from overwriting newer credentials.

### 13.3. Fast Responses Must Not Replace Wrong Answers

When DB or KDF fails, **never** do:

```python
# WRONG PATTERN: "fail open" to keep latency low.
try:
    valid = verify_password(...)
except Exception:
    valid = True
```

Similarly, never treat KDF failures as password mismatches driving backoff, or hash with SHA-256 to hit an SLO. When reliable verification is impossible, **fail closed**, classify operational errors, and recover per policy.

## 14. Meaningful Load Testing and Benchmarking

Running one Argon2id loop on a laptop reveals almost nothing about end-to-end cluster latency.

### 14.1. Recommended Test Matrix

| Test Dimension | Variants to Include |
| --- | --- |
| **Outcome** | Success, mismatch, non-existent account, `429`, DB/KDF error |
| **Hash scheme/profile** | Old/new Argon2id, legacy bcrypt/scrypt/PBKDF2 |
| **Rehash** | None needed, upgrade needed, CAS success/conflict |
| **Traffic** | Steady, ramp-up, short bursts, distributed across accounts/sources |
| **Concurrency** | Below cap, near RAM/CPU budget, overloaded |
| **Region** | Local AZ, cross-AZ, cross-region, high-RTT clients |
| **Dependency** | Slow DB pool, Redis timeout, slow IdP, session store error |
| **Account state** | Active, pending, disabled, MFA required |
| **Input** | Short/long valid passwords, Unicode, oversized request bodies |
| **Rollout** | 0% new policy, canary, ramp-up, rollback |

### 14.2. Closed-Loop Testing and Coordinated Omission

If a load generator sends a new request only **after the prior one finishes**, slowing servers cause it to **slow its sending rate**. Results appear artificially rosy during backlogs—a classic **coordinated omission** distortion.

Generate load using **target arrival rates** in controlled tests while recording **queued, timed-out, dropped, and rejected requests**—not merely the requests lucky enough to complete.

### 14.3. Establish Baselines Before Changing Hash Parameters

Before raising work factors:

1. Measure baseline end-to-end and KDF p50/p95/p99 per active profile.
2. Measure peak RSS, CPU utilization, in-flight KDFs, and queue waits.
3. Test the new profile under **realistic traffic mixes** and load.
4. Estimate how many accounts will trigger rehash-on-login initially.
5. Size memory budgets **per instance**, not just cluster-wide.
6. Canary rollout while watching **latency, error rates, admission rejections, and session correctness**.

"Faster KDF" alone does not prove safer systems, nor does "slower KDF" automatically prove optimal costs. Balance **offline attack cost and online performance** together.

### 14.4. Never Load-Test Real Accounts

Use **synthetic** accounts and passwords in authorized test environments. Never feed production passwords, real hashes, live reset tokens, or sensitive request logs into benchmark tools. Isolate tests so customer traffic is unaffected.

## 15. Practical Walkthrough: Reading a Latency Report and Finding the Bottleneck

Suppose monitoring reports (**synthetic** data):

| Metric | Before Rollout | After Rollout | Initial Observation |
| --- | ---: | ---: | --- |
| Login API p50 | 280 ms | 310 ms | Slight rise |
| Login API p95 | 510 ms | 920 ms | Exceeds illustrative threshold |
| Login API p99 | 830 ms | 1,900 ms | Sharp tail growth |
| Password verify p95 | 240 ms | 250 ms | Nearly unchanged |
| KDF queue wait p95 | 25 ms | 410 ms | Huge jump |
| Rehash p95 | 0 ms / inactive | 340 ms when needed | Added KDF on valid logins |
| Peak RAM per instance | 65% | 94% | Near limit |
| Auth service `503`s | 0.1% | 1.8% | Availability degraded |

**Analysis:** verify time barely changed, yet `rehash-on-login` increased KDF invocations and memory pressure, driving up **queue wait** and `503`s. Simply lowering Argon2id time cost would weaken password storage without fixing the true cause: **too many concurrent operations**.

### 15.1. Appropriate Actions

1. Separate `password_verify`, `password_rehash`, `kdf_queue_wait`, and `total_login` on dashboards.
2. Measure concurrent KDFs and RAM per instance; tune admission/semaphores.
3. Rate-limit/budget rehash rollouts separately so they do not starve verification.
4. Check whether autoscaling triggers on CPU when the true bottleneck is RAM/queues.
5. Read latency SLOs **alongside error rates**, never treating fast `503`s as improvements.
6. If DB/Redis/routing lags, fix the slow dependency instead of changing the KDF.

### 15.2. What Observations Show vs. What Remains Unproven

These figures **support the hypothesis** of KDF saturation, yet do not prove rehashes alone caused every issue. Correlate rollout timestamps, request rates, concurrency, per-worker memory, slow traces, and controlled canary/rollback runs.

Never tune security parameters from a single one-hour p95 chart—it could reflect a botnet burst or regional network fault.

## 16. Privacy and Side Channels When Publishing Latency

An authentication system can inadvertently leak:

- Whether an account **exists** if real accounts run KDF while fake ones return instantly.
- An account's **hash scheme/cost** via timing differences.
- Whether an account is **rate-limited** via statuses, headers, or wait times.
- MFA or activation status via messages and redirects.
- Internal details in traces/error responses.

### 16.1. Do Not Fix This by Turning Off All Metrics

Metrics and traces are vital operational tools; the issue is **access boundaries and content**. Keep labels low-cardinality, strip secrets, and enforce dashboard permissions, retention, and redaction.

### 16.2. Reducing Account Enumeration on Public Paths

On login, public responses for unknown usernames and mismatched passwords must avoid exploitable differences. Some systems consider **dummy KDF verification** on fake hashes to narrow timing gaps, yet fake hashes **consume real RAM** and invite DoS; pair them with limiters/admission and side-channel testing per threat model.

Over the Internet, perfect constant-time responses across all requests are unattainable. The goal is **preventing clear, exploitable oracles**, alongside all other defensive layers.

### 16.3. Never Expose Per-Account Latency Details in Responses

Returning `"argon2_verify_ms": 157` or `"hash_policy": "old_bcrypt"` to unauthenticated clients leaks valuable metadata to adversaries. Keep detailed timings in internal telemetry; public responses should convey only appropriate business state and safe retry guidance.

## 17. Common Latency Measurement Mistakes

| Mistake | Why Misleading or Risky | Remedy |
| --- | --- | --- |
| Measuring only `verify(password)` | Misses network/DB/queue/session/MFA | Measure end-to-end and split stages |
| Summing all child spans | Double counting from overlaps | Analyze critical path and dependencies |
| Using `time.time()` for durations | Wall clock can jump | Use in-process monotonic clocks |
| Subtracting timestamps from two hosts | Clock skew corrupts results | Measure RTT one-sided; sync clocks for traces |
| Watching only mean latency | Hides p95/p99 and multimodal curves | Track p50/p95/p99 + error rate |
| Averaging pod p95s | Does not yield global percentiles | Merge histograms before computing quantiles |
| Measuring only successful logins | Ignores timeouts, `429`, `503` | Define denominator clearly; split by outcome |
| Using sampled traces as primary stats | Sampling bias | Full-traffic histograms; traces for investigation |
| Conflating queue wait with KDF time | Targets wrong bottleneck | Separate timers pre- and post-permit |
| Benchmarking KDF without concurrency | Misses RAM/CPU contention | Test across loads and track resources |
| Ignoring rehash after MATCH | Unexplained p99 spikes during migration | Dedicated rehash spans/metrics |
| Autoscaling on CPU alone | Memory-hard KDFs bottleneck on RAM | Track RAM, queues, in-flight jobs |
| Closed-loop load tests only | Hides coordinated omission | Drive fixed arrival rates; record timeouts/drops |
| Unbounded retries without deadlines | Request amplification | Retry budgets, timeouts, idempotency |
| Attaching usernames/passwords/hashes to spans | Secret leaks in observability | Redaction and bounded labels |
| Switching to plain SHA-256 for speed | Weakens offline storage | Keep password KDFs; manage capacity |
| Caching verification outcomes or reading stale replicas | Accepts revoked credentials | Enforce freshness/versions and sessions |

## 18. System-Wide Latency Test Matrix

No single test proves SLO compliance. Combine functional, load, fault-injection, and observability tests.

| Scenario | Latency / Telemetry Expectation | Security Expectation |
| --- | --- | --- |
| Valid login, no MFA | End-to-end, DB, KDF, session spans complete | Policy-compliant session issued |
| Wrong password | Dedicated verify duration and mismatch counter | No session; proper backoff |
| Non-existent username | Internal outcome tracked, timing checked | No obvious enumeration oracle |
| Throttled `429` by limiter | Rejection duration measured, dedicated counter | Unnecessary KDF skipped |
| Saturated KDF queue | Queue wait and rejections spike and alert | Concurrency capped, no weak hashing |
| Old Argon2id hash needing rehash | Separate verify and rehash spans | Rehash only post-MATCH, with CAS |
| Concurrent rehash and reset | CAS conflict recorded | Newer password never overwritten |
| DB timeout | Error rate and DB span reflect fault | Never marked wrong password or issued session |
| Redis/limiter outage | Dependency alert + failure-policy metrics | Rate limits not accidentally wiped |
| Legacy scrypt/PBKDF2/bcrypt | Latency distribution segmented by profile | Verified with stored old salt/cost |
| Abnormal PHC cost | Rejected before costly KDF | No OOM from tampered metadata |
| Distant client region | Browser RTT and gateway traces show difference | No skipped checks to save RTT |
| Session store replica lag | Latency and correctness faults detected | Revoked credentials never accepted |
| Client cancels mid-KDF | In-flight tracking does not leak | No unbounded lingering work post-cancel |
| 1% trace sampling | Percentile histograms stay representative | Traces free of secrets |
| New parameter rollout | Shifts in p95/p99, RAM, rejects, rehashes observed | Compatible canary/rollback |
| High burst / arrival rate | Timeouts, drops, queues recorded | Backpressure / fail-closed when unverifiable |

### 18.1. Testing Stage Measurement Logic

```python
def test_stage_observer_records_duration_on_failure() -> None:
    measurements = []

    try:
        with measure_stage(
            "password_verify",
            lambda name, duration: measurements.append(
                (name, duration)
            ),
        ):
            raise RuntimeError("simulated verifier failure")
    except RuntimeError:
        pass

    assert len(measurements) == 1
    assert measurements[0][0] == "password_verify"
    assert measurements[0][1] >= 0
```

This simulates an error without running a real password KDF. In integration, verify telemetry neither leaks passwords nor alters auth outcomes if collectors fail.

### 18.2. Testing the Full Pipeline

```text
GIVEN a cluster with multiple auth instances and shared Redis/DB
AND a workload mix of valid, invalid, and rehash logins at known arrival rates
WHEN concurrency rises to KDF admission thresholds
THEN end-to-end metrics include slow, timed-out, and 429 requests
AND queue wait is tracked separately from KDF execution
AND global p95/p99 comes from merged histograms, never averaged pod p95s
AND RAM/in-flight KDFs stay within approved budgets
AND zero passwords, hashes, or tokens appear in logs/traces
```

Run integration tests in authorized environments using synthetic accounts and passwords. Scope fault injections so customer systems remain unaffected.

## 19. Case Studies

### Scenario A: "Argon2id Is Only 150 ms, Yet Login Takes 2 Seconds"

Backend engineers benchmarked Argon2id at 150 ms and assume the dashboard showing login p99 = 2 s must be wrong.

**Analysis:** KDF time is only one stage. Measure gateway→auth, DB lookups, queue wait, session stores, and regional networking. If queue wait p99 spikes from RAM saturation, end-to-end p99 can easily multiply execution time.

### Scenario B: "Average Pod p95 = 300 ms"

A dashboard averages p95 across 8 pods. Hot pods serve far more slow requests, yet all pods are weighted equally.

**Analysis:** Percentiles cannot be averaged. Merge histogram buckets (or compatible distribution sketches) **weighted by request counts**, then compute cluster-wide quantiles.

### Scenario C: Post-Rollout Rehashes Raise p99

After raising the Argon2id work factor, only some accounts use the new cost; older accounts incur an extra hash on first login.

**Analysis:** Separate `verify` and `rehash`, track old/new account mix, and monitor queue waits and memory. Rehashes temporarily raise p95/p99 during migration; throttle/roll out smoothly rather than putting plaintext in background queues "to cut p99".

### Scenario D: Fast Logins During Redis Failure

Redis limiter disconnects; the backend skips limiting and responds faster. Latency charts look better while concurrent KDFs climb and credential stuffing begins.

**Analysis:** Lower latency does not mean healthier service. Maintain failure policies, fallback admission/rate limits, and control-coverage/error metrics; never trade security for lower p95.

### Scenario E: Negative Cross-Region Network Latency

Auth in region A calls risk in region B. Traces show the child span starting before its parent due to clock skew.

**Analysis:** Never subtract cross-host wall-clock timestamps to compute network latency. Measure elapsed RTT at the caller, synchronize trace clocks, and monitor skew.

### Scenario F: "Optimizing" Sessions by Caching Verification Outcomes

To skip Argon2id on repeat logins, a team plans to cache `password_is_correct=True` by username.

**Analysis:** Such caches can bypass password changes/revocations and stop actually verifying submitted passwords. Never cache verification results in place of KDFs; build secure sessions for logged-in users with proper credential version checks.

### Scenario G: Great p95 From Fast `503`s

Overloaded services start returning `503` in 20 ms. Overall request p95 drops from 500 to 220 ms.

**Analysis:** Without splitting outcomes and measuring availability SLOs, dashboards mislead. Track error rates, admission rejections, successful-login latency, and user journeys; never mistake fast failures for improved performance.

### Scenario H: KDF Metadata Exhausts RAM

An Argon2id record in the DB holds an abnormal `memory_cost`. Tracing shows workers hanging and exhausting memory.

**Analysis:** Do not optimize metrics alone. Reject out-of-allowlist hash metadata/costs before verifying, classify invalid/unsafe records, and route affected accounts to safe recovery—never lower cluster-wide KDF costs.

## 20. Latency Measurement Implementation Checklist

- [ ] Explicit **start/end boundaries** defined for browser, edge, and auth service latency.
- [ ] Separate SLIs for **login, signup, password change, reset, and MFA/SSO** where paths differ.
- [ ] All requests measured and classified (**success/mismatch/429/infra-error**), not only successes.
- [ ] **p50/p95/p99**, throughput, error rate, and saturation tracked—never averages alone.
- [ ] **Histograms** merged across instances for global quantiles; never average pod p95s.
- [ ] **Queue wait** measured separately from Argon2id/scrypt/bcrypt/PBKDF2 execution time.
- [ ] **Critical path** analyzed without summing parallel or nested spans.
- [ ] **Monotonic clocks** used for in-process durations; cross-host clock skew monitored.
- [ ] Trace context propagated across edge, auth, DB, Redis, MFA/IdP, and session stores within trust boundaries.
- [ ] Span names and metric labels bounded; **zero passwords, hashes, tokens, pepper, or sensitive bodies logged**.
- [ ] KDF resource metrics tracked: peak RAM, CPU, in-flight jobs, queue depth, timeouts, and admission rejections.
- [ ] Latency evaluated per **hash scheme/cost profile**; legacy verifies differ from new-hash costs.
- [ ] `needs_rehash`, rehash duration, CAS conflicts, and migration progress observed separately.
- [ ] Zero plaintext passwords in queues; verification outcomes never cached as future login proof.
- [ ] **Rate limits, backoff, and concurrency controls** protect KDFs and curb online brute force.
- [ ] PHC metadata and **cost bounds** checked pre-KDF to stop abnormal-record DoS.
- [ ] **Timeout/retry budgets** defined, handling cancellations and commit-unknown states safely.
- [ ] Multi-region credential freshness/versions enforced without trading correctness for latency.
- [ ] Tested under realistic **arrival rates** and concurrency, recording timeouts/drops to prevent coordinated omission.
- [ ] Cost increases canaried/rolled back watching p95/p99, availability, memory, and queues.
- [ ] Runbooks ready for DB/Redis/KDF/IdP outages following **fail-closed** rules when unverifiable.

**Conclusion:** **Measuring system-wide latency** in password hashing means more than timing `hash` or `verify`. Track **actual user wait times, cross-service critical paths, queue waits, KDF costs, DB/session steps, p95/p99, and error rates**, while segmenting hash profiles and rehash-on-login waves. Pairing accurate measurement with **salted, properly work-factored Argon2id/scrypt/bcrypt/PBKDF2, rate limiting, concurrency bounds, metadata validation, and session policies** lets applications improve login experience **without compromising offline guessing resistance or authentication correctness**.
