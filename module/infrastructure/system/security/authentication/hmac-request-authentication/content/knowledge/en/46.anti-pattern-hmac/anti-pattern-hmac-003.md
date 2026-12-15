# Signing Without Covering the Body — An Anti-Pattern in HMAC HTTP Request Authentication

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, client and server share a **shared secret**. The client computes an HMAC authentication code over a **canonical request**; the server recomputes it using the corresponding secret and compares signatures. The signing contract may include the HTTP method, URI/path/query, selected headers, timestamp, nonce, and body. After authentication, the system still needs to verify the principal's permissions for the accessed resource.

A dangerous anti-pattern is **signing the method, URI, and a few headers without signing the body**. In this case, the signature only confirms the components included in the signing string. JSON, form, XML, binary upload payloads, or message payloads can be altered without the HMAC verifier detecting it, unless another properly designed integrity protection mechanism is in place.

For example: the server receives a transaction creation request, recomputes the HMAC successfully, and assumes the entire money transfer order was authenticated. In reality, if the signature does not cover the body, the signature **provides no protection** for fields inside the body such as amount, beneficiary account, or tenant.

After this lesson, learners will be able to:

- Describe accurately **what is and is not protected** when the body is absent from the canonical request.
- Construct a test case where the body is modified while keeping the HMAC valid to test for the vulnerability.
- Design a signing contract that binds the **SHA-256 digest of the exact body bytes** into the HMAC signature.
- Distinguish signature failures from timestamp/nonce failures, key rotation, gateway transformations, and authorization.
- Write a Java 17 verifier and JUnit 5 tests proving that any meaningful body change must be detected.
- Build a checklist for handling request bodies across Servlet, WebFlux, proxies/gateways, and streaming services.

> Scope: The **HMAC Anti-patterns** chapter focuses on the integrity of signed data. Contracts and headers in examples are illustrative. Do not apply a canonicalization format unilaterally without locking down rules across client, gateway, and verifier.

## 2. Failure Mechanism: Signature Remains Valid While Business Data Changes

### 2.1. Canonical Request Missing the Body

Suppose the client builds the signature from these four lines joined by LF bytes:

~~~text
POST
/v1/transfers
1795834800
nonce-a83c
~~~

The signature is computed as follows:

\[
\mathrm{signature} = \mathrm{HMAC\mbox{-}SHA256}(K,\ \mathrm{UTF8}(\mathrm{canonicalRequest}))
\]

However, the body **does not appear** in the canonical request:

~~~http
POST /v1/transfers HTTP/1.1
Content-Type: application/json
X-HMAC-Key-Id: merchant-a-k1
X-HMAC-Timestamp: 1795834800
X-HMAC-Nonce: nonce-a83c
X-HMAC-Signature: <valid-signature-for-method-uri-time-nonce>

{"toAccount":"trusted-beneficiary","amount":100000}
~~~

If an actor can modify the body **before the request is first accepted by the verifier**, the request can become:

~~~http
POST /v1/transfers HTTP/1.1
Content-Type: application/json
X-HMAC-Key-Id: merchant-a-k1
X-HMAC-Timestamp: 1795834800
X-HMAC-Nonce: nonce-a83c
X-HMAC-Signature: <same-valid-signature>

{"toAccount":"attacker-beneficiary","amount":900000}
~~~

Method, URI, timestamp, and nonce are unchanged, so the HMAC over the old four lines is also **unchanged**. If the verifier only checks those fields, the request can pass authentication and create a transaction different from the client's original intent.

This is a **missing data-to-MAC binding** issue, not an attack breaking the HMAC-SHA256 algorithm.

### 2.2. Why Other Controls Are Not Enough

| Control | Does it fix an unsigned body? | Analysis |
|---|---|---|
| HTTPS/TLS | Reduces tampering risk in transit protected by TLS, **does not replace** end-to-end HMAC binding | TLS may terminate at a gateway, service mesh, or intermediary allowed to alter requests |
| Timestamp | No | Only limits request age; a tampered body on an unexpired request still has a valid timestamp |
| Nonce | No | Prevents reusing an already-accepted nonce; a request tampered **before first acceptance** still has an unused nonce |
| Key rotation | No | Rotating secrets does not automatically add the body to the canonical request |
| Authorization | Not automatically | Can restrict operations, but does not prove the client signed **the exact payload** used by the handler |
| Body hash sent alongside but **unsigned** | Insufficient | An attacker can change both the body and the accompanying hash if the verifier only compares two values not protected by MAC |
| Body digest **inside the HMAC-signed canonical request** | Yes, within a proper contract | Changing body bytes alters the digest and breaks the signature, barring parse/verify flaws |

