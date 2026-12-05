# Building an Authorization Matrix for APIs with Regular Users, Admins, and Anonymous Access

An application with three types of callers — **anonymous**, **regular users**, and **administrators** — cannot be protected by a single test verifying that an admin can call an API successfully. If an endpoint is accidentally changed from `hasRole("ADMIN")` to `permitAll()`, the admin test expecting HTTP 200 will still pass, while anonymous callers can read administrative data.

In the **Integrated Practice** chapter of the `SPRING_SECURITY_TESTING` module, we build an **authorization matrix** first, then turn each cell in the table into a test case. The examples use `MockMvc`, `spring-security-test`, `@WithMockUser`, real HTTP Basic, and `WebTestClient` to prove **allow or deny** decisions across Spring Security Servlet and Reactive stacks.

The goal is not merely to memorize the `roles("ADMIN")` syntax. Learners should be able to answer:

- **Who** sends the request: anonymous, a user with `ROLE_USER`, or an admin with `ROLE_ADMIN`?
- **What action** is being performed: GET public data, read personal profile info, access member data, view an admin summary, or POST to create a report?
- **Which security conditions** apply: authentication, role/authority, and CSRF?
- **Which HTTP status** is expected, and what is actually proven when the test passes?
- **Which boundary** is being tested: authorization with a mock principal, a provider verifying real credentials, or headers/cookies passing through a live HTTP server?

**Core principle:** A matrix is valuable when it contains both **ALLOW** and **DENY** cells. For critical APIs, negative cases prevent unintended privilege expansion.

## 1. Defining Three Principal Groups and the Meaning of Roles

We design a sample application following the RBAC (*Role-Based Access Control*) model with three groups.

| Principal | Authentication | Granted Authorities | Meaning |
| --- | --- | --- | --- |
| **Anonymous** | No signed-in account; Spring Security may create an internal anonymous token | No `ROLE_USER`/`ROLE_ADMIN` | Can only access public content |
| **USER — Linh** | Authenticated | `ROLE_USER` | Can view personal info and member-only content |
| **ADMIN — Root** | Authenticated | `ROLE_ADMIN` | Can view personal info and administrative content; permitted into the member area via an explicit rule |

Two design decisions are worth noting:

1. **Admin does not automatically inherit USER.** Spring Security does not assume by default that `ROLE_ADMIN` implies `ROLE_USER`. If the application wants both to access the member area, it can use `hasAnyRole("USER", "ADMIN")`, grant both authorities to admin, or explicitly define a role hierarchy.
2. **Anonymous is not "a user with username anonymousUser".** Spring Security may build an `AnonymousAuthenticationToken` for uniform handling, but `authenticated()` does not treat anonymous as a signed-in user. Do not manually check `isAuthenticated()` on an anonymous token and grant access based on that.

In this lesson, the admin account only needs `ROLE_ADMIN`; the member rule permits **both USER and ADMIN**. This design clearly tests the difference between "allowed by rule" and "allowed by role inheritance".

### 1.1. Role Names Differ from Authority Strings

In standard Spring Security configuration:

- `hasRole("ADMIN")` expects the `ROLE_ADMIN` authority.
- `hasAuthority("ROLE_ADMIN")` checks the exact string `ROLE_ADMIN`.
- `hasAuthority("ADMIN")` checks the string `ADMIN`, which is **different** from `ROLE_ADMIN`.
- `@WithMockUser(roles = "ADMIN")` creates the `ROLE_ADMIN` authority.
- `@WithMockUser(authorities = "ROLE_ADMIN")` uses the authority exactly as declared.
- `roles("ROLE_ADMIN")` is not the proper usage for helpers that automatically add the prefix.

If an API uses a JWT Resource Server, the `reports.read` scope typically maps to `SCOPE_reports.read` and does **not** automatically become `ROLE_ADMIN`. The matrix must specify exactly which role/authority is used, rather than just writing a generic "authorized" label.

## 2. Defining Resources and Access Contracts

We choose five endpoints with distinct purposes:

| Policy ID | HTTP Method and URL | Rule | Success Outcome |
| --- | --- | --- | --- |
| `P-PUBLIC` | `GET /api/public/catalog` | `permitAll()` | **200 OK** |
| `P-ME` | `GET /api/me` | `authenticated()` | **200 OK**, returns the caller's name |
| `P-MEMBER` | `GET /api/member/home` | `hasAnyRole("USER", "ADMIN")` | **200 OK** |
| `P-ADMIN-READ` | `GET /api/admin/summary` | `hasRole("ADMIN")` | **200 OK** |
| `P-ADMIN-WRITE` | `POST /api/admin/reports` | `hasRole("ADMIN")` **and valid CSRF** in a CSRF-protected session/browser setup | **201 Created** |

Keep a fallback `anyRequest().denyAll()` rule so that unlisted paths do not accidentally become public resources simply due to a missing matcher.

