# Changed path test: testing HMAC when the HTTP path is modified

## 1. Lesson objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client authenticates HTTP requests using **HMAC with a shared secret**. Both sides must agree on how to construct the **canonical request** from the HTTP method, URI, headers, or body according to the signing contract. The server verifies the signature, checks timestamp/nonce against replay, selects a valid key version during rotation, and only then evaluates access permissions.

The **Changed path test** ensures that a signature generated for one HTTP path **cannot be reused to authenticate a request to a different path**, whenever the path is part of the signing contract.

For example, a client is authorized to send:

```http
GET /api/orders/42 HTTP/1.1
X-Key-Id: client-test-v1
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: nonce-unique-42
X-Signature: <HMAC_for_GET_/api/orders/42>
```

After the signature is generated, an intermediary changes the request target to:

```http
GET /api/orders/43 HTTP/1.1
X-Key-Id: client-test-v1
X-Request-Timestamp: 2026-11-28T03:00:00Z
X-Request-Nonce: nonce-unique-42
X-Signature: <KEEP_HMAC_for_GET_/api/orders/42>
```

If the signing contract protects the path, the server must build the canonical request for the **actually requested path** and detect the signature mismatch. The request is rejected **before the controller/service executes any business logic**. For stateless HMAC APIs, the response is typically `401 Unauthorized` per the error contract.

This lesson enables learners to:

1. Identify the exact path portion included in the canonical request.
2. Design **positive controls, negative tests, and mutation tests** proving the path is protected by HMAC.
3. Avoid "false-passing" tests caused by nonce replay, missing routes, or bypassed filters.
4. Distinguish path changes from changes to query, host, context path, percent encoding, and gateway rewrites.
5. Write tests in Java/Spring Security Servlet or Spring WebFlux, then run them end-to-end through a proxy/gateway.
6. Maintain the proper boundary of **authentication ≠ authorization**, anti-replay, and key rotation in tests.

## 2. Threat model: why can changing a path be dangerous?

An HTTP request can carry the exact same body, key ID, and signature yet reach a **different resource** simply because the path was altered:

| Signed request | Modified request | Risk if HMAC does not protect the path |
| --- | --- | --- |
| `GET /api/orders/42` | `GET /api/orders/43` | Reading another order |
| `POST /api/payments/preview` | `POST /api/payments/execute` | Escalating from preview to an action with side effects |
| `POST /api/tenant-a/orders` | `POST /api/tenant-b/orders` | Cross-tenant target confusion |
| `PUT /api/users/101` | `PUT /api/users/102` | Updating the wrong account |
| `POST /v1/transfer` | `POST /v2/transfer` | Switching to an API version with different semantics |
| `GET /api/data/export-summary` | `GET /api/data/export-full` | Expanding the scope of requested data |

HMAC does not merely verify "the client knows the shared secret." It must bind the cryptographic proof to the **specific request target**. If the server signs only method + body while omitting path, a single signature can be applied to other routes sharing the same method and payload. Authorization might still prevent many actions, yet the system loses a vital integrity guarantee.

**Do not confuse the two layers:**

- **Authentication/message integrity:** does the current path match the path signed by the client?
- **Authorization:** does an authenticated client have permission to read/modify the resource at that path?

Even if a signature is validly computed for `/api/orders/43`, the client can still receive `403` if unauthorized to access order 43. Conversely, permission to read order 43 never makes an old signature generated for order 42 valid.

## 3. The signing contract determines which path is protected

There is no universal HMAC canonical request that applies to every API. In this lesson, we choose **an illustrative contract**:

```text
HMAC-v1
UPPERCASE_METHOD
CANONICAL_REQUEST_TARGET
content-type:LOWERCASE_CONTENT_TYPE_OR_EMPTY
BASE64(SHA256(EXACT_BODY_BYTES))
TIMESTAMP
NONCE
```

In practice, each line is joined by a single LF byte (`\n`); `HMAC-v1` is the contract/version marker. `CANONICAL_REQUEST_TARGET` includes **path + query** per contract rules—never a controller name or route pattern like `/api/orders/{id}`.

For `GET /api/orders/42` with an empty body and no `Content-Type`, the signed string looks like:

```text
HMAC-v1
GET
/api/orders/42
content-type:
<BASE64_SHA256_OF_ZERO_BYTES>
2026-11-28T03:00:00Z
nonce-unique-42
```

`<BASE64_SHA256_OF_ZERO_BYTES>` is only an explanatory placeholder; test fixtures must compute the real digest over an empty byte array. For requests with a body, the server must hash the **exact received bytes**, without deserializing JSON and re-serializing it if the contract signs the raw body.

### 3.1. Raw path, decoded path, and route pattern differ

In Spring MVC and gateways, these APIs can represent the path differently:

