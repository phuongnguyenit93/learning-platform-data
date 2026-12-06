# WebTestClient with Bearer Tokens

> **Chapter:** Testing Spring Security  
> **Lesson:** WebTestClient with bearer tokens  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Objective:** Know how to use **WebTestClient** to test APIs protected by **Spring Security WebFlux Resource Server** and **OAuth 2.0 opaque access tokens**; distinguish tests that attach a pre-built Authentication via **mockOpaqueToken()** from tests presenting **Authorization: Bearer** through **SecurityWebFilterChain → ReactiveOpaqueTokenIntrospector → Authorization Server**. Build positive/negative tests for HTTP status, Bearer challenge, scope, audience, expiration, tenant, ownership, revocation, caching, AS errors, and zero business side effects. Recognize the boundary between in-process WebTestClient, HTTP live-server tests, Spring MVC/MockMvc, and sender-bound DPoP/mTLS.

## 1. Why test bearer tokens with WebTestClient?

An API can behave correctly in business terms yet **accidentally expose an endpoint**, **assign the wrong authority**, or **accept an unverified opaque token**. Conversely, a valid token can be rejected when AS introspection scope metadata is not mapped properly.

Example:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
Accept: application/json
~~~

In an OAuth 2.0 system using opaque tokens, the Resource Server (RS) typically does not decode the token to verify a local JWT signature; it asks the Authorization Server (AS) via **OAuth 2.0 Token Introspection (RFC 7662)**. The AS may return:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

The RS must also verify that the token is intended for **orders-api**, has not expired, carries **orders:read**, and has permission within the tenant and on Order 123.

**WebTestClient** helps send HTTP requests and verify responses across those boundaries. However, you must choose the **right usage mode**: mocked principal tests, in-JVM filter tests, or real HTTP port tests.

### 1.1. Key questions

- How does WebTestClient differ from MockMvc?
- What does mockOpaqueToken() help test, and which steps does it skip?
- How to send a **raw Bearer token** to trigger ReactiveOpaqueTokenIntrospector?
- Why can a 403 test pass when the failure is CSRF rather than missing scope?
- How to accurately test **401 invalid_token** and **403 insufficient_scope**?
- Is AS active=true sufficient to allow calling orders-api?
- When the AS times out, can a principal be mocked to improve availability?
- What bugs do cache/revocation and concurrent requests cause tests to miss?
- When does WebTestClient run out-of-process and security mutators stop having effect?
- How to ensure denied requests cause zero side effects?

### 1.2. Test suite to build

~~~text
Scope/domain policy unit tests
   + WebTestClient mockOpaqueToken tests
   + Raw Authorization header + fake reactive introspector
   + Real HTTP introspection client + mock AS
   + HTTP live-server/gateway and AS staging contracts
   + Cache, revocation, AS outage and concurrency tests
   + Negative authorization/side-effect regression tests
~~~

Each tier proves **a different aspect**.

## 2. Choosing the right Spring stack: WebFlux, Servlet, and WebTestClient

| Stack | Web security object | Introspector | Commonly used test tool |
|---|---|---|---|
| **Reactive WebFlux** | **SecurityWebFilterChain**, **ServerHttpSecurity** | **ReactiveOpaqueTokenIntrospector** | **WebTestClient** |
| **Servlet Spring MVC** | **SecurityFilterChain**, **HttpSecurity** | **OpaqueTokenIntrospector** | **MockMvc**; MockMvcWebTestClient bridge can be used |

This lesson focuses on **Spring Security WebFlux**. Servlet APIs cannot be copied directly into reactive.

### 2.1. WebFlux and blocking I/O

A reactive pipeline does not mean every library is non-blocking. Using a blocking HTTP client or the wrong Servlet introspector class in WebFlux can block the event loop and cause latency/throughput bugs. HTTP clients and timeouts must be checked to match the runtime.

### 2.2. WebTestClient modes

- **bindToController(...)**: builds controller tests, does not run production security filters by default.
- **bindToApplicationContext(...).apply(springSecurity())**: attaches the in-process WebFlux context with test security.
- **@SpringBootTest + @AutoConfigureWebTestClient**: Boot provides WebTestClient matching the context and web environment.
- **bindToServer().baseUrl(...)**: makes HTTP network calls to a running server.

### 2.3. mockOpaqueToken() is a test-only in-process mutator

SecurityMockServerConfigurers.mockOpaqueToken() creates an OAuth2-authenticated test context when run on an appropriate test exchange. It **is not a token issuer**, **does not call the AS**, and does not turn a fake Bearer token from the Internet into a valid token.

### 2.4. Testing over HTTP network

With bindToServer() or RANDOM_PORT, a Java Authentication object cannot be sent over HTTP via mockOpaqueToken(). The server must process **Authorization: Bearer** and verify credentials itself. Use test tokens accepted by staging/mock AS.

### 2.5. Servlet projects wanting to use WebTestClient

Spring Test has a MockMvcWebTestClient bridge, but test setup differs from WebFlux. In the Servlet stack, MockMvc with SecurityMockMvcRequestPostProcessors.opaqueToken() is usually more direct. Do not use SecurityMockServerConfigurers for an HttpSecurity application and assume the security path is equivalent.

## 3. Bearer opaque token traversing WebFlux SecurityWebFilterChain

~~~mermaid
sequenceDiagram
    autonumber
    participant C as WebTestClient/Client
    participant S as SecurityWebFilterChain
    participant I as ReactiveOpaqueTokenIntrospector
    participant A as Authorization Server
    participant Z as Authorization
    participant D as Domain Service

    C->>S: Authorization: Bearer T
    S->>I: introspect(T)
    I->>A: HTTPS POST /introspect
    A-->>I: active, scope, aud, exp
    I-->>S: Mono<OAuth2AuthenticatedPrincipal>
    S->>Z: Authentication + SCOPE_ authorities
    alt Missing scope
        Z-->>C: 403 insufficient_scope
    else Scope present
        Z->>D: Verify tenant, owner, business policy
        alt Object access denied
            D-->>C: 403 or 404 concealment
        else Allowed
            D-->>C: Business response
        end
    end
~~~

The diagram illustrates a typical architecture; exception handling and headers depend on Spring Security version/customization.

### 3.1. Three independent functions

1. **Token extraction:** reading the Authorization header.
2. **Authentication:** introspecting with a trusted AS and converting metadata into a principal.
3. **Authorization:** checking HTTP/method scopes, tenant, owner, and business policy.

### 3.2. Scope does not replace object authorization

An orders:read token does not automatically allow reading an order from another tenant or belonging to an unauthorized user. WebTestClient must include both **missing scope** and **valid scope but owner/tenant deny** tests.

### 3.3. JWT test helper differs from opaque token helper

mockJwt() creates a mock principal per JWT tests, not proving the OpaqueTokenIntrospector path. For opaque tokens use **mockOpaqueToken()** for authorization tests and **raw Bearer header** for authentication tests.

## 4. Writing a clear policy to have a test oracle

| Operation | Request | OAuth scope | Domain requirement |
|---|---|---|---|
| Read order | GET /api/orders/{id} | orders:read | Tenant + ownership |
| Create order | POST /api/orders | orders:write | Tenant permitted to create |
| Cancel order | POST /api/orders/{id}/cancel | orders:cancel | Owner/delegate; order cancellable |
| Export | GET /api/orders/export | orders:read **AND** orders:export | Export permission |
| Public health | GET /health/public | No token needed | Public information only |
| Other | Any | Default deny | Do not auto-grant permissions |

This is an illustrative policy. Scopes are custom API grants, not standardized OAuth scope names.

### 4.1. Pass conditions

~~~text
Verified active access token
AND right issuer/resource audience
AND not expired, correct token class
AND required scopes
AND tenant/membership/ownership grants
AND business state permits operation
=> execute request
~~~

### 4.2. Do not assume a scope hierarchy by default

orders:write does not automatically include orders:read, orders:cancel, or orders:export. If business truly wants a hierarchy, there must be a trustworthy policy mapping and dedicated tests.

### 4.3. Route precedence

