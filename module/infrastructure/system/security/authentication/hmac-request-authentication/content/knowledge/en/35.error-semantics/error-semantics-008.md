# Body Mismatch: Error Semantics in HMAC HTTP Request Authentication

## 1. Context and Objectives

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client signs an HTTP request using HMAC with a **shared secret** and an agreed **canonical request**. The contract may include the HTTP method, URI, selected headers, and/or body content inside the signed data. The server verifies the signature, blocks replay with timestamps/nonces, handles key rotation, and only afterward makes authorization decisions.

Within the **Error semantics** chapter, the **Body mismatch** lesson explains the scenario where *the client signed one body, yet the server verifies against a different byte sequence*. Consequently, the HMAC signature fails to match; the request must be blocked before business execution, even if the JSON looks identical to the human eye.

A common scenario:

~~~text
Client builds body A → hash(A) → signs canonical request → sends request
                                         |
                                         v
                                Gateway / proxy
                                  alters body
                                         |
                                         v
Service receives body B → hash(B) → rebuilds canonical → different HMAC
                                         |
                                         v
                    Reject authentication; do not execute business logic
~~~

After this lesson, learners will know how to:

1. Distinguish **body byte differences**, **canonical request errors**, and **syntactically valid bodies violating business rules**.
2. Identify why JSON, charset, line endings, compression/decompression, or middleware re-reading/rewriting the body cause HMAC mismatches.
3. Choose HTTP status codes and responses that do not disclose sensitive information.
4. Design a Java verifier using the exact body bytes, enforcing size limits, comparing signatures, and preserving the body for downstream handlers.
5. Test failures across client, gateway/proxy, and service without accidentally bypassing verification.

## 2. What Exactly Is “Body Mismatch”?

Suppose an `HMAC-V1` contract defines a canonical request consisting of:

~~~text
HMAC-V1
<METHOD>
<PUBLIC_RAW_PATH>
<RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP>
<NONCE>
<HEX_LOWERCASE_SHA256(BODY_BYTES)>
~~~

The client then computes:

~~~text
bodyDigest = lowercaseHex(SHA256(originalBodyBytes))
canonical  = joinWithLF(definedFieldsAndBodyDigest)
signature  = Base64(HMAC-SHA256(sharedSecret, UTF8(canonical)))
~~~

The server must reconstruct the fields per **exact contract** and compute the HMAC. If the body bytes changed, `SHA256(originalBodyBytes) != SHA256(serverBodyBytes)` with overwhelming probability; the canonical string differs and the signature becomes invalid.

Distinctions to maintain:

| Symptom | What Went Wrong | Typical Handling |
|---|---|---|
| Client signed body A, sent body B | Integrity of signed body | Invalid HMAC → 401 per API policy |
| Body intact, but gateway rewrote signed URI | Canonical request misaligned | Invalid HMAC → 401; fix contract/routing |
| Body/URI intact, wrong secret or key ID | Wrong key used for verification | Unauthenticated → 401 |
| Valid signature, JSON unparseable | Payload syntax error after auth | 400 Bad Request (per API) |
| Valid signature, valid JSON missing business fields | Payload validation | 400 or 422 per contract |
| Valid signature, principal lacks permission | Authorization | 403 Forbidden |
| Body too large before reading/hashing | Resource limit | 413 Content Too Large |
| Key store/nonce store unreachable | Unable to verify safely | 503 or appropriate server error; fail closed |

**A body mismatch is an authentication data integrity failure**, not automatically an “invalid JSON” error. The server might parse body B into a valid object, yet that proves nothing about whether body B was what the client signed.

### 2.1. Byte Body vs. Object Body

The following two payloads have equivalent JSON meaning:

~~~json
{"amount":125000,"currency":"VND"}
~~~

~~~json
{ "currency": "VND", "amount": 125000 }
~~~

However, the bytes containing spaces and field ordering differ; SHA-256 over the raw bytes differs as well. If the contract signs the **raw body**, never parse the body into a `Map` and re-serialize it to compute the HMAC: field order, whitespace, Unicode escapes, number formatting, and line endings can all change.

For two semantically equivalent JSON payloads to yield the same signature, the system must **specify an explicit canonical JSON standard** and apply it uniformly on all sides. Never invent ad-hoc “JSON normalization” solely in the verifier; doing so changes the object being authenticated and introduces ambiguity if business parsers interpret differently from the canonicalizer.

