# Cryptographically secure random (CSPRNG)

> **Chapter:** Secure randomness  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — exploring the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to protect keys securely.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **cryptographically secure randomness**, **entropy**, and **CSPRNG/DRBG**, distinguishing them from ordinary pseudorandom number generators.
2. Recognize why `Math.random()`, `java.util.Random`, `ThreadLocalRandom`, or time-based seeds are unsuitable for generating **keys, tokens, or secrets**.
3. Distinguish **unpredictability** from **uniqueness**; understand the specific requirements of keys, session tokens, password salts, IVs/nonces, RSA-PSS salts, and ECDSA nonces.
4. Use **`java.security.SecureRandom`** appropriately; select random bytes, bounded integers, and AES keys without building a custom generator.
5. Understand the relationship between **entropy sources, DRBGs, seeds, reseeding, evolving state**, and the limits of "256-bit random" claims.
6. Analyze risks from VM snapshots, container cloning, faulty RNGs, uncontrolled libraries, and key operational procedures.
7. Connect randomness to **KMS/HSM, DEK/KEK, envelope encryption, key lifecycle, access management, backup, auditing, and incident response**.
8. Design tests and checklists to detect RNG misuse without mistakenly believing statistical tests can prove cryptographic security.

## 2. What is Cryptographically Secure Randomness?

**Cryptographically secure randomness** is output from a random source or generation mechanism that satisfies appropriate cryptographic requirements, especially **unpredictability** against an adversary even if they may know many prior outputs and know the algorithm in use.

In many applications, the operating system collects **entropy** from appropriate sources and uses it to initialize and replenish the state of a **CSPRNG** (*cryptographically secure pseudorandom number generator*). Applications call the API provided by the operating system or library rather than guessing entropy or inventing an algorithm themselves.

For example, an AES-256 key consisting of **32 bytes** can only carry an appropriate level of uncertainty if it is obtained from a secure key generation source. Those same 32 bytes, if created by repeating a predictable timestamp, **still have a length of 256 bits, yet their actual unpredictability can be very low**.

### 2.1. Example: Why "Looking Random" Is Not Enough

```text
token A: 5f81a3e930b04c71...
token B: 37bd004a1d4b9f82...
token C: 8ca199fb004be735...
```

The three tokens above appear to follow no pattern. However, **observing a few output strings does not prove** they came from a secure RNG. They could have been generated from:

- A CSPRNG seeded from the operating system: more appropriate for secrets if configured properly.
- An ordinary PRNG seeded with the current epoch second: an attacker can exhaust a small seed space.
- A homemade encoded counter: may have structure or be predictable.
- An algorithmically strong CSPRNG suffering from a **repeated seed or state snapshot**: outputs may repeat across machines.

**Do not judge the security level of randomness by eye.** What must be examined are the **entropy source, generator design, seeding/reseeding, operational state, and how the output is used**.

### 2.2. Terms to Distinguish

| Term | Meaning | Notes |
| --- | --- | --- |
| **Randomness** | Property of uncertainty/randomness according to a defined model | Not synonymous with every byte "looking different" |
| **Entropy source** | Component that collects unpredictable variation from the environment or hardware | Requires quality assessment, health checks, and bias handling |
| **TRNG** | Random generator based on physical phenomena | Physical sources can also fail, drift, or be influenced |
| **PRNG** | Pseudorandom generator with state/seed that produces a sequence algorithmically | Can repeat and be predicted if the seed/state is known |
| **CSPRNG** | PRNG with cryptographic properties designed to resist output prediction | Still requires a sufficiently strong seed and proper operation |
| **DRBG** | *Deterministic Random Bit Generator*: standard term often used for standardized CSPRNGs | For example, designs in NIST SP 800-90A |
| **Seed** | Input material used to initialize generator state | A guessable seed creates risk regardless of output length |
| **Reseed** | Replenishing entropy / reinitializing state by design | May support recovery from certain forms of state compromise |
| **Nonce/IV** | A "number used once" or initialization parameter in a cryptographic protocol | May require **uniqueness**, **unpredictability**, or both depending on the mode |
| **Salt** | Value used to differentiate inputs in KDFs/password hashing | Usually **not secret**, but must match the scheme's properties |

**A TRNG is not automatically better than a CSPRNG** for every problem. Systems typically combine an entropy source with health checks and a standardized DRBG mechanism to produce large quantities of random bytes of appropriate quality.

## 3. Why Are Ordinary PRNGs Not Secure Enough?

In Java, APIs such as `Math.random()`, `Random`, `ThreadLocalRandom`, and `SplittableRandom` primarily serve simulations, non-sensitive randomized selection, load distribution, or statistical algorithms. They **do not have an appropriate security contract** for generating keys or secrets.

### 3.1. Insecure Example

```java
// DO NOT use for API tokens, temporary passwords, or cryptographic keys.
java.util.Random rng = new java.util.Random(System.currentTimeMillis());
long resetToken = rng.nextLong();
```

Issues include:

1. **A time-based seed** can be narrowed down if the attacker knows when the system generated the token.
2. `java.util.Random` is an ordinary pseudorandom generator, not designed for cryptographic unpredictability.
3. A `long` value has at most **64 bits of representation**; if used as an authentication token, actual security also depends on the generator's real entropy and issuance characteristics.
4. If the endpoint lacks rate limiting or TTL, an attacker gains additional opportunities to guess tokens.
5. Using a "random-looking" `UUID` is not a reason to bypass requirements for random source, length, distribution policy, and storage.

Even if `Random` produces a byte sequence that looks uniformly distributed, an attacker can predict the sequence if they know enough state or deduce the seed through design weaknesses.

### 3.2. Do Not "Fix" a Weak PRNG by Hashing It

A flawed workaround is:

```text
weakSeed = currentTimeMillis()
weakRandomBytes = Random(weakSeed).nextBytes(32)
candidateKey = SHA256(weakRandomBytes)
```

SHA-256 can disperse the output superficially, but it **does not create entropy from guessable information**. If an attacker can enumerate the possible seeds, they can still try each seed and compute the corresponding SHA-256 hash.

Similarly, **Base64, hex, UUID formatting, XORing with a constant, or concatenating multiple timestamps** does not turn a guessable input into a strong key.

### 3.3. When Are Ordinary PRNGs Allowed?

Ordinary PRNGs can be suitable for **simulations, non-sensitive algorithm testing, randomized sorting, demo dummy data, game logic, or sampling** when there is no requirement for secrecy or resistance against an active adversary.

A good design boundary:

> **If an attacker predicting the output would help them authenticate, decrypt, forge, choose a key, hijack a session, or bypass authorization, use an approved CSPRNG and treat the entire lifecycle of the output as part of security.**

## 4. Entropy: Uncertainty Differs from String Length

**Entropy** describes the amount of uncertainty in a random variable under a probability model. When generating secrets, what matters is not just the number of output bits, but **the likelihood that an attacker guesses correctly**.

