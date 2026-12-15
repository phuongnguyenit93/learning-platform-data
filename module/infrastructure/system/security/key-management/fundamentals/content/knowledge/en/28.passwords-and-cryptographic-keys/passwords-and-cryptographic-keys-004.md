# Salt and Pepper

In the **Password and Cryptographic Key** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains salt and pepper in secure password storage. Both are used together with password hashing or a key derivation function (KDF), but they serve different roles: a salt is a unique random value for each password and is stored with the verifier; a pepper is an additional secret held by the system separately from the database. Combining them properly reduces the effectiveness of precomputed table attacks and offline password guessing when an attacker obtains only the database.

## 1. What is a salt?

A **salt** is a random value generated uniquely for each password before passing the password into a password hashing scheme or KDF. Salts are typically stored non-secretly alongside the derived output. A salt does not need to be kept secret and is not an encryption key.

Primary purposes of a salt:

- Causes the same password to produce different derived outputs across different accounts or creations.
- Prevents attackers from using a rainbow table or precomputed results for bulk lookups.
- Forces attackers to recompute the KDF for each salt when attempting to guess passwords.
- Supports giving each password record independent parameters and output.

For example, two accounts choosing the exact same password with different salts will have different password verifiers. When a database is exposed, an attacker cannot immediately recognize two accounts sharing the same password simply by comparing hash values.

A salt does not make a weak password strong. If a password is easy to guess, an attacker can still test each guess using the known salt and KDF. A salt eliminates batch precomputation advantages; the difficulty of each attempt still depends on the password and the KDF cost.

## 2. What is a pepper?

A **pepper** is an additional secret combined with the password or the KDF output before storing the password verifier. Unlike a salt, a pepper must be protected and stored outside the database containing authentication data.

A pepper can be stored in:

- A secret manager or vault with access control.
- An HSM or KMS, if the service supports the required HMAC or cryptographic operation.
- Secret configuration provisioned to the application via the platform's security mechanism, with restricted read permissions.

A pepper should be a system-generated high-entropy random value, not a password invented by an administrator. Never store the pepper in the same database table as the salt and verifier; if all three reside in the same place, the pepper no longer provides an independent defense layer when the database is stolen.

A pepper is typically managed at the application or environment level, and can be segmented by system or security domain. It is not strictly necessary to create a separate pepper for every user. If one pepper is shared broadly, its blast radius upon compromise is wide; it can be separated per application, environment, or tenant when architecture and operations allow.

## 3. Distinguishing salt and pepper

| Attribute | Salt | Pepper |
|---|---|---|
| Purpose | Create a unique input per password, defeating precomputed lookups | Add an off-database secret to increase resistance when only the database is leaked |
| Secrecy | Does not need to be secret | Must be secret |
| Scope | Usually unique per password record | Usually scoped per application, environment, or tenant |
| Storage location | Together with the record, verifier, and KDF parameters | Secret manager, KMS/HSM, or a separate secret store |
| Generation | New random value for each password record | High-entropy random secret |
| On password change | Generate a new salt | Typically continues using the active pepper version |
| On rotation | No need to keep secret; generate a new salt when creating a new verifier | Requires a version transition procedure and ability to verify legacy records |

Salt and pepper do not replace each other. Salt prevents sharing precomputed results across records; pepper adds a secret that an attacker who merely dumps the database does not possess. A system that stores salts properly but keeps the pepper in the database fails to gain the benefit of a pepper.

## 4. Why is a salt needed?

Suppose a system only stores:

~~~text
hash = SHA-256(password)
~~~

If two users pick the same password, the hash results are identical. An attacker can precompute hashes of common passwords and compare them against the database. This attack is especially effective when the hash function is very fast.

When a salt is added:

~~~text
verifier = KDF(password, salt, parameters)
~~~

each record has a different salt. An attacker cannot use a result computed for salt A to check a record with salt B. However, because the salt is stored non-secretly, the attacker can still run the KDF for each guess. Therefore, a password hashing scheme or KDF with appropriate cost is required.

## 5. Why is a pepper needed?

A pepper adds a secret that does not reside in the database. A common implementation approach is:

1. Run a KDF with the password, salt, and parameters to produce a derived value.
2. Apply HMAC with a pepper key to produce the final verifier.
3. Store the verifier, salt, KDF parameters, and pepper version in the database.
4. At login, fetch the matching pepper version from the secret store, recompute the verifier, and compare.

