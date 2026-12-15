# Signature Encoding in HMAC HTTP Request Authentication

## 1. Why Must Signature Representation Be Specified Precisely?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server use a **shared secret** to authenticate HTTP requests. The client constructs a **canonical request** from agreed components (method, URI/query, protected headers, and/or raw body hash), computes an HMAC over the exact **bytes** of the canonical request, and sends the signature with the request. The server reconstructs the same bytes, computes HMAC with the corresponding secret, decodes the received signature, and compares the two byte sequences.

The output of HMAC **is not text**. It is a byte sequence that may contain `0x00`, `0xFF`, or non-printable bytes. HTTP headers, however, transmit values as strings. Therefore, a **signature encoding** step is required to convert HMAC bytes into a text representation agreed upon by client, gateway, and server.

Correct flow:

```mermaid
flowchart LR
    A[Canonical request bytes] --> B[HMAC + shared secret]
    B --> C[Raw MAC bytes]
    C --> D[Encode per contract]
    D --> E[HTTP signature header]
    E --> F[Server parses, decodes, and checks format]
    F --> G[Received MAC bytes]
    A2[Canonical request bytes at server] --> B2[Compute HMAC with server secret]
    B2 --> H[Expected MAC bytes]
    G --> I[Compare MAC bytes]
    H --> I
```

**Three distinct problems** must be solved:

1. **Which message is signed?** Canonicalization defines the exact bytes of method, raw URI/query, headers/body per contract.
2. **Which algorithm generates the MAC?** For instance HMAC-SHA-256, determined by protocol version and server-side key metadata.
3. **How is the MAC transmitted?** For instance standard Base64 with padding, lowercase hex, or unpadded Base64URL.

If both parties agree on the secret and HMAC-SHA-256, yet one sends hex while the other decodes Base64, authentication fails. If both use Base64 properly yet build different canonical requests, authentication also fails. Never "fix" an error by guessing multiple encodings or altering signing rules.

After this lesson, you will be able to choose and document a signature encoding contract; implement safe encode/decode in Java; validate length and format; test through proxies/gateways; and understand its relationship to timestamp/nonce, key rotation, and authorization.

## 2. Raw MAC Bytes, Base64, Base64URL, and Hex

### 2.1 Raw MAC is the true algorithm output

Example using HMAC-SHA-256:

```text
rawBodyBytes   = actual bytes sent over HTTP
bodyHash       = SHA256(rawBodyBytes)
canonicalBytes = UTF8(canonicalRequest)
macBytes       = HMAC_SHA256(sharedSecretBytes, canonicalBytes)  // 32 bytes
signatureText  = Base64_Standard_WithPadding(macBytes)
```

**Never convert `macBytes` to a String using UTF-8 charset** to attach to a header: arbitrary byte sequences can contain invalid bytes or control characters. Calling `new String(macBytes, UTF_8)` and converting back to bytes can lose data and break the signature. Convert MAC to text strictly via the **contract-published encoder**.

The `SHA256(rawBodyBytes)` function in the example is the **body digest**, not the signature. HMAC is the keyed step over `canonicalBytes`. Another contract might use SHA-512 for the body digest and HMAC-SHA-256 for the signature; both choices must be documented separately.

### 2.2 Comparing encoding options

| Encoding | Alphabet / traits | Benefits | What must be agreed upon |
| --- | --- | --- | --- |
| **Standard Base64 RFC 4648** | `A–Z a–z 0–9 + /`, `=` padding | Compact string, well suited for HTTP headers | Whether padding is mandatory; whether newlines/spaces are forbidden |
| **Base64URL RFC 4648** | `A–Z a–z 0–9 - _`, optional or omitted padding | Easy to use in URL-safe contexts | Exact padded/unpadded variant; never mix with standard Base64 |
| **Lowercase hex** | `0–9 a–f`, two chars per byte | Easy to read in debugging and test vectors | Lock lowercase/uppercase, exact length, no `0x` prefix |
| **Raw binary** | Arbitrary bytes | No encoding step in binary transport | Do not place directly inside text HTTP headers |