A useful quantity is **min-entropy**:

\[
H_{\infty}(X) = -\log_2\left(\max_x P[X=x]\right)
\]

If a variable is chosen uniformly from \(2^{128}\) values, the probability of guessing correctly in a single attempt is \(2^{-128}\), and the min-entropy is 128 bits. If a "256-bit seed" actually has only one million possibilities because it was taken from a clock, its uncertainty **does not magically become 256 bits**.

### 4.1. A "256-Bit Key" Does Not Automatically Have 256 Bits of Entropy

Consider four ways of creating the same 32-byte key:

| Generation method | Output length | Security assessment |
| --- | --- | --- |
| CSPRNG properly initialized from adequate entropy | 32 bytes | Can support AES-256 key goals per policy and generator limits |
| `SHA256(timestamp)` | 32 bytes | Timestamp can be guessed; key does not achieve desired unpredictability |
| Repeating one random byte 32 times | 32 bytes | At most 256 possibilities if only that byte varies; very weak |
| User password UTF-8 encoded then truncated/padded to 32 bytes | 32 bytes | Quality depends on password entropy; not a random key generation method |

Beyond source entropy, security depends on the algorithm, key size, DRBG limits, and key material exposure risks.

### 4.2. Entropy Sources Are Typically Processed Across Multiple Layers

```mermaid
flowchart TD
    A["Platform entropy sources<br/>devices, OS, hardware depending on environment"] --> B["Entropy assessment/collection and conditioning"]
    B --> C["CSPRNG/DRBG state initialization"]
    C --> D["Generate random bytes for application"]
    B -.->|Reseed per capability/design| C
    D --> E["Generate DEK/keys"]
    D --> F["Tokens/reset secrets"]
    D --> G["Salts/nonces where appropriate"]
    D --> H["Ephemeral cryptographic material"]
```

This diagram is a **conceptual model**, not an exact depiction of any specific OS, JDK provider, or HSM architecture.

- Entropy sources may include **health checks** to detect failures or abnormal distributions.
- A DRBG uses internal state to produce byte sequences with expected cryptographic properties.
- Some systems have a **reseed** mechanism or rely on the OS random service; implementation details depend on the platform.
- **Do not assume** internal seed/reseed details inside a provider solely from the `SecureRandom` API name.

### 4.3. You Cannot "Extract Entropy" from Predictable Variables

The following sources **must not be treated as standalone secure cryptographic seeds**:

- System time, microsecond/nanosecond clocks.
- PID, process/thread ID, MAC address, IP address, container name.
- Counters or sequence IDs.
- Manually entered strings, hashes of birthdates, or organization names.
- Values from `Math.random()` or `java.util.Random`.
- A constant hardcoded in source code or a public environment variable.

A system may use public values as **context** for a KDF or non-secret data, but they must not be called secret entropy if an attacker can predict them.

## 5. Key Security Properties of a CSPRNG

### 5.1. Unpredictability: Resistance to Predicting Undisclosed Outputs

Assuming a secure generator and a valid seed, even an attacker who knows the algorithm should not be able to compute future output bytes solely from a number of observed prior outputs.

For example, if a server issues recovery tokens from a CSPRNG, an attacker knowing one account's token **must not be able to feasibly deduce the next token** for another account.

### 5.2. Backtracking Resistance: Protecting Past Outputs

In some DRBG designs, **backtracking resistance** means that if the current state is compromised, an attacker cannot use that state to deduce outputs generated **before the time of compromise**, under the design's security conditions.

This **does not mean** past tokens already stored in plaintext or leaked in logs suddenly become protected; nor does it guarantee every CSPRNG/provider implements the exact same property.

### 5.3. Prediction Resistance: Limiting Impact on Future Outputs

**Prediction resistance** generally relates to the ability to inject fresh entropy into the generator during random generation to reduce the risk of predicting future outputs after a prior state compromise.

Do not claim an RNG has prediction resistance simply because the library has a `nextBytes` method or because the API is called multiple times. You must inspect **the standard, implementation, reseed settings, and operational environment**.

### 5.4. Uniqueness: Distinct from Unpredictability

An output can be **unpredictable yet still have a probability of collision**, especially when a system allocates a very large number of values. Conversely, an incrementing counter can be **unique yet completely predictable**.

| Use case | Unpredictable? | Unique? |
| --- | --- | --- |
| Session/bearer token | **Required** | Avoid collisions; uniqueness can be checked via storage |
| Password-reset token | **Required** | Enforce one-time use and avoid collisions |
| AES-GCM nonce | Not required to be secret or unpredictable per GCM design | **Must never be reused with the same key** |
| AES-CBC IV when using CBC for confidentiality | **Must be unpredictable per mode security requirements** | Must follow mode rules; typically generated fresh each time |
| Password salt | Does not need to be secret | Should be randomly per-record / rarely collide per scheme |
| Database auto-increment ID | Not by default | Typically needs uniqueness, but is not a secret |
| ECDSA per-signature `k` | **Must be secure per scheme** (random or standard deterministic) | Must never undergo dangerous reuse under the same signing key |

**Choosing "random" does not replace collision-prevention design.** For AES-GCM, reusing the same key and nonce can break confidentiality and authenticity guarantees, even if each nonce was originally drawn from a good RNG.

## 6. CSPRNG/DRBG in Standards

A core group of documents is commonly used to design and evaluate cryptographic randomness components:

- **NIST SP 800-90A:** specifies DRBG mechanisms based on cryptographic primitives; distinguishes instantiation, generation, and reseeding.
- **NIST SP 800-90B:** guidance on entropy sources and entropy quality estimation, including appropriate health tests.
- **NIST SP 800-90C:** guidance on combining entropy sources and DRBGs in random bit generator constructions.
- **RFC 4086:** recommendations on randomness requirements for security; avoid weak or ad-hoc entropy.
- **NIST SP 800-57:** principles for key generation and lifecycle management.

When a system requires a **cryptographic module validated/evaluated under a specific standard**, "code calls `SecureRandom`" **does not by itself prove compliance**. You must verify the build, provider, operating mode, and applicable certification/evaluation scope.

### 6.1. Examples of DRBG Families

Well-known mechanisms in DRBG literature include designs based on:

- Cryptographic hash functions (**Hash_DRBG**).
- HMAC (**HMAC_DRBG**).
- Block ciphers in an appropriate mode (**CTR_DRBG**).

These are **algorithmic constructions**; correct implementation requires managing entropy, state, security strength, request limits, and reseeding according to specification.

**Do not write a custom "AES-CTR random generator"** just because AES-CTR can produce a random-looking byte stream. A standard DRBG consists of more than just an encryption operation; it includes seeding rules, state updates, request limits, error handling, and security evaluation.

### 6.2. Random Output Is Not Equivalent to an Entropy Source

