# @Secured and @RolesAllowed When Enabled

## 1. When Should You Use These Two Annotations?

In the **Method Security** chapter of the **SPRING_SECURITY_TESTING** module, learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications. In Spring Security, alongside flexible expressions such as `@PreAuthorize`, applications can also use two more concise annotation styles to express role-based permissions:

- **`@Secured`** is Spring Security's own annotation accepting the authorities required to invoke a method.
- **`@RolesAllowed`** belongs to the JSR-250/Jakarta Annotations standard, listing the roles allowed to invoke a method.

Both annotations fit simple policies, such as "only ADMIN may approve" or "ADMIN or AUDITOR may view reports." They cannot express complex conditions involving parameters, ownership, or return values the way SpEL in `@PreAuthorize`/`@PostAuthorize` does.

After this lesson, you will be able to:

- Explicitly enable `@Secured` and JSR-250 support in method security.
- Distinguish how `@Secured` specifies authorities versus how `@RolesAllowed` specifies role names.
- Use `@PermitAll` and `@DenyAll` as companion JSR-250 annotations.
- Write allowed/denied tests using `@WithMockUser` against real Spring beans.
- Verify outcomes via `MockMvc`, distinguishing 401, 403, and 200 according to the HTTP configuration.
- Recognize `javax`/`jakarta` namespace differences and limitations when moving configurations to WebFlux.

> **Version scope:** The main Servlet examples use Spring Security 6.x, Spring Boot 3.x, and Jakarta Annotations. Spring Security 7.x continues to support these annotations. For Spring Security 5.x, check the resolved APIs; older projects often use `@EnableGlobalMethodSecurity`. Servlet and Reactive configurations are two distinct mechanisms; do not mix their security-enabling annotations.

## 2. Comparing `@Secured`, `@RolesAllowed`, and `@PreAuthorize`

| Annotation | Ecosystem | How permissions are declared | Enabling support in Servlet |
|---|---|---|---|
| `@Secured` | Spring Security | Literally matched authority strings, often prefixed with `ROLE_` | `@EnableMethodSecurity(securedEnabled = true)` |
| `@RolesAllowed` | JSR-250/Jakarta | Role names; Spring Security adds `ROLE_` by default when checking | `@EnableMethodSecurity(jsr250Enabled = true)` |
| `@PreAuthorize` | Spring Security SpEL | Expressions over roles, authorities, parameters, policy beans... | Enabled by default via `@EnableMethodSecurity` |

Spring Security describes `@Secured` as a legacy option for authorization. `@PreAuthorize` is recommended when expressing new or more complex policies. JSR-250 is a Spring-independent annotation standard, useful when a codebase wants familiar role annotations from the Jakarta ecosystem.

Example expressing the same intent ("only admin may approve"):

~~~java
@Secured("ROLE_ADMIN")
public void approveWithSecured(String id) {
    // ...
}
~~~

~~~java
@RolesAllowed("ADMIN")
public void approveWithRolesAllowed(String id) {
    // ...
}
~~~

~~~java
@PreAuthorize("hasRole('ADMIN')")
public void approveWithExpression(String id) {
    // ...
}
~~~

The styles above match the default role-prefix configuration. However, the checking mechanism and enablement settings differ; do not swap one annotation for another while keeping the permission string unchanged without verifying.

## 3. Enabling Annotation Support in Servlet

An easily missed detail: `@EnableMethodSecurity` enables pre/post annotations by default, but **does not automatically enable `@Secured` or JSR-250**. Configure them explicitly:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
public class MethodSecurityConfig {
}
~~~

The two attributes have distinct meanings:

- **`securedEnabled = true`** registers the interceptor for `@Secured`.
- **`jsr250Enabled = true`** registers the interceptor for `@RolesAllowed`, `@PermitAll`, and `@DenyAll`.

If you only use `@Secured`, only `securedEnabled` is needed. If you only use `@RolesAllowed` or other JSR-250 annotations, only `jsr250Enabled` is needed. Both can be enabled in the same application context if the project genuinely uses both annotation families.

