# Independent Keys — Generating Independent Cryptographic Keys

## 1. What Are Independent Keys?

**Independent keys** are keys **generated or derived under a design ensuring they have no dangerous dependency on one another**, so that knowing, using, or compromising one key **does not automatically allow deducing the others** under the security assumptions of the mechanism in use.

In the **Key generation** chapter, this term must be understood accurately under **two distinct models**:

1. **Generating separate keys with a trusted CSPRNG/DRBG**: e.g., creating an AES-256 DEK and an HMAC key via separate key-generation calls. With a secure cryptographic random generator, outputs must be computationally indistinguishable from appropriate random values for a computationally bounded adversary under the generator's assumptions.
2. **Deriving separated subkeys via a standard KDF from a master secret**: e.g., using HKDF with distinct `info` values to produce an encryption key and an authentication key. These subkeys can be considered **cryptographically separated under the assumption of a secure KDF**, yet **not information-theoretically independent** because both depend on the master secret.

A **different key ID**, a different alias, or two distinct `SecretKey` objects in Java **is not proof of key-material independence**. If two key records point to the same raw key, if a private key is copied, or if keys are computed from a predictable seed, splitting names adds zero security.

For example, a Billing service needs:

- **DEK** encrypting invoices with AES-GCM.
- **KEK** wrapping DEKs via envelope encryption.
- **HMAC key** authenticating webhooks.
- **Private signing key** signing electronic invoices.
- **Private ECDH key** for protocol-based key agreement with a peer.

These five tasks have **different purposes, algorithms, trust boundaries, lifetimes, and exposure profiles**. Generating independent keys or deriving keys with proper **domain separation** prevents a localized fault from escalating into a system-wide breach.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, Independent keys link directly to **generating, provisioning, storing, using, rotating, revoking, and destroying** keys, alongside symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

> **Core message:** "Two different keys" is too weak a requirement. You must prove **secure generation source/derivation path**, **purpose separation**, **no accidental material reuse**, **suitably independent access permissions**, and **clearly understood compromise scope**.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **key uniqueness**, **unpredictability**, **cryptographic independence**, and **domain separation**.
2. Choose between **separate key generation via CSPRNG** and **subkey derivation via KDF** in appropriate scenarios.
3. Explain why HKDF subkeys separate purposes well yet remain dependent on the master secret.
4. Identify risks of **reused seeds, VM/container snapshots, hard-coded keys, and cross-protocol key reuse**.
5. Generate separate AES/HMAC/EC keys in Java JCA and demonstrate HKDF-SHA-256 safely at an educational level.
6. Design KMS/HSM, IAM, key inventory, rotation, audit, and incident-response controls when one key is compromised.

## 2. Why Should One Key Not Do Everything?

Suppose a development team uses one 32-byte string `shared-secret` for **AES-GCM encryption**, **HMAC-SHA-256**, and **token protection**. Even if each algorithm is individually secure under certain conditions, **reusing the same secret across multiple protocols** creates problems:

- **Expanded blast radius:** one service leaking the secret exposes all data and messages relying on it.
- **Cross-protocol interaction risks:** an API letting an attacker interact with the same key across multiple functions can break individual security proofs.
- **Harder key-usage enforcement:** `Encrypt`/`GenerateMac` policies get conflated; least privilege becomes messy.
- **Harder rotation:** rotating a key due to a webhook incident can break data decryption.
- **Harder auditing:** logs fail to show which purpose each secret usage served.
- **Harder scoped revocation:** unable to replace one function without disrupting the others.

A sound design typically creates **separate key material for purposes with different risks, protocols, or cryptoperiods**. This does not claim every system must generate a new key per *function call*; granularity decisions still depend on algorithms, data scope, and threat model.

### Example of Blast-Radius Change

| Design | When Webhook HMAC Key Leaks | Containment Capability |
| --- | --- | --- |
| One secret for HMAC and data AES | Must assess both webhook forgery **and** encrypted data | Poor |
| Separate webhook secret, separate DEK/KEK | Investigate webhook first; DEK is not automatically exposed by knowing HMAC secret | Better, if keys are genuinely separated |
| Separate HMAC key per partner | Focus can stay scoped to one partner and related events | Better at partner scope |
| Subkeys sharing a compromised master | Must assess **all** subkeys and dependent data | Master remains a shared point of failure |

**Key separation** must pair with **permission and boundary separation**. If every secret sits together in one widely readable config file, a single file leak compromises all of them even if generated independently.

## 3. Four Concepts to Distinguish

| Concept | Question | Example | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **Uniqueness** | Do two keys have different values? | DEK-v1 and DEK-v2 do not share bytes | Different values are not automatically unpredictable |
| **Unpredictability** | Can an adversary predict the key from known info? | Key from CSPRNG with adequate entropy | Does not prove proper purpose usage |
| **Independence** | Does knowing key A help deduce key B under model assumptions? | Two separately, securely generated keys | Does not mean two keys sit in operationally independent HSMs |
| **Domain separation** | Do distinct purposes/contexts receive distinct cryptographic outputs? | HKDF `info="aes-gcm"` and `info="hmac"` | Does not keep a master key safe if the master leaks |

### 3.1. Ideal Independence vs. Computational Independence

For two ideal keys **K₁, K₂** drawn **independently and uniformly** from an n-bit key space:

~~~text
P(K2 = x | K1 = y) = P(K2 = x) = 2^(-n)

Knowing K1 does not increase the probability of guessing K2.
~~~

Two ideal keys **still have a collision probability**: when drawing two independent uniform n-bit values, the probability they are equal is **2⁻ⁿ**. Independence does not mean a guarantee of "never colliding."

A practical **DRBG/CSPRNG** usually emits many outputs from one internal state. Those outputs **are not information-theoretically independent**, yet a properly designed and operated DRBG yields outputs **computationally indistinguishable from independent randomness to a feasible adversary**, within its stated security assumptions.

Hence, "generating two independent keys" in a real system means **meeting the required cryptographic independence**, not promising absolute mathematical independence across every bit of memory.

### 3.2. Different Keys Are Not Enough for Security

~~~text
keyA = SHA-256("service-a" || "fixed-seed")
keyB = SHA-256("service-b" || "fixed-seed")
~~~

The two results differ, yet if the seed is known or guessable, an adversary **computes both**. Hashing creates no new entropy; a 256-bit output does not mean 256 bits of entropy.

**Never use timestamps, PIDs, IP addresses, service names, or predictable UUIDs as root secrets to generate keys.**

