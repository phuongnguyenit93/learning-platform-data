# What Is Argon2?

## 1. Overview: Why Does Argon2 Exist?

**Argon2** is a family of **password-based key derivation functions** (password KDFs) designed so that guessing a password consumes both **time and memory**. Argon2 originated from the *Password Hashing Competition* (PHC), where it was selected as the winning algorithm in 2015; the Argon2 specification is published in **RFC 9106**. In modern authentication systems, **Argon2id** is the variant typically chosen for storing and verifying passwords.

In the **Argon2** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we study how to store and verify passwords securely against **offline guessing**, distinguish password hashing from general-purpose encryption, compare Argon2id with bcrypt, scrypt, and PBKDF2, practice salting, tune computational cost, upgrade hashes, and protect the login flow.

The core problem: users may still choose guessable passwords. When a database containing hashes is stolen, an attacker can test millions of candidates on their own **without sending requests to the login API**. A fast hash function like SHA-256 is very useful for integrity checks, but it is far too cheap to serve directly as a password storage mechanism. Argon2 intentionally makes each guess more resource-intensive.

After this lesson, you will be able to:

1. Explain what Argon2 does, what it **does not do**, and why a dedicated password hashing algorithm is needed.
2. Distinguish the **Argon2d**, **Argon2i**, and **Argon2id** variants, and know how to choose a variant by context.
3. Understand the roles of **salt**, **memory**, **number of passes**, and **parallelism**, along with how they appear in a hash string.
4. Hash and verify passwords using a trusted library rather than building your own algorithm.
5. Design processes for benchmarking, resource limiting, hash upgrading, and login flow protection.

> **Key takeaway:** Argon2 makes each password guess more expensive; it **does not turn a weak password into a hard-to-guess one** and does not replace MFA, online rate limiting, or data protection.

## 2. Password Hashing Is Neither Encryption Nor Fast Hashing

Do not conflate three mechanisms with different goals:

| Mechanism | Primary goal | Can the input be recovered with a key? | Suitable for storing login passwords? |
| --- | --- | --- | --- |
| **Symmetric encryption** (e.g., AES-GCM) | Keep data confidential and decrypt when needed with a key | **Yes** | **No** — should not be used as the way to store passwords for verification |
| **Fast cryptographic hash** (e.g., SHA-256) | Compute digests/fingerprints, verify integrity, serve as a protocol building block | No decryption operation | **No** when applied directly in a single pass over a password |
| **Password KDF** (Argon2id, scrypt, bcrypt, PBKDF2) | Make checking each password candidate consume configurable resources | No; verification works by recomputing with stored parameters | **Yes**, when using the proper configuration and library |

**Unsuitable** examples:

```text
stored_hash = SHA256(password)
stored_hash = SHA256(password || public_salt)
```

Adding a salt to SHA-256 helps prevent sharing precomputed lookup tables, but it **does not fix** the fact that SHA-256 is too fast. The proper design is to use a library implementing a dedicated password KDF, a unique random salt for every hash, and parameters measured on the deployment infrastructure.

Argon2 is also not a system that "decrypts to view the original password." When a user forgets their password, the service must provide a **secure password reset flow**, not attempt to recover the plaintext password from the hash.

## 3. Threat Model: Why Does Memory Usage Matter?

### 3.1. Online Guessing vs. Offline Guessing

```mermaid
flowchart TD
    A["Attacker wants to learn the password"] --> B{"Has a copy of the hash?"}
    B -- "No" --> C["Online guessing through the login endpoint"]
    C --> D["Rate limiting, anti-credential stuffing, MFA, monitoring"]
    B -- "Yes" --> E["Offline guessing: run the KDF on own hardware"]
    E --> F["Argon2id makes each candidate cost CPU and RAM"]
    F --> G["Password unpredictability still determines guessability"]
```

**Online:** requests must go through the system, so attempts can be limited per account, source, and risk signals. Argon2 does not replace these limits. Passwords already exposed via phishing or reused on another service can be exploited without guessing.

