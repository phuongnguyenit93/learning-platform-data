# Changed method test: testing protection against HTTP method tampering after HMAC signing

## 1. Lesson objectives

The **Changed method test** lesson belongs to the **Testing HMAC** chapter of the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. This module designs HTTP request authentication using **HMAC with a shared secret** and a **canonical request** with an explicit contract covering the HTTP method, URI, headers, and/or body bytes. Learners must also validate timestamps/nonces against replay, manage key rotation, test across proxies/gateways, and separate **authentication** from **authorization**.

A highly dangerous implementation flaw occurs when **a signature is computed over one HTTP method while the server executes another**. For instance, the client signs `GET /orders/42`, and an attacker or proxy layer alters the request to `DELETE /orders/42` while keeping the original signature. If the verifier omits the method from the canonical request, or verifies the method before a rewrite while the controller handles the method after the rewrite, the request's meaning can be altered without failing signature verification.

The **Changed method test** verifies that *changing the HTTP method after signing while preserving the HMAC proof* is rejected under the authentication contract, never reaches the business handler, and causes zero side effects. The lesson progresses from unit test vectors to Spring MVC/WebFlux integration and end-to-end tests through a gateway/proxy.

After this lesson, learners can:

1. Explain why the method must be included in the canonical request whenever API semantics or privileges depend on the method.
2. Design positive tests and **controlled negative tests** for swapping `GET` ↔ `POST`, `POST` → `PUT`/`DELETE`/`PATCH`, `GET` ↔ `HEAD`, and case-sensitive methods.
3. Distinguish **modifying the method while keeping the signature** from **a client legitimately signing a new request with a different method**.
4. Inspect the exact method observed at the verifier, gateway, and controller; identify method overrides, CORS preflight, route matching, and proxy request transformations.
5. Combine tests with timestamp/nonce, key state, body digest, and authorization without inadvertently causing tests to fail for unrelated reasons.
6. Build assertions for HTTP status, error bodies, security context, logs, and **zero side effects**.

## 2. Why is changing the method security-relevant?

The HTTP method expresses how the client intends to interact with a resource. Common methods include:

| Method | Common semantics | Risk if method changes while HMAC remains valid |
|---|---|---|
| `GET` | Read resource state/representation | Turns a read query into a write/delete operation on a route sharing the same path |
| `HEAD` | Same semantics as GET without a response body | Different handler behavior, caching, or access control if misconfigured |
| `POST` | Submit data to process/create a resource | Alters business action or creates a transaction |
| `PUT` | Create/replace resource state per contract | Overwrites a resource instead of merely reading it |
| `PATCH` | Partially modify a resource | Updates content never signed by the client |
| `DELETE` | Request resource deletion | Deletes instead of reading or creating |
| `OPTIONS` | Describes communication options / CORS preflight in many cases | Bypasses or hits different preflight policies than the real request |

These are general descriptions of HTTP semantics, **not a guarantee** that every API implements each method accurately. What must be protected is the *actual meaning of the request at the application*. Attackers cannot always alter the method in transit over HTTPS: when TLS is configured properly, external observers cannot modify bytes between TLS endpoints. Nevertheless, TLS-terminating proxies, rewriting gateways, buggy clients/gateways, HTTP method overrides, or compromised internal hops can cause the executed method to differ from the signed method.

### 2.1. Hypothetical attack example

A client holding credential `partner-a-k3` signs:

```http
GET /api/orders/42 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1795800000
X-Nonce: n-unique-01
X-Signature: <HMAC of GET /api/orders/42>
```

An intermediary modifies it to:

```http
DELETE /api/orders/42 HTTP/1.1
Host: api.example.test
X-Key-Id: partner-a-k3
X-Timestamp: 1795800000
X-Nonce: n-unique-01
X-Signature: <old GET signature>
```

If the canonical request includes the exact method, e.g., `GET` vs. `DELETE`, the server's recomputed MAC **differs** from the client's MAC and must reject the request.

If the system signs only path + body while **omitting the method**, both requests share the same canonical string and the old signature still passes. That is an integrity flaw in the signing protocol, not merely a routing issue.

### 2.2. What a Changed method test does *not* prove

- A test that changes `POST` to `DELETE` and receives `401` does not automatically prove the method is signed: the request might fail due to an expired timestamp, duplicate nonce, missing route, or missing key.
- A test returning `405 Method Not Allowed` may never have reached the verifier. It proves the route rejects the method, **not that the signature binds the method**.
- Changing the method and **validly re-signing** with an authorized key is not tampering: it is a separate request that must undergo normal authentication, freshness, and authorization checks.
- A Java unit test does not prove the gateway or framework passes the **exact raw method** into the canonical builder in production.
- Not every route requires HMAC: CORS `OPTIONS` preflight or health endpoints may be unsigned by policy; test scope must be defined accordingly.

## 3. Placing the HTTP method into the canonical contract

For testing to be meaningful, both sides must agree on the **byte representation** of the method. Below is an **HMAC-V1 contract strictly for hands-on exercises**, not a Spring default:

```text
HMAC-V1
<HTTP_METHOD>
<RAW_PATH>
<RAW_QUERY_OR_EMPTY>
<KEY_ID>
<TIMESTAMP_SECONDS>
<NONCE>
<HEX_SHA256_BODY_BYTES_LOWERCASE>
```

Conventions:

1. Lines are joined by **LF** (`\n`), **UTF-8** encoded, with **no trailing LF**.
2. `HTTP_METHOD` is taken from the **actual method on the HTTP request** processed by the verifier, e.g., `POST`; never from a self-declared header like `X-Original-Method`.
3. HTTP method tokens are **case-sensitive** per HTTP semantics. This example contract allows only the exact uppercase set `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`. Do not silently call `toUpperCase()` to accept other tokens; extension methods require an explicit versioned policy.
4. `RAW_PATH` and `RAW_QUERY` represent the request-target defined at the verification point. Preserve percent-encoding and query order per contract; `/api/a%2Fb` differs from `/api/a/b`. This lesson does not assume those representations are equivalent.
5. `KEY_ID` locates the shared secret and is also included in the canonical input to prevent signature reuse across different key ID metadata.
6. `TIMESTAMP_SECONDS` and `NONCE` are signed to protect freshness and prevent replay. A valid MAC alone is **not enough**: the verifier must also check time and atomically claim the nonce.
7. `HEX_SHA256_BODY_BYTES_LOWERCASE` is SHA-256 over the **body bytes received at the verification point**; do not parse JSON and re-serialize it to compute the hash.

