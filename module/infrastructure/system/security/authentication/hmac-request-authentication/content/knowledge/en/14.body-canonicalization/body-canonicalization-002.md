# Content hash

## 1. What is a content hash in HMAC request authentication?

A **content hash** is the cryptographic hash value of an HTTP request's content (*body/content*). Instead of placing an entire body spanning kilobytes or megabytes directly into the canonical request string, a protocol can compute **SHA-256 over the exact body bytes** and include the resulting digest representation in the message signed by HMAC.

```text
HTTP body bytes
      |
      v
 SHA-256(bodyBytes)
      |
      v
 Content hash (32 bytes)
      |
  Lowercase hex
      |
      v
Canonical request = method + URI + signed headers + contentHash
      |
      v
 HMAC-SHA-256(sharedSecret, canonicalRequest)
      |
      v
Signature sent in HTTP header
```

The most important point is that **a content hash alone does not authenticate the sender**. Anyone who has the body can compute its SHA-256. In this lesson's design, the digest becomes part of a **canonical request protected by HMAC with a shared secret**. The server must **recompute the hash over the actually received body** before verifying the signature.

This lesson belongs to the **Body canonicalization** chapter of module **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`**. The module's scope is HTTP request authentication using HMAC with a shared secret and a canonical request containing method, URI, headers, or body per the signing contract; learners practice signature verification, replay protection with timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**. The **Content hash** topic focuses on binding the body to the signature accurately, without conflating the digest with a MAC or with a parsed JSON object.

After this lesson, you should be able to:

- Identify the **exact body bytes** used as input to SHA-256.
- Distinguish **raw digest bytes**, hex, Base64, and their respective lengths.
- Build and test a canonical request containing a content hash, including an **empty body**.
- Implement Java 17 code with per-request scoped `MessageDigest` and `Mac`.
- Handle streaming, content coding, proxy/gateway behavior, client retries, key rotation, and common pitfalls.
- Design independent test vectors to detect body-byte mismatches between sender and verifier.

## 2. Distinguishing content hash, checksum, and HMAC signature

| Value | How it is created | Requires a secret? | What does it prove? |
| --- | --- | --- | --- |
| **Ordinary checksum** | CRC32 or transport error-checking algorithm | No | Detects some accidental corruption; unsuitable as proof against intentional tampering |
| **SHA-256 content hash** | `SHA-256(bodyBytes)` | No | Cryptographic digest identifying body bytes with strong collision resistance under algorithm assumptions |
| **HMAC signature** | `HMAC-SHA-256(secret, canonicalBytes)` | **Yes** | The tag creator knows the secret; protects the integrity of **the bytes included in the canonical request** |
| **Asymmetric digital signature** | Signed with private key, verified with public key | Private key | Different trust model from HMAC; must not be conflated with a shared-secret MAC |

SHA-256 returns **32 bytes (256 bits)**. Full HMAC-SHA-256 also returns **32 bytes**, but the two algorithms perform different jobs; **they cannot substitute for one another** just because their output sizes match.

A common flawed scheme:

```text
Client: X-Body-Hash = SHA-256(body)
Server: compares X-Body-Hash with SHA-256(body)
        -> concludes the request is authenticated      // WRONG
```

An attacker can alter the body and recompute the hash header as well. A correct scheme for HMAC request authentication:

```text
Client:
  contentHash = SHA-256(bodyBytes)
  canonical   = method + URI + headers + hex(contentHash)
  signature   = HMAC(secret, canonical)

Server:
  contentHash = SHA-256(actually received bodyBytes)
  canonical   = reconstructed from real request + hex(contentHash)
  expected    = HMAC(secret for client/keyId, canonical)
  verify expected against client-sent signature
```

The server must never rely **solely** on a client-declared hash to construct the canonical string without verifying it against the **actually received body**.

### 2.1. Why is SHA-256 suitable for binding the body?

SHA-256 is a cryptographic hash function designed so that it is computationally infeasible to find two distinct messages yielding the same digest. For systems using **HMAC-SHA-256 over a canonical request**, using SHA-256 for the body hash is a widespread, easily testable choice built into the JDK.

However, overall security still depends on **the secrecy of the HMAC key**, canonicalization rules, field separation, and how the server processes the request. A strong digest does not protect a field omitted from the signing contract. Moreover, if the secret is compromised, an adversary can compute both the content hash **and a new HMAC signature** for any arbitrary request; the key must be revoked/rotated.

## 3. Which exact bytes does the content hash sign?

Do not define this vaguely as "hash the JSON body" or "hash the body object." You must define the **byte input** at a specific point on the path.

Suppose the client sends:

```http
POST /v1/payments?merchantId=m-42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: client-42
X-Key-Id: key-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-hmac-sha256>

