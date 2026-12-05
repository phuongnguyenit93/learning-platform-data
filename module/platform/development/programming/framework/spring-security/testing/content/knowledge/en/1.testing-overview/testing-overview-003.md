# Authentication, Principal, Authorities, and SecurityContext in a Test Case

## Learning Objectives

In Spring Security, saying "the test is logged in as user `linh`" still leaves unclear what the test actually set up: a username, a Java principal, a set of `GrantedAuthority` permissions, an `Authentication`, or an entire `SecurityContext`? Misunderstanding these components can cause a test to return `200` or `403` as expected while never passing through the security mechanism that needs verification.

After this lesson, you will be able to:

- Distinguish the `Authentication` object from its principal, credentials, details, and authorities.
- Explain what `SecurityContext` stores, how `SecurityContextHolder` serves Servlet requests, and what role the Reactor context plays in WebFlux.
- Use `@WithMockUser`, `@WithUserDetails`, `user()`, and `@WithSecurityContext` to establish the right identity for a test.
- Interpret `hasRole`, `hasAuthority`, `isAuthenticated`, and `@AuthenticationPrincipal` checks, and understand why a mock principal can differ from a real principal.
- Verify this model through `MockMvc` in Servlet and `WebTestClient` in Reactive, including mock JWT/OAuth2/OIDC principals.
- Write tests that prove both **who is allowed** and **who is denied** under the same policy.

This lesson belongs to the **Overview** section of the **SPRING_SECURITY_TESTING** module, focusing on authentication, authorization, and HTTP protection with `spring-security-test` for Servlet and Reactive applications. The content uses modern Spring Security with Java 17+ and `SecurityFilterChain`/`SecurityWebFilterChain` configuration style.

## 1. Core Model: Four Related Yet Distinct Concepts

Suppose a request is sent to `GET /api/admin/report`. The server needs to know whom that request represents and whether that user holds `ROLE_ADMIN`.

Spring Security typically stores the authentication result according to the following model:

~~~mermaid
flowchart TD
    SC["SecurityContext"] --> A["Authentication"]
    A --> P["principal<br/>Identity: UserDetails / Jwt / OidcUser / custom object"]
    A --> C["credentials<br/>Authentication proof, may have been erased"]
    A --> AU["authorities<br/>Collection&lt;GrantedAuthority&gt;"]
    A --> D["details<br/>Additional request metadata"]
    A --> S["isAuthenticated<br/>Status on the token object"]
    AU --> R1["ROLE_ADMIN"]
    AU --> R2["SCOPE_reports.read"]
    AU --> R3["orders:read"]
~~~

Explanation of each component:

| Component | Role | What the test should verify |
| --- | --- | --- |
| `SecurityContext` | Holds the `Authentication` bound to the current security context. | Does the context contain the required authentication? |
| `Authentication` | Object representing authentication data: identity, authorities, status, and related metadata. | Are `getName()`, principal, authorities, and authentication type right? |
| `principal` | Object representing the identified entity. | Does the principal have the right type and required account ID/claims? |
| `GrantedAuthority` | A specific permission assigned to the authentication. | Does it contain the exact `ROLE_ADMIN` or `SCOPE_reports.read` required by policy? |

### 1.1. Authentication Is the Wrapper Around Identity

The `org.springframework.security.core.Authentication` interface defines key information:

~~~java
Authentication authentication = ...;

Object principal = authentication.getPrincipal();
Object credentials = authentication.getCredentials();
Object details = authentication.getDetails();
Collection<? extends GrantedAuthority> authorities =
    authentication.getAuthorities();

String name = authentication.getName();
boolean authenticated = authentication.isAuthenticated();
~~~

`Authentication` also extends `java.security.Principal`, but the **principal inside Authentication** can be an object of a completely different type. For example:

- In a username/password flow, `Authentication` may be a `UsernamePasswordAuthenticationToken`, while the principal is a `UserDetails`.
- With a JWT resource server, `Authentication` is typically a `JwtAuthenticationToken`, and the principal is a `Jwt` object containing claims.
- With OIDC login, the principal typically implements `OidcUser`, providing information from the ID token and potentially UserInfo.
- With anonymous authentication, the principal may simply be a string such as `anonymousUser`.

