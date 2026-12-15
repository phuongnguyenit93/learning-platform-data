# Predictable Randomness — When Cryptographic Random Numbers Become Predictable

## 1. What Is Predictable Randomness?

**Predictable randomness** occurs when values treated as "random" by a system can be **predicted, deduced, or recreated** by an adversary at feasible cost. This is an especially severe cryptographic risk because many secrets are built from random bytes: **AES keys, RSA/ECC private keys, key-agreement secrets, session keys, account recovery tokens, and certain protocol nonces**.

A value that looks "chaotic" with no obvious visual pattern to the human eye **is not synonymous with cryptographic unpredictability**. An ordinary pseudorandom generator can produce long, evenly distributed sequences whose entire stream is determined by a **seed** with very few possibilities or one that has already leaked.

For instance, an application creates a reset token from the current time using an ordinary pseudorandom generator. An outsider can estimate the timeframe when the token was created, narrow the set of candidate seeds, and predict the token. Likewise, if a private key is generated from a low-entropy source, an adversary can test candidate input states to locate the key matching a public key.

In **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this topic sits in the **Secure randomness** chapter and connects directly to the key lifecycle: **generation, provisioning, storage, usage, rotation, revocation, and destruction**. A weakly generated private key **cannot become strong merely by placing it in a KMS/HSM afterward**; protection must start with the random source at key creation time.

> **Core rule:** To generate **cryptographic secrets**, use an appropriate **CSPRNG/DRBG** initialized from a trusted entropy source via standard cryptographic APIs. Never substitute `Random`, timestamps, PIDs, counters, custom UUIDs, or hashes of predictable inputs.

### Two Key Questions

1. **Can an adversary predict future outputs or recreate prior outputs?** This concerns the security of the generator and its internal state.
2. **Do values requiring independence/non-repetition actually satisfy protocol rules?** This is a separate concern, especially for AES-GCM/CTR nonces and digital signing randomness.

A strong CSPRNG does not automatically guarantee non-repetition at very large sample counts, and a non-repeating counter is rarely suitable for **creating secrets**.

## 2. Terminology: Random, Entropy, Seed, PRNG, CSPRNG, and DRBG

| Term | Meaning | What to remember |
| --- | --- | --- |
| **Entropy** | Uncertainty of a source or input distribution under a suitable model | Byte length **does not equal** bits of entropy |
| **Entropy source** | Source producing physical/system data with uncertainty, collected and conditioned | Must assess source quality and failures, not just inspect outputs |
| **Seed** | Material initializing or supplementing generator state | Guessable/leaked seeds can break RNG security depending on design |
| **PRNG** | Pseudorandom generator determined by state/seed | Suits simulations, games, testing; not cryptographically secure by default |
| **CSPRNG** | PRNG designed to resist prediction under cryptographic security models | Suitable for keys/tokens when properly initialized |
| **DRBG** | Deterministic Random Bit Generator: deterministic bit generator with explicit security/seed/reseed requirements | Standard mechanisms may use block ciphers, hashes, or HMAC |
| **TRNG** | True/Hardware Random Number Generator drawing uncertainty from physical or device phenomena | Can suffer faults/bias; needs conditioning and health checks |
| **Reseed** | Updates generator state from fresh entropy | Follow generator design; never add timestamps to seeds manually |
| **Forward/backtracking resistance** | Properties resisting deduction of future/past outputs after partial state compromise per specific design | Do not assume all RNG APIs provide identical guarantees |
| **Nonce** | Value used once within a key/protocol scope where required | Usually requires **uniqueness**, not necessarily secrecy |
| **Salt** | Auxiliary public value for KDF/password hashing | Typically needs uniqueness/non-collision per purpose; not a secret |
| **Key material** | Secret material used in cryptographic keys | Requires entropy and algorithm-specific length/format |

### Is a 256-Bit Seed Always 256 Bits of Entropy?

**No.** If an application takes a timestamp integer with roughly 1 million possibilities and hashes it into 32 SHA-256 bytes, the output is 256 bits long yet real entropy does not rise to 256 bits. An adversary can simply hash the one million candidate timestamps.

~~~text
weakSeed = currentTimeMillis()
seedBytes = SHA-256(encode(weakSeed))   # 32 bytes long
~~~

`seedBytes` looks long enough for an AES-256 key, yet actual possibilities equal only the unknown `weakSeed` values. **Hashing creates no new entropy from a predictable source.**

## 3. Why Are Ordinary PRNGs Unsuitable for Cryptography?

A **Pseudo-Random Number Generator (PRNG)** can yield distributions that look random under statistical tests. Yet in many general-purpose PRNGs, knowing part of the state or a few outputs allows recovering state or predicting future outputs.

