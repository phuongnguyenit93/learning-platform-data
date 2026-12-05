# hasRole, hasAuthority, and Prefix Conventions

## 1. Why Can the Right Identity Still Be Denied?

Suppose a user has logged in successfully, holds the administrator role, and calls `GET /admin/audit`. The controller exists, yet the server returns `403 Forbidden`. When you inspect the test, you see:

```java
@WithMockUser(authorities = "ADMIN")
```

While the HTTP configuration is:

```java
.requestMatchers(HttpMethod.GET, "/admin/audit").hasRole("ADMIN")
```

The two strings `ADMIN` and `ROLE_ADMIN` **are not the same**. Under Spring Security's default convention, `hasRole("ADMIN")` requires a `GrantedAuthority` with the value `ROLE_ADMIN`. The annotation in the example creates an authority equal to `ADMIN`, so the test fails. This is one of the most common reasons authorization tests look reasonable yet produce the opposite of the expected result.

In **SPRING_SECURITY_TESTING**, learners use `spring-security-test` to verify authentication, authorization, and HTTP protections on both Servlet and Reactive applications. This lesson focuses on **how Spring Security represents authorities** and how to use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC principals to prove that authority rules actually take effect.

After this lesson, you will be able to:

- Distinguish `Authentication`, `GrantedAuthority`, roles, and OAuth2 scopes.
- Choose `hasRole`, `hasAnyRole`, `hasAuthority`, and `hasAnyAuthority` matching your authority data.
- Predict accurately where `ROLE_` and `SCOPE_` appear, when a prefix is merely a convention, and when an exact string match is required.
- Write tests for both **permitted** and **denied** cases without confusing `401`, `403`, and CSRF.
- Diagnose authority mismatches in HTTP security, method security, and JWT Resource Servers.

## 2. How Are Authorities Stored in Spring Security?

Once a request is authenticated, Spring Security represents the identity via `Authentication`. This object typically holds:

- `principal`: the user or token subject.
- `credentials`: credential material when applicable; sensitive credentials should never be logged.
- `authenticated`: authentication status set by the authentication mechanism.
- `authorities`: the collection of `GrantedAuthority` instances determining what the principal may do.

A common `GrantedAuthority` is `SimpleGrantedAuthority`, which simply wraps **a single string**:

```java
new SimpleGrantedAuthority("ROLE_ADMIN");
new SimpleGrantedAuthority("SCOPE_reports.read");
new SimpleGrantedAuthority("document:approve");
```

All three values above are `GrantedAuthority` instances. Spring Security does not infer any relationship among them from their names alone. Authorization conditions check one or more of those strings according to configured rules.

Consider two users:

| Principal | `Authentication.getAuthorities()` | Meaning under the example policy |
| --- | --- | --- |
| `alice` | `ROLE_USER` | Regular user |
| `bob` | `ROLE_ADMIN`, `SCOPE_reports.read` | Administrator with report-reading authority |

If an endpoint requires `ROLE_ADMIN`, `alice` is denied and `bob` is permitted. If another endpoint requires `SCOPE_reports.read`, `bob` is also permitted, but **only because of having that authority**, not because `ROLE_ADMIN` automatically implies the scope.

### Roles Are Also Represented as Authorities

In Spring Security, a role **is normally an authority with the `ROLE_` prefix**. There is no global built-in role list that automatically assigns meaning to `ADMIN`, `USER`, or `MANAGER`. Role names and relationships between roles must be decided by the application, or explicitly declared via mapping/authorization rules.

Distinguish two levels:

1. **Logical role name:** `ADMIN`.
2. **Authority string stored in `Authentication` by default:** `ROLE_ADMIN`.

On the request side, `hasRole("ADMIN")` lets you write policy at the logical name level, whereas `hasAuthority("ROLE_ADMIN")` requires the exact full string.

## 3. Four Key APIs and How They Match in Practice

| API | Interpretation with default prefix | What must the principal have to pass? |
| --- | --- | --- |
| `hasRole("ADMIN")` | Checks authority `ROLE_ADMIN` | Has `ROLE_ADMIN` |
| `hasAnyRole("USER", "ADMIN")` | Checks **at least one** of `ROLE_USER` or `ROLE_ADMIN` | Has either one |
| `hasAuthority("ADMIN")` | Checks authority matching exact string `ADMIN` | Has `ADMIN` |
| `hasAnyAuthority("document:read", "document:write")` | Checks **at least one** of the passed strings | Has `document:read` or `document:write` |

