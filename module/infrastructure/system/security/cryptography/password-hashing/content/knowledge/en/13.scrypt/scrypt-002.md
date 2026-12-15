# scrypt Memory Cost: Understanding N/r/p, RAM Estimation, and Load Testing

When a database containing password hashes is leaked, an attacker can attempt **offline** password guessing on hardware they control. Fast hash functions like SHA-256 allow testing candidates at very high rates. **scrypt** is a password-based key derivation function (KDF) designed so that each computation requires **significant work and a substantial amount of memory**, making large-scale guessing far more expensive.

A defining characteristic of scrypt is its **memory cost**: the number of bytes of memory the algorithm uses depends heavily on its configuration parameters. If set too low, the cost to an attacker may be insufficient. If set too high, the login service may run out of RAM when many users authenticate concurrently. Understanding and measuring memory cost is therefore simultaneously vital for **password security**, **service performance**, and **denial-of-service resilience**.

This lesson focuses on scrypt's memory estimation formula, the three parameters `N/r/p`, measuring on real infrastructure, a Python example with `hashlib.scrypt`, and the workflow for updating hashes when parameters change.

## 1. What Does scrypt Do When Hashing and Verifying Passwords?

scrypt takes a password, a salt, and cost parameters to produce a derived byte string. It can be used to **derive keys from passphrases** or serve as a core component in a **password storage and verification system**.

In the authentication flow:

1. During **registration or password change**, the server generates an independent random salt for the record, runs scrypt with the chosen profile, and stores **the algorithm, N/r/p, salt, and derived output**. Plaintext passwords are never stored.
2. During **login**, the server reads the stored parameters and salt from the existing record, re-derives the output from the submitted password, and compares the result securely.
3. When cost policy changes, the system verifies against the legacy configuration and **only after confirming the password is correct** creates a new hash with the updated configuration and a fresh salt.

### Why Does scrypt Require Memory?

Conceptually, scrypt combines initial and final PBKDF2-HMAC-SHA-256 derivations with a central mixing stage called **ROMix**. ROMix builds and accesses a large memory region containing many intermediate blocks. Subsequent computation depends on the previously generated data, preventing an adversary from arbitrarily discarding this memory while keeping the computational cost unchanged.

In a typical implementation, a single ROMix pass requires an intermediate state buffer, denoted `V`, consisting of **N** blocks of **128 × r bytes** each. This forms the basis of the memory cost estimation formula.

```mermaid
flowchart TD
    A[Password and salt] --> B[Initial PBKDF2]
    B --> C[Split into p processing blocks]
    C --> D[ROMix with N memory blocks, each 128r bytes]
    D --> E[Concatenate results]
    E --> F[Final PBKDF2 to derive bytes]
    F --> G[Store salt, N/r/p, and output for verification]
    H[Stolen record] -. Adversary must recompute per parameters .-> D
```

**Memory-hard** does not mean scrypt is unbreakable. Attackers can deploy powerful hardware or apply time–memory trade-offs under certain computation strategies. The design goal is to **increase the real-world cost per candidate**, particularly when testing many candidates in parallel.

## 2. The Memory Cost Formula: 128 × N × r Bytes

The large memory buffer in a single ROMix operation has an approximate size of:

\[
M_{\text{ROMix}} \approx 128 \times N \times r\;\text{bytes}
\]

Where:

- **`N`** is the CPU/memory cost parameter, which must be a power of 2 greater than 1 in standard scrypt APIs.
- **`r`** is the block size parameter, a positive integer.
- **`p`** is the parallelization parameter, a positive integer. It determines the number of ROMix branches and total work; **it does not appear in the size of a single `V` buffer** in the formula above.

Each intermediate block is `128r` bytes long. With `N` blocks, the core data buffer is `128Nr` bytes. This is an **estimate of the core memory component**, not the total process RSS, nor a guarantee that every library allocates that exact amount of RAM.

### Getting Unit Conversions Right

One **KiB = 1,024 bytes**, one **MiB = 1,048,576 bytes**, and one **GiB = 1,073,741,824 bytes**. Do not mix binary MiB with decimal MB when budgeting container memory.

