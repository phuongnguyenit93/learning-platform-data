# Parameter Decisions: Choosing Password KDF Work Factors Through Controlled Benchmarking

## 1. Why Benchmark Before Locking In Parameters?

A learning platform is migrating new accounts to Argon2id. The security team wants to raise memory cost to deter offline guessing; the operations team worries about slow logins and containers running out of RAM when thousands of students log in at the start of class. Picking parameters based solely on one developer laptop or copying another company's configuration may produce settings mismatched to your actual hardware, runtime, and traffic.

Password KDFs are designed so every password attempt consumes resources. Consequently, parameters simultaneously govern:

- The cost an attacker pays when stealing the database and guessing passwords offline.
- Verification latency for valid and invalid passwords.
- CPU, RAM, thread scheduling, and throughput of the login service.
- Resilience to login bursts, autoscaling, and dependency failures.
- The cost of upgrading historical hashes over years of operation.

The **“Parameter Decisions”** lesson belongs to the **Benchmarking** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing threats while distinguishing password hashing from general encryption.

After this lesson, you can:

1. Distinguish the parameters of Argon2id, bcrypt, scrypt, and PBKDF2.
2. Establish security objectives and latency/CPU/RAM budgets prior to benchmarking.
3. Measure hash/verify durations under single and concurrent loads on target hardware.
4. Choose a profile with headroom for peak traffic rather than optimizing a single isolated measurement.
5. Manage profiles, library versions, and input policies so all nodes verify consistently.
6. Plan rollouts, rehashing, and rollbacks when changing parameters.

**Principle:** derive parameters from security requirements and benchmark in a production-like environment; document evidence and safety bounds. Never arbitrarily lower the work factor when the system slows down.

## 2. First, Define What Needs Optimizing

No single cost number fits every application. Parameter selection is a constrained problem:

| Objective | Question to Answer |
| --- | --- |
| Offline guessing resistance | How many candidates can an attacker test within an assumed hardware and time budget? |
| Login UX | Are verify p95/p99 within the SLO? |
| Availability | Do CPU/RAM retain enough headroom during login bursts? |
| Fairness | Can a single request source monopolize KDF slots? |
| Portability | Can every node, region, and app version verify the active profile being written? |
| Migration | Can old hashes still be verified during the transition window? |
| Compliance | Are approved algorithms/cryptographic modules or FIPS required? |
| Operations | Can the profile be safely measured, alerted on, rolled back, and upgraded? |

### 2.1. Separate the Security Floor from the Performance Budget

The **security floor** is the minimum parameter level accepted by policy based on the threat model, standards, and algorithm. The **performance budget** is the resource/latency allowance the service can spend on verification under expected load.

If a profile delivers good UX yet falls below the security floor, it is not a valid candidate. You must adjust infrastructure, admission control architecture, or authentication workflows. If a profile meets the security floor yet causes p99 to breach the SLO, increase capacity or regulate load; never automatically reduce cost.

### 2.2. Define the Threat Model

Before benchmarking, document:

- Data requiring protection: password verifiers, salts, metadata, and backups.
- Could an attacker obtain a database dump, or application secrets as well?
- Is a pepper used, and where is it stored?
- How weak, common, or reused can passwords be?
- What offline guessing scenarios must be resisted?
- Does the system span multiple regions, weak devices, serverless, or low-memory containers?
- Are there FIPS/validated cryptographic module requirements?

KDFs raise the cost of guessing passwords, but they do not turn weak passwords into strong secrets. MFA, sensible password policies, rate limiting, breach response, and database protection remain essential.

## 3. Four Algorithm Families and Cost-Governing Parameters

| Algorithm | Primary Parameters | Dominant Resource | How Cost Scales |
| --- | --- | --- | --- |
| **Argon2id** | memory `m`, time `t`, parallelism `p` | RAM and CPU | Increase memory/time per profile |
| **bcrypt** | cost/work factor | CPU | Each cost step roughly doubles work |
| **scrypt** | `N`, `r`, `p` | RAM and CPU | Increase memory/work via `N`, `r`, `p` |
| **PBKDF2** | PRF, iterations, output length | CPU | Increase iterations |

Never directly compare bcrypt's `cost=12` with PBKDF2's `iterations=600000` or Argon2id's `m=65536`. Each algorithm has a distinct computational structure and hardware behavior.

### 3.1. Argon2id

Argon2id is widely preferred for new password hashing when safe library implementations and environment support are available. It combines the memory-access patterns of Argon2i and Argon2d to balance side-channel resistance and parallel attack resistance.

Parameters:

- `m`: memory amount in KiB in standard API/PHC formats.
- `t`: number of passes / time cost.
- `p`: number of lanes / parallelism.
- `salt`: unique salt per password.
- `hash_len`: output length.

Example profile:

~~~text
algorithm = Argon2id
version = 19
m = 65536 KiB
t = 3
p = 1
salt_length = 16 bytes
output_length = 32 bytes
~~~