### 3.1. Java's `java.util.Random` Serves Different Purposes

`java.util.Random` uses a deterministic generator with limited state (in standard Java implementations, a 48-bit internal LCG state). It is useful for **simulations, test data selection, and reproducible behavior**, yet **is not a cryptographic secret generator**. `ThreadLocalRandom` and `SplittableRandom` should likewise never be chosen for private keys, reset tokens, secret OTPs, or session secrets.

For example, two `Random` objects initialized with the same seed yield identical sequences:

~~~java
import java.util.Arrays;
import java.util.Random;

public final class PredictableRandomDemo {
    public static void main(String[] args) {
        Random a = new Random(12345L);
        Random b = new Random(12345L);

        byte[] first = new byte[16];
        byte[] second = new byte[16];

        a.nextBytes(first);
        b.nextBytes(second);
        System.out.println(Arrays.equals(first, second)); // true

        // This is useful reproducibility in tests, not secrecy.
    }
}
~~~

An attacker does not even need to know the exact seed up front. If the seed came from time, PID, or easily observed state, the candidate set is small. If the RNG algorithm is not designed against state recovery, public values generated from the same RNG can also help predict separate secret values.

### 3.2. How CSPRNGs Differ from Ordinary PRNGs in Security Goals

A **CSPRNG** is designed so that an adversary observing outputs and knowing the algorithm still cannot feasibly predict future secret bits if **internal state and entropy sources are adequately secure**. The generator must also support state updates and recovery across modeled failures.

However, "calling an API named `SecureRandom`" is no magic shield if the environment is flawed: outdated runtimes, broken entropy sources, improperly snapshotted/copied RNG state, tampered seeds, or faulty hardware can weaken results. Choose standard APIs, keep platforms updated, and govern key-generation architecture.

## 4. Common Sources of Predictable Randomness

| Mistake | Why dangerous | Remediation |
| --- | --- | --- |
| **Seeding with timestamps** | Adversaries can usually guess the creation timeframe | Use platform cryptographic RNG; never manually seed with time |
| **Seeding with PID, hostname, or username** | Small value space / publicly observable | Never treat system metadata as secret entropy |
| **Seeding with hash of a static string** | Hash of a constant stays deterministic and reproducible | Draw entropy from trusted sources |
| **Using `Random` for keys/tokens** | State/algorithm fails CSPRNG requirements | `SecureRandom`, standard keygen APIs, or KMS/HSM |
| **Constants or fixed seeds in production** | Multiple runs can produce identical streams | Fixed seeds only in non-secret tests |
| **Seeds derived from weak passwords** | Adversary runs dictionary/guess attacks | Password KDF for passwords; secret generation needs real entropy |
| **Cloning VM/container with custom RNG state** | Clones can continue from identical state | Let OS/runtime manage CSPRNG; assess snapshot/fork and refresh/reseed |
| **Faulty or manipulated hardware entropy source** | DRBG receives less entropy than assumed | Evaluated collection, health checks, and failure handling |
| **Manually mixing a few random-looking sources** | Output can remain predictable or biased | Use vetted entropy collectors/DRBGs |
| **RNG internal state exposure** | Outputs may be deducible depending on mechanism | Harden processes/hosts; select DRBGs with suitable properties and reseeding |

### 4.1. Can Timestamps or UUIDs Be Used as Secrets?

A timestamp is useful for **logs, sorting, and identifiers**; that does not make a timestamp a secret. UUID is an **identifier format**, and different UUID versions/implementations have different properties. Never infer every UUID is unguessable simply because it looks long and hexadecimal.

When needing a **token with cryptographic entropy**, request **32 bytes from a CSPRNG** and represent them as Base64url or hex. For public identifiers, policy-compliant UUIDs can work; however, **public identifiers never substitute for access control and authentication proofs**.

### 4.2. Does Any "Noise" Source Guarantee Security?

Variations in temperature, response latency, or sensor readings may contribute to certain entropy source designs, yet you should never take a few readings and XOR/hash them as a cryptographic RNG. Randomness must be **estimated within a source model**, controlling bias, correlation, and health failures.

Observing a byte sequence with "no obvious pattern" or a nice histogram **does not prove** the source has sufficient entropy to generate private keys.

## 5. True Entropy, DRBGs, and Initialization Flows

A cryptographic RNG architecture typically comprises these steps:

~~~mermaid
flowchart TD
    E[System-evaluated entropy sources] --> C[Collect, assess, and condition by design]
    C --> S[Seed / instantiation for CSPRNG-DRBG]
    S --> G[Generate cryptographic pseudorandom bytes]
    G --> K[Key material, secrets, tokens, suitable nonces]
    S --> R[Reseed when needed per policy/design]
    E --> R
    R --> S
    H[Health checks and RNG error monitoring] --> C
    H --> R
~~~

### 5.1. Seeding Is Not Simply "More Bytes Is Always Better"

A DRBG with a large internal state does not automatically prove its seed input held enough entropy. You must assess **the source** and collection process. Trusted entropy sources can be supplied by the operating system, cryptographic hardware, or evaluated modules; mechanisms vary by platform.

For example, a DRBG serving a 128-bit security strength must be initialized with entropy meeting design requirements. Never grab **128 output bits from a weak RNG** and declare it 128 bits of entropy.

### 5.2. What Is Reseeding?

**Reseeding** updates DRBG state with fresh entropy per algorithm rules. Some systems reseed periodically or by output quotas, while others rely on OS APIs/infrastructure. Avoid forcing manual reseeds on every request with timestamps; doing so adds complexity, hurts performance, or introduces risk if tampering with state improperly.

When high assurance is required, inspect reseed characteristics, **prediction resistance**, post-compromise recovery, and vendor certifications. Recognize that **a DRBG's cryptographic prediction resistance** is a specific technical property, distinct from loosely saying "the sequence looks hard to guess."

### 5.3. Health Checks Do Not Prove an RNG Is Secure

Systems must detect entropy source faults like stuck outputs, repeats, or abnormal distributions. Source health checks plus startup/continuous tests help catch failures; details depend on hardware/standards.

**However:** passing statistical checks or single checks on short byte runs **does not prove** a generator is a CSPRNG. Algorithm selection, entropy estimation, and sound implementation remain central.

### 5.4. Standards and Assessment Frameworks

In systems with compliance mandates, technical frameworks like **NIST SP 800-90A** (DRBG), **SP 800-90B** (entropy sources), and **SP 800-90C** (RBG constructions) help specify components and auditable evidence. Never claim compliance simply because code uses a hash function or calls `SecureRandom`; check actual certifications, configurations, and operational scopes.

## 6. How Does Predictable Randomness Break Cryptographic Keys?

### 6.1. AES Symmetric Keys

An AES-256 key is **32 bytes** long, yet if all bytes come from a PRNG whose seed has only thousands or millions of possibilities, an adversary can search plausible seeds instead of searching the ideal \(2^{256}\) key space.

Conceptual example:

~~~text
weakSeed = encode(serverStartTime)
AES256Key = first32Bytes(PRNG(weakSeed))

Representational key length: 256 bits
Adversary seed search space: potentially tiny
=> Effective security is bounded by seed/PRNG predictability.
~~~

Placing this key into an encrypted keystore or KMS after creation **does not change how it was generated**. If an adversary can recreate the key, storage controls cannot restore secrecy.

### 6.2. RSA/ECC Private Keys

RSA, ECDSA/Ed25519, ECDH/X25519, and public-key schemes all rely on properly generated secret material. Weak entropy sources can lead to predictable private keys, duplicated key pairs, or unintended mathematical relationships.

In RSA, generating primes with a weak RNG causes severe risks; in certain bug classes, multiple RSA moduli share prime factors, allowing private keys to be computed by comparing public moduli. In elliptic-curve keys, if private scalars come from a small source space, an attacker can test candidates against the public key.

**Never write custom RSA prime or ECC scalar generation code** to "control entropy." Use `KeyPairGenerator`, trusted cryptographic providers, or KMS/HSM supporting the algorithm with evaluated randomness.

### 6.3. Session Key-Agreement and Forward Secrecy

In (EC)DHE, ephemeral private agreement keys establish shared secrets for a session. If ephemeral private keys are predictable or repeat across sessions due to a faulty RNG, an adversary can compute shared secrets and derived session keys, weakening or breaking **forward secrecy** expectations.

Do not assume simply using an "ephemeral key" in a protocol is enough; **ephemerals must be created via an appropriate cryptographic source, lifecycle-managed, and destroyed after use**.

## 7. Risks in Digital Signatures: ECDSA, RSA-PSS, and EdDSA

### 7.1. ECDSA Requires Protecting Signing Nonces

ECDSA uses a secret value **`k`** per signature. If `k` repeats under certain conditions, or is predictable/exposed, **the private signing key can be recovered**. This is among the most dangerous consequences of predictable randomness.

Protections:

- Use evaluated standard signing libraries; never create `k` via `Random`, timestamps, or counters.
- **Deterministic ECDSA** mechanisms like RFC 6979 derive `k` cryptographically from the private key and message, avoiding per-signature reliance on fresh random draws. Yet **the initial private key must still be generated securely**.
- Never pair a custom `k` generator with an ECDSA API or bypass provider checks.

### 7.2. RSA-PSS Also Uses Randomness

RSA-PSS typically uses a salt during signing per signature parameters and algorithm. Salt selection must follow standard rules and suitable providers. **Never replace the salt with a constant or guessable value** just to make signatures repeatable, unless a specific standard variant/protocol specifies and validates it.

Even with a strong signature scheme, an RSA private key generated from weak entropy remains an independent risk.

### 7.3. Ed25519 and Determinism

Standard Ed25519 implementations use deterministic signing derived from the private key and message, avoiding an application-supplied per-signature nonce as in randomized ECDSA. **This does not remove the need for sufficient-entropy seeds/private keys**, protecting private keys, validating protocols properly, and avoiding implementation bugs.

### Comparison Table

| Operation | Related randomness | If randomness is weak |
| --- | --- | --- |
| **ECDSA/Ed25519/RSA private keygen** | Initial secret material | Private key may be guessable or duplicated |
| **ECDSA signing with random `k`** | Per-signature secret nonce | Risk of private key exposure if `k` repeats, biases, or leaks |
| **Standard deterministic ECDSA signing** | `k` securely derived from private key and message | Still depends on private key secrecy and implementation |
| **RSA-PSS signing** | Algorithm salt/padding | Non-compliance can degrade assurances and interoperability |
| **Standard Ed25519 signing** | Initial key seed, standard internal arithmetic | Leaked seed/private key or implementation flaws break security |
| **ECDHE key agreement** | Ephemeral private agreement key | Can lose session confidentiality / forward secrecy |

## 8. Nonces, IVs, Salts, and Tokens: Not Everything Needs "Secrecy"

A common misconception is that because `SecureRandom` creates keys, **every IV, salt, and nonce must be kept secret**. In practice, many values are **public** yet must meet distinct conditions.

| Value | Needs secrecy? | Critical condition |
| --- | --- | --- |
| **AES key / HMAC key / private key** | **Yes** | Generated with CSPRNG; protect material and usage permissions |
| **Reset token / bearer token / API secret** | **Yes** | Unguessable, sufficient entropy, suitable TTL/permissions |
| **IV for AES-CBC** | Usually no | Fresh and **unpredictable prior to plaintext choice/commitment** per CBC rules |
| **Nonce for AES-GCM** | No | **Zero repetition under the same key**; 96 bits normally preferred |
| **Counter block in AES-CTR** | No | Never repeat counter blocks under the same key; avoid overflow |
| **Salt for password hashing** | No | Distinct per verifier/context, adequate length, stored with parameters |
| **Salt for HKDF** | Usually no | Per protocol/KDF rules; not treated as secret key |
| **Public session ID not used as bearer secret** | No | Uniqueness and context binding; does not replace authentication |

### 8.1. When to Use Random Nonces vs. Counters?

For AES-GCM, two strategies can fit depending on design:

- **96-bit random nonces from CSPRNG:** simple and common, yet carry a **collision probability**; track per-key encryption limits per spec/policy.
- **Coordinated deterministic/counter nonces:** can guarantee non-repetition if allocation rules are genuinely unique, persist across restarts, avoid node/region collisions, and prevent overflow.

**Predictability of a GCM nonce is not automatically an issue** if the protocol only requires uniqueness; however, **reusing a nonce with the same key is a severe flaw**. Conversely, CBC IVs/nonces cannot blindly use public counters because CBC requires unpredictability in standard security models.

In particular, **never draw from `Random` to generate nonces** merely because outputs look random while ignoring collisions and cross-node correlations. Multi-instance systems must clarify scope and allocation.

### 8.2. Reset Tokens and Passwords Have Different Entropy Models

User-chosen passwords have limited entropy and need a **password KDF** (Argon2id/scrypt/PBKDF2 per policy) to protect verifiers against offline guessing. A reset token drawn from **32 CSPRNG bytes** already holds high entropy; servers can typically store **a hash of the token** and enforce TTL + one-time use. Never hash a timestamp and treat it as a high-entropy reset token.

**HMAC keys** must likewise be generated secretly from an appropriate CSPRNG; HMAC's reliance on hashing does not permit using a weak password as an HMAC key without design evaluation.

## 9. Java: Using `SecureRandom` Properly

In Java, use **`java.security.SecureRandom`** or cryptographic key generation APIs backed by an appropriately configured secure source. For AES keys, **`KeyGenerator`** is the right API; for asymmetric key pairs, use **`KeyPairGenerator`**. In high-assurance systems, offload key generation into a KMS/HSM supporting the key type.

