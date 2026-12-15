# Password-Derived Keys

## Learning Objectives

After this lesson, you will be able to:

- Explain why passwords cannot be used directly as cryptographic keys and the role of a Key Derivation Function (KDF).
- Distinguish password hashing for login verification from password-based key derivation for creating keys used to encrypt/decrypt.
- Describe how salt, work factor, memory cost, pepper, and domain separation affect resistance to offline password guessing.
- Compare PBKDF2, scrypt, and Argon2id, and select the option suited for Java and compliance requirements.
- Use `SecretKeyFactory` and `PBEKeySpec` in Java to derive keys using PBKDF2.
- Combine password-derived keys with AES-GCM, authenticated metadata, and envelope encryption.
- Design password changes, password resets, recovery, rotation, and migration without losing encrypted data.
- Protect passwords, KDF parameters, salts, derived keys, and copies throughout their lifecycle.

## 1. What is a password-derived key?

A password-derived key is a cryptographic key generated from a password or passphrase through a Key Derivation Function (KDF). The KDF transforms an input that typically has low entropy into a key of suitable length for a cryptographic algorithm, while making each password guessing attempt more resource-intensive.

Users typically choose memorable passwords that may contain common words, proper names, dates, or keyboard patterns. Such values have far lower entropy than a random 128- or 256-bit key. If a password is fed directly into AES, the key lacks an appropriate random distribution and can be attacked by testing lists of common passwords.

A KDF addresses this by taking the password, a salt, and cost parameters to produce key material. For example, PBKDF2 iterates a pseudorandom function such as HMAC many times; scrypt and Argon2id also use memory to raise the cost for an attacker.

```mermaid
flowchart LR
    P[User password] --> KDF[Password KDF]
    S[Unique random salt] --> KDF
    C[Cost parameters] --> KDF
    KDF --> DK[Derived key]
    DK --> AEAD[AES-GCM / key wrapping]
```

A KDF does not magically turn a weak password into a strong secret. If the password is easy to guess, an attacker can still test candidates; the KDF simply makes each attempt more expensive. Password entropy, rate limiting, MFA, salts, and cost parameters all remain essential.

## 2. Why not use a password directly as a key?

Human passwords typically have the following characteristics:

- They may be chosen from a dictionary or predictable patterns.
- They are reused across multiple services.
- They have lower entropy than randomly generated keys.
- They can be leaked via phishing, credential stuffing, malware, or logs.
- Their length and encoding do not directly match algorithm requirements.

For example, AES-256 requires a 256-bit key. A 12-character password does not automatically carry 96 bits of entropy; character length cannot substitute for true random distribution. Hashing a password once with SHA-256 is also insufficient: SHA-256 is designed to be fast, so an attacker can test vast numbers of passwords per second on specialized hardware.

A password KDF is designed so each attempt consumes CPU or memory. It does not replace password policies, MFA, or endpoint security; it reduces the speed of offline attacks once an attacker obtains a verifier or ciphertext.

## 3. Password hashing vs. password-derived encryption keys

Two use cases are frequently confused:

| Criterion | Password hashing / verifier | Password-derived encryption key |
|---|---|---|
| Purpose | Verify whether a user-entered password matches | Generate a key to encrypt, decrypt, or wrap keys |
| Stored output | Salt, KDF parameters, and password verifier | Salt, KDF parameters, nonce/metadata, and ciphertext or wrapped key |
| Need to recover password? | No | No; the password is needed to re-derive the key |
| When password is correct | Compare verifier | Derive the same key to decrypt or unwrap |
| When password is lost | Credential can be reset | Decryption capability may be lost without a recovery key/escrow |

Password hashing is one-way by intended use. A password-derived key can be reconstructed from the same password, salt, and parameters to perform decryption. Never store a derived encryption key in plaintext alongside ciphertext; doing so defeats the protection provided by the password KDF.

Never use a password verifier as an encryption key. If both login authentication and data encryption are needed, design two separate flows using domain separation or independent KDFs with clear purposes.

## 4. KDFs and input parameters

A password KDF typically takes:

- **Password:** the user-supplied secret.
- **Salt:** non-secret random data unique to each derivation or credential.
- **Cost parameters:** iteration count, memory cost, parallelism, or equivalent parameters.
- **Output length:** number of bits/bytes to generate.
- **Algorithm/version:** KDF name and policy version for future verification and migration.

