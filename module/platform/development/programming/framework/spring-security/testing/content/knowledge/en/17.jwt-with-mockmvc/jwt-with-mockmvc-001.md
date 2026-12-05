# jwt Creating Authentication for Resource Server Authorization Testing

> **Chapter:** JWT with MockMvc  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. This lesson focuses on `MockMvc`'s `jwt()` helper to construct a `JwtAuthenticationToken` for test requests.

## 1. What Problem Does jwt() Solve?

A resource server API typically protects endpoints with a Bearer JWT. For example:

- `GET /api/reports` requires the `reports.read` scope.
- `GET /api/admin/reports` requires an admin authority.
- `GET /api/me` returns principal information extracted from JWT claims.
- Requests without a token or with an invalid token are rejected.
- A valid token missing the required scope is rejected by the authorization policy.

If every authorization test had to generate a real token, sign it, and configure keys, issuers, and decoders, the test suite would become overly complex when the only question is: **given an authenticated principal with specific authorities, can it call the endpoint?**

`spring-security-test` provides `SecurityMockMvcRequestPostProcessors.jwt()` to solve that part. The helper creates a mock JWT authentication and attaches it to the `MockMvc` request. This allows us to test request authorization, method security, and how controllers use the JWT principal with test-controlled claims.

Short example:

```java
mvc.perform(get("/api/reports")
        .with(jwt()))
    .andExpect(status().isOk());
```

The example above does not need to send a signed Bearer token over HTTP. The test post-processor constructs a `JwtAuthenticationToken` for the request. The request still passes through the application's security chain handling authorization, but **reading the Bearer header and verifying the token via `JwtDecoder` are not the goal of this helper**.

This is the boundary to remember throughout this lesson:

- Use `jwt()` when you want to test permissions for a JWT principal already treated as valid.
- Send `Authorization: Bearer ...` through a real decoder when you want to test signature, expiration, issuer, audience, or claim mapping by the application's converter.

## 2. Adding spring-security-test and Resource Server Configuration

This lesson uses Spring MVC/Servlet, `MockMvc`, and Spring Security OAuth2 Resource Server. The test module needs the `spring-security-test` dependency along with the Spring Security resource server dependencies appropriate for the application.

With Maven, the test dependency typically looks like:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

If the project uses Spring Boot dependency management, let Boot manage the version instead of manually choosing a `spring-security-test` version that differs from the rest of the Spring Security modules.

A minimal resource server configuration:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/status")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.GET, "/api/admin/reports")
                    .hasAuthority("REPORT_ADMIN")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

This configuration illustrates two ways of defining authorities:

- Standard scopes are mapped to authorities with the `SCOPE_` prefix; the `reports.read` scope becomes `SCOPE_reports.read` under the default converter.
- `REPORT_ADMIN` is an application-defined authority. If this authority comes from a custom claim, the application needs to configure an appropriate converter.

An example controller:

```java
@RestController
class ReportController {

    @GetMapping("/api/reports")
    Map<String, Object> reports() {
        return Map.of(
            "reportId", "R-100",
            "tenant", "acme",
            "total", 125000
        );
    }

    @GetMapping("/api/me")
    Map<String, Object> me(@AuthenticationPrincipal Jwt jwt) {
        return Map.of(
            "subject", jwt.getSubject(),
            "tenant", jwt.getClaimAsString("tenant_id")
        );
    }
}
```

The `/api/me` controller illustrates receiving a `Jwt` principal via `@AuthenticationPrincipal`. In a real application, only return claims permitted to be exposed; do not indiscriminately serialize the entire token or all claims.

## 3. Basic Structure of the jwt() Post-Processor

Common static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

`jwt()` comes from `SecurityMockMvcRequestPostProcessors`.

Using the helper in a request:

```java
mvc.perform(get("/api/reports").with(jwt()))
    .andExpect(status().isOk());
```

You can read this request as follows:

1. `MockMvc` creates a GET request.
2. `jwt()` constructs a mock JWT principal/authentication and supplies it to the test request.
3. The security chain processes the request with the supplied authentication.
4. The authorization rule checks the authorities.
5. If authorized, the request proceeds to the controller; if lacking permissions, the response is rejected.

