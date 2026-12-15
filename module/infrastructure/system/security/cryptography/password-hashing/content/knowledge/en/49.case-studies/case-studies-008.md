# Case Study: DoS via Verify — When the Password KDF Becomes the Login Bottleneck

## 1. Context

An authentication service stores password verifiers using a password KDF. On every login, the auth service reads the verifier from the database, retrieves a pepper from KMS if required by the profile, and runs the KDF to compare the user-submitted password against the stored verifier.

KDFs intentionally consume CPU, RAM, or both to slow down offline guessing when a database is stolen. Yet that same cost is paid during online login. If the endpoint lets unauthenticated requests trigger too many concurrent verify operations, an attacker can exhaust worker CPU/RAM, back up queues, and prevent legitimate users from logging in.

This is **DoS via verify**: abusing the password verification path to exhaust resources or degrade availability. The incident can occur even when the attacker never guesses a single correct password and obtains zero credentials.

The article **"DoS via Verify"** belongs to the **Case Studies** chapter of module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. The module focuses on storing and verifying passwords safely against **offline guessing**, while distinguishing password hashing from standard encryption. This case study shows how to preserve password KDF protection while controlling online login cost.

> **Core takeaway:** You cannot solve DoS by arbitrarily lowering KDF cost. You must control how many verify requests are admitted, cap concurrency and queues, validate verifiers before allocating resources, and protect dependencies.

### Learning Objectives

After completing this case study, you will be able to:

1. Trace the path of a login request and pinpoint where the KDF consumes resources.
2. Distinguish brute force, credential stuffing, KDF resource exhaustion, and dependency outages.
3. Calculate concurrency limits from measured memory and CPU budgets.
4. Design admission control and rate limits prior to KDF execution.
5. Bound verifier parameters, password inputs, and queues to prevent resource amplification.
6. Evaluate the trade-offs of dummy verification when an account does not exist.
7. Build dashboards, alerts, and runbooks for KDF saturation.
8. Implement containment without weakening password storage or locking out legitimate users.
9. Test load resilience and recovery in authorized environments.
10. Derive controls and evidence to retain post-incident.

## 2. System Architecture in This Scenario

Assume the system comprises the following components:

- **Edge gateway:** TLS termination, request size limits, coarse rate limiting, and bot challenges;
- **Auth API:** validates input, policy, principals, and outcomes;
- **Rate-limit service:** enforces quotas by source/account/tenant;
- **Credential database:** stores verifiers and metadata;
- **Pepper provider:** KMS or secret manager if the password profile uses a pepper;
- **KDF worker pool:** executes Argon2id/bcrypt/scrypt/PBKDF2;
- **Session service:** issues sessions once verification and policy/MFA checks complete;
- **Observability/SIEM:** collects metrics and security events.

```mermaid
flowchart TD
    A["Client request"] --> B["Edge gateway"]
    B --> C["Input validation"]
    C --> D["Admission and rate limits"]
    D -->|Reject / challenge| X["Throttled response"]
    D -->|Admit| E["Credential lookup"]
    E --> F["Verifier parser and bounds"]
    F --> G["Bounded KDF queue"]
    G --> H["KDF worker"]
    H <--> I["Pepper KMS when required"]
    H --> J{"MATCH?"}
    J -->|Yes| K["Account policy / MFA"]
    J -->|No| L["Generic auth rejection"]
    K --> M["Session issuance"]
    E -. "Outcome metadata" .-> N["Metrics / security events"]
    H -. "Latency / resource signals" .-> N
    D -. "Throttle decisions" .-> N
```

The diagram depicts trust boundaries. In a real deployment, rate limiting may live at the gateway, in the auth service, or both. What matters is that a request passes admission policy before being allowed to occupy a KDF slot.

## 3. Login Flow and Per-Step Costs

A login request does not spend time exclusively in the KDF. Separate each step to identify where bottlenecks arise:

| Step | Work | Primary Resource | Abusable? |
| --- | --- | --- | --- |
| Edge | TLS, HTTP parsing, bot filtering | CPU, connections, bandwidth | Yes |
| Input validation | Type/length/encoding checks | Minor CPU, memory | Yes, if inputs are unbounded |
| Admission | Rate limits, challenges, quotas | CPU, cache/distributed store | Yes, if admission backend overloads |
| Principal lookup | Read account/verifier | DB connections, I/O | Yes |
| Verifier parse | Parse algorithm and cost | Minor CPU/memory if bounded | Yes, if format/length is unbounded |
| Pepper lookup | Fetch key/secret version | KMS quota/latency | Yes |
| KDF verify | Compute password KDF | CPU, RAM, worker slots | Yes, primary bottleneck |
| Policy/MFA | Account state, MFA challenge | DB/API/CPU | Yes |
| Session issue | Create and store session | DB/cache/crypto | Yes |

If dashboards measure only end-to-end endpoint latency, operations can mistake a DB/KMS/session outage for KDF saturation. Instrument individual spans and track queue wait separately from KDF execution time.

## 4. Threat Model

An attacker needs no valid accounts. They only need to send enough login requests to force the system to perform expensive work before rejecting them.

### 4.1. Assets to Protect

- Availability of login and auth-dependent endpoints;
- CPU/RAM of the auth service and KDF workers;
- Database connection pools;
- KMS quota/latency when using a pepper;
- Session service and shared caches;
- User accounts, especially admin/service accounts;
- Ability to verify passwords under the approved security profile.

### 4.2. Attacker Capabilities

