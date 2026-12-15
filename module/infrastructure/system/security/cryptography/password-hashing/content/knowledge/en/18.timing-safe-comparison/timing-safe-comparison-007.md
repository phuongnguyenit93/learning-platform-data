# Measuring timing in testing

**Chapter:** Timing and constant-time  
**Topic:** Measuring timing in testing  
**Module scope:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — storing and verifying passwords against offline guessing risks; distinguishing password hashing from encryption; choosing Argon2id/bcrypt/scrypt/PBKDF2, salts, work factors, hash upgrades, and protecting the login flow.

## Learning objectives

After this lesson, learners can:

1. Explain why **secret-dependent processing time** can become a leakage channel and why **timing measurements are not absolute proof of constant-time**.
2. Design separate measurements for **byte/digest comparison**, **password KDF verification**, **non-existent account cases**, **recovery tokens**, and error branches.
3. Use appropriate clocks, synthetic data, and controlled sampling to compare **timing distributions**, rather than drawing conclusions from a single run.
4. Practice in Python with `time.perf_counter_ns()`, `hmac.compare_digest()`, and an intentionally flawed comparison to understand benchmark limits.
5. Build a testing workflow and report covering threat model, hypothesis, control groups, noise, metric bounds, and remediation plan.
6. Protect the login flow without turning timing-leak mitigation into a **denial of service** from CPU/RAM-heavy KDFs.

## 1. What is a timing side channel?

A **timing side channel** occurs when differences in processing time disclose information the system did not intend to publish. For instance, a string comparison might stop at the very first mismatched byte. If duration increases as more leading bytes match, time becomes a signal about the data inside the comparison.

```text
Expected secret:          A B C D E F
Candidate 1:              X B C D E F   -> wrong at first byte
Candidate 2:              A B C D E X   -> wrong near the end

Early-exit comparison:    may do less work for candidate 1
Timing-safe comparison:   aims to avoid timing dependence on mismatch byte
```

This describes the **risk mechanism**, not a prediction that two HTTP requests are always distinguishable remotely. To exploit it, an adversary also needs sufficient observation access, sample count, and favorable noise conditions.

In an authentication system, distinguish two sources of timing:

- **Timing in cryptographic operations:** comparing MACs, tokens, derived keys; mismatch position in byte strings; certain secret-dependent internal operations.
- **Timing in application logic:** whether an account exists, whether a DB query returns data, whether Argon2id runs, whether a token is valid, whether MFA checks run, or whether different audit logs/notifications are triggered.

Using a timing-safe comparison function **does not automatically make the entire endpoint constant-time**. Conversely, differing durations between success and failure paths **do not automatically prove byte-by-byte password leakage**. Identify which secret could be inferred and from which branch.

## 2. Distinguishing constant-time, timing-safe, and fixed latency

**Constant-time** in cryptography essentially means the number and pattern of sensitive operations do not depend on **secret values** under defined assumptions; it does not mean a call must take the exact same number of nanoseconds on every run.

| Concept | Practical interpretation | Limits |
| --- | --- | --- |
| *Early-exit comparison* | Stops at the first mismatched byte | Duration can depend on the number of matching leading bytes |
| *Timing-safe comparison* | Mechanism designed to avoid **content** leaks via comparison timing | May still expose length/type; implementation-dependent |
| *Constant-time code* | Sensitive execution decisions/patterns do not depend on secrets under a chosen model | Compilers, runtimes, CPUs/caches, and environments complicate guarantees |
| *Fixed-latency response* | Attempts to return responses at a fixed or padded duration | Does not guarantee constant-time; often hard to uphold in distributed systems |
| *Uniform error response* | Returns identical messages/codes for sensitive branches | Does not imply identical latency, response sizes, or side effects |

In Python, `hmac.compare_digest(a, b)` is the right API for **comparing digests/MACs or tokens in a uniform format**. According to Python docs, differing lengths or types can still allow length/type inference via timing, even though content values should not leak like ordinary comparisons. Therefore, to measure leaks by **mismatch byte position**, use buffers of **identical type and identical length**.

Do not try to hand-write a “constant-time” loop in Python and assume it is safe across every interpreter. For password KDFs, use the **verify API provided by a reputable library**; for digests/tags, use a timing-safe comparison API suited to the data type.

## 3. Define the threat model before measuring