The output must be stored along with the metadata needed for re-derivation. Salts do not need to be kept secret, but must be stored accurately. Cost parameters are also not secrets; they must be governed so attackers cannot force the system to downgrade policy or suffer DoS via extreme values.

## 5. Salt: public yet unique

A salt is random data fed into the KDF alongside the password. A salt helps:

- Same password with different salts yields different derived keys.
- Prevents attackers from precomputing a single rainbow table for all users.
- Forces each credential or encrypted object to be guessed individually.
- Prevents two users with the same password from having identical verifiers or keys.

A salt does not need to be secret. It is commonly stored next to the verifier or ciphertext metadata. However, the salt must be generated by a secure random source, be sufficiently long, and never be reused outside policy scope.

For password-derived encryption keys, each object or key envelope should have its own unique salt. Using a hardcoded salt in source code or one global salt across the system weakens attack isolation.

Example generating a 16-byte salt:

```java
byte[] salt = new byte[16];
SecureRandom random = new SecureRandom();
random.nextBytes(salt);
```

A salt is not an AES-GCM nonce. A salt input to a KDF differentiates key derivations; a nonce input to AEAD satisfies encryption mode requirements, specifically never reusing a nonce with the same key.

## 6. Work factor and computational cost

The work factor makes each password attempt more resource-intensive. For PBKDF2, the typical parameter is iteration count. For Argon2id and scrypt, memory cost and parallelism are included alongside pass/iteration counts.

The work factor must be benchmarked on real hardware and workloads. If set too low, attackers guess passwords quickly. If set too high, login or decryption can incur high latency, exhaust CPU/memory, and create DoS conditions.

Policy should specify:

- Minimum values when creating new verifiers/key envelopes.
- Maximum values the service accepts from input metadata.
- Target processing duration on production machines.
- Procedures for increasing cost over time.
- Migration paths upon successful password verification or password change.

Never directly trust an iteration count or memory cost sent by a client. The server must validate bounds before running the KDF. A metadata record with an enormous iteration count can exhaust worker threads or memory pools.

## 7. PBKDF2

PBKDF2 is a password-based KDF standardized in PKCS #5 and widely used. It applies a pseudorandom function, usually HMAC, combining password, salt, and iteration count to produce key material of the requested length.

PBKDF2 is suitable when broad compatibility is required or in environments with FIPS requirements where an approved module supports PBKDF2. PBKDF2 primarily increases CPU cost; it is not memory-hard like Argon2id or scrypt.

Parameters to store:

- PRF, such as HMAC-SHA-256.
- Salt.
- Iteration count.
- Derived key length.
- Format/version and intended purpose.

Java can use `SecretKeyFactory` with the algorithm name `PBKDF2WithHmacSHA256` if supported by the provider. Availability and compliance depend on the specific provider, JDK, and cryptographic module.

## 8. Argon2id and scrypt

Argon2id is a modern password hashing/KDF with memory cost, time cost, and parallelism. It is designed to make parallel attacks on GPUs/ASICs more memory-expensive. scrypt is also a memory-hard KDF, using CPU and memory to raise password-guessing costs.

| KDF | Characteristics | When to consider |
|---|---|---|
| PBKDF2-HMAC-SHA-256 | CPU-hard, widely supported, can be implemented in validated modules | Systems needing interoperability or operating under FIPS constraints |
| scrypt | Memory-hard, parameters N/r/p | Systems needing higher hardware cost for offline guessing with a suitable provider |
| Argon2id | Memory-hard, combining side-channel resistance and GPU trade-offs by design | Common choice for password storage and some modern password-based key derivations |

Java SE does not guarantee that every JDK/provider supplies Argon2id or scrypt via JCA. A dedicated library or third-party provider may be needed; evaluate its provenance, version, native code, side-channel behavior, and compliance. Never implement a KDF algorithm in application code yourself.

If the environment requires FIPS, do not assume Argon2id or scrypt is allowed in approved mode. Select the KDF and provider according to the validated module's security policy.

## 9. Pepper: an additional secret beyond salt