Formula:

```text
bodyHash  = lowercaseHex(SHA256(actualBodyBytes))
canonical = "HMAC-V1\n" + actualMethod + "\n" + rawPath + "\n"
            + rawQuery + "\n" + keyId + "\n" + timestamp + "\n"
            + nonce + "\n" + bodyHash
signature = Base64URL_noPadding(HMAC_SHA256(secret, UTF8(canonical)))
```

Sample data with an empty body:

```text
HMAC-V1
GET
/api/orders/42

partner-a-k3
1795800000
n-unique-01
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The blank line between path and key ID is an **empty raw query**. Replacing `GET` with `DELETE` alters the canonical input, so the recomputed HMAC-SHA256 must differ with overwhelming probability; this forms the basis for writing tests. Secrets never need to be exposed in logs or error messages to perform this comparison.

> To avoid confusion: the timestamp in the example is fixed test data, **not a timestamp valid at every execution time**. Pure cryptographic tests may use fixed timestamps; integration tests with timestamp validation must use a fake clock or timestamps close to test execution time.

## 4. Designing interference-free changed-method tests

**Core principle:** between a positive test and a negative test, **change only the HTTP method**; keep all other components constant. When moving to integration tests with an anti-replay store, manage nonces deliberately because a request already authenticated in an earlier test may have claimed the nonce.

### 4.1. Minimum test suite

| Case | Signed request | Method sent to verifier | Signature sent | Expectation at MAC step |
|---|---|---|---|---|
| P1 — baseline | `POST` | `POST` | POST signature | Pass |
| N1 — swapped method | `POST` | `PUT` | **Keep POST signature** | Fail |
| N2 — swapped to delete | `GET` | `DELETE` | **Keep GET signature** | Fail |
| N3 — reverse swap | `DELETE` | `GET` | Keep DELETE signature | Fail |
| N4 — HEAD vs. GET | `GET` | `HEAD` | Keep GET signature | Fail |
| N5 — PATCH vs. PUT | `PATCH` | `PUT` | Keep PATCH signature | Fail |
| P2 — freshly signed request | `PUT` | `PUT` | New PUT signature, valid timestamp/nonce | MAC passes; still checks authorization |
| N6 — non-policy method | `POST` | `post` or disallowed extension | POST signature | Reject, do not normalize to POST |
| N7 — unsigned method | Intentionally buggy test signer fixture | `POST` then `DELETE` | Signature per buggy contract | Test must catch missing method binding |

To avoid false positives:

- In unit tests focused on MAC, **do not enable** the nonce replay store; test canonicalization and MAC only.
- In end-to-end integration tests, generate a **newly signed valid request** with its own nonce for each independent case. Specifically, the "change method only" negative test must start from a fresh signature **never seen by the verifier**, or reset an isolated replay store so it fails on MAC rather than pre-existing nonce.
- Use an active credential, right secret, matching body, in-window timestamp, and a route/HTTP method permitted to reach the HMAC verifier.
- Record the verifier's **internal reason** in the test environment to confirm failure is `invalid_mac` or `method_not_allowed_by_signing_contract`, while keeping the public response a generic authentication error.
- Run tests strictly in isolated test environments; never target production data with `DELETE` requests. Use mock handlers or side-effect counters.

### 4.2. Two orthogonal test axes

A `DELETE /api/orders/42` request may have a **valid HMAC** yet be denied because the client lacks delete permissions. Test both axes:

| MAC under actual method | Authorization for that method | Behavior |
|---|---|---|
| Invalid | Not evaluated further | 401 or contract auth failure, handler does not run |
| Valid | Missing DELETE permission | 403 (or 404 per policy), nothing deleted |
| Valid | Has DELETE permission | Enters handler; business logic enforces idempotency/preconditions |
| Valid | Route does not support DELETE | 405 per routing policy, occurring before or after authn depending on setup |

Do not write tests asserting "changing method must always return 401" when the route matcher or security chain only applies to a specific method. To prove method binding, **catch the negative case at the verifier itself** (unit/contract tests), then verify real policy at the integration layer.

## 5. Java 17+ example: canonicalizer and MAC for tests

The example below illustrates **strictly the HTTP method binding in HMAC** in plain Java. It does not implement a credential registry, timestamp checks, atomic nonce claiming, or Spring Security. Those parts are covered in separate integration tests later.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Objects;
import java.util.Set;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

record SignedHttpInput(
        String method,
        String rawPath,
        String rawQuery,
        byte[] body) {}

record HmacMetadata(
        String keyId,
        String timestampSeconds,
        String nonce,
        String signature) {}

final class TestHmacV1 {
    private static final Set<String> METHODS =
            Set.of("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS");

    private TestHmacV1() {}

    static String canonical(SignedHttpInput request, HmacMetadata meta) {
        Objects.requireNonNull(request);
        Objects.requireNonNull(meta);

        // Do not auto-upper/lowercase: method is a case-sensitive token.
        if (!METHODS.contains(request.method())) {
            throw new IllegalArgumentException("Method is not allowed by HMAC-V1");
        }
        if (request.rawPath() == null
                || !request.rawPath().startsWith("/")
                || request.rawPath().indexOf('\r') >= 0
                || request.rawPath().indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid raw path");
        }
        String query = request.rawQuery() == null ? "" : request.rawQuery();
        if (query.indexOf('\r') >= 0 || query.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid raw query");
        }
        requireToken(meta.keyId());
        requireToken(meta.timestampSeconds());
        requireToken(meta.nonce());
        Objects.requireNonNull(request.body(), "body");

        String digest;
        try {
            byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                    .digest(request.body());
            digest = HexFormat.of().formatHex(bodyHash);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(error);
        }

        return String.join("\n",
                "HMAC-V1",
                request.method(),
                request.rawPath(),
                query,
                meta.keyId(),
                meta.timestampSeconds(),
                meta.nonce(),
                digest);
    }

    static String sign(
            SignedHttpInput request, HmacMetadata metadata, byte[] secret) {
        Objects.requireNonNull(secret, "secret");
        if (secret.length < 32) {
            throw new IllegalArgumentException("Insufficient test key length");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] bytes = mac.doFinal(
                    canonical(request, metadata)
                            .getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(bytes);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(error);
        }
    }

    static boolean verify(
            SignedHttpInput received,
            HmacMetadata headers,
            byte[] secret) {

        // Illustrates MAC verification only. Production adds timestamp,
        // active key check, replay guard, and secure error handling.
        String expected = sign(received, headers, secret);
        try {
            byte[] actual = Base64.getUrlDecoder()
                    .decode(headers.signature());
            byte[] expectedBytes = Base64.getUrlDecoder()
                    .decode(expected);
            return actual.length == 32
                    && MessageDigest.isEqual(expectedBytes, actual);
        } catch (IllegalArgumentException invalidBase64) {
            return false;
        }
    }

    private static void requireToken(String token) {
        if (token == null || !token.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid signed metadata");
        }
    }
}
```