| N | r | Core Memory `128Nr` | Approximate Conversion |
| ---: | ---: | ---: | ---: |
| 8,192 (`2^13`) | 8 | 8,388,608 bytes | 8 MiB |
| 16,384 (`2^14`) | 8 | 16,777,216 bytes | 16 MiB |
| 32,768 (`2^15`) | 8 | 33,554,432 bytes | 32 MiB |
| 65,536 (`2^16`) | 8 | 67,108,864 bytes | 64 MiB |
| 32,768 (`2^15`) | 16 | 67,108,864 bytes | 64 MiB |
| 131,072 (`2^17`) | 8 | 134,217,728 bytes | 128 MiB |

These figures represent only the **theoretical memory of the ROMix region**; production configuration choices must be based on current security requirements, hardware, and benchmark measurements. In practice, real application memory also includes input/output buffers, cryptographic library allocations, thread stacks, runtime overhead, and memory reserved for API handling and database operations.

### Step-by-Step Calculation Example

With `N = 2^15 = 32768` and `r = 8`:

\[
128 \times 32768 \times 8
= 33\,554\,432\ \text{bytes}
= 32\ \text{MiB}
\]

Doubling `N` to `2^16` increases core memory to **64 MiB**. Keeping `N=2^15` while increasing `r` from 8 to 16 also increases core memory to **64 MiB**. However, the two configurations do not automatically share identical computational cost and security characteristics: you must evaluate all `N/r/p` parameters together and run real benchmarks.

## 3. Distinct Roles of N, r, and p

Do not treat all three parameters as three ways of expressing the exact same “cost.”

| Parameter | Primary Mechanism | When Increased | Common Misconception |
| --- | --- | --- | --- |
| **N** | Number of states stored in the ROMix region and associated work | Typically scales both core memory and computation roughly proportionally under the same conditions | `N=32768` does **not** mean 32,768 PBKDF2 iterations |
| **r** | ROMix block size | Increases memory and computation per step | Not merely a “RAM multiplier” with zero impact on latency |
| **p** | Number of independent ROMix branches | Increases total work; affects parallel execution behavior | Does not always mean RAM for **a single call** equals `p × 128Nr` |

### N and r: Directly Increasing Memory Cost

Holding other factors steady, increasing `N` or `r` enlarges the `V` region. Latency generally rises, though not always in an exact linear ratio in real measurements because CPU caches, RAM bandwidth, library optimizations, and hardware characteristics create differences.

`N` must satisfy the API's validity constraints; for instance, values such as `2^14`, `2^15`, and `2^16`. Do not pass `N=30000` expecting the library to round it automatically. Valid `N/r/p` combinations and integer bounds also depend on the implementation.

### p: Work Increases, Memory Depends on Implementation

scrypt processes `p` ROMix branches. If a library executes branches **sequentially** and reuses the memory buffer, peak core memory may stay around `128Nr`, while latency scales with `p`. If the library runs multiple branches **concurrently** with separate buffers, peak memory for that single call can approach `p × 128Nr`, plus overhead.

Consequently, **never infer peak RAM from `p` alone without understanding and measuring your library's implementation**. In any case, `p` is no substitute for controlling **concurrent login requests** at the application layer.

### Work Estimates Are Not Benchmark Results

Within a given implementation, scrypt's work can be roughly reasoned about via the product `N × r × p`, but actual execution time depends on RAM bandwidth, caches, CPU architecture, parallelization strategy, container quotas, and many other variables. Never treat this product as an exact duration in seconds or as proof that a configuration is unconditionally secure.

## 4. `maxmem` Is a Resource Limit, Not a Parameter That Strengthens scrypt

Some APIs, such as Python's `hashlib.scrypt` or Node.js's `crypto.scrypt`, accept a memory cap parameter typically named `maxmem`. This is an **allocation ceiling enforced by the library**, distinct from `N/r/p`, which define the algorithm's workload.

For example:

- `N=2^15, r=8, p=1` specifies a core ROMix region of roughly **32 MiB**.
- `maxmem=128 MiB` permits the library to allocate up to that limit if the parameters and overhead fit. It **does not force scrypt to consume 128 MiB**.
- `maxmem=16 MiB` may cause the same configuration to be **rejected by the library** for exceeding the ceiling; do not assume the library will “run in low-memory mode and still yield the same output.”