{"orderId":"O-42","amount":250000,"currency":"VND"}
```

Under this lesson's illustrative contract:

1. The client serializes JSON into a UTF-8 **`byte[]` exactly once**.
2. The body is sent **uncompressed**; `Content-Encoding` must be absent.
3. The content hash is **`SHA-256` of the 51 body bytes** in the example, **without a trailing LF**.
4. The HTTP stack may alter transport framing, but must not alter content bytes between sender and verifier.
5. The verifier computes the hash over the **body bytes received after HTTP framing processing, before JSON parsing, charset conversion, or re-serialization**.
6. The body hash appears as **64 lowercase hex characters** in the canonical request; it is never derived from an already parsed JSON object.

If the framework reads the request into `PaymentDto` and re-serializes it to hash, bytes can change due to key order, whitespace, numeric representation, or unknown fields. That is **a different contract** from signing raw body bytes.

### 3.1. Same JSON meaning, different content hash

The following two strings carry equivalent business information:

```json
{"amount":250000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 250000 }
```

However, SHA-256 computed over two different byte sequences will generally differ. Even for the same JSON object, minor variations matter:

- Presence or absence of a trailing newline.
- Whitespace after commas or colons.
- Property order in JSON.
- Unicode strings written literally versus as `\uXXXX`.
- Numbers written as `1`, `1.0`, or `1e0`.
- One side using UTF-8 while the other transcodes to UTF-16.
- Strings containing two visually similar Unicode forms with different code points.

Under a **raw-body hash** contract, these representations must not be treated as the same bytes. If an API needs the signature to be **invariant to JSON serialization**, it needs a **separate canonical JSON contract** (such as a canonical JSON scheme implemented accurately by both sides), managing parsers and duplicate object members. **Never silently "fall back" to parse/re-serialize when the raw-byte hash mismatches**, as that can create a discrepancy between authenticated data and business data.

## 4. Content hash length and representation

The output of `MessageDigest.getInstance("SHA-256").digest(bodyBytes)` is a **32-byte array**. To include it in a canonical string or header, a fixed encoding must be chosen per **contract version**.

| SHA-256 representation | Length | Meaning |
| --- | --- | --- |
| Raw digest | **32 bytes** | Cryptographic output of SHA-256 |
| Lowercase hex | **64 ASCII characters** | Two hex characters per byte, e.g., `e3b0...` |
| Standard padded Base64 | **44 ASCII characters** | 32 bytes encoded with Base64 alphabet and trailing `=` |
| Unpadded Base64URL | **43 ASCII characters** | Uses `-`, `_` instead of `+`, `/`; omits padding |
| Uppercase hex | **64 ASCII characters** | Same 32 bytes, yet canonical text **differs** from lowercase hex |

**Do not guess lengths by intuition.** A 64-character hex content hash does not mean SHA-256 outputs 64 bytes. If the client signs lowercase hex while the server uses uppercase hex, the canonical request **differs in bytes**, even though the raw digest is identical.

Example converting a digest to hex in Java 17:

```java
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] digest =
        MessageDigest.getInstance("SHA-256").digest(bodyBytes);
String lowercaseHex = HexFormat.of().formatHex(digest);
```

The sample contract uses **lowercase hex** and always generates it by encoding the **raw 32-byte digest**. Do not use `byte[].toString()`, do not put `Arrays.toString(digest)` into the canonical string, and do not coerce raw digest bytes into UTF-8 text.

### 4.1. Should multiple encodings be accepted for the same content hash?

Usually **no**, if the contract specifies a single representation. Accepting both uppercase/lowercase hex, Base64/hex, or ambiguous algorithm prefixes multiplies the variants that must be tested. Each version should specify:

- Hash algorithm (`SHA-256`).
- Input bytes.
- Exact encoding (`lowercase hex`).
- Position of the content hash in the canonical request.
- Handling of an empty body.
- Size limits, content coding, and the order of signed fields.

If the system needs to upgrade algorithms or change digest formatting, **version** the contract rather than guessing the algorithm from a client-supplied string.

## 5. Basic test vectors: 51-byte body and empty body

### 5.1. Fixed JSON body

The test body is **exactly 51 ASCII/UTF-8 bytes**, with no trailing newline byte:

```json
{"orderId":"O-42","amount":250000,"currency":"VND"}
```

The corresponding SHA-256 in **lowercase hex**:

```text
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

An intentional negative test is adding `LF` after `}`: the new body is **52 bytes** long and has a different content hash. Every component in the pipeline must understand that the Markdown formatting LF **is not part of the test body**; in code, construct the bytes from a `String` literal without a trailing `\n`.

### 5.2. SHA-256 of an empty body

If the request genuinely has no body (0 bytes), the input is an **empty array**, not the text `""` with quotation marks, not `{}`, not `null`, and not a newline:

```text
SHA-256(empty byte[]) =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

**An absent body and a 0-byte body** may be treated by an application signing contract as the same byte content, though that does not automatically make the two requests identical across all headers or HTTP semantics. If the application needs to distinguish them, that distinction must be included in the signing contract as a separate field.

### 5.3. Even a single byte matters

```text
body = UTF8("{\"amount\":250000}")       -> SHA-256(body)
body = UTF8("{\"amount\":250001}")       -> SHA-256(different body)
body = UTF8("{\"amount\":250000}\n")    -> SHA-256(body with trailing LF)
```

All three are valid JSON or JSON with whitespace, yet they **do not share the same content hash**. Tests must compare exact bytes rather than parsing JSON and comparing objects.

## 6. Putting the content hash into the canonical request and HMAC

A standalone content hash does not prevent intentional tampering. You must **place the content hash into the HMAC-signed message** while binding the HTTP fields that define the request's meaning.

Illustrative contract **`HMAC-SHA256-V1`**:

| Component | Rule |
| --- | --- |
| Version | Literal line `HMAC-SHA256-V1` |
| Method | `POST` |
| Raw public path | `/v1/payments` |
| Raw public query | `merchantId=m-42`, excluding `?` |
| Content-Type | `content-type:application/json` |
| Client ID | `x-client-id:client-42` |
| Key ID | `x-key-id:key-demo-01` |
| Timestamp | `x-timestamp:1795856400` (Unix seconds; test only) |
| Nonce | `x-nonce:AAAAAAAAAAAAAAAAAAAAAA` (test only) |
| Content hash | SHA-256 over the exact 51 body bytes, in lowercase hex |
| Structure | **10 lines**, joined by **LF (`\n`)**, **no trailing LF** |
| HMAC | Full 32-byte `HmacSHA256` |
| Signature output | Standard padded Base64 of the raw HMAC tag |

Canonical request:

```text
HMAC-SHA256-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
x-client-id:client-42
x-key-id:key-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

With the **public test secret**, consisting of 32 ASCII bytes:

```text
0123456789abcdef0123456789abcdef
```

The HMAC-SHA-256 (Base64) of the canonical request above is:

```text
GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=
```

Use this vector to verify the **output of two independent implementations**. If the body hash is wrong first, **do not** debug `Mac` immediately; inspect body bytes, LF characters, charset, compression, and the HTTP pipeline.

**The key, nonce, and timestamp values here are unsafe for production use.** In real applications, the sender must have a high-entropy random secret, a current timestamp, and a fresh CSPRNG nonce for every request.

### 6.1. Which bytes are **not** automatically protected?

The example only signs the fields listed in the table. Other headers that can affect business logic—such as `Idempotency-Key`, `X-Tenant-Id`, `Content-Encoding`, or `Host`—if used for routing or data interpretation, **must be signed or protected by another trust boundary**. In particular, in this V1 `Content-Encoding` is forbidden, so the server must **reject** compressed requests rather than accepting them by default.

Omitting `X-Signature` itself from the canonical request avoids circular dependency on the signature. Algorithm, tag length, version, and how the content hash is constructed must be determined by **trusted contract configuration**, never letting an unsigned client field downgrade verification.

## 7. Java 17: generating digest and HMAC from exact body bytes

