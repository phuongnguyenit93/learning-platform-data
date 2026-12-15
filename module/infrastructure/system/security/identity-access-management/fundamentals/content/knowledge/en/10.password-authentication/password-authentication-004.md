# Password hashing — Password Hashing in IAM Systems

## 1. Purpose and Position in the Authentication Flow

In an IAM system, a user registers a credential and later uses it to prove control of the account at sign-in. If that credential is a password, the server needs to store a **password verifier**: data sufficient to verify a re-entered password, but not the plaintext of the password.

Password hashing transforms a password into a verifier through a dedicated algorithm, a salt, and cost parameters. This design reduces damage when the account table or a backup is leaked. It still does not make weak passwords impossible to guess.

After this lesson, learners will be able to explain why plain SHA-256 is insufficient, distinguish salt from pepper, read the structure of a hash record, choose parameters in a controlled manner, and design hash upgrades when users sign in.

Within IAM scope, checking the password is only one step. After the verifier matches, the system may still need to verify MFA, check account status, and create a session. RBAC/ABAC permissions are evaluated at the resource access authorization step; a matching hash does not prove the user has administrative rights.

## 2. Primary Threat: Offline Password Guessing

Suppose a learning portal stores the following table:

```text
account_id | login_name      | password_verifier
u-104      | an@example.test | <encoded verifier>
u-205      | vy@example.test | <encoded verifier>
```

An attacker obtains this table through an exposed backup. They can try many candidate passwords on their own machine and compare the result with the verifier. This is **offline guessing**, which does not go through the sign-in endpoint. Application rate limits cannot limit the number of those attempts.

Conversely, someone sending thousands of sign-in requests to the server is performing **online guessing**. The server can apply rate limiting, risk controls, MFA, and anti-abuse policies. The two attack vectors require two coordinated sets of measures.

The calculation example below only illustrates the relationship between cost and guess count, not a performance prediction for any algorithm:

```text
Suppose each check costs 0.2 seconds on one device:
1,000,000 sequential attempts require about 200,000 seconds ≈ 55.6 hours.
```

In practice, an adversary can use multiple devices and prioritize common passwords. Time measured on the server is also not equal to time on the adversary's hardware. Therefore, hashing must be accompanied by sufficiently strong passwords, blocking compromised passwords, and incident response capability.

