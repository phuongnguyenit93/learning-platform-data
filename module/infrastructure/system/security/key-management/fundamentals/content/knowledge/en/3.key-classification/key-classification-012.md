# Static Key

## 1. What Is a Static Key?

A **static key** is a cryptographic key whose **key material is retained and reused across multiple operations, messages, or sessions**, rather than generated fresh for each short-lived session. In key agreement protocol terminology, a **static key pair** generally refers to a public/private key pair whose lifetime spans more than a single handshake; that key pair may authenticate identity or participate in establishing shared secrets per protocol rules.

Examples:

- A service holds a private key used to **sign many transactions**; other systems verify signatures with the corresponding public key.
- An application uses a KMS-managed **AES key** to encrypt many objects over a time period; each encryption still requires an algorithm-compliant nonce/IV.
- Two systems share a **pre-shared key (PSK)** persisting across many connections to authenticate or feed session key derivation.
- A **Key Encryption Key (KEK)** inside a KMS protects many **Data Encryption Keys (DEKs)** under its own rotation schedule.

In the **Key Classification** chapter of module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, the *static* classification primarily describes **key lifetime and reuse pattern**. It does not itself indicate whether the key is symmetric or asymmetric, its bit length, whether it is exportable, or which algorithm it uses.

> **Do not equate "static key" with "hard-coded key."** A static key can be randomly generated, stored inside an HSM/KMS, strictly access-controlled, and rotated per policy. A hard-coded key is embedded statically in source code or build artifacts; that is a **risky key management practice**, not the definition of a static key.

## 2. How Does a Static Key Differ from an Ephemeral Key?

An **ephemeral key** is generated for a single session, handshake, object, or brief scope and discarded once no longer needed. The boundary of "one session" depends on the protocol: there is no rule that every ephemeral key lasts only a few seconds or that every static key lasts multiple years.

| Criterion | Static Key | Ephemeral Key |
|---|---|---|
| Lifetime | Usually spans multiple transactions/sessions | Usually within one session or brief scope |
| Reuse | Reusable per design and policy | Typically never reused outside its defined scope |
| Typical examples | Digital signature private key, server identity key, KEK, long-term PSK | (EC)DHE key pair for one handshake, freshly generated session key |
| Management | Key ID/version, storage, access control, rotation, and revocation | Proper generation, usage caps, and prompt secret erasure |
| Impact if compromised | Can impact multiple transactions/sessions or long-lived data | Usually bounded to the scope protected by that ephemeral key, depending on protocol |
| Protocol dependence | Yes; how static keys are used determines security | Yes; merely naming a key "ephemeral" does not guarantee forward secrecy |

For example, a server's **static private key** used to *authenticate* a TLS session coexists with **ephemeral (EC)DHE keys** used to *establish* session keys. When a protocol is designed properly, later compromise of the static signing key **does not automatically expose** past sessions protected by (EC)DHE, assuming session secrets and ephemeral keys were protected/erased. Conversely, if a system uses **the same static symmetric key directly** to encrypt traffic across many sessions and that key leaks, previously captured ciphertexts become decryptable.

Distinguish further:

- **Key lifetime:** how long the key exists or is retained for use.
- **Cryptoperiod:** the authorized time span during which a key may be used for specific purposes; creation of new ciphertexts can be separated from reading legacy data.
- **Session key:** key dedicated to protecting one session; typically short-lived, though the word "session" does not itself prove random generation or forward secrecy.
- **Rotated key:** new key/version brought into service. A rotated static key remains a static key across each version's usage window.

## 3. Common Types of Static Keys

| Type | Role | Critical Protection Measures |
|---|---|---|
| **Static symmetric key** | Encrypts/decrypts via symmetric ciphers such as AES-GCM | Cap data volume and lifetime; manage nonces, key copies, and data scope |
| **Static private signing key** | Creates long-term digital signatures for a service/org | Block unauthorized export; restrict `Sign` access; revoke trust upon leak |
| **Static public/private identity key** | Binds identity to an entity via certificates or trust stores | Authenticate public key; protect private key; maintain certificate lifecycle |
| **Static key-agreement key** | Participates in key agreement across multiple sessions where permitted | Assess private-key compromise impact and how protocol provides forward secrecy |
| **Static PSK** | Shared secret between parties for authentication/key establishment | Provision securely, separate trust domains, rotate PSKs per party, control sharing |
| **Long-lived KEK** | Wraps or protects many DEKs in envelope encryption | KMS/HSM, wrap/unwrap policies, rotation, rewrap, and auditing |
| **Long-lived DEK** | Encrypts a dataset over time | Data-concentration risk; needs isolation strategy and re-encryption on DEK rotation |

