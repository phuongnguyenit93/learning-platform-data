# Do Not Generate Keys from Predictable Keywords

## 1. Why Must Cryptographic Keys Never Be Generated from Predictable Keywords?

A **cryptographic key** must have the structure, length, and above all the **unpredictability** suited to its algorithm and threat model. If an application derives a key from a word, phrase, or value someone can guess or enumerate, an attacker can test candidates to recover the key—even if the application uses a strong algorithm like **AES-256-GCM**.

Insecure example:

~~~text
Human-chosen keyword: "my-company-secret"
           |
           v
   SHA-256(UTF-8(text))
           |
           v
  32 bytes called an "AES-256 key"
~~~

The SHA-256 output is **256 bits**, yet the number of possible keys remains bounded by how many input keywords an adversary can guess. **Hashing cannot conjure missing entropy.** If the input sits in a short dictionary, an adversary simply hashes each dictionary entry and attempts decryption/verification.

In the **Key generation** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, the rule "Do not generate keys from predictable keywords" runs throughout:

- **Generating DEKs/KEKs, AES, HMAC keys:** prefer an approved **CSPRNG/DRBG** or KMS/HSM.
- **Generating RSA/ECDSA/Ed25519/X25519 key pairs:** use algorithm-appropriate key generators and trusted providers.
- **When deriving from user passwords is truly unavoidable:** use an appropriate **password-based KDF** and accept password-guessing risk; never equate it to a random key.
- **Storage and operations:** combine envelope encryption, IAM, versioning, rotation, revocation, auditing, and lifecycle destruction.

**Key point:** *a key having exactly 256 bits* and *a key having 256-bit unpredictability* are two completely different statements.

### 1.1. Example of a Flawed Application

~~~java
// INSECURE: anti-pattern illustration, never use in production.
byte[] bytes = java.security.MessageDigest
    .getInstance("SHA-256")
    .digest("company-prod-2026".getBytes(
        java.nio.charset.StandardCharsets.UTF_8));

javax.crypto.SecretKey key =
    new javax.crypto.spec.SecretKeySpec(bytes, "AES");
~~~

No syntax error causes the API to reject this key. AES works and encrypt/decrypt tests can **PASS**, yet anyone knowing naming conventions or guessing the keyword computes the exact same key bytes.

**The danger** is mistaking functional correctness for secure key generation.

## 2. How Do Length, Entropy, and Guessability Differ?

**Key length** tells how many bits sit in the representation. **Entropy** describes source unpredictability in a probabilistic model. A 256-bit key may contain only a few dozen bits of uncertainty if derived from a small source.

For a set of N equally likely choices, uncertainty in bits is given by:

\[
H = \log_2(N).
\]

Illustrative table:

| Input Source | Assumed Candidate Count | Maximum Entropy if Uniform | Conclusion |
|---|---:|---:|---|
| One of 10,000 common keywords | 10,000 | Roughly **13.3 bits** | Tiny compared to random keys |
| 6-digit PIN, uniformly distributed | 1,000,000 | Roughly **19.9 bits** | Enumerable in many offline models |
| Timestamp in seconds within one day | 86,400 | Roughly **16.4 bits** | Easy to narrow down if creation date is known |
| 16 bytes generated independently by proper CSPRNG | \(2^{128}\) possible outcomes | Up to **128 bits** | Suitable for 128-bit keys when source is assured |
| 32 bytes generated independently by proper CSPRNG | \(2^{256}\) possible outcomes | Up to **256 bits** | Suitable for 256-bit random material |

The CSPRNG rows rest on **assumptions that the source and generator operate properly**, not a claim that any system producing 32 bytes achieves 256 bits of entropy.

### 2.1. Min-Entropy and Bias

Humans choose common phrases with **non-uniform** probability. In cryptographic security, the probability of the **most guessable** candidate matters heavily.

One formal description is **min-entropy**:

\[
H_\infty(X)=-\log_2\bigl(\max_x P[X=x]\bigr).
\]

If one very common password is chosen with high probability, an adversary tries it first and can succeed far faster than enumerating the theoretical total string space.

Real strength cannot be measured merely by **character count**, because strings like "Welcome2026!", app names, birthdates, or tenant names carry predictable structure.

### 2.2. A Long Hash Does Not Expand the Search Space

Suppose a keyword has only N possibilities and the system computes:

\[
K = \operatorname{SHA256}(\mathrm{UTF8}(\text{keyword})).
\]

With a deterministic function, the number of distinct values K can take never exceeds N:

\[
\lvert\{K\}\rvert \leq N.
\]

When an adversary knows the key-generation method, they try each **candidate keyword**, compute SHA-256, and check the output. Hash digest length does not expand the initial candidate pool.

## 3. Predictable Input Sources to Avoid

| Source | Example | Why Unfit for Direct Key Generation |
|---|---|---|
| **Common keywords** | "secret", "admin", "company-key" | Found in dictionaries and common patterns |
| **System/tenant names** | "orders-prod", "tenant-42" | Observable or guessable from URLs, logs, configs |
| **Short user passwords** | Human-memorized strings reused widely | Vulnerable to offline dictionary attacks given ciphertext |
| **Hardcoded environment variables** | Shared value in images or deployments | Easily copied; not a fresh entropy source |
| **Timestamp/PID** | Boot time, process ID | Small, structured candidate space |
| **Counter / sequence ID** | 1, 2, 3... | Predictable sequentially |
| **UUID of unknown origin** | Time/ID-based UUIDs, or UUIDs from weak PRNGs | UUID format does not guarantee key security strength |
| **java.util.Random** | Time-seeded | PRNG not designed to generate secret keys |
| **ThreadLocalRandom** | Generating bytes in workloads | For general randomness, not key generation |
| **Fixed seeds** | `new Random(1234)`, CSPRNG configured with weak seed | Output sequence reproducible or weakened |
| **SHA-256 of public metadata** | Hash of hostname, email, IP | Easily computed by anyone knowing inputs |
| **One key shared across all environments** | Prod/staging/test sharing secrets | Leak in weak environment compromises everything |
| **"Random" sliced from existing text** | Taking first 32 chars of a long sentence | Looks complex yet was not randomly generated |

**Not every UUID is weak**: e.g., UUIDv4 generated by an appropriate random source carries a degree of unpredictability, yet **UUID is not a key-generation API** and one must not assume every UUID variant or implementation supplies sufficient entropy or the right key format. For AES/HMAC, use a vetted key generator or CSPRNG.

### 3.1. A Confusing Case: Very Long Phrases

A long sentence invented by a human does not automatically provide high entropy. Prose, proverbs, company slogans, templated spellings, and product-name variants all appear in guessing lists.

**Passphrases generated from independently, randomly chosen words** behave differently from human-picked sentences. Even so, a random passphrase remains a **secret a human can know, write down, or lose to phishing**; when a task simply needs a random DEK, there is no technical reason to turn it into a human-memorized password.

## 4. How Can an Adversary Guess a Key?

Distinguish two attack models.

### 4.1. Offline Attacks

If an adversary holds **ciphertext + nonce/IV + tag**, or an equivalent verification oracle, they can test candidate keywords **outside the system**:

~~~mermaid
flowchart LR
    A["Candidate keyword list"] --> H["SHA-256 or KDF per known config"]
    H --> K["Candidate key"]
    K --> V["Try decrypting or verifying AEAD tag"]
    C["Captured ciphertext, nonce, and tag"] --> V
    V --> Q{"Valid candidate?"}
    Q -->|No| A
    Q -->|Yes| R["Risk of plaintext leak / data forgery"]
~~~

With **AES-GCM**, a valid tag serves as a strong verification signal when testing candidate keys once sufficient data is captured. An adversary needs neither login credentials nor KMS API calls per guess if the application structure allows offline checking.

Guessing speed depends on the derivation algorithm, hardware, candidate count, and captured artifacts. **No fixed guesses-per-second figure is needed** to see that low-uncertainty keywords pose an immediate risk.

### 4.2. Online Attacks

If secret checks run only through a server enforcing rate limits, logging, account lockouts, or MFA, guessing speed can be throttled. Yet never assume an AES key built from a keyword enjoys **online-only** protection: once ciphertext/tags or hashes are exfiltrated, the adversary moves offline.

**Conclusion:** API rate limits do not substitute for high-entropy key generation.

### 4.3. Impact of Key Sharing

If an app creates one key from the **company name** and uses it for all tenants, an adversary only needs to guess **one key** to open a vast dataset. Even if the keyword started secret, **reuse** amplifies blast radius.

For digital signatures, a predictable private key or seed lets an adversary forge valid signatures, not just decrypt data.

## 5. Why "Hashing Multiple Times" Does Not Fix the Root Problem

The following schemes are **insufficient** to turn a weak keyword into a strong random key:

~~~text
SHA256(keyword)
SHA256(SHA256(keyword))
MD5(keyword) concatenated with SHA256(keyword)
Base64(SHA256(keyword))
Truncate/Pad(keyword, 32 bytes)
SHA256(keyword || appName || "some-fixed-salt")
~~~

**Shared flaw:** all of these are computed **deterministically from predictable input** plus public or fixed parameters. An adversary simply repeats the exact formula per candidate.

### 5.1. Public Salts Are Not Secret Entropy Sources

A unique random **salt** separates derived outputs when two users pick the same password, thwarting shared precomputed tables. It **cannot turn a weak password into 256 bits of entropy**.

For example:

\[
K=\mathrm{KDF}(\text{password},\text{salt},\text{cost}).
\]

An adversary who knows the salt (typically stored publicly alongside ciphertext) still tests each candidate password. Salt primarily stops one precomputation/lookup from covering many targets and separates outputs.

### 5.2. Pepper Differs from Salt

A **pepper** is an extra secret used in some password-protection designs, stored outside the password-hash database—potentially in KMS/HSM. It can add a control layer in specific models, yet introduces its own **secret-management and rotation problem**.

**Pepper is no excuse to directly use a weak password as a DEK**, and a long-term pepper still requires proper entropy, ownership, permissions, and lifecycle.

### 5.3. Slow KDFs Only Make Each Guess More Expensive

Password-based KDFs like **Argon2id**, **scrypt**, or **PBKDF2** raise the cost per candidate test via tunable parameters. They **cannot restore missing entropy** if the password comes from a few common choices.

They are a risk-management tool when human passwords are **mandatory**, not a replacement for random key generation where passwords are unnecessary.

## 6. Choosing a Key Generation Mechanism by Requirement

| Requirement | Appropriate Approach | Avoid |
|---|---|---|
| **AES DEK for documents/datasets** | `KeyGenerator("AES")` with CSPRNG, or KMS GenerateDataKey | `SHA256(tenantName)` |
| **KEK/master key** | Generate inside KMS/HSM, non-exportable when supported | Storing hardcoded secret in app |
| **HMAC key / API MAC secret** | Generate random bytes from CSPRNG per policy | Shared passwords, service names |
| **RSA/ECDSA/Ed25519 key pair** | Algorithm-specific KeyPairGenerator/KMS/HSM | Seeds or private scalars derived from keywords |
| **X25519/ECDHE ephemeral key** | Provider secure key generation per protocol | Reusing fixed/timestamp-based private keys |
| **File encryption key when only password is known** | Strong password-based KDF + salt + version/params + AEAD | SHA256(password) then encrypt |
| **Storing passwords for login** | Appropriate password hashing/verification (Argon2id/scrypt/PBKDF2 per spec) | Encrypting passwords with hardcoded key or plaintext |
| **Deriving multiple subkeys from strong secret** | HKDF with domain-separation labels | Using identical bytes for every purpose |
| **Random tokens/credentials** | SecureRandom/CSPRNG sized per threat model | Uncontrolled UUIDs or timestamps |

### 6.1. Generate vs. Derive vs. Import

- **Generate key:** create new key material via an appropriate random mechanism/key generator.
- **Derive key:** use a KDF on an **existing secret** with salt/info/context, e.g., ECDH shared secret or password.
- **Import key:** bring pre-existing key material into KMS/HSM; adds zero entropy to an already weak source.

If the business requirement does not ask a human to **remember** or **enter** a password to unlock data, **never drag passwords into key generation** just for "easy configuration."

## 7. Secure Key Generation Sources: OS CSPRNG, DRBG, and KMS/HSM

A **CSPRNG (cryptographically secure pseudorandom number generator)** produces unpredictable output when its state is securely initialized and its algorithm operates properly. A **DRBG** is a deterministic random generation mechanism using input seed/entropy and reseeding per specification.

Approved design sources:

- **OS cryptographic RNG** supported and maintained by the operating system.
- **Java `SecureRandom`** from a trusted provider per environment policy.
- **`KeyGenerator`/`KeyPairGenerator`** abstracting algorithm-appropriate key generation.
- **KMS/HSM `GenerateKey`/`GenerateDataKey`/`GenerateRandom`** when vendor capabilities fit.

**Never seed a CSPRNG with a predictable string believing the output becomes safe because the API is named `SecureRandom`.** Entropy mixing, `setSeed`, and provider internals vary; conservatively let the provider/OS handle entropy initialization per guidance, and never substitute a weak source.

### 7.1. Is `SecureRandom.getInstanceStrong()` Always Better?

Not necessarily for every app. `SecureRandom.getInstanceStrong()` selects an environment-configured provider/algorithm that may **block or exhibit unsuitable operational behavior** in some systems. `new SecureRandom()` with an evaluated provider is often the practical choice.

Provider selection must consider **security requirements, entropy source, availability, FIPS/compliance if applicable**, and testing inside containers/VMs. Never fall back to `java.util.Random` if `SecureRandom`/KMS fails.

### 7.2. Beware VM Snapshots, Containers, and Early Boot

Improper snapshot/restore or insufficiently initialized RNGs can undermine secret independence, especially in entropy-constrained environments. Systems need runtimes/OSes/providers with proper reseeding, startup readiness checks, and clone/restore policies.

**Never test security by generating 1,000 keys and checking that they differ.** Uniqueness in a small sample does not prove seeds are unpredictable or generator state resists attack.

## 8. Java: Anti-Patterns to Catch in Code Reviews

### 8.1. Hashing a Keyword into an AES Key

~~~java
// WRONG: predictable input; SHA-256 adds no entropy.
String phrase = "shop-prod-master-key";
byte[] material = java.security.MessageDigest
    .getInstance("SHA-256")
    .digest(phrase.getBytes(java.nio.charset.StandardCharsets.UTF_8));
javax.crypto.SecretKey aes =
    new javax.crypto.spec.SecretKeySpec(material, "AES");
