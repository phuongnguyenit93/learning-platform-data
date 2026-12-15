# Base64 signature: Encoding HMAC signatures for safe transmission over HTTP

In an HTTP authentication protocol using HMAC, the cryptographic computation produces **raw byte MAC output** (*raw bytes*), not a character string. If the API needs to place this result in an HTTP header such as `X-Signature`, we must **encode the bytes into a textual representation agreed upon by both client and server**. A common choice is **Base64**.

The **Base64 signature** lesson belongs to the **Signature encoding** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on authenticating HTTP requests using a **shared secret**, a **canonical request** string containing the method, URI, headers, or body per the signing contract, while also validating timestamps/nonces against replay, managing key rotation, testing through proxies/gateways, and distinguishing authentication from authorization.

The focus of this lesson is the difference between the **actual HMAC signature (byte array)** and the **Base64 value used for transport**, how to choose a versioned encoding format, strictly decode and validate formats in Java 17, and securely compare the MAC output. Base64 is not an authentication algorithm or secret encryption; it is solely a **representation layer**.

## 1. Learning objectives

After this lesson, you can:

1. Explain the processing chain **canonical bytes → HMAC raw bytes → Base64 signature → HTTP header** and the reverse verification flow.
2. Distinguish **standard Base64**, **Base64URL**, hex, with/without padding; calculate the exact tag length and character count for HMAC-SHA256.
3. Define an unambiguous *wire contract*: version, algorithm, full tag vs. truncation, Base64 alphabet, padding, header placement, and size limits.
4. Write Java 17 using `Mac`, `Base64.getEncoder()`, `Base64.getDecoder()`, perform a **canonical decode–reencode check**, and compare raw MAC bytes with `MessageDigest.isEqual`.
5. Classify malformed signature errors, MAC mismatches, key/provider failures, replay, and missing permissions without collapsing them into the same exception.
6. Test encoding, key rotation, proxy/gateway behavior, and compatibility across client SDKs.

## 2. What is a Base64 signature?

Suppose the client computes:

\[
T=\operatorname{HMAC\mbox{-}SHA256}(K,C)
\]

Where:

- `K`: a **shared secret** specific to a credential, provisioned and stored securely; not sent in the HTTP request.
- `C`: **canonical request bytes** constructed by the client from the HTTP method, raw URI, selected headers, body digest, timestamp, nonce, and audience per the signing contract.
- `T`: the **32-byte MAC output** (256 bits) when using HMAC-SHA256 with a **full tag**.

`T` may contain bytes equal to `0x00`, `0xff`, or non-printable characters. Therefore, you cannot safely call `new String(T, UTF_8)` and treat the result as an HTTP header string. Instead:

\[
S=\operatorname{Base64}_{\mathrm{standard}}(T)
\]

The string `S` uses ASCII characters that can be transmitted over headers. For example, the contract in this lesson defines:

```http
X-Signature: v1=<BASE64_OF_32_BYTE_HMAC>
```

`v1=` is an **application-defined version prefix**, not part of Base64. The trailing `=` of the Base64 string (if present) is **padding** according to Base64; these two equals signs play different roles even though both appear in the same header value.

### Diagram from request to signature

```mermaid
flowchart TD
    A["Method + raw target + signed headers + body digest"] --> B["Canonical UTF-8 bytes C"]
    K["Shared secret K from credential registry"] --> H["HMAC-SHA256(K, C)"]
    B --> H
    H --> T["Raw MAC tag T: 32 bytes"]
    T --> E["Padded standard Base64: 44 characters"]
    E --> W["HTTP header: X-Signature: v1=..."]
    W --> V["Server reads signature, validates format"]
    V --> D["Base64 decode to 32-byte supplied tag"]
    D --> M["Compare supplied tag and expected HMAC bytes"]
```

**Do not confuse the two transformations:** **canonical request** normalization turns HTTP data into bytes `C` for signing; **Base64 signature encoding** turns `T` into text `S` for transport. Changing how the URI, headers, or body are written before HMAC changes the **signed data**; changing standard Base64 to Base64URL changes the **MAC representation** and can cause the parser to reject it, even if it decodes to the same bytes.

## 3. Length of an HMAC-SHA256 signature after Base64

HMAC-SHA256 with a full tag produces **32 bytes**. Base64 encodes three bytes into four characters; the padded length is:

\[
L_{\mathrm{Base64}}=4\left\lceil\frac{n}{3}\right\rceil
\]

With `n = 32`, we have `4 × ceil(32/3) = 44` characters. Since `32 mod 3 = 2`, Base64 has **one trailing `=` padding character**.

