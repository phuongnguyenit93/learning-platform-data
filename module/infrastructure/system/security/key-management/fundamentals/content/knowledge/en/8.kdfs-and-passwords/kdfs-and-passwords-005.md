# Argon2 — Memory-hard key derivation and password hashing function

In the **KDFs and Passwords** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **Argon2** is a family of *password hashing* and *password-based key derivation* algorithms designed to make large-scale password guessing expensive in both **computation time** and **memory**. Unlike plain SHA-256, Argon2 provides tunable cost parameters that help systems balance legitimate processing latency against resistance to offline password-guessing attacks.

Argon2 **is not an encryption algorithm**, is not a digital signature, and does not replace **KMS/HSM**. When storing passwords, applications persist a **hashed verifier and metadata**, never plaintext passwords or keys that can be decrypted back into the password. When Argon2 is used to derive a key from a password to protect a file, its output serves as **key material** and must enter a proper key management lifecycle covering authenticated encryption, backups, and recovery.

This lesson connects Argon2 to hashing, MAC/HMAC, KDFs, symmetric cryptography, digital signatures, access control, auditing, envelope encryption, and key management in production systems.

## 1. Learning objectives

After this lesson, you can:

- Explain why passwords require **cost-tunable password hashing** rather than SHA-256 or a single HMAC call.
- Distinguish **Argon2d**, **Argon2i**, and **Argon2id**, and choose the variant suited to the threat model.
- Understand the roles of **salt**, output length, algorithm version, and the three core parameters `m` (memory), `t` (time/passes), and `p` (parallelism).
- Read a **PHC string** hash representation and correctly implement registration, login verification, and parameter upgrades.
- Design systems that resist offline attacks without exhausting resources under concurrent login traffic.
- Distinguish **salt**, **pepper**, **DEK/KEK**, HMAC keys, and secrets managed inside KMS/HSM.
- Apply Argon2id in Java using a selected external library while recognizing the limitations of educational examples.

## 2. The root problem: passwords usually have low entropy

When a system stores `SHA256(password)`, an attacker who steals the database can compute SHA-256 across millions of candidate passwords and compare them against stored digests. SHA-256 offers strong preimage resistance for **random inputs with sufficient entropy**, yet human-chosen passwords are rarely as random as an AES-256 key.

Example:

```text
User enters:          password = "guessable-password"
Flawed design:        stored = SHA256(password)

After a database leak:
Attacker tests:       SHA256("123456"), SHA256("password"), ...
If it matches stored: password guessed without querying the server.
```

Adding a random salt and hashing fast once defeats shared precomputed hash tables, yet **fails to make each individual guess costly enough**. Argon2 solves this through *memory-hardness* and tunable parameters.

| Scenario | Security problem | More suitable primitive |
| --- | --- | --- |
| Storing password verifiers at account registration | Resisting offline guessing if the database leaks | **Argon2id** or policy-approved password hashing |
| Proving a request came from a partner holding a shared secret | Message authentication and tamper resistance | **HMAC-SHA256** or protocol MAC, plus replay protection |
| Signing a JWT or software manifest | Signature verification via trusted public key | **RSA-PSS, ECDSA, or Ed25519** per protocol |
| Checking that a file matches a trusted digest | Verifying integrity of data bytes | **SHA-256/SHA-3** or modern standard hash |
| Deriving child keys from a high-entropy root secret | Separating keys by purpose | **HKDF** per protocol |
| Encrypting data that may later need decryption | Confidentiality and integrity protection | **AES-GCM/AEAD**, DEK/KEK, envelope encryption |

**Do not use Argon2 in place of every hash:** intentionally consuming memory and CPU makes Argon2 unsuitable for hashing large files or routine request payloads. It targets problems with guessable secret inputs or password-based key derivation.

## 3. How Argon2 works conceptually

Argon2 takes a password and salt along with parameters, then fills and accesses a working memory region according to the algorithm's rules. The output is a byte string of the specified length. Requiring substantial memory raises the cost for attackers attempting many parallel guesses on GPUs/ASICs or rented infrastructure.

```mermaid
flowchart TD
    A["Password (bytes per specified encoding)"] --> ARGON["Argon2id"]
    S["Unique random salt per record"] --> ARGON
    P["m: KiB memory, t: passes, p: lanes"] --> ARGON
    V["Algorithm version and tag length"] --> ARGON
    ARGON --> O["Output hash / derived bytes"]
    O --> PHC["Store verifier and metadata in PHC format"]
    O --> KDF["Or use as key material per dedicated protocol"]
```