~~~

### 8.2. Generating Keys from `Random` and Fixed Seeds

~~~java
// WRONG: Random is not a cryptographic RNG.
java.util.Random random = new java.util.Random(20261128L);
byte[] key = new byte[32];
random.nextBytes(key);
// new SecretKeySpec(key, "AES") cannot cure a weak key source.
~~~

### 8.3. Using Public Metadata as a "Secret"

~~~java
// WRONG: tenantId and serviceName are observable/guessable.
String source = tenantId + ":" + serviceName;
byte[] material = java.security.MessageDigest
    .getInstance("SHA-256")
    .digest(source.getBytes(java.nio.charset.StandardCharsets.UTF_8));
~~~

Even if `tenantId` is a long string or Base64-encoded, it does not become a cryptographic secret.

### 8.4. Deterministic Seeds for Testing

A fixed seed is occasionally useful in non-secret simulation tests, yet **must never enter production key generation**. For cryptographic tests, use **test vectors** and test-scoped fake providers to reproduce behavior rather than modifying production code to accept weak seeds.

### 8.5. Code Review Rules

Watch for patterns like:

- `MessageDigest.digest(password.getBytes(...))` followed by `new SecretKeySpec(..., "AES")`.
- `new Random(...)`, `ThreadLocalRandom`, `Math.random()` used to create secrets.
- Key bytes or seeds computed from `System.currentTimeMillis()`, hostname, username, or tenant name.
- `Base64.getDecoder().decode(...)` loading a hardcoded value into a private/symmetric key.
- Variables like `encryptionKey` living in source, test fixtures, or shared production images.
- `SecureRandom` replaced with an unvetted custom PRNG.

**Note:** Legitimate APIs use hashes or KDFs inside *key schedules*. Inspect the **input secret source and purpose** rather than flagging every SHA-256 near a key as a bug.

## 9. Java 17: Properly Generating a Random AES-256 DEK

The following example uses `KeyGenerator` to create an **AES-256 key** and `SecureRandom` to generate a **96-bit nonce** for an AES-GCM encryption. This demo runs once in RAM to illustrate the flow—**it is not a production design for long-term key storage or multi-writer nonces**.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class GenerateRandomAesKeyExample {
    private static final SecureRandom RNG = new SecureRandom();

    public record CipherRecord(byte[] nonce, byte[] ciphertextAndTag) {}

    public static SecretKey generateDek() throws Exception {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RNG);
        return gen.generateKey();
    }

    public static CipherRecord encrypt(
            SecretKey dek, byte[] plaintext, byte[] aad)
            throws Exception {
        byte[] nonce = new byte[12];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return new CipherRecord(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(
            SecretKey dek, CipherRecord record, byte[] aad)
            throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE, dek,
            new GCMParameterSpec(128, record.nonce()));
        cipher.updateAAD(aad);
        return cipher.doFinal(record.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey dek = generateDek();

        byte[] aad = "tenant=42;object=901"
            .getBytes(StandardCharsets.UTF_8);
        byte[] plaintext = "Example protected content"
            .getBytes(StandardCharsets.UTF_8);

        CipherRecord record = encrypt(dek, plaintext, aad);
        byte[] restored = decrypt(dek, record, aad);
        try {
            if (!Arrays.equals(plaintext, restored)) {
                throw new IllegalStateException("Mismatch");
            }
            System.out.println("Random DEK + AES-GCM OK");
        } finally {
            Arrays.fill(plaintext, (byte) 0);
            Arrays.fill(restored, (byte) 0);
        }

        // Production: requires KMS/KEK, key ID/version, system-wide
        // nonce uniqueness, IAM, and key lifecycle.
    }
}
~~~

### 9.1. Why Is This Better Than `SHA256(keyword)`?

- **`KeyGenerator("AES")`** generates key material matching the algorithm and length.
- **`SecureRandom`** is the CSPRNG interface, independent of app names or fixed passphrases.
- No hardcoded secret source in Java source code.
- **AES-GCM** uses a fresh nonce per encryption and verifies the tag on decryption.
- **AAD** binds metadata into authentication, even though AAD itself stays unencrypted.
- Code **never logs the DEK** or private material.

### 9.2. What This Example Does Not Guarantee

- **Random 12-byte nonces** provide only probabilistic uniqueness; high-volume / multi-writer scales require per-key usage limits and system-wide nonce allocation.
- **`SecretKey` in the JVM** may persist in heap/provider memory without full zeroization guarantees.
- **The same DEK** must not exceed its defined cryptoperiod and scope.
- Real records must persist **nonce, ciphertext, tag, key ID/version, encrypted DEK or reference**, and manage AAD/formats consistently.
- Lacks **KMS wrapping, recovery, tenant authorization, error handling, storage**, or rotation.

**Never substitute a hardcoded plaintext key for KMS merely to make tests easier to reproduce.**

## 10. KMS/HSM and Envelope Encryption: When Apps Should Not Hold Master Keys

In multi-user storage systems, the standard pattern separates **DEKs** from **KEKs**:

- **DEK (Data Encryption Key):** directly encrypts data via AES-GCM.
- **KEK (Key Encryption Key):** protects DEKs via an appropriate wrap/encrypt mechanism; usually stays in KMS/HSM.
- **Encrypted DEK:** ciphertext of the DEK stored alongside data ciphertext.
- **Key reference/version:** identifies which KEK unwraps it across the data lifecycle.

~~~mermaid
sequenceDiagram
    participant A as Authenticated application
    participant K as KMS/HSM
    participant D as Data store

    A->>K: GenerateDataKey under managed KEK
    K-->>A: Plaintext DEK if API allows + encrypted DEK
    Note over A: AES-GCM encrypt with appropriate nonce
    A->>D: Ciphertext, tag, nonce, encrypted DEK, metadata
    Note over A: Minimize plaintext DEK lifetime
    A->>K: Audit via KMS API
~~~

**Not all KMSs share the same `GenerateDataKey` semantics.** Some services generate DEKs app-side or perform cryptographic operations inside the provider. Use exact verified APIs and capabilities rather than assuming KEKs are exportable or every provider supports X25519.

### 10.1. Why Not Use Tenant Name as the DEK?

If an app computes `SHA256(tenantId)` for the DEK, anyone knowing `tenantId` computes the key. Envelope encryption with a **securely generated DEK** and a **KMS/HSM-protected KEK** solves a different problem: separating trust domains, restricting exports, centralizing IAM/auditing, and supporting controlled rotation.

**A strong KEK cannot turn a weak DEK derived from a tenant name into a secret.** If the plaintext DEK is predictable, even when the encrypted DEK is wrapped under a KMS KEK, an adversary can test predictable DEK candidates directly against captured ciphertext/tags.

### 10.2. KMS Does Not Replace IAM Responsibilities

A non-exportable KEK can still be abused if a principal holds overly broad **Decrypt/Unwrap** permissions. Separate key administrators, data owners, encryptors/decryptors, and auditors under **least privilege**, tenant verification, and anomaly monitoring.

## 11. When Deriving Keys from User Passwords Is Unavoidable

Valid scenarios exist where an app must encrypt a file so **only someone knowing a password can open it**, such as personal backups, offline vaults, or password-based encryption formats. There, **you cannot simply replace it with a random DEK unless another mechanism exists to distribute or protect that DEK**.

