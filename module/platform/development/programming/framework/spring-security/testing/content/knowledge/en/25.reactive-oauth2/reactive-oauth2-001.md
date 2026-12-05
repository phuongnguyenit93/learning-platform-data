# mockJwt for Testing Authorization with a Mock JWT

A WebFlux endpoint requires the `SCOPE_reports:read` scope. You want to verify that users with the scope can read reports, while users missing the scope receive `403 Forbidden`. To focus on authorization, you can use `mockJwt()` from `spring-security-test` to supply a mock `JwtAuthenticationToken` to a `WebTestClient` request.

`mockJwt()` simulates a JWT and its authorities in the security context of a Reactive request. It is very useful when testing authorization rules, controllers, services, and method security. However, this mock does not verify the JWT signature, issuer, audience, token expiration, or the `Authorization: Bearer` header parsing of a live running server. This lesson clarifies that boundary and shows how to write both allowed and denied test cases.

This lesson belongs to the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications; the content here focuses on mock JWTs in WebFlux, `WebTestClient`, `ReactiveSecurityContextHolder`, and scope/authority-based authorization decisions.

## 1. What Is mockJwt()?

`mockJwt()` is a request configurer in `SecurityMockServerConfigurers` under the package:

~~~java
org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers
~~~

It is used with `WebTestClient` to supply a mock JWT and corresponding authentication to a request. Once applied, request-handling code can receive a `JwtAuthenticationToken` in the Reactive Security Context.

Basic usage:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

webTestClient
        .mutateWith(mockJwt())
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

The snippet above assumes the `/api/reports` endpoint allows the default mock JWT. In real tests, you should configure claims and authorities explicitly so the test case clearly expresses the policy required by the endpoint.

Key points to remember:

- `mockJwt()` supplies a mock JWT for **a single request** configured via `mutateWith(...)`.
- It creates an authentication context for the test request; it does not log in to an Authorization Server.
- It does not require a real JWT signed with a private key to create the mock authentication.
- It does not by itself prove that the application's `JwtDecoder` or validators work properly.
- Each test can supply a JWT with different subject, claims, and authorities.

`mockJwt()` is meant for an **OAuth2 Resource Server using JWT**. If your application tests OAuth2 Client Login or OIDC Login, use the configurer suited to that login model; a Resource Server JWT mock does not replace the OAuth2/OIDC login flow.

Do not confuse this Reactive configurer with MockMvc's `jwt()` request post-processor:

| Environment | JWT Test API | How to Attach to Request |
| --- | --- | --- |
| Servlet + MockMvc | `SecurityMockMvcRequestPostProcessors.jwt()` | `mockMvc.perform(get(...).with(jwt()))` |
| Reactive + WebTestClient | `SecurityMockServerConfigurers.mockJwt()` | `webTestClient.mutateWith(mockJwt()).get()...` |

Both can create mock JWT authentication for testing authorization. They belong to two different test API suites and do not replace decoders/validators when real token verification is needed.

## 2. Setting Up WebTestClient Integrated with Spring Security

For `mockJwt()` to work, `WebTestClient` needs to be integrated with Spring Security WebFlux. A common approach is binding the client to `ApplicationContext` and applying `springSecurity()`:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers;
import org.springframework.test.web.reactive.server.WebTestClient;

abstract class ReactiveSecurityTestBase {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient webTestClient;

    @BeforeEach
    void setUpWebTestClient() {
        webTestClient = WebTestClient
                .bindToApplicationContext(applicationContext)
                .apply(SecurityMockServerConfigurers.springSecurity())
                .configureClient()
                .build();
    }
}
~~~

This is the setup pattern for tests that have a Spring WebFlux application context. In a Spring Boot project, you can use `@SpringBootTest` or `@WebFluxTest` with appropriate test configuration; if using a slice test, make sure to import the required controller and security configuration.

Example of a Reactive Resource Server configuration protecting an endpoint by scope:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;

@Configuration
@EnableWebFluxSecurity
class ReactiveResourceServerConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/api/reports")
                            .hasAuthority("SCOPE_reports:read")
                        .anyExchange().authenticated()
                )
                .oauth2ResourceServer(oauth2 -> oauth2.jwt(
                        jwt -> { }
                ))
                .build();
    }
}
~~~

