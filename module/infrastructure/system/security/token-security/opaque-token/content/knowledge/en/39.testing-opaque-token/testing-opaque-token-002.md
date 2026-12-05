# Testing Inactive Tokens

In an **OAuth 2.0** system using **opaque access tokens**, the Resource Server (RS) usually cannot read a token directly to know whom it belongs to, what scopes it has, or whether it is still valid. The RS verifies the token via the **Authorization Server (AS)** using **RFC 7662 Token Introspection**. When the AS returns `{"active":false}`, this is an important conclusion: **the RS must not accept that credential for the current request**. However, merely testing that the `introspect(...)` method throws an exception is **not enough**. A bug in the Spring Security filter chain, cache, audience policy, or gateway can still create a fake principal, allow the controller to run, or return an ambiguous response.

**Testing inactive tokens** must verify end-to-end: the AS responds per standard, the introspector classifies accurately, the Spring Authentication pipeline rejects the token, the HTTP API returns **401 `invalid_token`** when appropriate, no sensitive credentials are logged or shared, no business side effects are created, and stale caches or AS outages do not turn into **fail-open**.

This lesson belongs to the **Testing opaque token** chapter in the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, with learning scope covering: distinguishing opaque tokens and JWTs, Resource Server validity verification via introspection, scope, audience, expiration, revocation, caching, and fault tolerance to design secure systems. The focus here is **testing inactive tokens**, not re-teaching all of OAuth. Examples use **Spring Security Servlet/MVC**, Spring Boot, JUnit 5, MockMvc, and WireMock; verify dependencies/APIs against your project version. There are no additional SPECIAL_NOTE constraints.

> **Invariant to test:** If the AS returns `active:false` in a valid introspection query from an authorized caller, **no valid `Authentication` is created from that token**; the protected endpoint must reject it, typically **401 with Bearer `invalid_token`**. Conversely, an AS timeout, TLS error, or HTTP 401 caused by the RS's own wrong credential means **no token verdict**, and must not be fabricated into `active:false` or a “user token revoked” conclusion.

## 1. Learning objectives and “passing test” criteria

After this lesson, learners can:

1. Explain accurately `active:false` per RFC 7662, distinct from the introspection **HTTP status 200**.
2. Build a token fixture set for **unknown, expired, revoked, visibility-denied, and not-yet-valid** tokens per the AS contract.
3. Unit test `OpaqueTokenIntrospector` and `OpaqueTokenAuthenticationProvider` when encountering `BadOpaqueTokenException`.
4. Verify a **real Bearer header through the Spring Security filter chain**, instead of only mocking a principal.
5. Use an AS stub to test `POST /introspect`, RS caller authentication, form body, and `active:false` response.
6. Distinguish 401 `invalid_token` from **400 `invalid_request`**, **403 `insufficient_scope`**, and **5xx/503 verification unavailable**.
7. Test that **no business side effects are created** when a token is inactive, including cache/concurrency/gateway faults.
8. Design revocation/TTL, negative caching, multi-resource, sender-constrained token, and AS outage tests.
9. Integrate negative tests and privacy assertions into CI, without using raw production credentials.

**Minimum pass criteria** are not just `HTTP status == 401`. You must simultaneously verify:

- **Right test cause**: the AS stub actually returned `active:false` for the submitted token, not a 401 caused by a wrong route or AS credential.
- **Right public contract**: Bearer challenge, no leakage of the token or internal AS errors.
- **Right security outcome**: no valid principal created, no business logic/data writes executed.
- **Right dependency boundaries**: the AS was called with the right issuer and RS caller, and caching does not serve stale positive entries beyond policy.

## 2. RFC 7662: what is an inactive token?

Valid introspection query:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-test-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_test_T_UNKNOWN&token_type_hint=access_token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

**HTTP 200 at the AS means the introspection query was processed successfully at the protocol level; the token is still inactive.** The `active` field is a **required Boolean** in an RFC 7662 response. A response containing `"active":"false"` (string) or missing the `active` field is **not** a valid response for the application to interpret arbitrarily.

Per **RFC 7662 section 2.2**, the AS returns `active:false` when the token:

- is no longer `active` according to AS state;
- **does not exist at that AS**;
- or **the calling Resource Server is not permitted to introspect that specific token** even though the introspection request is valid and authenticated.

**`active:false` intentionally does not distinguish the cause.** The RS/client cannot definitively infer whether the token was revoked, expired, or unknown; the AS should limit detail disclosure. The test method can know the cause because **test fixtures** create the token/AS state, yet the **public response** should not disclose those details.

## 3. AS HTTP 200 `active:false` differs from AS HTTP 401 and RS HTTP 401

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /api/orders/42 + Bearer T_UNKNOWN
    RS->>AS: POST introspect(T_UNKNOWN) + RS credentials
    AS-->>RS: HTTP 200 {"active":false}
    RS-->>C: HTTP 401 Bearer invalid_token
    Note over RS,AS: Một test độc lập khác
    C->>RS: GET /api/orders/42 + Bearer T_UNKNOWN
    RS->>AS: POST introspect + RS credential SAI
    AS-->>RS: HTTP 401 Unauthorized
    Note over RS: Không có verdict về token T_UNKNOWN
    RS-->>C: Dependency error; 503 nếu custom mapping
```

| 401 location | Credential involved | Interpretation | Expected test |
| --- | --- | --- | --- |
| **Client → RS: 401** | Client's Bearer access token | Token is not accepted by RS as a credential or credential is missing | Bearer challenge and no access granted |
| **RS → AS: HTTP 401** | RS's introspection client secret/mTLS or caller bearer credential | **RS's** caller authentication failed | Do not interpret as user token inactive |
| **AS → RS: HTTP 200 `active:false`** | Token being introspected | AS does not recognize the token for the caller | RS rejects; usually 401 `invalid_token` |
| **AS → RS: HTTP 5xx/timeout** | Verification dependency | **No verdict** on the token | Fail closed, dependency error |

**This is a mandatory differentiation test.** If AS 401 due to a wrong RS client secret causes the system to return `401 invalid_token` to every OAuth client, users may be forced into mass refresh/login loops without fixing the root issue.

## 4. Reasons a token is inactive: fixtures know, API does not disclose

| Synthetic fixture | Test AS state | Expected introspection | Public outcome |
| --- | --- | --- | --- |
| `T_UNKNOWN` | AS never issued the token | `200 {"active":false}` | 401 invalid_token |
| `T_REVOKED` | AS committed revoke/grant invalidation | `200 {"active":false}` | 401 invalid_token |
| `T_EXPIRED` | Validity period has ended | `200 {"active":false}` | 401 invalid_token |
| `T_SUSPENDED` | AS policy blocks/suspends grant or token | `200 {"active":false}` if AS profile specifies | 401 invalid_token |
| `T_FUTURE` | Token has not reached `nbf`, if AS supports it | `200 {"active":false}` per AS contract | 401 invalid_token |
| `T_OTHER_CALLER` | Token exists yet RS caller is not allowed to see it | `200 {"active":false}` per RFC 7662 when query valid | 401, do not disclose reason |
| `T_ACTIVE` | Valid, right audience/scope | `200 {"active":true,...}` | Continue authorization |
| `T_ACTIVE_WRONG_AUD` | AS active, `aud=billing-api` at Orders | AS may return true + other aud | Orders rejects, usually 401 |
| `T_ACTIVE_NO_SCOPE` | AS active, right aud yet missing scope | `200 active:true` | 403 if operation requires scope |
| `T_AS_UNAVAILABLE` | AS timeout/5xx | **No valid introspection verdict** | Dependency unavailable, no principal created |

**Note on `T_FUTURE`/`T_SUSPENDED`:** RFC 7662 does not mandate that an AS have a specific state named “suspended”, nor that any token type must have `nbf`. Fixtures must **follow the AS profile**. Do not infer production state from synthetic token names.

## 5. Path of an inactive token in Spring Security

```mermaid
flowchart TD
    H["Authorization: Bearer T_INACTIVE"] --> F["BearerTokenAuthenticationFilter"]
    F --> RES["BearerTokenResolver"]
    RES --> PROVIDER["OpaqueTokenAuthenticationProvider"]
    PROVIDER --> IN["OpaqueTokenIntrospector"]
    IN --> AS["AS /introspect"]
    AS --> ACTIVE{"active?"}
    ACTIVE -- "false" --> BAD["BadOpaqueTokenException"]
    BAD --> INVALID["InvalidBearerTokenException"]
    INVALID --> EP["BearerTokenAuthenticationEntryPoint"]
    EP --> HTTP["HTTP 401 + WWW-Authenticate\nBearer invalid_token"]
    ACTIVE -- "true" --> POLICY["aud/exp/scope/object policy"]
    AS -- "timeout / 5xx" --> UNAV["OAuth2IntrospectionException\nAuthenticationServiceException"]
    UNAV --> D["Custom unavailable response\nno Authentication"]
