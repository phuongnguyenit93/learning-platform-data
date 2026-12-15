# scrypt (Memory-Hard Password-Based Key Derivation Function)

## 1. What is scrypt?

**scrypt** is a **password-based key derivation function (password KDF)** designed to make large-scale password guessing expensive in both **computation time and memory**. Common inputs to scrypt are a password, a **salt**, cost parameters **N, r, p**, and output length; the result is a derived byte sequence.

Two important applications:

1. **Storing a password verifier:** the system stores the scrypt output along with the salt and parameters, then recomputes it when the user logs in. Plaintext passwords are never stored.
2. **Deriving a key from a passphrase:** the system can use scrypt to produce a secret that protects another data key—for example, a **password-derived KEK** wrapping a **DEK** in envelope encryption.

~~~text
Password / passphrase
          |
          |    salt (public), N, r, p
          v
        scrypt
          |
          v
   Derived key bytes (dkLen)
          |
          +--> Password verifier for login verification
          |
          +--> Input secret for a data-key protection mechanism
               (requires proper protocol, algorithm, and metadata design)
~~~

**scrypt does not encrypt data, produce digital signatures, or authenticate message origin.** It generates keying material or password verification values. Encrypting content requires an algorithm such as AES-GCM with properly managed keys; signing requires a private signing key for an algorithm such as ECDSA or Ed25519.

In the **KDFs and Passwords** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, scrypt illustrates how to protect keys derived from low-entropy secrets and connects this to **key lifecycle, KMS/HSM, envelope encryption, authorization, and auditing**.

## 2. Why can't a password be used directly as an AES key?

Human-chosen passwords usually have far **less real entropy** than a random 128- or 256-bit key. Character length alone does not guarantee unpredictability: a long string following common patterns can still be guessed using dictionaries or candidate-generation rules.

If you directly do:

~~~text
AES_key = SHA256(password)
~~~

SHA-256 runs very quickly. An attacker who obtains the ciphertext or verifier can test huge numbers of candidate passwords efficiently. Although SHA-256 produces 256 output bits, hashing **cannot add entropy that the original password never possessed**.

A password KDF like scrypt solves a different problem: each candidate guess must consume substantial resources. It **does not turn a weak password into a secret with CSPRNG-grade entropy**, but it raises the cost for an attacker attempting offline guessing against stolen data.

| Input | Purpose | Typical tool |
|---|---|---|
| User password, usually low entropy | Store passwords safely against offline attack | Argon2id, scrypt, or PBKDF2 in suitable contexts |
| Passphrase needing a key to protect files | Stretch password into keying material with anti-guessing cost | scrypt/Argon2id and a clearly designed encryption protocol |
| High-entropy cryptographic secret | Derive multiple keys for independent purposes | HKDF with context separation |
| Random seed needing an AES key | Generate or derive keys from a trusted random source | CSPRNG/KMS/HSM/standard protocol KDF |

**Do not substitute HKDF for password hashing** when the input is a weak password; HKDF is primarily intended to process suitable keying material, not to make each password guess memory-intensive like scrypt.

## 3. What is memory-hardness?

An algorithm is described as **memory-hard** when efficient computation requires a substantial amount of memory, and trying to save memory inevitably incurs a steep increase in computational work under its design. scrypt leverages this property to raise the cost of running many parallel password guesses on specialized hardware.

~~~mermaid
flowchart TD
    A["Attacker has salt + verifier"] --> B["Generate candidate passwords"]
    B --> C["Each candidate must run scrypt"]
    C --> D["Consumes CPU and memory per N, r, p"]
    D --> E{"Output matches verifier?"}
    E -->|No| B
    E -->|Yes| F["Found a matching candidate"]
~~~

How this differs from a single SHA-256 hash:

- **CPU cost:** testing a password requires many more operations.
- **Memory cost:** concurrent guesses require additional memory, placing pressure on GPUs/ASICs as well as legitimate servers.
- **Tunable cost:** deployers adjust parameters within algorithm and infrastructure constraints.

Memory-hard **does not mean unbreakable**. If a user picks an extremely common password, attackers can still guess it; if configured too weakly, guessing cost is low; if configured too high, the service itself can exhaust CPU/RAM under concurrent login load.

## 4. Inputs and outputs of scrypt

scrypt is commonly written as:

\[
\operatorname{scrypt}(P,S,N,r,p,\mathrm{dkLen}) \longrightarrow DK
\]