The right path is **password-based key derivation** with a strong password, random salt, appropriate computational cost parameters, and AEAD.

~~~mermaid
flowchart TD
    P["User-supplied password / passphrase"] --> K["Password-based KDF"]
    S["Random salt, stored publicly"] --> K
    C["Algorithm + cost parameters"] --> K
    K --> E["Keying material for AEAD / key wrapping"]
    E --> A["AES-GCM encrypt/decrypt"]
    A --> D["Ciphertext, tag, nonce"]
    S --> M["Format metadata"]
    C --> M
    D --> M
~~~

**Accept the limit:** if a user picks a password like "password123" or the company name, anyone holding the ciphertext can still guess passwords offline. A KDF raises the cost per guess, **yet never turns a weak password into a 256-bit random key**.

### 11.1. KDF Options

| Mechanism | Properties | When to Consider |
|---|---|---|
| **Argon2id** | Memory-hard password hashing/KDF with tunable time and memory cost | Modern preferred choice when library/platform supports it |
| **scrypt** | Memory-hard KDF with tunable cost/memory | Suitable option per library/deployment constraints |
| **PBKDF2-HMAC-SHA-256** | Tunable iteration count, broad Java/JCA support | When interoperability/compliance requires it and parameters are tuned properly |
| **HKDF-SHA-256** | Derives subkeys from high-entropy input keying material | Not a password KDF resisting offline dictionary attacks |
| **SHA-256(password)** | Fast hash, trivial guessing cost | Never use for password-based encryption key derivation |

**KDF parameters must come from current security policies and guidelines, benchmarked on target hardware, and balanced against denial-of-service risks**—never hardcode an outdated number assuming it remains safe forever.

### 11.2. Salts, Metadata, and Password Hygiene

- **Salt:** random, sufficiently long per design; 16 bytes is common. Salts need not be secret yet must be stored accurately.
- **Never share one fixed salt across all users or files** when distinct salts are required: users sharing a password produce identical derived keys and ease precomputation reuse.
- **Metadata:** consistently store KDF algorithm/version, salt, cost parameters, AEAD algorithm, nonce/IV, and authentication tag.
- **AAD:** bind version, object ID, or non-swappable metadata as required by design.
- **Password input:** never log, pass in URLs, or hardcode in source or production test deployments.
- **Wrong password:** AEAD tag verification must fail, never returning unauthenticated plaintext.
- **No recovery secret:** forgotten passwords can mean permanent data loss; explain this clearly and design separate recovery only if required.

### 11.3. Password-Derived KEK Wrapping a DEK

In some architectures, instead of encrypting data directly with the password-derived key, the app:

1. Generates a **random DEK** via CSPRNG.
2. Uses a password-based KDF to derive a **key-encryption key** from password and salt.
3. Uses a properly designed **authenticated key wrapping/AEAD** mechanism to protect the DEK.
4. Stores encrypted DEK, salt/KDF parameters, and AEAD metadata.
5. On correct password entry, derives the KEK to unwrap the DEK and decrypt data.

This supports **changing passwords / rewrapping the DEK** without necessarily re-encrypting data, **if the DEK has not leaked**. Still, an adversary with the encrypted DEK and metadata can **test passwords offline**; ultimate security remains bounded by password quality and KDF cost.

## 12. Java JCA: Illustrating PBKDF2 When Passwords Are Mandatory

The following example merely illustrates **deriving keying material from a password** when requirements genuinely demand a password. It is not the default choice for server-side DEKs. For new systems, consider **Argon2id/scrypt via vetted libraries** where appropriate, or PBKDF2 when compatibility/compliance requires it.

~~~java
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;
import javax.crypto.SecretKey;

public final class PasswordBasedKeyExample {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int SALT_LENGTH = 16;

    public record DerivedKey(SecretKey key, byte[] salt, int iterations) {}

    public static DerivedKey deriveFromPassword(
            char[] password,
            int iterations) throws Exception {
        if (password == null || password.length == 0) {
            throw new IllegalArgumentException("Password required");
        }
        if (iterations < 1) {
            throw new IllegalArgumentException("Invalid iterations");
        }

        byte[] salt = new byte[SALT_LENGTH];
        RNG.nextBytes(salt);

        PBEKeySpec spec = new PBEKeySpec(
            password, salt, iterations, 256);

        byte[] output = null;
        try {
            SecretKeyFactory factory =
                SecretKeyFactory.getInstance(
                    "PBKDF2WithHmacSHA256");
            output = factory.generateSecret(spec).getEncoded();
            return new DerivedKey(
                new SecretKeySpec(output, "AES"),
                salt,
                iterations
            );
        } finally {
            spec.clearPassword();
            if (output != null) {
                Arrays.fill(output, (byte) 0);
            }
            // Caller must actively clear char[] password
            // within the memory scope it controls.
        }
    }

    // Production needs a derive method reading stored salt and
    // iterations from metadata on decrypt, never creating a new salt.
    // Never use fake/hardcoded passwords in programs.
}
~~~

### 12.1. Points to Understand

- `SecretKeyFactory("PBKDF2WithHmacSHA256")` is a **password KDF** natively supported in JCA; suitability depends on **iterations, password quality, and threat model**.
- The 16-byte salt is generated by **SecureRandom**, never a fixed string or username.
- `SecretKeySpec` copies key material into an object that may retain secrets in the JVM; clearing `output` is **best-effort** and does not wipe every provider-held copy.
- To decrypt an old file, re-derive **using the exact same password, salt, KDF algorithm, and cost parameters**; generating a new salt on decrypt produces the wrong key.
- The demo only derives a key—**it does not store, encrypt, verify tags, or manage recovery**. Production needs data formats, input/parameter bounds to prevent DoS, error policies, and testing.
- `iterations` is passed as a **mandatory parameter** rather than hardcoding any magic number as permanently safe; define **min/max policy bounds**, benchmark, and update periodically.
- Weak passwords remain guessable despite PBKDF2.

### 12.2. Do Not Use Password-Based KDFs for Avoidable Problems

If a service must encrypt invoices without a human entering a password, **generate DEKs with CSPRNG/KMS** rather than forcing an admin to type a "master password" fed into PBKDF2 just to obtain a key. Unnecessary human passwords add failure modes and risk data loss when the password holder leaves.

## 13. HKDF, Domain Separation, and Usage Boundaries

**HKDF** is suitable when starting from **sufficiently strong input keying material**, such as a shared secret established via an authenticated (EC)DHE protocol or a designed random root key.

Conceptual formula:

\[
PRK=\mathrm{HKDF\!-\!Extract}(salt,IKM), \quad
OKM=\mathrm{HKDF\!-\!Expand}(PRK,info,L).
\]

- **IKM:** initial secret with appropriate entropy properties.
- **Salt:** key-schedule parameter, can be public, not a second password.
- **Info:** label binding purpose, version, role, tenant, and transcript as specified by the protocol.
- **L:** number of bytes to derive.

Context-separation example:

~~~text
IKM: shared secret from authenticated key agreement
     |
     +-- HKDF(info="app/v1:client-to-server") --> traffic key A
     |
     +-- HKDF(info="app/v1:server-to-client") --> traffic key B
     |
     +-- HKDF(info="app/v1:exporter")        --> exporter material
~~~

**Never set `IKM = SHA256("company-secret")` and claim HKDF solved entropy.** A deterministic KDF cannot turn predictable input into a strong random secret when an adversary can repeat the calculation.

