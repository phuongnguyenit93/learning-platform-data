# WebTestClient: Testing HMAC Authentication in Spring WebFlux

## 1. Context and Lesson Objectives

In the **Spring WebFlux integration** chapter, `WebTestClient` is the tool used to send requests and assert responses in Spring WebFlux applications. It supports declarative HTTP testing, able to run directly against an application context without opening a network port or connecting to a live server. When testing HMAC request authentication, this tool is especially valuable for proving that a request **genuinely passes through WebFlux and Spring Security**, is properly authenticated, is blocked when tampered with or replayed, and reaches the handler only with sufficient permissions.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, which covers designing HTTP request authentication using **HMAC with a shared secret**. Client and server agree on a **canonical request** comprising method, URI, headers, and/or body; the server validates signatures, timestamps, and nonces to prevent replays, manages key rotation, tests proxy/gateway interactions, and separates **authentication** from **authorization**.

After this lesson, learners will be able to:

- Choose the right `WebTestClient` mode: binding to a controller, binding to an application context, or sending HTTP to a live server.
- Construct HMAC signing fixtures over the **exact request bytes** and test through `SecurityWebFilterChain`.
- Assert HTTP status, response body, headers, and that the handler **does not execute** when authentication or authorization fails.
- Write tests for invalid signatures, tampered bodies, expired timestamps, nonce replays, multi-client/multi-tenant scenarios, key rotation, and proxies/gateways.
- Avoid "false green" tests caused by mocking authentication, testing only controllers, or overlooking reactive request body consumption.
- Understand `WebTestClient`'s limitations and how to combine unit tests, slice tests, integration tests, concurrency tests, and reverse-proxy environments.

**Scope:** examples use the Spring WebFlux reactive stack with `ServerWebExchange`, `WebFilter`, and `SecurityWebFilterChain`. The `WebFilter` mechanism differs from Spring MVC's Servlet `Filter` / `OncePerRequestFilter`; never copy MVC filter configurations verbatim into WebFlux.

## 2. Which Layers Can WebTestClient Test?

`WebTestClient` shares a testing API similar to `WebClient`, yet offers distinct binding modes. Picking the wrong mode can make you conclude "HMAC works" when neither the verifier nor the security chain ever ran.

| How `WebTestClient` Is Created | Components Exercised | Primary Goal | Caveats for HMAC |
| --- | --- | --- | --- |
| `WebTestClient.bindToController(controller).build()` | Specified controller plus minimal WebFlux test infrastructure | Test request mapping, codecs, controller responses | **Does not load `SecurityWebFilterChain` by default.** Insufficient to claim endpoints are protected by HMAC. |
| `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).build()` | WebFlux context and security chain wired in a mock server | Test full WebFlux/Spring Security flow without opening a port | Suitable for testing authentication, authorization, `WebFilter`s, and body conversions. |
| `@SpringBootTest` + `@AutoConfigureWebTestClient` | Depending on web environment config, loads Spring application and provides client | Application-level integration testing | Verify security chain, credential/replay beans, and test environment are genuinely loaded. |
| `WebTestClient.bindToServer().baseUrl("http://localhost:...").build()` | Real HTTP against a running server | Test production-like behavior | Observes HTTP stack, codecs, and proxies if `baseUrl` routes through a gateway. |

Configuration pattern when an `ApplicationContext` is available for WebFlux and Spring Security Test:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(context)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

`SecurityMockServerConfigurers.springSecurity()` attaches Spring Security's test hooks into the mock-server setup. Simply using `bindToController(...)` and seeing a passing request does not prove the HMAC filter ran.

