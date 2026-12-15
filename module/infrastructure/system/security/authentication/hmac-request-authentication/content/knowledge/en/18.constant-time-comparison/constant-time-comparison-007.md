# Timing in Errors

## 1. What Can an Invalid Signature Reveal Beyond the Status Code?

In HMAC-based HTTP authentication, the client signs a **canonical request** built from the HTTP method, URI, selected headers, and body/body hash using a **shared secret**. The server uses the matching secret to recompute the HMAC, compare tags, and then check timestamp, nonce, and authorization. When a request fails, the server may return the exact same `401 Unauthorized` while **processing time** still varies by failure reason.

Externally observable example:

```text
Request A: nonexistent key ID          -> lookup miss -> returns 401
Request B: valid key ID, wrong HMAC    -> lookup hit -> HMAC -> returns 401
Request C: revoked key ID              -> lookup hit -> policy reject -> 401
Request D: valid HMAC, reused nonce    -> HMAC -> shared nonce store -> 401
```

If branches exhibit **consistent and sufficiently large** latency differences, a caller can distinguish internal states despite identical response bodies. That is a **timing side channel through the error path**. In the *Constant-time comparison* chapter, **Timing in Errors** focuses on this broader issue—not merely on the line comparing two byte arrays.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module covers HMAC request authentication with shared secrets and canonical method/URI/headers/body, replay protection with timestamp/nonce, key rotation, proxy/gateway testing, and separating **authentication** from **authorization**. Timing in errors arises at **every one of those boundaries**.

After this lesson, you can:

- Explain why **constant-time MAC comparison** is necessary yet **insufficient** to eliminate all timing leaks.
- Distinguish parse/format errors, credential lookups, key states, MAC mismatches, timestamps, nonces, authorization, and outages.
- Design error responses that do not accidentally create oracles leaking key IDs, client existence, secrets, revocation status, or resources.
- Know **when to partially balance work** across error branches and when not to force equal timing across entire requests.
- Write Java 17 using `MessageDigest.isEqual` on **raw tag bytes**, credential lookups properly scoped by client/key ID, and dummy HMAC work on appropriate branches.
- Test golden vectors, error behavior, proxies/gateways, replay/rotation, and methodical timing measurements.

**Core idea:** no single API call turns all of HTTP authentication into “constant-time.” The realistic goal is **reducing differences capable of leaking secrets**, locking down a trusted security boundary, and leaving no authentication bypasses.

## 2. What Is a Timing Side Channel in HTTP Errors?

### 2.1. Data Visible to an Attacker

A caller controls parts of the HTTP request and can observe:

- HTTP status codes, bodies, headers, `Content-Length`, response timestamps, and round-trip duration from send to receive.
- Differences between requests routed through a gateway/CDN and direct service requests if the network permits.
- Latency distributions across controlled repeated requests, not just a single sample.
- Presence or absence of retries, rate limiting, cache hits, redirects, or WAF challenges.

Callers **do not necessarily** see internal error codes like `UNKNOWN_KEY` or `INVALID_HMAC`. Yet latency can hint at which branch the server executed.

A flawed example:

```java
Credential c = store.find(clientId, keyId);
if (c == null) {
    return unauthorized();       // Skips HMAC computation.
}
byte[] expected = computeHmac(c.secret(), canonical);
if (!Arrays.equals(expected, receivedTag)) {
    return unauthorized();       // Computes and compares HMAC.
}
```

Both responses return `401`, yet work performed differs. This alone **does not prove** a timing flaw is exploitable over the Internet: network noise, backend stores, caches, and system load may obscure the delta. Even so, it is a **point to evaluate and test**, especially when endpoints are fast, latency is stable, or an attacker can gather many samples.

### 2.2. Timing Oracle Is the Right Mental Model

In cryptography, an *oracle* is observable behavior allowing inferences from inputs. For request authentication, key examples to watch:

| Inferable Secret/State | Source of Difference |
| --- | --- |
| Does Key ID / Client ID exist? | Lookup miss finishes faster than lookup hit + HMAC |
| Has the key been revoked? | Revocation branch returns immediately; active keys compute MAC |
| How many leading tag bytes match? | Comparison halts at the first differing byte |
| Were timestamp/nonce accepted? | Only requests passing HMAC touch the nonce store |
| Does the resource exist? | Router returns `404`/`403` with distinct latency before/after authn |
| Did gateway or backend reject? | Response headers, caching, or processing times differ |

Not every item in the table carries the same sensitivity. For instance, an authenticated principal **may reasonably learn** their own transaction was replayed; an unauthenticated caller **must not distinguish** whether another customer’s key exists or is revoked.

### 2.3. “Constant-Time” Is a Scoped Property

There are at least four distinct levels:

1. **Content-independent MAC comparison** across two fixed-length tags. This is controllable inside the comparison primitive.
2. **Roughly balanced cryptographic work** across certain error branches, such as unknown keys vs. existing keys with bad HMACs.
3. **Indistinguishable response protocol** across sensitive authentication failures: omitting detailed reasons to callers and keeping response shapes consistent.
4. **Identical total request latency** regardless of route, network, database, cache, nonce store, and permissions. Level 4 is **unrealistic** and not a default guarantee.

Never write “the API is constant-time because it uses `MessageDigest.isEqual`.” That is just one piece. Conversely, do not try to make every `400`, `401`, `403`, and `503` look identical if doing so harms operability or breaks HTTP semantics.

## 3. Mapping Error Paths in an HMAC Verifier