- `request.getRequestURI()` is the URI path provided by the container, which may include the context path.
- `request.getServletPath()` is the servlet mapping portion; not automatically equal to the public request target.
- `request.getQueryString()` preserves the query in the representation observed by the container.
- `@PathVariable String id` holds the value after mapping/conversion.
- `HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE` may yield `/api/orders/{id}`, which **must never be used as the signed path** instead of the request path.
- In WebFlux, `exchange.getRequest().getURI().getRawPath()` and `getRawQuery()` return the URI representation at the moment WebFlux sees the request, which proxies or frameworks may have already altered.

If the client signs `/api/orders/42` while the service substitutes pattern `/api/orders/{id}`, targets 42 and 43 collapse to the same pattern string. That is a severe canonicalization defect.

### 3.2. Tests must hold all other components fixed

In a **pure changed path test**, modify only the path **after generating the signature**:

| Component | Request A (signed) | Request B (sent) |
| --- | --- | --- |
| Method | `GET` | `GET` |
| Path | `/api/orders/42` | `/api/orders/43` |
| Query | Empty | Empty |
| Content-Type | Empty | Empty |
| Body bytes | Empty | Empty |
| Key ID | `client-test-v1` | Unchanged |
| Timestamp | Valid | Unchanged |
| Nonce | Fresh, not yet sent | Unchanged |
| Signature | HMAC for `/api/orders/42` | **Keep this exact signature** |

Do not "helpfully" recompute the signature for the new path in the negative case; doing so invalidates the test of path-change detection.

## 4. Minimum test triad: baseline, mutation, and positive control

A strong test has three independent cases:

### Case A — Baseline: sign and send the same path

```text
signed_target = /api/orders/42
sent_target   = /api/orders/42
nonce         = fresh-A
signature     = HMAC(signed_target, ...)
expected      = authentication accepted
```

If the fixture has sufficient authorities and the resource exists, the endpoint may return `200`. Otherwise, the test must have a way to observe that authentication succeeded, distinct from authorization/404.

### Case B — Changed path: old signature, new target

```text
signed_target = /api/orders/42
sent_target   = /api/orders/43
nonce         = fresh-B
signature     = HMAC(signed_target, ...)
expected      = signature mismatch / 401
side effect   = none
```

**`fresh-B` has never been used before.** This detail is crucial: reusing the nonce from Case A lets the verifier block for replay, still producing `401` even if the server omits path from the canonical request. An assertion checking only HTTP status yields a **false positive**.

### Case C — Positive control on the new path itself

```text
signed_target = /api/orders/43
sent_target   = /api/orders/43
nonce         = fresh-C
signature     = HMAC(signed_target, ...)
expected      = authentication accepted
```

Case C verifies that `/api/orders/43` actually has a valid handler, security matcher, and credentials. If the new path does not exist or is denied by an independent policy, Case B returning `404`/`403` cannot prove HMAC protected the path.

**Each case needs an independent nonce and an in-window timestamp.** For Case B, do not send a baseline using nonce B before sending the mutated request. To assert the failure reason, use a verifier spy or structured security event in the test environment to distinguish `signature_mismatch` from `replay_detected` without leaking secrets in responses.

## 5. Designing the test oracle: what counts as PASS?

A negative test should not treat "any status other than `200`" as PASS. Prove four layers:

1. **Exact inputs:** the signature was genuinely produced for path A while the HTTP request targets path B; body/headers/method/nonce remain unchanged.
2. **Correct security chain:** the request reaches the designated HMAC verifier in the security chain, rather than hitting a 404 at the gateway or a firewall rejection that masks bugs.
3. **Correct decision:** the server detects a signature mismatch per the signing contract and returns `401` or the API-specified auth failure code.
4. **Zero side effects:** controller/service/repository for resource B never run, and the nonce is not marked "accepted" prior to signature verification if the design verifies before reserving.

A strong test can observe a test-only security outcome:

```text
HTTP status                 = 401
security_reason_internal    = signature_mismatch
authenticated_principal     = absent
orderService.invocations    = 0
nonce_store.reserve_calls   = 0
```

`nonce_store.reserve_calls = 0` applies specifically to a **pipeline that verifies HMAC before reserving the nonce**, not a universal mandate for all architectures. If an implementation uses another safe anti-replay ordering, adjust the assertion accordingly; never force an off-contract ordering purely for testing convenience.

### 5.1. Do not expose internal details in public responses

To avoid creating an oracle revealing key IDs and signature states, public responses typically return only:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
WWW-Authenticate: HMAC realm="signed-api"

