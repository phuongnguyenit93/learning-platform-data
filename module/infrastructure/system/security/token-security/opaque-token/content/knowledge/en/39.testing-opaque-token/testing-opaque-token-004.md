# Testing Scopes

> **Chapter:** Testing opaque token  
> **Lesson:** Testing scopes  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Goal:** Design and implement a test suite proving that a Resource Server permits an operation only when the **opaque access token has been verified**, has the **right granted scopes**, right **audience**, is neither expired nor revoked, and satisfies **tenant, subject, ownership, and business authorization** conditions. Distinguish testing scope logic, testing Spring Security with a mock principal, testing **BearerTokenAuthenticationFilter → OpaqueTokenIntrospector → Authorization Server**, and testing the AS/RS contract. Know how to assert **401 invalid_token** vs **403 insufficient_scope**, test AND/OR and exact-match, missing/wrongly typed scope metadata, stale cache, AS outage, and avoid false-positive tests.

## 1. Why must scopes be tested specifically for opaque tokens?

In OAuth 2.0, **scope** represents the range of permissions that the Authorization Server (AS) granted to an access token. A Resource Server (RS) needs not only to know whether a token is valid, but also to verify **what the token is permitted to do**.

For example, a Client sends a request:

~~~http
POST /orders/123/cancel HTTP/1.1
Host: orders-api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

The AS may return an introspection result per RFC 7662:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

The token is active yet only has the **orders:read** permission. If the endpoint requires **orders:cancel**, the system must deny it; a Bearer Resource API typically returns **403 Forbidden** with **insufficient_scope** per RFC 6750.

~~~text
Token: active=true, aud=orders-api, scope=orders:read
Request: POST /orders/123/cancel
Required scope: orders:cancel

Result:
  Token validation succeeds.
  Authorization fails.
  HTTP 403 Forbidden is appropriate for insufficient_scope.
~~~

Key point: 403 does not necessarily prove a token was authenticated beforehand. HTTP 403 can also come from a WAF, IP allowlist, or CSRF. You must know **which layer** rejected the request.

### 1.1. Safety objectives

- Do not treat active=true as permission on every endpoint.
- Do not use 403 to mask an invalid token or an AS outage.
- Do not call something missing scope when the true cause is wrong tenant/object owner.
- Do not expose raw tokens, sensitive scopes, or tenant/object metadata in errors.
- Help the Client distinguish whether it needs to log in, request permission, fix the request, or handle a temporary outage.

## 2. Where does scope appear in the opaque introspection flow?

An opaque access token may be a hard-to-guess string that the RS cannot decode directly into claims. The RS typically calls the AS via HTTPS introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Response verified by the AS:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

With this response, the RS can construct an authenticated principal carrying the corresponding authorities.

### 2.1. Scope is granted data, not client-submitted data

**Do not take scopes from** a self-declared request header:

~~~http
X-Scope: orders:admin
X-Role: ADMIN
~~~

or from the body/query of the protected request to grant privileges. Scopes used for authorization must come from **trusted AS metadata** or a policy mapping with a verified source.

### 2.2. Distinguish requested scopes from granted scopes

At the token/authorization endpoint, the Client can **request** scopes. The AS decides which scopes to grant based on Client registration, grant, user consent, and security policy.

At the Resource Server, we check the **granted scopes in the presented access token**, not the list of scopes the Client claims it previously requested.

### 2.3. RFC 7662 does not require every response to include scope

RFC 7662 defines **active** as the core field in an introspection response; other metadata such as scope, client_id, aud, and exp are optional/profile-dependent.

If an API requires a scope to protect an endpoint, **missing scope must not default to all scopes**. Depending on the AS–RS contract, the RS may treat a response missing required metadata as profile-incompatible or let the authorization check deny due to lacking the required authority. Tests must reflect that choice.

### 2.4. AS caller auth differs from the end-user token

The RS uses its own credentials when introspecting. HTTP 401/403 from the AS because the **RS caller is unauthenticated/unauthorized** is an integration failure, not evidence that the user's token lacks scope.

### 2.5. token_type_hint is only a hint

The **token_type_hint=access_token** parameter does not by itself prove a string is an access token. The RS/AS contract must prevent refresh tokens/ID tokens from being used as credentials for the Resource API.

## 3. Defining the test oracle: when to allow and when to deny?

A **test oracle** is the rule defining the expected outcome of a test, preventing tests written to match a buggy implementation.

Example orders-api:

| HTTP operation | Required scope | Additional authorization |
|---|---|---|
| GET /orders/{id} | orders:read | Tenant + order ownership |
| GET /orders | orders:read | Tenant filter |
| POST /orders | orders:write | Business policy |
| PATCH /orders/{id} | orders:write | Tenant + editor rights |
| POST /orders/{id}/cancel | orders:cancel | Ownership + cancellable state |
| GET /orders/export | orders:export | Data classification/approval |
| DELETE /orders/{id} | orders:delete | Admin approval + tenant |

### 3.1. Grant only needed scopes, do not infer hierarchies

If a token has **orders:write**, do not assume it has **orders:cancel** unless the AS–RS contract explicitly defines that. An access token with **orders:read** also does not automatically have **orders:export**.

### 3.2. Positive test

Token has active=true, aud=orders-api, valid exp, the right scope, and domain permission; the HTTP operation executes.

### 3.3. Negative test

Token is otherwise valid yet lacks the scope, calling the endpoint requiring that scope; the RS must deny and **execute no side effects**.

### 3.4. Authentication-negative test

Token is inactive, revoked, expired, wrong audience, or wrong token class; it must not pass merely because the metadata contains the desired scope string.

### 3.5. Domain-negative test

Token has the right scope yet the object belongs to another tenant or the user lacks owner/delegation permission; must deny even though the scope check passes.

### 3.6. Why record the expected reason?

If a test expects only HTTP 403, a POST might be blocked by **CSRF** rather than missing scope. Tests must verify setup conditions, execution path, and denial reason where needed.

## 4. Permission model and minimal test token set

A fixture set includes:

~~~yaml
# Bộ test data khái niệm, không phải chuẩn khai báo AS.
tokens:
  read:
    active: true
    audience: orders-api
    scope: "orders:read"
    tenant: alpha
    exp: future

  write:
    active: true
    audience: orders-api
    scope: "orders:write"
    tenant: alpha
    exp: future

  read_and_cancel:
    active: true
    audience: orders-api
    scope: "orders:read orders:cancel"
    tenant: alpha
    exp: future

  no_scope:
    active: true
    audience: orders-api
    scope: ""
    tenant: alpha
    exp: future

  wrong_resource:
    active: true
    audience: payments-api
    scope: "orders:read orders:cancel"
    tenant: alpha
    exp: future

  inactive:
    active: false

  revoked:
    active: false

  expired:
    active: true
    audience: orders-api
    scope: "orders:cancel"
    exp: past

  other_tenant:
    active: true
    audience: orders-api
    scope: "orders:read"
    tenant: beta
    exp: future
~~~

### 4.1. All test tokens are synthetic data only

Do not use real production access tokens/refresh tokens or live Client secrets as fixtures. Do not print raw Authorization headers into CI logs.

### 4.2. Dates/times must be deterministic

Use **Clock.fixed** for exp policies and a fake ticker for cache TTL if the cache supports clock/ticker injection. Test token exp should not rely on a hardcoded UNIX timestamp that could become past when tests run later.

### 4.3. Fixtures must vary by exactly one condition when needed

A token testing missing scope must have **valid aud, exp, active, and tenant**; otherwise the test may fail on wrong audience before the scope check. Good negative tests **control each variable independently**.

### 4.4. Group by test layer

- Unit policy tests: mocked principal/authorities.
- Spring web authorization: MockMvc opaqueToken helper.
- Spring real authentication path: raw Bearer header with test introspector.
- AS HTTP contract: mock AS/staging.
- Caching/resilience: fake time/chaos/concurrency.

Do not treat a test at one layer as replacing another layer.

## 5. Testing exact match: avoiding wrong scope comparisons

Spring Security usually represents OAuth scopes as **GrantedAuthority** instances prefixed with **SCOPE_**.

~~~text
Introspection metadata:
  scope = "orders:read orders:cancel"

Authenticated principal:
  SCOPE_orders:read
  SCOPE_orders:cancel
~~~

### 5.1. Anti-pattern: startsWith/contains

~~~java
boolean allowed = authorities.stream().anyMatch(
    a -> a.getAuthority().startsWith("SCOPE_orders:")
);
~~~

This logic can let **orders:read** pass a check needing **orders:cancel**, or treat **orders:admin-test** as orders:admin.

### 5.2. Exact match

~~~java
boolean hasCancel = authorities.stream().anyMatch(
    a -> "SCOPE_orders:cancel".equals(a.getAuthority())
);
~~~

### 5.3. Variations to test

| Token's granted authority | Required authority | Result |
|---|---|---|
| SCOPE_orders:read | SCOPE_orders:read | Allow for scope condition |
| SCOPE_orders:read | SCOPE_orders:cancel | Deny |
| SCOPE_orders:cancel-other | SCOPE_orders:cancel | Deny |
| SCOPE_orders:cancel | SCOPE_orders:cancel | Allow for scope condition |
| SCOPE_orders:Cancel | SCOPE_orders:cancel | Deny if exact/case-sensitive policy |
| ROLE_ADMIN | SCOPE_orders:cancel | Deny if no explicit mapping |
| SCOPE_orders:* | SCOPE_orders:cancel | Deny if wildcard is not defined |
| (empty) | SCOPE_orders:read | Deny |

### 5.4. Scope is not an automatic role

Do not convert every scope containing “admin” into ROLE_ADMIN. If mapping domain permissions, use an explicit allowlist and test that unknown scopes grant no extra privileges.

### 5.5. Scope is not token class

A string orders:cancel does not make an inactive/revoked/expired token valid. Authentication checks must still run before scope authorization.

## 6. AND, OR, and multiple scopes: testing exact logic

Some APIs require **all** scopes; others allow **one of several** scopes. These are two different contracts and require separate tests.

### 6.1. AND: must have both read and export

For example, a sensitive report export endpoint requires two scopes:

~~~text
required = ["orders:read", "orders:export"]
policy = ALL

Token A: orders:read                -> DENY
Token B: orders:export              -> DENY
Token C: orders:read orders:export  -> ALLOW scope check
Token D: no scopes                  -> DENY
~~~

### 6.2. OR: has either read or audit

An endpoint may allow:

~~~text
required = ["orders:read", "orders:audit"]
policy = ANY

Token A: orders:read     -> ALLOW scope check
Token B: orders:audit    -> ALLOW scope check
Token C: profile:read    -> DENY
~~~

### 6.3. Spring request authorization

For a single scope:

~~~java
.requestMatchers(HttpMethod.GET, "/orders/**")
.hasAuthority("SCOPE_orders:read")
~~~

If using .hasAnyAuthority("SCOPE_orders:read", "SCOPE_orders:audit"), the semantics are **OR**. If all are required, use an explicit AND policy (such as a lambda AuthorizationManager or a method-security expression checking both), not hasAnyAuthority.

### 6.4. Method-security AND example

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and "
  + "hasAuthority('SCOPE_orders:export')"
)
public ExportResult exportOrders() {
    // Domain authorization and export auditing still required.
}
~~~

ExportResult and its implementation are application-defined, not Spring built-ins.

### 6.5. Testing the policy matrix

For two required scopes **A** and **B**, test all 4 cases: neither, A only, B only, and both A+B. Add unknown/near-match scopes to catch accidental wildcards.

## 7. Distinguishing 401 invalid_token from 403 insufficient_scope

**RFC 6750 §3.1** describes Bearer error semantics:

| Error | Context | Typical corresponding status |
|---|---|---:|
| invalid_request | Bearer credential sent improperly (per RFC rules) | 400 |
| invalid_token | Token expired, revoked, malformed, or invalid | 401 |
| insufficient_scope | Valid token yet lacks required privileges | 403 |

### 7.1. Token lacking scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
~~~

### 7.2. Inactive token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

### 7.3. Missing token

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
~~~

When no authentication information is present, RFC 6750 recommends omitting detailed error codes as if an invalid token had been presented.

### 7.4. AS introspection unavailable

When the AS times out, there is no fresh verified state. **No principal may be created** and this error must not be called insufficient_scope. An API may design a 503 response, yet it requires mapping at the proper Spring Security authentication boundary rather than assuming the framework always returns 503.

### 7.5. Domain permission denial

A token with the required scope yet wrong tenant or non-owning user may return **403 or concealment 404** per policy. Do not attach scope=orders:read to the challenge if the token already possesses that scope.

### 7.6. Do not assert 403 for every negative test

A test expecting 403 for a revoked token may validate a buggy implementation. Tests must go from **cause → expected error code/status → side effects**.

## 8. Architecture diagram of testing layers

~~~mermaid
flowchart TB
    A["Scope policy unit tests"] --> B["Spring HTTP authorization with fake principal"]
    B --> C["Real Bearer filter + test OpaqueTokenIntrospector"]
    C --> D["HTTP AS introspection contract tests"]
    D --> E["Cache, revocation, AS outage, multi-tenant chaos"]
    E --> F["Production observability and regression gates"]
    G["Client requests"] --> H["BearerTokenAuthenticationFilter"]
    H --> I["OpaqueTokenIntrospector"]
    I --> J["Authorization Server /introspect"]
    H --> K["SecurityFilterChain scope check"]
    K --> L["Method/domain tenant + owner checks"]
~~~

### 8.1. Each layer proves something different

| Layer | Proves | Does not prove |
|---|---|---|
| Unit predicate | Exact scope, AND/OR | SecurityFilterChain and AS |
| MockMvc opaqueToken helper | Authority-based rules | Bearer extraction / introspection |
| Raw-header MockMvc | Filter bean wiring + denied status | AS HTTP/TLS if delegate is fake |
| AS HTTP stub | JSON contract, caller auth, mapping | Real production AS infrastructure |
| AS staging/E2E | OAuth issuance, real scopes, revocation | Does not automatically cover every failure mode |
| Chaos/load tests | Resilience, concurrency, caching | Does not replace unit correctness |

### 8.2. Do not test using only one approach

If using only the opaqueToken() helper, tests can pass while the production introspector actually **fails to produce SCOPE_ authorities**. If testing only AS staging, it is easy to miss route matchers or domain authorization. Multiple layers must be combined.

## 9. Configuring Spring Security Resource Server so scope tests are meaningful

In the Spring Security Servlet stack, HTTP security policies must be declared clearly per action. Then tests must prove requests actually pass through the right filter chain.

### 9.1. Illustrative configuration

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authorization.AuthorizationManagers;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            OpaqueTokenIntrospector introspector) throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.POST, "/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .requestMatchers(
                    HttpMethod.GET, "/orders/export")
                    .access(AuthorizationManagers.allOf(
                        AuthorityAuthorizationManager.hasAuthority(
                            "SCOPE_orders:read"),
                        AuthorityAuthorizationManager.hasAuthority(
                            "SCOPE_orders:export")))
                .requestMatchers(
                    HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(
                    HttpMethod.POST, "/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(opaque -> opaque
                    .introspector(introspector)))
            .build();
    }
}
~~~

**Note:** The example uses AuthorizationManagers.allOf with two AuthorityAuthorizationManagers to express an **explicit AND**. Check API/generic types against your actual Spring Security BOM; if using another version, use an equivalent AuthorizationManager or method security supporting AND. The goal is to describe testable policy, not assume an identical DSL across all versions.

### 9.2. Route matcher ordering

