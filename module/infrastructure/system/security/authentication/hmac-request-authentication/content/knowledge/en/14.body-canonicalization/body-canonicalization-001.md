# Body bytes: Determining the exact HTTP body bytes before HMAC signing

In HMAC HTTP request authentication, **body bytes** are the request content bytes selected as input to the signing contract. A seemingly harmless change — adding a newline character, changing JSON key order, changing UTF-8 encoding, decompressing the body, or parsing and re-serializing it — can change the bytes and cause the HMAC signature to mismatch. More seriously, if the verifier signs one byte sequence while the backend processes **different** content, the signature may no longer bind the intended business action.

The **Body bytes** lesson belongs to the **Body canonicalization** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module's goal is to design HTTP request authentication using a **shared secret**, a canonical request combining method, URI, headers, or body according to the signing contract; practicing signature verification, replay protection using timestamp/nonce, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**. The focus here is the practical question: **"Which exact body bytes are signed, verified, and processed?"**

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **HTTP content bytes**, transfer framing, content coding, Java `String`, JSON objects, and digest values in a canonical request.
2. Explain why HMAC should use **raw content bytes under an explicit contract**, rather than accidentally signing re-serialized JSON or a proxy-modified body.
3. Design an HMAC-SHA256 protocol version that includes the SHA-256 of raw body bytes and relevant headers, with rules for empty bodies, `Content-Type`, and `Content-Encoding`.
4. Write Java 17 code using `MessageDigest`, `Mac`, `byte[]`, and `MessageDigest.isEqual`; read the body through an HTTP adapter without implicit transformation.
5. Diagnose mismatches across gzip, chunked transfer, charset, newline, BOM, whitespace, and middleware that reads the body multiple times.
6. Test end-to-end through a gateway, combining replay prevention, key rotation, and authorization.

## 2. At which layer are "body bytes"?

Look at HTTP/1.1:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BK-42","quantity":2}
```

What the client wants to sign in this example is the byte sequence representing the JSON content:

```text
7b 22 73 6b 75 22 3a 22 42 4b 2d 34 32 22 2c 22
71 75 61 6e 74 69 74 79 22 3a 32 7d
```

These are the 28 UTF-8/ASCII bytes of the string `{"sku":"BK-42","quantity":2}`, **with no trailing CRLF at the end of the body**. In an HTTP example displayed in a code block, spacing after the header section and any newline added by an editor **are not definitive proof** of the bytes actually sent. When signing for real, you must hash the `byte[]` that the HTTP client actually transmits.

### Objects commonly conflated as "body"

| Concept | Example | Is it V1 signing input? |
| --- | --- | --- |
| **Wire bytes** | TCP/QUIC frames, chunk sizes, chunk-separating CRLF. | **No**, this also includes protocol framing; changes across HTTP versions. |
| **HTTP content bytes** | Bytes after the HTTP stack decodes framing/transfer coding. | **Yes**, this is V1 input when `Content-Encoding` is absent. |
| **Content-coded bytes** | Still-compressed gzip data when `Content-Encoding: gzip` is present. | **V1 rejects** because content coding is unsupported; another protocol must explicitly define when to hash. |
| **Decoded/decompressed body** | Bytes produced after gzip decompression. | Not V1's source; if used for another version, metadata must be signed and handled consistently. |
| **Java `String` of the body** | `new String(body, UTF_8)`. | Do not use as the signing source, because decode/encode can alter bytes or handle errors differently. |
| **Parsed JSON object** | `Map<String,Object>`. | Do not use as V1's signing source; objects do not preserve whitespace/order/representation. |
| **SHA-256 digest of the body** | 32 digest bytes or 64 hex characters. | The digest is placed into the canonical request; the digest itself **is not the HMAC**. |

**Precise definition for this lesson:** `bodyBytes` are the **HTTP content octets after HTTP transport has stripped framing/transfer coding, before any content-coding decompression, charset decoding, normalization, and parsing**. However, for clarity of control, **HMAC-SHA256-V1 in this lesson only accepts requests without `Content-Encoding`**; therefore, the content bytes are also the raw JSON body used by the parser.

This means that for HTTP/1.1 `Transfer-Encoding: chunked`, if the HTTP stack supports and parses it safely, **chunk sizes and CRLF framing must not be treated as part of the signed body**. HTTP/2/HTTP/3 have different framing, yet two requests with **the same content octets** must still produce the same body digest. On the other hand, a proxy that automatically converts content coding or re-serializes JSON, altering content bytes, must not silently pass through.

## 3. Which steps can alter body bytes?

A request typically passes through multiple layers:

```mermaid
flowchart TD
    A["Client creates byte[] and signs SHA-256(body)"] --> B["HTTP framing: chunked, HTTP/2 DATA, TLS"]
    B --> C["Edge / gateway receives and strips transfer framing"]
    C --> D{"Content-Encoding and body policy?"}
    D -->|V1: no Content-Encoding| E["Verifier obtains intact content bytes"]
    D -->|Unsupported encoding/compression| X["Reject before mutation"]
    E --> F["SHA-256(content bytes) → canonical request → HMAC"]
    F --> G{"HMAC + freshness + nonce valid?"}
    G -->|No| X
    G -->|Yes| H["Backend processes the exact verified bytes"]
    H --> I["Authorization and business processing"]
