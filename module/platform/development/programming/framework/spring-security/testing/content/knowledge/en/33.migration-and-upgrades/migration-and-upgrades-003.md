# Switching the javax Namespace to jakarta by Application Generation

A common error during a Spring Security upgrade does not lie in `hasRole()` rules or `@WithMockUser`, but in **the Servlet types used by the application and test libraries**. For example, a custom filter written with `javax.servlet.http.HttpServletRequest` for Spring Boot 2.x cannot simply be dropped unchanged into a Spring Boot 3.x application using `jakarta.servlet.http.HttpServletRequest`. Even though both class names share the same suffix, they belong to **two different namespaces and Java types**.

This lesson belongs to the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module. The goal is to help learners verify authentication, authorization, and HTTP protection using `spring-security-test` in both Servlet and Reactive applications, especially when upgrades alter dependencies, filter chains, APIs, and annotations. The content focuses on: **which application generation uses `javax`, when to switch to `jakarta`, and which tests ensure security policies continue to hold?**

## 1. Why are there two namespaces?

Java EE specifications historically used `javax.*` packages. As Jakarta EE evolved newer API generations, many Java EE namespaces were renamed to `jakarta.*`. Spring Framework 6 and Spring Boot 3 adopted compatible Jakarta EE APIs, so Servlet applications require `jakarta.servlet.*`, `jakarta.validation.*`, `jakarta.persistence.*`, and related Jakarta namespaces.

Important distinctions:

- **Not every `javax.*` package changes.** `javax.crypto`, `javax.net.ssl`, `javax.security.auth`, `javax.xml.parsers`, and `javax.sql` belong to Java SE and remain unchanged in modern Java applications.
- **Spring Security Test** packages such as `org.springframework.security.test.context.support.WithMockUser` **do not change to** `jakarta.security.test.*`. Helpers such as `user()`, `jwt()`, `csrf()`, and `oauth2Login()` also stay in Spring Security Test packages.
- Changing imports does not solve every upgrade issue by itself: `SecurityFilterChain` configuration, HTTP matchers, method security, library versions, and mock request construction also require verification.
- A single project can legitimately contain both Java SE `javax.*` packages and Jakarta EE `jakarta.*` packages at the same time; **do not run a repository-wide search-and-replace**.

Mental model:

```mermaid
flowchart TD
    A["Choose application generation"] --> B{"Spring Boot / Spring Framework"}
    B -->|"Boot 2.x / Framework 5.x"| C["Servlet and EE APIs in javax.*"]
    B -->|"Boot 3.x / Framework 6.x"| D["Servlet and EE APIs in jakarta.*"]
    C --> E["Spring Security 5.x + matching spring-security-test"]
    D --> F["Spring Security 6.x + matching spring-security-test"]
    E --> G["MockMvc + filter chain + test security contract"]
    F --> G
    A --> H["Java SE javax.crypto / javax.net / javax.security.auth"]
    H --> I["Keep unchanged per Java SE API"]
```

## 2. Generational decision table

| Typical application stack | Servlet / Validation / JPA namespace | Spring Security Test | Relevant minimum Java | Notes |
| --- | --- | --- | --- | --- |
| Spring Boot 2.7, Spring Framework 5.3, Spring Security 5.x | `javax.servlet`, `javax.validation`, `javax.persistence` | Compatible `spring-security-test` from the Spring Security 5.x line | Boot 2.7 can run on Java 8+ within supported ranges | Suits codebases **not yet upgraded to Spring Framework 6** |
| Spring Boot 3.x, Spring Framework 6.x, Spring Security 6.x | `jakarta.servlet`, `jakarta.validation`, `jakarta.persistence` | Compatible `spring-security-test` from the Spring Security 6.x line | **Java 17 or higher** | Requires Jakarta-capable Servlet container and dependencies |
| Newer Jakarta-based Spring Boot/Spring Security generations | Continue using Jakarta EE APIs via managed dependencies | Choose the version managed by BOM/Boot and read the target version's migration guide | Per documentation of the active version | Do not assume all APIs stay unchanged across major releases |