{"type":"about:blank","title":"Unauthorized","status":401}
```

`HMAC` in `WWW-Authenticate` is an **illustrative scheme under a custom contract**. There is no universal default HMAC challenge across all services. The specific `signature_mismatch` reason can be logged/inspected in trusted environments without disclosing it to callers.

## 6. Java test signer: exact control over canonical bytes

Reliable testing requires a fixture signer independent in input control while following the **exact same wire contract specification**. Do not call internal verifier methods directly to "ask" for expected signatures; doing so allows a shared canonicalization bug in both signer and verifier to pass undetected.

Example Java 17 fixture for the illustrative HMAC-v1 contract:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacTestSigner {

    private final String keyId;
    private final byte[] testSecret;

    public HmacTestSigner(String keyId, byte[] testSecret) {
        this.keyId = keyId;
        this.testSecret = testSecret.clone();
    }

    public SignedRequest sign(
            String method,
            String rawTarget,
            String contentType,
            byte[] rawBody,
            String timestamp,
            String nonce) throws GeneralSecurityException {

        String bodyHash = Base64.getEncoder().encodeToString(
                MessageDigest.getInstance("SHA-256").digest(rawBody));

        // Contract example: field names, newlines, and
        // query/header rules must match the API specification.
        String canonical = String.join("\n",
                "HMAC-v1",
                method.toUpperCase(java.util.Locale.ROOT),
                rawTarget,
                "content-type:" + contentType,
                bodyHash,
                timestamp,
                nonce);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
        String signature = Base64.getEncoder().encodeToString(
                mac.doFinal(canonical.getBytes(StandardCharsets.UTF_8)));

        return new SignedRequest(
                keyId, timestamp, nonce, signature);
    }

    public record SignedRequest(
            String keyId,
            String timestamp,
            String nonce,
            String signature) {
    }
}
```

Here `rawTarget` is path plus query strictly per contract, e.g., `/api/orders/42` or `/api/orders/42?view=short`. `contentType` is `""` if the header is absent and the contract permits; for JSON, use the exact header value signed. `rawBody` is the exact byte array transmitted over HTTP.

Do not hardcode production secrets in fixtures. Test secrets must come from test-only configuration and never be logged or pasted into screenshots/tickets. **Independence does not mean inventing a different canonical format:** fixture and server must follow the same published specification, ideally backed by golden vectors cross-checked across clients in other languages.

### 6.1. Controlled timestamps and nonces

Use `Clock.fixed(...)` in unit tests to evaluate time windows deterministically; integration tests can use current time and independent nonces:

```java
String timestamp = Instant.now().toString();
String nonce = "changed-path-" + UUID.randomUUID();
```

Timestamp and nonce formats must match the real contract. If the server expects Unix epoch seconds, do not pass ISO-8601 simply because `Instant.toString()` is convenient. In unit tests, fake `Clock` and fake nonce stores make tests reproducible without `Thread.sleep()` waiting for TTL expiry.

Never share the same nonce across cases when proving failure from path mutation.

## 7. Core tests with Spring MVC and MockMvc

In Spring Boot 3/Spring Security 6 Servlet stacks, `MockMvc` routes requests through `SecurityFilterChain`, the HMAC filter, and the controller. Use `@SpringBootTest` and `@AutoConfigureMockMvc` for integration tests; never disable filters.

This example assumes an `HmacTestSigner signer` fixture, a test key registered in the key store, a route `GET /api/orders/{id}` requiring HMAC, and a mock/spy service verifying zero side effects. Imports and fixture setup are omitted:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ChangedPathHmacMvcIT {

    @Autowired MockMvc mvc;
    @Autowired HmacTestSigner signer;

    @Test
    void changingPathWithoutResigningMustReturn401() throws Exception {
        String timestamp = Instant.now().toString();
        String nonce = "mutated-" + UUID.randomUUID();

        HmacTestSigner.SignedRequest signed = signer.sign(
                "GET",
                "/api/orders/42",  // Signed path.
                "",
                new byte[0],
                timestamp,
                nonce);

        mvc.perform(get("/api/orders/43")  // Actual sent path.
                .header("X-Key-Id", signed.keyId())
                .header("X-Request-Timestamp", signed.timestamp())
                .header("X-Request-Nonce", signed.nonce())
                .header("X-Signature", signed.signature()))
                .andExpect(status().isUnauthorized());
    }
}
```

This illustrates integration test structure; `HmacTestSigner` must be registered as a test-only bean or instantiated in the fixture. Endpoints, security matchers, header names, and time format must match the application's contract.

**Additional verification:** attach a test double for the order service/repository and assert it was never called. With Mockito, `verifyNoInteractions(orderService)` can follow the negative request, remembering to reset fixtures between tests so invocations from earlier tests do not interfere.

### 7.1. Baseline and positive control

On the same route, add two tests:

```java
// Case A: sign /42 and send /42.
var a = signer.sign("GET", "/api/orders/42", "",
        new byte[0], freshTimestamp(), freshNonce());
