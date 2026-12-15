# Binary body in HMAC request authentication

## Learning objectives

In the **Body canonicalization** chapter, a *binary body* is HTTP request content handled as **a sequence of bytes** rather than JSON text, XML, or character strings. Examples: a client uploading a PNG image, PDF document, ZIP archive, video, or an `application/octet-stream` blob. To authenticate HTTP requests with HMAC, the server must protect **the exact body bytes defined by the signing contract**. Changing, adding, dropping, or re-decoding even a single byte can cause the signature to mismatch.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, focusing on designing HMAC request authentication with a **shared secret** and a **canonical request** containing method, URI, headers, or body; verifying signatures, preventing replay via timestamp/nonce, key rotation, proxy/gateway testing, and separating **authentication** from **authorization**.

After this lesson, you will be able to:

- Explain what a binary body is, distinguishing **raw payload bytes**, HTTP transfer framing, `Content-Encoding`, `Content-Type`, and post-processed data.
- Choose a signing contract based on **SHA-256 of exact body bytes** and compute HMAC-SHA256 over the canonical request.
- Avoid errors from passing a binary body through `String`/UTF-8, parsers, serializers, unnecessary Base64, or byte-altering middleware.
- Build a self-contained Java 17 example with `0x00`, `0x80`, and `0xFF` bytes, demonstrating valid MACs and MAC failures when the body changes.
- Design **streaming** verification for large bodies with size limits and no business execution before verification completes.
- Test compression, chunked transfer, multipart, proxies/gateways, replay, key rotation, and resource authorization.

## 1. What is a binary body?

An HTTP request can carry an arbitrary sequence of bytes in its **content** (commonly called the request body). Bytes in the payload **do not have to be valid Unicode characters** and may include zero bytes `0x00` or bytes that are invalid in UTF-8.

Example client upload:

```http
PUT /v1/files/file-123/content?tenant=merchant-42 HTTP/1.1
Host: media.example.test
Content-Type: application/octet-stream
X-Client-Id: uploader-service-prod
X-Key-Id: key-2026-11
X-Timestamp: <epoch-seconds>
X-Nonce: <nonce>
X-Content-SHA256: <base64url-sha256-of-body>
X-Signature: <base64url-hmac-sha256>

<binary payload bytes>
```

The body may contain bytes such as (shown in hex):

```text
00 01 7F 80 FF 0D 0A 00 2A
```

The hex sequence is only a **way to display bytes** in documentation; the data sent over HTTP does not literally contain `"0"`, `"0"`, spaces, or a hex string. Likewise, `Content-Type: application/octet-stream` describes the content type, but **does not turn bytes into a text string**.

### 1.1. Do not convert a binary body to a `String` before signing

Wrong approach:

```java
String text = new String(rawBody, java.nio.charset.StandardCharsets.UTF_8);
byte[] reconstructed =
        text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

For a binary body containing `0xFF` or an invalid UTF-8 sequence, the default Java decoder can replace invalid bytes with a **replacement character**. When re-encoded, the byte sequence no longer matches the original. For HMAC, this means:

```text
SHA-256(originalBytes) != SHA-256(reconstructedBytes)  (commonly)
HMAC(canonicalOriginal) != HMAC(canonicalReconstructed)
```

Regardless of whether the file is an image, PDF, ZIP, or encrypted data: **hash the `byte[]` or byte stream directly**. Only use text decoding if the contract *genuinely* chooses to sign normalized text; that is a different problem.

### 1.2. Commonly confused representations

| Data | Example | Is it the signed body bytes? |
| --- | --- | --- |
| Original payload | `00 01 FF 80` | **Yes**, if the contract signs the exact payload bytes. |
| Displayed hex string | `"0001ff80"` | **No**, unless the actual HTTP body is that ASCII string. |
| Base64 string | `"AAH/gA=="` | **No**, if the actual sent HTTP body is the 4 raw bytes. |
| UTF-8 decoded from binary | `new String(body, UTF_8)` | Does not preserve arbitrary bytes. |
| JSON wrapping file data | `{"data":"AAH/gA=="}` | A different JSON body; must hash **those exact JSON bytes** if that is the real HTTP payload. |
| SHA-256 body digest | 32 hash bytes | A **cryptographic representative** of the body, not the raw body. |
| HMAC request signature | 32-byte MAC via HMAC-SHA256 | Protects the canonical request, including the chosen body digest. |

**Base64 is not security encryption.** It only encodes bytes as characters. Whether the body is sent raw or as Base64 inside JSON must be a protocol decision, never swapped arbitrarily while expecting the signature to remain unchanged.

## 2. Defining which byte layer is signed

Along the path from client to server, an HTTP body passes through several layers. The contract must define the **exact byte extraction boundary**:

```text
File bytes from client application
            |
            v
[HTTP content bytes to sign]  <-- binary-v1 signing point
            |
            v
[HTTP transfer framing: Content-Length/chunked/HTTP2 DATA frames]
            |
            v
[TLS + network + gateway]
            |
            v
[HTTP parser strips transfer framing]
            |
            v
[Actually received content bytes]  <-- binary-v1 hash/verify point
            |
            v
[Content decoding/decompression if contract permits]
            |
            v
[Parser/virus scan/storage/business processing]
```

In this lesson's illustrative contract, the body to hash is the **HTTP content bytes after the HTTP layer processes transfer framing**, but **before middleware transforms content**. To keep rules simple, the sample API accepts only absent or `identity` `Content-Encoding`. Another contract may sign compressed bytes or decompressed bytes, but must clearly state that client and server use the **same bytes**.

### 2.1. HTTP transfer framing is not the payload

HTTP/1.1 can transmit data using `Content-Length` or `Transfer-Encoding: chunked`. When chunked, chunk sizes, separating CRLF characters, and the terminating marker are **framing**; those bytes are not in the body payload that an ordinary HTTP application receives after decoding transfer framing.

For example, a payload of exactly 5 bytes:

```text
48 45 4C 4C 4F       # "HELLO" (5 bytes)
```

HTTP/1.1 may transmit it via chunked encoding:

```http
5
HELLO
0