A convenient setup with Spring Boot WebFlux and an embedded server:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacWebFluxIntegrationTest {

    @Autowired WebTestClient webTestClient;

    // Tests send real HTTP requests to the embedded server.
}
```

This follows Spring Boot 3.x conventions; imports or auto-configuration setup may vary by version. The test server must load the proper `SecurityWebFilterChain`, verifier, and replay store configured for the test. You can also instantiate `WebTestClient` directly with `bindToServer()` when targeting a specific host/proxy.

## 3. The WebFlux HMAC Flow an Integration Test Must Traverse

Typical flow:

```mermaid
sequenceDiagram
    autonumber
    participant T as WebTestClient
    participant S as WebFlux HttpHandler
    participant C as SecurityWebFilterChain
    participant H as HMAC WebFilter / AuthenticationWebFilter
    participant V as HMAC Verifier
    participant A as AuthorizationWebFilter
    participant R as Handler + Codec

    T->>S: Request bytes + signed headers
    S->>C: ServerWebExchange
    C->>H: Reactive authentication
    H->>V: Canonical bytes, HMAC, timestamp, nonce, key
    alt Invalid HMAC or replay
        V-->>H: Authentication failure
        H-->>T: 401 Unauthorized
    else Valid HMAC
        V-->>H: Authenticated principal + authorities
        H->>A: Security context in Reactor Context
        alt Insufficient permission
            A-->>T: 403 Forbidden
        else Authorized
            A->>R: Continue reactive chain
            R-->>T: 2xx + response body
        end
    end
```

This is a logical diagram, not an exhaustive list of every `WebFilter` present in all configurations. In the reactive stack, `AuthenticationWebFilter` may use `ServerAuthenticationConverter` to build an authentication request and `ReactiveAuthenticationManager` to verify credentials, or you can write a custom `WebFilter` per your architecture. Both approaches must agree on the authentication failure handler, filter ordering, body preservation, and security context.

With Spring Security WebFlux, authenticated identity propagates via **Reactor Context** and `ReactiveSecurityContextHolder`. Never substitute `ThreadLocal`-based `SecurityContextHolder`: a reactive pipeline can switch threads between steps.

Common responses used in this lesson:

| State | Condition | HTTP Status |
| --- | --- | --- |
| Unauthenticated | Missing signature, invalid signature, invalid timestamp/nonce, rejected key | `401 Unauthorized` |
| Authenticated, lacking permission | Valid HMAC yet principal lacks endpoint's required authority | `403 Forbidden` |
| Authentication and authorization passed | Handler executes business logic | `2xx`, e.g., `201 Created` |
| Body exceeds limit | Body-limit layer | `413 Content Too Large` |
| Invalid JSON content | Codec/validation after security | Typically `400 Bad Request` |

Anti-replay store failures are infrastructure failures; when anti-replay is mandatory, **fail closed** and map the error intentionally, such as `503 Service Unavailable`. Never lump every infrastructure error into "invalid signature" and return an inaccurate `401`.

## 4. Defining the Signing Contract Before Writing Tests

`WebTestClient` does not automatically know how to generate HMAC signatures. Tests must act like real clients: assemble body bytes, generate timestamp/nonce, build the canonical request per contract, and send **the exact signed bytes and headers**.

Suppose the application defines version `HMAC-V1` with the following format:

```text
HMAC-V1
POST
/api/hmac/orders?source=partner
content-type:application/json
x-client-id:service-a
x-key-id:key-a-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<hex SHA-256 of body bytes>
```

This is only an **illustrative signing contract**, not an automatic WebFlux standard. Both sides must agree on:

1. Whether `method` is uppercase, how path/query are percent-encoded, and whether query parameters keep original order or normalize per explicit rules.
2. The signed header list; normalization of names/casing/whitespace/multi-value headers, and whether `Content-Type` includes a charset parameter.
3. Whether the body uses **intact raw bytes** or their hash per contract. If there is no body, clearly define the 0-byte hash and what "missing body" means.
4. That `clientId`, `keyId`, timestamp, and nonce are covered by the MAC; `X-Signature` itself is excluded from the canonical string.
5. Algorithm, charset, and MAC encoding (`Base64` or `hex`) are defined consistently.
6. Which canonical URI applies when a gateway rewrites path/query; direct backend tests alone cannot prove proxy behavior.

If two JSON bodies represent the same content after deserialization yet differ in whitespace, their bytes differ and their SHA-256 hashes differ. Example:

```json
{"sku":"P100","quantity":2}
```

```json
{ "quantity": 2, "sku": "P100" }
```

With a raw-byte signing contract as in the example, the two payloads require **two distinct signatures**. Never use `ObjectMapper.writeValueAsString(dto)` to compute the signature in a test after sending a differently formatted payload: doing so silently builds an inconsistent test fixture.

## 5. Creating an Independent Signer for Tests

A trustworthy test maintains separation between the **client signer** and the **server verifier**. Both may share a **canonicalization specification document**, yet should have fixed test vectors and independent computations. If tests simply call the production canonicalizer/verifier classes to generate signatures, a shared bug on both sides can still let tests pass.

Example test-only helper illustrating HMAC-SHA256 using the JDK:

```java
final class TestHmacSigner {