| Data / representation | Length | Meaning / example |
| --- | ---: | --- |
| Full HMAC-SHA256 raw tag | **32 bytes** | Data passed into the MAC comparison. |
| Full HMAC-SHA256 in hex | **64 ASCII characters** | Each byte becomes 2 hex digits. |
| Full HMAC-SHA256 in padded standard Base64 | **44 ASCII characters**, ending with one `=` | Used as the signature part after `v1=` in the V1 contract. |
| Full HMAC-SHA256 in unpadded Base64URL | **43 ASCII characters** | A different contract, better suited for URLs. |
| Header value `v1=` + standard Base64 | **47 ASCII characters** | Includes the 3-character version prefix. |
| Full HMAC-SHA512 raw tag | **64 bytes** | Different algorithm; do not assume 32-byte length. |
| Full HMAC-SHA512 padded Base64 | **88 ASCII characters** | A different format requiring a corresponding policy. |

The numbers above assume **no tag truncation**. If a product intentionally uses truncated HMAC, it must fully define the algorithm, tag byte count, acceptance criteria, and security analysis in a **separate protocol version**. Do not let the client arbitrarily send 16 bytes and have the server compare only the first 16 bytes of a 32-byte MAC just because "it decodes cleanly."

**Important limitation:** Base64 increases length over raw data by roughly one third. It **does not add entropy, does not encrypt secrets, and does not strengthen HMAC**. A 32-byte tag represented in Base64 is still just those same 32 bytes.

### Reading a signature over HTTP

For example, a header of the form:

```http
X-Signature: v1=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=
```

The Base64 part after `v1=` has exactly 44 characters and decodes to 32 bytes of `0x00`. **This is only an encoding example**, not a valid HMAC signature of an actual request. Validating the correct length **does not mean** the signature is valid: the server still must compute the HMAC from the secret and canonical request and compare the tag.

## 4. Standard Base64, Base64URL, and MIME Base64

For two SDKs to compute the exact same signature, **one** Base64 variant must be chosen on the wire.

| Variant | Primary alphabet | Padding | Java 17 API | Where used? |
| --- | --- | --- | --- | --- |
| **Standard Base64 (RFC 4648)** | `A–Z a–z 0–9 + /` | Usually uses `=` per contract. | `Base64.getEncoder()` / `Base64.getDecoder()` | `X-Signature` HTTP header in V1. |
| **Base64URL (RFC 4648)** | `A–Z a–z 0–9 - _` | Optional per contract; Java has `withoutPadding()`. | `Base64.getUrlEncoder()` / `Base64.getUrlDecoder()` | Query parameters, URLs, URL-safe tokens under other contracts. |
| **MIME Base64** | Standard alphabet, allows line breaks and ignores some non-alphabet chars on decode. | Per MIME format. | `Base64.getMimeEncoder()` / `Base64.getMimeDecoder()` | MIME content; **unsuitable for strict signature parsers**. |
| **Hex** | `0–9 a–f` or explicit uppercase rule. | None. | `HexFormat` | Test vectors, secure test logs, protocols selecting hex. |

The obvious difference: Base64URL replaces `+` with `-` and `/` with `_`. However, for MACs that happen not to produce `+` or `/`, the two strings **can be character-identical**; do not rely on "looking at the string" to guess the Base64 variant. The server must select the decoder **based on version/protocol**.

**Lesson V1 contract:** uses **standard Base64 with mandatory padding**. Do not automatically fall back to Base64URL on error, and do not try both decoders and accept whichever succeeds. If a signature is needed in a URL, create a **version with Base64URL** and corresponding URL encoding rules.

### Why does putting standard Base64 into a query string easily fail?

The `+` character in a query value is often treated as a space by frameworks following `application/x-www-form-urlencoded` rules; `/` or `=` can also be altered when passing through parsers or URL encoding. If you want to pass a signature in a query parameter (when specifically required), you should generally design a version using **Base64URL** and sign/verify the exact raw target. However, **signatures in URLs** risk being recorded in access logs, browser history, proxy caches, or referrers. For machine-to-machine APIs, placing the signature in an HTTPS header is usually easier to govern.

### Do not use the MIME decoder to "fix" signatures

`Base64.getMimeDecoder()` can ignore whitespace or non-alphabet characters in cases where `getDecoder()` rejects them. For security signatures, automatically stripping `\r`, `\n`, spaces, tabs, or extraneous characters can mask parser/header injection bugs. Always **reject malformed strings**, do not attempt to repair them.

## 5. Canonical Base64: the same tag must have one allowed representation

Base64 maps 6-bit groups to characters. For bytes whose final group has fewer than three elements, Base64 uses **padding bits** and `=` characters. If a permissive decoder accepts data with invalid padding bits or missing padding, multiple different text strings can decode to the exact same bytes.

To avoid ambiguity, V1 specifies:

1. The header value **starts exactly** with `v1=`.
2. After the prefix, there are **exactly 44 standard Base64 characters**, the last character is `=`, with no extra spaces or newlines.
3. The decoder must produce **exactly 32 bytes** of the full HMAC-SHA256 tag.
4. **Re-encode** the 32 bytes using `Base64.getEncoder().encodeToString(bytes)` and compare the resulting string against the received header slice; if different, **reject**.
5. The MAC is compared over **byte arrays**, not over sender-formatted strings.

The decode–reencode condition enforces a single canonical representation, even when a decoder permits noncanonical forms. It also reduces dependence on whether decoders on both sides share the exact same padding policy.

### Examples of parser acceptance and rejection

| Header value | V1 handling | Why |
| --- | --- | --- |
| `v1=<44 standard Base64 chars with valid padding>` | Proceed to decode and verify MAC. | Valid wire format, **does not yet mean HMAC is valid**. |
| `v1=<43 unpadded Base64 chars>` | Reject. | Missing padding and wrong length for V1. |
| `v1=<Base64URL with - or _>` | Reject. | Wrong alphabet for V1. |
| `V1=<Base64>` | Reject. | Version prefix is case-sensitive. |
| `v2=<Base64>` | Reject if credential/endpoint only supports V1. | Do not automatically fall back to another version. |
| `v1= <Base64>` | Reject. | Extra whitespace in signature value. |
| `v1=<Base64>\n` | Reject. | Do not accept newlines/MIME wrapping. |
| `v1=<Base64><extraneous chars>` | Reject. | Do not automatically strip non-alphabet characters. |
| Two `X-Signature` headers with different casing | Reject. | Duplicate security headers could lead parsers to pick first/last. |
| Header has correct size but wrong MAC | Reject authentication. | Valid encoding **does not equal** valid signature. |

**HTTP parser note:** Some frameworks may strip *optional whitespace* (OWS) around field values per HTTP syntax before the application reads it. Verifier code at the Java layer only inspects the **value provided by the adapter** and cannot by itself prove what raw header the client sent. For rules requiring rejection of improper wire representations, enforcement must happen at an **HTTP ingress/gateway capable of observing and blocking them**; do not assume the parser preserves raw evidence.

## 6. HMAC request signing contract and Base64 signature

Creating a signature does not start from the Base64 string; it starts from the **canonical request**. Example protocol `HMAC-SHA256-V1` for API `orders-api-prod`:

| Component | Illustrative V1 rule |
| --- | --- |
| JCA Algorithm | `HmacSHA256`, defined solely by server policy. |
| Shared secret | Provisioned per `keyId` using a cryptographic random source; new production secrets at least 32 bytes. |
| Method | Exactly `POST`. |
| Request target | Raw origin-form `/v1/orders` (example endpoint), no normalization outside the contract. |
| Signed headers | `Content-Type`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`; lowercase field names in fixed order. |
| Body digest | SHA-256 of **raw HTTP content bytes** (V1 disallows `Content-Encoding`), formatted in lowercase hex. |
| Audience | `orders-api-prod` included in the signed input. |
| Canonical encoding | UTF-8, LF between lines, no trailing LF. |
| Signature header | `X-Signature: v1=<padded standard Base64 of full 32-byte HMAC>`. |
| Freshness | UTC timestamp within window, single-use nonce per `keyId`. |

Example request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_HMAC_SHA256>

{"sku":"BK-42","quantity":2}
```

