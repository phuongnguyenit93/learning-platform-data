# Fast Hashing vs. Slow Hashing: Choosing the Right Function for the Job

## 1. The Problem: Both Are Called "Hash", Yet Their Security Goals Differ

Within **Hash Functions and KDFs**, two concepts are frequently confused: **fast cryptographic hashes** and intentionally resource-intensive **password hashing functions**. Understanding the difference determines whether a stolen database dump of hashes allows an attacker to easily guess passwords across large numbers of users.

A cryptographic hash function such as **SHA-256, SHA-3, or BLAKE2/BLAKE3** is designed to compute digests efficiently over data. High speed is an advantage when verifying data integrity, building protocols, or processing large volumes of data. However, human-chosen passwords have skewed distributions: many come from common lists and are easy to guess. If a system stores `SHA256(password)`, an attacker with a copy of the hashes can evaluate huge numbers of candidates without touching the login server.

By contrast, **Argon2id, scrypt, bcrypt, and PBKDF2** are used to increase the cost of each password check. This cost makes offline guessing more expensive. They do not "make passwords more random"; they change **how many guesses can be tested within a given hardware, time, and power budget**.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, distinguishing between these two families of tools is foundational to storing and verifying passwords safely, using **salts**, tuning **computational cost**, upgrading legacy hashes, and protecting login flows. Passwords should never be stored in plaintext or encrypted in a form that can be decrypted later for comparison.

After this lesson, you will be able to:

- Explain why a cryptographically strong, fast hash is still **unsuitable** for storing passwords directly.
- Distinguish the goals of fast hashing, password hashing, general-purpose KDFs, HMAC, and encryption.
- Compare Argon2id, scrypt, bcrypt, and PBKDF2 in terms of CPU cost, memory cost, and compatibility.
- Design a hash storage format with salt and cost parameters, verify correctly, and upgrade hashes when needed.
- Analyze the security-performance trade-off against offline guessing and login-flow overload risks.

## 2. What Do "Fast" and "Slow" Mean?

### 2.1. Fast Hashing

A **cryptographic hash function** maps an arbitrary-length input message to a fixed-length digest. Given an input and an algorithm, the output is deterministic. A well-designed hash function exhibits properties such as difficulty finding an input from a digest (*preimage resistance*) and difficulty finding two distinct inputs with the same digest (*collision resistance*). These properties **do not imply** that a weak password cannot be guessed.

Valid uses for fast hashing include:

- Generating integrity checksums or content-based identifiers in systems that have proper mechanisms to authenticate the data source.
- Serving as building blocks in carefully designed cryptographic constructions and protocols.
- Combining with a secret key in **HMAC** to authenticate message integrity and origin.
- Processing large volumes of data where high throughput is the primary requirement.

**Do not use** `SHA256(password)`, `SHA512(password)`, or `SHA256(salt || password)` directly as a password verification record. Even with a unique salt, SHA-256 is designed to compute quickly, keeping each offline guess relatively cheap.

> **A fast hash is not a cryptographically "weak hash."** It is simply the **wrong tool** for low-entropy passwords exposed to high-volume guessing.

### 2.2. Slow Hashing for Passwords

**Password hashing** runs the password through an algorithm whose cost is configured so that each computation or verification is relatively resource-intensive, while keeping service operations within acceptable bounds. The result is typically stored along with:

1. Algorithm name and version.
2. Cost parameters (iteration count, memory size, parallelism, etc.).
3. **A random salt unique to each hash generation**.
4. The resulting digest.

When a user logs in, the application calls the **library's verify function** with the newly submitted password and the stored hash string. The library extracts the exact salt and parameters from the record to verify. The application never needs to know or decrypt the original password.

### 2.3. "Slow" Also Means Memory-Intensive

Not all password hashing mechanisms consume resources in the same way.

