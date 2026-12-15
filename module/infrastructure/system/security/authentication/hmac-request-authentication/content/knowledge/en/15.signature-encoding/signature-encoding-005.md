# Character encoding in HMAC signature encoding for HTTP requests

## Learning objectives

After this lesson, you can:

- Distinguish **character encoding** from **signature encoding (binary signature representation)**; know exactly which step produces bytes and which step only turns bytes into text for transport.
- Explain why `HMAC-SHA256` accepts a **byte sequence**, not directly "text content" or a Java object; understand the impact of UTF-8, UTF-16, ASCII, and default charsets.
- Recognize dangerous Unicode cases: combining characters, NFC/NFD, replacement characters, unpaired surrogates, BOM, and LF/CRLF line endings.
- Design a signing contract with **explicitly pinned UTF-8**, rules for raw body, HTTP headers, request-target, percent-encoding, and a single tag format (e.g., unpadded Base64URL).
- Write Java/JCA to encode text to UTF-8 **without silently replacing invalid characters**, compute HMAC-SHA256, strictly decode the signature, and compare tags with `MessageDigest.isEqual`.
- Test compatibility across Java clients, other-language clients, proxies/gateways, and backends; distinguish character encoding bugs from key, canonicalization, replay, and authorization errors.

**Context:** This lesson belongs to the **Signature encoding** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module builds HTTP request authentication using a **shared secret** and a **canonical request** containing method, URI, headers, or body per signing contract; then verifies the signature, prevents replay via timestamps/nonces, manages key rotation, tests proxies/gateways, and separates authentication from authorization. The **Character encoding** topic focuses on the **characters → bytes → HMAC → tag encoding** boundary. There are no separate lesson-specific notes.

## 1. Two different kinds of "encoding" in a single signature

The term *encoding* often refers to two distinct transformations when implementing HMAC for HTTP:

1. **Character encoding**: converts Unicode text into **bytes** using a specified charset, typically UTF-8.
2. **Signature encoding**: after HMAC returns **MAC bytes**, converts those bytes into an **ASCII string** using a transport representation such as Base64URL or hex.

Conceptual flow:

```mermaid
flowchart TD
    A["HTTP method, URI, signed headers, body"] --> B["Canonical request contract<br/>deterministic text or byte sequence"]
    B --> C["Specified character encoding<br/>e.g., UTF-8"]
    C --> D["canonicalRequestBytes"]
    K["Shared secret: key bytes"] --> E["HMAC-SHA256"]
    D --> E
    E --> F["MAC tag: 32 binary bytes"]
    F --> G["Signature encoding<br/>Unpadded Base64URL"]
    G --> H["X-Signature: 43 ASCII characters"]
```

Example:

```text
M = canonical request text
M_bytes = UTF8(M)
tag_bytes = HMAC-SHA256(secret_key_bytes, M_bytes)
signature_text = Base64URL_NoPadding(tag_bytes)
```

At the verifier, the reverse process follows **verification logic**:

```text
signature_text_from_header --Base64URL decode--> received_tag_bytes
Actually received HTTP request --canonicalize + UTF-8--> expected_message_bytes
HMAC-SHA256(stored_key_bytes, expected_message_bytes) --> expected_tag_bytes
compare_constant_time(expected_tag_bytes, received_tag_bytes)
```

**Do not "decrypt HMAC" to recover the original message.** HMAC is a message authentication code (MAC), not data encryption that can be decrypted. Base64URL is merely a representation of a byte sequence; decoding Base64URL **does not prove** the signature is valid.

| Concept | Input | Output | Role |
|---|---|---|---|
| `UTF8(text)` | Character string | Bytes | Produces bytes for canonical parts represented as text |
| `SHA256(rawBody)` | Body bytes | 32-byte digest | Produces body fingerprint for inclusion in signed data |
| `HMAC-SHA256(K, M)` | Key bytes + message bytes | 32-byte tag | Authenticates and protects integrity of signed data |
| Base64URL | Arbitrary bytes | ASCII text | Transports tag inside HTTP header |
| Hex | Arbitrary bytes | ASCII `0-9a-f` | Displays tag in test vectors/debugging |
| URI percent-encoding | Bytes needing URI representation | `%HH` / allowed chars | Represents path/query on wire; **not** Base64URL |

## 2. Why do two visually identical strings produce different signatures?

HMAC does not know what "café" means. It only sees the **sequence of bytes**. If input bytes differ, the HMAC output normally differs, even if the displayed characters look alike.

### 2.1. UTF-8 vs. UTF-16

Example with character `é` (U+00E9):

| Representation | Bytes (hex) |
|---|---|
| UTF-8 of U+00E9 | `C3 A9` |
| UTF-16BE of U+00E9 | `00 E9` |
| UTF-16LE of U+00E9 | `E9 00` |
| UTF-8 of letter `e` + combining acute accent U+0301 | `65 CC 81` |

If a Java client uses UTF-8 while the server uses UTF-16LE for canonical text, **the two sides can never compute the same tag**. That bug cannot be fixed by changing the HMAC algorithm.

