# Login Response Latency: Balancing Performance and Password Verification Security

When users click **Log in**, they want a fast, consistent response telling them the next step. On the server side, however, a single request may need to look up the account, compute a password hash using **Argon2id**, bcrypt, scrypt, or PBKDF2, evaluate policies, transition to MFA, and create a session. This work intentionally consumes resources: **password hashing must be expensive enough to slow offline guessing if hashes are stolen**.

Optimizing latency is therefore not as simple as "making hashes faster." Swapping Argon2id for SHA-256 or arbitrarily cutting cost parameters to speed up logins trades security for a few milliseconds. Conversely, setting costs too high without capping concurrent verifications can make the API sluggish, exhaust RAM, and invite denial of service.

Latency is also an **information leakage channel**. For example, if a non-existent email returns in 5 ms while a real email runs a hash in 150 ms, an attacker can infer valid account lists even when error messages look identical.

The goal of this lesson is to **measure, analyze, and tune login response latency** while preserving the password protection model: unique salts, dedicated password hashing, appropriate cost, anti-enumeration, traffic throttling, hash upgrades, and session protection.

## 1. Two questions that must be solved simultaneously

A login system must satisfy two sets of requirements that do not completely overlap:

| Perspective | Core question | Example criteria |
| --- | --- | --- |
| **UX and operations** | How long do users wait? Can the system handle peak load? | p50/p95/p99, throughput, timeout rate, CPU/RAM, queue depth |
| **Security if hashes leak** | How much resource does an adversary with a DB dump spend guessing offline? | Password hashing algorithm, memory/time cost, unique salt, password unpredictability |
| **Security against response observation** | Can an attacker infer account existence or status from timing? | Comparing wrong-password vs. missing-account paths, HTTP metadata, multi-sample testing |
| **Online abuse resistance** | Can attackers force the server to run unbounded expensive hashes? | Rate limiting, concurrency limits, bounded queues, overload handling |

The speed of testing one candidate password on your server **does not directly equal** the guessing speed of an adversary using GPUs or specialized hardware. Server benchmarks mainly establish your **operational budget**, whereas cost decisions must also incorporate offline attack models and organizational security requirements.

For new services with suitable library support, **Argon2id is typically preferred** because both memory and time can be tuned. scrypt is also memory-hard; bcrypt and PBKDF2 are used across many systems, particularly under compatibility or compliance constraints. Never replace a dedicated algorithm with a fast hash merely to lower latency.

## 2. Breaking down end-to-end latency of a login request

From the user's device to the displayed result, latency may consist of:

1. **Request transport:** connection setup, TLS, proxies, load balancers, user network.
2. **Input validation and throttling:** request format, byte bounds, rate limiting, and anti-abuse.
3. **Resource waiting:** waiting for workers, thread pools, KDF slots, or application queues.
4. **Data lookup:** reading account, password verifier metadata, login eligibility state.
5. **Password verification:** running the KDF with the record's algorithm/salt/cost and comparing.
6. **Post-password steps:** evaluating login policies, MFA/risk engine, rehashing if needed.
7. **Authentication state creation:** if eligible, creating a session or scoped MFA challenge.
8. **Returning the response:** serialization, proxies, network, and UI rendering.

Each request can be approximated as:

\[
T_{\text{end-to-end}}
\approx T_{\text{network}}
+ T_{\text{queue}}
+ T_{\text{lookup}}
+ T_{\text{KDF}}
+ T_{\text{policy}}
+ T_{\text{session}}
+ T_{\text{response}}.
\]

Actual stages may overlap, and client vs. server measurements do not match exactly. This formula helps **identify where to attach metrics**, rather than predicting every architecture precisely.

### Example of a hypothetical request

| Component | Illustrative duration |
| --- | ---: |
| Ingress/egress network and proxy | 35 ms |
| Waiting for verification slot | 40 ms |
| Account lookup | 12 ms |
| Argon2id verify | 145 ms |
| Post-verify policy | 6 ms |
| Session/MFA state creation and response | 12 ms |
| **Total for this request** | **250 ms** |

**These numbers are hypothetical examples, not benchmarks or recommended SLOs.** Never add up each stage's p95 to get the API's p95: the percentile of a sum distribution **does not equal** the sum of component percentiles. Measure end-to-end time directly and use traces to explain constituent parts.

