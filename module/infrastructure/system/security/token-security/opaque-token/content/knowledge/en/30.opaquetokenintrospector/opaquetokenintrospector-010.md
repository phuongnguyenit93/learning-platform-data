# Testing the Introspector

> **Chapter:** OpaqueTokenIntrospector  
> **Lesson:** Testing the Introspector  
> **Context:** OAuth 2.0 opaque access tokens in a Spring Boot/Spring Security Servlet Resource Server. The Resource Server (RS) receives a Bearer token, uses `OpaqueTokenIntrospector` to verify it with the Authorization Server (AS), and then checks scope, audience, expiration, revocation, and resource permissions.  
> **Goal:** Know exactly which layer is tested by `opaqueToken()` test support, mock beans, and HTTP stubs; build valid/invalid tests according to RFC 7662; verify fail-closed behavior when the AS errors; confirm `SCOPE_` mapping, audience/issuer/tenant, and sender binding; and test caching, revocation, concurrency, logs, and compatibility across Spring versions.

## 1. Why test the introspector separately?

`OpaqueTokenIntrospector` is the bridge between **the Bearer token string that the client sends to the API** and **the trust decision of the AS**. A bug here can cause the RS to:

- Accept a token that has been revoked or expired.
- Mistake an HTTP `200 OK` from the AS for a valid token even though the JSON contains `"active":false`.
- Accept a token with the Billing audience when processing Orders.
- Grant `orders:write` permission to a token that only has `orders:read`.
- Allow all requests when the AS times out.
- Use wrong client credentials, or send tokens to an untrusted AS/test host.
- Cache the `active:true` state for too long or mix data between tenants.
- Put raw tokens, `sub`, or introspection contents into logs and traces.

A simple controller test with a mock principal **does not prove** that the behaviors above are implemented correctly.

In this lesson, “testing the introspector” means **testing the contract of receiving tokens, calling/interpreting introspection, converting metadata into a principal, and preventing requests from exceeding permissions**, from the unit layer to an HTTP path close to production.

## 2. Where does the introspector sit in the authentication path?

```mermaid
flowchart TD
    C[Client gửi Authorization: Bearer T] --> F[BearerTokenAuthenticationFilter]
    F --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I --> H[SpringOpaqueTokenIntrospector HTTP client]
    H --> AS[Authorization Server /introspect]
    AS --> H
    H --> I
    I --> P
    P --> A[BearerTokenAuthentication + SCOPE authorities]
    A --> Z[AuthorizationFilter / method security]
    Z --> B[Controller / owner tenant ACL]
```

Test layers to distinguish:

| Layer | Subject under test | Is there real/stub HTTP introspection? |
| --- | --- | --- |
| **Unit introspector** | `OpaqueTokenIntrospector.introspect(T)` / validator wrapper | No, unless actively using HTTP |
| **MockMvc with `opaqueToken()`** | HTTP authorization rules, simulated principal and authorities | **No**, the test post-processor builds Authentication |
| **MockMvc + mock `OpaqueTokenIntrospector`** | Bearer header → filter → provider → mock introspector → authorization | **Does not call AS over HTTP**, but goes through the real chain |
| **MockMvc + HTTP stub AS** | SpringOpaqueTokenIntrospector sends POST, credentials, parses JSON, filter/provider | **Yes**, to a test-controlled HTTP stub |
| **End-to-end staging AS** | TLS connection, registration, token lifecycle, revocation, and real gateway | Yes, to an authorized integration AS |

**Which test goes through which layer must be stated clearly.** If a report states “introspection was tested” while only using `.with(opaqueToken())`, that conclusion is overly broad.

## 3. The original contract of RFC 7662

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) defines token introspection for the AS and protected resources.

Example RS request:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-token-T>&token_type_hint=access_token
```

The AS may return a valid token:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "orders-subject-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Or:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**`active` is a required field**. The remaining fields are optional according to the RFC, but may be **required in the RS's own security contract** (for example, Orders requires checking `aud` and `scope`).

A valid introspection query from an RS permitted to inspect tokens, where the token is expired/revoked/unknown or not allowed to be viewed by the RS, receives **`200 {"active":false}`**. Conversely, **the RS's own credentials when calling introspection being wrong** is an authentication error at the introspection endpoint, which may be HTTP `401`. Do not conflate the two conditions into a single error type.

## 4. Test goals: status, metadata, and access decisions

A test case has three outcome layers:

1. **AS/Introspector:** determines whether the token is usable; is the metadata correct?
2. **Spring Security Authentication:** are `BearerTokenAuthentication`, principal, and `GrantedAuthority` created correctly?
3. **RS Authorization:** is the specific endpoint and resource owner/tenant allowed?

Example:

```text
Token A:
  active=true
  scope=orders:read
  aud=Orders
  sub=alice

GET /api/orders/123:
  nếu order owner=alice => có thể cho phép.

POST /api/orders:
  cần orders:write => 403 dù token active.

GET /api/orders/999:
  nếu owner=bob => 403/404 theo policy dù scope đúng.
```

A test that only asserts `active:true` or `200 OK` at introspection does not prove final authorization is correct. Tests must be designed with both **positive paths** and **negative paths**.

## 5. Recommended test pyramid

```mermaid
flowchart BT
    U[Unit: validator, metadata shape, exception mapping] --> W[Spring MVC: Bearer header + mocked introspector]
    W --> H[HTTP contract: WireMock/MockWebServer AS]
    H --> S[Staging E2E: real AS and revoke]
```

Characteristics:

| Group | Speed | What bugs does it catch? | What bugs does it miss? |
| --- | --- | --- | --- |
| Unit | Very fast | Audience/issuer logic, missing claims, mapping | HTTP transport and filter wiring |
| `opaqueToken()` test | Fast | Controller/method authorization against a fake principal | Introspection HTTP, Bearer extraction |
| Mock introspector bean | Medium | Spring filter/provider wiring, 401/403, authorities | Wire format, Basic credentials, AS JSON parsing |
| HTTP stub contract | Medium | POST/body/header, response JSON, HTTP errors, TLS depending on test | Real registration/AS state |
| E2E staging AS | Slower | Lifecycle/revocation, real network, issuer, secrets rotation | Every parser edge case unless fixtures are actively created |

**Do not use a single test type to replace all others.** Many unit tests without an HTTP contract can still lead to production having a wrong `Authorization` header or sending tokens in the URL.

## 6. Declaring safe fixtures

Put **fake tokens unlike production** in tests:

| Fixture ID | AS content/response | Used to check |
| --- | --- | --- |
| `token-orders-read` | `active:true`, `scope=orders:read`, `aud=Orders` | Auth success, GET Orders |
| `token-orders-write` | `active:true`, `scope=orders:write`, `aud=Orders` | POST/write |
| `token-billing-only` | `active:true`, `scope=billing:read`, `aud=Billing` | Audience mismatch |
| `token-revoked` | `active:false` | Revocation |
| `token-expired` | `active:false` or past `exp` per AS contract | Expiry |
| `token-unknown` | `active:false` | Unknown token |
| `token-missing-sub` | `active:true` but without `sub` | Fail closed if endpoint requires owner |
| `token-missing-aud` | `active:true` but without `aud` | Fail closed when audience is required |
| `token-no-scope` | `active:true` without scope | Does not generate sensitive permissions |
| `token-dpop-bound` | `active:true`, `cnf.jkt` | Separate sender constraint test |
| `token-mtls-bound` | `active:true`, `cnf.x5t#S256` | Separate certificate check test |

