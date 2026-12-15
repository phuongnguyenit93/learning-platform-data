# Authentication Key: A Key Used for Authentication

> **Chapter:** Key Classification  
> **Lesson:** Authentication Key  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — understanding the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing.

## 1. What Is an Authentication Key?

An **authentication key** is a cryptographic key used within an **authentication** mechanism: generating or verifying proof that a message originated from a party holding the appropriate key, or that a party participating in a protocol genuinely possesses a secret or private key bound to an expected identity.

Depending on the protocol, an authentication key can be:

- **A symmetric secret key** used for HMAC or a Message Authentication Code (MAC) scheme.
- **An asymmetric private key** used to create digital signatures; the corresponding public key is used to verify them.
- **A session key** derived by an authentication and secure-channel establishment protocol, used to authenticate post-handshake messages.
- **A dedicated key inside a KMS/HSM** serving `Sign`, `Verify`, or `GenerateMac`/`VerifyMac` operations, depending on service capabilities.

This is a **classification by intended usage**; the term "authentication key" does not itself mandate a single algorithm, length, or byte format. A specific protocol may define its semantics more tightly.

For example, the `payment-gateway` service sends an HMAC-signed request to `order-service`. Both share a secret HMAC key. `order-service` verifies the MAC before accepting the message. If the MAC is valid, the verifier has evidence that the message was produced by **a party knowing the shared key** and that the MAC-protected contents were not altered. This conclusion ties to a specific identity only if **key provisioning and key-to-identity mapping** are implemented accurately.

### Lesson Objectives

After studying this lesson, you should be able to:

1. Distinguish **entity authentication**, **message authentication**, **authorization**, **confidentiality**, and **integrity**.
2. Identify authentication keys in HMAC, digital signatures, challenge–response protocols, TLS, and API request signing.
3. Differentiate authentication keys from passwords, API keys, bearer tokens, encryption keys, and key IDs.
4. Design generation, provisioning, usage, rotation, revocation, destruction, and auditing for authentication keys.
5. Write and evaluate a Java example using HMAC-SHA-256 with constant-time signature verification and protocol-level replay protection.

## 2. What Does "Authentication" Verify Here?

The term *authentication* appears in two main scopes in cryptography:

| Concept | Question Answered | Typical Mechanisms |
|---|---|---|
| **Entity authentication** | Has the communicating party proven it is the expected identity and is actively participating in the current session? | Challenge–response, certificates and authenticated TLS handshakes, proof of possession of a private key. |
| **Message authentication** | Was the message genuinely created by a party holding a valid key, and left unmodified within the protected scope? | HMAC, GMAC, digital signatures, AEAD authentication tags. |
| **Authorization** | Is the authenticated identity permitted to perform this action on this resource? | RBAC/ABAC, IAM, record ownership checks, business policy enforcement. |
| **Confidentiality** | Can unauthorized parties read the message contents? | AES-GCM, ChaCha20-Poly1305, appropriate encryption schemes. |
| **Integrity** | Was data altered without detection? | MACs, digital signatures, AEAD; a plain hash only detects modification when the hash value itself is trusted. |

**Key point:** A valid HMAC proves the MAC creator knew the shared key, yet it does not by itself prove the end user was authorized to transfer funds. A properly signed message can still be a business-invalid request, a replayed request, or a request the signer is no longer authorized to make.

Example:

```text
"Request has valid HMAC"         -> cryptographic proof of shared key and content
"Service A holds that key"       -> depends on key provisioning and ID mapping
"Service A can refund Order X"   -> requires a separate authorization policy
"Request has not been processed" -> requires nonce, timestamp/idempotency/replay guard
```

### Is an Authentication Key an Encryption Key?

Both are **cryptographic keys**, yet their **purposes differ**:

- **Encryption key:** encrypts/decrypts to protect confidentiality; with AEAD, also checks encrypted data integrity.
- **Authentication/MAC key:** creates/verifies MACs or proof of key possession; does not inherently encrypt or conceal contents.
- **Signing private key:** creates signatures; public key verifies signatures. Signing does not inherently provide confidentiality.
- **KEK (Key Encryption Key):** protects other keys, such as wrapping DEKs in envelope encryption.

Never reuse the same key bytes across AES, HMAC, and other protocol purposes. When related keys are required, use a **standard KDF with domain separation**, deriving distinct keys with distinct context labels.

## 3. Common Forms of Authentication Keys

### 3.1. Symmetric Keys Used for MAC

In a **shared secret** model, two or more parties know the same secret key `K`.

```text
Sender                                  Recipient
  K                                        K
  |                                        |
  +--> HMAC(K, message) --> tag            |
                |                          |
         message + tag ------------------> HMAC(K, message)
                                           |
                                    Compare tag
```

The recipient recomputes the MAC over **the exact protected byte sequence** and compares it against the received MAC. If they match, the message is authenticated under the shared key and chosen algorithm.

**HMAC-SHA-256** is a widespread example:

```text
tag = HMAC-SHA256(secretKey, canonicalMessage)
verify = constantTimeEquals(tag, receivedTag)
```

HMAC can protect API requests, webhook notifications, inter-service messages, MAC-protected tokens, and certain authentication protocol steps.

Advantages:

- High performance, easy to deploy across platforms, and natively supported in Java/JCA.
- Requires no public certificate infrastructure for verification.
- Fits two parties that already have a secure secret-key distribution channel.

Limitations:

- The verifying party also knows the key, so **it can also forge valid MACs**. From the HMAC alone, you cannot tell which of the two parties created the message.
- Every location holding a plaintext copy of the shared key is a potential compromise point.
- Sharing one key among many parties complicates attribution and per-party revocation.
- Requires replay protection and mapping `keyId` to identity/privileges.

In multi-partner systems, use **a dedicated key per partner/environment** instead of one shared HMAC key for all customers.

### 3.2. Asymmetric Keys Used for Digital Signatures

This model consists of:

- **Private signing key:** private key used for signing; must remain secret with tightly controlled `Sign` permissions.
- **Public verification key:** public key used for `Verify`; can be distributed broadly, provided its identity and key version are authenticated.

```mermaid
flowchart LR
    A["Service A: private signing key"] --> B["Sign(message)"]
    B --> C["message + signature + keyId"]
    C --> D["Service B: public verification key"]
    D --> E{"Verify(message, signature)?"}
    E -->|Valid| F["Check identity, expiry, permissions, replay"]
    E -->|Invalid| G["Reject"]
```

Algorithm examples: Ed25519, suitably configured ECDSA, or RSA-PSS. Select an algorithm supported by your system/KMS and target protocol, and apply verification rules matching that exact algorithm.

**Advantages:** verifiers only need the public key and do not hold the secret capable of generating signatures. This helps when many systems must verify.

**Limitations:** if a public key is not bound to the right identity, an attacker can substitute their own key and self-sign. Consequently, certificates/trust chains, key pinning, or authenticated public-key distribution are required. Digital signatures verify origin and integrity; legal attribution or *non-repudiation* also depends on key management practices, signing authorization, and operational evidence.

### 3.3. Authentication Keys for Challenge–Response

A **challenge–response** protocol requires the authenticating party to prove possession of a key against a fresh challenge rather than sending the key directly.

```mermaid
sequenceDiagram
    participant Client as Client
    participant Server as Server
    Client->>Server: Request authentication (identity/keyId)
    Server-->>Client: Random, single-use challenge
    Client->>Server: response = MAC(K, challenge + context)
    Note over Server: Look up corresponding key, verify response
    Server-->>Client: Authentication result
```

In the digital-signature variant, the client signs the challenge with its private key and the server verifies it with an authenticated public key.

Requirements for correctness:

- Challenges must be **unpredictable**, time-bounded, and never reused across sessions.
- The response must bind the right protocol, sender/recipient, and session context if required by design.
- The server must map key IDs to identities, active keys/versions, and corresponding permissions.
- A valid response from session A must never be accepted automatically in session B.

Never simply send a fixed `HMAC(K, "login")`: a captured static response can be replayed to log in later.

### 3.4. Session Authentication Keys

A security protocol may establish **session/traffic keys** from a shared secret via a KDF. These keys protect message integrity authentication within the session, typically combined with encryption in AEAD.

For example, TLS 1.3 has a handshake that authenticates participants and derives traffic keys; keys are bound to specific purposes and traffic directions. Never treat a `TLS session key` value as a static HMAC key reusable arbitrarily outside the protocol.

## 4. Differences Among Authentication Keys, Passwords, API Keys, and Tokens

In variable names or product docs, "authentication key" is sometimes used loosely for anything enabling login. Technically, separate them:

| Object | What It Actually Is | What the Verifier Typically Does | Primary Risk |
|---|---|---|---|
| **HMAC authentication key** | Secret symmetric key for creating/verifying MACs. | Computes and verifies message MAC. | Key leak allows forging MACs. |
| **Private signing key** | Asymmetric private key. | Verifies signature using public key. | Private key leak allows forging signatures. |
| **Password** | Human-chosen secret, potentially low entropy. | Verifies via appropriate password authentication mechanism. | Phishing, reuse, offline guessing. |
| **API key** | Typically a secret string acting as an application/partner credential. | Looks up/compares value or corresponding proof. | Theft allows immediate use as a credential. |
| **Bearer token** | Access privilege based on **possessing the token**. | Checks token, scope, expiry, and policy. | Anyone holding the token can use it within its granted scope. |
| **Key ID / alias** | Key identifier. | Finds the key or version to use. | ID substitution if mapping/checks are weak; the ID itself is not a secret. |
| **Public verification key** | Public key used to verify signatures. | Verifies signature and signing identity. | Public key substitution, misattributing the signer. |

For instance, two APIs both carrying an `X-API-Key` header can work completely differently:

- API A sends a secret string `X-API-Key: <credential>`; anyone knowing that value can use it (much like a bearer credential).
- API B sends `X-Key-Id`, timestamp, nonce, and `X-Signature` as an HMAC over the request; the recipient verifies **proof of key possession** without transmitting the raw HMAC key on every request.

Both need TLS, access controls, expiration, and revocation mechanisms. The request-signing approach also requires replay protection, consistent canonicalization, and proper context binding.

**JWT/JWS is another case to distinguish:** a JWS can use HMAC (`HS256`) or asymmetric signatures (`RS256`, `ES256`, `EdDSA` depending on support). The algorithm name in the header must never dictate the trusted algorithm on its own; the verifier must pin permitted algorithms and keys from trusted configuration. Never allow switching from asymmetric signing to HMAC using the same public key material, as this invites algorithm confusion vulnerabilities.