**Rule:** the signing contract must explicitly state the charset of text fed into HMAC. For new protocols, **UTF-8 without BOM** is a practical, cross-language compatible choice.

### 2.2. Unicode NFC and NFD

Two representations of `café` can **look identical**:

```text
Composed (common NFC):
  c a f é
  code points: U+0063 U+0061 U+0066 U+00E9
  UTF-8: 63 61 66 C3 A9

Decomposed (common NFD):
  c a f e ◌́
  code points: U+0063 U+0061 U+0066 U+0065 U+0301
  UTF-8: 63 61 66 65 CC 81
```

Strings may be considered equivalent under Unicode normalization yet **are not byte-identical**.

There are two possible policies:

- **Sign exact bytes:** do not normalize Unicode before hashing; the client finalizes body bytes once and sends those exact bytes. Two different representations are treated as two messages with different signatures.
- **Sign text after specified normalization:** define NFC/NFD, charset, normalization timing, and how handlers receive data; every component must apply the same algorithm. Never enable normalization on the verifier alone.

**This lesson chooses signing exact raw body bytes**, while the canonical string is constructed from a clearly defined set of HTTP fields and UTF-8 encoded. Never normalize or trim body/URI/metadata unless the contract says so.

### 2.3. A silently replaced character

A Java `String` may contain an **unpaired surrogate**: one half of a UTF-16 surrogate pair without the other half. Some default text encoders **replace malformed characters** with a question mark or replacement character instead of failing. Consequences:

- Client signs bytes after substitution with a different character.
- HTTP client/server may process or substitute differently per policy.
- Two invalid Unicode strings may be replaced into the same representation, or create hard-to-diagnose mismatches.

For text built into canonical bytes, use **`CharsetEncoder` configured with `CodingErrorAction.REPORT`** to reject input that cannot be validly UTF-8 encoded rather than silently repairing it.

### 2.4. Byte Order Mark (BOM)

UTF-8 can be written with a **BOM** of three leading bytes `EF BB BF`. UTF-8 **does not require a BOM**. If one side prepends a BOM to the canonical string while the other does not, HMAC differs.

```text
UTF-8("POST")              = 50 4F 53 54
UTF-8_BOM + UTF-8("POST")   = EF BB BF 50 4F 53 54
```

For signing protocols, **forbid BOM in canonical strings**. For bodies, either sign **exact bytes including BOM** if the contract allows it, or reject bodies with BOM and require clients to send UTF-8 without BOM. Never strip BOM before signing while letting the backend process the original data differently.

## 3. Line endings, whitespace, and byte reproducibility

Suppose a canonical request has four lines:

```text
POST
/v1/notes
host:api.example.test
x-client-id:writer-17
```

If the contract delimits lines with LF, the delimiter byte is **`0A`**. Windows CRLF is **`0D 0A`**. The text looks identical in an editor, yet the two byte sequences differ:

```text
LF:
"POST\n/v1/notes\nhost:api.example.test\nx-client-id:writer-17"

CRLF:
"POST\r\n/v1/notes\r\nhost:api.example.test\r\nx-client-id:writer-17"
```

Rules must be explicitly specified:

1. **Line order** in the canonical request must be fixed.
2. Use LF `\n` between lines, with **no** trailing LF, unless the contract deliberately requires one.
3. Signed header names use fixed casing and separator, e.g., `host:`, `x-client-id:`; do not insert spaces after colons.
4. Never use `System.lineSeparator()`, since it varies by runtime environment.
5. Never call `String.trim()`, `strip()`, or `replaceAll("\\s+", " ")` on signed fields without an exact definition; doing so can alter data.
6. Empty headers, missing headers, duplicate values, and multi-value ordering must be handled per **contract** rather than arbitrary parser behavior.

**Classic bug example:** client uses `String.join("\n", lines)`, server uses `String.join("\r\n", lines)`. Both "correctly compute HMAC-SHA256", yet signatures **never match**.

## 4. Signature encoding over HTTP: Base64URL, Base64, and hex

A full HMAC-SHA256 tag is always **32 bytes** before encoding. You cannot assume those bytes are a readable UTF-8 string; calling `new String(tagBytes, UTF_8)` is a **protocol bug** because an arbitrary tag can contain invalid UTF-8 bytes.

Use a defined **binary-to-text** representation.

| Format | For 32-byte HMAC-SHA256 tag | Typical characters | Notes |
|---|---:|---|---|
| Raw binary | 32 bytes | May be non-printable | Used when comparing bytes in verifier |
| Lowercase hex | 64 chars | `0-9a-f` | Readable in test vectors/debugging, double raw length |
| Padded standard Base64 | 44 chars | `A-Z a-z 0-9 + / =` | Contains `+` and `/` |
| **Unpadded Base64URL** | **43 chars** | `A-Z a-z 0-9 - _` | Convenient for HTTP header values |
| Padded Base64URL | 44 chars | Same as Base64URL, plus `=` | Different string from unpadded contract |

### Why 43 characters?

```text
32 bytes = 10 3-byte groups + 2 remainder bytes
10 full groups     -> 40 Base64 chars
2 remainder bytes  -> 3 Base64 chars + 1 "=" when padded

Unpadded Base64URL -> 40 + 3 = 43 ASCII characters
```

