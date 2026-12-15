# scrypt CPU Cost: Understanding, Estimating, and Tuning Computational Cost

## 1. Why Consider CPU Cost When Using scrypt?

Suppose an application stores passwords using `SHA256(salt || password)`. A random salt ensures that two accounts sharing a password generally get different hashes, yet SHA-256 still computes very fast. When a database copy leaks, an attacker can test many candidate passwords on their own hardware without ever sending requests to the login API.

**scrypt** is a password-based key derivation function (KDF) designed so that each trial consumes both **computational work** and **memory**. These two aspects are coupled: the computation performs numerous block-processing operations and accesses a large memory region; the number of trials that can run concurrently is constrained by CPU, RAM/VRAM capacity, and memory bandwidth.

The lesson **“scrypt CPU Cost”** belongs to the **scrypt** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. It focuses on:

1. What CPU cost actually means, and how it differs from wall-clock execution time and memory cost.
2. How the three parameters `N`, `r`, and `p` affect the total workload of **a single scrypt evaluation**.
3. How to measure, tune, and bound load for a password storage and verification service.
4. How to use salts, store parameters, upgrade hashes, protect login flows, and compare scrypt with Argon2id, bcrypt, and PBKDF2.

**Core point:** higher CPU cost makes testing each password more expensive, yet scrypt is specifically chosen because it **combines CPU cost with memory hardness**. Never choose `N`, `r`, and `p` based on a single isolated measurement or assume that more computation rounds are always unconditionally better.

## 2. Distinguishing CPU Cost, Memory Cost, and Processing Time

These terms sound similar but refer to distinct properties:

| Concept | What It Refers To | Practical Impact |
| --- | --- | --- |
| **CPU cost** | Amount of computational work required to derive a hash, tied to block operations and cryptographic primitives | Raises total compute resources spent per candidate |
| **Memory cost** | Working memory size and data access requirements during algorithm execution | Reduces the ability to run massive parallel guesses on hardware with finite RAM/VRAM |
| **Wall-clock latency** | Elapsed time measured from function invocation to result return | Depends on CPU, RAM, bandwidth, library, OS, and system load |
| **Throughput** | Number of hashes/verifications completed within a time window | Depends on parallelism, resource limits, and scheduling |

**CPU cost is not a fixed millisecond value.** The same scrypt parameter set can exhibit different latencies on two different machines, or on the same machine under concurrent login traffic. Conversely, increasing RAM does not always scale latency linearly across every hardware configuration.

An intuitive model:

```text
Single scrypt call:
  password + salt + (N, r, p)
           |
           v
  computational work + memory access
           |
           v
  derived key / verifier

Multiple concurrent guesses:
  total CPU demand + total RAM + memory bandwidth
           |
           v
  bound on guessing throughput / login capacity
```

In a database breach scenario, the attacker can read the **salt, parameters, and hash value**. They can re-run scrypt against each candidate. Therefore, the system must assume parameters are non-secret: resilience relies on unpredictable passwords and intentional algorithmic cost.

## 3. How Does scrypt Generate CPU Cost?

scrypt is standardized in **RFC 7914**. Conceptually, it uses PBKDF2-HMAC-SHA-256 to generate initial blocks, processes one or more blocks through **ROMix/BlockMix**, and then uses PBKDF2 to derive the final output. ROMix populates and accesses a data region in a data-dependent order; inside BlockMix, scrypt applies a transformation based on **Salsa20/8**.

You do not need to memorize every internal transformation to operate scrypt safely, but you must understand that **iterative block work and memory access are both core to scrypt**, rather than simply calling SHA-256 thousands of times.

```mermaid
flowchart TD
    A["Password + salt"] --> B["PBKDF2 initializes blocks"]
    B --> C["p ROMix tasks, each using N and r"]
    C --> D["BlockMix, populates and accesses memory region"]
    D --> E["Final PBKDF2"]
    E --> F["Derived key / password verifier"]
```

### 3.1. What the Algorithm Protects Against and What It Does Not

- **Resisting offline guessing:** an attacker can still test candidates, but each attempt incurs CPU and RAM cost.
- **Random salt:** ensures two records with the same password generally produce different hashes and reduces the utility of precomputed lookup tables.
- **No decryption:** scrypt outputs are not encrypted passwords that can be decrypted. If a user forgets their password, they must reset it after verifying recovery ownership.
- **Does not prevent phishing or session theft:** passwords entered into spoofed sites or stolen login tokens are not directly protected by scrypt's CPU cost.

