# Preserving the Exact Principal Type for `@AuthenticationPrincipal`

In Spring Security, controllers frequently need to read the current identity to know who sent the request, which tenant they belong to, or which account ID they have. The `@AuthenticationPrincipal` annotation retrieves **the principal inside the current `Authentication`** and injects it into a handler parameter. The key requirement is that the parameter type must match the principal type actually supplied by the authentication mechanism.

A test can return `200` and still fail to test the right principal if the fixture supplies the wrong type. For example, `@WithMockUser` typically creates a standard Spring Security `User` principal; if the controller requires a custom `AccountPrincipal`, the test must supply that exact object. This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module, focusing on the data-type contract between authentication, principal, controller, and test fixtures.

## 1. What Does `@AuthenticationPrincipal` Extract from a Request?

`@AuthenticationPrincipal` resides in package `org.springframework.security.core.annotation`. It marks a handler parameter so Spring Security extracts the principal from `Authentication.getPrincipal()` in the current `SecurityContext`.

Overview of the resolution flow:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Security filter chain"]
    B --> C["SecurityContext containing Authentication"]
    C --> D["Authentication.getPrincipal()"]
    D --> E["AuthenticationPrincipalArgumentResolver"]
    E --> F["Controller parameter @AuthenticationPrincipal"]
```

Example controller reading the username from a standard principal:

```java
@GetMapping("/api/me")
String me(@AuthenticationPrincipal UserDetails user) {
    return user.getUsername();
}
```

Here the `user` parameter is the principal, not the entire `Authentication` object. If the controller also needs authentication status or the authority list, accept `Authentication` directly:

```java
@GetMapping("/api/auth-info")
Map<String, Object> authInfo(Authentication authentication) {
    return Map.of(
        "name", authentication.getName(),
        "authorities", authentication.getAuthorities()
    );
}
```

This distinction matters:

| Handler parameter | Value received |
| --- | --- |
| `@AuthenticationPrincipal UserDetails user` | `Authentication.getPrincipal()` if compatible with `UserDetails` |
| `@AuthenticationPrincipal Jwt jwt` | Principal as a `Jwt` object when using a JWT Resource Server |
| `Authentication authentication` | The entire current authentication object |
| `Principal principal` (without `@AuthenticationPrincipal`) | Identity object per Spring MVC argument resolution; use the explicit annotation when you need the principal inside authentication |

`@AuthenticationPrincipal` does not log a user in, does not call `UserDetailsService`, and does not validate tokens. It only reads the principal already present in the request context.

## 2. The Parameter Type Must Match the Principal Type

Principals do not share a single type across all authentication mechanisms. The type depends on how the application creates `Authentication`:

| Mechanism/authentication source | Common principal type |
| --- | --- |
| `user("alice")` in a MockMvc test | `org.springframework.security.core.userdetails.User` |
| `user(customUserDetails)` | The custom `UserDetails` object passed in |
| `@WithMockUser` | Standard `User` created by Spring Security Test |
| `@WithUserDetails` | The `UserDetails` object returned by `UserDetailsService` |
| Custom `UsernamePasswordAuthenticationToken` | Principal placed inside the token by the application |
| OAuth2 Login | `OAuth2User` (often an implementation like `DefaultOAuth2User`) |
| OpenID Connect Login | `OidcUser` |
| OAuth2 Resource Server with JWT | `Jwt` inside `JwtAuthenticationToken` |

Consequently, a controller requiring `AccountPrincipal` needs an authentication whose principal is specifically an `AccountPrincipal`. Matching the username string alone is not enough; **the Java type of the principal is also part of the contract**.

## 3. Creating a Custom Principal Used by the Application

Suppose a multi-tenant application needs a username, account ID, and `tenantId`. We define `AccountPrincipal` implementing `UserDetails`:

```java
import java.util.Collection;
import java.util.List;
import java.util.UUID;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

public final class AccountPrincipal implements UserDetails {

    private final UUID accountId;
    private final String tenantId;
    private final String username;
    private final String password;
    private final List<GrantedAuthority> authorities;