~~~mermaid
flowchart TD
    A[User password] --> B[KDF / password hashing]
    C[Public salt] --> B
    D[KDF parameters] --> B
    B --> E[Derived value]
    F[Pepper key in KMS/HSM] --> G[HMAC]
    E --> G
    G --> H[Password verifier]
    H --> I[Database]
    C --> I
    D --> I
    J[Pepper version] --> I
~~~

If an attacker obtains only the database, they have the salt, parameters, and verifier, but lack the pepper key needed to test guesses through the full workflow. This reduces offline attack feasibility. If the attacker also obtains the pepper or can invoke the HMAC service without limits, this protective layer may lose its effect.

A pepper does not prevent online login attacks, phishing, malware on user devices, or compromise of the application process that can read passwords as users enter them. Rate limiting, MFA, login monitoring, and application hardening are still required.

## 6. How should salts be generated and stored?

Salts must be generated from a cryptographic random source, be sufficiently long, and be fresh for every password record. A common practical choice is at least 16 random bytes (128 bits), unless the chosen standard or library specifies otherwise.

In Java, `SecureRandom` can be used:

~~~java
import java.security.SecureRandom;

public final class SaltGenerator {
    private static final int SALT_LENGTH_BYTES = 16;

    public static byte[] newSalt(SecureRandom random) {
        byte[] salt = new byte[SALT_LENGTH_BYTES];
        random.nextBytes(salt);
        return salt;
    }
}
~~~

Salts do not need to be encrypted and can be stored as a byte array or an encoding such as Base64. Each record should hold its own salt along with the KDF algorithm, cost parameters, output length, and format version.

Do not use:

- A fixed salt across the entire system.
- Username, email, or account ID as the sole salt.
- Predictable timestamps or sequence numbers.
- The same salt across all accounts.
- A salt derived from the password or user-controlled data without a CSPRNG.

When a user changes or resets their password, generate a new salt and create a new verifier. There is no security need to retain old salts; only retain historical metadata if required for specific auditing purposes.

## 7. Choosing a password hashing scheme or KDF

Salt and pepper are only components of the workflow. The core is a password hashing scheme/KDF designed to make each password attempt resource-intensive.

| Scheme | Characteristics | Notes |
|---|---|---|
| Argon2id | Memory-hard KDF combining memory and time cost | Strong choice for password storage when a vetted library and proper configuration are available |
| scrypt | Memory-hard KDF increasing memory cost during guessing | Suitable when supported by libraries and policy |
| PBKDF2 | HMAC-based KDF with configurable iteration count | Broadly supported in Java JCA; benchmark iteration count and upgrade per policy |
| bcrypt | Long-standing password hashing scheme with a cost factor | Pay attention to password length limits and implementation encoding rules |
| Direct SHA-256/SHA-512 | Fast hash function, not a password hashing scheme | Never use directly to store user passwords |

For new systems, prefer Argon2id if a trustworthy, maintained library fits the deployment environment. `PBKDF2WithHmacSHA256` is a common choice in Java JCA when integrating built-in standards or meeting compatibility requirements. Parameters must be chosen per current policy and measured on real hardware; no single iteration count fits every system.

The KDF must be expensive enough to slow offline attacks without allowing legitimate logins to exhaust resources. Limit concurrent KDF executions, rate-limit login endpoints, and monitor anomalous load.

For passwords containing Unicode characters, define normalization rules and how characters are converted into KDF input, then apply them identically during registration, login, and reset. Never silently change rules across application versions. When upgrading the JDK or PBKDF2 provider, test with test vectors containing non-ASCII passwords to detect differences in character handling.

## 8. Storing the password verifier with metadata

A password storage record needs enough information to accurately reproduce the result during verification:

| Field | Example content | Secret? |
|---|---|---|
| Algorithm | `Argon2id` or `PBKDF2WithHmacSHA256` | No |
| Salt | 16 random bytes or longer per policy | No |
| Parameters | memory cost, time cost, parallelism, or iteration count, key length | No |
| Verifier | Password hashing output after applying pepper if present | Sensitive value; not the plaintext password |
| Pepper version | ID/version to select the appropriate pepper key | Not the pepper key; still requires access control |
| Format version | Record schema/encoding version | No |

The salt and parameters can be stored together with the verifier in a standard formatted string provided by the password hashing library. If designing a custom schema, enforce clear versioning and strict parser validation. Do not allow database data to arbitrarily choose algorithms or specify enormous parameters that exhaust CPU/memory.

The pepper key must not be stored in this record. The database should only contain an identifier/version allowing the application to fetch the right key from the secret store.

