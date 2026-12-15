# Never use a password directly as an encryption key

## 1. The problem: a password is not an AES key

Suppose a Java application lets a user set the password **"MyInvoice2026!"** and uses that exact string as the key to encrypt records. A developer might try UTF-8-encoding the string, padding it to 32 bytes, and invoking AES-256:

~~~java
// WRONG: Illustrates an anti-pattern only; do not use.
byte[] keyBytes = Arrays.copyOf(
    password.getBytes(StandardCharsets.UTF_8), 32);
SecretKeySpec key = new SecretKeySpec(keyBytes, "AES");
~~~

The code may run if it supplies the byte count the API expects. Yet **a 256-bit key on paper does not equal 256 bits of entropy**. Human-chosen passwords are constrained by vocabulary, habits, password rules, and guessable details. An attacker obtaining the ciphertext can test candidate passwords to recover the right key.

Variants that look slightly better yet remain fundamentally flawed include:

~~~text
AESKey = password.getBytes(UTF_8)
AESKey = padWithZeros(password, 32)
AESKey = truncate(password, 32)
AESKey = SHA256(password)
AESKey = SHA256(password + "constant-salt")
AESKey = MD5(password) || MD5(password)
~~~

None of these **turn a guessable password into a strong random key**. A fast hash like SHA-256 even lets attackers evaluate vast candidate lists rapidly in offline attacks. Padding or truncating bytes also creates structured keys, lacks uniformity, and leaves no rotation plan.

**Lesson principle:** **never use a password directly as an encryption key**. When the use case genuinely relies on a password (e.g., user-encrypted local files), use a **password-based KDF** built for passwords, a unique **salt**, and **authenticated encryption (AEAD)**. For enterprise data with KMS/HSM, it is usually better to **generate a random DEK** to encrypt data and **wrap the DEK with a properly managed KEK**.

### Learning objectives

After this lesson, you can:

1. Explain the differences between **password**, **entropy**, **raw encryption key**, **password-derived key**, **DEK**, and **KEK**.
2. Understand why **`SHA-256(password)`**, constant salting, and password padding are unsafe key-derivation approaches for users.
3. Choose **Argon2id, scrypt, or PBKDF2-HMAC-SHA256** when a password must participate in key derivation.
4. Design the **password → KDF → KEK → wrapped DEK → AEAD ciphertext** model along with salt/nonce/tag and metadata.
5. Distinguish **passphrase-based data encryption** from **login password verification**.
6. Implement a Java 17 example using PBKDF2 and AES-GCM while recognizing its boundaries.
7. Manage password changes, rotation/re-encryption, recovery, revocation, and auditing in a key management system.

## 2. How do passwords differ from cryptographic keys?

### 2.1. Entropy, not string length, determines unpredictability

**Entropy** in cryptographic keys reflects the secret source's unpredictability to an attacker. An AES-256 key generated via a **cryptographically secure random number generator (CSPRNG)** targets unpredictability across a 256-bit key space. A password remembered and typed by a user follows a distribution far from uniform randomness.

| Criterion | Password / passphrase | Random symmetric key |
| --- | --- | --- |
| Source | Human-chosen or password-manager-generated | CSPRNG/KMS/HSM |
| Typical purpose | Proving access rights, unlocking user-controlled files | Protecting data/MAC/key wrapping |
| Vulnerable to guessing? | Possible, especially reused or patterned passwords | Infeasible if sufficiently strong, properly generated, and unleaked |
| Representation | Unicode characters / bytes requiring explicit encoding | Key bytes per algorithm specification |
| Lifecycle | Set/changed/recovered by user, may be forgotten | Managed key ID/version, cryptoperiod, rotation, revocation |
| Compromise impact | May affect multiple services if reused | Scoped to affected data and key usage |

A long, randomly generated passphrase from a trusted source can be much stronger than a made-up password. Even then, **encryption APIs still require proper key-type inputs and parameter-management protocols**; never feed a raw character string straight into AES merely because the passphrase looks complex.

### 2.2. Hashing does not create new entropy

Suppose a password has only around \(2^{30}\) practical possibilities in the attacker's model. SHA-256 outputs 256 bits, yet an attacker can still hash candidate passwords to test them. Digest length **does not expand the secret guessing space to \(2^{256}\)**.

~~~text
guessable password ──SHA-256──> 256-bit string
   30 bits entropy               still bounded by 30-bit input

guessable password ──password-based KDF──> 256-bit string
   30 bits entropy                          adds no secret entropy,
                                            but raises per-guess cost
~~~

**Password-based KDFs make offline attacks costlier**, without turning a weak password into a random 256-bit key. You still need strong passwords/passphrases, least-privilege permissions, data protection, and recovery planning.

### 2.3. How do attackers check candidate passwords?

When a file uses **AEAD** such as AES-GCM, decryption validates an **authentication tag**. For each candidate password, an attacker can:

1. Read the salt and KDF parameters, which are typically stored publicly.
2. Derive a candidate key.
3. Attempt to open the ciphertext using the stored nonce, AAD, and tag.
4. If tag verification succeeds, the password is likely right; if it fails, try the next candidate.

This is **offline password guessing**: the attacker holds a copy of the data and does not query the server per attempt. API rate limits or account lockouts **do not directly throttle offline guessing speed**. Slow/memory-costly KDFs carry the primary weight here.

## 3. Common anti-patterns

### 3.1. Converting password to bytes and using immediately

~~~java
// WRONG: variable password lengths, insufficient key entropy,
// encoding and padding do not constitute a KDF.
byte[] key = password.getBytes(StandardCharsets.UTF_8);
Cipher cipher = Cipher.getInstance("AES/ECB/PKCS5Padding");
~~~

That snippet also uses **AES-ECB**, a mode unsuitable for business data because it leaks structure and lacks authentication. Two independent bugs:

- **Broken key derivation:** a password is not a valid encryption key.
- **Broken encryption mode:** ECB does not provide authenticated encryption.