**How to choose:** check the Spring Boot, Spring Framework, Spring Security, and starter versions used by **your actual application**, then pick imports for that generation. Do not pick imports because an online snippet looks "newer." If a project is on Boot 2.7 and has not upgraded its runtime, changing `javax.servlet` to `jakarta.servlet` alone is usually **the wrong direction**.

When upgrading Spring Boot 2.7 to 3.x, do not try to keep a filter library compiled against `javax` Servlet and add `javax.servlet-api` alongside `jakarta.servlet-api` to "silence errors": having both on the classpath does not make them the same interface.

### Spring Security 5.8 is a stepping stone, not Jakarta Servlet

In upgrade plans, Spring Security 5.8 is often used as a **preparatory step** for API/configuration changes before moving to Spring Security 6. However, the 5.x line still sits on Spring Framework 5/`javax.servlet`. Do not assume "we upgraded Security to 5.8" means Servlet code can already import `jakarta.servlet.Filter`.

## 3. Which imports change and which must stay

The table below lists common conversions when **upgrading an entire Servlet application from Boot 2/Security 5 to Boot 3/Security 6**:

| Before upgrade | After upgrade | Context |
| --- | --- | --- |
| `javax.servlet.Filter` | `jakarta.servlet.Filter` | Custom Servlet filter |
| `javax.servlet.FilterChain` | `jakarta.servlet.FilterChain` | `doFilter` method |
| `javax.servlet.ServletException` | `jakarta.servlet.ServletException` | Filter method signature |
| `javax.servlet.http.HttpServletRequest` | `jakarta.servlet.http.HttpServletRequest` | Request in filter/controller |
| `javax.servlet.http.HttpServletResponse` | `jakarta.servlet.http.HttpServletResponse` | Response in filter/controller |
| `javax.servlet.http.Cookie` | `jakarta.servlet.http.Cookie` | Servlet cookie |
| `javax.validation.Valid` | `jakarta.validation.Valid` | Bean Validation |
| `javax.validation.constraints.NotBlank` | `jakarta.validation.constraints.NotBlank` | Validation annotation |
| `javax.persistence.Entity` | `jakarta.persistence.Entity` | Modern JPA/Hibernate |
| `javax.annotation.PostConstruct` | `jakarta.annotation.PostConstruct` | Lifecycle annotation |
| `javax.annotation.security.RolesAllowed` | `jakarta.annotation.security.RolesAllowed` | JSR-250 method security |
| `javax.transaction.Transactional` | `jakarta.transaction.Transactional` | Jakarta Transactions (if used) |

For Spring transactional services, `org.springframework.transaction.annotation.Transactional` is usually preferred, as that API stays in a Spring package and supports `propagation`, `isolation`, and `readOnly`. Do not change that Spring import to `jakarta.transaction.Transactional` merely because you see the word "transaction."

Imports that **do not** change:

```java
// Java SE: remains javax, do not mechanically convert to jakarta.
import javax.crypto.Cipher;
import javax.net.ssl.SSLContext;
import javax.security.auth.Subject;
import javax.security.auth.x500.X500Principal;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.sql.DataSource;

// Spring Security / Spring Test: package names remain under org.springframework...
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
```

If an IDE suggests changing `javax.security.auth.Subject` to `jakarta.security.auth.Subject`, double-check: that is not a valid rename for Java SE. **Migrate only the Java EE/Jakarta EE APIs used by the target application stack.**

## 4. Custom Servlet filter before and after upgrade

Suppose an application has a filter validating an auxiliary header `X-Request-Marker` before reaching controllers. This header **grants no identity**; it serves purely as an example showing how to migrate Servlet signatures properly. Authentication and authorization remain the responsibility of `SecurityFilterChain`.

### On Spring Boot 2.x / Spring Security 5.x

