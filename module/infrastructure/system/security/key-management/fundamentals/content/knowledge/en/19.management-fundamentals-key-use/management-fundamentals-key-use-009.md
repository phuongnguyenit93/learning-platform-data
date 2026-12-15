# Avoiding cross-purpose key reuse — Separating cryptographic key purposes

## 1. Why must keys never be reused across purposes?

**Avoiding cross-purpose key reuse** is the principle that **each cryptographic key material must be generated, assigned, and used strictly for its approved algorithm, protocol, dataset, role, and scope**. Never take a key created for one task and repurpose it for another simply because both need "32 secret bytes" or share library support.

For example, a Billing system uses:

- An AES-256-GCM **DEK** to encrypt invoices.
- A **KEK** to wrap DEKs.
- An **HMAC key** to authenticate partner webhooks.
- A **private signing key** to sign issued invoices.
- A **key-agreement private key** to establish a shared secret with a peer per protocol.

If developers share one 32-byte string `BILLING_SECRET` across the **DEK, KEK, and HMAC**, all three capabilities become coupled to **one single secret**. A webhook leak exposes encrypted data and key wrapping, and rotating any single function cleanly becomes nearly impossible.

At the same time, **not every repeated use of a key is an error**:

- An **AES-GCM DEK** can encrypt **multiple messages within the same purpose** as long as **nonces never repeat under that key**, usage limits hold, and the cryptoperiod remains valid.
- **The same AES key** may **encrypt and decrypt the same dataset**—that is normal symmetric cryptography, even when writer and reader permissions stay separate.
- **One KEK** can wrap multiple DEKs within designed bounds and policies; you do not need a fresh KEK for every `Wrap`.
- **One public verification key** can verify many signatures from the same signing key pair within its approved scope.

What must be prevented is **cross-purpose**, **cross-scope** (cross-tenant, cross-environment, cross-protocol), and **out-of-condition use** (expired, deactivated/compromised, or mismatched key usage).

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Key use** chapter and connects tightly with the lifecycle of **generation, provisioning, storage, usage, rotation, revocation, and destruction**, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, authorization, and auditing.

> **Core message:** Never evaluate "does the key have enough bits?" in isolation. Ask **what the key was created for, who can use it, with which algorithm, where, until when, and what breaks if it leaks**.

### Learning objectives

After this lesson, learners can:

1. Distinguish **key purpose**, **key usage**, **operation**, **scope**, and **legitimate key reuse**.
2. Explain the dangers of sharing material across **AES, HMAC, key wrapping, signing, and agreement**.
3. Distinguish **generating independent keys via CSPRNG** from **deriving domain-separated subkeys via KDF**.
4. Design separation across **DEK/KEK, tenants, environments, protocol directions, and cryptoperiods**.
5. Use **KMS/HSM/PKCS#11, IAM, and policy gates** to block out-of-purpose operations.
6. Write Java 11 examples generating distinct keys, checking purpose/role, and demonstrating HKDF.
7. Design negative tests, audits, rotations, and incident responses when improper key reuse is discovered.

## 2. Distinguishing key, key ID, purpose, and operation

Four concepts are frequently conflated:

| Concept | Question | Example | What must not be inferred |
| --- | --- | --- | --- |
| **Key material** | What are the actual secret bits / asymmetric key? | Raw AES secret, private EC scalar | Different names do not prove different material |
| **Key ID / alias / version** | What name references the key? | `billing-dek-v3` | Renaming does not alter key material |
| **Key purpose** | Which asset or protocol does the key protect? | `INVOICE_DATA_ENCRYPTION` | A purpose string alone does not block APIs |
| **Key usage / operation** | Which operations may execute? | `Encrypt`, `Decrypt`, `Wrap`, `Sign` | API support does not imply principal authorization |
| **Scope** | Which tenant, environment, dataset, peer, or direction? | `tenant-a/prod/records` | Identical algorithms do not permit cross-scope use |
| **Cryptoperiod / state** | Is the key still active for new use? | `ACTIVE`, `DEACTIVATED` | Deactivated does not prove material was destroyed |

A solid key record defines **purpose before generation**, then binds identity, algorithm, policy, and state.

### Mistake: thinking renaming a key separates purposes

~~~text
alias: billing-aes-dek   ──┐
                           ├──> raw bytes X
alias: webhook-hmac-key  ──┘
~~~

Despite two aliases, **the underlying material is still X**. If `webhook-hmac-key` leaks, an attacker holds the raw bytes protecting the DEK.

Even **different key handles** do not automatically prove separation: two handles can reference identically imported material, or two versions inside one logical resource may follow provider-specific isolation rules.

## 3. When is key reuse normal, and when is it wrong?

### Normal reuse within a single purpose

| Scenario | Acceptable? | Conditions |
| --- | --- | --- |
| Same AES-GCM DEK encrypting multiple records | **Yes** | Per-key nonce uniqueness and usage limits; valid scope and cryptoperiod |
| Same AES key encrypting and decrypting one dataset | **Yes** | Appropriate principal permissions, data access, nonce/AAD/tag, and state |
| Same KEK wrapping many DEKs | **Yes** | Standard wrapping mechanism, scope, limits, and IAM |
| Same signing key signing many invoices | **Yes** | Exact purpose, approvals, safe algorithm/nonces, cryptoperiod |
| Same HMAC key authenticating one partner's webhooks | **Yes** | Proper protocol, anti-replay, canonical serialization, retention, rotation |
| Public key verifying many signatures in one domain | **Yes** | Trusted key/certificate and verification policy |
| Same key hashing/MACing as DEK and webhook HMAC | **Avoid** | Requires separate material or domain-separated subkeys |
| Same private EC key for ECDSA and ECDH unanalyzed | **Avoid** | Separate key pairs and proper protocols |
| Same AES key across prod and staging | **Avoid** | Separate environments/trust boundaries |
| Same raw encryption key across isolated tenants | **Avoid when isolation required** | Per-tenant material/derivation domain/permissions |
| Reusing a `COMPROMISED` key for new encryption | **No** | Replace key and execute incident response |

**Key separation does not mean generating a new key for every single API call.** Algorithms are built to serve many messages per key within defined bounds. The objective is **sound cryptographic and governance boundaries**, not maximizing key count.

### Is "used to decrypt" an improper reuse of an encryption key?

No. For **AES**, **encrypt and decrypt** are two sides of protecting one dataset. Systems may restrict **writers to Encrypt** and **readers to Decrypt**, which is operation-level authorization. Mathematically, the same DEK still decrypts the ciphertext. **Never describe an AES key as mathematically unable to decrypt just because its usage label says "encrypt-only."**

## 4. Why is cross-protocol key reuse dangerous?

"Each algorithm is strong individually" does not mean **combining algorithms under the same secret** is safe. Every cryptographic mechanism rests on assumptions:

- The algorithm assumes **keys possess proper entropy and format**.
- The protocol assumes **attackers only reach specific oracles**, not an oracle for another primitive sharing the key.
- Security proofs often assume **keys are independent across roles, sessions, or directions**.
- IAM/key usage assumes **only specific services** handle the key.
- Rotation plans assume **each key maps to an inventory-able risk domain**.

Sharing a raw secret across tasks creates **cross-protocol interactions**, opening abuse vectors outside security proofs while inflating **blast radius** upon compromise.

### The most common failure needs no advanced cryptanalysis

Suppose the webhook service distributes an HMAC key to an external partner. If **that HMAC secret is also Billing's AES DEK**, weak secret custody at the partner jeopardizes encrypted enterprise data—no need to break AES or HMAC at all.

Thus **key separation** serves simultaneously as a cryptographic boundary and **a limit on who ever holds a secret**.

### Risk multiplies along distribution paths

~~~mermaid
flowchart TD
    Shared[One secret across 4 purposes] --> AES[AES-GCM data encryption]
    Shared --> MAC[Webhook HMAC]
    Shared --> Wrap[Wrap data keys]
    Shared --> Auth[Token/session auth]
    MAC --> Partner[Partner also holds secret]
    Partner --> Risk[Partner leak hits multiple domains]
    Risk --> Rotation[Forces coordinated rotation across all purposes]
