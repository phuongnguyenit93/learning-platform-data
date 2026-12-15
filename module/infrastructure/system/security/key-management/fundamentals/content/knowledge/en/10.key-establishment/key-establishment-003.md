# Key Transport — Key Establishment via Key Transfer

> **Chapter:** Key establishment  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — explores the cryptographic key lifecycle from generation, provisioning, storage, usage, rotation, through revocation and destruction; connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key protection systems.

## 1. Learning objectives

After this lesson, you can:

1. Explain **key establishment** and **key transport**, recognizing when one side chooses/generates a key and protects it so the recipient can recover the same key.
2. Distinguish **key transport**, **key agreement**, **KEM (Key Encapsulation Mechanism)**, and **envelope encryption**, avoiding treating the terms as synonymous.
3. Describe a DEK transport flow using **RSA-OAEP** and an **AES Key Wrap (AES-KW/KWP)** flow with a pre-shared or managed KEK.
4. Understand why you must **authenticate the recipient's public key**, verify key usage, cryptographic parameters, metadata, and access permissions before transferring keys.
5. Use **Java JCA** APIs to demonstrate RSA-OAEP with SHA-256 and MGF1-SHA-256, then unwrap the key within an authorized boundary.
6. Design key transport via **KMS/HSM** combining **DEK, KEK, envelope encryption, IAM, audit, and backup/DR**.
7. Plan **rotation, rewrap, re-encrypt, revocation, and key destruction**, and assess consequences if a private key/KEK or DEK is compromised.
8. Identify common pitfalls: **RSA/PKCS#1 v1.5 encryption**, using RSA directly for large files, key substitution, decryption oracles, missing sender authentication, replay, and missing historical key management.

## 2. Where does key transport sit in key establishment?

**Key establishment** is the process that enables two or more parties to obtain shared keying material for subsequent cryptographic operations. In system design, two approaches are commonly distinguished:

- **Key transport:** one party generates/chooses keying material and **protects and transfers** it so the recipient can recover that material.
- **Key agreement:** two or more parties participate in computation to produce a shared secret from their respective cryptographic contributions, rather than simply sending a pre-generated DEK.

A system may use both in the same architecture: ECDH to establish an ephemeral KEK and then using that KEK to wrap a DEK; or using the recipient's public key to transport a DEK for file encryption.

### 2.1. Simple example

Suppose the **Billing** service generates a random 256-bit DEK to encrypt an invoice file. The **Archive** service needs to read that file, but must not receive the DEK via email, logs, or unprotected plaintext APIs.

Billing can:

1. Obtain Archive's **trusted public key**.
2. Generate a DEK using an appropriate CSPRNG/KMS.
3. Encrypt the file with **AES-GCM** using the DEK.
4. Use **RSA-OAEP** with Archive's public key to **protect the DEK bytes**.
5. Store/send the file ciphertext alongside the protected DEK, key reference, and metadata.
6. Archive uses its corresponding private key to recover the DEK, then decrypts the file when the caller is authorized.

This is an example of **key transport via public-key encryption** combined with **envelope encryption**.

### 2.2. Who chooses the key?

In the basic key transport model, the **sender** generates or chooses the transferred key. This has important security consequences:

- The Sender **knows the DEK at generation/transfer time**, so the Recipient cannot infer that only the Recipient ever knew the DEK.
- If the Sender is untrusted, the Recipient must evaluate the **origin, purpose, strength, and usage** of the DEK.
- Successful unwrapping by the Recipient **does not prove the Sender was authorized**; anyone knowing the Recipient's public key can create an encrypted package for that key.
- If both parties must contribute to forming the secret, **key agreement** or a key establishment protocol with proper authentication and key confirmation may be needed.

### 2.3. General diagram

```mermaid
sequenceDiagram
    autonumber
    participant S as Sender
    participant R as Recipient
    Note over S,R: Public key / KEK and usage permissions are securely established beforehand
    S->>S: Generate key K via CSPRNG or KMS
    S->>S: Wrap/encrypt K with an approved key transport mechanism
    S-->>R: Wrapped K + key reference + algorithm/metadata
    R->>R: Validate format, key origin, permissions, and parameters
    R->>R: Unwrap/decrypt to recover K
    Note over S,R: Both parties hold K to perform authorized cryptographic operations
```

**Warning:** the diagram only illustrates keying material transfer. It does **not** by itself describe Sender authentication, PKI certificates, replay resistance, object access permissions, or key retention mechanisms.

## 3. Distinguishing key transport, key agreement, KEM, and key wrapping

| Concept | Core mechanism | Examples | What not to confuse |
| --- | --- | --- | --- |
| **Key transport** | One party selects/generates keying material and transfers it under protection to another | Sender encrypts DEK with RSA-OAEP for Recipient | Does not automatically authenticate Sender or provide forward secrecy |
| **Key agreement** | Parties contribute information to compute a shared secret | Authenticated (EC)DHE in an appropriate protocol | Not simply sending a plaintext DEK over TLS |
| **KEM** | Encapsulate/decapsulate so two sides share a secret per specification | DHKEM in HPKE, RSA-KEM in other constructions | Do not equate every KEM with RSA-OAEP encrypting a DEK directly |
| **Key wrapping** | Protecting a key with a key-wrapping key (KEK) or equivalent mechanism | AES-KW, AES-KWP, KMS WrapKey | Is a **keying material protection mechanism**, usable inside key transport |
| **Envelope encryption** | Encrypting data with a DEK and protecting the DEK with a KEK/public key | AES-GCM(file) + RSA-OAEP(DEK) | Is a **key usage architecture**, not a standalone algorithm |
| **Key confirmation** | Proving one side actually possesses the established secret per protocol | MAC over bound transcript/context | Not implicitly present merely because ciphertext decrypted cleanly |

### 3.1. Is a KEM key transport?

A **KEM** is a primitive/framework in which the encapsulating side produces `enc` so the decapsulating side, using a private key, obtains the same shared secret. In specific systems and standards, a KEM can be part of **key establishment** in a transport or hybrid model.

Points to remember:

- **RSA-OAEP encrypting a DEK directly:** Sender already has DEK bytes and encrypts them into an RSA ciphertext.
- **KEM-based encryption:** Sender performs encapsulation so both sides obtain a shared secret, then a **KDF** derives keying material; a protocol like HPKE also uses **AEAD** and a standard key schedule.

Do not treat HPKE's `enc` as an "RSA-encrypted DEK," or pass an RSA-OAEP ciphertext into a DHKEM decapsulation function.

### 3.2. Key transport vs. ECDH key agreement

With an authenticated ECDH protocol:

```text
Alice: ephemeral private a  ---> public A ----+
                                              +--> shared secret --> KDF --> key
Bob:   ephemeral private b  <--- public B ----+
```