Measurements without a clear security question easily lead to wrong conclusions. State specifically:

| Context | What the adversary observes | Data to protect | Where measurements should focus |
| --- | --- | --- | --- |
| Same process or same machine in a lab | Duration of one comparison or execution trace | HMAC tag/token/derived key | Equal-length microbenchmarks varying mismatch byte position |
| Client calling login API | Round-trip time, HTTP status/body | Account existence, account state | End-to-end endpoint over identical network and load conditions |
| Client submitting reset token | Time and message for valid/wrong/expired tokens | Token state, sometimes account existence | Testing validation layers before/after lookups |
| Leaked DB hash dump | Computes hashes on adversary's own hardware | User passwords | Evaluating KDF, salt, work factor — **not** primarily HTTP timing |
| Adversary sharing server/tenant | CPU/cache traces or special observation access | In-memory secrets during execution | Environment-specific analysis, not just a remote stopwatch |

**Comparison timing is not the primary defense against offline guessing.** Once an adversary has an Argon2id hash and salt, they run the KDF themselves against candidates. Argon2id/scrypt/bcrypt/PBKDF2 cost and password strength are central; timing-safe comparison addresses a specific class of leaks on the live verification path.

### Sample test questions

- Given **two invalid equal-length digests**, one wrong at the first byte and one wrong at the last byte, does comparison duration show a measurable difference?
- Given an **existing account with a wrong password** vs. a **non-existent account**, does the endpoint show measurable latency/status/body differences?
- Given a **valid Argon2id** record vs. a **corrupted record or anomalous cost metadata**, does the system enforce bounds before the KDF and fail closed?
- Given **wrong, expired, or already-used** reset tokens, does state leak via error code, message, size, or timing?
- When raising the work factor, do login p95/p99 exceed budgets, causing timeouts or queues that pose a DoS risk?

Not every case needs identical timing. The goal is **not disclosing unauthorized secrets** while keeping the service secure and available.

## 4. Three measurement tiers: micro, integration, and end-to-end

```mermaid
flowchart TD
    A["Define hypothesis and secrets to protect"] --> B["Microbenchmark the comparison operation"]
    B --> C["Integration test: KDF + lookup + error branches"]
    C --> D["End-to-end: HTTP/API, network, and runtime system"]
    D --> E["Analyze distributions, noise, and exploitability"]
    E --> F{"Leak signal or policy violation found?"}
    F -->|Yes| G["Fix code / design / load limits"]
    F -->|No or insufficient data| H["Document evidence limits; expand methodology"]
    G --> I["Re-measure with same samples and conditions"]
    H --> I
```

### Tier 1 — Microbenchmark

Measure a function like `hmac.compare_digest()` or an **intentionally insecure** comparison in isolation to demonstrate why early exit matters. Eliminate DB, networking, email, logging, KDFs, and business branches.

**Pros:** easy to isolate root cause. **Cons:** Python/interpreter overhead, call overhead, and clock resolution can mask signals; results do not directly represent an HTTP API.

### Tier 2 — Integration test

Measure at the service level or in a test environment with appropriate mock/staging DB and secret stores. Compare branches: account exists/missing, valid/corrupted hash, password verify pass/fail, and valid/invalid token.

**Pros:** surfaces queries, business branches, and KDFs. **Cons:** test data, caches, connection counts, and host resources strongly influence outcomes.

### Tier 3 — End-to-end

Measure from a controlled client over HTTP/TLS against an approved staging or test system. Record requests, responses, and round-trip times under multiple load profiles.

**Pros:** detects leaks observable from a client. **Cons:** networks, load balancers, GC, thread pools, autoscaling, rate limits, and email sending can drown out or create artificial differences. Only measure remote differences when you have a dedicated environment and authorization; avoid generating heavy load on production.

## 5. Designing two control groups

To know whether a measurement is meaningful, establish both a **positive control** and a **negative control**.

### 5.1. Positive control: intentionally early-exit comparison

A byte-comparing function that returns `False` immediately upon hitting a mismatched byte usually has an execution path dependent on mismatch position. If your measurement setup detects nothing even on this deliberate example, the setup may be too noisy or have too few samples.

**Use this example only in testing**, never to verify passwords, MACs, API tokens, or session tokens in production.

### 5.2. Negative control: `compare_digest`