```mermaid
flowchart TD
    A[Client sends credentials] --> B[Proxy / TLS / rate limiting]
    B --> C[Bounded queue]
    C --> D[Lookup account and password verifier]
    D --> E[Argon2id / scrypt / bcrypt / PBKDF2 verify]
    E --> F{Password and policy valid?}
    F -->|No| G[Generic auth failure response]
    F -->|Yes| H{MFA required?}
    H -->|Yes| I[Return limited-scope MFA challenge]
    H -->|No| J[Issue valid session]
    K[Metrics: queue, DB, KDF, policy, response] -. Observe .-> C
    K -. Observe .-> D
    K -. Observe .-> E
```

**Do not include user MFA entry time inside KDF runtime.** You can track a high-level metric for the overall login journey, but tuning password hashing requires measuring each server operation separately.

## 3. Understanding p50, p95, p99, and error rates

Average latency is inadequate for evaluating UX because a few very slow requests get hidden:

- **p50 (median):** roughly 50% of samples are at or below this value, under the chosen percentile method.
- **p95:** roughly 95% of samples are at or below this value.
- **p99:** roughly 99% of samples are at or below this value.
- **Throughput:** requests processed per unit time; distinguish total requests from actual KDF executions.
- **Error rate:** timeouts, 429 from rate limiting, 503 from overload or infrastructure, library/system errors.

If an API shows good p50 while p99 spikes under concurrent logins, the culprit may be **queuing, CPU throttling, memory pressure, slow DB queries, rehashing, or downstream MFA**, not solely the Argon2id algorithm itself.

### Split metrics per stage without leaking data

| Metric | Why it is needed | Notes |
| --- | --- | --- |
| `login_request_duration_ms` | Measures full API from receipt to response | Track p50/p95/p99 by environment and release |
| `account_lookup_duration_ms` | Finds DB/cache/index slowdowns | Never put email or username in metric labels |
| `password_verify_duration_ms` | Measures KDF cost by hash type/cost group | Low-cardinality labels only; no hash strings |
| `password_rehash_duration_ms` | Measures added cost during upgrades | Separate old verify from new hash |
| `kdf_queue_wait_ms` | Finds latency spent waiting for KDF slots | Avoid confusing queue wait with compute time |
| `active_kdf_operations` | Tracks instantaneous RAM and CPU demand | Monitor per worker/pod and service-wide |
| `login_429_rate` / `login_503_rate` | Detects rate limiting vs. overload | Never treat all 429s as wrong passwords |
| `password_hash_upgrade_count` | Tracks migration pace | Log algorithm/cost version, never secrets |

Metrics and logs must never contain plaintext passwords, normalized passwords, salts, peppers, full verifiers, session tokens, or request bodies. When per-account inspection is needed for investigations, use access-controlled audits with retention limits; never turn emails into high-cardinality metric labels.

## 4. Why can work factors make a login API slow?

With password hashing, **computational cost is a security feature**, not a bug to eliminate. For example, Argon2id has these parameters:

| Parameter | Meaning | Operational impact |
| --- | --- | --- |
| `m` / `memory_cost` | Memory in **KiB** | RAM per verify and memory contention under load |
| `t` / `time_cost` | Number of passes | Increases work per hash/verify |
| `p` / `parallelism` | Parallel lanes within one hash | Affects CPU and latency depending on hardware; **distinct** from concurrent requests |

For instance, `m=65536,t=3,p=1` uses **64 MiB** of Argon2 working memory per computation; this does not mean three seconds or a single request limit. Latency must be measured on real CPU, RAM, and quotas; never treat those parameters as optimal for every system.

**scrypt** tunes via `N/r/p`, with core ROMix memory roughly estimated near `128 × N × r` bytes per lane. **bcrypt** mainly increases CPU with cost and typically has a **72-byte** input limit. **PBKDF2** increases HMAC iteration counts, primarily adding CPU cost with no equivalent memory-hard knob. Therefore, do not directly equate Argon2id `t=3` with bcrypt `cost=12` or PBKDF2 iterations.

### When to increase cost vs. optimize infrastructure

- If the system has ample CPU/RAM headroom and stable p95/p99, you can **test stronger protection parameters** and benchmark again.
- If high p99 comes from **queue wait**, prioritize concurrency controls, measured capacity increases, or bottleneck fixes; do not immediately slash KDF parameters.
- If overload stems mainly from mass rehashing post-deploy, tune rollout pacing and migration budgets.
- If users pick very common passwords, raising cost helps, yet **does not replace** breached-password checks, strong passwords, or MFA.

A sound configuration must satisfy **both the threat model and operational bounds**. Never use single-round SHA-256 to store passwords just because a single SHA-256 call has tiny latency.

