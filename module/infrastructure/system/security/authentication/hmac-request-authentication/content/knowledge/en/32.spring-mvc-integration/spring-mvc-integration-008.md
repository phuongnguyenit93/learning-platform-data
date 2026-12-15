# `MockMvc` Testing for HMAC HTTP Request Authentication in Spring MVC

## 1. Problem and Target Outcomes

In machine-to-machine systems, clients send HTTP requests accompanied by an HMAC signature computed from a shared secret and a **canonical request** defined by the signing contract. The contract may include HTTP method, URI, query, selected headers, and body or body digest. The server must verify the signature, timestamp freshness, replay-preventing nonce, and key status during key rotation before establishing the client identity and authorizing business operations.

If you only unit-test `hmacSha256()`, you still do not know whether the filter actually blocks invalid requests, whether `SecurityContext` is populated properly, or whether the controller still receives the body after the filter reads it for signing. **`MockMvc` testing** in the **Spring MVC integration** chapter verifies the interaction across simulated HTTP requests, servlet filters, Spring Security, and controllers without running a real HTTP server.

Lesson objectives:

- Distinguish standalone verifier tests, `MockMvc` integration tests, and end-to-end tests through a real proxy/gateway.
- Configure `MockMvc` so `SecurityFilterChain` and the HMAC filter are genuinely active.
- Build signed requests using a test signer with explicit canonicalization, seeded keys/policies, and a fixed clock for deterministic results.
- Test `200/201`, `401`, `403`, payload tampering, nonce replay, key rotation, and cross-tenant access.
- Avoid false-positive test results caused by mock users, disabled security filters, or reusing buggy canonicalization logic.

This lesson ties directly to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: a request with a **valid HMAC signature** can still be **rejected by authorization** for lacking an authority or attempting to read another tenant's data.

## 2. What Can `MockMvc` Verify?

`MockMvc` simulates Spring MVC request handling inside the test process. It lets you send methods, paths, queries, headers, and bodies, and assert response statuses, headers, JSON payloads, handlers, or service side effects.

With proper Spring Security configuration, a request in `MockMvc` traverses:

```mermaid
flowchart TD
    T["JUnit + MockMvc.perform(request)"] --> S["Spring Security FilterChainProxy"]
    S --> F["Custom HMAC filter"]
    F --> P["AuthenticationManager / AuthenticationProvider"]
    P --> V{"Canonical request, signature,\ntimestamp, nonce, key valid?"}
    V -- "No" --> U["401 Unauthorized\nNever reaches controller"]
    V -- "Yes" --> A["Authenticated principal + authorities"]
    A --> Z{"Sufficient authority?"}
    Z -- "No" --> D["403 Forbidden"]
    Z -- "Yes" --> M["DispatcherServlet / Controller"]
    M --> B{"Valid tenant and resource state?"}
    B -- "No" --> N["403/404 per policy"]
    B -- "Yes" --> O["Response + business effects"]
```

This is **in-memory integration testing**. `MockMvc` alone does not prove TLS, load balancers, network transport, proxy rewrites, web-server size limits, or real gateway configurations are working properly.

| Test level | Primary target | What you gain | Limitations |
| --- | --- | --- | --- |
| Unit test `HmacVerifier` | Canonicalization, HMAC, timestamp, nonce | Pinpoints cryptographic and input bugs | Does not prove filter/authorization are wired into MVC |
| `MockMvc` + real security filters | HTTP, filter, provider, controller, `401/403` errors | Fast integration checks with isolated test data | Does not traverse real network or gateway |
| `@WebMvcTest` + selective security config | MVC slice and explicitly imported filters | Tests one controller with mocked dependencies | Easy to omit beans/filters or mock out the verifier itself |
| Embedded server + HTTP client | Real servlet container, sessions/dispatchers | Closer to production execution path | May still omit the reverse proxy |
| E2E through gateway | Post-proxy path/header/body, TLS, and routing | Catches byte mutations or external routing rules | Slow and requires a deployed environment |