A pepper is an additional secret used alongside the password in the hashing/derivation workflow. Unlike a salt, a pepper must be kept secret and is typically stored in an HSM, KMS, or secret manager independent of the database containing verifiers/ciphertexts.

A pepper can increase difficulty for an attacker who obtains only the database. However, if an attacker gains control of the application or acquires permission to invoke the KMS, the pepper can also be abused. A pepper introduces an operational dependency: losing the pepper without proper backup/recovery can make it impossible to verify passwords or re-derive keys.

Never hardcode a pepper in source code, images, or the same database as the salt. Use an HMAC/secret input per an approved KDF design; never concatenate a pepper onto a password with ad-hoc rules lacking domain separation and security analysis.

## 10. Password encoding and Unicode

Passwords may contain Unicode characters. Two visually identical strings can have different representations; for instance, a character can be represented as a single code point or a sequence of combining characters.

Client and server must agree on how to handle:

- Whether to normalize Unicode, and which normalization form to use.
- Input encoding passed to the KDF.
- Whether whitespace is trimmed or case is folded.
- Handling of invalid characters and empty passwords.
- Versioning of the applied encoding/normalization rules.

Never arbitrarily trim or lowercase passwords unless specified by the protocol. An incompatible normalization change can prevent users from re-deriving old keys. With Java's `PBEKeySpec`, pass `char[]` and use a provider with verified semantics; do not apply different encoding conversions between encryption and decryption.

## 11. PBKDF2 in Java with PBEKeySpec

Java provides `PBEKeySpec` to specify the password, salt, iteration count, and output length. `SecretKeyFactory` executes PBKDF2 if supported by the provider.

```java
char[] password = ...;
byte[] salt = ...;
PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, 256);
try {
    SecretKeyFactory factory =
            SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
    SecretKey derived = factory.generateSecret(spec);
} finally {
    spec.clearPassword();
    Arrays.fill(password, '\0');
}
```

`PBEKeySpec` retains the password as `char[]` and provides `clearPassword()`. The application should also wipe the password buffer after use. However, the JVM, providers, or other APIs may create internal copies; overwriting one array does not guarantee every copy vanishes from memory.

Avoid `String` for passwords whenever possible, because `String` is immutable and cannot be actively overwritten. Also avoid logging passwords, `PBEKeySpec`, derived keys, or salts paired with passwords in debug output.

## 12. Choosing an iteration count for PBKDF2

The iteration count is part of security policy. No single number fits all applications because speed depends on CPU, provider, concurrent requests, and latency targets.

When selecting an iteration count:

1. Pick a baseline from current standards or guidance appropriate for the use case.
2. Benchmark on production hardware and the actual provider.
3. Measure p50/p95/p99 latency and throughput under concurrent logins.
4. Set an upper bound so metadata cannot cause DoS.
5. Store the iteration count in the record to support verification and migration.
6. Increase cost per policy and upgrade gradually when users authenticate or change passwords.

In the Java example below, the iteration count is set as an illustrative value. Before production, replace it with a benchmarked policy validated against your organization's provider and compliance requirements.

## 13. Output length and key separation

A KDF can generate outputs longer than a single key, yet one arbitrary output must not be reused across multiple purposes. If multiple keys are required from one password, design domain separation using distinct contexts/labels or derive a root key and use a standard KDF like HKDF to derive subkeys.

Examples of distinct purposes:

- Key used to wrap a DEK.
- Key used to verify a password.
- Key used to authenticate metadata.
- Key scoped to a single tenant or data category.

Never reuse the same derived key for AES encryption, HMAC, and password verifiers. Separating purposes avoids cross-protocol interaction and enables independent rotation/revocation.

## 14. Password-derived keys and AES-GCM

An application can derive an AES key from a password and use AES-GCM to encrypt data. Stored records must contain at least:

- KDF algorithm and version.
- Salt.
- Cost parameters.
- Cipher algorithm/version.
- Nonce.
- Ciphertext and authentication tag.
- Context needed to verify the object, tenant, or purpose.

Metadata should be canonicalized and passed into Additional Authenticated Data (AAD) alongside the salt/nonce or relevant object identifiers. That way, tampering with critical metadata causes authentication to fail.

Salt and nonce serve different roles. Salt derives a unique key from the password; nonce satisfies AES-GCM requirements. Both are usually stored non-secretly, yet must be preserved accurately.

