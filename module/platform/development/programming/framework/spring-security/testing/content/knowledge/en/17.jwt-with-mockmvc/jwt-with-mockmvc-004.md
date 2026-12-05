# Explicitly Assigning Authorities per Test Case

> **Chapter:** JWT with MockMvc  
> **Module:** `SPRING_SECURITY_TESTING` — verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications. This lesson focuses on assigning `GrantedAuthority` directly via `jwt().authorities(...)` to test individual authorization decisions with `MockMvc`.

## 1. Purpose of jwt().authorities(...)

A resource server API typically protects endpoints using scopes or authorities mapped from a JWT. For example, `GET /api/reports` requires the `SCOPE_reports.read` authority. When testing this policy, you can construct a mock JWT authentication and assign authorities directly to the request:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

This helps verify specific questions:

- Which authorities are allowed to call an endpoint?
- Which authorities are unrelated and must be rejected?
- How is a request with multiple authorities handled?
- Do rules using `hasAuthority` or `hasRole` match the exact granted strings?
- Does a method protected by `@PreAuthorize` receive the expected authorities?

`jwt().authorities(...)` creates a JWT authentication for the test request and puts the specified list of `GrantedAuthority` instances on that authentication. This isolates the authorization policy from reading claims and converting claims into authorities.

**Scope of evidence:** this helper does not prove that the issuer emitted valid claims, that the production converter mapped them correctly, that a Bearer token has a valid signature, or that a decoder checked expiration. It verifies authorization decisions given the authentication constructed in the test.

## 2. Distinguishing JWT Claims, OAuth2 Scopes, and GrantedAuthority

These three concepts are related but distinct:

| Concept | Role | Example |
|---|---|---|
| JWT claim | Data inside the token payload | `scope = "reports.read"` |
| OAuth2 scope | Permission represented in the token by the issuer | `reports.read` |
| `GrantedAuthority` | Permission Spring Security uses for decisions | `SCOPE_reports.read` |

With the default converter, the `reports.read` scope is typically mapped to the `SCOPE_reports.read` authority. However, when using `jwt().authorities(...)`, a test can grant the final authority directly without setting a scope claim.

**Claim-based:**

```java
mvc.perform(get("/api/reports")
        .with(jwt().jwt(jwt -> jwt
            .subject("partner-42")
            .claim("scope", "reports.read"))))
    .andExpect(status().isOk());
```

**Direct authority assignment:**

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

The first approach is useful when you want to test the helper's default claim-to-authority mapping. The second approach is useful when you only want to test the policy with a known authority. If a test assigns authorities directly and then concludes that the production converter works properly, that conclusion exceeds the test's scope.

## 3. Required Syntax and Imports

The helper is provided by `SecurityMockMvcRequestPostProcessors`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

Commonly used types:

```java
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
```

Assigning a single authority:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

Assigning multiple authorities:

```java
mvc.perform(get("/api/admin/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"),
            new SimpleGrantedAuthority("REPORT_ADMIN"),
            new SimpleGrantedAuthority("TENANT_acme"))))
    .andExpect(status().isOk());
```

The varargs overload accepts one or more `GrantedAuthority` objects. `SimpleGrantedAuthority` is the usual choice when permissions are represented by an exact string.

Match authorities with the actual policy. `REPORT_ADMIN`, `ROLE_REPORT_ADMIN`, and `SCOPE_reports.admin` are three different values; Spring Security does not automatically treat them as equivalent.

## 4. One Request, One Independent Set of Authorities

Each `MockMvc.perform(...)` call can build a different authentication. You do not need to seed multiple users in a database or modify application configuration to vary permissions across cases.

```java
@Test
void readerCanReadReport() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isOk());
}

@Test
void exporterCannotReadReport() throws Exception {
    mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.export"))))
        .andExpect(status().isForbidden());
}
```

Both tests hit the same endpoint and change only the authority. If the policy were loosened from `hasAuthority("SCOPE_reports.read")` to `authenticated()`, the second test would fail because the JWT authentication is still valid but lacks the read scope.

