# Content encoding in body canonicalization of HMAC requests

> **Chapter:** Body canonicalization  
> **Topic:** Content encoding  
> **Module context:** Designing HTTP request authentication using HMAC with a shared secret and a canonical request including method, URI, headers, or body per signing contract. This lesson focuses on HTTP `Content-Encoding`, the effect of compression/decompression on body bytes used for signing, proxy/gateway testing, and relationships with timestamp/nonce replay protection, key rotation, and authorization.

## 1. What is content encoding?

In HTTP, **`Content-Encoding`** is the field describing the **content coding applied to the representation data** (the content being sent). A common case is a client compressing JSON with gzip before sending:

~~~http
POST /v1/orders?mode=preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac>

<exact-GZIP-bytes-not-raw-JSON>
~~~

Here:

- `Content-Type: application/json` indicates that the **representation media type after decoding content coding** is JSON.
- `Content-Encoding: gzip` indicates that the bytes **currently transmitted as request content** are the gzip-compressed representation.
- If the server wants to parse JSON, it must **gunzip** before UTF-8/JSON decoding.
- If the signing contract specifies **signing compressed body bytes**, the sender must hash **the exact gzip bytes sent**, not the post-decompression JSON.
- If the signing contract specifies **signing post-decompression bytes**, both sides must apply identical decompression rules, resource limits, and proxy handling. That is a different choice, not automatically equivalent.

**Content encoding is not security encryption.** Gzip shrinks data representation size, yet provides no confidentiality, integrity, or proof of who sent the request. HTTPS/TLS protects the transport channel; HMAC binds request components covered by the signing contract.

### 1.1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish `Content-Encoding`, `Content-Type`, `Transfer-Encoding`, `Accept-Encoding`, and `Content-Length`.
2. Explain why **identical JSON content** compressed into two gzip payloads can differ in bytes and produce **different MACs**.
3. Explicitly choose **pre-decompression representation bytes** or **post-decompression decoded bytes** as the body hashing source.
4. Write a signing contract fixing algorithm, encoding header, raw target, body digest, and signed metadata.
5. Use JDK 17 to compress with gzip, compute SHA-256 over encoded bytes, generate HMAC-SHA-256, verify tags, and decompress with bounds after verification.
6. Test body transformations across reverse proxies/gateways, content-coding errors, compression bombs, and caching/transcoding.
7. Combine content encoding with timestamp/nonce, key rotation, and authorization by actual principal/resource.

## 2. Distinguishing five commonly confused HTTP concepts

| Field/concept | Example | Purpose | Impact on HMAC |
|---|---|---|---|
| **Content-Type** | `application/json` | Describes representation media type | Should be signed if parser or business logic depends on media type |
| **Content-Encoding** | `gzip` | Describes representation content coding | Must have explicit rules; should be signed when it governs body interpretation |
| **Transfer-Encoding** | `chunked` (HTTP/1.1) | Transport/framing coding of the HTTP message | Not synonymous with `Content-Encoding`; signed body bytes are usually taken **after stripping transfer framing** |
| **Accept-Encoding** | `gzip, br` | Indicates content codings the client accepts for the **response** | Does not itself indicate whether the request body is compressed |
| **Content-Length** | `128` | Length of content bytes in HTTP framing when validly used | For gzip requests, reflects **encoded content size**, not post-decompression JSON |
| **Raw body bytes at verify point** | `byte[]` array | Actual data handed by the HTTP stack to the application after framing | Must clarify whether it is still encoded or already decompressed by middleware |

Note: `Transfer-Encoding: chunked` belongs to HTTP/1.1 message framing, not content coding. HTTP/2 and HTTP/3 do not carry bodies with HTTP/1.1-style `Transfer-Encoding: chunked`. When a contract signs the **encoded representation body**, sender and receiver should compute the digest over **content bytes after transfer framing removal**, rather than hashing `chunk-size` characters or wire frame boundaries.

### 2.1. Three byte layers in a request

Suppose we have a JSON document:

~~~json
{"orderId":"o-123","amount":150000}
~~~

The sending pipeline can look like:

~~~text
A. Semantic object:
   orderId=o-123, amount=150000
            |
            v
B. JSON serialized to UTF-8:
   7B 22 6F 72 64 65 72 49 64 22 ... 7D
            |
            v   Content-Encoding: gzip
C. Encoded representation bytes:
   1F 8B 08 ... (gzip data and trailer)
            |
            v   HTTP message framing / TLS
D. Byte stream on the wire:
   request headers + framing + payload
~~~

Signing **at layer C** sets the digest to `SHA-256(gzipBytes)`. Signing at layer B means `SHA-256(utf8JsonBytes)`. Signing at layer A requires **explicitly specified canonical serialization**; two equivalent JSON objects do not automatically serialize to the same bytes.

No HMAC primitive knows on its own which layer is "right." **The signing contract decides**, and both ends must be able to reconstruct that exact input.

## 3. Why does `Content-Encoding` easily break signatures?

### 3.1. Same JSON, different gzip bytes

Two clients compress the same JSON string using different compression levels, implementations, or gzip header metadata. The two payloads can have:

~~~text
gzipBytesA != gzipBytesB
gunzip(gzipBytesA) == gunzip(gzipBytesB)
~~~

Both decompress to the **exact same JSON bytes**, yet:

~~~text
SHA-256(gzipBytesA) != SHA-256(gzipBytesB)   (almost certainly)
HMAC(K, canonical(..., hashA)) != HMAC(K, canonical(..., hashB))
~~~

Therefore, if the contract signs **encoded bytes**, the sender must transmit the **exact byte array it signed**; the receiver must hash the **exact received byte array**, never recompressing JSON or using gzip output from another library to construct the expected digest.

**Concrete example:** a gzip stream can carry a timestamp in the four `MTIME` bytes of its header. Changing `MTIME` bytes within valid gzip syntax does not alter the decompressed content, yet alters the signed bytes. The Java program in section 7 tests this exact property.

### 3.2. Absent `Content-Encoding`, `identity`, and `gzip`

Three requests can have different representations:

~~~text
Request A: no Content-Encoding
           body = raw UTF-8 JSON

Request B: Content-Encoding: identity
           body = raw UTF-8 JSON

Request C: Content-Encoding: gzip
           body = gzip(raw UTF-8 JSON)
~~~

In HTTP, `identity` indicates no content coding. However, the **signing contract must state** whether an absent header is equivalent to explicit `identity`. This lesson's example chooses **not to accept explicit `identity`**, permitting only:

- **Absent** `Content-Encoding` ⇒ body has no content coding, canonical encoding line is empty.
- **Single** `Content-Encoding: gzip` ⇒ body is gzip bytes, canonical encoding line equals `gzip`.
- Any other value or multiple `Content-Encoding` values ⇒ **reject** per illustrative contract.

This is a policy of the example, not a judgment that HTTP content codings other than gzip are invalid. Real systems may support `br`, `deflate`, `zstd`, or chains of codings if all parties and infrastructure support them, though each case requires **appropriate parsers, signature contracts, and test vectors**.

### 3.3. Content coding names and application order

Content coding names are HTTP tokens defined as case-insensitive. Thus, the example normalizes:

~~~text
Content-Encoding: gzip
Content-Encoding: GZIP
Content-Encoding:  gzip
~~~

to the same canonical literal `gzip`, after safely parsing the header and trimming leading/trailing optional whitespace. **Never apply such normalization to raw body bytes.**

When multiple codings are used, e.g.:

~~~http
Content-Encoding: gzip, br
~~~

order is significant: the sender applies codings in listed order; the receiver must decode in **reverse order**. You cannot sort coding lists like query parameters. Because this lesson's contract allows only one coding, this header will be **rejected**, never picking the first or last coding arbitrarily.

## 4. Choosing which body bytes to sign

Distinguish three strategies:

| Strategy | Data hashed/signed | Advantages | Risks |
|---|---|---|---|
| **A. Sign encoded body bytes** | SHA-256 over the byte array after content coding, before decompression | Clear byte boundary, detects any change to compressed representation | Gateway decompression/recompression breaks HMAC; identical JSON has different valid tags per byte stream |
| **B. Sign decoded body bytes** | Decode content coding then SHA-256 post-decode data | Allows different compressed representations to share a digest | Must decompress **before MAC** under strict bounds; prone to middleware mismatches and resource exhaustion |
| **C. Sign canonical media representation** | Decompress, parse, canonically serialize (e.g., JSON per spec) then hash | Stable across whitespace/serialization differences | Complex; requires strict normalization of numbers, Unicode, field order, duplicate keys, encodings; parser differential risk |

Do not switch from Strategy A to B simply because HMAC fails: that is **changing the security protocol**, not a harmless bug fix.

**This lesson chooses Strategy A** for the illustrative `hmac-content-encoding-v1` contract. The body digest is computed from **encoded representation bytes received by the verifier after HTTP transfer framing**, prior to any content decoding.

### 4.1. Implications of Strategy A

Sender:

~~~text
1. JSON serialize (UTF-8) into rawJsonBytes
2. If using gzip: encodedBytes = gzip(rawJsonBytes)
   Otherwise: encodedBytes = rawJsonBytes
3. SHA-256(encodedBytes) -> lowercase hex
4. Build canonical request with method, target, Content-Type,
   Content-Encoding, client ID, key ID, timestamp, nonce, body hash
5. HMAC-SHA-256(secret, canonical UTF-8 bytes)
6. Send EXACT encodedBytes with signed headers and signature
~~~

Receiver:

~~~text
1. HTTP parser validates framing and provides encodedBytes after transfer decoding
2. Cap encodedBytes size and validate signed headers
3. Validate client/key/audience, timestamp, and canonical request
4. Compute SHA-256 on encodedBytes BEFORE decompressing
5. Compare HMAC tag canonically, then atomically reserve nonce
6. Only after authentication: gzip-decode if header specifies,
   enforce decoded size limit, parse JSON, and run authorization/business logic
~~~

**Never** use decoded JSON from a request body deserializer to reconstruct SHA-256 when the contract requires encoded bytes. That loses original bytes and creates two divergent notions of "signed request" versus "processed request."