Swapping ECB for GCM **still fails to fix it** if the key still comes directly from the password.

### 3.2. `SHA-256(password)` as an AES-256 key

~~~java
// WRONG for password-based encryption.
byte[] derived = MessageDigest.getInstance("SHA-256")
    .digest(password.getBytes(StandardCharsets.UTF_8));
SecretKeySpec key = new SecretKeySpec(derived, "AES");
~~~

This is a fast hash lacking **proper per-file/per-user salts** and lacking any cost mechanism to slow guessing. Adding a constant string like `"my-app-salt"` before a single SHA-256 call still does not match **PBKDF2, scrypt, or Argon2id**.

### 3.3. Hand-rolled hash loops instead of a standard password-based KDF

Some designs loop SHA-256 a few thousand times or append timestamps. Such constructions are hard to analyze, lack standardized parameter conventions, and easily fall prey to domain-separation, encoding, downgrade, or cost bugs. **Never invent custom KDFs** when analyzed, library-supported options exist.

### 3.4. Sharing one password across all tenants

If an entire system relies on a shared config password to encrypt every invoice, leaking one password compromises every tenant and every related backup. Rotation forces decrypting and re-encrypting massive datasets and blocks per-service access separation.

Even with properly configured PBKDF2, **a single shared root secret** remains a concentrated point of failure. For enterprise systems, consider **per-object/group random DEKs and KEKs separated by environment, service, or tenant**.

### 3.5. Using a password verifier as an encryption key

Systems store **login password hashes/verifiers** to authenticate users. Never take that verifier value as an AES key for business data. If the verifier database leaks, an attacker already possesses the encryption key material **without needing to guess the original password**.

**Password authentication** and **data encryption** are independent purpose domains; keep their keys and management flows strictly separate.

## 4. The right choice: password-based key derivation functions

A **password-based KDF** takes a password, salt, and cost parameters, returning output within a carefully designed scheme that raises the cost of testing candidate passwords. Distinguish this from **HKDF**, meant for high-entropy cryptographic secret material.

| KDF | Key properties | When to use |
| --- | --- | --- |
| **Argon2id** | Memory-hard, tunable memory/time/parallelism; built for passwords | Preferred choice for new password hashing and password-based key derivation when libraries/policies permit |
| **scrypt** | Configurable CPU and memory costs | When well-supported by ecosystem and a memory-hard password KDF is needed |
| **PBKDF2-HMAC-SHA256** | Iterated HMAC; broad compatibility, built into Java JCA | Compatibility/compliance mandates or Java environments lacking Argon2id libraries |
| **HKDF-SHA256** | Fast Extract/Expand KDF supporting context/domain separation | For strong IKM like authenticated key-agreement shared secrets or random root keys; **never substitutes for password-based KDFs on weak passwords** |
| **`SHA-256(password)`** | Fast hash not designed to deter password guessing | **Never use** to derive encryption keys directly from passwords |

### 4.1. What is salt for?

**Salt** normally consists of **non-secret** bytes generated per algorithm rules; for password-based encryption, generate a **unique random salt for every file or object**.

~~~text
Password P + Salt A + parameters ──KDF──> Key A
Password P + Salt B + parameters ──KDF──> Key B

Salt A != Salt B ⇒ outputs normally differ
~~~

Benefits:

- Two files encrypted with the same password do not automatically share the same password-derived key if salts differ.
- Precomputed password-guessing tables built for one salt cannot be reused directly against another.
- Helps differentiate versions/objects in metadata and recovery flows.

**Salt is not secret.** Storing salt in the ciphertext header is normal. If an attacker knows the right password, they can read the public salt to derive the key as well. **Salt never replaces strong passwords or adequate KDF cost.**

### 4.2. Iterations, memory cost, and parallelism

- **PBKDF2:** select iteration count per policy and benchmarks. Too few rounds make guessing fast; too many can cause latency spikes or DoS.
- **Argon2id:** tune memory cost, time cost, and parallelism to target servers/devices and the threat model.
- **scrypt:** exposes CPU/memory parameters; validate bounds and profiles during verification.
- **Output length:** generate enough bytes for the target cipher, e.g., 32 bytes for AES-256, though **this never implies 256 bits of input entropy**.

Parameters should be **stored alongside the ciphertext** (excluding secrets), **versioned**, **bounded to acceptable ranges**, and updated per policy. Never trust cost parameters from an untrusted header without bounding resource allocation.

### 4.3. Password encoding is part of the protocol

Passwords can include Unicode, Vietnamese diacritics, emojis, or characters with multiple representations. Two sides producing different byte sequences derive different keys. Standardize:

- Whether APIs accept **`char[]`**, bytes, or strings, and exact charset/normalization rules.
- Salt as **random bytes**, not arbitrary text.
- Explicit password-handling rules across KDF versions and libraries.
- Legacy compatibility policies when changing encoding standards.

Never silently "normalize" passwords during decryption if earlier versions used different rules without a migration plan.

## 5. Simple architecture: password → KDF → AES-GCM

For **passphrase-based personal file encryption**, a sound baseline model is:

~~~mermaid
flowchart TD
    P["Password/passphrase"] --> KDF["Password-based KDF: Argon2id / scrypt / PBKDF2"]
    S["Random salt + cost + version"] --> KDF
    KDF --> K["Encryption key"]
    K --> E["AEAD Encrypt: AES-GCM"]
    D["Plaintext"] --> E
    N["Unique nonce per key"] --> E
    A["AAD: format + object ID"] --> E
    E --> C["Ciphertext + authentication tag"]
    C --> F["Encrypted file"]
    S --> F
    N --> F
~~~

When opening the file, the recipient uses the **same password**, salt, KDF algorithm, and parameters to derive the **same encryption key**, then supplies nonce, ciphertext, tag, and AAD to decrypt. If the password is wrong or the ciphertext was modified, AEAD verification must fail.

**Note three limitations:**