    public AccountPrincipal(
            UUID accountId,
            String tenantId,
            String username,
            String password,
            List<? extends GrantedAuthority> authorities) {
        this.accountId = accountId;
        this.tenantId = tenantId;
        this.username = username;
        this.password = password;
        this.authorities = List.copyOf(authorities);
    }

    public UUID getAccountId() {
        return accountId;
    }

    public String getTenantId() {
        return tenantId;
    }

    @Override
    public String getUsername() {
        return username;
    }

    @Override
    public String getPassword() {
        return password;
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }

    @Override
    public boolean isAccountNonExpired() {
        return true;
    }

    @Override
    public boolean isAccountNonLocked() {
        return true;
    }

    @Override
    public boolean isCredentialsNonExpired() {
        return true;
    }

    @Override
    public boolean isEnabled() {
        return true;
    }

    @Override
    public String toString() {
        // Prevent password from appearing in logs when printing principal.
        return "AccountPrincipal[accountId=" + accountId
                + ", tenantId=" + tenantId
                + ", username=" + username + "]";
    }
}
```

The `accountId` and `tenantId` fields are additional domain data. `getUsername()`, `getPassword()`, `getAuthorities()`, and the status methods satisfy the `UserDetails` contract. The constructor copies the authority list so fixtures cannot be mutated accidentally; `toString()` is overridden so the password is never printed.

In production, passwords must be handled through proper security mechanisms and never returned in responses. In tests using a request post-processor, the password can be a placeholder value because the test does not perform password authentication.

## 4. Controller Requiring the Exact Principal Type

Use `@AuthenticationPrincipal` with `errorOnInvalidType = true` to make the contract explicit:

```java
import java.util.Map;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    @GetMapping("/api/me")
    Map<String, String> me(
            @AuthenticationPrincipal(errorOnInvalidType = true)
            AccountPrincipal account) {

        return Map.of(
                "username", account.getUsername(),
                "accountId", account.getAccountId().toString(),
                "tenantId", account.getTenantId()
        );
    }
}
```

When the parameter has type `AccountPrincipal`, Spring Security takes `Authentication.getPrincipal()` and checks assignability to the parameter type. If the principal has the right type, the controller receives the full object. If the type does not match, `errorOnInvalidType = true` tells the resolver to fail with a type error rather than silently returning `null`.

### Default behavior on type mismatch

`errorOnInvalidType` defaults to `false`. If the principal is incompatible with the parameter type, the resolver returns `null`. That can cause a `NullPointerException` when the controller accesses fields, or produce a misleading response if null-handling code behaves unexpectedly.

With `errorOnInvalidType = true`, the resolver throws a `ClassCastException` when the principal type is incompatible. This is a **principal contract error between authentication and controller**, not a `401` or `403` authorization result. When designing tests, test a mismatched principal type separately so errors are caught at the exact boundary.

### Using an expression when only one attribute is needed

A controller does not always need the entire principal object. `@AuthenticationPrincipal` has an `expression` attribute to extract a single property from the principal:

```java
@GetMapping("/api/my-tenant")
String myTenant(
        @AuthenticationPrincipal(expression = "tenantId")
        String tenantId) {
    return tenantId;
}
```

With `AccountPrincipal` exposing `getTenantId()`, the expression `tenantId` reads that property. Expressions work well for extracting a single value, though when a controller relies on multiple fields or needs stronger type safety, accepting `AccountPrincipal` directly is usually clearer.

## 5. Security and MockMvc Configuration for Testing the Controller

This example requires an authenticated user with the `profile:read` authority to call the endpoint:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
class AccountSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .hasAuthority("profile:read")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Maven test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Spring Boot, use `@SpringBootTest` and `@AutoConfigureMockMvc` so requests flow through the servlet filter chain:

```java
@SpringBootTest
@AutoConfigureMockMvc
class AccountControllerSecurityTest {

    @Autowired
    MockMvc mockMvc;
}
```

If building `MockMvc` manually from `WebApplicationContext`, apply `springSecurity()`. Do not disable filters with `addFilters = false` when the goal is testing HTTP authorization.

## 6. Tests Must Supply the Exact Principal Type

A fixture helper can create an `AccountPrincipal` per request:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

private static AccountPrincipal account(
        String username, String tenantId, String authority) {

    return new AccountPrincipal(
            UUID.fromString("00000000-0000-0000-0000-000000000001"),
            tenantId,
            username,
            "unused-test-password",
            List.of(new SimpleGrantedAuthority(authority))
    );
}
```