## 4. Generating Separate Keys Directly with a CSPRNG

The most straightforward approach creates each key via **a dedicated cryptographic key-generation API call** from an accepted random source.

~~~mermaid
flowchart TD
    E[Evaluated entropy source] --> DRBG[Secure CSPRNG/DRBG]
    DRBG --> GenA[Generate AES-GCM DEK]
    DRBG --> GenB[Generate KEK per policy]
    DRBG --> GenC[Generate HMAC key]
    DRBG --> GenD[Generate EC signing key pair]
    DRBG --> GenE[Generate EC agreement key pair]
    GenA --> ScopeA[Purpose: data at rest]
    GenB --> ScopeB[Purpose: wrap/unwrap DEK]
    GenC --> ScopeC[Purpose: webhook authentication]
    GenD --> ScopeD[Purpose: digital signatures]
    GenE --> ScopeE[Purpose: key agreement]
~~~

**Sharing one trusted CSPRNG** does not mean generated keys are "the same key" or automatically insecure. What matters is that the DRBG holds a sufficiently strong secret state, is seeded/reseeded properly, avoids state duplication, and is invoked via proper APIs/providers.

### Steps for Generating Separate Keys

1. Define **purpose, key type, algorithm, size, cryptoperiod, and key usage** before generating.
2. Select an **organization-approved** JCA/JCE provider, HSM/KMS, or key generator.
3. Generate **each key material via a fresh generation request**, never copying from a prior key.
4. Assign clear key IDs/versions and link to inventory; never substitute key names for material checks.
5. Set **least-privilege usage**, restricting export and access paths.
6. Isolate keys with different purposes across **IAM, service boundaries, tenants, and environments** per risk.
7. Log creation event, algorithm, key origin, owner, and policy — **never log raw keys**.

### Generating an Asymmetric Pair Does Not Create Two Independent Secret Keys

In an asymmetric key pair:

~~~text
privateKey --deterministic public function--> publicKey
~~~

The public key **is computed from the private key**. These two halves **are not independent**; they form **one mathematically linked pair**. "Independent signing and agreement keys" means generating **two separate key pairs** (with matching key-usage policies), not making a public key independent from its own private key.

## 5. Are Subkeys Derived from One Master Secret Independent Keys?

Potentially, provided **the assurance level is stated clearly**.

Suppose a system holds a sufficiently strong **master secret M**. Instead of storing many separate raw secrets, it uses a **standard KDF** to produce:

~~~text
K_enc = KDF(M, context = "app/v1 | encryption | tenant-A")
K_mac = KDF(M, context = "app/v1 | webhook-mac | tenant-A")
K_exp = KDF(M, context = "app/v1 | exporter | tenant-A")
~~~

With a KDF possessing proper PRF/PRG properties, **outputs in distinct domains are computationally separated**. Knowing `K_enc` does not allow deducing `K_mac` while the KDF and master secret remain secure.

However, **`K_enc`, `K_mac`, and `K_exp` are all functions of `M`**, so they are not information-theoretically independent. If `M` is compromised, **every subkey can be recomputed** if derivation contexts are known.

| Question | Direct Independent Key Generation | Master-Derived via KDF |
| --- | --- | --- |
| Shared master secret? | Not required | **Yes** |
| Does one key leak reveal others? | No under secure generation model | No under secure KDF/PRF assumptions |
| What if full DRBG state or master leaks? | May affect related keys depending on timing/state compromise | **Master leak affects all derived subkeys** |
| Can keys be reconstructed from metadata? | No unless backed up/stored | Yes if master and context remain |
| Centralized governance risk | Spread across multiple key assets/locations | Master becomes a **high-value single target** |
| Best suited for | Strict isolation across purposes/services, separate HSM keys | Protocol key schedules, ephemeral subkeys, domain separation |
| Key prerequisites | Secure CSPRNG/DRBG, fresh key material | Strong master, standard KDF, explicit labels/context |

**Never treat HKDF as a way to turn a weak password into a strong master key.** Password-based material must pass through a password-hardening KDF like Argon2id/scrypt/PBKDF2 per policy before entering appropriate key-derivation/wrapping designs.

## 6. Domain Separation — Preventing Purposes from Colliding

**Domain separation** means each **purpose or usage context** has an unambiguous identifier in derivation inputs or cryptographic operations.

For example, when using HKDF:

~~~text
infoA = encode("billing", "v1", "prod", "tenant-A", "AES-256-GCM", "record")
infoB = encode("billing", "v1", "prod", "tenant-A", "HMAC-SHA-256", "webhook")

K_record  = HKDF-Expand(PRK, infoA, 32)
K_webhook = HKDF-Expand(PRK, infoB, 32)
~~~

Two distinct `info` values ensure both tasks receive **distinct subkeys by design**, provided the KDF/PRK are used properly.

### What Should Go Into Context?

- **Application/protocol ID and version**, e.g., `billing-key-schedule/v2`.
- **Purpose:** `encrypt-record`, `webhook-mac`, `transport-client-write`...
- **Algorithm/suite and required length**, e.g., AES-256-GCM, HMAC-SHA-256.
- **Environment, tenant, key version** where isolation boundaries require them.
- **Peer identities/roles, transcript hash, session ID** when key-agreement protocols specify them.
- **Traffic direction** such as client → server and server → client to prevent reusing the same traffic key bidirectionally.

### Encoding Must Be Unambiguous

Naive string concatenation can collide across different field tuples:

~~~text
["ab", "c"]  ->  "abc"
["a", "bc"]  ->  "abc"
~~~

In production, use **canonical encoding**, length-prefixing, or a deterministic structured format; avoid arbitrary unframed concatenation. Fixed protocol labels must also be **tested for domain collisions**.

### Salt Does Not Replace Purpose

Salt in HKDF helps **Extract** operate under the right model; `info` separates contexts in **Expand**. Salt is non-secret and must not be misused to replace all context fields.

**Using a different salt per derivation** changes the key, yet does not ensure the system properly separates **purpose, role, and algorithm**. Follow the protocol's key schedule.

## 7. HKDF-SHA-256: Structured Key Separation Model

**HKDF** (*HMAC-based Key Derivation Function*, RFC 5869) has two stages:

~~~text
PRK = HKDF-Extract(salt, IKM)

OKM_1 = HKDF-Expand(PRK, info="billing/v1/record-encryption", L=32)
OKM_2 = HKDF-Expand(PRK, info="billing/v1/webhook-authentication", L=32)
~~~