### 3.1. Symmetric Static Keys

The same key may participate in many encryption operations. That **is not inherently wrong**: encryption modes are designed to use one key across multiple messages within defined limits. However, **auxiliary inputs, usage caps, and protection policies** determine whether reuse stays safe.

For example, with **AES-GCM**, when using the same key across many messages, every encryption must have a **unique nonce within that key's scope**. Reusing a nonce with the same key can break both confidentiality and authenticity. Nonces need not be secret, **yet cannot be arbitrarily fixed** merely because the key is static.

### 3.2. Asymmetric Static Keys

A static key pair typically has a **protected private key** and an **authenticated distributed public key**. Static private keys can sign or perform key agreement per specific protocols. Never assume every private key supports both signing and decryption: **Ed25519** is a signature scheme, **X25519** is a key exchange scheme, and **RSA-PSS / RSA-OAEP** serve distinct purposes.

A public key may be bound to a subject via a certificate. Mathematically verifying a signature with a public key **is insufficient** unless the recipient confirms it belongs to the expected trusted identity.

### 3.3. Static KEKs and DEKs in Envelope Encryption

When multi-object data is encrypted with separate DEKs, a KMS may keep a KEK relatively long-lived and use it to protect those DEKs. The KEK is a static key across many operations, while DEKs can be short- or long-lived per policy.

In a common design, **plaintext DEKs stay in application memory only while needed**; the system stores encrypted DEKs alongside data ciphertexts. When rotating the KEK, encrypted DEKs can be **rewrapped** without necessarily re-encrypting the data plaintext, if mechanism and permissions permit. When rotating the **DEK itself**, corresponding data usually must be re-encrypted.

## 4. Static Keys in Key Establishment Protocols and Forward Secrecy

**Forward secrecy** (in communication sessions) protects past session keys from being exposed solely because a **long-term key** is compromised later, under the protocol's security assumptions. Static keys **do not necessarily** preclude forward secrecy, just as ephemeral keys **do not automatically** guarantee forward secrecy if integrated improperly.

Consider three conceptual models:

| Model | Idea | Properties / Risks |
|---|---|---|
| **Using one static key directly as the session encryption key** | Multiple sessions encrypt directly under the same long-term secret | Future key compromise can expose recorded past sessions |
| **Static-static DH** | Both sides use long-term agreement keys, producing identical inputs repeatedly | Without changing shared secrets or extra protection, compromises many sessions if a long-term key leaks |
| **(EC)DHE with ephemeral keys authenticated by a static signing key** | Session secrets derive from ephemeral keys; static signing key authenticates the handshake | Can achieve forward secrecy against later compromise of the long-term authentication key if protocol conditions hold |

~~~mermaid
flowchart TD
    A["Static key: authenticates identity"] --> C["Authenticated handshake"]
    B["Ephemeral key pair: exchanges session secret"] --> C
    C --> D["KDF derives session keys"]
    D --> E["Encrypt session traffic"]
    F["End of session"] --> G["Erase ephemeral / session secrets per system capability"]
~~~

This diagram illustrates **one class of protocols combining static and ephemeral keys**, not a claim that every protocol uses this exact sequence or mechanism. **Transcript authentication, tamper resistance, proper entropy, and never misusing ephemeral secrets** are essential to prevent man-in-the-middle attacks and session degradation.

**TLS example:** In modern TLS configurations using (EC)DHE, the long-term private key bound to the server certificate generally **signs/authenticates the handshake**, while session encryption secrets derive from ephemeral key exchange. Hence when evaluating a static key, ask: **does it authenticate identity or directly derive/act as the data encryption key?**

## 5. Benefits and Trade-offs of Using Static Keys

Static keys are useful because systems often need a stable cryptographic identity or a key that can be referenced across many transactions.

**Benefits:**

- **Stable identity:** peers know the service's public key or certificate to verify many signatures.
- **Centralized management:** KMS/HSM stores key versions, enforces IAM policies, and generates usage logs.
- **Lower distribution overhead:** avoids sending a new secret for every operation, especially with envelope encryption.
- **Historical decryption support:** older keys/versions can be retained per policy to read valid legacy data.

**Trade-offs:**

