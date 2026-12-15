# HPKE (Hybrid Public Key Encryption)

> **Chapter:** Asymmetric Cryptography  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — managing cryptographic keys across the full lifecycle of generation, provisioning, storage, usage, rotation, revocation, and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **HPKE (Hybrid Public Key Encryption)** and why public-key cryptography is combined with symmetric encryption rather than trying to encrypt large data directly with RSA/ECC.
2. Describe the three components **KEM, KDF, AEAD** and the roles of public/private keys, `enc`, `info`, `aad`, ciphertext, and authentication tag.
3. Distinguish the four modes **Base, PSK, Auth, AuthPSK** under RFC 9180, especially their limits regarding **sender authentication**.
4. Describe creating and opening an HPKE context, how libraries manage nonces and sequence numbers, and safety conditions when encrypting multiple messages.
5. Design an **HPKE wrapping DEK + AEAD encrypting data** model with metadata, access control, KMS/HSM, and multi-recipient support.
6. Plan key rotation, handle key loss or private-key compromise, retain old keys, recover data, and audit operations.
7. Identify security mistakes such as trusting unauthenticated public keys, using Base mode while claiming sender verification, misusing context reuse, inconsistent AAD handling, or lacking anti-replay.

## 2. What Is HPKE and What Problem Does It Solve?

**HPKE** is a *hybrid public key encryption* construction standardized in **RFC 9180**. Rather than using asymmetric operations directly to encrypt all data, HPKE combines:

- **KEM (Key Encapsulation Mechanism):** uses the recipient's public key to generate or encapsulate a shared secret that the holder of the corresponding private key can recover.
- **KDF (Key Derivation Function):** from the shared secret and context, derives keys and material required for the encryption step.
- **AEAD (Authenticated Encryption with Associated Data):** encrypts plaintext and authenticates ciphertext together with associated data `aad`.

An example: a system sends a confidential configuration package from **Sender** to **Receiver**. Sender only needs to know Receiver's **authenticated public key**. Receiver keeps the **private key** inside a secure boundary. Sender uses HPKE to produce ciphertext, transferring `enc` and ciphertext; Receiver uses the private key to decrypt.

No symmetric shared key has to be pre-established out of band; HPKE provides a standardized way to establish a secret and encrypt for a recipient.

### 2.1. Why Is It Called "Hybrid"?

In hybrid cryptography, asymmetric operations handle **secret establishment**, while symmetric algorithms handle **message encryption**. These operations solve two distinct problems:

| Problem | Appropriate Tool | Significance |
| --- | --- | --- |
| Two parties do not share a key, yet Sender knows Receiver's public key | KEM | Establishes a secret computable only by the recipient holding the matching private key |
| Turn raw secret into encryption keys and base nonce with domain separation | KDF | Produces AEAD key material bound to suite and `info` |
| Encrypt data and verify ciphertext was not altered without authorization | AEAD | Protects confidentiality and integrity of encrypted data |
| Verify who the Sender is | Auth mode, appropriate PSK, or app-layer auth/signatures | **Base mode does not verify sender identity on its own** |

The term **HPKE** is not synonymous with "ECC algorithm" or "AES with ECDH"; it is a **complete protocol construction** specifying encoding rules, key schedule, domain separation, modes, and context handling. Never assemble ECDH + HKDF + AES-GCM manually and call it HPKE unless it strictly complies with RFC 9180.

### 2.2. Where Is HPKE Used?

Applicable scenarios include:

- Encrypting short payloads or secret keys sent to a recipient publishing only a **public key**.
- Wrapping a **DEK (Data Encryption Key)** for a recipient in envelope encryption designs.
- Encrypting configs, messages, or data between services when a ciphertext format independent of the transport protocol is needed.
- Multi-recipient encryption designs, where each recipient gets a separate HPKE-wrapped DEK.
- Systems communicating across platforms using a **standardized construction with suite IDs and test vectors**.

HPKE **does not itself** provide: trusted PKI identities, data access authorization grants, app-layer anti-replay, secure transport in every context, or audit policies. Those layers must still be designed.

## 3. HPKE Terminology and Components

### 3.1. Core Notation

| Symbol | Meaning |
| --- | --- |
| `pkR` | **Receiver's** public key |
| `skR` | Receiver's corresponding private key; must be protected |
| `pkS`, `skS` | **Sender's** public/private key used in Auth/AuthPSK modes |
| `enc` | **Encapsulated key** data produced by KEM; must be sent so Receiver can decapsulate |
| `shared_secret` | Shared secret generated by KEM and computed by Receiver; never sent in plaintext |
| `info` | Context used in the **key schedule** to bind the HPKE session/scope |
| `aad` | Associated data authenticated by AEAD but not encrypted |
| `ct` | Ciphertext produced by AEAD, including integrity/tag check per format |
| `psk`, `psk_id` | Pre-shared key and PSK identifier for PSK-enabled modes |
| `suite` | Algorithm suite KEM + KDF + AEAD and identifiers ensuring both sides use identical configuration |

`enc` **is not** a plaintext secret key. With ECDH-based DHKEMs in RFC 9180, `enc` usually holds the serialized representation of Sender's ephemeral public key (format depends on KEM). Receiver uses `enc` together with `skR` to compute the matching secret.

Do not confuse `enc` with `ct`: `enc` supports key establishment, whereas `ct` holds the AEAD-encrypted data.

### 3.2. Role of KEM

KEM has two conceptual steps:

1. **Encap(`pkR`)**: Sender uses Receiver's public key to generate `enc` and `shared_secret`.
2. **Decap(`enc`, `skR`)**: Receiver uses the private key and `enc` to produce the **same `shared_secret`** when inputs are valid.

Modes authenticating the Sender use an **authenticated KEM** and incorporate the Sender's private/public key per suite rules; they do not merely append a "senderId" field.

Key point: KEM guarantees a form of **secret establishment with the supplied public key**, yet **does not prove that Receiver's public key belongs to the right service/person**. If an attacker swaps `pkR` before Sender encrypts, Sender can unwittingly encrypt for the attacker.

### 3.3. Role of KDF

The KDF takes the KEM secret and **key schedule** parameters to derive the **AEAD key, base nonce, and exporter secret** where applicable to the mode/suite.

`info` is an application-supplied byte string for setup. It binds derived keys to a session, application, protocol, or purpose. Never assume `info` is kept confidential; it is **context**, not a key.

RFC 9180 uses labeled constructions and suite identifiers for **domain separation**; never replace them with ad hoc string concatenation or custom hashing.

