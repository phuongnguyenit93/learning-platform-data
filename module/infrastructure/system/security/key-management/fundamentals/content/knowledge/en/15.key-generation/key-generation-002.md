# Generating Keys with a CSPRNG

## 1. What Is Key Generation with a CSPRNG?

**Generating keys with a CSPRNG** is the process of using a **Cryptographically Secure Pseudorandom Number Generator** to create **key material that is unpredictable within its designed security bounds**. The goal is not merely to produce a byte sequence that looks random, but to generate a secret whose **unpredictability matches the strength of the algorithm**, even when an attacker knows how the system generates keys and observes many other output values.

For example, an **AES-256 key** requires 256 bits of properly generated key material. If you take 32 bytes from a securely initialized CSPRNG, you have a suitable AES-256 key candidate. But if those 32 bytes are merely repeated output from `Math.random()`, a timestamp, or a short predictable seed, **a 256-bit size does not equate to 256 bits of entropy**.

This topic belongs to the **Key generation** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. It is the starting point of the key lifecycle: **generation → provisioning → storage → usage → rotation → revocation → destruction**, and connects to symmetric/asymmetric cryptography, digital signatures, KDFs, KMS/HSM, envelope encryption, IAM, and auditing.

A securely generated key can still be compromised through export, logging, overly broad Decrypt permissions, or excessive retention. Conversely, a system equipped with a modern HSM can still suffer an incident if low-entropy keys are imported from outside without controlling the generation source.

### 1.1. Learning Outcomes

After this lesson, you can:

1. Explain **PRNG**, **CSPRNG**, **entropy source**, and **DRBG**; distinguish them from **TRNG**.
2. Explain why `Math.random()`, `java.util.Random`, `ThreadLocalRandom`, timestamps, arbitrary UUIDs, or hashing predictable data must not be used to generate secret keys.
3. Generate **AES keys, HMAC keys, and secret bytes** using standard Java 17 APIs; use **KeyPairGenerator** properly for Ed25519/X25519.
4. Distinguish requirements for **secret keys**, **session tokens**, **salts**, **nonces/IVs**, seeds, and derived keys.
5. Understand **key strength, security strength, byte length, uniformity, freshness, reseeding**, and clone/snapshot risks.
6. Design **KMS/HSM key generation**, key custody, BYOK/imported material, non-exportability, IAM, and auditing.
7. Apply CSPRNGs to **envelope encryption** with DEKs/KEKs, rotation, backups, and key-compromise incident response.
8. Establish **runbooks, test matrices, and checklists** for production environments.

## 2. How Does "Random-Looking" Differ from "Cryptographically Secure" Randomness?

Not every generator with `random` in its name is suitable for creating cryptographic secrets.

| Tool / Source | Typical Purpose | Should It Directly Generate Secret Keys? |
| --- | --- | --- |
| `Math.random()` | Simulations, test data, non-security choices | **No** |
| `java.util.Random` | General-purpose PRNG, reproducible sequence from seed | **No** |
| `ThreadLocalRandom` | High-throughput multithreaded pseudorandom numbers | **No** |
| `SplittableRandom` | Simulations/parallelism, reproducible results | **No** |
| Random UUID | Identifiers/deduplication under suitable protocols | **Do not arbitrarily substitute for AES/HMAC keys** |
| Timestamp, PID, counter, MAC address | Metadata or uniqueness within bounded scopes | **No** |
| SHA-256 of predictable timestamp/hostname/UUID | Digest of input data | **No**; hashing does not create entropy |
| `java.security.SecureRandom` | Java Security CSPRNG API | **Yes**, when provider/runtime is properly configured and operated |
| `javax.crypto.KeyGenerator` with secure random source | Generates symmetric keys of the right type and size | **Yes**, for suitable algorithms/providers |
| KMS/HSM key generation | Generates keys inside a protected management domain | **Yes**, when algorithm/module/policy meets requirements |
| TRNG / physical entropy source | Harvests unpredictability from physical phenomena | **Do not take raw output arbitrarily**; use via evaluated conditioning/DRBG |

### 2.1. General-Purpose PRNGs

A **PRNG** produces a sequence that looks random from a state/seed. Many general-purpose PRNGs are optimized for **speed, statistical distribution, and reproducibility**. Those properties are useful for games, simulations, or benchmarks, but insufficient for cryptography.

Incorrect example:

```java
import java.util.Random;

// WRONG for cryptographic keys: predictable / not cryptographically secure.
byte[] aesKey = new byte[32];
new Random(System.currentTimeMillis()).nextBytes(aesKey);
```

The material is **32 bytes**, yet its actual unpredictability is constrained by seed selection and PRNG structure. If an adversary narrows down the initialization window or guesses the state, they can find the key far more easily than brute-forcing 2^256 candidates.

### 2.2. CSPRNGs

A **CSPRNG** is designed so an observer cannot predict unreleased bits within security bounds, even after observing many outputs and knowing the algorithm. Mechanisms are typically built on **initial entropy** and a **DRBG (Deterministic Random Bit Generator)** using cryptographic primitives.

Desired properties:

- **Hard to predict the next output** knowing only past outputs.
- **Hard to recover secret state** from public outputs.
- **Seeded with sufficient entropy**, not predictable data.
- **Manages reseeding, errors, and health checks** per runtime/provider design.
- **State is not improperly shared/cloned** across instances/VMs/processes.

Terms like **prediction resistance**, **backtracking resistance**, or **forward/backward security** have specific definitions in each DRBG/standard. Do not assume every `SecureRandom` instance provides the strongest guarantees simply from its class name; guarantees depend on the algorithm, provider, entropy source, and configuration.

### 2.3. TRNG and DRBG

A **TRNG/entropy source** can gather unpredictability from hardware, system noise, or evaluated mechanisms. A **DRBG** uses a seed with sufficient entropy to generate large outputs efficiently and can be **reseeded** per policy.

```mermaid
flowchart TD
    E["Evaluated entropy source"] --> H["Collection, health testing, conditioning"]
    H --> S["Seed / instantiate DRBG"]
    S --> D["Protected DRBG state"]
    D --> O["Generate bytes via CSPRNG"]
    O --> K["KeyGen: AES / HMAC / session secret"]
    O --> N["Nonce, salt, token per distinct purpose"]
    R["Reseed policy and OS/provider"] --> D
    F["Entropy/DRBG failure"] --> X["Fail closed, alert, do not issue keys"]
```

This is a **conceptual** diagram, not a claim about the internal pipeline of every OS/JDK/HSM. Applications should prefer maintained APIs and trusted providers rather than collecting CPU noise or temperature to "mix randomness" into keys.

## 3. Entropy, Key Length, and Security Strength

**Entropy** relates to the unpredictability of a random variable from an adversary's perspective. When a 256-bit key is chosen **uniformly and independently** from the entire 256-bit space, blind guessing spans roughly `2^256` candidates. However, having 256 bits of storage **does not prove** 256 bits of entropy.

### 3.1. Longer Length Does Not Cure Weak Randomness

Suppose a system takes a timestamp with only about one million possibilities and hashes it with SHA-256:

```text
timestamp (guessable set of values)
       |
       v
SHA-256(timestamp)
       |
       v
256-bit digest passed to SecretKeySpec(AES)
```

The digest is 256 bits, yet an attacker only needs to iterate through plausible timestamps. **A hash function does not create entropy out of thin air.** Likewise, concatenating three predictable UUID/timestamp strings does not turn them into a guaranteed 768-bit entropy source.

### 3.2. Choosing Lengths for Key Types

| Case | Example Size | Points to Note |
| --- | --- | --- |
| **AES-128 key** | 16 bytes = 128 bits | Use only when policy and threat model allow. |
| **AES-256 key** | 32 bytes = 256 bits | Requires quality CSPRNG; key length differs from AEAD tag length. |
| **HMAC-SHA256 secret** | Often 32 random bytes can be generated | HMAC uses a secret key, not a public key. |
| **Opaque reset token/API secret** | E.g., 32 random bytes before encoding | Token needs scope, expiration, revocation; do not rely solely on randomness. |
| **GCM nonce/IV** | Typically 12 bytes (96 bits) in common profiles | **Uniqueness under a given key** is paramount; not an AES key. |
| **Password salt** | E.g., 16 random bytes unique per password verifier | Salt need not be secret; must be distinct/unique and paired with proper KDF. |
| **RSA/EC/EdDSA private key** | Algorithm-specific size/format | Use `KeyPairGenerator`/KMS/HSM; never take 32 raw bytes and treat as an RSA key. |
| **KEM key pair (ML-KEM...)** | Per parameter set and provider | Use algorithm-appropriate KEM APIs; do not assemble bytes manually. |

A 256-bit **HMAC tag** does not mean an HMAC key always has 256 bits of security strength in every model; security depends on key entropy, message/tag policy, and primitive structure. For RSA/ECC, **private key encoding length** does not map directly to security strength the way AES does.

### 3.3. Key Collision Probability

Independent generation from a large space makes two random keys colliding exceedingly rare, yet **not zero**. With `q` uniform samples from a `2^n` space, the probability of at least one collision in the birthday-approximation regime is:

```text
p_collision ≈ q * (q - 1) / 2^(n + 1)
```

Do not follow a rule like "probability is tiny so skip key IDs/versions." Systems still must manage **each key's identity and lifecycle**, avoiding accidental key sharing caused by logic bugs, deployments, or cloned state.

## 4. What Can Make a CSPRNG Unsafe?

An algorithmically sound CSPRNG can still face operational risks.

### 4.1. Predictable Seeds

Common bad seed sources:

- `System.currentTimeMillis()` or server clock.
- PID, process start time, hostname, MAC address.
- Auto-increment record IDs, or certain UUID formats mistaken for entropy.
- Configuration `RANDOM_SEED=123456` shared across deployments.
- Low-entropy passwords or secrets hashed and treated as random keys.
- Fixed seeds used to make tests "reproducible" that leak into production.

**Never call `new SecureRandom(fixedSeed)` with a predictable seed or put one in production configuration.** Use the runtime/provider's default API or an evaluated KMS/HSM seeded from an appropriate entropy source.

### 4.2. Cloning, Snapshots, and Early Boot

A VM or container image captured **after RNG state has been initialized** and improperly reused can emit duplicate output sequences across instances, depending on OS/runtime. Modern platforms include defenses, yet not every clone/restore/embedded device mechanism should be assumed automatically safe.

Controls to consider:

- Use maintained OS/JDK/providers with proper entropy initialization and reseeding.
- Never save `SecureRandom` internal state/seeds into application snapshots, config files, or images.
- Evaluate VM clones, restores, forks, cold boots, and embedded devices per environment.
- Fail closed if the required random source reports an error; never fall back to `Random` or timestamps.
- Do not mix "homebrew" entropy believing it makes a standard provider stronger.

### 4.3. RNG State or Memory Exposure

If an attacker reads process memory, heap dumps, or internal DRBG state, the ability to predict future/past outputs depends on algorithm design and reseeding. Regardless, **previously generated keys may already have been copied directly**.

Therefore, an RNG state incident must be treated alongside **key compromise**: the scope of keys created in the exposure window, dependent ciphertexts/DEKs/tokens, exposure duration, and whether keys were exported or logged.

### 4.4. "Randomness Looks Random" Is Not Proof of Security

Tests counting 0/1 bits, estimating entropy from a few KB of output, checking non-repeating sequences, or plotting histograms **do not prove a CSPRNG is unpredictable**. A general PRNG can pass simple statistical checks while failing cryptographic security.

RNG quality must rely on **vetted algorithms and providers**, entropy source quality, proper health tests, configuration, and operational monitoring. Statistical/health tests can supplement as **failure indicators**, not as substitutes for cryptographic security evaluation.

## 5. Generating Secret Bytes with SecureRandom in Java 17

Java SE provides `java.security.SecureRandom` for cryptographic randomness needs. In typical applications, `new SecureRandom()` uses an implementation chosen by the Java Security provider, with initialization managed by the provider/runtime.

Minimal example:

```java
import java.security.SecureRandom;
import java.util.Arrays;

public final class SecureRandomBytesExample {
    public static void main(String[] args) {
        SecureRandom rng = new SecureRandom();

        byte[] secret = new byte[32]; // 32 * 8 = 256 bits.
        rng.nextBytes(secret);

        // Use secret in the appropriate protocol/key API.
        // DO NOT: System.out.println(Arrays.toString(secret));

        try {
            System.out.println("Generated 32 secret bytes securely");
        } finally {
            Arrays.fill(secret, (byte) 0); // Reduce lifetime of this array.
        }
    }
}
```

### 5.1. Why Use `nextBytes`?

`SecureRandom.nextBytes(byte[])` asks the provider to produce bytes with cryptographic randomness properties. It differs from calling `nextInt()` repeatedly and concatenating values without controlling bias.

A 32-byte array can serve as **raw key material** when a protocol allows it, but for AES/HMAC prefer `KeyGenerator` to select the exact key type/length and let the provider own the material appropriately.

### 5.2. Is `getInstanceStrong()` Always Better?

`SecureRandom.getInstanceStrong()` selects an algorithm according to the `securerandom.strongAlgorithms` configuration property. Depending on the system, it may exhibit different **latency or entropy-blocking behavior**. Do not use it reflexively on every request believing the default is weak.

Principles:

- Use an **approved provider/JDK**, defining security and performance requirements.
- Test initialization behavior, throughput, latency, and failure behavior when the entropy source encounters issues.
- Avoid creating thousands of instances per request unless the design requires it.
- Do not force an algorithm/provider based on an impressive-sounding name without checking availability.
- Do not log seeds/states or rely on algorithm names to claim FIPS certification.

`SecureRandom` does not replace **key ownership, IAM, storage, and rotation**.

### 5.3. Should You Manually Seed `SecureRandom`?

Usually **no**: let the provider obtain seeds from a secure source. Predictable data supplied by the application can undermine security expectations; how `setSeed` mixes a seed with current state can vary by implementation and call timing.

If a high-assurance/embedded environment has special entropy requirements, design it around an evaluated provider/DRBG and standard. **Never turn a timestamp, hostname, CPU temperature, or password into a "cryptographic" seed yourself.**