```

The characters representing chunk length and chunk boundaries **must not enter `SHA-256(payload)`** under this contract. Two requests with different chunk boundaries yet **the same 5 content bytes** must have identical body digests. Never substitute raw TCP bytes, TLS records, or `Content-Length` for body bytes.

**Framing security:** Requests with conflicting `Content-Length` and `Transfer-Encoding`, duplicate headers, or malformed chunk syntax can cause frontend/backend disagreement on request boundaries. Edges and HTTP servers must enforce safe parsing rules and reject ambiguity; application HMAC **cannot fix HTTP-layer request smuggling**.

### 2.2. `Content-Encoding` is a content transform, not transfer framing

`Content-Encoding: gzip` describes content compressed at the representation level. If the client signs **compressed bytes** while the gateway decompresses before the verifier hashes, SHA-256 will differ.

| Scenario | Body bytes seen by verifier | Consequence |
| --- | --- | --- |
| No `Content-Encoding` | Payload bytes as signed by client | Verifies normally if no other transform occurs. |
| `Content-Encoding: identity` | Unmodified payload bytes | Permitted by this lesson's contract. |
| `Content-Encoding: gzip`, verifier receives compressed bytes | Can sign compressed bytes if contract supports this mode | **Not accepted by current `binary-v1` contract**. |
| Gateway decompresses gzip before verification | Bytes differ from compressed bytes signed by client | MAC mismatch when signing compressed bytes. |
| Middleware converts image/metadata or normalizes data | Bytes differ | MAC mismatch or risk of executing unprotected data. |

For real APIs requiring compressed uploads, pick *one* different contract: either sign compressed bytes and decompress only after verification, or sign decompressed bytes and explicitly specify decompression, decompressed size limits, processing order, and signature scope. Test vectors are required.

### 2.3. `Content-Type` describes format; it does not auto-normalize bytes

Media types like `application/octet-stream`, `application/pdf`, `image/png`, or `application/zip` tell the application how to **interpret** the payload. They do not require transforming the file before hashing.

For example, the same byte sequence with two different `Content-Type` headers may invoke two different handlers/validators. Therefore, if `Content-Type` affects how data is parsed/stored, sign the **contract-canonicalized value** or accept only a single explicit `Content-Type`.

In this practical contract, `Content-Type` must be **exact** `application/octet-stream` (after the HTTP parser strips OWS per policy). The client must not append `charset=UTF-8`; the server must not alter `Content-Type` after verification. Never treat `Content-Type` as proof of a safe file: the server still needs format/content checks, malware scanning, and storage policies at the business layer when required.

### 2.4. Absent body versus 0-byte body

For APIs, distinguish the **semantics** of "no content provided" and "empty content" when required by the business contract. For byte hashing:

```text
SHA256(byte[0]) =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

Base64URL_NoPadding(SHA256(byte[0])) =
47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU
```

The `binary-v1` contract allows a body to **be empty** and uses that exact hash; the application must check whether an empty upload is permitted. If an API must distinguish "no body" from "empty body" as two business states, the contract needs a **presence-indicator field** outside the body hash; a digest of 0 bytes cannot distinguish them alone.

## 3. Security goals of body canonicalization

### 3.1. Byte-for-byte determinism

Client and server given the **same byte sequence**, same hash algorithm, and same digest format must produce identical results across all standards-compliant JDKs/providers. Never let default charsets, line endings, or serializers determine the bytes to sign.

For example:

```text
A = 00 FF 0D 0A 7F
B = 00 FF 0A    7F
```

These two arrays differ by the CR byte, so their digests will differ with overwhelming probability. There is no "CRLF and LF are equivalent" when signing a binary body unless the contract **intentionally** defines such normalization—which is usually inappropriate for arbitrary files.

### 3.2. Request-bound body integrity

Sending only `X-Content-SHA256` without signing that header alongside method/URI/audience allows an attacker to modify the body and **recompute the hash**. An unkeyed digest **does not prove the sender holds the shared secret**.

The example's security model:

```text
bodyDigest = SHA256(exactBodyBytes)
canonical  = join(LF, algorithm, version, audience, clientId, keyId,
                  method, rawTarget, contentType,
                  Base64URL_NoPadding(bodyDigest), timestamp, nonce)
mac        = HMAC_SHA256(sharedSecretBytes, UTF8(canonical))
signature  = Base64URL_NoPadding(mac)
```

The server must **independently compute `bodyDigest` from the actually received bytes**, never blindly trusting client-sent `X-Content-SHA256`. It then builds the canonical request from actual received HTTP fields and the computed digest, computes HMAC using the server-held key, and compares MACs. When both the body hash and HMAC are valid, the body data is bound into the signature under standard SHA-256/HMAC-SHA256 assumptions.

### 3.3. Consistency between verification and execution

Never **verify bytes A while storing or processing bytes B** because a gateway/middleware silently transformed them. If a transform is allowed, explicitly design: at which point bytes are verified, whether post-transform bytes remain bound to the principal, and which bytes the business handler uses.

For file uploads, **virus scanning, image decoding, format conversion, metadata extraction, or cloud object storage** can be valid processing **after verification**. Ensure a trusted link between the signed file and the processed file; if the file is intentionally transformed, metadata/outputs must reflect that accurately rather than claiming the client's signature directly protects every post-transform byte.

### 3.4. Resource safety

Hashing/HMAC can consume CPU, RAM, disk, or bandwidth if a client sends a massive body. The contract should include:

- Limits on total request size, binary body size, and read deadlines.
- Streaming hashes or quota-bound temporary spooling instead of unbounded `readAllBytes()`.
- Concurrency, cancellation, timeout, and backpressure controls.
- **No irreversible business side effects before MAC, freshness, nonce, and authorization pass**.
- Treat missing bytes, truncated bodies, trailing bytes, and conflicting framing as errors, never trying to recover just to make a signature match.

## 4. HMAC signing contract `binary-v1`

There is no single canonical request format for every HTTP API. Below is a **specific pedagogical contract** for binary upload to a resource:

```http
PUT /v1/files/file-123/content?tenant=merchant-42 HTTP/1.1
Host: media.example.test
Content-Type: application/octet-stream
X-Client-Id: uploader-service-prod
X-Key-Id: key-2026-11
X-Timestamp: 1795800000
X-Nonce: ZNtbmRw-5vR3NDGWFafXLg
X-Content-SHA256: <base64url-sha256-binary-body>
X-Signature: <base64url-hmac-sha256>