**Offline:** the attacker has the stored hash, salt, and parameters; they test candidates on their own machines, outside the control of any rate limiter. At that point, guessing speed depends on the KDF, its configuration, hardware, and the distribution of user passwords.

### 3.2. What Does "Memory-Hard" Mean?

A **memory-hard** algorithm requires a significant amount of memory during computation and is designed so that reducing memory usage comes at the cost of additional computation (*time–memory trade-off*). This property is useful against massively parallel cracking hardware such as GPUs or specialized hardware.

- Fast hashes can allow vast numbers of password attempts per unit of resource.
- Argon2 uses memory blocks and computational dependency chains to raise the cost of each attempt.
- When memory per **hash invocation** increases, an attacker wanting to run many attempts in parallel must have more RAM/memory bandwidth, or accept a performance trade-off.

**There is no guarantee that "GPUs/ASICs cannot run Argon2."** Resistance to hardware acceleration is an **economic goal**: making offline guessing more expensive, not creating an algorithm immune to powerful hardware. Nor can one claim that a specific configuration provides a fixed number of bits of security without considering the password generation source and attack model.

## 4. Three Variants: Argon2d, Argon2i, and Argon2id

Argon2 is a **family of algorithms**, not just a single name:

| Variant | Conceptual memory access pattern | Characteristics | Usage guidance |
| --- | --- | --- | --- |
| **Argon2d** | Memory accesses depend on the data being processed (*data-dependent*) | Aims to increase attack cost on parallel hardware; more susceptible to side-channel leakage considerations due to access patterns | Not the default choice for password hashing in online services |
| **Argon2i** | Memory access pattern is independent of secret data (*data-independent*) | Designed to reduce certain side-channel risks tied to access patterns; has different trade-off characteristics | Use when the context requires this property and it has been evaluated as appropriate |
| **Argon2id** | Combines both approaches: the initial phase follows Argon2i, and the remainder follows Argon2d | Balances protection against certain side channels with offline attack cost | **Generally recommended choice for password storage** |

**Argon2id** does not mean "Argon2i plus Argon2d twice," nor does it guarantee eliminating all side-channel attacks. It is a variant whose processing rules are defined in the specification. In new applications, prefer the Argon2id API of a trusted library unless there is a specific requirement and security evaluation supporting another choice.

If you encounter a hash string prefixed with `$argon2i$` or `$argon2d$`, **do not manually change the `i`/`d` characters to `id`**. Each variant computes differently; you must **verify using the original algorithm**, and then generate a new Argon2id hash from the newly verified password if policy requires an upgrade.

## 5. Key Argon2 Parameters

Argon2 allows tuning cost along multiple axes. In the APIs of common libraries:

| Parameter | In PHC string | Meaning | What to check |
| --- | --- | --- | --- |
| **Memory cost** | `m` | Amount of memory used for a single run; usually measured in **KiB** | Actual RAM limits, concurrent hashes, DoS risk |
| **Time cost** | `t` | Number of passes (*passes/iterations* in the Argon2 context) | Verification latency and computational work |
| **Parallelism** | `p` | Number of internal processing **lanes** specified | Do not confuse with concurrent requests; actual thread usage depends on the library |
| **Salt length** | Inside the salt field | Number of random bytes per hash, commonly around 16 bytes | Generated via a CSPRNG, unique per hash |
| **Hash length** | Inside the hash field | Derived output length, typically at a level suited to the library and policy | Do not equate output length with password strength |

**Illustrative parameter example:**

```text
algorithm   = Argon2id
memory_cost = 65536 KiB = 64 MiB
time_cost   = 3
parallelism = 1 lane
salt_len    = 16 bytes
hash_len    = 32 bytes
```

This is **not a universal optimal parameter set**. Parameters must be chosen based on current authoritative guidance, tested on the deployment infrastructure, and evaluated against performance requirements. RFC 9106 and OWASP present configuration options under different conditions; you should not blindly copy heavy parameters from one context into every system.

### 5.1. Costs Are Not Independent of One Another

