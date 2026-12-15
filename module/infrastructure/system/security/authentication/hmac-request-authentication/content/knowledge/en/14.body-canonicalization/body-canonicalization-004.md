# JSON body in Body canonicalization

> **Chapter:** Body canonicalization  
> **Lesson:** JSON body — choosing and validating the body representation used in HMAC HTTP request signatures.  
> **Context:** Designing HTTP request authentication using a shared secret and a canonical request comprising method, URI, signed headers, and body per contract. Content relates to Java 17, timestamp/nonce replay protection, key rotation, proxies/gateways, and distinguishing authentication from authorization.

## 1. Why is a JSON body an issue for HMAC?

An HTTP client sends an order creation command:

```http
POST /v1/orders?mode=commit HTTP/1.1
Host: orders.example.test
Content-Type: application/json
X-Client-Id: partner-01
X-Key-Id: partner-2026-11
X-Timestamp: 1795800000
X-Nonce: Bph1bgR7mMYnUnkY_UY6NA
X-Signature: <base64url-hmac-sha256>

{"orderId":"ORD-1024","amount":100000,"currency":"VND"}
```

Assuming sender and receiver share the same secret and agree to sign the critical HTTP components, the server must know **which body goes into the HMAC calculation**.

JSON is a structured data format, whereas HMAC operates on **bytes**. Two JSON documents can carry the exact same business information yet have different bytes:

```json
{"orderId":"ORD-1024","amount":100000,"currency":"VND"}
```

```json
{
  "currency": "VND",
  "amount": 100000,
  "orderId": "ORD-1024"
}
```

At a typical JSON object level, these name/value pairs can be considered the same data. Yet they differ in key order, whitespace, and newlines, so:

```text
SHA256(rawJsonA) != SHA256(rawJsonB)   (in practice)
HMAC(secret, bytesA) != HMAC(secret, bytesB)
```

The question is not "how does HMAC understand JSON?", but rather **which byte representation of JSON the signing contract decides to protect**.

There are two major design directions:

1. **Sign raw body bytes:** Hash the actual sent/received body bytes and put the digest into the canonical request. This approach is simple, protects the exact representation, and is usually easier to audit.
2. **Sign canonical JSON bytes:** Parse JSON under strict rules, re-serialize according to a specified canonical JSON algorithm, and sign the canonical bytes. This allows multiple equivalent JSON representations to yield the same signature, but is error-prone if parsers, numbers, Unicode, and duplicate keys are inconsistent.

**The choice must be recorded in the signing profile.** Never let the client sign raw body bytes while the server re-serializes JSON, nor silently try both raw and canonical until one MAC matches.

## 2. Body canonicalization is not the same as JSON serialization

Commonly confused steps:

| Step | Input | Output | Role |
| --- | --- | --- | --- |
| HTTP body framing | Bytes of the HTTP message after protocol framing handling | Body content handed by the HTTP stack to the application | Determines what the actual request body is |
| JSON parsing | Body bytes in allowed charset/encoding | Object/array/number/string/boolean/null | Checks syntax, interprets data |
| JSON canonicalization | Valid parsed JSON model | A deterministic JSON byte sequence per algorithm | Used only if the signing profile requires canonical JSON signing |
| Cryptographic digest | A chosen byte sequence | 32-byte SHA-256 digest | Binds body content into the canonical request |
| HMAC | Shared secret + canonical HTTP request bytes | MAC/tag | Authenticates integrity of signed data |

**Normal serialization is not necessarily canonicalization.** A serializer can vary property order by library, change number formatting, escape Unicode characters, or add trailing whitespace or newlines. Java, JavaScript, and Go implementations may emit different bytes for the same business JSON object.

### 2.1 JSON objects and arrays have different properties

For example:

```json
{"a":1,"b":2}
```

and:

```json
{"b":2,"a":1}
```

are typically treated as the same set of properties if the object has unique key names and the application does not depend on property order.

However:

```json
["a","b"]
```

and:

```json
["b","a"]
```

are **not equivalent** because element order in an array is meaningful. An algorithm that "sorts all of JSON" including arrays will alter business data. If using canonical JSON, perform only transformations **explicitly defined by the chosen algorithm**; never sort arrays or string contents.

### 2.2 "Same meaning" also depends on the application

Even when two JSON documents are considered equivalent in the data model, **the backend must remain consistent** in how it parses and uses them. If the verifier parses with one library while the business handler parses with another, the two sides may treat duplicate properties, very large numbers, or escapes differently.

Security requires: **the verified data must be the executed data**. Binding a canonical representation with HMAC does not compensate for a bug where the API reads a different representation to calculate money, select a tenant, or decide permissions.

## 3. Strategy A: signing raw JSON body bytes

This is the recommended starting point for many HMAC APIs. Instead of canonicalizing JSON internally, the contract signs the **digest of the body bytes defined at the trust boundary**:

```text
bodyDigestHex = lowercase_hex(SHA256(rawBodyBytes))
canonicalRequest = version + LF + audience + LF
                 + method + LF + rawTarget + LF
                 + signedHeaders + LF + bodyDigestHex
tag = HMAC_SHA256(sharedSecret, UTF8(canonicalRequest))
```

The server **does not need** to reorder keys or strip JSON whitespace to verify the signature. The client signs the exact bytes it sends, and the server checks the exact bytes it receives under the contract.

### 3.1 Advantages of raw-byte signing

- Easy to specify: "hash the exact byte sequence," independent of how serializers order properties.
- Detects every byte-level change in the body, including whitespace, newlines, escapes, number representations, or key order.
- Applicable to many payload types beyond JSON when the protocol properly defines `Content-Type`/`Content-Encoding`.
- Easy to produce golden test vectors: raw bytes, SHA-256 digest, and HMAC tag.
- Reduces parser differential risk **during MAC calculation** because HMAC does not need to understand JSON.

### 3.2 Trade-offs to accept

- Two JSON documents that are equivalent at the business level but differ in bytes yield different MACs.
- Proxies must not reformat, "prettify," alter newlines, change encoding, or modify the body after the signing point without a corresponding re-signing contract.
- If the client signs JSON serialized at one point while the HTTP library sends a re-serialized version, the signature fails.
- Streaming, body compression, and body buffering must be designed so the verifier hashes **the exact bytes the handler uses**.

Therefore, for raw-byte signing, **serialize JSON once**, use those bytes for digest/HMAC calculation, and transmit the **same immutable byte array or stream** over HTTP. Avoid a "serialize to sign, then re-serialize to send" cycle.

### 3.3 Body digest differs from HMAC

A common structure:

```text
rawBodyBytes = UTF8('{"amount":100000}')
bodyHash = SHA256(rawBodyBytes)
messageToSign = canonicalHttpFields + LF + hex(bodyHash)
hmacTag = HMAC_SHA256(secret, UTF8(messageToSign))
```

The SHA-256 body digest **is unkeyed**; any party can recompute it. It serves as a fixed-size representative of the body inside the canonical request. The **outer HMAC layer** binds that digest along with method, URI, headers, and client/key context using the shared secret.

If a client merely sends a self-declared `X-Body-SHA256` and the server verifies HMAC over that header, the server must still **recompute the digest from the real body** and compare. Never trust a client-supplied digest without binding it to the processed body.

## 4. Strategy B: signing canonical JSON bytes

If a protocol specifically requires that JSON differing in whitespace or property order still produce the same signature, a formal **JSON canonicalization** must be defined.

A prime example is **JSON Canonicalization Scheme (JCS, RFC 8785)**: it defines a deterministic JSON representation where object properties are sorted per JCS rules and numbers/strings are serialized under explicit technical constraints. JCS is **not** simply "sort keys alphabetically and strip whitespace."

If choosing JCS, client and server must agree on:

- The algorithm version/specification (e.g., JCS RFC 8785), not a vague "canonical JSON" label.
- Valid JSON input requirements, handling of duplicate object keys, and out-of-range values.
- Sorting **property names by UTF-16 code units** in JCS, rather than locale collation or arbitrary UTF-8 bytes.
- ECMAScript/JCS number serialization rules: exponents, decimal points, negative zero, precision; take special care when transactions involve **monetary amounts**.
- String escaping rules and Unicode preservation; do not apply Unicode NFC/NFD normalization unless the algorithm requires it.
- Handling JSON arrays: preserve element order.
- Converting the result to UTF-8 bytes before hashing/HMAC.
- Cross-language independent test vectors.

**JCS generally assumes a JSON data model aligned with I-JSON**, including constraints to avoid cross-implementation ambiguity. If financial data contains exact decimals or large integers that cannot be safely represented in the number model required by the algorithm, design the schema with **decimal strings having an explicit grammar** or choose raw-byte signing. Never silently round monetary amounts before signing.

### 4.1 Why "minify + sort keys" is not JCS

The following operations **do not produce a sufficiently rigorous canonical JSON algorithm**:

```text
json.replaceAll("\\s+", "")
serializeObjectWithAlphabeticKeys()
JSON.stringify(parseJson(input))
```

Because:

- Removing whitespace with regex can strip **whitespace inside JSON strings**, corrupting values.
- Sorting keys by locale/UTF-8/Unicode code point may differ from the chosen algorithm's comparator.
- A serializer might write `1.0`, `1`, `1e0`, or handle `-0` differently.
- String escaping may differ (`"/"`, `"\/"`, `"\u0061"`, raw UTF-8).
- Duplicate properties might be kept first, kept last, or rejected depending on the parser.
- Invalid Unicode cases (such as lone surrogates) must be rejected rather than silently repaired during signing.

### 4.2 If canonical JSON is needed, do not roll your own with regex

Preferably use a tested library supporting **one exact canonical JSON specification**, while configuring the parser to reject duplicate properties and invalid values before canonicalization. Document the algorithm name, version, and numeric mapping per schema on both client and server.

Pseudocode:

```text
rawBody = receiveExactlyOnceAtTrustedBoundary()
validateContentTypeAndContentEncoding()
json = strictParseUtf8Json(rawBody)
rejectDuplicateKeys(json)
validateSchemaAndNumberSemantics(json)
canonicalJsonBytes = canonicalizePerChosenSpecification(json)
bodyDigest = SHA256(canonicalJsonBytes)
canonicalHttpBytes = buildFromActualHttpRequest(..., bodyDigest)
expectedTag = HMAC(secretForClientAndKeyId, canonicalHttpBytes)
compareTagBytes(expectedTag, receivedTag)
```

If the backend executes business logic on JSON, use the **same parsed and verified object**, or the exact verified bytes with the exact same parser; never re-parse with a different configuration. Avoid TOCTOU (*time-of-check to time-of-use*): verifying one object while the handler re-reads a modified stream/raw body.

## 5. JSON differences that belong in the threat model

| Case | Two representations | Impact on raw-byte signing | Decision needed if canonicalizing JSON |
| --- | --- | --- | --- |
| Whitespace | `{"a":1}` and `{ "a": 1 }` | Digest differs | Outside-string whitespace can typically be stripped per spec |
| Property order | `{"a":1,"b":2}` and `{"b":2,"a":1}` | Digest differs | Sort object properties per published rule |
| Array order | `[1,2]` and `[2,1]` | Digest differs | **Must not** sort arrays |
| Number lexical form | `1`, `1.0`, `1e0` | Raw bytes differ | Must follow chosen number serialization rule |
| Negative zero | `-0` and `0` | Raw bytes differ | Follow spec; evaluate business meaning |
| String escapes | `"a"` and `"\u0061"` | Raw bytes differ | Parse/escape consistently |
| Unicode normalization | `"\u00E9"` and `"e\u0301"` | Raw bytes differ | Do not auto-equate without explicit rule |
| Duplicate object key | `{"role":"user","role":"admin"}` | Raw digest protects bytes, does not decide which value parser picks | **Reject** to prevent parser differentials |
| Large integers | `9007199254740993` | Raw digest remains deterministic | Avoid precision loss in IEEE 754 double implementations |
| Monetary decimals | `0.1`, `0.10` | Raw bytes differ | Use appropriate decimal schema, never auto-round |
| null vs absent | `{"x":null}` and `{}` | Raw digest differs | Do not auto-merge if backend gives them different semantics |
| UTF-8 BOM | With/without leading BOM | Raw digest differs | Contract should forbid BOM or handle explicitly |
| Trailing newline | With/without LF after JSON | Raw digest differs | Raw bytes protected exactly as sent |
| Invalid UTF-8 | Undecodable byte sequence | Digest still computable on raw bytes | Parser must reject; do not replace with U+FFFD |
| JSON comments/trailing comma | `{"a":1,}` or comment | Raw bytes differ | Strict JSON must reject unless a specific profile applies |

### 5.1 Duplicate keys: dangerous even when HMAC matches

Suppose the request body is:

```json
{"amount":100,"amount":100000}
```

One parser may pick the first value, another the last value, or reject it. If the system verifies HMAC over raw bytes, the tag can be completely valid, yet verifier and backend **may still interpret different amounts**.

Therefore, for transactional APIs:

1. Use a strict JSON parser configured to **reject duplicate object keys**.
2. Avoid parsing once at the gateway and again at the backend under different rules.
3. Never use one parser for authorization and another for business logic.
4. Validate schema, ranges, and data types **after** HMAC verification and before executing the transaction; format checks can occur earlier to cap resources, but never trust the client before authentication.
5. If the system only expects a fixed JSON schema, prefer rejecting ambiguous inputs over silently "fixing" them.

**HMAC authenticates bytes; it does not automatically guarantee a single JSON interpretation.**

### 5.2 Numeric and monetary values

With money, a very real risk is one side using exact decimals while the other uses floating-point. For example, values exceeding JavaScript's safe integer threshold can be altered upon parse/re-serialize.

Choose a schema with clear semantics:

```json
{"amountMinorUnits":100000,"currency":"VND"}
```

or:

```json
{"amount":"1000.00","currency":"USD"}
```

If using decimal strings, define a grammar for sign, fractional digits, leading/trailing zeros, and range; do not treat two representations as identical unless defined by the contract. When signing raw bytes, numbers must still be validated against the business schema, though the digest does not depend on serializer round-tripping.

### 5.3 Unicode and JSON strings

Unicode has two layers to distinguish:

- **JSON source byte representation:** e.g., direct UTF-8 versus `\uXXXX` escapes.
- **String value after JSON parsing:** a Unicode string can be written via various escapes, yet not all visually identical strings share the same code points.

If the contract signs raw bytes, preserve the exact byte sequence. If using canonical JSON, follow the specification's rules accurately and avoid altering Unicode normalization when the server checks resources, tenants, usernames, or object keys.

## 6. Where is HTTP content actually hashed?