Compare **two equal-length byte strings** via `hmac.compare_digest()`. In a reasonable test setup, moving the wrong byte from start to end **should not** produce positional early-exit behavior like a manual loop.

Still, finding no meaningful difference **does not prove absolutely** that every run on every platform is constant-time. It is merely evidence within the measured sample scope.

### 5.3. Case groups to distinguish

| Group | Data | Meaning |
| --- | --- | --- |
| `wrong_first` | Equal length, differs at first byte | Detects early-exit branch |
| `wrong_last` | Equal length, differs at last byte | Contrasted with `wrong_first` |
| `wrong_middle` | Equal length, differs at middle byte | Checks positional trend |
| `equal` | Two matching values | Checks success path, though overall logic may differ |
| `shorter` | Differing length | Tests length handling; **do not** conflate with hiding byte content |
| `wrong_type` | Differing data type | Tests validation/exceptions, not same-format timing |

Comparing `equal` and `wrong` at a login endpoint requires care: successful logins usually do extra work like MFA, token issuance, or audit logging. An end-to-end difference between those two outcomes **does not mean** the comparison API leaked password hashes byte by byte.

## 6. Python example: measuring digest comparison in a test environment

This snippet runs locally using synthetic byte strings, **never real keys or tokens**. It measures two functions: one **intentionally flawed** with early exit, and `hmac.compare_digest`. First/middle/last mismatch groups are all **32 bytes**, avoiding confounding length with mismatch position.

```python
import hmac
import random
import secrets
import statistics
import time

def insecure_early_exit(a: bytes, b: bytes) -> bool:
    # FOR TESTING ONLY: never use this function in a real application.
    if len(a) != len(b):
        return False
    for left, right in zip(a, b):
        if left != right:
            return False
    return True

def change_one_byte(data: bytes, index: int) -> bytes:
    mutable = bytearray(data)
    mutable[index] ^= 1  # Always flips the byte at index.
    return bytes(mutable)

def per_call_ns(compare, expected: bytes, candidate: bytes,
                repetitions: int = 2_000) -> float:
    # Batch calls to reduce timer error when single calls are very brief.
    start = time.perf_counter_ns()
    for _ in range(repetitions):
        compare(expected, candidate)
    elapsed = time.perf_counter_ns() - start
    return elapsed / repetitions

def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = int((len(ordered) - 1) * fraction)
    return ordered[index]

expected = secrets.token_bytes(32)  # Random test fixture, not a real secret.
variants = {
    "wrong_first": change_one_byte(expected, 0),
    "wrong_middle": change_one_byte(expected, 16),
    "wrong_last": change_one_byte(expected, 31),
}

# Use random only to shuffle trial order; never for cryptographic keys.
rng = random.Random(12345)

for name, compare in (
    ("INSECURE early exit", insecure_early_exit),
    ("hmac.compare_digest", hmac.compare_digest),
):
    # Warm-up: reduces cold-start effects, does not eliminate noise.
    for _ in range(100):
        compare(expected, variants["wrong_first"])

    samples = {label: [] for label in variants}
    for _ in range(300):
        order = list(variants)
        rng.shuffle(order)
        for label in order:
            value = per_call_ns(compare, expected, variants[label])
            samples[label].append(value)

    print(name)
    for label, values in samples.items():
        print(
            label,
            "median_ns=", round(statistics.median(values), 1),
            "p95_ns=", round(percentile(values, 0.95), 1),
        )

    medians = {
        label: statistics.median(values)
        for label, values in samples.items()
    }
    print(
        "last_minus_first_median_ns=",
        round(medians["wrong_last"] - medians["wrong_first"], 1),
    )
```

### How to read the results

- `insecure_early_exit` may show increasing duration with mismatch index because it performs more loop iterations. It is a **positive control**, not an acceptable implementation.
- `hmac.compare_digest` is used to **avoid content comparison depending on mismatch byte position**. Measured nanoseconds can still vary due to scheduler, CPU frequency, caches, interpreter, measurement overhead, and sampling noise.
- `last_minus_first_median_ns` is a **descriptive statistic**, not proof of an attack or a constant-time certificate.
- Running across different sessions or machines yields different numbers. Never hardcode a “reference” table of numbers across all hardware.

**Key limitation:** dividing a batch's total time by repetition count yields a **batch-averaged duration**, not a single isolated call. It helps explore trends, yet can mask tail spikes or amplify cache/warm-up artifacts. Serious assessments combine multiple methods, including dedicated constant-time analysis tools and code review.

