# Password salt: why does every password need its own salt?

> **Chapter:** KDFs and Passwords  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS

When storing passwords, systems should never store plaintext or any value reversible back to the password. The standard approach is storing a **password verifier** produced by a dedicated *password hashing function* with a **salt** and cost parameters. A **password salt** is a value—usually generated randomly—supplied to password hashing so each verifier creation has its own unique context. Two accounts with **the exact same password** should have **two different salts**, yielding two distinct verifiers.

Salt is usually **not secret** and can be stored right alongside the password verifier. The value of salt lies in preventing mass reuse of precomputed hash results and forcing attackers to handle each salt individually, rather than keeping the salt hidden.

Within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, distinguish password salt from **symmetric keys, private keys, HMAC keys, and KEKs/DEKs**. Cryptographic keys require lifecycles covering generation, provisioning, storage, usage, rotation, revocation, and destruction; a salt carries no signing or decryption privilege to grant to applications, yet properly managing salts, verifiers, and optional secrets like **pepper** remains essential to secure authentication.

After this lesson, you can:

- Explain what password salt protects against and **what it does not protect against** when a password table is stolen.
- Distinguish **salt**, **pepper**, **password**, **password verifier**, **nonce/IV**, and **HKDF salt**.
- Design a storage structure holding **algorithm, version, parameters, salt, and hash** to support upgrades over time.
- Understand the difference between fast **SHA-256** and **Argon2id/scrypt/bcrypt/PBKDF2** for passwords.
- Demonstrate generating salts and creating/verifying verifiers using **Java 17/PBKDF2**.
- Establish processes for parameter changes, legacy password migration, and responding to database or pepper leaks.

## 1. The original problem: identical passwords produce identical hashes

Cryptographic hash functions like SHA-256 are **deterministic**: identical input bytes always yield the same digest. If stored directly:

```text
user_a: password = "Spring2026!"
user_b: password = "Spring2026!"

SHA-256("Spring2026!") = H
database:
  user_a -> H
  user_b -> H
```

If an attacker steals this table, they can spot accounts sharing the same hash, test a list of common passwords, and match one calculation against **many users**. With a fast hash function, testing massive candidate lists offline is cheap. SHA-256's *preimage resistance* still **does not make an easily guessable password hard to guess**.

When adding a distinct salt per credential:

```text
salt_a = random(16 bytes)
salt_b = random(16 bytes) // differs from salt_a with overwhelming probability

verifier_a = PasswordKDF("Spring2026!", salt_a, params)
verifier_b = PasswordKDF("Spring2026!", salt_b, params)

database:
  user_a -> {salt_a, params, verifier_a}
  user_b -> {salt_b, params, verifier_b}
```

Now, two accounts using the same password normally have **different verifiers**. When an attacker wants to test the candidate `"Spring2026!"`, they must run the KDF with **each record's specific salt**.

**Critical limitation:** salt does not add entropy to a password, does not prevent an attacker from guessing a weak password per account, and does not slow down each individual guess. Only a **costly password hashing function** makes each guess expensive in time/memory; salt prevents reusing test results across many different salts.

## 2. How salt participates in password hashing

Simple notation:

\[
V = \operatorname{PasswordKDF}(P,S,\theta)
\]

Where:

| Component | Meaning | How should it be protected? |
|---|---|---|
| \(P\) | User-supplied password | **Secret**; avoid storing plaintext or logging |
| \(S\) | Per-credential salt | Usually **not secret**; must be stored intact |
| \(\theta\) | Parameters: version, memory, iterations, parallelism, output length | Usually public; valid values must be enforced |
| \(V\) | Derived password verifier / hash | Needs access control against unauthorized reading or modification |

At login, the application reads the stored **salt + parameters**, applies the same function to the newly entered password, and compares the result against the verifier.

```mermaid
flowchart TD
    REGISTER["Registration / password change"] --> RANDOM["Generate unique salt via CSPRNG"]
    REGISTER --> PASS["Receive password securely"]
    RANDOM --> KDF["Password hashing: Argon2id / approved algorithm"]
    PASS --> KDF
    CONFIG["Cost parameters, version"] --> KDF
    KDF --> DB["Store algorithm + params + salt + verifier"]
    LOGIN["Login: candidate password"] --> VERIFY["Re-run KDF with stored salt/params"]
    DB --> VERIFY
    VERIFY --> DECISION{"Verifier matches?"}
    DECISION -->|"Yes"| AUTH["Continue authentication and issue session"]
    DECISION -->|"No"| DENY["Reject, apply anti-guessing controls"]
```

### 2.1. Why must salt accompany the verifier?

The **exact same salt value** must be reused to check a registered password. If the salt is lost, the application normally **cannot reconstruct the verifier** from an entered password. Salt must be kept alongside algorithm/parameter identifiers so verification and upgrades continue working across restarts, backups, and provider changes.

Salt exposure alone does not constitute an incident like password or private key compromise. Conversely, if an attacker obtains **both salt and verifier**, they can still run **offline password guessing**; that is why dedicated KDFs and strong passwords remain necessary.

