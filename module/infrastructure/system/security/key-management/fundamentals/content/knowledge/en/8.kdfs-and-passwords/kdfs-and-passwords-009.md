# Pepper — An additional secret in password protection

## 1. What is pepper?

**Pepper** is a **system-managed secret** introduced into the password-processing workflow to add an extra layer of protection to password-verification values. Unlike **salt**, pepper must be kept secret and **must not be stored alongside the database containing hashed password records**. Pepper is typically a high-entropy random key held in a secrets management system, KMS, or HSM.

For example, a Java application stores records containing usernames, salts, and Argon2id password hash outputs. If the database is copied, an attacker can perform offline password guessing given sufficient resources. If the design also incorporates a **pepper protected in a separate boundary**, anyone holding only the database dump lacks a secret input required to test guesses according to the application's exact verification flow.

Pepper **does not replace** a dedicated password hashing algorithm, random salts, or access control. It is an **additional defensive layer** carrying its own operational costs: safeguarding the pepper, maintaining availability for logins, authorizing services, and handling rotation if pepper leaks.

In the **KDFs and Passwords** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, studying pepper connects password hashing/KDFs to cryptographic key management—from **generation, provisioning, storage, usage, rotation, and revocation to destruction**—alongside KMS/HSM, envelope encryption, authorization, and auditing. The crucial task is defining **what pepper actually protects and which components an attacker can reach**.

> **Principle:** Salt is stored with the password record; pepper is held inside a separate protection boundary. Both must be paired with an appropriate **password hashing function**, rather than storing plaintext passwords or calling SHA-256 directly.

## 2. Distinguishing password, salt, pepper, and password hash

| Component | Purpose | Must be secret? | Typical storage location |
| --- | --- | --- | --- |
| **Password** | User-provided secret for authentication | **Yes** | Transient during processing only; never stored in plaintext |
| **Salt** | Unique random value per password/record; prevents identical passwords from yielding identical outputs and defeats precomputed lookup tables | **No** | Alongside the password hash record |
| **Pepper** | System- or service-scoped secret applied in the hash computation/verification step | **Yes** | Separate from the password hash DB, e.g., secrets manager/KMS/HSM |
| **Password hash / verifier** | Output computed by a password hashing function to verify passwords | Not plaintext; still sensitive data | Database, along with algorithm, parameters, salt, and version |
| **Key ID / pepper version** | Indicates which pepper version is needed for verification | Usually **not secret** | Metadata attached to the record or a controlled registry |

### 2.1. What problem does salt address?

If two users choose the same password and the system uses a plain unsalted hash, both records produce the same hash value. Unique random salts per record ensure:

- Identical passwords across different records yield different outputs.
- Precomputed password hash tables (precomputed/rainbow tables) cannot be reused across records.
- Attackers must normally process each salt or record individually when guessing.

Salt **does not need to be secret**. Most standard password hash storage formats bundle salt alongside parameters and the hash output. Salt should be generated via a **CSPRNG** and be long enough for the algorithm/policy, such as 16 random bytes for Argon2id.

### 2.2. What problem does pepper address?

Pepper supplies an **out-of-database** secret so an attacker holding only a database dump cannot reproduce the full password verification calculation. In a sound design, pepper can lower the risk of **offline password cracking when only the database leaks**.

Pepper **does not help** if an attacker compromises both the database and the pepper, or takes over a service permitted to invoke an unrestricted pepper-using API. In those scenarios, guessing resistance still hinges heavily on **password strength, the password hashing function, cost parameters, rate limiting, and system hardening**.

### 2.3. Pepper is not seasoning added to salt

Never use a predictable constant string such as an application name, domain, timestamp, or hard-coded source string as pepper. Public values or values accessible alongside the database **do not establish an independent secret boundary**.

A real pepper must be **randomly generated**, with **its own access permissions and lifecycle**. Avoid sharing one pepper across unrelated systems if doing so creates an excessively wide blast radius.

## 3. Threat model: how far does pepper help?