Argon2 divides memory into *lanes* for processing. Increasing memory parameter `m` generally raises RAM per hash; increasing `t` generally increases computation time; `p` sets algorithm-level parallelism. These three parameters **interact with one another**—you cannot simply maximize one without considering latency and infrastructure limits.

Argon2 does not promise immunity against all GPUs, ASICs, side channels, or adversary optimizations. The goal is creating a **significant economic cost per guess** while keeping latency and throughput acceptable for legitimate users.

### 3.1. Argon2d, Argon2i, and Argon2id

| Variant | Memory access pattern | Strengths/limitations | Usage scope |
| --- | --- | --- | --- |
| **Argon2d** | Primarily depends on the data being processed (*data-dependent*). | Harder for certain parallelization strategies, but may introduce side-channel risks via memory access patterns. | Not the default choice for password hashing when adversaries can observe execution environments. |
| **Argon2i** | Memory accesses independent of secret data in parts designed as *data-independent*. | Aims to reduce side-channel risk, with security/performance trade-offs depending on configuration. | Specific cases with targeted side-channel threat models. |
| **Argon2id** | Combines *data-independent* access initially and *data-dependent* access later. | Balances side-channel resistance with offline guessing cost. | **Widely preferred, generally recommended for new password hashing.** |

**Argon2id is a distinct variant name, not a lightweight version of Argon2i.** During the first part of the initial memory fill pass, Argon2id uses data-independent addressing; the remaining portions are data-dependent per the specification. Therefore, never describe Argon2id as "completely constant-time" or immune to all side channels.

Choices should follow approved profiles/standards and the capabilities of the selected library. Never alter algorithm internals to invent a "custom company Argon2id."

### 3.2. What are parameters `m`, `t`, and `p`?

| Parameter | Unit and meaning | Impact when changed | Notes |
| --- | --- | --- | --- |
| **`m` — memory cost** | Typically configured in **KiB** of working memory. | Increases RAM required per hash, potentially raising attacker cost. | `m=65536` is **64 MiB**, not 65,536 MiB. |
| **`t` — time cost** | Number of processing passes (*passes/iterations*) over memory per algorithm. | Increases computational work and typically runtime. | Not equivalent to "SHA-256 rounds" in PBKDF2. |
| **`p` — parallelism** | Number of parallel *lanes* at the algorithm level. | Affects how the algorithm partitions and processes memory; can improve single-hash throughput on capable hardware. | Not the count of concurrent HTTP requests; **`m` is the total memory budget of one hash**, not multiplied by `p`. |
| **Salt length** | Number of random salt bytes. | Ensures records use distinct salts with overwhelming probability. | A common choice is **16-byte salt** from a CSPRNG. |
| **Output/tag length** | Number of output bytes. | Sets the length of the verifier or key material output. | E.g., **32 bytes**; select per protocol/library. |
| **Algorithm version** | Argon2 format/math version. | Must remain compatible with previously stored records. | PHC typically uses `v=19` (decimal for version `0x13`). |

The illustrative setting **`m=65536`, `t=3`, `p=1`** represents roughly **64 MiB of working memory**, three passes, and one lane. This is an **example configuration for understanding parameters**, not a fixed security threshold for every system in 2026. Tune according to actual hardware, load, compliance rules, and risk model.

### 3.3. Selecting parameters under real conditions

Your process should include:

1. Defining target **per-login latency** and peak-load capacity.
2. Testing Argon2id profiles across multiple `m` and `t` values based on an evaluated baseline rather than picking random numbers.
3. Measuring in production or a production-equivalent environment: CPU, RAM, container limits, instance count, NUMA/hypervisor effects, and resource scheduling.
4. Checking **P95/P99 latency**, concurrent logins, RAM consumption, swap activity, and queue times.
5. Selecting a configuration costly enough for adversaries while enforcing **concurrency limits** to prevent external callers from DoS-ing the login endpoint.
6. Storing version and parameters with the verifier so costs can be safely increased as hardware and guidance evolve.

For instance, 100 concurrent Argon2 computations at 64 MiB require at least roughly **6.25 GiB of working memory** for hashing alone, before counting the application, runtime, and libraries. **Concurrent requests** multiply system-wide RAM demand; never confuse concurrency with per-hash `p`.