`jwt()` does not generate a signed access token to send in an HTTP header. Nor does it invoke `JwtDecoder` to verify the token. Therefore, do not use this test to conclude that signature or expiration validation is working.

### Default jwt()

The helper provides a default JWT convenient for smoke tests. However, do not rely on default claims if the test needs to prove a specific policy. Explicitly declare the subject, scope, issuer, tenant, and any claims read by the code so tests remain readable and stable.

## 4. Testing Scopes with Default Authorities

With the default `JwtGrantedAuthoritiesConverter`, Spring Security reads scopes from the `scope` or `scp` claim and creates authorities prefixed with `SCOPE_`.

Example token claims:

```json
{
  "sub": "partner-42",
  "scope": "reports.read reports.export",
  "tenant_id": "acme"
}
```

The corresponding authorities are typically:

- `SCOPE_reports.read`
- `SCOPE_reports.export`

If a rule uses `hasAuthority("SCOPE_reports.read")`, the test can build the scope claim:

```java
@Test
void readerScopeCanReadReports() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                .claim("sub", "partner-42")
                .claim("scope", "reports.read"))))
        .andExpect(status().isOk());
}
```

To test a missing scope:

```java
@Test
void writeOnlyScopeCannotReadReports() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt
                .claim("sub", "partner-42")
                .claim("scope", "reports.write"))))
        .andExpect(status().isForbidden());
}
```

These two tests illustrate the allow/deny policy. With the `jwt()` helper, the request already has a mock authentication; therefore, a missing scope case usually returns `403` rather than `401`.

### Setting Authorities Directly

You can bypass mapping scopes to authorities and set specific authorities directly:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This approach is useful when the only question is "does the authorization rule allow this authority?". However, it **does not test how scope claims are mapped to authorities**. If you want to test default scope mapping, construct the claim and let the helper use the default rules; if you want to test the application's custom converter, write a separate unit test for the converter and an integration test through a real decoder.

## 5. Customizing Claims and Subject

`jwt().jwt(...)` lets you customize the JWT used in the test. For example:

```java
mvc.perform(get("/api/me")
        .with(jwt().jwt(jwt -> jwt
            .claim("sub", "partner-42")
            .claim("tenant_id", "acme")
            .claim("scope", "reports.read")
            .claim("region", "south"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").value("partner-42"))
    .andExpect(jsonPath("$.tenant").value("acme"));
```

Many types of claims can be customized:

| Claim | Example | Testing Purpose |
|---|---|---|
| `sub` | `partner-42` | Principal identifier |
| `scope` | `reports.read` | API read scope |
| `scp` | `["reports.read"]` | Collection-style scope claim variant |
| `tenant_id` | `acme` | Tenant scope |
| `iss` | `https://idp.example.test` | Issuer that code may read |
| `aud` | `["reports-api"]` | Audience that code may read |
| `email` | `an@example.test` | Identity claim if used by policy |
| `groups` | `["report-readers"]` | Application groups if used by converter/policy |

These claims are assigned to the mock JWT. They are not validated by a decoder in the test post-processor. Setting `iss` or `aud` on the mock JWT **does not prove** that the application actually rejects an invalid issuer or audience.

### Testing the Principal in a Controller

If the controller receives a `Jwt`:

```java
@GetMapping("/api/profile")
Profile profile(@AuthenticationPrincipal Jwt jwt) {
    return new Profile(
        jwt.getSubject(),
        jwt.getClaimAsString("tenant_id"));
}
```

The test can verify that data is read from the correct claims:

```java
mvc.perform(get("/api/profile")
        .with(jwt().jwt(jwt -> jwt
            .claim("sub", "user-100")
            .claim("tenant_id", "acme"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.userId").value("user-100"))
    .andExpect(jsonPath("$.tenantId").value("acme"));
```

This is a principal-to-response mapping test. If the tenant is used to authorize data access, add object/tenant authorization tests using fixtures with different tenants, rather than only checking the profile response.

## 6. Building a Complete JWT to Test Multiple Attributes Together

You can create a custom `Jwt` beforehand and pass it into the request:

```java
Jwt token = Jwt.withTokenValue("test-token")
    .header("alg", "none")
    .subject("partner-42")
    .claim("scope", "reports.read")
    .claim("tenant_id", "acme")
    .issuedAt(Instant.now().minusSeconds(60))
    .expiresAt(Instant.now().plusSeconds(300))
    .build();

mvc.perform(get("/api/reports")
        .with(jwt().jwt(token)))
    .andExpect(status().isOk());
```

This example builds a `Jwt` object for testing. `tokenValue` and headers here do not produce a signed token to send to a decoder; the helper places the `Jwt` object into the mock authentication. The `expiresAt` field on the object does not cause the test to automatically run an expiration validator.

When a test needs multiple claims, create a fixture helper whose name reflects its intent:

```java
private static Jwt reportReaderJwt() {
    return Jwt.withTokenValue("report-reader-test-token")
        .header("alg", "none")
        .subject("partner-42")
        .claim("scope", "reports.read")
        .claim("tenant_id", "acme")
        .issuedAt(Instant.now().minusSeconds(30))
        .expiresAt(Instant.now().plusSeconds(300))
        .build();
}
```

Then use it:

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(reportReaderJwt())))
    .andExpect(status().isOk());
```

There is no need to create a global token fixture containing every claim for every test. Each fixture should only contain attributes relevant to the policy so tests do not accidentally depend on unnecessary claims.

## 7. Testing Custom Authorities and Custom Converters

An application might obtain roles from a `roles` claim instead of scopes. Example token:

```json
{
  "sub": "an",
  "roles": ["REPORT_ADMIN"],
  "tenant_id": "acme"
}
```

The application configures `JwtAuthenticationConverter` or a custom converter to map `roles` to `GrantedAuthority`. Two questions must be distinguished:

1. **Does the policy allow the `REPORT_ADMIN` authority?**
2. **Does the application's converter properly turn the `roles` claim into the `REPORT_ADMIN` authority?**

If you use:

```java
mvc.perform(get("/api/admin/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("REPORT_ADMIN"))))
    .andExpect(status().isOk());
```

the test only proves question 1. The authority was granted directly; the converter was not tested.

To test the converter, invoke the real converter with a JWT fixture:

```java
Jwt jwt = Jwt.withTokenValue("test-token")
    .header("alg", "none")
    .subject("an")
    .claim("roles", List.of("REPORT_ADMIN"))
    .build();

AbstractAuthenticationToken authentication =
    jwtAuthenticationConverter.convert(jwt);

assertThat(authentication.getAuthorities())
    .extracting(GrantedAuthority::getAuthority)
    .contains("REPORT_ADMIN");
```

This snippet is a unit test for the converter. It does not prove the converter is wired into the resource server chain. To test the wiring, send a real Bearer token signed with a test key through a real decoder and assert that the endpoint enforces the authorities derived from the claims.

### When to Use authorities(...)?

Use `authorities(...)` when you want to construct the final authentication outcome for an authorization test. Do not use it to conclude that claim mapping or the production converter is correct.

## 8. Using jwt() in @WebMvcTest

`@WebMvcTest` creates an MVC slice. To test request authorization, ensure the appropriate security configuration is included in the context and filters remain enabled.

Example:

```java
@WebMvcTest(ReportController.class)
@Import(ApiSecurityConfiguration.class)
class ReportJwtMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    JwtDecoder jwtDecoder;

    @Test
    void readerCanAccessReport() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .claim("sub", "partner-42")
                    .claim("scope", "reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void writerCannotAccessReport() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .claim("sub", "partner-42")
                    .claim("scope", "reports.write"))))
            .andExpect(status().isForbidden());
    }
}
```

`@MockitoBean JwtDecoder` is used here to supply the bean required by the resource server configuration in the slice if no real decoder exists in the test context. Requests using `jwt()` do not invoke the mock decoder; the test is verifying post-authentication authorization. With older Spring Framework versions, a project may use the corresponding Spring Boot mock bean annotation.

Do not set `@AutoConfigureMockMvc(addFilters = false)` in this test. If filters are disabled, assertions do not prove resource server request authorization.

If using `@WebMvcTest` and the security configuration is not loaded, import the real configuration under test or choose an appropriate integration test. Do not create a test-only `permitAll()` chain just to make controller tests pass.

## 9. Using jwt() in @SpringBootTest and Testing Method Security

When you need more real beans or want to test service/method security, use the full application context:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportJwtIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void tokenWithReadScopeCanRead() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .claim("scope", "reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void tokenWithoutReadScopeIsForbidden() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().jwt(jwt -> jwt
                    .claim("scope", "reports.write"))))
            .andExpect(status().isForbidden());
    }
}
```

