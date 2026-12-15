# HMAC: Hash-Based Message Authentication Code

> **Chapter:** Hashes and MACs  
> **Topic:** HMAC  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — cryptographic key lifecycle management from generation, provisioning, storage, usage, rotation, and revocation to destruction; connecting symmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. The problem HMAC solves

Suppose a payment gateway sends a success notification to `Order Service`:

```json
{
  "orderId": "ORD-1024",
  "status": "PAID",
  "amount": 250000
}
```

The receiving service must answer two questions:

1. **Integrity:** were the message bytes altered in transit or during storage/forwarding?
2. **Key-based authentication:** was the message created by a party holding a secret trusted by the system?

If only `SHA-256(message)` is attached, anyone altering the content can recompute SHA-256 and replace the hash value as well. A plain hash **does not prove possession of a secret**.

**HMAC (Hash-based Message Authentication Code)** is a mechanism for producing a **Message Authentication Code (MAC)** from a **shared secret key** and a message using a supported cryptographic hash function, such as HMAC-SHA-256. Only a party authorized to use the key can produce a valid tag with non-negligible success probability under the mechanism's security assumptions.

```text
Sender                                      Receiver
  Key K                                       Key K
     |                                          |
  HMAC(K, message) ---- tag + message ------> HMAC(K, message)
                                                |
                                         Safe tag comparison
                                                |
                                          Valid / Reject
```

HMAC commonly appears in webhooks, request signing, inter-microservice messaging, certain challenge–response authentication mechanisms, MAC-based tokens, and KDFs such as HKDF.

**HMAC does not encrypt data.** In the example, anyone viewing the message can still read `amount`; the tag only helps detect modification and authenticate the message by key. If payload confidentiality is needed, also use TLS, encryption, or AEAD such as AES-GCM depending on the goal.

### After this lesson you should be able to

- Distinguish **hashes**, **MACs**, **HMAC**, **digital signatures**, and **AEAD**.
- Explain the HMAC formula and the roles of the key, hash function, `ipad`, `opad`, and tag.
- Generate, protect, use, and rotate HMAC keys across their proper lifecycle.
- Compute and verify HMAC-SHA-256 in Java 17 using JCA.
- Design request/webhook signing with canonicalization, timestamps, nonces, and replay protection.
- Understand KMS/HSM boundaries, `GenerateMac`/`VerifyMac` permissions, auditing, and incident response on key exposure.

---

## 2. Foundational concepts

| Concept | Function | Has secret key? | Hides content? |
|---|---|---|---|
| **Cryptographic hash** | Produces a fixed digest from a message, e.g., SHA-256. | No. | No. |
| **MAC** | Produces a verification tag for a message using a shared secret. | Yes. | No. |
| **HMAC** | A MAC construction based on a cryptographic hash function and a secret key. | Yes. | No. |
| **Digital signature** | Signed with a private key; verified with the corresponding public key. | Private signing key must be secret. | No. |
| **AEAD** | Encrypts content and creates an authentication tag over ciphertext/AAD. | Has a secret encryption key. | Yes, for encrypted plaintext. |

### 2.1. Hashing is not authentication

With SHA-256:

\[
d = SHA256(message)
\]

The recipient can recompute the digest and compare it with `d`. However, **anyone** who knows the message can compute the same digest; an attacker can alter both the content and the digest without needing any key.

Hashing is useful for lookups, indexing, checksums when digests arrive from an **authenticated source**, inputs to signatures, Merkle trees, or other cryptographic constructions. Attaching a hash in the same untrusted channel by itself **does not provide sender authentication**.

### 2.2. MACs use a shared secret

With a MAC:

\[
tag = MAC(K, message)
\]

The verifier knows `K` or can invoke a system checking the MAC under `K`. If the tag is valid, the verifier has evidence that the message was created by **a party able to use that key**, not automatically one specific individual.

Because the verifier can also know `K`, HMAC does not provide public proof of "which exact party holding the key created the message." When many parties should verify without being able to sign, asymmetric digital signatures are typically more suitable.

### 2.3. HMAC differs from SHA-256(message + secret)

Homemade constructions such as:

```text
SHA256(secret || message)
SHA256(message || secret)
SHA256(secret || timestamp || message)
```

**do not replace HMAC**. They lack HMAC's structure and security analysis, and can fail when using Merkle–Damgård hash functions or ambiguous field concatenation.

For example, with `SHA256(secret || message)`, certain hash constructions have the *length-extension* property: an attacker can compute the hash of an extended message without knowing the secret under careless protocols. HMAC is designed to prevent this misuse. Never implement HMAC manually by concatenating a secret.

## 3. How does the HMAC formula work?

For hash function \(H\), secret key \(K\), and message \(m\):

\[
HMAC(K,m)=H\left((K' \oplus opad)\,\Vert\,H((K' \oplus ipad)\,\Vert\,m)\right)
\]

Where:

- `K'`: the key normalized to the hash function's block size. If the key is longer than a block, it is hashed first; if shorter, it is zero-padded to the block size.
- `ipad`: byte `0x36` repeated to match the block size.
- `opad`: byte `0x5c` repeated to match the block size.
- `⊕`: bitwise XOR byte by byte.
- `||` or `\Vert`: byte string concatenation.
- `H`: chosen hash function, e.g., SHA-256.

```mermaid
flowchart TD
    K["Secret key K"] --> N["Normalize into K' to block size"]
    N --> I["XOR with ipad"]
    N --> O["XOR with opad"]
    M["Message m"] --> C["Concatenate (K' XOR ipad) || m"]
    I --> C
    C --> Inner["H: inner digest"]
    Inner --> D["Concatenate (K' XOR opad) || inner digest"]
    O --> D
    D --> Tag["H: HMAC tag"]
```