Never let clients dictate `m`, `t`, and `p` for registration/verification endpoints. When reading PHC hashes from external sources or potentially tampered databases, **validate parameter bounds before allocating RAM** so an enormous `m` cannot exhaust memory.

## 4. Salt, pepper, and password verifiers

### 4.1. Unique random salt per record

**Salt** is a random value fed into password hashing so two users with the same password normally produce **different hashes**. Salt does not need to be secret; it is usually stored **alongside the verifier**.

```text
Account A:
  password = same password
  salt = 16 random bytes #A
  Argon2id(password, salt A, params) -> hash A

Account B:
  password = same password
  salt = 16 random bytes #B
  Argon2id(password, salt B, params) -> hash B

Result: hash A normally differs from hash B.
```

Do not use a system-wide constant salt, do not substitute email or user ID as a **randomness source**, and do not reuse an old salt when actively changing a password. Use a **CSPRNG** and let a safe password hashing library generate salts via its standard API when appropriate.

Salt defeats precomputed lookup tables and inhibits direct cross-record correlation, yet **does not hide a weak password** from someone testing candidates against the stored salt.

### 4.2. Pepper is a secret with a lifecycle

**Pepper** is an additional server-level or domain-managed secret stored **separately from the database**. Pepper can raise the barrier against an attacker who obtains only a password verifier dump without compromising the separate secret store.

A common illustrative construction:

```text
password, random salt
          |
          v
   Argon2id(password, salt, params) -> derived verifier
          |
          v
HMAC(pepperKey, domain || derived verifier) -> stored verifier tag
```

This is a **conceptual diagram**; production implementations require a standardized design for format, metadata storage, pepper key versioning, and verification mechanics, along with an appropriate library and architecture. Some Argon2 implementations provide a **secret** or *associated data* parameter in lower-level APIs; not every wrapper supports it. Never assume a general password hashing API accepts pepper natively.

Notes:

- Pepper **must be kept secret**, granted under least privilege, and stored in an appropriate secrets manager or KMS/HSM; **never store it in the same database as the hashes** if isolation is the goal.
- If pepper leaks, re-evaluate **offline cracking** risk, pepper rotation, and reset/rehash requirements.
- If pepper is lost and verifiers depend solely on it, verifying old passwords may become **impossible** until users reset passwords or a pre-designed migration runs.
- Having pepper is no excuse to omit Argon2id, salts, login controls, or backup protections.
- If a KMS/HSM computes HMAC with a non-exportable key, the workload needs permission to invoke HMAC; a compromised workload can still abuse that permission, so IAM and auditing remain necessary.

### 4.3. What does a PHC string store?

Many libraries output verifiers in the **PHC string format** (*Password Hashing Competition string*). Example structure:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Where:

| Field | Meaning |
| --- | --- |
| `argon2id` | Argon2 variant used. |
| `v=19` | Algorithm version (decimal value). |
| `m=65536` | Memory requirement, usually in KiB. |
| `t=3` | Number of passes. |
| `p=1` | Parallel lanes. |
| `salt-base64` | Storage-encoded salt, usually non-secret. |
| `hash-base64` | Storage-encoded output value. |

Strings inside `<...>` are **placeholders**, not verifiable verifiers. When creating real verifiers, use the library's API to generate the salt and PHC string rather than assembling strings manually. Libraries may include additional fields or profiles; store the **complete string** without truncating fields.

If a system applies pepper **outside** Argon2, the standard PHC format **does not automatically carry the pepper key ID**; design separate metadata for pepper versioning while avoiding leaking secrets or introducing ambiguous verification paths.

## 5. Password registration and verification flows

### 5.1. Registration or password change

```mermaid
sequenceDiagram
    participant U as User
    participant App as Authentication service
    participant Policy as Password policy
    participant Argon as Argon2id library
    participant DB as User database
    U->>App: Submit password over TLS
    App->>Policy: Check policy and weak/breached passwords
    Policy-->>App: Allow or reject
    App->>Argon: Hash(password, random salt, policy m/t/p)
    Argon-->>App: PHC encoded verifier
    App->>DB: Store userId, verifier, and required metadata
    App-->>U: Registration / password change result
```