The example below presents a utility with **per-call local `MessageDigest` and `Mac`**. The canonical request fixes the sample payment endpoint to focus on the content hash; production code must validate all methods, URIs, signed headers, and gateway boundaries before generalizing across endpoints.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ContentHashHmacV1 {
    private static final String MAC_ALGORITHM = "HmacSHA256";
    private static final int MAC_BYTES = 32;
    private static final int BASE64_CHARS = 44;

    private ContentHashHmacV1() {}

    public static byte[] sha256(byte[] bodyBytes)
            throws GeneralSecurityException {
        Objects.requireNonNull(bodyBytes, "bodyBytes");
        return MessageDigest.getInstance("SHA-256")
                .digest(bodyBytes);
    }

    public static String contentHashHex(byte[] bodyBytes)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(sha256(bodyBytes));
    }

    public static String canonicalRequest(byte[] bodyBytes,
                                          String clientId,
                                          String keyId,
                                          String timestampSeconds,
                                          String nonce)
            throws GeneralSecurityException {
        requireId(clientId);
        requireId(keyId);
        if (timestampSeconds == null
                || !timestampSeconds.matches("[0-9]{1,20}")
                || nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Invalid timestamp/nonce syntax");
        }

        return String.join("\n",
                "HMAC-SHA256-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "x-client-id:" + clientId,
                "x-key-id:" + keyId,
                "x-timestamp:" + timestampSeconds,
                "x-nonce:" + nonce,
                contentHashHex(bodyBytes));
    }

    public static byte[] rawSignature(byte[] secret,
                                       String canonical)
            throws GeneralSecurityException {
        Objects.requireNonNull(secret, "secret");
        Objects.requireNonNull(canonical, "canonical");
        if (secret.length == 0) {
            throw new IllegalArgumentException("Empty shared secret");
        }

        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    public static String signatureBase64(byte[] secret,
                                          String canonical)
            throws GeneralSecurityException {
        return Base64.getEncoder().encodeToString(
                rawSignature(secret, canonical));
    }

    public static boolean verifySignature(byte[] secret,
                                           String canonical,
                                           String suppliedBase64)
            throws GeneralSecurityException {
        if (suppliedBase64 == null
                || suppliedBase64.length() != BASE64_CHARS) {
            return false;
        }

        final byte[] suppliedTag;
        try {
            suppliedTag = Base64.getDecoder().decode(suppliedBase64);
        } catch (IllegalArgumentException invalidEncoding) {
            return false;
        }

        if (suppliedTag.length != MAC_BYTES) {
            return false;
        }

        // Contract enforces standard padded Base64, canonical representation.
        if (!Base64.getEncoder().encodeToString(suppliedTag)
                .equals(suppliedBase64)) {
            return false;
        }

        byte[] expectedTag = rawSignature(secret, canonical);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }

    private static void requireId(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,80}")) {
            throw new IllegalArgumentException(
                    "Invalid client/key ID");
        }
    }
}
```

**Security limitations of the example:**

1. `canonicalRequest` hardcodes `POST /v1/payments?merchantId=m-42` and `Content-Type`; do not use it to check requests with different path/query/body semantics. A real application must construct this from the **actually received HTTP request** at the proper boundary.
2. `verifySignature` only verifies the **HMAC bytes** for the canonical string supplied by the caller. It **does not** check timestamps, nonce replay, key rotation, or authorization.
3. The server must use the **actually received body bytes** when calling `canonicalRequest`, never accepting a client-declared digest as verified content.
4. `MessageDigest.isEqual` is used to compare tag bytes, which is better than a custom early-exit loop; malformed syntax and wrong lengths are rejected prior to this step.
5. The HMAC secret must be protected; never hardcode it in source, log it, or use the test value from section 6.

### 7.1. Verifying the test vector in Java

```java
import java.nio.charset.StandardCharsets;

byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

String digest = ContentHashHmacV1.contentHashHex(bodyBytes);
if (!digest.equals(
        "ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9")) {
    throw new AssertionError("Incorrect content hash");
}

String canonical = ContentHashHmacV1.canonicalRequest(
        bodyBytes, "client-42", "key-demo-01",
        "1795856400", "AAAAAAAAAAAAAAAAAAAAAA");

byte[] testSecret = (
        "0123456789abcdef0123456789abcdef"
).getBytes(StandardCharsets.US_ASCII);

String actualTag = ContentHashHmacV1.signatureBase64(
        testSecret, canonical);

if (!actualTag.equals(
        "GMGNFyHLvQHRH53KE9+jTILR1qc0HauQJiX06bXm1n0=")) {
    throw new AssertionError("Incorrect canonical HMAC");
}
```

This is **illustrative test-logic code**, not a complete `main` program. When integrating with JUnit, use assertions instead of manually throwing `AssertionError`. Fixtures should also store **actual canonical bytes** (or a hex dump) to catch newline/encoding bugs if the digest and HMAC differ.

## 8. Sending HTTP requests: hash the exact bytes that will be transmitted

A very common bug is:

```text
1. Serialize object to JSON A.
2. Compute SHA-256(JSON A), sign HMAC.
3. HTTP client re-serializes object to JSON B when sending.
4. Server computes SHA-256(JSON B) and rejects due to digest mismatch.
```

Even if A and B represent the same business data, they do not necessarily share the same bytes. With Java `HttpClient`, a simple approach is using **one fixed byte array** for both hashing and the body publisher:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;

byte[] bodyBytes = (
        "{\"orderId\":\"O-42\",\"amount\":250000,\"currency\":\"VND\"}"
).getBytes(StandardCharsets.UTF_8);

// secretBytes looked up from secret manager, corresponding to the chosen keyId.
String clientId = "client-42";
String keyId = "key-demo-01";
String timestamp = Long.toString(Instant.now().getEpochSecond());

byte[] nonceBytes = new byte[16];
new SecureRandom().nextBytes(nonceBytes);
String nonce = Base64.getUrlEncoder().withoutPadding()
        .encodeToString(nonceBytes);

String canonical = ContentHashHmacV1.canonicalRequest(
        bodyBytes, clientId, keyId, timestamp, nonce);
String signature = ContentHashHmacV1.signatureBase64(
        secretBytes, canonical);

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/payments?merchantId=m-42"))
        .header("Content-Type", "application/json")
        .header("X-Client-Id", clientId)
        .header("X-Key-Id", keyId)
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(HttpRequest.BodyPublishers.ofByteArray(bodyBytes))
        .build();
```