Increasing `m` can force concurrent hash operations to require more RAM. Increasing `t` adds more processing passes. Increasing `p` changes the number of lanes and how computation is organized; **there is no simple rule** that "doubling `p` doubles security" or "halves latency."

For example, suppose a node allows **50 concurrent Argon2id tasks** with `m = 65536 KiB`. Counting only the minimum configured working memory:

```text
50 × 64 MiB = 3200 MiB ≈ 3.125 GiB
```

That does not yet include application software, runtime, buffers, network stack, and other tasks. You should cap concurrency and measure p95/p99 instead of running a single benchmark on a developer machine.

### 5.2. Salt Is Not Pepper

**Salt** is generated randomly and uniquely for each hash and stored publicly inside the hash string. If two accounts share the same password, different salts will generally produce different hashes, reducing the effectiveness of precomputed hash tables and shared computation across accounts.

**Pepper** is an *optional* additional secret that must be kept outside the DB (such as in a secret manager/HSM) and have its key lifecycle managed. Pepper does not replace salt and cannot fix a guessable password. Losing a pepper can render hashes unverifiable; this must be weighed carefully before deployment.

Important point: **128 bits of salt do not turn a weak password into one with 128 extra bits of secret entropy**. The salt is typically known to the attacker once the DB is leaked. Its benefit lies in uniqueness, while testing individual candidates against a specific hash remains feasible.

## 6. How Is the Hash Stored? The PHC String

Instead of inventing a custom format, libraries typically output a *PHC string* containing the algorithm, version, parameters, salt, and hash:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

| Part | Content |
| --- | --- |
| `argon2id` | Algorithm variant |
| `v=19` | Algorithm version in PHC representation, **not** the application version number |
| `m=65536,t=3,p=1` | Parameters used at the time the hash was created |
| `salt-encoded` | Random salt encoded for representation (not secret encryption) |
| `hash-encoded` | Derived hash output |

The hash string **does not contain the plaintext password**, yet it should still **not be made public**. An attacker possessing it along with the salt/params can compute Argon2id offline for password candidates. Protect the DB and backups with access controls, monitoring, and separation of privileges.

The stored string contains the **old** parameters, so the library can use them to verify even after the system updates its default configuration for new hashes. Do not generate a new salt during verification or assume every hash in the DB uses the current cost. Do not manually assemble a PHC string by slicing/concatenating strings when the library provides an API.

### Registration and Login Model

```mermaid
flowchart TD
    A["Registration / password change"] --> B["Check policy and blocklist"]
    B --> C["Argon2id.hash(password): generate new salt"]
    C --> D["Store PHC string in DB"]
    E["Login"] --> F["Read PHC string"]
    D -. "Stored record" .-> F
    F --> G["Argon2id.verify(PHC, submitted password)"]
    G --> H{"Valid?"}
    H -- "No" --> I["Reject, throttle, and log event without password"]
    H -- "Yes" --> J{"Hash needs upgrade?"}
    J -- "Yes" --> K["Generate new PHC with new salt/cost; conditional update"]
    J -- "No" --> L["Continue additional auth and create session"]
    K --> L
```

The diagram is a simplified model; a production service must still verify account status, limit requests and concurrent KDF tasks, handle errors, enforce MFA or additional factors, protect sessions, and avoid issuing a session when concurrent credential changes occur.

## 7. Python Practice with `argon2-cffi`

The following example uses the **`argon2-cffi`** library, which implements Argon2 and provides a high-level API. Choose a maintained library version, pin dependencies appropriately, and check the documentation for the exact version in your project.

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type

# Example configuration only; benchmark and review actual policy.
hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    # The library generates a random salt and packs the PHC string.
    return hasher.hash(password)


def verify_password(stored_phc: str, candidate: str) -> bool:
    try:
        return bool(hasher.verify(stored_phc, candidate))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_and_upgrade(stored_phc: str, candidate: str):
    if not verify_password(stored_phc, candidate):
        return False, None

    # Compare against current configuration; only after successful verification.
    if hasher.check_needs_rehash(stored_phc):
        return True, hasher.hash(candidate)
    return True, None
