# Password Verification

**Password verification** is the process of checking whether a user-entered password matches stored verification data. Secure systems do not store original passwords for direct comparison. Instead, the system stores the output of a dedicated password hashing algorithm along with a salt and the required parameters. At login, the system recomputes the value from the entered password and compares it against the stored value.

Passwords and cryptographic keys play different roles. Passwords are memorized by humans, typically have low entropy, and are easily guessed; cryptographic keys should be generated from a cryptographic random source and possess strength matching the algorithm. Consequently, login password storage must resist offline guessing, while keys used to encrypt, sign, or authenticate data must be managed in a KeyStore, KMS, or HSM with their own lifecycle.

In Java, **SecretKeyFactory** and **PBEKeySpec** can be used to implement PBKDF2. For new systems, consider Argon2id or another modern password hashing algorithm per deployment policy; PBKDF2 is suitable when broad compatibility or controlled-environment requirements apply.

## 1. Why not store original passwords?

If a database stores plaintext passwords, anyone who reads a copy of the data can log in using compromised accounts. Encrypting passwords with a shared key also creates major risk: if an attacker obtains both the database and the decryption key, all passwords can be recovered.

Password verification needs a storage method that allows checking a password without providing a reverse operation to recover the original password. Password hashing achieves this goal using an intentionally slow or memory-intensive derivation function.

Basic flow:

1. During registration or password change, the system generates a unique random salt for the account.
2. The system runs the password hashing algorithm with the password, salt, and cost parameters.
3. The system stores the algorithm name, version, parameters, salt, and hash output.
4. At login, the system retrieves the verification record and re-runs the algorithm with the entered password and identical parameters.
5. The system compares the new output against the stored output using an appropriate comparison operation.

The database only stores the information required to verify a password. There is no reverse decryption step to recover user passwords.

## 2. How does password hashing differ from regular hashing?

A general-purpose cryptographic hash function like SHA-256 is designed to compute fast. High speed is useful for data integrity checks and cryptographic protocols, yet it benefits an attacker testing billions of password guesses against a stolen database copy.

Password hashing uses a derivation algorithm that is intentionally resource-intensive. Some algorithms also consume significant memory to make scaling attacks with GPUs or specialized hardware more expensive.

| Mechanism | Purpose | Suitable for storing login passwords? |
|---|---|---|
| Standalone SHA-256 or SHA-512 | General-purpose hash, integrity check | No |
| SHA-256(password + salt) | Fast salted hash | Not strong enough for password storage |
| PBKDF2 | HMAC-based KDF with configurable iteration count | Yes, when configured strongly enough and aligned with policy |
| bcrypt | Password hashing with a cost factor | Yes |
| scrypt | Memory-consuming KDF/password hashing | Yes |
| Argon2id | Memory-hard password hashing balancing protection against multiple attack types | Generally the preferred choice for new systems |

Never invent a custom algorithm by iterating SHA-256 multiple times or concatenating keys into a hash. Use a publicly analyzed password hashing/KDF algorithm and an actively maintained library.

## 3. Salt, pepper, and cost parameters

### 3.1. Salt

A salt is random data unique to each hashed password. A salt does not need to be kept secret and is typically stored alongside the password hash record.

A salt serves three roles:

- Causes the same password to produce different outputs across accounts or password changes.
- Prevents an attacker from using a single precomputed hash lookup table across all accounts.
- Forces an attacker to compute guesses individually for each salt when testing passwords.

Salts must be generated from `SecureRandom` or an equivalent cryptographic random source. Never use a username, email, date of birth, or fixed value as a salt. Salts should be sufficiently long; 16 random bytes is a common choice.

### 3.2. Pepper

A pepper is an additional secret shared across an application or system scope. Unlike a salt, a pepper must be kept secret and stored separately from the database holding password hashes, such as in a KMS, HSM, or secret manager.

A pepper can reduce attack feasibility if only the database is exposed. However, it increases operational complexity: if the pepper is lost, the system may become unable to verify older records; if the pepper is leaked alongside the database, its protective benefit drops significantly.

If using a pepper, pepper versioning, a rotation procedure, and a way to verify legacy records during transition are required. Never write a pepper into logs, source code, public configuration variables, or the same password hash table.

