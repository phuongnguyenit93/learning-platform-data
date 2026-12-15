# Equal-Length Comparison in Constant-Time Comparison of HMAC Signatures

**Equal-length comparison** is a crucial design condition before a verifier compares HMAC signatures. Clients typically send a **Base64/hex string**, whereas HMAC-SHA256 produces a **32-byte binary tag**. The server must decode the string strictly per contract, **enforce that the received tag has the server-specified length**, recompute the expected tag over the canonical request, and then compare **the entirety of two equal-length tags**. Never use the length of a client-sent tag to truncate the expected tag.

This lesson belongs to the **Constant-time comparison** chapter, module **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION**. The module designs HTTP request authentication using a **shared secret** and a **canonical request** containing the method, URI, signed headers, or body per a signing contract; practices HMAC verification, replay protection with timestamp/nonce, key rotation management, proxy/gateway testing, and separating **authentication** from **authorization**. The lesson focuses on **the equal-length tag rule** and the limits of constant-time checks in a real HTTP system.

**Keep in mind from the start:** For a **full-tag** HMAC-SHA256 contract, the proper check is:

~~~text
expectedTag = HMAC_SHA256(secret, canonicalRequestBytes) // 32 bytes
receivedTag = strictDecode(X-Signature)                  // must be 32 bytes

valid = length(expectedTag) == 32
    AND length(receivedTag) == 32
    AND MessageDigest.isEqual(expectedTag, receivedTag)
~~~

If a signature string uses the valid alphabet yet decodes to only **16 bytes**, the outcome must be **reject**, not comparing the first 16 bytes. Length validation is part of **protocol policy**, while `MessageDigest.isEqual` addresses **not terminating early based on differing byte contents**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **binary HMAC tag length**, **encoded signature string length**, and **canonical request length**.
2. Explain why equal-length comparison is a sound precondition for comparing full HMAC tags, yet **insufficient** to declare the whole verifier constant-time.
3. Analyze bugs involving **prefix matching, input-driven truncation**, zero-padding, and comparing Base64 strings.
4. Apply `MessageDigest.isEqual` in Java 17 on two `byte[]` arrays already verified to be **32 bytes**.
5. Design an authentication flow incorporating strict parsing, HMAC recomputation, timestamp/nonce checks, key rotation, and authorization.
6. Write tests for valid tags, short/long tags, first/last byte mismatches, tampered bodies/URIs, replays, and revoked keys.

## 2. Three Lengths That Must Not Be Conflated

Example request:

~~~http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <32-lowercase-hex-characters>
X-Content-SHA256: <64-lowercase-hex-characters>
X-Signature: <base64-standard-padded-signature>

{"transferId":"t-123","amount":50000}
~~~

`<...>` strings are merely placeholders illustrating format. When a real request is sent, the signer fills in computed values.

| Data | Meaning | Length in Sample Contract |
| --- | --- | --- |
| `bodyBytes` | Actual JSON bytes sent, not JSON re-serialized by server | Request-dependent |
| `SHA256(bodyBytes)` | Unkeyed digest binding body to canonical request | **32 bytes** |
| `x-content-sha256` | Lowercase hex encoding of body digest | **64 ASCII chars** |
| `canonicalRequestBytes` | Method + raw URI + signed fields + body digest, UTF-8 encoded | Data-dependent, **not fixed at 32 bytes** |
| `expectedTag` | `HMAC_SHA256(secret, canonicalRequestBytes)` computed by verifier | **32 bytes** |
| `receivedTag` | Bytes obtained after decoding `X-Signature` | **Must be 32 bytes** |
| `X-Signature` standard padded Base64 | Wire transport for the 32-byte tag in HTTP header | **44 ASCII chars**, ending with one `=` |
| `X-Signature` unpadded Base64URL | A **different** format usable in other protocols | **43 ASCII chars** |
| `X-Signature` lowercase hex | Yet **another** format | **64 ASCII chars** |

Because 32 bytes divide into 10 full 3-byte groups with 2 bytes remaining, standard Base64 requires \(44\) characters ending with **one `=`**. The character count **44** belongs to *wire encoding*, while the byte count to compare is **32**. Never compare a 44-character `X-Signature` against a 32-byte `expectedTag`, or compare two strings with `String.equals` and assume timing-attack protection.

### 2.1. HMAC Tag and Body Digest May Both Be 32 Bytes Yet Are Not Equivalent

~~~text
bodyHash = SHA256(bodyBytes)                  // unkeyed
macTag   = HMAC_SHA256(secret, canonical)     // keyed
~~~

The body digest ensures the verifier knows which exact bytes enter the canonical request; HMAC is the keyed authentication component. Comparing `x-content-sha256` against `X-Signature` because both “involve SHA-256” makes authentication fundamentally broken.

### 2.2. “Equal Length” Does Not Mean “Equal Content”

Two tags that are both 32 bytes long yet differ in a single byte will **not** authenticate:

~~~text
expectedTag = [ 32 bytes computed by server ]
receivedTag = [ 32 bytes sent by client ]

32 == 32              -> PASSES length check only
secureEqual(...)       -> can still be FALSE
~~~

The contract checks length **first**, then compares the entire tag contents; never treat one as a substitute for the other.

## 3. Client-Controlled Length Comparison Vulnerabilities

### 3.1. Prefix-Matching Bug

The snippet below is **dangerous**:

~~~java
// WRONG: suppliedTag length is controlled by the sender.
boolean ok = java.util.Arrays.equals(
    java.util.Arrays.copyOf(expectedTag, suppliedTag.length),
    suppliedTag
);
~~~