**HMAC-SHA-256** has several important parameters:

| Parameter | Value / meaning |
|---|---|
| Hash function | SHA-256 |
| SHA-256 block size | **64 bytes** (512 bits) |
| Full digest/tag size | **32 bytes** (256 bits) |
| Example HMAC key | 32 random bytes (256 bits) |
| `ipad` | 64 bytes of `0x36` |
| `opad` | 64 bytes of `0x5c` |
| Transmitted tag | Usually full 32 bytes; protocols may specify truncation per security policy |

Do not confuse SHA-256's **64-byte block size** with its **32-byte digest length**. For SHA-512, the block size is 128 bytes and the full digest is 64 bytes.

### 3.1. Why are there inner and outer hash passes?

HMAC wraps the message in two distinct key-dependent operations:

1. **Inner hash** processes the key XORed with `ipad` and the message.
2. **Outer hash** processes the key XORed with `opad` and the inner digest.

This structure has clearer security analysis than "prepending/appending secret to message." The constants `ipad`/`opad` separate the two processing domains. In applications, call Java's `Mac` library or KMS/HSM APIs; never hand-code `ipad` and `opad` to avoid bugs or key leakage.

### 3.2. Is HMAC immune to SHA-256 collisions unconditionally?

No security algorithm allows ignoring assumptions or bounds. However, HMAC's security **is not deduced simply from a slogan like "digests never collide."** It relies on the cryptographic properties of the keyed-hash construction, key quality, underlying hash algorithm, and proper tag checking.

HMAC using a hash function with collision issues may retain some analyzed properties, yet **you should not select HMAC-MD5 or HMAC-SHA-1 for new designs** when HMAC-SHA-256 or approved algorithms are available. Choose according to standards and practical policy.

---

## 4. Guarantees and limits of HMAC

### 4.1. HMAC protects integrity and key-based authentication

Sender computes:

```text
tag = HMAC-SHA256(K, bytesToAuthenticate)
```

Recipient computes:

```text
expected = HMAC-SHA256(K, bytesToAuthenticate)
accept = constantTimeEqual(expected, receivedTag)
```

If a single byte in `bytesToAuthenticate` changes, the old tag almost certainly fails under the right key. However, this security conclusion applies **only to the bytes actually fed into the MAC**. If only the body is signed, an attacker can attempt to change the URL, HTTP method, recipient, or metadata without changing the body/tag.

### 4.2. HMAC does not protect confidentiality

The message accompanying an HMAC can still be plaintext:

```text
message = "account=123&balance=100000"
tag     = HMAC(K, message)
```

The tag does not encrypt `balance`. Use TLS for transit traffic, AEAD for data needing encryption at the application or storage layer, and appropriate read permissions.

### 4.3. HMAC does not prevent replay on its own

An attacker can resend an **intact old message and tag**. While the key remains valid and the verifier checks only the MAC, the request will be accepted again.

Example operation:

```text
POST /payments/transfer
{"amount":1000000,"destination":"A"}
```

A valid HMAC does not mean the request runs only once. You need timestamps, unique nonces, a replay store, and/or business-layer idempotency depending on the protocol.

### 4.4. HMAC does not replace business authentication/authorization

A `keyId` selects an HMAC key. If the key belongs to `merchant-42`, a valid MAC proves the request came from **a holder of merchant-42's key**. It does not prove the caller is allowed to refund `merchant-7`'s order, or modify objects the API failed to authorize.

Bind key IDs to the exact tenant, workload, environment, and permission scope. Perform authorization checks after message authentication and before processing data.

### 4.5. HMAC is not a public digital signature

With HMAC, MAC creator and verifier typically hold the same secret. Therefore either party can generate tags. This fits trusted service-to-service communication, but is insufficient when a recipient needs to prove to a third party that **only the sender** signed the content.

When public verification or separating signing and verification roles is required, use asymmetric signatures with private/public keys and appropriate PKI; key lifecycles and `Sign` permissions must still be managed.

## 5. Choosing HMAC keys and algorithms

### 5.1. Key strength

An **HMAC key** must be generated by a sufficiently strong random source. For HMAC-SHA-256, a random **256-bit (32-byte)** key is a simple and suitable choice in many systems. Longer keys do not automatically improve security if the generation source is weak or the key leaks.

Do not do:

```java
String key = "admin123";                     // Guessable secret
String key = Long.toString(System.nanoTime()); // Predictable, not a CSPRNG
double value = Math.random();                // Never use for cryptographic key generation
```

Generate keys via `KeyGenerator` or KMS/HSM configured for HMAC purposes.

### 5.2. Must an HMAC key be exactly 32 bytes?

There is no general rule that every HMAC-SHA-256 key must be **exactly** 32 bytes; HMAC defines rules for keys shorter or longer than the block size. However, strength depends on entropy and policy. **32 cryptographically random bytes** is an easy-to-manage default in these examples.

Keys exceeding the block size are hashed during key normalization; endlessly increasing byte length does not equate to endlessly increasing security. A short password padded or repeated to 32 bytes still has low entropy.

### 5.3. Separating keys by purpose, environment, and identity

Never reuse the same key for:

- Partner webhooks across multiple partners.
- Internal session tokens and partner APIs.
- AES-GCM database encryption.
- Signing audit events.
- Production and staging environments.

Example logical names:

```text
hmac/webhook/merchant-42/prod/v3
hmac/webhook/merchant-99/prod/v1
hmac/api/orders-internal/prod/v2
aes/dek/orders/prod
```