### 9.1. Good Example: Creating Reset Tokens, AES Keys, and EC Key Pairs

The code below uses Java 11+ and standard JCA/JCE APIs. Its purpose is to demonstrate **the random source and the distinction between secrets/tokens and key objects**. It omits token-delivery endpoints or saving key material to files.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class SecureRandomExamples {
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] newRandomTokenBytes() {
        byte[] tokenBytes = new byte[32]; // 256-bit length
        RNG.nextBytes(tokenBytes);
        return tokenBytes;
    }

    static SecretKey newAes256Key() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static KeyPair newEcKeyPair() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"), RNG);
        return generator.generateKeyPair();
    }

    public static void main(String[] args) throws Exception {
        byte[] rawToken = newRandomTokenBytes();
        String token = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(rawToken);

        // Server stores token digest, account, purpose,
        // expiresAt, and consumedAt; never plaintext tokens.
        byte[] tokenDigest = MessageDigest.getInstance("SHA-256")
                .digest(token.getBytes(StandardCharsets.US_ASCII));

        SecretKey aesKey = newAes256Key();
        KeyPair ecKeyPair = newEcKeyPair();

        System.out.println("Token digest length: " + tokenDigest.length);
        System.out.println("AES algorithm: " + aesKey.getAlgorithm());
        System.out.println("EC public key algorithm: "
                + ecKeyPair.getPublic().getAlgorithm());

        // Never log token, AES key, EC private key, or getEncoded().
        Arrays.fill(rawToken, (byte) 0);
        Arrays.fill(tokenDigest, (byte) 0);
        // String token may still linger in memory: best effort.
    }
}
~~~

**Explanation:**

1. `new SecureRandom()` requests a cryptographic generator per JVM and OS configuration/providers; **specific algorithm/provider depends on runtime**. It is far more appropriate than `Random` for secrets. Use an updated, properly configured runtime.
2. `nextBytes` draws 32 bytes for the token. **256-bit length does not prove 256 bits of entropy** if the source/runtime has faults; hence environment governance is required.
3. `KeyGenerator` and `KeyPairGenerator` let the cryptographic provider handle algorithmic key creation rather than manually assembling private key bytes.
4. `Base64url` is only **representational encoding**, not token secrecy protection. Avoid writing tokens to logs, URL analytics, or crash dumps; enforce TTL, scope, and one-time use.
5. The EC key-pair example avoids custom signing math. In real applications, manage private keys inside a keystore/KMS/HSM and restrict export.

### 9.2. Should You Call `SecureRandom.setSeed(System.currentTimeMillis())`?

**No.** Never use timestamps, PIDs, or weak passwords to manually initialize cryptographic generators. `SecureRandom` follows provider-specific seeding rules; a `setSeed` call may supplement already-initialized state without replacing the entire seed, yet **you must never rely on adding predictable data to improve security**.

Never call `new SecureRandom(new byte[]{...})` with a fixed or predictable byte array in production. Let the runtime and OS supply entropy via evaluated mechanisms, or configure standard DRBGs/providers per policy.

### 9.3. Should You Use `SecureRandom.getInstanceStrong()` for Every Request?

Not necessarily. `SecureRandom.getInstanceStrong()` selects an algorithm per JVM configuration for cases needing a strong configured source, yet **can differ across platforms** and in some environments may wait on entropy. Never replace every `SecureRandom` call on hot request paths with `getInstanceStrong()` without evaluating the API, throughput, latency, and provider settings.

Use trusted providers/runtimes, select DRBGs per product/compliance needs, and monitor errors. **Never downgrade to `java.util.Random`** if `SecureRandom` is unavailable or raises an error.

### 9.4. Java DRBGs and Compliance Environments

Some JVMs support `SecureRandom` with the **`DRBG`** algorithm depending on provider. Configurability, security strength, and prediction-resistance/reseeding depend on provider and platform. Avoid writing custom DRBGs in application code when standard cryptographic APIs meet goals; when FIPS or HSM mandates apply, inspect specific **modules, versions, operating modes, and certifications**.

## 10. RNGs in Containers, Serverless, VMs, Snapshots, and Distributed Systems

### 10.1. Risks of Duplicating State

If a system manages its own PRNG/DRBG and **clones/snapshots state after initialization**, two clones can resume from identical state and produce duplicate secret streams. This is especially dangerous for:

- Ephemeral TLS/ECDH session key pairs;
- Password-reset/recovery tokens and session secrets;
- AES-GCM nonces if nonce construction or state is duplicated;
- User keys generated at boot time.