### 4.2. A byte-level example

~~~text
Original document bytes:  {"x":1}
Without encoding:         UTF-8 bytes -> SHA-256(U)
With gzip:                 gzip bytes -> SHA-256(G)
Content-Encoding absent:  signed encoding field = ""
Content-Encoding gzip:    signed encoding field = "gzip"
~~~

Even though `gunzip(G) = U`, the two canonical requests differ in both the **encoding field** and the **body digest**. Therefore, the sender must never sign raw JSON and transmit gzip bytes under `Content-Encoding: gzip`, or vice versa.

## 5. HTTP signing contract `hmac-content-encoding-v1`

The example picks an **explicit version** so the lab remains independent of other APIs' rules. This is not a default RFC 9421 format.

### 5.1. Canonical components

| Line | Field | Illustrative contract rule |
|---|---|---|
| 1 | Version | Literal `hmac-content-encoding-v1` |
| 2 | HTTP method | Example supports only `POST`; never altered when signing |
| 3 | Raw request target | Encoded path/query per contract, e.g., `/v1/orders?mode=preview` |
| 4 | Content-Type | Accepts `application/json`, OWS-trimmed and lowercased |
| 5 | Content-Encoding | **Header absent** ⇒ empty line; single `gzip` ⇒ literal `gzip`, case/OWS normalized |
| 6 | Client ID | `X-Client-Id`, provisioned and signed |
| 7 | Key ID | `X-Key-Id` to look up client/audience secret, signed |
| 8 | Timestamp | `X-Timestamp`, canonical decimal Unix seconds |
| 9 | Nonce | `X-Nonce`, unpadded Base64URL of 16–32 random bytes |
| 10 | Body digest | Lowercase hex SHA-256 of **encoded request content bytes** |

Join lines with **LF** (`\n`), **no trailing LF**, and UTF-8 encode the canonical string. The tag is **full 32-byte HMAC-SHA-256**, carried in `X-Signature` as unpadded Base64URL (43 characters).

In this example, `Content-Type: application/json; charset=UTF-8` is rejected because the contract accepts only exact `application/json`. This is an **intentional limitation** to reduce distracting detail; real APIs may support media-type parameters with separately documented and tested parsing/canonicalization.

### 5.2. Sample gzip request

~~~http
POST /v1/orders?mode=preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-sha256>

<gzip-binary-data>
~~~

**10-line** canonical request:

~~~text
hmac-content-encoding-v1
POST
/v1/orders?mode=preview
application/json
gzip
merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-gzip-bytes>
~~~

The last line is a **placeholder**, since the digest depends on the exact gzip bytes. Never copy the bracketed literal into a signature; hash the gzip byte array created for this request.

### 5.3. When the request has no `Content-Encoding`

~~~http
POST /v1/orders?mode=preview HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-17
X-Key-Id: key-2026-11
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
X-Signature: <base64url-hmac-sha256>

{"orderId":"o-123"}
~~~

The canonical string has an **empty fifth line**:

~~~text
hmac-content-encoding-v1
POST
/v1/orders?mode=preview
application/json

merchant-17
key-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-raw-json-bytes>
~~~

If the request has **no body**, the SHA-256 of 0 bytes is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

**Do not confuse:** a body without content coding **does not mean** an empty body. A request with raw JSON bytes and no `Content-Encoding` still hashes the full actual JSON bytes. Likewise, a **gzip representation of empty content** has a non-empty encoded byte array due to gzip headers/trailers; `gzip(empty)` has a different digest from 0 bytes.

### 5.4. Additional signed fields and audience

The sample contract places Content-Type/Encoding, method, target, and body hash into the signature. It **does not include `Host`** in the signed string. To prevent signatures from applying across services, the server must bind client/key IDs to **service audience/environment** in the key store; if needed, include an audience/authority from a trusted source in a new canonical request version.

A signature protects only the signed components. If an unsigned header such as `X-Mode` alters business behavior, either add it to the signing contract or eliminate its effect.

## 6. `Content-Encoding` at gateways and trust boundaries

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as Gateway / Reverse Proxy
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Business Handler
    C->>C: Serialize JSON, gzip, and sign encoded bytes
    C->>G: HTTPS + Content-Encoding:gzip + signature
    G->>G: May decompress/transcode coding
    G->>V: Target, headers, encoded body at verifier
    V->>K: Look up secret by client/keyId/audience
    K-->>V: Secret and key status
    V->>V: Validate headers, timestamp, and HMAC over encoded bytes
    V->>N: Atomic nonce reservation
    N-->>V: Success
    V->>B: Bounded gzip decode, check authorization, and process
~~~

### 6.1. Transformations to test

