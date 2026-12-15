# Decapsulation

## 1. What is decapsulation?

**Decapsulation** is the operation in a **Key Encapsulation Mechanism (KEM)** that allows the recipient to use their **private key** and an encapsulated value (*encapsulation* or *KEM ciphertext*) to reproduce the **shared secret** established by the sender.

The goal of a KEM is not to directly decrypt a file or text. The goal is to let two parties obtain **the same cryptographic secret** over a potentially observable channel, while an outsider cannot compute that secret solely from the public key and the encapsulation value, under the algorithm's security assumptions.

A typical flow:

1. **The recipient** generates a KEM key pair: `publicKey` and `privateKey`.
2. **The sender** obtains the authenticated `publicKey`, calls `Encapsulate(publicKey)`, and obtains `encapsulation` along with `sharedSecret_sender`.
3. The sender transmits `encapsulation` to the recipient. This is **publicly transmitted data**, not a plaintext secret.
4. **The recipient** calls `Decapsulate(privateKey, encapsulation)` and obtains `sharedSecret_receiver`.
5. Both parties hold corresponding secrets, passed through the protocol-defined **key schedule/KDF** to establish encryption or data-protection keys.

```mermaid
sequenceDiagram
    participant R as Recipient
    participant S as Sender
    R->>R: KEM.KeyGen() generates pk and sk
    R-->>S: Public key pk via trusted source
    S->>S: Encapsulate(pk) → enc, ss_sender
    S-->>R: Encapsulation enc + protocol messages
    R->>R: Decapsulate(sk, enc) → ss_receiver
    Note over S,R: ss_sender and ss_receiver correspond
    S->>S: KDF/key schedule → session keys
    R->>R: KDF/key schedule → session keys
```

This lesson belongs to the **Key establishment** chapter in the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. Knowledge of decapsulation connects directly to asymmetric cryptography, symmetric session keys, digital signatures and identity authentication, KMS/HSM, envelope encryption, authorization, auditing, and the full key lifecycle: creation, provisioning, storage, usage, rotation, revocation, and destruction.

After this lesson, you can:

- Distinguish **encapsulation**, **decapsulation**, **decryption**, **key unwrapping**, and **key agreement**.
- State the roles of public keys, private keys, encapsulation, shared secrets, KDFs, and AEADs.
- Explain classical Diffie–Hellman-based KEMs and post-quantum **ML-KEM** at the protocol level.
- Describe the difference between **success of the KEM operation** and **authenticating the right peer/message**.
- Identify risks when decapsulation inputs are forged, keys are substituted, messages are replayed, or versions mismatch.
- Understand a Java example using the **KEM API** and envelope encryption structure.
- Design decapsulation key management policies in KMS/HSM with rotation, auditing, and compromise response.

## 2. Which operations make up a KEM?

An abstract KEM has three basic operations:

\[
(pk, sk) \leftarrow \operatorname{KeyGen}()
\]

\[
(enc, ss_{\text{sender}}) \leftarrow \operatorname{Encaps}(pk)
\]

\[
ss_{\text{receiver}} \leftarrow \operatorname{Decaps}(sk, enc)
\]

In valid cases, both secrets must match:

\[
ss_{\text{sender}} = ss_{\text{receiver}}
\]

Here `pk` is the public key, `sk` is the secret/private key, `enc` is the encapsulation value, and `ss` is the shared secret.

| Component | Created/held by whom? | Secret? | Function |
| --- | --- | --- | --- |
| **KEM public key (`pk`)** | Published by recipient | Usually no | Used by sender to encapsulate; origin must be authenticated. |
| **KEM private key (`sk`)** | Recipient | **Yes** | Used by recipient to decapsulate; must be strictly protected. |
| **Encapsulation (`enc`)** | Created by sender; sent to recipient | Usually no | Protocol material sufficient for recipient to reproduce secret via `sk`. |
| **Shared secret (`ss`)** | Generated correspondingly by sender/recipient | **Yes** | Input to KDF/key schedule; never transmitted in plaintext. |
| **Key schedule / KDF** | Executed by both sides under same protocol | Secret-dependent | Derives working keys with explicit context and purpose. |
| **AEAD ciphertext/tag** | Created by data encryptor | Ciphertext is not a secret key | Protects message confidentiality and integrity using keys from key schedule. |

**Decapsulation is not "Base64 decoding" or "reading a pre-packaged secret inside a ciphertext."** The recipient performs a cryptographic operation with their private key to reproduce the secret corresponding to the encapsulation session.

### 2.1. Why must the public key be trustworthy?

Suppose Alice wants to send a document to Bob. If attacker Mallory swaps `pk_Bob` for `pk_Mallory`, Alice can encapsulate for Mallory without realizing it. Mallory decapsulates with his own private key, obtains the shared secret, and can read data protected by the derived keys.

Thus, **a KEM guarantees confidentiality under the public key used**, yet does not confirm on its own that the public key **truly belongs to Bob**. The public key must come from a certificate, key registry, pinning, or an appropriate trust-establishment process. In many protocols, you must also authenticate the transcript or sender to prevent man-in-the-middle attacks.

### 2.2. Does decapsulation return a key or plaintext?

In the basic KEM model, decapsulation outputs a **shared secret**. Plaintext decryption happens in **a separate step**, for example:

```text
Decapsulate(recipientPrivateKey, kemEncapsulation)
    -> sharedSecret

KDF(sharedSecret, protocolContext)
    -> aeadKey

AEAD.Decrypt(aeadKey, nonce, ciphertextAndTag, aad)
    -> plaintext or authentication error
```