### 13.1. Key Agreement Also Requires Randomness and Authentication

ECDHE/X25519 enables two parties to establish a shared secret, common in protocols like TLS. However:

- Ephemeral private keys must be generated via valid algorithms/providers.
- Public shares and transcripts must be authenticated per protocol to defeat MITM.
- Shared secrets should pass through a **standard key schedule/KDF** to derive traffic keys.
- **Forward secrecy** rests on specific assumptions about ephemeral secrets/traffic keys and cannot protect plaintext/session secrets once already leaked.

A weak long-term signing key lets an adversary impersonate peers in new handshakes even if ECDHE itself is strong. Thus **private signing key generation** is just as vital as DEK generation.

## 14. Password Hashing and Encryption Key Generation Are Different Problems

A common architectural error is confusing **storing login passwords** with **generating data-encryption keys**.

### 14.1. Storing Login Passwords

Authentication needs a **password verifier**, not reversible decryption of the password. The standard approach uses an appropriate password hashing/KDF, storing salt, algorithm, parameters, and verifier; at login, recompute and compare safely.

~~~text
Registration:
  Password + random salt + KDF parameters
                      |
                      v
                  Password KDF
                      |
                      v
          Verifier + salt + params stored

Login:
  Receive password -> Recompute per metadata
       -> Compare and enforce online controls
~~~

**Never use single-pass SHA-256(password)** as a password verifier in new systems: fast hashing enables rapid offline dictionary attacks if the database leaks.

### 14.2. Encrypting Data with a Password

When a user must unlock an offline file with a passphrase, the app needs a **password-derived key**, salt, KDF parameters, AEAD, and suitable recovery design. Anyone holding ciphertext/tag can guess passwords offline, making password quality critical.

### 14.3. Backend Data Encryption

When humans need not memorize a password, **randomly generated DEKs** and a KMS/HSM KEK are usually far more suitable.

| Problem | Goal | Material to Manage |
|---|---|---|
| Login password | Verify password without recovering plaintext | Password verifier + salt + KDF params |
| Password-protected file | Unlock data using password | Password-derived KEK or encryption key + AEAD |
| Server-side storage | Encrypt independently of human passwords | Random DEK + encrypted DEK + KMS KEK |
| Digital signature | Sign with secure private key | Key pair + key usage + certificate/trust |
| Key agreement | Establish shared secret per protocol | Secure ephemeral key pairs + transcript + KDF |

## 15. Asymmetric Key Pairs Must Not Be Generated from Keywords Either

You cannot take a phrase digest and arbitrarily treat it as a valid and secure **RSA, ECDSA, Ed25519, or X25519** private key.

### 15.1. ECDSA

For a suitable elliptic curve, the private scalar must satisfy the group bounds:

\[
1 \leq d < n,
\]

where n is the group order. The public key is typically expressed as \(Q=dG\).

If d comes from a dictionary, an adversary computes candidate public keys for each scalar and compares them against the published public key. That is an **offline attack requiring no ciphertext**.

ECDSA also requires a per-signature secret nonce **k** generated/derived properly. Repeating or leaking k exposes the private key even if the private key itself was strongly generated.

### 15.2. RSA

RSA key pairs require standard prime/parameter generation and algorithmic checks. Never pick two arbitrary numbers or seed the generator with timestamps or predictable keywords.

### 15.3. Ed25519 and X25519

Ed25519 is for signing; X25519 is for key agreement. They have distinct key processing and purposes. A 32-byte seed **is not unpredictable** if computed via SHA-256 of a common keyword.

**Never reuse the same seed/private key across multiple purposes** outside a specifically designed/evaluated protocol. Separate Sign, KeyAgreement, and Encrypt by key usage.

### 15.4. Java Example Generating an ECDSA Key Pair via Proper API

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;

public final class RandomEcKeyExample {
    public static KeyPair generateP256() throws Exception {
        KeyPairGenerator gen = KeyPairGenerator.getInstance("EC");
        gen.initialize(
            new ECGenParameterSpec("secp256r1"),
            new SecureRandom());
        return gen.generateKeyPair();
    }
}
~~~

This example illustrates key generation; **it does not replace** protecting private keys in KMS/HSM, public trust distribution, IAM, signing-algorithm nonces, and auditing.

## 16. Key Generation Policy and the Role of KMS/HSM

Policies should be defined before workloads generate/import keys.

| Attribute | Question |
|---|---|
| Allowed algorithms | Where are AES, HMAC, RSA, ECDSA, Ed25519, X25519 permitted? |
| Security strength | Are AES size, RSA modulus, and EC curve appropriate? |
| Origin | Generated in KMS/HSM, SecureRandom provider, or imported? |
| Entropy | Are CSPRNG/DRBG/OS RNG and reseed policies trustworthy? |
| Export policy | Can private/symmetric keys be exported in plaintext? |
| Key usage | Encrypt/Decrypt, Sign/Verify, Wrap/Unwrap, or agreement? |
| Owner/tenant | Who is accountable and what is the data scope? |
| Cryptoperiod | How long may it create new ciphertexts/signatures? |
| Rotation | How is new material generated and rolled out to consumers? |
| Compromise response | If a key is weak, how must it be replaced and data migrated? |
| IAM/audit | Who creates, approves, uses, and independently audits? |

### 16.1. Keys Generated Inside an HSM

An HSM can generate and keep KEKs/private signing keys **inside a hardware boundary**, enforcing non-exportability and permissioned operations. Yet an over-privileged principal with Sign/Decrypt rights can still **abuse the HSM as an oracle**. IAM, SoD, owners, logging, and business authorization remain indispensable.

### 16.2. Importing a Weak Key Does Not Make It Strong

If a DEK is computed via SHA-256 of a keyword and then imported into KMS, the provider only protects material within its boundary—**it adds zero entropy to the DEK**. KMS wrapping cannot make data already encrypted under a guessable DEK confidential.

### 16.3. Never Build a Master Key from a Human-Memorized "Secret Phrase"

A company-wide master keyword creates a **single point of compromise** with poor version, permission, and recovery control. When a system needs a master/KEK, generate it from an approved source and manage it inside KMS/HSM with a clear lifecycle.

## 17. Scoped Key Separation to Shrink Blast Radius

Even strongly generated keys carry high risk if shared across all environments and purposes. Separate:

- **Environments:** production separate from staging and development.
- **Tenant/dataset/object:** scaled to sensitivity, rotation needs, and threat model.
- **Purpose:** AES DEK distinct from HMAC, KEK, signing, and agreement keys.
- **Version:** rotation must generate fresh material, not just swap aliases.
- **Cryptoperiod:** halt creating new protections once expired.
- **Traffic direction/epoch:** labeled subkeys in channel-protection protocols.

### 17.1. Different Keys Do Not Mean Unpredictable Keys

~~~text
tenant-1 -> SHA256("tenant-1")
tenant-2 -> SHA256("tenant-2")
tenant-3 -> SHA256("tenant-3")
~~~

The three outputs differ yet can all be recomputed once the pattern is known. **Uniqueness** and **unpredictability** are separate properties. `tenantId` belongs in **authorization and AAD/context** when appropriate—never as a secret source.

## 18. Connecting GenerateKey to the Full Lifecycle

