# SAML2 with Custom Authentication for Post-Login Authorization Tests

An enterprise application using SAML 2.0 may authenticate users at an Identity Provider (IdP) and then allow them to view reports according to their role and tenant. When the IdP sends a valid SAML Response, Spring Security builds an `Authentication` and places it into the `SecurityContext`. Yet **successful login does not mean every resource access is valid**: Alice from tenant A must not read tenant B's reports, and an employee lacking the admin group must not invoke admin APIs.

In the **Specialized Mechanisms** chapter of **SPRING_SECURITY_TESTING**, we learn how to verify this behavior using `spring-security-test` and `MockMvc` on the **Servlet stack**. The focus is on building **`Saml2Authentication` with a custom principal and authorities** to test authorization **after login**, and then clearly drawing the line for what must be verified using a real SAML flow. When an application includes Reactive components, `WebTestClient` can test the API layer after the identity has been converted, but it must not be assumed to mirror SAML2 Servlet login.

## 1. Distinguishing SAML Authentication from Business Authorization

In the SAML Web Browser SSO model, the application is the **Service Provider (SP, or relying party)** and the IdP is the **asserting party**. A typical SP-initiated flow:

~~~mermaid
sequenceDiagram
    participant User as Browser
    participant SP as Spring Security SP
    participant IdP as Identity Provider
    participant App as Report service
    User->>SP: Request /api/reports/report-a
    SP-->>User: Redirect to initiate SAML login
    User->>SP: Access /saml2/authenticate/corp
    SP-->>User: Redirect with SAML AuthnRequest
    User->>IdP: Log in at IdP
    IdP-->>User: SAML Response
    User->>SP: POST /login/saml2/sso/corp
    SP->>SP: Verify signature, issuer, audience, timestamps, and response
    SP->>SP: Create Saml2Authentication + authorities
    SP-->>User: Authenticated session / redirect
    User->>SP: GET /api/reports/report-a
    SP->>App: Check role and tenant
    App-->>User: 200 or 403 per policy
~~~

The URLs in the diagram are common Spring Security Servlet path patterns; the actual routing depends on the application's `RelyingPartyRegistration` and `saml2Login()` configuration.

| Layer | Responsibility | Appropriate test type |
| --- | --- | --- |
| **SAML protocol/authentication** | Receive response, resolve relying party, verify signature, issuer, audience, timestamps, recipient, correlation, and conditions | Integration tests using valid/invalid signed responses from a test IdP |
| **Authentication conversion** | Transform verified identity/attributes into an internal principal and `GrantedAuthority` instances | Mapper unit tests and provider/converter integration tests |
| **HTTP authorization** | Enforce `SecurityFilterChain`, URL, HTTP method, and authorities | `MockMvc` with `authentication(...)` or `securityContext(...)` |
| **Method/domain authorization** | Check tenant, document, and business permissions in services | `@PreAuthorize`/policy tests with a custom principal |

**Important:** a `MockMvc` test using `.with(authentication(customSamlAuthentication))` **bypasses SAML XML parsing and verification**. It is well suited for testing post-login permissions, but it does not prove that the IdP or SP completed the SAML protocol securely.

## 2. SAML Details That Matter for Authorization

After IdP authentication, the application may need to map verified data:

| Value | Test example | Usage |
| --- | --- | --- |
| `NameID` or external subject | `alice@corp.example` | Link user identity |
| `tenant_id` | `tenant-a` | Scope data by organization |
| `groups` | `reports.read`, `reports.admin` | Map to internal authorities |
| `department` | `finance` | Auxiliary business metadata if allowed by policy |
| `RelyingPartyRegistration` | `corp` | Identify the session's trusted IdP/relying party |

Attribute names such as `tenant_id` and `groups` are **sample application conventions**, not mandatory SAML attributes across every IdP. Real projects must confirm attribute names, formats, subject stability, and the contract with the IdP.

Never use `tenant_id` input from a query parameter or a client-supplied HTTP header to make authorization decisions. It must originate from an **assertion verified by the SP and mapped under a trust policy**, or from an internally governed database.

## 3. Why Do We Need a Custom Authentication?

A standard `Saml2Authentication` holds a principal and a `GrantedAuthority` collection. When the application needs to inspect tenant, business groups, or a stable subject, we can use a **custom principal** or a specialized Authentication type as needed. In many cases you **do not need to extend `AbstractAuthenticationToken`**: simply construct `Saml2Authentication` with a principal implementing `AuthenticatedPrincipal` and authorities assigned by an internal mapper.

Example of a principal tailored for a reporting application:

~~~java
import java.util.Set;
import org.springframework.security.core.AuthenticatedPrincipal;

public record AppSamlPrincipal(
        String name,
        String tenantId,
        Set<String> groups
) implements AuthenticatedPrincipal {

    public AppSamlPrincipal {
        groups = Set.copyOf(groups);
    }

    @Override
    public String getName() {
        return name;
    }
}
~~~

`Set.copyOf(...)` produces an unmodifiable set once constructed, reducing the chance that another test or request mutates permissions by editing the same collection. In real systems, if a principal holds mutable nested data, perform defensive copies at those levels too. Also decide clearly whether `name` is the NameID or an internal user ID; never treat email as a permanent primary key if the IdP can change emails.

**What matters is the provenance of the values**, not the class name `AppSamlPrincipal`. In the real application, the converter must obtain identity/attributes through the trusted SAML verification path. In post-login tests, we are allowed to construct a mocked principal with deterministic values to test rules.