The canonical request that client and server **independently construct using the same contract**:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_OF_RAW_BODY_BYTES>
```

`<...>` in both examples are placeholders. The sender does **not** compute HMAC over a Base64 string of the body or over an already-encoded signature. Correct sequence:

\[
\begin{aligned}
D &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalRequest\ containing\ hex}(D)),\\
T &= \operatorname{HMAC\mbox{-}SHA256}(\mathrm{sharedSecret},C),\\
S &= \operatorname{Base64}_{\mathrm{standard,padded}}(T).
\end{aligned}
\]

The wire header is `v1=` concatenated with `S`.

### Do not confuse body digest with signature

| Value | Keyed? | Raw size | Function |
| --- | --- | --- | --- |
| `SHA-256(rawBody)` | No | 32 bytes | Represents the body bytes inside the canonical request. |
| `HMAC-SHA256(secret, canonicalRequest)` | **Yes** | 32 bytes | Authenticates whether the request matches the credential and signed fields. |
| `Base64(HMAC output)` | Adds no key | 44 characters | Transports the same tag over an HTTP header. |

Both outputs may share a **32-byte length**, yet **cannot be used interchangeably**. The signature header must be the Base64 of the **keyed HMAC**, not the Base64 of SHA-256(body). Hashing only the body while omitting method/URI/headers leaves the receiver with no HMAC guarantee over the fields excluded from the contract.

## 7. Java 17: signing a Base64 signature and verifying securely

The following example runs on Java 17 and uses JCA (`Mac`) along with `Base64`. It performs four tasks:

1. Compute raw HMAC-SHA256 from the secret and canonical request bytes.
2. Encode the raw tag in padded standard Base64 and prepend the `v1=` prefix.
3. Validate that the header is **exactly 47 characters**, decode, verify **exactly 32 bytes**, and re-encode to check the canonical representation.
4. Compute the expected HMAC on the server-received request, then compare **raw bytes** using `MessageDigest.isEqual`.

To keep the example self-contained and focused on encoding, it signs over an illustrative endpoint contract `POST /v1/orders`. Credential registry, clock checks, nonce store, HTTP parser, and authorization must be integrated separately afterward.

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

public final class Base64SignatureHmacV1 {
    private static final String ALGORITHM = "HmacSHA256";
    private static final String PREFIX = "v1=";
    private static final int TAG_BYTES = 32;
    private static final int BASE64_CHARS = 44;
    private static final int MAX_BODY = 64 * 1024;

    private Base64SignatureHmacV1() {}

    public record RequestData(
            String method,
            String rawTarget,
            String contentType,
            String keyId,
            String timestamp,
            String nonce,
            byte[] bodyBytes) {

        public RequestData {
            if (bodyBytes != null) {
                bodyBytes = bodyBytes.clone();
            }
        }

        @Override
        public byte[] bodyBytes() {
            return bodyBytes == null ? null : bodyBytes.clone();
        }
    }

    private static void validate(RequestData r) {
        if (r == null
                || !"POST".equals(r.method())
                || !"/v1/orders".equals(r.rawTarget())
                || !"application/json".equals(r.contentType())
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9_-]{1,80}")
                || r.timestamp() == null
                || !r.timestamp().matches(
                      "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                      + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
                || r.nonce() == null
                || r.bodyBytes() == null
                || r.bodyBytes().length > MAX_BODY) {
            throw new IllegalArgumentException("Invalid signed request data");
        }

        try {
            Instant.parse(r.timestamp()); // Clock skew not checked yet.
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("Invalid timestamp", ex);
        }

        // V1 requires nonce to be exactly 16 bytes, unpadded Base64URL.
        try {
            byte[] nonceBytes = Base64.getUrlDecoder().decode(r.nonce());
            if (nonceBytes.length != 16
                    || !Base64.getUrlEncoder().withoutPadding()
                            .encodeToString(nonceBytes).equals(r.nonce())) {
                throw new IllegalArgumentException("Invalid nonce format");
            }
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid nonce format", ex);
        }
    }

    private static byte[] canonicalBytes(RequestData r)
            throws GeneralSecurityException {
        validate(r);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.bodyBytes());
        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                "orders-api-prod",
                r.method(),
                r.rawTarget(),
                "content-type:" + r.contentType(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "sha256:" + HexFormat.of().formatHex(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] fullMac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        // New credential policy of the example system: >= 32 random bytes.
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("HMAC credential violates key policy");
        }
        Mac mac = Mac.getInstance(ALGORITHM);
        mac.init(new SecretKeySpec(secret, ALGORITHM));
        byte[] tag = mac.doFinal(canonical);
        if (tag.length != TAG_BYTES) {
            throw new IllegalStateException("Unexpected HMAC tag length");
        }
        return tag;
    }

    /** Standard Base64, full HMAC-SHA256, mandatory padding. */
    public static String encodeSignature(byte[] tag) {
        if (tag == null || tag.length != TAG_BYTES) {
            throw new IllegalArgumentException("Expected full 32-byte MAC");
        }
        return PREFIX + Base64.getEncoder().encodeToString(tag);
    }

    /**
     * Do not strip padding, do not trim, do not accept Base64URL/MIME.
     * Invalid version/encoding returns null; caller must not use result as principal.
     */
    public static byte[] decodeSignature(String headerValue) {
        if (headerValue == null
                || headerValue.length() != PREFIX.length() + BASE64_CHARS
                || !headerValue.startsWith(PREFIX)) {
            return null;
        }
        String encoded = headerValue.substring(PREFIX.length());
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException malformed) {
            return null;
        }
        if (supplied.length != TAG_BYTES) {
            return null;
        }
        // Reject missing padding, noncanonical pad bits, or redundant representations.
        String canonical = Base64.getEncoder().encodeToString(supplied);
        return canonical.equals(encoded) ? supplied : null;
    }

    /** Decides only MAC validity; freshness/authorization are handled separately. */
    public static boolean verify(
            byte[] activeSecret, RequestData received, String headerValue)
            throws GeneralSecurityException {
        byte[] supplied = decodeSignature(headerValue);
        if (supplied == null) {
            return false;
        }
        byte[] expected = fullMac(activeSecret, canonicalBytes(received));
        return MessageDigest.isEqual(expected, supplied);
    }

    public static String sign(byte[] secret, RequestData request)
            throws GeneralSecurityException {
        return encodeSignature(fullMac(secret, canonicalBytes(request)));
    }

    public static void main(String[] args) throws Exception {
        // Public RFC 4231 test case 1, key shorter than example production policy.
        // Uses JCA directly only to verify the HMAC primitive itself.
        byte[] vectorKey = new byte[20];
        Arrays.fill(vectorKey, (byte) 0x0b);
        Mac vector = Mac.getInstance(ALGORITHM);
        vector.init(new SecretKeySpec(vectorKey, ALGORITHM));
        byte[] rawVector = vector.doFinal(
                "Hi There".getBytes(StandardCharsets.US_ASCII));
        String expectedHex =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        if (!expectedHex.equals(HexFormat.of().formatHex(rawVector))) {
            throw new AssertionError("RFC 4231 HMAC-SHA256 vector mismatch");
        }

        String encodedVector = encodeSignature(rawVector);
        if (encodedVector.length() != 47
                || !encodedVector.endsWith("=")
                || !Arrays.equals(rawVector, decodeSignature(encodedVector))) {
            throw new AssertionError("Base64 signature roundtrip mismatch");
        }

        byte[] secret = new byte[32]; // Test only, not a real secret.
        Arrays.fill(secret, (byte) 0x5a);
        byte[] body = "{\"sku\":\"BK-42\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);
        RequestData request = new RequestData(
                "POST", "/v1/orders", "application/json",
                "partner-a-202611", "2026-11-28T02:00:00Z",
                "Zq8DxKtUokcwPGNj3d_yvQ", body);
        String signature = sign(secret, request);
        if (!verify(secret, request, signature)) {
            throw new AssertionError("Valid HMAC signature rejected");
        }

        // Unpadded Base64 must not be accepted even if another decoder decodes it.
        if (decodeSignature(signature.substring(0, signature.length() - 1))
                != null) {
            throw new AssertionError("Unpadded Base64 was accepted");
        }
        // Arbitrary whitespace must not be added to the signature string.
        if (decodeSignature(signature + " ") != null) {
            throw new AssertionError("Whitespace in signature was accepted");
        }

        // Modify one body byte: encoding is valid but MAC is no longer valid.
        byte[] changedBody = "{\"sku\":\"BK-42\",\"quantity\":3}"
                .getBytes(StandardCharsets.UTF_8);
        RequestData changedRequest = new RequestData(
                request.method(), request.rawTarget(), request.contentType(),
                request.keyId(), request.timestamp(), request.nonce(),
                changedBody);
        if (verify(secret, changedRequest, signature)) {
            throw new AssertionError("Modified request was accepted");
        }
        System.out.println("RFC 4231 and Base64 HMAC checks passed.");
    }
}
```