A common mistake is the client computing SHA-256 at one layer while the server verifies at **a different layer after the body has been transformed**.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway/Proxy
    participant V as HMAC verifier
    participant B as Business handler
    C->>C: Serialize JSON to raw bytes
    C->>C: Hash bytes + HMAC canonical request
    C->>G: HTTP body + headers + signature
    G->>G: HTTP framing / optional transformations
    G->>V: Body at agreed trust boundary
    V->>V: Check size, encoding, method, URI, headers
    V->>V: Hash exact contract body bytes
    V->>V: Build canonical request and compare HMAC
    alt Invalid MAC
        V-->>C: Reject
    else Valid MAC
        V->>V: Check signed timestamp / atomic nonce claim
        V->>B: Forward verified payload
        B->>B: JSON schema + authorization + business logic
    end
```

### 6.1 Transfer framing is not body content

In HTTP/1.1, `Transfer-Encoding` may split a body into chunks during transmission. Those framing control bytes **are not inherently part of the JSON payload** the application receives after HTTP parsing.

A raw-byte signing contract should define the body as the **payload bytes delivered by the HTTP stack to the verifier after message framing handling**, at the proper trust boundary. Do not sign chunk size markers, HTTP/2 DATA frame boundaries, or raw TCP streams unless the application protocol requires it.

If HTTP trailers exist, they also need an explicit policy and must not be confused with signed headers at the start of the request.

### 6.2 Content-Encoding and decompression

Example of a client sending compressed JSON:

```http
Content-Type: application/json
Content-Encoding: gzip
```

There are at least two distinct choices:

- **Sign compressed bytes:** the server hashes compressed payload bytes after transfer framing, before decompression. The body used by business logic after decompression must be securely linked to the verified bytes; `Content-Encoding` must be bound.
- **Sign decompressed bytes:** the server/verification gateway must enforce deterministic decompression rules and resource limits; the client must sign the exact post-decompression bytes per contract.

**Do not mix the two choices.** If the gateway decompresses while the backend checks the digest of the originally compressed body, the MAC will differ. If the gateway passes `Content-Encoding` without binding it in the signature, the backend could interpret the payload differently.

For practice, the simplest approach is **accepting only absent or `identity` `Content-Encoding` per policy**, uncompressed UTF-8 JSON bodies, and exact `Content-Type: application/json`. Size limits must be enforced both **before and after decompression** if production supports compressed bodies to prevent decompression bombs.

### 6.3 Content-Length, Transfer-Encoding, and request smuggling

Ambiguous framing headers, multiple conflicting `Content-Length` headers, or front/back parser discrepancies can cause the verifier to sign/verify one payload while the backend processes another. This is an **HTTP message parsing/trust boundary** issue, not a flaw in the HMAC primitive.

The gateway must enforce HTTP framing, reject ambiguous requests, and ensure only the verified payload is forwarded downstream. Never use a client-declared `X-Body-Hash` header as the source of truth instead of real body bytes.

### 6.4 Do not read the body twice with different results

In Java web frameworks, the request body is usually a single-read stream. If the verifier reads the stream to compute the digest and then the controller reads a different stream or a deserialized/re-serialized body, issues arise:

- The backend receives no body because the stream was consumed.
- The backend processes different bytes from the verified copy.
- Memory spikes due to unbounded buffering.
- Incorrect middleware ordering causes HMAC to check a payload after an unspecified transformation step.

You need a size-bounded adapter that captures the body at a trusted point, computes the digest, verifies the signature, and **passes the exact immutable bytes / verified parsed object** to subsequent layers. For large payloads, streaming digests can be used, but you still must avoid executing side effects before verification completes.

## 7. Canonical request contract for JSON raw bytes

For practice, choose the signing profile `hmac-json-raw-v1`:

| Component | Illustrative value | Rule |
| --- | --- | --- |
| Version | `hmac-json-raw-v1` | Fixed and signed |
| Audience | `orders-api-prod` | Server-configured, never freely taken from client |
| Method | `POST` | Actual method at trust boundary |
| Target | `/v1/orders?mode=commit` | Raw target at the agreed verification point |
| Content-Type | `application/json` | UTF-8 JSON only, no arbitrary parameters in this example |
| Client ID | `partner-01` | Checked by server key resolver |
| Key ID | `partner-2026-11` | Bound to an active secret |
| Timestamp | Unix epoch seconds | Signed; server checks time window |
| Nonce | Unpadded Base64URL, 16 bytes | Signed; server claims atomically |
| Body digest | Lowercase hex SHA-256 | Hash of exact raw JSON body bytes |

Join lines with a single LF byte `0x0A`, UTF-8, **no trailing LF**:

```text
hmac-json-raw-v1
orders-api-prod
POST
/v1/orders?mode=commit
application/json
partner-01
partner-2026-11
<unix-timestamp>
<random-nonce>
<sha256-hex-of-raw-json-bytes>
```

Client signing:

```text
rawBody = exactlyBytesSentOverConfiguredHttpPayloadBoundary
digest = lowercase_hex(SHA256(rawBody))
canonicalBytes = UTF8(joinFieldsWithLF(version, audience, method,
              rawTarget, contentType, clientId, keyId,
              timestamp, nonce, digest))