Each side uses its own private key and the other's public key to compute the secret. Without authenticating public keys/transcript, ECDH remains vulnerable to **man-in-the-middle**.

With RSA-OAEP key transport:

```text
Sender: generate DEK --> RSA-OAEP(pkR, DEK) --> wrapped DEK
Recipient: RSA-OAEP-Decrypt(skR, wrapped DEK) --> same DEK
```

The Sender actively chooses the DEK; the Recipient recovers it. The two key establishment styles have **different trust models and security properties**.

## 4. Why transport keys instead of sending plaintext?

A **DEK (Data Encryption Key)** can decrypt data; therefore unauthorized reading of a DEK is often more dangerous than exposing just a key reference or ciphertext.

**Unsafe channels** for delivering DEKs include:

- Application logs, monitoring, tracing, and exception errors.
- Email/chat, configuration files, and operational tickets.
- Query strings or plaintext JSON sent over unprotected channels.
- Database/object storage holding raw DEKs next to ciphertexts.
- Repositories, container images, CI artifacts, or overly broad environment variables.

Key transport uses cryptographic mechanisms to **protect keying material at rest/in transit**, yet still requires:

1. **Identity and permissions** of participating parties.
2. **Trusted public key/KEK** matching the right recipient and intended purpose.
3. **Standardized key protection algorithm**, without weak padding or custom code.
4. **Audit trail and metadata** sufficient to unwrap under the right version.
5. **Lifecycle** management for both the transported key and the protecting key.

Sensitive data protected by TLS **does not mean** all processing/logging/backup steps after receiving a plaintext DEK are safe. TLS protects the transit channel; key wrapping/envelope encryption also addresses storage and access control over time.

## 5. Key transport with RSA-OAEP

**RSA-OAEP** is a public-key encryption scheme standardized in PKCS #1 / RFC 8017. When used to protect a short DEK, the Sender encrypts the DEK bytes with the Recipient's **RSA public key**; the Recipient decrypts with the corresponding **RSA private key**.

Key points:

- **Public key must be authenticated:** RSA-OAEP encrypts for the provided key; it does not assert that the key belongs to the right Recipient.
- **OAEP must be fully configured**, including digest, MGF/MGF digest, and label when required by the profile.
- **RSA-OAEP is not an algorithm for encrypting large files.** It handles messages limited in length by modulus and digest.
- **RSA-OAEP encryption does not authenticate the Sender.** Anyone possessing the public key can encrypt a DEK to send to the Recipient.
- **Do not use an RSA private signing key as a decryption key** just because both are RSA; separate purposes/key usages per policy.

### 5.1. What data goes through RSA-OAEP?

Suppose a system has:

- DEK: 32 bytes (AES-256).
- Recipient RSA public key: 3072 bits, valid identity/policy.
- RSA-OAEP: SHA-256, MGF1-SHA-256, label per profile.
- File data: encrypted separately with AES-GCM.

The stored package may contain:

```text
recipientKeyId
wrapAlgorithm = RSA-OAEP-SHA256-MGF1-SHA256
wrappedDek = RSA-OAEP(publicKeyRecipient, 32-byte DEK)
dataAlgorithm = AES-256-GCM
dataNonce
dataCiphertextAndTag
aadSchemaVersion
objectId
formatVersion
```

**Do not store plaintext DEK in this package.** `wrappedDek` is the ciphertext containing the **key**, while `dataCiphertextAndTag` is the ciphertext of the **data**.

### 5.2. RSA-OAEP plaintext size limit

With RSAES-OAEP, if the modulus is `k` bytes long and the hash output is `hLen` bytes, the plaintext limit is:

\[
mLen \le k - 2hLen - 2
\]

For example, RSA 2048-bit has `k = 256` bytes; when OAEP uses SHA-256 (`hLen = 32` bytes):

\[
mLen \le 256 - 64 - 2 = 190\text{ bytes}
\]

A 32-byte DEK fits within this limit. A multi-MB PDF file is **unsuitable** for direct RSA-OAEP encryption.

Use **envelope encryption**: RSA-OAEP protects only the DEK, while AES-GCM protects the file.

### 5.3. OAEP digest and MGF digest must not be ambiguous

In Java JCA, a transformation string such as:

```java
"RSA/ECB/OAEPWithSHA-256AndMGF1Padding"
```

is not a guarantee that the **MGF1 digest is also SHA-256 across all providers**. Some environments/providers have different defaults.

When a profile requires OAEP SHA-256 **and** MGF1 SHA-256, configure it explicitly with **`OAEPParameterSpec`** rather than relying on defaults. The protocol layer must enforce approved algorithms and parameters.

The `ECB` name in some RSA/JCA transformation strings is an API/provider naming convention; **it does not mean RSA-OAEP is encrypting files in AES-ECB mode**.

### 5.4. OAEP label and data format

RSA-OAEP includes a **label** parameter (`PSource` in Java). Many profiles use an empty label by default. If a system uses a meaningful label, both sides must configure the **exact label bytes**; a mismatched label causes decryption to fail.

A label can help separate usage purposes by design, yet it **does not replace** Sender authentication, Recipient identity, object authorization, or key references. Never change labels across software versions without format versioning/migration.

## 6. Java JCA: demonstrating RSA-OAEP transporting an AES DEK

The following example uses Java to:

1. Generate an AES-256 DEK using `KeyGenerator` and `SecureRandom`.
2. Protect the DEK using RSA-OAEP SHA-256/MGF1-SHA-256.
3. Unwrap the DEK using the corresponding private key.
4. Validate DEK length before constructing `SecretKeySpec`.

**Security assumptions:** the public/private RSA key pair was generated, distributed, and stored per policy; the caller has passed authentication/authorization; the public key is retrieved from a **trusted source**, not directly from stranger-supplied JSON. The code demonstrates **key transport** only, not a complete KMS/PKI service.

