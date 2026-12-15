# Test timing: detecting timing leaks in password verification

A login API responds very quickly when a username does not exist, yet takes several hundred milliseconds when the username exists and the password is wrong. An outsider can send multiple requests, measure response times, and infer which accounts are registered. Even if the response body always says "Invalid credentials", timing differences can still leak information.

A **timing side-channel** is an information leak through the time taken to execute an operation. For password hashing, execution time can depend on code branches, algorithms, work factors, account state, database/cache hits, pepper/KMS calls, MFA, or rehashing. **Timing testing** is the practice of measuring, comparing, and analyzing these differences to locate execution paths that could reveal secrets or authentication states.

The **Security Cryptography Password Hashing** module covers storing and verifying passwords securely against offline guessing risks, distinguishing password hashing from standard encryption, and comparing Argon2id, bcrypt, scrypt, and PBKDF2; along with practicing salting, cost tuning, hash upgrades, and login-flow protection. This **"Test timing"** lesson belongs to the **Security Testing** chapter and focuses on testing timing side-channels in password verification and related endpoints.

Core principle: **do not let response time disclose account existence, sensitive state, or unauthorized verification branches**. Use properly designed verification APIs, perform equivalent work across branches that must be hidden, inspect timing distributions statistically, and preserve rate-limiting controls so testing does not cause overload.

## 1. What is a timing side-channel?

In a system, two requests can return the exact same status code and message while taking different amounts of time:

| Request | Execution flow | Illustrative duration |
| --- | --- | ---: |
| Non-existent username | Lookup returns no row, returns error immediately | 4 ms |
| Existing username, wrong password | Lookup finds row, runs Argon2id, then returns error | 180 ms |

If this difference is consistent, an attacker can probe many usernames and classify accounts based on timing. The numbers above are purely illustrative; actual timing depends on network, CPU, database, cache, and concurrent load.

Timing side-channels are not limited to password verification. They can appear in:

- Login: account exists/does not exist, password correct/incorrect, account locked/disabled.
- Password reset: whether an email is registered.
- MFA: valid code, wrong code, or factor not enrolled.
- API key lookup: key ID exists, revoked, or invalid.
- Pepper lookup: key version cached vs. KMS error.
- Rehash: legacy verifier needing a new hash vs. already compliant with policy.
- Recovery: token exists, expired, already used, or belongs to another account.

**Not every timing difference is a vulnerability.** You must determine what an attacker can observe, which values need protection, whether the difference is repeatable, and whether it is remotely exploitable under realistic conditions.

## 2. Threat model for timing tests

Before measuring, establish:

1. **Attacker:** Can requests be sent from the Internet, an internal network, or only from an authenticated service?
2. **Observables:** Status codes, response bodies, headers, connection behavior, latency, or retry counts?
3. **Protected information:** Account existence, password match, account state, MFA enrollment, algorithm/cost, or key version?
4. **Measurement budget:** How many measurements can an attacker take before rate limits or account protections trigger?
5. **Noise:** How large is the jitter from CDN, proxy, mobile networks, autoscaling, DB caches, and CPU scheduling?
6. **Impact:** If leaked, does it enable account enumeration, targeted phishing, credential stuffing, privileged account identification, or security posture inference?

A good timing test does not merely report "request A is slower than request B". It specifies **the exact factor differing between the two request groups**, how other variables were controlled, and the security significance of the finding.

### Threat model example

| Attribute | Example |
| --- | --- |
| Asset | List of valid accounts |
| Entry point | Public POST /login |
| Attacker capability | Send chosen usernames with wrong passwords and measure response latency |
| Observable | Status, body, headers, and time to response |
| Security objective | Do not distinguish account existence across failed responses |
| Primary risk | Account enumeration aiding phishing/credential stuffing |
| Control | Generic responses, dummy KDF, rate limiting, and monitoring |
| Test | Compare timing of existing synthetic test accounts vs. non-existent usernames |

## 3. Code branches that can leak information

A login flow can branch at many points:

```mermaid
flowchart TD
    A[Login request] --> B[Validate request]
    B --> C[Lookup account]
    C --> D{Account exists?}
    D -->|No| E[Unknown account path]
    D -->|Yes| F[Read verifier and account state]
    F --> G{Disabled or locked?}
    G -->|Yes| H[Locked account path]
    G -->|No| I[Password KDF verify]
    I --> J{Password match?}
    J -->|No| K[Wrong password path]
    J -->|Yes| L[MFA / rehash / session]
    E --> M[Generic failure response]
    H --> M
    K --> M
    L --> N[Authenticated or MFA challenge]
```

Failure paths returning the exact same message can still differ in execution time:

- Non-existent account: skips KDF execution.
- Existing account: runs KDF based on the verifier stored in the database.
- Locked account: may return early before KDF.
- Disabled account: may call another service or skip MFA.
- Malformed verifier: parser fails before KDF.
- Unreachable pepper: waits on KMS timeout before failing.

**The goal is not to force every request in the application to take the exact same number of milliseconds.** The goal is to reduce differences that reveal sensitive information across attacker-observable boundaries.

## 4. Account enumeration via response time

A common mistake is matching only the response body:

```text
Unknown account:
  lookup -> no row -> return 401

Known account + wrong password:
  lookup -> read verifier -> Argon2id verify -> return 401
```

Both return HTTP 401, yet the second path runs an expensive KDF computation. If the timing distributions separate clearly, an attacker can classify accounts.

### Pairs to compare

| Group A | Group B | Security question |
| --- | --- | --- |
| Existing account + wrong password | Non-existent account | Can usernames be enumerated? |
| Disabled account | Non-existent account | Can an attacker infer an account once existed? |
| Locked account | Existing account + wrong password | Can lock status be inferred? |
| MFA-enrolled account | Non-MFA account, both wrong password | Can MFA enrollment be inferred? |
| Registered reset email | Unregistered reset email | Can emails be enumerated? |
| Valid reset token | Wrong/expired token | Can token state be inferred? |

Only test pairs relevant to your threat model and response contract. For example, a correct password leads to an MFA challenge or session creation, so timing differences relative to a wrong password can be expected business behavior. Do not force distinct authorization outcomes into identical responses solely to equalize timing numbers.

## 5. KDF timing and constant-time comparison

Password KDFs are designed to make every password attempt computationally expensive. Under the same algorithm and parameters, verification time for correct vs. wrong passwords is usually similar because both execute the KDF. However:

- Implementations may parse/validate formats before running the KDF.
- Some APIs throw exceptions on mismatch, and exception paths should not be assumed to have identical timing.
- Hashes using different algorithms or costs will take different times.
- Very long or short password inputs can slightly affect preprocessing cost.
- A successful match may trigger rehashing, MFA, session creation, or auditing.
- Native libraries, CPU throttling, and memory pressure introduce variance.

### Using the library's verify API

Prefer the `verify` API from a maintained, reviewed password hashing library. This API typically handles format parsing, running the KDF with the stored salt/cost, and comparing results appropriately.

Do not write your own:

```python
# Unsafe: computing a digest manually and comparing with a string operator.
if computed_hash == stored_hash:
    allow_login()
```

Instead, use the dedicated verification function:

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import secrets

hasher = PasswordHasher()

def password_matches(candidate: str, stored_verifier: str) -> bool:
    try:
        return hasher.verify(stored_verifier, candidate)
    except VerifyMismatchError:
        return False
```

This is a minimal example. Production still requires format/cost allowlist validation, input byte limits, KDF admission control, and separate handling for unavailable errors. Never collapse every exception into a mismatch.

### Constant-time comparison

When an application compares two fixed-length MACs or digests directly, use the standard library's constant-time comparison function rather than normal byte/string equality:

```python
import hmac

def compare_fixed_length_mac(expected: bytes, supplied: bytes) -> bool:
    if len(expected) != len(supplied):
        return False
    return hmac.compare_digest(expected, supplied)
```

`compare_digest` reduces byte-position leaks when comparing appropriate values. It **does not make the entire endpoint constant-time**, does not mask database lookup/KDF/MFA timing, and does not replace a password KDF verify API.

Do not use standard string comparisons for digests, and do not rely on a timing test as sole proof that a library is constant-time. Rely on the documented API and guarantees of the chosen implementation.

## 6. Dummy KDF for non-existent accounts

A common mitigation against account enumeration:

1. If the account exists, read the verifier and run normal password KDF verification.
2. If the account does not exist, run verification against a pre-generated **dummy verifier** using the current KDF profile.
3. Return the same generic failure response for both branches.

A dummy verifier is the hash of a random secret created solely for this purpose. The application does not need to know that secret at verification time; any candidate sent by an attacker will virtually always mismatch. The dummy verifier is not a real account password and must never be used to grant a session.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

hasher = PasswordHasher(
    memory_cost=65536,  # KiB: example only, must be benchmarked
    time_cost=3,
    parallelism=1,
)

# Generated from a random secret during secure provisioning/startup.
# Never use a guessable string or default password.
DUMMY_SECRET = secrets.token_urlsafe(32)
DUMMY_VERIFIER = hasher.hash(DUMMY_SECRET)


def run_dummy_verification(candidate: str) -> None:
    try:
        hasher.verify(DUMMY_VERIFIER, candidate)
    except VerifyMismatchError:
        pass
```