If an attacker sends **1 byte**, the check only requires the first byte to match. With a nearly uniformly distributed HMAC tag, guessing one byte succeeds with probability around \(2^{-8}\), vastly easier than guessing a full 32-byte tag with ideal single-try probability \(2^{-256}\) when keys and HMAC are used properly. Even worse, `suppliedTag.length == 0` can cause two empty arrays to compare equal!

| Attacker-Sent Length | Bit Strength of Prefix Guess | Accepted in Full-Tag HMAC-SHA256 Contract? |
| ---: | ---: | --- |
| 0 bytes | 0 bits; empty arrays may compare equal | **No** |
| 1 byte | 8 bits | **No** |
| 4 bytes | 32 bits | **No** |
| 8 bytes | 64 bits | **No** |
| 16 bytes | 128 bits | **No** |
| 31 bytes | 248 bits | **No** |
| **32 bytes** | **Full 256-bit tag** | **Proceed to comparison** |
| 33 bytes | Not a full HMAC-SHA256 tag | **No** |

The numbers in the middle column describe **tag bits needing to be guessed in an ideal model**, not a guarantee of overall security. Actual security also depends on key entropy, attempt limits, replay protection, algorithm policy, and bug-free HMAC implementation.

**Correct approach:** define `EXPECTED_TAG_BYTES = 32` in server policy and reject immediately when `receivedTag.length != 32`, regardless of whether leading bytes match the expected HMAC.

### 3.2. Zero-Padding Is Not a Fix Either

An easy mistake when trying to “normalize lengths”:

~~~java
// WRONG: never zero-pad short tags or truncate long tags.
byte[] normalized = java.util.Arrays.copyOf(receivedTag, 32);
boolean ok = java.security.MessageDigest.isEqual(
    expectedTag, normalized
);
~~~

`Arrays.copyOf` **pads with zero bytes** when input is short and **truncates** when input is long. This silently creates acceptance rules diverging from the full-tag contract, even if comparisons fail in most cases. It blurs length clarity; never convert a “format error” into a “normalized tag.”

### 3.3. Truncated HMAC Can Be an Explicit Design, Never a Request Option

Some protocols genuinely define a **truncated MAC** with a **pre-agreed fixed** length and corresponding security analysis. That is **completely different** from letting a client send 8, 12, 16, or 32 bytes at will and having the server compare `suppliedTag.length` bytes.

If an API plans to support a shorter tag, establish a **dedicated version/algorithm policy**, enforce that version’s exact single length, evaluate query budgets, key management, and migration. This lesson fixes **full 32-byte HMAC-SHA256**. Do not implement a fallback such as “if 32 bytes fails, try 16 bytes.”

## 4. What Does Constant-Time Mean and Not Mean?

### 4.1. Loop Exiting at the First Differing Byte

Unsuitable example for MACs:

~~~java
static boolean earlyReturnEquals(byte[] expected, byte[] received) {
    if (expected.length != received.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != received[i]) {
            return false; // Timing depends on first mismatch position.
        }
    }
    return true;
}
~~~

When the first byte differs, the function can finish sooner than when the first 31 bytes match and only the last byte differs. The timing gap can form a **side channel** if an adversary submits many probes and extracts the signal statistically. HTTP has jitter and other latency sources, yet you must never rely on “the network is noisy enough” as a security mechanism.

### 4.2. Error-Accumulating Bitwise Comparison

An intuitive model (for teaching, **not replacing standard libraries**) for arrays already known to have equal length:

~~~java
static boolean educationalEqualLengthCompare(
        byte[] expected, byte[] received) {
    if (expected.length != 32 || received.length != 32) {
        return false;
    }
    int diff = 0;
    for (int i = 0; i < 32; i++) {
        diff |= expected[i] ^ received[i];
    }
    return diff == 0;
}
~~~

The loop inspects all 32 positions without returning early on mismatch. However, **do not deduce from Java source code alone that machine execution takes strictly invariant time**: JIT, compiler optimizations, CPU caches, and surrounding operations still affect timing. That is why production should use a dedicated API rather than a custom comparison primitive.

### 4.3. Java 17: `MessageDigest.isEqual`

~~~java
import java.security.MessageDigest;

// Must verify beforehand that both tags are exactly 32 bytes long.
boolean matches =
    expectedTag.length == 32 &&
    receivedTag.length == 32 &&
    MessageDigest.isEqual(expectedTag, receivedTag);
~~~

`MessageDigest.isEqual(byte[], byte[])` is the JCA API designed to compare digest/tag data while avoiding **early exit on the first mismatched byte**. JDK documentation states that computation time depends on the length of the first array, not on the contents of the two arrays under the API’s documented conditions. Pinning **expectedTag.length == 32** and **receivedTag.length == 32** eliminates arbitrary lengths from the cryptographic comparison path.

**Important:** checking `receivedTag.length != 32` and rejecting early **can take a different amount of time** than a request carrying a 32-byte tag. That is **not automatically a secret timing leak**: the signature length is chosen by the sender, publicly specified by the protocol, and safe to reject early. The goal is avoiding making **full-tag comparison time depend on how much of a secret prefix matched**. You cannot infer that the entire HTTP request verification is “end-to-end constant-time” merely from calling one function.

### 4.4. Which Lengths Are Public and What Needs Protection?

