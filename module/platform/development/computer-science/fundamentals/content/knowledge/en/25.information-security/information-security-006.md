# Passwords, Salts, Key Derivation Functions, and Secret Management

Suppose a learning platform stores accounts for tens of thousands of students. One day, the login database is copied without authorization. If the table holds plaintext passwords, whoever obtained the dump can read every password immediately and try logging into other services where users reused passwords. If the table holds **hashes produced by a purpose-built password-protection algorithm**, an attacker can still attempt **offline guessing**, yet each guess must pay a deliberate computational cost engineered to slow them down. Achieving that protection requires far more than calling any arbitrary `hash` function.

**Passwords**, **salts**, **password-based key derivation functions (KDFs)**, and **operational secrets** are four related yet non-interchangeable concepts. A password is a user-known authentication factor. A salt is a per-record or per-derivation value that normally **does not need to stay secret**. A KDF transforms input material into a derived value using explicit cost factors and parameters. Operational secrets—**API keys, tokens, encryption keys, DB credentials, signing keys**—require distinct provisioning, storage, permissioning, rotation, and revocation workflows.

This lesson belongs to the **Information Security** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It applies byte representation, probability, algorithms, complexity, API design, persistent storage, operating systems, networks, and databases to practical flows: **registration, login, password resets, key governance, and secrets management for a learning platform**. IDs, tokens, and addresses shown in examples are hypothetical placeholders; never use real passwords or production keys in exercises.

## Learning Objectives

After this lesson, you can:

1. Distinguish **reversible encryption**, **cryptographic hashes**, **MACs**, and **password hashing**.
2. Accurately describe **password table leakage** risks and how offline guessing differs from online login attempts.
3. Explain why every password needs a **unique salt**, why salts are non-secret, and how **pepper** adds a separate protection layer.
4. Understand the roles of **Argon2id, scrypt, PBKDF2, and bcrypt**, including CPU/memory costs, limits, and parameter selection.
5. Distinguish **password hashing for verification** from **KDFs for encryption keys** and **HKDF for high-entropy keying material**.
6. Design storage schemas capturing **algorithm metadata, parameters, salt, and version**, never plaintext passwords.
7. Describe registration, login verification, transparent rehash-on-login, password resets, and concurrency/retry handling.
8. Use **cryptographically secure random generators** and vetted libraries rather than writing custom password-hashing algorithms.
9. Protect **API keys, DB credentials, signing keys, and encryption keys** via least privilege, secret managers, KMS/HSM, rotation, and revocation.
10. Spot secret leaks in logs, source code, CI/CD, runtime environments, backups, and telemetry.
11. Analyze incident scenarios, write security tests, and apply password and secret-lifecycle checklists.

## 1. Threat Model: What Are We Defending Against?

Before choosing algorithms, identify **assets**, **adversaries**, **adversary capabilities**, and **consequences**.

| Scenario | What Adversary Obtains | Direct Risk | Core Defense Layers |
| --- | --- | --- | --- |
| `users` table leaked | Hashes, salts, metadata, emails/IDs | Offline password guessing | Costly password KDF, strong passwords |
| High-rate API probing | Public login endpoint | Brute-force guessing, credential stuffing | Rate limiting, monitoring, MFA/passkeys |
| Source code leaked | Repo or build artifact | Hardcoded API keys, credentials | Never commit secrets, secret scanning, revocation |
| Env vars / logs exposed | Runtime diagnostics | Reusing active tokens/credentials | Least privilege, no secret logging, runtime isolation |
| App server compromised | Process permissions & secrets | Calling API keys, querying DB, stealing pepper | Isolation, least privilege, rotation, detection |
| Lost disk / backup | Stored data & copies | Recovering/decrypting sensitive records | Encryption at rest, key custody, backup policies |
| Refresh/reset token leaked | Usable auth token | Account/session takeover or password reset | High-entropy random tokens, TTL, single-use, TLS |
| Phishing | User types credentials on spoofed site | Account takeover despite strong DB hashes | Phishing-resistant passkeys, MFA, training, detection |

### 1.1. Two Distinct Attack Paths

**Online:** attackers send requests to your API. The server controls attempt limits, per-IP/account throttling, expirations, risk signals, and extra verification steps. Per-guess cost hinges on server-side defenses.

**Offline:** once an attacker obtains a dump of hashes and salts, they test candidate passwords locally on hardware they control—**bypassing all API rate limits**. Online throttling alone therefore never replaces strong password hashing.

### 1.2. Which Asset Loss Is Catastrophic?

Storing **plaintext passwords** leaks user passwords outright. Storing **properly salted slow hashes** can still yield weak passwords under sufficient cracking resources. A leaked **signing key** lets attackers mint forged tokens/signatures within scope. A leaked **API key** holding write access to grades carries vastly higher impact than a read-only stats key.

Prioritize protections by **privilege granted, reusability, lifetime, and blast radius**, not merely string length.

### 1.3. Password Hashing Does Not Protect Every Layer

If a login server is compromised while handling login requests, malware inside the process captures **plaintext passwords before hashing**. Proper hashing mainly mitigates **credential-store database leaks**—never replacing application security, TLS, or runtime isolation.

## 2. Distinguishing Encryption, Hashing, MACs, and Password Hashing

| Mechanism | Primary Inputs | Designed to Recover Input? | Goal |
| --- | --- | --- | --- |
| **Encryption** | Plaintext + key | Yes, with matching decryption key | Content confidentiality |
| **Cryptographic hash** | Message/bytes | No designed inverse operation | Fingerprints / context-bound integrity |
| **HMAC / MAC** | Message + secret key | Does not decrypt message | Keyed integrity and source authentication |
| **Password hashing / KDF** | Password + salt + cost params | One-way by design; verify by re-running candidates | Make password guessing computationally costly |

### 2.1. Never Store Login Passwords with Reversible Encryption

If an app only asks "did the user enter the right password?", it never needs to recover the original string. Encrypting `Encrypt(password, key)` and decrypting during login puts **every user's password at immediate risk if the decryption key leaks**.

For login authentication, store a **one-way password verifier** and run **verify** against candidate inputs.

### 2.2. SHA-256 Is Sound, Yet Wrong Alone for Passwords

```python
# DO NOT use to store user passwords:
import hashlib

password = "example-only"
digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
print(digest)
```

SHA-256 excels at many integrity tasks, yet runs **extremely fast**, letting attackers test vast candidate volumes against leaked hashes. Switching to SHA-512 or looping hashes arbitrarily still cannot substitute for a vetted password KDF.

### 2.3. "Non-Invertible" Does Not Mean "Unguessable"

Someone holding a SHA-256 hash of `"123456"` does not mathematically invert SHA-256. They simply hash `"123456"` and compare digests. That is **password guessing**, and password KDFs intentionally make **each trial expensive**.

### 2.4. High-Entropy Random Tokens Differ from User Passwords

A one-time **high-entropy random token** is nothing like a human-chosen password. Servers may store a fast **cryptographic digest** of a sufficiently long CSPRNG token for lookup comparison because brute-forcing the full random space is infeasible. Avoid applying slow expensive KDFs unnecessarily where entropy and threat models differ.

## 3. Password Entropy, Length, and Guessability

**Entropy** quantifies uncertainty of a random variable under a probability distribution. For human-selected passwords, real entropy depends on **how users pick them**, never merely character count and allowed character classes.

### 3.1. Uniform Random Model

Drawing strings of length `L` independently and uniformly from an alphabet of size `A` spans:

\[
N=A^L,\qquad H=\log_2(N)=L\log_2(A)\ \text{bits}.
\]

With `A=10` digits and `L=6`, there are \(10^6\) strings. Yet humans **do not sample uniformly**; birthdays and common sequences make targeted guessing vastly faster.

### 3.2. Long Random Passwords and Passphrases Help

Long unpredictable passphrases or password-manager-generated strings outperform short passwords tweaked with predictable substitutions. Password managers enable unique, high-entropy passwords per service.

### 3.3. KDFs Cannot Inject Entropy into Weak Passwords

If a password sits inside a small dictionary of popular choices, KDFs never turn it into **an intrinsically unguessable secret**. They **raise per-guess work**, without making the underlying input distribution random.

### 3.4. Password Reuse Is an Independent Risk

Even if Service A hashes with a strong KDF, if users reuse the same password on Service B which leaked plaintext, attackers stuff credentials online at A. Pair **unique passwords, login monitoring, MFA/passkeys, and credential-stuffing defenses**.

## 4. Salts: Why Unique Per-Record Values Matter

A **salt** is an input combined with the password in a password KDF. Salts should be **unique per password record / hash generation**, created with a **CSPRNG** at library-recommended length.

### 4.1. Same Password + Different Salts = Different Hashes

```text
User A: password="secret-example" + salt_A → KDF → digest_A
User B: password="secret-example" + salt_B → KDF → digest_B

salt_A ≠ salt_B
→ digest_A and digest_B normally differ by design.
```

Thus someone inspecting a leaked table cannot simply compare two hashes to spot **users sharing the same password** when unique per-record salts are used properly.

### 4.2. Salts Defeat Shared Precomputed Lookup Tables

Under an **unsalted** fast hash, attackers build one lookup/rainbow table reusable across every user and system. Unique salts force **separate per-salt guessing work**, nullifying shared precomputed tables.

Salts **do not strengthen weak passwords**; an attacker holding the known salt still guesses weak passwords easily against that single record.

### 4.3. Must Salts Stay Secret?

**No.** Salts are routinely stored **alongside the encoded hash** in the database. Password KDF security never relies on hiding the salt from attackers.

Do not confuse salt with **pepper**, which is a secret if used.

### 4.4. Salts Should Be Unique, Not Identity-Derived

Using `email` or `user_id` as a salt makes salts predictable, brittle across identifier changes, reusable across external breaches, and error-prone.

Simply let your password hashing library generate a **fresh random salt per hash call**.

### 4.5. How Many Salt Bytes?

Exact defaults depend on algorithm and library, though **at least 128 bits (16 bytes) of CSPRNG salt** is standard for modern password KDFs. Accept library-recommended defaults rather than truncating salts manually.

### 4.6. Python: Generating Salts Safely

```python
import secrets

salt = secrets.token_bytes(16)
print("Salt size:", len(salt))  # 16
```

Never call `random.random()`, system time, PIDs, or simulation PRNGs for salts, password reset tokens, or keys. In Python, `secrets` provides OS-backed cryptographic randomness.