**Limitations of the illustrative code:**

- The contract accepts a specific uppercase method set; any API-permitted extension method must be explicitly defined rather than implicitly uppercased.
- `rawQuery == null` is represented as an empty string under this test contract. If a project distinguishes absent query from empty query, define a different canonical version.
- `body` in the record is a mutable array; production should snapshot/copy immutable bytes at the exact signing/verification point. If a filter/proxy alters the body after signing, guarantees no longer hold.
- The secret key in test examples must be randomly generated or provided by fixtures; production must never hardcode keys. HMAC-SHA256 is a keyed MAC, **not** a plain SHA-256 hash of data and secret.
- `MessageDigest.isEqual` compares MACs with less content-dependent timing leakage than `String.equals`; bounded parsing and pipeline-wide protections against key-existence side channels are still required.
- When integrating `canonical(...)` into a server, map all client-data formatting errors to safe responses so unchecked exceptions never accidentally become `500` or echo canonical strings/secrets.

### 5.1. JUnit 5 unit tests: keeping signature fixed while changing method

The following tests reuse `TestHmacV1` above. All data comes from dummy fixtures; no server or Redis connection is needed.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class ChangedMethodHmacTest {
    private static final byte[] SECRET =
            "0123456789abcdef0123456789abcdef"
                    .getBytes(StandardCharsets.UTF_8);

    private static SignedHttpInput request(String method) {
        return new SignedHttpInput(
                method,
                "/api/orders/42",
                "mode=standard",
                "{\"status\":\"ready\"}".getBytes(StandardCharsets.UTF_8));
    }

    private static HmacMetadata signedHeaders(
            SignedHttpInput signedRequest, String nonce) {

        HmacMetadata unsigned = new HmacMetadata(
                "partner-a-k3", "1795800000", nonce, "");
        String signature = TestHmacV1.sign(
                signedRequest, unsigned, SECRET);
        return new HmacMetadata(
                unsigned.keyId(),
                unsigned.timestampSeconds(),
                unsigned.nonce(),
                signature);
    }

    @Test
    void originalPostMustPassTheMacCheck() {
        SignedHttpInput post = request("POST");
        HmacMetadata proof = signedHeaders(post, "nonce-post-1");

        assertTrue(TestHmacV1.verify(post, proof, SECRET));
    }

    @Test
    void changingPostToPutWithoutResigningMustFail() {
        SignedHttpInput post = request("POST");
        HmacMetadata proof = signedHeaders(post, "nonce-post-2");

        // Only method changes: path, query, body, keyId, time, nonce,
        // signature, and secret remain unchanged.
        SignedHttpInput tampered = request("PUT");

        assertFalse(TestHmacV1.verify(tampered, proof, SECRET));
        assertNotEquals(
                TestHmacV1.canonical(post, proof),
                TestHmacV1.canonical(tampered, proof));
    }

    @Test
    void changingGetToDeleteWithoutResigningMustFail() {
        SignedHttpInput get = request("GET");
        HmacMetadata proof = signedHeaders(get, "nonce-get-1");

        assertFalse(TestHmacV1.verify(
                request("DELETE"), proof, SECRET));
    }

    @Test
    void changingGetToHeadWithoutResigningMustFail() {
        SignedHttpInput get = request("GET");
        HmacMetadata proof = signedHeaders(get, "nonce-get-2");

        assertFalse(TestHmacV1.verify(request("HEAD"), proof, SECRET));
    }

    @Test
    void changingPatchToPutWithoutResigningMustFail() {
        SignedHttpInput patch = request("PATCH");
        HmacMetadata proof = signedHeaders(patch, "nonce-patch-1");

        assertFalse(TestHmacV1.verify(request("PUT"), proof, SECRET));
    }

    @Test
    void legitimatePutResignedAsNewRequestCanPassMacCheck() {
        SignedHttpInput put = request("PUT");
        HmacMetadata newProof = signedHeaders(put, "nonce-put-fresh");

        assertTrue(TestHmacV1.verify(put, newProof, SECRET));
        // Authentication success does NOT mean PUT is authorized.
    }

    @Test
    void lowerCasePostIsNotSilentlyNormalized() {
        HmacMetadata proof = signedHeaders(
                request("POST"), "nonce-case-1");

        assertThrows(IllegalArgumentException.class,
                () -> TestHmacV1.verify(
                        request("post"), proof, SECRET));
    }

    @Test
    void bodyAndQueryAreAlsoBoundByTheSameContract() {
        SignedHttpInput post = request("POST");
        HmacMetadata proof = signedHeaders(post, "nonce-other-fields");

        SignedHttpInput queryChanged =
                new SignedHttpInput("POST", "/api/orders/42",
                        "mode=other", post.body());
        SignedHttpInput bodyChanged =
                new SignedHttpInput("POST", "/api/orders/42",
                        "mode=standard",
                        "{\"status\":\"done\"}"
                                .getBytes(StandardCharsets.UTF_8));

        assertFalse(TestHmacV1.verify(queryChanged, proof, SECRET));
        assertFalse(TestHmacV1.verify(bodyChanged, proof, SECRET));
    }
}
```

In the body test, JSON is hashed over its **raw bytes** without parsing JSON. In method tests, mutating only the method ensures any failure directly reflects method binding rather than body or URI changes.

### 5.2. Mutation testing: proving tests detect real bugs

An advanced check is to intentionally modify `canonical` in a **temporary test branch** to drop the method:

```text
Faulty canonical:
HMAC-V1
<RAW_PATH>
<RAW_QUERY>
<KEY_ID>
<TIMESTAMP>
<NONCE>
<BODY_HASH>
```

If both signer and verifier use this faulty version, `changingPostToPutWithoutResigningMustFail` will cease to be reliable or fail its assertion: **the negative test caught the regression**. You can use a mutation-testing framework or a test-only branch to verify this. Never deploy a version that omits the method.

Similarly, you can make the verifier confuse `X-Original-Method` with the actual HTTP method, or coerce all methods to `GET`, to confirm tests catch them. A strong test suite not only passes on valid code, it **fails on deliberate defects matching the threat model**.

## 6. HTTP integration tests: status, filters, and handler side effects

The unit tests above verify the HMAC primitive, yet bypass the HTTP parser, Spring Security filter, route matcher, and handler. A minimal integration test must:

1. Construct a request whose method belongs to a protected route with valid HMAC credentials.
2. For the negative case, sign the request as `POST` yet send the real HTTP request as `PUT` with the same signature; pick a route/policy allowing the request to reach the **HMAC verifier** so it has a chance to reject it.
3. Verify the **exact rejection source**: authentication failure from changed method, not a 405 before the verifier or a 403 from permissions.
4. Confirm the public response carries proper semantics, e.g., `401 Unauthorized` and a `WWW-Authenticate` header matching the API's defined HMAC scheme.
5. Confirm the handler/controller was never called and zero DB updates or business events occurred.
6. Ensure the test nonce was never claimed; when MAC verification fails, do not claim the nonce, preventing DoS via "nonce burning."
7. Also test a positive case signing `PUT` with the **matching method**, still enforcing separate authorization (e.g., missing update permission → 403).

### 6.1. MockMvc (Spring Security Servlet)

Assume a test-specific `HmacSigner` bean (signing per the real contract), `MockMvc`, an `/api/orders/42` endpoint protected by HMAC for both POST and PUT, and a spy service `orderService`. The Java pseudocode below is an **integration test skeleton**; `signForTest` and fixtures must be implemented per app configuration.

```java
// JUnit 5 + Spring MockMvc pseudocode:
// Goal: ACTUAL HTTP method sent is PUT; signature computed for POST.
String rawPath = "/api/orders/42";
String body = "{\"status\":\"ready\"}";
String timestamp = Long.toString(clock.instant().getEpochSecond());
String nonce = freshNonce();