This is an illustrative profile for benchmarking, **not a universal default for every server**. `m=65536 KiB` represents 64 MiB of nominal memory per computation; actual peak RSS depends on implementation, allocator, and concurrency.

#### How to Decide `m`, `t`, `p`

1. Start from the security floor defined by applicable standards/policies.
2. Benchmark memory cost in increasing steps within actual RAM limits.
3. At each memory level, measure timings across different time costs.
4. Test parallelism under actual CPU quotas and allocated cores; do not assume increasing `p` always speeds up verify.
5. Select a profile meeting the security floor, latency SLO, and concurrency headroom.

Increasing `m` raises per-operation memory demand; increasing `t` adds computational work; `p` governs lanes/parallelism and can affect CPU scheduling. Measure peak memory and latency under concurrency, not just single-verify time.

### 3.2. bcrypt

bcrypt is a long-standing, widely supported algorithm common in legacy systems. Its cost parameter is an exponent; incrementing cost by 1 roughly doubles work.

~~~text
bcrypt cost 10 -> relative work units 2^10
bcrypt cost 11 -> roughly 2x cost 10
bcrypt cost 12 -> roughly 4x cost 10
~~~

These figures show relative scaling, not milliseconds. Actual time depends on implementation, CPU, and runtime.

Things to verify:

- Is the prefix/variant supported by the library?
- Is cost within the allowlist and resource bounds?
- The input limit is commonly cited as **72 bytes**, not 72 characters; behavior past this limit varies across libraries/versions (reject vs. truncate).
- Are Unicode, encoding, and legacy input policies preserved accurately during verify?
- bcrypt has lower memory hardness than Argon2id/scrypt; do not pick it simply because CPU benchmarks hit the SLO easily.

For new systems, evaluate Argon2id first. bcrypt is typically retained for historical data compatibility or specific platform reasons.

### 3.3. scrypt

scrypt is designed to increase both memory and CPU cost. Parameters:

- `N`: cost parameter, usually a power of 2.
- `r`: block size parameter.
- `p`: parallelization parameter.
- `salt`: unique salt per password.
- `dkLen`: output length.

ROMix memory is commonly approximated as:

~~~text
memory_bytes ≈ 128 * N * r
~~~

This estimates primary memory for one operation; implementation, `p`, workspace, and allocator can change peak RSS. Never substitute this formula for measurements on the real library.

Example:

~~~text
N = 2^17
r = 8
p = 1
salt_length = 16 bytes
dkLen = 32 bytes
~~~

This profile is solely a benchmark candidate. Raising `N` sharply increases memory/work; `r` affects block size and memory; `p` affects parallel work. Check for overflow, parameter validation, and memory bounds before calling the KDF.

### 3.4. PBKDF2

PBKDF2 uses a pseudorandom function (PRF), salt, and iteration count. A common configuration is PBKDF2-HMAC-SHA-256.

~~~text
algorithm = PBKDF2-HMAC-SHA-256
iterations = 600000
salt_length = 16 bytes
dkLen = 32 bytes
~~~

This is an illustrative reference point previously published by OWASP—not a claim that this exact figure is always current or suitable for every environment. Check current guidance, compliance mandates, and benchmark on target hardware prior to approval.

PBKDF2 cost scales roughly linearly with iterations. It is primarily CPU-bound and lacks memory hardness comparable to Argon2id/scrypt. PBKDF2 can fit when an approved PRF/cryptographic module or platform constraint applies, provided the PRF and iteration count are properly specified.

## 4. Are Salt, Pepper, and Output Length Benchmark Parameters?

Not every field in a verifier is a work-factor tuning knob. Several fields exist for security and compatibility.

### 4.1. Salt

- Salt must be random and unique for every password hash.
- Use the salt API provided by the KDF library; never reuse a system-wide salt.
- Salt is stored alongside the verifier/metadata; it is not a secret.
- Generate a fresh salt on rehash.
- Salt length must satisfy algorithm/library recommendations and policy; 16 bytes is common for modern profiles.

Salt does not substantially raise the cost of a single KDF call the way work factors do; it prevents precomputation and ensures identical passwords produce different verifiers when salts differ.

### 4.2. Pepper

A pepper is an extra secret stored outside the database, typically managed via KMS/HSM/secret manager. A pepper does not replace a salt and should not be lumped into KDF benchmarks without separating two measurements:

- **KDF-only benchmark:** measures the hash/verify function.
- **End-to-end auth benchmark:** includes KMS/secret lookup/caching, networking, and policy.

Never print pepper or key material in benchmark output. When running end-to-end benchmarks, use dedicated test keys with restricted permissions.

### 4.3. Output Length

Output length should follow KDF and library recommendations. Increasing digest length is not a substitute for memory/time cost. Do not lengthen output arbitrarily to slow down benchmarks; it can add overhead without corresponding security benefit.

