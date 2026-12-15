# Key Wrapping in Transit — Protecting Key Material During Handoff

> **Chapter:** Key distribution  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understand the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connect symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing to design secure key-protection systems.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Accurately define **key wrapping** and explain why sending a secret over HTTPS is not enough to consider a **key distribution** workflow secure end-to-end.
2. Distinguish **key-to-be-wrapped**, **wrapping key/KEK**, **wrapped key blob**, **recipient identity**, **key transport**, and **key agreement**.
3. Compare key-protection methods in transit: **AES Key Wrap (RFC 3394)**, **AES Key Wrap with Padding (RFC 5649)**, **RSA-OAEP**, **HPKE**, KMS/HSM wrapping services, and TLS/mTLS channels.
4. Select an approach based on trust relationships: two systems sharing a KEK, sending to a recipient with a public key, protocol-level key agreement, or importing into an HSM without exporting raw keys.
5. Understand the required security properties: **confidentiality, integrity, recipient binding, key provenance, algorithm/key-use authorization, freshness, and auditability**.
6. Design a **key envelope** with versions, key identifiers, wrapping algorithm, metadata, and context sufficient for safe recipient unwrapping.
7. Use Java JCA with `Cipher.WRAP_MODE`/`UNWRAP_MODE` for AES-KW and RSA-OAEP in a controlled way, recognizing example limitations.
8. Handle technical failures: wrong key/recipient, wrong context, tampered ciphertext, algorithm downgrade, replay, key-import failure, KMS outages, and retries.
9. Connect key transport to **DEK/KEK**, KMS/HSM, zero-trust authorization, cryptoperiods, rewrap, rotation, revocation, and DR.
10. Build checklists/negative tests and explain when **not** to transmit keys, instead calling KMS/HSM or establishing an independent session key.

## 2. What Is Key Wrapping in Transit?

**Key wrapping** is the process of transforming **cryptographic key material to be transferred/stored** into a protected representation—often called a **wrapped key** or **encrypted key blob**—under the protection of a **wrapping key (KEK)** or a cryptographic mechanism specific to the recipient.

The goal is so an unauthorized party, even upon seeing the key's ciphertext, **cannot easily learn or alter the key** while still passing the chosen mechanism's authentication/integrity checks.

For example:

```text
Party A:
    DEK_A  = AES-256 key to send
    KEK_AB = shared, properly protected wrapping key
    EDK    = AES-KW(KEK_AB, DEK_A)

In transit:
    keyEnvelope = {version, alg, recipientId, kekRef, EDK, ...}

Party B:
    verify identity, permissions, metadata, and wrapping key
    DEK_A = AES-KW-UNWRAP(KEK_AB, EDK)
```

This is the **symmetric key transport** model. When no shared KEK exists, A can use **B's authenticated public key** to protect the DEK via RSA-OAEP/HPKE per a standard profile.

### 2.1. Why Is "Encrypting the Key Before Transfer" Still Incomplete?

A key-transfer workflow must answer:

- **Where and with what entropy was the key generated?**
- **Who is the authenticated recipient?** Is B genuinely the authorized endpoint?
- **Who is permitted to create, send, unwrap, import, and use the key?**
- **Where does the wrapping key reside?** Is it ever exported from HSM/KMS?
- **Which wrapping algorithm is used?** Does it verify integrity and prevent profile substitution?
- **What key type and purpose did the recipient receive?**
- **Were key version, scope, expiration, and policy checked?**
- **How are errors, retries, replays, compromises, or rollbacks handled?**
- **Under which trust boundary does the new key reside at the recipient?**

Merely calling `encrypt(secretBytes)` and emailing it leaves several of these questions unanswered.

### 2.2. Distinguishing Sending Keys From Sending Encrypted Data

**Data encryption:**

```text
plaintext document
    + DEK
    -> document ciphertext + tag + IV/nonce
```

**Key wrapping:**

```text
plaintext DEK
    + KEK or recipient public key
    -> wrapped DEK / encrypted key
```

Both outputs may be ciphertexts, yet they differ in **key usage, format, length, metadata, standards, and policies**.

## 3. Core Concepts

| Component | Role | Security requirements |
| --- | --- | --- |
| **Key-to-be-wrapped** | Key to transfer, usually a DEK/PSK or other permitted key | Sufficient entropy, exact algorithm, and key usage |
| **KEK / wrapping key** | Protects key material | Kept inside secure boundary; restrict export/Wrap/Unwrap |
| **Wrapped key blob** | Ciphertext of transported/stored key | Not treated as plaintext secret, yet still protect integrity/availability |
| **Recipient** | Authorized system receiving/using the key | Authenticate identity, policy, and trust domain |
| **Sender/distributor** | Party generating/wrapping and sending the key | Proper permissions, audit logging, no spoofing |
| **Key ID/version** | Reference to wrapping key or corresponding key material | Never treat aliases as sufficient proof of key version |
| **Wrapping algorithm** | E.g., AES-KW, AES-KWP, RSA-OAEP | Must be allowlisted and match key size/format |
| **Context/AAD** | Binds purpose, tenant, object, recipient if supported | Drawn from trusted source; does not replace authorization |
| **Transport channel** | TLS/mTLS, message bus, API, file exchange | Prevents channel eavesdropping/spoofing per model |
| **Key import/unwrap target** | Keystore, HSM, or application runtime | Permissions, state, and post-receipt exportability must be clear |

### 3.1. A Wrapped Key Is Not a "Hashed" Key

Hashes like SHA-256 cannot **recover** the original key. Key wrapping enables **authorized parties to recover the exact key** or import it into a cryptographic boundary without letting regular applications read raw keys.

Therefore:

```text
SHA256(key)                   -> digest; cannot unwrap
Base64(key)                   -> encoding; anyone can decode
AES-KW(KEK, key)              -> wrapped key; requires KEK to unwrap
RSA-OAEP(PK_B, key)           -> encrypted key; requires private key B
HPKE Seal(PK_B, info, key)    -> ciphertext; opened per exact mode/suite/context
```

Never name a variable `wrappedKey` for `Base64.getEncoder().encode(key)` and assume the key is protected.

### 3.2. A Wrapped Key Can Outlive the Transmission

A key blob can be:

- Transmitted over HTTPS to a recipient.
- Sent over a protected message queue.
- Stored in object metadata.
- Stored in a database alongside data ciphertext.
- Copied to backups/DR.
- Rewrapped from an old KEK to a new KEK.

Therefore, key wrapping security must account for **key custody upon receipt, storage, and historical retention**, not merely a few milliseconds on the wire.

## 4. Key Transport, Key Agreement, and Key Derivation

### 4.1. Key Transport

One party holds/generates a secret key and **transfers that key** to an authorized recipient under a cryptographic protection layer.

```mermaid
flowchart LR
    A["Sender holds DEK"] --> B["Wrap using KEK or recipient public key"]
    B --> C["Encrypted key envelope"]
    C --> D["Recipient verifies and Unwraps/Imports"]
    D --> E["Recipient authorized to use DEK per policy"]
```

RSA-OAEP key transport and symmetric key wrapping fall into this model.

### 4.2. Key Agreement

Two parties run a **shared-secret establishment protocol**, such as authenticated Diffie–Hellman or an ECDHE+KDF protocol. Session secrets can be derived **without either side directly sending a pre-generated DEK**.

```mermaid
flowchart LR
    A["Party A: key share / private state"] --> P["Authenticated key agreement + KDF"]
    B["Party B: key share / private state"] --> P
    P --> K["Protocol-appropriate traffic keys/session secret"]
```

In TLS 1.3, traffic keys are derived from the handshake's **key schedule**, not simply "the server sends an AES key via RSA". When studying key distribution, keep the **actual protocol model** clear.

### 4.3. Derivation From a Master Secret

A high-entropy master secret can use a standard KDF (like HKDF per RFC 5869) to derive child keys per purpose. This differs from "sending a DEK to B".

Example of the **domain separation concept**:

```text
master keying material
  -> HKDF(info="service-A|transport-wrap|v1") -> wrapping key
  -> HKDF(info="service-A|data-aead|v1")       -> data key
```

If the input is a weak password, HKDF does not create entropy. Never use `SHA256(password)` as a way to "generate a secure AES-256 KEK".

### 4.4. Choosing the Right Pattern

Before wrapping, ask: **Does B truly need to know the raw DEK?**

- If B only needs to run `Decrypt`, use **KMS/HSM APIs with key handles** without exporting keys.
- If A and B operate within the same trust domain, design **KMS grants** instead of transmitting keys.
- If B is in another domain, require an **authenticated recipient public key** or key agreement.
- If the secret is only for a transport session, use a **standard protocol with a key schedule**, never inventing a key-sending protocol.

**Avoid transferring raw keys if operations can remain inside a protected boundary.**

## 5. Threat Model for Key Transport

A design must resist relevant adversary types depending on requirements:

### 5.1. Passive Eavesdropper

The attacker captures packets/network traces/message buses. The goal is preventing them from reading the plaintext DEK.

Mechanisms: properly configured TLS, appropriate key wrapping, avoiding raw secrets in payloads and logs.

### 5.2. Active Man-in-the-Middle

The attacker can:

- Substitute the recipient's public key with one they control.
- Alter key envelopes or metadata.
- Downgrade algorithms.
- Replay old key blobs.
- Route tenant A's envelope to B.
- Stand up a fake endpoint mimicking a legitimate service name.

**Encrypting a DEK under an attacker-supplied public key provides zero confidentiality from the real recipient's perspective.** Public keys and endpoint identities must be authenticated.

### 5.3. Compromised Sender

If A is compromised, the attacker can send wrong keys, use off-policy algorithms, or exfiltrate the DEK **before wrapping**. Valid wrapping ciphertext does not prove A is a trusted source without proper **sender authentication and authorization**.