## 6. Java 17: Generating AES-256 and HMAC Keys with KeyGenerator

`javax.crypto.KeyGenerator` is the right API when you need an algorithm-specific **`SecretKey`**. Example:

```java
import java.security.SecureRandom;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class SymmetricKeysExample {
    public static void main(String[] args) throws Exception {
        SecureRandom rng = new SecureRandom();

        KeyGenerator aes = KeyGenerator.getInstance("AES");
        aes.init(256, rng);
        SecretKey aesKey = aes.generateKey();

        KeyGenerator hmac = KeyGenerator.getInstance("HmacSHA256");
        hmac.init(256, rng);
        SecretKey macKey = hmac.generateKey();

        System.out.println("AES algorithm: " + aesKey.getAlgorithm());
        System.out.println("MAC algorithm: " + macKey.getAlgorithm());

        // Do not print aesKey.getEncoded() or macKey.getEncoded().
    }
}
```

**Why separate the two keys?** An AES key and an HMAC key serve **different purposes**. Never use the exact same raw secret both to encrypt data and to compute HMACs without a standard protocol/KDF providing domain separation. If using HKDF to derive multiple keys from a high-entropy input, use `info`/domain separation per the protocol.

**KeyGenerator only solves material generation.** It does not place the key in KMS, configure IAM, generate per-record nonces, or define retention periods.

### 6.1. Protecting `SecretKey` in Java

Some providers create `SecretKey` objects exportable as bytes via `getEncoded()`, while others may return `null` or use an HSM object handle. Never call `getEncoded()` just to log it, measure key length, or store it in plaintext in a database.

If a persistent key is needed:

- Prefer **KMS/HSM** or a keystore with appropriate policies/permissions.
- For local keystores, define permissions, keystore protection passwords, backups, encryption at rest, and threat model.
- Never store keys in source code, plaintext config files, environment logs, stack traces, or analytics systems.
- Control the lifetime of secret bytes in-process and avoid creating `String` objects for binary keys.
- Java's `Arrays.fill(...)` on an application-held array is **risk reduction**, not proof of JVM/provider-wide zeroization.

## 7. Complete Java 17 Example: CSPRNG + AES-GCM + HMAC

The following example runs standalone on **Java 17+** with a provider supporting AES-256-GCM and HmacSHA256.

It illustrates:

1. Generating separate **AES-256 key** and **HMAC-SHA256 key** via `KeyGenerator` with `SecureRandom`.
2. Generating a **fresh 96-bit nonce** for an AES-GCM ciphertext.
3. Binding **AAD** to authenticate business metadata.
4. Encrypting, decrypting, and verifying the AEAD tag.
5. Flipping one ciphertext byte to show decryption must be rejected.
6. Computing an HMAC over a message without exposing the secret.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class CsprngKeyGenerationDemo {
    private static final SecureRandom CSPRNG = new SecureRandom();
    private static final int AES_BITS = 256;
    private static final int HMAC_KEY_BITS = 256;
    private static final int GCM_NONCE_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    record Encrypted(byte[] nonce, byte[] ciphertextAndTag) {}

    private static SecretKey newAesKey() throws Exception {
        KeyGenerator keygen = KeyGenerator.getInstance("AES");
        keygen.init(AES_BITS, CSPRNG);
        return keygen.generateKey();
    }

    private static SecretKey newMacKey() throws Exception {
        KeyGenerator keygen =
                KeyGenerator.getInstance("HmacSHA256");
        keygen.init(HMAC_KEY_BITS, CSPRNG);
        return keygen.generateKey();
    }

    private static Encrypted encrypt(
            SecretKey aesKey, byte[] plaintext, byte[] aad
    ) throws Exception {
        byte[] nonce = new byte[GCM_NONCE_BYTES];
        CSPRNG.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                aesKey,
                new GCMParameterSpec(GCM_TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);

        return new Encrypted(
                nonce,
                cipher.doFinal(plaintext)
        );
    }

    private static byte[] decrypt(
            SecretKey aesKey, Encrypted envelope, byte[] aad
    ) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                aesKey,
                new GCMParameterSpec(GCM_TAG_BITS, envelope.nonce())
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(envelope.ciphertextAndTag());
    }

    public static void main(String[] args) throws Exception {
        SecretKey aesKey = newAesKey();
        SecretKey hmacKey = newMacKey();

        byte[] plaintext =
                "invoice=INV-42;amount=1000"
                .getBytes(StandardCharsets.UTF_8);
        byte[] aad =
                "tenant=tenant-01;format=v1"
                .getBytes(StandardCharsets.UTF_8);

        Encrypted data = encrypt(aesKey, plaintext, aad);
        byte[] recovered = decrypt(aesKey, data, aad);

        System.out.println(
                "AEAD decrypt valid: " +
                MessageDigest.isEqual(plaintext, recovered)
        ); // true

        byte[] modified = data.ciphertextAndTag().clone();
        modified[0] ^= 1; // Deliberately tamper with data.
        boolean tamperRejected = false;
        try {
            decrypt(
                    aesKey,
                    new Encrypted(data.nonce().clone(), modified),
                    aad
            );
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println(
                "Tampering rejected: " + tamperRejected
        ); // true

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] tag = mac.doFinal(plaintext);
        System.out.println("HMAC output length: "
                + (tag.length * 8) + " bits");

        Arrays.fill(plaintext, (byte) 0);
        Arrays.fill(recovered, (byte) 0);
        Arrays.fill(tag, (byte) 0);
        Arrays.fill(modified, (byte) 0);
    }
}
```

How to run on JDK 17+:

```bash
javac CsprngKeyGenerationDemo.java
java CsprngKeyGenerationDemo
```

Sample output when the provider supports it:

```text
AEAD decrypt valid: true
Tampering rejected: true
HMAC output length: 256 bits
```

### 7.1. What the Example Got Right

- Uses a CSPRNG provided by the Java Security provider.
- Uses `KeyGenerator` with explicit algorithm and key size.
- Never prints/writes raw keys or seeds to console/logs.
- Creates **independent AES and HMAC keys** for the two purposes.
- Uses AES-GCM with nonce, AAD, and authentication tag.
- Verifies tamper resistance by ensuring **decryption fails when the tag mismatches**.
- Avoids ECB-mode encryption or homemade MACs like `SHA256(key || message)`.

### 7.2. What the Demo Cannot Replace in Production

- **Nonce management:** a 96-bit random nonce has a small but non-zero collision probability. High-volume or long-lived-key systems need per-key invocation limits and uniqueness guarantees; raw randomness alone does not cover every scenario.
- **Key custody:** both keys live in a single process; production may require KMS/HSM and non-exporting APIs.
- **Metadata:** real envelopes must store key ID/version, algorithm suite, nonce, tag, AAD schema, and object/tenant bindings.
- **Storage/backup:** requires encryption at rest, retention policies, and restore capability.
- **Zeroization:** overwriting an array reduces lifetime of some copies, not proof of wiping every copy across JVM/provider memory.
- **Error handling:** services need size limits, safe exception handling, metrics, and no error oracles; avoid leaking overly detailed failure reasons to untrusted callers.
- **Concurrency:** nonce allocation across multiple instances and restarts must be designed explicitly, not left to bare `nextBytes` calls.
- **IAM:** permitted operations must bind service/tenant/purpose; decrypted data requires business authorization checks.
- **Testing:** must test provider/entropy errors, duplicate configurations, scale, backup/restore, and rotation.
- **Cryptoperiod:** keys should not be "generate once, use forever" secrets outside policy.

## 8. Asymmetric Key Pair Generation Must Use KeyPairGenerator/KMS

A common mistake is taking 32 bytes from a CSPRNG and assuming they work directly as an RSA, ECDSA, Ed25519, or X25519 private key. Asymmetric algorithms have **distinct mathematical structures and key-generation/validation rules**.

In Java 17:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.nio.charset.StandardCharsets;

public final class Ed25519KeyGenerationDemo {
    public static void main(String[] args) throws Exception {
        // JDK/provider generates a properly formatted/algorithmic Ed25519 pair.
        KeyPairGenerator keygen =
                KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = keygen.generateKeyPair();

        byte[] message =
                "release-manifest:v2".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        System.out.println("Signature valid: "
                + verifier.verify(signature));
        // true

        // DO NOT print/export pair.getPrivate().
    }
}
```

