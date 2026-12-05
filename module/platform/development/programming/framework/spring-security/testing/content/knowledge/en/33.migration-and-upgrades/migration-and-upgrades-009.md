# Comparing Servlet and Reactive Helpers Against Branch-Matched Javadoc

## 1. Why do upgrade errors often start from a static import?

When migrating a Spring Security test from `MockMvc` (Servlet) to `WebTestClient` (WebFlux), a developer might write:

~~~java
// MockMvc syntax; DO NOT use verbatim with WebTestClient.
mockMvc.perform(get("/api/admin")
        .with(user("alice").roles("ADMIN")))
    .andExpect(status().isOk());
~~~

and then try to use `user()`, `with(...)`, and `andExpect(...)` inside a WebFlux test. The result is usually a compile error—or worse, the test runs against a **different client/stack** than the author thinks is being tested.

In WebFlux, the syntax matching that intent is:

~~~java
webTestClient
    .mutateWith(mockUser("alice").roles("ADMIN"))
    .get()
    .uri("/api/admin")
    .exchange()
    .expectStatus().isOk();
~~~

These two helpers share a similar goal: **simulating an authenticated principal**. Yet they belong to **two different packages**, two request-attachment mechanisms, and two assertion styles.

In the **Migration and Upgrades** chapter of the `SPRING_SECURITY_TESTING` module, this lesson guides you through comparing Spring Security Test helpers against **branch-matched Javadoc** before editing code. The module's goal is verifying authentication, authorization, and real HTTP protection with `spring-security-test` on Servlet and Reactive stacks, using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC helpers.

After this lesson, you will know how to:

1. Determine the actual `spring-security-test` version via dependency resolution rather than **guessing from the Spring Boot name**.
2. Locate the right Javadoc for `SecurityMockMvcRequestPostProcessors` and `SecurityMockServerConfigurers`.
3. Migrate `user`, `csrf`, `jwt`, `opaqueToken`, `oauth2Login`, `oidcLogin`, and `oauth2Client` helpers to the right stack.
4. Recognize cases where **there is no one-to-one helper pair**.
5. Distinguish mock principals from real HTTP Basic, Bearer JWT, or OAuth2/OIDC verification.
6. Verify compiler output, security filters, assertions, negative cases, and dependency conflicts after upgrading.

## 2. Three things never to mix up

### 2.1. Servlet and Reactive are two distinct request paths