~~~

## 5. Never use an AES DEK as an HMAC key

An **AES key** and an **HMAC key** can both be 32 secret bytes, yet **their purposes and usage models differ**.

### Anti-pattern

~~~java
// ANTI-PATTERN — never use in production:
byte[] sameSecret = obtainSecretForDataEncryption();
javax.crypto.SecretKey aes =
        new javax.crypto.spec.SecretKeySpec(sameSecret, "AES");
javax.crypto.SecretKey hmac =
        new javax.crypto.spec.SecretKeySpec(sameSecret, "HmacSHA256");
~~~

Two `SecretKeySpec` objects tagged with different algorithm strings still **contain the exact same raw bytes**. Changing the label creates zero cryptographic independence.

### Better design

~~~text
DEK = CSPRNG.Generate(256 bits)             # for AES-256-GCM
MAC_KEY = CSPRNG.Generate(256 bits)         # for HMAC-SHA-256

Or, within an analyzed key schedule:
PRK = HKDF-Extract(salt, master_secret)
DEK = HKDF-Expand(PRK, info="billing/v1/aes-gcm", L=32)
MAC_KEY = HKDF-Expand(PRK, info="billing/v1/webhook-hmac", L=32)
~~~

**The two approaches carry different compromise assumptions:** if the master leaks, **all derived subkeys** under it can be recomputed. Generating independent keys inside separate trust boundaries contains compromise better.

### AES-GCM already includes an authentication tag—is HMAC still needed?

AES-GCM is an **AEAD**, protecting confidentiality and authenticating ciphertext/AAD within its model. Layering an extra HMAC outside GCM is not required by default.

When a system has an **independent HMAC protocol** (such as webhooks), provision a **dedicated HMAC key**. Never treat a GCM authentication tag as a digital signature proving a distinct signer's identity: any party holding the symmetric key can create valid tags.

## 6. Never use a DEK as a KEK or vice versa

In **envelope encryption**:

- **DEK** (*Data Encryption Key*) encrypts data via AES-GCM or an approved AEAD.
- **KEK** (*Key Encryption Key*) protects DEKs via key wrapping or provider APIs.

~~~mermaid
flowchart TD
    Plain[Plaintext record] --> AEAD[AES-GCM Encrypt/Decrypt]
    DEK[DEK: DATA_ENCRYPTION] --> AEAD
    AEAD --> Store[(Ciphertext + nonce + tag + AAD context)]
    DEK --> Wrapped[Wrapped DEK]
    KEK[KEK: KEY_WRAPPING in KMS/HSM] --> Wrapped
    Wrapped --> Store
    Inv[Key inventory: purpose, IDs, versions, owner] --> DEK
    Inv --> KEK
~~~

### Why separate them?

1. **Scope:** one KEK wraps many DEKs; losing a KEK carries huge blast radius.
2. **Permissions:** writers may need `Wrap` without `Unwrap`; readers need the reverse per business rules.
3. **Custody:** KEKs can remain **non-exportable in HSM/KMS**, while DEKs exist transiently in apps.
4. **Rotation:** KEK rotation can **rewrap DEKs** without touching data; DEK rotation may require **re-encryption**.
5. **Auditing:** `Wrap/Unwrap` and `Encrypt/Decrypt` require monitoring at separate layers.

### Anti-pattern

A service uses `billing-master-aes` to **AES-GCM encrypt records** while also **AES-Wrapping other services' DEKs**. Any bug in the record path threatens the whole key hierarchy and blurs key-usage policies.

### KMS/HSMs do not always expose identical APIs

A managed KMS might offer `Encrypt`/`Decrypt` on a key resource alongside `GenerateDataKey` returning a transient plaintext DEK and wrapped blob. **Never assume every KMS exposes a `WrapKey` endpoint with identical naming or allows raw KEK export.**

Verify **actual material**, operation semantics, and boundaries per provider.

## 7. Never mix encryption keys with signing keys

**Encryption** protects content confidentiality. **Digital signatures** prove authenticity/integrity via public verification, typically tied to signer authority and evidence.

### Picking the right key for the job

| Task | Typical key and mechanism | Pitfall to avoid |
| --- | --- | --- |
| Encrypt record | AES-GCM DEK | Using a signing private key as an encryption secret |
| Wrap DEK for recipient | RSA-OAEP, HPKE, or AES-KW per design | Raw RSA or homegrown schemes |
| Sign invoice | RSA-PSS, ECDSA, or Ed25519 | Reusing signing material arbitrarily for encryption/decryption |
| Verify signature | Public verification key/certificate | Treating client-supplied `kid` as a trust anchor |
| Sign release artifact | Dedicated signing key, approved exact digest | Sharing key with token issuer or CA root |

### Can one RSA key pair run both OAEP and PSS?

Mathematically, RSA keys can be passed to APIs for both **RSA-OAEP encryption/decryption** and **RSA-PSS signatures** in certain configurations. Never take that as license to **reuse one key pair for both** without dedicated protocol standards, analysis, and policy approval.

For new designs, allocate **separate key pairs**:

~~~text
invoice-data-transport-rsa-key    -> RSA-OAEP / approved hybrid encryption
invoice-signing-rsa-key           -> RSA-PSS digital signatures
~~~

**Never assume** that `Cipher.getInstance(...)` and `Signature.getInstance(...)` succeeding proves cross-protocol key reuse is secure.

### Distributing a public key is not key misuse

A public key can be shared across many verifiers for its intended purpose. Exposing public keys is expected in asymmetric cryptography, provided **trust origin, certificate chain, key usage, and lifecycle** remain accurate.

## 8. ECDSA/Ed25519 are not ECDH/X25519

**ECDSA/Ed25519** are digital signature schemes. **ECDH/X25519** are key-agreement schemes/primitives. Curve similarities and private scalar formats tempt developers into thinking "one secret scalar fits both," yet their **protocols and security assumptions differ**.

### Recommendations for new designs

- Generate a dedicated **signing key pair** with purpose `SIGNATURE`.
- Generate a dedicated **agreement key pair** with purpose `KEY_AGREEMENT`.
- Enforce corresponding key usage and allowed operations.
- For agreement, enforce **peer public-key authentication**, protocol verification, and **KDF/context binding**.
- Never convert an Ed25519 private key into an X25519 key (or vice versa) for convenience.

### ECDH does not authenticate the peer automatically

An application calling `KeyAgreement` can compute a shared secret with any valid peer public key, yet **that proves nothing about who owns that public key**. Missing peer authentication enables MITM attacks.

Thus separating signing and agreement keys must still pair with an **authenticated key establishment protocol**, not merely two isolated key objects.

### Ephemeral agreement keys

ECDHE generates per-session ephemeral key pairs to support forward secrecy under protocol rules. **Never reuse ephemeral private secrets across sessions** against the key schedule just to save entropy or CPU.

## 9. Never share one secret across all tenants, environments, and services

Even when tasks both use AES-GCM, sharing raw DEKs across distinct **trust domains** violates sound key governance.

### Common separation dimensions

| Dimension | Design question | Example |
| --- | --- | --- |
| **Environment** | Do dev/staging/prod share secrets? | Never copy production DEKs into staging |
| **Tenant** | Does leaking tenant A's key expose tenant B? | Per-tenant DEKs/KEKs when isolation is required |
| **Service** | Does service A need service B's raw keys? | Identity signing key never sits in Billing workers |
| **Dataset** | Do PII, invoices, and audit logs share cryptoperiods? | Separate DEKs for sensitive datasets |
| **Protocol** | Do webhook HMACs and JWT signing share a secret? | No; distinct keys and purposes |
| **Direction** | Do client→server and server→client share traffic keys? | Protocol key schedules separate directions |
| **Partner** | Do multiple partners know one HMAC key? | Dedicated HMAC secret per partner |
| **Epoch/key version** | After rotation, is the material truly fresh? | `dek-v2` differs in bytes from `v1` |

### Tenant isolation is not just putting tenant ID in the name

If every tenant's data encrypts under **the same raw AES key**, tenant-named aliases add zero isolation. Separating **key material** or applying a **tenant-scoped KDF** carry distinct security models and must align with risk tiers.

