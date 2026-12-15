# Hands-on Project: Choosing a KDF and Parameters

In this project, you will select a password hashing algorithm and tune parameters for a simulated login service. You will benchmark Argon2id, bcrypt, scrypt, and PBKDF2 in the same environment, measure both verification time and resource consumption, and then make a decision based on security requirements and serving capacity.

The goal is not to find a single parameter set that is best for every system. An appropriate configuration must make offline password guessing expensive, while keeping login latency and CPU/memory usage within the operational limits of that specific service.

## 1. Scenario and Output Requirements

You are an engineer responsible for an authentication service with approximately 50,000 accounts. The service runs in containers with CPU and memory limits and must handle login bursts concentrated at the start of the workday. Currently, the team wants to standardize the configuration for new passwords and plan upgrades for legacy hashes.

Project requirements:

- Compare the four options: Argon2id, bcrypt, scrypt, and PBKDF2.
- Use a unique random salt for each hash generation.
- Record the algorithm and all parameters required to re-verify the hash.
- Measure hash generation and verification times using the same machine, runtime, and test dataset.
- Measure p50/p95, CPU, memory, and the ability to handle multiple concurrent verifications.
- Select a target configuration and explain the rationale, limits, and compatibility approach.
- Demonstrate that legacy hashes can be upgraded after successful password verification.
- Confirm that rate limiting and concurrency limits protect the endpoint from KDF overload.

All tests use synthetic accounts and passwords in a lab or staging environment. Do not include production hashes, real user passwords, or secrets in scripts, reports, or the source repository.

## 2. Preparing the Lab Environment

Choose a machine or container representative of the deployment environment. Record the operating system, CPU architecture, vCPU count, memory limits, Python version, library versions, and container limits. If benchmarking on a laptop while production runs on a different machine, the results are only for reference and must be re-run on representative hardware before approval.

Example library installation for Python:

```bash
python -m venv .venv
```

Activate the virtual environment according to your operating system, then install the dependencies:

```bash
python -m pip install argon2-cffi bcrypt
```

`hashlib.scrypt` and `hashlib.pbkdf2_hmac` are available in the Python standard library. Record the installed dependency versions in a lockfile or lab report so others can reproduce the measurements.

Create a test password of moderate length that contains no personal data and does not reuse any real password. The example in the script is a fixed string for lab use only. In a real system, the password comes from the user and must never be hard-coded.

## 3. Defining Criteria Before Benchmarking

Before running tests, write down the limits to avoid choosing an algorithm simply because a single measurement looks fast.

| Criterion | Question to answer |
|---|---|
| Security | Is the algorithm suitable for password hashing and still actively maintained? |
| Offline guessing cost | Do the parameters significantly increase the CPU/memory cost per attempt? |
| Latency | Is verify p95/p99 within the login experience target? |
| Memory | How many concurrent verifications can run before hitting the RAM limit? |
| Throughput | Can the service handle normal load and expected bursts? |
| Compatibility | Does it support the current runtime, libraries, storage format, and deployment requirements? |
| Operations | Can parameters be benchmarked, monitored, upgraded, and can legacy hashes be handled? |

Set an SLO for the login endpoint and a dedicated resource budget for the KDF. For example, the team might set a target verify p95 below an internal threshold and reserve a portion of container memory for KDF workers; concrete numbers must come from the service's requirements, not be copied from this project.

## 4. Choosing Initial Lab Parameter Sets

To begin the comparison, you can use the following test configurations. These serve as a lab baseline for collecting data, not a production configuration applicable to every machine.

| Algorithm | Initial lab configuration | Meaning |
|---|---|---|
| Argon2id | memory cost 19 MiB, time cost 2, parallelism 1 | Memory-hard KDF; memory cost is passed to the library in KiB |
| bcrypt | cost factor 12 | Cost increases exponentially when increasing cost; check the library's input limit |
| scrypt | `N=2^14`, `r=8`, `p=1` | Memory-hard; approximate memory depends on `128 × N × r` bytes, plus overhead |
| PBKDF2 | HMAC-SHA-256, 600,000 iterations | Broad compatibility; cost is primarily CPU and iteration count |