Once a DRBG has an initialized state, it can output many bytes. However, those bytes are **not fresh entropy** in the sense of an independent physical source. Taking CSPRNG output to "reseed itself" does not add new environmental entropy.

Do not take `SHA256(SecureRandom.nextBytes(...))` and claim it "adds 256 bits of entropy." Hashing can be a valid step in an approved design, but it cannot independently create uncertainty beyond the existing source.

## 7. Java: Using `SecureRandom` to Generate Secrets

In Java, `java.security.SecureRandom` is the API for generating cryptographically strong pseudorandom numbers according to configured providers. For most applications, use **this API or an approved provider/KMS key generation API**, rather than `Random`.

Example secret generation:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class Tokens {
    private static final SecureRandom RNG = new SecureRandom();

    private Tokens() {}

    public static String newResetToken() {
        byte[] secret = new byte[32]; // 256 bits of representation.
        RNG.nextBytes(secret);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);
    }
}
```

Notes:

- `new SecureRandom()` selects an implementation/provider based on the Java environment; you must ensure the runtime is a trusted platform configured per policy.
- `RNG.nextBytes(...)` uses the cryptographic generator; do not manually seed from timestamps.
- Base64url **is only an encoding**, adding no entropy; output security depends on the **32 actually generated bytes**.
- This token is a **bearer secret**: anyone holding it can perform the authorized action, so its lifecycle, storage, and replay protection must be controlled.
- Do not log tokens or place tokens in URLs where they can leak via referrers, proxies, or analytics; if reset links are used, design transport and logging appropriately.

### 7.1. `getInstanceStrong()` Is Not Default-Better in All Cases

Java provides `SecureRandom.getInstanceStrong()` to select an algorithm configured as strong by environment policy. Depending on the provider and OS, that choice **may wait/block** or have performance characteristics unsuitable for high-throughput request paths.

**Do not blindly replace every `new SecureRandom()` with `getInstanceStrong()`.** You must understand the deployment environment and evaluate the provider, latency, initialization behavior, entropy status, and policy requirements before deciding.

### 7.2. `setSeed(...)` Does Not Make a Weak Seed Secure

The following example **is not a way to strengthen an RNG**:

```java
SecureRandom rng = new SecureRandom();
rng.setSeed(System.currentTimeMillis()); // Does not add reliable new entropy.
```

Seed mixing/initialization behavior depends on the provider and when it is called; in many providers, `setSeed` may **supplement** state rather than replace the entire system seed. However, **do not make security assumptions** that a timestamp makes the system "more random" or that `setSeed` is always harmless across all providers. For typical applications, let the OS/provider handle secure initialization.

In particular, **do not initialize a pure CSPRNG with a hardcoded seed** and use it in production. Reproducible test data is valuable in test environments, but must be completely isolated from real secret generation workflows.

### 7.3. Should You Share a Single `SecureRandom` Instance?

A single `SecureRandom` instance can be reused across a Java application under the thread-safety contracts of modern providers; JCA itself works with providers that satisfy synchronization rules according to their implementation capabilities.

Creating **multiple instances with the same fixed seed** is insecure. At the same time, do not invent global locks or custom concurrency wrappers without measuring provider throughput. Testing on the target JDK/provider/infrastructure remains essential.

If the platform uses multiple JVMs or containers, rely on the seeding mechanism of each process/platform and assess **clone/snapshot** risks; do not attempt to fix this by adding a PID to the seed and treating it as sufficient.

## 8. Java Examples: Tokens, Salts, AES Keys, and Bounded Random Numbers

The following Java snippet brings together common uses of `SecureRandom`. It is a technical example that **does not replace IAM/KMS policies, key storage, auditing, or authentication protocols**.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class SecureRandomRecipes {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int RESET_TOKEN_BYTES = 32;
    private static final int SALT_BYTES = 16;

    private SecureRandomRecipes() {}

    // Secret bearer token; store token verifier/hash and TTL server-side if needed.
    public static String resetToken() {
        byte[] token = new byte[RESET_TOKEN_BYTES];
        RNG.nextBytes(token);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(token);
    }

    // Salt is not secret, but must be generated freshly per password record.
    public static byte[] newPasswordSalt() {
        byte[] salt = new byte[SALT_BYTES];
        RNG.nextBytes(salt);
        return salt;
    }

    // Generate an AES-256 key using KeyGenerator and the provider's CSPRNG.
    public static SecretKey newAes256Key()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    // Uniform index selection in [0, bound).
    // Do NOT use: nextInt() % bound.
    public static int uniformIndex(int bound) {
        if (bound <= 0) {
            throw new IllegalArgumentException("bound must be positive");
        }
        return RNG.nextInt(bound);
    }
}
```

### 8.1. Explanation of Each Choice

**32-byte random token:** provides up to 256 bits of representation value when sourced appropriately. Practical security still depends on entropy, lifetime, attempt limits, delivery channel, storage, and token permissions. **Being 32 bytes long does not make it secure** if the application leaks the token in logs.

**16-byte salt:** generally large enough for many password hashing schemes, though you should follow the API and recommendations of the library in use. A salt **is not a pepper**, does not need to be kept secret, and is not used like an AES key.

**AES-256 key:** `KeyGenerator` creates a `SecretKey`; in this example, the key may reside in application memory. **Do not assume the key is held inside an HSM or is non-exportable** just because the code uses `KeyGenerator`. For systems requiring strict key protection, DEKs or KEKs should be generated and managed through KMS/HSM under an appropriate model.

**Uniform index selection:** `SecureRandom.nextInt(bound)` provides an API for bounded index selection without manual modulo arithmetic. Using `randomInt % n` can introduce **modulo bias**, and if `randomInt` is negative it can also produce invalid indices.

### 8.2. Example of Modulo Bias

Suppose a source uniformly returns integers from 0 to 255 (256 values). If choosing among three options using `x % 3`:

- Outcome 0 occurs for 86 values.
- Outcome 1 occurs for 85 values.
- Outcome 2 occurs for 85 values.

The proportions are not strictly equal because **256 is not divisible by 3**. In cryptographic applications such as generating token characters from a custom alphabet, small biases can accumulate or degrade desired uniformity.

Use an unbiased bounded sampling API, or a properly designed and tested **rejection sampling** algorithm. Do not take random bytes and compute `% alphabet.length` just for shorter code when exact distribution uniformity is required.

### 8.3. Generating Asymmetric Key Pairs

An RSA/EC/EdDSA key pair also requires an appropriate random source, but key generation must use approved APIs and providers. Keys must have **the strength, parameters, and purpose appropriate to the scheme**, not just "generate random bytes and stuff them into a private key."

Example RSA key pair generation using an illustrative profile:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;

SecureRandom rng = new SecureRandom();
KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
generator.initialize(3072, rng); // 3072 is an illustrative profile.
KeyPair pair = generator.generateKeyPair();