Exact validation bounds and error messages depend on the library, version, and cryptographic backend. Notably, setting `maxmem` to exactly `128Nr` may **still be insufficient** due to algorithmic overhead. Budget appropriately, measure peak memory, and handle allocation or resource-limit errors explicitly.

**Never use `maxmem` to silently downgrade security costs under high load.** If a hash call exceeds the limit, treat it as a configuration or resource failure and adjust parameters through a controlled deployment process.

## 5. Memory Cost Under Concurrent Load

Requiring 32 MiB per calculation does not mean a service can handle unlimited concurrent logins. Suppose **50 scrypt calls execute concurrently**, each with `N=2^15, r=8`, and the library holds one ROMix buffer per call:

\[
50 \times 32\ \text{MiB}
= 1600\ \text{MiB}
\approx 1.56\ \text{GiB}
\]

This covers only **scrypt's core memory**, excluding web worker processes, caches, native libraries, runtime overhead, database connections, logging, TLS, and other services in the container.

### Calculating a Safer Budget

Suppose a container is provisioned with 2 GiB of RAM, and operations allocates at most **512 MiB** for active scrypt calls after subtracting runtime memory and headroom. With each call requiring roughly 32 MiB for ROMix:

```text
Dedicated KDF memory budget:        512 MiB
Core memory per scrypt call:         32 MiB
Theoretical upper bound:            512 / 32 = 16 calls
Practical operational limit:        must be lower or verified by measurement
```

The number **16** is not a ready-made configuration recommendation: it omits overhead and CPU saturation. If `p` runs internally in parallel or multiple workers share the same cgroup, peak RSS can differ significantly. Final limits must be grounded in load testing measurements.

### Separating Three Levels of Concurrency

```mermaid
flowchart TD
    A[Login traffic hits API] --> B[Rate limiting and input validation]
    B --> C[Bounded queue]
    C --> D[KDF worker pool with concurrency cap]
    D --> E[scrypt using record N, r, p]
    E --> F{Verified match?}
    F -->|Yes| G[MFA and session creation]
    F -->|No| H[Generic authentication failure]
    I[Container CPU and RAM limits] -. Load control .-> D
    J[Metrics: RSS, CPU, p95, p99, OOM] -. Observability .-> D
```

Do not confuse:

1. **scrypt `p`:** the number of branches within **a single derivation**.
2. **Concurrent KDF calls:** multiple users logging in or changing passwords simultaneously.
3. **Open HTTP requests:** may exceed active KDF calls because requests wait in a queue.

With an unbounded queue, wait times and resource-holding connections can grow without limit even when active KDF calls are capped. Coordinate **concurrency limits**, queue size, timeouts, and rate limiting to prevent the login endpoint from becoming a RAM/CPU exhaustion vector.

## 6. Python Example: Creating and Verifying Password Verifiers with scrypt

Python provides `hashlib.scrypt`, which accepts a password as **bytes**, salt, `n`, `r`, `p`, output length, and `maxmem`. The example below demonstrates a minimal workflow with **per-record salts**, **parameter metadata**, **an allowed profile check**, and comparison via `hmac.compare_digest`.

This code is for learning and testing: it uses a low-level KDF interface, so production applications should consider a maintained password-hashing library with standard storage formats and `verify` functions. If using `hashlib.scrypt` directly, serialization, validation, versioning, and error handling are entirely the application's responsibility.