## 5. Peppers: Optional Extra Secrecy, Not Salts

A **pepper** is a server-side secret combined during password protection, stored **outside the hash database**.

### 5.1. Comparison

| Property | Salt | Pepper |
| --- | --- | --- |
| Secret? | No | Yes |
| Per user/record? | Yes, unique per hash | Usually shared per app/region/policy |
| Storage location | Stored alongside hash metadata | Secret manager, KMS/HSM, or protected runtime |
| Purpose | Prevent cross-user table reuse and equality leaks | Extra defense layer if only DB dumps leak |
| If lost | Still verifiable if saved with hash | Dependent hashes may fail verification |
| If leaked | Normal security model unaffected | Requires dedicated rotation and response plan |

### 5.2. Peppers Never Replace Strong KDFs

Combining fast SHA-256 with a shared pepper still crumbles if both DB and pepper leak together. Peppers add **defense in depth**, never an excuse to skip tuned Argon2id/scrypt/PBKDF2.

### 5.3. Integrate Peppers Cleanly

Where used, integrate peppers via vetted constructions—for instance applying **HMAC** over a KDF-derived output using a separately managed secret key with **pepper version tracking**—never ambiguous `password + pepper` string concatenation.

### 5.4. Operational Trade-Offs

Losing a pepper with no backup renders affected hashes **unverifiable**, forcing password resets. If a pepper leaks, you cannot "recompute hashes directly with a new pepper" without plaintext passwords—unless structured as an outer reversible/HMAC wrapper you can unwrap or re-key under controlled transition. Plan rotation upfront.

### 5.5. When Is a Pepper Unnecessary?

Systems running well-tuned modern password KDFs may **skip peppers** if KMS custody, backup, and rotation complexity outweigh benefits under their threat model. Never add a "pepper" while storing it inside the same DB or committing it to git.

## 6. Why Password KDFs Must Be Deliberately Expensive

General hashes optimize speed; **password KDFs** enforce an explicit **work factor** raising per-guess cost.

### 6.1. Deliberate Compute Cost

Suppose conceptually an attacker tests `g` candidates/second on some rig. Testing `n` candidates takes roughly:

\[
T\approx\frac{n}{g}.
\]

Requiring heavier CPU and memory lowers `g` per fixed hardware budget. Real defense margins still depend on algorithm, custom hardware economics, password entropy, and parameter settings—**never promise "safe for exactly N years"** from back-of-the-envelope math alone.

### 6.2. CPU-Hard vs. Memory-Hard

- **PBKDF2** iterates HMAC many times, dominated by CPU cost.
- **scrypt** increases both memory footprint and CPU cost via `N, r, p`.
- **Argon2id** tunes memory size, iteration count, and parallelism deliberately.

**Memory-hard** designs make massively parallel hardware cracking costlier because each concurrent guess demands non-trivial RAM and memory bandwidth—though not immune to custom ASICs or GPUs.

### 6.3. Defender Costs Rise Too

Login servers execute the KDF on every verification. Overly heavy settings cause:

- Sluggish legitimate logins.
- High concurrency exhausting CPU/RAM.
- **Login-induced DoS** triggered by flooding verify endpoints without guessing passwords.

Parameter tuning balances **offline resistance against server latency, capacity, and DoS limits**, paired with rate limits and concurrency caps.

## 7. Choosing the Right Password Algorithm

| Algorithm | Key Characteristics | When to Consider | Things to Remember |
| --- | --- | --- | --- |
| **Argon2id** | Tunable memory, time, parallelism; memory-hard hybrid | Strong modern default where supported | Tune parameters per environment; store encoded hash |
| **scrypt** | Memory + CPU cost (`N, r, p`) | When memory-hard KDF is desired and available | Memory × concurrency adds up rapidly |
| **PBKDF2-HMAC** | Iterated PRF/HMAC; widely available | Compliance mandates or environments lacking Argon2/scrypt | Iteration counts must meet current standards (never tiny counts) |
| **bcrypt** | Mature password hash with cost factor | Legacy systems or compatibility needs | 72-byte input limits and library variant quirks |
| **Raw MD5 / SHA-1 / SHA-256** | General fast hashes | Never alone for passwords | Permits massive offline cracking speeds |

### 7.1. Stick to Vetted Algorithms

Never invent "stronger hashing" via `SHA256(SHA256(password + salt))`, 100 XOR loops, or custom byte shuffling. Cryptographic security demands **formal cryptanalysis and open peer review**, not complicated-looking code.

### 7.2. Update Parameters Over Time

No single parameter tuple stays optimal forever across hardware generations. Follow current security guidance, benchmark on production hardware targeting healthy p95/p99 latencies, and embed parameters per record for smooth upgrades.

### 7.3. Library Defaults vs. Product Commitments

Libraries can change default parameters across releases. Always record **algorithm and parameters inside encoded hash strings** so past records still verify reliably after upgrades.

### 7.4. Never Benchmark Only on a Developer Laptop

Dev machines differ wildly from production containers. Measure **concurrent verifications**, peak logins, credential stuffing waves, retries, and container RAM limits.

## 8. Argon2id: Memory, Time, and Parallelism

**Argon2id** blends data-independent and data-dependent memory accesses to resist both side-channel and memory-tradeoff attacks. Where maintained libraries exist, it is commonly preferred for new password-hashing deployments.

### 8.1. Key Parameters

- **Memory cost:** working RAM required (frequently specified in KiB).
- **Time cost:** iteration passes through memory (not directly a wall-clock millisecond count).
- **Parallelism:** concurrent execution lanes impacting resource scheduling.
- **Salt:** unique random per-hash salt.
- **Output length:** derived hash length.
- **Algorithm version:** ensures accurate verification and upgrade paths.

### 8.2. Encoded Hash Format Example

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<hash_encoded>
```

This is an **illustrative format string**, not a real verifiable hash, and sample numbers here do **not prescribe universal production settings**.

### 8.3. Store Full Metadata with Each Hash

Standard encoded formats package **algorithm ID, version, parameters, salt, and digest** together—enabling legacy accounts to verify cleanly even after registration defaults tighten.

### 8.4. Never Implement Argon2 Core Yourself

Correct implementations require strict byte framing, block fills, compression functions, and memory discipline. Call **vetted library APIs**, never custom primitives.

## 9. scrypt: Memory-Intensive Key Derivation

**scrypt** raises memory and compute cost per guess to impede parallel cracking.

### 9.1. Standard Parameters

- `N` (or `n`): primary cost parameter, normally a **power of two > 1**.
- `r`: block size factor.
- `p`: parallelization factor.
- `dklen`: derived byte output length.
- `salt`: unique per-record random bytes.

### 9.2. Memory Budgeting Matters

Main working memory approximates:

\[
M \approx 128 \cdot r \cdot N\ \text{bytes},
\]

excluding auxiliary structs and parallelism multipliers.

For `N=2^{14}` and `r=8`, primary RAM sits around **16 MiB** per call. Running 100 concurrent verifications consumes ~1.6 GiB—demanding **concurrency limits and production sizing**.

### 9.3. Evaluate All Parameters Together

A high `N` paired with mismatched `r`, `p`, or memory caps behaves unexpectedly. Inspect **all parameters, hardware, and library constraints** together.

### 9.4. scrypt Cannot Rescue Trivial Passwords

Common dictionary words remain guessable eventually. scrypt slows per-guess throughput dramatically relative to fast hashes, without making common passwords rare.

## 10. PBKDF2: Iterated HMAC and Its Scope

**Password-Based Key Derivation Function 2 (PBKDF2)** repeatedly applies a **pseudorandom function** (typically HMAC) with a salt to stretch password inputs.

### 10.1. Standard-Library Python Example

```python
import hashlib
import secrets

salt = secrets.token_bytes(16)
password = "demo-only-not-a-real-password".encode("utf-8")

# Iteration count illustrates API usage only;
# pick production iterations per current policy and hardware benchmarks.
iterations = 600_000
derived = hashlib.pbkdf2_hmac(
    "sha256",
    password,
    salt,
    iterations,
    dklen=32,
)
print(len(derived))  # 32
```

Outputs depend on **password, salt, PRF, iterations, and `dklen`**. Store parameters alongside salts rather than assuming future code retains the same constants.

### 10.2. Why High Iteration Counts?

Higher iteration counts raise CPU cost for both defenders and offline attackers. Systems mandated to use PBKDF2 for compliance/compatibility must update iteration floors per current guidance. **600,000 here is illustrative, not a universal production rule.**

### 10.3. PBKDF2 vs. Memory-Hard KDFs

PBKDF2 uses minimal RAM compared to tuned Argon2id/scrypt, simplifying deployment in constrained runtimes while giving parallel cracking hardware more room to optimize.

### 10.4. HMAC Is a Building Block, Not "Password = Single MAC"

Running one `HMAC` pass on a password does not replicate PBKDF2's tunable work factor.

## 11. bcrypt and Its Input Limits

**bcrypt** is a long-standing adaptive password hash still common in older databases requiring **safe verification and staged upgrades**.

### 11.1. The 72-Byte Input Cap

Classic bcrypt implementations process **at most 72 bytes**, silently truncating beyond 72 bytes or raising errors depending on version. Remember **72 UTF-8 bytes is fewer than 72 multi-byte Unicode characters**.

Never silently truncate passwords at byte 72 as an invisible rule—two distinct long passphrases sharing the first 72 bytes would authenticate interchangeably.

### 11.2. Variant Prefixes and Version Markers

Legacy bcrypt hashes encode version prefixes, salts, and cost (`$2a$`, `$2b$`, `$2y$`). Preserve stored prefixes for authentic library verification rather than string-rewriting prefixes in DBs.

### 11.3. Avoid Ad-Hoc Pre-Hashing

Some legacy workarounds hash passwords before passing digests to bcrypt. **Avoid informal binary digest passing** that can collide with null-byte termination quirks or library updates; if migrating legacy pre-hashed bcrypt records, follow **documented versioned specs** backed by test vectors.

### 11.4. Migrating Away from bcrypt

Keep legacy bcrypt verification intact, then on successful login **rehash the verified plaintext password** with Argon2id via concurrency-safe DB updates. You cannot transform an old bcrypt hash directly into Argon2id without the user's plaintext input.

## 12. Key Derivation for Encryption vs. Password Verification

Password KDFs can also derive symmetric encryption keys from a **user passphrase**—e.g., for user-decrypted private exports—yet the two problems differ sharply:

| Goal | What Must Be Stored | Behavior When User Forgets Password |
| --- | --- | --- |
| **Login verification** | Password hash + salt + algorithm/params | Reset password; no plaintext recovery needed |
| **Passphrase file encryption** | Salt, KDF params, ciphertext + nonce/tag | Without a recovery key, resetting passphrase **cannot decrypt old files** |
| **Subkeys from high-entropy master key** | Protected master key + context `info` | Governed by key distribution/rotation policy |

### 12.1. Authenticated Encryption Needs Framing Too

When deriving encryption keys from passphrases for **AEAD**, pair KDF metadata with proper **nonces/IVs, authentication tags, format versions, and ciphertext framing**. **KDFs never encrypt data by themselves.**

### 12.2. HKDF Does Not Replace Password KDFs

**HKDF** (HMAC-based Extract-and-Expand KDF) derives subkeys from **high-entropy keying material** with clean `info` context separation.

Never feed weak human passwords like `"matkhau123"` directly into HKDF—**HKDF lacks deliberate CPU/memory slowdown** required to resist offline guessing.

### 12.3. Domain Separation

From one high-entropy master key, derive distinct purpose-bound keys:

```text
master key
   ├─ KDF(info="encrypt-course-attachments") → key A
   ├─ KDF(info="sign-internal-messages")      → key B
   └─ KDF(info="encrypt-backups")             → key C