```java
import java.io.IOException;
import javax.servlet.FilterChain;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

import org.springframework.web.filter.OncePerRequestFilter;

public class RequestMarkerFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String marker = request.getHeader("X-Request-Marker");
        if (marker != null && !marker.matches("[A-Za-z0-9-]{1,32}")) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }

        chain.doFilter(request, response);
    }
}
```

### On Spring Boot 3.x / Spring Security 6.x

The logic and `OncePerRequestFilter` package stay the same, but **every Servlet type in the method signature** must be `jakarta`:

```java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.web.filter.OncePerRequestFilter;

public class RequestMarkerFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String marker = request.getHeader("X-Request-Marker");
        if (marker != null && !marker.matches("[A-Za-z0-9-]{1,32}")) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }

        chain.doFilter(request, response);
    }
}
```

Key verification point: on Spring Framework 6, `OncePerRequestFilter.doFilterInternal` accepts **`jakarta.servlet.http.HttpServletRequest`, `jakarta.servlet.http.HttpServletResponse`, and `jakarta.servlet.FilterChain`**. If a subclass still uses `javax.servlet.*`, `@Override` will report that it does not override a superclass method; that is a clear signal of an API mismatch.

### Avoid "fixing" by mixing two generations on the classpath

Do not work around filter errors by adding both:

```text
javax.servlet:javax.servlet-api
jakarta.servlet:jakarta.servlet-api
```

into the same Boot 3 module and passing `javax.servlet.http.HttpServletRequest` to Spring Framework 6. They are two distinct types. The right fix is upgrading **your source code and corresponding integration libraries**. If a third-party library still relies on `javax.servlet`, find a Jakarta-compatible release or replace the library; do not attempt to cast between the two request types.

A custom `Filter` registered both as a `@Component` **and** added via `.addFilterBefore(...)` can be invoked twice if also auto-registered by the Servlet container. When a filter should belong exclusively to Spring Security, instantiate it intentionally in the `SecurityFilterChain` configuration; write a test counting invocations if needed.

## 5. Spring Security configuration changes beyond the namespace

Upgrading Security 5 to 6 also affects configuration APIs and method security. Do not attribute every upgrade failure to `javax`:

| Common legacy pattern | Security 6 direction | What tests must verify |
| --- | --- | --- |
| Extending `WebSecurityConfigurerAdapter` | Declaring a `SecurityFilterChain` bean | Every endpoint still passes through the right filter chain |
| `authorizeRequests()`, `antMatchers(...)` | `authorizeHttpRequests()`, `requestMatchers(...)` | Path/method matching still aligns with policy |
| `@EnableGlobalMethodSecurity(...)` | `@EnableMethodSecurity(...)` | Method security is actually active |
| `javax.annotation.security.RolesAllowed` | `jakarta.annotation.security.RolesAllowed` | JSR-250 rules still apply |
| Security config mocked/disabled in tests | Keep real configuration beans during integration tests | No endpoint becomes `permitAll()` unintentionally |
| Swapping matchers without checking semantic differences | Review paths, servlet path, path patterns/matchers | Test valid paths, similar paths, and other HTTP methods |

Across Spring Security releases, DSL APIs and matcher behavior can continue to evolve. When upgrading, consult the migration guide for the **exact source and target versions**, rather than copying a DSL snippet simply because it compiles.

## 6. Sample Boot 3 application: Jakarta filter and method security

Let us build a Servlet application with three features:

- `GET /api/profile`: accessible to any authenticated user, returning the principal name.
- `GET /api/reports`: protected **at the service method** using `@RolesAllowed("ADMIN")`.
- `POST /api/items`: accessible to authenticated users, while also requiring default CSRF.

