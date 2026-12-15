# Comparing the Signature When Verifying an HTTP Request with HMAC

In **HMAC request authentication**, receiving an `X-Signature` header does not mean the request is authenticated. The verifier must **reconstruct the canonical request itself from the actually received HTTP data**, use the **right shared secret** to compute the **expected HMAC tag**, decode the client-sent signature into **tag bytes**, and compare **both full tags** using a comparison suitable for cryptographic data. That is the core of **comparing the signature**.

This lesson belongs to the **Verifying Requests** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. The module scope covers designing HTTP request authentication using HMAC with a shared secret and a canonical request binding method, URI, headers, or body per contract; practicing signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing **authentication** from **authorization**. This lesson focuses on the **signature comparison step**, while clarifying the conditions that must hold **before and after** comparison.

**Core idea:** HMAC comparison is not comparing two arbitrary text strings. It is checking **two byte arrays of the exact tag length mandated by the server**: the tag sent by the client after decoding and the tag recomputed by the server from the actual processed request.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **encoded signature**, **decoded tag**, **body digest**, **canonical request bytes**, and **expected tag**.
2. Explain why **format, full tag length, and canonical encoding** must be validated before comparing.
3. Use `MessageDigest.isEqual(byte[], byte[])` in Java 17 instead of early-exit or prefix comparisons, while understanding the **limits of the constant-time concept**.
4. Reconstruct HMAC-SHA256 over method, raw URI, signed headers, body digest, key ID, and timestamp/nonce, and compare tags **in bytes**.
5. Determine the right verification order so nonces are not claimed for forged requests, business logic does not run before authentication, and key rotation does not open downgrade paths.
6. Build test suites covering valid signatures, flipped first/last tag bytes, short/long tags, wrong encodings, tampered requests, replays, and unauthorized requests.

## 2. What Exactly Are We Comparing?

A client sends an example request:

~~~http
POST /v1/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-42
X-Key-Id: key-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <32-lowercase-hex-characters>
X-Content-SHA256: <64-lowercase-hex-characters>
X-Signature: <base64-standard-padded-hmac-sha256>

{"orderId":"ord-123","amount":50000}
~~~

The `<...>` strings are **placeholders**; real requests must contain concrete values. Concept comparison:

| Artifact | How It Is Produced | Size/Format in Example Contract | Is This What HMAC Compares? |
| --- | --- | --- | --- |
| Body bytes | Actual sent/received JSON bytes | `byte[]`, request-dependent | No; used to compute SHA-256. |
| Body digest | `SHA256(bodyBytes)` | 32 bytes, represented as 64 lowercase hex | No; placed inside canonical request. |
| Canonical request | Method + raw URI + signed fields per contract | UTF-8 bytes; LF, no trailing LF | No; this is the HMAC **input message**. |
| Shared secret | Key store provisioned to client and verifier | E.g. 32 random bytes | No; this is the HMAC **key**, never sent over HTTP. |
| Expected tag | Verifier-side `HMAC_SHA256(secret, canonicalBytes)` | **32 bytes** | **Yes**. |
| Supplied tag | Decoded client `X-Signature` | **32 bytes** if contract-valid | **Yes**. |
| Encoded signature | Standard padded Base64 of supplied tag | **44 ASCII characters**, ending in one `=` | Do not compare text instead of tag bytes. |

Final comparison:

~~~text
expectedTag = HMAC_SHA256(secretBytes, UTF8(canonicalRequest))
suppliedTag = StrictBase64Decode(X-Signature)

ACCEPT_SIGNATURE =
    length(suppliedTag) == 32
    AND length(expectedTag) == 32
    AND secureEqual(expectedTag, suppliedTag)
~~~

**Signature correctness only covers the fields placed into the canonical request.** Omitting method or path from the signed data means a passing comparison will still fail to detect tampering in those omitted parts.

## 3. Why Not Use `Arrays.equals`, `String.equals`, or Prefix Comparison?

### 3.1. Early-Exit Comparison and Timing Observation

A comparison algorithm unsuitable for secret tags might look like:

~~~java
// NOT RECOMMENDED: stops at the first mismatching byte.
static boolean insecureEquals(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) {
        return false;
    }
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != supplied[i]) {
            return false;
        }
    }
    return true;
}
~~~

If execution time depends on the **position of the first mismatching byte**, an adversary taking many measurements might attempt to infer matching prefixes via timing differences. Over public networks noise is high, yet secure design **should not deliberately introduce a signal dependent on secret-derived bytes** when a better primitive exists.

In Java 17, use:

~~~java
import java.security.MessageDigest;

// Both tags were already verified to be exactly 32 bytes beforehand.
boolean signatureMatches =
    MessageDigest.isEqual(expectedTag, suppliedTag);
~~~

`MessageDigest.isEqual` is designed for byte comparison in cryptographic contexts, avoiding early return based on mismatch position. **Do not claim the entire HTTP verifier is constant-time**: invalid lengths, Base64 errors, key lookups, body parsing, routing, timestamps, and nonce stores all have different branching/timing paths. Under a full-tag HMAC-SHA256 contract, **verify both arrays are 32 bytes long** prior to comparison.

