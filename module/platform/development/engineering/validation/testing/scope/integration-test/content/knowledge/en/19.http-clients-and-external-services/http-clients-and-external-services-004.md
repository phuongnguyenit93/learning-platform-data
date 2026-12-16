# Testing Authentication Headers, Token Refresh, and Tracing Metadata

> **Chapter:** HTTP Clients and External Services  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests that verify real interactions across API, service, database, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, HTTP stubs, Testcontainers, fixtures, transactions, and data isolation to build a reliable CI test suite.

## Learning Objectives

After this lesson, you will be able to:

1. Verify that a client actually sends the **correct authentication header** to an external service, rather than mocking a Java method and assuming the HTTP request is right.
2. Distinguish **access tokens**, **refresh tokens**, **client-credentials re-authorization**, token expiration, and provider token rejection.
3. Design a test for **401 `invalid_token` → acquire a new token → controlled retry**, while not automatically refreshing on `403`, `429`, business errors, or arbitrary `401` responses.
4. Verify `Authorization`, `Idempotency-Key`, `X-Correlation-Id`, and `traceparent` according to their distinct roles and trust boundaries; avoid leaking bearer tokens.
5. Write JUnit/Spring Boot integration tests for a **real HTTP client** against a dynamic-port WireMock server, verifying request/response ordering, single retry, and no extra requests.
6. Understand token clocks, expiry skew, concurrent requests, timeouts, retries, and side-effect limits when calling payment/shipping providers.
7. Combine HTTP stubs with PostgreSQL/Testcontainers to verify transactions, committed data, and outboxes **without confusing a stub with a real provider sandbox**.
8. Design isolated test data, stable assertions, and traceable logs that do not expose secrets in CI.

## 1. One Outbound Call Involves Multiple Contracts

Suppose `Order API` receives a request to create an order, persists to PostgreSQL, and then calls a `Reservation Provider` to reserve partner inventory:

```text
POST /orders
  -> OrderController
  -> OrderService
  -> PostgreSQL (orders / outbox)
  -> PartnerReservationClient
       -> OAuth2 Token Endpoint
       -> Partner HTTP API
  -> reservation result
```

The HTTP request sent to the provider may look like:

```http
POST /v1/reservations HTTP/1.1
Host: partner.example.test
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 3b4a75db-2140-4bee-8179-dd67b45bfc5f
X-Correlation-Id: it-order-8d93
traceparent: 00-2c10db8f39bb4f07a198a4de156de21b-04857201d1c8a978-01

{"orderId":"c9997a6d-c710-4581-ad53-7e401c020be2"}
```

Illustrative response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
X-Correlation-Id: it-order-8d93

{"reservationId":"reservation-817","state":"RESERVED"}
```

This is an **example contract**, not the default format of every OAuth2 server or provider. Questions integration tests must answer:

- Does the client send `Authorization: Bearer <correct token>` and send it to the **right host**?
- Was the token obtained from the token endpoint with the proper grant, credentials, and scope/audience?
- Is an expired or provider-revoked token re-issued according to **policy**?
- Do retries preserve the business/idempotency key so the reservation is not created twice?
- Does the correlation ID flow across requests, logs, and responses per contract? Is W3C trace context created/propagated properly by instrumentation?
- When the provider returns 403, 429, 5xx, or times out, does the service reflect the right status and side effects?
- After the response, is the database/outbox consistent with the provider's outcome?

Asserting only with Mockito that `partnerClient.reserve(...)` was "called once" **does not** prove any of those HTTP headers or token endpoint interactions exist.

## 2. Classifying Identities and Where Tokens Are Obtained

An application making outbound calls may use different models:

| Model | Who is the principal? | Common use | What tests must distinguish |
| --- | --- | --- | --- |
| **OAuth2 client credentials** | Application/service | Service-to-service without a user | Client auth at token endpoint, scope/audience, issuing new token on expiry |
| **OAuth2 authorization code + refresh token** | User + application | App acting with user delegation | Refresh-token grant/rotation, consent, token store |
| **Token exchange / on-behalf-of** | Identity exchanged per policy | Calling downstream on user's behalf | New audience/scope, never copy raw user token blindly |
| **API key** | Client/app or integration tenant | Provider with dedicated key scheme | Header name, rotation, no secret leaks |
| **mTLS** | Client certificate | Service connection needing mutual auth | Certificate/hostname/truststore, not just bearer header |
| **Cookie/session** | Logged-in session user | Web application | Cookie attributes/CSRF/security boundary |

Never reuse the bearer token from the **inbound request to Order API** as the token for an **external provider** just because both use an `Authorization` header. Tokens have specific issuers, audiences, scopes, TTLs, and permissions; forwarding a token to the wrong target can leak credentials or violate security boundaries.

### 2.1. Access Tokens and Refresh Tokens Are Not Synonymous

- An **access token** is the credential sent to the resource server, typically via `Authorization: Bearer ...`.
- A **refresh token** (when issued by the grant and provider) is sent to the **authorization server/token endpoint** to obtain a new access token, never sent to the resource API.
- The **client credentials grant** normally does not issue a refresh token; when an access token expires, the client **requests a new token using client credentials**. Do not inaccurately label `grant_type=client_credentials` as a "refresh token flow."
- The **authorization-code flow** may use refresh tokens and rotation; if a refresh token is rotated, store the new token safely and invalidate the old one per policy.

The primary implementation here uses **client credentials**, since the module focuses on service-to-service HTTP. Later sections describe how to extend to refresh-token rotation.

### 2.2. Token Request with Proper Grant and Content-Type

Example token endpoint supporting OAuth2 client-credentials:

```http
POST /oauth/token HTTP/1.1
Host: auth.partner.example.test
Authorization: Basic <Base64-encoded client-id:client-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials
```

Illustrative response:

```json
{
  "access_token": "opaque-access-token",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "reservations.write"
}
```

**Warning:** Base64 in HTTP Basic **is not secure encryption**; production requires valid TLS. A provider may require client secrets in the form body, private-key JWT, mTLS, or another mechanism per contract. Tests must simulate what the **real provider accepts**, not force Basic onto every token server.

### 2.3. Tokens Are Not Business Strings Allowed in Logs

Never print:

- `Authorization`/Bearer token values.
- `client_secret`, refresh tokens, private keys, or session cookies.
- Full token responses or debug requests containing secrets.
- Full HTTP requests/responses in CI if logging libraries could expose sensitive headers.

Instead, log **status** (token expired/renewed), non-sensitive `client registration`, status code, correlation/trace ID, and normalized error type. You may use an irreversible fingerprint when truly needed and policy-approved; do not log the first/last few characters of a token as a harmless habit.

## 3. Three Headers with Different Meanings

| Header | Who controls it? | Purpose | Is it a secret? |
| --- | --- | --- | --- |
| `Authorization: Bearer ...` | Trusted HTTP client/credential provider | Authentication and authorization at the resource server | **Yes** — must be protected |
| `Idempotency-Key` | Business layer or requesting client | Identifies **operation intent** across retries/replays | Not necessarily secret, but never proof of permission |
| `X-Correlation-Id` | Gateway/app trace policy | Links logs/tasks for the same request | Usually not, though validate and restrict PII |
| `traceparent` | Distributed tracing instrumentation | W3C standard trace/span context | Not a bearer token; still control data |
| `tracestate` | Tracing vendors/instrumentation | Standard trace-related state | Can carry metadata unsuitable for broad exposure |
| `baggage` | Instrumentation and business per policy | Propagates select metadata across hops | **PII/secret risk** if abused |
| `Content-Type`/`Accept` | HTTP client and provider contract | Representation media type | No |
| `X-Request-Signature` | Provider's custom signing scheme | Verifies request integrity/authenticity | Contains signature; handle as security-sensitive |

**Do not** use a correlation ID as an authentication mechanism; callers can guess or supply it themselves. It helps diagnostics, not proving who is allowed to create a reservation.

### 3.1. The Authorization Header Must Be Exact

When the provider requires OAuth2 Bearer:

```http
Authorization: Bearer access-123
```

Tests should catch defects such as:

- Missing header or wrong name/scheme: `Bearer` turned into `Basic`.
- Duplicated prefix: `Bearer Bearer access-123`.
- Reusing the old token after `invalid_token` was confirmed.
- Sending `client_secret` instead of an access token to the resource API.
- Sending the token to an unauthorized redirect host.
- Injecting a user token into a service-to-service connection with the wrong audience.

HTTP header names are case-insensitive, while values/schemes have strict semantics. Use `HttpHeaders.setBearerAuth(...)` instead of stacking multiple interceptors that produce duplicate headers. The resource server validates signatures/audience/scope; **client-side header assertions do not replace provider authorization testing**.

### 3.2. Redirects Can Leak Credentials

Some HTTP clients follow 3xx responses automatically. For requests carrying a bearer token, understand the redirect policy: a client may keep, strip, or alter `Authorization` across origins depending on the library and settings.

Tests should simulate a cross-host redirect in a dedicated security test if the provider uses redirects; **never accept a token being sent to an arbitrary host**. Never auto-follow 302/307 to a domain supplied by untrusted data, and never share a single RestClient/HttpClient configured with a default Authorization header across arbitrary URLs.

## 4. Token Lifecycle: Acquisition, Caching, Renewal, and Invalidation

### 4.1. Typical Timeline

```mermaid
sequenceDiagram
    participant O as OrderService
    participant C as Partner HTTP client
    participant A as OAuth2 Token Endpoint
    participant P as Partner Resource API
    O->>C: reserve(orderId, requestId, correlationId)
    C->>A: client_credentials (if no valid token yet)
    A-->>C: token A, expires_in=3600
    C->>P: Authorization Bearer A + idempotency key
    P-->>C: 201 RESERVED
    C-->>O: reservation result
    Note over C: Token A cached until near expiry
    O->>C: reserve(next order)
    C->>P: Reuse token A while valid
    P-->>C: 401 Bearer invalid_token
    C->>A: Acquire token B via client credentials
    A-->>C: token B
    C->>P: Retry once, same idempotency key
    P-->>C: 201 RESERVED
    C-->>O: reservation result