signature = BASE64URL_NO_PADDING(
              HMAC_SHA256(sharedSecret, canonicalBytes))
```

The server reconstructs the **exact same byte sequence** from the received request. Do not place the signature header into the signed data itself; do not treat client-sent "canonical JSON" in a header as truth. If the application relies on Host/authority, tenant, `Content-Encoding`, or other signed headers, add them to the profile or bind them reliably at the gateway.

Once `hmac-json-raw-v1` is selected, **never automatically fall back to JSON canonicalization** if raw MAC verification fails. Falling back makes the contract ambiguous and may accept bodies that the backend handles differently.

## 8. Java 17: signing and verifying a raw JSON body

The example below compiles directly on JDK 17 with no external libraries. It illustrates the **exact distinction between raw-byte signing and JSON semantic equivalence**.

The program:

1. Generates a test shared secret using `SecureRandom`.
2. Creates a timestamp and random nonce for the request.
3. Hashes raw JSON bytes with `MessageDigest SHA-256`.
4. Constructs the canonical HTTP request with the body digest.
5. Computes the tag via `Mac.getInstance("HmacSHA256")` and `Mac.init`.
6. Verifies the Base64URL tag with format checks and `MessageDigest.isEqual`.
7. Tests a JSON body with reordered properties/whitespace and a body with a tampered amount.

**Limitations:** JDK 17 has no built-in JSON parser in Java SE; this snippet only demonstrates body hashing and HMAC, **and does not claim the body is parsed/validated as valid JSON**. Production must use a strict JSON parser/schema and reject duplicate keys per policy.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RawJsonBodyHmacDemo {
    private static final String MAC_ALGORITHM = "HmacSHA256";
    private static final String AUDIENCE = "orders-api-prod";
    private static final int MAX_BODY_BYTES = 1_048_576;

    private RawJsonBodyHmacDemo() {}

    // Checks UTF-8 and BOM only; NOT a JSON parser.
    private static boolean validUtf8Body(byte[] rawBody) {
        if (rawBody == null || rawBody.length == 0
                || rawBody.length > MAX_BODY_BYTES) {
            return false;
        }
        if (rawBody.length >= 3
                && (rawBody[0] & 0xff) == 0xef
                && (rawBody[1] & 0xff) == 0xbb
                && (rawBody[2] & 0xff) == 0xbf) {
            return false; // Demo profile rejects UTF-8 BOM.
        }

        try {
            StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(rawBody));
            return true;
        } catch (CharacterCodingException invalidUtf8) {
            return false;
        }
    }

    private static boolean validNonce(String nonce) {
        if (nonce == null
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(nonce);
            return decoded.length == 16
                    && Base64.getUrlEncoder()
                            .withoutPadding()
                            .encodeToString(decoded).equals(nonce);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
    }

    static byte[] canonicalRequestBytes(
            String method,
            String rawTarget,
            String contentType,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody) throws GeneralSecurityException {

        if (!"POST".equals(method)
                || !"/v1/orders?mode=commit".equals(rawTarget)
                || !"application/json".equals(contentType)
                || clientId == null
                || !clientId.matches("[A-Za-z0-9._-]{1,64}")
                || keyId == null
                || !keyId.matches("[A-Za-z0-9._-]{1,64}")
                || timestamp == null
                || !timestamp.matches("[1-9][0-9]{9,11}")
                || !validNonce(nonce)
                || !validUtf8Body(rawBody)) {
            throw new IllegalArgumentException(
                    "Request outside signing contract");
        }

        byte[] bodyDigest =
                MessageDigest.getInstance("SHA-256").digest(rawBody);
        String bodyDigestHex =
                HexFormat.of().formatHex(bodyDigest);

        String canonical = String.join("\n",
                "hmac-json-raw-v1",
                AUDIENCE,
                method,
                rawTarget,
                contentType,
                clientId,
                keyId,
                timestamp,
                nonce,
                bodyDigestHex);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] macBytes(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance(MAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, MAC_ALGORITHM));
        return mac.doFinal(message);
    }

    static String sign(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        byte[] tag = macBytes(secret, canonical);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(tag);
    }

    static boolean verify(
            byte[] secret, byte[] canonical, String signature)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32
                || signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            return false;
        }

        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }

        if (supplied.length != 32
                || !Base64.getUrlEncoder()
                        .withoutPadding()
                        .encodeToString(supplied).equals(signature)) {
            return false;
        }

        byte[] expected = macBytes(secret, canonical);
        return MessageDigest.isEqual(expected, supplied);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        SecureRandom rng = new SecureRandom();
        byte[] secret = new byte[32];
        rng.nextBytes(secret);

        byte[] nonceBytes = new byte[16];
        rng.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(nonceBytes);
        String timestamp =
                Long.toString(Instant.now().getEpochSecond());

        // Two JSON objects with identical property names/values, differing
        // in key order and whitespace on the wire.
        byte[] bodyA = (
                "{\"orderId\":\"ORD-1024\","
                + "\"amount\":100000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        byte[] bodyB = (
                "{ \"currency\": \"VND\","
                + " \"amount\": 100000,"
                + " \"orderId\": \"ORD-1024\" }"
        ).getBytes(StandardCharsets.UTF_8);

        byte[] tampered = (
                "{\"orderId\":\"ORD-1024\","
                + "\"amount\":900000,\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        byte[] canonicalA = canonicalRequestBytes(
                "POST", "/v1/orders?mode=commit",
                "application/json", "partner-01",
                "partner-2026-11", timestamp, nonce, bodyA);

        byte[] canonicalB = canonicalRequestBytes(
                "POST", "/v1/orders?mode=commit",
                "application/json", "partner-01",
                "partner-2026-11", timestamp, nonce, bodyB);

        byte[] canonicalTampered = canonicalRequestBytes(
                "POST", "/v1/orders?mode=commit",
                "application/json", "partner-01",
                "partner-2026-11", timestamp, nonce, tampered);

        String signature = sign(secret, canonicalA);

        System.out.println("Raw bodies equal: "
                + MessageDigest.isEqual(bodyA, bodyB));
        System.out.println("Canonical bytes equal: "
                + MessageDigest.isEqual(canonicalA, canonicalB));
        System.out.println("Original valid: "
                + verify(secret, canonicalA, signature));
        System.out.println("Reordered JSON valid: "
                + verify(secret, canonicalB, signature));
        System.out.println("Modified amount valid: "
                + verify(secret, canonicalTampered, signature));
        System.out.println("Exact replay MAC valid: "
                + verify(secret, canonicalA, signature));
    }
}
```