A small example for the same three-byte sequence `FB FF FF`:

```text
bytes (hex):          fbffff
Standard Base64:      +///
Base64URL:            -___
Lowercase hex:        fbffff
```

`+///` and `-___` **are simply two strings representing the same three bytes**; they are not real HMAC signatures. Base64URL replaces `+` with `-` and `/` with `_`. For byte sequences without these two special characters, Base64 and Base64URL can look identical; you cannot reliably "detect encoding" from the string alone when representations overlap. Thus, encoding is a **contract**, not something the server guesses from the received value.

### 2.3 Signature length by algorithm

For a **full tag**, common lengths are:

| HMAC algorithm | Raw tag | Standard Base64 **with padding** | Base64URL **without padding** | Hex |
| --- | ---: | ---: | ---: | ---: |
| HMAC-SHA-256 | 32 bytes | **44 chars**, ends with `=` | 43 chars | 64 chars |
| HMAC-SHA-384 | 48 bytes | **64 chars**, no `=` needed | 64 chars | 96 chars |
| HMAC-SHA-512 | 64 bytes | **88 chars**, ends with `==` | 86 chars | 128 chars |

The formula for padded Base64 is `4 × ceil(n / 3)` characters where `n` is the byte count. Hex is always `2 × n` characters. Unpadded Base64URL omits one or two trailing `=` characters if they appear in the corresponding Base64 result.

**Tag length must come from the algorithm and server policy**, not from the string length sent by the client. For example, if the contract requires a full HMAC-SHA-256 tag, server decoding must yield **exactly 32 bytes**. Never accept the first 16 bytes of a tag or an arbitrary Base64 string simply because decoding succeeded.

**Truncated HMAC** is a valid variant when explicitly designed: both sides must agree on the bit length `t` and the rule of taking the leftmost `t` bits of the full tag; limit forgery attempts and accept the corresponding risk. This lesson chooses **full tag** to avoid ambiguity.

## 3. Sample Signature Encoding Contract for an HTTP API

Suppose protocol `HMAC-REQUEST/V1` uses HMAC-SHA-256, full tag, and header `X-HMAC-Signature`. Contract:

| Property | Rule in this example |
| --- | --- |
| Algorithm | `HmacSHA256` in Java, protocol name `HMAC-SHA256`; looked up by server from registered `keyId` |
| Shared secret | Random bytes provisioned over a secure channel, e.g. **32 bytes** |
| Output MAC | **32 bytes** |
| Signature transport | Header `X-HMAC-Signature` appears **exactly once** |
| Signature encoding | **Standard RFC 4648 Base64 with padding**, **no** newlines, spaces, or tabs |
| Signature text length | **44 characters**, single canonical form required |
| Canonical request | UTF-8, lines joined with `LF`, no trailing `LF` |
| Signed components | Method, raw path/query, explicitly listed headers, and SHA-256(raw body) |
| Replay protection | Epoch seconds timestamp + nonce **inside canonical request**, checked by server |
| Authorization | After authenticating key/principal, still check endpoint, tenant, and resource |

Illustrative request:

```http
POST /v1/merchants/m-42/payments?mode=online HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-HMAC-Key-Id: merchant-42:v3
X-HMAC-Timestamp: 1795838400
X-HMAC-Nonce: 9fc41749ac56ccfd4589b032779f6aee
X-HMAC-Signature: <base64-of-32-byte-mac>

{"amountMinor":250000,"currency":"VND"}
```

Canonical request **without signature**, eight lines:

```text
HMAC-REQUEST/V1
POST
/v1/merchants/m-42/payments?mode=online
content-type:application/json
x-hmac-key-id:merchant-42:v3
x-hmac-timestamp:1795838400
x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee
body-sha256:<lowercase-hex-sha256-raw-body>
```