### 5.4. Compromised Recipient

If recipient B is compromised, the attacker can unwrap legitimately sent keys or abuse `Decrypt/Unwrap` permissions. Key wrapping cannot protect a secret **after it has been unwrapped** at a compromised endpoint.

### 5.5. Compromised KEK / Private Unwrapping Key

The attacker can read wrapped key blobs in logs, message archives, or backups and unwrap the keys. Rotating the KEK today **does not erase already-unwrapped keys**. Assess the compromise window and accessible objects.

### 5.6. Replay, Rollback, and Mix-Up

Even an integrity-protected key blob can be replayed from a **previously valid distribution**. Depending on the business case, the recipient must enforce:

- `distributionId` or transaction nonce.
- Authenticated `issuedAt`/`expiresAt` checked against a trusted clock.
- `keyMaterialVersion` and monotonic state if needed.
- Exact `tenant/object/service/purpose`.
- Rejecting revoked keys or old keys for **new encryption**.

**AES-KW does not provide anti-replay, expiration, or authorization on its own.**

## 6. Security Goals: More Than Confidentiality

| Property | Requirement | Contributing mechanisms |
| --- | --- | --- |
| **Confidentiality** | No unauthorized disclosure of DEK | AES-KW/KWP, RSA-OAEP, HPKE, KMS, TLS |
| **Integrity** | Detect tampering of wrapped key | KW/KWP checks, AEAD/key-wrapping protocols |
| **Recipient binding** | Only authorized recipient can open | Key identity, trust store, authenticated key selection |
| **Sender authenticity** | Sender is an authorized actor | mTLS, signatures, or appropriate authenticated protocol/mode |
| **Key provenance** | Know who generated key, from which RNG, for what purpose | Registry, signed evidence, KMS audits, attestation |
| **Key usage separation** | Key used only for right algorithm/operation | HSM/KMS policies, key attributes, application authorization |
| **Freshness / anti-replay** | No off-policy reuse of old key envelopes | Distribution IDs, revisions, authenticated TTL/state |
| **Availability** | Recipient can open when needed without DR loss | Key backups/replicas, key inventory, tested restores |
| **Auditability** | Trace actor, time, key IDs, decision | Logs containing no key material |
| **Revocation** | Block new usage when permissions/keys become invalid | IAM/grants, key state, encrypted key inventory |

A key-wrapping primitive **usually solves only part** of the table above. The rest belongs to the **key distribution protocol, permissions, and operations**.

## 7. Choosing a Wrapping/Transport Option

| Option | Appropriate conditions | Strengths | Watch out for |
| --- | --- | --- | --- |
| **AES-KW — RFC 3394** | Shared protected AES KEK; key material matches standard lengths | Purpose-built wrap design, integrity check | No arbitrary AAD; must bind context outside primitive |
| **AES-KWP — RFC 5649** | Need to support key material lengths not a multiple of 64 bits | Includes padding and length encoding | Provider support, format/version; does not imply sender auth |
| **RSA-OAEP** | Recipient has verified RSA public key | Only matching private key can decrypt | Message size limit, key/parameter checks, no default sender auth |
| **HPKE — RFC 9180** | Systems using KEM/KDF/AEAD/hybrid public-key workflows | Standardized hybrid envelope and context | Pick right mode/suite; Base mode does not authenticate sender |
| **KMS/HSM WrapKey/ReEncrypt** | Managed root key with policies/roles/auditing | Can avoid exporting KEK and sometimes rewrap server-side | Vendor semantics/quotas/permissions, recipient import |
| **TLS/mTLS** | Protecting channels between two endpoints | Encrypted channel + configurable peer authentication | Plaintext keys can expose at endpoints/logs/queues after TLS |
| **Authenticated key agreement** | Need session traffic keys without transferring an existing key | Key schedule and handshake properties | Standard protocol, proper identity/auth/rekey |

Never pick an algorithm just because "both are 256-bit". Consider **key type, recipient identity, trust boundaries, export policy, cryptoperiod, latency, HSM capabilities, and compliance**.

## 8. AES Key Wrap (AES-KW) per RFC 3394

**AES-KW** is a specialized mechanism to **wrap key data** using an AES KEK. RFC 3394 specifies the wrap/unwrap algorithm and integrity check for suitably sized key data.

### 8.1. Key Points to Remember

- Uses a properly protected **AES KEK** of valid AES length (128/192/256 bits).
- Input key data must be a **multiple of 64 bits**, and per standard RFC 3394 format at least **128 bits** (two 64-bit blocks).
- Output is normally **64 bits longer than input** due to the initial check value.
- Default initial value in RFC 3394 is **8 bytes `A6 A6 A6 A6 A6 A6 A6 A6`**.
- Unwrap must **verify integrity** and never return plaintext keys if the check fails.
- AES-KW is not an AEAD API offering arbitrary AAD like AES-GCM.
- Never substitute AES-KW for authorization, sender authentication, or replay management.

### 8.2. Size Examples

| Key data input | Input length | Standard RFC 3394 wrapped output |
| --- | ---: | ---: |
| AES-128 DEK | 16 bytes | 24 bytes |
| AES-192 DEK | 24 bytes | 32 bytes |
| AES-256 DEK | 32 bytes | 40 bytes |

These are **standard wrapped blob lengths**, excluding application envelope metadata, key IDs, signatures, or framing.

### 8.3. Integrity Check Has Scope

AES-KW detects blob modifications made without the KEK; however:

- Does not authenticate **recipient ID** or **key purpose**.
- Does not authenticate sender if both A and B hold the KEK.
- Does not prove the key came from a proper CSPRNG.
- Does not stop an attacker from replaying an **old valid wrapped key blob**.
- Does not provide **versioning, expiration, or auditing**.

A protocol protecting context can use an **authenticated outer envelope**, KMS encryption context if supported by API, or a properly designed AEAD/key-transport scheme. Do not invent an "AAD field" for RFC 3394 and assume it is authenticated.

### 8.4. Never Derive KEKs From Guessable Passwords

An AES-256 KEK derived from `SHA256("company-2026")` remains **weak in entropy**. Generate KEKs via KMS/CSPRNG/HSM per policy; if derived from a password, use an appropriate password KDF and evaluate actual security strength.

### 8.5. Unwrap Failures Must Fail Closed

When integrity checks fail, the API must return an **error**, never unverified key output. Never switch to ECB/CBC/NoPadding, truncate blobs, or try off-policy decryption "tricks" to "salvage" keys.

## 9. AES Key Wrap with Padding (AES-KWP) per RFC 5649

**AES-KWP** extends key wrapping to data whose length is **not necessarily a multiple of 8 bytes**, using standardized length encoding and padding.

### 9.1. Why Is KWP Needed?

Suppose you must wrap a **20-byte** protocol seed/secret. This input does not directly fit standard RFC 3394 AES-KW input requirements.

Never improvise:

```text
padding = append arbitrary zeros and assume fixed key length after unwrap
```

Instead, use **standardized AES-KWP** with exact format/protocol versioning and provider support.

### 9.2. Technical Points

- RFC 5649 specifies the **Alternative Initial Value (AIV)** and **Message Length Indicator (MLI)**.
- Trailing bytes are padded per standard rules; unwrap must verify **integrity, length, and padding**.
- For sufficiently short key data, RFC 5649 defines specific handling for a single 64-bit block after padding.
- Never silently swap `AES-KW` for `AES-KWP` simply because the names look similar.
- Align exact crypto provider transformations, key lengths, serialization, and key usage.

### 9.3. KWP Has No Arbitrary AAD

Like AES-KW, **do not assume AES-KWP authenticates tenant, recipient, key version, certificate fingerprint, or business purpose**. If the protocol needs those bindings, design an appropriate authenticated envelope/context layer.

### 9.4. Specify the Algorithm Explicitly in Metadata

An example schema:

```json
{
  "wrapAlgorithm": "AES-KWP-RFC5649",
  "kekRef": "kms://domain-a/wrapping-key-v3",
  "wrappedKey": "<base64-ciphertext>"
}
```

This is **illustrative metadata**, not a standard API. The receiver must check against a **trusted policy/registry**, never accepting arbitrary algorithms proposed by untrusted inputs.

## 10. AES-GCM or AEAD for Wrapping Keys: When Is It Appropriate?

Key material can be encrypted as a payload using an approved **AEAD** such as AES-GCM instead of AES-KW/KWP inside a dedicated protocol. However, this is a **different design** and must not be labeled RFC 3394.

### 10.1. Key Differences

| Factor | AES-KW/KWP | AES-GCM-based wrapping |
| --- | --- | --- |
| **Primitive** | Key-wrap per RFC 3394/5649 | AEAD over a payload consisting of key bytes |
| **External Nonce/IV** | Built-in standard IV/AIV mechanism | Must manage GCM nonces **unique per KEK** |
| **AAD** | No arbitrary AAD like AEAD | Supports AAD per API, if canonicalized properly |
| **Integrity** | Key-wrap integrity checks | AEAD tag verification |
| **Provider compatibility** | Wrap/Unwrap transformations/key types | Encrypt/Decrypt mode, key import/usage semantics |
| **Common pitfalls** | Confusing KW/KWP, unauthenticated metadata | Nonce reuse, tag bypass, context confusion |

### 10.2. Nonce Reuse Warning

Using **one AES-GCM KEK to wrap many DEKs** means many encryptions under the same KEK. Reusing **key+nonce** causes catastrophic loss of GCM guarantees. Never use static nonces or key IDs as nonces.

Use AEAD-based wrapping only after fully defining:

- Nonce construction and uniqueness across workers/restarts/DR.
- Canonical and versioned AAD.
- Tag length and verification.
- Output framing/serialization.
- Key usage/policy, KEK cryptoperiod, and usage limits.
- Error handling and replay protection where needed.
- Test vectors and provider interoperability.

**AES-GCM is strong, yet does not absolve you of nonce management.**

## 11. RSA-OAEP for Transporting DEKs to Recipients with Public Keys

When Sender does not share a symmetric KEK with Recipient, one option is **encrypting the DEK with the recipient's authenticated RSA public key**, using RSA-OAEP and an approved profile.

### 11.1. Conceptual Flow

```mermaid
sequenceDiagram
    autonumber
    participant A as Sender
    participant T as Trusted PKI / Key Registry
    participant B as Recipient
    A->>T: Fetch valid public key/certificate of B
    T-->>A: Verified public key + identity + usage
    A->>A: Generate DEK via CSPRNG/KMS
    A->>A: RSA-OAEP(PublicKey_B, DEK)
    A->>B: Envelope + RSA-OAEP encrypted DEK (over TLS)
    B->>B: Check sender/policy/recipient/key version
    B->>B: RSA-OAEP Decrypt using PrivateKey_B
    Note over B: Import/hold DEK within authorized boundary
```

### 11.2. Public Key Must Be Authenticated

RSA-OAEP protects the DEK for the **private key matching the public key used**. If an attacker substitutes B's public key with their own, ciphertext is encrypted for the attacker.

Therefore require:

- PKI/certificate chain validation or an appropriate trusted key registry.
- Exact identity/SAN/role and trust anchor.
- Key usage/algorithm/certificate validity per policy.
- Revocation/expiry handling and certificate rotation.
- Never disable certificate validation to work around temporary errors.
- Never reuse the same public key across all purposes if policy requires separation.

### 11.3. OAEP Parameters Must Match Exactly

Both sides must agree on:

- RSA modulus/key size per security policy.
- OAEP message digest, e.g., SHA-256.
- MGF1 digest, e.g., SHA-256.
- Label/PSource if used.
- Key usage, ciphertext format, and import semantics.
- Message length within RSA-OAEP limits.

**Do not assume `RSA/ECB/OAEPWithSHA-256AndMGF1Padding` uses identical MGF1 digests across all providers** without checking. In Java, pass an explicit `OAEPParameterSpec` when interoperability matters.

### 11.4. Size Limits

With RSA-OAEP, maximum message length per PKCS #1 is:

\[
mLen \leq k - 2hLen - 2
\]

Where `k` is the RSA modulus length in bytes, and `hLen` is the OAEP hash length in bytes.

Example for RSA-3072 (384 bytes) and SHA-256 (32 bytes):

\[
384 - 2\times32 - 2 = 318\ \text{bytes}.
\]

A 32-byte AES-256 DEK fits within that example limit. However, RSA-OAEP **is not a tool for encrypting large files**; encrypt data using DEK/AEAD, then protect the **DEK itself** with RSA-OAEP.

### 11.5. RSA-OAEP Does Not Authenticate the Sender

Anyone knowing B's public key can create an RSA-OAEP ciphertext for B. The recipient cannot deduce from successful unwrapping alone that **A is genuinely the authorized sender**.

You need a **sender authentication/authorization** layer, such as mTLS with verified peer identity, a signature over a canonicalized key envelope, or a protocol designed to provide that property.

### 11.6. No Automatic Forward Secrecy

If an attacker records RSA-OAEP encrypted DEKs and later compromises B's private unwrapping key, the attacker can decrypt those recorded key blobs without extra protection. **Public-key transport to a static key does not inherently provide forward secrecy**.

If the threat model requires stronger properties for session keys, consider authenticated key agreement/evaluated protocols instead of building custom RSA key transport.

## 12. HPKE: Hybrid Public-Key Key Transport

**HPKE (Hybrid Public Key Encryption, RFC 9180)** combines **KEM, KDF, and AEAD** into a well-defined, context-aware hybrid public-key encryption mechanism. It fits many use cases protecting small keying material/payloads for recipients with public keys.

### 12.1. Overview

```mermaid
flowchart LR
    A["Sender verifies PublicKey_Recipient"] --> B["KEM Encapsulate"]
    B --> C["enc + shared secret"]
    C --> D["HPKE key schedule (KDF + info + mode)"]
    D --> E["AEAD Seal(key material, aad)"]
    E --> F["Recipient: enc + ciphertext + metadata"]
    F --> G["KEM Decapsulate + key schedule"]
    G --> H["AEAD Open/verify"]
```

`enc` is KEM encapsulation data, not a plaintext DEK. The recipient must use the matching private key and exact suite/mode/context parameters to open the payload.

### 12.2. Modes Are Not Equivalent

RFC 9180 defines modes including **Base, PSK, Auth, and AuthPSK**. Authentication and binding properties depend on the mode and key/context management.

- **Base mode** does not authenticate the Sender.
- **Auth mode** provides sender authentication based on sender key material per spec, yet still requires properly trusting the sender's public key/identity.
- **PSK modes** must use appropriate PSKs and exact protocol context.
- Never slap on the label "HPKE" and claim all modes share identical confidentiality/authenticity/forward secrecy.

### 12.3. Protect the Right Recipient Key

Like RSA-OAEP, if B's public key is swapped, Sender creates encrypted key blobs for the attacker. Verify:

- Recipient public key/fingerprint.
- Trust store/certificate/registry entry.
- Key usage and algorithm suite.
- Recipient ID, key version, and expiration.
- Sender identity when needed.
- Protocol `info`/`aad` encoding and domain separation.

### 12.4. HPKE Does Not Replace Application Authorization

Even when HPKE Open succeeds, check whether the sender is allowed to distribute that **key type/purpose/tenant**. Cryptographically valid ciphertext proves neither business approval nor compliant key generation provenance.

### 12.5. KMS/HSM Support Can Vary

Not all HSM/KMS providers expose HPKE or identical KEMs. If B's private key is **non-exportable** in an HSM, check whether adapters support the operations/encapsulation format and internal key import. Avoid exporting B's private key to a plaintext file just to run an app-level HPKE library.

## 13. TLS/mTLS and Key Wrapping Are Two Different Layers

TLS protects the **transport channel between two endpoints** via session authentication/encryption. Key wrapping protects **key material under a wrapping key or recipient public key**, allowing wrapped key blobs to cross intermediaries or stay stored long-term without exposing raw keys to intermediaries.

```mermaid
flowchart LR
    A["Sender"] --> T["TLS to gateway"]
    T --> G["Gateway / TLS termination"]
    G --> Q[("Queue / event store")]
    Q --> B["Recipient over TLS"]
    A --> W["Wrap DEK for recipient"]
    W --> E["Encrypted key envelope"]
    E --> G
```

Sending a plaintext DEK over HTTPS alone can expose the DEK at **TLS termination, gateways, queues, APM logs, batch processors**, or other intermediate hops before reaching the true recipient.

Using wrapped DEKs over HTTPS ensures only the authorized recipient can unwrap—provided **KEKs/public keys and unwrap permissions** are properly managed.

### 13.1. When Might Plain TLS Be Sufficient?

A protocol may be valid transferring secrets inside an **end-to-end TLS/mTLS channel between two trusted processes**, without intermediate storage and satisfying key custody policies. Key wrapping is not mandatory on every connection.

Evaluate:

- Does TLS terminate at any proxy/gateway/sidecar?
- Can any intermediate process view raw keys after TLS termination?
- Must the recipient **store the key beyond the session**?
- Do queues/buffers/backups/traces hold payloads?
- Is the key allowed to be **exported/imported** between domains?
- Is long-term at-rest protection required for the key blob?

For store-and-forward or multi-hop flows, **object-level key wrapping** generally provides a clearer security boundary.

### 13.2. mTLS Does Not Authenticate the Provenance of a Historical Blob

mTLS authenticates two peers of a **TLS connection**. If an envelope passes through a queue and is read six months later, the reader never observed the original mTLS session.

For **channel-independent origin authentication**, you may need digital signatures over a canonical envelope, MACs in a vetted protocol, or trusted audit/provenance records.

### 13.3. Never Put Raw Keys in URLs, Logs, or Debug Headers

```text
GET /import?rawKey=<base64-plaintext-key>     # WRONG
X-Debug-DEK: <base64-plaintext-key>           # WRONG
queue payload {"dekPlaintext":"..."}          # WRONG
logger.info("key={} ", Base64(dek));          # WRONG
```

**Base64 does not encrypt secrets**: it only changes encoding and anyone can reverse it.

## 14. Authenticating Recipient and Key Provenance

### 14.1. Right Public Key Is Vital

Before sending a DEK to B via RSA-OAEP/HPKE, Sender must obtain the public key from a **protected trust store/PKI/key registry**, verifying:

1. Certificate chain/trust anchor or appropriate pinning/registry mechanism.
2. Exact recipient identity, service name, account/tenant, and environment.
3. Validity, revocation, and current policy.
4. Public key algorithm/key usage and crypto suite.
5. Stable recipient key ID/fingerprint.
6. Authority to distribute **that key type and purpose** to B.
7. Key rotation and retired public key lists.

If an attacker replaces B's public key with theirs, **RSA-OAEP still encrypts successfully, yet the DEK belongs to the attacker**.

### 14.2. Confidentiality Does Not Prove Sender Authenticity

Anyone knowing B's public key can craft an RSA-OAEP ciphertext for B. Similarly, **HPKE Base mode does not authenticate the Sender**. If B must only accept keys from A, require mechanisms such as:

- Authenticated peer identity via mTLS and permission mapping.
- Digital signature over a **canonical authenticated envelope**.
- Authenticated HPKE mode with proper trust binding.
- Origin MAC/evidence in a standardized protocol.

