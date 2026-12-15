# What Is scrypt? A Memory-Hard Password KDF

## 1. Overview: What Is scrypt Used For?

**scrypt** is a password-based key derivation function (**password KDF**) designed to make bulk password guessing costly not only in computation time but also in **memory**. It is commonly used to generate password verification values in databases; it can also derive cryptographic keys from passphrases in systems with proper key design and key management.

The lesson **“What Is scrypt”** belongs to the **scrypt** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module focuses on storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; practicing salt usage, cost tuning, hash upgrades, and login protection. scrypt is a notable *memory-hard* password KDF option when designing or maintaining authentication systems.

After this lesson, you will be able to:

- Explain the **memory hardness** of scrypt and why plain SHA-256 is insufficient for storing passwords.
- Describe conceptually the PBKDF2, ROMix, and BlockMix stages in scrypt.
- Read and understand the `N`, `r`, `p`, salt, and derived key length parameters.
- Estimate working memory, evaluate latency, and assess concurrent verification capacity.
- Write examples to create and verify password hashes using `hashlib.scrypt`, store metadata, and restrict untrusted inputs.
- Compare scrypt with Argon2id, bcrypt, and PBKDF2, and determine how to upgrade hashes across the password lifecycle.

## 2. Why scrypt Was Created: Offline Password Guessing

Suppose an application stores `SHA256(password)`. If the hash table is leaked, an adversary can run SHA-256 across many candidates and compare against the stolen hashes without sending requests to the login endpoint. A fast hash function is an advantage when verifying file integrity, but it is a disadvantage when the input is a **guessable human password**.

Adding a per-record random salt ensures two accounts using the same password do not share the same hash and reduces the advantage of shared precomputed results. However, `SHA256(salt || password)` remains cheap per candidate. Therefore, password hashing requires a dedicated KDF with a **work factor**.

scrypt was designed by Colin Percival and is standardized in **RFC 7914**. The key idea is to force the derivation to maintain and access a significant amount of memory data. When an adversary wants to run many guesses concurrently on CPUs, GPUs, or specialized hardware, they must pay for memory capacity and bandwidth, or accept trading memory for additional computation.

```mermaid
flowchart TD
    A["Leaked hash and salt"] --> B["Adversary tries candidate password"]
    B --> C["scrypt with per-record N, r, p"]
    C --> D["Compute and access working memory region"]
    D --> E{"Result matches hash?"}
    E -- "No" --> B
    E -- "Yes" --> F["Candidate password found"]
```

**This does not mean GPUs cannot compute scrypt.** GPUs have their own memory, and adversaries can use multiple devices or time–memory trade-offs. The goal is to raise the **economic and resource cost** of guessing, not to provide an absolute guarantee that no one can guess a password. A common password can still be guessed on the very first attempt even when scrypt is well configured.

## 3. Conceptual Structure of the scrypt Algorithm

scrypt does not simply iterate SHA-256 a number of times. By standard design, scrypt uses components including **PBKDF2-HMAC-SHA-256**, **ROMix**, and **BlockMix** (with a **Salsa20/8** core in the standard configuration).

High-level flow:

```text
                 Password + salt
                       |
                       v
        PBKDF2-HMAC-SHA-256 (initial)
                       |
                       v
                 Data blocks B
                       |
             p ROMix processing branches
                 (using BlockMix)
                       |
                       v
                   New data B
                       |
                       v
         PBKDF2-HMAC-SHA-256 (final)
                       |
                       v
            Derived key / hash bytes
```

The diagram above is a conceptual illustration for learning, **not a complete specification for implementing scrypt yourself**. In standard scrypt, PBKDF2 is invoked with a round count fitting scrypt's structure; it is the ROMix/BlockMix operations that generate the substantial memory requirement. Therefore, do not conclude that scrypt is “just PBKDF2 with a huge number of iterations.”

### ROMix and Memory-Hard Properties

ROMix creates and uses a storage region of intermediate states. Later access steps depend on previously computed data, making discarding memory a non-free optimization. An adversary may attempt to recompute states instead of storing them, but doing so incurs extra computation — a form of **time–memory trade-off**.