The AS should return **JSON with only `active:false`** for inactive tokens in privacy contract tests; do not require the AS to disclose the revocation/expiry reason to the RS.

Do not hardcode or copy **real access tokens, refresh tokens, real client secrets, or user emails** into fixtures or snapshot tests.

## 7. An important point to understand: a mock principal is not the same as testing introspection

Spring Security Test has:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
```

In Java source, **imports must be on one line**; here it can be written in full:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
```

Usage:

```java
mvc.perform(get("/api/orders/123").with(opaqueToken()))
   .andExpect(status().isOk());
```

`opaqueToken()` **attaches a fake `BearerTokenAuthentication` to the request security context**. It does not prove the AS received the token, nor does it prove `OpaqueTokenIntrospector` parsed `active`.

Therefore:

- Use `opaqueToken()` for controller/method security tests.
- Use `Authorization: Bearer ...` with a mock introspector to test the Spring authentication pipeline.
- Use an HTTP stub AS to test `SpringOpaqueTokenIntrospector` and the wire-level contract.
- Use a real staging AS when you need to check revocation/lifecycle.

**Never report “introspector tested successfully” solely from a test containing `.with(opaqueToken())`.**

## 8. Preparing dependencies for each test level

A Spring Boot application typically needs the Resource Server starter and test support:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-oauth2-resource-server"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"

    // Chỉ khi cần HTTP stub WireMock:
    testImplementation "org.wiremock:wiremock:<approved-test-version>"
}
```

`<approved-test-version>` is a placeholder that must be replaced with a valid version in the project's dependency management. Do not treat it as a version that can be resolved from Gradle.

For Maven:

```xml
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-test</artifactId>
  <scope>test</scope>
</dependency>
```

Spring Boot 3.x, 4.x and Spring Security 6.x, 7.x have package/API differences. **Do not mix 7.x test code with a 6.2 application without checking the BOM/Javadoc**. This lesson uses Java 17+ with some snippets for Spring Framework 6.2+; differences are noted explicitly.

Do not put test-only HTTP stub servers or mock introspectors into production dependencies.

## 9. Pure unit test for the OpaqueTokenIntrospector contract

Interface in the Servlet resource server:

```java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

A small fake helps unit test logic **without creating network traffic**:

```java
final class FixtureIntrospector implements OpaqueTokenIntrospector {

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (!"token-orders-read".equals(token)) {
            throw new BadOpaqueTokenException("Inactive test token");
        }

        Map<String, Object> attrs = Map.of(
            "sub", "orders-user-42",
            "scope", "orders:read",
            "aud", List.of("https://api.example.com/orders"),
            "iss", "https://auth.example.com",
            "exp", 1893492900L
        );

        return new DefaultOAuth2AuthenticatedPrincipal(
            "orders-user-42",
            attrs,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    }
}
```

In the example, imports from `java.util` and Spring Security are needed; this is a **test-only fixture**, not a production introspector implementation.

Some decisions:

- Invalid tokens make `introspect` fail with `BadOpaqueTokenException`.
- The test principal already has the corresponding `GrantedAuthority`. This is behavior **defined by the fake itself**, and does not prove Spring's HTTP parser.
- `exp` in the example is an assumed future timestamp for testing; when writing long-lived tests, timestamps should be generated from a fake `Clock` instead of relying on a fixed point in time.

Test case:

```java
class FixtureIntrospectorTest {

    private final OpaqueTokenIntrospector introspector =
        new FixtureIntrospector();

    @Test
    void knownTokenHasExpectedPrincipal() {
        OAuth2AuthenticatedPrincipal p =
            introspector.introspect("token-orders-read");

        assertEquals("orders-user-42", p.getName());
        assertEquals("orders:read", p.getAttribute("scope"));
        assertTrue(p.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        ));
    }

    @Test
    void unknownTokenNeverBecomesAuthenticated() {
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("token-unknown"));
    }
}
```

This unit test is good for checking local fixture/logic, **and does not replace testing the AS's HTTP 200/`active:false`**.

## 10. Writing an audience validator as a testable wrapper

An Orders RS must reject a token meant exclusively for Billing, even if the AS returns `active:true`. If the AS already enforces audience per caller, the contract must prove it; if the RS checks it itself, a wrapper can be used:

```java
public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object audience = principal.getAttribute("aud");

        boolean matches = (audience instanceof String value
                && value.equals(expectedAudience))
            || (audience instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!matches) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        return principal;
    }
}
```

Key imports (placed properly in the Java file):

```java
import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
```

**If `aud` is absent or of the wrong type, the wrapper fails closed.** If the AS returns audience as a string or collection, both are handled. Do not do substring matching like `"api/orders".contains(...)`.

The wrapper does not automatically check `iss`, expiry, tenant, or sender constraints; achieving the full contract requires separate validation layers.

## 11. Does the audience unit test cover enough branches?

Instead of only testing a token with the right audience, also check:

| `aud` from principal | Expected audience | Result |
| --- | --- | --- |
| String `https://api.example.com/orders` | Orders | Allow |
| List containing Orders and Reports | Orders | Allow if multi-audience is permitted by policy |
| String Billing | Orders | Reject |
| List containing only Billing | Orders | Reject |
| Missing `aud` | Orders | Reject |
| `aud: 42` | Orders | Reject |
| String `https://api.example.com/orders-admin` | Orders | Reject |
| String with different case/port/path | Orders | Reject unless the contract explicitly normalizes |

JUnit pseudocode with Mockito:

```java
@Test
void refusesBillingOnlyToken() {
    OpaqueTokenIntrospector remote = mock(OpaqueTokenIntrospector.class);

    OAuth2AuthenticatedPrincipal billing = new DefaultOAuth2AuthenticatedPrincipal(
        "u-42",
        Map.of("aud", List.of("https://api.example.com/billing")),
        List.of()
    );

    when(remote.introspect("token-billing")).thenReturn(billing);

    var orders = new AudienceCheckingIntrospector(
        remote, "https://api.example.com/orders"
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> orders.introspect("token-billing"));

    verify(remote).introspect("token-billing");
}
```

`mock`/`when`/`verify` are Mockito APIs; the example needs imports. It tests logic **developed by the application**, and does not claim that built-in Spring Security checks audience this way.

## 12. Testing issuer and tenant similarly, without equating them with audience

In a multi-issuer or multi-tenant system, the conditions are independent:

- `iss` must be in the trusted issuer set for the RS and match the AS being called.
- `aud` must match the current Orders resource.
- `tenant` (if present) must match the tenant boundary of the request/token according to the contract.
- The OAuth client's `client_id` does not substitute for the user's `sub` or the RS's ID.
- `scope` must grant the right action, not merely have `active:true`.

Test matrix:

```text
active=true + Orders audience + correct issuer + correct tenant -> eligible.
active=true + Orders audience + wrong issuer                 -> reject.
active=true + Billing audience + correct issuer              -> reject.
active=true + correct audience + other tenant                -> reject.
active=true + correct metadata but missing owner of order   -> reject.
```

Do not blindly trust `iss` in an unauthenticated header/request. If the response does not include `iss` per the contract, the issuer may be bound via the configured introspection endpoint or another AS mechanism, **but the evidence and tests must be stated explicitly**.