| Component | Meaning | Secret? |
|---|---|---|
| **P** | Password/passphrase converted to bytes consistently | **Yes** |
| **S (salt)** | Random value, typically unique per record | **No** |
| **N** | Cost parameter controlling steps/memory cost, a valid power of 2 | No |
| **r** | Block-size parameter | No |
| **p** | Parallelization parameter; contributes to total work tuning | No |
| **dkLen** | Output key length in bytes | No |
| **DK** | Derived key bytes, or stored verifier depending on purpose | Protect according to its specific role |

**Salt is different from a password**: salt is created with an appropriate random source and stored alongside parameters and output. Salt does not substitute for a secret password and generally does not belong in KMS.

**N, r, p are not secret.** They must be stored so scrypt can be recomputed for historical data. For password verifiers, records typically store a format describing the algorithm, version, parameters, salt, and derived bytes.

Conceptual metadata example:

~~~yaml
# Illustrative example, not a universal format across libraries.
algorithm: scrypt
profileVersion: 1
N: 32768
r: 8
p: 1
dkLen: 32
saltBase64: "<random salt, Base64-encoded>"
derivedBase64: "<scrypt output, Base64-encoded>"
~~~

Never store plaintext passwords. **Never use a secret string in a config file as a shared salt for all users.** Salts should differ across new password records, even when two users choose the same password.

## 5. Roles of N, r, p, and dkLen

Three main parameters must be understood accurately because they drive operational cost:

| Parameter | General effect | Design notes |
|---|---|---|
| **N** | Increases CPU/memory cost of mixing | Must be in valid domain, typically a power of 2 greater than 1 |
| **r** | Controls block size and memory footprint | Combined with N, strongly affects RAM per computation |
| **p** | Controls parallel work branches, typically scaling total work roughly proportionally to p | Increasing p does not automatically imply every library allocates p times RAM by a simple formula |
| **dkLen** | Selects output byte length | Output length does not increase password entropy |

In typical scrypt implementations, the **core memory** for the mixing phase is roughly:

\[
M_{\mathrm{ROMix}} \approx 128 \times N \times r\ \text{bytes}.
\]

This is an **estimate** of the primary memory used by a single ROMix computation, not an exact peak RSS measurement across every library. Intermediate buffers, runtime structures, `p` values, and concurrent calls can increase actual consumption.

Examples when **r = 8, p = 1**:

| N | Approx. ROMix memory | Interpretation |
|---|---:|---|
| 2¹⁴ = 16,384 | 16 MiB | Illustrates a smaller resource footprint |
| 2¹⁵ = 32,768 | 32 MiB | Illustrative config used in the Java code below |
| 2¹⁷ = 131,072 | 128 MiB | Memory increases 4x compared to N = 2¹⁵ |

Computational work generally scales roughly as **N × r × p** across common configurations and implementations. Doubling N substantially raises ROMix memory and corresponding work; however, you cannot predict **exact latency** without measuring on real infrastructure.

**There is no single optimal N/r/p for every system.** Choose based on purpose (login vs. file decryption), CPU/RAM capacity, concurrency, security needs, and approved policy. The 32 MiB example here aids conceptual understanding and is **not a default recommendation for all production apps**.

### 5.1. Cost of many concurrent logins

If one scrypt computation uses ~32 MiB of ROMix RAM, **100 truly concurrent verifications** can require roughly **3.1 GiB just for the core working memory**, excluding JVM overhead, request buffers, and other software. You must bound concurrency or provision adequate resources to prevent the service from exhausting RAM.

Conversely, lowering parameters excessively for throughput makes offline guessing cheaper for an attacker who obtains the verifier database. This trade-off must be measured and decided explicitly.

## 6. How does scrypt work internally?

At the algorithm level, scrypt is standardized in **RFC 7914**. In its typical construction, it combines **PBKDF2-HMAC-SHA-256** with a **ROMix** phase, where **BlockMix** uses **Salsa20/8**.

~~~mermaid
flowchart TD
    P["Password bytes P"] --> K1["Initial PBKDF2-HMAC-SHA256"]
    S["Salt S"] --> K1
    K1 --> B["Generate blocks B"]
    B --> R["ROMix / BlockMix(Salsa20/8)"]
    R --> K2["Final PBKDF2-HMAC-SHA256"]
    P --> K2
    K2 --> DK["DK: derived bytes of length dkLen"]
~~~

The ROMix phase forces the algorithm through a sequence of operations over a relatively large memory block. Therefore, **scrypt cannot be accurately described as simply iterating SHA-256 N times**.

Key points to remember:

- You do not need to implement Salsa20/8, PBKDF2, or ROMix yourself to use scrypt; select a **vetted cryptographic library**.
- The algorithm is defined by the **entire parameter set**. Same password and salt with different N/r/p/dkLen normally yield different results.
- The exact input byte sequence of the password matters. Two visually identical Unicode forms encoded differently produce different DKs.
- Enforce a clear **UTF-8 and normalization policy** across registration, login, and recovery. Never arbitrarily change normalization rules after storing verifiers without a compatibility plan.

## 7. Salt, pepper, and nonce: three distinct concepts

| Term | Where used | Kept secret? | Core rule |
|---|---|---|---|
| **scrypt salt** | Protecting password verifiers / derived keys | No | Random, typically unique per password record |
| **Pepper** | Additional server-managed secret in some password-storage architectures | Yes | Stored outside verifier DB (e.g., secret store/KMS/HSM), governed by access control and rotation |
| **AES-GCM nonce/IV** | Differentiating per-message AEAD encryption under a DEK | Not necessarily | **Never reuse with the same AES-GCM key** |
| **ECDSA nonce k** | Secret per-signature parameter | **Yes** | Never leak or reuse improperly across messages |

### 7.1. What problem does salt solve?

Suppose two accounts pick the same password. Without salt, they could yield the same verifier; attackers can reuse hashing/derivation work across multiple accounts.

With **independent random salts**, two scrypt computations normally produce two different DKs. Salt also defeats precomputed lookup tables across multiple databases.

**Salt is not meant to make passwords harder to guess by hiding the salt value.** Salt is stored alongside the output and can be public. An attacker can still guess passwords per record; the protection comes from having to pay scrypt's cost for each guess against that salt.

Typically, generate salts with a **CSPRNG**, e.g., 16 bytes (128 bits) for each new record. Check your specific library's policy and format requirements if they differ.

### 7.2. Is pepper mandatory?

**Pepper** is an optional additional secret kept separate from the password verifier database to add a layer of control. It **does not replace scrypt, random salts, or strong passwords**. Using pepper requires careful design: e.g., a well-defined pre- or post-hashing HMAC step per policy, protecting the pepper key in KMS/HSM, and having a rotation plan.

If pepper is lost and verifiers cannot be recomputed, the system may have to require users to reset passwords or run a complex migration. Never casually splice a "pepper" string into a formula without evaluating the protocol.

## 8. Storing login passwords with scrypt

Typical **registration** flow:

1. Receive password over a secure channel and process per encoding policy.
2. Generate a **fresh independent salt** via CSPRNG for that password.
3. Choose a benchmarked and approved **N/r/p/dkLen profile**.
4. Run scrypt to generate the verifier.
5. Store **algorithm/version, N, r, p, salt, and verifier**. Never store plaintext passwords.

**Login** flow:

1. Read the account's stored profile and salt.
2. Verify that the profile is in the **allowed configuration list**, never accepting arbitrary unbounded N/r/p from tampered records.
3. Run scrypt on the submitted password with the stored salt and parameters.
4. Compare against the stored verifier using an appropriate comparison API to avoid unnecessary timing leaks.
5. Execute account checks, **rate limiting, anomaly detection, and MFA if applicable**.
6. If the verifier uses an older profile, consider **rehashing with new parameters and a fresh salt after successful login** per upgrade policy.

~~~mermaid
flowchart LR
    P["Submitted password"] --> S["scrypt with stored salt + profile"]
    DB["Verifier + salt + N/r/p/version in DB"] --> S
    S --> V["Compare derived bytes"]
    V --> D{"Match?"}
    D -->|No| X["Reject, log safely"]
    D -->|Yes| A["Check account and policy"]
    A --> R["Sign in / rehash if needed"]
~~~

**Security note:** Do not treat successful password verification as reason to skip **account lockout, session controls, MFA, credential-stuffing defenses, monitoring, or auditing**. scrypt primarily raises the cost of **offline attacks when verifier data is stolen**, and does not by itself stop millions of live login requests.

## 9. Java: using scrypt with Bouncy Castle

**Java Standard Edition does not guarantee scrypt as a mandatory built-in JCA service.** Using scrypt in Java requires an appropriate library or provider. The example below uses **Bouncy Castle** via `org.bouncycastle.crypto.generators.SCrypt`. Add the `org.bouncycastle:bcprov-jdk18on` dependency at a project-vetted and approved version before running.

The following **Java 17+ example** demonstrates creating verifiers and checking passwords against a fixed profile:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import org.bouncycastle.crypto.generators.SCrypt;

public final class ScryptPasswordExample {
    private static final SecureRandom RANDOM = new SecureRandom();

    // Illustrative values; benchmark and select an appropriate profile.
    private static final int N = 1 << 15;  // 32768
    private static final int R = 8;
    private static final int P = 1;
    private static final int DK_LEN = 32;
    private static final int SALT_LEN = 16;