```

Label strings here illustrate conceptual separation; real systems formalize algorithm suites and key usages cleanly.

### 12.4. Not Every Key Should Derive from a Password

AES data keys, HMAC secrets, and session tokens normally come straight from **CSPRNGs** unless passphrase wrapping is specifically required. Never derive keys from timestamps, user IDs, emails, or default passwords.

## 13. Storing Password Hashes: Format, Parameters, and Metadata

Apps must store enough context to **reproduce exact verification logic** years later.

### 13.1. Complete Logical Record

```text
algorithm/version: Argon2id
memory/time/parallelism: parameters used at creation
salt: per-record unique random value
derived hash: encoded digest output
password_updated_at: timestamp of last password change
pepper_id: version reference if pepper is used
```

Well-designed PHC strings bundle algorithm, version, parameters, salt, and digest cleanly into one text field rather than scattering brittle custom columns.

### 13.2. Example Account Credential Schema

```sql
CREATE TABLE account_credentials (
    account_id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    password_changed_at TIMESTAMPTZ NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1
);
```

Notice zero `plaintext_password` or `reversible_password` columns exist. Size `password_hash` generously for encoded parameter strings.

### 13.3. Protect the Credential Table Too

Even strong password hashes remain **sensitive data**. Restrict DB reads, keep hashes out of logs, analytics, and exports, encrypt backups, and monitor queries—leaked hashes still fuel offline attacks.

### 13.4. Never Return Password Hashes in JWTs or API Responses

Password hashes never belong on clients; exposing them enables offline cracking and leaks algorithm/update metadata.

### 13.5. Storing Parameters Enables Seamless Upgrades

Account A created in 2024 with legacy parameters and Account B created in 2026 with tightened settings both **verify accurately** from self-describing encoded hashes, upgrading A smoothly upon next login.

## 14. Registration Flow: Hash at the Right Boundary

Basic registration workflow:

```mermaid
sequenceDiagram
    participant U as Registrant
    participant API as API over TLS
    participant PW as Password service
    participant DB as Credential DB
    U->>API: Register with password
    API->>API: Validate password policy & rate limits
    API->>PW: Hash password with fresh salt & KDF policy
    PW-->>API: Encoded password hash
    API->>DB: Transaction creating account + password_hash
    DB-->>API: Commit or unique constraint error
    API-->>U: Contracted registration outcome
```

### 14.1. Where Does Plaintext Briefly Exist?

During registration and login verification, the validating server inevitably **receives the candidate password in memory**. Guard traffic with TLS, scrub request bodies from logs, lock down debug/crash dumps, and minimize plaintext lifetime in memory where feasible.

Avoid promising "guaranteed complete memory wiping" in garbage-collected runtimes where immutable string copies may linger briefly.

### 14.2. Validate Policy Before Running Heavy KDFs

Enforce **length bounds and payload size limits** before triggering costly KDF allocations so a single huge string cannot trigger memory/CPU exhaustion. Document length limits explicitly rather than silently truncating.

### 14.3. Duplicate Accounts and Transactions

When concurrent signups claim the same email/username, DB **unique constraints and transactions** settle ownership atomically—never rely on a `SELECT exists` check-then-insert race.

### 14.4. Never Return Hashes Over the Wire

Registration responses return account status only—never encoded hashes, salts, peppers, or debug traces.

## 15. Login Flow: Verify Instead of Decrypting

Core login workflow:

```mermaid
sequenceDiagram
    participant U as Client
    participant API as Auth API
    participant DB as Credential DB
    participant KDF as Password verifier
    U->>API: Username + password over TLS
    API->>DB: Fetch encoded password hash for account
    DB-->>API: Hash + metadata (if found)
    API->>KDF: Verify candidate against stored hash
    KDF-->>API: match or mismatch/error
    API->>API: Risk policy, MFA/passkey if required
    API-->>U: Generic result + auth session if permitted
```

### 15.1. Verify Through Maintained Library APIs

Libraries read **embedded salts and parameters**, run the KDF, and compare outputs cleanly.

Never compare secret digests with naive early-exit string equality prone to timing leaks; rely on library verifiers or constant-time byte comparisons over bounded lengths.

### 15.2. Handling Non-Existent Users

Returning instantly for unknown emails while running costly KDFs for existing emails creates timing side channels aiding **user enumeration**. Mitigate with **dummy hash verification**, consistent response wording, and rate limits.

Remember dummy hashing reduces coarse timing gaps without eliminating all side channels, and must stay bounded against login-DoS. Always measure behavior empirically.

Pair account lookups strictly with **parameterized queries** and authorization rules—strong password hashing never saves string-concatenated SQL from **SQL injection**.

### 15.3. Never Tell Strangers "Email Exists, Wrong Password"

Returning a uniform **"Invalid credentials"** avoids confirming account existence relative to split messages, paired with clean UX, protected resets, and abuse monitoring.

### 15.4. Valid Password Still Has Preconditions

Matching passwords never suffice alone if an account is locked, unverified, awaiting MFA, revoked, or flagged by risk rules. Never mint sessions solely on `match=true` without enforcing **account status policies**.

### 15.5. Password Verification Differs from Session Tokens

Post-login systems issue **sessions/tokens** so users don't resend passwords repeatedly. Sessions/tokens carry separate **entropy, signing/keys, TTL, cookie, revocation, and replay requirements**—never use password hashes as bearer tokens.

## 16. Python Example: Argon2id with a Dedicated Library

This snippet uses **`argon2-cffi`** (installed from trusted sources and version-pinned). It illustrates **API usage**, not a full production auth service.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


# PasswordHasher defaults to Argon2id in modern versions;
# in production explicitly confirm algorithm variant and parameter policies
# for your deployed library version.
hasher = PasswordHasher()

password = "example-only-long-password"
encoded_hash = hasher.hash(password)

# Store encoded_hash in password_hash column (never print in production logs).
assert hasher.verify(encoded_hash, password)

try:
    hasher.verify(encoded_hash, "an-incorrect-password")
except VerifyMismatchError:
    print("Invalid credentials")

# After valid verification, check whether parameters warrant upgrading.
if hasher.check_needs_rehash(encoded_hash):
    upgraded_hash = hasher.hash(password)
    # Apply a conditional DB update to avoid overwriting a concurrent
    # password change; never issue an unconditional overwrite.
```

### 16.1. The Library Handles Salts and Encoded Framing

Sound libraries auto-generate CSPRNG salts, encode algorithm/version/parameters cleanly, and provide matching `verify()`—saving engineers from manual `salt + password` concatenation or byte formatting bugs.

### 16.2. Wrong Password vs. Corrupted Hash Errors

Beyond `VerifyMismatchError`, libraries raise exceptions on **malformed hashes, invalid params, OOM, or corrupted records**. In production:

- Deny access whenever verification fails for any reason.
- Never return internal stack traces or hash errors to clients.
- Emit sanitized operational alerts/logs.
- Define recovery flows rather than treating corrupt hashes as valid.

### 16.3. Never Log Encoded Hashes

Although not plaintext, `encoded_hash` still fuels **offline cracking** if leaked. Keep hashes out of logs, analytics, crash trackers, and API responses.

### 16.4. Why Rehash Only After Successful Login Verification?

Generating an upgraded hash requires the **verified plaintext password**—you cannot convert an old one-way KDF digest directly into a stronger hash without knowing the underlying password.

### 16.5. Rehash Is Not a User Password Change

Rehashing preserves the user's existing password under stronger KDF settings. Distinguish **`password_changed_at`** (user rotated secret) from **`hash_rehashed_at`** (internal verifier upgrade) for clean audits.

## 17. Python Example: scrypt, Salts, and Safe Comparison

This standard-library demo shows explicit parameter persistence and comparison. In production, prefer high-level libraries using **standard PHC encoded strings and built-in upgrade checks** over custom JSON wrappers.

```python
import base64
import binascii
import hashlib
import hmac
import secrets


def encode_password_for_demo(password: str) -> dict:
    salt = secrets.token_bytes(16)
    n, r, p = 2**14, 8, 1
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return {
        "algorithm": "scrypt",
        "n": n,
        "r": r,
        "p": p,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "digest_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_password_for_demo(password: str, record: dict) -> bool:
    # This demo enforces fixed policy params; never let untrusted records dictate
    # arbitrary n/r/p or maxmem during verify to avoid resource exhaustion.
    if (
        record.get("algorithm") != "scrypt"
        or (record.get("n"), record.get("r"), record.get("p"))
        != (2**14, 8, 1)
    ):
        return False
    try:
        salt = base64.b64decode(record["salt_b64"], validate=True)
        expected = base64.b64decode(
            record["digest_b64"],
            validate=True,
        )
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=2**14,
            r=8,
            p=1,
            dklen=32,
            maxmem=64 * 1024 * 1024,
        )
    except (KeyError, ValueError, TypeError, binascii.Error):
        return False
    return hmac.compare_digest(actual, expected)


stored = encode_password_for_demo("demo-only-long-password")
assert verify_password_for_demo("demo-only-long-password", stored)
assert not verify_password_for_demo("wrong", stored)
```

### 17.1. What This Example Demonstrates