A valid signature **does not automatically prove** the sender had business approval to issue keys for that tenant/purpose.

### 14.3. Key Provenance and Attestation

High-assurance systems may require verifying:

- Key was generated by an approved RNG/HSM/KMS.
- Length and algorithm match policy.
- Source key was not exported against policy.
- Target HSM/secure enclave is approved.
- Unwrapped key is imported with proper usage/extractability.

Attestation requires **verifying certificate chains, nonces/challenges, freshness, and device identity** per provider docs; a JSON field `"trusted":true` is not proof.

### 14.4. Key Confirmation

Some protocols need confirmation that B received **the exact secret and transcript/identity**, usually via a key-confirmation MAC or standard protocol step. Never send the **plaintext DEK back** to prove correct receipt.

## 15. Designing a Versioned Key Envelope

A key envelope needs **wrapped bytes and metadata** so recipients choose the right algorithm, wrapping key, recipient identity, purpose, and enforce anti-replay.

```json
{
  "envelopeVersion": 1,
  "distributionId": "dist-2026-000184",
  "senderId": "billing-key-service",
  "recipientId": "archive-reader-prod",
  "keyPurpose": "decrypt-approved-invoices",
  "keyAlgorithm": "AES",
  "keySizeBits": 256,
  "wrapping": {
    "scheme": "RSA-OAEP",
    "oaepDigest": "SHA-256",
    "mgf": "MGF1",
    "mgfDigest": "SHA-256",
    "recipientPublicKeyRef": "pki://archive-reader-prod/key-2026",
    "wrappedKey": "<base64-rsa-ciphertext>"
  },
  "scope": {
    "environment": "production",
    "tenant": "tenant-42",
    "service": "invoice-archive"
  },
  "issuedAt": "2026-11-28T08:00:00Z",
  "expiresAt": "2026-11-28T08:10:00Z",
  "authEvidenceRef": "signed-envelope/event-184"
}
```

**This is an illustrative schema**, not an official wire format of an RFC/KMS; placeholders are not real keys. Critical fields can only be trusted when backed by signatures/MACs/cryptographic binding or a trusted integrity source.

### 15.1. Fields Requiring Authentication

| Field | Why it matters |
| --- | --- |
| `envelopeVersion` | Parse exact wire format |
| `distributionId` | Anti-replay/idempotency per protocol |
| `senderId`, `recipientId` | Right identities and permissions |
| `keyAlgorithm`, `keySizeBits`, `keyPurpose` | Prevent key type/usage confusion |
| `wrapping.scheme` and parameters | Prevent downgrade/profile mismatch |
| `kekRef` or recipient key reference | Avoid selecting wrong wrapping key |
| `wrappedKey` and `enc` if HPKE | Payload to unwrap |
| `tenant`, `environment`, `service` | Data and operational scope |
| `issuedAt`, `expiresAt` | Validity window, when authenticated with valid recipient clock/state |
| `authEvidenceRef`/signature | Provenance, auditing, and anti-spoofing |

### 15.2. Do Not Confuse Key Blob Integrity with Metadata Integrity

RFC 3394 AES-KW checks integrity of **wrapped key bytes**, with no arbitrary AAD. It does not protect `tenantId`, `senderId`, `recipientId`, or `expiresAt` in JSON.

If an attacker alters envelope headers while leaving the wrapped key intact, unwrapping may succeed while recipient/purpose are wrong. Require an **authenticated envelope protocol** or appropriately designed AEAD/KMS context.

### 15.3. Canonicalization

When signing/MACing JSON, resolve:

- Field ordering, whitespace, Unicode normalization.
- Duplicate keys, unknown critical fields, optional fields.
- Data types, Base64 variants, length limits.
- Algorithm version and encoding.
- Exact bytes signed/MACed.

Never assume `JSON.stringify(anyObject)` behaves identically across languages/versions. Use vetted canonical encodings/protocols.

### 15.4. Anti-Replay

An old wrapped blob with valid integrity can still be replayed. Fields `distributionId`, `issuedAt`, and `expiresAt` must:

- Be authenticated.
- Be checked by the recipient against persisted replay state/monotonic versions if needed.
- Be checked against key status and cryptoperiod.
- Never allow importing an old key as a newly active key against policy.

**Integrity does not imply freshness or authorized purpose.**

## 16. Symmetric Wrapping Flow Between A and B

```mermaid
sequenceDiagram
    autonumber
    participant A as Sender A
    participant K as HSM/KMS wrapping service
    participant Q as Queue/TLS
    participant B as Recipient B
    A->>A: Authenticate, authorize recipient/purpose
    A->>K: Wrap(DEK, approved KEK, scheme)
    K-->>A: Wrapped DEK + KEK reference
    A->>A: Build authenticated envelope + distributionId
    A->>Q: Publish channel-protected envelope
    Q->>B: Deliver envelope
    B->>B: Verify sender/recipient/scope/expiry/replay
    B->>K: Unwrap/import per exact key policy
    K-->>B: DEK handle or plaintext per API
    B->>B: Enforce key attributes, audit, cleanup
```

Never assume an actor with `Wrap` should also hold `Unwrap`; sender and recipient should have independent identities, grants, and key usages. Across organizations with separate trust boundaries, sharing a raw KEK creates a **large blast radius** if either side is compromised.

### 16.1. AES-KW Does Not Bind Metadata by Default

A valid AES-KW ciphertext can be moved from transaction A to transaction B if both share the KEK. The recipient must check **envelope provenance, recipient, tenant, purpose, version, and replay** before unwrapping/importing.

### 16.2. Importing Into an HSM Differs From Reading Bytes in an App

If the requirement is **never exposing plaintext DEKs outside HSMs**, the target must support importing wrapped keys directly into HSM/key handles. Unwrapping into the Java heap and then importing via a plaintext API can violate policy.

### 16.3. Still Use TLS/mTLS

Key wrapping does not replace all transport authentication/availability protections. TLS defends against sniffing unencrypted metadata, connection spoofing, spam/DoS (with ACLs/rate-limits), and enforces channel policies.

## 17. Public-Key Transport Flow Without a Shared KEK

When A wants to send a DEK to B outside the same KMS/trust domain:

1. B registers its public key/certificate via trusted provisioning.
2. A verifies B's public key and recipient identity/key usage.
3. A selects key algorithm/size and generates a scoped DEK via CSPRNG/KMS.
4. A uses **RSA-OAEP or HPKE** per approved profile to protect the DEK.
5. A attaches recipient key ID, purpose, tenant, distribution ID, and expiry to the envelope.
6. A authenticates envelope origin and transmits over a protected channel.
7. B verifies sender, policy, context, and replay before unwrapping/importing.
8. B uses its protected private key to open the DEK.
9. B enforces key attributes, restricts export, and logs audits.
10. Both parties manage key lifecycle, rotation, and incidents.

**When B rotates its RSA/HPKE private key**, old wrapped keys will not open with the new key. Retain the old key per retention or migrate/rewrap under an approved workflow.

## 18. Java JCA: AES Key Wrap / Unwrap

The Java 17 example below demonstrates `Cipher.WRAP_MODE` and `Cipher.UNWRAP_MODE` with the `AESWrap` transformation on a supporting JCA provider. This is **local example code**, not a production distribution protocol.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class AesKeyWrapDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private AesKeyWrapDemo() {}

    static SecretKey generateAesKey(int bits)
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(bits, RNG);
        return generator.generateKey();
    }

    static byte[] wrap(SecretKey kek, SecretKey dek)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AESWrap");
        cipher.init(Cipher.WRAP_MODE, kek);
        return cipher.wrap(dek);
    }

    static SecretKey unwrap(SecretKey kek, byte[] wrapped)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AESWrap");
        cipher.init(Cipher.UNWRAP_MODE, kek);
        return (SecretKey) cipher.unwrap(
            wrapped,
            "AES",
            Cipher.SECRET_KEY
        );
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        // Demo: production prefers KMS/HSM for KEKs.
        SecretKey kek = generateAesKey(256);
        SecretKey dek = generateAesKey(256);

        byte[] wrappedDek = wrap(kek, dek);
        SecretKey recovered = unwrap(kek, wrappedDek);

        byte[] originalBytes = dek.getEncoded();
        byte[] recoveredBytes = recovered.getEncoded();
        try {
            if (!MessageDigest.isEqual(
                    originalBytes, recoveredBytes)) {
                throw new GeneralSecurityException(
                    "Unwrapped DEK mismatch");
            }

            System.out.println("AES-KW round-trip verified");
            System.out.println("Wrapped length: " + wrappedDek.length);

        } finally {
            // Best effort: does not guarantee clearing copies in JCA/JVM.
            if (originalBytes != null) {
                Arrays.fill(originalBytes, (byte) 0);
            }
            if (recoveredBytes != null) {
                Arrays.fill(recoveredBytes, (byte) 0);
            }
        }
    }
}
```

### 18.1. What Does the Example Demonstrate?

- DEK and KEK are generated separately using `KeyGenerator` and `SecureRandom`.
- `Cipher.WRAP_MODE` wraps the DEK using the KEK.
- `Cipher.UNWRAP_MODE` unwraps using the matching KEK.
- Unwrap must check integrity and fail if the blob is invalid.
- A 32-byte AES-256 DEK input produces a standard 40-byte AES-KW output.

### 18.2. Insufficient for Production

- No **sender/recipient identity**, provenance, signature, or authenticated envelope.
- No anti-replay or tenant/key-use enforcement.
- KEK is a software key, exportable; does not use KMS/HSM.
- `getEncoded()` is for **local testing only**; non-exportable keys may not return bytes.
- Does not guarantee full zeroization by JVM/providers.
- `AESWrap` requires provider support and interoperability testing.
- Never silently switch to `AESWrapPad` if AES-KWP is needed; the two ciphertext formats **are not compatible**.

### 18.3. Negative Test: Tampered Blob

```java
byte[] tampered = wrappedDek.clone();
tampered[0] ^= 1;

