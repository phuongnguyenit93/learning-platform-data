# Canonicalizing HTTP Requests — Hands-On Project to Build a Verifiable HMAC Signing Contract

## 1. Context and Project Goals

In the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, the client and server use a **shared secret** to authenticate HTTP requests with HMAC. The signature is computed over a **canonical request**—a deterministic byte representation of the method, URI, selected headers, and body or body digest. Timestamps and nonces prevent replay, key rotation manages secret lifecycles, and permission checks are the responsibility of the authorization layer after authentication.

The practical challenge is that an HTTP request can have multiple equivalent or non-equivalent representations: `/a%2Fb` vs. `/a/b`, header name casing, multiple query parameters with the same name, differently serialized JSON bodies, or a gateway automatically altering a path prefix. Without a **byte-exact canonicalization contract** between client and server, two failures can occur:

- **False rejection:** legitimate requests are rejected because the two sides hash different data.
- **False acceptance:** a security-relevant field is altered yet the signature remains valid because that field was unsigned or normalized differently from the executed route.

**Hands-on assignment:** Design and implement an HTTP request canonicalizer, generate HMAC-SHA256 signatures from the canonical bytes, write tests proving every signed component affects the signature, and verify integration with Spring Security and a gateway. Do not build an unrelated authentication API outside this scope.

### Required Deliverables

| Deliverable | Observable Requirement |
| --- | --- |
| Signature profile | Clearly documents signed fields, order, delimiters, charset, URI, and header policies |
| Java 17 canonicalizer | Identical valid requests always yield identical canonical bytes; ambiguous inputs are rejected |
| Signer/verifier | HMAC-SHA256, unpadded Base64url signature, and proper MAC comparison |
| JUnit 5 suite | Positive, golden vector, and negative tests mutating each signed field |
| HTTP integration test | Isolates HMAC, timestamp, nonce, key policy, and authorization failures |
| Gateway contract test | Verifies request-target/headers/body are not interpreted differently across a proxy |
| Operations doc | Notes on key rotation, replay store, safe logging, and sample code limitations |

This exercise can serve as a standalone mini-project or the foundation for a `OncePerRequestFilter` in Spring MVC / `WebFilter` in Spring WebFlux. The examples below are **not a production-ready HMAC authentication implementation**: they illustrate canonical bytes and signature verification without providing full credential management, HTTP parsing, clock policies, or a replay store.

## 2. Security Requirements Analysis Before Coding

Consider an order creation API:

```http
POST /v1/orders?customer=a%2Fb HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Tenant-Id: tenant-a
X-HMAC-Version: hmac-v1
X-Key-Id: partner-42-key-a
X-Timestamp: 1795800000
X-Nonce: nonce-4f0b92ec47a1
X-Signature: <base64url-no-padding>

{"sku":"A1","quantity":2}
```

This is an illustrative request only: the fixed timestamp must not be used to bypass real freshness checks, and the signature inside `<...>` has not been computed.

Design questions:

1. If `POST` is changed to `DELETE`, must the signature fail? **Yes**, the method defines the action.
2. If `/v1/orders` is replaced with `/v1/payments`, may the signature remain valid? **No**, the path is the business target.
3. If `customer=a%2Fb` is changed to `customer=a/b`, are they considered equivalent? Under the **raw request-target signing** profile in this lab: **no**.
4. If `X-Tenant-Id` is changed to `tenant-b`, what happens? The signature must no longer match; after authentication, tenant ownership must still be checked.
5. What if the body changes to `{"sku":"A1","quantity":9}`? The digest changes, so the MAC changes.
6. If the gateway adds `Traceparent`, must the signature change? **No**, provided the trace field plays no role in permissions or business logic and the contract does not sign it.
7. If timestamp and nonce are signed, is the system already replay-proof? **Not yet**; you must validate the time window and atomically reserve the nonce in a shared store.
8. If the HMAC is valid, is the sender authorized to create orders for any tenant? **No**; authorization must enforce the principal's scope.

### Minimum Threat Model

| Actor / Boundary | Threat | Control in This Lab |
| --- | --- | --- |
| Request altered between signing and verification | Changing path/query/body/tenant alters meaning | Sign every security-relevant component |
| Proxy or framework | Decodes paths, reorders queries, merges headers | Raw target and header contract, gateway integration tests |
| Client uses a credential outside its tenant | Cross-tenant request | Scoped key registry + signed tenant + authorization |
| Attacker captures a signed request | Replays an old request | Signed timestamp + signed nonce + atomic replay store |
| Compromised client or leaked secret | Crafts new requests with valid HMACs | Key revocation/rotation, authorization, monitoring; MAC alone cannot stop this |
| Multiple signature profiles | Downgrades, trying multiple algorithms/keys | Signed version, profile allowlist, no fallback |

