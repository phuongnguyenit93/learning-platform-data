# HMAC-SHA512 in HTTP Request Authentication

## 1. What Is HMAC-SHA512 and When Is It Used?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client and server hold a **shared secret** to authenticate HTTP requests. The client constructs a **canonical request** according to a signing contract—which may include the HTTP method, raw URI/query, selected headers, and a hash of the raw body—and then generates a **MAC (Message Authentication Code)**. The server reconstructs the exact signed data, computes the MAC with the corresponding secret, and verifies the signature before allowing the request to proceed.

**HMAC-SHA512** is HMAC using the **SHA-512** cryptographic hash function internally. Three easily confused concepts must be distinguished:

- **SHA-512** is an unkeyed hash function that turns input data into a **64-byte (512-bit)** digest.
- **HMAC-SHA512** is a *secret-keyed* message authentication mechanism producing a **64-byte** tag when un-truncated.
- **SHA-512/256** and **HMAC-SHA512/256** are separate algorithm choices; they are **not equivalent** to taking the first 32 bytes of SHA-512 or HMAC-SHA512.

For a new API, **HMAC-SHA256** is usually sufficient and easier to integrate. **HMAC-SHA512** is an appropriate choice when system/partner contracts or cryptographic policies require SHA-512, or when both sides have standardized on SHA-512. Choosing an algorithm with a longer tag cannot fix broken canonical requests, weak secrets, missing nonces, or authorization flaws.

**Lesson objectives:**

1. Understand the HMAC-SHA512 construction, SHA-512 block size, keys, and tags.
2. Design input bytes, encodings, and a request signing contract for HMAC-SHA512.
3. Compute and verify signatures with Java 17+ (`HmacSHA512` in JCA).
4. Test with standard test vectors, Unicode data, HTTP gateways/proxies, timestamps/nonces, and key rotation.
5. Distinguish HMAC authentication from replay protection and authorization.

## 2. How HMAC-SHA512 Works at the Byte Level

### 2.1 HMAC Structure

Conceptual formula:

\[
\operatorname{HMAC}_{SHA512}(K,m) =
SHA512\left((K' \oplus opad)\;||\;SHA512((K'\oplus ipad)\;||\;m)\right)
\]

Where:

- `K` is the secret **as bytes**, and `m` is the byte-encoded message (for HTTP requests: canonical request bytes).
- `K'` is the key normalized to SHA-512's block size: if `K` is longer than the block size, SHA-512 hashes the key first; it is then padded with `0x00` bytes to the full block size.
- SHA-512 has a **128-byte (1024-bit) block size** and a **64-byte (512-bit) output**.
- `ipad` is the byte `0x36` repeated across the block; `opad` is `0x5c` repeated across the block; `||` is byte concatenation, and `⊕` is XOR.

You do not need to—and should not—implement the XOR loops or hash passes manually in production. Java provides `HmacSHA512` through `javax.crypto.Mac`, and other popular languages include standard HMAC libraries. Using standard implementations reduces byte-handling, padding, and hash-ordering bugs.

### 2.2 SHA-512 Digest vs. HMAC-SHA512

Suppose two systems exchange JSON:

```json
{"amount":150000,"currency":"VND"}
```

If the server only checks `SHA512(body)` sent in a header, anyone able to modify the body can also recompute the digest. That is a cryptographic checksum, **not proof of the client**.

With `HMAC_SHA512(sharedSecret, canonicalBytes)`, anyone without the secret cannot feasibly produce a valid tag for modified content. However, a client *holding the secret* can still sign a new request targeting a resource it is not permitted to access. **Authorization** must verify permissions after authentication completes.

### 2.3 Signature Sizes and Representations

| Property | HMAC-SHA512 in illustrative contract |
| --- | --- |
| Internal hash function | SHA-512 |
| Hash block size | 128 bytes |
| Full tag | **64 bytes (512 bits)** |
| Hex of full tag | **128 characters** using lowercase hex |
| Standard padded Base64 | **88 characters**, typically ending with `==` |
| Java JCA algorithm name | `HmacSHA512` |
| Name in protocol docs | E.g., `HMAC-SHA512`; must map unambiguously to `HmacSHA512` |
| Recommended secret for examples | **32 or 64 cryptographically random bytes**, provisioned separately per application/environment |