| Attack scenario | What does pepper accomplish? | What must still be done? |
| --- | --- | --- |
| Attacker copies only the user and password-hash tables | Lacks pepper to test guesses accurately under the scheme, curbing offline cracking | Use properly tuned Argon2id/scrypt/PBKDF2, per-record salts; limit data exports |
| Both database and pepper are exposed | The extra secret boundary loses effectiveness | Strong password hashing parameters, incident notification/response, rotate pepper, and reset passwords as needed |
| Application is compromised and can invoke the pepper-using service | Attacker can abuse legitimate access, turning the service into a guessing oracle | Least privilege, API controls, brute-force defenses, monitoring, and containment |
| Attacker only sends login requests from the Internet | Pepper does not stop online password guessing | Rate limiting, MFA, session protection, credential-stuffing detection |
| Secrets manager/KMS goes down or pepper is lost | Logins may fail because hashes cannot be computed/verified | High availability, controlled backups/recovery, tested recovery runbooks |
| A user picks an overly weak password | Pepper hinders DB-only leaks yet never improves password quality | Password policies, login defenses, and breached-password checks |

**Never claim pepper makes password hashes "uncrackable."** It is a defensive layer within a **specific threat model**. If pepper leaks, the attacker is back to standard password guessing as though the extra secret were absent.

## 4. Two ways to integrate pepper into password hashing

Several designs exist, with two common patterns to distinguish: **pre-hashing pepper** and **post-hashing pepper**. Whichever is chosen, clearly document the exact order of operations and data encoding so all system versions verify consistently.

### 4.1. Pre-hashing: processing the password with keyed HMAC before the KDF

Conceptual architecture:

~~~text
pepperKey = random secret in KMS/HSM/secrets manager
salt = CSPRNG.generate(16 bytes)             # unique per record

prehash = HMAC-SHA-256(key=pepperKey, data=passwordBytes)
verifier = Argon2id(prehash, salt, memoryCost, timeCost, parallelism)

Stored in database:
    algorithm = Argon2id
    parameters = {memoryCost, timeCost, parallelism, outputLength}
    salt
    verifier
    pepperId = v3

Not stored in database:
    plaintext password
    pepperKey
    unnecessary plaintext copies of prehash
~~~

**Explanation:**

- **HMAC** is a keyed mechanism; never substitute naive concatenation like `SHA-256(pepper || password)` as a homegrown design.
- **Argon2id** is a password hashing/KDF function built to make guess verification costly, especially via its memory parameter. Salt remains mandatory even when pepper is used.
- If the Argon2id library accepts **binary password input**, you can pass the prehash bytes directly. If an API accepts only strings, define an exact unambiguous encoding and check how the library processes it so conversions never alter input bytes.
- **Pepper ID** is a label selecting a version from an approved key set; it **is not secret** and does not grant permission to use other peppers.

Flow diagram:

~~~mermaid
flowchart TD
    PW["User-entered password"] --> MAC["HMAC-SHA-256<br/>Pepper kept outside database"]
    PEPPER["Pepper in KMS/HSM<br/>or secrets manager"] --> MAC
    MAC --> ARGON["Argon2id<br/>Per-record random salt + cost"]
    SALT["Random salt"] --> ARGON
    ARGON --> DB["Database: verifier + salt<br/>params + pepperId"]
~~~

**Note:** This architecture is not a single universal protocol supported automatically by every library. Standardize binary/encoding handling, resource bounds, parameters, and version persistence in a unified implementation specification.

### 4.2. Post-hashing: applying HMAC after password hashing

Another pattern:

~~~text
rawHash = Argon2id(passwordBytes, salt, parameters)
storedTag = HMAC-SHA-256(key=pepperKey, data=domain || rawHash)

Database retains:
    storedTag, salt, parameters, pepperId, version
Database does NOT retain:
    rawHash used as HMAC input, if protecting against DB leaks
~~~

At login, the system recomputes **rawHash** from the user's password and salt, applies HMAC with the matching pepper, and safely compares against **storedTag**.

**Critical design warning:** Storing **rawHash** in the database alongside an HMAC tag allows anyone who steals the database to run offline password guessing directly against `rawHash`. Pepper then **fails to prevent guess verification from a database dump**. Verify precisely which values are persisted and ensure no verification path bypasses pepper.

