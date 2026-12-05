# Customizing Claims and Authorities in mockJwt

A JWT can contain multiple claims: `sub`, `scope`, `aud`, `tenant`, `permissions`, or `roles`. When testing a WebFlux endpoint, you need to verify that the principal reads the right claims, authorities reflect the required permissions, and the policy allows or denies the right cases. `mockJwt()` lets you construct a mock JWT to test these behaviors without issuing a real token for every test.

This lesson belongs to the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module. The module guides verifying authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The content focuses on customizing claims with `mockJwt().jwt(...)`, supplying authorities directly, testing custom principals/claims, and verifying converters that map claims into authorities. You will also distinguish authorization tests using mock JWTs from real token verification tests through `ReactiveJwtDecoder`.

## 1. Claims and Authorities Serve Different Roles

A JWT is a set of claims packaged inside a token. Claims describe the subject or attributes of the token; authorities are the permissions Spring Security uses when evaluating authorization.

Example payload:

~~~json
{
  "sub": "lan",
  "preferred_username": "lan.nguyen",
  "scope": "reports:read reports:export",
  "tenant": "north",
  "permissions": ["report:approve", "report:archive"]
}
~~~

Common claims:

| Claim | Meaning | Typical Usage |
| --- | --- | --- |
| `sub` | Subject, identifier of the token principal | Default principal name |
| `preferred_username` | Friendly username provided by the issuer | Principal name if converter is configured |
| `scope` | OAuth2 scopes, typically a space-delimited string | Default converter creates `SCOPE_...` authorities |
| `scp` | Alternate scope claim format that default converters may support | Scope mapping depending on version/configuration |
| `roles` | Roles defined by the issuer or issuing system | Requires mapping to become authorities |
| `permissions` | Fine-grained application permissions | Typically requires a custom converter |
| `tenant` | Tenant or organization of the subject | Used in policies checking data scope |
| `aud` | Audience the token is intended for | Validator verifies real tokens; code can read the claim |
| `iss` | Issuer that issued the token | Validator verifies the issuer of real tokens |

For example, `scope = "reports:read"` does not mean the JWT already contains an authority named `SCOPE_reports:read`. The Resource Server transforms claims into `GrantedAuthority` instances through a converter. With the default converter, scopes are typically prefixed with `SCOPE_`.

Authorization rules usually check authorities:

~~~java
.authorizeExchange(exchanges -> exchanges
        .pathMatchers("/api/reports")
            .hasAuthority("SCOPE_reports:read")
        .anyExchange().authenticated()
)
~~~

Therefore, when writing tests, be clear about whether you are testing **claims present in the JWT**, **authorities generated from claims**, or **authorization decisions based on authorities**. These are three related layers, not the same thing.

## 2. Customizing Claims with mockJwt().jwt(...)

`mockJwt()` is a `WebTestClient` configurer in the package:

~~~java
org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers
~~~

Use `.jwt(...)` to customize the mock JWT via a builder:

~~~java
webTestClient
        .mutateWith(mockJwt().jwt(jwt -> jwt
                .subject("lan")
                .claim("preferred_username", "lan.nguyen")
                .claim("tenant", "north")
                .claim("scope", "reports:read reports:export")
                .claim("permissions", List.of("report:approve", "report:archive"))))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

Required imports for the snippet above:

~~~java
import java.util.List;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
~~~

`jwt(...)` accepts a `Jwt.Builder` consumer. You can set the subject, headers, and custom claims. Claim data types should reflect the structure the real application receives from its issuer:

The builder created by `mockJwt()` pre-populates some defaults for the `alg` header and the `sub` and `scope` claims. If a test needs to assert an exact list of authorities, override `scope` or supply authorities explicitly so you do not accidentally depend on those default values.

- Strings for `tenant`, `preferred_username`, or an identifier claim.
- A list of strings for array-shaped `permissions`.
- A space-delimited string for `scope` following common OAuth2 conventions.
- A list of strings for `aud` if simulating an array-valued audience.
- Numbers or instants for numeric claims such as `iat`, `exp`, `nbf` if application code reads them.

Custom claims only matter when application code actually reads them or a converter/policy uses them. Adding `tenant` to a mock JWT does not automatically create a tenant context or enforce tenant isolation.

## 3. Using Claims to Test the Principal and Controller Data

With a Reactive Resource Server, the principal is typically a `Jwt`. Controllers can receive the JWT via `@AuthenticationPrincipal`:

~~~java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

import java.util.Map;

@RestController
class IdentityController {

    @GetMapping("/api/whoami")
    Mono<Map<String, String>> whoami(@AuthenticationPrincipal Jwt jwt) {
        return Mono.just(Map.of(
                "subject", jwt.getSubject(),
                "username", jwt.getClaimAsString("preferred_username"),
                "tenant", jwt.getClaimAsString("tenant")));
    }
}
~~~

A test can supply claims and verify the response:

~~~java
@Test
void controllerReadsCustomClaims() {
    webTestClient
            .mutateWith(mockJwt().jwt(jwt -> jwt
                    .subject("user-42")
                    .claim("preferred_username", "lan.nguyen")
                    .claim("tenant", "north")))
            .get()
            .uri("/api/whoami")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.subject").isEqualTo("user-42")
            .jsonPath("$.username").isEqualTo("lan.nguyen")
            .jsonPath("$.tenant").isEqualTo("north");
}
~~~

This test verifies that the controller reads claims from the mock JWT principal. It does not prove that `JwtDecoder` verified the signature, issuer, or audience. If the `tenant` claim governs data access, add matching-tenant and mismatched-tenant test cases at the policy/service layer rather than checking only the JSON response.

## 4. Default Authorities from Scope

The default Resource Server setup typically uses `JwtGrantedAuthoritiesConverter` to convert `scope` or `scp` into authorities. Each scope receives the `SCOPE_` prefix.

Mock JWT:

~~~java
webTestClient
        .mutateWith(mockJwt().jwt(jwt -> jwt
                .subject("lan")
                .claim("scope", "reports:read reports:export")))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

Expected authorities under default mapping:

~~~text
SCOPE_reports:read
SCOPE_reports:export
~~~

Corresponding rule:

~~~java
.hasAuthority("SCOPE_reports:read")
~~~

If the application checks `hasAuthority("reports:read")`, the rule will not match the default prefixed authority. You can change the prefix or use a custom converter, but make sure application configuration and tests align.

You can write assertions in the reactive pipeline to inspect authorities:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContext;
import reactor.core.publisher.Mono;

Mono<Authentication> authentication =
        ReactiveSecurityContextHolder.getContext()
                .map(SecurityContext::getAuthentication);
~~~

The type is `Mono<Authentication>` because `ReactiveSecurityContextHolder.getContext()` returns `Mono<SecurityContext>`. The publisher must be composed into the pipeline; do not read `SecurityContextHolder` using the Servlet ThreadLocal model to infer a Reactive context.

## 5. Supplying Authorities Directly in mockJwt

When you want to test authorization without depending on the claim converter, you can supply authorities directly to the mock JWT:

~~~java
import java.util.List;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

webTestClient
        .mutateWith(mockJwt()
                .jwt(jwt -> jwt
                        .subject("lan")
                        .claim("permissions", List.of("report:read")))
                .authorities(List.of(
                        new SimpleGrantedAuthority("PERM_report:read"))))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

In this example, the `permissions` claim is added to the JWT so the test can inspect claim data, while the `PERM_report:read` authority is granted directly to the authentication. The authorization rule must require that exact authority, for example:

~~~java
.hasAuthority("PERM_report:read")
~~~

Supplying authorities directly isolates authorization tests. It does not prove that the production converter reads the `permissions` claim and produces `PERM_report:read`. If claim mapping is an application requirement, test the converter separately or run a request through the real JWT authentication flow.

You can use this approach to test a permission matrix:

~~~java
@Test
void readPermissionIsAllowed() {
    webTestClient.mutateWith(mockJwt().authorities(List.of(
                    new SimpleGrantedAuthority("PERM_report:read"))))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
}

@Test
void exportOnlyPermissionCannotRead() {
    webTestClient.mutateWith(mockJwt().authorities(List.of(
                    new SimpleGrantedAuthority("PERM_report:export"))))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
}
~~~

Both tests above assume the route requires `PERM_report:read` and the mock JWT creates authentication for the request. An authenticated request lacking the required authority will typically receive `403 Forbidden`.

### Deriving Authorities from the Mock JWT Itself

Besides a fixed list of authorities, `JwtMutator` also has an overload accepting `Converter<Jwt, Collection<GrantedAuthority>>`. This overload receives the JWT built by `.jwt(...)` and computes authorities from that JWT's claims:

~~~java
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