```

**Classes to know** on the Servlet stack:

| Class/interface | Test role |
| --- | --- |
| `BearerTokenAuthenticationFilter` | Extracts Bearer credential from the HTTP request |
| `DefaultBearerTokenResolver` | Parses header; malformed credentials belong to a different test from inactive |
| `OpaqueTokenAuthenticationProvider` | Calls introspector and creates `BearerTokenAuthentication` if valid |
| `OpaqueTokenIntrospector` | Seam point to fake/mock AS result in unit/component tests |
| `SpringOpaqueTokenIntrospector` | Implementation performing HTTP introspection (API varies by version) |
| `BadOpaqueTokenException` | Inactive/invalid token from the introspector |
| `InvalidBearerTokenException` | Authentication error thrown by the provider when token is invalid |
| `BearerTokenAuthenticationEntryPoint` | Produces the corresponding Bearer challenge/401 |
| `OAuth2IntrospectionException` | General introspection failure, distinct from `BadOpaqueTokenException` and must be classified |
| `AuthenticationServiceException` | Verification dependency failure after mapping in the provider |

**Do not test solely by asserting exception messages.** Spring Security versions can change messages; the important contract is **exception type, HTTP status/challenge, and no access granted**.

## 6. Do not confuse unit tests with end-to-end tests

| Test level | Action | Proves | Does not prove |
| --- | --- | --- | --- |
| **Unit introspector decorator** | Fake delegate throws `BadOpaqueTokenException` | Wrapper preserves the right error type | HTTP AS, Spring filter |
| **Unit provider** | Use `OpaqueTokenAuthenticationProvider` with fake introspector | Conversion to `InvalidBearerTokenException` | Real HTTP 401 |
| **Spring component/MockMvc** | Bearer HTTP header, real filter chain, fake introspector bean | Inactive request is blocked in Spring | Real AS protocol |
| **AS-stub integration** | WireMock/MockWebServer returns HTTP 200 active:false | Form POST, RS credentials, parsing, chain, challenge | Production AS/token store |
| **AS contract/staging** | Test issuer issues/revokes real token in permitted environment | Real AS state transition | All production regions/replicas |
| **Gateway/E2E** | Send request through gateway/CDN/backend | Routing, challenge preservation, cache behavior | Security conditions not asserted |
| **Fault/chaos** | AS timeout, Redis down, revoke race | Fail-closed and fault tolerance | Scope/object semantics if untested |

**Spring Security Test `with(opaqueToken())` injects a fake Authentication into the test request**; it is good for authorization tests **after authentication** yet **does not prove** AS returning `active:false` maps to HTTP 401. To test inactive, you must send **HTTP `Authorization: Bearer T_INACTIVE`** through the real pipeline.

## 7. Defining test fixtures and ensuring reproducibility

A test suite should have a set of synthetic tokens and independent behaviors:

```yaml
scenario: opaque-token-inactive
resourceServer: orders-api
asIntrospectionEndpoint: http://127.0.0.1:18080/introspect
testCases:
  - token: T_UNKNOWN
    asHttpStatus: 200
    asBody: {"active": false}
    expectedResourceStatus: 401
    expectedBearerError: invalid_token
  - token: T_REVOKED
    asHttpStatus: 200
    asBody: {"active": false}
    expectedResourceStatus: 401
    expectedBearerError: invalid_token
  - token: T_ACTIVE
    asHttpStatus: 200
    asBody:
      active: true
      aud: orders-api
      scope: orders.read
      sub: user-42
    expectedResourceStatus: 200
  - token: T_AS_UNAVAILABLE
    asHttpStatus: 503
    expectedResourceStatus: 503
    expectedErrorPolicy: verification_unavailable
```

This is an **illustrative test-specification YAML**, not a standard Spring Boot, WireMock, or RFC 7662 format. Each case needs to map to a stub with a **dedicated token matcher**; do not stub every request to return active:false, as that cannot distinguish valid from invalid tokens.

**Test data must not be production tokens**. Do not use real users' active tokens; do not store production client secrets in source, snapshots, or CI artifacts.

## 8. HTTP invariants to assert for inactive tokens

A request:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer T_INACTIVE
Accept: application/json
```

Expected response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Assertions to include:**

1. Status **401** per Bearer resource server policy.
2. Header **`WWW-Authenticate`** contains **`Bearer`** and `error="invalid_token"` when a token was submitted yet rejected.
3. No business success response generated; controller is not invoked if authentication fails.
4. No token, `sub`, `client_id`, AS response payload, or client secret in error headers/body.
5. If a JSON body is present, it **does not replace** `WWW-Authenticate`.
6. `Cache-Control: no-store` is a preventive header against caching authentication info; if the project requires it, test it explicitly rather than assuming the framework adds it.
7. A real request was sent to the right AS stub or valid cache, not rejected due to a non-existent route.

**Do not apply every assertion to every case:** a request **without a token** should carry a Bearer challenge yet per RFC 6750 **SHOULD NOT include the `invalid_token` error code**; if authenticated yet lacking scope, the response is typically **403** rather than 401.

## 9. Separating 401 for inactive from 400 malformed and 403 insufficient scope

| Input | Expected result | Which part should be tested? |
| --- | --- | --- |
| No Authorization | 401 Bearer challenge, usually no error | Missing credential |
| Authorization Bearer `T_INACTIVE` | 401 `invalid_token` | AS token-state verdict |
| Malformed token at HTTP transport | 400 `invalid_request` or status per strict resolver | Parsing, not necessarily calling AS |
| Two Authorization headers | Reject ambiguous credentials | Gateway + Servlet resolver |
| Active token yet wrong `aud` | Reject token for resource (usually 401) | Audience guard, do not confuse with inactive |
| Active token, right aud, missing scope | 403 `insufficient_scope`/403 | Authorization handler |
| Active token/sufficient scope yet different tenant object | 403/404 per business policy | Object authorization |
| AS HTTP 401 (wrong RS Basic) | Do not create principal; dependency error | Caller auth vs user token state |
| AS timeout/5xx | No verdict; dependency unavailable | Fail-closed and error mapping |

**Inactive tests must lock down the exact cause**: use an AS stub returning `200 active:false` and verify the AS request occurred. If a test expects 401 yet the app actually returned 401 for a missing Bearer token because the gateway stripped the header, that test **does not prove introspection functionality**.

## 10. Unit testing OpaqueTokenIntrospector: preserve BadOpaqueTokenException

When writing a custom `OpaqueTokenIntrospector` (audience decorator, caching, audit, resilience), a severe anti-pattern is catching all exceptions and returning a default principal. First, test the policy that the wrapper **does not swallow inactive errors**.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InactiveIntrospectorDecoratorTest {

    @Test
    void inactiveTokenMustBeRejectedNotConvertedToAnonymousPrincipal() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new BadOpaqueTokenException("Inactive token");
        };
        // Decorator thật của dự án nên được thay vào đây.
        OpaqueTokenIntrospector underTest = token -> delegate.introspect(token);

        assertThrows(BadOpaqueTokenException.class,
            () -> underTest.introspect("T_INACTIVE"));
    }

    @Test
    void unknownAsFailureMustNotBecomeBadOpaqueToken() {
        OpaqueTokenIntrospector delegate = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        OAuth2IntrospectionException failure = assertThrows(
            OAuth2IntrospectionException.class,
            () -> delegate.introspect("T_UNVERIFIED"));

        assertFalse(failure instanceof BadOpaqueTokenException);
    }
}
```

This is a **method-illustrating unit test**, not testing a specific decorator since `underTest` currently just forwards. With a real decorator, replace `underTest` with the production instance and assert **the wrapper does not turn `BadOpaqueTokenException` into a successful principal**.

### If a cache decorator exists

Additional tests:

- `T_INACTIVE` → may negative cache briefly per policy, **never positive cache**.
- AS timeout → **do not store `active:false`** in the negative cache.
- Positive cache key `T1` must not serve the principal of `T2` sharing `sub`.
- Expired-TTL cache record → must not return principal; must query AS or fail-closed if AS outage.
- Malformed or `exp`-expired cache value → must not create principal.

## 11. Unit testing OpaqueTokenAuthenticationProvider: exception mapping

Spring Security typically uses `OpaqueTokenAuthenticationProvider` to convert introspection results into an Authentication. The test below separates invalid tokens from service failures.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class InactiveOpaqueTokenProviderTest {

    @Test
    void badOpaqueTokenBecomesInvalidBearerToken() {
        OpaqueTokenIntrospector inactive = token -> {
            throw new BadOpaqueTokenException("AS says inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(inactive);

        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_REVOKED")));
    }

    @Test
    void asFailureMustNotMasqueradeAsInvalidUserToken() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS unavailable");
        };
        var provider = new OpaqueTokenAuthenticationProvider(unavailable);

        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_ACTIVE_UNKNOWN")));
    }
}
```