In the Servlet examples below, the application enables **HTTP Basic** so that the entry point for unauthenticated requests returns 401 instead of a form login redirect. Spring Security still enables **CSRF protection** by default for state-changing requests such as POST. Therefore, the POST row in the matrix **includes a valid CSRF token for every actor**, including anonymous, in order to isolate and measure authentication/authorization results.

Afterward, we include a second matrix testing the **missing CSRF** scenario. Skipping this could cause a 403 caused by CSRF on a POST to be misinterpreted as "the user lacks the required role".

## 3. Standard Authorization Matrix: Actor × Endpoint

Under the defined conditions (HTTP Basic entry point, POST with a valid CSRF token), the matrix is:

| Request | ANONYMOUS | USER | ADMIN |
| --- | --- | --- | --- |
| `GET /api/public/catalog` | **200** ALLOW | **200** ALLOW | **200** ALLOW |
| `GET /api/me` | **401** DENY | **200** ALLOW | **200** ALLOW |
| `GET /api/member/home` | **401** DENY | **200** ALLOW | **200** ALLOW |
| `GET /api/admin/summary` | **401** DENY | **403** DENY | **200** ALLOW |
| `POST /api/admin/reports` + valid CSRF | **401** DENY | **403** DENY | **201** ALLOW |

### 3.1. Why Is an Anonymous POST Expected to Return 401 Instead of 403?

When sending a **valid CSRF token**, the request is not blocked by `CsrfFilter` for a missing token. It proceeds to the authorization rule requiring `ROLE_ADMIN`. Since anonymous is unauthenticated, the example's HTTP Basic entry point returns 401. **Without CSRF**, the request may be blocked early with 403 regardless of the actor. Tests must not use a 403 from missing CSRF as proof that the `hasRole("ADMIN")` rule executed.

### 3.2. Why Are All 15 Cells Necessary?

- The three public cells confirm the endpoint is truly **public** for all actors, without accidentally requiring login.
- The anonymous cells on protected resources detect if a rule was accidentally changed to `permitAll()`.
- The USER cells on admin routes detect if administrative permissions were broadened to `authenticated()` or `hasRole("USER")`.
- The ADMIN cells confirm authorized callers can actually use the API.
- The POST cells with CSRF verify the role without confusing it with a 403 response from the CSRF filter.

A single test verifying "admin can access summary" covers only **1/15 cells**. It is not a reliable proxy for the overall policy.

### 3.3. Supplementing the Matrix with CSRF Protection

For `POST /api/admin/reports` under the default CSRF configuration:

| Principal | CSRF Token | Expected | What It Proves |
| --- | --- | --- | --- |
| ADMIN | Valid | **201** | Correct role and CSRF |
| ADMIN | Missing | **403** | CSRF filter does not exempt admin |
| ADMIN | Invalid | **403** | Invalid token is blocked |
| USER | Valid | **403** | Having a token does not grant admin permission |
| ANONYMOUS | Valid | **401** | Having a token does not establish authentication |
| ANONYMOUS | Missing | **403** | CSRF may block before authentication |

These status codes are **expectations for the fixture being built**. For form login, OAuth2 Login, Bearer-only stateless APIs, or custom CSRF policies, results may differ. Do not copy an HTTP status matrix verbatim to another application without inspecting its entry point and security chains.

## 4. Turning the Matrix into a Testing Architecture

A matrix should span three testing layers rather than relying on one helper to substitute for everything:

```mermaid
flowchart TB
    P["Define policy: actor × HTTP request × conditions"]
    P --> M["Policy matrix: ALLOW / DENY"]
    M --> A["Authorization tests: MockMvc / WebTestClient + mock principal"]
    M --> B["Authentication tests: real Basic / JWT / OAuth2 credentials"]
    M --> C["Live HTTP tests: headers, cookies, and server boundary"]
    A --> V["Verify rules and authorities"]
    B --> V
    C --> V
    V --> R["CI regression: matrix continues to hold"]
```

**Layer 1 — Authorization matrix:** uses `@WithMockUser`, `with(user(...))`, or `mockUser()`. Fast, deterministic, and intentionally skips password verification.

**Layer 2 — Authentication boundary:** sends real HTTP Basic credentials or a Bearer JWT into the filter chain to ensure real users are resolved into the right authorities; invalid credentials must be rejected. This is distinct from injecting a test principal.

**Layer 3 — Live HTTP boundary:** starts a server on a random port and sends headers/cookies over TCP to a real server. Only a few representative journeys are needed if the bulk of the matrix is covered by Layer 1.

Within the `SPRING_SECURITY_TESTING` module, both Servlet MockMvc and Reactive WebTestClient can express these policies; choose the appropriate tool based on the application type.

## 5. Configuring the Spring MVC/Servlet Application for the Exercise

The code snippets in sections 5–9 form **one sample application** based on Java 17+, Spring Boot 3.x, and Spring Security 6.x. When using other versions, verify the corresponding packages/imports and migration guides; in particular, major Spring Boot releases may change test auto-configuration packages.