Core rule: **the server never stores plaintext**; generate a fresh salt whenever hashing a new password; choose parameters from **server-side** config, never from user input. On password change, authenticate the actor per business rules, replace the verifier, and handle active sessions/tokens per policy.

**Length and encoding policy:** explicitly define how passwords map to bytes (e.g., UTF-8), any Unicode normalization rules, and whitespace handling. Never silently `trim()` or transform passwords without documenting it, as distinct passwords might collide. Cap input length to mitigate DoS without arbitrarily blocking legitimate long passphrases; tie thresholds to product and library constraints.

### 5.2. Verification at login

```text
1. Receive identifier and password over a protected connection.
2. Look up the account's verifier (or handle non-existent users
   according to anti-enumeration policy).
3. Read algorithm/version/m/t/p/salt from the stored verifier.
4. Validate verifier syntax and parameter bounds before hashing.
5. Compute Argon2id on the submitted password using validated metadata.
6. Compare output against stored verifier with a trusted verify API.
7. If valid: enforce MFA, account status, rate limits, and risk controls.
8. If parameters need upgrading: rehash the newly verified password,
   persisting the new verifier via controlled update.
9. Never log plaintext passwords, and never return details aiding account guessing.
```

**Do not** compare:

```text
hashPassword(newRandomSalt, suppliedPassword) == storedPHCString
```

because a fresh salt yields a different output. A library's `verify(storedPHCString, suppliedPassword)` extracts the stored salt and parameters **after validity checks**.

Do not confuse **password authentication** with **authorization**. A matching hash only proves the caller knew the password used to create the verifier—it does not bypass MFA, trusted device checks, account locks, session policy, or data access permissions.

### 5.3. Preventing user enumeration and timing leaks

A service should not make it easy for outsiders to distinguish "account does not exist" from "wrong password" via messages or latency differences. Some systems execute a **dummy password hash** with bounded parameters on the non-existent-user branch, though this must be balanced against resource budgets; dummy hashing does not replace rate limiting.

**Never compare hash bytes with a loop that exits on the first mismatching byte.** Use the library's `verify` API and then evaluate account state per policy. End-to-end latency also includes DB lookups, caching, networking, and error branches; a constant-time byte comparison does not automatically make the entire endpoint side-channel free.

## 6. Java example: Argon2id with an external library

Standard Java JDK **does not provide Argon2 via built-in `MessageDigest` or `SecretKeyFactory`**. You need a maintained, carefully version-checked library. The Java snippet below illustrates the **argon2-jvm (`de.mkammerer.argon2`)** API for versions supporting these methods; actual execution depends on project dependencies, providers, and native libraries.

```java
import de.mkammerer.argon2.Argon2;
import de.mkammerer.argon2.Argon2Factory;
import java.util.Arrays;

public final class Argon2idPasswordDemo {
    // Training example ONLY, NOT universally applicable parameters.
    private static final int ITERATIONS = 3;
    private static final int MEMORY_KIB = 65_536; // 64 MiB
    private static final int PARALLELISM = 1;

    public static String registerPassword(char[] password) {
        Argon2 argon2 = Argon2Factory.create(Argon2Factory.Argon2Types.ARGON2id);
        try {
            // Library generates a secure salt and embeds params in PHC string.
            return argon2.hash(ITERATIONS, MEMORY_KIB, PARALLELISM, password);
        } finally {
            Arrays.fill(password, '\0');
        }
    }

    public static boolean verifyPassword(String storedPhc, char[] attempt) {
        // Production must validate algorithm/version/m/t/p/salt bounds
        // per server policy before letting the library allocate memory.
        Argon2 argon2 = Argon2Factory.create(Argon2Factory.Argon2Types.ARGON2id);
        try {
            return argon2.verify(storedPhc, attempt);
        } finally {
            Arrays.fill(attempt, '\0');
        }
    }

    public static void main(String[] args) {
        // Small demo; production must never hard-code passwords in source.
        char[] chosenPassword = {'D','e','m','o','-','P','a','s','s','!','9'};
        String encoded = registerPassword(chosenPassword);
        System.out.println("PHC uses Argon2id: " +
                encoded.startsWith("$argon2id$"));

        char[] correct = {'D','e','m','o','-','P','a','s','s','!','9'};
        System.out.println("Correct: " + verifyPassword(encoded, correct));

        char[] wrong = {'D','e','m','o','-','P','a','s','s','!','8'};
        System.out.println("Wrong: " + verifyPassword(encoded, wrong));
    }
}
```