### 3.4. Role of AEAD

After the key schedule, Sender encrypts with AEAD; Receiver decrypts and authenticates. AEAD protects:

- **Plaintext:** the message content to keep secret.
- **Ciphertext integrity:** someone without the key cannot feasibly alter ciphertext into other content and pass authentication.
- **AAD:** unencrypted metadata bound to ciphertext, such as message type and object ID.

If `aad` or ciphertext/tag is modified, Receiver must report an **authentication failure**. The recipient must never accept plaintext or perform sensitive actions before authentication completes.

**AEAD does not prove Sender identity.** This is a common mental trap: a ciphertext validly decrypted in **Base mode** could have been created by **anyone who knows `pkR`**.

## 4. Cipher Suites and RFC 9180

HPKE separates three components so implementations can use standardized algorithm suites. A specific suite may select:

| Component | Example Defined in RFC 9180 | Role |
| --- | --- | --- |
| **KEM** | DHKEM(X25519, HKDF-SHA256) | Secret exchange via X25519 public/private keys |
| **KDF** | HKDF-SHA256 | Derives material for the HPKE key schedule |
| **AEAD** | AES-128-GCM, AES-256-GCM, or ChaCha20-Poly1305 | Encrypts and authenticates content |

Example identifiers in RFC 9180:

| Component | Identifier | ID |
| --- | --- | --- |
| KEM | DHKEM(P-256, HKDF-SHA256) | `0x0010` |
| KEM | DHKEM(X25519, HKDF-SHA256) | `0x0020` |
| KDF | HKDF-SHA256 | `0x0001` |
| AEAD | AES-128-GCM | `0x0001` |
| AEAD | AES-256-GCM | `0x0002` |
| AEAD | ChaCha20-Poly1305 | `0x0003` |

These values are only **representative selections**, not an exhaustive list or mandatory advice to use X25519/AES-256 for every system.

### 4.1. How to Choose a Suite

Consider:

1. **Library support compliant with RFC 9180** and the chosen algorithms/suites, including test vectors, input validation, and error handling.
2. **Compliance requirements** and deployability across servers/mobile/browsers, KMS/HSM, or hardware acceleration.
3. **Matched strength across KEM, KDF, and AEAD:** overall strength is constrained by the weakest component and key usage.
4. **Interoperability:** Sender and Receiver must agree on exact algorithm suites, encodings, and formats.
5. **Upgrade policy:** versioning, allowlists, anti-downgrade checks; older data must still be decryptable during retention.

Never automatically accept **arbitrary suite IDs** declared by a client or ciphertext and launch unapproved protocol configurations. Input metadata must be checked against an allowlist first, then **authenticatedly bound** to the message or context.

### 4.2. Is HPKE "Post-Quantum" by Default?

**No.** Classical DHKEMs like X25519/P-256 in RFC 9180 rely on elliptic-curve mathematical assumptions and **do not provide resistance against sufficiently powerful quantum computers** when adversaries possess relevant large-scale quantum capabilities. Post-quantum/hybrid KEM models or extension specifications must be evaluated separately per standard, version, and library capability. Never infer post-quantum security simply because a product mentions "HPKE."

## 5. Four Modes of Operation: Base, PSK, Auth, and AuthPSK

RFC 9180 defines **four modes**, differing primarily in how a pre-shared secret or static Sender key is bound into the key schedule.

| Mode | ID | Additional Material | Sender Property | Notes |
| --- | --- | --- | --- | --- |
| **Base** | `0x00` | `pkR`/`skR` | **Does not authenticate Sender identity** | Suitable when Receiver does not rely on HPKE itself to identify the sender |
| **PSK** | `0x01` | Out-of-band shared `psk` + `psk_id` | Binds parties knowing the PSK; **does not identify an individual** if many know the PSK | PSK lifecycle and PSK identity management are critical |
| **Auth** | `0x02` | Static Sender key `skS`/`pkS` | Provides **KEM-based Sender authentication** when `pkS` is properly authenticated | Not equivalent to digital signatures or non-repudiation |
| **AuthPSK** | `0x03` | `skS`/`pkS` and `psk`/`psk_id` | Combines authentication via Sender key and PSK | More complex provisioning and rotation |

### 5.1. Base Mode: Encrypting for Receiver Without Knowing Who Sender Is

In Base mode, anyone holding **Receiver's public key** can produce a valid ciphertext for Receiver. Successful AEAD decryption proves the ciphertext is valid under that **HPKE session's** secret, yet provides no identity of who created it.

This may be **exactly what is wanted** for anonymous dropboxes or protocols authenticating the Sender at another layer.

However, **never** use Base mode and treat "successfully opening ciphertext" as proof that an authorized user/partner sent the message. If an endpoint permits privileged actions such as "update contract," Receiver needs independent **authorization** based on an authenticated identity or an appropriate authentication mode/model.

### 5.2. PSK Mode: Adding a Pre-Shared Secret

PSK mode mixes a **pre-shared key** with the KEM secret in the key schedule. It can add assurance when parties properly govern the PSK and only intended participants know it.

Requirements:

- `psk` must have sufficient entropy (never use weak passwords/predictable IDs as a PSK).
- `psk_id` must identify the exact PSK; both sides use matching PSK and ID.
- Separate distribution/revocation/rotation mechanisms for PSKs, stored in a secret manager or suitable security boundary.
- If a PSK is shared across multiple machines or people, proving "one specific sender" still requires separate identity controls.

### 5.3. Auth Mode: Authentication via Sender's Private Key

Auth mode additionally uses **Sender's static key**. Receiver must know Sender's **accurate `pkS`** before accepting the message as coming from Sender.

Distinguish carefully:

- HPKE Auth authenticates **ability to use `skS`** in the protocol under valid security assumptions.
- HPKE Auth **does not by itself provide PKI certificates, real-world identity verification, third-party signer proof, or non-repudiation** like a digital signature scheme.
- If **`pkS` is not bound to the exact identity** or an attacker can substitute it, the "Auth" label solves no identification problem.
- If Sender's static private key leaks, an attacker can **impersonate Sender in new messages** until the key is rotated and recipients stop trusting the old key.

To audit actions for which a specific user or organization is accountable, a dedicated digital signature/certificate/identity mechanism may be required per business needs.

### 5.4. AuthPSK Mode: Combining Both Mechanisms

AuthPSK combines holding a registered Sender private key with a PSK. It fits architectures actively managing both secret types with clear policies for each lifecycle.