### Why not write `assert timing_first == timing_last`?

Because schedulers, timers, and execution environments fluctuate even for operations with identical paths. Asserting exact equality or an arbitrary tight threshold yields **flaky** tests; conversely, an overly loose threshold makes tests always pass. Timing tests should be structured as **experiments with statistical analysis**, not strict equality checks on two nanosecond numbers.

## 7. Sampling and noise control

Timing of the exact same call can fluctuate due to many factors:

- Scheduler migrating threads/processes across CPUs.
- Turbo boost, clock-frequency scaling, and CPU thermals.
- Hot/cold caches, page faults, memory allocators, and garbage collection.
- Interpreter/JIT, compiler optimizations, or differing cryptographic library builds.
- Background process load, container CPU quotas, hypervisor, and OS.
- Network jitter, TLS handshakes, DNS, connection reuse, load balancers, and DB pools.
- Logging, telemetry, retries, email queues, cache hits/misses, and rate-limit state.

### Noise-reduction practices

1. **Record the environment:** OS, CPU, runtime/library versions, build/release flags, KDF config, resource limits, and run mode.
2. **Controlled warm-up** without faking results; document how many warm-up calls stabilized caches and sessions.
3. **Shuffle or interleave groups** rather than measuring 10,000 of group A followed by 10,000 of group B; reduces thermal or load drift over time.
4. **Use equal-length synthetic data** for content comparisons; keep algorithm and metadata fixed when isolating a single variable.
5. **Run multiple independent batches**, not one long sampling run; keep p50, p95/p99, and dispersion data.
6. **Never arbitrarily discard outliers** just to make charts look pretty; if filtering system-error outliers, define and document criteria upfront.
7. **Keep load steady** or document the load profile. For endpoints, specify whether the same TCP/TLS session, caches, and vantage point are reused.
8. **Bound load** and use authorized staging/test setups. Never fire tens of thousands of Argon2id verifications at production and call it “timing testing”.

**Remember:** noise reduction makes measurements easier to interpret, but it does not turn Python, a JVM, or a distributed system into a strictly deterministic timing environment.

## 8. Data analysis: inspect distributions, not a single value

A minimal timing report should break out each data group:

| Group | Samples | Median | p95 | p99 | Notes |
| --- | ---: | ---: | ---: | ---: | --- |
| Digest wrong first byte | *Measured* | *Measured* | *Measured* | *Measured* | Same 32 bytes |
| Digest wrong middle byte | *Measured* | *Measured* | *Measured* | *Measured* | Same 32 bytes |
| Digest wrong last byte | *Measured* | *Measured* | *Measured* | *Measured* | Same 32 bytes |
| Digest valid | *Measured* | *Measured* | *Measured* | *Measured* | Success path |
| Wrong-length token | *Measured* | *Measured* | *Measured* | *Measured* | Separate group, do not mix with above |

Median shows central tendency; p95/p99 reveal distribution tails and behavior under load. For side-channel analysis, you can also use **confidence intervals**, bootstrap analysis, two-sample tests, or specialized methods like **dudect**. Always interpret statistics in context:

- **No statistically significant difference** does not prove constant-time. Sample sizes may be too small, noise too large, execution environment different, or test data may miss the error branch.
- **A statistically significant difference** does not automatically prove remote exploitability or secret-content leakage. Differences can come from differing lengths, caches, state handling, or business logic.
- Testing dozens of hypotheses and reporting only the one with a small p-value inflates false positives. Pre-specify primary hypotheses and control for multiple testing.
- **Huge sample counts** can detect tiny discrepancies with zero security relevance under the chosen model; meanwhile, small signals can still matter against adversaries able to gather massive sample sets. Never substitute a single threshold for threat-model evaluation.

**Good practice:** document hypothesis, measured gap, confidence/variance, adversary observability, and impact before prioritizing fixes.

## 9. Measuring password KDF timing

For password hashing, there are two very different questions:

1. **Legitimate work performance:** how long does each Argon2id/bcrypt/scrypt/PBKDF2 hash or verify take, and how much CPU/RAM does it use under real load?
2. **Security leaks:** does any branch disclose account status or secret info via timing?

Never conflate the two. If Argon2id is configured for 64 MiB and takes a few hundred milliseconds to verify, that is an **intentional work factor**, not a timing side channel.