<exact binary bytes, not text>
```

**Strings inside `<...>` are placeholders.** Fixed timestamps in documentation are illustrative only; real requests must send the current timestamp and a fresh nonce. Never place raw shared secrets in HTTP headers.

### 4.1. 11-line canonical request

The canonical string has **11 UTF-8 fields**, separated by exact LF (`\n`), **no trailing LF**:

```text
HMAC-SHA256
binary-v1
media-api-prod
uploader-service-prod
key-2026-11
PUT
/v1/files/file-123/content?tenant=merchant-42
application/octet-stream
<base64url-sha256-binary-body>
1795800000
ZNtbmRw-5vR3NDGWFafXLg
```

| Line | Field | Rule |
| --- | --- | --- |
| 1 | `HMAC-SHA256` | Contract label; Java JCA uses `HmacSHA256`. |
| 2 | `binary-v1` | Version locking down body rules and raw target. |
| 3 | `media-api-prod` | Audience from trusted configuration; must match credential. |
| 4 | `X-Client-Id` | Signed ID; server trusts it only after MAC and policy checks pass. |
| 5 | `X-Key-Id` | Selects exact secret per client/key pair; used for key rotation. |
| 6 | `PUT` | Exact method; no method override. |
| 7 | Raw path + query | Exact target at verification boundary, e.g., a fixed file ID and tenant. |
| 8 | `application/octet-stream` | Exact `Content-Type` permitted by contract. |
| 9 | Base64URL(SHA-256(raw body bytes)) | 32-byte digest, 43 unpadded characters. |
| 10 | Unix epoch seconds | ASCII numeric timestamp, MAC-protected. |
| 11 | Nonce | 16 CSPRNG bytes, unpadded Base64URL, MAC-protected. |

Mandatory rules:

1. **Method:** only `PUT` for the sample endpoint. Uploading to an identified resource fits PUT semantics; overwriting/versioning still requires backend policy.
2. **Raw request-target:** exact form `/v1/files/{fileId}/content?tenant={tenantId}` with both IDs matching `[A-Za-z0-9_-]{1,64}`. Disallow extra/duplicate query parameters, dot segments, complex encodings, or off-contract route rewrites. This is a tight grammar example, not a rule for every API.
3. **Content-Type:** single value `application/octet-stream`. Signed headers must be non-duplicate/unambiguous, without CR/LF control characters.
4. **Content-Encoding:** only absent or `identity`; never auto-decompress the body before hashing. All content bytes delivered by the HTTP parser must remain intact for verification.
5. **Body digest:** SHA-256 of the **exact payload bytes** at the trust boundary. `X-Content-SHA256`, if present, must match the server-computed digest. Never hash a UTF-8 `String`, Base64 text representation, or JSON object in place of raw bytes.
6. **Size:** cap maximum body size per policy, e.g., **16 MiB** in this lab; enforce size and timeouts before buffering all data.
7. **Credential:** secret generated via CSPRNG, e.g., 32 bytes; stored in a secret manager. `clientId`, `keyId`, and audience must be HMAC-protected and checked against the registry.
8. **Timestamp/nonce:** sign both timestamp and nonce; server validates timestamp within the window and atomically claims the nonce after MAC.
9. **Signature format:** HMAC-SHA256 outputs 32 bytes; encoded as **unpadded** Base64URL of 43 characters. `X-Signature` is excluded from canonical.
10. **Delimiters:** forbid CR/LF inside canonical text fields; join strictly with LF, never using `System.lineSeparator()` or default charset.

### 4.2. Does `Content-Length` need to be signed?

It is **not mandatory** to include `Content-Length` in the canonical request; HTTP/2/3 and proxies can change framing representation, and `Content-Length` may be absent on some streaming paths. Actual body length is monitored by request limits and **indirectly** bound via SHA-256 over all bytes.

If an API must guard against **expected-length mismatches** (e.g., chunked uploads, resumes, or business contracts with declared file sizes), add an **explicit signed expected-length** field in a separate contract version and compare it against **actually read bytes**. Do not treat self-declared `Content-Length` as truth and do not assume different HTTP framings emit identical length headers.

## 5. Java 17: signing HMAC over a binary body

The following program is self-contained and runs on JDK 17+. It simulates **client and server provisioned with a shared secret**, using a byte array containing `0x00`, `0x80`, `0xFF`, and CR/LF. Real HTTP systems must extract bytes from the parser at the trust boundary, validate header framing, and look up secrets by client/key ID from a registry.

### 5.1. Full source code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Objects;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class BinaryBodyHmacDemo {
    private static final String AUDIENCE = "media-api-prod";
    private static final Pattern TARGET = Pattern.compile(
            "/v1/files/[A-Za-z0-9_-]{1,64}/content\\?tenant=[A-Za-z0-9_-]{1,64}");
    private static final Pattern IDENTIFIER =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DECODER =
            Base64.getUrlDecoder();

    private BinaryBodyHmacDemo() {}

    record Upload(
            String method, String rawTarget, String contentType,
            byte[] body, String clientId, String keyId,
            String timestamp, String nonce) {
        Upload {
            body = Objects.requireNonNull(body, "body").clone();
        }
        @Override public byte[] body() {
            return body.clone(); // Isolate mutable array from caller.
        }
    }

    record SignedHeaders(String bodySha256, String signature) {}

    static void validate(Upload request) {
        if (!"PUT".equals(request.method())
                || !"application/octet-stream".equals(request.contentType())) {
            throw new IllegalArgumentException("Unexpected method/content-type");
        }
        if (request.rawTarget() == null
                || !TARGET.matcher(request.rawTarget()).matches()) {
            throw new IllegalArgumentException("Invalid raw target");
        }
        if (request.body().length > 16 * 1024 * 1024) {
            throw new IllegalArgumentException("Binary body too large");
        }
        if (request.clientId() == null
                || !IDENTIFIER.matcher(request.clientId()).matches()
                || request.keyId() == null
                || !IDENTIFIER.matcher(request.keyId()).matches()) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        if (request.timestamp() == null
                || !request.timestamp().matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid timestamp syntax");
        }
        String nonce = request.nonce();
        if (nonce == null || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Invalid nonce syntax");
        }
        byte[] nonceBytes = B64_DECODER.decode(nonce);
        if (nonceBytes.length != 16
                || !B64.encodeToString(nonceBytes).equals(nonce)) {
            throw new IllegalArgumentException("Invalid nonce encoding");
        }
    }

    static String hashBody(byte[] exactBytes) throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(exactBytes);
        return B64.encodeToString(digest);
    }

    static String canonical(Upload r, String hash) {
        validate(r);
        // Never insert binary body directly into the canonical string.
        return String.join("\n",
                "HMAC-SHA256", "binary-v1", AUDIENCE,
                r.clientId(), r.keyId(), r.method(), r.rawTarget(),
                r.contentType(), hash, r.timestamp(), r.nonce());
    }

    static byte[] hmac(byte[] rawSecret, String canonical)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(rawSecret, "HmacSHA256"));
        return engine.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
    }

    static SignedHeaders sign(Upload r, byte[] secret)
            throws GeneralSecurityException {
        String digest = hashBody(r.body());
        String signature = B64.encodeToString(
                hmac(secret, canonical(r, digest)));
        return new SignedHeaders(digest, signature);
    }

    static boolean verifyMac(Upload r, SignedHeaders h, byte[] secret)
            throws GeneralSecurityException {
        if (h == null || h.bodySha256() == null || h.signature() == null) {
            return false;
        }
        try {
            String actualBodyHash = hashBody(r.body());
            if (!actualBodyHash.equals(h.bodySha256())) {
                return false;
            }
            String encoded = h.signature();
            if (!encoded.matches("[A-Za-z0-9_-]{43}")) {
                return false;
            }
            byte[] supplied = B64_DECODER.decode(encoded);
            if (supplied.length != 32
                    || !B64.encodeToString(supplied).equals(encoded)) {
                return false;
            }
            byte[] expected = hmac(secret, canonical(r, actualBodyHash));
            return MessageDigest.isEqual(expected, supplied);
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }

    static Upload withBody(Upload request, byte[] newBody) {
        return new Upload(
                request.method(), request.rawTarget(), request.contentType(),
                newBody, request.clientId(), request.keyId(),
                request.timestamp(), request.nonce());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom random = new SecureRandom();
        byte[] secret = new byte[32];  // Secret provisioning simulation only.
        random.nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        random.nextBytes(nonceBytes);

        byte[] binaryBody = {
                0x00, 0x01, 0x7F, (byte) 0x80, (byte) 0xFF,
                0x0D, 0x0A, 0x00, 0x2A
        };
        Upload original = new Upload(
                "PUT", "/v1/files/file-123/content?tenant=merchant-42",
                "application/octet-stream", binaryBody,
                "uploader-service-prod", "key-2026-11",
                Long.toString(Instant.now().getEpochSecond()),
                B64.encodeToString(nonceBytes));

        SignedHeaders signed = sign(original, secret);
        System.out.println("Original binary body valid: "
                + verifyMac(original, signed, secret));

        byte[] modified = original.body();
        modified[4] ^= 0x01; // Flip one bit in byte 0xFF.
        System.out.println("Modified body accepted: "
                + verifyMac(withBody(original, modified), signed, secret));

        byte[] textRoundTrip = new String(original.body(),
                StandardCharsets.UTF_8).getBytes(StandardCharsets.UTF_8);
        System.out.println("UTF-8 round-trip changed bytes: "
                + !Arrays.equals(original.body(), textRoundTrip));
        System.out.println("Round-tripped body accepted: "
                + verifyMac(withBody(original, textRoundTrip), signed, secret));

        Upload emptyBody = withBody(original, new byte[0]);
        SignedHeaders emptySigned = sign(emptyBody, secret);
        System.out.println("Empty body digest: " + emptySigned.bodySha256());
        System.out.println("Empty body signature valid: "
                + verifyMac(emptyBody, emptySigned, secret));

        Arrays.fill(secret, (byte) 0);
        Arrays.fill(binaryBody, (byte) 0);
        Arrays.fill(modified, (byte) 0);
        Arrays.fill(textRoundTrip, (byte) 0);
    }
}
```