Spring Security 6 configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
@EnableMethodSecurity(jsr250Enabled = true)
class MigratedSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .addFilterBefore(
                new RequestMarkerFilter(),
                UsernamePasswordAuthenticationFilter.class)
            .build();
    }
}
```

`@EnableMethodSecurity(jsr250Enabled = true)` is required for `@RolesAllowed` to be enforced in this setup. If it is omitted during an upgrade, the application can let requests reach the service while **method-level authorization silently disappears**.

Service with Jakarta annotation:

```java
import jakarta.annotation.security.RolesAllowed;

import org.springframework.stereotype.Service;

@Service
class ReportService {

    @RolesAllowed("ADMIN")
    public String readReports() {
        return "confidential-reports";
    }
}
```

Controller:

```java
import java.security.Principal;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class MigratedApiController {

    private final ReportService reports;

    MigratedApiController(ReportService reports) {
        this.reports = reports;
    }

    @GetMapping("/api/profile")
    String profile(Principal principal) {
        return principal.getName();
    }

    @GetMapping("/api/reports")
    String reports() {
        return reports.readReports();
    }

    @PostMapping("/api/items")
    ResponseEntity<String> createItem() {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body("item-created");
    }
}
```

This example **does not grant `ROLE_ADMIN` from a header**; authorities are granted solely through the Authentication created by Spring Security. `RequestMarkerFilter` only validates the header and passes the request along—it does not replace authentication.

### Core dependencies for Boot 3

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The project uses the Spring Boot plugin/BOM to manage compatible versions; no separate version is needed for `spring-security-test`. If using `@Valid`/Jakarta Bean Validation, add the validation starter accordingly. For JPA code, use a data-jpa starter compatible with Jakarta Persistence.

## 7. MockMvc verifying behavior after upgrade

Some upgraded projects **compile cleanly**, yet security filters or method rules stop running because configuration or slice tests changed. The following test suite protects three areas: the Jakarta filter runs, request authentication works, and `@RolesAllowed` continues blocking unauthorized roles.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JakartaMigrationSecurityContractTests {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymous_whenReadingProfile_isUnauthorized()
            throws Exception {
        mvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedUser_whenReadingProfile_isAllowed()
            throws Exception {
        mvc.perform(get("/api/profile")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void malformedMarker_whenReadingProfile_isBadRequest()
            throws Exception {
        mvc.perform(get("/api/profile")
                .with(user("alice").roles("USER"))
                .header("X-Request-Marker", "contains spaces"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void regularUser_whenReadingAdminReport_isForbidden()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void admin_whenReadingAdminReport_isAllowed()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("confidential-reports"));
    }

    @Test
    void authenticatedUserWithoutCsrf_whenCreatingItem_isForbidden()
            throws Exception {
        mvc.perform(post("/api/items")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedUserWithCsrf_whenCreatingItem_isCreated()
            throws Exception {
        mvc.perform(post("/api/items")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(content().string("item-created"));
    }
}
```

These tests use `user()` and `csrf()` from `spring-security-test` to supply request state; they do not test real HTTP Basic passwords. `malformedMarker_whenReadingProfile_isBadRequest` confirms `RequestMarkerFilter` **is active in the SecurityFilterChain**: if the filter is accidentally dropped from config, that test is likely to receive 200 and fail.

The two role tests form a **control pair** for `@RolesAllowed("ADMIN")`. If method security is disabled or the annotation uses the wrong namespace, a request with `ROLE_USER` could receive 200. Testing only the admin success case will miss that regression.

Similarly, the two POST tests confirm CSRF remains enforced rather than every POST being bypassed via `.csrf(...disable)` during the upgrade.

**Scope note:** `@SpringBootTest + @AutoConfigureMockMvc` uses the application's real `ApplicationContext` and `SecurityFilterChain`. Switching to `MockMvcBuilders.standaloneSetup(controller)` without integrating security filters prevents tests from verifying those policies; do not change test strategy during a namespace migration without evaluating the difference.

## 8. Which spring-security-test APIs change and which do not?

The focus of a `javax` → `jakarta` migration **is not renaming Spring Security Test helpers**:

```java
import org.springframework.security.test.context.support.WithMockUser;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
```

APIs like `@WithMockUser`, `SecurityContextHolder`, `MockMvc`, `MockHttpServletRequest`, and `MockMvcRequestBuilders` stay in their respective `org.springframework...` packages. However, the Mock Servlet classes in Spring Framework 6 implement **Jakarta Servlet** types underneath.

When test code constructs requests, filters, or Servlet listeners directly:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
```

Do not write `javax.servlet.http.HttpServletRequest request = new MockHttpServletRequest();` in Boot 3. Although `MockHttpServletRequest` keeps its Spring package name, it implements the Jakarta Servlet API and is **not** a `javax.servlet.http.HttpServletRequest`.

### @WithMockUser does not verify the Servlet namespace or real login

A simple test:

```java
@Test
@WithMockUser(username = "alice")
void alice_whenReadingProfile_isAllowed() throws Exception {
    mvc.perform(get("/api/profile"))
        .andExpect(status().isOk());
}
```

checks policy on a request populated with a simulated Authentication. It **does not** prove a legacy `javax` filter migrated properly; the `malformedMarker...` test in section 7 checks filter presence. Nor does it verify HTTP Basic passwords, JWT signatures, or OAuth2/OIDC callbacks.

Therefore, after an upgrade, organize **multiple targeted test types**, rather than keeping only `@WithMockUser` happy-path tests.

## 9. How do Bean Validation, JPA, and JSR-250 affect security tests?

Namespace issues do not stop at Servlet filters; annotations across controllers, services, and persistence are also affected.

### Bean Validation

Before upgrade:

```java
import javax.validation.Valid;
import javax.validation.constraints.NotBlank;
```

After Boot 3 upgrade:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
```

If a DTO uses validation constraints yet the project lacks `spring-boot-starter-validation`, a `POST` test with empty data may not be rejected as expected. Do not conclude security blocked or allowed a request solely from a 400/403 status; isolate CSRF, authentication, and input validation in tests. A test checking an invalid DTO should send **valid** authentication + CSRF so the request reaches Bean Validation.

### Jakarta Persistence and transactions

Before:

```java
import javax.persistence.Entity;
import javax.persistence.Id;
```

After:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
```

JPA can affect owner/tenant-based authorization tests. If repositories/services fail to initialize due to wrong-namespace annotations, HTTP 500 is not evidence that the user lacks permissions. Verify datasource/JPA schema first, then write the corresponding 401/403/200 tests.

### JSR-250 RolesAllowed

Before:

```java
import javax.annotation.security.RolesAllowed;
```

After:

```java
import jakarta.annotation.security.RolesAllowed;
```

You also need `@EnableMethodSecurity(jsr250Enabled = true)` on the appropriate configuration. A single `admin_whenReadingAdminReport_isAllowed()` test **is insufficient**: omitting `regularUser_whenReadingAdminReport_isForbidden()` can hide the fact that `@RolesAllowed` is no longer evaluated.

## 10. JWT, OAuth2/OIDC, and SAML2: right namespace does not guarantee right flow

When upgrading a Resource Server or OAuth2 Client application, many `spring-security-test` helpers continue working under the same names, yet **their limitations remain unchanged**:

| Simulated test | Good at testing | Does NOT prove on its own |
| --- | --- | --- |
| Servlet `with(jwt())` | Authorities/scopes on a simulated `JwtAuthenticationToken` | Decoder verifying signature, issuer, audience, expiry |
| `with(opaqueToken())` | Authorization rules with a simulated introspected principal | Real HTTP introspection and `active=false` |
| `with(oauth2Login())` | Post-OAuth2-login controllers with `OAuth2User` | Authorization Code, state, token exchange |
| `with(oidcLogin())` | Post-OIDC-login controllers with `OidcUser` | Real ID token signature, issuer, nonce, JWKS |
| `with(oauth2Client("catalog"))` | `@RegisteredOAuth2AuthorizedClient` given a simulated client | Token issuance/refresh from Authorization Server |
| `@WithMockUser` | Role/authenticated rules in test context | Real passwords, Basic/form login, or custom Servlet filters |

An authentication-mechanism migration test must send requests through **real filters/decoders/providers**, for example:

- Resource Server: send `Authorization: Bearer <signed JWT>` and test valid/invalid signature, issuer, audience, and expiration; use test keys matching the decoder.
- Opaque token: mock a local introspection endpoint to test `active=true/false`, scopes, and failure handling.
- OAuth2/OIDC: use a mock Authorization Server or test IdP to test redirects, callbacks, state, token endpoint, JWT/OIDC claims, and sessions.
- SAML2: verify ACS, assertion signatures, and conditions with a properly signed test IdP/fixture rather than replacing with `@WithMockUser`.

If you merely replace `javax.servlet` with `jakarta.servlet` and observe `with(jwt())` still returning HTTP 200, you cannot conclude **production JWT verification** works after the upgrade. Include negative tests using real tokens routed through the decoder.

## 11. Does Reactive / WebTestClient need Servlet namespace changes?

A **pure Reactive WebFlux** application uses `ServerWebExchange`, `SecurityWebFilterChain`, `ReactiveSecurityContextHolder`, and `WebTestClient`. These Spring APIs **are not Servlet APIs**, so do not rename:

```text
org.springframework.web.server.ServerWebExchange
org.springframework.security.web.server.SecurityWebFilterChain
org.springframework.security.core.context.ReactiveSecurityContextHolder
org.springframework.test.web.reactive.server.WebTestClient
```

to `jakarta.servlet.*`.

A Reactive authorization test still uses helpers like:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveAuthorizationMigrationTests {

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
    void reactiveReader_whenReadingReports_isAllowed() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
    }
}
```

The snippet above **assumes a separate WebFlux application** with a `SecurityWebFilterChain` and a `GET /api/reports` controller accepting `ROLE_READER`; it cannot run as-is inside the Servlet sample from section 6. In WebFlux, if the app uses Bean Validation/JPA via Jakarta-compatible libraries or has Servlet adapters/gateways, dependencies outside reactive security may still require migration. Do not assume the entire dependency tree is compatible simply because `javax.servlet` is not imported directly.

`WebTestClient.bindToServer()` sends real HTTP requests; `mockUser()` and `mockJwt()` are mock mutators for a mock WebFlux server and **do not** transmit `Authentication` objects over the network. When upgrading a remote server, verify using actual HTTP credentials.

## 12. Diagnosing common errors

| Symptom | Likely cause | What to do |
| --- | --- | --- |
| `package javax.servlet does not exist` in Boot 3 | Source still imports Java EE Servlet | Migrate all custom filter signatures to `jakarta.servlet` |
| `method does not override or implement` on `doFilterInternal` | Subclass uses `javax.servlet` while superclass requires `jakarta.servlet` | Align request/response/chain/exception types |
| `ClassCastException` between `javax.servlet...` and `jakarta.servlet...` | Two Servlet API generations on the classpath/integration | Upgrade library or remove mismatched adapter, do not cast |
| `NoClassDefFoundError: javax/servlet/Filter` | Third-party JAR compiled against legacy Servlet | Choose a Jakarta-compatible release or replace the lib |
| `NoSuchMethodError`/linkage error in Spring/Security/Test | Incompatible versions mixed across Spring Boot, Framework, Security | Use BOM, dependency management, and inspect dependency tree |
| MockMvc returns 200 for a request that should be 403 | Lost method security, wrong `@RolesAllowed` namespace, or bypassed chain | Add insufficient-permission test, check `@EnableMethodSecurity(jsr250Enabled=true)` |
| MockMvc skips custom filter | Filter no longer registered or test uses `standaloneSetup` without filters | Test malformed marker header, check real chain |
| POST gets 403 despite having role | Missing CSRF rather than authorization | Provide `csrf()` in mock request and test CSRF separately |
| `@WithMockUser` test passes yet real HTTP Basic/JWT fails | Mock bypasses authentication mechanism | Add real login/decoder tests |
| Bean Validation does not run | Missing validation starter or wrong-generation annotation | Use `jakarta.validation`, check dependencies and negative test |
| JPA does not recognize Entity | Wrong-generation Entity annotation or incompatible provider | Use `jakarta.persistence`, align Hibernate/JPA adapter via BOM |
| Different matcher behavior after upgrade | Changed `antMatchers` to `requestMatchers` without checking path semantics | Test paths, HTTP methods, trailing slashes, and servlet mapping |

