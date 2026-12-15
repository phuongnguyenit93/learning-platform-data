# SecureRandom in Java

> **Chapter:** Secure randomness  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is SecureRandom and Why Does It Matter?

**`java.security.SecureRandom`** is Java's API for generating **cryptographically strong pseudorandom numbers** suitable for cryptographic purposes, backed by a cryptographic random number generator (**CSPRNG**) provided by a security provider. Applications can use it to generate secret keys, nonces, salts, tokens, or ephemeral secrets in appropriate formats and lengths.

For example, suppose a system needs an AES-256 key. Generating 32 bytes with `java.util.Random`, `Math.random()`, or a clock-based formula may yield bytes that appear irregular, yet **provides no guarantee of unpredictability against an adversary**. By contrast, a properly configured `SecureRandom` relies on a trusted entropy source and a CSPRNG algorithm designed so an adversary cannot predict subsequent outputs merely by observing earlier outputs.

In the key management module, **randomness quality is the foundation of the entire key lifecycle**. A key generated from a predictable source remains a weak key, even if it is later stored in a KMS, used with AES-GCM, rotated on schedule, or thoroughly audited. Downstream protective controls **cannot compensate for a key having too little entropy at creation**.

### After This Lesson, You Should Be Able to Distinguish

- **Randomness / entropy / CSPRNG / DRBG** and the practical guarantees of each concept.
- When to use `SecureRandom`, `KeyGenerator`, and `KeyPairGenerator`; why not to use `Random` for secrets.
- How to properly generate **secret keys, nonces, IVs, salts, tokens, and OTP codes** by purpose.
- Risks of **weak seeds, nonce reuse, VM snapshots, providers, logging, and key usage limits**.
- The role of `SecureRandom` relative to **KMS/HSM**, envelope encryption, access control, and auditing.

## 2. From Entropy to CSPRNG and DRBG

### 2.1. Randomness Is More Than "Looking Jumbled"

A byte sequence like `A7 F2 91 ...` may look very random yet still be deducible if the generator was initialized from a timestamp, a fixed seed, or a compromised state. In cryptography, two properties are especially important:

1. **Unpredictability:** someone who does not know the secret state cannot feasibly guess bytes that have not yet been generated.
2. **Sufficient entropy in initialization material:** the generator's secret state must come from a genuinely unpredictable source, rather than being built solely from public or easily gathered information.

**Entropy** describes the amount of uncertainty in a source. A 256-bit output string **does not inherently contain 256 bits of entropy** if it is derived from a seed with only a few possibilities. For example, initializing a generator from an approximate timestamp narrows the attack down to the set of candidate timestamps, regardless of how many bytes the output contains.

### 2.2. CSPRNG and DRBG

A **CSPRNG** is a pseudorandom generator that meets security goals such as output unpredictability; a **DRBG** (Deterministic Random Bit Generator) is a class of algorithmically deterministic generators whose internal state is initialized from entropy and may support reseeding.

~~~text
Trusted entropy source (typically from the operating system)
                         |
                         v
            Initialize CSPRNG/DRBG state
                         |
           Generate unpredictable byte stream
                         |
         +---------------+---------------+
         |               |               |
     Secret key         Salt       Token / nonce
~~~

**Deterministic** does not mean insecure: given a sufficiently strong secret state and an appropriately designed algorithm, a DRBG can produce many unpredictable bytes without drawing a fresh byte of physical entropy for every output byte. However, if the state leaks, the outcome depends on the reseed design, backtracking resistance, and provider characteristics.

**Java's `SecureRandom` is an API, not a single algorithm.** The actual algorithm may be determined by the operating system, JDK, and provider. Names like `DRBG`, `NativePRNG`, or `SHA1PRNG` are mechanism/provider names offered by specific environments; do not assume every JDK/OS supports the same names or behaves identically.

### 2.3. A CSPRNG Does Not Replace a KDF