    private TestHmacSigner() {}

    static HttpHeaders sign(
            String method,
            String rawTarget,
            byte[] exactBody,
            String clientId,
            String keyId,
            byte[] testSecret,
            Instant timestamp,
            String nonce) throws GeneralSecurityException {

        String contentType = "application/json";
        String time = timestamp.toString();

        String bodyHash = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(exactBody));

        String canonical = String.join("\n",
            "HMAC-V1",
            method.toUpperCase(Locale.ROOT),
            rawTarget,
            "content-type:" + contentType,
            "x-client-id:" + clientId,
            "x-key-id:" + keyId,
            "x-timestamp:" + time,
            "x-nonce:" + nonce,
            "body-sha256:" + bodyHash
        );

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(testSecret, "HmacSHA256"));
        byte[] tag = mac.doFinal(
            canonical.getBytes(StandardCharsets.UTF_8));

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("X-Client-Id", clientId);
        headers.set("X-Key-Id", keyId);
        headers.set("X-Timestamp", time);
        headers.set("X-Nonce", nonce);
        headers.set("X-Signature",
            Base64.getEncoder().encodeToString(tag));

        return headers;
    }
}
```

Key imports: `HttpHeaders`, `MediaType`, `Instant`, `HexFormat`, `Locale`, `Base64`, `GeneralSecurityException`, `MessageDigest`, `Mac`, `SecretKeySpec`, and `StandardCharsets`.

Important notes on this helper:

- The sample code defines **one exact** canonical request version. The production verifier must share the exact same signing contract before the two sides can interoperate.
- `rawTarget` here includes both path and query and enters the MAC **verbatim**. If a client URI library re-encodes or reorders query parameters, actual transmitted bytes may differ from signed data; tests must catch that.
- Shared secrets in fixtures are **dummy keys exclusively for test environments**. Never use real credentials or log production secrets.
- Generate a fresh nonce for every normal request; when testing replay, **intentionally reuse** the entire signed request.
- Timestamps must rely on a controllable test `Clock`; never make tests depend on wall-clock execution time or use `Thread.sleep(...)` to wait for expiration.
- Tests should include expected vectors for the MAC and body SHA-256 to catch unintended changes to the canonical format.

## 6. Sending Exact Body Bytes with WebTestClient

For byte-level testing, construct the `byte[]` **before** signing and pass that exact byte array as the `WebTestClient` body. Avoid scenarios where the test signs string A while `bodyValue(dto)` causes the codec to serialize string B.

This example assumes the test server has credential `service-a / key-a-2026-11` with matching `TEST_SECRET`, permission `orders:write`, uses a matching `Clock`, and `POST /api/hmac/orders` returns `201` with JSON containing `createdBy`. This is a **contract fixture** to wire into the test application, not a built-in component of Spring Security.

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class SignedOrderWebTestClientTest {

    private static final String TARGET =
        "/api/hmac/orders?source=partner";

    private static final byte[] TEST_SECRET =
        "only-for-test-fixtures-32-byte-secret"
            .getBytes(StandardCharsets.UTF_8);

    @Autowired WebTestClient client;
    @Autowired Clock clock;

    private HttpHeaders signedHeaders(byte[] body, String nonce)
            throws GeneralSecurityException {

        return TestHmacSigner.sign(
            "POST", TARGET, body,
            "service-a", "key-a-2026-11",
            TEST_SECRET,
            clock.instant(), nonce);
    }

    private WebTestClient.ResponseSpec send(
            byte[] body, HttpHeaders signed) {

        return client.post()
            .uri(URI.create(TARGET))
            .headers(headers -> headers.addAll(signed))
            .bodyValue(body)
            .exchange();
    }

    @Test
    void validHmacReachesHandlerWithOriginalBody()
            throws Exception {

        byte[] body =
            "{\"sku\":\"P100\",\"quantity\":2}"
                .getBytes(StandardCharsets.UTF_8);

        HttpHeaders headers = signedHeaders(
            body, UUID.randomUUID().toString());

        send(body, headers)
            .expectStatus().isCreated()
            .expectBody()
            .jsonPath("$.createdBy").isEqualTo("service-a");
    }
}
```