Expected output:

```text
Original binary body valid: true
Modified body accepted: false
UTF-8 round-trip changed bytes: true
Round-tripped body accepted: false
Empty body digest: 47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU
Empty body signature valid: true
```

**Key points in the example:**

- `MessageDigest.getInstance("SHA-256")` takes the **raw byte array**; `Mac.getInstance("HmacSHA256")` computes HMAC with the shared secret wrapped in `SecretKeySpec`.
- `canonical(...)` does not turn the binary body into text; it contains only the **Base64URL digest** of the body and the remaining HTTP fields.
- `Upload` clones the body on construction and return to curb mutable-buffer tampering after signing. Production also needs snapshotting/spooling so the body cannot change between hashing and processing.
- The demo compares signatures at the MAC-byte level via `MessageDigest.isEqual`, never relying on string equality to validate a MAC.
- The demo **does not** yet check real timestamps, a nonce store, key/registry status, `Content-Encoding`, duplicate headers, gateways, or authorization. Those belong to the HTTP adapter and application.
- `Arrays.fill` only attempts to wipe arrays held in this code; the JVM/provider may hold copies. Do not assume wiping arrays removes secrets from all memory.

## 6. Large binary bodies: streaming hashes without loading everything into RAM

A 500 MiB file should not be forced into a single `byte[]` just to compute SHA-256. `MessageDigest` supports `update(...)` over byte blocks:

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;