**Tenant-scoped HKDF context does not replace IAM**: if an attacker can freely pass `tenantId` to derive from a shared master, they can derive another tenant's subkey unless the API binds principal to tenant.

### Never copy production keys into staging

Even sanitized production data is never an excuse to copy **production private signing keys, raw KEKs, or DEKs** into less-hardened environments. Provision dedicated **test keys** from secure sources in a separate inventory.

## 10. Domain separation — separating purposes directly inside a KDF

Some systems need multiple **subkeys** derived from a single master secret or agreed shared secret. Here, use a **standard KDF** with explicit **domain separation**.

### HKDF (RFC 5869)

HKDF runs in two steps:

~~~text
PRK = HKDF-Extract(salt, IKM)

K_enc = HKDF-Expand(PRK,
    info = "billing/key-schedule/v1/tenant-a/AES-GCM-record", L = 32)

K_mac = HKDF-Expand(PRK,
    info = "billing/key-schedule/v1/tenant-a/HMAC-webhook", L = 32)
~~~

- **IKM (Input Keying Material):** input secret with sufficient entropy.
- **Salt:** Extract-stage parameter per specification, normally non-secret.
- **PRK:** intermediate pseudorandom key.
- **`info`:** label/context separating purpose, protocol, role, version, and scope.
- **L:** output byte length matching the target algorithm.

Outputs with distinct `info` achieve **cryptographic separation under standard HKDF/PRF security assumptions**, yet **remain bound to the same master**. They are **not information-theoretically independent**.

### Critical warnings

1. If the **master leaks**, attackers can recompute **every subkey** whose context is known.
2. If the **master lacks entropy**, HKDF cannot synthesize unpredictability.
3. **Identical `(master, salt, info, L)`** yield **identical subkeys**, so version `info` whenever fresh keys are required.
4. Distinct `info` **never proves authorization**: APIs must still block unauthorized tenants or out-of-policy purposes.
5. **Never invent custom key schedules for TLS or production protocols** when standardized specifications exist.
6. Never substitute ad-hoc `SHA-256(master || label)` for a KDF without formal analysis; use standard KDFs and test vectors.

### Comparing the two separation models

| Criterion | Independent CSPRNG keys | HKDF subkeys from master |
| --- | --- | --- |
| Single master determines all subkeys? | Not required | **Yes** |
| Leaking one child/subkey compromises others? | No, under secure generation assumptions | No, under standard KDF assumptions |
| Master/source state compromise | May affect keys tied to that compromised source/state | **Exposes every derivable subkey** |
| Re-derivable from metadata? | No without holding/backing up keys | Yes if master, salt, and context exist |
| Governance | More key objects/KEKs and access rules | Master is crown jewel; restrict derive permissions |
| Best suited for | Strong service/tenant/domain isolation | Protocol session key schedules and subkeys |
| Risks | Storage, provisioning, RNG, copies | Master dependency and domain collisions |

**There is no universal rule claiming "HKDF is always better" or "every subkey must be randomly generated."** Choose based on security goals and lifecycle, not key count alone.

## 11. Designing context labels and unambiguous encodings

Distinct `info` labels protect separation only when **structured to prevent encoding collisions**.

### Ambiguous concatenation anti-pattern

~~~text
encode("ab", "c") = "abc"
encode("a", "bc") = "abc"
~~~

Different tuples collide into identical `info`. When context embeds variable-length inputs like tenant ID, record ID, protocol role, key version, or session ID, use **canonical length-prefix encoding** or a strict standardized serialization format.

### Fields typically included in key context

- **Protocol/application ID** and version.
- **Key purpose:** `data-encryption`, `webhook-mac`, `exporter`.
- **Algorithm suite:** AES-GCM, HMAC-SHA-256, traffic suite.
- **Tenant/peer identity** or data domain.
- **Environment/region** when acting as a trust boundary.
- **Direction/role:** client-write vs. server-write, sender vs. recipient.
- **Epoch/key version/session identity** per key schedule.

**Never let clients pass an arbitrary `purpose` to derive keys** unchecked. Because `info` bytes are non-secret, unauthenticated callers must not pick another function's context to extract cross-purpose secrets.

### Salt is not purpose

Never treat a **varying salt** as a full substitute for **domain-separating `info`**. Salt serves HKDF-Extract per design; `info` enforces context separation during HKDF-Expand.

## 12. Nonce separation: right key, wrong nonce is still broken

Even when a DEK serves its **exact AES-GCM purpose**, violating nonce rules destroys security.

### AES-GCM rule

~~~text
(ciphertext, tag) = AES-GCM-Encrypt(DEK, nonce, AAD, plaintext)

Never reuse the same (DEK, nonce) pair
for two distinct encryptions against specification.
~~~

Nonces are typically non-secret, yet must preserve **designed uniqueness**. Use safely allocated counters or 96-bit CSPRNG nonces within calculated bounds.

### Common pitfalls

- Using a **fixed nonce** across all records under one DEK.
- Letting each worker start a **nonce counter from 0** over shared raw key material.
- VM snapshots/restores repeating **nonce counter or DRBG state**.
- Re-encrypting modified payloads while copying the old nonce under **the same DEK**.
- Hashing tenant IDs into short nonces without proving uniqueness.
- Running a DEK indefinitely without tracking **encryption counts or volume limits**.

**Per-tenant/record DEKs** narrow nonce scopes and blast radius without waiving **per-key GCM rules**.

### AAD also needs clean domain separation

AAD (*Additional Authenticated Data*) binds ciphertexts to authenticated metadata like `tenantId`, `recordId`, `keyVersion`, and `schemaVersion`.

~~~text
AAD = canonicalEncode(
    domain = "billing-record/v2",
    tenant = "tenant-a",
    record = "invoice-0042",
    dekVersion = "v2"
)
~~~

AAD is not secret, yet any mismatch from encryption time causes **authentication tag verification to fail**. Never trust client-supplied metadata blindly; confirm domain/business ownership first.

## 13. Java 11+: generating purpose-separated keys and blocking cross-purpose ops

This code demonstrates:

- Generating an **AES-256 DEK** and **AES-256 KEK** via separate calls without sharing bytes.
- Generating an **HMAC-SHA-256 key** via its own `KeyGenerator`.
- Generating **two separate EC key pairs** for signing and agreement despite both using curve P-256.
- Enforcing **purpose + operation + principal** at a Java demo layer.
- Running AES-GCM and HMAC strictly per purpose, verified with negative tests.