## 4. The Three Parameters `N`, `r`, `p` and CPU Cost

scrypt uses three primary parameters:

| Parameter | Meaning | Key Impact |
| --- | --- | --- |
| **`N`** — CPU/memory cost parameter | Number of work steps in the ROMix structure; must be a power of 2 greater than 1 in standard scrypt | Increasing `N` generally raises **both CPU and RAM** per ROMix pass |
| **`r`** — block size | Block size factor for data processing | Increasing `r` generally raises **both work per step and RAM usage** |
| **`p`** — parallelization parameter | Number of independent ROMix tasks in one derivation | Increases total CPU work; tasks may run sequentially or in parallel depending on library/hardware |

In scrypt's approximate cost model:

```text
CPU work of one scrypt call   ∝  N × r × p
Main working memory of one ROMix ≈ 128 × N × r bytes
```

This is an **approximate relationship for reasoning about trends**, not a definition of exact execution time. The common memory formula omits extra buffers, management overhead, and implementation differences. If `p` ROMix tasks run **sequentially**, the large working buffer can be reused; if multiple tasks run **concurrently**, peak memory demand can grow with the number of tasks actually running in parallel.

### 4.1. Increasing `N`

Holding `r` and `p` constant, increasing `N` from `2^14` to `2^15` roughly **doubles** both the computational work and the main ROMix memory region under the model above. That is why many references describe `N` as the *CPU/memory cost* parameter: increasing it does not merely consume more CPU.

Illustrative example with `r=8`:

| `N` | `r` | `p` | Estimated Main ROMix Memory | Relative CPU Work Comparison |
| --- | --- | --- | --- | --- |
| `2^14` | 8 | 1 | Approx. 16 MiB | 1× baseline |
| `2^15` | 8 | 1 | Approx. 32 MiB | Approx. 2× |
| `2^16` | 8 | 1 | Approx. 64 MiB | Approx. 4× |

**This is a mathematical illustration table, not a production parameter recommendation.** scrypt also allocates additional buffers, and feasible profiles depend on the library, memory limits, hardware, and applicable security standards.

### 4.2. Increasing `r`

Holding `N` and `p` constant, increasing `r` from 8 to 16 roughly doubles the block size and primary memory region; relative CPU work also rises. `r` is not an absolute “double hash strength” switch: changing it can also alter memory access patterns and library vectorization or optimization behavior.

### 4.3. Increasing `p`

Holding `N` and `r` constant, increasing `p` from 1 to 2 roughly doubles the number of independent ROMix tasks and total computational work. However, if an implementation processes two tasks concurrently on two cores, **single-call latency may increase by less than double**, at the cost of higher peak CPU and RAM demand. A sequential implementation may keep memory nearly flat while taking noticeably longer.

**scrypt's `p` is not equivalent to Argon2id's `p`.** Argon2id uses `p` to specify parallel lanes within a single hash whose total RAM budget is configured by `m`. In scrypt, `p` is the count of independent ROMix tasks, with total cost and RAM allocation depending on how those tasks are executed.

### 4.4. Evaluating Simultaneous Parameter Changes

Suppose configuration A is `N=2^15, r=8, p=1` and B is `N=2^14, r=8, p=2`. Under the approximate CPU formula, both have **roughly comparable total work**, yet the memory required per ROMix task in A is twice that of B. Therefore, **similar CPU cost does not imply equivalent memory hardness or attack cost**.

This is crucial when tuning: never tune simply by keeping the product `N × r × p` constant and claiming all configurations with the same product offer identical security.

## 5. CPU Cost from the Attacker's and Server's Perspectives

### 5.1. Attackers Can Parallelize Many Candidates

A database dump containing salts and hashes does not confine an attacker to a single CPU. They can test multiple candidate passwords concurrently, or attack multiple accounts; each attempt must compute scrypt using the target hash's salt and parameters.

```mermaid
flowchart TD
    A["Attacker has dump with salt, parameters, and hash"] --> B["Candidate password list"]
    B --> C["Test candidate 1 with scrypt"]
    B --> D["Test candidate 2 with scrypt"]
    B --> E["Test candidate N with scrypt"]
    C --> F["Contention on CPU + RAM + memory bandwidth"]
    D --> F
    E --> F
    F --> G["Compare against target hash"]
```

Guessing throughput depends on available RAM/VRAM, memory bandwidth, CPU/GPU/ASIC hardware, libraries, and implementation strategy. Memory hardness makes scaling password guessing far costlier than fast hashing, **not completely immune to parallel attacks**.

