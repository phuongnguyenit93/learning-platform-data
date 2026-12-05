# Migrating a Test Matrix from MockMvc to WebTestClient Using the Right APIs

## 1. Integrated Practice: Keep the Same Goal, Swap in the Right Tool

A team is migrating an API from Spring MVC (Servlet) to Spring WebFlux (Reactive). Before the migration, the `MockMvc` suite verified:

- Unauthenticated guests cannot read private data.
- `USER` callers can read private data yet cannot access the admin area.
- `ADMIN` callers can enter the admin area.
- State-changing `POST` requests must pass CSRF protection.
- Wrong passwords must be rejected; valid passwords must authenticate.

The goal is not merely "change `MockMvc` to `WebTestClient` until it compiles". We must **preserve the exact security contract** while **migrating to the right stack-specific APIs**, confirming that tests still traverse security filters, assert outcomes meaningfully, and never accidentally turn authentication tests into mock-principal checks.

In the `SPRING_SECURITY_TESTING` module, learners verify authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive stacks using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC helpers, and both allow and deny scenarios. This lesson belongs to **Integrated Practice**: building and migrating a realistic test matrix.

After this lesson, you will be able to:

1. Write a **framework-agnostic** requirements matrix before touching test code.
2. Map Servlet `RequestPostProcessor` APIs accurately to Reactive mock-server mutators.
3. Configure `MockMvc` and `WebTestClient` with proper Spring Security integration.
4. Translate status, body, CSRF, and role assertions without altering test intent.
5. Write real HTTP Basic credential tests on both Servlet and Reactive stacks.
6. Distinguish `jwt()` vs. `mockJwt()`, `oidcLogin()` vs. `mockOidcLogin()`, and the limits of mocks.
7. Build a CI verification checklist to catch dropped cases or "false greens" after migration.

## 2. Start with a Behavior Matrix, Not Method Names

Assume an application exposes four endpoints:

| Endpoint | Policy | Success Outcome |
| --- | --- | --- |
| `GET /api/public` | `permitAll()` | `200 OK`, body `public` |
| `GET /api/private` | `authenticated()` | `200 OK`, JSON body containing username |
| `GET /api/admin` | `hasRole("ADMIN")` | `200 OK`, body `admin` |
| `POST /api/notes` | `authenticated()`, CSRF enabled | `201 Created`, body `created` |

We choose **HTTP Basic** as the authentication entry point in this main exercise so missing or invalid credentials return `401 Unauthorized`. If your target system uses form login, anonymous requests may receive a `302` redirect; adjust assertions to match that contract rather than **forcing the framework to return `401` just to resemble the example**.

<table>
<tr><th>Case</th><th>Request</th><th>Identity / CSRF</th><th>Expected</th><th>What Branch Is Proven</th></tr>
<tr><td>M01</td><td>GET public</td><td>Guest</td><td>200</td><td>Public route</td></tr>
<tr><td>M02</td><td>GET private</td><td>Guest</td><td>401</td><td>Authentication required</td></tr>
<tr><td>M03</td><td>GET private</td><td>Mock USER</td><td>200</td><td>Authenticated user permitted</td></tr>
<tr><td>M04</td><td>GET admin</td><td>Mock USER</td><td>403</td><td>Missing ROLE_ADMIN blocked</td></tr>
<tr><td>M05</td><td>GET admin</td><td>Mock ADMIN</td><td>200</td><td>Holding ROLE_ADMIN permitted</td></tr>
<tr><td>M06</td><td>POST notes</td><td>Mock USER, no CSRF</td><td>403</td><td>CSRF rejects request</td></tr>
<tr><td>M07</td><td>POST notes</td><td>Mock USER, valid CSRF</td><td>201</td><td>CSRF + authentication permitted</td></tr>
<tr><td>M08</td><td>GET private</td><td>Basic wrong password</td><td>401</td><td>Authentication manager rejects</td></tr>
<tr><td>M09</td><td>GET private</td><td>Basic right password</td><td>200</td><td>Authentication manager accepts</td></tr>
<tr><td>M10</td><td>GET admin</td><td>Basic USER right password</td><td>403</td><td>Authorization after real authentication</td></tr>
<tr><td>M11</td><td>GET admin</td><td>Basic ADMIN right password</td><td>200</td><td>Both authentication and authorization pass</td></tr>
</table>

This matrix is the **shared contract**. Even when migrating from Servlet to Reactive, cases M01–M11 must remain unless the team deliberately alters requirements and documents why. Translating the syntax of one `200` test while dropping three negative cases is not a valid migration.

### 2.1. Two Axes to Track on Every Test

| Axis | Option A | Option B |
| --- | --- | --- |
| Identity source | Principal mocked by the test | Real credentials in the HTTP request; server creates Authentication |
| Transport path | In-process mock Servlet/WebFlux exchange | HTTP request over a socket to an embedded server |

`MockMvc.with(httpBasic(...))` tests real password verification **without opening a socket**. `WebTestClient.bindToServer()` uses a real socket, yet if the client sends no credentials, `@WithMockUser` on the JUnit thread **does not supply identity** to the server. Never blur these two axes into a vague "real test" label.

## 3. API Map: Servlet ↔ Reactive

Use this lookup table before rewriting Java imports:

| Goal | MockMvc / Servlet | WebTestClient / Reactive Mock |
| --- | --- | --- |
| Send request | `mockMvc.perform(get("/x"))` | `client.get().uri("/x").exchange()` |
| Mock username | `.with(user("alice"))` | `client.mutateWith(mockUser("alice"))` |
| Mock role | `user("alice").roles("USER")` | `mockUser("alice").roles("USER")` |
| Mock authority | `user("alice").authorities(...)` | `mockUser("alice").authorities(...)` |
| Attach valid CSRF | `.with(csrf())` | `client.mutateWith(csrf())` |
| Mock JWT | `.with(jwt())` | `client.mutateWith(mockJwt())` |
| Mock opaque token | `.with(opaqueToken())` | `client.mutateWith(mockOpaqueToken())` |
| Mock OAuth2 login | `.with(oauth2Login())` | `client.mutateWith(mockOAuth2Login())` |
| Mock OIDC login | `.with(oidcLogin())` | `client.mutateWith(mockOidcLogin())` |
| Mock authorized OAuth2 client | `.with(oauth2Client("client-id"))` | `client.mutateWith(mockOAuth2Client("client-id"))` |
| HTTP Basic credentials | `.with(httpBasic("u", "p"))` | `.headers(h -> h.setBasicAuth("u", "p"))` |
| Real Bearer token | `.header("Authorization", "Bearer " + token)` | `.headers(h -> h.setBearerAuth(token))` |
| Assert status | `.andExpect(status().isForbidden())` | `.expectStatus().isForbidden()` |
| Assert string body | `.andExpect(content().string("x"))` | `.expectBody(String.class).isEqualTo("x")` |
| Assert JSON path | `.andExpect(jsonPath("$.user").value("alice"))` | `.expectBody().jsonPath("$.user").isEqualTo("alice")` |
| Assert header | `.andExpect(header().exists("X-Id"))` | `.expectHeader().exists("X-Id")` |

**Note:** this maps **testing intent**, not identical overloads or internal behavior for every helper. Across Spring Security major/minor versions, consult the Javadoc for the **exact resolved version** of `spring-security-test`, especially for JWT/OAuth2/OIDC mutators.

### 3.1. The Two Most Common Helper Classes

Servlet:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
~~~

Reactive:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
~~~

Both `csrf()` methods share the same name yet belong to **different packages**. The two `springSecurity()` setup helpers also belong to different classes:

- MockMvc: `org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity()`.
- WebFlux WebTestClient: `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity()`.

If a single file needs both same-named static methods, use fully qualified class names or split test classes by stack. Never resolve an ambiguous import by deleting the Security Test configurer.

## 4. Servlet Fixture: Endpoints and SecurityFilterChain

The example below targets a **Spring MVC Servlet application**. If your project uses WebFlux, treat this as the **migration source**, not beans to instantiate alongside the Reactive configuration in section 5.

### 4.1. Servlet Controller

~~~java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletDemoApi {

    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }

    @GetMapping("/api/private")
    Map<String, String> privateInfo(Authentication authentication) {
        return Map.of("user", authentication.getName());
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin";
    }

    @PostMapping("/api/notes")
    ResponseEntity<String> createNote() {
        return ResponseEntity.status(HttpStatus.CREATED)
                .body("created");
    }
}
~~~

### 4.2. Servlet Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class ServletDemoSecurity {

    @Bean
    SecurityFilterChain servletChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .requestMatchers("/api/private", "/api/notes")
                    .authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    UserDetailsService servletUsers() {
        return new InMemoryUserDetailsManager(
            User.withUsername("reader")
                .password("{noop}reader-password")
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password("{noop}admin-password")
                .roles("ADMIN")
                .build()
        );
    }
}
~~~

`{noop}` keeps the lesson fixture concise. Real environments need proper password encoders, secure secrets, and TLS. Do not disable CSRF: the exercise must distinguish `POST` with and without a token.

Typical dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

## 5. Reactive Fixture: Endpoints and SecurityWebFilterChain

When moving to WebFlux, controllers return `Mono` or `Flux`, and the security chain must change to the matching type. **Never use Servlet `SecurityFilterChain(HttpSecurity)` to secure WebFlux.**

### 5.1. WebFlux Controller

~~~java
import java.security.Principal;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveDemoApi {

    @GetMapping("/api/public")
    Mono<String> publicInfo() {
        return Mono.just("public");
    }

    @GetMapping("/api/private")
    Mono<Map<String, String>> privateInfo(Mono<Principal> principal) {
        return principal.map(p -> Map.of("user", p.getName()));
    }

    @GetMapping("/api/admin")
    Mono<String> admin() {
        return Mono.just("admin");
    }

    @PostMapping("/api/notes")
    Mono<ResponseEntity<String>> createNote() {
        return Mono.just(
            ResponseEntity.status(HttpStatus.CREATED).body("created"));
    }
}
~~~

The Reactive controller takes `Mono<Principal>` to read the principal inside the publisher. The Servlet version in section 4 injects `Authentication` directly. The HTTP status/body contract stays identical, while the execution model differs.

### 5.2. WebFlux Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class ReactiveDemoSecurity {

    @Bean
    SecurityWebFilterChain reactiveChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public").permitAll()
                .pathMatchers("/api/admin").hasRole("ADMIN")
                .pathMatchers("/api/private", "/api/notes")
                    .authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers() {
        UserDetails reader = User.withUsername("reader")
                .password("{noop}reader-password")
                .roles("USER")
                .build();
        UserDetails admin = User.withUsername("admin")
                .password("{noop}admin-password")
                .roles("ADMIN")
                .build();
        return new MapReactiveUserDetailsService(reader, admin);
    }
}
~~~

