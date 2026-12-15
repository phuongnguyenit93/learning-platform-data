# `MessageDigest.isEqual` in Constant-Time Comparison When Verifying HMAC Requests

## Learning Objectives

After this lesson, you can:

- Explain the **timing side-channel** in the signature comparison step and why comparisons that stop immediately at the first mismatched byte should be avoided.
- Properly use Java’s static **`MessageDigest.isEqual(byte[], byte[])`** method to compare **binary HMAC tags** rather than encoded signature strings.
- Distinguish the scope of **constant-time comparison** from the inaccurate claim that **the entire HTTP authentication endpoint runs in constant time**.
- Build the sequence **format check → canonical Base64URL decode → tag length verification → server canonical request HMAC computation → `MessageDigest.isEqual`**.
- Recognize why a **full-length 32-byte HMAC-SHA256 tag** must be required, avoiding truncated signatures or out-of-contract encoding conversions.
- Write Java 17+ code to compute/verify HMACs, look up keys scoped to the proper client/environment, check timestamp/nonce, establish a principal after verification, and keep **authorization** independent.
- Design test cases for mismatched first/last tag bytes, length mismatches, noncanonical Base64URL, replay, key rotation, proxy rewrites, and verifier/backend discrepancies.

**Context:** This lesson belongs to the **Constant-time comparison** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers HTTP request authentication using a **shared secret** and a **canonical request** spanning method, URI, and headers/body per a signing contract; it also covers HMAC verification, replay protection with timestamp/nonce, key rotation management, proxy/gateway testing, and separating authentication from authorization. This lesson’s direct focus is **`MessageDigest.isEqual`** at the HMAC tag comparison step—an essential step that cannot replace the remaining controls.

> The `hmac-ct-v1` contract, header names, and endpoints in this lesson are **self-defined examples**, not a universal HTTP authentication standard.

## 1. Why Can Signature Comparison Leak Timing Information?

The server receives an HTTP request accompanied by a client-supplied HMAC signature. After building the canonical request and recomputing the HMAC from the shared secret, the server must decide:

```text
expectedTag = HMAC-SHA256(secretKey, canonicalRequestBytes)
receivedTag = Base64URL_Decode(X-Signature)

authenticated = (expectedTag == receivedTag)
```

Here `==` means **the two byte sequences have equal values**, not Java’s reference `==` operator on `byte[]`. If the comparison function **returns immediately upon hitting the first differing byte**, execution time can depend on the length of the **matching prefix** between the two sequences.

Example of a naive comparison:

```java
// DO NOT use to verify secret signatures.
static boolean earlyExitEqual(byte[] expected, byte[] supplied) {
    if (expected.length != supplied.length) return false;
    for (int i = 0; i < expected.length; i++) {
        if (expected[i] != supplied[i]) {
            return false; // Stops at the first mismatched byte.
        }
    }
    return true;
}
```

Given two 32-byte tags:

```text
Case A: wrong at byte 1   -> loop runs very few iterations
Case B: wrong at byte 31  -> loop runs many more iterations
Case C: all 32 bytes match -> loop scans to completion
```

If an attacker can send many timed requests and filter out noise, prefix-dependent differences can provide a **side-channel signal**. Whether exploitation succeeds in a specific HMAC API depends on the system, network noise, rate limits, query budget, and other factors; you should **not** assume an early-exit comparison alone suffices for an attacker to recover a full HMAC tag. Even so, avoiding comparison branches dependent on the mismatched byte’s position is a cheap and sound defensive measure.

### A Timing Side-Channel Is Not “Decrypting HMAC”

HMAC-SHA256 remains a secret-keyed MAC: an observer cannot **decrypt the tag** to obtain the secret. The risk here is that **the comparison implementation** can reveal information about the expected tag or produce observable differences. Cryptographic unforgeability does not automatically protect every implementation detail against side channels.

## 2. What Is `MessageDigest.isEqual`?

The JDK provides the static method:

```java
public static boolean MessageDigest.isEqual(
        byte[] digesta,
        byte[] digestb)
```

It accepts **two byte arrays** and returns `true` if both sequences have identical contents, or `false` otherwise. Despite living on `MessageDigest`, this method **does not compute SHA-256** and **does not verify an HMAC by itself**; it only compares already-computed bytes.

Usage in a verifier:

```java
byte[] expected = mac.doFinal(canonicalRequestBytes);
byte[] received = Base64.getUrlDecoder().decode(signatureText);

boolean valid = MessageDigest.isEqual(expected, received);
```

**In HTTP authentication, the snippet above is insufficient:** you must verify that `signatureText` matches grammar, byte count, canonical Base64URL, look up the right key, and handle replay/authorization. Only once those prerequisites are verified does the tag comparison outcome become meaningful.

### Why Choose This API

`MessageDigest.isEqual` is the JDK’s built-in byte-comparison primitive, designed for scenarios that require limiting content-dependent timing leaks when comparing digests/tags. It **prevents developers from writing custom comparison loops**, which easily introduce early `return false` branches or unexpected compiler optimizations.

Points to understand accurately:

- For full HMAC-SHA256, **`expected` must have a fixed length of 32 bytes**. `received` must likewise be required to be exactly 32 bytes before comparing.
- The timing of the overall method and pipeline **is not guaranteed to be independent of length, `null` values, format errors, or other branches**. Thus, you cannot call the whole endpoint “constant-time” simply for using this API.
- Exact bytecode/JIT/provider behavior depends on the runtime version; do not write absolute latency promises like “every request takes exactly N nanoseconds.”
- Use `MessageDigest.isEqual` only for **byte[] results**, not for `String` values or comparing keys by converting them to text.

### Comparing Common Java Approaches

| Comparison Method | Example | Suitable for Comparing HMAC Tags? |
|---|---|---|
| `==` operator on arrays | `expected == received` | **No**; compares object references, not contents |
| `Arrays.equals(byte[], byte[])` | `Arrays.equals(a, b)` | Not an API to rely on for MAC anti-timing-leakage properties |
| `String.equals` | `hexA.equals(hexB)` | Not a MAC comparison primitive; also carries encoding/format risks |
| Manual loop returning `false` immediately | `if (a[i] != b[i]) return false` | **No**; timing depends on mismatch position |
| Manual XOR across all bytes | `diff \|= a[i] ^ b[i]` | May avoid early exit, but easy to mishandle length/null and hard to guarantee under JIT/optimizers |
| **`MessageDigest.isEqual`** | `MessageDigest.isEqual(expected, received)` | **Recommended** after validating format and length |
| Specialized library API | Vetted constant-time compare primitive | Also usable if provided by the ecosystem and clearly documented |

**Do not use `MessageDigest.isEqual` as an excuse to skip length checks.** Some length-mismatch or null cases may themselves be handled differently; in this protocol, HMAC tag length is **public, fixed information**, so validate length first and then compare two 32-byte arrays.

## 3. Comparing **Tag Bytes** or Signature Strings?

HMAC-SHA256 outputs **32 binary bytes**. An HTTP header should carry them as ASCII text, such as **unpadded Base64URL**.

```text
Client:
    rawTag (32 bytes)
         |
         v
    Base64URL without padding
         |
         v
    X-Signature: <43 ASCII characters>

Server:
    X-Signature text
         |
         v
    Parse grammar + Base64URL decode + canonical check
         |
         v
    receivedTag (32 bytes)
         |
         v
    MessageDigest.isEqual(expectedTag, receivedTag)
```

For 32-byte HMAC-SHA256:

| Representation | Length | Typical Characteristics |
|---|---:|---|
| Raw HMAC tag | **32 bytes** | Arbitrary bytes, not UTF-8 text |
| Lowercase hex | 64 chars | `0-9a-f` |
| Padded Base64 | 44 chars | May contain `+`, `/`, `=` |
| **Unpadded Base64URL** | **43 chars** | Only `A-Z`, `a-z`, `0-9`, `-`, `_` |

Each contract must select **one wire format**. In this lesson, `hmac-ct-v1` mandates unpadded Base64URL; hex, padded Base64, and URL-encoded tags **must not be auto-accepted** as fallback formats.

### Why Not Compare Strings Directly?

`String.equals` has no security goal for MAC comparison. Moreover, a lenient Base64URL decoder may accept **multiple strings** representing **the same byte[]**, causing inconsistent request identification, logging, caching, or replay detection.

Therefore, the verifier needs to:

1. Reject strings violating alphabet/length rules.
2. Base64URL-decode to obtain the raw tag.
3. Require the raw tag to be **32 bytes**.
4. **Re-encode** the raw tag using unpadded Base64URL and require the re-encoded string to **equal the received string**.
5. Compute the expected HMAC using the appropriate key.
6. Call **`MessageDigest.isEqual(expectedTag, receivedTag)`**.

Using `String.equals` in the **re-encode format check** is acceptable: it compares **the public representation sent by the client itself**, not a secret-derived expected MAC. After parsing, use byte comparison strictly for the MAC.

## 4. **Canonical** Base64URL Decoding and Length Checks

Using only the regex `[A-Za-z0-9_-]{43}` is **not enough** to prove a string is the canonical encoding of 32 bytes.

### Noncanonical Pad Bits

A 32-byte block of all `0x00` encodes to **43 `A` characters** in unpadded Base64URL. Because the byte count is not divisible by 3, the final Base64URL character carries only part of its bits as data; the remaining pad bits must be 0 under canonical encoding rules.

A decoder allowing nonzero pad bits can decode both:

```text
"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"  // 43 'A's
"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAB"  // 42 'A's + 'B'
```

into the same 32 bytes. The second string is **noncanonical**. Re-encoding after decoding and checking `String.equals` rejects the variant. The strings in this example **must not be treated as valid signatures** for any request merely because they match the syntax.

### Minimal Java Parser Dedicated to the Tag

```java
import java.util.Base64;
import java.util.regex.Pattern;

final class HmacTagFormat {
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    static byte[] decode(String value) {
        if (value == null || !SIGNATURE.matcher(value).matches()) {
            throw new IllegalArgumentException("Invalid signature format");
        }

        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException invalidEncoding) {
            throw new IllegalArgumentException("Invalid Base64URL");
        }

        if (tag.length != 32 ||
                !ENCODER.encodeToString(tag).equals(value)) {
            throw new IllegalArgumentException("Noncanonical HMAC tag");
        }
        return tag;
    }
}
```