- A **CPU-hard** mechanism increases computational work, such as executing many iterations. PBKDF2 exemplifies this approach; bcrypt uses a work factor to scale computational cost.
- A **memory-hard** mechanism forces the computation to use a substantial amount of memory, making massively parallel guessing on specialized hardware more expensive. **Argon2id and scrypt** belong to this group.

**Memory-hard** does not mean immune to every kind of hardware or impossible to parallelize; it adds a memory-cost dimension alongside computation time. Parameters configured too low—regardless of algorithm—can still leave guessing cheap.

## 3. Threat Model: When the Hash Database Is Compromised

Suppose Application A stores a table containing `user_id` and `password_hash`. An attacker exploits an access-control bug and downloads a copy of that table. They do not need to send requests to the login API to test passwords: they can compute guesses **offline** and compare the results against the stolen hashes.

```mermaid
flowchart TD
    U["User sets a password"]
    HF["Compute salted, cost-configured hash"]
    DB[("password_hash store")]
    LEAK["Hash dump is stolen"]
    DICT["Easily guessable password candidates"]
    VERIFY["Recompute using stored algorithm, salt, cost"]
    MATCH{"Digest matches?"}
    MISS["Password not found yet"]
    HIT["Candidate password found"]

    U --> HF --> DB
    DB --> LEAK
    LEAK --> VERIFY
    DICT --> VERIFY
    VERIFY --> MATCH
    MATCH -- "No" --> MISS
    MATCH -- "Yes" --> HIT
```

If `password_hash = SHA256(password)`, everyone with the same password has the same digest. An attacker can leverage precomputed work and test very rapidly across many records.

If `password_hash = SHA256(salt || password)` with **distinct random salts**, identical passwords generally produce different digests; this defeats precomputed lookup tables shared across multiple records. However, **each SHA-256 computation is still fast**, so weak passwords remain at risk of being guessed.

If `password_hash` is produced with **Argon2id or a suitable password KDF**, each candidate requires additional time and, depending on the algorithm, memory. This is the design layer intended to raise the cost of offline password guessing.

### Distinguishing from Online Attacks

| Attribute | Offline Hash Cracking | Online Password Guessing |
|---|---|---|
| What the attacker accesses | Copy of hashes, salts, parameters | Login API/page |
| Who performs the verification? | The attacker's hardware | The application server |
| Rate limiting and temporary account lockouts | Cannot stop computations on a leaked hash dump | Can throttle verification requests |
| Role of slow password hashing | Increases the adversary's cost per guess | Necessary to protect the DB, but also consumes server resources |
| Typical risk | Weak passwords guessed without the application seeing it | Unauthorized logins, bulk attempts, causing KDF overload |

Passwords leaked from other services can also be used in **credential stuffing**, where attackers try exact login pairs against Application A. A strong KDF cannot distinguish the legitimate account owner from someone who knows the right password. Therefore, you also need **MFA/passkeys, rate limiting, and risk detection** in parallel.

## 4. Collision Resistance Does Not Solve the Weak Password Problem

Many people argue: "SHA-256 has a 256-bit digest, so nobody can find the password." This argument confuses the **digest space** with the **password space that users actually choose from**.

Suppose users only pick from a group of very common passwords. An attacker does not need to find an arbitrary random preimage of a 256-bit digest; they only need to test **high-probability password candidates** sequentially and check if the digest matches.

Several concepts must be kept distinct:

| Concept | Question It Answers | Relevance to Password Storage |
|---|---|---|
| Preimage resistance | Given a digest, can any input producing this digest be found easily? | Does not save passwords drawn from a small candidate list |
| Collision resistance | Can any two distinct messages be found that share the same digest? | Important in many protocols, but not the primary metric for guessing a password |
| Entropy of the password source | How many genuinely unpredictable choices do users have? | Passwords with familiar patterns typically have low effective entropy |
| Guessability | How early in the guess order is the right candidate likely to appear? | Determines how easily a password falls within an attack budget |
| Cost per check | How many resources does the adversary spend per candidate? | A password KDF raises the cost of each guess |