### 2.2. Empty Body, Absent Body, and Whitespace Body

If the contract signs body bytes, a request without a body is typically treated by convention as an **empty byte array**. The SHA-256 hash of 0 bytes is:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

That is **not** the hash of the literal string `null`, `"{}"`, `"[]"`, `" "`, or a newline. If an API distinguishes “no body” from “0-length body”, encode that distinction explicitly in the signing contract; never let one side implicitly use `null` while the other uses `byte[0]`.

## 3. Common Causes of Body Mismatches

| Source of Change | Example | How to Detect |
|---|---|---|
| Client serializer | Signed compact JSON, HTTP client sends pretty-printed JSON | Compare digest right before signing and at actual wire layer |
| Charset/encoding | Signed UTF-8, sent UTF-16 bytes or added BOM | Inspect byte array and `Content-Type`/charset |
| Line endings | `\n` turned into `\r\n` or trailing newline added | Compare length, SHA-256, and hex in non-sensitive fixtures |
| JSON escaping | `"\u00e9"` replaced by UTF-8 `é` | Both parse identically yet bytes differ |
| Gateway/WAF | Parses and re-serializes JSON, normalizes whitespace, injects fields | Compare digests at client, post-proxy, and pre-verifier |
| Compression | Client signs gzip bytes, proxy decompresses before verify | Lock down whether signing occurs before or after content decoding |
| Service middleware | Filter reads/transforms body ahead of HMAC filter | Check filter order and wrapper/decorator |
| Multipart/form | Proxy alters boundary, encoding, or field order | Test exact byte representation per contract; never sign arbitrarily parsed form data |
| SDK retry | Body rebuilt while reusing stale timestamp/nonce/signature | Recompute signature over the exact payload of each attempt |
| Streaming / upload | Partial body dropped, buffer pre-read, body truncated by limits | Test EOF, size bounds, backpressure, limits, and replay |

Not every network-layer difference changes the **body representation**. For example, HTTP/1.1 chunked transfer may be reassembled by a proxy into a single byte stream with identical content; if the contract signs **entity content bytes**, wire chunk boundaries need not be signed. Conversely, `Content-Encoding: gzip` defines a content representation layer: if a proxy decompresses it, the bytes received by the application layer change. The contract must state precisely which bytes are signed and at which stage relative to content decoding.

### 3.1. Body Altered Even for the Same JSON Object

A seemingly harmless snippet:

~~~java
// Pattern likely to cause mismatches when signing raw body:
Map<String, Object> parsed = objectMapper.readValue(
        requestBytes, new TypeReference<>() {});
byte[] rebuilt = objectMapper.writeValueAsBytes(parsed);
String bodyHash = sha256Hex(rebuilt);
~~~

This hashes `rebuilt` instead of `requestBytes`. Hash the **exact bytes signed by the client per contract** and pass those bytes into verification. Deserialization for business validation should run **after authentication succeeds**.

### 3.2. Proxies Modifying the Body Between Hops

Example:

~~~mermaid
flowchart TD
    A[Client: JSON A] --> B[HMAC signs SHA-256 of A]
    B --> C[API gateway]
    C --> D{Does proxy transform body?}
    D -- No --> E[Service receives A]
    D -- Yes: reserialize / decompress --> F[Service receives B]
    E --> G[Hash A; signature matches]
    F --> H[Hash B; signature fails]
    G --> I[Continue authn and authz]
    H --> J[401; business logic does not run]
~~~

The preferred solution is defining **a canonical representation preserved across all hops**. Disable transformations on raw-byte-signed routes, or agree on a versioned canonicalization rule between client and server. If the gateway intentionally transforms the body, redesign the authentication boundary (for instance, gateway verifies the original signature and issues a protected assertion); never silently “drop the body from the signature”.

### 3.3. Bugs Reading the Body Inside the Service

In **Spring MVC**, servlet request bodies are normally read from an input stream. If a custom filter reads the stream to compute the hash and calls `chain.doFilter` without re-providing the body to the controller, the controller may receive an empty body. `ContentCachingRequestWrapper` caches bytes already read, yet **does not automatically replay an already consumed input stream**. When both filter and handler must read the payload, a true size-bounded replaying wrapper is needed.