Do not conclude that any random attacker on the Internet can alter the body when the entire TLS path is secure. The attack scenario requires a **point capable of altering the request**: an abused TLS terminator/gateway, an untrusted internal service, a compromised client/proxy, or an unprotected data segment. End-to-end HMAC is used to verify integrity **across the trust boundaries it is designed to protect**.

## 3. From Anti-Pattern to a Signing Contract Covering the Body

### 3.1. Choosing a Stable Body Representation

A common solution: client and server both compute `SHA-256` over **the exact agreed body byte array**, then include that digest's hex string in the canonical request before computing HMAC.

\[
\begin{aligned}
\mathrm{bodyHash} &= \mathrm{hexLower}(\mathrm{SHA256}(\mathrm{bodyBytes}))\\
\mathrm{canonical} &= \mathrm{joinLF}(\mathrm{version},\mathrm{algorithm},\mathrm{keyId},\\
&\qquad\mathrm{method},\mathrm{canonicalTarget},\mathrm{contentType},\\
&\qquad\mathrm{timestamp},\mathrm{nonce},\mathrm{bodyHash})\\
\mathrm{signature} &= \mathrm{HMAC\mbox{-}SHA256}(K,\mathrm{UTF8}(\mathrm{canonical}))
\end{aligned}
\]

SHA-256 here is an **unkeyed digest**; authenticity comes from the HMAC over the entire canonical request containing that digest. Do not treat attaching an unsigned `X-Body-SHA256` as equivalent to signing the body.

Illustrative signing contract `hmac-v1`:

| Component | Illustrative rule |
|---|---|
| Version | Literal `HMAC-REQ-V1`; accept only registered versions |
| Algorithm | `HMAC-SHA256`; permitted by credential policy, never trust arbitrary headers |
| Credential | `keyId` maps to an active secret and principal |
| Method | ASCII uppercase, e.g., `POST` |
| Target | Path and query canonicalized consistently per contract |
| Content-Type | Fixed normalized value actually used by handler; in example `application/json` |
| Timestamp | UTC epoch seconds, verbatim in signing string |
| Nonce | Sufficiently random string unique per credential/client |
| Body digest | `lowercase hex SHA-256` of exact body bytes read by verifier |
| HMAC tag | Full 32-byte HMAC-SHA256 encoded as 64 lowercase hex chars |
| Separator | Single LF byte between lines; no trailing LF |

The signing string for a request with a JSON body looks like:

~~~text
HMAC-REQ-V1
HMAC-SHA256
merchant-a-k1
POST
/v1/transfers
application/json
1795834800
nonce-a83c
<sha256-hex-of-exact-json-bytes>
~~~

If the body changes from `"amount":100000` to `"amount":900000`, `bodyHash` changes; the old signature is no longer valid. The server must compute `SHA-256` itself from the actual received body and compare HMAC over the **self-computed** digest, rather than trusting a digest sent by the client.

### 3.2. Questions That Must Be Locked Down in the Contract

- **Which body is hashed?** The HTTP representation bytes at which signing/verification point? If a proxy decompresses `Content-Encoding: gzip`, both sides must agree whether compressed or decompressed bytes are signed. Never let the signer hash one form and the verifier hash another.
- **How are empty bodies handled?** The hash of an empty byte array is a deterministic value. Do not use a check like "skip the digest line if body is empty," as that opens an extra interpretation path.
- **Is media type signed?** A body `42` can be interpreted differently by parsers depending on `Content-Type`. Sign the content type and semantically significant headers if their integrity must be protected.
- **How are path/query handled?** Percent-encoding variants, `+` signs, duplicate query keys, and parameter sorting must follow the same contract; do not rely on framework guesswork.
- **Are there size limits?** Reading the entire body to hash requires size limits, deadlines, and resource-exhaustion defenses. For very large files, a dedicated streaming/chunk-signing protocol must be specified.
- **Does the handler receive the exact same bytes?** Data processed by business code must be the verified data, avoiding post-check modification (time-of-check/time-of-use).
- **Can digests be logged for audit?** Store digests only when permitted; never log secrets, full signatures, sensitive bodies, or sensitive canonical requests.

