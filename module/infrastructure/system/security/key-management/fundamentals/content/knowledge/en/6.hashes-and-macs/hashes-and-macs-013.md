# Never use fast hashes for passwords

> **Chapter:** Hashes and MACs  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — cryptographic key lifecycle management from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to protect keys securely.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why **fast hashes like MD5, SHA-1, SHA-256, or SHA-512** are unsuitable for storing passwords even when applied once or a few times directly.
2. Describe **offline password guessing attacks (offline cracking)** after a hash database leaks, and distinguish them from online login attacks.
3. Distinguish **plain hashes**, **HMAC**, **password hashing/KDF**, **symmetric encryption**, and **digital signatures** by intended purpose.
4. Explain the roles of **salt**, **work factor**, **memory cost**, **pepper**, and versioned record formats in password storage.
5. Evaluate choosing **Argon2id**, **scrypt**, **bcrypt**, and **PBKDF2-HMAC**, including operational limits and trade-offs.
6. Understand a Java example using `PBKDF2WithHmacSHA256` and how to integrate a standard Argon2id library without writing the algorithm yourself.
7. Design workflows for registration, verification, legacy hash upgrades, password changes, account recovery, and pepper protection via KMS/HSM.
8. Build testing and auditing plans defending against both offline cracking and online login attacks.

## 2. The problem: fast hashes are engineered for a different job

A **cryptographic hash** turns input data into a fixed-length byte sequence; for instance, `SHA-256("message")` produces a 256-bit digest.

Hash functions like SHA-256 are engineered to compute **efficiently and fast**. That characteristic is valuable for file integrity checks, HMAC components, digital signatures, or cryptographic protocols. However, **human-chosen passwords usually have low entropy**, meaning attackers can test predictable candidates long before exhausting all character strings.

When protecting passwords stored in a database, "not storing plaintext" is not enough. The system must make **testing huge volumes of candidate passwords expensive** even if an attacker copies all stored hashes and salts.

### 2.1. Flawed design example

An application stores:

```text
username          password_hash
--------          -----------------------------
alice             SHA256("Summer2026!")
bob               SHA256("correct-horse-example")
charlie           SHA256("Summer2026!")
```

The values above are symbolic placeholders, not real hashes.

If the database leaks, an attacker can compute `SHA256(candidate)` for millions or billions of candidate passwords using suitable hardware and compare against stolen hashes. **They need no secret key**, because SHA-256 uses no key; nor do they need to send login requests to the server.

Two users sharing a password produce identical hashes when the application uses no salt. Attackers can also spot accounts sharing identical passwords and leverage precomputed hash tables or breached password lists.

### 2.2. Why can SHA-256 resist "reversal" yet still fail to password guessing?

A proper cryptographic hash resists **generic inversion**. Yet password attacks rarely need to solve hash inversion: attackers **proactively generate candidates** and test them.

```mermaid
flowchart LR
    A["Leaked hash record"] --> B["Attacker picks candidate password"]
    B --> C["Compute hash with known algorithm"]
    C --> D{"Does hash match record?"}
    D -->|"No"| B
    D -->|"Yes"| E["Found a valid password candidate"]
```

With lists of common passwords, username variations, or breached passwords, attackers try those first. **SHA-256's cryptographic strength does not make a weak password hard to guess** if each attempt remains blazingly fast.

**Key takeaway:** algorithms designed for fast digest calculation should **never be used alone** as password storage mechanisms.

## 3. Threat model: online vs. offline attacks

| Characteristic | Online attack | Offline attack |
| --- | --- | --- |
| What does the attacker have? | Login endpoint, target account, candidate password list | Hashes/salts and parameters from leaked database or backup |
| Each attempt | Sends a request to the system | Computes locally on attacker's own hardware |
| Bounded by | Rate limits, proper lockouts, bot detection, MFA, monitoring | Hardware speed, algorithm cost, password entropy |
| Needs to call server after stealing data? | Yes | **No** |
| Primary defenses | Credential stuffing defenses, session controls, MFA | **Slow/memory-hard password hashing**, salts, password policy, data protection |

In the offline case, **limiting logins to 5 attempts per minute** has virtually zero impact on the attacker's password-testing speed. Only initial password strength controls, **storage mechanisms**, and computational cost directly slow down guessing over stolen data copies.

Conversely, strong password hashing **does not replace** rate limiting or MFA: if an attacker already knows a user's password from another service's breach, they can log in with the right password without cracking this database's hash.

### 3.1. Why are these called GPU/ASIC attacks?

Fast hash functions can be parallelized massively. GPUs or specialized hardware can test enormous candidate volumes when each trial consumes negligible resources. Actual throughput depends on algorithm, hardware, implementation, and password complexity.

**Modern password hashing** raises per-candidate costs via **compute time**, and for some algorithms, **substantial memory**. This makes offline attacks more resource-intensive, though it **cannot guarantee** every weak password is uncrackable.

### 3.2. Why is hashing not encryption again?

Ordinary password authentication aims to **verify whether the entered password matches the stored record**; the system **does not need to recover the original password**.

- **Encryption** is designed to decrypt given the right key.
- **Plain hashing** produces a digest with no key for decryption.
- **Password hashing** uses salts and work factors to create password verifiers; still **uses no decryption of the original password**.
- **HMAC** uses a secret key and hash function to authenticate message origin/integrity or act inside a KDF; raw `HMAC-SHA256(password)` does not automatically become slow password hashing.
- **Digital signatures** use asymmetric key pairs to prove message authenticity; not a password storage solution.

If an application has a feature to "email the user their current password," that indicates the system may store **plaintext or decryptable values**—inappropriate for standard authentication storage. The proper workflow is **password reset** after identity verification and recovery tokens.

## 4. Why are direct MD5, SHA-1, SHA-256, and SHA-512 all unsuitable?

Separate two distinct issues:

1. **Cryptographic security of the hash function:** MD5 and SHA-1 are no longer suitable for many collision-resistant purposes; SHA-256/SHA-512 remain vital cryptographic building blocks.
2. **Password-guessing cost:** a single pass of SHA-256 or SHA-512 is still engineered to be fast. Using a hash considered strong against collisions **does not replace** an appropriate password hashing/KDF scheme.