### 3.2. Never Use `String.equals` to Compare Base64

~~~java
// Avoid: comparing signature as text instead of raw tag bytes.
boolean equalsText = expectedBase64.equals(receivedBase64);
~~~

This has two flaws. First, `String.equals` is not guaranteed to be a mismatch-position-independent secure comparison; second, Base64 can have multiple text representations if a decoder/contract allows optional padding or non-canonical pad bits. This example contract picks **one single format**, decodes it, and **compares bytes**.

### 3.3. Especially Severe Bug: Comparing Only Up to the Client-Sent Length

~~~java
// WRONG: client sends 1 byte, server compares only 1 byte.
// boolean ok = Arrays.equals(
//     Arrays.copyOf(expectedTag, suppliedTag.length), suppliedTag);

// WRONG: truncating expected HMAC to an arbitrary prefix for "compatibility".
// byte[] expectedPrefix = Arrays.copyOf(expectedTag, 8);
~~~

If allowed to pick a very short tag length, an attacker can guess tags until the prefix matches with vastly higher probability than a full tag. The contract **never lets the client choose the tag length**. Full HMAC-SHA256 is 32 bytes; if a protocol intentionally uses a **truncated MAC**, that length must be fixed **up front** by algorithm version and server policy after security analysis, never dynamically adjusted per incoming request.

### 3.4. Never Substitute an Unkeyed Digest for HMAC

~~~text
WRONG:
    SHA256(canonicalRequest) == suppliedSignature

RIGHT per contract:
    HMAC_SHA256(sharedSecret, canonicalRequest) == suppliedTag
~~~

An unkeyed SHA-256 proves only that two parties hold identical **data**, not that the sender is authorized to use the secret. Conversely, encoding an HMAC tag as Base64 or hex **adds no key** and does not strengthen the algorithm.

## 4. Normalizing the HTTP-Transmitted Signature Before Comparing

The **HMAC-SIGNATURE-COMPARE-V1** contract in this lesson requires:

| Property | Value |
| --- | --- |
| HMAC algorithm | `HmacSHA256` fixed by server policy |
| Tag length | Exactly **32 bytes** |
| Encoding in header | **Standard padded Base64** (RFC 4648 basic alphabet) |
| Encoded text length | Exactly **44 ASCII characters** |
| Text structure | 43 chars from `A-Z a-z 0-9 + /` and exactly one trailing `=` |
| Signature header | Exactly **one** `X-Signature`; header name is case-insensitive |
| Whitespace | No SP, tab, CR/LF, or obs-fold inside value |
| Canonical encoding | Decoding then re-encoding must match the original string **identically** |
| HMAC comparison | `MessageDigest.isEqual` between **two 32-byte arrays** |

Example independent check:

~~~java
import java.util.Base64;

static byte[] decodeFullHmacSha256Tag(String value) {
    if (value == null || !value.matches("[A-Za-z0-9+/]{43}=")) {
        return null;
    }
    try {
        byte[] tag = Base64.getDecoder().decode(value);
        if (tag.length != 32 ||
            !Base64.getEncoder().encodeToString(tag).equals(value)) {
            return null;
        }
        return tag;
    } catch (IllegalArgumentException malformed) {
        return null;
    }
}
~~~

**Why round-trip?** Some library decoders accept unpadded Base64 or non-canonical pad bits. A verifier could decode 32 bytes yet should **reject out-of-contract text** instead of silently permitting multiple encodings for one tag. The round-trip checks representation, whereas **HMAC comparison verifies tag validity**.

**Never** switch to `Base64.getMimeDecoder()` or call `trim()` and continue when the original format is invalid. The MIME decoder permissively ignores non-alphabet characters unsuitable for signed security headers in this protocol.

If choosing **unpadded Base64url** instead of standard Base64, a 32-byte tag has **43 characters**, decoded via `Base64.getUrlDecoder()`, re-encoded via `Base64.getUrlEncoder().withoutPadding()`, using alphabet `[A-Za-z0-9_-]`. That is **a different contract**; never automatically try both decoders. Lowercase hex is another option, turning a 32-byte tag into 64 characters with its own validation rules.

### 4.1. The Duplicate Header Problem

~~~http
X-Signature: AAAA...=
x-signature: BBBB...=
~~~

HTTP header names are case-insensitive, so these are **two field lines with the same name**. If a gateway takes the first value while the backend takes the last, the verifier's comparison could protect **one input** while downstream uses **another**. Never assume `getHeader("X-Signature")` proves the original request had only one field line.

**Trusted ingress/HTTP parsing must reject duplicate security headers before duplicate data is merged away**, especially `X-Signature`, `X-Key-Id`, `X-Client-Id`, `X-Timestamp`, `X-Nonce`, `X-Content-SHA256`, and headers controlling routing/body. Never let caller-set headers like `X-Verified: true` skip HMAC.