```mermaid
flowchart TD
    A["Receive HTTP request over TLS"] --> B{"Syntax, size, duplicate headers valid?"}
    B -- "No" --> P["Reject malformed request"]
    B -- "Yes" --> C["Read clientId, keyId, signature"]
    C --> D{"Signature encoding valid?"}
    D -- "No" --> Q["Reject malformed credential"]
    D -- "Yes" --> E["Look up credential in trusted store"]
    E --> F{"Credential matches owner, algorithm, status?"}
    F -- "No" --> G["Rejected credential / dummy work if appropriate"]
    F -- "Yes" --> H["Build canonical bytes, compute HMAC"]
    G --> I["Uniform authn failure response group"]
    H --> J{"Raw HMAC tag matches?"}
    J -- "No" --> I
    J -- "Yes" --> K{"Timestamp in window?"}
    K -- "No" --> I
    K -- "Yes" --> L{"Atomic nonce claim succeeds?"}
    L -- "No" --> I
    L -- "Yes" --> M["Verified principal"]
    M --> N{"Authorization scope/action/resource?"}
    N -- "No" --> Z["403 / policy deny"]
    N -- "Yes" --> O["Idempotency + business"]
```

Error paths are part of the **observable surface**. During design, answer:

- Which requests are rejected **before** computing HMAC?
- For nonexistent key IDs, does the server run the same MAC primitive as for invalid HMACs?
- Is a `REVOKED` key still allowed to test MACs? If balanced via dummy work, is fail-closed enforced?
- Can DB/KMS/nonce-store errors be misreported as “invalid signature”?
- Can unauthenticated callers infer resource existence via `404`/`403`?
- Do gateway and service return distinct error shapes exposing which layer blocked the request?

Base these decisions on a **threat model** and real measurements rather than gut feel about latency.

### 3.1. Common Error Classes

| Class | Examples | Can Reject Early? | Invariant to Preserve |
| --- | --- | --- | --- |
| HTTP syntax / size | CRLF injection, oversized headers, duplicate signed header | **Yes** at parser/ingress | Execute no business logic; never “repair to pass” |
| Signature format | Wrong Base64URL alphabet, bad padding policy, length ≠ 43 | Can reject early | Never accept ambiguous/noncanonical tags |
| Unknown key/client | Schema-valid ID with no credential | Consider dummy MAC | Do not disclose key existence |
| Revoked/expired key | ID exists but is unusable | Uniform authn response needed | Never let old keys authenticate |
| Wrong HMAC | Right tag format but mismatched bytes | Compare raw bytes | Do not leak differing byte position |
| Bad timestamp / duplicate nonce | Valid MAC but stale/reused request | Reject freshness/replay | Never claim nonce prior to HMAC |
| Bad scope/owner | Valid principal lacking permission | Separate authorization | Do not arbitrarily conflate `401` and `403` |
| Credential/crypto/nonce outage | Store or JCA provider unavailable | Fail closed | Never pretend authentication succeeded |

**Do not impose “must be equal-time” on every row of the table.** For instance, a 10 MB header input should be cut off by limits before MAC computation; forcing dummy HMAC work on every malformed request turns a secure API into a CPU DoS target.

## 4. Why `Arrays.equals` and String Comparisons Easily Become Bugs

### 4.1. Early-Exit Comparison

Given two raw tags:

```text
expected = [a0, b1, c2, d3, ... 32 bytes]
received = [00, b1, c2, d3, ... 32 bytes]
           ^ differs at start

received = [a0, b1, c2, 00, ... 32 bytes]
                       ^ differs later
```

An ordinary comparison can stop at the first mismatch; work performed thus depends on **matching prefix**. If an attacker has a sufficiently precise timing oracle, this introduces unnecessary dependence on sensitive data.

Avoid:

```java
// Do not use as a MAC verification primitive with timing guarantees.
if (Arrays.equals(expectedTag, receivedTag)) { ... }

// Do not use equals on text signatures to verify MACs.
if (expectedBase64url.equals(receivedSignature)) { ... }
```

Both can return the right logical boolean, yet **are not standard choices for minimizing timing leaks in MAC comparison**.

### 4.2. Using `MessageDigest.isEqual` for Raw Tag Bytes

In Java 17:

```java
byte[] expected = mac.doFinal(canonicalBytes);
byte[] received = strictDecodeBase64url(signatureText);

boolean authenticated = MessageDigest.isEqual(expected, received);
```

`MessageDigest.isEqual` is supplied by the JDK to compare digest/tag bytes without short-circuiting on the first differing byte position like ordinary comparisons. For **two fixed-length byte arrays**, it is preferable to `Arrays.equals` for HMAC verification.

Note carefully:

- This lesson uses **full 32-byte HMAC-SHA256**, never truncating tags. Check raw length after decoding.
- `MessageDigest.isEqual` **cannot mask** credential lookup, canonical request building, I/O, parser, or nonce-store times.
- If one side is 16 bytes and the other 32 bytes, **the format violates the contract**; reject instead of slicing excess bytes to compare a prefix.
- Do not write a custom “XOR all bytes” loop when the runtime library already provides a vetted API; compiler/JIT and input shapes can yield unpredictable behavior.
- Compare **tag bytes**, not lowercased Base64URL strings or uncontracted transformations.

### 4.3. Checking Base64URL Before MAC Comparison

For HMAC-SHA256:

```text
Raw HMAC tag: 32 bytes
Wire encoding: Base64url no-padding
Wire length: 43 ASCII characters
Alphabet: [A-Za-z0-9_-]
```

A decoder may map text aliases to identical raw bytes if **trailing pad bits are noncanonical**. Contracts should check alphabet/length, decode into strictly 32 bytes, then **re-encode and check exact text equality** to reject noncanonical forms.

This representation check can fail faster than a MAC mismatch. That is a **format validation** decision, not proof that the entire endpoint is constant-time. If timing oracles between malformed and invalid credentials must be reduced, design additional measures **without sacrificing parser strictness**.