## 4. Common Broken Variants Still Seen in Practice

### 4.1. Signing Headers While Skipping Body Because "Body Is Already in HTTP"

~~~java
// ANTI-PATTERN: body is completely absent from signed data.
String canonical = method + "\n" + pathAndQuery + "\n"
        + timestamp + "\n" + nonce;
byte[] tag = mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8));
~~~

Any body sent with that same method, path/query, timestamp, and nonce yields **the exact same tag**, provided client/server have no other body constraint.

### 4.2. Comparing the Body Only Against a Client-Supplied Hash

~~~text
X-Body-SHA256: <hex-of-body>
X-HMAC-Signature: HMAC(method + URI + timestamp + nonce)
~~~

If `X-Body-SHA256` is not part of the HMAC or another authenticated binding mechanism, an attacker can swap **both the body and the hash header**. Having the server recompute the hash and compare it against an unsigned header only proves two untrusted values match each other.

### 4.3. Signing Partial JSON Instead of the Body Used by the Handler

For example, the signer hashes only `orderId` while the controller reads `amount`, `toAccount`, and `currency`. Signing a selected subset of fields **can** be a valid protocol if all remaining fields are explicitly treated as untrusted and cannot influence critical decisions. However, if the handler relies on unsigned fields, that is an integrity vulnerability.

This is especially dangerous when different JSON parsers are involved: duplicate keys (`{"amount":100,"amount":900}`), field order, escaping, Unicode normalization, decimals, or `null` may be interpreted differently. The simplest and most controllable approach is to sign the **exact body bytes**, then pass those same bytes into a protected handler.

### 4.4. Hashing the Body After Framework Transformation

Sometimes the server hashes a DTO after deserializing and re-serializing it. The byte sequence may differ from the original request due to property ordering, whitespace, escaping, decimal formatting, and Unicode representation; this causes false rejects or, worse, two different data interpretations.

If you want to sign **canonical JSON instead of raw bytes**, there must be a concrete canonical JSON standard specifying duplicate fields, number representation, and Unicode, backed by cross-implementation test vectors. Never treat `ObjectMapper.writeValueAsString(...)` as a cryptographic standard.

### 4.5. Only Hashing the Body If `Content-Length > 0`

This shortcut fails when requests use streaming/chunked transfer encoding or when a gateway changes encoding. The application layer can see an actual body even when `Content-Length` is absent. The hash must be computed over **the actual received data**, not inferred from an unreliable header.

### 4.6. Verifying One Body and Processing Another

If a security filter reads the body to hash it, yet the controller later reads from a different stream/DTO that has been altered, authentication does not protect the data actually consumed. Preserve the exact verified representation or enforce an immutable processing path, especially for multipart, uploads, and multi-transformation pipelines.

## 5. Java 17 Pattern: A Verifier That Truly Binds the Body

The sample below illustrates a minimal contract to verify the principle. `body` in `Request` is cloned on construction and on every access; the HMAC result depends on actual body bytes. Production HTTP layers must still control duplicate headers, raw URIs, body size limits, and gateway transformations.