Modern OSes/runtimes may include protections across **fork, snapshot, or clone**, yet do not assume every JVM version, native library, HSM driver, or custom generator handles them cleanly. For products initializing from snapshots or checkpoint/restore, **review platform documentation** and test system behavior by design.

### 10.2. Very Early Boot

Some embedded environments, IoT devices, or freshly booted OSes may lack sufficient entropy if sources are poorly provisioned. Modern OS APIs typically track RNG readiness; however, if firmware or applications bypass readiness checks to "avoid waiting," they risk generating predictable keys.

**Right response:** wait for an authorized source, report an error, or refuse to issue secrets when RNG conditions are unmet. **Never fall back** to timestamps, counters, or guessable data.

### 10.3. Do Multiple Nodes Need a Shared Seed to Synchronize?

**No.** Fixing a seed "so every node generates the same key" is a severe architectural flaw. When multiple nodes must share **one DEK**, that key must be **issued and distributed via KMS/HSM/secret-management** with permissions, versioning, and auditing—never synchronized by regenerating private keys from an easily leaked shared seed.

If **each node needs its own secret**, generate distinct keys in the right boundary or receive key material from a key management service. For GCM nonces, nodes must coordinate **uniqueness under a shared DEK**, never assuming randomness or simple local counters provide an absolute guarantee.

## 11. KMS/HSM and Key Lifecycle: Protecting from Key Creation Onward

A **Key Management Service (KMS)** and **Hardware Security Module (HSM)** help centralize key generation, protection, usage, and auditing. Distinguish carefully:

- **Generating keys inside KMS/HSM:** the vendor controls the RNG/DRBG source and protection requirements within the service/module boundary.
- **Importing keys from an application:** if a key was created externally via a weak RNG, importing it into KMS/HSM **does not fix its initial entropy**.
- **Calling DEK generation APIs:** some KMSes return a plaintext DEK alongside a wrapped copy; the application must still protect the DEK during use and minimize its lifetime in RAM.
- **Non-exportable keys:** KMS/HSM can block private key export and allow only `Sign`, `Decrypt`, or `Derive` operations by key type. Verify supported algorithms and product policies.
- **Auditing:** log key ID, caller, purpose, timestamp, status, and outcome; never log seeds, key material, nonces that protocols require secret, or tokens.

### Lifecycle and Responsibilities

| Stage | Randomness controls | Key management controls |
| --- | --- | --- |
| **Design** | Specify security strength, RNG type, entropy/nonce rules | Owner, custodian, key usage, algorithms, and cryptoperiod |
| **Key creation** | Compliant CSPRNG/DRBG, evaluated entropy source | KMS/HSM/keystore, key ID/version, export restrictions |
| **Provisioning** | Never regenerate from shared/guessable seeds | Distribute created keys over protected channels with least privilege |
| **Usage** | Mode-compliant random nonces/IVs or counters; unpredictable ephemeral keys | Only authorized services can `Sign`/`Decrypt`/`GenerateMac` |
| **Rotation** | Generate genuinely independent fresh keys; never reuse weak seeds | Swap key versions, shift traffic, retain ability to read older data |
| **Revocation** | Assess which keys were affected by RNG defects | Block usage, revoke certificates/grants, notify stakeholders |
| **Destruction** | Avoid retaining unintended seeds/copies | Destroy key material per workflow, manage backups and auditing |

### Key Owners, Custodians, and Users

The **key owner** defines sensitivity, algorithms, random source requirements, and weak-key remediation plans. The **key custodian** operates KMS/HSM, configures key policies, verifies protection boundaries, rotation, and logs. The **key user (application)** calls key/token generation APIs properly without downgrading. **Security reviewers/auditors** examine RNG configuration evidence, entropy incidents, and remediation of keys issued during faulty periods.

**Separation of duties** remains vital: someone managing key policies should not automatically hold permission to sign or export DEKs. A strong RNG cannot fix broken authorization, and proper IAM cannot make a predictably generated key secure.

## 12. Consequences for Envelope Encryption, KDFs, and Password Hashing

### 12.1. Envelope Encryption

In **envelope encryption**, a **random DEK** encrypts data with AES-GCM, while a **KEK** in KMS/HSM wraps the DEK. Two separate randomness issues apply:

1. **The DEK must be generated via an appropriate CSPRNG.** If the DEK is guessable, even when wrapped by a strong KEK, an attacker can directly test candidate DEKs against ciphertexts.
2. **The GCM nonce of each encryption** must never repeat under the same DEK. A strong DEK does not prevent nonce-reuse failures.