An attacker can:

- Send anonymous login requests from one or many sources;
- Rotate identifiers, user-agents, or network sources;
- Probe many accounts or hammer a single account;
- Distribute traffic across proxies/botnets;
- Send oversized or malformed inputs if the server leaves them unbounded;
- Exploit nonexistent accounts if dummy verification always invokes the KDF;
- Exploit abnormal verifier parameters if the parser trusts stored records;
- Generate short bursts exceeding capacity despite low average rates.

### 4.3. Out-of-Scope Assumptions

This case study does not assume the attacker already has read access to the database, pepper, or internal KMS. If signs of that appear, escalate to a credential-exposure/key-compromise incident. DoS via verify can occur independently of offline guessing.

## 5. Four Activity Types to Distinguish

| Activity Type | Goal | Key Signals | Handling Approach |
| --- | --- | --- | --- |
| Brute force | Guess many passwords for one account | Many mismatches on one principal | Principal/source rate limits, risk controls |
| Password spraying | Try few passwords across many accounts | One source probing many principals | Detect principal diversity and source behavior |
| Credential stuffing | Use credentials leaked elsewhere | Many accounts, distributed sources, occasional successes | Risk scoring, MFA, session review |
| KDF resource exhaustion | Exhaust verification resources | Rising KDF in-flight/queue/CPU/RAM, falling login successes | Admission control, concurrency caps, backpressure |

A campaign may blend these patterns. Never conclude DoS from mismatches alone; correlate KDF duration, queues, memory, CPU, request rates, and dependency health.

## 6. Timeline of the Hypothetical Incident

These milestones represent a simulated scenario, not production telemetry.

| Timestamp | Observation | Progression |
| --- | --- | --- |
| T-30 min | Normal logins | p95 verify and queue depth within baseline |
| T+00 | Sudden spike in login requests | Edge receives bursts from multiple networks |
| T+02 | KDF in-flight hits worker cap | Queue begins growing |
| T+04 | p95/p99 login latency climbs | Legitimate requests wait for slots |
| T+06 | Container memory/CPU pressure | Several workers hit OOM/restarts or throttling |
| T+08 | Login success rate drops | Legitimate users time out or receive throttled responses |
| T+10 | On-call receives alert | Confirms auth/KDF saturation |
| T+15 | Admission policy tightened | Risky traffic challenged/throttled prior to KDF |
| T+25 | Queue and latency decline | KDF pool recovers |
| T+40 | Root cause investigation | Single-IP quotas failed to curb distributed traffic |
| T+1 day | Hardening deployed | Added multi-dimensional rate limits, parser bounds, and load tests |

## 7. Initial Signals on Dashboards

Dashboards initially display:

- Rapidly rising login requests;
- `auth_kdf_in_flight` hitting the concurrency limit;
- `auth_kdf_queue_depth` climbing continuously;
- Rising p95/p99 verify duration or end-to-end login latency;
- Increasing CPU throttling and RSS;
- Rising throttled requests after policies engage;
- Dropping synthetic-user login success;
- KMS/DB either normal or showing secondary latency from contention.

### 7.1. Diagnostic Matrix

| Signal | KDF DoS Likely? | What to Check |
| --- | --- | --- |
| High request rate, growing KDF queue | High | Source/principal patterns and admission decisions |
| Normal KDF latency, rising queue wait | Yes | Concurrency cap and worker capacity |
| Rising KDF latency despite low in-flight | Possible regression | Profile, library, CPU quota, noisy neighbor |
| KMS latency rises before KDF queue | Possible dependency bottleneck | KMS quota, network, key policy |
| DB latency rises before KDF | Possible lookup bottleneck | Connection pool, queries, indexes, database health |
| High CPU, stable RAM | CPU-bound verify/traffic | Algorithm mix, throughput, throttling |
| High RAM, disproportionate CPU | Memory-hard KDF or leak | Peak allocation, worker concurrency, RSS |
| Rising mismatches, stable queue | Insufficient evidence for DoS | Attack pattern or user behavior |
| Falling login success post-deploy, flat requests | Possible regression | Verifier compatibility, input semantics, KDF profile |

## 8. Why Can KDFs Amplify Request Cost?

A tiny HTTP request can trigger CPU or RAM computation orders of magnitude larger than receiving and parsing the request itself. This is resource amplification.

For example:

- One login request triggers one Argon2id verification;
- Each verification holds a memory region throughout execution;
- Concurrent verifications multiply total required RAM;
- When the worker pool fills, requests wait in queues;
- Unbounded queues increase HTTP-layer memory and latency;
- Client retries submit new requests while earlier ones are still running.

KDFs are deliberately resource-intensive by design. The flaw lies in failing to bound concurrent executions and the volume of work admitted from unauthenticated sources.

## 9. Impact by KDF Algorithm

No single profile applies across every algorithm. Know which resource acts as the primary constraint.

| KDF | Dominant Cost | Capacity Signals |
| --- | --- | --- |
| Argon2id | RAM and CPU per memory/time/parallelism | Peak RSS, memory allocation, concurrency, verify latency |
| scrypt | Memory and CPU per N/r/p | Memory per verify, maxmem, worker count |
| bcrypt | CPU per cost | CPU utilization, verify throughput, tail latency |
| PBKDF2 | CPU per PRF/iteration count | CPU time, throughput, p95/p99 |

### 9.1. Argon2id

Argon2id typically carries substantial memory cost. If each worker allocates a large memory block per verify, raising concurrency too high pushes total memory past budget. Look beyond the configured memory cost inside the verifier; measure peak process/container RSS using the exact library and runtime.