## 5. Essential Security Properties of Authentication Keys

A good authentication key is more than just a long enough byte string.

### 5.1. Secrecy and Entropy

For secret HMAC keys:

- Generate using a **CSPRNG** or KMS/HSM APIs; never use timestamps, `Math.random()`, predictable strings, or passwords directly as keys.
- Choose a length suited to policy and algorithm; a random 256-bit key with HMAC-SHA-256 is a common choice.
- Protect plaintext copies in storage, distribution, and memory during use.
- Minimize the number of places holding the key; each partner or workload should have independent keys and permissions where isolation is required.

For digital signature private keys: generate via a standardized algorithm and store in an appropriate protected boundary; public keys need not be hidden, **but their origin must be authenticated**.

### 5.2. Purpose Separation (*Key Separation*)

Never reuse one key across multiple roles just because everything is named `secretKey`.

```text
Avoid:
  sharedSecret -> API request HMAC
               -> AES customer data
               -> admin token signing
               -> backup protection

Prefer:
  KDF(rootMaterial, "orders/request-mac/v1") -> K_request_mac
  KDF(rootMaterial, "orders/data-enc/v1")    -> K_data_enc
  KDF(rootMaterial, "orders/token-mac/v1")   -> K_token_mac
```

This diagram illustrates **domain separation** only. Actual derivation must follow a standardized KDF such as HKDF when inputs are suitable. If each key can be generated independently via CSPRNG/KMS, sharing a single root is not mandatory.

### 5.3. Binding Keys to Identities and Permissions

You must know precisely:

- Which organization, partner, tenant, environment, and service does `keyId` belong to?
- Which algorithm and purpose is the key authorized for?
- Who is allowed to generate MACs, who is allowed to verify, and who can rotate/revoke?
- Can a `staging` key sign requests destined for `production`?
- Has the public key been authenticated to the exact owner?
- When a user/partner's permissions are revoked, how long do previously signed requests remain valid?

If multiple parties share a single symmetric key, a MAC cannot prove **which specific individual** signed. Individual accountability requires identity architecture, dedicated keys, auditing, or complementary controls.

### 5.4. Time Bounds and Replay Protection

A valid signature/MAC speaks only to **protected content**, not whether a request is **fresh**.

An API request should typically bind:

- A UTC `timestamp` and an allowed clock-skew/validity window.
- A random `nonce` or unique request ID backed by a stateful seen-store.
- HTTP method, path, query, body hash, and specific headers that require binding.
- Sender identity and intended audience, key ID, and protocol version.
- Usage scope constraints, such as tenant, endpoint, and purpose.

A **shared store of accepted nonces** is required across instances in distributed services. A timestamp **does not replace** nonce storage within the allowed window; a request with a valid timestamp can still be replayed repeatedly. For payment operations, add an **idempotency key** and business-layer transaction state checks.

## 6. Designing an HMAC Protocol for API Requests

Suppose `merchant-service` sends order-update commands to `order-service`. Both share a dedicated 256-bit HMAC key scoped to that merchant and production environment.

### 6.1. Overall Flow

```mermaid
sequenceDiagram
    participant C as Merchant Service
    participant S as Order API
    participant K as Key Store/KMS
    participant N as Nonce Registry
    C->>C: canonicalize(method, path, query, body, timestamp, nonce, keyId)
    C->>C: signature = HMAC-SHA256(K, canonicalRequest)
    C->>S: HTTPS request + keyId + timestamp + nonce + signature
    S->>K: Look up active key for keyId and identity
    K-->>S: Verification permission / corresponding key
    S->>S: Check timestamp, lengths, algorithm, canonicalization
    S->>S: Compute MAC and compare safely
    S->>N: Claim unique nonce within validity window
    N-->>S: Unused / Already used
    S->>S: Enforce business authorization
    S-->>C: Accept or reject
```

**Note on keys:** If `order-service` computes HMAC directly, it needs access to the raw HMAC key within the application boundary, or a KMS/HSM API supporting `GenerateMac`/`VerifyMac`. Using a service supporting `VerifyMac` lets the verifier validate without receiving raw key bytes. Exact capabilities depend on the provider.

### 6.2. Fields to Sign

An example canonical message in logical form:

```text
protocolVersion = "request-hmac-v1"
keyId           = "merchant-42-v3"
timestamp       = 1730000000
nonce           = "<random-unique-value>"
method          = "POST"
path            = "/v1/orders/1024/confirm"
query           = ""
bodyDigest      = SHA-256(exactBodyBytes)
```

A canonical format must be **unambiguous**. You can use length-prefixed fields, a versioned binary format, or a text format with mutually agreed escaping/encoding rules.

**Never sign arbitrary concatenations** like `method + path + body`, because fields can collide or change after Unicode normalization, URL decoding, query reordering, header insertion, or JSON re-serialization.

Pay particular attention to:

1. Standardizing canonicalization for method, authority/host if needed, path, query, and headers.
2. Signing the hash of **the exact body bytes processed by the server**; proxies/middleware must not silently alter request semantics.
3. Trusting only authenticated fields; never let clients self-declare `role=admin` and treat it as valid authorization.
4. Using key ID as a **controlled lookup index**, never letting it resolve to a key outside the authenticated identity.
5. Returning generic verification failure responses to avoid leaking which keys exist or MAC internals.