In the post-hash model storing only `storedTag`, you cannot rotate pepper for all accounts simply by re-HMACing **rawHash** if `rawHash` was not kept. Rotation normally requires the **user's password at next login** or a proper reset flow—another reason rotation must be planned upfront.

### 4.3. Comparing the two approaches

| Criterion | Pre-hash HMAC then Argon2id | Argon2id then post-hash HMAC |
| --- | --- | --- |
| Input secret mixed with pepper | Password before the KDF | KDF output |
| Stored record | Argon2id verifier, salt, parameters, pepper ID | HMAC tag over raw hash only, salt, parameters, pepper ID |
| When DB leaks without pepper | Lacks required input to verify password guesses per formula | Lacks raw hash/new tag to verify guesses per formula |
| Rotating pepper | Usually requires password on next login or reset | Also requires password if raw hash is not stored |
| Controls to verify | HMAC input/encoding, memory-hard KDF, versioning | Never store crackable rawHash alongside tag, domain separation, safe tag comparison |

Both approaches **can** be sound if implemented carefully. Choosing between them depends on libraries, existing systems, KMS/HSM capabilities, and migration requirements. Never mix un-specified variants, as senders and verifiers could diverge or expose a pepper-less check path.

## 5. Choosing KDFs and parameters when using pepper

Pepper is never an excuse to use overly fast password hashes or omit salts. Prefer a **password hashing function** with tunable cost suited to your environment and applicable standards.

| Algorithm | Characteristics | Role of pepper |
| --- | --- | --- |
| **Argon2id** | Memory-hard; tunable memory, passes, and parallelism | Pepper can be integrated via pre-hash or post-hash HMAC per design |
| **scrypt** | Memory-hard, tunable memory/compute cost parameters | Pepper stays in a separate boundary, never replacing salt |
| **PBKDF2-HMAC-SHA-256** | Common across ecosystems, tunable iteration count | Can incorporate pepper; iteration count must satisfy policy and benchmarks |
| **`SHA-256(password)`** | Too fast for regular account password hashes | **Does not become suitable simply by adding pepper** |

When configuring Argon2id, select **memory cost, time cost, parallelism, and output length** via standards/policy and infrastructure benchmarks. Overly low parameters invite offline guessing; overly high parameters can cause CPU/RAM exhaustion on login and create a DoS vector.

Example hash storage metadata:

~~~text
hashAlgorithm: Argon2id
hashParameters: {memoryKiB: 65536, iterations: 3, parallelism: 1}
salt: <16 random bytes, may be public>
verifier: <KDF or MAC result, depending on scheme>
pepperId: pepper-auth-prod-v3
schemeVersion: 2
~~~

**These parameters merely illustrate data structure and are not mandatory settings for all systems.** Measure performance and follow current security guidance at deployment time.

### 5.1. Why not use pepper as a salt?

Salt must be **unique per record** and stored with the hash so verification can recompute the result. Pepper is typically **shared across a scope** and must stay secret. Using one global pepper instead of per-record salts forfeits uniqueness across identical passwords.

When each account has both its own random salt and a versioned system pepper, the two serve distinct roles: salt blocks duplicate hashes and precomputed tables, while pepper adds an out-of-database secret.

## 6. Java practice: pre-hashing with HMAC-SHA-256