try {
    unwrap(kek, tampered);
    throw new AssertionError("Tampered key accepted");
} catch (GeneralSecurityException expected) {
    // Key wrap integrity check must reject.
}
```

This tests **blob anti-tampering**, not signatures, sender authentication, or replay protection.

## 19. Java JCA: RSA-OAEP for Recipients

Example using RSA-3072 with explicit OAEP SHA-256/MGF1-SHA256. In reality, **B's public key must be fetched and verified from PKI/a trusted registry** before wrapping; the demo generates a key pair locally solely to exercise the operation.

```java
import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.spec.MGF1ParameterSpec;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.OAEPParameterSpec;
import javax.crypto.spec.PSource;

public final class RsaOaepKeyTransportDemo {
    private static final SecureRandom RNG = new SecureRandom();

    private static final OAEPParameterSpec OAEP_SHA256 =
        new OAEPParameterSpec(
            "SHA-256",
            "MGF1",
            MGF1ParameterSpec.SHA256,
            PSource.PSpecified.DEFAULT
        );

    private RsaOaepKeyTransportDemo() {}

    static KeyPair generateDemoRecipientKeyPair()
            throws GeneralSecurityException {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, RNG);
        return generator.generateKeyPair();
    }

    static SecretKey generateDek()
            throws GeneralSecurityException {
        KeyGenerator generator =
            KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] wrapFor(
            PublicKey verifiedPublicKey,
            SecretKey dek) throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("RSA/ECB/OAEPPadding");
        cipher.init(Cipher.WRAP_MODE, verifiedPublicKey, OAEP_SHA256);
        return cipher.wrap(dek);
    }

    static SecretKey unwrapAtRecipient(
            PrivateKey recipientPrivateKey,
            byte[] encryptedDek) throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("RSA/ECB/OAEPPadding");
        cipher.init(
            Cipher.UNWRAP_MODE,
            recipientPrivateKey,
            OAEP_SHA256
        );
        Key recovered = cipher.unwrap(
            encryptedDek,
            "AES",
            Cipher.SECRET_KEY
        );
        return (SecretKey) recovered;
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        KeyPair recipient = generateDemoRecipientKeyPair();
        SecretKey dek = generateDek();

        byte[] wrapped = wrapFor(recipient.getPublic(), dek);
        SecretKey recovered =
            unwrapAtRecipient(recipient.getPrivate(), wrapped);

        byte[] original = dek.getEncoded();
        byte[] actual = recovered.getEncoded();

        try {
            if (!MessageDigest.isEqual(original, actual)) {
                throw new GeneralSecurityException(
                    "Recipient recovered wrong DEK");
            }
            System.out.println("RSA-OAEP round-trip verified");
        } finally {
            if (original != null) Arrays.fill(original, (byte) 0);
            if (actual != null) Arrays.fill(actual, (byte) 0);
        }
    }
}
```

### 19.1. Notes on Using This Code

- `RSA/ECB/OAEPPadding` is a JCA transformation string; `ECB` here **does not mean RSA uses AES-ECB**.
- `OAEPParameterSpec` aligns exact digest and MGF1 parameters.
- Recipient HSMs/providers may support different transformations/mechanisms; run interoperability tests.
- RSA-OAEP **does not authenticate the sender** and does not prevent replay.
- Recipient RSA private key requires protection, key usage, cryptoperiod, and rotation.
- Never use RSA-OAEP to encrypt large files: it has a message length limit. Encrypt data with DEK/AEAD, then RSA-OAEP wrap **the DEK itself**.
- No forward secrecy from RSA-OAEP under a static recipient key alone.
- `getEncoded()` and printing results are for demo only; never log raw keys.

## 20. KMS/HSM Wrapping and Import Inside the Security Boundary

| API group | Role | Notes |
| --- | --- | --- |
| `CreateKey`/`GenerateKey` | Create key material/resource | May return only a key handle |
| `GenerateDataKey` | Generate DEK; may return plaintext+wrapped | Never assume outputs are identical across providers |
| `WrapKey`/`Encrypt` | Wrap secret using KEK/profile | Does not replace sender/recipient authorization |
| `UnwrapKey`/`Decrypt` | Open or import key | May return raw DEK or key handle |
| `ReEncrypt`/`Rewrap` | Swap wrapping layer | Does not replace DEK or data ciphertext |
| `ImportKeyMaterial` | Import key into HSM/KMS | May require tokens/attestation/specific mechanisms |
| `Disable`/`ScheduleDeletion` | Lifecycle governance | Does not erase key copies at recipients |

### 20.1. Non-Exportable KEKs Do Not Prevent API Abuse

A KMS holding a non-exportable KEK can still be abused by a workload with overly broad `Decrypt/Unwrap` rights. Enforce IAM/key policies, object/tenant authorization, rate limits, auditing, and guard against console/batch bypasses.

### 20.2. Importing Wrapped Keys Into an HSM

If B requires a **non-exportable** key, import it via a mechanism that keeps material inside the target boundary (where supported by provider). Unwrapping into the Java heap and importing plaintext may **violate key custody policy** even if B later sets `extractable=false`.

### 20.3. Server-Side Rewrap

Some providers support transitioning:

```text
wrapped DEK under KEK-v1
    -> HSM/KMS rewrap
    -> wrapped DEK under KEK-v2
```

Plaintext DEKs need not leave KMS during that operation. **Rewrap does not change the DEK itself** and does not resolve prior DEK exposure.

### 20.4. Never Export Master Keys as a "Shortcut"

If an HSM lacks the desired wrapping profile, change the design/provider or use an approved protocol. Never export private unwrapping keys/KEKs to plaintext files just to "transfer data quickly".

## 21. Message Buses, File Transfers, and Long-Lived Key Envelopes

A wrapped key can travel through HTTPS, gRPC, Kafka, queues, S3/object stores, databases, offline media, or backups. **Store-and-forward means key blobs outlive the TLS session** and can be read, copied, or replayed later.

### 21.1. Queues and DLQs

- Producer/consumer identities, topic ACLs, and tenant scopes must be explicit.
- Distribution ID, format/algorithm version, recipient, and expiry must be authenticated.
- Dead-letter queues must never hold raw keys or credentials.
- Logs must not capture full payloads for debugging.
- Reprocessing must handle replay/idempotency.
- Message backups require retention and security policies.
- An ACK means the message was processed per contract, **not proof the recipient keeps the key secure**.

### 21.2. Audit Metadata Instead of Secrets

Log:

```text
time
distributionId
senderWorkload
recipientId
wrapAlgorithm
kekOrRecipientKeyRef
operation: Wrap / Unwrap / Import / Rewrap
tenantOrPurposeRef (per data policy)
decision, errorCode
correlationId
```

Never log `plaintextDek`, `rawKek`, private keys, HSM PINs, or API credentials. Entire wrapped blobs need not be logged either; the more encrypted key copies exist, the larger the exposure scope if the KEK leaks.

### 21.3. Offline Transfers

Moving via USB/physical media still requires:

- Authenticating B's fingerprint/public key via a trusted channel.
- Chain-of-custody and tamper evidence.
- Signature/authenticated envelope.
- Exact recipient import mechanism/key attributes.
- Distribution IDs, approvals, and receipt records.
- Never including a "backup raw DEK" in a weak-password ZIP file.

### 21.4. Queue/DB Encryption at Rest Is Not Enough

Even if storage encrypts data at rest, admins or services authorized to read queue contents can view **plaintext key payloads** if producers do not wrap. Object-level key wrapping restricts raw key recovery to recipients holding unwrap material, provided the overall protocol and IAM are properly enforced.

## 22. IAM, Key Usage, and Separation of Duties

A wrapping operation should occur only when **sender, key, recipient, algorithm, and purpose** all satisfy approved policies.

| Role | Responsibilities | Should not have by default |
| --- | --- | --- |
| **Key owner** | Define purpose, recipients, cryptoperiod, and approvals | Export plaintext keys |
| **Sender service** | Wrap/send permitted keys | Unwrap all recipient keys |
| **Recipient service** | Import/unwrap and use within scope | Export/redistribute on its own |
| **KMS/HSM custodian** | Operate keys, grants, backups | Read all business plaintext |
| **PKI/trust owner** | Verify recipient certificates/identities | Unilaterally approve data access |
| **Security reviewer** | Review protocols/threat models and controls | Bypass business authorization |
| **SOC/auditor** | Monitor key usage/alerts/evidence | Raw DEKs/KEKs |
| **Incident commander** | Time-bound break-glass during incidents | Permanent emergency privileges |
| **Queue/DB admin** | Operate transport/storage | KMS Unwrap all keys |

### 22.1. Which Actions Need Distinct Permissions?

- `GenerateKey`/`GenerateDataKey`: create new keys.
- `Wrap`/`EncryptKey`: produce encrypted key blobs.
- `Unwrap`/`DecryptKey`: recover or import keys.
- `Export`: move key material out of the trust boundary.
- `Import`: bring keys into a target boundary with specific attributes.
- `Rewrap`: transition from old KEK to new KEK.
- `Disable`/`Destroy`: alter accessibility or destroy keys.
- `ManagePolicy`: alter permissions or allowed algorithms.

Never assume all these operations belong to the same role. Specifically, **Exporting private keys/KEKs** may be forbidden by policy regardless of who the owner is.

### 22.2. Business Authorization Must Precede Wrapping

An API like:

```text
POST /transfer-key
body:
  recipientId: client-controlled
  rawKey: client-controlled
  kekRef: client-controlled