A 512-bit tag **does not mean the overall system automatically achieves "512-bit security."** Security depends on the secret's actual entropy, how many attempts an attacker can make, HMAC properties, key management policies, and authentication/authorization layers. A 32-byte random secret provides 256 bits of entropy, even though the HMAC-SHA512 output is 64 bytes.

Base64 is an **encoding**, not security encryption. Standard Base64 (`+`, `/`, `=`) differs from Base64URL (`-`, `_`; padding may be omitted). Both parties must choose **one canonical encoding**, never guessing the codec from what the client sends. If a full tag is required, reject truncated tags or extra bytes.

## 3. When to Choose HMAC-SHA512 Instead of HMAC-SHA256?

| Criterion | HMAC-SHA256 | HMAC-SHA512 |
| --- | --- | --- |
| Full tag | 32 bytes | 64 bytes |
| Standard padded Base64 | 44 characters | 88 characters |
| Hash block size | 64 bytes | 128 bytes |
| Library support | Ubiquitous | Common in modern runtimes; verify actual provider/SDK |
| Suitability for new APIs | **Common starting point** | When integration requirements or policies favor SHA-512 |
| Performance | Depends on platform and data volume | Also depends on CPU/provider/HSM; not slower by default |
| Shared limitations | No encryption, no built-in replay protection, no authorization | Identical limitations |

HMAC-SHA512 is not "SHA-512 with a secret appended"; homegrown constructions like `SHA512(secret || message)` or `SHA512(message || secret)` are not standard HMAC. Custom MACs risk structural, interoperability, and security-analysis flaws.

When integrating with a partner using SHA-512, verify **they truly use HMAC-SHA512**, not a plain SHA-512 digest, RSA-SHA512, HMAC-SHA512/256, SHA-512 with a concatenated key, or another variant. Similar names do not guarantee identical byte outputs.

**Selection rule:** when adopting HMAC-SHA512, explicitly standardize the **algorithm name, key length/format, canonical string, body digest, tag length, and encoding**. Picking a strong algorithm alone is not enough to define the communication contract.

## 4. Managing Shared Secrets for HMAC-SHA512

### 4.1 Generating and Storing Keys

HMAC technically accepts arbitrary key lengths. For a new HTTP service, you can provision **64 cryptographically random bytes** (nominal 512 bits of entropy) for HMAC-SHA512, or **32 random bytes** if security policy allows and security goals have been evaluated. Using 64 bytes does not mean every system needs a 512-bit key to use HMAC-SHA512.

Java example generating a 64-byte secret:

```java
import java.security.SecureRandom;
import java.util.Base64;

byte[] secret = new byte[64];
new SecureRandom().nextBytes(secret);

// Encoding only for provisioning/storing in a secret manager.
// Never print to logs, commit to source, or return in responses.
String encodedForProvisioning = Base64.getEncoder().encodeToString(secret);
```

Keys must be provisioned over a secure channel and stored in a secret manager/KMS/HSM or equivalent secure store. Never use guessable API keys, strings like `merchant-42-secret`, user passwords, or weakly generated UUIDs as production secrets.

**Note on key length:** SHA-512 has a 128-byte block size. HMAC handles keys longer than 128 bytes by hashing the key first per standard; feeding an arbitrarily long key **does not automatically increase security**. What matters is entropy, independence between keys, and lifecycle protection.

### 4.2 Isolating Keys by Application and Scope

A secret should be bound to an **application/client**, environment, and appropriate service. Avoid sharing secrets across production/staging or between two services that might accept the same canonical request.

Example server-managed metadata:

| `keyId` | `algorithm` | `applicationId` | `audience` | `status` |
| --- | --- | --- | --- | --- |
| `partner-17:v3` | `HmacSHA512` | `partner-17` | `transfer-api/prod` | `ACTIVE` |
| `partner-17:v2` | `HmacSHA512` | `partner-17` | `transfer-api/prod` | `VERIFY_ONLY` during overlap window |
| `partner-99:v1` | `HmacSHA256` | `partner-99` | `transfer-api/prod` | `ACTIVE` |