**`HmacBodyBinding.java`**

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Locale;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacBodyBinding {
    private HmacBodyBinding() {}

    private static final int MAX_AGE_SECONDS = 300;
    private static final int FUTURE_SKEW_SECONDS = 60;

    public record Request(
            String keyId,
            String method,
            String canonicalTarget,
            String contentType,
            String timestamp,
            String nonce,
            byte[] body,
            String signatureHex) {

        public Request {
            body = Objects.requireNonNull(body, "body").clone();
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    public enum Decision {
        ACCEPTED, MALFORMED, TIMESTAMP_INVALID,
        TIMESTAMP_EXPIRED, TIMESTAMP_FUTURE,
        SIGNATURE_INVALID, NONCE_REPLAY
    }

    @FunctionalInterface
    public interface NonceStore {
        // Production: atomic, shared across instances, with suitable TTL.
        boolean claimOnce(String scopedNonce, Instant expiresAt);
    }

    public static final class Verifier {
        private final byte[] secret;
        private final Clock clock;
        private final NonceStore nonceStore;

        public Verifier(byte[] secret, Clock clock, NonceStore nonceStore) {
            this.secret = Objects.requireNonNull(secret).clone();
            this.clock = Objects.requireNonNull(clock);
            this.nonceStore = Objects.requireNonNull(nonceStore);
        }

        public Decision verify(Request request) {
            if (request == null
                    || request.keyId() == null
                    || request.method() == null
                    || request.canonicalTarget() == null
                    || request.contentType() == null
                    || request.timestamp() == null
                    || request.nonce() == null
                    || request.signatureHex() == null
                    || !request.keyId().matches("[A-Za-z0-9_-]{1,64}")
                    || !request.method().matches("[A-Z]+")
                    || !request.canonicalTarget().startsWith("/")
                    || request.canonicalTarget().contains("\n")
                    || request.canonicalTarget().contains("\r")
                    || !request.contentType().equals("application/json")
                    || !request.nonce().matches("[A-Za-z0-9_-]{8,128}")) {
                return Decision.MALFORMED;
            }

            if (!request.timestamp().matches("0|[1-9][0-9]*")) {
                return Decision.TIMESTAMP_INVALID;
            }

            final Instant timestamp;
            try {
                timestamp = Instant.ofEpochSecond(
                        Long.parseLong(request.timestamp()));
            } catch (NumberFormatException | DateTimeException ex) {
                return Decision.TIMESTAMP_INVALID;
            }

            Instant now = clock.instant();
            if (timestamp.isBefore(now.minusSeconds(MAX_AGE_SECONDS))) {
                return Decision.TIMESTAMP_EXPIRED;
            }
            if (timestamp.isAfter(now.plusSeconds(FUTURE_SKEW_SECONDS))) {
                return Decision.TIMESTAMP_FUTURE;
            }

            String hex = request.signatureHex();
            if (hex.length() != 64 || !hex.matches("[0-9a-f]{64}")) {
                return Decision.SIGNATURE_INVALID;
            }

            byte[] supplied;
            try {
                supplied = HexFormat.of().parseHex(hex);
            } catch (IllegalArgumentException ex) {
                return Decision.SIGNATURE_INVALID;
            }

            byte[] expected = hmac(secret, canonicalBytes(request));
            if (!MessageDigest.isEqual(expected, supplied)) {
                // Must not claim nonce before HMAC is valid.
                return Decision.SIGNATURE_INVALID;
            }

            // +1 second retains nonce past the second-resolution timestamp boundary.
            Instant expiresAt = timestamp.plusSeconds(MAX_AGE_SECONDS + 1L);
            String nonceScope = request.keyId() + ":" + request.nonce();
            return nonceStore.claimOnce(nonceScope, expiresAt)
                    ? Decision.ACCEPTED
                    : Decision.NONCE_REPLAY;
        }
    }

    // For unit test fixtures only; real client signers are implemented separately.
    public static String signForTest(Request request, byte[] secret) {
        return HexFormat.of().formatHex(hmac(secret, canonicalBytes(request)));
    }

    private static byte[] canonicalBytes(Request request) {
        final byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                    .digest(request.body());
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }

        String canonical = String.join("\n",
                "HMAC-REQ-V1",
                "HMAC-SHA256",
                request.keyId(),
                request.method().toUpperCase(Locale.ROOT),
                request.canonicalTarget(),
                request.contentType(),
                request.timestamp(),
                request.nonce(),
                HexFormat.of().formatHex(digest));
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] message) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            return mac.doFinal(message);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC-SHA256 unavailable", ex);
        }
    }
}
~~~

**Decisions to understand:**

1. `bodyHash` is **computed by the server itself from `request.body()`**, and only then is HMAC computed. An attacker cannot change the JSON while keeping the signature without knowing the secret or exploiting another design flaw.
2. `MessageDigest.isEqual` compares decoded tag bytes; exact 32-byte length is checked. Never compare HMACs using ordinary string comparison.
3. Timestamp is checked against a `Clock` snapshot; signing the timestamp into HMAC prevents altering time alone.
4. Nonce is claimed only **after** HMAC matches. Production nonce stores must be atomic, shared across all verifiers, and have a TTL covering the replay window.
5. `keyId` in this sample code is used only to scope the nonce. **Production must look up the credential server-side**, verify keyId is active, pick the credential's secret/algorithm, bind the principal, and enforce authorization. The constructor accepts a single secret to focus on body binding.
6. Copying the body prevents simple callers from mutating the byte array after constructing `Request`; if adapters/handlers use another representation, consistency must still be tested at the integration layer.

