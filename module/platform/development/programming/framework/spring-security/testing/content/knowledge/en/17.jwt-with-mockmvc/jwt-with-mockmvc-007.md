# Testing Business Claims Like `tenantId` or `userId`

In the **JWT with MockMvc** chapter of **SPRING_SECURITY_TESTING**, the goal is to verify that a Servlet application using Spring Security actually allows or denies HTTP requests based on the caller's identity and permissions. Beyond `sub`, `scope`, or `roles`, JWTs often carry business-specific claims such as `tenantId` (tenant/customer) and `userId` (internal user). An endpoint that returns the right data for a logged-in user can still be severely broken if it accepts data belonging to another tenant or user.

This lesson explains how to construct a mock JWT using **`spring-security-test` and `MockMvc`**, how to wire claim checks into a real authorization policy, how to write two-way **allow/deny** tests, and the boundary between authorization testing and signature, expiration, or issuer verification.

## 1. Distinguishing Authentication, Technical Permissions, and Business Permissions

Consider the API:

- `GET /api/tenants/{tenantId}/reports`: only members of the matching tenant may read reports.
- `GET /api/users/{userId}/profile`: only the user owning the matching profile may read it.

Once trusted by the system, a JWT might have an illustrative payload like:

```json
{
  "sub": "login-42",
  "scope": "reports.read",
  "tenantId": "tenant-a",
  "userId": "user-42"
}
```

Meaning of the different verification layers:

| Layer | Question to answer | Example outcome |
| --- | --- | --- |
| Authentication | Does the request have an authenticated identity? | No Bearer token → usually `401 Unauthorized` in a resource server configuration |
| Technical permission | Does the identity have the required authority/scope? | Missing `SCOPE_reports.read` → `403 Forbidden` |
| Tenant permission | Does the `tenantId` claim match the accessed tenant? | JWT `tenant-a`, URL `tenant-b` → `403 Forbidden` |
| User permission | Does the `userId` claim match the resource owner? | JWT `user-42`, URL `user-99` → `403 Forbidden` |
| Data scoping | Does the query actually retrieve only records of the authorized tenant/user? | Fetch document by **both** `tenantId` and `documentId` |

**An authenticated request does not automatically mean permission to view every resource.** Testing only with `@WithMockUser` or asserting HTTP `200` for one logged-in user will not catch cross-tenant bypass bugs. Likewise, do not assume `sub` equals `userId`: they are two separate claims unless the system's token contract defines them to be identical.

In the examples below, `tenantId` and `userId` are defined as **non-empty, case-sensitive strings that must match the path value exactly**. Real systems may use UUIDs, integers, or multi-tenant memberships; convert and verify according to the actual contract rather than forcing this example's rules onto every project.

## 2. What Does `jwt()` Test in MockMvc?

With the `spring-security-test` test dependency, the syntax is:

```java
mockMvc.perform(get("/api/tenants/{tenantId}/reports", "tenant-a")
        .with(jwt().jwt(builder -> builder
                .claim("tenantId", "tenant-a")
                .claim("userId", "user-42"))))
    .andExpect(status().isOk());
```

`jwt()` is `SecurityMockMvcRequestPostProcessors.jwt()`. It constructs a `Jwt` object and supplies a `JwtAuthenticationToken` in the test request's security context. This lets the application run rules such as `authorizeHttpRequests`, `@PreAuthorize`, and logic reading `Authentication`/`Jwt` with the specified claims.

Conditions for meaningful results:

1. `MockMvc` must be attached to the Spring Security filter chain. With Spring Boot, `@SpringBootTest` + `@AutoConfigureMockMvc` is one option; with manually built `MockMvcBuilders`, apply `springSecurity()` and configure an appropriate context.
2. If testing `@PreAuthorize`, the application must enable method security (such as `@EnableMethodSecurity`) and invoke controllers/services through Spring proxies.
3. Tests must go through real endpoints and assert both **status** and important data/side effects when relevant; pure method tests do not verify HTTP behavior.

**Important limitation:** `.with(jwt())` does not send a signed/encoded Bearer JWT through the authentication decoding pipeline. It does not verify signatures, `iss`, `aud`, `exp`, `nbf`, JWKs, `JwtDecoder`, or claim mapping from the token issuer. A test can supply a claim that a real token would never be issued with. To test the Bearer token path, send an `Authorization: Bearer ...` header and control or integrate `JwtDecoder`; to verify signature/issuer/audience, run decoder tests with proper validation configuration.