var resultA = mvc.perform(get("/api/orders/42")
        .header("X-Key-Id", a.keyId())
        .header("X-Request-Timestamp", a.timestamp())
        .header("X-Request-Nonce", a.nonce())
        .header("X-Signature", a.signature()));
// With seeded data + read permission, expect 200.

// Case C: sign /43 and send /43.
var c = signer.sign("GET", "/api/orders/43", "",
        new byte[0], freshTimestamp(), freshNonce());
var resultC = mvc.perform(get("/api/orders/43")
        .header("X-Key-Id", c.keyId())
        .header("X-Request-Timestamp", c.timestamp())
        .header("X-Request-Nonce", c.nonce())
        .header("X-Signature", c.signature()));
// With seeded data + read permission, expect 200.
```

This is near-real Java pseudocode; `freshTimestamp()` and `freshNonce()` are unimplemented test helpers. Real tests should add `andExpect(status().isOk())` and verify the service is invoked for the right resource. If a route intentionally masks missing access as `404`, seed the data so positive controls unambiguously prove **authentication succeeded**.

### 7.2. Do not use a wrong path outside the security matcher

If the original route is `/api/orders/42` while the mutated route is `/public`, the request might hit a different security chain or a `permitAll` route. That test is useful for finding route-bypass bugs, yet **does not replace** a pure changed-path test between two `/{id}` values within the same HMAC scope.

Maintain two separate test groups:

- **Same protected route family:** `/api/orders/42` → `/api/orders/43` to prove the path is signed.
- **Security boundary mutation:** `/api/orders/42` → `/admin/orders/42`, `/health`, or another context path to prove chains/matchers cannot be bypassed by policy.

## 8. Unit testing the canonicalizer: does path really enter MAC input?

Before integration tests, unit tests can check that the canonicalizer produces distinct bytes when only the path changes.

```java
@Test
void canonicalBytesChangeWhenOnlyPathChanges() {
    CanonicalRequest a = canonicalizer.build(
            "GET", "/api/orders/42", "", new byte[0],
            "2026-11-28T03:00:00Z", "nonce-A");

    CanonicalRequest b = canonicalizer.build(
            "GET", "/api/orders/43", "", new byte[0],
            "2026-11-28T03:00:00Z", "nonce-A");

    assertFalse(Arrays.equals(a.bytes(), b.bytes()));
}
```

`CanonicalRequest` and `canonicalizer` are hypothetical application APIs, not JDK types. This test is **necessary but insufficient**: two differing canonical byte arrays do not guarantee the real verifier extracts the right path when computing HMAC. Integration tests must submit the old signature against the new path.

An independent cryptographic check:

```java
byte[] key = testSecret();
String sig42 = signCanonical("GET", "/api/orders/42", key);
String sig43 = signCanonical("GET", "/api/orders/43", key);

assertNotEquals(sig42, sig43);
```

This snippet illustrates a test helper, not a built-in API. Distinct signatures are expected from HMAC over two distinct messages; there is no need to print signatures to logs to observe this.

## 9. Mutation matrix: changing the path in multiple ways

Changed path is not limited to swapping `42` for `43`. Some variants may be normalized differently by frameworks or proxies; classify them according to the canonicalization policy:

| Variant | Original request | Mutated request | What must be proven |
| --- | --- | --- | --- |
| Change path variable | `/api/orders/42` | `/api/orders/43` | Old signature must be rejected |
| Change fixed segment | `/api/orders/42` | `/api/users/42` | Cannot reuse signature of another resource type |
| Add segment | `/api/orders/42` | `/api/orders/42/items` | New request target must reject old signature |
| Remove segment | `/api/orders/42/items` | `/api/orders/42` | Path must not collapse outside contract |
| Trailing slash | `/api/orders/42` | `/api/orders/42/` | Accept/reject must follow canonical rule |
| Different casing | `/api/Orders/42` | `/api/orders/42` | Never auto-lowercase path unless contract specifies |
| Duplicate slash | `/api/orders/42` | `/api//orders/42` | Controlled framework/proxy normalization |
| Percent encoding | `/api/orders/%34%32` | `/api/orders/42` | Raw vs. decoded policy must be consistent |
| Encoded slash | `/api/files/a%2Fb` | `/api/files/a/b` | No path-segment bypass after decoding |
| Dot segments | `/api/x/../orders/42` | `/api/orders/42` | Canonical normalization or rejection at the edge |
| Matrix parameter | `/api/orders/42` | `/api/orders/42;v=2` | Contract and router must agree |
| API version | `/v1/orders/42` | `/v2/orders/42` | Versioned paths must be protected |
| Context path/prefix | `/public/api/orders/42` | `/api/orders/42` | Clear contract on public vs. internal target |
| Unicode/UTF-8 | Encoded path per policy | Different codepoint/encoding | Do not rely on implicit framework normalization |
| Empty/root path | `/api/orders/42` | `/` | Never unintentionally fall into an anonymous policy |