**Why is provider unit testing useful?** `BadOpaqueTokenException` is a **subclass of `OAuth2IntrospectionException`**, not directly an `AuthenticationException`. The provider maps errors into the Spring Authentication pipeline. If you write a custom provider and catch the parent before the subclass, an invalid token can be classified as an outage, or vice versa.

**Limitation:** provider unit tests **do not prove HTTP 401/`WWW-Authenticate` header**. To know the real client outcome, use MockMvc with a Bearer HTTP header and the filter chain.

## 12. Spring Boot configuration: an RS actually checking opaque tokens

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**This is configuration for a Servlet Resource Server**. `client-id`/`client-secret` are the credentials the RS uses to authenticate at the AS introspection endpoint, **distinct from** the OAuth client (e.g., `sales-portal`) holding the access token. Do not put secrets in logs/CI snapshots.

An example SecurityFilterChain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ cho Bearer-only API không xác thực bằng browser cookie.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**What this configuration does not solve on its own:**

- The Resource Server needs to check **`audience`** per policy (and issuer/exp/binding as needed).
- `hasAuthority("SCOPE_orders.read")` does not check the **owner/tenant** of the order.
- `csrf.disable()` is only appropriate when the API truly has no browser cookie credentials; do not apply mechanically to BFF/session-cookie endpoints.
- `anyRequest().denyAll()` prevents new routes from accidentally becoming public; tests must know the tested endpoint matches the intended matcher.

## 13. MockMvc running the real filter chain with a fake introspector

One way to test **HTTP 401 for an inactive token** without an AS network call is to define a test `OpaqueTokenIntrospector` bean. Spring Boot example:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(InactiveTokenHttpTest.FakeIntrospection.class)
class InactiveTokenHttpTest {

    @Autowired MockMvc mvc;

    @TestConfiguration
    static class FakeIntrospection {
        @Bean @Primary
        OpaqueTokenIntrospector syntheticIntrospector() {
            return token -> {
                if ("T_ACTIVE".equals(token)) {
                    return new DefaultOAuth2AuthenticatedPrincipal(
                        "user-42",
                        Map.of("sub", "user-42", "aud", "orders-api",
                               "scope", "orders.read"),
                        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
                }
                throw new BadOpaqueTokenException("Invalid access token");
            };
        }
    }

    @Test
    void inactiveTokenGets401BearerInvalidToken() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header(HttpHeaders.AUTHORIZATION, "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")))
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("invalid_token")));
    }

    @Test
    void missingTokenGetsChallengeWithoutInvalidTokenReason() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")));
        // Bổ sung assertion rằng challenge KHÔNG có invalid_token
        // nếu API theo RFC 6750 SHOULD NOT công bố error khi thiếu token.
    }
}
```

**Conditions for the test to be meaningful:**

1. The test context must load the **Spring Security filter chain**; `@AutoConfigureMockMvc`/Spring Security Test must be properly integrated.
2. The fake bean must actually be used by the filter chain. If the application calls `.introspector(explicitBean)` in the DSL, `@Primary` may **not override** it; wiring/integration assertions are needed.
3. The URL `/api/orders/42` must belong to a protected matcher, with test fixtures/domain ready.
4. The active case must **not bypass audience checks**, and the API object fixture may deny even when authentication succeeds. Separate scope/object checks into another suite.
5. Do not use `with(opaqueToken())` in tests intended to prove 401.
6. This fake test **does not prove AS protocol parsing**; section 15 uses a real HTTP AS stub.

## 14. 401 is meaningless if the controller still executes

A dangerous test:

```java
// Quá yếu: chỉ nhìn status, không chứng minh business không chạy.
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer T_INACTIVE"))
    .andExpect(status().isUnauthorized());
```

For read endpoints, verify the **controller/service repository is not invoked**; for write endpoints (POST transfer, approve, delete), verify **no side effects occur**. You can use a `@SpyBean`/test recorder, a fake domain service with a counter, or inspect the test DB state after the request:

```java
// Fragment minh họa với test-only service spy đã được inject:
@Test
void inactiveTokenMustNotChangeOrder() throws Exception {
    long before = orderRepository.countApprovedOrders();

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_INACTIVE"))
        .andExpect(status().isUnauthorized());

    long after = orderRepository.countApprovedOrders();
    assertEquals(before, after);
}
```

**The variables/imports/repository above are test pseudocode** and need to be replaced with your repo's actual API/test fixtures. What matters is verifying the **security outcome**, not just the `401` string.

A misconfigured filter may invoke the controller and only later throw an exception returning 401 (or a reverse proxy rewrites the response); **post-request state checks catch bugs** that status assertions miss.

## 15. AS-stub integration: actually receiving `200 active:false`

To test **real HTTP introspection**, use WireMock or MockWebServer as the AS **in the test environment**, then start the Spring Boot Resource Server with the AS URI pointing to the stub. Example:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class InactiveWithAsStubIntegrationTest {
    static final WireMockServer AS = new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry props) {
        props.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/oauth2/introspect");
        props.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        props.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "only-in-test");
    }

    @BeforeEach
    void resetAs() {
        AS.resetAll();
    }

    @AfterAll
    static void stopAs() {
        AS.stop();
    }

    @Test
    void inactiveResponseFromAsMustBecomeResourceServer401() throws Exception {
        AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .willReturn(okJson("{\"active\":false}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_INACTIVE"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=T_INACTIVE"))
            .withHeader("Authorization", matching("Basic .+")));
    }
}
```

**Limitations of the illustrative test:**

- Use a WireMock dependency **compatible with the project's JUnit/Spring Boot** version; the app must enable opaque Resource Server and the controller route.
- `contains("token=T_INACTIVE")` is an easy-to-read matcher, yet **not strict enough**: add tests for form parser/exact token match, `Content-Type`, and encoding; avoid false matches when the string appears inside another parameter.
- `matching("Basic .+")` only verifies the scheme; testing the exact RS identity/secret requires a dedicated test-only stub/verify policy, **without logging the secret**.
- If the app has a **custom introspector bean** pointing to another URI, `@DynamicPropertySource` does not guarantee that bean receives the AS URL. You must test the actual request count and expected context.
- If the app has an introspection cache, use a separate key namespace or clear synthetic entries to avoid **stale hits** preventing the AS from being called.

**This test is more valuable than mocking `OpaqueTokenAuthenticatedPrincipal`**, because it actually traverses AS HTTP → parser → provider → Bearer filter → HTTP response.

## 16. Parameterized testing: multiple inactive reasons, same public outcome

Instead of copy-pasting five tests, use `@ParameterizedTest` for a set of synthetic tokens with different states in the AS stub. This verifies **the client cannot guess sensitive reasons from the response**.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.http.HttpHeaders;

// Fragment nằm trong class @SpringBootTest ở mục 15,
// tái sử dụng AS WireMockServer và MockMvc mvc đã khai báo.
static Stream<Arguments> inactiveCases() {
    return Stream.of(
        Arguments.of("T_UNKNOWN", "unknown"),
        Arguments.of("T_EXPIRED", "expired"),
        Arguments.of("T_REVOKED", "revoked"),
        Arguments.of("T_SUSPENDED", "suspended"),
        Arguments.of("T_OTHER_CALLER", "caller-not-authorized-to-see-token")
    );
}