The JDK includes **javax.crypto.Mac** and **SecureRandom**, though **Argon2id is not a standard built-in password hashing API across all JDKs**. The Java snippet below shows **salt generation and HMAC pre-hashing with pepper**; the Argon2id step requires a vetted library, proper tuning, and full storage/verification controls.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class PepperPrehashDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private PepperPrehashDemo() {}

    // Use only when initializing a new pepper.
    // Production: store pepper in secrets manager/KMS/HSM via secure process.
    static byte[] newPepper() {
        byte[] pepper = new byte[32];
        RNG.nextBytes(pepper);
        return pepper;
    }

    // Unique salt per password record.
    static byte[] newSalt() {
        byte[] salt = new byte[16];
        RNG.nextBytes(salt);
        return salt;
    }

    static byte[] prehashPassword(char[] password, byte[] pepper)
            throws Exception {
        if (pepper == null || pepper.length != 32) {
            throw new IllegalArgumentException("Invalid pepper length");
        }
        if (password == null) {
            throw new IllegalArgumentException("Password required");
        }

        // Avoid creating a plaintext String from password when possible.
        ByteBuffer encoded = StandardCharsets.UTF_8
                .encode(CharBuffer.wrap(password));
        byte[] passwordBytes = new byte[encoded.remaining()];
        encoded.get(passwordBytes);

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(pepper, "HmacSHA256"));
            return mac.doFinal(passwordBytes);
        } finally {
            Arrays.fill(passwordBytes, (byte) 0);
            if (encoded.hasArray()) {
                Arrays.fill(encoded.array(), (byte) 0);
            }
        }
    }
}
~~~

**Connecting with Argon2id (pseudocode, API depends on library):**

~~~text
// On registration or password change:
pepper = secretProvider.getPepper("pepper-auth-prod-v3")
salt = CSPRNG.generate(16 bytes)
prehash = PepperPrehashDemo.prehashPassword(passwordChars, pepper)
verifier = Argon2id.hashRaw(prehash, salt, approvedParameters)
save(userId, salt, approvedParameters, verifier, "pepper-auth-prod-v3")

// On login verification:
record = loadUserPasswordRecord(userId)
pepper = secretProvider.getApprovedPepper(record.pepperId)
prehash = PepperPrehashDemo.prehashPassword(passwordChars, pepper)
candidate = Argon2id.hashRaw(prehash, record.salt, record.parameters)
valid = constantTimeEqual(candidate, record.verifier)
if valid:
    authorizeLoginAccordingToAccountPolicy()
else:
    rejectWithGenericAuthenticationError()
~~~

**Technical notes:**

1. Never log **passwords, peppers, prehashes, candidate verifiers**, or KMS secrets. Minimize byte copies where possible and clear temporary arrays after use. Java/the JVM does not guarantee every copy of secret data is erased from memory.
2. The Java example accepts **pepper as bytes**. A KMS/HSM holding a **non-exportable** HMAC key may require calling a **GenerateMac** API instead of exporting bytes; never weaken HSM policy just to pass raw bytes to `SecretKeySpec`.
3. Define exact **Unicode/UTF-8 encoding**, normalization rules (if any), and password length limits; drifting rules between registration and login will break verification.
4. For HMAC-SHA-256, 32 random pepper bytes is a common illustrative size. **Do not assume every KMS algorithm uses 256-bit HMAC keys**; check actual key specs and policies.
5. During verification, use **constant-time content comparison** for equal-length outputs (e.g., `MessageDigest.isEqual` in Java), avoiding early-exit comparison on the first mismatch.
6. **Never accept an arbitrary client-supplied pepper ID** to unlock secret access. Pepper ID comes from stored record metadata and must map through an approved service allowlist of key versions.

### 6.1. Why not implement all of Argon2id in pure Java from scratch?

Complex password hashing functions should never be implemented from scratch. Use a maintained, vetted Argon2id library with explicit version/parameters, and verify outputs against the library's test vectors. When integrating KMS/HSM, read the exact API contracts for MAC generation, key exportability, and call quotas so the design is both secure and viable.

## 7. Architecture for storing pepper in a system

~~~mermaid
flowchart TD
    U["Client sends login request over TLS"] --> API["Authentication Service"]
    API --> DB["User DB<br/>Salt + verifier + pepperId + params"]
    API --> SECRETS["Secrets manager / KMS / HSM<br/>Pepper or HMAC operation"]
    DB --> VERIFY["Recompute prehash + Argon2id<br/>Compare verifier"]
    SECRETS --> VERIFY
    VERIFY --> AUTH{"Valid password<br/>and account permitted?"}
    AUTH -->|"Yes"| OK["Issue session per policy"]
    AUTH -->|"No"| DENY["Reject + rate limit"]
    API --> AUDIT["Audit metadata<br/>Never log pepper/password"]