```python
from dataclasses import dataclass
import hashlib
import hmac
import secrets

# Example profiles accepted by the app when verifying legacy/current hashes.
SUPPORTED = {
    (2**14, 8, 1),
    (2**15, 8, 1),
}
CURRENT = (2**15, 8, 1)
MAXMEM_BYTES = 128 * 1024 * 1024  # Library allocation ceiling
SALT_BYTES = 16
KEY_BYTES = 32
MAX_PASSWORD_BYTES = 1024


@dataclass(frozen=True)
class ScryptRecord:
    n: int
    r: int
    p: int
    salt: bytes
    derived_key: bytes


def password_bytes(password: str) -> bytes:
    # Example encodes exact UTF-8 input; do not trim or truncate silently.
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password exceeds configured byte limit")
    return raw


def derive(raw: bytes, salt: bytes, params: tuple[int, int, int]) -> bytes:
    n, r, p = params
    return hashlib.scrypt(
        raw,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=KEY_BYTES,
        maxmem=MAXMEM_BYTES,
    )


def create_verifier(password: str) -> ScryptRecord:
    raw = password_bytes(password)
    salt = secrets.token_bytes(SALT_BYTES)
    digest = derive(raw, salt, CURRENT)
    n, r, p = CURRENT
    return ScryptRecord(n, r, p, salt, digest)


def verify_and_maybe_upgrade(
    candidate: str, record: ScryptRecord
) -> tuple[bool, ScryptRecord | None]:
    params = (record.n, record.r, record.p)

    # Guard against corrupt/tampered data: never run scrypt with
    # arbitrary parameters taken directly from an unvalidated record.
    if params not in SUPPORTED:
        return False, None
    if len(record.salt) != SALT_BYTES:
        return False, None
    if len(record.derived_key) != KEY_BYTES:
        return False, None

    raw = password_bytes(candidate)
    actual = derive(raw, record.salt, params)
    if not hmac.compare_digest(actual, record.derived_key):
        return False, None

    if params != CURRENT:
        # Generate replacement verifier only after verification succeeds.
        return True, create_verifier(candidate)
    return True, None


if __name__ == "__main__":
    saved = create_verifier("Example passphrase with accents ví dụ")
    valid, replacement = verify_and_maybe_upgrade(
        "Example passphrase with accents ví dụ", saved
    )
    assert valid
    assert replacement is None  # Already using CURRENT
    assert not verify_and_maybe_upgrade("wrong password", saved)[0]
```

**Design rationale:**

- `secrets.token_bytes(16)` generates a fresh random salt for **every verifier created**, ensuring two accounts with the same password do not share the same resulting record.
- `SUPPORTED` restricts profiles to **approved configurations** during verification. A hash record from the database must never be allowed to dictate `N=2^30` and force the server to allocate massive RAM.
- `MAXMEM_BYTES` is a library allocation guardrail; it does not alter the meaning of `n/r/p`.
- `hmac.compare_digest` avoids comparing byte strings with standard equality operators; this is only one verification building block and does not replace rate limiting or other login protections.
- Input is consistently UTF-8 encoded and rejected if over the byte limit rather than silently truncated. If the application chooses NFC or another Unicode normalization, it must apply the **same policy version** at both registration and login.
- `ScryptRecord` is an in-memory structure only. When persisting to a database, bytes must be encoded cleanly (such as Base64) and stored alongside **algorithm/version, n/r/p, salt, and derived key**, backed by safe parsing and validation.

In this example, library errors such as out-of-memory conditions, unsupported backend parameters, or system failures **must not be treated as “wrong password” and silently ignored**. During integration, log operational errors safely without logging passwords or derived keys, and return an appropriate response. For legacy records, perform a conditional update against the previous record only after valid verification so a concurrent password change is never overwritten.

## 7. Benchmarking `N/r/p` with Synthetic Data

Actual latency and memory depend on CPU, RAM bandwidth, Python/OpenSSL version, worker count, quotas, and contention from concurrent calls. **Never choose production parameters from a single run on a laptop.**

Practical benchmarking procedure:

1. Select a **production-equivalent** test environment: CPU, quotas, memory limits, OS, runtime, and library versions.
2. Use synthetic passwords and salts; **never** use real passwords from logs, databases, or backups.
3. Run warm-ups and separate sample sets for hash creation, valid verification, and invalid verification; record environment details, sample counts, and parameter order.
4. Vary `N` or `r` in a controlled manner and re-measure; test `p` separately to observe how the library schedules work and memory.
5. Measure **peak RSS / container memory and CPU** using OS or container-level tools, because native OpenSSL memory may not be fully tracked by pure-Python memory profilers.
6. Run load tests with bounded KDF concurrency; measure queue wait times, throughput, API-wide p50/p95/p99, timeouts, OOMs, and recovery after traffic bursts end.
7. Pick a configuration that satisfies agreed **security targets and system budgets**, then re-measure during a canary rollout on partial traffic.

### Measuring Timing in Python