**Do not automatically pick the mode with the most parameters.** Every mode adds provisioning and governance burden; unmanaged complexity can cause mismatched keys, fallback bugs, or unintended secret sprawl.

## 6. HPKE Flow from Sender to Receiver

### 6.1. SetupBaseS / SetupBaseR Model

With Base mode in RFC 9180, both parties share an authenticated `pkR` and agree on `suite` and `info`.

```mermaid
sequenceDiagram
    participant Sender as Sender
    participant Recipient as Receiver
    Note over Sender,Recipient: Agree on suite, info, and authenticated Receiver public key
    Sender->>Sender: (enc, senderCtx) = SetupBaseS(pkR, info)
    Sender->>Sender: ct = senderCtx.Seal(aad, plaintext)
    Sender-->>Recipient: Send enc, ct, and required metadata
    Recipient->>Recipient: receiverCtx = SetupBaseR(enc, skR, info)
    Recipient->>Recipient: plaintext = receiverCtx.Open(aad, ct)
    Note over Recipient: If AEAD tag fails: reject, return no plaintext
```

Explanation:

1. Sender obtains the exact **`pkR`** via a trusted channel or verified PKI/pinning system.
2. `SetupBaseS` performs encapsulation and creates the encryption context, returning **`enc`**.
3. Sender uses **`Seal`** to encrypt plaintext and bind `aad`.
4. Receiver receives `enc`, `ct`, and metadata identifying suite/key/context.
5. `SetupBaseR` uses `skR` with `enc` to create the matching decryption context.
6. Receiver uses **`Open`** with identical `aad`; if AEAD authentication fails, reject the data.

RFC 9180 also provides a **single-shot `SealBase`/`OpenBase`** interface when sealing a single message without directly managing contexts in the application.

### 6.2. Why Must `enc` Accompany Ciphertext?

With common DHKEMs, Receiver needs the encapsulation data to reconstruct the KEM secret. If `enc` is lost, keeping `ct` and `skR` alone is generally **insufficient** to decrypt the HPKE message.

Conversely, `enc` **is not secret**; someone reading `enc` and `ct` without the matching `skR` still cannot decrypt when configurations and security assumptions hold.

Never confuse `enc` with "an AES key encrypted under RSA." HPKE defines a specific KEM and key schedule; `enc` in DHKEM typically represents an ephemeral public key, not necessarily the bytes of a DEK.

### 6.3. How Do `info` and `aad` Differ?

| Property | `info` | `aad` |
| --- | --- | --- |
| Where is it supplied? | **Setup / key schedule** | **Each Seal/Open call in AEAD** |
| Typical purpose | Separates protocols, sessions, and usage contexts | Authenticates per-message metadata |
| Is it encrypted? | Not protected for secrecy by HPKE | Not encrypted; authenticated alongside ciphertext |
| What happens if mismatched? | Contexts diverge; decryption generally fails | AEAD tag is invalid and Open must fail |
| Replaces authorization? | **No** | **No** |

Example deterministic context definition:

```text
info = canonicalEncode(
  protocol = "billing-file-hpke",
  protocolVersion = 1,
  hpkeMode = "base",
  purpose = "wrap-dek"
)

aad = canonicalEncode(
  tenantId = trustedTenantId,
  fileId = trustedFileId,
  encryptionFormat = 2
)
```

Use a **deterministic byte format** (e.g., fixed-length field encoding or versioned canonical serializer); never concatenate strings ambiguously like `tenantId + fileId` if distinct value pairs could yield identical bytes.

Never put secrets inside `info` or `aad` thinking HPKE will hide them. If metadata must stay confidential, encrypt it as **plaintext**.

### 6.4. Integrity Guarantees Do Not Mean Anti-Replay

An attacker can resend **intact** a previously created valid `enc + ct` packet. AEAD will still authenticate successfully because the ciphertext was unaltered.

For example, a "bank transfer" API receives a valid HPKE instruction lacking a message ID, business nonce, or idempotency key. An attacker resending the exact ciphertext multiple times can trigger duplicate transaction processing.

Thus, applications need dedicated **anti-replay**: message IDs, verified expirations/timestamps, business-layer sequences, processed state, or database-enforced idempotency. Even when a message ID sits in AAD, the system must **persist/check state** to reject reuse.

## 7. Context, Sequence Number, and Nonce in HPKE

HPKE does not ask the application to invent an arbitrary AES-GCM nonce for each `Seal` when using a proper **HPKE context**. Instead, the key schedule derives a **base nonce**, and each context manages a **sequence number** to compute per-message nonces.

Conceptually, for an AEAD nonce of length `Nn` bytes:

\[
\text{nonce}_i = \text{base\_nonce} \oplus \mathrm{I2OSP}(i, Nn)
\]

Where `i` is the context's sequence number and `I2OSP` converts the integer to a fixed-length byte string per specification.

### 7.1. Rules That Must Never Be Violated

- **Never reset the sequence number to 0 and reuse the same context/AEAD key** to encrypt new messages.
- **Never share a sender context unsafely** across workers/threads/processes, which causes sequence number collisions.
- **Never restore a snapshot of an old context** after a crash/restart if doing so can cause nonce reuse.
- **Never bypass sequence number limits** enforced by the library.
- For a single message, prefer the **single-shot API** if provided by the library; each call creates a fresh context per standard rules.
- For multi-message streams, design ordering, delivery, message framing, per-chunk authentication, and duplicate/reorder handling at the application layer.

If an application encrypts a large file in multiple chunks using one HPKE context, it must fully account for nonce sequencing, AEAD limits, chunk-position binding, and missing/reordered chunk detection. In many storage systems, **HPKE wrapping a DEK + dedicated object/file AEAD** is easier to govern.

### 7.2. A Context Is Not an Infinitely Usable Key

A context holds cryptographic state—including key, base nonce, and sequence number—and should not be treated as an object to serialize/restart arbitrarily or hold forever. The system must:

1. Know **how many messages** each context handles and when it ends.
2. Enforce operation-count and message-size limits per suite/AEAD.
3. Avoid sharing contexts across unrelated tenants, sessions, or scopes.
4. Never log or copy internal context secrets for debugging.
5. Clear/dispose contexts when no longer needed; never claim a JVM/runtime erases every copy of secrets from memory.

## 8. How HPKE Connects to DEK, KEK, and Envelope Encryption

HPKE fits an important **key management** scenario: sending a **random DEK** to a recipient using their public key, then encrypting large data with a dedicated AEAD.

Distinguish clearly:

- **Receiver public key `pkR`:** used for HPKE encapsulation, **not a DEK**.
- **Receiver private key `skR`:** used for decapsulation, protectable in KMS/HSM if the solution supports HPKE properly.
- **KEM secret and HPKE internal AEAD key:** derived by the key schedule; never repurposed arbitrarily as an application DEK.
- **File DEK:** random symmetric key encrypting the file with a separate AEAD, placed in the **plaintext of an HPKE message** for secure delivery.
- **KEK:** if an organization uses a key layer wrapping DEKs in KMS, that is a broad concept; HPKE provides one public-key way to protect/encapsulate a DEK, yet **does not imply a fixed symmetric key named KEK**.

### 8.1. The "HPKE Wrapping a DEK" Flow

```mermaid
flowchart TD
    SRC["Sender: file to encrypt"] --> ENC["AEAD encrypts file with random DEK"]
    RAND["CSPRNG: fresh DEK"] --> ENC
    RAND --> HPKE["HPKE SealBase(pkR, info, aad, DEK)"]
    PUB["Authenticated Receiver public key"] --> HPKE
    HPKE --> WRAP["enc + ctDek (HPKE-protected DEK)"]
    ENC --> FILE["data ciphertext + nonce + tag"]
    WRAP --> STORE[("Storage")]
    FILE --> STORE
    STORE --> READ["Receiver reads metadata"]
    PRIV["Protected Receiver private key"] --> UNWRAP["HPKE OpenBase: recovers DEK"]
    READ --> UNWRAP
    READ --> DDEC["AEAD decrypts file"]
    UNWRAP --> DDEC
    DDEC --> OUT["File plaintext for authorized party"]
```

Concrete steps:

1. Select or generate a policy-compliant **random DEK**; encrypt the file with AEAD using a compliant nonce and AAD for the **file encryption layer**.
2. Select an approved HPKE suite, appropriate mode, and `pkR` for the right recipient.
3. Compute `(enc, ctDek) = SealBase(pkR, info, aadForWrapping, DEK)`; `ctDek` is the ciphertext of the **DEK bytes**, not the file.
4. Store file ciphertext, file tag/nonce, `enc`, `ctDek`, suite/mode, recipient key reference, and version metadata.
5. When reading, Receiver authenticates the user and object permissions, accesses `skR` inside a secure boundary, runs HPKE OpenBase to recover the DEK, then decrypts and authenticates the file.
6. Release plaintext only when **both the HPKE step and file-layer AEAD** succeed and authorization passes.

**Never store the plaintext DEK** alongside `enc`, `ctDek`, or file ciphertext. Never send `skR` to Sender "to reduce API calls."

### 8.2. Example Metadata

```json
{
  "formatVersion": 1,
  "payload": {
    "algorithm": "AES-256-GCM",
    "nonce": "<base64-file-nonce>",
    "ciphertextAndTag": "<base64-file-ciphertext>",
    "aadSchema": "document-v1"
  },
  "dekRecipient": {
    "recipientKeyId": "billing-recipient-key-v4",
    "hpkeMode": "base",
    "kemId": "0x0020",
    "kdfId": "0x0001",
    "aeadId": "0x0002",
    "enc": "<base64-hpke-enc>",
    "ctDek": "<base64-hpke-encrypted-dek>"
  },
  "objectId": "doc-9041",
  "tenantId": "tenant-15"
}
```

This is an **illustrative** structure. It is not a mandatory RFC 9180 on-wire format; text attributes and `<base64-...>` values are placeholders. In real implementations, specify byte encodings, versioning, suite allowlists, `info`/`aad` construction, trusted metadata validation, and atomic writes of data and metadata.

### 8.3. Must the Receiver Private Key Reside in an HSM?

Not every scenario mandates it, yet for high-sensitivity data, protecting the private key in a KMS/HSM or trusted hardware should be considered.

**Critical integration warning:** not every KMS/HSM provides an **RFC 9180 HPKE API**. A `Decrypt` API supporting RSA-OAEP or "asymmetric decrypt" **does not automatically** mean it can decapsulate an HPKE X25519 `enc`. Verify:

- The provider/library genuinely supports the **specific KEM and mode/suite**.
- Whether the private key stays inside the trusted module across the entire decapsulation/HPKE API.
- Export/import conditions, call permissions, logs, redundancy regions, and recovery procedures.
- Where the plaintext DEK appears after HPKE Open; if returned to the application, protect memory and runtime permissions accordingly.

If an HSM only exposes raw ECDH operations, assembling HPKE yourself demands **full** compliance with RFC 9180 encodings, validation, KDF, and key schedule; prefer libraries/providers with tested standard support.

## 9. Sending One DEK to Multiple Recipients

Suppose a file needs to be read by three services: **Billing**, **Audit**, and **Archival**. You can encrypt **the file once** with a random DEK, then create **three HPKE-wrapped DEKs**—one for each authenticated public key.

```text
                             +--> HPKE(pkBilling, DEK) --> enc1 + ctDek1
File --AEAD(DEK)--> Ciphertext
                             +--> HPKE(pkAudit, DEK)   --> enc2 + ctDek2
                             +--> HPKE(pkArchive, DEK) --> enc3 + ctDek3
```

Store per recipient:

- Recipient key ID and matching version.
- Deterministic mode, suite, and `info`/AAD schema.
- Separate `enc` and `ctDek`; never reuse encapsulation/context across recipients.
- Private key usage policy, retention, and mechanism for rotating recipient keys.

**Revoking one recipient** by deleting their `ctDek` entry **cannot make them forget a DEK** they already decrypted earlier. If a DEK was shared and future read access must be completely cut off, evaluate generating a **new DEK, re-encrypting the file, and wrapping the new DEK only for remaining authorized recipients**. Copies of plaintext/ciphertext already obtained by that recipient must also be addressed outside cryptography.

A file encrypted with **a single DEK shared across multiple recipients** has a larger blast radius: if any recipient leaks the DEK, the file can be decrypted. For data needing granular access control or tenant isolation, DEK/file scopes may need to be split.

## 10. Java-Oriented Programming Example

Java provides cryptographic primitives via JCA/JCE, yet **never assume `Cipher.getInstance("HPKE")` is an RFC 9180 HPKE API universally available on every JDK/provider**. When using HPKE, pick a public library/provider supporting RFC 9180 and the intended suite, verified with interoperability test vectors. Never build production HPKE by gluing `KeyAgreement`, `Mac`, and `Cipher` together while skipping the standard key schedule.