Use the `user(UserDetails)` overload to attach the exact principal type:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

@Test
void customPrincipalIsInjectedIntoController() throws Exception {
    AccountPrincipal alice = account("alice", "acme", "profile:read");

    mockMvc.perform(get("/api/me").with(user(alice)))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("alice"))
        .andExpect(jsonPath("$.tenantId").value("acme"))
        .andExpect(jsonPath("$.accountId").value(
                "00000000-0000-0000-0000-000000000001"));
}
```

`user(alice)` uses the `AccountPrincipal` instance itself as the principal. As a result, `@AuthenticationPrincipal(errorOnInvalidType = true) AccountPrincipal` receives the exact type and the controller can read all domain fields.

### Why might `user("alice")` be unsuitable?

`user("alice")` creates Spring Security Test's standard `UserDetails` principal. Even though that principal also implements `UserDetails`, it is not an `AccountPrincipal`. If the controller declares `AccountPrincipal`, the test should use `user(alice)` or an `Authentication` carrying the right principal type.

This is the difference between testing "an authenticated user is present" and testing "the controller receives the expected domain principal." Tests using only a plain username do not prove custom principal mapping works.

## 7. Comparing `@WithMockUser`, `@WithUserDetails`, and `user(customUserDetails)`

| Setup approach | Principal typically received | When to use |
| --- | --- | --- |
| `@WithMockUser(username = "alice")` | `org.springframework.security.core.userdetails.User` | Endpoint only needs standard username/authorities |
| `.with(user("alice"))` | Standard `User` | Per-request identity without needing a domain principal |
| `.with(user(accountPrincipal))` | Custom `AccountPrincipal` | Request needs the exact domain principal type |
| `@WithUserDetails("alice")` | Principal returned by `UserDetailsService` | Want tests to use the principal loaded from the service |
| `.with(authentication(auth))` | Principal inside a custom-built `Authentication` | Principal does not implement `UserDetails` or requires a specific token class |

### `@WithMockUser` does not automatically build a custom principal

The example below works for a controller expecting `UserDetails` or a standard username:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void standardPrincipalCanAccessEndpoint() throws Exception {
    mockMvc.perform(get("/api/standard-profile"))
           .andExpect(status().isOk());
}
```

If that annotation is used on a controller requiring `AccountPrincipal` with `errorOnInvalidType = true`, the standard principal is type-incompatible. The test must switch to one of two options:

- `@WithUserDetails("alice")` if `UserDetailsService` in the test context returns `AccountPrincipal`.
- `.with(user(accountPrincipal))` if you want to construct the principal directly per request.

### `@WithUserDetails` when using service-loaded data

`@WithUserDetails` requires the test context to have a `UserDetailsService` returning an appropriate principal:

```java
@Test
@WithUserDetails("alice")
void principalLoadedByUserDetailsServiceHasDomainType() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk());
}
```

In this example, the service must return `AccountPrincipal` and that principal must hold the `profile:read` authority. The annotation calls the service to load `UserDetails` and prepare the test context; it **does not send a password over HTTP or perform login**. If multiple `UserDetailsService` beans exist, the annotation supports selecting one via `userDetailsServiceBeanName`.

### `authentication(...)` when the principal does not implement `UserDetails`

If the application uses a principal that only implements `Principal` or a custom domain class, build the `Authentication` directly:

```java
Authentication auth =
        UsernamePasswordAuthenticationToken.authenticated(
                new TenantActor("alice", "acme"),
                null,
                List.of(new SimpleGrantedAuthority("profile:read"))
        );

mockMvc.perform(get("/api/tenant-profile")
        .with(authentication(auth)))
    .andExpect(status().isOk());
```

In this case, `@AuthenticationPrincipal TenantActor` receives the exact principal type. `authentication(...)` does not require the principal to be `UserDetails`; it uses the exact `Authentication` instance provided by the test.

## 8. Principals from JWT, OAuth2 Login, and OIDC Have Distinct Types