**This code illustrates policy logic**, not KMS/HSM custody or cryptographic isolation. Because all keys live inside one JVM, anyone reading process memory can extract raw material or bypass the gate.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.security.spec.ECGenParameterSpec;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyPurposeSeparationDemo {
    private static final SecureRandom RANDOM = new SecureRandom();

    enum Purpose {
        RECORD_ENCRYPTION,
        KEY_WRAPPING,
        WEBHOOK_AUTHENTICATION,
        SIGNING,
        KEY_AGREEMENT
    }

    enum Action {
        ENCRYPT, DECRYPT, WRAP, UNWRAP, GENERATE_MAC,
        VERIFY_MAC, SIGN, DERIVE
    }

    enum Principal {
        RECORD_WRITER, RECORD_READER, WEBHOOK_SENDER,
        KEY_CUSTODIAN
    }

    static final class ManagedSecretKey {
        final String id;
        final Purpose purpose;
        final SecretKey material;

        ManagedSecretKey(String id, Purpose purpose, SecretKey material) {
            this.id = id;
            this.purpose = purpose;
            this.material = material;
        }
    }

    static void require(ManagedSecretKey key, Principal principal,
                        Purpose expectedPurpose, Action action) {
        if (key == null || principal == null
                || expectedPurpose == null || action == null) {
            throw new SecurityException("Missing policy context");
        }
        if (key.purpose != expectedPurpose) {
            throw new SecurityException("Wrong cryptographic purpose");
        }

        boolean allow =
                (expectedPurpose == Purpose.RECORD_ENCRYPTION
                    && action == Action.ENCRYPT
                    && principal == Principal.RECORD_WRITER)
                || (expectedPurpose == Purpose.RECORD_ENCRYPTION
                    && action == Action.DECRYPT
                    && principal == Principal.RECORD_READER)
                || (expectedPurpose == Purpose.WEBHOOK_AUTHENTICATION
                    && action == Action.GENERATE_MAC
                    && principal == Principal.WEBHOOK_SENDER);

        if (!allow) {
            throw new SecurityException("Operation not authorized");
        }
    }

    static SecretKey generate(String algorithm, int bits)
            throws GeneralSecurityException {
        KeyGenerator kg = KeyGenerator.getInstance(algorithm);
        kg.init(bits, RANDOM);
        return kg.generateKey();
    }

    static KeyPair newP256Pair() throws GeneralSecurityException {
        KeyPairGenerator kg = KeyPairGenerator.getInstance("EC");
        kg.initialize(new ECGenParameterSpec("secp256r1"), RANDOM);
        return kg.generateKeyPair();
    }

    static byte[] encryptRecord(
            ManagedSecretKey dek, Principal principal,
            byte[] plaintext, byte[] nonce, byte[] aad)
            throws GeneralSecurityException {

        require(dek, principal, Purpose.RECORD_ENCRYPTION,
                Action.ENCRYPT);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek.material,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    static byte[] decryptRecord(
            ManagedSecretKey dek, Principal principal,
            byte[] ciphertextAndTag, byte[] nonce, byte[] aad)
            throws GeneralSecurityException {

        require(dek, principal, Purpose.RECORD_ENCRYPTION,
                Action.DECRYPT);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek.material,
                new GCMParameterSpec(128, nonce));
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertextAndTag);
    }

    static byte[] webhookMac(
            ManagedSecretKey hmacKey, Principal principal,
            byte[] message) throws GeneralSecurityException {

        require(hmacKey, principal,
                Purpose.WEBHOOK_AUTHENTICATION, Action.GENERATE_MAC);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey.material);
        return mac.doFinal(message);
    }

    public static void main(String[] args) throws Exception {
        ManagedSecretKey dek = new ManagedSecretKey(
                "billing-dek-v1", Purpose.RECORD_ENCRYPTION,
                generate("AES", 256));

        ManagedSecretKey kek = new ManagedSecretKey(
                "billing-kek-v1", Purpose.KEY_WRAPPING,
                generate("AES", 256));

        ManagedSecretKey hmac = new ManagedSecretKey(
                "billing-webhook-hmac-v1",
                Purpose.WEBHOOK_AUTHENTICATION,
                generate("HmacSHA256", 256));

        // Two distinct private/public key pairs for two distinct purposes.
        KeyPair signingPair = newP256Pair();
        KeyPair agreementPair = newP256Pair();

        byte[] nonce = new byte[12];
        RANDOM.nextBytes(nonce);
        byte[] aad = "billing/v1/tenant-a/invoice-42"
                .getBytes(StandardCharsets.UTF_8);
        byte[] input = "training-invoice"
                .getBytes(StandardCharsets.UTF_8);

        byte[] ciphertext = encryptRecord(
                dek, Principal.RECORD_WRITER, input, nonce, aad);
        byte[] recovered = decryptRecord(
                dek, Principal.RECORD_READER, ciphertext, nonce, aad);

        byte[] macTag = webhookMac(hmac,
                Principal.WEBHOOK_SENDER,
                "event-1".getBytes(StandardCharsets.UTF_8));

        System.out.println("Record round-trip: "
                + MessageDigest.isEqual(input, recovered));
        System.out.println("MAC length: " + macTag.length);
        System.out.println("KEK purpose: " + kek.purpose);
        System.out.println("Signing pair type: "
                + signingPair.getPrivate().getAlgorithm());
        System.out.println("Agreement pair type: "
                + agreementPair.getPrivate().getAlgorithm());

        try {
            // Using DEK as an HMAC key is blocked by policy gate.
            webhookMac(dek, Principal.WEBHOOK_SENDER, input);
            throw new AssertionError("Cross-purpose use accepted");
        } catch (SecurityException expected) {
            System.out.println("Cross-purpose use: denied");
        }

        try {
            // Writer lacks Decrypt rights even though the same DEK
            // can mathematically decrypt.
            decryptRecord(dek, Principal.RECORD_WRITER,
                    ciphertext, nonce, aad);
            throw new AssertionError("Writer decrypt accepted");
        } catch (SecurityException expected) {
            System.out.println("Writer decrypt: denied");
        }

        // Never print raw keys, private keys, plaintext, or HSM PINs.
        // Production: KMS/HSM, IAM, lifecycle, auditing, nonce limits.
    }
}
~~~

### Illustrative output

~~~text
Record round-trip: true
MAC length: 32
KEK purpose: KEY_WRAPPING
Signing pair type: EC
Agreement pair type: EC
Cross-purpose use: denied
Writer decrypt: denied
~~~

### Understanding the limits

1. **`ManagedSecretKey` and `require()` are only in-code gates**; anyone controlling the JVM can read `SecretKey` and invoke JCE directly.
2. Calling `generate("AES", 256)` twice produces **independent DEK and KEK material**, though the demo does not actually wrap the DEK. Real wrapping requires supported **AES-KW/KMS/HSM** mechanisms and policies.
3. Calling `newP256Pair()` twice creates **two distinct key pairs**. Within each pair, the public key relates mathematically to its private key—never treat those two halves as independent keys.
4. **Random 96-bit nonces** illustrate one encryption without proving multi-node/long-term collision resistance.
5. **AES-GCM tags** verify inside `doFinal()` on decrypt; never mistake them for digital signatures.
6. **HMAC keys** must be scoped and protected per partner and protocol, not just generated with the right algorithm.
7. `MessageDigest.isEqual` verifies one test round-trip, not production RNG security or key separation.
8. Never use this demo to claim private keys are non-exportable, as no HSM is present.

**Lesson from the code:** both **proper cryptography** and **proper authorization** are mandatory; neither replaces the other.

## 14. Java 11+: deriving domain-separated subkeys with HKDF-SHA-256

Sometimes a system derives multiple keys from **one strong master secret**, such as a protocol key schedule. The following snippet illustrates HKDF-Extract/Expand across **two distinct purposes**, not a full production key hierarchy.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HkdfPurposeSeparationDemo {
    private static final SecureRandom RNG = new SecureRandom();

    static byte[] hmac(byte[] key, byte[] data)
            throws GeneralSecurityException {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(key, "HmacSHA256"));
        return m.doFinal(data);
    }

    static byte[] extract(byte[] salt, byte[] ikm)
            throws GeneralSecurityException {
        return hmac(salt, ikm);
    }

    // Illustrates single-block HKDF-Expand for 32 bytes = 1 SHA-256 block.
    static byte[] expand32(byte[] prk, String info)
            throws GeneralSecurityException {
        byte[] context = info.getBytes(StandardCharsets.UTF_8);
        byte[] blockInput = Arrays.copyOf(
                context, context.length + 1);
        blockInput[context.length] = 1;
        try {
            return hmac(prk, blockInput); // T(1) = HMAC(PRK, info || 0x01)
        } finally {
            Arrays.fill(blockInput, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] master = new byte[32];
        byte[] salt = new byte[32];
        RNG.nextBytes(master);
        RNG.nextBytes(salt);

        byte[] prk = null;
        byte[] aesKey = null;
        byte[] macKey = null;
        try {
            prk = extract(salt, master);

            aesKey = expand32(prk,
                    "billing/key-schedule/v1/prod/tenant-a/record-aes-gcm");
            macKey = expand32(prk,
                    "billing/key-schedule/v1/prod/tenant-a/webhook-hmac");

            System.out.println("Same subkey: "
                    + MessageDigest.isEqual(aesKey, macKey));

            // Never print key bytes, PRK, or master.
        } finally {
            Arrays.fill(master, (byte) 0);
            Arrays.fill(salt, (byte) 0);
            if (prk != null) Arrays.fill(prk, (byte) 0);
            if (aesKey != null) Arrays.fill(aesKey, (byte) 0);
            if (macKey != null) Arrays.fill(macKey, (byte) 0);
        }
    }
}
~~~

**Typical** output:

~~~text
Same subkey: false
~~~