```

This is an **illustrative policy** for when a token is rejected by the resource server. Some applications use standard OAuth2 client libraries to refresh authorized clients automatically; manual token-caching code is not always needed.

### 4.2. Two Reasons to Acquire a New Access Token

**Proactive renewal before expiration:**

- The token endpoint returns `expires_in` or an expiry determined by a valid mechanism.
- The client stores the acquisition/expiration timestamp.
- Before expiry by a **skew** window to account for network latency, the client requests a new token.
- Do not hardcode "tokens live exactly 3600 seconds" when the endpoint returns a different lifetime.

**Reactive renewal when rejected by the resource API:**

- The provider returns `401 Unauthorized` with `WWW-Authenticate: Bearer error="invalid_token"`, per the applicable contract/standard.
- The client invalidates **only the rejected token**, requests another token, and may retry **once** if retrying is safe.
- If the retry still gets 401, stop—do not loop forever.
- If the provider returns 403/insufficient scope, do not "refresh until permissions appear."

Not every 401 is definitely an expired token. A token may have the wrong issuer/audience, lack granted scopes, or hit a provider misconfiguration. Tests must follow **meaningful signals in the response** and published policies rather than retrying every error blindly.

### 4.3. Expiration Skew and Clock Source

Suppose the token endpoint returns `expires_in=60`. If the client waits until second 60 to refresh, the token may expire before the HTTP request crosses the network.

An illustrative rule:

```text
receivedAt = clock.instant()
expiresAt  = receivedAt + expires_in
usable     = clock.instant() + skew < expiresAt
```

Skew might be 15–60 seconds depending on token TTL, latency, and policy; for very short-lived tokens, choose a proportional skew. Too large a skew causes continuous token fetching. Use an injectable `Clock` to **unit-test** proactive expiry deterministically; never call `Thread.sleep(3600_000)` in CI.

Do not treat a JWT's `exp` claim as the sole source of truth when a provider defines expiry via another mechanism; a token can be revoked **before** `exp`.

### 4.4. Concurrency and Token Refresh Stampedes

When 100 HTTP requests simultaneously notice a token is about to expire, if every request calls the token endpoint, they can trigger a **refresh storm** and get rate-limited.

A token provider can use a lock/single-flight pattern so only one thread fetches the new token while others wait for the newly issued token. When a request gets a 401 with token A, invalidation must be conditional:

```text
current cached token = B
rejected request used A
=> DO NOT clear B, because B is a valid new token from another request.
```

Tests can simulate concurrent 401s and assert the number of token-endpoint calls matches the design, rather than testing only single-threaded flows.

### 4.5. Refresh Token Rotation Is a Different Scenario

If the provider uses authorization-code grant with a refresh token:

```text
access A + refresh R1
    -> POST /oauth/token grant_type=refresh_token, refresh_token=R1
    -> access B + refresh R2
    -> store R2 securely, never reuse R1 if rotated by provider
```

Points requiring separate testing:

- Does the refresh request use the right grant, refresh token, and client auth per contract?
- Does the refresh response include a new token, updated expiry, and **rotated refresh token**?
- Does the credential store persist updates atomically/CAS so two threads do not both use R1?
- Does `invalid_grant`/revocation raise an error or require re-authorization per policy rather than retrying forever?
- Are tokens kept out of test logs, documentation, and source code?

The main code example below uses `client_credentials`; it **does not simulate a refresh-token grant** and must not be claimed as testing refresh token rotation.

## 5. Designing the Test: Real Requests, Simulated External Server

### 5.1. Choosing the Boundary

There are multiple ways to test an HTTP client:

| Approach | Real HTTP over socket? | What it proves |
| --- | --- | --- |
| Mockito mock `PartnerClient` | No | `OrderService` calls the dependency abstraction with expected interactions |
| Mock `RestClient`/`WebClient` internals | Not necessarily | A few callbacks, easily coupled to implementation internals |
| **WireMock/MockWebServer on dynamic port** | **Yes** between app and stub | HTTP method/path/headers/body, token/401/retry, timeout/error mapping |
| Provider sandbox | Yes with external system | A portion of real contract/protocol/provider configuration |
| Production-like staging | Yes, under controlled permissions/data | Network/auth/IAM/TLS, near-real environment behavior |
| Full workflow + PostgreSQL/Kafka Testcontainers | Yes across provisioned boundaries | DB transactions, outbound requests, outbox, and consumers per setup |

**Recommendation for frequent CI:** run the real HTTP client against a WireMock stub alongside a Spring context and real database when side effects matter. Run a few sandbox contract tests separately according to cost/quota, and keep production credentials out of PR CI.

### 5.2. Do Not Mock the Part You Want to Verify

If the goal is to verify the `Authorization` header or token refresh, mocking:

```java
when(partnerClient.reserve(any(), any(), any()))
    .thenReturn(new Reservation(...));