If pairwise `sub` per RS/tenant is used, verify stability within the RS and **do not** require the same `sub` between Orders/Billing when privacy policy intentionally separates them.

## 13. Testing scope and GrantedAuthority mapping

With an introspection response:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "orders-user-42"
}
```

Spring Security opaque resource server normally converts each scope into an authority:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Assertions needed:

1. `orders:read` leads to `SCOPE_orders:read`.
2. Do not auto-create `SCOPE_orders:write` when the response does not contain that permission.
3. Empty or missing scope → no sensitive permissions.
4. Custom `roles`/`groups` names are not automatically treated as scopes.
5. If the application uses a custom converter, test mapping at that exact converter/provider.
6. Try strange scopes and mistyped data: the parser must reject/downgrade permissions per contract, not escalate permissions.

A request with a valid token that lacks `orders:write` is **authenticated, lacking authorization**; depending on the handler and endpoint, the result is usually `403`, unlike `401` for an invalid token.

## 14. Quick controller testing with `opaqueToken()`

In Spring Security Test, a short way to create a principal:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readEndpointAllowsInjectedOpaquePrincipal() throws Exception {
    mvc.perform(get("/api/orders/123")
            .with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
       .andExpect(status().isOk());
}
```

To attach a custom principal:

```java
OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "orders-user-42",
        Map.of(
            "sub", "orders-user-42",
            "aud", List.of("https://api.example.com/orders")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mvc.perform(get("/api/orders/123")
        .with(opaqueToken().principal(principal)))
   .andExpect(status().isOk());
```

In these snippets, `/api/orders/123` and the controller/owner fixture are **assumed to exist**; the test must create the right data so that a 200 response is genuinely accurate.

**Mandatory limitation to note in tests:** `opaqueToken()` does not call `OpaqueTokenIntrospector`. It does not prove AS credentials, JSON `active`, HTTP POST, audience validation in a custom introspector, or the response parser.

## 15. Why tests using `opaqueToken()` can create a false sense of security

Example:

```java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
   .andExpect(status().isOk());
```

This test can pass even when:

- Production `introspection-uri` points to the wrong host.
- The AS returns `{"active":false}` for a real token.
- `OpaqueTokenIntrospector` is configured to accept tokens without `aud`.
- `DefaultBearerTokenResolver` unintentionally accepts query tokens.
- The RS client secret is wrong.
- The AS times out in production.

It checks authorization with a **pre-built Authentication**. Its value lies in being fast and isolating controller/method security; it is not useless.

Correct way to present the report:

```text
PASS: controller authorization for an injected opaque principal.
NOT TESTED: HTTP bearer extraction, introspection network,
            AS active status, token metadata parsing and binding.
```

A complete test suite **combines** `opaqueToken()` with at least one integration test using a raw Bearer header.

## 16. MockMvc going through the real BearerTokenAuthenticationFilter

To check the Spring Security filter/provider path, send a real HTTP header and mock `OpaqueTokenIntrospector`.

With Spring Framework 6.2+ (for example Boot 3.4+ or Boot 4.x), `@MockitoBean` can be used:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersBearerFlowIT {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void bearerHeaderReachesIntrospector() throws Exception {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-user-42",
                Map.of(
                    "sub", "orders-user-42",
                    "scope", "orders:read",
                    "aud", List.of("https://api.example.com/orders")
                ),
                List.of(
                    new SimpleGrantedAuthority("SCOPE_orders:read")
                )
            );

        when(introspector.introspect("token-orders-read"))
            .thenReturn(principal);

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer token-orders-read"))
           .andExpect(status().isOk());

        verify(introspector).introspect("token-orders-read");
    }
}
```

Typical imports:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
```

**Version note:** `@MockitoBean` belongs to Spring Framework 6.2+; older Spring Boot/Spring Framework versions typically use Spring Boot's `@MockBean`. Boot 4 has some changed test auto-config packages, so check the project's BOM before copying imports. The code above is an **illustrative sample**, and is not claimed to compile as-is because STEP 4 lessons do not run builds/tests.

### Conditions for the test to be meaningful

- `MockMvc` must load the **Spring Security filter chain**.
- The app has `oauth2ResourceServer(...opaqueToken(...))` and a real endpoint.
- The mocked bean is the **actual bean used by the provider**, not a new disconnected bean; if bean names/DSL overrides differ, verify with `verify(introspector)`.
- The resource owner/tenant fixture allows `orders-user-42` to read order 123.
- If the app requires additional issuer/audience, the mock principal must carry the corresponding claims.

## 17. MockBean, MockitoBean, and the reliability of mock replacement

Ways to override beans vary by Spring release:

| Approach | Common environment | Notes |
| --- | --- | --- |
| `@MockBean` | Older Spring Boot 3.x | May be deprecated in newer releases |
| `@MockitoBean` | Spring Framework 6.2+ | Overrides bean for the test context |
| `@TestConfiguration` + `@Primary` | Multiple versions | Needs proper import/scan, avoid bean ambiguity |
| DSL `.introspector(custom)` | Test/application-specific | May replace the entire auto-configured bean |

**Do not only assert HTTP status; call `verify(mock).introspect(token)`** to confirm the mock was actually invoked. If `verify` fails while the request still returns 200, another filter/authorization rule might be letting it through.

With `@MockitoBean`, the `enforceOverride=true` option makes the test fail if overriding a bean is expected but no such bean exists. However, if the application creates the introspector via conditional auto-config or a different test context slice, determine the bean lifecycle before enabling the option.

Mocking should not alter production application behavior. Keep annotations/fixtures in test source only.

## 18. Testing invalid tokens with a mock introspector

Invalid token case:

```java
@Test
void inactiveTokenIsRejected() throws Exception {
    when(introspector.introspect("token-revoked"))
        .thenThrow(new BadOpaqueTokenException("Inactive token"));

    mvc.perform(get("/api/orders/123")
            .header("Authorization", "Bearer token-revoked"))
       .andExpect(status().isUnauthorized());

    verify(introspector).introspect("token-revoked");
}
```

`BadOpaqueTokenException` is the exception for Spring Security resource-server introspection. The Spring authentication provider/filter handles the error path according to configuration, usually resulting in **401** with a Bearer challenge.

This is an important test but has a limitation: it **does not prove that `SpringOpaqueTokenIntrospector`'s HTTP parser turns `{"active":false}` into an error**. That part requires an HTTP stub test at the next layer.

Do not successfully create a `DefaultOAuth2AuthenticatedPrincipal` for a revoked token and hope the controller remembers to check `active` on its own. Inactive logic must prevent authentication from being created.

## 19. Testing the distinction between invalid tokens and insufficient permissions

There are three scenarios:

| Token | Request | Expected |
| --- | --- | --- |
| No Bearer token | GET endpoint requiring `authenticated` | Usually `401` |
| Inactive/revoked token | GET Orders | Usually `401 invalid_token` |
| Active token with only `orders:read` | POST Orders requiring `orders:write` | Usually `403 insufficient_scope` |
| Active token with scope but wrong owner | GET another user's order | `403` or `404` per policy |

If using `MockMvc`, an appropriate test:

```java
@Test
void readTokenCannotCallWriteEndpoint() throws Exception {
    givenIntrospectionFor("token-orders-read",
        "orders-user-42", "orders:read");

    mvc.perform(post("/api/orders")
            .header("Authorization", "Bearer token-orders-read")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"item\":\"book\"}"))
       .andExpect(status().isForbidden());
}
```