- CSPRNG `salt` generation.
- Purpose-built `scrypt` KDF instead of one-shot SHA-256.
- Persisting **algorithm, parameters, salt, and digest**.
- Consistent UTF-8 encoding across write and verify paths.
- Constant-time `hmac.compare_digest` over fixed-length digests.
- Validating stored cost parameters against policy ceilings.

### 17.2. Important Limitations

This is **not** a complete auth API—missing rate limits, DB lookups, transactions, resets, secret managers, MFA, concurrency caps, and full error handling. Sample `scrypt` parameters are illustrative rather than permanent universal production defaults.

On memory/system errors during verify, never silently downgrade cost parameters—**fail closed**, report ops errors, and size capacity properly.

### 17.3. Never Treat Unverified Records as Unbounded Resource Config

Always validate stored `(n, r, p)` against allowed policy bounds so tampered records cannot trigger massive RAM allocations.

### 17.4. Never Stringify Raw Bytes Naively

Derived outputs and salts are **byte strings**. Serialize explicitly with Base64, hex, or PHC format rather than calling `str(bytes)`.

## 18. Encoding, Byte Representation, and Comparison Gotchas

Tiny representation bugs break password verification cleanly:

```text
password (user string)
    ↓ defined character / Unicode policy
UTF-8 bytes
    ↓ password KDF + salt + parameters
digest bytes
    ↓ encode (base64 / PHC format)
stored text
```

### 18.1. Hex and Base64 Are Display Encodings Only

Differently encoded strings can represent the **exact same bytes**. Neither hides secrets.

### 18.2. Whitespace and Unicode Normalization

Calling `.strip()` or `.lower()` silently mutates passphrases like `"  Long secret  "`. Different Unicode normalization forms (NFC vs. NFD) also yield distinct UTF-8 bytes for visually identical characters.

### 18.3. Consistent Byte-Conversion Policy

Document explicitly:

- Are passwords kept verbatim or Unicode-normalized under a strict standard?
- Do **both registration and login** apply identical byte conversion?
- How are over-limit lengths rejected?
- How do legacy accounts migrate safely?

Never alter byte-normalization silently and lock out existing users.

### 18.4. Constant-Time Comparison Does Not Eliminate All Timing Leaks

`hmac.compare_digest` guards the byte comparison step, yet total API latency still reflects **DB lookups, caches, KDF execution, branches, rate limiters, and networks**. Protect the full flow against enumeration and resource abuse.

## 19. Upgrading Hashes Over Time and Legacy Migration

Long-lived systems accumulate mixed generations:

```text
2019: legacy-cost bcrypt
2023: legacy PBKDF2 library
2026: current-policy Argon2id
```

Dates are illustrative product histories only.

### 19.1. Dispatch Verification by Stored Hash Metadata

Inspect each account's encoded hash to verify under its historical algorithm while **minting all new/reset accounts solely with current standards**.

### 19.2. Rehash-on-Login

```text
1. User submits password over TLS.
2. Load current encoded hash.
3. Verify against hash's stored algorithm/parameters.
4. If invalid: reject per policy.
5. If valid and hash is below current policy:
      compute new Argon2id hash with fresh salt and current policy.
      perform conditional DB update to prevent races.
6. Proceed to MFA/session rules and respond.
```

### 19.3. Concurrent Password-Change Race Conditions

Suppose:

```text
Login A reads legacy hash H1, verifies cleanly.
User resets password concurrently: DB writes H2.
Login A finishes computing upgraded Argon2id H3 from H1.
```

An unconditional `UPDATE` lets A overwrite **new reset password `H2` with stale `H3`**! Always enforce **compare-and-swap / optimistic version checks** (`WHERE password_hash = old_hash` or `credential_version = old_version`), skipping rehash if modified concurrently.

### 19.4. Dormant Accounts That Never Log In

Rehash-on-login upgrades active accounts only. For dormant accounts carrying weak legacy hashes, enforce **mandatory reset on next login**, notify users, or retire legacy verifiers on a risk schedule—you cannot rehash without plaintext.

### 19.5. Never Store Weak and Strong Hashes Side by Side

Keeping a legacy fast hash alongside Argon2id for "compatibility" hands attackers the weak target if DB dumps leak. Migrate cleanly to one strong verifier.

### 19.6. When Should Password Resets Be Forced?

Force resets when weak legacy hashes leak, peppers/keys breach, credentials appear in breaches, or account compromise occurs—driven by **concrete risk events and standards**, rather than arbitrary calendar rotation rules.

## 20. Secure Yet Usable Password Policies

Effective policies encourage **hard-to-guess, easy-to-manage secrets** rather than frustrating rules users game predictably.

### 20.1. Favor Length and Uniqueness

Support long passphrases, Unicode, spaces, and password-manager pasting with **sane upper byte caps** (rejected visibly rather than truncated silently).

### 20.2. Avoid Mechanical Composition Rules

Mandating "1 uppercase, 1 digit, 1 symbol" pushes users toward predictable patterns like `Password1!`. Structural rules never guarantee high entropy.

### 20.3. Screen Common and Breached Passwords

Check new/changed passwords against common-password lists or breached-credential services using privacy-preserving protocols (e.g., k-anonymity range queries)—**never ship plaintext passwords to untrusted external strength checkers**.

### 20.4. Block Passwords Matching Usernames or Public Context

Reject trivial variants of usernames, emails, and school names where policy supports checks, knowing exclusion lists alone don't stop broader brute force.

### 20.5. Password Managers, Passkeys, and MFA

Password managers generate unique strong passwords and enforce origin autofill; **passkeys/WebAuthn** eliminate shared secrets and add phishing resistance; **MFA** adds independent factors. Even with passkeys, keep **recovery flows and session tokens** hardened.

## 21. Online Login Defenses and KDF DoS Risks

Because every verification consumes non-trivial CPU and RAM, login endpoints become resource-exhaustion targets.

### 21.1. Layered Controls

- Multi-dimensional throttling by account, IP, subnet, and risk signals (accounting for NAT).
- Concurrency caps on parallel password KDF executions.
- Pre-KDF validation of payload and max password byte sizes.
- Controlled backoff/cooldowns on repeated failures.
- Credential-stuffing and anomalous-login detection.
- Risk-based MFA and passkeys.
- Avoid permanent hard account lockouts trivial for attackers to abuse as **denial of service against legitimate users**.

### 21.2. Enforce Rate Limits Centrally, Not Per-Process

Multi-instance APIs storing attempt counters **only in process-local RAM** multiply effective limits by replica count. Share rate-limit state cleanly and define fail-safe behavior if the limiter store degrades.

### 21.3. Offline Cracking Bypasses API Rate Limits

DB leaks let attackers crack locally off-network with zero API throttling. Pair **strong password KDFs with online abuse controls**.

### 21.4. Never Scale KDF Cost Blindly to Extremes

Setting multi-second, multi-gigabyte login hashes causes self-DoS. Pick **operationally sustainable costs** reviewed periodically as hardware evolves.

### 21.5. Error Responses and Logs Must Never Leak Passwords

Log **internal account ID, timestamp, outcome, permitted request source, and risk indicators**—never passwords, reset tokens, `Authorization` headers, or password hashes.

## 22. Password Resets: A Separate Security-Critical Protocol

When users forget passwords, systems **never decrypt old hashes**. They verify an authorized recovery channel and mint a **new password**.

### 22.1. Password Reset Sequence

```mermaid
sequenceDiagram
    participant U as User
    participant API as Auth API
    participant DB as Reset token store
    participant M as Delivery channel
    U->>API: Request reset for account
    API->>API: Rate limit, anti-enumeration response
    API->>DB: Store hash of random token + expiry/purpose
    API->>M: Send reset link over configured channel
    M-->>U: Link carrying token
    U->>API: Submit token + new password
    API->>DB: Validate token hash, expiry, purpose, unused
    API->>API: Hash new password with fresh salt
    API->>DB: Transaction updating password & consuming token
    API-->>U: Confirm result & handle active sessions per policy
```

### 22.2. Reset Tokens Must Be Unpredictable

Example:

```python
import secrets

reset_token = secrets.token_urlsafe(32)
# 32 random bytes from CSPRNG encoded URL-safe for delivery.
```

Enforce **high entropy**, short expirations, explicit `purpose` binding, and **single-use consumption**. Never mint tokens from timestamps, emails, sequential IDs, or plain hashes of user IDs.

### 22.3. Store Reset Tokens as Digests

Because reset tokens carry high random entropy, store **cryptographic digests (e.g., SHA-256)** in the DB instead of raw bearer tokens. High token randomness justifies fast hashing here—**never reuse this reasoning for low-entropy human passwords**.

### 22.4. Consume Reset Tokens Atomically

Two concurrent submissions carrying the identical token must race safely via **atomic single-consume transactions** (`UPDATE ... WHERE used_at IS NULL`) so at most one succeeds.

Handle network retries thoughtfully without letting duplicate requests accidentally reset passwords twice or break idempotency guarantees.

### 22.5. Prevent Account Enumeration on Reset Forms

Return uniform public messages like **"If a matching account exists, instructions have been sent,"** paired with email rate limits and anti-spam monitoring.

### 22.6. Watch URL Token Leakage Risks

URL tokens can slip into **browser histories, third-party analytics, `Referer` headers, screenshots, or proxy logs**. Strip third-party scripts on reset pages, enforce strict `Referrer-Policy`, and omit tokens from logs.

### 22.7. Handle Existing Sessions After Reset

Based on risk policy, password changes revoke active sessions and refresh tokens or force re-auth. During suspected compromises, never update only the password hash while leaving hijacked sessions active.

### 22.8. Recovery Is a First-Class Auth Boundary

Weak recovery (guessable security questions, hijacked recovery mail, non-expiring tokens) undermines every Argon2id hash. **Threat-model recovery identically to primary authentication.**

## 23. Secrets Beyond User Passwords

Not every secret should be hashed and verified like a human login password.