### 5.1. Gradle Dependencies

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Prefer dependency management provided by Spring Boot rather than pinning a `spring-security-test` version incompatible with the Security runtime. When a project uses Maven, select the equivalent starters from the same release train.

### 5.2. SecurityFilterChain Matching the Table

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MatrixSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    HttpMethod.GET, "/api/public/catalog"
                ).permitAll()
                .requestMatchers(
                    HttpMethod.GET, "/api/me"
                ).authenticated()
                .requestMatchers(
                    HttpMethod.GET, "/api/member/home"
                ).hasAnyRole("USER", "ADMIN")
                .requestMatchers(
                    HttpMethod.GET, "/api/admin/summary"
                ).hasRole("ADMIN")
                .requestMatchers(
                    HttpMethod.POST, "/api/admin/reports"
                ).hasRole("ADMIN")
                .anyRequest().denyAll()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .build();
    }
}
```

**Key points to understand:**

- Matchers are evaluated in declaration order; each URL/method must align with its corresponding policy.
- `GET /api/public/catalog` is public, but **POST on the same path is not automatically public** because the matcher is restricted by HTTP method.
- `hasRole("ADMIN")` requires the `ROLE_ADMIN` authority by default convention.
- `hasAnyRole("USER","ADMIN")` explicitly expresses that both groups can enter the member area.
- `anyRequest().denyAll()` prevents newly added paths from being accidentally exposed.
- `httpBasic()` establishes an API entry point; disabling form login gives the anonymous GET tests in this example a consistent 401 outcome.
- `csrf()` still protects POST. Granting the admin role **is not** a reason to exempt CSRF.

If the application has multiple `SecurityFilterChain` beans, URLs may be handled by a different chain; inspect `securityMatcher(...)` and chain ordering rather than checking only one bean.

### 5.3. Configuring Real Users for Basic Tests

To distinguish between a "mock principal" and "actively verified credentials", create two fixture users:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;

@Configuration
class MatrixTestUsersConfig {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(
            PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("linh")
                .password(encoder.encode("reader-only"))
                .roles("USER")
                .build(),
            User.withUsername("root")
                .password(encoder.encode("admin-only"))
                .roles("ADMIN")
                .build()
        );
    }
}
```

This configuration uses **example accounts and passwords only**. Never place production passwords or API credentials in test sources. With a real user store, role mapping may live in `UserDetailsService` or an IdP claims converter: in-memory tests only simulate authorities, whereas authentication tests must verify the real mapping.

Here root **does not have `ROLE_USER`**. Root can still access `/api/member/home` because the rule intentionally uses `hasAnyRole("USER", "ADMIN")`. This eliminates the assumption that "admin naturally inherits the user role".

### 5.4. Controller with Clear Output

```java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MatrixApiController {

    @GetMapping("/api/public/catalog")
    Map<String, String> publicCatalog() {
        return Map.of("visibility", "public");
    }

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("username", authentication.getName());
    }

    @GetMapping("/api/member/home")
    String memberHome() {
        return "member-home";
    }

    @GetMapping("/api/admin/summary")
    String adminSummary() {
        return "admin-summary";
    }

    @PostMapping("/api/admin/reports")
    ResponseEntity<String> createReport() {
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body("report-created");
    }
}
```

The controller does not manually check `if (username.equals("root"))`; access control belongs to Spring Security. The `/api/me` output confirms the handler receives the expected principal name, though production APIs should not expose full authorities, passwords, session IDs, or Bearer tokens.

## 6. Turning 15 Cells into a Table-Driven Test with MockMvc

A scalable testing approach uses JUnit 5 `@ParameterizedTest`, where each row represents **actor, HTTP method, path, expected status**.

The test uses `with(user(...))` from `spring-security-test` to explicitly supply a mock principal, separating **authorization** verification from Basic password verification.

### 6.1. Test Class Covering All Three Actor Types