With the default convention:

```java
// These two expressions require the same authority:
.hasRole("ADMIN")
.hasAuthority("ROLE_ADMIN")

// These two expressions are NOT equivalent:
.hasRole("ADMIN")       // looks for ROLE_ADMIN
.hasAuthority("ADMIN")  // looks for exact ADMIN
```

`hasAnyRole` and `hasAnyAuthority` combine choices with **OR** logic: only one matching authority is needed. If you need two authorities **at the same time**, you must declare an appropriate combined rule, such as a custom `AuthorizationManager`, or use a method security expression where applicable. Never write `hasAnyAuthority("a", "b")` expecting both to be required.

### Common Mistakes

**1. Double-prefixing.** Under the default convention, passing `"ROLE_ADMIN"` to `hasRole` is a misuse. Pass `"ADMIN"` or explicitly use `hasAuthority("ROLE_ADMIN")`.

**2. Treating roles as an implicit hierarchy.** Someone with only `ROLE_ADMIN` does not automatically have `ROLE_USER`. If an endpoint requires `hasRole("USER")`, a principal holding only `ROLE_ADMIN` will not necessarily pass. When `ADMIN` should also access `USER` features, grant the appropriate authorities, use `hasAnyRole`, or configure a role hierarchy explicitly.

**3. Thinking `hasAuthority` adds a prefix automatically.** `hasAuthority("SCOPE_reports.read")` requires exact `SCOPE_reports.read`; `hasAuthority("reports.read")` requires exact `reports.read`. Spring Security does not transform those strings during matching.

**4. Equating successful login with sufficient authority.** `authenticated()` only requires an authenticated principal; `hasRole`/`hasAuthority` adds an authority condition. Thus, a valid `Authentication` may pass `/api/me` yet be denied at `/admin/audit`.

## 4. Where Does the `ROLE_` Convention Come From?

`ROLE_` is the **default prefix** of many role-checking mechanisms in Spring Security. For example:

```java
@PreAuthorize("hasRole('ADMIN')")
public AuditLog readAuditLog() { /* ... */ }
```

Under default method security configuration, this expression also targets `ROLE_ADMIN`. In the HTTP DSL:

```java
.requestMatchers("/admin/**").hasRole("ADMIN")
```

Under default configuration, this likewise requires `ROLE_ADMIN`. Even though the syntax looks similar, these are **two enforcement layers**: one handles HTTP requests, the other handles method invocations. Never conclude that the method layer has been tested just because an HTTP matcher test succeeded.

Spring Security provides customization points for the role prefix convention, such as `GrantedAuthorityDefaults` for components that support it. However, **never assume a single prefix configuration automatically alters every API and every AuthorizationManager across every version**. In particular, `hasRole` factories of some authorization managers apply the `ROLE_` convention directly. When a project switches to another prefix, verify the exact mapping used at every layer: HTTP, method, expression handler, and test fixtures.

If the project needs unprefixed authorities or a custom prefix like `APP_ADMIN`, the transparent approach in the policy is:

```java
.requestMatchers("/admin/**").hasAuthority("APP_ADMIN")
```

In that case, fixtures must create **exact** `APP_ADMIN`. Changing the prefix without re-checking the entire authority pipeline causes `403` errors or broader access than intended.

## 5. OAuth2/JWT's `SCOPE_` Convention Is a Different Matter

In an OAuth2 Resource Server using JWT, a token can carry a `scope` or `scp` claim, for example:

```json
{
  "sub": "reader-17",
  "scope": "reports.read reports.export"
}
```

Spring Security's common default authority converter (`JwtGrantedAuthoritiesConverter`) reads scopes and creates authorities:

```text
SCOPE_reports.read
SCOPE_reports.export
```

Therefore, the policy:

```java
.requestMatchers(HttpMethod.GET, "/api/reports")
    .hasAuthority("SCOPE_reports.read")
```