- **CSPRNG:** generates fresh random material when creating secret keys, nonces, salts, or tokens.
- **HKDF:** derives distinct keys from an input secret that already has adequate entropy together with context info.
- **PBKDF2/Argon2id:** turns low-entropy passwords into verifiers or derived keys with higher guessing cost.

Do not use a user password as a **custom seed** for `SecureRandom` instead of PBKDF2/Argon2id. Also do not use a generated key as a source for multiple purposes by manually concatenating strings or adding/subtracting numbers: if domain-separated key derivation is needed, use an appropriate KDF.

## 3. How SecureRandom Differs from Random, ThreadLocalRandom, and UUID

| API / Mechanism | Typical purpose | Use directly for secret keys/tokens? | Notes |
| --- | --- | --- | --- |
| `Math.random()` | Simulations or non-security random logic | **No** | Offers no CSPRNG guarantees |
| `java.util.Random` | Testing, dummy data, non-sensitive statistical algorithms | **No** | State/output can be predicted |
| `ThreadLocalRandom` | High-throughput per-thread random numbers | **No** | Not meant for secret keys, OTPs, or session secrets |
| `SplittableRandom` | Parallel simulations, splittable random streams | **No** | Not a cryptographic primitive |
| `SecureRandom` | Unpredictable bytes/values for cryptographic use | **Yes, with suitable provider and policy** | Must select appropriate length and usage |
| `UUID.randomUUID()` | Version 4 UUID identifiers | Should not be treated as a general key/secret API | UUID v4 has only 122 random bits; remaining bits are format bits |
| `KeyGenerator`, `KeyPairGenerator` | Algorithm-specific key generation | **Yes, when properly configured** | Relies on provider's random source / appropriate `SecureRandom` |

The JDK's `UUID.randomUUID()` uses a strong enough pseudorandom source for UUID purposes, but a UUID **is not equivalent to a 256-bit token**; it must also follow UUID formatting bits. Using a UUID for an ID is one thing; if you want a secret token of a defined security length, generate bytes with `SecureRandom` and encode explicitly.

**Rule:** do not choose an API merely because its name contains "random." Determine whether the goal requires **unpredictability**, **uniqueness**, or both; these are two distinct requirements.

## 4. Instantiating SecureRandom Properly in Java

### 4.1. Typical Usage

For common Java applications, a reasonable starting point is:

~~~java
import java.security.SecureRandom;

public final class RandomBytesExample {
    private static final SecureRandom RNG = new SecureRandom();

    public static byte[] newRandomBytes(int length) {
        if (length <= 0 || length > 4096) {
            throw new IllegalArgumentException("Invalid length");
        }
        byte[] result = new byte[length];
        RNG.nextBytes(result);
        return result;
    }
}
~~~

`new SecureRandom()` picks an implementation from the security providers configured for the runtime. On an updated, properly configured JDK/OS, this is typically the starting point for cryptographic random bytes. **There is no need to manually seed with `System.currentTimeMillis()`, PID, username, or hashes of application data.**

`SecureRandom` can be reused across calls. The API supports cross-thread usage; synchronization and performance details depend on the provider. If an application generates high volumes of random data, benchmark and verify the provider configuration—**do not switch to `ThreadLocalRandom` to "speed it up."**

### 4.2. Is `SecureRandom.getInstanceStrong()` Always Better?

`SecureRandom.getInstanceStrong()` selects an algorithm marked suitable in the Java environment's `securerandom.strongAlgorithms` configuration. Depending on the JDK, OS, and provider, creation or generation **may wait on an entropy source or exhibit different performance characteristics**.

It is **not a mandatory rule** for every nonce, salt, or token, nor does it automatically guarantee "safer than all alternatives" on every machine. Use it when **specific policy mandates it**, after evaluating the provider, potential blocking, and latency impact. For high-throughput request paths, a properly configured `new SecureRandom()` is typically more suitable than repeatedly calling `getInstanceStrong()` without measurement.

### 4.3. DRBG Can Be Explicitly Configured When Needed