In **Spring WebFlux**, `request.getBody()` is a `Flux<DataBuffer>`. Once a filter consumes the publisher, the forwarded request must wrap it in a `ServerHttpRequestDecorator` providing the bytes again. When using `DataBufferUtils.join(...)`, enforce size bounds, release buffers per contract, and avoid `block()` on the event loop.

If the body is consumed before hashing, the server may inadvertently hash **`byte[0]`** instead of the real request; that is a pipeline bug, not proof the client sent an empty payload.

## 4. Choosing HTTP Status and Error Content

A request hitting an **HMAC-mandatory** endpoint whose signature mismatches due to an altered body must be handled as an **unauthenticated request**. In this lesson's API, the consistent choice is **401 Unauthorized**, with `WWW-Authenticate` per contract. Do not return details helping an attacker distinguish “client ID exists”, “actual body hash”, “expected signature”, or “which secret is active”.

Response example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="signed-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

`HMAC` in the challenge header is the **illustrative API's custom scheme**, not a universal convention understood by every HTTP client. A server returning 401 should send a challenge per HTTP contract, while clients need explicit documentation on constructing and transmitting signatures.

Do not return:

~~~json
{
  "expectedBodySha256": "server-computed-hash",
  "expectedSignature": "server-computed-signature",
  "secretId": "internal-detail"
}
~~~

Such a response leaks sensitive diagnostic data and acts as an oracle helping adversaries probe the signing mechanism. Keep error messages short and stable; log specific codes in secure server-side logs, such as `AUTH_SIGNATURE_MISMATCH`, yet avoid labeling it `BODY_MISMATCH` without **proof** that specifically the body differed (a wrong signature can also stem from method, URI, key, timestamp, or nonce).

### 4.1. Do Not Confuse with Parsing or Business Validation Errors

Processing pipeline should be:

~~~text
HTTP request
  → size limits and basic HTTP structure checks
  → determine body representation per contract
  → verify HMAC, timestamp, nonce, and key
  → authentication succeeds
  → authorization (permissions / tenant / resource)
  → parse and validate business payload
  → controller executes
~~~

Parsing order can vary for framework or validation needs, provided **no side effects occur and the payload is never trusted prior to authentication**. If the body violates HTTP syntax, the error may be caught before HMAC. If the body is invalid JSON yet its bytes were properly signed, that is a parsing/validation issue; the status is typically 400 rather than 401.

| Condition | Illustrative Status | Meaning |
|---|---|---|
| Invalid HMAC signature even if body parses | **401** | Not validly authenticated |
| Missing required key ID/signature | **401** | Missing valid proof |
| Timestamp outside window or reused nonce | **401** | Request failed authentication |
| Malformed HTTP header per contract | **400** (or 401 per agreed authn policy) | Input syntax error |
| Unsupported API content type | **415** | Unsupported Media Type |
| Body exceeds application limit | **413** | Content Too Large |
| Valid signature, lacking authority | **403** | Forbidden after authentication |
| Valid signature, JSON violates schema | **400/422** per contract | Content validation |
| Key/nonce store failure | **503** (example) | Cannot verify, fail closed |

For an authenticated request lacking permissions, return **403** from the authorization layer. HMAC does not replace access control. Never return 403 simply because a signed body mismatched.

## 5. Java 17+ Example: Signature Verification Bound to Body Bytes

This example isolates **HMAC computation over body bytes** to highlight where mismatches arise. The HTTP adapter remains responsible for bounding and buffering the body, checking header syntax, resolving the trusted **public request target** behind proxies, and fetching the secret assigned to the key ID. This example does **not** replace a complete nonce store, key rotation, authorization, or security filter.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacBodyVerifier {
    private HmacBodyVerifier() {}

    public static String sha256Hex(byte[] originalBody) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(originalBody);
            return HexFormat.of().formatHex(digest);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    // All components have passed format, uniqueness, and source trust checks.
    // rawQuery = "" when the URI has no query string.
    public static String canonical(
            String method, String publicRawPath, String rawQuery,
            String keyId, String timestamp, String nonce, byte[] originalBody) {
        return String.join("\n",
                "HMAC-V1",
                method,
                publicRawPath,
                rawQuery,
                keyId,
                timestamp,
                nonce,
                sha256Hex(originalBody));
    }

    public static boolean signatureMatches(
            byte[] sharedSecret, String canonical, String signatureBase64) {
        // HTTP adapter must bound signature/header length before calling.
        if (signatureBase64 == null || signatureBase64.length() > 256) {
            return false;
        }
        final byte[] received;
        try {
            received = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (received.length != 32) {
            return false; // HMAC-SHA256 outputs 32 bytes.
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(sharedSecret, "HmacSHA256"));
            byte[] expected = mac.doFinal(
                    canonical.getBytes(StandardCharsets.UTF_8));
            return MessageDigest.isEqual(expected, received);
        } catch (GeneralSecurityException e) {
            // Crypto provider errors are operational failures, not bad credentials.
            throw new IllegalStateException("Cannot verify HMAC", e);
        }
    }
}
~~~