## 5. Where Does HMAC Verification Fit in the Request Verification Flow?

~~~mermaid
flowchart TD
    A["Receive HTTP request at trust boundary"] --> B["Strict parse: framing, duplicates, body limit"]
    B --> C["Read single X-Signature, validate format and decode tag"]
    C --> D["Validate method, URI, signed headers, body digest, timestamp format"]
    D --> E["Select key by client ID + key ID; check policy"]
    E --> F["Build canonical bytes itself; compute expected HMAC-SHA256"]
    F --> G{"MessageDigest.isEqual full tags?"}
    G -->|False| X["Authentication failed"]
    G -->|True| H["Check freshness and claim nonce atomically"]
    H -->|Used/expired| X
    H -->|Valid| I["Authorization + idempotency + business logic"]
~~~

There is no single strict order mandated for checks that have **no side effects**: for example, checking request length, timestamp format, and freshness before HMAC can reduce CPU load. However, ensure you **never confirm identity, mutate business state, or claim a nonce for a forged request** before proving the HMAC is valid.

| Step | Check | If Invalid |
| ---: | --- | --- |
| 1 | Valid HTTP framing, body/headers within limits, no duplicate signed fields | Reject at ingress; never pass ambiguous input to backend. |
| 2 | Encoded signature matches alphabet/padding, decodes cleanly to **32 bytes** | Reject; never compare prefixes. |
| 3 | Method, raw URI/query, and signed headers conform to contract | Reject; never build canonical from untrusted declarations. |
| 4 | Server-computed SHA-256 body digest over **actual received body bytes** | Reject if it mismatches digest in signed header. |
| 5 | Secret for client ID + key ID matches policy, algorithm, audience, validity, and route | Reject if key invalid/revoked; no uncontrolled fallback. |
| 6 | Expected HMAC from canonical bytes; full-tag secure comparison | Reject on mismatch. |
| 7 | Timestamp inside window; nonce atomically unused | Reject replay or excessive clock skew. |
| 8 | Role/scope/tenant/resource and action idempotency | Reject insufficient permissions even when HMAC is valid. |

### 5.1. Authentication Errors and Timing

You can return **one generic public response** for signature authentication failures (e.g., HTTP 401 with a generic error code), while recording **safe reason codes** in internal observability: `malformed-signature`, `unknown-key`, `signature-mismatch`, `expired-timestamp`, `replayed-nonce`. Never return secrets, raw signatures, or canonical strings with sensitive data to the client.

Avoid falsely claiming "returning the same status code makes it constant-time": decoding, key lookup, MAC checking, and nonce I/O branches still take differing times. Consider rate limiting, anti-enumeration, key-lookup policies, and side-channel evaluation per your threat model rather than relying solely on a single comparison function.

## 6. Sample Canonical Request for Practicing Comparison

The contract below is a **learning example**, not a format mandated by HTTP standards:

~~~text
HMAC-SIGNATURE-COMPARE-V1
POST
/v1/orders?currency=VND
audience:orders-api
x-client-id:partner-42
x-key-id:key-2026-11
x-timestamp:<unix-epoch-seconds>
x-nonce:<32-hex-lowercase>
content-type:application/json
x-content-sha256:<sha256-body-64-hex-lowercase>
~~~

Contract rules:

1. **Method:** Exact uppercase `POST`; do not auto-uppercase the received method since HTTP method tokens are case-sensitive.
2. **Raw target:** Sign `/v1/orders?currency=VND` using the exact received request representation; do not decode/reorder query arbitrarily or route by a different URI.
3. **Audience:** Server-determined `orders-api`; never trust a sender-declared forwarded host.
4. **Identity and key ID:** Bound in the canonical message; server selects only a key provisioned to that client, currently active, and within route scope.
5. **Timestamp:** Unix epoch **seconds** in canonical ASCII decimal, no milliseconds, spaces, or negative numbers.
6. **Nonce:** 128 random bits encoded as 32 lowercase hex chars, signed and used to block replays after valid HMAC.
7. **Content-Type:** Literal `application/json` per contract; never merge/blend duplicate headers or alter representation after verification.
8. **Body digest:** `lowerHex(SHA256(bodyBytes))` of actual received bytes; never reserialize JSON before hashing.
9. **Canonical lines:** Joined by exact LF (0x0A), UTF-8 encoded, **no trailing LF**. Signature text is produced from the HMAC tag and omitted from canonical text.

Given the same secret and canonical bytes, **client and verifier must compute the exact same 32 tag bytes**. The contract transmits the signature via `X-Signature` in standard padded Base64, so it is decoded back to 32 bytes before comparison.

## 7. Java 17: Safe Full HMAC Tag Comparison

The self-contained program below demonstrates the **full flow** for fixed endpoint `POST /v1/orders?currency=VND`:

- Client generates nonce via `SecureRandom`, constructs UTF-8 JSON body, body digest, and canonical request, signs using `javax.crypto.Mac`, and Base64-encodes.
- Verifier receives simulated request data, validates signature encoding, key ID, and key validity window, and recomputes body digest/canonical/HMAC.
- Compares **all 32 bytes** using `MessageDigest.isEqual`, then claims the nonce and applies separate business policy.
- Tests multiple signature and payload tampering cases, replays, revoked keys, and timestamps.

**Intentional limitations:** `SignedRequest` simulates an already-parsed request, not an HTTP server parser. Secrets are randomly generated in-process for illustration; production must load secrets from a key manager, filter duplicate headers at trusted ingress, authenticate gateway→backend traffic, and use a shared TTL nonce store across replicas.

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

public final class SignatureComparisonExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String METHOD = "POST";
    private static final String RAW_TARGET = "/v1/orders?currency=VND";
    private static final String CLIENT_ID = "partner-42";
    private static final String KEY_ID = "key-2026-11";
    private static final String CONTENT_TYPE = "application/json";
    private static final String AUDIENCE = "orders-api";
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

    // Single-JVM demo, no TTL; production uses a shared atomic store.
    static final class DemoNonceStore {
        private final Set<String> seen = ConcurrentHashMap.newKeySet();

        boolean claim(String clientId, String nonce) {
            return seen.add(clientId + ":" + nonce);
        }
    }

    static String sha256Hex(byte[] body)
            throws GeneralSecurityException {
        return HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256").digest(body)
        );
    }

    static byte[] hmac(byte[] secret, byte[] message)
            throws GeneralSecurityException {
        // Do not share one Mac instance across requests/threads.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(message);
    }

    static byte[] decodeFullSignature(String encoded) {
        // Standard padded Base64: 32 bytes -> exact 44 chars, trailing '='.
        if (encoded == null ||
            !encoded.matches("[A-Za-z0-9+/]{43}=")) {
            return null;
        }
        try {
            byte[] tag = Base64.getDecoder().decode(encoded);
            // Round-trip blocks non-canonical Base64 representations.
            if (tag.length != 32 ||
                !Base64.getEncoder().encodeToString(tag)
                    .equals(encoded)) {
                return null;
            }
            return tag;
        } catch (IllegalArgumentException malformed) {
            return null;
        }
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
            throw new IllegalArgumentException(
                "Request does not match signing contract"
            );
        }
        return String.join("\n",
            "HMAC-SIGNATURE-COMPARE-V1",
            method,
            target,
            "audience:" + AUDIENCE,
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + timestamp,
            "x-nonce:" + nonce,
            "content-type:" + contentType,
            "x-content-sha256:" + bodyHash
        );
    }

    static SignedRequest sign(byte[] secret, Clock clock)
            throws GeneralSecurityException {
        byte[] body = "{\"orderId\":\"ord-123\",\"amount\":50000}"
            .getBytes(StandardCharsets.UTF_8);
        byte[] nonceBytes = new byte[16];
        RANDOM.nextBytes(nonceBytes);
        String nonce = HexFormat.of().formatHex(nonceBytes);
        String timestamp = Long.toString(clock.instant().getEpochSecond());
        String digest = sha256Hex(body);
        String text = canonical(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID, timestamp,
            nonce, CONTENT_TYPE, digest
        );
        byte[] tag = hmac(
            secret, text.getBytes(StandardCharsets.UTF_8)
        );
        String signature = Base64.getEncoder().encodeToString(tag);
        return new SignedRequest(
            METHOD, RAW_TARGET, CLIENT_ID, KEY_ID,
            timestamp, nonce, CONTENT_TYPE, digest, signature, body
        );
    }

    static boolean verify(SignedRequest req,
            Map<String, KeyRecord> keyring,
            Clock clock, DemoNonceStore nonces)
            throws GeneralSecurityException {
        if (req == null || req.body() == null ||
            req.body().length > 65536) {
            return false;
        }
        byte[] receivedTag = decodeFullSignature(req.signature());
        if (receivedTag == null) {
            return false;
        }

        // Request fields are still untrusted; validate format before lookup.
        final String text;
        try {
            String actualBodyHash = sha256Hex(req.body());
            if (!actualBodyHash.equals(req.bodyHash())) {
                return false;
            }
            text = canonical(
                req.method(), req.target(), req.clientId(), req.keyId(),
                req.timestamp(), req.nonce(), req.contentType(),
                actualBodyHash
            );
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        final long timestamp;
        try {
            timestamp = Long.parseLong(req.timestamp());
        } catch (NumberFormatException invalidNumber) {
            return false;
        }
        long now = clock.instant().getEpochSecond();
        if (timestamp < now - PAST_SECONDS ||
            timestamp > now + FUTURE_SECONDS) {
            return false;
        }

        // Server-side lookup by client ID + key ID, never take key from HTTP.
        KeyRecord key = keyring.get(req.clientId() + ":" + req.keyId());
        Instant nowInstant = clock.instant();
        if (key == null || key.revoked() ||
            !req.clientId().equals(key.clientId()) ||
            !req.keyId().equals(key.keyId()) ||
            key.secret() == null || key.secret().length < 32 ||
            nowInstant.isBefore(key.activeFrom()) ||
            !nowInstant.isBefore(key.expiresAt())) {
            return false;
        }

        byte[] expectedTag = hmac(
            key.secret(), text.getBytes(StandardCharsets.UTF_8)
        );
        // Fixed to 32 bytes at decode step; no prefix comparison.
        if (expectedTag.length != 32 ||
            !MessageDigest.isEqual(expectedTag, receivedTag)) {
            return false;
        }

        // Never claim nonce if HMAC is invalid.
        return nonces.claim(req.clientId(), req.nonce());
    }

    static SignedRequest replaceSignature(
            SignedRequest r, String signature) {
        return new SignedRequest(
            r.method(), r.target(), r.clientId(), r.keyId(),
            r.timestamp(), r.nonce(), r.contentType(),
            r.bodyHash(), signature, r.body()
        );
    }

    static void must(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void rfc4231Vector() throws Exception {
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0b);
        byte[] tag = hmac(
            key, "Hi There".getBytes(StandardCharsets.US_ASCII)
        );
        String expected =
            "b0344c61d8db38535ca8afceaf0bf12" +
            "b881dc200c9833da726e9376c2e32cff7";
        must(HexFormat.of().formatHex(tag).equals(expected),
            "HMAC-SHA256 RFC 4231 known-answer test failed");
    }

    public static void main(String[] args) throws Exception {
        rfc4231Vector();
        byte[] secret = new byte[32]; // Test key; never use in production.
        RANDOM.nextBytes(secret);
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
        Map<String, KeyRecord> activeKeys = Map.of(keyRef, active);
        SignedRequest signed = sign(secret, fixed);

        // Java 17 HttpRequest built purely for illustration; not sent over network.
        HttpRequest httpRequest = HttpRequest.newBuilder(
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
        must(METHOD.equals(httpRequest.method()),
            "Incorrect client method");
        must(verify(signed, activeKeys, fixed, new DemoNonceStore()),
            "Valid signature must be accepted");

        // 32-byte tag with first or last byte flipped: format still valid,
        // yet full HMAC comparison MUST FAIL.
        byte[] originalTag = decodeFullSignature(signed.signature());
        must(originalTag != null && originalTag.length == 32,
            "Failed to decode 32-byte tag");
        for (int index : new int[] {0, 31}) {
            byte[] changed = originalTag.clone();
            changed[index] ^= 1;
            SignedRequest modified = replaceSignature(
                signed, Base64.getEncoder().encodeToString(changed)
            );
            must(!verify(modified, activeKeys, fixed, new DemoNonceStore()),
                "Tag with wrong first/last byte must be rejected");
        }

        // Truncating tag to 16 bytes (and altered padding) must be rejected.
        String truncated = Base64.getEncoder().encodeToString(
            Arrays.copyOf(originalTag, 16)
        );
        must(!verify(replaceSignature(signed, truncated),
                     activeKeys, fixed, new DemoNonceStore()),
            "Truncated tag must not be accepted");
        must(!verify(
                replaceSignature(
                    signed, signed.signature().substring(0, 43)),
                activeKeys, fixed, new DemoNonceStore()),
            "Base64 missing '=' must be rejected");
        must(!verify(
                replaceSignature(signed, signed.signature() + " "),
                activeKeys, fixed, new DemoNonceStore()),
            "Signature with trailing SP must be rejected");
        String urlSafe = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(originalTag);
        must(!verify(replaceSignature(signed, urlSafe),
                     activeKeys, fixed, new DemoNonceStore()),
            "Unpadded Base64url violates contract");

        // Recomputes hash from actual body so altering a byte fails verification.
        byte[] changedBody = signed.body().clone();
        changedBody[0] ^= 1;
        SignedRequest tamperedBody = new SignedRequest(
            signed.method(), signed.target(),
            signed.clientId(), signed.keyId(), signed.timestamp(),
            signed.nonce(), signed.contentType(), signed.bodyHash(),
            signed.signature(), changedBody
        );
        must(!verify(tamperedBody, activeKeys, fixed, new DemoNonceStore()),
            "Tampered body must be rejected");

        // Revoked key must be rejected even if HMAC tag computes correctly.
        KeyRecord revoked = new KeyRecord(
            CLIENT_ID, KEY_ID, secret,
            active.activeFrom(), active.expiresAt(), true
        );
        must(!verify(signed, Map.of(keyRef, revoked),
                     fixed, new DemoNonceStore()),
            "Revoked key must not authenticate");

        // Replay: same request/tag/nonce may be claimed only once.
        DemoNonceStore replayStore = new DemoNonceStore();
        must(verify(signed, activeKeys, fixed, replayStore),
            "Fresh request must verify");
        must(!verify(signed, activeKeys, fixed, replayStore),
            "Duplicate nonce must be rejected");

        Clock late = Clock.offset(fixed, Duration.ofSeconds(301));
        must(!verify(signed, activeKeys, late, new DemoNonceStore()),
            "Expired timestamp must be rejected");
        System.out.println(
            "PASS: RFC4231, full-tag compare, strict encoding, replay"
        );
    }
}
~~~

### 7.1. Why Does the Example Instantiate a Fresh `Mac` Every Time?

`javax.crypto.Mac` is stateful. Never share a single instance across requests/threads expecting `update/doFinal` calls to remain independent without proper synchronization/isolation. The example allocates a fresh `Mac` per calculation to prevent cross-request state leaks. For high-throughput systems, evaluate optimizations safely and test concurrency thoroughly.

### 7.2. Why Not Call `MessageDigest.isEqual` on the Base64 String?

`MessageDigest.isEqual` takes **`byte[]`**; converting Base64 text to UTF-8 and comparing would depend on both sides encoding text canonically rather than verifying raw tag bytes. The right flow is **validate encoding → decode → enforce full tag length → compute expected HMAC → compare bytes**.

In the example, both tags have a fixed length of **32 bytes**, avoiding dependence on caller-supplied lengths. A request with a 16-byte tag is rejected **before** the cryptographic comparison; there is no "match first 16 bytes" behavior.

### 7.3. Technical Limitations of the Program

- `SignedRequest` holds simulated values. Production must use a trusted HTTP parser to read **exactly one** signed header, method, raw path/query, and body bytes, then verify the data the backend **actually consumes** is not rewritten after verification.
- `KeyRecord` and `Map` only simulate a key store; real systems must verify audience, method/route scope, client status, key rotation overlap/revocation, and permissions. The sample endpoint fixes `orders-api` audience and method/target.
- `DemoNonceStore` is atomic within one JVM only and **has no TTL**. Multi-replica deployments require a shared nonce store, TTL/freshness checks, and race protection; business retries require separate idempotency.
- The example validates only standard padded Base64. Supporting Base64url or another tag length requires defining a corresponding **contract version** rather than permissive decoder fallback.
- The code sends no real traffic over HTTP/2 or a gateway. Integration tests must verify identical raw URI, signed headers, and body representation across hops.
- The program demonstrates authentication; it **does not enforce authorization** because there is no tenant/resource database, so PASS here only means the request satisfied the demo authentication policy.

## 8. Signature Comparison and Common Pitfalls

| Mistake | Consequence | Right Fix |
| --- | --- | --- |
| `Arrays.equals` or early-return loop on mismatch | Execution time may depend on mismatch position | Use `MessageDigest.isEqual` over fixed-length full tags. |
| Comparing un-decoded Base64 strings | Representation-dependent, lacks suitable timing guarantees | Strictly validate encoding, decode to bytes, compare tag bytes. |
| Comparing short caller-sent prefixes | Expands guessing/brute-force feasibility | Reject short/long tags; enforce full 32 bytes per policy. |
| Not checking HMAC length | Wrong algorithm or truncated tag might slip through slicing logic | Pin algorithm and tag length on the server. |
| Comparing `SHA256(body)` against `X-Signature` | Unkeyed SHA-256 provides no authentication | Compute HMAC over full canonical request including body digest. |
| Assuming any 44-char tag is valid | Attacker can supply arbitrary Base64 | Compute expected HMAC with secret and compare actual tags. |
| Same secret yet mismatched canonicalization | Legitimate client fails verification or introduces ambiguity | Specify method/URI/header/body bytes, order, LF, UTF-8. |
| Mixing Base64, Base64url, and hex via fallback | Parser ambiguity/downgrade | One encoding per version, strict round-trip. |
| Valid HMAC yet client altered key ID | Could pick wrong identity/key/policy | Sign key ID; key store scopes lookup by client and checks status. |
| Claiming nonce before verifying | Attacker can burn valid nonces or cause DoS | Claim atomically only after tag matches. |
| Running authorization before authentication | May trust unverified client ID | Use identity for authorization only after HMAC and freshness pass. |

### 8.1. Comparing the Signature Does Not Prove the Whole Request Is Protected

An expected HMAC can match perfectly even while **an unsigned header** is treated by the backend as a security directive. Example:

~~~http
POST /v1/orders?currency=VND HTTP/1.1
X-HTTP-Method-Override: DELETE
X-Signature: <valid-signature-for-POST>
~~~

If `X-HTTP-Method-Override` is outside the signed scope and post-verifier middleware changes the effective method to DELETE, the backend could execute an action **unbound by the canonical request**. A secure design should **disable method overrides** on HMAC-protected routes or explicitly sign the effective method in the contract, enforced before routing/authorization.

HMAC comparison authenticates **the exact message fed into HMAC**; it does not automatically ensure that message covers all request semantics.

## 9. Proxies/Gateways, HTTP/2, and Trust Boundaries

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Untrusted proxy
    participant G as Trusted ingress
    participant V as HMAC verifier
    participant N as Shared nonce store
    participant B as Backend
    C->>P: POST, raw URI, signed headers, body, signature
    P->>G: May reorder headers/alter request
    G->>V: Parse strictly and supply actual received data
    V->>V: Recompute canonical + HMAC, full tag compare
    alt Valid HMAC, valid timestamp
        V->>N: Atomic claim(client ID, nonce)
        alt Fresh nonce
            N-->>V: Success
            V->>B: Identity and verified request
            B->>B: Authorization and idempotency
        else Duplicate nonce
            N-->>V: Replayed
            V-->>C: Reject
        end
    else Wrong tag or invalid policy
        V-->>C: Reject authentication
    end
~~~

| Proxy/Gateway Scenario | How Is the Signature Affected? | Condition to Stay Safe |
| --- | --- | --- |
| Gateway reorders headers with different names | Fails if canonical depends on wire order | Define a fixed signed header set/order. |
| HTTP/2 uses `:method`, `:path` | No HTTP/1.1 request line | Build the same logical method/raw request target per contract. |
| Proxy lowercases header **names** | Header names are case-insensitive | Canonicalize names; never mutate header values. |
| Proxy normalizes percent-encoding/raw query | Canonical bytes or routing may diverge | Verify at trusted boundary; align representation with backend. |
| Proxy decompresses/modifies body | Body bytes change | Sign digest of defined representation; prevent unexpected transforms. |
| Proxy injects `X-Verified: true` or `X-User-Id` | Bypass authn or spoof identity if backend trusts it | Ingress strips untrusted headers; authenticate internal hop. |
| Proxy replays verbatim request | HMAC **still matches** | Shared timestamp/nonce across replicas with right TTL. |
| Gateway routes by effective method differing from signed method | Verifier and backend disagree on action | Ensure routing/authorization uses exact verified method/URI. |

If HMAC is verified at the gateway and the backend trusts the outcome, gateway→backend must use an authenticated channel and block direct backend access; internal identity must pass through a mechanism external clients cannot spoof. Never assume an `X-Verified` header alone proves HMAC verification.

## 10. Replay, Key Rotation, and Authorization After Comparison

### 10.1. Matching Signatures Can Still Be Replayed

A valid HMAC on a `POST` request does not stop an attacker from **capturing and resending the exact request**. While the timestamp remains in-window, the full tags will compare equal. The contract must sign `x-timestamp` and `x-nonce`, then check:

- Freshness against **server clock**, e.g., at most 300 seconds in the past and 60 seconds in the future (an **illustrative policy**, not a mandatory HMAC parameter).
- Sufficiently random nonce, e.g., at least 128 bits to prevent accidental collisions; must not be reused for the same identity/audience within the window.
- **Atomic nonce store shared across all replicas**, with TTL lasting until the timestamp is no longer acceptable plus a safety margin.
- Claim the nonce **only after the signature verifies**, preventing forged requests from consuming a nonce about to be used by a legitimate client.

A business retry with a **new nonce and timestamp** still counts as a new request for replay protection. For actions that create payments, delete data, or trigger workflows, enforce a **signed idempotency key**, track business outcomes, and use atomic logic to avoid duplicate side effects.

### 10.2. Valid HMAC Yet Key No Longer Accepted

A key ID is an identifier to **look up** secret and policy, not standalone proof of identity. During key rotation, the server may maintain both old and new valid keys across an explicit overlap window; **each request must be verified strictly against the key referenced by the signed key ID**, checking audience, algorithm, key status (active/revoked), validity period, and route scope. Never try multiple keys until one matches and assign a new identity.

A signature matching a revoked secret **must still be rejected**. Being able to compute a MAC does not mean the key is currently authorized for use.

### 10.3. Authentication Differs from Authorization

Even after:

~~~text
Signature format PASS
Full-tag comparison PASS
Timestamp PASS
Nonce claim PASS
~~~

the backend must still verify the client has permission to call the specific method, route, tenant, and resource. **Authentication** proves the request ties to a valid secret and signed data is intact; **authorization** decides whether the operation is permitted. HMAC does not replace roles/scopes/ACLs, quotas, or idempotency.

## 11. Signature Comparison Test Matrix

Each independent case should use a fresh nonce or fresh nonce store; for replay tests, keep the same nonce. Run unit tests in Java and integration tests across real proxies/gateways using shared test vectors.

| Test Case | Action | Expected Result |
| --- | --- | --- |
| Happy path | Valid HMAC-SHA256, 44-char Base64, intact body/URI/headers | Decodes 32 bytes, tags match, freshness/nonce pass. |
| RFC 4231 | 20-byte `0x0b` key, message `Hi There` | HMAC-SHA256 hex `b0344c61...2e32cff7`. |
| Wrong first byte | Flip byte 0 of supplied tag, re-encode validly | **HMAC comparison FAIL**. |
| Wrong last byte | Flip byte 31 of supplied tag, re-encode validly | **HMAC comparison FAIL**; never short-circuit by byte index. |
| 16-byte tag | Base64 of first 16 bytes of expected MAC | **Length rejection**, no prefix comparison. |
| 33-byte tag | Base64 of tag longer than policy | Reject, do not truncate. |
| Missing signature | No `X-Signature` | Reject. |
| Unpadded Base64 | Strip trailing `=` | Reject per padded contract. |
| Base64url | 43 unpadded chars | Reject per standard padded Base64 contract. |
| Signature with SP/CRLF | Add whitespace or newline | Parser/format rejection, never trim. |
| Duplicate signature | Two `X-Signature` headers differing in case | Reject immediately at trusted ingress. |
| Non-canonical pad bits | Decodes to same bytes yet re-encodes differently | Reject due to round-trip mismatch. |
| Body tampering | Alter `amount` after signing | Body digest/HMAC FAIL. |
| Path/query tampering | `/v1/orders?currency=USD` | Canonical/HMAC FAIL or route policy rejection. |
| Method override | Add `X-HTTP-Method-Override: DELETE` | Reject/disable, prevent effective method diverging from signed method. |
| Wrong key ID | Change `X-Key-Id`, keep tag | Wrong secret selected or HMAC FAIL. |
| Revoked key | Valid HMAC under old revoked secret | Reject per key policy. |
| Expired timestamp | Request delayed past window | Reject before business execution. |
| Sequential replay | Resend exact request with used nonce | Second attempt rejected by nonce store. |
| Concurrent replay | Two replicas receive same nonce | At most one atomic claim succeeds. |
| Proxy alters raw URI | Percent-decodes/re-encodes or rewrites query | Reject or verify at boundary preserving representation. |
| Proxy alters signed header | Modifies `X-Client-Id`, Content-Type, or body hash | Signature fails or policy rejects. |
| Insufficient permission | Client holds valid key yet modifies another tenant's order | Authentication may PASS, **authorization DENY**. |

### Self-Assessment Questions

1. Why does successfully decoding 32 bytes from `X-Signature` **not** prove a request is authenticated?
2. Why is `MessageDigest.isEqual` preferable to a loop returning on the first mismatching byte, and why shouldn't the whole verifier be advertised as "constant-time"?
3. Under full-tag HMAC-SHA256, how must the server handle a client sending an 8- or 16-byte tag?
4. If a body digest header has valid syntax yet differs from SHA-256(received body), should the signature still be considered valid?
5. Why must `POST /v1/orders?currency=VND` and `POST /v1/orders?currency=USD` never share the same canonical message?
6. After a valid MAC, why must the nonce be claimed atomically and idempotency checked for side-effecting requests?
7. Does a client with a valid HMAC using an unexpired secret automatically gain access to every tenant? What mechanism decides?

## 12. Implementation Checklist

- [ ] Read **exactly one** `X-Signature` from a trusted HTTP parser; reject duplicates, ambiguous framing, and header injection.
- [ ] Each signing contract specifies **one** encoding, alphabet, padding, full tag length, and version; never auto-try other decoders/algorithms.
- [ ] Bound signature text length before decoding; validate ASCII/format and enforce round-trip canonical encoding.
- [ ] Decode signature into **`byte[]`**, requiring a **32-byte** full HMAC-SHA256 tag; never let callers choose prefix lengths.
- [ ] Reconstruct canonical request from actual received **method, raw URI/query, signed headers, and body bytes/digest**; matching LF, UTF-8, and field ordering.
- [ ] Server selects the secret matching client ID/key ID per policy and key rotation; check key status, audience, route scope, and validity period.
- [ ] Compute expected HMAC-SHA256 from shared secret and canonical bytes, comparing **two full 32-byte tags** via `MessageDigest.isEqual`.
- [ ] Never use `String.equals` on Base64 text, early-return byte loops, `Arrays.copyOf(expected, supplied.length)`, or unkeyed SHA-256 instead of HMAC.
- [ ] Return consistent authentication errors, protect logs, and evaluate pipeline-wide timing/side channels rather than a single comparison call.
- [ ] Claim nonce **only after valid MAC**; shared atomic store with TTL covering the timestamp window, tested under concurrent replays.
- [ ] Enforce signed idempotency keys for side-effecting operations; HTTPS and rate limiting to prevent abuse.
- [ ] Test tampering first/last tag bytes, short tags, wrong encodings, malformed/duplicate headers, HTTP/1.1 ↔ HTTP/2 proxies, raw URI rewrites, and revoked keys.
- [ ] After authentication, enforce **authorization by method/action/tenant/resource**; never auto-allow solely because signatures match.

**Key takeaway:** **Comparing the signature** is neither comparing Base64 strings nor accepting an arbitrary client-chosen HMAC prefix. The proper sequence is **strict parse → decode tag per contract → recompute HMAC from actual received canonical request → compare full tags with `MessageDigest.isEqual` → replay protection and authorization**. A safe comparison is meaningful only when signing scope, secret provenance, and request semantics align across client, gateway, verifier, and backend.
