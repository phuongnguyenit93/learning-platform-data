# When Direct Authority Assignment Bypasses the Application's Authority Converter

When testing JWTs with `MockMvc` and `spring-security-test`, `.with(jwt().authorities(...))` is very convenient: the test puts a list of `GrantedAuthority` instances directly into the authentication object. For that very reason, however, the test can **bypass the JWT authority converter that the application actually configures**. A green test does not necessarily prove that claims inside a JWT are mapped to the right authorities when a real request passes through the OAuth2 Resource Server.

This lesson belongs to the **JWT with MockMvc** section of the `SPRING_SECURITY_TESTING` module, focusing on spotting and avoiding this testing pitfall in Servlet applications. We will compare three layers: direct mock authentication, isolated converter testing, and testing via `Authorization: Bearer ...` with a mocked `JwtDecoder`. These boundary distinctions are also useful when designing JWT/OAuth2 and authorization tests on larger systems; `WebTestClient` uses the corresponding tools when the application is Reactive.

## 1. Scenario: Permissions Live in a Custom Application Claim

Suppose an invoice approval API requires the exact authority `PERM_invoices.approve`. The identity provider issues JWTs with a `permissions` claim:

```json
{
  "sub": "lan",
  "permissions": ["invoices.read", "invoices.approve"],
  "scope": "profile"
}
```

The application wants to transform each entry in `permissions` into a `GrantedAuthority` prefixed with `PERM_`, for example `invoices.approve` → `PERM_invoices.approve`. This is an **application-specific rule**, different from Spring Security's default: `JwtGrantedAuthoritiesConverter` normally reads `scope`/`scp` and creates authorities prefixed with `SCOPE_`.

We need to verify two separate things:

1. **Mapping:** a JWT carrying `permissions = ["invoices.approve"]` actually produces `PERM_invoices.approve`; a JWT lacking that permission does not produce it.
2. **Integration:** the Resource Server configuration actually uses this converter when requests go through `BearerTokenAuthenticationFilter`, and then enforces the authority at the endpoint.

If a test places `PERM_invoices.approve` directly into the SecurityContext, it has **assumed item 1 is true** and has not verified item 2.

## 2. Two Very Different Authentication Paths

```mermaid
flowchart TD
    A[MockMvc POST /api/invoices/42/approve] --> B{How Authentication is created}
    B -- "with(jwt().authorities(...))" --> C[Test grants GrantedAuthority directly]
    C --> H[AuthorizationFilter checks permission]
    B -- "Authorization: Bearer token" --> D[BearerTokenAuthenticationFilter]
    D --> E[JwtDecoder decodes token]
    E --> F[JwtAuthenticationProvider]
    F --> G[Application's JwtAuthenticationConverter]
    G --> H
    H --> I{Has PERM_invoices.approve?}
    I -- No --> J[403 Forbidden]
    I -- Yes --> K[Controller executes business logic]
```

**Shortcut – `jwt()` from `spring-security-test`:** `SecurityMockMvcRequestPostProcessors.jwt()` attaches a mock `JwtAuthenticationToken` to the request. When calling `.authorities(...)`, the test decides upfront which authorities are granted. It **does not require** `JwtDecoder` to decode a token and **does not automatically invoke** the `JwtAuthenticationConverter` wired into the Resource Server.

**Real HTTP path – Bearer header:** When a request carries `Authorization: Bearer ...` and passes through the Resource Server `SecurityFilterChain`, `BearerTokenAuthenticationFilter` extracts the token, `JwtAuthenticationProvider` invokes `JwtDecoder`, and then uses `JwtAuthenticationConverter` to construct the `Authentication` for authorization.

One subtle point: even `jwt().jwt(jwt -> jwt.claim("permissions", ...))`, **without explicitly specifying authorities**, still does not prove the application's custom converter is used. The test post-processor uses its own default authority-building strategy; a custom `permissions` claim normally will not be interpreted according to your production configuration. Simply passing the right claim is not enough to test converter wiring.

## 3. Resource Server Configuration Using a Custom Authority Converter