This illustrates the mechanism, not a complete production deployment. In real systems, the dummy verifier should be generated with a CSPRNG under clear lifecycle management; never write the secret used to generate it to logs or public configs. The application must discard any match result from the dummy path and **never** treat a dummy match as successful authentication.

### Dummy KDF does not guarantee identical timing

It only eliminates the glaring "no account means no KDF" disparity. Differences can still arise from:

- Database hits/misses, index/cache state, and connection pooling.
- Legacy verifiers using bcrypt, PBKDF2, or scrypt with different costs.
- Locked/disabled accounts branching early.
- Pepper/KMS key lookups and caches.
- Rehashing, MFA, risk engines, and session stores.
- Request validation, rate limiting, and network scheduling.

Never claim a dummy KDF makes an endpoint strictly constant-time. Measure end-to-end distributions and evaluate distinguishability under your threat model.

### Locked and disabled accounts

If policy requires hiding whether an account is locked or disabled, do not return early with a distinct response before the KDF while valid active accounts run the KDF on wrong passwords. You can execute the dummy verifier for the locked/disabled path and return the same generic failure response. Enforce KDF concurrency caps and rate limits, as attackers may deliberately target such accounts to exhaust resources.

If business requirements mandate notifying the user after they prove account ownership, do so at an authenticated step (for example, after valid password and MFA), rather than leaking status during a failed password attempt.

### Cost and DoS

A dummy KDF consumes CPU and RAM just like a real KDF. An attacker can send thousands of random usernames to force the server to run dummy KDFs at scale. Therefore, you must:

- Rate limit by source and global capacity.
- Cap KDF concurrency.
- Validate input size before the KDF.
- Use a bounded queue or fail fast.
- Monitor unknown-account request ratios and dummy KDF utilization.
- Avoid slashing dummy cost drastically just to save resources.

When overloaded, reject cleanly with 429/503 per policy; do not disable the dummy KDF and silently reopen a timing leak without review.

## 7. Heterogeneous hashes: legacy algorithms can leak state

During migration, a database may hold mixed verifier cohorts:

| Account cohort | Verifier | Relative timing |
| --- | --- | --- |
| New accounts | Current Argon2id profile | Memory-hard, matches current profile |
| Legacy accounts | Old bcrypt cost | CPU cost per bcrypt factor |
| Other legacy accounts | Old PBKDF2 iterations | CPU cost per iteration count |
| Migrated accounts | Newer scrypt profile | Memory-hard, per N/r/p |

If cohort timings differ significantly, an attacker can infer the **algorithm cohort or migration status** even without knowing any password. Sometimes this is benign; other times it reveals older accounts, privileged accounts, or weaker protection tiers.

### Reducing differences across cohorts

- Establish a time-bound migration plan using rehash-on-login after successful password verification.
- Do not support weak legacy verifiers indefinitely.
- For non-existent accounts, run a dummy verifier matching the chosen policy.
- Test timing for each cohort across the same endpoint and network path.
- Consider response normalization or a minimum-work strategy if required by the threat model and supported by capacity.
- Do not blindly run dummy KDFs for every cohort; cumulative cost can amplify DoS risk.

### You cannot simply pick the slowest hash for every branch

Running an extremely expensive KDF for non-existent accounts can make the unknown branch slower than real accounts, creating a new distinguishing signal and widening the DoS surface. When multiple cost profiles coexist, design around real metrics, measure distributions, and budget overall system capacity.

A long-term strategy is reducing the number of supported profiles, converging on one current baseline, and enforcing a legacy retirement deadline. While multiple profiles remain active, accept that timing equalization has limits and layer additional controls.

## 8. Response normalization and minimum response time

Beyond equivalent KDF work, normalize other response dimensions:

- Shared status code and generic error code for password mismatch and unknown accounts.
- Response body that never reveals whether a username exists or is locked.
- Consistent headers and redirects.
- No internal details from database, KMS, or verifier parsers.
- Password reset requests always returning a generic message regardless of email registration.

### Should you sleep so all responses take the same time?

Some systems enforce a minimum response floor by waiting until a fixed deadline before replying. This approach has drawbacks:

- Attackers can flood requests and tie up threads/connections longer.
- Network jitter and queueing still cause distribution differences.
- If KDF execution exceeds the floor, the request is still slower.
- A fixed threshold can be inferred and measured relatively.
- Sleeping is no substitute for proper KDF work or response normalization.

**Do not use sleep as a primary control.** Prefer consistent response structures, equivalent work on hidden branches, rate limiting, and timing tests. If a minimum response floor is used, benchmark it, cap concurrent waiting requests, and evaluate DoS exposure.

## 9. Password length and timing

A KDF accepts password bytes as input. Input length can influence timing to some degree, especially with huge passwords or preprocessing steps.

A safe input policy should:

- Cap maximum bytes before invoking the KDF to protect resources.
- Never truncate passwords to fit a limit.
- Never silently trim or alter Unicode normalization.
- Maintain identical input semantics across registration, login, change, and reset.
- Test boundary values and Unicode inputs.
- Account for the 72-byte bcrypt limit in legacy implementations; that is an input behavior, not verifier length.

If a request exceeds the input cap, the endpoint may reject early. Ensure the error does not disclose account existence and test consistent behavior for known and unknown accounts. Never attempt to run a KDF over hundreds of megabytes just to equalize timing.

## 10. Types of timing tests to perform

No single test covers everything. Break them down by layer:

| Test type | What it measures | Objective |
| --- | --- | --- |
| **Unit/microbenchmark** | Verify API, compare, or parser timing | Detect abnormal code branches in a controlled setup |
| **Integration timing** | DB lookup, KMS, and KDF inside the service | Spot disparities across cohorts or branches |
| **Black-box endpoint timing** | Client-to-response latency | Assess remote distinguishability by an attacker |
| **Load/concurrency timing** | Latency under load and KDF slot exhaustion | Verify admission control, queues, and retries |
| **Regression timing** | Before/after release or policy changes | Catch unintended timing shifts |
| **Cross-region/network timing** | Differences across CDN, proxies, or regions | Confirm findings persist in deployed topologies |

### Unit tests cannot replace black-box tests

A unit test may show matching vs. mismatching verify calls take similar time on a developer laptop while missing a DB cache hit/miss or API gateway discrepancy. Conversely, network noise in black-box tests can obscure a subtle timing-sensitive code branch.

Use multiple layers: unit/integration tests to pinpoint root causes, black-box tests to evaluate realistic observability, and load tests to evaluate behavior under traffic pressure.

## 11. Designing repeatable measurements

A timing measurement should follow a strict protocol:

1. Use an isolated staging environment configured closely to production.
2. Create synthetic test accounts and synthetic passwords; never use real credentials.
3. Define two groups differing strictly on the factor under test.
4. Keep client, region, TLS path, connection reuse, and payload sizes consistent where appropriate.
5. Warm up the application, runtime, DB connection pools, and caches.
6. Randomize request order so Group A does not always run before Group B.
7. Collect sufficient samples across multiple batches; never conclude from one or a few requests.
8. Record latency with a monotonic high-resolution clock.
9. Analyze median, p90/p95, spread, and effect size; inspect histograms/distributions.
10. Repeat at different times and load levels; record code and config versions.

### Variables to control

| Factor | Why it matters | How to control |
| --- | --- | --- |
| CPU frequency/throttling | CPU-bound KDFs can slow down | Use stable nodes/pods, record CPU quotas |
| RAM pressure | Argon2id/scrypt can suffer from allocator/swap contention | Monitor RSS, memory pressure, and swap |
| Database cache | Known vs. unknown lookups may differ | Warm up and test cache-cold/cache-warm separately |
| Connection pool | Initial requests may wait on pool connections | Use consistent client and warmed pools |
| TLS handshake | Fresh connections add latency | Reuse connections or test handshakes separately |
| CDN/proxy | May cache, rate limit, or queue requests | Use the same route and log headers |
| GC/runtime | Pauses create outliers | Collect multiple batches; do not discard outliers arbitrarily |
| Background jobs | Compete for CPU/RAM/DB | Record background load and repeat runs |
| Rate limiter | May delay request groups unevenly | Use approved test quotas; do not disable production controls |
| Autoscaling | Cold starts and pod placement vary | Record pod/region versions and warm up beforehand |

## 12. Timing statistics: median, percentiles, and distributions

Latency is a random variable. A single measurement cannot prove two branches take equal time. Examine the full distribution:

- **Median (p50):** center of the sample, less sensitive to outliers than the mean.
- **p90/p95/p99:** tail latency; essential when queueing or variable load is present.
- **Spread/IQR:** dispersion of the measurements.
- **Effect size:** magnitude of difference between groups relative to variance.
- **Confidence interval:** uncertainty bounds on the estimate.

Never compare means alone. Two groups can share a close median while diverging sharply at p95 due to cache misses or queueing.

### Be careful with p-values

Statistical tests can flag tiny differences as "significant" when sample sizes are large, yet **statistically significant does not automatically mean security-exploitable**. Conversely, failing to reach statistical significance does not prove equal timing; sample size may be too small or noise too high.

When appropriate, use Mann–Whitney U, permutation tests, or bootstrap confidence intervals to evaluate distributions. Pre-register sample size, minimum effect size of interest, and stopping criteria. Avoid p-hacking by re-running tests until a favorable result appears.

### Do not set arbitrary millisecond thresholds

