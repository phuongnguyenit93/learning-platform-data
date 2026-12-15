# HMAC and encryption

In HTTP API systems, **HMAC** and **encryption** often appear together yet serve different goals. HMAC helps the receiver verify that the signed bytes have not been modified and that the creator of the signature had access to the shared secret. Encryption keeps those without the decryption key from **reading the content**. Conflating these two concepts can yield a design with valid signatures yet leaked information, or encrypted data that still accepts forged requests and replays.

This lesson belongs to the **HMAC** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. Its scope is designing HTTP request authentication using **HMAC with a shared secret and a canonical request** (method, URI, headers, and/or body per signing contract); understanding its relationship to data encryption, TLS, signature verification, timestamps/nonces for replay protection, key rotation, proxies/gateways, and authorization.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish **authentication/integrity** provided by HMAC from **confidentiality** provided by encryption.
2. Explain why encryption alone is insufficient to authenticate a request and HMAC alone does not keep a payload confidential.
3. Distinguish symmetric encryption, AEAD (such as AES-GCM), TLS, and application-layer HMAC.
4. Design an HTTP request that both encrypts data and authenticates with HMAC; explicitly specify what is signed, encrypted, and used as AAD.
5. Handle three easily confused values properly: **HMAC key**, **encryption key**, and **nonce/IV**, while preventing replay with timestamps/request nonces.
6. Identify risks at API gateways, proxies, key management systems, key rotation, and post-authentication authorization.
7. Write tests to detect data tampering, request replay, metadata alteration, wrong keys, and decryption errors.

## 2. What does HMAC do, and what does encryption do?

### 2.1. HMAC: integrity checking and proof of shared-secret possession

HMAC is a **message authentication code** using a secret key. Both the signer and the verifier must know the HMAC key, denoted `K_mac`.

~~~text
tag = HMAC-SHA256(K_mac, canonicalRequestBytes)
~~~

The server reconstructs `canonicalRequestBytes` per the contract, computes the HMAC, and compares it against the `tag` sent by the client.

When the key is protected and the signing contract is sound, HMAC helps:

- **Detect modification** of the bytes included in the canonical request.
- Verify that the signature creator **was able to use `K_mac`**.
- Tie the signed message to a server-managed `keyId`/principal when the system validates the key record properly.

HMAC **does not conceal content**. If the HTTP body is plaintext JSON, an observer on an unencrypted connection can still read the body even when `X-Signature` is valid.

HMAC also **does not prevent replay on its own**: someone who obtains a signed request can replay it verbatim if the system does not check timestamps/nonces. Nor does it **automatically authorize** a principal to invoke any method or access any resource.

### 2.2. Encryption: protecting content from parties without the decryption key

With symmetric encryption, sender and receiver share an encryption key `K_enc`:

~~~text
ciphertext = Encrypt(K_enc, plaintext, nonceOrIV, ...)
plaintext  = Decrypt(K_enc, ciphertext, nonceOrIV, ...)
~~~

The primary goal is **confidentiality**: parties lacking the key cannot read the plaintext from the ciphertext (assuming a secure algorithm and implementation).

However, not **every encryption mode** authenticates ciphertext. For instance, AES-CBC used alone without an appropriate MAC provides no reliable integrity check and can suffer from ciphertext-manipulation attacks. When both confidentiality and integrity are needed, prefer **authenticated encryption with associated data (AEAD)** such as **AES-GCM** or **ChaCha20-Poly1305**.

### 2.3. Comparison table of protection layers

| Mechanism | Content confidentiality | Data integrity/authenticity | Scope of protection | What it does not solve by itself |
| --- | --- | --- | --- | --- |
| HMAC-SHA256 | No | Yes, for signed bytes and shared key | Canonical request per application contract | Replay, authorization, data encryption |
| Unauthenticated encryption | Yes, if used properly | Not guaranteed | Encrypted plaintext | Ciphertext tampering, origin authentication, replay |
| AEAD such as AES-GCM | Yes | Yes, for ciphertext/associated data under one key | Specified payload and AAD | Who the caller is, access rights, application replay |
| Modern HTTPS/TLS | Yes over the protected connection | Yes at the connection layer | Data transmitted between two TLS endpoints | Content after TLS termination, business permissions |
| HMAC + TLS | Yes via TLS | Application-layer HMAC plus connection protection via TLS | Canonical request + transport channel | Replay without freshness; authorization |
| HMAC + AEAD payload encryption + TLS | Yes in transit and against parties lacking the payload key | HMAC for request; AEAD for payload and AAD; TLS for connection | Multiple independent boundaries | Key management, replay, authorization, gateway behavior |

**Do not equate "encrypted payload" with "authenticated request."** A server may successfully decrypt valid ciphertext and still not know whether the caller is permitted to invoke that endpoint. Conversely, a server may validate HMAC over raw JSON without hiding that JSON from an eavesdropper over unencrypted HTTP.

## 3. Illustrated with three requests