| Design | Should it store new passwords? | Problem |
| --- | --- | --- |
| `MD5(password)` | **No** | Fast hash; MD5 also has severe cryptographic weaknesses |
| `SHA1(password)` | **No** | Fast hash; SHA-1 fails modern security expectations |
| `SHA256(password)` | **No** | Fast hash, easily brute-forced at scale |
| `SHA512(salt \|\| password)` | **No** if only one/few passes | Salt helps, but each guess stays very fast |
| `SHA256(SHA256(password))` | **No** | A few fast hash rounds lack meaningful work factor or memory hardness |
| Plain `HMAC-SHA256(key, password)` | **Insufficient on its own** | Helpful as a pepper layer, yet lacks password-KDF guessing costs |
| `AES_encrypt(password)` | **No** | Decryptable if key leaks; not a dedicated password verification mechanism |
| **Argon2id with salt and sensible params** | **Yes, typically preferred when supported** | Requires libraries and tuned memory/time configuration |
| **scrypt with salt and sensible params** | **Yes, when appropriate** | Memory-hard; must benchmark and bound resources |
| **bcrypt with proper cost and input handling** | **Yes in suitable/legacy contexts** | Input length limits; manage cost and truncation risks |
| **PBKDF2-HMAC with high iteration count** | **Yes, when meeting system requirements** | Broadly standardized; lacks memory-hardness of Argon2id/scrypt |

**Do not fix a system merely by renaming SHA-256 to SHA-512.** Replace storage with a **password hashing scheme** having salts, costs, versioning, and an upgrade path.

## 5. Salt: unique per password, not a secret

A **salt** is a random byte sequence generated individually for each **password hash record**, then passed into the password hashing scheme.

When two users pick the same password, distinct salts yield distinct hashes (under the same algorithm and parameters). This:

- Prevents spotting users with identical passwords by comparing hashes.
- Defeats shared precomputed hash tables across accounts.
- Forces attackers to evaluate each salt/target individually rather than amortizing work across many salts.
- **Does not make a weak password high-entropy**, and does not make single-round SHA-256 safe.

### 5.1. Rules for using salts

1. Generate salts via **CSPRNG** (e.g., `SecureRandom` in Java), long enough per scheme requirements; 16 random bytes is a common example.
2. Use a fresh salt whenever creating a new password hash, including password changes or resets.
3. Salts **do not need to stay secret**; store alongside the hash.
4. Never use username, timestamp, user ID, or email alone as a "random" salt. Those values are predictable or repeatable.
5. Never use one global salt system-wide.
6. When changing parameters or algorithms and rehashing, generate a **fresh salt** per chosen scheme.
7. With dedicated Argon2id/bcrypt libraries, use APIs that generate/manage standard salts automatically rather than concatenating strings manually.

### 5.2. Salt does not replace pepper

| Property | Salt | Pepper |
| --- | --- | --- |
| Secret? | **No** | **Yes** |
| Scope | Usually unique per password record | Usually a service/account-group secret per policy |
| Storage location | Alongside the hash record | **Separate from hash database**, e.g., secret manager/KMS/HSM |
| Goal | Prevent duplicate hashes and shared precomputed tables | Add barrier if only database is stolen |
| Lifecycle | Regenerated on password rehash | Manage access control, versions, rotation, and secret-leak response |
| Replaces password KDF? | **No** | **No** |

**A pepper is an optional add-on**, never a replacement for Argon2id/PBKDF2/scrypt/bcrypt and never an excuse to use `SHA256(password)`.

## 6. Modern password hashing: intentionally slow

A **password hashing function** is engineered so legitimate servers verify passwords in acceptable time while forcing attackers to pay substantial cost per candidate.

Three parameter groups to understand:

- **Time cost / iterations:** number of passes or computational work per hash.
- **Memory cost:** RAM required during hash calculation, hindering massively parallel cracking on memory-constrained hardware.
- **Parallelism:** internal concurrency permitted by the algorithm; impacts latency and resource load per verification.

**Never pick costs simply because a number appeared in an old blog post.** Base parameters on current scheme recommendations, compliance rules, and **benchmarks on actual infrastructure**. Account for concurrent logins, RAM/CPU limits, container caps, DoS exposure, and future cost increases.

### 6.1. Argon2id: preferred choice in many new systems

**Argon2id** is an Argon2 variant combining traits of Argon2i and Argon2d. It is designed against password cracking with configurable **memory, iterations, and parallelism**.

