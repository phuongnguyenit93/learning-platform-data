# Body streaming in HMAC request authentication

## 1. Problem: signing an HTTP body that cannot fit entirely in RAM

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to compute HMAC over a **canonical request**. The canonical request may include the HTTP method, raw URI/query, signed headers, timestamp, nonce, and **digest of the HTTP body**. Only after verifying the signature and preventing replay does the server establish a principal to enforce **authorization** over actions, tenants, and actual resources.

For JSON requests of a few kilobytes, developers typically read the entire body into a `byte[]` and call `MessageDigest.digest(body)`. However, document uploads, attached webhooks, or batch ingestion payloads can be tens or hundreds of megabytes. Reading the entire payload into RAM creates heap/GC pressure, increases overload risk, and opens resource-exhaustion attack vectors. **Body streaming** addresses **processing body bytes chunk by chunk** to compute the digest using bounded memory.

Example of a client sending:

```http
POST /v1/uploads?kind=invoice HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
X-HMAC-Key-Id: partner-17:v5
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-full-hmac-tag>

<binary-body>
```

The header signature is computed from a canonical request containing the hash of the **entire body**. The server must read until the end of the body, compute the digest itself, and only then have sufficient data to verify HMAC. While data is still streaming in, **received chunks are not yet finally authenticated**.

> **Core point:** Streaming enables **computing a hash incrementally**, yet **does not make individual chunks trustworthy before the full-request signature matches**. With HMAC over a full-body digest, never execute side effects, authorize on unverified data, or pass unauthenticated data to systems with irreversible effects.

The **"Body streaming"** lesson in the **"Body canonicalization"** chapter focuses on the signed byte boundary, incremental digest calculation, single-pass body handling, resource limits, verification prior to business usage, and errors when proxies/gateways alter content. It uses Java 17+ to illustrate two layers: **stream capture/hashing** and **building/verifying HMAC from body metadata**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **HTTP framing**, **`Content-Encoding`**, **raw body bytes at the signing point**, **body digest**, and **HMAC request signature**.
2. Compute SHA-256 of a body across multiple chunks while yielding the exact digest of hashing one contiguous `byte[]`.
3. Design **safe spooling** into controlled temporary storage so downstream reads **the exact bytes that were hashed**.
4. Enforce size, duration, rate, concurrency, disk quota, and disconnect/cancellation handling.
5. Explain why timestamp/nonce must be HMAC-protected and why replay checking only completes after HMAC succeeds.
6. Test HTTP/1.1 chunked, HTTP/2, gzip, multipart, UTF-8 JSON, and proxy faults.
7. Separate HMAC authentication from authorization and business idempotency.

## 2. Which byte layer is the signed "body"?

Simply saying "sign the body" is not specific enough. You must specify **which byte sequence** produces the digest. In transit, a request may traverse TLS, HTTP framing, content coding, gateway rewrites, middleware filters, and business parsers.

```mermaid
flowchart TD
    A[Client builds application body bytes] --> B[SHA-256 digest of contracted bytes]
    B --> C[HMAC over canonical request containing body digest]
    A --> D[HTTP transport: TLS, framing, HTTP/2 frames]
    D --> E[Ingress strips HTTP framing]
    E --> F{Any content transformation?}
    F -- No --> G[Stream body bytes to hasher + spool]
    F -- Yes --> H[Require explicit byte contract or reject]
    G --> I[EOF: final SHA-256 digest and size]
    I --> J[Reconstruct canonical bytes / verify HMAC]
    J --> K{Valid MAC and replay check?}
    K -- No --> X[Reject + delete temp data]
    K -- Yes --> L[Authorization and business checks]
    L --> M[Consume spooled file / process data]
```

### 2.1 HTTP framing differs from content bytes

- **HTTP/1.1 `Transfer-Encoding: chunked`** describes how the body is framed on the wire. Chunk size lines, `CRLF`, and terminating markers **are not part of the application body data** that a standard HTTP adapter returns after parsing framing.
- **HTTP/2** uses DATA frames and protocol streams. DATA frame boundaries **must not affect the body digest** once the handler obtains the exact same sequence of application bytes.
- **`Content-Length`** is framing metadata (when present); it is not the sole source of truth for how many bytes will arrive. Chunked transfer or HTTP/2 may lack an HTTP/1.1-style `Content-Length`. You must count **actually read bytes**.
- **`Content-Encoding: gzip`** transforms **representation bytes**, not HTTP transfer framing. Depending on the framework, the stream may hold original gzip data or decompressed data. If both sides hash different representations, MAC fails.

**Illustrative contract in this lesson:** sign **application body bytes after HTTP framing is stripped**, yet **before any `Content-Encoding` decoding**. To avoid ambiguity, the sample version requires **the `Content-Encoding` header to be completely absent**—even `Content-Encoding: identity`—and rejects `gzip`, `br`, or other encodings. To support compression, explicitly extend the contract: hash before or after decompression, processing order, compressed/decompressed size caps, and relevant signed headers.

### 2.2 "Raw body bytes" does not mean serialized JSON

Consider these bodies:

```json
{"amount":100,"currency":"VND"}
```

and:

```json
{ "currency": "VND", "amount": 100 }
```

Two documents can represent the same JSON fields, yet have **different UTF-8 bytes** (whitespace, key order), so `SHA256(rawBodyBytes)` differs. Likewise:

- `\n` and `\r\n` have different bytes.
- Direct UTF-8 text differs from JSON `\u....` escapes even when a parser yields the same string value.
- Unicode NFC/NFD JSON can differ in bytes despite looking nearly identical.
- A body regenerated by a serializer after parsing usually **does not preserve the bytes** the client signed.

For **raw-byte signing**, read bytes before parsing and **never reformat the body to compute the hash**. If you genuinely want to sign semantic JSON rather than original bytes, adopt a versioned **JSON canonicalization scheme** with its own test vectors, never calling `ObjectMapper.writeValueAsBytes` on both sides and treating it as a cryptographic standard.

### 2.3 Hashing the whole body differs from hashing each chunk and concatenating

Given an ASCII body of three bytes `abc` received in two chunks `a` and `bc`:

```text
Correct approach:
  digest.update("a")
  digest.update("bc")
  final = digest.digest()
  => SHA256("abc")

Wrong approaches if protocol requires SHA256(rawBodyBytes):
  SHA256("a") || SHA256("bc")
  SHA256(SHA256("a") || SHA256("bc"))
  SHA256("a") || SHA256("b") || SHA256("c")
```