Values inside `<...>` are placeholders for explanation only. When computing a signature, you must **replace the body hash with the actual hash** and **replace the signature header with the actual Base64**. `X-HMAC-Signature` is not placed in this canonical string, because an uncomputed signature cannot be used to generate itself.

Client steps:

```text
bodyDigestBytes  = SHA256(rawBodyBytes)
bodyDigestHex    = lowercase_hex(bodyDigestBytes)
canonicalText    = join_with_LF(eight_exact_lines)
canonicalBytes   = UTF8(canonicalText)
macBytes         = HMAC_SHA256(secretBytes, canonicalBytes)
signatureHeader  = Base64_Standard_Padded(macBytes)
```

Corresponding server steps:

```text
parseHeader(signatureHeader)            // single value, valid syntax/length
receivedMac = strictBase64Decode(...)    // exact 32 bytes
expectedMac = HMAC_SHA256(secretBytes, canonicalBytes_server)
matches     = constantTimeEqual(expectedMac, receivedMac)
```

Whether the header is named `X-HMAC-Signature`, `Authorization`, or `Signature` is not the primary security factor; the **parsing contract, signed bytes, and verification logic** determine correctness. If using `Authorization: HMAC ...`, clearly define syntax, escaping, and component order inside the header value; never borrow parsing rules from another auth scheme.

## 4. Strict Decoding: Same Bytes Should Have Only One Valid Representation

### 4.1 Do not auto-try multiple codecs

A server accepting hex, Base64, Base64URL, padded or unpadded **for the same key and same version** makes the contract hard to govern, opens ambiguity in the HTTP parser, and complicates incident investigation. The server should determine the codec from **contract metadata tied to the key/version**, and decode strictly with that codec.

For example, the following values must be **rejected** under a padded standard Base64 contract:

- A signature containing CR/LF, leading/trailing spaces, or embedded line breaks.
- A Base64URL signature containing `-` or `_`.
- Omitted trailing `=` padding when standard output requires padding.
- A 64-character hex signature instead of 44-character standard Base64.
- A signature decoding to fewer or more than **32 bytes**.
- Two `X-HMAC-Signature` headers (even with differing case), or values merged with a comma by a proxy.

In some libraries, `Base64.getDecoder().decode(...)` **can accept unpadded input**. Thus, a successful decode call alone is **not sufficient** to confirm standard Base64 per contract. The strict approach is **decode → verify byte length → re-encode with canonical codec → compare encoded string against input**. Re-encoding also rejects differing representations that decode to the same bytes (such as padding or non-canonical trailing unused bits).

### 4.2 Do not "helpfully trim" signatures outside the contract

A header value might acquire whitespace from a framework, gateway, or client SDK. If the contract forbids whitespace in the signature, the server should reject rather than `trim()` and compare. For **signed headers** (such as `Content-Type`), the contract may specify trimming ASCII whitespace at both ends *before canonicalizing*. That is a **different rule** from handling the signature header itself.

You may `trim()` in one single place **if and only if the contract defines** that behavior and every implementation follows the same rule. Never let Java, Go, Node, and proxies interpret it differently.

### 4.3 Difference between valid decoding and valid verification

When decoding succeeds, the server only knows `receivedMacBytes` is a byte sequence valid in **format**. That **does not prove the signature is valid**: it must compute `expectedMacBytes` itself using the shared secret and canonical request.

Next, the server should compare bytes with a primitive that limits timing leakage, such as `MessageDigest.isEqual(expected, received)` in Java. Avoid byte-by-byte loops returning `false` on the first mismatch; avoid substituting `String.equals` for MAC comparison.

Client error responses should follow a consistent policy (e.g., `401 Unauthorized` for authentication failure), while recording separate internal metrics for encoding errors, MAC mismatches, timestamps, or nonces. Do not leak which keys exist through detailed error messages.