This differs from an API like `Decrypt(RSA-private-key, RSA-ciphertext)` used directly to recover a message. Many modern systems prefer the **KEM + KDF + AEAD** architecture to separate key establishment from data protection.

## 3. Decapsulation vs. decryption, unwrapping, and key agreement

| Term | Typical input | Output | Core distinction |
| --- | --- | --- | --- |
| **KEM decapsulation** | Private KEM key + `enc` | Shared secret | Reproduces key-establishment secret, not necessarily plaintext. |
| **AEAD decryption** | Symmetric key + nonce + ciphertext + tag + AAD | Plaintext or error | Opens encrypted data and verifies integrity. |
| **Key unwrap** | KEK + wrapped key + metadata | Previously protected key or error | Recovers a key wrapped under a KEK per matching scheme. |
| **Diffie–Hellman key agreement** | One side's private key + other's public key | Shared value or key-schedule input | Two sides collaborate to compute secret; can serve as a DHKEM building block. |
| **KDF (HKDF, etc.)** | Input secret + salt/context | Derived keys | Binds purpose, transmission direction, protocol, and key length. |
| **Digital signature verification** | Public signing key + message + signature | True/false | Authenticates signature; does not derive a shared secret from encapsulation. |

A single transaction may use **decapsulation**, **unwrapping**, and **decryption** together:

```mermaid
flowchart TD
    E["Encapsulation enc"] --> K["KEM Decaps(sk, enc)"]
    K --> S["Shared secret"]
    S --> D["Context-bound KDF → session KEK"]
    W["Wrapped DEK"] --> U["Unwrap with session KEK"]
    D --> U
    U --> DEK["Transient plaintext DEK"]
    C["Data ciphertext + tag"] --> A["AEAD.Decrypt with DEK"]
    DEK --> A
    A --> P["Plaintext if verification succeeds"]
```

In this diagram, the **KEM-derived key** acts as a **DEK protection layer**. This is just one way to compose components. In another hybrid encryption scheme, the KDF may directly derive an **AEAD traffic key** without a separate DEK. Follow the protocol standard rather than assembling arbitrarily.

### 3.1. Key establishment does not always mean key transport

Two related concepts:

- **Key agreement:** parties collaborate to compute a shared secret, e.g., ECDH. Key generation can depend on contributions from both sides.
- **Key encapsulation:** the encapsulating side uses the recipient's public key to create `enc` and a shared secret; the recipient decapsulates with their private key.

A **DHKEM** mechanism may use Diffie–Hellman internally while exposing an `Encaps/Decaps` interface to the application. Hence, do not equate KEM-interface terminology with the underlying primitive math.

## 4. Classical KEMs and post-quantum KEMs

### 4.1. DHKEM: encapsulation from Diffie–Hellman

In a **DHKEM** such as variants defined in HPKE (RFC 9180), the sender can generate an **ephemeral** key pair and compute a shared secret via Diffie–Hellman with the recipient's public key. `enc` typically carries the encoded ephemeral public key; the recipient computes correspondingly with their private key and feeds the output into the protocol's KDF.

Conceptual flow:

```text
Recipient:
  (pkR, skR) = KeyGen()
  publish authenticated pkR

Sender:
  (pkE, skE) = generate ephemeral key pair
  dh = DH(skE, pkR)
  enc = Encode(pkE)
  ss = KEM-KeySchedule(dh, standard context)

Recipient:
  pkE = Decode(enc)
  dh = DH(skR, pkE)
  ss = KEM-KeySchedule(dh, standard context)
```

This pseudocode **omits** point validation, serialization, and concrete KEM context details; do not treat it as a complete RFC 9180 implementation. The recipient does not simply use `DH(skR, pkE)` as an AES key: a standard key schedule, invalid-input handling, and context binding are required.

Elliptic-curve Diffie–Hellman algorithms like **X25519** can power DHKEM. **Ed25519** is a digital signature algorithm, **not** an interchangeable substitute for X25519 or a decapsulation key.

### 4.2. ML-KEM: post-quantum key encapsulation

**ML-KEM (Module-Lattice-Based Key-Encapsulation Mechanism)** is a module-lattice-based KEM standardized in **FIPS 203**. Parameter sets such as **ML-KEM-512**, **ML-KEM-768**, and **ML-KEM-1024** provide different security/cost trade-offs.

Key points to remember:

- `ML-KEM.KeyGen` generates a public **encapsulation key** and secret **decapsulation key**.
- `ML-KEM.Encaps` produces a **KEM ciphertext and shared secret**.
- `ML-KEM.Decaps` uses the decapsulation key and KEM ciphertext to reproduce the shared secret.
- Implementations must obey standard rules for **input validation, key format, ciphertext format, error handling, and invalid-ciphertext behavior**.
- Never assume Java `X25519` or `DHKEM` provides post-quantum security by default. An actual **ML-KEM** provider/library with explicit support, interoperability tests, and algorithm constraints is required.

**ECDH-based key exchange** and **ML-KEM** rest on different security assumptions. When protecting against adversaries recording ciphertexts today to decrypt later (*harvest now, decrypt later*), an appropriately standardized architecture can consider a post-quantum KEM or **hybrid key establishment**.

### 4.3. Classical + post-quantum hybrid

Some protocols combine secrets from a **classical KEM** and a **post-quantum KEM** to avoid relying entirely on one cryptographic assumption family. Conceptually:

```text
ss_classical = Decaps(classical_sk, classical_enc)
ss_pq        = Decaps(pq_sk, pq_enc)

trafficKeys = ApprovedHybridKeySchedule(
    ss_classical,
    ss_pq,
    transcript,
    algorithmIdentifiers
)
```

**Do not concatenate or XOR two secrets and use the result directly as an AES key** without a security-specified *combiner*. Hybrid security depends on encapsulation, KDF, domain separation, transcript authentication, checking both components, and resisting algorithm downgrade attacks.

If a message permits an adversary to strip the PQ component and force parties onto the weaker algorithm undetected, hybrid **fails its anti-downgrade objective**. Algorithm selection, protocol version, and both encapsulations must be bound inside authenticated data.

## 5. Encapsulation, decapsulation, and peer authentication

A KEM provides secret establishment, yet **does not automatically provide mutual authentication** for the entire channel.

### 5.1. Swapping the recipient's public key

If the sender fails to verify `pkR`, an attacker can substitute keys and decapsulate with their own private key.

Defenses:

1. Obtain `pkR` from an **approved certificate chain/PKI**, trusted key registry, pinning, or authenticated protocol.
2. Bind key ID, version, identity, service name, tenant, environment, and intended purpose.
3. Verify certificates or key origins per policy rather than merely checking whether the public key has valid formatting.
4. Maintain a rotation and trust-revocation plan if the recipient's private key is suspected compromised.

### 5.2. Does the recipient know who encapsulated?

**Not necessarily.** In the basic KEM model, anyone holding the recipient's public key can call `Encaps`. A recipient decapsulating a valid value **cannot tell on its own** whether it came from Alice or Mallory.

If business logic requires verifying **sender identity**, add mechanisms such as:

- Channel authentication or an authenticated protocol handshake.
- Digital signatures over messages/transcript per a properly designed scheme.
- A KEM mode or outer protocol with sender authentication, e.g., **HPKE Auth mode** where appropriate.
- Workload identity and service-layer authorization.

**Matching shared secrets do not mean both parties have been authenticated.**

### 5.3. Context protection and anti-replay

An encapsulation can be copied and re-sent. Some KEMs given the same `sk` and `enc` reproduce **the exact same shared secret** when decapsulated again; the primitive **does not prevent replay on its own**.

Therefore, the protocol must specify:

- Nonce, sequence number, or session identifier when freshness is required.
- Protocol version and algorithm identifiers.
- `sender/receiver` roles, identities/tenant/purpose.
- Application-layer or record-layer message replay protection.
- AEAD key/nonce non-reuse rules.
- Message count limits and session lifetimes.

A KEM session does not equal a valid application session. Accepting a payment, disbursement, or password-reset request still depends on separate authorization and anti-replay policies.

## 6. Decapsulation failures: not all KEMs report errors alike

A crucial detail is that **behavior when `enc` is wrong or modified** depends on the algorithm and API.

| Situation | Possible behavior | Handling principle |
| --- | --- | --- |
| `enc` has wrong length/encoding | API may reject immediately or report format error. | Enforce input limits; stop processing if invalid. |
| `enc` is outside valid algorithm structure | API may reject or run a dedicated safeguard. | Never write guessing logic trying arbitrary keys. |
| `enc` was altered yet remains format-valid | KEM may output a **different secret**, causing AEAD tag failure downstream. | Accept plaintext only after AEAD verification succeeds. |
| KEM uses **implicit rejection** | Decapsulation may return a pseudorandom secret on invalid ciphertext rather than signaling a distinct failure branch. | Never treat "bytes returned" as proof of a valid encapsulation. |
| Wrong private key or algorithm | Outputs mismatch, or API errors. | Resolve exact key version/algorithm from trusted metadata; no uncontrolled fallbacks. |
| Right shared secret yet wrong AAD/nonce/ciphertext | AEAD decryption must fail on the authentication tag. | Never return partial plaintext or bypass authentication. |

**Implicit rejection** is an important technique in certain KEMs to resist chosen-ciphertext attacks. In **ML-KEM**, decapsulation is designed so invalid ciphertext inputs do not emit a clear error oracle like "this ciphertext matches the key" inside the cryptographic core; instead, the algorithm executes a spec-compliant fallback secret derivation branch.

Therefore, **never conclude "`Decaps()` didn't throw, so the ciphertext is trustworthy."** The protocol must feed the output into a standard key schedule and verify **AEAD or transcript authentication**. Never alter library error-handling behavior by comparing secret intermediate values and leaking distinct errors over the network.

### 6.1. Decapsulation oracles and distinguishable errors

If an API exposes overly detailed states like "key matched," "cryptographic ciphertext invalid," "wrong tag," or "bad padding," an attacker may gain an **oracle** exploitable in some schemes. Severity depends on algorithm, CCA design, and side-channel leaks.

Controls:

- Use KEMs and libraries evaluated for the appropriate **IND-CCA** model; never implement decryption/validation math yourself.
- Enforce payload size limits, retry caps, selectable key restrictions, and rate limits.
- Avoid overly detailed external error messages; separate internal audit details from protocol responses.
- Never log shared secrets, private keys, DEKs, plaintext, or intermediate cryptographic states.
- Ensure AEAD verification succeeds **before** using plaintext.
- Measure and mitigate side-channel/timing risks in the execution environment, especially when KEM operations are network-exposed.

**Never claim an endpoint is "constant-time" merely because the decapsulation library was optimized**; application-layer parsing, IAM, key lookups, caching, retries, and error-return branches can introduce measurable differences.