Accordingly, the practice exercises favor **`@SpringBootTest` + `@AutoConfigureMockMvc` + real filters** to ensure HMAC and authorization rules run together.

## 3. Signing Contract Must Be Fixed Before Writing Tests

Suppose the integration API uses four headers:

```http
X-Key-Id: reporting-v1
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: req-001
X-Signature: <base64-hmac-sha256>
```

To keep this lesson's examples consistent, the canonical request convention **for this example only** consists of six UTF-8 lines joined by LF (`\n`), **with no trailing newline**:

```text
UPPERCASE_HTTP_METHOD
RAW_PATH_AND_QUERY
KEY_ID
TIMESTAMP_ISO_8601
NONCE
LOWERCASE_SHA256_HEX_OF_RAW_BODY
```

Example for a bodyless GET:

```text
GET
/integrations/orders/O-17?view=summary
reporting-v1
2026-11-28T03:15:00Z
req-001
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

The final line is the SHA-256 of an empty byte array. Signature = `Base64(HMAC-SHA256(sharedSecret, UTF8(canonicalRequest)))`.

Details that must be specified in real systems:

- Which representation `RAW_PATH_AND_QUERY` uses on both the signing client and server; percent-encoding, Unicode characters, `?` handling, duplicate query keys, and parameter order must be agreed upon.
- Never auto-sort queries, decode and re-encode, or re-serialize JSON unless allowed by the contract. Many authentication bugs arise because the two sides sign **different bytes**.
- Key ID, timestamp, and nonce are **inside the signed data**; do not merely read and validate them outside the signature.
- If `Content-Type`, `Host`, or other headers affect request semantics, consider covering them in the signing contract. The simplified example here does not sign those headers.
- The body digest is computed over **the exact bytes protected by the contract**, not from a re-serialized Jackson object.
- `X-Key-Id` remains untrusted input until the verifier resolves the matching key and validates the MAC.

**Test signer note:** the test signer must independently implement the signing contract. If tests call the server's own buggy canonicalization helper to sign requests, both can share the exact same bug while tests stay green. Add static or cross-language verified test vectors for critical cases.

## 4. Preparing Spring Boot Configuration and Test Fixtures

Use `@SpringBootTest` with `@AutoConfigureMockMvc(addFilters = true)` to boot the application and instruct `MockMvc` to run registered servlet filters, including Spring Security:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
@ActiveProfiles("test")
@Import(HmacTestClockConfiguration.class)
class HmacMvcIntegrationTest {
    @Autowired MockMvc mockMvc;
    @Autowired HmacTestFixtures fixtures;

    @BeforeEach
    void resetData() {
        fixtures.resetAndSeed();
    }

    // @Test methods are shown in the following sections.
}
```

`HmacTestFixtures` is a project-defined test helper that seeds and resets the key registry, client permissions, orders, and nonce store in tests. It is not a built-in Spring Boot API. With JPA/Redis, use a test-only database or namespace; never wipe production data. For parallel test execution, isolate nonce-store namespaces per test to prevent cross-test interference.

Pick a clear fixture dataset:

| Test key | Test secret, fixture use only | Client and tenant from registry | Permissions |
| --- | --- | --- | --- |
| `reporting-v1` | `test-secret-reporting-v1` | `partner-reporting` / `tenant-a` | `ORDER_READ` |
| `fulfillment-v1` | `test-secret-fulfillment-v1` | `partner-fulfillment` / `tenant-b` | `ORDER_READ`, `ORDER_CREATE` |
| `retired-v0` | `test-secret-retired-v0` | Revoked key | Must not authenticate |

Suppose the fixture pre-seeds order `O-17` under `tenant-a` and the controller exposes:

- `GET /integrations/orders/{id}`: `ORDER_READ`, returns `200` if the order exists in the principal's tenant.
- `POST /integrations/orders`: `ORDER_CREATE`, returns `201` if the body is valid and creates the order.

Key/secret names in the table are fake test data only; never use real secrets or commit production signatures/secrets into snapshots or logs.

### 4.1. Fixing the `Clock` in both verifier and tests