## 5. Java 17+: Signing, Encoding, and Verifying Base64 Signatures

The snippet below is a **self-contained signature encoding + HMAC-SHA-256 handler**, framework-independent. The server must invoke it with:

- `secretBytes` retrieved from the key store by `keyId`; algorithm/codec bound server-side.
- `canonicalRequestBytes` constructed per contract from **raw HTTP data**.
- `signatureHeader` already verified by the HTTP adapter to be a **single value** not merged/duplicated.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSignatureCodec {
    private static final String ALGORITHM = "HmacSHA256";
    private static final int FULL_TAG_BYTES = 32;
    private static final int PADDED_BASE64_CHARS = 44;

    private HmacSignatureCodec() {}

    public static byte[] computeHmac(
            byte[] secretBytes, byte[] canonicalRequestBytes) {
        Objects.requireNonNull(secretBytes, "secretBytes");
        Objects.requireNonNull(canonicalRequestBytes, "canonicalRequestBytes");

        try {
            Mac mac = Mac.getInstance(ALGORITHM);
            mac.init(new SecretKeySpec(secretBytes, ALGORITHM));
            return mac.doFinal(canonicalRequestBytes);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("HMAC provider/key error", e);
        }
    }

    // Client or fixture side: HMAC raw bytes -> text for HTTP header.
    public static String signBase64(
            byte[] secretBytes, byte[] canonicalRequestBytes) {
        byte[] tag = computeHmac(secretBytes, canonicalRequestBytes);
        return Base64.getEncoder().encodeToString(tag);
    }

    // Server side: verifies signature only, does not check timestamp/nonce yet.
    public static boolean verifyBase64(
            byte[] secretBytes,
            byte[] canonicalRequestBytes,
            String signatureHeader) {

        if (signatureHeader == null
                || signatureHeader.length() != PADDED_BASE64_CHARS) {
            return false;
        }

        final byte[] received;
        try {
            // Standard decoder, never MIME decoder that skips whitespace.
            received = Base64.getDecoder().decode(signatureHeader);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        // Full HMAC-SHA-256 tag must be 32 bytes.
        if (received.length != FULL_TAG_BYTES) return false;

        // Enforce exact canonical padded standard Base64 representation.
        // String.equals here only checks format of public data;
        // secret MAC bytes are compared below.
        if (!Base64.getEncoder().encodeToString(received)
                .equals(signatureHeader)) {
            return false;
        }

        byte[] expected = computeHmac(
                secretBytes, canonicalRequestBytes);
        return MessageDigest.isEqual(expected, received);
    }
}
```

**Security notes explained:**

1. The algorithm is **fixed server-side** in the example: the client does not send an algorithm name to force SHA-1, SHA-512, or fallback probing.
2. `PADDED_BASE64_CHARS = 44` and `FULL_TAG_BYTES = 32` are rules for a **full HMAC-SHA-256 tag**. If using HMAC-SHA-512, build a new codec/contract with a **64-byte** raw tag, **88-character** standard Base64, and dedicated tests.
3. Decode then re-encode rejects non-canonical Base64 strings; use `Base64.getDecoder()` rather than `Base64.getMimeDecoder()` so characters are not silently skipped per MIME rules.
4. `MessageDigest.isEqual` compares **tag bytes**, not Base64 strings. Checking size and format before comparing the MAC is appropriate; probing may reveal formatting errors but does not reveal secret HMAC bytes.
5. The snippet **does not yet** check timestamp, nonce, key status, authorization, or request/body size limits. Those belong in the full HTTP authentication layer.

### 5.1 Building canonical bytes and signing in order

The example illustrates computing a **body SHA-256 digest** in hex and putting it into the canonical string. Method/path/header values must be extracted cleanly by the adapter per contract:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

byte[] rawBody = "{\"amountMinor\":250000,\"currency\":\"VND\"}"
        .getBytes(StandardCharsets.UTF_8);

String bodyHex = HexFormat.of().formatHex(
        MessageDigest.getInstance("SHA-256").digest(rawBody));

String canonical = String.join("\n",
        "HMAC-REQUEST/V1",
        "POST",
        "/v1/merchants/m-42/payments?mode=online",
        "content-type:application/json",
        "x-hmac-key-id:merchant-42:v3",
        "x-hmac-timestamp:1795838400",
        "x-hmac-nonce:9fc41749ac56ccfd4589b032779f6aee",
        "body-sha256:" + bodyHex);

byte[] canonicalBytes = canonical.getBytes(StandardCharsets.UTF_8);

// secretBytes provided by secret manager or fixture, never hardcoded.
String headerValue = HmacSignatureCodec.signBase64(
        secretBytes, canonicalBytes);

boolean signatureMatches = HmacSignatureCodec.verifyBase64(
        secretBytes, canonicalBytes, headerValue);
```

In a real HTTP server, **never reuse a canonical string sent by the client**. The server must rebuild it from the actual request, capturing raw method/path/query/body and signed headers. The signature is computed over *canonical bytes*; never compute directly over a Base64-encoded body digest unless that is the contract's specified body hash format.

### 5.2 Independent test vector to distinguish HMAC bugs from encoding bugs

**RFC 4231 Test Case 1** for HMAC-SHA-256, with a `key` of twenty `0x0b` bytes and ASCII data `Hi There`:

```text
expected HMAC-SHA256 (hex):
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

Check the MAC bytes **before** checking the encoding:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;

byte[] fixtureKey = new byte[20];
Arrays.fill(fixtureKey, (byte) 0x0b);
byte[] message = "Hi There".getBytes(StandardCharsets.US_ASCII);

byte[] expected = HexFormat.of().parseHex(
        "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7");
byte[] actual = HmacSignatureCodec.computeHmac(fixtureKey, message);
if (!MessageDigest.isEqual(expected, actual)) {
    throw new AssertionError("HMAC primitive mismatch");
}

String encoded = Base64.getEncoder().encodeToString(actual);
if (encoded.length() != 44) {
    throw new AssertionError("Expected full-tag padded Base64");
}
if (!HmacSignatureCodec.verifyBase64(fixtureKey, message, encoded)) {
    throw new AssertionError("Signature encoding/verification mismatch");
}
```

The repeated 20-byte RFC key is **test data**, not how production secrets are generated. In production, generate random secrets via `SecureRandom` (e.g., 32 bytes for HMAC-SHA-256), store them in a secret manager, and never print secrets or full signatures to logs.

## 6. Real-World Errors Caused by Encoding and HTTP Transport

### 6.1 `+` turning into a space in URL forms

In **standard Base64**, `+` is a valid character. However, in `application/x-www-form-urlencoded` data, a `+` in URL/form parameters is typically interpreted as a space unless percent-encoded.

Example with the same three bytes:

```text
Standard Base64: +///
Base64URL:       -___
```

Placing a standard Base64 signature directly into a query without escaping easily corrupts characters. Therefore, **transmit signatures in an HTTP header** over TLS. If a protocol requires placing it in the query, define exact **percent-encoding** (and address risks of URL logging/caching/sharing); never assume Base64URL is interchangeable with standard Base64.

**Never place the secret in the query, path, or headers for the client to "prove" key ownership.** The signature is the HMAC output, not a copy of the shared secret. Even though a MAC does not directly reveal the key, recording the entire request, timestamp, nonce, and signature can yield replay material within the validity window.

### 6.2 HTTP headers merged or altered

The HMAC signature is a security field sensitive to parsing. Common issues include:

- Client sends **two** `X-HMAC-Signature` headers, one valid and one fake. Gateway picks the first value, backend picks the last; the two layers see different values.
- Reverse proxy merges multiple headers into a comma-separated list, while the server only checks the first string.
- A library inserts a newline every 76 characters per **MIME Base64**, whereas the header contract requires a single line with no whitespace.
- A header was trimmed or normalized differently between client and server.
- API gateway converts HTTP/2 to HTTP/1.1; header **names** may become lowercase, while the signature **value** must retain exact ASCII bytes per contract.
- A WAF filter blocks or unusually rewrites `/`, `+`, or `=` in header values.

The server must validate **occurrence count and value shape** before computing HMAC. Never rely on `getHeader()` returning "some string" if the framework hides whether duplicates exist. When investigating, record only length, encoding type, request ID, and error codes as needed; avoid logging full signatures.

### 6.3 Base64 in the body is not the same as Base64 of the signature

In some APIs, the body may contain a `base64` payload or binary file; that is **business data**. The contract must still specify whether HMAC protects the **raw HTTP body bytes**, the **decoded body**, or a defined canonical structure.

Example:

```text
Actual HTTP body: {"payload":"AQID"}
SHA256 to sign:   SHA256(UTF8(entire original JSON))
HMAC signature:   Base64(HMAC_SHA256(secret, canonicalRequestBytes))
```

If the server decodes `AQID` into three bytes `01 02 03` and hashes those bytes instead of the raw JSON body, the result **does not match** the contract above. The distinction between *body data encoding* and *signature encoding* must be resolved directly in the specification.

## 7. Signature Encoding Does Not Replace Anti-Replay and Authorization

Correctly decoding a signature and verifying HMAC only proves the sender knows the corresponding secret and that **signed** fields remain intact. A request with a valid HMAC can still be replayed verbatim.

Suppose the contract signs **`X-HMAC-Timestamp` and `X-HMAC-Nonce`**. The server must:

1. Strictly parse epoch **seconds**, comparing against a trusted server clock within an allowed window (e.g., ±300 seconds).
2. Look up a key permitted to verify, reconstruct canonical bytes, decode the signature per key/protocol encoding, and verify the MAC.
3. Only **after the MAC succeeds**, reserve the nonce atomically via an operation like `SET key 1 NX EX ttl` in a store shared across replicas; duplicate nonce → reject replay, store failure → fail closed.
4. Create an internal principal from verified key metadata, then **authorize separately** by action, tenant, resource, and business rules.

With a **±300-second** window, a timestamp at the future edge can remain valid for **up to 600 seconds** from earliest acceptance. Nonce TTL must cover that full span plus configured clock skew/latency. A 300-second TTL in this scenario can expire early and allow replay while the timestamp is still valid.

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Single header, valid signature encoding]
    B --> C[Key, timestamp, and canonical request]
    C --> D[Compute expected MAC bytes]
    D --> E{Decoded MAC matches?}
    E -- No --> X[Reject]
    E -- Yes --> F{Atomic nonce reserve?}
    F -- Duplicate or error --> X
    F -- Succeeded --> G[Authenticated principal]
    G --> H{Authorized for action/resource?}
    H -- No --> I[403 or 404 per policy]
    H -- Yes --> J[Execute business logic with idempotency]