| Factor | May Vary Timing? | Design Guidance |
| --- | --- | --- |
| Wrong character count in encoded signature | Yes, fails format early | Enforce size limits; reject per contract. |
| Decoded tag is 0/16/33 bytes | Yes, fails length early | Attacker-chosen length; never use to slice expected tag. |
| Two full 32-byte tags differing at first vs. last byte | **Should not** vary by byte index | Use `MessageDigest.isEqual` on two fixed tags. |
| Whether Key ID exists | Yes, due to key-store lookup | Curb enumeration via responses and lookup policy per threat model. |
| 100-byte vs. 1 MB body | Yes, due to reading/hashing body | Cap body size; cannot force all requests to run in equal time. |
| Whether replay nonce was already used | Yes, due to store/network I/O | Atomic claim, minimal-info responses, flood protection. |
| Resource-level authorization | Yes, due to data queries | Separate from MAC checks and manage side channels at system level. |

## 5. Where Does Length Checking Sit in the Verifier?

~~~mermaid
flowchart TD
    A["Request at trusted ingress"] --> B["Strict HTTP parse, size limits, block duplicates"]
    B --> C["Read exactly one X-Signature"]
    C --> D["Validate canonical encoding and decode"]
    D --> E{"Received tag exactly 32 bytes?"}
    E -->|No| X["Authentication reject"]
    E -->|Yes| F["Validate method, URI, signed headers, body digest"]
    F --> G["Look up exact secret by client ID/key ID and policy"]
    G --> H["Build canonical bytes, compute expected HMAC-SHA256"]
    H --> I{"Expected tag 32 bytes and isEqual?"}
    I -->|No| X
    I -->|Yes| J["Freshness + atomic nonce claim"]
    J -->|Replay/expired| X
    J -->|Valid| K["Authorization, idempotency, and business logic"]
~~~

This is an **illustrative flow**. Certain format or timestamp checks may run before HMAC to save work; the invariant that must hold is **never recognizing an identity, claiming a nonce for a forged MAC, or executing business logic before the MAC is valid**.

Detailed sequence:

1. **HTTP parser/ingress:** reject conflicting framing, enforce header/body limits, reject duplicate/ambiguous security headers, CR/LF injection, and request smuggling. Never treat a client-sent `X-Verified` header as proof.
2. **Encoded signature:** extract **one** `X-Signature`. Check alphabet/ASCII/padding per contract; never use `trim()` or a MIME decoder to rescue bad strings.
3. **Decode:** convert Base64 into `byte[]`; require **32 bytes** and canonical round-trip equality.
4. **Request fields:** extract method, raw path/query, signed header values, and body bytes from **the executed request**, never relying on a client-sent canonical string.
5. **Key lookup:** use client ID + key ID to retrieve the secret per server policy, checking validity/revocation, audience, algorithm, and route. Before HMAC passes, client ID is an **unauthenticated lookup key**.
6. **Recompute:** recompute body SHA-256; build canonical request per version, field order, LF, UTF-8; compute HMAC-SHA256.
7. **Compare:** confirm expected tag is 32 bytes and compare **in full** against the 32-byte received tag via `MessageDigest.isEqual`.
8. **Replay:** verify signed timestamp freshness, fresh nonce, and atomic claim in a shared store; enforce idempotency for operations with side effects.
9. **Authorization:** decide whether the client is permitted the method/action/tenant/resource, even when the HMAC matches.

## 6. The `HMAC-EQUAL-LENGTH-V1` Contract

To let the Java example check exact bytes, use a dedicated contract for a simulated transfer endpoint:

| Property | Sample Policy |
| --- | --- |
| Version | `HMAC-EQUAL-LENGTH-V1` |
| Method | Exact `POST`, case-sensitive |
| Raw request target | `/v1/transfers?currency=VND` |
| Audience | `transfers-api` defined by verifier |
| Signed fields | Client ID, key ID, timestamp, nonce, Content-Type, body hash |
| Body | Actual received JSON bytes; lowercase hex `SHA256(bodyBytes)` |
| Canonical string | Fixed-order lines, LF-joined, UTF-8, **no trailing LF** |
| Signature encoding | Standard padded Base64, strictly 44 ASCII chars |
| Tag length | Full **32-byte** HMAC-SHA256, not client-selectable |
| Key | Shared secret selected by `client ID + key ID` from trusted key store |
| Replay | Freshness + atomic nonce claim after HMAC |

Canonical request:

~~~text
HMAC-EQUAL-LENGTH-V1
POST
/v1/transfers?currency=VND
audience:transfers-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<32-lowercase-hex-characters>
content-type:application/json
x-content-sha256:<64-lowercase-hex-characters>
~~~

`<...>` values are placeholders; the signer must substitute real values. HMAC computation:

~~~text
canonicalBytes = UTF8(joinWithLF(exactCanonicalLines))
expectedTag    = HMAC_SHA256(sharedSecret, canonicalBytes)
wireSignature  = Base64StandardPadded(expectedTag)
~~~

The signature **is not part of the canonical input** to avoid self-reference. For content encoding, method overrides, Host/authority, duplicate query parameters, or proxy rewrites, verifier and backend need an **explicit policy** ensuring semantics remain protected. This lesson fixes `Content-Type: application/json` and one raw target; unsigned headers **must never silently dictate identity, effective method, tenant, or resource**.

### 6.1. Why Sign the Key ID?

Key ID is metadata telling the verifier which key to look up; it **does not prove identity** prior to MAC verification. If key ID is omitted from the canonical string, a proxy could swap it and make the verifier select a different key/policy; if key lookup supports aliases or shared keys, ambiguity can arise. Binding client ID and key ID in the canonical request while checking active state, audience, and scope clarifies exactly which key is used.

### 6.2. Encoding Should Be Strictly Validated

For standard padded Base64 of a 32-byte HMAC-SHA256 tag:

~~~text
Decoded bytes: 32
Encoded chars: 44
Alphabet:      A-Z a-z 0-9 + /
Padding:       exactly one trailing '='
~~~

Java’s Base64 decoder can accept some **unpadded** variants. Therefore, the contract does not stop at `Base64.getDecoder().decode`: it verifies format, length, and **re-encodes to verify canonical equality**. If a system wants unpadded Base64URL, it must use a separate contract specifying `-`, `_`, and 43 characters, rather than trying fallback decoders on failed requests.

## 7. Java 17: Full-Tag HMAC-SHA256 With Two 32-Byte Arrays

The program below fits in a single `EqualLengthHmacExample.java` file on Java 17. It simulates client and verifier in one process without network HTTP traffic. It:

- Creates a test secret via `SecureRandom`, a UTF-8 JSON body, and a random 16-byte nonce.
- Computes HMAC-SHA256 over the canonical request and transports the signature in standard padded Base64.
- Decodes the signature **strictly** and requires `receivedTag.length == 32`.
- Looks up the key record by identity/key ID, checks active/revoked status, and recomputes HMAC.
- Compares two **equal 32-byte** arrays with `MessageDigest.isEqual`, then claims the nonce.
- Tests valid tags; wrong first/last byte tags; empty/short/long tags; modified bodies; revoked keys; replays; and expired timestamps.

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
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class EqualLengthHmacExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int TAG_BYTES = 32;
    private static final String METHOD = "POST";
    private static final String RAW_TARGET =
        "/v1/transfers?currency=VND";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String CONTENT_TYPE = "application/json";
    private static final String AUDIENCE = "transfers-api";
    private static final long PAST_SECONDS = 300;
    private static final long FUTURE_SECONDS = 60;

    record SignedRequest(
        String method, String target, String clientId, String keyId,
        String timestamp, String nonce, String contentType,
        String bodyHash, String signature, byte[] body
    ) {}

    record KeyRecord(
        String clientId, String keyId, byte[] secret,
        Instant activeFrom, Instant expiresAt, boolean revoked
    ) {}

    // Demo only within a single JVM, no TTL; production uses a shared store.
    static final class DemoNonceStore {
        private final Set<String> used =
            ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return used.add(clientId + ":" + nonce);
        }
    }

    static String bodySha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );
    }

    static byte[] hmacSha256(byte[] secret, String canonical)
            throws GeneralSecurityException {
        // Create a separate Mac per request; Mac is stateful.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8)
        );
    }

    static String canonical(String method, String target,
            String clientId, String keyId, String timestamp,
            String nonce, String contentType, String bodyHash) {
        if (!METHOD.equals(method) || !RAW_TARGET.equals(target) ||
            !CLIENT_ID.equals(clientId) || !KEY_ID.equals(keyId) ||
            !CONTENT_TYPE.equals(contentType) ||
            timestamp == null ||
            !timestamp.matches("[1-9][0-9]{0,18}") ||
            nonce == null || !nonce.matches("[0-9a-f]{32}") ||
            bodyHash == null || !bodyHash.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Signing contract violation");
        }
        return String.join("\n",
            "HMAC-EQUAL-LENGTH-V1",
            method, target,
            "audience:" + AUDIENCE,
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + contentType,
            "x-content-sha256:" + bodyHash
        ); // No trailing LF.
    }

    // Accept only standard padded Base64 and full 32-byte HMAC-SHA256.
    // Never use client-supplied length to truncate expected tag.
    static byte[] decodeStrictFullTag(String text) {
        if (text == null ||
            !text.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] tag = Base64.getDecoder().decode(text);
            if (tag.length != TAG_BYTES ||
                !Base64.getEncoder().encodeToString(tag).equals(text)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException invalidBase64) {
            return null;
        }
    }

    static SignedRequest sign(byte[] secret, Clock clock)
            throws GeneralSecurityException {
        byte[] body =
            "{\"transferId\":\"t-123\",\"amount\":50000}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(
            clock.instant().getEpochSecond()
        );
        String hash = bodySha256Hex(body);
        String message = canonical(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, CONTENT_TYPE, hash
        );
        byte[] tag = hmacSha256(secret, message);
        if (tag.length != TAG_BYTES) {
            throw new IllegalStateException("Wrong HMAC provider tag length");
        }
        String signature = Base64.getEncoder().encodeToString(tag);
        return new SignedRequest(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, CONTENT_TYPE, hash, signature, body
        );
    }

    static boolean verify(SignedRequest request,
            Map<String, KeyRecord> keyring, Clock clock,
            DemoNonceStore nonces)
            throws GeneralSecurityException {
        // Production must bound all HTTP bodies/headers at ingress.
        if (request == null || request.body() == null ||
            request.body().length > 65536) {
            return false;
        }

        // Gate 1: exact 32 decoded bytes, no short/long tags.
        byte[] receivedTag = decodeStrictFullTag(request.signature());
        if (receivedTag == null || receivedTag.length != TAG_BYTES) {
            return false;
        }

        final String message;
        try {
            String actualHash = bodySha256Hex(request.body());
            if (!actualHash.equals(request.bodyHash())) {
                return false;
            }
            message = canonical(
                request.method(), request.target(),
                request.clientId(), request.keyId(),
                request.timestamp(), request.nonce(),
                request.contentType(), actualHash
            );
        } catch (IllegalArgumentException badFields) {
            return false;
        }

        // Freshness uses server clock; never claim nonce before HMAC.
        final long timestamp;
        try {
            timestamp = Long.parseLong(request.timestamp());
        } catch (NumberFormatException invalidNumber) {
            return false;
        }
        long nowSeconds = clock.instant().getEpochSecond();
        if (timestamp < nowSeconds - PAST_SECONDS ||
            timestamp > nowSeconds + FUTURE_SECONDS) {
            return false;
        }

        // IDs are still unauthenticated; only used for policy-checked lookup.
        KeyRecord key = keyring.get(
            request.clientId() + ":" + request.keyId()
        );
        Instant now = clock.instant();
        if (key == null || key.revoked() ||
            !request.clientId().equals(key.clientId()) ||
            !request.keyId().equals(key.keyId()) ||
            key.secret() == null || key.secret().length < 32 ||
            key.activeFrom() == null || key.expiresAt() == null ||
            now.isBefore(key.activeFrom()) ||
            !now.isBefore(key.expiresAt())) {
            return false;
        }

        byte[] expectedTag = hmacSha256(key.secret(), message);
        // Gate 2: both expected and received are full 32-byte tags.
        if (expectedTag.length != TAG_BYTES ||
            receivedTag.length != expectedTag.length) {
            return false;
        }
        if (!MessageDigest.isEqual(expectedTag, receivedTag)) {
            return false;
        }

        // Claim nonce only when HMAC is valid.
        return nonces.claim(request.clientId(), request.nonce());
    }

    static SignedRequest withSignature(
            SignedRequest original, String replacement) {
        return new SignedRequest(
            original.method(), original.target(),
            original.clientId(), original.keyId(),
            original.timestamp(), original.nonce(),
            original.contentType(), original.bodyHash(),
            replacement, original.body()
        );
    }

    static void check(boolean condition, String explanation) {
        if (!condition) {
            throw new AssertionError(explanation);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] vectorKey = new byte[20];
        Arrays.fill(vectorKey, (byte) 0x0b);
        String actual = HexFormat.of().formatHex(
            hmacSha256(vectorKey, "Hi There")
        );
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        check(expected.equals(actual),
            "HMAC-SHA256 RFC 4231 test vector mismatch");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] secret = new byte[32];
        RANDOM.nextBytes(secret); // Demo key only.
        Clock fixed = Clock.fixed(
            Instant.parse("2026-11-28T02:00:00Z"), ZoneOffset.UTC
        );
        KeyRecord active = new KeyRecord(
            CLIENT_ID, KEY_ID, secret,
            Instant.parse("2026-01-01T00:00:00Z"),
            Instant.parse("2027-01-01T00:00:00Z"),
            false
        );
        String keyRef = CLIENT_ID + ":" + KEY_ID;
        Map<String, KeyRecord> keys = Map.of(keyRef, active);
        SignedRequest signed = sign(secret, fixed);

        // Illustrative java.net.http client; sends no network HTTP.
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.test" + signed.target()))
            .header("Content-Type", signed.contentType())
            .header("X-Client-Id", signed.clientId())
            .header("X-Key-Id", signed.keyId())
            .header("X-Timestamp", signed.timestamp())
            .header("X-Nonce", signed.nonce())
            .header("X-Content-SHA256", signed.bodyHash())
            .header("X-Signature", signed.signature())
            .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()))
            .build();
        check(METHOD.equals(request.method()), "Wrong client method");
        check(verify(signed, keys, fixed, new DemoNonceStore()),
            "Valid request must authenticate");

        byte[] fullTag = decodeStrictFullTag(signed.signature());
        check(fullTag != null && fullTag.length == TAG_BYTES,
            "Full decoded tag must be 32 bytes");

        // Two EQUAL-length tags differing at first or last byte must reject.
        for (int index : new int[] {0, 31}) {
            byte[] tamperedTag = fullTag.clone();
            tamperedTag[index] ^= 1;
            SignedRequest modified = withSignature(
                signed, Base64.getEncoder().encodeToString(tamperedTag)
            );
            check(!verify(modified, keys, fixed, new DemoNonceStore()),
                "Tag wrong at first/last byte must fail");
        }

        // Lengths 0/1/16/31/33 must never turn into prefix comparison.
        for (int length : new int[] {0, 1, 16, 31, 33}) {
            byte[] wrongLengthTag = Arrays.copyOf(fullTag, length);
            String encoded = Base64.getEncoder()
                .encodeToString(wrongLengthTag);
            check(!verify(withSignature(signed, encoded),
                           keys, fixed, new DemoNonceStore()),
                "Wrong-length tag must be rejected: " + length);
        }

        // A random 32-byte full tag cannot pass HMAC either.
        byte[] wrongFullTag = fullTag.clone();
        wrongFullTag[8] ^= 1;
        check(!verify(withSignature(
                    signed, Base64.getEncoder()
                        .encodeToString(wrongFullTag)),
                keys, fixed, new DemoNonceStore()),
            "32-byte tag with wrong content must fail");

        // Even if JDK decoder accepts unpadded Base64,
        // signing contract must reject it as non-canonical.
        check(!verify(
                withSignature(
                    signed, signed.signature().substring(0, 43)),
                keys, fixed, new DemoNonceStore()),
            "Missing padding must be rejected");

        // Flipping a body byte must fail digest or HMAC.
        byte[] changedBody = signed.body().clone();
        changedBody[0] ^= 1;
        SignedRequest changed = new SignedRequest(
            signed.method(), signed.target(),
            signed.clientId(), signed.keyId(),
            signed.timestamp(), signed.nonce(),
            signed.contentType(), signed.bodyHash(),
            signed.signature(), changedBody
        );
        check(!verify(changed, keys, fixed, new DemoNonceStore()),
            "Modified body must be rejected");

        // Revoked key must reject even when MAC computed with it still matches.
        KeyRecord revoked = new KeyRecord(
            CLIENT_ID, KEY_ID, secret,
            active.activeFrom(), active.expiresAt(), true
        );
        check(!verify(
                signed, Map.of(keyRef, revoked),
                fixed, new DemoNonceStore()),
            "Revoked key must be rejected");

        DemoNonceStore replay = new DemoNonceStore();
        check(verify(signed, keys, fixed, replay),
            "First request must succeed");
        check(!verify(signed, keys, fixed, replay),
            "Replay must be rejected by nonce store");

        Clock expired = Clock.offset(
            fixed, Duration.ofSeconds(301)
        );
        check(!verify(signed, keys, expired, new DemoNonceStore()),
            "Expired timestamp must be rejected");
        System.out.println(
            "PASS: 32-byte equal-length HMAC comparison and replay"
        );
    }
}
~~~