// Protect pair.getPrivate() under key management procedures.
// pair.getPublic() can be published after appropriate identity binding.
```

In systems with an HSM, private keys may need to be **generated inside the HSM** via a provider and key handle to prevent export. Do not call `pair.getPrivate().getEncoded()` and write it to an unencrypted file simply because the API permits it.

## 9. CSPRNG Across Specific Use Cases

There is no single "random" requirement applicable to every value. The desired properties of each type must be identified:

| Output | Typically appropriate generation method | Mandatory properties / caveats |
| --- | --- | --- |
| **DEK / symmetric key** | KMS/HSM or approved CSPRNG/KeyGenerator | Unpredictable, proper key length, export restrictions, lifecycle governance |
| **RSA/ECC private key** | Approved KeyPairGenerator/provider/HSM | Standard key generation algorithm, valid parameters, strong entropy |
| **Session token / refresh token** | CSPRNG with sufficient bytes, safely encoded | Unpredictable, TTL, one-time/rotation per model, leak and reuse protection |
| **Password-reset secret** | CSPRNG + store verifier/hash on server | Unpredictable, bound to user/action, TTL, attempt limits |
| **Password salt** | CSPRNG or appropriate password KDF API | Unique value per hash, does not need hiding |
| **AES-GCM nonce** | Properly designed unique counter/ID or bounded RNG | **No reuse under same key**, multi-instance and encryption count management |
| **AES-CBC IV** | Per mode rules, usually from CSPRNG | Must be **unpredictable** for CBC modes protecting sensitive data |
| **RSA-PSS salt** | Signing library following scheme/profile | Correct length/properties; do not substitute password salts |
| **RSA-OAEP seed/randomness** | Asymmetric encryption library | Scheme-compliant randomness, never fixed |
| **ECDSA per-signature `k`** | Signer/HSM per standard or compliant deterministic ECDSA | Reusing or predicting `k` can leak the private key |
| **Ed25519** | Standard library seed/key generation; Ed25519 signing rules | Do not add a manual random `k` like ECDSA |
| **HPKE ephemeral secret** | Tested KEM/HPKE library | Valid ephemeral key, generated per scheme, no policy-violating reuse |
| **Public request ID** | ID generator meeting uniqueness requirements | Do not use as a credential without entropy and authorization analysis |
| **Application-level anti-replay nonce** | Counter, CSPRNG, or appropriate unique identifier | Requires **checking consumed state**; randomness alone does not stop replay |

### 9.1. Secrets Differ from Identifiers

An identifier may need to be **unique** without needing to be **secret**. For instance, an incrementing order number can be a fine ID if the system does not rely on the ID being unguessable to protect access rights.

Conversely, a **password reset token** is a capability/bearer secret: an attacker who guesses or steals it can perform a sensitive action. When generating tokens, **unpredictability** must be treated as a primary requirement in addition to uniqueness.

**Do not use "unguessable URLs" as a substitute for authorization.** Even if a resource ID is generated by a CSPRNG, the endpoint must still verify whether the user is authorized to read the object.

### 9.2. Salt for Password Hashing

When using **Argon2id, scrypt, bcrypt, or PBKDF2**, the salt should be generated using the scheme's API or recommendations, uniquely per record. The salt can be stored alongside the verifier because it **is not a secret**.

Password hashing requires an appropriate **work factor/memory cost** and policy. A CSPRNG salt does not turn raw `SHA256(password)` into a secure password KDF.

### 9.3. Entropy When Deriving Keys

Some applications use a KDF to **derive keys from a master key/seed** by context. In that case, the KDF algorithm does not independently create additional entropy: security depends on **the entropy of the source key** and domain separation design.

For example, `HKDF(masterKey, salt, info)` can produce multiple purpose-specific keys under an approved structure; however, if `masterKey` only came from a timestamp or a weak password, the output will not automatically have the unpredictability of a key generated from a standard CSPRNG.

**Do not casually use CSPRNG output as a user password or vice versa.** Each type of secret requires its own KDF, encoding, and policy.

## 10. Common Pitfall: Random AES-GCM Nonces

**AES-GCM** is a widely used AEAD mode. A critical parameter is the **nonce/IV**, commonly 96 bits in standard designs.

Under the same AEAD key, **a nonce must never be reused**. A good cryptographic RNG makes nonces unpredictable and properly distributed, but **does not strictly guarantee zero collisions** across very large numbers of calls.

### 10.1. Collision Probability of Random Nonces

If \(q\) nonces are chosen uniformly and independently from a space of \(2^{96}\) values, an approximation for the probability of at least one colliding pair when the probability is small is:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{97}}
\]

This is a simple **birthday bound** model. It shows that collision probability grows roughly with the **square of the number of generations**, not linearly.

Therefore:

- Do not treat calling `SecureRandom.nextBytes(new byte[12])` as **proof that a nonce will never collide**.
- Evaluate limits on the number of encryptions **under the same key** according to NIST SP 800-38D and the specific configuration.
- If the design uses a **counter nonce**, it must allocate uniquely across multiple instances, persist across restarts/rollbacks, and enforce counter limits.
- If using **random nonces**, enforce invocation limits and evaluate collision probability/data volume accordingly—do not use indefinitely.
- Do not reuse a (key, nonce) pair during job retries, VM copies, or snapshot restores.

### 10.2. A Nonce Need Not Be Kept Secret

In GCM, the nonce can be stored **publicly alongside the ciphertext**. What protects the data is the **secret key**, the mode configuration, and ensuring the nonce is never reused against the rules.

In CBC, the IV has different requirements: **unpredictability** is crucial for confidentiality-oriented CBC usage. Do not apply the rule "a GCM nonce only needs to be unique" to every mode.

### 10.3. Example with a Per-Object DEK

Suppose a system encrypts each file with a **fresh DEK from KMS** and generates a random GCM nonce:

```text
file A -> DEK-A (new) + nonce-A -> ciphertext-A
file B -> DEK-B (new) + nonce-B -> ciphertext-B
file C -> DEK-C (new) + nonce-C -> ciphertext-C
```

Because each object uses a fresh DEK, per-key nonce management is simpler than reusing one shared DEK across millions of objects. However, the system must still ensure **the DEK is genuinely fresh/unpredictable**, avoid accidental reuse of the same DEK, and store the nonce/tag/metadata for decryption.

This is an architectural decision about **key scope and envelope encryption**, not merely a choice of random function.

## 11. Randomness in Digital Signatures and Asymmetric Cryptography

### 11.1. Private Key Generation

In RSA, EC, and many other schemes, the private key must be generated using standard algorithms from **appropriate random material**. If a key is generated from a guessable seed, an attacker can attempt to regenerate the key pair and forge signatures or decrypt data.

A large key length **does not compensate for a weak seed source**. Generating RSA-3072 from a tiny seed space can still introduce severe risk.

### 11.2. ECDSA Nonce `k`

ECDSA uses a secret value for each signature. If two signatures are produced under the same private key with **the same `k`** under typical conditions, or if `k` is predictable, an attacker can recover the private key from the signatures.

Consequences:

- Do not use `java.util.Random`, time, or a simple counter to generate `k`.
- Prefer a **signer library or HSM** with a standard implementation and suitable entropy.
- Some designs use **deterministic ECDSA** per RFC 6979, where `k` is derived according to rules from the key and message hash. **Deterministic** here does not mean "insecure"; it is designed to avoid relying on a weak per-signature random draw.
- Do not implement RFC 6979 or ECDSA signing from raw primitives when standard libraries are available.

### 11.3. RSA-PSS and RSA-OAEP

Schemes like **RSA-PSS** (signatures) and **RSA-OAEP** (encryption) use random components according to their standard mechanisms.

Signers/encryptors should use standard APIs and trusted providers, never setting a fixed random seed for testing and carrying that configuration into production. Test suites can use test vectors with fixed inputs, but **real signing/encryption workflows must adhere to the scheme's randomness requirements**.

### 11.4. HPKE and Ephemeral Keys

In **HPKE**, the KEM may generate ephemeral key material during encapsulation. If the ephemeral secret generator is predictable or reused improperly, message confidentiality can be degraded. A compliant HPKE implementation must be used rather than wiring ECDH to `Random`.

Even with good randomness, HPKE Base mode **does not inherently authenticate sender identity**; authentication and authorization must be handled by appropriate modes and policies.

## 12. Connecting CSPRNG to KMS, HSM, and Envelope Encryption

### 12.1. DEK Generation Flow in KMS

In envelope encryption, applications typically use a **DEK** to encrypt data and a **KEK/master key** to wrap the DEK. A KMS may provide a DEK generation API that returns:

- A **temporary** plaintext DEK for an authorized component to encrypt/decrypt.
- A **wrapped DEK** (DEK encrypted under the KEK) to store alongside the ciphertext.

```mermaid
sequenceDiagram
    participant APP as Authorized Workload
    participant KMS as KMS/HSM (KEY hierarchy)
    participant DB as Data store
    APP->>KMS: Request data key using workload identity
    KMS->>KMS: Generate DEK with managed RNG/DRBG
    KMS-->>APP: Temporary plaintext DEK + wrapped DEK
    APP->>APP: AEAD encrypt data, compliant nonce/AAD
    APP->>DB: Store ciphertext + nonce/tag + wrapped DEK
    Note over APP: Limit lifetime of plaintext DEK
    APP->>DB: When reading: fetch ciphertext + wrapped DEK
    DB-->>APP: Encrypted object and metadata
    APP->>KMS: Unwrap DEK per policy
    KMS-->>APP: DEK for authorized workload
    APP->>APP: AEAD decrypt and verify tag/AAD