static String hashStream(InputStream input, long maxBytes)
        throws IOException, GeneralSecurityException {
    MessageDigest sha256 = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int n;
    while ((n = input.read(buffer)) != -1) {
        if (total > maxBytes - n) {
            throw new IOException("Body size limit exceeded");
        }
        sha256.update(buffer, 0, n);
        total += n;
    }
    byte[] digest = sha256.digest();
    return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(digest);
}
```

This function demonstrates computing SHA-256 over a stream without buffering the entire payload in RAM; `DigestInputStream` is an equivalent option. **You must hash to the end of the stream**, not merely read a prefix or whatever a parser happens to consume. If the network drops mid-stream or the byte count disagrees with framing, the request must fail.

### 6.1. Do not process the file before verification finishes

A dangerous anti-pattern:

```text
stream -> overwrite live file / invoke scanner / emit event
         -> check HMAC at the end
```

If HMAC fails, the application has already caused side effects before rejecting the request.

Safer model:

```text
HTTP stream with framing/size enforced
        |
        v
[streaming SHA-256 hash + isolated quota-bound temp spool]
        |
        v
[verify byte completeness, body hash, HMAC, key, timestamp, nonce]
        |
        v
[authorization by tenant/file ID and overwrite conditions]
        |
        v
[atomic publish/move or commit content + metadata]
        |
        v
[scan/transform if business requires, with accurate metadata]
```

If large files are written directly to object storage via multipart upload, unverified parts must remain in a **staging/quarantine area** unreadable as authorized data; the system *commits/publishes* only after verification and authorization. Always enforce cleanup policies on error/timeout, quotas, and lifecycles for uncommitted objects.

### 6.2. When to stream directly into `Mac.update(...)`?

HMAC can process chunks via `Mac.update(...)`, yet **the `binary-v1` contract does not sign raw body bytes directly inside the canonical string**; it signs the **SHA-256 digest** of the entire body. Therefore, the exact sequence is:

1. Read the body stream and update `MessageDigest` chunk by chunk.
2. Finalize SHA-256 and encode the digest as unpadded Base64URL.
3. Build the canonical request containing **that digest**.
4. Initialize `Mac` with the shared secret and compute HMAC over the **UTF-8 bytes of the canonical request**.

If you design a different protocol using `Mac.update(headerBytes)` followed by `Mac.update(bodyChunk)`, that is a **different signing contract**: it must specify delimiters, length-prefixes, byte order, body framing, version, and test vectors. Do not confuse it with the current `SHA-256(body)` contract.

### 6.3. Snapshots and TOCTOU

When uploading from a local file, the file can be **modified during or after signing**. If the SDK hashes the file first and then re-opens it to upload, the sent bytes may differ from the signed bytes. Similarly, the backend might hash a temporary file and later publish a version overwritten by another worker.

Ensure **an immutable snapshot of bytes is signed and sent/committed**:

- The client can open the file with an appropriate snapshot/lock, or spool the hashed content and transmit that exact copy.
- The server binds the digest to an immutable temporary object ID/handle, restricts write permissions, and commits the exact verified object.
- Prevent scenarios where a temp path can be swapped between checking and saving to the live resource.

**Connection to HTTP:** File writes depend directly on **authorization**: whether the client has permission to write `file-123` in `merchant-42`, overwrite/append, and whether content type/size are allowed. A valid MAC does not grant those permissions.

## 7. Multipart, chunked uploads, and partial content

### 7.1. `multipart/form-data` is a structured binary body

An upload request can carry multiple parts: files, metadata, form fields, and per-part headers. Abbreviated example:

```http
POST /v1/uploads HTTP/1.1
Content-Type: multipart/form-data; boundary=Boundary-X

--Boundary-X
Content-Disposition: form-data; name="description"

Sample dossier
--Boundary-X
Content-Disposition: form-data; name="file"; filename="photo.png"
Content-Type: image/png

<PNG bytes>
--Boundary-X--
```

This is **a single HTTP content byte sequence** containing boundaries, per-part headers, newlines, and file bytes. If signing **SHA-256 of the entire HTTP body**, you must hash the exact transmitted multipart byte sequence, **not just the file bytes**. Two multipart bodies carrying the same file with different boundaries or part order generally produce different SHA-256 digests.

Common mistakes:

- The client builds a multipart body to sign, yet the HTTP library generates a **new boundary** when sending.
- A gateway or framework parses multipart and re-serializes it, altering part order, headers, filename, CRLF, or boundary.
- The verifier hashes **only file bytes** while the client signed the **whole multipart bytes**, or vice versa.
- The verifier ignores unsigned metadata that the business handler uses to choose tenant or destination file.
- The multipart parser accepts two parts named `file` or `tenant`, while the verifier picks a different value than the handler.

**Solution:** A multipart contract must explicitly state whether it signs the **entire raw multipart content** or **file-byte digests + structured metadata** under a dedicated canonicalization; if choosing the latter, specify part order, allowed fields, duplicate names, `Content-Disposition`/filename, formatting, and omit nothing security-relevant.

This lesson's `binary-v1` contract **accepts only `application/octet-stream`**, so it **does not** apply directly to `multipart/form-data`. Supporting multipart requires an appropriate contract/version rather than changing `Content-Type` while arbitrarily keeping the same signing logic.

### 7.2. Chunked uploads and resume

For large files, an API may support uploading pieces. There are at least two design patterns:

1. **Each chunk is a separate HMAC-signed HTTP request:** each request must sign the chunk bytes, chunk index or byte offset, upload/session ID, file/object ID, tenant, and expected total size/digest if they govern assembly. Fresh timestamp and nonce for **each** HTTP request.
2. **One request streaming the entire body:** the digest accumulates until EOF; verification and publishing occur only once all bytes and checks pass.

Risk if the contract signs only chunk bytes without **signing position and upload session**: a valid chunk could be placed at a **different offset** or attached to another file if authorization/routing does not bind that metadata.

`Content-Range` or custom offset fields may only be used when the API defines their semantics. If the handler relies on them, protect them via HMAC or an independently verified trusted source. Likewise, **ETags**, full-file checksums, or upload IDs are not authorization proof.

### 7.3. Chunk digests versus complete-file digest

```text
chunk0Hash = SHA256(chunk0Bytes)
chunk1Hash = SHA256(chunk1Bytes)