- **Large blast radius:** one key covering too many tenants, objects, or environments becomes a single point of massive failure.
- **Long exposure window:** long-lived keys face more opportunities for unauthorized access, misdirected backups, or log leaks.
- **Hard to revoke completely:** key material copies that left an HSM/KMS cannot be remotely revoked via a status flag.
- **Harder transitions:** data, certificates, verifiers, or clients may still rely on older versions.
- **Reuse pitfalls:** such as reusing AES-GCM nonces under the same static key.

Therefore, deciding on a static key should weigh **purpose**, **cryptoperiod**, **data scope**, **rotatability**, **revocation mechanisms**, and **damage upon compromise**.

## 6. Lifecycle of a Static Key

A static key must pass through the full key management lifecycle:

~~~mermaid
flowchart LR
    A["Generate / securely import key"] --> B["Provision & configure permissions"]
    B --> C["Store in KMS/HSM or proper store"]
    C --> D["Use, monitor, and audit"]
    D --> E["Create new version / rotate"]
    E --> F["Stop using old key for new operations"]
    F --> G["Revoke / disable per policy"]
    G --> H["Controlled retention / destroy"]
    E --> D
~~~

| Stage | Operational Questions for a Static Key |
|---|---|
| **Generation** | Was the key generated by a trusted CSPRNG or HSM? Do size and algorithm fit the purpose? |
| **Provisioning** | Were public keys/certificates, PSKs, or KMS permissions distributed over authenticated channels? |
| **Storage** | Where does the private/symmetric key reside? Is it exportable? Are there backup, cache, image, or log copies? |
| **Usage** | Which services can encrypt/decrypt/sign/verify/wrap/unwrap? Are tenant, environment, and operation counts bounded? |
| **Rotation** | Can a new version be introduced and dependencies migrated without downtime? How long is the old key needed for legacy reads? |
| **Revocation** | Upon key compromise, can KMS operations be blocked immediately and all verifiers updated? |
| **Destruction** | Before permanent deletion, have encrypted data, backups, and legal/retention mandates been resolved? |

### Cryptoperiod and Key Versions

A **cryptoperiod** is the specified interval for a given key usage; distinguish:

1. **Originator-use period:** window permitted for creating new ciphertexts or signatures.
2. **Recipient-use period:** window needing decryption/verification capability for older data or messages.

These two windows need not coincide. An old KEK/DEK can remain **solely to decrypt valid legacy data** during migration while blocked from encrypting new data. Exact state mechanics depend on the KMS and deployment policy.

No single fixed rotation cadence fits every static key. A certificate-backed signing key, a DEK-wrapping KEK, and a session key carry different constraints. Choose rotation intervals based on risk, automation, algorithm limits, and business needs.

## 7. Secure Design with Static Keys in KMS/HSM

A **Key Management Service (KMS)** offers APIs and policies for managing keys, lifecycles, audits, versions, and cryptographic operations. A **Hardware Security Module (HSM)** is a hardware device/environment designed to protect key material and perform cryptographic operations. A KMS may use an HSM underneath; not every KMS exposes identical policies or features.

Practical design measures:

1. **Generate in a trusted boundary:** prefer KMS/HSM or a suitable CSPRNG. Never take a hard-to-remember string, UUID, timestamp, or short password and treat it as a static AES key.
2. **Never hard-code secrets:** keep private keys, PSKs, and symmetric keys out of source code, Docker images, docs, and repositories. Have applications reference key IDs/aliases and obtain permissions via workload identity.
3. **Restrict key material export:** execute sign/decrypt/unwrap APIs inside KMS/HSM whenever possible; for plaintext DEKs required in-app to encrypt data, minimize memory residency and never log them.
4. **Enforce least privilege:** separate create, encrypt, decrypt, sign, rotate, disable, and delete permissions. Never give services needing only signing or decryption rights to delete keys or alter policies.
5. **Isolate scopes:** production/test environments, tenants, or sensitive data tiers need separate keys/permissions based on risk.
6. **Plan rotation before launch:** ciphertexts should carry key ID/version and required metadata alongside a migration path for legacy data.
7. **Audit:** log caller identity, operation, outcome, timestamp, key ID/version, and authorized context; avoid logging private keys, plaintext, or plaintext DEKs.
8. **Protect backups and recovery:** inventory replicas and regularly rehearse reading historical data across rotations. Never auto-delete keys while valid ciphertexts depend on them.
9. **Monitor for abuse:** alert on spikes in decrypt, sign, or unwrap calls, unexpected policy modifications, or calls from unanticipated identities/environments.