String signature = signer.signForTest(
        "POST", rawPath, "", body.getBytes(UTF_8),
        "partner-a-k3", timestamp, nonce);

mockMvc.perform(put(rawPath)
        .contentType("application/json")
        .content(body)
        .header("X-Key-Id", "partner-a-k3")
        .header("X-Timestamp", timestamp)
        .header("X-Nonce", nonce)
        .header("X-Signature", signature))
    .andExpect(status().isUnauthorized())
    .andExpect(header().exists("WWW-Authenticate"));

// orderService is a spy/mock from the test context.
verify(orderService, never()).updateOrder(any(), any());
```

A key point to verify is that the filter obtains the method from `HttpServletRequest.getMethod()` at verification time—never from `X-HTTP-Method-Override` or an internal DTO decoupled from the real request. Tests must preserve exact body bytes and keep validators/business handlers from rejecting before the filter runs.

In Spring Security Servlet, the custom filter's position relative to `ExceptionTranslationFilter`/`AuthenticationFilter` dictates how `AuthenticationException` turns into 401. If the custom filter catches errors itself, verify it invokes the unified entry point **once** and never accidentally forwards the request when the MAC fails.

### 6.2. WebTestClient (Spring WebFlux)

In WebFlux, the request under authentication is `ServerWebExchange.getRequest()`. If a filter rewrites the method, tests must place the HMAC verifier at the **exact point matching the signing contract** and ensure Reactor Context does not leak across requests.

Pseudocode example:

```java
String timestamp = Long.toString(clock.instant().getEpochSecond());
String nonce = freshNonce();
String body = "{\"status\":\"ready\"}";
String signature = signer.signForTest(
        "POST", "/api/orders/42", "", body.getBytes(UTF_8),
        "partner-a-k3", timestamp, nonce);

webTestClient.put()
    .uri("/api/orders/42")
    .header("X-Key-Id", "partner-a-k3")
    .header("X-Timestamp", timestamp)
    .header("X-Nonce", nonce)
    .header("X-Signature", signature)
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(body)
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader().exists("WWW-Authenticate");
```

For body-signing HMAC, the filter may need to consume the body to compute SHA-256 and then re-provide bytes downstream via a request decorator. Be sure to test both **positive POST/PUT** cases reading the body cleanly and changed-method negative cases never invoking the handler. Never call `block()` or manual `subscribe()` in the filter, never reuse the same mutable `DataBuffer` across multiple subscriptions, and never inadvertently turn oversized-body errors into 401 instead of 413.

### 6.3. Verifying zero side effects

`401` is a necessary assertion, **not sufficient**. If the verifier runs after the handler or writes the error after the response commits, the system could return 401 even though business logic already executed.

Use spies/mocks and DB fixtures:

```text
GIVEN: order 42 has status=READY
WHEN:  sign POST /orders/42 but send PUT /orders/42 with POST signature
THEN:
  response = 401 per contract, with challenge if auth failure
  orderService.updateOrder(...) was not called
  DB/order 42 still has status=READY
  no "order_updated" event emitted
  no AUTHENTICATED principal created from that credential
  internal security event reason=INVALID_MAC (not leaked to client)
