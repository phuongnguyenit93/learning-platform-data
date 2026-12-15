# Decode signature: decoding HMAC signatures before verifying HTTP requests

In **HMAC request authentication**, the signature is normally sent over HTTP as a **character string** in a header, whereas the true output of the HMAC algorithm is a **byte sequence**. Upon receiving a request, the server must **decode the signature** per the published encoding, verify the tag length, independently compute HMAC from the canonical request and shared secret, and compare **tag bytes**. Successfully decoding Base64 alone **does not** prove the request is valid.

The **Decode signature** lesson belongs to the **Signature encoding** chapter of module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. This module designs HTTP request authentication using a shared secret and a canonical request containing method, URI, headers, or body per signing contract. The lesson focuses on **strictly converting the signature string received from HTTP into bytes**, avoiding ambiguity between Base64, Base64url, and hex; while connecting to canonical requests, timestamp/nonce anti-replay, key rotation, proxy/gateway testing, and distinguishing **authentication** from **authorization**.

**Principle:** Encoding does not add cryptographic security to HMAC. It merely carries a binary tag over a text transport channel. The server must select **a single encoding and canonical form** per signing contract version—never sequentially try decoders until one succeeds.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish **tag bytes**, **encoded signature strings**, **body digests**, and **canonical request bytes**.
2. Explain differences between padded standard Base64, unpadded Base64url, and hexadecimal; calculate the length of an HMAC-SHA256 signature.
3. Design a **strict** signature decoder: single header, valid ASCII alphabet, exact length, exact padding, no whitespace, and **canonical round-trip**.
4. Write Java 17 using `Base64.getDecoder()`, `Base64.getUrlDecoder()`, `HexFormat`, and `MessageDigest.isEqual` to decode and compare tags.
5. Build a verification flow checking key ID, body digest, canonical method/URI/headers, timestamp, nonce, and key rotation without confusing decoding with verification.
6. Test malformed, truncated, re-encoded, proxy-altered, replayed signatures, and requests with valid HMAC yet insufficient permissions.

## 2. Distinguishing four easily confused artifacts

Suppose a client constructs a payment request:

~~~http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: <epoch-seconds>
X-Nonce: <32-lowercase-hex-characters>
X-Content-SHA256: <64-lowercase-hex-characters>
X-Signature: <base64-tag>

{"orderId":"ord-123","amount":50000}
~~~

`<...>` placeholders are replaced with real values when sending the request. Distinguish:

| Artifact | Example data | Who creates it? | Which step uses it? |
| --- | --- | --- | --- |
| **Body bytes** | UTF-8 of serialized JSON | HTTP client | Compute digest, transmit actual body, and verify integrity. |
| **Body digest** | `lowerHex(SHA256(bodyBytes))`: 64 hex chars | Client and verifier independently | Placed in the signed canonical request; **not** an HMAC signature. |
| **Canonical request bytes** | UTF-8 of version + method + raw URI + signed fields + body hash | Client/verifier per contract | Serves as the **message** input to HMAC. |
| **Raw HMAC tag** | `HMAC_SHA256(secret, canonicalBytes)`: **32 bytes** | Signer/verifier independently | This is the value **that must be compared**. |
| **Encoded signature** | Base64 of 32-byte HMAC, 44 chars per example contract | Sent by client, decoded by verifier | Only the **transport representation** of the raw tag. |

~~~mermaid
flowchart TD
    B["Actual sent body bytes"] --> D["SHA-256 → body digest"]
    D --> C["Canonical request: method, URI, headers, digest"]
    K["Shared secret"] --> M["HMAC-SHA256"]
    C --> M
    M --> T["Raw tag: 32 bytes"]
    T --> E["Base64 encode to send X-Signature"]
    E --> W["HTTP request"]
    W --> V["Verifier: decode X-Signature to bytes"]
    V --> Q["Compare against self-computed HMAC on received request"]
~~~

Never use `SHA256(Base64(signature))` instead of HMAC verification. Nor should "a string decodes cleanly" be treated as proof that the sender knows the shared secret. Anyone can fabricate an arbitrary 44-character Base64 string.

## 3. Standard Base64, Base64url, and hex: wire format differences

HMAC output is arbitrary bytes, which can include `0x00`, `0xff`, or non-printable bytes. Because HTTP headers normally carry text values, encoding is needed to represent bytes as transmittable characters.