**Warning:** Keys inside an HSM can still suffer **operational abuse** if a principal holds overly broad sign/decrypt permissions or gets compromised. Making private keys non-exportable solves only part of the problem; IAM, authentication, auditing, and output controls remain mandatory.

## 8. Static Keys and Nonce/IV Reuse Risks

A severe mistake is confusing a static key with a **static IV/nonce**. In reality, they are separate entities.

With AES-GCM:

~~~text
encrypt(key = K, nonce = N1, plaintext = P1, aad = A1)
    -> ciphertext1 + tag1

encrypt(key = K, nonce = N2, plaintext = P2, aad = A2)
    -> ciphertext2 + tag2
~~~

`K` can be reused across its cryptoperiod, yet **N1 and N2 must differ under the same K**. Specifically:

- Never hardcode an all-zero nonce across encryptions.
- Never reset a nonce counter to 0 for the same key after a service restart.
- Never allow two independent instances to accidentally issue identical nonces under the same key.
- If generating random nonces, evaluate **collision probability and cap message counts**; a random 96-bit nonce is not an absolute guarantee at massive traffic scales.
- If using counters, ensure **unique allocation durable across restarts** and clean writer partitioning, or use a vetted design.
- When data needs protection against cross-tenant/cross-record swapping, include relevant metadata in **Additional Authenticated Data (AAD)** and verify it upon decryption.

Other encryption modes carry different requirements than GCM; adhere strictly to the algorithm specification and library used.

## 9. Java Example: One Static AES Key Across Multiple Records

This example uses the **Java Cryptography Architecture (JCA)** to illustrate one provisioned AES key encrypting two records, each with its own nonce. In real systems, `SecretKey` should come from a KMS-protected key/DEK management layer per policy; the example **does not** implement persistent key storage or provisioning workflows.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class StaticAesKeyExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_SIZE = 12;   // 96-bit nonce
    private static final int TAG_SIZE_BITS = 128;

    // Wraps a unique nonce and ciphertext containing the authentication tag.
    public record EncryptedRecord(byte[] nonce, byte[] ciphertextWithTag) {}

    public static EncryptedRecord encrypt(
            SecretKey staticKey, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_SIZE];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            staticKey,
            new GCMParameterSpec(TAG_SIZE_BITS, nonce)
        );
        cipher.updateAAD(aad);

        return new EncryptedRecord(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(
            SecretKey staticKey, EncryptedRecord record, byte[] aad)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            staticKey,
            new GCMParameterSpec(TAG_SIZE_BITS, record.nonce())
        );
        cipher.updateAAD(aad);

        // Wrong key, nonce, AAD, or ciphertext/tag causes authentication failure.
        return cipher.doFinal(record.ciphertextWithTag());
    }

    public static void demo(SecretKey keyFromManagedService)
            throws GeneralSecurityException {

        byte[] aad1 = "tenant=7;record=A".getBytes(StandardCharsets.UTF_8);
        byte[] aad2 = "tenant=7;record=B".getBytes(StandardCharsets.UTF_8);

        EncryptedRecord a = encrypt(
            keyFromManagedService,
            "Record A".getBytes(StandardCharsets.UTF_8),
            aad1
        );
        EncryptedRecord b = encrypt(
            keyFromManagedService,
            "Record B".getBytes(StandardCharsets.UTF_8),
            aad2
        );

        byte[] restoredA = decrypt(keyFromManagedService, a, aad1);
        byte[] restoredB = decrypt(keyFromManagedService, b, aad2);

        if (!Arrays.equals(restoredA, "Record A".getBytes(StandardCharsets.UTF_8))
                || !Arrays.equals(restoredB, "Record B".getBytes(StandardCharsets.UTF_8))) {
            throw new IllegalStateException("Data mismatch");
        }
    }
}
~~~

**Lessons from the example:**

- **Static key** here is the parameter `keyFromManagedService` reused across two encryption calls, **not** a hard-coded string.
- Both encryptions draw separate random nonces; short demos work cleanly this way. At large scale, design a strategy **guaranteeing nonce uniqueness and key usage caps** per GCM rules.
- Nonce, ciphertext, and tag can be persisted alongside the record; AAD must be reconstructed identically during decryption. Never store plaintext keys alongside ciphertext.
- In envelope encryption, applications usually hold **plaintext DEKs in memory** while processing; a KMS-resident KEK manages DEK protection.
- Applications must store **key ID/version** per object or group to identify which key decrypts during rotation. This snippet illustrates only the cipher operations, omitting metadata, persistence, KMS calls, and rotation handling.