    public record StoredVerifier(
            int n, int r, int p, String saltB64, String derivedB64) {}

    public static StoredVerifier register(byte[] passwordUtf8) {
        byte[] salt = new byte[SALT_LEN];
        RANDOM.nextBytes(salt);

        byte[] derived = SCrypt.generate(
            passwordUtf8, salt, N, R, P, DK_LEN
        );
        try {
            return new StoredVerifier(
                N, R, P,
                Base64.getEncoder().encodeToString(salt),
                Base64.getEncoder().encodeToString(derived)
            );
        } finally {
            Arrays.fill(derived, (byte) 0);
        }
    }

    public static boolean verify(
            byte[] passwordUtf8, StoredVerifier stored) {
        // Example supports only one profile. Do not accept arbitrary
        // parameters from untrusted records to prevent CPU/RAM DoS.
        if (stored.n() != N || stored.r() != R || stored.p() != P) {
            throw new IllegalArgumentException("Unsupported scrypt profile");
        }

        byte[] salt = Base64.getDecoder().decode(stored.saltB64());
        byte[] expected =
            Base64.getDecoder().decode(stored.derivedB64());
        if (salt.length != SALT_LEN || expected.length != DK_LEN) {
            throw new IllegalArgumentException("Invalid stored verifier");
        }

        byte[] actual = SCrypt.generate(
            passwordUtf8, salt, N, R, P, DK_LEN
        );
        try {
            return MessageDigest.isEqual(expected, actual);
        } finally {
            Arrays.fill(actual, (byte) 0);
            Arrays.fill(expected, (byte) 0);
        }
    }

    public static void main(String[] args) {
        byte[] password = "demo-only-not-a-real-secret"
            .getBytes(StandardCharsets.UTF_8);
        try {
            StoredVerifier record = register(password);
            if (!verify(password, record)) {
                throw new IllegalStateException("Verification failed");
            }

            byte[] incorrect = "wrong-demo-password"
                .getBytes(StandardCharsets.UTF_8);
            try {
                if (verify(incorrect, record)) {
                    throw new IllegalStateException("Wrong password accepted");
                }
            } finally {
                Arrays.fill(incorrect, (byte) 0);
            }
            System.out.println("scrypt verifier OK");
        } finally {
            Arrays.fill(password, (byte) 0);
        }
    }
}
~~~

### 9.1. Analysis of the example

- **`SCrypt.generate`** takes **password bytes, salt, N, r, p, dkLen** and returns derived bytes. This is a Bouncy Castle API, not a standard built-in `MessageDigest` method.
- **`StoredVerifier`** is purely an illustrative data model. Production systems require versioned formats/serializers, schema validation, and size bounds.
- **Salt is generated with `SecureRandom`** and stored in Base64. Base64 is **representation encoding**, not secrecy encryption.
- **`MessageDigest.isEqual`** compares derived bytes; validate lengths and algorithm policy beforehand.
- **The example supports only one fixed profile** to avoid accepting a record with an enormous `N` from untrusted inputs. Production deployments need a **versioned profile registry**, resource bounds, and an upgrade path for older verifiers.
- The code uses **`byte[] passwordUtf8`** to emphasize that cryptographic inputs are bytes. The password ingestion layer must handle Unicode, sensitive-data lifetime, and `char[]`/`byte[]` conversions consistently.
- **`Arrays.fill`** only reduces the lifetime of arrays managed by the application; it does not guarantee erasing every copy inside the JVM/provider.
- **`main`** uses dummy demo passwords; never embed real passwords in source code.

### 9.2. Profile selection and input controls

Before moving to production, you should:

1. Benchmark scrypt runtime on real infrastructure, including **p95/p99 under concurrent logins**.
2. Define CPU/RAM caps for login endpoints and rate-limiting rules.
3. Persist the profile version in the DB; restrict parameters to those the system explicitly supports.
4. Design migration when increasing cost; never alter stored parameters on an existing verifier and expect verification to still match.
5. Enforce safe logging: **never log passwords, derived bytes, or pepper secrets**.
6. Test Unicode passwords, byte encodings, very long passwords, malformed stored records, and concurrent requests.

**Warning:** For user passwords, **Argon2id** is a compelling modern option where vetted libraries and policies permit. **scrypt** remains a sound memory-hard alternative in many ecosystems; **PBKDF2** may be required where specific compatibility or compliance rules apply. Choose based on threat model and standards, not algorithm name alone.

## 10. Deriving keys for passphrase-based file encryption