1. Weak passwords remain exposed to offline guessing against the ciphertext.
2. Changing passwords here normally **requires decrypting and re-encrypting the data**, unless the design stores an independent data key.
3. Losing the password can make data **unrecoverable** if no recovery mechanism exists.

For applications managing many files or long-lived data, **separating DEKs and KEKs** is usually far cleaner and safer operationally.

## 6. Preferred architecture for long-lived data: random DEK + derived KEK

**Envelope encryption** separates the content encryption key **DEK (Data Encryption Key)** from the DEK-protecting key **KEK (Key Encryption Key)**.

When a user unlocks a file with a passphrase:

1. Generate a **random DEK** with appropriate entropy, e.g., 32 bytes for AES-256.
2. Encrypt the file using the DEK, **AES-GCM**, and a proper nonce.
3. Generate a random salt and run a **password-based KDF** to derive a **password-derived KEK**.
4. Use **authenticated key wrapping** (e.g., AES-KW/KWP, or AES-GCM with proper nonce and AAD) to wrap the DEK under the KEK.
5. Persist **wrapped DEK, salt, KDF version/parameters, wrap nonce/tag, data nonce/tag, format version, and required metadata** alongside the ciphertext.
6. When opening the file, re-derive the KEK from the password, **unwrap the DEK**, and use the DEK to decrypt the content.

~~~mermaid
flowchart TD
    PW["Password"] --> F["Password KDF + salt + cost"]
    F --> KEK["Password-derived KEK"]
    RNG["CSPRNG"] --> DEK["Random DEK"]
    KEK --> W["Authenticated key wrapping"]
    DEK --> W
    W --> WD["Wrapped DEK"]
    DEK --> G["AES-GCM data encryption"]
    TXT["Plaintext"] --> G
    G --> CT["Ciphertext + data nonce/tag"]
    WD --> STORE["Encrypted package"]
    CT --> STORE
    META["KDF algorithm/version/salt + wrap metadata"] --> STORE
~~~

### 6.1. Why is separating DEK and KEK helpful?

| Need | Direct password-derived DEK | Random DEK + password-derived KEK |
| --- | --- | --- |
| Password change | Usually requires re-encrypting content | Often only needs **unwrap then rewrap the same DEK** with new password's KEK |
| Multiple authorized users | Hard to share when one key ties to one password | Can store **multiple wrapped copies of the same DEK** for distinct access keys |
| Large payloads | Every password change processes the entire payload | Rewrapping handles only the short DEK |
| Data key rotation | Tightly coupled to password changes | Can rotate DEKs independently per policy |
| Lost or leaked password | Affected data/keys compromised | **Still impacted** if attacker unwraps DEK; wrapping tiers do not eliminate brute force |

**Crucial note:** a password-derived KEK is still bounded by **password strength and KDF cost**, not automatically equivalent to a random KMS KEK. Separating tiers simplifies management and rotation, yet **cannot rescue data already decrypted by an attacker**.

### 6.2. What if KMS/HSM is available?

In backend systems, you generally do not want administrators typing passwords to derive keys for an entire database. A better option is:

~~~text
KMS/HSM holds non-exportable KEK
          |
          | GenerateDataKey / Wrap / Unwrap per IAM
          v
Random DEK -> AES-GCM over data
          |
          v
Ciphertext + wrapped DEK + key ID/version + nonce/tag
~~~

KMS/HSM delivers **access governance, rotation, auditing, and KEK isolation** that a standalone password-based KDF lacks. Still, a principal with overly broad Decrypt/Unwrap privileges remains dangerous even when the KEK is non-exportable; scope IAM by workload, tenant, and business operation.

**Keep distinct:**

- Password-based KDF derives a **KEK from a password** when the use case requires a user-supplied passphrase.
- A **KMS KEK** is typically a strong secret key managed by a key service, independent of user passwords.
- A **random DEK** protects data; multi-party access can wrap that DEK under multiple individually authorized KEKs.

## 7. Salt, nonce, AAD, tag, and metadata must travel with ciphertext

When designing an encrypted package format, never store ciphertext alone.

| Field | Example role | Secret? | Crucial note |
| --- | --- | --- | --- |
| **formatVersion** | Selects how to parse the package | No | Never silently accept banned legacy algorithms/formats |
| **kdfAlgorithm** | Argon2id, scrypt, or PBKDF2-HMAC-SHA256 | No | Name/version must appear on an allowlist |
| **kdfParameters** | Iterations, memory/time, output length | No | Bound resources and support migration |
| **salt** | Derives KEK from password | No | Randomly generated per object; stored for re-derivation |
| **wrappedDek** | DEK wrapped under KEK | Needs no separate secrecy if wrapped properly | Must include authentication/integrity |
| **wrapNonce/tag** | AES-GCM parameters for wrapping the DEK | No | Never reuse nonce with the same KEK |
| **dataNonce/tag** | AEAD parameters for data encryption | No | Never reuse nonce with the same DEK |
| **AAD/context** | Object ID, tenant, purpose, schema | Usually no | Consistent bytes; take expected context from trusted source |
| **ciphertext** | Encrypted content | Safe outside trust boundaries | Never consume plaintext if tag verification fails |
| **key ID/version** | Selects right key tier/version | Usually no | Never let attackers choose arbitrary keys/trust roots |

Illustrative structure:

~~~json
{
  "formatVersion": 1,
  "objectId": "invoice-154",
  "kdf": "PBKDF2WithHmacSHA256",
  "iterations": 600000,
  "saltBase64": "<random salt>",
  "wrapAlgorithm": "AES-256-GCM",
  "wrapNonceBase64": "<unique wrap nonce>",
  "wrappedDekAndTagBase64": "<authenticated encrypted DEK>",
  "dataAlgorithm": "AES-256-GCM",
  "dataNonceBase64": "<unique data nonce>",
  "ciphertextAndTagBase64": "<encrypted invoice>"
}
~~~