Java 9+ supports DRBG mechanisms via APIs related to `DrbgParameters` when offered by a provider. An example of how to **request** a configuration (without guaranteeing every provider supports this exact configuration):

~~~java
import java.security.DrbgParameters;
import java.security.SecureRandom;

public class DrbgExample {
    static SecureRandom createRng() throws Exception {
        return SecureRandom.getInstance(
                "DRBG",
                DrbgParameters.instantiation(
                        128, DrbgParameters.Capability.RESEED_ONLY, null));
    }
}
~~~

Specifying a strength in a DRBG request **does not create entropy out of thin air** and does not override algorithm/provider constraints. When selecting a provider or FIPS mode, check actual deployment requirements and test thoroughly. Avoid specifying algorithm names without knowing their entropy source, limits, reseeding behavior, and certification status if policy requires it.

### 4.4. Do Not Manually Seed for Reproducibility in Production

~~~java
// DO NOT use for secrets:
// SecureRandom rng = new SecureRandom("fixed-seed".getBytes(UTF_8));
// rng.setSeed(System.currentTimeMillis());
~~~

In many providers, `SecureRandom`'s `setSeed` API supplements state with seed data, yet **cannot be relied upon as a portable way to enforce reproducible output across JDKs/providers**; some application-supplied seeding patterns can even degrade input quality if misconfigured. For code that needs repeatable tests, **abstract the random source behind an interface and pass a fake/deterministic generator only in tests**, rather than weakening production key generation.

## 5. Generating Secret Keys and Asymmetric Key Pairs

### 5.1. AES-256

Prefer `KeyGenerator` to generate keys of the proper algorithm and length:

~~~java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public class GenerateAesKey {
    static SecretKey generateAes256(SecureRandom rng) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, rng);
        return generator.generateKey();
    }
}
~~~

With a fresh 256-bit random key and an appropriate random source and provider, the key achieves the target entropy corresponding to its generation; **do not infer key strength merely from the length of a Base64/hex string**. If an application constructs bytes itself, it must use `SecureRandom.nextBytes` with the exact size and `SecretKeySpec`; never use a password or `random.nextLong()` to fill 32 bytes predictably.

**Secure generation alone is not enough:** keys must be provisioned to authorized workloads, stored in protected regions, restricted in encrypt/decrypt permissions, given a cryptoperiod and rotation schedule, and governed by revocation/destruction workflows. Creating a strong key and writing its bytes into `application.properties` or logs still compromises the entire design.

### 5.2. RSA/ECC Keys and Digital Signatures

For RSA, EC, Ed25519, or other schemes, use **`KeyPairGenerator` with an approved algorithm/strength** or a supported KMS/HSM service, rather than computing primes, seeds, or private keys manually.

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;

public class GenerateSigningKey {
    static KeyPair newRsaKeyPair(SecureRandom rng) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, rng);
        return generator.generateKeyPair();
    }
}
~~~

`3072` bits here is only an illustrative parameter; key length and algorithm must be chosen according to **security level, applicable policies/standards, and compatibility requirements**. For digital signatures, only the **private key** may sign; the public key can be distributed, yet **its binding to an identity must be authenticated** through PKI or a trusted channel.

Generating a private key with `SecureRandom` in the JVM **does not mean the private key is protected in an HSM**. If policy requires non-exportable keys, perform **key generation inside the KMS/HSM** and only invoke authorized signing/decryption APIs.

## 6. Nonces and IVs: Random Is Not Enough—Uniqueness Must Be Considered

For many AEAD modes, especially **AES-GCM** and **ChaCha20-Poly1305 (IETF)**, a critical security condition is **never encrypting two messages with the same (key, nonce) pair**.

**A nonce does not need to be secret.** It can be stored alongside the ciphertext. However, reusing a nonce under the same key can severely break confidentiality and authenticity, even if the nonce was originally generated by an excellent CSPRNG.