### 7.1. Separating Length Checking From Cryptographic Comparison

In `verify`, there are two gates:

~~~java
// Gate 1: decoded input must match exact server-policy length.
if (receivedTag == null || receivedTag.length != TAG_BYTES) {
    return false;
}

// Gate 2: HMAC from the chosen algorithm must also have exact length.
if (expectedTag.length != TAG_BYTES ||
    receivedTag.length != expectedTag.length) {
    return false;
}
return MessageDigest.isEqual(expectedTag, receivedTag);
~~~

Gate 1 prevents attackers from controlling MAC length via input; Gate 2 guards against algorithm or policy bugs causing format mismatches during comparison. Here `Mac.getInstance("HmacSHA256")` always returns a 32-byte tag under compliant providers; checking expected length at Gate 2 is an explicit invariant, never a way to “shorten” tags.

### 7.2. Do Not Confuse “Equal Length” With “Forcing Identical Steps Everywhere”

A request sending `X-Signature: abc` is rejected before HMAC is computed. That makes sense because **length and format are public client-controlled data**, and the system must prevent resource abuse. For two requests carrying **properly decoded 32-byte tags**, content comparison is delegated to `MessageDigest.isEqual` rather than an early-return loop.

Do not insert random `Thread.sleep` calls to “make it constant-time” or force every HTTP request to have identical latency. You need the right primitive, rate limiting, timing observability, error policies, and a sound threat model.