scrypt can also be used when someone needs to unlock an encrypted file with a **passphrase**. The design should clearly separate:

- **Passphrase:** human-memorized secret with limited entropy.
- **Salt + scrypt parameters:** public metadata used to derive the password-derived key.
- **Password-derived KEK:** secret key used to protect the **DEK**.
- **DEK:** random CSPRNG-generated key that encrypts data with AES-GCM.
- **AES-GCM nonce:** value that must never be reused under the same key when encrypting; distinct from the scrypt salt.

~~~mermaid
flowchart TD
    P["Passphrase"] --> KDF["scrypt(salt, N, r, p)"]
    S["Public salt & profile"] --> KDF
    KDF --> KEK["Passphrase-derived KEK"]
    C["CSPRNG"] --> DEK["Random DEK"]
    DEK --> ENC["AES-GCM encrypts file"]
    F["Plaintext file"] --> ENC
    ENC --> CT["Ciphertext + nonce + tag"]
    KEK --> WR["AEAD/key wrap per design"]
    DEK --> WR
    WR --> ED["Encrypted DEK"]
    CT --> STORE["Store metadata + ciphertext"]
    ED --> STORE
    S --> STORE
~~~

**File creation flow:**

1. Generate a **random DEK** to encrypt content using a supported AEAD cipher.
2. Generate a **random salt** for the passphrase derivation.
3. Run scrypt with a controlled profile to derive the **KEK** or keying material required to protect the DEK.
4. Use the KEK with a **standard wrapping/AEAD** mechanism to protect the DEK. If using AEAD, handle nonces, tags, and AAD properly; never encrypt via XOR or string concatenation.
5. Store ciphertext, encrypted DEK, salt, N/r/p/dkLen, format, algorithm version, nonce, and AAD metadata according to a validated schema.

**File open flow:** receive passphrase, extract salt/profile from bounded metadata, re-derive KEK, attempt to unwrap the DEK, and decrypt the file. If the passphrase is wrong or metadata/ciphertext was tampered with, authentication of the DEK/data protection layer must fail; never output unauthenticated plaintext.

### 10.1. Why use a random DEK rather than encrypting the entire file directly with a password-derived key?

There are two key operational reasons:

- **Changing passwords:** if the DEK remains secure and the mechanism supports it, you can unwrap the DEK with the old passphrase's KEK and **rewrap it with the new passphrase's KEK**, without necessarily re-encrypting the entire file. You must still supply a **fresh salt**, appropriate profile, and handle metadata properly.
- **Access control/rotation:** different files or objects can use independent DEKs; compromising one DEK has a smaller blast radius than sharing one password-derived key across all data.

However, **if the DEK was compromised**, merely rewrapping does not make the old DEK safe again; you may need a new DEK and data re-encryption. If a passphrase was guessed and an attacker already copied the encrypted DEK and ciphertext, changing the passphrase afterward **does not erase already-stolen or decrypted copies**.

### 10.2. What if the passphrase is forgotten?

If the passphrase is the **only** way to derive the KEK that unwraps the DEK, losing the passphrase can make the data **unrecoverable**. A production system must decide upfront whether to allow:

- Encrypting an extra copy of the DEK under an independent **recovery key**.
- Organizational recovery via **KMS/HSM** with multi-step authentication/approval workflows.
- Restoring from separately encrypted backups with independent key management.

Every recovery path also introduces a new trust boundary: who may use the recovery key, how it is audited, and how it is revoked during an incident.

## 11. scrypt with KMS/HSM and envelope encryption

**KMS (Key Management Service/System)** manages key lifecycles and usage permissions; an **HSM (Hardware Security Module)** protects key material and performs cryptographic operations inside a dedicated hardware boundary. scrypt computes from a passphrase; not every KMS/HSM exposes a direct scrypt API.

An architecture can divide responsibilities:

| Component | Responsibility |
|---|---|
| **Application** | Securely ingest passwords, enforce allowed profiles, run scrypt via approved library or API |
| **Verifier database** | Store salt, N/r/p, algorithm/version, and password hashing output |
| **KMS/HSM** | Protect pepper / recovery keys / top-level KEKs or run wrap/sign/decrypt via supported APIs |
| **DEK** | Encrypt data with AES-GCM or suitable AEAD |
| **KEK** | Wrap DEKs; may be passphrase-derived or managed in KMS depending on model |
| **Audit/IAM** | Restrict key usage, detect abnormal logins, and track rotation/recovery |

**Example:** an enterprise document management system may use a **KMS KEK** to protect DEKs and **scrypt** to store account password verifiers. The two mechanisms have distinct roles. Not every DEK needs to be derived from a user password.

