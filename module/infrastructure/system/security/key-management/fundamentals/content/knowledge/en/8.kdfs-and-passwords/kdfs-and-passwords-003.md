# PBKDF2

> **Chapter:** KDFs and Passwords  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is PBKDF2?

**PBKDF2 (Password-Based Key Derivation Function 2)** is a **password-based key derivation function** standardized in the **PKCS #5 / RFC 8018** family. PBKDF2 transforms a password or passphrase together with a **salt** and an **iteration count** into a byte string of a desired length.

PBKDF2 addresses the problem that **human-chosen passwords are often guessable**, making them unsuitable for direct use as AES keys or login verification values. Instead of hashing once very quickly with SHA-256, PBKDF2 performs many computations using a **PRF (pseudorandom function)**, commonly HMAC-SHA-256, to increase the cost of testing each candidate password.

Example:

~~~text
Input:
  password   = user-entered password
  salt       = 16 random bytes, unique per record
  iterations = policy-defined iteration cost
  dkLen      = 32 bytes
  PRF        = HMAC-SHA-256

Output:
  derivedKey = PBKDF2(password, salt, iterations, dkLen, PRF)
~~~

**PBKDF2 does not add entropy to a weak password.** It only makes each guessing attempt more resource-intensive. If the password is `123456`, an attacker can still test that candidate; the iteration count determines the cost per guess, not turning a weak password into a secret with randomness equivalent to a 256-bit key.

PBKDF2 has two common uses that **must not be conflated**:

1. **Password verifier:** deriving a value stored in an authentication system to check a password at login.
2. **Password-based encryption:** deriving a symmetric key from a passphrase to encrypt or unlock data.

In both cases, **key management** encompasses KDF parameters, data access permissions, change/revocation policies, retention, auditing, and recovery plans. PBKDF2 is **one component**, not the entire secret protection system.

## 2. Input and output components

PBKDF2 is commonly denoted as:

\[
DK = \operatorname{PBKDF2}(P,\ S,\ c,\ dkLen,\ PRF)
\]

| Component | Meaning | Practical rules |
| --- | --- | --- |
| `P` — password | Source password/passphrase input | Keep secret; avoid logging and minimize plaintext retention |
| `S` — salt | Auxiliary byte string supplied to derivation | Generated via CSPRNG, unique per verifier or protected object; **does not need to be secret** |
| `c` — iteration count | Number of PRF iterations per output block | Positive integer; chosen from security requirements and benchmarks; stored alongside data |
| `dkLen` | Desired length of the derived key | E.g., 32 bytes for an AES-256 key; must match during verification |
| `PRF` | Underlying pseudorandom function | Typically HMAC-SHA-256; algorithm must be recorded explicitly for compatibility |
| `DK` — derived key | Resulting byte string | Can serve as a password verifier or encryption key depending on purpose; **never reuse arbitrarily across purposes** |

### 2.1. Salt is not a secret key

Salt primarily helps:

- Ensure the same password on two accounts produces **two different outputs** when salts differ.
- Make shared precomputed hash tables (rainbow tables) ineffective at scale.
- Force an attacker who steals verifiers to compute against each target's specific salt.

Salt can be stored publicly alongside the verifier or ciphertext. It **does not replace password strength, iteration count, or pepper**. Never use usernames, timestamps, a shared constant, or a reset counter in place of a random salt for password hashing; use `SecureRandom` or a library's salt generator.

### 2.2. Iterations are not key lifetime

The iteration count **`c`** is the cost **for a single derivation**, not the number of times a user may log in, key usage count, or cryptoperiod. A cryptoperiod limits how long a key remains in use; the iteration count solely dictates PBKDF2's computational workload.

Increasing `c` forces **both the authentication system and the attacker** to perform more work. Therefore, setting parameters too high without rate limiting and resource caps can overload login or be exploited for denial-of-service attacks.

## 3. How does PBKDF2 work?

PBKDF2 builds upon a PRF, typically `HMAC-SHA-256`. For each output block `T_i`, the algorithm computes a chain of values:

\[
\begin{aligned}
U_1 &= \operatorname{PRF}(P,\ S \parallel \operatorname{INT}_{32\mathrm{BE}}(i))\\
U_j &= \operatorname{PRF}(P,\ U_{j-1}),\qquad 2 \le j \le c\\
T_i &= U_1 \oplus U_2 \oplus \cdots \oplus U_c
\end{aligned}
\]