```

**Valid HMAC does not mean authorized:** client `merchant-42` can validly sign a request targeting `merchant-99`'s resources using its own secret. The server must deny it if the principal has not been granted access. **Nor is a nonce idempotency:** two fresh requests with different nonces yet identical transfer details can both be valid; business logic needs an idempotency key and persistent outcome tracking.

## 8. Key Rotation and Migrating Signature Encoding

During **key rotation**, the server can temporarily verify old and new key versions, each with its own secret, state, and policy. Encoding does not necessarily change when rotating keys.

Example:

| Key/version | Algorithm | Tag encoding | Status |
| --- | --- | --- | --- |
| `merchant-42:v2` | HMAC-SHA-256 | Standard Base64 with padding | Verify-only until cutover |
| `merchant-42:v3` | HMAC-SHA-256 | Standard Base64 with padding | Active |
| `merchant-99:v1` | HMAC-SHA-512 | Lowercase hex per different contract | Separate active |

The server should not try verifying one signature sequentially against multiple secrets/algorithms/codecs until one matches. **`keyId` points to a server-side metadata record** specifying the allowed algorithm and signature encoding. Key ID must also appear in the canonical request if the contract uses it. If an old key is revoked, a signature with valid encoding must still be rejected.

When **actually changing encoding**, for instance from standard Base64 to unpadded Base64URL:

1. Publish a new contract version specifying exact alphabet, padding, raw tag length, and header transport.
2. Prepare cross-language test vectors containing **HMAC bytes** and both expected text representations.
3. Issue a new key ID/version or clear version identifier, configuring the codec via server metadata; avoid accepting two ambiguous codecs for the same request.
4. Clients migrate to the new version; monitor old version usage, decode errors, and MAC errors.
5. Retire the old version/codec on schedule; ensure downgrade-prevention policies remain enforced.

To support multiple algorithms across versions (SHA-256 and SHA-512), you must also bind **tag length**, canonical protocol version, and an appropriate secret per key. **Never select an algorithm from a client-supplied `X-HMAC-Algorithm` header** passed directly to `Mac.getInstance(...)`.

## 9. Signature Encoding Test Matrix

Test **signatures at the byte level**, **HTTP wire representation**, and **full authentication flow**. A test proving only an encode/decode round-trip can still miss HMAC/canonical request bugs if both sides make the same mistake.

| Case | Input/scenario | Expected result |
| --- | --- | --- |
| E01 | HMAC-SHA-256 RFC 4231 Case 1 test vector. | Raw tag matches exact 32 bytes / standard hex prior to encoding. |
| E02 | Full 32-byte tag, padded standard Base64. | 44-char text; decodes to exact 32 bytes and re-encodes identically. |
| E03 | Same raw tag represented as hex instead of Base64. | Rejected if contract requires Base64. |
| E04 | Base64URL containing `-`/`_` under standard Base64 contract. | Rejected when syntax differs from contract. |
| E05 | Strip `=` padding from SHA-256 signature. | Rejected because it is not padded standard Base64. |
| E06 | Add space/tab, newline, or MIME line wrapping. | Rejected before comparing MAC. |
| E07 | Non-canonical Base64 string decoding to same bytes. | Caught by decode → re-encode → string comparison. |
| E08 | Decodable signature that yields only 16 bytes. | Rejected because full-tag HMAC-SHA-256 contract requires 32 bytes. |
| E09 | One MAC byte differs, while length and encoding are valid. | Decode passes, **HMAC verification fails**. |
| E10 | Wrong secret or revoked key. | Authentication fails; do not try other secrets arbitrarily. |
| E11 | Two signature headers (differing case) or comma-merged header. | Rejected as ambiguous; do not pick first/last value. |
| E12 | `+` and `/` of Base64 rewritten in query/form. | Alteration detected; recommend header transport or proper percent-encoding per contract. |
| E13 | Proxy changes raw URI/query or re-serializes JSON body. | MAC fails if those components are signed. |
| E14 | Vietnamese UTF-8 body, empty body, body with `0x00` bytes. | Client/server agree on raw body hash and signature encoding. |
| E15 | SHA-512 key full tag standard Base64. | 64-byte raw MAC, 88-char text, proper padding; rejects SHA-256 tags. |
| E16 | Old key Base64, new key Base64URL by protocol version. | Server picks **exact codec per key/version**; never guesses codec from input. |
| E17 | Expired timestamp or reused nonce, valid MAC. | No business processing because anti-replay fails. |
| E18 | Send identical signed request concurrently to two replicas. | At most one request passes atomic nonce reserve. |
| E19 | Nonce store disconnected despite valid MAC. | Fail closed; create no business side effects. |
| E20 | Valid HMAC yet principal accesses another tenant. | Authentication passes, authorization denies (`403` or `404` per policy). |
| E21 | Two requests with different nonces yet same idempotency key. | Business idempotency prevents duplicate side effects. |
| E22 | Java/Go/Node or Python sign identical secret/canonical bytes. | Raw MAC bytes and Base64 text match exactly per shared test vector. |

For integration tests, exercise **client → gateway → backend verifier → nonce store → authorizer** and observe HTTP/1.1 ↔ HTTP/2, duplicate headers, duplicate query parameters, `%2F`, `+`, gzip, and Unicode characters. Test vectors should capture **raw bytes**, not just pretty JSON or parsed objects. Use a fixed `Clock` in tests to avoid flaky timestamp failures.

### Operational observability

Measure `invalid_signature_encoding`, `wrong_tag_length`, `signature_mismatch`, `unknown_key`, `timestamp_out_of_window`, `nonce_replay`, and `gateway_canonical_mismatch` scoped by controlled key/tenant. Log correlation ID, non-sensitive key ID, encoding/version, and internal failure reason as needed; **never log raw secrets**, full signatures, or sensitive bodies. For authentication errors, avoid detailed responses that allow probing secret/key versions.

## 10. Case Study Exercise

**Prompt:** An API specifies **full-tag HMAC-SHA-256, padded standard Base64 in `X-HMAC-Signature`**. One client sends a 43-character signature omitting the trailing `=` because its SDK uses unpadded Base64URL; the Java backend sometimes still decodes it. Another gateway converts `+` in a query-placed signature into a space. A developer plans to solve this by trying `Base64.getDecoder()`, `Base64.getUrlDecoder()`, and also trying SHA-512 if the MAC does not match.

**Analysis and remediation:**

1. Full HMAC-SHA-256 is **32 bytes**, encoded as padded standard Base64 of **44 characters** ending with one `=`. A 43-character unpadded string violates the contract even if a decoder accepts it.
2. Migrate clients to send **padded standard Base64 in a header**; check duplicate headers and canonical decoding. If Base64URL must be supported, introduce an **explicit contract version**, never guessing per request.
3. Placing signatures in URLs/forms allows `+` to be interpreted as a space. Move to headers, or design explicit percent-encoding while addressing URL logging risks.
4. Do not fall back to SHA-512: that changes the MAC algorithm **unrelated** to encoding errors, while opening inconsistent policies. The server must determine the algorithm from `keyId` metadata.
5. Use shared test vectors to verify **raw HMAC bytes**, **encoded signature text**, and **canonical bytes** before and after the gateway. Only after MAC passes should nonce, principal, and authorization be evaluated.

### Self-check questions

1. Why can `new String(macBytes, UTF_8)` corrupt a signature?
2. How many characters long is a full HMAC-SHA-512 tag in padded standard Base64? How long in hex?
3. On which characters does standard Base64 differ from Base64URL? Why can't the codec always be inferred from the string?
4. Why must you decode, check byte length, and re-encode before comparing MACs?
5. Why is the **signature header** itself excluded from the canonical request in the example above?
6. Is query parameter reordering through a gateway a **canonicalization** bug or a **signature encoding** bug?
7. Why can a valid HMAC still be rejected due to a duplicate nonce or insufficient tenant permissions?
8. When key rotation and encoding migration happen concurrently, how should the server select codec and algorithm?
9. Why is `Base64.getMimeDecoder()` unsuitable for a contract forbidding whitespace?
10. Should full signatures/Base64 be written to URLs and debug logs? What information is more useful?

**Key takeaway:** **Signature encoding** converts **raw HMAC bytes → HTTP wire string → raw bytes**. Lock the codec, padding, and tag length to the **key/protocol version**, reject ambiguous representations, and compare HMAC bytes in a way that limits timing leaks. This is just one link in the chain: secure request authentication also requires properly normalizing method/URI/headers/body, enforcing **timestamp + nonce**, managing **key rotation**, and executing **independent authorization** after authentication.