matches a mapped token containing `SCOPE_reports.read`. By contrast, `hasRole("reports.read")` looks for `ROLE_reports.read` under the default convention, and is not equivalent.

| String in JWT or principal | Authority string checked | Default matching expression |
| --- | --- | --- |
| Scope `reports.read` after default converter | `SCOPE_reports.read` | `hasAuthority("SCOPE_reports.read")` |
| Logical role `ADMIN` mapped to standard role | `ROLE_ADMIN` | `hasRole("ADMIN")` |
| Custom permission `invoice:approve` | `invoice:approve` | `hasAuthority("invoice:approve")` |

Note: `SCOPE_` is a prefix applied by **the scope-to-authority conversion step**. It is not a general rule of `hasAuthority`. An application can configure its converter to use another claim or prefix, such as `permissions` and `PERM_`. When the converter changes, both endpoint configurations and test data must reflect the **post-conversion authority**.

## 6. Example API: Separating Login, Role, and Scope

Suppose a Servlet application provides:

| Method and URL | Policy | Sample handler result |
| --- | --- | --- |
| `GET /public/ping` | Public | `200 OK` |
| `GET /api/me` | Authenticated | `200 OK`, returns username |
| `GET /api/team` | `ROLE_USER` or `ROLE_ADMIN` | `200 OK` |
| `GET /admin/audit` | `ROLE_ADMIN` | `200 OK` |
| `GET /api/reports` | `SCOPE_reports.read` | `200 OK` |
| `POST /admin/jobs` | `ROLE_ADMIN` and valid CSRF | `202 Accepted` |
| Other URLs | Denied by default | Depends on identity and entry point |

`SecurityFilterChain` configuration:

```java
@Configuration
class RoleAuthoritySecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/public/ping").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers(HttpMethod.GET, "/admin/audit")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/admin/jobs")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/team")
                    .hasAnyRole("USER", "ADMIN")
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The configuration uses **HTTP Basic** so anonymous cases hitting protected endpoints receive `401 Unauthorized` in the examples. CSRF remains enabled by default, so `POST /admin/jobs` needs a valid token to actually test the `hasRole("ADMIN")` rule. In a form-login application, anonymous users may receive a `302` login redirect; in a Bearer Resource Server, the response mechanism depends on the Bearer entry point.

To provide real endpoints for testing:

```java
@RestController
class ExampleController {
    @GetMapping("/public/ping")
    String ping() { return "pong"; }

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/team")
    String team() { return "team"; }

    @GetMapping("/admin/audit")
    String audit() { return "audit"; }

    @GetMapping("/api/reports")
    String reports() { return "report"; }

    @PostMapping("/admin/jobs")
    ResponseEntity<Void> createJob() {
        return ResponseEntity.accepted().build();
    }
}
```

The controller only illustrates authorization at the **HTTP layer**. In a real application, you must also test data ownership and the side effects of write operations.

## 7. Predicting Outcomes from Authority Sets

Suppose each persona has an exact authority set:

| Test identity | Granted authorities |
| --- | --- |
| Anonymous | No authenticated Authentication |
| `regular` | `ROLE_USER` |
| `admin` | `ROLE_ADMIN` |
| `reader` | `SCOPE_reports.read` |
| `operator` | `ROLE_ADMIN`, `SCOPE_reports.read` |

With the HTTP Basic configuration from the previous section and **valid CSRF for the POST request**, the expected outcomes are:

| Endpoint | Anonymous | Regular | Admin | Reader | Operator |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /public/ping` | `200` | `200` | `200` | `200` | `200` |
| `GET /api/me` | `401` | `200` | `200` | `200` | `200` |
| `GET /api/team` | `401` | `200` | `200` | `403` | `200` |
| `GET /admin/audit` | `401` | `403` | `200` | `403` | `200` |
| `GET /api/reports` | `401` | `403` | `403` | `200` | `200` |
| `POST /admin/jobs` | `401` | `403` | `202` | `403` | `202` |

The matrix shows:

- Admin **does not implicitly have the report-reading scope**; the `GET /api/reports` row must reject an admin who only has `ROLE_ADMIN`.
- Reader **does not implicitly have the USER role**; the `GET /api/team` row must reject someone who only has `SCOPE_reports.read`.
- Operator is allowed in both areas because the fixture grants **both distinct authorities**.
- For `POST`, you must send a valid CSRF token when testing permissions. If the token is missing, `403` may come from `CsrfFilter` before the authorization step.