Where:

- `S || INT_32_BE(i)` means concatenating the salt with the block index `i` encoded as a 4-byte big-endian integer.
- `⊕` is bitwise XOR.
- Blocks `T_1`, `T_2`... are concatenated and truncated to `dkLen` bytes.
- With HMAC-SHA-256, each block `T_i` is 32 bytes; if 32 output bytes are requested, only one block is needed.

~~~mermaid
flowchart TD
    P[Password P] --> H[HMAC using P as PRF key]
    S[Salt S] --> U1[U1 = PRF/P, S + blockIndex]
    H --> U1
    U1 --> U2[U2 = PRF/P, U1]
    U2 --> UC[Repeat up to Uc]
    U1 --> XOR[XOR U1 ... Uc]
    U2 --> XOR
    UC --> XOR
    XOR --> T[Block T_i]
    T --> DK[Concatenate blocks, take dkLen bytes]
~~~

The diagram illustrates a single block; if `dkLen` exceeds the PRF's output length, PBKDF2 continues with `i = 2, 3...`.

**Do not hand-roll the HMAC/XOR loop for production.** Use a maintained KDF library tested with standard test vectors. Even a small bug in password encoding, block counter, length, or PRF choice can yield a different key, rendering historical data undecryptable.

### Why do iterations slow down guessing?

With `c = 1`, derivation is close to a single PRF call per block. As `c` increases, testing each candidate password requires executing many more HMAC operations. Attackers can run many candidates in parallel on GPUs/ASICs; **PBKDF2 is not designed to be memory-hard**, so it resists parallel hardware optimizations less effectively than dedicated RAM-intensive password hashing functions.

Therefore, in new systems where libraries and compliance allow, **Argon2id should usually be preferred**. PBKDF2 remains important for broad compatibility, environments with specific standards requirements, and systems already invested in PBKDF2 policies and auditing.

## 4. Distinguishing PBKDF2 from SHA, HMAC, HKDF, and Argon2id

| Mechanism | Primary input | What is it used for? | Suitable for storing passwords directly? |
| --- | --- | --- | --- |
| **SHA-256** | Message | General-purpose hashing, cryptographic building block | **No**: far too fast when used directly |
| **HMAC-SHA-256** | Secret key + message | MAC/message authentication; PRF inside KDFs | Not a complete password hashing scheme |
| **PBKDF2-HMAC-SHA-256** | Password + salt + iterations | Password verifier or key derivation from passwords | **Yes**, with appropriate parameters and controls |
| **Argon2id** | Password + salt + memory/time/parallelism | Modern memory-hard password hashing | Typically preferred for new systems |
| **scrypt** | Password + salt + memory/CPU parameters | Password hashing, password-based KDF | Yes, with appropriate parameters |
| **bcrypt** | Password + salt + cost | Password verifier | Yes, note implementation-specific password byte-length limits |
| **HKDF** | High-entropy key secret/IKM + salt/info | Context-bound derivation of multiple keys from keying material | **Does not** replace PBKDF2/Argon2id for weak passwords |

**HMAC can serve as the PRF inside PBKDF2**, but calling HMAC once on a password does not mean you have used PBKDF2. **HKDF** fits when the input is already a secret with adequate entropy, such as an (EC)DHE agreement secret, and needs splitting into multiple keys; HKDF is not for slowing down password guessing.

### PBKDF2 is not an encryption algorithm

PBKDF2 produces key bytes; it **has no ciphertext, authentication tag, or decryption operation**. To encrypt a file with a password, an application needs to:

1. Derive an **AES key** from the password using PBKDF2.
2. Encrypt the file with an **AEAD** cipher such as AES-GCM using a unique nonce.
3. Store the salt, PBKDF2 parameters, nonce, ciphertext, tag, and format version.

Never use a single PBKDF2 output as both a **stored database password verifier** and a **secret AES key**: anyone with access to that verifier would already possess the exact key bytes to decrypt the data. **Separate purposes, salts/contexts, and output materials**, and review the protection model carefully.

## 5. Using PBKDF2 to store password verifiers

### 5.1. Registration or password change