**Ed25519** is for **digital signatures**; **X25519** is typically for ECDH/key establishment. Never use an Ed25519 keypair directly as an X25519 keypair just because the names sound similar. For RSA, ECDSA, ML-KEM, or other algorithms, pick vetted APIs/providers/parameters.

### 8.1. Where Is a CSPRNG Used When Generating Keypairs?

A CSPRNG may be used by the provider to generate seeds/secret scalars, primes (RSA), or randomness required by the algorithm. **Applications should never invent private-key generation** by picking raw bytes and "forcing" them into a public-key encoding.

For example, `KeyPairGenerator.getInstance("RSA")` must be initialized with a **policy-compliant modulus size and parameters**; the keypair is produced by the provider. For Ed25519, the JCA provider can directly generate the variant-compliant pair. For post-quantum KEMs, use libraries/providers supporting the proper **parameter sets**, serialization, and algorithm identifiers.

### 8.2. Signing-Time Randomness Differs from Key-Generation Randomness

For **ECDSA**, the quality and non-reuse of the signing nonce (a secret per signature) can determine private key security; standardized **deterministic** nonce designs such as RFC 6979 reduce RNG reliance during signing. That is a **separate issue** from generating the initial keypair with a CSPRNG.

**Ed25519** has an algorithmically deterministic signing mechanism for a given key and message in its basic mode; that **does not mean** you may generate the private key from a predictable seed.

**RSA-PSS and RSA-OAEP** also have operation-specific randomness requirements. Use an evaluated provider to handle those parameters rather than hand-coding salts, padding, or nonces by re-implementing cryptographic algorithms.

## 9. Key, Nonce, Salt, IV, and Token: All May Use Randomness, But Serve Different Purposes

Do not lump every random byte string under a single concept of "key."

| Value | Secret Required? | Critical Property | Generation / Notes |
| --- | --- | --- | --- |
| **AES/HMAC key** | **Yes** | Unpredictable, sufficient entropy, right key size and purpose | CSPRNG/KeyGenerator or KMS/HSM |
| **DEK/KEK** | **Yes** | Unpredictable, separation of function and custody | KMS/HSM or secure source, policy/backup |
| **Opaque token** | **Yes** while valid | Unpredictable, scope/expiry/one-time/revocation | CSPRNG, safe encoding, stored appropriately |
| **Password salt** | No | Distinct/unique, prevents shared precomputed hashes | CSPRNG generated uniquely per verifier |
| **AES-GCM nonce/IV** | No | **No repetition under the same key**; exact format/length | Counter or random strategy per protocol |
| **KDF salt** | Usually no | Matches KDF contract and domain separation | May be random, fixed, or specified per KDF |
| **AAD** | Does not need secrecy | Metadata integrity and canonical encoding | Not a secret key and need not be random |
| **Key ID/version** | Usually no | Unique in registry, aids routing | May be a structured identifier, not key material |
| **DRBG seed** | **Yes or sensitive** per design | Entropy, proper provider state/init/reseed management | Never log or distribute like normal config |

### 9.1. AES-GCM Nonce: Most Critical Is Never Repeating Under the Same Key

A 96-bit random nonce is very common; however, it **can collide with birthday-bound probability**. When multiple instances encrypt concurrently under one long-lived key, policy should clearly specify:

- The nonce allocation method (counter/partitioned counter, bounded-usage random, or protocol-specified mechanism).
- The key identity/version used to scope uniqueness.
- Invocation limits and rotation design.
- How counter repetition after restart/rollback/snapshot is prevented.
- How the nonce is stored alongside ciphertext without needing secrecy.
- AAD and authentication tag verification.

**A CSPRNG protects unpredictability; it does not replace guaranteeing nonce uniqueness** in schemes that require uniqueness. In particular, **reusing a nonce under the same AES-GCM key can break confidentiality and integrity**.

### 9.2. Password Salt Is Not an Encryption Key

A unique salt per password verifier defends against shared precomputed tables/hashes, yet does not need to be secret. Because passwords have low entropy, use an **appropriate password hashing/KDF** such as Argon2id or PBKDF2 with policy-defined parameters; never use `SHA256(password + salt)` or `HKDF(password)` directly as a production password-hashing scheme.

A `pepper`, if used, is a **separate secret** managed by KMS/secret manager; never confuse a pepper with a public salt.

### 9.3. Random Tokens Need a Lifecycle Too

A CSPRNG can generate 32 bytes for a password-reset token or API secret, then encode them with unpadded Base64url for transmission. Still, the system must also:

- Restrict purpose, user, tenant, and session.
- Set short lifetimes, support revocation and one-time redemption.
- Keep raw tokens out of logs/analytics.
- Store a digest/HMAC or threat-model-appropriate equivalent with secure verification and separate state metadata.
- Never use a token as an AES key simply because both are 32 bytes.

**Encoding adds no entropy**: Base64url only represents bytes for text transport; it does not make a secret stronger.

## 10. DEK, KEK, and CSPRNG in Envelope Encryption

A common design is:

1. **DEK** is generated with a CSPRNG to encrypt data using AES-GCM.
2. **KEK** resides in KMS/HSM (created via an approved key generation mechanism) to **wrap/encrypt the DEK**.
3. The application stores **ciphertext**, nonce/tag, **wrapped DEK**, key ID/version, and required metadata.
4. On read, an authorized service uses the KEK to **unwrap the DEK**, then performs AEAD decryption and verifies the tag.
5. On rotation, new data uses the new key version, while old data remains supported or migrated per policy.

```mermaid
sequenceDiagram
    participant W as Write service
    participant K as KMS/HSM
    participant DB as Data store
    participant R as Read service
    W->>K: Request DEK/KEK operation per IAM
    K-->>W: DEK or key handle + wrapped form per API
    W->>W: AEAD Encrypt with DEK + fresh nonce
    W->>DB: Store ciphertext, tag, nonce, wrapped DEK, key version
    R->>DB: Read envelope per business authorization
    DB-->>R: Ciphertext + wrapped DEK + metadata
    R->>K: Unwrap/Decrypt DEK using exact KEK version
    K-->>R: DEK or result per API
    R->>R: AEAD Decrypt, verify AAD/tag
```