NIST describes storing passwords in salted form with cost parameters to raise the cost of each guess when verifier data is stolen. See [NIST SP 800-63B-4, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

## 3. How Do Hashing, Encryption, and Encoding Differ?

| Mechanism | Is There Key-Based Recovery? | Appropriate Use |
| --- | --- | --- |
| Encoding such as Base64 | No key needed; representation is immediately decoded | Representing bytes as strings for storage or transmission |
| Encryption such as AES-GCM | Yes, if the decryption key is kept | Protecting data that needs to be read back |
| General-purpose hash such as SHA-256 | No key-based decryption operation | Integrity checking or serving as a cryptographic building block |
| Password hashing such as Argon2id | Verified by recomputing with the exact input | Storing verifiers for passwords |

A hash has no "decrypt password" API, yet an adversary can still guess the input. For common passwords, they do not need to invert the hash function; they only need to test the right candidate word.

The following example is not an appropriate way to store passwords:

```text
verifier = SHA256(password)
```

The core issue is that SHA-256 is designed to compute quickly. Adding a salt to a single SHA-256 distinguishes records yet still does not create the CPU/memory cost of a dedicated password-hashing algorithm. Writing a custom loop around SHA-256 also does not replace using a standard KDF and a vetted library.

A system that only needs to verify login passwords generally does not need the ability to read passwords back. If a component must retain a credential to connect to another system, that is a separate secret-management problem with its own lifecycle and access rights.

## 4. Components of a Password Verifier

Conceptual model:

```text
verifier = PasswordKDF(password, salt, parameters)
```

`PasswordKDF` is a dedicated key derivation function. `parameters` may include iteration count, memory amount, parallelism level, and output length. The password is not stored alongside the verifier.

### 4.1. Salt: Random, Unique for Each Hash Creation

A salt is public data fed into the KDF. Use a cryptographic random source to generate a new salt during registration, password change, or rehashing. A practical choice for this lesson is 16 random bytes, equivalent to 128 bits.

The salt must be stored with the verifier because it must be reused during verification. Do not use a single system-wide salt or easily repeated values like username. With high-level libraries, an `encode` function may generate the salt automatically; with low-level APIs, the caller usually must supply the salt.

```text
Same password P:
KDF(P, salt_A, parameters) → verifier_A
KDF(P, salt_B, parameters) → verifier_B
```

Two records with different salts normally yield different outputs even if users choose the same password. An adversary cannot take a result computed for salt A to compare directly against all accounts having other salts. However, salt does not stop targeted guessing of account A's password.

### 4.2. Work Factor: Increasing Verification Cost

Increasing the work factor makes the server spend more resources per sign-in and also makes offline guessing attempts more expensive. Cost can depend on CPU, RAM, and memory bandwidth.

The operational goal is choosing a configuration expensive enough within the allowed latency and resource budget. It must be measured on the actual deployment environment, including concurrent load, rather than extrapolated from a development laptop's measurements.

### 4.3. Output Length and Versioning

A 256-bit output does not mean the user's password has 256 bits of entropy. When the input belongs to an easily guessed set of words, the adversary only needs to test that set. Increasing output length also does not compensate for using an overly fast algorithm.

Store the algorithm identifier, version, and parameters alongside the verifier so older accounts continue to verify properly after policy changes. Salt and parameters are public data, while the ability to modify records must be protected by strict write permissions and auditing.

## 5. Choosing Algorithms and Understanding Parameters Correctly

The following baselines are reference configurations from OWASP documentation at the time of writing; check the source and benchmark before deploying:

| Algorithm | Usage Context | Reference Baseline |
| --- | --- | --- |
| Argon2id | Preferred choice for new designs with suitable support | `m=19456 KiB`, `t=2`, `p=1` |
| scrypt | Option when Argon2id is unavailable | `N=2^17`, `r=8`, `p=1` |
| bcrypt | Maintaining and upgrading legacy systems | Cost from `10`; control the 72-byte input limit |
| PBKDF2-HMAC-SHA-256 | Environments with compatibility constraints or FIPS requirements | From `600000` iterations |

Source for the baselines above: [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

### 5.1. Argon2id

Argon2id combines the memory-access patterns of the Argon2i and Argon2d variants. When using it, understand each parameter accurately:

- `m`: total memory budget for one computation, usually expressed in KiB in the encoded string.
- `t`: number of passes over memory.
- `p`: number of parallel lanes of the algorithm; not the number of concurrent sign-in requests.

Units are critical: `m=19456 KiB` equals 19 MiB. Confusing bytes with KiB can make the cost vastly different from expected.

RFC 9106 presents profiles different from the minimum baseline in the table, including a profile using 64 MiB, three passes, and four lanes when memory is more constrained than the 2 GiB profile. Profiles serve different resource assumptions; they are not latency guarantees for every application. See [RFC 9106, sections 4 and 7.4](https://www.rfc-editor.org/rfc/rfc9106.html#section-4).

### 5.2. PBKDF2 and bcrypt

PBKDF2 uses a pseudorandom function, typically HMAC, iterated many times to derive the output. With PBKDF2, both the HMAC identifier and iteration count must be stored; recording just "PBKDF2" is insufficient. The structure of PBKDF2 is described in [RFC 8018, section 5.2](https://www.rfc-editor.org/rfc/rfc8018.html#section-5.2).

With bcrypt, cost is an exponential-scale parameter; raising cost from 10 to 11 roughly doubles the amount of work. Do not compare bcrypt's cost directly with PBKDF2's iteration count or Argon2id's `t`.

The bcrypt limit is typically measured in **bytes**, not displayed characters. Passwords containing Vietnamese or emojis can occupy multiple bytes when encoded in UTF-8. One must know whether the library rejects or truncates long inputs; silent truncation can cause two different passwords to be treated as identical. Do not arbitrarily chain a hash function in front of bcrypt to bypass the limit without a vetted design.

FIPS requirements are not satisfied merely by picking the PBKDF2 algorithm name. A module/provider compliant with the organization's validation requirements and applicable configuration must be used.

## 6. Pepper: Additional Secret and Key Lifecycle Consequences

A pepper is a secret held by the system outside the verifier database. It can add a protective boundary when an adversary obtains only the database without obtaining the secret. Pepper does not replace salt and also does not protect against a compromised authentication process capable of using the key.

An illustrative model uses HMAC after the KDF:

```text
intermediate = PasswordKDF(password, salt, parameters)
stored_tag   = HMAC(pepper_key, intermediate)
```

In this model, the database stores `stored_tag`, salt, parameters, and `pepper_key_id`, without storing `intermediate` or the pepper key. During verification, the server recomputes both steps. This is a conceptual model; implementations must handle byte encoding, lengths, and key management using appropriate cryptographic components.

NIST recommends considering adding a secret-keyed operation and storing the key separately from the password hash; see [NIST SP 800-63B-4, Password Verifiers section](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

Pepper creates specific operational requirements:

- The authentication service must only be granted permission to use the necessary key; database read accounts should not implicitly be able to read the key.
- Verifier backups must be accompanied by a plan to restore key-usage permissions. Losing the key can prevent accounts from signing in.
- Do not put the pepper in source code, container images, or logs. Use a secret manager, KMS, or HSM per the chosen architecture.
- Store the key ID to select the right key version; the key ID is not a secret.

With the HMAC model above, the tag under a new key cannot be recomputed solely from the old tag. The old key may be kept during a transition period and upgraded when the user signs in successfully. If the old key has been compromised, a transition period does not erase the risk to exposed data; a password reset may have to be required per incident assessment.

## 7. Storing Verifiers and Checking Passwords

### 7.1. Self-Describing Records

Many Argon2 libraries use strings in the PHC format, with an illustrative structure:

```text
$argon2id$v=19$m=19456,t=2,p=1$<salt-base64>$<tag-base64>
```

Parts inside `<...>` are merely placeholders, not a verifier to put into an application. `v=19` is the Argon2 algorithm version represented in decimal, not the account's password version.

The application needs a column long enough to hold the full string returned by the library without truncating or modifying components. Additional columns such as `credential_version` and password-change timestamp can be stored to handle concurrent updates, sessions, and auditing. Never return the verifier in user profile APIs.

### 7.2. Creation and Verification

During registration or password change:

1. Apply the password policy and input size limits.
2. Generate a new salt and use the current algorithm and configuration to create the verifier.
3. Store the verifier in an appropriate transaction; retain the password in memory only for as long as needed.

At sign-in, use the **salt and parameters in the stored record** to verify the candidate password. Do not generate a new salt and compare two hash strings. With high-level APIs, call a function like `matches(rawPassword, encodedVerifier)` from the library.

```mermaid
flowchart TD
    A[Receive request over TLS] --> B[Bound input and enforce rate limiting]
    B --> C[Read account and verifier]
    C --> D[Validate format and parameter bounds]
    D --> E[Recompute using stored salt and configuration]
    E --> F{Verifier matches?}
    F -- No --> G[Return generic authentication error]
    F -- Yes --> H[Check account status and MFA]
    H --> I[Create session per IAM policy]
```

If manipulating KDF byte outputs directly, use a comparison function intended for cryptographic data. For example, Java provides `MessageDigest.isEqual`; documentation describes comparison independent of byte contents under the conditions stated in the API. This alone does not give the entire endpoint uniform response timing. See [Java MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D)).

Do not disclose "account exists but wrong password." For non-existent accounts, the service can perform a check against a pre-generated dummy verifier and return a generic message; rate limiting must still be applied before resource-intensive work.

## 8. Java Example: PBKDF2 Verifier with Clear Format and Limits

The example below uses the JCA API to illustrate creating and verifying a PBKDF2-HMAC-SHA-256 verifier. It is not a complete IAM service. For real applications, prefer a maintained password encoder component that supports appropriate formats and upgrades.

The example's custom format has four parts and is not the Argon2 PHC format:

```text
pbkdf2-sha256-v1$<iterations>$<salt-base64>$<derived-key-base64>
```

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordVerifier {
    private static final String FORMAT = "pbkdf2-sha256-v1";
    private static final int CURRENT_ITERATIONS = 600_000;
    private static final int MAX_ITERATIONS = 1_200_000;
    private static final int SALT_BYTES = 16;
    private static final int KEY_BYTES = 32;
    private static final SecureRandom RANDOM = new SecureRandom();

    private PasswordVerifier() {}

    public static String create(char[] password)
            throws GeneralSecurityException {
        requireBoundedInput(password);
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);
        byte[] key = derive(password, salt, CURRENT_ITERATIONS);
        try {
            return FORMAT + "$" + CURRENT_ITERATIONS + "$"
                    + Base64.getEncoder().encodeToString(salt) + "$"
                    + Base64.getEncoder().encodeToString(key);
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }

    public static boolean matches(char[] password, String encoded)
            throws GeneralSecurityException {
        requireBoundedInput(password);
        if (encoded == null || encoded.length() > 160) {
            throw new IllegalArgumentException("Invalid verifier record");
        }
        String[] parts = encoded.split("\\$", -1);
        if (parts.length != 4 || !FORMAT.equals(parts[0])
                || !parts[1].matches("[0-9]{6,7}")) {
            throw new IllegalArgumentException("Invalid verifier format");
        }
        int iterations = Integer.parseInt(parts[1]);
        if (iterations < CURRENT_ITERATIONS || iterations > MAX_ITERATIONS) {
            throw new IllegalArgumentException("Unsupported verifier cost");
        }
        byte[] salt = Base64.getDecoder().decode(parts[2]);
        byte[] expected = Base64.getDecoder().decode(parts[3]);
        if (salt.length != SALT_BYTES || expected.length != KEY_BYTES) {
            throw new IllegalArgumentException("Invalid verifier length");
        }
        byte[] actual = derive(password, salt, iterations);
        try {
            return MessageDigest.isEqual(expected, actual);
        } finally {
            Arrays.fill(actual, (byte) 0);
            Arrays.fill(expected, (byte) 0);
        }
    }

    private static byte[] derive(char[] password, byte[] salt, int iterations)
            throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, KEY_BYTES * 8);
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            return factory.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private static void requireBoundedInput(char[] password) {
        if (password == null || password.length == 0 || password.length > 1024) {
            throw new IllegalArgumentException("Invalid password input size");
        }
    }
}
```

`SecureRandom` generates a new salt for each `create` call. `PBEKeySpec` takes output length in **bits**, so 32 bytes is passed as 256 bits. `clearPassword()` clears the internal copy inside `PBEKeySpec`; the caller must still clear its own `char[]` array once finished processing. This reduces the lifetime of some copies, without guaranteeing erasure of every copy created by the framework, provider, or JVM. See [Java PBEKeySpec](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/spec/PBEKeySpec.html).

The limits in the example have specific meanings:

- `1024` is a technical ceiling by UTF-16 element count of `char[]`, not a minimum strength rule or visible character count. Password policy must be applied consistently at the intake layer.
- `MAX_ITERATIONS` is an illustrative resource ceiling that must be measured and managed via deployment configuration. Do not allow record data to force the server to execute an arbitrary iteration count.
- The example only accepts profiles from 600,000 to 1,200,000 iterations. Legacy hashes with lower cost require an explicitly permitted legacy verification path in the migration plan, rather than lowering the general bound.
- Record/provider errors are thrown so the service layer can log operational errors. The HTTP layer must not return stack traces or verifiers and must not turn errors into successful sign-ins.

The example does not yet include a pepper, Unicode normalization handling, DAO, rate limiting, MFA, or concurrent updates. When multiple services verify the same password, character-to-byte conversion must be standardized and cross-provider compatibility tested with chosen vectors, especially with Vietnamese and emojis.

## 9. Rehashing and Algorithm Migration While Keeping the Same Password

Existing hashes can become weak due to old parameters or old algorithms. It is not possible to convert a SHA-256 hash into an Argon2id hash of the **original password** without the original password. Hashing the old hash string again creates a different nested mechanism, not a direct password rehash.

An upgrade-on-login process can be implemented as follows:

1. Read the current verifier and credential version.
2. Select the appropriate verifier from the list of supported algorithms/profiles.
3. Verify the candidate password under the old profile.
4. When the password matches and the profile requires an upgrade, create a new verifier from the current password, with a new salt.
5. Update using compare-and-set on the credential version or old verifier; if the data has changed, do not overwrite.
6. Complete remaining authentication conditions and clear the password from controllable memory areas.

The update condition can take the illustrative form:

```sql
UPDATE account_credentials
SET password_verifier = :new_verifier,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :version_read;
```

If the updated row count is 0, a password-change request may have just occurred. Do not overwrite the new credential with stale data. Depending on policy, the in-flight authentication request should re-read or restart before creating a session.

Only upgrade when policy identifies the record as weak/legacy; do not rehash on every sign-in and do not accidentally downgrade an already approved stronger configuration. Accounts that have not signed in for a long time may need a password reset before reuse. If data has been exposed, a reset approach must be evaluated rather than waiting only for passive migration.

Spring Security provides `PasswordEncoder`, `DelegatingPasswordEncoder`, and mechanisms for detecting records needing an upgrade. Encoder identifiers and credential-store updates must be properly integrated into the authentication flow. See [Spring Security — Password Storage](https://docs.spring.io/spring-security/reference/features/authentication/password-storage.html).

## 10. Hashing Cost, Serving Capacity, and Overload Protection

Resource-intensive KDFs are intentional, yet they also make the sign-in endpoint exploitable to cause overload. Active work must be managed rather than simply increasing thread counts.

Suppose a profile uses 64 MiB per computation and 100 computations are active simultaneously. KDF memory alone is roughly 6.25 GiB, excluding the JVM heap, application data, other native memory, and the operating system. This is a planning estimate, not a substitute for measuring with the actual library.

If a request costs an average of 0.2 CPU-seconds, 50 requests/second require about 10 CPU-seconds per second before other work. This figure cannot be inferred solely from a 0.2-second latency when the library waits or uses parallelism; both CPU time and wall-clock time must be measured.

Controls should be placed before and around hashing work:

- Bound request and password sizes before allocating large memory.
- Rate-limit across multiple signals, including account and access source; limiting solely by IP can affect users sharing networks and miss distributed bots.
- Limit concurrent KDF tasks, use bounded queues, and handle overload gracefully.
- Allow only approved algorithms, versions, and parameter domains; reject anomalous records before running the KDF.
- Monitor p95/p99 latency, CPU/RAM usage, provider errors, and hash upgrade rates without logging password data.

Increasing the work factor requires capacity planning and compatible rollout. Never automatically lower cost below the policy threshold whenever the system is busy; doing so could allow adversary-generated load to weaken new credentials.

## 11. Tying Password Hashing to the Identity Lifecycle

### Account Creation and Authorization

Only store verifiers in the component actually responsible for verifying passwords. If an application relies solely on an IdP via OIDC/SSO, the application generally does not need to create an extra local password store. Avoid replicating verifiers to services that only need identity attributes or permissions.

Workload identities should use appropriate mechanisms such as short-lived credentials and workload identity federation per the architecture. Do not mechanically apply human password workflows to all machine credentials.

### Password Change and Recovery

Password change creates a new salt and verifier. The recovery process must verify recovery proof over a dedicated channel, not send back the "current password." After a sensitive event, the system evaluates revoking sessions or refresh tokens; changing the hash in the database does not automatically invalidate all open sessions.

### Privileges and Auditing

Read access to the verifier table should be restricted to necessary components; credential write access is even more sensitive because it can allow replacing a verifier to take over an account. Apply least privilege to database accounts, secret managers, backups, and support tools.

Logs can record account ID, event type, outcome, and algorithm profile for investigation. Never log passwords, peppers, full verifiers, or request bodies containing credentials. Database dumps used for development environments must also strip real authentication data.

### Data Exposure Incidents

When verifiers are exposed, determine the algorithm/cost, account scope, possibility of pepper exposure, and session status. Strong hashes increase attack cost but do not prove no account has been guessed. Decisions on resets, session revocation, and notifications are based on incident evidence and organizational procedures.

## 12. Common Mistakes and How to Spot Them

| Mistake | Consequence or Symptom | Remediation |
| --- | --- | --- |
| Storing Base64 of the password | Immediately readable after decoding | Use a password KDF and migrate credentials per plan |
| Using a single pass of SHA-256 | Each guess is too cheap | Use a dedicated algorithm and approved parameters |
| Using a shared salt or reusing username | Loss of independence across verifier creations | Generate a new random salt for each hash creation |
| Re-hashing with a new salt and comparing strings | Valid passwords still fail | Verify using the salt and parameters in the stored record |
| Putting pepper in database backups | Both data layers are exposed together | Separate secrets, permissions, and recovery plans |
| Unconditionally trusting parameters in records | Corrupt records can cause excessive work | Validate format and resource ceilings |
| Silently truncating long passwords | Two different inputs verify identically | Reject explicitly per consistent policy |
| Equating a hash match with completed sign-in | Bypasses MFA or locked account status | Enforce all conditions of the IAM authentication flow |
| Overwriting verifier after rehash without version check | May restore an old password after a password change | Update conditionally and handle conflicts |

## 13. Applied Exercise

A system currently stores one million accounts using bcrypt cost 10. The development team wants to migrate to Argon2id while adding MFA for the administrator group.

Develop a plan answering the following questions:

1. What information must records retain to verify both old and new credentials?
2. When a user signs in with a valid old password, at what point can a new verifier be created and why is a new salt required?
3. If a user changes their password concurrently with a sign-in request, what update condition prevents the rehash from overwriting the new password?
4. Which metrics must be measured before choosing the Argon2id configuration for peak hours?
5. How will accounts inactive for a year be upgraded?
6. When the hash matches yet MFA fails, may the system create an admin session?

The design output must specify the verification path, upgrade conditions, conflict handling, and session policy. A strong algorithm choice is only effective when these steps work together properly in the identity lifecycle.