## 3. Essential properties of a password salt

### 3.1. Unique per credential

Prefer a **fresh salt every time a verifier is created**: when a user registers, changes their password, or the system rehashes a credential. Two records should never intentionally share a salt, even if the same user reuses a password. A sufficiently long random salt will virtually never collide without querying the entire database.

**Common length:** **16 random bytes (128 bits)** is a sound practical choice for password salts in many password hashing libraries. Some formats or algorithms specify their own requirements; always follow the specific API or standard. Never truncate salts to a few bytes just to save storage.

With \(q\) independent, uniform 128-bit salts from a CSPRNG, the birthday-bound probability of at least one collision is approximately:

\[
p_{\mathrm{collision}}\approx\frac{q(q-1)}{2^{129}}.
\]

Even with a million salts, random collision probability under this model is vanishingly small. This is **not an absolute guarantee**: a flawed RNG, repeated VM snapshot state, or deliberately assigning the same salt breaks the assumption.

### 3.2. Generated from a cryptographic random source

In Java, use `java.security.SecureRandom`:

```java
import java.security.SecureRandom;

SecureRandom secureRandom = new SecureRandom();
byte[] salt = new byte[16];
secureRandom.nextBytes(salt);
```

Do not use `java.util.Random`, current timestamps, usernames, or sequential user IDs in place of a CSPRNG. **Secrecy/unpredictability of salt is not the core requirement the way it is for a nonce challenge**, yet using a CSPRNG ensures good distribution, prevents duplicates, and avoids structured patterns from design mistakes.

### 3.3. Can be public, but integrity must be preserved

Salt is normally stored right inside the verifier string or a database column. You do not need to encrypt salt just to "keep it secret"; the system still must protect the **entire database** from unauthorized reads and writes.

An attacker able to **overwrite salts and verifiers** can replace an account's verifier with a value computed for a password of their choosing. That is an **authentication data integrity** compromise, not evidence that salt needed hiding.

### 3.4. Salt has no independent expiration lifetime

Salt is bound to a specific verifier throughout that verifier's life. There is no requirement to "rotate salt every 30 days" the way you rotate a secret key. To change a salt, the application must **recompute the password verifier using the real password** or execute a properly designed reset/migration flow.

**Simply replacing the salt in the database while keeping the old hash** prevents valid passwords from verifying. Retaining an old salt in backups can be necessary for verifying backed-up state, though verifier backups remain subject to strict security and retention policies.

## 4. Which attacks does salt defend against?

### 4.1. Precomputation and rainbow tables

Attackers can precompute hash tables for common passwords before stealing a database. If every user stores `SHA-256(password)`, one table checks many accounts simultaneously.

With unique salts, password hashing inputs differ across records. A precomputed table built for User A's salt cannot be reused directly for User B's salt. Precomputing tables across every possible 128-bit salt is practically infeasible.

**Salt eliminates shared precomputation; a password KDF makes each trial costly.** The two work together.

### 4.2. Making "two users share a password" harder to spot

Without salt, two accounts choosing the same password under the same algorithm produce identical hashes. With distinct salts, the two verifiers normally differ, so **sharing cannot be inferred merely by comparing hash strings**.

Nevertheless, if an attacker tests a weak password against both salts, they can still discover both accounts use that password. Salt does not replace strong password rules, MFA, or breached-password checks.

### 4.3. Salt does not stop offline attacks on a single account

Once an attacker has `{salt, verifier, params}` for a user, they can test `PasswordKDF(candidate, salt, params)` candidate by candidate and compare. What stops rapid testing is **KDF cost and password entropy**, not hiding the salt.

### 4.4. Salt does not stop online guessing

Even a system using Argon2id and proper salts remains exposed to **credential stuffing** or password guessing through the login page. You need rate limiting, appropriate automation defenses, anomaly detection, MFA, and session management. Never confuse protecting a stolen database with protecting a live login endpoint.

## 5. Distinguishing salt, pepper, nonce, IV, and key

| Concept | Kept secret? | Role | Lifecycle / storage location |
|---|---|---|---|
| **Password salt** | No | Makes verifier derivation unique per credential | Stored alongside verifier; changed on rehash/reset |
| **Pepper** (optional) | **Yes** | Additional secret defending against DB-only verifier dumps | Stored outside DB in a secrets manager/KMS/HSM; has versioning and rotation plan |
| **Password** | **Yes** | User-known secret for authentication | Never stored in plaintext; handled transiently during registration/verification |
| **Password verifier** | Not a key, yet sensitive | Value compared during authentication | Protect DB from unauthorized reading, writing, and copying |
| **AES-GCM nonce/IV** | Usually no | Distinguishes encryptions under the same key; must not repeat per rules | Stored with ciphertext/tag |
| **HKDF salt** | Usually no | Extract-step parameter when deriving keys from input key material | Per protocol/KDF; not strictly unique per password |
| **HMAC key / KEK / DEK** | **Yes** | Keys to compute MACs, wrap keys, or encrypt/decrypt data | Managed purpose, permissions, rotation, revocation/destruction |