GET /api/orders/export may match /api/orders/**. Tests must prove a read-only token cannot export when policy requires both read and export.

### 4.4. Test multiple methods on the same path

GET, POST, PATCH, DELETE are different operations. GET-only tests do not prove policy for DELETE or POST.

## 5. Dependencies for Spring Security WebFlux tests

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Use compatible dependency management/BOM; do not insert arbitrary versions.

### 5.1. Important static imports

~~~java
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
~~~

APIs/methods may change across Spring Security versions; verify against the actual Javadoc/BOM.

### 5.2. Test annotations

- **@WebFluxTest:** test slice; may need @Import security configuration and test beans.
- **@SpringBootTest(webEnvironment = MOCK)** + **@AutoConfigureWebTestClient:** in-process application context.
- **@SpringBootTest(webEnvironment = RANDOM_PORT):** embedded server, real HTTP.
- **@TestConfiguration:** provides test-specific beans when needed.

### 5.3. Do not use a fake introspector in production

A test bean that fixedly returns an authenticated principal must only be used in test contexts. Production must use trusted AS-introspection configuration.

## 6. SecurityWebFilterChain for WebFlux Resource Server

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationDecision;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class OrdersReactiveSecurity {

    private static boolean hasAuthority(
            Authentication authentication, String required) {
        return authentication.getAuthorities().stream()
            .anyMatch(a -> required.equals(a.getAuthority()));
    }

    @Bean
    SecurityWebFilterChain ordersApi(
            ServerHttpSecurity http,
            ReactiveOpaqueTokenIntrospector introspector) {

        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers(HttpMethod.GET, "/health/public")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/export")
                    .access((authentication, context) ->
                        authentication.map(actor -> new AuthorizationDecision(
                            hasAuthority(actor, "SCOPE_orders:read")
                                && hasAuthority(actor, "SCOPE_orders:export"))))
                .pathMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(introspector)))
            .build();
    }
}
~~~

**Note:** The export rule uses a Reactive AuthorizationManager lambda to check **AND** of two authorities SCOPE_orders:read and SCOPE_orders:export. This is an explicit approach; it can be replaced by a reusable component appropriate to the Spring version and thoroughly tested. Java snippets follow modern Spring Security; check against version/BOM.

### 6.1. CSRF is a threat-model decision

If the API is stateless Bearer-only without ambient browser cookies, CSRF policy can be adjusted after review. If relying on cookies/sessions, CSRF protection can be essential. **Do not turn off CSRF just to make a POST test pass.**

### 6.2. Additional method security for AND

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
  + "hasAuthority('SCOPE_orders:export')"
)
public Mono<ExportView> exportOrders() {
    // Also enforce per-tenant/per-object authorization.
}
~~~

Requires enabling **@EnableReactiveMethodSecurity**, invoking via a Spring-managed proxy, and having an application-defined ExportView type. When the HTTP rule already enforces AND, the method-security rule adds defense-in-depth for the same business method against other call paths, without replacing tenant/ownership checks.

### 6.3. Default deny

Using anyExchange().denyAll() prevents accidentally permitting a new route just because the user is authenticated. Public/internal endpoints must declare explicit policies of their own.

## 7. mockOpaqueToken(): injecting an OAuth2 test principal

In WebFlux security tests:

~~~java
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isOk();
~~~

This test assumes the order fixture permits reading and WebTestClient has Spring Security attached. It **does not call the AS**.

### 7.1. Test read-only cannot cancel

~~~java
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Beware of CSRF: if CSRF is enabled, this test may get 403 before the scope check. In later sections we will supply a CSRF test token or configure stateless bearer per the right risk model.

### 7.2. Test with cancel scope

~~~java
webTestClient
    .mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

The result only passes when the order is cancellable, and body/CSRF and tenant/owner are all valid.

### 7.3. What does mockOpaqueToken() not test?

- Bearer header parsing.
- AS active=true/false.
- AS HTTPS caller credentials.
- Scope JSON conversion into SCOPE_ authorities.
- Audience, expiration, token class.
- Introspection cache/revocation.
- DPoP/mTLS sender proof.

Therefore mockOpaqueToken() suits **authorization-with-fixture**, not a full authentication test.

## 8. Attaching WebTestClient to an in-process Spring Security context

Not using a Boot-injected WebTestClient? You can build the client:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

class OrdersWebFluxSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
~~~

This is a test skeleton: it requires appropriate Spring test context annotations and controller/security bean fixtures.

### 8.1. Why apply(springSecurity())?

It attaches security filter/test configuration to the in-process WebFlux test setup. If only bindToController is used without security filters, a tokenless request can return 200 even though production will return 401.

### 8.2. Check negative control

~~~java
client.get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

If an endpoint is protected yet the test returns 200, check binding/chain/authentication rather than simply editing the expected status.

### 8.3. Client setup does not replace a real server

MutateWith(mockOpaqueToken()) only works on in-process test exchanges; HTTP network clients do not send Java Authentication over the wire.

## 9. Spring Boot WebTestClient test setup

For a WebFlux application, Spring Boot can inject WebTestClient into an integration test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureWebTestClient
class OrdersReactiveScopeTest {

    @Autowired
    WebTestClient client;

    @Test
    void readScopeCanReadOwnedOrder() {
        client.mutateWith(mockOpaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read")))
            .get()
            .uri("/api/orders/123")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

The example only runs properly when the application has WebFlux, security chain, controller, and a test fixture allowing the actor to read order 123. With **@WebFluxTest**, ensure the right SecurityWebFilterChain and related beans are imported.

### 9.1. Isolated fixtures

Each test must have explicit data/actor; avoid using a default principal owning every permission or an arbitrary test database. If testing HTTP policy only, use a test endpoint and constrained service mock; if testing domain, real repository fixtures are required.

### 9.2. Security context must truly be attached

If WebTestClient only binds via bindToController without attaching security, tests may return 200 without Bearer. A negative control GET on a protected endpoint without token → 401 helps detect a missing filter chain.

### 9.3. Live server differs from in-process

With @SpringBootTest(RANDOM_PORT) and WebTestClient over HTTP network, the Java Authentication placed by mockOpaqueToken lives in the **client test process** and cannot automatically transfer to the server. Raw Authorization Bearer and a trusted test AS/stub must be used.

## 10. What can mock principal and raw Bearer header test?

| Capability | mockOpaqueToken() | Raw Bearer token |
|---|---|---|
| Test HTTP authority rule | Yes | Yes |
| Inject fake Principal in in-process test | Yes | No |
| Test Bearer header parsing | No | Yes |
| Trigger ReactiveOpaqueTokenIntrospector | Not on mock path | Yes with real filter chain |
| Test active=false and invalid token | No | Yes when delegate/AS stub handles |
| Test wire JSON scope mapping | No | Only when using real introspection client + AS HTTP stub |
| Test audience/expiration | Not auto-checked | If RS policy/delegate checks |
| Usable in HTTP live server test | Does not inject security context over wire | Yes |
| Detect wrong introspector bean | No | Yes |
| Test revocation/cache | No | Yes with matching state/time fixture |

### 10.1. Choose a test by goal

- **Authorization unit/web test:** mockOpaqueToken() with exact required authorities.
- **Authentication wiring test:** raw Authorization header + fake ReactiveOpaqueTokenIntrospector.
- **AS contract test:** real reactive introspection client + mock HTTP AS, verifying form payload/JSON/errors.
- **Deployment test:** HTTP live server/staging through actual Gateway/TLS.

### 10.2. A common mistake

A mock principal already has SCOPE_orders:read so the GET test passes. Yet the production AS returns scope in a format incompatible with the mapper; the real principal lacks the authority. Only raw-header + AS stub catches this.

### 10.3. Do not infer from mockOpaqueToken() that a token can be issued by the AS

The test helper does not know Client registration, user consent, requested audience, revocation, or token lifespan. It does not prove the AS will actually issue the mocked grants.

## 11. 401 Unauthorized: testing a request without a token

A protected route needs a proper challenge when no credential is present:

~~~java
client.get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isUnauthorized()
    .expectHeader().exists("WWW-Authenticate");
~~~

In OAuth Bearer, a typical challenge:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

### 11.1. Missing credential differs from invalid token

Missing token usually returns a 401 Bearer challenge **without error code**; presenting a Bearer token where AS returns inactive/expired/revoked usually returns 401 with error="invalid_token", per RFC 6750. Test separately.

### 11.2. Public endpoints

A GET /health/public permitted without a token may return 200, yet the public response must not expose sensitive diagnostics. Public path tests do not replace negative controls on protected paths.

### 11.3. No session leakage between requests

Call one request with mockOpaqueToken and then another request **without mutation**; protected paths must require authentication. Avoid globally mutated WebTestClient and singleton mutable security contexts.

### 11.4. No side effects

An unauthorized request must not invoke the domain handler or return order data. If a business write happens and only then does the response return 401, that is still a security bug.

## 12. 403 Forbidden: authenticated Bearer but missing scope

For example, the Client has principal SCOPE_orders:read and tries to cancel an order needing SCOPE_orders:cancel:

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

If CSRF is enabled, the 403 result may be due to missing CSRF. The test needs a positive control or an added CSRF test token as in the next section.

### 12.1. Positive control with cancel scope

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

To pass, it needs a cancellable order fixture, matching tenant/owner, and compatible CSRF setup.

### 12.2. Bearer insufficient_scope

RFC 6750 recommends HTTP 403 when a valid token has insufficient scope. The response may be:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

Spring WebFlux Bearer access denied handler can produce the corresponding challenge if a Bearer principal is authenticated and configured properly. Specific headers should be tested on the actual Spring version.

### 12.3. Missing scope differs from domain deny

A token with SCOPE_orders:read for a resource belonging to another tenant may receive 403 or 404 concealment. Do not call it missing scope just because the user does not own the object.

### 12.4. Do not refresh tokens infinitely on 403

A new token with the same grant scopes usually still lacks permission. The Client needs an authorized grant/consent/admin flow if it can request additional scope, not manual claim edits or a refresh loop.

## 13. POST scope test and CSRF: avoiding false positives

When CSRF is enabled, a POST missing a CSRF token can return 403 even if the principal holds all scopes. This is not proof the scope guard works.

### 13.1. Reactive csrf() test mutator

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

csrf() here is imported from SecurityMockServerConfigurers. The test client must have the Spring Security context attached and CSRF policy suitably enabled.

### 13.2. Positive control with csrf()

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

If both read-only and cancel-scope return 403, check whether there is a CSRF error, domain ownership issue, request body issue, or route matcher issue.

### 13.3. Test CSRF separately

Keep a principal with full scope but omit csrf() to verify the CSRF filter if the application requires it. Do not disable CSRF just to make scope tests pass; the decision to disable must rest on the threat model (Bearer-only stateless API vs cookie/session).

### 13.4. CORS preflight is not scope

Browsers send OPTIONS preflight to ask permission to send the Authorization header. If CORS/Gateway config is wrong, the browser may show errors related to 401/403. Test CORS separately, do not treat it as missing scope.

## 14. Scope exact match, AND/OR, and multiple authorities

Spring Resource Server typically represents AS-verified scopes as **SCOPE_** authorities.

| Token authorities | Required | Scope decision |
|---|---|---|
| SCOPE_orders:read | SCOPE_orders:read | Allow |
| SCOPE_orders:read | SCOPE_orders:cancel | Deny |
| SCOPE_orders:cancel-other | SCOPE_orders:cancel | Deny |
| SCOPE_orders:Cancel | SCOPE_orders:cancel | Deny if exact |
| SCOPE_orders:* | SCOPE_orders:cancel | Deny if no custom wildcard |
| ROLE_ADMIN | SCOPE_orders:cancel | Deny if no explicit mapping |
| SCOPE_orders:cancel | SCOPE_orders:cancel | Allow |
| (empty) | SCOPE_orders:read | Deny |

### 14.1. Do not use prefix matching

Wrong:

~~~java
boolean allowed = authorities.stream()
    .anyMatch(a -> a.getAuthority().startsWith("SCOPE_orders:"));
~~~

Do not let orders:read pass an orders:cancel endpoint just because they share a prefix.

### 14.2. AND on export

The export contract requires both **orders:read and orders:export**:

~~~text
read only:       DENY
export only:     DENY
read + export:   ALLOW scope condition
none:            DENY
~~~

The SecurityWebFilterChain configuration in section 6 already enforces **AND** at the HTTP layer; an export-only test must be rejected. If someone changes the rule to only require SCOPE_orders:export, the negative test will catch the regression.

### 14.3. OR when policy allows

If GET audit permits orders:read or orders:audit, test that read-only and audit-only are permitted while unrelated profile:read is denied. Do not use OR when the contract requires AND.

### 14.4. Unknown authorities

ROLE_SUPERADMIN or SCOPE_orders:read-all do not automatically match SCOPE_orders:read. Custom hierarchies/mappings require an allowlist and dedicated tests.

## 15. mockOpaqueToken() with principal attributes

A test principal can be created carrying metadata for domain policy:

~~~java
client.mutateWith(mockOpaqueToken()
        .attributes(attrs -> {
            attrs.put("sub", "user-42");
            attrs.put("tenant_id", "alpha");
        })
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/tenants/alpha/orders/123")
    .exchange()
    .expectStatus().isOk();
~~~

### 15.1. tenant_id is a custom claim

RFC 7662 does not mandate tenant_id. If the application needs it, the AS–RS profile must specify the source, data type, and freshness, and the RS must fail closed when mandatory metadata is missing.

### 15.2. Wrong-tenant negative control

~~~java
client.mutateWith(mockOpaqueToken()
        .attributes(attrs -> attrs.put("tenant_id", "alpha"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/tenants/beta/orders/987")
    .exchange()
    .expectStatus().isForbidden();
~~~

If the API chooses to conceal object existence with 404, use isNotFound() per contract instead of isForbidden(). Neither **may return the Beta record**.

### 15.3. Requested tenant is only a target

Client-declared path/X-Tenant-ID header does not prove tenant permission. Compare the verified tenant grant with the requested tenant and database row tenant in the domain layer.

### 15.4. Check object ownership

Even with verified Alpha tenant, an Alpha order may belong to another user. Scope orders:read does not automatically grant permission to read every order; test owner/delegation and tenant-filtered DB queries.

## 16. Denied requests must have zero side effects

A correct 403 HTTP status is insufficient if business logic already mutated data before the error was raised.

### 16.1. Verify cancellation service is not called due to scope filter

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();

// In a fixture with mock controller dependency:
verifyNoInteractions(cancellationService);
~~~

If the controller/service was already invoked and then the domain denied, verifyNoInteractions may not fit; check **no DB write, no event emitted, and no downstream calls**.

### 16.2. State-based assertion

After a denied request, query the order state again via a test repository; confirm NEW did not become CANCELLED and no charge/refund/message was created.

### 16.3. Reactive pipeline

In WebFlux, domain side effects may reside in Mono/Flux stages. Check that side-effecting publishers are not subscribed/executed when authentication/authorization fails.

### 16.4. Positive control

A test for a token with sufficient scope, right tenant, right owner, and valid object state must reach a successful operation; if all tests always return 403 due to CSRF/validation errors, negative tests have no value.

## 17. Test isolation: one request must not borrow another request's principal

### 17.1. With token then without token

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isOk();

client.get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

Keep the original client free of global state changes. When using mutateWith, distinguish request-scoped test mutations from reusing a mutated client object.

### 17.2. Do not use static mutable Authentication

Use immutable per-test principals and attributes. Two concurrent requests for different users/tenants must not pick up the wrong reactive SecurityContext.

### 17.3. Do not rely on ThreadLocal

Reactive execution can switch threads; Spring Security uses Reactor Context for the principal. A self-managed ThreadLocal without proper lifecycle can cause context bleed. Test concurrency when the application has custom context propagation.

## 18. Raw Authorization: Bearer triggers ReactiveOpaqueTokenIntrospector

To test real authentication in the Spring WebFlux filter chain, **do not** use mockOpaqueToken() on that request. Send a raw Bearer header:

~~~java
client.get()
    .uri("/api/orders/123")
    .header(HttpHeaders.AUTHORIZATION, "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isOk();
~~~

This test will only pass when SecurityWebFilterChain actually has reactive opaque-token authentication and the configured introspector accepts the test token.

### 18.1. Test path

~~~text
WebTestClient raw HTTP request
  -> WebFlux SecurityWebFilterChain
  -> Bearer token resolver / authentication converter
  -> ReactiveOpaqueTokenIntrospector.introspect(rawToken)
  -> verified OAuth2AuthenticatedPrincipal
  -> Spring Authentication + SCOPE_ authorities
  -> authorizeExchange/method security
  -> Controller and domain
~~~

### 18.2. Why isn't sending any fake token enough?

If using the production AS and the token string TEST_ONLY_READ_TOKEN, the AS will return inactive; the test receives 401. To test filter wiring, a fake introspector **in test contexts only** can return a principal with synthetic metadata. To test real HTTP introspection, use a mock HTTP AS stub.

### 18.3. Test verifies exact input token

A fake introspector can record received tokens into a test-only AtomicReference. Assertions must prove it receives the exact string, without changing case, without adding a "Bearer " prefix, and without arbitrary URL-decoding.

### 18.4. Missing/invalid Bearer format

Beyond valid requests, test missing, malformed, duplicate headers, or unsupported schemes. Error cases should be rejected before reaching the domain; status/WWW-Authenticate follow RFC 6750 and Spring version.

### 18.5. Raw token test does not by itself prove AS HTTPS

A fake introspector only proves the framework calls the delegate. HTTP caller authentication, response schema, and TLS still belong to AS HTTP contract tests.

## 19. Creating a controlled fake reactive introspector

A fake ReactiveOpaqueTokenIntrospector can return OAuth2AuthenticatedPrincipal for an exact set of synthetic tokens.

### 19.1. Sample implementation

~~~java
package example.orders.securitytest;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;

import reactor.core.publisher.Mono;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class TestOnlyReactiveIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    public final List<String> seenTokens = new CopyOnWriteArrayList<>();

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return Mono.defer(() -> {
            seenTokens.add(token);

            if ("TEST_ONLY_READ_TOKEN".equals(token)) {
                return Mono.just(principal("orders:read"));
            }
            if ("TEST_ONLY_CANCEL_TOKEN".equals(token)) {
                return Mono.just(principal("orders:cancel"));
            }
            return Mono.error(
                new BadOpaqueTokenException("Inactive test token"));
        });
    }

    private static OAuth2AuthenticatedPrincipal principal(String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "scope", scope,
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:10:00Z")
            ),
            List.of(new SimpleGrantedAuthority("SCOPE_" + scope))
        );
    }
}
~~~

**Do not use this fake in production.** It creates principals directly, does not actually call the AS, does not check exp/aud itself, and does not prove the scope string is parsed from JSON.

### 19.2. Why use Mono.defer?

Reactive introspection returns a Publisher. Mono.defer ensures the test records seenTokens when the pipeline **is subscribed**, matching reactive behavior. Do not write a fake that always returns a single shared mutable Principal whose attributes are modified by requests.

### 19.3. Test configuration exports only one introspector

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

@TestConfiguration
class TestReactiveIntrospectionConfig {

    @Bean
    @Primary
    ReactiveOpaqueTokenIntrospector testIntrospector() {
        return new TestOnlyReactiveIntrospector();
    }
}
~~~

The test config must be imported into the right Spring test context and ensure SecurityWebFilterChain uses that bean. If production config selects an introspector by name or instantiates it directly, @Primary **does not automatically override** explicit selection. Test that the real bean is called.

### 19.4. One bean, avoid ambiguity

Do not declare two beans implementing ReactiveOpaqueTokenIntrospector both marked @Primary. With multiple AS/issuers, explicit routing/qualifiers matching trust domains must be used; tests must not silently pick the wrong AS.

### 19.5. Synthetic tokens contain no real secrets

TEST_ONLY_READ_TOKEN is a test marker, not a production bearer credential. Do not log raw tokens even when samples use markers, because logging code may be reused with real tokens.

## 20. Testing filter wiring and scope with a fake introspector

Suppose WebTestClient is attached to SecurityWebFilterChain and the fake test introspector.

### 20.1. GET read token

~~~java
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isOk();
~~~

Then assert fake.seenTokens contains exactly TEST_ONLY_READ_TOKEN. The order controller fixture must allow reading for user-42.

### 20.2. POST cancel with read-only token

~~~java
client.post()
    .uri("/api/orders/123/cancel")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isForbidden();
~~~

If CSRF is enabled, configure a valid CSRF test token; do not let a 403 from CSRF mask a missing scope cause.

### 20.3. POST cancel with cancel token

~~~java
client.post()
    .uri("/api/orders/123/cancel")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_CANCEL_TOKEN")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

The test only passes if domain/business fixtures and CSRF allow it. A test-only WebFlux stateless Resource API security config with CSRF disabled can be used **if** that matches the production policy; do not disable it to dodge test failures.

### 20.4. Invalid token 401

~~~java
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_UNKNOWN")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

Should assert Bearer challenge per RFC 6750 when the framework handler is configured. No mock principal or fallback.

### 20.5. Check introspect call count

Without caching, each valid request may call the introspector; with a caching decorator, a hit may skip the delegate. Write assertions per **contract test setup**, not assuming a fixed call count when caching is enabled.

### 20.6. Verify filters call the right bean

One approach is injecting TestOnlyReactiveIntrospector via a test bean and observing seenTokens. When the bean type is an interface, a test can cast if the fixture knows the implementation, though never use unchecked casts in production. Tests can verify via Mockito spy/verify or a metric counter.

## 21. Do not use a fake introspector to claim AS JSON was tested

The fake returns an OAuth2AuthenticatedPrincipal with SCOPE_orders:read **self-assigned in the Java test**. It is useful for checking:

- Bearer header extraction.
- Spring reactive authentication wiring.
- Routing to the right introspector.
- Authorization rules based on authorities.
- Invalid token propagation.
- No cross-request principal bleed.

It **does not test**:

- What HTTP status and body the AS returns.
- Form-encoded token parameter/RS caller authentication.
- Conversion of the scope field from introspection JSON.
- Real AS active=false.
- HTTPS/TLS validation.
- Malformed/timed-out AS responses.
- Token exp/aud/token class per profile if the fake does not enforce them.
- Introspection caching freshness if there is no cache decorator.

### 21.1. Next tier: mock HTTP AS

Use WireMock, MockWebServer, or an HTTP AS stub depending on the project. In the test context, configure the **real reactive introspection HTTP client** pointing to the local stub.

### 21.2. Do not replace all tests with MockMvc opaqueToken

MockMvc belongs to the Servlet/MockMvc test stack; WebFlux uses WebTestClient and reactive security mutators. Do not mix the two layers and lose the real authentication path.

## 22. HTTP AS stub: testing introspection request/response

A thorough opaque token test must verify the exact RFC 7662 contract between RS and AS.

### 22.1. AS HTTP response active=true

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:export",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Synthetic values are for testing only; exp=4102444800 is in the year 2100 to prevent the fixture from expiring in the example, **not** a token lifetime to apply in production. Real expiration tests must use a controllable Clock.

### 22.2. HTTP test flow

~~~mermaid
sequenceDiagram
    autonumber
    participant T as WebTestClient
    participant F as Reactive Bearer security
    participant I as Spring reactive introspection client
    participant A as Mock HTTP AS
    participant Z as WebFlux authorization
    T->>F: Bearer TEST_ONLY_TOKEN
    F->>I: introspect(token)
    I->>A: POST /introspect + RS caller auth
    A-->>I: active=true, scope=read export
    I-->>F: Principal with granted authorities
    F->>Z: SCOPE_orders:read, SCOPE_orders:export
    Z-->>T: Protected route decision
~~~

### 22.3. HTTP protocol assertions

- Request is sent to the **exact trusted introspection URI**.
- Method is POST and body uses proper application/x-www-form-urlencoded.
- The token field is the exact opaque access token; token_type_hint if used is only a hint.
- RS caller authentication is present on the AS request per configured method.
- AS body active=true is parsed properly.
- Space-separated scope string converts into authorities SCOPE_orders:read and SCOPE_orders:export.
- SCOPE_orders:cancel is not created if JSON does not grant it.
- AS active=false creates no authenticated principal.
- AS HTTP 401/403 due to RS caller authentication is an integration failure, not turned into insufficient user scope.

### 22.4. Spring reactive introspector version

Modern Spring Security has a reactive HTTP introspection implementation (e.g., SpringReactiveOpaqueTokenIntrospector depending on version). Constructor/builder APIs can vary across Spring Security 5/6/7. Configure URI/caller credentials via Spring Boot properties or version-matched builder per BOM. **Do not copy API names from Servlet OpaqueTokenIntrospector for WebFlux.**

### 22.5. Sample Boot test properties configuration

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://127.0.0.1:PORT/introspect
          client-id: test-rs
          client-secret: TEST_ONLY_SECRET
~~~

**PORT is a placeholder**; tests must substitute the actual assigned AS stub port (e.g., dynamic properties); the properties above are illustrative and not a config to deploy to production over non-TLS HTTP. Staging/production AS requires HTTPS and a secret manager.

### 22.6. MockWebServer dynamic port

When using MockWebServer, the port is usually dynamically allocated; Spring **@DynamicPropertySource** can set the URI before Boot builds the context. If the mock server starts after the Spring context, the introspector may already point to the wrong endpoint. Write the test lifecycle properly.

### 22.7. Do not skip resource policy

AS active=true may be valid while aud=payments-api, exp is expired, or token class is wrong. If the Spring implementation only checks active/converts scopes, the RS must have a validation decorator for aud/exp/token type per the AS–RS contract; test that policy separately.

## 23. AS active=false and error semantics in WebTestClient

An AS may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

This is a valid introspection endpoint response. The Resource Server must not create a principal from an inactive token.

### 23.1. 401 invalid_token

~~~java
client.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_INACTIVE")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

With a properly configured Bearer authentication entry point, the response may contain WWW-Authenticate Bearer error="invalid_token". Do not treat it as 403 insufficient_scope.

### 23.2. 403 insufficient_scope

A verified token with right audience/exp yet only scope=orders:read; POST cancel requires orders:cancel and gets 403. RFC 6750 recommends status 403 for insufficient_scope errors.

### 23.3. AS HTTP 401/403 must not be relayed verbatim

If RS introspection caller credentials are wrong, the AS may return 401 or 403. That is an error on **RS → AS**, not an invalid Client token or Client missing scope. Test fail closed and error taxonomy, without arbitrarily copying raw AS status/body to the external response.

### 23.4. Timeout and 5xx

If AS is unavailable, RS lacks verified state. Do not create a default principal or return a fake 403 scope error. HTTP 503 can be designed at the proper reactive authentication error boundary, yet **Spring does not guarantee returning 503 automatically** for every introspection exception.

### 23.5. Avoid catch-all

~~~java
try {
    return delegate.introspect(rawToken);
} catch (Exception error) {
    return Mono.just(defaultAdminPrincipal());
}
~~~

This is an anti-pattern; in reactive code, errors may be emitted after subscription, so synchronous catch does not even catch real errors. Adding onErrorResume returning a default principal is even more dangerous. **Fail closed** when no valid verified cache entry exists.

## 24. Scope parsing and claims conversion: testing JSON types

RFC 7662 returns **scope as a string of space-delimited scope tokens** when this field is present. Do not assume every AS always returns that field.

| AS metadata | Expectation |
|---|---|
| scope="orders:read" | SCOPE_orders:read |
| scope="orders:read orders:export" | Both corresponding authorities |
| scope="" | Grant no default operational permissions |
| scope missing | Do not auto-grant all scopes |
| scope="orders:cancel-other" | Does not pass orders:cancel |
| scope="orders:Read" | Does not pass orders:read if exact |
| scope="orders:read orders:read" | Does not escalate permissions via duplicates |
| scope=["orders:read"] | Wrong JSON type per RFC profile; handle strictly |
| scope=null or number | Create no fake authority |
| scope="orders:read,orders:write" | Do not treat comma as delimiter by default |
| scope contains extremely long string | Bounded parse/memory |
| scope unknown | Do not auto-map to ROLE_ADMIN |
| token has valid scope but wrong aud | Do not authorize |
| token has valid scope but expired | Do not authorize |
| refresh token contains scope | Do not use as access token |

### 24.1. Test expected JSON conversion

An HTTP AS stub should return active=true scope="orders:read orders:export" and test principal authorities in the Spring reactive introspection client, rather than self-attaching SCOPE_ authorities via mockOpaqueToken.

### 24.2. Missing field does not equate to invalid token in every profile

The AS can issue an active token without scope; an endpoint needing only authentication may accept it per contract. Yet an endpoint requiring orders:read must reject it. If the AS–RS profile requires scope metadata, a wrapper can treat the missing field as a validation error; tests must document the policy.

### 24.3. Audience and exp types

aud may be a String or collection per parser/profile, exp is typically seconds-since-epoch on the wire and may be converted to Instant by the mapper. Custom validation must test actual data types, missing/invalid types, and the expiration boundary now == exp.

### 24.4. Do not trust self-declared token metadata

Clients must not send X-Scope, X-Tenant-ID, X-Audience to override AS verified metadata. Test that header spoofing does not elevate scope/tenant.

## 25. Runtime exceptions and timeouts: WebFlux reactive specifics

A ReactiveOpaqueTokenIntrospector returns a **Mono**, so errors may emit on subscription, not necessarily throwing when the introspect method is called.

### 25.1. Fake AS timeout with Mono.error

~~~java
ReactiveOpaqueTokenIntrospector unavailable = token ->
    Mono.error(new IllegalStateException(
        "Test-only AS connection unavailable"));
~~~

Requires configuring a real handler matching the error taxonomy; do not treat this as an exact simulation of HTTP client timeout exception types in production. Integration tests with HTTP stub delay/cancel simulate more deeply.

### 25.2. Use StepVerifier for reactive unit tests

~~~java
StepVerifier.create(unavailable.introspect("TEST_TOKEN"))
    .expectError(IllegalStateException.class)
    .verify();
~~~

StepVerifier is from reactor-test; verify matching test dependency. The test above only proves the fake publisher emits an error, not which 503/401 the WebFilterChain returns.

### 25.3. onErrorResume must have a safe policy

Wrong:

~~~java
return delegate.introspect(token)
    .onErrorResume(error -> Mono.just(lastKnownPrincipal()));
~~~

It can authenticate an unchecked token or borrow another token's principal. If using a verified positive cache, only accept a cached entry within its hard TTL, matching token/trust context/exp and per revocation budget.

### 25.4. Avoid block() on the event loop

Do not use blocking introspection calls or Mono.block() in request-time reactive filters/domain handlers. In tests, avoid hiding blocking issues via overly fast fakes; latency/concurrency tests are needed.

### 25.5. Bounded retries

AS 429/5xx/timeouts may be retried per policy with a bounded total deadline, backoff, and Bulkhead. Do not retry active=false or missing scope. Test that no retry storm overwhelms the AS.

## 26. Testing introspection cache and revocation with WebTestClient

A Resource Server may cache positive introspection results to reduce latency. The cache may hold **stale scopes** after the AS revokes the token or reduces permissions.

### 26.1. Timeline scenario

~~~text
t0:
  AS -> Token T:
    active=true, scope=orders:read orders:cancel.
  RS caches verified principal, TTL=8 seconds.

t3:
  AS revokes Token T or removes cancel grant.

t4:
  Cached entry may still hold SCOPE_orders:cancel.

t8:
  Hard TTL expires.

t9:
  RS requests fresh introspection:
    active=false or scope=orders:read.
  POST /api/orders/123/cancel must be denied.
~~~

Tests need to explicitly specify the acceptable **revocation-lag budget**. Do not treat a short stale cached result within the bounded TTL as a bug if that is an approved security policy; yet it must never be extended indefinitely.

### 26.2. TTL must be capped by exp

~~~text
positive_cache_ttl = max(0, min(
    configured_max_ttl,
    exp - now - safety_margin,
    revocation_lag_budget
))
~~~

Must test now == exp, exp before now, exp very close, negative/zero TTL, and stale cache entry after expiration. Do not refresh TTL on every cache hit if the security contract requires a hard non-sliding deadline.

### 26.3. Test using fake time

Use **Clock.fixed/mutable test Clock** for exp and a fake monotonic ticker if the cache implementation supports it, instead of long Thread.sleep. Reactive code can use virtual time via StepVerifier only when every scheduler/clock is truly controlled.

### 26.4. Test pattern

1. AS stub returns T with cancel scope.
2. WebTestClient raw Bearer T, POST cancel passes when domain permits.
3. AS stub changes T to active=false/without cancel.
4. While cached positive remains within hard TTL, verify behavior per risk contract.
5. After hard TTL, POST cancel must fail; zero business mutations.
6. When AS times out after hard TTL, create no fallback principal.
7. AS recovers, expired/revoked token is handled properly.

### 26.5. Cache key must distinguish tokens

Do not cache principals by **sub**, **client_id**, or untrusted tenant header:

~~~text
T1: sub=user-42, scope=orders:read orders:cancel
T2: sub=user-42, scope=orders:read

Bad key: sub=user-42.
T2 could inherit cancel from T1.
~~~

Test that T1 cancel scope passes and T2 cancel scope is denied even when T1 was cached beforehand.

### 26.6. Cache key and trust context

A conceptual key construction:

~~~text
tokenFingerprint = HMAC-SHA256(cacheSecret, rawToken)

key = encode_unambiguously(
    trustedAS,
    introspectionCaller,
    expectedResourceAudience,
    policyVersion,
    tokenFingerprint
)
~~~

Do not put raw tokens/fingerprints into metrics labels or logs. If AS results depend on tenant/caller context, cache must be partitioned by **trusted** context or not shared.

### 26.7. Cache hits do not bypass domain policy

A cached read scope must still check tenant, object ownership, business state, and current policy version. A cached principal does not permit reading an object from another tenant.

## 27. Testing concurrent requests and cache stampede

A hot opaque token can appear in hundreds of concurrent requests. When the entry expires, multiple cache-miss requests can call the AS simultaneously, causing a **cache stampede**.

### 27.1. Two types of load

~~~text
Same-key stampede:
  100 requests use Token T.
  All miss simultaneously.
  Without coalescing -> many duplicate introspection calls.

Unique-token flood:
  100 requests use 100 different fake tokens.
  Single-flight cannot combine different cache keys.
  Need Bulkhead/rate limits.
~~~

### 27.2. Testing single-flight per key

If the application uses Caffeine cache atomic loading or single-flight, test:

- Launch 20 concurrent WebTestClient requests with the same Token T.
- AS mock/blocking test delegate waits on a latch or reactive gate before returning a result.
- When requests hit the miss path together, only **one active delegate load** runs per key within one cache instance.
- Once the leader completes, followers use the same verified result.
- All responses obey exact scope/tenant.
- No authorities leak from another token.

### 27.3. Reactive concurrent tests should not block the event loop

Use Reactor sinks/test Publishers to control completion without blocking the event-loop with CountDownLatch.await directly inside reactive filters. If a test uses blocking latches, run it on a dedicated test executor/scheduler as intended; never copy blocking waits into production reactive paths.

### 27.4. No automatic cluster-wide single-flight

Each RS replica has its own local cache; 10 replicas can jointly make 10 AS calls for one hot token. Single-replica in-process WebTestClient does not prove cross-cluster coalescing. Check AS quota/load across multiple replicas if required.

### 27.5. Testing AS failure with followers

A leader hitting timeout/AS 5xx must not publish an authenticated principal to followers. The in-flight key must be released; retries are bounded, not creating a retry storm after failure.

### 27.6. Bulkhead for unique-token floods

When an attacker sends many random unique tokens, per-key single-flight does not help. Test global/per-AS concurrency caps, queue durations, HTTP timeouts, and fail closed.

## 28. Audience, tenant, and owner: scope tests are not enough

A token with **orders:read** whose audience is not orders-api or whose tenant grant does not match the request must still be rejected.

### 28.1. Audience checked at authentication/profile layer

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["payments-api"],
  "exp": 4102444800
}
~~~

This token must not be used to call orders-api merely because the scope string matches. If the default Spring introspector does not automatically enforce audience, the application needs a wrapper/validator per the AS–RS contract and tests.

### 28.2. Multi-tenant object authorization

~~~text
Verified token:
  sub=user-42
  tenant_id=alpha
  scope=orders:read

Request:
  GET /api/tenants/beta/orders/987

Row:
  order 987 tenant_id=beta

Expected:
  403 or concealed 404.
  Never return Beta data.
~~~

### 28.3. Domain queries must be tenant-filtered

~~~java
if (!verifiedTenant.equals(requestedTenant)) {
    throw new AccessDeniedException("Wrong tenant");
}

return repository.findByIdAndTenantId(orderId, verifiedTenant)
    .switchIfEmpty(Mono.error(
        new OrderNotFoundException()));
~~~

Illustrative code in a domain service. Repository, verifiedTenant, OrderNotFoundException types belong to the application. Do not directly return findById(orderId) if it is a global ID and callers can guess another tenant's IDs.

### 28.4. Do not use URL/headers as proof

Clients can send X-Tenant-ID: beta or path /beta themselves; that is only a requested target, not a verified grant. Domain policy must compare against the token/AS verified tenant and permissions on the actual row.

### 28.5. Separate owner/membership

An Alpha user with read scope may still be barred from viewing another Alpha user's order if policy restricts to the owner. Test an actor with delegated read and an actor without; do not treat same tenant as sufficient.

### 28.6. Testing with fake principal vs raw token

mockOpaqueToken can attach arbitrary tenant_id; use it to test domain logic, yet add AS contract tests to ensure real tenant_id comes from a trusted AS/registry rather than untrusted request headers.

## 29. DPoP and mTLS: Bearer tests are insufficient for sender-bound tokens

An opaque access token can be **plain Bearer** or **sender-constrained**. Checking scope via mockOpaqueToken does not prove key possession.

### 29.1. Bearer token

~~~http
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

Anyone holding an eligible token without sender binding can use the credential while valid (barring other controls). Therefore TLS, token handling, and short TTL are critical.

### 29.2. DPoP token

~~~http
Authorization: DPoP <BOUND_OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

If the RS supports RFC 9449, it must verify the DPoP proof signature/public JWK, htm, htu, ath, iat, nonce/jti/replay, and cnf.jkt token binding.

### 29.3. Negative tests for proof

- Token has orders:read but no proof.
- Invalid proof signature.
- htm/htu differs from HTTP method/target URI.
- ath does not hash the access token properly.
- Proof key thumbprint does not match cnf.jkt.
- Replayed jti or proof too old.
- Nonce requirement skipped.
- Cache hit bypasses proof validation.

### 29.4. mTLS-bound token

If introspection metadata contains cnf.x5t#S256, the RS must match the client certificate on a trusted TLS connection. In-process WebTestClient does not simulate network TLS certificates by default; an embedded-server/TLS integration test or a reviewed verified-proxy-context simulation is needed.

### 29.5. Do not equate Client auth with sender binding

A Client using private_key_jwt/mTLS at the **token endpoint** does not automatically make the access token sender-constrained at the RS. Test the exact token profile. Spring opaque Bearer defaults do not implement full DPoP out of the box.

## 30. WebTestClient bindToServer: testing over real HTTP

When needing to check port, routing, TLS, or Gateway, use network mode:

~~~java
WebTestClient httpClient = WebTestClient
    .bindToServer()
    .baseUrl("http://127.0.0.1:8080")
    .build();

httpClient.get()
    .uri("/api/orders/123")
    .header(
        HttpHeaders.AUTHORIZATION,
        "Bearer TEST_ONLY_READ_TOKEN")
    .exchange()
    .expectStatus().isOk();
~~~

This is a local HTTP test example; production/staging protected endpoints require HTTPS. The server must actually be running with a corresponding AS/test token. Do not assume port 8080 exists automatically in CI.

### 30.1. RANDOM_PORT in Spring Boot

With @SpringBootTest(webEnvironment=RANDOM_PORT), tests can obtain the actual assigned port via @LocalServerPort and configure baseUrl dynamically. If Boot auto-injects WebTestClient, confirm it points to the right embedded server.

### 30.2. mockOpaqueToken does not cross the network

Do not call mutateWith(mockOpaqueToken()) on a remote-mode client and assume the server gets an authenticated principal. Only HTTP headers/cookies/body traverse the wire; for a token to pass there must be real AS validation/test credentials.

### 30.3. HTTP AS stub in live-server tests

A mock AS can run within the same test runtime; server config points to the mock introspection URI via a dynamic property. When sending a test Bearer token from WebTestClient, the server calls the AS HTTP stub just like production.

### 30.4. TLS/hostname/Client auth

A local HTTP stub checks JSON/wiring, not yet proving TLS trust, mTLS, or credential rotation. Have an HTTPS suite with test certificates and secret handling to verify the deployment boundary. Do not use production private keys.

### 30.5. Gateway and path rewrites

A gateway may rewrite /api/v1/orders to /api/orders. Test from the external URL to confirm proper HTTP route scope checks, CORS, auth headers, and no direct backend bypass.

### 30.6. No-store and privacy

Test that protected error responses contain no raw access tokens, AS caller secrets, full introspection metadata, or cross-tenant data. For sensitive responses, review appropriate Cache-Control/no-store policies to avoid shared proxies caching data wrongly.

## 31. Testing HTTP error taxonomy with WebTestClient

| Scenario | Typically appropriate Resource API result |
|---|---|
| Protected request without Bearer token | 401, Bearer challenge |
| Fake/inactive Bearer token | 401 invalid_token |
| Expired/revoked token | 401 invalid_token per freshness policy |
| Valid token missing required scope | 403 insufficient_scope |
| Valid scope but wrong tenant/owner | 403 or 404 concealment |
| Wrong audience token | Reject as unusable for RS; usually 401 per invalid-token contract |
| Multiple/malformed credential presentation | RFC 6750 invalid_request semantics when applicable |
| AS HTTP 401/403 due to wrong RS caller | Infrastructure/integration failure |
| AS timeout/5xx | No principal; fail closed, infrastructure-error mapping |
| AS 429 | Backpressure/dependency-rate-limit, not insufficient_scope |
| Ingress API rate limit | Typically 429, not scope |
| WAF/Gateway deny | 403 may occur before Spring |
| CSRF failure | 403 due to CSRF, not missing scope |
| DPoP/mTLS proof failure | Sender authentication/proof failure, not scope |
| Unsupported business state | 409 or domain status per contract, not automatically 403 |

### 31.1. Spring reactive exception mapping may vary across versions

An exception from the introspector may pass through reactive security handlers and become a response other than 503 without custom mapping. Do not assert the framework returns 503 by default for every timeout; implement/test the exact application contract at the security error boundary.

### 31.2. 401 and 403 are not interchangeable

Test an active token with read scope calling cancel → 403. Test an active=false token with a cancel scope string → 401. If both return 403, token validation, error handling, or test setup may be wrong.

### 31.3. Do not copy AS HTTP 403 to the Client

The AS may reject the RS introspection caller with HTTP 403 because the caller is not permitted to introspect. That is a different request and different principal. Do not map it to end-user Bearer insufficient_scope.

### 31.4. HTTP 503 is a transparent option when AS is unavailable

If the system wants to signal service temporarily unavailable, mapping needs a typed exception, safe status/body, optional Retry-After per policy, and no business side effects. Never fabricate a principal to improve uptime.

## 32. Reactive test time, cancellation, retries, and backpressure

WebFlux specifics mean many bugs appear under concurrent requests, cancellations, or slow dependencies.

### 32.1. Client cancellation

If a WebTestClient request is cancelled/times out, do not let a shared introspection loader be cancelled and cause all other requests for the same token to fail unexpectedly. When using single-flight, define leader/follower cancellation clearly.

### 32.2. Timeout does not invalidate a token

An AS timeout is a lack of evidence, not authoritative active=false. A 401 invalid_token for an AS outage can cause Clients to refresh/re-login futilely; test error taxonomy separately.

### 32.3. Bounded retries

Do not retry active=false, wrong scope, or invalid requests. For AS 429/5xx/timeouts, retries need total duration limits, attempts, and backoff, paired with Bulkhead/rate limiting.

### 32.4. Backpressure and memory

A thousand requests awaiting AS response must not create thousands of unbounded queues. Test maximum concurrent introspection calls, follower counts, and p95/p99 latency; do not measure average latency only.

### 32.5. No blocking on event loop

Do not use Thread.sleep, blocking JDBC/HTTP, or Mono.block in reactive security request paths. Fast fake introspectors in unit tests may hide blocking bugs; add load/trace tests when needed.

### 32.6. Virtual time has limits

StepVerifier.withVirtualTime is useful for Reactor timed operators yet does not automatically control token expiration Instant.now(), Caffeine Ticker, or an external AS clock. Inject Clock/Ticker independently for those components.

## 33. Identifying errors by source: observability for testing

An HTTP 403 can come from the security scope guard, domain, CSRF, or WAF. To investigate and test accurately, use structured outcomes instead of looking only at status.

### 33.1. Sample safe event

~~~json
{
  "event": "resource_access_decision",
  "service": "orders-api",
  "request_id": "req-a3b2",
  "route_template": "/api/orders/{id}/cancel",
  "http_status": 403,
  "deny_source": "http_authorization",
  "reason": "missing_required_scope",
  "policy_version": "orders-v5"
}
~~~

Do not log raw tokens, RS introspection Client secrets, full AS JSON, DPoP proofs, or unrestricted principal attributes.

### 33.2. Suggested metrics

| Metrics | Meaning |
|---|---|
| bearer_authentication_failure_total | Invalid token/malformed credential |
| bearer_insufficient_scope_total | Scope denial |
| domain_tenant_denied_total | Cross-tenant forbidden |
| introspection_as_latency_ms | AS roundtrip p50/p95/p99 |
| introspection_as_errors_total | Timeout/5xx/TLS/caller-auth failures |
| introspection_cache_hit_total | Verified cache usage |
| introspection_cache_miss_total | Cache misses |
| introspection_singleflight_join_total | Followers waiting on loader |
| introspection_bulkhead_rejected_total | Overload before verification |
| reactive_event_loop_block_time | Detection of blocking, implementation-dependent |
| security_filter_chain_mismatch_total | Diagnostic indicator when instrumented |

Metric names are design suggestions, not created by the framework by default.

### 33.3. Do not use tokens as labels

Raw token, token fingerprint, subject ID, arbitrary tenant ID, or full HTTP path are labels with cardinality/privacy risks. Use trusted AS ID, route templates, enum outcomes, and policy versions.

### 33.4. Trace AS caller vs Resource API caller

An invalid token differs from an AS introspection caller credential failure; logs/audits should identify the failure layer without exposing secrets. RS correlation ID is an ID containing no token.

## 34. Case study 1: WebTestClient test green yet production receives 401

### 34.1. Context

A developer writes:

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .get()
    .uri("/api/orders/123")
    .exchange()
    .expectStatus().isOk();
~~~

The test passes. Yet a real Client sends:

~~~http
GET /api/orders/123 HTTP/1.1
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The API returns 401.

### 34.2. Possible causes

- Wrong AS introspection URI.
- RS introspection caller secret expired or lacking permissions.
- Spring Boot WebFlux not wiring ReactiveOpaqueTokenIntrospector properly.
- Token inactive/revoked/expired or AS does not recognize token in caller context.
- Audience/resource policy rejected the token.
- Reactive HTTP client had a TLS/DNS/connect failure.
- AS JSON scope schema differs from the mocked principal.

### 34.3. Why didn't the old test catch it?

mockOpaqueToken creates a test Authentication directly. It **does not read the Bearer header**, sends no introspection request, and checks neither RS Client credentials, AS JSON, TLS, nor token class.

### 34.4. Tests to add

1. Run a mock HTTP AS with active=true, scope=orders:read, aud=orders-api, valid exp.
2. Configure the real reactive introspection client pointing to the AS stub.
3. Send raw Authorization: Bearer synthetic token via WebTestClient.
4. Assert AS request method/body/caller auth.
5. Assert GET 200 per domain fixture.
6. Stub active=false, assert 401.
7. Stub AS HTTP 401/403, timeout, malformed JSON, and TLS fail; assert fail closed, zero business side effects.
8. Re-verify on staging HTTPS/Gateway if available.

### 34.5. Lesson

**mockOpaqueToken proves policy assuming a trusted principal already exists; raw Bearer + real introspection tests prove the authentication path.**

## 35. Case study 2: POST 403 actually caused by CSRF

### 35.1. Initial test

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

The developer concludes the cancel scope guard works because the token only has read scope.

### 35.2. Actual cause

The application has CSRF enabled. A POST missing a CSRF token is rejected by the WebFilter before checking SCOPE_orders:cancel. Even if the route accidentally only required authenticated, the test would still pass.

### 35.3. Fix the test

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

And positive control:

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:cancel")))
    .mutateWith(csrf())
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

### 35.4. Side-effect assertions

Read-only requests must not invoke business cancel, update DB, or publish events. Positive requests pass only if the order fixture has valid owner/tenant and state.

### 35.5. Do not create production bypasses for test convenience

Enabling/disabling CSRF must match the threat model; cookie/session apps differ from stateless Bearer APIs. Do not modify production security to work around false-positive tests.

### 35.6. Lesson

**HTTP 403 does not prove the cause is missing scope**. When testing scopes, check CSRF setup, positive controls, denial reason, and side effects.

## 36. Case study 3: Scope revoked yet positive cache still holds permission

### 36.1. Context

AS issues Token T with orders:cancel; RS caches the verified principal for 10 seconds. After 3 seconds, AS revokes the token or removes the cancel grant.

~~~text
t0  AS introspection active=true, scope=orders:cancel.
t3  AS revokes Token T.
t4  RS local cache hit: may retain cancel within approved TTL.
t10 Hard TTL expires.
t11 Fresh AS introspection active=false.
~~~

### 36.2. Critical bug

If the cache uses sliding expiration without a hard security TTL, a hot token can retain the cancel scope indefinitely. If the AS times out and onErrorResume returns the last principal without checking token/context/TTL, it can cause an authentication bypass.

### 36.3. Proper testing

- Use fake Clock/Ticker, not long Thread.sleep.
- T0 token cancel passes per domain fixture.
- T3 AS revokes or downgrades scope.
- T4 test within approved revocation-lag budget.
- After hard TTL, raw Bearer test must freshly verify and deny.
- After hard TTL during AS outage, do not use the stale principal.
- Test two tokens with the same subject and different scopes do not share cache entries.
- Test zero business side effects when requests are denied.

### 36.4. Why isn't mockOpaqueToken enough?

The mock attaches pre-set authorities without running cache/delegate. A raw Bearer token must be sent through the real caching introspector against an AS stub that can change state.

### 36.5. Lesson

**WebTestClient needs to test permissions over time, not just instantaneous allow/deny decisions.**

## 37. Anti-patterns in WebTestClient Bearer security tests

| Anti-pattern | Consequence | Fix |
|---|---|---|
| mockOpaqueToken treated as AS validation | Skips introspection | Raw Bearer + HTTP AS tests |
| bindToController without security chain | Fake 200 on protected route | Bind application context + springSecurity |
| mockJwt used instead of opaque tests | Does not check right resource-server flow | mockOpaqueToken and real Bearer path |
| Only testing happy path 200 | Missing-permission regressions slip through | Negative cases |
| Mock principal admin with all scopes | Misses missing route policies | Least-privilege fixtures |
| POST missing CSRF gets 403 | False positive | Test CSRF setup + positive control |
| Turn off CSRF in tests while production enables it | Security profile drift | Match production threat model |
| RANDOM_PORT + mockOpaqueToken pretending server auth | Mock principal does not cross network | Raw header |
| Fake introspector always active=true | Unknown tokens allowed | Explicit known-token allowlist |
| Fake principal has arbitrary scopes, concludes JSON mapping works | Conversion untested | Real HTTP AS client + stub |
| Using Servlet introspector for reactive pipeline | Blocking/wrong API | ReactiveOpaqueTokenIntrospector |
| Using HttpSecurity for WebFlux | Wrong stack | ServerHttpSecurity |
| Mono.block on event loop | Latency/thread exhaustion | Nonblocking I/O |
| AS timeout -> fallback principal | Authentication bypass | Fail closed |
| AS HTTP 403 caller -> Client insufficient_scope | Wrong trust boundary | Infrastructure error classification |
| active=true yet skipping audience | Cross-resource token use | Validate aud |
| Scope orders:read automatically enough to cancel | Privilege escalation | Exact scopes |
| Export-only passes export when read AND export required | Missing policy | AND tests/combined rules |
| GET export shadowed by general matcher | Rule too broad | Route precedence tests |
| anyExchange authenticated for all routes | New routes lack scope guard | denyAll + explicit rules |
| Reactive @PreAuthorize not enabled | Method guard does not run | EnableReactiveMethodSecurity |
| Domain query by id only | BOLA | Tenant-filtered query |
| 403 response yet DB mutated | Authorization too late | Side-effect tests |
| Cache by sub or client_id | Borrows another token's authorities | Per-token + trusted context |
| Infinite sliding positive TTL | Revoked scope lives long | Hard security TTL |
| AS unavailable cached as active=false | Taxonomy error | Separate unavailable from inactive |
| DPoP token only checks scope | Skips proof | Sender-proof tests |
| mTLS-bound token skips cert check | Key binding bypass | Certificate/cnf verification |
| Gateway 403 viewed as Spring scope | Debugging wrong layer | Request tracing |
| Logging Bearer token on test failure | Secret leak | Redact |
| Test config differs from production | False assurance | Full context/live-server tests |
| No missing-token negative control | Security chain might not be running | Protected 401 test |
| Globally mutated WebTestClient leaks principal | Test-order-dependent | Isolated fixtures |
| Only asserting HTTP status | Unknown deny source/AS calls | Verify delegate/events |
| Local HTTP AS stub treated as production TLS proof | Trust untested | HTTPS staging tests |

### 37.1. Five test review questions

1. **WebTestClient mode:** In-process or HTTP network?
2. **Principal source:** mockOpaqueToken, fake reactive introspector, or AS verified response?
3. **Security pipeline:** Are there real SecurityWebFilterChain, method/domain authorization?
4. **Deny cause:** 401/403 caused by the rule being tested, or CSRF/Gateway/fixtures?
5. **Effects:** Did the denied request actually refrain from unauthorized reading/writing of data?

## 38. WebTestClient opaque Bearer token test matrix

| Case | Result to verify |
|---|---|
| Protected GET without token | 401 + Bearer challenge |
| Public health GET without token | Allowed if public policy permits |
| Raw Bearer unknown token | Reject invalid token |
| AS returns active=false | No authenticated principal |
| AS returns active=true, read scope | Read scope passes |
| AS returns active=true, cancel scope | Cancel scope passes |
| Read-only token POST cancel | 403 insufficient_scope |
| Cancel token POST cancel | Passes scope, domain checks proceed |
| Scope cancel-other | Does not match cancel |
| Scope orders:Cancel | Does not match cancel under exact policy |
| Scope orders:* | Does not wildcard-match by default |
| ROLE_ADMIN without cancel scope | Deny per route policy |
| Empty scope | Grants no admin/default scopes |
| Scope JSON wrong type | Creates no arbitrary permissions |
| Scope missing | Deny required scope or profile-invalid |
| Scope read export | Both SCOPE_ converted |
| Export read only | Deny when read AND export required |
| Export export only | Deny when read AND export required |
| Export read + export | Scope passes |
| Unknown scope | Does not auto-create admin role |
| Bearer malformed header | Reject per RFC 6750 |
| Wrong audience token | Unusable at RS |
| Expired token now >= exp | Reject |
| Revoked token | Reject within freshness/invalidation budget |
| Refresh token at RS | Not accepted in place of AT |
| ID token at RS | Not accepted in place of AT |
| AS HTTP 401/403 caller error | Integration failure, not user scope denial |
| AS HTTP 429/500 | Fail closed |
| AS timeout | No principal, no side effect |
| AS TLS cert invalid | Reject untrusted AS |
| MockOpaqueToken test | Only tests mocked authorization |
| Raw Authorization header test | Reactive introspector invoked |
| HTTP AS stub test | Scope conversion from wire JSON |
| bindToController missing security | Negative control detects |
| bindToApplicationContext + springSecurity | Enforces filter chain |
| Live-server test | Raw Bearer over network |
| mockOpaqueToken on remote server | Does not create server-side principal |
| CSRF-on POST missing csrf token | Distinguish CSRF deny |
| CSRF-on POST valid csrf, missing scope | Scope deny |
| CSRF-on POST valid csrf, sufficient scope | Positive control |
| Wrong tenant path | Deny 403/404 |
| Wrong tenant DB row | Tenant-filtered lookup denies |
| Wrong order owner | Domain denies |
| Denied POST | No DB mutation/events |
| Two same-sub tokens different scopes | Do not borrow authority |
| Two tenants same Client | No tenant bleed |
| Two AS same client ID | Namespace by AS |
| Cached token after revoke | Freshness budget |
| Cache after hard TTL | Revalidation required |
| Cache stale extends after AS timeout | Fail closed |
| Concurrent same token | Single-flight per cache key if applicable |
| Many unique invalid tokens | Bulkhead/rate limit |
| Reactor principal context isolation | No leak between requests |
| Request cancellation | Causes no unintended shared-loader failure |
| DPoP proof missing/invalid | Reject despite sufficient scope |
| DPoP proof jti replay/ath wrong | Reject |
| mTLS-bound token cert mismatch | Reject |
| Multiple SecurityWebFilterChains | Correct chain applied to route |
| Gateway rewrite | External URL still enforces scope |
| CORS preflight | Do not confuse with Bearer failure |
| CSRF/WAF 403 | Do not treat as insufficient_scope |
| HTTP 403 body/challenge mismatch | Test fails |
| Logs contain raw token/secret | Security test fails |
| Production includes fake test introspector | Build/startup security test fails |

### 38.1. Different test tiers

~~~text
UNIT:
  Scope exact-match, AND/OR, domain tenant/owner.

WEBFLUX IN-PROCESS:
  WebTestClient mockOpaqueToken, real SecurityWebFilterChain,
  CSRF, 401/403/404 and no-side-effects.

AUTHENTICATION:
  WebTestClient raw Authorization header,
  fake ReactiveOpaqueTokenIntrospector and invalid token.

AS CONTRACT:
  Real reactive HTTP introspection, mock AS active/scope,
  caller auth, exp/aud/profile, HTTP errors.

RUNTIME SECURITY:
  HTTP live server/Gateway/TLS,
  cache/revocation, concurrency/outages,
  sender-constrained token checks.
~~~

### 38.2. A regression check

Try accidentally removing hasAuthority cancel, removing required read on export, or replacing default denyAll with authenticated. If the test suite does not fail on a dangerous change, coverage is insufficient. Avoid pure line-coverage targets; prioritize **authorization mutations and denied paths**.

## 39. Implementation checklist for WebTestClient Bearer security test suite

### 39.1. Test environment and Spring stack

- [ ] Whether the project uses WebFlux or Servlet has been clearly identified.
- [ ] WebFlux uses SecurityWebFilterChain/ServerHttpSecurity.
- [ ] Opaque-token WebFlux uses ReactiveOpaqueTokenIntrospector.
- [ ] Dependencies spring-boot-starter-webflux/security/oauth2-resource-server/test/security-test are BOM-compatible.
- [ ] In-process WebTestClient has full Spring Security filters attached.
- [ ] Test protected route without token returns 401, not 200.
- [ ] HTTP live-server tests do not use fake Authentication mutations to bypass remote server.
- [ ] @WebFluxTest slice imports necessary security configuration.
- [ ] @SpringBootTest is used for full-context integration when appropriate.
- [ ] @TestConfiguration fake introspector runs only in test sources/context.
- [ ] Production startup does not use a fake all-active introspector.
- [ ] Each test has independent synthetic tokens and test data.

### 39.2. Principal mocking and HTTP authorization

- [ ] mockOpaqueToken is used to test assumed authenticated principals.
- [ ] Mock principals carry the minimum necessary authorities.
- [ ] GET read with SCOPE_orders:read is tested.
- [ ] POST cancel with SCOPE_orders:read is rejected.
- [ ] POST cancel with SCOPE_orders:cancel has a positive control.
- [ ] Export policy AND(read,export) covers all 4 combinations.
- [ ] Scope exact match blocks near-matches, wrong case, unknown scopes.
- [ ] Role ROLE_ADMIN does not auto-substitute for SCOPE_ without policy mapping.
- [ ] Does not use startsWith/contains instead of exact grants.
- [ ] Route specificity for /api/orders/export is tested.
- [ ] GET/POST/PATCH/DELETE paths have explicit method policies.
- [ ] Default fallback is deny or least-privilege explicit policy.
- [ ] If using method security, @EnableReactiveMethodSecurity and proxy path are tested.
- [ ] Domain authorization checks tenant/owner/object beyond scopes.
- [ ] Denied requests produce no DB updates/events/downstream effects.

### 39.3. CSRF, CORS, and response semantics

- [ ] CSRF threat model analyzed per cookies/session vs Bearer-only API.
- [ ] POST tests checking scope supply valid csrf() when CSRF is enabled.
- [ ] Positive control exists proving real scope guard.
- [ ] CSRF denial tested separately when applicable to the application.
- [ ] Browser/Gateway CORS preflight has dedicated tests.
- [ ] 401 missing token has valid Bearer challenge.
- [ ] 401 invalid token is not reported as insufficient_scope.
- [ ] 403 missing scope checked for status/challenge per Bearer policy.
- [ ] 403/404 domain denial leaks no data from other tenants.
- [ ] 429 and AS unavailable are not treated as scope failures.
- [ ] HTTP error bodies contain no raw token/secret/full principal.

### 39.4. Raw bearer and AS introspection

- [ ] Raw Authorization: Bearer tests pass through real security chain.
- [ ] Spy/fake reactive introspector receives exact token string.
- [ ] Invalid tokens create no principal.
- [ ] AS HTTP stub exists with real reactive introspection client.
- [ ] AS request URI, method, form payload, caller authentication are checked.
- [ ] AS response active=true is parsed properly.
- [ ] Scope JSON string converts to exact SCOPE_ authorities.
- [ ] Missing/empty/wrong-type scope does not auto-elevate permissions.
- [ ] Wrong audience/expired/refresh-token profiles are blocked.
- [ ] AS caller HTTP 401/403 classified as integration error.
- [ ] AS HTTP 5xx/429/timeout/TLS fail create no default principal.
- [ ] Production AS client id/secret do not enter source/test logs.
- [ ] HTTPS trust/certificate verification has a staging/integration suite.

### 39.5. Cache, revocation, and resilience

- [ ] Positive cache key uses raw token fingerprint + trusted AS/caller/resource context.
- [ ] Cache does not key by sub or shared client_id.
- [ ] Scope downgrade/revocation is tested per hard TTL.
- [ ] Token exp is checked on both cache hits and fresh verifications.
- [ ] No sliding extension exceeding the security freshness budget.
- [ ] AS outage after TTL leads to fail closed.
- [ ] Cache invalidation/policy-version changes have regression tests.
- [ ] Single-flight per-key tested under same-token concurrency if applicable.
- [ ] Unique-token flood mitigated by Bulkhead/rate limiter.
- [ ] Reactor Context/security principal does not leak between requests.
- [ ] Reactive code does not block event-loop via introspection HTTP/block().
- [ ] DPoP/mTLS tokens have dedicated sender-proof tests if profile supports.
- [ ] Metrics and logs distinguish invalid token, insufficient scope, tenant deny, and AS unavailable.
- [ ] Do not log raw Authorization, Client secrets, or private-key material.

### 39.6. Release gates

- [ ] Unit predicate/domain tests run on every PR changing policy.
- [ ] WebFlux WebTestClient in-process tests run on every PR.
- [ ] Raw Bearer header + AS HTTP stub tests run in CI.
- [ ] Negative cases do not depend on test execution order.
- [ ] Tests exist ensuring newly introduced routes are not automatically accessible.
- [ ] Staging/E2E tests verify Gateway, TLS, AS credentials when infra changes.
- [ ] Runbook exists for 401/403 spikes, AS outages, and token leak incidents.
- [ ] Version Javadoc/Boot BOM checked when applying sample code.
- [ ] Test content uses no production tokens/secrets.

## 40. Self-check questions and hands-on exercises

### 40.1. Knowledge questions

1. Is WebTestClient primarily used for Spring WebFlux or Servlet MockMvc?
2. How does SecurityWebFilterChain differ from SecurityFilterChain?
3. How does ReactiveOpaqueTokenIntrospector differ from Servlet OpaqueTokenIntrospector?
4. Does mockOpaqueToken() send a request to the Authorization Server?
5. Which test proves BearerToken extraction from the Authorization header?
6. Why does WebTestClient.bindToController() not prove security by default?
7. What is the role of apply(springSecurity()) when calling bindToApplicationContext?
8. At what boundary does @SpringBootTest(MOCK) differ from RANDOM_PORT?
9. Can mockOpaqueToken inject Authentication into a remote server over HTTP?
10. What does opaque token introspection returning active=false mean?
11. Does RFC 7662 require every response to include scope, aud, exp?
12. What authority does Spring typically map scope orders:read into?
13. Why is active=true insufficient to read every order?
14. How does 401 invalid_token differ from 403 insufficient_scope?
15. When a token is missing, should Bearer error invalid_token be sent?
16. Is AS HTTP 403 for the RS caller an end-user missing scope?
17. When the AS times out, may a fallback principal be created?
18. Why can a POST scope test return 403 due to CSRF?
19. How to build a positive control for a read-only scope denial test?
20. Why must export-only be denied when export requires read AND export?
21. Does scope orders:cancel-other match orders:cancel?
22. What is the purpose of default denyAll on undeclared routes?
23. Why is @EnableReactiveMethodSecurity important?
24. Why can a domain query by orderId without filtering tenant cause BOLA?
25. What can an AS HTTP stub check that a fake introspector cannot?
26. Why does raw-header + fake introspector still not prove TLS security?
27. How can caching principals by sub cause scope escalation?
28. May a cache hit be used after token exp or hard revocation TTL?
29. Why is follower cancellation important for single-flight reactive loading?
30. How does a unique-token flood differ from a same-token cache stampede?
31. Can a request with an invalid DPoP proof but sufficient token scope be allowed through?
32. Does Client mTLS auth at the AS automatically make the access token certificate-bound?
33. Why is status 403 alone insufficient to prove a scope guard?
34. How to detect production SecurityWebFilterChain selecting the wrong introspector?
35. When should HTTP live-server tests be run instead of in-process WebTestClient?
36. How to limit credential leakage in CI, logs, and exception bodies?
37. Why does 100% line coverage not guarantee safe authorization?
38. What side effects besides HTTP status should a good security test verify?

### 40.2. Exercise 1 — choosing the right WebTestClient mode

You need to test four requirements:

~~~text
A. Token có SCOPE_orders:read được phép gọi GET /api/orders/123.
B. Bearer raw token inactive trả 401.
C. Scope string trong AS JSON được convert thành SCOPE_ authorities.
D. HTTPS certificate và Gateway route production-like hoạt động.
~~~

Choose among mockOpaqueToken(), raw Bearer + fake reactive introspector, raw Bearer + HTTP AS stub, and live-server HTTPS test. Explain the boundary of each choice; do not use mockOpaqueToken as evidence for B/C/D.

### 40.3. Exercise 2 — fixing a CSRF false positive

~~~java
client.mutateWith(mockOpaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read")))
    .post()
    .uri("/api/orders/123/cancel")
    .exchange()
    .expectStatus().isForbidden();
~~~

Assume CSRF is enabled. Add the csrf() test mutator and a cancel-scope positive control. Verify mutation does not execute in the denied case. If both return 403, look for CSRF/route/body/domain errors rather than concluding the missing scope guard passed.

### 40.4. Exercise 3 — designing a fake ReactiveOpaqueTokenIntrospector

Create synthetic token fixtures:

~~~text
T_READ:
  active=true, scope=orders:read, aud=orders-api.

T_CANCEL:
  active=true, scope=orders:cancel, aud=orders-api.

T_INVALID:
  active=false.

T_OTHER_AUD:
  active=true, scope=orders:cancel, aud=payments-api.

T_AS_TIMEOUT:
  Reactive publisher returns dependency failure.
~~~

Send raw Bearer headers from WebTestClient. Assert GET/POST decisions, invalid token 401, wrong audience policy, and AS timeout fail closed. Count exact tokens received by the delegate and ensure no principal is created from T_AS_TIMEOUT.

### 40.5. Exercise 4 — Mock AS response scope mapping

Configure mock AS /introspect returning active=true and scope="orders:read orders:export"; run real reactive HTTP introspector. Verify RS calls the right URI, POST body, test RS caller credentials, and the principal has two SCOPE_ authorities. Test scope responses as number/null/array and active=false; do not auto-create admin scopes.

### 40.6. Exercise 5 — testing export AND policy

Policy GET /api/orders/export requires **orders:read and orders:export**. Write four WebTestClient test cases:

~~~text
No scope       -> deny
Read only      -> deny
Export only    -> deny
Read + export  -> pass scope check, domain may still deny
~~~

Explain why .hasAuthority("SCOPE_orders:export") at the HTTP layer **is not enough**. Fix using explicit combined authorization or reactive method security AND. Run negative tests proving export-only was blocked.

### 40.7. Exercise 6 — testing tenant/owner BOLA

Mock principal user-42, tenant alpha, SCOPE_orders:read. Call GET /api/tenants/beta/orders/987, where Order 987 belongs to Beta. Choose a policy returning 403 or concealment 404, then test that the response leaks no Beta row. Change path to Alpha while DB row stays Beta: tenant-filtered query must still deny.

### 40.8. Exercise 7 — scope revocation over time

AS issues T with cancel scope; RS caches for 7 seconds. T is revoked at second 2. Using fake Clock/Ticker test:

1. Positive cache fill at second 0.
2. Request within TTL per policy.
3. Hard TTL expires, AS returns inactive.
4. Cancel is rejected; no side effects.
5. AS unavailable after TTL must not extend the principal.
6. A token T2 with the same subject but read scope only must not borrow T's cancel.

### 40.9. Exercise 8 — investigating production 403s

You observe 403s rising after a deployment. Verify in sequence:

- Is Gateway/WAF/CSRF blocking before WebFlux security?
- Does AS token metadata still have the same scopes as before?
- Which HTTP AuthorizationManager rule is matching?
- Is @EnableReactiveMethodSecurity active?
- Did tenant/object ownership policy change?
- Does introspection cache hold stale authorities/old mapping version?
- Are multiple SecurityWebFilterChains selecting the wrong chain?
- Is the Client sending a token with the wrong audience?

Conclude based on **request ID, denial source, synthetic test token, and policy version**, without pasting production access tokens into tickets.

**Remember:** **WebTestClient with bearer tokens** is not just sending an Authorization header and asserting 200/401/403. In Spring Security WebFlux, **mockOpaqueToken()** helps test authorization with a fake principal yet **skips AS introspection**; raw **Authorization: Bearer** through SecurityWebFilterChain triggers **ReactiveOpaqueTokenIntrospector**; a mock HTTP AS verifies scope conversion and protocol, while live HTTP tests additionally verify network/Gateway/TLS. One must distinguish **401 invalid_token** from **403 insufficient_scope**, prevent 403 false positives caused by CSRF, verify audience/tenant/ownership, revocation/cache freshness, zero side effects, and fail closed when AS is unavailable. Do not use test helpers as authentication implementations in production.

## Official references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, Resource Server, access token, and scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope, aud, exp, caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, invalid_token, and insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource/audience restrictions.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof, nonce/replay, and binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security guidance.
- [Spring Security — Reactive OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): WebFlux Resource Server introspection.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebTestClient and SecurityMockServerConfigurers.
- [Spring Security — Testing OAuth 2.0 (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): mockOpaqueToken/mockJwt and reactive web security tests.
- [Spring Security — ReactiveOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/ReactiveOpaqueTokenIntrospector.html): reactive introspection contract.
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): @EnableReactiveMethodSecurity, @PreAuthorize.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): bindToController, bindToApplicationContext and bindToServer modes.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): @SpringBootTest and test web environments.
- [Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier and virtual time.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): BOLA and authorization risks.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default, least privilege and object checks.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): safe authentication/security logging.

**Version and scope note:** Java/WebTestClient examples describe testing on modern Spring Boot/Spring Security. Reactive test configurer names, builders, auto-configuration, and exception mappings may change across versions/BOMs. Before applying, check actual Javadoc/version, AS-specific introspection contract, controller fixtures, and domain authorization. This is a **Knowledge lesson written at STEP 4**, prior to a STEP 6 Content QA/domain refactor round.