### 3.1. HMAC only, payload still plaintext

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a:mac-v2
X-Timestamp: 1790000000
X-Nonce: 4a0b876ee2ba539dbec96ab30f6380a7
X-Signature: <hmac-base64url>

{"account":"acc-01","amount":125000}
~~~

If the canonical request signs method, URI, timestamp, nonce, content type, and **SHA-256 of the raw body bytes**, modifying the body invalidates the signature. Nevertheless, `account` and `amount` are plaintext. **HMAC does not turn them into ciphertext.**

### 3.2. Encryption only, no request authentication yet

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json

{
  "enc": "A256GCM",
  "encKeyId": "partner-a:enc-v2",
  "iv": "<base64url-iv>",
  "ciphertext": "<base64url-ciphertext-and-tag>"
}
~~~

If AES-GCM is genuinely used properly and ciphertext and AAD verify the tag, parties without the key cannot feasibly read or forge valid payloads. Yet being able to submit an encrypted envelope to an API **does not mean** being authorized to call `POST /v1/payments`. The server still needs to verify the client/principal, action, tenant, and resource. Moreover, a valid envelope can still be **replayed** without freshness/replay controls in the protocol.

### 3.3. AEAD payload plus request HMAC

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a:mac-v2
X-Timestamp: 1790000000
X-Nonce: 4a0b876ee2ba539dbec96ab30f6380a7
X-Signature: <hmac-over-canonical-request>

{
  "enc": "A256GCM",
  "encKeyId": "partner-a:enc-v2",
  "iv": "<base64url-iv>",
  "ciphertext": "<base64url-ciphertext-and-tag>"
}
~~~

In this illustrative design:

- **AES-GCM** protects payment contents inside the ciphertext and authenticates ciphertext/AAD.
- **HMAC** protects the outer HTTP request fields per the signing contract, e.g., method, target URI, timestamp, request nonce, and hash of the **body bytes containing the encrypted envelope**.
- **TLS** protects the request in transit between TLS endpoints.
- **Authorization** decides which resources/tenants the principal is permitted to pay against.
- **Request nonce + timestamp** constrain replay of the signed request; **idempotency** addresses duplicate payment execution risk.

Not every API needs both HMAC and AEAD. If a system only needs transport confidentiality and caller authentication, **TLS + HMAC + permission checks** can suffice. Adding a payload encryption layer is warranted only when there is a specific requirement such as hiding plaintext from an untrusted gateway or protecting data at rest/in intermediate hops.

## 4. TLS is encryption too, but has its own boundary

HTTPS uses TLS to protect data **within a single connection**. With TLS 1.3, application content is protected via authenticated encryption; browsers or HTTP clients typically verify the server's certificate against a trust policy.

~~~mermaid
flowchart LR
    C[Client] -->|HTTPS / TLS #1| G[API Gateway]
    G -->|HTTPS / TLS #2| B[Backend API]
    B --> DB[(Database)]
~~~

If the gateway **terminates TLS**, the gateway can read the HTTP body in plaintext; TLS on the client–gateway leg no longer protects data inside the gateway. The gateway may open a second TLS connection to the backend, but these are **two connections with two trust boundaries**.

Application-layer HMAC can help the backend verify consistency of the signed request after traversing the gateway, **provided canonicalization and proxy rewrite contracts are aligned**. AEAD payload encryption with a key the gateway lacks can keep plaintext hidden from the gateway even when the gateway terminates TLS. Conversely, if the gateway also holds the decryption key, payload encryption creates no confidentiality boundary against the gateway.

### 4.1. When should you use both HMAC and TLS?

Using both is often sensible when:

- **Server-to-server** communication requires verifying a shared-secret credential at the application layer.
- An API traverses multiple gateways/proxies, yet you still want to bind specific request fields to a backend-managed credential.
- The system wants to bind body, method, URI, headers, and timestamp into a signed request independent of the TLS session established.

Even so, **HMAC does not replace TLS**: it does not keep content confidential, does not authenticate transport certificates/endpoints, and does not prevent onlookers from reading sensitive headers or bodies. HTTPS remains a baseline requirement for HTTP APIs.

### 4.2. TLS and application-layer replay

A secure TLS connection does not guarantee nobody can **resend a valid HTTP operation** using their own credential or a request leaked at a compromised trusted component. Applications still need timestamps, nonces, and idempotency when operations risk duplicate execution.

In particular, systems enabling TLS 1.3 **early data (0-RTT)** must evaluate replay risk at that layer; never allow state-changing operations over early data without explicit replay-safety controls.

## 5. Encryption needs integrity: why prefer AEAD?

### 5.1. Avoid mistaking "AES" for a complete protocol

"AES" is a block cipher, not a complete HTTP payload format. How AES behaves depends on mode, IV/nonce, padding, and integrity verification.

Examples to avoid in a new design:

- **AES/ECB**: identical plaintext blocks produce repeating ciphertext patterns; unsuitable for encrypting payloads.
- **AES/CBC with padding alone**: provides confidentiality under certain conditions but no authenticity; mishandling decryption errors can lead to padding oracle attacks.
- **AES/CTR without a MAC**: ciphertext can be deliberately flipped; there is no authentication tag.
- **Tacking on HMAC after encryption without rigorously specifying IV, metadata, keys, and verification order**: prone to protocol design vulnerabilities.

The typical choice for new systems is **AEAD**: AES-GCM or ChaCha20-Poly1305, using standard libraries and well-defined nonce/key rules.

### 5.2. AEAD protects ciphertext and associated data

With AES-GCM:

~~~text
(ciphertext, tag) = AES-GCM-Encrypt(K_enc, IV, plaintext, AAD)
plaintext         = AES-GCM-Decrypt(K_enc, IV, ciphertext, tag, AAD)
~~~

AEAD provides confidentiality for the plaintext and integrity authentication for both the ciphertext and **AAD (additional authenticated data)**. AAD is not encrypted, yet it is cryptographically bound by the tag.

Example AAD:

~~~text
AEAD-PAYLOAD-V1
audience:payments-api
method:POST
path:/v1/payments
enc-key-id:partner-a:enc-v2
~~~

AAD can bind ciphertext to an endpoint, service audience, format version, and key identifier, reducing the risk of valid ciphertext being transplanted into another context. Both sides must specify exact AAD bytes; if either side alters whitespace or encoding, authenticated decryption fails.

**Note:** A valid tag proves the ciphertext was created using the corresponding AEAD key with that AAD; it **does not authenticate user permissions**, **does not prevent replay**, and does not identify a specific caller if multiple parties share `K_enc`.

### 5.3. AES-GCM nonce/IV is not an anti-replay nonce

There are two types of nonces with very different objectives:

| Value | Where used | Invariant |
| --- | --- | --- |
| `iv` / AES-GCM nonce | Encryption/decryption step with `K_enc` | **Must never repeat under the same encryption key** |
| `X-Nonce` of HTTP HMAC request | Application replay-protection store | New requests must use fresh nonces; server must record and reject reused nonces |
| `X-Timestamp` | Freshness check of signed request | Must fall within the allowed window per clock and contract |

For AES-GCM, a 96-bit IV is the standard choice. It may be generated randomly with `SecureRandom` when volume and usage limits fit; high-volume systems need stronger collision avoidance (such as a per-key unique counter) and key lifecycle limits. **Reusing an IV under the same AES-GCM key can catastrophically break both confidentiality and authenticity**, rather than merely producing two identical requests.

By contrast, an HMAC request nonce can be generated with sufficient randomness, e.g., 128 bits, and atomically recorded by the server. Never conflate the two nonces just because both are called "nonce"; they belong to different protocols, keys, and lifecycle rules.

## 6. In what order should HMAC and encryption be combined?

Sometimes an architecture does not use AEAD and instead pairs an encryption primitive with a separate MAC. Composition order matters greatly:

| Pattern | Mechanism | Assessment |
| --- | --- | --- |
| Encrypt-then-MAC (EtM) | Encrypt, then compute MAC over IV, ciphertext, and protected metadata | Sound composition method when designed rigorously, using **separate keys** and verifying MAC before decrypting |
| MAC-then-Encrypt | Compute MAC on plaintext, then encrypt both plaintext and MAC | Can face vulnerabilities in certain protocols/modes; do not design your own |
| Encrypt-and-MAC | Encrypt plaintext and compute separate MAC over plaintext | Can leak information or create verification discrepancies depending on construction; not safe by default |
| AEAD | Single API performing authenticated encryption of ciphertext and AAD | **Preferred for new designs** to avoid mistakes when combining primitives manually |

If EtM must be used per an audited standard, ensure:

- `K_enc` and `K_mac` are **distinct**, ideally generated independently or derived from key material via a KDF such as HKDF with clear domain separation.
- The MAC covers **IV, ciphertext, key/version ID, algorithm, audience, and processing-relevant metadata** with unambiguous encoding.
- The verifier compares the tag prior to decryption; never allow distinct decryption failures to expose an external oracle.
- Never invent a "secure encryption format" simply by concatenating bytes without lengths or versions.

In HTTP request authentication practice, HMAC and AEAD typically serve distinct layers: **AEAD protects the payload**, while **HMAC authenticates the outer HTTP request** with an agreed key ID and canonical request. This layering still requires proper key management and processing order; **adding HMAC is not mandatory** merely to "strengthen" AES-GCM when AEAD already meets payload needs.

## 7. Designing an HTTP request with both HMAC signing and payload encryption

Suppose a payment partner system sends requests to `payments-api`. The gateway needs to route requests by path without reading account details in the body. The backend owns both the HMAC verification key and the payload decryption key.

### 7.1. Data classification