These are **logical identifiers**, not key material. Systems must map `keyId` to the right key, owner, algorithm, status, and permissions.

If multiple keys must be derived from a single secret of suitable entropy, use a standard KDF with **domain separation**, such as HKDF with distinct `info` per purpose. Calling `HMAC(master, "orders")` ad hoc everywhere without a key schedule/clear spec can cause errors in complex protocols.

### 5.4. Can tags be truncated?

Some protocols allow **truncation** (taking only a leading portion of the tag) per specification, though this alters forgery resistance and must be calculated against attacker trial counts, query rates, key lifetimes, and security policy.

For new applications without special constraints, the simple approach is sending the **full 32-byte HMAC-SHA-256 tag**. Verifiers must enforce the fixed permitted length, reject missing/malformed tags, and never accept tags matching only a prefix.

## 6. HMAC in Java 17: creating and verifying tags

A minimal example using `javax.crypto.Mac`, `KeyGenerator`, and `MessageDigest.isEqual`. The goal is demonstrating the **core cryptography**; identity, authorization, and replay checks belong in subsequent layers.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;

import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class HmacSha256Demo {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int TAG_LENGTH_BYTES = 32;

    private HmacSha256Demo() {}

    static SecretKey newKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance(ALGORITHM);
        generator.init(256);
        return generator.generateKey();
    }

    static byte[] sign(SecretKey key, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(key);
        return mac.doFinal(message);
    }

    static boolean verify(
            SecretKey key, byte[] message, byte[] receivedTag)
            throws GeneralSecurityException {
        // This protocol mandates full HMAC-SHA-256: exactly 32 bytes.
        if (receivedTag == null || receivedTag.length != TAG_LENGTH_BYTES) {
            return false;
        }
        byte[] expectedTag = sign(key, message);
        return MessageDigest.isEqual(expectedTag, receivedTag);
    }

    public static void main(String[] args) throws Exception {
        SecretKey key = newKey(); // Demo: sender and verifier share key
        byte[] message = "orderId=1024;status=PAID"
                .getBytes(StandardCharsets.UTF_8);

        byte[] tag = sign(key, message);
        System.out.println("Tag (Base64): "
                + Base64.getEncoder().encodeToString(tag));

        System.out.println("Valid: " + verify(key, message, tag));

        byte[] modified = "orderId=1024;status=FAILED"
                .getBytes(StandardCharsets.UTF_8);
        System.out.println("Modified valid: "
                + verify(key, modified, tag));
    }
}
```

**Expected output:** with the same key/message/tag, `Valid` is `true`; when the message changes while the tag stays the same, `Modified valid` is `false`.

### 6.1. Key implementation details explained

- `KeyGenerator.getInstance("HmacSHA256")` creates an appropriate HMAC key via the JCA provider.
- `Mac.getInstance("HmacSHA256")` implements structured standard HMAC, avoiding manual secret concatenation.
- **Create a new `Mac` per operation** or manage per-thread instances properly per API; never share a stateful `Mac` instance across concurrent requests.
- `MessageDigest.isEqual` is the appropriate primitive to reduce timing leakage risk when comparing tags. Never use `String.equals`, character-by-character loops, or early return on the first differing byte.
- Base64-encoding the tag only **encodes bytes for text transport**; Base64 **does not encrypt secrets**.
- The example prints the tag for learning; **never print the key**. Valid tags commonly accompany requests, though logging large volumes of messages/tags still requires evaluating access controls, sensitive data, and storage cost.

### 6.2. Do not use static keys in source code

In production, both parties must receive keys through governed procedures: an appropriate secret store, KMS/HSM, or secure distribution mechanism. Never place HMAC keys as strings in source code, committed `.properties` files, Docker images, or debug logs.

`SecretKey.getEncoded()` can return secret bytes if the provider allows key export. **Never log, arbitrarily serialize, or emit these bytes into telemetry**. Keys held in KMS/HSM can be non-exportable and operated via MAC APIs instead of handing raw key bytes to the JVM.

### 6.3. Do you need to hash a message before passing it to HMAC?

HMAC can process messages of practical lengths within resource and library limits. Manually computing `SHA256(message)` and HMACing the digest **changes the protocol**; it is valid only when both sides explicitly specify that behavior and bind adequate metadata.

For large HTTP requests, signing protocols sometimes use `SHA-256(rawBodyBytes)` as **one field in a canonical request**, then HMAC the entire canonical request. That differs from a developer randomly replacing the original message with its digest while the receiver still expects the tag over the original message.

---

## 7. Canonicalization: a valid HMAC over the wrong data is still dangerous

In real APIs, calling `HMAC(key, body)` is not enough. A request also carries method, URL, query, timestamp, sender identity, and fields affecting behavior.

Example of two requests with identical bodies:

```http
POST /v1/payments/charge
Content-Type: application/json

{"orderId":"1024","amount":250000}
```

```http
POST /v1/payments/refund
Content-Type: application/json