To use this example, the test application must provide a `Clock` bean to both signer and verifier (e.g., via `@TestConfiguration` with `Clock.fixed(...)`) and load the dummy credential into the test repository. Using `URI.create(TARGET)` ensures the test fixes the signed target cleanly; for complex percent-encoding cases, add tests verifying the exact raw target observed by the server.

**Why send `byte[]`?** When `bodyValue(dto)` is used, the codec chooses field order and JSON formatting. Raw-body HMAC tests should send the exact bytes used to compute `body-sha256`. Once the signature passes, the server still uses the codec to deserialize the body in the handler.

## 7. Mandatory Negative Tests

### 7.1. Valid Signature but Tampered Body

```java
@Test
void changedBodyIsRejectedBeforeBusinessLogic()
        throws Exception {

    byte[] original =
        "{\"sku\":\"P100\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);
    byte[] tampered =
        "{\"sku\":\"P100\",\"quantity\":9}"
            .getBytes(StandardCharsets.UTF_8);

    HttpHeaders signed = signedHeaders(
        original, UUID.randomUUID().toString());

    send(tampered, signed)
        .expectStatus().isUnauthorized();
}
```

The test signs `original` and sends `tampered`. If the server only signed method/URI and omitted the body digest, this test would fail by succeeding—precisely the bug the test aims to catch. Pair this with a spy on the business service or database assertions confirming the handler created no order.

### 7.2. Replaying the Same Nonce

```java
@Test
void secondUseOfSameSignedRequestIsRejected()
        throws Exception {

    byte[] body =
        "{\"sku\":\"P100\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);
    String nonce = UUID.randomUUID().toString();
    HttpHeaders signed = signedHeaders(body, nonce);

    send(body, signed)
        .expectStatus().isCreated();

    // Exact same body, timestamp, nonce, and signature:
    send(body, signed)
        .expectStatus().isUnauthorized();
}
```

This test requires the server to have a working replay store; if the verifier checks only timestamps, both requests have valid signatures and the second might pass. When running tests in parallel, avoid hardcoding a single nonce across unrelated tests unless intentionally testing replay.

### 7.3. Timestamp Outside the Window

For example, if the verifier allows a maximum skew of 5 minutes, send a timestamp 10 minutes in the past:

```java
@Test
void expiredTimestampIsRejected() throws Exception {
    byte[] body =
        "{\"sku\":\"P100\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);

    HttpHeaders signed = TestHmacSigner.sign(
        "POST", TARGET, body,
        "service-a", "key-a-2026-11", TEST_SECRET,
        clock.instant().minus(Duration.ofMinutes(10)),
        UUID.randomUUID().toString());

    send(body, signed)
        .expectStatus().isUnauthorized();
}
```