Expected output is `true` for the right password and `false` for the wrong password. The code **does not print the PHC string**, does not store plaintext passwords in a database, and avoids manual salt handling.

**Limitations that must be addressed before production:**

- Install a vetted dependency version and verify Argon2id support on the target runtime environment; **Java tests were not executed while authoring this guide**.
- `verifyPassword` illustrates the API but **does not implement a safe PHC pre-parser** to cap `m/t/p` before RAM allocation; this is mandatory if data could be modified or treated as untrusted input.
- Do not hold passwords in `String` long-term. `char[]` allows proactively wiping application-owned buffers, yet does not guarantee clearing all copies in the JVM or native providers.
- Never silently fall back to `SHA-256` if Argon2id fails or the library is missing. **Fail closed** or follow an approved migration strategy.
- Never allow attackers to control the memory budget or trigger unbounded Argon2 work.
- Upon successful verification, the application must still enforce rate limits, account status, MFA/sessions, and auditing.
- Do not share a single `Argon2` instance across threads without verifying library thread-safety guarantees; manage instance lifecycles per documentation.
- If the library exposes a dedicated password-buffer wiping method, follow version-specific documentation; do not assume identical APIs across versions.

### 6.1. Do not assemble PHC strings by hand

The encoded string typically looks like:

```text
$argon2id$v=19$m=65536,t=3,p=1$SALT_BASE64$HASH_BASE64
```

Here the last two fields are replaced with placeholders to avoid confusion with real outputs. Salt, hash, version, and parameters must be written and read using **the exact format supported by your library**; truncating fields, changing Base64 variants, or dropping versions or delimiters can break verification or introduce parsing flaws.

## 7. Performance, cost, and DoS prevention

Argon2id is engineered to be **resource-intensive**; that is both its security feature and an operational risk surface.

A server with 4 GiB of RAM cannot dedicate all memory to password hashing. With `m=64 MiB` per hash, 32 concurrent requests already consume roughly **2 GiB of working memory**, before accounting for application memory, database connections, JVM heap, and native overhead. Real resource consumption depends on the library and runtime, so measure empirically rather than trusting back-of-the-envelope arithmetic alone.

Layered defenses:

1. **Rate limiting:** limit by account, IP, device, or risk identity; avoid naive rules that let attackers easily lock out legitimate users' accounts.
2. **Concurrency cap:** use a queue, semaphore, or bounded worker pool to cap simultaneous hash computations.
3. **Admission control:** reject or defer requests when resources are saturated; never **dynamically lower `m/t` per request** under load, as that produces weak verifiers.
4. **Input bounds:** cap password length reasonably, validate PHC strings and parameters before allocation, and define handling for anomalous inputs.
5. **Monitoring:** track P50/P95/P99 latency, RSS/heap, memory pressure, swap, failed logins, and error rates.
6. **Incident drills:** evaluate distributed DoS, scaling instances, tuning pools, circuit breakers, and clean recovery.

**Never pick parameters based on a single-request benchmark.** A configuration that looks great single-threaded can stall all logins or trigger OOM under peak traffic.

## 8. Migration and upgrading parameters over time

You cannot upgrade `m/t/p` on an existing record simply by editing numbers inside the PHC string. Generating a verifier with new parameters requires **the user to supply the original password again**, or a trusted reset workflow.

### 8.1. Upgrading on successful login

```text
Stored verifier: Argon2id, version X, old params
       |
       v
User submits password
       |
       v
Verify against valid stored verifier
       |
       +-- wrong --> reject, do not rehash
       |
       +-- right --> check current policy
                       |
                       +-- params sufficient --> keep as-is
                       |
                       +-- params outdated   --> generate fresh salt,
                                                 rehash password with new params,
                                                 persist update cleanly
```

Maintain a **server-side policy/version ID** to determine which records need upgrading; checking only whether "`m` in the string is smaller" can miss algorithm changes or password normalization updates. Persist verifier updates atomically or with concurrency control to avoid overwriting concurrent password changes.

### 8.2. Migrating from bcrypt/PBKDF2 to Argon2id

Without the plaintext password, you cannot convert a **bcrypt hash** or **PBKDF2 verifier** into an Argon2id verifier of **the same password** merely by hashing the old output, without altering verification semantics.

Common approach:

1. Retain metadata to verify legacy records with legacy algorithms under a migration policy.
2. When a user logs in successfully, create a new Argon2id verifier from the **just-entered password**, a fresh salt, and approved parameters.
3. Transition the account state cleanly without breaking login mid-flight.
4. Set a sunset date for legacy algorithms, potentially requiring password resets for long-dormant accounts or high-risk cases.

Never add a `SHA256(password)` fallback when Argon2id fails. Library or config failures should fail as operational errors, never silently weaken password hashing.

### 8.3. Pepper rotation and contingency plans

With pepper, you must determine:

- Does the pepper have an explicit `keyId`/version?
- Can you verify with an old pepper and rehash upon user login?
- Does KMS/HSM support proper role-scoped recovery, backup, and unsealing?
- If a pepper leaks, how long do affected records remain exposed?
- If an old pepper must be destroyed immediately, will unmigrated accounts require a password reset or alternative verification?

**Never call pepper rotation complete** if you only repoint an alias to a new secret while historical verifiers still require the old secret and the application lost it. Every rotation plan must preserve **existing account verifiability** and define the support window for old secrets.

## 9. When is Argon2 a KDF for data encryption?

Argon2 can also derive a key from a **passphrase** in cases such as file encryption, crypto wallets, or personal vaults. This is a **different context** from storing password verifiers for login.

Illustrative example:

```mermaid
flowchart LR
    P["Passphrase"] --> ARG["Argon2id + salt, m/t/p"]
    S["Salt and version stored in header"] --> ARG
    ARG --> KEY["Key material"]
    KEY --> AEAD["AES-GCM or protocol AEAD"]
    IV["Fresh nonce following AEAD rules"] --> AEAD
    DATA["Plaintext to protect"] --> AEAD
    AEAD --> OUT["Header + nonce + ciphertext + tag"]
```

Mandatory requirements:

- **Never use a PHC verifier string stored in the database as an AES key.** A verifier is not a secret suitable for use as an encryption key, and password verification serves a different purpose from data encryption.
- Derive encryption keys inside a **versioned protocol** with random salt and defined `m/t/p`; store the metadata required to reproduce the key when the user re-enters the passphrase.
- Use **AEAD** to authenticate both ciphertext and critical headers; nonces must satisfy cipher requirements. Argon2id **does not generate nonces or tags**.
- If multiple child keys are needed, apply **domain separation** or an evaluated follow-on KDF such as HKDF rather than splitting a hash output arbitrarily.
- When changing the passphrase, have a plan to **re-encrypt or rewrap** affected data. Editing a password verifier will not make old ciphertexts decrypt under a new key.
- If the user loses their passphrase without a designed recovery path, data may be **unrecoverable**. Never promise data recovery if no recovery key or alternative exists.
- Enforce upper bounds on Argon2 parameters in file headers before allocating memory, because externally supplied encrypted files can deliberately specify huge `m` values to cause DoS.

### 9.1. Argon2 and HKDF do not share the same role

| Input | Purpose | Tool |
| --- | --- | --- |
| User-chosen password/passphrase without guaranteed high entropy | Make every guess resource-intensive, with salt and cost | **Argon2id** per design |
| ECDH shared secret or high-entropy root DEK | Derive stable context-bound child keys without deliberate RAM cost | **HKDF** |
| Stored data needing confidentiality and integrity | Encrypt and authenticate plaintext | **AES-GCM/AEAD** |
| DEKs needing secure storage | Protect DEKs under a KEK | **KMS/HSM**, appropriate envelope encryption |

Deriving a key from a password with Argon2 does not turn a weak password into a key with 256 bits of entropy. **Attack difficulty remains bounded by password guessability and per-guess cost**; a 32-byte output does not prove 256 bits of real-world security.

## 10. How does Argon2 relate to KMS/HSM and key management?

Most systems do not send raw passwords to KMS just to hash them. Argon2id typically runs inside the **authentication service** using a password hashing library; KMS/HSM appears around **other secret keys**:

```mermaid
flowchart TD
    USER["User enters password"] --> AUTH["Authentication service"]
    AUTH --> ARGON["Argon2id: salt + m/t/p"]
    ARGON --> DB["PHC verifier in database"]
    AUTH --> PEPPER["HMAC/pepper if architecture requires"]
    PEPPER --> KMS["Pepper key in KMS/HSM or secret store"]
    AUTH --> TOKEN["Issue token after full authentication"]
    TOKEN --> SIGN["Private signing key in KMS/HSM"]
    DATA["Sensitive data to store"] --> AEAD["AEAD with DEK"]
    AEAD --> KEK["DEK wrapped under KMS/HSM KEK"]
```