### 6.2. Never handle a wrong private key via dangerous fallback

If decryption fails with `key-v3`, trying every old key in KMS without limit and returning plaintext from whichever key "seems to work" is an anti-pattern. Doing so:

- Expands private-key usage surface.
- Creates load and leaks key-ring characteristics.
- Masks metadata and migration bugs.
- Produces hard-to-audit behavior that can become an oracle.

Instead, every envelope should carry or deterministically resolve integrity-protected **algorithm suite and key version**. The service routes to the exact private key via a trusted registry and rejects mismatches per policy.

## 7. Decapsulation, HKDF, and AEAD in a protocol

**The shared secret provided by a KEM normally enters a key schedule**, rather than being treated automatically as a direct AES key. The goal is to bind the secret to protocol, version, role, algorithm, and communication session.

### 7.1. Why is a KDF required?

A protocol may need multiple keys from one shared secret:

- `client_to_server_key`: encrypts data in one direction.
- `server_to_client_key`: encrypts the opposite direction.
- `exporter_secret`: serves protocol-permitted secret exporting.
- `key_confirmation` or transcript authentication value.
- `wrapping_key`: protects a DEK or another session key.

The KDF can use mechanisms like **HKDF** when specified by the protocol, with separate `info` or context per purpose. Never take a single byte slice and arbitrarily reuse the **same** bytes across multiple cryptographic modes or transmission directions.

```text
Shared secret (from KEM)
      |
      v
Approved Key Schedule / HKDF with protocol transcript
      |
      +--> Outbound encryption key
      +--> Inbound encryption key
      +--> Nonce base / exporter secret per specification
```

AEAD nonce generation must follow the specific cipher mode and key schedule; not every protocol builds base nonces identically.

### 7.2. AAD and protocol metadata

If ciphertexts are stored or sent with `kemAlgorithm`, `keyId`, `keyVersion`, `encapsulation`, `formatVersion`, and `tenantId`, fields affecting decryption, routing, or trust decisions must be **authenticated/bound**.

Approaches include:

- Including canonicalized metadata in **KDF context** or protocol transcript.
- Using **AEAD Associated Authenticated Data (AAD)** to integrity-protect fields that need not be encrypted.
- Authenticating public-key origin and context via digital signatures or channel authentication.

AAD data is **not encrypted**. If `tenantId` or metadata is sensitive, designs must prevent unintended disclosure. Both ends must agree on exact AAD bytes, ordering, and encoding.

### 7.3. Never reuse nonces under the same AEAD key

With **AES-GCM**, repeating a nonce under the same key can break both confidentiality and integrity. Successful KEM decapsulation **does not guarantee** a fresh nonce. If the same `encapsulation` is replayed and reproduces the same secret/key schedule, the scheme must enforce sequence numbers/nonces and proper replay handling.

Never use `encapsulation` as an AES-GCM nonce just because it "looks random." These values have different roles, sizes, and uniqueness properties; obey the chosen protocol specification.

## 8. Envelope encryption using KEM decapsulation

In a data-storage design, a KEM can establish a **wrapping key** or **session key** to protect a **DEK (Data Encryption Key)**; the DEK in turn encrypts data via AES-GCM.

```mermaid
flowchart LR
    subgraph Sender["Sender / write path"]
      PK["Recipient public KEM key"] --> EN["Encapsulate"]
      EN --> ENC["encapsulation"]
      EN --> SS1["shared secret"]
      SS1 --> KDF1["KDF → session KEK"]
      DEK1["Fresh random DEK"] --> WRAP["AEAD/wrap DEK"]
      KDF1 --> WRAP
      DEK1 --> ENC_DATA["AEAD encrypt data"]
    end
    subgraph Receiver["Receiver / read path"]
      SK["Private KEM key"] --> DEC["Decapsulate"]
      ENC --> DEC
      DEC --> SS2["shared secret"]
      SS2 --> KDF2["KDF → session KEK"]
      KDF2 --> UNWRAP["AEAD/unwrap DEK"]
      WRAP --> UNWRAP
      UNWRAP --> DEK2["Recovered DEK"]
      ENC_DATA --> DEC_DATA["AEAD decrypt data"]
      DEK2 --> DEC_DATA
    end
```

This diagram requires the **same protocol context** during key derivation and matching AAD for both the DEK-wrapping layer and data-encryption layer. In practice, an HPKE/hybrid encryption library may **manage the key schedule and AEAD internally**, without necessarily exposing an intermediate `KEK` to the application.

### 8.1. Illustrative envelope

```json
{
  "formatVersion": 1,
  "kemSuite": "approved-kem-suite",
  "kdfSuite": "approved-kdf-suite",
  "aeadSuite": "AES-256-GCM",
  "recipientKeyId": "storage-recipient/prod",
  "recipientKeyVersion": "v4",
  "encapsulation": "<base64url-kem-ciphertext>",
  "wrappedDek": "<base64url-wrapped-dek-and-tag>",
  "wrapNonce": "<base64url-nonce>",
  "dataNonce": "<base64url-nonce>",
  "ciphertext": "<base64url-ciphertext-and-tag>",
  "context": {
    "tenantId": "tenant-01",
    "objectId": "obj-908"
  }
}
```

This is an **academic schema**, not standard HPKE or a specific KMS format. Real application schemas must explicitly define:

- Approved **suites and versions**, never trusting arbitrary sender-declared algorithm names.
- Byte encoding/decoding rules, field sizes, and input caps.
- Which components are authenticated via key schedule, AEAD AAD, or signatures.
- How private keys are selected from the registry and how legacy-version records are handled.
- How access control, auditing, backups, and restores work when key versions change.