## 5. Standard Baselines Are Starting Points, Not Benchmark Results

Public guidelines provide floors or reference profiles. They help rule out overly weak settings, yet they cannot measure your specific hardware and SLO.

| Algorithm | Common Reference Points | How to Use in Decisions |
| --- | --- | --- |
| Argon2id | OWASP has cited minimums such as 19 MiB, `t=2`, `p=1`; RFC 9106 lists a recommended 2 GiB/`t=1`/`p=4` profile and a memory-constrained 64 MiB/`t=3`/`p=4` profile | Use as reference points, cross-check against current guidance and server capability |
| scrypt | OWASP has listed `N=2^17`, `r=8`, `p=1` as a reference configuration | Measure memory and latency by implementation |
| bcrypt | Minimum/reference cost often started at 10 in older guidance; actual choice requires measurement and checking current policy | Often for compatibility; cost roughly doubles per step |
| PBKDF2-HMAC-SHA-256 | OWASP has cited 600,000 iterations in reference guidance | Confirm compliance requirements and benchmark CPU |

**The figures above do not replace checking the latest documentation.** Guidance evolves alongside hardware advances and security recommendations. Before deploying to production, document the policy document/version used, approval date, and accountable owner.

## 6. Set Latency and Capacity Budgets Before Running Benchmarks

Never start by asking “how fast can a hash run?”. Establish service boundaries first:

- What are the permitted login p95/p99?
- How many vCPUs and what memory limit does one instance have?
- What is the application's baseline RSS?
- How many login requests can arrive concurrently?
- What share of accounts are legacy requiring verify/rehash?
- What quotas do KMS, database, MFA providers, and session stores impose?
- How long must the system sustain bursts?

### 6.1. RAM Budget

Initial estimate:

~~~text
RAM_for_KDF = memory_limit - baseline_RSS - safety_reserve
C_RAM = floor(RAM_for_KDF / measured_peak_KDF_memory)
~~~

`measured_peak_KDF_memory` must be measured in a dedicated process/container using the actual library. Do not rely purely on nominal `memory_cost` for Argon2id or the theoretical formula for scrypt.

Hypothetical example:

| Quantity | Value |
| --- | ---: |
| Container memory limit | 4 GiB |
| Baseline RSS | 1.5 GiB |
| Safety reserve | 0.5 GiB |
| Incremental peak RSS per KDF | 80 MiB |
| RAM remaining for KDF | 2 GiB |

A rough estimate is `2,048 / 80 = 25` concurrent operations. Do not immediately set the semaphore to 25; reserve headroom for allocators, bursts, runtime, native threads, and other tasks. Start with a lower cap in staging, re-measure peak RSS/p99, and only then step upward.

### 6.2. CPU Budget

Measure CPU time and wall-clock time separately when tooling permits:

- Wall-clock time reflects request experience.
- CPU time reveals actual compute consumption.
- CPU throttling indicates the container exceeded its quota.
- Thread contention/parallelism can slow down concurrent operations more than expected.

Under tight CPU quotas, high Argon2id `p` or numerous bcrypt/PBKDF2 tasks can inflate tail latency. Adding parallelism does not increase throughput once CPU is saturated.

### 6.3. Little's Law and Throughput

Approximate relationship in a stable system:

~~~text
L = lambda * W

L      = average concurrent requests in flight
lambda = throughput (requests/second)
W      = average processing time (seconds)
~~~

If a service runs 8 KDF slots and average verification takes 0.25 seconds, theoretical KDF throughput is `8 / 0.25 = 32` ops/s. This is not yet production capacity: DB, KMS, queueing, rehashing, MFA, sessions, GC, and tail latency all alter the real figure.

### 6.4. Cluster-Wide Capacity

With 10 instances each running at most 8 KDFs, theoretical total concurrency reaches 80. Autoscalers adding replicas automatically expand aggregate concurrency unless a global admission budget exists. Therefore, enforce both:

- Per-instance caps to avoid per-node OOM.
- Global caps to keep total load within DB/KMS and service capacity.
- Rate limits by source/identifier/tenant.
- Bounded queues and load shedding.

Never treat the sum of every pod's semaphore as default capacity if the database or KMS cannot keep pace.

## 7. Designing Repeatable Benchmarks

Benchmarks are meaningful only when conditions are documented and comparisons are fair.

### 7.1. Record the Environment

Each benchmark run should save:

| Group | Metadata |
| --- | --- |
| Hardware | CPU model/generation, core count, RAM, NUMA topology if applicable |
| Runtime | OS/kernel, container runtime, language/runtime version |
| Limits | CPU quota, memory limit, cgroup settings, process limits |
| Library | Library name, version, build flags, native provider |
| KDF | Algorithm, variant, all cost parameters |
| Input policy | Encoding, normalization version, byte length bucket |
| Workload | Hash/verify, correct/wrong candidate, concurrency, arrival pattern |
| Measurement | Warm-up count, sample count, duration, benchmark tool version |
| Dependencies | Whether DB/KMS/secret cache/MFA are included in the measurement |
| Result | p50/p95/p99, throughput, CPU, RSS, throttling, errors |