This is an integration test of the application context, though it still mocks JWT authentication. It can verify the security chain, controller, service, and method-security wiring if those components are actually loaded and invoked. It does **not** become a decoder test simply by using `@SpringBootTest`.

If the service has `@PreAuthorize`, ensure method security is enabled and the service is invoked through its Spring-managed proxy. If the policy resides at the owner/tenant level in the service, use fixtures with multiple owners/tenants and assert both the response and the data.

## 10. JWT and Method Security

You can use the same JWT principal to test `@PreAuthorize`:

```java
@Service
class ReportAdminService {

    @PreAuthorize("hasAuthority('REPORT_ADMIN')")
    public String readAdminReport() {
        return "admin-report";
    }
}
```

MockMvc test:

```java
@Test
void reportAdminCanCallSecuredService() throws Exception {
    mvc.perform(get("/api/admin/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("REPORT_ADMIN"))))
        .andExpect(status().isOk());
}

@Test
void reportReaderCannotCallAdminService() throws Exception {
    mvc.perform(get("/api/admin/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isForbidden());
}
```

These tests are only meaningful if the controller actually calls the protected service bean and method security is enabled. If the service is mocked, the service's method-security interceptor does not run. If you want to test the service directly, inject the real bean and invoke it through its proxy in a context with `@EnableMethodSecurity`.

`jwt()` creates a `JwtAuthenticationToken`; `@PreAuthorize` still checks the authorities of that authentication just like any other authentication type.

## 11. Distinguishing jwt() from @WithMockUser and user()

All three approaches can construct a principal/authentication for a test request, but the principal types differ:

| Helper | Authentication/principal | Best suited when |
|---|---|---|
| `@WithMockUser` | `UsernamePasswordAuthenticationToken` with a default or fixture user | Policy only needs username and authorities |
| `user("an")` | User authentication attached to the Servlet request | You want to switch principal/authorities per request |
| `jwt()` | `JwtAuthenticationToken` with a `Jwt` principal | Code reads JWT claims, scopes, or resource-server principal |

If the controller uses `@AuthenticationPrincipal Jwt`, `jwt()` is more appropriate than `@WithMockUser` because the principal is the right type. If the policy only checks generic authorities and does not depend on principal type, either can work; choose the helper closest to how the application actually executes.

Do not conclude that `@WithMockUser` constitutes JWT testing simply because authority names match scopes. It does not create a `Jwt` principal and does not test resource server behavior.

## 12. What jwt() Does Not Test

This is the helper's most important limitation:

| Target | Does `jwt()` test it? | Appropriate test |
|---|---|---|
| Rule `hasAuthority("SCOPE_reports.read")` | Yes | `jwt()` with corresponding authorities/claims |
| Controller reading `sub` or `tenant_id` | Yes | `jwt()` with constructed claims |
| `@PreAuthorize` based on authorities | Yes, if invoked through a real proxy | `jwt()` + application context/method security |
| Custom converter mapping claims | No if authorities are set directly; the helper should not be treated as proof that the production converter ran | Converter unit test and integration test with a real Bearer token |
| Token parsing/format | No | Bearer header through a decoder |
| Token signature | No | Real decoder and token signed with a test key |
| Expiration `exp` | No | Real decoder/validator with an expired token |
| Issuer `iss` | No | Real decoder with an issuer validator |
| Audience `aud` | No | Real decoder with a configured audience validator |
| Bearer header/filter behavior | No | Send `Authorization: Bearer ...` through the filter chain |
| Token revocation/introspection | No | Test real introspection/revocation mechanism |
| OAuth2 authorization code / OIDC login flow | No | Integration/E2E with a test IdP |

`jwt()` can set `iss`, `aud`, and `exp` claims, but it only places values onto the test `Jwt` object. The presence of a claim does not mean a validator ran. If you want to verify that expired tokens are rejected, you need a token actually verified by a decoder with an expiration timestamp in the past.