| Field | Who needs to read it? | Illustrative solution |
| --- | --- | --- |
| HTTP method and path | Gateway, backend | Plaintext; bound into canonical HMAC |
| Host/audience | Gateway, backend | Routing portions plaintext; bind stable service audience into HMAC/AAD |
| `X-Key-Id` | Verifier | Plaintext; HMAC key identifier, included in canonical HMAC |
| `X-Timestamp` / `X-Nonce` | Verifier | Plaintext; HMAC-signed and checked for freshness/replay |
| `encKeyId` | Decrypting backend | Inside envelope; HMAC-protected via body hash; validate key selection policy |
| `iv` and `ciphertext` | Backend; gateway may forward | Inside envelope; `iv` is not secret but must match required format |
| `accountNo`, `amount` in plaintext | Business backend | Encrypted via AEAD; decrypted after appropriate authentication |
| Principal/tenant/scope | Verifier and authorization | Retrieved from server-side key record/policy; never trust client-declared headers |

### 7.2. Illustrative encrypted envelope

The backend receives a JSON envelope:

~~~json
{
  "version": "payload-v1",
  "enc": "A256GCM",
  "encKeyId": "partner-a:enc-v2",
  "iv": "<base64url-12-byte-iv>",
  "ciphertext": "<base64url-encrypted-bytes-and-gcm-tag>"
}
~~~

Here `ciphertext` holds the combined ciphertext and tag per standard Java/AEAD API conventions. All parties must agree on tag packing, IV, Base64URL encoding, and payload bytes. Values inside `<...>` are placeholders, not valid ciphertext.

The client can proceed sequentially:

1. Construct the business JSON plaintext and UTF-8 encode it.
2. Fetch the encryption key from secure config; generate an IV **unique** under that key.
3. Encrypt the plaintext with AES-GCM and the defined AAD into ciphertext + tag.
4. Serialize the envelope once into the raw UTF-8 bytes of the HTTP body.
5. Compute `SHA-256(rawBodyBytes)` and assemble the canonical HMAC request containing method, URI, protected headers, `keyId`, timestamp, request nonce, audience, and body hash.
6. Compute `HMAC-SHA256(K_mac, canonicalRequestBytes)`, encode the signature per protocol, and set `X-Signature`.
7. Send the request over **HTTPS**.

Steps 4 and 5 are especially critical: if the client signs a first serialization of the body while the HTTP library sends a second serialization with different bytes, the signature will fail even though the JSON data is equivalent.

### 7.3. Illustrative canonical request

Suppose the contract selects UTF-8 and LF, normalized query per deterministic rules, and lowercase hex body hash of raw bytes:

~~~text
HMAC-REQUEST-V1
POST
/v1/payments
audience:payments-api
content-type:application/json
x-key-id:partner-a:mac-v2
x-timestamp:1790000000
x-nonce:4a0b876ee2ba539dbec96ab30f6380a7
body-sha256:<64-hex-digest-of-envelope-body>
~~~

Both sides must agree on **line order, delimiters, encoding, percent-encoded paths, duplicate headers, empty value handling, and trailing newline**. `<64-hex-digest-of-envelope-body>` must be replaced with the real digest. Body fields such as `iv` and `encKeyId` are indirectly protected by HMAC via the **body hash**.

If the API needs to bind ciphertext to a resource, such as `/v1/payments/tx-123`, include the path/audience in the canonical HMAC and/or AAD per an audited design. Never let the verifier validate one path representation while the backend acts on another due to proxy decoding or rewriting.

### 7.4. Backend processing order

An approach with clear trust boundaries:

~~~mermaid
flowchart TD
    A[Receive HTTP request] --> B[Enforce size limits, validate format]
    B --> C[Look up HMAC keyId and status]
    C --> D[Timestamp within window?]
    D -->|No| X[Reject]
    D -->|Yes| E[Build canonical request from raw body]
    E --> F[HMAC valid?]
    F -->|No| X
    F -->|Yes| G[Atomically register request nonce]
    G -->|Duplicate| X
    G -->|Fresh| H[Check preliminary principal permissions]
    H -->|No| X
    H -->|Yes| I[Decrypt AEAD with matching enc key and AAD]
    I -->|Bad tag| X
    I -->|Valid| J[Check permissions on resource inside plaintext]
    J -->|No| X
    J -->|Yes| K[Check idempotency and business rules]
    K --> L[Execute handler]
~~~

Some systems must decrypt first to learn the detailed action/resource; in that case, enforce authorization and resource limits after decryption and before any business side effect. The invariant remains: **never trust a principal before authentication and never execute business logic before authorization**.

The key ID for HMAC and the key ID for encryption **are not inherently the same identifier**. The server must verify that the encryption key is permitted for use by the authenticated principal and audience. Never allow a client to pick another tenant's `encKeyId` and trick the server into decrypting or acting on foreign data.

## 8. Java 17: AES-GCM encryption and HMAC verification

The illustrative code uses standard Java APIs (JCA/JCE). It focuses on **two separate primitives**: AES-GCM for payloads and HMAC-SHA256 for canonical requests. The example omits the HTTP parser, key provisioning system, timestamp/nonce store, and authorization.