The client sends `X-HMAC-Key-Id` so the server can **look up configuration and secret**, but an unverified key ID is **not a principal**. Only when the signature, key status, timestamp, and nonce are all valid does the system construct the internal principal for the application. Resource permissions are then checked during authorization.

### 4.3 Pinning the Algorithm to Prevent Downgrade

Do not implement the following pattern:

```text
If X-HMAC-Algorithm == "SHA1" then use HMAC-SHA1
If SHA-512 fails, try SHA-256/SHA-1 until one matches
```

The client must never dictate that the server fall back to a weaker algorithm than approved configuration. Instead, the server maps **`keyId → algorithm + secret + status + principal`**, computes **only the single HMAC permitted for that key**, and rejects on tag mismatch. If the contract includes an `X-HMAC-Algorithm` header, the server must verify it **matches** the metadata and is included in the signed fields, rather than trusting the header as policy.

## 5. Building a Canonical Request for HMAC-SHA512

### 5.1 The Exact Contract Must Be Written Before Coding

Suppose the client signs a request:

```http
POST /v1/transfers?notify=true HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: partner-17:v3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-64-byte-tag>

{"to":"account-B","amount":250000}
```

This is an **illustrative request**, not a valid signature you can copy and use. The timestamp represents a hypothetical Unix epoch seconds value; in live traffic, the server checks against current time.

The illustrative `HMAC-REQUEST/V1` signing contract specifies:

| Field | Exact rule |
| --- | --- |
| Version | Fixed first line `HMAC-REQUEST/V1`, separating it from other protocols. |
| Algorithm | Second line `HMAC-SHA512`; server resolves the algorithm from key metadata. |
| Method | Actual method received by the server, uppercase `POST`. |
| Request target | Raw path plus raw query (if present), preserving order and percent-encoding: `/v1/transfers?notify=true`. |
| `Content-Type` | Single header; after trimming whitespace per contract, must equal `application/json`. |
| `X-HMAC-Key-Id` | Single key ID included in the string to sign. |
| `X-HMAC-Timestamp` | Unix epoch **seconds**, decimal representation in consistent format. |
| `X-HMAC-Nonce` | Lowercase hex of 16 random bytes: **32 hex characters**; fresh nonce per request. |
| Body digest | **SHA-512(rawBodyBytes)**, represented as 128 lowercase hex characters. |
| Canonical encoding | UTF-8, lines separated by **LF** (`\n`), **no trailing LF**. |
| HTTP tag | `HMAC-SHA512(secretBytes, UTF8(canonical))`, standard padded Base64. |

The canonical string has **9 lines**, in this order:

```text
HMAC-REQUEST/V1
HMAC-SHA512
POST
/v1/transfers?notify=true
content-type:application/json
x-hmac-key-id:partner-17:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
body-sha512:<128-ky-tu-hex-sha512-cua-raw-body>
```

In the actual string to sign, replace **the entire `<...>` placeholder** on the body line with the real hex digest. Even when two JSON payloads are semantically equivalent, differing whitespace or field order yields **different raw body bytes** and a different digest. If the body is empty, compute SHA-512 of a zero-length byte array; do not leave the digest string empty.

This example chooses **SHA-512 to hash the body** and **HMAC-SHA512 to sign the canonical string**. These are **two separate contract rules**. A protocol can perfectly well specify a SHA-256 body digest with HMAC-SHA512; client and server must use the exact same contract version and never infer the body digest name from the HMAC name alone.

### 5.2 Do Not Leave Canonicalization to Framework Defaults

Method, URI, query, headers, and body bytes must be captured at a single consistent verification point:

- **Raw URI/query:** `/a/%2F?x=1&x=2` cannot be assumed byte-identical to `/a//?x=2&x=1`. Do not reconstruct the raw query by parsing into a map and re-sorting if the contract requires preserving original order.
- **Headers:** reject duplicated or ambiguously folded signed headers, even though HTTP header names are case-insensitive. Specify value-trimming rules explicitly rather than applying ad-hoc normalization.
- **Body:** read the body *before JSON parsing*, enforce size/buffer limits, and allow controllers to re-read those exact bytes as needed. If a gateway decompresses or a serializer rewrites the body, signatures will break.
- **Host/audience:** the example above does not sign `Host`. Therefore server metadata must bind keys to an audience/service; if the contract must prevent forwarding requests between hosts, sign a consistently canonicalized authority.