To see the difference, let us create a Spring Boot Servlet example with `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-web`, `spring-boot-starter-test`, and `spring-security-test`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfig {

    @Bean
    JwtAuthenticationConverter invoiceJwtConverter() {
        JwtGrantedAuthoritiesConverter authorities =
                new JwtGrantedAuthoritiesConverter();
        authorities.setAuthoritiesClaimName("permissions");
        authorities.setAuthorityPrefix("PERM_");

        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(authorities);
        return converter;
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            JwtAuthenticationConverter invoiceJwtConverter
    ) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.POST,
                                "/api/invoices/*/approve")
                        .hasAuthority("PERM_invoices.approve")
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth2 -> oauth2
                        .jwt(jwt -> jwt
                                .jwtAuthenticationConverter(
                                        invoiceJwtConverter)))
                .build();
    }
}
```

Here we intentionally retain the default CSRF configuration so tests can verify authorization independently. Every `POST` in the test examples includes `.with(csrf())`. For APIs that accept only bearer tokens and do not use cookie authentication, a project may configure CSRF differently; test your actual configuration so CSRF failures are not mistaken for authorization failures.

Illustrative controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Service
class InvoiceApprovalService {
    public void approve(String invoiceId) {
        // In a real application: confirm invoice, write DB, emit events...
    }
}

@RestController
@RequestMapping("/api/invoices")
class InvoiceController {
    private final InvoiceApprovalService approvalService;

    InvoiceController(InvoiceApprovalService approvalService) {
        this.approvalService = approvalService;
    }

    @PostMapping("/{id}/approve")
    ResponseEntity<Void> approve(@PathVariable String id) {
        approvalService.approve(id);
        return ResponseEntity.noContent().build();
    }
}
```

In this setup, authorization is checked **at the HTTP configuration layer** via `authorizeHttpRequests`. Because the test focuses on the converter and HTTP authorization, mocking `InvoiceApprovalService` to confirm the controller was reached is appropriate. If instead you test `@PreAuthorize` placed on the service itself, keep the service as a real Spring bean and mock only its downstream dependencies; mocking a secured service hides the method-security interceptor.

## 4. Why a Test Assigning Authorities Directly Can Pass Falsely

Consider a JWT that only has read permission, yet the test grants approval authority via `.authorities(...)`:

```java
import java.util.List;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

Jwt readOnlyJwt = Jwt.withTokenValue("read-only")
        .header("alg", "RS256")
        .subject("lan")
        .claim("permissions", List.of("invoices.read"))
        .build();

mockMvc.perform(post("/api/invoices/42/approve")
                .with(jwt()
                        .jwt(readOnlyJwt)
                        .authorities(new SimpleGrantedAuthority(
                                "PERM_invoices.approve")))
                .with(csrf()))
        .andExpect(status().isNoContent());
```

A **204** result in this test may be completely accurate for the `Authentication` the test built, yet **false relative to the JWT being simulated**: the token only had `invoices.read`. Because the test injected `PERM_invoices.approve` straight into the `SecurityContext`, the authorization filter saw the valid authority and allowed it through. `JwtDecoder` and the converter configured in `apiSecurity` were never invoked by `jwt()`.

If a developer later accidentally changes `authorities.setAuthoritiesClaimName("permissions")` to `"roles"`, the test above still stays green because it never depended on claim mapping. This is a **false positive for configuration coverage**, not a bug in Mockito, MockMvc, or Spring Security.

The opposite mistake can also happen: a test uses `jwt().jwt(jwt -> jwt.claim("permissions", ...))` without explicitly supplying authorities. Because the mock JWT builder's default does not reflect the application's converter, the test can get **403 even though a real bearer request would succeed**. The test is then measuring the wrong layer.

## 5. Testing Through the Application Converter: Bearer Header + Mock JwtDecoder

The right way to verify **converter wiring in the SecurityFilterChain** is to send a bearer token in the request and replace `JwtDecoder` with a Mockito mock. You make the decoder return a decoded `Jwt` carrying the claims under test, while everything downstream of the decoder uses the real Spring Security configuration.