### 8.1. AES-GCM and HMAC functions

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.Mac;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class HmacAndEncryption {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int GCM_IV_BYTES = 12;       // 96-bit IV
    private static final int GCM_TAG_BITS = 128;      // 128-bit tag
    private static final int HMAC_SHA256_BYTES = 32;  // 256-bit MAC

    private HmacAndEncryption() {}

    public record EncryptedPayload(byte[] iv, byte[] ciphertextAndTag) {}

    public static EncryptedPayload encrypt(
            SecretKey encryptionKey, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {

        // Ensure a unique IV for every encryption under the same key.
        // High-traffic systems need a dedicated nonce-management policy.
        byte[] iv = new byte[GCM_IV_BYTES];
        RNG.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, encryptionKey,
                new GCMParameterSpec(GCM_TAG_BITS, iv));
        cipher.updateAAD(aad);

        return new EncryptedPayload(iv, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(
            SecretKey encryptionKey, EncryptedPayload payload, byte[] aad)
            throws GeneralSecurityException {

        if (payload.iv().length != GCM_IV_BYTES) {
            throw new GeneralSecurityException("Invalid payload");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, encryptionKey,
                new GCMParameterSpec(GCM_TAG_BITS, payload.iv()));
        cipher.updateAAD(aad);

        // Cipher.doFinal() verifies the tag; tag mismatch causes failure.
        return cipher.doFinal(payload.ciphertextAndTag());
    }

    public static String signCanonicalRequest(
            SecretKey hmacKey, byte[] canonicalRequest)
            throws GeneralSecurityException {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] signature = mac.doFinal(canonicalRequest);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(signature);
    }

    public static boolean verifyCanonicalRequest(
            SecretKey hmacKey,
            byte[] canonicalRequest,
            String signatureBase64Url)
            throws GeneralSecurityException {

        if (signatureBase64Url == null) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signatureBase64Url);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        // Accept only 32 bytes in unpadded Base64URL.
        if (supplied.length != HMAC_SHA256_BYTES
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(signatureBase64Url)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] expected = mac.doFinal(canonicalRequest);

        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

**Proper usage:** `encryptionKey` and `hmacKey` must be **two distinct keys provisioned in a controlled manner**, matching their algorithms; `aad` and `canonicalRequest` must be constructed from **bytes per an explicitly defined contract**. For example, call `encrypt`, then send IV/ciphertext + tag; the verifier must validate HMAC over the **actually received body**, validate the AES-GCM tag during decryption, and never release plaintext if the tag fails.

In the code above, `MessageDigest.isEqual` is invoked only after decoding and validating signature length. Format/Base64URL checks are syntax validation, not secret comparisons. Invalid requests must receive a generic authentication failure at the HTTP layer.

### 8.2. Generating distinct keys for the two purposes

In test environments, you can use secure key-generation APIs:

~~~java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

// Test key provisioning example; production requires secret manager/KMS and rotation.
KeyGenerator aesKeyGen = KeyGenerator.getInstance("AES");
aesKeyGen.init(256);
SecretKey encryptionKey = aesKeyGen.generateKey();

KeyGenerator hmacKeyGen = KeyGenerator.getInstance("HmacSHA256");
hmacKeyGen.init(256);
SecretKey hmacKey = hmacKeyGen.generateKey();
~~~

Never use a guessable password string as both `K_enc` and `K_mac`. If a system must derive multiple keys from one root key, use a **standard KDF** like HKDF with explicit context separation (purpose/audience/version). Never take `SHA256(secret)`, arbitrarily slice it into multiple keys, and call that complete key management.

### 8.3. Computing the raw body hash for HMAC

~~~java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] rawEnvelopeBody = /* exact UTF-8 bytes to be sent over HTTP */ null;

byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(rawEnvelopeBody);
String bodyHashHex = HexFormat.of().formatHex(digest);
~~~

The `rawEnvelopeBody` declaration is an illustrative placeholder; in real code, assign actual body bytes before computing the digest. The server must hash **the exact bytes received by the verifier at the chosen boundary**. Never hash a parsed and re-serialized JSON string if the protocol signs raw bytes.

HMAC can also sign the raw body directly instead of a hash, provided boundaries, lengths, and field ordering are defined. Hashing the body inside the canonical request keeps the protocol concise, yet **`SHA-256(body)` by itself is not a MAC**: security comes from HMAC over the canonical request containing the body hash.

## 9. Three key types and rotation planning

An API combining HMAC and payload encryption commonly involves:

| Key / identifier | Function | Who may know it? | During rotation |
| --- | --- | --- | --- |
| `K_mac` / `macKeyId` | Compute and verify HMAC of canonical request | Provisioned client and trusted verifier | Create new key ID, migrate client, revoke old key |
| `K_enc` / `encKeyId` | Encrypt and decrypt payload | Authorized sender/recipient reading plaintext | Create new encryption key ID, define decryption policy for older data |
| TLS session keys | Protect a single TLS connection | The two TLS endpoints | Managed by TLS handshake/connection session |

Do not reuse one shared secret as both the HMAC key and the AES-GCM key. Purpose separation reduces coupling across primitives, tightens access control, and enables independent rotation.

### 9.1. Separate rotation example

~~~text
Client A:
  macKeyId: client-A:mac-v3     -> HMAC secret v3
  encKeyId: client-A:enc-v2     -> AES-GCM encryption key v2

Server registry:
  mac-v2  -> RETIRING (verify-only during overlap)
  mac-v3  -> ACTIVE
  enc-v1  -> DECRYPT_ONLY (if reading stored data is required)
  enc-v2  -> ACTIVE
~~~

An API whose data **only traverses the network and is not persisted long-term** can retire old decryption keys on a different schedule than an API storing ciphertext in a database. If old ciphertext must remain readable, old decryption keys cannot be deleted prior to re-encryption or retention expiration. For HMAC requests, old keys should stop being accepted once the overlap window ends; if key compromise is suspected, revoke immediately per incident response.

Never let a client request `alg=none`, a weaker algorithm, or a key ID belonging to another tenant. Key/algorithm choices are constrained by **server-side key records and policies**. The existence of an encryption key ID does not prove a client is permitted to use it.

### 9.2. HMAC key compromise vs. encryption key compromise

- **`K_mac` compromised:** attacker can forge new signed requests within that credential's scope, even without permission to decrypt separate payloads.
- **`K_enc` compromised:** attacker can read any ciphertext captured under that key; if able to encrypt, they can also craft valid AEAD payloads, yet still must pass HMAC if required by the API.
- **Both compromised:** attacker can both forge signed requests and encrypt/decrypt payloads, subject to authorization, server controls, and replay/idempotency handling.
- **TLS endpoint/gateway compromised:** content post-TLS termination can be read; AEAD payload encryption still shields data provided the gateway lacks the encryption key and no compromise occurs at another layer.

This underscores that key management is as critical as algorithm selection. Secret managers, least-privilege access, auditing, rotation, secret-free logging, and backup/recovery policies must be designed from the start.

## 10. How do proxies/gateways affect combined HMAC and encryption?

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC Verifier / Backend
    participant E as Payload Decryptor
    participant A as Authorization

    C->>G: HTTPS, signed request + AEAD envelope
    Note over G: TLS may terminate here
    G->>V: Forward method, URI, signed headers, raw body
    V->>V: Canonicalize and verify HMAC
    V->>V: Check timestamp + shared nonce
    V->>E: Pass envelope and trusted context
    E->>E: Validate encKeyId, IV, AAD, GCM tag
    E->>A: Principal + business plaintext
    A-->>V: Permission decision on action/resource/tenant
    V-->>C: HTTP response
~~~

Common pitfalls:

1. **Gateway parses and re-serializes JSON envelope:** body bytes differ from what client signed; HMAC fails. If the verifier signs semantic JSON, the contract needs a specific canonical JSON standard; usually **signing stable raw body bytes** is simpler.
2. **Gateway rewrites path:** client signs `/api/v1/payments`, while backend receives `/v1/payments`. Either fix the verification point or establish signed paths and stable audience rules.
3. **Duplicate/mutated headers:** gateway folds `X-Key-Id`, `X-Nonce`, or `X-Timestamp` differently than backend expects. Verifier should reject ambiguous requests.
4. **Gateway decompresses or decrypts payload:** if the proxy must read plaintext, the trust boundary shifts; do not treat the gateway as a blind forwarder. If the gateway is permitted to read plaintext, explicitly specify verification and delegation to the gateway.
5. **Gateway retries request:** the same `X-Nonce` must be rejected after initial validation; retries with a fresh request nonce need business idempotency to avoid double payment.
6. **Gateway forwards principal via header:** strip externally supplied headers from the internet and protect the gateway–backend channel; verifying HMAC at the gateway does not allow the backend to blindly trust an unprotected `X-Authenticated-Principal`.

**Integration tests** must traverse the real HTTP path with the gateway/WAF/service mesh, not merely unit-test AES or HMAC in isolation.

## 11. Nothing replaces authorization

HMAC can prove a request was signed with client A's shared secret. AES-GCM can verify a payload was created by a party holding the encryption key. TLS can authenticate a connection peer. **No layer by itself decides which operations client A is allowed to perform on a specific resource.**

For example, client A sends a signed request with an AEAD envelope whose decrypted plaintext is:

~~~json
{
  "tenantId": "tenant-B",
  "account": "account-of-B",
  "amount": 125000
}
~~~

Both the HMAC and the AES-GCM tag may be valid. If the key record maps to `tenant-A`, the backend must reject it as unauthorized. The source of truth for tenant and scope comes from the **server-side principal/key registry/policy**, not self-asserted body fields, even when encrypted or signed.

Beyond authorization, a payment system also needs amount limits, state machines, idempotency, concurrency control, and auditing. Signatures/encryption do not validate business soundness.

## 12. Common misconceptions

### 12.1. "Signed data cannot be read by others"

False. HMAC does not encrypt. Anyone able to observe the plaintext HTTP body can still read it; use TLS and/or payload encryption per your threat model.

### 12.2. "With HTTPS, no further request security is needed"

Not entirely. HTTPS protects the connection, yet the API still needs caller authentication, authorization, and business deduplication. HMAC is an application-layer option for request authentication, not a mandatory requirement for every HTTPS API.

### 12.3. "AES-GCM already has a tag, so no client authentication is needed"

That does not follow. An AEAD tag authenticates the payload under an AEAD key, yet does not automatically decide which principal may call which API; if multiple clients share a key, the tag cannot distinguish them. You can design a system using AEAD as part of a credential, yet you still must explicitly define identity, audience, freshness, and permissions. Application HMAC is one architectural option.

### 12.4. "HMAC and AES can share the same secret"

Not recommended. The two primitives have distinct semantics and lifecycles, so provision separate keys or use a standard KDF with distinct context/purpose separation. Reusing raw key bytes increases design-error risk and prevents independent rotation.

### 12.5. "The AES-GCM IV is the HTTP anti-replay nonce"

False. The IV ensures encryption safety under one key. An HTTP request nonce must be **remembered by the server and rejected on replay** within an acceptance window. Having a fresh IV does not prove the business operation has not already executed.

### 12.6. "Encrypting the body and HMAC-ing the body covers the whole request"

Insufficient if method, path, query, headers, key ID, timestamp, nonce, or audience affect processing yet are not signed or bound by trusted metadata. You must define the proper scope of the **canonical request**.

### 12.7. "Checking HMAC only after decrypting the payload is just as good"

Order can vary by standard design and actual boundaries, yet decrypting before verifying the request can introduce resource-exhaustion risks or distinct error responses. When HMAC covers the ciphertext envelope, it is generally advantageous to **verify HMAC first** and decrypt AEAD afterward; even then, always validate the AEAD tag before using plaintext and execute business logic only after authorization.

### 12.8. "Having SHA-256 of the body means it is authenticated"

False. SHA-256 involves no secret; an attacker can alter the body and recompute the hash. Only when the body hash is bound inside a keyed **HMAC over the canonical request** does modifying the body invalidate the signature.

## 13. HMAC and encryption test matrix

| Test | How to execute | Expected |
| --- | --- | --- |
| Valid HMAC, valid AEAD payload | Sign canonical request properly with valid encrypted body | Authenticates and decrypts; still checks replay/permissions |
| Tamper ciphertext after signing | Flip one byte in the HTTP body ciphertext | HMAC fails if body is signed; AEAD tag also fails if decryption is attempted |
| Tamper IV after signing | Alter IV in the envelope | HMAC fails; without HMAC, the AEAD tag must fail |
| Tamper method/path | Change `POST` to `GET` or change route | HMAC fails per contract; or request rejected as invalid |
| Tamper `encKeyId` | Pick a key ID different from original ciphertext | Body HMAC fails; even if a new HMAC is valid, server must still check key usage permission |
| Tamper `X-Key-Id` | Keep signature, swap credential ID | Authentication rejected |
| Wrong AAD | Encrypt properly, yet decryptor uses different audience/path | AES-GCM rejects due to tag mismatch |
| Wrong AES-GCM tag | Corrupt tag or ciphertext | Plaintext never released to handler |
| Duplicate IV under same key | Simulate faulty IV generator | Must be caught by tests/monitoring or IV allocation design; never treat successful decryption as safe |
| Missing TLS | Use plain HTTP where HTTPS is required | Rejected by gateway/server or redirected per policy; never transmit secrets/sensitive payloads in the clear |
| Timestamp outside window | Send validly signed request that is too old/too far in future | Freshness rejected |
| Reused HTTP nonce | Replay verbatim signed request | Second attempt rejected as replay by shared nonce store |
| Concurrent nonce race | Send same nonce simultaneously to two nodes | At most one request passes replay gate |
| Retry with new nonce | Send same payment ID/event ID with fresh signature | Idempotency prevents duplicate operation execution |
| Wrong tenant | Client A validly signs/encrypts request targeting B's resource | Authentication may pass; authorization must reject |
| Revoked HMAC key | Sign with old key ID after revocation | Rejected across all verifiers |
| Revoked encryption key | Request decryption with disabled key | Rejected per policy; never auto-fallback to another key |
| Gateway alters body bytes | Proxy parses/re-serializes envelope | Verification fails or boundary contract aligns; never skip verification |
| Duplicate/case-variant header | Repeat `X-Nonce`, `X-Key-Id`, or alter whitespace | Rejected if ambiguous; client/server follow identical canonicalization rules |
| Oversized envelope | Send body/IV/ciphertext exceeding limits | Rejected early without resource exhaustion |
| Error oracle | Send bad key, bad tag, bad HMAC to probe responses | External errors are uniform; never leak plaintext or detailed key states |

These tests must run at the primitive unit level, HTTP verifier layer, and end-to-end through the real gateway. A test proving only an AES-GCM encrypt/decrypt round-trip is insufficient to assure HMAC, replay, or business permissions.

## 14. Real-world scenario: webhook carrying sensitive data

A partner sends transaction webhooks containing account numbers and payment statuses. The system has an edge API gateway, a payment-processing backend, and an internal queue.

**Assumed requirements:**

- Only partners with provisioned credentials may send accepted webhooks.
- The gateway must route requests without reading account numbers.
- Connections from the internet must use HTTPS.
- A replayed webhook must not create duplicate transactions.
- Partners may update only transactions belonging to their own tenant.

**Proposed design:**

1. Provision `macKeyId/K_mac` separately for signing HTTP requests and `encKeyId/K_enc` for payload encryption, managed independently with controlled rotation.
2. Partner constructs an AEAD envelope body; AAD binds `payment-webhook`, version, and audience.
3. Partner builds a canonical HMAC covering `POST`, URI, audience, MAC key ID, timestamp, request nonce, and hash of the **raw envelope body**.
4. Gateway forwards the body strictly per contract without parsing/serializing; backend verifies HMAC and replay against the shared nonce store.
5. Backend verifies the encryption key belongs to the right principal/audience, decrypts AES-GCM, validates the tag, and checks tenant/order/event.
6. Handler applies idempotency by event ID, updates the transaction atomically, and writes audit logs without leaking secrets or sensitive plaintext.

**Note:** If the gateway is permitted to read full content by design, client-to-backend AEAD payload encryption may be unnecessary. If the gateway is not permitted to read it, AES-GCM provides an extra confidentiality boundary that gateway-terminated TLS cannot provide. HMAC handles request authentication regardless of the payload encryption decision.

## 15. Self-check questions

1. **Why does a valid HMAC not protect the confidentiality of a JSON body?**  
   Because HMAC only produces a MAC from the message and secret key; it does not replace plaintext with ciphertext.

2. **Why should plain AES-CBC not be treated as payload authentication?**  
   Because encryption does not inherently provide integrity; authenticated encryption or a security-sound MAC composition is required.

3. **What is the difference between a request nonce and an AES-GCM IV?**  
   A request nonce detects replayed requests; an IV ensures non-repeating nonces under the same encryption key for AES-GCM cryptographic safety.

4. **Is a request with a valid AES-GCM tag guaranteed to be allowed to update another tenant's resource?**  
   No. The tag verifies ciphertext integrity/authenticity under the AEAD key; authorization decides operation permissions.

5. **Why must HMAC cover method, URI, and body hash even if the payload is encrypted?**  
   Because payload encryption does not bind the full request semantics; method, URI, headers, and body must be bound to the credential per contract.

6. **Why might gateway TLS termination motivate separate payload encryption?**  
   TLS protects only up to the connection termination endpoint. End-to-end payload encryption to the backend prevents a gateway lacking the key from reading the data.

7. **Should the same secret be used for HMAC-SHA256 and AES-GCM?**  
   No. Use purpose-separated keys or standard key derivation with explicit domain separation and clear rotation.

8. **If the HTTP nonce was already used, yet signature and AES-GCM tag are still valid, what does the server do?**  
   Reject the replay; signature/tag validity does not remove the freshness requirement.

## 16. Implementation checklist

- [ ] Threat model explicitly states who may view plaintext, who holds the HMAC secret, who holds the encryption key, and which proxies terminate TLS.
- [ ] HTTPS/TLS is used for network hops needing protection; never treat HMAC as an encryption tool.
- [ ] Goals are properly matched: HMAC for request authentication, AEAD for payload confidentiality where needed, or both per trust boundaries.
- [ ] Signing contract defines method, URI, headers, audience, timestamp, nonce, key ID, and body hash at the byte level, with versioning.
- [ ] Decided between raw body signing or true canonical JSON; never depend on arbitrary serializer ordering.
- [ ] AEAD uses a securely supported algorithm, IV/nonce is **unique per encryption key**, and tag and AAD are validated before using plaintext.
- [ ] HMAC keys and encryption keys are separate, managed via a secret manager, with key IDs, status, audience, and rotation.
- [ ] Server enforces a reasonable timestamp window, random request nonces, and an atomic anti-replay store across all instances.
- [ ] Authorization checks principal, tenant, action, and resource after authentication; business operations enforce idempotency where needed.
- [ ] Gateway and backend align on canonicalization; never trust client-supplied principal headers; test over the real network path.
- [ ] Size limits on body/headers/IV, uniform error handling, no secrets or sensitive plaintext in logs.
- [ ] Test matrix covers tampering, invalid tags, invalid HMAC, replay, rotation, proxy rewrites, and privilege escalation.

**Conclusion:** **HMAC authenticates signed bytes; encryption keeps plaintext confidential; AEAD combines encryption with ciphertext authentication; TLS protects the connection.** When combining them for HTTP requests, you must specify exactly what is signed and encrypted, separate keys and nonces by purpose, guard gateway boundaries, prevent replays, and still enforce authorization based on a trusted principal. A valid signature and decryptable ciphertext are still insufficient to decide whether a business operation is permitted.