A common mistake is using `@AuthenticationPrincipal UserDetails` for every authentication mechanism. With OAuth2 and Resource Server, the principal is usually not `UserDetails`:

| Mechanism | Appropriate principal type |
| --- | --- |
| OAuth2 Login | `OAuth2User` |
| OpenID Connect Login | `OidcUser` |
| JWT Resource Server | `Jwt` |
| Username/password with custom service | `AccountPrincipal` or the application's `UserDetails` implementation |

### JWT Resource Server

Example controller accepting `Jwt`:

```java
@GetMapping("/api/jwt-profile")
Map<String, String> jwtProfile(
        @AuthenticationPrincipal Jwt jwt) {
    return Map.of(
            "subject", jwt.getSubject(),
            "tenantId", jwt.getClaimAsString("tenant_id")
    );
}
```

In Servlet tests, `jwt()` creates a mocked JWT authentication for the request:

```java
mockMvc.perform(get("/api/jwt-profile")
        .with(jwt().jwt(token -> token
                .subject("alice")
                .claim("tenant_id", "acme"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").value("alice"))
    .andExpect(jsonPath("$.tenantId").value("acme"));
```

Here the principal is `Jwt`, not `UserDetails`. This test verifies that the controller reads claims properly after authentication has been prepared. It does not check the signature, issuer, audience, or real JWT decoder.

### OAuth2 Login

A controller may accept `OAuth2User`:

```java
@GetMapping("/api/oauth-profile")
String oauthProfile(@AuthenticationPrincipal OAuth2User user) {
    return user.getAttribute("name");
}
```

The `oauth2Login()` request post-processor creates a logged-in OAuth2 user for the test:

```java
mockMvc.perform(get("/api/oauth-profile")
        .with(oauth2Login().attributes(attributes ->
                attributes.put("name", "Alice"))))
    .andExpect(status().isOk())
    .andExpect(content().string("Alice"));
```

### OpenID Connect

If the controller requires `OidcUser`, use the matching principal type:

```java
@GetMapping("/api/oidc-email")
String oidcEmail(@AuthenticationPrincipal OidcUser user) {
    return user.getEmail();
}
```

In MockMvc, `oidcLogin()` prepares the OIDC principal for the test:

```java
mockMvc.perform(get("/api/oidc-email")
        .with(oidcLogin().idToken(token ->
                token.claim("email", "alice@example.test"))))
    .andExpect(status().isOk())
    .andExpect(content().string("alice@example.test"));
```

These post-processors simulate a post-login principal. They do not run redirects, the authorization code flow, token exchange, or ID Token signature verification from a provider.

## 9. Using `expression` to Extract a Principal Property Without Exposing the Whole Object

If a controller only needs one property, `@AuthenticationPrincipal(expression = "...")` can extract that value:

```java
@GetMapping("/api/current-tenant")
String currentTenant(
        @AuthenticationPrincipal(expression = "tenantId")
        String tenantId) {
    return tenantId;
}
```

With `AccountPrincipal` having `getTenantId()`, the `tenantId` expression reads the tenant value. With JWT, you can extract a claim:

```java
@GetMapping("/api/current-subject")
String currentSubject(
        @AuthenticationPrincipal(expression = "subject")
        String subject) {
    return subject;
}
```

Or read a claim from the map:

```java
@GetMapping("/api/current-tenant")
String currentTenantFromJwt(
        @AuthenticationPrincipal(expression = "claims['tenant_id']")
        String tenantId) {
    return tenantId;
}
```

Expressions are convenient when a controller needs just one simple field, though keep several points in mind:

- The expression is evaluated against the principal, not the outer `Authentication`.
- If the principal lacks that property/claim, the result can be `null`.
- The expression's return type must also be compatible with the parameter type.
- For business logic depending on multiple attributes, accepting a strongly typed principal is usually clearer and more type-safe.

Do not use `expression` to mask a mismatched principal type. If an endpoint must receive `AccountPrincipal`, declare that exact type and test that principal directly.

## 10. Testing Wrong Principal Type and Anonymous Cases

Distinguish two categories of errors:

1. **Access denied:** the filter chain rejects the request because it is unauthenticated or lacks authority; typically `401` or `403` depending on the entry point/handler.
2. **Incompatible principal type:** the request passed authorization, but the argument resolver cannot bind the principal to the controller parameter; with `errorOnInvalidType = true`, this is a parameter-resolution type error, not an authorization error.