Spring Boot Starter Security does not automatically enable method-level authorization. The configuration class must be loaded into the application context, the service must be a Spring bean, and calls must go through the proxy/interceptor. If a test creates the service with `new`, the annotations are not enforced in standard proxy mode.

### Legacy Configuration in Spring Security 5.x

In some Spring Security 5.x projects, you will encounter:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableGlobalMethodSecurity;

@Configuration
@EnableGlobalMethodSecurity(
    securedEnabled = true,
    jsr250Enabled = true
)
public class LegacyMethodSecurityConfig {
}
~~~

`@EnableMethodSecurity` has been available since Spring Security 5.6 and is the modern configuration. For Spring Security 6/7, use `@EnableMethodSecurity`; avoid copying legacy examples into newer versions without checking compatibility.

## 4. Key Difference: Literal Authorities vs. Role Prefix

This is the easiest place to make mistakes in tests.

### 4.1. `@Secured` Matches Authorities

`@Secured` accepts the required authority strings. If you declare:

~~~java
@Secured("ROLE_ADMIN")
public String adminDashboard() {
    return "ADMIN-DASHBOARD";
}
~~~

`Authentication` must carry the exact `GrantedAuthority` `ROLE_ADMIN`. Therefore:

- `@WithMockUser(roles = "ADMIN")` creates the `ROLE_ADMIN` authority and matches.
- `@WithMockUser(authorities = "ROLE_ADMIN")` also matches because it grants the exact string.
- `@WithMockUser(authorities = "ADMIN")` does not match because the string lacks `ROLE_`.

`@Secured` can also check non-role business authorities:

~~~java
@Secured("invoice:approve")
public String approveInvoice(String id) {
    return "APPROVED-" + id;
}
~~~

In this case, the principal must have the `invoice:approve` authority. Even though the annotation is named `Secured`, its values do not have to be roles; it checks the declared authorities.

Multiple values in `@Secured` mean alternatives: having any one of the listed authorities is enough. Example:

~~~java
@Secured({"ROLE_ADMIN", "ROLE_AUDITOR"})
public String auditReport() {
    return "AUDIT-REPORT";
}
~~~

### 4.2. `@RolesAllowed` Accepts Role Names

With JSR-250, write the role name without the default prefix:

~~~java
import jakarta.annotation.security.RolesAllowed;

@RolesAllowed("ADMIN")
public String adminDashboard() {
    return "ADMIN-DASHBOARD";
}
~~~

Spring Security maps `ADMIN` to the `ROLE_ADMIN` authority by default. Thus `@WithMockUser(roles = "ADMIN")` matches `@RolesAllowed("ADMIN")`.

Do not write `@RolesAllowed("ROLE_ADMIN")` under default configuration, because Spring Security prepends the `ROLE_` role prefix and the checked string can become `ROLE_ROLE_ADMIN`. Only write something different if you have explicitly customized the role prefix and understand the exact manager in use.

Multiple role names in `@RolesAllowed` also represent a list of permitted roles:

~~~java
@RolesAllowed({"ADMIN", "AUDITOR"})
public String auditReport() {
    return "AUDIT-REPORT";
}
~~~

Anyone holding one of the declared roles may invoke the method. Because `@RolesAllowed` describes roles, for non-role permissions like `document:read` or `invoice:approve`, consider `@Secured` or `@PreAuthorize`.

### 4.3. Test Data Comparison Table

| Method configuration | Authentication in test | Outcome |
|---|---|---|
| `@Secured("ROLE_ADMIN")` | `@WithMockUser(roles = "ADMIN")` | Allowed |
| `@Secured("ROLE_ADMIN")` | `@WithMockUser(authorities = "ADMIN")` | Denied |
| `@Secured("invoice:approve")` | `@WithMockUser(authorities = "invoice:approve")` | Allowed |
| `@RolesAllowed("ADMIN")` | `@WithMockUser(roles = "ADMIN")` | Allowed |
| `@RolesAllowed("ADMIN")` | `@WithMockUser(authorities = "ROLE_ADMIN")` | Allowed |
| `@RolesAllowed("ADMIN")` | `@WithMockUser(authorities = "ADMIN")` | Denied under default role prefix |
| `@RolesAllowed({"ADMIN", "AUDITOR"})` | `@WithMockUser(roles = "AUDITOR")` | Allowed |