These values are only a starting point. Check current security guidance, environment requirements, and library versions before choosing actual parameters. Do not lower parameters below policy minimums just to make the benchmark run faster.

## 5. Writing the Hash Generation and Verification Benchmark

The following script separately measures hash generation and verification times. Each hash generation creates a new random salt. Each verification uses the exact record just created. The script uses the same lab password across algorithms to compare under identical input conditions.

Save as `benchmark_kdf.py`:

```python
import hashlib
import hmac
import os
import statistics
import time

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerifyMismatchError


PASSWORD = b"Lab-only password with enough length 2026!"
WRONG_PASSWORD = b"This is a different lab password."
REPEATS = 20

argon = PasswordHasher(
    time_cost=2,
    memory_cost=19 * 1024,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def argon_hash(password):
    return argon.hash(password.decode("utf-8"))


def argon_verify(encoded, password):
    try:
        return argon.verify(encoded, password.decode("utf-8"))
    except VerifyMismatchError:
        return False


def bcrypt_hash(password):
    return bcrypt.hashpw(password, bcrypt.gensalt(rounds=12))


def bcrypt_verify(encoded, password):
    return bcrypt.checkpw(password, encoded)


def scrypt_hash(password):
    salt = os.urandom(16)
    digest = hashlib.scrypt(
        password,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return salt, digest


def scrypt_verify(record, password):
    salt, expected = record
    actual = hashlib.scrypt(
        password,
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return hmac.compare_digest(actual, expected)


def pbkdf2_hash(password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password, salt, 600_000, dklen=32
    )
    return salt, digest


def pbkdf2_verify(record, password):
    salt, expected = record
    actual = hashlib.pbkdf2_hmac(
        "sha256", password, salt, 600_000, dklen=32
    )
    return hmac.compare_digest(actual, expected)


def timed_call(function, *args):
    started = time.perf_counter()
    result = function(*args)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return result, elapsed_ms


def percentile95(values):
    return statistics.quantiles(values, n=20, method="inclusive")[18]


def benchmark(name, make_hash, verify_hash):
    hash_times = []
    verify_times = []

    for _ in range(REPEATS):
        record, hash_ms = timed_call(make_hash, PASSWORD)
        valid, verify_ms = timed_call(verify_hash, record, PASSWORD)
        assert valid, f"{name}: correct password did not verify"
        assert not verify_hash(record, WRONG_PASSWORD), (
            f"{name}: wrong password was accepted"
        )
        hash_times.append(hash_ms)
        verify_times.append(verify_ms)

    return {
        "algorithm": name,
        "hash_median_ms": statistics.median(hash_times),
        "verify_median_ms": statistics.median(verify_times),
        "verify_p95_ms": percentile95(verify_times),
    }


if __name__ == "__main__":
    cases = [
        ("Argon2id", argon_hash, argon_verify),
        ("bcrypt", bcrypt_hash, bcrypt_verify),
        ("scrypt", scrypt_hash, scrypt_verify),
        ("PBKDF2-SHA256", pbkdf2_hash, pbkdf2_verify),
    ]

    for case in cases:
        print(benchmark(*case))
```

Run the script:

```bash
python benchmark_kdf.py
```

The script is a simple learning tool. It does not yet measure memory usage, per-process CPU, or concurrent throughput. For Argon2id and scrypt, you must add process/container-level resource measurement using appropriate OS or platform tools. When moving to a real application, store parameter metadata alongside the salt and digest; the two scrypt/PBKDF2 functions in the script only return tuples to illustrate the computation and are not complete storage format serializers.

## 6. Reading Benchmark Results