In this code:

- The hash is computed directly on `originalBody`; never convert the byte array to a `String`, trim, or re-serialize JSON.
- `canonical` uses fixed LF delimiters and exact field ordering per contract. **Inputs containing newlines or control characters must be rejected beforehand** to avoid ambiguity across field boundaries.
- Base64 signatures are strictly decoded, length-bounded, and compared byte-wise with `MessageDigest.isEqual`; never use `String.equals` to compare MACs.
- Each verification instantiates a dedicated `Mac` because `Mac` is stateful/mutable and not thread-safe across concurrent requests.
- Never log `sharedSecret`, sensitive `canonical` data, expected HMAC, or client signatures.

### 5.1. HTTP Adapter Flow to Implement

~~~text
HMAC filter on signing-required routes:
    enforce body size limit before buffering/hashing
    preserve raw bytes per contract for both verifier and handler
    read exact single value for each mandatory HMAC header
    validate version, algorithm, encoding, and syntax
    resolve trusted public method/URI across proxies
    fetch active key by key ID from server-side key store
    check timestamp against configured clock/window

    canonical = HmacBodyVerifier.canonical(..., bodyBytes)
    if !HmacBodyVerifier.signatureMatches(secret, canonical, signature):
        return 401 and halt filter chain

    claim nonce atomically in shared nonce store
    if nonce already used: return 401 and halt
    if nonce/key store error: return 503 and halt

    construct Authentication from server-side client/tenant/authorities
    proceed to authorization
    if lacking permission: return 403, do not run business logic
    if permitted: forward intact body to handler
~~~

Never downgrade to “body hash is advisory only” upon seeing signature mismatches. If the contract declares the body is signed, dropping `bodyDigest` from the canonical string voids request integrity guarantees.

### 5.2. Do Not Treat a Body-Digest Header as Source of Truth

Some protocols carry `X-Content-SHA256` or `Digest`/`Content-Digest` on the request. Even then, the server must still **compute the digest itself from the received body**, compare it against the declared value, and ensure the digest is bound into the HMAC per contract. Trusting a client-sent header by signing/checking only the header without inspecting the body allows sending payload bytes that differ from the declared digest.

For example, if the canonical string only includes `X-Content-SHA256`, the service must verify:

~~~text
digestHeader == SHA256(actualBodyBytes)
AND
signature == HMAC(secret, canonicalIncludingDigestHeader)
~~~

If either condition fails, the request must not execute business logic. On error, return a single generic authentication response per policy to avoid giving attackers extra oracles.

## 6. Unit Testing Body Mismatches

A clear test: generate a signature for body A, then verify **the same signature** against a slightly altered body B. The JUnit 5 snippet below assumes the relevant imports are present in test sources:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacBodyVerifierTest {
    @Test
    void changedBodyFailsAuthentication() throws GeneralSecurityException {
        byte[] secret = "test-secret-only".getBytes(StandardCharsets.UTF_8);
        byte[] bodyA = "{\"amount\":125000,\"currency\":\"VND\"}"
                .getBytes(StandardCharsets.UTF_8);
        byte[] bodyB = "{ \"currency\": \"VND\", \"amount\": 125000 }"
                .getBytes(StandardCharsets.UTF_8);

        String canonicalA = HmacBodyVerifier.canonical(
                "POST", "/api/payments", "", "client-a",
                "2026-11-28T03:20:00Z", "nonce-123", bodyA);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        String signatureA = Base64.getEncoder().encodeToString(
                mac.doFinal(canonicalA.getBytes(StandardCharsets.UTF_8)));

        assertTrue(HmacBodyVerifier.signatureMatches(
                secret, canonicalA, signatureA));

        String canonicalB = HmacBodyVerifier.canonical(
                "POST", "/api/payments", "", "client-a",
                "2026-11-28T03:20:00Z", "nonce-123", bodyB);
        assertFalse(HmacBodyVerifier.signatureMatches(
                secret, canonicalB, signatureA));
    }
}
~~~