```

eliminates the exact code that builds HTTP headers and acquires tokens. The test still passes even if the real client forgets `setBearerAuth`.

Instead:

1. Start an **HTTP stub server** on a dynamic port.
2. Use `@DynamicPropertySource` or connection/config binding to point both the token endpoint and provider base URL to the stub server.
3. Keep the **real RestClient/WebClient** with its interceptors/filters.
4. Use WireMock to verify **requests arriving at the HTTP boundary**, not just Java method calls.

### 5.3. Minimum Test Scenarios

| Case | Token endpoint | Resource API | What the test must prove |
| --- | --- | --- | --- |
| A01 | Issues token A | 201 | `Bearer A`, right headers/body, secret not sent as token |
| A02 | Issues token A once | Two 201 requests | Valid token reused, no redundant token-endpoint calls |
| A03 | Issues token A then B | 401 `invalid_token` for A; 201 for B | Invalidates A, acquires B, retries **exactly once**, preserves idempotency/tracing |
| A04 | Issues token A | 401 without applicable refresh challenge | Does not blindly refresh/retry forever |
| A05 | Issues token A | 403 `insufficient_scope` | Does not acquire new token; propagates/maps error properly |
| A06 | Token endpoint returns 400 `invalid_client` | Resource API must not be called | No infinite retry, client secret not logged |
| A07 | Token endpoint returns 5xx/timeout | Resource API must not be called | Bounded deadline and clear fail/fallback policy |
| A08 | Issues token A | 429/503 | Does not abuse token refresh to handle rate limits |
| A09 | Token near expiry per fake `Clock` | 201 | Acquires new token before expiry without sleeping in test |
| A10 | Concurrent requests on expired token | 201 after renewal | Token cache/single-flight avoids refresh storm |
| A11 | Issues token A | Redirect to another host | Does not send token to untrusted origin |
| A12 | Issues token A | 201 with trace/correlation | Metadata propagated and matches logs/request ID per contract |

## 6. Example Production Code: A Small Token Provider to Make Behavior Explicit

**Environment assumptions:** Spring Boot 3.2+ with `RestClient`; Spring Web MVC/JDBC may be present in the app, though this snippet uses only a synchronous HTTP client. Other Spring Boot versions may use `WebClient` or `RestTemplate` with different APIs. This is a **mechanism-teaching implementation**, not a replacement for all production capabilities of Spring Security OAuth2 Client (`OAuth2AuthorizedClientManager`).

### 6.1. Configuration and Secrets

The application receives settings:

```yaml
partner:
  base-url: ${PARTNER_BASE_URL}
  token-url: ${PARTNER_TOKEN_URL}
  client-id: ${PARTNER_CLIENT_ID}
  client-secret: ${PARTNER_CLIENT_SECRET}
```

These variables **must never hold real values in source code**. Integration tests use synthetic credentials recognized only by WireMock. In production, credentials should come from a secret manager/vault or protected deployment mechanism.

`PARTNER_BASE_URL` should be configured/allowlisted rather than copied verbatim from user requests, preventing SSRF and Authorization leaks.

### 6.2. Token Response DTO

```java
import com.fasterxml.jackson.annotation.JsonProperty;

public record TokenResponse(
    @JsonProperty("access_token") String accessToken,
    @JsonProperty("token_type") String tokenType,
    @JsonProperty("expires_in") long expiresIn
) {}
```

An OAuth provider may also return `scope`, `refresh_token`, or other fields. For this client-credentials sample, we use only the three required fields. If `token_type` is not Bearer, the client must not blindly prepend Bearer.

### 6.3. Token Cache and Re-Acquisition via Client Credentials

```java
import java.time.Duration;
import java.time.Instant;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.RestClient;

@Component
public class PartnerTokenProvider {

    private record CachedToken(
            String value, Instant expiresAt) {}

    private final RestClient tokenHttp;
    private final String tokenUrl;
    private final String clientId;
    private final String clientSecret;
    private CachedToken cached;

    public PartnerTokenProvider(
            RestClient.Builder builder,
            @Value("${partner.token-url}") String tokenUrl,
            @Value("${partner.client-id}") String clientId,
            @Value("${partner.client-secret}") String clientSecret) {
        this.tokenHttp = builder.build();
        this.tokenUrl = tokenUrl;
        this.clientId = clientId;
        this.clientSecret = clientSecret;
    }

    public synchronized String currentAccessToken() {
        Instant now = Instant.now();

        // Illustrative 20s skew: do not use a token too close to expiry.
        if (cached != null
                && now.plusSeconds(20).isBefore(cached.expiresAt())) {
            return cached.value();
        }

        MultiValueMap<String, String> form =
                new LinkedMultiValueMap<>();
        form.add("grant_type", "client_credentials");

        TokenResponse response = tokenHttp.post()
                .uri(tokenUrl)
                .headers(h -> h.setBasicAuth(
                        clientId, clientSecret))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .accept(MediaType.APPLICATION_JSON)
                .body(form)
                .retrieve()
                .body(TokenResponse.class);

        if (response == null
                || response.accessToken() == null
                || response.accessToken().isBlank()
                || !"Bearer".equalsIgnoreCase(
                        response.tokenType())
                || response.expiresIn() <= 0) {
            throw new IllegalStateException(
                    "Token endpoint returned an invalid response");
        }

        // Do not log accessToken.
        cached = new CachedToken(
                response.accessToken(),
                Instant.now().plusSeconds(response.expiresIn()));
        return cached.value();
    }

    public synchronized void invalidateIfCurrent(
            String rejectedToken) {
        // Prevent a request with stale token A from clearing fresh token B.
        if (cached != null
                && cached.value().equals(rejectedToken)) {
            cached = null;
        }
    }
}
```

**What this code does:**

- Calls a real OAuth2 token endpoint via `RestClient` and `application/x-www-form-urlencoded`.
- Places client credentials in `Authorization: Basic` as required by the test endpoint.
- Caches the access token until near expiry, with an illustrative 20-second skew.
- Serializes token requests within the instance via `synchronized` to reduce concurrent refreshes in one JVM.
- Clears the cached token only if it still matches **the token the provider just rejected**.

**Intentional limitations:** `synchronized` can hold a lock across network I/O, so production throughput/latency requires a better design; multiple application instances also keep separate caches. A standard OAuth2 client library managing authorized clients, grants, failure handlers, expiry, and storage is generally better suited for large applications. The sample code does not encrypt tokens in RAM, implement refresh-token grants, validate JWT signatures, or manage multi-tenant scopes.

### 6.4. HTTP Client Creating Reservations and Handling Exactly One 401

```java
import java.util.Locale;
import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public record PartnerReservation(
        String reservationId, String state) {}

@Component
public class PartnerReservationClient {

    private final RestClient http;
    private final PartnerTokenProvider tokens;

    public PartnerReservationClient(
            RestClient.Builder builder,
            PartnerTokenProvider tokens,
            @Value("${partner.base-url}") String baseUrl) {
        this.http = builder.baseUrl(baseUrl).build();
        this.tokens = tokens;
    }

    public PartnerReservation reserve(
            String orderId,
            String requestId,
            String correlationId) {
        String firstToken = tokens.currentAccessToken();
        try {
            return send(firstToken,
                    orderId, requestId, correlationId);
        } catch (RestClientResponseException error) {
            if (!isInvalidTokenResponse(error)) {
                throw error;
            }

            // Single token renewal and single retry:
            // never wrap the whole method in an unbounded retry loop.
            tokens.invalidateIfCurrent(firstToken);
            String secondToken = tokens.currentAccessToken();
            return send(secondToken,
                    orderId, requestId, correlationId);
        }
    }