**Do not infer the type of `getPrincipal()` solely from `getName()`.** Two different authentication types can share the name `linh` while having very different principals and authorities.

### 1.2. getName() and getPrincipal() Are Not Necessarily Equivalent

`authentication.getName()` provides a name representing the identity as defined by the specific authentication type. Some examples:

| Common Authentication Type | Typical Principal | Typical Name Value |
| --- | --- | --- |
| `UsernamePasswordAuthenticationToken` | `UserDetails` or custom user object | `getUsername()` if principal is `UserDetails`. |
| `JwtAuthenticationToken` | `Jwt` | The `sub` claim in standard configuration; customizable. |
| `OAuth2AuthenticationToken` | `OAuth2User` / `OidcUser` | The name attribute configured for the OAuth2/OIDC principal. |
| `AnonymousAuthenticationToken` | Usually a string | Name representing the anonymous principal. |

This directly affects controllers using `@AuthenticationPrincipal`. A `UserDetails` parameter does not automatically become a JWT principal type, and a project-defined custom principal is not created automatically when you only write `@WithMockUser`.

### 1.3. Credentials and Details Are Not Authorities

`getCredentials()` may contain a password, token, or proof of identity during the authentication phase. After successful authentication, an authentication provider may erase credentials to avoid keeping secrets in memory. Therefore, authorization tests should not depend on credentials still being present.

`getDetails()` usually holds request-related metadata (such as remote address or session ID in some flows), but it **does not represent permissions**. Decisions such as `hasRole("ADMIN")` normally evaluate the authentication's `GrantedAuthority` collection, not credentials or details.

## 2. Authorities: The Unit Spring Security Uses for Authorization Decisions

A `GrantedAuthority` typically exposes a string from `getAuthority()`. For example:

~~~text
ROLE_USER
ROLE_ADMIN
SCOPE_reports.read
orders:approve
tenant:42:read
~~~

Spring Security does not force applications to use a fixed permission list. The strings carry meaning according to the rules your application configures.

### 2.1. Role Is a Convention Built on Top of Authorities

In the default configuration, `hasRole("ADMIN")` checks for the presence of the `ROLE_ADMIN` authority. Conversely, `hasAuthority("ADMIN")` checks for the exact string `ADMIN`, unless the application has a custom mapping mechanism.

| Creation / Check | Related Authority |
| --- | --- |
| `@WithMockUser(roles = "ADMIN")` | Creates `ROLE_ADMIN`. |
| `user("mai").roles("ADMIN")` | Creates `ROLE_ADMIN`. |
| `@WithMockUser(authorities = "ADMIN")` | Creates exact `ADMIN`. |
| `@WithMockUser(authorities = "SCOPE_reports.read")` | Creates exact `SCOPE_reports.read`. |
| `hasRole("ADMIN")` | Usually requires `ROLE_ADMIN`. |
| `hasAuthority("SCOPE_reports.read")` | Requires `SCOPE_reports.read`. |

In `@WithMockUser`, the `roles` and `authorities` attributes work in two distinct ways; when specifying arbitrary authorities, use `authorities` instead of trying to turn a scope into a role.

### 2.2. Why Do JWT Scopes Need Separate Testing?

In a resource server, scopes from a JWT can be mapped to authorities like `SCOPE_reports.read`. The mapping depends on `JwtAuthenticationConverter` and the application's actual authorities converter.

Suppose an endpoint is protected by:

~~~java
.requestMatchers("/api/reports/**")
    .hasAuthority("SCOPE_reports.read")
~~~

A test using `jwt().authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))` **pre-supplies the authority**. It tests the authorization decision for that authority, but it does not prove that the converter can extract scopes from a real JWT correctly.

To test the converter, write a separate test using input claims and the real converter, or an integration test passing through the real JWT authentication path. Separating these two goals helps diagnose failures: is **permission enforcement** wrong or is **claim mapping** wrong?

## 3. SecurityContext: Where Authentication Lives During Processing