`MessageDigest.update(...)` consumes chunks **in exact byte order** and maintains hash state. Chunk boundaries are a transport/read detail and **must not affect the outcome**. Call `digest()` **once when EOF is confirmed**. If you want a **chunk-level signing** protocol, that is a separate design requiring chunk ordering, indices, chaining, total length, and dedicated commit rules.

## 3. Two distinct problems: hashing while streaming and preserving the body for business logic

### 3.1 Digest computation needs no full-body buffering

With hashes like SHA-256, you do not need to keep all bytes in RAM. On each read:

```text
while chunk = input.read():
    enforce_byte_limit(chunk.length)
    sha256.update(chunk)
digest = sha256.digest()    // only at EOF
```

Memory for `MessageDigest` and the read buffer stays at a few kilobytes, independent of total upload size. Yet the request cannot be treated as authenticated until **the signature over the canonical string containing that digest matches**.

### 3.2 Why is temporary spooling usually needed?

If a filter or middleware already read the input stream to compute the digest, the controller **cannot assume it can re-read from the HTTP input stream**. The body may be single-read. There are three design approaches:

| Strategy | When suitable | Risks to manage |
| --- | --- | --- |
| Small bounded **memory buffer** | Small JSON/bodies with strict size bounds | Heap/GC pressure, multiplied memory under concurrency; unsuitable for large uploads. |
| **Spool to temp file/storage** while streaming | Large uploads needing HMAC verification **before** business execution | Disk quota, file permissions, cleanup, encryption, backpressure, I/O errors. |
| **Isolated staging storage** | Large object uploads written temporarily in an `UNVERIFIED` state | Must block reads/public access/job triggers before verify; delete staging on failure and ensure object immutability. |

The common, easy-to-reason-about pattern here is **hash while writing to a spool**, then **open the spool for business processing only after HMAC, timestamp, and nonce succeed**. Downstream must read the exact spool that was hashed, never reading another copy and assuming equivalence.

### 3.3 Never "stream straight into the DB" before verifying

A flawed design:

```text
Client -> request stream -> parse -> write DB/initiate transfer
                             |
                             +-> SHA256(body) -> verify HMAC at EOF
```

If HMAC fails, the system has already caused side effects. Rollback only helps for transactions strictly contained within rollbackable scopes; you cannot assume emails, queues, external HTTP calls, public objects, payments, or CDC streams can be undone.

Safe design for **full-body HMAC**:

```text
Client -> stream -> limits + SHA256 + isolated spool
                              |
                              +-> EOF + verify HMAC + reserve nonce
                                                  |
                                                  +-> principal/authorization
                                                                  |
                                                                  +-> consume spool for processing
```

Never push an unverified body into downstream services with side effects—even "temporary processing"—unless there is a staging mechanism provably **unobservable/uncommitted** until verified, backed by design and tests. If processing chunks **during upload** is required, consider a dedicated signed streaming/chunked protocol instead of assuming a trailing full-request HMAC protects each chunk immediately.

## 4. `BODY-STREAM-V1` contract: binding the digest into HMAC

We define a sample protocol named `HMAC-REQUEST/BODY-STREAM-V1`. This is a **pedagogical contract** illustrating streaming, not a universal default HMAC standard.

### 4.1 Illustrative HTTP request

```http
POST /v1/uploads?kind=invoice HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
X-HMAC-Key-Id: partner-17:v5
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-hmac-sha256-full-tag>

abc
```

In this easy-to-check example, the **actual body is the exact three ASCII bytes `61 62 63`** (`abc`), **excluding any newline** after `c`. Line breaks inside code blocks are for display only; if a real request has a trailing `\n` in the body, the digest differs. Timestamp values are illustrative data and must be replaced with the current time when running.

### 4.2 Signed components

| Component | `BODY-STREAM-V1` rule |
| --- | --- |
| Method | `POST`, captured at HTTP ingress. |
| Request target | Raw origin-form path + raw query: `/v1/uploads?kind=invoice`; do not parse and re-serialize. |
| Audience | Fixed string `ingest-api/prod`, from key/service metadata. |
| Content-Type | Single `Content-Type` header, exact canonical value `application/octet-stream`. |
| Content-Encoding | `Content-Encoding` header must be **absent** in the sample version, even `identity`, to avoid two request representations. |
| Key ID | Single `X-HMAC-Key-Id` header included in canonical; server metadata determines secret/algorithm/version. |
| Timestamp | `X-HMAC-Timestamp`, canonical decimal Unix epoch **seconds**, covered by HMAC. |
| Nonce | `X-HMAC-Nonce`, 16 random bytes as 32 lowercase hex chars, covered by HMAC. |
| Body bytes | Bytes received by the application **after HTTP transfer framing**, prior to `Content-Encoding`/JSON transforms. |
| Body size | Total bytes **actually read** until EOF, decimal representation in canonical; do not trust `Content-Length` as sole source. |
| Body digest | **SHA-256(rawBodyBytes)**, 64 lowercase hex characters, computed incrementally. |
| HMAC | HMAC-SHA256 over full UTF-8 canonical, full 32-byte tag. |
| HTTP signature | Standard padded Base64, 44 characters; no newlines and no tag truncation. |
| Canonical delimiter | Each line joined by `LF`, **no trailing LF**. |

**Do not directly sign `Content-Length` or individual HTTP chunk sizes** in the sample contract, because framing attributes can change across proxies while application body bytes remain unchanged. Instead, **`body-size` is counted by the server** and placed inside HMAC. Framing must still be checked by the HTTP parser to prevent `Content-Length`/`Transfer-Encoding` ambiguity or request smuggling; omitting framing from the signature does not mean framing is unimportant.

### 4.3 Exact 11-line canonical request