fullHash   = SHA256(concat(chunk0Bytes, chunk1Bytes))
```

**Never assume** `fullHash = SHA256(concat(chunk0Hash, chunk1Hash))`. That is a different computation and does not yield the SHA-256 of the full file. If designing a Merkle tree or checksum-combination scheme, publish a dedicated protocol and test thoroughly.

Upon completing a chunked upload, the server must verify **all chunks are present, in exact position, without duplicates/gaps, matching expected size and full-file digest** before publishing. Valid signatures on individual chunks do not prove the reassembled file is right if ordering or assembly metadata is unbound.

## 8. How proxies/gateways can alter a binary body

Practical path:

```mermaid
sequenceDiagram
    participant C as Upload client
    participant G as API gateway / WAF
    participant V as HMAC verifier
    participant S as File service / object store
    C->>G: PUT + raw binary bytes + digest + signature
    Note over G: May change framing, compress/decompress, buffer
    G->>V: Body bytes at trust boundary
    V->>V: Hash exact bytes + canonical + verify MAC
    alt Invalid MAC / policy
        V-->>C: Reject and clean up temp data
    else Valid MAC + nonce + scope
        V->>S: Commit exact verified object bytes
        S-->>C: Response per API contract
    end
```

| Intermediary transform | Impact on body digest | Required control |
| --- | --- | --- |
| HTTP/1.1 chunked → HTTP/2 DATA frames | Does not change digest if **content bytes** are intact. | Sign content bytes after transfer framing, not wire framing. |
| Gateway alters `Content-Length` or switches to streaming | Does not change digest if payload bytes stay identical. | Enforce body/timeout limits independently of framing. |
| Gateway auto-decompresses gzip | **Changes digest** if client signed compressed bytes. | Forbid gzip in `binary-v1` or verify before transform. |
| Gateway performs image optimization/transcoding | **Changes body bytes**. | Do not transform before verification, or design representation-specific signing. |
| Middleware reads `InputStream` and forwards only remainder | Body truncated, digest differs. | Bounded buffer/spool preserving the entire stream. |
| Proxy adds/changes `Content-Type` | Canonical header differs; parser may change. | Sign specified `Content-Type`, reject off-contract edits. |
| Gateway rewrites URI or method | Canonical changes even when body is unchanged. | Verify at exact trust boundary and bind backend operation. |
| Gateway merges two uploads or re-chunks data | If content bytes are mis-concatenated, digest differs. | Bind request ID/session and byte sequence. |

### 8.1. Verify at the edge or the backend?

**Verify at the gateway before transforms:** the gateway computes SHA-256 directly from original body bytes per contract, verifies HMAC/replay, and attaches an authenticated client principal. The backend must **only trust** that principal over an integrity/identity-protected internal channel; the gateway must strip Internet-sent internal headers. If the gateway is permitted to transform the file **after** verification, the backend must know which bytes were signed and which bytes are newly generated output.

**Verify at the backend:** the gateway must preserve payload bytes and signed headers/URI, or pass trusted metadata through a carefully designed mechanism. Do not treat `X-Original-Content-Type`/`X-Original-URI` from the Internet as trusted if the gateway has not stripped and re-established them.

If the gateway alters the body before the verifier, the backend cannot "reconstruct" all original bytes from the transformed file. Never fix the issue by removing the body hash from the canonical request.

### 8.2. Distinguishing HMAC errors from framing errors

If the HTTP parser detects a truncated body, invalid `Content-Length`, malformed chunk, or stream error, the request should be rejected **right at the protocol layer**, rather than hashing a prefix and letting a mismatched MAC mask the issue. The HMAC layer must receive only **a safely and completely parsed body byte sequence**.

If the body exceeds quota, you may reject before hashing the rest, but **never** write the final resource and only report the error afterward. When debugging, record correlation ID, actual received byte count, computed digest (if appropriate), and reason code; never log raw secrets or sensitive full payloads.

## 9. Replay protection, secret management, and authorization for binary uploads

The `binary-v1` contract specifies only **how to compute the MAC**. The server must also enforce credentials, request freshness, file permissions, and business operations.

### 9.1. Complete verification flow

```mermaid
flowchart TD
    A["Receive PUT binary body"] --> B["Validate HTTP framing, size, method, URI, headers, encoding"]
    B --> C["Look up (clientId, keyId), key status, and audience"]
    C --> D["Check timestamp within allowed window"]
    D --> E["Hash exact body bytes, quota-bound temp spool"]
    E --> F["Build binary-v1 canonical, compute HMAC from secret"]
    F --> G{"Valid MAC and body digest?"}
    G -- No --> X["401 / contract error, do not publish"]
    G -- Yes --> H["Atomically claim nonce in shared store"]
    H -- Replay or store error --> X
    H -- Success --> I["Create principal from trusted registry"]
    I --> J{"Sufficient scope, tenant, and file write permission?"}
    J -- No --> Y["403, clean/quarantine temp data"]
    J -- Yes --> K["Check preconditions, version, and state"]
    K --> L["Commit/publish exact verified snapshot"]