~~~mermaid
flowchart LR
    A["Purpose, owner, algorithm"] --> B["Generate strong key"]
    B --> C["Register key ID/version"]
    C --> D["Protect and provision via IAM"]
    D --> E["Use within purpose and nonce rules"]
    E --> F["Rotate new material + cutover"]
    F --> G["Retire / Revoke"]
    G --> H["Dependency review + Destroy"]
    I["Inventory and audit"] --> C
    I --> E
    I --> F
    I --> H
~~~

| Stage | Predictable-Key Risk | Control |
|---|---|---|
| Define | Picking a shared password for convenience | Purpose, algorithm, origin, strength policy |
| Generate | SHA-256 of keyword, Random/fixed seed | CSPRNG/KeyGenerator/KMS/HSM |
| Provision | Plaintext key committed to Git/image | Secret channels, non-exportable where appropriate |
| Storage | Plaintext DEK beside ciphertext | Envelope encryption/KEK boundary |
| Use | Shared key across tenants or repeated GCM nonces | Key scope, nonce schedule, limits |
| Rotate | Renaming an alias only | New material version, migration |
| Revoke | Weak key remains guessable after Disable | Replace secret and update public trust if needed |
| Destroy | Deleting KEK while encrypted DEKs remain | Dependency inventory, retention, backup evidence |

**Key registries require** provider, owner, key ID/material version, algorithm, purpose, origin, cryptoperiod, creation time, allowed operations, and state. This metadata locates all keys generated during a faulty RNG window.

## 19. Policy-as-Code: Blocking Predictable Key Sources

A logical policy might look like this. It is **not native configuration for any specific cloud KMS**:

~~~yaml
policyName: secure-key-generation
policyVersion: 1
generation:
  allowedOrigins:
    - APPROVED_CSPRNG
    - APPROVED_KMS
    - APPROVED_HSM
  forbidHumanSelectedKeyword: true
  forbidHashOfPredictableMetadata: true
  forbidNonCryptographicPrng: true
  forbidFixedSeedForProduction: true
  requireAlgorithmSpecificKeyGenerator: true
  requireOwnerUsageAndVersion: true
passwordBasedEncryption:
  requireApprovedPasswordKdf: true
  requireRandomPerObjectSalt: true
  requireKdfParametersAndVersion: true
  requireAuthenticatedEncryption: true
operations:
  requireLeastPrivilegeIam: true
  prohibitSecretMaterialInLogs: true
  requireAudit: true
incidentResponse:
  identifyWeakOriginKeyVersions: true
  replaceKeysFromWeakSources: true
  prohibitDestructionWithoutDependencyReview: true
~~~

**Policy-as-code helps only when enforced** via CI/static analysis, provisioning workflows, IAM/KMS guards, auditing, and tests. A YAML file does not automatically guarantee existing keys are strong.

### 19.1. Code Review and Automated Controls

- Flag paths like **MessageDigest(password/tenantId) → SecretKeySpec**.
- Detect Random/ThreadLocalRandom/Math.random used to generate secrets.
- Check for hardcoded key bytes, deterministic seeds, secrets in Git/images.
- Require key origin/provenance on ImportKey operations.
- Deny Delete/ChangePolicy permissions to services that only Encrypt/Decrypt.
- Verify owner, usage, version, and state before Activation.

**Never treat every SHA-256 call as a bug.** SHA-256 is validly used in signatures, hashes, HKDF/HMAC, transcripts, and integrity checks; inspect **data origin and the role of the result**.

## 20. Auditing and Key Inventory to Detect Weak Generation Sources

| Metadata Group | Example Fields | Meaning |
|---|---|---|
| Identity | provider, account, region, key ID/version | Pinpoint exact material |
| Origin | generated/imported, provider/keygen path | Distinguish source |
| Parameters | algorithm, size/curve, purpose | Verify policy compliance |
| Accountability | owner, requester, approver, service | Clear ownership |
| Lifecycle | created, activated, rotation due, state | Scope affected windows |
| Dependencies | encrypted DEKs, datasets, certificate refs | Execute migration |
| IAM | principals, grants, policy changes | Assess abuse |
| Audit events | Generate/Import, Encrypt/Sign/Unwrap | Bound incidents |
| Exceptions | source attestation, risk approval | Track residual risk |

**Never store plaintext DEKs/KEKs, private keys, HMAC secrets, seeds/CSPRNG states, passwords, or bearer tokens in audits.**

A weak key generator can still emit 1,000 distinct keys; **finding no collisions does not prove sufficient entropy**. Evaluate providers, entropy sources, initialization environments, provenance, and appropriate test mechanisms.

## 21. Responding When Active Keys Were Generated from Predictable Keywords

An audit discovers that **production DEKs** were created via SHA-256 of a team-chosen shared phrase. Even though the system encrypted millions of records, DEK confidentiality **can no longer be rated at 256 random bits**, and is bounded by guessable phrases.

**Do not simply swap the code line to SecureRandom and close the incident.** Legacy ciphertexts, signatures, encrypted DEKs, or backups may still depend on the weak material.

### 21.1. Controlled Runbook

~~~mermaid
flowchart TD
    A["Detect predictable key generation"] --> B["Scope formula, versions, time window"]
    B --> C["Halt new creation and stop weak keys for Encrypt/Sign"]
    C --> D["Inventory data, backups, key references, consumers"]
    D --> E["Generate new keys from approved source"]
    E --> F["Cutover writers/signers/consumers"]
    F --> G{"Key type?"}
    G -->|DEK| H["Re-encrypt affected data"]
    G -->|KEK| I["Rewrap DEKs and assess exposed DEKs"]
    G -->|Signing/HMAC| J["Replace keys and update trust/consumers"]
    H --> K["Verify integrity, restore, IAM"]
    I --> K
    J --> K
    K --> L["Retire/revoke legacy; incident audit"]
~~~

Operational steps:

1. **Identify** the old formula, keyword source, app versions, and key IDs/material versions.
2. **Scope** production/staging, tenants, datasets, signing flows, MAC APIs, and rollout windows.
3. **Assess guessability** where an adversary holds ciphertexts/tags, public keys, or other verifiers.
4. **Containment:** block new ciphertexts/signatures using weak keys, tighten IAM as needed; do not rush destruction before recovery paths exist.
5. **Generate replacements:** use approved CSPRNG/KMS/HSM and algorithms; create **genuinely new material**, not alias swaps.
6. **Migration:** by key type:
   - **Weak DEK:** evaluate **re-encrypting data** under a new DEK.
   - **Weak KEK:** rewrap encrypted DEKs and check whether plaintext DEKs could have been deduced/exposed to decide on re-encryption.
   - **Weak HMAC/PSK:** issue new secrets, update all MAC verifiers and replay controls.
   - **Weak private signing key:** issue new key pair, distribute public trust/JWKS/certs, handle historical signatures/tokens.
7. **Verification:** test decrypt/verify, backup restores, key version mapping, IAM, AAD/nonces, consumers, and audits.
8. **Lifecycle:** retire/revoke per incident; destroy old material only after clearing dependencies, retention, and provider evidence.
9. **Post-incident review:** determine potentially exposed data, notification duties, fix code paths, and add CI/policy guards.

### 21.2. Rotating Keys Today Does Not Make Already-Leaked Data Secret Again

If an adversary already deduced the weak key and captured ciphertexts, they may have decrypted the data prior to migration. **Re-encryption** protects new data or uncaptured copies, yet cannot erase information the adversary already learned.