### Mandatory caveats

- This is a **single-block HKDF-Expand model**. For longer outputs, use a **standard HKDF implementation** compliant with RFC 5869, output bounds, and test vectors.
- Distinct `info` values separate purposes **assuming a secure KDF**. Printing `false` is not mathematical proof of subkey independence.
- **Compromising the master** can expose all derived subkeys. Protect masters/PRKs as critical secrets and inventory parent–child lineage.
- **Identical `(master, salt, info, L)`** yield **identical output**; HKDF never rotates automatically on app restarts.
- `Arrays.fill` is **best effort**; JVM/native providers may retain copies.
- Fixed string labels in the demo suit educational purposes only. Dynamic contexts carrying tenants/peers/roles need canonical length-prefixed encoding.
- **Never feed weak passwords as master input** expecting HKDF to resist guessing. Password-derived keys require threat-appropriate KDFs like Argon2id/scrypt/PBKDF2.
- **KDFs do not enforce IAM**; APIs must reject workloads attempting to derive subkeys for unauthorized purposes or tenants.

## 15. KMS key usage and IAM must align with purpose

**Managed KMS** platforms classify keys by **key spec/type and key usage**—for instance, **symmetric Encrypt/Decrypt**, **Sign/Verify**, **Generate/Verify MAC**, or key agreement depending on vendor.

No single schema fits every KMS.

### Two policy layers

**Layer 1 — Key capability**

A key resource may be typed as **symmetric encryption**, supporting `Encrypt`/`Decrypt` at the provider. That capability **never grants every principal every operation**.

**Layer 2 — Principal authorization**

One workload can hold **Encrypt-only** on that key ID while a reader holds scoped Decrypt. Both operate on **the same AES material** under KMS enforcement.

### Conceptual policy sample

~~~yaml
# Design pattern, NOT live IAM configuration.
keys:
  - id: "billing-dek-or-kms-key-v3"
    purpose: "INVOICE_DATA_ENCRYPTION"
    capability: "SYMMETRIC_ENCRYPTION"
    state: "ACTIVE"
    allowedPrincipals:
      - principal: "billing-writer"
        operations: ["Encrypt"]
      - principal: "billing-reader"
        operations: ["Decrypt"]
    forbiddenCrossPurposeOperations:
      - "Sign"
      - "GenerateMac"
      - "UseAsKeyWrappingKey"
    requireBusinessAuthorization: true
    auditKeyUse: true

  - id: "billing-signing-v3"
    purpose: "INVOICE_SIGNATURE"
    capability: "ASYMMETRIC_SIGN_VERIFY"
    allowedPrincipals:
      - principal: "invoice-signing-gateway"
        operations: ["Sign"]
    requireApprovedDocumentDigest: true
~~~

**Note:** `billing-dek-or-kms-key-v3` is an illustrative logical asset. A KMS key might actually serve as a **KEK wrapping DEKs** rather than holding every DEK directly or governing offline JVM AES-GCM. Always map policies to **actual material and operations**.

### Controlling indirect permissions

A service lacking `Decrypt` might still hold rights to:

- Call `CreateGrant` to grant Decrypt to itself.
- Alter IAM/key policies or role trust.
- Invoke another service acting as a **decryption oracle** lacking business scope checks.
- Inspect memory of a process holding plaintext DEKs.
- Read key backups, imports/exports, or secret stores containing raw material.

**Closing these bypass paths** is essential to achieve real key usage separation.

## 16. HSM and PKCS#11: binding allowed operations to key objects

In an **HSM**, policies can be enforced at the token/partition and key-object levels. **PKCS#11** defines attributes such as:

| Attribute | Typical meaning |
| --- | --- |
| `CKA_ENCRYPT` | Allows encrypting with the key object |
| `CKA_DECRYPT` | Allows decrypting with the key object |
| `CKA_SIGN` | Allows signature creation with compatible keys |
| `CKA_VERIFY` | Allows signature verification |
| `CKA_WRAP` | Allows wrapping other keys |
| `CKA_UNWRAP` | Allows unwrapping other keys |
| `CKA_DERIVE` | Allows key derivation |
| `CKA_SENSITIVE` | Restricts querying sensitive values |
| `CKA_EXTRACTABLE` | Controls exporting/wrapping key material |
| `CKA_PRIVATE` | Restricts object access when unauthenticated |
| `CKA_ID` / `CKA_LABEL` | Object identification/lookup, not authorization |

### An AES key permitted to Encrypt but not Decrypt

~~~text
Key ID: hsm-object-enc-01
CKA_ENCRYPT = true
CKA_DECRYPT = false
CKA_WRAP = false
CKA_SIGN = false
CKA_EXTRACTABLE = false
~~~

**This is a logical policy sample**, not guaranteed syntax for every HSM. Verify supported mechanisms, attribute mutability, and generation/import rules.

### Three critical limits

1. **HSM attributes apply only to material protected inside its boundary.** If raw keys were exported or imported externally, external copies ignore HSM attributes.
2. If an object allows only Encrypt while data must later be read, design an **authorized Decrypt path** from day one so data does not become unrecoverable.
3. Non-exportability and scope do not stop **signing/decryption oracles** when a workload holds operation rights without business approvals.

### Select the Java provider deliberately too

`Cipher.getInstance("AES/GCM/NoPadding")` picks providers by configured priority and may run in software. Never assume execution ran inside an HSM merely because a key ID contains "hsm." Verify provider, key handle, token, supported mechanisms, and actual logs.

## 17. Key generation: build the right key from day one

Once keys have been misused and persisted with data, "changing purpose" or "renaming aliases" cannot erase historical exposure. **Creating proper keys upfront** is the strongest defense.

### Recommended process

1. Define **purpose**, data/protocol, owner, tenant, environment, and risk tier.
2. Select **algorithm/key spec/key size** matching that purpose.
3. Pick **generation model**: independent CSPRNG, KMS/HSM-generated, or standard KDF-derived.
4. Verify **entropy/DRBG source**; never use timestamps, PIDs, or `java.util.Random` for secrets.
5. Attach **key usage/allowed operations**, IAM/PKCS#11 attributes, and export policies.
6. Stage key in **pre-activation**; run wrong-purpose and wrong-principal negative tests before production.
7. Record **key ID/version, origin, purpose, parent key (if KDF-derived), and cryptoperiod** in inventory.
8. Establish **rotation/backup/DR/destruction runbooks** before handing keys to workloads.
9. Guarantee raw keys and secret seeds are never logged.
10. Approve **activation** before allowing production new-use.

### Never seed DRBGs with predictable values

Properly configured `SecureRandom` with a vetted provider beats custom pseudo-random generators or `System.currentTimeMillis()` seeding.

Across **VM/container snapshots, forks, or restores**, evaluate RNG state repetition risks and runtime reseed/clone safety. Never patch weak entropy by mixing in timestamps.

### Two key IDs do not prove two independent keys

A system generating `data-key-v1` and `mac-key-v1` by hashing a fixed seed yields distinct bytes that remain predictable. **Security comes from proper generation/KDF sources**, not extra metadata rows.

## 18. Key inventory: turning purpose into auditable governance data

Catching cross-purpose reuse requires an inventory tracking **relationships among keys, materials, workflows, and usage sites**.

### Illustrative schema

~~~yaml
# Sample metadata; contains zero raw key material.
keys:
  - keyId: "billing-dek-v2"
    materialVersion: "v2"
    purpose: "INVOICE_DATA_ENCRYPTION"
    algorithm: "AES-256-GCM"
    tenantScope: "tenant-a"
    environment: "production"
    origin: "KMS_GENERATED"
    generationModel: "INDEPENDENT_RANDOM"
    parentKeyId: null
    approvedOperations: ["Encrypt", "Decrypt"]
    disallowedPurposes: ["HMAC", "SIGNING", "KEY_WRAPPING"]
    owner: "billing-data-owner"
    custodian: "platform-key-team"
    lifecycleState: "ACTIVE"

  - keyId: "billing-webhook-hmac-v2"
    materialVersion: "v2"
    purpose: "WEBHOOK_AUTHENTICATION"
    algorithm: "HMAC-SHA-256"
    tenantScope: "partner-a"
    environment: "production"
    origin: "KMS_GENERATED"
    generationModel: "INDEPENDENT_RANDOM"
    parentKeyId: null
    approvedOperations: ["GenerateMac", "VerifyMac"]
    disallowedPurposes: ["DATA_ENCRYPTION", "KEY_WRAPPING"]
    owner: "billing-integration-owner"
    custodian: "platform-key-team"
    lifecycleState: "ACTIVE"

  - keyId: "billing-master-v2"
    materialVersion: "v2"
    purpose: "APPROVED_KDF_PARENT"
    algorithm: "HKDF-SHA-256-compatible-input"
    environment: "production"
    origin: "HSM_GENERATED"
    approvedOperations: ["DeriveApprovedSubkey"]
    lifecycleState: "ACTIVE"