There is no universal rule like "under 5 ms difference is safe." An attacker can collect many samples, reduce noise, or measure from a nearby datacenter. Evaluate findings against the threat model, repeatability, available request budget, and effect size.

## 13. Python: measuring endpoint latency in randomized order

Example using an HTTP client library to compare **existing test account + wrong password** against **non-existent test username**. Run only against staging or authorized environments; configure dedicated test rate limits while preserving safe bounds. Never use production accounts or passwords.

```python
import random
import statistics
import time

import requests


BASE_URL = "https://staging.example.test"
LOGIN_PATH = "/api/login"
KNOWN_TEST_USER = "timing-known-user@example.test"
UNKNOWN_TEST_USER = "timing-never-registered@example.test"
SYNTHETIC_WRONG_PASSWORD = "synthetic-wrong-password-for-timing-test"
SAMPLES_PER_GROUP = 200
WARMUP_PER_GROUP = 10


def send_login(session, username):
    started = time.perf_counter_ns()
    response = session.post(
        BASE_URL + LOGIN_PATH,
        json={
            "username": username,
            "password": SYNTHETIC_WRONG_PASSWORD,
        },
        timeout=10,
    )
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000

    # Keep only generic response metadata; never store raw bodies or headers.
    try:
        public_code = response.json().get("code")
    except (ValueError, AttributeError):
        public_code = None

    return elapsed_ms, (response.status_code, public_code)


def percentile(values, percent):
    ordered = sorted(values)
    index = round((len(ordered) - 1) * percent / 100)
    return ordered[index]


def summarize(values):
    return {
        "n": len(values),
        "p50_ms": round(statistics.median(values), 3),
        "p95_ms": round(percentile(values, 95), 3),
        "p99_ms": round(percentile(values, 99), 3),
    }


with requests.Session() as session:
    # Warm up both groups before collecting samples.
    for _ in range(WARMUP_PER_GROUP):
        send_login(session, KNOWN_TEST_USER)
        send_login(session, UNKNOWN_TEST_USER)

    samples = {"known_wrong": [], "unknown": []}
    public_results = {"known_wrong": set(), "unknown": set()}

    schedule = (
        ["known_wrong"] * SAMPLES_PER_GROUP
        + ["unknown"] * SAMPLES_PER_GROUP
    )
    random.shuffle(schedule)

    for group in schedule:
        username = (
            KNOWN_TEST_USER
            if group == "known_wrong"
            else UNKNOWN_TEST_USER
        )
        elapsed_ms, public_result = send_login(session, username)
        samples[group].append(elapsed_ms)
        public_results[group].add(public_result)

    print("known_wrong:", summarize(samples["known_wrong"]))
    print("unknown:", summarize(samples["unknown"]))
    print(
        "same_public_result:",
        public_results["known_wrong"] == public_results["unknown"],
    )
```

### Interpreting the results

- `same_public_result` checks generic status/code only; it does not prove the entire response is identical.
- Compare p50/p95/p99 and distributions across both groups; never conclude from a single run.
- Run multiple batches, vary order, maintain the same network path, and inspect outliers.
- If status, body, or headers differ, that may be an enumeration leak independent of timing.
- Never print real usernames, passwords, verifiers, cookies, or authorization headers into reports.

Endpoint measurements should avoid storing raw response bodies or headers in datasets if they could contain sensitive fields. Use synthetic accounts and export only selected metadata.

## 14. Python: verifying the response contract

Timing is only part of the picture. Failure responses for known vs. unknown accounts must also be checked:

```python
def assert_generic_login_failure(known_result, unknown_result):
    # Results are normalized before entering the assertion.
    assert known_result.status_code == unknown_result.status_code
    assert known_result.public_error_code == unknown_result.public_error_code
    assert known_result.redirect_target == unknown_result.redirect_target


def assert_no_secret_fields(event):
    forbidden = {
        "password",
        "password_candidate",
        "password_verifier",
        "pepper",
        "session_token",
        "reset_token",
    }
    assert forbidden.isdisjoint(event.keys())
```

This is pseudocode for contract testing; exact fields depend on your API. Do not mechanically compare cookies/session headers when success and failure responses differ by business logic. Test the exact **failure pair that must remain indistinguishable** and document any intentional public differences.

## 15. Timing testing for password reset

Password reset is a frequent account enumeration vector:

```text
POST /password-reset
  registered email     -> lookup -> generate token -> send email -> respond
  unregistered email   -> lookup -> respond immediately
```

If a registered email causes the API to wait on a mail provider or token generation, latency can differ dramatically.

### Controls

- Return a generic message: "If the information matches an account, recovery instructions will be sent."
- Keep response paths structurally similar for existing and non-existing accounts.
- Offload email delivery to an outbox/queue after writing required state; avoid blocking the HTTP request on the mail provider when architecture permits.
- Rate limit by source and account key; prevent email/SMS flooding.
- Never log emails/tokens or put them in trace baggage.
- Ensure tokens cannot be consumed by GET requests or email link scanners.
- Test known/unknown latency alongside response contracts over the same network path.