The crucial step is that `BodyPublishers.ofByteArray(bodyBytes)` uses the **exact byte array that was hashed**. Between computing the signature and sending, do not modify this array; on retries, re-sign with a fresh timestamp/nonce per policy. The example keeps `secretBytes` external because key management belongs to the secret-management layer.

Do not allow HTTP middleware to **alter JSON, append a newline, compress the body, or change the charset** after signing unless those transformations are explicitly defined in the contract.

## 9. The server must compute the content hash from the actually received body

A secure verifier should separate steps: request structure validation, size limits, reading body bytes, hashing, canonicalizing, verifying HMAC, checking replay, and then authorization.

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Enforce path, query, header, body limits]
    B --> C{Valid Content-Type and Content-Encoding absent?}
    C -- No --> X[Reject]
    C -- Yes --> D[Read body bytes at verification point]
    D --> E[Compute SHA-256 over body bytes]
    E --> F[Build canonical request from method, URI, headers, and digest]
    F --> G[Look up candidate secret by clientId/keyId]
    G --> H[Compute HMAC and compare signature]
    H --> I{Valid HMAC?}
    I -- No --> X
    I -- Yes --> J[Claim nonce via atomic operation]
    J --> K{Fresh nonce?}
    K -- No / store error --> X
    K -- Yes --> L[Set principal, check authorization]
    L --> M[Idempotency and business logic]
```

**Do not do this** when the contract signs the hash of the raw body:

```java
// WRONG: signing JSON regenerated by the server, which may differ from the original payload.
PaymentDto payment = objectMapper.readValue(bodyBytes, PaymentDto.class);
byte[] reconstructed = objectMapper.writeValueAsBytes(payment);
String hash = ContentHashHmacV1.contentHashHex(reconstructed);
```

The authentication layer must hash the `bodyBytes` received by the HTTP server. After signature verification, downstream code parses **that exact verified payload** and validates schema, types, and business constraints as usual.

### 9.1. Can a client-sent content hash header be trusted?

An API sometimes includes a custom header:

```http
X-Content-SHA256: ea646bb8b1903a83256034142a633e90ffad35b3a40bb4c5f0e8f1eb4f4f27f9
```

The header aids debugging or compatibility with a defined protocol, but the server must:

1. Independently compute the digest over the actually received body.
2. Validate the header value, if used by the contract, for **exact format and length**; compare it against the server-computed digest.
3. Build the canonical request using the **verified** digest, never trusting the header blindly.
4. If the header independently affects business processing, include it in the signing contract or bind it to the signed content hash.

Do not create two differing "sources of truth": for instance, having the verifier use `X-Content-SHA256` while downstream processes a different body, or trusting a client-declared `Content-Length` header as proof that the body is protected. **The digest must be bound to the actually received body bytes**, not merely metadata.

## 10. Content hash and streaming large bodies

For files hundreds of megabytes in size, loading the entire body into RAM just to produce SHA-256 can be unsuitable. `MessageDigest` in JCA supports **incremental hashing** via `update(...)`.

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Objects;

public final class StreamingContentHash {
    private StreamingContentHash() {}

    public static String sha256HexBounded(
            InputStream input, long maxBytes)
            throws IOException, GeneralSecurityException {
        Objects.requireNonNull(input, "input");
        if (maxBytes < 0) {
            throw new IllegalArgumentException("Negative maxBytes");
        }

        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        long total = 0;
        int n;

        // Caller owns InputStream; this method does not close input.
        while ((n = input.read(buffer)) != -1) {
            if (n == 0) {
                continue;
            }
            if (n > maxBytes - total) {
                throw new IOException("Body exceeds configured limit");
            }
            sha.update(buffer, 0, n);
            total += n;
        }
        return HexFormat.of().formatHex(sha.digest());
    }
}
```

Technical points:

- `MessageDigest` is created **locally**; state from one request cannot bleed into another request.
- `maxBytes` bounds data read **before buffering everything in memory**; the HTTP gateway/server must also enforce its own limits.
- Each chunk is hashed **in order of receipt**, not hashed separately and concatenated.
- The `InputStream` is consumed after hashing. The server must design how the business layer receives the **exact verified data**: either spooling to controlled temporary storage or processing in a properly bound pipeline.
- On the client, if the content hash must go into a **signature header before sending the request**, you usually need to hash the file in **one pass** first, then send the **same immutable byte snapshot**. If the file changes between passes, verification will fail.
- The example only computes the digest; HTTP framing, content coding, nonce recording, and secret management live outside this function.

### 10.1. Why is hashing each chunk and concatenating wrong?

```text
Correct:
  SHA-256(chunk1 || chunk2 || chunk3)

Wrong (not equivalent):
  SHA-256(chunk1) || SHA-256(chunk2) || SHA-256(chunk3)
  SHA-256(SHA-256(chunk1) || SHA-256(chunk2))
```