Do not put `+`, `/`, or `=` into a signature format specifying **unpadded Base64URL**, and do not append `=` to "fix" an invalid string. Hex can also be used if the protocol specifies it, but **both sides cannot pick different formats**.

### Canonical Base64URL and pad bits

A 43-character regex `[A-Za-z0-9_-]{43}` alone is **insufficient**. For a 32-byte MAC, the two low bits of the final Base64 character carry no data and must be canonically encoded. A permissive decoder can accept two distinct text strings that decode to the **exact same bytes**.

Strict policy:

```text
Receive X-Signature
  -> verify single header, length, and alphabet
  -> Base64URL decode
  -> verify 32 bytes
  -> Base64URL re-encode, no padding
  -> require re-encoded string == original received string
  -> compare HMAC bytes
```

For example, 32 bytes of all `0x00` have an unpadded Base64URL representation of **43 `A` characters**. Replacing the last character with `B` may still decode to the same 32 bytes on a permissive decoder. The **re-encode and compare text** procedure rejects that variant. This test **only checks format**; it does not imply a 32-byte all-zero tag is a valid HMAC signature.

## 5. Charset boundaries of HTTP headers, URI, and body

An HTTP request has components with **different character rules**. Do not blindly apply `String.getBytes(UTF_8)` and assume all bytes are properly canonicalized.

### 5.1. Signed headers and signature header

HTTP header names follow token syntax and do not carry free-form Unicode. Header values are also governed by protocol/parser rules and may traverse multiple HTTP versions. Hence, a clean HMAC profile should:

- Keep **signature text** strictly ASCII using unpadded Base64URL.
- Constrain `clientId`, `keyId`, timestamp, and nonce to a **restricted ASCII grammar**.
- Avoid free-form Unicode in authentication headers lacking explicit protocol encoding.
- Pin `Host`/`:authority` and `Content-Type` explicitly; never trust self-declared `X-Forwarded-*` values.
- Reject duplicate or ambiguous headers before verification, rather than letting ingress pick the first value while the backend picks the last.

If an application must protect a Unicode value in a business header, **specify its ASCII representation**, such as an explicit contract encoding, and sign that representation. Never place raw Unicode into HTTP headers assuming every proxy/framework preserves the bytes verbatim.

### 5.2. URI and percent-encoding

In a URI, a Unicode character can be encoded to UTF-8 and represented using **`%HH`**.

Example:

```text
Character "é" (U+00E9)
UTF-8 bytes: C3 A9
Percent-encoding: %C3%A9
```

Two URIs `/v1/notes/caf%C3%A9` and `/v1/notes/cafe%CC%81` may render nearly identically after decoding yet **have different raw request-targets**. Nor should `%2F` (encoded slash) be treated as a `/` path segment separator, nor decoded twice. URL libraries may return differing **raw path** and **decoded path** values.

When signing with HMAC, choose one of two explicit policies:

1. **Sign the raw request-target** and reject ambiguous or unsupported percent-encoding representations.
2. **Canonicalize the URI using a published algorithm**: decoding rules, UTF-8, normalization, percent-hex casing, query ordering, duplicates, and re-encoding; verifier/router/backend must share the exact semantics.

**Never mix the client's raw path with the server's decoded path.** That causes HMAC mismatches and risks routing discrepancies if the verifier and handler select different resources.

### 5.3. Raw body bytes and payload charset

`Content-Type: application/json; charset=utf-8` describes how to interpret data; it **does not automatically turn received bytes into valid UTF-8**. Encoding validity must still be checked per media type and API policy.

If the contract signs the raw body:

```text
bodyDigest = SHA256(exactRawBodyBytes)
canonicalLine = "body-sha256:" + Base64URL_NoPadding(bodyDigest)
```

then **never**:

- Parse JSON and re-serialize it with another library before hashing.
- Alter whitespace, field ordering, Unicode escapes, normalization, or newlines assuming the bytes stay identical.
- Read the body as a `String` using the OS charset and convert back with `getBytes()`.
- Strip BOM, trim the body, or gzip/ungzip when the signing contract does not explicitly define such transformations.

For instance, these JSON texts carry essentially identical semantic data yet have different bytes:

```json
{"note":"café"}
```

```json
{"note":"caf\u00e9"}
```

In the second JSON, the six ASCII characters `\u00e9` sit in the body text (when sent in JSON escape syntax), rather than the two UTF-8 bytes `C3 A9`. Raw body hashes differ; this is the expected behavior when an API chooses exact bytes.

## 6. A practice signing contract `hmac-utf8-v1`

Example server-to-server application with endpoint:

```http
POST /v1/notes HTTP/1.1
Host: api.example.test
Content-Type: application/json; charset=utf-8
X-Client-Id: writer-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <base64url-nonce-128-bit>
X-Signature: <base64url-hmac-tag>

{"note":"café"}
```

Items in `<...>` are placeholders only. Contract `hmac-utf8-v1` intentionally fixes the **route and Host** so learners can isolate encoding errors, rather than serving as a production protocol covering arbitrary URIs.