| Component | Servlet | Reactive |
| --- | --- | --- |
| Web framework | Spring MVC | Spring WebFlux |
| Security filter chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` |
| Socket-free HTTP testing | `MockMvc` | `WebTestClient.bindToApplicationContext(...)` |
| Attaching test principal to request | `RequestPostProcessor` | `WebTestClientConfigurer` / mock-server mutator |
| Security context | `SecurityContextHolder` for Servlet processing | `ReactiveSecurityContextHolder` via Reactor Context |
| Real HTTP | Embedded Servlet server + HTTP client | Embedded Reactive server + HTTP client |

`WebTestClient` can **send real HTTP to a Servlet server** when using `bindToServer()`. Therefore, seeing `WebTestClient` in a test **does not automatically prove the app runs on WebFlux**. To use Reactive mock-server mutators, configure the matching WebFlux mock setup rather than merely swapping client types.

### 2.2. Dependency `spring-security-test` is part of Spring Security

The helpers in this lesson come from:

~~~groovy
testImplementation 'org.springframework.security:spring-security-test'
~~~

In a Spring Boot project, dependency management normally determines the actual version. However, a project can declare overrides or use another dependency platform; **do not assume** a snippet from Spring Security 7.x docs automatically fits your current classpath.

To inspect the resolved version in a Gradle project, a useful command is:

~~~bash
./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath
~~~

Or:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

These commands are **examples for learners to run in their own projects**; they are not executed while authoring this Markdown lesson. With Maven, use `mvn dependency:tree -Dincludes=org.springframework.security`. Look for the **resolved artifact version**, not just a version string written in a build file.

### 2.3. Javadoc is not the reference guide

- **Javadoc**: lists classes, packages, method signatures, overloads, return types, `Since`, and `Deprecated`.
- **Reference guide**: explains configuration and flows, usually with complete examples.
- **Release notes / migration guide**: highlights differences across major/minor releases, changed methods, or removals.

An online example from the `7.2` branch will not necessarily compile on `6.5`. Conversely, finding a method in old Javadoc does not prove it remains un-deprecated or unchanged in a newer release.

## 3. Picking the version-matched Javadoc URL

Suppose a project uses Spring Security `6.5.x`; consult the `6.5`-pinned URLs:

| Topic | Javadoc pinned to 6.5 branch |
| --- | --- |
| Servlet RequestPostProcessors | [SecurityMockMvcRequestPostProcessors — 6.5](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html) |
| Servlet test setup | [SecurityMockMvcConfigurers — 6.5](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/setup/SecurityMockMvcConfigurers.html) |
| Servlet result matchers | [SecurityMockMvcResultMatchers — 6.5](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/response/SecurityMockMvcResultMatchers.html) |
| Reactive test configurers | [SecurityMockServerConfigurers — 6.5](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html) |

If the project uses Spring Security `7.2.x`, consult the `7.2` branch:

| Topic | Javadoc pinned to 7.2 branch |
| --- | --- |
| Servlet RequestPostProcessors | [SecurityMockMvcRequestPostProcessors — 7.2](https://docs.spring.io/spring-security/reference/7.2/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html) |
| Servlet test setup | [SecurityMockMvcConfigurers — 7.2](https://docs.spring.io/spring-security/reference/7.2/api/java/org/springframework/security/test/web/servlet/setup/SecurityMockMvcConfigurers.html) |
| Servlet result matchers | [SecurityMockMvcResultMatchers — 7.2](https://docs.spring.io/spring-security/reference/7.2/api/java/org/springframework/security/test/web/servlet/response/SecurityMockMvcResultMatchers.html) |
| Reactive test configurers | [SecurityMockServerConfigurers — 7.2](https://docs.spring.io/spring-security/reference/7.2/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html) |

**URL note:** documentation sites may redirect current-release URLs to `/reference/api/java/...`. When verifying a **fixed version**, check the **actual version printed on the page after redirect**. Older branches are normally archived separately, whereas `current` or unversioned URLs shift over time.

If a project is on `6.5.3`, a `6.5` branch Javadoc page updated to `6.5.11` still reflects only that published patch release; if a method or behavior may have changed in a specific patch, check the **exact patch** Javadoc or inspect the corresponding classpath/source jar directly.

### 3.1. Workflow for inspecting a helper

For each helper you plan to migrate:

1. **Identify artifact and version:** which version did `spring-security-test` resolve to?
2. **Identify owning class:** `SecurityMockMvcRequestPostProcessors` or `SecurityMockServerConfigurers`?
3. **Read Method Summary:** method name, static vs instance, overloads, and return type.
4. **Read Method Details:** semantics, `Since`, `Deprecated`, and setup requirements.
5. **Read branch-matched examples:** `MockMvc.perform(...).with(...)` or `WebTestClient.mutateWith(...)`?
6. **Write negative/positive tests:** authorized requests must succeed; unauthorized requests must be blocked.
7. **Compile inside the project:** if compilation fails, fix dependency/stack mismatches before rewriting APIs from memory.

Do not fix imports by accepting the IDE's first suggestion when it offers both Servlet and Reactive classes with similar names.

## 4. Two central classes to remember

### 4.1. Servlet: `SecurityMockMvcRequestPostProcessors`

Package:

~~~java
org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors
~~~

Common static imports:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
~~~

Usage:

~~~java
mockMvc.perform(get("/api/private")
        .with(user("alice").roles("USER")))
    .andExpect(status().isOk());
~~~

`.with(...)` takes a `RequestPostProcessor` to modify `MockHttpServletRequest`. `status()` here is `MockMvcResultMatchers.status()`, not part of `SecurityMockMvcRequestPostProcessors`.

### 4.2. Reactive: `SecurityMockServerConfigurers`

Package:

~~~java
org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers
~~~

Static imports:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;
~~~

Usage:

~~~java
webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .get()
    .uri("/api/private")
    .exchange()
    .expectStatus().isOk();
~~~

`.mutateWith(...)` supplies a configurer/mutator to the mock client. It does not accept a Servlet `RequestPostProcessor`. `expectStatus()` belongs to `WebTestClient.ResponseSpec`, not `MockMvcResultMatchers`.

### 4.3. Do not let identical `springSecurity()` names confuse you

Two setup helpers share the same name yet belong to **different owning classes**:

~~~java
// MockMvc
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;
~~~

~~~java
// WebTestClient (Reactive)
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;
~~~

Never place both `springSecurity` static imports in the same file and call `springSecurity()` ambiguously. If a single test class genuinely integrates both stacks (rare and worth reconsidering), qualify the owning class at the call site.

## 5. Task-based helper comparison table

| Goal | Servlet / MockMvc | Reactive / WebTestClient |
| --- | --- | --- |
| Simulate user | `.with(user("alice").roles("USER"))` | `.mutateWith(mockUser("alice").roles("USER"))` |
| Attach custom `Authentication` | `.with(authentication(auth))` | `.mutateWith(mockAuthentication(auth))` |
| Simulate valid CSRF | `.with(csrf())` | `.mutateWith(csrf())` |
| Simulate JWT principal | `.with(jwt())` | `.mutateWith(mockJwt())` |
| Simulate opaque bearer principal | `.with(opaqueToken())` | `.mutateWith(mockOpaqueToken())` |
| Simulate OAuth2 login | `.with(oauth2Login())` | `.mutateWith(mockOAuth2Login())` |
| Simulate OIDC login | `.with(oidcLogin())` | `.mutateWith(mockOidcLogin())` |
| Simulate authorized OAuth2 client | `.with(oauth2Client("reports"))` | `.mutateWith(mockOAuth2Client("reports"))` |
| Send HTTP Basic credentials | `.with(httpBasic("alice", "password"))` | `.headers(h -> h.setBasicAuth("alice", "password"))` |
| Send real Bearer token | `.header("Authorization", "Bearer " + token)` | `.headers(h -> h.setBearerAuth(token))` |
| Simulate anonymous | `.with(anonymous())` (when needed) | Typically send request with no mock auth/credentials |
| Form login request helper | `formLogin()` from `SecurityMockMvcRequestBuilders` | Build a `POST` form with WebTestClient per real route/CSRF |
| Assert authenticated principal | `SecurityMockMvcResultMatchers.authenticated()` | Assert HTTP status/body or inspect principal in test/handler |
| Assert HTTP status | `.andExpect(status().isForbidden())` | `.expectStatus().isForbidden()` |

This table **maps testing intent**; it is not a promise that all overloads, extension methods, or security-chain integrations behave identically. Consult the **branch-matched** Javadoc to confirm exact methods and parameter types for your active version.

### 5.1. Where there is no one-to-one pair

1. `SecurityMockMvcRequestBuilders.formLogin()` and `logout()` build Servlet requests; do not assume `mockFormLogin()`/`mockLogout()` exist in `SecurityMockServerConfigurers`.
2. `SecurityMockMvcResultMatchers.authenticated()` is a Servlet result matcher; in WebFlux, assert status/body or inspect the principal inside an appropriate handler/test rather than translating literally.
3. `@WithUserDetails` loads `UserDetails` from a synchronous `UserDetailsService`; it is **not equivalent** to `ReactiveUserDetailsService.findByUsername(...)`.
4. Servlet `SecurityContextHolder` and Reactive `ReactiveSecurityContextHolder` carry context differently; changing imports alone does not ensure identical behavior.
5. `MockMvc` has Servlet `HttpSession`; WebFlux uses `WebSession`. A mock authorized client may be stored through different repositories.
6. `WebTestClient.bindToServer()` sends HTTP over a socket to any HTTP server; mock-user mutators do not magically transmit test-thread authentication across the socket.

## 6. Example: migrating a role test from Servlet to Reactive

Suppose an app has `GET /api/admin` requiring role `ADMIN` and returning `"admin"` when allowed. Across the two stacks, security configuration differs while the **HTTP contract** stays the same.

### 6.1. Servlet: MockMvc

~~~java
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
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AdminServletTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void userIsForbidden() throws Exception {
        mockMvc.perform(get("/api/admin")
                    .with(user("alice").roles("USER")))
               .andExpect(status().isForbidden());
    }

    @Test
    void adminIsAllowed() throws Exception {
        mockMvc.perform(get("/api/admin")
                    .with(user("bob").roles("ADMIN")))
               .andExpect(status().isOk())
               .andExpect(content().string("admin"));
    }
}
~~~

For outcomes to reflect security behavior, the test context must load a `SecurityFilterChain` enforcing `hasRole("ADMIN")` with filters enabled. A test using only `.with(user(...))` does not check real passwords.

### 6.2. Reactive: WebTestClient mock context

~~~java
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

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class AdminReactiveTests {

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
    void userIsForbidden() {
        client.mutateWith(mockUser("alice").roles("USER"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isForbidden();
    }

    @Test
    void adminIsAllowed() {
        client.mutateWith(mockUser("bob").roles("ADMIN"))
              .get()
              .uri("/api/admin")
              .exchange()
              .expectStatus().isOk()
              .expectBody(String.class).isEqualTo("admin");
    }
}
~~~

This test is **valid only when `ApplicationContext` is WebFlux**, loading a `SecurityWebFilterChain` with `hasRole("ADMIN")` and the corresponding endpoint. `@SpringBootTest(MOCK)` does not turn a Servlet app into Reactive; if dependencies include both Spring MVC and WebFlux, verify the actual web application type.

### 6.3. Line-by-line comparison instead of search-and-replace

| Servlet | Reactive | Why it changes |
| --- | --- | --- |
| `MockMvc` | `WebTestClient` | Different client/test transport API |
| `.perform(get(...))` | `.get().uri(...).exchange()` | Different request construction and execution |
| `.with(user(...))` | `.mutateWith(mockUser(...))` | Servlet post-processor vs Reactive mutator |
| `.andExpect(status().isOk())` | `.expectStatus().isOk()` | Different assertion API |
| `.andExpect(content().string(...))` | `.expectBody(String.class).isEqualTo(...)` | Body verification style |
| `SecurityFilterChain` | `SecurityWebFilterChain` | Servlet configuration cannot be reused directly |
| `@AutoConfigureMockMvc` | Appropriate WebFlux test setup/binding | `MockMvc` does not exist in WebFlux mock tests |

A "migrated" test that merely swaps syntax without loading the right WebFlux security chain **does not** prove the policy migrated properly.

## 7. CSRF and write methods: same helper name, different package

For a `POST /api/notes` requiring authentication and CSRF enabled, Servlet:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/api/notes")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

client.mutateWith(mockUser("alice").roles("USER"))
      .mutateWith(csrf())
      .post()
      .uri("/api/notes")
      .exchange()
      .expectStatus().isOk();
~~~

The `200` status illustrates a controller returning `200` when policy allows it. If your API returns `201 Created` or `204 No Content`, match assertions to the real contract.

Always add a **missing-CSRF `403`** case and a **valid-CSRF insufficient-permission `403`** case. If a test meant to check missing role forgets CSRF, it can pass because the CSRF filter rejects **before** authorization runs.

**Note:** `csrf()` on both stacks generates a test token for mock HTTP; it does not prove a real browser received the cookie/token and sent it back in the same session. With `RANDOM_PORT`, run the real HTTP flow to fetch and submit the token.

## 8. JWT: `jwt()` differs from `mockJwt()`, with the same limitation

Servlet:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
      .get()
      .uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
~~~

Both tests check **permissions on a synthetic principal already carrying authorities**. Neither invokes `JwtDecoder`/`ReactiveJwtDecoder` to verify signatures. Even setting an expired `exp` claim on these helpers will not exercise a real timestamp validator.

### 8.1. Preserving custom converters when migrating JWT tests

Codebases may map JWT claims to authorities using a custom converter. If tests always call `.authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))`, they **skip testing the converter**. Separate the concerns:

- **Policy test:** supply authorities directly via the helper and assert `200`/`403`.
- **Converter test:** feed JWT claims through the real converter and assert the resulting authorities.
- **Decoder integration test:** send a signed JWS to the endpoint to verify signature, issuer, audience, expiry, and policy.

Do not swap `mockJwt()` for `headers.setBearerAuth("fake")` expecting requests to authenticate the same way: once a Bearer header is sent, the real resource server needs its decoder/validator to accept the token unless the test intentionally mocks the decoder.

### 8.2. Opaque tokens behave similarly

Servlet `opaqueToken()` and Reactive `mockOpaqueToken()` build synthetic opaque-token principals for authorization tests. When verifying real introspection, use `OpaqueTokenIntrospector` or its Reactive counterpart for your Spring Security version and inspect the HTTP introspection endpoint—never conclude from synthetic helpers alone.

## 9. OAuth2/OIDC Login: pick the helper matching the required principal type

### 9.1. Simulated OAuth2 user

Servlet:

~~~java
mockMvc.perform(get("/api/me")
        .with(oauth2Login()
            .attributes(attributes ->
                attributes.put("user_id", "user-42"))))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
client.mutateWith(mockOAuth2Login())
      .get()
      .uri("/api/me")
      .exchange()
      .expectStatus().isOk();
~~~

In Reactive, depending on custom attributes to simulate, use the fluent options supported in the **current branch's** `OAuth2LoginMutator` Javadoc. Never assume `.attributes(...)` has the exact same overload as Servlet's `OAuth2LoginRequestPostProcessor`.

### 9.2. Simulated OIDC principal

Servlet:

~~~java
mockMvc.perform(get("/api/me")
        .with(oidcLogin()))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
client.mutateWith(mockOidcLogin())
      .get()
      .uri("/api/me")
      .exchange()
      .expectStatus().isOk();
~~~

These snippets are meaningful only if the application has a `/api/me` endpoint expecting the corresponding principal type; add assertions on body/claims/authorities when that is your target.

`oauth2Login()`/`mockOAuth2Login()` populate a simulated OAuth2-authenticated principal; `oidcLogin()`/`mockOidcLogin()` populate a simulated OIDC principal. Neither verifies authorization codes, PKCE, token endpoints, ID token signatures, or nonces. During upgrades, never treat "both return 200" as proof of equivalent protocol flows.

### 9.3. `@WithMockUser` does not replace `OidcUser`

If a handler takes `@AuthenticationPrincipal OidcUser` and calls `getIdToken()`, `@WithMockUser` produces a standard `UserDetails` rather than the expected principal type. Use `oidcLogin()` or `mockOidcLogin()` per stack, or construct an appropriate authentication when testing logic directly.

## 10. OAuth2 Client: fake authorized client tests do not prove the token endpoint

Servlet:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Client;

mockMvc.perform(get("/api/client-info")
        .with(oauth2Client("reports-client")))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Client;

client.mutateWith(mockOAuth2Client("reports-client"))
      .get()
      .uri("/api/client-info")
      .exchange()
      .expectStatus().isOk();
~~~

Both helpers simulate an `OAuth2AuthorizedClient` so controllers/filters can use a pre-provisioned token. In Servlet, the repository is usually `OAuth2AuthorizedClientRepository`; in Reactive, `ServerOAuth2AuthorizedClientRepository`. Storage/lookup patterns and class names differ, so do not migrate package or service injections mechanically.

If the test requirement is "the OAuth2 Client sent a `POST` to the token endpoint with the right `grant_type=client_credentials` or `authorization_code`," **neither helper above provides proof**. Trigger the real `OAuth2AuthorizedClientManager`/`ReactiveOAuth2AuthorizedClientManager` against a test token server and inspect the received HTTP requests.

## 11. `@WithMockUser` and `@WithUserDetails`: mind lifecycles and stacks

`@WithMockUser` lives in:

~~~java
org.springframework.security.test.context.support.WithMockUser
~~~

It works in both Servlet and Reactive tests with proper Spring Test integration. Example:

~~~java
@Test
@WithMockUser(username = "alice", roles = "USER")
void canReadPrivateResource() {
    // ...
}
~~~

However, this annotation **does not** generate an HTTP Basic header or perform a real login. With `WebTestClient.bindToServer()` over a socket, test-thread authentication does not travel with the HTTP request.

`@WithUserDetails` also lives in `org.springframework.security.test.context.support` but looks up a `UserDetails` from a synchronous `UserDetailsService`. If fixtures are seeded in `@BeforeEach`, consider:

~~~java
@WithUserDetails(
    value = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
~~~

With a pure `ReactiveUserDetailsService`, do not assume `@WithUserDetails` automatically calls `findByUsername(...)`. For WebFlux policy tests, use `mockUser()` or build an appropriate authentication. To verify real reactive authentication, send HTTP Basic credentials to the real `ReactiveAuthenticationManager` and user-details service.

## 12. Misconfigured setups can make helpers "do nothing"

### 12.1. MockMvc must have Spring Security filters

When building MockMvc manually:

~~~java
MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(context)
        .apply(SecurityMockMvcConfigurers.springSecurity())
        .build();
~~~

Here `SecurityMockMvcConfigurers.springSecurity()` is for **Servlet**. When using `@SpringBootTest` with `@AutoConfigureMockMvc` in Spring Boot, auto-configuration normally attaches Spring Security filters to MockMvc.

A test with `@AutoConfigureMockMvc(addFilters = false)` does not exercise the HTTP security filter chain normally. Never fix a failing authorization test by disabling filters and claiming `200` as success.

### 12.2. Mock WebTestClient must attach WebFlux Spring Security

~~~java
WebTestClient client = WebTestClient
        .bindToApplicationContext(context)
        .apply(SecurityMockServerConfigurers.springSecurity())
        .configureClient()
        .build();
~~~

`context` must be a WebFlux `ApplicationContext` with an appropriate `SecurityWebFilterChain`. `SecurityMockServerConfigurers.springSecurity()` is not interchangeable with `SecurityMockMvcConfigurers.springSecurity()`.

When testing via `WebTestClient.bindToServer()` on `RANDOM_PORT`, do not attach `mockUser()` expecting identity to cross to the server; use real HTTP Basic, Bearer, cookies, and HTTP flows.

### 12.3. Mixing Servlet and Reactive starters

A project containing both `spring-boot-starter-web` and `spring-boot-starter-webflux` may boot as **Servlet** under Spring Boot unless configured otherwise. Before rewriting tests to use Reactive helpers, confirm the app actually uses `SecurityWebFilterChain` and WebFlux handlers. Having `WebTestClient` on the test classpath does not change the server type.

## 13. Migrating from older Spring Security: differences broader than helpers

Beyond test helpers, major framework upgrades can affect:

| Area | Symptom | How to check |
| --- | --- | --- |
| `javax.*` → `jakarta.*` | Type imports fail to compile on Spring Framework 6 / Security 6 ecosystems | Use compatible Jakarta APIs for Servlet projects per active platform |
| Web security config | Legacy DSL/configuration removed or deprecated | Consult reference guide for the same major; use `SecurityFilterChain`/`SecurityWebFilterChain` |
| Token validation APIs | Constructors, converters, matchers, or response clients changed | Diff specific API Javadoc between old and new branches |
| Authentication principal types | Controller casts to `JwtAuthenticationToken`/`OidcUser` fail under mock user | Use the helper producing the matching principal type |
| Test context | Differences in Boot auto-config, slicing, bean loading | Verify test context and real filter chain |
| Spring Test/JUnit | Different JUnit Jupiter or Spring Test extension versions | Confirm `useJUnitPlatform()` and dependency alignment |
| SecurityContext lifecycle | Servlet thread-bound vs Reactor Context | Adapt reactive pipeline tests rather than just swapping imports |
| CSRF/session | Changed default policies or chain behavior | Test both missing/valid CSRF and login/session flows |

For instance, `WebSecurityConfigurerAdapter` is no longer the standard configuration style in Spring Security 6; when migrating from older lines, declare `SecurityFilterChain` (Servlet) or `SecurityWebFilterChain` (Reactive) beans per the target release docs rather than copying old DSL and only fixing imports.

**Do not read one generic migration table and assume every version has identical deltas.** Identify **source branch and target branch**, then read the corresponding migration guide.

## 14. When a helper disappears or its signature changes

Do not guess replacement method names from a `mockXxx` pattern. Follow this process:

1. Open the **old** and **new** class Javadocs for the exact branches.
2. Compare method summaries/overloads and `Since`/`Deprecated`.
3. Inspect the **nested class** returned by the helper (e.g., `JwtMutator` or `JwtRequestPostProcessor`).
4. Compare public methods on that nested type, not just top-level factory methods.
5. If no Reactive equivalent exists, construct an HTTP request or authentication fixture appropriately instead of inventing API names.
6. Preserve assertions on HTTP status, principal, and permissions—those are the contract to protect.

Examples of nested classes:

| Servlet nested type | Reactive nested type |
| --- | --- |
| `SecurityMockMvcRequestPostProcessors.JwtRequestPostProcessor` | `SecurityMockServerConfigurers.JwtMutator` |
| `SecurityMockMvcRequestPostProcessors.UserRequestPostProcessor` | `SecurityMockServerConfigurers.UserExchangeMutator` |
| `SecurityMockMvcRequestPostProcessors.OAuth2LoginRequestPostProcessor` | `SecurityMockServerConfigurers.OAuth2LoginMutator` |
| `SecurityMockMvcRequestPostProcessors.OidcLoginRequestPostProcessor` | `SecurityMockServerConfigurers.OidcLoginMutator` |
| `SecurityMockMvcRequestPostProcessors.OAuth2ClientRequestPostProcessor` | `SecurityMockServerConfigurers.OAuth2ClientMutator` |

Public methods on these nested types **are not completely identical**; when customizing claims, custom principals, registration IDs, or access tokens, inspect the nested Javadoc before writing fluent chains.

### 14.1. Beware of "similar-looking APIs"

Someone might write:

~~~java
// Wrong stack: Servlet request post-processor.
client.mutateWith(jwt());
~~~

Or:

~~~java
// Wrong stack: Reactive WebTestClient mutator.
mockMvc.perform(get("/api/reports").with(mockJwt()));
~~~

This is a *type mismatch*, not a token bug. Inspect **package and return types** instead of altering assertions or disabling security to make compilation succeed.

## 15. When must you use real credentials instead of mock helpers?

During an upgrade, tests that convert syntax cleanly do not prove the app still authenticates properly in reality.

### 15.1. HTTP Basic

Servlet:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;

mockMvc.perform(get("/api/private")
        .with(httpBasic("alice", "correct-password")))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
client.get()
    .uri("/api/private")
    .headers(headers -> headers.setBasicAuth(
        "alice", "correct-password"))
    .exchange()
    .expectStatus().isOk();
~~~

These tests prove password authentication only when **real security filters, authentication managers/providers, and the test context's user store** are loaded; include a wrong-password `401` test to rule out every request being accepted blindly.

### 15.2. JWT Bearer

Servlet:

~~~java
mockMvc.perform(get("/api/reports")
        .header("Authorization", "Bearer " + signedJws))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
client.get()
    .uri("/api/reports")
    .headers(headers -> headers.setBearerAuth(signedJws))
    .exchange()
    .expectStatus().isOk();
~~~

`signedJws` must be a JWT signed with a test key trusted by the decoder in the application context if signature validation is under test. Add bad-signature, expired, and wrong-issuer cases expecting `401`; a valid token missing required scopes should return `403` when rules require scopes.

Keep `jwt()`/`mockJwt()` in **policy tests** to cover many authority combinations without signing tokens for every case.

### 15.3. OAuth2/OIDC integration

To prove token endpoints or ID token validators still function post-upgrade, use a test authorization server/IdP and walk through callbacks, token exchange, `state`, PKCE, issuer, audience, signatures, and nonces per policy. Never rely on `oauth2Login()`/`mockOidcLogin()` to claim production protocol flows were verified.

## 16. Comparing assertions and statuses between branches

A Servlet test using Spring Security matchers:

~~~java
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;

mockMvc.perform(get("/api/private")
        .with(user("alice")))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("alice"));
~~~

Reactive:

~~~java
client.mutateWith(mockUser("alice"))
      .get()
      .uri("/api/private")
      .exchange()
      .expectStatus().isOk()
      .expectBody()
      .jsonPath("$.username").isEqualTo("alice");
~~~

The Reactive example assumes the controller returns a JSON body containing `username`; if the endpoint does not return JSON, assert another meaningful signal (status, body, or service side effect). Never port `authenticated().withUsername(...)` verbatim to WebTestClient because `SecurityMockMvcResultMatchers` targets Servlet `MvcResult`.

### 16.1. `401`, `403`, and `302` are not version-independent constants

- With HTTP Basic, guests hitting a protected endpoint typically receive `401 Unauthorized`.
- With form login, guests may receive `302` to the login page.
- With valid authentication lacking permission, usually `403 Forbidden`.
- With `POST` missing CSRF, usually `403` even when roles are valid.

When migrating tests, a `401` expectation turning into `302` may stem from a **different entry point/filter chain**, not necessarily a helper bug. Inspect the security configuration and actual response before updating expected statuses.

## 17. A practical migration workflow for engineering teams

~~~mermaid
flowchart TD
    A["Record current dependencies and tests"] --> B["Resolve spring-security-test version"]
    B --> C["Select Javadoc for exact major/minor/patch"]
    C --> D["Identify Servlet vs Reactive test"]
    D --> E["Compare methods + return types"]
    E --> F["Update imports / setup / syntax"]
    F --> G["Compile + run allowed tests"]
    G --> H{"Valid allow/deny coverage?"}
    H -- "No" --> I["Add 401/403/200, CSRF, JWT negative cases"]
    I --> G
    H -- "Yes" --> J["Verify non-mocked auth boundaries"]
    J --> K["CI and upgrade review"]
~~~

Step-by-step practice:

1. **Baseline:** before upgrading, record passing/failing tests, skipped counts, and critical HTTP behavior.
2. **Align dependencies:** let the Spring Boot BOM or dependency management align Spring Security artifacts, especially `spring-security-test` and runtime modules.
3. **Select documentation branch:** choose the exact major/minor (and patch where needed), recording links for reviewers.
4. **Fix imports first:** confirm MockMvc/WebTestClient, method owners, and return types.
5. **Fix setup:** MockMvc uses Servlet `springSecurity()`; WebFlux binds application context and applies Reactive `springSecurity()`.
6. **Preserve test semantics:** mock principals for policy; real HTTP credentials/tokens for authentication.
7. **Run positive and negative tests:** USER/ADMIN, missing/valid CSRF, valid/invalid JWT.
8. **Verify CI:** ensure no tests were disabled due to compile errors or profile changes.
9. **Review security regressions:** prevent `permitAll`, `anyRequest().permitAll()`, or disabling CSRF/filters just to make tests pass.
10. **Document limits:** mock contexts do not test TCP; fake JWT/OIDC helpers do not test protocol flows.

**Documents written in STEP 4 do not run Gradle/Python**. In a real project, the compile/test steps above must be executed in an appropriate build/CI workflow rather than merely reviewing text.

## 18. Post-upgrade troubleshooting table

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Cannot find `mockUser()` | Imported Servlet class or wrong `spring-security-test` version | Check Reactive `SecurityMockServerConfigurers` Javadoc |
| Cannot find `user()` | Imported Reactive class or missing dependency | Check Servlet `SecurityMockMvcRequestPostProcessors` |
| `.with(mockJwt())` fails to compile | Used WebFlux mutator with MockMvc | Use Servlet `.with(jwt())` |
| `.mutateWith(jwt())` fails to compile | Used Servlet RequestPostProcessor with WebTestClient | Use `.mutateWith(mockJwt())` |
| `springSecurity()` is ambiguous | Two static imports with the same name | Pick the right setup class, or qualify with class name |
| `@WithMockUser` has no effect | Wrong test listeners/security setup | Check Spring Test integration for that stack |
| Cannot inject `WebTestClient` | Servlet project or missing auto-config/dependency | Use `MockMvc` or `WebTestClient.bindToServer()` |
| Reactive test lacks principal | Forgot `springSecurity()`, or context is not WebFlux | Verify binding and security chain |
| Real HTTP auth still `401` despite `@WithMockUser` | Test principal does not cross sockets | Send real Basic/Bearer/cookies |
| Fake JWT gets `200` even with past `exp` | `mockJwt()` skips the decoder | Send a real signed JWS through the decoder |
| User gets `403` on POST despite right role | Missing CSRF | Add `csrf()` or review CSRF policy |
| Guest receives `302` instead of `401` | Entry point switched to form login | Assert contract redirect or adjust auth config |
| `@WithUserDetails` cannot find user | User seeded after listener or using `ReactiveUserDetailsService` | Pick appropriate `setupBefore` or test Reactive separately |
| ADMIN role test passes even with security chain off | Only positive tests exist | Add USER/guest negative tests |
| Boot upgrade broke test imports | Boot test annotations reorganized | Check **Spring Boot Javadoc** for the same version, not just Security Javadoc |

## 19. Minimum test set to prove a meaningful migration

| Scenario | Servlet/MockMvc | Reactive/WebTestClient | Value |
| --- | --- | --- | --- |
| Guest accesses private route | `get(...)` without `user()` | `get(...).exchange()` without `mockUser()` | Confirms endpoint is not open |
| USER lacks permission | `with(user("alice").roles("USER"))` → `403` | `mutateWith(mockUser("alice").roles("USER"))` → `403` | Confirms policy |
| ADMIN has permission | `with(user("bob").roles("ADMIN"))` → `200` | `mutateWith(mockUser("bob").roles("ADMIN"))` → `200` | Confirms allow path |
| POST missing CSRF | Without `with(csrf())` → `403` | Without `mutateWith(csrf())` → `403` | Confirms CSRF |
| POST with CSRF | Add `with(csrf())` | Add `mutateWith(csrf())` | Confirms valid request |
| Wrong password | `with(httpBasic(...))` → `401` | HTTP Basic header → `401` | Authentication provider |
| JWT missing scope | `with(jwt().authorities(...))` → `403` | `mockJwt().authorities(...)` → `403` | JWT principal policy |
| JWS invalid signature | Real Bearer token through decoder → `401` | Real Bearer token through decoder → `401` | JWT validation |
| Simulated OIDC principal | `oidcLogin()` + assertions | `mockOidcLogin()` + assertions | Post-login logic |
| OAuth2 token endpoint | Real grant, HTTP server records request | Real reactive grant, HTTP server records request | Protocol rather than fake client |

This is a target matrix, **not a single test class meant to compile verbatim in every project**. Select cases supported by real mechanisms, use the exact APIs from your resolved branch's Javadoc, and assert against your actual status contract.

## 20. Hands-on exercises

### Exercise 1. Spotting the wrong stack from an import

A WebFlux test contains:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

client.mutateWith(jwt());
~~~

Fix it to use the right Reactive helper. Explain why a shorter `jwt` name does not make that API interchangeable with `mockJwt`.

### Exercise 2. Comparing 6.5 and 7.2 Javadoc

Open the two branch-pinned Javadocs from section 3, find `mockOAuth2Client(String registrationId)` in Reactive and `oauth2Client(String registrationId)` in Servlet. Record the owning class, package, method return type, `Since`, and the repository type each interacts with. Distinguish creating a fake authorized client from real token exchange.

### Exercise 3. Migrating a role test

Write a Servlet MockMvc test for USER `403` and ADMIN `200`. Migrate it to WebFlux WebTestClient with a matching security chain. Explain the differences between `RequestPostProcessor` and `WebTestClientConfigurer`, as well as HTTP status assertions.

### Exercise 4. CSRF

Migrate a Servlet `POST /api/notes` test using `with(csrf())` to Reactive using `mutateWith(csrf())`. Write both missing-token and valid-token cases; demonstrate how not to confuse `403` from CSRF with `403` from insufficient roles.

### Exercise 5. Mock JWT vs real Bearer

Write a Servlet policy test with `jwt()` and a Reactive one with `mockJwt()`, both returning `403` when missing scope. Then design a test sending a badly signed Bearer JWS through the real decoder; explain why neither mock helper proves signatures are checked.

### Exercise 6. Diagnosing a Javadoc mismatch

In an upgraded project, the IDE reports no `authorities(...)` method on the OAuth2 login mutator. Inspect the **nested type** Javadoc for your exact version instead of copying Servlet options. If no matching API exists, propose how to construct the principal/authorized client cleanly without inventing methods.

### Exercise 7. Designing a CI gate for migration

Create a pipeline checklist covering dependency alignment, compilation, test discovery, active security filters, guest/USER/ADMIN cases, JWT signatures, CSRF, and non-skipped tests. Explain why "BUILD SUCCESSFUL" alone does not prove zero security regressions.

## 21. Final summary checklist

- [ ] Identified the **resolved** `spring-security-test` version, not just the intended one.
- [ ] Selected Javadoc matching the active **Spring Security branch**.
- [ ] Distinguished `SecurityMockMvcRequestPostProcessors` from `SecurityMockServerConfigurers`.
- [ ] Never passed a Servlet `RequestPostProcessor` to a WebTestClient mutator or vice versa.
- [ ] Imported `springSecurity()` setup from the right package for MockMvc or WebTestClient.
- [ ] Verified whether the application actually runs Servlet or WebFlux rather than guessing from the test client.
- [ ] Checked nested-helper Javadoc when customizing JWT, OAuth2/OIDC, or authorized clients.
- [ ] Used `@WithMockUser`/`@WithUserDetails` with the right identity source and lifecycle.
- [ ] Classified `mockJwt()`, `oidcLogin()`, and similar helpers as **policy tests**, not real validation.
- [ ] Sent real credentials/tokens through the components under test when verifying passwords/JWT/token exchanges.
- [ ] Kept both allow and deny cases functioning after migration.
- [ ] Tested CSRF independently so `403` causes are never confused.
- [ ] Never disabled filters or added `@Disabled` just to get past compilation/upgrades.
- [ ] Recorded executed, failed, skipped test counts and known limits in CI outputs.

## 22. Conclusion

**Checking branch-matched Javadoc is a mandatory engineering step when migrating Spring Security Tests**, not decorative documentation work. The two APIs serve analogous roles yet are not interchangeable:

- Servlet: `SecurityMockMvcRequestPostProcessors`, `MockMvc.perform(...).with(...)`, `SecurityMockMvcConfigurers.springSecurity()`.
- Reactive: `SecurityMockServerConfigurers`, `WebTestClient.mutateWith(...)`, `SecurityMockServerConfigurers.springSecurity()`.

There is no reliable "automatic rename" across all helpers: `formLogin`, `authenticated`, HTTP Basic, sessions, authorized clients, and principal types have substantive differences. When upgrading, verify the exact chain: **version → class → method signature → setup → asserted behavior**.

A migration truly succeeds only when it not only **compiles**, but also preserves **401/403/200, CSRF, password, JWT, and OAuth2/OIDC** tests along their declared boundaries—cleanly separating synthetic principals from real authentication protocols.

## 23. Official references

- [Spring Security 6.5 — Servlet RequestPostProcessors Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html).
- [Spring Security 6.5 — Reactive SecurityMockServerConfigurers Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html).
- [Spring Security 7.2 — Servlet RequestPostProcessors Javadoc](https://docs.spring.io/spring-security/reference/7.2/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html).
- [Spring Security 7.2 — Reactive SecurityMockServerConfigurers Javadoc](https://docs.spring.io/spring-security/reference/7.2/api/java/org/springframework/security/test/web/reactive/server/SecurityMockServerConfigurers.html).
- [Spring Security — Servlet MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): simulating Servlet requests, setup, and assertions.
- [Spring Security — Servlet OAuth2 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt`, `oauth2Login`, `oidcLogin`, and `oauth2Client`.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `bindToApplicationContext` and `springSecurity()`.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt`, `mockOAuth2Login`, `mockOidcLogin`.
- [Spring Security — Reference documentation versions](https://docs.spring.io/spring-security/reference/index.html): selecting the right branch and finding migration guidance.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): binding modes and assertions.