If the contract uses the hash of the whole body, you must feed the **same `MessageDigest`** with consecutive bytes, then call `digest()` **once** when all body bytes have been received. Content-addressable schemes or Merkle trees can be useful for other systems, but require their own protocol and cannot silently replace `SHA-256(body)`.

## 11. Content coding, transfer framing, and proxy/gateway

A content hash is only meaningful if both sides agree on the **byte extraction point**. Do not confuse **HTTP transfer framing** with **content coding**:

- With HTTP/1.1 `Transfer-Encoding: chunked`, chunk size markers are part of **transport framing**, not application JSON body bytes. Changing chunk boundaries while keeping content bytes identical **must not** change `SHA-256(content bytes)`.
- With `Content-Encoding: gzip`, message content bytes can be **compressed data**. If the client hashes compressed bytes while the gateway decompresses before the verifier reads the body, the digests will differ.
- `Content-Type`/`charset` defines body meaning when the parser interprets it. If middleware alters encoding or re-serializes the body, the content hash changes when hashing raw bytes.

The `HMAC-SHA256-V1` contract in this lesson chooses to **disallow `Content-Encoding`**, verifying raw content bytes before JSON parsing. APIs needing gzip must **define another signing version** stating whether the body hash is computed before or after content decoding, how the `Content-Encoding` header is handled, and how any payload-transforming proxy behaves.

| Scenario | Body hash in V1 | Handling |
| --- | --- | --- |
| HTTP/1.1 chunked → HTTP/2 framing, content intact | **Unchanged** | Compute over content bytes after HTTP framing |
| Gateway appends a newline to JSON | **Changes** | Do not let the gateway alter a signed body |
| Gateway reformats JSON | **Changes** | Verify before rewriting or preserve bytes |
| Proxy decompresses gzip | V1 **rejects compressed requests** | Supporting compression requires a new contract |
| HTTP client silently uses another charset | **Changes** | Serialize and send the exact UTF-8 bytes that were hashed |
| Proxy modifies signed `Content-Type` | Canonical request differs | Align and preserve signed headers |
| Body is truncated | **Changes** if hashed over received bytes | Enforce/check framing, reject incomplete requests |
| Gateway changes public URI while body stays the same | Body hash unchanged, **HMAC may change** | Verify canonical method/URI at the proper boundary |

### 11.1. Choosing the verification point

There are two common architectural approaches:

**Verify at the gateway before transformations:** the gateway sees the public method/URI, headers, and body bytes per the contract; computes the hash, verifies HMAC, and forwards the authenticated principal to the backend over a trusted channel. The backend must not trust an Internet-forged client identity header.

**Verify at the backend:** the gateway must preserve body bytes and other canonical fields or pass protected trusted metadata; the backend must know the exact bytes the client signed. Never use client-declared `X-Original-Body-Hash` or `X-Original-URI` headers as proof of the original payload.

**Cross-layer requirement:** downstream must process the **same content that was verified**. If the verifier hashes one copy and a gateway/filter mutates the body before business logic, a valid signature does not prove the executed content was the signed content.

## 12. Content hash for non-JSON body types

Not only JSON uses content hashes. The same principles apply to binary data, multipart, form-data, protobuf, and file uploads.

| Body type | SHA-256 input under raw-body contract | Risks |
| --- | --- | --- |
| `application/json` | Exact outgoing UTF-8 JSON bytes | Serializer/whitespace/property order |
| `text/plain` | Exact text bytes in agreed charset | LF vs CRLF, Unicode, charset |
| `application/octet-stream` | Binary bytes | Do not read as text or alter newlines |
| `multipart/form-data` | Entire multipart content bytes, including boundaries and part headers | Client library auto-generates boundaries or part order |
| `application/x-www-form-urlencoded` | Form-encoded bytes, not parsed `Map` | `+`/`%20`, order, and duplicate keys |
| Protobuf or CBOR | Exact serialization bytes | Non-canonical order/encoding if schema/encoder changes |

### 12.1. Multipart boundaries and uploads

Two multipart requests containing the same file can have different boundaries:

```text
Content-Type: multipart/form-data; boundary=----BOUNDARY_A
... multipart body bytes using BOUNDARY_A ...

Content-Type: multipart/form-data; boundary=----BOUNDARY_B
... multipart body bytes using BOUNDARY_B ...
```

If the contract signs **raw multipart bytes**, both the boundary and part bytes **are included in the content hash**. The client must lock down the boundary and content order before signing; the server hashes the exact received bytes. Do not parse multipart into a `Map` and rebuild a new body to hash, unless a **separate canonical multipart contract** exists.

### 12.2. Empty bodies on GET/DELETE

Some GET endpoints have no body, but you should not assume every `DELETE` or `OPTIONS` has an empty body. The contract must state whether a request body is allowed and, if so, how it is hashed. If policy forbids a body, **reject disallowed bodies** before verifying against off-contract content.

For requests that genuinely use **0 bytes**, `SHA-256(empty)` is the vector from section 5; never substitute the hash of JSON `{}` or the string `null`.