### Why does the code not compare Base64 strings?

Two Base64 strings can differ in padding or be accepted for the same data by a permissive decoder. In **protocol V1**, we **reject** all noncanonical representations first, then compare **tag bytes**. Comparisons like `receivedBase64.equals(expectedBase64)` should not be the primary MAC verification mechanism: it ties correctness to encoding and may use string comparison not designed to reduce timing leaks.

`MessageDigest.isEqual(expected, supplied)` is the more appropriate API for comparing digest/MAC byte arrays, reducing the risk of byte-by-byte inspection that returns early based on content. Even so, no single Java call guarantees the entire end-to-end system is **strictly constant-time** across every JVM/hardware configuration; minimize branches dependent on secret data and perform **public, fixed** length/format checks before comparing MACs.

### Limitations and where to add policy

The code above is **not production HTTP middleware**. The adapter layer must extract the exact header value from the HTTP parser, detect duplicate `X-Signature` headers regardless of casing, validate other signed headers without ambiguity, preserve method/raw target/raw body, and reject content codings not allowed by V1. The credential registry looks up `keyId` and checks ACTIVE status, audience, version, and validity period **before** calling `verify`. Timestamps are only **syntactically parsed** in this class; request age checks and the nonce store must be implemented in the full authentication layer.

`RequestData` clones the byte array to prevent other code from mutating the body after signing; a real application also needs to cap request body size **while reading the stream**, manage memory, and avoid side effects before verification completes.

## 8. HMAC signature in HTTP headers: parsers, duplicates, and proxies