```

can be abused if callers pick an out-of-scope KEK or recipient. Use a **trusted registry** to resolve recipient, purpose, KEK, and key attributes from authenticated identities/data objects rather than trusting request headers or caller-supplied envelopes.

### 22.3. Rights at Destination

Successfully unwrapping a key **does not mean** it can be used for every operation. The receiver must enforce:

- Exact key algorithm/size/key type format.
- Usage allowlist such as Decrypt-only, Wrap-only, or HMAC per policy.
- Non-exportability when required.
- Cryptoperiod, quotas, and owner.
- Tenant/environment restrictions.
- Auditing and revocation.
- Rejecting downgrades or imports into off-policy key slots.

## 23. KEK/DEK Lifecycle Across Distribution and Rotation

### 23.1. Distinct Timestamps

Key material can track:

```text
createdAt
activatedAt
firstDistributedAt
lastDistributedAt
lastUnwrappedAt
originationUseEndsAt
recipientImportEndsAt
retentionEndsAt
destroyedAt
```

These are illustrative lifecycle milestones. Do not equate **stopping new wraps** with **no longer needing historical unwraps**.

### 23.2. Rotating a Wrapping Key (KEK)

Once `KEK-v1` passes its `Wrap` period for new keys:

1. Create/activate `KEK-v2` per policy.
2. Set `v2` as default for **new distributions**.
3. Block wrapping new keys under `v1` if prohibited by policy.
4. Inventory blobs still protected under `v1`.
5. Rewrap in batches, preferring provider-side operations where available.
6. Verify recipients, archives, and backups still depending on `v1`.
7. Revoke unnecessary grants.
8. Retire/destroy `v1` only with evidence and approvals.

### 23.3. Rewrap Does Not Mean Creating a New DEK

```mermaid
flowchart LR
    D["Existing DEK-X"] --> A["Wrap under KEK-v1"]
    D --> B["Rewrap under KEK-v2"]
    A --> C["EDK-v1"]
    B --> E["EDK-v2"]
    C --> F["Data ciphertext still uses DEK-X"]
    E --> F
```

If **DEK-X was exposed**, rewrapping does not make attackers forget it. You may need to generate **DEK-Y**, re-encrypt data, store new envelopes, and assess historical data copies.

### 23.4. Rotating a Recipient Key Pair

With RSA-OAEP/HPKE, if Recipient B rotates its key pair:

- Send new wrapped DEKs to the **new authenticated public key**.
- Old encrypted keys still require the old private key to open.
- Rewrap to the new recipient key via an authorized workflow if needed.
- Never delete the old private key before migration/retention completes.
- If the old private key was compromised, identify **historical wrapped blobs attackers could have captured**.

### 23.5. Do Not Use Revoked Keys for New Origination

A `retired` or `decrypt-only` key must not be used for **new encryption/key distribution** outside policy. Retaining historical unwrap capability must be tightly governed by IAM/operations.

### 23.6. Key Compromise Differs From Key Expiry

When a **KEK/private unwrapping key is compromised**, old wrapped DEKs may already have been unwrapped by attackers. Pointing an alias to `v2` only stops new use; investigate **historical exposure** and potentially replace DEKs/re-encrypt data.

## 24. Multi-Tenant, Multi-Region, and Multi-Recipient

### 24.1. Per-Tenant KEK vs. Shared KEK

| Design | Advantages | Risks/costs |
| --- | --- | --- |
| **Shared KEK across tenants** | Fewer resources, simpler administration | KEK compromise affects many DEKs, broad permissions |
| **Per-tenant KEK** | Tenant isolation and independent revocation | More resources, grants, quotas/rotation overhead |
| **Per-partner public key** | Only recipient with matching private key unwraps | PKI/trust validation and key lifecycle complexity |
| **One DEK, multiple wrappers** | Data encrypted once for multiple recipients | Multiple recovery paths and hard to revoke once distributed |
| **Cross-account KMS grant** | Can avoid exporting raw keys | Provider semantics/IAM/region constraints |

No single design fits all products; choose based on **blast radius, compliance, data classification, recipient trust domains, and actual operations**.

### 24.2. Recipient ID Must Never Be Chosen From Payload

An attacker must never be able to send:

```text
recipientId = victim-admin-service
recipientPublicKey = attacker-public-key
```

and trick the system into believing the key is going to a legitimate service. Recipient identities and public keys must **map from a trusted registry** or be verified by PKI.

### 24.3. Multi-Region Does Not Mean Identical Key Material

Identical key aliases in region A and region B **do not guarantee** the same KEK or recipient private key. An encrypted key blob from region A might not unwrap in region B.

Require:

- Provider-specific replication/backup semantics.
- Exact key IDs and versions.
- Wrapping context and algorithm compatibility.
- DR workload identities/permissions.
- Restore tests using long-lived ciphertexts/EDKs.
- Never export plaintext KEKs to manually "sync" regions.

### 24.4. One DEK Wrapped for Multiple Recipients

```text
Data ciphertext -> DEK-1

DEK-1 -> wrapper for Recipient A
      -> wrapper for Recipient B
      -> wrapper for DR (approved)
```

These are **multiple access paths to the same DEK**. If A already unwrapped the DEK, deleting A's wrapper **does not remove the plaintext DEK from A's RAM, copies, or backups**. You may need a new DEK and data re-encryption for remaining authorized recipients.

### 24.5. BYOK, External KMS, and Shared Responsibility

Customers may control recipient keys/KEKs or key availability. Internal teams must never bypass customer controls via policy exceptions. Document:

- External key owner/contact and canonical identity.
- Permitted import/export modes.
- Uptime/DR and revocation conditions.
- Responsibility for rewrap/migration.
- Retention, legal holds, and contractual obligations.
- Handling when customers disable keys.

## 25. Backup, DR, and Cryptographic Erasure

### 25.1. Backing Up Wrapped Blobs Is Useless Without the Unwrapping Key

A `wrapped DEK` backup needs:

- The blob itself and exact wrapper format.
- The KEK/private unwrapping key remaining available.
- Key version/material identity or provider ciphertext metadata.
- Exact algorithm/suite/parameters.
- Encryption/wrapping context and authentication evidence.
- IAM permissions, recipient identity, and recovery runbooks.
- Data ciphertext/nonce/tag if the DEK is used in envelope encryption.

Without key material or access paths, blobs become unreadable even if every byte was backed up.

### 25.2. Disaster Recovery Testing

A valuable DR drill:

1. Pick data/EDKs created under an **old wrapping key version**.
2. Restore from a sufficiently old backup into an isolated environment.
3. Verify recipient and trust stores/certificates.
4. Use the exact provider/KEK/private key to unwrap.
5. Check post-import key attributes/usage.
6. Decrypt actual data with the DEK and verify the AEAD tag.
7. Confirm logs contain no plaintext keys.
8. Reconcile owners/retention and sign off.

Never declare DR ready merely because **a database snapshot** restored.

### 25.3. Cryptographic Erasure Must Account for All Wrappers

Destroying a wrapping key **can** render many EDKs unopenable, yet is insufficient to claim data is erased if:

- Plaintext DEKs were retained by a recipient.
- Other wrappers exist under different KEKs.
- Old key backups/replicas exist.
- Plaintext data copies, exports, or caches remain.
- Keys were rewrapped in another region/tenant.
- HSM `ScheduleDeletion` has not yet completed.

Conversely, destroying a KEK prematurely can cause **irrecoverable data loss** while wrapped DEKs remain under retention.

### 25.4. Key Escrow/Recovery Carries Distinct Risks

A recovery path may be required for availability, yet increases paths to retrieve DEKs. If using quorum/dual control/backup wrapping keys, assess:

- Who can trigger recovery.
- Auditing and separation of duties.
- Cryptoperiod/rekeying.
- Disaster roles and regions.
- Potential for raw key exfiltration during recovery.
- Procedures to destroy/revoke recovery shares.

## 26. Transactions, Idempotency, Errors, and Failing Closed

### 26.1. Non-Atomic States Between KMS and Message Buses

A key-sending workflow might:

1. Succeed at KMS Wrap.
2. Sign and send the envelope to a queue.
3. Queue publish succeeds yet sender times out, missing the ACK.
4. Sender retries, creating another distribution event.
5. Recipient receives twice and might **import the key twice**.

The fix uses `distributionId` and an idempotency protocol, ensuring `distributionId` is authenticated, recipients persist/check state, and import/replay semantics are accurate.

### 26.2. Never Blindly "Retry Everything With Old Key/Nonce"

If a system uses AES-GCM as a **wrapping AEAD**, retries must avoid reusing the same KEK+nonce to encrypt **different payloads**. RFC 3394 key-wrap has different semantics; do not blindly project GCM nonce rules onto AES-KW.

### 26.3. Unwrap Failures Have Multiple Causes

| Error | Likely cause | Handling |
| --- | --- | --- |
| Integrity check fail | Modified blob, wrong KEK, wrong scheme | Reject; investigate via correlation ID |
| Unsupported algorithm | Provider lacks scheme, downgrade attempt | Never fall back to weak algorithms |
| Recipient key mismatch | Wrong key ID/version/certificate | Check trusted registry and rotation history |
| Wrong wrapping context | Modified/missing context or API mismatch | Verify canonical format and provider contract |
| Invalid key attributes | Imported key has wrong usage/exportability | Reject; do not silently alter policy |
| KMS unavailable | Network/region outage or throttling | Bounded retry/backoff, approved DR, fail closed |
| Permission denied | IAM/tenant/key usage disallowed | Never escalate privileges arbitrarily |
| Replay/expired | Old or expired distribution ID | Reject per authenticated policy |
| Malformed/oversized blob | DoS/format confusion | Enforce size bounds; reject before crypto |
| Recipient HSM full | Quota/storage exhausted | Alert operations; never export plaintext workaround |

### 26.4. Error Messages Must Not Become Key Oracles

Never disclose excessive details to untrusted callers like "key prefix matched, only 1 byte off", padding states, DEK contents, or internal private key details.

Logs can keep controlled **error codes/correlation IDs**; public responses should give just enough for business handling while avoiding padding/decryption oracles. Specifically, RSA-OAEP decryption failures must follow provider/PKCS #1 guidance with no improvised fallbacks.

### 26.5. Graceful Degradation Never Means Weak Crypto

If KMS goes offline:

- Never send raw keys over HTTP to "temporarily skip wrapping".
- Never use a hardcoded password as a KEK.
- Never replace RSA-OAEP with raw RSA/PKCS#1 v1.5 if banned by profile.
- Never disable certificate validation.
- Never use AES-ECB for key transport.
- Use approved DR, defer transactions, or fail closed.

## 27. Case Study: Distributing DEKs From Billing to Archive

### 27.1. Context and Requirements

A company operates:

- **BillingService** encrypting invoices with AES-256-GCM under a per-file DEK.
- **ArchiveService** in another trust domain needing to decrypt authorized invoices.
- **KMS/HSM** managing Billing's KEK and Archive's private recipient key.
- **Message bus** storing transfer events; data is backed up.
- **SecurityOps** monitoring IAM, key identities, grants, and incidents.

Requirements:

1. Queue admins must never obtain raw DEKs.
2. Only authorized ArchiveService can unwrap DEKs.
3. Never misroute keys to staging/other tenants.
4. Recipient must authenticate Sender and key purpose.
5. Anti-replay, versioning, and auditing.
6. Support rotating recipient key pairs or KEKs.
7. Historical backups remain restorable throughout retention.

### 27.2. Selected Design

BillingService fetches ArchiveService's public key from **trusted PKI/registry**, verifying exact key usage. For each authorized object:

- Select the DEK protecting the object or generate per policy.
- Use an **approved RSA-OAEP/HPKE profile** to produce a wrapped key for Archive.
- Build an envelope with recipient key reference/fingerprint, object/tenant/purpose, algorithm/version, distribution ID, and issuedAt/expiry.
- Authenticate **all critical metadata** and source identity per protocol.
- Transmit the envelope over **mTLS** to an ACL-protected queue/broker.
- ArchiveService verifies Sender, authorization, freshness, and `keyRef` before unwrapping/importing.
- Private unwrapping key stays inside an approved HSM/keystore.
- Archive decrypts objects only after verifying object-level authorization and the AEAD data tag.

### 27.3. Flow Diagram

```mermaid
sequenceDiagram
    autonumber
    participant B as BillingService
    participant P as Trusted PKI/Registry
    participant K as KMS/HSM
    participant Q as Message Broker
    participant A as ArchiveService
    B->>P: Resolve verified recipient public key and policy
    P-->>B: Key ID, public key, trust evidence
    B->>B: Authorize data/tenant and select DEK
    B->>B: Wrap DEK for Archive under approved scheme
    B->>B: Authenticate envelope metadata
    B->>Q: Publish via mTLS, with distribution ID
    Q->>A: Deliver encrypted key envelope
    A->>A: Verify source, recipient, scope and replay
    A->>K: Unwrap/Import in approved boundary
    K-->>A: DEK handle or plaintext according to policy
    A->>A: Enforce key usage and audit receipt