| Encoding | Alphabet and padding | **32-byte** HMAC-SHA256 tag | Java 17 |
| --- | --- | --- | --- |
| **Standard Base64, padded** | `A–Z a–z 0–9 + /`, trailing `=` per length | **44 chars**, ending with one `=` | `Base64.getEncoder()` and `Base64.getDecoder()` |
| **Base64url, unpadded** | `A–Z a–z 0–9 - _`, no `=` | **43 chars** | `Base64.getUrlEncoder().withoutPadding()` and `Base64.getUrlDecoder()` |
| **Lowercase hex** | `0–9 a–f` | **64 chars** | `HexFormat.of()` |

Because \(32 = 3 \times 10 + 2\), Base64 forms 10 3-byte groups yielding 40 characters and the last 2 bytes produce 3 content characters + 1 padding character: \(44\) characters. Base64url **drops that exact trailing `=`** under an unpadded contract, leaving \(43\) characters. Hex always uses two characters per byte, turning 32 bytes into 64 characters.

Other algorithms produce different tag lengths: HMAC-SHA512 returns 64 bytes (88 characters in padded standard Base64). **Never guess the algorithm solely from the encoded signature length**; client ID/key ID and server policy must pin algorithm, tag length, and encoding prior to verification.

### 3.1. Base64url is not always "Base64 with = stripped"

Base64url uses **`-` instead of `+`** and **`_` instead of `/`**. Omitting padding is a contract choice; some protocols use **padded** Base64url. Therefore, lock down **both alphabet and padding policy**.

~~~text
Standard Base64 special alphabet: + /
Base64url special alphabet:       - _

Example illustrating bytes FE FF:
Standard Base64: /v8=
Unpadded Base64url: _v8
~~~

A random tag need not contain `+` or `/`, so standard Base64 and Base64url strings can sometimes **look identical in their data characters**. You cannot deduce the encoding from which characters happen to appear. The contract **must pick one explicit variant**; the verifier must not automatically switch to another decoder on failure.

### 3.2. Tag hex and body digest hex are two distinct values

A request may contain:

~~~http
X-Content-SHA256: e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
X-Signature: <base64-of-hmac-tag>
~~~

`X-Content-SHA256` has **64 hex characters** from SHA-256 over the **body**. `X-Signature` is Base64 over the **HMAC of the canonical request**. Both involve SHA-256 yet serve different roles and are never interchangeable.

### 3.3. Do not treat "fewer characters" as a "weaker signature"

Unpadded Base64url uses 43 characters instead of 44 because it **omits the padding marker**, losing zero tag bytes. The decoded tag still holds **32 bytes**. Conversely, letting a client send the first 8 or 16 bytes of an HMAC-SHA256 tag when policy requires full 32 bytes is **truncation** and must be rejected. Encoding and cryptographic tag length are separate concepts.

## 4. Signature decoding contract: pick a single representation

Suppose contract **HMAC-SIGNATURE-DECODE-V1** specifies:

| Item | Illustrative specification |
| --- | --- |
| Signature location | Single header `X-Signature` |
| Algorithm | `HmacSHA256` fixed by server policy |
| Tag length | **32 bytes**, truncated tags rejected |
| Wire encoding | **Padded standard Base64**, not Base64url |
| Encoded length | Exactly **44 ASCII characters** |
| Base64 text structure | **43 characters** in `[A-Za-z0-9+/]` and **one trailing `=`** |
| Canonical encoding | Decoding then re-encoding with standard Base64 must **match character-for-character** |
| Whitespace | No SP, tab, CR/LF inside value; no implicit trimming |
| Duplicate field | Reject two `X-Signature` headers, even with differing casing or identical values |
| Key selection | Based on validated `client ID + key ID`, looked up in server policy |
| Comparison | Compare **tag bytes** against server-recomputed HMAC, not prefixes or Base64 strings |

This is an **example contract**, not a universal standard across all HTTP HMAC APIs. A service choosing unpadded Base64url must update **all** regexes, decoders, re-encoders, and test cases; ideally introduce a new version when changing wire contracts.

### 4.1. Why decode → re-encode to check canonical form?

Some Base64 decoders succeed when padding is missing or on alternate text variants. For instance, Java's `Base64.getDecoder()` can decode an unpadded string in many cases; that **does not** mean our contract allows omitting `=`.

In addition, Base64 encoding has **pad bits** that must equal 0 for a canonical representation. If a permissive decoder ignores noncanonical pad bits, multiple distinct text strings can decode to the same bytes. For new HMAC APIs, require:

~~~text
decodedBytes = Base64_basic_decoder.decode(signatureText)

length(decodedBytes) == 32
AND
Base64_basic_encoder.encode(decodedBytes) == signatureText
~~~

Round-tripping verifies **representation form**, not authenticity. Only afterward do you verify the HMAC tag using the shared secret.

### 4.2. Strict filtering does not replace an HTTP parser