### 6.3. Replay Protection and Concurrency Handling

A basic replay prevention flow:

```text
verify HMAC + time window
      |
      v
claim(keyId, nonce) in shared state store
      |
      +-- not present -> atomic write with TTL -> proceed to authorization
      |
      +-- present     -> reject replay
```

The `claim` operation must be **atomic** across instances. Separate `GET` then `SET` operations allow two concurrent requests to slip through. The TTL must cover the allowed timestamp window plus reasonable clock skew; retry handling after network errors should rely on idempotency rather than simply allowing duplicate nonces.

Storing nonces only after MAC validation prevents unauthenticated callers from pre-occupying random nonces; nevertheless, rate limit invalid-MAC requests and bound memory/storage for the nonce store.

## 7. Java 17 Example: Generating and Verifying HMAC-SHA-256

The following example uses built-in Java 17 JCA APIs. It demonstrates secret key generation, **length-prefixed** canonicalization, HMAC computation, constant-time MAC comparison, timestamp validation, and nonce store invocation. This is an illustrative component; key storage, HTTP layers, authorization, and a distributed `NonceStore` must be built separately for a production system.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;

import javax.crypto.KeyGenerator;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;

public final class HmacRequestAuth {
    private static final long MAX_SKEW_SECONDS = 300;
    private static final SecureRandom RANDOM = new SecureRandom();

    public record SignedRequest(
            String keyId,
            String method,
            String pathAndQuery,
            byte[] body,
            long timestampSeconds,
            byte[] nonce,
            byte[] tag) {}

    // Production: implement atomic claim using a shared store with TTL.
    public interface NonceStore {
        boolean claimOnce(String keyId, String nonceBase64, long ttlSeconds);
    }

    private HmacRequestAuth() {}

    public static SecretKey newHmacKey() throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
        generator.init(256);
        return generator.generateKey();
    }

    public static SignedRequest sign(
            String keyId,
            String method,
            String pathAndQuery,
            byte[] body,
            SecretKey key) throws Exception {
        long now = Instant.now().getEpochSecond();
        byte[] nonce = new byte[16];
        RANDOM.nextBytes(nonce);

        byte[] canonical = encode(
                keyId, method, pathAndQuery, body, now, nonce);
        byte[] tag = hmac(key, canonical);
        return new SignedRequest(
                keyId, method, pathAndQuery,
                body.clone(), now, nonce, tag);
    }

    public static boolean verify(
            SignedRequest request,
            SecretKey expectedKey,
            String expectedKeyId,
            NonceStore nonceStore) throws Exception {
        if (!expectedKeyId.equals(request.keyId())) {
            return false;
        }
        if (request.nonce().length != 16 || request.tag().length != 32) {
            return false;
        }

        long now = Instant.now().getEpochSecond();
        if (request.timestampSeconds() < now - MAX_SKEW_SECONDS
                || request.timestampSeconds() > now + MAX_SKEW_SECONDS) {
            return false;
        }

        byte[] canonical = encode(
                request.keyId(),
                request.method(),
                request.pathAndQuery(),
                request.body(),
                request.timestampSeconds(),
                request.nonce());
        byte[] expectedTag = hmac(expectedKey, canonical);

        // Compare MAC bytes without String.equals or Arrays.equals.
        if (!MessageDigest.isEqual(expectedTag, request.tag())) {
            return false;
        }

        String nonceBase64 =
                Base64.getEncoder().encodeToString(request.nonce());
        // Atomic claim, shared across instances, TTL covers time window.
        return nonceStore.claimOnce(
                expectedKeyId, nonceBase64, 2 * MAX_SKEW_SECONDS + 60);
    }

    private static byte[] hmac(SecretKey key, byte[] input)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        return mac.doFinal(input);
    }

    private static byte[] encode(
            String keyId,
            String method,
            String pathAndQuery,
            byte[] body,
            long timestampSeconds,
            byte[] nonce) throws IOException {
        // DataOutputStream writes byte length + data: unambiguous.
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        writeField(out, "hmac-request-v1".getBytes(StandardCharsets.UTF_8));
        writeField(out, keyId.getBytes(StandardCharsets.UTF_8));
        writeField(out, method.getBytes(StandardCharsets.UTF_8));
        writeField(out, pathAndQuery.getBytes(StandardCharsets.UTF_8));
        writeField(out, body);
        out.writeLong(timestampSeconds);
        writeField(out, nonce);
        out.flush();
        return bytes.toByteArray();
    }

    private static void writeField(DataOutputStream out, byte[] value)
            throws IOException {
        out.writeInt(value.length);
        out.write(value);
    }
}
```

### How to Use and Read the Example Properly

On the client side:

```java
SecretKey key = HmacRequestAuth.newHmacKey(); // key generation demo
HmacRequestAuth.SignedRequest request = HmacRequestAuth.sign(
        "merchant-42-v3",
        "POST",
        "/v1/orders/1024/confirm",
        "{\"confirm\":true}".getBytes(java.nio.charset.StandardCharsets.UTF_8),
        key
);
// In practice, send only keyId, timestamp, nonce, tag, and request.
// NEVER send the key with the request.
```

On the server side, `expectedKey` is retrieved from a **trusted key store** via a verified `keyId` and key status; `nonceStore` supports atomic claims. The example omits a concrete `NonceStore` to avoid giving the false impression that a single-JVM in-memory map stops replays in multi-instance systems.

**Intentional limitations of the example:**

- `pathAndQuery` must be canonicalized under mutually agreed HTTP rules; the snippet does not implement full URL/proxy canonicalization.
- `request.body()` is the byte array passed into the code; the HTTP layer must guarantee those exact bytes are what gets processed. Request size limits are needed to prevent resource exhaustion.
- `keyId`, algorithm, and the `merchant → permissions` mapping must come from trusted config; the check code only compares an expected `keyId`.
- Clocks on both sides must be synchronized and allowed skew evaluated per operational requirements.
- `MessageDigest.isEqual` is the appropriate choice to reduce timing-leak risk during MAC comparison; never write your own early-return byte-comparison loop.
- A successful `verify()` **does not perform authorization** and **does not handle idempotency** for financial operations.
- The key generated by `newHmacKey()` exists only in process memory; real deployments use KMS/HSM or protected key stores with rotation and access control.

### Anti-Patterns to Recognize

```java
// Wrong: homegrown SHA-256(key || message) does not replace HMAC.
byte[] naive = java.security.MessageDigest.getInstance("SHA-256")
        .digest(("secret" + "message").getBytes(
                java.nio.charset.StandardCharsets.UTF_8));