### 5.1. How does salt differ from pepper?

Salt is **public and distinct per record**. Pepper is an additional **secret**, typically scoped across many credentials and kept **outside the password verifier database**. A design may incorporate pepper in a well-defined HMAC step within the password hashing flow; its application must rely on vetted libraries and designs.

Pepper makes it harder for an attacker holding **only a database dump** to verify password candidates without the pepper. However, it adds operational dependencies: when pepper leaks, affected users must be evaluated; when pepper is lost, some designs **cannot verify existing passwords**. Thus, backup, versioning, rotation, and migration policies are essential.

**Never hard-code pepper** in source code or alongside the database, never treat salt as pepper, and never turn a "system-wide salt" into a single secret replacing per-user salts.

### 5.2. Password KDF salt vs. HKDF salt

In password hashing, per-credential salts separate verifiers and defeat precomputed tables. In **HKDF**, salt typically feeds the **Extract** step on high-entropy input keying material; salt selection rules follow the **protocol and key schedule**, not identically the per-account rule of password hashing.

**HKDF is not a default password hashing mechanism.** HKDF is built to derive keys from suitable input material, not to impose dedicated memory/time cost to slow offline password guessing.

### 5.3. Salt is not an IV/nonce

With **AES-GCM**, never reuse a **(key, nonce)** pair across encryptions requiring unique nonces. Argon2id/PBKDF2 salts instead separate verifiers across credentials. Never pick a fixed salt as a nonce for every ciphertext under the same DEK, and never assume AES-GCM nonces can be reused simply because salts are public.

## 6. Choosing the right password hashing function

**SHA-256, SHA-512, and SHA-3** are cryptographic hashes serving critical security goals, yet they run relatively fast. When storing human-chosen passwords, speed favors attackers guessing large candidate sets if a database leaks. Instead of `SHA-256(password || salt)`, use a **cost-tunable password hashing function**.

| Option | Characteristics | When to consider |
|---|---|---|
| **Argon2id** | Modern **memory-hard** password hashing; tunable memory \(m\), passes \(t\), parallelism \(p\) | Usually preferred for new systems if libraries and operations support it |
| **scrypt** | KDF based on memory and compute demands; parameters \(N,r,p\) | Suitable option in certain ecosystems |
| **bcrypt** | Cost-factor password hashing, common in legacy systems | May need maintenance; note input/encoding limits and upgrade plans |
| **PBKDF2-HMAC-SHA-256** | Iterated HMAC; broad support in Java/JCA | Suitable for compatibility or specific compliance rules; **not memory-hard** |
| **SHA-256(password + salt)** | Fast hash without memory-hard/cost controls like the KDFs above | **Do not choose as password verifier for new systems** |

**Parameters must be tuned via benchmarks on target infrastructure**, weighing load capacity, login latency, policy, libraries, and threat context. Setting cost too low eases brute force; setting cost too high risks DoS if attackers trigger many simultaneous verifications. Parameters can be raised over time via rehashing on successful login.

### 6.1. Why doesn't salt replace cost?

A public 128-bit salt does not force an attacker to try \(2^{128}\) salts, because they already **know the salt** in the verifier. They only test **passwords**:

\[
\operatorname{PasswordKDF}(P_{\mathrm{guess}}, S_{\mathrm{known}},\theta)
 \stackrel{?}{=} V_{\mathrm{stored}}.
\]

Actual per-guess cost depends on the **KDF and parameters**; candidate count depends on **password entropy**. Saying "a 128-bit salt plus a 40-bit password gives 168-bit security" is false.

### 6.2. Password reset tokens differ from human-chosen passwords

A reset token randomly generated from a CSPRNG with sufficient entropy (e.g., 128 bits or more) has a different threat model from a weak password. Depending on architecture, storing a **digest of a high-entropy random token** for comparison can be reasonable when combined with short TTL, single-use enforcement, and access controls. Never extrapolate from token digests that plain SHA-256 suffices for **user-chosen passwords**.

## 7. Verifier storage format: needing more than just a hash string

To verify reliably and upgrade algorithms, systems must persist sufficient metadata:

```text
CredentialRecord {
  userId: "user-42"
  schemeVersion: 2
  algorithm: "argon2id"
  parameters: { memory, iterations, parallelism, outputLength }
  salt: <random bytes, Base64-encoded>
  verifier: <derived bytes, Base64-encoded>
  pepperVersion: <optional, if a pepper design is used>
  createdAt: <timestamp>
}
```

Many Argon2 libraries output a **PHC-encoded string** embedding algorithm, version, parameters, salt, and verifier in a single field, illustrated as:

```text
$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>
```

This is a **structural template**, not an actual login verifier. Always use a dedicated library's parser/encoder rather than guessing encodings. With scrypt/bcrypt/PBKDF2, format and parameters must also be recorded explicitly.

**Never hard-code only the current algorithm name in source code.** When switching algorithms or raising parameters, older records may still need verification until migrated. Keeping **version + params + salt** enables selecting the right verification path without forcing immediate password resets for everyone.

### 7.1. Metadata integrity considerations