## 5. Benchmark the KDF in isolation before measuring the full API

To understand work factor impact, measure hash/verify in a test environment matching production resources:

1. Record exact CPU, vCPU/CPU quota, memory limit, OS, library version, and worker configuration.
2. Use **synthetic passwords**; never pull real user passwords from logs or dumps.
3. Generate a verifier once, warm up, then measure repeated matching and non-matching `verify` calls under the same config.
4. Measure `hash` separately for registration/rehash; it generates a new salt and may consume similar or different resources depending on the library.
5. Collect enough samples for percentiles across increasing cost configs, rather than running a single measurement on a laptop.
6. Use OS/container tools to measure **peak RSS, CPU throttling, and memory pressure**; Argon2id native allocations may not show fully in Python-level profilers.
7. Run bounded concurrency load tests to observe memory/CPU contention and queuing delays.

### Python example: timing verify with `argon2-cffi`

The following code **benchmarks the KDF in isolation only**, excluding HTTP, DB, or multi-user load. Parameter values are benchmark examples, **not universal deployment recommendations**.

```python
import math
import secrets
import statistics
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


def percentile_nearest_rank(values: list[float], pct: int) -> float:
    if not values or not 0 < pct <= 100:
        raise ValueError("Invalid percentile")
    ordered = sorted(values)
    position = math.ceil(pct * len(ordered) / 100) - 1
    return ordered[position]


def benchmark_verify(
    memory_kib: int = 65536,
    passes: int = 3,
    parallelism: int = 1,
    samples: int = 30,
) -> dict:
    hasher = PasswordHasher(
        type=Type.ID,
        memory_cost=memory_kib,
        time_cost=passes,
        parallelism=parallelism,
    )
    password = secrets.token_urlsafe(24)
    stored_hash = hasher.hash(password)

    for _ in range(3):
        assert hasher.verify(stored_hash, password)  # Warm-up

    times_ms = []
    for _ in range(samples):
        start = time.perf_counter_ns()
        assert hasher.verify(stored_hash, password)
        times_ms.append(
            (time.perf_counter_ns() - start) / 1_000_000
        )

    # Test wrong-password branch separately, not as an infra error.
    try:
        hasher.verify(stored_hash, "wrong:" + password)
    except VerifyMismatchError:
        pass
    else:
        raise AssertionError("Wrong password unexpectedly matched")

    return {
        "m_kib": memory_kib,
        "t": passes,
        "p": parallelism,
        "samples": samples,
        "mean_ms": round(statistics.mean(times_ms), 2),
        "p50_ms": round(percentile_nearest_rank(times_ms, 50), 2),
        "p95_ms": round(percentile_nearest_rank(times_ms, 95), 2),
        "p99_ms": round(percentile_nearest_rank(times_ms, 99), 2),
    }


if __name__ == "__main__":
    print(benchmark_verify())
```

**Reading results accurately:** with 30 samples, nearest-rank p99 is nearly the maximum sample; it cannot establish production p99. Idle-machine results do not reflect contention when hundreds of requests compete for CPU/RAM. Measure the **wrong-password branch** with multiple samples too when evaluating timing, and test the full API with missing accounts and legacy hash formats.

## 6. Response latency can leak account existence

Suppose a service has two branches:

```text
Missing account:          DB lookup -> return "Invalid credentials" (~5 ms)
Existing account, wrong password:
                          DB lookup -> Argon2id verify -> error     (~150 ms)
```

Even though both cases display **"Invalid login credentials,"** an adversary can repeat requests and analyze timing distributions to infer whether an account exists.

This is a **timing side channel**. The consequence is *account enumeration*, which feeds subsequent credential stuffing or targeted phishing.

### Defense goes beyond wording

For missing accounts and wrong passwords, examine **overall external behavior**:

- Identical HTTP status and JSON body when policy requires hiding the distinction.
- Never set account-specific cookies, headers, challenges, or error codes only for real accounts.
- Never let one branch return immediately while the other always runs an expensive KDF.
- Ensure rate limiting, CAPTCHAs, password reset, or notification emails do not trigger observably only for real accounts.
- Test across many samples and load levels; never conclude from a single measurement.

**Absolute equality of network latency cannot be guaranteed.** Databases, caches, schedulers, hash versions, and distributed infrastructure all introduce jitter. The goal is shrinking exploitable gaps alongside layered mitigations.

## 7. Dummy verifier: making missing-account paths more comparable