### 9.2. scrypt

scrypt's memory demand depends on N, r, and p. Theoretical formulas screen configurations but do not replace empirical measurement. Cap `maxmem` and validate parameter combinations before calling the KDF.

### 9.3. bcrypt

bcrypt primarily drives CPU pressure per cost factor. As requests climb, workers hold CPU longer, growing queues even when memory is not the primary bottleneck.

### 9.4. PBKDF2

PBKDF2 consumes CPU based on PRF and iterations. Under rising concurrency, CPU saturation and tail latency emerge. Isolate KDF workers from event loops/request threads so other endpoints remain unaffected.

## 10. Calculating Capacity for KDF Workers

Never set concurrency purely from CPU core counts. Account for memory budgets, CPU throughput, SLOs, and shared resources.

### 10.1. Memory Budget

Estimation model:

```text
usable_kdf_memory
  = container_memory_limit
  - measured_app_baseline
  - database_client_and_cache
  - safety_headroom

max_concurrency_memory
  = floor(usable_kdf_memory / measured_peak_memory_per_verify)
```

This is a preliminary bound. `measured_peak_memory_per_verify` must be measured using the exact KDF library, version, container limits, and concurrency. Memory allocators, thread stacks, TLS, runtime overhead, and co-located requests add overhead.

### 10.2. Hypothetical Numerical Example

Assume a container has a 2 GiB memory limit. After subtracting application baseline, caches, and headroom, operations allocates 768 MiB for KDF workers. Staging measurements show one Argon2id verification peaks at 64 MiB under the approved profile.

\[
\text{memory concurrency cap} =
\left\lfloor\frac{768}{64}\right\rfloor = 12
\]

The number 12 is merely the outcome of an illustrative assumption. Production must use measured numbers, overhead, and real safety margins. Never treat this division as a universal recommendation.

### 10.3. CPU Budget

For CPU-bound KDFs, measure:

- CPU time per verify;
- Throughput across concurrency levels;
- CPU quota/throttling;
- p95/p99 under background traffic;
- Impact on co-located APIs in the same container/node;
- Recovery time after bursts.

Never configure concurrency higher than the system can sustain merely because a queue exists. Queues absorb brief bursts; prolonged queues turn overload into tail latency and memory pressure.

### 10.4. Effective Admission Limit

The final concurrency cap is the minimum of all governing limits:

- Memory budget;
- CPU/SLO budget;
- KMS quota if pepper lookup sits on the verify path;
- Database connection budget;
- Worker pool capacity;
- Tenant/service fairness;
- Global service availability targets.

## 11. Root Causes in the Case Study

Following investigation, operations identifies four combined gaps:

1. Rate limiting keyed solely on IP while traffic arrived from diverse networks.
2. The Auth API dispatched every syntactically valid request straight to the KDF pool after lookup without a sufficiently tight global admission limit.
3. Queues lacked hard caps and clients retried on timeouts, compounding waiting requests.
4. Some verifier parameters were only partially validated, leaving the parser without unified bounds across KDFs.

There is no evidence the password database or pepper was stolen. The incident is classified as an availability attack against the authentication endpoint rather than credential compromise.

## 12. Root Cause and Contributing Factors

| Category | Cause | Impact |
| --- | --- | --- |
| Admission | IP-only rate limiting | Missed distributed sources |
| Concurrency | No global KDF semaphore | Concurrent requests overconsumed resources |
| Queue | Unbounded queue | Backlog and memory grew unchecked |
| Retry | Client retries lacked jitter/idempotency policy | Request amplification |
| Parser | Inconsistent parameter bounds | Risk of anomalous allocation/CPU usage |
| Input | Unclear password byte limits | Oversized inputs added overhead |
| Observability | Monitored only endpoint latency | Delayed diagnosis |
| Testing | Load tests omitted distributed traffic patterns | Missed capacity flaws |
| Operations | Lacked stop conditions for KDF saturation | Slower rollout/response |

## 13. Containment in the First 15 Minutes

Containment aims to shed unnecessary work before the KDF, reserve slots for legitimate traffic, and protect shared dependencies.

### 13.1. Confirm the Incident

- Check auth request rates and KDF in-flight/queue metrics;
- Compare verify execution duration against queue wait time;
- Check CPU/RAM/OOMs and throttling;
- Inspect DB/KMS latency;
- Check synthetic login checks and real login successes;
- Inspect recent deployments/config/KDF profile changes.

### 13.2. Shed Traffic Before KDF

- Enable coarse edge rate limits by source network;
- Enforce multi-dimensional rate limits by principal pseudonym, tenant, and source bucket;
- Challenge high-risk-score traffic;
- Block malformed/oversized requests before reaching the auth service;
- Apply a global admission cap on the KDF;
- Return clear throttled responses with `Retry-After` where appropriate;
- Curb or disable client retry storms via retry policy configs if controllable.

### 13.3. Stabilize the Worker Pool

- Cap KDF concurrency per memory/CPU budgets;
- Cap queue depth;
- Reject early when queues are full rather than accepting extra work;
- Set deadlines for queue wait and KDF execution;
- Isolate the KDF pool from request event loops;
- Protect worker health and prevent OOM cascades.

### 13.4. Protect Dependencies

- Check DB pools and KMS quotas;
- Avoid creating retry storms against KMS;
- Apply timeouts and backoff with jitter on dependency calls;
- Never fall back by skipping the pepper;
- Never expand connection pools unboundedly to mask queuing.