Timestamp validity depends on the server clock. For deterministic tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
class HmacTestClockConfiguration {
    static final Instant NOW =
            Instant.parse("2026-11-28T03:15:00Z");

    @Bean
    @Primary
    Clock hmacTestClock() {
        return Clock.fixed(NOW, ZoneOffset.UTC);
    }
}
```

Production verifiers should read time from an injected `Clock` rather than calling `Instant.now()` directly everywhere. If tests fix only the signer's clock while the verifier uses the system clock, tests will fail as wall-clock time advances.

For a ±5-minute acceptance window, test both boundaries and timestamps just outside the boundaries. Avoid hardcoding fixed request timestamps in tests that run against an uncontrolled real clock.

## 5. Test Signer Building HMAC from HTTP Evidence

The helper below creates signatures following the six-line contract in section 3. In real systems, add independent reference vectors to detect canonicalization bugs.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacTestSigner {
    private HmacTestSigner() {}

    static String sign(
            String secret,
            String method,
            String rawPathAndQuery,
            String keyId,
            String timestamp,
            String nonce,
            byte[] body) throws GeneralSecurityException {

        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
                .digest(body);
        String bodyHashHex = HexFormat.of().formatHex(bodyHash);

        String canonical = String.join("\n",
                method,
                rawPathAndQuery,
                keyId,
                timestamp,
                nonce,
                bodyHashHex);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
                secret.getBytes(StandardCharsets.UTF_8),
                "HmacSHA256"));

        byte[] signature = mac.doFinal(
                canonical.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(signature);
    }
}
```

In this helper, `method` must be uppercase; `rawPathAndQuery` is the agreed request-target, such as `/integrations/orders/O-17`. This function does not auto-normalize paths or queries. Tests must pass the exact bytes carried by the HTTP request.

On the verifier side, MAC comparison must operate on bytes using a timing-safe comparison such as `MessageDigest.isEqual(expected, actual)` after decoding the signature format, along with length/format checks. Never use `String.equals` to compare signatures in authentication code.

### 5.1. Building a signed `MockMvc` request

The helper below accepts a builder so it works for both GET and POST:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

static MockHttpServletRequestBuilder signedRequest(
        MockHttpServletRequestBuilder builder,
        String method,
        String rawPathAndQuery,
        String keyId,
        String secret,
        String timestamp,
        String nonce,
        byte[] body) throws GeneralSecurityException {

    String signature = HmacTestSigner.sign(
            secret, method, rawPathAndQuery,
            keyId, timestamp, nonce, body);

    return builder
            .header("X-Key-Id", keyId)
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .content(body);
}
```

The tests below assume `signedRequest(...)` is a static helper in the test class or statically imported. Reuse the exact same body byte array for signing and sending, including for JSON. When requests have query strings, the builder and `rawPathAndQuery` must represent **the exact same wire query**; adding query parameters after signing breaks the signature.

## 6. Testing Success and Distinguishing 401 from 403

### 6.1. Client has read permission and signs properly

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

private static final String NOW = "2026-11-28T03:15:00Z";

@Test
void signedReaderCanReadOwnTenantOrder() throws Exception {
    mockMvc.perform(signedRequest(
            get("/integrations/orders/O-17"),
            "GET",
            "/integrations/orders/O-17",
            "reporting-v1",
            "test-secret-reporting-v1",
            NOW,
            "nonce-read-001",
            new byte[0]))
        .andExpect(status().isOk());
}
```

This tests the **entire authentication path** if the fixture and context run the real verifier/provider. The test passes when the signature, key, and nonce are valid, the client has `ORDER_READ`, and order `O-17` belongs to `tenant-a`.

To verify business results, add JSON assertions (e.g., `jsonPath("$.id").value("O-17")`) and confirm the returned tenant matches the fixture data.

### 6.2. Valid signature without permission must return 403

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.http.MediaType.APPLICATION_JSON;