You cannot directly attribute **256 bits of entropy** to a password just because a SHA-256 digest is 256 bits long. Security depends on the input password distribution and the cost of testing each guess.

## 5. What Is a KDF, and Why Is Not Every KDF a Password KDF?

A **Key Derivation Function (KDF)** is a function used to generate keying material from an input and an appropriate context. The term KDF is broader than password hashing.

For example:

- **HKDF** is typically used to derive subkeys from keying material that already has adequate entropy, separating key usage domains by context. HKDF is designed to be efficient; **do not use HKDF alone as a substitute for password hashing**.
- **PBKDF2** is designed to derive keys from passwords using many iterations; it can be used to store and verify passwords when configured appropriately.
- **scrypt** and **Argon2id** generate outputs from passwords with tunable memory and computation time; suitable for password storage when deployed properly.
- **bcrypt** is a widely used password hashing function with a tunable work factor and specific hash format; it is often grouped with password KDFs in the context of password storage.

If the goal is **password verification**, usually you only need to store the **hash string** returned by the password hashing library. If the goal is **encrypting data from a password**, you must also design key derivation, authenticated encryption (AEAD), nonce management, and key recovery. That is a different problem; you cannot pick any "slow hash" and assume the entire encryption scheme is secure.

**Hashing is not encryption:** there is no decryption key to recover a password from a hash. Encryption is reversible with the right key, so storing passwords as `encrypt(password)` introduces risk if the decryption key is compromised.

## 6. Comparing Argon2id, scrypt, bcrypt, and PBKDF2

| Algorithm | Primary Cost Components | Characteristics | Selection and Limitations |
|---|---|---|---|
| **Argon2id** | `memory_cost`, `time_cost`, `parallelism` | Memory-hard; allows tuning both memory and time | Often preferred for new systems when supported by libraries and infrastructure; must size concurrent RAM/CPU |
| **scrypt** | `N`, `r`, `p` parameters per API/format | Memory-hard, substantial memory cost | Suitable when memory-hardness is needed and Argon2id is unavailable; tune memory carefully |
| **bcrypt** | `cost` / work factor | Cost grows sharply with work factor; long-lived deployment ecosystem | Works well in many existing systems, but requires handling input length limits and migration |
| **PBKDF2** | Iteration count, chosen PRF/HMAC | Increases CPU work; strong compatibility/compliance standing in some systems | Requires an appropriate iteration count; not memory-hard in the way Argon2id/scrypt are |

### 6.1. Argon2id

Argon2 has multiple variants; **Argon2id** combines properties suited for many password hashing applications. One computation requires **configured memory** and a number of passes. Increasing parameters not only slows down verification but also changes the server resources needed to handle concurrent logins.

Keep these distinct:

- `memory_cost`: amount of memory allocated for the computation, typically interpreted by libraries in KiB.
- `time_cost`: number of passes in the algorithm.
- `parallelism`: degree of internal parallelism in the algorithm; not simply "number of concurrent server users."

**Do not copy a parameter set from an example and apply it blindly.** Benchmark on actual infrastructure, consult current guidance, and evaluate overload risks.

### 6.2. scrypt

scrypt creates a time-memory cost and can effectively hinder specialized hardware when testing many passwords. Parameters `N`, `r`, and `p` jointly determine work and memory requirements; do not tune one parameter while ignoring total resource consumption. Some libraries use different parameter names or enforce their own memory caps, so read the documentation for the exact API you use.

### 6.3. bcrypt

bcrypt has a `cost` work factor, typically structured so each increment roughly doubles the work. A critical detail is that **many implementations only process up to 72 bytes of the password**. That is bytes, not Unicode characters. Two strings that differ beyond the limit may be treated as identical if the library silently truncates.