## 6. Signing and Server Verification Flow

```mermaid
flowchart TD
    A[Client receives secret and keyId over secure channel] --> B[Build canonical request from method/URI/headers/body]
    B --> C[HMAC-SHA512 with secret, Base64 full tag]
    C --> D[HTTP request traverses TLS / gateway]
    D --> E[Server checks size, headers, keyId, timestamp]
    E --> F[Look up key metadata and secret permitted for verify]
    F --> G[Rebuild identical canonical request bytes]
    G --> H[Compute HMAC-SHA512, decode 64-byte tag, compare bytes]
    H --> I{Signature valid?}
    I -- No --> X[Reject authentication]
    I -- Yes --> J[Atomically reserve nonce in shared store]
    J --> K{Fresh nonce and store healthy?}
    K -- No --> X
    K -- Yes --> L[Establish authenticated principal]
    L --> M[Authorization by action / tenant / resource]
    M --> N[Execute business logic and idempotency]
```

Timestamp checks can run before computing HMAC to reject malformed/stale requests early, but **the timestamp value may only be trusted as part of an authenticated request after the MAC matches** because the timestamp is included in canonical bytes. Never attach a principal merely upon seeing a valid key ID. Nonces should be reserved **after HMAC passes and before business logic**, preventing forged requests from polluting the nonce store and blocking duplicate execution.

### 6.1 Replay Protection with Timestamp + Nonce

The server enforces an acceptance window, e.g., **±300 seconds**:

```text
serverNowEpochSeconds - requestEpochSeconds ∈ [-300, +300]
```

This alone does not prevent replaying a request multiple times inside the window. Store nonces via an **atomic put-if-absent** operation:

```redis
SET hmac:nonce:partner-17:v3:9fc41749ac56ccfd4589b032779f6aee 1 NX EX 630
```

Given a symmetric ±300-second window, a timestamp at the future edge can remain valid for up to **600 seconds** from the earliest moment the server could accept it. A **630-second** TTL in this example adds a safety buffer, though actual values should reflect inter-replica clock skew, latency, and nonce-store operational assumptions. Redis/cache must be shared across all replicas within the replay-protection domain. Never use separate `GET` then `SET` calls, which introduce a race condition.

If server clocks drift significantly or the nonce store fails, **fail closed**; never accept requests based solely on HMAC-SHA512, because HMAC remains valid on replayed requests.

### 6.2 Authentication vs. Authorization

A holder of `partner-17:v3` can compute a valid HMAC-SHA512 signature targeting another tenant's URI unless authorization enforces boundaries. The server only establishes principal **`partner-17`** after HMAC/timestamp/nonce pass, and must then check whether that principal is allowed to initiate a transfer for `tenant-X`.

Examples:

- Valid HMAC, fresh nonce, principal holds `transfers:create` on `tenant-17` → allowed if business rules pass.
- Valid HMAC, but principal requests `tenant-99` without permission → `403 Forbidden` (or `404` under resource-hiding policies).
- Invalid HMAC or invalid key → unauthenticated, typically `401 Unauthorized` or an appropriate malformed-auth error.

For monetary operations or side effects, also require an **idempotency key**. Two distinct requests with valid HMACs and different nonces can still represent duplicate transfer intent.

## 7. Java 17+: Computing HMAC-SHA512 and Verifying Signatures

### 7.1 Self-Contained Java JCA Utility