## 5. Designing Error Responses: How Consistent Should They Be?

### 5.1. Externally: Minimal Sensitive Detail

Instead of returning specifics:

```json
{"code":"KEY_EXISTS_BUT_REVOKED","keyId":"key-2026-b"}
```

return a generic authn response:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication failed","status":401}
```

The same response format can serve **nonexistent keys, revoked keys, wrong HMACs, and wrong-owner credentials** when the threat model requires preventing callers from telling them apart. For custom HMAC schemes, `WWW-Authenticate` headers (if needed by HTTP auth semantics) must follow a uniform schema without values disclosing key states.

**Do not erase all semantics:** an authenticated request lacking scope should be distinguished from an unauthenticated request so clients can handle `403 Forbidden`; infrastructure outages deserve proper service responses rather than pretending credentials are permanently wrong.

### 5.2. Beyond Status Codes and Bodies

Secondary cues can make responses distinguishable:

- `Content-Length`, `Content-Type` variants, `WWW-Authenticate`, `Cache-Control`.
- Other headers such as `Retry-After`, `Server-Timing`, `X-Backend-Node`, or differentially formatted correlation IDs.
- Presence/absence of response bodies, differing JSON fields, redirects, or cookies.
- HTTP/2 status/stream behavior, connection reuse, TLS handshakes, and gateway retry behavior.
- Different cache hit/miss patterns between unknown and known keys.

You do not need to **hide every operational header**. Evaluate each field by what it discloses to unauthenticated callers and enforce consistency across **sensitive error groups**.

### 5.3. Internally: Classify Errors for Investigation

An internal error taxonomy might include:

```text
MALFORMED_HTTP_REQUEST
DUPLICATE_SIGNED_HEADER
INVALID_SIGNATURE_ENCODING
UNKNOWN_CREDENTIAL
CREDENTIAL_REVOKED
CREDENTIAL_NOT_YET_VALID
INVALID_HMAC
TIMESTAMP_OUT_OF_WINDOW
NONCE_REPLAY
AUTHORIZATION_DENIED
CREDENTIAL_STORE_UNAVAILABLE
CRYPTO_PROVIDER_UNAVAILABLE
NONCE_STORE_UNAVAILABLE
```

Never expose these codes externally if they aid credential enumeration. Internal logs/metrics need access controls, redaction, and must exclude shared secrets and sensitive full requests. Avoid metric labels containing arbitrary key IDs or users that cause **high cardinality** and leaks.

## 6. Reducing Credential-Lookup Timing Leaks With Substitute Work

### 6.1. The Problem With Unknown Keys Returning Too Fast

A verifier might be written as:

```java
Optional<Credential> c = store.find(clientId, keyId);
if (c.isEmpty()) return unauthorized();

byte[] expected = hmac(c.get().secret(), canonicalBytes);
return MessageDigest.isEqual(expected, receivedTag)
    ? authenticated()
    : unauthorized();
```

The `unknown` branch skips HMAC; the `known-but-bad-tag` branch runs HMAC. That difference can be measurable in some environments.

A **conditional** defensive strategy: for requests that are **syntactically valid and within bounds**, if a credential is absent or ineligible, compute **an equivalent HMAC over the same canonical bytes** using a **server-managed dummy key**, and **still reject**. This narrows the MAC primitive gap, though it does not equalize DB/KMS, cache, or nonce-store times.

### 6.2. Pseudocode Model

```text
validate syntax + limits
decode signature -> 32 raw bytes
candidate = credentialStore.find(environment, clientId, keyId)
eligible = candidate exists && owner matches && ACTIVE && correct algorithm
keyForComputation = eligible ? candidate.secret : serverConfiguredDummySecret

expectedTag = HMAC_SHA256(keyForComputation, canonicalBytes)
tagMatches = constantTimeEqual(expectedTag, receivedTag)

if !eligible || !tagMatches:
    return SAME_PUBLIC_AUTHN_ERROR

check signed timestamp
atomic claim signed nonce
create verified principal from trusted candidate
authorize action/resource separately
```

Critical constraints:

- The dummy key is a **server-configured secret**, never taken from the request. Never use another client’s key as a dummy key.
- **Never return authenticated** when `eligible == false`, even if `tagMatches` happens by chance to be true.
- Never fabricate a fake credential and treat it as having real owners or scopes.
- Credential-store/KMS errors must not silently become lookup misses; outages are system errors and must **fail closed**.
- Do not run dummy work for malformed/oversized inputs; enforce parser limits upfront to prevent resource exhaustion.
- Never claim nonces for requests with unverified HMACs. Dummy work **does not** grant an unknown-key request access to replay state.
- Weigh CPU overhead and latency when invalid traffic is heavy. **Rate limits, bot protection, safe caching, and monitoring** remain necessary.
- Never promise a “constant-time endpoint”: DB hit/miss latencies, cache/KMS, JIT/GC, and networks still differ.

**Dummy HMAC may be omitted** if the threat model shows its benefit is outweighed by DoS cost—for example, if key lookup is already behind credentialed auth or strict rate limits. What matters is **assessing and documenting the risk**, not turning dummy work into a dogma.

### 6.3. Why Not Add Random `Thread.sleep`?

Wrong example:

```java
if (credentialMissing) {
    Thread.sleep(50); // "masking timing" with a fixed delay.
}
return unauthorized();
```

Fixed delays fail to equalize timing when store cache misses or queues fluctuate. Random jitter only adds noise; given enough samples, an attacker can still extract statistical signals. Sleeping also ties up worker threads, harms latency, and invites abuse.

If a product employs response pacing, it must be an **explicitly measured, rate-limited, well-operated mechanism**, never a replacement for constant-time tag comparison, credential policy, or parser validation.

## 7. Golden Vector: Pinpointing MAC Bugs Before Measuring Timing

Before comparing error-branch timings, confirm the implementation **computes the right HMAC**. If canonical requests, secrets, or tag decoding are broken, timing measurements become meaningless.

This lesson uses an illustrative contract **HTTP-HMAC-ERROR-TIMING-V1**, not a mandatory standard.

### 7.1. Request and Canonical Bytes

```http
POST /v1/charges?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000000
X-Nonce: S0meR4ndomNonce_9
X-Signature: <base64url-hmac>