**Do not force every variant to return `401`.** The servlet container, Spring Security HTTP firewall, or gateway may reject an invalid raw path with `400` before the HMAC verifier runs. In that case, the test belongs to **input normalization / routing boundary** and should record the rejection stage. When proving HMAC path binding specifically, choose two valid paths on the same security route so the verifier definitely processes the request.

### 9.1. Percent encoding can cause false positives/false negatives

Example:

```text
/api/orders/%34%32
/api/orders/42
```

These two forms may resolve to the same logical path variable after URL decoding, yet their **raw bytes differ**. A contract can choose one of two approaches:

1. **Raw request target signing:** the two strings differ → different HMACs; reusing the signature must fail.
2. **Canonical decoded-and-reencoded target:** they may canonicalize to the same string **if** the contract and firewall allow it; tests must verify that exact rule.

Do not assume the second approach is inherently "insecure" or "right"; the requirement is a single unambiguous canonicalization contract that never resolves to a different resource than what was signed. If the server accepts equivalent forms, verify the **executed route still maps to the exact same resource** with no traversal/bypass.

## 10. Changed path and changed query are related tests

Both path and query belong to the request target in many HMAC protocols, yet they warrant separate tests.

Example:

```text
A: /api/orders/42?view=short
B: /api/orders/43?view=short   (changed path)
C: /api/orders/42?view=full    (changed query)
D: /api/orders/42?view=short&admin=true (extra query)
```

In changed path tests, keep the query fixed to isolate path effects. In changed query tests, keep the path fixed and alter one or more parameters. The contract must specify handling of:

- Query parameter order, e.g., `a=1&b=2` vs. `b=2&a=1`.
- Duplicate keys, e.g., `role=user&role=admin`.
- Empty query or empty values, trailing `?` and `=`.
- Percent encoding, `+` vs. `%20`.
- Unicode and valid/invalid unencoded characters.
- Query parameters added or stripped by a gateway.

If query is unsigned under the contract, modifying the query will not trigger a signature mismatch yet can still alter business behavior. That is a design decision to examine in the threat model; do not blindly transfer changed-path test expectations onto changed-query tests.

## 11. Gateway/proxy rewrites: signature valid at client yet path differs at service

A common deployment pattern:

```text
Client signs:       POST /public/v1/orders/42
Edge gateway gets:  POST /public/v1/orders/42
Gateway rewrites:   POST /internal/orders/42
Spring Boot gets:   POST /internal/orders/42
```

If the contract specifies signing the **public request target**, the service's verifier needs a trustworthy way to recover `/public/v1/orders/42`, or HMAC must be verified at the edge **before** rewriting.

`Forwarded` per RFC 7239 carries `for`, `by`, `host`, `proto`; **it does not define original path/query**. Some gateways use `X-Original-URI` or `X-Forwarded-Prefix` by convention, yet those headers can be spoofed by clients if ingress does not sanitize them.

### 11.1. Positive test through gateway

```text
signed_public_target = /public/v1/orders/42
sent_public_target   = /public/v1/orders/42
gateway_upstream     = /internal/orders/42
expected             = HMAC accepted
```

This test confirms proxy rewrites do not break verification when the canonical policy uses the public URI.

### 11.2. Negative test changing public path

```text
signed_public_target = /public/v1/orders/42
sent_public_target   = /public/v1/orders/43
gateway_upstream     = /internal/orders/43
signature            = keep signature of /42
nonce                = fresh, never used
expected             = HMAC rejected before handler
```

If the service recovers the original URI from ingress, the test must confirm the **ingress-sanitized value** is used. Never allow a client to inject `X-Original-URI: /public/v1/orders/42` so a request routed to `/43` authenticates as `/42`.

### 11.3. Attempting to spoof forwarded/original path

An important attack case:

```http
GET /public/v1/orders/43 HTTP/1.1
X-Original-URI: /public/v1/orders/42
X-Forwarded-Host: trusted.example.test
X-Signature: <signature_for_/public/v1/orders/42>
```

A secure outcome requires the gateway to **strip or overwrite** client-supplied forwarded metadata, the service to trust metadata only from authorized proxies, and the canonical target to match the **actually routed resource**. A test calling the service directly with self-injected trusted headers tests only header-parsing logic, **not the trust boundary**.

### 11.4. Two permitted verification models

| Model | Signed path | Verification point | Test requirements |
| --- | --- | --- | --- |
| **Verify at edge** | Client-sent public path | Gateway before rewrite | Edge rejects changed path before forwarding; downstream identity has a trust contract |
| **Verify at service** | Published public path or internal target | Spring Security in service | Metadata/path preserved and origin-authenticated; rewrite does not alter logical target |