## 9. Combining pepper with a KDF

There are multiple ways to combine a pepper. A common approach is applying HMAC with the pepper key over the KDF output to produce the final verifier:

~~~text
derived = KDF(password, salt, parameters)
verifier = HMAC(pepper_key, domain || derived)
~~~

Here, `domain` is a fixed domain separation string, such as `password-verifier-v1`. Domain separation avoids reusing the same pepper key for different data types. Some designs apply the pepper in a preprocessing step before the KDF; if choosing that approach, use an evaluated library and procedure with clearly defined encoding and length bounds.

Never concatenate a pepper onto a password with an ad-hoc string format and treat it as a cryptographic standard. Use HMAC or a properly designed keyed construction with domain separation and key version management.

The illustrative example below uses `PBKDF2WithHmacSHA256` in JCA, then applies HMAC to the output using a pepper key. In production, the pepper key should be accessed via a KMS/HSM or secret manager; if the provider supports direct HMAC using a non-exportable key handle, there is no need to bring pepper bytes into the application heap.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordVerifier {
    private static final int SALT_BYTES = 16;
    private static final int DERIVED_KEY_BITS = 256;
    private static final byte[] DOMAIN =
            "password-verifier-v1".getBytes(StandardCharsets.UTF_8);

    public static byte[] newSalt(SecureRandom random) {
        byte[] salt = new byte[SALT_BYTES];
        random.nextBytes(salt);
        return salt;
    }

    public static byte[] createVerifier(
            char[] password,
            byte[] salt,
            int iterations,
            SecretKey pepperKey) throws GeneralSecurityException {

        if (password == null || salt == null || salt.length < SALT_BYTES
                || iterations <= 0 || pepperKey == null) {
            throw new IllegalArgumentException("Invalid KDF input");
        }

        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, DERIVED_KEY_BITS);
        byte[] derivedBytes = null;
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            derivedBytes = factory.generateSecret(spec).getEncoded();
            if (derivedBytes == null) {
                throw new GeneralSecurityException(
                        "Provider did not expose PBKDF2 output");
            }

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(pepperKey);
            mac.update(DOMAIN);
            return mac.doFinal(derivedBytes);
        } finally {
            spec.clearPassword();
            if (derivedBytes != null) {
                Arrays.fill(derivedBytes, (byte) 0);
            }
        }
    }

    public static boolean verify(
            byte[] storedVerifier,
            char[] candidatePassword,
            byte[] salt,
            int iterations,
            SecretKey pepperKey) throws GeneralSecurityException {

        if (storedVerifier == null || storedVerifier.length != 32) {
            throw new IllegalArgumentException("Invalid stored verifier");
        }
        byte[] candidateVerifier = createVerifier(
                candidatePassword, salt, iterations, pepperKey);
        try {
            return MessageDigest.isEqual(
                    storedVerifier, candidateVerifier);
        } finally {
            Arrays.fill(candidateVerifier, (byte) 0);
        }
    }
}
~~~

This is an illustrative workflow example, not a complete password storage library. Applications must store the algorithm, salt, iteration count, key length, pepper version, and format version, and fetch the right pepper key by version before verifying. The caller is responsible for wiping its password array after use. `PBEKeySpec.clearPassword` clears the password copy held by `PBEKeySpec`; clearing temporary byte arrays shortens how long extra copies persist, yet does not guarantee wiping every copy in the heap or provider memory.

The example assumes the provider can use the pepper `SecretKey` for HMAC. For non-exportable pepper keys inside an HSM/KMS, the provider must support direct HMAC operations via a key handle. Otherwise, use the service's MAC API or an evaluated adapter; never export a pepper against policy just to make a sample run.

## 10. Salt and pepper in registration and login workflows

### During registration or password change

1. Receive the password over a protected channel and enforce the password policy.
2. Generate a new random salt for the record.
3. Select the KDF and parameters per current policy.
4. Retrieve the active pepper key version from the secret store.
5. Derive the password output using the KDF.
6. Apply HMAC/keyed step with the pepper to generate the final verifier.
7. Store the verifier, salt, KDF parameters, pepper version, and format version.
8. Wipe password copies and temporary derived data where possible.

### During login

1. Read the record and verify that format version, algorithm, and parameters are allowlisted.
2. Extract the salt and pepper version from the record.
3. Retrieve the corresponding pepper key from the secret manager/KMS/HSM.
4. Derive the candidate verifier using the exact stored KDF and parameters.
5. Compare verifiers in an appropriate timing-resistant manner.
6. If valid and legacy parameters no longer meet policy, upgrade the verifier with new KDF parameters, salt, and active pepper version.
7. Audit the outcome and upgrade event without logging the password, pepper, or verifier.