A common technique is a **dummy password verifier**: a valid hash string of a service-prepared random password used when no account is found.

```mermaid
flowchart TD
    A[Receive identifier and password] --> B[Validate input and rate limit]
    B --> C[Lookup account]
    C --> D{Account exists?}
    D -->|Yes| E[Select real verifier]
    D -->|No| F[Select precomputed dummy verifier]
    E --> G[Run password KDF verify]
    F --> G
    G --> H{Account allowed and password matched?}
    H -->|No| I[Same generic login error]
    H -->|Yes| J[Proceed to MFA or issue session]
```

In the missing-account branch, the application **still executes a KDF call**, yet **never allows a successful login** because no account exists. This narrows the huge gap between "return immediately" and "hash then return."

However:

- The dummy verifier must be generated **once at startup or loaded from managed test/service config**, never re-hashed per missing username request.
- Its cost should **represent** the active configuration. Legacy records with lower/higher costs can still create distinct latency clusters; evaluate this during migration.
- Executing dummy KDFs consumes RAM/CPU; without traffic caps, bots sending random usernames can cause DoS.
- Never rely on a dummy hash to claim complete timing side-channel immunity. DB lookup/cache gaps, account states, and post-verify policies still require testing.
- A dummy hash is never a "master password" granting access. Even if a candidate coincidentally matched the dummy, missing accounts **must be rejected**.

**Adding fixed `sleep()` or random jitter to mask unbalanced branches is discouraged.** These tricks inflate latency, tie up connections longer, and still leak statistical signals over many samples. Comparable execution paths, capacity controls, and empirical measurement form a far sounder foundation.

## 8. Python: timed verification, dummy verifier, and error classification

The example below illustrates only the core logic **after the data layer looks up the account**. A real HTTP framework must measure lookup/queue time as well and enforce rate limiting, authorization, and MFA before issuing sessions.

```python
import secrets
import time
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class Outcome(Enum):
    AUTH_FAILED = "auth_failed"
    PASSWORD_OK = "password_ok"
    AUTH_UNAVAILABLE = "auth_unavailable"


@dataclass(frozen=True)
class Account:
    password_hash: str
    login_allowed: bool


hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB, benchmark example
    parallelism=1,
)

# Prepared once; never re-hash on every missing-account request.
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
MAX_PASSWORD_BYTES = 1024


def verify_login_core(
    account: Account | None,
    candidate: str,
) -> tuple[Outcome, float]:
    # Illustrative input policy is raw UTF-8; if using NFC
    # or legacy handling, version it consistently.
    if not isinstance(candidate, str):
        raise ValueError("Password must be a string")
    if len(candidate.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long")

    selected_hash = (
        account.password_hash
        if account is not None
        else DUMMY_HASH
    )

    started = time.perf_counter_ns()
    try:
        matched = hasher.verify(selected_hash, candidate)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError):
        # Do not treat corrupt hashes or backend errors as wrong passwords.
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
        return Outcome.AUTH_UNAVAILABLE, elapsed_ms

    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000

    # Never accept missing or disallowed accounts,
    # even if dummy verifier or real password matches.
    if account is None or not account.login_allowed or not matched:
        return Outcome.AUTH_FAILED, elapsed_ms

    # Password verification only; do not issue session if MFA remains.
    return Outcome.PASSWORD_OK, elapsed_ms


if __name__ == "__main__":
    stored = hasher.hash("Passphrase kiểm thử có dấu")
    account = Account(password_hash=stored, login_allowed=True)

    assert verify_login_core(
        account, "Passphrase kiểm thử có dấu"
    )[0] == Outcome.PASSWORD_OK
    assert verify_login_core(
        account, "Sai mật khẩu"
    )[0] == Outcome.AUTH_FAILED
    assert verify_login_core(
        None, "Sai mật khẩu"
    )[0] == Outcome.AUTH_FAILED
```

**Important property:** returning `elapsed_ms` is solely for observability aggregation into metrics; never send per-account timing to the frontend, and never log passwords or hashes. `AUTH_UNAVAILABLE` covers corrupted hashes or failed verification execution, rather than disguising them as "wrong password." If DB or secret-manager reads fail, those layers must also fail as service errors, **never fail-open**.

This is an **educational pattern**, not a complete production endpoint. Real applications require online guessing protection, concurrent KDF caps, error message controls, session/MFA, versioned input policies, cache/cookie safeguards, and handling account changes mid-verification.

## 9. Queuing and concurrent load can matter more than a single hash