### 13.5. Actions Never to Take

- Never arbitrarily reduce Argon2id memory/time, bcrypt cost, scrypt N/r/p, or PBKDF2 iterations;
- Never disable password KDFs;
- Never return MATCH when KMS or the verifier parser fails;
- Never permanently lock accounts solely due to repeated failed logins;
- Never disable MFA or other authentication controls to cut load;
- Never log passwords or verifiers for debugging.

## 14. Multi-Dimensional Rate Limiting

A single IP limit is inadequate behind NATs, proxies, or botnets. Combine multiple buckets serving distinct goals.

| Dimension | Purpose | Risk If Used Alone |
| --- | --- | --- |
| Source IP/network | Curb single noisy sources | NAT/proxies penalize shared users |
| Principal pseudonym | Limit targeting of one account | Abusable to lock out a victim's account |
| Tenant/organization | Maintain cross-tenant fairness | Large tenants naturally have higher traffic |
| Device/client signal | Spot automation or sudden anomalies | Fingerprints are spoofable and raise privacy concerns |
| ASN/network reputation | Catch risky source groups | Shared hosting/VPNs cause false positives |
| Global service budget | Protect overall KDF capacity | Can drop legitimate traffic without prioritization |

### 14.1. Account-Based Throttles Must Not Become Account-Lockout DoS

Never lock accounts indefinitely based solely on wrong attempts. An attacker can send wrong passwords to lock out someone else's account. Use progressive delays, challenges, step-up checks, or time-bound temporary throttles with safe recovery mechanisms.

### 14.2. Token Bucket

A rate limiter can use a token bucket:

```text
tokens = min(capacity, tokens + elapsed * refill_rate)

if tokens >= request_cost:
    tokens = tokens - request_cost
    admit()
else:
    throttle_or_challenge()
```

This is a conceptual model. Distributed systems must handle atomic updates, clock skew, cache outages, and consistency. Never use raw client-supplied keys as bucket keys without canonicalization and validation.

### 14.3. Rate-Limit Backend Failure

If Redis or the rate-limit store becomes unavailable, fallback behavior must be pre-designed:

- Fail closed for high-risk traffic or when global capacity nears exhaustion;
- Use bounded local emergency limits if architecture permits;
- Never let every instance admit unlimited traffic;
- Track fail-open/fail-closed decisions;
- Maintain a store recovery runbook.

## 15. Admission Control and the KDF Semaphore

Rate limiting decides which requests are allowed based on behavior. Admission control decides whether the system has capacity to execute a KDF.

### 15.1. Two Layers to Combine

- **Policy admission:** source/account/tenant/risk quotas;
- **Capacity admission:** availability of KDF slots and queue budget.

Requests violating policy are throttled or challenged. Well-behaved requests arriving when slots are full should receive an appropriate 503/429 rather than waiting indefinitely.

### 15.2. Bounded Semaphore

Pseudocode example:

```python
class KdfAdmission:
    def __init__(self, max_in_flight, max_queue):
        self.max_in_flight = max_in_flight
        self.max_queue = max_queue
        self.in_flight = 0
        self.queued = 0

    def try_admit(self):
        if self.in_flight < self.max_in_flight:
            self.in_flight += 1
            return "RUN"
        if self.queued < self.max_queue:
            self.queued += 1
            return "QUEUE"
        return "REJECT"
```

This pseudocode illustrates the concept. Production code must use thread-safe semaphore primitives or bounded queues, acquire/release permits in `finally` blocks, handle cancellation, and prevent permit leaks on worker failures.

### 15.3. Queue Timeouts

A request waiting longer than its budget should not execute a KDF after the client timed out or the request lost value. Cancel work safely if the runtime/library supports it; otherwise bound queues and workers so abandoned work cannot exhaust resources.

## 16. Verifier Parser and Parameter Bounds

Verifier strings carry algorithm and cost parameters. Never treat them as trusted data merely because they came from the database.

### 16.1. Pre-KDF Validation

1. Bound verifier string length;
2. Parse using a supported format/library;
3. Allowlist algorithms, variants, and versions;
4. Validate cost and parameter combinations;
5. Validate salt and output lengths;
6. Validate pepper/key versions against an allowlist;
7. Only then allocate RAM/CPU and run verification.

### 16.2. Behavior on Invalid Verifiers

Assign distinct outcomes:

- `invalid_verifier`;
- `unsupported_algorithm`;
- `parameter_out_of_bounds`;
- `pepper_unavailable`;
- `kdf_runtime_error`;
- `invalid_credentials`.

Never lump parser or dependency failures into password mismatches. Public responses can remain neutral to avoid account enumeration, while internal telemetry must classify causes cleanly.

### 16.3. Never Downgrade Cost for Over-Heavy Verifiers

If a verifier carries parameters exceeding bounds, reject/fail closed and investigate the record. Never edit the cost on the fly to attempt verification; doing so alters verifier semantics and creates a downgrade.

## 17. Password Input Limits

Password inputs can also trigger resource exhaustion before the KDF starts:

- Oversized HTTP bodies;
- Malformed Unicode encodings;
- Normalization allocating large copies;
- Logging/debug middleware copying request bodies;
- Clients sending parallel requests with huge inputs.

Controls:

- Limit request body size at the edge;
- Limit password length using documented **byte/Unicode semantics**;
- Validate type and encoding before the KDF;
- Never silently truncate passwords;
- Keep normalization identical between enrollment and login;
- Never log passwords or request bodies;
- Avoid redundant string/byte buffer copies.