The example below implements the **cryptographic signature** and illustrative canonicalization. The HTTP adapter remains responsible for ensuring a single value per signed header, extracting the raw request target/body at the exact gateway verification point, enforcing request size limits, and retrieving secrets from a secure store.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha512Codec {
    private HmacSha512Codec() {}

    // rawTarget preserves raw path + raw query at the verification point.
    // contentType has already been validated and canonicalized by the HTTP adapter.
    public static byte[] canonicalBytes(
            String method, String rawTarget, String contentType,
            String keyId, String timestamp, String nonce, byte[] rawBody) {

        Objects.requireNonNull(rawBody, "rawBody");
        if (!"application/json".equals(contentType)) {
            throw new IllegalArgumentException("Unsupported Content-Type");
        }
        if (method == null || !method.matches("[A-Z]+")
                || rawTarget == null || !rawTarget.startsWith("/")
                || rawTarget.indexOf('\n') >= 0 || rawTarget.indexOf('\r') >= 0
                || keyId == null || !keyId.matches("[A-Za-z0-9._:-]{1,100}")
                || timestamp == null || !timestamp.matches("(0|[1-9][0-9]{0,11})")
                || nonce == null || !nonce.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Invalid signed request fields");
        }

        final byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-512").digest(rawBody);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-512 unavailable", e);
        }

        String canonical = String.join("\n",
                "HMAC-REQUEST/V1",
                "HMAC-SHA512",
                method,
                rawTarget,
                "content-type:" + contentType,
                "x-hmac-key-id:" + keyId,
                "x-hmac-timestamp:" + timestamp,
                "x-hmac-nonce:" + nonce,
                "body-sha512:" + HexFormat.of().formatHex(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] mac(byte[] secretBytes, byte[] canonicalBytes) {
        Objects.requireNonNull(secretBytes, "secretBytes");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");
        try {
            Mac mac = Mac.getInstance("HmacSHA512");
            mac.init(new SecretKeySpec(secretBytes, "HmacSHA512"));
            return mac.doFinal(canonicalBytes); // 64 bytes
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC-SHA512 unavailable", e);
        }
    }

    // Used by client or test fixtures for signing.
    public static String signBase64(byte[] secret, byte[] canonical) {
        return Base64.getEncoder().encodeToString(mac(secret, canonical));
    }

    // Server verification: full 64-byte tag and standard padded Base64.
    public static boolean verifyBase64(
            byte[] secret, byte[] canonical, String encodedSignature) {
        if (encodedSignature == null || encodedSignature.length() != 88) {
            return false;
        }
        final byte[] received;
        try {
            received = Base64.getDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException e) {
            return false;
        }
        if (received.length != 64) return false;

        // Reject alternative / unpadded Base64 representations.
        if (!Base64.getEncoder().encodeToString(received)
                .equals(encodedSignature)) {
            return false;
        }

        byte[] expected = mac(secret, canonical);
        return MessageDigest.isEqual(expected, received);
    }
}
```

**Notes on the code above:**

- `canonicalBytes(...)` rejects some non-conforming inputs, but does not replace a full HTTP parser/validator. The adapter must enforce single-valued headers, raw URI extraction, body size limits, encoding checks, and gateway ordering.
- `mac(...)` takes raw secret bytes directly; in production, secrets must have sufficient entropy and come from a secret store, never hardcoded. You may pass a provider/HSM `SecretKey` handle if infrastructure prohibits exporting key bytes.
- `verifyBase64(...)` validates **exact 64-byte length**, requires canonical padded Base64, and compares MACs with `MessageDigest.isEqual`. This byte comparison is preferable to Base64 string comparison or an early-exit loop on the first differing byte.
- Returning `true` at the signature layer **is not enough** to run business logic: timestamp, nonce, key status, authorization, and idempotency still remain.

### 7.2 Integrating into the HMAC Authentication Pipeline

The pseudocode below illustrates boundaries between components; avoid turning an HTTP filter into a dumping ground for authorization and business logic.

```java
// Pseudocode: header parsing/body buffering handled by the adapter.
Instant now = clock.instant(); // time snapshot for this request
SignedRequest request = adapter.readAndValidateRawRequest(httpRequest);

// 1. Server chooses algorithm and key; never trust an algorithm header.
VerificationKey key = keyStore.findActiveForVerification(
        request.keyId(), now);
if (key == null || !"HmacSHA512".equals(key.algorithm())) {
    rejectAuthentication();
    return;
}

// 2. Signed timestamp checked against synchronized server clock.
long requestSeconds = parseCanonicalEpochSeconds(request.timestamp());
long delta = now.getEpochSecond() - requestSeconds;
if (delta < -300 || delta > 300) {
    rejectAuthentication();
    return;
}

// 3. Reconstruct signed bytes and compare full HMAC-SHA512 tag.
byte[] canonical = HmacSha512Codec.canonicalBytes(
        request.method(), request.rawTarget(), request.contentType(),
        request.keyId(), request.timestamp(), request.nonce(), request.rawBody());