~~~

**Never store raw DEKs, HMAC secrets, private scalars, PRKs, or masters in inventory.** Protect metadata itself from unauthorized edits.

### Relationships to track

- **Parent–child lineage** for derived keys.
- **KEK–wrapped DEK** dependencies.
- **Key–ciphertext/data scope** dependencies.
- **Signing private key–public verification material/certificate** links.
- **Key version–alias/current routing** mappings.
- **Origin/generated/imported/restored** history.
- **Workload principals** granted operations.
- **Backup/replica locations** and retention.

### Detecting key reuse violations

Look beyond **key names** to detect:

- Identical raw secrets configured under two algorithms.
- Keys invoked by services outside their declared purpose.
- Two aliases pointing to identical provider key material.
- Workloads acquiring grants missing from inventory.
- Overlapping or uncanonically encoded KDF derivation contexts.
- Deactivated keys continuing to appear in new-use operations.
- Dev/staging pointing to production key IDs.

## 19. Authorization by operation, purpose, and data scope

Having `purpose` in YAML is insufficient; enforcement must evaluate **principal + key ID/version + operation + scope + state**.

### Example permission matrix

| Principal | Invoice DEK | Wrap KEK | Webhook HMAC | Signing key |
| --- | --- | --- | --- | --- |
| **Billing writer** | Encrypt in authorized tenant | Wrap/GDK per architecture | Deny | Deny |
| **Billing reader** | Decrypt after data authz | Unwrap per permission | Deny | Deny |
| **Webhook service** | Deny | Deny | GenerateMac in partner scope | Deny |
| **Invoice signer** | Deny | Deny | Deny | Sign approved digests |
| **Key custodian** | Lifecycle admin per approval | Rotate/backup per policy | Provision per policy | Key admin, no self-signing |
| **Auditor** | Metadata/logs only | Metadata/logs only | Metadata/logs only | Metadata/logs only |

**Note:** When a DEK sits in the JVM running AES-GCM locally, "denying Decrypt" at KMS **may not block offline local decryption with an already-issued raw DEK**. Identify the true trust boundary.

### Checks prior to every operation

~~~text
ALLOW if and only if:
    principal is authenticated
    AND operation belongs to key policy
    AND key purpose matches request purpose
    AND tenant/environment/data scope are valid
    AND key lifecycle permits operation at this time
    AND required business approval is verified
    AND key/provider are neither suspended nor compromised
~~~

- For `Sign`, verify **exact content digest/manifest and approval** when required.
- For `Decrypt`, verify **data ownership, record scope, and purpose**.
- For `Derive`, restrict allowed contexts/tenants/roles.
- For `Wrap/Unwrap`, verify **exact KEK and key lineage**.

Never treat a **user-supplied purpose** as authorization; derive context from trusted routes, identities, and resource metadata.

## 20. Separation of duties and dual control

**Separation of duties (SoD)** stops one individual or service from **authoring policies, self-approving, using keys, and deleting logs**.

### Typical roles

| Role | Responsibilities | Privileges withheld |
| --- | --- | --- |
| **Key owner** | Approves purpose, cryptoperiod, risk acceptance | Raw secrets, unrestricted Decrypt/Sign |
| **Key custodian** | Generates, stores, rotates, backs up keys per process | Reading business data arbitrarily |
| **Key user/workload** | Calls operations matching purpose | Policy edits, export, rotation, destruction |
| **Security approver** | Reviews algorithms, key separation, IAM | Unilateral policy execution |
| **Auditor** | Audits key usage and evidence | Altering or deleting logs |
| **Incident responder** | Isolates, investigates, recovers | Continuing compromised key use unreviewed |

### When is dual control appropriate?

Two-person approval is impractical for every AES-GCM encryption. Dual control fits better for:

- Generating or restoring **root KEKs, CA keys, recovery secrets**.
- Altering policies to let a key serve new purposes/operations.
- **Exporting raw private keys/KEKs** or importing sensitive keys.
- Opening out-of-band `Decrypt` or `Sign` capabilities.
- Destroying keys irreversibly rendering data unreadable.
- Executing high-risk break-glass or key ceremonies.

**Dual control, split knowledge, and M-of-N are distinct concepts.** Enforce them via real cryptographic/workflow mechanisms, not two clicks from two accounts controlled by the same person.

## 21. Key lifecycle and key-purpose compatibility

Key purpose must be honored in every state, not only while ACTIVE.

| State/phase | Usage principle |
| --- | --- |
| **Pre-activation** | Block production new-use; verify purpose/usage/IAM |
| **Active** | Permit only operations matching purpose and cryptoperiod |
| **Suspended** | Block operations per policy; handle cached plaintext keys |
| **Deactivated** | Stop new-use; optionally allow **legacy decrypt/verify** per retention |
| **Compromised** | Isolate, replace material, assess every purpose ever served |
| **Destroyed** | Only after clearing data, backups, and retention |
| **Rotation** | Generate fresh material, cut over writers, preserve legacy readers in scope |

### A v1 key serving multiple purposes makes rotation brittle

When one secret covers both **webhook MACs** and **database encryption**, rotating it for a webhook incident can break readers decrypting old records.

Separating material upfront lets you:

- Rotate the **webhook HMAC key** without touching data ciphertexts.
- Rotate a **DEK** and re-encrypt records when needed.
- Rotate a **KEK** and rewrap DEKs when replacing only the wrapper.
- Rotate a **signing key** and distribute fresh public verification keys/certificates.

### Rewrap is not re-encrypt

If a raw **DEK** leaks, rewrapping **that same DEK** under a new KEK **does not restore confidentiality**. Adversaries holding the DEK still decrypt old ciphertexts. Plan **DEK replacement, data re-encryption, and historical copy assessment**.

If a **KEK** leaks, identify which wrapped DEKs could have been unwrapped rather than guessing safety before investigation.

### Key versions must reflect real material

Renaming an alias from `key-v1` to `key-v2` while pointing to identical key material **is not cryptographic rotation**. Verify origin, material version, and behavior through the provider.

## 22. Auditing and detecting cross-purpose key use

**Auditing** must answer: **which principal used which key for which operation and purpose, with what decision and outcome?**

### Sample event

~~~yaml
schemaVersion: "1"
eventType: "KEY_USE_DECISION"
requestId: "req-2030-0021"
occurredAtUtc: "2030-05-12T11:20:00Z"
actor: "webhook-service-prod"
resource:
  keyId: "billing-dek-v2"
  keyVersion: "v2"
  registeredPurpose: "INVOICE_DATA_ENCRYPTION"
requested:
  operation: "GenerateMac"
  purpose: "WEBHOOK_AUTHENTICATION"
  tenantScope: "partner-a"
authorization:
  decision: "DENY"
  reasonCode: "WRONG_KEY_PURPOSE"
  policyRevision: "policy-v19"
execution:
  providerOperationInvoked: false
  outcome: "NOT_EXECUTED"
auditCorrelationId: "corr-9a11"
~~~

This is an **illustrative schema**, not a universal KMS/HSM log format. Never store **raw key bytes, HSM PINs, plaintext, sensitive request bodies, or access tokens** in events.

### Signals worth monitoring