If the pepper service is unavailable, verification must fail safely or follow an approved recovery procedure. Never bypass the pepper to allow login by comparing raw KDF outputs directly.

## 11. How is a pepper protected?

A pepper is a secret with a large blast radius. If the pepper is exposed along with the database, an attacker can test password guesses offline using the full workflow. Therefore:

- Store the pepper in a secret manager, KMS, or HSM; never store it in the password record database.
- Never commit peppers into Git, Dockerfiles, image layers, sample configuration files, or logs.
- Restrict permission to retrieve or use the pepper by service identity and least privilege.
- When using an HSM/KMS, prefer HMAC operations using a non-exportable key handle.
- Separate peppers across development, staging, and production.
- Consider separating per application or tenant to limit blast radius.
- Audit access to or usage of the pepper without logging the secret value.
- Rate-limit KDF/HMAC calls to prevent service abuse.
- Establish backup, rotation, recovery, and compromise-response procedures.

If a pepper is supplied via environment variables, control access to process environments, crash dumps, diagnostic endpoints, and deployment logs. Environment variables are convenient for configuration, but are not automatically a secure secret store.

## 12. Pepper rotation and versioning

A pepper cannot be rotated the same way as a salt. Salts are stored non-secretly and can be freshly generated whenever a new verifier is created. A pepper is an external secret outside the database; to change a pepper, the application must still be able to verify records created under the old pepper.

Each record should store a pepper version or key ID. When rotating:

1. Create a new pepper key in the secret manager/KMS/HSM.
2. Set the new version as active for new accounts and updates.
3. Keep the old pepper in verification-only status during the transition window.
4. When a user logs in successfully with an old pepper, generate a new salt and a new verifier using the active pepper.
5. Update the record atomically to avoid inconsistent state if the process stops mid-flight.
6. Track how many records still depend on the old version.
7. Once no dependent records remain, retire or destroy the old pepper per policy.

A new verifier cannot be recomputed from an old verifier merely by swapping peppers without the original password. If an account does not log in during the transition window, the organization may retain the old pepper for an approved duration or require a password reset before retiring the old key.

If a pepper is compromised, assess exposure scope and duration. Emergency rotation, forced password resets, heightened login monitoring, and notifications per incident response procedures may be needed. Merely changing the pepper in the system does not render already-exposed verifiers safe again if an attacker already obtained both the data and the old secret.

## 13. KDF parameters and verifier upgrades

KDF parameters also require versioning. As hardware grows faster or policies change, the system can raise derivation costs. Parameters must be stored per record rather than assuming all accounts always share one configuration.

Upgrade workflow:

- Authenticate using the stored algorithm and parameters.
- After successful authentication, generate a new salt.
- Use the new benchmarked KDF and parameters.
- Use the active pepper version.
- Persist the new verifier and metadata within the same transaction.
- Retain old data only as long as needed for consistency; avoid logging or storing unnecessary copies.

For Argon2id, metadata typically includes memory cost, time cost, parallelism, and output length. For PBKDF2, metadata includes PRF, iteration count, salt, and key length. Never allow an attacker to edit a record to force the server to use enormous parameters; validate parameters and enforce resource bounds.

## 14. Salt/pepper are not encryption keys

Salts and peppers in password storage are not synonymous with DEKs or KEKs in data encryption.

| Concept | Role | Used to decrypt data? |
|---|---|---|
| Salt | Makes KDF input unique per password record | No |
| Pepper | Additional secret for password verifiers | Should not be used as a data encryption key |
| Password verifier | Value used to verify a password | No |
| DEK | Data encryption key | Yes, used to decrypt corresponding ciphertext |
| KEK | Key protecting or wrapping a DEK | Used to unwrap a DEK per design |

Never use a pepper as a KEK or AES key just because it is a secret. Each purpose needs its own key, appropriate algorithm, metadata, and lifecycle. If encryption keys must be generated from a password, use standard password-based encryption/KDF and manage the nonce, authentication tag, salt, parameters, and data recovery capabilities.

## 15. Attacks that salt and pepper help mitigate