```

This is a conceptual model; not every KMS returns a plaintext DEK or offers the exact same API. An HSM may perform operations inside a trusted boundary to restrict key export.

### 12.2. Why Must RNG and Key Governance Go Together?

Even a DEK generated from a strong CSPRNG can still be compromised if:

- The DEK is logged in requests or traces.
- The application or database stores the plaintext DEK instead of the wrapped DEK.
- A service account has `Decrypt/Unwrap` permissions across all tenants' DEKs.
- The master key/KEK is exported and stored in configuration.
- A VM snapshot contains plaintext DEKs and is shared without controls.
- Backups store ciphertext but lose the ability to use the KEK for unwrapping.

**Secure random generation is only the beginning of the key lifecycle.** Access control, key usage, rotation, auditing, backup, and secure destruction are all essential.

### 12.3. KMS/HSM Does Not Guarantee Every Application Output Is Secure

If an application obtains DEKs from a KMS yet generates reset tokens with `Math.random()`, the reset tokens remain predictable. If an HSM protects an RSA private key yet the application generates duplicate AES-GCM nonces, AEAD can still lose security.

Every place requiring randomness must be inventoried **by purpose**, rather than relying solely on the fact that the organization "uses an HSM."

### 12.4. Separation of Duties and Auditing

Permissions should be separated:

| Role | Required permissions | Risk when overly broad |
| --- | --- | --- |
| **Key owner** | Approve key type, purpose, limits, and lifecycle | Should not automatically be able to decrypt data |
| **KMS/HSM admin** | Configure modules, policies, create/modify resources per approval | Can abuse access if also granted unwrap permission |
| **Application workload** | Generate DEKs and use the right key for its specific business purpose | Easily abused if granted delete/export/policy-edit permissions |
| **Auditor/SOC** | Read non-secret logs and alerts | Does not need key generation or export permissions |
| **Incident responder** | Investigate and revoke permissions within incident scope | Break-glass access requires time limits, approval, and post-incident review |

Logs should show **who generated/used which key, which resource, when, and the outcome** within provider capabilities. **Never log raw entropy state, secret seeds, plaintext DEKs/KEKs, or sensitive tokens.**

## 13. Operational Traps: Containers, VMs, Snapshots, Forks, and Restarts

An RNG with a sound algorithm can still fail if **its state is cloned or its deployment environment is misconfigured**.

### 13.1. State Cloning/Snapshotting

Suppose a VM or process is snapshotted after the generator has been initialized. If two clones resume from **the same RNG state** without a mechanism to guarantee entropy re-collection or state refresh, they can produce identical output sequences.

Potential consequences:

- Two containers generate the same reset token or session secret.
- (Key, nonce) pairs repeat across clones.
- Two devices generate the same private key when images/seeds are fixed.
- Duplicate ECDSA nonces expose the private signing key under dangerous conditions.

**Do not assume** every JVM snapshot suffers from this bug; modern OSes/providers may have defenses. However, when using process snapshots, VM templates, fork semantics, or bulk-flashed IoT devices, you must **verify empirically** how that platform's RNG behaves.

### 13.2. Simultaneously Starting Containers

Creating multiple containers from the same image **does not automatically mean** they share the same seed. Typically each container relies on the operating system's random mechanism. What is concerning is:

- Hardcoding a seed in the image or config.
- Using a custom pseudorandom generator seeded only with a timestamp.
- Restoring a memory snapshot containing RNG state.
- A custom entropy generator failing to receive sufficient entropy at startup.
- Embedded devices or VM snapshots with unverified random initialization.

**Do not fix this by adding a container ID to a timestamp.** Use an approved OS/provider RNG, verify its version, and test clone/restore workflows if the product relies on them.

### 13.3. Newly Booted Devices and Unready Entropy

Some environments/devices take time for entropy sources to initialize fully. Systems should understand the platform's **error or blocking behavior** and must not fall back to a weak PRNG simply to serve requests faster.

When the random source is not ready:

1. **Fail closed** on tasks requiring secret, key, or token generation.
2. Implement retry/recovery mechanisms per platform guidance.
3. Record status/metrics without logging state or secrets.
4. Investigate the platform issue before reopening sensitive operations.

## 14. Application Design: Separating RNG Sources and Usage

A controllable design typically separates into three layers:

```mermaid
flowchart TD
    A["Approved RNG provider<br/>OS / Java SecureRandom / KMS / HSM"] --> B["Crypto service / key generation"]
    A --> C["Token service"]
    A --> D["Salt/nonce allocation"]
    B --> E["DEK, key pair, wrapping"]
    C --> F["Session token, reset capability"]
    D --> G["Password verifier, AEAD metadata"]
    E --> H["Key inventory + access policy + audit"]
    F --> I["TTL, hashing, one-time use, anti-replay"]
    G --> J["Uniqueness limits, key scope, format version"]