~~~

### 7.1. Secrets manager, KMS, and HSM

There are several ways to store pepper with differing control levels:

- **Secrets manager:** holds an encrypted random secret delivered to authorized workloads over authenticated identity/network channels. Control caching, read permissions, logs, and per-environment provisioning.
- **KMS/HSM managing an HMAC key:** where supported APIs exist, the service can compute **HMAC** without exporting the pepper into the application. However, workloads permitted to call the API must be hardened and throttled to avoid becoming a guessing **oracle**.
- **Pepper wrapped by a KEK:** **envelope encryption** can protect pepper at rest under a KMS/HSM-backed KEK. Once unwrapped, the app must still protect the pepper in RAM. Distinguish the **KEK protecting the pepper** from the **pepper itself inside the hash scheme**.

**Pepper should not share a compromise boundary with database backups.** Placing pepper in a user table or DB dump defeats boundary separation; baking a fixed pepper into source code or container images also exposes it wherever copies of the app live.

### 7.2. Least-privilege access control

Restrict access so that:

- Only the authentication service may **use the active pepper** or request HMAC operations for authentication.
- Analytics, reporting, and ordinary user-admin services have no need to read pepper.
- KMS/secrets-manager admins cannot implicitly impersonate users; separate key administration, usage, and export privileges.
- **Production** peppers are never used in dev/test; consider partitioning further by tenant or security domain to contain blast radius.
- Reads, permission changes, and rotations of pepper are audited; logs record **key ID, actor/workload, timestamp, action, and outcome**, never secrets.

**Using an HSM does not automatically stop compromised application accounts.** A compromised workload can still invoke legitimate HMAC calls if policy allows. Monitor call rates, callers, identities, errors, apply rate limits, and detect anomalies.

### 7.3. Availability

If the application cannot fetch the pepper or call the MAC API, it **cannot verify passwords** for accounts tied to that version under the active workflow.

Therefore, the system needs:

- Availability, connectivity, redundancy, and recovery planning aligned with provider capabilities.
- Approved pepper backups or recovery procedures with equivalent protection, tested periodically with named owners.
- Controlled timeout/cache policies; long-lived caches or wide replication increase secret exposure surface.
- **Fail closed:** never skip the pepper step, fall back to pepper-less hashes, or allow logins by default just because KMS/secrets manager fails.

## 8. Pepper lifecycle: generation, provisioning, usage, rotation, revocation, and destruction

| Stage | Required controls | Common design flaws |
| --- | --- | --- |
| **Generation** | Generate pepper via CSPRNG/KMS/HSM; define algorithm, length, domain, owner, and key ID | Hard-coded or guessable strings shared across all environments |
| **Provisioning** | Deliver only to auth workloads over authenticated channels with restricted read/use rights | Putting pepper in Git, pipeline logs, chat, or inside DB dumps |
| **Storage** | Store outside DB with encryption at rest, backup controls, and strict ACLs | Losing separation by sharing backup/snapshot boundaries |
| **Usage** | Run HMAC/KDF with proper version, restrict callers, enforce anti-brute-force controls | Dropping salt, uncontrolled encoding changes, logging prehash, or fast hashing |
| **Rotation** | Create new version, keep old version verify window as needed, migrate on login/reset | Swapping pepper and locking out all users |
| **Revocation** | On compromise, assess scope, revoke permissions, shorten old-version acceptance window | Renaming key or deleting one instance while caches/copies keep working |
| **Destruction** | Confirm no records still require old pepper and recovery obligations have expired; purge copies per policy | Premature destruction breaks verification for unmigrated accounts |

### 8.1. Why is rotating pepper harder than rotating an encryption key?

With **DEKs/KEKs**, systems can unwrap and rewrap key material without needing user plaintext data. By contrast, **password hashing is one-way**: from a stored verifier, you normally cannot recover the raw password to recompute the hash under a new pepper.

Thus, rotating pepper generally requires **the user supplying their password on a valid login**, or forcing a password reset. Never assume running a simple "rotate key" command in the database safely transitions all verifiers.