### 10.1. Two Common Ways to Generate a DEK

**Approach A — Application generates the DEK:**

- Application uses `KeyGenerator`/`SecureRandom` from a trusted provider.
- Wraps the DEK under a KMS-managed KEK.
- Raw DEK exists temporarily in process; requires threat modeling for memory, logging, caching, and garbage collection.
- Suitable when the app needs to run AEAD locally without sending all plaintext to KMS.

**Approach B — KMS/HSM generates the DEK:**

- Application calls a data-key creation API or equivalent provider-supported API.
- System may receive a temporary raw DEK plus wrapped/encrypted DEK, or use a non-exportable handle/operation.
- Material generation relies on the provider's managed mechanism, simplifying policy/audit tracking.
- Must verify **specific API behavior**: not every KMS returns a plain DEK; not every HSM supports the same algorithms.

**Never assume "KMS generates keys" means the application never touches the raw DEK.** Some data-key APIs return a plaintext DEK for local encryption. You must protect the DEK in memory and keep it out of logs.

### 10.2. Envelope Information to Store

Illustrative academic schema:

```json
{
  "formatVersion": 1,
  "contentAlgorithm": "AES-256-GCM",
  "kekRef": "billing/prod/invoice-kek",
  "kekVersion": "v5",
  "wrappedDek": "<base64url-wrapped-dek>",
  "nonce": "<base64url-96-bit-nonce>",
  "ciphertextAndTag": "<base64url-aead-output>",
  "aadSchema": "billing-invoice-v1",
  "tenantId": "tenant-01",
  "objectId": "invoice-0042"
}
```

This is **not an official KMS format**; fields like algorithm, key ref, tenant, object, and format version must be bound via **key schedule/AAD or a properly designed authentication mechanism**. Changing `keyVersion` in JSON alone without proper rewrapping or re-encryption **does not migrate** ciphertext to a new key.

### 10.3. Blast Radius of a KEK

One KEK can protect many DEKs. If the KEK is compromised or accidentally destroyed, the impact can span a massive dataset. Key generation policy should define:

- **Key hierarchy** and granularity by service/tenant/data class.
- Which object, batch, session, or scope each DEK covers.
- Entropy/key length and wrapping/unwrapping algorithms.
- KEK origin/custody, import/export, region, and backup.
- Cryptoperiod, versioning, and dependent historical data.

## 11. KMS/HSM: Who Generates Keys and Who May Use Them?

For critical systems, key generation can occur **inside the protected domain of a KMS/HSM**, where private keys or master keys cannot be exported.

| Model | Benefits | Risks / Questions to Verify |
| --- | --- | --- |
| **Application-local CSPRNG** | Flexible, good performance, uses JCA directly | Private bytes in process, secret storage, clone/backup, host IAM |
| **Cloud KMS key generation** | Centralized management, policy/rotation/audit, minimal master key export | Provider support, quotas, scopes, non-exportability, regions/replicas |
| **HSM key generation** | Keys can stay in hardware boundary, accessed via PKCS#11/JCA/SDK | Partitions, key attributes, backup, HA, access policies, vendor support |
| **BYOK/imported key material** | Control over key source outside provider | Original/copies, import channel, zeroization, custody, and destruction scope |
| **Derived key from master/key schedule** | Context-based key separation, fewer root keys | Standard KDF, source entropy, salt/info, rotation/dependency mapping |

### 11.1. Non-Exportable Is a Custody Constraint, Not Full Authorization

A non-exportable private signing key does not easily yield its bytes via API, yet an identity with `Sign` permission can **ask the HSM to sign**. A non-exportable KEK can still be used via `Decrypt`/`Unwrap` to open DEKs if IAM permits.

You must control **two risk categories**:

1. **Exfiltration:** can material be exported, copied, or stored somewhere?
2. **Capability abuse:** who has permission to invoke cryptographic operations without needing the raw bytes?

The property "key is non-exportable" **does not suffice to prove system confidentiality** if Decrypt/Sign permissions are overly broad.

### 11.2. IAM Separation of Duties at Key Generation

| Role | Appropriate Permissions | Should Not Have by Default |
| --- | --- | --- |
| **Key creator/provisioner** | `CreateKey` with proper algorithm, scope, policy, and approval | `Decrypt` all data, self-approve destroy |
| **Key administrator** | Rotate/Disable/ScheduleDeletion per workflow | Read raw DEKs, grant uncontrolled permissions |
| **Encryption service** | Encrypt/Wrap or data-key API per service/purpose | Sign, export private keys, access other tenants |
| **Decryption service** | Decrypt/Unwrap within authorized scope and checks | Modify key policy or decrypt arbitrary objects |
| **Signing service** | Sign with approved key, payload per business logic | Export private signing key, disable audit |
| **Verifier** | Read trusted public key/JWKS to Verify | Private Sign permissions |
| **Security auditor** | List/Describe, audit metadata and evidence | `GenerateKey`/`Decrypt`/`Sign`/`Destroy` unless separately authorized |

**Key-creation permissions must also be constrained.** A principal able to create keys unchecked causes cost, key sprawl, orphan keys, and lifecycle policy gaps.

### 11.3. When Using Imported Key Material

If a key is generated outside KMS with a CSPRNG and then imported, evaluate:

- Do the generation source and provider satisfy policy?
- Are copies left on the generating machine, CI/CD, secret manager, backups, or source HSM?
- Is the import channel protected and authenticated?
- Does the provider support the exact key type/key operations?
- After destroying the imported copy in the cloud, are off-cloud copies handled?

**Destroying a copy at one KMS does not destroy exported/imported material elsewhere.** Copies outside the protected boundary are an essential concern for both **key generation policy** and **destruction policy**.

## 12. The Key Lifecycle Starts the Moment the CSPRNG Produces Bytes

A key should not appear as an "ownerless" byte array. Right at provisioning, governance metadata must be attached.

```mermaid
stateDiagram-v2
    [*] --> Created: Generated by CSPRNG/provider
    Created --> Active: Policy approval + provisioning
    Active --> Retired: Rotate/new use to newer version
    Active --> Disabled: Isolate per policy
    Disabled --> Active: Authorized reactivation
    Retired --> PendingDestruction: Dependencies/retention cleared + approvals
    Disabled --> PendingDestruction: Controlled incident handling
    PendingDestruction --> Destroyed: Provider completes destruction
    Destroyed --> [*]
```

**Conceptual diagram**; actual state machines depend on the KMS/HSM. There is no `Destroyed → Active` path for material that has genuinely been destroyed.

### 12.1. Minimum Metadata at Creation Time

```yaml
keyId: billing/prod/invoice-kek
keyVersion: v5
owner: billing-security
environment: production
tenantScope: tenant-billing
algorithm: AES-256
purpose: invoice-dek-wrapping
origin: provider-generated
custody: managed-kms
exportable: false
allowedOperations:
  - Wrap
  - Unwrap
state: ACTIVE
createdAt: "2026-11-28T00:00:00Z"
rotationReviewAt: "2027-02-28T00:00:00Z"
policyRef: key-policy-billing-v4
auditRef: kms-createkey-072
```