### 7.3. Limitations of the Illustrative Code

- `SignedRequest` is a pre-parsed test record. A real server must reject **duplicate signed headers**, request smuggling, CR/LF, and conflicting framing, and extract the true received raw URI/body at a trusted **trust boundary**.
- `KeyRecord` models only a few key-store fields. Production must enforce client status, audience, route scope, algorithm versions, key rotation schedules, and revocation policies; secrets belong in a secure key management system.
- `DemoNonceStore` synchronizes only within **a single JVM** with no TTL. Production uses shared storage with atomic claims and TTLs covering the entire timestamp window; side-effecting operations additionally require idempotency.
- The sample verifies HMAC only on a fixed endpoint and grants no permissions. The backend must still enforce **authorization** by identity/tenant/resource.
- It sends no live traffic through a proxy/gateway. Integration tests are needed to guarantee identical signed method/raw path/query, headers, and body across HTTP/1.1, HTTP/2, and intermediary hops.
- The sample uses standard padded Base64 and full 32-byte HMAC-SHA256 tags; never auto-convert to Base64URL, hex, or truncated tags to boost “verification success rates.”

## 8. Common Mistakes When Implementing Equal-Length Comparison

| Mistake | Impact | Prevention |
| --- | --- | --- |
| Slicing `expectedTag` to `receivedTag.length` | Lets attacker choose prefix bit strength | **Reject wrong-length tags before** comparing. |
| Zero-padding short tags | Silently morphs malformed tags into another format | Never alter/normalize tag bytes; reject. |
| Accepting `expectedTag.length >= suppliedTag.length` | Permits uncontrolled MAC truncation | Require both to be strictly **32 bytes**. |
| Using `Arrays.equals` in secret auth paths | Can exit early on mismatch | Use `MessageDigest.isEqual`. |
| Comparing two Base64 strings via `String.equals` | Lacks suitable timing guarantees, error-prone encoding | Strictly decode then compare raw bytes. |
| Using a “flexible” Base64 decoder like MIME decoder | May ignore out-of-alphabet characters | Pin alphabet, padding, and canonical round-trip. |
| Treating a 44-char tag as proof of valid HMAC | Anyone can generate syntactically valid text | Recompute MAC with shared secret. |
| Using request key ID as proof of identity | Attacker can supply any key ID | Look up key to verify; trust identity only after MAC and policy. |
| Claiming nonce before valid MAC | Attacker can burn nonces of legitimate requests | Claim only after valid HMAC. |
| Trying to force system-wide constant-time via delay padding | Does not fix flawed canonical content or logic | Correct-by-design verification, request bounds, and side-channel testing. |
| Omitting method/URI/body from canonical request | Valid HMAC fails to protect real action | Sign full semantics and route consistently. |

## 9. Proxies/Gateways and Limits of Full-Tag Comparison

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted proxy
    participant G as Trusted ingress
    participant V as HMAC verifier
    participant N as Shared nonce store
    participant B as Backend
    C->>P: Request + Base64 full tag
    P->>G: Forward or rewrite header/path/body
    G->>V: Strict HTTP parse, captured raw target and body
    V->>V: Decode exact 32-byte tag; canonical + HMAC
    V->>V: MessageDigest.isEqual full tags
    alt Valid MAC, valid freshness
        V->>N: Atomic claim(client ID, nonce)
        alt Fresh nonce
            N-->>V: Accepted
            V->>B: Verified identity and request
            B->>B: Authorization + idempotency
        else Duplicate nonce
            N-->>V: Replayed
            V-->>C: Reject
        end
    else Bad MAC or bad tag length
        V-->>C: Reject
    end