**Limitations of the sample code:** It does not handle HTTP streaming, raw request-target, percent-encoding, duplicate headers, body size limits, query parsers, content encoding, key rotation/credential revocation, or transactional effects. Those bounds must have explicit rules at the adapter/gateway and integration tests. Test secrets must be generated/injected per policy; never hard-code production secrets.

## 6. JUnit 5: Proving Tampered Bodies Must Fail HMAC

An effective test must create a **valid** HMAC for the original body and then alter only the body, keeping method, URI, timestamp, nonce, and signature unchanged. If the verifier returns `SIGNATURE_INVALID`, the body is genuinely bound to the signature.

**`HmacBodyBindingTest.java`**

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashSet;
import java.util.Set;

import org.junit.jupiter.api.Test;

class HmacBodyBindingTest {
    private static final Clock FIXED_CLOCK = Clock.fixed(
            Instant.parse("2026-11-28T03:00:00Z"), ZoneOffset.UTC);

    private static final byte[] SECRET =
            "test-only-secret-with-32-byte-minimum-entropy-placeholder"
                    .getBytes(StandardCharsets.UTF_8);

    private final Set<String> usedNonces = new HashSet<>();

    private final HmacBodyBinding.Verifier verifier =
            new HmacBodyBinding.Verifier(
                    SECRET, FIXED_CLOCK,
                    (nonce, expiresAt) -> usedNonces.add(nonce));

    private static HmacBodyBinding.Request unsigned(
            String json, String nonce) {
        return new HmacBodyBinding.Request(
                "merchant-a-k1",
                "POST",
                "/v1/transfers",
                "application/json",
                Long.toString(FIXED_CLOCK.instant().getEpochSecond()),
                nonce,
                json.getBytes(StandardCharsets.UTF_8),
                "");
    }

    private static HmacBodyBinding.Request withSignature(
            HmacBodyBinding.Request request, String signature) {
        return new HmacBodyBinding.Request(
                request.keyId(),
                request.method(),
                request.canonicalTarget(),
                request.contentType(),
                request.timestamp(),
                request.nonce(),
                request.body(),
                signature);
    }

    private static HmacBodyBinding.Request withBody(
            HmacBodyBinding.Request request, String newJson) {
        return new HmacBodyBinding.Request(
                request.keyId(),
                request.method(),
                request.canonicalTarget(),
                request.contentType(),
                request.timestamp(),
                request.nonce(),
                newJson.getBytes(StandardCharsets.UTF_8),
                request.signatureHex());
    }

    private static HmacBodyBinding.Request signed(
            String json, String nonce) {
        var request = unsigned(json, nonce);
        return withSignature(
                request, HmacBodyBinding.signForTest(request, SECRET));
    }

    @Test
    void acceptsOriginalSignedBody() {
        var request = signed(
                "{\"amount\":100000,\"toAccount\":\"trusted\"}",
                "nonce-0001");
        assertEquals(HmacBodyBinding.Decision.ACCEPTED,
                verifier.verify(request));
    }

    @Test
    void changingAmountButKeepingSignatureIsRejected() {
        var original = signed(
                "{\"amount\":100000,\"toAccount\":\"trusted\"}",
                "nonce-0002");
        var tampered = withBody(original,
                "{\"amount\":900000,\"toAccount\":\"trusted\"}");

        assertEquals(HmacBodyBinding.Decision.SIGNATURE_INVALID,
                verifier.verify(tampered));
        assertTrue(usedNonces.isEmpty(), "MAC failure must not claim nonce");
    }

    @Test
    void changingBeneficiaryButKeepingSignatureIsRejected() {
        var original = signed(
                "{\"amount\":100000,\"toAccount\":\"trusted\"}",
                "nonce-0003");
        var tampered = withBody(original,
                "{\"amount\":100000,\"toAccount\":\"attacker\"}");

        assertEquals(HmacBodyBinding.Decision.SIGNATURE_INVALID,
                verifier.verify(tampered));
    }

    @Test
    void evenWhitespaceChangeCannotReuseRawBodySignature() {
        var original = signed("{\"amount\":100000}", "nonce-0004");
        var changed = withBody(original, "{ \"amount\":100000 }");

        assertNotEquals(
                HmacBodyBinding.signForTest(
                        unsigned("{\"amount\":100000}", "nonce-0004"), SECRET),
                HmacBodyBinding.signForTest(
                        unsigned("{ \"amount\":100000 }", "nonce-0004"), SECRET));
        assertEquals(HmacBodyBinding.Decision.SIGNATURE_INVALID,
                verifier.verify(changed));
    }