Permission matrix for several endpoints:

| Endpoint | Granted authority | Expected |
|---|---|---|
| `GET /api/reports` | `SCOPE_reports.read` | Allow |
| `GET /api/reports` | `SCOPE_reports.export` | Deny |
| `POST /api/reports/export` | `SCOPE_reports.export` | Allow |
| `POST /api/reports/export` | `SCOPE_reports.read` | Deny |
| `DELETE /api/reports/42` | `REPORT_ADMIN` | Allow if policy permits |
| `DELETE /api/reports/42` | `TENANT_acme` | Deny if tenant authority does not imply delete permission |

Do not grant a broad authority like `ADMIN` to every test just to get requests past the controller. Each case should express the minimal permissions required.

## 5. Combining Subject, Claims, and Authorities

You can customize subject/claims while also assigning authorities directly. This is useful when the controller or service reads claims while authorization matchers inspect authorities.

```java
mvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(jwt -> jwt
                .subject("partner-42")
                .claim("tenant_id", "acme")
                .claim("partner_type", "reseller"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"),
                new SimpleGrantedAuthority("TENANT_acme"))))
    .andExpect(status().isOk());
```

This request has:

- Subject `partner-42`.
- Custom claim `tenant_id = acme`.
- Two authorities: `SCOPE_reports.read` and `TENANT_acme`.

HTTP rules can check the scope authority; service policies can inspect the tenant claim or principal. Once `authorities(...)` is called, the authentication's authority set is fixed to the specified list. Do not assume scopes inside claims will automatically be added as well.

If the goal is to test the converter reading the `scope` claim, omit `authorities(...)` and let the default converter perform the mapping.

## 6. Matching ROLE_, SCOPE_, and Custom Authorities

Spring Security compares authorities as strings. Common prefixes are not automatically equivalent:

| Policy | Required authority | Test value |
|---|---|---|
| `hasAuthority("REPORT_ADMIN")` | `REPORT_ADMIN` | `REPORT_ADMIN` |
| `hasRole("ADMIN")` | Typically `ROLE_ADMIN` | `ROLE_ADMIN` |
| `hasAuthority("SCOPE_reports.read")` | `SCOPE_reports.read` | `SCOPE_reports.read` |
| `hasAuthority("TENANT_acme")` | `TENANT_acme` | `TENANT_acme` |