The **specific objective** at the canonicalizer stage is to determine the **exact bytes fed into the MAC**. Replay defense, authorization, rate limiting, and secret protection are separate integration requirements.

## 3. Freezing the Signature Profile Before Coding

The illustrative contract is named `hmac-v1`. This version name has meaning **only within this sample project**. If a real project already uses `v1` differently, define a new profile rather than altering the semantics of a released version.

### 3.1. List of Signed Components

| Line Order | Canonical Content | Rule |
| --- | --- | --- |
| 1 | `HMAC-REQUEST` | Fixed domain separator |
| 2 | `hmac-v1` | Fixed signature profile, case-sensitive |
| 3 | `keyId` | ASCII, 1–64 characters from allowed set |
| 4 | `METHOD` | Uppercase token, length 1–16 |
| 5 | `authority` | Canonicalized trusted host; demo allows two specific hosts |
| 6 | `rawRequestTarget` | Origin-form path with query if present; no fragment |
| 7 | `content-type:<value>` | Lowercase header name, value from allowlist |
| 8 | `x-tenant-id:<value>` | Lowercase header name, tenant ID matching grammar |
| 9 | `timestamp` | Epoch **seconds**, canonical decimal string without leading zeros |
| 10 | `nonce` | 16–64 ASCII characters, bound by HMAC |
| 11 | `bodySha256` | 64 lowercase hexadecimal digits of SHA-256(body bytes) |

**Canonical string:** 11 UTF-8 lines joined with a single LF `\n` character between lines, **no trailing LF**. Never use `System.lineSeparator()` or sign JSON/HTTP display strings directly. HMAC uses `HmacSHA256` with a per-client/profile secret; full 32-byte output, represented on the wire as **unpadded** Base64url.

### 3.2. Illustrative Canonical Request

```text
HMAC-REQUEST
hmac-v1
partner-42-key-a
POST
api.example.test
/v1/orders?customer=a%2Fb
content-type:application/json
x-tenant-id:tenant-a
1795800000
nonce-4f0b92ec47a1
<lowercase-hex-SHA256-of-raw-body>
```

The string above is only a **structural template**, because the last line is a placeholder. Tests will use complete canonical strings with the SHA-256 of an empty or known body.

### 3.3. Intentional Design Decisions

- **Raw origin-form target:** preserves the agreed path/query representation, e.g., `/v1/orders?customer=a%2Fb`. Do not silently percent-decode, decode slashes, sort queries, or drop queries.
- **Authority:** the demo accepts only `api.example.test` and `api-backup.example.test`, without port. Real systems must specify host/port, virtual host/tenant mapping, and the trusted source of authority.
- **Signed headers:** only `Content-Type` and `X-Tenant-Id` are signed in this lab. Both must appear exactly once, rejecting duplicates across case variations.
- **Content-Type:** allows only parameterless `application/json` or `application/octet-stream` to test signed header behavior. Do not assume all production APIs should restrict to those two.
- **Body:** SHA-256 of the body bytes after HTTP transfer framing and **before** any deserialization/serialization, JSON reformatting, or decompression performed by application components. If a gateway decompresses before the verifier, both sides must align the byte extraction point or contract version.
- **Key scope:** sign the key ID, yet the server **must still** look up the secret by subject/tenant/profile and server-managed credential status.
- **Trace headers:** do not sign headers used purely for observability. If a header later influences processing decisions, re-evaluate the signature profile.

### 3.4. Preventing String Ambiguity

Joining lines with LF is safe only if fields cannot smuggle LF/CR and follow a defined grammar. Accordingly, this sample rejects invalid values directly during canonicalization.

Never let one side sign a trimmed `Content-Type` while the other signs the raw string; never let one node take the first query parameter while another takes the last. To canonicalize queries by parameter order or sign multi-valued headers, write an **independently verifiable serialization specification** before implementation.

## 4. HTTP Parser and Gateway Boundaries

A system may have multiple layers seeing different URI representations:

```mermaid
flowchart LR
    A["Client signs request-target at external boundary"] --> B["TLS / HTTP"]
    B --> C["Proxy / API gateway"]
    C --> D["Servlet / WebFlux request"]
    D --> E["Canonicalizer v1"]
    E --> F["HMAC verifier"]
    F --> G["Timestamp + nonce store"]
    G --> H["Principal + authorization"]
    H --> I["Business handler"]
```

Cases to analyze:

- `/v1/orders/a%2Fb` and `/v1/orders/a/b` may be interpreted differently by a router after decoding. Under a raw-target profile, these are **two distinct signed values**.
- `/orders?a=1&b=2` and `/orders?b=2&a=1` are two distinct signed strings; even if business logic treats them equivalently, **this contract does not sort queries**.
- `/orders?id=1&id=2` must preserve duplicate queries in the raw target; the business layer needs an explicit parsing policy.
- HTTP/1.1 `Host` and HTTP/2 `:authority` must map to a canonical authority confirmed by a trusted source, never taken arbitrarily from a client-sent `X-Forwarded-Host`.
- HTTP field names are case-insensitive. If both `Content-Type` and `content-type` are present, the parser must report a **duplicate**; never let the gateway and backend pick two different values.
- Client-sent `X-Original-URI` / `Forwarded` headers are not trustworthy evidence of the external URI. If a gateway must pass the original URI to the verifier, it must strip all client headers of the same name, regenerate them itself, and secure the internal link.
- For `gzip`, streaming, multipart, or binary bodies, define which bytes are hashed. Signing a parsed JSON object is not equivalent to signing raw body bytes.

**Explicit limitation of the Java code in Section 6:** It accepts an object containing `rawTarget` and `headers` already extracted properly by an HTTP adapter. The code does not prove the HTTP server can access raw wire bytes after a gateway; that requires testing against a real HTTP stack and proxy.

## 5. Project Structure and Implementation Workflow

A suggested hands-on project layout (illustrative structure only, **not pre-created files**):

```text
hmac-canonical-practice/
  src/main/java/example/security/
    CanonicalHttpRequest.java
    HmacAuthenticationFilter.java     # Extension exercise
    CredentialRegistry.java            # Extension exercise
    NonceStore.java                    # Extension exercise
  src/test/java/example/security/
    CanonicalHttpRequestTest.java
    HttpGatewayContractTest.java       # Extension exercise
  docs/
    signature-profile-v1.md            # Extension exercise
    test-vectors.json                  # Extension exercise
```

Recommended implementation sequence:

1. **Write test vectors for the canonical string** before implementing HMAC, avoiding mixing canonicalization bugs with crypto bugs.
2. Implement validation for ambiguous inputs: duplicate/missing signed headers, malformed percent-encoding, CR/LF, unknown version, timestamp overflow.
3. Build the canonical string generator and HMAC signer/verifier with a fixture key.
4. Write property/mutation tests: alter a single signed field and verify the old signature is no longer accepted.
5. Wire into the HTTP adapter; ensure body bytes and raw target match what reaches the business handler.
6. Integrate key registry, timestamp/nonce, authorization, and cross-gateway testing.
7. Document limitations, migration contract, and safe error handling.

Do not push code straight into a Spring Security filter before the canonical contract has stable golden vectors.

## 6. Java 17: Reference Canonicalizer and HMAC Signer/Verifier