If the system uses a **passphrase-derived KEK**, note that an attacker obtaining the encrypted DEK can perform **offline password guessing** if they have enough metadata and ciphertext to test candidates. scrypt makes each guess costlier, yet does not replace strong passwords, recovery mechanisms, and access policies.

### 11.1. When should scrypt NOT be used?

Do not use scrypt as a substitute for tools built for other jobs:

- **Generating random DEKs:** use a CSPRNG/KMS/HSM rather than treating a password KDF as a general-purpose random generator.
- **Deriving multiple keys from high-entropy secrets:** HKDF and domain separation are usually more appropriate.
- **Encrypting data:** use AES-GCM or an appropriate AEAD cipher; scrypt only outputs keying material.
- **Digital signatures:** use ECDSA/Ed25519/RSA-PSS with a private signing key.
- **MAC authentication:** use HMAC or an appropriate MAC API.
- **Protecting passwords from online credential stuffing:** requires rate limiting, MFA, and monitoring; scrypt does not solve this alone.

## 12. Lifecycle of scrypt records and derived keys

In key management, separate the **password verifier lifecycle** from the **password-derived encryption key lifecycle**:

~~~mermaid
flowchart LR
    A["Choose password / receive passphrase"] --> B["Generate salt and profile"]
    B --> C["scrypt derives bytes"]
    C --> D{"Purpose?"}
    D -->|Verifier| E["Store verifier + metadata"]
    D -->|Protect DEK| F["Wrap DEK with derived KEK"]
    E --> G["Verify password & monitor"]
    F --> H["Controlled DEK unwrapping"]
    G --> I["Upgrade profile / change password"]
    H --> I
    I --> J["Revoke credentials / rewrap or migrate"]
~~~

| Event | For password verifiers | For password-derived KEKs |
|---|---|---|
| **Creation** | Generate salt and run scrypt; store parameters | Derive KEK and wrap DEK with context |
| **Usage** | Recompute and compare output | Unwrap DEK then decrypt authorized data |
| **Parameter upgrade** | Rehash when valid password is supplied, using new salt/profile | Must rewrap corresponding DEKs under new KEK when changing derivation profile |
| **Password change** | Create new verifier with fresh salt | Requires valid old DEK/KEK to rewrap, or a recovery mechanism |
| **Credential revocation** | Block login and invalidate active sessions | Revoke unwrap access, rotate KEK/DEK per incident scope |
| **Destruction** | Delete verifier data per retention policy | Controlled key/data deletion; avoid bricking valid ciphertexts |

**Simply updating stored N/r/p without recomputing the derived output is wrong.** The same password and salt under a different profile yields a different DK; changing parameters requires a migration process with access to the input secret.

### 12.1. There is no identical periodic "rotation" across all cases

For **login verifiers**, do not force users to change passwords on an arbitrary schedule without a specific risk or policy reason; prioritize strong passwords, breach detection, MFA, and increasing work factors when appropriate.

For **DEKs/KEKs**, rotation schedules depend on cryptoperiod, data protection purpose, algorithm bounds, and migration feasibility. For **peppers**, you need a rotation mechanism and a clear plan for legacy verifiers.

If a passphrase is compromised, simply swapping the salt does not render prior ciphertexts safe again: an attacker may already possess the password, encrypted DEK, and ciphertext. Identify affected keys and data, then deploy fresh protection.

## 13. Operational risks and how to avoid them

| Mistake | Consequence | Mitigation |
|---|---|---|
| Storing **`SHA256(password)`** instead of a password KDF | Cheap offline dictionary attacks | Use Argon2id/scrypt/PBKDF2 appropriately with salt and work factor |
| Using **one fixed salt** for all accounts | Accounts with the same password yield identical verifiers; aids bulk attacks | Generate a new CSPRNG salt per record |
| Hiding salt while neglecting password strength | Treating salt as the secret | Keep secrecy in password/pepper; manage algorithm properly |
| Setting N/r/p too low | Attackers test candidates rapidly | Benchmark and select an appropriate system profile |
| Setting N/r/p too high on public endpoints | RAM/CPU exhaustion during concurrent logins | Rate limits, concurrency caps, bounded profiles, capacity planning |
| Allowing clients to send arbitrary N/r/p | Resource exhaustion and denial of service | Read validated profiles from config/DB, enforce strict bounds |
| Omitting salt/params/algorithm version | Impossible to verify or migrate verifiers | Store full metadata in a versioned structure |
| Comparing verifiers with ad-hoc string comparison | Potential timing leaks or encoding bugs | Compare bytes with an appropriate API, checking length |
| Logging passwords in logs, exceptions, or traces | Direct credential leakage | Never log secrets; redact and restrict log access |
| Holding passwords in long-lived Java Strings | Hard to control memory copy retention | Choose appropriate byte/char[] flows and minimize copies |
| Reusing a password-derived key across unrelated purposes | Increases coupling and cross-use risk | Use protocol purpose separation, KDF/HKDF properly |
| Changing parameters without rehashing/rewrapping | Fails password verification or loses data access | Versioned, tested migration flows |
| Confusing scrypt salt with AES-GCM nonce | Nonce reuse breaks AEAD | Manage nonces separately per key/encryption |
| Assuming scrypt alone blocks online attacks | Credential stuffing and online brute force still occur | MFA, rate limits, anti-abuse, auditing |
| Destroying passphrase-derived keys before handling DEKs | Encrypted data may become unrecoverable | Inventory ciphertexts, backups, and recovery before destruction |