Compile/run:

```bash
javac RawJsonBodyHmacDemo.java
java RawJsonBodyHmacDemo
```

Expected output:

```text
Raw bodies equal: false
Canonical bytes equal: false
Original valid: true
Reordered JSON valid: false
Modified amount valid: false
Exact replay MAC valid: true
```

Interpretation:

- **Raw bodies equal: false:** JSON may represent the same property pairs, yet bytes differ.
- **Canonical bytes equal: false:** The body digest sits inside the canonical HTTP request, so changing bytes alters the canonical request.
- **Original valid:** Signature matches the original raw body.
- **Reordered JSON valid: false:** Body A's tag cannot be reused for body B because the demo's contract is **raw-byte signing**, not JCS.
- **Modified amount valid: false:** Changing the amount also causes the body digest and MAC to mismatch.
- **Exact replay MAC valid: true:** Resending the exact request still yields a valid HMAC; the timestamp/nonce replay gate must block subsequent uses.

**Important limitation to read carefully:** To focus on the body topic, `verify` takes pre-built canonical bytes. In a real HTTP verifier, **never accept canonical bytes from the client**; reconstruct them from the actual request, hash the raw body yourself, and check key ID, timestamp, nonce, and authorization. The example also does not parse JSON or check duplicate keys; a strict JSON parser is required before business logic.

## 9. Complete verifier architecture with JSON body

```mermaid
flowchart TD
    A["Receive HTTP request"] --> B{"HTTP framing, body size, headers valid?"}
    B -->|No| X["Reject"]
    B -->|Yes| C{"Content-Type/Encoding match signing profile?"}
    C -->|No| X
    C -->|Yes| D["Read raw body at trust boundary; cap bytes"]
    D --> E["Look up active key by client ID + key ID + audience"]
    E --> F{"Key/profile allowed?"}
    F -->|No| X
    F -->|Yes| G["Compute body digest per chosen raw/JCS profile"]
    G --> H["Build canonical HTTP bytes from real request"]
    H --> I["HMAC(secret, canonical bytes), compare tag"]
    I --> J{"MAC matches?"}
    J -->|No| X
    J -->|Yes| K{"Signed timestamp valid?"}
    K -->|No| X
    K -->|Yes| L["Claim signed nonce atomically in replay store"]
    L --> M{"Claim definitively succeeded?"}
    M -->|"Duplicate / error / unknown"| X
    M -->|Yes| N["Strict JSON parse + validate schema"]
    N --> O["Authorize by client + resource + action"]
    O --> P["Execute business logic with idempotency"]
```

### 9.1 Key lookup and rotation

A typical mapping:

```text
(clientId, keyId, audience, signingProfile)
    -> active shared secret
```

During rotation, both the current key and previous key may be allowed during an explicit transition window. Expired or revoked keys must be rejected. Never try all keys; never let the client choose an algorithm or canonical JSON strategy outside the allowed policy list.

Switching from raw JSON body signing to JCS is a **signing profile change**, not just a key change: it requires a new version, test vectors, anti-downgrade rules, and a client migration schedule. If a client sends an old version past its sunset deadline, reject before business logic.