```java
import java.util.stream.Stream;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Tag("web")
@Tag("authz")
class AuthorizationMatrixMvcTest {

    @Autowired
    MockMvc mvc;

    enum Actor { ANONYMOUS, USER, ADMIN }
    enum Verb { GET, POST }

    record Case(
        String policy,
        Actor actor,
        Verb verb,
        String path,
        int expectedStatus
    ) {}

    static Stream<Arguments> permissionMatrix() {
        return Stream.of(
            // GET public: all three groups are allowed.
            new Case("P-PUBLIC", Actor.ANONYMOUS,
                Verb.GET, "/api/public/catalog", 200),
            new Case("P-PUBLIC", Actor.USER,
                Verb.GET, "/api/public/catalog", 200),
            new Case("P-PUBLIC", Actor.ADMIN,
                Verb.GET, "/api/public/catalog", 200),

            // GET me: authentication required.
            new Case("P-ME", Actor.ANONYMOUS,
                Verb.GET, "/api/me", 401),
            new Case("P-ME", Actor.USER,
                Verb.GET, "/api/me", 200),
            new Case("P-ME", Actor.ADMIN,
                Verb.GET, "/api/me", 200),

            // GET member: USER or ADMIN.
            new Case("P-MEMBER", Actor.ANONYMOUS,
                Verb.GET, "/api/member/home", 401),
            new Case("P-MEMBER", Actor.USER,
                Verb.GET, "/api/member/home", 200),
            new Case("P-MEMBER", Actor.ADMIN,
                Verb.GET, "/api/member/home", 200),

            // GET admin: ADMIN only.
            new Case("P-ADMIN-READ", Actor.ANONYMOUS,
                Verb.GET, "/api/admin/summary", 401),
            new Case("P-ADMIN-READ", Actor.USER,
                Verb.GET, "/api/admin/summary", 403),
            new Case("P-ADMIN-READ", Actor.ADMIN,
                Verb.GET, "/api/admin/summary", 200),

            // POST admin: all these rows include valid CSRF.
            new Case("P-ADMIN-WRITE", Actor.ANONYMOUS,
                Verb.POST, "/api/admin/reports", 401),
            new Case("P-ADMIN-WRITE", Actor.USER,
                Verb.POST, "/api/admin/reports", 403),
            new Case("P-ADMIN-WRITE", Actor.ADMIN,
                Verb.POST, "/api/admin/reports", 201)
        ).map(c -> Arguments.of(c));
    }

    @ParameterizedTest(name = "{index}: {0}")
    @MethodSource("permissionMatrix")
    void eachMatrixCellMustMatchSecurityPolicy(Case c)
            throws Exception {
        MockHttpServletRequestBuilder request =
            c.verb() == Verb.POST
                ? post(c.path()).with(csrf())
                : get(c.path());

        if (c.actor() == Actor.USER) {
            request.with(user("linh").roles("USER"));
        } else if (c.actor() == Actor.ADMIN) {
            request.with(user("root").roles("ADMIN"));
        }

        mvc.perform(request.accept(MediaType.APPLICATION_JSON))
            .andExpect(status().is(c.expectedStatus()));
    }
}
```

The important parts of the test structure are `MockMvc`, `MockHttpServletRequestBuilder`, and the JUnit Jupiter parameterized test.

**Notable characteristics:**

- No principal is created for `Actor.ANONYMOUS`, allowing Spring Security to handle the unauthenticated request.
- `ROLE_USER` or `ROLE_ADMIN` is attached only when the scenario requires it; avoid placing `@WithMockUser(roles="ADMIN")` at the **class level** because it would corrupt the anonymous cells.
- For POST, the test always sends a valid `csrf()` so that any 403 comes from **authorization** rather than merely a missing CSRF token.
- Uses `.andExpect(status().is(...))` per case; the failure message of the parameterized test includes the actor, path, and policy.
- Does not use `@AutoConfigureMockMvc(addFilters = false)`; the test must retain the real Spring Security filter chain.
- Does not reuse sessions or authentication across cases. Each `mvc.perform(...)` uses a freshly constructed request.

**Limitation:** `with(user(...))` pre-populates authentication. These cases do not prove that the passwords `"reader-only"` or `"admin-only"` were checked by `AuthenticationManager`. They prove the **authorization matrix** when the principal already holds the right authorities.

### 6.2. Without Using ParameterizedTest

