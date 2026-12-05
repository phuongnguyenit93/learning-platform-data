# `user(UserDetails)` with Custom `UserDetails`

In Spring Security testing for Servlet applications, `SecurityMockMvcRequestPostProcessors.user(...)` is commonly used to pre-populate an authenticated identity on a `MockMvc` request. For simple cases, you can call `user("alice")`. However, real-world applications often need more than just a username: an account ID, an organization identifier (`tenantId`), a user type, or custom permissions (`GrantedAuthority`). In such cases, **`user(customUserDetails)`** lets you test controllers and authorization logic with a principal that matches the exact type and data your system uses.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module. Its focus is verifying authentication, authorization, and HTTP protection using `spring-security-test`, specifically how to inject a custom `UserDetails` into a Servlet request. It also clarifies the boundary of mocking compared to real password authentication and compared to JWT/OAuth2/OIDC or `WebTestClient` in Reactive applications.

## 1. Why Do We Need a Custom `UserDetails`?

`UserDetails` is a Spring Security interface used to represent account details for username/password-based authentication. Common standard properties include:

- `getUsername()`: the username.
- `getPassword()`: password information stored on the principal; typically the encoded password string when loaded from a real system.
- `getAuthorities()`: granted permissions.
- `isEnabled()`, `isAccountNonLocked()`, `isAccountNonExpired()`, `isCredentialsNonExpired()`: account status flags.

A multi-tenant application may add `accountId` and `tenantId`; an e-commerce application may need `customerId`; an internal system may need `employeeId`. These fields are not part of the standard `UserDetails` interface, so we create a custom implementation class.

For example, a profile endpoint needs to know **who is sending the request** and **which tenant they belong to**. If a test only passes the username `alice`, a controller expecting `AccountPrincipal` may receive the wrong type or fail to read `tenantId`. Using a custom principal ensures test data accurately reflects the controller's contract.

| Request setup approach | Resulting principal | Suitable use case |
| --- | --- | --- |
| `user("alice")` | Test-created `org.springframework.security.core.userdetails.User` | Endpoints that only need standard username and authorities |
| `user(accountPrincipal)` | A test-supplied `UserDetails` implementation | Endpoints that also need `accountId`, `tenantId`, or domain attributes |
| `authentication(customAuthentication)` | Principal from the supplied `Authentication` object | Applications using a custom authentication type not expressible via `UserDetails` alone |
| `jwt()`, `oidcLogin()` | Corresponding principal and authentication type | Controllers relying on JWT claims, scopes, or an OIDC principal |

## 2. How `user(customUserDetails)` Attaches Identity to a Request

Usage for `MockMvc`:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

mockMvc.perform(get("/api/profile")
        .with(user(accountPrincipal)));
```

Here `accountPrincipal` must be an object implementing `UserDetails`. Spring Security Test creates an authenticated `UsernamePasswordAuthenticationToken` in which **the principal carries the data from `UserDetails`**, credentials come from `getPassword()`, and authorities come from `getAuthorities()`. The test context is bound to the request when `MockMvc` and Spring Security are properly integrated.

```mermaid
flowchart LR
    A["MockMvc request with user(customUserDetails)"] --> B["Mocked UsernamePasswordAuthenticationToken"]
    B --> C["Request SecurityContext"]
    C --> D["Security filter chain checks authorities"]
    D --> E["Controller reads @AuthenticationPrincipal"]
```

**Scope of impact is the request created by `perform(...)`.** This operation does not actually log Alice in, write sessions or accounts to a database, call `UserDetailsService` to load a user, or verify passwords. Therefore, it tests **behavior after an identity has been accepted**, not a login endpoint test.

For Spring Security Test to attach and restore the appropriate context, the security filter must be integrated with `MockMvc`; this setup is shown in the practical example below.

## 3. Creating an `AccountPrincipal` Class Implementing `UserDetails`

Let's build an immutable principal using a Java `record`. It holds an account UUID, tenant name, username, a test-only password, and a list of authorities:

```java
import java.util.Collection;
import java.util.List;
import java.util.UUID;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;