The method returns **`byte[]`** and does not yet verify whether the tag matches the request. The `X-Signature` field must also be ensured to **appear only once** at the HTTP adapter. If a proxy merges two comma-separated strings, or both `X-Signature` and `x-signature` arrive, reject instead of picking the first or last value.

### Why Require All 32 Bytes?

A dangerous verifier might allow:

```java
// WRONG: accidentally accepts 1-byte, 2-byte, ... signatures if prefix matches.
boolean acceptsPrefix(byte[] expected, byte[] received) {
    for (int i = 0; i < received.length; i++) {
        if (expected[i] != received[i]) return false;
    }
    return true;
}
```

If a 1-byte tag is allowed, the probability of **guessing that tag** is roughly `1/256` per attempt in an ideal model—far too weak. With a full 32-byte HMAC-SHA256 tag, randomly guessing a tag is infeasible as long as the key stays secret and implementation is sound. Even so, never use probability numbers as an excuse to omit rate limiting and threat modeling.

**Rule for this lesson:** always require **full-length 32-byte HMAC-SHA256** and reject truncated tags. Any protocol intentionally using truncated tags must define a **fixed**, sufficiently strong length and explicit comparison rules; never let the client pick the length accepted by the verifier.

## 5. Where Does `MessageDigest.isEqual` Sit in the Verification Pipeline?

Constant-time comparison is only **a near-final step of authentication**, not the entry point.

```mermaid
flowchart TD
    A["HTTP request arrives at ingress"] --> B["HTTP parsing/limits<br/>reject duplicate or invalid headers"]
    B --> C["Read X-Signature<br/>format + canonical Base64URL decode"]
    C --> D["Validate timestamp format/window<br/>untrusted until MAC passes"]
    D --> E["Look up key by env/clientId/keyId/audience"]
    E --> F["Independently build canonical bytes from actual request"]
    F --> G["HMAC-SHA256 with proper secret"]
    G --> H["MessageDigest.isEqual<br/>expected 32B vs received 32B"]
    H --> I{"Tags equal?"}
    I -- No --> J["Reject authentication"]
    I -- Yes --> K["Atomic claim nonce<br/>shared replay store"]
    K --> L{"Nonce still fresh?"}
    L -- No --> M["Reject replay"]
    L -- Yes --> N["Create authenticated principal"]
    N --> O["Backend authorization + idempotency"]
```

At every branch:

- **Invalid format**: can be rejected early without computing HMAC. This makes total time for malformed requests differ from valid ones; it does not contradict the goal of limiting leaks of *expected HMAC tag contents* during comparison.
- **Nonexistent/revoked key**: must not pass just because a tag looks valid. Return a generic public error without disclosing details that help enumerate accounts or keys.
- **Invalid HMAC**: reject before claiming the nonce or creating a principal.
- **Duplicate nonce**: HMAC may be valid, yet the request must still be blocked for replay protection.
- **Whether the principal is authorized**: decided by the backend after authentication, not by the outcome of `isEqual`.
- **Proxy rewrite**: if the method/URI/Host/body signed by the verifier differs from what the backend executes, using `isEqual` properly **still does not fix a wrong-canonical-context vulnerability**.

### Security Is Not Just About Comparison

An API can execute `MessageDigest.isEqual` accurately and remain insecure if it:

- Signs the body while omitting method, URI, resource, or controlling headers.
- Looks up secrets by `keyId` without checking client/environment, causing cross-tenant key confusion.
- Uses client-sent `X-Forwarded-Host` to build the authority.
- Omits timestamp/nonce from signing or lacks a shared nonce store.
- Accepts revoked keys or lacks authorization.
- Verifies signatures with a client-supplied 4-byte tag or parses duplicate headers inconsistently.

Hence, **constant-time comparison is one specific defensive layer, not “a single line of code that secures the entire endpoint.”**

## 6. Building a Canonical Request So Tag Comparison Is Meaningful

An HMAC tag authenticates only the bytes that client and server feed into the computation. The sample `hmac-ct-v1` contract uses an order-creation endpoint:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-2026-001
X-Client-Id: partner-17
X-Key-Id: k2
X-Timestamp: <unix-seconds>
X-Nonce: <base64url-nonce-128-bit>
X-Signature: <base64url-hmac-sha256>