### 6.1. AES-GCM Example with a 96-Bit Nonce

~~~java
import java.security.SecureRandom;

public class NonceExample {
    static byte[] newGcmNonce(SecureRandom rng) {
        byte[] nonce = new byte[12]; // 96 bits
        rng.nextBytes(nonce);
        return nonce;
    }
}
~~~

This is a **random** nonce generation method for **controlled encryption volumes**. It does not provide an absolute guarantee against collisions when message counts are large or multiple instances share a key. The probability of at least one collision among `q` uniform random 96-bit nonces follows the birthday-bound approximation:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{97}}
\]

This formula is an approximation when the probability is small and assumes nonces are generated independently and uniformly. As encryption count grows, **collision probability rises rapidly with the square of usage count**. Thus, only use random nonces when **key usage quotas and risk levels** allow it; obey limits of the algorithm, protocol, and library.

### 6.2. Counter-Based Nonces in Multi-Node Systems

When strict uniqueness guarantees are required, nonces can be designed using a **counter/sequence number** combined with partitions allocated per node or key, per algorithm/protocol specification:

~~~text
Key ID = key-v7
    |
    +-- Node A: namespace A + monotonically increasing counter
    +-- Node B: namespace B + monotonically increasing counter
    +-- Node C: namespace C + monotonically increasing counter

No node may reuse a namespace/counter under the same key.
~~~

Procedures must prevent **counter resets after restarts, VM snapshot rollbacks, failovers, or state duplication**. Two cloned nodes must never share the same state and encrypt under the same key and overlapping nonce range. Do not invent custom nonce rules for TLS/SSH; standard protocol libraries already maintain their own nonce/sequence mechanisms.

### 6.3. How Does a Salt Differ from a Nonce?

| Property | Salt for password hashing / KDF | Nonce for AEAD |
| --- | --- | --- |
| Needs to be secret? | No | No |
| Needs to be random? | Typically random, distinct per verifier/object | Can be random or counter depending on algorithm/protocol |
| Goal | Differentiate derived outputs, resist precomputed hash tables | Ensure each encryption under the same key uses a different parameter |
| Impact of collision? | Can lose differentiation and precomputation resistance for records sharing a salt | **Highly dangerous** if collided under the same key in AES-GCM/ChaCha20-Poly1305 |
| Stored with data? | Yes | Yes |

Do not take `SecureRandom` output and relabel it from salt to nonce while ignoring **per-key uniqueness rules**.

## 7. Generating Tokens, Password Reset Secrets, and OTPs

### 7.1. Unpredictable Secret Tokens

Reset tokens, bearer API tokens, secret invite codes, or session secrets can use **32 bytes from a CSPRNG**, then be Base64url-encoded for safer transport in URLs/headers:

~~~java
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;

public class TokenGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    static String newOpaqueToken() {
        byte[] random = new byte[32]; // 256 bits
        RNG.nextBytes(random);
        try {
            return Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(random);
        } finally {
            Arrays.fill(random, (byte) 0);
        }
    }
}
~~~

Base64url encoding **adds no entropy** and **is not secure encryption**; it merely converts bytes to text. With 32 bytes drawn from a strong cryptographic random source, the token has up to 256 bits of entropy before encoding.

Tokens must be **restricted in permissions, scope, and lifetime**. In a datastore, you can typically store a **hash of a high-entropy opaque token** instead of the raw token, and compare safely on receipt; on issuance, display the raw token to the user **once**. Do not apply the SHA-256 rule intended for high-entropy random tokens to **user passwords**: passwords still require Argon2id/PBKDF2/bcrypt/scrypt per policy.

Tokens passed in URLs can leak through browser history, referrers, logs, or monitoring tools if the flow is not carefully designed. Password resets require **short lifetimes, one-time use, strict account binding, and invalidation after use**. Never write tokens to access logs or debug traces.

### 7.2. Short Numeric Codes (OTP)

If you need to generate a random 6-digit code for a verification flow, you can use:

~~~java
int code = new SecureRandom().nextInt(1_000_000);
String sixDigits = String.format("%06d", code);
~~~

`nextInt(bound)` generates a value in `[0, bound)` and avoids modulo bias when implemented properly by the API. However, a 6-digit code has only **1,000,000 possibilities (~20 bits)**—it is not a strong secret equivalent to a 256-bit token.

Therefore, you must add **attempt limits, short expiration times, binding to a single account/action, and replay protection**. If using **TOTP/HOTP**, codes must follow the specified HMAC/counter/time standard; do not replace TOTP with an arbitrary random number and call it TOTP.

## 8. SecureRandom Combined with AEAD: Complete Java 17 Example

The next example generates an **AES-256 key** and a **12-byte AES-GCM nonce**, encrypts a message with AAD, then decrypts and verifies the tag. It uses `SecureRandom` for values that must be randomly generated and `Cipher` for AEAD operations. The ciphertext record must store the nonce, tag, and necessary metadata; never store the plaintext AES key next to the ciphertext.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class SecureRandomAeadDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    record Envelope(byte[] nonce, byte[] ciphertextAndTag) {}

    static SecretKey newAes256Key() throws Exception {
        KeyGenerator kg = KeyGenerator.getInstance("AES");
        kg.init(256, RNG);
        return kg.generateKey();
    }

    static Envelope encrypt(SecretKey key, byte[] plain, byte[] aad)
            throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return new Envelope(nonce, cipher.doFinal(plain));
    }

    static byte[] decrypt(SecretKey key, Envelope envelope, byte[] aad)
            throws Exception {
        if (envelope.nonce().length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid nonce");
        }
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, envelope.nonce()));
        cipher.updateAAD(aad);
        // Cipher.doFinal will fail if ciphertext/tag/AAD was modified.
        return cipher.doFinal(envelope.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        // Simulates a single encryption operation with a fresh key.
        // Production must manage unique nonces for every use of a key.
        SecretKey key = newAes256Key();
        byte[] aad = "tenant-42|record-1001|v1"
                .getBytes(StandardCharsets.UTF_8);
        byte[] plain = "Sample data".getBytes(StandardCharsets.UTF_8);

        Envelope envelope = encrypt(key, plain, aad);
        byte[] restored = decrypt(key, envelope, aad);
        System.out.println(new String(restored, StandardCharsets.UTF_8));
        // Never print keys, nonce/key mappings, or real plaintext to logs.
    }
}
~~~

**Items that must be added before production:**

1. **Nonce uniqueness:** the demo creates a single ciphertext and therefore does not represent per-key usage limits. For multiple ciphertexts, enforce a nonce policy and per-key quota; across multiple nodes, consider counters/namespaces or **per-object DEKs**.
2. **Unambiguous AAD formatting:** the delimiter-separated string in the example is illustrative only. For complex metadata, use unambiguous length-prefixed/field-delimited encoding and verify tenant permissions from authenticated context.
3. **Ciphertext format:** store algorithm version, key ID/version, nonce, ciphertext, and tag; enforce size/format validation before decryption.
4. **KMS/HSM:** real keys must be properly stored/distributed/revoked, e.g., DEKs wrapped by a KMS KEK, never putting raw key bytes in a database.
5. **Authentication failures:** never ignore `AEADBadTagException`; reject modified messages or decryptions with the wrong key/AAD.
6. **Memory:** minimize the lifetime of plaintext and raw DEKs; do not log them or let sensitive memory dumps leak outside administrative boundaries.

## 9. Deployment Issues: Weak Seeds, Containers, Snapshots, Providers

### 9.1. Weak Seeds and System Startup

Every CSPRNG depends on the quality of initialization material. On ordinary server environments, a properly configured JDK uses the operating system's random service; however, on **embedded devices, early-boot OSes, outdated runtimes, virtualized environments, or misconfigured providers**, entropy source quality and initialization behavior must be inspected.