When many users log in simultaneously, each Argon2id or scrypt operation holds resources for a noticeable duration. For example **by configuration**, 16 concurrent Argon2id calls at `m=65536` require KDF memory near:

\[
16 \times 64\ \text{MiB} = 1024\ \text{MiB} = 1\ \text{GiB}.
\]

That covers only Argon2id's primary working memory, **excluding** the runtime, requests, thread stacks, buffers, and co-located services. If a container only has 2 GiB RAM and most is already allocated, letting 16 verifications run in parallel can exceed the budget.

### Three distinct notions of concurrency

1. **`p` in Argon2id or scrypt:** how the algorithm parallelizes work **inside a single KDF call**.
2. **Concurrent KDF tasks:** multiple verification/hashing operations executing simultaneously across one or more workers.
3. **Waiting HTTP requests:** may exceed active KDF tasks because requests sit in queues.

A sound design requires:

- **Capping active KDF tasks** per measured RAM/CPU, using semaphores, bounded executors, or worker pools.
- **Bounded queues** and explicit timeouts; never queue login requests unboundedly.
- **Rate limiting/admission control** ahead of expensive KDFs using signals applied consistently to existing and missing accounts.
- **Monitoring** busy KDF slots, queue wait, CPU saturation, memory pressure, OOM-kills, p95/p99, and 429/503 rates.

When capacity is exceeded, return overload/rate-limit errors per API contract; **never drop work factor per request, skip verification, or let users in through a weak fallback path**.

### Process-level concurrency cap pattern

The snippet shows how to bound active verifications inside one process. Fixed numbers cannot be treated as universal standards: `MAX_ACTIVE_KDF` must come from RAM/CPU budgets and load tests.

```python
import threading

MAX_ACTIVE_KDF = 4  # Illustrative example, not a production value
kdf_slots = threading.BoundedSemaphore(MAX_ACTIVE_KDF)


def verify_with_limit(account: Account | None, candidate: str):
    # HTTP layer should enforce rate limits and input validation beforehand.
    if not kdf_slots.acquire(blocking=False):
        return "OVERLOADED", None

    try:
        return verify_login_core(account, candidate)
    finally:
        kdf_slots.release()
```

**Limitation of this example:** a semaphore bounds only **one process**. If the deployment runs 8 workers or multiple pods, total KDF executions multiply accordingly; compute RAM/CPU quotas and concurrency across the deployment. In async frameworks, avoid running blocking CPU/RAM-heavy KDFs directly on the event loop; offload to a bounded executor.

When `verify_with_limit` returns `OVERLOADED`, that is service overload, **not a wrong password**. Mapping to 503 or another throttling status depends on the API contract; reserve 429 for when client rate-limiting policies actually trigger.

## 10. Using capacity estimates without confusing them for p99 guarantees

In a steady-state system, Little's Law relates **arrival rate**, **average items in system**, and **average residence time**:

\[
L = \lambda W.
\]

Suppose a service handles an average of 40 verifications/sec, and each KDF runs an average of 0.15 seconds once it gets a slot. The **average active KDF count** is roughly:

\[
L_{\text{KDF}} \approx 40 \times 0.15 = 6.
\]

This is strictly a **steady-state average estimate**; it does not predict peak concurrency, queue wait, peak memory, or p99. Bursts, rehashing, heterogeneous legacy hash costs, or CPU throttling can cause much longer waits.

Therefore, **never multiply throughput by mean time, provision that exact slot count, and omit headroom**. Pair estimates with load testing, spike simulation, failure injection, and production-like hardware measurement.

## 11. Rehashing at login: security benefits and latency cost

A system may hold Argon2id records with older costs, or legacy bcrypt/PBKDF2/scrypt records. When a user logs in:

1. **Read the algorithm and parameters stored in the verifier**; verify using the exact recipe that produced the old hash.
2. If the password fails, reject normally and **do not rehash**.
3. If it matches and the record needs upgrading, compute a **new hash from the entered password** using the current algorithm/cost and a fresh salt.
4. Update the DB conditionally to avoid overwriting concurrent password changes.
5. Continue MFA or session issuance once login policies are satisfied.

```mermaid
flowchart TD
    A[Login with legacy hash] --> B[Verify with old cost and algorithm]
    B --> C{Password matches?}
    C -->|No| D[Return generic login error]
    C -->|Yes| E{Hash needs upgrade?}
    E -->|No| F[Continue MFA/session]
    E -->|Yes| G[New hash from entered password and fresh salt]
    G --> H[Conditional update by record version]
    H --> F
```

