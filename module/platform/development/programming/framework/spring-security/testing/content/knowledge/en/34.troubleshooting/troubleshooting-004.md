# Confusing Roles with Authorities or Duplicating the ROLE_ Prefix

An authorization test can fail with HTTP **403 Forbidden** even when you are certain you granted the "ADMIN role" to the test user. The bug often lies in confusing `roles` with `authorities`: `Authentication.getAuthorities()` actually contains `ROLE_ADMIN`, while the rule checks `ADMIN`; or the application produces `ROLE_ROLE_ADMIN` by prepending the prefix twice.

Within the **Troubleshooting** chapter of the `SPRING_SECURITY_TESTING` module, this lesson guides you to pinpoint the exact source of the issue: **test fixtures**, **role/claim mapping**, **authorization expressions**, or **filter chain/method security**. Examples cover `@WithMockUser`, `MockMvc`, `WebTestClient`, and JWT/OAuth2 so you verify both allowed and denied cases rather than just editing tests to return 200.

> **Key rule:** Under the default configuration, `hasRole("ADMIN")` checks for an authority named **`ROLE_ADMIN`**, whereas `hasAuthority("ADMIN")` checks for the **exact** string `ADMIN`. `roles("ADMIN")` in test helpers normally **creates** `ROLE_ADMIN`; `authorities("ROLE_ADMIN")` uses the exact string passed in.

Not every system keeps the default prefix: some projects configure `GrantedAuthorityDefaults`, custom expression handlers, converters, or authorization managers. Therefore, check the **actual list of authorities** and the **actual rule** before drawing conclusions solely from the word "role."

## 1. Distinguishing Role and GrantedAuthority

Spring Security stores recognized permissions in `Authentication.getAuthorities()` as objects implementing `GrantedAuthority`. With `SimpleGrantedAuthority`, the deciding value is the string returned by `getAuthority()`.

Example:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

authentication.getAuthorities().forEach(authority ->
    System.out.println(authority.getAuthority())
);
```

In one of Alice's requests, the output **might** be:

```text
ROLE_ADMIN
SCOPE_orders.read
```

These are **two independent authority strings**. `ROLE_ADMIN` does not automatically imply `SCOPE_orders.read`; likewise, having `SCOPE_orders.read` does not automatically become `ROLE_ADMIN`.

In Spring Security, a **role** is typically a naming convention for an authority with the `ROLE_` prefix. It does not have to be a distinct token type. Many configuration methods accept a "role" name and prepend the prefix automatically, while "authority" methods take the exact expected string.

### 1.1. Common Checks

| Expression / API | Expected value in `GrantedAuthority.getAuthority()` with default prefix |
| --- | --- |
| `hasRole("ADMIN")` | `ROLE_ADMIN` |
| `hasAnyRole("ADMIN", "SUPPORT")` | `ROLE_ADMIN` or `ROLE_SUPPORT` |
| `hasAuthority("ROLE_ADMIN")` | `ROLE_ADMIN` |
| `hasAuthority("ADMIN")` | `ADMIN` |
| `hasAuthority("SCOPE_orders.read")` | `SCOPE_orders.read` |
| `hasAnyAuthority("ROLE_ADMIN", "SCOPE_orders.read")` | One of the two strings above |

Policy can change when using a role hierarchy, custom role prefix, or specialized authorization manager. The table above describes the common behavior of default configurations and serves as a solid diagnostic starting point.

### 1.2. Why Does "A User with the ADMIN Role" Still Get 403?

Saying "Alice has ADMIN" is not enough for debugging. Restate it into three concrete facts:

1. **Authentication:** Is the user authenticated? What is `Authentication.isAuthenticated()`, and is it anonymous?
2. **Actual authorities:** Is the string in `authentication.getAuthorities()` `ADMIN`, `ROLE_ADMIN`, or `ROLE_ROLE_ADMIN`?
3. **Rule:** Does the endpoint use `hasRole("ADMIN")`, `hasAuthority("ADMIN")`, or `hasAuthority("ROLE_ADMIN")`, and is another rule active in the filter chain or method security?

Only by knowing all three can you pinpoint the fault. If the request is unauthenticated, a 401 or redirect may occur before role comparison even runs.

## 2. How Helpers in spring-security-test Create Authorities

Similarly named APIs **do not accept the same kind of value**.

```java
// Uses role name, without prefix.
@WithMockUser(username = "alice", roles = "ADMIN")