```

**Not every random value requires a KMS call.** A KMS typically incurs cost/latency and is designed for key management operations; session tokens can be generated from a local CSPRNG if the threat model and runtime permit. What matters is **using the right layer for the right purpose**, rather than funneling everything into an overly privileged service.

### 14.1. Do Not Manually Split or Expand Entropy with Custom Algorithms

If an application needs multiple subkeys from a master secret, use a **suitable specified KDF** with domain separation. If an application needs a long random sequence, use the CSPRNG API within the limits/operating modes supported by the provider.

Do not write:

```text
random = SHA256(seed || counter++)
```

and call it a "CSPRNG" for production without an evaluated foundation. Having a strong hash does not cover seeding, state updates, backtracking/prediction resistance, or entropy health checks.

### 14.2. When to Use a Deterministic Seed?

In unit tests or simulations, reproducible outputs can be helpful. **However**:

- Use deterministic test-only RNGs exclusively in flows that **do not generate production secrets**.
- Do not expose a `fixedSeed` toggle via an environment variable that operators might accidentally enable in production.
- Do not rely on `new SecureRandom(fixedSeed)` to yield identical test byte sequences across different providers/JDKs; providers can process seeds differently.
- When test vectors are needed for cryptographic algorithms, test directly against **fixed standard vector inputs** rather than turning production RNGs deterministic.
- Use structural tests, behavioral tests, and test vector/negative test suites instead of hardcoding seeds on real token-issuing endpoints.

## 15. RNG Security Incidents and Response Steps

### 15.1. Warning Signs

- Identical reset/session tokens generated across separate issuances where policy forbids it.
- Discovery of `Random` or `Math.random()` in secret/key generation paths.
- Hardcoded seeds in source code, CI/CD, images, or production configs.
- Duplicate key pairs across multiple devices without an authorized key-sharing process.
- Two cloned VMs continuing to generate the same nonce/key sequence after restore.
- Entropy source or DRBG provider reporting errors or health test failures.
- Incidents of duplicate ECDSA nonces or AES-GCM (key, nonce) reuse.
- Unreviewed KMS/HSM firmware, RNG capability, or policy changes.
- New cryptographic artifacts suddenly showing collisions outside statistical/threat-model expectations.

**Do not assert every collision is proof of a broken RNG**, as probabilistic collisions or allocation bugs can occur; however, collisions in data requiring uniqueness (especially AEAD key+nonce) must be treated as an event requiring investigation.

### 15.2. Response Workflow When RNG Weakness Is Suspected

```mermaid
flowchart TD
    A["Detect weak RNG / duplicate seed / cloned state"] --> B["Scope timeframe, processes, keys, and data"]
    B --> C["Halt unsafe secret generation path, preserve evidence"]
    C --> D["Remediate provider/entropy source and test"]
    D --> E{"Were secrets generated that risk being guessed?"}
    E -->|"Tokens/credentials"| F["Invalidate tokens, revoke sessions, reissue"]
    E -->|"Encryption keys"| G["Generate new DEK/KEK; assess re-encrypt/rewrap and backups"]
    E -->|"Signing keys"| H["Revoke/replace keys, assess signatures and certificates"]
    F --> I["Review permissions, audit logs, notify as required"]
    G --> I
    H --> I
    I --> J["Add controls and conduct drills to prevent recurrence"]