### 8.2. Versioned rotation strategy

Suppose the system uses **pepper v1** and wants to transition to **v2**:

1. **Create v2** using a secure random source; register key ID, permissions, auditing, and test the code path.
2. **Start creating new verifiers with v2** on registration and password changes.
3. For legacy records, **select v1 via the server-stored `pepperId`** and verify the user's submitted password.
4. On valid verification, **compute a new verifier from the submitted password using v2 and a fresh salt** per policy, updating the record under a controlled transaction.
5. Track the remaining share of v1 records, verify rollback/recovery capability, and coordinate instances still serving v1.
6. For accounts that do not log in during the migration window, run a **password reset or re-verification workflow** per policy rather than keeping old peppers indefinitely.
7. Disable/destroy v1 only once no records rely on it for verification and recovery needs are resolved.

~~~mermaid
flowchart TD
    A["User logs in with password"] --> B["Load verifier, salt, pepperId"]
    B --> C["Use pepper from approved version"]
    C --> V{"Valid password?"}
    V -->|"No"| F["Reject; rate limit"]
    V -->|"Yes, already on new key"| L["Proceed to authz/MFA checks"]
    V -->|"Yes, legacy pepper"| R["Recompute hash with new pepper<br/>and fresh salt"]
    R --> U["Persist new versioned record<br/>via controlled write"]
    U --> L
~~~

**If pepper v1 leaks:** do not leave a long v1 acceptance window without impact analysis. Decide urgency, apply immediate mitigations, force resets on v1-dependent accounts where warranted, purge copies/caches, and investigate compromised permissions. Creating a new hash does not revoke passwords an attacker already guessed earlier.

### 8.3. Risks of keeping both old and new peppers active

Retaining the old pepper avoids login disruption, yet **extends the window during which an old secret remains valid**. If the old secret was compromised, weigh halting v1 verification and forcing resets rather than allowing automatic fallback for too long.

`pepperId` is routing metadata **within the approved key set**, never a client-supplied signal requesting a weaker version. Audits must clearly distinguish v1 checks, v2 checks, and key state transitions.

## 9. Java system scenario with database and KMS

Suppose a multi-tenant Java platform handles logins. Each user record has its own Argon2id salt. Peppers are generated and managed in KMS/HSM or an equivalently protected secrets store.

**Conceptual proposed design:**

1. Only the authentication service has permission to fetch/invoke pepper APIs for the relevant tenant domain.
2. Password and salt pass through a well-defined composition, e.g., **HMAC-SHA-256(pepper, passwordBytes) → Argon2id(salt)**.
3. The database stores **verifier, salt, cost parameters, schemeVersion, and pepperId**; never raw passwords or peppers.
4. The login path enforces **rate limiting, sensible lockouts, MFA where needed, account status checks, and anomaly alerts**.
5. During rotation, records upgrade on successful login or go through reset flows; old versions are time-bounded.
6. Audit logs record key ID, request ID, actor/workload, and outcome appropriately; never passwords, peppers, prehashes, or sensitive credentials.
7. Drill **database leak**, **secrets manager permission compromise**, **KMS outage**, and **lost/revoked pepper** scenarios before going live.

**Thought-experiment test cases:**

| Event | Proper system behavior |
| --- | --- |
| Two accounts use the same password | Different salts yield different verifiers by design |
| Attacker holds only a DB dump | Lacks pepper to reconstruct the full Verify path |
| Pepper ID tampered with in a request | System ignores arbitrary client-selected versions |
| Temporary secrets manager failure | Fails closed on authentication; alerts and runs recovery runbook |
| Valid password on legacy v1 record | Verified under authorized v1, then migrated to v2 if policy allows |
| Confirmed leak of pepper v1 | Restrict/halt v1, investigate, trigger resets/migration by risk severity |
| App with pepper access is compromised | Blast radius constrained by least privilege, monitoring, throttling, and tenant isolation |