// Uses exact authority string, already prefixed.
@WithMockUser(username = "alice", authorities = "ROLE_ADMIN")
```

In the default test-support configuration, both declarations above create the same effective authority: `ROLE_ADMIN`.

By contrast:

```java
@WithMockUser(username = "alice", authorities = "ADMIN")
```

creates the exact authority `ADMIN` and does **not** automatically convert it into `ROLE_ADMIN`. If the endpoint uses `hasRole("ADMIN")`, Alice in this third example normally receives 403.

### 2.1. Quick Lookup Table for Commonly Confused Pairs

| How permission is granted in test | Created authority | Rule that typically allows it |
| --- | --- | --- |
| `@WithMockUser(roles = "ADMIN")` | `ROLE_ADMIN` | `hasRole("ADMIN")` |
| `@WithMockUser(authorities = "ROLE_ADMIN")` | `ROLE_ADMIN` | `hasAuthority("ROLE_ADMIN")` or `hasRole("ADMIN")` |
| `@WithMockUser(authorities = "ADMIN")` | `ADMIN` | `hasAuthority("ADMIN")` |
| `with(user("alice").roles("ADMIN"))` | `ROLE_ADMIN` | `hasRole("ADMIN")` |
| `with(user("alice").authorities(new SimpleGrantedAuthority("ROLE_ADMIN")))` | `ROLE_ADMIN` | `hasRole("ADMIN")` |
| `mockUser("alice").roles("ADMIN")` in WebFlux | `ROLE_ADMIN` | Reactive `hasRole("ADMIN")` |
| JWT scope `admin` under default mapping | Usually `SCOPE_admin` | `hasAuthority("SCOPE_admin")` |

Not every test helper automatically converts roles from a JWT claim into `ROLE_...`. For JWTs in particular, distinguish **token claims**, **`GrantedAuthorities` created by a converter**, and **test post-processors that can bypass the converter**.

### 2.2. Avoid Passing the Prefix into roles(...) APIs

A common mistake:

```java
// Do not do this:
@WithMockUser(roles = "ROLE_ADMIN")

// Or:
mvc.perform(get("/api/admin")
    .with(user("alice").roles("ROLE_ADMIN")));
```

Standard Spring Security Test `roles(...)` APIs expect role names **without `ROLE_`**, and typically reject already-prefixed input with a test setup error. The error occurs before the HTTP check, so do not interpret it as the endpoint returning 403.

How to fix:

```java
// Pick one of these two:
@WithMockUser(roles = "ADMIN")

// Or if the value is already an authority string:
@WithMockUser(authorities = "ROLE_ADMIN")
```

**Do not "fix" it by using `roles("ROLE_ROLE_ADMIN")`.** That only adds another layer of confusion. Decide clearly whether the value at the boundary is a **role name** (`ADMIN`) or a **complete authority string** (`ROLE_ADMIN`).

## 3. When Does ROLE_ROLE_ADMIN Appear?

Prefix duplication typically comes from **two steps both doing the work of prepending `ROLE_`**.

For example, a system stores roles in the database as `ROLE_ADMIN`. The service loads the role and prepends again:

```java
String storedRole = "ROLE_ADMIN";

// Wrong if the DB value already has the prefix:
GrantedAuthority authority =
    new SimpleGrantedAuthority("ROLE_" + storedRole);

// Result: ROLE_ROLE_ADMIN
```

With an endpoint rule:

```java
.requestMatchers("/api/admin").hasRole("ADMIN")
```

the rule looks for `ROLE_ADMIN`, yet the user only holds `ROLE_ROLE_ADMIN`, so the request fails with 403 even though the string contains "ADMIN."

### 3.1. Four Sources of Prefix Duplication

1. **Database/enum stores already-prefixed roles**, while the service still concatenates `"ROLE_" + role`.
2. **JWT converter is configured with `ROLE_`**, while the JWT `roles` claim already contains `ROLE_ADMIN`.
3. **Mapper or adapter layers normalize multiple times**, e.g., a user-details mapper adds the prefix and a test fixture prepends it again.
4. **Configuration migration**, moving from storing `ADMIN` to `ROLE_ADMIN` while legacy code still appends the prefix.

Inspect inputs and outputs at each boundary instead of altering every endpoint rule to accept a duplicated authority.

### 3.2. Role Normalization Should Happen in One Place

Pick **one storage contract**, for example:

- The DB or domain layer stores logical role names like `ADMIN` without a prefix.
- The layer converting logical roles into Spring Security `GrantedAuthority` prepends `ROLE_` **once**.
- Downstream layers receiving `GrantedAuthority` do not mutate prefixes further.

Example:

```java
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

static GrantedAuthority toAuthority(String roleName) {
    if (roleName == null || roleName.isBlank()) {
        throw new IllegalArgumentException("Missing role name");
    }
    if (roleName.startsWith("ROLE_")) {
        throw new IllegalArgumentException(
            "Expected a domain role without ROLE_ prefix"
        );
    }
    return new SimpleGrantedAuthority("ROLE_" + roleName);
}
```

A contract that **rejects already-prefixed input** works well when source data is specified as bare role names. In systems storing full authority strings, do not use this mapper; preserve `ROLE_ADMIN` as provided by the trusted source.

Do not treat `startsWith("ROLE_")` as input validation for client-supplied data. A client sending `ROLE_ADMIN` must never be granted admin access just because the string matches a format. Role sources must be trusted (user store, verified IdP claims, policy-driven mapping).

### 3.3. Unit Test to Catch Prefix Duplication

```java
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThatThrownBy;

class RoleAuthorityMapperTest {

    @Test
    void plainDomainRoleGetsOnePrefix() {
        assertThat(toAuthority("ADMIN").getAuthority())
            .isEqualTo("ROLE_ADMIN");
    }