Do not count a **500** response as a passing security test merely because the user did not retrieve data. Security regression tests should assert the **correct HTTP decision** (401/403/redirect/200) under controlled authentication and CSRF preconditions.

## 13. Safe upgrade workflow for codebase and CI

Upgrade in stages with clear verification milestones:

1. **Capture a baseline on the old version.** Record test outcomes for anonymous access, sufficient/insufficient roles, CSRF, sessions, and real JWT/OAuth2/OIDC flows if present. Do not start by deleting failing tests.
2. **Classify `javax.*` imports.** Separate Servlet, Validation, JPA, Annotations, and Transactions (Jakarta EE) from Java SE Crypto/SSL/Security Auth/XML/SQL.
3. **Align dependencies by generation.** Upgrade Spring Boot, Spring Framework, Spring Security, `spring-security-test`, the Servlet container, and integration libraries together; do not mix multiple Spring versions unless a verified compatibility reason exists.
4. **Update main source code.** Replace Jakarta EE imports, update custom filter/listener signatures, and update `SecurityFilterChain`/method security configuration to match the target version API.
5. **Update test code.** All mock `HttpServletRequest`, `FilterChain`, `Cookie`, and Servlet exception types must use the `jakarta` generation; keep Spring test helper packages as-is.
6. **Test negative paths first.** Anonymous users cannot reach protected routes; missing roles return 403; missing CSRF is blocked; custom filters still reject malformed requests. These catch upgrades that accidentally widen access.
7. **Verify real authentication.** If using Basic/JWT/OAuth2/OIDC/SAML2, run the corresponding mechanism against controlled fixtures instead of relying solely on mock principals.
8. **Verify the runtime environment.** Jakarta-compatible Servlet container, Java toolchain, Testcontainers/mock IdP (if used), reverse proxy, and cookie/header behavior.
9. **Run CI and compare against baseline.** Retain JUnit XML/HTML reports, determine whether failures come from namespace, config, or policy; never remove tests as "flaky" before investigating.
10. **Maintain an upgrade rollback plan**, not just `@Transactional` test data rollback: keep a path to revert dependencies/configuration and maintain deployment compatibility while older services still run.

Example dependency inspection commands **for learners to run in their project environment**, not commands executed within this article:

```bash
# View resolved libraries and versions for tests.
./gradlew dependencies --configuration testRuntimeClasspath

# Trace legacy dependencies if still present on the classpath.
./gradlew dependencyInsight --dependency javax.servlet --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency jakarta.servlet --configuration testRuntimeClasspath

# Run existing tests and generate JUnit reports.
./gradlew test
```

In CI, configure the Java toolchain required by the target major release (Boot 3 requires Java 17+), and inspect sub-modules as well; an old adapter in a rarely used module can still pull `javax.servlet` back into runtime.

### Do not weaken production code just to make tests pass

If legacy MockMvc tests fail because `WebSecurityConfigurerAdapter` was replaced, the proper fix is not making every endpoint `permitAll()`, disabling CSRF, or turning off method security. Build a policy-equivalent `SecurityFilterChain`, update mock setup to the new API, and keep assertions for **both allowed and denied paths**.

## 14. Hands-on exercises