| Infrastructure behavior | What happens to HMAC under Contract A | Proper handling |
|---|---|---|
| Proxy preserves `Content-Encoding` and encoded bytes | Tag verifies successfully | Configure raw body passthrough, verify byte extraction point |
| Gateway **decompresses gzip** and strips `Content-Encoding` | Body digest and encoding field change | **Verify before decompression** or redesign security boundary |
| Gateway decompresses then **recompresses gzip** | Gzip bytes may differ despite identical JSON | Never auto-re-gzip before verification; verify at edge if needed |
| Proxy normalizes case `GZIP` → `gzip` | E.g., field normalization; canonical text unchanged | Fine if single header and body bytes unchanged |
| Proxy adds `Content-Encoding: gzip` without compressing | Tag/semantics change, content likely fails | Reject; do not "fix" by stripping header in canonical |
| Proxy strips gzip header while keeping gzip bytes | Receiver fails to decode, MAC differs | Reject or fix proxy configuration |
| Multiple values `gzip, br` or duplicate header | Outside sample contract | Reject; do not pick last/first |
| HTTP/1.1 chunked → HTTP/2 DATA frames | Framing differs yet representation bytes remain identical | Hash bytes **after transfer framing**, not chunk markers |
| Reverse proxy rewrites path/query | Canonical target differs | Verify at right boundary or use trusted original target |
| WAF parses and re-serializes body | JSON data equivalent yet bytes differ | Do not re-serialize body before MAC, or change contract |
| Alters `Content-Type` after signing | Canonical text differs, parser may change | Do not omit `Content-Type` from signed fields |

### 6.2. Choosing the verification point

**Architecture 1: verify at the edge, before transforms.** The gateway's HMAC verifier accesses exact encoded bytes and original target. After verification, the gateway may decode and forward the verified principal to the backend across a trusted boundary. If the gateway merely forwards a "verified" header that the backend accepts from the Internet, attackers can forge that header. Strip external headers, authenticate internal gateway hops, and secure communication.

**Architecture 2: backend verifies directly.** The proxy must **preserve the encoded representation**, signed headers, and target per contract. The HMAC filter must run **before** decompress/deserializer middleware that discards raw bytes. If upstream already transformed the body, original gzip bytes cannot be reliably reconstructed from decompressed JSON.

Never trust `X-Original-URI`, `X-Original-Content-Encoding`, or `X-Forwarded-*` sent by Internet clients. A trusted proxy must generate metadata itself after stripping client-supplied values and securing the proxy → backend connection; such metadata does not replace signature verification at the proper boundary.

### 6.3. `Content-Length` and the risk of misreading data

For a gzip request:

~~~text
JSON raw length:       300 bytes
Gzip encoded length:   140 bytes   (illustrative)
Content-Length:        140        (if HTTP/1.1 uses this header)
Body bytes to sign:    140 gzip bytes
Body after gunzip:     300 JSON bytes
~~~

Never treat `Content-Length` as the **decoded body length**, and never assume `Content-Length: 0` equates to a gzip stream representing an empty body. This header belongs to HTTP message framing and must be validated consistently alongside transfer framing; conflicting `Content-Length` / `Transfer-Encoding` must be handled safely by the HTTP stack to prevent request smuggling.

## 7. Java 17: signing encoded gzip bytes and verifying before decompression

The following program runs **with JDK 17+ only**, without Gradle/JUnit. It accepts **absent `Content-Encoding`** or **a single `gzip` coding**, snapshots the body array on request creation, builds the canonical request, signs HMAC, and decompresses only after `verifyMac` succeeds. The decoder enforces a decoded byte limit to illustrate mitigating compression bombs.