### 9.1. Comparing the right conditions

| Test pair | Hold constant | What to observe |
| --- | --- | --- |
| Same hash, right vs. wrong password | Algorithm, salt, parameters, equivalent input length | Latency of library verify; do not infer from session-issuance branch |
| Two wrong passwords differing in char position | Same hash, same encoded length, same request path | Check if app added a prefix-matching branch of its own |
| Argon2id old vs. new `m/t/p` hash | Hardware, load, synthetic fixtures | **Performance cost** of config, not a timing leak |
| PBKDF2 low vs. high iterations | PRF, salt length, dkLen, environment | CPU cost of work factor |
| Existing user/wrong password vs. missing user | HTTP path, rate-limit state, DB/telemetry path | Timing-based enumeration feasibility |
| Valid hash vs. corrupted record | Error classification rules, policy | Safe rejection before KDF; prevent metadata DoS |

### 9.2. Python example measuring Argon2id verify time

The `argon2-cffi` library generates a unique salt when hashing and supplies a verify API. The code below measures **latency on fixtures** only; the sample count is kept small intentionally to avoid heavy load in a lesson.

```python
import random
import statistics
import time

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # 64 MiB, illustrative config
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

stored = hasher.hash("passphrase-for-test-only")
candidates = {
    "correct": "passphrase-for-test-only",
    "wrong": "passphrase-for-test-onlx",
}
measurements = {key: [] for key in candidates}
rng = random.Random(7)

# Brief warm-up on synthetic data; never bring production hashes into tests.
for _ in range(2):
    try:
        hasher.verify(stored, candidates["wrong"])
    except VerificationError:
        pass

for _ in range(15):  # 30 KDF runs; demo only, not enough to claim timing-safety.
    labels = list(candidates)
    rng.shuffle(labels)
    for label in labels:
        start = time.perf_counter_ns()
        try:
            matched = hasher.verify(stored, candidates[label])
        except (InvalidHashError, VerificationError):
            matched = False
        elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
        measurements[label].append(elapsed_ms)
        assert matched == (label == "correct")

for label, timings in measurements.items():
    print(label, "median_verify_ms=", statistics.median(timings))
```

**Explanation:** this snippet measures the library verify call, not session creation, MFA delivery, DB writes, or network transit. Both `correct` and `wrong` inputs share the same character and byte length in the example. It **does not prove** every password verify branch is constant-time; combine with implementation analysis, threat modeling, and deeper testing.

When comparing **cost levels**, build fixture hashes for each approved profile and measure on identical hardware, without altering work factors directly on production data. Account for **both latency and RAM**: for instance, 40 concurrent 64 MiB Argon2id runs can need around 2.5 GiB for KDF arenas alone, before overhead. Never run concurrency benchmarks beyond capacity.

## 10. Measuring timing of existing vs. non-existent accounts

A more common leak than HMAC prefix timing is **user enumeration**: the endpoint executes differently depending on whether an account exists.

```text
Path A — account exists, wrong password:
  DB lookup -> read hash -> verify Argon2id -> return error

Path B — account does not exist:
  DB lookup -> no hash -> return error immediately
```

Even with identical HTTP messages, Path B skips the KDF and therefore typically has a much clearer timing profile than a few nanoseconds in digest comparison.

### Designing integration/end-to-end measurements

1. Create a **test account** with a valid Argon2id hash; choose a username guaranteed not to exist in the test environment.
2. Use the same endpoint, protocol, comparable request sizes, and initialized rate-limit state.
3. Send samples of both groups **randomly interleaved**, recording HTTP status, body class, response size, duration, and internal event codes per request.
4. Measure at multiple permitted load levels. Pay close attention to how many KDFs executed, how many requests queued, and how many got throttled.
5. Analyze whether discrepancies actually allow identifying accounts, not merely whether a p-value is small.
6. Test **forgot-password**, **registration**, and **password reset** paths as well, since emails or throttling side effects—not just latency—can expose status.

One technique used in some designs is **running verify against a valid dummy hash** when an account is missing, giving both paths similar KDF work. However, it must satisfy:

- The dummy hash uses the **same algorithm and comparable work factor** as the path it hides; never use one round of SHA-256 while real accounts use Argon2id.
- Enforce **rate limits and concurrency caps before the KDF**; otherwise, bogus usernames become a tool for unbounded CPU/RAM consumption.
- Account for DB lookups, caches, queues, logs, response sizes, and other side effects — a dummy hash does not erase all signals.
- If users hold multiple legacy hash versions (bcrypt, PBKDF2, Argon2id), a single dummy hash rarely matches every distribution. Prioritize **migration**, enumeration risk management, and testing over declaring the entire system constant-time.

**Never introduce long fixed delays via `sleep()` and treat it as a cryptographic control.** Sleeps are easily averaged across samples, cause resource bottlenecks, and fail to address state/log/response leaks. Any response-smoothing mechanism must be designed alongside load caps and threat modeling.

## 11. Measuring timing of reset tokens, MACs, and error branches

### Comparing reset tokens or MACs

For **fixed-length digests/tags**, use a timing-safe comparison function and pass only operands of the same type. If raw tokens vary in length or can be invalid, check **format and length caps** first; there is no need to conceal public protocol-defined lengths.

A properly designed HMAC token comparison example:

```python
import hmac

def same_tag(given_tag: bytes, expected_tag: bytes) -> bool:
    # In this protocol, a valid tag is exactly 32 bytes.
    # Length checks are format validation, not length-hiding.
    if not isinstance(given_tag, bytes):
        return False
    if len(given_tag) != 32 or len(expected_tag) != 32:
        return False
    return hmac.compare_digest(given_tag, expected_tag)
```

This helper illustrates comparison only; the system must also compute the HMAC correctly with a securely managed key and validate purpose, token state, expiration, and single-use constraints. A random 32-byte reset token can be stored as a SHA-256 digest, whereas **short OTP codes** lack the same entropy and require dedicated brute-force defenses.

### Error messages and state branches

These branches commonly differ in timing **by design**:

- Token does not exist: lookup finds no record.
- Token expired: lookup succeeds, timestamp check fails.
- Token valid: must also check account status, new password policy, and run Argon2id when committing the reset.
- Token already used: detects single-use state and rejects.
- Corrupted hash record: parser must reject **before** running a KDF with dangerous parameters.

**Do not force every branch to run a heavy KDF just to equalize latency.** In particular, arbitrary bogus tokens must never trigger mass Argon2id computations before verification. Test **actual state disclosure** under the attack model, enforce attempt limits, return generic messages, and choose designs that minimize DoS surface.

## 12. Which measurements belong in CI?

A typical CI integration test lacks a sufficiently stable environment to assert two groups match down to the nanosecond. Separate checks as follows:

| Check type | Standard CI | Dedicated environment |
| --- | --- | --- |
| Using `hmac.compare_digest` instead of custom secret comparison | **Yes**, via code review/static rules/unit tests | Yes |
| Rejecting malformed format/DoS-inducing cost hashes | **Yes**, unit/integration | Yes |
| No fallback to weak hashes when verify fails | **Yes**, functional tests | Yes |
| Identical error messages for existing/missing accounts | **Yes**, API tests | Yes |
| Rate limits, concurrency caps, and single-use reset tokens | **Yes**, under suitable load profile | Yes, plus stress/load |
| KDF p95/p99 latency under representative load | Periodic benchmarks acceptable; avoid tight hard assertions | **Yes**, controlled measurement |
| Per-byte timing difference analysis, cache traces | Should not rely on brittle assertions | **Yes**, specialized methods |
| Multi-sample remote timing statistics | Unsuitable for noisy CI | Authorized staging/test |

In standard CI, the most **maintainable and reliable** checks prevent design flaws: verifying types, lengths, comparison APIs, validation ordering, absence of fallbacks, error code behavior, and secret-free logging. Use latency benchmarks as **regression signals**, establishing statistical criteria before making them release gates.

A unit test can verify `hmac.compare_digest(expected, candidate)` returns `True` for a match and `False` for mismatches at several indices. **That is functional testing**, not proof of constant-time execution. Never report it as “side-channel resistance verified” without analyzing/measuring execution paths.

## 13. Specialized tooling analysis

Beyond stopwatch measurements, consider:

- **Code path and API review:** identify secret comparisons, byte-dependent branches, data-dependent memory accesses, timeouts, and error paths.
- **dudect:** a statistical measurement and testing method for timing distributions of cryptographic code in a controlled setup. It helps detect signals, without proving absolute safety or real-world exploitability.
- **Constant-time analysis or instrumentation tools** suited to the language/architecture: inspect secret-dependent branches and memory accesses, subject to compiler and runtime caveats.
- **Internal profiling and tracing:** break down DB, KDF, I/O, cache, and logging durations so endpoint differences aren't misattributed to comparisons.
- **Load testing:** confirm KDF policies and dummy verification (if used) do not exhaust CPU/RAM under foreseeable abuse scenarios.

Run tools with **synthetic fixtures** in authorized environments with proper approvals. Never treat any single tool output as final proof; combine with threat modeling and implementation review.

## 14. Reporting a timing test run

A report can follow this template:

```text
Test ID:
  TIMING-LOGIN-ENUMERATION-001

Objective:
  Evaluate distinguishability between existing-account/wrong-password
  and non-existent-account via latency/HTTP responses.

Scope:
  Auth API in staging; synthetic accounts and passwords;
  no production load testing.

Environment:
  Runtime, KDF library, OS, CPU, container limits, DB,
  replica count, background load, and rate-limit settings.

Two groups:
  A = existing account + wrong password
  B = non-existent account + inputs with matching characteristics.

Design:
  Randomly interleaved groups, warm-up, n samples per group,
  traffic limits; same HTTP/TLS path where possible.

Metrics:
  p50/p95/p99, distribution, error/timeout counts,
  confidence intervals or appropriate statistical analysis;
  response status/length; KDF invocation count.

Conclusion:
  Difference observed / not observed under measured conditions;
  cannot generalize to all environments or prove constant-time.

Actions:
  Block enumeration, throttle load, fix error branches,
  add tests/monitoring, and schedule re-measurement.
```

Never include raw secrets, passwords, peppers, or tokens in reports. For reproducibility, provide **synthetic fixtures**, code commits/versions, and sanitized benchmark configurations.

## 15. Common mistakes when measuring timing

| Mistake | Why it is wrong or risky | Remediation |
| --- | --- | --- |
| Measuring once and concluding `A` is slower than `B` | Scheduler/caches introduce large variance | Measure distributions across multiple batches |
| Comparing 32-byte `wrong_first` against 31-byte `wrong_last` | Changes both mismatch position and length | Keep length/type identical; vary one factor |
| Measuring full login and blaming `==` for gaps | DB, KDF, MFA, network, and token issuance all contribute | Measure per layer and combined |
| Using Python `==` or a for loop to compare secrets | Can expose early-exit paths | Use the platform's timing-safe API |
| Hand-writing a “constant-time” function and trusting tiny benchmarks | Different bytecode/compilers/CPUs can introduce leaks | Use reputable libraries and specialized audits |
| Assuming `compare_digest` hides length too | Docs warn length/type may leak | Normalize and validate format; use equal-type/length operands |
| Assuming small p-value alone proves exploitability | Differences can stem from noise or business logic | Evaluate effect size, leak source, and observability |
| Assuming large p-value proves constant-time | Too few samples or heavy noise can mask leaks | Document evidence limits; add review/tooling |
| Pooling measurements from different CPUs/runtimes | Non-uniform test environments | Stratify results by build and environment |
| Stripping all outliers to make plots look clean | Hides real load issues or biases samples | Define data-handling rules before measuring |
| Adding `sleep()` to every error and marking “fixed” | Not guaranteed to mask leaks; can trigger DoS | Fix root cause; design alongside load bounds |
| Running unthrottled dummy Argon2id for bogus usernames | Turns an enumeration fix into RAM exhaustion | Enforce anti-abuse and KDF concurrency caps |
| Benchmarking with real passwords/tokens | Increases secret-exposure risk | Use test fixtures and synthetic data only |
| Running thousands of concurrent verifies on production | Impacts real users and risks outages | Use authorized environments and resource bounds |

## 16. Practice scenario

A service uses Argon2id for passwords and compares HMAC tags on an internal token. An engineer proposes three experiments:

- **A:** Compare two **32-byte** HMAC tags differing at the first/middle/last byte using `hmac.compare_digest`.
- **B:** Call the login API with existing-account/wrong-password and non-existent-account, comparing responses and latencies.
- **C:** Change every error branch to run Argon2id 10 times and sleep 1 second to “guarantee constant-time”.

### Question 1. What does experiment A measure?

**Hint:** It examines digest comparison timing under equal types and equal lengths. It does not prove the entire system is constant-time and does not evaluate user enumeration.