A quality matrix must test **negative cases**. If you only verify that `operator` can call every endpoint, you have not proved that the boundary between role and scope exists.

## 8. MockMvc: Testing `@WithMockUser(roles)` and `@WithMockUser(authorities)`

In a Spring Boot Servlet application, add `spring-security-test` in test scope; if the project uses Spring Boot Test/JUnit Jupiter, you can write:

```java
@WebMvcTest(ExampleController.class)
@Import(RoleAuthoritySecurityConfig.class)
class RoleAuthorityMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCanAccessPublicPing() throws Exception {
        mvc.perform(get("/public/ping"))
           .andExpect(status().isOk())
           .andExpect(content().string("pong"));
    }

    @Test
    void anonymousNeedsAuthenticationForAudit() throws Exception {
        mvc.perform(get("/admin/audit"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminRoleCanAccessAudit() throws Exception {
        mvc.perform(get("/admin/audit"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "ADMIN")
    void plainAdminAuthorityDoesNotSatisfyHasRole() throws Exception {
        mvc.perform(get("/admin/audit"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "ROLE_ADMIN")
    void prefixedAuthoritySatisfiesHasRole() throws Exception {
        mvc.perform(get("/admin/audit"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminRoleDoesNotGrantReportScope() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void reportScopeCanAccessReports() throws Exception {
        mvc.perform(get("/api/reports"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_reports.read")
    void reportScopeDoesNotGrantAdminRole() throws Exception {
        mvc.perform(get("/admin/audit"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanSubmitWithValidCsrf() throws Exception {
        mvc.perform(post("/admin/jobs").with(csrf()))
           .andExpect(status().isAccepted());
    }
}
```

The illustrative snippets omit `import` statements: you need `@WebMvcTest`, `@Import`, `@Test`, `@WithMockUser`, static imports `get`/`post` from `MockMvcRequestBuilders`, `status`/`content` from `MockMvcResultMatchers`, and `csrf` from `SecurityMockMvcRequestPostProcessors`.

**The two fixture declarations are not equivalent:**

```java
@WithMockUser(roles = "ADMIN")
// Creates GrantedAuthority: ROLE_ADMIN

@WithMockUser(authorities = "ADMIN")
// Creates GrantedAuthority: ADMIN

@WithMockUser(authorities = "SCOPE_reports.read")
// Creates GrantedAuthority: SCOPE_reports.read
```

`@WithMockUser` places a mock Authentication into `SecurityContext` for the test. It does not check passwords, tokens, or real login flows. This test proves **authorization behavior when a principal has a specific set of authorities**. To test real HTTP Basic, send credentials with `httpBasic(...)` against a `UserDetailsService` or configured authentication provider for the test; never use `@WithMockUser` and conclude that the authentication path has been verified.

### Testing Multiple Personas in One Test

If you need to compare principals without creating many methods, use `user()` and `anonymous()` per request:

```java
@Test
void roleAndScopeHaveDifferentResults() throws Exception {
    mvc.perform(get("/api/reports").with(anonymous()))
       .andExpect(status().isUnauthorized());

    mvc.perform(get("/api/reports").with(user("admin").roles("ADMIN")))
       .andExpect(status().isForbidden());

    mvc.perform(get("/api/reports").with(
            user("reader").authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());

    mvc.perform(get("/admin/audit").with(
            user("operator").authorities(
                new SimpleGrantedAuthority("ROLE_ADMIN"),
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());
}
```

`user("admin").roles("ADMIN")` adds the role prefix by convention. `user("reader").authorities(...)` uses the exact authorities passed in. When a principal needs both a role and a scope, grant both authority strings as in the `operator` case.

Ensure your test setup actually applies security filters: `@WebMvcTest`/`@AutoConfigureMockMvc` with Spring Security properly configured, or `MockMvcBuilders` with `springSecurity()` applied when building manually. If filters are bypassed, endpoints can return `200` and produce false authorization test results.

## 9. Inspecting SecurityContext and Authorization Traces