The `roles` and `authorities` attributes of `@WithMockUser` serve two different ways of building `GrantedAuthority`. With `roles`, Spring Test prepends `ROLE_`. With `authorities`, the string is kept verbatim. Do not specify non-empty values for both attributes in the same `@WithMockUser`.

## 5. Additional JSR-250 Annotations: `@PermitAll` and `@DenyAll`

When `jsr250Enabled` is turned on, Spring Security also supports two companion JSR-250 annotations:

- **`@PermitAll`** allows any caller to invoke the method under the method security policy.
- **`@DenyAll`** denies every caller, including principals with administrative roles.

Example:

~~~java
import jakarta.annotation.security.DenyAll;
import jakarta.annotation.security.PermitAll;
import jakarta.annotation.security.RolesAllowed;
import org.springframework.stereotype.Service;

@Service
public class Jsr250Operations {

    @RolesAllowed("ADMIN")
    public String approve() {
        return "APPROVED";
    }

    @RolesAllowed({"ADMIN", "AUDITOR"})
    public String readAuditReport() {
        return "AUDIT-REPORT";
    }

    @PermitAll
    public String publicStatus() {
        return "SERVICE-AVAILABLE";
    }

    @DenyAll
    public String disabledOperation() {
        return "UNAVAILABLE";
    }
}
~~~

`@PermitAll` only describes the decision at the method layer. If an HTTP request is still blocked by a URL rule, an authentication entry point, or another filter, callers will not necessarily reach the endpoint. Conversely, `@DenyAll` can be useful when a method must be intentionally locked down while keeping its implementation for reference or another flow.

Do not confuse `@PermitAll` with `@PreAuthorize("permitAll")` in every configuration detail; they belong to different annotations and interceptors. If an application uses multiple kinds of method-security annotations, establish clear conventions and avoid stacking multiple annotation families onto the same method in ways that create confusing conditions.

## 6. `javax` vs. `jakarta` Namespaces for `@RolesAllowed`

The annotation name remains `RolesAllowed`, but its package depends on the Jakarta/Java EE generation your application uses:

| Common platform | Import |
|---|---|
| Spring Boot 3.x / Spring Framework 6.x / Spring Security 6.x | `jakarta.annotation.security.RolesAllowed` |
| Spring Boot 2.x / Spring Security 5.x projects still using Java EE namespace | `javax.annotation.security.RolesAllowed` |

Modern import example:

~~~java
import jakarta.annotation.security.RolesAllowed;
~~~

Legacy import example:

~~~java
import javax.annotation.security.RolesAllowed;
~~~

Do not mix both packages in the same application context. They are two distinct classes even though they share the same annotation name. If the compiler cannot find `jakarta.annotation.security.RolesAllowed`, check the Jakarta Annotations dependency; depending on your application's dependency management, you may need `jakarta.annotation:jakarta.annotation-api`. For Spring Security 5.x projects using `javax`, keep the corresponding namespace and check API versions.

`@Secured` does not change packages across the `javax`/`jakarta` transition:

~~~java
import org.springframework.security.access.annotation.Secured;
~~~

## 7. Organizing Services for Testing

Split the example into two services so each annotation family has clear configuration and tests.

~~~java
// LegacyAuthorityService.java
import org.springframework.security.access.annotation.Secured;
import org.springframework.stereotype.Service;

@Service
public class LegacyAuthorityService {

    @Secured("ROLE_ADMIN")
    public String adminTask() {
        return "ADMIN-TASK";
    }

    @Secured({"ROLE_ADMIN", "ROLE_EDITOR"})
    public String editContent() {
        return "CONTENT-EDITED";
    }