public record AccountPrincipal(
        UUID accountId,
        String tenantId,
        String username,
        String password,
        List<GrantedAuthority> authorities
) implements UserDetails {

    public AccountPrincipal {
        // Keep a defensive copy of authorities to avoid accidental fixture mutation.
        authorities = List.copyOf(authorities);
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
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
        // Exclude password from logs when printing principal details.
        return "AccountPrincipal[accountId=" + accountId
                + ", tenantId=" + tenantId
                + ", username=" + username + "]";
    }
}
```

The accessors generated by the `record`, such as `accountId()` and `tenantId()`, support business logic. The three methods `getUsername()`, `getPassword()`, and `getAuthorities()` satisfy the Spring Security contract. The four status methods are implemented explicitly so the example remains clear across Spring Security versions. The compact constructor copies the authorities list to prevent unintended mutation; `toString()` is overridden because a record's default implementation would print the `password` field.

In a real application, never store plaintext passwords or return them in responses. In the test fixture below, the password is simply mock data, such as `"unused-in-this-test"`, because `user(...)` does not verify credentials.

Create a reusable test fixture helper:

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
            "unused-in-this-test",
            List.of(new SimpleGrantedAuthority(authority))
    );
}
```

For example, `account("alice", "acme", "profile:read")` carries three distinct pieces of information: username `alice`, tenant `acme`, and authority `profile:read`. A fixed UUID makes assertions predictable; in business tests involving multiple accounts, use distinct UUIDs if account identity affects the outcome.

## 4. Using `@AuthenticationPrincipal` to Read the Exact Principal Type

Spring MVC provides `@AuthenticationPrincipal` to inject `Authentication.getPrincipal()` into a controller parameter. With a custom principal, the controller can read domain fields without manual casting:

```java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class TenantProfileController {

    @GetMapping("/api/tenants/{tenantId}/profile")
    ResponseEntity<Map<String, String>> profile(
            @PathVariable String tenantId,
            @AuthenticationPrincipal(errorOnInvalidType = true)
            AccountPrincipal account) {

        if (!tenantId.equals(account.tenantId())) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN).build();
        }

        return ResponseEntity.ok(Map.of(
                "username", account.getUsername(),
                "accountId", account.accountId().toString(),
                "tenantId", account.tenantId()
        ));
    }
}
```

Here the controller checks that **the tenant in the URL** matches the principal's tenant. That is the example's business rule; we also need Spring Security configuration to require the `profile:read` authority for the endpoint.

`errorOnInvalidType = true` causes tests to fail loudly when the principal is not an `AccountPrincipal` instead of silently receiving `null` on a type mismatch. For a real API, define the access-denial policy when a principal is missing or has the wrong type; the controller method in the example runs after the filter chain's authorization check.

If you only need to inspect the username, a controller can accept `Authentication` and call `getName()`. When `tenantId`, `accountId`, or custom data is needed, `@AuthenticationPrincipal AccountPrincipal` expresses the requirement much more clearly.

## 5. Configuring HTTP Security to Enforce Profile Read Permissions

Suppose the Servlet application exposes the endpoint above and enforces the rule: only authenticated users with the `profile:read` authority may enter the controller.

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
class ProfileSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
                .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers(
                        HttpMethod.GET,
                        "/api/tenants/*/profile"
                    ).hasAuthority("profile:read")
                    .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

The configuration above uses HTTP Basic to define how unauthenticated requests are challenged; tests using `user(accountPrincipal)` still **bypass username/password verification**. Because the controller only uses `GET`, CSRF is not required for these requests under the default configuration. When adding `POST`, `PUT`, or `DELETE` endpoints, consider CSRF if CSRF protection is enabled in the application.