This test directly validates that HMAC protects body bytes, **not that the entire HTTP protocol is protected**. In production, add signature vectors computed independently of the verifier (along with fixed test vectors) to ensure the same canonicalization bug does not leave both signer and verifier green.

### 6.1. Essential Test Matrix

| Test Case | Expectation |
|---|---|
| Signed body A, exact bytes A sent | Valid HMAC if method/URI/key/timestamp/nonce also pass |
| Signed body A, body B differs by one space | 401; handler never called |
| JSON field order changed with identical semantics | 401 when signing raw body |
| Trailing newline added or removed in body | 401 |
| UTF-8 BOM, Unicode escapes, or charset altered | 401 if signed bytes change |
| Absent body vs. empty body | Per contract convention; exact hash of `byte[0]` if treated identically |
| Declared digest header differs from computed digest | Authentication rejected; header never trusted |
| Malformed Base64/oversized/duplicate signature headers | Rejected; never searches multiple values for a match |
| Valid signature, malformed JSON | 400/422 per validation contract after auth |
| Body exceeds gateway/service limit | 413, no unbounded buffering |
| Gateway decompresses/rewrites body outside contract | Rejected; never silently drop body checks |
| Valid HMAC, missing authority | 403, no side effects |
| Revoked or out-of-window Key ID | 401 |
| Reused nonce sent to two replicas | At most one request claims the nonce |
| Key/nonce store unavailable | Fail closed, 503 or appropriate system error |

For every rejection test, assert both the **status** and **zero side effects** (no payment saved, no event emitted, no downstream service invoked). Checking status alone while the filter continues the chain misses severe bugs.

## 7. Testing Across Gateways and Proxies

Suppose the client signs:

~~~text
POST https://api.example.test/public/v1/payments?source=partner
body = {"amount":125000,"currency":"VND"}
~~~

The gateway may rewrite `/public/v1/payments` to `/payments`. If the canonical request includes the **public path**, the service must obtain the public target from a verified, protected source and bind it to the actual internal endpoint. If the canonical body signs raw bytes, proxies must preserve those body bytes to the service or perform a clearly contracted handoff.

End-to-end tests should traverse the real proxy:

1. **Happy path:** send a validly signed body through the proxy; gateway applies only allowed route rewrites; service succeeds per API and the handler runs exactly once.
2. **Altered body:** configure test proxy to turn JSON A into JSON B while keeping signature A. Service must return 401 and create no transaction.
3. **Altered path/query:** body unchanged, yet signed public target modified; service rejects unless normalized per explicit contract.
4. **Compression:** send `Content-Encoding: gzip`, verifying whether the client signs compressed or decompressed bytes per policy; out-of-contract transforms must be rejected.
5. **Metadata spoofing:** client sends forged `X-Original-URI`/`X-Forwarded-*`/`X-Internal-Public-Target`. Ingress must strip/overwrite internal headers; service trusts only authenticated hops and valid route mappings.
6. **Two replicas:** resend the same signed request across different replicas to confirm the nonce store is **atomic and shared**.
7. **Key rotation:** sign with new/old keys during overlap; after revocation, reject the old key across all replicas.

Collect **digests, lengths, and correlation IDs** at permitted inspection points, never logging sensitive payloads or secrets. If client and server hashes diverge, verify both sides are hashing **the same representation layer** before blaming the proxy for data corruption.

### 7.1. Diagnosing “Body Mismatch”

To find root causes without logging full request contents:

1. Fix a body fixture with a known outgoing byte array and compute its digest prior to signing.
2. Use an HTTP client capable of sending **the exact signed bytes** (without letting a library re-serialize an object a second time).
3. In a controlled test environment, measure body byte length/digest at the gateway before and after transforms, and at the service **right before the verifier**.
4. If digests differ, inspect JSON serialization middleware, charset, newlines, gzip, multipart handling, and body buffering.
5. If digests match yet HMAC fails, inspect method, public URI/query, signed headers, signature encoding, key ID, and canonical separators.
6. If the signature matches yet the request still fails, inspect timestamp, nonce, key status, authorization, or payload validation per the actual status returned.