- **IKM (Input Keying Material):** secret material with adequate entropy, such as a random master secret or agreement output from an analyzed protocol.
- **PRK (Pseudorandom Key):** intermediate output from Extract.
- **OKM (Output Keying Material):** derived key bytes for a specific purpose.
- **Salt:** auxiliary Extract input, usually non-secret; selection, storage, and transmission follow system specs.
- **Info:** context string separating purposes; both sides must agree and encode unambiguously.
- **L:** output length, bounded by HKDF's hash function.

### Guarantees You Must Not Misinterpret

1. **Two outputs with different labels** must not be viewed as completely mathematically independent of the master; both **depend on M**.
2. **Leaking one subkey** does not automatically leak other subkeys **provided** the master/KDF and domain separation remain intact.
3. **Leaking the master** breaks isolation for every derivable subkey that can be recomputed.
4. **Reusing the same PRK + info + L** deterministically yields **the same output**; never confuse this with generating a brand-new key.
5. **Weak IKM** does not become unpredictable through hashing/HKDF.
6. **HKDF does not enforce IAM**; whether an app can request subkey derivation for another domain must be governed separately.

### Simple Key Schedule Example

~~~mermaid
flowchart TD
    M[High-entropy master secret] --> X[HKDF-Extract with salt]
    S[Salt/setting per protocol] --> X
    X --> PRK[PRK: store only in required secure scope]
    PRK --> A[Expand info: record AES-GCM]
    PRK --> B[Expand info: webhook HMAC]
    PRK --> C[Expand info: exporter]
    A --> KA[K_record]
    B --> KB[K_webhook]
    C --> KC[K_export]
    Z[Master compromise] -.-> M
    Z --> R[Must assess all subkeys and dependent data]
~~~

**This is an educational model.** Never invent custom key schedules for TLS, Noise, or production protocols when analyzed standard schedules exist; follow the exact protocol spec.

## 8. Independent Keys Require More Than Different Algorithms

Common mistakes:

### 8.1. AES and HMAC Keys Sharing the Same Bytes

`AES-256-GCM` and `HMAC-SHA-256` are different algorithms, yet passing **the exact same 32-byte array** to both `SecretKeySpec(raw, "AES")` and `SecretKeySpec(raw, "HmacSHA256")` is still **key reuse**.

You need **two independent raw keys** or two subkeys **derived under separate domains** via a standard KDF and appropriate policy.

### 8.2. Two Aliases Pointing to One Key Material

~~~text
alias: billing-record-dek  ──┐
                             ├──> KMS key resource / material X
alias: billing-recovery-kek ─┘
~~~

Despite two aliases, the key material **is not independent**. In some systems, an alias is merely a **routing pointer to a resource**. Reconcile **provider key ID, material version, and purpose**.

### 8.3. One EC Key Pair Used for Both ECDSA and ECDH

An EC private key shares the same mathematical type, yet **ECDSA signing** and **ECDH key agreement** carry different threat models, key usages, and protocols. In new designs, **separating the signing key pair and agreement key pair** is strongly preferred; never reuse one pair merely because APIs accept the same `ECPrivateKey`.

### 8.4. Ed25519 Signatures and X25519 Agreement

**Ed25519** is for digital signatures; **X25519** is for key agreement. Never share the same secret casually, never manually convert keys between the two algorithms, and never assume shared curve lineage grants shared purpose or APIs.

## 9. Entropy Sources, DRBGs, and Correlated Key Generation Failures

Even when calling `generateKey()` multiple times, a **weak generation source or repeated generator state** can still cause keys to be correlated or identical.

### Risks

| Risk | Why It Breaks Independence / Security | Controls |
| --- | --- | --- |
| Fixed seed in source code | Restarts emit the exact same key sequence | Never hardcode seeds; use provider CSPRNG |
| Seeding with timestamp/PID | Adversary narrows search space | Standard entropy source/DRBG |
| VM/container snapshot after DRBG init | Clones reuse state and emit identical outputs | Runtime/provider reseed/clone handling; assess environment |
| Device lacks enough entropy at boot | Early keys may be weak or predictable | Check entropy readiness, DRBG health |
| Using `java.util.Random` for AES keys | Not a cryptographic generator | `SecureRandom`/KMS/HSM per algorithm |
| Reducing private keys with `% n` without analysis | Can introduce bias or invalid values | `KeyPairGenerator`/standard EC libraries |
| Importing the same raw key across multiple tenants | All tenants share one secret | Generate keys per scope, verify provenance |
| Logging seeds or storing uncontrolled backups | Allows recovering past/future keys per DRBG | Never log seeds; protect state/backups |

### 9.1. Never Seed Manually with `setSeed(System.currentTimeMillis())`

In Java, `SecureRandom` has provider-managed seeding. Supplying a **low-entropy** seed does not "make the generator more random." Whether `setSeed` mixes with or replaces state and what guarantees apply are **provider/algorithm specific**; never base entropy design on personal guesses.

In production, use an **evaluated provider**, an environment with proper entropy, and verify configuration at startup. For KMS/HSM, confirm key-generation mechanisms and material origins via **provider documentation and evidence**.

### 9.2. Reseeding, Forking, and Snapshots

A secure CSPRNG typically provides DRBG-model guarantees, yet **snapshots/forks/clones** can duplicate cryptographic state at the runtime layer. Never assume merely calling `SecureRandom` ensures every cloned container generates distinct keys.

Controls include generating keys **directly inside KMS/HSM**, evaluating reseeding after restore/snapshot, using runtimes/providers supporting safe clone/fork handling, and testing the environment. Never inject timestamps as "randomness" to paper over state-duplication bugs.

## 10. Java 11+: Generating Separate AES, HMAC, and EC Key Pairs

The snippet illustrates using **JCA/JCE** to generate an **AES-256 DEK**, **AES-256 KEK**, **HMAC-SHA-256 key**, **ECDSA signing key pair**, and **ECDH agreement key pair** via **separate** calls.

These keys are **in-JVM educational demonstrations**, never to be copied verbatim into production. Where HSM/KMS protection is needed, use approved APIs/providers with proper permissions and lifecycles.