## 13. Replay, key rotation, authorization, and idempotency

### 13.1. Content hash does not prevent replay

A request with a valid body hash and valid HMAC can still be **replayed verbatim**. The attacker does not need to modify the body, so all digests and signatures still match.

Protection requires:

1. **Timestamp and nonce must be signed** in the canonical request.
2. The server checks the timestamp within an acceptable window.
3. The server verifies HMAC over the content hash it recomputed itself.
4. **Only after the signature succeeds**, the server records the nonce per principal via an **atomic insert-if-absent** operation in a shared store; reused nonces are rejected.
5. Intentional retries require a fresh timestamp/nonce/signature. For payments, an **idempotency key** stays stable for the same business intent and must be protected under the signing contract.

Identical bodies **do not mean a request is a replay**: two independent operations can send the exact same JSON. Nonces distinguish **transmission attempts**, while idempotency keys distinguish **business intent**.

### 13.2. Key rotation affects the signature, not the digest

Given the same 51-byte body sequence:

```text
SHA-256(bodyBytes) -> same contentHash

HMAC(secret_A, canonicalRequest_A) -> signature_A
HMAC(secret_B, canonicalRequest_B) -> signature_B
```

When rotating from `keyId A` to `keyId B`, the body hash **does not change** if the bytes do not change. The HMAC signature changes because the secret and key ID are bound into the canonical request. The server must select the secret **matching the client/keyId**, check validity window and revocation, and never reuse a mutable `Mac` initialized with an old key for a new request.

If the secret is compromised, an attacker can create new bodies, new digests, and new HMACs. Changing the body hash algorithm alone is no substitute for **secret revocation/rotation**.

### 13.3. Authorization is a separate step

A valid HMAC proves the sender possesses the corresponding secret and that signed bytes are intact. It **does not prove the client is authorized** to create a transaction for `merchantId=m-99` or access another tenant's data. After authentication, the server must check permissions against the principal, scope, and actual resource; the body also requires schema/business validation (`amount > 0`, valid currency, idempotency key, etc.).

## 14. Content hash test matrix

The test suite should include **expected digests from independent vectors** and compare **canonical bytes**, rather than merely having the signer invoke its own verifier.

| Test case | Input/mutation | Expectation |
| --- | --- | --- |
| 51-byte body vector | Exact JSON from section 5 | Digest hex matches vector |
| Empty body | 0-byte input | SHA-256 equals `e3b0...b855` |
| Body `{}` | Two bytes `{` and `}` | Digest **differs** from empty body |
| Trailing LF added | Append byte `0x0A` | Hash and HMAC change |
| CRLF vs LF | Change line endings in text | Hash changes |
| Single digit changed | `250000` → `250001` | Hash/HMAC change |
| Added JSON whitespace | Object semantics unchanged | Hash changes under raw-body contract |
| Reordered JSON fields | Same business data | Hash differs if bytes differ |
| Unicode escape | `é` vs `\u00e9` in JSON | Hash differs if bytes differ |
| UTF-8 vs UTF-16 | Re-encode same text | Hash differs or rejected by policy |
| Binary body | Bytes `0x00`, `0xFF`, arbitrary data | Hash exact bytes, do not convert to `String` |
| Spoofed digest header | Client alters `X-Content-SHA256` while keeping body | Server recomputes and rejects mismatched header |
| Body tampered after signing | Alter body, keep signature | HMAC mismatches |
| `Content-Encoding` gzip | Header/body uses gzip in V1 | Rejected because contract forbids coding |
| Gateway JSON rewrite | Proxy re-serializes JSON | Test detects byte difference |
| Changed transfer framing | Chunked → HTTP/2 with content intact | Hash remains unchanged |
| Streaming vs one-shot | `MessageDigest.update` by chunk vs `digest(all)` | Identical digest |
| Incomplete stream read | Stops before final byte | Hash differs; control framing and transport errors |
| Oversized body | Payload exceeds `maxBytes` | Rejected before consuming excessive resources |
| HMAC test vector | 10-line canonical + test secret | Signature equals `GMGN...` |
| Altered method/URI/header | Body hash unchanged | HMAC must reject when signed fields change |
| Out-of-window timestamp | Valid HMAC of expired request | Rejected per policy |
| Replay nonce | Resend valid request with used nonce | Replay store rejects |
| Key rotation | New secret + new key ID | Body digest unchanged, HMAC differs |
| Missing authorization | Valid HMAC, merchant outside client scope | Authorization rejects |
| Concurrency | Multiple requests with different bodies/keys | No cross-contamination of `MessageDigest`/`Mac` state |
| Multipart boundary | Same file with different boundary | Raw-body hash differs |

### 14.1. Essential Java assertions

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.junit.jupiter.api.Test;