The snippet below measures only **scrypt execution time** per configuration; it does not measure peak memory or perform load testing. `p50`/`p95` are computed via nearest-rank; with small sample sizes, `p99` is essentially the maximum sample and is not reliable for predicting production tail latency.

```python
import hashlib
import math
import secrets
import statistics
import time


def percentile(values: list[float], percent: int) -> float:
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * percent / 100) - 1)]


def benchmark_scrypt(
    n: int, r: int, p: int, samples: int = 30
) -> dict[str, float | int]:
    password = secrets.token_bytes(24)
    salt = secrets.token_bytes(16)

    def run_once() -> None:
        hashlib.scrypt(
            password, salt=salt, n=n, r=r, p=p,
            dklen=32, maxmem=128 * 1024 * 1024
        )

    for _ in range(3):
        run_once()  # Warm-up, excluded from samples

    measured = []
    for _ in range(samples):
        start = time.perf_counter()
        run_once()
        measured.append((time.perf_counter() - start) * 1000)

    return {
        "n": n,
        "r": r,
        "p": p,
        "romix_mib": round(128 * n * r / (1024 * 1024), 2),
        "mean_ms": round(statistics.mean(measured), 2),
        "p50_ms": round(percentile(measured, 50), 2),
        "p95_ms": round(percentile(measured, 95), 2),
        "samples": samples,
    }


if __name__ == "__main__":
    for n, r, p in [
        (2**14, 8, 1),
        (2**15, 8, 1),
        (2**16, 8, 1),
    ]:
        print(benchmark_scrypt(n, r, p))
```

**Interpreting results accurately:** the `romix_mib` field is a **formula estimate**, not measured RAM. The timing fields reflect the current environment and measurement method. If `hashlib.scrypt` reports an unsupported configuration or exceeds `maxmem`, record that as a test finding rather than silently lowering `N` and continuing as if it were the same profile.

### Hypothetical Result Example

| Configuration | Estimated ROMix Memory | Single-Call Latency (Hypothetical) | Next Question to Investigate |
| --- | ---: | ---: | --- |
| `N=2^14,r=8,p=1` | 16 MiB | 45 ms | Does the RAM budget allow raising the cost further? |
| `N=2^15,r=8,p=1` | 32 MiB | 100 ms | Under 20–40 concurrent calls, how do p95/p99 behave? |
| `N=2^16,r=8,p=1` | 64 MiB | 210 ms | Is there risk of OOM, timeouts, or excessive queue wait? |

**The latencies in this table are hypothetical examples, not real measurements or minimum recommendations.** They only illustrate the cost growth trend as `N` increases. On different hardware, absolute values can vary dramatically. Always consult current security guidance and organizational requirements rather than adopting table numbers as default settings.

## 8. Selecting Memory Cost Based on Threat Model and System Capacity

An auditable decision-making approach:

**Step 1 — Identify the adversary and exposed data.** If the database or a backup is stolen, the adversary obtains the hashes, salts, and parameters and can test candidates offline. Online defenses like CAPTCHA or account lockouts do not directly reduce the adversary's work in this scenario.

**Step 2 — Set a budget per verification.** Define end-to-end API p95/p99 targets, the portion of latency allocated to the KDF, acceptable RAM/CPU consumption, and peak latency caps.

**Step 3 — Select candidate configurations to test.** Start from platform capabilities and current guidance, testing incremental increases in `N` or `r`. Do not choose values exceeding hardware capacity merely under the assumption that “more RAM is always better.”

**Step 4 — Measure concurrent load.** Apply KDF worker caps, bounded queues, and rate limiting; measure peak RSS, CPU, throughput, and timeouts. Account for new hash generation when users change passwords or trigger rehashing.

**Step 5 — Review algorithm selection.** scrypt is a solid memory-hard option, though **Argon2id is generally preferred for new systems** when supported by the ecosystem. bcrypt commonly has a 72-byte input limit and primarily scales CPU cost; PBKDF2 is common in environments with specific compliance/compatibility mandates, though it lacks scrypt's memory-hard structure.

**Step 6 — Roll out and upgrade under control.** Record algorithm/cost versions in each record, rehash after successful verification, and monitor the legacy record ratio. Re-evaluate when infrastructure, load, or security recommendations evolve.