```text
HMAC-REQUEST/BODY-STREAM-V1
HMAC-SHA256
POST
/v1/uploads?kind=invoice
audience:ingest-api/prod
content-type:application/octet-stream
x-hmac-key-id:partner-17:v5
x-hmac-timestamp:1795838400
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
body-size:3
body-sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

`ba7816bf...15ad` is the **SHA-256 of the exact three bytes `abc`**. It **is not the MAC**; HMAC still requires the shared secret and all other lines. In this contract, body size comes from the **reader's counter** and the body hash is computed over **the same bytes**. If a client claims size 3 in a header yet sends 4 bytes, the server does not use the declared value instead of the counter; MAC mismatches when canonical differs.

Steps:

```text
rawBodyBytes       = bytes after HTTP framing
bodySize           = count(rawBodyBytes)
bodyHash           = lowercaseHex(SHA256(rawBodyBytes))
canonicalRequest   = joinWithLF(11_lines, noTrailingLF)
canonicalBytes     = UTF8(canonicalRequest)
macBytes           = HMAC_SHA256(secretBytes, canonicalBytes)
signatureHeader    = Base64StandardWithPadding(macBytes)
```

The server must **construct canonical bytes itself**, never accepting a client-sent canonical string on trust. If the body is empty, size is `0`, and the standard SHA-256 digest is:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Even with an empty body, check whether the endpoint permits empty bodies. A valid empty digest **does not automatically allow** omitting required business data.

## 5. Safe verification flow while a body is streaming

The verification process should be split into **early preflight**, **capture to EOF**, **HMAC check**, **replay check**, and **business decision**.

```mermaid
flowchart TD
    A[Receive request at trust boundary] --> B[Enforce URI/header limits, reject duplicates/bad encoding]
    B --> C[Look up key metadata / policy; preflight timestamp check]
    C --> D[Stream body in chunks, cap size/time/rate]
    D --> E[Update SHA256 and write temp spool simultaneously]
    E --> F{Complete EOF, no I/O error?}
    F -- No --> X[Delete staging, reject, no side effect]
    F -- Yes --> G[SHA256.digest + body size]
    G --> H[Build canonical bytes from real request]
    H --> I[Compute HMAC, decode and compare full tag]
    I --> J{MAC matches and key can still verify?}
    J -- No --> X
    J -- Yes --> K[Re-check timestamp at verify time]
    K --> L{Within window and clock healthy?}
    L -- No --> X
    L -- Yes --> M[Atomically reserve nonce in shared store]
    M --> N{Fresh nonce and store healthy?}
    N -- No --> X
    N -- Yes --> O[Create principal; authorize action/resource]
    O --> P{Authorized?}
    P -- No --> X
    P -- Yes --> Q[Read hashed spool; execute idempotency/side effect]
```

### 5.1 What can be checked before the body finishes?

You can **reject early** on:

- Unsupported method/route, missing required headers, duplicate signed headers, malformed signature format.
- Non-existent Key ID or key disallowed for verification per server policy (external error should not leak key existence).
- Forbidden `Content-Encoding`, off-contract `Content-Type`, declared `Content-Length` exceeding quota.
- Timestamp **clearly outside the window** per a trusted server clock.

However, client-sent header values **have not yet been HMAC-verified**; **never establish a principal or perform side effects** based merely on passing these early checks.

### 5.2 When to check timestamps on long uploads?

For streaming requests, define **when time is evaluated**:

- **Preflight check on header arrival** saves resources before upload.
- **Re-check once full body arrives and HMAC is computed** ensures the timestamp remains within the accepted window before commit.

If an upload takes 15 minutes while policy only allows 5-minute-old requests, the request may be rejected at the end even though the timestamp was valid at the start. Do not widen the window arbitrarily for one client; instead **cap total upload duration**, group endpoints with risk-assessed policies, or design a resumable/chunk-signing protocol with its own replay definition.

Never simply overwrite the client's timestamp header with server time at EOF, because that is **a client-signed value**. The server uses current time for verification and operations, without modifying client-signed content.

### 5.3 Reserve nonces after verification, not arbitrarily before upload

If granting "nonce reservation" as soon as headers arrive, an attacker can send floods of requests with forged signatures to fill up the nonce store. The standard pattern is **verify MAC first, reserve nonce after**. This requires safe spool storage while the signature's validity is still unknown; thus quotas and admission control are required to prevent fake uploads from filling disk.

If you want to reserve a nonce pre-upload to block concurrent duplicates, design a dedicated **reservation/pending** mechanism bound to key/challenge, clarifying abort, retry, and expiration behavior; never skip final HMAC verification.

## 6. Java 17+: incremental body digest and single-pass spooling

The example below uses **JDK 17**, blocking `InputStream`, and a **server-configured and controlled** staging directory. In production systems, total quotas, directory permissions, encryption-at-rest, process isolation, deadlines, and crash cleanup must be implemented at the infrastructure or wrapper layer.

### 6.1 Capturing the body with bounded buffering

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;

public final class BodyStreamCapture {
    private static final int BUFFER_BYTES = 8192;

    private BodyStreamCapture() {}

    public record CapturedBody(
            Path file,
            long size,
            String sha256Hex) implements AutoCloseable {

        @Override
        public void close() throws IOException {
            // Caller must close on reject, completion, or cancellation.
            Files.deleteIfExists(file);
        }
    }

    /**
     * source: HTTP application body bytes after the HTTP layer strips framing.
     * source is not closed here: HTTP adapter manages stream lifecycle.
     * spoolDir: private directory, outside any public document root.
     */
    public static CapturedBody capture(
            InputStream source,
            Path spoolDir,
            long maxBodyBytes) throws IOException {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(spoolDir, "spoolDir");
        if (maxBodyBytes < 0) {
            throw new IllegalArgumentException("Invalid maxBodyBytes");
        }

        final MessageDigest sha256;
        try {
            sha256 = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }

        // createTempFile picks a fresh unpredictable name; directory must be private.
        Path spoolFile =
                Files.createTempFile(spoolDir, "hmac-body-", ".tmp");
        boolean completed = false;
        long total = 0L;

        try {
            try (OutputStream out = Files.newOutputStream(
                    spoolFile, StandardOpenOption.WRITE)) {
                byte[] buffer = new byte[BUFFER_BYTES];
                while (true) {
                    int n = source.read(buffer);
                    if (n == -1) break; // Genuine EOF from HTTP adapter
                    if (n == 0) {
                        // Guard against spin if an abnormal InputStream returns 0.
                        throw new IOException("Unexpected zero-length read");
                    }

                    // Avoid overflow: total always <= maxBodyBytes.
                    if (n > maxBodyBytes - total) {
                        throw new IOException("Body exceeds configured limit");
                    }

                    out.write(buffer, 0, n);
                    sha256.update(buffer, 0, n);
                    total += n;
                }
            } // Spool close/flush must succeed before returning.

            String digestHex =
                    HexFormat.of().formatHex(sha256.digest());
            completed = true;
            return new CapturedBody(spoolFile, total, digestHex);
        } finally {
            if (!completed) {
                // Bad size, disconnect, disk error, or close:
                // never leave an unverified staging file behind.
                Files.deleteIfExists(spoolFile);
            }
        }
    }
}
```