{"chargeId":"ch-501","amount":250000}
```

The learning contract defines:

- Method `POST`, raw path `/v1/charges`, raw query `currency=VND`, and external authority `api.example.test` checked at the proper ingress boundary.
- Signed headers include content-type, client ID, key ID, timestamp, and nonce. Lowercase field names, schema-validated values; duplicates and CR/LF rejected.
- Body hash is SHA-256 of **the exact UTF-8 bytes** from the JSON fixture, without trailing newline, prior to any middleware reserialization.
- 11 lines of canonical text, joined by **LF `0x0A`**, no trailing LF; UTF-8 encoded.
- Full 32-byte HMAC-SHA256 tag; `X-Signature` is **43-char unpadded Base64URL**. Exclude the signature header itself from input.

Canonical request:

```text
HTTP-HMAC-ERROR-TIMING-V1
POST
/v1/charges
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000000
x-nonce:S0meR4ndomNonce_9
01de6745ede59f38d6d98bbe28e6938fd680f96a3780b23fee2388c4c311eb52
```

### 7.2. Independently Computed Expected Output

Public test secret (32 bytes from `00` to `1f`):

```text
Test secret hex:
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Body SHA-256 hex:
01de6745ede59f38d6d98bbe28e6938fd680f96a3780b23fee2388c4c311eb52

Canonical input: 11 lines, 270 UTF-8 bytes

Raw HMAC-SHA256 hex:
d67121dc3ce72b431a9060be4165e521ebe944d4656ca90542611aa9b775d26f

Base64url no padding (43 characters):
1nEh3DznK0MakGC-QWXlIevpRNRlbKkFQmEaqbd10m8
```

These values were computed using SHA-256/HMAC-SHA256 primitives independent of the Java class below. Good tests verify **body digest**, **canonical bytes**, and **raw MAC** before investigating latency.

Timestamp `1790000000` is fixed so golden tests are repeatable; **it does not ensure the request is valid under current wall-clock time**. For end-to-end authentication tests, use an injected test clock or generate a fresh timestamp/nonce and re-sign.

## 8. Java 17: Error Paths Reducing Sensitive Information Disclosure

The example below uses `MessageDigest.isEqual` on raw MAC tags and **dummy HMAC computation** when credentials are missing or ineligible. It **does not promise end-to-end constant-time**, does not replace an HTTP parser, and does not solve all cache/KMS risks.

### 8.1. Records and Verification Pipeline

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ErrorTimingVerifierV1 {
    private static final String VERSION = "HTTP-HMAC-ERROR-TIMING-V1";
    private static final String HMAC_ALGORITHM = "HmacSHA256";
    private static final long TIME_WINDOW = 300L;

    // HTTP adapter must preserve occurrences and reject duplicates/CRLF
    // before building Request. Never take authority from untrusted X-Forwarded-Host.
    public record Request(
        String method, String rawPath, String rawQuery,
        String trustedAuthority, String contentType,
        String clientId, String keyId, String timestamp,
        String nonce, byte[] exactBodyBytes
    ) {}

    // Server manages credentials: never read secrets from requests.
    public record Credential(
        String clientId, String keyId, String environment,
        String algorithm, boolean active, byte[] secret
    ) {}

    public record VerifiedPrincipal(String clientId) {}

    public interface CredentialStore {
        Optional<Credential> find(
            String environment, String clientId, String keyId);
    }

    public interface NonceStore {
        // True only when fresh claim succeeds; atomic/shared operation.
        boolean claim(
            String clientId, String nonce, long expiresAtEpochSeconds);
    }

    private ErrorTimingVerifierV1() {}

    private static void validate(Request r) {
        if (r == null || r.exactBodyBytes() == null
                || r.exactBodyBytes().length > 1_048_576
                || !"POST".equals(r.method())
                || !"/v1/charges".equals(r.rawPath())
                || !"currency=VND".equals(r.rawQuery())
                || !"api.example.test".equals(r.trustedAuthority())
                || !"application/json".equals(r.contentType())
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || r.timestamp() == null
                || !r.timestamp().matches("[1-9][0-9]{0,18}")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{16,64}")) {
            throw new IllegalArgumentException(
                "Malformed or unsupported signed request");
        }
        try {
            Long.parseLong(r.timestamp());
        } catch (NumberFormatException bad) {
            throw new IllegalArgumentException("Timestamp out of range", bad);
        }
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        validate(r);
        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(r.exactBodyBytes())
        );
        String text = String.join("\n",
            VERSION,
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "authority:" + r.trustedAuthority(),
            "content-type:" + r.contentType(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            bodyHash
        );
        return text.getBytes(StandardCharsets.UTF_8);
    }

    public static byte[] strictDecodeTag(String signature) {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Bad signature format");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException malformed) {
            throw new IllegalArgumentException("Invalid Base64url", malformed);
        }
        if (raw.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(raw).equals(signature)) {
            throw new IllegalArgumentException("Noncanonical signature");
        }
        return raw;
    }

    private static byte[] computeHmac(byte[] key, byte[] data)
            throws GeneralSecurityException {
        if (key == null || key.length < 32) {
            throw new IllegalStateException(
                "Missing/invalid server HMAC key configuration");
        }
        Mac mac = Mac.getInstance(HMAC_ALGORITHM);
        mac.init(new SecretKeySpec(key, HMAC_ALGORITHM));
        return mac.doFinal(data);
    }

    // environment and dummyKey are server-provided, never from HTTP.
    // store / nonceStore must fail-closed when backend unavailable.
    public static Optional<VerifiedPrincipal> verify(
            Request request, String receivedSignature,
            String environment, CredentialStore store,
            NonceStore nonceStore, byte[] dummyKey,
            long nowEpochSeconds
    ) throws GeneralSecurityException {
        // Structural errors may reject early at ingress; do not force
        // every malformed request to burn HMAC workload.
        byte[] input = canonicalBytes(request);
        byte[] receivedTag = strictDecodeTag(receivedSignature);

        // clientId/keyId are still UNAUTHENTICATED selectors.
        Optional<Credential> candidate = store.find(
            environment, request.clientId(), request.keyId());
        Credential c = candidate.orElse(null);
        boolean eligible =
            c != null
            && c.active()
            && environment.equals(c.environment())
            && request.clientId().equals(c.clientId())
            && request.keyId().equals(c.keyId())
            && HMAC_ALGORITHM.equals(c.algorithm());

        // For ineligible credentials: run dummy MAC computation over
        // the same canonical byte count; NEVER grant principal.
        byte[] key = eligible ? c.secret() : dummyKey;
        byte[] expectedTag = computeHmac(key, input);
        boolean macMatches =
            MessageDigest.isEqual(expectedTag, receivedTag);

        if (!eligible || !macMatches) {
            return Optional.empty(); // Same public authn error class.
        }

        long ts = Long.parseLong(request.timestamp());
        if (ts < nowEpochSeconds - TIME_WINDOW
                || ts > nowEpochSeconds + TIME_WINDOW) {
            return Optional.empty();
        }

        // Claim nonce AFTER HMAC; shared atomic store has proper TTL.
        if (!nonceStore.claim(
                c.clientId(), request.nonce(),
                ts + TIME_WINDOW + 1)) {
            return Optional.empty();
        }

        return Optional.of(new VerifiedPrincipal(c.clientId()));
    }

    // Only for checking golden fixtures; never transports secrets.
    public static String signForTest(Request r, byte[] testSecret)
            throws GeneralSecurityException {
        byte[] tag = computeHmac(testSecret, canonicalBytes(r));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }
}
```