## 4. Mapping SAML Groups to Permissions with an Allowlist

A common mistake is taking every string in `groups` and prepending `ROLE_` to grant permissions. If the IdP renames a group, mapping becomes inconsistent; worse, if an untrusted attribute source reaches the mapper, the application may grant unintended privileges.

Instead of granting arbitrary authorities, define an explicit mapping table:

| Verified group | Application authority |
| --- | --- |
| `reports.read` | `ROLE_REPORT_READER` |
| `reports.admin` | `ROLE_REPORT_ADMIN` |
| Other group or no group | Grant no report permissions |

A simple, pure-function mapper:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

final class ReportAuthorityMapper {
    private ReportAuthorityMapper() {}

    static Collection<GrantedAuthority> map(Set<String> verifiedGroups) {
        List<GrantedAuthority> result = new ArrayList<>();
        result.add(new SimpleGrantedAuthority("ROLE_USER"));

        if (verifiedGroups.contains("reports.read")) {
            result.add(new SimpleGrantedAuthority("ROLE_REPORT_READER"));
        }
        if (verifiedGroups.contains("reports.admin")) {
            result.add(new SimpleGrantedAuthority("ROLE_REPORT_ADMIN"));
        }
        return List.copyOf(result);
    }
}
~~~

In the fixtures below, `verifiedGroups` is merely a **variable name describing mocked data**. It does not give test data a real signature. In production, invoke the mapper only after the response has passed the SAML provider's verification step; if internal permission management is also required, reconcile groups against user/tenant status in the system.

## 5. Building a Mocked Saml2Authentication for Post-Login Tests

In the test suite, provide a factory that creates a **completely fresh** principal and Authentication on every call:

~~~java
import java.util.Set;
import org.springframework.security.saml2.provider.service.authentication.Saml2Authentication;

final class SamlFixtures {
    private SamlFixtures() {}

    static Saml2Authentication authenticated(
            String username, String tenantId, Set<String> groups) {
        AppSamlPrincipal principal =
            new AppSamlPrincipal(username, tenantId, groups);

        // Fixture marker only, NOT a validly signed SAML XML.
        String fakeSamlResponse = "<not-a-real-saml-response/>";

        return new Saml2Authentication(
            principal,
            fakeSamlResponse,
            ReportAuthorityMapper.map(principal.groups()));
    }
}
~~~

Example:

~~~java
Saml2Authentication alice = SamlFixtures.authenticated(
    "alice@corp.example",
    "tenant-a",
    Set.of("reports.read"));

Saml2Authentication bob = SamlFixtures.authenticated(
    "bob@corp.example",
    "tenant-b",
    Set.of("reports.admin"));

assertThat(alice.getName()).isEqualTo("alice@corp.example");
assertThat(alice.getAuthorities())
    .extracting(GrantedAuthority::getAuthority)
    .contains("ROLE_REPORT_READER")
    .doesNotContain("ROLE_REPORT_ADMIN");
~~~

`Saml2Authentication` represents the **authenticated result** of a SAML login. The constructor in this example is intended only for downstream tests; passing a dummy XML string into the object **does not validate or sign the XML**. Never send `fakeSamlResponse` to `/login/saml2/sso/{registrationId}`, and never use the fixture as proof of valid signature, `InResponseTo`, audience, or validity period.

For a post-login authorization test, the question to clarify is: "Assuming Alice has already been SAML-authenticated and mapped to these authorities, does the API allow access to the right resources?" To prove the question "Is the IdP's assertion actually valid?", you must write a separate test layer.

## 6. Creating Tenant and Authority Policies on the Service

Suppose there are two reports:

~~~text
report-a -> tenant-a
report-b -> tenant-b
~~~

A policy requires both a report authority and a tenant matching the resource. We inspect the concrete principal type to ensure the rule uses the **business identity mapped after SAML**, instead of accidentally trusting an ordinary principal:

~~~java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("reportAccessPolicy")
public class ReportAccessPolicy {
    private final Map<String, String> reportTenants = Map.of(
        "report-a", "tenant-a",
        "report-b", "tenant-b");

    public boolean canRead(Authentication authentication, String reportId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }
        if (!(authentication instanceof Saml2Authentication)) {
            return false;
        }
        if (!(authentication.getPrincipal() instanceof AppSamlPrincipal p)) {
            return false;
        }

        String resourceTenant = reportTenants.get(reportId);
        if (resourceTenant == null
                || !resourceTenant.equals(p.tenantId())) {
            return false;
        }

        return authentication.getAuthorities().stream()
            .map(GrantedAuthority::getAuthority)
            .anyMatch(authority ->
                authority.equals("ROLE_REPORT_READER")
                    || authority.equals("ROLE_REPORT_ADMIN"));
    }
}
~~~

Remaining imports include `Saml2Authentication` and `GrantedAuthority`. The map is only an in-memory fixture so the example does not depend on a database. In a real application, the policy must look up the resource's tenant from a trusted repository, handle missing resources, and consider transactions/race conditions if ownership can change during writes.

To protect the service, use `@PreAuthorize`:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    @PreAuthorize("@reportAccessPolicy.canRead(authentication, #p0)")
    public String read(String reportId) {
        return "report:" + reportId;
    }
}
~~~

`#p0` refers to the method's first parameter, avoiding reliance on whether the compiler preserves the `reportId` parameter name. The `@PreAuthorize` condition takes effect only when `@EnableMethodSecurity` is enabled and the call goes through a Spring-managed bean/proxy. Calling `new ReportService()` bypasses method security.