A signature value may be sent under header name `X-Signature`, `x-signature`, or `X-SIGNATURE`. **HTTP header names are case-insensitive**, while the **value** `v1=<Base64>` is case-sensitive.

| Observation | Handling |
| --- | --- |
| `X-Signature` ↔ `x-signature`, single occurrence. | Treat as the same field name; read the single value and validate format. |
| Two headers `X-Signature` and `x-signature`. | **Reject duplicates**; do not pick first/last and do not comma-join. |
| Client changes an uppercase letter to lowercase in the Base64 value. | The raw tag value will differ; the parser must not lowercase the value. |
| Proxy adds OWS around field value. | Contract/ingress must align on parsing; do not arbitrarily `trim()` in the verifier to fix malformed input. |
| Proxy coalesces duplicates into a comma-separated string. | Evidence of duplicate headers may be lost; must block at ingress before merging. |
| HTTP/2/HTTP/3 sends lowercase field names. | Valid at the protocol layer; the signature value retains standard Base64 casing. |
| Reverse proxy converts HTTP/1.1 to HTTP/2 while preserving header value. | Base64 signature is unchanged; canonical method/target/body must still be verified. |
| Gateway rewrites URI, alters method, signed headers, or body. | MAC mismatch even though Base64 is completely valid. |
| Client sets `X-Authenticated-Client` itself. | Gateway must strip forged headers; backend only trusts principals authenticated over a protected internal channel. |

The `+`, `/`, and `=` characters belong to standard Base64 and can legitimately appear in **HTTP header values**; there is no need to "URL-encode" them when sending headers. However, if a proxy applies form decoding to header values, that is a **wrong-layer transformation** and will break signatures. Test over the actual protocol and proxies, not just `Base64.getDecoder()` in unit tests.

### Do not use a single-value getter before checking for duplicates

In Servlet environments, `request.getHeader("X-Signature")` may return a single value without proving the client sent only one occurrence. Check the behavior of `getHeaders(name)`, the parser, and the proxy; if raw duplicates are already merged or dropped at the gateway, place detection **earlier**. An occurrence discarded by an upstream parser cannot be recovered by downstream code.

Do not include production signatures or shared secrets in URLs/access logs, error responses, or traces. For diagnostics, record the request ID, sanitized error code, matched key ID, algorithm/policy version, and size metadata—never log the full signature value.

## 9. Distinguishing three failure modes during verification

A mature system should not return the same internal reason for every failure. Separate:

| Situation | Detection step | Meaning |
| --- | --- | --- |
| Missing `X-Signature` or wrong prefix | HTTP adapter/decoder | Request does not follow protocol V1. |
| Base64 wrong alphabet/padding/length | `decodeSignature` | Invalid encoding; no need to compute HMAC yet. |
| Valid Base64, 32-byte tag does not match expected MAC | `MessageDigest.isEqual` | **MAC mismatch**; possibly wrong secret or canonical bytes. |
| `keyId` missing / revoked / wrong audience | Credential registry | Reject authentication before selecting a secret. |
| `Mac.getInstance` or `Mac.init` fails for an ACTIVE credential | JCA/provider/secret manager | **Server-side** configuration/credential error; fail closed and alert. |
| Valid signature but expired timestamp or used nonce | Replay/freshness policy | Request must not be accepted, even though HMAC is valid. |
| Signature, timestamp/nonce valid, but client lacks permission | Authorization | Reject based on resource/scope; typically `403`. |

A malformed signature may result in HTTP `401` or a request error matching the contract; authentication failures generally return a **generic** response to avoid leaking the existence of key IDs or secret details. **Provider/secret manager errors** should not by default be reported as "client signed incorrectly"; alert internally, fail closed, and return a generic service error (typically `5xx` where appropriate).

For malformed signature errors, do not strip `=`, convert to Base64URL, or try HmacSHA1 to "rescue" the request. Such fallbacks make signature acceptance depend on externally controlled input instead of adhering to an invariant contract.

## 10. Key rotation and algorithm version: do not use encoding to guess keys

A client may have two credentials coexisting during a transition window:

| Key ID | Secret | Status | Encoding |
| --- | --- | --- | --- |
| `partner-a-202611` | Secret A | ACTIVE during overlap | `v1=Base64(HmacSHA256(...))`. |
| `partner-a-202702` | Secret B | New ACTIVE | Still uses exact `v1` contract. |
| `partner-a-202608` | Old secret | REVOKED | Must not verify new requests. |

**Key rotation changes the secret, not how Base64 encoding works.** Whichever `X-Key-Id` the client sends, the server looks up **that exact secret** for the key ID; do not try a list of secrets until a tag matches. `X-Key-Id` is a public identifier, must be bound into the signed data, and may only be used to identify the principal **after** HMAC, timestamp/nonce, and policy succeed.