**Technical explanation:**

1. `MessageDigest.update(buffer, 0, n)` receives the exact **`n` bytes written to spool**, in exact order of appearance; the final digest is independent of how the network split chunks.
2. `total` increments after passing the `maxBodyBytes` check; checking `n > maxBodyBytes - total` prevents integer overflow on large sums.
3. `Files.createTempFile` creates a fresh filename, curbing overwrite risks. **Insufficient for security on its own** if `spoolDir` is public, world-writable, or file read permissions are too broad; configure private directories, quotas, and proper permissions.
4. `captured.close()` handles staging cleanup; callers should use `try-with-resources` to delete the file when signature/replay/authorization fails or business processing finishes.
5. On crash/power loss, `finally` does not run. You need a stale-file sweeper based on age and request state, without deleting files currently processed by active valid requests.
6. When the body exceeds quota, the HTTP adapter/gateway must **abort/close or safely handle the remainder** per HTTP server implementation; never try to read infinitely to "drain" an attacker. The sample throws `IOException`; production APIs must map this to `413 Payload Too Large` with proper cleanup/connection policy.
7. `InputStream` is **blocking**: do not run this example directly on a Netty/WebFlux event loop. For reactive pipelines, update the digest per `DataBuffer`, spool with backpressure, and release buffers properly across their lifecycle rather than calling `collectList()` on the whole upload.

### 6.2 Regardless of how a body is split into chunks, it yields the same digest

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

MessageDigest first = MessageDigest.getInstance("SHA-256");
first.update("abc".getBytes(StandardCharsets.US_ASCII));

MessageDigest second = MessageDigest.getInstance("SHA-256");
second.update("a".getBytes(StandardCharsets.US_ASCII));
second.update("b".getBytes(StandardCharsets.US_ASCII));
second.update("c".getBytes(StandardCharsets.US_ASCII));

String whole = HexFormat.of().formatHex(first.digest());
String split = HexFormat.of().formatHex(second.digest());

String expected =
        "ba7816bf8f01cfea414140de5dae2223"
      + "b00361a396177a9cb410ff61f20015ad";
if (!expected.equals(whole) || !whole.equals(split)) {
    throw new AssertionError("SHA-256 stream split mismatch");
}
```

This is the **known SHA-256 vector for `abc`**. This test verifies only chunk-boundary invariance of the **body digest**, not HMAC or canonical URI/headers.

### 6.3 Empty bodies still need to be hashed

```java
byte[] noBody = new byte[0];
String emptyDigest = java.util.HexFormat.of().formatHex(
        java.security.MessageDigest.getInstance("SHA-256")
                .digest(noBody));

if (!emptyDigest.equals(
        "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")) {
    throw new AssertionError("Unexpected empty-body digest");
}
```

Requests without a body and requests with an empty body may both have 0 bytes and yield the same digest. If an endpoint needs to distinguish "body absent" from "zero-length body," define explicit policy at the HTTP/route layer rather than treating the SHA-256 of an empty array as proof that the request carried a valid payload.

## 7. Java 17+: placing body digest + size into the canonical request and verifying HMAC

This section processes **already-captured metadata** rather than re-reading the body to hash it. The `BODY-STREAM-V1` contract produces exactly **11 lines**, where `body-size` and `body-sha256` come from the server-computed `CapturedBody`.

### 7.1 Canonical builder and HMAC verifier

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class BodyStreamHmacV1 {
    private BodyStreamHmacV1() {}

    public static byte[] canonicalBytes(
            String method,
            String rawTarget,
            String audience,
            String contentType,
            String keyId,
            String timestamp,
            String nonce,
            BodyStreamCapture.CapturedBody body) {

        Objects.requireNonNull(body, "body");
        if (!"POST".equals(method)
                || rawTarget == null || !rawTarget.startsWith("/")
                || rawTarget.length() > 4096
                || rawTarget.chars().anyMatch(
                        c -> c < 0x21 || c > 0x7e
                             || c == '#' || c == '\\')
                || !"ingest-api/prod".equals(audience)
                || !"application/octet-stream".equals(contentType)
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._:-]{1,100}")
                || timestamp == null
                || !timestamp.matches("(0|[1-9][0-9]{0,11})")
                || nonce == null || !nonce.matches("[0-9a-f]{32}")
                || body.size() < 0
                || body.sha256Hex() == null
                || !body.sha256Hex().matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        String canonical = String.join("\n",
                "HMAC-REQUEST/BODY-STREAM-V1",
                "HMAC-SHA256",
                method,
                rawTarget,
                "audience:" + audience,
                "content-type:" + contentType,
                "x-hmac-key-id:" + keyId,
                "x-hmac-timestamp:" + timestamp,
                "x-hmac-nonce:" + nonce,
                "body-size:" + body.size(),
                "body-sha256:" + body.sha256Hex());
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    public static boolean verifyFullBase64(
            SecretKey key, byte[] canonicalBytes, String signatureText) {

        Objects.requireNonNull(key, "key");
        Objects.requireNonNull(canonicalBytes, "canonicalBytes");
        if (signatureText == null || signatureText.length() != 44) {
            return false;
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureText);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32
                || !Base64.getEncoder().encodeToString(received)
                    .equals(signatureText)) {
            // Full HMAC-SHA256: exact 32 bytes, standard padded Base64.
            return false;
        }

        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);
            expected = mac.doFinal(canonicalBytes);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC provider/key error", ex);
        }
        return MessageDigest.isEqual(expected, received);
    }
}
```

**Important:**