{"orderId":"1024","amount":250000}
```

If HMAC protects only the JSON body and the server lacks other controls, an attacker can attempt to **redirect the same body/tag to another endpoint**. A valid MAC only proves the body was signed, not that the path/method remained unchanged.

### 7.1. Recommended fields to include in the signing string

A request-signing protocol can define:

| Field | Why it is needed |
|---|---|
| `protocolVersion` | Separates canonicalization and algorithm versions. |
| `keyId` | Selects the right key, binds signer/tenant to the message. |
| `method` | Prevents redirecting requests from one operation to another. |
| `path` and `query` | Protects the exact resource and parameters. |
| `authority/host` or `audience` | Prevents re-using signatures on another target service if needed by the model. |
| `contentType` when meaningful | Binds how the body is interpreted. |
| `timestamp` | Limits validity period. |
| `nonce/requestId` | Detects replayed requests. |
| `bodyDigest` or body bytes | Protects payload per protocol. |

These values must be packaged with **unambiguous** rules agreed upon by sender and receiver. For example:

```text
method="AB", path="C" -> "ABC"
method="A",  path="BC" -> "ABC"
```

Direct string concatenation cannot distinguish the two cases. The solution is using **length-prefixes**, versioned canonical serialization, or carefully specified HTTP canonicalization.

### 7.2. Canonicalization must be defined down to the byte level

Common discrepancies:

- Case sensitivity of methods or headers.
- Percent-encoding and path normalization.
- Query parameter ordering, duplicate parameter names, `+` vs. `%20`.
- Unicode normalization and charsets.
- JSON with identical meaning but different field order or whitespace.
- Proxies/middleware injecting or stripping headers.
- Bodies parsed and re-serialized into a different format.

If the protocol requires signing the **raw HTTP body**, preserve the exact received bytes per specification, rather than re-serialized JSON after parsing. If the protocol permits canonical JSON, **the exact same specification** must be applied on all sides.

### 7.3. Key ID information must be verified

A client-sent key ID only helps locate a candidate key. The server must restrict key access by **partner, tenant, environment, and trusted algorithm**. Never let senders pick arbitrary key IDs, or trust `role=admin` inside a signed body to self-escalate privileges.

A proper verification step maps `credential/keyId → principal → permissions`, then enforces specific authorization for the request.

## 8. Java 17 example: unambiguous canonical request encoding

The snippet below demonstrates constructing bytes to sign. It includes **version**, length-prefixed text fields, and the SHA-256 of the **exact raw body**. This avoids byte ambiguity, though it does not fully handle URL/proxy normalization rules by itself; both parties must agree on and validate input fields.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class CanonicalRequest {
    private CanonicalRequest() {}

    public static byte[] encode(
            String keyId,
            String method,
            String authority,
            String pathAndQuery,
            String contentType,
            long timestampSeconds,
            byte[] nonce,
            byte[] rawBody)
            throws IOException, NoSuchAlgorithmException {

        if (nonce == null || nonce.length != 16) {
            throw new IllegalArgumentException("Nonce must be 16 bytes");
        }

        byte[] bodyDigest = MessageDigest.getInstance("SHA-256")
                .digest(rawBody);

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        DataOutputStream stream = new DataOutputStream(output);
        field(stream, "hmac-request-v1");
        field(stream, keyId);
        field(stream, method);
        field(stream, authority);
        field(stream, pathAndQuery);
        field(stream, contentType);
        stream.writeLong(timestampSeconds);
        bytes(stream, nonce);
        bytes(stream, bodyDigest);
        stream.flush();
        return output.toByteArray();
    }

    private static void field(DataOutputStream stream, String text)
            throws IOException {
        bytes(stream, text.getBytes(StandardCharsets.UTF_8));
    }

    private static void bytes(DataOutputStream stream, byte[] data)
            throws IOException {
        stream.writeInt(data.length);
        stream.write(data);
    }
}
```

To sign:

```java
// key is a securely provisioned HmacSHA256 SecretKey.
// Never transmit the key alongside the request.
byte[] canonicalBytes = CanonicalRequest.encode(
        "merchant-42-v3",
        "POST",
        "api.example.internal",
        "/v1/orders/1024/confirm",
        "application/json",
        timestampSeconds,
        nonce16Bytes,
        rawBodyBytes);

byte[] tag = HmacSha256Demo.sign(key, canonicalBytes);
```

Variables `key`, `timestampSeconds`, `nonce16Bytes`, and `rawBodyBytes` in the usage snippet are supplied by the application/protocol; it is not a standalone `main` program. Upon verification, the server must **reconstruct the exact same canonical bytes** from the actual request and trusted metadata, then verify the tag per protocol.

In particular, never "fix" mismatched fields by pulling sender header values and overwriting the routed server request. For example, if `authority` binds the audience, determine it from a trusted proxy/host-validation source.

---

## 9. Replay protection: what HMAC cannot do alone

An attacker capturing a `(message, tag)` pair can replay it intact. HMAC remains valid as long as the key is active, so **freshness** mechanisms must be added when required by business logic.

### 9.1. Timestamps and validity windows

Example request field:

```text
timestamp = 2026-11-28T02:00:00Z
```

The server can accept requests only when `timestamp` falls within a narrow time window around synchronized clocks. This limits long-term reuse but **does not block replays within that window**.

The timestamp must be inside the MACed message, not merely in an external header an attacker could edit.

### 9.2. Nonce or request ID

The sender generates a nonce with suitable entropy; the receiver records **accepted** nonces per `(principal/keyId, nonce)` for at least the duration covering the timestamp window.

```mermaid
flowchart TD
    A["Request + HMAC tag"] --> B["Check format, time window"]
    B --> C["Look up key by principal/keyId"]
    C --> D["Recompute HMAC and verify tag"]
    D -->|Invalid| X["Reject"]
    D -->|Valid| E["Atomically claim nonce in shared store"]
    E -->|Already exists| X
    E -->|New| F["Check authorization and idempotency"]
    F --> G["Execute business logic"]
```

**Claiming a nonce must be atomic**: if two instances receive duplicate requests simultaneously, "check absent then insert" must execute as an indivisible operation. Redis `SET key value NX EX ...`, a database unique constraint, or another primitive can achieve this depending on availability and reliability needs.