The following is **Java-style pseudocode**, not targeting a specific library API and **not compilable as-is**. Its purpose is to show how an application should separate key authentication, metadata, and authorization:

```java
// PSEUDOCODE: HpkeLibrary and KeyDirectory represent a real library's API.
HpkeSuite suite = approvedSuite(
    "DHKEM(X25519,HKDF-SHA256)",
    "HKDF-SHA256",
    "AES-256-GCM"
);

// Fetch Receiver's public key from an authenticated/pinned directory.
RecipientPublicKey recipientKey = keyDirectory.getVerifiedKey(
    "billing-recipient", "version-4"
);

// Business AuthZ must run before generating sensitive outputs.
authorizeSenderToShareFile(currentIdentity, fileId, "billing-recipient");

// Context bytes must be deterministically formatted and versioned.
byte[] info = canonicalEncode("billing-hpke-wrap", 1, suite.id());
byte[] aad = canonicalEncode(tenantId, fileId, "dek-wrap-v1");

// Application DEK generated randomly via an appropriate service/workflow.
byte[] dek = secureKeyService.generateNewAes256Dek();

// Encrypt file with dedicated AEAD; save nonce/tag/metadata for reading back.
EncryptedPayload encryptedFile = fileAead.encryptWithFreshNonce(
    dek, plaintextFile, canonicalEncode(tenantId, fileId, "file-v1")
);

// HPKE uses recipient public key to encrypt the DEK bytes.
HpkeSealed hpkeEnvelope = hpkeLibrary.sealBase(
    suite, recipientKey.publicKey(), info, aad, dek
);
// hpkeEnvelope.enc(): encapsulated KEM value
// hpkeEnvelope.ciphertext(): ciphertext and tag holding the DEK

saveAtomically(
    fileId, encryptedFile, recipientKey.id(),
    suite.id(), hpkeEnvelope.enc(), hpkeEnvelope.ciphertext()
);
clearOwnedSecretBuffersIfPossible(dek);
```

On the Receiver side:

```java
// PSEUDOCODE: verify file and key permissions before decrypting.
authorizeReceiverToReadFile(currentIdentity, fileId);

EncryptedRecord record = loadRecord(fileId);
HpkeSuite suite = approvedSuiteById(record.hpkeSuiteId());

// Key reference and tenant must come from validated metadata.
RecipientPrivateKeyHandle handle = keyStore.getAuthorizedPrivateKeyHandle(
    currentIdentity, record.recipientKeyId()
);

byte[] info = canonicalEncode("billing-hpke-wrap", 1, suite.id());
byte[] aad = canonicalEncode(record.tenantId(), fileId, "dek-wrap-v1");

byte[] dek = hpkeLibrary.openBase(
    suite, handle, record.enc(), info, aad, record.ctDek()
);
// If HPKE Open fails: abort processing; return no DEK/detailed feedback.

byte[] plaintext = fileAead.decryptAndVerify(
    dek, record.fileCiphertext(), record.fileNonce(),
    canonicalEncode(record.tenantId(), fileId, "file-v1")
);
// If file AEAD fails: abort processing; return no plaintext.

clearOwnedSecretBuffersIfPossible(dek);
return plaintext;
```

### 10.1. What the Example Intentionally Does Not Re-Implement

- KEM/KDF/AEAD algorithms, public-key and `enc` validation, key schedule, nonce sequence, exporter secret: **a compliant HPKE library must handle these**.
- Distribution and authentication of `pkR`, authentication of `pkS` in Auth mode, tenant/file authorization.
- Storage of `skR`, key handles, IAM/KMS grants, auditing, and incident response workflows.
- Centralized error handling, message size limits, rate limiting, anti-replay, anti-downgrade.
- Transactionality/atomic writes of data and metadata.
- Memory management for DEKs, private keys, or plaintext in the JVM; `Arrays.fill` on app buffers **cannot guarantee** erasing every copy in library/JVM/native memory.
- Backups/recovery for data and corresponding private keys.

Use **RFC 9180 test vectors**, test corrupted/mismatched inputs, test interoperability, and verify suite policies before going to production. A test suite that only checks "encrypt then decrypt works" using the same implementation is not enough to claim standard compliance.

## 11. Key Authentication and Identity Management

### 11.1. Who Guarantees `pkR` Belongs to the Right Recipient?

HPKE protects the message for **whatever public key is supplied**. If a system takes `pkR` from an attacker-controlled JSON payload and encrypts, HPKE will cryptographically protect the data **for the attacker**.

Trusted sources are required:

- Certificates, PKI, signed key directories, pinned fingerprints, or authenticated key distribution mechanisms.
- Binding `keyId`, key version, owner, tenant, purpose, and key status.
- Approved key-change channels, logs, and freshness/anti-rollback checks.
- Algorithm/format/key-tier validation and policy checks when importing public keys.

**Never confuse** a properly formatted public key with a public key **belonging to the right identity**. Curve validation is just one step of cryptographic security and does not solve identification.

### 11.2. Who Guarantees `pkS` Belongs to the Right Sender in Auth Mode?

Receiver must fetch and verify `pkS` from a trusted source, then bind it to an identity and authorization to perform the action. If a sender attaches an arbitrary `pkS` and Receiver accepts it simply because Open succeeds, sender authentication is defeated.

Auth mode does not inherently provide **non-repudiation** like a digital signature serving as proof to third parties. For actions needing evidence of who approved or signed a document or transaction, evaluate appropriate electronic/digital signature mechanisms outside HPKE.

### 11.3. How Do Digital Signatures Differ from HPKE?

| Need | HPKE | Digital Signature |
| --- | --- | --- |
| Keep message confidential for recipient | **Yes**, with proper suite/mode and keys | **Not** the goal of a signature |
| Detect ciphertext modification | **Yes** via AEAD | Signature verifies the signed content |
| Authenticate Sender using static key | **Yes in Auth/AuthPSK** under assumptions and authenticated keys | **Yes** when verifying signature and trusted public key |
| Independently verifiable proof for third parties | **Not provided by itself** | Can provide signature proof under a trust system |
| Prevent eavesdropping on ciphertext | **Yes**, within HPKE's security model | **No**: signatures do not encrypt content |

Some applications **combine HPKE and digital signatures**, yet must standardize signing/encryption order, signed metadata, key handling, anti-replay, and verification policy. Never treat an "auth=true" flag as equivalent to a signature.

## 12. HPKE Key Lifecycle in Production Systems