If a weak private signing key was deduced, an adversary can sign **outside the KMS/HSM**, so calling DisableKey at one provider is not enough; update all verifiers and trust anchors.

### 21.3. Do Not Lose Data When Destroying Old Keys

Encrypted DEKs and ciphertexts may sit in backups, archives, or DR. Never delete KEKs/DEKs prior to dependency inventories, restore tests, and retention checks. Distinguish **ScheduleDelete** from **actually DESTROYED**.

## 22. Case Study: Using `tenantId` to Create AES Keys in a Java Platform

A multi-tenant platform implemented:

~~~text
tenantId = "shop-42"
DEK = SHA256(UTF8(tenantId))
AES-GCM encrypt documents belonging to that tenant
~~~

The team assumed **"a different key per tenant"** sufficed for data isolation. In reality, tenant IDs appeared in URLs, logs, and API responses, letting anyone **compute the DEK directly**.

### 22.1. Independent Failures

| Issue | Impact |
|---|---|
| DEK derived from tenantId | Key is guessable or directly computable |
| Missing key ID/version | Rotation and historical reads are difficult |
| No encrypted DEK/KEK management | Lacks protection boundary for key material |
| Long-lived shared DEK | Risk rises with unbounded usage/nonces |
| Uncoordinated multi-writer nonces | Possible AES-GCM nonce collisions |
| Service holds access to all tenants | Credential compromise causes huge blast radius |
| No owner or audit | No lifecycle accountability |

### 22.2. Replacement Architecture

~~~mermaid
flowchart TD
    R["Authenticated request"] --> A["Authorization: tenant, object, purpose"]
    A --> K["KMS: GenerateDataKey under suitable KEK"]
    K --> D["Random DEK"]
    D --> E["AES-GCM with non-repeating nonce"]
    X["Document plaintext"] --> E
    E --> C["Ciphertext + tag + nonce"]
    K --> W["Encrypted DEK + KEK reference/version"]
    C --> S["Storage: tenant-scoped data"]
    W --> S
    A --> L["Audit: tenant, owner, key version"]
    K --> L
~~~

New design:

- **`tenantId` is purely authorization metadata**, never a secret.
- **DEKs are generated securely**, independent of tenant names.
- **KEKs inside KMS/HSM** guard DEKs per permission, without exporting raw KEKs.
- **Key IDs/versions** enable historical data reads and rotation.
- **AAD** can bind tenant/object/version into data authentication per protocol, while still enforcing business authorization.
- **Nonce uniqueness** must be ensured per DEK across retries, restarts, and multiple writers.

### 22.3. Data Migration

1. Catalog records encrypted under the old formula and identify data formats/versions.
2. Block all new Encrypt calls using `tenantId`-derived DEKs.
3. Generate new DEKs per defined scope (object/dataset/tenant).
4. Decrypt old records in a controlled workflow, verifying AEAD tags and AAD.
5. Re-encrypt data under new DEKs with fresh nonces and metadata.
6. Verify integrity, readability, backup restores, and retry job states.
7. Audit and investigate whether legacy data could have been decrypted by adversaries.
8. Prevent recurrence of the old formula via CI/static checks and key provenance reviews.

**Replacing `tenantId` with a longer string solves nothing.** Secrets must be generated cryptographically, never derived from public identifiers.

## 23. Case Study: Offline File Protected by a Passphrase

A desktop app needs to encrypt documents so users can reopen them with a passphrase even offline without KMS. Here **password-based encryption can make sense**, yet carries inherent limits.

Reference design:

1. Accept the password via a secure UI; never log it or put it in URLs.
2. Generate a **random DEK** for the file.
3. Generate a **unique salt**; derive a key-wrapping key from the password using Argon2id/scrypt/PBKDF2 per policy.
4. Wrap the DEK using properly designed authenticated key wrapping/AEAD with appropriate nonce/format.
5. Encrypt the file with AEAD under the DEK; manage AAD, tag, and nonce.
6. Store encrypted DEK, salt, KDF algorithm/cost/version, nonce, tag, and ciphertext.
7. When opening, cap untrusted KDF parameters to prevent DoS, derive KEK from password, and unwrap DEK.
8. Wrong password or bad authentication tag must **reject plaintext**.
9. Design backups/recovery if needed; if both password and recovery path are lost, data can be lost.
10. When changing passwords, **rewrap the DEK** without re-encrypting if the DEK wasn't exposed. If old password-derived KEK/DEK leaked, re-evaluate scope.

**Core takeaway:** an adversary holding the encrypted file can still guess passwords offline. KDF cost raises effort, yet cannot turn a common password into a 256-bit secret. Where UX allows, support randomly generated passphrases and discourage password reuse.

## 24. Common Mistakes

| Mistake | Why Wrong | Fix |
|---|---|---|
| SHA-256 of "secret" as AES key | Long hash adds zero entropy | KeyGenerator/CSPRNG/KMS |
| SHA-256(password) then AES-GCM | Trivial offline dictionary attack | Password-based KDF when passwords are truly required |
| Iterated hashing of a keyword | Same tiny candidate set | Never pick keywords as secret sources |
| Base64 of app name as key | Encoding creates no randomness | Algorithm-appropriate key generation |
| Random.nextBytes for secrets | Not a CSPRNG | SecureRandom/KeyGenerator |
| Seeding from timestamp/constant | Guessable, reproducible | Provider/OS entropy, never weak manual seeds |
| Sharing keys across prod and staging | Lower-env leak exposes production | Isolate key material by environment |
| Using tenantId as DEK | IDs are often observable | Use IDs for IAM/AAD, never as secrets |
| Arbitrary UUIDs replacing key generators | UUID format makes no key-strength/format promise | Use standard key-generation APIs |
| Fixed AES-GCM nonce | (key, nonce) reuse breaks AEAD | Per-key nonce schedule |
| Plaintext DEK stored next to ciphertext | Data and key leak together | Envelope encryption |
| Importing weak key into HSM assuming it becomes strong | Adds zero entropy to material | Generate new key from trusted source |
| Rewrapping a leaked DEK and calling it safe | Adversary still holds/deduces DEK | Replace DEK, evaluate re-encryption |
| Changing only alias on rotation | Old material may still be active | Generate new material version |
| Only disabling a weak signing key | Adversary can sign off-HSM | Revoke trust, update verifiers |
| Using one key for AES and HMAC | Mixes purposes, widens distribution risk | Key separation |
| Logging SecretKey.getEncoded() | Exposes plaintext key material | Log only metadata and references |
| Not storing salt/KDF params | Cannot re-derive to decrypt | Persist version, salt, parameters |
| Thinking KDF fixes common passwords | KDF only raises per-guess cost | Password quality and threat model |
| Updating code without migrating data | Old ciphertexts stay under weak keys | Re-encrypt/rewrap and restore |
| Deleting KEK immediately upon finding bug | Loses dependent DEKs/backups | Containment and dependency review |

## 25. Testing Key Generation Quality and Policies