This is **illustrative inventory metadata**, not a requirement that a KMS have an exact `Wrap` API or these exact field names. Algorithm/operation fields must match **actual provider capabilities**; never label a key `AES-256` merely because its resource name includes `aes`.

### 12.2. Rotation Does Not Cure Weak RNG Sources of Old Keys

If a system discovers that during some period DEKs were generated using `java.util.Random`, merely swapping aliases or KEKs does not make old DEKs unpredictable.

You may need to:

1. Stop the faulty key generation process.
2. Fix entropy/CSPRNG across all services.
3. Generate **new keys from a trusted source**.
4. **Re-encrypt data with new DEKs** if old DEKs are guessable, instead of merely rewrapping the weak DEKs.
5. Audit ciphertexts, backups, snapshots, and partners still using old keys.
6. Verify integrity, read/restore, and auditing after migration.
7. Revoke/destroy old keys once retention, recovery, and policy conditions are met.

**Rewrapping a guessable DEK under a strong KEK adds zero entropy to that DEK.** If an adversary holds ciphertexts encrypted directly under the weak DEK, they can still attempt to guess that DEK.

## 13. Deriving Keys via KDF: When Right, When Wrong?

A CSPRNG can generate a high-entropy **master secret**, after which a protocol uses **HKDF or an evaluated key schedule** to derive purpose-specific keys. This differs from generating **an independent key per usage**.

```text
CSPRNG / KMS --> high-entropy master secret
                      |
                      v
                 Standard HKDF
                      |
       +--------------+--------------+
       |              |              |
     key-A          key-B          key-C
  encrypt data    MAC messages    wrap subkeys
       |              |              |
 info="enc/v1"    info="mac/v1"   info="wrap/v1"
```

**Conditions:** use an approved KDF, exact salt/info/domain separation contract, an appropriately high-entropy master secret, clear versioning and rotation, and restrict derivation rights to authorized parties. Never take `SHA256(master || "purpose")` and call it a proven-secure key schedule.

### 13.1. Key Derivation Does Not Create Entropy

A KDF can securely distribute/separate outputs from an input secret per scheme, yet **cannot turn a weak password into a 256-bit-entropy master key**. For passwords, use dedicated password KDFs/hashes like Argon2id/PBKDF2 per policy.

If a potentially compromisable master key derives all tenant keys, calculate the **blast radius**: master compromise can impact many derived keys, depending on structure and observable data.

### 13.2. Salt and Context in HKDF

Typically HKDF has `Extract` and `Expand` steps using salt/info for protocol domain separation. Not every salt must be random, nor is `info` secret key material.

What matters is that **two distinct purposes never accidentally receive the same key** due to colliding context, and that key version/tenant/algorithm are bound per the trust model. Never build a homemade KDF with just `SecretKeySpec` without a reviewed design.

## 14. How to Test a CSPRNG Properly

There are two distinct kinds of testing: **verifying integration correctness** and **evaluating entropy source / DRBG trustworthiness**.

### 14.1. Application Integration Testing

Check:

- APIs use `SecureRandom`/`KeyGenerator`/`KeyPairGenerator` with the right provider and algorithm.
- Key/secret sizes match policy, without truncation during encoding/serialization.
- Two keys created for different resources/versions are never conflated due to configuration bugs.
- No fixed seeds exist in production code/config.
- No raw keys appear in stdout, logs, exceptions, crash dumps, metrics, or audits.
- Encryption/decryption, MAC verification, signature verification, and tamper negative tests behave properly.
- Ciphertext key versions point to the right managed material.
- Permissions block out-of-scope services from generating/using/exporting keys.
- No fallback exists from a failing RNG source to a regular PRNG.

### 14.2. Do Not Use Uniqueness Tests as CSPRNG Proof

For instance, a test that "generates 100,000 keys and checks for no duplicates" can catch obvious **constant output/duplicate state** bugs, yet **proves nothing** about unpredictability or source entropy.

A weak PRNG can still generate billions of distinct values. Therefore:

- Treat such tests as **regression/anomaly checks**.
- Evaluate providers/DRBGs/entropy sources via appropriate documentation/validation.
- Monitor RNG initialization failures, health tests, and alerts when providers report abnormal states.
- Examine behavior under **VM clones, restores, cold boots, and hardware entropy failures**.
- Verify reseed/DRBG policies when specially required.

### 14.3. Deterministic Testing Does Not Mean Seeding Production

Unit tests can use **test vectors** and fixed data to test AES-GCM, HKDF, or signature logic; there is no need to force the production RNG to be deterministic with a seed.

If a test needs reproducible outputs, **inject a test-only RNG abstraction** excluded from production paths, or use fixed bytes as algorithm fixtures. Never assume `SecureRandom(seed)` yields the same sequence across all JDKs/providers.

### 14.4. Checking Algorithm and Provider at Startup

A service may log **provider name, algorithm name, runtime/JDK version, and appropriate self-check results** in operational metadata, **never logging seeds/states/secret outputs**.

If policy mandates FIPS/validated modules, verify **the exact module, version, approved mode, algorithms, and certification scope**; seeing `AES-256` or `SecureRandom` alone does not prove system-wide compliance.

## 15. Monitoring, IAM, and Auditing Key Generation

Key generation can be abused to **create off-policy secrets**, bypass retention, or cause key sprawl.

### 15.1. Audit Evidence to Retain

An academic event:

```yaml
event: crypto.key.created
eventTime: "2026-11-28T09:00:00Z"
service: billing-key-provisioner
principal: principal://prod/billing/key-provisioner
keyId: billing/prod/invoice-kek
keyVersion: v5
keyClass: symmetric
keyAlgorithm: AES-256
origin: provider-generated
provider: managed-kms
purpose: invoice-dek-wrapping
policyRef: key-policy-billing-v4
approvalRef: CHG-2026-1081
operationRef: kms-operation-1081
result: success
```

**Never** log raw AES/HMAC keys, private signing keys, seeds, internal RNG state, raw DEKs, plaintext, or bearer tokens. When logging a **public key** fingerprint for correlation, use an appropriate format and trust policy; do not turn a digest of a symmetric secret into public metadata without assessing leakage and offline key-guessing risks.

### 15.2. Worthwhile Alerts

| Signal | Possible Meaning | Response Direction |
| --- | --- | --- |
| Key creation exceeds threshold or spikes | Key sprawl, abuse, provisioning loop bug | Verify caller, quota, resource owner, audit. |
| Key lacks owner/purpose | Hard to rotate and bound blast radius | Assign owner, find consumers, policy review. |
| Key exportable outside policy | High risk of material copying | Check origin, material custody, and config changes. |
| `GenerateKey` from unfamiliar principal | Possible credential leak or overly broad IAM | Isolate, investigate, and revoke rights if needed. |
| Non-approved algorithm/provider used | Crypto policy mismatch | Fail closed, remediate, migrate. |
| Randomness/provider initialization failure | Risk of generating subpar material | Halt key issuance, alert, no fallback. |
| Key generated with no observed usage/rotation | Orphan key or forgotten lifecycle | Reconcile inventory, service registry, and logs. |
| New key generated yet still encrypting under old version | Incomplete cutover | Check producers, aliases, IAM, backups. |