## 7. SecurityFilterChain for a Servlet Application with SAML2 Login

SAML2 login in Spring Security currently centers on **Servlet SP**. An application can configure the HTTP filter chain as follows:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class SamlSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/reports/admin")
                    .hasAuthority("ROLE_REPORT_ADMIN")
                .requestMatchers("/api/reports/**").authenticated()
                .anyRequest().permitAll())
            .saml2Login(Customizer.withDefaults())
            .build();
    }
}
~~~

To run this configuration, the Spring context also needs a valid `RelyingPartyRegistrationRepository` (or Spring Boot relying party properties) containing metadata/verification credentials for the permitted IdP. `saml2Login()` does not create an IdP or relying party configuration by itself. **Tests that only mock post-login Authentication** must still load a valid application context, though they do not need to execute a SAML response exchange in every test case.

Report-reading requests are checked by the HTTP filter for `authenticated()`, and then `ReportService.read` checks tenant + authority. `/api/reports/admin` is additionally protected by `ROLE_REPORT_ADMIN` at the filter level. When an unauthenticated request hits a URL, the SAML login entry point typically triggers a **redirect**; do not blindly assert `401` as with a stateless JWT Resource Server.

### Controller for Observing Authorization Outcomes

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reports")
public class ReportController {
    private final ReportService reports;

    public ReportController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/{id}")
    public String read(@PathVariable String id) {
        return reports.read(id);
    }

    @GetMapping("/admin")
    public String admin(Authentication authentication) {
        return "admin:" + authentication.getName();
    }
}
~~~

`/admin` requires the admin authority at the HTTP filter before the controller is invoked; `/{id}` calls the service guarded by method security. Because the controller returns a `String`, tests can assert the response body simply with `content().string(...)`.

**Limits of this sample:** this illustrates a Servlet SP with a relying party configured in the test environment; it does not include private keys, X.509 certificates, or a mock IdP. Never copy production certificates or private keys into tests. If your test context lacks a `RelyingPartyRegistrationRepository`, configure a test-specific relying party before running the `@SpringBootTest` example below.

## 8. MockMvc: Post-SAML Authorization with Custom Authentication

`SecurityMockMvcRequestPostProcessors.authentication(...)` attaches a specific `Authentication` to the test request. This technique fits when you want to simulate a session **that has already passed SAML login** and test URLs, authorities, and tenants:

~~~java
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class SamlPostLoginMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void aliceReadsReportInHerTenant() throws Exception {
        mvc.perform(get("/api/reports/report-a")
                .with(authentication(SamlFixtures.authenticated(
                    "alice@corp.example", "tenant-a",
                    Set.of("reports.read")))))
            .andExpect(status().isOk())
            .andExpect(content().string("report:report-a"));
    }

    @Test
    void aliceCannotReadReportOfAnotherTenant() throws Exception {
        mvc.perform(get("/api/reports/report-b")
                .with(authentication(SamlFixtures.authenticated(
                    "alice@corp.example", "tenant-a",
                    Set.of("reports.read")))))
            .andExpect(status().isForbidden());
    }

    @Test
    void bobReadsReportInTenantB() throws Exception {
        mvc.perform(get("/api/reports/report-b")
                .with(authentication(SamlFixtures.authenticated(
                    "bob@corp.example", "tenant-b",
                    Set.of("reports.read")))))
            .andExpect(status().isOk());
    }

    @Test
    void loginWithoutReportGroupDoesNotGrantReadPermission()
            throws Exception {
        mvc.perform(get("/api/reports/report-a")
                .with(authentication(SamlFixtures.authenticated(
                    "charlie@corp.example", "tenant-a",
                    Set.of("unknown-idp-group")))))
            .andExpect(status().isForbidden());
    }

    @Test
    void reportAdminGroupCanVisitAdminEndpoint() throws Exception {
        mvc.perform(get("/api/reports/admin")
                .with(authentication(SamlFixtures.authenticated(
                    "bob@corp.example", "tenant-b",
                    Set.of("reports.admin")))))
            .andExpect(status().isOk())
            .andExpect(content().string("admin:bob@corp.example"));
    }

    @Test
    void reportReaderCannotVisitAdminEndpoint() throws Exception {
        mvc.perform(get("/api/reports/admin")
                .with(authentication(SamlFixtures.authenticated(
                    "alice@corp.example", "tenant-a",
                    Set.of("reports.read")))))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousUserIsRedirectedToLogin() throws Exception {
        mvc.perform(get("/api/reports/report-a"))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

`@AutoConfigureMockMvc` must load the real Spring Security filter chain of the test context; if constructing MockMvc manually, apply `.apply(springSecurity())` on the builder. If the app replaces `AuthenticationEntryPoint` with an API handler returning `401`, update the anonymous test expectation accordingly. With SAML browser login, redirection is the more common behavior. Do not hardcode `Location` to a specific IdP when a test only verifies "login required."

### Authorization Case Matrix Covered

| User | Tenant | Groups | Request | Expected | Reason |
| --- | --- | --- | --- | --- | --- |
| Alice | A | reports.read | GET report-a | `200` | Sufficient authority and matching tenant |
| Alice | A | reports.read | GET report-b | `403` | Wrong tenant despite read permission |
| Bob | B | reports.read | GET report-b | `200` | Second positive control |
| Charlie | A | unknown group | GET report-a | `403` | Mapper does not auto-grant read permission |
| Bob | B | reports.admin | GET /admin | `200` | Has valid admin role |
| Alice | A | reports.read | GET /admin | `403` | Missing admin role |
| Anonymous | — | — | GET report-a | Usually `302` | Must go through login |

If you write a negative `403` test without a matching positive `200` test, a configuration bug (such as method security accidentally blocking everyone) can slip by unnoticed. Pairing Alice reading `report-a` with Alice denied on `report-b` proves the **tenant policy**, while admin/reader tests prove the **authority rules**.

### @WithMockUser Does Not Replace Saml2Authentication

`@WithMockUser(username = "alice", roles = "REPORT_READER")` creates an ordinary mock user authentication rather than a SAML result mapped to `AppSamlPrincipal`. With a policy that checks the principal type as in section 6, an ordinary mock user **is denied** even if it happens to hold a similar authority.

~~~java
@Test
@WithMockUser(username = "alice", roles = "REPORT_READER")
void ordinaryMockUserIsNotACompleteSamlDomainIdentity()
        throws Exception {
    mvc.perform(get("/api/reports/report-a"))
        .andExpect(status().isForbidden());
}
~~~

Add `import org.springframework.security.test.context.support.WithMockUser` and place the test in the class with `MockMvc mvc`. That does not mean `@WithMockUser` is the wrong tool: it remains useful for endpoints requiring only `authenticated()` or generic authorities. However, when policies depend on tenant, groups, `Authentication` type, or a specialized principal, you need a fixture reflecting the application's actual security contract.

**Do not assume Spring Security Test provides a specialized `saml2Login()` post-processor like `oauth2Login()`.** The direct, controllable approach here is `authentication(customSamlAuthentication)` or `securityContext(context)`, while clearly stating that they pre-populate post-login state.

## 9. Testing the Service Directly: Method Security Still Works

`SecurityFilterChain` protects **HTTP**, whereas `@PreAuthorize` protects methods on Spring beans. Thus the domain policy can be tested independently:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.*;

@SpringBootTest
class SamlReportMethodSecurityTest {
    @Autowired
    ReportService reports;

    @Test
    void serviceRejectsCrossTenantEvenWithoutHttp() {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(SamlFixtures.authenticated(
            "alice@corp.example", "tenant-a",
            Set.of("reports.read")));

        try {
            SecurityContextHolder.setContext(context);

            assertThat(reports.read("report-a"))
                .isEqualTo("report:report-a");

            assertThatThrownBy(() -> reports.read("report-b"))
                .isInstanceOf(AccessDeniedException.class);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

This test invokes the **Spring-managed bean**, not `new ReportService()`, ensuring the method-security interceptor runs. Calling `SecurityContextHolder.clearContext()` in `finally` is vital to prevent Alice's principal from leaking into another test on the same test thread.

An `AccessDeniedException` in a unit/service test **does not produce an HTTP status code by itself**. When accessed through the Servlet filter chain, the framework typically translates it into `403`. Those are two distinct layers of evidence, so maintain both service tests and MockMvc tests.

## 10. Custom @WithSecurityContext for Multiple Tests Sharing Domain Semantics

If many test classes need internal SAML identities, `@WithSecurityContext` lets you use an annotation instead of repeating `SecurityContextHolder.setContext(...)`. The factory must create a **fresh context on each run** and never share a mutable principal across the suite.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.test.context.support.WithSecurityContext;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithSecurityContext(factory = WithSamlIdentityFactory.class)
public @interface WithSamlIdentity {
    String username() default "alice@corp.example";
    String tenant() default "tenant-a";
    String[] groups() default {"reports.read"};
}
~~~

~~~java
import java.util.Arrays;
import java.util.Set;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithSamlIdentityFactory
        implements WithSecurityContextFactory<WithSamlIdentity> {

    @Override
    public SecurityContext createSecurityContext(WithSamlIdentity config) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(SamlFixtures.authenticated(
            config.username(),
            config.tenant(),
            Set.copyOf(Arrays.asList(config.groups()))));
        return context;
    }
}
~~~

Usage:

~~~java
@Test
@WithSamlIdentity(
    username = "alice@corp.example",
    tenant = "tenant-a",
    groups = {"reports.read"})
void methodTestUsesSamlDomainPrincipal() {
    assertThat(reports.read("report-a")).isEqualTo("report:report-a");
}
~~~

Place the annotation, factory, and fixtures in your application's test source tree. `@WithSecurityContext` creates a **mocked** identity before the test via Spring Security Test's listener; it does not perform a SAML login. Never cache `SecurityContext` in a `static` field, never mutate shared group lists, and never use a test annotation to claim IdP signatures were verified.

## 11. In Production, Where Is the Custom Authentication Created?

The fixtures in this lesson simulate the **output** of authentication. For them to accurately reflect production behavior, the application must implement a real mapping step between Spring Security's SAML verification output and the internal principal/authorities.

In Spring Security versions using OpenSAML 5, one extension point is `OpenSaml5AuthenticationProvider#setResponseAuthenticationConverter(...)`. The provider is responsible for validating the response/assertion; the converter is invoked at the stage of constructing an Authentication from data that already passed provider verification.

~~~text
SAMLResponse over HTTP
      |
      v
Saml2WebSsoAuthenticationFilter
      |
      v
OpenSaml5AuthenticationProvider
  - signature / issuer / destination
  - subject / audience / timestamps
  - other SAML checks per config
      |
      v
Response authentication converter
  - extract subject and trusted attributes
  - evaluate internal policy
  - build principal and granted authorities
      |
      v
Saml2Authentication / version-appropriate SAML authentication
      |
      v
SecurityContext -> HTTP / method authorization
~~~

An easily unit-testable helper can accept **already-verified values**, validate required fields, and create the authentication:

~~~java
import java.util.Set;
import org.springframework.security.saml2.provider.service.authentication.Saml2Authentication;

final class TrustedSamlIdentityFactory {

    static Saml2Authentication fromVerifiedAttributes(
            String externalSubject,
            String tenantId,
            Set<String> groups,
            String validatedSamlResponse) {

        if (externalSubject == null || externalSubject.isBlank()) {
            throw new IllegalArgumentException("Missing SAML subject");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant mapping");
        }
        if (groups == null) {
            throw new IllegalArgumentException("Missing groups collection");
        }

        AppSamlPrincipal principal =
            new AppSamlPrincipal(externalSubject, tenantId, groups);

        return new Saml2Authentication(
            principal,
            validatedSamlResponse,
            ReportAuthorityMapper.map(principal.groups()));
    }
}
~~~

The method name `fromVerifiedAttributes(...)` is a **contract**: production callers must genuinely supply data from the SAML provider's verified output or a trusted internal source. The helper itself **does not** verify signatures, issuer, audience, replay, or the validity of the `validatedSamlResponse` string. If a test passes unsigned XML, it only proves business mapping, not SAML protocol compliance.

Mapper tests should cover:

~~~java
@Test
void unknownSamlGroupDoesNotBecomeApplicationAdmin() {
    Saml2Authentication auth =
        TrustedSamlIdentityFactory.fromVerifiedAttributes(
            "charlie@corp.example",
            "tenant-a",
            Set.of("superusers", "ROLE_REPORT_ADMIN"),
            "<fixture-only/>");

    assertThat(auth.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("ROLE_USER")
        .doesNotContain("ROLE_REPORT_ADMIN");
}

@Test
void missingTenantIsRejectedDuringIdentityMapping() {
    assertThatThrownBy(() ->
        TrustedSamlIdentityFactory.fromVerifiedAttributes(
            "alice@corp.example",
            "",
            Set.of("reports.read"),
            "<fixture-only/>"))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("tenant");
}
~~~

`TrustedSamlIdentityFactory` lets you test **role-granting policies** independently of a running IdP. For real integration, however, add a test confirming that the response converter calls the factory with the **exact attributes** issued by the IdP and trusted by the SP.

### Attaching the Converter to the Provider by Version

At the configuration level, the conceptual flow with OpenSAML 5 is:

~~~java
// Illustrates the extension hook, not a second configuration bean
// to place alongside SecurityFilterChain in section 7.
OpenSaml5AuthenticationProvider provider =
    new OpenSaml5AuthenticationProvider();

provider.setResponseAuthenticationConverter(customResponseConverter);

http.saml2Login(saml2 -> saml2.authenticationManager(
    new ProviderManager(provider)));
~~~

`customResponseConverter` here is a converter implemented by your application according to the **API of your Spring Security version**. It must extract the subject and attributes from the response/assertion **after provider validation**, perform the appropriate mapping/domain lookup, and produce an authentication without discarding required SAML data. This is an **integration sketch**; for a complete setup, use the exact imports and converter contracts matching your project's Spring Security/OpenSAML versions.

Never replace the real provider in production with an `AuthenticationManager` that "always succeeds" just to save time writing a converter. Doing so bypasses SAML verification at the most critical boundary.

### Notes on Spring Security 6.x and 7.x Versions

SAML2 is an area with version-specific API changes:

- Spring Security 6.x has `Saml2Authentication` and APIs such as `Saml2AuthenticatedPrincipal` and `DefaultSaml2AuthenticatedPrincipal`; some 6.x releases use OpenSAML 4 or support OpenSAML 5 depending on configuration/dependencies.
- Spring Security 7.x moves toward `Saml2ResponseAssertionAccessor`/`Saml2AssertionAuthentication` for assertion data; `Saml2AuthenticatedPrincipal` and several older APIs are deprecated on newer branches.
- If a custom converter replaces the authentication and drops assertion accessors or registration metadata needed downstream, **SAML Single Logout** may break.

For that reason, the post-login fixtures in this lesson use a custom `AuthenticatedPrincipal` and `Saml2Authentication` to focus on domain authorization. For real SSO and SLO flows, consult the migration guide for your **exact version** and preserve the contract Spring Security uses for logout; never copy a converter across 6.x and 7.x without checking the APIs.

## 12. Attaching Authentication to a Request Does Not Create a Real SAML Session

`MockMvc.perform(...).with(authentication(samlAuth))` attaches an identity **only for that test request**. It does not execute the ACS callback, does not prove a session was created via SAML login, and does not guarantee authentication persists on a second request omitting `authentication(...)`.

If you want to verify that a **session already holding a SecurityContext** works across multiple requests, you can prepare a context and mock session to test the Servlet security context repository:

~~~java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;

@Test
void sessionCanReuseAnAlreadyEstablishedSamlAuthentication()
        throws Exception {
    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(SamlFixtures.authenticated(
        "alice@corp.example", "tenant-a",
        Set.of("reports.read")));

    MockHttpSession session = new MockHttpSession();
    session.setAttribute(
        HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY,
        context);

    mvc.perform(get("/api/reports/report-a").session(session))
        .andExpect(status().isOk());

    mvc.perform(get("/api/reports/report-b").session(session))
        .andExpect(status().isForbidden());
}
~~~

This test **assumes** the application's security context repository reads `SecurityContext` from `HttpSession` under the standard key. It proves that downstream authorization works when a session holds a pre-populated authentication, **not that the SP verified a SAML Response to create the session**. If the application uses a custom `SecurityContextRepository` or a stateless policy, test the actual context-persistence mechanism rather than assuming the default key.

A real login integration test must preserve **the same browser session/cookie** from AuthnRequest through the ACS callback and subsequent requests. Simply repeating `authentication(...)` on every request can hide session-persistence bugs.

## 13. Testing Real SAML Responses: A Separate Suite

To confirm that the SP properly accepts or rejects IdP assertions, spin up a **test IdP** or use SAML responses generated and signed with a **test-environment private key**. You can run a local/containerized IdP or a controlled integration environment with explicit metadata and certificates; never put production private keys in the test repository.

A typical SP-initiated integration flow:

1. Register relying party `corp` with explicit entity ID, ACS endpoint, IdP metadata, and test verification certificate.
2. Send a request initiating SAML login to `/saml2/authenticate/corp` or the corresponding login endpoint; retain the session, request ID, and `RelayState` as needed.
3. The test IdP authenticates a test user and issues a matching `SAMLResponse`, properly signed, with valid issuer/audience/destination, subject, and validity window.
4. The browser/test client submits a **form POST** to the ACS `/login/saml2/sso/corp` with the Base64-encoded `SAMLResponse`, flow `RelayState`, and the **same session** when testing SP-initiated login correlation.
5. The SP executes `Saml2WebSsoAuthenticationFilter` and the authentication provider; upon success, it stores/persists the SecurityContext in the session per configuration.
6. Send a follow-up request to `/api/reports/report-a`, asserting principal, authorities, tenant, and policy. Do not use `.with(authentication(...))` in this step if your goal is to test data saved by SAML login.
7. Repeat with responses having an invalid signature, issuer, audience, destination, subject confirmation, or timestamps to verify **authentication failure** before reaching the controller.

Protocol test matrix:

| Scenario | What to observe | How it differs from post-login tests |
| --- | --- | --- |
| Validly signed SAMLResponse, valid attributes | SP accepts callback and constructs Authentication | Provider genuinely verifies signature |
| Missing/invalid signature or untrusted certificate | Login is rejected | Cannot be simulated with pre-built `Saml2Authentication` |
| Wrong issuer/audience/recipient/destination | Assertion is rejected | Tests the trust boundary between SP and IdP |
| Invalid `NotBefore` or `NotOnOrAfter` | Rejected per validation/clock skew | Tests more than business roles |
| `InResponseTo` does not match pending request | Rejected in flows requiring correlation | Requires proper session/request ID retention |
| Replayed response | Verifies implemented replay policy/state store | Post-login tests never detect replay |
| Missing `tenant_id` after verification | Domain mapping rejects or grants no permissions | Separates valid identity from missing authorization data |
| Non-allowlisted SAML group | User may log in without `ROLE_REPORT_ADMIN` | Verifies conversion and downstream authorization |

Do not assume every SAML library or application ships the same built-in replay cache; verify your specific implementation and product policy. A response from a test IdP must also satisfy every assertion condition required by the SP—"signed" alone is not enough.

### With MockMvc, Distinguish Mocked Requests from Requests to the ACS

~~~text
Post-login HTTP test:
  GET /api/reports/report-a
  + authentication(customSamlAuthentication)
  -> runs authorization rules, DOES NOT parse SAML XML

Real SAML HTTP test:
  POST /login/saml2/sso/corp
  Content-Type: application/x-www-form-urlencoded
  SAMLResponse=<Base64 of signed XML>
  RelayState=<value from flow if present>
  -> runs Saml2WebSsoAuthenticationFilter + provider/validator
~~~

In the second block, the form fields only describe the request structure. This lesson **does not generate a signed SAMLResponse**, as doing so requires a test IdP/certificate and relying party setup. Never feed the fixture placeholder `<not-a-real-saml-response/>` to the ACS expecting a successful login.

## 14. Authorization Pitfalls Specific to Post-SAML Login

### Role Does Not Match the Check Rule

Spring Security distinguishes `hasRole("REPORT_ADMIN")` from `hasAuthority("ROLE_REPORT_ADMIN")`: with the default prefix, both check for `ROLE_REPORT_ADMIN`. However, `hasAuthority("REPORT_ADMIN")` checks a different string. In our example, the mapper grants `ROLE_REPORT_ADMIN`, so the security chain uses `hasAuthority("ROLE_REPORT_ADMIN")`.

Tests should assert both presence and absence:

~~~java
Saml2Authentication reader = SamlFixtures.authenticated(
    "alice@corp.example", "tenant-a",
    Set.of("reports.read"));

assertThat(reader.getAuthorities())
    .extracting(GrantedAuthority::getAuthority)
    .contains("ROLE_REPORT_READER")
    .doesNotContain("ROLE_REPORT_ADMIN");
~~~

Do not assert only `Authentication.isAuthenticated() == true`: an authenticated user lacking business permissions must still receive `403` on the corresponding endpoint.

### Wrong Tenant Even When Group Matches

Having `reports.admin` does not mean a principal can read every tenant. The policy in section 6 intentionally requires:

~~~text
canRead =
    authenticatedSamlPrincipal
    AND hasAny(ROLE_REPORT_READER, ROLE_REPORT_ADMIN)
    AND principal.tenantId == report.tenantId
~~~

Add a case where a tenant B admin tries to read a tenant A report:

~~~java
@Test
void reportAdminCannotCrossTenantBoundary() throws Exception {
    mvc.perform(get("/api/reports/report-a")
            .with(authentication(SamlFixtures.authenticated(
                "bob@corp.example", "tenant-b",
                Set.of("reports.admin")))))
        .andExpect(status().isForbidden());
}
~~~

If the business truly has a **global admin** allowed to read all tenants, define an explicit policy and separate tests rather than silently turning `reports.admin` into a global superuser.

### Changing or Non-Unique NameID Across IdPs

Never assume `NameID` is always an email or immutable. An IdP may issue transient/persistent NameIDs, or multiple relying parties/tenants may share the same string. If the system supports multiple IdPs, bind identities to **issuer/relying-party registration + stable subject** and an internal mapping; do not key authorization solely on the string `alice` without issuer provenance.

A test should create two principals with the same display name but different tenants/IdPs and prove neither can access the other's resources. To support this fully, `AppSamlPrincipal` should be extended with external issuer or internal user ID per your real design.

### Missing Critical Attributes

A validly signed assertion can still omit `tenant_id` or groups needed by the application. Never default to a high-privilege tenant or auto-assign `ROLE_REPORT_ADMIN` when attributes are empty. Separate two steps:

1. **SAML authentication**: the SP validates the response according to the protocol.
2. **Domain authorization mapping**: if data is insufficient, reject mapping, reject login per policy, or create a principal with zero resource permissions.

The `TrustedSamlIdentityFactory` example in section 11 rejects an empty tenant. Whether to fail the entire login or allow login with minimal permissions is a business policy decision, not a fixed rule of every SAML app.

### Group Changes After Session Creation

SAML typically authenticates users at SSO time. If privileges are revoked in the IdP afterward, the `Authentication` sitting in the SP session **does not automatically refresh on every group change**. If rapid revocation is required, the application must implement an explicit solution: session TTL, logout, re-authentication, internal permission queries, or a session sync/revocation mechanism. Post-login tests using static fixtures will not catch permission-sync lag.

### CSRF and ACS POST

SAML browser SSO typically uses POST to deliver `SAMLResponse` to the ACS. Spring Security SAML login has specific handling for this endpoint; when customizing CSRF, verify the exact rules and ACS endpoints. **Never disable CSRF across the entire application just to make one SAML login POST test pass**, especially if the app still uses cookies/sessions for forms or mutating APIs.

For `PUT`/`DELETE` APIs accessed after SAML login with cookie sessions, include both positive and negative CSRF tests against the real `SecurityFilterChain`. A `403` caused by missing CSRF does not prove that tenant or authority policies are working.

## 15. Servlet SAML Login and WebFlux/Resource Server Are Not the Same Mechanism

`saml2Login()` and `Saml2WebSsoAuthenticationFilter` in these examples belong to **Spring Security Servlet**. When an architecture places a gateway/identity broker in front using SAML login and then calls a Reactive application, the Reactive app may observe a **different authentication type** (such as a signed JWT Bearer token), not necessarily `Saml2Authentication`.

| Architecture | Where SAML is verified | Downstream layer to test |
| --- | --- | --- |
| Servlet SP serving reports directly | At `saml2Login()` in Spring MVC | `MockMvc` with custom `Saml2Authentication` for post-login permissions |
| Servlet SP authenticating and issuing a session for its own requests | At Servlet filter and SAML provider | MockMvc session + method security |
| SAML broker issuing a JWT for a Reactive API | At the broker/IdP gateway | `WebTestClient` with `mockJwt()` for roles/tenants, plus real Bearer token tests |
| App acting only as an OAuth2/OIDC Client | At the OAuth2/OIDC login provider | `oauth2Login()`, `oidcLogin()`, or real flow tests; do not call that SAML |

`mockJwt()` and `@WithMockUser` are valuable for testing authorization on Reactive APIs, but **they do not verify SAML Responses**. If the trust boundary is "SAML → broker → JWT", write at least one integration test proving the broker does not mint JWTs containing permissions the SAML source never granted. For a JWT Resource Server, separately test `iss`, `aud`, signatures, expiration, and claims converters.

Do not try to transfer a `Saml2Authentication` from Servlet `SecurityContextHolder` into WebFlux by copying a ThreadLocal; WebFlux uses Reactor Context and its own authentication mechanisms configured in the reactive security chain.

## 16. Meaningful Test Checklist and Avoiding False Greens

| Question | Test to include | Evidence |
| --- | --- | --- |
| Is the post-SAML identity built with the right type? | `Saml2Authentication` fixture + custom principal | Correct `getPrincipal()`/`getName()` |
| Does group `reports.read` map properly? | `ReportAuthorityMapper` unit test | Contains `ROLE_REPORT_READER` |
| Can an unknown group accidentally become admin? | Unknown group and spoofed role string | Does not contain `ROLE_REPORT_ADMIN` |
| Is the principal's tenant enforced? | Alice tenant A, report A and report B | `200`/`403` accordingly |
| Is the admin role enforced at the URL level? | Admin/reader calling `/api/reports/admin` | `200`/`403` |
| What happens when unauthenticated? | Request with no authentication | Redirect/login per entry point |
| Does method security work? | Call Spring service bean directly | `AccessDeniedException` on wrong tenant |
| Does `@WithMockUser` fully emulate SAML domain identity? | Test using ordinary mock user | Rejected by policies requiring a SAML principal |
| Does authentication persist across requests? | Dedicated session test, then real SAML flow | Session persists per design without re-injecting fixture per request |
| Are signature/issuer/audience verified? | Real signed SAMLResponse and invalid responses | Provider accepts/rejects properly |
| Are assertions missing a tenant rejected? | Negative converter mapping test | Does not grant default permissions |
| Do revoked permissions affect an old session? | Integration test changing permissions/expiring session | Matches session lifecycle policy |
| Do tests avoid production secrets/certificates? | Audit test IdP configuration | Uses test fixtures and keys only |

### Signs Your Tests Are Not Checking What You Think

**Every test returns 403.** Security chain, CSRF, or method annotations may be misconfigured. Keep positive controls like Alice reading `report-a` (`200`) and Bob reading `report-b` (`200`).

**Admin tests pass with `@WithMockUser`, but real SAML users are denied.** The application may not be mapping group attributes from the assertion to `GrantedAuthority` properly. Mock user tests pre-create roles and never exercise the converter.

**Post-login tests pass even with a bad IdP certificate.** Post-login tests pre-inject `Saml2Authentication` and skip the validator. Real SAML Response integration tests are required.

**Similarly named groups receive the same permissions.** Ad-hoc mapping with `contains("admin")` or prefixing raw values is error-prone. Use an allowlist and exact matching.

**Sharing a mutable principal or Authentication.** Test A adds an admin group and Test B inherits that state. Each fixture invocation must produce fresh objects/collections; never cache a mutable principal across the suite.

**User name differs from NameID yet still returns 200.** A custom mapper may be using email/display name without normalizing or binding identity properly. Verify the subject contract with the IdP and user linkage key.

**After logout, subsequent requests are still allowed even though the session should be invalid.** A test that keeps applying `authentication(...)` injects a fresh mock identity every time; it cannot test SLO or session logout. Test using the real logged-in session without injecting a new authentication.

## 17. Practice Exercises

1. Create `AppSamlPrincipal` with `name`, `tenantId`, and `groups`, using `Set.copyOf` to prevent post-construction mutation. Write assertions verifying that two fixture calls return distinct Authentication and principal instances.
2. Implement `ReportAuthorityMapper` granting only `ROLE_REPORT_READER` from `reports.read` and `ROLE_REPORT_ADMIN` from `reports.admin`. Verify that groups outside the allowlist never become admin roles.
3. Create a mock `Saml2Authentication` for Alice in tenant A with read permission; use `MockMvc.with(authentication(...))` to get `200` for `report-a` and `403` for `report-b`.
4. Create Bob in tenant B with admin permission. Verify `/api/reports/admin` returns `200`, while Bob still cannot use admin permission to read `report-a` when policy enforces tenant isolation.
5. Use `@WithMockUser(roles="REPORT_READER")` instead of the SAML fixture and observe that the policy requiring `AppSamlPrincipal` denies it. Explain the difference between a generic mock identity and a SAML domain identity.
6. Write `@WithSamlIdentity` and `WithSecurityContextFactory` to create a new context for each test. Run tests in arbitrary order and enable parallel execution once you ensure zero shared mutable state.
7. Invoke `ReportService.read` directly from the Spring-managed bean under Alice's context. Verify `AccessDeniedException` when reading `report-b`, then call `clearContext()` in `finally`.
8. Write a session test using `MockHttpSession` containing a mocked `SecurityContext`, then explain why it still does not prove the login callback verified the signature.
9. Execute an SP-initiated SAML flow with a test IdP signed by a test certificate, post the `SAMLResponse` form to the ACS, and retain the session across redirects. Do not use `authentication(...)` on post-login requests; verify the final roles/tenant produced by the real converter.
10. Craft responses with an invalid signature, invalid audience, mismatched `InResponseTo`, or expired timestamps. Verify they are rejected **before** method authorization runs. Record where each failure occurs.
11. Have the IdP issue a valid assertion missing `tenant_id` or containing an unknown group. Clearly define the application policy—reject login or allow login with minimal permissions—and write tests enforcing that policy.
12. If the application supports SAML Single Logout, verify that custom converter changes do not drop assertion metadata needed for logout; replay a request after logout using the **old session** without injecting a new mock authentication.

### Expected Outcomes

Learners must distinguish **SAML Response verification** from **post-SAML-login authorization**. `Saml2Authentication` paired with a custom principal and authorities provides an accurate fixture for testing URL and service policies with `MockMvc`, `@PreAuthorize`, and `@WithSecurityContext`. Yet fixtures do not test signatures, audiences, timestamps, replay protection, session creation, or logout. A strong test suite needs both **fast downstream tests** for `200`/`403` and **IdP/SP integration tests** to guard SAML's trust boundary.

### References

- [Spring Security — SAML 2.0 Login Overview](https://docs.spring.io/spring-security/reference/servlet/saml2/login/overview.html)
- [Spring Security — Authenticating SAML Responses](https://docs.spring.io/spring-security/reference/servlet/saml2/login/authentication.html)
- [Spring Security — MockMvc Authentication Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html)
- [Spring Security — Method Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — SAML Migration Guide](https://docs.spring.io/spring-security/reference/migration/servlet/saml2.html)
- [OASIS — SAML 2.0 Specifications](https://docs.oasis-open.org/security/saml/v2.0/)