~~~mermaid
flowchart TD
    P[User supplies password over TLS] --> V[Password policy / input validation]
    V --> S[Generate unique random salt]
    S --> K[PBKDF2 with PRF, iterations, dkLen]
    K --> R[Verifier + algorithm + params + salt]
    R --> DB[(Authentication store)]
    K -.-> N[Do not store plaintext password]
~~~

Example of an **illustrative** structured record:

~~~text
algorithm = PBKDF2-HMAC-SHA256
version = 1
iterations = <approved-cost>
salt = <base64-16-random-bytes>
dkLen = 32
verifier = <base64-derived-bytes>
~~~

**Do not treat `verifier` as a key usable for other purposes**; it is sensitive data because it enables attackers to perform offline guessing if the database is leaked. Enforce access control, encrypt storage at rest where appropriate, and minimize copying into logs/backups.

### 5.2. Verification at login

The application looks up the user's record, reads the exact `PRF`, `iterations`, `salt`, and `dkLen`, and derives a candidate verifier from the submitted password. It then compares against the stored verifier using a safe comparison mechanism, issuing a login session only after all authentication checks and additional policies pass.

~~~text
candidatePassword
       |
       +--> PBKDF2(candidatePassword, storedSalt, storedParams)
       |                         |
       |                         v
       +------------------> candidateVerifier
                                 |
                   Compare with storedVerifier
                                 |
                       true / false
~~~

You neither need to nor can **decrypt** a password verifier to retrieve the original password. If a user forgets their password, the secure workflow is a **reset** after policy-compliant identity verification, not recovering the password from the hash.

### 5.3. Keeping parameters current

Every record should carry version, algorithm, and cost metadata so legacy passwords can be verified and **upgraded after a valid login**:

- If `iterations` is below current policy, rehash using the newly verified password and a fresh salt.
- If migrating from PBKDF2 to Argon2id, use a controlled legacy verification branch and then write the new verifier.
- Never update the `iterations` field on an existing verifier **without recomputing** the derived output; doing so locks users out of their accounts.

When KDF parameters come from stored records, **enforce upper bounds** so a corrupted or tampered record cannot force the server into billions of iterations.

## 6. Java 17 example: PBKDF2-HMAC-SHA-256 for password verifiers