| Scenario | Expectation |
|---|---|
| Generate AES-256 with standard KeyGenerator | Right algorithm/length, policy-usable |
| Create key from public keyword | Static/policy review warns, blocks production |
| Single-pass password hash used as AES key | Caught by static/policy review |
| Fixed seed in Random | Blocked or alerted |
| SecureRandom/KMS unavailable | Fail-safe, no weak fallback |
| ImportKey lacking provenance | Reviewed and approved, or rejected |
| ExportKey on non-exportable key | Denied by provider/IAM |
| Encryptor calls ChangeKeyPolicy/DeleteKey | Blocked and audited |
| Staging principal calls production KEK | Denied by scope |
| DEK derived from tenantId | Review flags predictable source |
| Duplicate AES-GCM nonce under same DEK | Prevented from reuse by design |
| Tamper with AAD or ciphertext tag | Decrypt fails; zero plaintext output |
| Password-based KEK with unique salt | Sufficient metadata to re-derive |
| Generating new salt when opening old file | Test proves design flaw |
| Weak password with ciphertext/tag | Threat model documents offline dictionary risk |
| Oversized KDF parameters from untrusted file | Bounded to prevent resource exhaustion |
| Signing key generated via KeyPairGenerator | Sign/Verify passes, public key has trust binding |
| Weak signing key discovered | Key rotation and verifier migration executed |
| Routine KEK rotation, uncompromised DEK | Rewrap and restore tested |
| Compromised DEK yet only rewrapped | Workflow flags unresolved DEK exposure |
| KEK still has dependent encrypted DEKs | Destruction guard denies |
| GenerateKey audit | Logs actor, origin, key ID/version, zero material |
| VM snapshot/restore | RNG/nonce states assessed post-recovery |
| Migrated data | New ciphertexts verified, backups restorable |
| 1,000 unique keys | **Do not conclude** strong entropy is proven |

**Functional correctness does not prove unpredictability.** AES-GCM round-trip passing only shows encryption and decryption used consistent keys and metadata.

## 26. Self-Check Questions

**Question 1. Why does SHA-256 of a short keyword not produce a strong AES-256 key?**

**Answer:** Because the candidate space remains bounded by the guessable keyword. A 256-bit digest does not increase entropy.

**Question 2. If picking uniformly from 10,000 words, roughly what is the maximum entropy?**

**Answer:** \(\log_2(10000)\approx13.3\) bits—far below an AES-128/256 random key.

**Question 3. Is a 32-character human-invented password guaranteed stronger than 16 bytes from a CSPRNG?**

**Answer:** Not necessarily. A long yet common or structured sentence can still be guessable; character count does not prove entropy.

**Question 4. Does a random salt turn a weak password into a 256-bit secret?**

**Answer:** No. Salts separate outputs and block shared precomputation; they add zero secret entropy to the password.

**Question 5. What problem does a password-based KDF solve?**

**Answer:** Increases guessing cost and derives keys from passwords with proper salts/parameters when passwords are required; never replaces a CSPRNG.

**Question 6. Is HKDF a dictionary-attack defense for weak passwords?**

**Answer:** No. HKDF expects input keying material with sufficient entropy, not designed as a password-hardening KDF.

**Question 7. Can `java.util.Random` be used to create AES keys?**

**Answer:** No. Use `SecureRandom`/`KeyGenerator` or an appropriate KMS/HSM.

**Question 8. Can UUIDv4 replace KeyGenerator for all algorithms?**

**Answer:** No. UUID is not a key-generation API guaranteeing algorithm formats, key usage, and security strengths.

**Question 9. Does an HSM turn an imported weak key into a strong one?**

**Answer:** No. An HSM protects storage and usage inside a trust domain; it cannot increase the key's past entropy.

**Question 10. When a weak DEK is compromised, is changing the wrapping KEK enough?**

**Answer:** No. An adversary can still deduce or keep the DEK; typically requires replacing the DEK and re-encrypting.

**Question 11. Can an ECDSA private key derived from a keyword be attacked when the public key is known?**

**Answer:** Yes. Adversaries test candidate private scalars and compare resulting public keys offline.

**Question 12. Does a different key per tenant prove keys are unpredictable?**

**Answer:** No. Keys derived from different `tenantId` values can still be computed directly.

**Question 13. When generating a fresh DEK, can a GCM nonce used under an old key be used?**

**Answer:** Nonces must be unique **per key**; under a new independent key, nonce space starts fresh per key, yet must never repeat under that same key across restarts/multi-writers.

**Question 14. How should offline files be encrypted with a password?**

**Answer:** Use a policy-compliant password-based KDF, salt/params/version, authenticated encryption, and recognize offline dictionary limits.

**Question 15. Why is fixing `GenerateKey` code insufficient once large amounts of data exist under weak keys?**

**Answer:** Legacy ciphertexts/signatures/backups still rely on weak material. You need inventory, migration, trust updates, restore tests, and exposure investigation.

## 27. Implementation Checklist and Takeaways

Before taking key generation to production:

- **Purpose:** Defined Encrypt/Decrypt, HMAC, Sign/Verify, Wrap/Unwrap, or KeyAgreement?
- **Algorithm:** Selected AES size, RSA modulus, EC curve, and provider per policy?
- **Randomness:** Used CSPRNG/DRBG/OS RNG or KMS/HSM; eliminated keywords, timestamps, `Random`, and fixed seeds?
- **Entropy:** Distinguished digest length from source entropy; avoided equating encoding/hashing with fresh secrecy?
- **Human input:** Does the business truly need a human-memorized password? If not, generate random DEKs.
- **Password derivation:** When unavoidable, used proper KDF, per-item salt, cost policy, AEAD, and versioned metadata?
- **HKDF:** Used only in key schedules with suitable secrets, never substituting for password KDFs?
- **Key purpose:** Separated DEK, KEK, HMAC, signing, and agreement keys?
- **Scope:** Separated environments, tenants, data domains, and material versions?
- **KMS/HSM:** Verified origin, exportability, IAM/grants, auditing, APIs, and provider behavior?
- **Envelope encryption:** Random DEKs, protected KEKs, encrypted DEKs and key references persisted properly?
- **AES-GCM:** Nonce uniqueness, tags, AAD, and per-DEK usage limits managed?
- **Asymmetric keys:** Standard KeyPairGenerator, secret private keys, trust-bound public keys?
- **Lifecycle:** Defined owner, key ID/version, cryptoperiod, rotation, revocation, backups, and destruction?
- **Audit:** Never logged key bytes/seeds/passwords while keeping complete investigative metadata?
- **CI guards:** Caught `SHA256(keyword)`, `Random` for secrets, hardcoded material, and unprovenanced imports?
- **Incident response:** Able to locate affected ciphertexts, encrypted DEKs, backups, signatures, and consumers if a generator fails?
- **Migration:** Clear distinction among rewrapping KEKs, replacing DEKs/re-encrypting, and revoking signing trust?
- **Verification:** Tested negative IAM, nonces, KDF metadata, provider failures, restores, and stale consumers?
- **Destruction:** Never destroyed material with live dependencies, and retained provider destruction evidence?

**Remember:** **"Do not generate keys from predictable keywords"** is a foundational principle of application cryptography. **Hashing, Base64, salts, or naming something an "AES-256 key" never manufactures secret entropy.** When a new key is needed, use a **CSPRNG/KeyGenerator or KMS/HSM** matched to algorithm and scope; use **password-based KDFs** only when passwords are truly mandatory, acknowledging offline guessing limits. Pair this with **key inventory, DEK/KEK, envelope encryption, IAM, auditing, rotation, revocation, and incident response** to keep keys secure from generation through destruction.