Also test future timestamps beyond the window, exact boundary values, and format validation. Never mutate the OS clock: inject a controllable `Clock` into both the server verifier and test signer.

### 7.4. Altering Signed Method, URI, or Headers

Keeping the same `X-Signature`:

- Change `POST` to `PUT` on a route that has a matching handler: signature check must fail. If no route exists, a `404/405` proves nothing about HMAC.
- Change `?source=partner` to `?source=attacker`: if the query is signed, the verifier must reject.
- Change `X-Client-Id`, `X-Key-Id`, `Content-Type`, or the signed nonce: the verifier must reject; outcomes may depend on key-lookup and formatting rules.
- Swap the body for semantically identical JSON with different whitespace: the **raw-byte** signature must fail.
- Add a header **outside the signing contract**: tests should explicitly verify whether extra headers are permitted; never assume all headers are signed by default.

For percent-encoding, tests must reflect the raw URI actually transmitted to the server: `/a%2Fb`, `/a/b`, and `+` in queries can be interpreted differently across client libraries and proxies.

## 8. Testing the Boundary Between Authentication and Authorization

A valid HMAC proves only that the request originated from someone knowing the shared secret and that signed fields were unaltered; **permissions** must come from server-side data tied to the verified credential.

Fixtures should include at least two clients:

| Client Fixture | Credential | Authorities | Outcome for `POST /api/hmac/orders` |
| --- | --- | --- | --- |
| `service-a` | Current key, valid secret | `orders:write` | Succeeds when HMAC/replay checks pass. |
| `service-b` | Current key, valid secret | `orders:read` | `403 Forbidden`, even though the HMAC signature is valid. |

A test verifying `403` should sign the request using **service-b's key**, send a valid timestamp/nonce/body, and expect:

```java
send(body, headersSignedAsServiceB)
    .expectStatus().isForbidden();
```

`headersSignedAsServiceB` is a test fixture generated with the signer above using service-b's credential. Tests must not attach a `"role: orders:read"` header and treat it as a real authority; the server must resolve authorities from its verified credential store.

### Never Substitute Mock Authentication for HMAC Verification

Spring Security Test offers reactive helpers like `mockUser()`, `mockAuthentication(...)`, or mock security context configurers. These are useful when testing **authorization** or handler logic for a given principal. However, they **do not prove** the HMAC verifier checked any signature.

Example intended for "authorization-only testing":

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(context)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .build();

client.mutateWith(
        SecurityMockServerConfigurers.mockUser("test")
            .authorities(
                new SimpleGrantedAuthority("orders:read")))
    .post().uri("/api/hmac/orders")
    .bodyValue("{\"sku\":\"P100\",\"quantity\":2}")
    .exchange()
    .expectStatus().isForbidden();