If CPU generation, container quotas, native libraries, or runtimes change, older numbers may no longer be representative.

### 7.2. Hash and Verify Are Two Separate Measurements

- **Hash benchmark:** creates a new verifier, including API random salt generation.
- **Verify benchmark:** checks a candidate password against a pre-created verifier.
- **Negative verify:** checks a wrong password and confirms the library properly returns a mismatch.
- **End-to-end login:** includes account lookup, KMS/pepper, KDF, state checks, MFA, and sessions per scenario.

Never create a new verifier inside each verify benchmark iteration, as that measures two operations by mistake. Never benchmark only hash creation and extrapolate verify latency.

### 7.3. Use Synthetic Inputs

- Generate synthetic passwords covering ASCII and Unicode per input policy.
- Include short, medium, and supported boundary byte lengths.
- Never use production passwords or user-sourced data.
- Never print passwords/verifiers to stdout, reports, APM, or CI artifacts.
- Use the identical synthetic fixture set when comparing profiles.

If the system normalizes Unicode, benchmarks and tests must use the exact input policy version. Never alter normalization between creation and verification.

### 7.4. Warm-Up and Sample Repetitions

1. Run warm-up so libraries, allocators, and runtime stabilize.
2. Collect multiple samples rather than a single timing.
3. Isolate cold-start runs from steady state.
4. Measure at both single-request and projected concurrency.
5. Run long enough to expose thermal throttling, GC, queueing, and memory pressure.
6. Repeat benchmarks across multiple instances or deployments.
7. Report medians and tail percentiles; never rely solely on averages.

### 7.5. p50, p95, and p99

| Metric | Interpretation |
| --- | --- |
| p50 | Typical user at the middle of the distribution |
| p95 | 5% of requests are slower than this threshold |
| p99 | 1% of requests are slower than this threshold; sensitive to queueing/contention |
| Throughput | Verifications completed per second |
| Peak RSS | Highest resident memory during the scenario |
| CPU throttling | Extent of CPU quota throttling |
| Queue wait | Time spent waiting for a KDF slot |
| Rejection/error rate | Requests rejected or failing due to capacity |

A profile with a fast p50 whose p99 climbs sharply under concurrency is generally unsuitable for login bursts.

## 8. Benchmarking Across Multiple Concurrency Levels

A KDF that is fast for a single request can slow dramatically when running concurrently. Measure a matrix:

| Load Level | Objective |
| --- | --- |
| 1 in-flight | Baseline latency |
| 2–4 in-flight | Initial contention impact |
| 50% KDF cap | Operation at moderate load |
| 100% KDF cap | Operating at defined operational limit |
| Above KDF cap | Verify admission/queue/load shedding |
| Short burst | Check spikes and peak memory |
| Sustained peak | Check thermals/GC/memory pressure |

Never run unbounded overload benchmarks on shared or production systems. Use isolated environments, enforce resource caps, and stop if OOM/throttling breaches guardrails.

### 8.1. Profile Matrix

For each algorithm, test multiple permitted profiles:

- Argon2id: vary `m`, then tune `t`; measure `p` under real CPU quotas.
- scrypt: test valid `N/r/p` tuples; inspect peak memory and allocations.
- bcrypt: step cost incrementally; verify ~2x scaling and input behavior.
- PBKDF2: test iterations within the security floor and CPU budget; confirm PRF.

You do not need to test every combination. Pick a small matrix grounded in policy and resource limits; stop early if a profile already violates memory caps or latency SLOs.

### 8.2. Mixed-Workload Benchmarks

Production typically holds multiple historical verifier types. Testing only new Argon2id understates real load. Build a synthetic workload reflecting shares of:

- Current profile.
- Legacy bcrypt/scrypt/PBKDF2.
- Hashes needing rehash.
- Wrong-password logins.
- Non-existent accounts and dummy verify if used by the architecture.

Proportions come from aggregate operational telemetry—never export account/hash lists. Measure both per-bucket and aggregate behavior to see which profile dominates capacity.

## 9. Python Example: Measuring Argon2id Hash and Verify

This example uses `argon2-cffi`. It is an illustrative harness for one profile in one process, not a distributed load generator. The password is a synthetic fixture, not a real secret.

~~~python
from math import ceil
from statistics import median
from time import perf_counter

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


def percentile(samples, p):
    ordered = sorted(samples)
    index = max(0, ceil(p * len(ordered)) - 1)
    return ordered[index]