For example, avoid assigning `@WithMockUser` to an endpoint requiring `AccountPrincipal`. Instead, test explicitly:

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Right principal type, sufficient permission | `user(accountPrincipal)` | Controller receives `AccountPrincipal` |
| Right principal type, missing permission | `user(accountPrincipalWithoutPermission)` | `403` from authorization |
| Anonymous | `anonymous()` | `401` with HTTP Basic or redirect per entry point |
| Standard principal when controller requires custom type | `user("alice")` or `@WithMockUser` | Type resolution error if `errorOnInvalidType = true`; if default `false`, resolver returns `null` |
| JWT principal | `jwt()` | Controller receives `Jwt`, not `UserDetails` |

For wrong-principal-type tests, assert the specific exception thrown at the MVC layer according to how the application's test harness handles it; do not expect a `401`/`403` for a type error once authorization has already succeeded.

## 11. Ensuring Spring Security Registers the Argument Resolver

`@AuthenticationPrincipal` requires Spring Security's `AuthenticationPrincipalArgumentResolver` to participate in resolving controller parameters. In standard Spring MVC/Spring Boot applications integrated with Spring Security, this resolver is registered by Spring Security's MVC integration.

With `MockMvc`, verify two conditions:

- The Spring Security filter chain is enabled so the request receives the proper `SecurityContext`.
- Spring Security MVC integration is active so `@AuthenticationPrincipal` parameters are resolved.

Standard test context example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class PrincipalResolutionTests {
    @Autowired
    MockMvc mockMvc;
}
```

If manually setting up `MockMvc` with `standaloneSetup(...)`, register the required MVC components for the controller, including Spring Security's argument resolver if standalone setup does not provide it. Otherwise, a test can fail during parameter resolution even when authentication was properly populated.

Do not disable the filter chain via `@AutoConfigureMockMvc(addFilters = false)` when the goal is verifying principals inside the real HTTP security flow.

## 12. Servlet and Reactive Boundary

`@AuthenticationPrincipal` can also be used in WebFlux handlers; the difference is that the Reactive authentication context travels through the Reactor Context, and tests use `WebTestClient` with `SecurityMockServerConfigurers`. Do not use `SecurityMockMvcRequestPostProcessors` directly in WebFlux.

Example Reactive test with a mocked user:

```java
WebTestClient securedClient = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();

securedClient
    .mutateWith(SecurityMockServerConfigurers.mockUser("alice")
            .roles("USER"))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

`mockUser("alice")` supplies a standard principal suitable for a mocked user. If a Reactive handler needs a domain principal or JWT, choose the Reactive configurer that produces the matching principal/token type and assert the parameter type accordingly. For JWT, use `mockJwt()`; do not assume a JWT principal is `UserDetails`.

## 13. Exercise: Testing the Principal Type Contract

Suppose `GET /api/tenants/{tenantId}/profile` accepts `AccountPrincipal` via `@AuthenticationPrincipal(errorOnInvalidType = true)` and permits only the `profile:read` authority. Write test cases for:

1. `user(account("alice", "acme", "profile:read"))`: verify username, accountId, and tenant in the response.
2. Right principal type with only `profile:write`: confirm `403` from authorization.
3. `user("alice").roles("USER")`: explain why the standard principal does not satisfy the `AccountPrincipal` contract.
4. `@WithMockUser` on a test method, then observe the failure when the endpoint mandates the custom principal.
5. `@WithUserDetails("alice")` with a `UserDetailsService` returning `AccountPrincipal`: verify the loaded principal has the expected type.
6. A JWT test using `jwt()` for an endpoint accepting `@AuthenticationPrincipal Jwt`: assert subject and tenant claim.
7. `@AuthenticationPrincipal(expression = "tenantId") String tenantId` and verify the expected output.

A strong principal test verifies **Java type**, **principal data**, **authorities**, and **HTTP rules** together. `@AuthenticationPrincipal` is the direct bridge between the identity stored in `SecurityContext` and controller parameters; preserving the right principal type ensures tests accurately reflect the contract the application uses.