**Boundaries of each key type:**

- **Argon2 verifier:** data that can reside in the database, yet remains sensitive because leaks enable offline attacks; **not a private key**.
- **Pepper key:** an actual secret requiring a provisioning, least-privilege, rotation, revocation, backup, and audit lifecycle like any other secret.
- **Token signing key:** private key signing JWT/session metadata; never replace with password hashes or HMAC pepper when digital signatures are required.
- **DEK/KEK:** data-encryption and key-wrapping keys; distinguish KEK rewrapping from generating a new DEK and re-encrypting.
- **Salt:** non-secret random value requiring uniqueness; there is no "salt revocation" equivalent to cryptographic keys.

### 10.1. Access control and separation of duties

| Role | Permissions that should be granted | Permissions not granted by default |
| --- | --- | --- |
| Authentication service | Read/write password verifiers during auth flows, use pepper when authorized. | Export pepper, administer/delete arbitrary KMS keys, access private signing keys. |
| Identity service / token issuer | Request token `Sign` with an authorized signing key. | Download private signing keys, swap MAC/DEK keys arbitrarily. |
| KMS/security admin | Manage key policies, rotation, and approved recovery. | Read plaintext passwords or grant app permissions beyond need. |
| Auditor | View pepper/key management events, permission changes, and aggregate auth outcomes. | Read passwords, peppers, private keys, or forge verifiers. |
| Backup operator | Back up databases and configs per policy. | Uncontrolled access to both pepper and verifier backups, broad `Sign`/Decrypt rights. |

Logs may include policy-compliant `userId`, timestamps, login outcomes, risk indicators, `algorithmVersion`, `policyId`, and `requestId` for auditing. **Never log passwords, complete PHC strings, peppers, derived encryption keys, active tokens, or internal secrets.** Even though PHC strings omit plaintext passwords, bulk exposure of verifiers still enables offline attacks.

### 10.2. Rotation and incident response

If only the **hash database leaks**, attackers can test passwords offline; response depends on risk, hash parameters, and account policy (e.g., heightened monitoring, MFA enforcement, notifications, and forced password resets where appropriate). Never assume Argon2 makes passwords unguessable forever.

If **pepper leaks**, additionally rotate the pepper and migrate dependent verifiers rather than just editing one environment's config. If a **JWT signing key leaks**, rotate the private/public key pair and token validation policy; that is distinct from rotating pepper. If a **DEK leaks**, rewrapping under a new KEK does not remove exposure—evaluate re-encrypting data.

Separating risk by key type prevents missteps: **upgrading password hashing does not invalidate forged JWTs**, and **rotating a KEK does not stop offline guessing against a leaked verifier database**.

## 11. Common mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Defaulting to Argon2d for password hashing in shared environments. | Data-dependent memory access may introduce side-channel risk. | Usually prefer Argon2id per evaluated profile/threat model. |
| Copying `m/t/p` from online snippets without benchmarking. | Slow or overloaded logins, unverified attack cost. | Benchmark on real infrastructure, set latency/concurrency budgets, and monitor resources. |
| Setting `m` too low "for speed" without justification. | Lowers offline cracking cost. | Choose policy-recommended profiles and raise as infrastructure allows. |
| Setting `m` high without capping concurrent requests. | DoS/OOM via the login endpoint. | Rate limiting, concurrency caps, admission control, and headroom. |
| Using fixed salts or using email as salt instead of a CSPRNG. | Duplicate hashes and weak precomputation resistance. | Independent random salt per verifier; typically 16 bytes. |
| Storing pepper in the same database as PHC strings. | Loses boundary separation if the database leaks. | Keep pepper in a separately permissioned KMS/secrets store. |
| Substituting `SHA256(password)` and treating it like Argon2id. | Fast hashing without memory hardness; high guessing exposure. | Use Argon2id directly via a dedicated library. |
| Falling back to `SHA256(password + salt)` when Argon2 fails. | Creates a silent, hard-to-detect weak auth path. | Fail closed, resolve environment errors, and run controlled migrations. |
| Generating a fresh salt during `verify` and comparing hash strings. | Even valid passwords are rejected. | Use the library's `verify(storedPHC, suppliedPassword)`. |
| Trusting unvalidated `m/t/p` from PHC inputs without limits. | Attackers can force massive RAM/CPU allocations. | Validate profile and resource budget **before** running verification. |
| Storing only the hash without version, salt, or params. | Cannot verify or safely upgrade later. | Store full PHC/verifier metadata. |
| Editing `m/t/p` directly on existing strings during upgrades. | Verifier no longer matches the user's password. | Rehash from the newly verified password using a fresh salt. |
| Using PHC verifiers as AES keys or logging derived keys. | Conflates purposes, leaks keying material, breaks encryption design. | Maintain separate KDF/key hierarchies, AEAD, and KMS/DEK/KEK. |
| Assuming Argon2id replaces MFA/rate limiting. | Online brute force, credential stuffing, and phishing still succeed. | Enforce MFA, login controls, anomaly detection, and policies. |
| Deleting old pepper without a plan for existing accounts. | Users locked out of logging in. | Migrate/rehash on login, version keys, and plan resets if needed. |