| Secret Type | Example Purpose | General Protection Pattern |
| --- | --- | --- |
| **Account password** | Authenticate end users at login | Salted password KDF, policy, MFA |
| **DB service password** | Authenticate app connections to DB | Secret manager, least privilege, rotation |
| **Partner API key** | Call payment/email providers | Secret manager, narrow scopes, expiry |
| **Access token** | Short-lived API authorization | Protect bearer transport, TTL, audience/scope |
| **Refresh token** | Mint fresh access tokens | Secure custody, revocation, rotation + reuse detection |
| **Private signing key** | Sign JWTs, messages, or artifacts | KMS/HSM where suitable, guarded sign rights |
| **Symmetric encryption key** | Encrypt payloads and backups | CSPRNG / proper KDF, KMS, rotation |
| **TLS private key** | Authenticate TLS servers | Avoid casual copying; certificate lifecycle |
| **Webhook signing secret** | Authenticate partner callbacks | Provider-spec HMAC/verify, rotation |
| **Reset token** | Authorize password recovery | High entropy, TTL, purpose, single-use |
| **Recovery code** | MFA fallback backup | CSPRNG, single-use, guarded like credentials |

### 23.1. Not Every Secret Works One-Way

Random long client API keys handed out by your server can be **stored as fast SHA-256 digests** when your server only checks equality on incoming calls. Conversely, when your app **must send a third-party vendor's API key plaintext on outbound requests**, one-way hashing fails—you must store it **encrypted inside a secret manager** with strict read ACLs.

### 23.2. Secret Value vs. Public Identifier

Keep `api_key_id` as a non-secret lookup identifier while safeguarding `api_key_secret`. Separating ID and secret simplifies rotation, revocation, and audit logs without indexing by secret strings.

### 23.3. Scope Matters More Than Random Length Alone

A 256-bit non-expiring token wielding **organization-wide admin rights** carries vastly larger breach risk than a short-lived job-status read token—even when both draw from CSPRNGs.

## 24. Secret Lifecycle: Provisioning Through Destruction

Manage every secret as a **lifecycle-governed asset**, not a static string pasted into configs.

```mermaid
flowchart LR
    A["Generate / Provision"] --> B["Store"]
    B --> C["Grant Access"]
    C --> D["Use"]
    D --> E["Monitor / Audit"]
    E --> F["Rotate"]
    F --> D
    E --> G["Revoke"]
    G --> H["Retire / Destroy"]
```

### 24.1. Generate

Create keys/tokens via **CSPRNGs or trusted identity issuers** matching required strength and format. Never mint production secrets from timestamps, non-cryptographic UUIDs, username hashes, or documentation examples.

### 24.2. Provision

Bind secrets tightly to **service identity, tenant, environment, and purpose**. Grading workers get credentials solely for grading tables—never cluster-wide DB admin passwords.

### 24.3. Store

Place secrets in **dedicated secret managers / key vaults**; minimize extra copies on disk, caches, logs, and backups.

### 24.4. Access

Apply **least privilege**, separating **reading raw secret bytes** from **invoking KMS/HSM crypto operations** where supported. Audit every fetch and ACL edit.

### 24.5. Use

Deliver secrets over authenticated encrypted paths, limit memory lifetimes, and keep secrets away from unrelated child processes.

### 24.6. Rotate and Revoke

On expiration, policy changes, or suspected exposure, roll out new versions, migrate clients cleanly, and **explicitly revoke old versions**. Rotation and revocation are separate steps: **creating a new key does not automatically invalidate the old one**.

### 24.7. Retire

Strip access policies, purge/protect surviving copies across backups, logs, and docs per retention rules—without falsely promising physical zeroization of every byte across immutable media unless hardware supports it.

## 25. Places Never to Store Secrets

### 25.1. In Source Code

```python
# ANTI-PATTERN — never commit real credentials in code.
DATABASE_PASSWORD = "example-unsafe-hardcoded-password"
```

Committed strings linger in Git history, forks, packages, build caches, CI logs, and developer laptops. **Removing a secret in a newer commit does not erase it from Git history.**

### 25.2. In Public Configs or Client Bundles

Nothing shipped inside **frontend JavaScript bundles or public mobile apps** can stay secret long-term. Users control their devices and inspect binaries; assume every client-embedded string **can be extracted**.

Public client IDs or publishable keys serve identification roles—never gate privileged backend authority on a publicly shipped string.

### 25.3. In URLs and Query Strings

```text
https://example.invalid/api?token=SECRET_VALUE
```

URLs leak into browser histories, proxy logs, analytics, `Referer` headers, and monitoring tools. Where legacy flows require link tokens, enforce **tight TTLs, strict scopes, no logging, and prompt consumption**; for normal API auth, pass credentials in standard headers/cookies instead.

### 25.4. In Logs or Exceptions

Never print:

```text
Authorization: Bearer <access_token>
DB connection string: user:password@host
Raw password-reset URLs
Private key PEM blocks
Users' encoded password hashes
```

Logs routinely replicate to third-party vendors, long-term archives, and broad staff views. Enforce **redaction at the source**, pipeline scrubbing, strict retention, and read permissions.

### 25.5. Inside Container Images

`COPY .env` or secrets baked into image build steps persist inside layer history/registries even if deleted in a later `RUN rm` layer. Use runtime secret injection or proper ephemeral build secret mounts, checking caches and build outputs too.

### 25.6. In Tickets, Chats, or Screenshots

Pasting tokens into shared channels, `.env` screenshots, or personal emails expands breach surface immediately. Share non-sensitive **key IDs, harmless prefixes, and correlation metadata** when troubleshooting.

## 26. Environment Variables: Better Than Hardcoding, Not a Secret Vault

Apps commonly read runtime settings via **environment variables**:

```python
import os

def load_required_setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required configuration: {name}")
    return value

# Illustrates reading config only; never print loaded secrets to logs.
# db_password = load_required_setting("DATABASE_PASSWORD")
```

### 26.1. Advantages

- Keeps plaintext credentials out of source repositories.
- Simplifies per-environment configuration.
- Pairs cleanly with runtime secret injectors.

### 26.2. Limitations

Environment variables leak through:

- Process inspection (`/proc/<pid>/environ`), debuggers, and crash dumps.
- Cluster admin `inspect` commands.
- Startup config dumps or unhandled error logs.
- Build/deploy scripts printing environments.
- Child processes inheriting parent env blocks unnecessarily.

Thus **environment variables are a delivery mechanism, not a secret manager**.

### 26.3. `.env` Files in Development

Convenient locally, provided you:

- Never commit real secrets into Git.
- Lock down local file permissions.
- Isolate dev/test/prod completely.
- Keep production secrets off developer workstations whenever avoidable.
- Use fake dummy placeholders or narrow test credentials in docs and tests.

`.gitignore` stops accidental new commits, yet **never scrubs old commits** or replaces secret scanning.

### 26.4. Secret File Mounts

Mounting secrets as tmpfs/restricted files lets processes read bytes only when needed and supports live file updates better than static env vars—though still demanding file permission, backup, dump, and compromise controls.

## 27. Secret Managers, KMS, and HSMs: Complementary Roles

| Component | Conceptual Function | Example Tasks |
| --- | --- | --- |
| **Secret manager** | Store and serve versioned secrets/credentials per policy | API keys, DB passwords, webhook secrets |
| **KMS** | Manage cryptographic keys and execute crypto ops per policy | Generate data keys, encrypt/decrypt, key rotation |
| **HSM** | Hardened hardware isolating keys and cryptographic ops | Sign/decrypt without raw private keys leaving device boundary |
| **Identity / AuthZ service** | Govern which workloads access which secrets/keys | Workload roles, identities, IAM policies |
| **Audit system** | Record accesses and ACL updates | Who fetched which secret version, and when |

Not all secret managers double as HSMs, and KMS does not automatically rotate **third-party vendor API keys** lacking provider APIs.

### 27.1. Workload-Identity Access

Rather than shipping static **master credentials** inside every container, workloads authenticate via **platform workload identity** to obtain strictly scoped secrets:

```text
grade-service worker
  → proves workload identity
  → requests secret "grading-db-readwrite"
  → secret manager evaluates IAM policy
  → issues scoped credential or short-lived token
  → worker connects to DB within granted permissions
```

### 27.2. Separating Secret Reads from Key Usage

KMS/HSM lets apps **invoke sign/decrypt APIs without ever exporting private key bytes**, cutting raw key sprawl—though sign/decrypt invocation rights themselves still demand strict authorization and rate limits.

### 27.3. Secret Managers Do Not Replace DB Least Privilege

Fetching DB credentials cleanly from a secret manager still requires scoping the underlying DB user cleanly—never hand out DB `superuser` just because the password sits in Vault/KMS.

### 27.4. Availability During Secret-Manager Outages

Vault/KMS outages block newly booting instances from pulling credentials. Design startup policies, bounded caches, expirations, failover, and alerts—never extending expired tokens infinitely just to keep apps up.

## 28. Encryption at Rest and Key Custody

**Encryption at rest** guards stored media/backups against physical or snapshot exposure within the key-protection boundary. It differs sharply from password hashing:

- Password hashing **verifies candidate passwords** without ever decrypting originals.
- Encryption **recovers original plaintext**, so **decryption keys** must be strictly safeguarded, scoped, and audited.

### 28.1. Limits of Storage-Layer Encryption

While DB processes hold active decryption keys, attackers exploiting app SQL injection or stolen DB roles query decrypted plaintext cleanly through normal DB interfaces. Combine at-rest encryption with **authorization, auditing, and runtime hardening**.

### 28.2. Envelope Encryption

Standard architecture:

```mermaid
flowchart TD
    K["KMS guards Key Encryption Key (KEK)"] --> W["Wrap Data Encryption Key (DEK)"]
    W --> D["Store wrapped DEK with metadata"]
    G["CSPRNG generates fresh DEK"] --> E["AEAD encrypts payload"]
    E --> C["Ciphertext + nonce + tag"]
    G --> W
```

Conceptual steps:

1. Generate a fresh random **DEK**.
2. AEAD-encrypt payload bytes with proper nonce/tag discipline.
3. Wrap the DEK under a KMS-held **KEK**.
4. Store ciphertext, wrapped DEK, and version metadata.
5. When authorized, unwrap DEK via KMS to verify/decrypt.

### 28.3. Wrapped DEKs Simplify KEK Rotation

Rotating a **KEK** only requires rewrapping existing DEKs under the new KEK rather than re-encrypting terabytes of payload blobs—whereas changing algorithms or recovering from a **leaked DEK** demands full **data re-encryption**.

### 28.4. Nonces and Tags Have Strict Invariants

AEAD demands strict nonce uniqueness per key; never invent custom cipher chains or confuse KDF salts with **AEAD nonces**.

### 28.5. Key Backups and Recovery

If ciphertext backups survive while **required keys vanish permanently**, data becomes unrecoverable. Design governed key escrow/backups and restore drills—never creating unprotected plaintext "emergency copies" that defeat encryption.