A common storage format is the **PHC string**, illustrative example:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<hash-encoded>
```

Meaning:

- `argon2id`: algorithm.
- `v=19`: Argon2 version in this encoding.
- `m`: memory cost, typically in KiB in this representation.
- `t`: time cost.
- `p`: parallelism.
- The last two fields hold encoded salt and hash strings.

**Values in the example only show how to read parameters, not universal defaults.** Deployment policies must pick and maintain costs based on actual conditions and latest guidance.

Argon2id's key strength is **memory-hardness**: parallelizing candidates demands extra memory resources, not just CPU cycles. Still, memory-hard does not mean uncrackable; attackers can still guess weak passwords or leaked credentials.

In Java, use a **vetted Argon2id library**, verifying source and version; never assume `MessageDigest.getInstance("Argon2id")` exists by default on every JDK.

### 6.2. scrypt: a memory-hard alternative

**scrypt** is a password-based KDF with CPU and memory costs. It is useful if Argon2id is unavailable or technical, compatibility, or policy reasons dictate scrypt.

When deploying, choose and store exact parameters such as `N`, `r`, `p` per library API; benchmark both memory and runtime. Never copy seemingly large parameters blindly while ignoring the risk of thousands of concurrent logins exhausting RAM.

### 6.3. bcrypt: use carefully with input limits

**bcrypt** is widely used with a cost factor. In common bcrypt libraries/formats, password inputs may be **limited to 72 bytes**; excess bytes may be truncated or rejected by the library. This is a **byte** limit, not a Unicode character count.

For instance, a 50-character Unicode password can exceed 72 bytes in UTF-8. Systems must define and test input-handling policies; never silently truncate passwords and treat distinct values as equivalent.

Never arbitrarily **pre-hash passwords with SHA-256 before bcrypt** to "bypass the limit" unless using a vetted scheme handling binary/encoding, NUL bytes, domain separation, and migration properly. In many new systems capable of running Argon2id, Argon2id avoids this constraint cleanly.

### 6.4. PBKDF2-HMAC: compatibility and compliance

**PBKDF2** applies a PRF such as HMAC-SHA256 repeatedly to derive bytes from password and salt. PBKDF2 is standardized, built into Java JCA/JCE, and fits certain compatibility/compliance mandates when deployed via approved modules.

Drawback: PBKDF2 **lacks memory-hardness like Argon2id or scrypt**. Therefore, when using PBKDF2, pay special attention to iteration counts, hardware cracking speed, and current security standards.

**Never take a PBKDF2 iteration count and plug it straight into Argon2id**: the parameters have completely different meanings and costs.

### 6.5. Practical comparison

| Criterion | Argon2id | scrypt | bcrypt | PBKDF2-HMAC |
| --- | --- | --- | --- | --- |
| Built specifically for passwords | Yes | Yes | Yes | Yes |
| Significant memory parameter | **Yes** | **Yes** | Not under the same modern memory-hard model | No |
| Parameters usually stored | Memory, time, parallelism, version | N/r/p or equivalent | Cost, version/prefix | PRF, iterations, salt, output length |
| Key caveats | Memory/latency and library choice | Memory/latency and tuning | Typically 72-byte input limit, cost | High iterations, not memory-hard |
| When to consider | New systems with library support | Suitable alternative needing memory-hardness | Existing systems with upgrade policy | Compatibility or explicit compliance requirements |

**Choices must stem from password protection requirements and operational capacity**, not merely convenience of an existing `hash()` function.

## 7. Storing password hash records for future upgrades

A sound record holds more than an opaque hash string without algorithm context. It needs **data sufficient to verify and upgrade** later.

Metadata design example:

```json
{
  "userId": "u-4825",
  "passwordScheme": "argon2id",
  "passwordHash": "$argon2id$v=19$m=...$<salt>$<hash>",
  "passwordUpdatedAt": "2026-11-01T10:00:00Z",
  "pepperVersion": "pepper-2"
}
```

Ellipses `...` and `<...>` are placeholders, not a ready-to-import format.

When a standard hash format already **embeds algorithm, salt, and parameters**, avoid contradictory duplicate metadata. `pepperVersion` is only needed if the system genuinely uses a pepper. Fields like `passwordUpdatedAt` serve operational policy and do not enter the password KDF unless explicitly designed.

### 7.1. Information that should exist in storage

- Algorithm and scheme version.
- Unique per-record salt (or salt embedded in hash string).
- Work factor, memory cost, parallelism, or equivalent parameters.
- Derived hash/output and scheme-compliant length.
- Pepper version if applicable, but **never store the pepper** alongside the hash.
- Password change history for controls, without storing plaintext passwords.
- Minimal migration/legacy metadata to track which records still need upgrading.

Hashes and salts remain **sensitive security data needing access control**. Not being plaintext does not mean databases/backups holding them can be exposed publicly.

### 7.2. Why is versioning necessary?

Parameters adequate today can become too weak in a few years; compliance standards or libraries can change as well.

For each record, the system must know whether it was produced by Argon2id, PBKDF2, or a legacy scheme. Upon successful user login, the service can **rehash the freshly supplied password under current configuration**, with a new salt, replacing the old record.

Never pick algorithms from client-supplied fields without a server-side allowlist; never let callers request lower costs by altering hash parameters on requests.

## 8. Java example: PBKDF2-HMAC-SHA256 in its proper role

The snippet below demonstrates using **JCA/JCE** to generate a random salt, derive a hash with PBKDF2-HMAC-SHA256, and compare outputs at login. This is an **educational PBKDF2 API example**, not a claim that PBKDF2 always outperforms Argon2id or that demo costs fit production.

**Why PBKDF2 in the Java snippet:** Java provides `SecretKeyFactory` with `PBKDF2WithHmacSHA256` in environments supporting that transformation. Argon2id should be invoked through a **vetted, chosen library**, avoiding custom algorithm implementations just for demo code.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Objects;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class Pbkdf2PasswordStorage {
    private static final String ALGORITHM = "pbkdf2-sha256";
    private static final String JCA_NAME = "PBKDF2WithHmacSHA256";
    private static final int SALT_BYTES = 16;
    private static final int HASH_BITS = 256;

    // Safety cap when parsing records, NOT a recommended cost for all
    // systems. Actual policy is configured by security and benchmarked
    // on the deployment environment.
    private static final int MAX_ITERATIONS = 2_000_000;

    private static final SecureRandom RANDOM = new SecureRandom();

    private Pbkdf2PasswordStorage() {}

    public record PasswordRecord(
            String algorithm,
            int iterations,
            byte[] salt,
            byte[] derivedHash
    ) {
        public PasswordRecord {
            Objects.requireNonNull(algorithm);
            Objects.requireNonNull(salt);
            Objects.requireNonNull(derivedHash);
            salt = salt.clone();
            derivedHash = derivedHash.clone();
        }

        @Override
        public byte[] salt() {
            return salt.clone();
        }

        @Override
        public byte[] derivedHash() {
            return derivedHash.clone();
        }
    }

    public static PasswordRecord create(char[] password, int workFactor)
            throws GeneralSecurityException {
        Objects.requireNonNull(password);
        validateIterations(workFactor);

        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt); // Fresh unique salt per hash creation.

        byte[] derived = derive(password, salt, workFactor);
        try {
            return new PasswordRecord(ALGORITHM, workFactor, salt, derived);
        } finally {
            Arrays.fill(derived, (byte) 0); // Clear buffer owned by method.
        }
    }

    public static boolean verify(char[] password, PasswordRecord record)
            throws GeneralSecurityException {
        Objects.requireNonNull(password);
        Objects.requireNonNull(record);

        if (!ALGORITHM.equals(record.algorithm())) {
            return false; // Never auto-fallback to weak schemes.
        }
        validateIterations(record.iterations());

        byte[] salt = record.salt();
        byte[] expected = record.derivedHash();
        if (salt.length != SALT_BYTES || expected.length != HASH_BITS / 8) {
            return false; // Reject malformed records.
        }

        byte[] actual = derive(password, salt, record.iterations());
        try {
            return MessageDigest.isEqual(actual, expected);
        } finally {
            Arrays.fill(actual, (byte) 0);
            Arrays.fill(expected, (byte) 0);
        }
    }

    private static byte[] derive(char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, HASH_BITS);
        try {
            return SecretKeyFactory.getInstance(JCA_NAME)
                    .generateSecret(spec)
                    .getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private static void validateIterations(int iterations) {
        if (iterations <= 0 || iterations > MAX_ITERATIONS) {
            throw new IllegalArgumentException("Invalid PBKDF2 iterations");
        }
    }
}
```