### 15.3. Which Metrics Are Safe?

You may measure:

- Key creation rate by service/purpose/region.
- Percentage of keys with owner, algorithm, version, policy, and audit record.
- Provider/entropy generation failures.
- Keys past cryptoperiod or lacking consumers.
- Rotation status, import/export counts, and custody exceptions.
- KMS/HSM cost/latency and rate limits.

Never collect histograms of **raw keys** in metrics or log sampling. Collect only protected metadata aligned with privacy/security policy.

## 16. Incident: Discovering Weak RNG or Keys Generated from a Predictable Seed

Suppose many keys were generated by a service using `new Random(timestamp)`. This is no longer a "cosmetic config issue," but potentially a **key-material security incident**.

### 16.1. Recommended Response Steps

1. **Halt the faulty key-generation flow** and block new secret issuance.
2. Identify the affected **time window, services, versions, tenants, and key types**.
3. Locate all ciphertexts, wrapped DEKs, MAC/JWT/opaque tokens, backups, and external consumers relying on suspect keys.
4. Assess whether an adversary could **guess or already possess** keys/seeds, and the impact on data and signatures.
5. Fix the RNG/provisioning and verify the environment/provider before issuing new keys.
6. Generate **genuinely new keys via CSPRNG/KMS/HSM** inside a trusted domain.
7. If **DEKs have weak entropy**, consider **re-encrypting data with new DEKs**, not merely rewrapping weak DEKs.
8. If **signing private keys** had a weak generation source, rotate, revoke trust as needed, and inspect all signers/verifiers/JWKS/certificates.
9. If **HMAC secrets** are weak, rotate secrets and manage legacy message verification per policy.
10. If **random tokens/sessions** are guessable, revoke/reset tokens, terminate at-risk sessions, and add abuse detection.
11. Test data read/restore after migration, inspect snapshots and retention before destroying old keys.
12. Preserve evidence, establish timeline, owner, required notifications, and post-incident audit.

### 16.2. Reseeding Does Not "Fix the Past"

If an RNG issued weak keys, **subsequent reseeding only improves future outputs** per contract. Old keys still exist and remain guessable; changing the RNG does not alter previously issued ciphertexts/signatures/tokens.

Similarly, **rotating a KEK** does not give a **weak DEK** higher entropy. Dependent material and protected data must be addressed per threat model.

### 16.3. What If Private Keys/DEKs Were Copied?

Destroying a managed key in KMS/HSM **does not erase copies** held by an adversary. Distinguish:

- **Unpredictability failure:** key guessed from weak seed/PRNG.
- **Exfiltration:** good key that was copied.
- **Capability abuse:** non-exportable private key, yet adversary holds `Sign`/`Decrypt` API rights.

These three cases can require different actions; **do not just call DestroyKey and conclude confidential data is safe**.

## 17. Case Study: DEK Generation for a Multi-Tenant Invoice Platform

### 17.1. Context

The `invoice-platform` service receives invoices from multiple tenants. Each invoice is encrypted with an **AES-256-GCM DEK**; KMS holds the **KEK** and handles DEK wrapping under the service's principal.

Requirements:

- Keys must be unpredictable, properly typed, and generated by a trusted cryptographic source.
- Never share a DEK across all tenants indefinitely.
- Never log or store raw DEKs in databases/logs.
- KEK has owner/policy/version and rotates on schedule.
- Old invoices/backups remain readable across KEK rotations.
- Audits record service/tenant/purpose without exposing plaintext.

### 17.2. Flawed Design

```text
1. Service initializes java.util.Random(System.currentTimeMillis()).
2. Takes 32 bytes as an AES-256 key.
3. All invoices on a given day reuse the same key and a fixed nonce.
4. Logs the Base64 key in app logs for "easy debugging."
5. Stores ciphertext without key version or nonce.
6. Switches KEK alias v3 -> v4 and destroys v3 immediately.
```

Risks:

- Keys are guessable despite 256-bit storage.
- AES-GCM nonce reuse under the same key breaks confidentiality and integrity.
- Logs become a raw-key leakage channel.
- Ciphertext lacks metadata for proper decryption.
- Backups holding DEKs wrapped under KEK v3 become unrecoverable.
- Key origin/audit records are insufficient to assess compromise.

### 17.3. Improved Design

```mermaid
flowchart TD
    R["Key provisioning policy"] --> K["KMS/HSM generates KEK v5"]
    S["Authenticated invoice-writer"] --> D["CSPRNG/provider generates compliant DEK"]
    D --> A["AES-GCM encrypt with fresh nonce + AAD"]
    K --> W["Wrap DEK per IAM"]
    D --> W
    A --> E["Ciphertext + nonce/tag/AAD format"]
    W --> E
    E --> DB["Store envelope with key ID/version"]
    DB --> RR["invoice-reader + authorization"]
    RR --> UN["KMS Unwrap using exact KEK version"]
    UN --> DEC["AEAD decrypt, verify tag"]
```

Runbook:

1. Provision KEK v5 in KMS with approved algorithm and policy; non-exportable if platform supports it.
2. Separate writer/reader permissions by operation, tenant, and data.
3. Generate independent DEKs per approved scope with CSPRNG; generate nonces per GCM strategy.
4. Store `kekId`, `kekVersion`, `wrappedDek`, `nonce`, `tag`, `ciphertext`, and AAD schema.
5. Block logging of raw DEKs, seeds, plaintext, and credentials.
6. On KEK rotation, write new records with v5; keep v4 able to unwrap historical data within retention.
7. Reconcile dependencies across live DB, backup/DR, and offline exports before destroying v4.
8. Run restore tests and monitor KMS usage.
9. Handle key compromise/entropy failures separately from routine key rotation.

### 17.4. What Auditors Must Verify

- Provisioning API/provider and actual key origin match policy.
- Application uses `SecureRandom`/`KeyGenerator` or KMS data-key APIs, with no fixed seeds.
- Inventory captures key purpose, version, owner, and consumers.
- Ciphertext envelopes contain full metadata, and AEAD tamper tests fail.
- Logs contain no raw keys; KMS audits reflect the right principals.
- Rotation includes migration/backup restore, not just alias swapping.
- Key deletion enforces dual approval and reviews all key dependencies.

## 18. Common Misconceptions About CSPRNG Key Generation