Conceptually, `SecurityContext` is simply the container holding the active `Authentication`:

~~~java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
~~~

However, **how the context is propagated through the execution flow** depends on the application model.

### 3.1. Servlet: SecurityContextHolder and ThreadLocal

In Servlet applications, Spring Security filters set up and clear the security context for each request. With the default strategy, `SecurityContextHolder` stores the context in a `ThreadLocal` so code executing within the request thread can call:

~~~java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
~~~

Key points to remember:

1. One request's context must never automatically be treated as another request's context.
2. Spring Security manages clearing the context after a request; tests should not expect `SecurityContextHolder` to still hold the request's authentication after `MockMvc.perform(...)` completes.
3. If code switches to another thread via an executor or `@Async`, `ThreadLocal` does not automatically guarantee authentication propagation. The application must use an appropriate context propagation mechanism.
4. Having a `SecurityContext` during a request does not mean **a session was saved**. To prove session login/persistence, write dedicated session lifecycle tests.

### 3.2. Reactive: Reactor Context Instead of ThreadLocal

In WebFlux, a request can hop across multiple threads while executing `Mono`/`Flux`. Spring Security propagates the context via the Reactor context, and the access API is:

~~~java
Mono<Authentication> currentAuthentication =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication);
~~~

Do not call `SecurityContextHolder.getContext()` inside a reactive pipeline and assume it holds the current user. In Reactive, retrieving authentication must be tied to the **subscription** and the request's Reactor context.

### 3.3. Test Listeners Set Up and Clean Up the Context

When using `@WithMockUser`, Spring Security Test coordinates with Spring Test to create a `SecurityContext` before the test runs and clear it afterward. This prevents identities from leaking between tests, provided you do not introduce custom global context storage or retain improper references.

If you manually set authentication using `SecurityContextHolder.setContext(...)` in a standalone test, actively restore or clear the context in a `finally`/cleanup block to avoid affecting other tests. For most tests, prefer annotations or request post-processors because their lifecycle is managed by the framework.

## 4. Self-Contained Servlet Example: Observing Principal and Authorities

### 4.1. Configuring a Minimal Spring MVC Application

The following example defines two APIs: an endpoint to **observe** the current authentication in a learning environment, and an admin-only endpoint.

~~~java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.ResponseEntity;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
class LessonSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class IdentityController {

    @GetMapping("/api/identity")
    Map<String, Object> identity(Authentication authentication) {
        return Map.of(
            "name", authentication.getName(),
            "principalType",
                authentication.getPrincipal().getClass().getSimpleName(),
            "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList()
        );
    }

    @GetMapping("/api/admin/report")
    ResponseEntity<String> adminReport() {
        return ResponseEntity.ok("secret-report");
    }
}
~~~

This code assumes a Spring Boot MVC application that loads both classes into the application context. The `/api/identity` endpoint intentionally returns the principal type and authorities so learners can inspect the structure; in production systems, do not expose internal security metadata unless there is a clear product requirement.

The tests below use `spring-security-test` and the two familiar test dependencies:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

To verify Servlet configuration, use `@SpringBootTest` and `@AutoConfigureMockMvc`. Spring Boot typically registers the context's security filters with `MockMvc`. If you create `MockMvc` manually using `MockMvcBuilders.webAppContextSetup(context)`, apply `.apply(springSecurity())` to integrate the security testing support properly.

### 4.2. @WithMockUser Attaches Authentication for a Test Method

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class IdentityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void mockUserHasExpectedNameAndRole() throws Exception {
        mvc.perform(get("/api/identity"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("linh"))
            .andExpect(jsonPath("$.authorities[0]").value("ROLE_USER"));
    }

    @Test
    @WithMockUser(username = "linh", roles = "USER")
    void userCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "mai", roles = "ADMIN")
    void adminCanReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report"))
            .andExpect(status().isOk())
            .andExpect(content().string("secret-report"));
    }

    @Test
    void anonymousRequestNeedsAuthentication() throws Exception {
        mvc.perform(get("/api/identity"))
            .andExpect(status().isUnauthorized());
    }
}
~~~