Ensure the test library dependency is present:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Spring Boot, the simplest way to run the security filter chain is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class TenantProfileSecurityTest {
    @Autowired
    MockMvc mockMvc;
}
```

If creating `MockMvc` manually, integrate Spring Security explicitly:

```java
MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` is statically imported from `org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity`. If `MockMvc` lacks the security filter chain (or uses `@AutoConfigureMockMvc(addFilters = false)`), test results may fail to reflect the application's access rules.

## 6. Test Suite: Valid Principal, Missing Permission, and Wrong Tenant

Using the controller, `SecurityFilterChain`, and `AccountPrincipal` defined above, the tests below verify three independent boundaries: **authenticated or not**, **having the right authority or not**, and **matching tenant or not**.

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class TenantProfileSecurityTest {

    @Autowired
    MockMvc mockMvc;

    private static AccountPrincipal account(
            String username, String tenantId, String authority) {
        return new AccountPrincipal(
                UUID.fromString("00000000-0000-0000-0000-000000000001"),
                tenantId,
                username,
                "unused-in-this-test",
                List.of(new SimpleGrantedAuthority(authority))
        );
    }

    @Test
    void userWithPermissionAndMatchingTenantCanReadProfile()
            throws Exception {

        mockMvc.perform(get("/api/tenants/acme/profile")
                .with(user(account("alice", "acme", "profile:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("alice"))
            .andExpect(jsonPath("$.tenantId").value("acme"))
            .andExpect(jsonPath("$.accountId").value(
                    "00000000-0000-0000-0000-000000000001"));
    }

    @Test
    void userWithoutReadPermissionIsForbidden() throws Exception {
        mockMvc.perform(get("/api/tenants/acme/profile")
                .with(user(account("bob", "acme", "profile:write"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void userCannotReadProfileOfAnotherTenant() throws Exception {
        mockMvc.perform(get("/api/tenants/acme/profile")
                .with(user(account("alice", "other", "profile:read"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequestMustAuthenticate() throws Exception {
        mockMvc.perform(get("/api/tenants/acme/profile")
                .with(anonymous()))
            .andExpect(status().isUnauthorized());
    }
}
```

Read the results by cause:

| Test case | Principal | Authority | URL / principal tenant | Expected result |
| --- | --- | --- | --- | --- |
| Sufficient permission, same tenant | Custom Alice | `profile:read` | `acme / acme` | `200`, JSON with expected data |
| Insufficient permission | Custom Bob | `profile:write` | `acme / acme` | `403` from Spring Security |
| Sufficient permission, different tenant | Custom Alice | `profile:read` | `acme / other` | `403` from controller tenant check |
| Anonymous | `anonymous()` | None | `acme / —` | `401` with HTTP Basic |

The two `403` responses come from **two different layers**: missing authority is blocked by the filter chain before the controller; wrong tenant is explicitly rejected by the controller after Spring Security allows the request through. Separating these cases helps pinpoint the exact defect to fix.

The `401` code depends on the `AuthenticationEntryPoint`. In the HTTP Basic configuration shown, unauthenticated users receive `401`; with form login, they may receive a `302` redirect to the login page. Do not assume the same status code across every authentication mechanism.

## 7. `roles(...)` and `authorities` on a Custom Principal

`UserDetails.getAuthorities()` returns a collection of `GrantedAuthority` instances. Spring Security uses them to evaluate rules such as `hasAuthority(...)`, `hasRole(...)`, `hasAnyAuthority(...)`, and similar checks.

Example:

```java
AccountPrincipal admin = new AccountPrincipal(
    UUID.fromString("00000000-0000-0000-0000-000000000002"),
    "acme",
    "root",
    "unused",
    List.of(
        new SimpleGrantedAuthority("ROLE_ADMIN"),
        new SimpleGrantedAuthority("profile:read")
    )
);

mockMvc.perform(get("/api/tenants/acme/profile")
        .with(user(admin)))
    .andExpect(status().isOk());
```

When passing `user(admin)`, authorities are taken from `admin.getAuthorities()`. Spring Security does not automatically transform `profile:read` into `ROLE_profile:read`. By default convention, `hasRole("ADMIN")` checks for `ROLE_ADMIN`, while `hasAuthority("profile:read")` checks for the exact string `profile:read`.