### 3.3. Cost parameters

Password hashing algorithms typically include parameters controlling computational cost:

- **PBKDF2:** iteration count.
- **bcrypt:** cost factor, affecting the number of computation rounds.
- **scrypt:** parameters N, r, and p, controlling CPU and memory cost.
- **Argon2id:** memory cost, time cost, and parallelism.

The cost must be high enough to slow offline attacks while still meeting login latency and server capacity requirements. Benchmark on real hardware, account for concurrent load, and rate-limit logins to avoid creating bottlenecks or DoS conditions.

Parameters must be stored alongside the hash output. When policy increases cost over time, the system can verify legacy records using the stored parameters and upgrade the record after a successful login.

## 4. Choosing a password hashing algorithm

**Argon2id** is generally the preferred choice for new systems when platform and policy permit. It is the variant combining Argon2i's side-channel resistance with Argon2d's brute-force resistance. It allows configuring memory, time, and parallelism.

**scrypt** is also a widely used memory-hard option. **bcrypt** fits many existing systems, though attention must be paid to input length limits depending on implementation and library version.

**PBKDF2-HMAC-SHA-256** offers broad compatibility across the Java ecosystem and environments with specific compliance requirements. When using PBKDF2, choose a sufficiently high iteration count per current standards and policies, and benchmark to ensure servers handle the load.

Do not choose an algorithm based solely on its name or library defaults. Check:

- Is the algorithm actively maintained and approved by security policy?
- Is the library updated, tested, and widely adopted?
- Can the algorithm version and parameters be stored in the record?
- Can parameters be upgraded and algorithms migrated without forcing every user to reset their password?
- Does the environment have FIPS requirements or provider restrictions?

JCA does not standardize an Argon2id or bcrypt password hashing service the way many providers expose PBKDF2. If choosing Argon2id, bcrypt, or scrypt, use a dedicated, trustworthy, up-to-date Java library. Never implement the algorithm yourself.

## 5. Password verification workflow

When a user logs in, the system should execute these steps in order:

1. Validate input against the published password policy. If the system applies Unicode normalization, apply the exact same rule during password creation and verification. Never silently truncate passwords.
2. Retrieve the account record and extract the algorithm, parameters, salt, hash, and pepper version if present.
3. Validate that the record has a valid format; bound cost parameters within an accepted range so a tampered record cannot force the server to consume excessive resources.
4. Recompute the password hash from the entered password.
5. Compare the result using an appropriate comparison operation, not standard string comparison.
6. If verification succeeds and the record uses an older algorithm or lower parameters, recompute the hash under current policy and update the record.
7. Log the authentication outcome at an appropriate level without recording passwords, full hashes, or peppers.

If the account does not exist, the system can perform a dummy computation with equivalent parameters to reduce timing differences between existing and non-existing accounts. External error messages should be generic, such as "Invalid username or password," to limit account enumeration.

## 6. Implementing PBKDF2-HMAC-SHA-256 in Java