if (!HmacSha512Codec.verifyBase64(
        key.secretBytes(), canonical, request.signatureBase64())) {
    rejectAuthentication();
    return;
}

// 4. Shared nonce store; atomic reserve + TTL covering replay window.
// Infrastructure failure: fail-closed; never turn exceptions into allow.
if (!nonceStore.reserve(key.keyId(), request.nonce(), 630)) {
    rejectReplay();
    return;
}

// 5. Principal belongs to server-managed key metadata.
AuthenticatedPrincipal principal =
        principalDirectory.fromVerifiedKey(key);
if (!authorization.canInvoke(
        principal, request.method(), request.resource())) {
    rejectForbidden();
    return;
}

executeBusinessTransactionWithIdempotency(principal, request);
```

Names like `SignedRequest`, `VerificationKey`, `nonceStore`, and `authorization` are **illustrative interfaces/objects** connecting to your framework, not built-in JDK APIs. When the nonce store is unavailable, return a temporary dependency error (e.g., `503`), upholding the **fail-closed** principle.

## 8. RFC 4231 Reference Test Vector

To verify `Mac.getInstance("HmacSHA512")` implements the algorithm correctly before adding HTTP canonicalization, use **RFC 4231, Test Case 1**:

- **Key:** `0x0b` repeated 20 bytes (for test vectors only).
- **Message:** ASCII string `Hi There`.
- **Expected HMAC-SHA512:** 64 bytes, written below as 128 hex characters.

```text
87aa7cdea5ef619d4ff0b4241a1d6cb0
2379f4e2ce4ec2787ad0b30545e17cde
daa833b7d6b8a702038b274eaea3f4e4
be9d914eeb61f1702e696c203a126854
```

Java 17+:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;

byte[] fixtureKey = new byte[20];
Arrays.fill(fixtureKey, (byte) 0x0b);
byte[] data = "Hi There".getBytes(StandardCharsets.US_ASCII);

byte[] actual = HmacSha512Codec.mac(fixtureKey, data);
String expectedHex =
        "87aa7cdea5ef619d4ff0b4241a1d6cb0"
      + "2379f4e2ce4ec2787ad0b30545e17cde"
      + "daa833b7d6b8a702038b274eaea3f4e4"
      + "be9d914eeb61f1702e696c203a126854";

byte[] expected = HexFormat.of().parseHex(expectedHex);
if (!MessageDigest.isEqual(expected, actual)) {
    throw new AssertionError("HMAC-SHA512 RFC 4231 mismatch");
}
```

**Important:** the 20-byte `0x0b` key is fixed by the test vector to validate the algorithm, **not a recommendation for production secret generation**. RFC vectors only test HMAC computation over a byte message; HTTP systems also need test vectors covering **method, raw URI/query, signed headers, raw body bytes, canonical string, and Base64 tag**. Two clients sharing the same misunderstanding of the contract can pass their own unit tests; therefore, validate vectors against at least two independent implementations.

## 9. Proxies, Gateways, and HMAC-SHA512 Compatibility Errors

Situations where HMAC-SHA512 signatures mismatch even though client and server share the secret:

| Symptom | Possible cause | What to verify |
| --- | --- | --- |
| Received tag is 44 characters | Client is sending a full 32-byte HMAC-SHA256 tag or truncating SHA-512 per another protocol. | Verify `HmacSHA512` metadata, full 64-byte tag, and 88-character Base64. |
| Tag has right length but wrong value | Differing key bytes, canonical bytes, contract version, or body handling. | Compare test vectors and canonical digests safely; never log secrets. |
| Fails only behind a proxy | Rewritten raw target, decoded `%2F`, reordered query, merged headers, or modified body. | Pin the verification point; test through live gateway configuration. |
| Fails only on Vietnamese/Unicode JSON | Client signed UTF-16 or server re-serialized JSON; differs from UTF-8/raw bytes. | Lock byte encoding rules and raw body digest. |
| Fails only when body is gzipped | Proxy decompressed payload, altered `Content-Encoding`, or app hashed different bytes than client. | Specify hashing bytes before/after content transforms and verify consistently. |
| Valid requests intermittently succeed/fail | Clock skew between servers, slow key propagation, unshared nonce store. | Check clock health, key status propagation, and atomic shared nonce store. |
| Duplicate request processed twice | Only checking HMAC/timestamp, expired nonce TTL, or non-atomic reserve. | Adequate TTL, atomic `SET NX EX`, and business idempotency. |