### 8.1. Application integration steps

Account creation:

```text
1. Receive password over HTTPS/TLS and validate input policies.
2. Server selects work factor from benchmarked security config.
3. hashRecord = Pbkdf2PasswordStorage.create(password, workFactor)
4. Save algorithm + iterations + salt + derivedHash in database.
5. Never log plaintext password or send password to analytics/tracing.
6. Clear application-owned char[] when no longer needed.
```

Login verification:

```text
1. Apply rate limiting/anti-bot checks before expensive KDF computations.
2. Look up password record by account; use generic error path if absent.
3. Read algorithm/parameters from record, check against server allowlist.
4. ok = Pbkdf2PasswordStorage.verify(password, record)
5. If ok: issue valid session and check whether rehash is needed.
6. If invalid: return generic login failure, log audit without password.
```

**Avoid holding passwords as long-lived `String` objects in the JVM wherever possible**. Java `String` is immutable and hard to scrub; `char[]` allows clearing buffers directly managed by application code. However, clearing a `char[]` **does not guarantee** all copies in libraries, request parsers, heap dumps, or native memory are wiped.

### 8.2. Limitations of the Java example

1. `MAX_ITERATIONS` above is only a **demo parsing cap**, not a minimum safe cost claim. Production requires **min/current/max** policies for supported records to block tampered records triggering excessive computation (DoS).
2. Records in the example hold structured fields only. Design **canonical serialization**, length bounds on salt/hash/base64, input limits, and error handling.
3. The KDF runs on sensitive data. Behavior depends on installed providers and crypto/JDK policies; test compatibility across deployment versions.
4. `password` variables must be controlled at HTTP and service boundaries; calling `spec.clearPassword()` wipes only one internal copy.
5. `MessageDigest.isEqual` compares cryptographic data more safely than `Arrays.equals`, yet **does not guarantee the entire protocol is free of timing side-channels**. Manage errors, account enumeration, rate limits, and uniform execution at the application level.
6. This example does not implement peppers, MFA, lockouts, breached-password checks, legacy migration, metrics, backups, or auditing.
7. Where Argon2id can be deployed reliably, prefer **Argon2id for new schemes** while retaining PBKDF2 only for records needing policy-approved compatibility.

## 9. Argon2id example at the service layer

Because Java has no single unified Argon2id API across all JDKs, the following is **pseudocode**—not specific to a particular library and **cannot compile verbatim**. It illustrates the responsibilities an application must handle.

```java
// PSEUDOCODE: pick a vetted Argon2id library.
PasswordHasher hasher = PasswordHasher.argon2id(
    approvedMemoryCost,
    approvedTimeCost,
    approvedParallelism
);

char[] password = readPasswordFromRequest();
try {
    // Hash string includes version, random salt, cost, and hash.
    String storedHash = hasher.hash(password);
    passwordRepository.save(userId, storedHash);

    // On login:
    boolean matches = hasher.verify(storedHashFromDatabase, password);
    if (matches && hasher.needsRehash(storedHashFromDatabase)) {
        String upgraded = hasher.hash(password);
        passwordRepository.compareAndSwapHash(
            userId, storedHashFromDatabase, upgraded
        );
    }
} finally {
    clearApplicationOwnedPasswordBuffer(password);
}
```

Checks when evaluating a real library:

- Does `hash` generate a fresh random salt automatically; does output follow PHC format with embedded parameters?
- Does `verify` **validate versions and reject malformed inputs** per policy?
- Does `needsRehash` evaluate current algorithm/version and costs accurately?
- Are memory/time/parallelism configurable from benchmarks?
- On wrong passwords or malformed records, does the API introduce huge timing/error differences enabling account enumeration?
- Does the library have releases, test vectors, update cadence, and support for your target runtime platforms?

**Never build custom Argon2id by looping SHA-256 or allocating a big RAM array.** A memory-hard password KDF is a rigorously specified algorithm, not a "hash slowed down by sleeping."

## 10. Pepper: an extra protection layer and secret lifecycle

A **pepper** is a server-held secret added during creation/verification of password records. Its goal is raising a barrier against an attacker **who stole only the database containing hashes and salts**, without stealing the pepper.

One conceptual design applies a **pepper-keyed HMAC** over the password KDF output, with versioning and format validation:

```text
password + salt
      |
      v
Argon2id / password KDF
      |
      v
derived password hash
      |
      +-- HMAC(pepper key, derived hash + context/version)
      |
      v
stored verifier + salt + cost + pepperVersion
```

This is a **mental diagram**, not a literal protocol spec to copy verbatim. If used, pick an evaluated pepper architecture with **domain separation**, version handling, and error handling; never invent ad-hoc key addition/concatenation to replace a password KDF.

### 10.1. Where should a pepper live?

- Never store a pepper in the same table, same easily readable backup, or same access boundary as password hashes.
- Protect using a **secret manager, KMS/HSM, or corresponding secret infrastructure**.
- Restrict usage by workload identity and environment; do not grant DB admins implicit read access to peppers.
- Audit permission changes, secret accesses, or cryptographic API calls as supported by the platform.
- Maintain fallback, recovery, and rotation plans matching login service availability.

**KMS does not automatically make every pepper non-exportable.** If an app retrieves plaintext peppers via a secret manager API, runtime memory can access the secret. If an HSM/KMS runs HMAC internally, evaluate APIs, latency, quotas, and data boundaries. Putting KMS HMAC calls in the login path can heavily affect login latency and key-service request volume.

### 10.2. Rotating peppers is not simple

A password hash is a function of the **original password**, salt, cost, and extra secrets. Without **plaintext passwords**, systems normally **cannot regenerate a new verifier under a different pepper** solely from stored hashes/metadata, unless a design explicitly provides a transform layer enabling it.

Viable strategies depending on architecture:

1. Maintain **controlled** pepper versions during a transition window.
2. When users log in successfully, verify under the old pepper and generate a new verifier under the current pepper, updating salt and cost too.
3. Set migration deadlines; inactive accounts may require **password resets** per policy.
4. If a pepper **leaks**, assess scope urgently and consider forced password resets; never treat changing versions alone as fixing everything.
5. Never retain old peppers indefinitely just to avoid operational impact.

**Distinguish pepper compromise from salt compromise:** salts are designed to be public. Peppers are secrets requiring full lifecycle governance like cryptographic keys.

## 11. Workflows for creating, verifying, and upgrading password hashes

### 11.1. Registration or password change

```mermaid
flowchart TD
    A["Receive password over TLS"] --> B["Check policy, length, and blocklist"]
    B --> C["Select approved scheme/cost"]
    C --> D["Generate random salt for new record"]
    D --> E["Password KDF: Argon2id or chosen solution"]
    E --> F["Pepper layer if enabled and approved"]
    F --> G["Store hash/verifier, salt, params, version"]
    G --> H["Scrub owned buffers, never log password"]
```

**Important:** strong password policies should prioritize **allowing sufficient length**, supporting password managers/passphrases, and checking against breached or overly common password blocklists per policy. Avoid arbitrary composition rules (forcing one symbol, uppercase, digit...) that hurt usability and push users toward predictable patterns.

Password hashes **must never be reused** as AES/DEK keys, HMAC keys, or signing keys. When a password protects a data key in an end-to-end encrypted system, that is a **separate password-based key derivation/encryption design** with different threat models and recovery rules—not reusing login verifiers as encryption keys.

### 11.2. Login verification

```mermaid
flowchart TD
    A["Login request"] --> B["Rate limiting and abuse controls"]
    B --> C["Read password record by identity"]
    C --> D["Validate format, scheme/version/cost against allowlist"]
    D --> E["Compute verifier from entered password and stored salt/cost"]
    E --> F{"Safe match?"}
    F -->|"No"| G["Return generic error, log metric/audit"]
    F -->|"Yes"| H{"Scheme/cost outdated?"}
    H -->|"Yes"| I["Rehash with current scheme/cost and fresh salt"]
    H -->|"No"| J["Create valid session, enforce MFA if needed"]
    I --> J
```

To curb **account enumeration**, return uniform error messages for nonexistent accounts and wrong passwords. A dummy KDF check against a valid dummy record when an account is absent—calibrated via benchmarks—can shrink timing discrepancies; watch DoS exposure and never rely on it alone.

**Never compare plaintext passwords** against anything in the DB. The right flow **computes a fresh verifier per record** and matches results, creating sessions only after all mandatory authentication checks pass.

### 11.3. Why is upgrade-on-login useful?

When security wants to raise cost or move from `bcrypt`/`PBKDF2` to `Argon2id`:

- The user enters their password during a successful login.
- The server **temporarily holds the original password in memory** to verify.
- After verifying the old record, the server creates a **new hash using the current scheme and a fresh salt**.
- Persist the update via conditional write (*compare-and-swap*) so concurrent password changes aren't overwritten.
- Subsequent logins follow only the new scheme path.

This reduces the need to force every user to reset passwords at once. However, accounts that **never log in** stay un-upgraded; set deadline policies, track progress, and plan resets for lingering legacy records.

## 12. Upgrading from legacy MD5/SHA-1/SHA-256 to a password KDF

A legacy system may store `SHA256(password)`, `MD5(password)`, or a salted SHA variant run only a few rounds. You cannot migrate to Argon2id by "renaming columns" or deterministically converting all existing hashes into native password hashes without the passwords.

### 12.1. Migration roadmap

| Step | Action | Success criteria |
| --- | --- | --- |
| **Inventory** | Identify legacy schemes, formats, charsets, salts, and data/backup locations | Know which records use which algorithm |
| **Harden upfront** | Add rate limits, MFA where suitable, credential stuffing detection | Curb online risk during migration |
| **Choose new scheme** | Argon2id/scrypt or approved option; benchmark parameters | Meets performance, security, and operability targets |
| **Version records** | Clearly separate `legacy_sha256`, `bcrypt`, `argon2id` | Never guess from ambiguous lengths/prefixes |
| **Constrain legacy verify** | Permit legacy verification only for legacy-typed records, with rate limits and logs | Zero new password records created under old algorithms |
| **Rehash on verify** | Create new hash with current salt/params, update conditionally | Records upgrade seamlessly without breaking logins |
| **Handle dormant accounts** | Prompt/force password change after risk-aligned deadlines | Legacy record count steadily drops |
| **Retire legacy code** | Once valid dependencies end, delete legacy hashing paths and update runbooks | Zero code paths can revert to direct SHA/MD5 |
| **Backups/recovery** | Test restores, align schema and migration policies | Backups remain usable |

### 12.2. Why not simply compute Argon2id(SHA256(password))?

It can be tempting to "feed old DB hashes into Argon2id and store the result." That **is not equivalent** to `Argon2id(password)`:

- The real input becomes the **legacy hash**; anyone who already stole old SHA-256 hashes could treat that hash itself as a secret for matching or login depending on implementation.
- Weaknesses and guessability of the old mechanism do not vanish; if an attacker already cracked passwords earlier, original passwords remain exposed.
- Verification and versioning paths become convoluted with input-type hazards.
- Gives zero assurance that users chose stronger new passwords.

Temporary **wrapping of legacy hashes** exists as a transitional mitigation, though it needs dedicated evaluation and explicit intermediate-state tracking; prefer **rehashing original passwords on successful login** or forcing password resets when needed.

### 12.3. Avoid uncontrolled mass password resets

If a hash breach poses high risk or the algorithm was egregiously weak, organizations may need to **force password resets**, yet must design short-lived, single-use, high-entropy reset tokens with attempt limits and leak prevention across logs/URLs/analytics. Reset flows must also defend against email/phone takeover, emit security notifications, and invalidate old sessions where appropriate.

**Never email new plaintext passwords** or store reset tokens without TTLs/rate limits. Password resets are part of the authentication lifecycle, not a way to recover hashed plaintext passwords.

## 13. Resource control and denial-of-service risks

The more CPU/RAM a password KDF consumes, the more resources each login request costs. Attackers can exploit this exact property by flooding login endpoints to exhaust resources.

### 13.1. Choosing costs via benchmarks

Before configuring production:

1. Benchmark on **realistic deployment hardware** (CPU, RAM, containers/VMs, concurrent load).
2. Define p50, p95/p99 latency budgets for login, signup, and reset.
3. Rate-limit verification requests by IP, account, and device/risk signals per policy; add queues/concurrency caps.
4. Define **RAM per hash** caps and max concurrent hash operations; for Argon2id/scrypt, this is a critical variable.
5. Enforce maximum parameter thresholds when reading **stored records** so tampered records cannot trigger excessive costs.
6. Monitor CPU, memory, GC, timeouts, KMS/secret manager errors (if peppered), and failed verification rates.
7. Review/raise costs as hardware and threat landscapes evolve, paired with rehash plans.

**Never use `Thread.sleep(...)` instead of slow password hashing.** Application-layer delays may throttle online endpoints, yet attackers holding stolen hashes run the original fast algorithm offline without sleeping.

### 13.2. Intentional password length limits

Allowing long passwords benefits passphrases and password managers. Still, enforce a **reasonable, documented maximum input length** so multi-megabyte requests cannot exhaust memory/parsers.

Never silently truncate bytes/Unicode. If applying Unicode normalization, keep policies consistent and versioned; changing normalization after hash creation can lock out users entering what they believe is the exact same password.

With bcrypt, check the implementation's **byte** limit; with PBKDF2 or other KDF libraries, verify `char[]`/`String`-to-byte conversion and cross-provider compatibility.

## 14. Password hashes, peppers, and the cryptographic key lifecycle

Password storage connects directly to system **key management**.

### 14.1. Cryptographic assets to classify accurately

| Asset | Secret? | How to manage? |
| --- | --- | --- |
| **Plaintext password** | **Yes** | Exists only transiently during input/verification; never store or log |
| **Salt** | No | CSPRNG, unique per record, stored with hash |
| **Password hash/verifier** | Not equivalent to plaintext password, yet sensitive data | Restrict database/backup reads and exports; audit |
| **Pepper key (if used)** | **Yes** | KMS/HSM/secret manager, least privilege, rotation, backup/DR |
| **Database/backup encryption DEK** | **Yes** | Symmetric key for at-rest data encryption; managed via KEK/KMS and own lifecycle |
| **KEK/master key** | **Yes** | Protects DEKs; permission policies and auditing |
| **Signing/TLS keys** | Private key is **secret** | Used for auth/signing/transport protection; never as password KDF |
| **Reset token** | **Yes** while valid | High randomness, TTL, single-use, restrict logging, revoke on use |

**Never use a password hash as a DEK** to encrypt customer data, or share a single pepper key across unintended purposes. Purpose and permission separation are core key management principles.

### 14.2. Database encryption does not replace password hashing

Many systems enable **transparent database encryption (TDE)** or encryption at rest via DEK/KEK in KMS/HSM. This mitigates risks like stolen drives or unauthorized raw backups, yet **does not adequately protect** if an attacker obtains decrypted database exports via an authorized account.

Therefore, an appropriate password KDF remains essential. Two defense layers stop **two different attack vectors**:

- **At-rest encryption:** protects data when lacking decryption rights at the storage layer.
- **Password hashing:** raises the cost of recovering passwords from **leaked verifiers**.

A KMS/HSM-protected pepper is an optional third layer where operations fit, without removing responsibilities to secure the database or restrict pepper access.

### 14.3. Pepper lifecycle and dependent data

```mermaid
flowchart TD
    A["Approve pepper key (if used)"] --> B["Generate via CSPRNG/KMS/HSM"]
    B --> C["Provision usage permissions to workloads"]
    C --> D["Use in approved password verifiers"]
    D --> E{"Rotation due or exposure suspected?"}
    E -->|"No"| D
    E -->|"Yes"| F["Create new pepper version, restrict old secret"]
    F --> G["Upgrade-on-login / password reset per policy"]
    G --> H["Reconcile records still tied to old pepper"]
    H --> I["Destroy old secret after approval and dependency checks"]
```

**Pepper backups, recovery, and destruction** must account for user login continuity. Losing an old pepper while verifiers still depend on it can **prevent users from verifying passwords**. Plan DR, temporary version retention, and reset policies accordingly.

### 14.4. Role of KMS/HSM

- **KMS/secret manager** can store peppers as secrets delivered to authorized workloads; plaintext secrets may then reside in application memory.
- **HSM** or KMS APIs can execute HMAC with non-exportable keys if supported, reducing raw key exposure; however, apps permitted to call the API can still **abuse the capability** if IAM is overly broad.
- **Envelope encryption** can protect backups containing password verifiers using DEKs and KEKs, yet never substitutes for password hashing.
- **Digital signatures** can verify integrity of distributed configuration/password policy bundles, yet cannot make `SHA256(password)` slower.

Auditing must capture key/secret admin events, IAM changes, cryptographic API metadata where supported, and password KDF policy updates. **Never log passwords, peppers, DEKs, or KDF inputs.**

## 15. Common vulnerabilities

| Mistake | Impact | Fix |
| --- | --- | --- |
| **Single-pass `SHA256(password)`** | Very fast offline guessing | Use costed password KDF with unique salts |
| **`SHA512(globalSalt + password)`** | Shared salt and fast hash | Unique CSPRNG salt + Argon2id or suitable scheme |
| **Arbitrary custom SHA loops** | Lacks modern password-hashing properties | Use standard algorithms / vetted libraries |
| **Swapping MD5 for SHA-256 and stopping** | Dictionary attacks still succeed | Migrate to password KDF |
| **Storing AES-encrypted passwords with shared key** | Losing key exposes all plaintext passwords | Never store reversible form; hash to verify |
| **Confusing salt with secret** | Unnecessary secret dependencies, harder rotation | Store salt alongside hash; keep pepper separate if used |
| **Storing pepper in the same DB as hashes** | DB leak exposes both pepper and verifiers | Separate storage and permissions via KMS/HSM/secret manager |
| **Unbenchmarked low Argon2id costs** | Offline cracking easier than security targets | Tune costs via benchmarks and periodic reviews |
| **Huge Argon2id memory without concurrency caps** | Login flood exhausts RAM | Rate limits, concurrency caps, input/cost limits |
| **bcrypt silently truncating at 72 bytes** | Different passwords verify identically | Verify library byte limits and input policy |
| **Omitting algorithm/params/version** | Cannot rehash or migrate safely | Use PHC format or explicit metadata |
| **Skipping validation of stored hash records** | Tampered records cause DoS or fallback | Validate format, scheme allowlist, and cost bounds |
| **Overly detailed failed-login messages** | Leaks account existence | Generic errors and monitoring |
| **No credential stuffing defenses** | Strong hashes bypassed when attackers already know passwords | MFA, risk controls, rate limiting |
| **Logging passwords in requests/exceptions/traces** | Direct leakage bypassing safe hashing | Redact sensitive auth data across pipelines |
| **Never testing pepper restore** | Lost key causes mass login failures | Run DR drills, version management, reset policy |
| **Rehashing via SHA256(passwordHash) as Argon2id migration** | Not equivalent to hashing original password | Rehash on valid login or reset |
| **Thinking strong hashes stop weak passwords** | Common user passwords still get guessed | Password blocklists, passphrases, and MFA where suitable |