Input limits must remain compatible with password policy, password managers, and KDF semantics. For bcrypt, account for the 72-byte limit and library behavior. Never alter long-password handling during a hot incident response without a migration plan.

## 18. Dummy Verification and Account Enumeration

Some systems execute a dummy KDF when a principal does not exist to reduce timing gaps between "account does not exist" and "wrong password."

Dummy verification aids anti-enumeration yet consumes KDF capacity. If every arbitrary identifier triggers a dummy KDF, attackers can abuse that path to drive heavy load.

### 18.1. Controlled Implementation

- Keep public responses uniform;
- Enforce edge, admission, and rate limits before running the dummy KDF;
- Use a dummy verifier with a valid profile and approved cost;
- Bound concurrency and queues identically to real verifications;
- Never create accounts or store verifiers via the dummy path;
- Measure dummy verifications separately via a bounded operation label;
- Test timing/behavior and abuse resistance.

### 18.2. Never Drop the Dummy Path Arbitrarily

Disabling dummy verification can expose a timing/account-enumeration signal. Any change must assess the threat model and be validated by tests. Challenges and identifier/source rate limits may be needed prior to running dummy KDFs.

## 19. Client Retries and Request Amplification

When logins time out, clients may retry. If each retry triggers a new KDF computation, a single user action multiplies server work.

Controls:

- Retry only on explicitly defined transient errors;
- Exponential backoff with jitter;
- Cap retry counts;
- Never auto-retry on 429/`Retry-After`;
- End-to-end request deadlines;
- Propagate client cancellation down into the queue where possible;
- Idempotency/correlation IDs for duplicate analysis;
- Never cache password verification results keyed by plaintext or verifier.

Never rely on client-supplied idempotency keys to skip verification without a safe design. A new request might contain a different password candidate.

## 20. KMS/Pepper and Dependency Protection

If a password profile uses a pepper, each verification may need key retrieval or a KMS operation. When KMS throttles or slows down, logins can fail even while KDF workers have spare capacity.

### 20.1. Controls

- Cache key material strictly per KMS/HSM policies and key-management standards; never log keys;
- Enforce workload identity and least privilege;
- Bound KMS concurrency and timeouts;
- Retry with backoff/jitter, never indefinitely;
- Circuit breakers with defined recovery policies;
- Never fall back by omitting the pepper;
- Separate KMS latency/error metrics from KDF duration;
- Test key rotation and outages.

### 20.2. Dependency Failure Differs from Password Mismatch

If the pepper cannot be fetched, the server cannot verify properly under the profile. The outcome must be classified as a dependency error, never `invalid_credentials`. Public responses may stay neutral while internal alerts clearly pinpoint a KMS outage.

## 21. Observability: Essential Metrics

A DoS-via-verify dashboard must measure requests, admission, KDF execution, and dependencies separately.

| Metric | Type | Question Answered |
| --- | --- | --- |
| `auth_login_requests_total` | Counter | How many requests hit the endpoint? |
| `auth_login_outcomes_total` | Counter | How many successes/mismatches/throttles/system errors? |
| `auth_rate_limit_decisions_total` | Counter | Are policies blocking or challenging? |
| `auth_kdf_in_flight` | Gauge | How many KDFs are currently executing? |
| `auth_kdf_queue_depth` | Gauge | What is the current backlog? |
| `auth_kdf_queue_wait_seconds` | Histogram | How long do requests wait for a slot? |
| `auth_password_verify_duration_seconds` | Histogram | How long does KDF execution take? |
| `auth_kdf_rejected_total` | Counter | How many requests were rejected due to capacity? |
| `auth_kdf_memory_bytes` | Gauge | How much RAM are KDF workers consuming? |
| `auth_kdf_worker_restarts_total` | Counter | Are OOMs/restarts occurring? |
| `auth_pepper_provider_errors_total` | Counter | Is KMS returning errors? |
| `auth_synthetic_login_success` | Gauge | Are synthetic logins succeeding? |

### 21.1. Label Cardinality

Use only bounded-cardinality labels: service, environment, region, algorithm family, operation, outcome, client class. Never put usernames, emails, account IDs, raw IPs, request IDs, or verifiers into metric labels.

Detailed principal/source correlation belongs in an access-controlled security event store/SIEM with proper retention. Use pseudonymous references when analyzing account patterns.

### 21.2. Illustrative PromQL

KDF concurrency:

```promql
max by (service, region) (auth_kdf_in_flight)
```

Queue depth:

```promql
max by (service, region) (auth_kdf_queue_depth)
```

Verify p95:

```promql
histogram_quantile(
  0.95,
  sum by (le, service, algorithm_family) (
    rate(auth_password_verify_duration_seconds_bucket[5m])
  )
)
```

Capacity-rejection ratio:

```promql
sum by (service, region) (
  rate(auth_kdf_rejected_total[5m])
)
/
clamp_min(
  sum by (service, region) (
    rate(auth_login_requests_total[5m])
  ),
  1e-9
)
```

Metric names and labels are illustrative. Choose denominators matching exact semantics and exclude traffic bypassing the KDF when computing verify-specific ratios.

## 22. Alerts and SLOs

Alerts should correlate multiple signals; alerting solely on high CPU invites false positives.