~~~

A proxy unaware of the shared secret normally cannot modify signed fields and still produce a valid HMAC. Yet many scenarios exist where full-tag comparison **is not enough**:

| Scenario | What Can Go Wrong Despite Proper Comparison Code? | Proper Design |
| --- | --- | --- |
| Proxy alters path/query or percent-encoding | Verifier and router may resolve different URIs | Bind handled raw target; inspect at the right boundary. |
| Proxy merges duplicate signed headers | Loses duplicate evidence; hops pick different values | Reject at ingress before merging. |
| Gateway changes Content-Encoding or transforms body | Client and verifier hash different bytes | Pin signed representation; reject unspecified transforms. |
| Backend trusts client-sent `X-Verified: true` | Creates authentication bypass path | Strip untrusted headers; authenticate internal hops. |
| Method override after HMAC verified `POST` | Effective method can become `DELETE` | Disable or bind overrides in contract before routing. |
| Proxy replays exact request with valid full tag | HMAC comparison still PASSES | Timestamp/nonce store blocks replays. |
| Client holds key yet targets unauthorized resource | Valid signature but wrong authorization | Separate ACL/scope/tenant/resource checks after authn. |

HTTP/2 and HTTP/3 use `:method` and `:path` pseudo-headers rather than an HTTP/1.1 request line. Gateway translation can alter URI representations or field names; verify that signer, verifier, and backend agree on **method, target, signed header values, and body bytes**. **Constant-time comparison cannot fix a canonicalization bug.**

## 10. Timing Side Channels: Practical Assessment and Benchmarking Pitfalls

To assess tag comparison suitability, separate:

- **Code and API analysis:** confirm no application-written loop stops on a mismatched byte; use a dedicated API and fixed tag size.
- **Threat analysis:** who can observe latency, attempt limits, timing resolution, network jitter, attacker vantage point (internal network vs. Internet), key lookup, and cache behavior.
- **Controlled measurement:** test in non-production with dummy data, selected input classes, sufficient samples, and statistical analysis; never treat a few milliseconds of difference as direct proof of a timing oracle.
- **System-wide defense:** HTTPS, request rate limits, secret-free error messages, CPU/body limits, replay protection, and resource authorization checks.

**Never** write a `System.nanoTime()` microbenchmark running once for “first-byte wrong” and once for “last-byte wrong” and claim you proved constant-time execution. JVMs have JIT/warm-up, garbage collection, schedulers, and many noise sources. Timing testing is a specialized activity, **never a replacement for code review and tag-length policy**.

### 10.1. Should Client-Sent Signature Length Be Hidden?

In the sample contract, a 32-byte full HMAC-SHA256 tag and 44-character Base64 string are **public** specifications. An attacker already knows whether they sent 16 or 33 bytes. The server rejecting wrong-length tags faster leaks no secret prefix of the expected HMAC; do not force pointless padding/hashing to equalize timing for format errors.

Far greater care is needed for signals tied to **key existence, tenant or resource existence, and access permissions**, as those may be sensitive non-public details. Identical HTTP status codes can help limit disclosure, though side channels must be assessed at the system level.

## 11. Replay, Rotation, and Authorization Despite Equal-Length Tags

### 11.1. Timestamp and Nonce Remain Mandatory

When an attacker replays an intact valid request, `expectedTag` and `receivedTag` are still both 32 bytes **and compare equal**. Thus timestamp/nonce must be signed inside the canonical request:

1. Server validates timestamp against the **server clock**, e.g., a policy allowing up to 300 seconds past and 60 seconds future.
2. Nonces should come from a cryptographic RNG, e.g., 16 bytes from `SecureRandom`.
3. After a valid MAC, the server **atomically claims the nonce** in a store shared across replicas; reject if already used.
4. Nonce TTL must extend throughout the time the timestamp remains acceptable (including clock/storage margins).
5. For requests with side effects, retries using a fresh nonce can still cause duplicate effects; use a **signed idempotency key** and atomic business storage.

### 11.2. Key Rotation Does Not Allow Dynamic Tag Lengths

During rotation, old and new keys permitted by policy may coexist, yet each request carries **one signed key ID** pointing to **one key record** with explicit audience, algorithm, active window, and revocation state. The server must never “try a 16-byte tag with the old key” if 32 bytes fails. To migrate to another algorithm or tag size, define a new contract version and migration plan.

A revoked key must be rejected **even when the full 32-byte tag computed with that exact secret matches completely**.

### 11.3. Valid HMAC Does Not Determine Authorization

A client with a valid shared secret can sign a transfer request for another tenant. **Authentication** confirms the request was signed with a valid secret and signed data is intact; **authorization** verifies the client’s permission over the tenant, account, limits, amount, and `POST` action. Two equal-length matching tags satisfy authentication, **not a blank check for every business operation**.

## 12. Test Matrix

The cases below apply to this lesson’s **HMAC-EQUAL-LENGTH-V1**, full 32-byte HMAC-SHA256, 44-character standard padded Base64. For replay tests, keep the same nonce; other tests use fresh nonces/stores.