**Never infer “body differed” from HTTP 401 alone.** A generic 401 is intentional to minimize auth information leaks; detailed diagnosis belongs to test fixtures and restricted internal logs.

## 8. How Anti-Replay and Key Rotation Interact with Body Integrity

If an attacker replays the exact body and signature, the HMAC still matches. That is not a body mismatch—it is a **replay**, requiring timestamp/nonce checks. Nonces must be claimed atomically in a shared store (such as Redis `SET NX PX` or equivalent) after valid signature and before side effects. TTL must cover the window during which an accepted request could still be replayed; never use two separate “check then insert” operations.

Conversely, if a client retries the same transaction while **modifying the body**, it must recompute the body digest, canonical string, and HMAC, typically with a fresh timestamp/nonce. To prevent duplicate payments on lost network responses, use a dedicated **idempotency key**; HMAC nonces and idempotency serve separate purposes.

During secret rotation, a key ID must map to the exact active key for that client/tenant. Signature mismatches with a new key can occur when a client keeps signing with the old secret while sending the new key ID; that is a credential/canonical error, not evidence the body changed. Servers must never scan all secrets or relax body verification to make requests pass.

## 9. Common Pitfalls and How to Avoid Them

**“The JSON looks the same, so the hash must match.”** False when signing raw bytes. Compare bytes, not parsed objects.

**“Just re-serialize JSON before verifying to normalize it.”** Valid only if the contract defines an exact canonical JSON spec and the client applies it too; otherwise it causes drift or parser-differential vulnerabilities.

**“Reading the body hash from a header is enough.”** False unless you hash the actual body yourself and bind the digest header via HMAC.

**“The proxy alters the body, so temporarily drop the body from canonical signing.”** That removes request content protection. Fix the data path or version the signing contract and test safely.

**“Return 403 on wrong signature.”** Semantically wrong: invalid signatures belong to authentication → 401 per example policy; 403 is for authenticated principals lacking permissions.

**“Signing and sending after serializing the same object twice in tests is enough.”** Insufficient: tests must verify exact wire byte arrays, including proxy-transformation scenarios.

**“Skip nonce checks when the nonce store errors to avoid downtime.”** Wrong: requests must fail closed; otherwise attackers can replay valid signatures.

**“Buffer arbitrarily large bodies in memory to hash them.”** Risk of memory exhaustion. Enforce size limits; for large streams/uploads, design suitable streaming/spooling signing contracts instead of unbounded buffering.

## 10. Practical Checklist

- [ ] HMAC contract specifies the exact signed body byte representation, charset, content encoding, header/path/query fields, version, and algorithm.
- [ ] HTTP client signs **the exact byte array** transmitted on the wire; no second serialization step alters the payload.
- [ ] Service hashes exact bytes per contract without parsing/re-serializing the body before signature computation.
- [ ] Body size limits and safe replay/caching are implemented for Servlet/WebFlux without losing the body for handlers.
- [ ] Gateways/proxies preserve signed content or use a protected handoff design; public routes map accurately to internal routes.
- [ ] Client-declared digests are recomputed from the actual body and bound by the signature.
- [ ] Signatures are compared byte-wise with an appropriate function; missing/malformed/duplicate HMAC headers are rejected.
- [ ] 401 for invalid signatures, 403 for missing permissions, 413 for oversized payloads; infrastructure outages never bypass authentication.
- [ ] Timestamp/nonce anti-replay and key rotation/revocation are validated independently of the body digest.
- [ ] Tests cover JSON whitespace/ordering changes, newlines, Unicode, gzip, empty bodies, proxy transforms, and multi-replica runs.
- [ ] Rejected requests cause zero side effects; diagnostic logs omit secrets, raw signatures, and sensitive bodies.

**Core point:** when an HMAC signature protects the body, a *body mismatch* means the data being verified no longer matches what was signed under the contract. The fix is to locate and resolve where bytes or canonical requests diverge, while maintaining authentication, anti-replay, and authorization boundaries. A consistent 401 response for clients paired with controlled internal verification evidence protects the system and enables root-cause diagnosis.