class ContentHashHmacV1Test {
    @Test
    void emptyBodyHasKnownDigest() throws Exception {
        assertEquals(
                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                ContentHashHmacV1.contentHashHex(new byte[0]));
    }

    @Test
    void oneExtraNewlineChangesDigest() throws Exception {
        byte[] withoutLf = "{}".getBytes(StandardCharsets.UTF_8);
        byte[] withLf = "{}\n".getBytes(StandardCharsets.UTF_8);

        assertNotEquals(
                ContentHashHmacV1.contentHashHex(withoutLf),
                ContentHashHmacV1.contentHashHex(withLf));
    }

    @Test
    void incrementalAndOneShotHashAgree() throws Exception {
        byte[] all = "abc123".getBytes(StandardCharsets.UTF_8);
        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        digest.update(all, 0, 2);
        digest.update(all, 2, all.length - 2);
        byte[] incremental = digest.digest();

        assertArrayEquals(ContentHashHmacV1.sha256(all), incremental);
    }
}
```

These tests use **JUnit 5** and are illustrative only; the project needs the corresponding JUnit dependencies. To verify the full path, also test actual raw HTTP requests on the wire, proxy handling, body buffering in Spring/Servlet, and replay-store failure scenarios.

### 14.2. Path-based integration testing

```text
Java sender
  -> HTTP client/interceptors
  -> TLS / API gateway
  -> reverse proxy / HTTP server
  -> body capture + SHA-256
  -> canonical request + HMAC verifier
  -> JSON parser
  -> authorization + business handler
```

At every point that could mutate the body, you need **test fixtures** proving the bytes the verifier hashes **are the exact bytes the sender signed**. When debugging in a safe environment, you can compare `SHA-256` per hop alongside byte fixtures. Production should not log sensitive bodies or intact HMAC signatures, as that risks leaking data or enabling replay within the validity window.

## 15. Practice exercises

A payment API receives JSON over HTTPS, authenticates via HMAC-SHA-256, and uses a canonical request consisting of method, public URI, `Content-Type`, client ID, key ID, timestamp, nonce, and **SHA-256(raw body bytes)**. The API gateway may compress/decompress data, while the Java backend uses Jackson to read JSON.

Analyze:

1. If the client computes SHA-256 over JSON A, but the Java HTTP client sends JSON B because a serializer ran again, why can the signature fail?
2. Under a raw-body contract, do two JSON payloads with equivalent content but different whitespace share the same content hash?
3. What exact digest does an empty body require? Does that digest equal SHA-256 of `{}`?
4. Is an `X-Content-SHA256` header enough to authenticate the client? Which step must the server perform itself?
5. If the gateway decompresses the body before the verifier checks HMAC, what must the two sides agree on? Under this lesson's V1, how should it be handled?
6. Why is `SHA-256(chunk1) || SHA-256(chunk2)` not equivalent to `SHA-256(chunk1 || chunk2)`?
7. When uploading a large file, how do you compute the digest without loading the whole file into the heap? How do you ensure the file does not change between hashing and sending?
8. Does replacing the HMAC signature with a client-sent body hash still prove possession of the secret?
9. Why must timestamp and nonce be in the canonical request? Does the content hash itself prevent replay?
10. With the same body bytes but switching to a new key ID/secret, which part stays the same and which part changes?
11. The HMAC is valid, yet the client wants to create a transaction for a merchant it does not own; at which layer must the server decide?
12. During debugging, if the client and server get different SHA-256(body) values, what should you check before suspecting the HMAC library?

**Answer hints:** (1) Because A and B differ in bytes; (2) no; (3) `e3b0...b855`, different from `{}`; (4) no, the server hashes raw bytes itself and verifies HMAC; (5) agree on the content-coding boundary, V1 rejects gzip; (6) hash construction differs; (7) use incremental `MessageDigest.update` and an immutable snapshot; (8) no; (9) prevents tampering with timestamp/nonce and requires an atomic nonce store, hashing does not prevent replay; (10) body digest stays the same, HMAC changes per secret/keyId; (11) authorization; (12) raw body bytes, newlines, charset, middleware, compression/decompression, gateway, `Content-Type`, then canonical headers.

## 16. Summary

**A content hash is how HTTP content bytes are accurately bound into an HMAC-protected canonical request.** Under the sample contract, both client and server compute **SHA-256 over raw body bytes**, encode it as **64 lowercase hex characters**, and place that value into the canonical string in a defined order. HMAC uses the secret to sign **the entire canonical request**, not just the digest.

Practical security depends on byte boundaries: the sender must **hash the exact data it will send**, the verifier must **hash the exact data it receives**, and proxies/gateways must not alter the body or signed fields. SHA-256 does not replace HMAC; HMAC does not replace replay-preventing timestamp/nonce, key rotation, authorization, business validation, and idempotency. A suite of **golden test vectors + streaming tests + e2e gateway tests** is essential to catch these bugs early before production deployment.