@Test
void signedReaderCannotCreateOrder() throws Exception {
    byte[] body = """
            {"orderId":"O-90","amount":125000}
            """.getBytes(StandardCharsets.UTF_8);

    mockMvc.perform(signedRequest(
            post("/integrations/orders")
                    .contentType(APPLICATION_JSON),
            "POST",
            "/integrations/orders",
            "reporting-v1",
            "test-secret-reporting-v1",
            NOW,
            "nonce-write-denied-001",
            body))
        .andExpect(status().isForbidden());
}
```

This proves two distinct steps: HMAC authentication succeeded, yet `partner-reporting`'s `Authentication` lacks `ORDER_CREATE`. In addition to status `403`, assert that the order count in the fixture did not increase and the order-creation service was not called.

### 6.3. Invalid signature must return 401

```java
@Test
void invalidSignatureIsUnauthorized() throws Exception {
    mockMvc.perform(get("/integrations/orders/O-17")
            .header("X-Key-Id", "reporting-v1")
            .header("X-Timestamp", NOW)
            .header("X-Nonce", "nonce-bad-signature")
            .header("X-Signature", "not-a-valid-signature"))
        .andExpect(status().isUnauthorized());
}
```

For an HMAC-only API, missing signatures, invalid signatures, expired keys, or replays should normally be handled as authentication failures via `AuthenticationEntryPoint`. Do not return `403` for all failure types, as that blurs authentication and authorization.

**Do not use `.with(user("partner-reporting"))` in the three tests above.** It injects a pre-authenticated security principal for authorization testing, which can pass or bypass the real HMAC authentication flow. `@WithMockUser` and `SecurityMockMvcRequestPostProcessors.authentication(...)` suit isolated controller/method authorization tests, but do not prove signatures were verified.

## 7. Testing Request Tampering After Signing

For HMAC, a critical bug occurs when the server verifies the signature over one set of bytes while executing business logic on a different set.

### 7.1. Tampered body

```java
@Test
void modifiedBodyAfterSigningIsUnauthorized() throws Exception {
    String signedJson = """
            {"orderId":"O-90","amount":125000}
            """;
    String sentJson = """
            {"orderId":"O-90","amount":999999}
            """;

    byte[] original = signedJson.getBytes(StandardCharsets.UTF_8);
    String signature = HmacTestSigner.sign(
            "test-secret-fulfillment-v1", "POST",
            "/integrations/orders", "fulfillment-v1",
            NOW, "nonce-tampered-body", original);

    mockMvc.perform(post("/integrations/orders")
            .contentType(APPLICATION_JSON)
            .header("X-Key-Id", "fulfillment-v1")
            .header("X-Timestamp", NOW)
            .header("X-Nonce", "nonce-tampered-body")
            .header("X-Signature", signature)
            .content(sentJson.getBytes(StandardCharsets.UTF_8)))
        .andExpect(status().isUnauthorized());
}
```

The test must assert that business logic **creates no order**. If an order is still created, the server likely omitted the body digest when building the canonical request or the controller received a different body than the verifier checked.

### 7.2. Tampered method, path, query, or signed headers

A similar group of tests should sign `GET /integrations/orders/O-17` but send to `GET /integrations/orders/O-18`; sign `GET` but send `POST`; sign `?view=summary` but send `?view=full`. Whenever these fields are covered by the contract, modified requests must return `401`.

Conversely, modifying a header **outside the signed scope** will not necessarily break the MAC. For example, the sample contract does not sign `Content-Type`: tests should not expect changing `Content-Type` to always produce `401`. If the application relies on that header to interpret the body or drive business decisions, update the signing contract to cover it.

Include a canonicalization test suite covering percent-encoding, Unicode, `+` signs, duplicate query keys, trailing `/` slashes, mixed-case header names, multi-valued headers, and empty bodies. Use **verified test vectors** so client and server do not share the same normalization bug.

## 8. Testing Timestamp, Nonce, and Anti-Replay

`OncePerRequestFilter` only prevents duplicate filter execution within a single servlet dispatch by design; it **does not block two separate HTTP requests** sent with the same HMAC. Replay protection must live in the verifier or an equivalent component.

### 8.1. Replaying the same signature and nonce

```java
@Test
void sameSignedRequestCannotBeReplayed() throws Exception {
    String nonce = "nonce-replay-001";

    mockMvc.perform(signedRequest(
            get("/integrations/orders/O-17"),
            "GET", "/integrations/orders/O-17",
            "reporting-v1", "test-secret-reporting-v1",
            NOW, nonce, new byte[0]))
        .andExpect(status().isOk());

    // Build a new request to simulate a second HTTP call.
    mockMvc.perform(signedRequest(
            get("/integrations/orders/O-17"),
            "GET", "/integrations/orders/O-17",
            "reporting-v1", "test-secret-reporting-v1",
            NOW, nonce, new byte[0]))
        .andExpect(status().isUnauthorized());
}
```

For mutating operations, assert the second call does not invoke the service or create extra records. Avoid only checking that the nonce exists in a mock store; the test should prove the second HTTP request is actually blocked.

### 8.2. Clock skew

Assuming a ±5-minute window relative to `HmacTestClockConfiguration.NOW`, generate a valid signature with an out-of-window timestamp such as `2026-11-28T03:08:00Z` and assert `401`. Test far-future timestamps similarly per policy.

Verify both window boundaries (the `exact boundary` and one instant just outside) according to the application's comparison operator. Do not hardcode boundary results if the contract has not specified `<=` vs `<`.

### 8.3. Race conditions using the same nonce

If the verifier runs across multiple instances, check-then-set ("read if nonce exists, then write") is unsafe. Two concurrent requests can both slip through. The nonce store must use an **atomic insert-if-absent** operation with a TTL covering the valid time window, such as semantics equivalent to Redis `SET NX EX`.

`MockMvc` can run in a concurrency integration test, though single-threaded tests do not prove atomicity across nodes. Against a real anti-replay backend, launch two concurrent tasks signing the same `nonce` starting at nearly the same instant, and assert that **at most one** request succeeds. Carefully scope nonce keys by client/key and time to avoid false positives when two distinct clients legitimately pick the same nonce string.

## 9. Testing Authorization, Principal, and Tenant Isolation

An HMAC can be valid while the client is still unauthorized to call the endpoint. Permission policies must come from a trusted server data store **after** key verification—never from client-sent `X-Role`, `X-Permissions`, or body fields.

| Scenario | Primary outcome | Extra checks |
| --- | --- | --- |
| `partner-reporting` signs GET with `ORDER_READ` | `200` if order belongs to `tenant-a` | Response returns right order and tenant |
| `partner-reporting` signs POST without `ORDER_CREATE` | `403` | Service creates no order |
| `partner-fulfillment` signs POST with `ORDER_CREATE` | `201` if body valid | Record created under `tenant-b` |
| `tenant-a` client reads order ID belonging to `tenant-b` | `403` or `404` per policy | No content from the other tenant leaked |
| Client signs validly, adds `X-Role: ADMIN` | Permissions unchanged | Self-declared header never used as authority |
| Client has authority but is disabled in registry | `401` or auth failure per policy | Never reaches controller |

Example test preventing a `tenant-a` client from reading a `tenant-b` order:

```java
@Test
void signedClientCannotReadAnotherTenantOrder() throws Exception {
    // Fixture: O-22 belongs to tenant-b, reporting-v1 belongs to tenant-a.
    mockMvc.perform(signedRequest(
            get("/integrations/orders/O-22"),
            "GET", "/integrations/orders/O-22",
            "reporting-v1", "test-secret-reporting-v1",
            NOW, "nonce-cross-tenant-001", new byte[0]))
        .andExpect(status().isNotFound()); // If policy hides resource existence.
}
```

`404` in this example makes sense if the service queries by `(orderId, principal's tenantId)` and returns "not found." If the application defines `403` for cross-tenant access, adjust the assertion to match the published policy; what stays invariant is never returning tenant B's data.

At the `SecurityContext` layer, assert that `Authentication.getPrincipal()` holds the `clientId`/`tenantId` from the registry and `getAuthorities()` matches the policy. Avoid injecting principals with `@WithMockUser` in this test suite, as doing so defeats testing HMAC.

## 10. Key Rotation, Key Revocation, and Point-in-Time Configuration

Key rotation commonly allows an overlap period between old and new keys before retiring the old key. `MockMvc` tests should verify behavior based on registry state rather than key names.

A fixture plan:

1. Seed `fulfillment-v1` and `fulfillment-v2` both mapped to `partner-fulfillment` / `tenant-b`, both active during the overlap window.
2. Sign using each respective secret; send two valid requests with **different nonces**, asserting both authenticate with the same client permissions.
3. Revoke `fulfillment-v1` in the test registry and invalidate any key cache. Send a new request signed with `v1`, asserting `401`.
4. Send a new request with `v2`, asserting it still succeeds under current policy.
5. Update server policy to remove `ORDER_CREATE`, send a validly signed `POST` with `v2`, and assert `403` once policy/cache updates take effect.

If a revoked key still passes HMAC in tests, inspect key caches, registry bean lifecycles, or stale configuration inside the verifier. If permissions persist after revocation, check authority caches and token construction; **key rotation must never automatically grant extra permissions**.

In systems with distributed caches, in-process tests do not verify that every node received invalidation messages. Add separate integration tests in a production-like environment or E2E tests when immediate revocation is required.

## 11. Ensuring the Filter Runs Properly and the Controller Receives the Exact Body

### 11.1. Verifying the filter is truly in the chain

`@AutoConfigureMockMvc(addFilters = true)` registers filters with `MockMvc`, yet you must confirm the configuration protects the right endpoints. A sanity test:

```java
@Test
void unsignedProtectedRequestIsUnauthorized() throws Exception {
    mockMvc.perform(get("/integrations/orders/O-17"))
        .andExpect(status().isUnauthorized());
}
```

If this test returns `200`, the filter may not be registered, `securityMatcher` failed to match, or the endpoint was accidentally marked `permitAll`. If it returns `403`, inspect the entry point and active authentication mechanism; missing authentication proof in an HMAC-only API is normally handled as `401`.

If the filter is a Spring Boot bean **and** added via `http.addFilterBefore(...)`, verify it is not registered twice—once in the servlet container and once in `SecurityFilterChain`. You can use `FilterRegistrationBean` with `setEnabled(false)` when the bean should run only inside Spring Security. A single HTTP status test rarely catches double registration because `OncePerRequestFilter` sets its marker; add instrumentation or assert provider invocation counts.

### 11.2. Body read by the verifier and re-read by the controller

If a custom filter reads the body to compute SHA-256, the Servlet stream may be exhausted; `@RequestBody` in the controller then sees an empty body. Validly signed POST tests must verify **simultaneously**:

- The signature is computed over the exact sent JSON byte array.
- The controller receives the exact Jackson object parsed from that body and the service stores the expected values.
- Modifying the body after signing yields `401`; the controller never runs.
- Requests exceeding the size limit are rejected (typically `413 Payload Too Large`).

Spring Web's `ContentCachingRequestWrapper` only caches bytes already read; it does not automatically ensure the controller can re-read the stream after a filter drains it. If the parser reads the body before the controller, use a replayable wrapper or proper stream design and verify with real integration tests.

### 11.3. `SecurityContext` is cleared after the request

In tests, instrument the provider, service, or filter to observe principal and authorities during processing. Afterward, no prior client's `Authentication` should remain on reused request threads. Spring Security manages `SecurityContextHolder` lifecycles, and custom filters must likewise avoid leaking context across threads.

For async requests, `SecurityContext` does not automatically appear on arbitrary threads. Use proper context propagation mechanisms (such as Spring Security's wrappers/executors) or pass the verified identity explicitly.

## 12. `@WebMvcTest`, `standaloneSetup`, and False-Positive Traps

`@WebMvcTest(OrderController.class)` loads only the MVC slice. To test the HMAC filter itself, explicitly import the filter, security chain, provider, and required dependencies into the test context via `@Import` or equivalent configuration. If you mock `HmacVerifier` to always return a verified client, the test verifies only **filter/provider/authorization wiring**, not cryptography.

When building `MockMvc` manually:

```java
MockMvc mvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` is `SecurityMockMvcConfigurers.springSecurity()` from `spring-security-test`. This wires `FilterChainProxy` and test support properly. With `@SpringBootTest` + `@AutoConfigureMockMvc` as in the main example, manual builder setup is usually unnecessary.

Traps to avoid:

| Practice | Why results can be misleading | How to verify |
| --- | --- | --- |
| `@AutoConfigureMockMvc(addFilters = false)` | Disables security filters; HMAC does not run | Use `addFilters=true` for integration tests |
| `@WithMockUser` on signature tests | Synthesizes principal; HMAC may be skipped | Send real signed HTTP headers |
| `standaloneSetup(controller)` without security filters | Tests MVC controller only | Use a context with security chain or explicitly import filters |
| Mocking verifier to always succeed | Does not test signatures, timestamps, nonces, or rotation | Keep an integration suite with the real verifier |
| Reusing the exact production canonicalization helper | Both signer and verifier can share the same bug | Independent test vectors matching the contract |
| Using real clock timestamps and duplicate nonces across tests | Flaky or order-dependent tests | Inject `Clock` and reset/isolate the nonce store |
| Asserting HTTP status only | Side effects may happen before returning an error | Assert repository/service was never invoked |
| Re-serializing JSON after signing | Different body bytes cause confusing `401`s | Sign and send the exact same `byte[]` |

## 13. Async Dispatch, `ERROR` Dispatch, and `MockMvc` Limitations

By default, `OncePerRequestFilter` skips async and error dispatches via `shouldNotFilterAsyncDispatch()` and `shouldNotFilterErrorDispatch()`. When an app has async endpoints, tests may need to verify:

```java
MvcResult pending = mockMvc.perform(signedRequest(
        get("/integrations/async-report"),
        "GET", "/integrations/async-report",
        "reporting-v1", "test-secret-reporting-v1",
        NOW, "nonce-async-001", new byte[0]))
    .andExpect(request().asyncStarted())
    .andReturn();

mockMvc.perform(asyncDispatch(pending))
    .andExpect(status().isOk());
```

This example assumes the app exposes an async `/integrations/async-report` endpoint and policy permits the client to call it. Static-import `request()` and `asyncDispatch(...)` from `MockMvcResultMatchers`/`MockMvcRequestBuilders`.

Do not conclude "the HMAC filter ran strictly once" merely because an async test returns `200`. Attach a test counter in the verifier or observe provider invocation counts, checking dispatcher mappings and overrides. If an async dispatch re-authenticates the same nonce, the request may be falsely flagged as a replay due to running on the wrong dispatch.

`MockMvc` cannot replace tests through a reverse proxy for evaluating path/query transformations, `Host`, `Forwarded`/`X-Forwarded-*`, post-gateway canonical bytes, TLS termination, or servlet container behavior with streaming bodies. You can simulate proxy headers in `MockMvc` for unit/integration tests, but still run real tests through the deployment path.

## 14. HMAC Test Matrix for `MockMvc`

| Group | Scenario | Expected outcome |
| --- | --- | --- |
| Happy path | Validly signed GET with active key and read authority | `200`; right tenant, right data |
| Happy path | Validly signed POST, valid body, create authority | `201`; accurate side effects |
| Authentication | Missing key ID, signature, or timestamp/nonce | `401`; controller not invoked |
| Authentication | Malformed signature or MAC mismatch | `401`; no key/secret leakage |
| Integrity | Method/path/query/signed header altered after signing | `401` |
| Integrity | JSON body altered after signing | `401`; no data created |
| Time | Timestamp too old or too far in future | `401` |
| Anti-replay | Two consecutive requests with the same valid nonce | Only first request accepted |
| Anti-replay | Two concurrent requests with the same nonce | At most one request succeeds |
| Authorization | Valid signature but missing `ORDER_CREATE` | `403`; no data written |
| Tenant | Client A reads tenant B data | `403/404`; no data leaked |
| Privilege escalation | Self-declared `X-Role: ADMIN` header | Permissions not elevated |
| Key lifecycle | New key during overlap | Authenticates if policy allows |
| Key lifecycle | Old key revoked | `401`; cache does not grant old access |
| Policy lifecycle | Client's write authority revoked | Validly signed POST still returns `403` |
| Body integration | Verifier and `@RequestBody` use exact same bytes | No lost or corrupted body |
| Filter wiring | Protected endpoint missing signature | `401`; proves chain is active |
| Error/async | Async or error dispatch | No unintended re-authentication |
| Gateway | Path/header/body transformed across proxy | Tested separately in an environment with a real gateway |

When asserting `401`, check that the response contains no stack traces, shared secrets, full signatures, or hints revealing key existence. For `403`, verify the client **authenticated** without permissions and business logic never ran.

## 15. Self-Directed Practice Exercise

Build a test suite for two endpoints `GET /integrations/orders/{id}` and `POST /integrations/orders`, using two clients in different tenants and an `HmacAuthenticationFilter` inside `SecurityFilterChain`.

Ordered tasks:

1. Write the canonical request contract using the agreed HTTP fields; create test vectors including an empty-body GET and a POST with body.
2. Implement an independent `HmacTestSigner` matching the signing contract; verify byte encoding, body digest, field order, and Base64 match.
3. Seed key registry, key lifecycle, client policy, order fixtures, and test nonce store; inject `Clock.fixed(...)`.
4. Configure `@SpringBootTest` and `@AutoConfigureMockMvc(addFilters = true)` using the real provider/verifier to validate signatures.
5. Write tests for `200`/`201`, `401` bad signature, and `403` missing permission; also assert side effects.
6. Write tests for body tampering, out-of-window timestamps, nonce replay, cross-tenant access, and key revocation.
7. Verify `@RequestBody` receives the intact body after the filter, observe filter/provider invocation counts, and add proxy/gateway tests at the integration environment tier if available.

If a test produces a false positive because the filter was not attached to the chain, fix the security configuration and matchers before writing more business assertions. When tests fail due to canonicalization, log the **structure, lengths, and hashes** of each signed component during debugging when needed; never print secrets or real signatures to logs.

## 16. Self-Check Questions

**1. Why is `@WithMockUser` insufficient for HMAC integration tests?** Because it injects a synthetic principal into the security context without proving requests were signed or that the verifier checked timestamps/nonces.

**2. Why must tests use a fixed clock?** So requests signed at a known timestamp are always evaluated against the same validity window, avoiding dependence on wall-clock execution time.

**3. Are two requests with the same nonce rejected by `OncePerRequestFilter`?** No. They are two separate HTTP requests. The nonce store/verifier must enforce replay protection.

**4. What is the problem with signing a JSON body via a Jackson object and sending a different string?** It can produce different bytes (field order, whitespace, encoding), causing signature mismatches or risking verifying different data than the controller processes.

**5. How does a `403` test differ from a `401` test?** `401` tests authentication failure, such as a bad signature; `403` tests an authenticated caller lacking permission.

**6. Can `MockMvc` fully verify gateway path-rewrite issues?** It can only simulate inputs; verifying real rewrites requires HTTP tests through the deployed proxy/gateway.

**7. Why must side effects be asserted when the response is an error?** Because a security check might happen after business logic already ran; status codes alone do not prove data was protected.

## 17. Takeaways

`MockMvc` testing is a core verification step when integrating HMAC authentication into Spring MVC: it proves **signed HTTP requests traverse the real filter and `AuthenticationProvider`**, derive principal/authorities from the server registry, are properly enforced by Spring Security authorization, and return accurate error codes. A trustworthy test suite requires an independently verified canonical request contract, an isolated clock and nonce store, tampering/replay scenarios, and checks for key rotation, tenant isolation, and side effects. For network- or proxy/gateway-dependent behavior, supplement `MockMvc` with integration/E2E tests.