```java
import java.security.GeneralSecurityException;
import java.security.InvalidKeyException;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.MGF1ParameterSpec;
import java.util.Arrays;
import java.util.Objects;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;
import javax.crypto.spec.SecretKeySpec;

public final class RsaOaepKeyTransport {
    private static final int AES_256_BYTES = 32;
    private static final int MIN_RSA_BITS = 2048; // Illustrative floor; determined by policy.

    private static final SecureRandom RANDOM = new SecureRandom();

    private static final OAEPParameterSpec OAEP_SHA256 = new OAEPParameterSpec(
        "SHA-256",
        "MGF1",
        MGF1ParameterSpec.SHA256,
        PSource.PSpecified.DEFAULT
    );

    private RsaOaepKeyTransport() {}

    public static SecretKey newDataKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    public static byte[] wrapDek(
            SecretKey dek,
            PublicKey trustedRecipientKey)
            throws GeneralSecurityException {

        Objects.requireNonNull(dek);
        Objects.requireNonNull(trustedRecipientKey);

        if (!(trustedRecipientKey instanceof RSAPublicKey rsaPublic)) {
            throw new InvalidKeyException("Recipient key must be RSA");
        }
        if (rsaPublic.getModulus().bitLength() < MIN_RSA_BITS) {
            throw new InvalidKeyException("RSA modulus below approved policy");
        }

        byte[] dekBytes = dek.getEncoded();
        if (dekBytes == null || dekBytes.length != AES_256_BYTES) {
            throw new InvalidKeyException("Expected exportable AES-256 DEK");
        }

        try {
            Cipher cipher = Cipher.getInstance(
                "RSA/ECB/OAEPWithSHA-256AndMGF1Padding"
            );
            cipher.init(
                Cipher.ENCRYPT_MODE,
                rsaPublic,
                OAEP_SHA256,
                RANDOM
            );
            return cipher.doFinal(dekBytes);
        } finally {
            Arrays.fill(dekBytes, (byte) 0);
        }
    }

    public static SecretKey unwrapDek(
            byte[] wrappedDek,
            PrivateKey authorizedRecipientKey)
            throws GeneralSecurityException {

        Objects.requireNonNull(wrappedDek);
        Objects.requireNonNull(authorizedRecipientKey);

        Cipher cipher = Cipher.getInstance(
            "RSA/ECB/OAEPWithSHA-256AndMGF1Padding"
        );
        cipher.init(
            Cipher.DECRYPT_MODE,
            authorizedRecipientKey,
            OAEP_SHA256
        );

        // Only return the DEK if RSA-OAEP decryption/validation succeeds.
        byte[] candidate = cipher.doFinal(wrappedDek);
        try {
            if (candidate.length != AES_256_BYTES) {
                throw new InvalidKeyException("Unexpected DEK length");
            }
            return new SecretKeySpec(candidate, "AES");
        } finally {
            Arrays.fill(candidate, (byte) 0);
        }
    }
}
```

### 6.1. Why does the example use explicit `OAEPParameterSpec`?

Both sides must agree on:

| Parameter | Illustrative value | Meaning |
| --- | --- | --- |
| RSA encryption scheme | RSAES-OAEP | Encrypts short key with public key |
| Main digest | SHA-256 | Hash function used in OAEP |
| Mask generation | MGF1 | Mask generation function |
| MGF1 digest | SHA-256 | Digest of MGF1 |
| Label | Empty | No custom label used in example |
| DEK | 32-byte AES key | Application output to transfer |
| Recipient key | RSA public/private pair | Verified key/owner/key usage |

Having **just one component differ** can cause unwrapping to fail; worse, silently falling back to a non-policy algorithm can introduce security risk.

### 6.2. Limitations that must not be overlooked

- `dek.getEncoded()` works only with keys having an **exportable representation**. If the DEK resides in an HSM/is non-exportable, use the **provider/KMS wrap/unwrap API** rather than attempting to extract key bytes.
- `SecretKeySpec` is an in-memory application key, not proof that the DEK is hardware-protected. Clearing `candidate` does not guarantee the JVM or provider holds no internal copies.
- `MIN_RSA_BITS` is illustrative only. Production systems must select key strength and algorithms according to policy, protection horizon, and compliance requirements.
- `Cipher.doFinal(...)` can throw on invalid ciphertext. Never return detailed error differences to an attacker if doing so enables building a **decryption oracle**.
- The code does not yet encrypt file data, store key ID/format version, verify certificates, or include IAM, audit, replay protection, rate limiting, or backups.
- Never use `RSA/ECB/PKCS1Padding` as a fallback when OAEP decryption fails. RSAES-PKCS1-v1_5 encryption has a history of padding oracle risks when integrated improperly.
- Some JCA providers/HSMs do not support the desired OAEP transformation and parameters; test and verify in production environments rather than changing parameters just to "make it work."

### 6.3. Do not implement "raw RSA" yourself

Never build key transport like:

```text
ciphertext = DEK^e mod n
DEK = ciphertext^d mod n
```

That is raw RSA math, **not secure RSA-OAEP**. Encoding/padding, randomization, and error validation must be performed by a vetted cryptographic library.

## 7. Key transport via symmetric KEK: AES Key Wrap

A Sender does not always use RSA. If two components are authorized to use the same securely pre-established **KEK (Key-Encryption Key)**, a standardized **key wrapping** mechanism can be used to transport the DEK.

### 7.1. AES-KW (RFC 3394)

**AES Key Wrap (AES-KW)** is an algorithm using AES to wrap keying material of suitable length. RFC 3394 defines wrapping keys in **64-bit** units, with input size constraints.

Example:

```text
DEK-A (256-bit) --> AES-KW under KEK-X --> wrapped-DEK-A
wrapped-DEK-A   --> AES-KW unwrap with KEK-X --> DEK-A
```

One benefit of AES-KW is that it is designed **specifically to protect keys**, with an algorithmic integrity check on the wrapped output. However:

- The built-in integrity check **is not a digital signature or Sender identity authentication**.
- Never use a single KEK as a master key shared across all services/tenants without bounds.
- Never build a custom AES-ECB loop to "wrap keys per RFC 3394."
- Input size and format must match algorithm/library requirements.

### 7.2. AES-KWP (RFC 5649)

**AES Key Wrap with Padding (AES-KWP)** extends wrapping to support input material that does not directly meet AES-KW length requirements, while recording data length information.

Clearly distinguish **KW and KWP** when recording metadata:

| Mechanism | Use case | Notes |
| --- | --- | --- |
| AES-KW (RFC 3394) | Keying material of valid length, in 64-bit blocks within RFC limits | Not an arbitrary text/file encryption mechanism |
| AES-KWP (RFC 5649) | Keying material not divisible by 64 bits or formatted requiring padding | Do not add ad-hoc padding and label it AES-KW |
| AES-GCM protecting key blob | Usable if design applies standard AEAD properly | Manage nonce/tag/AAD per key and solution |
| RSA-OAEP | Uses Recipient public key to protect short key bytes | Exact recipient key, SHA/MGF/label, and modulus limits |

**Select the mechanism per supported KMS/HSM APIs and standards**, not by similar-sounding algorithm strings.

### 7.3. How is the KEK obtained?

One of the following ways:

- KEK generated/stored in **KMS/HSM**, with both sides authorized for appropriate wrap/unwrap operations.
- KEK previously distributed over a properly designed and authenticated **key establishment channel**.
- A **key agreement/KEM** protocol produces a shared secret from which a KEK is derived via a standard KDF.

In all cases, verify **who can use the KEK** and **for what purpose**. If both Sender and Recipient have full permission to use the same KEK, either side can wrap/unwrap many DEKs; analyze trust boundaries, tenant isolation, and object permissions.