The test snippet below uses `@MockitoBean` from Spring Framework 6.2+ (typically Spring Boot 3.4+). On older project versions, use the corresponding mock-bean mechanism while keeping the same principle: mock the **decoder**, not `JwtAuthenticationConverter`, and do not manually inject authorities into the request.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtConverterHttpTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    JwtDecoder jwtDecoder;

    @MockitoBean
    InvoiceApprovalService approvalService;

    private static Jwt jwt(String tokenValue, String... permissions) {
        return Jwt.withTokenValue(tokenValue)
                .header("alg", "RS256")
                .subject("lan")
                .claim("permissions", List.of(permissions))
                .build();
    }

    @Test
    void permissionsApprove_isConvertedAndAccepted() throws Exception {
        when(jwtDecoder.decode("approve-token"))
                .thenReturn(jwt("approve-token", "invoices.approve"));

        mockMvc.perform(post("/api/invoices/{id}/approve", "42")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer approve-token")
                        .with(csrf()))
                .andExpect(status().isNoContent());

        verify(jwtDecoder).decode("approve-token");
        verify(approvalService).approve("42");
    }

    @Test
    void readOnlyPermission_isConvertedButRejected() throws Exception {
        when(jwtDecoder.decode("read-token"))
                .thenReturn(jwt("read-token", "invoices.read"));

        mockMvc.perform(post("/api/invoices/{id}/approve", "42")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer read-token")
                        .with(csrf()))
                .andExpect(status().isForbidden());

        verify(jwtDecoder).decode("read-token");
        verifyNoInteractions(approvalService);
    }

    @Test
    void onlyScopeClaim_cannotReplaceCustomPermissions() throws Exception {
        Jwt tokenWithoutPermissions = Jwt.withTokenValue("scope-only")
                .header("alg", "RS256")
                .subject("lan")
                .claim("scope", "invoices.approve")
                .build();

        when(jwtDecoder.decode("scope-only"))
                .thenReturn(tokenWithoutPermissions);

        mockMvc.perform(post("/api/invoices/{id}/approve", "42")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer scope-only")
                        .with(csrf()))
                .andExpect(status().isForbidden());

        verify(jwtDecoder).decode("scope-only");
        verifyNoInteractions(approvalService);
    }
}
```

These three cases complement each other:

| JWT returned by decoder | Expected outcome | What is verified |
|---|---|---|
| `permissions: ["invoices.approve"]` | 204; service called | Converter produces `PERM_invoices.approve`; HTTP rule accepts. |
| `permissions: ["invoices.read"]` | 403; service not called | Claim lacking approval permission is not over-granted. |
| Only `scope: "invoices.approve"` | 403; service not called | Application reads `permissions` and does not fall back to `scope` for the custom claim. |

For these tests to be meaningful, `@SpringBootTest` must load a production-like `ApiSecurityConfig` and requests must match the right `SecurityFilterChain`. If the project uses multiple chains or test profiles, confirm the chain containing `jwtAuthenticationConverter(invoiceJwtConverter)` applies to the tested URL.

### Limitation of Mock Decoder Tests

This test proves the flow **Bearer header → real converter → HTTP authorization**. Because `JwtDecoder` is mocked, it **does not prove** JWT signatures, algorithms, token expiration, `issuer`, or `audience` are properly validated. To test cryptographic and token validation policies, use a real `JwtDecoder` with appropriate test key tokens or a dedicated integration setup.

## 6. Testing the Converter Separately to Isolate Mapping Bugs

A unit/bean test focused on the converter can verify the exact authorities produced:

```java
@Autowired
JwtAuthenticationConverter invoiceJwtConverter;

@Test
void customConverter_mapsPermissionsToConfiguredPrefix() {
    Jwt token = Jwt.withTokenValue("test")
            .header("alg", "RS256")
            .subject("lan")
            .claim("permissions", List.of("invoices.approve"))
            .build();

    var authentication = invoiceJwtConverter.convert(token);

    assertThat(authentication).isNotNull();
    assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactly("PERM_invoices.approve");
}
```

This snippet uses AssertJ `assertThat` and Spring Security's `GrantedAuthority`, and can be placed as an additional test in a class injected with the converter bean. It verifies **mapping logic**, whereas the bearer-token `MockMvc` test in Section 5 verifies **real wiring**.

If you only need to test claim conversion across multiple values, you can unit-test `JwtGrantedAuthoritiesConverter` directly. Some test post-processors also accept an explicit converter:

```java
JwtGrantedAuthoritiesConverter authorities =
        new JwtGrantedAuthoritiesConverter();
authorities.setAuthoritiesClaimName("permissions");
authorities.setAuthorityPrefix("PERM_");

mockMvc.perform(post("/api/invoices/42/approve")
                .with(jwt().jwt(jwtWithPermissions)
                        .authorities(authorities))
                .with(csrf()))
        .andExpect(status().isNoContent());