For Receiver, the **private key `skR`** is a critical cryptographic asset. In Auth mode, Sender's **`skS`** also needs protection; in PSK/AuthPSK, the **PSK** has its own lifecycle.

| Stage | Required Practice | Evidence/Check |
| --- | --- | --- |
| **Key generation** | Generate KEM key pair via approved library/KMS/HSM, proper CSPRNG, selected suite | Creation log, type/alg/key ID, provider config |
| **Public key provisioning** | Distribute `pkR`/`pkS` via trusted channel; verify identity and scope | Cert/pinning/directory record, approval ticket |
| **Private key storage** | Keep `skR`/`skS` in trusted environment; restrict export and read access | Key-store policy, inventory, access restrictions |
| **Usage** | Allow only valid operations; verify tenant/owner, rate limits, restrict modes/suites | API and authorization logs, denied-permission tests |
| **Rotation** | Create new key pair, distribute new public key, switch new writes, retain old read path when needed | Migration plan, key version, historical decryption tests |
| **Revocation** | Stop trusting compromised/expired public keys, revoke private key permissions, invalidate credentials | Disable/revoke events, directory/policy updates |
| **Recovery** | Ensure historical data remains decryptable in DR within trust boundaries | Ciphertext restore and private-key access drills |
| **Destruction** | Inventory dependent data/backups, approve destruction, confirm completion | Inventory, retention records, destruction logs |

### 12.1. Rotating Receiver Keys Differs from Rotating DEKs

When Receiver rotates from `(pkR-v1, skR-v1)` to `(pkR-v2, skR-v2)`:

- **New messages** should use `pkR-v2` after Sender authenticates the new key.
- **Old messages** sent to `pkR-v1` generally need `skR-v1` to decapsulate; `skR-v2` does not decrypt old `enc` values.
- If ciphertexts/files are kept for years, plan to **unwrap old DEKs and re-wrap them under the new public key** within a trusted boundary.
- Never destroy `skR-v1` while data or backups must still be read with it.

In an **HPKE wrapping DEK** architecture, **DEK re-wrapping** can be done without re-encrypting the file because the DEK bytes stay unchanged. However, if the **DEK leaked**, rewrapping with a new public key alone **does not make data encrypted under that DEK safe**; evaluate creating a new DEK and re-encrypting the file.

### 12.2. Risk of `skR` Compromise and Secrecy of Past Messages

In Base mode using a long-lived Receiver private key, if an attacker **recorded `enc` and ciphertext** earlier and later steals **`skR`**, they may be able to decrypt the corresponding historical messages. **Do not assume HPKE Base has forward secrecy against long-term Receiver private key compromise.**

Risk-reduction measures based on needs:

- Shorten private-key active/usable lifetimes per design.
- Limit data scope and retention duration protected by any single key pair.
- Separate keys by application, tenant, or data group.
- Design migration/re-encryption for long-lived data.
- If stronger forward secrecy is required, consider an interactive key-exchange protocol or an analyzed architecture providing that property.

Never label a system "forward secure" merely because Sender creates an ephemeral key per send in DHKEM.

### 12.3. Sender Keys and PSKs Also Require Rotation

With Auth/AuthPSK, compromising `skS` creates the risk of **Sender impersonation** on new messages. Revoke `pkS` from trusted directories, provision a new key, and investigate authentication history. With PSK/AuthPSK, a leaked PSK requires rotating PSK, `psk_id`, and distribution scope, and assessing who held that secret.

Key management must address **sender, receiver, and additional secrets**, not just `skR`.

## 13. HPKE Key Storage, Backup, and Recovery

### 13.1. Losing a Private Key Can Cause Data Loss

If HPKE ciphertext and `enc` are saved but **`skR` is gone**, Receiver normally cannot recover the KEM secret with a new key pair. Losing use of `skR` can permanently block unwrapping dependent DEKs and data.

Therefore, ciphertext backups **must be paired with a private-key availability plan**:

- Does the KMS/HSM provider offer tested redundancy, replication, escrow, or recovery mechanisms?
- How can a non-exportable key be recovered while still respecting security architecture?
- What is the break-glass/quorum procedure if primary admin accounts lose access?
- Which historical key versions are still required to read snapshots/backups?
- Has decrypting legacy data from backups been tested in an actual DR environment?

**Never store plaintext private keys alongside ciphertexts** just to make restores convenient. Systems must control where copies exist, who can use them, and recovery evidence.

### 13.2. Multi-Region and Provider Migration

Never assume identical key aliases in two regions represent the same `pkR/skR` pair. If another region only has a **public key with the same name** but a different private key, it will not decrypt `enc` generated for the old key.

When migrating:

1. Verify the recovery path of `skR` or use the source key inside a trusted environment.
2. Create/provision the new `pkR`, authenticated for all Senders.
3. If needed, unwrap DEKs protected by the old key and re-wrap with the new public key.
4. Reconcile objects, backups, key IDs, versions, suites, and retention.
5. Rehearse reading historical data before revoking/destroying source keys or permissions.

### 13.3. Cryptographic Erasure Requires Scoping

Destroying `skR` can make old HPKE packages unopenable, **provided** no copies of the private key, plaintext DEKs, differently wrapped DEKs, or other plaintext remain. If Receiver already decrypted and stored DEKs/plaintext elsewhere, destroying `skR` **cannot erase those copies**.

Before destruction, verify backups, snapshots, retention, archival obligations, and provider proof of key deletion status. A "schedule deletion" button often carries a waiting period and is not equivalent to immediate destruction.

## 14. Access Control and Auditing

Correct cryptography does not replace **authorization**. Permissions should be separated cleanly:

| Permission | Asset/Operation | Risk If Overly Broad |
| --- | --- | --- |
| **Publish recipient public key** | Publicly register authenticated `pkR` | Substitution can cause encryption for attacker |
| **Read protected object** | Fetch `enc`, ciphertext, and metadata | Can expose data when combined with key permissions |
| **Use recipient private key** | HPKE Decap/Open or equivalent API | Can decrypt many DEKs/objects sent to that key |
| **Manage key policy** | Grant/revoke permissions, change key state | Can self-elevate to use private key |
| **Export/backup key material** | Copy `skR/skS` if permitted | Expands attack surface and complicates revocation |
| **Review audit log** | Investigate key usage behavior | Needs no decryption permission |

In many architectures, `pkR` is **public**; keeping a public key secret does not replace authenticating the public key and restricting private-key usage permissions.

### 14.1. Events to Record