If the system migrates from HMAC-SHA256 to HMAC-SHA512, the tag changes from 32 to 64 bytes. **That is a protocol/algorithm change**, requiring a new version with its own encoding rules and tag length—do not simply inspect the signature length to pick an algorithm. If you want to use Base64URL instead of standard Base64, that also requires a distinct version or clearly controlled contract rather than fallback guessing from the client-sent string.

When secret compromise is suspected, revoke the credential and issue a new secret. Changing only the key ID while reusing a compromised secret **does not resolve the forgery risk**.

## 11. Base64 signature does not replace timestamp/nonce and authorization

Regardless of whether the signature value is Base64-encoded, **HMAC is deterministic**: the same key and same canonical request bytes produce the same MAC. A request with a valid signature can be captured and replayed.

Therefore V1 also signs:

- **Timestamp** `X-Timestamp` in UTC with strict parse/format rules; check window (e.g., ±300 seconds).
- **Nonce** `X-Nonce`, e.g., 128 random bits encoded as unpadded Base64URL; **note** that nonce and signature may use **two different Base64 variants** because they belong to separately specified fields.
- **Key ID** to prevent credential swapping; audience to prevent using a valid-secret signature against a different service or environment.

Once HMAC is valid and the timestamp is within window, the server claims `(keyId, nonce)` using an **atomic** operation in a shared store. With a ±5-minute window, a timestamp 5 minutes ahead can remain valid up to ~10 minutes from earliest receipt; the nonce TTL must outlast the timestamp's valid period plus a safety margin. If the nonce store is unavailable, APIs requiring replay protection must **fail closed**.

Retrying a request with side effects requires a fresh timestamp/nonce and **recomputing the HMAC/Base64 signature**. For order-creation operations, an idempotency key may also be needed to avoid duplicate orders; if that header affects processing, it should be included in the signed data under the appropriate version.

### Authentication and authorization are different

A valid `X-Signature` proves the request was signed with the credential's secret and the signed bytes were not tampered with. It **does not** prove the client is authorized for every resource or field.

For example, client `partner-a` validly signs `PATCH /v1/orders/42` but only has permission to view orders: the backend must still reject the modification. A properly Base64-encoded tag does not by itself establish identity; only after **looking up the key ID, verifying the MAC, and checking policy** is the `clientId` principal trusted. Afterward, check **method + URI + tenant + resource + scope** and business rules.

## 12. Base64 signature test matrix

| Test case | Expected result |
| --- | --- |
| HMAC-SHA256 per RFC 4231 test case 1. | Raw MAC hex equals `b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7`. |
| 32-byte raw tag encoded as standard Base64. | Exactly 44 Base64 chars, one trailing `=`; `v1=` + tag is 47 chars. |
| Decode then re-encode a valid V1 signature. | Re-encoded string **exactly equals** original, 32-byte raw tag. |
| Missing trailing `=` padding. | V1 rejects, even if a permissive decoder could decode it. |
| Unpadded Base64URL. | V1 rejects due to wrong length/alphabet; no decoder fallback. |
| Base64 containing CR, LF, tab, spaces, or non-alphabet chars. | V1 rejects; do not use MIME decoder to strip characters. |
| Prefix `V1=`, `v2=`, or missing prefix. | V1 rejects if disallowed by policy. |
| Raw supplied tag only 16 bytes. | V1 rejects, no automatic truncation of expected MAC. |
| Full 32-byte tag and valid Base64, but wrong HMAC. | Authentication rejected; valid encoding is insufficient. |
| Flip one byte in body, method, raw target, signed header, timestamp, or nonce. | Old MAC fails to match if that field is signed. |
| Change only casing of **header name** `X-Signature`. | Reads the same field; value and MAC unchanged. |
| Change casing inside the **Base64 value**. | Different string, MAC may differ; do not lowercase value. |
| Send two fields `X-Signature` and `x-signature`. | Reject duplicates at ingress/adapter. |
| HTTP/1.1 client through HTTP/2 proxy, preserving signature value. | Decodes identically; HMAC still depends on preserved method/URI/headers/body. |
| REVOKED key or credential version with wrong audience. | Reject even if signature matches old data. |
| Replay same nonce concurrently to two instances. | Shared nonce store accepts at most one claim. |
| Valid signature but missing `orders:cancel` permission. | Authentication may succeed, authorization rejects. |

Maintain **cross-language test vectors** recording non-sensitive test data: secret bytes, HTTP method, raw target, signed headers, raw body bytes, SHA-256(body), canonical UTF-8 bytes, HMAC raw tag in hex, padded standard Base64, and `v1=...` header. Comparing **both raw MAC and wire string** distinguishes encoding bugs from canonicalization bugs.