```

This merely demonstrates the mock security context technique; in a real HMAC chain, a custom verifier might still require signature headers or override the mock authentication. To **isolate authorization**, configure an appropriate test chain/fixture or test the policy directly. Never cite passing `mockUser` tests as evidence that the real endpoint enforces HMAC.

## 9. Testing Key Rotation, Multi-Client, and Multi-Tenant Isolation

To test key lifecycles, construct fixtures with explicit states:

| Key | State in Fixture | Expectation |
| --- | --- | --- |
| `key-a-current` | `ACTIVE`, within validity | Validly signed requests authenticate. |
| `key-a-previous` | `VERIFY_ONLY`, inside verification window | Verifies according to rotation policy. |
| `key-a-revoked` | `REVOKED` | `401` or auth failure per contract, even with valid MAC. |
| `key-b-active` | Belongs to client/tenant B | Cannot impersonate client/tenant A. |
| `unknown-key` | Absent from repository | Rejected; does not reveal whether key exists. |

Key IDs must be bound to the proper client/tenant on the server. Tests must verify:

1. Client A using key B while declaring client ID A never receives principal A.
2. A tenant header mismatching the credential's bound tenant is rejected if tenant is part of the signing contract.
3. Old keys remain valid only within the allowed overlap window; revoked keys are blocked promptly per updated status.
4. No fallback iterates through "every secret" across tenants if key lookup fails.
5. Authorities of clients A and B never leak across concurrent requests.

Build credential and clock fixtures with isolated test repositories/clocks so all tests are repeatable. If tests share Redis, use a suite-specific replay namespace or clean up within test-allowed scopes; never touch production data.

## 10. Reactive Body: What Must WebTestClient Catch?

In WebFlux, the request body is a `Flux<DataBuffer>`. Unlike a re-readable byte array, an HTTP input stream normally does not support multiple subscribers reading the same body. If an HMAC `WebFilter` subscribes to and consumes the body before the handler without creating a replayable stream, the handler may receive an empty body or encounter pipeline errors.

Conceptually proper flow:

```mermaid
flowchart LR
    C["WebTestClient sends raw byte[]"] --> W["WebFlux: Flux<DataBuffer>"]
    W --> L["Bounded body cache"]
    L --> H["HMAC: body digest + signature"]
    L --> D["Decorated request: new Flux<DataBuffer> for downstream"]
    H --> N["Timestamp + nonce + key state"]
    N --> A["Authentication in Reactor Context"]
    A --> Z["AuthorizationWebFilter"]
    D --> P["Handler body decoder"]
    Z --> P
    P --> R["Response asserted by WebTestClient"]