`givenIntrospectionFor` is an **assumed test helper**, not a Spring API. Pay attention to CSRF configuration: if the API uses cookies/sessions, `POST` may be blocked by CSRF before authorization; distinguish CSRF errors from missing scope. Only in a **stateless Bearer-only** API with an appropriate CSRF policy does the test accurately measure `insufficient_scope`.

Do not “fix a 403 test” by disabling all authorization or adding `SCOPE_orders:write` to the fake principal; check the real reason.

## 20. HTTP stub: testing SpringOpaqueTokenIntrospector itself

When you want to test the **wire contract**, do not mock `OpaqueTokenIntrospector`. Use the real implementation with an AS stub.

A test server such as **WireMock** can run at `http://127.0.0.1:<random-port>`. Loopback HTTP is allowed only in tests; staging/prod must use TLS with proper trust.

```mermaid
sequenceDiagram
    autonumber
    participant T as JUnit/MockMvc
    participant RS as Spring Resource Server
    participant I as SpringOpaqueTokenIntrospector
    participant Stub as WireMock AS
    T->>RS: GET /api/orders/123 Bearer token-orders-read
    RS->>I: introspect(token-orders-read)
    I->>Stub: POST /oauth/introspect, Basic RS credential, token body
    Stub-->>I: 200 active=true, scope/aud/sub
    I-->>RS: OAuth2AuthenticatedPrincipal
    RS-->>T: 200 nếu đủ scope + owner
```

The test must measure:

- HTTP method is **POST**.
- `Content-Type: application/x-www-form-urlencoded`.
- Body contains `token=T` (and hint if configured by the app).
- RS credentials are present on the request to the AS.
- URI does not contain `?token=T`.
- `active:false` causes introspection to fail.
- Scopes are mapped by the parser to `GrantedAuthority`.
- No raw token appears in access logs/metrics.
- Timeouts, HTTP 401/429/500, and malformed JSON are not converted into an authenticated principal.

WireMock/MockWebServer are **not** mandatory Spring Security libraries; choose one according to your project's test stack.

## 21. WireMock example with a dynamic port

Pseudocode close to Java/JUnit 5:

```java
@SpringBootTest
@AutoConfigureMockMvc
class HttpIntrospectionContractIT {

    static final WireMockServer as =
        new WireMockServer(options().dynamicPort());

    static {
        as.start();
    }

    @Autowired
    MockMvc mvc;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> as.baseUrl() + "/oauth/introspect"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "local-fixture-secret"
        );
    }

    @AfterAll
    static void stopStub() {
        as.stop();
    }

    @BeforeEach
    void resetStub() {
        as.resetAll();
    }

    @Test
    void activeTokenIsSubmittedByPost() throws Exception {
        as.stubFor(post(urlEqualTo("/oauth/introspect"))
            .withHeader("Authorization", matching("Basic .+"))
            .withRequestBody(containing("token=token-orders-read"))
            .willReturn(okJson("""
              {
                "active": true,
                "sub": "orders-user-42",
                "scope": "orders:read",
                "aud": ["https://api.example.com/orders"]
              }
              """)));

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer token-orders-read"))
           .andExpect(status().isOk());

        as.verify(postRequestedFor(urlEqualTo("/oauth/introspect"))
            .withRequestBody(containing("token=token-orders-read")));
    }
}
```

**This is an illustrative skeleton**, not a complete test file:

- Proper WireMock 3.x/JUnit/MockMvc imports are required.
- Use the WireMock static DSL or `as.stubFor`/`as.verify` consistently.
- `@DynamicPropertySource` is processed by Spring Test when creating the context; the static server must start **beforehand**.
- The stub needs a matching controller, security chain, and owner data configuration.
- If the app already defines a custom `OpaqueTokenIntrospector` bean, these properties may **not be used**; the test must verify that the actual bean is `SpringOpaqueTokenIntrospector` or a decorator using this URI.
- Boot test autoconfigure package APIs differ across major versions; look up the actual version.
- The test example does not enable TLS because it is a test loopback server. Staging E2E must test TLS/hostname separately.

**The success signal is not just GET 200:** WireMock must record the exact HTTP request that the introspector sent.

## 22. Checking the RS's exact Basic credentials

In the contract test, the header:

```http
Authorization: Basic <base64-encoded-client-id-and-secret>
```

belongs to the **RS when calling AS introspection**, completely different from:

```http
Authorization: Bearer token-orders-read
```

which belongs to the **client when calling the RS**.

A safe test should verify appropriate credentials without logging real values:

- The RS uses test-only credentials `orders-rs-test`.
- The header to the AS is not the user's Bearer token.
- The secret is supplied from test properties/fixtures, not a hardcoded production key.
- The request body does not contain the RS client secret.
- The URL/query does not contain the token or secret.
- The header is not forwarded to endpoints outside the trusted stub/AS.

**Spring Security 6.5/7 note:** The builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(uri).clientId(rawId).clientSecret(rawSecret).build()` handles credential encoding for Basic authentication; the inputs are **raw/unencoded** ID and secret. Projects upgrading from older APIs should include test cases with `+`, `:`, `%`, or special characters per the contract to avoid double encoding and AS authentication failures.

Do not assert the secret by printing the entire request into CI test failure output; you can match internally inside the matcher and report only pass/fail.

## 23. Testing JSON `active:false` must go through the HTTP parser

Mock AS returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

The test must verify:

1. HTTP introspection returns **200** because the request was validly processed by the AS.
2. `SpringOpaqueTokenIntrospector` **does not** return an authenticated principal.
3. Spring Resource Server rejects the Bearer token at the API.
4. No `sub`, `reason`, or `client_id` metadata is returned for an inactive token.
5. Logs are not labeled “AS down” when in reality the AS confirmed the token is inactive.

An assertion in the HTTP stub test:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .willReturn(okJson("{\"active\":false}")));

mvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer token-revoked"))
   .andExpect(status().isUnauthorized());

as.verify(postRequestedFor(urlEqualTo("/oauth/introspect"))
    .withRequestBody(containing("token=token-revoked")));
```

If the test reports 200 even though the AS returns `active:false`, check for a **bypassed validation path**: a custom introspector, a lingering mock bean, a filter chain mismatch, or a `permitAll` endpoint.

## 24. Distinguishing AS 401 from an inactive token in tests

Two very different HTTP outcomes:

**A — Inactive user token**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**B — RS credentials calling the AS were rejected**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Test case B needs to ensure:

- No valid `OAuth2AuthenticatedPrincipal` is created.
- An AS `401` is not replaced with “token revoked” in the audit log.
- It does not fall back to “accept any Bearer” authentication.
- The response to the client does not leak the AS client ID/secret or request body.
- Metrics distinguish RS authentication failure at the AS from an inactive user token.

**The RS's public HTTP status** when AS credentials are wrong depends on Spring exception mapping/application handler: it may be 5xx or another controlled status, **there is no need to rigidly assert 401**. The core assertion is that **the protected request returns no content and is not authenticated**.

According to RFC 7662, if the RS caller is allowed to call the introspect endpoint but is not allowed to view a **specific token**, the AS should return `active:false` instead of disclosing the reason. Add an out-of-audience token test in the AS stub per that policy.

## 25. Testing malformed responses and other AS statuses