**Technical note:** A Java `SecretKey` object does not itself guarantee secret material resides inside an HSM or can be scrubbed from the JVM; those guarantees depend on the provider, provisioning path, and system design.

## 10. Architecture Example: Static KEK and DEKs in a Multi-Tenant Document Store

A tenant-scoped document storage service can adopt **envelope encryption**:

~~~mermaid
flowchart TB
    C["Authenticated application"] -->|"Request wrap/unwrap"| K["KMS: KEK version v2"]
    C -->|"AES-GCM with DEK"| E["Ciphertext + nonce + tag"]
    K -->|"Wrap DEK"| W["Encrypted DEK"]
    E --> S["Document store"]
    W --> S
    M["Key ID/version + tenant + AAD"] --> S
~~~

Suppose **KEK v2** protects multiple DEKs and acts as a static key across an operational cycle. Each DEK can map to one object or data scope; applications must never treat a long-lived KEK as an excuse to share one DEK system-wide.

Each record needs enough information for reliable reading later:

~~~yaml
# Illustrative metadata, not a mandatory KMS format
tenantId: tenant-7
recordId: doc-402
keyId: kms-documents
keyVersion: v2
encryptedDataKey: "<base64 wrapped DEK>"
nonce: "<base64 AES-GCM nonce>"
ciphertextWithTag: "<base64 ciphertext and tag>"
algorithm: AES-256-GCM
~~~

**When rotating the KEK:** create v3 and shift new wrap calls to v3; rewrap encrypted DEKs per schedule; track which objects still reference v2; disable/destroy v2 only once no valid dependencies remain. **When a DEK leaks:** evaluate generating a new DEK and re-encrypting affected data; merely rewrapping a leaked DEK does not restore its secrecy.

**When a signing private key leaks:** DEK rewrapping logic does not apply here. Replace the signing key pair, revoke certificates or trust in the old public key, and update verifiers.

## 11. Compromised Static Key: Impact and Response Workflow

Because static keys are reused, damage scope must be mapped across **all operations and data that depended on that version**.

| Scenario | Possible Consequence | Required Action |
|---|---|---|
| Static AES DEK leaks alongside encrypted data | Previously copied ciphertexts can be decrypted | Stop using DEK, inventory data, generate new DEK, and re-encrypt within scope |
| Static private signing key leaks | Attackers can forge signatures; old verifiers still trust old public key | Revoke trust/certificates, rotate keys, and synchronize verifiers |
| Static PSK disclosed | Peer impersonation or session-key impact depending on protocol | Replace PSK, revoke affected identities, and assess past sessions/data |
| KEK in KMS intact, yet unwrap permission abused | Compromised account can retrieve DEKs and access plaintext | Revoke permissions, audit KMS calls, assess potentially exposed data |
| KEK material stolen and old encrypted DEKs captured | Rewrapping KEK cannot invalidate old copies already in attacker's hands | Evaluate DEK replacement/re-encryption and limit future exposure |

A response workflow includes:

1. **Identify** key ID/version, algorithm, usage, owner, and dependent systems.
2. **Isolate** abused principals or endpoints; disable/revoke in KMS/HSM/verifiers as needed.
3. **Generate replacement keys**, apply least privilege, cut over new operations to the new version.
4. **Migrate data and trust:** rewrap DEKs, re-encrypt data, replace certificates/public keys, or update token verification depending on key type.
5. **Check legacy dependencies:** backups, caches, offline clients, active sessions, and logs containing key material.
6. **Audit and destroy** per policy without destroying readability of legitimate data.

**Unavoidable limitation:** Revoking inside a KMS cannot erase copies of key material that already left the control boundary, nor make unauthorizedly read data secret again.

## 12. Common Mistakes and Prevention Principles