### Question 2. Why must A/B samples be randomly interleaved when measuring login?

**Hint:** If all existing accounts are measured first and non-existent accounts second, shifts in load, CPU frequency, or caches over time can be mistaken for account-state differences.

### Question 3. Experiment B shows non-existent accounts respond noticeably faster. Can we conclude the bug is in `hmac.compare_digest`?

**Hint:** No. It is likely that the missing-account path skips Argon2id or hits different DB/logic. Use tracing to locate the source of the discrepancy.

### Question 4. What is wrong with proposal C?

**Hint:** Running resource-heavy KDFs repeatedly per request can exhaust CPU/RAM, and sleeping does not stop other signals from leaking. Identify the leak source, throttle requests, refine response design, and cap concurrent KDFs.

### Question 5. If tests find no timing difference in A, can we write “proved no timing side channel”?

**Hint:** No. You can only state **no difference was observed under the recorded measurement conditions**, and combine with code review and other tools.

### Question 6. If Argon2id `m` increases from 64 MiB to 128 MiB, what must be measured besides mean latency?

**Hint:** Peak RSS/memory, concurrent verification count, p95/p99, queues, timeouts, memory pressure, and availability under floods of bad requests. That is a **work factor and capacity problem**, not merely a timing leak.

## 17. Self-check questions

**1. What problem does timing-safe comparison solve?**  
Reduces the risk of comparison time leaking secret content via mismatch position, within the assumptions and limits of the API used.

**2. Does `hmac.compare_digest` hide differing operand lengths?**  
Not guaranteed. Length or type may still be inferred; use operands of matching type and length when hiding content.

**3. Why should constant-time not be evaluated with a single average?**  
Timing has noise and a distribution; evaluate multiple samples, steady conditions, control groups, statistical methods, and implementation review.

**4. Can `sleep(1)` prove a login endpoint is constant-time?**  
No. Sleep does not fix the root cause, can introduce new side effects, and fails to mask all observation channels.

**5. Does measuring correct vs. incorrect passwords over HTTP replace local digest comparison checks?**  
No. HTTP includes DB, KDF, MFA, network, and session issuance; the two measurements answer different questions.

**6. Why not run Argon2id on every wrong reset token to equalize timing?**  
Adversaries can flood invalid tokens. Running an expensive KDF prior to token verification turns the endpoint into a DoS target; validate tokens and enforce attempt limits first.

**7. Does Argon2id make every MAC comparison in the application constant-time?**  
No. Argon2id is a password KDF; MAC/token comparison must use an appropriate comparison API independent of the KDF.

**8. If two groups show a statistically significant timing difference, is it definitely exploitable?**  
No. Confirm the difference stems from secret data, is observable by the adversary, and is stable enough under the threat model.

**9. If no difference is found, can we declare there is no side channel?**  
No. Negative results are bounded by sample size, environment, input types, and test methodology.

**10. What should CI check first before adding unstable timing benchmarks?**  
Use of timing-safe APIs instead of custom comparisons, resource-bounded record parsing/validation, no weak fallbacks, generic responses, rate limits, concurrency limits, and session protection.

## Core takeaway

**Measuring timing in testing is a controlled evidence-gathering process, not absolute proof via a stopwatch.** Start from the **threat model**, compare groups of matching type/length with controls, warm-up, interleaved sampling, distribution metrics, and explicit noise documentation. Measure digest comparisons and end-to-end login flows separately; use `hmac.compare_digest` for appropriate tags/digests instead of manual secret comparisons. For password hashing, **offline guessing** defense still depends on Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, and password quality. For login, concurrently defend against **enumeration, online brute force, and DoS**, never running unbounded KDFs solely to equalize timing.

## References

- [Python hmac — `compare_digest`](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — appropriate comparison API and limits regarding types/lengths.
- [Python time — `perf_counter_ns`](https://docs.python.org/3/library/time.html#time.perf_counter_ns) — high-resolution clock for benchmarking.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — error responses, anti-enumeration, attempt limits, and login protection.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, cost, salt, pepper, and hash upgrades.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — security testing methodology for authentication flows and information leakage.
- [dudect — `dudect` project](https://github.com/oreparaz/dudect) — methodology for detecting timing signals in cryptographic implementations.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2 algorithm, cost parameters, and memory-hard properties.