## 13. Testing Real Tokens Through a Decoder with MockMvc

When you want to verify authentication, send a Bearer header:

```java
mvc.perform(get("/api/reports")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + signedAccessToken))
    .andExpect(status().isOk());
```

In this test:

1. The request passes through the Bearer token authentication filter.
2. The filter extracts the token from the header.
3. `JwtDecoder` verifies the token according to its configuration.
4. Validators check claims such as issuer and timestamps; audience requires a validator if the policy requires it.
5. The converter produces authorities from claims.
6. Authorization rules decide whether the request is allowed or rejected.

### Creating Test Tokens Safely

A common practice is generating a dedicated RSA key pair for tests:

- The private key is used solely to sign tokens in test fixtures.
- The public key is configured on the test decoder.
- Issuer and audience use agreed-upon test values.
- Never use production private keys or production tokens in tests.

You can use `NimbusJwtEncoder` to sign tokens with claims built via `JwtClaimsSet`. Create at least:

- A valid token with the `reports.read` scope.
- A valid token missing the scope.
- An expired token whose signature/issuer are otherwise valid.
- A token signed with a different key.
- A token with the wrong issuer.
- A token with the wrong audience if the application has an audience validator.

Each test should change only one attribute compared to the valid token so you know which validator is being tested. In particular, `JwtValidators.createDefaultWithIssuer(...)` checks the issuer and default validators; if an audience is required, configure a dedicated audience validator rather than assuming the default validator checks `aud`.

Example test for an expired token:

```java
@Test
void expiredSignedTokenIsRejectedByDecoder() throws Exception {
    mvc.perform(get("/api/reports")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + expiredSignedToken))
        .andExpect(status().isUnauthorized());
}
```

`expiredSignedToken` must be signed with the test key trusted by the decoder, have a valid issuer, and have `exp` in the past. If you only use a random token string, the test may only prove a parse/signature failure rather than expiration validation.

### Include a Positive Control

If every token receives `401`, the expired-token test could pass even when the decoder is misconfigured and rejects everything. Always include a valid token that is accepted to confirm the authentication path works.

## 14. Testing Real Scope Mapping

With the default converter, a whitespace-delimited `scope` claim is typically converted into authorities prefixed with `SCOPE_`. However, an application may customize this:

- Use a `roles` claim.
- Use an array-style `scp` claim.
- Change the `SCOPE_` prefix.
- Combine groups and scopes.
- Map tenant/organization claims into custom policies.

To test mapping, there are three layers of evidence:

1. **Converter unit test:** supply a JWT fixture and verify the output list of authorities.
2. **Authorization test with jwt():** set the final authorities to verify the rule makes the right decision.
3. **Real-token integration test:** send a Bearer header through the production decoder and converter, then verify the endpoint.

For example, the default converter can be configured as a bean:

```java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter authorities =
        new JwtGrantedAuthoritiesConverter();

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();

    converter.setJwtGrantedAuthoritiesConverter(authorities);
    return converter;
}
```

If a custom converter uses a custom claim, the unit test must supply that claim and verify the authorities. The integration test must verify the converter is wired into `oauth2ResourceServer().jwt()` on the security chain.

## 15. CSRF and JWT in MockMvc

A pure Bearer-token resource server API typically receives credentials via the `Authorization` header actively sent by the client, so its CSRF model differs from session/cookie applications. Do not automatically enable or disable CSRF just because an endpoint uses JWT; base the decision on how credentials are sent by browsers and the application architecture.

If an endpoint has CSRF protection (for example, the same application also has a session-based web flow), `jwt()` does not replace a CSRF token. For POST/PUT/PATCH/DELETE requests, the test must supply a valid CSRF token when the goal is testing authorization:

```java
mvc.perform(post("/api/reports/export")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.export")))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"format\":\"CSV\"}"))
    .andExpect(status().isAccepted());
```

And a separate CSRF test:

```java
mvc.perform(post("/api/reports/export")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.export")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"format\":\"CSV\"}"))
    .andExpect(status().isForbidden());
```

Both cases assume CSRF is enabled for this endpoint. If a test omits CSRF when the goal is testing scope permissions, `403` may come from the CSRF filter before the authorization rule is even evaluated.