**BlockMix** is the component that transforms data blocks within ROMix; using **Salsa20/8** here does not mean scrypt is encrypting the password with an encryption cipher. The output of scrypt is **one-way derived data**, with no operation to “decrypt the hash to recover the original password.”

Maintained libraries already handle the detailed structure, parameter validation, and byte formatting. Applications should use an established scrypt API instead of implementing ROMix, BlockMix, or cryptographic comparison from scratch.

## 4. scrypt Parameters: N, r, and p

scrypt has three key cost parameters:

| Parameter | Role | Key Points |
| --- | --- | --- |
| **N** | *CPU/memory cost parameter*; controls the workload and primary memory region of ROMix. | In standard scrypt, `N` is a power of 2 greater than 1. Increasing `N` generally increases both time and memory. |
| **r** | *Block size parameter*; affects block size, computation, and memory region. | Increasing `r` scales the main working memory nearly linearly when `N` is held constant. |
| **p** | *Parallelization parameter*; controls the amount of ROMix work by branch count. | Increasing `p` generally increases total work; peak RAM of a single call cannot always be assumed to multiply by `p`. |

In addition:

- **Salt**: random bytes unique to each hash generation; stored alongside the output and reused during verification.
- **Password**: input that must be handled consistently, typically encoded into UTF-8 bytes at the application layer.
- **`dkLen`**: length of the output derived key/value; in Python APIs this is typically `dklen`. This is **not** a work factor.

Unlike Argon2id's `p` (the parallel lane count parameter), scrypt's `p` participates in the scrypt structure in its own way. Do not convert parameters directly between the two algorithms simply because they share the same name.

### Estimating Primary Memory

For standard scrypt, a common approximation for the dominant ROMix memory region is:

\[
M_{\text{core}}\approx128\times N\times r\quad\text{bytes}.
\]

For example, taking `N = 2^{15} = 32768`, `r = 8`:

\[
128\times32768\times8=33\,554\,432\ \text{bytes}
=32\ \text{MiB}.
\]

This is the **primary memory**, not the exact total RAM allocated. There is also overhead, buffers, library allocations, and how the `p` branches are organized; total RAM must be measured on the actual system.

| Illustrative Configuration | Estimated Main ROMix Memory | Notes |
| --- | ---: | --- |
| `N=2^14, r=8` | 16 MiB | Illustrative baseline for measurement, not a default recommended configuration. |
| `N=2^15, r=8` | 32 MiB | Must account for additional RAM for concurrent requests. |
| `N=2^16, r=8` | 64 MiB | Typically increases RAM and time requirements compared to the previous configuration. |
| `N=2^15, r=16` | 64 MiB | Increasing `r` can raise primary memory requirements. |

These numbers are formula-based estimates, **not benchmark results, and do not mean “how many bits of strength a configuration has.”**

### Understanding Changes to p Properly

At the model level, scrypt organizes `p` ROMix work units. If an implementation processes the units sequentially, a single large memory buffer can be reused while total computation increases. If an implementation executes multiple branches in parallel, peak RAM and throughput may differ. Therefore, you must measure **latency, peak RAM, and concurrent operations** on the actual library and infrastructure in use.

Do not set `p` very high for “free extra security,” and do not allow arbitrary hash records to request `N,r,p` values outside server policy.

## 5. Salt and Storage Format for scrypt

**Salt must be random, sufficiently long, and unique per hash.** For instance, 16 bytes (128 bits) generated via a CSPRNG is a common choice when implementing a password KDF. The salt **does not need to be secret**, but it must be stored accurately alongside the parameters and derived output.

An illustrative record:

```text
algorithm: scrypt-v1
N:         32768
r:         8
p:         1
dklen:     32
salt:      <base64-encoded-16-random-bytes>
digest:    <base64-encoded-32-derived-bytes>
```

`scrypt-v1` in this example is a **custom internal format label**, not a standard PHC format name guaranteed to be compatible across libraries. Segments in `<...>` are placeholders. In production environments, you can use a maintained library's format instead of inventing your own; if you must store separate fields, include a **schema version and an allowlist of permitted parameters**.