```

The operations below differ fundamentally in nature:

| Operation | Does it change body octets used for V1? | Notes |
| --- | --- | --- |
| Converting HTTP/1.1 chunked to HTTP/2 DATA frames, **without modifying content** | No | Framing may differ, content bytes remain unchanged. |
| Adding whitespace before `:` in JSON | **Yes** | JSON may have the same meaning, but bytes have changed. |
| Changing JSON property order | **Yes** | Do not rely on semantic equality of objects. |
| Changing `\n` to `\r\n` inside the body | **Yes** | One or two bytes differ. |
| Appending a trailing newline to the body | **Yes** | SHA-256 and HMAC change. |
| Converting escaped string `"\u0061"` to `"a"` | **Yes** | Same JSON value after parsing, but different byte sequence. |
| Unicode NFC/NFD normalization | **Possibly** | Characters look identical, but UTF-8 bytes differ. |
| Adding or stripping a UTF-8 BOM | **Yes** | Parsers may handle it differently; the contract must specify. |
| Decompressing `Content-Encoding: gzip` | Yes | Not accepted in V1; another version must choose one side of decompression. |
| Parser converts JSON to an object then re-serializes it | **Usually yes** | Key order, spacing, numbers, escapes, and encoding may change. |
| Reverse proxy rewrites URI while keeping the body unchanged | Does not change body | But the **canonical request** still changes if the raw URI is signed. |
| Adding or changing `Content-Length` without changing body bytes | Does not change body | Framing must be handled safely; V1 does not sign `Content-Length`. |

Separate the concerns: **bytes after HTTP framing** are the signed data, but **before business processing is allowed**, you must ensure the framework/backend actually receives and processes that exact content. If the gateway verifies on body A and forwards body B, a valid HMAC at the gateway does not prove body B is safe.

## 4. Semantically equivalent JSON does not mean identical bytes

Two request bodies:

```json
{"sku":"BK-42","quantity":2}
```

```json
{
  "quantity": 2,
  "sku": "BK-42"
}
```

may produce the same application object after a JSON parser reads them, yet differ completely at the byte level:

- The order of `sku` and `quantity` differs.
- Whitespace and newlines differ.
- The total byte count differs.
- SHA-256(raw bytes) differs; HMAC over the canonical request containing that digest also differs.

Even a single JSON string has multiple byte representations:

```text
{"name":"Café"}
{"name":"Caf\u00e9"}
{"name":"Cafe\u0301"}
```

In the example, the first two lines may produce the same Unicode string after JSON parsing, while the third line may be a combining character sequence in Unicode. However, **even if business logic treats them as equivalent**, V1 still signs the **actual UTF-8 bytes sent**, without normalizing JSON text.

### Be careful with object mapping

The following ways of building a body easily introduce discrepancies:

- The client signs `jsonObject.toString()`, while the HTTP library serializes the JSON object separately when sending.
- The client computes SHA-256 on a Java `String` using the **default charset**, while HTTP sends UTF-8.
- The server uses `request.getReader()` to read text and then calls `getBytes(UTF_8)` before computing the signature.
- The framework filters certain fields and reconstructs JSON before forwarding to the backend.
- Middleware parses and serializes using a different library, altering whitespace or key order.

**Rule:** If the contract is *raw bytes*, serialize **only once** to produce `byte[]`, and use **that exact byte array** for SHA-256 and for the HTTP body publisher. The receiver reads bytes from the HTTP stack at the verification point, hashes them directly, and passes the unmodified verified content to the parser/handler.

## 5. Empty body, JSON `null`, and empty object are three different things

This is a common trap when a client or server equates "no content" with "empty content."

| Transmitted body | UTF-8 bytes | SHA-256 |
| --- | --- | --- |
| **0 bytes** | Empty byte sequence | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `null` | `6e 75 6c 6c` | Different from the 0-byte digest. |
| `{}` | `7b 7d` | Different from both cases above. |
| `[]` | `5b 5d` | Different from `{}`. |
| A trailing LF character | `0a` | Different from 0 bytes. |

**An empty body still has a valid SHA-256**; you must not "omit the body hash line" when the body is 0 bytes if the contract specifies that the line is always present. However, a JSON endpoint may **disallow empty bodies** via business validation: that is a separate check from the hash algorithm. V1 allows the cryptographic layer to hash 0 bytes, whereas the `POST /v1/orders` endpoint requires valid JSON and can reject it at the business validation layer.

A useful independent check is:

```text
SHA-256("") =
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

SHA-256("abc") =
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

The quotation marks here only denote ASCII byte strings; they are **not** part of the hashed data.

### Bodies of `GET` and `DELETE`

Do not assume every HTTP method with an empty body or an arbitrary body has the same semantics. For endpoints that do not support request content on `GET` or `DELETE`, the contract should **reject unexpected bodies**, while defining the digest for a 0-byte body. Signing the exact body helps detect byte tampering, but **does not itself decide** whether the API permits that body.

## 6. V1 policy: sign raw body bytes, do not canonicalize JSON

Example contract for the ordering API `orders-api-prod`:

| Item | HMAC-SHA256-V1 Rule |
| --- | --- |
| Credential | `X-Key-Id` selects **one** ACTIVE shared secret matching the audience and environment. |
| Algorithm | JCA `HmacSHA256`, using the **full 32-byte tag**. |
| Method | Exactly `POST` (uppercase), not auto-converted to another form. |
| Request target | Exactly `/v1/orders` in origin-form for the illustrative endpoint. |
| Content-Type | Single header, exact value `application/json`; the body is interpreted as UTF-8 JSON at the parser layer. |
| Content-Encoding | **Must be absent**; V1 does not support compression or content coding. |
| Body | Content bytes after transfer framing, **before parsing or charset transformation**; maximum limit 64 KiB. |
| Body digest | SHA-256 of the **exact body `byte[]`**, written as 64 lowercase hex characters. |
| Timestamp | `X-Timestamp` UTC in valid format and signed; ±300-second window, evaluated against server clock. |
| Nonce | `X-Nonce` 128 random bits, Base64URL without padding; signed and single-use. |
| Canonical format | UTF-8, lines joined by LF (`\n`), no trailing LF. |
| Signature header | `X-Signature: v1=<standard padded Base64 of full HMAC-SHA256>`. |
| Audience | Fixed line `orders-api-prod` in the signed string; gateway verifies matching service/route. |

**Why forbid `Content-Encoding` in V1?** Because the question "hash compressed bytes or decompressed bytes?" becomes unambiguous: requests containing content-coded bytes are rejected. This also bounds complexity and the risk of oversized decompression (*decompression bomb*) on small JSON endpoints. If the system needs gzip, design a **separate version** that specifies the exact hash step, signs `Content-Encoding`, bounds compressed/decompressed sizes, and preserves data across the gateway.

### Example HTTP request

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_FULL_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

Canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_OF_SHA256_BODY_BYTES>
```

The `<...>` segments are **placeholders**. The client computes the digest from raw bytes, substitutes the final line, and signs:

\[
\begin{aligned}
d &= \operatorname{SHA256}(\mathrm{bodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalRequest\ containing\ hex}(d)),\\
t &= \operatorname{HMAC}_{\mathrm{SHA256}}(K,C),\\
\mathrm{signature} &= \texttt{v1=} \Vert \operatorname{Base64}(t).
\end{aligned}
\]

**Distinguishing the two hashes:** `SHA-256(body)` is an **unkeyed hash** and does not prove the client possesses the secret. `HMAC-SHA256(secret, canonicalBytes)` is a keyed MAC protecting the **body digest along with the other request components**. When the signature header is the HMAC of the canonical request containing the body digest, altering body bytes while keeping the old tag will be detected under standard cryptographic and credential-secrecy assumptions.

If an API omits the body digest from the canonical request, signing method/URI/headers **does not automatically protect the body**, even with a 256-bit HMAC. Conversely, signing only the body while omitting method/URI does not ensure the action and resource have not been altered. The contract must cover all components that affect business decisions.

## 7. Java 17: signing and verifying exact `byte[]`

The standalone example below uses `java.security.MessageDigest` to hash the body and `javax.crypto.Mac` to sign the canonical request. Note:

- The `rawBody` input is a **`byte[]`** already determined by the HTTP adapter to be valid content bytes, **not** a `String` re-encoded after parsing.
- The contract requires **`Content-Encoding` to be absent**; do not auto-detect or decompress.
- The signature uses standard padded Base64, and the full HMAC-SHA256 tag is **32 bytes** long.
- The example protects `byte[]` from external mutation after request construction using defensive copies.
- The program includes self-contained tests: valid body, body with added newline, reordered JSON body, modified target, and hash of a 0-byte body.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class BodyBytesHmacV1 {
    private static final String HMAC_ALGO = "HmacSHA256";
    private static final String AUDIENCE = "orders-api-prod";
    private static final String SIGNATURE_PREFIX = "v1=";
    private static final String TYPE = "application/json";
    private static final int MAX_BODY = 64 * 1024;

    private BodyBytesHmacV1() {}

    public record SignedRequest(
            String method,
            String rawTarget,
            String contentType,
            String contentEncoding, // V1 must be null: header absent.
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) {

        public SignedRequest {
            if (rawBody != null) {
                rawBody = rawBody.clone(); // Snapshot of signed bytes.
            }
        }

        @Override
        public byte[] rawBody() {
            return rawBody == null ? null : rawBody.clone();
        }
    }

    private static void validate(SignedRequest r) {
        if (r == null || !"POST".equals(r.method())
                || !"/v1/orders".equals(r.rawTarget())
                || !TYPE.equals(r.contentType())
                || r.contentEncoding() != null
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || r.timestamp() == null
                || !r.timestamp().matches(
                    "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                    + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || r.nonce() == null
                || r.rawBody() == null
                || r.rawBody().length > MAX_BODY) {
            throw new IllegalArgumentException("Invalid signed HTTP request");
        }

        try {
            Instant.parse(r.timestamp()); // Clock skew not checked here yet.
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("Invalid UTC timestamp", ex);
        }

        // Nonce: 16 random bytes, unpadded Base64URL representation.
        try {
            byte[] nonce = Base64.getUrlDecoder().decode(r.nonce());
            String canonicalNonce = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(nonce);
            if (nonce.length != 16 || !canonicalNonce.equals(r.nonce())) {
                throw new IllegalArgumentException("Invalid nonce");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce encoding", ex);
        }
    }

    public static String sha256Hex(byte[] rawBody)
            throws GeneralSecurityException {
        if (rawBody == null) {
            throw new IllegalArgumentException("Body must not be null");
        }
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(rawBody));
    }

    public static byte[] canonicalBytes(SignedRequest r)
            throws GeneralSecurityException {
        validate(r);
        String bodyHash = sha256Hex(r.rawBody());
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                AUDIENCE,
                r.method(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + bodyHash);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // Provisioning requirement for the example system.
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Invalid HMAC credential");
        }
        Mac mac = Mac.getInstance(HMAC_ALGO);
        mac.init(new SecretKeySpec(secret, HMAC_ALGO));
        return mac.doFinal(canonical);
    }

    public static String sign(byte[] secret, SignedRequest r)
            throws GeneralSecurityException {
        return SIGNATURE_PREFIX + Base64.getEncoder()
                .encodeToString(hmac(secret, canonicalBytes(r)));
    }

    public static boolean verify(
            byte[] activeSecret, SignedRequest received,
            String signatureHeader) throws GeneralSecurityException {
        if (signatureHeader == null
                || !signatureHeader.startsWith(SIGNATURE_PREFIX)
                || signatureHeader.length() != 47) { // "v1=" + 44 Base64 chars
            return false;
        }
        String encoded = signatureHeader.substring(SIGNATURE_PREFIX.length());
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getEncoder().encodeToString(supplied)
                        .equals(encoded)) {
            return false;
        }
        byte[] expected = hmac(activeSecret, canonicalBytes(received));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args) throws Exception {
        String emptyHash =
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855";
        String abcHash =
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
        if (!emptyHash.equals(sha256Hex(new byte[0]))
                || !abcHash.equals(
                    sha256Hex("abc".getBytes(StandardCharsets.US_ASCII)))) {
            throw new AssertionError("SHA-256 test vector mismatch");
        }

        byte[] testSecret = new byte[32];
        Arrays.fill(testSecret, (byte) 0x5a); // For tests only.
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        SignedRequest original = new SignedRequest(
                "POST", "/v1/orders", TYPE, null,
                "partner-a-202611", "2026-11-28T02:00:00Z",
                "Zq8DxKtUokcwPGNj3d_yvQ", body);

        String signature = sign(testSecret, original);
        if (!verify(testSecret, original, signature)) {
            throw new AssertionError("Valid raw body was rejected");
        }

        byte[] lineBreakBody = (
                "{\"sku\":\"BK-42\",\"quantity\":2}\n")
                .getBytes(StandardCharsets.UTF_8);
        SignedRequest changedWhitespace = new SignedRequest(
                original.method(), original.rawTarget(), TYPE, null,
                original.keyId(), original.timestamp(), original.nonce(),
                lineBreakBody);
        if (verify(testSecret, changedWhitespace, signature)) {
            throw new AssertionError("Changed body bytes were accepted");
        }

        byte[] reorderedJson = "{\"quantity\":2,\"sku\":\"BK-42\"}"
                .getBytes(StandardCharsets.UTF_8);
        SignedRequest changedOrder = new SignedRequest(
                original.method(), original.rawTarget(), TYPE, null,
                original.keyId(), original.timestamp(), original.nonce(),
                reorderedJson);
        if (verify(testSecret, changedOrder, signature)) {
            throw new AssertionError("Reordered JSON was accepted");
        }

        SignedRequest changedTarget = new SignedRequest(
                "POST", "/v1/orders/42", TYPE, null,
                original.keyId(), original.timestamp(), original.nonce(), body);
        try {
            verify(testSecret, changedTarget, signature);
            throw new AssertionError("Unallowed target was accepted");
        } catch (IllegalArgumentException expected) {
            // V1 only accepts exact /v1/orders.
        }

        // Defensive copy: mutating external byte array does not alter request.
        byte[] externalCopy = original.rawBody();
        externalCopy[0] = 0;
        if (!verify(testSecret, original, signature)) {
            throw new AssertionError("Body mutation changed the signed snapshot");
        }
        System.out.println("Body-bytes HMAC checks passed.");
    }
}
```

### Reading the example correctly

- `rawBody` is always a byte array; never call `new String(rawBody)` and re-extract bytes to hash.
- `sha256Hex` returns the digest as **64 lowercase hex characters**, whereas `Mac.doFinal` returns **32 raw MAC bytes**. The two values serve different purposes.
- `SignedRequest` snapshots the body in the record and returns defensive copies, preventing the caller from modifying bytes after computing the signature. For sensitive or high-volume data, buffer/stream design may differ, but **immutability of the authenticated bytes** must be guaranteed through processing.
- `verify` returns `false` when the signature header is invalid or the MAC differs; if the secret/provider fails, the exception propagates to the service layer to classify as a **credential/infrastructure error** rather than claiming the client signed incorrectly.
- Client and server sign the same **canonical string**, but in practice the receiver must construct those fields from the **request provided by the HTTP stack**, never trusting a pre-built canonical string sent by the client.

**Limitations:** This code focuses on how to sign body bytes. It **does not yet implement** a credential registry, timestamp window, nonce store, authorization, JSON parser, duplicate-header prevention, HTTP framing, request smuggling prevention, or proxy rewrite controls. These additional layers are mandatory in production systems.

## 8. Java HTTP client: sign the exact bytes you will send

In Java 17, good practice is to serialize JSON **once** into `byte[]`, use that array to sign, and use `BodyPublishers.ofByteArray` to send. If the client passes the object to another JSON serializer when sending, the signature may no longer match.