The configuration above assumes the application already has a suitable `ReactiveJwtDecoder` configuration, for example from an issuer URI, a JWK Set URI, or a decoder bean provided by the application. In tests using `mockJwt()`, the request configurer supplies the mock authentication; the server does not need to decode a real bearer token for that request. When testing real JWT authentication, you must send a request with a bearer token through the decoder.

In the following examples, it is assumed that `WebTestClient` has been built as shown above and the security filter chain is enabled.

## 3. Creating a JWT with Custom Subject and Claims

You can customize the JWT using the `jwt(...)` method, which accepts a builder consumer:

~~~java
webTestClient
        .mutateWith(mockJwt().jwt(jwt -> jwt
                .subject("lan")
                .claim("scope", "reports:read")
                .claim("tenant", "north")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

Commonly used claims in tests:

| Claim | Testing Purpose |
| --- | --- |
| `sub` | Subject of the token, commonly used as the principal name |
| `scope` | OAuth2 scope, typically mapped to an authority with the `SCOPE_` prefix |
| `scp` | Another scope claim format that converters may support depending on configuration |
| `iss` | Issuer, useful when testing claim-reading logic; the mock does not verify the issuer itself |
| `aud` | Audience, useful when testing claim-reading logic; the mock does not verify the audience itself |
| `tenant` | Custom claim for the application's tenant |
| `roles` | Custom role claim, requiring a custom converter or mapping if it needs to become an authority |

When using `mockJwt().jwt(...)`, you are configuring the mock JWT payload. Having an `iss` or `aud` claim in the mock does not prove that the validator checked them. This test primarily verifies whether downstream components after authentication handle the principal/claims as expected.

For scopes, the default Resource Server converter typically reads `scope` or `scp` and produces authorities with the `SCOPE_` prefix. For example, `scope = "reports:read reports:export"` can map to `SCOPE_reports:read` and `SCOPE_reports:export`. If the application configures a custom converter, verify the mapping against the actual configuration and use the corresponding authorities in your tests.

## 4. How Is Scope Mapped to GrantedAuthority?

A JWT Resource Server does not directly compare claim strings against authorization rules. After authentication, the JWT is converted into an authentication object containing a list of `GrantedAuthority`. With the default converter, scopes usually carry the `SCOPE_` prefix.

For example:

~~~json
{
  "sub": "lan",
  "scope": "reports:read reports:export"
}
~~~

Expected authorities:

~~~text
SCOPE_reports:read
SCOPE_reports:export
~~~

Therefore, the following rule:

~~~java
.hasAuthority("SCOPE_reports:read")
~~~

differs from:

~~~java
.hasAuthority("reports:read")
~~~

If the application uses `hasAuthority("reports:read")`, it must configure a converter to produce authorities without the `SCOPE_` prefix or use a different mapping. Do not confuse the scope claim with the mapped authority.

You can write assertions in a controller or service to observe the authority:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<Authentication> authentication =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication);
~~~

In Reactive code, the proper return type is `Mono<Authentication>` because `ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`. The publisher must be composed into the pipeline; do not read `SecurityContextHolder.getContext()` the Servlet way from an arbitrary thread and assume it holds the Reactor context.

## 5. Testing the Endpoint: Valid Scope Is Allowed

Suppose the `GET /api/reports` endpoint requires `SCOPE_reports:read`. Test with a JWT that has this scope:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

@SpringBootTest
class ReportResourceServerTest extends ReactiveSecurityTestBase {

    @Test
    void readerScopeCanAccessReports() {
        webTestClient
                .mutateWith(mockJwt().jwt(jwt -> jwt
                        .subject("lan")
                        .claim("scope", "reports:read")))
                .get()
                .uri("/api/reports")
                .exchange()
                .expectStatus().isOk();
    }
}
~~~

This is a structural example; how `WebTestClient` is injected depends on how the project configures Boot/WebFlux tests. If the client is not yet integrated with the security configurer, build it using `bindToApplicationContext(...).apply(springSecurity())` as shown in the previous section.

This test proves authorization for a request with an authority mapped from the scope. It does not prove that the JWT has a valid signature or that the bearer header was decoded.

## 6. Testing the Endpoint: Missing Scope Is Denied

Use a JWT that is still valid as a mock, but lacks the scope required by the endpoint:

~~~java
@Test
void tokenWithoutReadScopeIsForbidden() {
    webTestClient
            .mutateWith(mockJwt().jwt(jwt -> jwt
                    .subject("mai")
                    .claim("scope", "reports:export")))
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
}
~~~

In this test, the request already has mock authentication. It is denied because its authority does not satisfy `hasAuthority("SCOPE_reports:read")`. With authorization rules in WebFlux, an authenticated request lacking permission typically returns `403 Forbidden`.

Distinguish this from a request with no JWT:

~~~java
@Test
void requestWithoutJwtIsUnauthorized() {
    webTestClient
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isUnauthorized();
}
~~~

Expecting `401` assumes the application configures Resource Server bearer authentication and the corresponding entry point. With other configurations, the response may differ. These two tests have distinct meanings:

| Request | Authentication | Authorization | Typical Result |
| --- | --- | --- | --- |
| Without `mockJwt()` | No JWT authentication | Cannot satisfy rule requiring login | `401` |
| Mock JWT with `reports:export` | Authenticated | Missing `SCOPE_reports:read` | `403` |
| Mock JWT with `reports:read` | Authenticated | Has required scope | `200` |

## 7. Supplying Authorities Directly

When the goal is to test downstream authorization, you can supply authorities directly instead of testing claim-to-authority mapping:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

webTestClient
        .mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports:read"),
                new SimpleGrantedAuthority("SCOPE_reports:export")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

This approach is useful when you want to isolate authorization rules from the logic that converts claims into authorities. However, it has one limitation: the test does not prove that the application's converter maps `scope`/`scp`/custom claims properly.

You should maintain two separate test groups if mapping is an important part of the application:

1. **Authorization tests:** supply authorities directly to verify that the endpoint/service allows or denies access.
2. **Converter/integration tests:** use JWT claims and verify that the converter produces the expected authorities; if the decoder also needs testing, send a token through the real authentication mechanism.

Do not supply authorities directly and conclude that production JWT scope claims are mapped properly.

## 8. Testing Custom Claims and Tenant

An application may use custom claims such as `tenant`, `department`, or `account_id`. You can include them in the mock JWT:

~~~java
webTestClient
        .mutateWith(mockJwt().jwt(jwt -> jwt
                .subject("lan")
                .claim("scope", "reports:read")
                .claim("tenant", "north")
                .claim("department", "finance")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

If a controller reads claims via `@AuthenticationPrincipal Jwt jwt`, it can return the subject/tenant for verification:

~~~java
@GetMapping("/api/whoami")
Mono<Map<String, String>> whoami(@AuthenticationPrincipal Jwt jwt) {
    return Mono.just(Map.of(
            "subject", jwt.getSubject(),
            "tenant", jwt.getClaimAsString("tenant")));
}
~~~

Test:

~~~java
webTestClient
        .mutateWith(mockJwt().jwt(jwt -> jwt
                .subject("lan")
                .claim("tenant", "north")))
        .get()
        .uri("/api/whoami")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.subject").isEqualTo("lan")
        .jsonPath("$.tenant").isEqualTo("north");
~~~

This tests reading claims from the mocked JWT principal. It does not test whether the token validator accepts that issuer or tenant. If tenant is a security boundary, write dedicated tests for the tenant-checking policy, covering both matching and mismatched tenants.

Method security example:

~~~java
@PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId)")
public Mono<List<Report>> readTenantReports(String tenantId) {
    return reportRepository.findByTenantId(tenantId).collectList();
}
~~~

When testing this method, create a mock JWT with the appropriate tenant claim and authorities, then verify that the policy allows the matching tenant and denies other tenants. Ensure `@EnableReactiveMethodSecurity` is enabled in the configuration. If the policy reads the principal/claims from authentication, `mockJwt` can help test the authorization branches without signing real tokens.

## 9. Testing Reactive Method Security

In WebFlux, the security context is propagated via Reactor Context. When a request using `mockJwt()` passes through the WebFlux security chain, the authentication can be read by reactive method security within the same pipeline.

Service example:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import reactor.core.publisher.Mono;

@Service
class ReportService {

    @PreAuthorize("hasAuthority('SCOPE_reports:read')")
    public Mono<String> readReport() {
        return Mono.just("report-content");
    }
}
~~~

Configuration enabling method security:

~~~java
@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
~~~

Test via an endpoint that calls the service:

~~~java
@Test
void jwtScopeAuthorizesReactiveService() {
    webTestClient
            .mutateWith(mockJwt().jwt(jwt -> jwt
                    .subject("lan")
                    .claim("scope", "reports:read")))
            .get()
            .uri("/api/reports/service")
            .exchange()
            .expectStatus().isOk();
}

@Test
void missingScopeCannotInvokeReactiveService() {
    webTestClient
            .mutateWith(mockJwt().jwt(jwt -> jwt
                    .subject("mai")
                    .claim("scope", "reports:export")))
            .get()
            .uri("/api/reports/service")
            .exchange()
            .expectStatus().isForbidden();
}
~~~

The tests require an endpoint that actually calls `ReportService.readReport()`. `@EnableReactiveMethodSecurity` enables checks at the method layer; `mockJwt()` provides the authentication for method security to evaluate. If you only test route authorization, method security is not automatically enabled just by having a `SecurityWebFilterChain`.

## 10. Using mockJwt with a Custom Authority Converter

A Resource Server can configure a converter to transform custom claims into authorities. For example, an application uses a `permissions` claim instead of `scope`:

~~~json
{
  "sub": "lan",
  "permissions": ["report:read", "report:export"]
}
~~~

The application's converter might map those values to `REPORT_READ` and `REPORT_EXPORT`. In tests that aim to check downstream rules, supply the authorities directly:

~~~java
webTestClient
        .mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("REPORT_READ")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

This is an authorization test after authentication already holds the authority. It does not test the custom converter reading `permissions`. To test the converter, invoke the converter directly with a `Jwt` containing the corresponding claims, or run a request through the real decoder/authentication converter and verify the generated authorities.

A unit test for the converter can construct a Jwt using its builder:

~~~java
import java.util.List;
import org.springframework.security.oauth2.jwt.Jwt;

Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "none")
        .subject("lan")
        .claim("permissions", List.of("report:read", "report:export"))
        .build();
~~~

Then invoke the converter and assert the list of `GrantedAuthority`. If the converter returns `Mono<AbstractAuthenticationToken>` or a reactive converter variant, use Reactor Test to subscribe and verify the result. Testing the converter separately helps pinpoint whether a bug lies in claim mapping or in the authorization rule.

## 11. Setting Up WebTestClient in Different Test Styles

### Binding to ApplicationContext

This is the appropriate approach for tests needing mock server configurers such as `mockJwt()`:

~~~java
webTestClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
~~~

Requests are dispatched within the test application context and pass through the configured WebFlux filter chain. `mockJwt()` can attach mock authentication to the request.

### Binding to a Controller

`bindToController(...)` is suitable for isolated controller tests, but if the controller depends on the security filter chain or method security, full WebFlux security configuration is needed. Without the security infrastructure, the test might call the controller directly without checking authorization.

### Binding to a Live Server

`bindToServer()` connects over HTTP via sockets. When you want to test a real bearer token, send the header:

~~~java
webTestClient.get()
        .uri("/api/reports")
        .headers(headers -> headers.setBearerAuth(signedAccessToken))
        .exchange()
        .expectStatus().isOk();
~~~

This is a different testing path from `mockJwt()`. The token must be signed/issued according to the configuration trusted by `ReactiveJwtDecoder`. `mockJwt()` does not cross network boundaries on its own and does not replace the bearer header of a client talking to a running server.

## 12. What mockJwt Does Not Test

`mockJwt()` focuses on authorization and request handling after mock JWT authentication is already present. It does not replace JWT authentication tests.

| Requirement to Verify | Is `mockJwt()` Suitable? | Appropriate Testing Approach |
| --- | --- | --- |
| Rules requiring scopes/authorities | Yes | Supply claims or authorities via `mockJwt()` |
| Controller reading `sub`/custom claims | Yes | Create a mock JWT with the desired claims |
| Authority-based method security | Yes | Send a mock request to the protected method |
| Real converter transforming `scope` claim into `SCOPE_...` | Should not rely solely on mock | Test the converter or real authentication flow |
| Parsing `Authorization: Bearer` header | No | Send bearer header through filter chain/server |
| Verifying JWT signature | No | Use a token signed with a test key and a decoder |
| Checking issuer/audience | No | Test validator/decoder with valid and invalid claims |
| Checking `exp`/`nbf` | No | Test JWT validation with appropriate clock and tokens |
| Connecting to real JWK Set/issuer | No | Integration test with a test issuer/JWK endpoint |
| Testing OAuth2 Authorization Code/OIDC login | No | Use OAuth2/OIDC login test support or a test provider |

A mock JWT containing `iss = "https://issuer.example"` does not prove the application called issuer discovery or validated the issuer. Likewise, an `exp` claim in the mock does not prove the validator rejects expired tokens. Write tests at the exact layer you need to verify.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `mockJwt()` is not applied | `WebTestClient` is not integrated with Spring Security | Bind to ApplicationContext and apply `springSecurity()` |
| Test returns `401` despite `mockJwt()` | Request does not go through the intended test configurer/filter chain, or test uses a live server client | Check how the client is bound; a live server requires a real bearer header |
| Test returns `403` despite mock JWT | Scope/authority does not match the rule | Assert actual authorities; use the proper `SCOPE_` prefix |
| `scope` claim has a value but does not produce expected authority | Custom converter or non-default claim format | Test the converter separately; supply authorities directly to isolate authorization |
| Used `roles("READER")` when rule needs scope | Role and scope are different authorities | Use `SCOPE_reports:read` or configure an appropriate mapping |
| Mock JWT tests pass but production tokens are rejected | Mock bypasses decoder/validator | Test real signed tokens via bearer authentication |
| `@PreAuthorize` does not deny | Reactive method security is not enabled or endpoint does not call the protected method | Enable `@EnableReactiveMethodSecurity` and verify the call path |
| Reading context with `SecurityContextHolder` returns null | Reactive context does not rely on ThreadLocal by default | Use `ReactiveSecurityContextHolder` inside the pipeline |
| POST test receives `403` | CSRF is enabled and the request lacks a token | Use reactive CSRF test configurer for valid cases; keep a missing-token case |

## 14. Hands-On Exercise

Create a WebFlux Resource Server with a `GET /api/reports` endpoint requiring the `SCOPE_reports:read` authority. Complete the following tasks:

1. Build `WebTestClient` using `bindToApplicationContext(...)` and `springSecurity()`.
2. Use `mockJwt()` with subject `lan` and claim `scope = "reports:read"`; verify the endpoint is allowed.
3. Use a mock JWT with scope `reports:export`; verify the request is denied with `403`.
4. Send a request without a mock JWT; verify the entry point returns `401` per configuration.
5. Supply authorities directly with `mockJwt().authorities(...)` and compare it with letting the converter map from claims.
6. Create a `tenant` claim, read the claim via `@AuthenticationPrincipal Jwt`, and test a tenant policy.
7. Enable `@EnableReactiveMethodSecurity`, protect a service with `@PreAuthorize`, and test both allowed and denied cases.
8. Write a separate test for a custom JWT authorities converter if the application uses a `permissions` claim.
9. Create a token signed with a test key, send `Authorization: Bearer` to a test server, and verify the decoder/issuer/audience/expiry. Compare the result with `mockJwt()`.
10. Write a POST case with valid CSRF and a case missing CSRF if the endpoint has CSRF protection enabled.

After completing the tasks, make sure you can explain: **where mockJwt creates the authentication, how scopes are converted into authorities, which rule decides whether a request is allowed, and which parts still require a real token to verify.**

## References

- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html)
- [Spring Security API — Jwt](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/jwt/Jwt.html)
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/index.html)
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