def measure(operation, *, warmups=5, samples=100):
    for _ in range(warmups):
        operation()

    durations_ms = []
    for _ in range(samples):
        started = perf_counter()
        operation()
        durations_ms.append((perf_counter() - started) * 1000)

    return {
        "p50_ms": median(durations_ms),
        "p95_ms": percentile(durations_ms, 0.95),
        "p99_ms": percentile(durations_ms, 0.99),
        "samples": len(durations_ms),
    }


hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

synthetic_password = "synthetic-benchmark-only-Password-2026"
fixture_verifier = hasher.hash(synthetic_password)

hash_result = measure(lambda: hasher.hash(synthetic_password))
verify_result = measure(
    lambda: hasher.verify(fixture_verifier, synthetic_password)
)

try:
    hasher.verify(fixture_verifier, "synthetic-wrong-password")
except VerifyMismatchError:
    negative_verify_result = "MISMATCH_EXPECTED"
else:
    raise AssertionError("Negative verification unexpectedly succeeded")

# Print metrics only; never print passwords or verifiers.
print({"hash": hash_result, "verify": verify_result})
print({"negative_verify": negative_verify_result})
~~~

Notes:

- `memory_cost` in this API is specified in KiB.
- Each `hash()` call generates a new salt through the library.
- `verify()` uses the pre-generated verifier.
- Measure hash and verify separately.
- This example measures sequentially in one process; concurrency must be tested with a dedicated harness.
- Do not use `tracemalloc` to determine peak RAM of a native KDF; it does not fully track native allocations.
- Measure RSS/container memory with OS/container metrics in an isolated process.
- When benchmarking multiple profiles, record profile ID and library version, never verifiers.

## 10. Deciding an Argon2id Profile Step by Step

A practical workflow:

### Step 1 — Define the Floor

Read applicable policies/standards and identify the Argon2id variant, version, and minimum `m/t/p`. If compliance mandates a different algorithm, document that constraint.

### Step 2 — Pick Memory Candidates

Test memory levels within the RAM allocatable to KDF. Do not start at the largest setting a server can run once; reserve memory for concurrency and baseline application needs.

### Step 3 — Measure Time Cost

At each memory level, measure candidate `t` values. Pick a guessing resistance level that fits the latency budget, checking p95/p99 under load.

### Step 4 — Evaluate Parallelism

Test `p` under actual CPU quotas. Observe CPU throttling, throughput, and peak memory. Do not use `p` to compensate for under-provisioned CPU.

### Step 5 — Run Concurrency Tests

Measure at 1, 2, 4, and the expected KDF cap; then test above cap to confirm bounded queueing/admission.

### Step 6 — Choose Profile and Archive Evidence

Store parameters, library, runtime, hardware, benchmark report, SLO, and approver. All nodes must support the new profile before the application begins writing new hashes.

### Step 7 — Monitor Post-Rollout

Monitor KDF latency, memory, CPU, queue wait, login p99, error rate, and rehash rate. Have rollout halt thresholds if SLOs or resource guardrails are breached.

## 11. Deciding Between Argon2id, bcrypt, scrypt, and PBKDF2

| Situation | Evaluation Path |
| --- | --- |
| New system, no special constraints | Prioritize benchmarking Argon2id |
| Need a memory-hard KDF, Argon2id unavailable | Evaluate scrypt and approved implementations |
| Need compatibility with existing bcrypt system | Keep legacy bcrypt verification with a rehash roadmap |
| Environment mandates FIPS/validated modules | Evaluate PBKDF2-HMAC-SHA-256 in an approved crypto module |
| RAM-constrained devices/servers | Measure lowest policy-accepted memory-hard profile and revisit architecture |
| Workloads with heavy login bursts | Benchmark concurrency, queues, and admission; never pick cost from single latency alone |

Never select an algorithm solely from a generic benchmark chart on the Internet. Benchmarks must match your hardware, library/provider, and production-like workload.

## 12. Managing Profiles and Metadata in Applications

Profiles must be server-controlled. Clients must never submit `m`, `t`, `p`, bcrypt cost, scrypt `N/r/p`, or PBKDF2 iterations to ask the server to run arbitrary KDFs.

### 12.1. Profile Registry

An internal registry might look like:

~~~yaml
profile_id: password-argon2id-2026-01
algorithm: argon2id
version: 19
parameters:
  memory_kib: 65536
  time_cost: 3
  parallelism: 1
salt_length_bytes: 16
output_length_bytes: 32
input_policy_version: password-input-v2
library:
  name: argon2-cffi
  version: "pinned-and-reviewed"
status: active
approved_at: "2026-01-15"
~~~

This is an example structure, not a configuration file to copy verbatim into production. Never store pepper key material in the registry; store only a key ID/version if the scheme needs a reference.

### 12.2. Self-Describing Hashes

Argon2id's PHC format can carry variant/version/parameters/salt/digest; bcrypt carries prefix/cost; scrypt/PBKDF2 formats depend on library or application serialization. Even with self-describing verifiers, the server still needs:

- An allowlist of algorithms/variants/versions.
- Cost bounds enforced before invoking the KDF.
- Approved parsers/libraries.
- Explicit input policy version.
- Migration paths for historical formats.

Never trust cost parameters read from a database unconditionally. If a record is tampered with or malformed, huge parameters can cause DoS at login.

### 12.3. Do Not Infer Profiles from Field Names Alone

An `iterations` column does not specify whether the PRF is HMAC-SHA-256 or HMAC-SHA-1. A `cost` column does not specify the bcrypt variant. Scheme/version must be explicit and validated.

## 13. Input Policy Is Part of the Profile

Two systems with identical Argon2id parameters can fail to verify the same password if they convert passwords to bytes differently.

Specify:

- Encoding (typically UTF-8).
- Whether Unicode normalization applies and which version.
- Byte-length limit prior to KDF.
- Legacy bcrypt 72-byte compatibility behavior if present.
- Handling of NUL/control characters per library and API.
- Whether a pre-hash/pepper transform exists; if so, version it.

Never add `trim()`, lowercasing, or Unicode normalization arbitrarily just to simplify benchmarks. Those transformations alter the user's chosen secret.

### 13.1. Measure Length in Bytes

Password length caps must be enforced consistently and by byte length when algorithms enforce byte limits. For example, a single Unicode character can span multiple UTF-8 bytes; character count does not equal byte count.

### 13.2. Prevent Long Inputs from Causing Pre-KDF DoS

Set sensible request body and password byte-length limits prior to granting a KDF slot. You do not need to store or log passwords to track lengths; keep only coarse metadata such as length buckets if truly necessary and non-linkable.

## 14. Benchmarks Must Account for Account Enumeration and Overload

When an account does not exist, systems may run a dummy verify to reduce timing differences. Dummy verify also consumes KDF capacity. When benchmarking:

- Measure existing account / wrong password.
- Measure non-existent account / dummy verifier.
- Measure response bodies/statuses and timing distributions.
- Enforce rate limiting and admission control before dummy KDF.
- Do not generate a fresh dummy hash per request.
- Ensure dummy verifiers can never result in successful authentication.

Never claim an entire endpoint is constant-time simply because both branches execute the same KDF. Database lookups, caches, legacy profiles, queues, and networking can still introduce timing differences.

## 15. Profile Rollout and Cross-Node Compatibility

A parameter change typically spans multiple application releases:

1. Deploy code capable of verifying both old and new profiles.
2. Confirm every node/region has library support for the new format.
3. Update the active write profile in the server-side registry.
4. New hashes use the new profile.
5. Successful logins can rehash older verifiers per policy and budget.
6. Track the remaining fraction of legacy records.
7. Deprecate verification of old profiles only after a migration/recovery plan and evidence show no remaining dependencies.

Never deploy nodes that only verify the new profile while older nodes can still receive traffic and write old hashes—or vice versa, never write new hashes before the whole fleet has compatible readers.

### 15.1. Rehash-on-Login

When a correct password verifies under an older profile:

- Create a new verifier using the active profile, fresh salt, and current input policy per migration design.
- Use CAS keyed on verifier/hash revision/secret version.
- Never overwrite concurrent password resets/changes.
- On CAS conflict, re-read state; never retry writing with stale results.
- Run rehash only when KDF budget permits; skip it when policy allows.
- Never place plaintext passwords onto a background queue.

You cannot rehash an old hash directly into a new hash because you do not have the original password. You need the candidate password just supplied by the user and verified successfully.

### 15.2. Application Rollbacks

Rolling back a binary does not justify rolling back the write profile if the older build cannot read newly written hashes. Check the compatibility matrix prior to rollout; if rollback is required, the older build must possess readers for all written formats, or traffic must route to a compatible build.

## 16. Guardrails Before Calling the KDF

A verifier record may contain corrupted or attacker-modified metadata. Prior to invoking the KDF:

1. Parse scheme/version with an approved parser.
2. Confirm the algorithm is on the allowlist.
3. Confirm costs lie within configured bounds.
4. Confirm salt/output lengths are valid.
5. Confirm the input policy version is supported.
6. Check KDF admission slot and deadline.
7. If a pepper is required, confirm valid key ID and dependency readiness.

Never allow records to specify unbounded memory/iterations. Never fall back to MD5/SHA-1 on parse errors. Never sequentially try multiple KDFs to “guess” the format.

## 17. Safe Benchmark Metrics and Reporting

Metrics should enable comparing profiles without creating another secret store.

### 17.1. Appropriate Metrics

- Algorithm family and low-cardinality profile ID.
- Hash/verify duration p50/p95/p99.
- Throughput and in-flight count.
- KDF queue depth/wait/rejections.
- CPU utilization/throttling.
- Container RSS/peak memory/OOM.
- DB pool wait and query latency.
- KMS latency/throttles if a pepper is used.
- Rehash attempted/succeeded/skipped/CAS conflicts.
- Error classes and application/library versions.