The following class uses only the Java 17 standard library. It includes validation for the **illustrative profile**, canonical string construction, HMAC-SHA256 signing, and unpadded Base64url verification. A real implementation must enforce size limits at the **HTTP parser before building objects**, validate key authorization per client/tenant, and handle timestamp/nonce/authorization in separate layers.

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class CanonicalHttpRequest {
    private CanonicalHttpRequest() {}

    public record Request(
            String version,
            String keyId,
            String method,
            String authority,
            String rawTarget,
            Map<String, List<String>> headers,
            String timestamp,
            String nonce,
            byte[] body) {}

    private static final Set<String> AUTHORITIES =
            Set.of("api.example.test", "api-backup.example.test");
    private static final Set<String> CONTENT_TYPES =
            Set.of("application/json", "application/octet-stream");

    private static boolean hexDigit(char c) {
        return (c >= '0' && c <= '9')
                || (c >= 'a' && c <= 'f')
                || (c >= 'A' && c <= 'F');
    }

    private static void validateRawTarget(String target) {
        if (target == null || target.length() > 2048
                || !target.startsWith("/")) {
            throw new IllegalArgumentException("Invalid request-target");
        }
        // Demo: accepts printable ASCII origin-form without fragment
        // or backslash. Every percent-escape must have two hex digits.
        for (int i = 0; i < target.length(); i++) {
            char c = target.charAt(i);
            if (c <= 0x20 || c >= 0x7f || c == '#' || c == '\\') {
                throw new IllegalArgumentException("Invalid request-target");
            }
            if (c == '%') {
                if (i + 2 >= target.length()
                        || !hexDigit(target.charAt(i + 1))
                        || !hexDigit(target.charAt(i + 2))) {
                    throw new IllegalArgumentException("Bad percent-escape");
                }
                i += 2;
            }
        }
    }

    // Accepts a header structure that PRESERVES duplicates from the HTTP adapter.
    // Do not use a Map<String,String> already coalesced by an upstream layer.
    private static String uniqueSignedHeader(
            Map<String, List<String>> headers, String expectedName) {
        if (headers == null) {
            throw new IllegalArgumentException("Missing headers");
        }
        String found = null;
        for (var entry : headers.entrySet()) {
            String name = entry.getKey();
            if (name != null && name.equalsIgnoreCase(expectedName)) {
                List<String> values = entry.getValue();
                if (found != null || values == null || values.size() != 1
                        || values.get(0) == null) {
                    throw new IllegalArgumentException(
                            "Duplicate or malformed signed header");
                }
                found = values.get(0);
            }
        }
        if (found == null) {
            throw new IllegalArgumentException("Missing signed header");
        }
        return found;
    }

    private static void validate(Request r) {
        if (r == null
                || !"hmac-v1".equals(r.version())
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || r.method() == null
                || !r.method().matches("[A-Z]{1,16}")
                || !AUTHORITIES.contains(r.authority())
                || r.timestamp() == null
                || !r.timestamp().matches("[1-9][0-9]{0,18}")
                || r.nonce() == null
                || !r.nonce().matches("[A-Za-z0-9_-]{16,64}")
                || r.body() == null || r.body().length > 1024 * 1024) {
            throw new IllegalArgumentException("Invalid signed fields");
        }
        try {
            Long.parseLong(r.timestamp());
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException("Timestamp overflow", overflow);
        }
        validateRawTarget(r.rawTarget());

        String contentType =
                uniqueSignedHeader(r.headers(), "content-type");
        String tenant =
                uniqueSignedHeader(r.headers(), "x-tenant-id");
        if (!CONTENT_TYPES.contains(contentType)
                || !tenant.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid signed headers");
        }
    }

    public static String canonical(Request r)
            throws GeneralSecurityException {
        validate(r);
        String contentType =
                uniqueSignedHeader(r.headers(), "content-type");
        String tenant =
                uniqueSignedHeader(r.headers(), "x-tenant-id");
        String bodyHash = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(r.body()));

        return String.join("\n",
                "HMAC-REQUEST",
                r.version(),
                r.keyId(),
                r.method(),
                r.authority(),
                r.rawTarget(),
                "content-type:" + contentType,
                "x-tenant-id:" + tenant,
                r.timestamp(),
                r.nonce(),
                bodyHash);
    }

    private static byte[] mac(byte[] secret, Request r)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Invalid secret length");
        }
        Mac engine = Mac.getInstance("HmacSHA256");
        engine.init(new SecretKeySpec(secret, "HmacSHA256"));
        return engine.doFinal(
                canonical(r).getBytes(StandardCharsets.UTF_8));
    }

    public static String sign(byte[] secret, Request r)
            throws GeneralSecurityException {
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(secret, r));
    }

    public static boolean verify(
            byte[] secret, Request r, String wireSignature)
            throws GeneralSecurityException {
        if (wireSignature == null || wireSignature.length() > 128) {
            return false;
        }
        final byte[] supplied;
        try {
            supplied = Base64.getUrlDecoder().decode(wireSignature);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (supplied.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(supplied).equals(wireSignature)) {
            return false;
        }
        return MessageDigest.isEqual(mac(secret, r), supplied);
    }
}
```

### Significance of Code Decisions

- `canonical()` constructs exactly **11 lines**, independent of `Map` iteration order because it reads the two chosen headers individually and writes them in a fixed order.
- `uniqueSignedHeader()` recognizes `Content-Type` and `content-type` as the **same name**. If both are present or one name has multiple values, it rejects; the code does not arbitrarily pick one value.
- `validateRawTarget()` rejects malformed percent-encoding, control characters, fragments, and backslashes per the demo policy, but **does not perform routing or path normalization**.
- `bodyHash` is computed over the supplied `byte[]`. A production HTTP adapter must ensure these are the **exact body bytes the handler will process**, not a re-serialized copy.
- `version` and `keyId` are signed fields; they must still be checked against the key registry and **server-side allowed profile policy**.
- Base64url checks both the decoded tag length and the unpadded canonical representation. `MessageDigest.isEqual` is used to compare MAC bytes after the length check.

**Limitations to state clearly:** checking `secret.length >= 32` verifies only **length**, not entropy or whether the secret was leaked. In production, secrets should be random bytes generated by a CSPRNG and managed via a secret manager. `Request.body` and `Request.headers` can be mutated if callers reuse mutable objects; create immutable snapshots or compute the digest within a controlled cycle before signing/verifying. Validation failures throw `IllegalArgumentException`: a production HTTP filter must catch and map them to safe rejection responses, **never letting them become 500 errors or bypass auth**.

## 7. JUnit 5: Golden String, Mutation Tests, and Parser Rejection

Tests use the `CanonicalHttpRequest` class from Section 6. Test fixtures use a fixed timestamp to prove **cryptographic binding**, not freshness evaluation. Tests through the HTTP stack must use valid timestamps and fresh nonces.

```java
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CanonicalHttpRequestTest {
    private static final byte[] TEST_SECRET =
            "test-only-canonical-hmac-secret-very-long"
                    .getBytes(StandardCharsets.UTF_8);

    private static byte[] bytes(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static Map<String, List<String>> signedHeaders() {
        return Map.of(
                "Content-Type", List.of("application/json"),
                "X-Tenant-Id", List.of("tenant-a"));
    }

    private static CanonicalHttpRequest.Request request(
            String target, String authority, Map<String, List<String>> headers,
            byte[] body, String nonce) {
        return new CanonicalHttpRequest.Request(
                "hmac-v1", "partner-42-key-a", "POST", authority,
                target, headers, "1795800000", nonce, body);
    }

    private static CanonicalHttpRequest.Request baseline() {
        return request(
                "/v1/orders?customer=a%2Fb",
                "api.example.test",
                signedHeaders(),
                bytes("{\"sku\":\"A1\",\"quantity\":2}"),
                "nonce-4f0b92ec47a1");
    }

    @Test
    void goldenCanonicalStringForEmptyBodyHasElevenLines()
            throws GeneralSecurityException {
        var emptyBody = request(
                "/v1/orders?customer=a%2Fb", "api.example.test",
                signedHeaders(), new byte[0], "nonce-4f0b92ec47a1");

        // SHA-256(empty bytes) is a known value, not inferred by the signer.
        String expected = String.join("\n",
                "HMAC-REQUEST", "hmac-v1", "partner-42-key-a",
                "POST", "api.example.test",
                "/v1/orders?customer=a%2Fb",
                "content-type:application/json",
                "x-tenant-id:tenant-a",
                "1795800000", "nonce-4f0b92ec47a1",
                "e3b0c44298fc1c149afbf4c8996fb924"
                        + "27ae41e4649b934ca495991b7852b855");

        assertEquals(expected, CanonicalHttpRequest.canonical(emptyBody));
    }

    @Test
    void stableSignatureRegardlessOfHeaderNameCase()
            throws GeneralSecurityException {
        var original = baseline();
        String signature = CanonicalHttpRequest.sign(TEST_SECRET, original);

        var lowerCaseHeaders = request(
                original.rawTarget(), original.authority(),
                Map.of("content-type", List.of("application/json"),
                       "x-tenant-id", List.of("tenant-a")),
                original.body(), original.nonce());

        assertTrue(CanonicalHttpRequest.verify(
                TEST_SECRET, original, signature));
        assertTrue(CanonicalHttpRequest.verify(
                TEST_SECRET, lowerCaseHeaders, signature));
    }

    @Test
    void changingTargetAuthorityOrBodyInvalidatesSignature()
            throws GeneralSecurityException {
        var r = baseline();
        String signature = CanonicalHttpRequest.sign(TEST_SECRET, r);

        assertFalse(CanonicalHttpRequest.verify(TEST_SECRET,
                request("/v1/orders?customer=a/b", r.authority(),
                        r.headers(), r.body(), r.nonce()),
                signature));

        assertFalse(CanonicalHttpRequest.verify(TEST_SECRET,
                request(r.rawTarget(), "api-backup.example.test",
                        r.headers(), r.body(), r.nonce()),
                signature));

        assertFalse(CanonicalHttpRequest.verify(TEST_SECRET,
                request(r.rawTarget(), r.authority(),
                        r.headers(), bytes("{\"sku\":\"A1\",\"quantity\":9}"),
                        r.nonce()),
                signature));
    }

    @Test
    void changingSignedHeaderOrNonceInvalidatesSignature()
            throws GeneralSecurityException {
        var r = baseline();
        String signature = CanonicalHttpRequest.sign(TEST_SECRET, r);

        var otherTenant = Map.of(
                "Content-Type", List.of("application/json"),
                "X-Tenant-Id", List.of("tenant-b"));
        assertFalse(CanonicalHttpRequest.verify(TEST_SECRET,
                request(r.rawTarget(), r.authority(),
                        otherTenant, r.body(), r.nonce()),
                signature));

        var otherContentType = Map.of(
                "Content-Type", List.of("application/octet-stream"),
                "X-Tenant-Id", List.of("tenant-a"));
        assertFalse(CanonicalHttpRequest.verify(TEST_SECRET,
                request(r.rawTarget(), r.authority(),
                        otherContentType, r.body(), r.nonce()),
                signature));

        assertFalse(CanonicalHttpRequest.verify(TEST_SECRET,
                request(r.rawTarget(), r.authority(),
                        r.headers(), r.body(), "nonce-4f0b92ec47a2"),
                signature));
    }

    @Test
    void rejectsDuplicateHeadersAndMalformedPercentEscape() {
        var r = baseline();
        var duplicate = Map.of(
                "Content-Type", List.of("application/json"),
                "content-type", List.of("application/octet-stream"),
                "X-Tenant-Id", List.of("tenant-a"));

        assertThrows(IllegalArgumentException.class,
                () -> CanonicalHttpRequest.canonical(
                        request(r.rawTarget(), r.authority(),
                                duplicate, r.body(), r.nonce())));

        assertThrows(IllegalArgumentException.class,
                () -> CanonicalHttpRequest.canonical(
                        request("/v1/orders?name=%XZ", r.authority(),
                                r.headers(), r.body(), r.nonce())));
    }
}
```

### Why Both Golden Tests and Mutation Tests Are Needed

- **Golden test** above locks down the 11-line canonical string, lowercase header names, ordering, line endings, and empty-body digest. It reduces the risk of accidental schema drift.
- **Mutation test** proves a signature created for request A cannot be reused on request B when **any single signed field** changes.
- **Parser rejection test** proves ambiguous input is not "silently fixed" before the MAC is computed.

However, the signer and verifier in this example share **the same `canonical()` function**, so both could share the same bug. The project should include a set of **independent golden signature vectors** generated by a second implementation or an independent reference spec, containing canonical bytes, test secret fixture, expected 32-byte MAC, and Base64url; never treat sign-then-self-verify tests as sufficient proof of cross-system interoperability.

## 8. Edge Cases to Add to the Test Suite

### Path and Query

| Input A / B | Expectation under raw-target profile |
| --- | --- |
| `/a%2Fb` / `/a/b` | Different canonical bytes; signature cannot be reused |
| `/orders` / `/orders/` | Different |
| `/orders?x=1&y=2` / `/orders?y=2&x=1` | Different |
| `/orders?id=1&id=2` / `/orders?id=2&id=1` | Different |
| `/%7Euser` / `/~user` | Different if raw bytes differ |
| `/orders?` / `/orders` | Different per raw origin-form contract; ensure HTTP stack preserves the distinction |
| `/orders?name=%ZZ` | Parser rejects: malformed percent escape |
| `/orders?name=a%20b` / `/orders?name=a+b` | Different per raw-target contract |
| `/a/../b` / `/b` | Must check routing and normalization policy; demo signs differently but does not guarantee backend treats them differently |

### Headers and Body

| Variant | Expectation |
| --- | --- |
| `Content-Type` renamed to `content-type`, same value | Same canonical request |
| Both `Content-Type` and `content-type` present | Reject duplicate |
| `X-Tenant-Id` header value altered | MAC mismatch |
| Proxy adds `X-Trace-Id` header | Does not affect MAC if outside signed profile |
| Semantically identical JSON with different whitespace | MAC mismatch when signing raw body bytes |
| Empty body | SHA-256 of zero-length bytes |
| Gzip body before/after decompression | Different digests; only one boundary is accepted |
| Body with Vietnamese UTF-8 bytes | Digest computed over **bytes**, no automatic Unicode normalization |
| Oversized body | Rejected early per HTTP/resource policy, not buffered unboundedly in RAM |

### Key, Timestamp, Nonce, and Signature

- Missing version or version other than `hmac-v1`: reject per profile, do not try another algorithm.
- Different Key ID keeping the same signature: binding breaks; server must not fall back to an old key.
- Timestamp altered after signing: MAC must fail; overly old timestamps may also be blocked earlier by policy.
- Different nonce keeping the same signature: MAC must fail; already-used nonce with valid signature must be blocked by the replay store.
- Malformed Base64url signature, non-contract padding, or decoded length != 32 bytes: reject safely.
- Two requests with the same nonce across two nodes: at most one nonce reservation may succeed under the same scope.
- `REVOKED` key with valid signature: reject per key policy, do not create a principal.

## 9. Spring MVC/WebFlux Integration: Do Not Make the Canonicalizer the Whole Verifier

In Spring MVC, logic can live in a `OncePerRequestFilter`; in WebFlux, use a `WebFilter`. Separate three blocks:

1. **HTTP adapter:** parse request, check duplicates, select trusted raw target/authority, preserve body bytes, and enforce size limits.
2. **Cryptographic verifier:** canonicalize per profile, select key from registry by client/tenant, compute HMAC, and compare signature.
3. **Authentication orchestration:** timestamp freshness, atomic nonce reservation, principal creation, proceed through authorization, and only then invoke the handler.

```mermaid
flowchart TD
    A["HTTP adapter: parse, limits, trusted target"] --> B["Key registry + profile allowlist"]
    B --> C["Canonicalize signed components"]
    C --> D{"HMAC matches?"}
    D -->|No| X["Reject; no principal/side effect"]
    D -->|Yes| E{"Timestamp valid?"}
    E -->|No| X
    E -->|Yes| F{"Atomic reserve nonce?"}
    F -->|No| X
    F -->|Yes| G["Authenticated principal"]
    G --> H{"Authorized resource/action?"}
    H -->|No| Y["403 per policy"]
    H -->|Yes| I["Handler"]
```

**Never read the body twice as two different representations.** For streaming request bodies, either compute the digest while reading and replay the exact bytes downstream, or use bounded caching/spooling. HMAC does not protect the business payload if the verifier hashes body A while the handler processes body B due to re-serialization or middleware transformation.

**Never trust client-supplied identity headers.** If a gateway verifies HMAC and forwards the principal to the backend, the gateway must strip corresponding identity headers from clients and pass identity only over a trusted internal channel. The backend must enforce policies blocking gateway bypass or re-verify authentication itself.

**Never turn parsing errors into 500s.** Input containing `%ZZ`, duplicate headers, or an overlong signature must be rejected cleanly, emitting an internal audit reason code without disclosing secret/key status in public error messages.

## 10. Testing Through a Gateway and Proxy

Mock MVC/WebFlux may normalize headers and URIs before your filter sees them. Therefore, test against a **real HTTP server and gateway** for any bytes susceptible to transformation.

| Gateway Test Case | Evidence to Collect |
| --- | --- |
| Public path `/api/v1/orders` has prefix stripped | Verifier signs exact target chosen in contract |
| `%2F`, `%2E`, double slashes, trailing slashes | Client, gateway, and backend agree or intentionally reject |
| Duplicate queries and query ordering | No layer silently sorts/merges outside contract |
| HTTP/1.1 `Host` and HTTP/2 `:authority` | Authority follows identical canonical rules |
| `Content-Type` header with varied casing | Identical canonical value |
| Duplicate `Content-Type` with different casing | Rejected before MAC |
| Proxy adds `Traceparent` | Does not invalidate signature since unsigned |
| Client sends spoofed `X-Original-URI` | Cannot forge trusted target |
| Gateway decompresses `gzip` | Body digest computed at the exact published boundary |
| Direct call to backend bypassing gateway | Blocked or re-verified per policy |
| Multiple nodes/regions during rolling deploy | Same test vectors; no node accepts deprecated profile wrongly |
| Target rewritten after gateway verification | Backend routes correctly matching attached principal/authorization |

Do not capture raw shared secrets, signatures, or sensitive bodies in debug logs. Test environments may use a test hook to inspect canonical bytes on **dummy data**, tagged with request ID and gateway revision; production should log only reason codes, profile, controlled key IDs, route templates, and required metrics.

## 11. Milestone-Based Lab Evaluation

| Milestone | Completion Evidence | Common Mistakes |
| --- | --- | --- |
| M1 — Freeze contract | 11-line spec, encoding, URI/header/body policy | Writing "sign URI" without specifying raw vs. normalized |
| M2 — Build canonicalizer | Valid inputs yield deterministic string; malformed rejected | Using `Map<String,String>` and losing duplicates |
| M3 — Sign and verify | 32-byte MAC, unpadded Base64url, constant-time compare | Arbitrary signature string comparisons, accepting truncated MACs |
| M4 — Golden test | Independent expected canonical bytes and external vector | Only signing and self-verifying with the same code |
| M5 — Mutation tests | Changing method/target/tenant/header/body/timestamp/nonce invalidates MAC | Test fails due to reused nonce instead of signed field |
| M6 — HTTP integration | HTTP parser + key registry + freshness + nonce + authorization in order | Creating principal before anti-replay completes |
| M7 — Gateway contract | Real proxied request matches profile; clear path rewrite rules | Trusting client-supplied `X-Original-URI` |
| M8 — Operations | Key revocation, error-classified metrics, no-side-effect tests | Changing key ID without rotating the secret |

### Final Acceptance Criteria

A submission meets requirements when:

- There is a **single byte-level contract** for the profile used, independent of HTTP framework quirks.
- Canonical strings match golden vectors, and each signed field has dedicated mutation tests.
- There is no mechanism to **try multiple canonical variants/secrets/algorithms** until a signature matches.
- Raw request-targets are interpreted consistently across gateway and routing; client-supplied forwarded headers are never trusted.
- Duplicate headers and malformed encodings are rejected safely.
- Body digests protect the exact bytes that will be processed, including JSON, binary, UTF-8, and empty bodies per contract.
- Key ID, version, timestamp, and nonce are included in the signed string, while key policy, freshness, and replay reservation are checked independently.
- Authenticated requests still undergo authorization; all authentication failures never invoke business handlers.
- Production plans exist for key rotation, version migration, and safe logging.

## 12. Extension Exercises and Review Questions

**Exercise A — Business-meaningful header.** Add `Idempotency-Key` to a new profile `hmac-v2`; explain why it must be signed, its grammar, duplicate policy, new line position, and tests proving header tampering invalidates the MAC. Do not change the meaning of published `hmac-v1`.

**Exercise B — Query canonicalization.** Design a new profile that *intentionally* sorts query parameters per a published algorithm. Handle duplicate names, duplicate values, percent-encoding, `+`, `%20`, empty values, and empty queries. Write independent test vectors and explain why raw-target v1 verifiers must not be mixed with sorted-query verifiers.

**Exercise C — Streaming body.** For 100 MB uploads, replace `byte[] body` with bounded streaming digestion. Ensure the handler receives the exact signed payload without the stream being consumed prematurely.

**Exercise D — Replay store.** Use Redis `SET key value NX EX` or an equivalent atomic reservation to prevent nonce reuse across nodes. Design principal/tenant namespacing, freshness-aligned TTL, and fail-closed handling. Test two concurrent requests with the same nonce.

**Exercise E — Key rotation.** Issue a new key with a different `keyId`, a fresh shared secret, and explicit policy. Verify old keys still work during a normal rotation window, but fail when `REVOKED`; crucially, never retain verification acceptance for a compromised secret.

**Exercise F — Proxy threat model.** Suppose the client signs `/public/v1/orders?x=1` and the gateway rewrites it to `/internal/orders?x=1`. Design one of two options: verify at the gateway **before rewrite** or have the backend receive a gateway-protected trusted original target. Provide a test proving a client-supplied header cannot manipulate the canonical target.

**Self-check questions:** Why is signing the full body yet omitting the path still dangerous? Why are header names case-insensitive while header values require dedicated rules? Why is a valid MAC not yet replay protection? Why can't `401` alone serve as the oracle for mutation tests? If both client and server share the same buggy canonicalizer, what independent evidence is needed to detect it?

**Conclusion:** *Canonicalizing HTTP requests* is not a matter of concatenating a few strings and calling HMAC. It is the process of **turning an HTTP request into a unique byte-level message covering the exact security decisions and reproducible consistently across client, gateway, and backend**. Only when this is done right does an HMAC signature carry meaning; timestamp/nonce, key rotation, and authorization then complete end-to-end request protection.