**Performance impact:** logging in on a legacy record incurs **old verify + new hash**, whereas already-upgraded accounts only verify. If many users log in for the first time right after deploying a new configuration, p95/p99, CPU, and RAM can surge noticeably.

### Rehashing does not justify storing plaintext temporarily for background jobs

Plaintext passwords should exist **only within the scope strictly needed**. Avoid persisting passwords into durable queues, job messages, logs, or async retries just to "reduce login latency": those mechanisms inadvertently create plaintext password stores.

To bound upgrade cost, enforce a **rehash concurrency budget**, perform upgrades inside valid authentication flows, or defer until the user's next login without retaining secrets long-term. Accept that legacy hashes remain until successfully rehashed; never mark `status=upgraded` solely because code configs changed.

**You cannot upgrade stored passwords by hashing the old verifier string again and pretending it equals hashing the password.** Algorithm migration must verify the original password first; inactive accounts may require a password reset flow.

### Legacy parameters also affect timing

Low-cost bcrypt hashes may verify faster than new Argon2id costs, or vice versa; account cohorts can show distinct timing distributions. Factor this into **timing enumeration assessments** and migration plans. A dummy verifier representing a single config will not eliminate disparities across all legacy algorithms.

## 12. Consistent error handling and responses under secure design

Not every failure is "wrong password." Classify internally and map to controlled external responses:

| Situation | Conclusion | Typical appropriate response |
| --- | --- | --- |
| Account does not exist | No valid identity | **401** with generic login message |
| Account exists, wrong password | Verification mismatch | **Same 401**, error code, and body as above |
| Login disallowed by policy | Access not granted | Typically keep generic message when account state is sensitive |
| Rate limit exceeded | Request not admitted for verification | **429** where appropriate, without revealing account existence |
| Out of KDF slots / DB disconnect | Verification could not run | **503** or corresponding service error; never report wrong password |
| Corrupt verifier / unsupported format | Cannot process safely | Generic service error, log internal reason |
| Password matched, MFA remaining | Password verification insufficient for session | Transition to limited-scope MFA challenge |

These are **suggested design choices**, not a mandate that every API use identical status codes. What matters is that **sensitive distinctions observable externally must not leak via status, body, headers, cookies, or easily exploited timing**.

If **pepper** retrieval from the secret manager fails, never fall back to verifying without pepper. If the Argon2id library errors out, never treat it as a mismatch and skip alerts; operations must see real infrastructure failures. Every failure path must guarantee no valid session is issued.

### Public response example

```json
{
  "code": "AUTH_FAILED",
  "message": "Invalid login credentials.",
  "request_id": "req_72b9a"
}
```

`request_id` should be a correlation ID containing no email, password, token, or hash; it helps support look up access-controlled logs. For service errors, return a code such as `AUTH_UNAVAILABLE` with "Login temporarily unavailable," rather than exposing stack traces or Argon2id versions.

## 13. Iterative measurement and latency tuning workflow

A latency improvement plan should not begin by cutting KDF cost. Follow a structured process:

**Round 1 — Establish a baseline.** Measure end-to-end API p50/p95/p99, throughput, 401/429/503 rates, CPU/RAM, queue wait, legacy hash share, and MFA/session step latencies.

**Round 2 — Decompose by stage.** Instrument lookup, KDF, rehash, policy, and session creation; keep secrets and high-cardinality identifiers out of traces.

**Round 3 — Test sensitive disparities.** Use synthetic existing/non-existent accounts, identical wrong passwords, under identical load. Compare latency distributions and full HTTP responses to spot early-return branches or differing cache/rate-limit behaviors.

**Round 4 — Control capacity.** Cap concurrent KDF tasks, bound queues, enforce timeouts, and add admission/rate limiting. Establish actual RAM budgets rather than relying solely on `memory_cost`.

**Round 5 — Evaluate security costs.** On production-representative hardware, benchmark approved Argon2id/scrypt/bcrypt/PBKDF2 profiles. Never drop costs below safe thresholds just to hit a target p99; consider scaling resources, architectural improvements, and load policies.

**Round 6 — Test migration and rollout.** Simulate realistic fractions of users requiring rehashes; roll out in phases, monitor impact, and maintain abort thresholds and rollback plans.

**Round 7 — Periodic review.** Server performance, adversary hardware, and requirements evolve; re-evaluate cost thresholds and SLOs periodically or after incidents.

### Defining SLOs properly

Suppose an organization **chooses** a login API p95 target for users in a particular network region. The SLO must specify:

- Measurement boundaries: server processing or client end-to-end?
- Request mix: failed logins, successful logins, MFA-required, rehashes, overload?
- Load profile and environment; which client cohort/region if client-measured?
- Error budget, saturation behavior, and evaluation window?

Never use **a single measurement on a successful login** to conclude all users experience the same latency. Login targets must also account for bot protection and safe degradation when downstream dependencies fail.

## 14. Performance and security test matrix

| Test case | Expected result |
| --- | --- |
| Valid login with current Argon2id cost | Succeeds or transitions to MFA; KDF time measured |
| Existing account, wrong password | Generic message, no session issued |
| Non-existent identifier | Same error code/status/body as wrong password, bounded timing disparity |
| Dummy verifier matches by coincidence | Still rejected because no account exists |
| Disabled account | Does not leak sensitive status to unauthenticated callers |
| Corrupted hash or unsupported legacy algorithm | Service/recovery error, never fail-open |
| Secret manager denies pepper read | Never skips pepper; emits safe operational error |
| Unicode passwords with diacritics or emojis | Applies record's input policy accurately, no silent truncation/trimming |
| Oversized password input | Rejected before KDF spend, generic rule independent of account |
| Burst of random identifiers | Rate limiting and concurrency caps keep RAM/CPU bounded |
| 16 concurrent KDFs at 64 MiB memory cost | Measure actual peak RSS, not only 1 GiB estimate |
| Legacy account needing verify + rehash | Separate rehash metrics; never overwrites newer hashes |
| Good p95 but spiking p99 | Investigate queue wait, CPU throttling, downstream before cutting cost |
| Temporary MFA outage | Never bypasses MFA or issues full tokens |
| Timing comparison with/without account | Multi-sample measurement checking headers/cookies/rate limits too |
| Login logs and APM | Free of passwords, salts, peppers, verifiers, or tokens |

### Never test with real passwords

Use **synthetic accounts and synthetic passwords** in test environments, optionally generating multiple legacy cost cohorts for simulation. Never extract passwords from production logs, request bodies, or user memory for benchmarks.

When simulating high login concurrency, set **load caps, duration limits, and kill switches**; an uncontrolled KDF stress test can exhaust real system resources.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using plain SHA-256 to hit sub-millisecond logins | Exposed hashes are rapidly cracked | Use dedicated password hashing, measure, and provision resources appropriately |
| Reporting only mean latency | Hides p95/p99 spikes and queue wait | Measure percentiles, throughput, and error rates |
| Benchmarking a single verify on a laptop | Misses production RAM/CPU contention | Load-test on representative environments and quotas |
| Summing stage p95s as API p95 | Misrepresents distribution properties | Measure end-to-end p95 directly |
| Missing accounts return immediately while real ones run KDF | Account enumeration timing leak | Consider dummy verifier, protect responses, test across samples |
| Adding fixed `sleep` to "equalize time" | Fails to eliminate side channel, holds connections open | Align processing paths, cap load, evaluate statistically |
| Generating a fresh dummy hash per request | Wastes RAM/CPU and heightens DoS risk | Precompute dummy verifier once and reuse safely |
| Unbounded concurrent KDF executions | OOM, timeouts, and deep queues | Cap concurrency, queues, and rate limits |
| Increasing worker counts indiscriminately | Aggregate KDF RAM exceeds memory limits | Budget across pods/processes and measure RSS |
| Raising cost while ignoring rehash load | Legacy logins slow down unexpectedly | Benchmark verify+rehash, roll out in phases |
| Pushing passwords into job queues for background rehash | Creates new plaintext password storage/transit exposure | Rehash within valid processing scope; never store passwords for later |
| Treating KDF/pepper errors as wrong passwords | Masks outages and causes user retry storms | Classify `AUTH_UNAVAILABLE`, fail closed |
| Lowering work factors dynamically under peak load | Produces weak or inconsistent verifiers | Admission control, capacity planning, policy-driven cost changes |
| Issuing sessions on password match while MFA remains | Bypasses mandatory authentication factor | Grant full access only after MFA completes |

## 16. Case study exercises

### Scenario A — Good p50, terrible p99

At low load, Argon2id `verify` p50 is ~120 ms. During peak hours, API p99 hits 4 seconds even though KDF compute metrics barely budge.

**Question:** What should be checked before lowering hash cost?

**Suggested answer:** Separate queue wait from KDF compute time; check CPU throttling, active KDF slots, worker pools, DB connections, downstream MFA, and rehash share. If slowdowns stem mainly from queuing, cutting cost may reduce load at the expense of offline guessing resistance; address capacity controls and architecture first.