Never generate a reset token for a non-existent account and store it in a fake account just to balance timing. Any dummy work must produce zero side effects that could grant access or trigger erroneous notifications.

## 16. Timing of account states and MFA

Sensitive account states include:

- Disabled by an administrator.
- Locked by risk policy.
- MFA not enrolled.
- Forced password reset required.
- Under investigation or login-restricted.

Returning distinct errors or timings per state can leak internal posture. Decide which states may be surfaced publicly and which must be consolidated.

### Do not homogenize every business state

A user submitting the correct password may receive an MFA challenge; a user submitting a wrong password receives a failure. That distinction is required for multi-factor authentication. However, on a wrong password, never reveal whether the account has MFA enrolled.

Similarly, a disabled account may require distinct internal audit or recovery handling, while the public response remains a generic login error. Record categorized internal audit events without forcing the public API to disclose the reason.

## 17. Timing during algorithm migration and parameter upgrades

When a database holds multiple verifier types, verification time can reflect the scheme or cost:

- bcrypt cost 10 vs. cost 14 takes different time.
- Different PBKDF2 iteration counts incur different CPU cost.
- Different Argon2id memory/time/parallelism parameters affect latency and RAM.
- Different scrypt N/r/p values affect memory and CPU.

This can disclose migration state or policy cohort. However, running an extra KDF for every account can double load and create a DoS vector.

### Strategy

1. Inventory schemes/profiles in aggregate without exporting full verifiers.
2. Maintain a time-bounded read allowlist; writers use only the current profile.
3. Rehash-on-login after valid verification using a CAS update.
4. Use a dummy verifier for unknown accounts matching the chosen policy.
5. Test actual cohorts and measure effect sizes.
6. Set reset/recovery deadlines for dormant accounts to retire legacy profiles.
7. Never silently downgrade a stronger verifier after a rollback.

Timing tests do not decide which profile is cryptographically safe; that is a cryptographic policy and capacity benchmarking problem. Timing merely tells you whether profiles produce observable endpoint signals.

## 18. Side-channels beyond KDF timing

Timing tests should observe the entire endpoint without neglecting other channels:

| Channel | Example | How to check |
| --- | --- | --- |
| Response body | "Email not found" vs. "Link sent" | Compare error codes, schemas, and messages |
| HTTP status | 404 vs. 200/202 | Check contract parity between known/unknown |
| Headers | Different Retry-After, redirects, cookies | Compare allowlisted headers |
| Connection | Different socket close or keep-alive behavior | Test with identical client/network |
| Retry behavior | Known account delayed/locked differently | Measure repeated attempts and review rate-limit policy |
| Resource usage | Unknown skips KDF, known runs KDF | Inspect filtered metrics and internal spans |
| Error detail | Malformed verifier differs from mismatch | Never expose parser details externally |
| Cache behavior | Account lookup hit vs. miss | Test cache-warm and cache-cold paths separately |

A response may leak zero timing information yet still disclose accounts via status codes or bodies. Combine timing tests with response contract checks, header reviews, and log/trace redaction.

## 19. Testing under load and DoS resilience

Timing behavior shifts under load. Near CPU/RAM limits:

- Argon2id/scrypt latency can spike due to memory pressure.
- bcrypt/PBKDF2 queue wait can climb under CPU saturation.
- Unknown-account dummy KDFs can consume scarce capacity.
- Rate limiters may introduce asymmetric delays.
- Retry storms cause sharp fluctuations across both groups.

Load tests should measure:

- Active KDF operations and admission rejections.
- Queue wait times and p50/p95/p99 latency.
- CPU throttling, RSS, and memory pressure.
- Known vs. unknown timing distributions.
- 429/503 rates and retry volume.
- DB pool wait, KMS latency, and session store errors.

**Never disable rate limits or raise KDF concurrency unboundedly just to gather samples.** Use staging with explicit budgets and synthetic load; when pools saturate, verify admission rejection behavior. Never let a timing test cause an outage.

## 20. Timing regressions in CI/CD

Timing tests in CI fall into two categories:

- **Deterministic contract tests:** verify status/body/headers/error codes without depending on exact timing.
- **Performance/security timing tests:** run on stable runners or staging, collect multiple samples, and compare distributions against baselines.

Do not fail every pull request over a few milliseconds of jitter on a shared CI runner. Instead:

1. Use dedicated runners or environments with comparable specs.
2. Warm up and run multiple batches.
3. Compare against a baseline on matching hardware/runtime.
4. Track effect sizes and confidence intervals.
5. Set justified alert thresholds rather than arbitrary numbers.
6. Manually review repeatable, potentially exploitable shifts.
7. Run response contract tests in regular CI; run black-box timing suites in security pipelines or scheduled staging jobs.

A valid code optimization can widen the gap between known and unknown paths. CI timing regressions detect the shift; the threat model determines severity.

## 21. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Matching only response bodies | Timing still reveals account existence | Compare both timing and all other observables |
| Returning immediately on unknown account | Unknown branch is faster than real KDF | Use dummy KDF or evaluated equalization strategy |
| Assuming dummy KDF gives absolute constant time | Misses DB/cache/cohort/MFA differences | Measure end-to-end and state limitations |
| Using ordinary equality to compare digests | May leak differing byte position | Use verify API or constant-time compare |
| Hand-rolling password verification | Prone to parser, salt, cost, and compare bugs | Use a dedicated library |
| Fixed sleep for equalization | Amplifies DoS, noise, and queueing | Prefer equivalent work and bounded capacity |
| Using the slowest hash for all unknown accounts | Unknown path can become slower, increasing DoS | Benchmark and test dummy policy choice |
| Disabling rate limits while testing | Produces unrepresentative behavior and outage risk | Use staging with approved test quotas |
| Concluding from a single request | Network noise/outliers cause false conclusions | Use randomized samples, multiple batches, and statistics |
| Comparing means only | Misses tail latency and skewed distributions | Inspect median, percentiles, spread, and effect size |
| Treating non-significant as safe | May simply lack statistical power or samples | Use confidence intervals and power-aware design |
| Mixing account cohorts | Scheme/cost differences mistaken for enumeration | Stratify by profile and test separately |
| Treating unavailable as mismatch | Masks KMS/KDF errors and corrupts lockouts | Classify outcomes separately internally |
| Logging passwords in traces for debugging | Creates severe secret leakage | Record only enums and timings |
| Testing with real accounts | Risks credential exposure and user impact | Use synthetic fixtures in authorized environments |

## 22. Timing test matrix

| Test case | Comparison | Expected behavior |
| --- | --- | --- |
| Existing account, wrong password vs. unknown account | Latency and response contract | No easily exploitable difference; identical error contract |
| Locked account vs. unknown | Timing/status/body/headers | Lock state hidden if required by policy |
| Disabled account vs. unknown | Timing and response | Account state not disclosed |
| Existing vs. non-existent reset email | Latency and body/status | Generic message; timing evaluated |
| MFA enrolled vs. not enrolled, wrong password | Timing/response | MFA enrollment hidden prior to valid password |
| Correct vs. wrong password | Business flow | Success/MFA may differ; no bypass or comparison leak |
| Old vs. new Argon2id verifier profile | Cohort timing | Difference understood with active migration plan |
| Different bcrypt costs | Latency and CPU | Expected profile; no downgrade/fallback |
| Different PBKDF2 iterations | Latency and CPU | Expected profile; cohorts tracked |
| Different scrypt N/r/p | Latency and RSS | Stays within capacity without OOM |
| Malformed verifier | Response and timing | No parser detail leak; no fail-open |
| Pepper/KMS unavailable | Response/error class | Classified unavailable; never treated as mismatch or pepperless |
| Dummy verifier path | Known wrong vs. unknown | Reduces fast-path gap; dummy match never grants access |
| Short/long passwords within limit | Timing and semantics | No truncation/normalization; consistent bounds |
| Input exceeding byte cap | Known vs. unknown | Safe rejection without disclosing account |
| Rate limit reached | 429, Retry-After, latency | Clear quota without account enumeration |
| KDF capacity saturated | 503/queue behavior | Controlled rejection without downgrade |
| Rehash after login | p50/p95/p99 | Does not leak cohort outside threat model; safe CAS |
| Warm vs. cold cache | Endpoint timing | Difference understood and controlled |
| Concurrent load | Active KDFs, RSS, queue, p99 | No OOM or retry storm |
| Post-release regression | Distribution vs. baseline | Detects repeatable divergence |
| Logs/traces/metrics | Secret scanning on synthetic data | Zero passwords, verifiers, peppers, or tokens |

## 23. Self-assessment scenarios

### Scenario A — Non-existent username is faster

The API returns 401 in 5 ms for a non-existent username and 180 ms for a real username with a wrong password.

**Question:** What can be exploited?

**Suggested answer:** Account enumeration. An attacker can classify valid usernames/emails via timing. Add a generic response, dummy KDF or controlled equivalent work, rate limiting, and distribution testing.

### Scenario B — Dummy KDF causes OOM

The team adds an Argon2id dummy verifier for every non-existent username. Bots send thousands of random usernames, exhausting server RAM.

**Question:** What accompanying controls are needed?