    private PartnerReservation send(
            String token,
            String orderId,
            String requestId,
            String correlationId) {
        PartnerReservation response = http.post()
                .uri("/v1/reservations")
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set(
                            "Idempotency-Key", requestId);
                    headers.set(
                            "X-Correlation-Id", correlationId);
                })
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .body(Map.of("orderId", orderId))
                .retrieve()
                .body(PartnerReservation.class);

        if (response == null
                || response.reservationId() == null
                || response.state() == null) {
            throw new IllegalStateException(
                    "Partner returned an invalid reservation");
        }
        return response;
    }

    private static boolean isInvalidTokenResponse(
            RestClientResponseException error) {
        if (error.getStatusCode().value() != 401) {
            return false;
        }
        HttpHeaders headers = error.getResponseHeaders();
        if (headers == null) {
            return false;
        }
        String challenge = headers.getFirst(
                HttpHeaders.WWW_AUTHENTICATE);

        // Sample matches only the challenge format specified by contract/stub.
        // A full parser must handle quoting and multiple challenges.
        if (challenge == null) {
            return false;
        }
        String normalized = challenge.toLowerCase(Locale.ROOT);
        return normalized.startsWith("bearer ")
                && normalized.contains(
                        "error=\"invalid_token\"");
    }
}
```

**Key decisions:**

1. `RestClient` performs the real HTTP request without mocking. `setBearerAuth` produces the exact scheme.
2. `Idempotency-Key` and `X-Correlation-Id` **stay identical** across the retry; never generate a new random ID on the retry branch.
3. Retry only on 401 carrying the Bearer `invalid_token` challenge per this policy. `403`, `429`, and `500` are not reasons to acquire a new token.
4. The retry call **must not** catch 401 and continue refreshing indefinitely.
5. Both the first request and retry can reach the provider. Because `POST` has side effects, retry only when the provider has a real **idempotency contract**. Otherwise, choose status lookup/reconciliation instead of automatic retries.
6. The correlation ID should come from a trusted tracing/request context, validated for format/length; never blindly forward arbitrary client-supplied strings.
7. Both the token client and resource client use `RestClient.Builder`; production needs proper timeouts, TLS, and telemetry. Never reuse token-endpoint basic credentials for the resource API.

This is a **condensed pattern** to make semantics visible. Real projects should use Spring Security OAuth2 Client with authorized-client managers/filters when appropriate, rather than maintaining all error/refresh/concurrency paths manually.

## 7. Testing Outbound HTTP with WireMock: Without Mocking the Client

### 7.1. Test Organization

The test class uses:

- Spring Boot TestContext to build the real `PartnerTokenProvider` and `PartnerReservationClient`.
- `WireMockServer` on a **dynamic port**, exposing `/oauth/token` and `/v1/reservations`.
- `@DynamicPropertySource` pointing partner/token configuration to WireMock, never hardcoding localhost ports.
- `@BeforeEach` resetting stub history/scenarios and `@DirtiesContext(AFTER_EACH_TEST_METHOD)` so cached tokens do not leak between test methods.
- JUnit assertions + WireMock `verify` checking headers, bodies, and HTTP call counts.

Illustrative dependencies in Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.wiremock:wiremock:3.9.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Version `3.9.2` is an **explicitly labeled example**; use a compatible version approved by your organization. If a Spring Boot project's BOM manages WireMock through another artifact, align dependencies to avoid servlet/Jetty/HTTP client clashes. No Gradle command was executed while authoring this guide.

### 7.2. Test Class: Verifying Token, Headers, Correlation, and Reuse

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@DirtiesContext(classMode =
        DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class PartnerReservationClientIT {

    static final WireMockServer stub =
            new WireMockServer(wireMockConfig().dynamicPort());

    static {
        stub.start();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add("partner.base-url", stub::baseUrl);
        registry.add("partner.token-url",
                () -> stub.baseUrl() + "/oauth/token");
        registry.add("partner.client-id", () -> "it-client");
        registry.add("partner.client-secret", () -> "it-secret");
    }

    @Autowired PartnerReservationClient client;

    @BeforeEach
    void resetPartnerState() {
        stub.resetAll();
    }

    @AfterAll
    static void stopPartnerStub() {
        stub.stop();
    }

    private static void stubToken(String accessToken) {
        String basic = "Basic " + Base64.getEncoder()
                .encodeToString(
                    "it-client:it-secret"
                        .getBytes(StandardCharsets.UTF_8));

        stub.stubFor(post(urlEqualTo("/oauth/token"))
            .withHeader("Authorization", equalTo(basic))
            .withHeader("Content-Type",
                    containing("application/x-www-form-urlencoded"))
            .withRequestBody(
                    containing("grant_type=client_credentials"))
            .willReturn(okJson(
                    "{\"access_token\":\"" + accessToken
                    + "\",\"token_type\":\"Bearer\","
                    + "\"expires_in\":3600}")));
    }

    @Test
    void sendsBearerIdempotencyAndCorrelationHeaders()
            throws Exception {
        stubToken("access-A");

        stub.stubFor(post(urlEqualTo("/v1/reservations"))
            .withHeader("Authorization",
                    equalTo("Bearer access-A"))
            .withHeader("Content-Type",
                    containing("application/json"))
            .withHeader("Accept",
                    containing("application/json"))
            .willReturn(okJson("""
                    {"reservationId":"res-101","state":"RESERVED"}
                    """)));

        String order1 = UUID.randomUUID().toString();
        String request1 = UUID.randomUUID().toString();
        String correlation1 = "it-" + UUID.randomUUID();

        PartnerReservation result1 = client.reserve(
                order1, request1, correlation1);
        assertThat(result1.reservationId()).isEqualTo("res-101");
        assertThat(result1.state()).isEqualTo("RESERVED");

        // Two distinct business operations, one valid access token.
        String order2 = UUID.randomUUID().toString();
        String request2 = UUID.randomUUID().toString();
        String correlation2 = "it-" + UUID.randomUUID();

        PartnerReservation result2 = client.reserve(
                order2, request2, correlation2);
        assertThat(result2.state()).isEqualTo("RESERVED");

        // Token endpoint must be called exactly once.
        stub.verify(1, postRequestedFor(
                urlEqualTo("/oauth/token")));

        // Outbound HTTP requests carried the exact expected values.
        stub.verify(1, postRequestedFor(
                urlEqualTo("/v1/reservations"))
            .withHeader("Authorization",
                    equalTo("Bearer access-A"))
            .withHeader("Idempotency-Key",
                    equalTo(request1))
            .withHeader("X-Correlation-Id",
                    equalTo(correlation1))
            .withRequestBody(
                    containing(order1)));

        stub.verify(1, postRequestedFor(
                urlEqualTo("/v1/reservations"))
            .withHeader("Idempotency-Key",
                    equalTo(request2))
            .withHeader("X-Correlation-Id",
                    equalTo(correlation2))
            .withRequestBody(
                    containing(order2)));

        stub.verify(2, postRequestedFor(
                urlEqualTo("/v1/reservations")));
    }
}
```

**Strength of evidence:** The token endpoint was called with the right test credentials; the resource API received the Bearer token, idempotency key, correlation ID, and JSON payload; and the valid token was reused across two operations.

**Limitations:** WireMock is an **HTTP server stub**, not a real OAuth provider. WireMock accepting `Bearer access-A` does not prove the token carries a JWT signature, audience, or scope accepted by the production provider. Separate sandbox/contract tests must verify those aspects when important.

### 7.3. Catching Forgotten Headers via Strict Stubbing

If the client omits `Authorization`, the stub above does not match and WireMock returns an unmatched response; the test fails. Beyond stub matching, `stub.verify(...)` after the request clearly diagnoses:

- Was the token endpoint actually called?
- Which Bearer token did the resource request carry?
- Were the idempotency key and correlation ID preserved?
- Was the request count exact?

Never assert only `response.state=RESERVED`, because an overly broad stub could return success even for requests lacking authentication headers.

## 8. Testing 401 invalid_token → Token B → Retry Exactly Once

### 8.1. Building State-Machine Responses

WireMock Scenarios allow the same token endpoint to return token A first and token B next, while the provider rejects A and accepts B.

Add this method to `PartnerReservationClientIT` above:

```java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

@Test
void renewsTokenOnceAndPreservesBusinessKeysOn401() {
    // Token endpoint: first call returns A, next returns B.
    stub.stubFor(post(urlEqualTo("/oauth/token"))
        .inScenario("token-rotation")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(okJson("""
                {"access_token":"access-A",
                 "token_type":"Bearer","expires_in":3600}
                """))
        .willSetStateTo("second-token"));

    stub.stubFor(post(urlEqualTo("/oauth/token"))
        .inScenario("token-rotation")
        .whenScenarioStateIs("second-token")
        .willReturn(okJson("""
                {"access_token":"access-B",
                 "token_type":"Bearer","expires_in":3600}
                """)));

    // Resource server rejects token A with challenge.
    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-A"))
        .willReturn(aResponse()
            .withStatus(401)
            .withHeader("WWW-Authenticate",
                    "Bearer error=\"invalid_token\"")));

    // After acquiring token B, request succeeds.
    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-B"))
        .willReturn(okJson("""
                {"reservationId":"res-401","state":"RESERVED"}
                """)));

    String orderId = UUID.randomUUID().toString();
    String requestId = UUID.randomUUID().toString();
    String correlationId = "it-" + UUID.randomUUID();

    PartnerReservation result = client.reserve(
            orderId, requestId, correlationId);

    assertThat(result.reservationId()).isEqualTo("res-401");

    // Two access-token acquisitions via client credentials.
    stub.verify(2, postRequestedFor(
            urlEqualTo("/oauth/token")));

    // Exactly 2 resource requests: first with A, retry with B.
    stub.verify(2, postRequestedFor(
            urlEqualTo("/v1/reservations")));

    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-A"))
        .withHeader("Idempotency-Key", equalTo(requestId))
        .withHeader("X-Correlation-Id", equalTo(correlationId))
        .withRequestBody(containing(orderId)));

    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-B"))
        .withHeader("Idempotency-Key", equalTo(requestId))
        .withHeader("X-Correlation-Id", equalTo(correlationId))
        .withRequestBody(containing(orderId)));
}
```