You can start with a simpler class using method-level `@WithMockUser`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "linh", roles = "USER")
void regularUserCannotReadAdminSummary() throws Exception {
    mvc.perform(get("/api/admin/summary"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "root", roles = "ADMIN")
void adminCanReadAdminSummary() throws Exception {
    mvc.perform(get("/api/admin/summary"))
        .andExpect(status().isOk());
}
```

These methods belong in a test class configured with `MockMvc` and the context shown earlier. `@WithMockUser` is convenient for a few individual cases, but for large matrices, separating data from code reduces copy/paste and makes coverage easier to audit.

There is no need to combine `@WithMockUser` with `with(user(...))` in the same scenario unless intentional; two ways of setting up identity can make tests harder to follow.

## 7. Asserting Response Content, Not Just HTTP Status

A 200 status can occur if another endpoint matched or if the filter chain was bypassed. For key cases, assert the payload returned by the controller as well.

```java
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;

@Test
void regularUserReadsTheirOwnIdentity() throws Exception {
    mvc.perform(get("/api/me")
            .with(user("linh").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("linh"));
}

@Test
void adminReadsTheirOwnIdentity() throws Exception {
    mvc.perform(get("/api/me")
            .with(user("root").roles("ADMIN")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("root"));
}

@Test
void authorizedAdminCreatesReport() throws Exception {
    mvc.perform(post("/api/admin/reports")
            .with(user("root").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isCreated())
        .andExpect(content().string("report-created"));
}
```

In systems with a real database, also assert side effects: was the report created under the **right tenant/owner**, and was no data written when a request was denied? A 201 alone does not prove domain data validity.

### 7.1. Verifying Public Resources Are Truly Public

```java
@Test
void publicCatalogIsAvailableWithoutCredentials() throws Exception {
    mvc.perform(get("/api/public/catalog"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.visibility").value("public"));
}
```

If all tests send `with(user())`, you might miss a public endpoint accidentally locked behind `authenticated()`. Keep at least one passing anonymous test for each important group of public resources.

### 7.2. Verifying Unlisted Routes Do Not Become Public

With `anyRequest().denyAll()`, a request to an unlisted URL cannot pass authorization. However, the **exact HTTP status** depends on authentication state and the entry point; for anonymous it may be 401, whereas for an authenticated principal it is typically 403.

```java
@Test
void unknownApiIsDeniedForAuthenticatedUser()
        throws Exception {
    mvc.perform(get("/api/not-listed")
            .with(user("linh").roles("USER")))
        .andExpect(status().isForbidden());
}
```

When modifying matchers, this case helps prevent an `anyRequest().permitAll()` from accidentally widening the API surface. If the application intentionally returns 404 for nonexistent URLs, design an appropriate contract and distinguish HTTP routing from authorization.

## 8. CSRF Is a Separate Testing Dimension, Not a New Role

In Spring Security Servlet with default CSRF enabled, POST/PUT/PATCH/DELETE requests are generally protected. Holding the ADMIN role **does not** automatically exempt a caller from CSRF.

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

@Test
void adminPostWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/admin/reports")
            .with(user("root").roles("ADMIN")))
        .andExpect(status().isForbidden());
}

@Test
void adminPostWithInvalidCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/admin/reports")
            .with(user("root").roles("ADMIN"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void csrfTokenDoesNotGrantUserAdminPermission()
        throws Exception {
    mvc.perform(post("/api/admin/reports")
            .with(user("linh").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

All three scenarios return 403, yet for **different reasons**:

- Admin missing token: blocked by CSRF.
- Admin sending invalid token: blocked by CSRF.
- USER sending valid token: passes CSRF, then denied by `hasRole("ADMIN")` authorization.

Do not claim a 403 on a POST proves the role rule is working if the request lacks CSRF. Conversely, do not disable CSRF application-wide just to make USER tests "easier to read"; add a valid token to cases meant to measure **role alone**.

**For stateless APIs that only accept Bearer tokens from the Authorization header**, the CSRF policy may differ. If CSRF is disabled based on a reviewed threat model, update the matrix condition accordingly and include appropriate protective tests. Do not treat this example as a blanket rule for enabling or disabling CSRF across all systems.

## 9. Verifying Real Role Mapping with HTTP Basic

Cases using `with(user())` fabricate a test principal. If the user store is misconfigured — for example, the root account in `UserDetailsService` lacks `ROLE_ADMIN` — the matrix could still pass.

Therefore, we need an **authentication integration** group that sends credentials via HTTP Basic through the real filter and provider.

### 9.1. Testing Valid/Invalid Passwords for USER

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class BasicCredentialBoundaryMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void correctUserCredentialsProduceUserIdentity()
            throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("linh", "reader-only")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.username").value("linh"));
    }

    @Test
    void wrongPasswordIsRejected() throws Exception {
        mvc.perform(get("/api/me")
                .with(httpBasic("linh", "wrong")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void realAdminCredentialsPassAdminPolicy()
            throws Exception {
        mvc.perform(get("/api/admin/summary")
                .with(httpBasic("root", "admin-only")))
            .andExpect(status().isOk());
    }

    @Test
    void realUserCredentialsStillFailAdminPolicy()
            throws Exception {
        mvc.perform(get("/api/admin/summary")
                .with(httpBasic("linh", "reader-only")))
            .andExpect(status().isForbidden());
    }
}
```

How this differs from `with(user(...))`:

- `httpBasic("linh", "reader-only")` constructs the **HTTP Authorization header** of the MockMvc request.
- `BasicAuthenticationFilter` (or equivalent configuration) and `AuthenticationManager`/`UserDetailsService`/`PasswordEncoder` must verify the credentials.
- Authorities come from the fixture user store, **not** injected by a test post-processor.
- Authentication with a wrong password must be rejected.

However, `MockMvc` still runs inside the JVM and **does not open a TCP socket**. When you need to test headers traversing proxies or cookies/networking, use a live HTTP test.

### 9.2. Do Not Use @WithMockUser in Credential-Boundary Tests

Example that has **no value in proving password verification**:

```java
@WithMockUser(roles = "ADMIN")
@Test
void notARealPasswordTest() throws Exception {
    mvc.perform(get("/api/admin/summary"))
        .andExpect(status().isOk());
}
```

The 200 result is meaningful only for authorization with a pre-constructed principal. Password tests require a request carrying real credentials without pre-installing a trusted authentication.

## 10. Verifying the Matrix Over a Live HTTP Server

When an acceptance criterion requires "a client sends headers to the server and the server enforces the policy", you can run Spring Boot on a random port with `WebTestClient.bindToServer()`.

Add `WebTestClient` to the MVC application's test classpath using a compatible managed dependency; a common option in Boot 3.x is:

```groovy
testImplementation 'org.springframework.boot:spring-boot-starter-webflux'
```

Adding this starter for **tests** does not mean switching the Servlet application to Reactive. Always confirm the actual application type, especially in projects with multiple starters.

### 10.1. Live HTTP Smoke Tests

```java
import java.time.Duration;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class LiveAuthorizationMatrixTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void configureClient() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .responseTimeout(Duration.ofSeconds(5))
            .build();
    }

    @Test
    void anonymousCanReadPublicCatalogOverHttp() {
        client.get()
            .uri("/api/public/catalog")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.visibility").isEqualTo("public");
    }

    @Test
    void basicUserCannotReadAdminSummaryOverHttp() {
        client.get()
            .uri("/api/admin/summary")
            .headers(h -> h.setBasicAuth("linh", "reader-only"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void basicAdminCanReadAdminSummaryOverHttp() {
        client.get()
            .uri("/api/admin/summary")
            .headers(h -> h.setBasicAuth("root", "admin-only"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("admin-summary");
    }

    @Test
    void missingCredentialsAreUnauthorizedOverHttp() {
        client.get()
            .uri("/api/admin/summary")
            .accept(MediaType.APPLICATION_JSON)
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

This tests **real URLs, HTTP headers, server ports, and the filter chain**, though it still excludes reverse proxies, TLS termination, API gateways, or browsers. If those components are part of the boundary under test, the base URL must go through them.

For a POST with CSRF in a live HTTP session, the test must retrieve a valid token from the server and send it along with the matching cookie/session. You cannot use MockMvc's `with(csrf())` as a "CSRF header" transmitted over the network.

## 11. WebFlux: Applying the Same Matrix with WebTestClient

If the application is built with WebFlux, **the permission table does not change simply because the framework is Reactive**; what changes are the security pipeline and the testing tools.

### 11.1. Corresponding Reactive SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveMatrixSecurityConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(
                    HttpMethod.GET, "/api/public/catalog"
                ).permitAll()
                .pathMatchers(
                    HttpMethod.GET, "/api/me"
                ).authenticated()
                .pathMatchers(
                    HttpMethod.GET, "/api/member/home"
                ).hasAnyRole("USER", "ADMIN")
                .pathMatchers(
                    HttpMethod.GET, "/api/admin/summary"
                ).hasRole("ADMIN")
                .pathMatchers(
                    HttpMethod.POST, "/api/admin/reports"
                ).hasRole("ADMIN")
                .anyExchange().denyAll()
            )
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .build();
    }
}
```

In a **pure Reactive** project, use `spring-boot-starter-webflux` and `spring-boot-starter-security`; do not copy a Servlet `SecurityFilterChain` into it. Equivalent endpoints must exist to verify the proper status, response, and principal.

### 11.2. WebTestClient with mockUser()

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class ReactiveMatrixWebTest {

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
    void anonymousMayReadPublicApi() {
        client.get()
            .uri("/api/public/catalog")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void regularUserCannotReadAdminApi() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get()
            .uri("/api/admin/summary")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminMayReadAdminApi() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
            .get()
            .uri("/api/admin/summary")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void adminNeedsCsrfForPost() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
            .post()
            .uri("/api/admin/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminWithCsrfMayCreateReport() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
            .mutateWith(csrf())
            .post()
            .uri("/api/admin/reports")
            .exchange()
            .expectStatus().isCreated();
    }
}
```

The WebFlux helpers are designed for **mock-server WebTestClient**, where Spring Security Test can populate authentication in the request's Reactive security context. They do not "send a mock principal over the network" to another application. With live `bindToServer()`, you must send Basic/Bearer credentials or session cookies over HTTP.

Note that `Reactor Context` differs from Servlet's ThreadLocal-based `SecurityContextHolder`. When diagnosing a 403 in a WebFlux test, distinguish between a missing authority and missing authentication in the subscriber context.

## 12. JWT/OAuth2/OIDC: Do Not Substitute Scopes for Roles Without Design

A system may receive identity from multiple mechanisms:

- HTTP Basic from `UserDetailsService`.
- Session after form login or OAuth2 Login.
- JWT Bearer from a Resource Server.
- OIDC user after login.
- Opaque access token via introspection.

**An authorization matrix is a shared policy specification**, but each authentication mechanism must intentionally map principals/authorities into the application's common permission vocabulary.

For example, a JWT token with `scope=reports.read` typically produces `SCOPE_reports.read`, not `ROLE_ADMIN`. If the admin policy uses `hasRole("ADMIN")`, a token carrying only that scope is insufficient. Do not change the rule to `permitAll()` or grant admin roles to every Bearer token just to make tests pass.

### 12.1. Mock JWT Only for Testing Authorization

Servlet Resource Server example **within a separate test configuration with matching endpoints/policies**:

```java
mvc.perform(get("/api/admin/summary")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("ROLE_ADMIN"))))
    .andExpect(status().isOk());

mvc.perform(get("/api/admin/summary")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isForbidden());
```

Here `jwt()` creates a mock principal/JWT authentication without verifying signature, `iss`, `aud`, or `exp`. These cases are useful for verifying the **ADMIN rule**, but they are not integration tests of the JWT decoder. To verify a real token, send `Authorization: Bearer <signedToken>` with a JWT signed by a test key and validated by real decoders/validators.

### 12.2. OAuth2/OIDC Login and Authorized Clients

The `oauth2Login()`, `oidcLogin()`, and Reactive variants supply an OAuth2/OIDC principal to test authorization with mapped authorities. They **do not** run redirects, verify `state`, execute Authorization Code + PKCE, perform token exchange, or validate ID tokens.

For an authorization matrix based on OIDC logins, there are two test groups:

1. **Mapping/authorization:** mock authenticated OIDC principal with/without `ROLE_ADMIN`; verify 200/403.
2. **Protocol integration:** use a test IdP or local stub to prove callbacks/claims are verified by the application and mapped to the right authorities, then access protected resources.

Do not treat `OAuth2AuthorizedClient` — the object carrying an access token for downstream calls — as automatic proof that the current browser request holds `ROLE_ADMIN`.

## 13. Roles/Authorities Do Not Replace Resource Ownership Rules

A USER/ADMIN/ANONYMOUS matrix is a **starting point**, not sufficient for every product policy. For example, two users both hold `ROLE_USER`, yet Linh must not read Nam's private invoices.

If the API expands to:

```http
GET /api/users/{userId}/invoices/{invoiceId}
```

then an **ownership** axis must be added:

| Actor | Own Resource | Someone Else's Resource |
| --- | --- | --- |
| ANONYMOUS | Not allowed | Not allowed |
| USER | Allowed if domain policy permits | Not allowed, unless explicitly shared |
| ADMIN | According to approved admin privileges | According to audit/privacy policy, not unconditionally everything |

A test checking only `hasRole("USER")` can miss **IDOR/BOLA** when a user changes `userId` or `invoiceId` in the URL. When the API holds multi-tenant data, add a tenant isolation axis; when domain states apply, add an ownership/state axis. Do not bypass these by letting every admin read all private data by default.

## 14. Ensuring Tests Actually Traverse Security Filters

A common cause of "false greens" is a test setup that bypasses the very mechanism it needs to verify.

### 14.1. Mistake: Using MockMvc Without Security

```java
@AutoConfigureMockMvc(addFilters = false)
```

With this setting, controller tests can return 200 even when the application's security rules do not run. Do not use it to conclude the matrix is protected.

When building `MockMvc` manually with `MockMvcBuilders.webAppContextSetup(...)`, integrate Spring Security:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Here `springSecurity()` is `SecurityMockMvcConfigurers.springSecurity()`. When using `@SpringBootTest + @AutoConfigureMockMvc` with filters enabled, Spring Boot typically integrates the filter chain automatically.

### 14.2. Do Not Rely Only on Status 200

If a route is changed to `permitAll()`, the ADMIN 200 cell still passes. The USER 403 and ANONYMOUS 401 cells must fail to alert on the regression.

If a route is changed to `authenticated()`, both ADMIN and USER may receive 200; the USER cell on the admin route will catch the relaxed policy.

If a route is changed to `denyAll()`, both USER and ADMIN are blocked; the positive cells will catch the overly strict policy.

A matrix with both allow and deny cases catches regressions in both directions: **unintended privilege expansion** and **accidentally locking out authorized callers**.

### 14.3. Diagnosing 401, 403, 302

| Result | Common Cause | Check First |
| --- | --- | --- |
| **401** | Missing credentials or authentication failed at API entry point | Headers, provider/decoder, authentication |
| **403** | Authenticated but lacking permission, or rejected by CSRF | Authorities, URL/method rules, CSRF |
| **302/303** | Login redirect or success/failure handler | `Location` header, session/login configuration |
| **Unexpected 200/201** | Overly broad rule, wrong principal injected, filters disabled | Matchers, chains, test fixtures |

Do not change an expected 401 to 403 "to make the test pass" if the root cause is CSRF blocking before authorization. Likewise, do not change `hasRole("ADMIN")` to `hasAuthority("ADMIN")` merely because a test helper created the wrong authority string.

## 15. Making the Matrix Maintainable in CI

An authorization matrix should not be a static table forgotten after initial test creation. Whenever a new endpoint or role is added, update:

1. **Policy ID:** Resource, method, role/authority, CSRF, ownership, login mechanism.
2. **Allow cases:** Who is allowed access?
3. **Deny cases:** Anonymous, insufficient privileges, wrong credentials/token, and non-owned resources.
4. **Test boundary:** MockMvc/WebTestClient mock principal, real provider, live HTTP, OAuth2/IdP stub.
5. **CI gate:** Which suite runs on every pull request? Which suite requires external environments?

Example test class organization:

```text
src/test/java/com/example/security/
  matrix/
    AuthorizationMatrixMvcTest.java
    CsrfAdminWriteMvcTest.java
  authentication/
    BasicCredentialBoundaryMvcTest.java
    JwtBearerValidationTest.java
  http/
    LiveAuthorizationMatrixTest.java
  reactive/
    ReactiveMatrixWebTest.java
```

If a project uses Servlet only, adding Reactive tests is not required. The classes above illustrate **purposeful layering**, not a requirement to run every layer simultaneously in a single module.

### 15.1. JUnit Tags and PR Gates

```java
@Tag("web")
@Tag("authz")
class AuthorizationMatrixMvcTest { /* ... */ }

@Tag("http")
@Tag("authn")
class LiveAuthorizationMatrixTest { /* ... */ }
```

Gradle tasks can be configured to run unit/web tests on every PR and live HTTP/protocol tests according to the team's CI policy. If using `includeTags`, ensure tests without a tier tag are not **silently excluded from discovery**.

The matrix must be reviewed whenever changing `SecurityFilterChain`, `SecurityWebFilterChain`, `@PreAuthorize`, JWT/OIDC claim mappers, or browser session behavior.

### 15.2. Do Not Rely on Test Ordering or Shared State

Each scenario should construct its own required request/credentials/session, avoiding reliance on a previous test having logged in. With live HTTP integration, database/session store mutations may occur on another server thread; `@Transactional` on a test method does not automatically roll back live server side effects. Use isolated test data and controlled cleanup.

If parallel test execution is enabled, do not use a mutable singleton holding a "current user" or a shared cookie/session across actors. The matrix loses its value if a USER case accidentally inherits ADMIN authentication.

## 16. Integrated Hands-On Exercise

Start with an application having the five endpoints and the 15-cell table from section 3. Execute in order:

1. **Specification:** Document the three actors `ANONYMOUS`, `USER`, `ADMIN`; the five URL/methods; rules `permitAll`, `authenticated`, `hasAnyRole`, `hasRole`; and the CSRF condition for POST.
2. **Configuration:** Write `SecurityFilterChain` with explicit matchers and `anyRequest().denyAll()`. Keep HTTP Basic so unauthenticated tests return 401 and keep CSRF enabled for POST.
3. **MockMvc Matrix:** Use `@ParameterizedTest` or one test method per cell. For USER/ADMIN, create mock principals with exact roles. For POST, send valid CSRF to isolate role checks; verify all 15 expected statuses.
4. **Dedicated CSRF:** Test admin POST without CSRF, with an invalid token, and USER with a valid token. Explain why all three may receive 403 for different reasons.
5. **Real Authentication:** Send `httpBasic("linh","reader-only")` and `httpBasic("root","admin-only")`; verify identities and role mapping. Test a wrong password; do not use `@WithMockUser` for this case.
6. **Live HTTP:** Start on a random port and use `WebTestClient.bindToServer()`; confirm anonymous still reaches public, USER cannot reach admin, and ADMIN can reach admin.
7. **Negative Regression:** Temporarily change the `/api/admin/summary` rule to `permitAll()` on a practice branch. Re-run the matrix, observe the USER/ANONYMOUS cells fail, then **revert the configuration**.
8. **Extension:** If the API uses JWT, OIDC, or WebFlux, keep the **policy** matrix while swapping how authentication is supplied to match the right boundary; add decoder/callback/authority-mapping tests where needed.
9. **CI:** Put authorization matrix and CSRF tests into the PR gate. Ensure failed test reports display actor, URL, HTTP method, and policy ID clearly.

### Self-Assessment Questions

- Why does the matrix have 15 cells instead of only testing "admin can access"?
- Why might an admin POST without CSRF receive 403 even when holding `ROLE_ADMIN`?
- Why does `@WithMockUser(roles="ADMIN")` not verify the admin's password?
- Why can root access `/api/member/home` despite not having `ROLE_USER`?
- Does a JWT with `SCOPE_reports.read` automatically pass `hasRole("ADMIN")`?
- Why can some 200 tests still pass after disabling security filters, while the negative test suite must fail?
- When resources belong to individual users/tenants, what additional axis is needed beyond the three actors?

**Completion criteria:** Learners have built an **executable authorization matrix** covering three principal groups, five resources, and allow/deny cases; properly distinguished 401 (unauthenticated), 403 (insufficient permissions or blocked by CSRF), and 200/201; proven the rules via `MockMvc`/`WebTestClient`; and verified at least one real credential boundary. Most importantly, if someone accidentally exposes an admin resource to USER or ANONYMOUS, **the test suite must fail** — that is the proof that the matrix is protecting the policy.