- Key pair creation, registration, rotation, revocation, or destruction.
- Who changed `pkR`, key IDs, certificates, or key directories, and under which approval.
- Decap/Open grants, policy changes, break-glass actions, export/import if permitted.
- Decryption or unwrap calls per API capability, identity, key reference, timestamp, outcome, and correlation ID.
- AEAD tag failures, unapproved suites, legacy versions, key ID mismatches, cross-tenant access, or anomalous decryption rates.
- Restores/migrations of keys and dependent data.

**Never log `skR`, `skS`, PSK, shared secrets, plaintext DEKs, or sensitive plaintext.** If Open happens inside the application where KMS has no visibility, the organization needs supplemental auditing at the application layer.

### 14.2. Anomalies Worth Alerting On

- A new Receiver public key registered without approval.
- Client proposing downgrade to weak/legacy suites or disallowed modes.
- A workload that normally reads a few objects suddenly invoking bulk Open calls.
- Data migration paths using `skR-v1` spiking unexpectedly after cutover.
- A private key handle accessed from staging instead of production.
- Absence of key usage logs during a period when the system was supposedly processing data.
- A Receiver key deletion request while inventory still shows numerous dependent `enc`/backups.

Every alert should have an owner, threshold, triage workflow, and evidence preservation; not every tag error is an attack, yet sudden spikes must never be ignored.

## 15. HPKE Design Risks and How to Prevent Them

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| **Trusting `pkR` supplied by untrusted client/channel** | Sender encrypts data for attacker-substituted public key | Authenticate key directory/certificate; pin/bind key ID and identity |
| **Using Base mode as proof Sender is authenticated** | Anyone holding `pkR` can craft valid ciphertext | Use Auth/PSK when suited and enforce identity/authorization |
| **Accepting arbitrary `pkS` in Auth mode** | Claims "authenticated" without binding real Sender | Verify `pkS` from trusted source and check permissions |
| **Stitching ECDH + HKDF + AES-GCM manually and calling it HPKE** | Wrong key schedule/encoding/domain separation; incompatible or insecure | Library supporting RFC 9180, test vectors, and auditing |
| **Misusing context, resetting counter/reusing nonce** | Can break AEAD security guarantees | Let library manage sequences; follow proper context lifecycle |
| **Uncontrolled `info`/AAD schemas** | Decryption failures or cross-scope confusion | Canonical encoding, versioning, trusted-source values |
| **Ignoring tag failures on Open** | Accepting tampered/corrupted data | Fail closed; never process plaintext prior to authentication |
| **Lacking anti-replay** | Valid old messages can be replayed multiple times | Idempotency, message IDs, and processed state |
| **Not restricting suites/modes** | Downgrade or non-compliant fallbacks | Allowlists, versioning, and proper metadata binding |
| **Sharing `skR` across multiple tenants/environments** | Key compromise has wide blast radius | Separate key scopes, workloads, and governance by risk |
| **Assuming non-exportable means unabusable** | Workload with Open permission can decrypt numerous DEKs | Least privilege, rate limiting, auditing, and monitoring |
| **Destroying old `skR` before backups are migrated** | Unable to open historical DEKs | Key inventory, test restores, and destruction approvals |
| **Rewrapping only when DEK leaked** | Old DEK can still decrypt ciphertext | Rotate DEK and re-encrypt exposed data |
| **Deleting only HPKE-wrapped DEK to revoke a recipient** | Recipient may still retain previously decrypted DEK | Rotate DEK/re-encrypt as needed; handle off-crypto copies |
| **Treating HPKE as quantum-resistant by default** | Misjudges risks to long-lived stored data | Evaluate actual KEM/suites and appropriate PQ/hybrid roadmaps |

### 15.1. A Brief Threat Model

Suppose a system stores `enc + ctDek + fileCiphertext` in a database, and `skR` in an HSM or key service:

- **DB stolen:** attacker gets ciphertext, `enc`, and metadata, yet cannot feasibly unwrap the DEK unless key material/KMS permissions were also compromised.
- **Key directory altered:** Sender could encrypt the DEK for a forged public key; key distribution paths must be protected.
- **Receiving workload compromised:** attacker can call valid Open and obtain DEKs/plaintext if runtime holds permissions; an HSM cannot fix authorization flaws.
- **`skR` compromised:** attacker with previously stored `enc`/ciphertexts can decrypt old DEKs; assess historical data and backups.
- **Ciphertext modified:** Open/AEAD must detect tampering, while anti-replay and denial-of-service protections are needed at the application layer.
- **DEK exposed after Open:** rotating the HPKE key pair only protects future wraps and does not invalidate already-copied DEK bytes.

Security reviews must treat **source data, keys, permissions, metadata, network, and logs** as a single unified system.

## 16. Case Study: Sharing Documents Between Two Services

**ReportService** generates reports and must send them to **ArchiveService** for long-term archival. The two services reside in different deployment zones; ArchiveService publishes `pkArchive-v3` via an authenticated key directory.

### 16.1. Design Choices

**Requirements:**

- Sensitive reports cannot be read if an attacker only compromises object storage.
- ArchiveService is the legitimate recipient; Sender needs no private key.
- Receiver keys can be upgraded without losing read access to stored reports.
- Decryption callers are access-controlled with audit trails.
- ReportService must be certain ArchiveService is the right partner; ArchiveService must verify origin and prevent duplicate processing.

**Approach:**

1. ReportService authenticates `pkArchive-v3` via the trusted directory/PKI.
2. ReportService generates a fresh DEK, encrypting the report with AES-GCM using a compliant nonce and AAD bound to `reportId`/`tenantId`.
3. ReportService invokes HPKE `SealBase` to wrap the DEK using an approved suite, protocol-bound `info`, and report-bound `aad`.
4. ReportService sends/stores `enc, ctDek, ciphertextFile, nonceFile, tagFile, formatVersion, suite, recipientKeyId`.
5. ArchiveService authenticates the Sender request at the API layer or uses Auth mode with an authenticated `pkS`, while verifying **report permissions and anti-replay state**.
6. ArchiveService uses its managed private key to Open HPKE, then decrypts the file; on tag or authorization failure, returns no plaintext.
7. Key inventory tracks reports relying on `skArchive-v3`, retention, owners, and restore test schedules.

### 16.2. Resolving the Sender Authentication Question

If ReportService and ArchiveService already enforce **mTLS, workload identity, and service-layer authorization**, Base mode can fit **if the threat model and design guarantee** that content is accepted only from valid Senders.