    @Test
    void sameBodyAndSameNonceCannotBeAcceptedTwice() {
        var request = signed("{\"amount\":100000}", "nonce-0005");

        assertEquals(HmacBodyBinding.Decision.ACCEPTED,
                verifier.verify(request));
        assertEquals(HmacBodyBinding.Decision.NONCE_REPLAY,
                verifier.verify(request));
    }

    @Test
    void expiredTimestampIsRejectedEvenForValidBodyMac() {
        var unsigned = new HmacBodyBinding.Request(
                "merchant-a-k1", "POST", "/v1/transfers",
                "application/json",
                Long.toString(FIXED_CLOCK.instant()
                        .minusSeconds(301).getEpochSecond()),
                "nonce-0006",
                "{\"amount\":100000}".getBytes(StandardCharsets.UTF_8),
                "");
        var expired = withSignature(
                unsigned, HmacBodyBinding.signForTest(unsigned, SECRET));

        assertEquals(HmacBodyBinding.Decision.TIMESTAMP_EXPIRED,
                verifier.verify(expired));
    }

    @Test
    void changingContentTypeWithOldSignatureIsRejected() {
        var request = signed("{\"amount\":100000}", "nonce-0007");
        var changed = new HmacBodyBinding.Request(
                request.keyId(), request.method(), request.canonicalTarget(),
                "text/plain", request.timestamp(), request.nonce(),
                request.body(), request.signatureHex());
        assertEquals(HmacBodyBinding.Decision.MALFORMED,
                verifier.verify(changed));
    }

    @Test
    void emptyBodyAlsoHasDeterministicSignedDigest() {
        var request = signed("", "nonce-0008");
        assertEquals(HmacBodyBinding.Decision.ACCEPTED,
                verifier.verify(request));
    }
}
~~~

**Key points when reading the tests:**

- The amount- and beneficiary-tampering tests use **the old signature valid for the original body**. They directly test this anti-pattern.
- The whitespace test does not claim JSON business semantics changed. It proves the contract **signs raw bytes**: different bytes yield different digests even when JSON parsing yields equivalent data.
- The stale-timestamp test **re-signs with the test secret** to check freshness independently; timestamps cannot rescue a tampered body.
- Nonce replay is tested separately because anti-replay and body integrity are distinct controls.
- The `Content-Type` test illustrates a fail-closed contract. For systems supporting multiple media types, allow them in a controlled manner and bind the content type into the signature.

### 6.1. Negative Test for a Flawed Implementation

You can write a test to **prove the vulnerability of the old signing scheme** before fixing it. The function below intentionally signs only method, URI, timestamp, and nonce:

~~~java
static String vulnerableCanonical(HmacBodyBinding.Request r) {
    return String.join("\n",
            r.method(), r.canonicalTarget(), r.timestamp(), r.nonce());
}

// For two Requests differing only in body:
// vulnerableCanonical(original).equals(vulnerableCanonical(tampered)) == true
// so the HMAC over this string is also identical under the same key.
~~~

Regression tests must verify production code **no longer uses** this format; APIs accepting sensitive bodies must use canonical requests containing a signed body digest. If legacy clients still use a body-less format, do not keep an unbounded fallback; version the contract and establish a migration/deprecation plan.

## 7. Safe Integration with HTTP Frameworks and Gateways

### 7.1. Servlet / Spring MVC

In Servlet, the body is typically a read-once stream. An easy mistake is wrapping with `ContentCachingRequestWrapper` and calling `getContentAsByteArray()` **before anyone reads the stream**: that wrapper caches data **as it is read**, so the result can be empty. If the verifier hashes an empty string while the controller reads the real body afterward, integrity binding fails.

A reliable design must:

1. Read the body once at the chosen trust boundary, with size limits, timeouts, and complete error handling.
2. Store **the exact bytes read** in an immutable/bounded structure or protected temporary storage.
3. Compute the digest over those bytes and verify the HMAC **before** the controller causes any side effects.
4. Provide those same bytes to the handler via a replayable-body wrapper, or process the handler directly on the verified buffered data.
5. Reject the request if the body is truncated due to size limits, stream errors, off-contract encoding, or incomplete reads.
6. Never silently treat an unread body as an empty body.