### 6.1. Request component rules

| Component | Illustrative contract rule |
|---|---|
| Method | `POST` only |
| Request-target | Exactly `/v1/notes`, no query |
| Public Host | Exactly `api.example.test`, **validated by ingress** |
| Content-Type | Exactly `application/json; charset=utf-8` |
| Client/Key ID | ASCII `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` |
| Timestamp | Canonical decimal Unix seconds, no whitespace or arbitrary leading zeros |
| Nonce | 16 random bytes encoded as unpadded Base64URL = 22 characters |
| Body | Raw UTF-8 bytes without BOM, strict UTF-8; size-limited, unmodified by proxies |
| Body digest | `SHA-256` of **exact raw body bytes**; unpadded Base64URL |
| Canonical text | Fixed-order lines delimited by LF; no trailing LF |
| Canonical text encoding | **UTF-8 without BOM**, reject Java strings containing unpaired surrogates |
| MAC | `HMAC-SHA256` with secret bytes for `(environment, clientId, keyId)` |
| Signature header | Single `X-Signature`; unpadded Base64URL, exactly 43 ASCII characters |
| Algorithm/version | Fixed by endpoint and server policy; no downgrade via arbitrary client choice |

### 6.2. Canonical string

```text
POST
/v1/notes
host:api.example.test
content-type:application/json; charset=utf-8
x-client-id:writer-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<base64url-nonce-128-bit>
body-sha256:<base64url-sha256-of-exact-raw-body>
```

**Byte conversion steps:**

1. Finalize raw UTF-8 body once; sign **the exact bytes that will be sent**.
2. Compute SHA-256 of the raw body and encode the digest with unpadded Base64URL.
3. Join canonical text in exact order using LF (`0A`), with **no trailing LF**.
4. Encode canonical text as UTF-8 **without BOM**.
5. Compute `HMAC-SHA256(secretBytes, canonicalBytes)`.
6. Encode the 32-byte HMAC tag into an unpadded Base64URL ASCII signature; attach it to `X-Signature`.

For example, body `{"note":"café"}` has raw UTF-8 bytes containing `C3 A9`. If a client switches representation to a body with JSON Unicode escapes while keeping the old signature, the body hash changes and HMAC fails. If the backend needs Unicode-normalized text comparison, run that logic **after verifying exact bytes**, or design a protocol version explicitly specifying normalization for all parties.

## 7. Java 17+: strict UTF-8, body digest, and Base64URL signature