**Never store plaintext shared secrets or DEKs** in the envelope. KEM encapsulations and wrapped DEKs are designed to be storable/transmissible, yet that does not mean all metadata may be exposed publicly under data policies.

### 8.2. Must decapsulation always run inside KMS/HSM?

No. A library can decapsulate inside the application process if the private key is stored/delivered there; a KMS/HSM can provide decapsulation or key-agreement APIs inside a hardware boundary when supported. Depending on the platform, options include:

- **HSM/KMS executes KEM** without exporting the private key.
- **JCA/PKCS#11 provider** uses a key residing inside an HSM during computation.
- **Application executes KEM** using a private key fetched from a governed secret store; evaluate key-material exposure risk in process memory.
- **Dedicated gateway/service** performs decapsulation and returns a session key or completes AEAD/unwrapping with proper IAM/auditing.

**Not every KMS or HSM supports ML-KEM or a `Decapsulate` API.** Verify algorithms, providers, permissions, key formats, export rules, request limits, version states, and recovery paths before choosing a technology.

## 9. Java 21+: KEM encapsulation and decapsulation example

Starting in **Java 21**, Java SE includes the **KEM API** (`javax.crypto.KEM`) to model the encapsulation/decapsulation interface. The example below uses a provider supporting **DHKEM** with **X25519** keys.

**Explicit limitations:** the example illustrates a **classical KEM**, **not post-quantum ML-KEM**. Provider/JDK and algorithm support can vary by environment; verify actual compatibility. Running within one process does not prove the public key is trustworthy or establish a production transport session.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KEM;
import javax.crypto.SecretKey;