For very large bodies, do not buffer unboundedly into RAM; pick explicit limits or a dedicated streaming protocol. If using temporary files, manage lifetime, file permissions, and secure cleanup.

### 7.2. Spring WebFlux and Reactive Bodies

In WebFlux, the request body is typically a `Flux<DataBuffer>`. Subscribing to hash it and letting the controller subscribe a second time can produce an empty body, an already-consumed body, or undefined behavior. If verification must occur before the handler, design a **buffering/decorating** mechanism with explicit memory bounds and lifecycle, or an appropriate streaming authentication scheme. Properly manage reference-counted buffers and subscription cancellation; never keep raw bodies in logs.

Do not execute business side effects before the signature is fully verified. With streaming, if chunks are processed before verifying the final tag, late MAC failures may cause irreversible side effects.

### 7.3. Proxies, Gateways, and Content Encoding

| Scenario | Symptom | Required handling |
|---|---|---|
| Gateway decompresses gzip | Client signs compressed bytes, server hashes decompressed bytes | Lock down signing/verification point or preserve representation |
| Gateway parses and re-serializes JSON | Body bytes change despite equivalent data | Avoid rewriting signed payloads or agree on a canonical JSON protocol |
| Multipart/form-data | Boundaries, metadata, line endings change | Define byte representation and signed headers |
| Chunked transfer | No `Content-Length` | Hash actual received body bytes, do not infer from header |
| Query/path rewrite | HMAC fails even though body is unchanged | Separate canonical URI errors from body digest |
| Reverse proxy alters `Content-Type` | Handler interprets payload differently | Bind content type or reject off-contract changes |
| Gateway permitted to modify body | HMAC only protects what the verifier inspects after rewrite | Place verification/trust boundary appropriately and test end-to-end |

Do not arbitrarily sign hop-by-hop headers like `Transfer-Encoding` if the gateway is allowed to modify them. The protected **body representation** must be defined by a contract independent of how HTTP transports individual chunks.

### 7.4. Large Bodies, Uploads, and Streaming

For large uploads, you can sign a digest over the entire payload stream and execute the action only once the digest/HMAC is fully verified. If chunks must be processed before receiving the full payload, you need an ordered chunk-signing protocol protecting against truncation, marking the final chunk, and defining rollback/idempotency semantics. Do not use the `byte[] body` code above for unbounded uploads.

## 8. Integration and Security Regression Test Matrix

| ID | Test input | Expected outcome | What it proves |
|---|---|---|---|
| B01 | Original body + valid HMAC + fresh ts/nonce | Authentication accepted | Positive baseline |
| B02 | Modify `amount` after signing, keep old HMAC | Signature rejected | Body integrity |
| B03 | Modify `toAccount` after signing | Signature rejected | Protection against beneficiary swap |
| B04 | Change JSON whitespace/field order, keep old signature | Rejected under raw-bytes signing contract | No silent rewrites |
| B05 | Properly signed empty body; then append one byte | Signature rejected | Empty body is not skipped |
| B06 | Body with UTF-8 and Unicode, alter one byte | Signature rejected or encoding rejected | Byte-level integrity |
| B07 | `Content-Type` header altered off-contract | Signature rejected or contract rejected | Metadata binding |
| B08 | Query/path altered after signing | Signature rejected | Canonical request still protects URI |
| B09 | Valid signature but ts `now - 301s` | Rejected as expired | Separate freshness |
| B10 | Valid signature, previously claimed nonce | Rejected as replay | Atomic nonce |
| B11 | Revoked key validly signs new body | Credential rejected | Key lifecycle |
| B12 | Valid HMAC, caller from another tenant accesses resource | Authorization denied | Authentication differs from authorization |
| B13 | Gateway decompresses or re-serializes body off-contract | Rejected or agreed contract applied | End-to-end invariance |
| B14 | Parser receives duplicate JSON fields | Rejected per policy or handled uniquely as defined | No business ambiguity |
| B15 | Oversized, truncated, or errored body stream | Rejected, handler not invoked | Resource bounds |

**Do not look solely at HTTP status.** In test environments, record internal reasons: `body_digest_mismatch`, `signature_invalid`, `timestamp_expired`, `nonce_replay`, `credential_revoked`, or `authorization_denied`. When the body digest is computed inside the canonical request, cases B02/B03 typically manifest as `signature_invalid`; a separate error code specifically for body is not mandatory.

