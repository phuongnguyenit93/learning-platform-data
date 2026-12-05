# Controllers Reading Jwt via @AuthenticationPrincipal

> **Chapter:** JWT with MockMvc  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. This lesson focuses on how Spring MVC injects a JWT principal into controller parameters using `@AuthenticationPrincipal` and how to test that behavior with `MockMvc`.

## 1. Where Does the Controller Get the JWT Principal?

When a Bearer token request passes through a Spring Security resource server, the default processing pipeline can be summarized as:

1. The Bearer token authentication filter reads the `Authorization: Bearer ...` header.
2. `JwtDecoder` verifies the token and its configured validators.
3. `JwtAuthenticationConverter` converts the JWT into an authentication and authorities.
4. `SecurityContext` holds the request's authentication.
5. Spring MVC's argument resolver reads the principal from the authentication to supply it to controller parameters annotated with `@AuthenticationPrincipal`.

With a default JWT resource server, the authentication is `JwtAuthenticationToken` and its principal is a `Jwt` object. Therefore, a controller can declare:

```java
@GetMapping("/api/me")
Profile me(@AuthenticationPrincipal Jwt jwt) {
    return new Profile(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"));
}
```

`@AuthenticationPrincipal` does not read the Bearer header, parse the token, or verify its signature. The annotation retrieves the principal already present in the security context. Token verification must happen in the filter/decoder before the controller is invoked.

Here is the key boundary:

- **Authentication layer:** verifies the token and builds the authentication.
- **Argument resolution:** extracts the principal from the authentication to pass into the controller.
- **Authorization/business layer:** decides which endpoints or resources the principal may access.

## 2. Relationship Between JwtAuthenticationToken and the Jwt Principal

These two types are often confused:

| Type | Role | How to access |
|---|---|---|
| `JwtAuthenticationToken` | Authentication object stored in SecurityContext | `Authentication` or cast from authentication |
| `Jwt` | Default principal inside the JWT authentication | `@AuthenticationPrincipal Jwt jwt` |
| `GrantedAuthority` | Permissions of the authentication | `authentication.getAuthorities()` |
| `Authentication.getName()` | Identifying name of the authentication | Usually the `sub` subject |

Diagram:

```mermaid
flowchart TD
    A["SecurityContext"] --> B["Authentication"]
    B --> C["JwtAuthenticationToken"]
    C --> D["principal: Jwt"]
    C --> E["authorities"]
    D --> F["sub, iss, aud, exp"]
    D --> G["tenant_id, scope, custom claims"]
    E --> H["SCOPE_reports.read, ..."]
```

Therefore, the proper controller signature is usually:

```java
@GetMapping("/api/profile")
Profile profile(@AuthenticationPrincipal Jwt jwt) {
    // jwt is the principal
}
```

If you want the full authentication wrapper, declare:

```java
@GetMapping("/api/profile/details")
Profile profile(Authentication authentication) {
    JwtAuthenticationToken jwtAuthentication =
        (JwtAuthenticationToken) authentication;

    Jwt jwt = jwtAuthentication.getToken();
    return new Profile(jwt.getSubject(), jwt.getClaimAsString("tenant_id"));
}
```

Do not declare `@AuthenticationPrincipal JwtAuthenticationToken` when the default principal is `Jwt`. The annotation resolves the principal, not the authentication object.

## 3. Declaring @AuthenticationPrincipal in a Controller

The annotations and types live in:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
```

A response DTO:

```java
public record CurrentUserResponse(
    String subject,
    String tenantId,
    String email
) {}
```

Controller:

```java
@RestController
@RequestMapping("/api")
class CurrentUserController {