```

In the final example, `jwtWithPermissions` is a pre-built `Jwt` with the appropriate `permissions` claim. The converter **manually passed to the test post-processor** will run, yet this approach still **does not prove** the application's `SecurityFilterChain` uses that same converter. Furthermore, it only applies the authorities converter and may not test other `JwtAuthenticationConverter` customizations like the principal claim or authentication construction.

## 7. Choosing the Right Mocking Strategy for What You Want to Prove

| Test approach | Uses real JwtDecoder? | Automatically uses app converter? | Suitable for verifying |
|---|---|---|---|
| `@WithMockUser(authorities = "...")` | No | No | Authorization rules given known authorities. |
| `.with(jwt().authorities(...))` | No | No | Endpoint behavior given specific authorities. |
| `.with(jwt().jwt(...))` | No | No | Quick tests with mock JWT and post-processor default authority rules. |
| `.with(jwt().authorities(customConverter))` | No | Not automatically; only the converter passed in the test | Manually selected claim conversion logic. |
| `Authorization: Bearer ...` + mock `JwtDecoder` | No | **Yes**, when production chain is loaded | Integration of decoder output, converter, HTTP authorization, and controller. |
| `Authorization: Bearer ...` + real decoder | **Yes** | **Yes** | Deeper JWT flow integration, including configured token validation checks. |

Note on `@WithMockUser(roles = "ADMIN")`: Spring Security typically creates the `ROLE_ADMIN` authority. It does not prove how JWT `roles` or `permissions` are mapped in production. Similarly, `oauth2Login()` and `oidcLogin()` simulate OAuth2/OIDC login flows and do not automatically test a Resource Server API accepting bearer JWTs.

When an application uses **method security** alongside HTTP authorization, the same layer-selection principle holds: fast tests can grant authorities directly to test `@PreAuthorize`, while real JWT mapping tests must traverse the authentication chain with the configured converter. Do not use a single test to claim both properties are proven if part of the flow was replaced with hand-supplied data.

## 8. Catching False-Positive Tests with Controlled Mutations

One way to evaluate the strength of a test suite is to imagine breaking the converter configuration—for example, changing the claim name `permissions` to `roles` or changing the prefix `PERM_` to `ROLE_`.

- With `.with(jwt().authorities(new SimpleGrantedAuthority("PERM_invoices.approve")))`, the response may remain 204 because the test granted the authority itself, failing to detect the broken configuration.
- With the bearer token + mock `JwtDecoder` test, the `permissions` claim is no longer mapped properly; the allow case turns from 204 into 403. This confirms the test genuinely depends on the configuration it protects.
- With the converter unit test, the `containsExactly("PERM_invoices.approve")` assertion also fails if the claim name or prefix changes.

This is a **thought experiment** to pick the right tests, not a request to break production configuration. Observed results depend on the loaded chain and how the application evaluates permissions.

## 9. Mistakes to Avoid

1. **Treating `jwt().authorities(...)` as a converter test:** It populates `Authentication` with pre-computed results, leaving the real converter untested.
2. **Treating `jwt().jwt(...claim...)` as a production wiring test:** Simulated claims do not guarantee the post-processor uses the application's configured converter.
3. **Mocking `JwtAuthenticationConverter` when you want to test the converter:** That removes the very logic under verification. For integration tests, mock `JwtDecoder` to control claims.
4. **Forgetting CSRF on POST requests:** A 403 can occur before bearer authorization runs. The Servlet examples here include `.with(csrf())` to avoid misattributing the cause.
5. **Using `@WebMvcTest` without `SecurityConfig`:** Slice tests may run with a chain different from production. Import the real configuration or use `@SpringBootTest` for integration goals.
6. **Testing only the 403 branch:** A configuration that denies every token also yields 403. Always include an allowed case and verify the service is invoked.
7. **Concluding token signatures are verified when the decoder is mocked:** Bearer tests with a mock decoder start from an already-decoded `Jwt`; they do not test cryptographic token validity.
8. **Mocking the wrong target for method security:** If testing `@PreAuthorize` on a service, mocking the service bypasses the interceptor. Only mock the service when testing URL authorization/converter wiring as in this example.

## 10. Checklist Before Concluding JWT Tests Are Strong Enough

- [ ] Authorization expressions check the exact authority required by the real app (`hasAuthority` differs from `hasRole`).
- [ ] A valid `permissions` claim produces a `PERM_`-prefixed authority through the application's converter.
- [ ] Claims lacking permission or with wrong claims are rejected without triggering business side effects.
- [ ] When verifying Resource Server wiring, requests use `Authorization: Bearer ...` and only the decoder is mocked.
- [ ] Tests execute through the right `SecurityFilterChain`; CSRF, authentication entry points, and URL matchers do not mask results.
- [ ] An allow branch exists; if cryptographic token validation must be verified, add a real-decoder flow.
- [ ] Results from directly assigned authorities are never used to claim the JWT converter works.

**Technical takeaway:** `jwt().authorities(...)` is a great tool when the goal is **verifying authorization behavior given predetermined authorities**. When the goal is **proving the application converts JWT claims into authorities properly**, add dedicated converter unit tests and especially HTTP bearer tests flowing through the `SecurityFilterChain`'s real converter.