## 14. Design scenario: password-protected record storage service

A service provides a document vault for each customer. Sensitive data is encrypted with **AES-GCM**, and users log in with a password.

**The initial design had three flaws:**

1. The system took **`SHA256(password)`** as the AES key for all records in the account.
2. All accounts shared a fixed constant salt, causing identical verifier values for identical passwords.
3. When a user changed their password, the system only updated the hash column in the user table and lost the ability to decrypt older data.

**Improved design:**

1. Use **scrypt or a chosen password hashing algorithm** for the login verifier, with a per-account random salt and stored profile.
2. Generate **independent DEKs via CSPRNG** to encrypt data at the appropriate granularity. With envelope encryption, protect DEKs using a **KEK in KMS** or a thoroughly evaluated password-derived KEK model.
3. If the password is solely for login, a **KMS-backed KEK** decouples password changes from reading/writing DEKs. The application only invokes KMS when IAM and business permissions permit.
4. If the passphrase genuinely protects the DEK, implement **unwrap with old secret then rewrap with new secret**; design recovery and auditing before release.
5. Store AES-GCM payloads with **unique nonce per DEK, authentication tag, key version, and AAD metadata**.
6. Authorize and audit password changes, credential resets, session revocations, DEK unwraps, and data recovery appropriately; never write plaintext passwords or key material to logs.

~~~text
Login:
 password -> scrypt + salt -> compare verifier -> account authentication
                                             |
                                             v
                                 IAM/authorization/session
                                             |
                                             v
                                  KMS permission to unwrap DEK

Data protection:
 CSPRNG -> DEK -> AES-GCM -> ciphertext + nonce + tag
              |
              +-> KEK in KMS -> encrypted DEK
~~~

**Distinction to keep clear:** Protecting password verifiers with scrypt is one objective; controlling who can ask KMS to unwrap DEKs is another. When designed correctly, a leaked password does not automatically expose DEKs from DB data alone, yet a compromised account can still abuse application-level access. Multi-factor authentication and context-aware authorization remain essential.

## 15. Testing and auditing

| Scenario | Expected outcome |
|---|---|
| Correct password, unchanged salt/profile and verifier | Verification succeeds |
| Wrong password | Verification fails |
| Same password, two independent fresh salts | Verifiers normally differ |
| Changing one of N/r/p | Derived bytes must not match the old profile |
| Verifier record with abnormal N | Rejected before allocating dangerous amounts of RAM |
| Malformed Base64/salt/derived bytes | Error handled safely without leaking secrets |
| Concurrent logins exceeding limit | Throttled or queued; does not exhaust all RAM |
| Passwords with Unicode and special characters | Consistent encoding between registration and login |
| Password change generating new verifier | Uses fresh salt, current profile, invalidates old credentials per policy |
| Upgrading parameters after successful login | New verifier validates properly, old data remains intact |
| Passphrase-derived KEK rotated | DEK rewrapped properly; data decrypts and passes AEAD verification |
| Account or KMS permissions revoked | Unauthorized login/unwrap requests are rejected |
| Wrong AES-GCM nonce/tag/AAD | Unauthenticated data is rejected |
| Password, pepper, or derived key appears in logs | Test fails; leak source must be eliminated |

A test generating 1,000 non-colliding salts **does not prove collisions are impossible**; its goal is verifying RNG usage and salt handling. Choosing scrypt parameters still requires cost evaluation on real hardware and against the threat model.

**Sensible audit records** include: acting account/service, timestamp, login/password-change outcome, profile version, referenced key, KMS call authorization, and outcome. Never record passwords, peppers, derived KEKs, sensitive plaintext, or active access tokens.

## 16. Self-check questions

**Question 1. Is scrypt a data encryption algorithm?**