When a test gets an unexpected `403`, inspect the **actual authorities** attached to the principal rather than guessing from role names:

```java
@Test
@WithMockUser(username = "alice", roles = "ADMIN")
void mockAdminHasRolePrefixedAuthority() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

    assertThat(auth.isAuthenticated()).isTrue();
    assertThat(auth.getName()).isEqualTo("alice");
    assertThat(auth.getAuthorities())
        .extracting(GrantedAuthority::getAuthority)
        .contains("ROLE_ADMIN");
}
```

This example uses AssertJ. Servlet-scoped tests use the `SecurityContextHolder` prepared by Spring Security Test for methods annotated with `@WithMockUser`. In WebFlux, authentication is primarily propagated through the **Reactor Context**; do not use `ThreadLocal SecurityContextHolder` as evidence that a principal exists throughout a reactive pipeline.

In HTTP tests, you can assert on Authentication using Spring Security Test matchers or record the identity in a controlled fixture endpoint. Avoid logging credentials, access tokens, or sensitive identity details just to debug authorities.

### Method Security Uses the Same Authority Strings

`@PreAuthorize` commonly applies policies at the method level:

```java
@EnableMethodSecurity
@Configuration
class MethodSecurityConfig { }

@Service
class ReportService {
    @PreAuthorize("hasRole('ADMIN') or hasAuthority('SCOPE_reports.read')")
    public String readReport() {
        return "report";
    }
}
```

Under default configuration, the `ADMIN` role in that expression requires `ROLE_ADMIN`; the scope expression requires exact `SCOPE_reports.read`. If you mock the entire `ReportService` in a `@WebMvcTest`, the method-security proxy on the real service may not run at all. To prove `@PreAuthorize` takes effect, tests must invoke the real Spring-managed bean/proxy with method security enabled.

## 10. JWT/OAuth2: Testing Mocked Authorities and Real Mapping

With an OAuth2 Resource Server, `jwt()` from `SecurityMockMvcRequestPostProcessors` lets you simulate a `JwtAuthenticationToken` at the request level:

```java
@Test
void jwtWithReportScopeCanReadReports() throws Exception {
    mvc.perform(get("/api/reports").with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
       .andExpect(status().isOk());
}

@Test
void jwtWithoutReportScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/reports").with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read"))))
       .andExpect(status().isForbidden());
}
```

These two cases verify **authorization given already-granted authorities**, not reading the `scope` claim, checking the JWT signature, expiration, issuer, or audience. Specifically, when calling `jwt().authorities(...)`, you dictate the resulting authorities and bypass deriving them from a real access token.

To test **converting claims into authorities**, you must execute the real converter or send a bearer token through an appropriate Resource Server/decoder configuration. If a project customizes the converter like this:

```java
JwtGrantedAuthoritiesConverter converter =
    new JwtGrantedAuthoritiesConverter();
converter.setAuthoritiesClaimName("permissions");
converter.setAuthorityPrefix("PERM_");

JwtAuthenticationConverter authenticationConverter =
    new JwtAuthenticationConverter();
authenticationConverter.setJwtGrantedAuthoritiesConverter(converter);
```

then a JWT with a `permissions` claim containing `"reports.read"` will be mapped to `PERM_reports.read` if the converter is wired into the Resource Server. The corresponding rule must be:

```java
.hasAuthority("PERM_reports.read")
```

Instantiating the converter **is not enough**; it must be registered in the actual JWT authentication configuration. For Servlet, configuration typically uses `oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> jwt.jwtAuthenticationConverter(authenticationConverter)))`. For Reactive, configure the corresponding converter using the Reactive API. Integration tests should verify the post-conversion authority list as well as rejection of tokens missing the required authority.

For browser-based **OAuth2 Login** or **OIDC Login**, use `oauth2Login()`/`oidcLogin()` for MockMvc; WebFlux has `mockOAuth2Login()`/`mockOidcLogin()`. These fixtures represent a logged-in browser principal and are not automatically equivalent to a bearer token for a Resource Server. Identify whether the endpoint checks `ROLE_`, `SCOPE_`, or a custom authority, and configure your test data accordingly.

## 11. Reactive/WebFlux: hasRole and hasAuthority Have the Same Meaning