{"orderId":"O-42","amount":120000}
```

`<...>` strings are **placeholders**, not real sendable signatures. The body is assumed to have no trailing newline.

| Position | Canonical Line | Reason |
|---|---|---|
| 1 | `hmac-ct-v1` | Binds version and usage context |
| 2 | `POST` | Prevents signature reuse across methods |
| 3 | `/v1/orders` | Binds target URI; profile disallows queries |
| 4 | `host:api.example.test` | Binds public authority verified by ingress |
| 5 | `content-type:application/json` | Binds body interpretation |
| 6 | `idempotency-key:order-2026-001` | Prevents changing deduplication key while keeping tag |
| 7 | `x-client-id:partner-17` | Binds client claim into HMAC |
| 8 | `x-key-id:k2` | Binds secret version |
| 9 | `x-timestamp:<unix-seconds>` | Prevents tampering with request time |
| 10 | `x-nonce:<base64url-nonce>` | Prevents tampering with nonce prior to replay gate |
| 11 | `body-sha256:<base64url-digest>` | Binds tag to SHA-256 of **raw body bytes** |

**Byte-level rule:** join lines with LF (`0x0A`) **with no trailing LF**, UTF-8 encode without BOM, compute HMAC-SHA256 over those bytes, and encode the 32-byte tag as unpadded Base64URL. Exclude `X-Signature` itself from the canonical string to avoid self-reference.

```text
hmac-ct-v1
POST
/v1/orders
host:api.example.test
content-type:application/json
idempotency-key:order-2026-001
x-client-id:partner-17
x-key-id:k2
x-timestamp:<unix-seconds>
x-nonce:<base64url-nonce>
body-sha256:<base64url-sha256-raw-body>
```

**Point to preserve:** the server builds these lines itself from **the actual received request** and trusted ingress-established metadata, never using a canonical string sent by the client. If the backend uses queries or other business signed headers, include them in a signing contract version or reject anything outside an allowlist.

## 7. Java 17+: Verifier With `MessageDigest.isEqual` in the Right Place

The full example below narrows the profile so learners clearly see the sequence **format → scoped key → canonical bytes → HMAC → byte compare → replay → principal**.

Note that `NonceStore` and `KeyStore` are interfaces; `main` uses an in-memory fixture to exercise the core path—**never use an in-memory nonce set in multi-replica production**.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.Optional;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacConstantTimeVerifier {
    private static final String VERSION = "hmac-ct-v1";
    private static final String HOST = "api.example.test";
    private static final String TARGET = "/v1/orders";
    private static final String AUDIENCE = "orders-api";
    private static final int MAX_BODY = 16 * 1024;
    private static final long SKEW = 300;
    private static final long NONCE_TTL = 601;

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");
    private static final Pattern TIMESTAMP =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern NONCE =
            Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern SIGNATURE =
            Pattern.compile("[A-Za-z0-9_-]{43}");
    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();

    private HmacConstantTimeVerifier() {}

    // The HTTP adapter must have rejected duplicate headers and captured the
    // true public Host/raw body; copy body to prevent mutation after snapshot.
    public record RequestSnapshot(
            String method, String rawTarget, String publicHost,
            String contentType, String idempotencyKey,
            String clientId, String keyId,
            String timestamp, String nonce, byte[] body) {
        public RequestSnapshot {
            if (body == null) {
                throw new IllegalArgumentException("Missing body");
            }
            body = body.clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    public record KeyRecord(
            String environment, String clientId, String keyId,
            String audience, String principal, boolean mayVerify,
            byte[] secret) {
        public KeyRecord {
            if (secret == null) {
                throw new IllegalArgumentException("Missing secret");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public interface KeyStore {
        Optional<KeyRecord> find(
                String environment, String clientId,
                String keyId, String audience);
    }

    // Production: atomic insert-if-absent + TTL, shared across replicas.
    public interface NonceStore {
        boolean claim(String scope, String nonce, long ttlSeconds);
    }

    private static byte[] decodeCanonicalBase64Url(
            String text, Pattern grammar, int exactBytes) {
        if (text == null || !grammar.matcher(text).matches()) {
            throw new IllegalArgumentException("Invalid encoding grammar");
        }
        final byte[] bytes;
        try {
            bytes = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Bad Base64URL value");
        }
        if (bytes.length != exactBytes ||
                !B64.encodeToString(bytes).equals(text)) {
            throw new IllegalArgumentException("Noncanonical encoding");
        }
        return bytes;
    }

    private static void validateSignedFields(RequestSnapshot r) {
        if (r == null ||
                !"POST".equals(r.method()) ||
                !TARGET.equals(r.rawTarget()) ||
                !HOST.equals(r.publicHost()) ||
                !"application/json".equals(r.contentType()) ||
                r.idempotencyKey() == null ||
                !ID.matcher(r.idempotencyKey()).matches() ||
                r.clientId() == null ||
                !ID.matcher(r.clientId()).matches() ||
                r.keyId() == null ||
                !ID.matcher(r.keyId()).matches() ||
                r.timestamp() == null ||
                !TIMESTAMP.matcher(r.timestamp()).matches() ||
                r.body().length == 0 ||
                r.body().length > MAX_BODY) {
            throw new IllegalArgumentException("Invalid signed request");
        }
        decodeCanonicalBase64Url(r.nonce(), NONCE, 16);
    }

    public static byte[] canonicalBytes(RequestSnapshot r)
            throws GeneralSecurityException {
        validateSignedFields(r);
        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(r.body());

        String canonical = String.join("\n",
                VERSION,
                "POST",
                TARGET,
                "host:" + r.publicHost(),
                "content-type:" + r.contentType(),
                "idempotency-key:" + r.idempotencyKey(),
                "x-client-id:" + r.clientId(),
                "x-key-id:" + r.keyId(),
                "x-timestamp:" + r.timestamp(),
                "x-nonce:" + r.nonce(),
                "body-sha256:" + B64.encodeToString(digest));

        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] expectedTag(
            byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonicalBytes(r)); // 32 bytes.
    }

    // Only for building client/test fixtures; never call to sign
    // an unauthenticated request in a production verifier.
    public static String signForTest(byte[] secret, RequestSnapshot r)
            throws GeneralSecurityException {
        return B64.encodeToString(expectedTag(secret, r));
    }

    public static Optional<String> authenticate(
            RequestSnapshot received, String encodedSignature,
            String serverEnvironment, Clock clock,
            KeyStore keyStore, NonceStore nonceStore)
            throws GeneralSecurityException {

        final byte[] suppliedTag;
        try {
            validateSignedFields(received);
            suppliedTag = decodeCanonicalBase64Url(
                    encodedSignature, SIGNATURE, 32);
        } catch (IllegalArgumentException invalidFormat) {
            return Optional.empty();
        }

        final long timestamp;
        try {
            timestamp = Long.parseLong(received.timestamp());
        } catch (NumberFormatException invalidTimestamp) {
            return Optional.empty();
        }

        long now = clock.instant().getEpochSecond();
        if (timestamp < now - SKEW || timestamp > now + SKEW) {
            return Optional.empty();
        }

        // Server dictates environment/audience; client headers only
        // supply an untrusted lookup selector.
        Optional<KeyRecord> candidate = keyStore.find(
                serverEnvironment, received.clientId(),
                received.keyId(), AUDIENCE);
        if (candidate.isEmpty()) {
            return Optional.empty();
        }
        KeyRecord key = candidate.get();
        if (!key.mayVerify() ||
                !serverEnvironment.equals(key.environment()) ||
                !AUDIENCE.equals(key.audience()) ||
                !received.clientId().equals(key.clientId()) ||
                !received.keyId().equals(key.keyId()) ||
                key.principal() == null) {
            return Optional.empty();
        }

        // HMAC comparison section: runs only on tags of equal 32-byte length.
        byte[] expected = expectedTag(key.secret(), received);
        if (!MessageDigest.isEqual(expected, suppliedTag)) {
            return Optional.empty();
        }

        // Do not let an attacker burn nonces using a forged signature.
        String replayScope = serverEnvironment + "|" + AUDIENCE +
                "|" + key.clientId();
        if (!nonceStore.claim(replayScope, received.nonce(), NONCE_TTL)) {
            return Optional.empty();
        }

        // Only now may an authenticated principal be created;
        // the backend STILL must perform separate authorization.
        return Optional.of(key.principal());
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret); // Demo provisioning.
        byte[] nonceBytes = new byte[16];
        new SecureRandom().nextBytes(nonceBytes);

        Clock clock = Clock.systemUTC();
        RequestSnapshot request = new RequestSnapshot(
                "POST", TARGET, HOST, "application/json",
                "order-2026-001", "partner-17", "k2",
                Long.toString(clock.instant().getEpochSecond()),
                B64.encodeToString(nonceBytes),
                "{\"orderId\":\"O-42\",\"amount\":120000}"
                        .getBytes(StandardCharsets.UTF_8));

        KeyStore store = (env, clientId, keyId, audience) ->
                "production".equals(env) &&
                "partner-17".equals(clientId) &&
                "k2".equals(keyId) &&
                AUDIENCE.equals(audience)
                ? Optional.of(new KeyRecord(
                        env, clientId, keyId, audience,
                        "partner-17", true, secret))
                : Optional.empty();

        // In-memory fixture is atomic within 1 process,
        // but has NO TTL and is NOT shared across replicas.
        Set<String> seen = ConcurrentHashMap.newKeySet();
        NonceStore nonces = (scope, nonce, ttlSeconds) ->
                seen.add(scope + "|" + nonce);

        String signature = signForTest(secret, request);
        if (!"partner-17".equals(authenticate(
                request, signature, "production", clock, store, nonces)
                .orElse(null))) {
            throw new AssertionError("Valid HMAC rejected");
        }

        // A valid HMAC tag is still blocked if the nonce is replayed.
        if (authenticate(request, signature, "production",
                clock, store, nonces).isPresent()) {
            throw new AssertionError("Replay accepted");
        }

        RequestSnapshot modified = new RequestSnapshot(
                request.method(), request.rawTarget(),
                request.publicHost(), request.contentType(),
                request.idempotencyKey(), request.clientId(),
                request.keyId(), request.timestamp(), request.nonce(),
                "{\"orderId\":\"O-42\",\"amount\":999999}"
                        .getBytes(StandardCharsets.UTF_8));

        if (authenticate(modified, signature, "production",
                clock, store, nonces).isPresent()) {
            throw new AssertionError("Modified body accepted");
        }

        System.out.println("Constant-time HMAC comparison: PASS");
    }
}
```