When creating a new password:

1. Generate a random salt from a CSPRNG.
2. Select a benchmarked and approved scrypt profile.
3. Derive the hash from the password and salt.
4. Store **algorithm/version, N, r, p, salt, dklen, digest** in the record.

On login:

1. Look up the record by identifier within allowed scope.
2. Validate the format and parameter bounds of the stored hash.
3. Use the **stored salt and parameters** to recompute the derived value from the submitted password.
4. Compare the results using a timing-leak-resistant method such as `hmac.compare_digest`, or a high-level library's `verify` API.
5. Proceed with authentication only on a match, treating account state, MFA, and session checks as independent steps.

**Do not generate a new salt during verification.** With the same password, a new salt produces a different derived value, causing the comparison to fail.

## 6. Python Practice Using hashlib.scrypt

The Python standard library provides `hashlib.scrypt` (depending on support from the Python/OpenSSL build in use). The following example illustrates generating a salt, storing parameters, and verifying against the stored value. **This is educational code, not a complete authentication service**; it requires library review, resource limits, and error handling before deployment.

The values `N=2^15, r=8, p=1` are illustrative only. They must be checked against current guidance and real load measurements, not treated as mandatory parameters for every service.

```python
import base64
import hashlib
import hmac
import secrets

PROFILE = {"n": 2**15, "r": 8, "p": 1}
SALT_LEN = 16
DK_LEN = 32
MAXMEM = 64 * 1024 * 1024  # API-level guard, does not replace system RAM limits.


def encode_bytes(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def decode_bytes(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def hash_password(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=PROFILE["n"],
        r=PROFILE["r"],
        p=PROFILE["p"],
        dklen=DK_LEN,
        maxmem=MAXMEM,
    )
    return {
        "algorithm": "scrypt-v1",
        "n": PROFILE["n"],
        "r": PROFILE["r"],
        "p": PROFILE["p"],
        "dklen": DK_LEN,
        "salt_b64": encode_bytes(salt),
        "digest_b64": encode_bytes(derived),
    }


def verify_password(password: str, record: dict) -> bool:
    # This example accepts only one approved profile.
    # Systems with legacy hashes need a controlled list of legacy profiles.
    if not isinstance(record, dict) or record.get("algorithm") != "scrypt-v1":
        return False
    for field in ("n", "r", "p", "dklen"):
        if type(record.get(field)) is not int:
            return False
    if (
        record["n"] != PROFILE["n"]
        or record["r"] != PROFILE["r"]
        or record["p"] != PROFILE["p"]
        or record["dklen"] != DK_LEN
    ):
        return False

    try:
        salt = decode_bytes(record["salt_b64"])
        expected = decode_bytes(record["digest_b64"])
        if len(salt) != SALT_LEN or len(expected) != DK_LEN:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,  # Stored salt from record, DO NOT generate a new one.
            n=record["n"],
            r=record["r"],
            p=record["p"],
            dklen=record["dklen"],
            maxmem=MAXMEM,
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, MemoryError):
        # In production systems, distinguish data errors from resource errors
        # in internal logs; never log passwords or digests.
        return False


demo_record = hash_password("example-only-do-not-use")
assert verify_password("example-only-do-not-use", demo_record)
assert not verify_password("wrong-password", demo_record)
```

Key takeaways:

- `secrets.token_bytes(16)` uses a CSPRNG; do not use timestamps, usernames, or `random.random()` as a salt.
- `hashlib.scrypt` computes raw output bytes and does not produce a self-describing record string; **the application must store metadata** when using this API.
- `maxmem` is an API-level guard to prevent excessive resource requests, **not a substitute** for RSS monitoring, process limits, worker counts, or rate limiting.
- Compare with `hmac.compare_digest` on two byte sequences whose lengths have already been checked.
- The example supports only **one** preset profile to avoid accepting arbitrary `N,r,p`. Real systems can maintain an allowlist of approved legacy profiles and a current profile for new hashes.
- In a real login system, record errors or resource exhaustion must **deny access**, but should be categorized separately in internal observability rather than always logged as “user entered wrong password.”