The first test proves what values the endpoint sees after Spring Security processes the request. The next two tests form a **denied/allowed** pair for `ROLE_ADMIN`. The final test demonstrates unauthenticated behavior with HTTP Basic; if replaced with form login, the result could be a redirect to the login page.

By default, `@WithMockUser` creates a principal of type `org.springframework.security.core.userdetails.User` with authorities matching the annotation. It does not load the user from a database or verify passwords. When no parameters are passed, the annotation defaults to a mock user named `user` with role `USER`.

### 4.3. Inspecting SecurityContext Directly in a Test Case

Sometimes the target is not an endpoint, but the **context contract** consumed by a service. You can inspect the authentication created by the annotation directly:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class AuthenticationContextTest {

    @Test
    @WithMockUser(
        username = "linh",
        authorities = {"orders:read", "orders:write"}
    )
    void annotationInstallsExpectedAuthentication() {
        Authentication authentication =
            SecurityContextHolder.getContext().getAuthentication();

        assertThat(authentication).isNotNull();
        assertThat(authentication.isAuthenticated()).isTrue();
        assertThat(authentication.getName()).isEqualTo("linh");
        assertThat(authentication.getPrincipal())
            .isInstanceOf(UserDetails.class);
        assertThat(authentication.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .containsExactlyInAnyOrder("orders:read", "orders:write");
    }
}
~~~

This example assumes the test class runs with the Spring Test context/JUnit integration that includes `WithSecurityContextTestExecutionListener`, such as with `@SpringBootTest`. **In a plain Java test without the Spring Test listener**, `@WithMockUser` will not automatically populate the context. When bringing this example into a project, add `@SpringBootTest` or an equivalent Spring Test configuration.

This direct test proves the annotation produces the expected data; it does **not** prove the endpoint's `SecurityFilterChain` actually enforces the policy. Therefore, `MockMvc` tests for URL security rules are still needed.

### 4.4. Creating an Identity for a Single Request with user()

In cases requiring multiple identities within the same test method, a request post-processor is more convenient than an annotation:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;

// Each perform call has its own identity for the request.
mvc.perform(get("/api/identity")
        .with(user("linh").roles("USER")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.name").value("linh"));

mvc.perform(get("/api/identity")
        .with(user("mai").authorities(
            new SimpleGrantedAuthority("reports:read"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.authorities[0]").value("reports:read"));
~~~

When writing an actual class, import `SimpleGrantedAuthority` from `org.springframework.security.core.authority`. Unlike `@WithMockUser`, which defines the context for the method, `.with(user(...))` supplies an identity for **that specific request**.

Similarly, the `authentication(customAuthentication)` or `securityContext(customContext)` request processors are helpful when you have already constructed the security object under test. They must be used with proper Spring Security Test and filter chain integration.

## 5. Custom Principals: When @WithMockUser Is Not Enough

Many applications have custom principals holding `accountId`, `tenantId`, or a business identifier. For example, a controller might rely on a custom principal:

~~~java
record AccountPrincipal(String accountId, String email) {}
~~~

If a service or controller expects `AccountPrincipal` while a test only uses `@WithMockUser`, the principal received by default is `UserDetails` and cannot be cast to `AccountPrincipal`. With `@AuthenticationPrincipal AccountPrincipal principal`, the parameter may not resolve as expected when the actual type is incompatible.

### 5.1. @WithUserDetails: Loading a Principal from UserDetailsService

When an application has a `UserDetailsService` returning a custom `UserDetails` type, you can use:

~~~java
@Test
@WithUserDetails("linh")
void loadsPrincipalFromUserDetailsService() {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    // Principal reflects the UserDetails returned by the service in the test context.
}
~~~

Import `org.springframework.security.test.context.support.WithUserDetails` and run inside a Spring Test context containing a `UserDetailsService`. The annotation calls `loadUserByUsername("linh")` to establish the test context. This is still a way to **pre-populate an authenticated identity**; it does not perform password verification like a real login request.

If the project does not use `UserDetailsService`, or the principal does not implement that interface, create an annotation with a custom factory.

### 5.2. @WithSecurityContext Creates Authentication Matching the Domain Model

Example `@WithAccount` annotation creating a principal with a consistent account ID:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.test.context.support.WithSecurityContext;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

record AccountPrincipal(String accountId, String email) {}

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD, ElementType.TYPE})
@WithSecurityContext(factory = WithAccountFactory.class)
@interface WithAccount {
    String accountId() default "acc-101";
}

class WithAccountFactory
        implements WithSecurityContextFactory<WithAccount> {

    @Override
    public SecurityContext createSecurityContext(WithAccount annotation) {
        AccountPrincipal principal = new AccountPrincipal(
            annotation.accountId(), "linh@example.test");

        var authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                principal,
                null,
                List.of(new SimpleGrantedAuthority("ROLE_USER"))
            );

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
~~~

Then assert:

~~~java
@Test
@WithAccount(accountId = "acc-202")
void customPrincipalContainsAccountId() {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    assertThat(authentication.getPrincipal())
        .isInstanceOf(AccountPrincipal.class);

    AccountPrincipal principal =
        (AccountPrincipal) authentication.getPrincipal();

    assertThat(principal.accountId()).isEqualTo("acc-202");
    assertThat(authentication.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("ROLE_USER");
}
~~~

In the example above, the test must run with the Spring Test listener as in section 4.3. Place the principal class, annotation, and factory in test scope or a test-support module so mock helpers are never bundled into production code.

**Two notes when building custom authentication:**

1. Use the proper factory/constructor to represent an authenticated state intentionally. Never set `authenticated = true` on unverified credentials in production code.
2. If business rules read `tenantId`, `accountId`, or other attributes, also test **object-level** authorization with different records. Having `ROLE_USER` alone does not prove a user is blocked from viewing someone else's resources.

## 6. Distinguishing an Anonymous User from a Logged-In Authentication

A common mistake is assuming `SecurityContextHolder.getContext().getAuthentication() != null` means "logged in." In Spring Security, anonymous authentication can place an `AnonymousAuthenticationToken` in the context for an unauthenticated request.

Specifically, `AnonymousAuthenticationToken.isAuthenticated()` can return `true` as the token's state, yet Spring Security still classifies it as **anonymous**, not an authenticated user under the `authenticated()` policy.

To distinguish them, Spring Security uses an anonymous/trust resolver in security expressions. At the test level, verify endpoint behavior or `authenticated()`/`anonymous()` expressions rather than writing `authentication != null && authentication.isAuthenticated()` and treating that as the full security contract.

Spring Security Test provides `@WithAnonymousUser` for tests that require an explicit anonymous context:

~~~java
@Test
@WithAnonymousUser
void explicitAnonymousCannotReadProtectedEndpoint() throws Exception {
    mvc.perform(get("/api/identity"))
        .andExpect(status().isUnauthorized());
}
~~~

Import from `org.springframework.security.test.context.support.WithAnonymousUser`. In the HTTP Basic demo application, protected endpoints respond `401` for anonymous callers; form login may return a redirect depending on configuration.

## 7. JWT, OAuth2, and OIDC: Principals of Different Types Can Come from Multiple Mechanisms

The four components you have learned still exist when an application does not use username/password:

~~~mermaid
flowchart LR
    J["JWT bearer token"] --> JA["JwtAuthenticationToken"]
    O["OAuth2 login"] --> OA["OAuth2AuthenticationToken"]
    I["OIDC login"] --> IA["OAuth2AuthenticationToken with OidcUser"]
    JA --> SC["SecurityContext / authentication"]
    OA --> SC
    IA --> SC
    SC --> AZ["Authorization via authorities/claims"]
~~~

### 7.1. Mock JWT with MockMvc

Suppose the API reads user info from `Authentication` as in section 4. You can attach a mocked JWT authentication:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void jwtPrincipalHasSubjectAndAuthority() throws Exception {
    mvc.perform(get("/api/identity")
            .with(jwt()
                .jwt(token -> token.subject("account-42"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("account-42"))
        .andExpect(jsonPath("$.authorities[0]")
            .value("SCOPE_profile.read"));
}
~~~

This is an **identity-model and authorization test**. It does not pass a JWT string to a decoder to verify signature, expiration, or issuer. When specifying `.authorities(...)`, you also pre-assign the authority list; the test does not verify the algorithm that maps scope claims to authorities.

To verify that the server rejects a tampered or expired token, send an `Authorization: Bearer ...` header through the resource server's authentication filter with an appropriate `JwtDecoder`/validator in the test context. If the decoder is mocked to "throw an error," the test only verifies how the filter handles a simulated failure, not that cryptographic signature validation actually works.

### 7.2. OAuth2/OIDC Mocks for Distinct Principal Types

In Servlet apps, Spring Security Test provides:

- `oauth2Login()`: simulates a successful OAuth2 login session with an `OAuth2User` and authorities.
- `oidcLogin()`: simulates an OpenID Connect logged-in user with an `OidcUser` and identity claims.
- `opaqueToken()`: simulates authentication information from an accepted opaque bearer token.
- `oauth2Client()`: supports testing scenarios where the application holds an authorized OAuth2 client.

Key point to recognize: `@AuthenticationPrincipal Jwt jwt` and `@AuthenticationPrincipal OidcUser user` are two different parameter types. To test logic relying on OIDC attributes, use a mock OIDC principal of the right type; for a JWT resource server, use an appropriate JWT principal.

The mocks above **do not execute the full** authorization code flow, browser redirects, callbacks, nonce/state validation, or token verification at the identity provider. If the application performs those steps, write separate integration tests.

### 7.3. Viewing the Same User Across Authentication Types

A user can appear in the following forms:

| Flow | `authentication.getName()` | Principal | Test Authority |
| --- | --- | --- | --- |
| `@WithMockUser(username = "linh")` | `linh` | Default `UserDetails` | `ROLE_USER` |
| `@WithUserDetails("linh")` | Per `UserDetailsService` | `UserDetails` returned by the app | Per user data. |
| `jwt()` with `sub = "account-42"` | Usually `account-42` | `Jwt` | Mocked scope/authority. |
| `oidcLogin()` | Per mock OIDC principal | `OidcUser` | Mocked OIDC/OAuth2 authorities. |
| `@WithAccount(accountId = "acc-202")` | Depends on custom authentication's `getName()` | `AccountPrincipal` | `ROLE_USER` per factory. |

If the application depends on a stable identifier such as `accountId`, explicitly define how to extract it from the principal/claims for each login mechanism. `getName()` may suffice for a single app but is often insufficient as an identity key across multiple identity providers.

## 8. Reactive/WebFlux: Putting Authentication into the Reactor Context

In WebFlux, a mock identity that is not placed into the proper Reactor context can "disappear" when the execution chain switches threads. Spring Security Test provides configurers for `WebTestClient` to avoid manual `ThreadLocal` setup.

### 8.1. A Handler Reading the Reactive Context

In a **separate** WebFlux application with `spring-boot-starter-webflux` and a `SecurityWebFilterChain` configuration:

~~~java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@Configuration
class ReactiveLessonSecurity {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}

@RestController
class ReactiveIdentityController {

    @GetMapping("/api/reactive/identity")
    Mono<Map<String, Object>> identity() {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> {
                Authentication authentication = context.getAuthentication();
                return Map.<String, Object>of(
                    "name", authentication.getName(),
                    "authorities",
                    authentication.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .sorted()
                        .toList()
                );
            });
    }

    @GetMapping("/api/admin/report")
    Mono<String> adminReport() {
        return Mono.just("secret-report");
    }
}
~~~

The handler explicitly retrieves the context from `ReactiveSecurityContextHolder`. This is suitable for learning code demonstrating the Reactor context; in real applications, WebFlux also offers principal/controller argument resolution to reduce direct holder access.

### 8.2. Attaching mockUser and mockJwt to WebTestClient

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.*;

@SpringBootTest
class ReactiveIdentityTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void mockUserAppearsInReactiveContext() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get().uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("linh")
            .jsonPath("$.authorities[0]").isEqualTo("ROLE_USER");
    }

    @Test
    void roleDeterminesAdminAccess() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get().uri("/api/admin/report")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("mai").roles("ADMIN"))
            .get().uri("/api/admin/report")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void mockJwtUsesSubjectAsName() {
        client.mutateWith(mockJwt()
                .jwt(token -> token.subject("account-42"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile.read")))
            .get().uri("/api/reactive/identity")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.name").isEqualTo("account-42");
    }
}
~~~

`SecurityMockServerConfigurers.springSecurity()` integrates security for a `WebTestClient` bound to an application context. `mockUser()` creates a mock authentication per request; `mockJwt()` creates a mock JWT authentication in a Reactive environment.

**Important scope note:** these mock configurers are useful when `WebTestClient` is bound to the test's mock server/application context. If `WebTestClient` is bound to a running server over HTTP, such as in a `RANDOM_PORT` test, a mock principal in the test JVM is not sent automatically to the real server. In that case, send credentials or a bearer token over HTTP.

In addition, `Mono`/`Flux` generally execute only when subscribed. With Reactive method security, use `StepVerifier` or an assertion step that actually subscribes to ensure authorization is triggered.

## 9. What Should a Test Assert?

A test can operate at multiple levels:

| Purpose | What to Set Up | What to Assert | Not Yet Proven |
| --- | --- | --- | --- |
| Test `SecurityContext` | `@WithMockUser` or custom `@WithSecurityContext` | Principal type/name, authorities, token state. | Whether endpoints/filter chains enforce permissions properly. |
| Test Servlet URL authorization | `MockMvc` with `user()`, `@WithMockUser`, or `jwt()` | 200/403 for authorized/unauthorized callers, response body. | That passwords or JWT signatures are actually verified. |
| Test method security | Spring bean + `@PreAuthorize` and mock context | Unauthorized caller gets `AccessDeniedException`; authorized caller runs. | Web filter URL protection rules. |
| Test real authentication | Send HTTP Basic/form login/bearer token through real pipeline | Invalid credentials/tokens rejected, valid ones accepted. | All business-data authorization cases. |
| Test Reactive authorization | `WebTestClient` bound to context + `mockUser()`/`mockJwt()` | Policy enforced in WebFilter/Reactor context. | Authentication against a real remote server over the network. |
| Test resource-level authorization | Principal with accountId/tenantId and owned data | Same role with different owners yields different results. | Full HTTP mechanics if testing only a domain method. |

For example, when meeting the requirement "only admins can view the report," a good test has **at least two cases**:

~~~java
mvc.perform(get("/api/admin/report")
        .with(user("linh").roles("USER")))
    .andExpect(status().isForbidden());

mvc.perform(get("/api/admin/report")
        .with(user("mai").roles("ADMIN")))
    .andExpect(status().isOk());
~~~

If only the second test exists, accidentally allowing **everyone** access would still let the test pass. If the endpoint uses `POST`, provide a valid CSRF token in the **role** test cases; otherwise, a `403` response might come from CSRF rather than the role check.

## 10. Common Pitfalls with Authentication and SecurityContext

### 10.1. Assuming Any Non-Null Authentication Means Logged In

Anonymous authentication can create an `Authentication` with principal `anonymousUser`. Even `isAuthenticated()` should not be used alone to reimplement Spring Security's full "logged in" concept. Use standard expressions/policies and test access outcomes.

### 10.2. Confusing Roles with Authorities

`roles("ADMIN")` normally creates `ROLE_ADMIN`, whereas `authorities("ADMIN")` creates exact `ADMIN`. When checking `hasAuthority("SCOPE_reports.read")`, grant `SCOPE_reports.read` rather than assuming `ROLE_reports.read` is equivalent.

### 10.3. Casting the Principal Without Checking the Authentication Mechanism

`@WithMockUser` does not create a custom `AccountPrincipal`; `jwt()` normally creates a `Jwt` principal; `oidcLogin()` creates an `OidcUser`. If a controller uses `@AuthenticationPrincipal` with a specific type, the test must construct that exact type or test the application's principal mapping.

### 10.4. Reading SecurityContextHolder After MockMvc.perform

Inside the filter chain, the context is bound to the request; when the request finishes, Spring Security may clear the context. To inspect the authentication received by a controller, assert on the response or use a test-specific recording mechanism. Do not rely on `SecurityContextHolder` retaining the identity after `perform` returns.

### 10.5. Using SecurityContextHolder Inside a Reactive Pipeline

Reactive execution is not guaranteed to remain on the same thread. Use `ReactiveSecurityContextHolder` and the `WebTestClient` utilities designed for WebFlux.

### 10.6. Assuming Mock Principals Prove Passwords or JWTs Are Valid

Mock authentication bypasses the corresponding credential verification steps. Write separate tests sending real credentials/tokens when you need to verify authentication, decoders, login sessions, or OAuth2/OIDC flows.

### 10.7. Testing Method Security on an Object Created with new

With `@PreAuthorize`, calls must pass through a Spring-managed bean/interceptor. Manually instantiating a service with `new` can bypass the security mechanism and produce false conclusions.

### 10.8. Setting the Context Manually and Forgetting to Clean Up

Using `SecurityContextHolder.setContext(...)` in a test without cleanup can cause subsequent tests to inherit an unintended identity. Use `@WithMockUser`/custom annotations or ensure cleanup when manipulating it manually.

## 11. Reinforcement Exercises

Practice on the Servlet application in section 4, then try section 8 if using WebFlux:

1. **Observe authentication:** run with `@WithMockUser(username = "linh", roles = "USER")`. Print or assert `getName()`, the principal type, and the list of authorities.
2. **Switch role to authority:** replace `roles = "ADMIN"` with `authorities = "ADMIN"`. Observe the `hasRole("ADMIN")` test outcome change and explain why.
3. **Customize the principal:** use `@WithAccount(accountId = "acc-202")`; write a test verifying `accountId` and checking ownership of a sample resource.
4. **Compare request-level and method-level:** use `user("linh")` for a `MockMvc` request, then use `@WithMockUser` in a test reading `SecurityContextHolder` directly. State the lifecycle of each mechanism.
5. **Mock JWT:** create a JWT with subject `account-42` and authority `SCOPE_profile.read`. Verify `getName()` and the authority in the endpoint. Explain why this test does not verify the JWT signature.
6. **Reactive:** use `mockUser()` and `mockJwt()` with `WebTestClient`. Verify `ReactiveSecurityContextHolder` returns the right user in the handler.
7. **Denial cases:** every sensitive permission must have both an allowed caller and an unauthorized caller. Temporarily remove the restriction rule in a test environment and confirm the denial test catches the regression.

### Self-Check Questions

- Why are `Authentication` and `getPrincipal()` not the same concept?
- Why does `@WithMockUser(username = "linh")` not guarantee the controller receives an `AccountPrincipal`?
- Which authority does `hasRole("ADMIN")` look for by default?
- If a JWT claim has `scope = "reports.read"` but the test manually sets `SCOPE_reports.read`, which component has **not** been verified?
- Why does WebFlux use `ReactiveSecurityContextHolder` instead of accessing a `ThreadLocal`-based holder?
- Why might a `POST` request returning `403` still fail to prove that the role check works?

## 12. Key Takeaways

**Authentication** is security information organized into an object; the **principal** is the identity inside that object; **authorities** are the permission set evaluated by authorization policies; **SecurityContext** holds the active authentication in the execution context.

In Servlet apps, tests use `MockMvc`, `@WithMockUser`, or request post-processors to establish a context compatible with the security filter chain. In Reactive apps, `WebTestClient` and the Reactor context play the corresponding role. These mock tools let you verify with high precision whether **a principal with a specific set of authorities is granted or denied access**, while credential authentication, JWT verification, or full OAuth2/OIDC flows require dedicated integration tests.

When writing every test case, clearly answer three questions: **what type and identifier does the principal actually have, what authorities is the authentication carrying, and has the SecurityContext been propagated to the exact processing layer under test?**