If the KEK is a randomly generated symmetric key, the KEK itself also needs a secure source. **Rotating a KEK** may only require rewrapping DEKs; if a **DEK is suspected weak or compromised**, merely rewrapping the DEK fixes nothing—evaluate **replacing the DEK and re-encrypting data**.

### 12.2. KDFs Cannot "Repair" Missing Entropy

**HKDF** derives keys from suitable input secrets and enforces purpose separation, yet **cannot create fresh entropy** from a low-entropy seed. If an ECDH shared secret is guessable because an ephemeral private key was weakly generated, running HKDF over that shared secret will not restore session secrecy.

For **human-chosen passwords**, use a password KDF such as Argon2id, scrypt, or PBKDF2 per policy to slow offline guessing. Yet these KDFs also **cannot turn a weak password into entropy equivalent to a 256-bit random key**. To create independent AES keys, use a CSPRNG or an approved key-generation service.

### 12.3. Salts Are Not Secrets

Password hashing salts generally **do not need unpredictability**, yet should be **independent/distinct per record and purpose** by design. A CSPRNG is the standard way to create fresh salts avoiding collisions; salts can be stored alongside hashes and KDF parameters.

**Never rely on salts alone as proof of authentication**, and do not confuse salts with **pepper**—a system-level secret if used by the design.

## 13. Detecting, Responding to, and Remediating RNG Incidents

Suppose the security team discovers a firmware build generated private keys at boot using a PRNG seeded from a timestamp. Thousands of devices may be affected, with their public keys already registered in the system.

It is **not enough** to patch firmware only on future devices. Keys already generated before the fix **remain weak**.

### Conceptual Runbook

1. **Scope the incident:** application/firmware/JVM versions, deployment timestamps, regions, tenants, and key/token types produced by the affected RNG.
2. **Isolate the faulty source:** stop issuing new keys/tokens via the weak RNG path, upgrade sources/libraries, block fallbacks, and verify stability.
3. **Assess issued artifacts:** catalog DEKs/KEKs, private signing keys, ECDH keys, session tokens, reset tokens, IVs/nonces, and backups created during the defect window.
4. **Revoke/replace:** generate fresh key material **independently from the fixed CSPRNG**; update public keys/certificates, grants, and key versions; invalidate older tokens per risk level.
5. **Protect historical data:** if DEKs were weak, assess potential unauthorized decryption and re-encrypt data; if only a KEK was suspect, examine wrapped DEKs and related data as well.
6. **Signature impact:** if private signing keys were weak or ECDSA nonces were impacted, inventory signatures/certificates, evaluate forgery risk, and require re-verification/revocation per policy.
7. **Audit and notify:** preserve secure logs, timelines, key inventories, and remediation decisions; notify dependent systems and data owners where needed.
8. **Prevent recurrence:** add RNG checks to security review checklists, verify provider configs, entropy error handling, and snapshot/clone tests where applicable.

### Risks That Cannot Be Solved by "Just Rotating Keys"

If an adversary already captured ciphertexts while DEKs were weak, rotating DEKs today cannot guarantee the adversary has not decrypted old ciphertexts. If private signing keys were reproducible, signatures produced in that timeframe may require provenance and trust analysis. If an RNG bug caused **duplicate GCM nonces**, rotating keys for new ciphertexts **does not heal older wrongly encrypted ciphertexts**.

Incident response plans must address **past impact**, not just prevent recurrence.

## 14. Practical Risks and Mitigations

| Design / implementation flaw | Possible consequence | Mitigation |
| --- | --- | --- |
| Using `java.util.Random` for private keys or bearer tokens | Predictable tokens/keys | `SecureRandom`, JCA `KeyGenerator`/`KeyPairGenerator`, KMS/HSM |
| Seeding PRNG from timestamps or PIDs | Narrow seed space | Use evaluated entropy sources; avoid weak custom seeds |
| Hashing weak seed to 32 bytes and calling it 256-bit entropy | Overestimating security strength | Analyze input entropy, not just output length |
| Fixed seed so multiple nodes "share the same secret" | Nodes share/leak identical keys and tokens | Distribute keys via controlled KMS/secret manager |
| Custom PRNG inside VM snapshots | State duplication, repeated outputs | Rely on OS CSPRNG and evaluated snapshot/fork rules |
| Manually picking ECC private scalars or RSA primes | Keys fail algorithmic security guarantees | Standard provider/hardware key generation |
| Generating ECDSA `k` with weak RNG | Risk of private signing key exposure | Standard signing libraries, standard deterministic nonces where fit |
| Reusing GCM nonces under the same DEK | Plaintext leakage and weakened tags | Unique nonce allocation, monitor per-key limits |
| Predictable CBC IVs | Breaks CBC confidentiality guarantees | Unpredictable IVs from CSPRNG plus authentication |
| Treating salt secrecy as critical while neglecting key quality | Misplaced security priorities | Distinct salts; secret, high-entropy key material |
| Falling back from CSPRNG to `Random` on RNG error | Floods system with weak secrets | Fail closed, alert, and fix environment |
| Using fixed-seed unit-test randoms in production | Repeated/leaked secrets across builds | Isolate test RNG from production; review configs |
| Believing KMS cures DEKs imported from weak RNG | Adversaries can still recreate DEKs | Generate fresh keys from secure sources and assess re-encryption |
| Inspecting histograms then declaring RNG "secure" | Misses state/seed deduction | Evaluate algorithms, entropy sources, operational controls |
| Logging seeds, private keys, tokens, or DRBG state for debug | Loss of source/output secrecy | Never log secrets; filter logs and limit dumps |