Bracketed strings are illustrative placeholders, **not real encrypted data**. Persisted packages can expose salt and nonces publicly. **Never store passwords, plaintext KEKs, or plaintext DEKs** inside the package.

### 7.1. AES-GCM requires non-repeating nonces per key

With AES-GCM, **reusing a nonce under the same key** can destroy both confidentiality and integrity. 96-bit nonces are standard. When using random nonces, assess encryption volume under one key and collision probability; for strict guarantees, use a stateful unique-nonce strategy.

In the two-tier model above:

- **DEK** protects the payload and requires proper **data nonces**.
- **KEK** protects the DEK and requires proper **wrap nonces** if AES-GCM handles wrapping.
- When changing passwords and deriving a **new KEK**, generate a **fresh salt and wrap nonce**.
- When **rewrapping** the same DEK, **data ciphertext and data nonce can remain unchanged**.

Never enforce `salt = nonce` arbitrarily and assume both fields follow the same rules. Salt serves the KDF; nonce serves AEAD.

### 7.2. AAD binds ciphertext to purpose and resource

**Additional Authenticated Data (AAD)** is metadata that is **authenticated but not encrypted**. You can bind:

~~~text
AAD for wrapped DEK = Encode("myapp/v1", "wrap-dek", objectId)
AAD for ciphertext  = Encode("myapp/v1", "encrypt-data", objectId)
~~~

On decryption, expected `objectId` must come from the **identified and authorized resource**. If an application trusts an `objectId` read straight from an untrusted package, an attacker can relocate **the entire ciphertext + metadata package** elsewhere and still pass tag verification in that context.

AAD encoding must be **byte-exact**, unambiguous, and versioned: length prefixes, types, charset, and field order. If encryptor and decryptor construct different AAD bytes, tag verification fails even with the right password.

### 7.3. Enforce verify-before-use ordering

Never return plaintext to UIs, persist it, or trigger business logic on data that **has not yet been authenticated**. Some streaming APIs emit plaintext chunks before validating the final tag; callers must defer acting on plaintext until **AEAD authentication succeeds**.

**Never fall back to dropping the tag, dropping AAD, or using AES-ECB/CBC** just to open an old file when a password fails. That creates an exploitable downgrade path.

## 8. Java 17 example: password KDF → KEK → wrap DEK → AES-GCM encryption

This example is an **educational engineering model** using standard Java 17 APIs:

- **PBKDF2WithHmacSHA256** derives a 256-bit KEK from password + salt + iterations.
- **SecureRandom** generates a 256-bit DEK, salt, and nonces.
- **AES/GCM/NoPadding** runs once to **wrap the DEK** (authenticated encryption for short keying material) and separately to **encrypt plaintext with the DEK**.
- Distinct **AAD** per purpose avoids mixing the wrap tier with the data tier.
- **Password changes** unwrap/rewrap only the DEK while leaving data ciphertext untouched.