## 3. A Sample Testable Authorization Policy

To clarify expected behavior, suppose a Spring Security Servlet application configures a JWT resource server and method security:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}));
        return http.build();
    }
}
```

This sample configuration assumes the application already provides a `JwtDecoder` or the properties needed for the resource server to create the decoder bean. If the test context has no decoder, configure a corresponding test bean/strategy so it starts; `.with(jwt())` does not remove the requirement to initialize the filter chain.

**Isolating the authorization decision into a dedicated component:** read the claim as an `Object` and accept only a non-empty string of the exact type. This clarifies cases where a token is missing the claim or has an unexpected data type.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.stereotype.Component;

@Component("claimGuard")
class ClaimGuard {

    public boolean hasTenant(Authentication authentication, String expectedTenantId) {
        return matchesClaim(authentication, "tenantId", expectedTenantId);
    }

    public boolean isUser(Authentication authentication, String expectedUserId) {
        return matchesClaim(authentication, "userId", expectedUserId);
    }

    private boolean matchesClaim(
            Authentication authentication, String claimName, String expected) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            return false;
        }
        Object actual = jwtAuth.getToken().getClaims().get(claimName);
        return actual instanceof String value
                && !value.isBlank()
                && expected != null
                && !expected.isBlank()
                && value.equals(expected);
    }
}
```

Example controller applying both policies:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ResourceController {

    @GetMapping("/api/tenants/{tenantId}/reports")
    @PreAuthorize("@claimGuard.hasTenant(authentication, #tenantId)")
    public String report(@P("tenantId") @PathVariable String tenantId) {
        return "tenant:" + tenantId;
    }

    @GetMapping("/api/users/{userId}/profile")
    @PreAuthorize("@claimGuard.isUser(authentication, #userId)")
    public String profile(@P("userId") @PathVariable String userId) {
        return "user:" + userId;
    }
}
```

`@P("tenantId")` and `@P("userId")` help Spring Security resolve parameter names in SpEL expressions `#tenantId`, `#userId` without depending entirely on compiler-generated parameter metadata. In real applications, controller methods typically call services/repositories instead of returning sample strings.

Two rules to keep right:

- The `tenantId` claim must be verified at the **access boundary**; never accept a client-supplied header like `X-Tenant-Id` or query parameter in place of the verified tenant identity unless an explicit delegation mechanism exists.
- If an endpoint is `/tenants/{tenantId}/documents/{documentId}`, after confirming the URL tenant matches the JWT, the service must still query the document by both `tenantId` and `documentId`. Checking only the URL while ignoring the actual record's tenant can leak data across tenants.

## 4. Writing MockMvc Tests for Business Claims