## 16. Case study: upgrading a login service from SHA-256

An inventory application has 200,000 accounts. Years ago, it stored unsalted `SHA256(password)` in the database. The engineering team wants to migrate to a modern mechanism without locking out all users.

### 16.1. Initial assessment

Main risks:

1. Two users with the same password share identical hashes.
2. Leaked databases/backups let attackers crack many passwords offline.
3. Existing rate limits throttle only online login requests, not offline cracking on stolen DB copies.
4. Dormant accounts that rarely log in will remain un-upgraded under upgrade-on-login alone.
5. `SHA256` copies may exist across places (primary DB, reports, snapshots, backups, sync services) needing inventory.
6. If cracked passwords were reused on other services, impact extends beyond this system.

### 16.2. Target design

- **New signups/password changes:** create records exclusively using Argon2id (or approved scheme), unique salts, benchmarked costs, and standard versions.
- **Legacy record logins:** verify via old SHA-256 path strictly when record type is legacy; on success, rehash the freshly supplied password with the new scheme and fresh salt.
- **Nonexistent accounts:** responses avoid leaking account existence, paired with request throttling.
- **MFA/password blocklists:** strengthen protection against online abuse and weak passwords.
- **Migration tracking:** metrics on remaining legacy records and schedule for handling dormant accounts.
- **Backups and governance:** protect DB/verifiers via access controls, logging, and at-rest encryption; keep peppers (if used) out of hash backups.
- **If DB compromise is suspected:** respond per risk level, notify/recommend password resets, and assess credential reuse impact rather than quietly raising costs.

### 16.3. Illustrative migration flow

```text
login(username, password):
    enforceRateLimitAndRiskControls(username)

    record = database.findUser(username)
    if record not found:
        runApprovedDummyVerification()
        return genericAuthenticationFailure

    if record.scheme == "legacy-sha256":
        valid = legacyVerifySha256(password, record.hash)
    else if record.scheme == "argon2id":
        valid = argon2idVerify(record.hash, password)
    else:
        return genericAuthenticationFailure

    if not valid:
        auditFailureWithoutSecrets()
        return genericAuthenticationFailure

    if record.scheme != "argon2id" or needsRehash(record):
        newRecord = argon2idHashWithFreshSalt(password, currentPolicy)
        database.compareAndSwapPasswordRecord(
            username, record.version, newRecord
        )

    enforceMfaIfRequired()
    createSessionAfterAllChecks()
```

This snippet is **pseudocode**, omitting production details like Unicode password encoding, transactions, session revocation, policy thresholds, legacy cleanup paths, or concurrent update handling. In real deployments, **legacy SHA-256 verification must be strictly scoped by record type and retired on schedule**; never let callers request fallback to weak schemes.

### 16.4. Completion criteria

- Zero new accounts store raw SHA/MD5; zero code paths write legacy schemes.
- Every password record includes version/salt/params and verifies cleanly after deploys and restores.
- Legacy record counts trend down in metrics, with a reset plan for remaining accounts.
- Benchmarks meet latency/CPU/RAM targets under expected and burst loads.
- Login paths enforce rate limiting, MFA/risk controls, and secret-free logging.
- Old and new records pass compatibility tests; zero login bypasses from fallback/parsing bugs.
- Pepper protection policies (if used) are reviewed, restore-tested, and access-controlled.

## 17. Testing and auditing implementations

### 17.1. Required test suite

| Test | Expected outcome |
| --- | --- |
| Same password, two random salts | Different hashes/encoded records |
| Valid password | Verification succeeds |
| Password off by one character | Verification fails |
| Record with tampered salt/hash/cost | Rejected or verification error per policy |
| Record with iterations/memory exceeding limit | Safely rejected before excessive allocation |
| Unicode passwords and multi-byte chars | Valid inputs verify consistently across versions |
| Very long / oversized password | Explicit policy handling, no silent truncation |
| bcrypt password over 72 bytes (if used) | Library behavior known and tested |
| Nonexistent account | Does not clearly disclose existence via errors/timing beyond tolerances |
| Flood of failed logins | Rate limits, resource caps, and alerts engage |
| Success with legacy hash | Rehashed with fresh salt, new scheme, conditional update |
| Concurrent login requests | Newer password record not overwritten |
| Old pepper version | Verifies/migrates or resets per plan |
| Restored database/secret manager | Historical record logins and checks work in DR |
| Log/trace dumps | Contain zero plaintext passwords, peppers, or sensitive keys |

### 17.2. Metrics to monitor

- Record breakdown by `algorithm/version/cost`, especially remaining legacy records.
- p50/p95/p99 latency of hash/verify operations and CPU/RAM pressure.
- Failed requests by account/IP/risk signal to spot password spraying.
- Requests rate-limited/denied before spending KDF resources.
- Rehash-on-login counts and migration errors.
- Pepper/KMS/HSM errors (if used) and recovery status.
- Changes to password hashing policies, libraries, or versions.
- Backup/restore coverage and turnaround on accounts requiring resets.

**Never log passwords or full hashes** to track these metrics. Store algorithm metadata, timings, non-secret error codes, controlled request IDs, and aggregate statistics.

### 17.3. Roles and responsibilities