### Scenario B — Timing reveals accounts

Non-existent emails fail in 8 ms, while existing emails with wrong passwords fail in 180 ms. Both receive `401 AUTH_FAILED`.

**Question:** Can accounts be enumerated?

**Suggested answer:** Yes. A substantial timing gap is a side channel despite identical bodies. Consider running a dummy verifier for missing accounts, enforce rate limits, and compare distributions across multiple samples. Never claim the problem is completely solved solely by adding one dummy computation.

### Scenario C — KDF memory under concurrency

A container has ~512 MiB of RAM budgeted for KDF, using Argon2id at 64 MiB. The team wants 20 concurrent KDF tasks.

**Question:** Is this reasonable?

**Suggested answer:** Configured memory alone is `20 × 64 = 1280 MiB`, exceeding 512 MiB. Cap concurrency below the theoretical ceiling `512/64 = 8`, account for overhead, and measure actual peak RSS under load.

### Scenario D — Rehashing slows logins after rollout

The system raised its Argon2id work factor. On launch day, most accounts hold legacy hashes and must both verify and rehash, spiking login p95.

**Question:** What preparations are needed?

**Suggested answer:** Load-test with realistic legacy account ratios, measure old verify + new hash, cap rehash concurrency, use conditional DB updates, and roll out gradually. Never store plaintext passwords in queues for background rehashing.

### Scenario E — "Timing equalization" causes DoS

A team added dummy Argon2id for all non-existent emails, then noticed bots sending tens of thousands of random names spiking CPU/RAM.

**Question:** Is removing the dummy verifier sufficient?

**Suggested answer:** Not necessarily. Removing it reopens the timing side channel. Design pre-KDF rate limiting, bounded queues, concurrent KDF limits, and anomaly monitoring; choose a balanced approach after load testing and threat modeling.

### Scenario F — Infrastructure error reported as wrong password

The application fails to fetch pepper from the secret manager but returns `AUTH_FAILED`, causing users to keep retrying while operations remains blind to the cause.

**Question:** What response is more appropriate?

**Suggested answer:** The system could not verify, so return `AUTH_UNAVAILABLE` or a generic service error without leaking secrets or failing open. Log a sanitized internal reason, monitor error rates, and restore secret-manager connectivity.

## 17. Pre-launch checklist for login latency

1. **Define clear SLOs:** p50/p95/p99, measurement boundaries, request mix, and acceptable error rates.
2. **Keep dedicated password hashing:** Argon2id or appropriate algorithm, unique salts, and benchmarked costs; never swap in plain SHA-256 to shave latency.
3. **Decompose latencies:** network, request queue, DB lookup, KDF verify, policy, rehash, MFA, and session.
4. **Measure on representative hardware:** CPU quota, RAM, libraries, workers/pods, peak load, and legacy hash cohorts.
5. **Observe KDF costs:** runtime, native RSS/peak memory, concurrency, CPU throttling, queue wait, and OOMs.
6. **Evaluate timing enumeration:** existing vs. non-existent accounts, wrong passwords, HTTP body/headers/cookies, rate-limit policies, and dummy verifiers.
7. **Control online abuse:** rate limiting, bounded queues, timeouts, admission control, and KDF slot allocations.
8. **Classify errors properly:** bad credentials separated from corrupt hashes, DB errors, missing peppers, and overload; never fail-open.
9. **Respect password inputs:** byte caps, consistent Unicode/UTF-8 policies, no silent trimming/casefolding/truncation.
10. **Never skip MFA:** password verification is one stage; valid sessions require remaining policy steps.
11. **Plan upgrades carefully:** verify old hash then rehash on correct password, conditional updates, budget extra cost during rollout.
12. **Protect metrics and logs:** never log passwords, peppers, tokens, full hashes, or request bodies; keep user identifiers out of metric labels.
13. **Test failures and bursts:** measure under rate limits, DB/KMS outages, dummy-verifier spam, and high migration rates.
14. **Review periodically:** login volumes, hardware speed, product needs, and cryptographic recommendations shift over time.

**Login latency is a property of the whole system, not just password hash computation time.** A sound design measures each stage, maintains strong enough costs to slow offline guessing, avoids timing leaks, caps expensive KDF load, and handles rehashing cleanly. Choosing configurations from benchmarks, threat models, and realistic SLOs keeps logins responsive without sacrificing foundational password protections.