```

### 27.4. Flaws Found During Review

**Flaw A — using a caller-supplied public key.** An attacker can swap the recipient key for theirs; always resolve from verified PKI/registries.

**Flaw B — RSA-OAEP wrapped key without Sender authentication.** B might accept encrypted key blobs from any actor knowing its public key. Require sender authentication and business authorization.

**Flaw C — wrapped blobs replayed via queue.** Never assume unwrap integrity stops replay. Require distribution state and lifecycle policies.

**Flaw D — old recipient private key deleted after rotation.** Queue backups and historical data still need the old private key; run migration/restore tests before retirement.

**Flaw E — B logs raw unwrapped key for debugging.** This is secret disclosure, unfixable by renaming log fields. Contain, revoke permissions, and assess affected keys.

**Flaw F — shared-KEK AES-KW without authenticated metadata.** Envelopes can be swapped across tenants/objects. Require authenticated context or a design with matching binding.

### 27.5. Rotation and Closing Migration

When Archive rotates its public key:

1. Register/publish the new public key via a trusted path.
2. Sender switches new distributions to the new key.
3. Migration workers rewrap old EDKs as needed per policy.
4. Verify object/tenant/recipient and anti-replay post-migration.
5. Test DR with legacy key versions.
6. Retire the old private key only when dependencies/retention end and approvals exist.

### 27.6. Lessons From the Case

**Key wrapping protects key material, not the entire distribution workflow on its own.** Real security comes from combining cryptographic primitives, recipient identity, sender provenance, IAM, envelope metadata, transport, auditing, and key lifecycle.

## 28. Pre-Deployment Checklist for Key Wrapping in Transit

| Question | Required evidence |
| --- | --- |
| **Is transferring raw keys truly needed?** | Evaluated KMS/HSM operation-only alternatives |
| **Key origin** | CSPRNG/KMS, key purpose, and entropy |
| **Key type/length** | AES/PSK/private material per profile |
| **Wrapping scheme** | Approved AES-KW/KWP, RSA-OAEP, HPKE, or KMS API |
| **Recipient identity** | PKI/trust registry, key ID/fingerprint |
| **Sender authorization** | Workload identity, approved purpose/tenant |
| **Transport** | TLS/mTLS peer verification and endpoint boundaries |
| **Key custody** | Plaintext exposure at sender/recipient and HSM import |
| **Algorithm parameters** | OAEP digest/MGF1, HPKE suite/mode, AES-KW vs KWP |
| **Critical metadata** | Authenticated envelope headers/context |
| **Recipient binding** | Callers cannot select arbitrary public keys/KEKs |
| **Replay/expiry** | distribution ID, clock/state, and revocation checks |
| **Usage policy** | No unauthorized Export/Sign/Encrypt or cross-tenant |
| **IAM separation** | Separate permissions for Wrap, Unwrap, Import, Export, Delete |
| **Key lifecycle** | Version, cryptoperiod, retirement, rewrap |
| **Storage and logs** | No raw DEK/KEK in queues/DB/APM |
| **Integrity fail** | Reject; no fallback or partial keys |
| **KMS outage** | Approved DR, retry/backoff, fail closed |
| **Multi-region** | Compatible key material and tested restores |
| **Multi-recipient** | Inventory all wrappers and recovery paths |
| **Backup retention** | Old unwrapping keys retained as needed |
| **Cryptographic erasure** | Accounts for all key copies and other wrappers |
| **Monitoring** | Unusual Unwrap, grants, invalid envelopes |
| **Incident response** | KEK/private key compromise, DEK exposure |
| **Negative testing** | Wrong recipient, metadata, context, replay, provider |

## 29. Negative Tests and Failure Scenarios

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| **Tampered AES-KW** | Flip 1 bit of wrapped blob | Unwrap fails |
| **Wrong KEK** | Unwrap using another KEK | Reject |
| **Wrong algorithm** | AES-KW blob labeled as AES-KWP | Reject; never guess/fallback |
| **Wrong RSA-OAEP MGF1 digest** | Sender/recipient parameters differ | Unwrap fails |
| **Wrong recipient key** | Key encrypted for B opened by C | Fails |
| **Public key substitution** | Registry/certificate modified | Trust validation rejects |
| **Unauthenticated sender** | Attacker sends OAEP encrypted DEK | Business authorization rejects |
| **HPKE mode confusion** | Receiver misinterprets mode/suite | Reject |
| **Header tampering** | Alter tenant/keyPurpose/recipientId | Authenticated envelope check fails |
| **Replay** | Resend old distributionId | Reject/handle idempotently per protocol |
| **Expired distribution** | Blob past expiration | Do not activate key |
| **Revoked recipient** | Key/cert revoked | Reject per policy |
| **Missing Wrap permission** | Sender lacks permission | KMS/HSM denies + audits |
| **Missing Unwrap permission** | Recipient lacks permission | Denies + audits |
| **Forbidden Export** | Non-exportable key requested for export | Denies |
| **Import wrong usage** | Decrypt-only key assigned encrypt/sign | Reject |
| **Oversized blob** | Huge EDK/ciphertext | Enforce resource limits; reject |
| **Queue duplicate** | Retry publishing same event | Idempotent; never double-import off-policy |
| **KMS outage** | Provider unavailable | Fail closed/DR; no weak fallback |
| **No raw key logging** | Enable debug and trigger errors | No secrets appear in logs/traces |
| **Key rotation** | Alias moves v1→v2 | Old blobs still open under exact identity |
| **Restore** | Backup wrapped under old KEK | Readable if retention requires |
| **Cross-region mismatch** | Region B has same alias as A | Detect incompatible key material |
| **RSA sender auth** | Valid RSA-OAEP from unknown actor | Rejected at authorization layer |
| **HPKE Base assumption** | B relies solely on Open success | Test catches missing sender identity |
| **Wrong KMS context** | Missing/wrong context | Fails per provider API |
| **Revoked key copies** | Recipient unwrapped before revocation | Threat model records residual exposure |

### 29.1. Round-Trip Success Does Not Prove a Secure Protocol

A `wrap → unwrap` test only confirms the algorithm and parameters work on the happy path. It **does not** verify:

- The recipient's public key is authenticated.
- The sender is authorized.
- Metadata is properly signed/MACed.
- No replay is possible.
- Raw DEKs stay out of queues/logs.
- HSM import keeps the key non-exportable.
- Old versions remain restorable.
- Keys are not used outside purpose.
- Multi-region DR actually works.

### 29.2. Provider Interoperability

Test across **two real endpoints/providers**:

- Exact AES-KW vs. AES-KWP algorithm IDs.
- AES key sizes and input lengths.
- RSA-OAEP SHA-256/MGF1-SHA256 and labels.
- HPKE KEM/KDF/AEAD suites, modes, `enc` serialization, and `info`/AAD.
- Wrapped blob encodings (binary/Base64).
- Key attributes after import.
- Invalid ciphertext and parameter mismatch errors.

Never assume "Java runs with itself" means it will unwrap on a partner's HSM.

## 30. Self-Check Exercises

**Question 1.** How does key wrapping differ from transport encryption like TLS?

**Hint:** TLS protects sessions between endpoints; wrapped keys can be stored/forwarded so only recipients holding the right unwrapping key can read them.

**Question 2.** Is `Base64(raw DEK)` a wrapped DEK?

**Hint:** No; Base64 is only an encoding.

**Question 3.** Why does AES-KW not automatically authenticate tenant and recipient?

**Hint:** RFC 3394 has no arbitrary AAD for such metadata; an authenticated envelope/context is needed.

**Question 4.** How long is the standard wrapped output for a 32-byte AES-KW input?

**Hint:** 40 bytes per standard RFC 3394.

**Question 5.** Which RFC specifies AES wrapping for a 20-byte secret?

**Hint:** AES-KWP RFC 5649 provides padding and length encoding.

**Question 6.** What special risk arises when using AES-GCM to wrap keys?

**Hint:** Nonce uniqueness must be guaranteed under the same wrapping key, alongside protecting AAD/tags and usage limits.

**Question 7.** Does RSA-OAEP prove A is an authorized Sender on its own?

**Hint:** No, anyone holding B's public key can create a ciphertext for B.

**Question 8.** Why must B's public key be authenticated before wrapping a DEK?

**Hint:** If replaced with an attacker's public key, the secret will be encrypted for the attacker.

**Question 9.** Does `HPKE Base` authenticate the Sender?

**Hint:** No. An appropriate authenticated mode/protocol is required.

**Question 10.** Can RSA-OAEP encrypt a 4 GB file?

**Hint:** No, it has a message length limit; use DEK+AEAD for data, then OAEP wrap the DEK.

**Question 11.** Does `OAEP SHA-256` mandate MGF1 SHA-256 on every provider?

**Hint:** Never assume; explicitly configure `OAEPParameterSpec` and test interoperability.

**Question 12.** Why can a valid wrapped key blob still be replayed?

**Hint:** Integrity does not bind time/sequence/state; authenticated distribution IDs and replay checks are needed.

**Question 13.** After successfully unwrapping, must the receiver check key purpose?

**Hint:** Yes. Valid key bytes do not prove authorization to use the key.

**Question 14.** Does a non-exportable KMS KEK guarantee no actor can unwrap DEKs?

**Hint:** No, a workload with Unwrap/Decrypt permissions can still abuse the API.

**Question 15.** When storing envelopes in Kafka, is enabling TLS enough to keep plaintext keys out of the queue?

**Hint:** Not necessarily. TLS termination and queue storage can expose plaintext unless the payload is wrapped.

**Question 16.** Why does deleting recipient A's wrapper not fully revoke the key A already received?

**Hint:** A may already have saved the plaintext DEK; rekeying/re-encrypting may be necessary.

**Question 17.** Once `KEK-v1` is retired, can it be deleted immediately when the alias moves to `v2`?

**Hint:** No, historical blobs and backups still depend on `v1`.

**Question 18.** Does rewrapping under a new KEK generate a new DEK?

**Hint:** No; the DEK stays the same, only the wrapper changes.

**Question 19.** If a raw DEK was exposed, is rewrapping alone enough?

**Hint:** No; evaluate generating a new DEK and re-encrypting data.

**Question 20.** Does importing a key into an HSM by unwrapping the raw DEK through the JVM heap satisfy a "never leave HSM" policy?

**Hint:** No, it can violate the boundary; use a secure import mechanism.

**Question 21.** Why must the distribution ID be authenticated?

**Hint:** If attackers alter the ID, replay checks can be bypassed.

**Question 22.** Does a valid signature on an envelope prove Sender is authorized to issue keys for every tenant?

**Hint:** No; scope-based business authorization still applies.

**Question 23.** Are key aliases with the same name in two regions guaranteed to share the same key material?

**Hint:** No; verify provider-specific replication semantics.

**Question 24.** During a KMS outage, should we send raw DEKs over HTTP instead of wrapped keys?

**Hint:** No; fail closed or use approved DR.

**Question 25.** Does transferring wrapped keys over USB require verifying B's public key?

**Hint:** Yes, verify recipient/trust and chain-of-custody.

**Question 26.** An encrypted key blob passes integrity yet `recipientId` was altered. Is it safe?

**Hint:** No if metadata is unauthenticated; key/recipient mix-up can occur.

**Question 27.** A `KeyGenerator` creates a DEK using `Random` and wraps it with RSA-OAEP. Is that secure enough?

**Hint:** No; proper wrapping adds no entropy to a weak DEK.

**Question 28.** Why is `unwrap == success` not key confirmation for the full protocol?

**Hint:** It only shows the primitive accepted the ciphertext; it proves neither identity, purpose, freshness, nor transcript.

**Question 29.** May entire wrapped blobs be logged for auditing?

**Hint:** Unnecessary and widens copy/replay scope; log audit metadata, IDs/hashes as appropriate, never raw keys.

**Question 30.** When a recipient rotates their private key, what must happen to old encrypted key blobs?

**Hint:** Retain the old key per retention or migrate/rewrap, test restores, and only then destroy.

## 31. Key Takeaways

1. **Key wrapping protects key material**, while TLS protects the channel. Both layers complement each other, especially with queues, gateways, offline transfers, or long-term key envelope storage.
2. **AES-KW/RFC 3394** fits key data of permitted lengths; **AES-KWP/RFC 5649** extends this with padding/length encoding. Do not confuse the two formats.
3. **AES-KW/KWP lack arbitrary AAD**: authenticate recipient, sender, purpose, tenant, and version using an outer protocol or proper binding mechanism.
4. **RSA-OAEP/HPKE protect for the recipient public key**; if the public key is substituted, secrets can reach an attacker. RSA-OAEP and HPKE Base do not authenticate the Sender.
5. **AES-GCM-based wrapping requires nonce uniqueness under the same KEK**, tag verification, and canonical AAD; never call it RFC 3394 AES-KW.
6. **Do not transmit raw DEKs unnecessarily.** When supported, prefer KMS/HSM key handles, scoped grants, or secure wrapped-key imports.
7. **Key envelopes require versions and authenticated critical metadata**, distribution IDs, key identities, key purposes, recipients, expirations, and anti-replay checks.
8. **Wrap/Unwrap/Import/Export are distinct permissions**; key owners, custodians, workloads, recipients, and auditors need clear separation of roles.
9. **Rewrapping KEKs does not change the DEK.** If a plaintext DEK leaked, generating a new DEK and re-encrypting data may be needed. Check backups/retention before destroying KEKs/private keys.
10. **Secure key distribution is a protocol and a lifecycle**, not just one `Cipher.wrap` call succeeding.

### References

- **RFC 3394 — Advanced Encryption Standard (AES) Key Wrap Algorithm:** AES-KW, IV, wrap/unwrap, and integrity.
- **RFC 5649 — Advanced Encryption Standard (AES) Key Wrap with Padding Algorithm:** AES-KWP, AIV, and MLI.
- **RFC 8017 — PKCS #1: RSA Cryptography Specifications:** RSAES-OAEP, parameters, and message sizes.
- **RFC 9180 — Hybrid Public Key Encryption:** KEM, KDF, AEAD, and Base/PSK/Auth/AuthPSK modes.
- **RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF):** key derivation from suitable input keying material.
- **RFC 8446 — TLS Protocol Version 1.3:** authenticated handshake, key schedule, and traffic keys.
- **FIPS 197 — Advanced Encryption Standard (AES):** AES-128/192/256.
- **NIST SP 800-38D — Galois/Counter Mode (GCM):** nonce/IV construction, authentication tags, and usage limits.
- **NIST SP 800-57 Part 1/Part 2 — Recommendation for Key Management:** cryptoperiods, key transport, lifecycle, usage, and organization.
- **NIST SP 800-130 — A Framework for Designing Cryptographic Key Management Systems:** key distribution, security policies, and key management architecture.
- **NIST SP 800-133 — Recommendation for Cryptographic Key Generation:** entropy and generation.
- **NIST SP 800-56A/56B — Pair-wise Key Establishment:** standardized key agreement/transport models.
- **OWASP Key Management Cheat Sheet:** generation, distribution, storage, rotation, revocation, and destruction.
- **OWASP Cryptographic Storage Cheat Sheet:** DEK/KEK, AEAD, and secret protection.
- **Java SE JCA/JCE Reference Guides:** `Cipher.WRAP_MODE`, `UNWRAP_MODE`, `OAEPParameterSpec`, `SecureRandom`, and provider behavior.
- **Actual KMS/HSM/PKI provider documentation:** wrap/import/re-encrypt APIs, key attributes, IAM, certificates, auditing, and DR.

**Note:** Java code, JSON schemas, diagrams, and key IDs are educational examples, not a complete production protocol. Real deployments must adhere to **key custody policy, cryptographic profiles, recipient identity/PKI, authorization, provider capabilities, compliance, threat models, and recovery requirements**. This is STEP 4 content; specialist QA review and integration testing follow in the next phase.