1. In a Boot 2.7/Security 5.x codebase, inventory `javax.servlet`, `javax.persistence`, `javax.validation`, `javax.annotation.security`, and `javax.crypto`. Explain why you must not replace all of them indiscriminately.
2. Migrate `RequestMarkerFilter` in section 4 from `javax.servlet` to `jakarta.servlet` while keeping its logic intact. Check every type in the method signature, including `ServletException`.
3. Create a Boot 3 app with the `SecurityFilterChain` from section 6. Send a GET request with `X-Request-Marker` containing spaces and verify you receive 400, not 200.
4. Configure `@EnableMethodSecurity(jsr250Enabled=true)` and `jakarta.annotation.security.RolesAllowed`. Write two tests: a user lacking `ROLE_ADMIN` receives 403 and an admin receives 200.
5. Remove `jsr250Enabled=true` on an experimental branch. Observe how the negative test in section 7 detects that `@RolesAllowed` is no longer enforced.
6. Call `POST /api/items` with `user("alice")` without `csrf()`, then with `csrf()`. Name tests clearly to state identity, action, and expected decision.
7. Write two JWT tests: one using `with(jwt())` to verify scope, and one sending a real signed JWT with the wrong issuer through the real decoder. Explain why the two tests prove different things.
8. Run `dependencyInsight` on Servlet dependencies and explain why merely adding `javax.servlet-api` to Boot 3 does not resolve binary incompatibility.
9. Write a WebFlux controller and a WebTestClient test for role `READER`. Identify which Spring packages need no change and which Jakarta packages might still appear in validation/persistence layers.
10. Build a pre-/post-upgrade comparison table for anonymous, user, admin, CSRF, invalid-signature JWT, and bad-state OAuth2 callback. For each row record HTTP code, test type, fixture, and expected behavior.

## 15. Key takeaways

- **Choose the namespace based on the application stack and aligned dependencies:** Boot 2/Framework 5/Security 5 typically use `javax.servlet`; Boot 3/Framework 6/Security 6 use `jakarta.servlet`.
- **Do not replace all `javax.*` blindly.** Many Java SE packages such as `javax.crypto`, `javax.net.ssl`, and `javax.security.auth` must remain unchanged.
- **Custom filters, servlet requests, and test doubles must use the same Servlet API.** `javax.servlet.Filter` and `jakarta.servlet.Filter` cannot be treated as the same type.
- **`spring-security-test` helpers remain in `org.springframework.security.test...`.** Changing Servlet imports does not mean renaming `@WithMockUser`, `MockMvc`, or `SecurityContextHolder`.
- **Upgrading is more than renaming packages.** Check `SecurityFilterChain`, `requestMatchers`, `@EnableMethodSecurity`, JSR-250, and filter behavior.
- **Testing denied paths matters more than seeing 200.** Anonymous requests, insufficient roles, missing CSRF, malformed filter headers, and invalid real tokens must remain rejected.
- **Mock principals do not replace authentication integration tests.** Simulated JWT/OAuth2/OIDC helpers have clear boundaries; to verify signatures or callbacks, run the real verifier.
- **WebFlux does not rely on the Servlet API**, yet Reactive applications may still need Jakarta EE namespaces in validation/JPA or adapter layers.
- **Use CI to verify policy equivalence, not just compilation.** Tests asserting 401/403 denials, real authentication, and startup configuration form the safety net after migration.

In **SPRING_SECURITY_TESTING**, migrating `javax` to `jakarta` is complete only when **source code, dependencies, runtime, and security tests all use the right API generation**, and HTTP allow/deny policies **continue to be enforced exactly as before the upgrade**.

### References

- [Spring Boot 3.0 Migration Guide — Jakarta EE](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-3.0-Migration-Guide)
- [Spring Security — Migrate to Spring Security 6](https://docs.spring.io/spring-security/reference/migration/index.html)
- [Spring Security — Testing Servlet applications](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring Security — Testing WebFlux applications](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