Failure cases worth including in the suite:

| AS HTTP | Body | RS behavior to guarantee |
| --- | --- | --- |
| 200 | `{"active":true,...}` with sufficient metadata | Authenticate if all checks pass |
| 200 | `{"active":false}` | Do not authenticate |
| 200 | `{}` | Do not authenticate; `active` is required |
| 200 | `{"active":"true"}` | Do not accept wrong type as boolean true |
| 200 | `{"active":null}` | Do not accept |
| 200 | Truncated JSON | Do not authenticate |
| 200 | Wrong Content-Type | Per parser/contract, must not fail open |
| 200 | `{"active":true}` missing `aud` when RS requires it | Reject by validator |
| 200 | `{"active":true,"exp":...}` in the past | Per AS/RS expiry contract, do not accept |
| 401 | Wrong RS credentials | AS integration error, fail closed |
| 403 | RS lacks introspection permission | AS integration error, fail closed |
| 429 | Rate limited | Do not return protected data, bounded backoff |
| 500/503 | AS error | Do not return protected data |
| Timeout | No trustworthy response | Do not return protected data |
| TLS/certificate error | Trust not established | Do not disable certificate validation |

**What needs to be tested is the security invariant**; the final error message at the API may differ depending on Spring version, exception handler, and gateway.

Do not write a fake AS that “returns `active=true` on error” because it will fail to detect production fail-open bugs.

## 26. Testing metadata with varying types

RFC 7662 allows many optional fields; data from the AS must be parsed/validated according to the contract.

For example, `aud` can be a string or a list:

```json
{"active":true,"aud":"https://api.example.com/orders","scope":"orders:read"}
```

```json
{"active":true,"aud":["https://api.example.com/orders"],"scope":"orders:read"}
```

If a custom validator only accepts a list, the string case is rejected even though the AS is valid; if the validator converts every object using `toString()`, invalid data might slip through.

Cases to test:

- `scope` is a space-delimited string per RFC 7662, `orders:read orders:write`.
- `aud` string/list per AS contract, no substring-match.
- `sub` may be absent for machine-to-machine tokens; require it only when the endpoint needs user identity.
- `client_id` is only the OAuth client, do not use it in place of user ID.
- `exp`/`iat`/`nbf` are standard numeric timestamps; do not accept malformed structures if the validator requires them.
- `iss` is trusted according to AS config and issuer rules.
- `cnf` if the token is DPoP/mTLS-bound must be checked separately per profile.

If tests only have one “pretty” JSON response, the parser may fail when another AS/issuer returns a valid but slightly different shape.

## 27. Testing expiry and not-before with a fake Clock

Time-based tests should not use:

```java
Thread.sleep(2000);
```

Because it is slow, flaky, and does not test exact boundaries. For application-written validators, inject `java.time.Clock` to test:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Test the boundaries:

| `exp` / `nbf` | Fake time | Expected |
| --- | --- | --- |
| `exp = now + 60s` | now | Valid if other conditions pass |
| `exp = now` | now | Expired; reject |
| `exp = now - 1s` | now | Reject |
| `nbf = now + 10s` | now | Not yet usable |
| `nbf = now` | now | May be usable |
| `nbf = now - 1s` | now | May be usable |
| Token revoked before exp | now | AS returns inactive, reject |
| Token missing exp | now | Handle per AS/RS contract; do not cache indefinitely by default |

In RFC 7662, the AS is responsible for determining `active` based on the token's state, usually including time window/revocation. If the application has its own `exp`/`nbf` validator, test the exact boundaries to guard against a misconfigured AS.

**Do not claim that built-in `SpringOpaqueTokenIntrospector` automatically checks all `aud`/`nbf`/`exp` per application policy**. Constraints beyond `active` must be verified through the AS contract or RS custom logic.

## 28. Testing introspection caching and revocation

If the application has a cache wrapper around the introspector, test both performance and correctness:

```text
10:00:00 Token T -> AS active=true, expires=10:10.
10:00:01 RS cache active=true TTL=5s.
10:00:02 AS revoke T.
10:00:03 Request khác dùng T -> có thể hit stale cache.
10:00:06 TTL hết -> AS active=false -> RS từ chối.
```

**Key takeaway:** opaque tokens allow the AS to change state, but caching can create a **revocation visibility window**.

Tests must assert:

- Cache miss → calls delegate exactly once.
- Cache hit within TTL → policy allows using the cached value.
- TTL expired → re-introspects.
- `exp` earlier than configured TTL → cache stops before `exp`.
- Invalidation/revocation event → entry is invalidated if the architecture supports it.
- AS errors are not cached as `active:true`.
- Unknown tokens may have a negative cache policy; understand that tokens with `nbf` in the future can change state.
- Do not store raw tokens in cache keys/logs; use HMAC or a protected alias.
- Per-RS/tenant responses must not be reused in another context.

If there is no custom cache, do not write tests expecting `SpringOpaqueTokenIntrospector` to cache automatically. Caching is an **application design**, and that component itself needs testing.

## 29. Cache tests without sleep: fake clock and call counter

An easily testable model:

```java
final class MutableClock extends Clock {
    private Instant now = Instant.parse("2030-01-01T10:00:00Z");

    void advance(Duration duration) {
        now = now.plus(duration);
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return Clock.fixed(now, zone);
    }

    @Override
    public Instant instant() {
        return now;
    }
}
```

In the test, the fake/cache wrapper is injected with `Clock` and an `AtomicInteger calls`:

```text
first call: delegate.calls = 1
same T within TTL: delegate.calls = 1
clock.advance(TTL + epsilon)
same T after TTL: delegate.calls = 2
AS now returns inactive: access denied
```

With multiple replicas, shared cache consistency, distributed invalidation, and race conditions must also be tested; a fake clock in a single JVM **does not prove** production Redis/cluster works properly.

Do not use `Thread.sleep` to test TTL boundaries just because it is easy to write; it can cause flaky tests when CI is slow or scheduling jitter occurs.

## 30. Cache isolation: issuer, Resource Server, and tenant

A serious bug:

```text
cache[HMAC(T)] = active=true + scope=orders:read + sub=orders-user.

Billing introspect T:
  cache hit returns Orders metadata
  -> Billing thấy dữ liệu Orders hoặc dùng nhầm quyền.
```

The cache key needs to bind the **trust context** of the caller, for example:

```text
issuer_id | resource_server_id | tenant_id | policy_version
    | HMAC(K_cache, raw_access_token)
```

Tests:

1. Orders queries T: delegate returns Orders projection.
2. Billing queries T: **does not** hit Orders projection.
3. Tenant A queries T: does not return tenant B's `sub`.
4. Staging and production issuers do not share a token cache.
5. Policy version changes invalidate old cache entries.
6. Do not expose raw tokens in cache keys/debug dumps.
7. Ensure authorization metadata comes only from the authenticated caller, not an arbitrary `resource_server_id` from client query/header.

**An HMAC fingerprint is still sensitive data that can correlate requests**; the HMAC key must be protected, retention must be bounded, and metrics should not use token fingerprints as high-cardinality labels.

## 31. Testing network failures: timeout, connection refused, and AS overload

A contract test does not only have instant responses. Use an HTTP stub to simulate:

- Connect timeout.
- Read timeout/response delay.
- Connection reset.
- HTTP 429 with retry indication.
- HTTP 503/500.
- Invalid TLS server certificate.
- Redirect to another host.
- AS returns partial body then disconnects.