| Test Case | Input/Action | Expected Result |
| --- | --- | --- |
| Valid HMAC | Both full tags 32 bytes and byte-identical | MAC comparison PASSES; proceed to replay and authorization. |
| RFC 4231 known-answer | 20-byte `0x0b` key, message `Hi There` | HMAC-SHA256 hex `b0344c61...2e32cff7`. |
| Received tag 0 bytes | Base64 of empty byte array | Reject; **do not** compare two empty arrays. |
| Received tag 1 byte | Base64 of 1-byte prefix | Reject; do not lower difficulty to 8 bits. |
| Received tag 8/16 bytes | Base64 of prefix | Reject per full 32-byte policy. |
| Received tag 31 bytes | 31-byte prefix | Reject; do not accept “almost long enough.” |
| Received tag 33 bytes | Sequence with an extra byte | Reject; do not truncate to 32 bytes. |
| Wrong first byte, 32 bytes | Flip index 0 of received tag | `MessageDigest.isEqual` FAILS. |
| Wrong last byte, 32 bytes | Flip index 31 of received tag | `MessageDigest.isEqual` FAILS; never pass via prefix comparison. |
| Wrong middle byte, 32 bytes | Flip index 8 | FAILS despite equal length. |
| Base64 missing padding | 43 chars instead of 44 | Reject per wire contract. |
| Base64 with whitespace | SP/CRLF inside encoded signature | Reject format; do not `trim()`. |
| 43-char Base64URL | `-`/`_` URL-safe alphabet, unpadded | Reject for violating contract (even if tag bytes match). |
| Wrong body digest | JSON body changed after signing | Reject SHA-256/body/HMAC. |
| Altered method/URI | `POST` changed to `DELETE` or different query | Contract reject or HMAC mismatch. |
| Duplicate security header | Two `X-Signature` or two `X-Key-Id` | Ingress rejects before merging. |
| HTTP/2 ↔ HTTP/1.1 | Proxy reorders headers or changes casing | Verifies properly if canonicalization is defined and signed data unchanged. |
| Proxy alters raw path/body | Verifier/backend semantics risk diverging | Reject or preserve original request in trusted boundary. |
| Revoked key | Valid HMAC under expired/revoked key | Reject per key policy. |
| Expired timestamp | Valid MAC but over 300s old | Reject freshness. |
| Sequential replay | Two requests with same HMAC/nonce | Nonce store rejects second request. |
| Concurrent replay | Two replicas claiming same nonce | At most one atomic claim succeeds. |
| Lacking tenant/resource permission | Valid full HMAC and fresh nonce | Authentication PASSES, authorization DENIES. |

### Self-Check Questions

1. Why must the server check both `receivedTag.length == 32` and `expectedTag.length == 32` before `MessageDigest.isEqual`?
2. If a verifier slices the expected HMAC to `suppliedTag.length`, what bug can an attacker sending a 0- or 1-byte tag trigger?
3. Why does “equal length” prove neither tag validity nor constant-time behavior across the whole verifier?
4. How does a contract using a fixed truncated HMAC differ from a per-request client-chosen tag length?
5. Does `MessageDigest.isEqual` stop a proxy from altering the body or headers outside the canonical string? If not, what does the design need?
6. Why can a server quickly reject wrong-length Base64 requests while still treating full-tag comparison as safe against prefix timing leaks?
7. Why does a valid HMAC still require timestamp/nonce, key rotation, and authorization?

## 13. Implementation Checklist

- [ ] Contract mandates a **fixed tag length**: full **32-byte** HMAC-SHA256 in this lesson, independent of client input.
- [ ] Accept only **one** defined signature encoding: 44-character standard padded Base64; no fallback to Base64URL/hex.
- [ ] Trusted HTTP parser rejects duplicate signed headers, request smuggling, header injection, and oversized bodies.
- [ ] **Strictly** decode signature, checking alphabet/padding/ASCII, canonical round-trip, and exact **32 bytes**.
- [ ] **Never** compare prefixes, auto-truncate/pad tags, or promote short tags to full tags.
- [ ] Rebuild canonical string from actual received method, raw URI/query, signed headers, and body bytes; guarantee exact newlines/UTF-8/ordering.
- [ ] Select exact secret by client ID/key ID, checking audience, algorithm, active/revoked status, and key rotation.
- [ ] Compute expected tag via `HmacSHA256`; ensure both arrays are **32 bytes** and use `MessageDigest.isEqual`.
- [ ] Do not use `String.equals` on Base64, early-return byte loops, or unkeyed SHA-256 instead of HMAC.
- [ ] Include tests for wrong first/last byte tags, short/long tags, zero bytes, malformed padding, body/URI tampering, revoked keys, and replays.
- [ ] Timestamp/nonce are inside the signature; claim nonces after a valid MAC in a shared atomic store with proper TTL; enforce idempotency for side effects.
- [ ] Reverse proxies/gateways preserve signed request semantics and prevent backends from bypassing auth via self-declared headers.
- [ ] Logs/anomaly monitoring and rate limiting never expose secrets; assess timing side channels at the **pipeline level**, not just one comparison line.
- [ ] After authentication, **tenant, action, and resource authorization** is a mandatory separate step.

**Conclusion:** In constant-time comparison of HMAC signatures, **equal-length comparison** means the verifier forces both the expected tag and received tag to match **the exact length of the server-accepted algorithm** before comparing **all bytes** using an appropriate primitive. For full-tag HMAC-SHA256, that is **32 bytes**—not “at least 1 matching byte” and not the 44 characters of the Base64 string. This rule blocks prefix/truncation flaws and limits leaks of mismatched byte positions, while request security still depends on canonicalization, key policy, replay protection, proxies/gateways, and authorization.