When using bcrypt, determine how your library handles long passwords, Unicode encoding, and format versions; do not prepend a custom `SHA256(password)` step before bcrypt without thorough design and review. Prefer another algorithm if product requirements involve very long passphrases that your bcrypt library does not handle well.

### 6.4. PBKDF2

PBKDF2 iterates a pseudorandom function such as **HMAC-SHA-256** many times with a salt and iteration parameter. More iterations increase CPU cost per guess. Compared with memory-hard algorithms, PBKDF2's resistance against specialized parallel hardware has different trade-offs. Nevertheless, PBKDF2 remains relevant in environments with specific compatibility or standards/certification requirements.

Where compliance is required, verify the **entire** combination of library, version, configuration, and certification scope. Merely using the name "PBKDF2" does not automatically guarantee compliance.

## 7. Salts, Peppers, and Fields to Store

### 7.1. Salt: Public, Yet Random and Unique

A **salt** is a random byte string generated with a cryptographically secure pseudorandom number generator (CSPRNG), typically managed by the password hashing library. Every time a new hash is created—during registration, password change, or hash upgrade—a **fresh salt** unique to that record is required.

Salting ensures that:

- Two users with the same password normally store different hashes.
- Precomputed digest lookup tables across large numbers of accounts are thwarted.
- Attackers must compute against the specific salts of compromised records.

A salt **does not**:

- Hide a weak password or increase the entropy of a user-chosen password.
- Turn SHA-256 into a slow password KDF by itself.
- Need to be stored secretly outside the database.

Use the salt size and format recommended by your library; 16 random bytes is a common example, though not a universal rule across every algorithm. Do not use an email, date, username, or system-wide static string as a salt.

### 7.2. Pepper: Optional Secret Layer

A **pepper** is a server-side secret, typically stored **outside the hash DB**—for example in a secret store/KMS/HSM depending on system architecture. A pepper can reduce harm if an attacker obtains only a DB dump without access to that secret.

A pepper **does not replace** a salt or an appropriately configured KDF cost. If the pepper is leaked alongside the DB, that extra protection may be lost. Rotating a pepper is also difficult because the system does not retain plaintext passwords to rehash every record; a phased transition upon valid login or password reset may be needed.

How a pepper is combined should rely on vetted cryptographic designs; do not concatenate a secret string to the password in an ad-hoc way and call it standard.

### 7.3. Store a Sufficiently Self-Describing Format