Write nonces to the replay store **only after the MAC verifies valid** so unauthenticated actors cannot trivially fill storage or pre-claim valid nonces. Rate limits and input bounds are still necessary.

### 9.3. Idempotency is not a nonce

Nonces prevent reusing the same authentication proof; **idempotency keys** and business-state checks prevent executing an action twice, even when a client retries a valid request with a new nonce after a network error.

For payments or state-mutating transactions, both may be needed:

- Block replays of old signed requests.
- Ensure a business operation with `operationId` executes only once against durable state.

## 10. HMAC in webhook authentication

Webhooks are a very common HMAC use case.

Example provider request:

```http
POST /webhooks/payment HTTP/1.1
Content-Type: application/json
X-Event-Key-Id: webhook-prod-v2
X-Event-Timestamp: 1795831200
X-Event-Signature: <base64-hmac-tag>

{"eventId":"evt-908","type":"payment.completed"}
```

This is an illustrative example; **header names and signing-string rules vary by provider**. When integrating third parties, follow their exact documentation on signed bytes, encoding, timestamps, and signature checking.

Verifier workflow:

1. Check request size, content type, and header format.
2. Look up the right provider/environment webhook key via a trusted mapping.
3. Reconstruct the **exact bytes** the protocol requires as HMAC input.
4. Compute HMAC using the configured algorithm; compare tags with a safe function.
5. Verify expiration, event ID/nonce, and replay protection.
6. Only then parse and process the event against business state; never infer an event is authorized solely because the MAC passed.
7. Log metadata for auditing, avoiding raw secrets and sensitive data.

### 10.1. Two common mistakes

**Mistake 1 — Parsing then re-serializing JSON:**

```java
// Protocol-incorrect pseudocode if provider signed raw body:
String reconstructedJson = jsonSerializer.toJson(parsedObject);
byte[] mac = HmacSha256Demo.sign(
        key, reconstructedJson.getBytes(StandardCharsets.UTF_8));
```

The same JSON object may differ in whitespace or field ordering; if the protocol signed raw bytes, the tag will mismatch. Capture the exact body bytes before middleware mutates them.

**Mistake 2 — Using the wrong key across multiple webhooks:**

Sharing one HMAC key across all merchants means exposing one tenant or service impacts multiple parties. Separate keys by origin identity, purpose, and environment, or follow provider key mechanisms per integration docs.

### 10.2. Example of trust boundaries

If a webhook with a valid MAC reports `payment.completed` for order `ORD-1024`, the application must still reconcile amount, currency, merchant, order status, and transaction ID. HMAC proves the message was created under a trusted key; **it does not prove the payment details make business sense**.

---

## 11. HMAC in challenge–response and KDFs

### 11.1. Challenge–response

To let Party A prove possession of a key without sending the key directly:

```mermaid
sequenceDiagram
    participant A as Client
    participant B as Server
    A->>B: Request auth, send identity/keyId
    B-->>A: Random challenge + session context
    A->>A: response = HMAC(K, challenge || context)
    A->>B: response
    B->>B: Verify HMAC, unused challenge, session, and identity
    B-->>A: Auth succeeded/failed
```

Challenges must be fresh, unpredictable, time-limited, and bound to the appropriate session/context. Returning a static HMAC response across sessions leads to replay vulnerabilities.

### 11.2. HMAC as a component of HKDF

**HKDF (HMAC-based Extract-and-Expand Key Derivation Function)** uses HMAC to extract and expand key material from a secret source with appropriate entropy.

Model:

```text
Input Keying Material (IKM) + salt
               |
       HKDF-Extract (HMAC)
               |
             PRK
               |
       HKDF-Expand(info, L)
               |
      Derived key for specific purpose
```

- `IKM`: input keying material, e.g., a shared secret from a key-establishment mechanism.
- `salt`: auxiliary value; typically need not be secret.
- `PRK`: intermediate *Pseudorandom Key*, must be protected.
- `info`: context label, e.g., `orders-api/hmac/v1`, providing purpose separation.
- `L`: output length to derive within HKDF limits.

**HMAC is a building block of HKDF, yet calling HMAC once arbitrarily does not automatically form a secure key derivation protocol.** When using HKDF, implement per RFC 5869 or standard APIs and define `info`/salt per protocol.

### 11.3. HMAC is not a standalone choice for password storage

HMAC-SHA-256 with a shared secret does not become a high-cost password hashing method. Human-chosen passwords have low entropy and require **password hashing/KDF** such as Argon2id, scrypt, or PBKDF2 per policy, with unique salts and proper cost parameters.

PBKDF2 may use HMAC internally as a PRF; that **does not mean** storing `HMAC(serverKey, password)` directly is a good password storage design for new applications.

## 12. Managing HMAC keys with KMS/HSM

An HMAC key is **symmetric cryptographic key material**. Because MAC creator and verifier often share the key, provisioning and protection workflows carry specific risks.

### 12.1. Two usage models

**Model A — application holds key in memory:**

```text
Key store/KMS/secret delivery -> app fetches authorized HMAC key
                               -> Mac.init(key)
                               -> mac.doFinal(message)
```

Pros: low latency, local handling of high request volumes. Cons: raw key exists in runtime, heap dumps, crash dumps, or logs if mishandled; caching/rotation management is harder.

**Model B — KMS/HSM holds key and exposes MAC operations:**

```mermaid
flowchart LR
    App["Application"] -->|"GenerateMac / VerifyMac (if supported)"| KMS["KMS/HSM"]
    IAM["IAM + key policy"] --> KMS
    KMS -->|"Tag or verification result"| App
    KMS --> Audit["Audit log"]
```