    @Test
    void alreadyPrefixedInputIsRejectedByContract() {
        assertThatThrownBy(() -> toAuthority("ROLE_ADMIN"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

If your domain contract intentionally allows both `ADMIN` and `ROLE_ADMIN`, you can make normalization idempotent, but document the rule clearly and test every case. Never silently accept `ROLE_ROLE_ADMIN` and "fix" it by stripping prefixes repeatedly, as that hides upstream bugs.

## 4. Spring MVC Example: hasRole and hasAuthority Are Not Arbitrarily Interchangeable

Suppose a Spring Boot Servlet application has two endpoints:

- `GET /api/admin`: requires the admin role.
- `GET /api/audit`: requires an exact business authority `audit:read`.

### 4.1. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class AuthorityDemoSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .requestMatchers("/api/audit")
                    .hasAuthority("audit:read")
                .anyRequest().authenticated()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

You could use `hasAuthority("ROLE_ADMIN")` instead of `hasRole("ADMIN")` **in this case** if you want to spell out the full authority. Do not use `hasAuthority("ADMIN")` just because you saw the word "ADMIN" in older configuration; that checks a different string.

### 4.2. Simple Controller

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AuthorityDemoController {

    @GetMapping("/api/admin")
    String admin() {
        return "admin-only";
    }

    @GetMapping("/api/audit")
    String audit() {
        return "audit-visible";
    }
}
```

GET endpoints keep authorization tests free from CSRF interference. If a test for a POST endpoint gets 403, check CSRF as well before concluding a role is missing.

### 4.3. Writing a MockMvc Test Covering Both Valid and Invalid Cases

Example dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

A test class can be written as:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class RoleVersusAuthorityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void adminRoleProducesRoleAdminAuthority() throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("alice").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-only"));
    }

    @Test
    void exactRoleAdminAuthorityAlsoPasses() throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("alice").authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("ROLE_ADMIN"))))
            .andExpect(status().isOk());
    }

    @Test
    void unprefixedAdminAuthorityDoesNotPassHasRole()
            throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("alice").authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("ADMIN"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void duplicatedRolePrefixDoesNotPassHasRole()
            throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("alice").authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("ROLE_ROLE_ADMIN"))))
            .andExpect(status().isForbidden());
    }

    @Test
    void independentBusinessAuthorityIsCheckedLiterally()
            throws Exception {
        mvc.perform(get("/api/audit")
                .with(user("alice").authorities(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("audit:read"))))
            .andExpect(status().isOk())
            .andExpect(content().string("audit-visible"));
    }

    @Test
    void havingAdminRoleDoesNotImplyAuditReadAuthority()
            throws Exception {
        mvc.perform(get("/api/audit")
                .with(user("alice").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }
}
```

This suite proves whether **`GrantedAuthority` strings and URL rules** match. It does not verify Alice's password because `with(user(...))` creates the authentication directly in the test. When real credential verification is needed, use `httpBasic("alice", "password")` with an appropriate `UserDetailsService` and `AuthenticationProvider`.

### 4.4. Do Not Only Assert 200

A test with only:

```java
mvc.perform(get("/api/admin")
        .with(user("alice").roles("ADMIN")))
    .andExpect(status().isOk());
```

will not catch someone changing `hasRole("ADMIN")` to `permitAll()`. Include denial cases for anonymous and under-privileged users. For the example HTTP Basic API, anonymous requests normally receive 401:

```java
@Test
void anonymousCannotAccessAdminEndpoint() throws Exception {
    mvc.perform(get("/api/admin"))
        .andExpect(status().isUnauthorized());
}
```

In a form-login application, anonymous requests may redirect to `/login` instead of returning 401. Tests must verify the configured entry point rather than treating every 403 as a prefix error.

## 5. Diagnosing @WithMockUser When Outcomes Differ from Expectations

`@WithMockUser` populates authentication in the test security context. How you declare it matters.

### 5.1. Two Equivalent Cases Under Default Conventions

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void worksWithRole() throws Exception {
    mvc.perform(get("/api/admin"))
        .andExpect(status().isOk());
}

@Test
@WithMockUser(username = "alice",
              authorities = "ROLE_ADMIN")
void worksWithExactAuthority() throws Exception {
    mvc.perform(get("/api/admin"))
        .andExpect(status().isOk());
}
```

Import `org.springframework.security.test.context.support.WithMockUser`. With Spring Security Test filters and listener integrated, both grant the authority required by `hasRole("ADMIN")`.

### 5.2. Non-Equivalent Case

```java
@Test
@WithMockUser(username = "alice",
              authorities = "ADMIN")
void bareAuthorityDoesNotMeetRoleRule() throws Exception {
    mvc.perform(get("/api/admin"))
        .andExpect(status().isForbidden());
}
```

Do not change `hasRole("ADMIN")` to `hasAuthority("ADMIN")` just to make the test green if the product policy actually stores `ROLE_ADMIN`. Fix whichever test fixture or mapper layer diverges from the data source contract.

### 5.3. Do Not Declare roles and authorities Expecting Them to Add Up

Unsuitable example:

```java
// Do not treat this as combining two permission sets:
@WithMockUser(roles = "ADMIN",
              authorities = "SCOPE_reports.read")
```

In standard versions of Spring Security Test, the `@WithMockUser` factory does not allow supplying both non-empty `roles` and `authorities` simultaneously. If you need a principal with **both** `ROLE_ADMIN` and `SCOPE_reports.read`, pass both strings via `authorities`:

```java
@WithMockUser(authorities = {
    "ROLE_ADMIN", "SCOPE_reports.read"
})
```

Similarly with `with(user(...).authorities(...))`: put all `SimpleGrantedAuthority` instances into the same list instead of assuming `roles(...)` and `authorities(...)` on the builder always accumulate.

## 6. Observing the Actual Authentication and Authorities Received

When a test returns 403, do not randomly edit role names. Diagnose at the appropriate boundary.

### 6.1. Reading Authorities in a Unit Test

If the system has a `UserDetailsService`, test the mapper/user service directly:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.userdetails.UserDetails;

import static org.assertj.core.api.Assertions.assertThat;

@Test
void loadedUserHasExpectedAuthorities() {
    UserDetails alice = userDetailsService
        .loadUserByUsername("alice");

    assertThat(alice.getAuthorities())
        .extracting("authority")
        .contains("ROLE_ADMIN")
        .doesNotContain("ROLE_ROLE_ADMIN");
}
```

When this test fails, the bug is likely in mapping from database/roles/claims to authorities. You do not need a full HTTP integration test to prove a mapper duplicates prefixes.

If using `User.withUsername(...).roles("ADMIN")` for fixtures, verify the result is actually `ROLE_ADMIN`. Do not prepend `ROLE_` again when converting the user object into `GrantedAuthority`.

### 6.2. Checking Authentication in MockMvc Response Matchers

Spring Security Test provides a matcher:

```java
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.authenticated;

mvc.perform(get("/api/admin")
        .with(user("alice").roles("ADMIN")))
    .andExpect(status().isOk())
    .andExpect(authenticated()
        .withAuthorities(
            new SimpleGrantedAuthority("ROLE_ADMIN")
        ));
```

This snippet imports `SimpleGrantedAuthority` from `org.springframework.security.core.authority`. The matcher adds an assertion about authentication inside the request test; it does not replace real HTTP Basic/JWT decoder checks when verifying credentials.

If the matcher does not fit your test style, inspect `Authentication.getAuthorities()` in a service fixture or mapper unit test; do not add a public endpoint returning the entire security context just for production debugging.

### 6.3. Print Only Permitted Data When Debugging

In a test environment, temporarily printing the **list of authority names** can be helpful:

```java
List<String> authorityNames = authentication
    .getAuthorities()
    .stream()
    .map(GrantedAuthority::getAuthority)
    .toList();
```

Do not log passwords, `Authorization` headers, Bearer tokens, session cookies, or full `Authentication.getCredentials()`. When sending traces to CI, limit sensitive data and remove temporary logs after investigation.

### 6.4. Check Which Layer Actually Enforces the Rule

A request can be blocked by multiple layers:

- `authorizeHttpRequests(...)` in `SecurityFilterChain`.
- `@PreAuthorize(...)` or `@PostAuthorize(...)` in method security (when enabled).
- `@Secured(...)` or JSR-250 annotations when configured.
- Domain-level ownership/tenant rules inside services.
- CSRF filter, login entry point, or custom authentication filter before reaching the controller.

If a URL rule permits the request yet a method rule denies it, the HTTP status is still 403. Changing `hasRole(...)` at the URL layer will not necessarily alter the outcome; inspect method-level annotations as well.

## 7. Method Security: hasRole in @PreAuthorize

When an application enables `@EnableMethodSecurity`, expressions protecting service or controller methods follow rules similar to URL authorization.

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class AdminAuditService {

    @PreAuthorize("hasRole('ADMIN')")
    public String onlyAdmin() {
        return "admin-result";
    }

    @PreAuthorize("hasAuthority('audit:read')")
    public String viewAudit() {
        return "audit-result";
    }
}
```

With the default prefix:

- `onlyAdmin()` requires authority `ROLE_ADMIN`.
- `viewAudit()` requires exact authority `audit:read`.

You can test this with a Spring application context where method security is enabled:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
class AdminAuditMethodSecurityTest {

    @Autowired
    AdminAuditService service;

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanInvokeProtectedService() {
        assertThat(service.onlyAdmin()).isEqualTo("admin-result");
    }

    @Test
    @WithMockUser(authorities = "ADMIN")
    void plainAdminAuthorityIsNotAdminRole() {
        assertThatThrownBy(() -> service.onlyAdmin())
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

For the test to be meaningful, the context must enable `@EnableMethodSecurity` and calls must go through the service's **Spring proxy**. Calling `new AdminAuditService()` directly or calling an internal method on the same bean (self-invocation) bypasses method security, creating a false-green test.

### 7.1. @Secured and @RolesAllowed Have Different Conventions

Depending on how method security is enabled:

- `@Secured("ROLE_ADMIN")` typically operates on fully prefixed authority strings.
- `@RolesAllowed("ADMIN")` (JSR-250) specifies a role name and typically applies the configured role prefix rule.
- `@PreAuthorize("hasRole('ADMIN')")` evaluates a role check expression.
- `@PreAuthorize("hasAuthority('ROLE_ADMIN')")` checks the exact string.

Do not blindly find-and-replace `@Secured("ROLE_ADMIN")` with `@RolesAllowed("ROLE_ADMIN")`, as annotation semantics and prefix configuration may differ. Check which options enable method security in your application's version.

## 8. JWT: SCOPE_ Is Not ROLE_

A very common pitfall when learning Spring Security Resource Server: a JWT carries scope `admin` or `orders.read`, while the endpoint uses `hasRole("ADMIN")`. Spring Security's JWT Resource Server by default maps `scope` or `scp` claims to authorities prefixed with **`SCOPE_`**, not `ROLE_`.

For example, a JWT payload carrying:

```json
{
  "sub": "alice",
  "scope": "orders.read admin"
}
```

With the default `JwtGrantedAuthoritiesConverter` in many Security 6.x releases, the authorities are:

```text
SCOPE_orders.read
SCOPE_admin
```

Therefore:

| Rule | With the token above |
| --- | --- |
| `hasAuthority("SCOPE_orders.read")` | Allowed if token is verified and request authenticated |
| `hasAuthority("SCOPE_admin")` | Allowed if other conditions hold |
| `hasRole("ADMIN")` | Does **not** match automatically because `ROLE_ADMIN` is absent |
| `hasAuthority("ROLE_ADMIN")` | Does **not** match |
| `hasAuthority("admin")` | Does **not** match |

**Do not automatically treat a scope as an administrative role** unless policy explicitly allows it. Scopes typically represent permissions delegated to a token accessing a resource, while roles can come from a separate user/organization management source. If your application decides the `admin` scope equals administrative access, document the rationale and test that policy explicitly.

### 8.1. With the JWT Helper, Claims Do Not Always Determine Authorities

Example:

```java
mvc.perform(get("/api/admin")
        .with(jwt().jwt(token ->
            token.claim("roles", List.of("ADMIN")))))
    .andExpect(status().isForbidden());
```

This **illustrates typical behavior** when the `jwt()` post-processor is not given custom authorities. Adding a `roles` claim to the `Jwt` object does not mean the helper invokes your production `JwtAuthenticationConverter` or automatically generates `ROLE_ADMIN`. Test post-processor authorities are configured explicitly.

To test authorization clearly, set authorities explicitly:

```java
mvc.perform(get("/api/admin")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("ROLE_ADMIN"))))
    .andExpect(status().isOk());
```

Still, this remains an **authorization test with a mocked JWT**; it does not prove the JWT decoder verified a signature or that JWT claims were converted into real authorities. To test conversion, unit test the converter; to test real Bearer authentication, send a compact JWT signed with a test key in the HTTP header.

### 8.2. Configuring JwtGrantedAuthoritiesConverter According to Contract

Suppose a trusted issuer returns the claim:

```json
{
  "sub": "alice",
  "roles": ["ADMIN", "SUPPORT"]
}
```

If the system *intentionally* treats these roles as Spring Security roles, configure the converter to prepend `ROLE_` **once**.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter granted =
        new JwtGrantedAuthoritiesConverter();

    granted.setAuthoritiesClaimName("roles");
    granted.setAuthorityPrefix("ROLE_");

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(granted);
    return converter;
}
```

In Servlet Resource Server configuration:

```java
http.oauth2ResourceServer(oauth2 ->
    oauth2.jwt(jwt -> jwt
        .jwtAuthenticationConverter(jwtAuthenticationConverter())
    )
);
```

These configuration snippets plug into an existing Spring `@Configuration` class and `SecurityFilterChain`, not a standalone Java program. Ensure `JwtDecoder` actually validates JWTs from a trusted issuer before these claims are used to grant authorities.

**Warning:** If the `roles` claim already contains `ROLE_ADMIN`, the converter above produces `ROLE_ROLE_ADMIN`. In that case, fix the **input contract** or mapping; do not change the rule to `hasRole("ROLE_ADMIN")` and compound the prefix.

### 8.3. Unit Testing the JWT Authorities Converter Separately

You can unit test the converter without calling an IdP:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

import static org.assertj.core.api.Assertions.assertThat;

class JwtRoleConverterTest {

    @Test
    void mapsPlainRoleClaimToExactlyOneRolePrefix() {
        Jwt jwt = Jwt.withTokenValue("synthetic-token")
            .header("alg", "RS256")
            .claim("sub", "alice")
            .claim("roles", List.of("ADMIN"))
            .build();

        JwtGrantedAuthoritiesConverter converter =
            new JwtGrantedAuthoritiesConverter();
        converter.setAuthoritiesClaimName("roles");
        converter.setAuthorityPrefix("ROLE_");

        assertThat(converter.convert(jwt))
            .extracting("authority")
            .containsExactly("ROLE_ADMIN");
    }

    @Test
    void alreadyPrefixedClaimNeedsContractCorrection() {
        Jwt jwt = Jwt.withTokenValue("synthetic-token")
            .header("alg", "RS256")
            .claim("roles", List.of("ROLE_ADMIN"))
            .build();

        JwtGrantedAuthoritiesConverter converter =
            new JwtGrantedAuthoritiesConverter();
        converter.setAuthoritiesClaimName("roles");
        converter.setAuthorityPrefix("ROLE_");

        assertThat(converter.convert(jwt))
            .extracting("authority")
            .containsExactly("ROLE_ROLE_ADMIN");
    }
}
```

The second test **intentionally demonstrates the failure** for diagnosis. `ROLE_ROLE_ADMIN` is not a recommended authority; it proves the converter cannot automatically know the claim was already prefixed. In production code, clarify the contract with the IdP or add a safe, separately tested mapper.

`Jwt.withTokenValue(...)` in unit tests constructs a `Jwt` object to test the converter; it does not produce a genuinely signed JWT. JWT decoder and cryptographic validation belong in a separate integration test.

### 8.4. Keeping Both Scopes and Roles

An application may need both `SCOPE_orders.read` and `ROLE_ADMIN` in the same `JwtAuthenticationToken`. Using only one `JwtGrantedAuthoritiesConverter` reading the `roles` claim can **drop** the default scope authorities unless you actively combine both sources.

A clean design can:

1. Use one converter extracting `scope`/`scp` into `SCOPE_...`.
2. Use a separate converter extracting `roles` into `ROLE_...` per trusted contract.
3. Merge both lists, deduplicating cleanly as needed.
4. Test cases where the token has both claims, only one claim, and empty claims.

This is an **authority mapping** problem, not an "add a role to `@WithMockUser`" problem. Testing with mocked `with(jwt().authorities(...))` does not prove your production JWT converter was invoked.

## 9. OAuth2/OIDC Principals Can Also Differ from Application Roles

With OAuth2 Login or OIDC Login, principals typically carry authorities like `OAUTH2_USER`, `OIDC_USER`, and authorities derived from application mapping. These do **not automatically** become `ROLE_ADMIN` just because the provider sent a `role=admin` claim or the user belongs to an IdP group.

An endpoint protected by:

```java
.requestMatchers("/api/admin").hasRole("ADMIN")
```

requires the user's post-login authentication to hold the matching authority, usually `ROLE_ADMIN`.

In downstream authorization tests, you can use:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oidcLogin;

mvc.perform(get("/api/admin").with(
        oidcLogin().authorities(
            new SimpleGrantedAuthority("ROLE_ADMIN"))))
    .andExpect(status().isOk());
```

If a test uses `oidcLogin()`/`oauth2Login()` with pre-supplied authorities, it does not test whether `OAuth2UserService`, `OidcUserService`, or a custom `GrantedAuthoritiesMapper` actually mapped roles from the IdP. To test mapping, test the mapper directly or run a real OAuth2/OIDC flow with a local IdP stub and callback, then inspect the resulting authorities after login.

### 9.1. Do Not Confuse Scopes with Application Roles

| Data source | Example | Automatically creates ROLE_ADMIN? |
| --- | --- | --- |
| OAuth2 scope | `admin`, `orders.read` | Not by default |
| OIDC claim | `groups: ["admins"]` | No, unless the app configures a mapper |
| User database | `role: "ADMIN"` | Depends on mapper/`UserDetailsService` |
| Spring Security Test `roles("ADMIN")` | Test role input | Yes, typically creates `ROLE_ADMIN` |
| `SimpleGrantedAuthority("ROLE_ADMIN")` | Complete authority string | Keeps exact string, no prefix added |

Tests must align with the product's actual authority model. Do not replace `hasRole("ADMIN")` with `hasAuthority("SCOPE_admin")` if doing so grants admin access more broadly than policy permits.

## 10. Reactive WebFlux: Same Rules, Different Testing Tools

In WebFlux, `SecurityWebFilterChain` uses similar matchers, while tests typically use `WebTestClient` instead of MockMvc.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveAuthoritySecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/admin").hasRole("ADMIN")
                .pathMatchers("/api/audit")
                    .hasAuthority("audit:read")
                .anyExchange().authenticated()
            )
            .httpBasic(httpBasic -> {})
            .build();
    }
}
```

The same controller can return `Mono<String>` or equivalent reactive types. In-memory WebFlux tests must attach the Spring Security test configurer to the client:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class ReactiveAuthorityWebTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void adminRoleIsAccepted() {
        client.mutateWith(mockUser("alice").roles("ADMIN"))
            .get()
            .uri("/api/admin")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void bareAdminAuthorityIsNotRoleAdmin() {
        client.mutateWith(mockUser("alice").authorities(
                new SimpleGrantedAuthority("ADMIN")))
            .get()
            .uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

Import `org.springframework.security.core.authority.SimpleGrantedAuthority` and ensure the WebFlux application exposes `/api/admin`; this example focuses on the security config/test and avoids accidentally reusing a Servlet controller bean in a context mixing Web MVC and WebFlux.

**Do not confuse `mockUser()` with real HTTP Basic.** A mock principal injects identity directly into the test server; to test `ReactiveAuthenticationManager`/password verification, send `Authorization: Basic ...` via `WebTestClient` and keep the real security filter chain, user details service, and password encoder.

### 10.1. Reactor Context Does Not Change Role Names

Spring Security Reactive uses `ReactiveSecurityContextHolder` and Reactor Context to propagate authentication. This differs from Servlet's ThreadLocal, yet **`GrantedAuthority.getAuthority()` is still the authority string** compared by the authorization manager per configuration.

If the right user reaches the controller yet `hasRole("ADMIN")` still returns 403, inspect the authorities rather than assuming Reactor Context was lost. Conversely, if authentication is absent, investigate security context/test setup or HTTP credentials before debugging role prefixes.

## 11. Should You Change the Role Prefix Globally?

Spring Security offers configuration points like `GrantedAuthorityDefaults` to customize the default role prefix in certain mechanisms (especially expressions/method security depending on version). Some systems intentionally use authorities without `ROLE_` to match an identity store.

However, **changing the global prefix is not the first step to fix a 403 test**:

- Different methods/DSLs using role helpers, authority managers, or custom mappers can apply prefixes differently.
- Depending on versions/mechanisms using `AuthorityAuthorizationManager.hasRole(...)`, `ROLE_` semantics may differ from a customized expression handler.
- `@WithMockUser(roles="ADMIN")` and `User.withUsername(...).roles("ADMIN")` have their own rules when building test/user fixtures; do not assume one prefix bean automatically synchronizes all of them.
- Changing the prefix can silently **broaden or narrow permissions** across dozens of endpoints/methods, introducing hard-to-spot security regressions.

If the product genuinely needs to remove or change the prefix, inventory every `hasRole`/`hasAuthority` rule, annotation, user-details mapper, JWT/OIDC converter, and test fixture, then test 200/403 across every principal type. Do not just tweak config and update expected statuses until tests turn green.

### 11.1. Role Hierarchy Does Not Fix Wrong Prefixes Automatically Either

A role hierarchy like "ADMIN implies USER" only works when input authorities and authorization managers/hierarchy beans are configured compatibly. It does not automatically turn `ROLE_ROLE_ADMIN` into `ROLE_ADMIN` or `SCOPE_admin` into `ROLE_ADMIN`.

If the system uses `RoleHierarchy`, explicitly test that a user with `ROLE_ADMIN` inherits expected permissions and a user lacking it is still denied. Do not use a hierarchy to mask a mapper producing misnamed authorities.

## 12. Diagnose 403 Methodically Instead of Guessing

When a test expects 200 yet receives 403, follow this workflow:

```mermaid
flowchart TD
    A["Test returns 403, expected 200"] --> B{"Is HTTP method CSRF-protected?"}
    B -->|Yes| C["Verify CSRF token + session first"]
    B -->|No| D{"Is the request authenticated?"}
    C --> D
    D -->|No| E["Check mock user/filter/credentials/entry point"]
    D -->|Yes| F["List GrantedAuthority.getAuthority()"]
    F --> G{"Which rule is active?"}
    G --> H["URL SecurityFilterChain"]
    G --> I["@PreAuthorize / method security"]
    H --> J["Compare strings: ROLE_ or SCOPE_?"]
    I --> J
    J --> K{"Matches policy?"}
    K -->|No| L["Fix mapper contract or test fixture"]
    K -->|Yes| M["Check other chains, hierarchy, tenant/ownership"]
    L --> N["Re-run positive + negative tests"]
    M --> N