### 9.2 Timestamp/nonce remain mandatory

HMAC over raw JSON does not prevent replay on its own. The server must:

- Sign timestamp and nonce in the canonical request.
- Validate timestamp within the accepted window, e.g., ±300 seconds.
- Claim the signed nonce **once** in a shared store via atomic insert-if-absent.
- Use a TTL covering the full window during which the request could remain valid (for ±300 seconds, the span from earliest acceptance to final expiration can be nearly 600 seconds; add an appropriate margin).
- **Fail closed** when the replay store times out, fails over, or returns an indeterminate result.

Do not run business logic before MAC, timestamp, and nonce have passed. Do not claim nonces from requests that have not passed HMAC verification, preventing attackers from exhausting the replay store.

### 9.3 Authorization and idempotency

A client with a valid HMAC can still send a valid JSON body attempting to access a tenant or resource it does not own. After authentication, the server must check action/resource/tenant permissions against the authenticated identity. HMAC only protects signed data; it does not grant authorization.

For payment/order operations, retrying with a **fresh nonce** can still produce another validly signed request for the same operation. You need a transaction ID or idempotency key bound into the signed message and result-persistence mechanisms to prevent duplicate side effects. Nonce and idempotency solve two distinct problems.

## 10. JSON body canonicalization test matrix

Testing should distinguish **raw-body signing** from **canonical-JSON signing** because a case rejected by the raw profile may be accepted by a JSON canonicalization profile.

| Test case | Mutation | Raw-byte signing | Canonical JSON profile |
| --- | --- | --- | --- |
| Baseline | Valid body/headers/key | MAC matches | MAC matches if implementation conforms to spec |
| Change whitespace outside strings | Add SP/LF between properties | Old MAC fails | May produce same canonical if algorithm allows |
| Reorder object properties | Swap key order A ↔ B | Old MAC fails | May produce same canonical if object valid and sorted properly |
| Reorder array | `[1,2]` ↔ `[2,1]` | Old MAC fails | **Must differ**, never sort arrays |
| Change amount | `100000` ↔ `900000` | Old MAC fails | Old MAC fails |
| Escaped string | `"a"` ↔ `"\u0061"` | Old MAC fails | Result per canonical JSON spec |
| Number representation | `1` ↔ `1.0` | Old MAC fails | Must follow profile's number serialization rule |
| Large integer | Exceeds safe integer range of some runtimes | Raw digest still deterministic | Schema/profile must handle safely or reject |
| Unicode normalization | NFC ↔ NFD | Raw digest differs | Do not auto-normalize unless spec requires |
| Duplicate property | `{"a":1,"a":2}` | May have valid MAC on those bytes | **Reject** before business/canonical interpretation |
| Invalid UTF-8 | Malformed byte sequence | Bytes can be hashed, yet JSON invalid | Reject |
| UTF-8 BOM | Leading BOM in body | Digest differs or forbidden by profile | Policy must be clear; demo rejects |
| Trailing comma/comments | Non-standard JSON syntax | May be hashed, yet strict parser rejects | Reject |
| `Content-Type` changed | `application/json` ↔ other type | MAC/policy rejects | MAC/policy rejects |
| Gzip body | Gateway compresses/decompresses | Must hash exact contract bytes | Must decode/parse strictly per contract |
| Proxy reformats JSON | Reformats body after client signs | MAC mismatch | Equivalent only if canonical algorithm and data are valid |
| Query/URI altered | Modify path/mode | MAC fails if signed | MAC fails if signed |
| Duplicate HTTP header | Two `X-Client-Id` or `Content-Type` headers | Reject ambiguity | Reject ambiguity |
| Replay exact request | Keep body/nonce/signature | HMAC valid, nonce blocks | HMAC valid, nonce blocks |
| Replay store unavailable | Claim timeout | Fail closed | Fail closed |
| Key rotation | Expired/revoked Key ID | Reject | Reject |
| Valid HMAC, wrong permission | Body references another tenant | Authorization rejects | Authorization rejects |

### 10.1 Golden vectors for raw-byte signing

Vectors must record **exact bytes**, not merely the parsed JSON object:

```text
profile: hmac-json-raw-v1
algorithm: HmacSHA256
test_secret_hex: <32-byte-test-key-in-hex>
method: POST
raw_target: /v1/orders?mode=commit
content_type: application/json
client_id: partner-01
key_id: partner-2026-11
timestamp: <fixed-test-timestamp>
nonce: <fixed-base64url-test-nonce>
raw_json_body_utf8_hex: <exact-raw-body-bytes>
body_sha256_hex: <64-lowercase-hex>
canonical_http_utf8_hex: <exact-canonical-bytes>
hmac_sha256_hex: <64-lowercase-hex>
signature_base64url: <43-character-tag>
```

Placeholders in the documentation are **field descriptions**, not precomputed vectors. In real tests, populate data/values generated by an independent verification implementation and compare across client/server languages. If both sides share the same buggy canonicalization library, a "sign then self-verify" test can still pass falsely.