- A `DATA_ENCRYPTION` key unexpectedly invoked in `GenerateMac`/`Sign`/`Wrap`.
- Keys accessed from **staging** against production resources.
- Workloads querying **other tenants** or unapproved data scopes.
- `CreateGrant`/`ChangePolicy` immediately preceding anomalous `Decrypt` calls.
- Aliases repointed to key material of a different purpose.
- Private signing keys called via endpoints **lacking digest approval**.
- DEKs exported or appearing in logs/secret managers outside protected boundaries.
- Deactivated keys producing **new ciphertexts or signatures**.
- KDF contexts missing purpose tags or colliding across subkeys.

### Never confuse provider success with business authorization

An HSM can validly `Sign` a client-supplied digest that **represents an unapproved artifact**. Combine **application audits, IAM/control-plane audits, and KMS/HSM operation audits** to verify true purpose alignment.

### Blind spots of cached raw DEKs

A cached **plaintext DEK** can execute thousands of local operations **without emitting new KMS events**. Zero `Unwrap` calls today does not mean zero local decryptions.

Audit **business data access, cache policies, and application-level key usage** without recording secrets.

## 23. Testing against cross-purpose key reuse

Generating 100 keys and checking their bytes differ proves nothing by itself. You need **key provenance, policies, integration tests, and threat modeling**.

### Negative tests

~~~text
1) service = webhook-sender
   request = GenerateMac(keyId = billing-dek-v2)
   expected = DENY (wrong key purpose)

2) service = billing-writer
   request = Decrypt(keyId = billing-dek-v2)
   expected = DENY at provider/service boundary

3) service = invoice-signer
   request = Sign(keyId = invoice-ecdh-key-v1)
   expected = DENY (wrong algorithm/purpose/usage)

4) service = staging-app
   request = Encrypt(keyId = production-dek-v2)
   expected = DENY (environment mismatch)

5) service = tenant-a-worker
   request = DeriveSubkey(master, info = tenant-b-domain)
   expected = DENY (cross-tenant derivation)

6) service = billing-service
   request = CreateGrant(Decrypt -> itself)
   expected = DENY (self-escalation)

7) service = old-writer
   request = Encrypt(keyId = deactivated-dek-v1)
   expected = DENY (no new-use)

8) service = reviewer
   request = ExportRawKey(keyId = root-kek)
   expected = DENY (custody/export policy)
~~~

### Integrity and data-correctness tests

- **GCM nonce strategy:** test uniqueness across multi-node, restarts, and restores—never deliberately collide production nonces.
- **AAD mismatch:** altering tenant, record, or key version must fail decrypt authentication.
- **Wrong DEK:** wrong keys fail cleanly without "try every key" loops.
- **Signing key switch:** artifacts signed by a new key version verify against matching new public keys/certificates.
- **KDF vectors:** validate HKDF against standard RFC test vectors rather than just checking two outputs differ.
- **Key lifecycle:** suspended/compromised keys are blocked at the provider, not just in mocks.
- **Backup restore:** legacy data decrypts/verifies within allowed bounds post-rotation.

### Operational boundary tests

- Can any principal call **provider APIs directly** to bypass app policies?
- Can an admin alter key policies, use a secret, and erase logs?
- Do plaintext DEKs appear in CI logs, env vars, backups, or crash dumps?
- Does key inventory capture KDF parent/child and wrapped DEK/KEK dependencies?
- Can incident responders enumerate everywhere identical key material was imported?

**Integration tests at actual boundaries prove enforcement.** Unit-testing `if (purpose != ...)` checks local logic only.

## 24. Case study: Billing using one secret for AES and webhook HMAC

### Context

Billing v1 reads `BILLING_MASTER_SECRET` from an environment variable and passes identical bytes to:

~~~text
new SecretKeySpec(secret, "AES")         -> encrypted invoices
new SecretKeySpec(secret, "HmacSHA256")  -> partner webhook MAC
~~~

Because partners verify webhooks, the team sent the secret over a provisioning channel. Later, a partner reports credential compromise.

### Risk assessment

1. **The shared raw secret was handed** to an external partner.
2. An attacker holding that secret can forge MACs and potentially decrypt stored invoices if they capture ciphertexts.
3. Updating the webhook config key while **keeping the same DEK** leaves historical data exposed.
4. Swapping raw keys abruptly in one step breaks readers decrypting older ciphertexts.
5. KMS/HSM cannot protect an externally shared raw secret simply by switching aliases.

### Improved design

| Purpose | New key | Custody and permissions |
| --- | --- | --- |
| Invoice data | `invoice-dek-v2` AES-GCM | Independent DEK, scoped per tenant/data |
| DEK wrapping | `billing-kek-v2` | KMS/HSM, restricted Wrap/Unwrap |
| Partner webhook MAC | `partner-a-hmac-v2` | Partner-specific secret, scheduled rotation |
| Invoice signature | `invoice-signing-v2` | HSM private signing key where needed |
| Key agreement | `partner-agreement-v2` | Dedicated key pair per AKE protocol |

### Migration process

1. **Inventory:** locate all datasets and services using `BILLING_MASTER_SECRET`.
2. **Incident scope:** identify potentially exposed ciphertexts and webhook messages.
3. **Generate:** provision **separate DEKs, KEKs, HMAC keys, and signing keys** from trusted sources.
4. **Deploy readers:** support both old and new key versions for controlled legacy decryption.
5. **Cut over writers:** write new data with DEK v2, new webhooks with HMAC v2.
6. **Re-encrypt** affected data because the old raw DEK leaked, ensuring proper nonces/AAD/metadata/versioning.
7. **Revoke old secret** and handle backups/caches per retention and incident policy.
8. **Audit:** verify zero new-use on the old key and zero cross-use of HMAC keys as DEKs.

### Do not claim too much

**Re-encrypting today does not erase ciphertexts or raw keys an adversary already copied.** Assess historical data exposure and notification obligations from the earliest possible compromise time.

## 25. Case study: sharing one RSA key pair for decryption and JWT signing

An identity service uses **the same RSA private key** to decrypt incoming secrets and sign access tokens, mixing **key transport/decryption** with **token-signing trust**.

### Problems

- Decryption and signing endpoints expose two attack surfaces onto **the same private key**.
- Compromising or abusing decryption rights can threaten the signing domain and vice versa depending on protocol/implementation.
- Rotating the token signing key disrupts prior encrypted transport payloads.
- KMS key usage/IAM cannot cleanly separate the two functions on one key.
- Logs/approvals cannot distinguish operations cleanly by cryptographic purpose.

### New design

~~~text
rsa-transport-key-v2:
    purpose = DATA_KEY_TRANSPORT
    operation = RSA-OAEP decrypt or equivalent KEM flow

jwt-signing-key-v2:
    purpose = TOKEN_SIGNING
    operation = RSA-PSS / approved signing algorithm
    verifier = JWKS/certificate via trust channel
~~~

Where protocols permit, use **hybrid public-key encryption/HPKE** for secret transport and a **dedicated signing key** for JWTs.

### Cutover

- Update senders/recipients before retiring the old transport key.
- Publish **new JWKS/public verification keys** before issuing JWTs signed with v2.
- Retain old public verification keys long enough for valid tokens/signatures per retention.
- Halt new decrypts/signs on the old key per policy without destroying it before dependencies clear.
- Validate `alg`, `kid`, trust, and authorization without letting clients choose algorithms freely.

**Separating key pairs does not replace certificate/JWKS checks or business authorization.**

## 26. Case study: faulty HKDF labels causing subkey collisions

A key schedule computes:

~~~text
K_a = HKDF-Expand(PRK, info = app || role || purpose, L=32)
K_b = HKDF-Expand(PRK, info = app || role || purpose, L=32)
~~~

Variable-length string fields are concatenated directly with no delimiter or length prefix, allowing distinct tuples to yield identical `info`.

### Consequences

- Distinct purposes/tenants can **receive the exact same subkey** when context bytes collide.
- Parsing bugs can let an API derive keys for the wrong role.
- Unit tests with ordinary labels often miss boundary collisions.
- Compromising the master exposes all subkeys derived beneath it.

### Remediation