**Why does this matter?** Both requests share the **same business identity** despite using different tokens. If the client generates a new `Idempotency-Key` on retry, the provider could treat them as two separate operations and reserve stock twice.

**Policy limitation:** POST retry after 401 is used here because the provider is **assumed to guarantee** that rejected requests were denied before side effects and that idempotency keys are supported. Without that guarantee, do not auto-retry non-idempotent commands; use provider status lookup or reconciliation workflows.

### 8.2. Verifying the Branch Where 401 Still Fails After a New Token

An additional test should construct:

```text
token endpoint -> access-A, then access-B
resource API   -> 401 invalid_token for A
resource API   -> 401 invalid_token for B
expected       -> method fails, totaling 2 resource calls
                  and 2 token calls, NO third attempt
```

This is a critical assertion to prevent an infinite refresh loop that floods the token server. The sample `reserve` method only catches on the first `send`, so the second failure propagates.

### 8.3. Case 403 Must Not Trigger Refresh

Add this method to the same class:

```java
@Test
void forbiddenDoesNotTriggerAnotherTokenRequest() {
    stubToken("access-A");

    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .willReturn(aResponse()
            .withStatus(403)
            .withHeader("WWW-Authenticate",
                    "Bearer error=\"insufficient_scope\"")));

    assertThatThrownBy(() -> client.reserve(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "it-" + UUID.randomUUID()))
        .isInstanceOf(
                org.springframework.web.client.RestClientResponseException.class);

    stub.verify(1, postRequestedFor(
            urlEqualTo("/oauth/token")));
    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations")));
}
```

Status `403` normally indicates insufficient permissions/scope, which cannot be resolved by repeating a token grant with the same credentials. If a partner contract defines a different policy, map it in a **confirmed** test rather than assuming `403 = invalid_token`.

### 8.4. Token Endpoint 400 invalid_client

If the token endpoint rejects credentials:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_client"}
```

The resource API **must not be called**; the client should fail cleanly, classify it as credential configuration failure, and avoid logging `client_secret`. The test asserts `stub.verify(0, postRequestedFor(urlEqualTo("/v1/reservations")))`.

Never continuously retry when the client secret is wrong: doing so neither fixes the root cause nor avoids rate limits or security alarms.

## 9. Trace Context: Correlation ID Differs from Distributed Trace

### 9.1. Correlation ID

`X-Correlation-Id` is an application convention, for example:

```http
X-Correlation-Id: order-9a870f10
```

It helps tie logs/calls/DB effects to one request, yet does not define standards for parent-child spans, sampling, or propagation. Header names and policies are **system contracts**, not mandatory HTTP/OAuth standards.

If an inbound request lacks a correlation ID, the gateway/service may generate one. If present inbound, validate length/characters and enforce trust rules to prevent log injection or cross-tenant spoofing. Correlation IDs must never be used as authorization checks.

### 9.2. W3C `traceparent`

A W3C Trace Context header takes the form:

```http
traceparent: 00-2c10db8f39bb4f07a198a4de156de21b-04857201d1c8a978-01
```

Parts:

| Part | Length/meaning in version 00 |
| --- | --- |
| `00` | Version |
| `2c10db8f39bb4f07a198a4de156de21b` | 16-byte trace-id, 32 hex characters, non-zero |
| `04857201d1c8a978` | 8-byte parent-id, 16 hex characters, non-zero |
| `01` | trace-flags, e.g., sampled bit |

**Important:** When an outbound span is created, `trace-id` is normally preserved across the request chain, while `parent-id` in the outbound header is the **current span ID for propagation**, not necessarily identical to the inbound parent-id. Do not assert "outbound traceparent must equal inbound traceparent byte-for-byte." Doing so can forbid instrumentation from creating valid child spans.

### 9.3. Propagation Should Be Managed by Instrumentation

With Spring Boot + Micrometer Observation/Tracing, an HTTP client built from a Spring-managed `RestClient.Builder` can receive observation/tracing customizers **when dependencies, tracing bridges, and propagators are fully configured**. The framework can then inject `traceparent`/`tracestate` from the active tracing context.

Never manually copy an unvalidated `traceparent` request header onto every downstream call, and never generate trace IDs with malformed random strings.

Example test **applicable only when W3C propagation instrumentation is enabled**:

```java
import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;

@Autowired Tracer tracer;

@Test
void propagatesW3cTraceContextWhenInstrumented() {
    stubToken("access-A");
    stub.stubFor(post(urlEqualTo("/v1/reservations"))
        .willReturn(okJson("""
                {"reservationId":"res-trace","state":"RESERVED"}
                """)));

    Span span = tracer.nextSpan().name("it-partner-call").start();
    try (Tracer.SpanInScope ignored = tracer.withSpan(span)) {
        client.reserve(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "it-" + UUID.randomUUID());
    } finally {
        span.end();
    }

    stub.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("traceparent",
            matching("^00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}$")));
}
```

This snippet is an **extension method** for a test class with a WireMock server and token stub. It requires Micrometer Tracing/bridge, a W3C propagator, and an instrumented `RestClient` bean/builder. If a project has not enabled tracing, the test will rightly fail because `traceparent` is absent; **never** assume every Spring Boot app emits this header by default.

When verifying **same trace**, check the outbound trace ID against `span.context().traceId()` (accounting for exporter/bridge formatting) rather than regex alone, and verify parent-child relationships via the tracing SDK/test collector if in scope. Regex format alone does not prove spans belong to the right trace tree.

### 9.4. Baggage and PII

Never put bearer tokens, user emails, identifying raw customer IDs, account numbers, or secrets in `baggage`/`tracestate` for "debugging convenience." Tracing headers traverse multiple network boundaries and are persisted long-term by collectors/exporters.

Minimize metadata, control sampling, respect trust boundaries, and cap header sizes. Correlation IDs/test IDs help link events, though they also require log retention policies.

## 10. Tracing a Retry Without Conflating Requests

A retry can involve:

- **One business operation** (unchanged `requestId`).
- **Two HTTP attempts** to the provider (first with token A, second with token B).
- **Two outbound HTTP spans** under the same trace or orchestration span per instrumentation.
- **One final reservation result** per idempotency policy.
- **One transaction/order** in PostgreSQL per business invariant.

```mermaid
flowchart TD
    A["Order request<br/>requestId=K"] --> B["Partner attempt #1<br/>Bearer A"]
    B --> C["401 invalid_token"]
    C --> D["Acquire token B"]
    D --> E["Partner attempt #2<br/>Bearer B, same K"]
    E --> F["201 reservation R"]
    F --> G["OrderService outcome"]
    G --> H[("PostgreSQL / outbox")]
    A -.-> T["Correlation ID / Trace ID"]
    T -.-> B
    T -.-> D
    T -.-> E
    T -.-> G