| Alert | Illustrative Condition | Action |
| --- | --- | --- |
| KDF saturation | In-flight near cap and queue rising steadily | Check traffic/admission, shed load before KDF |
| Queue overload | Queue hits hard cap or wait exceeds budget | Reject early, inspect retries |
| Memory pressure | RSS near limit, rising OOMs/restarts | Hold concurrency cap, scale/contain |
| Verify latency regression | p95/p99 breaches SLO | Separate queue wait vs. KDF time, check profile/deploy |
| KMS degradation | Rising pepper errors/latency | Treat as dependency incident, no fallback |
| Login availability drop | Synthetic logins fail or success drops sharply | Inspect end-to-end path |
| Parser bounds violation | Spike in out-of-bounds verifiers | Fail closed, inspect data integrity |
| Rate-limit backend outage | Policy store failing | Activate bounded emergency policy |

Actual thresholds must be derived from system SLOs, baselines, and capacity tests. Never copy illustrative conditions verbatim as production thresholds.

## 23. Response Playbook

### 23.1. Triage

1. Confirm the alert, service, region, and start time;
2. Inspect auth request rate, KDF in-flight, queue depth, and queue wait;
3. Compare verify duration with queue wait;
4. Check CPU/RAM/OOMs and worker restarts;
5. Inspect KMS, database, and rate-limit backend;
6. Review recent deploys, config edits, or KDF profile changes;
7. Identify traffic patterns via the security event store;
8. Verify synthetic logins and real user impact.

### 23.2. Containment

1. Enable/tighten edge protection and risk-based challenges;
2. Apply multi-dimensional rate limits;
3. Enforce global KDF concurrency cap;
4. Enforce bounded queues and early rejection;
5. Curb client retry storms where controllable;
6. Prioritize traffic per tenant/service policy;
7. Isolate drifting instances or anomalous parsers;
8. Preserve the active security profile.

### 23.3. Recovery

1. Wait for queues to drain back to baseline;
2. Confirm worker memory/CPU stabilization;
3. Run synthetic logins;
4. Verify KMS/DB health;
5. Relax emergency policies incrementally based on telemetry;
6. Monitor for recurrence and false positives;
7. Record timeline, scope, decisions, and evidence.

### 23.4. Post-Incident

- Root causes and contributing factors;
- Where capacity assumptions failed;
- Missing rate-limit dimensions;
- Missing parser/input bounds;
- Client retry behavior;
- Whether alerts fired early enough;
- Tests to add;
- Owners/deadlines for remediation;
- Security profile and SLO review.

## 24. Long-Term Changes

### 24.1. Edge and API

- Request body limits;
- Header/connection timeouts;
- Bot challenges;
- Multi-dimensional rate limiting;
- Per-tenant fairness;
- Generic authentication responses;
- Never expose verifier metadata to clients.

### 24.2. KDF Execution

- Dedicated worker pool;
- Bounded semaphore;
- Bounded queue;
- Queue deadlines;
- CPU/RAM budgets;
- Per-algorithm capacity limits;
- Parser bounds;
- Input length/encoding contract;
- Zero cost downgrades.

### 24.3. Database and KMS

- Bounded connection pools;
- Query timeouts;
- KMS timeouts/circuit breakers;
- Least-privilege key access;
- Key usage auditing;
- Dependency health alerts.

### 24.4. Client Behavior

- Retry budgets;
- Exponential backoff with jitter;
- Honor `Retry-After`;
- Request cancellation;
- Never retry password mismatches;
- Never dispatch parallel login requests from a single user action.

## 25. Testing in Authorized Environments

Load and security tests must run only in staging or authorized environments using synthetic accounts, bounded traffic, and clear stop conditions. Never stress-test production or systems outside authorized scope.

### 25.1. Test Matrix

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| DOS-01 | Normal login at baseline | SLO met |
| DOS-02 | Burst within quota | Admission holds, queue bounded |
| DOS-03 | Burst exceeding quota | Throttled/challenged before KDF |
| DOS-04 | Many sources probing one principal | Principal-level risk control fires |
| DOS-05 | One source probing many principals | Spraying detection fires |
| DOS-06 | Distributed traffic | Global capacity cap still protects service |
| DOS-07 | Nonexistent account | Dummy path respects admission limits |
| DOS-08 | Malformed verifier | Rejected prior to KDF |
| DOS-09 | Out-of-bounds cost | No large resource allocation |
| DOS-10 | Oversized password input | Rejected before KDF per input policy |
| DOS-11 | Full queue | Early rejection, no unbounded memory growth |
| DOS-12 | Simulated client retry storm | Retry budget/backoff curbs amplification |
| DOS-13 | High KMS latency | Timeout/circuit breaker fires; pepper never skipped |
| DOS-14 | Rate-limit store unavailable | Bounded emergency policy activates |
| DOS-15 | KDF worker restart | Queue/availability recovers cleanly |
| DOS-16 | New profile rollout | Capacity/SLO gates hold |
| DOS-17 | Low CPU quota | Throttling and capacity alerts fire |
| DOS-18 | Memory near limit | Concurrency cap prevents OOM cascade |
| DOS-19 | Request canceled while queued | Permit/queue slot released |
| DOS-20 | Repeated mismatches | No indefinite account lockout |

### 25.2. Bounded Test Harness

The staging harness should:

- Use synthetic accounts/passwords;
- Enforce maximum request counts and durations;
- Enforce an approved concurrency cap;
- Log stop conditions;
- Monitor CPU/RAM/queues;
- Never output passwords/verifiers;
- Stop automatically if safety thresholds are breached.

Pseudocode example:

```python
def run_bounded_staging_test(
    client,
    synthetic_accounts,
    max_requests,
    max_concurrency,
    stop_signal,
):
    submitted = 0
    while submitted < max_requests and not stop_signal.triggered():
        account = synthetic_accounts[submitted % len(synthetic_accounts)]
        client.submit_login(
            account=account,
            password="synthetic-test-password",
            concurrency_limit=max_concurrency,
        )
        submitted += 1
        observe_kdf_queue_and_memory()
        if stop_signal.triggered():
            client.stop_submissions()
            break
```

This is pseudocode for bounded testing, not an arbitrary load generator. The test owner must configure `max_requests`, `max_concurrency`, duration, and stop thresholds before execution.

### 25.3. Acceptance Criteria

- KDF in-flight never exceeds the concurrency cap;
- Queue never exceeds the hard limit;
- Excess overload requests are rejected before taking a KDF slot;
- p95/p99 meet targets at defined baseline;
- Memory/CPU do not trigger OOMs or disrupt critical services;
- Synthetic logins keep succeeding under allowed load;
- KMS/DB outages are never misclassified as password mismatches;
- No out-of-bounds verifier parameters execute;
- Recovery after bursts completes within budget;
- Logs and metrics contain no credentials.

## 26. Comparing Two Designs

| Design | Behavior During Burst | Result |
| --- | --- | --- |
| A: Unbounded concurrency, unbounded queue | Every request admitted and queued for KDF | RAM/latency surge, OOM cascade, login outage |
| B: Single-IP rate limit | Blocks some sources but misses distributed traffic | Attacker shifts sources and sustains load |
| C: Global KDF semaphore, bounded queue, multi-dimensional rate limit | Only budgeted work runs or queues | Availability holds steady; excess traffic throttled |
| D: Lower KDF cost when queue grows | Latency may drop briefly | New verifiers weaken, creating a security downgrade |

Design C provides holistic control. It still requires tuning, fairness, monitoring, and false-positive reviews.

## 27. Secondary Risks and Trade-Offs

### 27.1. Overly Tight Rate Limits

Users behind NATs, corporate offices, or mobile networks may be throttled together. Combine multiple dimensions, tenant fairness, challenges, and controlled exceptions.

### 27.2. Overly Loose Rate Limits

Distributed sources can evade individual buckets. Pair with global capacity admission and anomaly detection.

### 27.3. Dummy Verify

Reduces timing enumeration but creates KDF work for nonexistent identifiers. Keep the dummy path behind admission/risk checks and monitor separately.

### 27.4. Large Queues

Reduce immediate rejections while inflating tail latency and memory backlogs. Queues require hard caps and deadlines.

### 27.5. Scaling Out

Adding instances increases capacity yet raises aggregate concurrency hitting DB/KMS. Global quotas and downstream budgets must be recalculated.

### 27.6. Rate-Limiter Fail Open

Keeps logins running when the rate-limit backend fails, at the cost of losing protection. Require bounded local/global emergency limits and alerts; never leave admission unlimited.

## 28. Evidence to Retain Post-Case

- Login flow and trust boundary diagrams;
- Approved KDF profiles and parameter bounds;
- Capacity report by hardware/runtime;
- Rate-limit/admission configurations;
- Worker concurrency and queue settings;
- Dashboard/alert definitions;
- Load test report and stop criteria;
- Incident timeline and root-cause analysis;
- Change/approval/rollback records;
- Parser/input validation tests;
- Client retry policies;
- KMS/DB dependency test results;
- Access review and log redaction evidence;
- Remediation owners and due dates.

Never include passwords, password verifiers, peppers, or tokens in incident evidence. Use synthetic fixtures, redacted configs, and metadata.

## 29. Scenario Exercises with Solutions

### Exercise 1 — High CPU with Stable RAM

**Prompt:** Login requests rise, CPU hits quota, RAM stays flat, and the KDF queue grows. Which possibilities should be checked first?

**Solution:** Likely a CPU-bound KDF such as bcrypt/PBKDF2, or concurrency exceeding throughput. Check CPU time per verify, algorithm mix, CPU throttling, and request patterns; do not conclude from CPU alone.

### Exercise 2 — Rapidly Rising RAM

**Prompt:** Argon2id verify latency is stable, yet RSS climbs with in-flight counts and triggers OOMs. Why?

**Solution:** Total memory across concurrent verifications likely exceeds the budget. Measure peak memory per verify, enforce concurrency caps and bounded queues, and leave headroom.

### Exercise 3 — Many Distinct IPs

**Prompt:** IP rate limits fail to curb traffic. What must be added?

**Solution:** Global KDF admission, principal/tenant/source-network buckets, device/risk signals, and challenges. IP is only one dimension.

### Exercise 4 — Nonexistent Accounts

**Prompt:** Every unknown identifier triggers a dummy Argon2id verification. What is the risk?

**Solution:** The dummy path also consumes KDF resources. Enforce admission/rate limits prior to dummy verify, bound queues, and measure the operation separately while preserving anti-enumeration behavior per the threat model.

### Exercise 5 — Extreme Verifier Cost

**Prompt:** An scrypt record specifies N/r/p beyond bounds. Should verification proceed?

**Solution:** No. The parser must reject before allocating KDF resources, log `parameter_out_of_bounds`, and investigate the record.

### Exercise 6 — Unbounded Queue

**Prompt:** A team increases queue size to avoid returning 429s. Why is that dangerous?