| Misconception | Reality |
| --- | --- |
| "`Random` and `SecureRandom` are both random." | General PRNGs provide no cryptographic unpredictability guarantees. |
| "32 bytes is always secure AES-256." | If the seed/entropy is weak, unpredictability can be far lower. |
| "SHA-256(timestamp) creates a secure 256-bit key." | Hashing creates no new entropy from predictable input. |
| "Base64/hex encoding makes a key stronger." | Encoding only changes representation; it adds zero entropy. |
| "`UUID.randomUUID` works as any key type." | UUID is an identifier; it does not automatically meet AES/HMAC/KEM key contracts/strengths. |
| "`getInstanceStrong()` is always best and free." | Provider/latency/entropy behavior depends on environment. |
| "I should pass a timestamp seed to boost randomness." | Predictable data does not improve a trusted CSPRNG source. |
| "Using `SecureRandom` means AES-GCM nonces can never collide." | Random nonces still have collision probability; you need a uniqueness strategy/usage bound. |
| "Nonces must be secret like AES keys." | GCM nonces are usually public; **uniqueness** is what matters. |
| "A salt is an encryption key." | Salts need not be secret; passwords need appropriate password KDFs/hashes. |
| "Deterministic Ed25519 signing means keys can use a fixed seed." | Initial keypairs still require securely generated secrets. |
| "Take 32 bytes to make an RSA private key." | Asymmetric algorithms require specific KeyGen/parameter validation. |
| "HMAC-SHA256 keys and AES keys can be shared freely." | Separate purposes; use independent keys or standard KDF/domain separation. |
| "Non-exportable keys cannot be abused." | IAM `Decrypt`/`Sign` can be abused without exporting. |
| "KMS key generation means the app never sees a DEK." | Some APIs return temporary plaintext data keys for local app encryption. |
| "Rotating a KEK makes a weak DEK strong." | Rewrapping adds no entropy to an old DEK. |
| "Key destroyed means copies in logs/backups are gone too." | You must scope and handle copies outside KMS. |
| "An unbiased histogram proves an RNG is secure." | Statistical sanity checks do not prove cryptographic unpredictability. |
| "Reseeding after a failure makes old keys secure." | Keys generated during the failure window still need separate remediation. |

## 19. Testing and Operational Assessment Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| **API selection** | Code uses `Math.random()`/`Random` to generate secrets | Static scan/test detects and blocks release. |
| **Key size** | AES key does not meet policy size | Provisioning or encryption is rejected. |
| **Provider support** | JDK/HSM lacks approved algorithm | Fail closed; do not fall back to weak algorithms. |
| **Seed handling** | Config contains fixed seed or timestamp seeding | Block production deployment and investigate generated keys. |
| **Key separation** | AES and HMAC share the same raw secret | Raise finding, split keys or apply standard KDF. |
| **Nonce uniqueness** | AES-GCM repeats nonce under the same key | Tests/regression block it; trigger incident handling if it occurred. |
| **AEAD tampering** | Modify ciphertext, nonce, or AAD | AEAD verification fails, never returns unauthenticated plaintext. |
| **Secret logging** | Key bytes printed to logs/errors | Block; treat as secret leak and rotate within scope. |
| **Exportability** | Production private key requested for export to debug | Denied per policy. |
| **Wrong tenant** | Tenant A service uses key B | Rejected by IAM/object authorization. |
| **Clone/restore** | VM/container snapshot generates identical keys | Review RNG seeding/reseeding; halt issuance unless assured safe. |
| **Entropy failure** | Provider reports initialization/health error | Stop key generation, alert, no fallback. |
| **Key inventory** | New key lacks owner/purpose/version | Raise finding, restrict activation. |
| **KMS audit** | GenerateKey/ImportKey lacks ticket | Alert, verify principal/approval. |
| **Rotation** | New KEK v4 exists yet writer still uses v3 | Cutover does not PASS; inspect logs/policy. |
| **Backup** | Old wrapped DEK only opens with KEK slated for destruction | Block destruction until restore/migration passes. |
| **CSPRNG regression** | 10,000 outputs have no duplicates | Treat only as sanity check, **never as entropy certification**. |
| **Weak-key incident** | DEKs previously generated with weak PRNG | Evaluate and re-encrypt with new DEKs as needed, not just rewrap. |
| **HSM compromise** | Private key non-exportable yet `Sign` abused | IAM/incident response; do not assume private key was exported. |
| **Audit hygiene** | Monitoring collects key samples to test randomness | Reject; collect only safe metadata. |

## 20. Production Checklist for CSPRNG Key Generation

1. **Purpose:** Is the key for AES, HMAC, data encryption, key wrapping, signing, or key establishment? Do not mix purposes without justification.
2. **Algorithm:** Do key algorithm, size/curve/parameter set match crypto policy and actual provider support?
3. **CSPRNG:** Is the generation source Java `SecureRandom`/`KeyGenerator`/`KeyPairGenerator` or an approved KMS/HSM? Are regular PRNGs avoided?
4. **Entropy:** Are OS/provider/DRBG evaluated and properly configured? No timestamps, fixed seeds, or homebrew entropy.
5. **Startup:** Does it fail closed when entropy/provider is unavailable rather than issuing weak secrets?
6. **Clone/fork:** Have VM snapshots, container cloning, restores, and RNG state lifecycles been accounted for?
7. **Key length:** Does bit length reflect algorithm and policy rather than Base64 length or digest size?
8. **Key separation:** Do AES/HMAC/DEK/KEK use separate material or approved KDF/domain separation?
9. **Nonce:** Does AES-GCM enforce a strategy preventing nonce reuse under the same key plus usage bounds?
10. **Salt/token:** Are public salts, unpredictable tokens, password KDFs, and secret keys clearly distinguished?
11. **Asymmetric:** Are RSA/ECDSA/Ed25519/X25519/ML-KEM created via algorithm-specific KeyGen rather than manual byte assembly?
12. **Custody:** Is the key held in KMS/HSM, keystore, or process? Is it non-exportable when needed?
13. **BYOK:** For externally imported keys, have all copies, seed sources, transport, and export rights been inventoried?
14. **IAM:** Which services may Generate/Import/Encrypt/Decrypt/Sign/Destroy? Are least privilege, scope, and separation of duties enforced?
15. **Inventory:** Are key ID/version, owner, algorithm, purpose, origin, state, and consumers registered right after generation?
16. **Audit:** Are generation events and policy/versions logged without storing raw keys/seeds/DEKs?
17. **Envelope:** Do ciphertexts store wrapped DEKs, key references/versions, nonce/tag/AAD format, and proper backup/restore paths?
18. **Rotation:** Are cryptoperiods, migration plans, legacy reads, and dependent historical data covered?
19. **Compromise:** If an RNG is weak or a seed leaks, is there a runbook to identify the key cohort and re-encrypt data as needed?
20. **Testing:** Have tampering, wrong-key, duplicate-state, provider failure, quotas, concurrency, and negative authorization been tested?
21. **Compliance:** If a validated module is required, is there evidence for the provider/module/mode rather than just a `SecureRandom` label?
22. **Destruction:** Before destruction, are live/backup/export inventories, retention clearance, restore tests, approvals, and authoritative final states verified?

**Remember:** **A CSPRNG is the foundational prerequisite for generating unpredictable key material**, yet bit length, algorithm name, or statistical test results do not by themselves prove security. In Java, prefer `SecureRandom` and `KeyGenerator`/`KeyPairGenerator`; for critical systems, consider KMS/HSM to control where keys are generated and used. After creation, a key still needs **a clear purpose, least-privilege IAM, key ID/version, DEK/KEK protection, proper nonce rules, rotation, auditing, and incident response**. A key generated from a weak source **cannot be cured merely by rewrapping or changing an alias**; you must evaluate and replace the key material itself along with dependent data/sessions per the threat model.