```java
// Client integration snippet; uri, timestamp, nonce, and credential are already prepared.
byte[] rawBody = jsonSerializer.writeValueAsBytes(orderData);
// rawBody is the fixed byte[] for this request.
BodyBytesHmacV1.SignedRequest toSign = new BodyBytesHmacV1.SignedRequest(
        "POST", "/v1/orders", "application/json", null,
        keyId, timestamp, nonce, rawBody);
String signature = BodyBytesHmacV1.sign(secret, toSign);

java.net.http.HttpRequest request =
        java.net.http.HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json")
        .header("X-Key-Id", keyId)
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature)
        .POST(java.net.http.HttpRequest.BodyPublishers.ofByteArray(rawBody))
        .build();
```

This is an **integration snippet**, not a standalone compilable class: `jsonSerializer`, `orderData`, `uri`, `keyId`, `timestamp`, `nonce`, and `secret` are application-supplied variables. In integration tests, verify that the actual sent URI remains `/v1/orders` and that the HTTP client does not add content coding. Do not sign a normalized URL that differs from the URL sent.

### Client signing a text body

If the body is already text, convert it to UTF-8 bytes **once**:

```java
byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
        .getBytes(java.nio.charset.StandardCharsets.UTF_8);
```

Then use that exact `body` for hashing and the HTTP publisher. Avoid `String.getBytes()` without an explicit charset, especially in applications running across runtimes/languages with different default charsets.

## 9. Java server: read the HTTP body at the right time

In servlets, the data source to hash is typically `HttpServletRequest.getInputStream()`, **before other layers parse or transform the body**. However, the container, ingress proxy, or middleware may have acted before this filter; you must test against real deployments.

Example bounded-read function for a small JSON endpoint:

```java
// Standalone Java snippet for InputStream reading algorithm; requires java.io.* imports.
static byte[] readBounded(java.io.InputStream input, int maxBytes)
        throws java.io.IOException {
    if (input == null || maxBytes < 0) {
        throw new IllegalArgumentException("Invalid body input/limit");
    }
    java.io.ByteArrayOutputStream buffer =
            new java.io.ByteArrayOutputStream();
    byte[] chunk = new byte[8192];
    int read;
    while ((read = input.read(chunk)) != -1) {
        if (read > maxBytes - buffer.size()) {
            throw new IllegalArgumentException("Body exceeds limit");
        }
        buffer.write(chunk, 0, read);
    }
    return buffer.toByteArray();
}

// Inside a filter/adapter that already checked Content-Encoding is absent:
// byte[] rawBody = readBounded(request.getInputStream(), 64 * 1024);
// RequestToVerify receives a copy of rawBody to compute HMAC.
// The filter must provide a wrapper/cached body if downstream handlers also read content.
```

**An `InputStream` cannot be read twice automatically.** If the security filter reads the entire body to verify, the downstream handler cannot read from the same stream again without a **cached-body request wrapper** or passing the already-read data via a trusted interface. You must protect the wrapper against memory DoS and prevent the case where **the verifier reads copy A while the handler receives copy B**.

Minimum controls at ingress and adapter:

- Enforce size limits **while reading**, not only after the entire body is in RAM; have a policy to return `413 Content Too Large` when exceeded.
- Check exact `Content-Type` and ensure `Content-Encoding` is absent under V1; detect duplicate critical headers before the framework merges them.
- The HTTP parser must handle framing strictly, rejecting conflicting `Content-Length`, invalid `Transfer-Encoding` configurations, and request-smuggling edge cases.
- Do not use `getReader()` and re-encode `String` to verify body bytes; do not let JSON middleware normalize before the signature filter reads.
- When gzip/deflate middleware is present, ensure the HMAC filter is placed **before** transformation middleware, or that V1 rejects compressed requests at the trust boundary.
- Keep the verified body immutable until business execution, rather than relying on a hash computed over a buffer that can be mutated afterward.

### Large bodies and streaming

The small-body example can use `byte[]`. For large uploads, hash via streaming to avoid holding the entire payload in memory:

```java
java.security.MessageDigest digest =
        java.security.MessageDigest.getInstance("SHA-256");
byte[] buffer = new byte[8192];
long total = 0;
int n;
while ((n = input.read(buffer)) != -1) {
    total += n;
    if (total > maxAllowedBytes) {
        throw new IllegalArgumentException("Body exceeds limit");
    }
    digest.update(buffer, 0, n);
}
byte[] sha256 = digest.digest();
```

This is an **algorithm snippet**, assuming `input`, `maxAllowedBytes`, and streaming limits are already defined. You still need a **safe data-spooling** strategy (protected buffer/temporary file) or an architecture that performs no side effects **until the signature is verified**. Never pass unverified chunks directly into a handler that mutates the DB or calls external systems.

After completing the digest, place the **hex of the 32 digest bytes** into the canonical request, then compute HMAC over the canonical bytes. You do not need to feed the entire large file directly into `Mac.update` under the V1 contract because the HMAC message contains the body digest, but you must ensure SHA-256 is computed over **all content bytes** as defined.

## 10. Content-Encoding, Transfer-Encoding, and proxy/gateway

This is the most common source of HMAC mismatches across different environments.

### Transfer framing is not body content