In production environments, accepting legacy hashes typically requires version checking and an allowlist of valid parameters rather than hardcoding all legacy records to the current profile as in the example function. Prefer a high-level library that provides a standard format and `verify` API if your platform supports it.

### Why Must You Verify with the Stored Salt?

```text
CORRECT:
  stored_record -> read stored salt, stored N/r/p
  candidate     -> scrypt(candidate, stored salt, stored N/r/p)
  securely compare against stored digest

INCORRECT:
  candidate     -> generate new random salt
  build new record and compare the two strings
```

Two records for **the same password** generated independently with fresh salts will normally differ; that is expected behavior, not an algorithm bug.

## 7. Choosing Parameters: Offline Security vs. Login Load

scrypt's cost must be high enough to impose meaningful cost on an adversary guessing offline, yet remain acceptable for legitimate verification requests. An optimal threshold cannot be inferred from a single number measured on a laptop.

A practical process:

1. **Select a library and starting profile** based on current documentation, compatibility requirements, and resource budgets. Document the library version, OS, and hardware.
2. **Benchmark multiple `N,r,p` levels** on a production-like system, first per request and then under concurrent load.
3. Measure median and p95/p99 latency, verifications per second, CPU, **peak RAM**, memory bandwidth, and queue depth.
4. **Enforce resource limits**: maximum concurrent KDF operations, timeouts, bounded queues, and rate limits; prevent malformed hashes from triggering excessive configurations.
5. Choose a configuration that meets operational targets while raising the cost of each offline guess; record a review date and a hash upgrade strategy.

For example, if the primary ROMix memory region in a profile is **32 MiB**, with 64 concurrent scrypt operations, simple multiplication gives:

\[
64\times32\text{ MiB}=2048\text{ MiB}=2\text{ GiB}.
\]

This figure **excludes overhead**. If an instance only has 2 GiB of RAM, you cannot dedicate all RAM to scrypt while ignoring the application, DB clients, caches, and OS. You may need to cap concurrent verifications lower, use a bounded queue, or increase resources.

### Illustrative Benchmark, Not Production Results

```python
from statistics import median
from time import perf_counter
import hashlib
import secrets

password = secrets.token_bytes(24)
salt = secrets.token_bytes(16)

for n in (2**14, 2**15):
    durations_ms = []
    for _ in range(8):
        t0 = perf_counter()
        hashlib.scrypt(
            password, salt=salt, n=n, r=8, p=1,
            dklen=32, maxmem=64 * 1024 * 1024,
        )
        durations_ms.append(1000 * (perf_counter() - t0))
    print(n, "median_verify_cost_ms:", round(median(durations_ms), 1))
```

This snippet only illustrates sampling **single-call scrypt latency** on synthetic data; it does not measure real memory, concurrent load, or an adversary's guessing rate. For production benchmarking, also measure process resident/native RAM, worker count, OpenSSL limits, warm-up behavior, bad-request paths, and percentiles under realistic load. Never run heavy load tests against a live user-facing system.

## 8. scrypt Compared to Argon2id, bcrypt, and PBKDF2

| Algorithm | Password-Hashing Strengths | Primary Cost Parameters | Limitations to Note |
| --- | --- | --- | --- |
| **scrypt** | Memory-hard; raises both memory and computation requirements per guess. | `N,r,p` | Requires memory management and resource caps; low-level APIs often require manual metadata storage. |
| **Argon2id** | Memory-hard with configurable memory, time, and parallelism; typically preferred for new systems. | `m,t,p` | Must be benchmarked on target hardware and used with proper verifier/format handling. |
| **bcrypt** | Widely deployed, with a work factor that increases computational cost. | `cost` | Many implementations have a 72-byte input limit; lacks large memory cost like scrypt. |
| **PBKDF2-HMAC** | Standardized and widely available in compatibility/compliance environments. | `iterations` and PRF | Primarily increases computational cost; not memory-hard like scrypt/Argon2id. |
| **Plain SHA-256** | Fast and well-suited for data integrity checks. | No password work factor | **Unsuitable** for password storage, even with a salt. |