Unlike `user("alice").roles("ADMIN")`, which automatically prepends `ROLE_` to declared roles, our `UserDetails` object contains an explicit list of authorities. Therefore, create fixtures with authorities **matching the real rules**. If the application customizes the role prefix, tests must stay consistent with that configuration.

Specifically, if permissions are mapped from database roles or token claims at login time, `user(customUserDetails)` only tests behavior **after the authority list has already been constructed**. It does not verify that mapping logic; write separate tests for the mapper, converter, or corresponding authentication mechanism.

## 8. Account Status and Password: What `user(UserDetails)` Does Not Verify

A custom principal may implement `isEnabled()`, `isAccountNonLocked()`, or `isCredentialsNonExpired()` to reflect account status. Even so, `user(customUserDetails)` **does not send the principal through an `AuthenticationProvider` to validate those flags**. It builds an `Authentication` for the test request.

For instance, if a variant of `AccountPrincipal` returns `false` from `isEnabled()`:

- The test may still pass the `authenticated()` rule because the `Authentication` was already created and marked authenticated.
- Application logic that **explicitly reads** `isEnabled()` from the principal can still be tested.
- To prove that a locked, disabled, or wrong-password account **cannot log in**, you must test the real authentication path (`AuthenticationManager`, `AuthenticationProvider`, `UserDetailsService`, HTTP Basic, or form login depending on the application).

Setting `password("wrong")` or placing any password string into `AccountPrincipal` is not a wrong-password login test. Only submitting credentials through the active login mechanism and running through the corresponding filter/provider can answer that question.

| Goal | Recommended testing approach |
| --- | --- |
| Controller extracts `accountId`, `tenantId` properly | `user(customUserDetails)` and assert response |
| User with authority X is granted access | `user(customUserDetails)` with authority X |
| User lacking authority X is denied | `user(customUserDetails)` without authority X |
| Wrong password, locked, or disabled account | Test the provider or send real login requests through the filter chain |
| `UserDetailsService` loads attributes properly from database | Test `UserDetailsService` or run persistence integration tests |
| Principal has the right type after real login | Test the real login flow and inspect `Authentication.getPrincipal()` |

## 9. Comparison with `@WithMockUser`, `@WithUserDetails`, and `@WithSecurityContext`

Spring Security Test provides other ways to establish an identity. They differ in principal source and scope of impact.

### `@WithMockUser`: convenient, but uses a standard principal

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void testWithDefaultPrincipal() throws Exception {
    mockMvc.perform(get("/api/me"))
           .andExpect(status().isOk());
}
```

`@WithMockUser` prepares a `SecurityContext` at test method/class scope, typically with a principal of type `org.springframework.security.core.userdetails.User`. It works well when endpoints only check username or standard roles/authorities. If a controller requires `AccountPrincipal`, this annotation does not automatically populate `accountId` and `tenantId`; using it can lead to a principal type mismatch.

### `@WithUserDetails`: loads the principal from the test's `UserDetailsService`

```java
@Test
@WithUserDetails("alice")
void testWithUserDetailsService() throws Exception {
    mockMvc.perform(get("/api/tenants/acme/profile"))
           .andExpect(status().isOk());
}
```

`@WithUserDetails` requires the test context to have a `UserDetailsService` that returns an appropriate principal for the given username. This annotation **does invoke the service to load `UserDetails`**, unlike `user(customUserDetails)` which uses a pre-built object. Still, it prepares the test `SecurityContext` without proving that Alice's password passed HTTP authentication. When multiple `UserDetailsService` beans exist, specify the bean via `userDetailsServiceBeanName` if needed.

### `@WithSecurityContext`: factory for custom contexts

If every test requires a principal or authentication that cannot easily be expressed as `UserDetails`, you can create a custom annotation using `@WithSecurityContext` and a `WithSecurityContextFactory`. This approach fits well when a specialized `SecurityContext` must be reused repeatedly at test method or class scope, though it requires extra boilerplate code.

| Criterion | `.with(user(customUserDetails))` | `@WithMockUser` | `@WithUserDetails` |
| --- | --- | --- | --- |
| Primary scope | Individual `MockMvc.perform(...)` request | Test method/class | Test method/class |
| Principal | Data from the supplied `UserDetails` | Standard test-created `User` | `UserDetails` loaded by service |
| Calls `UserDetailsService` | No | No | Yes |
| Verifies real password | No | No | No |
| Convenient for switching tenant/permissions per request | Very well suited | Less direct | Depends on fixture/service |

If a test performs consecutive requests from Alice and Bob, the clearest approach is usually passing `.with(user(alice))` or `.with(user(bob))` directly at each `perform(...)`. That avoids mixing up identities between cases.

## 10. Security Limitations and Common Pitfalls

### Pitfall: controller requires `AccountPrincipal` but test uses `user("alice")`

```java
// Default principal is Spring Security's UserDetails,
// not the application's AccountPrincipal.
mockMvc.perform(get("/api/tenants/acme/profile")
        .with(user("alice")));