```

The library handles salt generation and format encoding. **Do not print real passwords or hashes to the console/logs**, do not send secrets to telemetry, and do not write your own hash comparison function on transformed strings. For systems with multiple legacy algorithms, the verification layer must safely route to the right verifier type before deciding whether to rehash.

### 7.1. Checking Key Properties

```python
password = "mat-khau-vi-du-khong-su-dung-that"
phc_a = hash_password(password)
phc_b = hash_password(password)

assert phc_a != phc_b             # Each hash has a new salt (almost certainly)
assert verify_password(phc_a, password)
assert verify_password(phc_b, password)
assert not verify_password(phc_a, "mat-khau-sai")
```

The two PHC values typically differ because of the random salt, yet both correctly verify the same password. That difference **does not mean** the password changed or became "stronger." The probability of a salt collision is mathematically nonzero, so the test above illustrates practical behavior rather than an absolute mathematical proof.

### 7.2. Upgrading a Hash Must Prevent Overwrites

When login succeeds and a rehash is needed, update the DB only if the old hash **still matches the stored record**:

```sql
UPDATE users
SET password_hash = :new_phc
WHERE id = :user_id
  AND password_hash = :old_phc;
```

This is a simple form of *compare-and-swap*. If the number of updated rows is 0, another request may have changed the password or rehashed first; do not overwrite blindly. Depending on the system, recheck session/authentication state after a conflict to avoid accepting an old password that was changed concurrently.

### 7.3. Do Not Run the KDF on Uncontrolled Inputs

Because Argon2 uses substantial CPU/RAM, the API must limit request size, input length, concurrent verification tasks, and login frequency. Corrupted PHC data or parameters outside allowed bounds must be handled safely; never let an attacker force the server to allocate abnormal memory via untrusted hashes. In an application-managed DB, enforce a parser/allowlist policy matching supported libraries and cost thresholds.

In particular, "account does not exist" and "wrong password" errors should not differ in ways easily exploited via messages or latency. A precomputed valid dummy hash can be used on the non-existent branch to reduce timing differences, but it must be benchmarked so that mechanism itself does not become a DoS vector.

## 8. Argon2id Compared to bcrypt, scrypt, and PBKDF2

| KDF | Primary cost type | Things to watch out for | When to consider |
| --- | --- | --- | --- |
| **Argon2id** | Memory + time, flexible parameters | Requires allocating RAM for computation, concurrency benchmarking, and choosing a suitable library | Preferred in many new password storage systems |
| **bcrypt** | CPU, exponential cost factor | Common implementations have a **72-byte** input limit; must avoid silent truncation and verify properly | Maintaining or migrating legacy systems already using bcrypt |
| **scrypt** | Memory + CPU via its own parameters | Also memory-hard; parameter calculation and resource limits differ from Argon2 | Good option when Argon2id is unavailable or library constraints exist |
| **PBKDF2-HMAC** | HMAC iteration count, mainly CPU | Widely available, strong standardization/compliance history; not memory-hard like Argon2id/scrypt | When compatibility or compliance requirements mandate it |

**Do not compare "one Argon2 round equals how many PBKDF2 rounds" by dividing iteration counts.** The algorithms have different structures, and speed depends on hardware, memory, library version, and parameter settings. Benchmark fairly against your system's security and latency targets.

If the DB currently stores bcrypt or PBKDF2, you cannot take the **old hash** and directly generate an **Argon2id hash of the original password** without knowing the password. You must verify the password the user just entered with the legacy algorithm, then hash that exact value using Argon2id and a new salt; or reset the password through a secure recovery flow.

## 9. Designing an Argon2id Configuration for Production

### 9.1. Benchmarking the Actual Login Path

The decision process can proceed sequentially:

1. **Define targets:** maximum verification latency, available RAM per pod/VM, peak login rate, SLA, and CPU budget.
2. **Select starting parameters:** based on current guidance and approved libraries; specify `m` in KiB, `t`, `p`, salt length, and hash length.
3. **Measure on real or equivalent infrastructure:** repeat multiple hashes and verifications; measure p50, p95, p99, CPU, RSS/memory, throughput, and queue length.
4. **Concurrent load:** simulate peak login traffic, credential-guessing bursts, and single-node failure scenarios; set worker pool or semaphore limits.
5. **Compare defensive cost:** increase memory/time when headroom exists without subjecting legitimate users to unreasonable latency or timeouts.
6. **Document configuration and review schedule:** when hardware, software, user count, or threat model changes, re-benchmark and upgrade hashes if needed.

A requirement that "each hash takes at least X milliseconds" **is not enough** to reflect offline cracking resistance. You must consider **memory, bandwidth, parallel hardware**, and server-side cost. Setting `m` too high can make the system vulnerable to denial of service; setting it too low diminishes the memory-hard advantage.

### 9.2. Sample Configurations Do Not Create Security Guarantees on Their Own

Suppose you choose `m=65536`, `t=3`, `p=1`. This is a **starting test point**, not "secure forever." If a pod has 2 GiB of RAM, do not assume it can run 32 concurrent Argon2id executions just because the multiplication equals 2 GiB; you must leave room for the OS, application, buffers, and a safety margin.

If using API limits, avoid rigid account lockouts that attackers can exploit to cause DoS. Combine throttling by account, source, and risk signals with credential-stuffing detection and MFA/passkeys where appropriate.

### 9.3. Data Protection and Access Control

Argon2id hashes remain **sensitive data** because they enable offline guessing once leaked. You must enforce access controls on the DB and backups, monitor bulk reads, encrypt connections, prevent leakage through logs/traces, and control data replication. While the salt in PHC is algorithmically public, there is no reason to expose the entire set of account hashes.

If adding a pepper, it must be protected outside the DB; procedures for pepper loss/rotation and multi-node verification must be clearly designed. A pepper is not mandatory for using Argon2id properly.

## 10. Common Misconceptions

| Misconception | Explanation |
| --- | --- |
| "Argon2 is password encryption." | No; it is a password KDF used for verification, not for decrypting back the password. |
| "Argon2id guarantees even weak passwords are safe." | No; common passwords remain the earliest candidates tried. |
| "Argon2id cannot be attacked by GPUs/ASICs." | Incorrect; it raises the cost rather than eliminating hardware acceleration. |
| "Increasing `p` always increases strength proportionally." | `p` is the number of lanes; strength and performance depend on multiple parameters, configuration, and library. |
| "Salt must be kept secret." | Salt can be stored publicly alongside the hash; a pepper (if used) is what needs to be secret. |
| "Generate a new salt on every login and compare two hashes." | You must verify using the stored salt; new salts are only for creating new hashes. |
| "A 64-byte hash output adds 512 bits of entropy to the password." | Output size does not make the password generation source harder to guess. |
| "With Argon2, rate limiting is unnecessary." | Rate limiting protects the online API; Argon2 primarily increases offline guessing cost. |
| "Changing cost changes the user's password." | Cost upgrades/rehashing can happen after successful verification without asking the user to pick a new password. |
| "Just take the old hash and change the prefix to `argon2id`." | No; you must verify using the legacy algorithm and rehash from the actual password. |
| "A leaked hash is harmless because it cannot be decrypted." | An attacker can still run offline dictionary attacks using the stored salt and parameters. |

## 11. Exercises and Guided Solutions

### Exercise 1 — Identifying the Right Algorithm for the Purpose

**Prompt:** A team proposes `SHA256(password + salt)` to save CPU. The system has 100,000 users and fears a DB breach. Is this proposal appropriate?

**Suggested solution:** No. Salt separates hashes across accounts, but SHA-256 remains cheap on cracking hardware. You need a dedicated password KDF (Argon2id is preferred in many new systems) with a benchmarked cost, while also protecting the DB and user passwords.

### Exercise 2 — Explaining a PHC String

**Prompt:** Inspect the structure `$argon2id$v=19$m=65536,t=3,p=1$...$...`. Identify the variant, memory cost, time cost, parallelism, where the salt is located, and why verification still works if the server's default configuration changes.

**Suggested solution:** `argon2id` is the variant; `m=65536` KiB, `t=3`, `p=1`. The salt is in the field between the parameters and the hash result. The stored string holds the old parameters, so the library uses that exact information to verify before deciding whether a rehash is needed.

### Exercise 3 — Calculating RAM Budget

**Prompt:** Each Argon2id run uses `m=65536 KiB`, and the system allows 80 concurrent verifications on a single node. Approximately how much memory might just the Argon2id memory regions require?

**Suggested solution:**

```text
80 × 64 MiB = 5120 MiB = 5 GiB
```

This excludes runtime/system memory and other structures. You need to cap concurrency or adjust the configuration/architecture; do not claim a pod with 5 GiB of RAM is sufficient from this multiplication alone.

### Exercise 4 — Upgrading bcrypt

**Prompt:** An account has an old bcrypt hash. The user enters the correct password on a new version of the application that uses Argon2id. What should be done? If the user does not log in for 12 months, can the old hash be automatically converted to Argon2id?

**Suggested solution:** Verify with bcrypt using the old hash and input rules, then hash the submitted password with Argon2id and a new salt, saving it via a conditional update. A bcrypt hash cannot be converted into an Argon2id hash of the original password without having the password. For accounts that do not log in, maintain the old verifier under controlled conditions or use a reset flow when needed.

### Exercise 5 — One Password, Two Hashes

**Prompt:** A user enters the same password `ViDu-2026!` twice into `hasher.hash`. The two PHC strings differ. Is the library buggy?

**Suggested solution:** No. The library uses a new random salt for each hash creation; the two strings can differ, yet both verify the same password properly. That is the intended behavior, not each hash call generating a new password.

### Exercise 6 — Evaluating a "Very Heavy" Configuration

**Prompt:** An engineering team wants to set `m=1 GiB` and allow 100 concurrent verification requests for "maximum GPU resistance." Point out at least three risks or prerequisites.

**Suggested solution:** RAM load could reach roughly 100 GiB for KDF alone, causing resource exhaustion; CPU/memory bandwidth and latency spike, leading to DoS and login timeouts. You must benchmark on real infrastructure, set concurrency limits, account for peak traffic, choose parameters per authoritative guidance, and address online guessing defenses rather than merely increasing cost.

## 12. Argon2id Implementation Checklist

- [ ] Use **Argon2id** from a well-maintained library; do not implement cryptographic algorithms yourself.
- [ ] Store a **PHC string** or a format containing full variant, version, salt, cost, and hash details.
- [ ] Use a unique random salt for every hash, typically generated by the library; do not use a fixed salt.
- [ ] Choose `m`, `t`, and `p` using current guidance and benchmarks on real infrastructure.
- [ ] Enforce limits on concurrent hash/verify tasks and request size to reduce DoS risk.
- [ ] Verify using the library; do not generate a new salt at verification time, and do not silently truncate or alter passwords.
- [ ] Check against common/breached passwords, support appropriate lengths, pasting, and password managers.
- [ ] Implement rate limiting/throttling, risk-based MFA or passkeys, and login session protection.
- [ ] Enforce DB access controls, protect backups, and never log real passwords or hashes into logs/traces.
- [ ] Support reading legacy hashes and rehashing after valid login; perform conditional DB updates.
- [ ] Monitor latency, RAM, CPU, KDF errors, and enforce a policy for handling invalid hashes.

**Completion criteria:** You can explain the difference between **Argon2, Argon2id, and other KDFs**, describe why memory-hardness makes offline password guessing costly, read a PHC string, properly hash/verify via a library, choose parameters through benchmarking, and design hash upgrades without breaking login capability.

### References

- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): specification of Argon2, Argon2d/i/id variants, and parameters.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id selection, salt, pepper, and defensive parameters.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/): `PasswordHasher`, `verify`, `check_needs_rehash` APIs, and configuration notes.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): requirements and practices for authentication/password verifiers; verify the applicable version within your organization.