// Wrong: comparing signature strings with String.equals risks timing leaks.
boolean incorrectComparison = "receivedMac".equals("expectedMac");

// Wrong: MACing only body without protecting method, path, time, and context.
// POST /payments/refund and POST /payments/preview could share the same body.
```

Design **the signed message structure** before picking a MAC library. A proper cryptographic library cannot rescue a signing protocol that omits critical fields.

## 8. Java 17 Example: Private Key to Sign, Public Key to Verify

Java 17 supports Ed25519 through standard JCA APIs. This example generates an in-process key pair **for illustration**, signs a message, and verifies with the public key.

```java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;

public class Ed25519AuthenticationDemo {
    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        KeyPair pair = generator.generateKeyPair();

        byte[] message = "orderId=1024;action=confirm"
                .getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);
        boolean valid = verifier.verify(signature);

        System.out.println("Signature valid: " + valid);
    }
}
```

Differences compared to HMAC:

- The signer must protect the **private key**; verifiers only need the **authentic public key**.
- The public key cannot be used to create valid signatures.
- You can distribute the public key to many verifying services without expanding the footprint holding the signing secret.
- With a real KMS/HSM, the private key can be **non-exportable**, and services simply call `Sign` per policy.
- You must verify public key version, validity period, revocation status, and integrity of the signed message.

The example lacks certificates, PKI, `keyId`, timestamp, nonce, and signing authorization. It is **not** a complete production API authentication protocol.

## 9. Authentication Keys in TLS, JWT, and API Signing

### 9.1. TLS and mTLS

When a client connects over HTTPS, the server normally uses a private key bound to its certificate to prove identity during the TLS handshake under supported cipher suites. The client checks the certificate, hostname, and trust chain.

With **mutual TLS (mTLS)**, the client also presents a certificate and proves possession of the corresponding private key; the server verifies the client's identity. Afterward, the application must still map the certificate to business permissions.

Never reuse a TLS private key directly as an HMAC key for webhooks or JWTs: their purposes and lifecycles differ. Even when mTLS succeeds, restrict which endpoints and data the certificate identity may access.

### 9.2. JWT/JWS

A self-contained signed or MAC-protected token needs:

- `iss`, `aud`, expiration `exp`, `nbf` if needed, and appropriate claims.
- Verification algorithm and key **pinned from trusted configuration**.
- Validation of every field affecting authorization decisions; never trust claims merely because JSON parsed cleanly.
- Key lookup by `kid` with allowlists, versioning, and revocation; never trust URLs or keys self-specified inside the token without control policies.

A validly signed JWT can still be replayed until expiration. For sensitive operations, consider short lifetimes, session verification, token binding, or appropriate revocation mechanisms.

### 9.3. Request Signing / Webhooks

Many platforms sign webhook payloads with HMAC. Common design flaws include:

- Verifying against re-serialized JSON rather than the exact raw bytes specified by the protocol.
- Failing to check timestamps or replays.
- Failing to bind event ID, endpoint, or sender where required by the protocol.
- Using one webhook secret across all environments/partners.
- Assuming a valid webhook is authorized to perform arbitrary business mutations.

Always verify the **exact byte sequence designated by the provider as signed**, authenticate the origin/key, and only then evaluate event validity against business state.

## 10. How Do KMS/HSM Systems Support Authentication Keys?

KMS/HSM systems can protect authentication keys through operational controls and restricted usage permissions.

| Mechanism | Role with Authentication Keys | What to Verify |
|---|---|---|
| **Generate/Import key** | Creates or imports HMAC/signing keys with controlled algorithm and randomness. | Algorithm support, import capabilities, non-exportable key types. |
| **Sign/Verify** | Signs using protected private key; verifies with public key or matching API. | Dedicated `Sign` permission; whether API signs full message or precomputed digest. |
| **GenerateMac/VerifyMac** | Computes or checks MACs using keys inside KMS where supported. | Supported APIs and algorithms; request size/quota/latency limits. |
| **Policy/IAM/grant** | Defines which identities can sign/MAC/verify or administer the key. | Separation between key usage and policy-modification/disable/delete permissions. |
| **Key rotation/version** | Activates new keys while continuing to verify older requests/tokens during controlled rollover. | Recording key ID/version; rules to stop accepting old versions. |
| **Audit/monitoring** | Logs who requested signing/verification, which key, and outcomes. | Never logging plaintext secrets or sensitive payloads. |

Not every KMS supports HMAC, Ed25519, or every listed API. Verify per specific provider and key type. An HSM provides a cryptographic boundary for keys, yet cannot know business rules like "is this refund valid?"

**Critical risk:** even when raw private keys cannot leave the HSM, a compromised service with broad `Sign` permission can ask the HSM to sign malicious messages. You must govern **permission to execute operations** and payload conditions in addition to protecting key bytes.

### Authentication Keys vs. KEKs/DEKs in Envelope Encryption

A single design can use both simultaneously:

```mermaid
flowchart TD
    App["Order Service"]
    App --> Sign["Authentication key: HMAC or private signing key"]
    Sign --> Auth["Authenticate requests / messages"]
    App --> Dek["DEK: AES-GCM"]
    Dek --> Data["Encrypt order data"]
    Kms["KMS / HSM"] --> Kek["KEK: protect DEK"]
    Kek --> Dek