## 8. Key transport in envelope encryption

**Envelope encryption** separates key roles:

- **DEK:** encrypts data using a symmetric algorithm, e.g., AES-GCM.
- **KEK or recipient public key:** protects the DEK.
- **Wrapped DEK:** ciphertext of the DEK for storage/transfer.
- **Metadata:** algorithms, key ID, version, data nonce/tag/AAD, and key-wrapping parameters.
- **KMS/HSM:** where the KEK/private key, usage permissions, auditing, and lifecycle can be managed.

### 8.1. File write flow

```mermaid
flowchart TD
    A["Plaintext file"] --> B["AES-GCM encrypt with new DEK"]
    R["CSPRNG / KMS generates DEK"] --> B
    R --> W["RSA-OAEP(pkR, DEK)<br/>or KMS/AES-KW wrap DEK"]
    B --> C["file ciphertext + nonce + tag"]
    W --> D["wrapped DEK + key reference"]
    C --> S[("Storage")]
    D --> S
    M["format version, algorithms, AAD schema,<br/>tenant ID, object ID"] --> S
```

Steps:

1. Authenticate and **check file write permissions** of the caller.
2. Generate a DEK of approved strength via CSPRNG/KMS.
3. Encrypt data using **AEAD** with compliant nonce rules and trusted-source AAD.
4. Wrap DEK using authorized recipient public key or KEK.
5. Atomically store ciphertext, wrapped DEK, key reference, and metadata.
6. Never write plaintext DEK to database/logs; clear application buffers where feasible.

### 8.2. File read flow

1. Authenticate user/workload and check **object read permissions**.
2. Load ciphertext, wrapped DEK, key ID, version, and metadata.
3. Validate algorithm/key type against an allowlist; obtain the right key handle from a trusted source.
4. Call KMS/HSM or RSA-OAEP/AES-KW to recover the DEK.
5. Decrypt with DEK using AEAD and **verify the authentication tag/AAD**.
6. Return plaintext only if all checks succeed.
7. Limit DEK lifetime in memory and never log sensitive content.

If the system already provides **KMS GenerateDataKey/Decrypt**, prefer managed service capabilities rather than exporting/importing KEKs or private keys into the application.

### 8.3. Example metadata

```json
{
  "formatVersion": 2,
  "objectId": "invoice-4026",
  "tenantId": "tenant-27",
  "dataEncryption": {
    "algorithm": "AES-256-GCM",
    "nonce": "<base64-12-byte-nonce>",
    "ciphertextAndTag": "<base64-file-ciphertext-and-tag>",
    "aadSchema": "invoice-v2"
  },
  "keyTransport": {
    "type": "RSA-OAEP",
    "recipientKeyId": "archive-prod-rsa-v3",
    "rsaOaepHash": "SHA-256",
    "mgf": "MGF1",
    "mgfHash": "SHA-256",
    "labelProfile": "empty",
    "wrappedDek": "<base64-encrypted-32-byte-dek>"
  }
}
```

This is an **illustrative format** to explain metadata responsibilities, not a mandatory on-wire standard.

- `recipientKeyId` must point to a key the Recipient can actually use to unwrap.
- Do not trust client-supplied key IDs or algorithms to load out-of-policy keys/algorithms.
- `tenantId`, `objectId` help bind context, yet **do not replace authorization**.
- If metadata determines AAD or keys, control its origin and integrity/consistency. Do not just store it as JSON and trust every field.
- Changing encoding, hash, or label requires **versioning the format** to decrypt historical data.

## 9. Authenticating the recipient's public key: a non-skippable step

RSA-OAEP protects the DEK for **the public key supplied**. If the Sender encrypts with an attacker's public key, RSA-OAEP still works cryptographically — yet **transports the DEK to the wrong party**.

### 9.1. Public key substitution attack

```mermaid
sequenceDiagram
    participant S as Sender
    participant A as Attacker
    participant D as Key directory
    participant R as Real Recipient
    S->>D: Request Recipient's public key
    A-->>S: Substitute with Attacker's public key
    S->>S: RSA-OAEP(pkAttacker, DEK)
    S-->>A: Wrapped DEK
    A->>A: Decrypt using skAttacker
    Note over R: Never receives DEK protected for their key
```

The diagram illustrates an **unauthenticated key distribution channel**. Using TLS to a key directory endpoint can be part of the solution, yet you must ensure the directory and key records bind the right **identity, scope, and version**.

### 9.2. How to verify a recipient public key

- Fetch public keys from an **authenticated key directory**, trusted PKI certificate, or valid pinned fingerprint.
- Verify **subject/identity**, tenant, environment, intended usage, version, and status.
- For X.509, check certificate path, trust anchor, validity period, name/policy, and **KeyUsage** such as `keyEncipherment` for RSA key transport profiles where applicable.
- Check **RSA modulus size**, key type, and permitted algorithms/purposes.
- Never mix signing keys with encryption keys merely because both are RSA.
- Never automatically fetch public keys from a URL inside a payload/attacker input.
- Enforce approval and auditing for public key replacement operations.

**Public keys may be public, but the authenticity of the public key must be protected.**

## 10. Who authenticates the Sender in key transport?

Key transport with RSA-OAEP or AES-KW **does not inherently authenticate the Sender's identity**. The Receiver can successfully recover a DEK without knowing which valid workload sent the package.

For example: an endpoint accepts an "RSA-OAEP encrypted DEK package" and automatically grants access whenever unwrapping succeeds. Anyone holding the Recipient's public key can craft a valid ciphertext package to send. That does not prove the sender is authorized to request the operation.

### 10.1. What layers are needed?

Depending on the threat model:

- **mTLS/workload identity** between services and endpoint authorization.
- **Digital signature** over critical message/protocol transcript and metadata when verifying origin of packages stored/forwarded via queues.
- **MAC** with an independently managed key if the symmetric trust model permits.
- **KMS IAM/grants** restricting who can wrap/unwrap with specific keys.
- **AAD and context binding** in supporting mechanisms to bind object/tenant/purpose.
- **Replay/idempotency control** at the business layer.

**Digital signatures, MACs, and encryption solve different properties.** You cannot treat "readable ciphertext" as proof of who sent it, or "presence of a signature" as proof that the content was kept confidential.

### 10.2. Separating key transport from key confirmation

Successful RSA-OAEP decryption tells the Recipient the ciphertext matched its private key. However, the Sender does not necessarily know the Recipient received and holds the DEK; there is no **explicit key confirmation** unless the protocol defines a confirmation step.

If the system needs proof that both sides hold the keying material and agree on the same **session/context**, design an **authenticated key confirmation** mechanism using a MAC/signature over transcript, both party identities, suite, and nonces per a vetted protocol.