public final class DecapsulationDemo {
    public static void main(String[] args) throws Exception {
        // Recipient generates an X25519 key pair for DHKEM.
        KeyPair recipient = KeyPairGenerator
                .getInstance("X25519")
                .generateKeyPair();

        // In production, the sender MUST authenticate the public key source.
        KEM kem = KEM.getInstance("DHKEM");

        // SENDER: encapsulation produces secret and enc.
        KEM.Encapsulator encapsulator =
                kem.newEncapsulator(recipient.getPublic());
        KEM.Encapsulated packet = encapsulator.encapsulate();

        SecretKey senderSecret = packet.key();
        byte[] enc = packet.encapsulation();

        // RECIPIENT: uses PRIVATE KEY and enc to decapsulate.
        KEM.Decapsulator decapsulator =
                kem.newDecapsulator(recipient.getPrivate());
        SecretKey recipientSecret = decapsulator.decapsulate(enc);

        // Solely to verify the principle in this demo environment:
        // NEVER log or transmit secret bytes in production.
        byte[] senderBytes = senderSecret.getEncoded();
        byte[] receiverBytes = recipientSecret.getEncoded();

        if (senderBytes == null || receiverBytes == null) {
            throw new IllegalStateException(
                "Provider does not export this secret for demo"
            );
        }

        try {
            System.out.println("Encapsulation bytes: " + enc.length);
            System.out.println("Secrets match: "
                    + MessageDigest.isEqual(senderBytes, receiverBytes));
            // Expected: true on a properly functioning DHKEM provider.
        } finally {
            Arrays.fill(senderBytes, (byte) 0);
            Arrays.fill(receiverBytes, (byte) 0);
        }
    }
}
```

### 9.1. What the example illustrates

- **The sender** needs only the authenticated public key to encapsulate.
- **The recipient** needs the corresponding private key to decapsulate.
- `enc` is transmitted to the recipient, while `senderSecret` and `recipientSecret` **never need plaintext transmission**.
- A JCA provider may expose the secret via `SecretKey`; in HSM environments, secrets might not allow byte export, so `getEncoded()` serves only for demonstration.
- KEM API support **does not replace** principal authentication or message-acceptance policies.
- The shared secret in the demo **is not yet used to encrypt data**; production requires a KDF/key schedule and AEAD from an approved protocol.

### 9.2. Do not confuse DHKEM with ML-KEM

If post-quantum KEM is required, use a supported, vetted **ML-KEM** library/provider; never rename `DHKEM` to `ML-KEM` expecting X25519 key pairs to keep working.

Select the matching **KEM key type**, algorithm identifier, serialization, private/public key format, and KMS/HSM integration capability. Modern JDKs/providers may add algorithms over time; verify real support in your target runtime version. Never assume JDK 21 includes all post-quantum KEMs out of the box.

### 9.3. Moving from KEM demo to real data

A production library/protocol must handle:

1. **Public key authentication** and identity binding prior to encapsulation.
2. **Approved ciphersuite selection** and version/format handling.
3. **Transcript/context binding** into key schedule and AAD.
4. **Standard AEAD nonce and sequence number management**.
5. **Handling decapsulation errors/implicit rejection** without leaking an oracle.
6. **Retries, anti-replay, concurrency**, and input size limits.
7. **Protecting private keys and shared secrets**, auditing sensitive operations.
8. **Supporting rotation and restores** for records encrypted under older key versions.

Avoid intuitively writing `ECDH + SHA256 + AES-GCM` when **HPKE** or a matching standardized protocol already exists.

## 10. Managing private decapsulation keys in KMS/HSM

A decapsulation private key is a **secret capable of recovering session keys or data-protection keys** for valid encapsulations. If exposed together with stored encapsulations, confidentiality of historical data can be impacted.

### 10.1. Lifecycle components

| Stage | Required actions | Risk if omitted |
| --- | --- | --- |
| **Creation (KeyGen)** | Generate key pair from secure randomness, exact algorithm, and approved provider. | Weak/incompatible private key or failure to meet security mandates. |
| **Public key registration** | Attach owner, service, tenant, environment, algorithm, version, and trust source. | Public key substitution or sending to wrong recipient. |
| **Private key storage** | KMS/HSM or secure store, least-privilege IAM, export restrictions, and audit. | Private key leak leads to unauthorized decapsulation. |
| **Authorization** | Only the receiving service may decapsulate for the right key/context. | One identity could decrypt multiple out-of-scope tenants/resources. |
| **Usage** | Validate metadata and permissions before calling, rate-limit, verify AEAD post-KEM. | Oracles, DoS, confused deputy, or plaintext leak. |
| **Rotation** | Publish new public key, shift new encapsulations, support old versions while dependencies exist. | Old data unreadable or new public key undistributed. |
| **Revocation** | Disable suspected compromised keys/permissions; update registry and senders. | Continuing to use untrusted public keys for new data. |
| **Destruction** | Inventory all dependent `enc`/envelopes/backups then destroy per approval. | Loss of historical ciphertext recovery or retaining compromised keys too long. |

**Never equate "stop using for new encapsulations" with "stop decapsulating old data."** The two operations may require different cryptoperiods and policies.

### 10.2. IAM and separation of duties

A design can separate:

| Identity | Reasonable permissions | Should not hold by default |
| --- | --- | --- |
| **Sender/producer** | Read trusted public KEM key, encapsulate, and write ciphertexts within scope. | Access to private decapsulation key. |
| **Recipient/consumer** | Decapsulate for authorized key ID/context, after data-permission check. | Administer whole key ring, export private key. |
| **Key administrator** | Create/rotate/disable/destroy per approval. | Read plaintext of all records or decrypt on behalf of services. |
| **Security owner** | Approve algorithms, lifecycles, exceptions, and incident response. | Use private keys outside process. |
| **Auditor** | View change history, usage records, and recovery evidence. | Execute decapsulate or alter key policies. |

If the KMS/HSM does not expose a direct decapsulation API, enforce actual permissions at the adapter/service layer. **IAM permission separation does not replace record-level data authorization.** Being allowed to decapsulate a key does not grant permission to read every ciphertext in storage.

### 10.3. Secure decapsulation auditing

Appropriate metadata log:

```yaml
event: kem.decapsulation.request
timestamp: "2026-11-28T09:00:00Z"
actor: object-reader-prod
recipient_key_id: object-storage-kem
recipient_key_version: v4
kem_suite: approved-suite
environment: production
request_id: req-75bb
result: success
```

This is an **academic log sample**, not a default record from any specific KMS. Log `key ID/version`, operation, actor, source, timestamp, policy ID, correlation ID, and outcome. Never log `sk`, seeds, shared secrets, plaintext DEKs, plaintext, or sensitive cryptographic material.

Sometimes **`Decaps()` returns a secret** without indicating message verification succeeded, notably with implicit rejection. Therefore, `result: success` at the KEM layer describes only the API operation and must never be interpreted as "sender authenticated" or "ciphertext valid" prior to AEAD and policy checks.

## 11. Rotation and impact on historical data

Suppose `archive-prod` uses `recipient-key-v1` in year one, then switches to `recipient-key-v2`. New data is encapsulated under public key v2, while older records storing `enc_v1` still need private key v1 to decapsulate.

```mermaid
flowchart LR
    V1["Public KEM key v1"] --> E1["Encapsulations for old documents"]
    V2["Public KEM key v2"] --> E2["Encapsulations for new documents"]
    E1 --> D1["Private decapsulation key v1"]
    E2 --> D2["Private decapsulation key v2"]
    R["Trusted key registry and metadata"] --> D1
    R --> D2