Pros: raw key may never leave the KMS/HSM boundary; MAC creation and verification permissions can be separated by service. Cons: network, latency, quotas, cost, payload limits, and availability.

**Not every KMS supports HMAC keys or `GenerateMac`/`VerifyMac`.** Support varies by provider, key type, algorithm, and service. Check official documentation and actual IAM configurations.

### 12.2. Key administration differs from MAC creation permissions

Protecting key bytes inside an HSM does not stop a compromised workload from **legitimately calling `GenerateMac`** on attacker-supplied content. Therefore restrict:

- Which identities can generate MACs; which can only verify.
- Which keys/tenants/environments an identity may use.
- Which APIs/message types an application may tag.
- Data scopes and business authorization.
- Call rates, anomaly alerts, and correlation ID tracing.

HMAC keys for stored messages require a version-retention strategy to keep verifying historical records; keys for short-lived requests can drop old verification faster during rotation.

### 12.3. Distinct roles of HMAC, KEK/DEK, and envelope encryption

One system design may simultaneously use:

| Key | Algorithm/function | Role |
|---|---|---|
| **HMAC key** | HMAC-SHA-256 | Authenticate requests or inter-service messages. |
| **DEK** | AES-GCM | Encrypt/authenticate stored payloads. |
| **KEK** | Wrapping in KMS | Protect DEKs at rest/in transit. |
| **Private signing key** | Ed25519/RSA-PSS/ECDSA per policy | Digital signing when public-key verification is required. |

**Never share raw key bytes** between HMAC and AES-GCM simply because both are symmetric cryptography. Envelope encryption protects DEK storage; HMAC protects message origin/integrity; both require separate permissions and lifecycles.

A flow carrying sensitive data may have both an HMAC request and an AES-GCM body. Do not stack them carelessly: AEAD already has an authentication tag for encrypted content, while request HMAC binds method/path/timestamp per API protocol. Each layer's security goal must be clear.

---

## 13. HMAC key lifecycle

| Stage | Decisions to make | Recommended controls |
|---|---|---|
| **Generation** | Algorithm, length, entropy source, owner. | CSPRNG/KMS/HSM; HMAC-SHA-256 with strong key. |
| **Provisioning** | Who needs to generate MACs, who needs to verify? | Secure distribution channel, workload identity, minimal parties holding raw keys. |
| **Storage** | Key in KMS/HSM, secret store, or app RAM? | Encryption at rest, IAM, export limits, copy and backup control. |
| **Usage** | Which exact bytes are signed? What tag format? | Canonicalization, safe compare, replay protection, authorization. |
| **Rotation** | When to create K2? How long to accept K1? | Key ID/version, overlap window, synchronized two-sided testing. |
| **Revocation** | How to block K1 upon suspected compromise? | Disable/revoke policy, stop verifying K1 tags, purge caches. |
| **Destruction** | Do historical messages or backup restores still need verification? | Retention policy, copy inventory, deletion approval, DR readiness. |

### 13.1. Generation and provisioning

Symmetric keys must be generated using a cryptographic random source. For partner APIs, each partner should have a separate key provisioned over an authenticated, secure channel. Never send raw keys in tickets, chat, plain email, or repositories.

For internal services, prefer workload identity and short-lived secret delivery. KMS/HSM can control MAC operations where supported, limiting where plaintext keys appear.

### 13.2. Two-sided rotation

With HMAC, sender and verifier must coordinate key replacement:

```text
T0: Client signs with K1; Server verifies K1
T1: Server knows K1 and K2, enforcing permission/version bounds
T2: Client switches to signing with K2
T3: Server stops accepting K1 tags after overlap window
T4: Revoke/destroy K1 per policy and inspect copies
```

During transition, requests carry `keyId` so the server picks the right version. **Never blindly loop through every secret key** as this widens error surfaces, cost, and principal ambiguity.

K1's acceptance window must be bounded by request/token lifetime and risk. When a key is exposed, prioritize rejecting the old key under incident response; do not keep long transition windows merely for deployment convenience.

### 13.3. Revocation does not recall leaked tags or distributed keys

Revoking IAM permissions for a service blocks future KMS calls, yet if the raw HMAC key was already copied onto that machine, an attacker can still compute HMACs **outside KMS**. Coordinate:

- Stop accepting the compromised `keyId` at verifiers.
- Issue a new key and update all authorized parties.
- Revoke remaining secrets/sessions/access rights.
- Inspect anomalous requests or events during the exposure window.
- Review processed data and incident notification duties if any.

### 13.4. Key destruction and verifying stored data

Unlike asymmetric signatures (where a public key can be kept to verify old signatures), HMAC requires the **secret key or verification capability under that key**. Destroying all copies of K1 can prevent applications from re-verifying HMACs on historical records.

Therefore, distinguish:

- **Short-lived HMAC for request acceptance:** verification can stop once the request lifetime window expires.
- **HMAC for logs, evidence, or long-term stored messages:** requires corresponding key-retention and verification-access policies, or a suitable digital signature/timestamping architecture if long-term proof is needed.

Do not keep raw HMAC keys indefinitely just out of fear of losing verification capability; that is a risk and compliance design decision to settle before deployment.

## 14. Auditing and HMAC incident response

### 14.1. What should be audited

- `principal`, `keyId` (or equivalent non-sensitive identifier), environment, timestamp, and correlation ID.
- MAC verification outcomes, authorization failures, format errors, and replay counts.
- Key creation, import, rotation, disabling, grant issuance, or policy modification events.
- Unusual spikes in `GenerateMac`/`VerifyMac` calls when supported by KMS/HSM.
- Request sources, sudden increases in invalid tags, or cross-tenant anomalies.