```

When debugging, distinguish `operationId`, `attemptNumber`, `traceId`, and `partnerRequestId`. Do not overload a single custom header to represent every concept.

**A complete trace** can record attempt #1 failing authentication and attempt #2 succeeding. If API logs only record "201 success" without tracing/correlating the token refresh, a refresh storm problem can go unnoticed.

## 11. Retries Can Cause Duplicate Side Effects

### 11.1. Why Even a Retry After 401 Requires Care

Some providers guarantee 401 means a request was rejected **before processing**; certain gateways or multi-hop flows can be more complex. Whenever a client cannot be sure a POST was processed (especially on timeout), resending can reserve or charge twice.

An **idempotency contract** should define:

- Same key and same payload: returns the same reservation or equivalent recorded outcome.
- Same key but different payload: rejects the conflict per policy.
- Idempotency key retention window: long enough to cover the retry window.
- Retries from multiple app instances use the **same business key**.
- Uniqueness guarantees at both the provider and local storage.

`Idempotency-Key` is a widely used HTTP convention, yet **not every provider automatically enforces semantics** simply because the header is present. Confirm with the provider contract.

### 11.2. Timeout Errors Are an Uncertain State

Example:

```text
Client sends POST reservation
Provider commits reservation
Network drops response
Client sees timeout
```

The client does not know whether the provider created the reservation. Retrying with a new key can create duplicates. Reusing the old key when the provider supports durable idempotency can retrieve the existing result. Without idempotency, you must **query status/reconcile**.

A WireMock test returning a timeout only proves the client handles timeouts per policy; it **does not** by itself prove the real provider sandbox's deduplication mechanism.

### 11.3. Do Not Refresh Tokens on Every Error

| Condition | Should consider | Should not do |
| --- | --- | --- |
| 401 Bearer `invalid_token` | Acquire new token, retry once **if safe** | Infinite loop |
| 401 without valid challenge | Analyze auth contract, fail with diagnostics | Assume expired token |
| 403 `insufficient_scope` | Handle permissions/configuration | Repeatedly refresh with same scope |
| 400 invalid payload | Fix request/mapping | Request a new token |
| 409 conflict | Apply business/idempotency contract | Auto-retry with a new key |
| 429 rate limit | Respect `Retry-After`, rate limiting/jitter, and budget | Treat as expired token |
| 500/503 provider | Selective retry with idempotency and deadline | Infinite retry or ignore transactions |
| Socket timeout/reset | Check uncertain outcome/reconciliation | Assume operation did not occur |

## 12. Spring Security OAuth2 Client: When to Use the Standard Tool

`PartnerTokenProvider` above clearly illustrates the mechanics, yet a Spring Boot project using an OAuth2 client should consider Spring Security OAuth2 Client, which supports:

- Client registration/provider metadata.
- `OAuth2AuthorizedClientManager` or servlet/reactive variants.
- `client_credentials` and appropriate grant providers.
- Authorized client service/repository persisting tokens/expiry.
- Failure handlers to evict broken authorized clients per policy.
- `WebClient`/`RestClient` integration via interceptors/filters suited to Spring Security **and version**.

**Do not copy configurations verbatim from WebFlux apps to Servlet apps**: `ReactiveOAuth2AuthorizedClientManager` and servlet `OAuth2AuthorizedClientManager` have different APIs and storage contexts.

### 12.1. Illustrative Client Registration Configuration

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          reservation-partner:
            provider: reservation-auth
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope: reservations.write
        provider:
          reservation-auth:
            token-uri: ${PARTNER_TOKEN_URL}
```

This is only **registration configuration**, not enough by itself to ensure every outbound `RestClient` request receives a token. You must attach the OAuth2 request interceptor/filter with the proper bean, client registration ID, and authorized client manager for your Spring Security version.

Integration tests follow the same principles: WireMock token endpoint and partner API, checking **real HTTP headers**, token issuance counts, refresh invalidation, and auth/trace propagation. Using a standard library does not eliminate the need to test.

### 12.2. Do Not Pass the Wrong Principal Context

`client_credentials` represents the application, not necessarily a logged-in user. When a scheduled job or message consumer runs without an HTTP security context, ensure the authorized client manager/registration is designed to work properly for the service principal.

A test that passes inside a controller with an authenticated user, yet fails inside a Kafka consumer lacking a user session, may indicate an **OAuth2 client context selection bug**. Add tests invoking the client from background job/consumer contexts when the use case requires it.

## 13. Combining PostgreSQL Testcontainers: Auth Failures Must Not Create Half-Baked State

### 13.1. State the Boundary Explicitly

Suppose `OrderService` must:

1. Receive `requestId`.
2. Record the intent/order in PostgreSQL.
3. Call the provider to place a reservation.
4. Update the order state or write an outbox event based on the outcome.

A database transaction **does not automatically span** an external HTTP provider. Wrapping a method containing an HTTP POST in `@Transactional` does not roll back the provider when PostgreSQL rolls back.

For the failure mode `401 invalid_token` followed by a successful retry, tests must verify:

- No **two order rows** exist for one `requestId`.
- No **two reservation business effects** occur per the provider's idempotency policy.
- Local state transitions to `RESERVED` only when the outcome is confirmed.
- If the provider still fails, local state reflects `PENDING`/`FAILED`/`UNKNOWN` per contract rather than pretending success.
- Correlation ID is present on the HTTP request and in logs/events per trace policy.

### 13.2. Integration Scenario Table

| Scenario | HTTP stub | PostgreSQL evidence | Meaning |
| --- | --- | --- | --- |
| Token A valid | 201 | 1 order, 1 reservation state | Auth header + persistence right |
| Token A invalid, B valid | 401 → 201 | No duplicate order created | Refresh/retry preserves business identity |
| Token endpoint invalid_client | 400 | Not claimed RESERVED | Fails safely, no secret leak |
| Partner 403 | 403 | No privilege bypass / fake reservation | Proper error mapping |
| Partner timeout after possible commit | Timeout | `UNKNOWN`/`PENDING` or reconcile per contract | Do not assume definite failure |
| Outbox event needs publishing | 201 + DB commit | Outbox row with correlation | Does not yet prove Kafka received it |

### 13.3. Extension Example: Live HTTP + DB Assertions

If a real Spring Boot app has `POST /orders`, PostgreSQL Testcontainers, and a WireMock partner server:

```java
// Method body template: @SpringBootTest(RANDOM_PORT),
// @ServiceConnection PostgreSQLContainer and WireMock wired
// via @DynamicPropertySource. http/jdbc are injected.

UUID requestId = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();

wireMock.stubFor(post(urlEqualTo("/oauth/token"))
        .willReturn(okJson("""
                {"access_token":"access-test",
                 "token_type":"Bearer","expires_in":3600}
                """)));

wireMock.stubFor(post(urlEqualTo("/v1/reservations"))
        .withHeader("Authorization",
                equalTo("Bearer access-test"))
        .withHeader("X-Correlation-Id",
                equalTo(correlationId))
        .willReturn(okJson("""
                {"reservationId":"res-501","state":"RESERVED"}
                """)));

try {
    HttpHeaders headers = new HttpHeaders();
    headers.setContentType(MediaType.APPLICATION_JSON);
    headers.set("X-Correlation-Id", correlationId);

    HttpEntity<Map<String, Object>> request = new HttpEntity<>(
            Map.of("requestId", requestId.toString(),
                   "sku", "SKU-IT", "quantity", 1),
            headers);

    ResponseEntity<Map> response = http.postForEntity(
            "/orders", request, Map.class);

    assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

    Integer stored = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE request_id = ? AND status = 'RESERVED'
            """, Integer.class, requestId);
    assertThat(stored).isEqualTo(1);

    wireMock.verify(1, postRequestedFor(
            urlEqualTo("/v1/reservations"))
        .withHeader("X-Correlation-Id",
                equalTo(correlationId)));
} finally {
    jdbc.update("DELETE FROM orders WHERE request_id = ?",
            requestId);
}
```

**This is an extension skeleton, not a complete class:** it requires `WireMockServer wireMock`, `TestRestTemplate http`, `JdbcTemplate jdbc`, imports, schema migrations, and real client/service beans; add outbox cleanup per FK if the app has related tables. Status/table fields are an **illustrative contract**.

### 13.4. Regarding Transactions and Cleanup