~~~java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class IndependentKeyGenerationDemo {
    private static final SecureRandom RNG = new SecureRandom();

    static SecretKey newAes256Key()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static SecretKey newHmacSha256Key()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static KeyPair newP256KeyPair()
            throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
        generator.initialize(new ECGenParameterSpec("secp256r1"), RNG);
        return generator.generateKeyPair();
    }

    public static void main(String[] args) throws Exception {
        // Two separate generations: DEK and KEK NEVER share object/key bytes.
        SecretKey dekForRecords = newAes256Key();
        SecretKey kekForWrapping = newAes256Key();

        // HMAC key has a different purpose/algorithm from AES.
        SecretKey webhookHmacKey = newHmacSha256Key();

        // Generate two separate EC pairs, even though both use curve P-256.
        KeyPair invoiceSigningPair = newP256KeyPair();
        KeyPair peerAgreementPair = newP256KeyPair();

        // Print metadata only; NEVER print getEncoded() or private keys.
        System.out.println("DEK algorithm: " + dekForRecords.getAlgorithm());
        System.out.println("KEK algorithm: " + kekForWrapping.getAlgorithm());
        System.out.println("HMAC algorithm: " + webhookHmacKey.getAlgorithm());
        System.out.println("Signing key type: "
                + invoiceSigningPair.getPrivate().getAlgorithm());
        System.out.println("Agreement key type: "
                + peerAgreementPair.getPrivate().getAlgorithm());

        // Production also needs:
        // - KMS/HSM or keystore/secret protection per threat model.
        // - Purpose, key usage, IAM, owner, cryptoperiod, and auditing.
        // - Authenticated public key distribution for signing/ECDH.
        // - Never store plaintext key bytes in configuration or logs.
    }
}
~~~

### Typical Illustrative Output

~~~text
DEK algorithm: AES
KEK algorithm: AES
HMAC algorithm: HmacSHA256
Signing key type: EC
Agreement key type: EC
~~~

**The output above prints algorithm names, not a proof of independence measured by a few log lines.** Security comes from **key-generation mechanisms, provider configuration, use-case separation, and material controls**.

### Points to Understand

1. **`KeyGenerator("AES")`:** creates symmetric material via standard API. Calling it twice generates two fresh keys by design; never copy `dekForRecords` as `kekForWrapping`.
2. **`KeyGenerator("HmacSHA256")`:** generates a secret dedicated to HMAC; never use an AES key as a MAC key.
3. **`KeyPairGenerator("EC")`:** each call creates a **private/public key pair**. Signing and agreement pairs are separate assets needing distinct key usage and trust.
4. **`SecureRandom`:** JCA's cryptographic random source; exact guarantees depend on provider and environment. Never substitute `java.util.Random`.
5. **Never call `getEncoded()` to print keys:** raw bytes may copy into memory/logs; inside an HSM, keys may be non-exportable.
6. **Generating an ECDH pair alone does not secure network sessions:** you still need **peer authentication, public key validation, KDF, transcript binding, and AEAD** per standard protocols.

### Issue with `KEK` in the Demo

Two AES keys were generated separately, yet an in-JVM **AES key object** alone does not create a **key wrapping** system. DEK wrapping mechanisms must follow specs or KMS APIs. In real architectures, consider keeping **KEKs managed inside KMS/HSM**, avoiding raw KEKs in the app without strong justification and controls.

## 11. Java 11+: HKDF-SHA-256 to Derive Domain-Separated Subkeys

