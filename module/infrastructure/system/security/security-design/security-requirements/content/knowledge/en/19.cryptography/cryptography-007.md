# Password Salt

## 1. What Does Salt Protect in Password Storage?

When a system needs to verify passwords, it should generally not store readable passwords. The system stores a **password verifier** produced by an appropriate password hashing mechanism, then recomputes the result when a user logs in.

If only a deterministic function is applied to passwords, two accounts sharing the same password will produce the same result. An attacker obtaining the database can compute one candidate and match it against multiple accounts, or leverage precomputed tables for the same mechanism.

A **password salt** is a value supplied to the password hashing mechanism to differentiate each verifier. Salts are typically generated randomly per verifier creation, stored alongside metadata, and reused when verifying that exact verifier.

Conceptual model:

```text
verifier = PasswordKDF(password, salt, costParameters)
```

This illustrates the inputs of a standard mechanism, not instructions to concatenate strings yourself and call an arbitrary hash. Salt does not turn a single-round SHA-256 into a password storage mechanism with appropriate cost.

Design requirements must specify both salt and the password hashing scheme. [NIST SP 800-63B in the 800-63-4 suite](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver) requires storing passwords in a form resistant to offline attacks, using salts and appropriate password hashing mechanisms; salts, verifiers, and mechanism details must be managed for verification and transition.

This lesson aims to turn "passwords must be salted" into concrete requirements for generation source, length, lifecycle, storage, and acceptance.

## 2. How Does Salt Change Attack Costs?

### 2.1. Without Salt

Suppose two accounts use the same password P and the same profile:

```text
Account A: H(P)
Account B: H(P)
```

Identical outputs expose relationships across records. For a candidate Q, an attacker needs to compute `H(Q)` only once and compare it against the entire set of hashes under the same mechanism.

The problem is not merely "reversing a hash." Attackers typically **guess passwords**, run the corresponding function, and compare results. Salt is not something that blocks a nonexistent decryption operation; it reduces the ability to reuse computational work across multiple verifiers.

### 2.2. Per-Verifier Salt

```text
Account A: PasswordKDF(P, salt_A, profile)
Account B: PasswordKDF(P, salt_B, profile)
```

When `salt_A` differs from `salt_B`, outputs normally differ even if passwords match. An attacker must compute candidates with the specific salt instead of reusing a single computed value across all accounts.

It cannot be mathematically guaranteed that finite outputs will never collide. What must be achieved is a standard construction with a sufficiently large salt space and proper generation source, rather than a design yielding identical verifiers simply because users pick identical passwords.

Salt also makes preparing precomputed tables across all possible salts harder when the salt space is large enough. It does not turn common passwords into strong passwords: an attacker can still test easily guessed candidates against individual records.

### 2.3. A Fixed Salt Does Not Meet the Objective

Practice to avoid:

```text
salt = "my-application-salt"
verifier = SHA256(salt || password)
```

Both the shared salt and the fast hash function are problematic. A constant can prevent generic precomputed tables for other mechanisms from applying directly, yet once the constant is known, an attacker still reuses work across the system's accounts.

Do not call a constant hidden in source code a per-password salt. If the system needs an additional secret, that is a separate pepper or keyed-operation design requiring its own policy.

## 3. Distinguishing Salt, Pepper, Work Factor, and Keys

| Component | Role | Must be kept secret? | Typical lifecycle |
| --- | --- | --- | --- |
| Salt | Separates verifier computation across records | Does not need to be a secret | Generated per verifier creation per profile |
| Work factor | Increases cost per password guess | No | Bound to profile; raised with capacity and risk |
| Pepper or keyed-operation secret | Adds a secret outside the verifier store | Yes | Managed as a secret, versioned, with change plan |
| Verifier | Value used to verify passwords | Access permissions must be protected | Bound to credential and profile |
| Encryption key | Protects data per encryption mechanism | Yes | Per key policy and purpose |

Salt can be stored alongside the verifier without defeating its purpose. Designs must assume an attacker acquires both when evaluating offline attacks.

"Salt is not secret" does not mean the entire credential table should be public. Verifiers remain sensitive data; normal APIs do not need to return salts or verifiers to users. Exposed metadata can also assist system profiling or account enumeration if endpoints are poorly designed.

Pepper does not replace salt. If choosing to use pepper, store the secret separately from the verifier store, control usage permissions, track versions, and plan for secret loss or compromise. Do not merely place a shared string into the same table and treat it as a separate protection layer.