## 15. Production Checklist for Selecting RNGs and Managing Keys

1. **Purpose:** Is the generated value a **secret key/private scalar/token**, **CBC IV**, **GCM nonce**, **salt**, or **public ID**? Have per-type requirements been defined?
2. **APIs:** Are trusted CSPRNGs/DRBGs and standard keygen APIs used? Are `Random`, `ThreadLocalRandom`, `SplittableRandom`, and fixed seeds excluded from secret paths?
3. **Entropy source:** Are platform/JVM/provider versions updated, securely initialized, and are entropy source claims documented and evaluated by the vendor?
4. **Seed/reseed:** No manual timestamp/PID seeding; no expecting a single hash or KDF to create entropy; provider reseeding mechanics understood?
5. **Environment:** Do VMs/containers/serverless, snapshots, forks, clones, early-boot devices, or air-gapped environments introduce state-duplication or low-entropy risks?
6. **AES/DEK/KEK keys:** Generated with proper length and entropy, protected via KMS/HSM/keystore; tracked with key ID/version and rotation/backup procedures?
7. **RSA/ECC keys:** Created via `KeyPairGenerator`/HSM/KMS per standard algorithms; private keys non-exportable where needed and public keys distributed securely?
8. **Digital signatures:** Are ECDSA nonces handled cleanly by the provider, and private signing keys plus `Sign` rights protected without custom nonce code?
9. **Key agreement:** Are ephemeral private keys generated independently and destroyed after use; are forward-secrecy expectations grounded?
10. **Nonces and IVs:** Do GCM/CTR prevent repetition under the same key and counter overflow; does CBC use unpredictable IVs? Are retries and multi-node deployments covered?
11. **Tokens:** Do reset tokens/bearer secrets have sufficient entropy, TTL, rate limits, and one-time use per purpose, kept out of URL logs, analytics, and crash dumps?
12. **Passwords/KDFs:** Do password hashes use password KDFs with salts; never HKDF or plain SHA-256 to "strengthen" passwords; never password verifiers as DEKs?
13. **KMS/HSM and permissions:** Are key owners/custodians, least-privilege IAM, approvals for creation/import/export/rotation, and auditing enforced? Is the origin of **imported key material** evaluated?
14. **Monitoring:** Are there alerts for RNG failures, vendor entropy/DRBG health warnings, anomalous key creation, and RNG configuration changes?
15. **Response:** If a weak RNG is discovered, is there an inventory to pinpoint keys/tokens/nonces created during the defect window, replace them, and assess historical ciphertexts/signatures?
16. **Testing:** Can tests use fixed seeds for reproducibility while production guardrails forbid reusing those seeds? Do code reviews block weak fallbacks?

### Takeaways

**Predictable randomness** invalidates cryptographic guarantees at the very beginning: **AES/RSA/ECC keys become guessable, ECDHE loses session secrecy, weak ECDSA nonces can leak private signing keys, and reset tokens become predictable**. To generate secrets, use **trusted CSPRNGs/DRBGs and entropy sources** via standard APIs such as Java `SecureRandom`, `KeyGenerator`, `KeyPairGenerator`, or KMS/HSM; avoid `Random`, timestamp seeds, and low-entropy inputs. At the same time, distinguish **secrecy from non-repetition**: keys/tokens need unpredictability, GCM nonces need non-repetition, CBC IVs need unpredictability, while salts normally need no secrecy. Proper key management must pair randomness quality with **KMS/HSM, AEAD/envelope encryption, digital signatures, usage permissions, rotation, revocation, destruction, and auditing**; storing a weak key inside secure hardware afterward cannot cure a flawed key creation step.