An **illustrative** Argon2id example in PHC string format:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
```

In this template, `m=65536` corresponds to 64 MiB if the library expresses memory in KiB; `t=3` is the time parameter and `p=1` is the parallelism parameter. Those values are **for syntax illustration only**, not an immutable recommended configuration. The `<...>` segments are placeholders representing encoded strings, not valid hash data.

A simple storage schema:

```sql
CREATE TABLE user_credentials (
    user_id         BIGINT PRIMARY KEY,
    password_hash   TEXT NOT NULL,
    password_set_at TIMESTAMP NOT NULL
);
```

The `password_hash` field must store the **exact string returned by the library**, avoiding truncation from column length limits. Never add `plaintext_password` or `encrypted_password` columns for later use. Separate policy and version metadata can exist, but must not alter the hash structure in a custom way.

## 8. The Economics of Guessing: There Is No Universal "Time-to-Crack Number"

Let `K` be the number of candidates an attacker plans to test and `R` be the effective throughput (candidates/second) for **a specific hash record and configuration**. In a simplified model:

```text
T ≈ K / R
```

This is not a real-world time prediction: `R` varies by CPU/GPU or specialized hardware, KDF parameters, memory resources, concurrent tasks, optimizations, and guessing strategies. When multiple records have distinct salts, per-record guessing costs must also be accounted for.

**Purely hypothetical examples** to illustrate the meaning of cost, not hardware benchmarks:

| Hypothetical Condition | K = 100,000 candidates | Meaning |
|---|---:|---|
| 50,000 candidates checked per second | About 2 seconds | When each computation is cheap, a large dictionary can be exhausted rapidly |
| 20 candidates checked per second | About 5,000 seconds (~83 minutes) | Higher per-computation cost reduces how many candidates fit in the same budget |

These figures only illustrate `T = K/R`. **Do not infer** a fixed speed for SHA-256, bcrypt, scrypt, Argon2id, or PBKDF2 from this table. Attackers may have many machines; passwords sit at vastly different positions in guess order; and success can occur long before testing all `K` candidates.

### On the Server, Cost Is Also a Risk Source

A protection helpful for stored hashes can put pressure on online service availability. Suppose each Argon2id verification has `memory_cost = 64 MiB`. If the application allows **64 truly concurrent verifications**, the theoretical memory budget for those computations alone can be roughly:

```text
64 verifications × 64 MiB/verification = 4,096 MiB = 4 GiB
```

This figure excludes application memory, the operating system, buffers, and other overhead. During an attack generating many failed login requests, without early controls and concurrency caps, the service can exhaust its own RAM or CPU.

**The design goal** is to raise offline guessing costs for the adversary while maintaining user experience and load resilience. Measure latency, CPU, RAM, verification throughput, and error rates on real infrastructure, then choose a configuration within an appropriate resource budget.

## 9. Proper Password Storage and Verification Flow

```mermaid
sequenceDiagram
    participant User as User
    participant Auth as Authentication service
    participant PH as Password hashing library
    participant DB as Credential store

    Note over User,DB: Registration or password change
    User->>Auth: Submit password over secure connection
    Auth->>Auth: Enforce password policy
    Auth->>PH: hash(password) with current cost
    PH-->>Auth: Hash string (algorithm, cost, salt, digest)
    Auth->>DB: Store password_hash

    Note over User,DB: Login
    User->>Auth: Submit password
    Auth->>Auth: Early anti-abuse checks
    Auth->>DB: Fetch account's hash string
    DB-->>Auth: password_hash
    Auth->>PH: verify(storedHash, candidatePassword)
    PH-->>Auth: Match or mismatch
    alt Password matches
        Auth->>Auth: Perform MFA/risk/account state checks
        Auth-->>User: Issue session once authentication completes
    else Mismatch
        Auth-->>User: Generic error message
    end
```

Implementation principles:

1. **Hash creation:** use a maintained library to generate salts and package algorithm/parameters. Raw passwords exist in memory only as long as needed—never send them to logs, analytics, queues, or backups.
2. **Verification:** call `verify(candidatePassword, storedHash)`; the library handles the salt and parameters stored in the record. Never generate a new salt and compare two hash strings.
3. **Authentication failures:** public responses should not reveal whether an account exists. A **dummy hash** may be used on some code paths to reduce timing differences, combined with capping total KDF cost.
4. **Anti-abuse:** enforce per-account, per-source, and global rate limits plus concurrent verification limits to reduce credential stuffing, online brute force, and DoS risks.
5. **Additional authentication:** a matching hash only proves the password matched. Issue full sessions only after MFA/passkey/risk checks per application policy.
6. **Password changes:** create a new hash with a fresh salt, revoke or re-evaluate existing sessions, and protect account recovery flows according to the risk model.

### Python Illustration: Fast Hash for Data, Argon2id for Passwords

This snippet distinguishes two **use cases**; never use `hashlib.sha256` to store passwords. The password hashing package is `argon2-cffi`.

```python
import hashlib
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError, VerificationError

# SHA-256: illustrates a fast digest of non-secret content.
data = b"content-to-check"
content_digest = hashlib.sha256(data).hexdigest()
assert len(content_digest) == 64  # 64 hex chars for 256 bits

# Argon2id: password hashing example; parameters are illustrative only.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=64 * 1024,  # KiB unit: 64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

def create_hash(password: str) -> str:
    # A new salt is generated by the library and stored in the hash string.
    return hasher.hash(password)