**Answer:** No. scrypt is a password-based KDF. It outputs derived bytes; encrypting data requires an encryption algorithm such as AES-GCM with appropriate key and nonce.

**Question 2. What is the goal of memory-hardness?**

**Answer:** To make testing many candidate passwords costly in memory as well as CPU, particularly against offline attacks running many trials in parallel.

**Question 3. Does scrypt salt need to be kept secret?**

**Answer:** No. Salt is normally stored publicly with the verifier. Generate it randomly and use a fresh salt for every new record/password.

**Question 4. Is a single SHA-256 hash sufficient for passwords?**

**Answer:** No. SHA-256 is far too fast for low-entropy passwords; use password hashing/KDFs built to resist guessing.

**Question 5. Why must N, r, p be stored alongside the verifier?**

**Answer:** scrypt's output depends on those parameters. Verification must reuse the exact profile that created the value, unless performing a deliberate migration.

**Question 6. Does doubling N always make an application safer?**

**Answer:** Not simply. Raising N increases guessing cost but also increases CPU/RAM demand for legitimate traffic and can cause DoS if concurrency is unbounded. Benchmark and design holistically.

**Question 7. Are scrypt and HKDF interchangeable?**

**Answer:** No. scrypt imposes cost to deter guessing of human-chosen secrets; HKDF derives context-bound keys from suitable keying material and does not replace password hashing.

**Question 8. When using scrypt to protect a DEK, is AES-GCM still needed?**

**Answer:** Yes, if data needs encryption. scrypt only derives the KEK/keying material; the DEK encrypts data via AEAD and is wrapped with an appropriate mechanism.

**Question 9. Does changing a passphrase force re-encrypting the entire file?**

**Answer:** Not necessarily, if the design uses a random DEK and simply rewraps the DEK with the new KEK. If the DEK itself was compromised, you generally need to rotate the DEK and re-encrypt.

**Question 10. Is pepper the same as salt?**

**Answer:** No. Salt is stored alongside the verifier and need not be secret; pepper is an additional secret protected outside the DB with its own lifecycle and rotation.

**Question 11. Does Java's `MessageDigest` provide scrypt in every JDK?**

**Answer:** No. A supporting library/provider such as Bouncy Castle is required; `MessageDigest.getInstance("SHA-256")` does not replace scrypt.

**Question 12. If the password verifier database is stolen, does scrypt guarantee attackers cannot guess passwords?**

**Answer:** No. scrypt increases the cost of each guess; weak passwords can still be guessed, so strong passwords and other controls remain necessary.

**Question 13. How do an AES-GCM nonce and an scrypt salt differ?**

**Answer:** Salt feeds the password KDF and should be unique per record; an AES-GCM nonce feeds encryption and must never repeat under the same encryption key. The two cannot be swapped arbitrarily.

**Question 14. When raising scrypt parameters, can you just update `N` in the DB?**

**Answer:** No. You must recompute derived bytes under the new configuration from the valid password, while supporting verification of legacy verifiers during migration.

## 17. Design checklist and takeaways

Before using scrypt in a real system, verify:

- **Purpose:** Is scrypt storing password verifiers, protecting DEKs, or serving another role? Is it conflated with encryption or digital signatures?
- **Input:** Are UTF-8/Unicode handled consistently and password copies minimized/cleared in memory?
- **Salt:** Is a fresh CSPRNG salt generated per record/password change and persisted?
- **Parameters:** Have N/r/p/dkLen been benchmarked on real infrastructure with DoS caps?
- **Metadata:** Are algorithm/version, salt, profile, and format saved sufficiently for verification and migration?
- **Library:** Are you using a vetted library/provider rather than hand-rolling ROMix or misusing SHA-256?
- **Online defense:** Are rate limiting, MFA, session protection, credential-stuffing monitoring, and auditing in place?
- **Key lifecycle:** If scrypt derives a KEK, can DEKs be rewrapped on password change/revocation, backups protected, and data recovered?
- **KMS/HSM:** Are key usage permissions, pepper/recovery key storage, and audit policies separated?
- **Incident response:** If verifiers, passwords, peppers, or DEKs leak, does the system know the blast radius and rotation/migration plan?

**Takeaway:** **scrypt is a memory-hard password-based KDF**, raising the price of each offline password guess via **N, r, p** and a proper salt. It **does not add entropy to a weak password**, replace online authentication controls, encrypt data, or replace digital signatures. When properly paired with **CSPRNGs, KMS/HSM, DEK/KEK, envelope encryption, authorization, auditing, and key lifecycle management**, scrypt is a valuable component of a secure key protection system.