A PBKDF2 call with hundreds of thousands of iterations and a scrypt call with `N=32768` have completely different structures; guessing resistance cannot be compared by comparing raw parameter numbers. Likewise, scrypt's `p` and Argon2id's `p` have different implementation semantics.

scrypt remains a widely used KDF in existing systems; choosing between migrating to Argon2id or continuing with scrypt depends on implementation support, library maintenance, compatibility testing, and user hash upgrade paths.

## 9. scrypt Does Not Replace Other Security Layers

### Salt, Pepper, and KDF

- A random **salt**, unique per hash and stored alongside it, reduces the reuse of computation across multiple accounts.
- **scrypt** makes guesses against each individual salt much more expensive in time and memory.
- A **pepper**, if used, is an additional secret managed **separately from** the hash database under an evaluated cryptographic design; it cannot replace a salt or scrypt.

Do not mix a pepper into a salt using an ad-hoc scheme without a specification or rotation capability. A pepper design lacking key management planning can render all accounts unverifiable if the key is lost.

### Protecting the Online Login Path

scrypt is computed even when a password is incorrect. Therefore, a flood of login requests can exhaust server CPU/RAM:

- Enable **multi-signal rate limiting** and throttling by account/request source, not IP alone.
- Limit **concurrent KDF operations**, queue size, and maximum parameters allowed to be parsed from hashes.
- Handle nonexistent accounts with generic responses; if using a dummy KDF to reduce timing differences, include its resource cost in capacity planning.
- Protect all requests with TLS, and never place passwords in URLs, logs, analytics, traces, or user-facing errors.
- Use **MFA**, session management, and anomaly detection where appropriate; a correct password alone is not necessarily sufficient to grant access.

**Rate limiting does not prevent offline guessing** on stolen hashes; conversely, a work factor does not replace bot defenses and session protection on the login endpoint.

## 10. Upgrading Parameters or Migrating Algorithms

Being able to tune `N,r,p` creates an essential requirement: **each record must record the configuration used to create it**. When raising the cost for new hashes, never assume all legacy hashes automatically inherit the new cost.

```mermaid
flowchart TD
    A["User submits password over TLS"] --> B["Fetch record with stored salt and scrypt params"]
    B --> C["Validate schema and allowed legacy profile"]
    C --> D["Derive scrypt with stored salt and N/r/p"]
    D --> E{"Digest matches?"}
    E -- "No" --> F["Reject authentication, generic error and internal logging"]
    E -- "Yes" --> G{"Upgrade profile or algorithm?"}
    G -- "No" --> J["Check account status and MFA"]
    G -- "Yes" --> H["Create new hash with fresh salt and current profile"]
    H --> I["Conditionally update against previous record"]
    I --> J
    J --> K["Issue session only after all checks pass"]
```

After successfully verifying with an old scrypt profile, the application can generate a new hash using an updated scrypt profile or Argon2id. **You cannot directly convert a scrypt hash into an Argon2id hash of the original password without knowing the password.** If an account has not logged in for a long time or a legacy hash can no longer be safely verified, a password reset flow is required.

To avoid overwriting a newer password when two requests update concurrently, perform a **conditional update** keyed on the record version or previous hash. Update rules must account for concurrent password changes and account state; a successful rehash alone does not mean MFA requirements have been satisfied.

## 11. Common Mistakes When Implementing scrypt

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using scrypt with the same salt across all accounts. | Identical hashes become detectable and computation can be shared across records. | Generate a unique CSPRNG salt for every hash creation. |
| Generating a new salt during verification. | The correct password fails to produce a matching digest against the stored record. | Use the salt stored in the record. |
| Storing only the digest without `N,r,p` and salt. | Cannot verify accurately after configuration changes. | Store complete metadata in a versioned format. |
| Allowing arbitrary records to specify huge `N` values. | Can exhaust RAM/CPU or cause DoS. | Enforce approved profile checks, memory caps, and concurrency limits. |
| Assuming `p=4` always quadruples RAM. | Confuses work branches with implementation-specific memory allocation. | Calculate core memory, then measure actual peak RAM. |
| Assuming `N=2^15` is stronger than Argon2id `t=3` because the number is larger. | Compares parameters with different units and mechanisms. | Evaluate based on threat model and real measurements for each KDF. |
| Treating a 128-bit salt as adding 128 bits of entropy to the password. | Weak passwords can still be guessed quickly. | Evaluate password unpredictability and per-guess cost separately. |
| Implementing custom ROMix/BlockMix for optimization. | Increases risk of algorithm bugs, security flaws, and incompatibility. | Use a maintained, tested, and reviewed implementation. |
| Increasing `N` without testing concurrent load. | Slow verification, OOM, or service outage. | Benchmark latency, throughput, and RAM across concurrency levels. |
| Relying solely on scrypt to prevent account takeover. | Does not prevent credential stuffing or session hijacking. | Combine with MFA, rate limiting, monitoring, and session management. |