With `@SpringBootTest(RANDOM_PORT)`, the server HTTP request runs in its own transaction/thread. `@Transactional` on the JUnit method **does not roll back** data committed on the server side.

Seed committed fixtures before the request; use unique `requestId`/SKU values; clean up only rows owned by the test and ensure background relays do not race. Never `TRUNCATE` shared tables or `FLUSHDB` Redis across runners.

If the application uses an outbox, a local transaction ensures `orders` and `outbox_events` commit atomically, yet **does not** make the HTTP provider and PostgreSQL participate in a single distributed transaction.

## 14. Tracing and Logging: Observable Without Leaking Tokens

### 14.1. Useful Logs

An illustrative safe log:

```text
traceId=2c10db8f39bb4f07a198a4de156de21b
correlationId=it-order-8d93
requestId=3b4a75db-2140-4bee-8179-dd67b45bfc5f
partner=reservation
operation=reserve
attempt=1
result=HTTP_401_INVALID_TOKEN
tokenRenewal=started

traceId=2c10db8f39bb4f07a198a4de156de21b
correlationId=it-order-8d93
requestId=3b4a75db-2140-4bee-8179-dd67b45bfc5f
partner=reservation
operation=reserve
attempt=2
result=HTTP_201
tokenRenewal=completed
```

Never log real access tokens, refresh tokens, Basic authorization, client secrets, or unredacted full request/response headers.

### 14.2. Testing Log Redaction Is Its Own Test

You can use a test appender or capture logs in an isolated environment to verify the fake token `access-A` does not appear in logs when the client gets 401. However, do **not** match one string in a single logger and conclude the entire HTTP stack never leaks secrets; control request/response wire logging, tracing baggage, `exception.toString()`, proxy logs, and CI artifacts.

Some HTTP client libraries allow very verbose debug logging; block `Authorization` and cookies across every layer per production policy.

### 14.3. Do Not Dump All Headers Just to Find Correlation

When a test fails, reports should include:

- Correlation ID, trace ID (if present), business `requestId`.
- Provider path and **validated host**, without dumping URLs containing query secrets.
- HTTP status and token renewal attempt count.
- Normalized exception/error category.
- Expected vs. actual request counts from WireMock verify.

Never output Authorization values, cookies, passwords, or payloads containing PII.

## 15. Timeouts and CI: Token Refresh Must Not Exceed the Total Wait Budget

A single request crosses multiple hops:

```text
Order API
  -> token endpoint (if needed)
  -> partner HTTP request #1
  -> token endpoint (if 401 invalid_token)
  -> partner HTTP request #2
  -> PostgreSQL transaction/state update
```

If each hop has a very long independent timeout, total latency can exceed the HTTP deadline even when no single hop "timed out." Tests must verify the **total budget** and error handling when the budget is exhausted.

### 15.1. Distinct Timeouts

| Timeout/deadline | Scope | Notes |
| --- | --- | --- |
| DNS/connect timeout | Connecting to token/provider host | Not the same as token TTL |
| Read/response timeout | Waiting for token/provider reply | Does not guarantee request was not processed |
| OAuth2 token expiry | Validity of access token | Does not time out an HTTP socket |
| HTTP inbound deadline | Order API must reply within limit | Can cancel client-side work |
| Retry/backoff budget | How many attempts and how long before stopping | Prevents retry storms |
| Awaitility/JUnit deadline | Test observation wait limit | Does not control the token endpoint |
| Kafka eventual consistency | Outbox relay/consumer convergence | Separate deadline if test covers messaging |

Never call `Thread.sleep(60_000)` to test token expiration; inject a `Clock` in the token provider or return a short lifetime in a controlled test. For HTTP stubs, use delay/fault injection with deadlines to test timeouts; keep timeout tests separate from expiry tests.

### 15.2. Fixtures and Dynamic Ports

- Use WireMock dynamic ports to prevent port clashes during parallel CI runs.
- `@DynamicPropertySource` registers host/port URLs **before the Spring context creates HTTP clients**.
- Token caches must be reset/isolated between methods; `@DirtiesContext(AFTER_EACH_TEST_METHOD)` is straightforward though costly in startup time. Large suites can use test-scoped beans or dedicated reset hooks with clear ownership.
- If multiple classes share a static WireMock server, manage context caching so contexts never point to a stopped server.
- Never use real credentials to call production providers during pull request CI.
- Use unique test request IDs and correlation IDs so requests from other tests are never confused.

### 15.3. Controlled Concurrency Testing

When multiple requests need a new token simultaneously:

1. Expire the token provider deterministically via a controllable `Clock`, or have the stub reject the old token.
2. Use a barrier so calls start close together rather than using `sleep` to "create a race."
3. Assert no more than the policy's allowed token requests occurred; check partner attempts and business keys.
4. Ensure a late 401 from a request carrying old token A does not clear newly acquired token B.
5. Inspect database/provider stubs after all calls finish, not only thread completion.

Concurrency tests can be expensive and need not run on every PR, though they are appropriate for high-traffic systems or services that have experienced token renewal storms.

## 16. Common Mistakes

| Mistake | Consequence | Fix/Test |
| --- | --- | --- |
| Mocking `PartnerClient` when trying to test headers | Dropped headers still pass tests | HTTP server stub and request verification |
| Assuming client credentials use refresh tokens | Wrong OAuth grant/token storage | Distinguish re-authorization from refresh-token rotation |
| Putting client secret in Bearer header | Secret leak and wrong resource auth | Client auth at token endpoint; access token at resource |
| Forwarding inbound Authorization to arbitrary providers | Wrong audience or credential leak | Dedicated token per provider, allowlisted destinations |
| Catching every 401 and retrying infinitely | Token request storm, hides misconfiguration | Only `invalid_token` per policy, max once |
| Refreshing on 403 | Does not fix missing permissions, adds load | Fail/map `insufficient_scope` |
| Generating a new key when retrying POST | Duplicate reservations/charges | Keep idempotency key identical and verify provider contract |
| Asserting only method called once | Proves nothing about HTTP/headers | Verify real token requests and resource requests |
| Token expires on exact boundary with tight sleep | Clock/network flakiness | Injectable Clock, expiry skew |
| Every thread fetches a new token together | Refresh storm / rate limit | Single-flight/locking and concurrency tests |
| Clearing cache on token A's 401 when B is cached | Evicts valid fresh token | Compare-and-invalidate |
| Asserting outbound traceparent equals inbound byte-for-byte | Forbids valid child spans | Check trace ID/span relationship per instrumentation |
| Putting PII/secrets in baggage | Data leaks across services/collectors | Baggage allowlist, redaction |
| Treating correlation ID as auth | Spoofing/wrong authorization | Use auth tokens; correlation is for tracing only |
| Auto-following cross-host redirects | Can leak Authorization | Enforce redirect policy, allowlist hosts |
| Token stub returns 200 without matching headers | Overly loose stub masks defects | Strict stub matchers + verify request counts |
| Concluding PostgreSQL/Kafka finished on HTTP 201 | Misses transaction/async boundaries | Query DB after commit, dedicated Kafka tests |
| Using JUnit `@Transactional` to roll back live HTTP | Server data stays committed | Explicit cleanup by business key |
| Printing all HTTP headers on test failure | Leaks bearer/secrets in CI | Redacted diagnostics |
| Failing to distinguish timeout from 401 | Wrong retry branch | Separate fault injection for network vs. auth |

## 17. Hands-On Exercise: Payment Authorization Client

**Context:** `PaymentService` uses an external provider to authorize funds, authenticating via OAuth2 client credentials. Orders are saved in PostgreSQL; authorization outcomes update status to `PENDING_PAYMENT`, `AUTHORIZED`, or `FAILED`. An outbox event triggers the next workflow step once local state commits.

### 17.1. Exercise Contract