Never log raw HMAC keys, DEKs/private keys, full bearer tokens, sensitive plaintext, payment info, or entire encryption contexts containing secrets. Ensure logs are protected against tampering/deletion.

### 14.2. HMAC key compromise scenario

**Scenario:** `merchant-42` leaks its webhook secret in a public configuration.

1. Identify key ID, version, distribution locations, and likely exposure window.
2. Disable the old secret from producing valid tags per incident response; issue a new key.
3. Update configs on relevant endpoints, shortening transition windows accordingly.
4. Audit anomalous accepted requests during the exposure window.
5. Reconcile order and payment states; remediate any forged operations.
6. Purge old secrets/copies from runtimes, secret stores, pipelines, and backup environments per policy.
7. Verify rotation flow and monitor return to normal operation.

**You cannot prove a received message came from the real merchant solely because its HMAC verified during a key-exposure window.** This is a critical limitation of symmetric authentication.

### 14.3. When KMS/HSM is unavailable

If an application relies on KMS `VerifyMac`, network/quota failures can prevent verifying requests. Never **accept unauthenticated messages** to "keep the service running." Use bounded retries, backoff, queues, circuit breakers, or fail-closed rejection per policy.

Caching raw HMAC keys reduces KMS dependency but prolongs secret residency in runtime; define TTL, usage scope, and revocation response. This trade-off depends on the threat model and availability requirements.

## 15. Typical mistakes when using HMAC

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Using `SHA256(message)` as a signature. | Attackers modify message and recompute hash. | Use keyed HMAC or proper digital signatures. |
| Homemade `SHA256(secret \|\| message)`. | Not standard HMAC; vulnerable to length extension/protocol bugs. | `Mac.getInstance("HmacSHA256")`. |
| Storing HMAC keys in Git, images, or logs. | Anyone obtaining the key can forge tags. | Appropriate KMS/HSM/secret manager and runtime access control. |
| Sharing one key across all tenants/environments. | Compromising one impacts many. | Separate keys per trust boundary and purpose. |
| Signing only body, omitting method/path/audience. | Easy to replay tag across operations/contexts. | Canonical request containing all semantics-affecting fields. |
| Re-serializing JSON before verifying raw-body webhook. | Alters signed bytes or introduces parser differences. | Verify exact bytes per provider specification. |
| Comparing tags with `String.equals` or early-exit loops. | Can leak tag info via timing. | Appropriate MAC comparison primitive and fixed tag length. |
| Accepting overly short tags or prefix-only checks. | Increases forgery probability. | Fixed, adequately strong length/encoding per protocol. |
| Checking timestamps only. | Replays still succeed within the window. | Atomic nonce store, idempotency. |
| Trusting client-sent `keyId`/role blindly. | Identity and privilege confusion. | Trusted key ID mapping, business authorization. |
| Using HMAC instead of AES-GCM. | HMAC does not hide data. | AEAD/TLS for confidentiality. |
| Using HMAC when public verification is needed. | Anyone knowing the secret can forge MACs. | Asymmetric signatures + trust chain when appropriate. |
| Accepting K1 indefinitely after rotation. | Old key remains exposed to abuse. | Clear overlap window; disable old-version verification. |
| Disabling KMS key assuming cached copies vanish. | Cached raw keys still work locally. | Reject old key ID, purge copies, inspect runtimes. |
| Using HMAC on passwords as general password hashing. | Lacks full cost against password guessing. | Dedicated password KDF/hash designed for passwords. |

## 16. Case study: signing payment notifications between two Java services

### 16.1. Context

An ordering platform has two services:

- `payment-service` emits payment events.
- `order-service` consumes events and updates order states.

Requirements:

- Events must not be tampered with in transit.
- `order-service` verifies events were created under a valid key from the legitimate source.
- Old events must not be processed twice.
- Keys can rotate without full system downtime.
- Key leakage in one tenant or environment must not affect others.

### 16.2. Proposed design

**Step 1 — keys:** create a dedicated HMAC-SHA-256 key for `payment-prod → order-prod`, stored via governed mechanisms. Grant `payment-service` MAC creation rights; grant `order-service` verification rights or access to a protected secret per design.

**Step 2 — format:** each event includes `eventId`, `merchantId`, `orderId`, `amount`, `currency`, `timestamp`, `nonce`, `keyId`. Explicitly define canonical bytes covering source/target context and payload.

**Step 3 — signing:** payment service generates the HMAC tag over canonical bytes. Messages travel over TLS. Raw secrets **never** travel with requests.

**Step 4 — verification:** order service looks up the key from mapped `keyId`, validates timestamp, recomputes HMAC, compares tags, atomically claims the nonce, and checks whether the event was already processed.

**Step 5 — permissions and business checks:** reconcile event against the right merchant/order/currency/amount, validate state before confirming; persist idempotent processing result.

**Step 6 — operations:** log audit metadata, alert on invalid-tag/replay spikes; rotate K1→K2 with bounded overlap; run K1-compromise drills.

### 16.3. Attack analysis

| Scenario | Solved by HMAC? | Additional controls |
|---|---|---|
| Attacker alters `amount` without knowing key. | Yes: tag invalidates if `amount` is in signed bytes. | Never ignore verification failures. |
| Attacker reads payload in transit. | No: HMAC does not encrypt. | TLS and sensitive-data protection. |
| Attacker replays an intact old event. | No: old tag remains valid. | Nonce/event ID/idempotency. |
| Attacker redirects URL to another endpoint. | Only if URL/method/audience are bound into MAC and verified. | Complete canonicalization. |
| Workload leaks HMAC key. | Origin guarantee is lost. | Revoke K1, rotate, audit logs and data. |
| Payment service sends invalid business event with valid tag. | HMAC remains valid under the key. | Authorization and business validation. |
| Verifier shares one secret across all merchants. | Very wide blast radius. | Per-tenant key separation and KMS permissions. |