## 9. Common Mistakes with Memory Cost

| Mistake | Problem | Fix |
| --- | --- | --- |
| “scrypt uses 32 MB of RAM” | Memory cost depends on `N/r`; MB vs. MiB units and overhead also differ | Compute `128Nr`, specify bytes/MiB explicitly, and measure RSS |
| “`p=4` definitely multiplies RAM by 4” | Branches may execute sequentially or concurrently depending on implementation | Benchmark actual peak memory rather than extrapolating mechanically from `p` |
| “`maxmem=128MB` means hash strength is 128MB” | `maxmem` is an allocation cap, not a KDF cost parameter | Configure `N/r/p` properly and use `maxmem` as a safety guardrail |
| “Bump `N` slightly from 32768 to 33000” | APIs typically require `N` to be a power of 2 | Choose valid values and test error handling before rollout |
| Running 64 MiB scrypt across hundreds of concurrent requests | High risk of exhausting RAM, CPU, and queues | Limit KDF concurrency, bound queues, and measure peak RSS |
| Measuring only one run on a laptop | Does not reflect CPU quotas, load, memory, or production libraries | Benchmark and load-test on a representative environment |
| Believing the salt must be hidden | Salts are stored with hashes and are exposed in a DB breach | Use unique CSPRNG salts, a slow KDF, and unpredictable passwords |
| Storing passwords with salted SHA-256 to save RAM | Fast hashes enable massive-scale guessing | Use dedicated password hashing with tuned costs |
| Letting DB records dictate arbitrary `N` during verify | Corrupt or tampered hashes can trigger massive allocations | Enforce an allowlist of supported configs, input bounds, and `maxmem` |
| Silently lowering cost under server overload | Produces weak new records and inconsistent verification | Shed/throttle requests or adjust config through an approved change process |
| Changing `N/r/p` and claiming all old hashes are stronger | Old hashes retain their original parameters | Rehash after valid verification or enforce password resets |
| Confusing out-of-memory errors with “wrong password” | Masks infrastructure outages and causes widespread login failures | Separate operational failures from mismatches, monitor, and remediate |

## 10. Upgrading Parameters and Managing Legacy Hashes

When raising memory cost from `N=2^14,r=8,p=1` to `N=2^15,r=8,p=1`, stored records **do not update automatically**. Old hashes must still be verified with their original parameters; once verified valid, the application can generate a new record with the updated parameters and a fresh salt, then update the database.

```mermaid
flowchart TD
    A[Login with candidate password] --> B[Read scrypt metadata, salt, and digest]
    B --> C[Verify N/r/p are within allowed policy]
    C --> D[Run scrypt using legacy record parameters]
    A --> D
    D --> E{Secure match?}
    E -->|No| F[Reject authentication]
    E -->|Yes| G{Legacy parameters need upgrade?}
    G -->|No| H[Continue authentication and MFA]
    G -->|Yes| I[Create new hash with fresh salt and current parameters]
    I --> J[Conditional update to avoid overwriting password change]
    J --> H
```

Example conditional update query:

```sql
UPDATE users
SET password_hash = :new_verifier
WHERE id = :user_id
  AND password_hash = :previous_verifier;
```

Both `:new_verifier` and `:previous_verifier` must be passed via database library bind parameters. If zero rows are updated, a concurrent password change may have occurred; **do not overwrite the newer record**.

When migrating from **scrypt to Argon2id**, the verification layer must inspect the record's algorithm identifier, verify using scrypt with controlled legacy parameters, and create a new Argon2id hash once the password is confirmed valid. Never “upgrade” by hashing the legacy digest string directly without a proper verification design. Accounts that do not log in or use formats that can no longer be verified safely may require a password reset flow.

During a migration period, each valid login for a legacy account may incur **one scrypt verification plus one new hash generation**. Model the fraction of accounts requiring rehashing in load tests, manage resource budgets, and roll out changes in controlled batches.

Changing Unicode handling, peppers, or password policies simultaneously with a memory cost increase can cause compatibility issues. Version input-handling policies where needed and always verify along the path matching the stored record before transitioning to the new configuration.

## 11. Self-Assessment Scenarios

### Scenario A — Calculating Memory Accurately