For common passwords such as `123456`, an attacker can succeed after only a handful of candidates even when each guess is slower. Strong password length policies, breached/common password blocking, unique passwords, and password managers remain essential.

### 5.2. The Server Also Pays the CPU Cost

Both valid and invalid login attempts typically require one password hash verification. If the profile consumes high CPU/RAM, bots can flood requests to fill queues, saturate CPU, or exhaust memory.

When increasing scrypt's CPU cost, you must simultaneously manage:

- The number of concurrent hash/verify operations allowed per instance.
- Actual CPU and RAM quotas, queue bounds/timeouts, application workers, and autoscaling.
- Rate limiting, login attack detection, MFA, and generic error messages.
- Password input size limits to prevent oversized payloads from entering the verification path.
- Other services sharing CPU/RAM on the same node.

Never lower `N` or fall back to SHA-256 during server overload to create a “fast login path”: that introduces two inconsistent security policies and can be abused. Instead, **shed load or scale capacity**, returning controlled service-unavailable errors under true overload.

### 5.3. Concurrency Bound Calculation Example

Suppose a scrypt profile needs roughly 64 MiB of main memory per verification, and an instance reserves at most 2 GiB for hashing tasks:

```text
2 GiB / 64 MiB = 32 concurrent verifications (theoretical capacity limit)
```

**32 is not a safe operational limit.** You must subtract auxiliary memory, overhead, account for `p` and library behavior, and measure CPU, RAM bandwidth, p95/p99 latency, and impact on other endpoints. The safe concurrency limit may be substantially lower.

## 6. Hands-On with Python `hashlib.scrypt`

Python's `hashlib.scrypt()` API lets you specify `n`, `r`, `p`, and salt. The example below demonstrates **creating and verifying hashes**, and verifies that two creations with the same password and different salts yield different outputs.

```python
import hashlib
import hmac
import secrets

# FOR LEARNING ONLY. Production parameters must be selected based on
# current security guidance and target infrastructure benchmarks.
N = 1 << 15
R = 8
P = 1
DKLEN = 32
MAXMEM = 128 * 1024 * 1024  # Library allocation ceiling


def derive(password: str, salt: bytes, *, n: int, r: int, p: int) -> bytes:
    # Encoding/Unicode normalization must match between creation and verification.
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=DKLEN,
        maxmem=MAXMEM,
    )


def create_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(16)  # CSPRNG, unique per creation
    derived = derive(password, salt, n=N, r=R, p=P)
    return {
        "algorithm": "scrypt",
        "n": N,
        "r": R,
        "p": P,
        "salt_hex": salt.hex(),
        "hash_hex": derived.hex(),
    }


def verify_record(password: str, record: dict[str, object]) -> bool:
    # Demonstrates reading a record from controlled storage.
    # Production apps must parse/validate metadata and enforce CPU/RAM caps
    # before running KDF; never trust parameters supplied directly in requests.
    if record["algorithm"] != "scrypt":
        return False

    n = int(record["n"])
    r = int(record["r"])
    p = int(record["p"])
    if n not in (1 << 14, 1 << 15) or r != 8 or p != 1:
        # Allowed legacy configurations must follow an explicit policy.
        return False

    salt = bytes.fromhex(str(record["salt_hex"]))
    expected = bytes.fromhex(str(record["hash_hex"]))
    candidate = derive(password, salt, n=n, r=r, p=p)
    return hmac.compare_digest(candidate, expected)
```

Example usage:

```python
first = create_record("Passphrase-Demo-Do-Kho-Doan")
second = create_record("Passphrase-Demo-Do-Kho-Doan")

assert first["salt_hex"] != second["salt_hex"]
assert first["hash_hex"] != second["hash_hex"]
assert verify_record("Passphrase-Demo-Do-Kho-Doan", first)
assert not verify_record("mat-khau-khac", first)
```

**Important points before using in a real system:**

1. `MAXMEM` is an **allocation limit on the library call**, not a cryptographic parameter stored alongside the hash. If set too low for `N,r,p` and overhead, the library may raise an error instead of deriving an output.
2. The `record` schema illustrates data organization for learning; production should use a password-hashing library with vetted formats/metadata, input checks, and explicit bounds.
3. Verification functions must fail safely on corrupted data or invalid metadata (types, hex encoding, lengths, `N` not a power of 2, out-of-bounds cost). The snippet above shows an **allowlist of permitted legacy configurations**, not full production error handling.
4. The 16-byte salt is **non-secret** random data stored with the hash. A pepper is an additional secret key managed outside the database if used; do not confuse the two concepts.
5. Never silently `strip()`, `lower()`, or truncate passwords at login. If Unicode normalization is used, apply the exact same rule at both creation and verification, including for legacy hashes.
6. `hmac.compare_digest()` compares the derived value against the stored value; it does **not replace** scrypt with HMAC or SHA-256.