Example configuration:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .requestMatchers("/api/reports/**")
        .hasAuthority("SCOPE_reports.read")
    .anyRequest().denyAll()
)
```

Corresponding tests:

```java
mvc.perform(get("/api/admin/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("ROLE_ADMIN"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/reports/42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

If you grant `ADMIN` in the first test, `hasRole("ADMIN")` will not match the default `ROLE_` prefix. If the application customizes `GrantedAuthorityDefaults`, use the application's actual prefix.

A `reports.read` scope becomes `SCOPE_reports.read` under the default converter; it does not automatically become `ROLE_REPORTS_READ`.

## 7. Testing Authenticated Users Missing Permissions

An authorization denial case should be clearly distinguished from an authentication failure. `jwt()` creates a mock JWT authentication; when authorities are insufficient, the request is typically rejected with `403` per the API contract.

```java
@Test
void authenticatedPartnerWithoutReadScopeIsForbidden()
        throws Exception {

    mvc.perform(get("/api/reports")
            .with(jwt()
                .jwt(jwt -> jwt.subject("partner-42"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
        .andExpect(status().isForbidden())
        .andExpect(authenticated().withUsername("partner-42")
            .withAuthorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")));
}
```

The `authenticated()` matcher confirms the request has an authentication with the constructed subject and authorities. It does not prove a password or real Bearer token was verified.

Distinguish the scenarios:

- Missing or invalid token: usually `401` per contract.
- Valid JWT authentication present, but missing required authority: usually `403`.
- Applications may customize the entry point, access-denied handler, or return `404` to hide resources; expected status codes must match the actual contract.

Do not name a missing-authority test `invalidJwtIsRejected`. The token in this test is not being validated as invalid; the request is rejected due to authorization.

## 8. Asserting Authorities in MockMvc Results

You can assert the exact set of authorities attached to the request:

```java
mvc.perform(get("/api/reports")
        .with(jwt()
            .jwt(jwt -> jwt.subject("partner-42"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"),
                new SimpleGrantedAuthority("TENANT_acme"))))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("partner-42")
        .withAuthorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"),
            new SimpleGrantedAuthority("TENANT_acme")));
```

This assertion catches mistakes such as assigning the wrong role, scope, or tenant authority. If a test gets an unexpected `403`, check:

1. Does the authority match the exact string required by the policy?
2. Does the rule use `hasRole` or `hasAuthority`?
3. Is a `ROLE_` or `SCOPE_` prefix missing or duplicated?
4. Did the request match an earlier matcher?
5. Does method security or an owner/tenant policy impose additional conditions?

Authentication matchers only observe the security context during the test request. They do not replace decoder or authentication provider checks.

## 9. Creating Per-Role Helpers for Test Cases

When many tests share the same permission set, a small helper reduces repetition while keeping granted permissions explicit.

```java
private static RequestPostProcessor jwtAs(
        String subject,
        String... authorities) {

    GrantedAuthority[] granted =
        Arrays.stream(authorities)
            .map(SimpleGrantedAuthority::new)
            .toArray(GrantedAuthority[]::new);

    return jwt()
        .jwt(jwt -> jwt.subject(subject))
        .authorities(granted);
}
```

Using the helper:

```java
mvc.perform(get("/api/reports")
        .with(jwtAs("partner-42", "SCOPE_reports.read")))
    .andExpect(status().isOk());

mvc.perform(get("/api/reports")
        .with(jwtAs("partner-99", "SCOPE_reports.export")))
    .andExpect(status().isForbidden());
```

You can define policy-named helpers:

```java
private static RequestPostProcessor reportReader(String subject) {
    return jwtAs(subject, "SCOPE_reports.read");
}

private static RequestPostProcessor reportExporter(String subject) {
    return jwtAs(subject, "SCOPE_reports.export");
}
```

Avoid a generic `authenticatedUser()` helper that automatically grants every authority. Overly broad helpers prevent tests from detecting endpoints that accidentally require excessive permissions or have overly permissive policies.

## 10. Data-Driven Tests for Authority Matrices

`@ParameterizedTest` helps verify multiple authority sets against the same rule:

```java
static Stream<Arguments> reportReadCases() {
    return Stream.of(
        Arguments.of(
            "reader",
            List.of("SCOPE_reports.read"),
            200),
        Arguments.of(
            "exporter",
            List.of("SCOPE_reports.export"),
            403),
        Arguments.of(
            "order-reader",
            List.of("SCOPE_orders.read"),
            403),
        Arguments.of(
            "admin",
            List.of("ROLE_ADMIN"),
            403)
    );
}

@ParameterizedTest(name = "{0} -> {2}")
@MethodSource("reportReadCases")
void reportEndpointRequiresReadAuthority(
        String subject,
        List<String> authorities,
        int expectedStatus) throws Exception {

    GrantedAuthority[] granted = authorities.stream()
        .map(SimpleGrantedAuthority::new)
        .toArray(GrantedAuthority[]::new);

    mvc.perform(get("/api/reports")
            .with(jwt()
                .jwt(jwt -> jwt.subject(subject))
                .authorities(granted)))
        .andExpect(status().is(expectedStatus));
}
```

This example assumes the endpoint only requires `SCOPE_reports.read` and has no special rule for admins. If admins are allowed to read, both the policy and the test must explicitly express that permission.

Each row should vary only one meaningful condition. If subject, tenant, authorities, and resource ID all change at once, a denial status becomes difficult to explain.

## 11. Using authorities in @WebMvcTest

`@WebMvcTest` can verify controllers and request authorization inside an MVC slice. Load the real security configuration for the route and keep filters active.

```java
@WebMvcTest(ReportController.class)
@Import(ApiSecurityConfiguration.class)
class ReportAuthorityMvcTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportService reports;

    @Test
    void readerCanReachController() throws Exception {
        when(reports.read()).thenReturn("report-acme");

        mvc.perform(get("/api/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("report-acme"));

        verify(reports).read();
    }

    @Test
    void unrelatedAuthorityCannotReachController() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isForbidden());

        verifyNoInteractions(reports);
    }
}
```

The example uses `@MockitoBean` on Spring Framework versions that support it; older projects may use the corresponding mock bean annotation. The service is mocked because the test focuses on request authorization; the filter chain and matchers must remain real.

Do not use `@AutoConfigureMockMvc(addFilters = false)` in this test. If the slice requires a `JwtDecoder` bean to initialize the resource server configuration, provide a test/mock bean when requests use `jwt()`; doing so does not turn the test into a decoder test.

## 12. Using authorities in @SpringBootTest

When a broader application context is needed, use `@SpringBootTest` and `@AutoConfigureMockMvc`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorityIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readAuthorityIsAllowed() throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.read"))))
            .andExpect(status().isOk());
    }

    @Test
    void exportOnlyAuthorityIsDeniedForReadEndpoint()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_reports.export"))))
            .andExpect(status().isForbidden());
    }
}
```

This is an application-context integration test, though authentication is still mocked. It can prove that the loaded filter chain, controller, and beans enforce authorities properly when requests pass through them. It does not prove that the Bearer header, decoder, or production converter process real tokens.

## 13. Using authorities with Method Security

`jwt().authorities(...)` can also test services protected by `@PreAuthorize` if requests pass through a controller calling the real service bean.

Example:

```java
@Service
class RefundService {