### 8.1. Distinguishing Integrity Testing from Replay Testing

If you take a request already accepted by the server and resend it with a different body, it may be rejected due to **nonce replay** even if the verifier does not cover the body. That test is not strong enough to prove body integrity.

To test B02/B03 properly, each case should create a **new request with an unused nonce**, have the signer sign the original body, and then have the test suite alter the body **before the first send** while keeping the old signature. If the HMAC verifier lacks body binding, the tampered request may be accepted. With a proper verifier, it must fail signature validation.

Similarly, if you test key revocation using an expired timestamp, the expired result does not prove revocation works. Each test must isolate an independent variable.

### 8.2. Multi-Instance / Gateway Testing

Run the same test across client → gateway → verifier → controller, recording a fingerprint of the test data received at each layer. Specifically verify that the hashed bytes are the bytes the business handler uses or are decoded directly from those exact bytes. Across multiple instances, nonce claims must be atomic cross-instance; altering the body must not let the system bypass key/algorithm/timestamp policy.

## 9. Remediation When Missing Body Signing Is Discovered

If you find an endpoint with a sensitive body where HMAC does not cover the body, assess impact based on caller permissions, trust boundaries, and which components can alter payloads.

1. **Scope:** identify affected endpoints, clients, protocol versions, and unsigned body types. Distinguish read-only body-less endpoints from endpoints causing side effects.
2. **Immediate risk reduction:** restrict dangerous endpoints, lock down gateways permitted to rewrite bodies, and apply appropriate authorization/transaction holds. Do not assume TLS fully compensates for an end-to-end integrity requirement.
3. **Design a new signing version:** add the digest of exact body bytes and security-relevant metadata into the canonical request. Bind the contract version to key/credential policy to prevent fallback to the weak version.
4. **Update signers and verifiers:** publish golden vectors, sign the entire body representation, verify before business logic, enforce size limits, and manage replay.
5. **Run regression/security tests:** B01–B15, with independent client/verifier and end-to-end tests through the gateway.
6. **Migrate clients:** track old version usage, enforce a migration deadline; past the deadline, **reject** the body-less signing format on protected endpoints. Never add an option to "try the old format if the new format fails."
7. **Investigate impact if exploitation evidence exists:** trace request IDs, keyIds, transaction/ledger data, and timestamps; preserve evidence per incident process.
8. **Maintain controls:** add tests to CI, review new endpoints, and monitor mismatch spikes after proxy or payload serialization changes.

If the secret was also leaked or a client signer was compromised, adding the body digest alone is not enough; an attacker holding the secret can still sign a malicious body. In that case, you must **revoke/rotate credentials**, recover the client, and conduct a separate incident investigation.

## 10. Review Checklist and Hands-on Exercise

- [ ] Contract explicitly specifies that the canonical request covers body bytes or a digest **bound by HMAC**.
- [ ] Verifier hashes the actual received body itself and the handler consumes the exact verified data.
- [ ] Empty bodies, large bodies, uploads, and encodings have clear rules; never hash conditionally based on `Content-Length`.
- [ ] `Content-Type` and metadata determining body interpretation are controlled/included in the signing contract.
- [ ] No implicit JSON parse-and-re-serialize used as cryptographic canonicalization.
- [ ] Gateways and frameworks do not alter the signed representation outside the contract.
- [ ] Test changing amount/account **before the first send** is rejected even with valid nonce/timestamp.
- [ ] Tests for signature, timestamp, nonce, key revocation, and authorization are isolated with clear rejection causes.
- [ ] Nonce store is atomic across instances; secret/key rotation does not turn old signing versions into unbounded fallbacks.
- [ ] Logs/metrics do not disclose shared secrets, sensitive bodies, or full signatures.

**Hands-on exercise:** Given a client signing `POST /v1/transfers` over method, URI, timestamp, and nonce while omitting the body, write a test generating a signature for `{"amount":100000,"toAccount":"trusted"}`, then replace the body with `{"amount":900000,"toAccount":"attacker"}` using the same signature and an **unsent** nonce. Prove the old verifier can accept the modified request. Next, add the SHA-256 digest of the exact body bytes to the canonical request; create a golden vector and write tests proving the old request is accepted only when the body is **unmodified**. Finally, re-test through a gateway capable of compressing/decompressing the body and verify that verifier/handler use the same representation per contract.