### Why Does the Code Pin the Length Before Comparing?

- `SIGNATURE` accepts only 43 characters in the unpadded Base64URL alphabet.
- `decodeCanonicalBase64Url` requires decoding to **32 bytes**, and re-encoding must equal the received text.
- `HmacSHA256` produces a **32-byte expectedTag**.
- `MessageDigest.isEqual(expected, suppliedTag)` only handles **two fixed-length tags**, never accepting a 1–31-byte prefix.

Thus the comparison problem is reduced to **a pair of fixed-length byte sequences**. Malformed formats are eliminated beforehand—tag length and alphabet are public information; **there is no need** to spend HMAC resources on arbitrary garbage strings.

### What the Code Does Not Automatically Guarantee

The `HmacConstantTimeVerifier` class does not parse HTTP network bytes. The `RequestSnapshot` built by the HTTP adapter must reflect the real received request **after rejecting duplicate headers, conflicting Hosts, method overrides, and parser ambiguities**. The class also does not implement a distributed nonce store, key revocation propagation, rate limiting, internal mTLS, business idempotency, or authorization. `KeyRecord` clones the secret to reduce accidental mutation in the example, yet does not replace a secret manager/KMS and production raw-key policies.

Do not infer that `MessageDigest.isEqual` makes **key lookup**, **Base64 decoding**, or **HTTP response timing** constant-time. If an application’s threat model requires hiding key/tenant existence or finer timing behavior, evaluate **the full pipeline** and apply appropriate additional controls.