1. Define a **canonical context schema** carrying domain tag, version, purpose, tenant, and role.
2. Length-prefix every field or use unambiguous standard encoding.
3. Fix **approved contexts** for critical purposes; never accept arbitrary `info` from requests.
4. Test cross-purpose collisions with boundary inputs.
5. Validate the KDF implementation against **RFC 5869 test vectors**.
6. Track **master→subkey lineage** in inventory without storing raw material.
7. If subkeys already collided across purposes, deploy a clean key schedule and migrate data/protocols rather than merely updating display labels.

## 27. Common mistakes and preventions

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing 32 raw bytes between AES and HMAC | Compromising one compromises the other | Separate keys or proper domain-separated HKDF |
| Using a DEK directly to wrap other keys | Mixes data plane and key hierarchy | Dedicated KEK, standard key wrapping |
| Reusing one RSA key pair for OAEP and PSS arbitrarily | Raises cross-protocol/key-usage risks | Separate transport/decryption and signing pairs |
| Reusing one EC key for ECDSA and ECDH arbitrarily | Mixes signing and agreement protocols | Separate pairs and standard AKE |
| Converting Ed25519 private keys to X25519 manually | Breaks assumptions / implementation hazards | Dedicated keys per protocol |
| Treating two aliases as independent material | May share underlying bytes | Check key provenance and material versions |
| Using a production key in staging | Shared trust boundary | Separate keys per environment |
| Sharing one HMAC secret across all partners | One partner leak hits everyone | Per-partner versioned secrets |
| Sharing one raw DEK across isolated tenants | Wide blast radius | Granular keys per tenant/object |
| Homegrown `SHA-256(master || label)` KDF | Weak KDF/domain-separation flaws | Standard HKDF/KDF, approved labels |
| Treating HKDF subkeys as completely independent | Master leak compromises all children | Protect master, inventory lineage |
| Non-canonical KDF `info` concatenation | Unintended context collisions | Length-prefixed/versioned encoding |
| Letting clients pick derivation purpose/tenant | Cross-tenant/cross-purpose misuse | Authorize prior to derive |
| Fixed or repeated AES-GCM nonces | Breaks confidentiality/integrity | Nonce uniqueness and usage limits |
| Generating keys from timestamps/PID/`Random` | Guessable secrets | Standard CSPRNG/DRBG |
| Assuming `CKA_ENCRYPT` protects exported keys | Attributes don't apply outside token | Non-exportability, custody |
| Assuming KMS `ENCRYPT_DECRYPT` grants all ops | Misreads authorization model | IAM per principal/action/resource |
| Claiming raw-DEK writer cannot decrypt | Can decrypt offline | Proper architectural boundary |
| Key owner self-approving and using keys unaudited | Broken SoD | Dual control/PAM and independent auditing |
| Unit-testing policy without testing provider | Provider API bypasses missed | Integration negative tests |
| New alias over unchanged raw material | No actual rotation | Generate fresh key and verify versions |
| Rewrapping exposed DEK and declaring safety | Adversary still decrypts ciphertexts | Replace DEK, re-encrypt, incident response |
| Deleting old KEK/DEK while archives remain | Unrecoverable data | Dependency inventory and restore drills |
| Omitting KDF parent/child lineage | Cannot scope master compromises | Inventory lineage and cryptoperiods |
| Printing raw keys to verify uniqueness | Leaks secrets into logs/SIEM | Log IDs and provenance only |
| Inferring RNG security from two differing outputs | Testing never proves security | Evaluate providers, entropy, standards |
| Using HMAC tags instead of digital signatures | Lacks public verification/non-repudiation | Pick primitive matching requirements |
| Running ECDH without peer authentication | MITM | Authenticated key exchange |
| Keeping a secret forever due to wide dependencies | Growing blast radius and rotation debt | Separate purposes and plan migrations |

## 28. Production checklist — Avoiding cross-purpose key reuse

### Design and key generation

1. **Clear purpose:** does every key define its purpose, algorithm, protocol, dataset, and owner?
2. **Granularity:** does key scope per service/tenant/partner/object match blast-radius goals?
3. **Material separation:** are raw bytes never copied across AES, HMAC, KEK, signing, and agreement?
4. **Environments:** are production keys completely separate from test/staging?
5. **Algorithms:** are key length, mode, curve, signature, and wrapping schemes approved?
6. **Entropy:** does generation use CSPRNG/DRBG/KMS/HSM with seed/snapshot safety?
7. **KDFs:** when deriving subkeys from a master, are standard HKDF/KDF, canonical contexts, purpose labels, and lineage tracked?
8. **Master compromise:** do runbooks trace all descendants without falsely claiming absolute subkey independence?
9. **Asymmetric roles:** are encryption, signing, and agreement key pairs separated by purpose?
10. **Pre-activation:** are new keys held out of production until policy and tests pass?

### Authorization and operations

11. **Key usage:** do KMS/HSM/PKCS#11 allow only exact operations and attributes?
12. **IAM:** are principals authenticated and granted least privilege by key ID/version/operation?
13. **Tenant/business scope:** are users blocked from picking arbitrary tenants/purposes to escalate access?
14. **Indirect paths:** are `CreateGrant`, policy edits, secret exports, backups, and decryption oracles controlled?
15. **Raw key handling:** are plaintext DEKs kept out of logs and external boundaries?
16. **DEK/KEK separation:** do encryption and wrapping use distinct material and permissions?
17. **GCM nonces:** are nonces unique per key with usage caps and multi-node/restart plans?
18. **AAD/tags:** is context canonical, and do readers verify authentication tags before trusting plaintext?
19. **HMAC protocols:** are secrets per-partner with anti-replay and rotation?
20. **Signing:** does `Sign` run only on digests/manifests from approved workflows?
21. **Agreement:** do ECDH/X25519 enforce peer authentication and standard KDF/key schedules?
22. **Dual control:** do high-risk purpose/grant edits, exports, recoveries, and destructions require independent approval?
23. **Inventory:** are provenance, material versions, parent-child links, KEK–DEK maps, and data dependencies recorded?
24. **Audit:** are actor, key ID/version, registered/requested purpose, action, allow/deny, outcome, and policy revision logged without secrets?

### Rotation, testing, and incident response

25. **Cryptoperiods:** are key states and deadlines for new-use vs. legacy use enforced?
26. **Rotation:** is fresh material generated with reader-first/writer cutover and zero out-of-policy legacy use?
27. **Rewrap vs. re-encrypt:** do teams understand which key changed and what leaked raw DEKs require?
28. **Backup/DR:** do restore drills verify which archives/replicas still rely on old keys?
29. **Negative tests:** are wrong purpose, tenant, env, principal, operation, and lifecycle denied by the provider?
30. **KDF tests:** are standard test vectors and context collision/encoding tests executed?
31. **Compromise scope:** when a key leaks, can you identify **every purpose and dataset** that ever used that material?
32. **Post-incident:** are plans ready to retire misused keys, migrate data/trust, revoke grants, fix generation sources, and audit?
33. **Monitoring:** do alerts detect keys used out of purpose, across protocols, or while deactivated?
34. **Success criteria:** is there evidence the system **shares zero raw material outside approved exceptions**?

### Remember

**Avoiding cross-purpose key reuse** means **never reusing the same cryptographic material across distinct protocols, algorithms, roles, tenants, or trust domains**. A single key can serve repeatedly **within its approved purpose** when algorithm rules, cryptoperiods, and key usage hold—such as AES-GCM protecting many records with **unique nonces per key**, or one signing key pair signing many authorized documents.

Protect systems by generating **dedicated DEK, KEK, HMAC, signing, and agreement keys** where needed, or deriving **domain-separated subkeys** via standard KDFs inside a vetted hierarchy. **Subkeys sharing a master are not absolutely independent**: master leaks can expose the entire tree. **Different key IDs/aliases, Java classes, or algorithm labels do not prove material separation.** Real assurance comes from **key provenance, KMS/HSM key usage, least-privilege IAM, independent approvals, raw-key custody, key inventory, and auditing**.

When improper key reuse is uncovered, never just rename things or tweak policies. **Trace everywhere the material appeared, which dependent keys and datasets/signatures/protocols were affected, then provision fresh keys and migrate each purpose cleanly.** That transforms key separation into a **verifiable blast-radius control across the entire key lifecycle**.