@ParameterizedTest(name = "{1} should receive invalid_token")
@MethodSource("inactiveCases")
void allInactiveReasonsHaveSamePublicBearerError(
        String token, String fixtureReason) throws Exception {

    AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=" + token))
        .willReturn(okJson("{\"active\":false}")));

    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE, containsString("invalid_token")));

    AS.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
        .withRequestBody(containing("token=" + token)));
}
```

**Fragment limitations:** place these methods inside the test class that has `AS`/`mvc`; if the cache or WireMock journal is not reset between test methods, re-setup is needed. `fixtureReason` is only for naming the test, **never** included in public error descriptions. Do not use `containing(...)` matchers for strict production contract tests: a URL-encoded form parser or equals matcher is more reliable.

**Additional security assertion:** two requests using T_UNKNOWN and T_REVOKED must not leak distinguishing information about whether the token ever existed. Public 401 + `invalid_token` should remain consistent unless the business contract has an approved disclosure policy.

## 17. Testing the AS response schema: `active` must be Boolean

An AS stub may return HTTP 200 yet a payload non-compliant with RFC 7662. Important cases:

```json
{"active": false}
```

```json
{"active": "false"}
```

```json
{"sub": "user-42", "scope": "orders.read"}
```

```json
{"active": null}
```

| AS body | Standard `active:false` response? | Test expectation |
| --- | --- | --- |
| `{"active":false}` | Yes | Do not grant access; map invalid token |
| `{"active":true,...}` | Yes if valid metadata contract | Continue checking aud/scope/exp |
| `{"active":"false"}` | **No** (wrong Boolean type) | Do not parse via string comparison |
| `{"active":null}` | No | Do not create principal |
| `{"scope":"orders.read"}` | No, missing `active` | Do not create principal |
| `{}` | No | Fail closed, alert protocol error |
| Empty HTTP 200 body | No | Do not create principal |
| Malformed JSON, HTML 200 | No | Do not create principal |
| `{"active":1}` | No | Do not default true |

**Do not use wrong logic**:

```java
// SAI: mọi response 200 đều được coi token active.
if (asResponse.statusCode() == 200) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "unknown", Map.of(), List.of());
}
```

**Also do not turn every protocol error into `active:false`.** Malformed JSON may stem from a broken AS deployment; the state must be **verification failed**, not guaranteed token revocation. HTTP policy may return 5xx/503; the mandatory focus is **granting no access**, recording the error source, and not polluting the negative cache.

## 18. Ensuring AS caller credentials are valid: do not fabricate false 401s

An introspection request has **two different credentials on two hops**:

```text
Client -> Orders RS:
  Authorization: Bearer T_INACTIVE

Orders RS -> AS:
  Authorization: Basic BASE64(RS_CLIENT_ID:RS_CLIENT_SECRET)
  body: token=T_INACTIVE
```

Tests must include:

1. **Positive protocol case:** AS receives the right RS caller identity, returns HTTP 200 `active:false`, RS returns 401 `invalid_token`.
2. **Negative caller case:** AS returns **HTTP 401** for wrong introspection credentials; RS **must not conclude** T_INACTIVE.
3. **Permission case:** RS caller is authenticated by AS yet **not permitted to introspect that specific token**; RFC 7662 defines the valid response as **`active:false`**, without disclosing the token.
4. **Transport case:** Wrong AS introspection URI / TLS handshake fails; RS does not create `Authentication`.

**Distinguish unauthorized AS caller from unknown token:** both may deny the final request, yet they require **different metrics/alerts**. When secret rotation causes AS HTTP 401, do not trigger logic claiming “millions of OAuth client tokens were revoked”.

A stub AS test can verify Basic **only in tests**, while never writing raw credentials to logs:

```java
// Fragment WireMock test policy: dùng credential tổng hợp, không production.
String basic = java.util.Base64.getEncoder().encodeToString(
    "orders-rs-test:only-in-test".getBytes(
        java.nio.charset.StandardCharsets.UTF_8));

AS.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withHeader("Authorization", equalTo("Basic " + basic))
    .willReturn(okJson("{\"active\":false}")));
```

**This test only verifies the right credential at the AS stub**; add a default stub returning 401 for other credentials and assert the RS does not treat that as an invalid user token. Do not output the test secret/Basic header in CI artifacts if full request capture tools might be reused with production.

## 19. Distinguishing inactive token from wrong audience: test two rejection paths

With opaque tokens, the AS may return `active:false` for an RS not allowed to see the token; or return `active:true` with `aud` and let the RS verify the audience. Thus, a test “Billing token cannot be used at Orders” using only AS returning `active:false` **does not prove Orders' audience guard**.

### Case A: AS active false

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Expected: RS 401 `invalid_token`.

### Case B: AS active true yet wrong audience

```json
{
  "active": true,
  "aud": "billing-api",
  "scope": "orders.read",
  "sub": "user-42",
  "exp": 1999999999
}
```

Expected: **Orders RS rejects** that token even though `orders.read` looks appropriate; typically `BadOpaqueTokenException` is used for wrong-audience admission policy so the provider maps 401.

### Unit test exact audience

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceAdmissionTest {
    @Test
    void activeTokenForBillingIsNotValidForOrders() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42",
                Map.of("sub", "user-42", "aud", "billing-api",
                       "scope", "orders.read"),
                List.of());

        // Guard là implementation thực trong ứng dụng:
        var ordersGuard = new AudienceCheckingIntrospector(
            delegate, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> ordersGuard.introspect("T_ACTIVE_FOR_BILLING"));
    }
}
```

**This is a test example based on a custom `AudienceCheckingIntrospector` implemented in the exercise**, not a built-in Spring Security class. Tests need to add valid/invalid `aud` lists, empty/null, unknown types, and ensure expected audience comes from trusted server config rather than client-sent `X-Audience`.

## 20. Clock, exp, nbf, and reproducibility when a token becomes inactive

“Expired token” scenarios easily become flaky if tests wait on real wall clocks. It is better to:

- Use **`Clock.fixed(...)`** for AS token policy and application-side expiry checks.
- Use synthetic tokens whose `exp` returned by the AS stub matches the test timestamp.
- With a real AS/token store, use a short **test-only token lifetime** and **bounded deadline**; do not use arbitrary `Thread.sleep` and guess the state.
- If caching exists, test both **AS expiry** and **local cache absolute deadline**.

Example policy clock unit test:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class TokenExpiryPolicyTest {
    private static boolean expired(Instant exp, Clock clock) {
        // Production policy có thể dùng safety skew hữu hạn.
        return exp == null || !Instant.now(clock).isBefore(exp);
    }

    @Test
    void tokenBecomesExpiredAtExactExpBoundary() {
        Instant exp = Instant.parse("2026-12-05T10:00:10Z");
        var before = Clock.fixed(exp.minusMillis(1), ZoneOffset.UTC);
        var at = Clock.fixed(exp, ZoneOffset.UTC);

        assertFalse(expired(exp, before));
        assertTrue(expired(exp, at));
        assertTrue(expired(null, at)); // Khi policy yêu cầu exp.
    }
}
```

**AS and RS policies must be distinguished:** RFC 7662 `exp` is an optional field, and the AS may have already applied expiry to `active`. If the RS requires `exp` for caching/authorization, it must put that condition in an **explicit contract**; do not infer that missing `exp` means the token is always valid.

**`nbf`/suspended:** do not assume every AS uses these fields/states. Test the states the AS has committed to support.

## 21. Testing revocation: from active to inactive

Good revocation testing requires a real **state transition** rather than just two independent stubs:

```mermaid
sequenceDiagram
    autonumber
    participant T as Test Coordinator
    participant RS as Resource Server
    participant AS as Test Authorization Server
    T->>RS: Request Bearer T_REVOKABLE
    RS->>AS: Introspect(T_REVOKABLE)
    AS-->>RS: active=true
    RS-->>T: Authorized response nếu đúng policy
    T->>AS: Revoke T_REVOKABLE bằng test admin/caller
    AS->>AS: Commit token/grant state
    AS-->>T: Revocation acknowledged
    T->>RS: Request Bearer T_REVOKABLE lần nữa
    RS->>AS: Introspect again (hoặc cache đến TTL)
    AS-->>RS: active=false
    RS-->>T: 401 invalid_token
```

**Points to verify:**

1. The token was genuinely **issued/active** before revocation, rather than always inactive.
2. The test uses a test-only revoke mechanism: **RFC 7009 revocation endpoint** or a permitted test harness/AS admin API.
3. The AS committed the revoke; do not use “revoke request sent” as proof every replica knows yet.
4. After revoke, **introspection returns `active:false`** within the propagation SLO per the AS contract.
5. The RS does not let the controller execute even though the token string and `sub` are unchanged.
6. Positive caching may delay 401 within an acceptable TTL; tests measure the **stale window** rather than asserting immediacy when strong invalidation is absent.
7. If revocation cascades to the **refresh-token family/grant**, test the effects per AS policy. Do not assume RFC 7009 automatically revokes every token in every system.

**Do not use production tokens or production AS endpoints** in automated revoke tests. The goal is repeatable contract verification, not logging out real users.

## 22. Positive introspection cache: inactive can be masked by stale state

Suppose the RS caches the `active:true` result of T1 for 10 seconds:

```text
t=00s   AS trả active=true, RS cache T1 đến t=10s
t=03s   AS revoke T1 (commit)
t=05s   RS cache hit active=true còn TTL
t=11s   RS cache expired; AS introspect T1 -> active=false
        RS từ chối T1 với 401 invalid_token
