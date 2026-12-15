# Testing Resource Servers with Opaque Tokens

## 1. Purpose and Scope

An opaque access token is a token whose contents the resource server cannot decode itself like a JWT. The token is typically an unguessable identifier string; the authorization server holds the state and provides an introspection endpoint so the resource server can query whether the token is still active, which subject/client it belongs to, and what permissions were granted. **Testing resource servers with opaque tokens** verifies the path from an HTTP request carrying a Bearer token, through authentication/introspection, to scope mapping and API access decisions.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson focuses on the trust model and token lifecycle: the resource server trusts introspection results only from the configured authorization server; the token must be valid, intended for the right recipient, and carry sufficient scope; revocation, caching, timeouts, and connection errors must be controlled. Integration tests must prove both permitted and rejected cases, while confirming that rejected requests produce no side effects when lacking permissions.

After this lesson, you will be able to:

- Explain the role of opaque access tokens and RFC 7662 Token Introspection.
- Configure Spring Security Resource Server to authenticate opaque tokens via introspection.
- Write authorization-layer tests using simulated principals and integration tests calling a simulated introspection endpoint.
- Test active/inactive tokens, missing scopes, wrong audiences, expiration, introspection timeouts, and client authentication errors.
- Evaluate the impact of introspection caching on token revocation latency.
- Protect client secrets, bearer tokens, and introspection data in tests, logs, and CI.

## 2. Opaque Tokens and the Introspection Flow

An opaque token does not carry a JWT payload that a resource server can trust and read on its own. The resource server sends the token to the authorization server's introspection endpoint over a protected connection. The authorization server authenticates the resource server, looks up the token state, and returns metadata. An RFC 7662 response typically contains the **active** field; fields such as **scope**, **client_id**, **sub**, **aud**, **iss**, **exp**, or **token_type** may appear depending on the issuer and configuration.

Illustrative example of an active response:

~~~json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "client_id": "orders-web",
  "sub": "user-184",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1795431600,
  "token_type": "Bearer"
}
~~~

This is simulated data to illustrate the structure, not a token or response used in a real environment. The resource server may only trust metadata received via authenticated introspection against the properly configured authorization server. Do not accept claims sent separately by the client in headers or bodies to replace introspection results.

### 2.1 Processing Flow

~~~mermaid
sequenceDiagram
    participant C as API Client
    participant R as Resource Server
    participant A as Authorization Server
    participant P as Protected API
    C->>R: Request + Bearer opaque token
    R->>R: Extract token, check configuration
    R->>A: POST introspection (token + client authentication)
    A->>A: Verify client, look up token state
    A-->>R: active + metadata (scope, sub, aud...)
    alt Token active and valid
        R->>R: Create Authentication, map authorities
        R->>R: Check audience and API policy
        alt Sufficient scope and data permissions
            R->>P: Execute business logic
            P-->>C: Success response
        else Missing scope or unauthorized
            R-->>C: 403 Forbidden (per contract)
        end
    else Token inactive or unverifiable
        R-->>C: Authentication failure
    end
~~~

Key trust points:

1. The client sends the token to the resource server; tokens must not be sent to arbitrary endpoints.
2. The resource server uses TLS and the configured client authentication mechanism to call the introspection endpoint.
3. The authorization server decides whether a token is active or inactive; the resource server must not guess status from the shape of the token string.
4. The resource server converts scopes from the verified response into authorities using an explicit mapping.
5. Endpoints still enforce audience/resource checks, data permissions, tenant isolation, and business rules per policy.

Introspection returning active does not automatically mean the token is permitted to call every API. For example, an active token whose audience is only **billing-api** is not valid for **orders-api**. Similarly, an active token with scope **orders.read** must not be allowed to cancel orders if the API requires **orders.cancel**.

## 3. Preparing the Test Contract

Before writing tests, define the acceptance criteria:

| Component | Contract to Define |
| --- | --- |
| Introspection URI | HTTPS endpoint belonging to a trusted authorization server |
| Client authentication | Basic, client assertion, or method configured by the system |
| Token | Opaque access token in test environment; do not use refresh tokens or ID tokens to call resource APIs |
| Active | Only tokens confirmed active by the issuer may proceed |
| Scope | Scope delimiter convention and mapping to authorities |
| Audience/resource | The resource server must verify the token is intended for the current API |
| Subject/client | Verified metadata used for principal and audit |
| Expiration | Check exp per contract; the issuer must also return active=false when expired |
| Cache | TTL, cache key, invalidation, and post-revocation behavior |
| Infrastructure errors | Timeouts, TLS failures, and 401/403/5xx from introspection must fail closed or follow an explicitly approved policy |

Not every authorization server returns every metadata field. Base tests on the actual introspection contract. If the resource server requires audience or issuer to protect trust boundaries, ensure the issuer returns those fields and the application checks them; do not assume the framework automatically validates every claim merely because the response contains them.

### 3.1 Minimum Test Matrix

| ID | Introspection / Request | Expected Result |
| --- | --- | --- |
| OP-01 | Missing Authorization header | 401 Unauthorized |
| OP-02 | Invalid Bearer token, issuer returns active=false | Unauthenticated; typically 401 |
| OP-03 | active=true, has read scope, calls read API | Passes authorization if audience and other policies are valid |
| OP-04 | active=true, missing required scope | 403 Forbidden per contract |
| OP-05 | active=true, similar but incorrect scope | Rejected |
| OP-06 | active=true, wrong audience | Rejected by audience validation |
| OP-07 | active=true, but exp has passed | Rejected per contract; issuer should return inactive |
| OP-08 | Introspection returns 401 due to misconfigured resource server auth | Do not grant access; report configuration error safely |
| OP-09 | Introspection timeout or 5xx | Do not grant access when unverified; respond per exception policy |
| OP-10 | Sufficient scope, but subject does not own resource | 403 or 404 per policy |
| OP-11 | Token revoked after being cached | Rejected within the committed cache/invalidation window |
| OP-12 | Introspection response missing or wrong type for scope | Do not grant authorities implicitly; handle per schema validation |

The statuses in the table represent common expectations; an API may standardize different responses. Infrastructure introspection errors specifically must not be conflated with inactive tokens. You may return 5xx/503 to signal dependency unavailability, or use the application's standard entry point; what is mandatory is that requests must never silently be granted access when the token cannot be verified.

## 4. Configuring Resource Server with Spring Security

Spring Security supports opaque tokens through its Resource Server configuration. Illustrative configuration:

~~~java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/orders/*/cancel")
                    .hasAuthority("SCOPE_orders.cancel")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
~~~

Endpoint and client configuration can be supplied via properties:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.internal/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

Secret values must come from a secret manager or protected environment variables. Do not commit secrets to source control, do not place real secrets in test fixtures, and do not print sensitive configuration to CI logs. In test environments, use dedicated synthetic credentials.

With Spring Security's default configuration, scopes in the principal are mapped to authorities prefixed with **SCOPE_**. For example, **orders.read** becomes **SCOPE_orders.read**. If the issuer uses a different claim, returns scopes as an array, or requires dedicated audience validation, configure an appropriate **OpaqueTokenIntrospector** instead of assuming the default mapping meets every requirement.

Example class checking audience using the introspection principal:

~~~java
import java.util.List;
import org.springframework.security.oauth2.core.OAuth2AuthenticationException;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

final class AudienceCheckingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        Object rawAudience = principal.getAttribute("aud");

        boolean matches = rawAudience instanceof String value
                && expectedAudience.equals(value);
        if (rawAudience instanceof List<?> values) {
            matches = values.contains(expectedAudience);
        }
        if (!matches) {
            throw new OAuth2AuthenticationException(
                    new OAuth2Error("invalid_token", "Audience is not accepted", null));
        }
        return principal;
    }
}
~~~

This is an illustrative example that must be adapted to the audience data type guaranteed by the issuer. Some systems return audience as a string, others as a list; do not blindly cast data without knowing the schema. If the application needs additional issuer, expiration, or tenant checks, perform them in the same validation layer per contract. Audience verification must be implemented explicitly and tested; do not rely on the default configuration example above to assume the framework does it automatically.

## 5. Fast Authorization Testing with Spring Security's opaqueToken()

Before testing real HTTP introspection, you can test the authorization layer using Spring Security test support. The **opaqueToken()** request post-processor creates a mock `Authentication` for testing; it does not call the authorization server. Thus, this approach is suitable for testing endpoints, authorities, and responses, but does not test the introspection protocol, client authentication, TLS, or real response mapping.

Example controller:

~~~java
@RestController
class OrderController {
    @GetMapping("/orders")
    List<String> listOrders() {
        return List.of("ORD-100");
    }

    @PostMapping("/orders/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable String id) {
        return ResponseEntity.noContent().build();
    }
}
~~~

Testing with MockMvc:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OpaqueTokenAuthorizationTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void allowsReadWithReadScope() throws Exception {
        mockMvc.perform(get("/orders")
                .with(opaqueToken()
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void rejectsCancelWhenOnlyReadScopeIsPresent() throws Exception {
        mockMvc.perform(post("/orders/ORD-100/cancel")
                .with(opaqueToken()
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void allowsCancelWithCancelScope() throws Exception {
        mockMvc.perform(post("/orders/ORD-100/cancel")
                .with(opaqueToken()
                    .authorities(new SimpleGrantedAuthority("SCOPE_orders.cancel"))))
            .andExpect(status().isNoContent());
    }
}
~~~

Depending on the Spring Security version, builder overloads may vary slightly; use the exact API of your project's dependency version. Because this test sets authorities directly, it does not prove that introspection responses are mapped to authorities properly. Add introspector tests and HTTP integration tests in the following sections.

## 6. Testing the Introspection Endpoint with Mock HTTP

To verify that the resource server actually calls introspection, use a mock HTTP server such as WireMock in tests. WireMock receives POST requests, checks client authentication, and returns RFC 7662 JSON. MockMvc still sends requests to the resource server within the same Spring application, while introspection travels over real HTTP to WireMock.

### 6.1 Test Dependencies

Example Maven dependency (choose a version compatible with your project's Spring Boot/Spring Security version):

~~~xml
<dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <scope>test</scope>
</dependency>
~~~

If the project manages dependencies via a BOM, prefer the BOM-managed version. Do not upgrade framework versions solely to run this example.

### 6.2 Starting WireMock and Configuring Properties

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class OpaqueTokenHttpIntegrationTest {
    static final WireMockServer introspectionServer =
            new WireMockServer(options().dynamicPort());

    static {
        introspectionServer.start();
    }

    @AfterAll
    static void stopServer() {
        introspectionServer.stop();
    }

    @DynamicPropertySource
    static void resourceServerProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> introspectionServer.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-resource-server");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
    }
}
~~~

In an actual test suite, ensure WireMock has started before Spring creates the application context. The static initializer block above does that before `DynamicPropertySource` supplies the URL. If the context is cached across test classes, do not stop the server while the context is still being reused; a JUnit extension or shared test resource can manage the lifecycle.

### 6.3 Stubbing Active Responses and Verifying Requests

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenHttpIntegrationTest {
    @Autowired
    MockMvc mockMvc;

    @Test
    void introspectsOpaqueTokenAndAllowsRead() throws Exception {
        introspectionServer.stubFor(post(urlEqualTo("/introspect"))
            .withBasicAuth("orders-resource-server", "test-only-secret")
            .withRequestBody(containing("token=opaque-read-token"))
            .willReturn(okJson("""
                {
                  "active": true,
                  "sub": "user-184",
                  "client_id": "orders-web",
                  "scope": "orders.read",
                  "aud": ["orders-api"],
                  "exp": 1795431600
                }
                """)));

        mockMvc.perform(get("/orders")
                .header("Authorization", "Bearer opaque-read-token"))
            .andExpect(status().isOk());

        introspectionServer.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withBasicAuth("orders-resource-server", "test-only-secret"));
    }
}
~~~

This is a skeleton to merge into the test class from the previous section; in real code, do not declare two classes with the same name. Ensure static WireMock imports match the package of the chosen version. Introspection request bodies are typically form-URL-encoded; do not depend on field ordering in the body when writing matchers. The example uses synthetic token values, not real credentials.

Testing an active response with read scope alone is insufficient. Also stub an active response lacking the required scope and confirm the API rejects it:

~~~java
introspectionServer.stubFor(post(urlEqualTo("/introspect"))
    .withBasicAuth("orders-resource-server", "test-only-secret")
    .withRequestBody(containing("token=opaque-read-only"))
    .willReturn(okJson("""
        {
          "active": true,
          "sub": "user-184",
          "scope": "orders.read",
          "aud": ["orders-api"],
          "exp": 1795431600
        }
        """)));

mockMvc.perform(post("/orders/ORD-100/cancel")
        .header("Authorization", "Bearer opaque-read-only"))
    .andExpect(status().isForbidden());
~~~

This test proves the resource server does not mistake **active=true** for "permitted to perform every action." The token authenticated successfully but lacks the **SCOPE_orders.cancel** authority, so the endpoint is denied.

### 6.4 Testing Inactive Tokens and Missing Bearer Tokens

An inactive response is typically minimal:

~~~json
{"active": false}
~~~

For an inactive token, the resource server must reject authentication and not execute business controllers. For requests missing an Authorization header, the resource server generally does not call introspection because there is no token to inspect; verify that no introspection request is issued if that is the architecture's expectation.

Never return the raw introspection response to the client. Information such as subject, client ID, scope, issuer, and expiration is strictly for internal authorization decisions or policy-compliant auditing.

## 7. Testing Audience, Expiration, and Invalid Introspection Data

### 7.1 Wrong Audience

An active opaque token might still have been issued for a different resource. If **orders-api** accepts only audience **orders-api**, a response with **aud=["billing-api"]** must be rejected.

Tests must confirm:

- Introspection returns active=true.
- The audience does not contain the current resource server.
- The audience validator rejects before the controller executes.
- No side effects occur and the response does not leak sensitive metadata.

Do not assume Spring Security automatically checks audience in every opaque token configuration. If audience is a system security boundary, implement an explicit validator/introspector and test it.

### 7.2 Expiration

The authorization server usually uses `exp` to determine whether a token is still valid and returns **active=false** after expiration. The resource server may also check `exp` in the principal if required by contract. Do not rely on an expiration time supplied by the client. In tests, use a fixed past timestamp and verify that the issuer stub returns inactive or the validator rejects it.

When using timestamps in tests, avoid hardcoding a timestamp tied to the execution date if you want repeatable tests. You can derive timestamps from a fixed `Clock` in tests, or set an unmistakably expired value. Clock synchronization across systems is a critical operational requirement.

### 7.3 Missing, Mistyped, or Empty Scope

Introspection may return scopes as a string:

~~~json
{"active":true,"scope":"orders.read orders.cancel"}
~~~

If the issuer guarantees `scope` is a string, a response where `scope` is an object or number must be rejected or handled per defined schema rules. Never silently convert parse errors into an empty permission set and still let requests pass. An empty scope may represent an active token with zero granted permissions; requests requiring specific scopes must still be rejected.

Check matches against scopes split into complete authorities. Do not use substring matching like "scope string contains orders.read" if that approach could falsely match **orders.read.admin** or **not-orders.read**.

## 8. Testing Introspection Errors and Fail-Closed Behavior

Failures to simulate:

| Error | What to Check |
| --- | --- |
| HTTP 401/403 | Misconfigured resource server client or lost introspection permission; do not grant access |
| HTTP 429 | Handle rate limits, backoff, and alerting; do not loop requests infinitely |
| HTTP 500/503 | Dependency failure; requests must not authenticate successfully on error |
| Timeout | Finite timeout configured; do not hold threads/requests indefinitely |
| DNS/TLS/connect failure | Do not bypass verification; emit safe metrics/logs |
| Malformed JSON or response missing active | Do not default to active |
| Overly slow response | Monitor latency and protect resource server capacity |

**Fail-closed** means that when a token cannot be verified, the system does not grant access based on guesswork or untrusted metadata. The specific HTTP response may be 401, 503, or a standardized code; choose according to the application's contract and exception handling. Do not turn a timeout into `403 insufficient_scope`, because scope has not been verified.

Timeout testing can use WireMock delays or faults. Configure HTTP client timeouts in the resource server settings so tests do not hang. Verify response time stays bounded, requests do not enter business logic, and operational signals detect the dependency failure.

Never log raw tokens when recording introspection failures. Safe logs may include request/correlation ID, endpoint service name, latency, upstream status, reason code, and a protected token fingerprint if allowed by policy.

## 9. Introspection Caching and Token Revocation

Introspection lets the authorization server reflect centralized token status, yet caching can delay revocation enforcement. For example, if the resource server caches **active=true** for 60 seconds and the authorization server revokes the token at second 10, the resource server may keep accepting the token until the cache expires or is invalidated.

Cache design must define:

- Caching by token fingerprint (do not store raw tokens as cache keys unless necessary).
- TTL not exceeding the token's remaining lifetime and aligned with risk level.
- Dedicated TTL for negative/inactive caching; avoid blocking newly issued tokens.
- Invalidation on revocation events if supported by the system.
- Size limits and protection against cache pollution from random tokens.
- Behavior when the cache backend fails; never treat stale data arbitrarily as still trustworthy.

Cache test matrix:

| Step | Action | Expectation |
| --- | --- | --- |
| 1 | First request with active token | Calls introspection; caches result per policy |
| 2 | Repeat request before TTL | Uses cache without calling issuer if cache hits are designed |
| 3 | Revoke token at authorization server | Issuer state flips to inactive |
| 4 | Request before cache expires | Outcome matches committed revocation latency/invalidation SLA |
| 5 | Invalidation occurs or TTL expires | Resource server calls introspection again |
| 6 | Subsequent request | Inactive token is rejected |

Do not claim revocation takes effect immediately unless the system uses push invalidation or checks status on every request. Document the revocation latency bound and pick a TTL matching token risk. For privileged operations, a short TTL or no caching may be preferable; weigh this against load on the authorization server.

## 10. Data Security and Test Reliability

An opaque token is still a bearer credential: anyone holding the token can use it within its permissions and lifetime unless sender-constrained. Therefore:

- Never write tokens to logs, test reports, exceptions, screenshots, or CI artifacts.
- Never use production access tokens or production client secrets in tests.
- Use synthetic tokens with appropriate entropy or test-environment-only fixtures; do not reuse tokens across environments.
- Protect introspection client credentials and grant only the required introspection permissions.
- Use TLS when the resource server calls the authorization server; verify certificates and hostnames per configuration.
- Restrict access to the introspection endpoint; do not expose it publicly for anyone to look up tokens.
- Never return full introspection responses or metadata to API clients.
- Use synthetic test data for subjects/clients; minimize PII in reports.

When correlation is needed in logs, use event/request IDs or a key-managed HMAC fingerprint. Fingerprints can also correlate activity, so restrict their access and retention. Do not use plain SHA-256 for tokens whose entropy/format is not guaranteed; keyed HMAC reduces guessing risk and requires key version management.

## 11. Organizing the Test Suite by Layer

Do not cram every check into a slow end-to-end test. You can split them as follows:

| Layer | Component | Goal |
| --- | --- | --- |
| Unit | Audience validator, scope mapper, policy | Test pure logic and schema handling |
| Web/security slice | MockMvc + opaqueToken() | Test endpoints and authorities |
| Introspector test | OpaqueTokenIntrospector with HTTP stub | Test parsing, active check, client authentication, and mapping |
| Application integration | Spring context + WireMock + MockMvc | Test filter chain, HTTP introspection, and API |
| End-to-end | Real test authorization server + resource server | Test cross-system configuration and token lifecycle |
| Resilience | Timeout, 429, 5xx, cache/revoke | Test infrastructure failures and risk bounds |

Layers can share test fixtures, provided it stays clear which tests call a real issuer and which only simulate principals. On test failure, reports should capture endpoint, scenario type, upstream status, API status, latency, and correlation ID. Never print tokens or client secrets.

## 12. Complete Scenario Example

An order management application uses **orders-api** as its resource server. The authorization server issues an opaque access token to **orders-web**. Reading orders requires **orders.read**; canceling orders requires **orders.cancel**. The fixture token starts active, with audience **orders-api** and scope **orders.read**.

Scenario:

1. Send GET to list orders with the read token. Introspection returns active=true and scope **orders.read**; the API returns success.
2. Send POST to cancel an order with the same token. Introspection confirms the token is active, yet policy requires **orders.cancel**; the API returns 403 and the order state does not change.
3. Use an active token with scope **orders.cancel** and audience **orders-api**. The API passes the scope check; the final outcome depends on order ownership and business state.
4. Change the first token's introspection response to active=false. The API rejects authentication; the controller does not run.
5. Change the audience to **billing-api**. The audience validator rejects even though active=true and scope matches.
6. Force an introspection timeout. The resource server denies access, the request completes per exception policy, and a dependency failure signal is emitted.
7. Cache an active token and then revoke it at the issuer. Verify how long the token remains accepted matches the committed TTL/invalidation SLA.

Test results must prove: the resource server only uses metadata from trusted introspection; active tokens must still pass audience, scope, and data policies; when verification fails, the API prevents business logic execution.

## 13. Completion Checklist

- [ ] Introspection URI and client authentication are properly configured for the test environment.
- [ ] No real client secrets or opaque tokens are stored in source control/CI.
- [ ] Requests without tokens and with inactive tokens are tested.
- [ ] Active tokens with sufficient scope and active tokens missing scope are tested.
- [ ] Wrong audience, expiration, and missing/mistyped introspection fields are tested.
- [ ] Client authentication failures, timeouts, 429, and 5xx are tested.
- [ ] Scope-to-authority mapping is verified.
- [ ] Rejected requests are confirmed to produce no side effects or downstream calls.
- [ ] Cache hits/misses, TTL, invalidation, and revocation latency are tested.
- [ ] Introspection failures never fall back to granting access by default.
- [ ] Logs/reports contain no raw tokens, Authorization headers, or secrets.
- [ ] Tests using mock `opaqueToken()` are distinguished from tests calling real HTTP introspection.

## References

- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection protocol, endpoint protection requirements, and the active field.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending access tokens as Bearer and handling resource access errors.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, scopes, client authentication, and the token endpoint.
- **RFC 8693 — OAuth 2.0 Token Exchange:** issuing new tokens with different audience/scope contexts.
- **Spring Security Reference — OAuth 2.0 Resource Server, Opaque Token:** configuring introspection and mapping scopes to authorities.
- **Spring Security Reference — Testing OAuth 2.0:** request post-processors for JWT and opaque tokens in testing.

A secure resource server using opaque tokens must verify token state through a trusted authorization server, enforce audience and scope per contract, handle dependency errors by failing closed when unverified, and bound the impact of caching on revocation. A strong integration test suite reproduces these conditions over HTTP introspection and proves that APIs do not execute business logic when tokens fail policy checks.