Place **GET /orders/export** before **GET /orders/** if a broader matcher could swallow export. A test must prove the export route does not accidentally require only orders:read.

### 9.3. anyRequest().denyAll() as a safe default

The configuration uses denyAll for undeclared routes. In real systems, health, metrics, actuator, or public endpoints may be added under a dedicated rule/chain; avoid overly broad permitAll.

### 9.4. CSRF must be handled explicitly in tests

An app using browser cookies/sessions may need CSRF protection, causing POSTs to receive 403 **before** the scope rule. For a stateless API accepting only Bearer Authorization and not relying on ambient cookies, CSRF policy may differ. Do not disable CSRF arbitrarily just to make tests pass; tests must express the actual threat model.

### 9.5. Testing which security chain runs

An app may have multiple SecurityFilterChains with @Order/securityMatcher; if `/orders/123/cancel` matches another chain, it can bypass scope rules. Integration tests must cover key external paths/methods.

## 10. Unit testing predicates: exact match and AND/OR

Pure scope predicates fit JUnit 5 without needing a Spring context.

### 10.1. Java utility test

~~~java
package example.orders.security;

import java.util.Collection;
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RequiredScopesTest {

    static boolean containsAllScopes(
            Collection<String> grantedScopes,
            Collection<String> requiredScopes) {
        return grantedScopes.containsAll(requiredScopes);
    }

    static boolean containsAnyScope(
            Collection<String> grantedScopes,
            Collection<String> requiredScopes) {
        return requiredScopes.stream()
            .anyMatch(grantedScopes::contains);
    }

    @Test
    void checksAndExactly() {
        Set<String> all = Set.of(
            "orders:read", "orders:export");
        Set<String> onlyRead = Set.of("orders:read");

        assertTrue(containsAllScopes(
            all, Set.of("orders:read", "orders:export")));
        assertFalse(containsAllScopes(
            onlyRead, Set.of("orders:read", "orders:export")));
    }

    @Test
    void checksOrExactly() {
        assertTrue(containsAnyScope(
            Set.of("orders:audit"),
            Set.of("orders:read", "orders:audit")));
        assertFalse(containsAnyScope(
            Set.of("profile:read"),
            Set.of("orders:read", "orders:audit")));
    }

    @Test
    void similarPrefixIsNotSameScope() {
        assertFalse(containsAllScopes(
            Set.of("orders:read-all"),
            Set.of("orders:read")));
    }
}
~~~

### 10.2. Note on empty required scopes

If requiredScopes is empty, Collection.containsAll(empty) returns true. This may be intentional when an endpoint needs no OAuth scope yet still requires authentication; for a sensitive endpoint, an empty required-scopes config may be a bug. Use config-validation tests to reject empty when policy requires at least one scope.

### 10.3. String normalization

Do not blindly trim/lowercase user scopes before authorization; OAuth scope tokens have meaning per the AS–RS contract and are character/case-sensitive. If the AS issues empty/space-separated scopes, standard parsing must be verified against the AS contract.

### 10.4. Unit predicates do not prove endpoint policy

The tests above verify only the functions, not HTTP matchers, Spring authorities, the actual introspector, or AS metadata. They are one layer in the test suite.

## 11. MockMvc opaqueToken(): testing scope rules without the AS

Spring Security Test supports **SecurityMockMvcRequestPostProcessors.opaqueToken()** to inject an authenticated OAuth2 context into a test request.

### 11.1. Read-only principal calling GET

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

**Condition:** Controller/domain fixtures allow reading order 123. If the order does not exist or the caller lacks ownership, the response may be 403/404 even when the scope passes.

### 11.2. Read-only principal calling POST cancel: expect 403

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

### 11.3. Principal with cancel scope: scope guard passes

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:cancel"))))
    .andExpect(status().is2xxSuccessful());
~~~

**Condition:** the test route can execute the business action; e.g., the order is in a cancellable state, matches tenant/owner, and has no validation errors.

### 11.4. Why with(csrf())?

If CSRF is enabled, a POST request without a CSRF token may be blocked with 403 before OAuth scope authorization. When the test's goal is **scope**, add the CSRF test helper to avoid a false positive. Simultaneously write separate tests proving CSRF genuinely works in apps using cookies/sessions.

### 11.5. Do not use opaqueToken() to prove AS introspection

The helper above **skips sending a raw Bearer token to the introspector**. It suits testing **authorization filters/method rules with an existing principal**, yet does not prove:

- Bearer token is extracted accurately.
- OpaqueTokenIntrospector bean is invoked.
- Introspection active=false is rejected.
- AS JSON scope is parsed accurately.
- Audience/exp/token class are checked.
- Verified metadata caching works properly.
- AS TLS, caller credentials, and timeouts are handled properly.

## 12. Building controlled test principals and authorities

To prevent scope mix-ups in tests, build a dedicated helper with explicit grants and attributes.

### 12.1. Creating a test principal

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core
    .DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core
    .OAuth2AuthenticatedPrincipal;

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of(
            "sub", "user-42",
            "tenant_id", "alpha",
            "aud", List.of("orders-api"),
            "exp", Instant.parse("2030-01-01T00:10:00Z")
        ),
        List.of(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        )
    );
~~~

### 12.2. Authority list must be exact

When using MockMvc opaqueToken().authorities(...), the passed authorities are **permissions already pre-granted by the test**; this does not test the Spring AS scope mapper. Tests must clearly state they are authorization tests, not AS contract tests.

### 12.3. Restrict overly powerful default principals

If a fixture helper defaults to orders:read/orders:write/orders:admin for every test, a test that forgets to specify scope may pass falsely. Use **deny-by-default** and grant only the scopes needed for each scenario.

### 12.4. Tenant/subject is not scope

A principal with SCOPE_orders:read and tenant alpha must not read every Alpha or Beta order. Include sufficient domain test fixtures to verify ownership and tenant filtering.

## 13. Parameterized tests: one matrix instead of scattered cases

JUnit 5 @ParameterizedTest helps test multiple scope combinations for the same endpoint.

### 13.1. Illustrative MethodSource example

~~~java
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority
    .SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CancelScopeMvcTest {

    @Autowired
    private MockMvc mvc;

    static Stream<Arguments> scopeCases() {
        return Stream.of(
            Arguments.of(
                List.of("orders:read"), false),
            Arguments.of(
                List.of("orders:cancel"), true),
            Arguments.of(
                List.of("orders:cancel-other"), false),
            Arguments.of(
                List.of("orders:read", "orders:cancel"), true),
            Arguments.of(
                List.of(), false)
        );
    }

    @ParameterizedTest
    @MethodSource("scopeCases")
    void cancelNeedsExactScope(
            List<String> scopes, boolean allowed) throws Exception {

        var authorities = scopes.stream()
            .map(scope -> new SimpleGrantedAuthority(
                "SCOPE_" + scope))
            .toArray(GrantedAuthority[]::new);

        var result = mvc.perform(
            post("/orders/123/cancel")
                .with(csrf())
                .with(opaqueToken().authorities(authorities)));

        if (allowed) {
            result.andExpect(status().is2xxSuccessful());
        } else {
            result.andExpect(status().isForbidden());
        }
    }
}
~~~

**Note:** The example has @SpringBootTest, @AutoConfigureMockMvc, and @Autowired MockMvc; to run, it also needs an app/context with security config, a controller for the cancel route, and a test order fixture whose business policy permits cancellation when the scope matches. This test uses a fake principal so it does not check remote introspection.

### 13.2. Why not assert only HTTP status?

For allowed=true, verify the actual business operation occurred per the fixture. For allowed=false, verify the repository/service **was not called to mutate data**, rather than just observing a 403 from some arbitrary filter.

### 13.3. Do not over-widen the case table

Test names should describe exact causes, e.g., missingCancelScopeDenies. Combinations involving wrong audience or revoked tokens belong in separate authentication tests so causes do not get mixed.

### 13.4. Testing equivalence classes

- No scopes.
- Required scope.
- Unrelated scope.
- Similar prefix/suffix scope.
- Multiple scopes, including required.
- Multiple scopes, missing required.
- Scope with different uppercase/lowercase characters.
- Duplicate scopes in the AS response.

## 14. Testing AND/OR in method security

When using @PreAuthorize to check two scopes, tests must run through the proxy with method security enabled.

### 14.1. Method security example

~~~java
@Service
public class OrderExportService {

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and "
      + "hasAuthority('SCOPE_orders:export')"
    )
    public byte[] exportOrders(VerifiedActor actor) {
        // Domain checks and export logic.
        return new byte[0];
    }
}
~~~

**VerifiedActor** is an application-defined type; import @Service and @PreAuthorize per your Spring version. Method-security checks can rely on the authenticated principal, yet the domain actor parameter must also be constructed from trusted context.

### 14.2. Testing 4 combinations

| Principal's scopes | Expectation |
|---|---|
| None | Deny |
| orders:read | Deny |
| orders:export | Deny |
| orders:read + orders:export | Pass scope expression |

### 14.3. Conditions that easily prevent annotations from running

- **@EnableMethodSecurity** is not enabled.
- Calling a method within the same bean (self-invocation in a proxy-based setup).
- Testing `new OrderExportService(...)` directly instead of the Spring-managed bean.
- SecurityContext does not hold the proper Authentication.
- Method invoked through a path bypassing the Spring proxy.

### 14.4. Testing the real proxy

In integration tests, call the Spring-managed service through the bean, using @WithMockUser or OAuth2 Authentication setup depending on the exact logic being tested. Never treat a unit test calling a Java method directly as proof that @PreAuthorize is enforced.

### 14.5. Domain still has its own check layer

Even when both read and export scopes are sufficient, the actor may only export orders matching their tenant/permissions. A 200 after @PreAuthorize does not prove other tenants are not leaked.

## 15. 403 must be due to missing scope, not CSRF or business state

A 403 test can become a false positive if the request lacks a CSRF token, the object does not exist, or JSON validation fails before the scope check.

### 15.1. Setting valid baseline conditions

To test missing scope:

1. Valid Token/Authentication.
2. Valid audience and exp.
3. Valid HTTP method/URL/body.
4. Appropriate CSRF setup.
5. Domain fixture permits the operation if scope is sufficient.
6. Only the **required authority** is missing.

### 15.2. Checking side effects too

Example with a Mockito test mocking an application service:

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());

verifyNoInteractions(orderCancellationService);
~~~

If the controller invokes the service before the security rule runs or the route matcher is wrong, this assertion catches it. For domain denials when the service is already invoked, assert **no DB updates** rather than necessarily verifyNoInteractions.

### 15.3. Optionally verify challenge

If the Spring security handler is configured for Bearer tokens, missing scope on an authenticated Bearer request may produce WWW-Authenticate with error="insufficient_scope". Test the header on your exact Spring version; do not assert that every domain 403 carries this challenge.

### 15.4. 400, 401, and 403 differ

A request missing an Authorization header is blocked with 401, not 403; an inactive token gets 401; an active token lacking scope gets 403. Test separately so you do not rely on one generic status.

## 16. Do not use user A's scopes for token/user B

A bug can appear when an application caches authorities by **sub** or **client_id** instead of token + verification context.

~~~text
Token T1:
  sub=user-42, scope=orders:read orders:cancel

Token T2:
  sub=user-42, scope=orders:read

Bad cache key: sub=user-42
T2 may inherit cancel from T1.
~~~

### 16.1. Testing two tokens with the same subject, different scopes

1. Fake AS returns T1 scope orders:read orders:cancel.
2. Fake AS returns T2 scope orders:read.
3. POST cancel request with T1 may pass if domain allows.
4. POST cancel request with T2 **must get 403**.
5. Cached scope from T1 must not be used for T2.

### 16.2. Testing a shared multi-tenant Client

Client saas-web has tokens T-Alpha and T-Beta, identically named scopes yet different tenant permissions. Even though both have orders:read, T-Alpha must not read Beta's data.

### 16.3. Testing AS/caller/audience namespaces

A raw token string appearing across two different trusted AS namespaces must not share cached metadata/authorities. Cache keys need issuer/AS, introspection caller, resource audience, and policy version per design.

### 16.4. Cache key must not contain the raw token

A conceptually safe approach:

~~~text
fingerprint = HMAC-SHA256(cache_secret, raw_access_token)

cache_key = encode_unambiguously(
    trusted_issuer,
    rs_introspection_caller,
    resource_audience,
    mapping_policy_version,
    fingerprint
)
~~~

Dedicated HMAC secret; do not log raw tokens/fingerprints in metric labels. **A right cache key does not replace TTL/exp/revocation policies**.

## 17. Raw Bearer header: testing that the filter chain and introspector are actually invoked

To prove an opaque access token is verified from an HTTP request, tests must **send the Authorization header**, rather than using helpers that pre-inject a principal.

~~~http
GET /orders/123 HTTP/1.1
Authorization: Bearer TEST_ONLY_READ_TOKEN
~~~

Path being verified:

~~~text
MockMvc HTTP request
  -> BearerTokenAuthenticationFilter
  -> configured OpaqueTokenIntrospector bean
  -> verified attributes + SCOPE_ authorities
  -> HTTP AuthorizationManager
  -> Controller/Domain policy
~~~

### 17.1. A fake delegate counting calls

In a Spring test context, you can create a test-only OpaqueTokenIntrospector:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.security.oauth2.core
    .DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core
    .OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection
    .BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection
    .OpaqueTokenIntrospector;

final class TestOnlyIntrospector implements OpaqueTokenIntrospector {

    final AtomicInteger calls = new AtomicInteger();

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        calls.incrementAndGet();

        if ("TEST_ONLY_READ_TOKEN".equals(token)) {
            return principal("orders:read");
        }
        if ("TEST_ONLY_CANCEL_TOKEN".equals(token)) {
            return principal("orders:cancel");
        }

        throw new BadOpaqueTokenException("Test token inactive");
    }

    private static OAuth2AuthenticatedPrincipal principal(
            String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "aud", List.of("orders-api"),
                "exp", Instant.parse("2030-01-01T00:10:00Z"),
                "scope", scope
            ),
            List.of(
                new SimpleGrantedAuthority("SCOPE_" + scope)
            )
        );
    }
}
~~~

The example intentionally uses synthetic token strings and constructs principals directly. **It does not prove that AS JSON introspection is parsed accurately**, yet allows verifying filter wiring and passing the exact token value.

**Time-limit note:** If tests run after the assumed exp timestamp, the test may still pass if the fake delegate does not check exp itself. Hence separate AS contract/strict policy tests with a controlled Clock are needed; never use this stub as a production implementation.

### 17.2. Registering the fake delegate in the Spring test context

Export only **one** test bean of type OpaqueTokenIntrospector, rather than two @Primary beans which can cause ambiguity when Spring resolves the introspector:

~~~java
@TestConfiguration
class OpaqueTestBeans {
    @Bean
    @Primary
    OpaqueTokenIntrospector testIntrospector() {
        return new TestOnlyIntrospector();
    }
}
~~~

Or use @MockitoBean/@MockBean depending on your version with Mockito stubbing and verification. This is **test configuration**; never enable it in production.

### 17.3. Testing real requests

~~~java
mvc.perform(get("/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_READ_TOKEN"))
    .andExpect(status().isOk());

mvc.perform(post("/orders/123/cancel")
        .with(csrf())
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_READ_TOKEN"))
    .andExpect(status().isForbidden());
~~~

Assert that the fake delegate received the exact token string and expected call count. If the route requires a domain owner, test fixtures must ensure GET reaches the controller without unrelated denials.

### 17.4. No Authorization header

~~~java
mvc.perform(get("/orders/123"))
    .andExpect(status().isUnauthorized());
~~~

Do not pick up a principal from a previous request or arbitrary session cache.

### 17.5. Invalid token

~~~java
mvc.perform(get("/orders/123")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer TEST_ONLY_UNKNOWN_TOKEN"))
    .andExpect(status().isUnauthorized());
~~~

With a suitable Bearer entry point, you can check for the invalid_token challenge error. Never create a fallback principal from an unknown token.

### 17.6. Boundary of this test

The fake introspector returns a Principal **already populated with authorities**, without verifying that SpringOpaqueTokenIntrospector maps a scope string into GrantedAuthorities. That part must be tested using an HTTP AS stub.

## 18. Spring test setup needs sufficient and matching dependencies

A Servlet Spring Security Resource Server test suite typically needs these test dependencies:

~~~xml
<dependencies>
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

Use Spring Boot dependency management/BOM so Spring Security and test integration versions remain compatible. Do not hardcode versions differing from your project without checking.

### 18.1. Choosing @SpringBootTest or @WebMvcTest

| Test style | Goal |
|---|---|
| @SpringBootTest + @AutoConfigureMockMvc | Test multiple real components in the application context |
| @WebMvcTest | MVC slice; must import/provide security config and test beans properly |
| Pure JUnit | Scope predicates/denial reasons without Spring |
| WebTestClient | Reactive WebFlux pipeline or servlet integration depending on setup |
| HTTP AS stub | Test the real Spring introspection client + wire protocol |

### 18.2. @Import test configuration

A skeleton:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Import(OpaqueTestBeans.class)
class OrdersScopeHttpTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    OpaqueTokenIntrospector introspector;

    // Test methods use raw Authorization: Bearer ...
}
~~~

The test bean must be selected properly by Spring. If production declares a @Bean with the same name/type and Boot disallows overriding, use a test profile/conditional configuration or mock replacement per project rules. Never modify production config just to make tests pass.

### 18.3. Bean wiring must be explicit when there are multiple introspectors

If there are AS-A and AS-B, the app may have multiple OpaqueTokenIntrospector instances. SecurityFilterChain must select the right trusted AS per known route/tenant/Client profile. Test wrong-route/wrong-issuer to catch miswired beans.

### 18.4. Never use test authentication bypasses outside tests

A fake introspector that always returns an active principal is a vulnerability if accidentally enabled in production. Restrict @TestConfiguration to test sources, validate build/test profiles, and run smoke tests on production startup.

## 19. AS HTTP stub: testing scope conversion from wire format

A raw Bearer header with a fake delegate does not yet prove the AS JSON schema. The next step is running a **mock HTTP introspection endpoint** via WireMock, MockWebServer, or an appropriate test server, and configuring the real **SpringOpaqueTokenIntrospector** to call it.

### 19.1. Flow under test

~~~mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc test
    participant F as Bearer filter
    participant S as SpringOpaqueTokenIntrospector
    participant A as Local mock AS /introspect
    participant Z as Scope AuthorizationManager
    T->>F: GET /orders/123 Bearer T
    F->>S: introspect(T)
    S->>A: POST token=T + authenticated RS caller
    A-->>S: active=true, scope="orders:read", aud, exp
    S-->>F: Verified principal authorities
    F->>Z: SCOPE_orders:read
    Z-->>T: Authorized / denied by policy
~~~

### 19.2. Schema-compliant HTTP stub response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:export",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

In tests, choose an exp in the future relative to the test Clock and a TTL matching the contract.

### 19.3. Assertions needed

- Spring sends **POST** to the right introspection URI.
- Request uses form-encoding and carries the exact opaque token.
- RS uses the right credentials against the AS stub without leaking credentials to Client responses.
- AS response active=true is parsed per contract.
- Space-delimited scope string is mapped to **SCOPE_orders:read** and **SCOPE_orders:export**.
- Does not auto-grant ROLE_ADMIN or scopes absent from the response.
- Required scopes at HTTP/method policies pass or deny accurately.
- When AS active=false, no authenticated principal is created.
- Wrong audience/expired/missing fields are blocked by the **policy wrapper** if the AS profile requires them.

### 19.4. Do not treat active=true as the final verdict

The default introspector may focus on the AS active flag and authority conversion; **audience/token class/exp acceptance policies** must be enforced by the RS per design. If the app requires strict metadata, test the wrapper handling it; do not assume merely using SpringOpaqueTokenIntrospector automatically rejects every wrong-audience response.

### 19.5. AS caller credential test

The mock AS stub receives Authorization Basic or whichever Client authentication method is configured. Verify that wrong credentials result in an integration failure; do not blindly copy AS HTTP 401/403 into Client 401/403 insufficient scope.

### 19.6. TLS tests

A local HTTP stub may suffice for JSON/scope contracts, yet production requires HTTPS/TLS certificate/hostname trust. Use a dedicated integration environment with TLS/staging AS to verify trust material and real caller credentials via secret manager; never put production secrets into CI fixtures.

## 20. Introspection response: unusual scope string cases

RFC 7662 defines the **scope** field, if present, as a String containing space-separated scope tokens per OAuth convention. Applications may apply additional profile restrictions.

### 20.1. Values to check

| Introspection metadata | Test expectation |
|---|---|
| scope="orders:read" | Single authority SCOPE_orders:read |
| scope="orders:read orders:write" | Two authorities if mapper is right |
| scope="" | No elevated scopes |
| scope missing | Do not grant default scopes |
| scope="profile:read" | Does not pass orders:read |
| scope="orders:read-all" | Does not pass orders:read |
| scope="orders:Read" | Does not pass orders:read if case-sensitive |
| scope="orders:read orders:read" | Grants no extra privileges |
| scope=["orders:read"] | Wrong JSON type per RFC profile; handle strictly |
| scope=42 or null | Do not create bogus SCOPE_ authorities |
| scope="orders:read,orders:write" | Do not implicitly treat comma as scope separator |
| scope="orders:read  orders:write" | May normalize whitespace per parser contract; test exact mapping |
| scope="orders:read\norders:write" | Malformed per profile or handle strictly; no log injection |
| scope containing a very long token | Bound response/metadata size and avoid OOM |
| unknown unregistered scope | Do not infer internal ROLE_ADMIN |

### 20.2. Do not rely on scope position

~~~text
"orders:read orders:cancel"
"orders:cancel orders:read"
~~~

If the contract treats scopes as a set, both grant equivalent permissions. Never write tests or code taking “the first scope” as the whole permission set.

### 20.3. Do not treat empty scopes as a default authentication error

An active=true token with no scopes may still be valid for an endpoint requiring only authentication, depending on the AS–RS contract. Yet an endpoint requiring orders:read **must deny**. If policy requires every token to have a scope, missing scope may be profile-invalid; tests must document that choice explicitly.

### 20.4. Spring versions and claim converters

Spring may convert certain attributes into collections or corresponding objects. When writing a custom introspector/authority mapper, check the **actual data type after conversion**, rather than assuming a raw JSON String is always inside the principal.

### 20.5. Do not treat token_type_hint as proof

A refresh token accidentally carrying scopes resembling an access token must still be rejected at the Resource API. The AS/RS token profile must verify token class; test negative token types if the AS supports distinguishing them.

## 21. AS issuance and scope authorization: testing the issuing side

The Resource Server does not decide on its own whether the AS issued scopes legitimately. A system test suite should test **AS token issuance** alongside **RS enforcement**.

### 21.1. Client Credentials token request

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <TEST_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread
~~~

The AS must authenticate the Client and enforce allowlists/registration grants.

### 21.2. Issuance tests

- Client is allowed only orders:read, requests orders:cancel → AS rejects or grants only allowed permissions per contract; RS must never receive cancel.
- Client is allowed orders:read and orders:write, requests only orders:read → token does not automatically get write if AS contract does not grant it.
- Client lacks the client_credentials grant → AS rejects.
- Wrong Client authentication → AS rejects.
- Token issued for audience orders-api → RS accepts only at orders-api.
- Token meant for payments-api has no privileges at orders-api.
- Confidential Client credentials are never reflected in logs/responses.

### 21.3. Authorization Code + PKCE

For user-delegated tokens, also test user consent/membership, redirect/state, PKCE, and actual granted scopes. **PKCE does not decide orders:cancel permission**; AS authorization policy still must check.

### 21.4. Do not assume requested scope = granted scope

The token response/metadata is the source of granted state; the Client can request broader scopes than the AS grants. The RS checks only the grants confirmed by the AS.

### 21.5. AS policy drift

When Client registration config changes, new tokens carry different scopes than older tokens. RS caching/authority mapping must respect the actual scopes per token rather than using the Client's registry as a shared principal cache.

## 22. Scope vs audience: building tests without false positives

A test missing scope yet having the wrong audience can be rejected at the authentication stage; asserting only a generic 401/403 fails to prove the scope guard.

### 22.1. Minimal scenario set

~~~text
A: active, aud=orders-api, scope=orders:read
   POST /orders/123/cancel
   -> scope denial 403.

B: active, aud=payments-api, scope=orders:cancel
   POST /orders/123/cancel
   -> token unusable for orders-api; not a successful authorization.

C: inactive, aud=orders-api, scope=orders:cancel
   POST /orders/123/cancel
   -> invalid-token branch.

D: active, aud=orders-api, scope=orders:cancel
   POST /orders/123/cancel
   -> scope pass; domain conditions still apply.
~~~

### 22.2. Do not infer cause from status alone

In B, a strict RS policy may reject as invalid_token 401; if buggy code skips checking aud yet lacks domain permission, you might still see 403. Therefore you must verify the **trusted validation stage** and expected denial source.

### 22.3. Audience can be checked by the AS per caller

An AS can return active=false for an RS not permitted to know or use a token; the RS can also enforce aud from metadata. Tests must reflect the specific contract rather than assuming a single mechanism.

### 22.4. Multiple audiences

If a token has aud=["orders-api","reports-api"], policy may allow one or more targets per grant; test the exact RS target. Never take an unbounded union of scopes across all audiences if the AS contract defines finer scope/resource bindings.

## 23. Scope vs tenant/ownership: BOLA is a different vulnerability

A token with orders:read may still be unauthorized to view a specific order.

~~~json
{
  "active": true,
  "sub": "user-42",
  "tenant_id": "alpha",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Client calls GET /tenants/beta/orders/987.

### 23.1. Tests must separate three values

- **Verified tenant**: alpha from AS/RS trusted policy.
- **Requested tenant**: beta in the path, only a target.
- **Row tenant**: actual value of Order 987 from the DB.

### 23.2. Domain query with tenant filter

~~~java
if (!verifiedTenant.equals(requestedTenant)) {
    throw new AccessDeniedException("Wrong tenant");
}

Order order = repository
    .findByIdAndTenantId(orderId, verifiedTenant)
    .orElseThrow(OrderNotFoundException::new);

authorizationPolicy.requireCanRead(actor, order);
~~~

Order/Repository/actor/authorizationPolicy types are application-defined. Test wrong tenant path, wrong tenant row, and wrong owner.

### 23.3. Why is 403 insufficient_scope the wrong label?

When the token already has orders:read, the true denial comes from object/tenant policy. The API may return 403 or concealment 404; it should not suggest the Client request the same scope again and retry.

### 23.4. Do not let scope tests accidentally skip domain checks

A positive scope test passes only if the fixture has the right object owner and tenant. An HTTP test returning 200 using a mock repository that always returns arbitrary data does not prove tenant isolation.

## 24. 403 insufficient_scope must check both response and zero side effects

Common response:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope"
Cache-Control: no-store
Content-Length: 0
~~~

### 24.1. Scope suggestion is optional

You may add:

~~~http
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:cancel"
~~~

This is optional and may need to be omitted if suggesting scopes reveals a sensitive permission model.

### 24.2. Check both headers and body

If the API uses Problem Details, header/challenge/body must be consistent; avoid returning HTTP 403 with Bearer error="invalid_token" or body status 401.

### 24.3. Domain denials may omit the Bearer challenge

A 403 for wrong tenant or non-ownership is not necessarily insufficient_scope. If the default BearerTokenAccessDeniedHandler labels an authenticated OAuth2 access denial as insufficient_scope, consider typed domain denials/custom mapping or concealment 404 to avoid mislabeling.

### 24.4. Asserting HTTP 403 alone is insufficient

For POST cancel, verify:

~~~text
Response = 403
AND no order state transition
AND no outbound payment or notification side effects
AND no audit event "cancel succeeded"
~~~

The authorization guard must run **before** executing the operation, not merely block the response after side effects have occurred.

## 25. Using MockWebServer to test scope conversion from real JSON

A mock HTTP introspection server tests the request/response pipeline more realistically than a fake OpaqueTokenIntrospector.

### 25.1. Test architecture

~~~text
MockMvc HTTP Bearer TEST_ACCESS_TOKEN
  -> Spring Security Bearer filter
  -> SpringOpaqueTokenIntrospector /introspect client
  -> MockWebServer trả JSON active/scope
  -> Spring creates principal + SCOPE_ authorities
  -> HTTP authorization decision
~~~

### 25.2. Test dependency

MockWebServer usually lives in the OkHttp MockWebServer dependency matching the project-managed Java/toolchain and version. If the project uses WireMock or an AS test container, an equivalent implementation works. Never add test dependencies to production.

### 25.3. Illustrative JUnit mapping test

~~~java
import java.io.IOException;
import java.util.Set;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority
    .SimpleGrantedAuthority;
import org.springframework.security.oauth2.core
    .OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection
    .OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection
    .SpringOpaqueTokenIntrospector;

import static org.junit.jupiter.api.Assertions.*;

class SpringOpaqueScopeMappingTest {

    private MockWebServer as;

    @BeforeEach
    void startAs() throws IOException {
        as = new MockWebServer();
        as.start();
    }

    @AfterEach
    void stopAs() throws IOException {
        as.shutdown();
    }

    @Test
    void mapsActiveResponseScopesToAuthorities()
            throws Exception {

        as.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "active": true,
                  "sub": "test-user",
                  "client_id": "test-web",
                  "scope": "orders:read orders:export",
                  "aud": ["orders-api"],
                  "exp": 4102444800
                }
                """));

        OpaqueTokenIntrospector introspector =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(
                    as.url("/introspect").toString())
                .clientId("test-rs")
                .clientSecret("test-only-secret")
                .build();

        OAuth2AuthenticatedPrincipal principal =
            introspector.introspect("TEST_ONLY_OPAQUE_AT");

        assertTrue(principal.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:read")));
        assertTrue(principal.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:export")));

        assertFalse(principal.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:cancel")));

        RecordedRequest request = as.takeRequest();
        assertEquals("POST", request.getMethod());
        assertEquals("/introspect", request.getPath());

        // Never log this body: it contains the test token.
        assertTrue(request.getBody().readUtf8()
            .contains("TEST_ONLY_OPAQUE_AT"));
    }
}
~~~

### 25.4. Version notes and limitations

- This is a sample test for Spring Security versions supporting the SpringOpaqueTokenIntrospector builder with withIntrospectionUri; APIs vary by version/BOM.
- Java text blocks require a Java version supporting that syntax.
- To run, the MockWebServer/OkHttp dependency must match the project.
- exp = 4102444800 (year 2100) is just dummy data for testing scope mapping; expiration tests should use a dedicated **Clock** and strict policy rather than relying on this hardcoded date.
- The test above proves **mapping** and the HTTP call, not that the RS checks audience, tenant, expiration, or token class. Wrapper/policy tests are required.
- Local HTTP in tests does not prove production TLS server certificate validation. Maintain a separate HTTPS suite.

### 25.5. Testing Client authentication

Besides method/path, check that the AS HTTP request's Authorization header carries **test-only** credentials sent per the configured authentication method. Never paste encoded values into docs/traces or log raw headers.

### 25.6. Testing other HTTP responses

Enqueue active=false, malformed JSON, 401/403 caller auth, and timeouts. Assert no principal is accepted and unavailable vs invalid is classified properly. Never assume every exception is BadOpaqueTokenException.

## 26. Scope withdrawn or token revoked: testing caching and freshness

Caching positive introspection results typically stores the principal with AS-verified scopes. Afterward, the AS may revoke the token or withdraw the grant/scope.

### 26.1. Scope change scenario

~~~text
t=00s:
  AS introspection Token T:
     active=true, scope=orders:read orders:cancel
  RS caches positive result for 8 seconds.

t=03s:
  AS revokes Token T or changes permission policy.

t=04s:
  RS cache hit may still see orders:cancel.

t=08s:
  Cache hard TTL reached.

t=09s:
  RS must perform fresh introspection.
  If AS reports active=false or scope without cancel,
  POST cancel must be denied.
~~~

### 26.2. Testing the right revocation lag budget

Valid positive cache duration must be bounded by:

~~~text
allowed_ttl = min(
    policy_positive_ttl,
    token_exp - now - safety_margin,
    revocation_lag_budget
)
~~~

With the formula evaluated at cache insertion time and non-negative TTL handling. Test expected delays against the risk policy; do not assume revocation is observed instantaneously when a local positive cache exists.

### 26.3. Testing scope downgrade after TTL

1. Have fake AS return Token T with scope cancel.
2. Cancel request passes per fixture.
3. Have AS change T's state to read-only or active=false.
4. Before hard TTL: test per contract regarding bounded stale acceptance.
5. After hard TTL: cancel request **must be denied**, never using old cached authority.
6. AS unavailable after TTL must not extend permissions.

### 26.4. Testing no sliding expiration

If every cache hit resets the TTL for another 8 seconds, a hot token can hold old scopes indefinitely. Use a fake ticker and consecutive requests to prove entries expire at the hard deadline, not by last access.

### 26.5. Scope mapping policy version

When the application changes scope → domain permission mapping (e.g., orders:write no longer grants cancel), cached principals with old mapped authorities must be invalidated/versioned or re-mapped per request under the new policy. Test v1→v2 policy rollouts with the same token.

### 26.6. Cache key must distinguish tokens

Do not use sub/client_id as a shared key. Test two tokens of the same user with different scopes; a read-only token must never borrow permissions from a cancel token.

### 26.7. HTTP response caching differs from introspection caching

An HTTP 403 response for user A must not be reused for user B due to a wrong shared cache key. Use separate Cache-Control and response caching policies; the introspection cache stores only verified token state.

## 27. Concurrent scope tests and cache stampede

A hot service token can be sent across hundreds of concurrent requests, especially machine-to-machine. When the cache entry expires, multiple RS threads may query the AS at once.

### 27.1. Goals when testing concurrency

- Do not spawn multiple duplicate AS calls for the same key if single-flight exists.
- Do not share results between two tokens with different scopes.
- Do not grant broader authorities due to races/mutable principal state.
- Followers wait on the leader with a bounded timeout.
- AS errors never create cached positive permissions.
- Global/per-AS Bulkhead still bounds surges of unique-token misses.

### 27.2. CountDownLatch pattern

~~~java
AtomicInteger delegateCalls = new AtomicInteger();
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

OpaqueTokenIntrospector delegate = token -> {
    delegateCalls.incrementAndGet();
    entered.countDown();
    try {
        if (!release.await(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test AS timeout");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(interrupted);
    }
    return readOnlyPrincipal();
};

// Run many threads against ONE shared caching introspector.
// Let them reach the cache concurrently.
// Release the leader after other callers start.
// Check whether AS delegate calls remain <=1 per same key.
~~~

This snippet is a **pattern used in tests**, not a standalone runnable test with full imports/setup; readOnlyPrincipal and the shared cache instance are defined by the test fixture.

### 27.3. Outcomes to assert

- When 20 requests use the same Token T in one JVM and the cache uses atomic per-key loading, tests can assert **delegateCalls == 1** during a single successful miss flight.
- When 20 **distinct** tokens arrive, the loader count can exceed one; Bulkhead and rate limiting are needed.
- When the AS returns active=false or throws an exception, in-flight followers must not receive success or a default principal.
- After a timeout, in-flight state must be released.

### 27.4. Never merge tenant data

When the same client_id has two tokens belonging to Alpha/Beta, if the cache/subject key is wrong, one batch of requests may borrow tenant Alpha's principal for Beta. Stress tests must assert isolation of both **attributes and authorities**.

### 27.5. Never disable security to pass load tests

If the AS is too slow, increasing cache TTL indefinitely or falling back to ROLE_USER is wrong. Tune capacity, bounded caching, backpressure, and AS HA, still failing closed when no verified evidence remains.

## 28. Testing AS unavailable: do not mistake it for missing scope

A token may **genuinely be valid**, yet the RS cannot verify it because the AS times out. Without an unexpired verified cache entry, an authenticated principal cannot be created.

### 28.1. Distinctions

| Situation | Meaning | Handling direction |
|---|---|---|
| AS active=false | Token invalid | 401 invalid_token usually appropriate |
| AS active=true, missing required scope | Token valid, insufficient scope | 403 insufficient_scope |
| AS HTTP 401/403 for RS caller | RS introspection credential/permission error | Integration failure, fail closed |
| AS HTTP 429/500 | Dependency error/rate-limited | Fail closed, infrastructure handling |
| AS connect/read timeout | No authoritative response | Fail closed, no fake principal |
| Local Bulkhead full | No introspection capacity | Do not assume token invalid or valid |
| Verified positive cache within hard TTL | May be used per approved policy | Recheck expiration, audience/policy |

### 28.2. Anti-pattern: catching every exception and returning 403

~~~java
try {
    return delegate.introspect(token);
} catch (RuntimeException failure) {
    throw new AccessDeniedException("No scope");
}
~~~

Wrong because an AS timeout gets equated with missing scope. This misleads the Client into thinking it needs more scopes and hides the dependency outage alarm.

### 28.3. A worse bypass

~~~java
catch (Exception asError) {
    return lastVerifiedPrincipalForThisSubject();
}
~~~

An unverified token could borrow another token's principal if looked up only by subject. Never implement such a fallback.

### 28.4. Testing HTTP mapping at the right boundary

If an API wants HTTP 503 for authentication unavailable, design the mapping at the appropriate Spring Security authentication path/entry point/filter; do not assume @ControllerAdvice handles exceptions from the Bearer filter. Test with raw Authorization headers during an AS timeout and assert **no side effects**.

### 28.5. Retry policy

Do not retry invalid tokens or missing scopes. For AS 429/5xx, retries need a total deadline, attempt limit, and backoff; if a circuit breaker/bulkhead exists, verify no retry storm is created. A 403 scope error is no basis for the Client to refresh tokens indefinitely.

## 29. DPoP and mTLS: scope tests alone are insufficient for sender constraints

An opaque access token can be **sender-constrained** per RFC 9449 (DPoP) or RFC 8705 (mTLS certificate-bound token).

### 29.1. DPoP-bound token

~~~http
GET /orders/123 HTTP/1.1
Authorization: DPoP <BOUND_OPAQUE_ACCESS_TOKEN>
DPoP: <SIGNED_PROOF_JWT>
~~~

AS introspection may contain:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "cnf": {
    "jkt": "<JWK_THUMBPRINT>"
  }
}
~~~

Even with sufficient orders:read, the RS must still check signature/public JWK, htm, htu, iat, jti, ath, nonce/replay, and cnf.jkt binding per profile.

### 29.2. Negative tests

- Right scope yet missing DPoP proof → reject.
- Invalid proof signature → reject.
- Key thumbprint does not match cnf.jkt → reject.
- Proof htm/htu does not match request → reject.
- Proof ath does not match access token → reject.
- Proof jti replay → reject.
- Proof expired/outside freshness window → reject.

**Do not treat sender proof failure as OAuth insufficient_scope**, since the token's scope may be sufficient.

### 29.3. mTLS-bound token

A token with cnf.x5t#S256 metadata requires comparing the certificate hash against the request's client TLS certificate. Test that a token with the right scope yet wrong certificate is rejected.

### 29.4. Cache hits must not skip proof

A verified introspection cache may reuse token metadata within TTL, yet must verify the **current sender proof**. If a test only calls opaqueToken() to construct a fake principal, it has not verified DPoP/mTLS middleware.

### 29.5. Do not assume Spring opaque Bearer defaults implement DPoP

DPoP uses its own scheme and proofs; dedicated configuration/extensions and tests of the actual components are required rather than assuming .oauth2ResourceServer().opaqueToken() implements all of RFC 9449.

## 30. Testing privilege grants by Client and token class

Scopes also relate to **OAuth Client registration** and **grant type**.

### 30.1. Client Credentials

A service Client may be allowed orders:read, yet not necessarily orders:cancel. Test that the AS rejects or restricts requests asking for scopes outside the allowlist.

### 30.2. Delegated user token

A token from the Authorization Code + PKCE flow has effective permissions determined by user consent, membership, and Client registration. Test the same Client with two users having different grants; never share scopes by client_id.

### 30.3. Refresh tokens are not access tokens

A refresh token may relate to grants/scopes, yet must not be used to call protected Resource APIs. Test that presenting a refresh token to the RS is rejected per the AS–RS token class contract.

### 30.4. ID tokens are not API access tokens

In OIDC, an ID token verifies authentication info for the Client, not as a bearer access token for Resource APIs. Do not let an RS accept an ID token just because a claim contains similar scopes.

### 30.5. Scope downgraded by user/Client policy

A user leaving an admin group or a Client having allowed scopes reduced may still hold **already-issued tokens** until revocation/exp. Test new tokens under the new policy and old tokens under explicit revocation/freshness policy.

## 31. Testing request variations: path, method, encoding, and misconfigurations

A well-protected GET policy while other methods go unmatched can create a scope bypass.

### 31.1. HTTP method matrix

| Path | GET | POST | PATCH | DELETE |
|---|---|---|---|---|
| /orders | read/list scope | write scope | Deny or explicit policy | Deny |
| /orders/123 | read scope | Deny/explicit | write scope | delete scope |
| /orders/123/cancel | Deny if unsupported | cancel scope | Deny | Deny |
| /orders/export | export/read scopes | Deny | Deny | Deny |

This table is an illustrative policy; real APIs may differ. Every cell must have allowed and denied tests per contract.

### 31.2. Route precedence

GET /orders/export can match `/orders/**`. Place specific matchers in proper order and test that a token with only orders:read cannot export data when the endpoint also requires orders:export.

### 31.3. URL normalization

Test encoded slashes, trailing slashes, doubled slashes, casing, and path variables against the exact proxy/Tomcat/Spring matcher in use; do not assume all variations normalize identically across frameworks.

### 31.4. API Gateway rewrites

If the Gateway rewrites /api/v1/orders to /orders, test through the external route or an integration setup with identical rewrite behavior; do not test only a localhost path that differs from reality.

### 31.5. Actuator, internal endpoints, and alternative actions

Admin/export/batch routes are often sensitive; test that they do not fall into anyRequest().authenticated() or overly broad permitAll.

### 31.6. Exception routes

A controller action might have a fallback/internal path that skips calling the @PreAuthorize-annotated method. Test external entrypoints into business operations, including asynchronous/background triggers per the threat model.

## 32. Negative testing based on mutation and property-based thinking

Beyond fixed fixtures, **mutation tests** can prove the test suite catches bugs if the implementation is accidentally weakened.

### 32.1. Meaningful mutations

- Replace hasAuthority with authenticated.
- Replace exact equality with startsWith.
- Replace AND with OR.
- Remove the audience check.
- Remove the required scope from the export endpoint.
- Remove @EnableMethodSecurity.
- Remove the tenant filter from the repository.
- Cache principal by sub instead of raw-token HMAC.
- Let active=false create an authenticated principal.
- Remove the hard expiration check.
- Turn AS timeouts into a fallback principal.
- Skip sender proof when a cached token is active.

If a dangerous mutation fails to break any test, coverage is insufficient.

### 32.2. Monotonicity property at the scope predicate layer

For an AND policy over a list of required scopes, adding an **unrelated scope** must not change a deny decision to allow, unless the added scope is itself a required scope.

~~~text
required = ["orders:read", "orders:export"]
granted = ["orders:read"]
denied

granted + ["profile:read"]
still denied
~~~

### 32.3. Testing unknown scopes

Generate random scope names outside the allowlist. Unknown scopes must never auto-grant internal roles. With property-based tests, also test strings similar to required scopes to catch prefix matching.

### 32.4. Testing order invariance and duplicates

If the scope contract treats grants as a set, reordering scope tokens or duplicating scopes does not alter permission decisions. Yet malformed scope strings must still be handled per profile rather than becoming new scopes.

### 32.5. Do not look only at coverage %

High line coverage does not guarantee right endpoint authorization. Tests must cover **forbidden paths** and meaningful mutation failures, especially when implementing access control.

## 33. Case study 1: Test reports 403 yet the real cause is CSRF

### 33.1. Context

A developer wants to test that a user with only orders:read scope cannot cancel an order:

~~~java
mvc.perform(post("/orders/123/cancel")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

The test passes because of 403.

### 33.2. Problem

The application has CSRF protection enabled in Spring MVC. A POST request lacking a CSRF token can be **rejected by CsrfFilter before the scope rule**. Looking only at status 403 does not tell whether scope authorization works.

### 33.3. Fix

When the test target is scope, add a valid CSRF test token so the request reaches the authorization layer:

~~~java
mvc.perform(post("/orders/123/cancel")
    .with(csrf())
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

Then test the contrast:

~~~text
Token scope orders:read + valid CSRF
    -> cancel DENY.

Token scope orders:cancel + valid CSRF
    -> cancel scope check ALLOW; domain may still deny.

Token scope orders:cancel + missing CSRF
    -> deny by CSRF if application uses CSRF protection.
~~~

### 33.4. Also check side effects

Mock/spy the business service to ensure the read-only request never calls cancel. For a principal with cancel scope, the fixture order must be cancellable to genuinely observe the allowed path.

### 33.5. Do not disable CSRF mechanically

For a stateless Bearer API not using ambient cookie authentication, CSRF policy may differ. Yet the decision to disable CSRF must come from the threat model and browser transport, not merely to make tests pass.

### 33.6. Lesson

**A right 403 status does not prove the scope rule was enforced**. Verify the true denial source and establish valid baseline conditions for the test.

## 34. Case study 2: MockMvc opaqueToken() is green, production lacks authorities

### 34.1. Context

In a unit test, a developer writes:

~~~java
mvc.perform(get("/orders/123")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
~~~

Yet production uses an AS introspection response carrying scopes in a custom field incompatible with the mapper expected by the app; the resulting principal lacks SCOPE_orders:read.

### 34.2. Why did the test still pass?

The MockMvc opaqueToken helper **supplied SCOPE_orders:read directly in the test**, skipping the HTTP Bearer filter and AS introspection. It only proved that if the principal has the right authority, the HTTP policy can pass.

### 34.3. Production symptom

~~~text
AS issued Token T with granted read permission.
RS introspection client receives response.
Principal authorities end up empty or mis-mapped.
GET /orders/123 receives 403.
~~~

This may be a **scope mapping/configuration bug**, not an actual lack of permission at the AS.

### 34.4. Fixing the test suite

Add an AS HTTP stub returning:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

Invoke the real SpringOpaqueTokenIntrospector and assert SCOPE_orders:read is created. Then send a raw Authorization Bearer T through the SecurityFilterChain and assert the expected response.

### 34.5. Checking negative mappings

- AS scope="orders:read" must not create SCOPE_orders:cancel.
- AS scope="" must not create a default ROLE_USER if policy disallows it.
- Wrongly typed AS scope must be handled per the strict AS–RS profile.
- AS active=false must not create a principal.
- Wrong AS aud must be blocked by RS policy even if the scope string matches.

### 34.6. Lesson

**Testing authorization with a fake principal and testing the introspection contract are two separate tasks**. Both are needed to prevent production regressions.

## 35. Case study 3: Scope withdrawn yet cache still lets orders be cancelled

### 35.1. Context

The RS caches verified introspection principals for 15 seconds. The AS initially returns:

~~~json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "aud": ["orders-api"],
  "exp": 4102444800
}
~~~

After 5 seconds, the AS revokes the cancel grant or revokes the token per policy.

### 35.2. Possible behavior

If the RS still has a **positive cache entry** and the risk budget allows a 15-second revoke lag, the cached cancel scope may continue working briefly. That is a defined trade-off and should not be hidden in tests.

### 35.3. A clear security bug

If a developer implements sliding TTL where each cache hit adds 15 seconds, a hot token can keep the cancel privilege **indefinitely** after AS revocation.

### 35.4. Test design

~~~text
t0:
  AS grants cancel; verified cached principal created.
  POST cancel may pass.

t5:
  AS removes cancel/revokes T.
  Test what policy permits within hard TTL.

t15:
  Hard TTL passed; invalidate/reload required.
  AS now returns scope=orders:read or active=false.

t16:
  POST cancel MUST DENY.
  No business side effects.
~~~

### 35.5. Use fake time

Caffeine TTLs may use a monotonic ticker while token exp uses Clock, so test fixtures must control both if the implementation allows. Avoid long Thread.sleep calls that make CI flaky.

### 35.6. If the AS is experiencing an outage after hard TTL

Cached scopes must not be extended and no fallback principal may be constructed. Some requests may be rejected due to validation unavailable; tests must distinguish that from insufficient_scope.

### 35.7. Lesson

**Scope tests must verify correctness over time**. Caching can help availability, yet must never preserve revoked permissions beyond hard freshness/security budgets.

## 36. Comprehensive scope testing matrix

| Test case | Expected result |
|---|---|
| GET read, active valid token with orders:read | Pass HTTP scope, domain policy decides next |
| GET read, token with only orders:write | 403 scope denial if write does not imply read |
| GET read, token with only profile:read | 403 insufficient_scope |
| POST cancel, token with orders:cancel | Pass scope; domain still checks |
| POST cancel, token with only orders:read | 403 insufficient_scope |
| POST cancel, token with orders:cancel-other | 403, no prefix match |
| POST cancel, token with orders:Cancel | 403 per case-sensitive contract |
| POST cancel, token with ROLE_ADMIN yet no cancel scope | 403 unless explicit policy mapping |
| POST cancel, token with SCOPE_orders:* | No automatic wildcard match |
| POST cancel, token with no scopes | Deny |
| POST cancel, token with read + cancel | Pass scope |
| Export needs read AND export, token has only read | Deny |
| Export needs read AND export, token has only export | Deny |
| Export needs read AND export, token has both | Pass scope |
| Endpoint allows read OR audit, token has only audit | Pass scope |
| Endpoint allows read OR audit, token profile:read | Deny |
| Repeated scope in token | No privilege elevation |
| Different scope order yet same set | Same permission decision |
| AS empty scope string | Grant no default authority |
| AS omits scope metadata | No required scope, or profile-invalid per policy |
| AS scope JSON array violates contract | Strict fail-closed/typed mapping |
| AS scope number/null | Do not create random SCOPE_ |
| AS scope with comma separator | Do not implicitly split like space delimiter |
| Very long scope / many items | Bounded parsing, no OOM |
| Unknown scope | Do not auto-map ROLE_ADMIN |
| Token active=false despite having cancel scope | 401 invalid_token |
| Revoked token | 401 once freshness budget/invalidation takes effect |
| Token expired at now >= exp | Reject; must not pass due to scope |
| Wrong audience token despite sufficient scope | Reject as token unusable for resource |
| Refresh token containing cancel scope | Reject at Resource API |
| ID token containing scope claim | Do not use as access token |
| Request without Authorization header | 401 Bearer challenge |
| Malformed Bearer credential | invalid_request handling per RFC 6750 |
| AS HTTP 401 due to wrong RS caller secret | Integration failure, not Client 403 |
| AS HTTP 403 due to RS caller forbidden | Do not treat as end-user missing scope |
| AS HTTP 429/500 | Dependency unavailable, no principal |
| AS TLS failure | Do not accept fake metadata |
| AS timeout | Fail closed, no fake 403 scope |
| AS returns active=true yet wrong aud | RS policy rejects |
| Token right scope yet wrong tenant | Domain deny 403/404 |
| Token right tenant yet order belongs to other tenant | Tenant-filtered lookup denies |
| Token right scope/tenant yet wrong owner | Domain deny |
| Token right scope yet business state forbids cancel | Operation denied/conflict per contract |
| @PreAuthorize not enabled | Integration tests detect authorization bypass |
| Method self-invocation skips proxy | Integration/security test detects |
| GET /orders/export shadowed by `/orders/**` matcher | Test detects missing orders:export |
| PATCH/DELETE have no rule | Default deny / explicit policy |
| POST missing CSRF in CSRF-on app | Clear denial source, do not treat as scope test |
| POST with valid CSRF and missing scope | Scope guard denies |
| MockMvc opaqueToken() helper | Proves only authorization logic with fake principal |
| Raw Authorization header | Passes through Bearer filter and test introspector |
| HTTP AS stub active read | SCOPE_orders:read created from wire response |
| HTTP AS stub scope read, not cancel | Does not create SCOPE_orders:cancel |
| Same Client, two tokens different scopes | Do not share wrong principal |
| Same user, two tokens different scopes | Do not cache by sub |
| Two tenants same scope name | Do not share tenant authorization |
| Same client ID in different AS namespaces | Do not merge issuer contexts |
| Token scope canceled grant, cache within TTL | Per revocation lag budget |
| Token scope canceled grant, cache past hard TTL | Deny after fresh validation |
| AS outage, cache past hard TTL | Fail closed |
| Cache hit sender-constrained token | Still verify DPoP/mTLS proof |
| Wrong DPoP proof / jti replay | Reject sender proof |
| mTLS certificate does not match cnf | Reject |
| Concurrency same hot token | One loader per key if single-flight |
| Many distinct fake tokens | Bulkhead/rate limiter caps AS |
| 403 insufficient_scope | No controller/business state mutation |
| Domain 403/404 | Do not disclose other user/tenant objects |
| Contradictory 403 body/challenge | Test fails |
| Client auto-refreshes endlessly on 403 | Retry-loop test detects |
| Logs contain raw token/Client secret | Security test fails |
| Spring Security chain picks wrong introspector | Raw-header test detects |
| Gateway path rewrite differs from localhost | E2E routing test detects |
| CSRF/CORS/WAF 403 | Do not miscount as scope errors in telemetry |

### 36.1. Grouping suites by goal

~~~text
Unit:
  Exact-match, AND/OR, absent/malformed scopes,
  own vs other scope, role mapping and domain policy.

Spring MVC:
  MockMvc scope authorities, csrf() when applicable,
  method security, 401/403/404 error mapping.

Authentication pipeline:
  Real Bearer Authorization header, custom introspector bean,
  unknown token and AS active=false.

AS contract:
  HTTP POST introspection, granted scope parsing,
  client auth, audience/expiration/token class,
  malformed responses and timeout.

Resilience + security:
  Cache TTL/revocation, concurrent same-token requests,
  multi-AS/tenant isolation, DPoP/mTLS, AS outage.
~~~

### 36.2. Key condition for 403 tests

In missing-scope tests, create a **token meeting every other condition** (active, exp, aud, tenant, body/CSRF, object fixture). Thus the test fails if the scope guard is missing, rather than always returning 403 for another reason.

### 36.3. Check for zero side effects

For data-mutating endpoints, test that denied requests do not invoke repository save, write to DB, or emit messages/events/payments, and return no sensitive data. Security status alone is insufficient.

## 37. Checklist for building a high-quality scope test suite

### 37.1. Scope contract and AS issuance

- [ ] Table of required scopes exists for each HTTP method/route.
- [ ] AS Client registration/allowed scopes have a clear contract.
- [ ] Requested scopes distinguished from granted scopes.
- [ ] Tests verify Client requesting out-of-allowlist scopes is denied/limited.
- [ ] Client Credentials and user-delegated profiles tested separately.
- [ ] Scope in RFC 7662 responses checked for the right JSON type.
- [ ] Unknown/duplicate/empty scopes handled explicitly.
- [ ] Do not auto-grant ROLE_ADMIN from unfamiliar scope strings.
- [ ] Access token class checked; refresh/ID tokens not used at RS.

### 37.2. Authentication and Resource Server

- [ ] OpaqueTokenIntrospector configured with a trusted AS.
- [ ] RS introspection caller credentials/TLS tested.
- [ ] active=false creates no principal.
- [ ] Audience/exp checked per AS–RS contract.
- [ ] Expired/revoked tokens take the invalid-token branch, not missing scope.
- [ ] Wrong audience is never authorized.
- [ ] AS 401/403 caller errors are not wrongly relayed to the Client.
- [ ] AS outage never creates a fallback authenticated principal.
- [ ] Verified cache TTL never exceeds exp/revocation budget.
- [ ] Cached scopes never live infinitely via sliding TTL.

### 37.3. HTTP and method scope policies

- [ ] Use exact SCOPE_ matching, not prefix/substring.
- [ ] AND/OR tested across all combinations.
- [ ] Roles/permissions separated from OAuth scopes with policy mapping.
- [ ] GET/POST/PUT/PATCH/DELETE paths thoroughly tested.
- [ ] Route matcher ordering clear; export/admin not shadowed by broad rules.
- [ ] Deny-by-default for undeclared routes.
- [ ] Method security enabled when using @PreAuthorize.
- [ ] Tests call Spring-managed proxies rather than `new` service directly.
- [ ] Tenant/object authorization checked after scope.
- [ ] Denied writes cause zero business side effects.

### 37.4. MockMvc and AS integration

- [ ] Unit tests exist for exact match, missing, and near-match scopes.
- [ ] MockMvc opaqueToken helper used only for the authorization layer.
- [ ] POST tests include csrf() when CSRF is on and the target is scope.
- [ ] Dedicated tests for CSRF denial when fitting the threat model.
- [ ] Raw Authorization header tests through the filter chain.
- [ ] AS HTTP stub checks space-delimited scope conversion.
- [ ] SpringOpaqueTokenIntrospector/mapper matches version/BOM.
- [ ] Positive and negative 401 vs 403 vs 404 semantics tested.
- [ ] Duplicate/no scopes/wrong JSON types tested.
- [ ] Multi SecurityFilterChains do not pick the wrong bean or route.
- [ ] API Gateway/CORS/WAF errors tested at the right layer.

### 37.5. Cache, resilience, and observability

- [ ] Test two tokens with same subject yet different scopes.
- [ ] Test shared Client across tenants does not bleed authorities.
- [ ] Test cache key token fingerprint + trust context.
- [ ] Test policy mapping version changes/invalidation.
- [ ] Test revocation lag within and after hard TTL.
- [ ] Test AS timeout/5xx and no fallback principal.
- [ ] Test concurrent same-token introspection if single-flight exists.
- [ ] Test unique-token flooding and Bulkhead.
- [ ] Test DPoP/mTLS proof on cache hit if profile applies.
- [ ] No raw tokens/secrets in test logs, metrics, or exception bodies.
- [ ] CI runs security regression suite when changing scopes/routes.
- [ ] Runbook exists for handling 403 spikes and wrong privileges.

## 38. Exercises and self-check questions

### 38.1. Knowledge questions

1. What is scope in OAuth 2.0, and how does it differ from roles and object permissions?
2. Through which mechanism does a Resource Server verify the scopes of an opaque access token?
3. Does RFC 7662 require every introspection response to include scope?
4. Does requested scope at the token endpoint equal granted scope?
5. Which authority does Spring Security typically convert scope orders:read into?
6. Why can using startsWith for scopes cause privilege escalation?
7. If an endpoint needs read AND export, is hasAnyAuthority suitable?
8. Does scope orders:cancel-other match orders:cancel?
9. What status should an active=true token lacking cancel scope typically return?
10. What status should an active=false token carrying cancel scope return?
11. Is an AS timeout insufficient_scope?
12. What does AS introspection HTTP 403 for the RS caller mean?
13. Why can a status 403 test pass falsely when CSRF is enabled?
14. Does MockMvc opaqueToken() call the real AS?
15. What different things does a raw Authorization header test verify?
16. How does an AS HTTP stub help test scope conversion?
17. Why might the default Spring introspector not enforce custom audience policies?
18. When AS scope is missing or has the wrong JSON type, what needs testing?
19. Does the right scope permit reading another tenant's data?
20. Why must domain side effects be checked after a denied request?
21. What risk does caching by sub/client_id pose to scope tests?
22. How do scope downgrades and revocations affect cached principals?
23. Why is hard TTL more important than sliding expiration?
24. If DPoP proof is wrong yet scope is sufficient, what is the outcome?
25. What bug can route-precedence testing uncover?
26. What effect does @PreAuthorize self-invocation have?
27. How can property-based tests catch prefix-matching bugs?
28. Why does 100% line coverage not prove safe scope authorization?
29. Should a client auto-refresh tokens endlessly on receiving 403?
30. Which test proves AS caller credentials are protected?
31. May a cache hit skip sender proof validation?
32. Which token types should not be used at a Resource API?
33. Why is the expected error reason more important than status code alone?
34. If the AS still returns active=true with old scopes after a policy change, which layer needs fixing?
35. When is an AS HTTP stub test still insufficient to conclude production is secure?

### 38.2. Exercise 1 — AND/OR matrix

An endpoint GET /orders/export requires both orders:read and orders:export. An endpoint GET /orders/audit accepts orders:audit **or** orders:read.

Write at least 8 test cases covering empty scopes, read only, export only, audit only, read+export, audit+export, unknown scope, and near-match. For each case determine **HTTP scope check pass/deny**, without assuming domain authorization passes.

### 38.3. Exercise 2 — finding a false-positive test

~~~java
mvc.perform(post("/orders/123/cancel")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isForbidden());
~~~

Assume CSRF is enabled. Demonstrate how the test can pass due to CSRF rather than scope, fix the test with proper CSRF setup, add a positive control with SCOPE_orders:cancel, and verify the business service does not execute in the negative case.

### 38.4. Exercise 3 — raw-header test with AS stub

Design a mock AS for these tokens:

~~~text
T1 active=true, scope=orders:read, aud=orders-api.
T2 active=true, scope=orders:cancel, aud=orders-api.
T3 active=false.
T4 active=true, scope=orders:cancel, aud=payments-api.
T5 AS timeout.
~~~

Send raw Authorization headers through the Spring SecurityFilterChain. Assert T1 POST cancel gets 403 scope, T2 POST cancel passes scope and domain checks, T3 gets 401 invalid_token, T4 cannot be used at orders-api, and T5 fails closed creating no principal.

### 38.5. Exercise 4 — testing scope revocation

The AS initially grants Token T scope cancel; the RS caches for 6 seconds. The AS revokes cancel at t=2s.

Construct a timeline separating expected behavior before hard TTL (per policy) and after hard TTL (must re-verify freshly), testing no sliding expiration and no fallback principal if the AS is unavailable.

### 38.6. Exercise 5 — testing a multi-tenant endpoint

A token for user-42 belonging to tenant alpha has orders:read; Order 987 belongs to beta. Write MockMvc/Repository tests proving GET /tenants/beta/orders/987 returns 403 or 404 per concealment policy, leaks no data, and is never turned into a bogus missing-scope error.

**Key Takeaways:** **Testing scopes for opaque tokens must verify two different things: what privileges the AS granted and where the RS enforces them.** Unit tests verify exact match and AND/OR; MockMvc opaqueToken() tests HTTP/method authorization with a mock principal; raw Authorization headers and AS HTTP stubs confirm filter/introspection and SCOPE_ authority mapping. A token with **active=true** can still receive **403 insufficient_scope**, whereas inactive/expired/revoked tokens typically belong to **401 invalid_token** and an AS outage is **validation unavailable**. Right scope alone is still insufficient if audience, tenant, ownership, or sender proof is wrong. A solid test suite covers negative paths, time-based caching/revocation, zero side effects, and route/method security rather than asserting only status codes.

## References and Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth scopes, access tokens, Client registrations, and grants.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, scope metadata, and caller authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer scheme, invalid_token, and insufficient_scope.
- [RFC 6750 §3.1 — Error Codes](https://www.rfc-editor.org/rfc/rfc6750#section-3.1): 400/401/403 token error semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and revoking grants.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): target resource and audience restriction.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): proof of possession, replay, and sender constraint.
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client auth/mTLS token binding.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security best practices.
- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and authority mapping.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract introspect(String).
- [Spring Security — SpringOpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): implementation of remote introspection.
- [Spring Security — MockMvc OAuth2 Tests](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): opaqueToken() test helper.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): @PreAuthorize and @EnableMethodSecurity.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): unit/parameterized tests.
- [OkHttp MockWebServer](https://square.github.io/okhttp/): mock HTTP test infrastructure; API depends on version.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization (BOLA) and access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, least privilege, and object authorization.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): security testing approaches.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): do not log credentials.

**Version and scope note:** The Java/Spring Security/JUnit/OkHttp examples describe testing approaches for a modern stack and do not assert that all constructors, builders, and test annotations are identical across every Spring Boot/Spring Security version. You must check your project's BOM/Javadoc, the Resource Server's real wiring, the AS-specific introspection schema, the HTTP error contract, and domain permission policies. This Knowledge article was written in **STEP 4**; specialist Content QA/refactoring belongs to STEP 6 and is outside Worker scope.