JDK 17 provides `PBKDF2WithHmacSHA256` via `SecretKeyFactory`, with `PBEKeySpec` representing the password, salt, iteration count, and output length. The following example demonstrates creating and verifying a verifier, storing version and parameters, validating inputs, and comparing bytes with `MessageDigest.isEqual`.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public class Pbkdf2PasswordVerifier {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String ALGORITHM = "PBKDF2WithHmacSHA256";
    private static final int SALT_BYTES = 16;
    private static final int KEY_BITS = 256;

    // Illustrative values; production choices require current policy/benchmarks.
    private static final int CURRENT_ITERATIONS = 600_000;
    private static final int MAX_ACCEPTED_ITERATIONS = 5_000_000;

    private static byte[] derive(char[] password, byte[] salt, int rounds)
            throws GeneralSecurityException {
        PBEKeySpec spec = new PBEKeySpec(password, salt, rounds, KEY_BITS);
        try {
            return SecretKeyFactory.getInstance(ALGORITHM)
                    .generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    // Illustrative format: pbkdf2-sha256$v1$rounds$salt$verifier
    static String create(char[] password) throws GeneralSecurityException {
        byte[] salt = new byte[SALT_BYTES];
        RANDOM.nextBytes(salt);
        byte[] verifier = derive(password, salt, CURRENT_ITERATIONS);
        try {
            return "pbkdf2-sha256$v1$" + CURRENT_ITERATIONS + "$"
                    + Base64.getEncoder().encodeToString(salt) + "$"
                    + Base64.getEncoder().encodeToString(verifier);
        } finally {
            Arrays.fill(verifier, (byte) 0);
        }
    }

    static boolean verify(char[] candidate, String stored)
            throws GeneralSecurityException {
        if (stored == null || stored.length() > 256) {
            return false;
        }
        String[] parts = stored.split("\\$", -1);
        if (parts.length != 5
                || !"pbkdf2-sha256".equals(parts[0])
                || !"v1".equals(parts[1])) {
            return false;
        }

        final int rounds;
        final byte[] salt;
        final byte[] expected;
        try {
            rounds = Integer.parseInt(parts[2]);
            if (rounds < 1 || rounds > MAX_ACCEPTED_ITERATIONS) {
                return false;
            }
            salt = Base64.getDecoder().decode(parts[3]);
            expected = Base64.getDecoder().decode(parts[4]);
            if (salt.length != SALT_BYTES || expected.length != KEY_BITS / 8) {
                return false;
            }
        } catch (IllegalArgumentException invalidRecord) {
            return false;
        }

        byte[] actual = derive(candidate, salt, rounds);
        try {
            return MessageDigest.isEqual(expected, actual);
        } finally {
            Arrays.fill(actual, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        char[] password = "demo-only-password".toCharArray();
        char[] incorrect = "not-the-password".toCharArray();
        try {
            String record = create(password);
            System.out.println("Correct: " + verify(password, record));
            System.out.println("Incorrect: " + verify(incorrect, record));
            // Do not log passwords, pepper, or real verifiers.
        } finally {
            Arrays.fill(password, '\0');
            Arrays.fill(incorrect, '\0');
        }
    }
}
~~~

**Note:** This code demonstrates the API; it is **not a complete production authentication service**. It lacks online brute-force protection, username enumeration defenses, MFA, password reset, pepper, backpressure, transactional rehashing, and full memory lifecycle controls. Using `char[]` allows clearing certain copies held by application code; demo string literals and Java runtime internals may still create copies that cannot be completely erased.

In particular, how **password characters are converted to bytes** in password-based KDF APIs must be tested across providers and systems before migrating data. For Unicode passwords, establish a clear, compatible encoding/normalization policy; **never alter normalization in a live system without a migration plan**.

## 7. Using PBKDF2 to derive an AES-GCM encryption key

A file backup application protected by a **user passphrase** can use PBKDF2 to derive an **AES-256 key**, then encrypt using AES-GCM. In the example below, **each file gets a fresh salt**, so every encryption derives a new key from the password and salt; it also generates a fresh 12-byte IV/nonce for AES-GCM.

~~~mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant Store as Ciphertext Store
    U->>App: Enter passphrase
    App->>App: Generate fresh salt and fresh nonce
    App->>App: PBKDF2(passphrase, salt, cost) -> AES key
    App->>App: AES-GCM(key, nonce, plaintext, AAD)
    App->>Store: Store version, salt, cost, nonce, ciphertext + tag
    Store-->>App: Read payload for decryption
    U->>App: Re-enter passphrase
    App->>App: Re-derive exact AES key using stored params
    App->>App: AES-GCM Open + verify tag and AAD
~~~

The `salt`, `iterations`, `nonce`, and format version fields **do not need to be kept secret**, but rules for **validating metadata** are required. If an attacker deliberately tampers with parameters, the system must neither silently downgrade security nor trigger an excessive workload.

The Java 17 example below uses `PBEKeySpec`, `SecretKeySpec`, `GCMParameterSpec`, and `Cipher`. Each returned object stores salt, rounds, and nonce; AAD encodes metadata in a fixed binary layout to prevent context tampering after the key is derived:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public class Pbkdf2FileEncryptionDemo {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int SALT_BYTES = 16;
    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int ROUNDS = 600_000; // Illustrative only.

    record Encrypted(int rounds, byte[] salt, byte[] iv,
                     byte[] ciphertextAndTag) {}

    private static byte[] keyFromPassword(
            char[] password, byte[] salt, int rounds) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password, salt, rounds, 256);
        try {
            return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                    .generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    // AAD binds format + parameters to the ciphertext without encrypting them.
    private static byte[] metadata(int rounds, byte[] salt, byte[] iv) {
        return ByteBuffer.allocate(1 + 4 + SALT_BYTES + IV_BYTES)
                .put((byte) 1).putInt(rounds).put(salt).put(iv).array();
    }

    static Encrypted encrypt(char[] password, byte[] plaintext)
            throws Exception {
        byte[] salt = new byte[SALT_BYTES];
        byte[] iv = new byte[IV_BYTES];
        RANDOM.nextBytes(salt);
        RANDOM.nextBytes(iv);

        byte[] rawKey = keyFromPassword(password, salt, ROUNDS);
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(rawKey, "AES"),
                    new GCMParameterSpec(TAG_BITS, iv));
            cipher.updateAAD(metadata(ROUNDS, salt, iv));
            byte[] encrypted = cipher.doFinal(plaintext);
            return new Encrypted(ROUNDS, salt, iv, encrypted);
        } finally {
            Arrays.fill(rawKey, (byte) 0);
        }
    }

    static byte[] decrypt(char[] password, Encrypted data)
            throws Exception {
        // Reject malformed metadata / excessive cost before running KDF.
        if (data.salt().length != SALT_BYTES
                || data.iv().length != IV_BYTES
                || data.rounds() < 1 || data.rounds() > 5_000_000) {
            throw new IllegalArgumentException("Unsupported envelope");
        }
        byte[] rawKey = keyFromPassword(
                password, data.salt(), data.rounds());
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(rawKey, "AES"),
                    new GCMParameterSpec(TAG_BITS, data.iv()));
            cipher.updateAAD(
                    metadata(data.rounds(), data.salt(), data.iv()));
            // Wrong passphrase / ciphertext / tag / AAD -> auth failure.
            return cipher.doFinal(data.ciphertextAndTag());
        } finally {
            Arrays.fill(rawKey, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        char[] passphrase = "demo-passphrase-not-real".toCharArray();
        try {
            Encrypted file = encrypt(passphrase,
                    "File demo".getBytes(StandardCharsets.UTF_8));
            byte[] restored = decrypt(passphrase, file);
            System.out.println(new String(restored, StandardCharsets.UTF_8));
        } finally {
            Arrays.fill(passphrase, '\0');
        }
    }
}
~~~

**Limitations of the encryption example:**

- The `Encrypted` payload is an in-memory structure, not a complete file format. When storing or transmitting, **serialize with versioning and size limits**, validate inputs, persist the full ciphertext/tag, and use symmetric encoding/decoding.
- With AES-GCM, **never encrypt twice under the same `(key, nonce)` pair**. The example creates a fresh salt to yield a fresh key per object along with a fresh nonce; production systems need cross-instance/restart nonce uniqueness policies and key usage limits.
- A **wrong passphrase** generally surfaces identically to a GCM authentication failure; never leak internal details that could form an oracle. Return safe error messages and limit attempts if exposed via a decryption endpoint.
- Even though metadata is covered by AAD, lengths and iteration counts must still be **validated before** running PBKDF2. Never let untrusted data force unbounded computation.
- Password-encrypted files **remain vulnerable to offline guessing** if an attacker obtains ciphertext, salt, and tag. Use a strong passphrase; PBKDF2 does not create new entropy.
- If the passphrase is lost without a pre-designed **recovery/escrow** mechanism, data may be unrecoverable. Never write plaintext passphrases to logs or config for "easy recovery."
- When encrypting large volumes of server-side data, it is usually more sensible to use **random DEKs + KMS-protected KEKs**, rather than making a human password the key source for every record.

## 8. PBKDF2 parameters, performance, and security boundaries

**There is no single iteration count that fits every system and every era.** Parameter choices must weigh applicable policies/standards, server compute capacity, latency expectations, peak load, and resistance to attacks.

| Criterion | Design question | Practice |
| --- | --- | --- |
| **PRF** | SHA-256, SHA-512, or configured per standard? | Record explicitly and test provider compatibility |
| **Iterations** | How much cost can each login tolerate? | Benchmark on production-like hardware; store version and support rehashing |
| **Salt** | Sufficiently random, independent, and unique per verifier? | CSPRNG; 16 bytes is a common example, check library/policy |
| **Derived length** | How many bytes are needed for the target purpose? | E.g., 32 bytes for an AES-256 key; avoid confusing bits and bytes |
| **Unicode** | Are passwords encoded and normalized consistently? | Define input/normalization policy, test across versions |
| **DoS** | Can inputs, records, or rounds be abused? | Cap password length, iterations, and concurrent KDF executions |
| **Online guessing** | Is brute force possible via the login API? | Rate limiting, monitoring, MFA/passkeys where appropriate |
| **Offline guessing** | If DB/ciphertext leaks, is the password strong enough? | Strong passwords, adequate KDF cost, pepper if design allows |
| **Compliance** | Are FIPS or industry regulations required? | Verify algorithms, providers, and configurations **approved for the target environment** |

The values `600_000` and `5_000_000` in the code are **illustrative**, not a guarantee of compliance with any standard. Security parameters evolve over time and across environments; source them from current security policy and measure actual performance.

### What limits PBKDF2 against GPUs?

HMAC can be executed very efficiently on parallel hardware. Raising iterations forces attackers to do more work but applies minimal memory pressure. **Argon2id** and **scrypt** add memory cost, which is generally beneficial when adversaries can test many candidates in parallel.

For new systems without regulatory or library constraints, **Argon2id is typically the preferred choice for password hashing**. Where PBKDF2 is required, tune parameters carefully and pair with layered online authentication controls.

## 9. How does PBKDF2 relate to KMS/HSM, pepper, and envelope encryption?

PBKDF2 handles **password/passphrase inputs**. KMS/HSM systems typically manage **high-entropy cryptographic keys**, usage policies, and signing/decryption/key-wrapping operations. The two complement each other and **do not replace each other**.

### 9.1. Pepper in password hashing

**Pepper** is an additional secret (distinct from salt) stored outside the verifier database, e.g., in a secrets manager or KMS/HSM where appropriate. Designs may apply a keyed MAC step or vetted scheme to incorporate that secret, but must define purpose, compatibility, and rotation capability clearly.

| Property | PBKDF2 salt | Pepper |
| --- | --- | --- |
| Secret? | No | Yes |
| Store alongside verifier? | Yes | No |
| Unique per account? | Usually yes | Usually managed per application/security domain |
| Resists shared hash tables? | Yes | Can raise cost when only the DB leaks |
| Who authorizes access? | Authentication data store | IAM/KMS/secret store depending on architecture |

**Pepper does not replace salt, iterations, strong passphrases, or rate limiting.** If a KMS/HSM exposes an HMAC API, a pepper architecture can keep the raw pepper inside the protected boundary depending on the vendor. Never assume every KMS natively supports PBKDF2/Argon2id.

### 9.2. Password-derived keys and DEK/KEK

Sensitive data storage systems commonly generate a random **DEK (Data Encryption Key)**, encrypt data with AES-GCM, and use a KMS-managed **KEK (Key Encryption Key)** to wrap the DEK. This is **envelope encryption**.

In a passphrase-encrypted file application, PBKDF2 can derive a **password-derived KEK** to wrap a random DEK. This allows **changing the passphrase by rewrapping the DEK** without necessarily re-encrypting the entire file, provided the format and protocol are designed properly. However, **a weak password still permits offline guessing against the wrapped DEK**; using a random DEK does not fix that.

~~~mermaid
flowchart LR
    P[Passphrase] --> KDF[PBKDF2 + salt + iterations]
    KDF --> PKEK[Password-derived wrapping key]
    DEK[Random DEK] --> AEAD[AEAD encrypts content]
    AEAD --> CT[(Ciphertext + tag)]
    DEK --> Wrap[Approved AEAD/key wrap]
    PKEK --> Wrap
    Wrap --> WDEK[(Wrapped DEK + KDF metadata)]
    IAM[Permissions, audit, and recovery policy] --> CT
    IAM --> WDEK
~~~

**Never write plaintext AES keys/DEKs to logs, application databases, or emails.** When using KMS, verify permissions for `Encrypt/Decrypt/GenerateDataKey/Sign` per supported APIs, separate key-administration rights from key-usage rights, and audit sensitive operations.

## 10. PBKDF2 lifecycle, rotation, and migration

PBKDF2 touches both password protection and key lifecycles, though each use case upgrades differently.

### 10.1. Upgrading password verifiers

When legacy `iterations` are no longer strong enough or when migrating from PBKDF2 to Argon2id:

1. Retain the ability to **read metadata and verify legacy records** on a controlled code path.
2. When a user logs in successfully, use the **newly supplied** password to compute a new verifier with a fresh salt and new parameters.
3. Atomically update the record, clear temporary material as runtime permits, and audit the outcome.
4. For long-inactive accounts or during breach response, enforce a **password reset** per policy.
5. Once no dependencies remain, retire the legacy algorithm from the verification flow.

**You generally cannot upgrade old verifiers without knowing the original password**: you cannot reverse an old DK back into the password to compute PBKDF2 with a new salt. Never simply increment the `iterations` column in the database and pretend the hash is stronger.

### 10.2. Changing the password of an encrypted file

If the password directly derives the DEK in a simple model, changing the password requires **decrypting and re-encrypting the data** under the new key. If the design uses a separate random DEK and a PBKDF2-derived key to **wrap the DEK**, you can **rewrap** using the key derived from the new password whenever you still have access to the DEK.

Persist the **KDF version, PRF, salt, iterations, dkLen, and wrapping mechanism** in authenticated metadata; test restoring old backups before disabling legacy code paths. If the passphrase is lost with no recovery path, there is no technique to "invert PBKDF2" to recover the secret.

### 10.3. When the database or pepper is compromised

- **Verifier and salt leaked:** adversaries can guess passwords offline; assess password strength, parameters, account scope, abuse detection, and reset policy.
- **Pepper leaked:** evaluate the pepper scheme, legacy verifier validation, secret migration plan, and incident notification; do not just rename a key alias.
- **Passphrase-encrypted files leaked:** attackers can guess passphrases offline; address weak-password risks and already-exfiltrated ciphertext copies.
- **DEK/KEK leaked:** increasing PBKDF2 rounds alone is insufficient; revoke access, rotate keys, and re-encrypt/rewrap per compromise scope.

Every policy change should record **who approved it, configuration version, affected software/data, rollout schedule, and backup verification results**.

## 11. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a single `SHA-256(password)` instead of PBKDF2 | Fast offline password guessing | Use dedicated password hashing with appropriate salt/cost |
| Using a fixed salt or username as salt | Same passwords yield identical outputs; vulnerable to precomputed tables | Unique random salt per record via CSPRNG |
| Thinking PBKDF2 turns a weak password into an unguessable 256-bit key | Misjudges source entropy | Require strong passphrases and layered defenses |
| Confusing iteration count with cryptoperiod | Keys persist or are used for improper lifetimes | Manage key lifecycle separately from KDF parameters |
| Using one DK as both verifier and AES key | Compromising the verifier exposes the data key | Separate purposes, contexts/salts, and key material |
| Not recording PRF, iterations, salt, and dkLen | Cannot verify/decrypt after upgrades | Store versioned format metadata |
| Accepting huge round counts from untrusted records/files | CPU DoS | Bound parameters before running the KDF |
| Treating a KDF as an encryption algorithm | No confidentiality/tag | Pair with AEAD and manage nonces/AAD |
| Reusing AES-GCM nonces under the same DK | Can break confidentiality and authenticity | Guarantee `(key, nonce)` uniqueness, control counters/rotation |
| Using a password hash as an HMAC or JWT signing key | Single secret misused across domains; widens blast radius | Use distinct random secret keys managed by KMS/HSM |
| Changing iterations without rehashing | Users locked out of accounts | Rehash from valid password or reset |
| Not rate-limiting login attempts | Online brute force and DoS | Rate limiting, MFA, anomaly detection |
| Arbitrarily changing Unicode normalization on upgrade | Same user password no longer yields the same DK | Lock down encoding/normalization policy and test migration |
| Logging passwords, DKs, or pepper | Secrets leaked outside primary store | Block sensitive logging, control dumps/traces |

## 12. Real-world scenario: system handling both user auth and encrypted backups

A document management platform has two requirements:

1. Users **log in with a password**.
2. Users can **export backups protected by a dedicated passphrase**.

Even if both features use PBKDF2, they remain **two distinct security domains**.

**For login:** the system stores a `PBKDF2-HMAC-SHA256` verifier with a unique salt and current parameters. When a user submits a password over TLS, the server recomputes and compares, checks MFA/account status, and issues a session if permitted. Never use the stored verifier as a secret key to encrypt data.

**For backups:** the application generates a fresh salt per file, derives a key from the **backup passphrase** (recommended to differ from the login password), and encrypts the file with AES-GCM using a unique nonce. Metadata specifies format version, PRF, iterations, salt, and nonce for restoration. If the passphrase is lost, a recovery plan must be established in advance.

**For server-stored application data:** random DEKs can be wrapped by a KEK in KMS/HSM; decryption of every record need not depend on a user password. When a user account is disabled, the system can still adhere to business data retention/recovery policies without exposing original passwords.

**If the verifier database leaks:** raising iterations for new records and gradually migrating existing users to stronger verifiers only mitigates **future risk**. Previously stolen verifiers remain exposed to offline attack; perform impact analysis and execute incident response.

**If encrypted backups are stolen:** adversaries can use the salt and ciphertext to test passphrases offline. Authenticated AES-GCM does not hide whether a guessed passphrase is right or wrong from an attacker holding the data; the KDF only increases the cost per candidate.

## 13. PBKDF2 implementation checklist

- [ ] Determined whether PBKDF2 is generating a **password verifier** or an **encryption key**?
- [ ] PRF explicitly specified (e.g., HMAC-SHA-256), and DK length in the right bit/byte units?
- [ ] Generating a **unique random salt** via CSPRNG for every necessary record/file?
- [ ] Persisting format version, salt, iterations, PRF, and dkLen sufficient for historical verification/decryption?
- [ ] Iterations chosen per current policy and benchmarked under peak load?
- [ ] Upper bounds enforced on rounds and input size to prevent KDF DoS?
- [ ] Not substituting PBKDF2 for AES-GCM/ChaCha20-Poly1305 or reusing DK across multiple purposes?
- [ ] With AES-GCM, unique nonces per key; metadata/AAD protected and verified?
- [ ] Passwords never logged; passwords/copies/derived keys cleared promptly within runtime limits?
- [ ] Unicode policy defined and tested across JDK/provider/library versions?
- [ ] Login flow has rate limiting, anti-enumeration, and MFA/passkeys where required?
- [ ] Path in place for rehash-on-login, algorithm upgrades, or password resets?
- [ ] If pepper is used, stored outside the database with proper IAM/KMS/rotation/auditing?
- [ ] DEKs/KEKs and HMAC/signing keys kept separate from password verifiers?
- [ ] Tested decrypting legacy backups, restoring across rotations, and responding to password/key compromises?

## 14. Self-check questions

**1. Is PBKDF2 an encryption algorithm?**  
No. PBKDF2 is a password-based KDF; encrypting data requires an algorithm such as AES-GCM with an appropriate key, nonce, and AAD.

**2. Why does PBKDF2 need a salt if salt is not secret?**  
Salt differentiates records, prevents shared precomputed hash tables, and makes it harder to detect when multiple users share the same password. It does not by itself prevent per-record guessing.

**3. Are higher iteration counts always better?**  
Not simply. Increasing iterations slows offline guessing but also increases verification latency and CPU DoS risk. Choose based on policy, load, and benchmarks.

**4. If PBKDF2 outputs 32 bytes, can the input password be considered as strong as an AES-256 key?**  
No. Guess resistance of the derived key remains bounded by the password's entropy and offline guessing feasibility, even with a 256-bit output.

**5. How does PBKDF2 differ from HKDF?**  
PBKDF2 is built for low-entropy passwords with tunable iteration cost; HKDF typically derives keys from high-entropy keying material to separate contexts/keys.

**6. When upgrading from 600,000 to a higher round count, can you just edit the `iterations` column in the DB?**  
No. You must recompute the verifier from a valid candidate password and a fresh salt/parameters, usually upon a valid login.

**7. Why shouldn't the same PBKDF2 output serve as both password verifier and AES key?**  
Because the verifier is stored where it might leak; if it is also the raw AES key, anyone obtaining the verifier can decrypt data. Separate keys by purpose.

**8. Does PBKDF2 protect against powerful GPU rigs as well as Argon2id?**  
No. PBKDF2 mainly increases compute cost; it is not memory-hard like Argon2id. Choose based on available libraries, risk, and compliance requirements.

## Takeaways

**PBKDF2 is a password-based key derivation function that uses a salt and PRF iterations (commonly HMAC-SHA-256) to raise the cost of guessing each password.** PBKDF2 can generate a **password verifier** or a **passphrase-based encryption key**, but it does not encrypt data by itself, does not create entropy, and does not replace key management. A secure design requires **unique salts, stored and bounded parameters, purpose separation, proper AEAD usage, access control, pepper protection if used, rehash/rotation strategies, and recoverability**. Where appropriate, consider **Argon2id** for new password hashing, and use **KMS/HSM and envelope encryption** to manage high-entropy DEKs/KEKs in data protection systems.