If the gateway **verifies HMAC**, secure the gateway → backend link and strip/overwrite internal identity headers sent from the Internet. The backend trusts the authenticated principal only over the protected internal channel, while still enforcing **authorization** by resource/tenant.

If the backend verifies directly, the gateway must **preserve raw request target/body** or pass protected original metadata. Never trust `X-Original-URI`, `X-Forwarded-Host`, or "verified principal" headers from unauthenticated clients.

HMAC-SHA512 does not resolve canonicalization discrepancies. When debugging, compare **input bytes** and policies rather than increasing tag length or enabling silent fallback to another algorithm.

## 10. Key Rotation and Migration Related to HMAC-SHA512

Key rotation and algorithm migration are two distinct operations:

- **Key rotation:** swap secret and `keyId` while keeping `HmacSHA512` and the canonical contract unchanged.
- **Algorithm migration:** switch SHA-256 ↔ SHA-512 or modify the canonical request; typically requires a new contract version and new test vectors to avoid ambiguity.

Example HMAC-SHA512 key rotation flow:

1. Create `partner-17:v4` with a strong random secret in the secret manager; metadata clearly binds `HmacSHA512`, audience, and principal.
2. Distribute the new secret to the client over a secure channel; server temporarily **verifies both v3 and v4** per `keyId` during the overlap window.
3. Client switches signing to `v4`. Monitor `v3` usage rates and signature/canonicalization errors.
4. End the overlap window: mark `v3` as `REVOKED`, remove verification permission per policy, and invalidate caches across all replicas.
5. If a secret is compromised, **revoke immediately** and investigate authenticated traffic; do not expect timestamp/nonce to stop an attacker holding the secret from signing fresh requests.

Never implement `if HMAC-SHA512 mismatch then try HMAC-SHA256` on the same `keyId`. When migration genuinely requires parallel SHA-256 and SHA-512 support, the server looks up the **explicit key ID/version** and runs only the single algorithm bound to that record. Once a key is revoked, an older timestamp still inside the clock window must not reactivate it.

## 11. Test Matrix and Operational Controls

| Case | Condition | Expected outcome |
| --- | --- | --- |
| S01 | RFC 4231 Case 1, message `Hi There`, 20-byte `0x0b` key. | Exact 64-byte tag / 128 hex chars per vector. |
| S02 | Random 64-byte production key, valid canonical request. | Client and server generate identical 64-byte HMAC-SHA512. |
| S03 | Standard 88-character Base64, valid full tag. | Signature verification passes. |
| S04 | Send 32-byte HMAC-SHA256 tag for an HMAC-SHA512 key. | Rejected due to algorithm/length mismatch; no fallback. |
| S05 | Send first 32 bytes of HMAC-SHA512. | Rejected if contract mandates full 64-byte tag. |
| S06 | Send Base64URL or strip padding. | Rejected under standard padded Base64 contract. |
| S07 | Modify 1 body byte or only change JSON whitespace after signing. | Raw body digest differs → MAC mismatch. |
| S08 | Alter method, raw path, query, key ID, or signed header. | MAC mismatch when field is covered by contract. |
| S09 | Empty body and Vietnamese UTF-8 body. | Both sides agree on SHA-512 digest over exact bytes and UTF-8 canonical string. |
| S10 | Timestamp too old or too far in the future. | Rejected before business logic; no principal created. |
| S11 | Replay same request/nonce against two replicas simultaneously. | At most one nonce reservation succeeds; business action runs at most once. |
| S12 | Nonce store failure or untrusted node clock. | Fail-closed; emit metrics and operational alerts. |
| S13 | Key `v3` in rotation window, later revoked. | Accepted only while key metadata permits verification; rejected once revoked. |
| S14 | Client sends `X-HMAC-Algorithm: HmacSHA256` for a SHA-512 key. | Ignore client-requested algorithm; reject contract violation. |
| S15 | Gateway rewrites `%2F`, duplicate queries, duplicate headers, gzip. | Verify bytes/URI per contract; detect hop-to-hop mutations. |
| S16 | Valid HMAC and nonce, but principal accesses another tenant's resource. | Authentication succeeds; authorization rejects (typically `403`). |
| S17 | Two fresh requests, distinct nonces, same idempotency key and operation. | Idempotency prevents duplicate business side effects. |