```

If the system uses async queues, inspect an isolated test event recorder or outbox. If a proxy can reject requests before reaching the app, tests should observe handlers at each hop to pinpoint exactly where rejection occurs.

## 7. HTTP method override: where "sign POST, handle DELETE" easily happens

Some applications support **method override** so clients send POST while requesting logical PUT/DELETE handling:

- Header `X-HTTP-Method-Override: DELETE` or a similarly configured header name.
- Form field `_method=DELETE`.
- `HiddenHttpMethodFilter` or an equivalent framework mechanism.
- Rewrite rules at a proxy/API gateway changing the method before forwarding to the backend.

This is not always a vulnerability: some systems **intentionally** support overrides. However, if the verifier signs the original method `POST` while the router/controller uses the effective method `DELETE`, HMAC protection no longer binds the executed action.

### 7.1. An anti-override test

```http
POST /api/orders/42 HTTP/1.1
X-Key-Id: partner-a-k3
X-Timestamp: 1795800000
X-Nonce: n-unique-42
X-HTTP-Method-Override: DELETE
X-Signature: <POST signature>
Content-Type: application/json

{"reason":"cancel"}
```

The test must verify it is **never** possible for an HMAC on `POST` to pass and then have the router quietly execute DELETE without the request/claims binding the DELETE action.

Valid solutions:

| Policy | Design approach | What tests must prove |
|---|---|---|
| **Forbid method override** on HMAC APIs | Remove/disable override filters; reject or ignore override headers per policy | Override headers never cause another handler to execute |
| **Sign effective method** | Resolve override **before verification**, sign/verify the exact effective method, and enforce policy on that method | Old POST signature fails if effective method is DELETE |
| **Sign both original and effective methods** | Dedicated canonical contract defining and checking both fields | Override cannot be altered while keeping MAC; both sides agree |
| **Gateway verifies then re-signs** | Gateway verifies original request, decides override per policy, then signs final outbound method | Backend verifies final method; never trusts Internet-supplied override headers |

If the API does not need method override, the simplest and safest option is usually to **disable it** across all hops. Stripping `X-HTTP-Method-Override` alone may not suffice if the framework also checks `_method` in form bodies or query strings; verify actual configuration.

### 7.2. Variants to test

- `X-HTTP-Method-Override: DELETE`, `X-Method-Override: DELETE`, or any custom header actually supported by the gateway/framework.
- Duplicate/mixed-case headers, values with spaces/CRLF, values outside an allowlist, multi-value headers.
- `_method=DELETE` in `application/x-www-form-urlencoded` if the application enables that filter.
- Override executing **before** vs. **after** the Spring Security filter; assert the method at each stage.
- Internet-supplied headers stripped/overwritten when the gateway generates internal metadata.
- `POST` with a JSON body overridden to a method with different semantics; ensure body parsers do not silently alter body bytes.

Never use a client-supplied `X-Original-Method` header as an authentication input. If storing "original method" for auditing, source it from the request/parser or a trusted proxy with spoofing protection, and bind it via MAC if it affects privileges.

## 8. Reverse proxy and gateway: testing at every boundary

Across a gateway, the **method signed by the client** may differ from the **method processed by the backend** due to route rewriting. Clearly choose between two models.

### 8.1. Model A — backend directly verifies client signature

The gateway forwards the request to the backend **without modifying signed fields**. When method is in canonical, the backend builds canonical from the actually received method. Negative test: proxy intentionally rewrites `POST` to `PUT` while preserving the client's POST signature → backend must reject the MAC.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Backend verifier
    C->>G: POST + HMAC(POST)
    G->>B: PUT + HMAC(POST) (simulates faulty rewrite)
    B->>B: Compute HMAC(PUT) from received request
    B-->>G: 401 auth failure
    G-->>C: 401 per public contract
```

Never "recover" `POST` from an unverified `X-Original-Method` just to make a MAC pass for a `PUT` being executed.

### 8.2. Model B — gateway verifies client, transforms, and re-signs

The gateway can verify the client's signature on the **ingress** request, apply permitted routing/transforms, and then sign an **outbound** request with a dedicated gateway–backend key:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant B as Backend verifier
    C->>G: POST + client HMAC(POST)
    G->>G: Verify client on original POST
    G->>G: Policy allows POST -> PUT transform?
    alt Policy allows
        G->>G: Build outbound canonical over PUT
        G->>B: PUT + gateway HMAC(PUT)
        B->>B: Verify PUT method, audience, claims, nonce
        B-->>G: Per business/authorization policy
    else Disallowed
        G-->>C: Reject before forwarding
    end