### 8.2. What Reduces Timing Leaks and What Remains Uncovered

**What helps reduce leaks:**

- Schema-valid **unknown/revoked** keys still pass through an HMAC-SHA256 computation of matching input size rather than returning immediately before MAC.
- Format-valid 32-byte tags are compared via `MessageDigest.isEqual`, not prefix comparisons like `Arrays.equals` or `String.equals`.
- Authentication responses can map to one uniform public error class when the verifier returns empty.

**What is not guaranteed:**

- `CredentialStore.find` can differ in latency between cache hits/misses or KMS hits/misses. Dummy MAC **cannot** erase that signal.
- Malformed requests or bad signature encodings reject before MAC. This is a sound parser/DoS trade-off; do not claim all errors take equal time.
- Expired timestamps and duplicate nonces are checked **after MAC matches**; those branches still differ from bad-HMAC branches.
- Runtime JIT/GC, thread scheduling, CPU throttling, TLS, and gateway retries alter timing.
- `Credential.active()` is a simplified boolean for the lab; production requires rotation states, expiry, revocation, and cross-replica propagation.
- `NonceStore.claim` is an interface; real implementations must be atomic and fail closed, never two-step check-then-insert.
- `verify` assumes the HTTP adapter already detected **duplicate signatures/signed headers**, content coding, and framing; receiving parsed fields alone cannot prove wire validity.

**Never let dummy computation “legitimize” an invalid credential.** When a candidate is ineligible, the result must always be authentication failure, even if a tag mathematically matched the dummy HMAC.

### 8.3. Java 17 Golden Vector

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

byte[] secret = HexFormat.of().parseHex(
    "000102030405060708090a0b0c0d0e0f"
  + "101112131415161718191a1b1c1d1e1f"
);

var fixture = new ErrorTimingVerifierV1.Request(
    "POST",
    "/v1/charges",
    "currency=VND",
    "api.example.test",
    "application/json",
    "merchant-42",
    "key-2026-b",
    "1790000000",
    "S0meR4ndomNonce_9",
    "{\"chargeId\":\"ch-501\",\"amount\":250000}"
        .getBytes(StandardCharsets.UTF_8)
);

byte[] canonical = ErrorTimingVerifierV1.canonicalBytes(fixture);
if (canonical.length != 270) {
    throw new AssertionError("Golden canonical length changed");
}
String expectedTag =
    "1nEh3DznK0MakGC-QWXlIevpRNRlbKkFQmEaqbd10m8";
if (!expectedTag.equals(
        ErrorTimingVerifierV1.signForTest(fixture, secret))) {
    throw new AssertionError("Golden tag mismatch");
}
// Focuses on testing canonical bytes and HMAC.
// Timing/replay tests will use an injected clock, mock stores, and fresh requests.
```

This is solely a golden test, **not** proof of “constant-time execution.” Runtime timing evaluation must be **a separate test** with proper measurement and noise controls.

## 9. Measuring Timing Meaningfully Without False Conclusions

### 9.1. Do Not Use a Single `System.nanoTime()` Call to Claim Safety

Example:

```java
long start = System.nanoTime();
boolean ok = MessageDigest.isEqual(expected, received);
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