## 29. Rotation: Changing Secrets Without Breaking Production

**Rotation** replaces an active secret/key/credential with a new version across consumers smoothly—far more involved than generating a random string.

### 29.1. Dual-Active Grace Periods

```text
T0: Services A and B use API key K1.
T1: Provision API key K2 with matching scoped permissions.
T2: Roll A over to K2 and verify.
T3: Roll B over to K2 and verify.
T4: Confirm zero remaining traffic uses K1.
T5: Revoke K1 and monitor error rates.
```

Providers allowing **multiple concurrent active keys** support zero-downtime transitions cleanly. Where vendors permit only **one active key at a time**, schedule coordinated cutovers or maintenance windows per vendor features.

### 29.2. Identify Active Versions Safely

Track non-sensitive **`key_id` / `version_id`** tags in configs and audits—never log raw keys just to verify which version a pod loaded.

### 29.3. Rotating Database Passwords

Changing DB credentials carefully involves:

- Provisioning a new credential or dual-role user.
- Granting matching DB permissions and testing connectivity.
- Rolling app instances over in batches.
- Draining/recycling existing **connection pools** holding old sessions.
- Revoking old credentials only after traffic confirms clean cutover.

Updating a secret in Vault **does not automatically force running processes to reload env vars or recycle open DB sockets**.

### 29.4. Rotating Signing Keys

Rotating JWT/token signing keys requires:

- Signing new tokens with `K2`.
- Continuing to verify unexpired `K1` tokens during a defined transition window.
- Publishing updated JWKS/public-key lists respecting cache headers.
- Dropping `K1` verification once old tokens expire or revoke.

If `K1` **is compromised**, skip the polite grace window—**revoke immediately** and handle forced re-authentication cleanly.

### 29.5. Key Rotation Differs Across Key Types

KEK rotation rewraps DEKs; DEK rotation re-encrypts payloads; TLS private key rotation issues fresh certs and reloads proxies. Match playbooks to key types rather than running one generic swap script.

### 29.6. Automated Rotation Still Needs Failure Tests

Test automated rotation against:

- Secret manager outages.
- Stale instances missing `K2`.
- Long-running transactions or persistent pools.
- Network partitions.
- Misconfigured permissions on `K2`.

Automation eliminates manual toil without eliminating rollback plans or observability.

## 30. Revocation, Expiration, and Least Privilege

### 30.1. Expiration Enforces Time Bounds

Time-limited tokens (`expires_at`) naturally age out—requiring attention to timezones, clock skew, check points, and sync delays. Long-lived non-expiring secrets stay dangerous indefinitely until explicitly rotated or revoked.

### 30.2. Revocation Terminates Access Early

Upon exposure, revoke leaked API keys immediately at the provider. For signed self-contained tokens, pair short TTLs with **revocation lists, permission version/epoch checks, or emergency key rotation**.

### 30.3. Least Privilege Contains Blast Radius

```text
grading-worker:
  may UPDATE submissions for assigned scope;
  cannot read password_hash;
  cannot grant permissions to other services.

analytics-worker:
  may read non-sensitive derived metrics;
  cannot UPDATE grades or modify account roles.
```

Real platforms bind privileges further by **tenant, course, instructor, table, and action** via strict IAM/DB policies.

### 30.4. Isolate Environments

Development and testing credentials must never unlock production systems. Split secrets and keys strictly per environment so staging bugs never touch real student grades.

### 30.5. Review Secret Access Regularly

Even HSM-locked secrets fail if **every cluster service account holds read/invoke permissions**. Prune stale grants, decommission retired services, and prefer short-lived workload credentials.

### 30.6. Calling Sign Differs from Exporting Private Keys

Prefer KMS/HSM sign APIs over exporting raw private keys—while remembering compromised workloads able to call the **signing endpoint freely** still mint valid signatures unless tightly authorized and rate-limited.

## 31. Secrets in CI/CD and Delivery Pipelines

Build and deploy pipelines read source trees, produce artifacts, and push to production—making them critical security boundaries.

### 31.1. Keep Production Secrets Out of Unrelated Build Steps

Frontend compilation jobs need zero access to production DB passwords. Inject secrets **solely into the exact deployment step and environment requiring them**.

### 31.2. Short-Lived Workload Federation Over Static Repo Secrets

Use OIDC/workload identity federation so CI jobs mint **ephemeral scoped tokens** per verified branch/environment rather than hoarding multi-year static service-account keys in repo settings. Tighten repo, branch, tag, and runner protections alongside federation.

### 31.3. Untrusted External Pull Requests

Fork PRs can edit test scripts to exfiltrate environment vars if runners carry production secrets. Isolate untrusted PR test jobs completely from protected deploy credentials and release environments.

### 31.4. Secret Scanning

Scan codebases, commit histories, CI logs, and build artifacts continuously for accidental secret patterns—paired with immediate **revocation workflows** rather than trusting scanner perfection.

### 31.5. Secrets in CI Build Logs

```bash
# NEVER run in pipelines holding live secrets:
env
set -x
```

`env` dumps secrets directly; `set -x` echoes expanded secret arguments into build output. Keep verbose shell tracing off across secret-bearing steps.

### 31.6. Ephemeral Build Secret Mounts

Dedicated build secret mounts prevent baking secrets into image layers—still verify build caches, outputs, and commands never copy mounted secrets into final artifacts.

## 32. Leaks Across Logs, Metrics, Tracing, and Backups

### 32.1. "Helpful" Logs Turn into Breach Repositories

Auth APIs need failure telemetry without printing passwords:

```text
AVOID:
  login_failed user=a@example.invalid password=<plaintext>

PREFER:
  login_failed account_ref=<opaque_id> source_class=<allowed>
  reason_category=invalid_credentials request_id=<id>
```

Even emails and IDs constitute personal data—apply strict field minimization, retention limits, and log read ACLs.

### 32.2. Structured Logging and Redaction

Auto-serializing full HTTP requests dumps `password`, `refresh_token`, and `Authorization` silently. Enforce **explicit field allowlists** rather than fragile denylist regexes alone.

### 32.3. Tracing Span Attributes

Distributed tracers often capture:

- Full URLs containing query tokens.
- Query parameters.
- Auth headers.
- DB connection URIs.
- Exception stack locals.

Scrub sensitive attributes **before export** and guard tracing backends like sensitive stores.

### 32.4. Metrics Need Zero Secrets

Emit `auth_failure_count`, `kdf_verify_latency`, and `secret_rotation_error_count` without raw emails or tokens in metric labels (which also cause catastrophic **high-cardinality** blowups).

### 32.5. Backups and Snapshots

Backups preserve historical credential tables, keys, and secret configs. Check:

- Independent backup encryption and key isolation?
- Strict restore/read permissions?
- Governed retention?
- Do old backups retain revoked secrets?
- Could restoring an old snapshot accidentally **re-enable a revoked key** or reset counters/authz state?

Include **revocation and rotation reconciliation** inside every backup restore runbook.

## 33. Responding to Leaked Passwords, Hashes, Keys, or Secrets

No single remediation fits every secret type.

### 33.1. Leaked Password Hash Table

1. Scope affected accounts, algorithms, and parameters.
2. Plug the leak vector and rotate exposed app/DB credentials.
3. Assess offline cracking risk realistically by **KDF strength and password quality**—never assuming all hashes are invincible.
4. Trigger targeted/broad password resets or step-up MFA per risk policy.
5. Harden sessions and monitor credential stuffing.
6. Preserve forensic evidence and execute legal/policy notifications.

### 33.2. Leaked Pepper

Assess whether **only the pepper** or **both DB hashes and pepper** leaked. If both leaked, extra protection vanishes—plan **pepper rotation / verification recovery** including forced user resets where design requires plaintext.

### 33.3. Leaked API Keys

1. Locate all clients and services using the key.
2. **Revoke/disable** the compromised key immediately at the provider.
3. Mint a replacement key with minimal scope.
4. Roll out updates and verify healthy service traffic.
5. Audit usage logs for unauthorized actions during exposure.
6. Purge files/logs/repos—remembering **cleanup alone never replaces revocation**.

### 33.4. Leaked Private Signing Keys

Assess forged tokens/signatures, detection signals, trust scope, public-key distribution, rotation, and revocation—pulling compromised keys from trust lists immediately despite UX disruption when risk warrants.

### 33.5. Leaked Encryption Keys

Identify key tier, affected objects, exposure window, and whether attackers hold matching **ciphertexts**. Rotating KEKs helps little if **DEKs leaked**—re-encrypt affected payloads and inspect secondary copies.

### 33.6. Revocation Never Un-Copies Already Stolen Data

Revoking credentials halts **future misuse**, yet never erases plaintext/files already exfiltrated prior to discovery. Assess exposure across the full pre-revocation window.

### 33.7. Preserve Evidence Without Re-Leaking Secrets

Keep access logs, audits, git commits, token metadata, and exposure notes securely for forensics—never copying raw production secrets into shared chats or unsecured docs.

## 34. Scenario A: Student Account Table Exposed

A platform stores:

```text
account_id | password_hash
-----------+-------------------------------------
1001       | <Argon2id encoded hash with salt>
1002       | <legacy fast hash>
1003       | <Argon2id encoded hash with salt>
```

### 34.1. Recognize Uneven Risk

Account `1002`'s legacy fast hash cracks far more easily offline. Accounts `1001`/`1003` with Argon2id still warrant reviewing **cost parameters, password strength, and pepper exposure**.

### 34.2. Changing Only New-Signup Settings Leaves Legacy Rows Exposed

Switching new accounts to Argon2id leaves legacy `1002` hashes sitting vulnerable inside every DB dump.

### 34.3. Response Plan

- Lock down DB and compromised exposure vectors.
- Inventory hash variants and cost settings.
- Restrict potentially compromised credentials per risk policy.
- Force resets on high-risk legacy accounts and add safeguards.
- Run race-safe rehash-on-login where safe.
- Enable MFA/passkeys and watch credential stuffing.
- Investigate DB exfiltration root causes and other leaked PII columns.

### 34.4. Separate "Hashed Passwords" from "Zero Incident Impact"

Attackers still crack popular passwords even in Argon2id dumps, and DB leaks expose **emails, IDs, and PII** directly—never dismiss a breach just because a `password_hash` column existed.

## 35. Scenario B: Email Service API Key Committed to Git

An engineer accidentally commits a **live email-sending API key**, then deletes it in the follow-up commit.

### 35.1. Questions to Ask Immediately