```

In this setup, the gateway's PUT signature **may be valid** without implying the client ever signed PUT. The gateway is responsible for ensuring the POST → PUT transition conforms to application contract, having authenticated the client and checked applicable policies. The backend must still authorize the final method/resource using the gateway-verified identity/tenant and claims bound inside the internal MAC.

Required tests:

1. Invalid client POST signature → gateway **must not** sign outbound PUT.
2. Authenticated POST, yet POST→PUT mapping is disallowed → gateway rejects.
3. Valid POST and permitted mapping → gateway accurately re-signs PUT; backend accepts internal HMAC if remaining policies pass.
4. After gateway signs PUT, another internal proxy swaps it to DELETE keeping the PUT signature → backend rejects.
5. Never forward Internet-client-declared `X-Verified-*`/`X-Gw-*` headers; claims must derive from verified credentials and be signed into the internal hop canonical.
6. Gateway/backend retain a correlation ID to identify **which hop** rejected; do not pass internal gateway-targeted HMAC challenges verbatim out to clients if semantically inappropriate.

### 8.3. Case-sensitive methods and HTTP parsing

HTTP method tokens are case-sensitive in HTTP semantics. Many HTTP frameworks route standard methods via uppercase enum values. Consequently:

- A request carrying token `post` may be rejected by the parser/router before reaching the verifier.
- Do not treat "`post` equivalent to `POST`" unless the contract explicitly defines normalization and protects it system-wide.
- If the API allows extension methods, do not force uppercase unless the contract stipulates that client, server, and downstream all share that convention.
- At the verification point, extract the method **actually executed downstream**, or sign/verify protected original/effective fields; avoid one layer using lowercase while another uses uppercase.

Direct testing with real clients may require low-level HTTP tooling to send unusual method tokens, since HTTP client SDKs often restrict methods to uppercase enums; never assume a system is safe merely because your test tool cannot emit a malformed request.

## 9. Distinguishing 401, 403, 405, and 400 in tests

Changing the method can trigger rejections in multiple layers before the HMAC verifier runs. HTTP status should reflect the error source and **should not be used as the sole proof** of canonicalization correctness.

| Scenario | Typically appropriate status | What tests must prove |
|---|---|---|
| Method altered **after signing**, request reaches HMAC verifier, MAC mismatch | **401 Unauthorized** per HMAC API | Internal `invalid_mac`, no principal created, handler never runs |
| Method token outside accepted signing contract | 401 or 400 per contract, depending on parse point | No silent normalization / no handler invocation |
| Method unsupported by router/route, rejected before verifier | **405 Method Not Allowed** | Do not treat this result as proof of HMAC binding |
| Syntactically invalid HTTP request line | **400 Bad Request** by parser | Request rejected at HTTP layer |
| Valid MAC for new method, active credential, client lacks permission | **403 Forbidden** or 404 per policy | Authentication passes, authorization fails |
| Revoked key, expired timestamp, or nonce replay | **401 Unauthorized** | Properly classified as credential/freshness, not conflated with changed-method |
| Body exceeds safe size limit | **413 Content Too Large** | Payload cap enforced, handler never runs |
| Redis nonce store / credential store outage | **503/5xx** | Fail-closed, do not mislabel infra outage as bad MAC |

A public 401 for HMAC can return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid."
}
```

`HMAC` in the example is a custom API scheme, not a universal standard supported automatically by all HTTP SDKs. The `401` `WWW-Authenticate` header must match the challenge applicable to the endpoint. Do not publicly expose "Expected method was POST" if the system avoids leaking canonical details or internal security decisions. Different auth failures (bad key, bad MAC, timestamp error, nonce replay) should present consistent public responses while logging granular reasons in privileged test telemetry/logs.

## 10. Timestamp and nonce: avoiding false positives in changed-method tests

Nonce-based anti-replay makes a negative test meaningless if the test already submitted the same proof once **successfully**. For example:

```text
T1: Send POST with POST signature, nonce N1 -> MAC passes, nonce N1 claimed
T2: Send PUT with old POST signature, nonce N1 -> request returns 401

If T2 is rejected because nonce N1 was already used,
the test DOES NOT prove the method is in canonical.
```

Proper approach:

1. Signature unit tests use a static fixture, **without** attaching a replay store.
2. Negative integration tests sign POST with an **unused nonce**; swap to PUT **before the very first transmission**.
3. Use a fixed clock for signer and verifier in tests or synchronize fresh timestamps; prevent expired timestamps from causing every case to return 401.
4. Verify the verifier reports `invalid_mac` prior to nonce claiming; a bad-MAC request must not "burn" a fresh nonce.
5. Test replay separately: send **the same validly signed canonical request** twice → the second fails because the nonce is already claimed.
6. Test key rotation separately: active key passes, revoked key fails despite valid signature, never mixed into changed-method tests.

In multi-instance deployments, anti-replay requires a shared store with atomic operations, such as Redis `SET nonce-key 1 NX EX ttl`. A separate test must send the same valid nonce concurrently to two nodes and confirm at most one claim succeeds. **Never substitute a replay test result for a changed method test**.

### 10.1. Testing permissions when a new method is validly signed

An independent scenario:

```text
Client has scope orders:read but not orders:delete.
  GET /api/orders/42 validly signed GET -> Auth passes, GET may be allowed.
  DELETE /api/orders/42 validly signed DELETE + fresh nonce -> Auth passes,
                                                             Authorization 403.
```

If DELETE has a valid MAC, a `401` here indicates a misconfigured filter or invalid credential rather than the desired authorization outcome. Tests must verify the principal was established before authorization checked scope/tenant/resource.

## 11. Test vectors for multi-language client SDKs

Changed-method tests are most valuable when signer and verifier are implemented **independently** across multiple languages/SDKs. If both share a single buggy canonicalizer library, both might omit the method and still pass every positive test.

### 11.1. Test vector structure

```json
{
  "contractVersion": "HMAC-V1",
  "keyId": "partner-a-k3",
  "secretEncoding": "base64url",
  "secret": "<TEST_ONLY_SECRET_BASE64URL>",
  "method": "POST",
  "rawPath": "/api/orders/42",
  "rawQuery": "mode=standard",
  "timestampSeconds": "1795800000",
  "nonce": "nonce-vector-01",
  "bodyEncoding": "utf8",
  "bodyText": "{\"status\":\"ready\"}",
  "expectedCanonical": "<CANONICAL_STRING_WITH_POST>",
  "expectedSignature": "<EXPECTED_TEST_SIGNATURE>",
  "mutations": [
    {
      "field": "method",
      "original": "POST",
      "changed": "PUT",
      "reuseOriginalSignature": true,
      "expectedMacResult": "FAIL"
    },
    {
      "field": "method",
      "original": "POST",
      "changed": "DELETE",
      "reuseOriginalSignature": true,
      "expectedMacResult": "FAIL"
    }
  ]
}
```

This is an **illustrative schema with placeholders**, not precomputed vectors; for CI use, fill in a real test secret and expected canonical/signature produced by an independent reference implementation, then review. Never pull production secrets into test vectors or commit them to the repository.

Vectors should include:

- Empty body, UTF-8 JSON, binary bytes, and payloads with whitespace/newlines.
- Raw queries with varying parameter orders, percent-encoding, and empty values.
- Method pairs `GET/HEAD`, `POST/PUT`, `PATCH/DELETE`.
- Header whitespace/casing and signed fields if the contract includes signed headers.
- Bad Base64URL signatures / missing padding per contract, altered MAC bytes.
- Both **original positive** and **changed-method negative** cases; do not merely eyeball two canonical strings.

### 11.2. Do not hardcode "expected signatures" auto-generated by the code under test

If a unit test invokes the same buggy function to generate `expectedSignature` and `actualSignature`, both will be identically wrong. Maintain vectors computed by an independent implementation or manually reviewed against the fixed contract, and treat them as the source of truth. For changed-method negatives, re-verify against the **actual method** while preserving the original vector's signature.

A strong approach is **property-based testing**:

```text
For each allowed method M1:
  For each allowed method M2 != M1:
    sig1 = sign(M1, path, query, keyId, ts, nonce, body)
    assert verify(M2, path, query, keyId, ts, nonce, body, sig1) == false
```

Running over all pairs $(M_1, M_2)$ guarantees no pair of methods collides in the canonicalizer.

## 12. Gateway, proxy, HTTP/2, and connection pooling

| Edge scenario | Risk | What to inspect | Expected outcome |
|---|---|---|---|
| Gateway rewrites `POST` → `PUT` | Client signed POST, backend executes PUT | Verifier method + effective method | Reject unless gateway re-signs per policy |
| Gateway routes `/public` → `/internal` keeping method | Path mismatch masks method test | Positive control via same route | Positive passes; changed method fails |
| HTTP/2 `:method` pseudo-header | Translation between H2 and H1.1 | Actual method seen by verifier | Preserves exact token, rejects tampering |
| `X-HTTP-Method-Override` header | Router dispatches DELETE while verifier sees POST | Framework override filter order | Disabled or signed effective method |
| Form `_method` method override | Filter transforms request into another method | Servlet filter order | Does not bypass verifier |
| `GET` ↔ `HEAD` | Different response body, route might auto-handle HEAD | HTTP router/verifier | Method still signed accurately |
| CORS `OPTIONS` preflight | Request may omit HMAC | CORS/security chain | Per preflight policy, leaks no protected routes |
| Lowercase `post` | Case-sensitive method token | HTTP parser/verifier | Never silently normalized |
| Gateway request retry | New attempt might alter method/nonce | Outbound signer | Each attempt signs actual method and fresh nonce |
| Revoked key on keep-alive connection | Credential state changes | Verifier | New request cannot pass despite valid MAC |
| Two clients sharing HTTP/2 connection | Principal changes per stream | Request context | Never cache auth decision per connection |

### 12.1. Proxy tests must hit the exact "method mutation point"

If the test client sends PUT itself while the signer signed POST, the test only proves the verifier sees PUT. To test **proxy rewrites**, you must:

1. Have the client genuinely send POST + POST signature to the proxy.
2. Configure the test proxy to rewrite POST → PUT between the two observation points **without changing the signature**.
3. Confirm the backend receives PUT and the POST signature (correlating digests/IDs in the test environment).
4. Confirm the backend rejects at verification, with zero handler execution.
5. Repeat with a re-signing gateway to confirm behavior follows published policy.

Log a correlation ID and **controlled internal telemetry** capturing actual method, route template, contract version, hop, and bounded reason code. Never log raw MACs, expected signatures, or secrets for diagnostics. If displaying raw request-targets in a test environment, redact personal data and keep sensitive tracing disabled in production.

## 13. Implementation bugs that changed-method tests must catch

### 13.1. Signer omits method from canonical

```text
canonical = path + "\n" + query + "\n" + bodyHash
```

Changing the method while keeping path/query/body leaves the MAC unchanged. Tests N1/N2 must fail and clearly point out: **method is unprotected**.

### 13.2. Verifier hardcodes the method

```java
// WRONG: verifier always computes MAC as GET regardless of actual HTTP request.
String canonical = canonicalize("GET", rawPath, rawQuery, body);
```

A client could sign GET and send DELETE to another endpoint if other checks align. Tests must exercise the transport/effective method per contract.

### 13.3. Trusting a method from an unsigned header

```java
// WRONG: untrusted input decides which method gets verified.
String methodToVerify = request.getHeader("X-Original-Method");
```

An attacker can send `DELETE` while setting the header to `GET`. If the app executes DELETE while the verifier verifies a GET signature, the check fails to protect the final action.

### 13.4. Verifying before a filter silently swaps the method

```text
HMAC filter signs over POST -> passes
HiddenHttpMethodFilter swaps to DELETE
Controller executes DELETE
```

When overrides are needed, the contract must sign the effective method or guarantee overrides execute **before** verification, and authorization checks the final method. Seeing verify succeed alone is never enough.

### 13.5. Tests always receive 405 and mistakenly assume method protection

Suppose a route declares only `POST /orders`. A test signs POST and sends PUT; the server returns 405 before the HMAC filter runs. That test **failed to evaluate MAC binding**. Use a test route supporting both POST and PUT or test the HMAC verifier independently of routing, plus dedicated routing tests.

### 13.6. Nonce from positive test invalidates negative test

A previously submitted proof whose nonce was claimed is resent after changing the method; the server returns 401 due to replay. Fix by using a fresh nonce and sending **only the mutated request** in the negative test; inspect internal reasons/test spies to confirm MAC actually failed.

### 13.7. Asserting only the response status

A controller might execute first and have its response overwritten to 401 by a buggy filter/gateway. Tests must assert **handler not invoked**, unchanged data, and zero emitted business events.

### 13.8. HTTP client changes method during retry/redirect

Some HTTP clients follow redirect semantics that turn POST into GET on certain status codes; tests must confirm **the actual transmitted request is signed**. If the signer signs before the client redirects/rewrites, signatures mismatch at the destination. Safe policy binds the signer to each outbound attempt/final request-target and never forwards signatures across origins on redirects.