The Java example below depends only on the JDK. It focuses on **character-to-byte rules** and **tag representation**; HTTP parsers, key stores, and nonce stores are discussed separately after the code.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class StrictUtf8HmacV1 {
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/notes";
    private static final String CONTENT_TYPE =
            "application/json; charset=utf-8";
    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64URL =
            Base64.getUrlEncoder().withoutPadding();
    private static final int MAX_BODY_BYTES = 16 * 1024;

    private StrictUtf8HmacV1() {}

    public record RequestParts(
            String method, String rawTarget, String effectiveHost,
            String contentType, String clientId, String keyId,
            String timestamp, String nonce, byte[] rawBody) {}

    // Reject malformed Java UTF-16 (e.g. unpaired surrogates), do not
    // silently replace invalid chars with '?' or replacement character.
    public static byte[] encodeUtf8Strict(String value) {
        if (value == null) {
            throw new IllegalArgumentException("Null canonical text");
        }
        try {
            ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(value));
            byte[] result = new byte[buffer.remaining()];
            buffer.get(result);
            return result;
        } catch (CharacterCodingException invalidText) {
            throw new IllegalArgumentException(
                    "Canonical text contains invalid Unicode", invalidText);
        }
    }

    // Validate raw body as strict UTF-8; do not decode and re-serialize.
    private static void validateBody(byte[] body) {
        if (body == null || body.length == 0 ||
                body.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException("Invalid body length");
        }
        if (body.length >= 3 &&
                (body[0] & 0xff) == 0xef &&
                (body[1] & 0xff) == 0xbb &&
                (body[2] & 0xff) == 0xbf) {
            throw new IllegalArgumentException("UTF-8 BOM is forbidden");
        }
        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(body));
        } catch (CharacterCodingException invalidBytes) {
            throw new IllegalArgumentException(
                    "Body is not strict UTF-8", invalidBytes);
        }
        // Not JSON schema validation: backend must parse JSON
        // over the exact body bytes verified by the verifier.
    }

    private static boolean validNonce(String value) {
        if (value == null || !NONCE.matcher(value).matches()) {
            return false;
        }
        try {
            byte[] bytes = Base64.getUrlDecoder().decode(value);
            return bytes.length == 16 &&
                    B64URL.encodeToString(bytes).equals(value);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    public static String canonical(RequestParts r)
            throws GeneralSecurityException {

        if (r == null ||
                !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.effectiveHost()) ||
                !CONTENT_TYPE.equals(r.contentType()) ||
                r.clientId() == null || !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null || !ID.matcher(r.keyId()).matches() ||
                r.timestamp() == null ||
                !TIMESTAMP.matcher(r.timestamp()).matches() ||
                !validNonce(r.nonce())) {
            throw new IllegalArgumentException("Invalid signed fields");
        }

        validateBody(r.rawBody());
        String bodyDigest = B64URL.encodeToString(
                MessageDigest.getInstance("SHA-256").digest(r.rawBody()));

        return String.join("\n",
                "POST",
                TARGET,
                "host:" + HOST,
                "content-type:" + CONTENT_TYPE,
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "body-sha256:" + bodyDigest);
    }

    private static byte[] tag(byte[] secret, RequestParts r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        // NEVER use default charset or no-arg String.getBytes().
        return mac.doFinal(encodeUtf8Strict(canonical(r)));
    }

    public static String sign(byte[] secret, RequestParts r)
            throws GeneralSecurityException {
        return B64URL.encodeToString(tag(secret, r));
    }

    public static boolean verify(
            byte[] secret, RequestParts received, String encodedSignature)
            throws GeneralSecurityException {

        if (encodedSignature == null ||
                !SIGNATURE.matcher(encodedSignature).matches()) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(encodedSignature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32 ||
                !B64URL.encodeToString(supplied).equals(encodedSignature)) {
            return false;
        }

        final byte[] expected;
        try {
            expected = tag(secret, received);
        } catch (IllegalArgumentException badRequest) {
            return false;
        }
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {

        // Simulates key provisioning; do not generate a fresh key per request at verifier.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);

        String composedJson = "{\"note\":\"café\"}";
        String decomposedJson = "{\"note\":\"cafe\u0301\"}";

        RequestParts signed = new RequestParts(
                "POST", TARGET, HOST, CONTENT_TYPE,
                "writer-17", "k2",
                Long.toString(Instant.now().getEpochSecond()),
                B64URL.encodeToString(nonceBytes),
                encodeUtf8Strict(composedJson));

        String signature = sign(secret, signed);
        if (!verify(secret, signed, signature)) {
            throw new AssertionError("Valid signature was rejected");
        }

        // Text looks identical visually, yet raw UTF-8 bytes differ.
        RequestParts changedBody = new RequestParts(
                signed.method(), signed.rawTarget(), signed.effectiveHost(),
                signed.contentType(), signed.clientId(), signed.keyId(),
                signed.timestamp(), signed.nonce(),
                encodeUtf8Strict(decomposedJson));

        if (Arrays.equals(signed.rawBody(), changedBody.rawBody())) {
            throw new AssertionError("Unicode test data must differ");
        }
        if (verify(secret, changedBody, signature)) {
            throw new AssertionError("Changed Unicode bytes were accepted");
        }

        // Invalid UTF-8: C3 requires a continuation byte; 28 is invalid.
        try {
            RequestParts broken = new RequestParts(
                    signed.method(), signed.rawTarget(),
                    signed.effectiveHost(), signed.contentType(),
                    signed.clientId(), signed.keyId(), signed.timestamp(),
                    signed.nonce(), new byte[] {(byte) 0xc3, 0x28});
            sign(secret, broken);
            throw new AssertionError("Invalid UTF-8 was accepted");
        } catch (IllegalArgumentException expected) {
            // PASS: did not replace invalid byte with another character.
        }

        // Unpaired surrogate in a Java String must be rejected.
        try {
            encodeUtf8Strict("invalid:\uD800");
            throw new AssertionError("Invalid surrogate was accepted");
        } catch (IllegalArgumentException expected) {
            // PASS.
        }

        if (signature.length() != 43) {
            throw new AssertionError("Expected 43-char Base64URL MAC");
        }
        System.out.println("Character-encoding HMAC checks: PASS");
    }
}
```

### What does the code demonstrate?

- **Text → bytes:** `encodeUtf8Strict` uses `CharsetEncoder` with `REPORT` and never silently replaces unpaired surrogates. The canonical string becomes UTF-8 bytes **without BOM**.
- **Body:** `validateBody` rejects invalid UTF-8/BOM per profile, while the digest is still computed over **rawBody**; do not re-serialize a decoded body before hashing.
- **Tag:** `Mac.getInstance("HmacSHA256")` returns a 32-byte raw tag, which is then encoded as unpadded Base64URL. The verifier checks alphabet/length and runs **decode → re-encode** to reject noncanonical forms.
- **Comparison:** `MessageDigest.isEqual` compares expected and received raw tag bytes. Using a suitable comparison method **does not automatically make the entire HTTP pipeline constant-time**; key lookup and infrastructure errors still have distinct timing characteristics.
- **Unicode:** a body with composed `é` and a body with `e + combining accent` render similarly yet have different raw bytes, so they cannot share a signature.
- **Boundary:** `canonical` constrains method/path/host/content-type to avoid context confusion. It **must never hardcode a constant Host** in an HTTP adapter while skipping validation of the authority sent by the client.

### Scope outside the code snippet

`StrictUtf8HmacV1` is a **cryptography and character-encoding example**, not a production HTTP filter. In practice, you need:

- An HTTP parser detecting missing/duplicate headers, controlling request-target, Host/`:authority`, Content-Type, and body size limits.
- Selection of the **trusted effective host** from the ingress that routed the request; never trust client-supplied `X-Forwarded-Host`.
- A key store looking up the exact `(environment, clientId, keyId, service/audience)` and verifying the key state is still permitted to verify.
- Server clock checking timestamps; a shared nonce store writing atomically per replay policy.
- Backend JSON parsing **over the exact verified body**, checking schema, tenant/resource/operation, and enforcing authorization.
- Logs/metrics free of raw secrets, sensitive data, or unbounded raw bodies.

The example stores raw secrets in `byte[]` for illustration; production requires a secret manager/KMS, access controls, and a key rotation process. Never generate a fresh random key inside the verifier per request.

## 8. Java character encoding pitfalls to avoid

| Coding pattern or situation | Problem | Mitigation |
|---|---|---|
| `text.getBytes()` | Default charset varies by environment/JDK and config; lacks explicit contract | `getBytes(StandardCharsets.UTF_8)` or strict encoder when invalid data must be rejected |
| `new String(rawBytes)` | Uses default charset and may misinterpret bytes | Decode only with the contract-specified charset; use strict decoder if needed |
| `new String(hmacBytes, UTF_8)` | Arbitrary binary MAC is not guaranteed to be valid UTF-8 | Use Base64URL/hex |
| `String.trim()` on canonical field | Alters bytes and may strip meaningful spaces | Do not auto-trim; define canonical normalization upfront |
| `System.lineSeparator()` | CRLF/LF differs across OSes | Use fixed LF `\n` |
| Calling `Normalizer.normalize(text, NFC)` on one side only | Unicode canonicalization diverges between sides | Do not normalize if protocol signs exact bytes; if used, version it |
| Adding UTF-8 BOM on client | Adds `EF BB BF` outside the contract | Reject or explicitly specify signing bytes with BOM |
| Decoding and re-serializing JSON before hashing | Alters whitespace, escaping, field order | Hash exact raw body bytes |
| Signature header uses standard Base64 when server expects Base64URL | `+`/`/`/`=` outside grammar | Use the single pinned signature encoding |
| Decoder accepts multiple equivalent Base64 forms | Canonical signature string is not unique | Decode, verify length, then re-encode and compare string |
| Signing Unicode directly inside raw HTTP headers | HTTP parsers/proxies may handle it differently | Explicit ASCII wire encoding and shared contract |
| Client auto-encodes Unicode URIs | Raw `%HH` target differs across libraries | Pin percent-encoding and sign consistent targets |
| Gateway auto-gzips/ungzips or modifies body | Hashed bytes differ from what was signed | Fix body extraction point, block transforms, or define a new contract |
| Modifying `Content-Type`/charset after signing | Handler may interpret bytes differently | Sign media type/charset and reject mismatches |

**Diagnosing failures in the right order:** on an HMAC mismatch, inspect **key bytes**, **canonical request bytes**, **charset**, **raw body bytes**, **tag encoding**, and **proxy transformations** before suspecting the HMAC algorithm is broken. When debugging in a secure test environment, you can compare **SHA-256 of canonical bytes** to locate divergences, while never writing plaintext secrets or personal data to logs.

## 9. Interacting with API gateways and polyglot systems

Suppose the client uses Java, the gateway uses another runtime, the verifier uses Java, and the backend uses a different JSON framework. Boundaries can transform data:

```mermaid
sequenceDiagram
    autonumber
    participant C as Java Client
    participant G as API Gateway
    participant V as Java HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant B as Backend
    C->>C: Serialize JSON UTF-8 once
    C->>C: Hash raw body, canonicalize LF + UTF-8
    C->>C: HMAC-SHA256; Base64URL tag
    C->>G: HTTPS request + raw body + ASCII signature
    G->>G: Parse HTTP; block ambiguous headers/authority
    G->>V: Request per contract, signed bytes unchanged
    V->>V: Validate format, strict UTF-8, and signed fields
    V->>K: Lookup key by clientId/keyId/env/audience
    K-->>V: Key permitted to verify
    V->>V: Rebuild canonical bytes, HMAC, compare tag
    alt Invalid HMAC or invalid key
        V-->>C: Reject authentication
    else Valid HMAC
        V->>N: Atomic insert-if-absent(clientId, nonce)
        alt Nonce already used or store error
            V-->>C: Reject replay / fail closed
        else Fresh nonce
            N-->>V: Inserted
            V->>B: Verified principal + body/context
            B->>B: Parse/validate/authz/idempotency
            B-->>C: Business response
        end
    end
```

### Concrete proxy issues

1. **Host rewriting:** client signs `api.example.test`, upstream sees `service.internal`. The verifier must use the **ingress-validated** public host or verify prior to rewrite; never trust client-sent `X-Forwarded-Host`.
2. **Path/query normalization:** frameworks decode/encode URIs differently, including Unicode percent-encoding. Sign only contract-allowed targets and handle them consistently at the router.
3. **Body transformation:** a gateway may decompress, reformat JSON, or alter newlines/body encoding; under a raw-body contract, any such change breaks the signature.
4. **Duplicate headers:** HTTP/1.1 and HTTP/2 have different header rules; layers must never pick conflicting `Content-Type` or `X-Signature` values.
5. **HTTP framing:** translating chunked HTTP/1.1 to HTTP/2 changes framing, yet **raw representation body bytes after de-framing** must match the signed boundary. Never hash chunk-size framing bytes if client and server agreed to hash representation bytes.
6. **Backend re-interpretation:** if the verifier merely checks valid UTF-8 while the backend reads with another charset or normalizes in a way affecting authorization decisions, HMAC protection becomes semantically inconsistent.

A solid test criterion: **same body and same canonical fields → identical SHA-256 of canonical bytes on client and verifier**, whether the client runs on Windows/Linux or traverses a gateway. If bytes actually differ, tests must surface that difference via mismatch or rejection rather than mutating data to "make the signature pass."

## 10. Timestamp, nonce, and key rotation are not encoding problems

A signature with valid Base64URL format and valid canonical UTF-8 can still be **replayed**. An attacker can replay the entire HTTP request with the exact same tag, timestamp, and nonce.

Responsibilities must remain separated:

- **Timestamp:** signed in the canonical request with a consistent decimal format; verifier checks the time window (e.g., ±300 seconds with synchronized clocks).
- **Nonce:** signed, with sufficient entropy and uniqueness per policy, e.g., 16 CSPRNG bytes encoded as 22-character Base64URL. Nonces also have explicit wire-encoding rules.
- **Nonce store:** once HMAC matches, perform **atomic insert-if-absent** for `(clientId, nonce)` in a store shared across all replicas; TTL covers the entire period the request could still be accepted.
- **Key rotation:** `keyId` selects a secret version, not the secret itself. The verifier looks up `(env, clientId, keyId, audience)`, checks ACTIVE/VERIFY_ONLY/REVOKED; during overlap windows old/new versions may be accepted per policy, and after revocation the old key must be rejected across all replicas.
- **Secret compromise:** anyone knowing the secret can mint **new signatures** over new UTF-8 bodies with new timestamps/nonces. Replay protection cannot cure secret compromise; revocation and rotation are mandatory.
- **Authorization:** HMAC only authenticates a party able to use the key and the integrity of signed data. The authenticated principal still needs authorization for the request's tenant, resource, method, and operation. Valid encoding does not imply any JSON payload is permitted to execute.

If an API creating notes/payments can be retried after timeouts, consider an **idempotency key** and dedicated transaction handling; if sent by the client, it should be signed or bound in a trusted context. Never treat a nonce as an automatic replacement for business idempotency.

## 11. Character encoding and signature encoding test matrix

| Test | Mutation or input | Expected |
|---|---|---|
| Happy path | Valid UTF-8 body, contract Host/URI/headers, valid key | HMAC passes; proceed to replay/authz |
| UTF-8 vs. UTF-16 | One side encodes canonical string as UTF-16 | HMAC mismatch |
| NFC vs. NFD | Composed `café` vs. `cafe + U+0301` in body | Raw body digests differ; old tag cannot be reused |
| Invalid UTF-8 body | Byte sequence `C3 28` | Reject under `hmac-utf8-v1` |
| UTF-8 BOM | Body begins with `EF BB BF` | Reject under strict profile |
| Unpaired surrogate | Java string contains lone `\uD800` | Strict UTF-8 encoder rejects |
| LF vs. CRLF canonical | Line separator changed from `0A` to `0D 0A` | HMAC mismatch |
| Trailing LF | One side appends trailing newline to canonical | HMAC mismatch |
| Body whitespace | JSON gets extra space/newline | Raw body digest differs; old tag fails |
| JSON Unicode escape | Raw `é` changed to `\u00e9` text in JSON | Raw body differs; old signature fails |
| Unpadded Base64URL tag | 32-byte MAC → 43 ASCII chars | Accept if HMAC verifies |
| Padded Base64 | 44 chars ending with `=` | Reject `hmac-utf8-v1` format |
| Hex tag | 64 hex chars | Reject format even though same bytes representable |
| Standard Base64 `+`/`/` | Outside Base64URL alphabet | Reject |
| Noncanonical pad bits | Decodes to same bytes yet re-encodes differently | Reject |
| Unicode signature text | Non-ASCII character sent in `X-Signature` | Reject |
| Invalid signature length | Missing/extra character | Reject |
| Duplicate signature/header | Two `X-Signature` or `Content-Type` headers | Reject at ingress/parser |
| Raw URI percent-encoding | `%C3%A9` altered to another URI representation | Handle explicitly or reject; never sign a different target from handler |
| Host rewritten | Public Host differs from internal Host | Use trusted public authority; never trust raw forwarding headers |
| Gateway transforms body | Proxy alters charset/compression/JSON | HMAC mismatch or reject per contract |
| Cross-language fixture | Java, Go, Node send same exact canonical bytes/secret | HMAC bytes and Base64URL tag must match |
| Multi-replica replay | Replay identical signature + nonce | At most one request passes shared nonce gate |
| Revoked old key | Tag valid with old secret | Reject per key state |
| Wrong tenant | Valid HMAC but principal lacks permission | Authentication passes; authorization denies |

### Inspect encoding at the byte level, not by eye

When two implementations disagree, build a **test fixture with known canonical bytes and MAC outputs**:

```text
fixture:
  secret_hex: <32-byte-secret-in-hex>
  method: POST
  raw_target: /v1/notes
  raw_body_hex: <exact-body-utf8-in-hex>
  canonical_hex: <exact-canonical-bytes-in-hex>
  mac_hex: <32-byte-HMAC-SHA256>
  mac_base64url: <43-char-tag>
```

Each client/server must compare `canonical_hex` before comparing HMAC. `<...>` strings here are **placeholders**, not production secrets or test vectors. **RFC 4231 HMAC-SHA256 test vectors** can be added to verify the cryptographic layer independently of HTTP canonicalization.

**Never log production secrets**, print raw bodies with sensitive data, or dump canonical strings containing private tokens/headers just for debugging. For real data, use metrics, generic error codes, appropriate fingerprints, and controlled test environments.

## 12. Common design mistakes

1. **Confusing UTF-8 with Base64:** UTF-8 solves text → bytes; Base64 solves bytes → ASCII. Never use Base64 instead of character encoding for messages.
2. **Turning an HMAC tag directly into a `String`:** random byte arrays are not valid UTF-8 text; always encode with Base64URL/hex.
3. **Not pinning charset:** default charsets differ across client/server or change across runtime upgrades.
4. **Using `String.getBytes()` or `new String(bytes)` without specifying charset:** destroys reproducibility and can corrupt data.
5. **Signing canonical strings with CRLF on one side and LF on the other:** tag mismatch unrelated to secret quality.
6. **Auto-normalizing Unicode or trimming before signing on one side only:** signed data diverges from business-processed data.
7. **Decoding invalid UTF-8 with replacement characters:** masks malformed input and alters messages.
8. **Silently adding/stripping BOM:** changes signed bytes; requires an explicit policy.
9. **Allowing multiple equivalent signature text forms:** padded/unpadded Base64, hex, and noncanonical pad bits cause log/cache/validator discrepancies.
10. **Auto-decoding/encoding URIs or JSON in gateways:** canonical bytes mismatch, or verifier and backend target different resources/tenants.
11. **Verifying only the signature while skipping nonce/key state:** replays or revoked secrets can still slip through.
12. **Treating a valid signature as successful authorization:** a valid client is not automatically authorized across every tenant and resource.

## 13. Hands-on exercise: synchronizing encoding across Java client and gateway

A `notes-api` system exposes `POST /v1/notes` behind a reverse proxy. A Java client signs HMAC-SHA256 with a shared secret; the verifier runs across three replicas; the backend parses JSON with a `note` field containing Vietnamese text, diacritics, and emojis.

Complete the following:

1. Write the `hmac-utf8-v1` contract specifying method, request-target, Host, Content-Type, client/key IDs, timestamp, nonce, body digest, and unpadded Base64URL signature format.
2. For bodies `{"note":"café"}`, `{"note":"cafe\u0301"}`, `{"note":"xin chào 👋"}`, and `{"note":"caf\u00e9"}`, record the **exact UTF-8 bytes** and SHA-256 digest of each body; explain which cases render alike yet produce different signatures.
3. Write a client that serializes JSON once, encodes UTF-8 without BOM, generates a fresh nonce, builds an LF-delimited canonical string, signs with `javax.crypto.Mac`, and sends the exact signed bytes.
4. Write a verifier using strict `CharsetEncoder`/`CharsetDecoder` wherever converting text/bytes, rejecting unpaired surrogates and invalid UTF-8/BOM per contract, decoding the 32-byte Base64URL tag, and comparing with `MessageDigest.isEqual`.
5. Run the same test fixture in Java and at least one other language; prove `canonical bytes` match **before** comparing HMAC bytes/tags.
6. Route requests through the gateway and test changing charset, Unicode normalization, Host, raw URI, body newlines, JSON escaping, duplicate headers, or body compression; document rejection/mismatch cases.
7. Test replaying the same nonce across three replicas, `k1 → k2` rotation, and a validly signed request lacking permission to create a note in another tenant.
8. Propose recovery for client timeouts: a new nonce alone does not solve idempotency; describe the retry policy for endpoints with side effects.

**Pass criteria:** Consistent evidence of **text → canonical UTF-8 bytes → HMAC raw bytes → Base64URL text** on both client and verifier. No unexpected Unicode normalization, body re-serialization, BOM, newline, or proxy rewrites. Replay protection, key rotation, and authorization are enforced **outside the encoding step**.

---

## Key takeaway

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, **character encoding** determines the bytes HMAC actually signs, while **signature encoding** determines how the binary tag is formatted for HTTP transport. With a UTF-8 signing contract, lock down **exact canonical bytes**, LF, BOM, Unicode normalization, and raw body; HMAC-SHA256 produces a 32-byte tag, representable as **43 unpadded Base64URL characters**. Never let HTTP clients, proxies/gateways, or backends silently alter charset, URI, or body after signing. Valid signatures still require **timestamp/nonce anti-replay**, **key rotation management**, and **resource-level authorization**.