## 12. Pre-production Argon2id checklist

1. **Purpose:** storing password verifiers or deriving encryption keys? The two have different data models and recovery semantics.
2. **Variant:** using Argon2id via an approved library/profile rather than rolling a custom algorithm.
3. **Parameters:** benchmarked `m`, `t`, `p`, salt length, and output length on real infrastructure under concurrent load?
4. **Inputs:** encoding, normalization, password length bounds, and whitespace handling clearly specified?
5. **Salt:** fresh CSPRNG salt per verifier, not stored as if it were a secret?
6. **PHC:** storing full algorithm/version/params/salt/hash, validating format, and **blocking out-of-bounds parameters** before allocating RAM?
7. **Login:** calling the library's `verify`, not recomputing with a new salt and comparing strings?
8. **Online security:** rate limiting, MFA, anti-enumeration, session policies, and DoS monitoring in place?
9. **Pepper:** if used, isolated KMS/secrets store, IAM, backups, key ID/version, rotation, and loss/compromise playbooks?
10. **Migration:** detecting outdated params/algorithms and rehashing on valid login without breaking account verification?
11. **Auditing:** never logging plaintext/passwords/pepper/bulk verifiers, while auditing policy changes and anomalous behavior?
12. **Recovery:** tested library failures, KMS outages, deployment rollbacks, database/backup restores, and ensuring hashes are never weakened during incidents?
13. **Crypto separation:** signing keys, DEKs/KEKs, HMAC keys, and password-derived keys separated by purpose, permissions, and lifecycle?

## 13. Self-check questions

1. Why is SHA-256 great for hashing files yet unsuitable for storing password verifiers with a single pass?
2. What is the key difference between Argon2d, Argon2i, and Argon2id? Why is Argon2id usually chosen for passwords?
3. With `m=65536,t=3,p=1`, how many MiB does `m` equal? Does `p=1` mean the server can only process one login request at a time?
4. Does salt need to be kept secret? Why should two users with the same password still have different hashes?
5. Which fields does a PHC string contain? If you simply increase `m` in a stored string, have you successfully upgraded the verifier?
6. When an attacker controls `m` in a PHC string, what can happen if the server runs verification without validating parameters?
7. How does pepper differ from salt? If pepper is lost, what issues arise when logging in with legacy verifiers?
8. How can you upgrade from bcrypt to Argon2id without knowing the plaintext passwords of users who are not currently logged in?
9. Why does Argon2id not replace rate limiting, MFA, and credential-stuffing defenses?
10. When using Argon2id to derive an AES key from a passphrase, what additional components are needed for safe encryption and decryption?
11. When rotating a KEK in envelope encryption, why does rewrapping a DEK differ from changing a password and rehashing with Argon2id?
12. A system stores pepper in KMS/HSM: why does keeping the pepper non-exportable not guarantee an app with HMAC permissions cannot be abused?

**Takeaway:** **Argon2id is a tool for protecting passwords and deriving keys from passwords with tunable memory cost—not encryption or a complete authentication system.** A secure system also requires proper salts, benchmarked parameters, load and login controls, versioning/migration, pepper protection if used, KMS/HSM authorization, and independent lifecycles for signing keys, encryption keys, and DEKs/KEKs separate from password verifiers.