```

If the controller uses `@AuthenticationPrincipal AccountPrincipal`, the default principal has the wrong type. Create and pass `user(account(...))`, or intentionally align how the controller reads the principal with the application's contract.

### Pitfall: testing only the allowed case

A single request with `profile:read` returning `200` is not enough to confirm the endpoint is protected. You must have a missing-authority case returning `403` and an anonymous case being rejected. If the application isolates data by tenant, add a right-authority/wrong-tenant case as in the example.

### Pitfall: confusing a CSRF `403` with missing authorization

On state-changing requests (`POST`, `PUT`, `DELETE`), a missing CSRF token can also result in `403`. To prove a failure is caused by a missing authority, pass a valid CSRF token with `.with(csrf())` when CSRF is enabled; test missing or invalid tokens in separate cases.

### Pitfall: `MockMvc` does not execute the security filter

In tests using `standaloneSetup(...)` without attaching the appropriate security filter, the controller can return `200` even though the production filter chain would reject the request. Use a context with `FilterChainProxy`, such as `@AutoConfigureMockMvc` with filters enabled or `webAppContextSetup(...).apply(springSecurity())`.

### Pitfall: using a custom principal to draw conclusions about JWT/OIDC or Reactive

`user(customUserDetails)` normally creates a `UsernamePasswordAuthenticationToken`; it does not produce a `JwtAuthenticationToken`, does not verify JWT signatures, and does not simulate an OAuth2/OIDC authorization code flow. For Servlet applications requiring JWT, OAuth2 Login, or OIDC, use request post-processors such as `jwt()`, `oauth2Login()`, or `oidcLogin()` that match the real principal type.

For Reactive applications using `WebTestClient`, the equivalents come from WebFlux testing support, such as `SecurityMockServerConfigurers.mockUser()` and `mockJwt()` via `mutateWith(...)`. Do not apply `MockMvc` request post-processors directly to `WebTestClient`.

## 11. Practice Exercise and Self-Check Criteria

Extend the example by adding a `region` field to `AccountPrincipal`, then implement an endpoint `GET /api/tenants/{tenantId}/invoices`. Only users with the `invoice:read` authority and the matching tenant may view the invoice list. Create test cases where:

1. Alice belongs to tenant `acme`, has `invoice:read`, and receives `200`.
2. Bob belongs to `acme`, has only `invoice:write`, and receives `403`.
3. Carol has `invoice:read` but belongs to tenant `other`, and receives `403`.
4. An `anonymous()` request is challenged for authentication according to the application's `AuthenticationEntryPoint`.
5. Change Alice's mock password value and explain why the authorization decision does not change.
6. Add an assertion checking the expected `region` in the response, while ensuring the password never appears in the returned JSON.

Match each result against three data sources: **`getAuthorities()` determines permissions**, **custom attributes determine business rules**, and **the security filter chain configuration determines how requests are rejected**. With this testing mechanism, `user(UserDetails)` is the right choice when you need to verify that the exact identity expected by the application is handled properly by controllers and HTTP access rules, while still clearly separating behaviors that require real login or real token tests in a dedicated step.