## 7. Benchmarking CPU Cost Without Misleading Results

To choose parameters for a real application, measure two distinct layers:

- **Latency of a single derivation/verification** on a single instance.
- **Capacity to handle many concurrent verifications** during peak hours or automated API bursts.

### 7.1. Single-Profile Latency Measurement Example

Measure using `time.perf_counter()` with a synthetic demo password and fresh salt; never log real passwords:

```python
import hashlib
import secrets
from statistics import median
from time import perf_counter


def benchmark_scrypt(n: int, r: int, p: int, repeats: int = 5) -> float:
    salt = secrets.token_bytes(16)
    elapsed = []

    for _ in range(repeats):
        start = time.perf_counter()
        hashlib.scrypt(
            b"benchmark-only-password",
            salt=salt,
            n=n,
            r=r,
            p=p,
            dklen=32,
            maxmem=256 * 1024 * 1024,
        )
        elapsed.append((perf_counter() - start) * 1000)

    return median(elapsed)


for n, r, p in ((1 << 14, 8, 1), (1 << 15, 8, 1), (1 << 15, 8, 2)):
    print((n, r, p), benchmark_scrypt(n, r, p), "ms (median)")
```

The configurations in this snippet only show **how to measure**, not recommended minimums. Libraries or OpenSSL versions may impose internal memory limits; if resource errors occur, identify the real limit and RAM usage rather than silently lowering parameters on production data.

### 7.2. Interpreting Results

Suppose measurements on a host show that increasing `N` raises latency. That matches increasing CPU cost, yet it **does not directly reveal an attacker's guessing rate**, because their hardware and parallelism differ from your server.

With `p=2`, one library may run ROMix tasks sequentially and increase latency; another may exploit parallelism to shorten wait time. Even when latency does not double, **total algorithmic work still increases** with `p`.

Monitor at least p50/p95/p99 latency, CPU utilization, peak RAM, verifications/sec, and queue wait times under concurrent requests. Relying solely on one test on a developer laptop often produces configurations that collapse under real traffic.

### 7.3. Production Tuning Workflow

1. Choose a maintained library and starting profile from **current security guidance**; treat parameter tables in this lesson as illustrations, not fixed baselines.
2. Benchmark `N,r,p` on production-like hardware, accounting for shared CPUs, container memory limits, and runtime/crypto-provider constraints.
3. Estimate RAM via `128 × N × r` plus overhead; cap concurrent KDF tasks to protect resources.
4. Load-test both successful and failed logins; integrate rate limiting, monitoring, account-enumeration protections, and MFA.
5. Store algorithm, parameters, and salt with the hash, track versions, and upgrade hashes after successful verification.
6. Re-evaluate upon user growth, infrastructure changes, security incidents, or updated security guidance.

There is no universally optimal target like “100 ms,” “500 ms,” or “1 second”: the decision depends on load, deployment architecture, risk level, and resource capacity.

## 8. Upgrading scrypt Hashes When CPU Cost Increases

If a system uses `N=2^14` and a new policy mandates a higher cost, the application **cannot** simply change the metadata from `N=2^14` to `N=2^15` while keeping the old digest. KDF output depends on `N`, `r`, `p`, salt, and password.

Proper upgrade flow:

```mermaid
flowchart TD
    A["User submits password"] --> B["Read legacy hash and N/r/p/salt"]
    B --> C["Verify using legacy hash parameters"]
    C --> D{"Password correct?"}
    D -->|No| E["Reject, apply rate limiting"]
    D -->|Yes| F{"Hash needs upgrade?"}
    F -->|Yes| G["Create new hash from verified password"]
    G --> H["Fresh salt + current N/r/p"]
    H --> I["Conditional update to avoid concurrent overwrite"]
    F -->|No| J["Keep existing hash"]
    I --> K["Proceed to MFA and session issuance per policy"]
    J --> K
```

Key considerations:

- **Verify with stored parameters:** if a hash was created with legacy parameters, verify with that exact `N,r,p` and encoding rule first.
- **Rehash only when the real password is known:** the password just submitted and verified correct, or a new password from a valid reset flow. You cannot “upgrade a scrypt hash” from the old digest alone without the original password.
- **Generate a fresh salt on rehash:** the salt is specific to each password hash creation and must be independent and random.
- **Atomic/conditional update:** avoid overwriting a hash updated by a concurrent password-change request.
- **Plan for dormant accounts:** to fully retire weak profiles, you may need to require password resets using a random, time-limited, single-use token delivered through a verified channel.

If there is evidence passwords were exposed, simply rehashing with a higher `N` **will not make attackers forget passwords they already know**. Incident response must include password resets/changes, session protection, and advising users against password reuse.

## 9. Comparing scrypt CPU Cost with Other Algorithms

| Algorithm | Cost Tuning Mechanism | Properties to Note |
| --- | --- | --- |
| **scrypt** | `N`, `r`, `p` | CPU work and memory cost are tightly coupled, making candidate scaling costly in RAM/bandwidth |
| **Argon2id** | `m` (total RAM), `t` (passes), `p` (lanes) | Memory-hard algorithm generally preferred for new designs; `p` semantics differ from scrypt |
| **bcrypt** | `cost`, with work scaling roughly as `2^cost` | Not memory-hard like scrypt/Argon2id; many implementations impose a 72-byte input limit |
| **PBKDF2-HMAC** | `iterations` count | Raises CPU work but lacks a scrypt-like memory-hard structure |
| **Plain SHA-256** | No dedicated work-factor parameter | Far too fast for storing human passwords, even with per-record salts |

You cannot compare the security of `scrypt N=32768`, `bcrypt cost=12`, and `Argon2id t=3` by comparing raw numbers alone. You must examine **memory parameters, parallelization characteristics, offline resistance, implementation details, and hardware costs**.

Designs must also distinguish **password hashing from general encryption**: passwords do not need to be decrypted to be verified. If an external secret pepper is used outside the database, it is only a supplementary layer requiring key management and rotation planning; it never replaces per-record salts or a proper work factor.

## 10. Case Study and Self-Check Exercises

A system has 50,000 accounts storing scrypt with `N=2^14, r=8, p=1` and a 16-byte random salt per account. After a database leak, the development team proposes: “Increase `p` from 1 to 4 for 4× CPU cost; keep `N` and `r` unchanged so RAM doesn't increase; no benchmark needed.”

**Analyze:**

1. How does increasing `p` affect total work, and under what conditions **can** peak RAM increase due to concurrency?
2. Compared to increasing `N`, does increasing `p` produce the same memory-hardness effect per ROMix task?
3. Why can't an attacker's guesses/sec be inferred directly from single-hash latency on your server?
4. If the application permits hundreds of concurrent login requests, which operational metrics must be measured?
5. Can all legacy digests be updated simply by changing `p=1` to `p=4` in the database? Why or why not?

**Hint:** Increasing `p` raises total work without making each ROMix task's `N × r` larger. If tasks run concurrently, peak RAM can rise; if sequentially, latency can grow more substantially. Legacy hashes must be verified with stored parameters before generating new hashes from the verified password.

### Self-Check Questions

- How do scrypt's `N`, `r`, and `p` contribute together to CPU cost?
- Why is `128 × N × r` only an estimate of the main memory region rather than exact byte-for-byte RAM usage?
- Why does increasing `N` differ from increasing `p` when evaluating memory hardness?
- Why is a long, random salt insufficient to make SHA-256 a suitable password-hashing algorithm?
- Does API-level rate limiting slow down scrypt cracking tools running against a stolen database dump?
- When scrypt parameters change, how must the system handle legacy hashes and dormant accounts?
- When might `hashlib.scrypt()` fail with a memory-limit error, and why should parameters never be silently lowered?

**Key Takeaways:** scrypt's CPU cost depends strongly on `N × r × p`, yet **memory hardness also depends on memory per ROMix task, parallel execution behavior, and memory bandwidth**. Per-record salts prevent cross-record reuse of precomputed results; scrypt parameters make each individual guess resource-intensive. Benchmark both single evaluations and concurrent login load, store metadata to verify legacy hashes, upgrade after valid login, and protect the system with MFA, rate limiting, session management, and secure account recovery.

### References

- IETF, [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt specification, ROMix structure, and `N,r,p` parameters.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — guidance on scrypt, Argon2id, bcrypt/PBKDF2, salts, and work factors.
- Python, [`hashlib.scrypt()` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt) — implementation API, parameters, and resource limits.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — reference for comparing Argon2id's memory-hard design.