- Is the repo public, and who fetched/cloned history?
- Is the key still active?
- What powers does it hold (domain send, contact-list read, config edits)?
- Which CI builds or artifacts captured it?
- Do provider audit logs show unexpected email/API calls?

### 35.2. Remediation

**Revoke the leaked key immediately**, provision a narrow replacement key, and update runtime workloads. Rewriting Git history curbs fresh spread yet **never restores secrecy to already-cloned copies**.

### 35.3. Preventing Recurrence

- Load keys from per-environment secret managers.
- Enable CI/pre-commit secret scanners.
- Separate pipeline edits from merge approvals.
- Alert on broad-privilege key creation.
- Scrub credential headers out of application logs.

## 36. Scenario C: Token Signing Key Rotated, Gateway Still Caches Old Key

Auth service begins signing JWTs with `K2`, while two gateways cache public keys:

```text
Auth service: signs fresh JWTs using K2, kid="key-2".
Gateway A:   knows K1 and K2.
Gateway B:   knows only K1 (stale cache).
```

### 36.1. User-Visible Symptom

Users log in cleanly yet fail verification randomly when routed through Gateway B. This is a **key-distribution and cache-synchronization bug**, not weak password hashing.

### 36.2. Safe Routine Rotation Sequence

1. Publish public key `K2` to verifiers ahead of signing cutover.
2. Confirm all gateways fetch/refresh `K2`.
3. Switch active signing to `K2`.
4. Retain `K1` in verify-only mode for unexpired legacy tokens per policy.
5. Remove `K1` once legacy tokens expire or revoke.

### 36.3. If `K1` Is Suspected Compromised

Skip step 4—execute **emergency rotation, forced revocation, and invalidation**, accepting user re-login disruption to stop forged tokens.

### 36.4. Guard Against Algorithm Confusion

Verifiers must **bind allowed algorithms strictly to server-side keys/policies**, never trusting unverified JWT headers or letting `kid` fetch arbitrary attacker URLs.

## 37. Testing Passwords, KDFs, and Secret Management

Security testing spans **verification accuracy, salt uniqueness, resource limits, version migrations, transactions, failure modes, and leak prevention**.

### 37.1. Password Hashing Test Matrix

| Case | Expected Result |
| --- | --- |
| Hash password P, verify P | Passes |
| Hash P, verify wrong password | Fails |
| Hash P twice with fresh salts | Encoded outputs differ cleanly |
| Legacy valid params | Verifies cleanly and flags rehash needed |
| Malformed hash / disallowed algorithm | Denies cleanly with controlled error handling |
| Unicode, spaces, combining marks | Registration and login normalize/preserve identically |
| Password exceeding max API length | Explicit rejection, never silent truncation |
| Huge request payload | Rejected prior to costly KDF execution |
| Unknown user lookup | Consistent non-enumerating output per policy |
| High concurrent verifications | Stays inside designed RAM/CPU budgets |

### 37.2. Testing Salt Uniqueness

```python
from argon2 import PasswordHasher

ph = PasswordHasher()
p = "demo-only-long-password"
hash_a = ph.hash(p)
hash_b = ph.hash(p)

assert hash_a != hash_b
assert ph.verify(hash_a, p)
assert ph.verify(hash_b, p)
```

With proper CSPRNG salts, two outputs colliding is astronomically improbable; treat this as an **API-level contract check**, not full cryptographic proof.

### 37.3. Testing Rehash Concurrency Races

Scenario:

```text
Thread A verifies old password against legacy hash H1.
Thread B runs password reset, committing new hash H2.
Thread A attempts upgrading H1 -> H3.
Expected: A's conditional update aborts without overwriting H2.
```

Verify optimistic version/old-hash predicates against a live transactional DB.

### 37.4. Testing Single-Use Reset Tokens

Send two concurrent requests with **the exact same reset token**:

- At most one request succeeds.
- Reused or expired tokens reject cleanly.
- Concurrent requests never overwrite newly set passwords out of order.
- Existing sessions invalidate per policy.

### 37.5. Load, Memory, and Latency Benchmarking

Measure p50/p95/p99 hash/verify latencies under realistic **concurrency and container RAM caps** rather than single-threaded dev-laptop timings—a 100 ms single call behaves starkly differently under 100 simultaneous requests in tight pods.

### 37.6. Testing Secret Rotation

```text
1. Services A and B run with K1.
2. Provision K2.
3. Roll A to K2 while B keeps K1.
4. Roll B to K2.
5. Revoke K1.
6. Confirm zero calls fail or depend on K1.
```

Simulate missed `K2` refreshes, single-key vendor constraints, and lingering long-lived connections too.

### 37.7. Leak Detection Tests

Audit across:

- API responses and error payloads.
- Access logs, app logs, and trace attributes.
- CI build output, artifacts, and image layers.
- Authorized crash/snapshot diagnostics.
- Temp configs, backups, and exports.

Never plant live production secrets into test suites—use **distinct canary placeholders** matching secret shapes and assert they never leak outside permitted boundaries.

### 37.8. Testing Pepper / KMS Outages

Simulate missing pepper or unreachable KMS. Confirm login **fails closed** rather than accepting arbitrary passwords or falling back to plaintext storage, rehearsing recovery runbooks before live incidents strike.

## 38. Practice Exercises with Answers

These problems focus on **defensive reasoning and sound architecture**, never cracking others' passwords or probing external systems.

### Exercise 1 — Hashing vs. Encryption?

An app only checks whether login passwords match. Should it store reversible encrypted passwords or one-way password hashes?

**Answer:** Store **one-way password hashes** computed via an adaptive password KDF with unique per-record salts, because plaintext recovery is unnecessary and reversible encryption risks all passwords if decryption keys leak.

### Exercise 2 — Why Is Plain SHA-256 Insufficient?

An engineer stores `SHA256(password)` arguing "SHA-256 can't be reversed." What flaw is missed?

**Answer:** Attackers perform **offline candidate guessing** and hash comparisons directly. SHA-256 computes far too fast compared to memory-hard/work-factored password KDFs.

### Exercise 3 — Are Salts Secret?

A DB table stores `salt` right beside `password_hash`. Does that break the salt model?

**Answer:** No. Salts are **non-secret** per-record values designed to block shared precomputed tables and identical-hash leaks; attackers still pay full KDF cost per guess.

### Exercise 4 — Two Users, Same Password

An and Binh share an identical password yet get fresh random salts. Will their encoded hashes match?

**Answer:** Almost certainly **no**—distinct salts produce distinct digests under identical algorithms/params, preventing direct cross-row password matching.

### Exercise 5 — Email as Salt?

Should apps use user emails instead of CSPRNG random salts?

**Answer:** No. Emails are predictable, mutable, and shared across services; unique per-hash CSPRNG salts stored alongside hashes are cleaner and safer.

### Exercise 6 — Pepper vs. Salt

A "pepper" sits in a column inside the same password-hash table. Does it still act as an out-of-DB secret layer?

**Answer:** No. Peppers exist specifically to live **across a separate trust boundary outside the hash DB**, not merely as a renamed salt column.

### Exercise 7 — Leaked Pepper

If attackers breach both the DB and the pepper, does the pepper still shield weak passwords?

**Answer:** No. Once compromised together, the extra layer disappears; remaining resistance relies strictly on **password KDF strength, parameters, and password entropy**.

### Exercise 8 — KDFs Do Not Add Entropy

A user sets `"123456"` under strong Argon2id. Does that give the password high entropy?

**Answer:** No. KDFs increase **work per guess**, never turning predictable inputs into high-entropy random secrets.

### Exercise 9 — Argon2id Parameters

Name three primary cost knobs in Argon2id.

**Answer:** **Memory cost, time cost, and parallelism**, paired with version, salt, and output length metadata.

### Exercise 10 — scrypt Memory Estimate

Using `128 · r · N`, how much main working memory do `r=8` and `N=2^{14}` consume?

**Answer:** `128 × 8 × 16,384 = 16,777,216 bytes` (roughly **16 MiB**) before overhead.

### Exercise 11 — Maxing Out KDF Memory?

Should a 512 MB container configure 2 GB per Argon2id call "for maximum safety"?

**Answer:** No—doing so guarantees OOM crashes and self-DoS. Benchmark cost against real concurrency budgets and container RAM.

### Exercise 12 — What Is PBKDF2?

Is PBKDF2-HMAC-SHA256 simply one pass of SHA-256?

**Answer:** No. It iterates a keyed PRF/HMAC across high iteration counts with salts and output framing per current policy.

### Exercise 13 — HKDF

Someone passes user login passwords straight into HKDF to store auth hashes. What is wrong?

**Answer:** HKDF lacks tunable computational/memory slowdown against weak-password brute forcing; use a dedicated **password KDF**.

### Exercise 14 — bcrypt Byte Limits

Will classic bcrypt always read every character of an 80-character Unicode passphrase?

**Answer:** No. Classic bcrypt caps input at **72 bytes** (where multi-byte UTF-8 shrinks character capacity further), truncating or erroring unless explicit policy handles length rules.

### Exercise 15 — Persisting Parameters

If an app saves only raw Argon2id digest bytes without salts/parameters, will future upgrades verify cleanly?

**Answer:** No. Persist complete self-describing encoded hashes capturing algorithm, version, parameters, and salt.

### Exercise 16 — Rehash-on-Login

How do you upgrade legacy bcrypt hashes to Argon2id without knowing users' plaintext passwords upfront?

**Answer:** Verify incoming logins against legacy bcrypt; when **plaintext passes**, immediately hash that verified plaintext with Argon2id via compare-and-swap DB updates. Dormant accounts follow reset/retirement policies.

### Exercise 17 — Reset Races

Login A prepares to rehash old hash `H1`, while concurrent reset B commits new hash `H2`. What breaks if A writes `H3` unconditionally?

**Answer:** A **overwrites the user's new password** with the old one's upgraded hash. Guard updates with DB compare-and-swap / version predicates.

### Exercise 18 — Unicode and Trimming

Calling `.strip()` during signup yet skipping `.strip()` on login—safe?

**Answer:** No. Mismatched normalization breaks valid user logins; apply consistent, explicit byte rules across both paths without silent mutations.

### Exercise 19 — CSPRNG

Why reject `random.randint()` seeded by system time for generating salts?

**Answer:** Non-cryptographic simulation PRNGs and predictable seeds compromise randomness. Use Python `secrets` or OS CSPRNG APIs.

### Exercise 20 — Comparing Digests