Run each configuration multiple times, discard warm-up runs if the runtime has warm-up overhead, and record both median and p95. Do not compare measurements taken on different machines as if conditions were equivalent.

Create a results table with at least the following columns:

| Algorithm | Parameters | Hash median | Verify median | Verify p95 | Peak memory | CPU | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| Argon2id | m/t/p | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Memory-hard |
| bcrypt | cost | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Check input limit |
| scrypt | N/r/p | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Memory-hard |
| PBKDF2 | PRF/iterations | Actual measurement | Actual measurement | Actual measurement | Actual measurement | Actual measurement | CPU-bound |

Do not fill in estimated numbers. Record the library version, CPU, RAM, container limits, and iteration counts as well. If one algorithm is faster, ask whether it is using a lower protection cost. Comparisons are meaningful only when each configuration already meets the minimum protection level accepted by the organization.

## 7. Tuning Parameters to Target

After the baseline, adjust one parameter at a time to observe the impact. Do not change multiple variables simultaneously, as it will be difficult to tell which factor caused the change.

### Argon2id

- Increase `memory_cost` to raise the memory required per verification; check total RAM when many requests run concurrently.
- Increase `time_cost` to raise the number of passes; measure the impact on latency.
- Adjust `parallelism` according to CPU core count and library implementation; do not assume increasing parallelism always makes a single request faster when many requests run concurrently.

### bcrypt

- Increase the cost factor step by step and measure verification time; cost grows exponentially.
- Verify the prefix and compatibility behavior of the library version.
- Test long passwords against the library's byte limit, ensuring the application does not silently truncate inputs.

### scrypt

- Increase `N` to raise computational and memory cost according to algorithm properties.
- Evaluate `r` and `p` alongside memory limits, latency, and concurrency capacity.
- Check `maxmem`/runtime memory limits if exposed by the API; configured limits must suffice for the chosen parameters without opening a path to unbounded resource consumption.

### PBKDF2

- Select a PRF supported by the library and policy.
- Increase the iteration count according to current guidance and actual benchmarks.
- Explicitly record digest length, salt, and format version; do not store the iteration count only in separate documentation.

After each change, re-run the single-operation benchmark and test verification with matching and mismatching passwords. Record the old configuration, new configuration, results, rationale, and approver.

## 8. Calculating Concurrency and Memory Budget

The latency of a single verification is not enough to evaluate service capacity. A memory-hard configuration may run fine for one request but cause an OOM when many requests arrive simultaneously.

Initial estimate for Argon2id:

\[
M_{KDF} \approx m \times C
\]

Where `m` is the memory cost per verification and `C` is the number of concurrent verifications. With an example of 19 MiB and 20 concurrent verifications, the memory reserved for the KDF alone is approximately 380 MiB, not counting the runtime, application, allocator, and overhead.

For scrypt, the main memory component can be approximated by:

\[
M_{scrypt} \approx 128 \times N \times r
\]

This is an estimate for a single computation, excluding library and OS overhead. Measure actual peak memory to determine safe concurrency.

Calculate the worker limit from the resource budget:

\[
C_{max} \leq \left\lfloor
\frac{M_{budget}-M_{overhead}}{M_{per\ verify}}
\right\rfloor
\]

The practical limit must also account for CPU, latency, non-KDF requests, and burst headroom. Do not set concurrency equal to total RAM divided by memory cost, because the application also needs memory for other components.

During load testing, increase the number of concurrent requests in steps. Monitor p95/p99, throughput, queue depth, CPU, RAM, swap, timeouts, and OOMs. When the queue grows continuously, the system needs backpressure or controlled rejection instead of continuing to accept requests indefinitely.

## 9. Designing Authentication Limits Around the KDF

Place rate limiting before the verification step so requests exceeding the threshold do not consume KDF cost. Combine per-account, source, and service-wide limits. Add a semaphore or worker pool to cap the number of KDF operations running concurrently.

Proposed processing flow:

```text
Receive login request
        |
        v
Normalize identifier and determine trusted source
        |
        v
Check per-account / IP / global rate limits
        |
        +---- Exceeds threshold ----> Return appropriate rate-limit response
        |
        v
Check KDF worker slot and bounded queue
        |
        +---- Out of capacity ----> Backpressure or controlled rejection
        |
        v
Read hash and validate format/parameters against allowlist
        |
        v
Verify with KDF
        |
        v
If successful: check needs_rehash and perform conditional update
```

Do not limit solely by IP, because multiple users may share NAT and attacks can be distributed. Do not rely solely on locking accounts after failed attempts, because attackers can cause denial of service for legitimate users. Record aggregated metrics for rate-limit decisions, concurrent verifications, and queue depth.

## 10. Selecting the Target Algorithm and Parameters

After measuring, create a decision record with clear rationale. The table below serves as a reference guide when weighing options:

| Option | When suitable | Points to watch |
|---|---|---|
| Argon2id | Preferred default for new systems when library and environment support is solid | Must manage memory cost, concurrency, and benchmark against container limits |
| scrypt | When a memory-hard KDF is needed and a maintained, compatible library is available | Must control `N`, `r`, `p`, and memory limits |
| bcrypt | When maintaining legacy systems or needing compatibility with existing formats | Has a byte-based input limit and cost mainly increases CPU time |
| PBKDF2 | When compatibility requirements or validated cryptographic environments require PBKDF2 | Choose an appropriate PRF/iteration count; do not treat legacy iteration counts as sufficient today |

Argon2id is generally a good starting choice for new systems. However, the final decision must consider deployment requirements, supported libraries, organizational policy, benchmarks, and operational capacity. If compliance requirements or validated cryptographic modules apply, verify permitted algorithms and implementations before approval.

The decision record must state:

- Algorithm, version, and library.
- Exact parameters and storage format.
- Benchmark results on representative hardware.
- Latency SLO, memory budget, and maximum concurrency.
- Rationale for selection, rejected alternatives, and residual risks.
- How legacy hashes are rehashed, compatibility timeline, and handling of inactive accounts.
- Approver, effective date, and conditions requiring re-benchmarking.

## 11. Practicing Verification and Hash Upgrades

An application must store metadata alongside the hash to verify with the exact parameters used at creation time. Argon2id and bcrypt typically provide self-describing strings via libraries. For scrypt/PBKDF2, if the library does not return a self-describing format, the application must store the algorithm ID, version, parameters, salt, and digest according to a tested schema.

Pseudo-code for the upgrade flow:

```python
def authenticate(user, password):
    record = credential_store.load(user.id)
    verify_result = verify_with_allowed_format(record, password)

    if not verify_result:
        return authentication_failed()

    if needs_rehash(record, current_policy):
        replacement = hash_password(password, current_policy)
        credential_store.compare_and_swap(
            user.id,
            expected_record_version=record.version,
            new_hash=replacement,
        )

    return authentication_succeeded()
```

This is pseudo-code; function names and update mechanics must be replaced with actual APIs. `compare_and_swap` or conditional updates prevent a login request from overwriting a newer hash created by a concurrent password change operation. Do not log passwords or full hash values.

Practice these cases:

1. Create a new hash under the target policy and verify the correct password.
2. Verifying a wrong password must return failure.
3. Generate two hashes for the same password; different salts must produce different hash strings, yet both must verify.
4. Create a legacy record using an older lab configuration; verify successfully and then check `needs_rehash`.
5. Rehash using the target configuration and re-verify the password.
6. Simulate two concurrent update requests; the stale operation must not overwrite the newer record.
7. Test a record with an unsupported algorithm ID or out-of-bounds parameters; the system must safely reject it before running an expensive KDF.

## 12. Testing and Acceptance Criteria

Complete the following test matrix in the lab environment:

| Test | Expected result |
|---|---|
| Hash the same password twice | Different salts and two different hashes |
| Verify correct password | Succeeds for all supported formats |
| Verify wrong password | Fails; does not disclose account details |
| Truncated format or wrong version | Safely rejected with an internal error code |
| KDF parameters outside allowlist | Does not execute computation with abnormal cost |
| Rehash after successful verification | New hash uses current policy and verifies |
| Concurrent updates | Does not overwrite a newer password change |
| Rate limit exceeded | Request rejected before the KDF step |
| At target concurrency | p95/p99 and resources remain within budget |
| Above target concurrency | Queue/backpressure operates; no OOM or unbounded queue |
| Logs/telemetry | Contains no passwords, hashes, salts, peppers, or tokens |

The project passes when you can demonstrate that the chosen configuration satisfies internal security requirements, login SLOs, and resource limits on representative hardware; has a rehash plan for legacy data; and has test evidence for valid, invalid, malformed, and concurrent load cases.

## 13. Deliverables Package

Create an output directory containing the following items:

```text
kdf-selection-project/
  environment.md
  benchmark_kdf.py
  benchmark-results.csv
  resource-test-results.csv
  kdf-decision-record.md
  target-configuration.yml
  migration-plan.md
  test-report.md
  monitoring-and-runbook.md
```

Minimum contents:

- `environment.md`: CPU, RAM, container limits, OS, runtime, and library versions.
- `benchmark-results.csv`: hash/verify median and p95, sample count, and exact parameters.
- `resource-test-results.csv`: peak memory, CPU, throughput, concurrency, queue, and timeouts.
- `kdf-decision-record.md`: algorithm choice, parameters, rationale, and approval.
- `target-configuration.yml`: target configuration without secrets.
- `migration-plan.md`: legacy formats, verify-then-rehash approach, support deadline, and handling of inactive accounts.
- `test-report.md`: test matrix results and resolved defects.
- `monitoring-and-runbook.md`: metrics, alert thresholds, concurrency limits, and investigation steps.

Do not include sensitive test passwords, production hashes, peppers, or tokens in the deliverables. Use synthetic data and review contents before sharing.

## 14. Self-Assessment Questions

1. Why can you not choose a KDF based solely on the fastest hash time?
2. What problem does salt solve, and why does it not need to be kept secret?
3. What layer of protection does pepper add, and why does rotating the pepper not automatically protect an old hash that was already leaked together with the old pepper?
4. Why does Argon2id require measuring memory when increasing concurrency?
5. When might PBKDF2 or bcrypt be retained for compatibility or environmental requirements?
6. Why can legacy hashes not be migrated to a new algorithm without the original password?
7. When should `needs_rehash` run, and why is a conditional update required?
8. Why must rate limiting run before the KDF, and why is an additional cap on total concurrent verifications needed?
9. Which metrics help identify that the KDF is causing overload?
10. When must the chosen configuration be re-benchmarked?

## 15. Project Grading Rubric

| Category | Points |
|---|---:|
| Environment setup and version documentation | 10 |
| Benchmark covering all four algorithms with median/p95 and clear parameters | 20 |
| CPU, memory, and concurrency measurements | 20 |
| Justified KDF/parameter decision aligned with SLO | 15 |
| Verification, salt, formatting, and rehash working properly | 15 |
| Rate limiting, worker caps, and safe error handling | 10 |
| Complete deliverables, monitoring, and runbook | 10 |
| **Total** | **100** |

The recommended passing score is 80/100, with zero critical defects such as storing plaintext passwords, using a fast general-purpose hash instead of a password KDF, using a static salt, logging secrets, or allowing unbounded hash parameters. These criteria must be met regardless of the total score.

The outcome of the project is an explainable and reproducible decision: the chosen algorithm and parameters are grounded in benchmarks, resource limits, and security requirements; legacy hashes have a migration path; and the login flow has safeguards so the KDF maintains appropriate cost under real operational conditions.