### 16.4. When to consider digital signatures?

If many partners must verify messages independently without receiving MAC creation capability, or the system needs long-term public-key verification evidence, consider **Ed25519/RSA-PSS/ECDSA** with appropriate public-key distribution.

This is an architectural decision based on **trust relationships and key management**, not merely algorithm speed. Whether using HMAC or digital signatures, requests still need replay protection and authorization.

---

## 17. Production HMAC implementation checklist

### Cryptographic design

- [ ] Use standard HMAC such as `HmacSHA256` with vetted libraries/providers.
- [ ] Never use plain SHA-256 or homemade secret concatenation instead of a MAC.
- [ ] Generate keys from CSPRNG/KMS/HSM with sufficient entropy and purpose separation.
- [ ] Pin tag length, encoding, and algorithm per protocol; verifiers do not downgrade.
- [ ] Compare tags with an appropriate primitive, avoiding timing leaks and safely handling malformed inputs.
- [ ] Clearly recognize HMAC does not encrypt, stop replays automatically, or act as a digital signature.

### Request/webhook protocol

- [ ] Define versioned, unambiguous canonical bytes.
- [ ] Protect method, path, query, audience, timestamp, nonce, and body per threat model.
- [ ] Verify raw bytes when provider protocol specifies, without mutating via parse/serialize.
- [ ] Enforce timestamp windows and an atomic nonce/replay store shared across instances.
- [ ] Enforce idempotency and business-state checks for sensitive operations.
- [ ] Map `keyId` to identity/tenant/environment/algorithm from a trusted registry.
- [ ] Check authorization before executing actions; never trust a tag alone.

### Key lifecycle and operations

- [ ] Keep raw HMAC keys out of source code, logs, images, and uncontrolled dumps.
- [ ] Clearly define who creates MACs, who verifies, who rotates, and who modifies policies.
- [ ] Establish K1→K2 transition plans, K1 acceptance cutoff times, and leak response procedures.
- [ ] If using KMS/HSM, verify actual HMAC support, key policies, and required APIs.
- [ ] Any secret caching must have TTLs, scopes, revocation steps, and risk assessment.
- [ ] Audit key operations, failed verifications, replays, and anomalous activity.
- [ ] Plan for KMS unavailability with fail-closed behavior, retries, and resource limits.
- [ ] Determine whether old MACs still need verification after key destruction.

## 18. Self-check questions

**Question 1.** Why does sending `(message, SHA256(message))` fail to authenticate the sender?

**Hint:** attackers can edit the message and recompute SHA-256; no secret is used to prove digest creation authority.

**Question 2.** Two parties share an HMAC key. Does a valid tag prove **Party A** definitely created the message?

**Hint:** no; Party B can create the exact same tag. Requires identity binding and an appropriate trust architecture.

**Question 3.** Does HMAC hide `amount` inside an HTTP request?

**Hint:** no. HMAC authenticates data bytes; it does not encrypt.

**Question 4.** A request gets a valid MAC at 10:00 and is replayed at 10:00:05. Will a 5-minute timestamp window block it?

**Hint:** no. The request is still inside the window; needs a nonce/replay store or corresponding state/idempotency checks.

**Question 5.** If a merchant's HMAC key leaks, does changing the key ID in configuration while still accepting the old key solve the problem?

**Hint:** no. Verifiers must stop accepting K1 tags and remediate old copies/permissions per procedure.

**Question 6.** When should digital signatures be preferred over HMAC?

**Hint:** when verifiers should not hold a secret capable of signing, when public verification is needed, or when separating signing and verification roles is required.

**Question 7.** Why can serializing the same JSON object with a different field order cause HMAC failure?

**Hint:** HMAC operates on **byte sequences**, not abstract JSON meaning. Both sides must agree on canonicalization.

**Question 8.** How can destroying an HMAC key affect historical data?

**Hint:** there is no longer a key to re-verify old tags, unless a system retains valid verification capability under policy.

## 19. Core takeaways

**HMAC** creates a message authentication code using a secret key and a cryptographic hash function. Used properly, it provides **integrity and key-based authentication** for protected bytes; HMAC does not automatically encrypt payloads, block replays, authorize users, or offer public verification like digital signatures.

In production systems, the hardest parts typically lie outside the `Mac.doFinal()` call: **generating/provisioning strong keys, byte-exact canonicalization, identifying key holders, safe tag comparison, replay protection, rotation, and auditing**. KMS/HSM can reduce key-material exposure when MAC APIs are supported, though API call permissions must still be restricted. Secure HMAC design combines standard cryptographic primitives, sound authentication protocols, and consistent key lifecycle management.

### References

- **RFC 2104** — *HMAC: Keyed-Hashing for Message Authentication*.
- **FIPS 198-1** — *The Keyed-Hash Message Authentication Code (HMAC)*.
- **RFC 4231** — *Identifiers and Test Vectors for HMAC-SHA-224, HMAC-SHA-256, HMAC-SHA-384, and HMAC-SHA-512*.
- **RFC 5869** — *HMAC-based Extract-and-Expand Key Derivation Function (HKDF)*.
- **NIST SP 800-57 Part 1** — *Recommendation for Key Management*: key classification, lifecycle, and protection.
- **OWASP Key Management Cheat Sheet** — key management practices in applications.