| Mistake | Why Dangerous? | Better Practice |
|---|---|---|
| Thinking static keys must be embedded in source code | Keys leak via Git, artifacts, logs, or images | Use KMS/HSM, proper secret stores, and reference key IDs |
| Using one static AES key across all tenants and purposes | Massive blast radius upon compromise | Separate keys and permissions by risk, environment, tenant, and app |
| Reusing a fixed nonce with a static AES-GCM key | Can break confidentiality and authenticity | Guarantee unique nonces per key across restarts and multiple instances |
| Using passwords directly as static encryption keys | Passwords are guessable; low entropy | Use CSPRNG or suitable password-based KDF if input is a password |
| Renaming a key alias while keeping the same key material post-incident | The actual key remains compromised | Generate new key material, migrate data/trust, and disable old copy |
| Using one static private key for every operation type | Violates purpose separation, widens abuse surface | Choose exact key type/algorithm and constrain key usage |
| Assuming static authentication keys preclude forward secrecy | Misjudges TLS/(EC)DHE protocols | Inspect how session keys are established and when ephemeral secrets are erased |
| Destroying a static key before migrating old ciphertexts | Loses ability to decrypt legitimate data | Maintain version metadata, rehearse migrations, and verify backups |
| Checking only key status without testing actual operations | External caches/permissions may still work | Test rejections at APIs and all relevant verifiers |
| Ignoring KMS audits and permission bounds | Compromised services can abuse decrypt/sign | Least-privilege IAM, separation of duties, anomaly alerts |

## 13. Choosing Between Static Keys and Ephemeral Keys

There is no rule that "static is always insecure" or "ephemeral is always better." Choose based on **cryptographic role**:

1. **Need stable identity, digital signatures, or certificate issuance?** Use protected static private/public keys with rotation/revocation workflows. Use ephemeral keys for sessions where supported by protocols.
2. **Need to encrypt large volumes of stored data?** Use scoped DEKs, KMS-backed KEKs, and envelope encryption. Each DEK/KEK's lifetime depends on scale and risk.
3. **Need to protect data in transit?** Use standardized protocols like TLS with proper session-key establishment; never build a custom static PSK + AES-GCM channel without protocol analysis.
4. **Need to limit damage if a long-term key leaks?** Separate static authentication from session keys where applicable, apply forward secrecy, narrow key scope, and rotate.
5. **Need to decrypt data years later?** Plan retention of keys/versions alongside access and recovery policies; never casually delete a key just because its originator-use window ended.

A trustworthy static key must have **a defined purpose, owner, key ID/version, cryptoperiod, access policy, storage location, usage caps, auditing, and replacement plan**.

## 14. Self-Check Questions

**Question 1.** Is a digital signature private key used for three months and then rotated still called a static key?

**Answer:** Yes. It is reused across multiple operations over a managed period. Static does not mean permanent or non-rotatable.

**Question 2.** Must a static AES-256-GCM key be paired with a fixed nonce?

**Answer:** No. Each GCM encryption under the same key must use a distinct nonce; repeating a fixed nonce is a severe security bug.

**Question 3.** If TLS uses a static certificate signing key, can past communication sessions definitely be decrypted if that private key leaks later?

**Answer:** No such conclusion follows. In handshakes using (EC)DHE with proper forward secrecy, later compromise of the long-term authentication key does not by itself expose old session keys. Check the exact protocol and whether session secrets leaked.

**Question 4.** Why can a KEK reused across many wrap operations still be secure?

**Answer:** Because the KEK can stay protected in a KMS/HSM under proper access policies and cryptoperiods. Security also depends on wrapping mode, DEK scope, auditing, rotation, and incident response—not lifetime alone.

**Question 5.** Can rewrapping DEKs under a new KEK completely remediate an already-compromised DEK?

**Answer:** No. Rewrapping only changes the DEK's wrapper; if the DEK leaked, you may need a fresh DEK and re-encryption of affected data.

**Question 6.** Are hard-coded keys and static keys the same thing?

**Answer:** No. Hard-coded describes embedding/storing a key in code; static describes a usage pattern spanning multiple operations or sessions.

**Question 7.** What must be stored alongside ciphertext when an application holds multiple static DEK versions?

**Answer:** At minimum, the key reference/version, algorithm info, and essential encryption-mode metadata such as nonce, tag, and controlled AAD context. Never store plaintext key material with ciphertext.

## 15. Key Takeaways

A **static key** is a key whose material is reused across multiple operations/sessions over a defined span. It can be a **symmetric key, asymmetric private/public key, PSK, DEK, or KEK**. Being "static" does not mean weak, hard-coded, or immune to rotation.

To design secure key protection, always ask: **Is this key for signing, encrypting, authenticating, or wrapping keys? What is the data scope? Where does it live, who uses it, and for how long? How are nonces/IVs and session keys handled? If compromised, can we revoke and migrate to a new version while preserving legitimate data?** Those questions link key classification with symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, auditing, and the complete key lifecycle.