```

When implementing body caching, enforce:

- Read `DataBuffer` only once at the designed point; use `DataBufferUtils.join(..., maxByteCount)` or an equivalent bounding technique to block oversized bodies. `join` does not make unbounded memory safe without a limit.
- Release pooled buffers per the `DataBufferUtils.release(...)` contract when no longer needed; leaking pooled buffers can exhaust direct memory.
- Once body bytes are captured, build a `ServerHttpRequestDecorator` whose `getBody()` emits **fresh `DataBuffer`s per subscription** from the verified bytes. Never reuse an already-released pooled `DataBuffer`.
- Pass the **decorated exchange** through the rest of the chain. Mutating a local `ServerWebExchange` variable inside `ServerAuthenticationConverter` does not guarantee the handler sees the decorated request if the converter does not control the exchange passed downstream.
- Ensure payloads and buffers are bounded, and handle empty bodies, decode errors, cancellation, timeouts, and backpressure. For large streams, file uploads, or multipart payloads, design bounded streaming/hashing and temp storage separately.
- Never call `block()` in the reactive authentication pipeline. Accessing Redis or secret repositories requires reactive adapters or controlled offloading outside the event loop by design.

A valid test must prove **both conditions**: HMAC is verified over raw bytes **and** the handler still successfully deserializes the exact payload. Asserting only `401` on body alteration is insufficient to verify the body is replayed properly.

### Body Scenarios to Test

| Scenario | What to Observe |
| --- | --- |
| Valid JSON body, valid signature | Handler receives complete DTO; body is not lost after `WebFilter`. |
| 0-byte body, valid signature | Verifier hashes empty body; handler then applies required/optional body rules. |
| Multi-byte UTF-8 bytes | SHA-256 is exact over bytes, not character length. |
| Invalid JSON with valid MAC | Passes authentication; decode/validation error handled by WebFlux. |
| Body modified after signing | Rejected before handler executes business logic. |
| Exceeds byte limit | Blocked per `413` policy without exhausting memory. |
| Client cancels request body mid-stream | No successful authentication recorded; no `DataBuffer` leak. |
| Handler reads body in reactive pipeline | No blocking or unintended double subscription of source. |

## 11. Concurrent Replay: Real Contention Tests Are Required

Sending two sequential requests tests only the simple case. Two requests carrying the same `(tenant, client, keyId, nonce)` arriving **concurrently** on two nodes can still both slip through if nonce checking is split into "does it exist?" followed by "write nonce."

Concurrency tests must:

- Build **a single signed request** with fixed timestamp, nonce, and body for multiple calls.
- Fire requests nearly simultaneously from multiple clients/workers against the same shared replay store.
- Assert **at most one request** authenticates successfully; the rest are rejected per contract.
- Never run two sequential requests and conclude the nonce store is atomic.
- Use `SET ... NX` with TTL in Redis or an equivalent atomic insert-if-absent primitive, scoped by client/tenant. Replay store outages must fail closed for replay-protected endpoints.

Traditional `WebTestClient.exchange()` blocks waiting for a response; it can be invoked from multiple external tasks to generate concurrency. To prove atomicity across multiple instances and a load balancer, run tests against multiple backend nodes sharing Redis or an equivalent integration environment. An in-memory mock store inside a single application context does not prove cross-node behavior.

Furthermore, an **anti-replay nonce is not an idempotency key**: a client can still submit two valid requests with two different nonces. Order/payment creation endpoints need dedicated business idempotency policies.

## 12. Testing HTTP Errors and Information Protection

`WebTestClient` can assert status, JSON responses, response headers, and completion timing. Failure responses should share a common error schema without exposing credential state:

```java
client.post()
    .uri(URI.create(TARGET))
    .headers(headers -> headers.addAll(invalidSignatureHeaders))
    .bodyValue(body)
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.code").isEqualTo("AUTHENTICATION_FAILED");
```

`invalidSignatureHeaders` is a signed fixture whose signature was tampered with; the `AUTHENTICATION_FAILED` JSON error is only an example if your API uses that schema. A server may return an empty body on 401, in which case do not assert JSON as shown.

Key distinctions:

| Issue | Assertion Target |
| --- | --- |
| Authentication failed | `401`; never enters handler. |
| Authentication passed, missing authority | `403`; never enters handler. |
| Replay store unavailable | Fail closed; response per infrastructure error policy. |
| Bad JSON with valid HMAC | Handler/codec `400` after authentication. |
| Request body too large | `413` or explicitly defined code, before business logic runs. |
| Unexpected exception | Test must fail rather than treating any 5xx as "security working." |

Never log full `X-Signature` values, shared secrets, sensitive bodies, or detailed nonces. If tests inspect internals, rely on request correlation IDs, authentication outcomes, reason codes, and assertions that services were never called.

## 13. Testing Proxies/Gateways and the Canonicalization Contract

`WebTestClient.bindToApplicationContext(...)` runs in a mock-server environment and **does not traverse real Nginx, Envoy, Ingress, or API Gateways**. It does not prove paths, queries, headers, or bodies remain unaltered over the network.

To verify proxy behavior, run the application and gateway similarly to deployment using:

```java
WebTestClient throughGateway = WebTestClient
    .bindToServer()
    .baseUrl("http://localhost:18080")
    .build();