- `SecretKey` must be retrieved from **server-side key metadata** (secret manager/HSM or appropriate provider), never from the client. Metadata also binds `keyId → algorithm HmacSHA256, canonicalVersion BODY-STREAM-V1, audience ingest-api/prod, verification status, principal`.
- `canonicalBytes` checks only **basic string syntax**. The HTTP adapter must enforce duplicate-header rejection, valid origin-form raw URI, percent-encoding and query semantics, body encoding, and limits. If key/version mismatches, reject per policy; **never try multiple canonical formats/algorithms**.
- `verifyFullBase64` compares HMAC **after strict decoding** of standard Base64. `MessageDigest.isEqual` is better than an early-exit loop. Never send the secret to the server inside the request.
- `Content-Type` is included in canonical because it affects how downstream interprets bytes. If an endpoint signs `Content-Disposition`, `Content-Encoding`, or `Idempotency-Key`, define them in the **corresponding contract version** rather than silently ignoring security-relevant headers.

### 7.2 HTTP authentication pipeline with spooling

```java
// Pseudocode: RawRequest, KeyMetadata, and services are system abstractions,
// not built-in JDK APIs.
RawRequest request = adapter.readValidatedHeadersAndTarget(httpRequest);

if (request.hasDuplicateSecurityHeaders()
        || request.hasContentEncoding()
        || !request.contentType().equals("application/octet-stream")) {
    rejectMalformed();
    return;
}

Instant preflightNow = clock.instant();
KeyMetadata key = keyStore.lookupForVerification(
        request.keyId(), "BODY-STREAM-V1", preflightNow);
if (key == null || !key.canVerify(preflightNow)) {
    rejectUnauthenticated();
    return;
}

// Preflight timestamp is for early rejection only; DO NOT establish principal.
if (!timestampPolicy.passesPreflight(
        request.timestamp(), preflightNow)) {
    rejectUnauthenticated();
    return;
}

// spoolDirectory resides in a secure, non-public area.
// maxBytes + upload deadline + concurrency quota controlled by infrastructure.
try (BodyStreamCapture.CapturedBody body =
        BodyStreamCapture.capture(
                request.bodyStream(), spoolDirectory, maxBytes)) {

    byte[] canonical = BodyStreamHmacV1.canonicalBytes(
            request.method(), request.rawTarget(),
            "ingest-api/prod", request.contentType(),
            request.keyId(), request.timestamp(), request.nonce(), body);

    if (!BodyStreamHmacV1.verifyFullBase64(
            key.secret(), canonical, request.signatureBase64())) {
        rejectUnauthenticated();
        return;
    }

    // EOF has arrived; re-evaluate timestamp/key validity at verify time.
    Instant verifiedAt = clock.instant();
    if (!clockHealth.isHealthy()
            || !keyStore.stillAllowed(key.id(), verifiedAt)
            || !timestampPolicy.accepts(request.timestamp(), verifiedAt)) {
        rejectUnauthenticated();
        return;
    }

    // Atomic nonce reserve across shared replica store; error => fail-closed.
    if (!nonceStore.reserve(key.id(), request.nonce(), nonceTtlSeconds)) {
        rejectReplay();
        return;
    }

    AuthenticatedPrincipal principal = identity.fromVerifiedKey(key);
    if (!authorization.canUpload(
            principal, request.tenantId(), request.targetResource())) {
        rejectForbidden();
        return;
    }

    // Read exact hashed file; body was never consumed prior to this step.
    try (InputStream verifiedBody = Files.newInputStream(body.file())) {
        ingestService.ingestVerified(
                principal, verifiedBody, body.size());
    }
}  // Deletes staging file automatically even on reject/exception.
```

Non-JDK components in the pseudocode illustrate coordination only. Production must distinguish **duplicate nonces** from **nonce-store connection errors** (fail-closed, e.g., 503), map **quota-exceeded bodies** to 413, enforce **upload timeouts/disconnects**, and handle transactions/idempotency appropriately. Here `ingestVerified` **does not accept `Idempotency-Key` from the client** because `BODY-STREAM-V1` does not sign that header. If `Idempotency-Key` affects behavior, add it to a **new signed contract version** or disallow that header in sample `BODY-STREAM-V1`; never read an unsigned header to govern security-sensitive effects.

### 7.3 Byte immutability between hashing and processing is a security requirement

A spool file stores **unauthenticated** temporary bytes. Even after digest and HMAC match, if another actor can alter the file after verification and before downstream reads it, that is a **TOCTOU** (time-of-check to time-of-use) vulnerability. Therefore:

- Staging files must reside in a private directory unwritable by clients/other processes; never expose file URLs/paths externally.
- Provide only controlled handles or immutable snapshots downstream; restrict write permissions after capture.
- If transferring to object storage, bind an immutable object/version/ETag and ensure the backend reads **the exact verified object version**, not an object key that might be overwritten.
- If copying or moving files between systems, ensure transport cannot alter bytes or re-verify the digest at commit per policy.
- Delete temp files upon completion, failure, or expiration; never use a spool as permanent storage for unverified data.

## 8. Resources and DoS resistance during streaming

Streaming reduces **peak memory**, yet can increase **disk/network/socket/concurrency** pressure. An attacker without the secret can still open many connections, send large bodies slowly, and force the server to hash and spool before finally rejecting on an invalid MAC.

### 8.1 Limits that must be controlled

| Control | Purpose | Notes |
| --- | --- | --- |
| **Max body bytes** | Block oversized uploads | Count actually read bytes; `Content-Length` only helps reject early, never replacing stream counters. |
| **Max concurrent uploads** | Block excessive simultaneous spools | Semaphores/admission control per instance, tenant/key, and infrastructure cap. |
| **Total spool quota** | Prevent filling disk or staging area | Per-request/client and service-wide quotas; crash cleanup contingency. |
| **Upload deadline** | Block overly slow body trickling | Total deadline, read idle timeout, and connection termination policy. |
| **Minimum useful transfer rate** | Mitigate slowloris | Account for legitimate weak networks; avoid overly rigid thresholds for all clients. |
| **Buffer size** | Bound hashing/reading memory | 8–64 KiB is a common benchmark starting point; buffer need not equal body size. |
| **Backpressure** | Prevent producer outpacing disk/consumer | In reactive streams, request more chunks only when downstream can persist them. |
| **CPU/hash quota** | Reduce wasted hashing cost | Rate limits, admission per authenticated key where feasible; do not treat unverified `keyId` as trusted identity. |
| **Staging cleanup** | Prevent orphaned files after abort/crash | Sweep by age + safe state, never deleting active uploads. |
| **Disk error handling** | Prevent partial bodies from seeming complete | Fail-closed, delete staging, emit metrics; never use an incomplete digest. |