webTestClient
        .mutateWith(mockJwt()
                .jwt(jwt -> jwt
                        .subject("lan")
                        .claim("permissions", List.of("report:read")))
                .authorities(jwt -> jwt.getClaimAsStringList("permissions")
                        .stream()
                        .map(permission -> (GrantedAuthority)
                                new SimpleGrantedAuthority("PERM_" + permission))
                        .collect(Collectors.toList())))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
~~~

This is a converter passed specifically to the **test configurer**. It is useful when you want to demonstrate how a given mock JWT is turned into authorities in a test request. However, it does not invoke the `ReactiveJwtAuthenticationConverter` configured in the application's `SecurityWebFilterChain`. To verify the production converter, test the converter bean separately or send a bearer token through the real decoder/filter chain.

The three ways to supply authorities in `JwtMutator` serve different goals:

| Configuration Method | Purpose |
| --- | --- |
| `.authorities(Collection<GrantedAuthority>)` | Attaches a fixed collection of authorities to the mock authentication |
| `.authorities(GrantedAuthority...)` | Varargs form for passing a fixed list |
| `.authorities(Converter<Jwt, Collection<GrantedAuthority>>)` | Computes authorities from the mock JWT, e.g., reading the `permissions` claim |

## 6. Customizing the Converter for the permissions Claim

Many issuers emit application claims such as:

~~~json
{
  "sub": "lan",
  "permissions": ["report:read", "report:export"],
  "tenant": "north"
}
~~~

You can configure a Reactive JWT authentication converter to turn each permission into an authority prefixed with `PERM_`. For example:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.ReactiveJwtAuthenticationConverter;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import reactor.core.publisher.Flux;

@Configuration
class ReactiveJwtClaimsConfig {

    @Bean
    ReactiveJwtAuthenticationConverter jwtAuthenticationConverter() {
        ReactiveJwtAuthenticationConverter converter =
                new ReactiveJwtAuthenticationConverter();

        converter.setJwtGrantedAuthoritiesConverter(jwt -> {
            List<String> permissions =
                    jwt.getClaimAsStringList("permissions");

            if (permissions == null) {
                return Flux.empty();
            }

            return Flux.fromIterable(permissions)
                    .map(permission ->
                            (GrantedAuthority) new SimpleGrantedAuthority(
                                    "PERM_" + permission));
        });

        converter.setPrincipalClaimName("preferred_username");
        return converter;
    }

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http,
            ReactiveJwtAuthenticationConverter jwtAuthenticationConverter) {

        return http
                .authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/api/reports")
                            .hasAuthority("PERM_report:read")
                        .anyExchange().authenticated())
                .oauth2ResourceServer(oauth2 -> oauth2
                        .jwt(jwt -> jwt.jwtAuthenticationConverter(
                                jwtAuthenticationConverter)))
                .build();
    }
}
~~~

The converter here performs two tasks:

1. Reads the `permissions` claim list and creates `GrantedAuthority` objects prefixed with `PERM_`.
2. Uses the `preferred_username` claim as the principal name instead of the default `sub`.

If the application needs to keep both default scopes and custom permissions, the converter must combine both authority sources. The example snippet maps only `permissions` to keep the mechanism clear. In real projects, avoid accidentally dropping scope authorities that other policies rely on.

## 7. Testing the Converter in Isolation

`mockJwt()` builds authentication for a test request; it is not evidence that the converter configured in `SecurityWebFilterChain` was invoked. Therefore, test the converter with a dedicated test.

Example of calling the converter directly:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.ReactiveJwtAuthenticationConverter;
import org.springframework.security.core.Authentication;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

class ReactiveJwtAuthenticationConverterTest {

    private final ReactiveJwtAuthenticationConverter converter =
            new ReactiveJwtClaimsConfig().jwtAuthenticationConverter();

    @Test
    void mapsPermissionsAndPrincipalClaim() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("preferred_username", "lan.nguyen")
                .claim("permissions", List.of(
                        "report:read", "report:export"))
                .build();

        StepVerifier.create(converter.convert(jwt))
                .assertNext(authentication -> {
                    assertThat(authentication.getName())
                            .isEqualTo("lan.nguyen");
                    assertThat(authentication.getAuthorities())
                            .extracting("authority")
                            .containsExactlyInAnyOrder(
                                    "PERM_report:read",
                                    "PERM_report:export");
                })
                .verifyComplete();
    }
}
~~~

This test verifies that the converter produces the right principal name and authorities from claims. The JWT is constructed directly via the builder, not signed or decoded. This is a mapping unit test, not a JWT signature test.