The code below demonstrates **two 32-byte subkeys** from the same 32-byte master secret using distinct `info` labels. This is an **educational example of HKDF-Extract and a single HKDF-Expand block**, not a production network key schedule.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HkdfDomainSeparationDemo {
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] hmacSha256(byte[] key, byte[] input)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(input);
    }

    static byte[] hkdfExpandOneBlock(byte[] prk, String info)
            throws GeneralSecurityException {
        // EXACTLY ONE output block for SHA-256: T(1)=HMAC(PRK, info || 0x01).
        // In production, use a standard vetted HKDF implementation.
        byte[] context = info.getBytes(StandardCharsets.UTF_8);
        byte[] expandedInput = Arrays.copyOf(context, context.length + 1);
        expandedInput[context.length] = (byte) 1;
        try {
            return hmacSha256(prk, expandedInput); // 32 bytes
        } finally {
            Arrays.fill(expandedInput, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] masterSecret = new byte[32];
        byte[] salt = new byte[32];
        RNG.nextBytes(masterSecret); // High-entropy IKM for example
        RNG.nextBytes(salt);         // Salt does not need secrecy

        byte[] prk = null;
        byte[] recordKey = null;
        byte[] webhookKey = null;
        try {
            // HKDF-Extract(salt, IKM).
            prk = hmacSha256(salt, masterSecret);

            // Fixed labels differing by PURPOSE.
            // For dynamic tenant/session context, use canonical
            // length-prefixed encoding per system specification.
            recordKey = hkdfExpandOneBlock(
                    prk, "billing/v1/prod/tenant-a/aes-gcm-record");
            webhookKey = hkdfExpandOneBlock(
                    prk, "billing/v1/prod/tenant-a/hmac-webhook");

            System.out.println("Derived keys equal: "
                    + MessageDigest.isEqual(recordKey, webhookKey));

            // Never print raw key bytes, PRK, or masterSecret.
            // Production requires scope validation, versioning, and master protection.
        } finally {
            Arrays.fill(masterSecret, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            if (prk != null) Arrays.fill(prk, (byte) 0);
            if (recordKey != null) Arrays.fill(recordKey, (byte) 0);
            if (webhookKey != null) Arrays.fill(webhookKey, (byte) 0);
        }
    }
}
~~~

**Typical output**:

~~~text
Derived keys equal: false
~~~

The `false` output merely illustrates that two labels produced different outputs in this run; it **does not prove a theorem** of independence. Real assurance rests on **HKDF and IKM/PRK strength in the cryptographic model**. This code produces one 32-byte block; for longer outputs, use a standard HKDF library within spec limits.

### Security Limitations

- **Master and PRK copies may linger in provider/JVM memory.** `Arrays.fill` is *best effort*, offering no guarantee that every in-memory copy is erased.
- **Same master + salt + info yields identical subkeys.** Rotating requires rotating the master or updating context/salt per key schedule.
- If the master leaks, an adversary can recompute both subkeys. **Never share a single master when the threat model demands completely independent compromise domains.**
- The code **performs no encryption or MAC**. In production, AES keys need proper nonces/AAD/tags; HMAC needs serialization, anti-replay, and distribution policies.
- If the master is a password, creation must use an appropriate **password hashing/password-based KDF**; `RNG.nextBytes` here does not model password-derived masters.
- **`info` must bind identity, protocol, and scope**; prevent one tenant from arbitrarily requesting HKDF for another tenant from a shared master.
- Never replace standard TLS 1.3 key schedules with a demo HKDF helper.

## 12. Isolating Independence Across Three Layers: Material, Permissions, and Operations

Independence has **at least three dimensions** to examine.

~~~mermaid
flowchart TD
    I[Independent keys design] --> M[Cryptographic separation]
    I --> P[Authorization separation]
    I --> O[Operational separation]
    M --> MS[Separate material or domain-separated subkeys]
    P --> PS[Distinct principal, tenant, purpose, and key usage]
    O --> OS[Per-key rotation, backup, incident, and audit]
    MS --> B[Contain blast radius]
    PS --> B
    OS --> B
~~~

### 12.1. Cryptographic Separation

Ensure raw keys are never shared across purposes; when using a KDF, enforce proper domain separation and master protection.

### 12.2. Authorization Separation

A service permitted to `GenerateMac` should not implicitly hold permission to `Decrypt` DEKs or `Sign` with a different private key. IAM/roles/grants must map to **key ID/version + operation + principal + scope**.

### 12.3. Operational Separation

Keys should have **owners, custodians, cryptoperiods, key policies, inventories, backups, rotations, and incident runbooks** scaled to risk. If everything sits behind one master, one superadmin, or one plaintext backup, that is a **shared single point of risk** that must be documented.

### Do Not Promise "Losing One Key Leaves Others Unharmed" Across Shared Boundaries

An attacker compromising a KMS root account can impact many resources, even if key material was generated separately. Cryptographic independence **does not automatically translate into administrative independence or immunity to shared-infrastructure compromise**.

## 13. Independent DEKs and KEKs in Envelope Encryption

**Envelope encryption** typically uses two layers:

1. **DEK (Data Encryption Key)** directly encrypts plaintext via AEAD such as AES-GCM.
2. **KEK (Key Encryption Key)** inside KMS/HSM protects DEKs via wrap/unwrap or appropriate key-encryption APIs.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM
    participant DB as Data store
    App->>KMS: Request new DEK / key material per policy
    KMS-->>App: Short-lived plaintext DEK + wrapped DEK (if API supports)
    App->>App: AES-GCM Encrypt data with DEK, fresh nonce
    App->>DB: Ciphertext, tag, nonce, wrapped DEK, KEK ID
    Note over App: Never log raw DEK, limit cache
    DB-->>App: Ciphertext + wrapped DEK + metadata
    App->>KMS: Unwrap/Decrypt DEK using authorized KEK
    KMS-->>App: Plaintext DEK (if API allows)
    App->>App: AES-GCM Decrypt and verify tag/AAD
~~~

### Are DEK and KEK Truly Independent?

- In a typical design, **DEKs are generated randomly and separately**; the **KEK is distinct key material** with separate purpose and permissions.
- KMS may generate DEKs and return **both plaintext DEK and wrapped form** per API; exact payloads and capabilities depend on the provider.
- If both DEK and KEK are derived from the same master without policy/risk evaluation, isolation upon master leak is weaker than protecting master/KEK separately.
- **DEKs and KEKs have distinct lifecycles**: rotating a KEK may only **rewrap** DEKs, whereas rotating a DEK may require **re-encrypting** data.

### Why Not Encrypt Every Record Directly with the KEK?

Conflating KEK and DEK raises invocation counts on broad-scope material, complicates permissions, and hinders recovery/rotation. Wrapping keys should be governed separately from data-encryption keys.

### When a DEK Is Compromised

**Rewrapping that DEK under a new KEK does not restore confidentiality.** An attacker holding a copy of the DEK can still decrypt related ciphertexts. Evaluate **replacing the DEK and re-encrypting data**, while assessing copied or already-decrypted data.

### When a KEK Is Compromised

Evaluate the set of **wrapped DEKs** and whether an adversary accessed them. DEKs wrapped under that KEK may be impacted depending on mechanism and captured data. Replacing the KEK is only part of incident response; never assume prior ciphertexts automatically become secure again.

## 14. Independent Signing Keys and Agreement Keys

### 14.1. Digital Signing Keys

Each **private signing key** needs an explicit purpose and scope: invoice signing, software artifact release, access token signing, or PKI certificate signing. **Never mix these workflows merely because both use ECDSA or RSA-PSS.**

Matching public keys can be published in certificates/JWKS. When a signing private key rotates, **old public verification keys** may need retention to verify historical signatures per retention policy. An old signing key leaving active duty **does not make historical signatures vanish**.

### 14.2. ECDH/X25519 Keys

Agreement keys create a **shared secret**, after which a **KDF** derives traffic keys. Never use an agreement private key as a signing key. Raw ECDH **does not prevent MITM**; peer public keys and transcripts must be authenticated per standard AKE protocols.

### 14.3. Ephemeral Keys and Forward Secrecy

In ECDHE, each handshake can generate a temporary agreement private key, supporting **forward secrecy** when the protocol authenticates properly and ephemeral secrets are discarded by design. Ephemeral private keys should not enter long-term key inventories; govern **protocol/provider policies** and related long-term keys instead.

**A long-term signing key and an ephemeral ECDH key are not two versions of the same purpose.** They differ in key usage, cryptoperiod, and compromise impact.

### 14.4. HMAC and Signing Keys Differ

With HMAC, both creator and verifier know the **same symmetric secret**. With digital signatures, the private signing key stays solely with the signer while verifiers use the **public key**. Consequently, **key distribution boundaries, revocation conditions, and secret copy counts** differ dramatically.

## 15. Multi-Tenant, Multi-Service, and Multi-Environment

In SaaS, sharing **one secret** across all tenants creates a single point of failure, even if each tenant has a virtual key ID.

### 15.1. Segmentation Approaches

| Model | Best When | Points to Evaluate |
| --- | --- | --- |
| **Separate DEK per object/record** | Fine granularity needed, envelope encryption | Key volume, metadata, unwrap cost |
| **Separate DEK per tenant or data shard** | Tenant scope containment needed | Per-tenant key/nonce volume and blast radius |
| **Separate KEK per tenant** | Stronger isolation mandated | IAM, quotas, rotation, backups, operations |
| **Shared KEK, per-tenant DEKs** | Shared KEK risk acceptable, simpler governance | KEK compromise affects multiple DEKs |
| **Per-tenant HKDF subkeys from shared master** | Protocol/hierarchy accepts master as trust root | Master compromise hits all tenants; requires canonical context |
| **Separate dev/staging/prod keys** | Prevents lower-env leak from exposing production | Never copy raw keys across environments |
| **Separate signing and agreement keys** | Different key usage and threat models | Certificates, KMS permissions, lifecycles |

**No single option fits every system.** Decide based on data classification, tenant isolation obligations, performance, provider quotas, and operational overhead.

### 15.2. Per-Tenant Context Does Not Replace IAM

If one master derives keys via HKDF `info=tenantId`, an attacker permitted to **call a derive API with arbitrary `tenantId`** can mint keys for other tenants. Enforce **principal ↔ tenant** checks at the API and boundary; never treat a client-supplied `tenantId` parameter as proof of authorization.

### 15.3. Be Careful with Environment Clones

Never clone a production database along with plaintext DEKs/KEKs or private signing keys into staging for testing. Use **replacement keys and synthetic/sanitized data** rather than reusing production secrets inside less controlled environments.

## 16. How Do KMS/HSM Support Generating and Managing Independent Keys?

**KMS/HSM** systems generally provide generation, custody, and policy-enforced key operations. Yet capabilities for **key generation, DEK generation, subkey derivation, EC/RSA pair creation, import, export, and backup** vary by product.

### Questions to Ask Vendors

1. **Generation provenance:** Inside which cryptographic boundary is the key created? What is the RNG/DRBG source?
2. **Key types/algorithms:** Are AES, HMAC, RSA, EC P-256, X25519, key agreement, and wrapping supported as needed?
3. **Non-exportable:** Which types truly block raw-material export? Are there backup/replication exceptions?
4. **Key derivation:** Does it expose `DeriveKey`/HKDF APIs, or only `GenerateDataKey`/Encrypt/Decrypt/Sign?
5. **Key ID vs. material version:** Can one logical key resource hold multiple backing material versions? How do aliases change?
6. **IAM:** Can access be scoped by key/operation/principal/tenant/context, or are external business gates needed?
7. **Auditing:** Are generation, grants, `Decrypt/Sign/Derive`, and policy edits logged with key ID/version?
8. **Lifecycle:** How do disable, rotate, pending deletion, restore, and replicas work?
9. **Blast radius:** Can a single principal or administrator alter key policies and access multiple keys?
10. **DR:** If a region, HSM partition, or key store is lost, are keys and data recoverable per policy?

### Do Not Mistake Resource IDs for Independence

Two key resources may still share risk from **one root IAM principal**, provider account, or backup. "Independent keys" at the material layer does not equal **independent trust domains**. High isolation may demand separating accounts/tenants/partitions and roles per threat model.

### HSMs and Key Derivation

Some HSMs derive subkeys from a **non-exportable parent key**, returning a non-exportable child key handle. Some KMSs do not support arbitrary derivation. **Never assume every cloud KMS runs HKDF inside an HSM**; verify APIs, algorithms, and vendor policies.

## 17. Managing Key Inventory, Purpose, and Lifecycle

Independent keys only work operationally when the organization knows **what each key serves**, where it came from, its current state, and any parent-child relationships.

### Example Metadata for Both Models

~~~yaml
# Sample data, not a standard KMS schema.
keys:
  - keyId: "billing-dek-v2"
    generationModel: "INDEPENDENT_RANDOM"
    purpose: "DATA_AT_REST_ENCRYPTION"
    algorithm: "AES-256-GCM"
    environment: "production"
    tenantScope: "billing"
    materialLocation: "protected-key-handle-or-wrapped-DEK"
    parentKeyId: null
    lifecycleState: "ACTIVE"
    owner: "billing-data-owner"
    custodian: "platform-key-team"
    approvedOperations: ["Encrypt", "Decrypt"]

  - keyId: "billing-webhook-subkey-v2"
    generationModel: "KDF_DERIVED"
    purpose: "WEBHOOK_AUTHENTICATION"
    algorithm: "HMAC-SHA-256"
    environment: "production"
    tenantScope: "billing"
    materialLocation: "protected-key-handle"
    parentKeyId: "billing-master-v2"
    kdf: "HKDF-SHA-256"
    derivationContextReference: "billing-v2-webhook-domain"
    lifecycleState: "ACTIVE"
    owner: "billing-integration-owner"
    custodian: "platform-key-team"
    approvedOperations: ["GenerateMac", "VerifyMac"]
~~~

**Never store masters, raw DEKs/HMAC keys, seeds, private scalars, or PRKs** in key inventory. Recording `parentKeyId` is for **dependency and blast-radius management**, not turning inventory into a secret store.

### Key States and Cryptoperiods

| State | For Independent Keys | For Derived Subkeys |
| --- | --- | --- |
| **Pre-activation** | Generated, not yet permitted for new-use | Master/context and permissions defined, not yet permitted |
| **Active** | Used strictly per purpose and operation | Subkey derived/used per approved key schedule |
| **Suspended** | Blocks key ID/version and usage paths | May need to block re-derivation or cached subkey usage |
| **Deactivated** | Stops new protection, retains legacy reads per policy | Retains legacy read capability if master/context needed |
| **Compromised** | Assess data dependent on that key | If **master** leaks, must assess all descendants |
| **Destroyed** | Destroy material and copies per policy | Destroying master can make **all descendants un-rederivable** |

### Does Rotating a Child Key Always Require Replacing the Master?

Not always. A protocol can derive a fresh subkey from an uncompromised master using a new context/epoch. However, if the **master is suspected compromised**, changing only labels or epochs under the old master **never restores confidentiality**. Evaluate replacing the master and all related subkeys.

## 18. Rotation and Compromise: How Much Does Independence Contain Blast Radius?

### 18.1. Compromise of a Separately Generated Random DEK

When DEK `record-v7` leaks, stop using it for new data, inventory ciphertexts encrypted under that DEK, and assess **re-encryption**. Other securely generated DEKs in separate boundaries **are not automatically deducible** from DEK v7; still verify whether the leak vector exposed multiple keys.

### 18.2. Compromise of One HKDF Subkey

If only `K_webhook` leaks, under a sound HKDF design, an adversary **cannot automatically compute** `K_record` or the master. Yet if the root cause was reading the **master secret** or a service exposing an unrestricted derive API, impact is no longer confined to one subkey.

### 18.3. Compromise of a Derivation Tree's Master Key

If the master leaks, **every derivable subkey** in scope can be recomputed. Treat this as a **tree-wide incident**, covering past outputs and future keys intended from that master.

### 18.4. KEK Compromise When DEKs Were Generated Separately

If an adversary holds the KEK and corresponding **wrapped DEKs**, multiple DEKs can be exposed depending on wrapping mechanism. Assess ciphertexts and access paths. **Initial independence of DEKs from the KEK does not keep DEKs safe once their wrappers are opened.**

### 18.5. KMS Credential Compromise

If a credential holds `Decrypt` across thousands of keys, an attacker can **exploit the permission** without knowing raw key bytes or breaking key independence. That is an **authorization boundary** breach requiring revoking credentials/grants, auditing usage logs, and assessing KMS outputs obtained.

### Summary Risk Matrix

| Compromise | First Assessment | Must Not Conclude |
| --- | --- | --- |
| One independent DEK | Ciphertexts, data, and DEK copies | "All other DEKs are definitely safe" before checking leak vector |
| One HMAC subkey | Messages/MACs, partner, derivation API | "Subkey leak means master leaked" |
| Master secret | All descendant keys, historical data | "Changing the `info` label is enough" |
| KEK | Wrapped DEKs, permissions, ciphertexts | "DEKs were independent so wrappers remain safe" |
| Signing private key | Issued signatures, certs, trust, identity | "Disabling the key erases old signatures" |
| KMS administrator credential | IAM, grants, audits, key resources | "Keys are independent so one admin leak cannot spread" |

## 19. Testing: How to Know Design Truly Separates Keys

**You cannot prove a DRBG/KDF is secure by generating 100 keys and checking that they differ.** Simple statistical checks do not replace algorithm evaluation, provenance, and provider assurance. Still, you can test concrete **design invariants and permission boundaries**.

### Technical Testing Checklist

1. **Key provenance:** Every key has evidence of creation via the right API/algorithm/provider or derivation via standard KDF.
2. **No duplicate material by construction:** No code copying `getEncoded()` from DEK to HMAC/KEK; no aliases accidentally sharing material.
3. **Domain labels:** Each purpose/protocol/tenant/role has unambiguous, collision-free context; test encoding logic.
4. **KDF test vectors:** Match HKDF implementation against **standard test vectors**, not merely checking two outputs differ.
5. **Wrong-purpose negative test:** Webhook workload cannot call `Decrypt` or `Sign` on keys from other purposes.
6. **Cross-tenant negative test:** Tenant A cannot query/derive/access Tenant B's keys via API or ID tampering.
7. **Lifecycle test:** Pre-activation/suspended keys cannot serve new-use at provider or app layers.
8. **Rotation test:** Rotating DEKs leaves old records pointing to the right key; rotating KEKs preserves wrapped DEKs.
9. **DR/snapshot test:** Restoring VMs/containers/DRBGs causes zero key or nonce reuse under tested deployment conditions.
10. **Backup access test:** One operator cannot download bulk plaintext keys from backups outside policy.
11. **Audit reconciliation:** Key IDs/versions on ciphertexts, wrappers, signatures, and logs match inventory.
12. **Master compromise tabletop:** Must enumerate all descendant keys and execute corresponding replacement runbooks.

### Example Tests That Must Be Denied

~~~text
Request:
  principal = webhook-service
  operation = kms:Decrypt
  keyId = billing-record-dek-v4
Expected:
  DENIED

Request:
  principal = billing-service
  operation = HKDF-derive
  tenant = tenant-B    # yet principal belongs only to tenant-A
Expected:
  DENIED

Request:
  principal = app-worker
  operation = Sign
  keyId = billing-ecdsa-signing-v2
  state = SUSPENDED
Expected:
  DENIED
~~~

Results must be verified **against the actual provider or execution path**, not merely unit-testing an `if` branch. Unit tests check logic; integration tests prove IAM/resource policies actually enforce boundaries.

## 20. Case Study: Billing Redesigns Its Key Store

### Context

A development team built a billing system handling: encrypted invoice storage, invoice signing, outbound webhooks, and login tokens. The legacy version put one `billing-master-secret` in an environment variable and created keys by **hashing the master concatenated with function names**.

Problems:

- No standard KDF, no explicit versioned context.
- `billing-master-secret` lived in the shared environment across multiple services.
- When the secret leaked, **every purpose** was impacted.
- Rotating one branch risked breaking data in another.
- No key inventory or purpose-scoped permissions.

### Separated Design

| Need | Suggested Design | Boundary |
| --- | --- | --- |
| Record encryption | **Separate DEK**, generated via CSPRNG or KMS GenerateDataKey per policy | Data/tenant or shard |
| DEK wrapping | **KEK inside KMS/HSM** distinct from DEK | KMS IAM, key ID/version |
| Invoice signing | **Separate private signing key pair**, non-exportable where suitable | Billing signing workflow |
| Partner webhooks | **Per-partner HMAC key** or domain-separated subkey under protected secret | Per partner |
| JWT signing | **Separate signing key** owned by identity service | Identity/token issuance |
| TLS/ECDH | Managed by **TLS stack** with ephemeral key agreement and purpose-matched auth key | Session/protocol |
| Recovery | **Separate recovery KEK/path** with permissions and dual control where risk demands | Incident/recovery |

~~~mermaid
flowchart TD
    Data[Invoice] --> AES[AES-GCM with separate DEK]
    AES --> Store[(Ciphertext + key/version/nonce/tag)]
    DEK[Per-record/tenant DEK] --> AES
    DEK --> Wrap[Wrapped DEK]
    KEK[Separately managed KMS KEK] --> Wrap
    Wrap --> Store
    Invoice[Approved invoice] --> Sign[Separate HSM signing key]
    Sign --> Cert[Signature + cert/public verification key]
    Webhook[Webhook event] --> MAC[Per-partner HMAC key]
    MAC --> Tag[MAC + key version]
    Identity[Identity service] --> JWT[Independent JWT signing key]
    TLS[HTTPS client/server] --> Agreement[Ephemeral ECDHE + authenticated TLS]
~~~

### Migration Path from Legacy System

1. **Inventory** current master, derived outputs, secret locations, and dependent data.
2. **Assess compromise**: if the master leaked, analyze all emitted outputs/ciphertexts/signatures, not just new keys.
3. **Generate new keys** via approved KMS/HSM or JCA providers for each purpose.
4. **Prepare readers/verifiers** with new key versions, certs/JWKS/HMAC secrets over secure channels.
5. **Switch new-use** to new keys in a controlled rollout.
6. **Rewrap/re-encrypt** or retain legacy decrypt/verify per retention; avoid deleting old keys before migrating data.
7. **Revoke service access** to the shared secret; purge old secrets and backups once verified.
8. **Audit and negative tests**: verify no service still calls raw master for unauthorized purposes.

### Common Misunderstandings

Using **one KMS resource per key** increases isolation control at the cost of more policies and management overhead. Using **HKDF** simplifies ephemeral key schedules, yet leaves the master as a shared risk point. Decide based on isolation goals and operational capacity—not by counting key names.

## 21. Common Mistakes and How to Handle Them

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Creating two key IDs sharing the same raw secret | Zero cryptographic independence | Check creation paths, never copy material |
| Hashing timestamps/fixed seeds to create multiple keys | Keys are recomputable | High-entropy CSPRNG/DRBG |
| Assuming `SHA-256(master || purpose)` is a universally safe key schedule | Lacks standard spec and domain separation | Standard HKDF/KDF, structured context |
| Believing `different info` makes HKDF subkeys absolutely independent | Master compromise still hits all of them | Document parent ID/dependencies and shared risk |
| Reusing raw AES key as HMAC key | Mixes cryptographic purposes | Separate keys or domain-separated subkeys |
| Same EC private key for ECDSA and ECDH | Increases cross-protocol and key-usage risks | Create separate signing and agreement pairs |
| Copying production private key to staging | Less secure environment leaks prod key | Distinct keys per environment |
| Multiple tenants sharing one key without policy | Large blast radius | Segment by data scope and risk tier |
| Taking `tenantId` from request as HKDF info without authz | Cross-tenant key derivation | IAM/principal-tenant binding |
| Thinking two KMS resources equal two trust domains | Root admin/credential can access both | Separate admin permissions/boundaries when needed |
| Storing master and all subkeys in one plaintext file | Single leak exposes all secrets | KMS/HSM, least privilege, no raw secret logging |
| Using UUIDs/aliases as key material | Lacks entropy/threat-model fit | KeyGenerator/SecureRandom/KMS |
| Cloning VM snapshots after DRBG state creation | Can emit duplicate key sequences | Provider/runtime clone/reseed support, env review |
| Relying on 100-key equality tests to prove RNG security | Does not prove security properties | Vet sources/providers, standards, and test vectors |
| Rewrapping a leaked DEK and declaring it safe | Adversary still holds raw DEK | Replace DEK, re-encrypt, and respond to incident |
| Rotating master without auditing old subkey tree | Descendants remain exposed/dependent | Dependency mapping and migration |
| Destroying master while subkeys need re-derivation | Loses recovery/decryption capability | Retention and restore tests |
| Printing `getEncoded()` to debug | Can leak raw keys into logs | Print only metadata/key IDs |
| Assuming non-exportable prevents all abuse | Workloads can abuse signing/decrypt oracles | Authorization and business gates |
| Missing parent/subkey inventory | Unable to scope master compromise | Track lineage, key version, KDF context |
| Confusing independent keys with public/private pairs | Misunderstands mathematical linkage | Explain linked pairs; generate separate pairs per purpose |

## 22. Production Checklist for Implementing Independent Keys

1. **Purpose:** Does every key have an explicit, approved purpose, data/protocol scope?
2. **Model:** Does the threat model demand **independent randomly generated material**, or are domain-separated HKDF subkeys sufficient?
3. **Entropy:** Are CSPRNG/DRBG sources, HSM/KMS, and keygen configs evaluated?
4. **Seeds:** Are hardcoded seeds, timestamps, PIDs, and `java.util.Random` eliminated as key sources?
5. **Fork/snapshot:** Do providers/runtimes/containers handle RNG state on clones or restores?
6. **Material reuse:** Have you verified raw keys are never copied across AES/HMAC/signing/agreement or tenants?
7. **Asymmetric pairs:** Are signing and agreement pairs separated by usage, with paired public/private math understood?
8. **KDF:** If using HKDF, do master/IKM have sufficient entropy, spec-compliant salt/info, and collision-free canonical context?
9. **Master boundary:** Is it documented that master compromise affects all descendants, with correspondingly stricter parent protection?
10. **Service/tenant:** Does each service, environment, and tenant have scoped key policies and grants?
11. **KMS/HSM:** Does the provider support algorithms, `GenerateDataKey`/`DeriveKey`/key handles, and export limits as designed?
12. **DEK/KEK:** Are both roles separated, with data, wrapped DEK, KEK ID, and key version tracked for recovery?
13. **AEAD:** For AES-GCM, are nonces guaranteed non-repeating per DEK with verified AAD/tags and usage bounds?
14. **HMAC:** Separate keys or domain-separated subkeys, with anti-replay and per-partner versioning?
15. **Sign/ECDH:** Separate pairs for digital signatures and key agreement; peer public keys authenticated and Z passed through standard KDFs?
16. **Identity/IAM:** Can workloads use only exact keys/operations/purposes, blocked from modifying policies or deriving for other tenants?
17. **Key inventory:** Are key ID/version, origin, purpose, owner/custodian, cryptoperiod, and parent-child lineage tracked?
18. **Pre-activation/Active:** Are new keys blocked from production prior to approval, with wrong operations denied by providers?
19. **Rotation:** Are scheduled/usage/event triggers, rewrap/re-encrypt plans, cutovers, and rollbacks ready?
20. **Compromise:** Does the runbook distinguish child, master, KEK, DEK, signing key, and IAM credential compromises?
21. **Recovery/DR:** Are key backups/restores boundary-compliant, preventing master/KEK deletion while dependent data remains?
22. **Auditing:** Are generation, origin, policies, operations, key versions, and incidents logged without raw secrets?
23. **Tests:** Are negative tests, KDF vectors, encrypt/decrypt checks, and cross-tenant/wrong-purpose blocks verified?
24. **Availability:** Are key counts, KMS quotas, latency, and costs planned for as segmentation grows?
25. **Periodic review:** Are unexpected key reuse, orphan keys, broad permissions, and pre-destruction dependencies reviewed?

### Key Takeaways

**Independent keys** in practice are either **keys generated separately via a trusted CSPRNG/DRBG** or **subkeys derived with domain separation through a standard KDF**. Both models provide valuable cryptographic separation, yet **subkeys sharing a master are not absolutely independent**: compromising the master threatens every derivable descendant. **Different key IDs, aliases, algorithms, or variable names do not prove two keys are independent.** A secure design separates **purpose, key usage, principal, tenant, environment, and lifecycle**, while verifying RNG/entropy, KDF contexts, key lineage, KMS/HSM permissions, DEKs/KEKs in envelope encryption, signing keys, and ECDH. When a key leaks, proper segmentation limits blast radius — yet **shared admin rights, master secrets, key caches, and shared backups can still form common failure points**. Cryptographic independence delivers real value only alongside **verifiable lifecycle governance, rotation, access control, and auditing**.