**Never send back the plaintext DEK as "confirmation"**.

## 11. Anti-tampering, decryption oracles, and replay

### 11.1. Why fail closed?

When the Recipient receives a corrupted wrapped key, wrong algorithm, wrong key ID, or invalid ciphertext:

- Reject the operation; do not sequentially try every key/scheme until one works.
- Never return detailed diagnostic differences to an attacker such as "padding byte N invalid" or "passed OAEP step but DEK length wrong."
- Write internal logs sufficient for operations while **never logging raw keys or plaintext DEKs**.
- Rate-limit requests, restrict callers, and limit private key/KEK access.

Notably, **RSAES-PKCS1-v1_5 encryption** has a history of **Bleichenbacher padding oracle** attacks when systems expose decryption result differences. For new designs, prefer RSA-OAEP per an appropriate profile and vetted APIs/protocols; still, **OAEP also needs safe error handling and access control**.

### 11.2. AES-KW integrity protection does not prevent replay

A valid wrapped DEK can be re-sent intact. Key wrapping with integrity verification still **cannot detect an old valid package** being replayed.

For instance, an initially approved job could be re-processed if the system fails to check request ID, object version, or completion state.

Required:

- Nonce/message ID **at the business layer**.
- Appropriate TTL or validity window.
- **Idempotency key and processed state**.
- Binding to object ID, tenant ID, key reference, and version when needed.
- Permission check on **every access/unwrap**, even if an older ciphertext was once valid.

### 11.3. File ciphertext authentication is a separate step

RSA-OAEP protects the DEK, not the file's authentication tag. If the file uses AES-GCM, the Receiver must verify the **file's tag and AAD** before returning plaintext. If using raw CBC/CTR, the system needs an appropriate integrity design; never infer that RSA-OAEP on the DEK protects the entire file ciphertext from tampering.

## 12. Key transport for multiple recipients

Suppose a file must be readable by:

- **BillingService**;
- **AuditService**;
- **ArchiveService**.

An architecture can encrypt the file **once** with a DEK, then create **three wrapped DEK copies**, one for each right recipient:

```text
                         +--> RSA-OAEP(pkBilling, DEK) --> wrappedDEK1
File --AES-GCM(DEK)-------+
                         +--> RSA-OAEP(pkAudit, DEK)   --> wrappedDEK2
                         +--> RSA-OAEP(pkArchive, DEK) --> wrappedDEK3
```

One object stores three `recipientKeyId + wrapAlgorithm + wrappedDEK` entries alongside the file ciphertext.

### 12.1. Benefits

- No need to duplicate/re-encrypt the file per recipient.
- Each recipient uses its own private key to recover the same DEK.
- A new recipient can be added by wrapping the DEK again **inside a trusted boundary** without re-encrypting the file.
- Key handles/rotations can be authorized separately per recipient.

### 12.2. Risks and revocation limits

Once a recipient has unwrapped the DEK, they may already have retained the **plaintext DEK** or a copy of the file. Removing only their `wrappedDEK` entry **cannot make them forget a key they already learned**.

When read access to future versions of data must be revoked:

1. Evaluate generating a **new DEK** and re-encrypting the file.
2. Wrap the new DEK only for remaining authorized recipients.
3. Revoke API/credentials/KMS permissions of the removed recipient.
4. Control snapshots/backups and previously distributed file copies.
5. Audit the change and rationale for modifying key recipients.

**Do not treat key transport as a DRM mechanism** capable of revoking previously delivered plaintext copies or keys.

### 12.3. Multi-tenant isolation

If sharing a KEK across multiple tenants, check:

- Can a tenant A workload unwrap a tenant B wrapped DEK?
- Does KMS support context/grants/policies to restrict scope?
- Does the application determine the tenant from a **trusted identity** rather than the request body?
- Are wrapped DEKs and metadata bound to object/tenant to prevent package swapping?
- When a tenant terminates its contract, can separate retention/erasure be performed?

No single key structure fits all systems; key scope must be based on **data classification, blast radius, governance cost, and legal requirements**.

## 13. KMS/HSM in key transport

### 13.1. Role of KMS

KMS can provide APIs to:

- Generate DEKs or higher-level keys.
- Wrap/unwrap, encrypt/decrypt key blobs per service capability.
- Manage permissions, key state, rotation, key versions, and auditing.
- Restrict which workloads can use keys in specific environments.
- Support backup/DR or multi-region per documented product capabilities.

**Not every KMS supports RSA-OAEP or AES-KW under identical interfaces.** An asymmetric `Encrypt` API, a `GenerateDataKey` API, and a `WrapKey` API can follow very different rules. Before designing, inspect actual supported algorithms, ciphertext formats, metadata, grants, key material handling, and export/import capabilities.

### 13.2. Role of HSM

An HSM can hold private keys or KEKs within a hardware boundary and execute **decrypt/unwrap** operations without letting applications export raw key material in plaintext.

Still, distinguish:

- **Keys marked non-exportable:** raw key material cannot be exported via relevant APIs/policies.
- **Key usage permissions:** a workload can still call Decrypt/Unwrap to expose DEKs if granted overly broad permissions.
- **Plaintext DEK output:** many APIs return the DEK to the application; control memory, process, logs, and caller permissions.
- **Recoverability:** non-exportable does not mean access cannot be lost; evaluate backup/replica/quorum/DR.

An HSM **does not automatically authenticate the identity of every decrypted file** or authorize individual invoices unless the protocol/application provides trusted context.

### 13.3. Separation of duties

| Role | Should be permitted | Should not have by default |
| --- | --- | --- |
| Key owner | Approve scope, algorithms, lifecycle, permission changes | Raw DEKs or permission to decrypt all business data |
| KMS/HSM admin | Configure resources and policies per process | Permission to unwrap all business data |
| Sender workload | Wrap DEKs for approved recipients | Alter key policies, export private keys, destroy KEKs |
| Recipient workload | Unwrap DEKs and read valid objects | Unwrap DEKs of other tenants/services |
| Auditor/SOC | Read audit logs, alerts, and change evidence | Permission to extract keying material |
| Incident responder | Controlled, time-bound emergency permissions | Unlogged/unaudited break-glass paths |

Access control must pair with **algorithm/key-usage rules**, not just key resource names. For instance, a dedicated signing key should not simultaneously serve as an RSA-OAEP key transport key unless permitted by design and policy.

## 14. Key transport and key lifecycle

**Key transport does not end when the DEK reaches the Recipient.** Both the DEK and the key protecting the DEK have their own lifecycles.