Do not attempt to fix this by adding `System.nanoTime()`, PID, or username to the seed and assuming it is secure enough. Instead, use **controlled entropy sources and providers**, keep OS/JDK updated, consult applicable standards, and establish operational handling when the random source is unavailable.

### 9.2. Container/VM Snapshots and State Cloning

When snapshotting a process holding CSPRNG state and restoring it into two clones, there is a risk that **both clones continue from similar state**, depending on provider mechanics, entropy sources, and reseeding behavior. The risk is especially acute if the application also duplicates **secret keys and nonce counters**.

Architectural safeguards:

- Use runtimes and OSes whose entropy/reseed mechanisms handle virtualization properly.
- Verify reseeding policies or secret state regeneration after restore/fork when required by the architecture.
- Do not clone **nonce counters/namespaces** for the same key.
- In distributed systems, manage **key IDs, instance identities, and nonce allocation** independently; do not rely on clocks for differentiation.
- Test behavior across failover, backup restore, and autoscaling.

### 9.3. `getInstanceStrong()` Causing Latency or Blocking

Some strong RNG configurations rely on sources that may incur latency or wait for system conditions. In web APIs with tight response deadlines, inadvertently calling a strong RNG on every request can cause service disruption. Best practice is to **measure latency and provider characteristics in the deployment environment**, select algorithms per policy, and design handling for insufficient entropy or failed operations.

Never lower security by silently falling back to `Random` or system time just to bypass errors. When a key or token cannot be generated securely, the operation should **fail closed** by application design.

### 9.4. Do Not Treat Output Statistics as Proof of Security

A set of bytes passing a uniform distribution check or appearing random **does not prove** the generator is unpredictable. Confidence must come from **evaluated algorithms, entropy quality, providers, configurations, system updates, and integration testing**. Statistical tests play a role in generator evaluation but do not replace cryptographic analysis.

## 10. SecureRandom in KMS, HSM, and Envelope Encryption

In **envelope encryption**, the application creates or receives a **DEK** to encrypt data with AES-GCM/ChaCha20-Poly1305, then uses a **KEK** managed by KMS/HSM to protect the DEK. A strong entropy source is needed wherever keys are created—which may be the **KMS/HSM**, not necessarily the Java process.

~~~mermaid
sequenceDiagram
    participant App as Java Application
    participant KMS as KMS/HSM
    participant DB as Ciphertext Store
    App->>KMS: GenerateDataKey per IAM policy
    KMS-->>App: Temporary DEK + wrapped DEK
    App->>App: Generate proper nonce, AEAD encrypt with DEK
    App->>DB: Store ciphertext + nonce/tag + wrapped DEK
    DB-->>App: Read ciphertext when authorized
    App->>KMS: Unwrap DEK per permissions
    KMS-->>App: DEK if policy allows
    App->>App: Decrypt and verify AEAD tag
~~~

The example illustrates **one API pattern you may encounter**; not every KMS supports `GenerateDataKey` or returns plaintext DEKs in the same way. Some architectures require keys never to leave the HSM; others use Java `SecureRandom` to generate DEKs and call KMS `WrapKey`/encrypt to wrap them. Follow the specific vendor's API capabilities, threat model, and key storage constraints.

### Separation of Responsibilities

| Component | Primary responsibility |
| --- | --- |
| **SecureRandom / KeyGenerator** | Supplies unpredictable bytes/keys when the application is authorized to generate key material |
| **Cipher / Signature / KDF** | Uses keys for authenticated encryption, signing, or derivation per algorithm |
| **KMS/HSM** | Key protection, cryptographic APIs, access control, rotation, and auditing per vendor capabilities |
| **IAM / policy** | Defines which workloads/users may create, wrap, decrypt, sign, revoke, or delete keys |
| **Application authorization** | Ensures users/tenants are allowed to read/write objects, independent of KMS permissions |
| **Audit/monitoring** | Tracks operations, key versions, incidents, and policy changes without recording raw keys |