### 17.2. Exclude from Reports

- Candidate passwords or new passwords.
- Full PHC/MCF verifiers or salt/digest bundles.
- Peppers, KMS secrets, or reset tokens.
- Raw emails/usernames/account IDs as labels.
- Request bodies or SQL bind values.
- Production data usable for offline guessing.

Benchmark reports should contain only profile metadata, environment details, aggregate metrics, sample counts, timestamps, commit/build IDs, and approvers.

## 18. Profile Decision Matrix

A decision table should capture security, performance, and operational viability:

| Criterion | Argon2id | bcrypt | scrypt | PBKDF2 |
| --- | --- | --- | --- | --- |
| Memory hardness | Yes | Low | Yes | Negligible |
| CPU cost control | `t`, `p` | Cost | `N/r/p` | Iterations |
| RAM per operation | Significant, configurable | Low | Significant, configurable | Low |
| Input compatibility concern | Input bytes/policy | Common 72-byte limit | Input bytes/policy | Input bytes/policy |
| Common use | New password hashing | Legacy/interoperability | Alternative memory-hard KDF | Compliance/platform constraint |
| Benchmark focus | RAM + CPU + concurrency | CPU + cost scaling | RAM + CPU + memory cap | CPU + iterations |
| Migration | Verify old profiles, rehash on login | Keep legacy, upgrade gradually | Verify exact parameters | Verify exact PRF/iterations |

No row in this table replaces the threat model and empirical benchmarks. Final profile selection requires security review and owner sign-off.

## 19. Case Study: Choosing a Profile for a Learning Platform

A platform runs three node classes:

- Standard API node: 4 vCPU, 4 GiB RAM.
- Large API node: 8 vCPU, 16 GiB RAM.
- Batch worker: shares cluster, receives no login traffic.

The team wants one active profile for all new accounts to keep things simple. Initial benchmarks ran only on the large node with a single Argon2id 64 MiB, `t=3`, `p=1` call. p50 looked good, so the team proposed rollout.

### 19.1. Issues Discovered

When tested on the smaller node and realistic concurrency:

1. Peak RSS for 8 concurrent KDFs exceeded headroom.
2. Containers hit CPU throttling and p99 jumped sharply.
3. Autoscaler spawned more pods, driving up total DB pool connections.
4. Legacy bcrypt share caused some logins to incur extra rehash work.
5. KMS latency climbed because pepper lookups were omitted from non-end-to-end benchmarks.

### 19.2. Decision

The team did not immediately cut cost. They:

- Re-benchmarked on the smallest node class allowed to serve logins.
- Set KDF concurrency caps and a global admission budget.
- Separated KDF-only benchmarks from end-to-end benchmarks with KMS/DB.
- Evaluated Argon2id profiles within the security floor and memory budget.
- Tested `p` against actual CPU quotas.
- Capped rehash work during bursts.
- Ensured every node verified the profile before enabling writes for the new profile.

The final result must be recorded in the profile registry alongside benchmark evidence; never extrapolate from hypothetical figures in this case study.

### 19.3. Analysis Questions

1. Why was p50 on the large node insufficient to approve a fleet-wide profile?
2. Why must peak RSS be measured under concurrency?
3. When can raising Argon2id `p` make p99 worse?
4. Why measure KDF-only and end-to-end login separately?
5. Roughly how does incrementing bcrypt cost by 1 affect work?
6. Why do scrypt `N/r/p` need bounds prior to execution?
7. Why cannot PBKDF2 iterations be compared directly to Argon2id `t`?
8. Why must work factors never be changed by editing metadata in existing verifiers?
9. Why deploy compatible readers before writing a new profile?
10. When may rehash-on-login be skipped to protect capacity?

## 20. Parameter-Decision Test Suite