The roles of salting, peppering, and work factors are explained in the [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#methods-for-enhancing-password-storage).

## 4. Specifying Salt Generation Source and Length

### 4.1. Use a Cryptographic Random Source

Requirements should explicitly state that salts are generated server-side by the password hashing library or an accepted platform CSPRNG. Do not directly accept arbitrary client-chosen salts for new system verifiers unless under a separately vetted protocol.

Do not derive salts from:

- A constant in configuration.
- Username, email, or employee ID.
- A bare timestamp.
- A counter reset on startup.
- A general-purpose non-cryptographic random generator.
- A byte array generated once and reused across all accounts.

Usernames may be unique within one database yet are often predictable, can repeat across systems, and have independent change lifecycles. If used to derive salt, renaming a user can also affect verification. Independent random salts avoid that unnecessary coupling.

### 4.2. Length Measured in Random Bytes Before Encoding

An illustrative profile may require **16 bytes of random salt**, equivalent to 128 bits. This is a choice of the lesson's profile, not a claim that all standards mandate that exact length. [RFC 9106, Argon2 Inputs and Outputs](https://www.rfc-editor.org/rfc/rfc9106.html#section-3.1) recommends 16 bytes for salts used with Argon2 password hashing.

If 16 bytes are represented in hex, the string has 32 characters. If standard padded Base64 is used, the string has 24 characters. Those representation lengths do not increase the initial random bit count.

For example, a salt of only 4 bytes converted into a longer Base64 string still has a generation space corresponding to only 4 bytes. Do not accept entropy based on encoded string column length.

### 4.3. Uniqueness Must Be Designed for Scale

With b random bits and N independent salts, collision probability can be approximated via the birthday bound when N is small relative to the value space:

```text
p_collision approx N * (N - 1) / 2^(b + 1)
```

This is why a large space and proper generation source are chosen, not a promise that randomness will never collide. A test detecting duplicate salts is useful for catching array-reuse or seed bugs, yet does not fully prove entropy quality.

Anomaly detection or data constraints appropriate to scale may exist, yet do not replace random sources with a custom-invented mechanism just to look "unique" on paper. If extra guarantees are needed, reliability, data imports, and collision handling must all be evaluated.

## 5. Lifecycle: When to Create a New Salt, When to Use the Old Salt?

### 5.1. Creating a New Verifier

Events typically creating a new verifier:

- Password credential registration.
- Password change.
- Password reset via an authorized recovery flow.
- Rehash after successful verification to upgrade algorithm or work factor.

In the illustrative profile, every verifier creation must generate a new salt. If a user is permitted to choose the same password again, the new verifier still uses a new salt; whether password reuse is permitted is a separate business policy decision.

Do not reuse a global salt for the same user across every password change merely because the account stays the same. Salt binds to the verifier record, not the immutable identity of a person.

### 5.2. Verifying an Existing Verifier

At login, the system must read the stored salt and compute using **that exact salt**, along with the verifier's algorithm and parameters:

```text
candidate = PasswordKDF(inputPassword, storedSalt, storedProfile)
compare(candidate, storedVerifier)
```

Do not generate a new salt before the comparison and expect a match. A high-level library may extract the salt from an encoded verifier and perform this step internally; the application need not split it out manually.

After verification succeeds, if the profile needs upgrading, the system can create a new verifier with a fresh salt and persist it under appropriate concurrency conditions. That is a separate step, not changing the salt of the initial verification.

### 5.3. Never Change Salt While Keeping the Verifier Unchanged

If a salt value in the database is changed without recomputing the verifier from the password per profile, subsequent logins will no longer verify properly. Salt has no independent "rotation" mechanism akin to changing a metadata label.

For passwords whose plaintext is unknown, one cannot simply generate a different salt and compute an equivalent new verifier. Verification is needed when the user provides the password, a reset is required, or a clearly designed migration plan for legacy data is used.

Wrapping an additional function around an old verifier can be a separate migration design in certain contexts, yet does not mean replacing that record with a new password hash computed directly from the password under the target profile.

## 6. Storing Verifiers and Metadata for Accurate Verification

### 6.1. Store a Consistent Data Unit

A conceptual record:

```json
{
  "credentialVersion": 7,
  "profileId": "password-profile-v2",
  "saltBase64": "<encoded-16-byte-salt>",
  "verifierBase64": "<password-kdf-output>",
  "createdAt": "<creation-timestamp>"
}
```

Values in angle brackets are placeholders, not real credential data. `profileId` must map to a server-approved parameter set. Parameters may be stored explicitly in a self-describing format, yet must be checked against policy before use.

Many libraries use an encoded verifier containing algorithm, version, cost, salt, and output. When that format is already managed by the library, adding a separate salt column and maintaining two potentially diverging copies is not necessarily needed.

What matters is storing intact per the library's contract. Do not truncate strings due to short columns, alter casing, strip special characters, or decode and re-encode with an incompatible variant.

### 6.2. Atomic Writes with Metadata

Salt, verifier, and profile must belong to the same credential update. Never let a transaction write a new salt while leaving the verifier at its old value.

When concurrent operations exist, use versioning or appropriate concurrency controls. For example, a login performing a rehash must not overwrite a newly reset password. Rehash updates can require the credential version to still equal the verified value.

If the version has changed, the system's authentication and concurrency policy must be followed. Using compare-and-swap on the record alone does not solve all login-session decisions during concurrent password resets.

### 6.3. Bound Metadata Before Calling KDF

An encoded verifier can contain cost or memory size. If the record is tampered with or comes from an untrusted import source, extreme values can cause DoS when the application attempts verification.

Requirements should bound encoded record size, algorithms, salt length, output length, and permitted parameters. Do not pass an arbitrary client-supplied profile straight into a verifier creation or verification API.

For missing, truncated, or unparseable salts or verifiers, use a controlled error path. Never fall back to unsalted hashes or a legacy algorithm merely because metadata is no longer valid.

## 7. Salt Does Not Replace Work Factors or Appropriate Algorithms

The two objectives complement each other:

```text
Unique salt: limits reusing computational work across multiple verifiers.
Password KDF with proper cost: increases cost per candidate attempt.
```

Adding salt to SHA-256 still permits each guess to run very fast. A password storage design needs a profile like Argon2id or a password-based KDF matching applicable policies, environments, and requirements.

Work factors must be evaluated against authentication capacity and concurrent load. Raising costs without bounds can exhaust the verifier's own resources. Rate limits, concurrent verification counts, input sizes, and overload handling are necessary.

If using an implementation inside a validated module is required, verify module scope and actual configuration. Using an algorithm name in JCA does not by itself prove that validation requirement is met.

Do not assume users have strong passwords just because data is salted. Password policies, breached-credential detection, MFA where applicable, and transport protection still require risk-based design.

## 8. Java Example: Generating Salt with `SecureRandom`

Minimal snippet showing salt generation:

```java
import java.security.SecureRandom;

public final class PasswordSaltSource {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SALT_BYTES = 16;

    private PasswordSaltSource() {
    }

    public static byte[] newSalt() {
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);
        return salt;
    }
}
```

Each call creates a new array and fills bytes from the cryptographic RNG. Do not seed with timestamps, usernames, or a constant to make outputs repeatable. The environment and provider must still satisfy system entropy policies. Platform contracts are described in [Java SE 21 SecureRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/SecureRandom.html).

In production, prefer maintained password hashing APIs that manage salts internally when possible. The application then calls encode to create new verifiers and verify/matches to verify; do not prepend an extra custom salt outside a library format that already includes salt unless the profile requires it.

Tests need the ability to check random sources or use appropriately scoped test doubles, yet fixed test seeds must never reach production. Generating repeatable outputs for easy snapshot testing is not a requirement for real salt data.

## 9. JCA Example: Distinguishing Creation from Verification

The snippet below illustrates a PBKDF2-HMAC-SHA-256 profile via JCA, with a 16-byte salt, 32-byte output, and 600,000 iterations. This is an example profile to demonstrate the salt lifecycle; it does not replace selecting algorithms by policy or benchmarking on real infrastructure. Iteration counts are not immutable values suitable for all times.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class ExamplePasswordVerifier {
    private static final String PROFILE = "pbkdf2-sha256-600k-v1";
    private static final int ITERATIONS = 600_000;
    private static final int SALT_BYTES = 16;
    private static final int HASH_BYTES = 32;
    private static final int MAX_ENCODED_FIELD_CHARS = 64;
    private static final SecureRandom RANDOM = new SecureRandom();

    private ExamplePasswordVerifier() {
    }

    public record StoredVerifier(
            String profileId, String saltBase64, String verifierBase64) {
    }

    public static StoredVerifier create(char[] password)
            throws GeneralSecurityException {
        Objects.requireNonNull(password, "password");

        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);

        byte[] derived = derive(password, salt);
        try {
            return new StoredVerifier(
                    PROFILE,
                    Base64.getEncoder().encodeToString(salt),
                    Base64.getEncoder().encodeToString(derived));
        } finally {
            Arrays.fill(derived, (byte) 0);
        }
    }

    public static boolean verify(char[] password, StoredVerifier stored)
            throws GeneralSecurityException {
        Objects.requireNonNull(password, "password");
        Objects.requireNonNull(stored, "stored");

        if (!PROFILE.equals(stored.profileId())) {
            throw new IllegalArgumentException("Unsupported verifier profile");
        }

        byte[] salt = decodeField(stored.saltBase64(), SALT_BYTES);
        byte[] expected = decodeField(stored.verifierBase64(), HASH_BYTES);
        byte[] candidate = derive(password, salt);
        try {
            return MessageDigest.isEqual(candidate, expected);
        } finally {
            Arrays.fill(candidate, (byte) 0);
            Arrays.fill(expected, (byte) 0);
        }
    }

    private static byte[] derive(char[] password, byte[] salt)
            throws GeneralSecurityException {
        PBEKeySpec specification = new PBEKeySpec(
                password, salt, ITERATIONS, HASH_BYTES * 8);
        try {
            SecretKeyFactory factory = SecretKeyFactory.getInstance(
                    "PBKDF2WithHmacSHA256");
            return factory.generateSecret(specification).getEncoded();
        } finally {
            specification.clearPassword();
        }
    }

    private static byte[] decodeField(String encoded, int expectedBytes) {
        if (encoded == null || encoded.length() > MAX_ENCODED_FIELD_CHARS) {
            throw new IllegalArgumentException("Invalid verifier encoding");
        }
        byte[] decoded = Base64.getDecoder().decode(encoded);
        if (decoded.length != expectedBytes) {
            throw new IllegalArgumentException("Invalid verifier field length");
        }
        return decoded;
    }
}
```

Points to understand accurately:

- `create()` always generates a fresh salt. `verify()` reuses the stored salt and does not call the RNG for that comparison.
- `profileId` matches a server-allowed profile exactly; records cannot arbitrarily pick huge iteration counts or another algorithm.
- Base64 is only a storage format; it adds no entropy and does not hide the verifier.
- Salt is 16 bytes; `HASH_BYTES * 8` in `PBEKeySpec` is output length in bits, not salt length.
- Provider errors or invalid records must not convert into a faster hash verification path.

Real applications also need password policies and server-side length limits before calling, concurrency control, atomic persistence, rehashing, public error handling, and provider management. The code does not implement a full authentication system and does not claim compliance with a specific FIPS requirement.

`PBEKeySpec` holds an internal copy of the password and offers `clearPassword()`; callers still must manage their own input `char[]` arrays. See [Java SE 21 PBEKeySpec](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html). Do not convert to `String` or log passwords merely for debugging convenience; simultaneously, do not claim every copy in the runtime is wiped completely by one fill call.

Using [MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)) on two length-checked outputs does not make the entire endpoint constant-time. Account lookups, record parsing, differing profiles, and error handling still need consideration if preventing account enumeration is a requirement.

## 10. Libraries Managing Salts Internally: Know the Contract Before Adding Code

Many password encoders generate salts and embed them inside the encoded verifier. With these APIs, encoding the same password twice can yield two different strings while both still verify against the same password.

Do not verify by calling encode again and comparing strings:

```text
Wrong for encoders generating a fresh salt each time:
  encode(inputPassword) == storedEncodedVerifier