Bounded hashing memory does not mean **constant overall resource usage**: if many concurrent requests each spool 100 MiB, disk can still fill rapidly. Balance network, CPU, disk, and connection concurrency; monitor active staging bytes, flush rates, I/O errors, and queue depth.

### 8.2 EOF, `Content-Length`, and incomplete bodies

A body is complete only when the HTTP adapter confirms a **valid stream end per framing**. If a connection resets mid-stream or `Content-Length` has insufficient bytes, never treat a synthetic `-1` as a complete body. Framing mismatches must be caught by the HTTP server; the capture layer must rely only on **validated completion** from the adapter.

If an HTTP server could return `EOF` on a truncated request without reporting a framing error, computing a digest over the truncated portion could diverge semantically from the client's intended request. Ensure **HTTP parser/frame validation runs before and during streaming**, rather than relying solely on application-level `InputStream`.

### 8.3 Reactive streaming / WebFlux / Netty

With reactive APIs:

```text
publisher<DataBuffer>
  -> byte limit + deadline + backpressure
  -> update MessageDigest (in strict order)
  -> durable spool/capture
  -> onComplete: finalize digest -> verify HMAC -> authorization
  -> replay verified data to business logic
  -> onError/onCancel: cleanup, fail-closed
```

Do not call `collectList()` on all `DataBuffer`s to merge them into one `byte[]` when bounded-memory streaming is the goal. `DataBuffer` instances may be pooled; never retain references across async boundaries without adhering to retain/release rules. When source and spool run on different threads, preserve **byte ordering** and **never invoke `MessageDigest.update` concurrently across threads**. If fanning chunks out for parallel work, serialize the hash pipeline or adopt a dedicated chunk-signing protocol.

## 9. Proxies/gateways, compression, and special body types

### 9.1 HTTP/1.1 chunked and HTTP/2 DATA frames

A client can transmit the same `abc` bytes in multiple ways:

```text
HTTP/1.1 Content-Length: 3       -> application bytes: 61 62 63
HTTP/1.1 Transfer-Encoding: chunked
    chunks "a" + "bc"            -> application bytes: 61 62 63
HTTP/2 DATA frames "a" + "bc"     -> application bytes: 61 62 63
```

If the contract signs **application body bytes after framing**, all three yield the **same `SHA256("abc")`**. The server must not hash chunk-size lines or framing headers if the contract does not sign them. Still, HTTP proxies must guard against framing ambiguity, especially conflicting `Content-Length` and `Transfer-Encoding`; never ignore HTTP request smuggling just because HMAC is deployed.

### 9.2 `Content-Encoding: gzip` and decompression bombs

With gzip, a sender can produce **multiple distinct gzip byte streams** that decompress to the same JSON. If the client hashes gzip bytes while the gateway decompresses before the verifier, HMAC fails. If the client hashes uncompressed JSON while the backend hashes gzip bytes, HMAC also fails.

A system supporting gzip must specify:

- How `Content-Encoding` is signed or bound.
- Whether the digest applies to the **compressed representation** or **uncompressed representation**.
- Who decompresses, at which point, and whether checksum/stream corruption is checked.
- Limits on **compressed bytes, decompressed bytes, and compression ratio** to prevent decompression bombs.
- Whether downstream consumes exact contract-verified data or undergoes a controlled transform.

**`BODY-STREAM-V1` forbids `Content-Encoding`** to avoid this added semantics. Never silently enable gzip in a gateway assuming SHA-256 automatically understands post-transform bodies.

### 9.3 `multipart/form-data`

A multipart body includes **boundaries, per-part headers, and part contents**. When signing raw bodies, random boundaries and `CRLF` inside multipart contribute to the digest. Uploading the same file with a different boundary produces a different raw-body SHA-256; that is expected.

To sign parts semantically (e.g., file SHA-256 + metadata fields), create a new protocol specifying part order, duplicate fields, filename encoding, header normalization, multipart boundaries, and data integrity. Never parse multipart and re-serialize it while expecting raw-body HMAC to match.

### 9.4 JSON, XML, newlines, and charsets

- **JSON:** changing whitespace/field order/escapes alters raw body bytes. Hash before parsing.
- **XML:** namespaces, encodings, and canonical XML require a dedicated protocol if signing semantically.
- **Text:** `LF`/`CRLF` newlines and UTF-8 BOM are real bytes; never auto-normalize.
- **Charset:** `Content-Type` affects data interpretation; sign the header or lock the parser per policy.
- **Empty payload:** SHA-256 of zero bytes is a fixed digest; enforce endpoint rules on whether empty bodies are allowed.

### 9.5 Gateway verifies then forwards body

If the gateway verifies HMAC and streams into the backend:

- The gateway must **capture the full body and verify before letting the backend consume it as trusted data**, or use staging unable to commit/publish prior to verification.
- The gateway strips Internet-sent identity headers, sets an authenticated principal context, and protects the internal link (e.g., mTLS).
- The backend still enforces **authorization** on actual action/tenant/resource, never blindly trusting an arbitrary `X-Verified-Client` header.
- If the gateway verified body bytes A while the backend receives body bytes B after transformation, explicit rules must guarantee backend-executed content is equivalent or re-verified. Never let a "gateway verified" claim mask data inconsistencies.

## 10. Timestamp, nonce, key rotation, and authorization in streaming flows

### 10.1 Streaming does not prevent replay on its own

An `abc` upload with a valid digest and valid HMAC can still be replayed verbatim. The client must sign timestamp and nonce; the server must check time using a trusted clock and **atomically reserve the nonce after MAC**:

```redis
SET hmac:nonce:partner-17:v5:9fc41749ac56ccfd4589b032779f6aee 1 NX EX 630
```

`NX` guarantees a fresh nonce in shared storage, and `EX` attaches TTL atomically. With a symmetric ±300-second timestamp policy, maximum timestamp lifetime from earliest acceptance to expiration can reach **600 seconds**; `630` is merely an illustrative buffered value, and real clock skew/latency must be factored in. If the nonce store fails, **fail closed**; never let an HMAC-valid upload through just because "Redis is unreachable."

For long uploads, re-check timestamp at **body completion/verify time** per published policy. Choose nonce TTL based on acceptance windows and clock assumptions, not arbitrarily from `Content-Length` or elapsed stream duration.