## 12. Practical Scenarios

**Scenario A — Two hashes differ for the same password.** A user changes their password to the exact same string currently in use; the application creates a new scrypt record and gets a different digest from the old record.

*Explanation:* Each hash generation uses a fresh salt. Two different digests are expected; the system verifies using each record's stored salt, not by comparing two hash strings.

**Scenario B — Sudden RAM spike during peak login traffic.** An instance runs 80 concurrent scrypt calls with a profile whose main ROMix memory is roughly 32 MiB per call.

*Explanation:* Core memory alone is estimated at `80 × 32 MiB = 2,560 MiB = 2.5 GiB`, excluding overhead. You must reduce concurrent KDF executions, measure peak RAM, and enforce bounded queues/backpressure, rate limiting, and load scaling.

**Scenario C — Attempting to raise N for all accounts by changing app config.** After increasing `N`, new code recomputes scrypt with the new parameter and compares against the old stored digest.

*Explanation:* Legacy hashes must be verified using the `N,r,p` used at creation time. Only after the password is verified correct should a new hash be generated with a fresh salt and current profile, then conditionally updated.

**Scenario D — An adversary has the hash table and a common-password list.** The system uses scrypt with per-record salts and an appropriate cost, but a user chose `123456`.

*Explanation:* Salt forces per-record computation and scrypt makes each guess resource-intensive. However, very common passwords can still appear among the very first candidates tested. Strong password policies, breached-password detection, MFA, and breach response plans are required.

### Pre-Production Checklist for scrypt

- [ ] Understand why a memory-hard password KDF differs from plain SHA-256 and two-way encryption.
- [ ] Use a maintained scrypt library; never implement ROMix or BlockMix yourself.
- [ ] Generate a unique salt via CSPRNG for every hash, commonly 16 bytes or per library requirements.
- [ ] Store algorithm/version, `N,r,p`, salt, `dklen`, and digest in a clearly defined record format.
- [ ] Verify using stored parameters and salt, and compare digests with a timing-safe API.
- [ ] Enforce an approved profile allowlist, bounding cost, memory, input size, and concurrent KDF calls.
- [ ] Benchmark latency, peak RAM, throughput, and concurrent load on representative infrastructure.
- [ ] Have a post-login hash upgrade process with conditional record updates.
- [ ] Protect hash tables, backups, and secrets; never log passwords, peppers, or full digests.
- [ ] Combine rate limiting, MFA, anomaly monitoring, and secure session policies.

## 13. Key Takeaways

**scrypt is a memory-hard password KDF** designed to raise the cost of password guessing using both computation and memory requirements. Parameters `N,r,p` must be selected based on the threat model, operational capacity, and real benchmarks. Unique random salts keep hash records independent; scrypt makes each guess against that salt more expensive.

When implementing scrypt, **store complete metadata**, verify with stored salt/cost, and rehash with a fresh salt only after the password has been verified correct. Protect login endpoints with rate limiting, MFA, session management, and resource controls because the same KDF cost affects both adversaries and legitimate servers.

### References

- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — standard definition, PBKDF2, ROMix, BlockMix, and `N,r,p` parameters.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — guidance on choosing Argon2id, scrypt, bcrypt, PBKDF2, salts, and tuning work factors.
- Python, [`hashlib.scrypt` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.scrypt) — standard library API and parameters.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — principles for storing and verifying authentication secrets.