## 15. Why use envelope encryption?

For large datasets or cases requiring frequent password changes, you should not necessarily use a password-derived key directly to encrypt all data. A more flexible design is:

1. Generate a random DEK with a CSPRNG.
2. Encrypt the data with the DEK using an AEAD cipher such as AES-GCM.
3. Use a password-derived KEK to wrap the DEK with an approved mechanism.
4. Store the wrapped DEK, salt, KDF parameters, nonce, ciphertext, and metadata.

```mermaid
flowchart TD
    P[User password] --> KDF[PBKDF2 / Argon2id / scrypt]
    S[Unique salt + parameters] --> KDF
    KDF --> KEK[Password-derived KEK]
    RNG[SecureRandom] --> DEK[Random DEK]
    DEK --> AEAD[AES-GCM encrypt data]
    DATA[Plaintext data] --> AEAD
    KEK --> WRAP[Wrap / encrypt DEK]
    DEK --> WRAP
    WRAP --> META[Store wrapped DEK + KDF metadata]
    AEAD --> META
```

When the password changes, a new KEK can be derived and the DEK re-wrapped without re-encrypting the entire dataset, provided wrapping and metadata are designed properly. If a password-derived key directly encrypts the data, changing the password usually requires decrypting and re-encrypting all data.

## 16. Password change and password reset

A password change when the user knows the old password can follow this flow:

1. Authenticate the old password and derive the old key.
2. Unwrap the DEK or decrypt required data.
3. Accept the new password, generate a new salt, and derive the new key.
4. Re-wrap the DEK with the new key or re-encrypt data per design.
5. Persist the new metadata in a transaction-safe manner.
6. Verify that data can be opened with the new password before retiring old metadata.

A password reset when the user forgets their password is a different situation. If data was encrypted solely using a key derived from the old password and no recovery path exists, the system cannot reconstruct the key from the new password. Resetting a login password does not automatically recover encrypted data.

Recovery options must be decided upfront:

- A separate recovery key managed by the user or organization.
- A recovery envelope wrapped by a KEK in a KMS/HSM.
- Another trusted device holding a protected key copy.
- An escrow process with dual control and auditing.
- Accepting data loss upon password loss, if that is a documented product property.

Never add a hidden master password or ungoverned backdoor. Recovery must have a clear threat model, access controls, and auditing.

## 17. Password-derived keys for password storage

For login verification, the server usually stores a password verifier generated by a KDF, rather than storing the password or a decryption-capable encryption key.

When a user logs in:

1. Read the salt and KDF parameters from the record.
2. Derive a verifier from the entered password.
3. Compare against the stored verifier using an appropriate constant-time comparison.
4. If successful and parameters are outdated, raise the cost and update the verifier.
5. Clear password buffers and temporary verifiers where possible.

Never use a single fast PBKDF2 pass as a substitute for password hashing policy. When suitable Argon2id or scrypt implementations exist, prefer them per current guidance. If FIPS is required, choose a PBKDF2 implementation inside a validated module and configure it properly.

A password verifier is not a password-derived encryption key. If the same password serves both login and unlocking data, separate the domain, salt, purpose, and lifecycle; never store a single shared output and use it across all operations.

## 18. Pepper and KMS/HSM

A pepper or auxiliary secret can be held in a KMS/HSM so it does not reside alongside verifiers in the database. The application needs permission to invoke the right operation, scoped by tenant/service.

A KMS/HSM can help:

- Store a pepper or a key used to wrap a derived key.
- Wrap/unwrap a DEK without exporting the KEK.
- Audit who requested an operation and when.
- Rotate keys used for recovery or wrapping.
- Enforce IAM, key policies, and separation of duties.

If the KMS holds a random KEK and a password-derived key only wraps the DEK, clearly document both key layers and the recovery path. Do not let losing the password destroy the sole copy of the DEK if the product requires recovery.

## 19. Metadata format and downgrade protection

An encrypted object using a password-derived key must store enough metadata to be read in the future. Example:

```json
{
  "format": "pbe-envelope-v1",
  "kdf": "PBKDF2WithHmacSHA256",
  "iterations": 600000,
  "salt": "base64-encoded-random-salt",
  "cipher": "AES-256-GCM",
  "nonce": "base64-encoded-96-bit-nonce",
  "ciphertext": "base64-encoded-ciphertext-and-tag",
  "keyVersion": "user-data-v3"
}
```