**Solution:** Queues convert overload into memory backlogs and tail latency. Enforce hard caps, queue deadlines, and early rejection.

### Exercise 7 — Slow KMS

**Prompt:** Pepper KMS timeouts cause logins to fail. Can the service fall back to pepperless verification?

**Solution:** No. Fail closed per the profile, classify as a dependency error, and trigger circuit breakers/alerts and recovery procedures.

### Exercise 8 — Client Retries

**Prompt:** A client automatically retries 5 times on login timeouts. What happens?

**Solution:** Retries multiply KDF operations and worsen queue depth. Enforce retry budgets, exponential backoff, jitter, honor `Retry-After`, and propagate cancellation.

### Exercise 9 — Account Lockout

**Prompt:** Operations locks accounts after 5 wrong attempts to reduce load. What is the risk?

**Solution:** Attackers can lock out victims' accounts. Use risk-based throttles/challenges, progressive delays, and controlled recovery.

### Exercise 10 — Emergency Cost Lowering

**Prompt:** p99 login latency spikes, and an engineer lowers Argon2id memory cost at runtime. Assess this action.

**Solution:** This is an unreviewed security downgrade. Halt the change, restore the approved profile safely, manage admission/concurrency, and propose any new profile through security and capacity approval.

### Exercise 11 — 429s Spike After Containment

**Prompt:** After enabling global admission, 429s rise while synthetic logins succeed and the KDF queue stabilizes. Did containment fail?

**Solution:** Not necessarily. Check false-positive rates, tenant fairness, legitimate traffic, and user impact. The goal is preserving SLOs within budget; tune policies deliberately.

### Exercise 12 — Low KDF Latency but Slow Logins

**Prompt:** Verify duration has not increased, yet end-to-end login latency climbs. What do you inspect?

**Solution:** Queue wait, DB lookup, KMS, rate-limit store, MFA, or session issuance. Break down spans to locate the bottleneck.

### Exercise 13 — Rate-Limit Backend Outage

**Prompt:** Redis rate limiter goes down and the gateway fails open. What is the risk?

**Solution:** Unlimited admission can cause KDF exhaustion. Bounded local/global emergency caps, alerts, and runbooks are essential.

### Exercise 14 — Abnormally Long Password Inputs

**Prompt:** Large request bodies raise auth API memory usage prior to the KDF. What controls are needed?

**Solution:** Limit body sizes at the edge and password inputs via byte/encoding semantics; never silently truncate or log bodies.

### Exercise 15 — Post-Incident Closure Check

**Prompt:** Logins have recovered. When should the incident be closed?

**Solution:** Once the service is stable, synthetic checks pass, queues/latency return to baseline, containment relaxes safely, scope and evidence are documented, remediations have owners/deadlines, and follow-up reviews are scheduled.

## 30. Checklist for Preventing DoS via Verify

- [ ] Login flow has separate instrumentation for lookup, queue, KDF, KMS, and sessions.
- [ ] Clear limits set on request bodies and password inputs.
- [ ] Verifier length, algorithm, version, and cost validated before running KDF.
- [ ] Parser enforces allowlists and per-algorithm bounds for Argon2id/bcrypt/scrypt/PBKDF2.
- [ ] KDF runs inside a concurrency-capped worker pool.
- [ ] Queues have hard limits, deadlines, and early rejection.
- [ ] Admission control runs before KDF, including dummy verification.
- [ ] Rate limits are multi-dimensional with a global capacity budget and tenant fairness.
- [ ] Account throttles do not create indefinite lockout DoS.
- [ ] Client retries enforce budgets, backoff, jitter, and honor `Retry-After`.
- [ ] KMS/DB/rate-limit dependencies have timeouts, circuit breakers, and alerts.
- [ ] Never fall back by omitting pepper or lowering KDF cost under overload.
- [ ] Dashboards track in-flight, queue depth, wait time, verify duration, RSS, CPU, and OOMs.
- [ ] Synthetic logins verify legitimate users can still authenticate.
- [ ] Alerts distinguish KDF saturation, dependency outages, and auth regressions.
- [ ] Load tests run in staging with bounded requests, concurrency, and duration.
- [ ] Tests cover bursts, distributed traffic, dummy verify, malformed verifiers, and full queues.
- [ ] Stop conditions and rollback plans defined prior to testing or deployment.
- [ ] Logs and metrics contain no passwords, verifiers, peppers, or tokens.
- [ ] Incident runbook covers triage, containment, recovery, and post-incident review.

## 31. Case Study Conclusion

DoS via verify happens when an unauthenticated endpoint can trigger more password KDF operations than the system has capacity to sustain. Strong KDFs remain essential to resist offline guessing; availability is preserved through admission control, multi-dimensional rate limits, concurrency caps, bounded queues, parser bounds, input limits, and capacity planning.

In this case study, the root cause was neither choosing Argon2id nor any specific algorithm. The flaw was admitting excessive resource-intensive work without controls prior to executing the KDF. A sound design preserves the security profile, cleanly separates credential mismatches from dependency failures, and sheds over-budget requests early to reserve capacity for legitimate traffic.

### References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDFs, salts, peppers, and work factors.
- [OWASP Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): resource control and DoS prevention.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication, login errors, and account enumeration.
- [OWASP Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): detecting and mitigating credential stuffing.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2 parameters and properties.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): scrypt parameters.
- [RFC 8018 — PKCS #5](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metrics and alerting.
- [Google SRE Workbook — Handling Overload](https://sre.google/workbook/handling-overload/): admission control and overload management.