Why prefer library verifiers or `hmac.compare_digest` over naive string equality?

**Answer:** Reduces byte-index timing side channels from early-mismatch shortcuts—though broader API timing controls still matter.

### Exercise 21 — Weak Passwords vs. Online Rate Limits

If DB dumps leak, does login API rate limiting block offline cracking?

**Answer:** No. Offline attacks bypass APIs completely; strong password KDFs, strong user passwords, and DB protection are mandatory.

### Exercise 22 — Account Non-Existence

An API says `"email not found"` much faster than `"wrong password"`. What flaw appears?

**Answer:** **User enumeration** via both error wording and response timing. Pair uniform messages, dummy hash checks, and rate limits—measuring overall behavior empirically.

### Exercise 23 — Reset Tokens

Is a reset token built from user ID plus timestamp UUID safe?

**Answer:** No. Reset tokens demand high-entropy CSPRNG generation, short expirations, bound `purpose`, single-use tracking, and revocation.

### Exercise 24 — Hashing Reset Tokens

Why can servers safely store plain SHA-256 digests of **32-byte random reset tokens** while forbidden from using plain SHA-256 for user passwords?

**Answer:** High-entropy 256-bit random tokens resist brute force across the random space, unlike low-entropy human passwords.

### Exercise 25 — Double-Spend Reset Tokens

Two concurrent reset submissions present the identical token. What invariant must hold?

**Answer:** **At-most-once atomic token consumption** inside DB transactions so concurrent attempts never both mutate credentials.

### Exercise 26 — API Keys vs. Password Hashes

An app must present an external vendor's email API key when calling out. Can it store only a one-way hash of that key?

**Answer:** No—original secret bytes cannot be recovered from one-way hashes. Store outbound credentials inside a **secret manager** or governed encrypted vault with tight read ACLs.

### Exercise 27 — Environment Variables

Does putting a DB password into an env var make it unreadable to everyone on the host?

**Answer:** No. Process inspection, debuggers, crash dumps, container tools, logs, and child processes can inspect env vars. Treat env vars as a **delivery channel**, not a vault.

### Exercise 28 — Git History

An engineer deletes a leaked API key in a newer commit. Is the key safe again?

**Answer:** No. Secrets linger in Git history, clones, CI artifacts, and logs—**revoke and replace the key** immediately and audit activity.

### Exercise 29 — Least Privilege

An email-notification worker holds DB rights to drop any course table. Why is this dangerous?

**Answer:** Excessive authority maximizes **blast radius** upon worker compromise; restrict DB permissions strictly to minimal needed actions.

### Exercise 30 — KMS vs. Secret Manager

Does KMS replace every secret-manager workflow for third-party API keys?

**Answer:** No. KMS governs cryptographic keys/ops; secret managers handle versioned arbitrary credentials and distribution workflows.

### Exercise 31 — Envelope Encryption

Distinguish KEK and DEK, and explain why rotating KEK differs from rotating DEK.

**Answer:** DEKs encrypt data; KEKs wrap DEKs. Rotating KEKs lets systems rewrap DEKs cleanly without re-encrypting massive payloads (when designs support it).

### Exercise 32 — Rotation vs. Revocation

Key `K2` is created alongside active `K1`. Is `K1` automatically revoked?

**Answer:** No. **Rotation** deploys a fresh key; **revocation** explicitly disables the old key. Execute both cleanly per plan.

### Exercise 33 — Compromised Signing Key

Signing key `K1` leaks, yet the app honors `K1` tokens for another month "for smooth UX." What risk follows?

**Answer:** Attackers forge valid tokens under `K1` for that entire month; execute **emergency revocation** despite forced re-login UX impact.

### Exercise 34 — Logs and Tracing

Traces capture raw `Authorization` headers and reset-link URLs. Is this a secret leak?

**Answer:** Yes—observability stores span wide staff access and long retention. Scrub at emission, restrict access, tighten retention, and rotate/revoke leaked tokens.

### Exercise 35 — Lost Backup Decryption Keys

Encrypted backup blobs stay intact while KEK/DEK copies vanish permanently. Can plaintext be guaranteed recoverable?

**Answer:** No. Recovery designs must safeguard **keys and unwrap access** alongside ciphertext backups.

### Exercise 36 — Comprehensive Security Architecture

Propose protections for a learning platform covering student logins, grading workers, external email APIs, and private file storage.

**Guidance:** Use Argon2id/scrypt with per-record salts plus rate limits/MFA for student logins; workload identity and narrow DB credentials for grading workers; secret manager + rotation for email API keys; KMS-managed AEAD envelope encryption for private files; strict audits, encrypted backups with tested key recovery, zero secrets in logs, and thorough reset/revocation testing.

## 39. Checklist: Building Password Authentication

1. **Threat model:** covered offline DB dumps, online guessing, phishing, and runtime compromise?
2. **Plaintext:** passwords never persisted, logged, or returned in responses?
3. **Algorithm:** tuned password KDF used—never raw MD5/SHA?
4. **Salts:** unique CSPRNG salt per hash stored cleanly in standard format?
5. **Peppers:** if present, stored **outside the DB** with version/rotation/recovery rules?
6. **Parameters:** memory/time/concurrency tuned and benchmarked in production-like pods?
7. **Format:** stored strings include algorithm/version/params/salt/digest for future verify?
8. **Input:** consistent Unicode, whitespace, max-byte, and encoding rules across signup and login?
9. **No silent truncation:** never slice or normalize case silently?
10. **Strength screening:** checks common/breached passwords privacy-preservingly?
11. **Rate limiting:** shared across all instances against online guessing?
12. **Resource limits:** cap request sizes, max password length, and concurrent KDF runs against DoS?
13. **Enumeration:** reviewed error wording and response-time parity?
14. **Comparison:** constant-time library verifier / comparison used?
15. **Account policy:** locks, MFA, email verification, and revocation enforced before issuing sessions?
16. **Rehash:** concurrency-safe conditional upgrades upon valid login?
17. **Legacy retirement:** migration roadmap off weak legacy hashes without dual weak copies?
18. **Resets:** high-entropy random tokens, short TTLs, bound purpose, single-use, never logged?
19. **Recovery:** invalidates old sessions/tokens cleanly after resets per policy?
20. **Breach plan:** documented playbooks for DB hash dumps, pepper leaks, or takeovers?
21. **Audits:** emits security events cleanly with zero embedded secrets?
22. **DB least privilege:** only auth services read `password_hash` columns?
23. **Backups:** encrypted credential backups governed under tight retention/ACLs?
24. **Tests:** verified salt uniqueness, mismatches, malformed hashes, Unicode, rehash races, and concurrent resets?

## 40. Checklist: Operational Secret Management

1. **Inventory:** every key/token/credential tracks owner, purpose, environment, and scope?
2. **Generation:** created via CSPRNGs, trusted providers, or identity issuers?
3. **Zero hardcoding:** kept out of source repos, mobile binaries, container layers, and public docs?
4. **Vault storage:** kept in secret managers, KMS, HSMs, or protected mounts?
5. **Workload identity:** short-lived, tightly scoped dynamic credentials preferred?
6. **Least privilege:** workloads hold only exact permissions needed?
7. **Env isolation:** dev/staging never reuse production secrets?
8. **Access split:** reading secret bytes separated from signing/decrypt invocation where supported?
9. **Audits:** traces who read/used keys and changed versions?
10. **Runtime delivery:** avoids leaking via logs, metadata endpoints, or child processes?
11. **CI/CD:** untrusted fork/PR jobs isolated completely from production secrets?
12. **Secret scanning:** repos, commit history, and artifacts scanned continuously?
13. **Rotation:** uses `key_id`s, grace windows, and dual-key transitions cleanly?
14. **Revocation:** explicitly invalidates old keys rather than assuming rotation revokes them?
15. **Connection pools:** refreshes live pools gracefully on DB password rotation?
16. **Signing keys:** verifiers enforce algorithm/`kid` allowlists and emergency revocation?
17. **Encryption:** manages KEK/DEK/nonces/AEAD per spec without DIY crypto?
18. **Backup keys:** key escrow and restore rehearsed safely in authorized labs?
19. **Telemetry hygiene:** passwords, `Authorization` headers, reset links, private keys absent from logs/traces?
20. **Monitoring:** alerts on anomalous secret fetches and rotation failures?
21. **Incident runbooks:** clear owners for revoking, rotating, auditing, and notifying?
22. **Cleanup:** scrubs retired secrets across caches, backups, history, and test boxes?
23. **Vendors:** partner APIs support scoped keys, clean revocation, and audit logs?
24. **Failure drills:** services fail closed cleanly during vault outages or expired credentials?

## 41. Summary: Password and Secret Security Is a Layered System

**User passwords** follow a fundamentally different model from **API keys or private keys**. For login verification, use an **adaptive salted password KDF**, storing full algorithm and parameter metadata to verify and upgrade safely over time. Salts **stay non-secret**; optional peppers act as **external secrets** outside the database. Argon2id and scrypt raise memory cost, PBKDF2 raises HMAC iterations, and legacy bcrypt imposes input quirks—**never equate single-pass SHA-256, reversible encryption, or custom hashes with real password protection**.

**Secure authentication** pairs strong password KDFs with unpredictable passphrases, online throttling, KDF concurrency budgets, anti-enumeration, MFA/passkeys, single-use random reset tokens, and race-safe rehashing. Simply calling a column "hashed" never makes an auth store safe.

**Operational secrets**—API keys, tokens, DB credentials, and crypto keys—demand end-to-end lifecycle discipline: **provision → store → scope → use → audit → rotate → revoke → retire/recover**. Secret managers, KMS, and HSMs serve distinct roles; env vars merely deliver configs rather than securing vaults. Keys committed to Git must be **revoked**, not just deleted in a new commit; encrypted backups demand **key custody and tested recovery**.

In our learning platform, these practices shield different tiers: student accounts from offline cracking, grading workers from over-privileged credentials, email integrations from hijacked sender keys, and private data from lost encryption control. **Scoping privileges, hardening channels, monitoring anomalies, and rehearsing responses** matter every bit as much as algorithm picks.

**Remember:** **password hashes are not encryption; salts are not peppers; slow password KDFs differ from HKDF; key rotation never implies automatic revocation.** Choose vetted algorithms, store full metadata, use CSPRNGs, scrub secrets from code and logs, enforce least privilege, and test failure paths rigorously. Sound security is an **end-to-end operational contract from math down to runtime**, never a single `hash()` call.