## 10. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating pepper as salt and storing it in the user table | Anyone with DB access gets the extra secret too | Store pepper separately; keep unique random salts per record |
| Hard-coding pepper in Git or container images | Secret extractable from source/build/artifacts | Use secrets manager or KMS/HSM with least privilege and rotation |
| Using `SHA-256(password + pepper)` instead of dedicated password hashing | Too fast, homegrown construction | Use Argon2id/scrypt/PBKDF2 appropriately and HMAC when adding pepper |
| Sharing one pepper across unrelated domains | One domain breach impacts everything | Partition by environment and app/tenant where appropriate |
| Storing raw Argon2id hash alongside post-hash HMAC tag | DB thieves can offline-crack raw hash directly | Store only the scheme's final verifier; expose no pepper-less check path |
| Writing pepper to logs, crash dumps, or DB backups | Loses out-of-DB protection | Control logging, dumps, backups, and secret access |
| Believing pepper stops all brute force | Does not stop online guessing or compromised-app oracles | Rate limiting, MFA, least privilege, and attack detection |
| Falling back to pepper-less hashes when pepper is unreachable | Drops protection during failures | Fail closed and recover pepper via approved procedures |
| Rotating pepper without storing key version | Cannot verify old accounts or migrate | Persist `pepperId`/`schemeVersion` and transition window policies |
| Changing pepper in DB without user passwords | Old verifiers cannot be updated due to one-way hashing | Rehash after login or controlled reset |
| Leaving KMS/HSM HMAC calls unthrottled | Compromised app abuses KMS as a guessing oracle | Constrain IAM, context, call rates, alerts, and monitoring |
| Returning different errors or status details per branch | Leaks account/version info or creates side-channel oracles | Uniform auth response structure and side-channel controls |

## 11. Pepper design checklist

Before deploying, confirm:

1. **Threat model:** Which threat is pepper mitigating—DB dumps, leaked backups, or something else?
2. **Hashing:** Using a proper password hashing function with unique random salts and benchmarked, current cost parameters?
3. **Scheme:** Pre-hash or post-hash? Are HMAC/KDF ordering, encoding, domain separation, and stored output clearly specified?
4. **Generation:** Generated via CSPRNG/KMS/HSM with sufficient entropy, never a predictable constant string?
5. **Separation:** Truly outside the database, DB backups, and environments sharing identical access permissions?
6. **Authorization:** Which workloads may use or export pepper? Does IAM restrict tenant, environment, and purpose?
7. **Online attacks:** Rate limiting, MFA, authz checks, and monitoring on both login APIs and KMS/HSM APIs?
8. **Metadata:** Persisting algorithm, parameters, salt, `schemeVersion`, and `pepperId` to verify the exact version?
9. **Rotation:** Migration on login/reset, transition window, handling for inactive accounts, and retirement criteria for old versions?
10. **Availability:** If pepper/KMS is unavailable, how are errors handled and recovered without bypassing authentication?
11. **Incident response:** If DB or pepper leaks, can you scope impact, revoke permissions, reset/migrate, and handle copies?
12. **Auditing:** Logging who altered/read/used pepper, key IDs, and outcomes without logging secrets?

## 12. Takeaways

- **Salt is public and per-record; pepper is secret and stored in a different protection boundary from the database.** They solve distinct problems and can be used together.
- **Pepper does not replace Argon2id, scrypt, or PBKDF2**, nor does it make weak passwords strong.
- **Both pre-hash and post-hash HMAC** require an unambiguous scheme and storage format. With post-hash, keeping raw password hashes in the DB defeats pepper's offline-cracking protection.
- **KMS/HSM and secrets managers** protect secrets and constrain operations, yet an authorized app can still be abused; IAM, rate limiting, and auditing remain essential.
- **Rotating pepper typically requires user passwords or resets** because password hashing is one-way; maintain key IDs/versions and plan transitions carefully.
- **Fail closed when pepper cannot be retrieved**; design proper recovery rather than silently weakening authentication.

Pepper is part of **cryptographic key management**, not merely a string tacked onto passwords. Sound design starts with three questions: **Where is the secret stored? Who is permitted to use it to verify passwords? What happens when it is leaked, lost, or rotated?**