## 14. Acceptance test matrix and evidence

A complete suite should report clear outcomes at every layer:

| Layer | Mandatory test | Passing evidence |
|---|---|---|
| Canonicalizer | Change each method, hold other fields fixed | Canonical string differs strictly on method line |
| Crypto verifier | Keep M1 signature, verify against M2 | MAC fails; no bypass |
| Positive signer | Sign fresh M2, verify on M2 | MAC passes when method allowed by contract |
| Credential | Active/revoked key, wrong key ID | Never passes with inactive credential |
| Freshness | Timestamp, separate nonce, replay | Never uses replay failure as method proof |
| Spring Security | Auth failure/entry point, request context | Generic 401; handler never runs on bad MAC |
| Authorization | Validly signed new method lacking permission | 403/404 per policy, distinct from auth failure |
| Proxy | Rewrite before/after signing point | Fails or re-signs per exact trust model |
| Method override | Header/form/rewrite | Never executes a method different from protected method |
| HTTP parser | Case-sensitive method, invalid method, HEAD/OPTIONS | No silent normalization/bypass |
| Observability | Internal reason, request ID/hop | Leaks no secret, MAC, or raw body |
| CI regression | Unit + integration + E2E + mutation | Fails when method is removed from canonical |

### 14.1. Verifiable pass criteria

Example specification:

```text
Given:
  - Active HMAC credential belonging to client C
  - Fixed canonical contract HMAC-V1 including HTTP method
  - Exact raw path/query/body, valid timestamp, unused nonce
  - Signature signed for POST

When:
  - HTTP verifier receives the same request with actual method=PUT
  - Signature, keyId, timestamp, nonce, raw path/query/body unchanged

Then:
  - Verifier builds canonical with PUT and MAC mismatches
  - Request does not become an authenticated principal
  - HTTP auth failure per contract, typically 401
  - Zero handler/DB update/business event execution
  - Nonce not claimed for invalid-MAC request
  - Internal reason confirms invalid_mac;
    public response leaks no expected MAC/method/secret
```

Paired positive control:

```text
Given:
  - Same request target/body and active credential
  - Client validly signs PUT with a fresh valid timestamp/nonce

When:
  - Verifier receives PUT + PUT signature

Then:
  - MAC passes
  - Nonce claim succeeds if unused
  - Principal created from trusted registry
  - Authorization for PUT decides whether execution proceeds
```

Without a positive control, negative tests can pass even when the verifier rejects everything. Without a negative control, positive tests can pass even when the verifier ignores the method. **Both directions must run together**.

## 15. Practice exercise

Assume a system with Spring Cloud Gateway and a Spring WebFlux backend. Clients call `/api/orders/{id}` using HMAC-SHA256; the canonical request includes method, raw URI, key ID, timestamp, nonce, and body SHA-256. The gateway has two test modes:

- **Pass-through:** backend directly verifies client HMAC; gateway leaves signed fields untouched.
- **Re-sign:** gateway verifies client HMAC at ingress, may rewrite route/method per policy, and re-signs outbound with a dedicated gateway–backend secret.

Perform the following steps:

1. **Create independent test vectors** for `POST /api/orders/42?mode=standard`, JSON body `{"status":"ready"}`, a 32-byte test key, and fixed timestamp/nonce. Record expected canonical string and test signature.
2. **Unit test changed method:** hold everything else constant, swap POST → PUT, POST → DELETE, GET → HEAD, PATCH → PUT; all must fail MAC. A newly re-signed PUT must pass MAC.
3. **Framework tests:** use MockMvc/WebTestClient and a handler spy to verify changed-method auth failures create no principal and modify no orders; avoid receiving 405 before the verifier runs.
4. **Override tests:** send POST with `X-HTTP-Method-Override: DELETE` and `_method=DELETE` with corresponding filters toggled on/off; confirm no execution path lets a POST signature protect a DELETE action.
5. **Proxy tests:** in pass-through mode, rewrite POST→PUT after client signing and verify backend rejection. In re-sign mode, the gateway only re-signs PUT if transform policy permits; backend verifies the PUT signature, audience, and gateway-verified claims.
6. **Freshness tests:** fix the clock; use an unused nonce for negative tests. Then try replaying the validly signed request; confirm replay fails due to nonce, separate from changed-method.
7. **Authorization tests:** a client with read-only scope validly signs DELETE with its secret and a fresh nonce; verify authentication passes and authorization returns 403 without deleting data.
8. **Regression test:** temporarily remove method from the test-only canonicalizer, run the suite, and confirm negative tests catch it.
9. **Reporting checks:** record assertions in CI results for actual method at ingress/backend, authentication decision, HTTP status, handler invocations, and body checksum; never log production secrets or expected MACs.

### Self-assessment questions

1. Why must a GET signature never verify successfully when the actual HTTP request is DELETE?
2. Why does HTTP 405 fail to prove the method is included in the HMAC canonical request?
3. If you re-sign PUT with the same secret and a nonce already used in an earlier POST, what condition can still cause a 401?
4. Why does a changed-method test need an unused nonce instead of resending a positive fixture that already passed the verifier?
5. Are HTTP method tokens case-sensitive, and why can auto-uppercasing in the verifier violate the contract?
6. How does `X-HTTP-Method-Override` differ from the actual method, and at which boundary must it be tested?
7. When a gateway intentionally rewrites POST to PUT and re-signs, why does backend MAC success not prove the client signed PUT?
8. When must a freshly signed valid DELETE request receive 403 rather than 401?
9. Why can unit tests sharing a single signer/verifier miss an omitted-method bug?
10. Why assert zero handler invocations and unchanged DB state instead of asserting only status 401?

**Expected outcome:** learners build an independent, reproducible **Changed method test** suite strong enough to catch every out-of-contract "sign method A, process method B" flaw. The suite proves the method is protected in canonical HMAC, verifies the verifier reads the actual/effective method at the proper boundary, handles proxies/method overrides safely, and never confuses authentication failure with routing, replay, or authorization.