A **single-shot** measurement captures JIT compilation, scheduling, cache misses, and OS noise. Results prove neither constant-time behavior nor the presence/absence of an exploitable timing side channel. Especially on remote APIs, network variance easily dwarfs a few byte operations.

### 9.2. Designing Defensive Experiments

A disciplined relative evaluation:

1. **Define the question:** are you comparing unknown keys vs. known-key/bad-MAC to measure credential-lookup skew, or first-byte vs. last-byte wrong MACs to inspect comparison? Never mix questions.
2. **Hold input sizes constant:** method, URI, body length, header count, and signature format. Vary only the target factor.
3. **Use test data**, never production secrets. Prepare fixtures: unknown key, revoked key, active/bad MAC, active/good MAC/bad timestamp, replay, and authenticated/forbidden.
4. **Warm up the runtime**, use reproducible test seeds, interleave request classes, and repeat many iterations to mitigate ordering bias.
5. **Measure at multiple layers:** unit level around `computeHmac`, full HTTP gateway latency, and categorized service store/replay telemetry.
6. **Examine distributions**, not just averages. Report p50/p95/p99 or density plots, sample counts, confidence/variance intervals, and CPU/JIT/GC/cache state.
7. **Test operational configurations:** cache hits/misses, multiple replicas, network hops, and controlled load.
8. **Re-verify** after changes to avoid trusting a fluke run. If a gap appears, isolate and confirm the root cause.
9. **Never treat passing measurements** as cryptographic proof of constant-time. Conclusions apply only to the tested code path, runtime, and environment.

### 9.3. Sample Result Recording Table

| Group | Condition | Functional Assertion | Recorded Latency |
| --- | --- | --- | --- |
| G1 | Unknown key, valid-format signature | Generic `401`, no principal granted | p50/p95/p99 + sample count |
| G2 | Active key, wrong HMAC | Same public authn response class | Compare with G1 |
| G3 | Revoked key, valid tag under old secret | Rejected across all replicas | Compare with G1/G2 |
| G4 | Valid MAC, expired timestamp | Freshness reject | Compare separately with G2 |
| G5 | Valid MAC, duplicate nonce | Replay reject | Compare separately with G4 |
| G6 | Authn pass, missing scope | `403` or policy deny | Do not force identical to `401` |
| G7 | Credential store unavailable | Fail closed, ops alert emitted | Do not treat like a lookup miss |

Before running, define **acceptance thresholds based on the threat model** (information sensitivity, caller query budget, network, SLA, and capacity). Never invent arbitrary absolute thresholds like “a delta under 1 ns is safe.”

### 9.4. Statistical Significance Does Not Equal Exploitability

A statistically significant delta is not automatically remotely exploitable; conversely, noisy measurements showing no delta do not prove the absence of leaks. Evaluate **attacker input control, query budget, rate limiting, environment stability**, and what information could be inferred.

If a product carries high timing-leakage risk (such as key auth for high-value multi-tenant infrastructure), engage specialized security reviews and community-vetted side-channel testing methods rather than relying on homegrown benchmarks.

## 10. Proxies/Gateways Can Leak Error Timing Even When Java Comparison Is Sound

```mermaid
flowchart LR
    C["Client measuring end-to-end latency"] --> G["WAF / CDN / Gateway"]
    G --> P["HTTP parser / canonicalizer"]
    P --> K["Credential lookup + HMAC"]
    K --> N["Freshness + nonce store"]
    N --> B["Backend authorization"]
    G -. "Early reject / cache / retry" .-> T["Differing latency or response shape"]
    K -. "Lookup hit/miss" .-> T
    N -. "Store I/O" .-> T
```

Sources of difference outside Java:

| Layer | Divergent Error Path | Mitigation |
| --- | --- | --- |
| WAF/CDN | Blocks malformed headers at edge returning HTML unlike backend JSON | Classify by error type; do not leak credential state |
| Gateway | Unknown keys handled at edge, known keys forwarded to service | Pin trust boundary; avoid unintended oracles |
| Reverse proxy | Retries backend on `503` or timeout | Ensure retries do not betray auth state differences |
| HTTP parser | Duplicate headers rejected before verifier | **Correct** for malformed input; never “balance” by accepting ambiguity |
| Credential cache | Negative cache for unknown keys, KMS reads for active keys | Measure hits/misses, curb metadata leaks, rate limit |
| Nonce store | Redis touched only after valid MAC | Proper order against DoS/replay; avoid overly verbose public errors |
| Load balancer | Routes to different regions/instances by header | Keep policy consistent; distrust spoofed forwarded data |
| Backend | `403` queries resource DB, `401` does not | Different semantics; control enumeration if resources are sensitive |

A gateway might rewrite method/URI/authority/body **after** HMAC verification; the tag then protects a different request than what is executed. That is a **data integrity bug** independent of timing. Gateways must verify prior to rewriting or forward original representations and verified principals over an **authenticated internal channel**.

HTTP/2 and HTTP/3 use lowercase field names and different framing than HTTP/1.1. Tests must verify canonical components and duplicate handling rather than signing raw HTTP/1.1 wire framing. Never trust external `X-Verified-Client` or `X-Original-URI` headers.

## 11. Replay, Key Rotation, and Permissions: Error Timing Does Not Replace Business Controls

### 11.1. Replay Protection After HMAC

A valid HMAC does not prove freshness. The server must check `X-Timestamp` within a window (e.g., ±300 seconds) and **atomically** claim `X-Nonce` in a shared store. Claim nonces **after** valid HMACs so unauthenticated attackers cannot burn other clients’ nonces.