**Never consider "used SecureRandom" sufficient for key security.** A CSPRNG only solves material generation; the lifecycle also encompasses provisioning, storage, usage, nonce control, rotation, revocation, destruction, and recovery of older ciphertexts.

## 11. Practical Scenario: Multi-Region API Token Issuance Service

A multi-tenant platform issues bearer API tokens to partners. The token issuance service runs across multiple cloud regions and must support revocation and auditing.

**Proposed design:**

1. For each token issued, the application uses a trusted CSPRNG to generate **32 random bytes**; Base64url-encodes them into a token of sufficient security length.
2. Transmit the token only over TLS to the authenticated recipient; avoid placing the token in URLs when appropriate headers/channels can be used.
3. Store the **hash of the token** along with owner/tenant ID, scope, `issuedAt`, `expiresAt`, revocation status, and audit records; avoid storing raw tokens in operational databases when hash-based lookup is supported by the design.
4. When the API receives a token, look up and verify the hash, scope/tenant permissions, expiration, and status; defend against replay/abuse via rate limiting and monitoring.
5. When a token is suspected of compromise, revoke the record and issue a new token. **Rotation does not eliminate the impact of a leaked token** if the system continues accepting the old token.
6. All regions use `SecureRandom` via an appropriate runtime/provider. Do not generate tokens from **timestamp + region ID + predictable counter** and believe you have 256 bits of security.

**Two separate boundaries:**

- **Token unpredictability** is the job of the CSPRNG.
- **Token uniqueness / record governance** requires identifier management, rare collision checks, and storage policies.

A token does not need asymmetric cryptography solely to be unpredictable; however, if the platform chooses signed JWTs, then **signing private keys and public key distribution** become a separate key management problem. The system still needs to handle expiration, permissions, revocation, and auditing.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Using `new Random()` or `Math.random()` for AES keys | Output can be predicted | Use `KeyGenerator`/`SecureRandom` from an appropriate provider |
| Using timestamp, PID, or MAC address as seed | Insufficiently strong entropy | Let the OS/provider supply trusted entropy |
| Using a fixed seed in production for easier debugging | Can generate predictable/repeating random sequences | Test with a fake RNG; use a real CSPRNG in production |
| Assuming all `SecureRandom` bytes are always unique | Nonces can collide probabilistically | Choose a uniqueness strategy and per-key quotas |
| Reusing an AES-GCM nonce under the same key | Can break confidentiality and authenticity | Non-repeating nonces, counter/namespace management, or narrow-scope DEKs |
| Resetting counters on restart or VM clone | Multiple ciphertexts share the same (key, nonce) | Persist counters, assign unique partitions, handle snapshots |
| Using `getInstanceStrong()` without operational testing | May introduce latency or blocking | Benchmark the provider and select per policy |
| Replacing CSPRNG with `ThreadLocalRandom` for higher throughput | Reduces secret security | Optimize based on secure benchmarks and approved providers |
| Using UUIDs for secrets requiring 256 bits | Effective length does not meet requirements | Generate exact byte length and encode if needed |
| Using a shared salt across all accounts | Loses separation of password verifiers | Fresh random salt per verifier |
| Calling a 6-digit code "as unpredictable as 256-bit" | Easy to brute-force without attempt limits | Short TTL, attempt limits, one-time use, and account binding |
| Printing keys, tokens, or plaintext to logs for debugging | Secret leakage despite proper key generation | Strip sensitive data from logs/traces/dumps |
| Implementing custom DRBGs or RNG algorithms | Very high risk of cryptographic flaws | Use evaluated JDK/provider/KMS/HSM implementations |
| Believing strong AES-256 means password-derived keys are strong enough | Weak passwords remain guessable | Use Argon2id/PBKDF2 for passwords, or random DEKs |

## 13. Implementation and Audit Checklist