Goal:

```text
AS unavailable / no trusted result
  -> no authenticated principal from that request
  -> no business data response
  -> bounded retries, bounded latency
  -> operational error metric without raw token
```

**Do not assume the public HTTP API must always return 401 when the AS times out**: this is an inability-to-verify error, different from the AS confirming `active:false`. Depending on the handler, the RS may return 503 or 5xx; tests should assert that protected content is not returned and the error is classified properly.

Also do not “fall back to offline JWT checking” or `acceptBearerTemporarily()` if the architecture requires introspection and there is no security policy for a fallback.

## 32. Testing quantitative timeout and retry budgets

Suppose the application requires:

```text
connect timeout = 1s
read timeout = 2s
max attempts = 2
total introspection budget <= 4s
circuit breaker opens after sustained failures
```

This is an **SLO example**, not a Spring Security default.

Test assertions:

- No infinite retries.
- The number of requests received by the AS stub ≤ policy.
- Requests do not hang indefinitely when the AS stalls.
- Delay exceeding the budget → fail closed.
- Retries do not send the bearer token to a new host via redirect.
- The circuit breaker does not turn a failure into a valid principal.
- When the AS recovers, the system can verify the token properly again (no imaginary `active:true` cache).

If using `RestClient`/`RestTemplate`/a custom HTTP connector, the test must ensure **the production introspector itself uses this client**. Putting YAML `app.security.introspection.timeout: 2s` without binding/using it in code **does not prove the timeout is active**.

## 33. The concurrency problem: 100 requests with the same opaque token

Suppose 100 concurrent requests all carry T while the cache is empty. If every request calls the AS, the RS may cause an **introspection stampede**.

Multi-thread test:

1. Use `CountDownLatch` to start multiple calls concurrently.
2. Ensure the `OpaqueTokenIntrospector`/wrapper is thread-safe.
3. The cache may use single-flight if designed by policy.
4. Results for all requests must enforce the **same authentication policy**, without a race skipping a check.
5. If the AS returns inactive mid-way, do not return an active principal from unverified data.
6. If the cache invalidates on revocation, subsequent requests must observe the new state within the SLA.
7. Do not mix responses of T1 and T2.
8. Connection pool and timeouts do not cause unbounded thread pool/resource exhaustion.

Look at **consistency and failure boundaries**, not just counting delegate calls. Single-flight is an optional optimization; if absent, tests should measure QPS/latency and confirm no fail-open.

## 34. Testing privacy of introspection metadata

An `OAuth2AuthenticatedPrincipal` may contain:

```json
{
  "active": true,
  "sub": "orders-sub-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900,
  "username": "alice@example.com"
}
```

Do not serialize `principal.getAttributes()` directly to an API response or logs for debugging.

Tests should confirm:

- Controllers return only DTOs with allowed data, not the entire introspection response.
- Logs do not contain the raw opaque token, `Authorization` header, or AS client secret.
- If `username`/email is not needed, the RS does not use/disseminate it.
- With per-RS AS projection, Orders does not see Billing fields.
- Pseudonymous `sub` per RS/tenant is not mapped incorrectly.
- Error responses do not disclose the token record or internal AS reasons.
- Cache TTL and backup retention are appropriate.

A “full introspection response” snapshot test that stores real emails/user IDs can itself create a **new privacy leakage**. Use fake data and assert the fields allowed to exist instead of snapshotting all metadata.

## 35. Token binding: testing the introspector is not enough to verify DPoP/mTLS

If an opaque access token is sender-constrained:

- For **DPoP** (RFC 9449), the RS must check the DPoP proof signature, `jti`, `htm`, `htu`, `ath`, and that the public key thumbprint matches `cnf.jkt`.
- For **mTLS certificate-bound** tokens (RFC 8705), the RS must check that the client certificate/peer thumbprint matches `cnf.x5t#S256`.
- Introspection `active:true` only confirms the status and returns confirmation metadata; **it does not prove the current request possesses the private key**.

Example metadata:

```json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "<bound-public-key-thumbprint>"
  }
}
```

Tests:

| Test path | Expected |
| --- | --- |
| Introspection returns `cnf.jkt` | Parser preserves metadata correctly per contract |
| Request has DPoP proof signed with wrong key | RS rejects |
| Request has token T without proof | RS rejects if T is DPoP-bound |
| Request is mTLS-bound but peer cert differs | RS rejects |
| Introspection missing `cnf` when binding is required | Fail closed |

**Do not conclude DPoP/mTLS is tested just because `OpaqueTokenIntrospector` returns a principal.** Sender binding usually lives in a separate proof/TLS verification layer; default Spring Bearer resource server does not perform all those checks.

## 36. Multi-issuer and multi-tenant introspection

When the AS does not have only a single issuer:

```text
tenant-A -> https://auth-a.example.com/introspect
tenant-B -> https://auth-b.example.com/introspect
```

Tests must prove:

- A tenant A request does not cause the RS to send tokens to tenant B's AS.
- Do not trust `iss` from the opaque token string or a self-declared client query.
- `AuthenticationManagerResolver` or custom routing is designed with a **trusted tenant context**.
- RS credentials, TLS trust, and cache namespaces are separated per issuer/tenant.
- Tokens from a staging AS are not accepted by a production RS.
- One tenant cannot introspect another tenant's tokens.
- `sub`/scope/audience metadata does not leak across tenants.
- A failure of one AS does not turn the whole system into bearer accept-all.

With opaque tokens, the RS cannot reliably infer the issuer from the payload. Routing must rely on configuration and a verified tenant context, or an approved contract.

## 37. Testing the reactive stack: differences from the Servlet API

| Component | Servlet | WebFlux |
| --- | --- | --- |
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Introspector | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HTTP test | `MockMvc` | `WebTestClient` |
| Principal context | `SecurityContextHolder` | Reactor security context |

Do not copy a test that only uses `MockMvc` over to WebFlux and call that coverage for the reactive introspector.

An illustrative reactive test:

```java
webTestClient.get()
    .uri("/api/orders/123")
    .headers(headers -> headers.setBearerAuth("token-orders-read"))
    .exchange()
    .expectStatus().isOk();
```

This is meaningful as real/properly mocked introspection only when `ReactiveOpaqueTokenIntrospector` has been attached to `SecurityWebFilterChain` and the test server uses the appropriate configuration.

Reactive errors can be represented with `Mono.error(...)`; timeouts/cancellation need to be tested per the Reactor lifecycle. Do not wrap a blocking `OpaqueTokenIntrospector` directly on an uncontrolled event loop.

## 38. Testing rejection of Bearer tokens in query parameters and ambiguous headers

`DefaultBearerTokenResolver` by default accepts Bearer tokens in the `Authorization` header, **without enabling query/form parameters**.

Negative requests:

```http
GET /api/orders/123?access_token=token-orders-read HTTP/1.1
Host: orders.example.com
```

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Basic <credentials>
```

Expectation for a **Bearer-only API and endpoints requiring auth**: do not treat these two requests as valid Bearer authentication.

Also test:

- `Authorization: Bearer` header missing a token.
- Bearer token containing invalid characters.
- Multiple `Authorization` headers/transport ambiguity.
- Header having Bearer and a query token simultaneously per resolver policy.
- Case-insensitive scheme handling per RFC 6750.
- Proxy stripping/mutating `Authorization`.
- Not logging raw tokens in URLs or request headers.

Do not enable query parameters just to make a legacy test pass: that is a path for leaking bearer tokens through URLs, logs, referrers, and monitoring.

## 39. Mandatory test matrix for the introspector

| Layer | Test case | Expected |
| --- | --- | --- |
| **Unit** | Valid fake token | Correct principal |
| Unit | Unknown fake token | `BadOpaqueTokenException` |
| Unit | Valid string `aud` | Pass |
| Unit | Valid list `aud` | Pass |
| Unit | Billing `aud` when Orders required | Reject |
| Unit | Missing `aud` when required | Reject |
| Unit | Wrong-type `aud` | Reject |
| Unit | Wrong `iss` issuer | Reject |
| Unit | Wrong `tenant` | Reject |
| Unit | Missing `sub` when endpoint owner check needs it | Reject |
| Unit | Empty scope | No sensitive permissions |
| Unit | Unknown/wrong-type scope | Do not auto-grant permissions |
| **MockMvc test support** | `opaqueToken()` + `SCOPE_orders:read` | Verify route/method security |
| MockMvc support | Custom principal | Controller sees correct attributes |
| **MockMvc filter** | Valid Bearer header | Provider calls introspector |
| MockMvc filter | Header without Bearer | 401 if endpoint requires auth |
| MockMvc filter | Bad token | 401 or appropriate failure handler |
| MockMvc filter | Active token missing scope | 403 when write required |
| MockMvc filter | Wrong owner/tenant | 403/404 per policy |
| MockMvc filter | Mock introspector not called yet test returns 200 | Test must fail via verify |
| **HTTP stub** | POST form to `/introspect` | AS stub receives the right token |
| HTTP stub | RS Basic credential | Correct, secret not logged |
| HTTP stub | `200 active:true` | Correct principal/authorities |
| HTTP stub | `200 active:false` | Not authenticated |
| HTTP stub | `200 {}` | Not authenticated |
| HTTP stub | `active:"true"` | Do not accept wrong type |
| HTTP stub | Malformed JSON | Not authenticated |
| HTTP stub | AS HTTP 401/403 | Do not fail open |
| HTTP stub | AS 429/500/503 | Do not fail open |
| HTTP stub | Network timeout | Do not fail open |
| HTTP stub | HTTP redirect to unknown host | Do not forward credentials/token |
| HTTP stub | Special chars in RS client secret | Correct encoding per Spring version |
| HTTP stub | Token put in query | Not allowed |
| **Security** | `active:true`, Billing audience | Reject at Orders |
| Security | `active:true`, missing write scope | Reject |
| Security | `active:true`, `exp` in the past | Per contract, not usable |
| Security | `nbf` in the future | Not usable |
| Security | Revoke T | Cannot be used past allowed window |
| **Cache** | Miss then hit within TTL | Call delegate per policy |
| Cache | TTL exceeds `exp` | Bounded |
| Cache | Revocation event | Invalidated properly |
| Cache | Orders/Billing same token | No metadata mixing |
| Cache | Tenant A/B | No metadata mixing |
| Cache | AS outage with expired cache | Fail closed |
| **Concurrency** | 100 requests with same T | No race causing false allow |
| Concurrency | Cache stampede | No unbounded amplification |
| **Privacy** | Logs contain Bearer/secret | Test detects and fails |
| Privacy | Controller returns raw attributes | Test detects and fails |
| **Binding** | DPoP token missing proof | Reject when policy requires |
| Binding | mTLS token wrong cert | Reject when policy requires |
| **Reactive** | WebFlux reactive introspector | Test with WebTestClient |
| **E2E** | Real AS issue/use/revoke | RS state changes per SLA |
| E2E | Token from another issuer | Reject |
| E2E | Credential rotation | Does not create a bypass |

Not every project necessarily has all cases, but the **minimum set** must cover valid tokens, inactive tokens, wrong audience/scope, broken RS credentials, AS outages, the raw Bearer pipeline, and revocation/caching per policy.

## 40. Orders system example: end-to-end test cases

A system:

```text
Issuer:     https://auth.example.com
Introspect: https://auth.example.com/oauth/introspect
RS:         https://api.example.com/orders
Grant:      opaque access token, audience Orders
Scope:      orders:read / orders:write
Owner:      sub and tenant from verified principal
```

End-to-end test design:

**Test A — Valid GET**

AS returns `active:true`, `aud=Orders`, `scope=orders:read`, `sub=alice`. Order 123 belongs to alice/tenant A. Request is allowed.

**Test B — Missing scope**

The same token calls `POST /api/orders` requiring `orders:write`. Spring authorization returns insufficient permissions; do not use permissions found in username/client_id to auto-escalate.

**Test C — Wrong audience**

AS returns `active:true` but `aud=Billing`. The audience validator rejects it, even if the token has a scope with an Orders-like name.

**Test D — Wrong owner**

AS returns valid metadata and the right scope, but order 999 belongs to bob. Business ACL rejects it.

**Test E — Revoked**

AS returns `active:false`. Introspector does not create a principal, API rejects it.

**Test F — AS error 401**

RS credentials sent to the AS are wrong. RS does not return order data; audit logs infrastructure event `introspection_caller_auth_failed`, not “token revoked”.

**Test G — Stale cache**

After revocation, requests may see cached `active:true` within the approved TTL; the test measures the window, then ensures requests after the TTL are rejected.

**Test H — Privacy**

No raw T, client secret, or full introspection JSON appears in responses/logs.

Each test must describe the **fixture data**, **layer tested**, and **security assertions**. If using `opaqueToken()` in Test A while wanting to prove Spring's POST introspection, add a separate HTTP stub test.

## 41. Testing anti-patterns: green results without evidence

| Anti-pattern | Problem | Fix |
| --- | --- | --- |
| Using only `@WithMockUser` | Bypasses the opaque token pipeline | Use Bearer header + introspector |
| Using only `opaqueToken()` | Skips AS/introspection | Add HTTP contract tests |
| Mocking `active:true` for all tokens | Does not check invalid/revoked | Fixture allowlist + negative cases |
| HTTP stub returns body without verifying POST | Might call wrong endpoint/method | Assert request line, form body, credentials |
| Asserting only `status().isOk()` | Does not verify principal/authority/owner | Verify introspector, response identity/ACL |
| Stubbing the entire `AuthenticationManager` | Might skip provider/validation | Mock at the introspector/AS boundary |
| Testing AS timeout where handler returns 200 placeholder | Masks fail-open bug | Assert protected data is not returned |
| Using production tokens in CI | Credential leakage | Test-only synthetic tokens |
| Logging full request/response on test failure | Exposes secrets and PII | Redact logs/traces |
| `Thread.sleep` to test TTL | Slow/flaky | Fake clock |
| Revoke test with cache TTL 0 in every environment | Misses prod cache behavior | Test real cache wrapper with TTL |
| Cache key is token only | Cross-RS/tenant leakage | Namespace policy/tenant/issuer |
| Switching to `@MockitoBean` but mock is unused | Test passes via another path | Verify invocation/bean wiring |
| Treating AS HTTP 401 as `active:false` | Wrong semantics | Separate AS credential failure |
| Skipping `aud` check because `active:true` | Token substitution | Fail-closed audience validator |
| Using JWT decoder tests for opaque | Tests the wrong validation strategy | Test `OpaqueTokenIntrospector` path |
| Attaching DPoP `cnf` to principal and calling it done | Proof not yet verified | Sender-binding negative tests |

Principle: **every test must have evidence that the intended code path was executed**.

## 42. Checklist before considering the introspector tested

### Contract and HTTP client

- [ ] Has test for POST `/introspect` with form-urlencoded body.
- [ ] Has tests for `active:true` and `active:false` from HTTP stub.
- [ ] Has tests for AS 401/403/429/5xx, malformed JSON, and timeout.
- [ ] RS Basic/client credentials are configured properly, not logged.
- [ ] Token does not appear in query strings, URL logs, or redirects.
- [ ] Has TLS/trust/hostname test in an appropriate integration environment.
- [ ] No production secrets/tokens are used in fixtures.

### Spring Security integration

- [ ] Has test for raw `Authorization: Bearer T` through `SecurityFilterChain`.
- [ ] `verify(introspector).introspect(T)` or equivalent confirms wiring.
- [ ] Has separate `opaqueToken()` tests for controller/method authorization.
- [ ] Does not treat `opaqueToken()` as an introspection test.
- [ ] Correct `SCOPE_` mapping, does not create authorities outside the grant.
- [ ] Correct 401 for invalid tokens and 403 for insufficient scope per policy.
- [ ] No other filter silently accepts a token when the introspector rejects it.
- [ ] Servlet/Reactive test APIs are separated to the proper stack.

### Security and operations

- [ ] Audience/issuer/tenant are checked per trust contract.
- [ ] `exp`/`nbf`/revocation are checked at AS/RS with clear responsibilities.
- [ ] AS outage does not fail open.
- [ ] Cache TTL ≤ expiry and revocation SLO; invalidation is tested.
- [ ] Cache isolates issuer, RS, tenant, and policy.
- [ ] Concurrency test ensures races do not accept invalid tokens.
- [ ] DPoP/mTLS-bound tokens have proof/certificate tests if applicable.
- [ ] Principal/claims and logs do not disclose raw tokens/unnecessary PII.
- [ ] Has staging E2E with a real AS for issuance/use/revocation.
- [ ] Distinguished runnable tests in CI from pseudocode examples needing completion.

## 43. Self-check questions

**1. What input does `OpaqueTokenIntrospector` take and what does it return?**  
Takes an access token string; if valid returns `OAuth2AuthenticatedPrincipal`, otherwise throws an appropriate error.

**2. Does using `.with(opaqueToken())` call the introspection endpoint?**  
No. It builds an Authentication for the MockMvc request.

**3. How do you test `BearerTokenAuthenticationFilter` using a real HTTP token?**  
Send an `Authorization: Bearer T` header via `MockMvc` and mock the `OpaqueTokenIntrospector` bean; verify the bean was called.

**4. How do you test that `SpringOpaqueTokenIntrospector` sends a proper HTTP POST?**  
Use a WireMock/MockWebServer AS, assert method/form/header/token and response parsing.

**5. Why must `200 {"active":false}` be rejected?**  
HTTP 200 only indicates the introspection request succeeded; the token is still inactive.

**6. How does an AS returning 401 for wrong RS credentials differ from an inactive token?**  
That is an authentication failure between RS and AS, and does not itself prove the user's token was revoked.

**7. Can an `active:true` token with the wrong audience be used at Orders?**  
No. The RS/AS must enforce the audience contract; if the RS requires `aud` and it is missing/wrong, fail closed.

**8. What authority does `scope=orders:read` usually become?**  
`SCOPE_orders:read`.

**9. Why should an active token missing `orders:write` return 403?**  
Authentication may be valid, but authorization for the write action is insufficient.

**10. In which tests is `BadOpaqueTokenException` used?**  
Testing invalid token paths or tokens rejected by an application validator; do not blindly use it to represent an AS outage.

**11. Should `Thread.sleep` be used to test cache TTL?**  
Not preferred; use a fake `Clock` to test exact boundaries and reduce flaky tests.

**12. Why does the cache key need issuer/RS/tenant?**  
So metadata/projections of another context are not reused and to avoid cross-tenant disclosure.

**13. Does an AS outage allow un-introspected tokens through?**  
No. The RS must fail closed if there is no valid result per policy.

**14. Why are HTTP mock AS tests still not enough for production E2E?**  
Stubs do not fully replicate registration, TLS, certificates, token state, and revocation of a real AS.

**15. Why does `active:true` not automatically allow reading another user's order?**  
Owner/tenant/ACL checks are needed at the business layer.

**16. If a test uses a mock introspector but `verify` sees no call, what should you do?**  
Check `SecurityFilterChain`, resource-server DSL, bean overrides, and matchers; do not treat HTTP 200 as proof of correctness.

**17. Are `@MockitoBean` and `@MockBean` compatible across all versions?**  
No. Follow the Spring Framework/Boot version; `@MockitoBean` belongs to Framework 6.2+.

**18. Is introspection returning `cnf.jkt` enough to prove DPoP?**  
No. The RS must also verify a valid DPoP proof and its binding to the token/key.

**19. Which secrets should test credentials at the AS use?**  
Test-only credentials only, never production secrets.

**20. What is the sign of a trustworthy introspector test suite?**  
It proves both valid and invalid paths, proper HTTP requests, proper caller auth, that audience/scope/ACL are not bypassed, fail-closed behavior when the AS fails, bounded caching/revocation, and no credential leakage.

## 44. References

- [Spring Security — Testing OAuth 2.0 (MockMvc opaqueToken)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): differences between `opaqueToken()` test support, injected `BearerTokenAuthentication`, and mock introspector.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, `active`, scope/authority mapping, custom `OpaqueTokenIntrospector`.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection implementation and constructor/builder.
- [Spring Security — SpringOpaqueTokenIntrospector.Builder Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.Builder.html): builder `clientId`/`clientSecret` and automatic credential encoding.
- [Spring Security — Migration OAuth 2.0 to 7.0](https://docs.spring.io/spring-security/reference/migration-7/oauth2.html): changes in credential handling and API customizations.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): mock override in Spring test context.
- [Spring Framework — @DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): injecting dynamic AS mock URI/port.
- [Spring Security — BearerTokenAuthenticationFilter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): filter receiving Bearer tokens over HTTP.
- [Spring Security — OpaqueTokenAuthenticationProvider Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html): provider using introspector.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authentication, inactive response, metadata, and caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): transport and `WWW-Authenticate`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles/grants/token semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): avoiding token replay/leakage and designing audience/scope.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-bound proof verification.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS-bound token.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): testing OAuth and access token protection.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log redaction and credential privacy.

> **Key takeaway:** Testing `OpaqueTokenIntrospector` must go beyond a test that only builds a mock principal. **`opaqueToken()` tests controller authorization, not HTTP introspection**; `MockMvc` with **Bearer header + mock introspector** tests Spring filter/provider wiring; **HTTP stub AS** tests POST/form/basic credentials, `active:true/false`, parsing, and failures; **staging E2E** tests real token lifecycle/revocation. At every layer, **invalid tokens, wrong audience/scope/tenant, AS outages, or missing metadata must never be turned into an authenticated principal just to keep the system running**. Caches must have a TTL/revocation policy and isolate by issuer/RS/tenant; logs must not expose tokens/secrets; DPoP/mTLS binding must be tested in a separate layer when applicable.