## 13. Hands-on exercises

### Exercise 1 — Why not `new String(rawMac, UTF_8)`?

A developer wants to put the result of `Mac.doFinal()` directly into an HTTP header by creating a Java `String` from the 32-byte array. What can go wrong?

**Hint:** A raw MAC is arbitrary binary data that may contain bytes not representing valid UTF-8 characters or control characters. Converting to a String can corrupt data or produce invalid headers. Raw bytes must be Base64-encoded per contract before sending.

### Exercise 2 — How many characters do 32 bytes of HMAC-SHA256 become?

Calculate the padded standard Base64 length of a 32-byte tag and the full `X-Signature` value when the prefix is `v1=`.

**Hint:** `4 × ceil(32/3) = 44` Base64 characters, including **one trailing =**. The `v1=` prefix is three characters long, so the total value length is **47**.

### Exercise 3 — Can padding be omitted because Java still decodes it?

A client sends unpadded standard Base64 for a full HMAC-SHA256. One SDK's decoder can read the exact 32 bytes. V1 requires padding. Should the server accept it?

**Hint:** No. The protocol specifies **one canonical representation**; accepting optional padding creates multiple equivalent wire values and divergent SDK behavior. If a change is desired, define an explicit contract/version.

### Exercise 4 — Can Base64URL be used in a header?

A client sends unpadded Base64URL in the `X-Signature` header. Is that a string unusable in HTTP headers?

**Hint:** Base64URL is valid character-wise and **can** be used as a header value if the protocol chooses it. However, **this lesson's V1 chooses padded standard Base64**, so a V1 server must reject it rather than guess the encoding.

### Exercise 5 — Valid encoding, still invalid signature

The client encodes the tag with valid Base64 and the server decodes exact 32 bytes, yet `MessageDigest.isEqual` returns false. Name at least four non-Base64 causes.

**Hint:** Client/server use different secrets; different key ID/rotation; raw URI rewritten; different signed headers; JSON body re-serialized; different timestamp/nonce; different canonical newline/UTF-8; mismatched audience. Debug using **non-sensitive** test vectors; do not log production secrets.

### Exercise 6 — Is a valid signature enough against replay?

A valid HMAC request is captured and resent with the **same nonce and signature**. The Base64 signature is completely valid. Should the server execute the business logic a second time?

**Hint:** No. HMAC and Base64 do not provide freshness. A shared nonce store must detect that `(keyId, nonce)` was already claimed; legitimate retries must use a new timestamp/nonce and new signature, combined with idempotency if business logic requires it.

## 14. Implementation checklist and conclusion

Before deploying Base64 signatures to production:

- [ ] The protocol explicitly defines **algorithm, raw tag length, encoding variant, padding, and signature version**.
- [ ] Only **padded standard Base64** is used for V1 signatures; do not automatically fall back to Base64URL/hex/MIME on non-conforming input.
- [ ] The client **computes raw HMAC over canonical request bytes**, then Base64-encodes the tag; do not HMAC a Base64 string instead of canonical bytes.
- [ ] The server decodes Base64 to **exactly 32 bytes**, re-encodes to guarantee canonical representation, and compares against expected HMAC using `MessageDigest.isEqual`.
- [ ] The `v1=...` header value has size limits and is not arbitrarily trimmed/lowercased/merged; block duplicate `X-Signature` at the HTTP adapter/ingress.
- [ ] **Header name** casing is handled per HTTP; the **signature value** is preserved character-for-character.
- [ ] Test vectors exist for raw MAC, Base64 string, prefix, padding, malformed input, and single-byte signed-data mutations.
- [ ] HTTP method, raw URI, signed headers, body digest, and audience are built consistently across client–proxy–gateway–backend.
- [ ] `keyId` maps to an ACTIVE credential, with key rotation/revocation; do not try multiple secrets when a signature fails.
- [ ] Timestamp/nonce are inside the canonical request and verified via clock window + atomic nonce store claim, **failing closed** if anti-replay infrastructure errors.
- [ ] Identity is trusted only after HMAC and freshness pass; the backend still enforces **authorization** for the action/resource.
- [ ] Secrets, full production signatures, or sensitive canonical requests are never placed in URLs, error responses, or logs.

**Conclusion:** **A Base64 signature is the transport representation of an HMAC result, not the authentication mechanism itself.** For a full-tag HMAC-SHA256, the result is a **32-byte raw MAC**, represented as **44 padded standard Base64 characters** (or **47 characters** with `v1=`). Client and server must agree on the wire format, reject ambiguous forms, and compare the **decoded bytes** with the expected HMAC. To genuinely authenticate HTTP requests, that signature must also be tied to an **exact canonical request**, an active secret, replay protection, key rotation, and independent authorization.