Input must pass through a parser at a trusted boundary preventing header injection, request smuggling, and duplicate headers:

~~~http
X-Signature: abc...
x-signature: def...
~~~

HTTP header names are **case-insensitive**, so this is the **same field appearing twice**. If a gateway takes the first value, the backend takes the last, or a library joins them into one string, the verifier could validate one signature while another layer acts on a different value. **Reject duplicates before libraries merge away the evidence.**

Never use `Base64.getMimeDecoder()` for security signatures in this contract's header: the MIME decoder ignores certain non-alphabet characters, violating canonical text policy. Also never call `trim()`/`replaceAll("\\s", "")` to turn an ambiguous header into a valid one.

## 5. Verification flow: decoding the signature at the right place

~~~mermaid
flowchart TD
    A["HTTP request arrives at trusted ingress"] --> B["Strict parse: framing, duplicates, limits"]
    B --> C["Extract single X-Signature; verify 44 ASCII chars"]
    C --> D["Base64 decode + tag length + canonical round-trip"]
    D --> E["Select secret by client ID / key ID, check policy"]
    E --> F["Verify method, raw URI, signed headers, and body digest"]
    F --> G["Rebuild canonical bytes, HMAC-SHA256"]
    G --> H{"MessageDigest.isEqual(expected, received)?"}
    H -->|No| X["Reject authentication"]
    H -->|Yes| I["Atomic nonce claim, anti-replay check"]
    I -->|Duplicate nonce| X
    I -->|Fresh nonce| J["Authorize and handle idempotency/business logic"]
~~~

Step ordering can be optimized to save CPU, such as checking timestamp format and size limits before computing HMAC. However, **no side effect may occur before HMAC passes, the nonce is handled, and authorization completes**.

A structured workflow:

1. **Parser/ingress:** confirm valid HTTP framing, request size limits, no duplicate security headers, no CR/LF/HTAB in `X-Signature`, and no forged identity headers from proxies.
2. **Signature format validation:** header contains exact 44 ASCII characters from the standard Base64 alphabet and exact single trailing `=`; reject missing, empty, URL-safe, over-padded, or non-alphabet inputs.
3. **Decode:** use standard Base64 decoder; must return **exact 32 bytes**; re-encode and compare text to block noncanonical representations.
4. **Key lookup:** using client ID and key ID from the request, retrieve the secret along with algorithm policy, key status, audience, and route; these remain **self-declared** values until HMAC succeeds.
5. **Freshness/body/URI:** verify timestamp, nonce, method, raw request target, signed headers, and compute SHA-256 over the **actually received body bytes**. Never trust a client-asserted body hash without recomputing it.
6. **HMAC:** construct canonical request in exact order, LF, UTF-8; compute `Mac.getInstance("HmacSHA256")` with the selected secret.
7. **Byte comparison:** use `MessageDigest.isEqual` over both full 32-byte tags; never compare prefixes or rely on `String.equals` over Base64 text for constant-time behavior.
8. **Replay and authorization:** atomically claim nonce in shared store after HMAC; verify signed idempotency key if side effects apply; identity authentication **does not grant authorization**.

### 5.1. If the tag decodes cleanly yet HMAC mismatches

That is an **authentication failure**, not a reason to "salvage" it by:

- Trying Base64url, then hex, then MIME decoder until one succeeds.
- Truncating a long tag to 16 bytes or comparing a client-chosen prefix length.
- Trying multiple canonical request variants, dropping method/URI/body hash, or reordering signed headers.
- Trying unbounded old secrets/algorithms or key versions outside allowed policy.
- Using the client-sent signature as the shared secret or skipping verification in a compatibility mode.

Such practices invite downgrades, parser differentials, or unprotected request parts. To upgrade formats, publish a **new contract version with explicit test vectors** and server-side compatibility controls.

## 6. Canonical request signed by HMAC in the example

The contract uses these exact lines, joined by **LF byte 0x0A**, no trailing LF, encoded as **UTF-8**:

~~~text
HMAC-SIGNATURE-DECODE-V1
POST
/v1/payments?currency=VND
audience:payments-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<unix-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

Signing rules:

- **Method:** exact uppercase `POST`; HTTP method tokens are case-sensitive.
- **Raw request target:** `/v1/payments?currency=VND`, including path and query per contract; proxies must not silently alter percent-encoding, route, or query.
- **Audience:** `payments-api` from verifier policy, never read from client-supplied forwarded headers.
- **Client/key ID:** sent in signed headers so the server selects the matching secret and key rotation policy.
- **Timestamp/nonce:** canonical decimal Unix epoch seconds, 16-byte random nonce encoded as 32 lowercase hex characters; both covered by HMAC.
- **Content-Type/body:** only `application/json` accepted in the example; compute `SHA256(bodyBytes)` and place lowercase hex digest in canonical string.
- **X-Signature:** excluded from canonical input to avoid circular self-reference. It is Base64 over the full 32-byte HMAC-SHA256 tag.