| ID | Scenario | Expected Result |
| --- | --- | --- |
| BP-01 | Argon2id baseline profile | Accurate hash/verify, valid metadata parsing |
| BP-02 | Argon2id memory candidates | Peak RSS measured and within budget |
| BP-03 | Argon2id time candidates | Latency/CPU recorded per profile |
| BP-04 | Argon2id parallelism candidates | p95/p99 and CPU throttling compared |
| BP-05 | Argon2id profile at concurrency cap | No OOM; queueing/rejection matches policy |
| BP-06 | Argon2id cost beyond allowlist | Rejected before invoking KDF |
| BP-07 | Stepwise bcrypt cost increase | Work/latency scales roughly exponentially |
| BP-08 | bcrypt 72-byte input | Matches input policy and library version |
| BP-09 | bcrypt long Unicode input | No unintended silent truncation |
| BP-10 | Valid scrypt `N/r/p` | Accurate verify and memory within bounds |
| BP-11 | Out-of-bounds scrypt parameters | Blocked prior to large allocation |
| BP-12 | Correct PBKDF2 PRF | Accurate verify for PRF/iterations |
| BP-13 | PBKDF2 iterations below policy | Disallowed for new hashes |
| BP-14 | Isolated hash benchmark | Measures verifier and salt creation only |
| BP-15 | Isolated verify benchmark | Uses pre-generated verifier fixtures |
| BP-16 | Negative verify | Wrong password rejected |
| BP-17 | Unicode input policy | Hash/verify use identical encoding/normalization version |
| BP-18 | Salt generation | Different salts generated across hashes of same password |
| BP-19 | Benchmark warm-up | Cold start isolated from steady state |
| BP-20 | p50/p95/p99 reporting | Percentiles computed over sufficient samples |
| BP-21 | Single concurrency | Baseline latency recorded |
| BP-22 | Mixed concurrency | Peak RSS/CPU/queue measured |
| BP-23 | Burst above cap | Load shedding, no unbounded queues |
| BP-24 | Sustained peak | No memory leaks/OOM/throttling beyond guardrails |
| BP-25 | Native memory measurement | Uses RSS/container metrics, not `tracemalloc` alone |
| BP-26 | Library version change | Benchmarks and compatibility re-run |
| BP-27 | CPU generation/quota change | Profile re-benchmarked on target node |
| BP-28 | KMS/pepper latency | End-to-end benchmark isolates dependency time |
| BP-29 | DB query latency | KDF-only and full login metrics kept separate |
| BP-30 | Legacy bcrypt/scrypt/PBKDF2 mix | Mixed workload reflects migration state |
| BP-31 | Rehash wave | Rehash quota does not push verify past SLO |
| BP-32 | Profile rollout | All nodes verify new profile prior to writes |
| BP-33 | App build rollback | Rolled-back build reads all written verifiers |
| BP-34 | Malformed PHC/MCF | Fails closed, no algorithm fallback |
| BP-35 | Metrics/report inspection | Zero passwords, verifiers, salts, peppers, or tokens |
| BP-36 | Repeated benchmark runs | Results and metadata reproducible; variance explained |

Run tests with synthetic accounts/passwords in an isolated benchmark environment. Stop if memory/CPU guardrails are crossed; never use production data and never run brute-force attacks.

## 21. Parameter Approval Checklist

- [ ] Threat model and security floor documented.
- [ ] Current guidance/standards and compliance requirements verified.
- [ ] Algorithm, variant, version, and all cost parameters recorded as a profile.
- [ ] Salt generated randomly and uniquely per hash by an approved library.
- [ ] Pepper, if used, managed outside the database with versioned key IDs.
- [ ] Input encoding, Unicode normalization, byte limits, and legacy behavior versioned.
- [ ] Hash and verify benchmarked separately.
- [ ] Negative verify and input boundary tests included.
- [ ] Benchmarked on exact CPU, RAM, runtime, libraries, and container limits.
- [ ] Warm-up, sufficient samples, p50/p95/p99, and repeat runs included.
- [ ] Peak RSS/native memory measured under concurrency.
- [ ] CPU throttling, throughput, queue wait, and rejections measured.
- [ ] KDF-only benchmark isolated from end-to-end login with DB/KMS/MFA.
- [ ] Mixed legacy profiles and rehash workload tested.
- [ ] Per-instance caps, global admission, and bounded queues verified.
- [ ] Profile meets security floor and UX SLO with headroom.
- [ ] Every node supports verifying the new profile before writes begin.
- [ ] Compatibility matrix, rollback plan, and rehash policy documented.
- [ ] Profile registry contains no secret material; cost bounds enforced.
- [ ] Benchmark report contains no passwords, verifiers, salts, peppers, or account identifiers.
- [ ] Security/platform owner sign-off and next review date recorded.

**Key takeaway:** deciding password KDF parameters is an evidence-based balance among **offline guessing cost, latency, and capacity**. Argon2id/scrypt require measuring RAM and CPU under concurrency; bcrypt roughly doubles cost per step; PBKDF2 scales work with iterations. Use guidance as a security floor, benchmark hash and verify separately on real hardware, measure p95/p99 and peak RSS, enforce bounds/admission control, version profiles, and perform compatible rollouts. Never arbitrarily lower work factors, never edit metadata to “upgrade” hashes, and never trade authentication correctness for throughput.

### References

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — KDF selection, reference parameters, salts, peppers, and bcrypt input limits.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — Argon2id, memory/time/parallelism, and recommended profiles.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt parameters and memory requirements.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 and PRFs.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — password verifiers and authentication.
- NIST, [SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — managing pepper/key material and key lifecycles.
- Python, [argon2-cffi PasswordHasher API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — Argon2id API and parameters.
- Python, [time.perf_counter](https://docs.python.org/3/library/time.html#time.perf_counter) — monotonic clock for benchmark durations.
- Google SRE, [Handling Overload](https://sre.google/sre-book/handling-overload/) — capacity, admission control, and load shedding.
- Google SRE, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — queueing, retries, and cascading failures.