Reactive dependencies swap `spring-boot-starter-web` for `spring-boot-starter-webflux`:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

**Precondition:** the examples assume a Spring Boot application with `@SpringBootApplication` loading the matching controllers and security configuration. In a project containing both Spring MVC and WebFlux starters, Spring Boot may prefer Servlet; verify the active web application type before concluding Reactive tests are running.

## 6. Original MockMvc Suite: Executing Matrix M01–M07

On Servlet, `MockMvc` uses `RequestPostProcessor` to attach principals and CSRF. `@AutoConfigureMockMvc` configures the test client via Spring Boot; security filters must stay **enabled**. Never pass `addFilters = false` in tests meant to verify the security chain.

~~~java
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
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletSecurityMatrixTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    void m01_publicIsAvailable() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }

    @Test
    void m02_guestCannotReadPrivate() throws Exception {
        mockMvc.perform(get("/api/private"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void m03_mockUserCanReadPrivate() throws Exception {
        mockMvc.perform(get("/api/private")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.user").value("alice"));
    }

    @Test
    void m04_mockUserCannotReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void m05_mockAdminCanReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(user("bob").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin"));
    }

    @Test
    void m06_postWithoutCsrfIsForbidden() throws Exception {
        mockMvc.perform(post("/api/notes")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void m07_postWithCsrfIsCreated() throws Exception {
        mockMvc.perform(post("/api/notes")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(content().string("created"));
    }
}
~~~

**Interpreting results:** M03–M07 verify authorization and CSRF using **mock authentication**. M03 uses username `alice` even though the user store holds only `reader` and `admin`, and it still passes. Never claim "Alice's password was verified" from these results.

### 6.1. M06 Needs M07

If only M06 asserts `403`, the test would still pass even if the endpoint were broken by `denyAll`. M07 receiving `201` proves the same endpoint works **when authentication and CSRF are valid**. A negative/positive pair always isolates the root cause.

## 7. WebTestClient Suite: Equivalent Migration of M01–M07

In WebFlux, use `WebTestClient.bindToApplicationContext(...)` with `SecurityMockServerConfigurers.springSecurity()`. Do not invent a `.with(...)` method; use `.mutateWith(...)` on the security-configured test client.

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveSecurityMatrixTests {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void connect() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void m01_publicIsAvailable() {
        client.get().uri("/api/public")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("public");
    }

    @Test
    void m02_guestCannotReadPrivate() {
        client.get().uri("/api/private")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void m03_mockUserCanReadPrivate() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/api/private")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("alice");
    }

    @Test
    void m04_mockUserCannotReadAdmin() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void m05_mockAdminCanReadAdmin() {
        client.mutateWith(mockUser("bob").roles("ADMIN"))
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("admin");
    }

    @Test
    void m06_postWithoutCsrfIsForbidden() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/api/notes")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void m07_postWithCsrfIsCreated() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/api/notes")
            .exchange()
            .expectStatus().isCreated()
            .expectBody(String.class).isEqualTo("created");
    }
}
~~~

Each test constructs a request with its own identity. `client.mutateWith(...)` returns a mutated client; never share an ADMIN-mutated client across a whole class and inadvertently break guest/USER test independence.

### 7.1. API Changes You Cannot Skip

| Spot in M03 | Servlet | Reactive |
| --- | --- | --- |
| Build request | `perform(get("/api/private"))` | `get().uri("/api/private").exchange()` |
| Supply principal | `with(user("alice").roles("USER"))` | `mutateWith(mockUser("alice").roles("USER"))` |
| Assert status | `andExpect(status().isOk())` | `expectStatus().isOk()` |
| Check JSON path | `jsonPath("$.user").value("alice")` | `expectBody().jsonPath("$.user").isEqualTo("alice")` |
| Supply CSRF | `with(csrf())` | `mutateWith(csrf())` |
| Test server | Servlet mock pipeline | WebFlux mock exchange with `springSecurity()` |

If `client.mutateWith(mockUser(...))` fails to apply, check **binding and the application context** first. It requires a WebFlux mock client integrated with Spring Security Test; swapping static imports while forgetting `apply(springSecurity())` leaves the context improperly wired.

## 8. M08–M11: Migrating Real Authentication Without mockUser

To prove the user store and password verification work, **never use** `@WithMockUser` or `mockUser()` for these cases. Send username/password as HTTP Basic credentials so the server's filters and providers process them.

### 8.1. MockMvc: `httpBasic()` Builds the Authorization Header

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletBasicCredentialsTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    void m08_wrongPasswordIsRejected() throws Exception {
        mockMvc.perform(get("/api/private")
                .with(httpBasic("reader", "wrong-password")))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void m09_correctPasswordIsAccepted() throws Exception {
        mockMvc.perform(get("/api/private")
                .with(httpBasic("reader", "reader-password")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.user").value("reader"));
    }

    @Test
    void m10_readerCannotReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(httpBasic("reader", "reader-password")))
            .andExpect(status().isForbidden());
    }

    @Test
    void m11_adminCanReadAdmin() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(httpBasic("admin", "admin-password")))
            .andExpect(status().isOk());
    }
}
~~~

`httpBasic(...)` is a `RequestPostProcessor` creating an `Authorization: Basic ...` header, **not** a helper injecting a pre-authenticated `Authentication`. With the test context's real security filters and manager, wrong passwords are rejected while right ones resolve identity and authorities from `UserDetailsService`.

### 8.2. WebTestClient: `headers.setBasicAuth(...)`

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveBasicCredentialsTests {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void bind() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void m08_wrongPasswordIsRejected() {
        client.get().uri("/api/private")
            .headers(headers -> headers.setBasicAuth(
                "reader", "wrong-password"))
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void m09_correctPasswordIsAccepted() {
        client.get().uri("/api/private")
            .headers(headers -> headers.setBasicAuth(
                "reader", "reader-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("reader");
    }

    @Test
    void m10_readerCannotReadAdmin() {
        client.get().uri("/api/admin")
            .headers(headers -> headers.setBasicAuth(
                "reader", "reader-password"))
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void m11_adminCanReadAdmin() {
        client.get().uri("/api/admin")
            .headers(headers -> headers.setBasicAuth(
                "admin", "admin-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("admin");
    }
}
~~~

Here `MapReactiveUserDetailsService` and `ReactiveAuthenticationManager` (or the provider wired in the WebFlux test context) genuinely run on the Basic header. Yet `bindToApplicationContext` remains **mock WebFlux HTTP**, with no TCP connection.

### 8.3. Both Valid and Invalid Cases Matter

| If the System Breaks by | Wrong-Password Test Only | Right-Password Test Only | Both Tests |
| --- | --- | --- | --- |
| "Deny all" or provider rejects everything | Might still pass | Fails | Fails |
| "Allow all" or endpoint is `permitAll` | Fails | Might still pass | Fails |
| User store returns wrong authorities | Might miss it | Private still passes | Requires USER admin `403` and ADMIN `200` |

**M08–M11 are not translations of `mockUser()`.** They test **authentication from HTTP credentials**, complementing policy tests with mock principals. During migration, keep both groups rather than replacing all policy tests with real logins or vice versa.

## 9. Migrating Authority-Based Authorization Instead of Roles Alone

Suppose a business endpoint `GET /api/reports` requires `SCOPE_reports.read`. `roles` and `authorities` are not synonymous:

| Rule | Required Authority | Proper Mock Usage |
| --- | --- | --- |
| `hasRole('ADMIN')` | `ROLE_ADMIN` | `roles("ADMIN")` |
| `hasAuthority('SCOPE_reports.read')` | `SCOPE_reports.read` | `authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))` |
| `hasAuthority('REPORT_EXPORT')` | `REPORT_EXPORT` | `authorities(new SimpleGrantedAuthority("REPORT_EXPORT"))` |

Servlet:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

mockMvc.perform(get("/api/reports")
        .with(user("analyst").authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

client.mutateWith(mockUser("analyst").authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
      .get().uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
~~~

**Precondition:** these snippets belong to test contexts declaring `/api/reports` with `hasAuthority("SCOPE_reports.read")`. Do not drop them into the M01–M11 demo and assume the route exists: in that demo, `anyRequest().denyAll()` denies undeclared routes.

Also add a matching missing-scope case:

~~~java
// Servlet: principal has PROFILE_READ, lacks reports.read.
mockMvc.perform(get("/api/reports")
        .with(user("analyst").authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read"))))
    .andExpect(status().isForbidden());

// Reactive: same meaning.
client.mutateWith(mockUser("analyst").authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read")))
      .get().uri("/api/reports")
      .exchange()
      .expectStatus().isForbidden();
~~~

**Never write `roles("SCOPE_reports.read")`.** By default, `roles(...)` prepends `ROLE_`, producing an authority different from the `SCOPE_reports.read` required by policy.

## 10. JWT: Do Not Turn `jwt()` into a Fake Bearer Header

When migrating a Resource Server from Servlet to Reactive, tests typically have both **policy** and **token validation** goals. Keep them separate.

### 10.1. Policy Test — Mock JWT Principal

Servlet:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

mockMvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
~~~

Reactive:

~~~java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")))
      .get().uri("/api/reports")
      .exchange()
      .expectStatus().isOk();
~~~

Add a case with `SCOPE_profile.read` and without `SCOPE_reports.read`, expecting `403`.

**Precondition:** these run in matching Servlet or WebFlux Resource Server configurations exposing the endpoint and `SCOPE_reports.read` policy. Do not drop a JWT test into an HTTP Basic demo context and assume a decoder ran.

`jwt()` and `mockJwt()` inject a test-built `JwtAuthenticationToken`. They **do not pass JWS strings through a JWT decoder**; even if you set `exp` in the past, the helpers do not check expiration or signatures.

### 10.2. Validation Test — Real Signed Bearer JWS

When the requirement is "invalid-signature tokens are rejected", send a **real JWS**:

~~~java
// Servlet / MockMvc:
mockMvc.perform(get("/api/reports")
        .header("Authorization", "Bearer " + signedJws))
    .andExpect(status().isOk());
~~~

~~~java
// Reactive / WebTestClient:
client.get().uri("/api/reports")
      .headers(headers -> headers.setBearerAuth(signedJws))
      .exchange()
      .expectStatus().isOk();
~~~

In these snippets, `signedJws` must be signed by a test private key matching the public key trusted by the real `JwtDecoder` / `ReactiveJwtDecoder`. Never replace it with `"fake-jwt"`. Cover at least this matrix:

| Token / Claim | Goal | Common Expectation |
| --- | --- | --- |
| Valid JWS, sufficient scope | Decode + authorize | `200` |
| JWS with invalid signature | Decoder rejects | `401` |
| Expired JWS (past clock skew) | Timestamp validator rejects | `401` |
| JWS with wrong issuer/audience per policy | Claim validators reject | `401` |
| Valid JWS, missing scope | Authentication passes, authorization denies | `403` |

To verify converters mapping claims to authorities, test the converter directly. When `mockJwt().authorities(...)` injects authorities directly, it **bypasses the converter** and does not prove real `scope` mapping works.

## 11. OAuth2, OIDC, and Authorized Clients: Same Intent, Different Helpers

When an API requires an OAuth2 logged-in user principal:

~~~java
// Servlet:
mockMvc.perform(get("/api/me").with(oauth2Login()))
    .andExpect(status().isOk());

// Reactive:
client.mutateWith(mockOAuth2Login())
      .get().uri("/api/me").exchange()
      .expectStatus().isOk();
~~~

When code requires `OidcUser`:

~~~java
// Servlet:
mockMvc.perform(get("/api/me").with(oidcLogin()))
    .andExpect(status().isOk());

// Reactive:
client.mutateWith(mockOidcLogin())
      .get().uri("/api/me").exchange()
      .expectStatus().isOk();
~~~

When code needs an OAuth2 authorized client:

~~~java
// Servlet:
mockMvc.perform(get("/api/client-info")
        .with(oauth2Client("reports-client")))
    .andExpect(status().isOk());

// Reactive:
client.mutateWith(mockOAuth2Client("reports-client"))
      .get().uri("/api/client-info").exchange()
      .expectStatus().isOk();
~~~

**Preconditions:** these snippets belong in a **dedicated** context where `/api/me` or `/api/client-info` exists alongside required Spring Security OAuth2 dependencies/beans; those endpoints are outside the basic demo. Assert username, attributes, or response body per contract — a bare `200` is rarely enough to verify mapping.

| Meaning | Servlet | Reactive |
| --- | --- | --- |
| Post-login OAuth2 principal | `oauth2Login()` | `mockOAuth2Login()` |
| Post-login OIDC principal | `oidcLogin()` | `mockOidcLogin()` |
| Pre-populated authorized OAuth2 client | `oauth2Client(...)` | `mockOAuth2Client(...)` |
| Accessing SecurityContext | Servlet `SecurityContextHolder` | `ReactiveSecurityContextHolder` / Reactor Context |

**Shared limitation:** none of these helpers run authorization redirects, state/PKCE checks, `authorization_code` exchanges, ID token signature/nonce verification, or HTTP token grants. A migration translating `oauth2Login()` to `mockOAuth2Login()` preserves only **mock-principal tests**, without proving real OAuth2/OIDC flows work.

For protocol tests, use a test authorization server/IdP, real HTTP callback/token endpoints, cookies/sessions, and explicit assertions. Never populate an `OAuth2AuthorizedClient` directly and treat it as proof that the token endpoint received a request.

## 12. Method Security and Thread-Bound vs. Reactor Context Differences

When migration involves `@PreAuthorize`, changing HTTP helpers alone is not enough. Method security annotations must be enabled by Spring on the right stack:

- Servlet: typically `@EnableMethodSecurity` with proxied Spring beans.
- Reactive: `@EnableReactiveMethodSecurity`, services returning supported publishers like `Mono`/`Flux`, and context flowing through the Reactor pipeline.

Reactive example:

~~~java
@PreAuthorize("hasAuthority('REPORT_READ')")
public Mono<String> readReport() {
    return Mono.just("report");
}
~~~

Tests must actually **subscribe**:

~~~java
@Test
@WithMockUser(authorities = "REPORT_READ")
void authorizedCanReadReport() {
    StepVerifier.create(reportService.readReport())
            .expectNext("report")
            .verifyComplete();
}

@Test
@WithMockUser(authorities = "PROFILE_READ")
void unauthorizedCannotReadReport() {
    StepVerifier.create(reportService.readReport())
            .expectError(AccessDeniedException.class)
            .verify();
}
~~~

This test requires `reportService` to be a proxied Spring bean, an active Spring Security Test listener, and `reactor-test`. `assertNotNull(reportService.readReport())` is not equivalent: the publisher is never subscribed and authorization is never observed.

In WebFlux, `ReactiveSecurityContextHolder` uses the Reactor Context. Never inspect `SecurityContextHolder.getContext()` on the JUnit thread after `exchange()` to infer the Reactive server's principal. Nor does `@WithMockUser` on a test thread **cross an HTTP socket**.

## 13. Migrating to a Live HTTP Server: Do Not Use Mock-Server Mutators

To test network boundaries, use `RANDOM_PORT` and `bindToServer()`:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReactiveRealHttpTests {

    @LocalServerPort
    int port;

    WebTestClient http;

    @BeforeEach
    void connect() {
        http = WebTestClient.bindToServer()
                .baseUrl("http://localhost:" + port)
                .build();
    }

    @Test
    void basicCredentialsGoThroughHttpServer() {
        http.get().uri("/api/private")
            .headers(h -> h.setBasicAuth(
                "reader", "reader-password"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("reader");
    }

    @Test
    void missingCredentialsAreUnauthorized() {
        http.get().uri("/api/private")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

**Wrong scope:**

~~~java
// Do not use mock-server authentication configurer
// as a mechanism to pass identity to a real HTTP server.
http.mutateWith(mockUser("reader").roles("USER"))
    .get().uri("/api/private").exchange();
~~~

Depending on version and configurer, this either fails when applying the mutator or sends a request carrying no server-readable authentication. Never expect it to transmit username/password. `WebTestClient.bindToServer()` can call both **Servlet servers** and WebFlux servers, yet authentication requires sending real credentials, tokens, or cookies over HTTP.

### 13.1. CSRF Over Real HTTP Means Fetching and Submitting Tokens

In mock WebFlux, `.mutateWith(csrf())` populates a token for the test request. Over real HTTP, the client must:

1. Fetch the CSRF token via the application's mechanism (HTML/form, cookie, or app endpoint).
2. Retain the matching session cookie or CSRF cookie.
3. Send the token in the header/form field accepted by the application's request handler.
4. Forward the matching cookie/session and verify the response.

Never assume Spring Security automatically exposes `GET /csrf`. With form login, include login/cookie/redirect steps; with stateless JWTs, evaluate CSRF per threat model rather than disabling it blindly.

### 13.2. Transactions and Test Data

In `RANDOM_PORT` tests, the HTTP server executes on another thread and transaction. User rows inserted in an uncommitted test-managed transaction **may not be visible** in the server's user store. Seed committed fixtures and clean up explicitly, especially under parallel execution.

## 14. Automating the Matrix Without Hiding API Differences

You can represent the behavior matrix as a test table or plain scenario record:

~~~java
record SecurityScenario(
        String id,
        String method,
        String path,
        String identity,
        int expectedStatus) { }
~~~

Example data:

~~~java
List<SecurityScenario> scenarios = List.of(
    new SecurityScenario("M01", "GET", "/api/public", "guest", 200),
    new SecurityScenario("M02", "GET", "/api/private", "guest", 401),
    new SecurityScenario("M03", "GET", "/api/private", "USER", 200),
    new SecurityScenario("M04", "GET", "/api/admin", "USER", 403),
    new SecurityScenario("M05", "GET", "/api/admin", "ADMIN", 200)
);
~~~

This is **scenario data**, not a full test runner. Execution differs per stack:

- The Servlet adapter converts `identity="USER"` into `RequestPostProcessor user(...).roles("USER")`, calls `MockMvc.perform(...)`, and asserts via `andExpect(...)`.
- The Reactive adapter converts it into `mockUser(...).roles("USER")`, calls `WebTestClient.mutateWith(...)`, and asserts via `expectStatus(...)`.

Do not force both adapters to share a `RequestPostProcessor` type: WebTestClient mutators and MockMvc request post-processors have no common type contract. For security-critical tests, clear explicit test methods like M01–M11 are often easier to review than a sprawling abstraction full of `if/else` branches that obscure whether a request uses a mock principal or real credentials.

### 14.1. Two Columns for Reviewing Migrations

During PR review, maintain a tracking table:

| ID | Servlet Test | Reactive Test | Same Observation? |
| --- | --- | --- | --- |
| M01 | `m01_publicIsAvailable` | `m01_publicIsAvailable` | `200`, body `public` |
| M02 | `m02_guestCannotReadPrivate` | `m02_guestCannotReadPrivate` | `401` |
| M03 | `m03_mockUserCanReadPrivate` | `m03_mockUserCanReadPrivate` | `200`, username |
| M04 | `m04_mockUserCannotReadAdmin` | `m04_mockUserCannotReadAdmin` | `403` |
| M05 | `m05_mockAdminCanReadAdmin` | `m05_mockAdminCanReadAdmin` | `200`, body `admin` |
| M06 | `m06_postWithoutCsrfIsForbidden` | `m06_postWithoutCsrfIsForbidden` | `403` |
| M07 | `m07_postWithCsrfIsCreated` | `m07_postWithCsrfIsCreated` | `201`, body `created` |
| M08–M11 | Basic credentials tests | Reactive Basic credentials tests | `401/200/403/200` |

If `M05 ADMIN 200` exists without `M04 USER 403`, changing `hasRole("ADMIN")` to `permitAll()` goes unnoticed. If `M04 USER 403` exists without `M05 ADMIN 200`, a `denyAll()` bug passes for the wrong reason.

## 15. Troubleshooting Table After Migrating to WebTestClient

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `.with(user(...))` fails to compile | Servlet `RequestPostProcessor` does not work with WebTestClient | Use `.mutateWith(mockUser(...))` |
| `.mutateWith(jwt())` fails to compile | `jwt()` is a Servlet helper | Use Reactive `mockJwt()` |
| `springSecurity()` is ambiguous | Imported both Servlet and Reactive setup helpers | Pick the right class or qualify the call |
| `mockUser()` creates no identity | Missing `springSecurity()` or client not bound to WebFlux mock | Check `bindToApplicationContext` and `SecurityWebFilterChain` |
| `@WithMockUser` does not reach live HTTP | Test context does not cross socket | Send real Basic/Bearer/cookies |
| `@SpringBootTest(MOCK)` creates Servlet context | `spring-boot-starter-web` present, Boot picks MVC | Check web application type and dependencies |
| `MockMvcResultMatchers` missing in WebFlux tests | Servlet-only assertions | Use `expectStatus`, `expectBody`, `expectHeader` |
| USER receives `200` on admin | `hasRole` rule changed or bypassed | Inspect security chain; test USER 403 + ADMIN 200 |
| ADMIN `POST` receives `403` | Missing CSRF | Supply CSRF token on mock request; add control case |
| Guest receives `302` instead of `401` | Form login entry point | Check security config and `Location` |
| Valid Basic credentials still return `401` | Wrong user store/encoder/credentials | Test right/wrong passwords and inspect server auth |
| Mock JWT `200`, real Bearer `401` | Decoder/signature/issuer/expiry skipped by mock test | Test valid/invalid signed JWS with real decoder |
| OIDC principal cast error | Used `mockUser` instead of `mockOidcLogin` | Mock the right authentication/principal type |
| Reactive service test passes despite missing role | Forgot to subscribe, unproxied bean, or method security disabled | Use `StepVerifier`, verify `@EnableReactiveMethodSecurity` |
| Tests interfere by order | Shared mutated WebTestClient, session/cookie, or fixture | Isolate clients and fixtures per test |
| Live HTTP test misses newly seeded user | Fixture transaction not committed | Seed and commit before HTTP requests |

Never quick-fix failures with `.anyExchange().permitAll()`, disabling filters, or disabling CSRF. That makes tests pass by erasing the very policy the suite exists to protect.

## 16. Common Pitfalls That Make Migrations Look Green While Losing Coverage

### 16.1. Migrating Only Positive Cases

Keeping only ADMIN `200` without USER `403` and guest `401` leaves the authorization boundary unprotected. Changing a route to `permitAll()` would not fail any test.

### 16.2. Confusing CSRF `403` with Role `403`

For example, a `POST` test with a USER lacking role who **also lacks CSRF**. The `403` may come from the CSRF filter before role rules run. To prove missing role, supply valid CSRF in both `ROLE_USER` and `ROLE_ADMIN` cases and compare.

### 16.3. Replacing Real Signed JWS with `mockJwt()`

After migration, `mockJwt()` returning `200` does not prove `ReactiveJwtDecoder` accepts real tokens or rejects bad signatures. Keep decoder/validator tests with real signed Bearer JWS at the integration layer.

### 16.4. Converting Every Test to `RANDOM_PORT`

There is no need to turn every mock authorization test into a live HTTP server test. Doing so slows the suite and tempts authors to drop negative cases. Keep fast policy coverage on mock WebFlux, paired with targeted Basic/Bearer and live HTTP integration tests at network boundaries.

### 16.5. Asserting Only That `exchange()` Ran

~~~java
@Test
void weakTest() {
    client.get().uri("/api/admin").exchange();
}
~~~

This asserts neither status nor body. `exchange()` executes the request, **without replacing** `expectStatus()`. Explicit assertions are mandatory to detect relaxed or locked-out policies.

### 16.6. Asserting Only Test-Constructed Data

~~~java
@Test
void meaninglessTest() {
    var roles = List.of("ROLE_ADMIN");
    assertTrue(roles.contains("ROLE_ADMIN"));
}
~~~

This never enters the security chain. Even a test with `mockUser().roles("ADMIN")` checks only a mock principal unless it invokes a protected endpoint/service and asserts observable behavior.

## 17. CI Checklist for This Practice

After migrating stacks, a CI pipeline should verify:

1. **Dependency alignment:** `spring-security-test` matches the application's Spring Security version.
2. **Application type:** Reactive tests run in a WebFlux context, not merely having WebTestClient on the classpath.
3. **Test discovery:** JUnit Jupiter finds all M01–M11; none are skipped or disabled.
4. **Filter chain:** WebFlux setup loads `SecurityWebFilterChain`; Servlet baseline loads `SecurityFilterChain`.
5. **Assertions:** every test asserts relevant status, body/headers, or side effects.
6. **Negative cases:** guest, under-privileged USER, missing CSRF, wrong password, and invalid tokens (where applicable).
7. **Positive cases:** authorized role, valid CSRF, valid password, and valid tokens.
8. **Principal type:** users, JWTs, and OAuth2/OIDC are mocked with matching helpers and principal types.
9. **Transport:** socket-level integration tests send real credentials/cookies rather than mock configurers.
10. **Data isolation:** no shared mutable user fixtures, sessions/cookies, or clocks causing order-dependent tests.
11. **No disabled security:** never disable filters, CSRF, or flip `denyAll` to `permitAll` just to make a build green.
12. **Failure demonstration:** flipping `hasRole("ADMIN")` to `permitAll()` must fail M04; flipping to `denyAll()` must fail M05.

Example Gradle test invocation in a real project:

~~~bash
./gradlew test
~~~

This command is illustrative only; while authoring these Markdown lessons, **do not run Gradle/Python**. CI should archive test counts (run/skipped), failures, and relevant artifacts. "BUILD SUCCESSFUL" with zero executed security tests proves nothing about migration success.

## 18. Extension Exercises

### Exercise 1 — Migrate All Seven Mock Cases Cleanly

Rewrite M01–M07 from `MockMvc` to `WebTestClient`. Keep identical status and body assertions. For each case, note which Servlet request post-processor maps to which Reactive mutator, and mark cases using no mock identity.

### Exercise 2 — Prove `mockUser()` Does Not Check Passwords

Run a `mockUser("ghost")` test against `/api/private` and explain why it can return `200` even though `ghost` is absent from the user store. Then send Basic `ghost` with any password and assert `401`. Write separate conclusions for policy tests vs. authentication tests.

### Exercise 3 — Guard Authorization in Both Directions

On `/api/admin`, write USER `403` and ADMIN `200` tests on both stacks. Temporarily change `hasRole("ADMIN")` to `permitAll()` on an isolated practice branch and observe which test fails; revert the rule.

### Exercise 4 — Diagnose `403` on POST

Write a USER-with-CSRF-lacking-role test on an ADMIN-only endpoint, an ADMIN-with-CSRF allowed test, and an ADMIN-missing-CSRF denied test. Explain the independent causes of the two `403` responses.

### Exercise 5 — JWT and Scopes

For `/api/reports` requiring `SCOPE_reports.read`, write policy tests using `jwt()`/`mockJwt()` with valid and wrong scopes. Next, design real signed Bearer JWS decoder tests covering valid, bad-signature, and expired tokens.

### Exercise 6 — OIDC Principals and OAuth2 Token Exchange

Write Servlet `oidcLogin()` and Reactive `mockOidcLogin()` tests asserting body values from `OidcUser` rather than status alone. For OAuth2 Client, explain why `oauth2Client()`/`mockOAuth2Client()` does not prove the token endpoint received a POST, then design an integration test observing that request.

### Exercise 7 — Mock HTTP vs. Real HTTP

Run M08/M09 using `WebTestClient.bindToApplicationContext(...)` and then `bindToServer()` with `RANDOM_PORT`. Explain how both test the same authentication mechanism across different network boundaries. Do not pass `mockUser()` as socket credentials.

### Exercise 8 — Design Your CI Quality Gate

Build a tracking table for M01–M11 with columns for Servlet test, Reactive test, status, assertions, and purpose notes. Define CI failure conditions if M04/M05 are skipped, a test lacks assertions, or authentication integration tests are replaced by a mocked decoder.

## 19. Self-Assessment Checklist

- [ ] Defined a framework-agnostic requirements matrix before changing code.
- [ ] Distinguished `SecurityMockMvcRequestPostProcessors` from `SecurityMockServerConfigurers`.
- [ ] WebFlux tests bind `WebTestClient` to the mock application context with `springSecurity()`.
- [ ] Verified the stack-appropriate security chain is loaded without disabling filters.
- [ ] Preserved all M01–M11 cases or documented intentional changes.
- [ ] Retained guest, under-privileged USER, authorized ADMIN, and missing/valid CSRF cases.
- [ ] Did not confuse `roles("ADMIN")` with `authorities("SCOPE_...")`.
- [ ] Basic credential tests send real headers rather than using `mockUser()` for passwords.
- [ ] Every `200` includes body assertions or behavioral evidence where relevant.
- [ ] Mock JWT tests are classified as policy tests, not token validation tests.
- [ ] When using OAuth2/OIDC, principal types and helper boundaries are properly scoped.
- [ ] Reactive method security tests include a subscriber/`StepVerifier` to verify outcomes.
- [ ] `RANDOM_PORT` tests send real credentials/tokens/cookies over HTTP without pushing test `SecurityContext` across sockets.
- [ ] Fixtures, cookies, and transactions are isolated for CI and parallel runs.
- [ ] CI enforces test discovery, reports skipped/failed tests, and checks allow/deny pairs for key policies.

## 20. Conclusion

Successfully migrating a Spring Security Test suite from `MockMvc` to `WebTestClient` means **preserving the verified security behavior**, not just renaming API calls. On Servlet, request post-processors like `user()` and `csrf()` are applied via `with(...)`. On Reactive mock WebFlux, use `mockUser()`, `csrf()`, and `mutateWith(...)` alongside `springSecurity()`.

Mock-principal tests verify **post-authentication policies**; HTTP Basic/Bearer tests verify **authentication mechanisms**; `bindToServer()` adds verification of the **HTTP network boundary**. These three verdicts complement each other and are never interchangeable.

A trustworthy migrated suite retains both **allow and deny cases**: guest `401`, USER `403`, ADMIN `200`, POST without/with CSRF `403/201`, and wrong/right password `401/200`. From that foundation, layer in JWT/OAuth2/OIDC and method-security scenarios matching your project's real mechanisms.

## 21. References

- [Spring Security — Servlet MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): configuring Spring Security for MockMvc.
- [Spring Security — Servlet MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `user()`, `httpBasic()`, and mock contexts.
- [Spring Security — Servlet MockMvc OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()`, `oauth2Login()`, `oidcLogin()`, `oauth2Client()`.
- [Spring Security — Reactive Web Test Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `WebTestClient` and `springSecurity()`.
- [Spring Security — Reactive Authentication Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and authentication helpers.
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `csrf()` on mock WebFlux.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()`.
- [Spring Security — Reactive Method Testing](https://docs.spring.io/spring-security/reference/reactive/test/method.html): method security and `StepVerifier`.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): `bindToApplicationContext()`, `bindToServer()`, and assertions.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `@AutoConfigureMockMvc`, and `RANDOM_PORT`.