```

At the registry step, `X-Client-Id` and `X-Key-Id` are only **unauthenticated lookup hints**. The server must ensure the secret belongs to that client, the key is within its validity period and authorized for audience `media-api-prod`, algorithm `HmacSHA256`, and contract `binary-v1`.

**Timestamp:** e.g., allow drift within **±300 seconds** of the server clock. The timestamp must be covered by the MAC; early checking saves resources yet does not make the request trusted.

**Nonce:** generated by a CSPRNG (e.g., 16 bytes/128 bits), signed inside the canonical request, and **claimed only after the MAC succeeds** via atomic insert-if-absent in cross-node shared storage. If future timestamps can skew up to 300 seconds and requests could replay nearly 600 seconds after earliest receipt, a nonce TTL of **around 610 seconds from claim** is an illustrative policy with margin. Duplicate nonces or inability to guarantee uniqueness must be rejected per security policy.

### 9.2. PUT is idempotent, yet replay must still be blocked

PUT is idempotent in HTTP semantics: multiple identical PUTs have the **same intended effect** as one PUT. However:

- HMAC can still pass if an attacker replays the **exact request** while the signature remains within validity.
- Audits, events, storage versioning, billing, or workflows can emit side effects on repeated handling; do not assume identical responses everywhere.
- A new upload with a **fresh nonce and fresh MAC** is not a replay of the old request, yet can create duplicate records/charges if the application lacks an **idempotency key** or proper preconditions.

To support safe retries after timeouts, design an idempotency key bound to principal, file ID, digest, operation, and commit state; if the idempotency key travels in the HTTP request, it must be **HMAC-protected** or bound via another trusted mechanism.

### 9.3. Key rotation must not alter the body contract

| Case | Required outcome |
| --- | --- |
| Client has active `keyId=key-2026-11`, valid MAC | Passes authentication if freshness/other checks succeed. |
| Client switches to `keyId=key-2027-01` with new secret | Server verifies using new key and existing contract if permitted. |
| Old key `RETIRING` during bounded overlap | May temporarily verify per rotation policy. |
| Old key `REVOKED` | Reject even though HMAC computed with old secret is mathematically valid. |
| Client changes `Content-Encoding` or file representation | Must obey published contract; rotating keys **does not** make differing body bytes compatible. |

New secrets must be generated **independently** via CSPRNG and kept in a secret manager or secure provider. `keyId` is merely credential-selection metadata, not key material. Never send raw secrets in headers or store keys in source code, logs, or public upload records.

### 9.4. Authentication differs from authorization

A valid MAC proves the request used a **registered credential's secret** under standard cryptographic assumptions. It **does not prove** the client may overwrite `file-999` belonging to tenant `merchant-99`.

For example:

| Request | MAC/replay | Permission | Outcome |
| --- | --- | --- | --- |
| PUT `file-123` of `merchant-42` | Valid MAC, fresh nonce | Has `files:write` and matching tenant | May be allowed if policy/size/content checks pass. |
| PUT `file-999` of `merchant-99` | Valid MAC, fresh nonce | Not permitted for that tenant | Authentication succeeds yet **authorization denies**, e.g., 403. |
| PUT `file-123` with tampered body | Invalid HMAC/body hash | Not yet evaluated | Reject at authentication/contract layer. |
| PUT `file-123` using revoked key | Invalid credential | Not yet evaluated | Reject at authentication layer. |

Even with a validly signed PDF or image payload, the application still needs malware/content-type/file-format checks, write/overwrite permissions, quotas, and business policies. **A signature does not prove a file is benign.**

## 10. Test matrix for binary bodies and HMAC

| Test case | Variant | Expected outcome |
| --- | --- | --- |
| Valid body | Bytes `00 01 7F 80 FF 0D 0A 00 2A` | Digest and MAC match; request proceeds if credential/permissions are valid. |
| Single bit flipped | `FF` → `FE` | SHA-256 differs; old MAC must not be accepted. |
| Body with NUL bytes | `00` at start/end/middle | Not truncated at NUL like a C-string. |
| UTF-8 round-trip | Decode binary to `String` then re-encode | Bytes differ; old hash/MAC rejected. |
| Changed line endings | `0D 0A` → `0A` | Body digest differs; no automatic normalization. |
| Empty body | `byte[0]` | Hash is `47DEQpj8HBSa-_TImW-5JCeuQeRkm5NMpJWZG3hSuFU`; business policy decides whether to accept. |
| Truncated stream | Read only 99/100 bytes | Request fails; never publish incomplete file. |
| Appended byte | Append `00` outside signed payload | Body digest differs; reject. |
| Chunked framing | Same 100 content bytes, different chunk boundaries | Digest **does not change** under content-byte signing contract. |
| HTTP/1.1 ↔ HTTP/2 | Same method, raw target, content bytes | MAC identical if remaining canonical fields match. |
| `Content-Encoding: gzip` | Client sends gzip or proxy decompresses | `binary-v1` contract rejects gzip; no auto-normalization. |
| Changed MIME type | `application/octet-stream` → `image/png` | Off-contract; reject. |
| Different multipart boundary | Same file yet different multipart wire bytes | Whole multipart hash differs; separate contract must specify. |
| Body size > quota | E.g., exceeds 16 MiB limit | Rejected before commit, never read unboundedly into RAM. |
| URI altered after signing | `file-123` → `file-999` | MAC fails; never write to another file. |
| Changed audience | Production to staging | MAC/policy mismatch. |
| Replayed nonce | Replay exact signed request | Only the first nonce claim can succeed. |
| Concurrent duplicate nonce on two nodes | Two simultaneous requests | At most one instance claims the nonce successfully. |
| Expired timestamp | Outside sample ±300-second window | Reject. |
| Revoked key | Valid MAC using old secret | Reject per credential policy. |
| Missing scope/tenant | Valid MAC yet unauthorized to write file | Authorization denies; do not publish. |
| Proxy transform | Body bytes altered between client and verifier | Test detects mismatch or moves verify point to proper trust boundary. |
| Storage race | Temp file modified after hashing | Never commit object differing from verified snapshot. |
| Two-chunk upload | Valid chunk signatures yet wrong assembly order | Prevent commit via protected session/offset/full digest. |

### 10.1. Cross-language test vectors

For Java, Go, Node.js, and Python SDKs, publish a **test vector using dummy data** containing:

- A test secret in hex/Base64URL marked test-only; client ID, key ID, audience, and algorithm.
- Raw method/target, `Content-Type`, `Content-Encoding` policy, timestamp, and nonce.
- Exact binary body bytes in hex or a binary fixture file; byte count.
- Raw SHA-256 body digest and unpadded Base64URL form.
- The **11-line** UTF-8/LF canonical request without trailing LF, optionally with canonical bytes in hex.
- Raw HMAC-SHA256 MAC bytes, Base64URL signature, and expected verify outcome.
- Negative vectors for mutated body, disallowed `Content-Encoding`, duplicate headers, gateway rewrites, replay, and revoked keys.

A test vector with a **fixed signature** separates payload-byte bugs from secret, digest encoding, canonical request, and MAC bugs. Never place production secrets or sensitive files in fixtures or test reports.

## 11. Common implementation pitfalls

| Pitfall | Consequence | What to do instead? |
| --- | --- | --- |
| `new String(binary, UTF_8)` before hashing | Corrupted invalid bytes, altered newlines, MAC mismatch. | Hash `byte[]` or `InputStream` directly. |
| Hashing hex/Base64 string instead of raw file | Both sides sign two different representations. | Distinguish real payload from diagnostic display. |
| Trusting `X-Content-SHA256` without hashing body | Attacker alters body and hash header if unprotected by HMAC. | Compute `SHA-256(exact body)` yourself, match header, sign digest in canonical. |
| Hashing only a stream prefix | Rest of file is unauthenticated. | Read entire stream and handle missing-byte/timeout errors. |
| Unbounded `readAllBytes()` | RAM exhaustion on large uploads. | Streaming digest + quota-bound spooling. |
| Saving live file before verify | Side effects prior to authentication. | Isolate temp file and commit only after MAC/nonce/permissions. |
| Signing chunk framing instead of content bytes | Signature fails when proxies re-chunk. | Hash bytes after HTTP strips framing. |
| Ignoring `Content-Encoding` | Gateway decompression breaks hash or risks zip bombs. | Pin encoding or publish a separate contract. |
| Parsing/re-serializing multipart before hashing | Boundary/part headers/order change. | Sign whole raw multipart or a well-defined canonical part schema. |
| Leaving offset/session unsigned on chunked uploads | Chunks can be spliced into wrong offset/file. | Sign session ID/offset/expected digest per contract. |
| Treating `Content-Type` as proof of a benign file | Malicious payloads still have valid MACs. | Separate validation/scanning and policy after auth. |
| Skipping nonce/key status checks | Replay or use of revoked credentials. | Timestamp, atomic nonce store, and key registry. |
| Treating valid MAC as permission for any file | Overwrites resources outside scope/tenant. | Authorization by file ID, tenant, and action. |
| Deleting temp files too late/early or allowing worker overwrites | TOCTOU, committing bytes different from hashed bytes. | Immutable snapshot/private handle and atomic commit. |

## 12. Practice exercise: signed binary file upload

Design a Java client and test server for `PUT /v1/files/{fileId}/content?tenant={tenantId}`:

1. **Provision shared secret:** generate 32 bytes using `SecureRandom`; register `clientId`, `keyId`, audience `media-api-prod`, tenant/scope, and key status in the server store. Never write secrets into source/logs.
2. **Create binary fixtures:** an array with `0x00`/`0x80`/`0xFF`, a small real file, an empty body, and a file exceeding quota. Do not convert binary to `String`.
3. **Lock down `binary-v1` contract:** PUT method, raw target grammar, `application/octet-stream`, `identity` `Content-Encoding`, Base64URL body SHA-256, timestamp/nonce, and HMAC-SHA256 over the 11-line canonical request.
4. **Write client signer:** open the exact file bytes to send, compute streaming or `byte[]` SHA-256, build canonical string and Base64URL signature. Ensure signed bytes equal HTTP-sent bytes.
5. **Write verifier:** validate framing/headers/size, obtain bytes from HTTP parser at trust boundary, hash raw body, verify body hash header, recompute MAC from secret looked up by client/key, and compare bytes.
6. **Prevent replay:** use signed ±300-second timestamp and 16-byte nonce, atomically claimed in shared storage; test replaying the same request and concurrent requests across two instances.
7. **Authorize uploads:** only after authenticating the client, check `files:write`, file ID, tenant, quota, and overwrite permission. Never treat payload or self-declared headers as permission proof.
8. **Large files:** stream bytes into quota-bound temp storage, hash while reading, reject truncated streams, commit exact snapshot after MAC/nonce/permissions. Kill connection mid-upload and verify no live file is altered.
9. **Gateway:** vary HTTP framing while preserving payload, then enable body/`Content-Encoding` transforms to observe MAC mismatches. Place verification before transforms or forbid off-contract transforms.
10. **Multipart/chunks:** specify a new contract version for multi-part or multi-chunk uploads. Define which bytes are hashed, ordering, session/offset, total digest, and idempotency.
11. **Rotation:** issue a new key ID with a new secret, apply a bounded overlap window, then revoke the old key. Verify that a mathematically valid MAC under the revoked key is rejected.
12. **Test authentication vs authorization:** use a valid secret to sign a PUT for an out-of-tenant file; confirm authentication may succeed while authorization returns **403**.

**Self-assessment questions:**

- Why is `new String(bytes, UTF_8)` not a safe conversion when signing arbitrary PNG/PDF files?
- How does SHA-256 of body bytes differ from HMAC-SHA256 of the canonical request?
- Why are HTTP chunk sizes excluded from the digest in a content-byte signing contract?
- When a gateway auto-decompresses gzip, where should signing/verification occur so verified data matches processed data?
- If signing only file bytes inside multipart, which metadata must be protected and why?
- Why do valid HMAC and idempotent PUT still require nonces and business idempotency?
- A client knowing a shared secret signs a file for another tenant; at which layer must the system reject it?
- When using streaming uploads, how do you prevent processing/publishing before verification and avoid TOCTOU?

## 13. References

- **RFC 9110 — HTTP Semantics:** defines HTTP content, `Content-Type`, `Content-Encoding`, `PUT`, preconditions, and request semantics.
- **RFC 9112, RFC 9113, and RFC 9114:** HTTP/1.1, HTTP/2, HTTP/3; how HTTP content is carried over framing in each version.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** HMAC with shared secrets.
- **RFC 4648 — Base Encodings:** unpadded Base64URL for digests/signatures.
- **RFC 7578 — Returning Values from Forms: multipart/form-data:** multipart formatting, boundaries, and parts.
- **Java SE API — `MessageDigest`, `DigestInputStream`, `Mac`, `SecretKeySpec`:** SHA-256, streaming hashing, and HMAC-SHA256 in Java.

**Conclusion:** Canonicalization of a **binary body** is not turning a file into text, but **committing to the exact sequence of HTTP content bytes signed and verified**. HMAC must bind the body digest to method, URI, headers, and credential; the server must prevent replay, enforce authorization, establish trust boundaries across gateways, and commit only verified data. That is the prerequisite for signatures to remain meaningful when handling binary files in practice.