```

### Assertions needed

| Time | RS source of truth | Allowed outcome per cache policy |
| --- | --- | --- |
| Before revoke, positive still within TTL | Verified AS cache | May continue authorization |
| Just revoked, cache not yet invalidated | Old positive cache within TTL | May be temporarily stale within **approved revocation SLO** |
| Cache cleared by invalidation event | Missing cache/tombstone | Re-introspect or reject per policy |
| Cache TTL expired, AS returns inactive | Fresh AS verdict | 401 invalid_token |
| Cache TTL expired, AS timeout | No remaining verified evidence | Grant no access; dependency error |

**RFC 7662** allows the RS to cache introspection results yet **MUST NOT cache past `exp` if present**. Tests must check both the `exp` bound and the **revocation budget** bound. Do not refresh TTL on every hit; do not use unbounded stale-while-revalidate when the AS is unavailable.

**Two essential independent tests:**

1. **Positive cache does not let a revoked token “live forever”** due to sliding TTL.
2. **AS `active:false` after revoke is not overwritten by a cached `active:true`** written late from a pre-revoke request, if the system has a strong invalidation mechanism.

## 23. Negative cache: cache only the AS verdict, never connection errors

A **negative cache** can store `active:false` briefly to reduce AS load when repeated requests send invalid tokens. Yet distinguish:

```text
AS response = HTTP 200 {"active":false}
=> confirmed inactive for this AS caller/context at verification time
=> có thể lưu negative result TTL ngắn theo policy

AS response = HTTP 503 / timeout / TLS fail / AS HTTP 401 caller auth
=> Không có token verdict
=> KHÔNG được negative-cache như active:false
```

| Negative test | Expectation |
| --- | --- |
| AS active:false, negative cache enabled | May store deny entry with small TTL |
| Same T_INACTIVE within TTL | May reject from negative cache without disclosing reason |
| Cache key by `sub` only | Test fails; unknown token has no trusted subject |
| Millions of random invalid tokens | Size/admission/rate limits against cache pollution |
| Negative cache exists past TTL | Do not use as fresh verdict if policy requires revalidation |
| AS timeout after cache miss | Do not write fake active:false |
| AS 401 due to wrong RS caller secret | Do not write negative entry |
| Malformed negative cache value | Do not create principal; verify/reject per failure policy |
| Token initially not yet active then becomes active per AS profile | Negative TTL conservative enough not to falsely deny too long |

**Do not use the same metric error code** for `token_inactive` and `verification_unavailable`. Neither grants access, yet client retries and operations respond differently.

## 24. Multi-RS: active false can depend on the introspection caller

**RFC 7662** allows the AS to **return different metadata for different protected resources**. A token may be valid at Orders while the AS returns `active:false` to Billing because the Billing caller is not permitted to introspect that token.

```mermaid
flowchart TD
    T["Opaque token T_ORDER"] --> OA["Orders RS caller"]
    T --> BI["Billing RS caller"]
    OA --> AS["Authorization Server"]
    BI --> AS
    AS --> O["Orders introspection\nactive=true, aud=orders-api"]
    AS --> B["Billing introspection\nactive=false"]
    O --> ALLOW["Orders tiếp tục aud/scope checks"]
    B --> DENY["Billing 401 invalid_token"]
```

**Required tests:**

- AS stub receives **Orders** caller credentials and returns the corresponding metadata.
- AS stub receives **Billing** caller credentials and returns `active:false` for the same token per test policy.
- Orders **does not** share its cached principal with Billing.
- Cache keys must isolate trusted **issuer/AS, RS introspection caller, expected resource/policy projection, HMAC token fingerprint**.
- Billing **does not** use Orders credentials to “retry” upon receiving `active:false`.
- A token with the wrong audience yet AS still returning `active:true` must be rejected independently by the Billing/Orders guard.
- The public API does not disclose “token accepted by Orders yet rejected by Billing due to caller policy”.

**Warning:** `active:false` at one AS/caller is **not proof that the token was revoked across every RS**. The test suite must not infer global revocation solely from one negative introspection response.

## 25. Sender-constrained opaque tokens: inactive and proof failure are two tests

An opaque access token may be plain bearer, or bound to a key/certificate:

- **DPoP (RFC 9449):** introspection metadata has `cnf.jkt`; the Resource Server checks the **proof JWT on every request** (signature, key thumbprint, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when applicable).
- **mTLS certificate-bound (RFC 8705):** introspection metadata has `cnf["x5t#S256"]`; the RS compares against the client certificate verified by the TLS stack/trusted gateway.

| Token verdict | Proof/cert | Test outcome |
| --- | --- | --- |
| `active:false` | Valid DPoP proof | **Reject**, proof does not make token active |
| `active:false` | Cert matching old binding | **Reject**, revoke/token state still takes effect |
| `active:true` | DPoP proof missing | **Reject request**, do not downgrade to Bearer |
| `active:true` | Wrong DPoP `ath` | Reject |
| `active:true` | DPoP `jti` replay | Reject |
| `active:true` | DPoP proof right key yet wrong `htu` RS | Reject |
| `active:true` | mTLS cert does not match `cnf` | Reject |
| `active:true` | Self-asserted `X-Client-Cert` header | Reject without trusted verification |
| AS timeout | Valid DPoP proof | **Do not infer token active** |

**Do not equate DPoP proof failure with `active:false`**. RFC 9449 defines specific errors/challenges per DPoP profile, such as `invalid_dpop_proof`/`use_dpop_nonce`. Real tests must run the request-level proof validator; `with(opaqueToken())` or cached `cnf` does not prove the proof was checked.

## 26. AS unavailable, circuit breaker OPEN, and the fail-closed invariant

When the AS is unavailable, the RS must still reject tokens it cannot verify, yet **should not fabricate a fake inactive verdict**:

```mermaid
flowchart LR
    R["Bearer T_UNVERIFIED"] --> C{"Verified positive cache còn hạn?"}
    C -- "Có, đúng policy" --> P["Tiếp tục aud/scope/object checks"]
    C -- "Không" --> CB["AS introspection / breaker"]
    CB -- "HTTP 200 active=false" --> E401["401 invalid_token"]
    CB -- "AS timeout/TLS/5xx" --> E503["Verification unavailable\nno Authentication"]
    CB -- "Circuit OPEN" --> E503
    CB -- "HTTP 200 active=true" --> P
```

### What faults should be injected?

1. AS **connect timeout**.
2. AS **read timeout** after receiving the request.
3. HTTP 429/500/502/503/504 from AS.
4. TLS CA/hostname verification failure.
5. AS HTTP 401 due to wrong **RS Basic secret**.
6. Circuit breaker OPEN disallowing remote calls.
7. Redis cache down, AS healthy → can verify directly if cache is only an optimization.
8. Redis cache down **and** AS down → do not create principal.
9. Unexpired positive cache per policy → may proceed without sliding TTL.
10. Expired-TTL positive cache → do not use stale data during AS outage.

**AS timeout cases are typically represented as `OAuth2IntrospectionException`, which the provider may map to `AuthenticationServiceException`.** If HTTP **503** is desired, configure an appropriate handler/entry point and verify via integration tests; **do not claim 503 is the default in every Spring Security version**.

A **circuit breaker** is not a token verification tool. OPEN means the dependency was not queried, neither invalid token nor active token. Do not use a fallback principal `ROLE_USER`/`SCOPE_orders.read`.

## 27. Error information minimization: 401 does not disclose token state

A 401 can accidentally disclose:

- Whether the token exists.
- Which subject/user/client the token belongs to.
- When the token was revoked and by whom.
- AS introspection endpoint/RS client secret.
- Internal audience/scope and tenant data.

**Recommended public response for an inactive token:**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_token","request_id":"req-test-014"}
```

**The JSON body is an optional API contract**, while `WWW-Authenticate` is the HTTP challenge per RFC 9110/RFC 6750. Do not echo `exception.getMessage()` into headers/body. `realm` must be trusted static configuration; do not build it directly from client `Host`/`X-Tenant`.

**In logs/audits**, you may record internal event types from fixtures/AS **if permitted and access-controlled**, yet:

- Do not log raw access/refresh tokens, RS Authorization Basic, AS request body, or credentials.
- Do not log full `OAuth2AuthenticatedPrincipal.attributes` since they contain PII.
- Do not put token/user fingerprints into metric labels.
- Do not enable raw HTTP tracing on proxies/WAFs/AS clients in production to “debug inactive tokens”.
- If using a correlation ID, generate it server-side or validate the input so clients cannot inject tokens into it.

## 28. Concurrency testing: revoke race, positive cache, and active:false

Advanced scenario:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as Authorization Server
    participant E as Revocation event consumer
    participant R as Shared cache
    participant B as RS pod B
    A->>AS: Introspect T1 (trước revoke)
    AS-->>A: active=true
    AS->>AS: Commit revoke T1
    AS-->>E: Revoke event
    E->>R: Invalidate positive T1
    A->>R: Late SET positive T1 (race!)
    B->>R: Read cached active=true
    Note over B: Có thể chấp nhận stale nếu thiếu fencing
```

**Tests aiming to prevent stale fills after an event is applied** require a **generation/tombstone/fencing** mechanism:

1. RS A reads generation before introspecting.
2. AS revokes and the event consumer increments generation/marks tombstone atomically.
3. A attempts to write `active:true` only if generation has not changed and no tombstone exists.
4. If the CAS condition fails, **do not write positive**; revalidate or fail-closed per policy.
5. RS B after the event must not receive an old cached positive from the late write.

**Limitation:** events that have not reached a region or an un-updated AS replica can still create a stale window; **fencing does not automatically guarantee instantaneous global revocation**. Tests must measure real SLOs and absolute TTL including multi-region/Redis failover.

**Do not let a plain lock replace CAS:** a distributed single-flight lock reduces stampede yet does not guarantee a value written after revoke is still valid. Concurrency tests must deliberately coordinate the ordering of AS response, revoke event, Redis write, and RS read to expose the race.

## 29. Testing anomalous requests and preventing credential confusion

**Before introspection**, the RS must handle the Bearer header properly:

| Request | Test expectation | Why test separately from inactive? |
| --- | --- | --- |
| No Authorization | 401 Bearer challenge, usually no `invalid_token` | No token for AS to check |
| `Authorization: Bearer T_INACTIVE` | Calls AS, 200 active:false, RS 401 | Standard inactive test |
| `Authorization: Basic ...` | Not treated as Bearer token | Unsupported scheme |
| Two `Authorization` fields | Reject ambiguity per resolver/gateway policy | Avoid first/last wins |
| Bearer header token + query `access_token` | Reject multiple presentation methods | RFC 6750 invalid_request |
| Bearer token in URL query | Prefer rejecting per security policy | Logging/history/referrer leakage |
| `Authorization: Bearer` with no token | Reject malformed header | Do not fake active:false token |
| Overly long/anomalous Bearer token | Has size limits and validation | DoS, HTTP parsing |
| Header CR/LF injection | Reject at HTTP server/proxy | Prevent credential leak |
| Proxy drops Authorization | Backend returns missing credential 401 | Does not prove inactive if AS not called |

**RFC 6750 `invalid_request`** usually corresponds to **400** when a request is malformed or uses multiple token sources; a missing Bearer credential on a protected route is usually **401**. Tested status codes must match framework/gateway config, yet the invariant is **never granting access with an ambiguous credential**.

**RFC 9700 recommends against passing access tokens via URI query**; negative tests must verify proxies, gateways, CDNs, and application logs do not leak query tokens. A right HTTP 401 where the token was already written to query logs is still a security incident.

## 30. Negative test matrix for inactive tokens (60 cases)

| ID | Input/condition | Test expectation |
| --- | --- | --- |
| **TI-01** | AS 200 `{"active":false}` | RS 401 invalid_token |
| **TI-02** | AS 200 `{"active":true}`, valid metadata | No 401 for inactive token; continue authz |
| **TI-03** | Unknown token fixture | AS active:false, RS 401 |
| **TI-04** | Revoked token fixture | AS active:false, RS 401 |
| **TI-05** | Expired token fixture | AS active:false, RS 401 |
| **TI-06** | Suspended token per AS profile | AS active:false, RS 401 |
| **TI-07** | Token before `nbf` per AS profile | Not active if AS policy specifies |
| **TI-08** | Caller not permitted to introspect specific token | AS active:false, do not reveal token existence |
| **TI-09** | AS inactive response contains stray `sub` | Do not create principal from extra fields |
| **TI-10** | AS HTTP 200 yet missing `active` | Reject protocol error, no principal |
| **TI-11** | `active` is string `"false"` | Reject invalid type |
| **TI-12** | `active` is null/object/array | Reject invalid type |
| **TI-13** | AS HTTP 200 empty body | No principal |
| **TI-14** | AS HTTP 200 invalid JSON | No principal, protocol alert |
| **TI-15** | AS HTTP 204 | Do not treat token as active |
| **TI-16** | AS HTTP 401 due to wrong RS secret | Do not mark user token invalid |
| **TI-17** | AS HTTP 403 due to RS caller policy | Do not classify as `active:false` |
| **TI-18** | AS HTTP 429 | No principal, bounded backoff |
| **TI-19** | AS HTTP 500/502/503/504 | No principal, dependency error |
| **TI-20** | AS TLS hostname verification fail | Do not disable TLS to pass |
| **TI-21** | AS connect timeout | No fail-open, no negative-cache |
| **TI-22** | AS read timeout | No fail-open, no negative-cache |
| **TI-23** | Breaker OPEN | No new AS call, no principal created |
| **TI-24** | `BadOpaqueTokenException` | Provider throws InvalidBearerTokenException |
| **TI-25** | Non-BadOpaque `OAuth2IntrospectionException` | Provider throws AuthenticationServiceException |
| **TI-26** | Wrapper catches all exceptions and returns default principal | Test fails: security bypass |
| **TI-27** | Missing Bearer token | 401 Bearer challenge, not treated as inactive |
| **TI-28** | Duplicate Authorization fields | Reject ambiguous credential |
| **TI-29** | Bearer token in header and query | Reject multiple methods |
| **TI-30** | Malformed Bearer syntax | Do not create Authentication |
| **TI-31** | RS 401 missing `WWW-Authenticate` | HTTP contract test fails |
| **TI-32** | Inactive 401 missing `invalid_token` when API contract requires | Test fails |
| **TI-33** | 401 `error_description` contains token | Privacy test fails |
| **TI-34** | 401 leaks expired/revoked/unknown detail | Privacy policy test fails |
| **TI-35** | Spring Boot fake bean not actually used by filter | AS-stub/wiring test detects |
| **TI-36** | `with(opaqueToken())` test green, AS parser broken | Integration test still catches |
| **TI-37** | T_INACTIVE calls GET Orders | Does not enter controller |
| **TI-38** | T_INACTIVE calls POST approve/payment | No business side effect |
| **TI-39** | Active token, Billing aud at Orders | Reject wrong audience |
| **TI-40** | Active token, right aud, missing scope | 403, do not label inactive |
| **TI-41** | Active token/sufficient scope, object in other tenant | 403/404 |
| **TI-42** | Active token with past `exp` | Reject per RS policy; consistency alert |
| **TI-43** | Active token missing `exp` when RS profile requires | Fail-closed per contract |
| **TI-44** | Positive cache T1 within TTL right after revoke | Only within approved revocation SLO |
| **TI-45** | Positive cache T1 TTL expired, AS active:false | RS 401; no sliding TTL |
| **TI-46** | Positive cache T1 TTL expired, AS down | Do not reuse stale positive |
| **TI-47** | AS active:false, negative cache enabled | Short deny TTL, bounded entries |
| **TI-48** | AS timeout negative-cached as active:false | Test fails |
| **TI-49** | Redis cache down, AS healthy | Direct AS verify if cache is optimization only |
| **TI-50** | Both Redis and AS down | No Authentication |
| **TI-51** | Cache key by `sub` instead of token/context | Test fails: cross-token authority leak |
| **TI-52** | Revoke event before late positive write | CAS/tombstone blocks stale fill if implemented |
| **TI-53** | Redis failover restores old record | Absolute TTL/ledger preserves policy |
| **TI-54** | Region B receives revoke late | Propagation lag measured against SLO |
| **TI-55** | AS active:false for Billing caller, true for Orders | Per-caller isolation/cache split |
| **TI-56** | Bearer token inactive despite valid DPoP proof | Do not grant access |
| **TI-57** | Cached active sender-bound token missing DPoP proof | Reject request |
| **TI-58** | mTLS-bound token inactive despite matching cert | Reject |
| **TI-59** | Metrics label contains raw token/`sub` | Privacy/cardinality test fails |
| **TI-60** | CDN/gateway caches/rewrites 401 to wrong client | No-store/challenge preserved |

**This matrix does not mean all 60 tests must run in the same framework.** Split across unit, Spring HTTP component, AS contract, Redis concurrency, gateway E2E, and chaos tests; prioritize protecting invariants at each level rather than building one giant flaky test.

## 31. End-to-end scenario: same token, AS state changes over time

Suppose `sales-portal` holds opaque token T1 for `orders-api` with scope `orders.read`. AS and RS have a cache contract with **maximum positive TTL 8 seconds**, system-wide revocation SLO **15 seconds** (of which caching consumes part of the budget), and the RS validates audience/subject/owner separately.

| Test milestone | AS state | RS cache | Request | Expected |
| --- | --- | --- | --- | --- |
| **10:00:00** | T1 active=true | Miss | GET user's order | AS call, allow if scope/owner pass |
| **10:00:03** | T1 still active | Positive cache T1 within TTL | GET user's order | May cache hit; do not auto-refresh TTL |
| **10:00:04** | AS commits revoke T1 | Old positive may remain until 10:00:08 | GET T1 | May still be allowed **within revoke SLO**, if policy accepts |
| **10:00:05** | AS active=false | If invalidate event received | GET T1 | Re-introspect and 401, or reject via trusted revoke marker |
| **10:00:09** | AS active=false | Positive TTL expired | GET T1 | AS returns inactive → **401 invalid_token** |
| **10:00:10** | AS down | Positive TTL expired | GET T1 | **Do not use stale positive**; dependency unavailable |
| **10:00:12** | AS recovers, inactive | Miss/valid negative cache | GET T1 | 401 invalid_token |
| **10:00:13** | AS active=true for a different token T2 | Separate cache T2 | GET T2 | Allow only if aud/scope/owner pass |

**Two conclusions need separate verification:**

1. **After revoke, T1 may temporarily be accepted by the RS due to caching**, yet only within the defined security window; do not claim “revoke always yields 401 immediately” when async caching is permitted.
2. **Once T1 is inactive and the RS queries the AS successfully**, it must reject. When **the AS fails**, do not fabricate inactive or active; report a dependency error and create no principal.

**Do not use fixed `Thread.sleep` based on CI wall clocks** to prove these milestones if better options exist. Use a controllable clock + fake cache for unit tests, **real Redis TTL + deterministic AS stub** for integration, and SLO probes **with bounded deadlines/retry polling** for E2E.

## 32. Property-based and mutation testing: finding fail-open paths missing from fixtures

A few fixtures only catch known bugs. For introspection responses, you can add **property-based testing** or controlled fuzzing:

### Properties to preserve

- **No verified `active:true` → no authenticated principal**.
- `active:false` with any set of extra claims **never succeeds Authentication**.
- Wrong type/missing `active` → deny, regardless of whether `scope="admin"` or `sub="trusted"` is present.
- AS timeout/5xx/401 caller auth → never turns into `active:true`.
- Cache records with wrong `issuerId`, RS caller, policy version, absolute expiry → do not create principal.
- Wrong DPoP/mTLS proof → no access granted even if introspection metadata is active.
- No raw token/secret appears in public errors/logs/metrics labels.

Example JSON inputs to fuzz at the AS stub:

```json
{"active":false,"scope":"orders.admin","aud":"orders-api"}
```

```json
{"active":null,"scope":"orders.read","aud":"orders-api"}
```

```json
{"active":[],"sub":{"unexpected":"object"}}
```

```json
{"active":true,"aud":["orders-api",123],"scope":"orders.read"}
```

**Every payload must be parsed per contract**; arbitrary JSON is not proof of an active token. If the AS returns `active:false` alongside `scope` or `sub`, the RS must still **never use those fields to construct Authentication**.

### What bugs should mutation testing catch?

| Intentional mutation injected into code | Which test must fail? |
| --- | --- |
| Flip `if (!active) reject` to allow | AS active:false component test |
| Catch `BadOpaqueTokenException` and return dummy principal | Provider/decorator unit + HTTP integration |
| Remove `WWW-Authenticate` from 401 | HTTP challenge assertions |
| Turn AS HTTP 401 caller auth into `BadOpaqueTokenException` | Dependency-distinction fault test |
| Use `equalsIgnoreCase`/substring for audience | Wrong-audience negative |
| Key token cache by `sub` | Cross-token cache isolation |
| Reset TTL on cache hit | Expiry/revoke transition |
| Allow when Redis times out | Cache/AS outage fail-closed |
| Skip DPoP proof when cached token active | Sender-bound negative tests |
| Change routes from `denyAll` to `permitAll` | Real filter-chain no-auth tests |

The goal is not “fuzz to crash the real AS”. Only use **AS stubs and synthetic tokens**, avoiding sending hazardous traffic to systems outside your control.

## 33. Observability: does rising inactive tokens mean an attack?

**Not necessarily.** A spike in `active:false` can result from:

- Clients holding old tokens after logout/revocation.
- Refresh/token rotation causing old access tokens to be re-sent.
- Clock skew or a recent timeout/expiry policy change.
- Gateway routing tokens to the wrong resource/AS caller.
- A buggy client retrying the same invalid token repeatedly.
- An attacker performing credential stuffing/replay/probing.

**Do not lump everything into “AS unhealthy”**: RFC 7662 `active:false` is a valid verdict returned by the AS. Infrastructure errors must be measured separately.

| Metric / event | Purpose | Label never to include |
| --- | --- | --- |
| `introspection_result_total{outcome=active/inactive}` | Share of tokens recognized by AS | Raw access token |
| `invalid_bearer_total{resource}` | 401 invalid tokens per RS | User ID/token fingerprint |
| `introspection_dependency_error_total{reason}` | Timeout/TLS/AS 401/5xx | AS response body |
| `introspection_latency_seconds` | AS performance | Full URL/token |
| `cache_hit_total{kind=positive/negative}` | Cache behavior | Token key/subject |
| `token_revocation_lag_seconds` | Revoke commit to RS deny | Public token ID |
| `cross_resource_rejection_total` | Audience isolation | User-supplied issuer URL |
| `unauthenticated_business_call_total` | Detect bypasses | PII |
| `bearer_challenge_missing_total` | RFC 9110 compliance | Token |

Metric labels must come from a **low-cardinality allowlist**; never use `sub`, token hash, `client_secret`, or full query. Security audits may record correlation IDs and outcome categories with appropriate retention/access control.

### What should logs show when a test fails?

```json
{
  "event": "oauth.introspection.denied",
  "resource_server": "orders-api",
  "as_cluster": "auth-test",
  "http_status": 401,
  "reason_class": "token_inactive",
  "correlation_id": "req-test-781"
}
```

**Do not log `Authorization`, form body `token=...`, full principal, or RS Basic credentials.** Even if the test knows T_REVOKED is the fixture, only the internal test harness may tag that case name; the public API must not return specific reasons.

## 34. Bringing tests into CI: order, speed, and reliability

A pipeline can be organized as:

```text
PR / fast security gates:
  1. Unit introspector/provider exception mapping
  2. MockMvc with Authorization: Bearer T_INACTIVE
  3. Header challenge and no-business-side-effect assertions
  4. Audience/scope/issuer negative policy tests