The iteration value here only illustrates the format, not a fixed recommendation for all environments. Production must follow current policy and benchmarks.

Metadata must be canonicalized and authenticated. Include format version, KDF algorithm, parameters, salt, nonce, tenant ID, object ID, and key version in AEAD AAD or an independently authenticated manifest.

Enforce bounds on metadata before running the KDF: bound iteration count, salt length, output length, algorithm allowlist, and ciphertext size. Otherwise, an attacker could alter metadata to trigger DoS via excessive cost or force the client to use a disallowed algorithm.

## 20. Password entropy and offline dictionary attacks

Once an attacker has the salt, KDF parameters, and password verifier/ciphertext, they can test passwords offline without interacting with the server. Salt defeats shared precomputation but does not prevent password guessing.

KDF cost makes each attempt more expensive, while password entropy determines how many candidates an attacker must test. A long, unique passphrase generated from a random source resists guessing better than a short patterned password.

Defenses should combine:

- Encouraging long passphrases and password managers.
- Blocking common or breached passwords.
- Using appropriate KDFs and cost parameters.
- Rate limiting and online brute-force detection.
- MFA for logins.
- Protecting databases/verifiers/ciphertexts against unauthorized access.
- Never logging passwords or derived keys.

Rate limiting does not stop offline attacks after a database is stolen; KDFs and password entropy remain essential.

## 21. Unicode, migration, and long-term compatibility

When changing KDFs or password encoding policies, the system must preserve the ability to verify legacy records. Every record needs an explicit version and algorithm.

Migration can occur upon successful user login:

1. Read the old algorithm/version.
2. Derive the verifier or key under the old policy.
3. Verify the password.
4. If valid, re-derive under the new policy with a fresh salt.
5. Update the record via a transaction/CAS.
6. Preserve the recovery path if this is an encryption key and data has not yet been re-wrapped.

Never alter normalization or encoding without a migration plan. For encrypted data, you cannot merely recompute a new verifier if the old password is unavailable; a workflow to unlock data and re-wrap/re-encrypt is required.

## 22. Password rotation vs. cryptographic key rotation

Password changes and key rotation can be related, yet are not identical:

- Changing a password can produce a new derived KEK from the new password.
- Rewrapping a DEK changes the protection layer around the DEK while keeping the DEK and data ciphertext unchanged.
- Rekeying generates a new DEK, typically requiring data re-encryption.
- Rotating a pepper changes the auxiliary secret, requiring migration of verifiers or key envelopes.
- Rotating a KMS KEK can use KMS re-encryption/rewrap without requiring the user to enter their password.

Never overwrite old salts or KDF parameters before data has been converted and verified. Store versions so readers know how to reconstruct the appropriate key.

## 23. Java 17: deriving an AES key with PBKDF2 and AES-GCM