- `POST /payments/authorizations` sends `Authorization: Bearer <accessToken>`, `Idempotency-Key` equal to `paymentAttemptId`, `X-Correlation-Id`, and instrumentation-managed trace context.
- Token endpoint `POST /oauth/token` requires `grant_type=client_credentials`.
- 401 `Bearer error="invalid_token"` permits acquiring a new token and retrying **once** with the same `paymentAttemptId`.
- 403 `insufficient_scope` does not refresh.
- 429 and 503 follow a separate timeout/backoff/idempotency policy; do not treat as expired token.
- If a socket timeout occurs after sending the payment request, payment state is **uncertain** until reconciled; never assume the charge did not occur.
- Never log access tokens, secrets, or raw PAN/card data.

### 17.2. Test Matrix

| Case | Stub token | Stub payment | Assert HTTP and side effects |
| --- | --- | --- | --- |
| P01 — success | Token A, 3600s | 201 AUTHORIZED | Bearer A, paymentAttemptId, correlation; DB AUTHORIZED |
| P02 — reuse | Token A once | Two distinct payment intents | Token endpoint called once, distinct keys |
| P03 — refresh | A then B | 401 invalid_token → 201 | Two token calls; two payment calls; **same key** |
| P04 — retry still 401 | A then B | 401 → 401 | Stops at attempt 2, no loop |
| P05 — missing scope | A | 403 insufficient_scope | Token endpoint once; DB not falsely AUTHORIZED |
| P06 — wrong client secret | 400 invalid_client | Payment not called | Fails safely, secret not logged |
| P07 — rate limit | A | 429 Retry-After | No auto-refresh; timeout budget respected |
| P08 — uncertain timeout | A | Delay/connection reset | DB state UNKNOWN/PENDING + reconciliation |
| P09 — tracing | A | 201 | Trace ID/correlation across hops, no PII |
| P10 — concurrent expiry | Expired A | N requests | Prevents refresh storm, no duplicate charges |

### 17.3. Tasks

1. Use WireMock or MockWebServer to stand up the token endpoint and payment API on dynamic ports.
2. Use a real RestClient/WebClient and test exact `Authorization`, `Content-Type`, `Idempotency-Key`, and `X-Correlation-Id`.
3. Implement token renewal via client credentials or use Spring Security OAuth2 Client per chosen framework.
4. Write a test where token A gets 401 `invalid_token` and token B succeeds; verify **request counts** and **identical keys**.
5. Write tests for 403, `invalid_client`, and timeout; do not share one generic expected exception across all error categories.
6. Use PostgreSQL Testcontainers to inspect local state after the HTTP transaction; distinguish 201 authorized from 202 accepted.
7. If outbox/Kafka exists, verify the outbox in the DB first, then broker/consumer in a separate polling test.
8. Verify logs/diagnostics do not contain fake tokens like `access-A`, `it-secret`, or other credentials.
9. Design a rotation test if the provider supports refresh-token grant, but **do not** apply that flow to default client-credentials.
10. Document where a provider sandbox is needed to verify real scope, audience, mTLS, TTL, and idempotency.

### 17.4. Logical Flow

```text
receive payment authorization command
    -> validate business input, requestId
    -> get usable access token from authorized client
    -> POST /authorizations with Bearer + same idempotency key
    -> 201: record AUTHORIZED using DB transaction
    -> 401 invalid_token:
         invalidate rejected token only
         reacquire token
         retry once with SAME business key
         if still rejected: fail safely
    -> 403: fail authorization policy; NO token refresh
    -> 429/503: apply separate safe retry policy/budget
    -> timeout after send: mark UNKNOWN/PENDING, reconcile
    -> write outbox atomically with local state transition
    -> relay/consumer operate asynchronously afterwards
```

**Self-assessment questions:**

1. **How does an access token differ from a client secret?** An access token is accepted by the resource API per scope/audience; a client secret authenticates the application at the token endpoint and is never forwarded directly to the resource API.
2. **Must client credentials use a refresh token?** Not by default; typically a new access token is requested using the client credentials themselves.
3. **Why not refresh on every 401?** Because 401 can stem from wrong audience, issuer, credentials, or another policy; retry only per contract and matching challenge signals.
4. **Can 403 `insufficient_scope` be fixed by token renewal?** Usually no; it requires proper permissions/scope/registration.
5. **Why keep `Idempotency-Key` unchanged on retry?** So the provider recognizes the same operation intent and avoids duplicate side effects, if supported by the provider.
6. **Why can outbound `traceparent` differ from inbound?** Instrumentation may open a child span, changing the parent-id within the same trace.
7. **Does a passing WireMock test prove the real provider accepts the JWT?** No; it proves HTTP behavior against a contract stub.
8. **Why does an HTTP timeout not mean the provider did not charge?** The request may have been processed while the response was lost in transit.
9. **Why not log the bearer token to debug a 401?** Because anyone reading logs could reuse the token as a credential.
10. **When are PostgreSQL/Kafka integration tests needed?** When scope includes local transactions, outbox persistence, publishing, or consumer effects—not just outbound headers.

## 18. Pre-CI Checklist for External-Service Auth Tests

- [ ] I identified the grant flow: client credentials, authorization code + refresh token, token exchange, or API key.
- [ ] Token endpoint and resource endpoint have **separate base URLs/hosts**, configured and allowlisted.
- [ ] Tests use the real HTTP client without mocking the interceptor/filter under test.
- [ ] Token requests use the exact grant, client auth, content type, and scope per provider contract.
- [ ] Resource requests carry exact `Authorization: Bearer` tokens without duplicate schemes or leaked client secrets.
- [ ] Access tokens are cached until near expiry with skew, and clocks are tested deterministically.
- [ ] On 401 `invalid_token`, only the rejected token is conditionally invalidated, renewal follows policy, and retries are strictly bounded.
- [ ] 403/429/5xx/timeouts are not automatically treated as reasons to refresh tokens.
- [ ] Idempotency keys stay unchanged when retrying the same business intent, and the provider contract truly supports those semantics.
- [ ] Payload-mismatch replays and uncertain timeout outcomes have dedicated handling.
- [ ] Correlation IDs match the request/call chain; never used as auth or filled with PII.
- [ ] With distributed tracing, tests verify W3C trace relationships rather than byte-for-byte equality between outbound and inbound `traceparent`.
- [ ] No secrets/tokens/user PII are passed in baggage, tracestate, or query params.
- [ ] HTTP stubs enforce tight request matching and verify token/resource call counts.
- [ ] Stub dynamic ports and `@DynamicPropertySource` never point to production domains.
- [ ] Token caches, Spring context caches, and stub lifecycles are isolated across test methods/classes.
- [ ] HTTP connect/read timeouts, retry budgets, and JUnit/Awaitility deadlines are bounded.
- [ ] Provider timeouts are treated as **uncertain outcomes** when side effects may have occurred.
- [ ] When checking DB, PostgreSQL Testcontainers, committed fixtures, and post-response queries respect transaction boundaries.
- [ ] When checking Kafka/outbox, outbox rows are not treated as proof that the consumer processed the event.
- [ ] Cleanup deletes by `requestId`/business key rather than truncating/clearing shared resources.
- [ ] Auth errors/logs/traces never print `Authorization`, refresh tokens, passwords, or client secrets.
- [ ] Sandbox/provider tests use only authorized credentials/scopes and safe data.
- [ ] CI reports clearly record token issuance/reuse/renewal cases, attempt counts, correlation, and redacted error categories.
- [ ] Conclusions state the exact **tested boundary**: HTTP stub, Spring integration, sandbox, or full workflow.

## Key Takeaway

Testing an HTTP client against an external service must look beyond "the method was called": it must prove **real Authorization headers**, the access token acquisition flow, controlled **401 `invalid_token` → renew → retry** behavior, and continuity of **idempotency keys, correlation IDs, and distributed traces**. Never confuse access tokens with refresh tokens or client-credentials re-authorization, never refresh on every 4xx error, and never forward bearer tokens to untrusted hosts. Use **Spring TestContext, JUnit, and WireMock** to verify HTTP wire behavior; extend with **PostgreSQL/Kafka Testcontainers** when scope includes transactions, outboxes, and consumers. With isolated fixtures, dynamic endpoints, timeout budgets, and redacted logs, integration tests become far more reliable and secure in CI.