A service uses `N=2^16`, `r=8`, and `p=1`. Operations claims “N is 65,536, so scrypt needs about 64 KB.”

**Question:** What is the approximate core memory for a single ROMix pass?

**Suggested Answer:** `128 × 65536 × 8 = 67,108,864 bytes = 64 MiB`. That is the core ROMix region alone, before library and process overhead.

### Scenario B — Does Increasing p Increase RAM?

A configuration of `N=2^15,r=8,p=1` is changed to `p=4`. A developer claims memory cost definitely increases from 32 MiB to 128 MiB across all libraries.

**Question:** Is there basis for that conclusion?

**Suggested Answer:** No. A single ROMix buffer remains roughly 32 MiB. The four branches may execute sequentially or concurrently depending on the implementation; when executed in parallel, peak RAM can rise. You must measure the specific library and environment while also accounting for increased total work.

### Scenario C — Insufficient `maxmem`

An application sets `N=2^15,r=8,p=1` but `maxmem=16 MiB`. `hashlib.scrypt` raises a memory limit error.

**Question:** Should you catch the error and silently retry with `N=2^14`?

**Suggested Answer:** No. Silently lowering cost creates weaker verifiers than expected and can break consistency. Treat this as a configuration/resource error, evaluate the RAM budget, raise the cap appropriately, or update the approved policy cleanly.

### Scenario D — Excessive Concurrency

A container allocates 768 MiB of RAM for KDF operations, yet the system permits 40 concurrent `N=2^15,r=8` scrypt calls. Ignoring overhead, core memory requires roughly `40 × 32 = 1280 MiB`.

**Question:** What must change?

**Suggested Answer:** Core memory demand already exceeds the budget. Cap concurrent executions, introduce a bounded queue, measure peak RSS/CPU, and adjust capacity or parameters through a proper tuning process. Do not simply add more workers.

### Scenario E — Strong Hash, Common Password

A backup contains scrypt hashes with random salts and properly benchmarked memory costs, yet many users chose very common passwords.

**Question:** Why can some accounts still be guessed?

**Suggested Answer:** scrypt increases the cost per guess, but common candidates can succeed at the very start of a wordlist. Combine scrypt with checks blocking easily guessed/breached passwords, support for password managers and random passphrases, MFA, backup protection, and login attack monitoring.

## 12. scrypt Memory Cost Implementation Checklist

1. **Define the objective:** protect password hashes against offline guessing while meeting login API latency, load, and availability targets.
2. **Specify the parameter set:** valid `N` (power of 2 per API), `r`, `p`, salt/digest lengths, algorithm version, and Unicode normalization.
3. **Calculate baseline memory:** `128Nr` bytes per ROMix region; convert to MiB and distinguish from real RSS and `p` execution behavior.
4. **Distinguish allocation ceilings:** `maxmem` is an API resource guard, not a work factor, and must never trigger silent parameter downgrades.
5. **Use unique salts:** generate a CSPRNG salt per record; store parameters and salt alongside the verifier, never plaintext passwords.
6. **Restrict parameters during verification:** validate version and enforce an allowlist / resource bounds before running the KDF on database metadata.
7. **Benchmark on representative infrastructure:** measure latency, p50/p95/p99 with sufficient samples and confidence, peak RSS / container RAM, CPU, and throughput.
8. **Run bounded load tests:** simulate valid/invalid logins, traffic bursts, and rehashing; configure KDF concurrency caps, queue sizes, and timeouts.
9. **Layer defenses:** TLS, online login throttling, MFA, session protection, backup access control/encryption, and anomaly monitoring.
10. **Upgrade progressively:** verify under legacy parameters, rehash valid passwords into the current profile, apply conditional updates, and handle dormant accounts.
11. **Review periodically:** re-assess algorithms, hardware, production load, weak passwords, and current security guidance; consider Argon2id where supported by the ecosystem.

**scrypt memory cost is both a tool to raise attack costs and a RAM commitment for the authentication service.** The `128 × N × r` formula helps estimate the ROMix buffer, but only benchmarking and peak memory measurement under load show whether a system can sustain that profile. A sound design pairs independent salts, valid parameters, allocation caps, concurrency controls, and a long-term hash upgrade plan.