### 10.2 Golden vectors for canonical JSON

If an API adopts JCS, vectors should include:

- JSON source bytes and expected **strict parse** outcome.
- Exact JCS canonical bytes, with hex.
- Body digest of the canonical JSON bytes.
- HTTP canonical bytes and HMAC tag.
- Negative vectors for duplicate keys, invalid Unicode, out-of-range numbers, and parser-differential cases.
- Vectors proving JSON differing in whitespace/property order yields identical canonical output **when guaranteed by spec**, while arrays with different order produce different output.

Do not mix raw-profile and JCS results in a single test suite without clear versioning; likewise, never assume JavaScript's `JSON.stringify` equals JCS for all inputs without verifying the full algorithm.

### 10.3 Troubleshooting procedure for HMAC mismatches

1. Determine the allowed signing profile: raw JSON or canonical JSON, version, and HMAC algorithm.
2. Verify client/key ID, audience, key rotation status, and exact secret bytes.
3. Verify method, raw target, signed headers, `Content-Type`, and `Content-Encoding` at the trust boundary.
4. Compare raw body byte length, SHA-256 digest, and the exact bytes hashed; for the raw JSON profile, **do not use deserialized JSON**.
5. If using canonical JSON, verify strict parser, duplicate keys, Unicode, numbers, property order, and canonical output bytes.
6. Compare canonical HTTP UTF-8 bytes (using test vectors with non-sensitive data), LF newlines, and field order.
7. Finally check HMAC algorithm, Base64URL/hex encoding, and tag comparison.

In production, never log raw shared secrets, expected MACs, sensitive JSON bodies, or full canonical strings containing customer data. Use correlation IDs, profile, key ID, body length, error category, and safely evaluated diagnostic digests for debugging.

## 11. Practice exercises

**Exercise 1 — Changing whitespace:** Using the Java 17 demo, sign `{"a":1,"b":2}`, then verify `{ "a": 1, "b": 2 }` with the old tag. Why does HMAC fail even though the objects may be equivalent?

**Exercise 2 — Property and array ordering:** Given two JSON objects with different property order and two arrays with different element order, explain when a JSON canonicalization profile may treat them as equivalent and why arrays must never be auto-sorted.

**Exercise 3 — Duplicate keys:** Construct JSON `{"amount":100,"amount":999999}`. Test a parser configured to reject duplicates and one that keeps the last value. Why does a valid raw HMAC not guarantee consistent semantics? Propose a parse-once-and-reject policy.

**Exercise 4 — Unicode and numbers:** Compare `"\u00E9"` with `"e\u0301"`; `1` with `1.0`; and large integers. Choose raw signing or canonical JSON per requirement and state testable rules.

**Exercise 5 — Content-Encoding:** Suppose a client signs gzip-compressed bytes while the gateway decompresses before the backend. Determine the verifier placement or a new contract version so one payload is not signed while another is processed.

**Exercise 6 — Key rotation and replay:** Sign a request with an active key, signed timestamp, and nonce. After initial acceptance, resend the exact request. Verify that HMAC may still match yet the replay store rejects; with a revoked key, the request must be blocked by key policy.

**Exercise 7 — Spring/Servlet integration:** Sketch a filter that reads the raw body once with a size limit, computes the digest, and passes the verified body to the controller. Identify where to reject duplicate HTTP headers, invalid `Content-Type`, duplicate JSON properties, replay-store timeouts, and authorization checks.

## 12. Self-check questions

1. Why cannot HMAC automatically know that two JSON representations with different bytes share the same meaning?
2. What is the difference between signing raw JSON body bytes and signing canonical JSON bytes?
3. When should you choose raw-byte signing to reduce risk?
4. Why is calling a JSON serializer with "minify + sort keys" insufficient to claim JCS compliance?
5. If JSON contains duplicate object keys, does a valid MAC prove the backend will interpret the exact same amount?
6. For JSON arrays, can elements be sorted for canonicalization like object properties?
7. Why do floating-point/large integers and Unicode require strict rules when signing canonical JSON?
8. If the client signs gzip-compressed bytes while the backend hashes decompressed bytes, what happens?
9. In a Java web framework, why should the verifier not hash a body from one stream while the controller processes another copy?
10. Is a body SHA-256 digest an authentication signature that used a secret?
11. When switching from a raw profile to JCS, why do you need a new profile version and downgrade protection?
12. Does a valid HMAC on a JSON body automatically prevent replay and grant operation authorization?

**Remember:** JSON body canonicalization is a **decision about which bytes are signed**, not JSON formatting aesthetics. For HTTP HMAC, signing **raw body bytes** is the simplest, clearest choice when client and server can transmit bytes intact; if equivalent JSON representations must yield identical signatures, you must use a strictly implemented and tested canonical JSON specification, guarding against duplicate keys, numeric errors, and parser differentials. Either way, the server must rebuild the canonical HTTP request from real data, verify the MAC with an active key, prevent replay via timestamp/nonce, and enforce authorization and business idempotency.