```

Authentication keys protect message origin/integrity or prove key possession, whereas DEKs protect stored data and KEKs protect DEKs. They can coexist in KMS yet require separate policies, permissions, and lifecycles.

## 11. Lifecycle of an Authentication Key

### 11.1. Key Generation

Define **purpose** prior to generation:

- HMAC-SHA-256 for webhook authentication.
- Ed25519 or supported signature algorithm for event signing.
- mTLS certificate key for workload authentication.
- Protocol-derived session key, rather than a static HMAC key.

Use CSPRNG/KMS/HSM, select proper security parameters, and record metadata such as owner, `keyId`, algorithm, environment, creation date, and state. Never repurpose tokens/secret strings used elsewhere as authentication keys.

### 11.2. Provisioning and Activation

For a shared HMAC key, **both sender and recipient** need the same secret, or the recipient needs secure MAC verification via KMS/HSM. Provision over authenticated, confidential channels; never send secrets via email, tickets, chat, or Git commits.

For asymmetric keys, provision the **private key** to the signing system and the **authenticated public key** to verifiers. A public key alone is insufficient without knowing which identity it belongs to.

If the platform uses roles/workload identities, prefer short-lived credentials to invoke KMS. Granting `Sign` should not imply permissions to create, delete, or alter policies on all keys.

### 11.3. Usage

When generating a MAC/signature:

1. Identify exact protocol, algorithm, and `keyId`.
2. Canonicalize exact input bytes.
3. Bind critical fields: method, path, context, timestamp, nonce, payload.
4. Compute MAC/sign with an active key and proper permissions.
5. Never write raw keys, private keys, or secrets to logs.

When verifying:

1. Enforce size/format bounds and validate inputs.
2. Look up the key **via a trusted key ID mapping**.
3. Check algorithm/key validity and state.
4. Verify MAC/signature per specification; compare MACs in a way that mitigates timing leaks.
5. Verify timestamp, nonce, audience, permissions, and business state.
6. Execute the action only after every check passes.

### 11.4. Rotation and Expiration

With symmetric keys, both sides must coordinate cutover timing. A straightforward plan:

```text
T0: K1 active for signing and verification
T1: Issue K2; server accepts both K1 and K2
T2: Client switches to signing with K2
T3: After transition period, server stops accepting K1
T4: Revoke/destroy K1 per procedure, checking replicas and backups
```

Include `keyId`/version in signed requests so the verifier selects the right key. The dual-acceptance overlap window must be **time-bounded**, tied to max request/token lifetime and security policy; never accept legacy versions indefinitely.

With asymmetric keys, the signer switches to the new private key, while verifiers need the new public key and may temporarily accept the old public key during the valid window. Handle JWKS/certificate caches and already-issued tokens/requests.

### 11.5. Revocation, Disabling, and Destruction

| Action | Purpose | Limitations to Remember |
|---|---|---|
| **Revoke access** | Blocks an identity from calling `Sign`/`GenerateMac` or retrieving new secrets. | Does not recall copied secrets or already-issued tokens. |
| **Disable key** | KMS/HSM rejects key operations per status. | Verifiers holding cached public keys/secrets may still accept older signatures if policies aren't updated. |
| **Stop verifying key ID** | Verifier rejects new/old signatures/MACs from that key per policy. | Can invalidate previously issued legitimate messages; evaluate business impact. |
| **Destroy key** | Erases secret material per procedure. | Removes ability to generate new MACs/signatures; impact on verifying legacy data depends on key type and retained public/verification keys. |

**Key distinction:** destroying a private signing key does not necessarily remove the ability to **verify old signatures**, because the public key can still be archived for audit purposes. Conversely, destroying an HMAC key can remove the ability to verify legacy MACs if no valid key copy remains. Evidence preservation must be designed deliberately, balancing retention windows and key protection obligations.

## 12. Authorization, Auditing, and Operational Risks

### 12.1. Role-Based Permissions

| Role | Recommended Permissions | Permissions to Avoid |
|---|---|---|
| Webhook producer | Generate MACs using its own webhook key only. | Modifying key policy, signing on behalf of other tenants. |
| Webhook consumer | Verify MAC for exact origin key or call VerifyMac API. | Accessing keys of unrelated partners. |
| Event signer | `Sign` with a designated private key. | Exporting private key, modifying policy, deleting key. |
| Event verifier | Read trusted public keys / Verify. | `Sign` permission unless required. |
| Key administrator | Create/rotate/revoke per procedure. | Executing business actions authenticated by the key. |
| Security auditor | View metadata, events, and policies. | Reading raw secrets or altering audit logs. |

Beyond IAM on KMS/HSM, API authorization remains mandatory: a valid signature never replaces checks on tenant access, object ownership, and transaction state.

### 12.2. What Should Be Logged?

Log:

- `keyId`, operation type (`Sign`, `Verify`, `GenerateMac`, `VerifyMac`).
- Workload/caller identity, environment, and timestamp.
- Allow/deny outcome and appropriate reason code.
- Correlation ID, rotation/revocation events, and policy changes.
- Anomalous volume spikes, consecutive failures, or legacy keys used past the transition deadline.

Never log raw HMAC keys, private keys, shared secrets, bearer tokens, sensitive payloads, or signatures paired with unredacted sensitive data unless strictly justified. Protect audit logs against modification/deletion and retain them per operational requirements.

### 12.3. Four Incident Scenarios

**Scenario A — Merchant HMAC key leaked.** Attackers can generate valid MACs. Disable the key, provision a new key, stop accepting the old version, and trace anomalously signed requests within the exposure window.

**Scenario B — Service holding HSM `Sign` permission is compromised.** The private key itself may remain unextracted, yet attackers can request valid signatures. Revoke identity/permissions, audit signing logs and generated messages; depending on severity, rotate keys and notify verifiers.

**Scenario C — Public key substituted.** Verifiers may accept forged signatures if fetching public keys from an untrusted source. Protect public-key distribution channels, bind identities, and enforce trust chains/pinning where appropriate.

**Scenario D — Valid MAC request replayed.** Because the MAC remains unchanged, it still passes cryptographic verification. Require timestamps, a shared nonce store, validity bounds, idempotency, and business state validation.

## 13. Design Example: Authenticating Communication Between Order Service and Payment Service

A Java system contains `order-service` and `payment-service`, requiring proof that payment confirmation requests genuinely come from the payment service and are unmodified.

**Assumptions:** both services have distinct workload identities; KMS/HSM supports protecting appropriate authentication keys; APIs communicate over TLS.

### Option A — Dedicated HMAC per Service Pair

- Generate a dedicated HMAC key for `payment-prod -> orders-prod`, never shared with staging or other services.
- Payment service uses the key to sign canonicalized messages.
- Order service validates `keyId`, timestamp, nonce, and MAC, then checks permissions and order state.
- Rotation planning must coordinate both services and in-flight requests.
- Compromise on either side affects both because both share the same secret.

### Option B — Asymmetric Signatures

- Payment service keeps the private signing key in KMS/HSM with `Sign` permission only.
- Order service holds the authentic public verification key and trusted `keyId`/version.
- Order service never needs the private signing key.
- Requires trusted public-key distribution and rotation/caching handling.
- Signature verification still requires replay protection and authorization.

| Criterion | HMAC | Asymmetric Signatures |
|---|---|---|
| Secret shared with verifier? | Yes, unless verifier calls a VerifyMac service without obtaining raw keys. | No; public key is used for verification. |
| Who can produce valid proof? | Any party holding the shared secret. | Parties authorized to use the private key. |
| Performance | Usually very fast. | Usually higher computational cost; depends on algorithm/infrastructure. |
| Distribution to many verifiers | Harder because more locations hold the secret. | Easier because the public key is non-secret. |
| Key management | Synchronize keys across parties. | Protect private key; manage public-key trust and versions. |
| Best suited when | Few parties share the secret, clear trust relationship. | Many parties must verify without being granted signing capability. |

Both options require TLS protection, proper message canonicalization, least privilege, monitoring, and revocation procedures. Neither option solves refund authorization or duplicate-processing protection on its own.

## 14. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using passwords or `Math.random()` to generate HMAC keys. | Predictable keys allowing MAC forgery. | Generate via CSPRNG/KMS/HSM with proper length and entropy. |
| Sharing one HMAC key across all tenants. | One tenant compromise affects many tenants. | Separate keys along permission/risk boundaries. |
| Treating `SHA256(message)` as message authentication. | Anyone modifying content can recompute the hash. | Use HMAC/signatures over properly formatted messages. |
| Reusing an AES data key for API HMACs. | Expands key compromise blast radius, violates purpose separation. | Use dedicated keys or a KDF with domain separation. |
| Signing only the body while omitting method/path/tenant. | Request can be redirected to another action/context. | Sign all fields determining request semantics. |
| Relying on timestamps alone without storing nonces. | Requests can be replayed within the validity window. | Shared nonce store and idempotency. |
| Using ordinary string comparison for MACs. | Risks timing differences depending on environment. | Compare MACs using constant-time primitives. |
| Trusting unauthenticated public keys. | Attacker swaps keys and signs forged messages. | Bind keys to verified identity/certificate/trusted registry. |
| Trusting token self-declared `alg` headers. | Algorithm confusion or key-type misuse flaws. | Pin allowed algorithms and key types. |
| Granting applications `Sign` on all keys. | Compromised workload can sign on behalf of multiple services. | Least-privilege IAM and specific key policies. |
| Deleting old keys before all verifiers switch to new ones. | Legitimate requests/tokens unexpectedly rejected. | Roll over with transition windows, key IDs, and testing. |
| Assuming HSM stops all signature abuse. | Malicious requests still get signed using valid permissions. | Enforce business authorization, monitoring, and approvals for sensitive actions. |
| Checking signature only and skipping authorization. | Authenticated party accesses wrong tenant/privileges. | Perform separate resource authorization and business state checks. |

## 15. Production Readiness Checklist for Authentication Keys

**Cryptography and Protocol**

- [ ] Determined whether entity authentication, message authentication, or both are needed; chosen matching algorithm and key model.
- [ ] Selected HMAC or digital signatures based on verifier count and privilege separation needs.
- [ ] Authentication keys are independent from DEKs/KEKs and keys for other purposes.
- [ ] Secret keys generated via secure RNG with valid algorithm and length.
- [ ] Canonicalized bytes for signing/HMAC are versioned, unambiguous, and bind full context.
- [ ] MAC/signature verification uses standard libraries and pinned trusted keys/algorithms.
- [ ] Timestamp, nonce, validity window, and replay protection enforced where required.
- [ ] Idempotency and business authorization implemented for state-mutating operations.

**Key Operations**

- [ ] Managed `keyId`, owner, tenant, purpose, state, and version.
- [ ] HMAC secrets/private keys protected in KMS/HSM or appropriate stores; raw keys never logged.
- [ ] `Sign`/`GenerateMac`/`Verify` permissions follow least privilege and environment separation.
- [ ] Plan in place for distributing and authenticating public keys to all verifiers.
- [ ] Rotation includes bounded transition window and cutoff for legacy keys.
- [ ] Incident response plan covers leaked keys or compromised workload credentials.
- [ ] Auditing captures policy changes, permission grants, signing/MAC anomalies, and verification results.
- [ ] Tested clock skew, replay, expired keys, revoked keys, tampered messages, and fail-closed behavior.

## 16. Self-Check Questions

**Question 1.** Does a valid HMAC definitively prove a request was sent by the right end user?

No. An HMAC proves the tag creator knew the corresponding secret key. End-user identity and access permissions must be bound via keys, sessions, and business checks at the appropriate layer.

**Question 2.** Why shouldn't raw HMAC keys be provisioned to every verifying service?

Every location holding the shared secret can also forge MACs if compromised. Using digital-signature public verification keys or an appropriate `VerifyMac` API reduces the number of places capable of generating authentication proof.

**Question 3.** A signed request has a valid timestamp, yet is sent 10 times within two seconds. Is checking the timestamp enough?

No. You need nonces/idempotency or protocol- and business-state-aware replay protection.

**Question 4.** In an invoice-signing system, an HSM holds the private key, yet a service's IAM role with `Sign` permission is leaked. Is the key still safe?

The private key bytes may not have been extracted, yet signing capability has been abused. Revoke permissions, audit signing logs/outputs, and consider rotation alongside other response steps.

**Question 5.** When a private signing key is destroyed, can old signatures still be verified?

Potentially yes, if trusted public keys and needed evidence remain archived and business policy permits. With HMAC, deleting all copies of the verification key may render old MACs unverifiable.

## 17. Core Takeaways

An **authentication key** is a key classified by its function of **authenticating entities or message origin/integrity**. HMAC keys are shared secrets; digital signature private keys must be kept confidential, while public keys require origin authentication. It is not a generic synonym for all API tokens, passwords, or encryption keys.

Secure design combines **cryptographic proof**, **key-to-identity mapping**, **authorization checks**, **replay protection**, **lifecycle management**, and **auditing**. KMS/HSM helps protect and govern key operations; business authorization and request governance remain the system's responsibility. Even a strong algorithm can lead to severe spoofing if over-privileged, leaked, or used in an under-specified protocol context.

### Foundational References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management*: key purpose classification, cryptoperiods, lifecycles, and key protection policies.
- **RFC 2104**, *HMAC: Keyed-Hashing for Message Authentication*: HMAC design and usage scope.
- **FIPS 198-1**, *The Keyed-Hash Message Authentication Code (HMAC)*: HMAC specification.
- **RFC 8032**, *Edwards-Curve Digital Signature Algorithm (EdDSA)*: Ed25519 and EdDSA variants.
- **RFC 7515**, *JSON Web Signature (JWS)*: JSON message signing/MAC models.
- **RFC 8446**, *The Transport Layer Security (TLS) Protocol Version 1.3*: handshake authentication, key establishment, and traffic keys.
- **OWASP Cryptographic Storage Cheat Sheet** and **Key Management Cheat Sheet**: algorithm selection, management, and key material protection in applications.