In WebFlux, the HTTP policy lives in `SecurityWebFilterChain` and `authorizeExchange`:

```java
@Configuration
class ReactiveRoleAuthorityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.GET, "/public/ping").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(HttpMethod.GET, "/admin/audit")
                    .hasRole("ADMIN")
                .pathMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Assuming `ReactiveExampleController` exposes the endpoints above with the same response values as the Servlet example, `WebTestClient` tests can be written as:

```java
@WebFluxTest(ReactiveExampleController.class)
@Import(ReactiveRoleAuthorityConfig.class)
class ReactiveRoleAuthorityTest {
    @Autowired WebTestClient client;

    @Test
    void anonymousCannotReadAudit() {
        client.get().uri("/admin/audit")
              .exchange()
              .expectStatus().isUnauthorized();
    }

    @Test
    void adminRoleCanReadAudit() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .get().uri("/admin/audit")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void plainAdminAuthorityCannotReadAudit() {
        client.mutateWith(mockUser("plain").authorities(
                  new SimpleGrantedAuthority("ADMIN")))
              .get().uri("/admin/audit")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void scopeReaderCanReadReports() {
        client.mutateWith(mockUser("reader").authorities(
                  new SimpleGrantedAuthority("SCOPE_reports.read")))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isOk();
    }

    @Test
    void adminWithoutScopeCannotReadReports() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .get().uri("/api/reports")
              .exchange()
              .expectStatus().isForbidden();
    }
}
```

In Reactive, `mockUser` comes from `SecurityMockServerConfigurers`; in Servlet, `user` comes from `SecurityMockMvcRequestPostProcessors`. If a test builds `WebTestClient` manually, integrate security so requests flow through the chain; a test that calls the handler while bypassing `SecurityWebFilterChain` will not prove authorization.

With Reactive JWT, use `mockJwt()` to set authorities:

```java
client.mutateWith(mockJwt().authorities(
          new SimpleGrantedAuthority("SCOPE_reports.read")))
      .get().uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