### 7.1. Standalone source code

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ContentEncodingHmacDemo {
    private static final String VERSION = "hmac-content-encoding-v1";
    private static final String ALG = "HmacSHA256";
    private static final int MAX_ENCODED_BYTES = 128 * 1024;
    private static final int MAX_DECODED_BYTES = 64 * 1024;

    private ContentEncodingHmacDemo() {}

    public record Request(
            String method,
            String rawTarget,
            String contentType,
            String contentEncoding,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) {
        public Request {
            if (bodyBytes == null) {
                throw new IllegalArgumentException("Missing body bytes");
            }
            bodyBytes = bodyBytes.clone();
        }
        @Override
        public byte[] bodyBytes() {
            return bodyBytes.clone();
        }
    }

    // null = absent header; do not merge "identity" into absent.
    public static String canonicalEncoding(String header) {
        if (header == null) return "";
        if (header.length() > 64
                || header.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Encoding");
        }
        String normalized = header.trim().toLowerCase(Locale.ROOT);
        if (!"gzip".equals(normalized)) {
            throw new IllegalArgumentException("Unsupported coding");
        }
        return normalized;
    }

    private static String asciiToken(String value, int max) {
        if (value == null || value.isEmpty() || value.length() > max
                || value.chars().anyMatch(c -> c < 0x21 || c > 0x7E)) {
            throw new IllegalArgumentException("Bad signed field");
        }
        return value;
    }

    public static byte[] canonicalBytes(Request request)
            throws GeneralSecurityException {
        if (request == null || !"POST".equals(request.method())) {
            throw new IllegalArgumentException("Only POST is supported");
        }
        if (!asciiToken(request.rawTarget(), 2048).matches(
                "/v1/orders(?:/[A-Za-z0-9_-]{1,64})?"
              + "(?:\\?mode=(?:preview|commit))?")) {
            throw new IllegalArgumentException("Bad request target");
        }
        String rawType = request.contentType();
        if (rawType == null || rawType.length() > 128
                || rawType.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String type = rawType.trim().toLowerCase(Locale.ROOT);
        if (!"application/json".equals(type)) {
            throw new IllegalArgumentException("Unsupported media type");
        }
        String encoding = canonicalEncoding(request.contentEncoding());
        String client = asciiToken(request.clientId(), 64);
        String keyId = asciiToken(request.keyId(), 64);
        String time = asciiToken(request.timestamp(), 20);
        String nonce = asciiToken(request.nonce(), 43);
        if (!client.matches("[A-Za-z0-9_-]+")
                || !keyId.matches("[A-Za-z0-9_-]+")
                || !time.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException("Invalid metadata");
        }

        final byte[] nonceBytes;
        try {
            nonceBytes = Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException("Invalid nonce", e);
        }
        if (nonceBytes.length < 16 || nonceBytes.length > 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(nonceBytes).equals(nonce)) {
            throw new IllegalArgumentException("Invalid nonce encoding");
        }

        byte[] encoded = request.bodyBytes();
        if (encoded.length > MAX_ENCODED_BYTES) {
            throw new IllegalArgumentException("Encoded body too large");
        }
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(encoded));

        String canonical = String.join("\n",
                VERSION,
                request.method(),
                request.rawTarget(),
                type,
                encoding,
                client,
                keyId,
                time,
                nonce,
                bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] input)
            throws GeneralSecurityException {
        if (secret == null || secret.length != 32 || input == null) {
            throw new IllegalArgumentException("Bad key/message");
        }
        Mac mac = Mac.getInstance(ALG);
        mac.init(new SecretKeySpec(secret, ALG));
        return mac.doFinal(input);
    }

    public static String sign(Request request, byte[] secret)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(hmac(secret, canonicalBytes(request)));
    }

    // Verifies MAC only. Key status, clock, nonce store live in receiver layer.
    public static boolean verifyMac(Request request, byte[] secret,
                                    String signature)
            throws GeneralSecurityException {
        if (signature == null || signature.length() != 43) return false;
        final byte[] received;
        try {
            received = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (received.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(received).equals(signature)) {
            return false;
        }
        byte[] expected = hmac(secret, canonicalBytes(request));
        return MessageDigest.isEqual(expected, received);
    }

    public static byte[] gzip(byte[] source) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(output)) {
            gz.write(source);
        }
        return output.toByteArray();
    }

    // Call ONLY AFTER MAC, timestamp, and nonce succeed.
    // Input size is bounded, and decoded output has its own quota.
    public static byte[] decodeLimited(Request request)
            throws IOException {
        String encoding = canonicalEncoding(request.contentEncoding());
        byte[] encoded = request.bodyBytes();
        if (encoded.length > MAX_ENCODED_BYTES) {
            throw new IllegalArgumentException("Encoded body too large");
        }
        if (encoding.isEmpty()) {
            if (encoded.length > MAX_DECODED_BYTES) {
                throw new IllegalArgumentException("Plain body too large");
            }
            return encoded;
        }
        ByteArrayOutputStream decoded = new ByteArrayOutputStream();
        try (GZIPInputStream input = new GZIPInputStream(
                new ByteArrayInputStream(encoded))) {
            byte[] buffer = new byte[4096];
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (decoded.size() + n > MAX_DECODED_BYTES) {
                    throw new IllegalArgumentException(
                            "Decoded body too large");
                }
                decoded.write(buffer, 0, n);
            }
        }
        return decoded.toByteArray();
    }

    private static void require(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    private static void expectInvalid(Runnable runnable) {
        boolean rejected = false;
        try {
            runnable.run();
        } catch (IllegalArgumentException ex) {
            rejected = true;
        }
        require(rejected, "Expected rejected input");
    }

    public static void main(String[] args)
            throws GeneralSecurityException, IOException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Demo key only.
        byte[] rawJson = ("{\"orderId\":\"o-123\","
                + "\"amount\":150000}").getBytes(StandardCharsets.UTF_8);
        byte[] compressed = gzip(rawJson);

        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp = Long.toString(Instant.now().getEpochSecond());

        Request original = new Request(
                "POST", "/v1/orders?mode=preview",
                "application/json", "gzip",
                "merchant-17", "key-2026-11",
                timestamp, nonce, compressed);

        String signature = sign(original, secret);
        require(verifyMac(original, secret, signature), "Valid gzip MAC");
        require(Arrays.equals(rawJson, decodeLimited(original)),
                "Decoded JSON must match");

        // Mutate gzip MTIME metadata; still decompresses to identical JSON.
        byte[] gzipVariant = compressed.clone();
        gzipVariant[4] = (byte) (gzipVariant[4] ^ 0x01);
        Request sameJsonDifferentGzip = new Request(
                original.method(), original.rawTarget(),
                original.contentType(), original.contentEncoding(),
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(), gzipVariant);
        require(Arrays.equals(rawJson, decodeLimited(sameJsonDifferentGzip)),
                "Gzip variant still decodes to the same JSON");
        require(!verifyMac(sameJsonDifferentGzip, secret, signature),
                "Changed encoded bytes must fail MAC");

        // Same compressed bytes yet drop Content-Encoding:
        // MAC must not be accepted.
        Request removedCoding = new Request(
                original.method(), original.rawTarget(),
                original.contentType(), null,
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(), compressed);
        require(!verifyMac(removedCoding, secret, signature),
                "Changed Content-Encoding must fail");

        Request changedTarget = new Request(
                original.method(), "/v1/orders?mode=commit",
                original.contentType(), original.contentEncoding(),
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(), compressed);
        require(!verifyMac(changedTarget, secret, signature),
                "Changed request target must fail");

        Request plain = new Request(
                original.method(), original.rawTarget(),
                original.contentType(), null,
                original.clientId(), original.keyId(),
                original.timestamp(), original.nonce(), rawJson);
        require(verifyMac(plain, secret, sign(plain, secret)),
                "Plain JSON with own signature must pass");
        require(!sign(plain, secret).equals(signature),
                "Plain and gzip signatures must differ");
        require(Arrays.equals(rawJson, decodeLimited(plain)),
                "Plain body must not be decompressed");

        require("gzip".equals(canonicalEncoding(" GZIP ")),
                "Content coding token case/OWS");
        expectInvalid(() -> canonicalEncoding("identity"));
        expectInvalid(() -> canonicalEncoding("gzip, br"));
        expectInvalid(() -> canonicalEncoding("gzip\r\nx: y"));

        System.out.println("PASS content-encoding HMAC/gzip checks");
    }
}
~~~