### 10.2 Key rotation mid-upload

If a key is **revoked while the body is uploading**, the server must not retain verification rights merely because the key was active when headers arrived. After EOF, re-check key status at verification time before accepting. When rotating from `partner-17:v5` to `v6`, each key's metadata must bind **secret, HMAC algorithm, canonical version, audience, principal, and verification state**.

Never brute-force old keys/algorithms/canonical formats when HMAC fails. `keyId` only looks up an **authorized record**, not a client-chosen algorithm selector. Production secrets should be randomly generated with sufficient entropy and protected in a secret manager/KMS/HSM; never read from body or URL.

### 10.3 Authentication does not equal authorization

Client `partner-17` knowing its own secret can produce a **valid HMAC** for a new upload targeting another tenant. The system must separate:

- **Authentication:** valid HMAC, active key, valid canonical method/URI/headers/body, timestamp within window, fresh nonce.
- **Authorization:** is principal `partner-17` permitted to upload this document type to the **specific tenant and resource**? Are quotas, account status, and data policies satisfied?
- **Business idempotency:** if the client retries an upload intent with a new nonce, two objects could be created; an idempotency key per principal/operation/payload and proper commit rules are needed.

In sample `BODY-STREAM-V1`, if `Idempotency-Key` should alter business outcomes, include that header in a **signed contract or equivalent server-side binding**; never let an unsigned header bypass checks or return another request's result.

## 11. Body streaming test matrix

Test across three layers: **chunked hashing**, **canonical/HMAC bytes**, and **integration through proxy/gateway → verifier → spool → authorization → downstream**. Use non-sensitive test secrets, fixed clocks, simulated I/O errors, and an atomic nonce store.

| Case | Scenario | Expectation |
| --- | --- | --- |
| B01 | Exact body `abc` in one `update`. | SHA-256 is `ba7816bf...15ad`. |
| B02 | Same `abc` split into `a` + `bc`. | Digest matches B01, independent of chunk boundaries. |
| B03 | Same body split byte-by-byte `a`, `b`, `c`. | Digest matches B01. |
| B04 | Empty 0-byte body. | Digest `e3b0c442...b855`, `body-size:0`; endpoint policy decides whether allowed. |
| B05 | Body `abc\n` instead of `abc`. | Digest differs; do not trim newline. |
| B06 | Semantically equal JSON with changed whitespace/field order. | Raw digest and HMAC differ when body is signed. |
| B07 | Body with Vietnamese UTF-8 and/or `0x00` bytes. | Hash exact bytes; no automatic `String` conversion. |
| B08 | Body exceeds limit after multiple chunks. | Reject/413, delete spool, no business execution. |
| B09 | `Content-Length` declares small size yet actual bytes exceed limit. | Stream counter still blocks; framing adapter rejects conflict. |
| B10 | HTTP/1.1 chunked with application bytes `abc`. | Hash only decoded application bytes; digest matches B01. |
| B11 | HTTP/2 DATA frames with different fragmentation. | Digest matches B01 for identical application bytes. |
| B12 | Gateway auto-decompresses gzip while client signed compressed bytes. | Reject/mismatch; `BODY-STREAM-V1` forbids `Content-Encoding`. |
| B13 | Client sends `Content-Encoding: gzip` even with same raw body. | Reject before business logic per contract. |
| B14 | Multipart body with same file yet different boundary. | Raw-body digest differs; do not re-serialize before hashing. |
| B15 | Body stream disconnected before framing completes. | Incomplete request; do not pass final verification as valid; clean up. |
| B16 | Disk spool full or `OutputStream.close` fails. | Fail-closed, delete staging if possible, never use partial digest. |
| B17 | Client holds connection open sending very slowly. | Read timeout/deadline, quota, and cleanup activate. |
| B18 | 100 concurrent uploads exceeding staging quota. | Admission/backpressure caps resources; no OOM/disk exhaustion. |
| B19 | Base64 signature decodes cleanly yet tag is only 16 bytes. | Reject because full HMAC-SHA256 must be 32 bytes. |
| B20 | Valid body digest yet HMAC used wrong secret. | Signature fails; no publish/DB write. |
| B21 | Modify 1 spool byte before business read, after HMAC passes. | Test detects TOCTOU; design enforces byte immutability. |
| B22 | Key revoked mid-stream. | Recheck at EOF; authentication fails. |
| B23 | Timestamp valid at start, expired at EOF. | Handle per policy: demo rechecks → rejects before side effect. |
| B24 | Used nonce with valid MAC and body. | Replay rejected after HMAC, never reaching business logic. |
| B25 | Two replicas reserve same nonce simultaneously. | Only one atomic reservation succeeds. |
| B26 | Nonce store error or verifier clock out of sync. | Fail-closed with metrics/alerts. |
| B27 | Raw URI/query or signed header rewritten by proxy. | HMAC mismatch or ingress reject; no canonicalization fallback. |
| B28 | Client signs `abc` yet sends `abcd`. | `body-size`/digest differ, MAC fails. |
| B29 | Gateway verifies body A while backend processes bytes B. | Unacceptable inconsistency; enforce staging/verified version. |
| B30 | Valid HMAC/nonce yet principal uploads to unauthorized tenant. | Authentication passes, authorization denies. |
| B31 | Two fresh requests with same intent, distinct nonces. | Business idempotency prevents duplicate object/side effect. |
| B32 | Java client and Go/Node server share body vector. | Body length, digest, canonical bytes, raw HMAC tag, and Base64 match. |
| B33 | Source read throws I/O error or cancels mid-body. | Do not treat partial body as valid EOF; clean up and reject. |
| B34 | Orphaned spool file left after process crash. | Controlled stale-artifact cleanup; never deletes active files. |
| B35 | Out-of-order bytes from unsynchronized parallel hashing. | Test detects digest mismatch; pipeline serializes updates in order. |
| B36 | HTTP request smuggling from conflicting framing. | Ingress rejects before application hashes; no route/resource ambiguity. |

### 11.1 Minimum golden vector

A golden vector set should contain **exact bytes**, not merely descriptive JSON:

- HTTP method and **raw origin-form request target** at the signing point.
- Signed headers/canonical values, key ID, timestamp, nonce, audience, and canonical version.
- **Raw body bytes** (`abc` without newline), exact byte count, and full SHA-256 digest.
- **11-line canonical request text**, UTF-8 bytes and LF delimiters, no trailing newline.
- **Test-only** shared secret, HMAC algorithm, expected **32 raw MAC bytes**, and 44-character standard Base64.
- Scenarios varying chunk boundaries, `Content-Length`/chunked, HTTP/2, gateway transforms, incomplete bodies, and failure cleanup.

Never test only "client signs then server verifies" using the same function. Two independent implementations could share a bug (such as newline normalization) and still pass round-trip tests. Cross-check golden vectors across at least two independent implementations.

## 12. Monitoring, incident response, and operational choices

A streaming HMAC verifier needs metrics for both **security** and **resources**.

| Metric / signal | Explanation |
| --- | --- |
| `body_bytes_read_total`, `body_size_rejected` | Volume and count of quota-exceeded rejections. |
| `body_stream_duration`, `body_read_timeout` | Upload duration and slowloris indicators. |
| `staging_bytes_in_use`, `staging_files_active` | Disk consumption, predicting quota exhaustion. |
| `staging_io_error`, `staging_cleanup_error` | Spool write/close/delete failures; alertable. |
| `body_digest_mismatch` or `hmac_invalid_signature` | Canonical body/header/key errors; precise internal classification. |
| `body_content_encoding_rejected` | Client/gateway used off-contract compression. |
| `timestamp_out_of_window`, `nonce_replay` | Replay-protection state; may spike on overly long uploads. |
| `clock_health_error`, `nonce_store_error` | Untrusted replay infrastructure; fail-closed. |
| `upload_authorization_denied` | Valid principal lacking resource/action permission. |

**Never log** shared secrets, full signatures, sensitive raw bodies, or full URLs/queries containing tokens. You may log correlation ID, controlled key ID/version, received byte count, capture duration, content-encoding type, verify point, and internal error codes. Body digests can also fingerprint sensitive data; log digests only when permitted by data policy.

### When many uploads hit "signature mismatch"

1. Identify the **byte-hashing points** on client/gateway/backend; compare identical byte fixtures, not re-parsed JSON.
2. Inspect `Content-Encoding`, request body transforms, multipart boundaries, and newlines/charset.
3. Check `SHA256(body)` digest, `body-size`, and canonical text **before** suspecting the HMAC algorithm/secret.
4. Inspect HTTP/1.1 chunked / HTTP/2 framing translation, `Content-Length` mismatches, and timeouts.
5. Inspect clock, key status/rotation, nonce TTL, and expected canonical version.
6. Never downgrade algorithms or try "normalized body variants" to make requests pass; fix discrepancies at the contract/verify boundary.

## 13. Case study: large upload with signature checked only at the end

**Problem:** A partner sends a 120 MiB PDF to `POST /v1/uploads`. The server uses HMAC-SHA256 over a canonical string containing the body's SHA-256. To save time, the team streams the body directly through a document parser, registers a public object, and publishes a queue message **while the stream is still flowing**. At EOF, HMAC mismatches because the gateway decompressed `Content-Encoding: gzip` while the client signed gzip bytes. The server returns `401`, yet the public object and queue message have already been created. Occasionally a valid request also fails because the timestamp expires mid-upload.

**Requirement:** Identify the design flaws and propose an appropriate architecture.

**Analysis:**

1. **The primary flaw is not in HMAC-SHA256**, but in **executing side effects before verifying the full body**. A full-body signature does not authenticate individual chunks as they arrive.
2. **Second flaw:** client and server hashed **two different representations** (gzip bytes vs decompressed bytes). `BODY-STREAM-V1` must reject `Content-Encoding` or specify a version with fixed compression semantics and decompression limits.
3. **Redesign:** ingress enforces HTTP framing/headers/quotas; the server **stream-hashes + spools in isolation**, confirms EOF, computes digest/size, builds the canonical request, and verifies HMAC. Check timestamp/key validity, atomically reserve nonce, create principal, authorize, and only then commit the object and queue/outbox.
4. **Long uploads:** set clear deadlines; re-evaluate timestamp policy at EOF. If large files routinely outlast the acceptance window, either use a risk-assessed longer-window endpoint policy or a **resumable/chunk-signing protocol** with its own state machine and anti-replay, rather than adjusting the client's timestamp while the server hashes.
5. **Protect spool:** private storage, quotas, cleanup including aborts/crashes, never expose objects pre-verification, and prevent other processes from modifying files after hashing.
6. **Testing:** vary chunk boundaries; gzip transforms; kill connection at 50%; full disk; duplicate nonce across two replicas; key revocation mid-upload; expired timestamp; principal uploading to another tenant; two retries with the same idempotency key. Assert **zero public object/queue effects** when any auth/authz step fails.

### Self-check questions

1. Why does calling `MessageDigest.update` per chunk still compute the SHA-256 of the **entire body**?
2. Why does `SHA256(chunk1)||SHA256(chunk2)` differ from SHA-256 of the concatenated body?
3. How do HTTP chunked framing and HTTP `Content-Encoding` differ?
4. If the client signs a gzip body while the server hashes the decompressed body, what happens?
5. Why can you not run business logic before EOF and full HMAC verification?
6. If a filter already consumed the body `InputStream`, can the controller re-read it without buffering/spooling?
7. Why must you bound actually read bytes instead of trusting `Content-Length`?
8. With a 10-minute upload and a ±5-minute timestamp policy, how should timestamp evaluation timing be specified?
9. When a request disconnects, how must staging files and partial digests be handled?
10. Why does a spool file require immutability after verification to prevent TOCTOU?
11. Can an `Idempotency-Key` header be taken unsigned from the client and allowed to bypass nonces?
12. What does a valid HMAC prove? Why is tenant/resource authorization still required?
13. When a gateway verifies HMAC before the backend, how must data and principal be protected across the link?
14. Which data must appear in a golden vector so Java and Node verify streaming bodies identically?

**Remember:** **Body streaming** lets you compute **`SHA-256(raw body bytes)`** chunk by chunk without holding the entire request in RAM. Yet with **HMAC over a full-body digest**, a request is authenticated only once **valid EOF + complete digest/size + valid HMAC + valid timestamp/nonce** all hold. Spool in isolation, enforce resource limits, guard hashed bytes against TOCTOU, test proxies/gateways and compression, manage key rotation, and enforce **authorization and idempotency** before executing side effects.