## 8. Proper Comparison Over a Wrong Canonical Request Is Still Dangerous

For instance, a client signs:

```text
POST
/v1/orders?tenant=A
body-sha256:<digest>
```

while the verifier computes HMAC over `POST /v1/orders` and drops the `tenant` query parameter. If the backend uses `tenant=A` or `tenant=B` to choose where to create the order, an attacker can alter the query while **`MessageDigest.isEqual` still returns `true`** because **both expected and supplied tags still match a canonical message missing the modified field**.

Another example: the gateway verifies `Host: api.example.test`, yet the backend routes using a client-supplied `X-Forwarded-Host`. A passing tag comparison **does not prove** the backend acted on the protected destination.

### Invariants That Must Be Proved

```text
Method signed by verifier       == method executed by backend
Request target signed by verifier == resource/route handled by backend
Public Host signed by verifier  == public audience verified by gateway
Signed headers verified         == semantics used by backend
Raw body hashed by verifier     == representation parsed by handler
Verified client/key ID          == owner of key record creating principal
```

Here `==` denotes alignment **under the canonicalization contract**, not necessarily byte-for-byte across hops that performed valid rewrites. There must be a clear definition of data before and after rewrites and a trusted channel passing that context. If the infrastructure cannot prove alignment, **fail closed**.

### Proxy/Gateway Scenarios to Test

| Scenario | Risk Outside Tag Comparison | Mitigation |
| --- | --- | --- |
| Proxy rewrites path/prefix | Verifier and backend use different URIs | Verify before rewrite or preserve trusted original target |
| Public `Host` → internal Host | Canonical host mismatch | Trusted public authority context |
| Client-declared `X-Forwarded-Host` | Wrong host used, wrong routing | Strip/overwrite at trusted proxy |
| Duplicate `X-Signature` | Parsers differ on first/last wins | Reject at ingress |
| HTTP/2 `:authority` differs from `Host` | Routing/canonical meaning diverges | Reject conflict per policy |
| JSON body reserialized | Raw body SHA-256 differs | Lock down exact body bytes and signed Content-Type |
| Encoded slash/percent decoding | Router resolves different resource | Clear URI grammar; reject ambiguity |
| Ambiguous `Content-Length`/`Transfer-Encoding` | HTTP request smuggling | Consistent HTTP framing policy at edge |
| Unsigned `Idempotency-Key` header | Key can be swapped after signing | Include business fields in canonical request |
| Backend trusts self-declared `X-Authenticated-Principal` | Authentication bypass | Overwrite internal headers and secure the hop |

This is why a unit test that merely calls `isEqual` on two arrays **does not prove** an HTTP application is adequately protected.

## 9. System-Wide Timing Leaks: The Boundary of “Constant Time”

Suppose an endpoint has these branches:

```text
If signature format is invalid    -> reject after 0 HMAC steps
If key ID does not exist          -> reject after key lookup
If key ID exists, wrong tag       -> compute HMAC then reject
If tag valid, old nonce           -> compute HMAC, query nonce, then reject
If tag valid, fresh nonce         -> proceed to backend authorization
```

Response latency can differ significantly across these branches **even when comparing tags with `MessageDigest.isEqual`**. This does not mean the comparison method is broken; it confirms its goal is narrower than **end-to-end constant time**.

System-level measures to consider:

1. **A single generic public authentication error** for nonexistent keys, wrong MACs, or revoked keys when distinguishing them enables enumeration. Never leak HMAC prefixes, key metadata, or secret values.
2. **Rate and attempt limits** scoped appropriately by client/source/tenant to curb brute force, key probing, and CPU abuse of HMAC parsing.
3. **Controlled caching/key lookups**: avoid branches returning sensitive details or glaring latency skews by key existence when the threat model requires reducing enumeration. Do not treat a dummy key as proof that “every branch is constant-time.”
4. **Input size limits** before HMAC: bodies, headers, queries, and signatures must not trigger unbounded CPU/RAM allocations.
5. **Do not return detailed timings** or log secrets. Aggregate and filter metrics; logs must never contain raw secrets or private bodies.
6. **Evaluate the real JDK/provider/runtime** for strict side-channel requirements, as GC/JIT/schedulers/CPU caches and networks all create differences and noise.
7. **TLS and network trust boundaries**: protect credentials/metadata in transit; HMAC does not replace TLS, nor does it fix HTTP request smuggling.
8. **Do not use a “fixed sleep” as the sole fix**: added delays suffer from jitter, hurt throughput, and fail to eliminate differences across every branch. Fix the leak source and apply defense in depth.