Never "try public path and then internal path until a signature matches." That expands the set of accepted messages and prevents tests from proving a single target is protected.

## 12. Spring MVC: Servlet path, context path, and firewall

In Spring MVC, `HttpServletRequest` exposes several path-related getters. Design the verifier and tests so they match the contract.

Illustrative snippet:

```java
String requestUri = request.getRequestURI();
String servletPath = request.getServletPath();
String query = request.getQueryString();
String contextPath = request.getContextPath();

// Illustrates container-provided values only.
// Do not blindly treat servletPath as the canonical public target.
```

If the app runs under context path `/app`, `getRequestURI()` may be `/app/api/orders/42`, while `getServletPath()` differs. If a reverse proxy strips a prefix, the client-side path differs further. Tests must specify exactly which path is signed rather than arbitrarily adding or stripping context paths to "make the signature pass."

### 12.1. Filter must execute before the controller

Example logic:

```java
final HmacVerification verified;
try {
    verified = hmacVerifier.verify(request);
} catch (AuthenticationException ex) {
    SecurityContextHolder.clearContext();
    authenticationEntryPoint.commence(request, response, ex);
    return; // Prevent controller from seeing the altered path.
}

// If verifier read the body, pass a replaying request wrapper.
SecurityContextHolder.setContext(
        buildContextFromVerifiedIdentity(verified));
chain.doFilter(verified.requestForChain(), response);
```

`HmacVerification` and helpers are application-defined types. The filter extends `OncePerRequestFilter` and must be wired into `SecurityFilterChain` with the right scope. `@RestControllerAdvice` does not substitute for handling HMAC errors raised before `DispatcherServlet`.

### 12.2. Firewall filters may reject before HMAC

Spring Security includes `StrictHttpFirewall`, and servlet containers restrict encoded slashes, semicolons, newlines, path traversal, and invalid URLs. When rejected here, the status may be `400` before HMAC is computed.

When running the mutation matrix:

- Test valid paths `/api/orders/42` → `/api/orders/43` to prove HMAC path binding.
- Test encoded/traversal variants separately to verify ingress/firewall rejects ambiguous targets.
- Do not relax the firewall merely to make tests return `401`. If a path form is forbidden by the firewall, **early rejection is still a safe outcome**.
- Never disable security filters in `MockMvc`; `addFilters=false` can render the test meaningless.

## 13. Spring WebFlux: WebTestClient and the actual transmitted URI

In WebFlux, requests use `ServerWebExchange` and `ServerHttpRequest`. The HMAC filter is commonly built with `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, or a custom `WebFilter`.

Illustrative test:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ChangedPathHmacWebFluxIT {

    @Autowired WebTestClient client;
    @Autowired HmacTestSigner signer;

    @Test
    void changedPathIsRejected() throws Exception {
        var signed = signer.sign(
                "GET",
                "/api/orders/42",
                "",
                new byte[0],
                Instant.now().toString(),
                "webflux-path-" + UUID.randomUUID());

        client.get()
                .uri(URI.create("/api/orders/43"))
                .header("X-Key-Id", signed.keyId())
                .header("X-Request-Timestamp", signed.timestamp())
                .header("X-Request-Nonce", signed.nonce())
                .header("X-Signature", signed.signature())
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
```

`HmacTestSigner` is a test fixture, not a Spring API. Running on `RANDOM_PORT` tests the HTTP codec/router as well when transport-level integration is desired. When signing raw paths containing percent encoding, pass a `URI` and/or use a controlled raw HTTP client to prevent the test client from re-encoding the URI.

### 13.1. When WebFlux signs the body

If HMAC signs the body, changed path tests must keep **identical body bytes**:

1. Prepare `byte[] body` once.
2. Sign `method + signedTarget + bodyHash` with that body.
3. Send the **exact same `byte[]` body** to the mutated path.
4. Verifier reads the bounded body from `Flux<DataBuffer>`, computes the hash, verifies the signature, and replays the body to the handler only on success.
5. Verify rejected requests never execute the handler and pooled buffers are released.

Never use `block()` in a reactive filter and never log raw bodies, shared secrets, or signatures. Tests lacking memory bounds can allow attackers to send huge bodies to any path to exhaust resources even when HMAC rejects them.

### 13.2. Reactive pipelines must produce zero side effects before authentication

A bug can occur if a business publisher is subscribed before or outside the authentication chain. Changed path tests should use service spies/invocation counters to guarantee downstream `Mono`/`Flux` publishers are never subscribed when the signature mismatches.

With WebFlux, `WebTestClient` alone does not prove the gateway preserved the raw request target; a test across the real edge is still necessary.

## 14. Combining changed path with key rotation and anti-replay

### 14.1. A fresh nonce is a prerequisite of the test

**Wrong:**