Save the code in `ContentEncodingHmacDemo.java` and run:

~~~bash
javac ContentEncodingHmacDemo.java
java ContentEncodingHmacDemo
~~~

Expected output:

~~~text
PASS content-encoding HMAC/gzip checks
~~~

### 7.2. What do the test results prove?

1. A gzip request signed over encoded bytes and verified with the same secret yields a valid MAC.
2. `gzipVariant` alters **one MTIME byte in the gzip header**, still decompressing to **the exact same JSON bytes**, yet the original MAC **no longer matches**. This is the exact distinction between byte identity and semantic equivalence.
3. Keeping the gzip body while **dropping `Content-Encoding`** alters the canonical encoding line: the MAC does not match.
4. Changing raw request target `mode=preview` to `mode=commit` while keeping the old tag: the MAC does not match.
5. Sending uncompressed JSON can have its **own** valid HMAC under the contract, but cannot reuse the gzip representation's signature.
6. Only absent `Content-Encoding` or `gzip` is supported; explicit `identity` or multiple codings are rejected.

**Limitations:** the sample does not implement an HTTP server/filter, timestamp/nonce store, or key-state lookup. It also allows only a narrow set of raw targets and a simple `Content-Type`. Production systems must handle duplicate HTTP headers, pre-buffer body sizing, HTTP framing, proxies, charset/media-type parameters, and full authentication/authorization.

### 7.3. Why must decompression be bounded?

A tiny gzip payload can expand into a huge amount of data. If an application automatically decompresses before imposing limits, an attacker can exhaust RAM/CPU (**compression bomb**). Multiple layers of limits are needed:

- **Maximum encoded size** before buffering or computing the digest.
- **Maximum decoded size** checked against the actual bytes read from the decoder.
- Limits on **time/CPU**, nested content codings (e.g., allow only one), request rate, and concurrency.
- Verification of **CRC/trailer/gzip integrity**, truncated data, illegal gzip members, and invalid content formatting.
- Controls on **compression ratio** and inputs causing high CPU load if required by the threat model.
- Prevent decoded content from being used before full MAC/anti-replay/authorization, unless under a dedicated trust-boundary design.

In the example, `decodeLimited` caps total output and input bytes, yet **does not replace** timeouts, request rate limits, and server resource controls.

## 8. Test matrix: algorithm, body, and gateway

### 8.1. Unit tests by content coding

| Test | Input / action | Expected |
|---|---|---|
| Plain JSON | No `Content-Encoding`, hash raw JSON bytes | Valid HMAC when signed properly |
| Gzip JSON | `Content-Encoding` gzip, hash gzip bytes | Valid HMAC when signed properly |
| Same JSON, different gzip metadata | Gzip variant keeping old tag | **MAC fail** |
| Gzip body, gzip header stripped | Keep body, keep tag | **MAC fail** |
| Plain body, gzip header added | Keep body, keep tag | **MAC fail**, decoder may reject |
| `Content-Encoding: GZIP` | Same bytes, normalized token `gzip` | Can produce same MAC per contract |
| Explicit `identity` | Outside contract | Reject |
| `gzip, br` | Multiple codings | Reject |
| Unknown coding `zstd` | Unsupported in contract | Reject |
| Duplicate `Content-Encoding` header | Ambiguous parser input | Reject |
| Truncated/bad-CRC gzip with valid HMAC from keyed client | Fails to decompress/parse | Reject in decoder after auth |
| Raw body too large | Exceeds max encoded size | Reject before processing |
| Decoded body too large | Gzip bomb exceeds max decoded size | Reject by limit |
| Signed raw JSON yet sent gzip bytes | Body digest differs | MAC fail |
| Signed gzip bytes yet verifier hashes decoded JSON | Contract disagreement test | Incompatible; fix pipeline |
| `Content-Type` changed from JSON to another type | Keep old tag | MAC fail or reject media type |
| Path/query/method altered | Keep old tag | MAC fail or reject raw target |
| Malformed Base64URL signature | Wrong tag length/encoding | Reject |