| Stage | Transported DEK | Recipient KEK/private key |
| --- | --- | --- |
| **Creation** | Randomly generated from approved source, right key length | Created in KMS/HSM or trusted provider, right algorithm/usage |
| **Provisioning** | Bound to specific object/tenant/scope | Key reference/public key distributed via trusted channel |
| **Storage** | Keep wrapped DEK only where possible | Protect private key/KEK; never store plaintext in app config |
| **Usage** | Encrypt/decrypt within necessary scope | Wrap/unwrap per IAM and key usage |
| **Rotation** | Replace DEK if needed, optionally re-encrypt data | Replace KEK/key pair; rewrap DEKs to migrate |
| **Revocation** | Prevent using compromised DEK where possible | Disable/revoke permissions, rotate key, stop trusting old public key |
| **Recovery** | Wrapped DEK/metadata must remain intact | Able to unwrap old versions in DR per retention |
| **Destruction** | Loses ability to decrypt dependent data after handling copies | Destroy only when no valid dependencies remain |

### 14.1. Cryptoperiod

A **cryptoperiod** is the time span a key is authorized for specific cryptographic operations. For a recipient key/KEK:

- Can **stop wrapping new DEKs** once its active window ends.
- May still need to **unwrap historical DEKs** to read old files.
- May need retention within a restricted boundary solely for **backup/DR/retention**.
- Actual destruction timing depends on whether all DEKs/ciphertexts still needing reads have been migrated.

Do not blindly apply "90 days" to every key pair/DEK. Base it on standards, risk level, data volume, business needs, and practical rewrap/re-encrypt feasibility.

## 15. Rotation, rewrap, and re-encrypt: three distinct operations

| Operation | What changes? | What does NOT change automatically? |
| --- | --- | --- |
| **Rotate KEK or recipient key pair** | Key used to wrap/unwrap new data | Historical wrapped DEKs may still require old key |
| **Rewrap DEK** | Same DEK bytes re-wrapped under new KEK/public key | **Does not change DEK or file ciphertext** |
| **Replace DEK + re-encrypt** | Generates new DEK and re-encrypts data | Does not fix IAM policies or revoke leaked copies |
| **Disable key/revoke IAM** | Blocks further key usage permissions | Does not erase already-copied plaintext DEKs |
| **Destroy key** | Destroys key usability per process | Can break ability to read dependent backups |

### 15.1. Migrating RSA recipient key v1 to v2

A typical runbook:

1. **Inventory** objects, wrapped DEKs, key IDs, algorithms/profiles, backups, and recipients.
2. Create key pair **v2** in a trusted boundary; authenticate and publish public key v2.
3. Switch **new writes** to public key v2.
4. For old objects, **unwrap with private key v1** in an authorized environment, then wrap the same DEK with **public key v2**.
5. Update wrapped DEK and key ID **atomically/idempotently**, never logging plaintext DEK.
6. Test decrypting old objects, new objects, and backups from multiple points in time.
7. Restrict v1 permissions, then destroy **only when** no valid dependencies remain and approval is granted.

Some KMS services manage key material/versions under the same resource; **do not assume rotation automatically rewraps or re-encrypts all data**. Behavior varies by provider and key type.

### 15.2. When the recipient private key is compromised

Suppose an attacker obtains `skR-v1` and has copied many historical `wrappedDek` values. They can unwrap old DEKs from those saved ciphertexts.

**Merely rewrapping the same DEK under public key v2 does not make the attacker forget the old DEK**. You must:

- Stop sending new keys under public key v1 and revoke permissions for private key v1.
- Assess which `wrappedDek`/file ciphertexts the attacker possesses.
- Determine the scope of DEKs that may have been unwrapped.
- When needed, **generate new DEKs and re-encrypt data**, managing copies/backups.
- Investigate KMS, IAM logs, and the private key leak vector; notify per policy.

### 15.3. When a DEK is compromised while the KEK remains safe

If a plaintext DEK was leaked (via logs, memory dump, or compromised workload), rotating the KEK/private key **does not make data using that DEK secure again**.

Evaluate replacing the DEK, re-encrypting the data, purging controllable plaintext copies, and preventing recurrence of the DEK leak path.

## 16. Backup, DR, and cryptographic erasure

### 16.1. Backing up ciphertexts alone is not enough

A backup containing file ciphertexts and wrapped DEKs can be **useless** if the private key/KEK needed to unwrap no longer exists or is unavailable in the recovery region.

You must preserve:

- File ciphertext, nonce/tag/AAD schema, and algorithm version.
- Wrapped DEK and key transport algorithm/key reference.
- Key version/recipient identity evidence and trust configuration.
- A policy-compliant plan for **using old keys in DR**, not necessarily exporting raw private keys.
- Tested runbooks, owners, IAM/quorum/break-glass, and recovery time objectives.

An alias `archive-key` in region B **does not guarantee** it holds the same key material as `archive-key` in region A. Verify compatibility of key wrapping/ciphertext mechanisms on real systems.

### 16.2. Cryptographic erasure is not automatically comprehensive

Destroying a private key/KEK can render wrapped DEKs that depend solely on it unwrappable. However, this achieves the desired effect only when:

1. No copy of the private key/KEK or recovery mechanism can restore the key.
2. No plaintext DEK was stored elsewhere.
3. No wrapped DEK exists wrapped under another KEK/recipient.
4. No plaintext file remains in caches, backups, exports, or other endpoints.
5. Retention and legal obligations permit destruction.

**Schedule deletion** and **actual destruction** can be separate states in a KMS/HSM. Require verification evidence rather than assuming data is erased the moment a deletion schedule succeeds.

## 17. Common design mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Sending plaintext DEK via logs/email/tickets | Anyone reading the DEK can decrypt data | Wrap DEK per standard, never log raw secrets |
| Encrypting entire files with RSA-OAEP | Exceeds size limits and poor architectural fit | Encrypt files with AEAD, wrap only DEK with RSA-OAEP |
| Using RSAES-PKCS1-v1_5 encryption for new designs | Padding oracle / legacy protocol risk | Prefer RSA-OAEP or approved mechanism |
| Not authenticating Recipient public key | Encrypts DEK for attacker-substituted public key | Trusted key directory/certificate/pinning |
| Using RSA signing key as key transport key | Mixes key usage and expands risk scope | Separate keys by purpose and policy |
| OAEP digest SHA-256 yet MGF1 digest defaults to SHA-1 | Profile mismatch, broken interoperability | Declare full OAEP parameters explicitly |
| Accepting algorithm from request without allowlist | Downgrade or confusion | Enforce suite per policy and key type |
| Trying all keys/schemes when unwrapping fails | Increases oracle surface and bypasses policy | Trusted key ID, fail closed, safe errors |
| Assuming OAEP authenticates Sender | Accepts packages from unauthorized parties | Signatures/mTLS/authorization per threat model |
| Assuming AES-KW prevents replay | Valid old package can be replayed | Message ID, version, state/idempotency |
| Using one KEK for all tenants | Blast radius on KEK/unwrap permission compromise | Proper key scope/IAM/encryption context |
| Using DEK as API token or signing key | Mixed key usage, heightened risk | Separate keys and functions |
| Storing plaintext DEK next to ciphertext | Negates at-rest encryption | Wrapped DEK, limit memory/logging |
| Rewrapping DEK after the DEK itself leaked | Attacker still knows the old DEK | Generate new DEK and re-encrypt |
| Deleting old private key immediately on rotation | Unable to unwrap wrapped DEKs in backups | Inventory, migration, restore testing |
| Believing non-exportable eliminates abuse risk | Workload can call unwrap oracle | Least privilege, rate limiting, audit |
| Omitting key ID/format/algorithm | Unable to decrypt historical data | Versioned metadata, consistency checks |
| Assuming TLS alone protects all DEK copies | App/storage can still leak DEK | Combine channel protection, wrapping, IAM, key ops |