Cost and algorithm fields read from a database could be altered if an attacker gains write access. Verifiers must **enforce valid value bounds**: reject huge costs that exhaust resources, and never silently downgrade to weak algorithms just because stored input asks for it.

Ensure credential tables are modified only through authorized flows, and audit password changes, hash config updates, and resets. Salt is non-secret, yet **must not be arbitrarily modifiable by untrusted sources**.

## 8. Registration, login, and password verifier upgrade flows

### 8.1. Registration or password change

A basic flow:

1. Receive password over a protected channel; enforce password policy and breached-password checks as needed.
2. Generate a **fresh salt via CSPRNG**, independent of user ID, email, and other accounts' salts.
3. Run password hashing with **server-selected algorithm and parameters**, never allowing clients to lower cost.
4. Persist algorithm/version/params/salt/verifier consistently; never store plaintext passwords.
5. Clear plaintext password copies where possible; never log passwords, verifiers, traces, or exceptions containing them.

In systems using pepper, verifier creation must incorporate pepper per a vetted design and record the **pepper version** to support rotation. Pepper does not replace per-record salts.

### 8.2. Login

1. Locate the credential record for the user identity.
2. Load **algorithm, params, salt, and verifier** from a controlled store.
3. Validate metadata bounds so stored config cannot force unbounded server computation.
4. Run the KDF on the **newly submitted password** using the stored salt and parameters.
5. Compare verifiers appropriately, return login result through a safe API, and pair with rate limiting/MFA as required.
6. If the password matches but the scheme or cost is outdated, **generate a fresh salt and rehash with the current scheme**, updating the record consistently.

**Never generate a fresh salt at login before verifying**, as doing so will not match the stored verifier. Fresh salts are created only when producing **a new verifier**.

### 8.3. Example of rehashing after successful login

```mermaid
flowchart TD
    LOGIN["User logs in"] --> FETCH["Fetch old verifier: alg, params, salt, hash"]
    FETCH --> VERIFY["Run legacy KDF with submitted password"]
    VERIFY --> MATCH{"Password matches?"}
    MATCH -->|"No"| FAIL["Reject, enforce anti-guessing"]
    MATCH -->|"Yes"| COST{"Algorithm/cost needs upgrade?"}
    COST -->|"No"| SUCCESS["Complete authentication"]
    COST -->|"Yes"| NEWHASH["Generate fresh salt; hash with current scheme"]
    NEWHASH --> SAVE["Conditional/transactional update"]
    SAVE --> SUCCESS
```

If concurrent logins are possible, update verifiers using **compare-and-swap** or controlled transactions so an upgrade cannot overwrite a concurrent password change. A failed rehash due to a version conflict must never overwrite newer credentials.

## 9. Java 17: demonstrating random salts and PBKDF2-HMAC-SHA-256

**Argon2id** is often preferred for new services, yet Java 17 JCA does not include Argon2id as a standard built-in algorithm via `SecretKeyFactory`. The Java example below uses widely supported **PBKDF2WithHmacSHA256** to directly demonstrate **salt generation, parameter persistence, verification, and verifier comparison**.