    @PreAuthorize("hasAuthority('PAYMENT_REFUND')")
    public String refund(Long paymentId) {
        return "refund-" + paymentId;
    }
}
```

HTTP test:

```java
@Test
void refundAuthorityCanCallService() throws Exception {
    mvc.perform(post("/api/payments/42/refund")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("PAYMENT_REFUND")))
            .with(csrf()))
        .andExpect(status().isOk());
}

@Test
void reportReadCannotRefund() throws Exception {
    mvc.perform(post("/api/payments/42/refund")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")))
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

These tests only verify method security if:

- `@EnableMethodSecurity` is enabled.
- `RefundService` is a real Spring bean.
- The controller calls that bean through its proxy.
- Valid CSRF is supplied if required by the endpoint/session policy.
- Downstream dependencies are verified to confirm denied requests cause no side effects.

If testing the service directly, inject the Spring-managed bean and call it through its proxy; do not instantiate the service with `new` and do not mock the service itself.

## 14. Direct Assignment vs. Converter Overload

`JwtRequestPostProcessor` can accept directly assigned authorities or a converter that derives authorities from the JWT.

**Direct assignment:**

```java
.with(jwt().authorities(
    new SimpleGrantedAuthority("SCOPE_reports.read")))
```

This sets the explicit authority set for the test case and skips claim mapping.

**Supplying a converter:**

```java
.with(jwt().authorities(new JwtGrantedAuthoritiesConverter()))
```

The converter overload is useful when you want to test the post-processor using a specific converter. However, if the goal is to verify that the production converter bean configured on the resource server is actually used, passing a new converter in the test does not prove the production bean is wired into the chain.

For a custom converter, maintain three layers of tests:

1. Converter unit tests taking a JWT fixture and returning expected authorities.
2. Authorization tests using direct authorities to isolate the policy.
3. Real Bearer token integration tests through the production decoder and converter to verify wiring.

## 15. What Direct Authority Assignment Does Not Prove

| What you want to prove | Is direct assignment enough? | Additional evidence needed |
|---|---|---|
| Matcher requires the right authority | Yes | Allow/deny pair |
| Method security checks the right authority | Yes, if invoked via real proxy | Method security test |
| Controller reads subject or claims | Can combine with `jwt().jwt(...)` | Principal/response assertions |
| Scope claim becomes `SCOPE_` | No | Claim-driven test and converter test |
| Custom role claim is mapped | No | Custom converter unit test |
| Bearer header is parsed | No | `Authorization` header through the filter chain |
| JWT signature is valid | No | Real decoder and token signed with a test key |
| `iss`/`aud`/`exp` are verified | No | Real validators with corresponding tokens |
| Token revocation/introspection | No | Real introspection/revocation integration test |
| User exists in the database | No | User store/authentication provider test |
| Password is valid/invalid | No | Credentials through authentication provider |

A test named `invalidJwtIsRejected` that uses `jwt().authorities(...)` is not an invalid-token test. The helper already supplied authentication to the request; the test is exercising authorization.

## 16. Common Mistakes When Assigning Authorities

| Mistake | Consequence | Fix |
|---|---|---|
| Using `reports.read` instead of `SCOPE_reports.read` | Default matcher fails to match | Assign the authority with the right prefix |
| Using `ROLE_ADMIN` for `hasAuthority("ADMIN")` | String mismatch | Match the policy string exactly |
| Using `ADMIN` for `hasRole("ADMIN")` | Missing default role prefix | Assign `ROLE_ADMIN` |
| Assigning authorities directly and concluding the converter works | Skips claim mapping | Use claim-driven tests and converter tests |
| Testing only sufficient permissions | Policy may widen silently while tests pass | Add unrelated authorities |
| Granting every permission in a shared helper | Tests miss overly broad permissions | Create per-role/per-policy helpers |
| Using `jwt()` to test passwords/signatures | Authentication mechanism never runs | Real credentials/tokens through provider/decoder |
| Disabling filters in MockMvc | Bypasses request authorization | Keep the real filter chain |
| Mocking a service with `@PreAuthorize` | Method-security interceptor never runs | Use the real service bean |
| Skipping side-effect checks | Writes or gateway calls might still execute | Verify collaborators and data state |

## 17. Practice Exercise: Authority Matrix for the Reports API

A resource server has the following endpoints:

- `GET /api/reports` requires `SCOPE_reports.read`.
- `POST /api/reports/export` requires `SCOPE_reports.export`.
- `DELETE /api/reports/{id}` requires `REPORT_ADMIN`.
- `GET /api/tenant/reports` requires `SCOPE_reports.read` and an appropriate tenant authority.
- `ReportExportService.export()` is protected by `@PreAuthorize("hasAuthority('SCOPE_reports.export')")`.

Write tests for:

1. Assign `SCOPE_reports.read` and verify GET reports is allowed.
2. Assign `SCOPE_reports.export` and verify GET reports is denied.
3. Assign `SCOPE_reports.export` and verify POST export is allowed.
4. Assign `SCOPE_reports.read` and verify POST export is denied.
5. Assign `REPORT_ADMIN` and verify DELETE is allowed.
6. Assign `ROLE_ADMIN` without `REPORT_ADMIN` and verify the outcome per policy.
7. Assign the right scope but wrong tenant authority and verify the tenant endpoint is denied.
8. Combine subject/tenant claims with direct authorities to test principal and resource policies.
9. Call the protected method through a Spring proxy with sufficient and insufficient authorities.
10. Add a separate converter test proving claim-to-authority mapping; explain why direct assignment cannot replace it.
11. Add real tokens through a decoder to verify signature, issuer, audience, and expiration if those are within verification scope.

For each test, record the assigned authorities, expected rule, status, which service is invoked, and what the test does not prove.

**Completion criteria:** You can accurately assign one or more `GrantedAuthority` instances per JWT request in MockMvc, write clear allow/deny pairs, match `ROLE_`/`SCOPE_` prefixes accurately, and use security context assertions to verify the principal. At the same time, you know when direct assignment is appropriate for isolating authorization and when claim converters or decoders must be verified with separate tests.