In real tests, inject the converter bean rather than calling the configuration constructor manually if the config class has other dependencies. You can extract the converter into a standalone bean for easy unit testing.

## 8. Testing Allowed/Denied with Custom Claims

Suppose the endpoint requires `PERM_report:read` and the production converter reads the `permissions` claim. Use `mockJwt()` with direct authorities to test the policy:

~~~java
@Test
void userWithReadPermissionCanAccess() {
    webTestClient
            .mutateWith(mockJwt()
                    .jwt(jwt -> jwt
                            .subject("lan")
                            .claim("permissions", List.of("report:read"))
                            .claim("tenant", "north"))
                    .authorities(List.of(
                            new SimpleGrantedAuthority("PERM_report:read"))))
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
}

@Test
void userWithoutReadPermissionIsForbidden() {
    webTestClient
            .mutateWith(mockJwt()
                    .jwt(jwt -> jwt
                            .subject("mai")
                            .claim("permissions", List.of("report:export"))
                            .claim("tenant", "north"))
                    .authorities(List.of(
                            new SimpleGrantedAuthority("PERM_report:export"))))
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
}
~~~

The two tests above verify authorization once authentication is supplied. If you want to verify production mapping, add converter tests or integration tests sending a real bearer token. Do not infer that because `mockJwt().authorities(...)` passes, the claim converter works.

A helpful test matrix:

| Mock JWT | Supplied Authority | Rule | Result |
| --- | --- | --- | --- |
| Has `permissions = [report:read]` | `PERM_report:read` | `hasAuthority("PERM_report:read")` | Allowed |
| Has `permissions = [report:export]` | `PERM_report:export` | `hasAuthority("PERM_report:read")` | Denied |
| Has `tenant = north` | Valid authority | Policy requires tenant `south` | Denied if policy checks tenant |
| No mock JWT | No JWT authentication | Route requires authentication | Typically `401` |
| Mock JWT with direct authority but missing claim | Has authority | Rule checks only authority | May be allowed; this test does not prove claim mapping |

## 9. Combining the tenant Claim with an Authorization Policy

A custom claim can be used to restrict data by tenant. However, the presence of a claim in a JWT does not protect data automatically; the application needs a policy that actually checks the claim against the resource.

Service example:

~~~java
@Service
class TenantReportService {

    @PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId)")
    public Mono<List<Report>> readReports(String tenantId) {
        return reportRepository.findByTenantId(tenantId).collectList();
    }
}
~~~

If using `@PreAuthorize` on reactive methods, enable Reactive Method Security in configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;

@Configuration
@EnableReactiveMethodSecurity
class ReactiveMethodSecurityConfig {
}
~~~

The policy can read the principal and claims from `JwtAuthenticationToken`:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

@Component("tenantPolicy")
class TenantPolicy {

    public boolean canRead(Authentication authentication, String tenantId) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuthentication)) {
            return false;
        }

        String tokenTenant =
                jwtAuthentication.getToken().getClaimAsString("tenant");

        return tenantId.equals(tokenTenant);
    }
}
~~~

Tests for matching and mismatched tenants:

~~~java
@Test
void sameTenantCanRead() {
    webTestClient
            .mutateWith(mockJwt().jwt(jwt -> jwt
                    .subject("lan")
                    .claim("tenant", "north"))
                    .authorities(List.of(
                            new SimpleGrantedAuthority("PERM_report:read"))))
            .get()
            .uri("/api/tenants/north/reports")
            .exchange()
            .expectStatus().isOk();
}

@Test
void differentTenantIsForbidden() {
    webTestClient
            .mutateWith(mockJwt().jwt(jwt -> jwt
                    .subject("lan")
                    .claim("tenant", "north"))
                    .authorities(List.of(
                            new SimpleGrantedAuthority("PERM_report:read"))))
            .get()
            .uri("/api/tenants/south/reports")
            .exchange()
            .expectStatus().isForbidden();
}
~~~

The tests assume the endpoint invokes the protected method, Reactive Method Security is enabled if using method security, and the URL tenant is passed into the service. If authorization is configured only at the route level, place the corresponding rule in `authorizeExchange` or test the policy in the controller/service. Do not let a test pass merely because the endpoint never actually checks the `tenant` claim.

## 10. Distinguishing Claim Mapping from Real JWT Verification

`mockJwt()` helps test application logic after authentication is already present. It does not test token verification steps:

| What to Verify | Use mockJwt? | Appropriate Test |
| --- | --- | --- |
| Controller reading `tenant` or `preferred_username` | Yes | Build claims with `.jwt(...)` |
| Rules allowing/denying by authority | Yes | Supply authorities via `.authorities(...)` or claims with default mapping |
| Custom converter creating authorities from `permissions` | Do not rely solely on mockJwt | Converter unit test or integration test through decoder |
| `JwtDecoder` reading bearer token | No | Send `Authorization: Bearer ...` through filter chain/server |
| Valid token signature | No | Token signed with test key and verified by decoder |
| Valid issuer/audience | No | Test validator with valid and invalid values |
| Expired or not-yet-valid token | No | Test `exp`/`nbf` with clock/validator |
| JWK Set endpoint or issuer discovery | No | Integration test with test issuer/JWK endpoint |
| OAuth2 Authorization Code/OIDC login | No | Use appropriate OAuth2/OIDC login test support |

For example, a converter test or `mockJwt()` can put `iss` and `aud` claims into a mock JWT, but that does not prove the validator checked them. When signature and issuer metadata verification are needed, create a token signed with a test key and send it through `ReactiveJwtDecoder` in the filter chain.

## 11. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Controller reading claim returns `null` | Claim not added or wrong data type | Use `.claim(...)` with matching type and verify claim name |
| Rule does not match despite JWT having scope | Authority has a different prefix | Check converter and use proper `SCOPE_` or configured prefix |
| `permissions` present but no authority created | Default converter does not map that custom claim | Configure converter or supply authorities directly only for authorization tests |
| `mockJwt().authorities(...)` test passes but production fails | Mock bypasses real converter/decoder | Test converter separately and send a real bearer token through the server |
| Principal name is not the expected username | Defaults to `sub` or converter has not changed principal claim | Configure `setPrincipalClaimName(...)` and test |
| Tenant claim matches yet reads another tenant's data | Policy does not check claim or endpoint bypasses policy | Check call path and write matching/mismatched tenant cases |
| Test returns `401` despite using mockJwt | Client/filter chain not integrated or test targets a live server | Bind WebTestClient to ApplicationContext + `springSecurity()`; live server needs bearer header |
| Test returns `403` despite claim having scope | Converter produces different authority than rule or mock authority is wrong | Assert actual authority list |
| `ReactiveSecurityContextHolder` has no context | Read outside Reactor pipeline or filter chain did not run | Compose `Mono` in pipeline and check WebTestClient setup |

## 12. Hands-On Exercise

Create a WebFlux Resource Server with a `GET /api/reports` endpoint requiring `PERM_report:read` and a `GET /api/tenants/{tenant}/reports` endpoint checking the tenant. Complete these tasks:

1. Build `WebTestClient` using `bindToApplicationContext(...)` and `springSecurity()`.
2. Use `mockJwt().jwt(...)` to add `sub`, `preferred_username`, `tenant`, and `permissions`.
3. Verify the controller reads the claims properly via `@AuthenticationPrincipal Jwt`.
4. Supply the `PERM_report:read` authority directly and verify the request is allowed.
5. Supply `PERM_report:export` and verify the report-reading request is denied.
6. Write a `ReactiveJwtAuthenticationConverter` to convert the `permissions` claim into `PERM_...` authorities.
7. Test the converter standalone with `StepVerifier` to verify both principal name and authority list.
8. Test matching and mismatched tenants using a policy actually invoked by the endpoint/service.
9. Compare tests using direct authorities with converter tests: state clearly what each test proves.
10. Create a token signed with a test key, send a bearer token to a test server, and verify the decoder/issuer/audience/expiry; compare with `mockJwt()`.

After completing the exercise, answer four questions: **Which claims does the mock JWT contain? Are the authorities supplied directly or generated by a converter? What permission does the authorization rule require? Does the test go through a decoder to verify a real token?** Answering these four questions clearly helps you design tests with accurate scope and avoid confusing claim data with granted permissions.

## References

- [Spring Security — Reactive OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html)
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security API — SecurityMockServerConfigurers](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html)
- [Spring Security API — JwtMutator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.JwtMutator.html)
- [Spring Security API — ReactiveJwtAuthenticationConverter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/ReactiveJwtAuthenticationConverter.html)
- [Spring Security API — JwtGrantedAuthoritiesConverter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/JwtGrantedAuthoritiesConverter.html)
- [Spring Security — Reactive Method Security](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html)