## 18. Case study: transferring invoice DEKs to an archive system

**Context:** a SaaS platform stores encrypted invoices. **BillingService** creates invoices, while **ArchiveService** is the recipient that needs to store and read them long-term.

### 18.1. Security requirements

1. An attacker obtaining object storage **cannot** decrypt invoices on their own.
2. BillingService must verify ArchiveService's true public key.
3. ArchiveService decrypts files only for authorized tenants and business operations.
4. Data remains readable across key rotation lifecycles and backup/DR.
5. ArchiveService's private key is never used in development/staging environments.
6. Key creation, wrapping, unwrapping, and permission changes are audited.
7. When a key is compromised, containment and re-encryption plans exist.

### 18.2. Solution

- **DEK:** one random AES-256 key per file from an approved source.
- **Data encryption:** AES-GCM, per-key nonce rules, AAD bound to tenant/file/version.
- **Transport:** RSA-OAEP SHA-256/MGF1-SHA-256 wrapping DEK for ArchiveService's authenticated public key.
- **Recipient private key:** managed in KMS/HSM if provider supports the exact RSA-OAEP profile.
- **Authentication:** BillingService authenticates workload, requests are authorized; if packages transit storage/queues and need durable origin proof, include an appropriate signature/attestation mechanism.
- **Storage:** store only ciphertext, wrapped DEK, nonce/tag, and metadata.
- **Audit:** key ID, actor, operation, timestamp, outcome, and approval reason; never log DEK.

### 18.3. Business pseudocode

```text
function archiveInvoice(request, plaintextInvoice):
    authorizeWrite(request.identity, request.tenantId, request.invoiceId)

    recipientKey = trustedDirectory.getVerifiedPublicKey(
        recipient = "ArchiveService",
        environment = "production",
        purpose = "key-transport"
    )
    requireSupportedRsaOaepProfile(recipientKey)

    dek = approvedKeyGenerator.newAes256Dek()
    dataAad = canonicalEncode("invoice-v2", request.tenantId, request.invoiceId)
    encryptedFile = aesGcmEncrypt(dek, plaintextInvoice, freshNonce(), dataAad)

    wrappedDek = rsaOaepWrap(
        publicKey = recipientKey,
        dek = dek,
        digest = SHA256,
        mgf = MGF1_SHA256,
        label = EMPTY
    )

    saveAtomically(
        invoiceId,
        encryptedFile,
        wrappedDek,
        recipientKey.id,
        supportedTransportProfileId,
        formatVersion = 2
    )
    clearOwnedDekBufferIfPossible(dek)

function readArchivedInvoice(identity, invoiceId):
    authorizeRead(identity, invoiceId)
    record = storage.load(invoiceId)

    verifyFormatProfileAndMetadata(record)
    handle = authorizedKeyService.getRecipientPrivateKeyHandle(
        identity, record.recipientKeyId
    )

    dek = rsaOaepUnwrap(handle, record.wrappedDek, approvedProfile)
    invoice = aesGcmDecryptAndVerify(
        dek, record.ciphertext, record.nonce, trustedAadFor(record)
    )
    clearOwnedDekBufferIfPossible(dek)
    return invoice
```

This is **architectural pseudocode**, not a runnable SDK. In production systems, handle concurrency, size limits, cryptographic errors, KMS/HSM timeouts, atomic persistence, access logs, retries, and recovery.

### 18.4. Two illustrative incidents

**Incident A — ArchiveService rotates RSA key v1 to v2.** BillingService switches to the new public key for new invoices. Historical wrapped DEKs still require private key v1 or a tested rewrap process. Never delete v1 merely because an alias now points to v2.

**Incident B — a compromised workload calls unwrap in bulk.** A non-exportable private key can still be abused via API. Revoke permissions/credentials, inspect audits, identify accessed DEKs/ciphertexts, and evaluate DEK replacement and re-encryption across the affected scope.

## 19. Key transport implementation checklist

| Item | Question to answer | Expected evidence |
| --- | --- | --- |
| **Purpose** | Who receives the DEK, for which object/tenant? | Data classification, key inventory |
| **Mechanism** | RSA-OAEP, AES-KW/KWP, or KMS-managed wrap? | Approved algorithm and policy |
| **Recipient identity** | Does the public key/KEK belong to the right owner? | Certificate/key directory/pinning |
| **Parameters** | Are OAEP digest, MGF, label, key size exact? | Test vectors, provider config |
| **Sender authorization** | Is Sender permitted to request key transfer? | IAM/mTLS, signed request or policy |
| **Key generation** | Is DEK generated from approved CSPRNG/KMS with sufficient strength? | Key generation API/config |
| **Data encryption** | Does the file use AEAD with compliant nonce/tag/AAD? | Encrypt/decrypt and negative tests |
| **Metadata** | Are format, key ID, version, algorithm, and context complete? | Versioned format and readback |
| **KMS/HSM** | Must keys be non-exportable and are APIs supported? | HSM/KMS specification, policy |
| **Least privilege** | Can workloads unwrap out-of-scope data? | IAM/key grants/tenant tests |
| **Error handling** | Does bad ciphertext fail closed without oracle/fallback? | Negative tests, rate limits |
| **Replay** | Can valid old packages be reprocessed unlawfully? | Idempotency/message-state tests |
| **Rotation** | Are rewrap/re-encrypt matched to the actual threat? | Runbook, inventory, migration tests |
| **DR/backup** | Which keys do backups still need; has restore been tested? | Restore evidence |
| **Audit** | Logs who used keys, key ID, outcome without leaking secrets? | Log review and alert rules |
| **Incident** | If private key/KEK/DEK leaks, is there a response plan? | Drills, key revocation workflow |

## 20. Self-check exercises

**Question 1.** BillingService creates a 32-byte DEK and encrypts it with ArchiveService's RSA-OAEP public key. Is this key agreement or key transport?