**Suggested answer:** Rate limiting, global/per-pod KDF concurrency caps, bounded queues, request-size limits, monitoring, and early rejection. Do not arbitrarily lower dummy cost.

### Scenario C — Legacy bcrypt and Argon2id

New accounts use 64 MiB Argon2id; old accounts use bcrypt. Timing differs clearly despite identical response bodies.

**Question:** Does a dummy verifier for unknown accounts solve everything?

**Suggested answer:** No. It closes the unknown fast-path gap but does not mask legacy cohorts. Measure per scheme/cost, enforce a time-bound migration, rehash on login, and assess under the threat model.

### Scenario D — compare_digest used at the wrong scope

A team uses `hmac.compare_digest` for digests and concludes the endpoint is constant-time.

**Question:** What is missing from that conclusion?

**Suggested answer:** Constant-time comparison only covers comparing suitable values; the endpoint still includes DB lookup, parsing, KDF, KMS, MFA, and response branching. Perform end-to-end testing and use the password verify API.

### Scenario E — Fixed sleep

An endpoint sleeps 200 ms on every failed response. Under heavy load, workers stay blocked and the server saturates.

**Question:** Why is this a weak control?

**Suggested answer:** Sleeping does not equalize KDF paths, network jitter persists, and holding connections/threads enables DoS. Prefer equal work, bounded capacity, and response normalization.

### Scenario F — Test with only 10 samples

A team measures 10 requests per group, sees similar medians, and declares the endpoint safe.

**Question:** What is lacking?

**Suggested answer:** Sample size is too small to assess distribution/tails and effect size. Use warm-ups, randomization, multiple batches, consistent network paths, confidence intervals, and representative load testing.

### Scenario G — Reset API returns generic message

Bodies are identical, yet registered emails wait 300 ms for the mail provider while unregistered emails return in 3 ms.

**Question:** What needs to change?

**Suggested answer:** Avoid blocking the request on mail delivery; use an outbox/queue, preserve the response contract, and test known/unknown latency. Never create side effects for fake accounts solely to equalize timing.

### Scenario H — KMS error recorded as wrong password

A pepper KMS timeout makes the endpoint return the same 401 as a password mismatch and increments the failed-login counter.

**Question:** What is the issue?

**Suggested answer:** You cannot conclude a password is wrong if the KDF could not run properly. Classify dependency unavailability internally and avoid wrongful lockouts; public responses can return a generic service error per contract.

## 24. Timing test implementation checklist

1. **Threat model:** identify attacker, observables, assets, and impact of account/state enumeration.
2. **Comparison pairs:** vary one factor at a time, e.g., known-wrong vs. unknown.
3. **Synthetic fixtures:** never use production accounts or passwords.
4. **Response contract:** status, body, redirects, and headers do not leak state outside policy.
5. **Verify API:** use dedicated KDF libraries rather than string comparisons on hashes.
6. **Constant-time compare:** use constant-time APIs for fixed-length MACs/digests when needed.
7. **Dummy KDF:** evaluate for unknown accounts, benchmark the profile, and ensure dummy results never grant sessions.
8. **Heterogeneous cohorts:** measure bcrypt/PBKDF2/scrypt/Argon2id per profile and schedule legacy retirement.
9. **Input policy:** cap bytes, handle Unicode and legacy bcrypt semantics consistently; never truncate.
10. **Measurement design:** warm-up, randomization, monotonic clocks, and multiple batches.
11. **Statistics:** median, p95/p99, spread, effect size, and confidence intervals; never mean or p-value alone.
12. **Network realism:** same region/proxy/TLS path; test cache warm/cold and background load separately.
13. **Rate limiting:** keep controls active, use approved staging quotas; never cause DoS.
14. **KDF admission:** bounded concurrency, finite queues, and resource budgets.
15. **Reset/MFA/state:** check enumeration across reset, lock, disabled, and MFA enrollment paths.
16. **Failure taxonomy:** separate mismatch from malformed, KMS unavailable, rate-limited, and capacity errors.
17. **Regression:** compare distributions to baselines after releases or policy changes.
18. **Observability:** never write passwords, verifiers, peppers, tokens, or PII to logs/traces.
19. **Documentation:** record environment, versions, profiles, sample sizes, and conclusion limits.
20. **Remediation:** fix fast/slow branch root causes first; retest after fixes.

**Timing testing is testing an observation channel, not a contest to make every request take the exact same number of milliseconds.** For password hashing, focus on account enumeration, verification branches, legacy KDF profiles, password resets, and auth states; use proper verification libraries, controlled dummy work, consistent response contracts, and multi-sample statistical measurement. Combining rate limiting, KDF admission control, time-bound migrations, and secret-free telemetry reduces what an attacker can infer from timing while keeping the system operable.