```

Actions must be driven by **scope and evidence**:

- **Weak tokens:** invalidate affected tokens, terminate relevant sessions, and generate new tokens from a secure source.
- **Weak/guessable DEKs:** merely rotating the KEK and rewrapping **does not make the old DEK secret**; you may need to generate a new DEK and **re-encrypt the data**.
- **Weak asymmetric private keys:** evaluate replacing key pairs and updating public keys, certificates, or trust directories.
- **Exposed/reused ECDSA nonces:** assess the risk of private key recovery; revoke/replace the signing key and investigate generated signatures.
- **AES-GCM key+nonce reuse:** assess the confidentiality and integrity of processed data and rotate keys as needed.

Do not delete old keys during recovery **if backups or ciphertexts still depend on them**, until a migration plan and retention approval are in place. At the same time, stop using compromised/at-risk keys to protect new data.

### 15.3. Forensics Notes

An RNG incident can allow an attacker to **recreate secrets** without ever stealing key material or calling KMS. Therefore, reviewing only "who called Decrypt" logs may be **insufficient** to determine the scope of affected data.

Collect evidence of software/provider versions, seed configurations, initialization timestamps, image/snapshot lineage, deployment history, key lifecycles, and ciphertext/token metadata; **do not publish raw seeds or secrets** in general incident reports.

## 16. RNG Testing and Quality Controls

### 16.1. Do Not Use Statistical Tests as Proof of Cryptographic Security

Tests such as:

- Counting 0/1 bits.
- Checking byte frequency distributions.
- Searching for overly frequent repeating sequences.
- Simple correlation tests.

can catch **some gross failures**. However, a weak PRNG can still pass many statistical tests, while a short truly random sequence can occasionally exhibit a few "ugly" patterns.

**An output sequence that looks random or passes statistical tests does not prove a CSPRNG is secure.** You must evaluate design/provider, entropy sources, configuration, updates, and operational limits.

### 16.2. Recommended Technical Tests

| Check | How to perform | Expectation |
| --- | --- | --- |
| **Code review** | Search for `Math.random`, `Random`, `ThreadLocalRandom` in secret generation paths | Not used for sensitive keys/tokens/nonces |
| **Provider** | Inspect runtime JDK, SecureRandom provider, actual algorithm | Matches approved environment and policy |
| **Token length** | Decode base64url token and check byte count | Matches designed length |
| **Token scope** | Test TTL, one-time use, invalidation, hashed storage | Reused or expired tokens are rejected |
| **Salt** | Generate hashes for two users with the same password and compare metadata | Fresh salt and different verifier per scheme |
| **Unbiased sampling** | Review use of `nextInt(bound)` or rejection sampling | No modulo bias from naive range truncation |
| **AEAD nonce** | Test allocation across multiple instances, retries, and rollbacks | No path that reuses a nonce under the same key |
| **Key material** | Verify key length, algorithm, DEK/KEK scope | Policy-compliant, never hardcoded |
| **VM snapshot** | Rehearse clone/restore on target platform | No duplicate keys/tokens/nonces due to cloned state |
| **RNG failure** | Simulate provider error where environment allows | Fail closed; no fallback to `Random` |
| **Secret exposure** | Audit logs, traces, crash dumps, memory exposure as feasible | No leaked keys/seeds/tokens |
| **Backup/DR** | Restore ciphertext and key access permissions | No data loss or recreation of old keys from weak seeds |
| **Incident runbook** | Drill detection of duplicate seeds and weak keys | Able to isolate, rotate, and remediate affected data |

### 16.3. Uniqueness Checks at the Data Layer

For tokens/IDs requiring uniqueness, database uniqueness constraints and regeneration on collision can be used. However, **do not treat DB retries as a safeguard for a weak CSPRNG**: if the random source is predictable, an attacker can still guess non-colliding tokens.

For AES-GCM nonces, handling collisions after ciphertext has already been published **may be too late**. Architecture must prevent reuse **before encryption and publication**; if counters are used, they must be persistently stored/allocated per key and environment.

### 16.4. Observing Production Without Leaking Secrets

Metrics and logs should focus on:

- Approved provider/runtime versions and configurations.
- RNG API/entropy source errors and platform-provided health check statuses.
- Volume of key/token generation requests, latency, and error rates.
- Detected collision/duplicate token counts.
- KMS/HSM quota and rate-limit status.
- Key service policy and permission changes.
- Clone, snapshot restore, container restart, and image version events.
- Nonce/key scope errors or anomalous GCM authentication failures.

**Never output seeds/state, raw keys, plaintext tokens, supposedly secret nonces, or passwords to logs.** GCM nonces are usually public, yet logging ciphertext/metadata still needs to align with information-protection policies and data-correlation risks.

## 17. Case Study: Token-Issuing Service and Invoice Encryption

A SaaS application has two critical flows:

1. **AuthService** generates password-reset tokens for users to reset passwords.
2. **BillingService** encrypts invoices with AES-GCM using a KMS-managed DEK.

The development team discovers that AuthService uses `new Random(System.currentTimeMillis())` to create tokens, and BillingService uses a **counter nonce starting at 0 per instance** while sharing a single DEK.

### 17.1. AuthService Risk Analysis

An attacker who knows the approximate timeframe when a token was issued can enumerate plausible seeds and deduce the token generated by the ordinary PRNG. If the endpoint allows multiple token attempts or tokens remain valid for long periods, account takeover risk rises.

**Remediation:**

- Switch tokens to a **CSPRNG** with sufficient bytes for the security target.
- Enforce **TTL, one-time use, binding to the exact user and action**, and invalidation after reset.
- Store a **token hash/verifier** instead of the plaintext token in the database to limit impact if the database is read.
- Apply rate limiting, login/recovery controls, and alerting.
- Delete/invalidate older potentially guessable tokens and investigate suspicious usages.
- Avoid logging tokens in HTTP access logs, tracing, or email analytics beyond necessary scope.

### 17.2. BillingService Risk Analysis

If instances **share a DEK** yet each starts its GCM nonce from 0, they can encrypt multiple files with **the same (DEK, nonce) pair**. This is a dangerous flaw, even when the DEK is securely generated by KMS.

**Possible remediations to consider:**

1. **A fresh DEK per file/object** from KMS under an envelope encryption design.
2. Or design **unique per-key nonce allocation** across all instances that persists across restarts; namespace/counter partitioning can be used if properly analyzed.
3. Store complete nonce/tag, wrapped DEK, and key reference per object.
4. Enforce KMS/tenant IAM controls rather than merely swapping the nonce API.
5. Assess data already processed under duplicate (key, nonce) pairs; do not treat a code fix as resolving historical exposure.

### 17.3. Target Design

```mermaid
flowchart LR
    U["Password reset request"] --> A["AuthService"]
    A --> R["SecureRandom: generate sufficient-entropy token"]
    R --> T["Store token verifier + TTL, one-time"]
    B["Invoice needing encryption"] --> S["BillingService"]
    S --> K["KMS generates new DEK / wraps DEK"]
    K --> E["AEAD encrypt with compliant nonce"]
    E --> DB["Ciphertext + wrapped DEK + nonce/tag"]
```

Both services **require a secure random source**, yet their output usage requirements differ:

- AuthService requires **unpredictable tokens**.
- BillingService requires **unpredictable keys** and **no nonce reuse under the same key**.
- Both require **authorization, lifecycle management, auditing, backup/DR, and incident response**.

## 18. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Math.random()` for API secrets | Guessable tokens or no cryptographic guarantee | Use `SecureRandom` / approved APIs |
| Seeding `Random` with a timestamp | Small seed space an attacker can search | Never use ordinary PRNGs for secrets |
| Hashing weak random output with SHA-256 | Adds no real entropy | Use proper entropy / CSPRNG |
| Building a custom DRBG from hashes/counters | No verified basis for state/reseed/limits | Use standard providers/DRBGs |
| Hardcoding seeds for reproducible production tokens | Tokens/keys may repeat after restarts/deploys | Isolate test mode; forbid fixed production seeds |
| Choosing `getInstanceStrong()` regardless of environment | May cause uncontrolled blocking/latency | Evaluate provider and requirements |
| Calling `setSeed(System.currentTimeMillis())` to "add entropy" | Wrong entropy model; can foster false assumptions | Let the provider manage seeding |
| Equating 256-bit output with 256-bit entropy | Misjudging key security strength | Assess source entropy and generator |
| Using `random % n` | Modulo bias or invalid indices | Use `nextInt(bound)` / rejection sampling |
| Assuming random nonces can never collide | Risk of AEAD key+nonce reuse | Design uniqueness, per-key limits, monitoring |
| Using local counter nonces with a shared DEK | Nonce collisions across instances/restarts | Coordinate allocation or split DEKs |
| Applying AES-GCM rules to CBC IVs | May lack unpredictability | Follow the specific mode/standard for IVs |
| Using random salts but hashing passwords with single-round SHA-256 | Offline cracking remains cheap | Use appropriate Argon2id/scrypt/bcrypt/PBKDF2 |
| Generating ECC/RSA keys from arbitrary bytes | Invalid or weak keys | Use standard `KeyPairGenerator`/KMS/HSM |
| Using ordinary RNG for ECDSA `k` | Risk of exposing private signing key | Standard signer/HSM, RFC-compliant random or deterministic `k` |
| Snapshotting/copying RNG state | Key/token sequences may repeat | Evaluate platform clone/fork/reseed behavior |
| Ignoring entropy/provider errors | Insecure fallback or hung service | Fail closed, alert, and recover |
| Logging keys/seeds/tokens for debugging | Secret leakage despite strong RNG | Redaction, least privilege, metadata auditing |
| Using non-exportable keys while letting workloads unwrap all DEKs | API abuse even without raw key export | Least privilege, tenant scoping, rate limits |
| Rotating KEK when DEKs came from weak seeds | Old DEKs remain guessable | Replace DEKs and re-encrypt at-risk data |