HTTP/1.1 can transmit content using `Transfer-Encoding: chunked`:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked
Content-Type: application/json

2
{}
0

```

The illustrative framing includes chunk size `2` and terminating chunk `0`. The **two content bytes** are `7b 7d` (`{}`), excluding the digits `2`, `0`, or framing CRLFs. The HTTP parser must strip framing before returning content bytes to the verifier. With HTTP/2 and HTTP/3, framing differs, but with the same `{}` content bytes, **the body digest must be identical**.

Do not manually "dechunk" a request string by splitting on newlines. Only use a compliant HTTP parser with mechanisms to block ambiguous framing; in particular, requests with conflicting `Content-Length`/`Transfer-Encoding` must be handled according to safe HTTP rules, never running two parsers that split requests differently.

### Content coding is a different issue

If a request has `Content-Encoding: gzip`, content bytes are typically **compressed gzip data** prior to representation decoding. The body after decompression and the body before decompression **have different bytes**. If the client hashes compressed bytes while the server hashes decompressed JSON, a signature mismatch is expected.

In **V1**, all `Content-Encoding` values are disallowed, even `identity`; the client must send the JSON body without content coding. We do not arbitrarily pick "whichever is easier" to hash. If a version supporting gzip is needed, you must explicitly specify:

1. Whether to hash **content-coded bytes or decoded bytes**; do not let each client choose.
2. That the `Content-Encoding` header must be signed, along with `Content-Type` and fields affecting interpretation.
3. How to handle gzip metadata, recompression, proxy auto-decompression, and raw-byte equality.
4. Compressed/decompressed byte limits to defend against **decompression bombs**.
5. How to forward the verified body to the backend without altering semantics.
6. Concrete test vectors with input bytes, digest, and MAC on both client and gateway.

### Proxy changes Content-Length while keeping the body

`Content-Length` may change or disappear when a hop converts HTTP/1.1 chunked to HTTP/2, even if content bytes remain unchanged. V1 **does not sign `Content-Length`** because it is not the source of identity for body data; size and framing are controlled separately by the HTTP parser/ingress. Do not treat stripping `Content-Length` as modifying the body. However, if framing causes the verifier to read 100 bytes while the backend reads 120 bytes, that is a **dangerous HTTP boundary bug** to block at the parser, not something to fix by adding `Content-Length` to the canonical string.

## 11. Multipart, form, binary, and other content types

The body-bytes contract is mathematically independent of JSON: SHA-256 can hash **any byte sequence**. However, the **meaning and parsing method** of the body depend on `Content-Type`.

| Body type | Bytes prone to changing | Required rules if signed |
| --- | --- | --- |
| `application/json` | Whitespace, order, escapes, Unicode, BOM. | Sign raw UTF-8 bytes; parser uses the exact verified bytes. |
| `application/x-www-form-urlencoded` | `+` vs `%20`, field order, duplicate fields, charset. | Sign raw bytes and agree on how the parser handles duplicate keys. |
| `multipart/form-data` | Boundary, per-part headers, CRLF, filename, part order. | Sign the **entire body bytes**, preserving boundary and part metadata; do not repackage multipart before verification. |
| `application/octet-stream` | Arbitrary binary bytes, null bytes, streaming. | Do not pass through `String`; hash content bytes directly, enforce size limits. |
| `text/plain` | UTF-8/other charset, CRLF/LF, BOM. | Choose explicit charset/canonicalization; raw bytes do not normalize by default. |
| Absent/0-byte body | No data bytes. | Use SHA-256 of the empty sequence if the contract includes a body digest. |

The illustrative V1 only accepts `application/json` with content coding absent. If expanding to multipart uploads or binary webhooks, you need a **separate endpoint version/scope and media-type policy**, tested byte-for-byte across SDKs. Never silently use JSON stringify as a universal standard for all content types.

## 12. Body integrity is not enough: replay, key rotation, and authorization

Even when the HMAC of the body is completely valid, the system still needs other security layers.

### Timestamp and nonce must be signed

An attacker can copy a valid HMAC request and replay it **verbatim**; the HMAC remains valid because the data has not changed. Therefore, the V1 canonical request includes:

- `x-timestamp` signed in a deterministic UTC format; the server rejects timestamps outside the window (e.g., ±300 seconds).
- `x-nonce` signed, generated by the client using a **CSPRNG**, e.g., 16 random bytes represented in unpadded Base64URL.
- The server claims `(keyId, nonce)` **atomically** in a shared store **after the MAC succeeds but before business logic causes side effects**.
- If the nonce store fails, endpoints requiring replay protection must **fail closed**.
- Nonce TTL lasts until the timestamp is no longer valid. With a ±5-minute window, a nonce for a request timestamped 5 minutes in the future may need to live up to roughly **10 minutes** after earliest receipt, plus a safety margin.

When a client retries order creation, it needs a fresh timestamp/nonce and must re-sign the body bytes. To prevent duplicate orders, the business layer should have an **idempotency key** bound to the client, URI, and content fingerprint; if `Idempotency-Key` affects processing, that header must be **signed** in an appropriate contract version.

### Key rotation does not permit changing how the body is hashed

| Key ID | Secret | Status | Verification method |
| --- | --- | --- | --- |
| `partner-a-202611` | Secret A | ACTIVE during overlap | HMAC with **secret A**, SHA-256 body per V1. |
| `partner-a-202702` | Independent Secret B | New ACTIVE | HMAC with **secret B**, SHA-256 body per V1. |
| `partner-a-202608` | Revoked secret | REVOKED | Reject before accepting request. |

The server selects **exactly one secret by key ID**, never trying other secrets when the signature fails. Key rotation changes credentials, **never silently changing** V1's encoding/body canonicalization rules. If you change how the body is signed, create a **new signature version** with explicit test vectors and transition dates.

### Authentication is not authorization

A valid HMAC proves the request was signed by a party holding the corresponding shared secret, and that signed components (including the body digest) were not tampered with. It **does not** grant permission to modify every field in the body or access every resource.

For example, client `partner-a` validly signs:

```json
{"orderId":42,"totalAmount":0}
```

If the client is only authorized to create orders with backend-computed prices, the server must **reject or ignore invalid operations under an explicit contract**, never allowing `totalAmount` to be written just because the body has a MAC. For PATCH JSON Patch, validate each `path`/`from`; for order creation, prevent **mass assignment** and enforce tenant/resource checks. Authorization runs **after authentication** on the verified principal; business validation applies next.

## 13. Troubleshooting table for body-related signature failures

| Symptom | Possible cause | How to analyze |
| --- | --- | --- |
| Client and server share the same secret, yet MAC differs. | Body bytes differ; method, URI, or signed headers may also differ. | Compare the **digest of a non-sensitive test payload** and canonical test vector byte-for-byte. |
| Java client signs cleanly, but cURL/Postman mismatches. | cURL sends a newline, Postman picks a charset or reformats the body. | Inspect raw bytes at the test client and HTTP ingress; do not look only at rendered JSON. |
| Signature fails only when going through a proxy. | Proxy decompresses/recompresses, parses/rewrites body, or alters content coding. | Test hop by hop; under V1 reject `Content-Encoding`. |
| Signature fails when body is Unicode JSON. | Different UTF-8/charset, escapes, or Unicode normalization. | Compare raw hex bytes and use UTF-8 consistently; do not decode/re-encode to verify. |
| Signature fails with `Transfer-Encoding: chunked`. | Verifier mistakes chunk framing for content. | Use an HTTP parser returning content octets; test chunked vs `Content-Length` with identical content. |
| Signature fails when body is empty. | One side omits the body-digest line or hashes the string `"null"`. | Use SHA-256 of **0 bytes** per contract; distinguish empty body from `null`. |
| Server sees an empty body after a filter. | Filter consumed `InputStream` without caching. | Use a safe request wrapper/stream buffering, passing the exact verified bytes to the handler. |
| HMAC is valid, yet backend processes a different value. | Gateway/backend parsers disagree, duplicate JSON keys, content coding, or normalization. | Unify parser/validation, reject ambiguous input, preserve verified content. |
| Small bodies pass, large bodies fail. | Buffer limit, incomplete stream read, timeout, truncation. | Read completely within limits, stream hash/spool safely; never verify on a prefix. |
| MAC is valid, yet nonce is already used. | Request was replayed. | Reject via nonce store; do not blame body hashing. |
| MAC is valid, yet client lacks permission to modify a field. | Missing authorization. | Reject based on principal/scope/resource, not a cryptographic error. |

### Do not log secrets to debug

Never log full shared secrets, raw bodies containing sensitive data, full production signatures, or canonical requests containing private information. You may log **request ID**, sanitized `keyId`, credential status, internal reason code, body size, media type, and **digests for non-sensitive test payloads**. In production, even a body digest can leak or enable correlation of data; apply metadata protection policies before logging.

## 14. Test matrix for body bytes and HMAC

| Test case | Expected result |
| --- | --- |
| Body `{"sku":"BK-42","quantity":2}` with ACTIVE key, fresh timestamp/nonce. | Correct body SHA-256, valid HMAC, request passes authentication. |
| Append only LF at end of body, keep signature. | MAC differs, reject. |
| Reorder properties without changing JSON values. | MAC differs because raw bytes differ. |
| Change whitespace, escapes, or UTF-8 encoding, keep old tag. | MAC differs or request invalid per policy. |
| Send 0-byte body with matching digest. | Hashes to empty-bytes digest; endpoint may reject for invalid JSON. |
| Send `null` or `{}` instead of empty body. | Digest differs; not treated as equivalent. |
| Change `POST` to `PUT` or alter raw target. | Reject per policy/HMAC. |
| Change `Content-Type` to `application/octet-stream`. | Reject per media-type policy/HMAC. |
| Add `Content-Encoding: gzip` or `identity`. | V1 rejects, even if decompressible to JSON. |
| Same JSON content over HTTP/1.1 `Content-Length` and chunked. | Digest of **content octets** must match after safe framing parse. |
| HTTP/2 client sends same content octets. | Digest and canonical HMAC match if method/URI/headers remain identical. |
| Proxy parses JSON and re-serializes it. | Integration test detects altered body bytes, MAC mismatch, or contract violation. |
| Conflicting `Content-Length`/`Transfer-Encoding` headers. | HTTP ingress/parser rejects ambiguous request, preventing two layers from seeing different bodies. |
| Body larger than 64 KiB. | Rejected during bounded read, without buffering the whole body before checking the limit. |
| Binary body with `0x00` byte or invalid UTF-8. | For V1 JSON, validation/parser rejects; hashing still operates on actual bytes. |
| Filter reads body first and handler sees an empty stream. | Test catches it; use wrapper/cache preserving the exact verified data. |
| Two gateways receive replay of same nonce with valid signature. | At most one nonce claim succeeds via atomic store. |
| REVOKED key ID or key from another environment. | Reject; do not brute-force secrets. |
| Valid MAC, yet `totalAmount` field is unauthorized. | Authentication may pass; authorization/business validation rejects. |

For cross-language testing, build **test vectors** using non-sensitive data containing secret bytes, HTTP method, raw URI, signed headers, raw body bytes in hex/Base64, SHA-256 body hex, canonical UTF-8 bytes, raw HMAC hex, and wire Base64 signature. Do not compare only "equivalent JSON objects," because that is not what is being signed.

## 15. Practice exercises

### Exercise 1 — Same JSON, different signature

The client sends `{"a":1,"b":2}`, while the backend reconstructs JSON as `{"b":2,"a":1}` and then hashes it. Both sides use the same secret, method, and URI. Why do the signatures differ?

**Hint:** SHA-256(raw body bytes) differs because the property order differs. V1 does not canonicalize JSON objects; the server must hash the actual received bytes, not a JSON string re-serialized by the parser.

### Exercise 2 — What to hash when the request is chunked?

The client sends two chunks containing `{` and `}`, and the HTTP parser assembles `{}`. Should the chunk size lines and framing CRLFs be included in the body SHA-256?

**Hint:** No. V1 hashes **HTTP content octets after transfer framing**; chunk sizes and framing CRLFs are not content. If the `{}` bytes are identical, the digest must match the equivalent `Content-Length` case.

### Exercise 3 — Gzip and recompression

The client gzips the JSON body and signs the compressed bytes; the gateway decompresses and forwards raw JSON to the backend, yet `Content-Encoding` is not signed. Is there a problem?

**Hint:** Yes. Body bytes before and after gzip differ; the verifier may pick the wrong bytes, or the backend may process data different from what was verified. V1 in this lesson rejects all `Content-Encoding`. To support gzip, a dedicated policy must govern content coding, headers, and which bytes are hashed.

### Exercise 4 — Empty body is not null

A client sends zero body bytes; the server substitutes the string `null` to hash because the framework parses it as null. What is wrong?

**Hint:** SHA-256 of 0 bytes differs from SHA-256 of the 4 bytes `null`. V1 must hash the exact body octets; the parser may reject a 0-byte body for a JSON endpoint, but must not substitute the signature input.

### Exercise 5 — Valid signature, wrong order price

The client is authenticated and validly signs a body containing `{"totalAmount":0}`. May the server record a price of 0 on the order?

**Hint:** Not by default. HMAC protects payload integrity and credential authenticity; the backend still requires authorization/validation and must not trust fields that should be server-computed.

### Exercise 6 — Nonce TTL

A request with a timestamp 5 minutes ahead of server time is accepted immediately; the nonce store deletes the entry 5 minutes after receipt. Can a replay occur?

**Hint:** Yes. With a ±5-minute window, the request remains valid for up to roughly 10 minutes from earliest receipt; the nonce must be retained until the timestamp expires, plus a safety margin.

## 16. Implementation checklist and summary

Before deploying HMAC body authentication to production, verify:

- [ ] The contract defines **at which HTTP layer body bytes are taken**: after transfer framing, before content coding/charset/JSON parsing; allowed content codings have clear rules.
- [ ] At V1 endpoints, `Content-Type` is exact and `Content-Encoding` is absent; relevant headers are validated without ambiguous duplicates.
- [ ] The client creates `byte[]` **once** and uses the exact same bytes for both the digest and the HTTP request body.
- [ ] The server hashes the exact **received content**, not a re-serialized JSON object, a charset-converted `String`, or a proxy-modified body.
- [ ] The **0-byte** body digest is defined; the canonical line is not omitted when the body is empty.
- [ ] HMAC signs **method, raw target, signed headers, timestamp, nonce, audience, and body digest** under an immutable version.
- [ ] The full MAC tag is verified safely and the key ID selects the exact ACTIVE secret; shared secrets are never logged.
- [ ] The HTTP parser handles chunked/framing safely, blocking request smuggling and ambiguous content lengths.
- [ ] Size limits are enforced **while reading**, ensuring no verification on a partial stream and no side effects before authentication.
- [ ] After verification, the body is passed **intact** to the parser/backend through a trusted flow, without being consumed and lost by a filter.
- [ ] Tests cover UTF-8/Unicode, BOM, whitespace, newlines, chunked transfer, proxy/gateway, HTTP/2, and large bodies.
- [ ] Timestamp/nonce are signed, with freshness checks and atomic nonce claims; key rotation and revocation are implemented.
- [ ] After authentication, **authorization by principal, resource, and fields** is still enforced alongside business validation.

**Conclusion:** *Body bytes* are neither "equivalent JSON" nor the entire wire framing. In this lesson's HMAC contract, they are **the sequence of HTTP content octets safely received after transfer framing and before any meaningful transformation**, with `Content-Encoding` disallowed. Client and server must compute SHA-256 over the **same content bytes**, then sign that digest in a canonical request containing the other critical fields. Only when the verified body and the executed body are **the same data** does HMAC truly protect requests against tampering, alongside replay controls, key lifecycle management, and authorization.