The following example illustrates generating a salt, deriving a verifier with PBKDF2, and storing the record in a versioned format. The 600,000 iteration count is an illustrative value to explain the structure; measure performance and adjust it according to current guidance, organizational policy, and deployment environment.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public final class PasswordVerifier {
    private static final int SALT_BYTES = 16;
    private static final int HASH_BITS = 256;
    private static final int CURRENT_ITERATIONS = 600_000;
    private static final int MAX_ACCEPTED_ITERATIONS = 2_000_000;

    private static final SecureRandom RANDOM = new SecureRandom();

    private PasswordVerifier() {
    }

    private static byte[] derive(
            char[] password,
            byte[] salt,
            int iterations) throws GeneralSecurityException {

        PBEKeySpec spec =
            new PBEKeySpec(password, salt, iterations, HASH_BITS);

        try {
            SecretKeyFactory factory =
                SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");

            return factory.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    public static String create(char[] password)
            throws GeneralSecurityException {

        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);

        byte[] hash = derive(password, salt, CURRENT_ITERATIONS);

        return "pbkdf2-sha256:"
            + CURRENT_ITERATIONS + ":"
            + Base64.getEncoder().withoutPadding().encodeToString(salt) + ":"
            + Base64.getEncoder().withoutPadding().encodeToString(hash);
    }

    public static boolean verify(char[] password, String stored)
            throws GeneralSecurityException {

        if (stored == null) {
            return false;
        }

        String[] parts = stored.split(":", -1);
        if (parts.length != 4 || !"pbkdf2-sha256".equals(parts[0])) {
            return false;
        }

        final int iterations;
        try {
            iterations = Integer.parseInt(parts[1]);
        } catch (NumberFormatException ex) {
            return false;
        }

        if (iterations < 1 || iterations > MAX_ACCEPTED_ITERATIONS) {
            return false;
        }

        final byte[] salt;
        final byte[] expectedHash;

        try {
            salt = Base64.getDecoder().decode(parts[2]);
            expectedHash = Base64.getDecoder().decode(parts[3]);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (salt.length != SALT_BYTES || expectedHash.length != HASH_BITS / 8) {
            return false;
        }

        byte[] actualHash = derive(password, salt, iterations);
        return MessageDigest.isEqual(expectedHash, actualHash);
    }
}
~~~

In this example:

- **SecureRandom** generates a unique salt for each record.
- **PBEKeySpec** holds the password, salt, iteration count, and output length.
- **SecretKeyFactory** executes PBKDF2-HMAC-SHA-256.
- The record stores the algorithm, iteration count, salt, and hash in Base64 format.
- During verification, the application reads the stored parameters, validates bounds, and re-derives the hash.
- **MessageDigest.isEqual** is used to compare the two byte arrays.

This example illustrates the processing structure; production systems must add algorithm version management, parameter upgrade policies, error handling, and resource limits. `MAX_ACCEPTED_ITERATIONS` is a guardrail against anomalous parameter inputs and must be configured per policy. When an older record uses a lower iteration count than current policy, the system can still verify it within allowed bounds and upgrade it after a successful login.

`PBEKeySpec.clearPassword()` clears the copy of the password managed by that object. The `char[]` array supplied by the caller remains the caller's responsibility; clear it when finished if no longer needed, and ensure it is not cleared while another component is still using it.

## 7. Hash comparison and mismatch handling

After deriving the hash, the system must compare it against the stored value. Never use `String.equals`, `Arrays.equals`, or a loop that stops on the first mismatching byte for secret authentication data if it could create a timing leak.

**MessageDigest.isEqual** provides an appropriate comparison for digest or password verifier byte arrays. Systems still must validate record format, length, and structure before comparing.

Never return detailed information such as "password wrong at character 4," "hash mismatch," or "account exists but password is wrong." Such details help attackers narrow down guessing attempts.

Never write passwords, hashes, salts paired with sensitive account info, or peppers to logs in a way that increases exploitability. Salts and hashes must be protected under credential data policies; peppers are system-level secrets and must be managed separately.

## 8. Upgrading algorithms and parameters over time

Upgradeability is a critical requirement because hardware grows faster and cryptographic recommendations change. Each record should contain enough information for the system to know how to verify it:

- Algorithm name and format version.
- Cost parameters such as iteration count or memory cost.
- Salt.
- Hash or verifier.
- Pepper version if the system uses a pepper.

When a user logs in successfully:

1. The system verifies using the algorithm and parameters stored in the record.
2. Compare that configuration against current policy.
3. If the record is outdated, generate a new salt and compute the hash using the new algorithm/parameters.
4. Update the record atomically to avoid overwriting concurrent changes.
5. Clear sensitive intermediate data where controllable.

An older password hash cannot be converted to a new algorithm without the original password. The system must wait for the next login where the user supplies their password, or require a password reset if the legacy algorithm is no longer permitted for verification.

With a pepper, rotation requires dedicated design because older hashes depend on the old pepper. Multiple pepper versions can be maintained during a transition period, permitting verification only under the version attached to the record and migrating to the new pepper after a successful verification. If a pepper is lost without a secure backup, users may need to be required to reset their passwords.

## 9. Password verification is not password encryption

Login passwords and encryption keys serve two different goals.

| Need | Suitable mechanism | Need to recover original input? |
|---|---|---|
| Verify user login | Password hashing such as Argon2id, scrypt, bcrypt, or PBKDF2 | No |
| Encrypt data for later decryption | Symmetric encryption or AEAD with managed keys | Yes, requires the appropriate key to decrypt |
| Derive a key from a password to encrypt data | KDF/password-based encryption with stored salt and parameters | Yes, requires the same password or derived key |
| Generate cryptographic keys for services | `KeyGenerator`, `KeyPairGenerator`, or KMS/HSM | Do not use human passwords as a randomness source |

If data must be encrypted using a user password, an appropriate KDF must be used to derive a key, followed by AEAD or a securely designed encryption mechanism. Never use a password directly as an AES key. Also never take a password hash stored in the database and use it as an encryption key: doing so mixes two purpose domains and can turn a leaked verification record into a data decryption key.

If a system both authenticates users and requires separate encryption keys, split the two flows. Data keys should be generated randomly and managed via a KMS/HSM or envelope encryption; login passwords should be used solely for user authentication.

## 10. Additional protective measures

Password hashing protects data if the database is stolen, but does not replace protecting the login flow. Systems must combine:

- **Rate limiting:** limit attempts per account, IP, device, or risk signal. Avoid rigid account lockouts that can be abused for DoS.
- **MFA:** require an additional factor for accounts and sensitive actions.
- **TLS:** protect passwords in transit between client and server.
- **Secure password reset:** use random, short-lived, single-use tokens and store a token verifier if needed.
- **Credential stuffing defense:** detect attempts testing leaked email/password pairs from other services.
- **Breached password checks:** check against common passwords or breach corpora using methods that do not send plaintext passwords to third parties.
- **Monitoring:** record anomalous login events, password changes, and resets; never log authentication secrets.

Error messages should be consistent and must not reveal whether an account exists. Reset workflows must revoke or invalidate older tokens, notify the account owner, and consider revoking current sessions per policy.

## 11. Common errors and prevention

| Error | Consequence | Prevention |
|---|---|---|
| Storing plaintext passwords | A database leak directly exposes login credentials | Store only password hashes with salt and parameters |
| Using standalone SHA-256 | Attackers test passwords very fast | Use dedicated password hashing |
| Using one fixed salt for all accounts | Same password yields the same hash and enables bulk attacks | Generate a unique random salt per record |
| Using username as salt | Predictable value and can change | Use `SecureRandom` |
| Storing pepper in the same database | Attackers obtain both verifier and additional secret | Store pepper separately in KMS/HSM/secret manager |
| Failing to store algorithm parameters | Cannot verify or upgrade records consistently | Store algorithm ID, version, cost, salt, and hash |
| Accepting unbounded cost from records | Can cause CPU/memory exhaustion and DoS | Validate format and enforce parameter bounds |
| Comparing hashes with ordinary comparison | Can leak information via processing timing | Use `MessageDigest.isEqual` |
| Using password hash as encryption key | Mixes purposes and increases impact of verifier leaks | Use a KDF and separate key management for data |
| Failing to upgrade legacy parameters | Weak records persist long-term | Rehash after successful verification |
| Returning overly detailed login errors | Assists account and credential enumeration | Use generic messages and server-side monitoring |

## 12. Secure implementation principles

- Prefer Argon2id for new systems when libraries and policy allow; consider scrypt or bcrypt. Use PBKDF2-HMAC-SHA-256 when compatibility or environmental requirements demand it.
- Generate a unique random salt per record using `SecureRandom`.
- Choose cost parameters based on benchmarks and current guidance; store parameters with the hash so verification and upgrades are possible.
- Use a pepper if the threat model and operational capability support it; keep the pepper separate from the database.
- Validate format and parameter bounds before running resource-intensive computations.
- Use an appropriate hash comparison function, generic error messages, and rate limiting.
- Upgrade hashes after successful verification; do not attempt to convert legacy hashes without the original password.
- Never encrypt login passwords for storage and never use password hashes as data encryption keys.
- Separate password verification from data key management; use KeyStore, KMS, or HSM for cryptographic keys.
- Protect logins with TLS, MFA, credential stuffing defenses, and secure password reset workflows.

Secure password verification relies on a record with a unique salt, a password hashing algorithm designed for passwords, and cost parameters managed over time. By separating human passwords from random cryptographic keys, applications can authenticate accounts while maintaining the protective boundaries required for system data and keys.