### 8.2. Golden fixtures to preserve

To avoid false-green tests, create fixtures containing these fields:

~~~text
algorithm=HmacSHA256
contractVersion=hmac-content-encoding-v1
clientId=merchant-test
keyId=k1
method=POST
rawTarget=/v1/orders?mode=preview
contentType=application/json
contentEncoding=gzip
encodedBodyBase64=<base64-of-fixed-gzip-bytes>
expectedBodySha256Hex=<sha256-of-decoded-encodedBodyBase64>
expectedCanonicalText=<exact-10-lines>
expectedMacHex=<HMAC-with-test-key-over-canonical-UTF8>
~~~

Expected canonical text and HMAC must be generated/verified by an **independent implementation** or vetted vectors, never merely by calling sign and verify from the same library. The gzip payload must be stored as a **fixed byte array** (e.g., Base64), never re-gzipped across toolchains on every CI run while expecting the digest to match. Include RFC 4231 vectors to verify `HmacSHA256` independently.

### 8.3. Integration tests through proxy/gateway

Run the following cases through a production-like path:

~~~text
Client -> TLS endpoint -> CDN/WAF -> gateway
       -> HTTP server -> HMAC filter -> content decoder
       -> JSON parser -> authorization -> business
~~~

For each case, record in **non-sensitive** fixtures/test logs:

1. Encoded body bytes + SHA-256 at the sender.
2. Encoding header, body bytes, and body hash at the **exact HMAC verifier point**.
3. Post-decode content bytes and the JSON object actually seen by the handler.
4. Route/target, principal, key state, timestamp/nonce, and authorization decision.
5. Whether the gateway auto-decompresses, recompresses, changes `Content-Length`, converts to HTTP/2, or rewrites the URI.

When a mismatch occurs, **never drop `Content-Encoding` from the signature "to make it work"**: first identify which component changed bytes after the sender signed. If the gateway must transform content, place authentication before the transform point and design a transparent internal trust boundary.

## 9. Timestamp, nonce, and key rotation independent of compression

A request whose gzip bytes are validly signed can still be **replayed**, because an attacker can copy the exact encoded body, headers, and tag.

### 9.1. Receiver pipeline

~~~mermaid
flowchart TD
    A["Receive request + encoded body"] --> B["Check framing, limits, and signed headers"]
    B --> C["Look up secret by clientId/keyId/audience"]
    C --> D{"Key allowed to verify?"}
    D -- No --> X["Reject"]
    D -- Yes --> E["Check timestamp within window"]
    E --> F["Canonical method/target/Content-Encoding/body hash"]
    F --> G{"Valid HMAC?"}
    G -- No --> X
    G -- Yes --> H["Atomically reserve nonce"]
    H --> I{"Fresh nonce?"}
    I -- No --> X
    I -- Yes --> J["Decode Content-Encoding within limits"]
    J --> K["Parse JSON, establish principal, and authorize"]
~~~

Illustrative conditions:

~~~text
nowSeconds - 300 <= signedTimestamp <= nowSeconds + 300
nonceScope = (clientId, keyId, audience, nonce)
atomically reserve nonce after MAC succeeds
TTL covers the entire time the timestamp can remain valid
~~~

With a ±300-second window, a TTL of roughly 600 seconds from reservation can fit the example policy. The nonce store must be **shared across nodes** and use an atomic primitive (e.g., equivalent to `SET key 1 NX EX 600` in Redis). Never do `GET` then `SET`; two concurrent requests can both pass. If the nonce store is unavailable and replay protection is required, **fail closed**.

### 9.2. Key rotation

| Key state | Behavior |
|---|---|
| `ACTIVE` | Can verify requests with corresponding secret |
| `VERIFY_ONLY` | Verifies only during an approved transition window |
| `REVOKED` | Reject even if gzip body and MAC are mathematically valid |
| Key ID belonging to another client/audience | Reject; never try another tenant's secret |
| Non-existent Key ID | Reject; never fall back to a default secret |

Never share a stateful `Mac` across requests/threads. Each HMAC computation calls `Mac.init` with the exact key record's secret; `Mac.reset()` does not change keys. Rotation does not permit silently switching from signing encoded bodies to decoded bodies; that is a **protocol version change** requiring negotiation/rollout and separate tests.

## 10. Authentication and authorization after content decoding

Suppose merchant 17 holds a valid secret and signs a gzip payload containing:

~~~json
{"orderId":"order-99","action":"refund","amount":150000}
~~~

The server decompresses the JSON and finds that `order-99` belongs to merchant 42:

~~~text
Authentication:
    principal = merchant-17
    method = POST
    target = /v1/orders?mode=preview
    contentEncoding = gzip
    signedEncodedBody = verified
    nonce = fresh