```text
1. Send /42 with nonce=N, valid HMAC -> accepted.
2. Send /43 with nonce=N, /42's HMAC -> 401.
3. Conclude path is signed.
```

Step 2 may be blocked by the nonce store because `N` was already used, even if the verifier ignores the path. The conclusion is unproven.

**Right:**

```text
1. Case A: sign /42, send /42, nonce=N1 -> accepted.
2. Case B: sign /42, send /43, unused nonce=N2 -> signature mismatch.
3. Case C: sign /43, send /43, unused nonce=N3 -> accepted.
4. Separate test: replay a valid request with its own nonce
   to prove anti-replay.
```

If an HMAC verifier reserves the nonce **before** validating the signature, weigh the risk of attackers consuming legitimate users' nonces with forged requests. A common design checks signature and timestamp validity prior to atomic reservation; regardless of ordering, tests must isolate the failure cause.

### 14.2. Key rotation must not break path binding

During rotation, the service may accept keys v1 and v2 per policy. For **each still-valid key version**, repeat:

- Sign `/api/orders/42` with v1, send to `/43` → reject.
- Sign `/api/orders/42` with v2, send to `/43` → reject.
- Re-sign `/43` with v1/v2 and a fresh nonce → authentication may succeed while that version remains permitted.
- Revoked key → reject even when path and signature match.

Never let the verifier "try every key" or "try multiple canonical paths" unboundedly until something matches. `keyId` selects the credential/version per server policy; HMAC must bind both client identity and the right request target.

### 14.3. Passing after a path change is not always an HMAC bug

If a system **intentionally omits path** in the contract, a signature can remain valid when the path changes. In that case, a changed path test reveals a **gap in the signing contract**, and the team must decide whether to add signed fields or compensating controls per the threat model. Do not label it a "verifier bug" if the implementation faithfully follows a pathless contract; the defect may reside in contract design.

Conversely, if the server rejected due to **authorization** on path B, the test still has not proven path integrity. Inspect the authn stage independently.

## 15. Property-based testing and path fuzzing

Beyond fixed paths, mutations can be generated automatically:

```text
given: valid signing input for canonicalTarget A
when:  mutate exactly one path component to obtain B
and:   keep method, headers, body, timestamp, nonce, signature unchanged
then:  if canonical(B) != canonical(A), verification must reject
       unless request is rejected earlier by transport/firewall
```

This is a **conditional property**. If the canonicalizer specifies two different raw paths as equivalent, do not expect distinct HMACs solely because wire bytes differ. Most importantly, **no two distinct logical targets may ever be accepted by the same signature**.

Useful mutations:

- Flipping one digit in an ID or fixed segment.
- Adding/removing segments, trailing slashes, uppercase/lowercase variations.
- Percent encoding and double encoding of `/` and `.`.
- Dot segments `.`/`..`, duplicate slashes, and semicolon parameters.
- Unicode with differing normalization forms.
- Context paths, gateway prefixes, and version prefixes.
- Query mutations when the contract signs the full request target.
- Very long paths and high segment counts to test resource limits.

### 15.1. Separating generator, oracle, and transport

A fuzz suite has three parts:

1. **Generator:** produces valid path A and mutated path B.
2. **Oracle:** computes canonical bytes for both paths per contract; determines whether they differ or are equivalent.
3. **Transport runner:** sends the A-signed request to B through Servlet/WebFlux/gateway.

When a test fails, save the seed and **sanitized synthetic inputs** for reproduction. Never save production shared secrets, raw credentials, or bodies containing personal data. For paths rejected by the container before the verifier, record the classification "rejected by firewall" instead of calling it "HMAC signature mismatch."

## 16. Telemetry and testing without creating a security oracle

For diagnostics, internal audits may record:

```json
{
  "event": "hmac.authentication.rejected",
  "request_id": "test-changed-path-17",
  "route_template": "/api/orders/{id}",
  "canonical_contract_version": "hmac-v1",
  "reason_code": "signature_mismatch",
  "http_status": 401
}
```

Never log:

- Shared secrets or key bytes, including retired key versions.
- Supplied signatures or server-computed expected HMACs.
- Canonical strings containing sensitive raw URI/query, headers, or bodies.
- Raw `Authorization`, nonces, or personal data inside `/api/orders/{id}`.
- Client-supplied raw key IDs as if they were verified principals.

Use counter `hmac.requests.rejected` with bounded labels `stage="authentication"`, `reason="invalid_signature"`, `route="orders_read"`, avoiding raw paths or order IDs as metric tags.

**Distinguish metrics from test conclusions:** an incremented `invalid_signature` counter is a helpful signal, yet tests must still prove the request genuinely entered the verifier and bypassed the service, because retries or multiple filters might also increment counters. In production, never publicly disclose detailed reasons that help attackers distinguish key lookup from signature mismatch.