When the verifier receives an HTTP request, it never takes a client-sent `canonical` string on trust; it **rebuilds it from the actually received request** and published signing policy. If body, method, raw URI, or signed headers change, the recomputed HMAC must differ.

## 7. Java 17: strict Base64 decoding, tag check, and anti-replay

The program below constructs a test request internally without sending network traffic. It uses `HttpRequest` to illustrate headers, `MessageDigest` for body SHA-256, `Mac` for HMAC-SHA256, `Base64.getDecoder()` for the signature, and `MessageDigest.isEqual` to verify the tag.

For ease of copying/compiling, all code lives in one class `DecodeSignatureExample`. A 32-byte secret is randomly generated **strictly for in-process testing**. Real applications must provision secrets securely via a key manager; all verifier replicas must share consistent lookup and key rotation mechanisms.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DecodeSignatureExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String RAW_TARGET = "/v1/payments?currency=VND";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String CONTENT_TYPE = "application/json";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 60L;

    record SignedRequest(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String bodyHash,
        String signature, byte[] body
    ) {}

    // Single-JVM demo without expiration; production uses shared atomic store + TTL.
    static final class DemoNonceStore {
        private final Set<String> seen = ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return seen.add(clientId + ":" + nonce);
        }
    }

    static String sha256Hex(byte[] data)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(data)
        );
    }

    static byte[] hmacSha256(byte[] secret, byte[] canonicalBytes)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    static String canonical(String method, String target,
            String clientId, String keyId, String timestamp,
            String nonce, String bodyHash) {
        if (!METHOD.equals(method) || !RAW_TARGET.equals(target) ||
            !CLIENT_ID.equals(clientId) || !KEY_ID.equals(keyId) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null ||
            !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "Canonical fields violate signing contract"
            );
        }
        return String.join("\n",
            "HMAC-SIGNATURE-DECODE-V1",
            method, target,
            "audience:payments-api",
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + CONTENT_TYPE,
            "x-content-sha256:" + bodyHash
        );
    }

    // Contract: 32-byte HMAC-SHA256, padded standard Base64 44 ASCII chars.
    // JDK decoder may accept certain unpadded forms; round-trip
    // and format check below actively forbid other forms.
    static byte[] decodeSignatureStrict(String encoded) {
        if (encoded == null ||
            !encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        final byte[] tag;
        try {
            tag = Base64.getDecoder().decode(encoded);
        } catch (IllegalArgumentException malformed) {
            return null;
        }
        if (tag.length != 32 ||
            !Base64.getEncoder().encodeToString(tag).equals(encoded)) {
            return null;
        }
        return tag;
    }

    static SignedRequest sign(byte[] secret, Clock clientClock)
            throws GeneralSecurityException {
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
            clientClock.instant().getEpochSecond()
        );
        String hash = sha256Hex(body);
        String message = canonical(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID, timestamp, nonce, hash
        );
        byte[] tag = hmacSha256(
            secret, message.getBytes(StandardCharsets.UTF_8)
        );
        String signature = Base64.getEncoder().encodeToString(tag);
        return new SignedRequest(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, hash, signature, body
        );
    }

    static boolean verify(SignedRequest request, byte[] secret,
            Clock serverClock, DemoNonceStore nonceStore)
            throws GeneralSecurityException {
        // Production HTTP must check field duplication, request framing,
        // Content-Type, and X-Signature at trusted parser/ingress.
        if (request == null || request.body() == null) {
            return false;
        }
        byte[] suppliedTag = decodeSignatureStrict(request.signature());
        if (suppliedTag == null) {
            return false;
        }

        String computedHash = sha256Hex(request.body());
        if (!computedHash.equals(request.bodyHash())) {
            return false;
        }
        final String message;
        try {
            message = canonical(
                request.method(), request.target(),
                request.clientId(), request.keyId(), request.timestamp(),
                request.nonce(), computedHash
            );
        } catch (IllegalArgumentException invalidFields) {
            return false;
        }

        final long signedSeconds;
        try {
            signedSeconds = Long.parseLong(request.timestamp());
        } catch (NumberFormatException overflow) {
            return false;
        }
        long now = serverClock.instant().getEpochSecond();
        if (signedSeconds < now - PAST_SECONDS ||
            signedSeconds > now + FUTURE_SECONDS) {
            return false;
        }

        byte[] expectedTag = hmacSha256(
            secret, message.getBytes(StandardCharsets.UTF_8)
        );
        // Always compare full 32-byte tags, never prefix or String.
        if (!MessageDigest.isEqual(expectedTag, suppliedTag)) {
            return false;
        }

        // Only claim nonce when HMAC is valid. Production needs TTL and sharing
        // across nodes, not a local Set like the demo.
        return nonceStore.claim(request.clientId(), request.nonce());
    }

    static SignedRequest withSignature(SignedRequest original, String value) {
        return new SignedRequest(
            original.method(), original.target(),
            original.clientId(), original.keyId(),
            original.timestamp(), original.nonce(),
            original.bodyHash(), value, original.body()
        );
    }

    static void rfc4231KnownAnswer() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] tag = hmacSha256(
            key, "Hi There".getBytes(StandardCharsets.US_ASCII)
        );
        String expectedHex =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        if (!expectedHex.equals(HexFormat.of().formatHex(tag))) {
            throw new AssertionError("RFC 4231 HMAC-SHA256 vector mismatch");
        }
        String wire = Base64.getEncoder().encodeToString(tag);
        if (!Arrays.equals(tag, decodeSignatureStrict(wire))) {
            throw new AssertionError("Standard tag decode mismatch");
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] secret = new byte[32]; // Test-only key, do not use in production.
        RANDOM.nextBytes(secret);
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        rfc4231KnownAnswer();
        SignedRequest signed = sign(secret, fixed);

        HttpRequest httpRequest = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + signed.target()))
            .header("Content-Type", CONTENT_TYPE)
            .header("X-Client-Id", signed.clientId())
            .header("X-Key-Id", signed.keyId())
            .header("X-Timestamp", signed.timestamp())
            .header("X-Nonce", signed.nonce())
            .header("X-Content-SHA256", signed.bodyHash())
            .header("X-Signature", signed.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()))
            .build(); // Does not send network request in this example.

        if (!verify(signed, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Valid request must verify");
        }
        if (decodeSignatureStrict(signed.signature()) == null) {
            throw new AssertionError("Standard Base64 failed to decode");
        }

        // Trailing '=' padding removed: JDK might decode, yet contract rejects.
        SignedRequest noPadding = withSignature(
            signed, signed.signature().substring(0, 43)
        );
        if (verify(noPadding, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Missing padding must be rejected");
        }
        // Unpadded URL-safe is a different encoding, even for the same 32-byte tag.
        String urlSignature = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(decodeSignatureStrict(signed.signature()));
        if (verify(withSignature(signed, urlSignature),
                secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Wrong-contract Base64url must be rejected");
        }

        String changed = (signed.signature().charAt(0) == 'A' ? "B" : "A")
            + signed.signature().substring(1);
        if (verify(withSignature(signed, changed),
                secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Tampered tag must fail HMAC");
        }
        if (verify(withSignature(signed, signed.signature() + " "),
                secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Trailing SP must be rejected");
        }
        String halfTag = Base64.getEncoder().encodeToString(
            Arrays.copyOf(decodeSignatureStrict(signed.signature()), 16)
        );
        if (verify(withSignature(signed, halfTag),
                secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Truncated tag must be rejected");
        }

        // Body modified after signing: decode still passes, yet HMAC/auth fails.
        byte[] tamperedBody = signed.body().clone();
        tamperedBody[0] ^= 1;
        SignedRequest tampered = new SignedRequest(
            signed.method(), signed.target(), signed.clientId(),
            signed.keyId(), signed.timestamp(), signed.nonce(),
            signed.bodyHash(), signed.signature(), tamperedBody
        );
        if (verify(tampered, secret, fixed, new DemoNonceStore())) {
            throw new AssertionError("Modified body must be rejected");
        }

        DemoNonceStore replayStore = new DemoNonceStore();
        if (!verify(signed, secret, fixed, replayStore) ||
            verify(signed, secret, fixed, replayStore)) {
            throw new AssertionError("Replayed nonce must be rejected");
        }
        Clock late = Clock.offset(fixed, Duration.ofSeconds(301));
        if (verify(signed, secret, late, new DemoNonceStore())) {
            throw new AssertionError("Expired timestamp must be rejected");
        }
        System.out.println(
            "PASS: " + httpRequest.method() +
            ", RFC4231, strict Base64 decode, HMAC, replay"
        );
    }
}
~~~

### 7.1. Why does the code validate alphabet and length before decoding?

`decodeSignatureStrict` allows only **43 standard Base64 characters plus one trailing `=`**, bounding size before allocating a byte array. The decoder is never fed an arbitrarily huge header string. It rejects `-`, `_`, spaces, CR/LF, extra padding, misplaced padding, and missing `=`. The decoded result must be **exact 32 bytes**; then the round-trip guarantees canonical text form.

This function intentionally returns `null` for invalid data so the verifier can return **one uniform authentication failure** rather than leaking parser details or throwing unhandled exceptions. In production, report safe categorized codes internally, enforce rate limiting and observability, and never return tokens/keys/secrets to callers.

### 7.2. Why must raw bytes be compared?

~~~java
// RIGHT: compare both full tags after server-side HMAC computation.
boolean valid = MessageDigest.isEqual(expectedTag, suppliedTag);

// WRONG: compare only the first N bytes chosen by the client.
// Arrays.equals(
//     Arrays.copyOf(expectedTag, suppliedTag.length), suppliedTag
// );
~~~

Byte comparison avoids discrepancies from text encoding, padding, or normalization; `MessageDigest.isEqual` is designed to avoid certain timing issues compared to stopping at the first mismatching byte. However, **never claim the entire HTTP verifier runs in constant time**: parsing, key lookup, format rejection, length validation, and nonce store access still have differing latencies. Blocking short tags and any algorithm downgrade remain separate security requirements.

### 7.3. Intentional limitations of the simulation

- `SignedRequest` is test data, not a safe HTTP parser. A production verifier must read **exact single** `X-Signature`, control duplicate headers, framing, CR/LF, and actually received content at trusted ingress.
- `HttpRequest` only illustrates header and body-byte transmission; integration tests are needed to confirm proxies/gateways do not alter raw URI, `Content-Type`, body, or signed headers.
- `CLIENT_ID`/`KEY_ID` are hardcoded in the example. In production, the server picks the secret by identity/key ID and validates active status, audience, algorithm, and key rotation; the client cannot unilaterally decide algorithm or tag length.
- `DemoNonceStore` is a single-JVM set with no TTL. Multiple verifiers must use a shared atomic nonce store with sufficient TTL and handle idempotency separately.
- The code uses full 32-byte HMAC-SHA256 tags per contract. **Never** treat Base64URL/hex or other HMAC tag lengths as valid simply because they decode to bytes.

## 8. How to decode if a contract uses Base64url or hex?

The example above **accepts only padded standard Base64**. Another contract might select **unpadded** Base64url:

~~~java
import java.util.Base64;

static byte[] decodeBase64UrlNoPadding32(String text) {
    // Full 32-byte HMAC-SHA256 tag -> 43 unpadded Base64url characters.
    if (text == null || !text.matches("[A-Za-z0-9_-]{43}")) {
        return null;
    }
    try {
        byte[] tag = Base64.getUrlDecoder().decode(text);
        if (tag.length != 32 ||
            !Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag).equals(text)) {
            return null;
        }
        return tag;
    } catch (IllegalArgumentException malformed) {
        return null;
    }
}
~~~

Or a signing contract using **lowercase hex**:

~~~java
import java.util.HexFormat;

static byte[] decodeLowerHex32(String text) {
    if (text == null || !text.matches("[0-9a-f]{64}")) {
        return null;
    }
    try {
        byte[] tag = HexFormat.of().parseHex(text);
        return tag.length == 32 ? tag : null;
    } catch (IllegalArgumentException malformed) {
        return null;
    }
}
~~~

**Important:** Apply **only one of these functions** per the server-determined signing contract. Never write a `decodeAnything()` function that sequentially tries Base64, Base64url, and hex on a single request. If an implementation supports multiple API versions, version selection must be bound to identity/key/policy and the signing transcript, preventing clients from downgrading signing standards.

## 9. Common bugs in HTTP headers, URLs, and proxies/gateways

### 9.1. Signatures in headers differ from signatures in queries

Standard Base64 contains `+`, `/`, `=`. Inside ordinary **HTTP headers**, these characters can be represented directly per contract. However, when placing a signature in a **query string** or `application/x-www-form-urlencoded`, `+` can be interpreted as a **space** by form parsers, `=` can interact with name/value splitting, and `/` is affected if placed in an unencoded path segment.

Never simply move `X-Signature` into a query and reuse the same parsing rules. A signed URL must have a **dedicated wire contract**: selecting Base64url, percent-encoding, query duplicate handling, query ordering, canonical scope, and rules preventing circular self-signing. For this lesson's API, the signature resides in **a single header**, not in the URL.

### 9.2. Proxies and HTTP/2 can introduce representation drift

| Situation | Impact / risk | Protection |
| --- | --- | --- |
| Proxy turns `+` into space in signature | Strict Base64 rejects | Never apply form decoding to headers; preserve signed value. |
| Gateway trims SP/HTAB around signature | Missing/extra wire chars may be masked | Enforce header check at trust boundary; **reject** out-of-contract input instead of auto-trimming. |
| Two `X-Signature` with different casing | Gateway takes first, backend takes last | Reject duplicates before coalescing. |
| Proxy merges `X-Signature: a` and `X-Signature: b` into `a,b` | New string invalidates signature; parser differential | Reject multi-valued security headers. |
| HTTP/2 lowercase header names | `x-signature` on HTTP/2 wire | HTTP header names are case-insensitive; that does not allow changing the **value**. |
| Gateway adds newlines inside value | Header injection or ambiguous decoding | Reject CR/LF/obs-fold at ingress; never use MIME decoder. |
| Proxy modifies body while keeping signature | Signature decode still PASSES, HMAC must FAIL | Recompute body digest and canonical bytes from received bytes. |
| Proxy modifies raw path/query | Decode still PASSES, canonical HMAC must FAIL | Verify at trust boundary preserving exact raw target. |
| Client sends `X-Verified: true` | Backend may bypass HMAC if trusting header | Strip external headers at boundary; authenticate gateway→backend. |
| Proxy replays identical request | Decode and HMAC both still PASS | Timestamp/nonce store blocks replay. |

**Valid decoding cannot rescue a broken canonical contract.** If the verifier computes HMAC over a post-rewrite URI while the backend routes on the original URI, you still risk verifying the wrong target. Test across hops, align extraction points for method/raw path/query/headers/body, and block direct backend paths that bypass the verifier.

### 9.3. Never log raw signatures

An HMAC signature is request-authenticating material valid within a time window, so never print it in logs or error responses. Logs may record **contract version, expected encoding, error code (invalid-format, invalid-length, signature-mismatch), request ID**, and timestamp, while avoiding shared secrets, full canonical inputs containing sensitive data, request bodies, or replayable signatures.

## 10. Decoding, replay, key rotation, and authorization

### 10.1. Timestamp and nonce reside in canonical input, not merely loose headers

A request with a validly decoded signature **can still be a replay**. After HMAC passes:

1. Server validates timestamp against the server clock using an explicit policy window (e.g., 300 seconds past, 60 seconds future).
2. Use a signed nonce, e.g., 16 random bytes from `SecureRandom` encoded as 32 lowercase hex characters.
3. Claim the nonce **atomically** in a shared store across replicas, only after HMAC passes; reject already-used nonces.
4. Nonce TTL must last until the request is no longer permitted by the timestamp window plus an operational margin, not just a few seconds.

If a client retries a business request with a **fresh timestamp and nonce**, the new signature still decodes and verifies cleanly. For payments or side-effecting operations, a **signed idempotency key** and business-state checks are required to prevent duplicate execution.

### 10.2. Key rotation

The signer puts `x-client-id` and `x-key-id` in the canonical request so the server picks the right shared secret and key-version policy. The server checks active, revoked, audience, algorithm, and validity dates, optionally allowing an old key during a configured overlap window. Never use a failing signature to blindly try multiple old keys, algorithms, or decoders. **Encoding changes must be planned via version/contract**, never by letting clients toggle a "compatibility mode."

A revoked key must be rejected even if the signature has valid Base64 format, HMAC mathematically matches the old secret, and the timestamp is within window.

### 10.3. Authentication does not grant authorization

Valid signature decoding + valid HMAC proves the **integrity of signed components** and possession of the corresponding secret. It **does not** allow the client to modify any order, transfer beyond limits, or access another tenant. The backend must enforce **authorization** based on the trusted identity, action, tenant, and canonically bound resource.

## 11. Decode signature test matrix

With a **padded standard Base64, full 32-byte HMAC-SHA256** contract, build a test signer and verifier. Each independent test uses a fresh nonce or fresh store; only the replay test intentionally keeps the same nonce.

| Test case | Input/action | Expected result |
| --- | --- | --- |
| Happy path | Header has exact 44 standard Base64 chars, valid HMAC | Decodes 32 bytes, HMAC PASSES; proceed to replay/authorization. |
| RFC 4231 test vector | 20-byte `0x0b` key, message `Hi There` | HMAC-SHA256 tag hex equals `b0344c61...2e32cff7`. |
| Missing `X-Signature` | Header absent | Reject; never fabricate a tag or skip verification. |
| Empty header | `X-Signature:` | Reject format/length. |
| Missing padding | 43 standard Base64 chars | Reject **even if a permissive decoder could decode**. |
| Extra padding | 44 chars + `=` | Reject. |
| Misplaced padding | `=` in the middle of the string | Reject. |
| Unpadded Base64url | 43 chars in URL-safe alphabet | Reject per padded standard Base64 contract. |
| Hex tag | 64 lowercase hex chars | Reject wrong encoding even though decodable to 32 bytes. |
| Truncated tag | Base64 of 8/16-byte prefix | Reject length; never compare prefixes. |
| Abnormal tag length | Base64 of 33 or 64 bytes | Reject length. |
| Non-alphabet chars | SP, tab, CR/LF, `,`, `:`, `-`/`_` | Reject strictly; never trim or use MIME decoder. |
| Non-ASCII signature | Unicode/UTF-8 character in header value | Reject due to invalid alphabet. |
| Noncanonical pad bits | Decodes to same bytes yet re-encodes differently | Reject canonical round-trip. |
| Mutate one tag character | Base64 still well-formed, decoded bytes differ | Decode PASSES, **HMAC FAILS**. |
| Duplicate headers | Two `X-Signature` with different casing | Reject at ingress before coalescing. |
| Modified body | Keep tag, change JSON amount | Body digest/HMAC FAILS. |
| Modified URI/method | Change `POST`/path/query | HMAC or route policy FAILS. |
| Proxy rewrite | Proxy trims/inserts whitespace or alters content | Reject inputs mutated outside contract. |
| Replay | Resend request with same timestamp, nonce, tag | Decode/HMAC still pass; nonce store rejects repeat. |
| Key rotation | Active/overlap/revoked keys | Verify only with keys permitted by policy. |
| Unauthorized client | Valid HMAC signature on another tenant's resource | Authentication PASSES, **authorization DENIES**. |

### Self-check questions

1. Does `Base64.getDecoder().decode(signature)` succeeding prove the client knows the shared secret? Why or why not?
2. Why is a full 32-byte HMAC-SHA256 encoded as 44 padded standard Base64 characters yet only 43 unpadded Base64url characters?
3. Do Base64url and standard Base64 necessarily differ in characters for **every** signature? What should the verifier use to select the decoder?
4. Why is a **canonical round-trip** check needed instead of accepting every string a decoder converts to 32 bytes?
5. Can forgery still be prevented by comparing the first 16 bytes of a tag when the client sends a short signature? Which policy condition is being broken?
6. If a signature decodes validly and HMAC matches, yet a proxy replays the exact request, what mechanism does the server need?
7. Why do secret rotation and authorization still require separate checks even when tag and wire encoding are valid?

## 12. Implementation checklist

- [ ] Lock down **one encoding** per signing contract: padded standard Base64, padded/unpadded Base64url, or hex; never guess from the string.
- [ ] Lock down **algorithm and full/truncated tag length** from server policy; never let the client pick comparison length.
- [ ] Accept **a single** `X-Signature` from a trusted parser; reject case-insensitive duplicates, CR/LF, and ambiguously merged values.
- [ ] Enforce encoded text length limits **before decoding**, checking exact alphabet/ASCII/padding.
- [ ] Decode with the exact library/variant, check **tag byte count**, re-encode, and compare text to confirm canonical form.
- [ ] Never `trim()`, strip whitespace, or use MIME decoder to sneak past out-of-contract headers.
- [ ] Rebuild canonical input from actually received **method, raw URI, signed headers, body bytes/hash**; standardize LF newlines, UTF-8, and field order.
- [ ] Select secret by exact identity + key ID; validate active/rotation state, algorithm, audience, and scope.
- [ ] Compute HMAC-SHA256 over canonical bytes and compare the **full decoded tag** via `MessageDigest.isEqual`; never compare prefixes or replace HMAC with unkeyed SHA-256.
- [ ] Sign timestamp and nonce; use an atomic nonce store with TTL, plus idempotency for side-effecting operations.
- [ ] Test across proxies/gateways, HTTP/1.1 ↔ HTTP/2, duplicate headers, Base64 form vs. URL-safe, and path/query rewrites.
- [ ] Valid HMAC must proceed to **tenant/action/resource authorization**, never automatically allowing business execution.
- [ ] Never log secrets, sensitive bodies, or raw signatures; return consistent auth error codes and enforce rate limits.

**Key takeaway:** **Decoding a signature merely turns a signature string into tag bytes per contract**, not a successful authentication step. A secure HMAC verifier must reject ambiguous encodings, enforce full tag length and canonical representation, independently compute HMAC over the received request, and compare bytes. Anti-replay, key rotation, proxy/gateway testing, and authorization still must run **after and alongside** signature decoding.