    @GetMapping("/me")
    CurrentUserResponse me(@AuthenticationPrincipal Jwt jwt) {
        return new CurrentUserResponse(
            jwt.getSubject(),
            jwt.getClaimAsString("tenant_id"),
            jwt.getClaimAsString("email")
        );
    }
}
```

Spring MVC's argument resolver reads the principal from the request's authentication and passes it into the parameter. The controller does not need to call `SecurityContextHolder.getContext()` manually for normal cases.

Keep controllers thin: extract only the required attributes from the principal and call services with explicit data. Do not pass the entire `Jwt` down through every layer if domain services only need a subject or tenant ID.

### Never Return the Entire JWT to Clients

A JWT may contain email addresses, groups, tenants, permissions, internal IDs, or other sensitive data. Return only fields permitted by the API contract. Avoid returning `jwt.getTokenValue()`, the full `jwt.getClaims()` map, or logging raw tokens.

## 4. Reading Subject and Principal Name

Subject is typically used as the stable identifier of the principal:

```java
String subject = jwt.getSubject();
```

With the default `JwtAuthenticationToken`, `Authentication.getName()` is typically derived from the subject. Example:

```java
@GetMapping("/api/me/identity")
Map<String, String> identity(
        @AuthenticationPrincipal Jwt jwt,
        Authentication authentication) {

    return Map.of(
        "subject", jwt.getSubject(),
        "authenticationName", authentication.getName()
    );
}
```

Under default configuration, the two values are usually identical. However, an application can configure another claim as the principal name or use a custom converter. If the application overrides the principal claim name, test according to that configuration instead of assuming `getName()` is always `sub`.

Do not use subject in place of tenant ID. A partner may have subject `partner-42` and tenant `acme`; these are two distinct attributes.

## 5. Reading Standard Claims and Custom Claims

`Jwt` provides accessors for standard claims:

| Claim | Accessor | Data type |
|---|---|---|
| `sub` | `getSubject()` | String |
| `iss` | `getIssuer()` | URI |
| `aud` | `getAudience()` | List<String> |
| `exp` | `getExpiresAt()` | Instant |
| `iat` | `getIssuedAt()` | Instant |
| `jti` | `getId()` | String |
| Custom | `getClaim(name)` | Type per issuer schema |

Example reading tenant and groups:

```java
@GetMapping("/api/partner/context")
PartnerContext context(@AuthenticationPrincipal Jwt jwt) {
    return new PartnerContext(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"),
        jwt.getClaimAsStringList("groups")
    );
}
```

Preserve data types according to the issuer's contract. If `groups` is a collection of strings, use the appropriate list accessor. Never assume claims are always present or always have the expected type.

### Claims Can Be Absent

`getClaimAsString("tenant_id")` can return `null` when the claim is missing. If tenant is required by the policy, reject when missing or blank rather than falling back to a default tenant.

Example:

```java
@GetMapping("/api/tenant/reports")
ReportList reports(@AuthenticationPrincipal Jwt jwt) {
    String tenantId = jwt.getClaimAsString("tenant_id");

    if (tenantId == null || tenantId.isBlank()) {
        throw new AccessDeniedException("Missing tenant claim");
    }

    return reportService.findForTenant(tenantId);
}
```

This example illustrates failing closed. In a real application, you might throw a dedicated exception and map it in an exception handler according to your contract; do not expose sensitive claims or tokens in error messages.

## 6. Using Expressions to Extract a Single Principal Property

`@AuthenticationPrincipal` supports expressions to extract a piece of data from the principal:

```java
@GetMapping("/api/me/subject")
String subject(
        @AuthenticationPrincipal(expression = "subject") String subject) {
    return subject;
}
```

When the principal is `Jwt`, the `subject` expression accesses the subject property. You can read nested claims with a corresponding expression, for example:

```java
@GetMapping("/api/me/tenant")
String tenant(
        @AuthenticationPrincipal(
            expression = "claims['tenant_id']") String tenantId) {
    return tenantId;
}
```

This works well when the controller only needs a single simple value. When multiple claims or validation checks are needed, accepting `Jwt` explicitly is usually easier to read and test.

Expressions only read data from the existing principal. They do not verify claims, do not replace a decoder, and must not be used to grant permissions based on unverified data.

## 7. Guarding Against Wrong Principal Types

By default, `@AuthenticationPrincipal` returns `null` if the principal is incompatible with the parameter type. That can break controllers that assume the principal is always `Jwt`.

You can tell the resolver to raise an error on type mismatch:

```java
@GetMapping("/api/me")
CurrentUserResponse me(
        @AuthenticationPrincipal(errorOnInvalidType = true) Jwt jwt) {
    return new CurrentUserResponse(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"),
        jwt.getClaimAsString("email"));
}
```

When `errorOnInvalidType = true` is set, a mismatched principal type triggers an error rather than silently resolving to null. This is useful when an endpoint only accepts JWT principals and the security configuration guarantees the right authentication type.

If an endpoint is public and allows anonymous requests, the principal parameter can be null. In that case, design the anonymous branch explicitly instead of enabling fail-fast and treating type errors as expected behavior.

### Why @WithMockUser May Be Unsuitable

`@WithMockUser` typically creates an authentication with a default user/`UserDetails` principal rather than a `Jwt`. Thus, it suits policies that only inspect usernames/authorities, but is unsuitable for testing controllers expecting `@AuthenticationPrincipal Jwt`.

For controllers receiving JWTs, use `jwt()`. If you need to test another custom principal, construct that exact principal contract.

## 8. Resource Server Configuration and Protected Endpoints

A minimal configuration for the examples:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .requestMatchers(HttpMethod.GET, "/api/tenant/reports")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

Production configuration also requires a `JwtDecoder` supplied via issuer/JWK properties or an explicit bean. Tests using `jwt()` can construct authentication directly to verify controllers and authorization without calling the decoder, while production still needs a properly configured decoder.

With a default resource server API, anonymous requests to protected endpoints usually receive `401`. An existing JWT authentication missing `SCOPE_reports.read` usually receives `403`. Final statuses must match the application's entry points and handlers.

## 9. Testing Argument Injection with MockMvc

`MockMvc` can verify that the controller receives the right JWT principal via `@AuthenticationPrincipal`.

Example test:

```java
@WebMvcTest(CurrentUserController.class)
@Import(ApiSecurityConfiguration.class)
class CurrentUserControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    JwtDecoder jwtDecoder;

    @Test
    void injectsJwtPrincipalIntoController() throws Exception {
        mvc.perform(get("/api/me")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("tenant_id", "acme")
                    .claim("email", "partner@example.test"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("partner-42"))
            .andExpect(jsonPath("$.tenantId").value("acme"))
            .andExpect(jsonPath("$.email").value("partner@example.test"));
    }
}
```

`@WebMvcTest` restricts the context to the MVC slice. `@Import` brings the security configuration under test into the context. In some resource server setups, a `JwtDecoder` bean must exist for initialization; you can supply a mock bean when tests only use `jwt()` and do not test the decoder. On older Spring Framework versions, use the corresponding mock-bean annotation for your project version.

The `jwt()` request post-processor attaches a JWT authentication to the test request, so the mock decoder is never called. This tests argument resolution and downstream authorization, not token validation.

Do not disable filters with `@AutoConfigureMockMvc(addFilters = false)`. With filters disabled, tests no longer prove requests pass through the security chain.

## 10. Testing Anonymous and Authenticated Requests

Alongside testing principal injection, verify that protected endpoints reject anonymous callers:

```java
@Test
void anonymousCannotReachJwtController() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isUnauthorized());
}
```

This example assumes the resource server uses the default Bearer authentication entry point. If the application uses form login, the status might be a redirect; match the real contract.

Authenticated case with JWT:

```java
@Test
void authenticatedJwtCanReachController() throws Exception {
    mvc.perform(get("/api/me")
            .with(jwt().jwt(jwt -> jwt
                .subject("partner-42")
                .claim("tenant_id", "acme"))))
        .andExpect(status().isOk());
}
```

This test pair proves anonymous requests are blocked while requests with JWT authentication proceed. However, the second case still does not verify JWT signatures because the helper constructs the authentication.

## 11. Testing Required Claims and Fail-Closed Policies

If an endpoint requires a tenant, write cases both with and without the claim:

```java
@WebMvcTest(TenantReportController.class)
@Import(ApiSecurityConfiguration.class)
class TenantReportControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    JwtDecoder jwtDecoder;

    @MockitoBean
    ReportService reportService;

    @Test
    void tenantClaimIsPassedToService() throws Exception {
        when(reportService.findForTenant("acme"))
            .thenReturn(new ReportList(List.of("R-100")));

        mvc.perform(get("/api/tenant/reports")
                .with(jwt().jwt(jwt -> jwt
                    .subject("partner-42")
                    .claim("tenant_id", "acme"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reportIds[0]").value("R-100"));

        verify(reportService).findForTenant("acme");
    }

    @Test
    void missingTenantClaimIsDenied() throws Exception {
        mvc.perform(get("/api/tenant/reports")
                .with(jwt()
                    .jwt(jwt -> jwt.subject("partner-42"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reportService);
    }
}
```

This example assumes the controller validates the tenant before invoking the service and the exception maps to `403`. If the application returns `404` to hide resources or uses a custom error schema, adjust assertions accordingly. What must be proven is that a missing claim never causes the request to access default data.

### Testing Another Tenant

Add a case with `tenant_id = beta` while the report fixture belongs to `acme`. Keep the subject type and scope identical, changing only the tenant. Assert the response is denied and the service does not query outside the tenant's scope. This verifies the tenant policy rather than mere claim injection.

## 12. Principal and Authorities Must Be Tested Separately

`@AuthenticationPrincipal Jwt jwt` lets the controller read the principal, but it does not say what permissions the principal holds. Authorities live on the authentication wrapper.

For example, a controller can accept both:

```java
@GetMapping("/api/partner/context")
PartnerContext context(
        @AuthenticationPrincipal Jwt jwt,
        Authentication authentication) {

    boolean canReadReports = authentication.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("SCOPE_reports.read"));

    return new PartnerContext(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"),
        canReadReports
    );
}
```

In real designs, controllers rarely need to inspect authorities manually if request matchers or method security already enforce them. The example simply demonstrates that principal and authorities are distinct pieces of data.

Tests should independently verify:

- The principal has the expected type, subject, and claims.
- The authentication has the expected authorities.
- The authorization policy allows/denies properly.
- Services are called only when policy conditions pass.

## 13. When a Controller Needs Authentication or JwtAuthenticationToken

If you need access to authentication metadata, accept `Authentication`:

```java
@GetMapping("/api/auth-details")
AuthDetails details(Authentication authentication) {
    if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
        throw new AccessDeniedException("JWT authentication required");
    }

    Jwt jwt = jwtAuth.getToken();

    return new AuthDetails(
        jwtAuth.getName(),
        jwt.getSubject(),
        jwtAuth.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .toList()
    );
}
```

This safely accepts the wrapper and checks the authentication type. Avoid blind casts if an endpoint might be reached via multiple authentication mechanisms.

Normally, if you only need claims, `@AuthenticationPrincipal Jwt` is simpler. If you need authorities, you can accept `Authentication`, or better yet let the authorization framework enforce permissions instead of filtering them manually in the controller.

## 14. Testing Expressions and Custom Annotations

If a controller only needs the subject, you can use an expression:

```java
@GetMapping("/api/me/subject")
String subject(
        @AuthenticationPrincipal(expression = "subject") String subject) {
    return subject;
}
```

Test:

```java
mvc.perform(get("/api/me/subject")
        .with(jwt().jwt(jwt -> jwt.subject("partner-42"))))
    .andExpect(status().isOk())
    .andExpect(content().string("partner-42"));
```

If an application repeats the same principal declaration across many controllers, you can create a meta-annotation:

```java
@Target(ElementType.PARAMETER)
@Retention(RetentionPolicy.RUNTIME)
@AuthenticationPrincipal
public @interface CurrentJwt {
}
```

Controller:

```java
@GetMapping("/api/me")
CurrentUserResponse me(@CurrentJwt Jwt jwt) {
    return new CurrentUserResponse(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"),
        jwt.getClaimAsString("email"));
}
```

A meta-annotation standardizes how principals are declared. It does not change the authentication type, create a new principal, or validate tokens.

## 15. Testing Principal Type Errors

If a controller requires `Jwt` while a test uses `@WithMockUser`, the default principal has the wrong type. Under default configuration, the resolver may return null; if the controller immediately dereferences it, the test can fail with a `NullPointerException`. Enabling `errorOnInvalidType` surfaces type mismatches clearly.

Strict endpoint example:

```java
@GetMapping("/api/me/strict")
String strict(
        @AuthenticationPrincipal(errorOnInvalidType = true) Jwt jwt) {
    return jwt.getSubject();
}
```

In tests, use `jwt()`:

```java
mvc.perform(get("/api/me/strict")
        .with(jwt().jwt(jwt -> jwt.subject("partner-42"))))
    .andExpect(status().isOk());
```

Do not replace `jwt()` with `@WithMockUser` for endpoints requiring a JWT principal. If the goal is testing a controller with a default user, declare the parameter with the matching principal type or use a separate test.

## 16. Boundary Between Principal Injection and JWT Validation

`@AuthenticationPrincipal` only retrieves an already-established principal. `jwt()` in MockMvc creates mock authentication. Therefore, the following tests have different scopes:

| What you want to verify | Appropriate test |
|---|---|
| Controller receives the right `Jwt` principal | MockMvc + `jwt()` |
| Controller reads `sub`/`tenant_id` properly | MockMvc + `jwt()` with claims |
| Anonymous callers cannot reach controller | MockMvc request with no authentication |
| Sufficient/insufficient scopes | `jwt()` with authorities/claims and security chain |
| Converter builds a custom principal | Converter unit test |
| Converter is wired into the resource server | Bearer integration test through a decoder |
| Bad signature/expired token | Genuinely signed token through `JwtDecoder` |
| Issuer/audience validation | Real decoder with validators |
| Cookie/session/browser flow | Appropriate HTTP integration or browser E2E test |

A green controller test does not prove tokens are validated. Likewise, a green decoder test does not automatically prove the controller reads the right claims. Both boundaries need their own evidence and can be combined in integration tests.

## 17. WebFlux: Same Annotation, Different Security Context

In WebFlux, controllers can also receive principals with `@AuthenticationPrincipal`:

```java
@RestController
class ReactiveProfileController {

    @GetMapping("/api/me")
    Mono<CurrentUserResponse> me(
            @AuthenticationPrincipal Jwt jwt) {

        return Mono.just(new CurrentUserResponse(
            jwt.getSubject(),
            jwt.getClaimAsString("tenant_id"),
            jwt.getClaimAsString("email")));
    }
}
```

WebFlux retrieves the security context from the Reactor context rather than relying on `ThreadLocal` as traditional Servlet applications do. Do not read `SecurityContextHolder` inside a reactive pipeline to obtain the principal; use argument resolution or `ReactiveSecurityContextHolder`.

The corresponding test can use `WebTestClient` with `mockJwt()`:

```java
client.mutateWith(mockJwt().jwt(jwt -> jwt
        .subject("partner-42")
        .claim("tenant_id", "acme")))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.subject").isEqualTo("partner-42")
    .jsonPath("$.tenantId").isEqualTo("acme");
```

This is the Reactive equivalent for principal injection. The current lesson focuses on MockMvc/Servlet; for WebFlux, bind `WebTestClient` to the appropriate application context and security filter chain.

## 18. Common Mistakes

| Mistake | Why it is wrong | Fix |
|---|---|---|
| Accepting `@AuthenticationPrincipal JwtAuthenticationToken` | Default principal is `Jwt` | Accept `Jwt` or `Authentication` |
| Using `@WithMockUser` for a controller needing `Jwt` | Default principal is not `Jwt` | Use `jwt()` |
| Thinking the annotation reads the Bearer header itself | Annotation only reads the principal from context | Keep resource server filters/decoder active |
| Thinking `jwt()` verifies signatures | Helper builds mock authentication | Send real Bearer tokens through a decoder |
| Reading claims without handling missing values | Risks NPE or fail-open policies | Validate required claims and fail closed |
| Returning all claims or raw token in responses | Risks leaking sensitive data | Expose only fields allowed by the API contract |
| Blindly casting `Authentication` to `JwtAuthenticationToken` | Endpoint might use another mechanism | Check authentication type or use `Jwt` principal |
| Calling `SecurityContextHolder` directly in controllers | Increases coupling and hampers testing | Prefer argument injection |
| Asserting only status codes in tests | Does not prove the controller received the right principal | Assert body/subject/tenant and service interactions |
| Disabling filters in MockMvc | Bypasses the security chain | Keep filters enabled |

## 19. Practice Exercise: Partner Profile Controller

A resource server provides:

- `GET /api/me` returns subject, tenant, and permitted email.
- `GET /api/tenant/reports` requires the `reports.read` scope and `tenant_id` claim.
- Controllers receive the JWT via `@AuthenticationPrincipal`.
- Services must only query data belonging to the principal's tenant.

Write tests for:

1. Anonymous request to `GET /api/me` is blocked per the authentication entry point.
2. A JWT with subject `partner-42` is properly injected into the controller.
3. `tenant_id = acme` and `email` claims are read properly, while exposing only fields defined by the response contract.
4. A JWT missing `tenant_id` is rejected and the service is never called.
5. A JWT with tenant `beta` cannot read reports belonging to `acme`.
6. A JWT with the right scope is allowed; missing scope is denied.
7. `@WithMockUser` is not used as a fixture for a `Jwt` parameter; explain the difference in principal types.
8. If a controller accepts `Authentication`, verify the authentication is `JwtAuthenticationToken` and its inner principal is `Jwt`.
9. If the app uses `PartnerPrincipal`, write separate converter tests and downstream principal tests.
10. Write a Bearer integration test with a genuinely signed token to verify the decoder; do not use `jwt()` as proof of signature verification.

For each test, record the principal type, authentication type, input claims/authorities, status, service interactions, and what the test does not prove.

**Completion criteria:** You can explain how `@AuthenticationPrincipal` retrieves the principal from the current authentication, declare controllers that properly accept `Jwt`, verify subjects/claims with MockMvc, and safely handle missing claims. At the same time, you clearly distinguish principal injection from Bearer token validation and know when converters or decoders must be verified with separate tests.