Correct per library contract:
  matches(inputPassword, storedEncodedVerifier)
```

Do not prepend a custom-generated salt to a password and then call an encoder that manages its own salt merely because each encode output differs. If a profile approved a specific construction, follow it; otherwise, extra wrapping layers can cause headaches with encoding, input limits, and migration.

Know whether the library manages salts itself, where the salt lives, how cost is chosen, and how upgrades are detected. Do not assume an arbitrary `hash()` function shares the same contract as a password encoder.

## 11. Upgrading Verifiers and Migrating Legacy Data

### 11.1. Rehashing After Successful Verification

Typical flow:

```text
Read current record
    -> verify format and profile allowed for reading
    -> verify password using stored salt and parameters
    -> if successful and upgrade needed:
         generate fresh salt
         create verifier under new profile from verified password
         update atomically if credential version has not changed
```

Do not rehash the current record when a user enters a wrong password. Do not write a new salt before having a new verifier ready to update the same data unit.

If an optional rehash step fails after valid verification, the system must follow published policy: it may record for retry per design, or require another step if it is a mandatory transition. Never downgrade or corrupt the active verifier trying to force completion.

### 11.2. Unsalted Legacy Data

When legacy records exist, a tightly scoped legacy read profile and transition roadmap are needed. Do not identify legacy data via uncontrolled "try whichever hash matches." The algorithm/version field must come from a trusted migration source and locked-down rules.

After a user authenticates accurately under the allowed legacy mechanism, a new verifier can be generated using the entered password, a fresh salt, and the target profile. Accounts that do not return may require resets under retirement policy; do not keep weak read paths open indefinitely just because migration hasn't hit 100%.

One cannot simply add a random salt column to an old hash and consider conversion complete. The salt must genuinely participate in the computation generating the verifier the system checks.

### 11.3. Password History and Reuse Checks

If the system has a requirement to check previously used passwords, each historical verifier has its own salt and profile. Do not compare the current hash with a new hash to conclude passwords differ, since a new salt makes results differ even when passwords match.

Checking must pass through an appropriate verify mechanism against retained historical records. That carries cost and increases the volume of sensitive credential data; limit record counts, access permissions, and retention per policy. Salt does not make storing all historical verifiers risk-free.

## 12. Salt Generation Failures, Storage Failures, and Recovery

### 12.1. Do Not Fall Back to Fixed Salts

If the random source fails requirements or verifier creation errors out, registration/change/reset must end via a controlled error path. Do not use username, an all-zero array, or a "backup" value to let it succeed.

Verifying an existing record inherently needs no fresh salt. However, if that flow includes rehashing or auxiliary mechanisms needing RNG, separate clearly which step failed and how to handle it per policy rather than lumping all failures into "wrong password."

### 12.2. Backups Must Preserve Both Salt and Metadata

A backup holding only verifiers without salts or versions can prevent the system from verifying credentials. Restore the data unit intact along with schemas and readable profiles.

If pepper is used, recoverability also depends on the exact-version secret. Salt does not replace that secret; nor should the secret be stuffed into the same verifier backup to make recovery "easier" at the expense of protection boundaries.

Do not reset metadata or truncate encoded verifiers when restoring to a system with shorter columns. Restore cases must verify test accounts with right and wrong passwords, legacy profiles still allowed, and credential atomicity.

### 12.3. Keep Enough Logs to Diagnose Without Exposing Credentials

Profile IDs, error types, and request IDs can be logged. Do not log passwords, raw verifiers, or full login payloads. Salts are non-secret yet usually do not need to appear in every log; logging them must not drag along the entire credential record.

If duplicate salts or wrong lengths are discovered, have a procedure to identify generation source, release, and affected account scope. Do not bulk-edit salts directly in the database just to make reports stop failing.

## 13. Verifiable Security Requirements Set

| Code | Illustrative requirement | Expected acceptance evidence |
| --- | --- | --- |
| SALT-01 | Each verifier creation under current profile must use a fresh salt generated by an allowed cryptographic source | Inspect registration, change, reset, and rehash flows |
| SALT-02 | Current profile uses 16 bytes of salt prior to encoding | Decode stored data and verify byte count |
| SALT-03 | Salt must not be derived directly from identifiers, time, or constants | Cross-check generation source and active configuration |
| SALT-04 | Verification must use the exact verifier's salt, algorithm, and cost | Right/wrong password cases and records with differing salts |
| SALT-05 | Salt, verifier, and profile must be updated atomically | Mid-save errors and concurrent operations |
| SALT-06 | Invalid metadata must not cause fallback to weaker mechanisms | Missing, wrong-length, badly encoded, or unknown-profile records |
| SALT-07 | Upgrades must create a new verifier with a fresh salt from the verified password | Rehash and races with password change/reset |
| SALT-08 | Credential read permissions, logs, and backups must protect verifiers | Check API outputs, logs, exports, and restores |
| SALT-09 | Cost and record size must be bounded per server policy | Oversized metadata, out-of-catalog profiles, and concurrent load |
| SALT-10 | Salt creation failures must not convert into creating verifiers with fixed values | Simulate generator failure in test environment |

The 16-byte mark is a specific choice of the illustrative profile. When applying to another product, establish a corresponding policy basis and library contract; do not edit old verifiers' salts to 16 bytes merely to standardize a column.

A complete requirement may read:

> When registering, changing, resetting, or rehashing a password credential under profile v2, the service must generate a 16-byte random salt using an approved cryptographic mechanism. Salt and verifier must be persisted atomically alongside profile/version. When verifying, the service reuses the record's salt; format or generation-source errors must not lead to unsalted or fixed-salt mechanisms.

## 14. Acceptance Plan and Testing Limits

The cases below form a verification plan for the illustrative design, not a report already run on a real system.

| Case | Preparation | Observed outcome required |
| --- | --- | --- |
| Two credentials, same password | Create two independent verifiers | Salts differ in test cases; both verify exact password |
| Recreate on same account | Change/reset with policy-allowed password | Fresh salt and consistent new record |
| Normal verification | Existing record and right password | Matches without generating a new salt for that comparison |
| Wrong password | Same record, different password | Mismatch; record remains unchanged |
| Altered salt | Keep verifier, alter salt | Fails to verify like original record; no self-healing fallback |
| Truncated salt | Missing bytes or bad encoding | Controlled record error; no authenticated session created |
| Unknown profile | Algorithm/version outside policy | Does not pick an arbitrary KDF or cost |
| Abnormally raised cost | Record/import has parameters above limits | Blocked per policy before unbounded work |
| Unicode | Password with Vietnamese or multi-byte characters | Registration and verification consistent per encoding contract |
| No valid RNG | Creation path hits generator error | Does not create credential with fallback salt |
| Rehash | Verify valid allowed legacy profile | Fresh salt, new profile, and valid verifier |
| Reset–rehash race | Reset happens after login reads record | Rehash does not overwrite new password |
| Transaction failure | Credential write interrupted mid-way | No mismatched salt/verifier pairs remain |
| Restore | Restore backup with schema and profiles | Test credentials verify right/wrong as expected |
| Output inspection | Check responses, logs, and exports | No password/verifier exposure outside policy |

### 14.1. Do Not Use "All Salts Differ in Tests" as Sole Proof

Such a test catches fixed-salt or array-reuse bugs, yet does not thoroughly evaluate entropy, provider quality, or behavior after environment cloning/restoring. Actual generation sources and operational configurations must be checked.

Nor set a rule that differing outputs surely mean proper salts. Outputs can differ due to differing algorithms or parameters; evidence should inspect decoded salt metadata itself and the verifier creation flow.

### 14.2. Encoding and Normalization Must Be Consistent

Passwords may have multiple Unicode representations or meaningful whitespace for users. Do not arbitrarily trim, change case, or normalize one way at registration and another way at login. If the product has a normalization policy, state it clearly, apply it consistently, and test library compatibility.

Salt consists of bytes independent of the password, not a string requiring linguistic normalization. Transformations on Base64 representations or encoded verifier formats must follow the library, not a generic text processor.

### 14.3. Anti-Enumeration Is a Separate Requirement

The nonexistent-account path might skip running the KDF while existing accounts run it. If preventing inference via responses or timing is an objective, design appropriate handling paths, load limits, and unified error messages per policy.

Do not generate a fresh random salt for a real verifier on every login to solve this issue. Techniques such as dummy checks when no account exists must be designed with clear cost and budgets, avoiding turning the endpoint into an unbounded KDF trigger.

## 15. A Concise Requirements Record for Credential Design

```text
Assets: password verifiers and ability to authenticate valid accounts.
Threats: exposed credential store, computation reuse, corrupted metadata,
         fixed-salt usage, or inconsistent salt/verifier updates.

Salt policy:
  - Generated server-side by an accepted library/CSPRNG.
  - Illustrative profile uses 16 random bytes before encoding.
  - Created fresh upon verifier creation; stored salt reused on verify.
  - Do not treat salt as pepper or an encryption key.

Storage:
  - Salt, verifier, profile, and version form one consistent unit.
  - Bound format and parameters before invoking KDF.
  - Do not emit credentials through routine responses/logs.

Upgrades and errors:
  - Rehash after valid verification, fresh salt, version-conditional update.
  - No fallback to fast hashes, unsalted, or fixed-salt modes.
  - Restores must retain required verification metadata and separate secrets if present.

Verification:
  - Same password across two credentials; right/wrong password; corrupted salt.
  - Change/reset/rehash; races; persistence errors; Unicode; restores and KDF load.
```

Password salt holds value when generated and used across the verifier's exact lifecycle alongside a suitable password hashing profile. Unique salts, intact metadata, and verifying with the exact stored salt must become evidence-backed requirements rather than merely a column added to the account table.