**Technical conclusion:** `MessageDigest.isEqual` is the proper API choice for **comparing tag bytes**, whereas claiming “every request’s latency is completely independent of secret data” requires much broader analysis and testing.

## 10. Functional Testing Matters More Than Isolated Timing Benchmarks

A flawed practice is running a few hundred iterations and declaring a comparison function “definitely constant-time” because two averages look close. Timing microbenchmarks on the JVM are affected by JIT warm-up, garbage collection, CPU scaling, schedulers, noise, and data caches; black-box testing cannot easily prove the constant-time property.

Separate testing into three layers:

### 10.1. Functional Content Unit Tests

```java
import java.security.MessageDigest;
import java.util.Arrays;

byte[] expected = new byte[32];
byte[] identical = expected.clone();

byte[] wrongFirst = expected.clone();
wrongFirst[0] = 1;
byte[] wrongLast = expected.clone();
wrongLast[31] = 1;
byte[] truncated = Arrays.copyOf(expected, 31);

assert MessageDigest.isEqual(expected, identical);
assert !MessageDigest.isEqual(expected, wrongFirst);
assert !MessageDigest.isEqual(expected, wrongLast);
assert !MessageDigest.isEqual(expected, truncated);
```

This snippet verifies **equality semantics**, not timing. Some test runners do not enable assertions unless `-ea` is passed; use your testing framework’s assertion methods in production codebases.

### 10.2. Format Tests Before HMAC Comparison

Verify:

- 43 unpadded Base64URL characters decode to 32 bytes.
- 44-character strings with `=`, standard Base64 with `+`/`/`, and 64-character hex are rejected per contract.
- Strings decoding to 31 or 33 bytes are rejected without comparing as shortened signatures.
- Strings with noncanonical pad bits (`42 'A's + 'B'` from earlier) are rejected after re-encoding.
- Missing/duplicate `X-Signature` headers, CR/LF, leading/trailing whitespace, and merged values are rejected at parser/ingress.
- On format errors, the system never invokes a fallback path using `String.equals`, `Arrays.equals`, or truncated expected tags.

### 10.3. HTTP Verification Integration Tests

Send real HTTP requests through gateway/verifier/backend to prove signatures are accepted **only when the full tag matches and all signed semantics align**. Test key rotation, timestamps, nonces, HTTP/1.1 to HTTP/2 paths, proxy rewrites, and authorization. Timing benchmarks are **supplementary evaluation activities** per the threat model, never replacements for these functional tests.

## 11. Replay, Key Rotation, Idempotency, and Authorization Remain Separate Steps

### Timestamp and Nonce

An HMAC tag will pass `MessageDigest.isEqual` every time someone replays **the exact signed request**. Without a replay policy, the same request can be accepted repeatedly.

- `X-Timestamp` and `X-Nonce` must reside inside the HMAC-protected canonical request.
- The server checks the timestamp within a defined window (e.g., ±300 seconds) against a synchronized clock.
- Only **after a valid HMAC**, record the nonce in a shared nonce store using **atomic insert-if-absent** scoped by principal/client—never check-then-write in two separate steps.
- TTL must cover the entire window during which a signed-timestamp request remains valid.
- Sensitive endpoints should **fail closed** when the nonce store is unavailable.
- Sending a new request with a fresh nonce is a new action under replay policy; it does **not** replace business idempotency.

### Key Rotation

Suppose a client transitions from `k1` to `k2`:

- Key records bind **clientId, keyId, environment, audience, state**.
- The verifier computes the expected HMAC using only the **secret of the properly scoped key**, never trying every secret in the system.
- During a bounded overlap period, tags for both `k1` and `k2` can verify under permitted states.
- Once `k1` is revoked, requests using it must be rejected across all replicas, even if the tag matches.
- Never use `MessageDigest.isEqual` to “decide which key to pick” by trying all keys and choosing whichever matches.

**Compromised key:** an attacker can compute valid **new tags** for new requests. Constant-time comparison and nonce stores cannot stop key compromise; revocation/rotation and key-scope limits are required.

### Authentication Differs from Authorization

Suppose a valid client holding `partner-17`’s key signs a request targeting `partner-42`’s order. `MessageDigest.isEqual` can return `true` because that client itself produced a valid tag, yet the backend **must still reject** when the principal lacks permission on the target resource.

A signature only helps prove **possession of a properly scoped secret and integrity of signed fields**. It is not “admin permission” and does not replace object-level authorization, input validation, idempotency, or transactions.

## 12. Test Matrix for `MessageDigest.isEqual` in an HMAC Verifier