**Hint:** It is **key transport**: BillingService selects the DEK first and protects it so ArchiveService can recover it. Both sides do not jointly contribute to compute that DEK as in an ECDH protocol.

**Question 2.** Can RSA-OAEP directly encrypt a 10 MB file?

**Hint:** Unsuitable. RSA-OAEP has an `mLen` limit set by modulus and digest; use AEAD like AES-GCM to encrypt the file, and RSA-OAEP only to wrap the DEK.

**Question 3.** A public key parsed from an HTTP request body is validly formatted as RSA-3072. Does that suffice to prove it belongs to ArchiveService?

**Hint:** No. You must authenticate the public key's identity via trusted directory, certificate, or pinning, and check key usage, scope, and status.

**Question 4.** In Java, a transformation states `OAEPWithSHA-256AndMGF1Padding`. Can you be certain the MGF1 digest is SHA-256 on every provider?

**Hint:** No. Explicitly configure `OAEPParameterSpec` with SHA-256, MGF1-SHA-256, agreed label, and test the provider.

**Question 5.** How many plaintext bytes maximum can RSA 2048-bit with OAEP SHA-256 encrypt?

**Hint:** `k = 256`, `hLen = 32`, so the limit is `256 - 2×32 - 2 = 190 bytes`.

**Question 6.** If the Recipient successfully unwraps an RSA-OAEP DEK, does that prove the package was created by a Sender with signing or admin privileges?

**Hint:** No. Anyone can use the public key; Sender authentication/authorization and, if required, digital signatures or an appropriate protocol are needed.

**Question 7.** A system uses AES-KW to wrap a DEK. The wrapped DEK is re-sent intact a month later. Does AES-KW reject it automatically?

**Hint:** It does not prevent replay automatically. Application-layer message IDs, versions, processed state, and TTL/authorization are needed.

**Question 8.** The KEK was rotated from v1 to v2, yet 20,000 objects still store v1-wrapped DEKs. Can KEK v1 be destroyed?

**Hint:** Not yet. Inventory dependencies, rewrap as needed, test reading data and restoring backups before destruction.

**Question 9.** An attacker stole a plaintext DEK yesterday. Today operations only rewraps the same DEK under a new KEK. Is yesterday's data secure again?

**Hint:** No. Rewrapping does not change the DEK; evaluate generating a new DEK, re-encrypting, and handling exposed data/copies.

**Question 10.** Three recipients hold three RSA-OAEP-wrapped DEKs for the same file. Deleting Recipient A's wrapped entry guarantees A can no longer read the file?

**Hint:** No. A may already have recovered/retained the DEK and plaintext earlier. Evaluate rotating the DEK and re-encrypting/adjusting distribution if strong revocation is required.

**Question 11.** The Recipient's public key is trusted, and their private key lives in an HSM. Why are IAM/rate limits and auditing still necessary?

**Hint:** A workload authorized to call HSM/KMS Decrypt can abuse the unwrap API to obtain DEKs even though the private key is non-exportable.

**Question 12.** A backup contains ciphertext and wrapped DEK, yet the recipient's private key was destroyed. Can the data be recovered?

**Hint:** Possibly not, unless a proper key copy/recovery path exists. Backups must be tested together with access to historical keying material.

**Question 13.** Why can't switching from RSA key transport to ECDH key agreement be done merely by changing the algorithm name in metadata?

**Hint:** The two secret-establishment mechanisms differ in messages, each party's contributions, KDF, authentication, and key confirmation. You must change protocol, format, and key handling, not just a label.

**Question 14.** The system transmits the DEK over TLS and then stores the plaintext DEK in the database next to the ciphertext. Has key transport solved data-at-rest security?

**Hint:** No. TLS protects the transit channel, but storing plaintext DEKs beside ciphertexts defeats storage-layer protection. Key wrapping/envelope encryption and duty separation are required.

## 21. Remember

1. **Key transport is a key establishment method where one side generates/selects keying material and transfers it in protected form**. It differs from key agreement, where parties jointly contribute to compute a shared secret.
2. **RSA-OAEP is suited for protecting short DEKs**, not encrypting large files. Digest, MGF1 digest, label, and key usage configurations must match the profile; never fall back to RSAES-PKCS1-v1_5.
3. **AES-KW/AES-KWP are mechanisms for wrapping keys using a symmetric KEK**. They require proper KEK management, usage scope, and exact formatting; they do not automatically prevent replay or prove Sender identity.
4. **Envelope encryption separates DEKs and KEKs/recipient keys:** AEAD encrypts data, key transport protects the DEK. Always store nonce/tag/AAD, wrapped DEK, and versioned metadata.
5. **Public keys must be authenticated and Senders must be authorized.** Successful unwrapping does not prove sender identity or operational authorization.
6. **KMS/HSM protects keying material yet does not replace IAM, auditing, or business authorization.** Decrypt/Unwrap permissions can be abused even if private keys are non-exportable.
7. **Rotation, rewrap, and re-encrypt are three distinct operations**. Rewrapping does not remediate a compromised DEK; destroying old keys before checking backups can cause data loss.
8. **Key transport is part of the key lifecycle**: generation, provisioning, storage, usage, rotation, revocation, backup/DR, and destruction must be designed as an auditable process.

### References

- **NIST SP 800-56B:** RSA-based key establishment techniques, including key establishment constructions and related security requirements.
- **NIST SP 800-56A:** key establishment schemes using discrete-logarithm cryptography, helping distinguish key agreement from RSA-based key establishment.
- **NIST SP 800-57 Part 1:** key roles, cryptoperiods, key usage, lifecycle, and key governance.
- **RFC 8017 — PKCS #1:** RSAES-OAEP specification, parameters, and RSA message limits.
- **RFC 3394 — Advanced Encryption Standard (AES) Key Wrap Algorithm:** AES-KW construction.
- **RFC 5649 — AES Key Wrap with Padding Algorithm:** AES-KWP mechanism.
- **RFC 9180 — Hybrid Public Key Encryption (HPKE):** a construction using KEM, KDF, and AEAD to encrypt for a recipient public key.
- **NIST SP 800-38D:** AES-GCM rules, nonce/IV, and authentication tag.
- **OWASP Key Management Cheat Sheet:** principles for key management, access control, storage, and usage.
- **OWASP Cryptographic Storage Cheat Sheet:** recommendations for data encryption and selecting appropriate cryptographic mechanisms.
- **Java Cryptography Architecture (JCA) and Java Cryptography Extension (JCE):** `Cipher`, `OAEPParameterSpec`, `KeyGenerator`, and provider behavior.

In real implementations, verify standard versions, KMS/HSM provider documentation, and applicable cryptographic policies. This lesson provides the technical framework and examples; specialized QA review and product compatibility testing follow in the next phase.