def verify_hash(password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except VerifyMismatchError:
        return False
    except (InvalidHashError, VerificationError):
        # Real apps must record technical errors with safe telemetry.
        return False

stored_hash = create_hash("illustrative-passphrase")
assert verify_hash("illustrative-passphrase", stored_hash)
assert not verify_hash("wrong-guess", stored_hash)
```

In a real system, never let an illustrative value become a production password. **The Argon2id parameters in the example are not a universal configuration recommendation**; tune them via benchmarks and current library/standards documentation. Integration also requires DB transactions, handling corrupted hashes or unsupported formats, evaluating dummy hash costs, concurrency limits, input validation, and MFA mechanisms.

**Code distinction:** `hashlib.sha256(data)` computes a digest for data tasks; `hasher.hash(password)` creates a **password hashing record** with cost and salt; `hasher.verify(stored_hash, password)` verifies against the exact stored format.

## 10. Upgrading Legacy Hashes and Parameters Over Time

Suppose an application previously stored bcrypt with a low work factor and is now migrating to Argon2id. There is no general way to transform `bcrypt(password)` into an Argon2id hash **equivalent to computing from the password itself** solely by processing the old digest string.

Standard approach:

1. At login, receive the password and identify the legacy storage algorithm/method via reliably managed metadata.
2. Verify using the exact algorithm and parameters that created the old record.
3. If the password is valid, check account status and relevant authentication policies.
4. Use the **newly submitted password** to compute a new hash with the current algorithm/parameters and a fresh salt.
5. Perform a conditional update (e.g., replacing only if `password_hash` has not changed) to avoid overwriting a concurrent password change.
6. For accounts that have not logged in for a long time or hashes too weak to keep supporting, use a **secure password reset** flow.

If a user logs in with a password that has already been compromised, **raising KDF parameters alone does not eliminate account takeover risk**. You must force a password change, review issued sessions, and enforce MFA/passkeys as appropriate.

An old database dump still contains **old hashes with old costs**. Upgrading current system settings does not retroactively make a leaked old dump safer. Treat leaks as security incidents independent of the upgrade plan.

### Compatibility Controls During Migration

- Maintain the ability to accurately read legacy hash versions during a controlled transition window.
- Avoid writing custom algorithm detection based on ad-hoc pattern matching without validation; prefer tested library/adapter mechanisms.
- Do not transform Unicode passwords differently between hash creation and verification; never silently `trim` or truncate.
- When changing algorithms, re-measure costs on real infrastructure and budget for concurrent verifications.
- Plan recovery handling for invalid hashes, and never write sensitive hashes or passwords into operational logs.

## 11. Common Design Mistakes

| Mistake | Why Is It Dangerous? | Remediation |
|---|---|---|
| "SHA-256 is a cryptographic hash, so it's enough for storing passwords." | Fast execution; guessing high-probability passwords remains cheap | Use Argon2id/scrypt/bcrypt/PBKDF2 with sufficient cost |
| "Adding a salt to SHA-256 makes it a slow hash." | Salt prevents precomputation and shared results, **does not raise SHA-256 cost** | Combine unique salts **with a password KDF** |
| "A 256-bit hash means the password has 256 bits of entropy." | Digest length is unrelated to password entropy and guessability | Assess password selection sources and block weak passwords |
| "Slow hashing just means writing a loop of many SHA rounds." | Hard to verify design and lacks properties of standard KDFs, especially memory-hardness | Use vetted, specialized libraries |
| "Always maximizing cost is better." | Can exhaust CPU/RAM, causing DoS and hurting legitimate logins | Benchmark, bound concurrent verifications, choose balanced cost |
| "Any KDF works for passwords." | HKDF and password KDFs have different input assumptions and goals | Select the KDF based on threat model and input entropy |
| "Storing hashes is enough—no need for MFA or API protection." | Valid passwords can still be leaked or guessed online | Pair with MFA/passkeys, anti-abuse, and session management |
| "Rehashing old digests with Argon2id completes migration." | Does not restore password entropy or remove risk from leaked legacy hashes | Rehash after verifying the real password; reset when needed |
| "Salts must be tightly hidden outside the DB." | Confuses salt with pepper; can complicate operations needlessly | Generate random salts and store with hashes; keep any pepper secret separately |

## 12. Practical Scenario: Selecting a Mechanism for a Login System

An online learning platform has 200,000 accounts. The legacy system stores `SHA256(salt || password)` with a per-user salt. The engineering team proposes three options:

- **Option A:** keep SHA-256 and increase salt length from 16 bytes to 32 bytes.
- **Option B:** migrate new records to Argon2id, verify legacy hashes on login, upgrade upon valid login, and provide a password change flow where needed.
- **Option C:** encrypt the existing `password_hash` column with an application-held symmetric key without changing the hash algorithm.

**Evaluation:**

Option **A** keeps the benefit of unique salts but does not address SHA-256's guessing speed. Extending an already sufficiently random salt does not force each trial to consume CPU/RAM like a password KDF.

Option **C** adds a layer of data protection in certain DB-access scenarios where the decryption key is absent. However, if the key is compromised alongside the application or an old hash dump was already stolen, passwords can still be cracked rapidly. DB encryption does not replace password hashing.

Option **B** is the right upgrade direction for password protection. It must be paired with Argon2id benchmarking, KDF resource management, monitoring of remaining legacy hashes, a reset plan for inactive accounts, and verification that all login paths enforce the same anti-abuse policies.

**Operations exercise:** suppose system benchmarks show the new cost uses 64 MiB per verification. Operations wants to allow 128 concurrent verifications on a single instance. KDF memory alone requires roughly **8 GiB** (128 × 64 MiB), before counting processes and the OS. Determine available memory budgets, acceptable latency, concurrency limits, and a plan for login traffic spikes. Do not pick 128 just because a single verification passes.

## 13. Checklist and Self-Check Questions

**Checklist for password storage and verification:**

- [ ] Do not use raw SHA-256, SHA-512, MD5, or HMAC as password hashing records.
- [ ] Use a trusted password hashing library; choose Argon2id when suitable, or scrypt/bcrypt/PBKDF2 based on system constraints.
- [ ] Every hash creation uses a fresh random salt; store full algorithm, version, cost, salt, and digest.
- [ ] Costs are benchmarked on real infrastructure, accounting for RAM/CPU and concurrent verifications.
- [ ] Never write raw passwords, tokens, OTPs, or verbatim hashes to logs/analytics.
- [ ] Logins call the library's `verify` function; perform MFA/risk checks before issuing a full session.
- [ ] Enforce multi-dimensional rate limiting and KDF resource caps, protecting legacy endpoints and password recovery too.
- [ ] Maintain a path to raise costs/switch algorithms upon valid login and a secure reset plan.
- [ ] When a DB breach is suspected, evaluate old dumps and the risk of user password reuse.

**Self-check questions:**

1. Why is SHA-256's collision resistance insufficient to make a password like "123456..." safe?
2. What cost differences separate `SHA256(salt || password)` from per-record salted Argon2id?
3. Why does HKDF not replace Argon2id for password storage?
4. When is PBKDF2 needed instead of Argon2id, and what constraints must be reviewed?
5. If Argon2id `memory_cost` increases, how do the effects differ between offline attacks and the login server?
6. Why does raising the current work factor not protect an already-leaked old DB dump?
7. How does a salt differ from a pepper in role, storage location, and secrecy requirements?

**Conclusion:** Fast hashing is valuable for many cryptographic tasks, yet its high speed becomes a liability when inputs are predictable passwords. For password storage, use a password KDF with tunable cost, unique salts, a self-describing format, and proper verification/upgrade workflows. To protect real accounts, pair storage security with unpredictable passwords, MFA/passkeys, bulk-login defenses, and resource controls.