If a request is replayed, the recomputed HMAC still matches, yet the nonce is already used. Its timing path may differ from an invalid-HMAC request because it touches the nonce store; that is no reason to skip nonce checks to “equalize timing.” **Replay resistance outweighs hiding every timing delta.**

When the nonce store fails or cannot claim with required certainty, sensitive endpoints must **fail closed**. Never turn backend errors into request acceptance.

### 11.2. Key Rotation and Revocation

`X-Key-Id` sits in the canonical request and selects credentials by `(environment,clientId,keyId)`. During rotation, a bounded overlap window may permit old and new keys; clients must pick the **right key ID**, and servers must never try every secret until a tag matches.

Upon secret compromise, revoke the old key across all verifiers and caches. An HMAC tag computed with the old secret **can still be mathematically valid**; `REVOKED` status must block authentication. Never alter algorithms or skip revocation checks just to smooth error-path timing.

### 11.3. Authorization Is a Separate Step

A request from `merchant-42` with a valid HMAC, timestamp, and nonce can still ask to read or create transactions for `merchant-73`. The server must verify **verified principal, scope/action, and resource ownership**, returning `403` or an appropriate resource-hiding policy.

Do not force `403` for an authenticated principal to have identical latency to `401` for an unauthenticated caller in all cases. The objective is keeping **unauthorized parties** from inferring sensitive resources or credentials while keeping authn and authz classifications accurate.

## 12. Hands-On Test Suite for “Timing in Errors”

Combine **unit**, **golden**, **functional error-path**, **measurement**, and **HTTP integration** tests. Each case should specify **required outcome** and **observed timing metric**, avoiding claims like “must match to the nanosecond.”

### 12.1. Primitives and Canonicalization

| Test | Input | Expected |
| --- | --- | --- |
| C01 | Golden canonical fixture `HTTP-HMAC-ERROR-TIMING-V1` | 11 lines, 270 UTF-8 bytes |
| C02 | Exact JSON body fixture | SHA-256 matches `01de6745...11eb52` |
| C03 | Test secret `00..1f`, canonical bytes | Raw HMAC `d67121dc...75d26f` |
| C04 | Expected Base64URL tag | `1nEh3DznK0MakGC-QWXlIevpRNRlbKkFQmEaqbd10m8` |
| C05 | Compare valid raw 32-byte tag | `MessageDigest.isEqual` returns true |
| C06 | Compare tag wrong at first byte | Returns false; no custom early-exit compare used |
| C07 | Compare tag wrong at last byte | Returns false; same comparison primitive |
| C08 | 42- or 44-char signature | Format reject; truncated tags disallowed |
| C09 | Signature with `+`, `/`, `=`, or whitespace | Rejected under V1 Base64URL |
| C10 | Noncanonical Base64URL alias | Rejected by re-encode validation |
| C11 | Alter method/path/query/body keeping tag | HMAC mismatch or validation reject |
| C12 | Alter key ID/client ID after signing | Credential reject or HMAC mismatch |

### 12.2. Authentication Errors and Public Responses

| Test | Error Path | Mandatory Expectation |
| --- | --- | --- |
| E01 | Schema-valid unknown key ID | Authn reject without leaking key existence |
| E02 | Owner-matched key with wrong raw HMAC | Authn reject, same public response class as E01 |
| E03 | `REVOKED` key | Reject even when tag is mathematically valid |
| E04 | Key belonging to another tenant | Never use another owner’s secret |
| E05 | Malformed key ID schema | Reject before lookup; do not pretend all inputs are constant-time |
| E06 | Duplicate `X-Signature` header | Reject at parser/ingress |
| E07 | Header with CR/LF/obs-fold | Reject; do not trim to pass |
| E08 | Key with unsupported algorithm | Never fall back to HMAC-SHA1; fail closed |
| E09 | CredentialStore unavailable | Fail closed, internal outage code |
| E10 | Invalid HMAC in valid Base64URL format | Do not claim nonce, do not grant principal |
| E11 | Valid HMAC with stale timestamp | Freshness reject |
| E12 | Valid HMAC with used nonce | Replay reject |
| E13 | Two instances claim same nonce | At most one atomic claim succeeds |
| E14 | NonceStore unavailable | Fail closed; grant no principal |
| E15 | Authn succeeds, missing permission | Authz deny `403`/policy, never misclassified as MAC error |
| E16 | Caller-supplied backend role header | Grants no role/admin access |
| E17 | JCA provider failure or missing secret record | Fail closed, alert/readiness impact |
| E18 | Unknown key and bad MAC share `401` yet differ in headers/body | Regression test catches information disclosure |

### 12.3. Measurement and Infrastructure

| Test | Measurement Condition | What to Observe |
| --- | --- | --- |
| M01 | Active bad-MAC vs. unknown key | p50/p95/p99 and confidence bounds, not single runs |
| M02 | Active bad-MAC vs. revoked key | Latency/response shape, metadata leaks |
| M03 | MAC wrong at first byte vs. last byte | No dependency from custom early-exit compare |
| M04 | Malformed format vs. valid-format tag | Parser path allowed to differ; CPU capped |
| M05 | Cache hit vs. miss | Measure store latency skew |
| M06 | With/without dummy HMAC in isolated env | Understand overhead and skew reduction |
| M07 | Gateway/HTTP2 vs. direct backend (test env) | Verify trust boundary and policy drift |
| M08 | Two replicas/regions | Latency varies, yet revocation/replay policy stays uniform |
| M09 | CPU load, warmup, JIT/GC | Do not draw conclusions from noisy distributions |
| M10 | Rate limiting against repeated credential guesses | Detect and curb abuse without leaking key existence |
| M11 | Error response headers/body size by authn class | Ensure key state is not leaked |
| M12 | Oversized request or duplicate signed fields | Early reject prevents DoS; skip dummy work |