```

Like `jwt()` on Servlet, `mockJwt()` is useful for testing permissions, but **does not replace** decoder tests and real bearer-token verification.

## 12. CSRF, 401, and 403: Three Things Very Easily Confused

Even when the role is right, `POST`, `PUT`, `PATCH`, or `DELETE` can return `403` due to a **missing or invalid CSRF token** in an application with CSRF protection. Therefore, role tests on write endpoints must send a valid CSRF token to isolate the authority condition:

```java
@Test
@WithMockUser(roles = "USER")
void ordinaryUserCannotCreateAdminJobEvenWithCsrf() throws Exception {
    mvc.perform(post("/admin/jobs").with(csrf()))
       .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void adminWithoutCsrfIsStillForbidden() throws Exception {
    mvc.perform(post("/admin/jobs"))
       .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "ADMIN")
void adminWithCsrfCanCreateJob() throws Exception {
    mvc.perform(post("/admin/jobs").with(csrf()))
       .andExpect(status().isAccepted());
}
```

Distinguish them:

| Outcome | Typical meaning in the example configuration | What to verify |
| --- | --- | --- |
| `401 Unauthorized` | Unauthenticated request under HTTP Basic or authentication failure | `AuthenticationEntryPoint` and authentication mechanism |
| `403 Forbidden` | Authenticated but missing authority; can also be missing/invalid CSRF | Which security filter rejected it, authority set, and CSRF state |
| `302 Found` | Form login may redirect anonymous users to the login page | `Location` header and login configuration |
| `200`/`202` | Security lets the request through, handler succeeds | Body, actual status, and side effects |

If an anonymous `POST /admin/jobs` test omits CSRF, `CsrfFilter` may return `403` before authentication runs. To assert `401` in this HTTP Basic configuration, send a **valid CSRF token** and test the authentication path. For a completely stateless Resource Server configured to omit CSRF appropriately, expectations must follow the deployed policy.

## 13. Field Guide to Diagnosing Role/Authority Mismatches

When an authorization test yields an unexpected result, check in order:

1. **Which string does the policy require?** `hasRole("ADMIN")` → `ROLE_ADMIN` under default configuration; `hasAuthority("ADMIN")` → exact `ADMIN`.
2. **What does the principal actually hold?** Check `Authentication.getAuthorities()`, the `Authentication` type, and the active identity.
3. **Where do the authorities come from?** `@WithMockUser(roles)`, `@WithMockUser(authorities)`, `user().roles()`, JWT converter, or authentication provider data.
4. **Is there a role/claim mapping?** Check converter configuration, prefixes, and claims; do not assume `ROLE_ADMIN` and `SCOPE_reports.read` are interchangeable.
5. **Which matcher applied?** Rules are evaluated in order in `authorizeHttpRequests`/`authorizeExchange`; a broad matcher can prevent a narrow rule from running.
6. **Are you testing URL or method security?** `@PreAuthorize` is only verified if the request/call passes through a proxy with method security enabled.
7. **Which filter rejected first?** For write requests, rule out CSRF errors before concluding a role is missing.
8. **Does the client run through security?** Especially when constructing `MockMvc` or `WebTestClient` manually.

| Symptom | Likely cause | Fix or confirming check |
| --- | --- | --- |
| `@WithMockUser(authorities = "ADMIN")` gets `403` with `hasRole("ADMIN")` | Prefix mismatch | Use `roles = "ADMIN"` or authority `ROLE_ADMIN` |
| `@WithMockUser(roles = "ADMIN")` gets `403` with `hasAuthority("ADMIN")` | Fixture creates `ROLE_ADMIN` | Choose `hasRole` or declare explicit `ADMIN` authority |
| JWT has `scope: reports.read` but `hasRole("reports.read")` returns `403` | Scope is mapped to `SCOPE_reports.read` | Use `hasAuthority("SCOPE_reports.read")` or align converter and policy |
| Admin cannot pass an endpoint requiring USER role | No default role hierarchy | Grant authorities / `hasAnyRole` / explicit hierarchy |
| Permission tests PASS yet invalid-signature token is accepted in test | Test uses `jwt()` to mock the principal | Add an integration test through a real JWT decoder |
| Write requests always return `403`, even for admin | Missing/invalid CSRF | Add valid `csrf()` before varying authorities |
| Anonymous passes through protected endpoint | Filter chain not attached or overly broad matcher | Verify `springSecurity()` and rule ordering |

Never fix a test by changing `403` to `200` or adding arbitrary roles until it turns green. Establish the **authority contract** first, then adjust the policy or fixture to reflect that contract accurately.

## 14. Practice: Write an Authority Matrix Independent of Role Names

Given an invoice management API:

- `GET /public/plans`: public.
- `GET /api/invoices`: authenticated user with `SCOPE_invoices.read`.
- `POST /api/invoices`: authenticated user with `SCOPE_invoices.write`; requires a valid token if CSRF is enabled.
- `GET /admin/users`: `ROLE_ADMIN`.
- `POST /admin/users/42/disable`: `ROLE_ADMIN` and valid CSRF in a session-based configuration.

Follow these steps:

1. Write `SecurityFilterChain` or `SecurityWebFilterChain` with specific matchers by method/URL, placing narrow rules first and ending with `denyAll`.
2. Create five personas: anonymous, `ROLE_USER`, `ROLE_ADMIN`, `SCOPE_invoices.read`, and a principal with both `ROLE_ADMIN` and `SCOPE_invoices.write`. Build the expected outcome matrix for each endpoint.
3. Use `@WithMockUser(roles = "ADMIN")` and `@WithMockUser(authorities = "ROLE_ADMIN")` to prove both fixtures pass `hasRole("ADMIN")`. Add `authorities = "ADMIN"` to demonstrate the negative case.
4. For the invoice API, use principals with only `SCOPE_invoices.read`, only `SCOPE_invoices.write`, and both to verify that each scope grants only its intended operation.
5. For `POST`, test valid, missing, and invalid CSRF tokens. Keep an authorized identity in CSRF tests; keep valid CSRF in role/scope tests.
6. If the system uses JWT, add an integration test proving the real converter creates the expected authorities from token claims and that tokens lacking the scope are rejected.

**Completion criteria:** every positive and negative case runs through the real security layer; authorization tests match the exact **post-mapping authority strings**; roles and scopes are not treated as synonymous; and `403` results are only attributed to missing permissions after ruling out CSRF and test configuration mistakes.