Below is a JUnit 5 test suite using Spring Boot, `MockMvc`, and `jwt()`. Static imports and test code follow Spring Security Servlet conventions. The example assumes `ResourceController`, `ClaimGuard`, and `SecurityConfig` above are part of the application's component scan and the test context starts cleanly.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class BusinessClaimAuthorizationTest {

    private static final String REPORT_URL = "/api/tenants/{tenantId}/reports";
    private static final String PROFILE_URL = "/api/users/{userId}/profile";

    @Autowired
    MockMvc mockMvc;

    @Test
    void matchingTenant_canReadReport() throws Exception {
        mockMvc.perform(get(REPORT_URL, "tenant-a")
                .with(jwt().jwt(token -> token
                        .claim("tenantId", "tenant-a")
                        .claim("userId", "user-42"))))
            .andExpect(status().isOk())
            .andExpect(content().string("tenant:tenant-a"));
    }

    @Test
    void differentTenant_isForbidden() throws Exception {
        mockMvc.perform(get(REPORT_URL, "tenant-b")
                .with(jwt().jwt(token -> token
                        .claim("tenantId", "tenant-a"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void missingTenantId_isForbidden() throws Exception {
        mockMvc.perform(get(REPORT_URL, "tenant-a")
                .with(jwt()))
            .andExpect(status().isForbidden());
    }

    @Test
    void emptyTenantId_isForbidden() throws Exception {
        mockMvc.perform(get(REPORT_URL, "tenant-a")
                .with(jwt().jwt(token -> token.claim("tenantId", ""))))
            .andExpect(status().isForbidden());
    }

    @Test
    void wrongTypeTenantId_isForbidden() throws Exception {
        mockMvc.perform(get(REPORT_URL, "tenant-a")
                .with(jwt().jwt(token -> token.claim("tenantId", 123))))
            .andExpect(status().isForbidden());
    }

    @Test
    void matchingUserId_canReadProfile() throws Exception {
        mockMvc.perform(get(PROFILE_URL, "user-42")
                .with(jwt().jwt(token -> token
                        .subject("login-identifier")
                        .claim("userId", "user-42"))))
            .andExpect(status().isOk())
            .andExpect(content().string("user:user-42"));
    }

    @Test
    void differentUserId_isForbidden() throws Exception {
        mockMvc.perform(get(PROFILE_URL, "user-99")
                .with(jwt().jwt(token -> token.claim("userId", "user-42"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void missingUserId_evenWithSub_isForbidden() throws Exception {
        mockMvc.perform(get(PROFILE_URL, "user-42")
                .with(jwt().jwt(token -> token.subject("user-42"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void unauthenticated_requiresAuthentication() throws Exception {
        mockMvc.perform(get(REPORT_URL, "tenant-a"))
            .andExpect(status().isUnauthorized());
    }
}
```

The final test expects `401` per the sample resource server `SecurityConfig`. If a real application has multiple `SecurityFilterChain`s, form login, custom entry points, or different exception handling, the status may differ and must follow the application's HTTP contract. For **authenticated** requests whose claims fail the policy above, `@PreAuthorize` denies with `403` by default.

Key observations in these tests:

- `matchingTenant_canReadReport` proves the right claim passes both the filter chain and method security to reach the controller.
- `differentTenant_isForbidden` directly verifies cross-tenant risk, even when the mock JWT represents a valid user.
- `missingTenantId_isForbidden` ensures "authenticated" status never defaults to accepting a missing claim.
- `wrongTypeTenantId_isForbidden` checks that out-of-contract data types are rejected before comparison rather than relying on implicit type coercion.
- `missingUserId_evenWithSub_isForbidden` guarantees the codebase does not silently substitute `sub` for `userId`. If business rules intentionally define `userId = sub`, adjust both the policy and tests accordingly.

## 5. Minimum Scenario Table to Avoid Missing Branches

For the sample policy above, we have the test matrix:

| Request | JWT claim | Expected |
| --- | --- | --- |
| `GET /api/tenants/tenant-a/reports` | `tenantId = tenant-a` | `200` |
| `GET /api/tenants/tenant-b/reports` | `tenantId = tenant-a` | `403` |
| `GET /api/tenants/tenant-a/reports` | No `tenantId` | `403` |
| `GET /api/tenants/tenant-a/reports` | `tenantId = ""` | `403` |
| `GET /api/tenants/tenant-a/reports` | `tenantId = 123` (number) | `403` |
| `GET /api/users/user-42/profile` | `userId = user-42` | `200` |
| `GET /api/users/user-99/profile` | `userId = user-42` | `403` |
| `GET /api/users/user-42/profile` | Only `sub = user-42` | `403` per sample policy |
| `GET /api/tenants/tenant-a/reports` | Unauthenticated | `401` per sample resource server |

In projects using UUID object IDs or users granted access to **multiple tenants**, replace the "string equality" test with corresponding scenarios. For example, if the `tenantIds` claim is a list, distinguish **matching element**, **empty list**, **non-matching elements**, **wrong-type claim**, and **absent claim**. Never treat a comma-delimited string or list as valid unless the token issuer defines that schema.

## 6. Combining Claims with Authorities/Scopes

A real endpoint often requires **both the right tenant and the right permission**, such as report-reading scope. You can add conditions:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_reports.read') "
    + "and @claimGuard.hasTenant(authentication, #tenantId)"
)
```

In that case, tests must cover at least two dimensions: permitted authority but wrong tenant; right tenant but missing authority. With `jwt()`, you can set authorities explicitly:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/api/tenants/{tenantId}/reports", "tenant-b")
        .with(jwt()
            .jwt(token -> token.claim("tenantId", "tenant-a"))
            .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isForbidden());
```

This is the **right scope but wrong tenant** case, which must still return `403`. Similarly, having the right `tenantId` without `SCOPE_reports.read` must return `403` under the updated expression.

**Note on authorities:** using `.authorities(...)` assigns authorities directly on the mock `JwtAuthenticationToken`. It does not prove that the application's converter from `scope`, `scp`, or `roles` to `GrantedAuthority` works properly. If production uses a custom `JwtAuthenticationConverter`, write separate converter tests or tests exercising the real Bearer token and converter path.

## 7. Verifying the Full JWT Pipeline When Needed

Look at the test goal before choosing your tool:

| Goal | Appropriate tool/strategy |
| --- | --- |
| Does `@PreAuthorize` read `tenantId`/`userId` properly? | `MockMvc` + `.with(jwt())` + controller/service with Spring Security |
| Are unauthenticated requests blocked? | `MockMvc` without `jwt()`, running the real filter chain |
| How is a Bearer token request decoded and converted into `Authentication`? | `Authorization: Bearer ...` header, `JwtDecoder` test double or test harness |
| Are tampered signatures, wrong `iss`/`aud`, or expired JWTs rejected? | Real decoder/validation configuration tests with matching tokens |
| Are token claims mapped to the right authorities? | Test `JwtAuthenticationConverter` or test requests through the real converter |
| Can real data be queried across tenants? | Integration test controller → service → repository with data from at least two tenants |

For instance, to prove that a Bearer header passes through the authentication mechanism, a test takes the form:

```java
mockMvc.perform(get("/api/tenants/{tenantId}/reports", "tenant-a")
        .header("Authorization", "Bearer test-token"))
    .andExpect(status().isOk());
```

For this assertion to pass, configure the test `JwtDecoder` to decode `test-token` into a `Jwt` with `tenantId = tenant-a` (or use a valid signed token with real issuer/JWK config). **Do not also attach `.with(jwt())` to that test**, as it injects mock authentication directly into the request and obscures whether the Bearer token path actually ran. Even if you only mock `JwtDecoder.decode(...)`, the test verifies how the filter chain consumes the decoder result; it still does not prove cryptographic signature checking with a real key.

## 8. Common Mistakes When Testing Claims

**Using `@WithMockUser` to test `Jwt` claims.** `@WithMockUser` creates username/password-style mock authentication for many Spring Security cases, but does not supply a `JwtAuthenticationToken` with business claims. If code expects `JwtAuthenticationToken`, use `jwt()` or build the matching authentication in the test.

**Testing only the valid claim without testing denial branches.** A single `200` test cannot prove tenant isolation. Include at least one test from a different tenant and one with a missing claim; add wrong-type tests if the policy relies on unnormalized token data.

**Testing only the service with a hand-passed `tenantId` string.** That fails to verify whether the controller and filter chain actually extract the claim from Spring Security. Combine HTTP tests with policy or service tests when logic is complex.

**Treating business claims the same as client-supplied data.** A `tenantId` in a body, path, or header can be sent arbitrarily. Only after a token is verified and the policy matches it against the target resource is access justified.

**Returning the right denial status while still causing side effects.** For mutating operations like `POST /api/tenants/{tenantId}/payments`, besides asserting `403`, confirm the repository/service does not write records, emit events, or call external systems. If CSRF is enabled, supply a valid CSRF token in the test so CSRF errors are not mistaken for claim errors, e.g., `.with(csrf())` from `spring-security-test`.

**Assuming `jwt()` checks for forged tokens.** It is a post-authentication identity mocking tool, not a cryptographic verifier. Add decoder/JWK/issuer/audience/expiry tests matching your real token issuance setup.

**Checking `tenantId` only in the URL.** For APIs fetching by `documentId` or `reportId`, enforce the tenant constraint in data queries too, such as `findByTenantIdAndId(tenantId, documentId)`. Returning `404` instead of `403` to limit resource existence disclosure is an API contract decision; tests must reflect that policy consistently.

## 9. Checklist When Completing Tests

- Know exactly which claim is the source of permission, its data type (`String`/UUID/list), and the matching rule against the resource.
- `MockMvc` actually executes Spring Security; if `@PreAuthorize` is used, method security is enabled.
- Every business claim has both **allow** and **deny** test pairs.
- Cases cover absent, empty, wrong-type, and valid-but-non-matching claims.
- If the endpoint requires scopes/roles, both technical permissions and tenant/user permissions are tested.
- Clearly distinguish `401` unauthenticated from `403` authenticated-but-unauthorized, accounting for custom system handlers.
- For mutating APIs or multi-tenant data, verify **side effects** and data query boundaries.
- Maintain separate tests for the decoder, converter, and Bearer flow when coverage of real JWT handling is required, instead of inferring it from `.with(jwt())`.

**Expected outcome:** a mock JWT with valid `tenantId`/`userId` is granted access only within its proper business scope; any case with missing claims, wrong values, or wrong types is deterministically rejected. `MockMvc` together with `spring-security-test` verifies HTTP and authorization decisions for Servlet applications; cryptographic verification of tokens belongs in another appropriate test layer.