```

If an application keeps only the latest private key, older encrypted data can become unrecoverable. That is why **envelope key ID/version** and dependency inventories are just as important as initial key issuance.

### 11.1. Safe rotation plan

1. **Inventory:** which data, snapshots, backups, object versions, queues, and partners still rely on which public/private keys.
2. **Generate new key pair:** approved algorithm, trusted entropy source, clear owner and policy.
3. **Distribute new public key:** ensure senders fetch from a trusted registry/certificate with parallel support during transition.
4. **Switch new encapsulations:** begin creating `enc_v2` and recording exact version metadata.
5. **Retain old decapsulation:** allow v1 for valid existing data, restricted by permission and purpose.
6. **Migrate when needed:** decrypt/recover DEKs inside an authorized boundary and re-wrap/re-encapsulate under the new public key per protocol without losing data.
7. **Test recovery:** re-read old documents, restore backups, and verify AEAD, policies, and auditing.
8. **Retire/destroy:** once dependencies and retention requirements end, disable/destroy old private keys with approval.

**Merely changing a key alias or default version does not alter previously saved encapsulations.**

### 11.2. Re-encapsulate, rewrap, and re-encrypt

| Operation | Scope of change | When needed? |
| --- | --- | --- |
| **Use KEM public key v2 for new data** | New `enc` use v2; old data stays unchanged. | Scheduled rotation. |
| **Re-encapsulate / rewrap DEK** | Creates new KEM session/wrapping key and re-protects old DEK. | To end dependency on old decapsulation key while DEK remains trusted. |
| **Re-encrypt data** | Generates fresh DEK and re-encrypts plaintext/ciphertext, updating metadata/tags. | DEK compromised, data cipher out of policy, or security requirements changed. |

Not every KEM-encrypted payload format can "re-encapsulate" by **swapping `enc` alone**: if the AEAD ciphertext is bound to the old session key, everything protected by that key must be replaced. Where a **DEK is wrapped separately**, the DEK can be unwrapped/rewrapped while keeping data ciphertext intact if design and AAD permit.

If **private decapsulation key v1 was compromised**, an attacker holding `enc_v1` and corresponding stored data can reproduce the shared secret/wrapping key, potentially recovering DEKs or plaintext. **Rewrapping cannot make data the attacker already copied and decrypted secret again.** Assess compromise timing/likelihood and apply re-encryption/revocation per threat model.

## 12. Forward secrecy and "harvest now, decrypt later" risk

A **static** private decapsulation key, if compromised later, can allow decrypting previously stored encapsulations depending on the scheme and whether session data persists. Hence:

> **Having a KEM does not automatically mean having forward secrecy.**

**Forward secrecy** requires a protocol protecting past session keys against future compromise of long-term keys within a specific threat model; this typically requires **ephemeral** contributions and properly designed management/erasure of secret state.

Examples:

- A sender encapsulates repeatedly using **the server's same static public key**; later server private-key compromise can affect recorded sessions. Never claim forward secrecy merely because the sender used ephemeral randomness.
- A protocol with **ephemeral authenticated key exchange** and session-secret erasure can provide different guarantees per standard/specification.
- Adversaries can store ciphertexts today and await future capability to break classical cryptographic assumptions. Appropriate **post-quantum/hybrid** schemes can mitigate one risk class, yet still require peer authentication and private-key protection.

In long-term storage designs, consider **crypto agility**, rotation, retention, backups, and migration plans, not merely a single session key's lifespan.

## 13. Case study: confidential partner file ingestion service

### 13.1. Requirements

The `secure-ingest-prod` service receives sensitive files from three partners. Files are encrypted with a **random DEK**, and the DEK is protected using a key derived from a KEM between the sender and the receiving service's public key.

Each object stores:

```text
object_id
tenant_id
format_version
kem_suite
recipient_key_id + recipient_key_version
encapsulation
wrapped_dek
wrap_nonce / wrap_tag
data_nonce
ciphertext / data_tag
authenticated_context
```

Requirements:

- `secure-ingest-prod`'s public key must come from a **partner-trusted source**.
- The private decapsulation key is protected by KMS/HSM or corresponding service custody.
- The recipient decapsulates only after object authentication/access permissions are checked.
- **Sender authentication** must exist at the protocol layer, since a base KEM does not authenticate the peer.
- Tenant, object, key version, and ciphersuite metadata are bound into AEAD/context.
- Backups must include valid private-key recovery/decapsulation paths for stored data.

### 13.2. Flawed design

```text
1. Accept requests with arbitrary keyId and encapsulation.
2. Try every private key in KMS until decapsulation reports no error.
3. Use sharedSecret directly as an AES key.
4. Decrypt ciphertext without verifying proper tag/AAD.
5. Trust request-supplied tenantId without checking IAM/context.
6. Log secret/DEK for debugging on failure.
```

Risks:

- Can become a **decapsulation oracle/confused deputy** and use out-of-scope keys.
- Decapsulation not throwing **does not prove** the sender is authorized or the ciphertext is trustworthy.
- Missing standard KDF/AEAD weakens data encryption.
- Swapped tenant metadata can cause cross-tenant reads/writes.
- Logs expose secrets and expand compromise scope.
- Missing versioned metadata breaks rotation/restore.

### 13.3. Improved design

```text
1. Identify authenticated partner and object scope from a trusted mechanism.
2. Validate format, size, suite, recipient key ID/version.
3. Select only the authorized private key for the exact environment/tenant/purpose.
4. Invoke Decapsulate via an evaluated adapter / appropriate KMS/HSM.
5. Execute standard key schedule with full transcript/context.
6. AEAD unwrap DEK with version-correct nonce, tag, and AAD.
7. AEAD decrypt file with DEK, verifying tag before accepting content.
8. Verify business authorization, object state, replay/idempotency.
9. Return plaintext only within authorized scope; log metadata instead of secrets.
10. Track old key versions and periodically test restores.
```

If the company later suspects private decapsulation key v1 was leaked, responders must identify **all v1 encapsulations** across data, backups, and partner systems, scope potentially decryptable records, then decide on migration/re-encryption and notifications per policy. Publishing public key v2 to senders alone **does not remove risk for old stored data**.

## 14. Common mistakes when designing decapsulation

| Misconception / mistake | Reality to remember |
| --- | --- |
| "Decapsulation is plaintext decryption." | KEM decapsulation produces a shared secret; AEAD decryption is a separate step. |
| "KEM encapsulation must be kept secret." | `enc` can typically be transmitted publicly; private keys and shared secrets are the secrets. |
| "Public keys aren't secret, so any source works." | Substituting public keys tricks senders into encapsulating to an attacker. |
| "Recipient decapsulating proves who sent it." | Base KEM **does not authenticate senders**. |
| "Decapsulate didn't throw means ciphertext is valid." | Some KEMs use **implicit rejection**; AEAD/authentication is still required. |
| "Use shared secret straight as AES key." | Follow the protocol's key schedule/KDF and domain separation. |
| "Every KEM call prevents replay." | `enc` can be reused and yield the same secret; separate replay/nonce handling is needed. |
| "Using X25519 means post-quantum KEM." | X25519/DHKEM is classical; ML-KEM is a different post-quantum family. |
| "Switching alias to v2 re-encrypts all old data." | Old encapsulations and ciphertexts usually still depend on private key v1. |
| "Rotating the private key fixes already-exposed data." | Cannot revoke ciphertexts an attacker already decrypted/copied. |
| "Non-exportable KMS/HSM stops all unauthorized use." | Compromised IAM can abuse the decapsulation API without exporting private keys. |
| "Hybrid only needs concatenating two secrets and SHA-256." | Must use an analyzed combiner/key schedule and downgrade protection. |
| "KEM inherently has forward secrecy." | Compromise of a static decapsulation key can affect historical ciphertexts/sessions. |
| "Log shared secret to compare both sides." | Logs become a secret-leak channel; use test vectors/safe telemetry. |

## 15. Decapsulation testing matrix

| Test group | Case | Expectation |
| --- | --- | --- |
| **Happy path** | Encapsulate and decapsulate with matching key pair | Both shared secrets match per KEM contract; AEAD opens data cleanly. |
| **Wrong private key** | Decapsulate `enc` with different key | Data rejected; key/AEAD mismatch or API rejects safely. |
| **Tampered encapsulation** | Flip one byte in `enc` | Plaintext rejected; error/implicit rejection follows spec. |
| **Tampered data** | Modify ciphertext or authentication tag | AEAD rejects; never returns unauthenticated plaintext. |
| **Wrong AAD** | Change bound tenant, object, or ciphersuite | Integrity verification fails. |
| **Untrusted public key** | Sender given attacker-crafted public key | Blocked before encapsulation by trust policy. |
| **Wrong issuer/sender** | Unauthorized sender capable of creating `enc` | Rejected at authentication/authorization layer. |
| **Unsupported algorithm** | Propose suite outside allowlist | Rejected; never falls back to weak suite on request. |
| **Malformed ciphertext** | Oversized, empty, malformed `enc` | Input capped; rejected safely without DoS. |
| **Cross-tenant key** | Key ID from different tenant/environment | Rejected via IAM/registry/context. |
| **Replay** | Re-submit identical encapsulation and message | Handled per replay/idempotency policy; no duplicate side effects. |
| **Rotation overlap** | v1 reads legacy data while v2 serves new data | Both operate within approved scope. |
| **Destroyed key** | Attempt to read record depending on destroyed key | Proof of zero dependencies before destruction; otherwise reported failure. |
| **Provider mismatch** | Sender and receiver use different providers/encodings | Interoperability verified by test vectors, never guessed formats. |
| **Load test** | High concurrency decapsulation requests | CPU/KMS/HSM quotas and latency remain bounded. |
| **Compromise response** | Private key or Decapsulate IAM compromised | Isolate, rotate, assess historical records, verify revocation works. |

In negative tests, **do not demand every algorithm throw immediately when `enc` is modified**. The essential criterion is that **the application rejects invalid messages or avoids leaking data** and the library obeys its standardized contract.

## 16. Production decapsulation design checklist

Before deploying, answer:

1. **Purpose:** using KEM for a channel, data package, DEK protection, or standard protocol? Avoiding confusion with AEAD decrypt/key unwrap?
2. **Algorithm:** DHKEM, ML-KEM, or hybrid? Approved for the system at a specific security level and version?
3. **Public key origin:** how do senders authenticate `pk` via PKI/registry/pinning or trust mechanisms?
4. **Private key:** where is the private decapsulation key generated and stored? Exportable? Do KMS/HSM/providers support the exact algorithm?
5. **Context binding:** are algorithm, version, sender/recipient, tenant, purpose, and transcript fixed in KDF/AAD/signatures?
6. **Data plane:** does the shared secret pass through an approved key schedule before becoming an AEAD key/KEK?
7. **Authenticated encryption:** are nonces, tags, AAD, and ciphertext formats verified per standard?
8. **Failure handling:** are implicit rejection, format errors, wrong private keys, and anti-oracle protections handled properly?
9. **Authorization:** who may call Decapsulate, on which key versions/contexts? Is data-access authorization enforced at the business layer?
10. **Replay:** do messages carry sequences/nonces/session IDs/idempotency sufficient to stop replay?
11. **Rotation:** are key IDs/versions saved, old-data reads supported, migration planned, and unreferenced versions retired?
12. **Recovery:** can backups restore **both data and private decapsulation keys/authorized key usage paths**?
13. **Compromise:** if private keys or API permissions leak, can impact on historical data be triaged and trust rebuilt?
14. **Crypto agility:** is there a standardized migration path from classical KEMs to PQ/hybrid if the threat model shifts?
15. **Audit:** are actor, key ID, operation, outcome, and state logged without recording secrets/DEKs/plaintext?
16. **Testing:** tested wrong keys, tampered `enc`, wrong AAD, unsupported algorithms, cross-tenant, replay, rollback, destroyed keys, and concurrent load?

**Remember:** **Decapsulation** uses a **private KEM key** and **encapsulation** to reproduce a **shared secret**, not to directly decrypt user content. Protecting data properly requires combining **KEM + KDF/key schedule + AEAD** under an evaluated protocol, alongside authenticating public keys, managing key versions, restricting Decapsulate permissions, and preparing rotation/revocation/backups. When a private key leaks, risk can extend to historical ciphertexts; KMS/HSM and auditing help only when deployed alongside IAM, secret management, and disciplined incident response.