```

### 12.1. Short Isolation Checklist

1. **HTTP method:** GET or POST? Could 403 come from CSRF?
2. **Authentication:** Is the right principal present, or is it anonymous? Did the request pass through the real manager/decoder?
3. **Authorities:** Print exact authority names rather than inferring from database role labels or JWT claims.
4. **Prefix:** Is it `ROLE_ADMIN`, `ADMIN`, `ROLE_ROLE_ADMIN`, or `SCOPE_admin`?
5. **Rule:** `hasRole("ADMIN")`, `hasAuthority("ROLE_ADMIN")`, `hasAuthority("ADMIN")`, or method security?
6. **Mapping:** How many times was the prefix applied? Did a mapper strip or alter claims?
7. **Filter chain:** Are filters enabled in the test, and does the URL match the expected chain?
8. **Negative tests:** Are anonymous and under-privileged users still rejected after the fix?

Pinpoint the **wrong layer** accurately, avoiding changing security policies to legitimize misaligned test data.

### 12.2. Distinguishing 401, 403, and 302 Results

| Result | Common interpretation | What to verify |
| --- | --- | --- |
| **401 Unauthorized** | API requires credentials or token was rejected | Basic/Bearer header, provider, decoder, entry point |
| **403 Forbidden** | Authenticated but lacks authority, or blocked by CSRF/AccessDenied | Authorities/rules/CSRF and filters |
| **302/303 redirect** | Browser login flow or handler redirect | `Location` header, session, success/failure handler |
| **200 OK** | Request succeeded | Is the URL accidentally `permitAll()` or are security filters disabled? |

Do not rely solely on HTTP status to conclude "wrong role prefix." A GET API lacking credentials and a POST lacking CSRF follow completely different paths. Check preconditions and the filter chain first.

## 13. Fixes That Produce False-Green Tests

### 13.1. Disabling Security Filters in MockMvc

```java
@AutoConfigureMockMvc(addFilters = false)
```

If the test is meant to prove `hasRole("ADMIN")`, disabling filters allows even anonymous requests to reach the controller with 200. Only use filter-disabled setups in purposeful controller unit tests, never treating them as security integration tests.

### 13.2. Switching to permitAll() to "Fix the Error"

```java
// Wrong if endpoint requires ADMIN:
.requestMatchers("/api/admin").permitAll()
```

This erases the policy without fixing authority mapping. Always keep anonymous and non-admin negative tests to catch regressions.

### 13.3. Putting @WithMockUser(roles="ADMIN") on Every Test

Pre-granting ADMIN in tests can hide bugs in JWT, database, or IdP mappers. Pick fixtures matching the goal: `@WithMockUser` for authorization rules; real HTTP Basic for authentication providers; Bearer JWT signed with a test key for decoders and claim converters.

### 13.4. Manually Inserting ROLE_ into JWT Claims Without a Contract

When an issuer provides role `ADMIN`, the converter may prepend `ROLE_`. If a test edits the JWT fixture to `ROLE_ADMIN` while the converter still adds `ROLE_`, it introduces prefix duplication. Claims must reflect the IdP contract, not the already-mapped authority string.

### 13.5. Replacing hasRole with hasAuthority Without Understanding the Requirement

Changing:

```java
hasRole("ADMIN")
```

to:

```java
hasAuthority("ADMIN")
```

changes the exact string checked. In a system using `ROLE_ADMIN`, this change can lock out real admins with 403 or admit users holding a bare `ADMIN` authority from another source. Only change it when policy and source data intentionally change.

### 13.6. Ignoring Authorities on Real Requests

Passing a test with `with(user("alice").roles("ADMIN"))` does not prove DB user Alice or a real JWT carries that role. When production bugs occur, test the **role mapper or authentication provider** layer alongside a request passing through the filter chain.

### 13.7. Changing the Global Role Prefix Without Auditing Call Sites

A prefix configuration bean may affect certain expressions without changing every helper, converter, or authorization manager. After changing it, run a regression suite covering Servlet URL rules, method security, WebFlux, and token conversion along their real execution paths.

## 14. Minimum Test Matrix Against Role/Authority Bugs

| Test case | Data/actor | Rule | Expected |
| --- | --- | --- | --- |
| Valid role name | `roles("ADMIN")` → `ROLE_ADMIN` | `hasRole("ADMIN")` | 200 |
| Valid full authority | `authorities("ROLE_ADMIN")` | `hasRole("ADMIN")` | 200 |
| Bare authority | `authorities("ADMIN")` | `hasRole("ADMIN")` | 403 |
| Duplicated prefix | `authorities("ROLE_ROLE_ADMIN")` | `hasRole("ADMIN")` | 403 |
| Business authority | `authorities("audit:read")` | `hasAuthority("audit:read")` | 200 |
| Role does not imply business permission | `roles("ADMIN")` | `hasAuthority("audit:read")` | 403 unless mapped/hierarchy |
| Anonymous | No authentication | `hasRole("ADMIN")` | 401 or redirect per entry point |
| Valid JWT scope | `SCOPE_orders.read` | `hasAuthority("SCOPE_orders.read")` | 200 with valid token |
| JWT scope is not a role | `SCOPE_admin` | `hasRole("ADMIN")` | 403 |
| Valid JWT role mapper | Claim `roles=["ADMIN"]` → `ROLE_ADMIN` | `hasRole("ADMIN")` | 200 |
| JWT mapper duplicated prefix | Claim `roles=["ROLE_ADMIN"]` + prefix `ROLE_` | `hasRole("ADMIN")` | 403 |
| Method security | `@PreAuthorize("hasRole('ADMIN')")` | `ROLE_ADMIN` | Allowed |
| Blocked by CSRF | POST without CSRF token | Any role rule | Usually 403, do not blame prefix |

This matrix can run at multiple layers:

- **Unit mapper:** verifies input roles/claims map to the exact expected `GrantedAuthority.getAuthority()`.
- **MockMvc/WebTestClient:** verifies URL security and method security allow or deny properly.
- **HTTP integration:** verifies real credentials/Bearer tokens produce expected authorities and filters enforce them.
- **OAuth2/OIDC protocol integration:** verifies principals/authorities after callback or user service mapping from verified IdP data.

## 15. Lab Exercise

A project has an endpoint `GET /api/admin` protected by `hasRole("ADMIN")`. DB user Alice has role `ROLE_ADMIN`; after a mapper change, all admins receive 403 even though controller unit tests stay green.

Proceed step by step:

1. **Verify mapper output:** Write a unit test for the service producing `UserDetails`/`GrantedAuthority`, asserting `ROLE_ADMIN` is present and `ROLE_ROLE_ADMIN` is absent.
2. **Verify test fixtures:** Write `MockMvc` tests with `with(user("alice").roles("ADMIN"))` and with `authorities(new SimpleGrantedAuthority("ROLE_ADMIN"))`; both must succeed.
3. **Prove denial branches:** Try `authorities("ADMIN")` and `authorities("ROLE_ROLE_ADMIN")`, expecting 403; verify anonymous requests are rejected.
4. **Check source data:** If the DB stores `ROLE_ADMIN`, fix the mapper not to prepend the prefix again; or standardize the domain contract to store `ADMIN` and prefix once.
5. **Check tokens:** If the API also uses JWT, test claim `roles=["ADMIN"]` with `JwtGrantedAuthoritiesConverter`, asserting `ROLE_ADMIN`. Test `roles=["ROLE_ADMIN"]` to demonstrate prefix duplication if the mapper isn't adjusted.
6. **Check method security/Reactive:** If `@PreAuthorize` or another WebFlux chain exists, run corresponding 200/403 cases; do not assume fixing one URL rule fixes every rule.
7. **Regression suite:** Retain negative tests after the fix to ensure the endpoint wasn't accidentally opened via `permitAll()` or switched to a policy-violating authority.

**Completion criteria:** Learners can explain why the role name `ADMIN`, full authority `ROLE_ADMIN`, and JWT scope authority `SCOPE_admin` **are not the same string**; demonstrate that `roles("ADMIN")` adds the prefix while `authorities("ROLE_ADMIN")` keeps the string verbatim; trace where `ROLE_ROLE_ADMIN` originates and fix the right mapping layer. After fixing, both 200 for authorized users and 403 for under-privileged users must remain accurate, rather than making a test "green" by weakening security policy.