## 16. Data-Driven Tests for Multiple Scopes

When multiple endpoints have scope-based policies, use `@ParameterizedTest` to verify allow/deny cases:

```java
static Stream<Arguments> reportScopeCases() {
    return Stream.of(
        Arguments.of("reports.read", 200),
        Arguments.of("reports.write", 403),
        Arguments.of("orders.read", 403)
    );
}

@ParameterizedTest
@MethodSource("reportScopeCases")
void reportEndpointRequiresReadScope(
        String scope,
        int expectedStatus) throws Exception {

    mvc.perform(get("/api/reports")
            .with(jwt().jwt(jwt -> jwt.claim("scope", scope))))
        .andExpect(status().is(expectedStatus));
}
```

Include a positive control with the valid scope and at least one authenticated negative control missing the scope. If an endpoint supports multiple scopes, create individual cases with a clear contract rather than combining them into a hard-to-read test string.

If the app has a custom converter, data-driven tests using `jwt()` should note that the helper constructs authorities using its test mechanism without running the production converter. Use real tokens through a decoder for integration coverage of claim mapping.

## 17. Common Mistakes When Using jwt()

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using `jwt()` to test signatures | The helper does not invoke the decoder to verify tokens | Send a real Bearer token through a decoder |
| Setting `authorities(...)` and concluding scope mapping works | Authorities are assigned directly | Test the converter separately and run a real-token integration test |
| Testing only the valid scope | The rule might accidentally allow any authenticated user | Add an authenticated JWT missing the scope |
| Using `@WithMockUser` when the controller expects a `Jwt` principal | The default principal is not a `Jwt` | Use `jwt()` with the required claims |
| Disabling filters | Requests bypass the security chain | Keep the filter chain enabled in MockMvc |
| Mocking `JwtDecoder` and concluding expired tokens are blocked | The real decoder does not run | Use a real decoder and validator |
| Running only `@SpringBootTest` and concluding the real Bearer flow works | Authentication might still be supplied by the test helper | Send an `Authorization` header with a genuinely signed token |
| Setting `iss`/`aud` on a mock JWT and concluding validators work | Claims are just test data | Send a real token through a decoder with validators |
| Omitting a positive control | The decoder might reject all tokens while tests still pass | Add a valid token that is accepted |
| Confusing scopes with roles | `SCOPE_reports.read` is different from `ROLE_REPORTS` | Use the exact authority produced by the converter/policy |

## 18. Practice Exercise: Resource Server for Partner Reports

An API has the following endpoints:

- `GET /partner/reports` requires `SCOPE_reports.read`.
- `POST /partner/reports/export` requires `SCOPE_reports.export`.
- The `tenant_id` claim restricts data by tenant.
- The `iss` claim must belong to a trusted issuer.
- The `aud` claim must contain `reports-api`.
- Tokens must be unexpired and have a valid signature.

Write the following test groups:

1. **Authorization with jwt():** `reports.read` scope is allowed; `reports.write` gets `403`.
2. **Principal claims:** `/api/me` returns the exact `sub` and tenant built into the JWT fixture.
3. **Tenant policy:** the same scope with a different tenant is rejected when accessing another tenant's report.
4. **Custom converter:** if the app uses `roles` or `groups` claims, unit-test the converter and assert the resulting authorities.
5. **Real authentication:** expired token, invalid signature, wrong issuer, and wrong audience pass through the real decoder and are rejected.
6. **Positive control:** a valid, unexpired token with the right issuer/audience and matching scope is allowed.
7. **CSRF:** if the export endpoint belongs to a session/cookie branch with CSRF, test missing and valid CSRF tokens separately; if it is a stateless Bearer API, document why the policy differs.
8. **Side effects:** a token missing a scope or with the wrong tenant does not invoke the export service, does not create files, and does not emit events.

For each test, clearly note which helper or credential is used, which layers actually execute, and what is **not** proven by that test.

**Completion criteria:** You can use `jwt()` to construct the right principal, claims, and authorities for MockMvc authorization cases, while also knowing when to send a real Bearer token through `JwtDecoder` to verify authentication. Distinguishing these two scopes keeps tests fast and controllable without overstating evidence about resource server security.