| Attack | How does salt help? | How does pepper help? |
|---|---|---|
| Rainbow tables / precomputed hashes | Makes output depend on unique salt, defeating precomputed lookup advantage | Not its primary role |
| Identical passwords producing identical hashes | With unique salts, verifiers differ | Adds another layer, but does not replace salt |
| Database-only offline cracking | Does not stop per-password guessing with exposed salt, but forces per-record work | Prevents or hinders testing guesses if pepper stays secret |
| Database and application secret both exposed | Insufficient to protect weak passwords | Benefit of pepper is reduced or lost |
| Online password guessing | Does not directly prevent | Does not directly prevent |
| Phishing / credential stuffing | Does not directly prevent | Does not directly prevent |

Therefore, salt/pepper must be combined with a proper KDF, reasonable password policies, MFA, rate limiting, credential stuffing detection, and incident response procedures for database or secret manager compromises.

## 16. Common mistakes

- **Using a fixed salt:** strips records of independence and enables precomputed lookups.
- **Using username as salt:** predictable and can repeat when usernames collide or change.
- **Keeping salt secret instead of creating a pepper:** salts can and should be stored with the verifier; hiding them as secrets brings no benefit.
- **Storing pepper in the same database:** a database breach captures salt, verifier, and pepper together.
- **Hardcoding pepper in source code:** secrets can leak via Git, build artifacts, or logs.
- **Using one pepper for all systems:** increases blast radius if one application is compromised.
- **Using SHA-256 directly on passwords:** fast hashing makes offline guessing cheap.
- **Using PBKDF2 with a low or permanently fixed iteration count:** guessing costs fail to keep pace with hardware advances.
- **Failing to store pepper version:** makes it impossible to select the right secret when verifying legacy records after rotation.
- **Rotating pepper and immediately deleting the old key:** accounts that have not logged in yet can no longer be verified.
- **Trying to migrate legacy verifiers to a new pepper without the password:** an equivalent verifier cannot be produced solely from the stored verifier.
- **Letting the database dictate unbounded KDF parameters:** tampered records can force the server to exhaust CPU/memory.
- **Believing pepper replaces MFA and rate limiting:** online attacks and phishing remain effective.

## 17. Example password record design

A record can store a logical structure such as:

~~~json
{
  "userId": "user-123",
  "passwordScheme": "PBKDF2WithHmacSHA256+HMAC-SHA256",
  "formatVersion": 1,
  "salt": "base64-random-salt",
  "iterations": 250000,
  "derivedKeyBits": 256,
  "pepperVersion": "password-pepper-v3",
  "verifier": "base64-keyed-verifier"
}
~~~

This is an illustrative structural example, not recommended parameters to copy verbatim. Iteration counts must be benchmarked and set per current policy. The actual pepper is not inside the JSON; only the version is stored so the backend selects the corresponding key from the secret store.

At login, the backend checks `formatVersion` and `passwordScheme` against an allowlist, validates parameters within bounds, fetches `pepperVersion` from the secret manager, recomputes the verifier, and compares. If valid but parameters are outdated, the backend can upgrade the record following the procedure described above.

## 18. Salt and pepper implementation checklist

- [ ] Every password record has its own unique random salt, meeting policy minimums (typically at least 16 bytes).
- [ ] Salts are generated via a CSPRNG like `SecureRandom` and stored alongside the verifier.
- [ ] Use an appropriate password hashing scheme/KDF; never use fast hashes directly.
- [ ] KDF parameters are benchmarked, stored with the record, and bounded on read.
- [ ] Pepper is a random secret not stored in the database or source code.
- [ ] Pepper is stored in a secret manager/KMS/HSM with least-privilege access.
- [ ] Verifier uses an evaluated keyed construction with domain separation and versioning.
- [ ] Records store the pepper version/key ID, never the pepper value.
- [ ] Verifier comparison uses an appropriate timing-resistant comparison.
- [ ] Rate limiting, MFA, and anomalous login monitoring are enabled.
- [ ] A pepper rotation plan exists, retaining old keys until migration finishes.
- [ ] A password reset procedure exists if the pepper is compromised or legacy records cannot be migrated.
- [ ] Passwords, salt-derived verifiers, and pepper key material are never logged.
- [ ] Tests cover registration, login, reset, migration, and secret manager unavailability failures.

Salt and pepper solve two different problems in password storage. Non-secret salts create unique inputs per record and defeat precomputed lookup advantages; peppers are secrets separated from the database to hinder offline guessing when only authentication data is exposed. They are only effective when paired with a proper KDF, versioned metadata, secure pepper storage, and a pre-designed rotation procedure. Peppers do not replace MFA, rate limiting, or application security; nor do salts make weak passwords strong.