| Role | Responsibility | Should NOT have |
| --- | --- | --- |
| **Application developer** | Implement schemes, encoding, verify/rehash, tests | Access to read production peppers solely for debugging |
| **Security engineer** | Set policy/costs, assess risk, approve migrations | Ability to bypass audits when accessing resources |
| **Platform/SRE** | Benchmark performance, rate limits, KMS/secret manager availability | Logging passwords or peppers into telemetry |
| **DB administrator** | Operate backups and data access controls | Implicit access to read peppers or plaintext passwords |
| **Auditor/SOC** | Monitor policy changes, anomalies, and evidence | Permissions to decrypt or issue passwords |
| **Incident responder** | Investigate DB/secret leaks, revoke permissions, coordinate resets/rotation | Secret access beyond incident scope |

## 18. Self-check exercises

**Question 1.** A system stores `SHA256(password)`, yet every account enforces MFA. Can the fast-hash problem be ignored?

**Hint:** No. MFA reduces online risk, yet leaked hashes let attackers guess offline. Users may also reuse passwords across other services; an appropriate password KDF is still required.

**Question 2.** Two accounts share a password with unique salts, both stored via Argon2id. Must their hashes match?

**Hint:** No. Different salts intentionally produce different verifiers even for identical passwords. Salts need not be secret.

**Question 3.** Ops adds `salt = username` and runs `SHA256(salt || password)` once. Is the biggest problem solved?

**Hint:** Not yet. Usernames are predictable and SHA-256 remains very fast. You need unique random salts and a costed password KDF.

**Question 4.** A team picks Argon2id with 2 GiB memory cost per verify on a server handling thousands of concurrent logins. Is "more RAM always safer"?

**Hint:** Not unconditionally. Excessive cost enables DoS and outages. Benchmark costs, enforce concurrency caps, rate limits, and resource limits.

**Question 5.** A database containing hashes and the pepper key sit in the same backup with identical access rights. Does the pepper retain substantial benefit if the backup is stolen?

**Hint:** Its benefit drops dramatically, since an attacker steals both verifiers and the secret. Separate pepper storage/permissions and protect backups.

**Question 6.** A system uses bcrypt and accepts 100-character Unicode passwords without checking byte counts. What is the risk?

**Hint:** Some bcrypt implementations enforce a 72-byte limit; passwords may be truncated or rejected, altering verification semantics. Define explicit handling policies and test your library.

**Question 7.** An organization upgrades from legacy PBKDF2 to Argon2id. Can all old hashes be converted to Argon2id(password) without knowing plaintext passwords?

**Hint:** No. You usually need the original password at login to rehash, or a reset flow. Wrapping old hashes is not equivalent to hashing original passwords under the new scheme.

**Question 8.** A user enters the right password and verification succeeds, while the record still uses a low cost. When is the right time to upgrade?

**Hint:** Right after successful verification, within the same flow or safe task while plaintext password is still available—rehash with current policy and fresh salt via conditional update so newer changes aren't overwritten.

**Question 9.** If an application encrypts the whole database with AES-256 and keeps the KEK in an HSM, can it store MD5(password) because at-rest encryption suffices?

**Hint:** No. If a privileged DB user or decrypted export exposes verifiers, attackers still crack MD5 offline. At-rest encryption and password KDFs address different risks.

**Question 10.** A new release deploys a pepper with no rotation or recovery plan. What operational risks arise?

**Hint:** Losing the pepper can lock out many accounts; leaking the pepper is hard to remediate without versioning and migration/reset plans. Peppers must follow a full secret lifecycle.

**Question 11.** Why doesn't `HMAC-SHA256(password)` with a secret key automatically replace Argon2id?

**Hint:** HMAC is a keyed authentication primitive built to be fast. If the HMAC key leaks, password guesses run very fast. HMAC can serve properly as an extra pepper layer, yet a dedicated password KDF is still required.

**Question 12.** Since hashes and salts are stored together in a record, attackers can read the salt—so isn't salt "useless"?

**Hint:** No. Salts are **designed to be public**. They block identical hashes and shared precomputed tables, without being the sole barrier; the password KDF supplies per-guess cost.

## 19. Takeaways

1. **Never use plain fast hashes for passwords.** Direct MD5, SHA-1, SHA-256, or SHA-512 enable cheap offline guessing; homemade multi-round hashes do not replace password KDFs.
2. **Password hashing is a specialized area of hashes/MACs:** choose **Argon2id** when suitable, or scrypt, bcrypt, PBKDF2-HMAC per system constraints; store **unique salt, parameters, version, and derived verifier**.
3. **Salts need not be secret; peppers must be managed as secret keys.** Peppers are only an extra layer; if used, separate storage, restrict rights, audit, and prepare rotation and DR.
4. **Work factors must be benchmarked**, factoring CPU/RAM, concurrent logins, DoS exposure, and cost-increase plans; never copy a fixed number blindly across environments.
5. **Never store or recover plaintext passwords.** Verify solely via KDF; password resets need proper token/identity flows. Never log passwords through apps, proxies, or telemetry.
6. **Upgrade legacy records by version**, scope legacy verification tightly, rehash original passwords after valid logins, or reset remaining accounts needing handling.
7. **Strong hashes do not replace MFA/rate limits.** Defending against offline cracking, credential stuffing, and password spraying are distinct pieces of authentication security.
8. **Key management and auditing remain vital:** protect backup DEK/KEK, protect peppers in KMS/HSM if used, monitor IAM, and update policies as technology evolves.

### References for deeper study

- **RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications:** Argon2 specification, variants, and security parameters.
- **RFC 7914 — The scrypt Password-Based Key Derivation Function:** scrypt model and parameters.
- **RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1:** standardization basis for PBKDF2 and password-based constructs.
- **NIST SP 800-63B — Digital Identity Guidelines, Authentication and Lifecycle Management:** current guidelines for protecting verifiers and authentication.
- **OWASP Password Storage Cheat Sheet:** guidance on selecting Argon2id, scrypt, bcrypt, PBKDF2, salts/peppers, and upgrades.
- **OWASP Authentication Cheat Sheet:** login controls, authentication errors, abuse prevention, and password policies.
- **NIST SP 800-57 Part 1:** lifecycle management principles for keys and related secrets.

In real implementations, consult the **latest versions** of reference specifications, evaluate library/JDK capabilities and compliance constraints, and benchmark on your running infrastructure. This lesson provides the technical framework; password KDF costs and parameters must be confirmed under your system's policy.