In the code, the PBKDF2 iteration count is an **illustrative parameter**. Production projects must set algorithms and costs per current policy, benchmark on target hardware, and consider a well-maintained Argon2id library.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordSaltDemo {
    private static final String ALGORITHM = "PBKDF2WithHmacSHA256";
    private static final String FORMAT = "pbkdf2-sha256";
    private static final String VERSION = "v1";
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SALT_BYTES = 16;
    private static final int DERIVED_BITS = 256;
    private static final int ITERATIONS = 310_000; // Illustrative only.
    private static final int MIN_ACCEPTED_ITERATIONS = 100_000;
    private static final int MAX_ACCEPTED_ITERATIONS = 2_000_000;

    private static byte[] derive(
            char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, DERIVED_BITS
        );
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance(ALGORITHM);
            return factory.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    public static String createVerifier(char[] password)
            throws GeneralSecurityException {
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt); // Fresh salt per verifier creation.

        byte[] hash = derive(password, salt, ITERATIONS);
        Base64.Encoder encoder = Base64.getUrlEncoder().withoutPadding();

        // Format holds algorithm, version, cost, salt, and hash.
        String encoded = String.join("$",
                FORMAT,
                VERSION,
                Integer.toString(ITERATIONS),
                encoder.encodeToString(salt),
                encoder.encodeToString(hash));
        Arrays.fill(hash, (byte) 0);
        return encoded;
    }

    public static boolean verify(char[] candidate, String stored)
            throws GeneralSecurityException {
        String[] parts = stored.split("\\$", -1);
        if (parts.length != 5
                || !FORMAT.equals(parts[0])
                || !VERSION.equals(parts[1])) {
            return false;
        }

        final int iterations;
        final byte[] salt;
        final byte[] expected;
        try {
            iterations = Integer.parseInt(parts[2]);
            if (iterations < MIN_ACCEPTED_ITERATIONS
                    || iterations > MAX_ACCEPTED_ITERATIONS) {
                return false;
            }
            Base64.Decoder decoder = Base64.getUrlDecoder();
            salt = decoder.decode(parts[3]);
            expected = decoder.decode(parts[4]);
        } catch (IllegalArgumentException invalidFormat) {
            return false;
        }

        if (salt.length != SALT_BYTES
                || expected.length != DERIVED_BITS / 8) {
            return false;
        }

        byte[] actual = derive(candidate, salt, iterations);
        try {
            return MessageDigest.isEqual(expected, actual);
        } finally {
            Arrays.fill(actual, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        // String literal for demo only; never hard-code real
        // user passwords in source code.
        char[] password = "Demo-Password-2026!".toCharArray();
        char[] wrong = "wrong-password".toCharArray();
        try {
            String record1 = createVerifier(password);
            String record2 = createVerifier(password);

            System.out.println("Right password: " + verify(password, record1));
            System.out.println("Wrong password: " + verify(wrong, record1));
            System.out.println("Two records differ: "
                    + !record1.equals(record2));

            // Never print records, salts, passwords, or hashes
            // to production logs.
        } finally {
            Arrays.fill(password, '\0');
            Arrays.fill(wrong, '\0');
        }
    }
}
```

Expected behavior: the two records have different salts so their full verifiers differ; the correct password is accepted and the wrong password is rejected. **Two random salt generations still carry an extremely tiny collision chance**, so this example is not a mathematical proof of absolute uniqueness.

### 9.1. What the code demonstrates

- Uses `SecureRandom` for fresh salts and reuses the stored salt during verification.
- Persists **algorithm, format version, iteration count, salt, and verifier** so verification works across restarts.
- Bounds the iteration count when reading records to prevent executing arbitrarily huge work; uses `MessageDigest.isEqual` to compare verifier arrays.
- Avoids printing secrets in normal execution; makes best-effort wipes of temporary buffers directly owned by the application.

### 9.2. Limitations to address before production

1. **PBKDF2 is not memory-hard.** If your system can use Argon2id, evaluate that option against current libraries and policies.
2. `310_000` is illustrative only. **Never treat it as an immutable recommendation**; tune parameters via benchmarking for your algorithm/infrastructure while capping total concurrent hashes.
3. `PBEKeySpec` and `SecretKeyFactory` may copy passwords/material in Java/provider memory. `Arrays.fill` and `clearPassword` only clear their respective buffers; **they cannot guarantee full JVM zeroization**.
4. The snippet lacks DB transactions, safe logging, rate limiting, MFA, account recovery, resets, password-change authorization, breached-password checks, and pepper.
5. Unicode passwords require a **consistent encoding/normalization convention** across system versions and providers. Never silently trim, change case, or alter normalization on existing passwords without a compatible migration plan.
6. The custom format here is educational. In production, use a **dedicated password hashing library's encoder/parser** and support verification for both current and approved legacy formats.
7. Only demonstrates **verifying one candidate**. Real login flows must return safe errors, avoid user enumeration, enforce rate/volume controls, and never create a session before all auth steps finish.

## 10. How salt and pepper relate to secrets management and KMS/HSM

**Salt is not a secret cryptographic key.** Thus KMS/HSM does not need to store salts to hide them from reads. Calling KMS on every login merely to fetch a public salt adds latency while solving the wrong problem.

**Pepper**, by contrast, is a shared secret within its design scope and requires explicit management. A design might:

- Store pepper in a **secrets manager** and distribute it to the authentication service via workload identity with restricted read access.
- Hold pepper as an **HMAC key in a KMS/HSM supporting GenerateMac/VerifyMac** so raw key bytes never leave the boundary, if the verification protocol is designed accordingly.
- Attach a **pepper version**, maintain recovery procedures, track rotation, and allow only authorized authentication identities to use pepper.

When using KMS/HSM for pepper, remember **permission to use a key is not the same as permission to read it**. A compromised workload authorized to call `GenerateMac` broadly can still abuse the operation even though the key is non-exportable. IAM, rate limits, auditing, and application hardening remain necessary.

### 10.1. Never use a password verifier as a data encryption key

A password verifier must only be used to **check passwords** within the authentication scheme. Never take a stored password hash and use it directly as an **AES DEK**, **HMAC key**, or **KEK** for other data: this couples domains and widens incident blast radius.

If you truly need encryption under a key derived from a user's password (e.g., protecting a vault only the user can open), that is a separate **password-based encryption** design: requiring an appropriate KDF, salt, AEAD with nonce/tag, metadata binding, and a recovery policy. Never conflate it with storing login password verifiers.

### 10.2. Envelope encryption differs from password hashing

In **envelope encryption**, a **DEK** encrypts data, a **KEK** protects the DEK, and KMS/HSM may manage the KEK. Encrypted data stores ciphertext, nonce, tag, wrapped DEK, and key metadata for future decryption.

In **password hashing**, the verifier output is designed to **verify a submitted password**. There is no "decrypt password hash" operation to retrieve the password. When a user forgets their password, the right flow is a **credential reset** after appropriate identity verification.

```mermaid
flowchart LR
    PASS["User-entered password"] --> KDF["Password KDF + unique salt"]
    SALT["Public salt"] --> KDF
    KDF --> VER["Verifier in credential DB"]
    DATA["Confidential data"] --> ENC["AEAD Encrypt with DEK"]
    DEK["Secret DEK"] --> ENC
    KEK["KEK in KMS/HSM"] --> WRAP["Wrap DEK"]
    DEK --> WRAP
    WRAP --> STORE["Wrapped DEK + ciphertext + nonce/tag"]
    ENC --> STORE
```

## 11. Lifecycle of salt, verifier, and pepper

| Stage | Salt and verifier | Pepper (if present) |
|---|---|---|
| **Creation** | Generate CSPRNG salt per credential, compute verifier via policy KDF | Generate or import secret securely; assign scope and owner |
| **Provisioning** | Do not grant salt permissions like a key; auth app reads records via DB permissions | Only auth workloads may read or invoke operations via KMS/HSM |
| **Storage** | Store algorithm, params, salt, and verifier; protect DB integrity/permissions | Separate from credential DB; never log or put in public source/config |
| **Usage** | Fetch stored salt, re-derive verifier from entered password, compare safely | Incorporate into verification step per approved design and version |
| **Upgrade / rotation** | Generate **fresh salt on rehash**, upgrade algorithm/cost after valid auth or reset | Transition pepper version, handle legacy records needing old pepper |
| **Revocation** | Disable credential or force password reset; salt has no separate revocation privilege | Revoke pepper usage/sessions and rotate pepper on suspected compromise |
| **Destruction** | Delete credential records per retention and backup policy | Destroy old pepper only after verification/migration needs end |

### 11.1. When must salt be changed?

**Whenever creating a new verifier**: registration, password change, password reset, or rehashing to upgrade algorithm/parameters. You do not need periodic salt rotation **simply because salt is public**. If a database leaks, investigate potential password guessing, evaluate KDF strength and risk, and handle affected credentials; swapping salts without recomputing verifiers accomplishes nothing.

### 11.2. What if salt is lost?

The application cannot accurately reproduce the verifier if a record's salt is lost, unless valid backups or recovery exist. Never apply a fresh salt and expect the old hash to match. If verification data cannot be recovered, the account may require a **password reset** via identity verification.

### 11.3. What does pepper rotation require?

One pepper may span many credentials; rotating it is **not as simple as generating a new salt** when the system lacks plaintext passwords. Consider:

1. Keeping approved pepper versions active during a transition window **per risk policy**.
2. Upon successful user login with old credentials, **rehashing with a fresh salt and the new pepper version** in a controlled transaction.
3. Having a reset requirement or approved plan for accounts that never log back in.
4. If an old pepper is compromised, **never keep accepting it indefinitely** merely to avoid disruption. Assess DB/verifier exposure and enforce resets as needed.

Some designs applying pepper **after** the password KDF can migrate some data if protected intermediate KDF outputs remain, yet this demands careful threat modeling and migration review. Never claim every pepper rotation works without user passwords.

## 12. Migrating from unsalted legacy hashes

Suppose a legacy database stored `SHA-256(password)` or a weak-cost password hash. You lack plaintext passwords to convert all records to Argon2id immediately.

A common migration flow:

1. **Tag the legacy scheme/version** to verify accurately on login; set a sunset window for keeping the legacy mechanism.
2. **Verify via the legacy scheme** inside a rate-limited flow with proper error handling.
3. On successful login, take the **newly submitted password**, generate a fresh salt, and compute a verifier using the current scheme.
4. **Conditionally update** the record to avoid overwriting concurrent password changes.
5. For users who do not log in within the window, execute a **password reset** or disable legacy credentials per policy.

**Do not treat the legacy hash as a "new password" and wrap it in Argon2id while claiming Argon2id-level security for the original password.** If an attacker already holds the legacy hash, that value itself becomes a usable input secret or leaves weak-password cracking unresolved; analyze the exact protocol carefully. The preferred path is rehashing the real password upon valid login or forcing a reset.

### 12.1. Example record state before and after

```text
Before migration:
  algorithm = "sha256-legacy"
  salt = absent
  verifier = legacyDigest

After successful verification with submitted password:
  algorithm = "argon2id"
  parameters = currentPolicy
  salt = CSPRNG.random(16 bytes)
  verifier = Argon2id(password, salt, currentPolicy)
  migratedAt = timestamp
```

Upgrading the record does not suddenly make a weak password strong. If a user still has a common password, well-resourced attackers may still guess it. During incident response, combine breached-password checks with risk-based password change requirements.

## 13. Multi-node, multi-database, and backup systems

Salt is **bound to the credential**, so applications running across multiple instances must read the **exact same stored salt** when verifying a user. It must never be regenerated per request or per node.

### 13.1. User registration across nodes

Each instance can call a CSPRNG to generate unique salts for **new credentials**. No "cluster-wide salt allocator" is needed given a sound RNG and adequate salt length. However:

- Ensure every application version uses **compatible algorithms/formats** and verification policies, or has a clear transition plan.
- Separate **new credential creation** from **reading and verifying existing credentials**.
- Avoid unnecessary caching of plaintext passwords or verifiers; limit access and lifetime of sensitive data.
- When two concurrent requests change an account's password, use transactions/versioning to avoid unintended overwrites.

### 13.2. Backups and restores

Backups must preserve **salt + verifier + algorithm/version + params** so authentication records remain verifiable. Unlike AES-GCM nonces, salts do not have to be unique **per login attempt**; reusing the stored salt **to verify the same verifier** is required behavior.

When restoring a database, note:

- Verifier backups still enable **offline guessing** if stolen, even with fully random salts.
- Restoring an older credential record can **reinstate an old password that was previously changed or reset** unless auth state and versions are coordinated.
- If pepper lives separately in KMS/HSM, backed-up verifiers may depend on **older pepper versions**; maintain appropriate key retention/recovery policies.
- Audit restores, manage retention, and protect backups from unauthorized reads/writes.

### 13.3. Migrating platforms or libraries

Password hashing libraries can differ in Unicode/encoding handling, salt formatting, output length, or algorithm version. When migrating from another language/framework to Java:

1. Explicitly define the **byte representation** of passwords and salts under the existing format.
2. Select a library supporting the **exact stored scheme and version**.
3. Verify against **non-sensitive test vectors** covering Unicode, lengths, special characters, and legacy versions.
4. Never silently normalize or trim passwords, which can lock out valid users or alter password semantics.
5. After successful verification, rehash into the new scheme when policy requires.

## 14. Incident scenario: password verifier database exposed

Suppose a backup containing accounts and Argon2id verifiers was accessed without authorization. Each user has a 16-byte random salt and stored parameters.

**What salt still helps with:** attackers cannot apply one precomputed hash table built for a single constant salt against thousands of accounts; identical passwords across two users do not immediately appear as identical digests.

**What salt does NOT prevent:** attackers can take each salt and verifier and run Argon2id offline to test common passwords. Risk depends on KDF cost, password strength, account count, attacker resources, and uncompromised additional layers such as pepper.

### 14.1. Response steps

1. **Contain and preserve evidence:** isolate backup/DB access paths, revoke compromised credentials, determine exposure timeframe and scope; preserve logs per policy.
2. **Assess exposed data:** identify compromised records, algorithms/costs, how salts were generated, whether weak legacy hashes exist, and whether pepper appeared in the dump.
3. **Evaluate auth risk:** triage high-risk accounts, weak/legacy passwords, MFA coverage, and active sessions. Never claim "it's salted so there's no risk."
4. **Act on credentials:** force resets or revoke sessions/tokens as incident severity dictates; tighten login defenses and address cross-service password reuse per policy.
5. **Upgrade schemes:** transition weak hashes to appropriate algorithms/costs via valid login or reset; generate a fresh salt for every new verifier.
6. **Review root cause:** DB/backup read permissions, secrets management, auditing, data in logs, retention policies, and write permissions on credential records.

If **only salts were exposed** while verifiers and passwords remained secure, forcing global password resets is not strictly required merely because salts are no longer private. Once **verifiers are exposed**, follow credential-breach response procedures.

### 14.2. What if pepper is also exposed?

When an attacker holds both the database and pepper, the extra barrier provided by pepper is lost. If pepper lived only inside an non-exportable HSM yet an attacker compromised a workload authorized to compute/verify MACs, you must still evaluate **operation abuse**, not merely reading raw pepper bytes.

Rotating pepper requires simultaneously managing authorized identities, legacy version lifecycles, and verifier updates. Simply generating a new pepper in the store **without updating verification logic** can lock users out of logging in.

## 15. Common anti-patterns

| Anti-pattern | Problem | Proper practice |
|---|---|---|
| Using unsalted `SHA-256(password)` | Same password gives same digest; easy offline attacks across accounts | Dedicated password hashing + unique salt |
| Using `SHA-256(salt || password)` and calling it sufficient | Salt helps, yet SHA-256 remains far too fast for passwords | Argon2id/scrypt/bcrypt/PBKDF2 with adequate cost |
| A **system-wide fixed salt** | Fails to separate verifiers across users | Fresh random salt per credential |
| Salting with username/email or timestamp | Collision-prone/structured, poor distribution | Unique salt from CSPRNG |
| Storing only the hash, dropping salt/algorithm/cost | Impossible to verify accurately or migrate | Persist metadata alongside verifier in a standard format |
| Generating a fresh salt before each login check | Computed verifier differs from stored record | Use stored salt during verify; generate fresh salt only on rehash |
| Hiding salt inside an HSM like a secret key | Adds complexity without changing salt's nature | Store salt next to verifier; protect pepper if used |
| Using a 128-bit salt to claim a weak password is "128-bit strong" | Public salt does not add password entropy | Enforce strong passwords, costly KDFs, and MFA |
| Changing salt directly in DB while keeping old verifier | Legitimate users cannot log in | Rehash from submitted password or reset |
| Creating pepper and storing it in the verifier table | If DB leaks, attacker gets pepper too | Store pepper outside DB under least privilege |
| Accepting arbitrary unbounded cost from inputs/DB | Enables DoS or downgrades | Validate algorithm/params against bounded policy |
| Migrating by hashing legacy hashes as new passwords | Adds no entropy and may retain legacy hash weaknesses | Rehash from real password after login or reset |
| Logging passwords, peppers, reset tokens, or full verifiers | Turns logs into credential leaks | Log outcomes/non-sensitive metadata, restrict log access |
| Relying solely on password hashes, skipping online controls | Login endpoint remains exposed to guessing | Rate limiting, bot/credential-stuffing defenses, MFA where fit |

## 16. Password salt implementation checklist

1. **Algorithm:** using dedicated password hashing; does Argon2id fit libraries, policies, and infrastructure? If PBKDF2, is cost benchmarked and current?
2. **Salt source:** does every new credential get a CSPRNG salt of standard length (typically 16 bytes or more)?
3. **Uniqueness:** avoiding shared/fixed salts, even when two accounts pick the same password?
4. **Storage format:** persisting algorithm, version, params, salt, verifier (and pepper version if used)?
5. **Verify:** retrieving the **stored salt** to verify rather than generating a new one, validating format/cost, and safely comparing verifiers?
6. **Password handling:** avoiding plaintext logs, bounding memory lifetime, protecting requests, and not trimming/normalizing outside specification?
7. **Migration:** rehashing after successful login, rotating salt on every rehash, using transactions/CAS, and handling legacy records?
8. **Pepper:** if used, kept outside DB with permissions/backups/rotation/audit and loss/compromise plans?
9. **KMS/HSM:** properly protecting **secret keys** rather than needlessly routing public salts through KMS?
10. **DB/backup protection:** least privilege, encryption at rest, read/write auditing, retention, and consistent restore testing?
11. **Login:** online guessing controls, MFA, and risk-based reset/session revocation in place?
12. **Incidents:** plan ready for verifier dump leaks, weak legacy schemes, low costs, or pepper compromise?

## 17. Self-check questions

**1. Must salt be kept secret like a private key, pepper, or HMAC key?**  
No. Salt is usually public and stored with the verifier. It must be generated/persisted accurately with integrity protection, yet **carries no cryptographic privilege** like a secret key.

**2. Can two accounts with the same password and different salts produce the same verifier?**  
Normally no, if the KDF works properly; a theoretical collision exists at negligible probability with proper parameters. Different salts yield different outputs without altering the password itself.

**3. Does a 128-bit salt give a 4-digit PIN 128-bit strength?**  
No. An attacker knows the salt and only needs to try at most 10,000 PINs through that record's KDF. KDF cost and access rate limits raise difficulty, yet salt adds zero entropy to the PIN.

**4. Why is Argon2id usually preferred over `SHA-256(password + salt)`?**  
Argon2id is password hashing with tunable compute and memory costs to make offline guessing expensive. SHA-256 is fast, so salt alone cannot protect low-entropy passwords.

**5. At login, should you generate a fresh salt for extra security?**  
No. You must use the current verifier's stored salt. Once the password verifies successfully, generate a fresh salt when creating a **new verifier** during rehashing or algorithm upgrades.

**6. If an attacker steals the salt and verifier table, does salt still help?**  
Yes—salt still defeats shared precomputed hash tables and keeps verifiers independent. However, attackers can still guess passwords **offline record by record**.

**7. Should you share one salt across all users while hiding it in a vault?**  
No. That turns salt into a shared secret rather than per-record salting. If you need an extra secret, design **pepper** properly while still generating unique random salts per credential.

**8. When rotating pepper, can you simply update the pepper in KMS and leave verifiers untouched?**  
Not by default. Verifier calculation depends on the pepper per design; rotating pepper must be paired with an appropriate migration or reset flow alongside legacy version handling.

**9. Can you "decrypt" a password hash to recover a user's password?**  
No. Password hashing is a one-way verifier mechanism. When users lose passwords, execute a **reset** after identity verification rather than trying to decrypt hashes.

**10. Is password hashing salt the same as an AES-GCM nonce?**  
No. Salt separates credential verifiers. An AES-GCM nonce is a per-encryption parameter that **must not repeat under the same key** per cipher rules; the two serve distinct purposes and lifecycles.

## 18. Takeaways

**A password salt is a typically public value, freshly generated and distinct per credential**, combined with a password inside an appropriate **password hashing function**. Salt defeats precomputed hash tables and hides identical passwords when merely comparing verifiers; **salt does not increase password entropy, does not replace KDF cost, does not stop online guessing, and is not a secret key**.

A secure design must **generate salts via CSPRNG, store salt with algorithm/version/parameters and verifier, verify using the stored salt, generate a fresh salt on rehash, and protect both the database and login endpoint**. If using **pepper**, manage it as a secret with access control, auditing, rotation, and recovery plans via a suitable secrets manager or KMS/HSM. Accurately distinguishing salt, pepper, HMAC keys, KEKs/DEKs, and nonces connects password hashing to the key management lifecycle without conflating distinct cryptographic roles.