### 12.4. Do Not Rely on Single-Class Round-Trip Tests

If `sign` and `verify` share a bug in canonical header parsing, a round-trip test can still pass. Use **independent** golden vectors and integration tests across separate gateway/SDK stacks. Treat timing tests as **complementary**, never as a substitute for verifying MAC/nonce/key-state/authorization correctness.

## 13. Real-World Scenarios and Analysis

### A. “Both responses are 401, so nothing leaks”

Unknown keys return right after a database miss, while known keys with bad MACs compute HMAC before returning `401` with identical JSON.

**Analysis:** Identical status and body are **not enough**. Timing, caching, and auxiliary headers can still differ. Evaluate the threat model, measure distributions in a controlled environment, consider dummy HMAC for valid-format inputs plus rate limiting, and never promise constant-time across the entire endpoint.

### B. “Using `MessageDigest.isEqual` makes it completely safe”

A team replaces `Arrays.equals` with `MessageDigest.isEqual` and declares the whole system immune to timing attacks.

**Analysis:** Tag comparison is improved, yet lookup hits/misses, revocation branches, HTTP parsing, freshness, nonce stores, and authorization can still leak differences. Test the full pipeline, response shapes, and gateways.

### C. “Make every request sleep 100 ms”

A gateway attempts to stop timing leaks with `Thread.sleep(100)` on all errors.

**Analysis:** Fixed delays do not erase underlying DB/cache deltas; added jitter can still be averaged out over many requests. Sleeping causes resource exhaustion under floods. Fix leak sources and enforce rate limits; pacing is at best a measured secondary layer.

### D. “Can a revoked key running dummy HMAC pass?”

A verifier swaps in a dummy key for revoked credentials, runs HMAC, and accidentally checks only `tagMatches` before granting a principal.

**Analysis:** **Critical flaw.** Authentication must always require `eligible && tagMatches` plus key state checks. Dummy work only narrows timing skew and must **never** validate a credential.

### E. “Valid HMAC has different response timing because of nonce”

A client with a valid secret receives `401` on replay; bad HMACs return faster by skipping the nonce store.

**Analysis:** The ordering is correct: **never claim nonces before MAC**. Do not reverse the order just to equalize timing, as that creates a DoS vector. Consider generic errors if warranted, while keeping atomic anti-replay across instances.

### F. “Gateway alters request after verification”

The gateway properly verifies HMAC on `POST /public/v1/charges`, then rewrites to an internal path; the backend uses an unsigned header to decide ownership. Response timing looks uniform.

**Analysis:** Uniform timing does not ensure signed data integrity. Preserve **semantic binding** between the verified request and executed request; restrict rewrites, forward trusted principals, and check authorization separately.

### G. “If the secret is leaked, does reducing timing help?”

An adversary with a compromised shared secret crafts new requests with fresh timestamps/nonces and valid tags. The server uses `MessageDigest.isEqual`, dummy HMACs, and generic error responses.

**Analysis:** No. Timing mitigations cannot stop **credential compromise**. Revoke the key, propagate revocation rapidly, issue a new secret, and audit activity. Key rotation/revocation is an independent control.

## 14. Evaluation Checklist for Timing in Errors

- [ ] Threat model specifies where attackers observe latency/responses, at what rate, and which information is sensitive.
- [ ] Full 32-byte HMAC-SHA256 tags are strictly decoded from 43-char Base64URL; malformed/noncanonical/truncated inputs rejected.
- [ ] Compare **raw MAC bytes via `MessageDigest.isEqual`**, without text comparison or early-exit tag comparators.
- [ ] Never claim the entire endpoint is constant-time merely because tag comparison was hardened.
- [ ] Credential lookup scopes by environment/client/key ID; verifies owner, algorithm, validity window, and `REVOKED` status.
- [ ] Unknown key, revoked key, and invalid MAC share public responses that **do not disclose** key existence or lifecycle per threat model.
- [ ] Evaluate dummy HMAC for invalid credentials on **bounded valid inputs**; never let dummy keys create principals.
- [ ] Never insert arbitrary sleeps/jitter instead of parser bounds, proper MAC comparison, and credential policies.
- [ ] HTTP parser blocks duplicates, CRLF, obs-fold, and malformed signed fields prior to coalescing; never equalize timing by accepting bad inputs.
- [ ] Timestamp/nonce are inside canonical input, freshness-checked, and atomically claimed **after valid HMAC**.
- [ ] Nonce store/KMS/provider outages **fail closed** with alerts and distinct internal error codes, never treated as authn success.
- [ ] Gateway/proxy/HTTP2 and backend agree on canonical method, URI, authority, headers, and body digest.
- [ ] Principals come from verified credentials, never caller-forwarded role/identity headers; authorization checks scope/action/resource separately.
- [ ] Test golden canonical bytes/HMAC, unit comparisons, error response shapes, p50/p95/p99 measurements, and cache/replica skew.
- [ ] Rate-limit credential guessing, avoid high-cardinality metrics, and redact secrets/signatures from telemetry.
- [ ] Rotation and revocation stay consistent across all verifiers; never try all keys or fall back on crypto to “save” invalid requests.
- [ ] Before release, document **achieved timing-risk reduction** and **residual risk**; never claim timing side channels are 100% eliminated.

**Conclusion:** *Timing in errors* is the information risk that arises when error paths in an HMAC verifier consume different resources and return distinguishable responses. A solid design uses **constant-time raw MAC comparison**, parser limits, trusted credential lookups, error responses that avoid leaking key states, and **selective work balancing** on high-risk branches. Even then, timestamp/nonce freshness, key revocation, end-to-end gateway integrity, and **independent authorization** remain mandatory—none can be replaced by any timing trick.