If messages can sit in a queue/storage and be processed asynchronously later, the fact that mTLS existed on one hop **is not sufficient** to prove who originally created the ciphertext. ArchiveService may need Auth mode, digital signatures, or signed/verified origin metadata tied to business permissions.

### 16.3. Receiver Key Rotation Scenario

ArchiveService prepares `pkArchive-v4`:

- Publish the new public key via a trusted channel with key version and validity.
- ReportService begins using v4 for new packets.
- Historical data with `enc` created for v3 still requires `skArchive-v3`.
- For long-retention documents, ArchiveService can **Open HPKE v3 to obtain the DEK and SealBase with v4**, updating the `enc + ctDek` entry without re-encrypting the file if the DEK and file cipher remain secure.
- Run restore tests from backups and reconcile versions before destroying v3.

If `skArchive-v3` or certain DEKs were compromised, rewrapping alone may not suffice; re-evaluate scope and DEK rotation/re-encryption.

## 17. Self-Check Exercises

**Q1.** Sender uses Base mode to encrypt an access-permission update packet to Receiver. Receiver decrypts it successfully and concludes "this packet definitely came from an admin." Is that conclusion correct?

**Hint:** No. Base mode does not authenticate Sender; anyone with Receiver's public key can craft a valid ciphertext. Sender authentication and authorization are needed at the protocol/app layer or by choosing an appropriate mode with an authenticated Sender key.

**Q2.** An application reads `pkR` from a client-submitted JSON request and calls HPKE Seal. The algorithm runs cleanly, yet is the goal "only partner B can read it" guaranteed?

**Hint:** No, because an attacker can replace `pkR` with their own key. Verify `pkR` from a trusted directory/certificate/pinning source and bind it to B's identity.

**Q3.** Receiver holds `skR` and ciphertext `ct`, yet loses the packet's `enc`. Under common DHKEMs, can Receiver reliably decrypt it?

**Hint:** No. `enc` contains the information needed to decapsulate. Always store/transmit full `enc` alongside ciphertext and required metadata.

**Q4.** An application serializes an HPKE sender context after Seal #50. After a restart, it restores an old state from Seal #20 and keeps sealing. Is this dangerous?

**Hint:** Yes. It can reuse the same nonce/sequence under the same AEAD key, breaking security. Never restore context arbitrarily; prefer one-shot APIs or standard library-supported state management.

**Q5.** An organization upgrades `pkR-v1` to `pkR-v2` and immediately deletes `skR-v1`. Backups still contain thousands of old `enc` entries. What risk arises?

**Hint:** Loss of ability to decapsulate packets created for v1 and inability to read historical DEKs/files. Rewrap/migrate and test restores before destruction.

**Q6.** A file shares one DEK across three recipients. Deleting recipient A's HPKE-wrapped DEK guarantees A can never decrypt the file again—true or false?

**Hint:** False. A may have kept the plaintext DEK or plaintext file earlier. When strong revocation is required for newer data versions, consider rotating the DEK, re-encrypting, and wrapping for remaining authorized recipients.

**Q7.** A team picks Auth mode and attaches a `pkS` self-declared by the Sender, then concludes Company X has been authenticated. Is this valid?

**Hint:** No. `pkS` must be fetched/verified by Receiver from a trusted source and bound to Company X's identity. Auth mode neither creates certificates nor equals digital signatures for third parties.

**Q8.** A system uses HPKE to wrap DEKs, yet the reader application can unwrap any file of any tenant. Is it secure?

**Hint:** Not yet. Restrict runtime permissions by workload/scope, enforce object/tenant authorization, rate limits, and auditing. Cryptography does not replace access control.

**Q9.** An attacker copies a valid `enc+ct` packet for a "create order" request and resends it multiple times. Does HPKE AEAD reject the replay automatically?

**Hint:** No. Check message IDs, expirations, idempotency keys, or processed state at the business layer. A valid ciphertext remains valid when replayed intact.

**Q10.** A dev team calls internal ECDH+HKDF+AES-GCM code "HPKE" without test vectors, without following the key schedule, and encoding `enc` in a custom format. Can they conclude RFC 9180 compliance just because all three algorithms exist?

**Hint:** No. HPKE standardizes the entire KEM, key schedule, modes, encodings, and context. Use standard libraries, test vectors, and interoperability testing.

## 18. Key Takeaways

- **HPKE is a hybrid encryption construction per RFC 9180:** **KEM** establishes a secret via public key, **KDF** derives keys/nonces, and **AEAD** encrypts and authenticates data.
- **`enc` must accompany ciphertext**, and Receiver needs the exact `skR` to decrypt. `enc` is neither a plaintext DEK nor a private key.
- **Base mode does not authenticate Sender.** PSK/Auth/AuthPSK add authentication factors under corresponding assumptions; identifying the sender requires verifying `pkS`/PSK and checking business permissions.
- **`info` binds setup context; `aad` binds per-message metadata.** Both require consistent encoding/versioning and never replace authorization.
- **Nonce and sequence number are security state of the HPKE context.** Never reset/reuse contexts arbitrarily; never ignore AEAD tag failures; enforce anti-replay at the application layer.
- **HPKE can wrap a DEK to implement envelope encryption**, while a separate AEAD encrypts files/objects. When recipients rotate keys, manage old keys or rewrap historical data; if a DEK leaks, re-encryption may be needed.
- **Protecting the private key and Open permissions is as critical as picking algorithms:** KMS/HSM, key directories, least privilege, rotation, auditing, and recovery drills are all essential design pieces.
- **Never implement HPKE from raw primitives** when standard libraries exist. Never assume HPKE provides post-quantum resistance, anti-replay, or digital signatures by default.

### References

- **RFC 9180 — Hybrid Public Key Encryption:** core HPKE specification defining KEM/KDF/AEAD, modes, setup, sequence/nonce, exporters, and test vectors.
- **RFC 5869 — HKDF:** basis for HKDF used by many HPKE suites.
- **NIST SP 800-57 Part 1:** key lifecycle principles, usage, cryptoperiods, and key risk governance.
- **NIST SP 800-38D:** security requirements for AES-GCM, including nonces/IVs and authentication.
- **OWASP Cryptographic Storage Cheat Sheet:** guidance on protecting data and selecting cryptographic primitives/mechanisms.
- **OWASP Key Management Cheat Sheet:** managing keys from generation, provisioning, storage, and usage to revocation/destruction.

This lesson covers general mechanisms and design decisions. In real implementations, verify exact RFC versions, library-supported suites, compliance mandates, KMS/HSM trust boundaries, formats, and system monitoring.