**Important limitations:** in production, evaluate **Argon2id or scrypt** via a maintained library where policy allows, or manage KEKs in KMS/HSM. AES-GCM wrapping requires strict nonce/tag handling; **AES-KW/AES-KWP** or KMS key-wrap APIs may suit better. The example omits full file persistence, IAM, account policy, retries, and backups.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public final class PasswordEnvelopeDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private static final int FORMAT_VERSION = 1;
    private static final int SALT_BYTES = 16;
    private static final int NONCE_BYTES = 12;
    private static final int AES_KEY_BYTES = 32;
    private static final int GCM_TAG_BITS = 128;
    // Illustrative; requires benchmarking and policy for real deployment.
    private static final int ITERATIONS = 600_000;
    private static final int MAX_ACCEPTED_ITERATIONS = 2_000_000;

    public record Envelope(
            int formatVersion,
            int iterations,
            String objectId,
            byte[] salt,
            byte[] wrapNonce,
            byte[] wrappedDekAndTag,
            byte[] dataNonce,
            byte[] ciphertextAndTag) {}

    // Applies only to PBKDF2WithHmacSHA256 in this demo.
    private static byte[] deriveKek(
            char[] password, byte[] salt, int iterations) throws Exception {
        if (salt == null || salt.length != SALT_BYTES
                || iterations < 1
                || iterations > MAX_ACCEPTED_ITERATIONS) {
            throw new IllegalArgumentException("Unsupported KDF parameters");
        }

        PBEKeySpec spec = new PBEKeySpec(
            password, salt, iterations, AES_KEY_BYTES * 8);
        try {
            SecretKeyFactory kdf = SecretKeyFactory.getInstance(
                "PBKDF2WithHmacSHA256");
            return kdf.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private static byte[] randomBytes(int size) {
        byte[] result = new byte[size];
        RNG.nextBytes(result);
        return result;
    }

    private static byte[] aad(String purpose, String objectId) {
        try {
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(buffer);

            putString(out, "password-envelope-demo/v1");
            out.writeInt(FORMAT_VERSION);
            putString(out, purpose);
            putString(out, objectId);
            out.flush();
            return buffer.toByteArray();
        } catch (IOException e) {
            throw new IllegalStateException("AAD encoding failed", e);
        }
    }

    private static void putString(DataOutputStream out, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length); // Length prefix is UTF-8 byte count.
        out.write(bytes);
    }

    private static byte[] gcm(
            int mode,
            byte[] rawKey,
            byte[] nonce,
            byte[] data,
            byte[] aad) throws Exception {
        if (rawKey.length != AES_KEY_BYTES
                || nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid key/nonce length");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(mode, new SecretKeySpec(rawKey, "AES"),
            new GCMParameterSpec(GCM_TAG_BITS, nonce));
        cipher.updateAAD(aad); // AAD must be supplied before payload data.
        return cipher.doFinal(data);
    }

    // Encrypt content with a random DEK; KDF-derived KEK wraps only DEK.
    public static Envelope encrypt(
            char[] password, String trustedObjectId, byte[] plaintext)
            throws Exception {

        byte[] salt = randomBytes(SALT_BYTES);
        byte[] wrapNonce = randomBytes(NONCE_BYTES);
        byte[] dataNonce = randomBytes(NONCE_BYTES);
        byte[] dek = randomBytes(AES_KEY_BYTES);
        byte[] kek = null;

        try {
            kek = deriveKek(password, salt, ITERATIONS);

            byte[] ciphertextAndTag = gcm(Cipher.ENCRYPT_MODE,
                dek, dataNonce, plaintext,
                aad("encrypt-data", trustedObjectId));

            byte[] wrappedDekAndTag = gcm(Cipher.ENCRYPT_MODE,
                kek, wrapNonce, dek,
                aad("wrap-dek", trustedObjectId));

            return new Envelope(
                FORMAT_VERSION, ITERATIONS, trustedObjectId,
                salt, wrapNonce, wrappedDekAndTag,
                dataNonce, ciphertextAndTag);
        } finally {
            Arrays.fill(dek, (byte) 0);
            if (kek != null) Arrays.fill(kek, (byte) 0);
        }
    }

    private static byte[] unwrapDek(
            char[] password, Envelope stored, String expectedObjectId)
            throws Exception {

        if (stored.formatVersion() != FORMAT_VERSION
                || !stored.objectId().equals(expectedObjectId)) {
            throw new IllegalArgumentException("Format/context mismatch");
        }

        byte[] kek = deriveKek(
            password, stored.salt(), stored.iterations());
        try {
            byte[] dek = gcm(Cipher.DECRYPT_MODE, kek,
                stored.wrapNonce(), stored.wrappedDekAndTag(),
                aad("wrap-dek", expectedObjectId));

            if (dek.length != AES_KEY_BYTES) {
                Arrays.fill(dek, (byte) 0);
                throw new IllegalArgumentException("Invalid DEK size");
            }
            return dek;
        } finally {
            Arrays.fill(kek, (byte) 0);
        }
    }

    public static byte[] decrypt(
            char[] password, Envelope stored, String expectedObjectId)
            throws Exception {
        // Production: verify identity and resource permissions beforehand.
        byte[] dek = unwrapDek(password, stored, expectedObjectId);
        try {
            return gcm(Cipher.DECRYPT_MODE, dek,
                stored.dataNonce(), stored.ciphertextAndTag(),
                aad("encrypt-data", expectedObjectId));
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    // Password change: keep DEK and data ciphertext unchanged;
    // generate only a new KEK and new DEK wrapper.
    public static Envelope rewrapPassword(
            char[] oldPassword, char[] newPassword,
            Envelope stored, String expectedObjectId) throws Exception {

        byte[] dek = unwrapDek(oldPassword, stored, expectedObjectId);
        byte[] freshSalt = randomBytes(SALT_BYTES);
        byte[] freshWrapNonce = randomBytes(NONCE_BYTES);
        byte[] newKek = null;

        try {
            newKek = deriveKek(newPassword, freshSalt, ITERATIONS);
            byte[] freshWrappedDek = gcm(Cipher.ENCRYPT_MODE, newKek,
                freshWrapNonce, dek, aad("wrap-dek", expectedObjectId));

            return new Envelope(FORMAT_VERSION, ITERATIONS, expectedObjectId,
                freshSalt, freshWrapNonce, freshWrappedDek,
                stored.dataNonce(), stored.ciphertextAndTag());
        } finally {
            Arrays.fill(dek, (byte) 0);
            if (newKek != null) Arrays.fill(newKek, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        char[] oldPassword = "demo-old-passphrase-only".toCharArray();
        char[] newPassword = "demo-new-passphrase-only".toCharArray();
        byte[] data = "invoice=154;amount=250000"
            .getBytes(StandardCharsets.UTF_8);
        try {
            Envelope original = encrypt(
                oldPassword, "invoice-154", data);
            byte[] decrypted = decrypt(
                oldPassword, original, "invoice-154");
            System.out.println("Initial decrypt works: "
                + Arrays.equals(data, decrypted));

            Envelope rotated = rewrapPassword(
                oldPassword, newPassword, original, "invoice-154");
            byte[] reopened = decrypt(
                newPassword, rotated, "invoice-154");
            System.out.println("New password decrypts: "
                + Arrays.equals(data, reopened));

            System.out.println("Data ciphertext unchanged by rewrap: "
                + Arrays.equals(original.ciphertextAndTag(),
                                rotated.ciphertextAndTag()));

            // Never log sensitive passwords/DEKs/KEKs/ciphertexts.
        } finally {
            Arrays.fill(oldPassword, '\0');
            Arrays.fill(newPassword, '\0');
        }
    }
}
~~~

Expected output:

~~~text
Initial decrypt works: true
New password decrypts: true
Data ciphertext unchanged by rewrap: true
~~~

### 8.1. Reading the code across two key tiers

**Tier 1 — Data encryption:**

~~~text
random DEK (32 bytes) + data nonce
      └──AES-GCM + data AAD──> ciphertextAndTag
~~~

**Tier 2 — DEK protection:**

~~~text
password + random salt + PBKDF2 parameters ──> KEK
random DEK + KEK + wrap nonce + wrap AAD ──> wrappedDekAndTag
~~~

During decryption, the password-derived KEK has only one job: **opening the DEK**. The DEK then handles AES-GCM on data. As a result, changing passwords simply **replaces the wrapper** without re-encrypting potentially huge content payloads.

### 8.2. Why is this code strictly for learning?

- **PBKDF2 iterations are illustrative**, not an immutable standard; align with policy and benchmark on target infrastructure.
- **Argon2id/scrypt** may fit better for new passwords depending on policy and library availability.
- **SecureRandom generates nonces** per object here. Production systems need invocation caps per KEK/DEK, nonce-reuse prevention, and concurrency safeguards.
- **Salt and parameters come from the package and can be tampered with**: the code bounds lengths/iterations, yet production also needs algorithm allowlists, package size limits, quotas, and DoS protections.
- **`Arrays.fill`** only reduces retention of known arrays in the JVM; `PBEKeySpec`, `SecretKeySpec`, providers, and GC can keep internal copies. Complete key erasure from memory is not guaranteed.
- **Record contains mutable `byte[]` fields**: production should design immutable APIs/defensive copies and safe serialization so callers cannot mutate arrays after validation.
- **Changing the password here does not destroy old envelope copies.** Backups holding an old wrapped DEK can still be opened with the old password; never claim the old password is revoked across all copies.
- **No access control or identity authentication** in the example: enforce tenant, object ID, and authorized principal checks before touching ciphertexts.
- **No full persistent versioned format**, anti-rollback, key escrow, or recovery policy.

**Never deploy a production password manager or file encryption system adapted from an example without a security review.** Favor vetted libraries/formats and explicit key management policies.

## 9. Password change, rotation, and revocation: how do they differ?

### 9.1. Password change can simply rewrap the DEK

In a separated DEK/KEK model:

~~~text
Before:
Password P1 --KDF(salt1)--> KEK1 --unwrap--> DEK --decrypt--> Data

After rewrap:
Password P2 --KDF(salt2)--> KEK2 --unwrap--> SAME DEK --decrypt--> Data
                                 ^
                    new wrapped DEK under KEK2
~~~

Rewrapping on password change typically follows these steps:

1. Verify the caller is authorized to change the password and access the resource.
2. Unwrap the DEK using the old password or an authorized recovery path.
3. Generate a **fresh salt**, derive a **new KEK** from the new password via an approved KDF/parameters.
4. Rewrap the DEK under the new KEK with a **fresh wrap nonce/tag** and metadata.
5. Persist the new envelope **via an atomic update** to prevent mid-flight data loss.
6. Verify opening with the new password, and manage backups and old wrapped DEK copies.
7. Disable/retire the old password across related session and key management layers.

**Rewrapping** avoids re-encrypting content when the DEK stays unchanged. However, **it cannot be treated as absolute revocation of the old password** if an attacker holds prior backups containing the old wrapped DEK.

### 9.2. If the old password or DEK was compromised

Distinguish clearly:

| Incident | Is rewrapping enough? | Reason |
| --- | --- | --- |
| User proactively changes password, **no sign of compromise** | Usually enough for live access, provided backups are governed | Goal is simply changing the unlock secret going forward |
| Old password leaked, attacker holds **old wrapped DEK copy** | **Not enough** | Attacker can still derive old KEK to unwrap DEK from that copy |
| Old password leaked with no stolen data/copies | Requires assessment | Block old access paths, audit logs, credentials, and exposure scope |
| Plaintext DEK leaked | **Not enough** | Rewrapping the DEK does not erase the DEK value already known to attackers |
| KMS KEK leaked alongside wrapped DEK | **Not enough** | Likely requires new DEK and re-encrypting affected data |
| User forgets password with no recovery mechanism | May be **unsolvable** | Password-derived KEK cannot be recreated without the password |

When you **truly need to change the data-encryption secret**, generate a **new DEK** and **re-encrypt** the content with fresh nonces/tags/AAD per design. This cannot erase plaintext copies already exfiltrated, yet ensures data under the new key no longer depends on the compromised DEK.

### 9.3. Password reset for client-side encrypted data

In a **zero-knowledge / client-side encryption** model, the server may lack any ability to obtain plaintext DEKs. When a user forgets their password:

- Without a pre-designed **recovery key / recovery envelope**, data may be unrecoverable.
- With a dedicated **recovery key**, it must be provisioned and protected like a highly sensitive credential/key.
- Across multiple devices, you can store **separate wrapped DEKs per device public key** using standard protocols and device authentication.
- Account password resets **do not automatically unlock encrypted data** unless a valid unwrap path was engineered into the design.

Never embed a secret "admin master password" in code to unlock everything; that breaks the trust model and creates a severe compromise target.

## 10. Distinguishing login password hashing from password-based encryption

Both mention "password" and can use password-based KDFs, yet their goals differ sharply.

| Criterion | Login password verification | Passphrase-based data encryption |
| --- | --- | --- |
| Goal | Compare candidate password against stored verifier | Create/unlock data encryption keys |
| Is the plaintext password needed later? | No | User must supply the right password when decrypting, or use recovery |
| Stored data | Verifier/hash + salt + KDF version/params | Salt, KDF metadata, nonce/tag, ciphertext, wrapped DEK if used |
| Needs DEK/KEK? | Not necessarily | Usually yes, especially for multiple files or long-lived data |
| Password change | Rehash when new password is provided | Rewrap or re-encrypt depending on architecture |
| When database leaks | Attackers guess passwords against verifiers | Attackers guess passwords against ciphertexts/tags/wrapped DEKs |
| Recovery | Password reset can establish a new verifier | Password reset does not recreate old decryption keys |

**Never use a verifier as an encryption key.** If the verifier DB is stolen, attackers already hold the encryption key if the app was misdesigned. No matter how expensive the KDF, it cannot keep data confidential when encrypted under the very verifier sitting in the database.

### 10.1. Pepper does not solve every problem

**Pepper** is an extra secret kept outside the database (e.g., KMS/HSM or secrets store), usually associated with verifier protection. It does not replace unique salts or password-based KDFs.

For password-based encryption, designs can mix in a server-side secret to create or unlock a KEK, yet that forms a distinct **authorization and recoverability architecture**—never concatenate password and pepper and run SHA-256. It heavily impacts **offline availability** (data cannot be opened when the server is unreachable) and **rotation**. Use an analyzed design with domain separation and backup/recovery plans.

## 11. Key lifecycle and IAM/KMS/HSM boundaries

In a key management system, the problem does not end after calling PBKDF2 or Argon2id.

| Stage | Password-based encryption | Related key management |
| --- | --- | --- |
| **Generation** | Generate salt, params, and DEK/nonces per standard | CSPRNG, KDF policy, approved algorithms/lengths |
| **Provisioning** | Define who may open data or recovery envelopes | IAM scoped by principal, tenant, and resource |
| **Storage** | Persist wrapped DEKs/ciphertexts/metadata only; never log plaintext passwords/KEKs/DEKs | KMS/HSM, secret storage, backups, and separation of duties |
| **Usage** | Ingest passwords safely, derive KEK, unwrap DEK, decrypt AEAD | KDF cost bounds, online rate limits, least privilege, and auditing |
| **Rotation** | Change password, salt/KEK; optionally rewrap DEK | Key ID/version, migration, inspect old copies |
| **Revocation** | Block old credentials and unwrap paths, audit copies | Session controls, update KMS permissions, incident response |
| **Destruction** | Destroy keys/wrappers only after checking data dependencies | Preserve restore capability across retention windows |
| **Auditing** | Track password changes, unwrap failures, recovery key edits | Tamper-evident logs, abuse monitoring, and approvals |

### 11.1. Does KMS/HSM automatically make password-derived KEKs safe?

If an app sends plaintext passwords to KMS through an operation not intended for password-based encryption, it can **leak passwords via APIs, logs, providers, or unintended boundaries**. Understand which operations your KMS supports, whether `DeriveKey` exists, how secrets are kept, and what gets audited.

KMS/HSM cannot "fix" an overly weak password if the password remains the main input and attackers hold ciphertexts for offline guessing. Conversely, using a **non-exportable random KEK in KMS** avoids relying on human passwords to protect data directly.

### 11.2. Authorization by user, tenant, and workload

A user entering the right passphrase **is not enough** to open another tenant's files in a multi-tenant system:

- **Authentication:** what is the caller's identity, and how is the session protected?
- **Authorization:** which objects and tenants may that principal access?
- **Keys:** do they hold the matching wrapped DEK/KEK for the authorized object?
- **Context:** are AAD and key context bound to the authenticated tenant and object?
- **Auditing:** who performed the action, which key/version was used, and were anomalies triggered?

Isolate **production/staging/dev**, services, and tenants where needed to contain key compromise scope. Never share a single root encryption password across every environment.

## 12. Threat model: risks to control

| Risk | Indicator | Control |
| --- | --- | --- |
| **Offline password guessing** | Attacker holds ciphertext, salt, nonce, and tag | Strong passwords, memory-hard KDF / policy PBKDF2 cost, copy governance |
| **Fixed / carelessly reused salts** | Multiple objects share the same password-derived KEK | Unique salts, clear metadata format and lifecycle |
| **AES-GCM nonce reuse** | Multiple ciphertexts share `(key, nonce)` | Unique nonces, encryption caps, key rotation |
| **Unauthenticated ciphertext / wrapped DEK** | Using CBC/ECB without MAC, or ignoring tags | AEAD or authenticated key wrapping |
| **Tampered header / metadata** | Ciphertext moved across tenants/objects | AAD, resource authz checks, canonical serialization |
| **KDF cost taken from untrusted headers** | Package demands massive computation | Algorithm allowlists, cost/size caps, resource quotas |
| **Logged passwords/KEKs/DEKs** | Secrets appear in telemetry or crash dumps | Secret hygiene, redaction, memory handling rules |
| **Single shared root password** | All tenants/backups depend on one secret | Independent DEKs, per-env/tenant KEKs, KMS/HSM |
| **Lost password** | Unable to derive the right KEK | Controlled recovery key/envelope, or accept data loss |
| **Password change rewraps while old backups persist** | Old password unlocks copied old wrapped DEKs | Backup retention, access revocation, evaluate re-encryption |
| **Abused KMS Decrypt/Unwrap permissions** | Compromised workload extracts DEKs | Least-privilege IAM, rate controls, auditing, anomaly detection |
| **Replay/rollback of old packages** | Valid older package replaces current file | External anti-rollback versions/counters/state |
| **Thinking KDF adds 256 bits of entropy to weak passwords** | Simple password paired with 32-byte output | Entropy awareness and accurate threat modeling |

### 12.1. Password changes do not inherently stop rollback

An attacker can keep an **older encrypted package** containing the DEK wrapped under the old password, then replace the current file with it. If the application checks only the AEAD tag without consulting **trusted external state/versioning**, it may accept the valid older package undetected.

Consider **monotonic versions, server-side state, secure counters, authenticated version histories**, or system-appropriate equivalents. A valid AEAD tag proves integrity **within one cryptographic package**, not freshness.

### 12.2. Multi-user file sharing

When Alice and Bob must open the same data, avoid sharing a **single group password**. You can design:

- One **random DEK** encrypting the file.
- Each recipient receiving a separate **wrapped DEK** under their own appropriate KEK.
- Each wrapper carrying explicit **recipient/identity, algorithm, key version, and policy**.
- When revoking Bob, account for **whether Bob already cached the DEK or plaintext**: deleting Bob's wrapped DEK does not make Bob forget a DEK he already obtained.

To preserve confidentiality for **future** updates, you may need to **rotate the DEK and re-encrypt**, while governing distributed copies. Deleting a key envelope never retroactively erases data already read or copied.

## 13. When to use passwords vs. when to use KMS

| Context | Typically suitable design | Special considerations |
| --- | --- | --- |
| User encrypting a local file offline | Strong passphrase → password KDF → KEK/DEK → AEAD | Offline guessing, forgotten password, salt/params/nonce/tag, recovery |
| Mobile app storing local data | Random keys protected in OS keystore where possible | Compromised device, backups, biometrics/PIN are not always raw encryption keys |
| Java service encrypting a multi-tenant DB | Random DEKs + KMS/HSM KEK + IAM | Permission isolation, key versions, auditing, rotation, restore drills |
| Account login | Password verifier via Argon2id/scrypt/PBKDF2 | Never use verifier as AES key; rate limits, MFA/recovery |
| TLS communication | Authenticated key agreement + protocol KDF | Never use user passwords as TLS traffic keys |
| Distributing a DEK to a partner | Standard key wrapping/KEM or public-key encryption, authenticated public keys | Never send raw DEKs or substitute a shared weak password |
| Long-term backups | KMS keys/KEKs with recovery plans; AEAD and full metadata | RTO/RPO, legacy key dependencies, real restore testing |

**The goal is not eliminating passwords from every product.** Passwords remain valid credentials in many workflows, yet they must **pass through proper derivation mechanisms and governance policies** rather than impersonating raw AES keys via encoding or fast hashing.

## 14. Implementation checklist

1. **Clarify use case:** login password verifier or password-based file encryption?
2. **Secret source:** is the password strong enough, or can random DEKs/KMS replace it?
3. **Password KDF:** chose Argon2id/scrypt/PBKDF2 appropriately, never raw passwords or `SHA-256(password)`?
4. **Salt:** unique per object, properly generated, stored alongside metadata for re-derivation?
5. **Cost:** iterations/memory/time/parallelism benchmarked, bounded against DoS, and versioned?
6. **Encoding:** consistent Unicode and password-byte handling across versions?
7. **DEK/KEK:** should a random DEK be separated from a derived KEK for easier rotation/rewrap?
8. **AEAD:** using AES-GCM or suitable AEAD, validating tags, and handling errors safely?
9. **Nonce:** never repeating under the same key; managed independently at wrap and data tiers?
10. **AAD:** security metadata bound to tenant/object/purpose with unambiguous byte encoding?
11. **Metadata:** persisting format version, KDF algorithm, salt, cost, wrap nonce/tag, data nonce/tag, key ID?
12. **No secret leaks:** passwords, KEKs, and DEKs excluded from source code, logs, telemetry, and packages?
13. **IAM:** only authorized principals access resources and Unwrap/Decrypt operations?
14. **Rotation:** clearly distinguished password rewrapping, DEK re-encryption, and KMS KEK rotation?
15. **Compromise:** can you scope impact if passwords, DEKs, KEKs, or key permissions leak?
16. **Backups:** can legacy packages still open with old passwords/KEKs; are revocation/inventories tracked?
17. **Recovery:** on forgotten password, is there an approved recovery path or documented data loss?
18. **Auditing:** tracking key changes, KDF migrations, unwrap failures, and KMS misuse without exposing secrets?
19. **Replay/rollback:** freshness/version checked outside the ciphertext where needed?
20. **Testing:** verified right password, wrong password, tampered ciphertext/tag, wrong context, wrong salt/iterations, rotation, and restores?

## 15. Self-check questions

**Question 1.** A password is 12 characters long and SHA-256 returns 32 bytes. Can you call it a key with 256 bits of entropy?

**Answer:** No. Output length does not raise source entropy. If the password is guessable, attackers can test passwords and hash rapidly until decrypting the ciphertext.

**Question 2.** Why are PBKDF2 or Argon2id better than `SHA-256(password)` for password-based encryption?

**Answer:** They are password-based KDFs built for guessable inputs, raising CPU and/or memory cost per guess. They still cannot turn a weak password into a strong random key.

**Question 3.** Must salt be hidden from attackers?

**Answer:** Usually not. Salt can be stored publicly alongside ciphertext; it separates derivations and blocks precomputed reuse. The password remains the core secret and must be strong.

**Question 4.** Why shouldn't a password verifier stored in the database encrypt invoices?

**Answer:** If the verifier leaks with the database, an attacker immediately holds the exact bytes used as the encryption key without guessing any password. Authentication and encryption must stay separate.

**Question 5.** What is the advantage of a random DEK + password-derived KEK over encrypting large files directly with a password-derived key?

**Answer:** Changing the password unwraps and rewraps only the DEK under the new KEK without re-encrypting large files, and makes multi-party access easier. Still, brute-force resistance remains bounded by password/KDF strength.

**Question 6.** After changing a password and rewrapping the DEK, do old encrypted package copies automatically lose the ability to decrypt?

**Answer:** No. Anyone holding an old package and the old password can still open the old wrapped DEK. Rewrapping does not erase external copies or leaked secrets.

**Question 7.** An AES-GCM file reuses a nonce under the same DEK, though the password KDF is very strong. Is the data safe?

**Answer:** No. AES-GCM nonce reuse can compromise confidentiality and integrity regardless of how strongly the KEK was derived.

**Question 8.** A user forgets the password to a client-encrypted file; the server stores only ciphertext and no recovery envelope. Can the server simply reset the password to decrypt the old file?

**Answer:** No. Resetting an auth password does not reconstruct the old KEK/DEK. Without a recovery key or another valid unlock path, data may be unrecoverable.

**Question 9.** KMS/HSM keeps the KEK non-exportable, yet a compromised workload can call Decrypt on every DEK. Is there still a risk?

**Answer:** Yes. Attackers can abuse unwrap/decrypt API permissions to obtain DEKs or plaintext through the API without exporting the KEK. Scoped IAM, monitoring, and auditing are required.

**Question 10.** If the KDF already has a salt, can you reuse that salt as the AES-GCM nonce without further checks?

**Answer:** No. Salt serves key derivation; nonces serve AEAD and must obey per-key uniqueness rules. The two parameters have distinct requirements and lifecycles.

## Conclusion

**Never use a password directly as an encryption key**, because passwords lack strong random entropy, and encoding, padding, or fast hashing never manufactures entropy. When a passphrase must unlock data, use a **password-based KDF** built to deter guessing, **unique salts, explicit versioned parameters, authenticated encryption, and appropriate recovery paths**.

For long-lived or multi-user data, a **random DEK + DEK-protecting KEK** design separates key roles, simplifies rewrapping/rotation, and limits operational risk. Where KMS/HSM is available, rely on managed key permissions, IAM, and auditing instead of putting a shared password across every workload. **Encryption is only as strong as how secrets and key permissions are protected; a 256-bit key derived from a weak password can remain your system's weakest link.**