The following example illustrates encrypting and decrypting a payload using a password-derived AES key. It generates unique salts and nonces, uses PBKDF2-HMAC-SHA-256, and authenticates metadata with AAD.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public final class PasswordDerivedKeyDemo {
    private static final int ITERATIONS = 600_000; // Example only; benchmark and set by policy.
    private static final int KEY_BITS = 256;
    private static final int SALT_BYTES = 16;
    private static final int NONCE_BYTES = 12;
    private static final SecureRandom RANDOM = new SecureRandom();

    private PasswordDerivedKeyDemo() {}

    public record EncryptedPayload(
            int iterations, byte[] salt, byte[] nonce, byte[] ciphertextAndTag) {}

    public static EncryptedPayload encrypt(char[] password, byte[] plaintext)
            throws Exception {
        byte[] salt = new byte[SALT_BYTES];
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(salt);
        RANDOM.nextBytes(nonce);

        SecretKey key = deriveAesKey(password, salt, ITERATIONS);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad(ITERATIONS, salt, nonce));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedPayload(ITERATIONS, salt, nonce, ciphertextAndTag);
    }

    public static byte[] decrypt(char[] password, EncryptedPayload payload)
            throws Exception {
        validateMetadata(payload);
        SecretKey key = deriveAesKey(
                password, payload.salt(), payload.iterations());

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(128, payload.nonce()));
        cipher.updateAAD(aad(
                payload.iterations(), payload.salt(), payload.nonce()));
        return cipher.doFinal(payload.ciphertextAndTag());
    }

    private static SecretKey deriveAesKey(char[] password, byte[] salt,
                                         int iterations) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(
                password, salt, iterations, KEY_BITS);
        byte[] encoded = null;
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            encoded = factory.generateSecret(spec).getEncoded();
            return new SecretKeySpec(encoded, "AES");
        } finally {
            spec.clearPassword();
            if (encoded != null) {
                Arrays.fill(encoded, (byte) 0);
            }
        }
    }

    private static byte[] aad(int iterations, byte[] salt, byte[] nonce) {
        String metadata = "format=pbe-v1;kdf=PBKDF2WithHmacSHA256"
                + ";iterations=" + iterations
                + ";cipher=AES-256-GCM"
                + ";salt=" + Base64.getEncoder().encodeToString(salt)
                + ";nonce=" + Base64.getEncoder().encodeToString(nonce);
        return metadata.getBytes(StandardCharsets.UTF_8);
    }

    private static void validateMetadata(EncryptedPayload payload) {
        if (payload == null
                || payload.iterations() < 100_000
                || payload.iterations() > 2_000_000
                || payload.salt() == null
                || payload.salt().length != SALT_BYTES
                || payload.nonce() == null
                || payload.nonce().length != NONCE_BYTES
                || payload.ciphertextAndTag() == null
                || payload.ciphertextAndTag().length < 16) {
            throw new IllegalArgumentException("Invalid encrypted payload metadata");
        }
    }
}
```

Notes:

- `600_000` is only an illustrative value in the sample. Benchmark and choose cost per current policy, provider, and production load; bounds in `validateMetadata` must also align with actual policy.
- Every encryption operation needs a fresh salt and fresh GCM nonce. Never reuse a nonce with the same derived key.
- Production records must store format version, KDF, parameters, salt, cipher, nonce, ciphertext/tag, and key purpose.
- AAD must be serialized deterministically; the example uses a simple canonical string for illustration.
- A wrong password or modified data triggers `AEADBadTagException`. Never disclose to the client whether failure came from password, nonce, or ciphertext; avoid creating an oracle.
- `SecretKeySpec` keeps an internal copy of key bytes. Overwriting the `encoded` array is only best-effort and does not guarantee erasing every copy in the JVM/provider.
- Production requires authorization, rate limiting, auditing, recovery, rotation, input size limits, and proper exception handling.
- If FIPS is required, PBKDF2 and AES-GCM must run via a validated provider/module and verified approved service; code running on the default provider does not establish compliance by itself.

## 24. Java 17: changing a password by rewrapping the DEK

With envelope encryption, a random DEK encrypts data; a password-derived KEK only wraps the DEK. When a user changes their password, the workflow can do:

```text
old password + old salt + old KDF parameters
                  |
                  v
             old KEK
                  |
                  v
             unwrap DEK
                  |
new password + new salt + new KDF parameters
                  |
                  v
             new KEK
                  |
                  v
              wrap DEK
                  |
                  v
      persist new envelope atomically