## 19. Self-Check Exercises

**Q1.** An application generates an AES-256 key via `SHA256(System.currentTimeMillis())`. The key is 256 bits long; is it as unpredictable as a random AES-256 key?

**Hint:** No. Output length cannot increase the entropy of a timestamp. An attacker can try candidate timestamps to deduce the key.

**Q2.** A team runs `java.util.Random` output through SHA-512 before putting it into a token. Does this become a CSPRNG?

**Hint:** No. Hashing creates no new entropy if the seed or input sequence is predictable. Use an approved cryptographic source from the start.

**Q3.** A 32-byte reset token is generated with `SecureRandom`, yet the system gives it a 30-day lifetime and logs the raw token to analytics. Why is it still risky?

**Hint:** High entropy does not prevent a token from being stolen. You need a reasonable TTL, one-time use, log redaction, attempt limits, and authorization.

**Q4.** A system generates random 96-bit AES-GCM nonces for millions of objects under the same DEK. Can it guarantee zero collisions?

**Hint:** No. Randomness lowers collision probability rather than guaranteeing uniqueness. Evaluate the birthday bound, per-key limits, and nonce management policy.

**Q5.** Why can an incrementing counter suit some GCM nonces yet be unsuitable for bearer tokens?

**Hint:** A nonce requires uniqueness within a key's scope; a token requires unpredictability. A counter is predictable and insufficient for tokens.

**Q6.** Two users share the same password and the same Argon2id setup, with separate generated salts. Must the hashes match? Does the salt need to be secret?

**Hint:** No. Different salts normally yield different verifiers; salts are not secret, though they must be generated per scheme and per record.

**Q7.** A company initializes many IoT devices from the same image and a fixed CSPRNG seed. What is the risk?

**Hint:** Devices may generate duplicate keys or tokens due to identical state. Devices need distinct per-device entropy and secure provisioning/reseeding workflows.

**Q8.** A service creates DEKs via KMS, yet generates ECDSA nonces `k` with `Math.random()`. Does the HSM protect the signing key from this flaw?

**Hint:** No. A weak `k` source can expose the signing key; a compliant signer/HSM must handle ECDSA. KMS protection of DEKs cannot safeguard a separate signing flow.

**Q9.** A DRBG's output passes all bit-frequency tests. Is that enough to declare the generator secure?

**Hint:** No. You must evaluate the algorithm, source entropy, seeding, reseeding, implementation/provider, and state lifecycle; statistical tests only catch certain defects.

**Q10.** A service suspects its DEKs were created from a guessable seed. If it rotates the master KEK and rewraps all DEKs, is the data now secure?

**Hint:** Not necessarily, because the old plaintext DEKs may still be guessable. Evaluate generating new DEKs, re-encrypting, and handling backups/historical ciphertexts.

**Q11.** Why is `SecureRandom.nextInt(10)` generally preferable to `Math.abs(random.nextInt()) % 10` for picking token indices?

**Hint:** The range-bounding mechanism of `nextInt(bound)` avoids modulo bias from naive range truncation; `Math.abs(Integer.MIN_VALUE)` can also remain negative. You must also ensure the underlying source is `SecureRandom`.

**Q12.** An application calls `SecureRandom.getInstanceStrong()` on every HTTP request and occasionally stalls. What is the right approach?

**Hint:** Inspect the provider and blocking/latency behavior of the "strong" choice; evaluate an approved `SecureRandom` configuration suited to the workload rather than switching to a weak PRNG.

**Q13.** Do an HSM or KMS prevent all RNG flaws in an application?

**Hint:** No. An HSM/KMS can generate or protect keys within its API scope, but cannot fix an application that creates tokens with an ordinary PRNG, reuses GCM nonces, or leaks secrets.

**Q14.** Two VM snapshots hold the exact same CSPRNG state prior to key generation. What must be verified?

**Hint:** The OS/provider's RNG behavior upon clone/restore, reseeding capabilities, and potential output duplication. Do not assume safety or unsafety solely because "it is a VM"; test the actual platform and procedures.

## 20. Takeaways

1. **A CSPRNG is a pseudorandom generation mechanism for cryptographic purposes**, requiring proper entropy initialization and operation. "Random-looking" output is not proof of security.
2. **Length differs from entropy.** A 256-bit key derived from a predictable timestamp still lacks the unpredictability of a properly generated random key.
3. **Never use ordinary PRNGs for secrets:** avoid `Math.random()`, `Random`, `ThreadLocalRandom`, fixed seeds, and hashed timestamps; use `SecureRandom` or approved KMS/HSM APIs.
4. **Uniqueness differs from unpredictability.** Tokens require unpredictability; AES-GCM nonces must never repeat under the same key; password salts need not be secret; ECDSA nonce `k` has extremely sensitive requirements.
5. **Java `SecureRandom` is an API, not a whole-system certification.** You must evaluate the JDK/provider, seeding/reseeding, platform snapshots, entropy source errors, and performance.
6. **Key generation must tie into the key lifecycle:** DEK/KEK, KMS/HSM, tenant scoping, access permissions, rotation, backup, auditing, and handling weak or compromised keys.
7. **Do not build custom DRBGs or cryptography from raw primitives.** Use tested standards, providers, and libraries; enforce policy and per-use-case limits.
8. **Statistical tests do not prove a CSPRNG is secure.** Code reviews, threat modeling, uniqueness policy tests, snapshot/restore testing, and auditing together address systemic risk.

### Further Reading

- **NIST SP 800-90A:** Deterministic Random Bit Generator (DRBG) mechanisms.
- **NIST SP 800-90B:** Entropy sources and assessment/health testing.
- **NIST SP 800-90C:** Random bit generator constructions combining entropy sources and DRBGs.
- **RFC 4086 — Randomness Requirements for Security:** principles on entropy and random sources.
- **NIST SP 800-57 Part 1:** key generation, storage, usage, rotation, and lifecycle management.
- **NIST SP 800-38D:** GCM, IV/nonce rules, and usage limits.
- **RFC 6979:** deterministic usage of DSA/ECDSA where applicable.
- **OWASP Cryptographic Storage Cheat Sheet:** choosing primitives, keys, and randomness in applications.
- **OWASP Key Management Cheat Sheet:** key governance, authorization, and secret storage.
- **Java Platform SE — `SecureRandom` and `KeyGenerator` API documentation:** provider selection, entropy, and key creation rules.

In practical deployments, cross-check against the **specific standard versions and providers in use**, compliance mandates, key management policies, and operational environments. This lesson provides design foundations and checklists; specific RNG/DRBG configurations must be verified on the target platform before production deployment.