- [ ] Are all secret keys, nonces, salts, and tokens generated by an **API appropriate for the purpose**, with no `Random` on secret paths?
- [ ] Are the JDK, OS, and security providers kept updated, and are entropy sources properly configured and operationally monitored?
- [ ] Is there a policy on approved algorithms/providers or DRBGs when the system must comply with standards?
- [ ] Are manual seeds from clocks/PIDs/public values and fixed seeds completely absent from production?
- [ ] Do keys/secrets have the correct **bit length and purpose**, distinct from Base64/hex/UUID encoding length?
- [ ] Does AES-GCM/ChaCha20-Poly1305 have a strategy for **zero nonce reuse under the same key**, even in multi-node deployments?
- [ ] Are there per-key message limits, cryptoperiod/rotation procedures, and handling as limits approach?
- [ ] Are nonce allocators/counters resilient to restarts, autoscaling, restores, and snapshot rollbacks?
- [ ] Are password salts generated separately; does password hashing use Argon2id/PBKDF2/bcrypt/scrypt per policy?
- [ ] Do OTPs have short TTLs, attempt limits, and replay protection; do bearer tokens have sufficient entropy, scoping, and revocation?
- [ ] Are secrets prevented from leaking via logs, traces, telemetry, crash dumps, source code, or backups?
- [ ] Do KMS/HSM systems enforce least privilege, separation of duties, and auditing of sensitive operations?
- [ ] Have failover/restore and the ability to read data encrypted prior to key rotation been tested?
- [ ] When the random provider or entropy is unavailable, does the application fail closed instead of falling back to a weak RNG?

## 14. Self-Check Questions

**1. Why is `Random` unsuitable for generating AES keys even though it produces different bytes?**  
Because `Random` provides no unpredictability guarantee against an adversary. Jumbled-looking values do not equate to high entropy and cryptographic security.

**2. Does `new SecureRandom()` use the exact same algorithm on every JDK?**  
No. It is a provider-backed API; the specific algorithm and entropy source depend on the runtime, operating system, and configuration.

**3. Is `SecureRandom.getInstanceStrong()` necessarily better for every request?**  
No. It selects based on the strong algorithms configuration and can affect latency or block; you must evaluate security requirements, performance, and providers.

**4. Is a randomly chosen 96-bit AES-GCM nonce guaranteed never to collide?**  
Not absolutely. Random nonces carry a collision probability; at high volume, quotas and a proven uniqueness strategy are required.

**5. Why are password hashing salts stored publicly?**  
Because salts are not secrets; they differentiate outputs and defeat precomputed hash tables. Passwords still require dedicated hashing algorithms and appropriate cost parameters.

**6. Does a 43-character Base64url token necessarily have 256 bits of entropy?**  
Only if it was encoded from **32 genuinely unpredictable bytes**. String length adds no entropy; if the input is weak, the token remains weak.

**7. In an envelope encryption design, must Java's `SecureRandom` generate every DEK?**  
No. KMS/HSM can generate DEKs with its own random source; Java calls KMS APIs under proper permissions. What matters is that the key generation source is secure and the material is properly lifecycle-managed.

**8. Is generating a key with SecureRandom and logging the plaintext key secure?**  
No. A CSPRNG only makes key creation unpredictable; once a key leaks through improper storage or operations, randomness strength no longer protects the secret.

## Takeaways

**`SecureRandom` is Java's cryptographic pseudorandom number generator API, used to produce unpredictable secret material from a suitable provider and entropy source.** It differs from `Random`/`ThreadLocalRandom` and does not automatically ensure every generated value is **unique**. For AES-GCM/ChaCha20-Poly1305, you must manage the **(key, nonce) pair**; for passwords, use random salts alongside an appropriate KDF; for tokens/OTPs, enforce proper length, TTL, and access controls. Combine `SecureRandom` with **`KeyGenerator`, KMS/HSM, envelope encryption, cryptoperiods, rotation, revocation, authorization, and auditing** to protect keys from creation to destruction; do not let a strong random source be nullified by poor key management.