## 17. Common pitfalls and how to avoid them

| Pitfall | Why the test is untrustworthy | Fix |
| --- | --- | --- |
| Sign path A, send A successfully, then reuse nonce on B | B may fail on replay, not on path | Use a fresh nonce for Case B |
| Send path B without a registered controller | `404` can mask an HMAC bug | Use two paths in the same route family plus positive control |
| Assert only `status != 200` | `403`/`404`/`500` can be mistaken for pass | Assert authn outcome and side effects |
| Re-sign path after mutating in negative test | No longer tests integrity | Keep path A's signature |
| Use `@PathVariable` as canonical input | Route pattern/decoded value may lose raw form | Use request target per contract |
| Omit query from signing contract while assuming query is protected | Query mutation can alter business behavior | Test query separately, revise contract |
| Relax firewall to force encoded paths to return `401` | Opens request smuggling/traversal surface | Accept early firewall rejection, test binding with valid paths |
| Skip proxy rewrites in integration tests | Passes locally yet fails on public API | Test edge/service along trust boundary |
| Trust client-sent `X-Original-URI` | Client can spoof signed target | Ingress sanitizes/overwrites, service trusts only authorized proxies |
| Test only one key version | Rotation may drop path binding during fallback | Repeat tests across v1/v2/revoked |
| Disable HMAC filter in `MockMvc` | Requests reach handlers without signatures | Enable the full security chain |
| Compare signatures with `String.equals` and log both | May leak timing or sensitive info | Decode bytes, use constant-time comparison, log reason code |
| Test path with re-serialized JSON body | Two changing variables obscure root cause | Keep exact raw body bytes when swapping path |
| Controller causes side effects before verifier | A rejected request could still mutate state | Block in security layer before handler |
| Use real secrets and log headers in tests | Key exposure risk | Dedicated test credentials, sanitized audit logs |

## 18. Practice exercise: writing a complete changed path test

Assume `GET /api/orders/{id}` requires HMAC-SHA256, an empty body, and path/query in the canonical request; headers include key ID, timestamp, nonce, and signature. The client holds `orders:read` for test resources 42 and 43. The server sits behind a gateway that rewrites prefix `/public/v1` to `/api`.

Execute:

1. **Document the canonical contract:** specify raw/canonical path, query, method, signed headers, body SHA-256, and timestamp/nonce encoding. Include golden vectors with dummy secrets.
2. **Build a signer fixture:** emit valid HMAC headers for a supplied `signedTarget`; never call the internal verifier directly to obtain expected signatures.
3. **Baseline:** sign `/api/orders/42`, send `/api/orders/42` with a fresh nonce, assert authentication succeeds and returns order 42.
4. **Changed path:** sign `/api/orders/42`, send `/api/orders/43` with unchanged signature and headers, and a **fresh unused nonce distinct from baseline**. Assert `401`, internal reason signature mismatch in test-only instrumentation, and zero service invocations.
5. **Positive control:** re-sign `/api/orders/43` with a fresh nonce, send `/43`, and assert authentication succeeds; if the fixture is authorized, receive order 43.
6. **Authorization control:** use valid HMAC for path 43 on a principal lacking `orders:read`, assert `403` without conflating with `401`.
7. **Mutation matrix:** test segment swaps, trailing slashes, casing, percent encoding, duplicate slashes, and context paths; accurately classify signature mismatch vs. early HTTP/firewall rejection.
8. **Gateway end-to-end:** sign public path, pass through proxy rewrite, and assert success; keep path A's signature while sending public path B and assert rejection; attempt spoofing `X-Original-URI`.
9. **Key rotation and replay:** repeat changed path with overlap-active key versions, reject revoked keys, test duplicate nonces separately; verify atomic nonce store across multiple instances.
10. **Safe observability:** log request ID, route template, contract version, reason code; never log secrets, raw signatures, expected digests, raw nonces, or bodies.

### Completion criteria

A changed path test meets requirements when it proves that:

- A signature for **target A** cannot authenticate **target B** when canonical targets differ per contract.
- Both A and B are valid paths under security policy; B has its own positive control.
- Negative cases use fresh nonces rather than relying on replay/404/403 as a proxy for path verification.
- The verifier rejects before any controller or business side effects run.
- Percent encoding, context paths, and gateway rewrites follow **a single canonicalization contract**, with proxy metadata authenticated through an established trust boundary.
- Valid signatures still undergo authorization; key rotation and anti-replay are never bypassed to turn tests green.

**Conclusion:** A Changed path test is more than altering a URL string and awaiting `401`. It proves that HMAC binds credentials to the **exact HTTP resource target processed by the system**, across client signer, gateway/proxy, Spring Security, and controller — while cleanly separating signature failures, replay, routing, and authorization.