```

`localhost:18080` here is just an **example test gateway port**, not a pre-existing service. Tests must identify the target signed by the client prior to rewriting while ensuring the backend computes the right canonical target per contract.

Scenarios worth testing:

- Gateway rewrites prefix from `/public/api/hmac/orders` to `/api/hmac/orders`.
- Percent-encoding, query order, queries with `+` and `%20`, duplicate query parameters.
- Header casing, duplicate header names / multi-values, whitespace, hop-by-hop headers, or modified `Content-Type`.
- Proxy compressing/decompressing bodies or altering `Transfer-Encoding`/`Content-Length`.
- Client injecting `Forwarded`/`X-Forwarded-*` to spoof URI/host.
- Gateway verifying HMAC and forwarding identity to the backend: accept that result only across a protected **trust boundary**; the backend must never trust "pre-authenticated" headers sent by arbitrary clients.

To preserve security, either the backend verifies HMAC on canonical input both sides truly agreed upon, or the gateway acts as the trusted verification point and the backend authenticates the gateway itself. Never "fix" failing signatures by silently dropping hard-to-control fields from the signing contract.

## 14. Test Strategy from Unit to Production-Like

Not every test needs a live server and real Redis. Layering yields fast feedback and catches bugs at the right place:

| Test Layer | Scope | Suggested Tools |
| --- | --- | --- |
| Unit | Golden HMAC vectors, canonical requests, key lookup, timestamp windows, authority mapping | JUnit, fixed byte fixtures, `Clock.fixed` |
| Reactive component | `ServerAuthenticationConverter` / verifier / body decorator, empty/cancel/error paths | Reactor `StepVerifier`, mocked exchanges where suitable |
| WebFlux integration | Security chain, HMAC filter, body decoder, 401/403 statuses, handler uninvoked | `WebTestClient.bindToApplicationContext(...)` or Boot test |
| HTTP integration | Codec/Netty stack and real requests over a port | `WebTestClient.bindToServer(...)` or Boot `RANDOM_PORT` |
| Distributed integration | Nonce races, Redis TTL, multiple nodes/clients/tenants | `WebTestClient` across multiple backends + shared replay store |
| Gateway/edge | URI rewrites, headers, compression, trust boundaries | `WebTestClient` routed through a production-like reverse proxy |

Core tests to run regularly include: valid requests, altering each signed field individually, raw body bytes, nonce replays, past/future timestamps, revoked/rotated keys, tenant isolation, missing authorities, Redis failures, and oversized bodies.

### Checklist for Catching "False Green" Tests

- [ ] Tests use a WebFlux context/HTTP server and genuinely load `SecurityWebFilterChain`.
- [ ] Neither `mockUser` nor `mockAuthentication` is used in tests claiming to prove the HMAC verifier.
- [ ] Test signer generates MACs independently per contract, backed by golden test vectors.
- [ ] Signed bytes are the exact bytes passed to `WebTestClient.bodyValue(byte[])`.
- [ ] `Content-Type`, raw URI, query, and signed headers are transmitted with exact values.
- [ ] Tests assert rejection occurs before the handler and produces zero business mutations.
- [ ] Replay tests reuse the exact nonce/signature; concurrency tests verify atomicity in a shared store.
- [ ] Clock, key state, and TTL are controlled so tests are repeatable.
- [ ] Authentication `401` and authorization `403` are tested separately.
- [ ] Tests prove the reactive body is re-read intact after signature verification.
- [ ] Proxy/gateway behavior is tested at the real HTTP layer whenever within the integrity scope to protect.

## 15. Self-Check Questions

1. Why is `bindToController(...)` insufficient to claim an application's HMAC API is secure?
2. When should you use `bindToApplicationContext(...).apply(springSecurity())` versus `bindToServer()`?
3. If a test signs a DTO via Jackson and sends a differently formatted JSON byte array, what is the test actually testing?
4. Why can a test using `mockUser()` pass even when the production HMAC verifier is broken?
5. Under the example contract, what status should a validly signed request replayed with the same nonce return?
6. Why can changing JSON whitespace break a MAC even when business data is unchanged?
7. What must you do to ensure `Flux<DataBuffer>` is not consumed before the handler deserializes the body?
8. Why are two sequential requests with the same nonce insufficient to prove atomic replay protection?
9. If client B has a valid signature yet lacks `orders:write`, should the response be 401 or 403?
10. Why can `WebTestClient` bound directly to the application context never replace testing gateway URI rewrites?

**Remember:** `WebTestClient` helps test WebFlux API behavior, yet its security value depends on **binding mode and fixtures**. To prove HMAC authentication works, tests must send **exact signed bytes** through the real security chain, verify the body still reaches the handler, block replays and invalid credentials, assert `401/403` for the right reasons, and test gateways over real HTTP whenever rewrites occur.