**Operational observability:** track `invalid_signature`, `invalid_tag_format`, `unknown_or_revoked_key`, `algorithm_policy_violation`, `timestamp_out_of_window`, `nonce_replay`, and `nonce_store_error`. Log request IDs, permitted key IDs, contract version, latency, and internal error codes. Never log secrets, full Base64 tags, or sensitive raw bodies; external responses must not leak key states that aid configuration enumeration.

Regarding performance, HMAC-SHA512 can be accelerated by CPUs/providers, but overall API load also depends on body buffering/hashing, secret manager/cache lookups, nonce storage, and authorization checks. Benchmark **end-to-end requests**, including small/large bodies and the gateway, rather than measuring only `Mac.doFinal`.

## 12. Scenario Exercise and Self-Check Questions

**Scenario:** A Java client sends `X-HMAC-Key-Id: partner-17:v3` registered for HMAC-SHA512. The server receives an 88-character Base64 signature, yet rejects it as invalid. Operations suggests "also trying HMAC-SHA256 for better compatibility." Investigation reveals the gateway **reordered two query parameters** before the backend constructed the canonical request, and the server does not yet store nonces.

**Task:** Identify root causes, fix the design, and list minimum tests.

**Suggested analysis:**

1. 88 Base64 characters matches a **full 64-byte tag** length, but does not prove the MAC is valid. Decode cleanly and compare bytes against the server-computed tag.
2. The primary cause is **divergent canonical requests** because the gateway reordered the raw query. Verify before rewriting at the gateway or preserve the raw request target to the backend per contract; avoid inconsistent query parsing/rebuilding.
3. Do not fall back to SHA-256: `partner-17:v3` metadata mandates `HmacSHA512`. Fallback would not fix the raw URI mismatch and would weaken protocol policy.
4. Ensure timestamp and nonce are **included in the signature**; validate clock skew, reserve nonces atomically with an appropriate TTL, reject replays, and fail closed if the nonce store fails.
5. After authentication, construct principal `partner-17` solely from server-side metadata and enforce permissions on endpoint, tenant/resource, and business rules. For creation transactions, apply idempotency.
6. Test with shared vectors for raw URIs before/after gateway, UTF-8 JSON bodies, key rotation, concurrent duplicate nonces across replicas, invalid tag lengths, and cross-tenant access.

**Self-check questions:**

1. How does HMAC-SHA512 differ from a plain SHA-512 digest in HTTP request authentication?
2. How many bytes is SHA-512's block size, and how many bytes is a full HMAC-SHA512 tag?
3. Why is an 88-character Base64 string insufficient to prove a valid HMAC signature?
4. Can a 32-byte random key be used with HMAC-SHA512? Why shouldn't you claim 512-bit security solely from the tag size?
5. Why can't HMAC-SHA512/256 be treated as "HMAC-SHA512 truncated to 32 bytes"?
6. Why must the hash of a raw JSON body preserve exact bytes even when two JSON strings parse to the same object?
7. If the timestamp is signed and HMAC is valid, is the request automatically protected against replay?
8. If the key verifies but the application lacks permission to transfer funds for another tenant, which step must reject it?
9. Why should the algorithm be bound to `keyId` and server metadata rather than a client-selected header?
10. When a gateway decodes `%2F` in a URL before the backend, which layers need testing and fixing?

**Key takeaway:** HMAC-SHA512 is a MAC using a shared secret and SHA-512, yielding a **64-byte full tag**. Secure HTTP request authentication requires **sufficiently high-entropy secrets with lifecycle management, consistent canonical request bytes, key-pinned algorithms, strict encoding/length tag checks, timestamp + nonce replay protection, and separate authorization**. Using SHA-512 does not compensate for proxy canonicalization bugs, leaked keys, or overly broad permissions.