```

Data ciphertext does not change because the DEK does not change. Only the wrapped DEK and password KDF metadata change. This reduces overhead on large datasets and enables changing passwords without re-encrypting every object.

The workflow must be transaction-safe: persist the new envelope, verify unwrapping works with the new password, update the version via compare-and-swap, and only then retire the old envelope. Never delete the old version before committing and verifying success.

## 25. Error handling and DoS prevention

Password KDFs are expensive by design. If an endpoint permits unlimited requests, an attacker can flood requests to exhaust CPU or memory.

Required controls:

- Rate limit by account, IP, device, and risk signals.
- Bound concurrency of the KDF worker pool.
- Validate iteration/memory/parallelism bounds before running the KDF.
- Enforce maximum lengths on password, salt, and ciphertext per policy.
- Apply appropriate timeouts/cancellation without leaking authentication details.
- Return generic error responses for wrong passwords or authentication tag failures.
- Audit failures using non-sensitive metadata.
- Never run high-cost KDFs on an event loop or low-latency request thread.

Never dynamically lower cost to a weak level when the system is overloaded. Control admission and load while keeping cryptographic policy consistent.

## 26. Backup, recovery, and lost passwords

If a password-derived key is the sole path to decryption, losing the password can mean losing data. Before releasing the feature, clearly decide:

- Is there a recovery key?
- Who can invoke recovery and what approvals are required?
- Does the recovery key reside in a KMS/HSM or is it held by the user?
- Are wrapped DEKs and metadata backed up?
- When an employee leaves or loses a device, who owns recovery?
- If a pepper or KMS key is lost, can it be restored from backup?
- Upon account deletion, under what retention policy are keys and backups retired/destroyed?

Backups must preserve salt, KDF parameters, nonce, ciphertext, wrapped DEK, format version, and dependencies. Backing up ciphertext alone without backing up key recovery capability can render data unreadable.

## 27. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a password directly as an AES key | Low entropy, unstandardized key | Use a password KDF |
| Hashing password once with SHA-256 | Attackers guess passwords very fast | Use PBKDF2/Argon2id/scrypt per policy |
| Using a fixed salt | Same password can yield identical derived keys | Generate unique random salts |
| Confusing salt with nonce | Violates AEAD nonce requirements | Manage salt and nonce separately |
| Iteration count too low | Offline guessing is cheap | Benchmark and raise cost per policy |
| Trusting client cost parameters | DoS or downgrade | Validate bounds and authenticate metadata |
| Sharing output for login and encryption | Mixes purposes, widens blast radius | Domain separation and key separation |
| Storing derived key in plaintext | KDF no longer protects data | Store only wrapped keys/ciphertext |
| Missing recovery path | Losing password can lose data | Design recovery/escrow upfront |
| Changing normalization arbitrarily | Old keys cannot be re-derived | Versioning and migration |
| Logging passwords or keys | Exposes secrets | Log non-sensitive metadata |
| Using Argon2id in FIPS mode unchecked | May use service outside approved mode | Verify module/provider validation |

## 28. Case study: encrypting personal data with a user password

An application stores personal documents where the provider should not be able to read plaintext. The user enters a passphrase to unlock the data vault.

The application generates a random DEK to encrypt documents with AES-GCM. The passphrase passes through Argon2id or PBKDF2 depending on platform support to derive a KEK. The KEK wraps the DEK; the server stores only the wrapped DEK, salt, KDF parameters, and ciphertext. The login password verifier is stored separately and never reused as the KEK.

When the user changes their passphrase, the application unwraps the DEK with the old passphrase and re-wraps it with the new KEK. Document ciphertexts remain unchanged. When the user forgets their passphrase, the application can only recover if a recovery key or recovery envelope was previously established. Without recovery, data can be permanently lost; this must be clearly explained in the product.

## 29. Case study: enterprise service requiring FIPS

An enterprise service must store encrypted data and has FIPS requirements. The team selects PBKDF2-HMAC-SHA-256 via a validated provider/module, benchmarks iteration counts on production hardware, and stores versioned KDF metadata.

The DEK is created by an approved random source, while the password-derived key only wraps the DEK. For organization-recoverable data, a recovery KEK inside an HSM protects an additional envelope. Access control separates application operators, key custodians, and auditors. On password change, the service re-wraps the DEK; on recovery KEK rotation, it follows standard KMS/HSM procedures.

The team tests wrong passwords, tag tampering, salt alteration, iteration bounds, provider outages, recovery, and restores. They do not claim FIPS compliance merely because the algorithm is PBKDF2; evidence must include module certificate, version, environment, approved mode, and service path.

## 30. Implementation checklist

- [ ] Passwords are never used directly as cryptographic keys.
- [ ] Select KDF based on threat model, platform, and compliance.
- [ ] Salts are random, sufficiently long, and unique per credential/envelope.
- [ ] Work factors are benchmarked on production hardware.
- [ ] Metadata includes algorithm, version, salt, parameters, and output length.
- [ ] Server validates bounds before executing the KDF.
- [ ] Password encoding/Unicode normalization is defined and versioned.
- [ ] Pepper, if used, is stored independently in KMS/HSM/secret manager.
- [ ] Password verifier and encryption key derivation are separated.
- [ ] Derived keys reside in memory only as needed; never logged or persisted in plaintext.
- [ ] AES-GCM nonces never repeat under the same key; AAD binds context.
- [ ] Consider envelope encryption so password changes only re-wrap the DEK.
- [ ] Recovery plan exists before shipping password-dependent encryption features.
- [ ] Migration plan exists when raising KDF cost or changing algorithms/encodings.
- [ ] Rate limiting and concurrency caps protect against KDF DoS.
- [ ] Backup/restore tests cover ciphertext, wrapped keys, and metadata.
- [ ] Rotation, auditing, access control, and destruction policies are in place.
- [ ] If FIPS is required, verify actual KDF/provider/module and approved service.

## 31. Self-check questions

**1. What is a password-derived key?**

A key derived from a password via a KDF with a salt and cost parameters.

**2. Why not use a password directly as an AES key?**

Passwords typically have low entropy and lack an appropriate random key distribution; attackers can perform dictionary guessing.

**3. How does a KDF differ from a fast hash like SHA-256?**

Password KDFs include cost parameters to make each attempt more resource-intensive; fast hashes are built for high throughput.

**4. Does a salt need to be secret?**

No. Salts are usually stored non-secretly, but must be random, sufficiently long, and unique.

**5. How does a salt differ from an AES-GCM nonce?**

A salt differentiates key derivation; a nonce satisfies AEAD requirements and must never repeat under the same key.

**6. What role does the work factor play?**

It increases computational/memory cost for each password guessing attempt.

**7. How does PBKDF2 differ from Argon2id?**

PBKDF2 mainly raises CPU cost; Argon2id also applies memory cost to increase expenses for parallel hardware.

**8. When might PBKDF2 be more suitable?**

When broad interoperability is needed or in FIPS environments with a validated module supporting PBKDF2.

**9. How does a pepper differ from a salt?**

A salt is non-secret and stored with the record; a pepper is a secret that must be stored separately.

**10. How does password hashing differ from password-derived encryption keys?**

Password hashing produces a verifier for validation; password-derived keys create a re-derivable key for decryption or unwrapping.

**11. Why not use the same derived key for login and encryption?**

Both purposes have different lifecycles and threat models; domain separation and key separation are required.

**12. What does `PBEKeySpec.clearPassword()` do?**

It requests clearing `PBEKeySpec`'s internal password buffer; it does not guarantee erasing every copy across the JVM/provider.

**13. Why must KDF parameters be stored?**

To re-derive the exact key and support migration when policy changes.

**14. Should an iteration count from a client be trusted?**

No. The server must validate bounds to prevent DoS and enforce policy.

**15. How does envelope encryption help password changes?**

The password-derived KEK only wraps the DEK; changing the password can re-wrap the DEK without re-encrypting all data.

**16. What happens if a user forgets their password and has no recovery key?**

The derived key cannot be reconstructed; encrypted data may be unrecoverable.

**17. How does password change differ from password reset?**

Change has the old password to unlock/re-wrap keys; reset may lack the old password and therefore requires a recovery path.

**18. Why version KDF metadata?**

So readers know which algorithm, parameters, and encoding to use, while supporting cost/algorithm upgrades.

**19. Does a KDF prevent online brute force?**

Not completely. Rate limiting, MFA, and abuse detection are needed; a KDF primarily makes offline guessing more expensive.

**20. Does PBKDF2 automatically satisfy FIPS?**

No. The implementation must reside inside a validated cryptographic module with the right version, environment, and approved mode.

## 32. Conclusion

Password-derived keys enable using human passwords as inputs to create cryptographic keys, yet security depends on password entropy, the KDF, salt, cost parameters, encoding, and how outputs are protected. PBKDF2 offers broad compatibility and can fit FIPS environments when supported by a validated module; Argon2id and scrypt provide memory-hard designs where platforms allow.

For long-lived data, envelope encryption usually separates random DEKs from password-derived KEKs, making password changes and key rotation easier to manage. Version metadata, authenticate AAD, bound KDF parameters, establish recovery paths, protect peppers, test backup/restore, and keep password hashing separate from encryption key derivation. A KDF makes password guessing more expensive; it does not replace password entropy, MFA, access control, or key lifecycle governance.