Integration on PR / pre-merge:
  5. AS WireMock HTTP 200 active=false
  6. AS HTTP 401 caller auth, 429/5xx, malformed body
  7. Cache positive/negative isolation and TTL
  8. Gateway preserves Authorization and WWW-Authenticate

Nightly / release security:
  9. AS test issuer issue -> introspect -> revoke -> inactive
 10. Multi-RS and region revocation SLO
 11. Cache stale-write/CAS race and Redis failover
 12. DPoP/mTLS proof negative suite
 13. Load/chaos with AS circuit breaker and pool limits
 14. Privacy/logging scan and observability assertions
```

**Test quality must be maintained:**

- Each test has its **own synthetic token** or namespace to avoid unintended cache hits.
- AS stub **resets journal and stubs** between tests; also assert request counts to confirm the AS was actually called.
- Do not use production secrets/AS, and do not pass test tokens in URL queries unless specifically testing security rejection.
- Do not depend on execution order; avoid shared Spring contexts with unreset mutable state/stubs.
- For concurrency, use barriers/test clocks or latches instead of guesswork sleeps.
- For multi-region, document explicit propagation budgets/SLOs rather than demanding unconditional instant 401s.
- Upgrade dependencies only as permitted by the BOM; do not copy APIs from another Spring Security version without checking the build in a dedicated QA step.
- When a test fails, keep **sufficient safe evidence**: HTTP status/challenge, AS stub request count, reason category, without dumping raw tokens.

**A passing test where the AS was never called is a suspicious signal**, unless the case intentionally tests a cache hit or pre-introspection credential rejection. Each test must state explicitly whether it expects an AS call or not.

## 35. Runbook: when an inactive token still accesses the API

### Step 1 — Verify the issue is real

Use a **synthetic token for which the AS returns `active:false`** in a permitted test environment, confirm the request reaches the real protected path, and do not use `with(opaqueToken())`. Capture safe evidence: 401/200, AS stub response category, controller/DB state, without recording raw tokens.

### Step 2 — Find the bypassed security boundary

Check which `SecurityFilterChain` matches the route, whether `permitAll()`/anonymous authentication exists; which `OpaqueTokenIntrospector` bean is actually injected; whether an exception is caught to return a principal; whether the gateway promotes a self-asserted `X-Authenticated-User` into a trusted identity.

### Step 3 — Check AS/caller/response

Distinguish AS **HTTP 200 active:false** from **AS HTTP 401** due to wrong RS credentials or network error. AS client secret rotation may cause 5xx errors, yet will not create a valid principal if the chain is right.

### Step 4 — Check caching

Check positive cache TTL, `exp`, issuer/caller/resource context, invalidation events, and stale-write races. If an expired active cached entry exists, block use of that record, **do not** extend TTL to “keep uptime”.

### Step 5 — Close the access path and assess impact

Fix endpoint matchers, restore deny on inactive, invalidate contaminated caches in a controlled manner, and handle revocation/credential rotation per policy. Do not turn 401 into 200, and do not grant default `SCOPE_*`. If wrong-audience tokens were accepted, assess affected Resource Servers/tenants.

### Step 6 — Write a regression test

Add a test reproducing the exact root cause: AS active:false + real Bearer HTTP request + **no side effect** assertion. If the bug involved a race/cache, add a deterministic concurrency test and multi-pod validation. Ensure AS outage errors remain separately tested so no one “fixes” it by treating every exception as inactive.

## 36. Pre-production checklist for testing inactive tokens

- [ ] Distinguished RFC 7662 **AS HTTP 200 `active:false`** from AS HTTP 401 for the RS caller.
- [ ] Fixtures exist for **unknown, expired, revoked, visibility-denied**; suspended/nbf only if AS supports them.
- [ ] Unit tests confirm `OpaqueTokenIntrospector`/decorators do not swallow `BadOpaqueTokenException`.
- [ ] Tests confirm `OpaqueTokenAuthenticationProvider` maps `BadOpaqueTokenException` to `InvalidBearerTokenException`.
- [ ] Tests confirm dependency error `OAuth2IntrospectionException` is not turned into invalid user token.
- [ ] HTTP tests send **`Authorization: Bearer T_INACTIVE`** through the **real filter chain**.
- [ ] HTTP RS returns 401 + `WWW-Authenticate: Bearer` and `invalid_token` when an inactive credential was sent.
- [ ] Requests missing a token receive a Bearer challenge without being treated as an inactive token.
- [ ] Tests verify **no controller/business side effects occur** when the token is inactive.
- [ ] AS stub genuinely receives form-encoded `POST` and test RS credentials of the right identity.
- [ ] Tests verify AS returning `active:false` (not merely testing 401 because the header was dropped).
- [ ] Tests verify missing/malformed `active`/JSON never creates a principal.
- [ ] Tests cover active token with wrong audience, and active with right audience yet missing scope; both cases are kept distinct.
- [ ] Tested `401 invalid_token` vs `403 insufficient_scope` vs dependency 5xx/503.
- [ ] Custom `AuthenticationEntryPoint`/`AccessDeniedHandler` wired into the right chain, challenge header verified.
- [ ] AS timeout/TLS/5xx/RS client-secret failures **do not** fail-open.
- [ ] Positive cache has a deadline, never exceeds `exp`, no sliding TTL; revocation SLO measured.
- [ ] Negative cache if enabled stores only AS inactive verdicts, never timeouts or HTTP 401 caller auth.
- [ ] Cache keys isolate token, issuer, RS caller, expected resource/policy; never keyed by `sub`.
- [ ] Revoke transitions and stale-fill-after-invalidation have tests if distributed cache is used.
- [ ] DPoP/mTLS sender-bound tokens: `active:false` always rejects even with valid proof/cert.
- [ ] Verified rejection of malformed/duplicate Authorization/query Bearer requests.
- [ ] Gateway/CDN does not strip `WWW-Authenticate` or cache 401 across clients.
- [ ] Tests use no production tokens/secrets and write no raw tokens/PII to logs/metrics.
- [ ] Unit, MockMvc, AS-stub integration, revoke E2E, and fault/chaos suites have sensible CI tiers.
- [ ] Runbook exists for when inactive tokens are still accepted or AS failures are mistaken for 401.

## 37. Self-check questions

1. How does RFC 7662 define `active:false`? Why does introspection HTTP 200 not prove a token is active?
2. Can you definitively infer that an `active:false` token was revoked? Why?
3. How does AS HTTP 401 when the RS secret is wrong differ from RS HTTP 401 when a token is rejected?
4. When a token is inactive, which exception does Spring Security `OpaqueTokenIntrospector` usually throw?
5. What authentication exception type does `OpaqueTokenAuthenticationProvider` convert an inactive exception into?
6. Why does a test calling only `provider.authenticate()` not prove HTTP 401 + Bearer challenge?
7. Which part of the pipeline does MockMvc `with(opaqueToken())` skip?
8. If an AS stub always returns active:false for every token, does that prove the RS audience guard works?
9. To prove a wrong-audience guard, what kind of response must the AS stub return?
10. What should a good inactive-token test assert besides HTTP status?
11. Why must `{"active":"false"}` be handled differently from `{"active":false}`?
12. How does testing TTL with `Clock.fixed` prevent flakiness at the `exp` boundary?
13. Is a token revoked at the AS yet accepted by the RS for 5 seconds necessarily a bug?
14. On an AS timeout, why should you not write `active:false` to the negative cache?
15. When the circuit breaker is OPEN and the positive cache TTL has expired, may the RS return a principal?
16. How can an attacker exploit an unbounded negative cache?
17. When a token gets `active:false` at Billing, can you infer it was revoked at Orders?
18. Does a valid DPoP proof make an `active:false` opaque token valid?
19. Which test proves a POST using T_INACTIVE **does not modify the database**?
20. Which anti-patterns can make Spring Security tests pass even though production never runs introspection?
21. How should public errors 401 and 503 trigger different client behaviors?
22. Why should you not use raw tokens or HMAC token fingerprints as metric labels?
23. Which steps must a deterministic test coordinate to catch a stale cache write after revoke?
24. If you modify a provider to catch all exceptions and throw `BadOpaqueTokenException`, what is semantically wrong?
25. Which four test layers are needed to verify non-authorization from AS response to business API?

**Key Takeaways:** **Testing inactive tokens means verifying a security decision end-to-end from AS to RS and business handler**, not just checking a JSON string. **AS HTTP 200 with `active:false`** must lead to rejecting the opaque credential, typically **RS 401 `invalid_token`**; **AS HTTP 401 because the RS's own introspection credential is wrong** is a dependency failure, **with no token verdict**. Exception unit tests, Spring MockMvc with real Bearer headers, AS-stub integration, revoke/cache/time-based tests, and no-side-effect assertions must complement one another. When AS/Redis fails, **never fail-open and never disguise infrastructure failures as inactive tokens**.

**Standards, Spring Security, and testing tools:**

- RFC 7662 — *OAuth 2.0 Token Introspection*, sections 2.2 (response), 2.3 (error), 4 (caching): https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, sections 2–3.1: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 9110 — *HTTP Semantics*, HTTP 401 and `WWW-Authenticate` header section: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token Authentication*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Security API — *OpaqueTokenIntrospector*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security API — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- Spring Security API — *BearerTokenAuthenticationEntryPoint*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html
- Spring Security source — *OpaqueTokenAuthenticationProvider.java*: https://github.com/spring-projects/spring-security/blob/main/oauth2/oauth2-resource-server/src/main/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.java
- WireMock — *Java Stubbing*: https://wiremock.org/docs/stubbing/
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- JUnit 5 — *Parameterized Tests*: https://docs.junit.org/current/user-guide/#writing-tests-parameterized-tests