    @Secured("invoice:approve")
    public String approveInvoice() {
        return "INVOICE-APPROVED";
    }
}
~~~

~~~java
// Jsr250Service.java
import jakarta.annotation.security.DenyAll;
import jakarta.annotation.security.PermitAll;
import jakarta.annotation.security.RolesAllowed;
import org.springframework.stereotype.Service;

@Service
public class Jsr250Service {

    @RolesAllowed("ADMIN")
    public String adminTask() {
        return "ADMIN-TASK";
    }

    @RolesAllowed({"ADMIN", "AUDITOR"})
    public String auditTask() {
        return "AUDIT-TASK";
    }

    @PermitAll
    public String publicTask() {
        return "PUBLIC-TASK";
    }

    @DenyAll
    public String closedTask() {
        return "CLOSED";
    }
}
~~~

Methods are invoked through Spring-injected beans. Do not use `new LegacyAuthorityService()` or `new Jsr250Service()` in tests to claim annotations work, as doing so bypasses the method-security proxy.

## 8. Testing Directly with `@WithMockUser`

Use `@SpringBootTest` so Spring loads the method security configuration and both real services. Positive and negative tests:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithAnonymousUser;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class LegacyMethodAnnotationsTest {

    @Autowired
    LegacyAuthorityService legacy;

    @Autowired
    Jsr250Service jsr250;

    @Test
    @WithMockUser(roles = "ADMIN")
    void securedAllowsAdminRole() {
        assertEquals("ADMIN-TASK", legacy.adminTask());
    }

    @Test
    @WithMockUser(roles = "USER")
    void securedDeniesOrdinaryUser() {
        assertThrows(AccessDeniedException.class,
            () -> legacy.adminTask());
    }

    @Test
    @WithMockUser(authorities = "ADMIN")
    void securedRequiresExactAuthority() {
        assertThrows(AccessDeniedException.class,
            () -> legacy.adminTask());
    }

    @Test
    @WithMockUser(roles = "EDITOR")
    void securedAllowsOneOfDeclaredAuthorities() {
        assertEquals("CONTENT-EDITED", legacy.editContent());
    }

    @Test
    @WithMockUser(authorities = "invoice:approve")
    void securedSupportsBusinessAuthority() {
        assertEquals("INVOICE-APPROVED", legacy.approveInvoice());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void rolesAllowedMapsRoleNameToDefaultRoleAuthority() {
        assertEquals("ADMIN-TASK", jsr250.adminTask());
    }

    @Test
    @WithMockUser(roles = "AUDITOR")
    void rolesAllowedAcceptsAnotherDeclaredRole() {
        assertEquals("AUDIT-TASK", jsr250.auditTask());
    }

    @Test
    @WithMockUser(authorities = "ADMIN")
    void rolesAllowedUsesRolePrefixByDefault() {
        assertThrows(AccessDeniedException.class,
            () -> jsr250.adminTask());
    }

    @Test
    @WithAnonymousUser
    void permitAllAllowsAnonymousMethodInvocation() {
        assertEquals("PUBLIC-TASK", jsr250.publicTask());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void denyAllRejectsEvenAdministrator() {
        assertThrows(AccessDeniedException.class,
            () -> jsr250.closedTask());
    }
}
~~~

These tests prove each rule independently:

- The `roles = "ADMIN"` test confirms `@Secured("ROLE_ADMIN")` and `@RolesAllowed("ADMIN")` can accept the same `ROLE_ADMIN` authority, even though the two annotations use different declaration syntax.
- The `authorities = "ADMIN"` test intentionally creates a string without `ROLE_` to demonstrate the difference.
- The `invoice:approve` test proves `@Secured` can use custom business authorities, not only roles.
- The `@PermitAll` and `@DenyAll` tests prove both JSR-250 annotations take effect when `jsr250Enabled` is enabled.

If `securedEnabled` or `jsr250Enabled` is omitted from the configuration, the corresponding tests no longer verify the intended policy; a method can be called normally because the interceptor was never registered. Therefore, **denied tests** are mandatory, not just passing admin tests.

## 9. Testing Over HTTP Servlet with `MockMvc`

Service tests verify the method interceptor. `MockMvc` adds verification of the controller, filter chain, and how authorization errors are mapped to HTTP responses.

Controller calling the services:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/legacy")
public class LegacyAuthorizationController {

    private final LegacyAuthorityService legacy;
    private final Jsr250Service jsr250;

    public LegacyAuthorizationController(
            LegacyAuthorityService legacy,
            Jsr250Service jsr250) {
        this.legacy = legacy;
        this.jsr250 = jsr250;
    }

    @GetMapping("/secured")
    public String secured() {
        return legacy.adminTask();
    }

    @GetMapping("/roles-allowed")
    public String rolesAllowed() {
        return jsr250.adminTask();
    }

    @GetMapping("/public")
    public String publicStatus() {
        return jsr250.publicTask();
    }
}
~~~

To isolate method authorization in this exercise, configure HTTP Basic and allow requests to reach the controller:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class DemoHttpSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Global `permitAll()` only serves to highlight the method security layer in this lesson. Real applications still need proper URL rules, authentication, CSRF, and error handling.

`MockMvc` test with Spring Boot 3.x:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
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
class LegacyMethodAnnotationsHttpTest {

    @Autowired
    MockMvc mvc;

    @Test
    void adminCanCallSecuredEndpoint() throws Exception {
        mvc.perform(get("/legacy/secured")
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("ADMIN-TASK"));
    }

    @Test
    void ordinaryUserGetsForbiddenFromSecuredEndpoint() throws Exception {
        mvc.perform(get("/legacy/secured")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanCallRolesAllowedEndpoint() throws Exception {
        mvc.perform(get("/legacy/roles-allowed")
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("ADMIN-TASK"));
    }

    @Test
    void userWithoutRoleGetsForbiddenFromRolesAllowedEndpoint()
            throws Exception {
        mvc.perform(get("/legacy/roles-allowed")
                .with(user("lan").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousCallerGets401WithHttpBasicEntryPoint() throws Exception {
        mvc.perform(get("/legacy/secured"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

The statuses in the example depend on HTTP Basic and the filter chain configuration shown:

- **200 OK**: the principal has a matching authority, and the method is invoked.
- **403 Forbidden**: the principal is authenticated but lacks the required authority/role.
- **401 Unauthorized**: the caller is unauthenticated; the HTTP Basic entry point challenges for authentication when method security denies an anonymous caller.

If the application uses form login, the entry point may redirect instead of returning 401. If a URL rule blocks the request before reaching the controller, 403 may originate from the filter chain rather than `@Secured`/`@RolesAllowed`. Therefore, combine direct tests against the real service with HTTP tests. When using `@WebMvcTest` and replacing the service with a mock, controller tests no longer prove annotations on the real service.

## 10. JWT, OAuth2, and OIDC: Annotations Check Granted Authorities

`@Secured` and `@RolesAllowed` do not read JWT claims directly. They inspect `GrantedAuthority` instances on `Authentication`. Thus, when using a resource server, ensure the converter produces the exact authorities required by the annotations.

Example method:

~~~java
@Secured("ROLE_ADMIN")
public String approve() {
    return "APPROVED";
}
~~~

If the JWT converter produces the `ROLE_ADMIN` authority, it can be tested with `MockMvc`:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

mvc.perform(get("/legacy/secured")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("ROLE_ADMIN"))))
    .andExpect(status().isOk());
~~~

The snippet above requires an endpoint that actually invokes the method annotated with `@Secured("ROLE_ADMIN")`. `jwt()` creates a mock `Authentication` to test authorization; it does not verify token signatures, issuer, audience, or identity provider calls. OAuth2 Login/OIDC Login have their own helpers such as `oauth2Login()` and `oidcLogin()`; those tests must also grant authorities matching the annotations.

A JWT carrying scope `documents.read` is normally converted to `SCOPE_documents.read`, not automatically turned into `ROLE_ADMIN`. If an endpoint uses `@RolesAllowed("ADMIN")`, the converter must grant `ROLE_ADMIN` (or match your customized role prefix). Verify the authorities produced after conversion rather than assuming scope names and role names are interchangeable.

## 11. WebFlux/Reactive: Separate Configuration and Annotation Limits

Reactive method security uses Reactor Context and requires methods returning a `Publisher` such as `Mono` or `Flux` to integrate with that context. Basic configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableReactiveMethodSecurity;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;

@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
public class ReactiveSecurityConfig {
}
~~~

In Spring Security 6.x, Reactive `AuthorizationManager` mode is enabled by default; in Spring Security 5.8 you may see explicit `useAuthorizationManager = true`. Reactive method security has its own API and interceptors and does not use Servlet's `@EnableMethodSecurity(securedEnabled = true)`.

The Reactive 6.5 documentation describes `AuthorizationManager` mode as JSR-250 compatible, yet Reactive examples primarily demonstrate `@PreAuthorize` and do not provide a `securedEnabled` flag equivalent to Servlet. Therefore, do not copy Servlet's `@Secured` enablement configuration to Reactive or infer from a Servlet test that those annotations are active on WebFlux. If a reactive service needs a role policy that works consistently, `@PreAuthorize("hasRole('ADMIN')")` is the expression directly demonstrated in Reactive documentation; if a project wants to use `@RolesAllowed`, verify it against your exact version with a WebFlux integration test.

Example reactive service using an expression policy:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ReactiveAdminService {

    @PreAuthorize("hasRole('ADMIN')")
    public Mono<String> adminTask() {
        return Mono.just("REACTIVE-ADMIN-TASK");
    }
}
~~~

`WebTestClient` verifying the HTTP path with a reactive mock user:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
class ReactiveAdminSecurityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void adminCanInvokeReactiveMethod() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
            .get().uri("/reactive/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class)
            .isEqualTo("REACTIVE-ADMIN-TASK");
    }

    @Test
    void ordinaryUserIsDenied() {
        client.mutateWith(mockUser("lan").roles("USER"))
            .get().uri("/reactive/admin")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

The example requires a WebFlux controller `GET /reactive/admin` invoking `ReactiveAdminService.adminTask()` and a matching `SecurityWebFilterChain`. The test must load `ReactiveSecurityConfig` and a Spring WebFlux application context. `WebTestClient` sends the request and subscribes to the `Mono`, allowing observation of the authorization decision. If calling the service directly, use `StepVerifier` in an appropriate reactive security context.

**Important scope note:** The WebFlux snippet above tests `@PreAuthorize`, not claiming `@Secured` is enabled in Reactive. For the specific coverage of `@Secured` and `@RolesAllowed`, the full testing and flag configuration in earlier sections apply to Servlet method security; Reactive requires verifying annotation support per release and its own API.

## 12. Common Errors and How to Fix Them

| Symptom | Cause | How to check |
|---|---|---|
| `@Secured` is present, yet users without permission can still call it. | `securedEnabled` not enabled, or bean bypasses the Spring proxy. | Check `@EnableMethodSecurity(securedEnabled = true)`, inject the real bean, and add negative tests. |
| `@RolesAllowed` has no effect. | `jsr250Enabled` not enabled, or wrong namespace import. | Enable `jsr250Enabled`, check `jakarta`/`javax`, and inspect dependencies. |
| `@Secured("ROLE_ADMIN")` denies `@WithMockUser(roles = "ADMIN")`. | Test may not call the proxied bean, or actual authorities were modified. | Inspect `Authentication` authorities and test the real service directly. |
| `@Secured("ADMIN")` is denied. | `@Secured` matches literal authorities; test grants `ROLE_ADMIN`. | Use `@Secured("ROLE_ADMIN")` or intentionally grant the `ADMIN` authority. |
| `@RolesAllowed("ROLE_ADMIN")` is denied. | Default role prefix prepends `ROLE_`, producing `ROLE_ROLE_ADMIN`. | Use `@RolesAllowed("ADMIN")` under default configuration. |
| `roles` and `authorities` tests behave differently. | `roles` automatically prepends `ROLE_`; `authorities` preserves the string verbatim. | Use the matching `@WithMockUser` attribute for the annotation under test. |
| `@PermitAll` is unreachable over HTTP. | HTTP filter chain still requires authentication or another URL policy blocks it. | Separate method-level decisions from request-level decisions. |
| `@DenyAll` does not deny in tests. | JSR-250 interceptor not enabled, or test calls an unproxied object. | Enable `jsr250Enabled` and call the real bean. |
| `MockMvc` test receives 302 instead of 401. | Application uses a form-login entry point. | Inspect the authentication entry point instead of assuming HTTP Basic. |
| `MockMvc` test receives 403 without running the method annotation. | URL rule/CSRF blocked the request before reaching the service. | Combine direct service tests with HTTP tests. |
| JWT scope fails `@RolesAllowed`. | Scope maps to `SCOPE_...`, not `ROLE_ADMIN`. | Inspect the JWT converter and actual `GrantedAuthority` instances. |
| Running on WebFlux, but Servlet annotations do not work. | Reactive method security uses its own configuration and interceptors. | Check your version's Reactive API; use `@PreAuthorize` when portable policies are needed. |

Do not place both `@Secured` and `@RolesAllowed` on the same method expecting two conditions to automatically combine with `AND`. The two annotations belong to different interceptors and can create unpredictable or conflicting setups. If multiple conditions are required simultaneously, express them clearly with a single `@PreAuthorize`, such as `hasRole('ADMIN') and hasAuthority('invoice:approve')`.

## 13. Practice Exercises and Completion Criteria

1. Enable `@EnableMethodSecurity(securedEnabled = true)` and create a service with `@Secured("ROLE_ADMIN")`. Use `@WithMockUser(roles = "ADMIN")` to prove access is allowed, and `roles = "USER"` to prove access is denied.
2. Add `@Secured("invoice:approve")` and test with `authorities = "invoice:approve"`. Explain why `roles = "ADMIN"` does not automatically grant this business authority.
3. Enable `jsr250Enabled = true` and create `@RolesAllowed("ADMIN")` and `@RolesAllowed({"ADMIN", "AUDITOR"})`. Verify the default role prefix behavior using both `roles` and `authorities`.
4. Add `@PermitAll` and `@DenyAll`. Verify anonymous callers can invoke the public method and even an administrator is denied on the closed method.
5. Create a `MockMvc` controller calling the real service and verify `200`/`403`/`401` under HTTP Basic. Try swapping the entry point and explain how the response changes.
6. Create a mock JWT carrying `ROLE_ADMIN` and test the endpoint; change the authority to `SCOPE_documents.read` and observe the outcome while the policy still requires the role.
7. With WebFlux, enable `@EnableReactiveMethodSecurity`, create a `Mono`-returning method with `@PreAuthorize`, and use `WebTestClient` to test admin/user roles. If `@RolesAllowed` is needed on Reactive, verify support in your specific release rather than relying on Servlet configuration.
8. Compare a simple policy written with `@Secured`/`@RolesAllowed` against the equivalent `@PreAuthorize` expression; identify cases involving parameters or multiple conditions where expressions are advantageous.

**Completion criteria:** Learners enable the proper interceptor for each annotation, accurately distinguish literal authorities from prefixed role names, and prove both allowed and denied cases against real Spring beans. HTTP tests must reflect the active filter chain; Reactive tests must use a reactive context and `WebTestClient` appropriate to the stack.

## References

- [Spring Security 6.5 — Servlet Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html)
- [Spring Security 6.5 — EnableMethodSecurity API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/method/configuration/EnableMethodSecurity.html)
- [Spring Security 6.5 — Jsr250AuthorizationManager API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/authorization/method/Jsr250AuthorizationManager.html)
- [Spring Security 6.5 — Reactive Method Security](https://docs.spring.io/spring-security/reference/6.5/reactive/authorization/method.html)