Authorization:
    action = orders:refund
    resource = order-99
    resourceOwner = merchant-42
    principal = merchant-17
    decision = DENY
~~~

A valid MAC proves **the signed request was not modified under the contract**, not that merchant 17 is authorized to refund order 99. The business handler must verify **principal, action, resource, and owner/tenant**, even after the body is decompressed and JSON parsed.

If JSON contains duplicate keys, differing number forms, or ambiguous data types, the application needs parser/validation policies to prevent two layers from interpreting differently. Signing encoded bytes ensures those bytes are protected, but **does not itself guarantee unique JSON semantics**.

## 11. Common mistakes

1. **Confusing `Content-Encoding` with `Content-Type`:** gzip is a content coding, not a media type.
2. **Confusing `Content-Encoding` with `Transfer-Encoding`:** chunked framing is not equivalent to gzip representation.
3. **Using `Accept-Encoding` to infer request body encoding:** that header concerns coding selection for the response.
4. **Hashing decoded JSON when the sender signed gzip bytes:** verifier uses the wrong message.
5. **Recompressing JSON before verifying:** gzip output can differ in bytes despite equivalent content.
6. **Omitting `Content-Encoding` from signature:** an attacker can alter how the server interprets the exact same body bytes.
7. **Accepting explicit `identity` automatically:** diverges from an absent-header contract unless declared equivalent.
8. **Allowing multiple `Content-Encoding` values and sorting them:** coding order is meaningful and cannot be sorted arbitrarily.
9. **Unbounded decompression:** exposes the system to compression bombs or resource exhaustion.
10. **Verifying after middleware already decoded:** raw encoded bytes may already be lost.
11. **Testing only directly against the app:** misses gateways auto-decompressing/recompressing or altering HTTP framing.
12. **Assuming HMAC prevents replay:** requires signed timestamp/nonce and an atomic store.
13. **Assuming a valid MAC permits any action:** requires resource-level authorization after decoding.

## 12. Practice exercises

**Exercise 1 — Five concepts:** A POST request has `Content-Type: application/json`, `Content-Encoding: gzip`, `Accept-Encoding: br`, and `Transfer-Encoding: chunked` in HTTP/1.1. Explain each field's role and identify which bytes enter SHA-256 under `hmac-content-encoding-v1`.

**Exercise 2 — Gzip variants:** The same JSON is compressed into two valid gzip streams with different metadata. When the signer hashes encoded bytes, must the two signatures be equal? How must the contract change to treat them as equivalent?

**Exercise 3 — Identity vs gzip:** Compare a request without `Content-Encoding` against `Content-Encoding: identity` and `Content-Encoding: gzip`. Which cases does this lesson's contract accept?

**Exercise 4 — Gateway decompression:** The client signs a gzip body, and the gateway auto-decompresses it to JSON and strips the gzip header before the backend. Why does backend HMAC fail? Design an appropriate verification point.

**Exercise 5 — Content-Length:** An encoded gzip body is 140 bytes long and decompresses to 300 bytes. In HTTP/1.1 with `Content-Length`, which length does this field describe? Why should it not serve as the decoded size limit?

**Exercise 6 — Compression bomb:** An attacker holding a valid key sends a small gzip body that decompresses into massive data. At which step should it be blocked, what limits should be set, and why is an encoded-size limit insufficient?

**Exercise 7 — Replay:** A gzip request with a valid MAC is replayed with the same nonce and timestamp. What must happen? Why are gzip/`Content-Encoding` unrelated to freshness?

**Exercise 8 — Authorization:** Merchant A has a valid HMAC signature for compressed JSON requesting a refund on Merchant B's resource. After decompression, which layer must reject it and based on what data?

## 13. Conclusion

**Content encoding is an element of the HTTP request content's byte representation**, so it must be designed together with **body canonicalization** and HMAC signatures. The most important rule is choosing clearly whether to **sign encoded bytes or decoded bytes**, including `Content-Encoding` in the contract, and testing every layer that can alter representation. The illustrative contract signs **gzip bytes prior to decompression**, verifies both the encoding field and the body digest, and only then decodes within bounds. Complete protection also requires key rotation management, timestamp/nonce replay protection, proxy/gateway testing, and **independent authorization against actual resources**.

**References:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): content codings, `Content-Encoding`, `Content-Type`, and `Content-Length`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing and `Transfer-Encoding`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 message semantics and DATA frames.
- [RFC 1952 — GZIP File Format Specification](https://www.rfc-editor.org/rfc/rfc1952): gzip header, MTIME, compressed data, and trailer.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed-hash message authentication.
- [RFC 4231 — Test Vectors for HMAC-SHA-256](https://www.rfc-editor.org/rfc/rfc4231): independent vector verification for HMAC.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): content/representation digest fields, distinct from keyed MACs.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard for signing HTTP components; `hmac-content-encoding-v1` in this lesson is a **pedagogical contract**, not inherently RFC 9421 compliant.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): standard JCA HMAC API.
- [Java SE 17 — GZIPInputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPInputStream.html): gzip stream decoding; applications must enforce output limits themselves.