| Scenario | Input/Action | Expected Outcome |
|---|---|---|
| Identical 32-byte tags | `expected` and `received` share the same bytes | `isEqual` returns `true` |
| Wrong first byte | Flip byte 0 of tag | `false` |
| Wrong last byte | Flip byte 31 of tag | `false` |
| Wrong middle byte | Flip byte 15 of tag | `false` |
| 31-byte tag | Truncated signature | Reject **before** compare per protocol |
| 33-byte tag | Overlength tag | Reject format |
| Padded signature | 44-char Base64URL with `=` | Reject |
| Hex tag | 64 hex chars instead of 43 Base64URL chars | Reject per contract |
| Noncanonical pad bits | Decodes to same bytes but re-encodes differently | Reject format |
| Well-formed random tag | 43 chars, decodes to 32 bytes, HMAC mismatches | Reject authentication |
| Duplicate signature header | Two `X-Signature` headers, even differing only in case | Reject at HTTP parser |
| Wrong method | Sign `POST` then send `PUT` | Reject or HMAC mismatch |
| Wrong target | Change URI/resource after signing | Reject or HMAC mismatch |
| Modified header | Change `X-Client-Id`, `X-Key-Id`, `Idempotency-Key` | Key lookup fail or HMAC mismatch |
| Body changed by one byte | Modify JSON body while keeping old tag | HMAC mismatch |
| Different public Host | Gateway routes to unsigned authority | Reject or mismatch |
| Another client’s key | Claim client B while tag computed with secret A | Reject; do not create principal B |
| Revoked key | HMAC valid under old secret | Reject per key state |
| Sequential replay | Resend same timestamp/nonce/tag | First request passes gate, repeat blocked |
| Cross-replica replay | Two concurrent requests with same nonce | At most one request claims nonce |
| Expired timestamp | Valid tag but time outside window | Reject |
| Forged forwarding header | Client supplies `X-Forwarded-Host` | Does not affect trusted authority source |
| HTTP parser disagreement | Duplicate header/encoded path causes divergent interpretation | Reject before executing in wrong context |
| Valid MAC, wrong tenant | Client authenticated, target unauthorized | Authn pass, authz deny |
| Retry with new nonce | Resend POST with same signed Idempotency-Key | Backend idempotency avoids duplicate work |

### Invariants to Assert

1. **Format:** verifier accepts only one full HMAC-SHA256 encoding (32 bytes → 43 Base64URL chars).
2. **Cryptographic:** expected tag is computed via HMAC-SHA256 over **server-built canonical bytes**, with **properly scoped secret**.
3. **Comparison:** no early-exit/prefix comparison; use `MessageDigest.isEqual` on raw tag bytes.
4. **Replay:** valid HMAC does **not** permit an already-claimed nonce.
5. **Execution:** the request executed by the backend matches the signed semantics verified by the verifier.
6. **Authorization:** a verified principal can only perform actions permitted by the backend.

## 13. Practice Lab: Securing an Order-Creation Verifier

The `orders-api` system receives `POST /v1/orders` over HTTPS and an API gateway. Partners are provisioned HMAC-SHA256 shared secrets per `clientId` and `keyId`; the verifier runs three replicas; the nonce store is shared; and the backend serves multiple tenants.

**Exercise 1 — Fix an insecure comparison.** Start with a verifier using `Arrays.equals` or an early-exit loop. Switch to `MessageDigest.isEqual` after Base64URL decoding, enforcing full-length tags. Explain why `String.equals` on Base64URL strings is not the target choice for MAC comparison.

**Exercise 2 — Strict parser.** Define singleton `X-Signature` with regex `[A-Za-z0-9_-]{43}`, decode 32 bytes, and canonically re-encode. Write negative tests for padded signatures, hex tags, 42 `A`s + `B`, duplicate headers, and truncated tags.

**Exercise 3 — Sign the right request.** Design `hmac-ct-v1` including protocol version, method, raw target, public Host, Content-Type, Idempotency-Key, client/key IDs, timestamp/nonce, and raw body SHA-256. Lock down LF/UTF-8 with no trailing LF.

**Exercise 4 — Key store integration.** Use `(env, clientId, keyId, audience)` to look up a single key allowed to verify, without trying all keys; derive the principal from the key record **after the tag matches**.

**Exercise 5 — Replay and rotation.** Replay the exact signed request across two replicas; verify atomic nonce claiming allows only one. Rotate from `k1` to `k2`, revoke `k1`, and confirm no replica still accepts the revoked key.

**Exercise 6 — End-to-end through proxy.** Test Host rewrites, altered queries, duplicate headers, JSON reserialization, and HTTP/2 `:authority` differing from `Host`; prove the server only compares tags for **a canonical request matching the backend resource executed**.

**Exercise 7 — Authorization/idempotency.** Client A validly signs a request targeting B’s resource; the backend must deny. Client retries POST with a new nonce but the same signed Idempotency-Key; the backend does not create a duplicate order.

**Completion criteria:** ability to demonstrate **format parser → scoped expected HMAC → `MessageDigest.isEqual` on 32-byte tags → nonce gate → principal → authorization**. Learners must also articulate **limitations**: a MAC comparison that limits timing leaks **does not prove the entire endpoint is constant-time or fully secure**.

---

## Key Takeaways

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, **`MessageDigest.isEqual(expectedTag, receivedTag)`** is the appropriate Java choice for comparing **two fixed-length binary HMAC tags**, replacing early-exit or text comparisons. For HMAC-SHA256, validate **canonical unpadded Base64URL**, decode to **all 32 bytes**, compute the expected tag from the **server-side canonical request** and **client/environment-scoped secret**, and then compare bytes. Even when comparison passes, the request must still pass **timestamp/nonce replay protection**, **key rotation**, proxy/gateway testing, and **resource-level authorization**. `MessageDigest.isEqual` protects **the comparison step**; it does not automatically secure the entire HTTP system.
