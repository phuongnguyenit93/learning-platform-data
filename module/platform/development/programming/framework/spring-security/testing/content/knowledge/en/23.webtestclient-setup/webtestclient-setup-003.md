# SecurityWebFilterChain and Reactive Security Infrastructure

## 1. Why Must You Understand SecurityWebFilterChain When Setting Up WebTestClient?

Consider a WebFlux application with the following APIs:

- `GET /public/ping` is open to everyone.
- `GET /api/notes` is for authenticated users.
- `GET /api/admin` is only for the `ADMIN` role.
- `POST /api/notes` requires the `WRITER` role and a valid CSRF token when CSRF policy is enabled.

A test that calls a controller directly might receive HTTP 200 on every endpoint, even though the production application would return 401 or 403. The reason is that the controller may not have been invoked through the **Spring Security WebFilter chain**. To verify the actual HTTP security layer, the test must attach the right `SecurityWebFilterChain` to the `WebTestClient` infrastructure.

This lesson belongs to the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module: using `spring-security-test` to verify authentication, authorization, and HTTP protection in Servlet and Reactive applications. This section focuses on **Reactive/WebFlux**, using `SecurityWebFilterChain`, `ServerHttpSecurity`, `WebTestClient`, and `SecurityMockServerConfigurers`. Servlet APIs such as `HttpSecurity`, `SecurityFilterChain`, or `MockMvc` have corresponding mechanisms but cannot directly replace the Reactive classes.

After this lesson, you will be able to:

1. Describe how `WebFilterChainProxy` selects a `SecurityWebFilterChain` and executes security WebFilters.
2. Configure `permitAll`, `authenticated`, `hasRole`, HTTP Basic, and CSRF rules in `ServerHttpSecurity`.
3. Attach `springSecurity()` to `WebTestClient.bindToApplicationContext(...)` to run HTTP tests with real filters.
4. Use `mockUser()` or `@WithMockUser` to test 401, 403, allowed access, and the Reactive security context.
5. Distinguish `bindToController`, `bindToApplicationContext`, and `bindToServer`; avoid tests that give the illusion a SecurityFilterChain ran.
6. Recognize when `mockJwt()`, `mockOAuth2Login()`, `mockOidcLogin()`, and integration tests with real tokens/identity providers are needed.

## 2. WebFlux Security Architecture: WebFilter, SecurityWebFilterChain, and Reactor Context

In Servlet, Spring Security works with `Filter` and `HttpServletRequest`. In WebFlux, HTTP requests pass through `WebFilter` instances handling `ServerWebExchange` and asynchronous `Mono`/`Flux`-based APIs.

```mermaid
flowchart TD
    A["WebTestClient / HTTP client"] --> B["WebFlux WebHandler"]
    B --> C["Spring Security WebFilterChainProxy"]
    C --> D{"Which SecurityWebFilterChain matches?"}
    D --> E["Security WebFilters in order"]
    E --> F["Authentication / SecurityContext"]
    E --> G["CSRF / Exception translation"]
    E --> H["AuthorizationWebFilter"]
    H --> I{"Allowed?"}
    I -- "Yes" --> J["Controller / Handler"]
    I -- "No" --> K["AuthenticationEntryPoint / AccessDeniedHandler"]
    F --> L["Reactor Context"]
    L --> J
```

Key roles:

| Component | Responsibility | What to Watch in Tests |
| --- | --- | --- |
| `SecurityWebFilterChain` | Collection of security WebFilters and rules applied to a group of exchanges | Select the right chain by path/matcher; do not test only the controller |
| `WebFilterChainProxy` | Finds the matching chain and executes security filters | Must be present in the test setup with Spring Security attached |
| `ServerHttpSecurity` | DSL to configure authentication, authorization, CSRF, headers, OAuth2, etc. | Used instead of Servlet's `HttpSecurity` |
| `AuthenticationWebFilter` and related filters | Reads credentials, authenticates, builds `Authentication` | Mock tests skip some real authentication steps depending on the mutator |
| `ServerSecurityContextRepository` | Loads/saves `SecurityContext` when configured appropriately | Do not assume every request saves to a session |
| `ReactiveSecurityContextHolder` | Accesses `SecurityContext` via Reactor Context | Do not rely on `ThreadLocal` across worker threads |
| `AuthorizationWebFilter` | Enforces HTTP protection rules | Test both allowed and denied cases |
| `ServerAuthenticationEntryPoint` / `ServerAccessDeniedHandler` | Translates authentication/authorization failures into HTTP responses | Returns 401, 403, or redirect depending on the mechanism |

WebFlux often processes a request across multiple threads during the lifecycle of a reactive pipeline. Therefore, **you should not read identity from a ThreadLocal-based `SecurityContextHolder` and assume it will be present on every thread**. Spring Security integrates `SecurityContext` into the **Reactor Context**, read via `ReactiveSecurityContextHolder.getContext()`; this is the foundation of reactive method security.

### 2.1. Path of a Test Request

```mermaid
sequenceDiagram
    participant T as JUnit + WebTestClient
    participant W as Security WebFilters
    participant R as Reactor Context
    participant C as Controller
    T->>W: GET /api/notes
    W->>W: Find chain, obtain Authentication
    W->>R: Put SecurityContext into reactive context
    W->>W: Check access permissions
    alt Authorized
        W->>C: Forward request
        C->>R: Access Authentication if needed
        C-->>T: 200 OK
    else Unauthenticated or unauthorized
        W-->>T: 401/403/redirect per configuration
    end
```

The goal of a security test is to pass through **W** in the diagram above. If you create `WebTestClient.bindToController(new Controller())` without fully attaching Spring Security, the controller may still work, but that test does not prove the HTTP security policy.

## 3. Library Configuration and Version Selection

With Spring Boot 3.x, a WebFlux application using Gradle typically needs:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

With Spring Boot 4.x, in addition to the application dependencies, you can use test starters split by capability:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-webflux-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

In the examples, the project should use **Spring Boot's BOM and dependency management plugin** so Spring Framework, Spring Security, and test modules remain compatible. Do not mix arbitrary major versions. Note the annotation package differences:

| Tool | Spring Boot 3.x | Spring Boot 4.x |
| --- | --- | --- |
| `@WebFluxTest` | `org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest` | `org.springframework.boot.webflux.test.autoconfigure.WebFluxTest` |
| `@AutoConfigureWebTestClient` | `org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient` | `org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient` |
| `WebTestClient` | `org.springframework.test.web.reactive.server.WebTestClient` | Same API on the Spring Framework side |
| `springSecurity()`, `mockUser()` | `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers` | Same spring-security-test API group |

To keep the main code less dependent on Boot test packages, below we use **Spring Test + JUnit Jupiter** with `@SpringJUnitConfig` and build `WebTestClient` explicitly from `ApplicationContext`. In a real Boot project, you can also use `@SpringBootTest` or `@WebFluxTest`, but ensure the context actually loads the security configuration.

If a project adds both the MVC and WebFlux starters, Spring Boot may prioritize the Servlet application according to its web application type detection mechanism. When you want to test Reactive, ensure you are running a **ReactiveApplicationContext** or configure `spring.main.web-application-type=reactive` in the corresponding test context.

## 4. Building a Sample SecurityWebFilterChain

First, create a Reactive security configuration using only HTTP Basic so 401/403 results in tests are clear. For POST, **keep CSRF protection enabled** to test token enforcement properly.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/public/ping")
                    .permitAll()
                .pathMatchers(HttpMethod.GET, "/api/admin")
                    .hasRole("ADMIN")
                .pathMatchers(HttpMethod.POST, "/api/notes")
                    .hasRole("WRITER")
                .pathMatchers("/api/**")
                    .authenticated()
                .anyExchange()
                    .denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .csrf(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService users() {
        UserDetails reader = User.withUsername("alice")
            .password("{noop}secret")
            .roles("READER")
            .build();

        UserDetails writer = User.withUsername("bob")
            .password("{noop}secret")
            .roles("WRITER")
            .build();

        UserDetails admin = User.withUsername("root")
            .password("{noop}secret")
            .roles("ADMIN")
            .build();

        return new MapReactiveUserDetailsService(reader, writer, admin);
    }
}
```

**Configuration explanation:**

- `@EnableWebFluxSecurity` enables the Reactive web security infrastructure.
- `ServerHttpSecurity` is the DSL that builds `SecurityWebFilterChain`. `authorizeExchange` describes authorization of HTTP exchanges by path and method.
- Matcher order matters: specific rules for `/api/admin` and POST `/api/notes` must be evaluated before `/api/**`.
- `hasRole("ADMIN")` by default corresponds to checking authority `ROLE_ADMIN`; `mockUser().roles("ADMIN")` creates this authority.
- `httpBasic` authenticates using the `Authorization: Basic ...` header and illustrates 401 when credentials are missing.
- `formLogin(form -> form.disable())` makes clear that the API example does not use a redirect flow to a login page.
- `csrf(Customizer.withDefaults())` keeps CSRF enabled; POST without a valid CSRF token is rejected.
- `anyExchange().denyAll()` locks down paths not declared in the example.

The `{noop}` passwords and in-memory users are only for demonstration. Production applications must store properly encoded passwords and define security policies matching their real authentication architecture.

### 4.1. Expected Rules Table

| Request | Caller | CSRF | Expected Result |
| --- | --- | --- | --- |
| `GET /public/ping` | Anonymous | Not needed | 200 |
| `GET /api/notes` | Anonymous | Not needed | 401 via HTTP Basic entry point |
| `GET /api/notes` | `ROLE_READER` | Not needed | 200 |
| `GET /api/admin` | `ROLE_READER` | Not needed | 403 |
| `GET /api/admin` | `ROLE_ADMIN` | Not needed | 200 |
| `POST /api/notes` | `ROLE_WRITER` | Missing | 403 due to CSRF |
| `POST /api/notes` | `ROLE_WRITER` | Valid | 200 |
| `GET /unknown` | Any | Not needed | 403 for authenticated requests, or another response per entry point if anonymous |

Verify each expectation in tests. Note that for undefined endpoints, the routing layer may return 404 after passing through the security layer; therefore, only assert status codes reflecting **the policy you configured and endpoints that actually exist**.

## 5. Reactive Controller for Testing

The following simple controller provides endpoints and one endpoint that reads identity from the Reactor Context:

```java
import org.springframework.http.MediaType;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class NotesController {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/api/notes")
    Mono<String> notes() {
        return Mono.just("notes");
    }

    @GetMapping("/api/admin")
    Mono<String> admin() {
        return Mono.just("admin-only");
    }

    @PostMapping(path = "/api/notes", consumes = MediaType.TEXT_PLAIN_VALUE)
    Mono<String> addNote(@RequestBody String note) {
        return Mono.just("saved:" + note);
    }

    @GetMapping("/api/whoami")
    Mono<String> whoAmI() {
        return ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication().getName());
    }
}
```

`whoAmI()` retrieves the authenticated user through `ReactiveSecurityContextHolder` in the reactive pipeline. It is a useful test case to verify that `SecurityContext` is properly populated in the Reactor Context; in the example, `/api/whoami` is protected so anonymous requests cannot reach the controller.

## 6. Setting Up WebTestClient to Run the Real SecurityWebFilterChain

Add WebFlux infrastructure and the Spring test context:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
class WebFluxInfrastructureConfig {
}
```

Next, create the test class using JUnit 5:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringJUnitConfig(classes = {
    WebFluxInfrastructureConfig.class,
    ReactiveSecurityConfig.class,
    NotesController.class
})
class ReactiveSecurityWebTestClientTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void publicEndpointIsAccessibleToAnonymous() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void protectedEndpointRejectsAnonymous() {
        client.get().uri("/api/notes")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void mockReaderCanReadNotes() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .get().uri("/api/notes")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("notes");
    }

    @Test
    void readerCannotCallAdmin() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void adminCanCallAdmin() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
            .get().uri("/api/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("admin-only");
    }

    @Test
    void writerWithoutCsrfIsRejected() {
        client.mutateWith(mockUser("bob").roles("WRITER"))
            .post().uri("/api/notes")
            .contentType(MediaType.TEXT_PLAIN)
            .bodyValue("draft")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void writerWithCsrfCanCreateNote() {
        client.mutateWith(mockUser("bob").roles("WRITER"))
            .mutateWith(csrf())
            .post().uri("/api/notes")
            .contentType(MediaType.TEXT_PLAIN)
            .bodyValue("draft")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("saved:draft");
    }

    @Test
    void reactiveContextContainsMockPrincipal() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .get().uri("/api/whoami")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");
    }
}
```

Key point in the setup:

```java
WebTestClient.bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

`bindToApplicationContext` uses the WebFlux `ApplicationContext` instead of instantiating only a standalone controller. `apply(springSecurity())` attaches Spring Security Test support so WebFilters and security mutators participate in simulated requests. `configureClient()` allows configuring additional client properties such as timeouts, default headers, and client filters. This combination is described in the official `spring-security-test` documentation.

**Why is the anonymous test important?** If you forget to install the security chain, `mockReaderCanReadNotes` can still return 200 because the endpoint does not check permissions itself. However, `protectedEndpointRejectsAnonymous` will fail if `GET /api/notes` is publicly accessible. Therefore, your test suite should always include at least one assertion that **anonymous is blocked**, one assertion that **an authorized user is allowed**, and one assertion that **an insufficiently privileged user is denied**.

### 6.1. Which Test Actually Verifies the Password?

Tests with `mutateWith(mockUser(...))` inject a mock Authentication directly into the simulated request. They **do not** invoke `ReactiveAuthenticationManager` to check passwords. To verify HTTP Basic configuration with `MapReactiveUserDetailsService`, send credentials over HTTP:

```java
client.get().uri("/api/notes")
    .headers(headers -> headers.setBasicAuth("alice", "secret"))
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("notes");

client.get().uri("/api/notes")
    .headers(headers -> headers.setBasicAuth("alice", "wrong"))
    .exchange()
    .expectStatus().isUnauthorized();
```

Because the request goes through the `SecurityWebFilterChain` configured with `httpBasic`, these two cases verify the authentication path from the Basic header to `ReactiveUserDetailsService` in the sample context. Use only test credentials and test environments; when sending HTTP Basic over a real network, HTTPS must be used.

## 7. Distinguishing Authentication, Authorization, and CSRF by Status

Three concepts often lead to wrong explanations if you only read the HTTP status:

| Question | Component Usually Deciding | Example |
| --- | --- | --- |
| Is the caller authenticated? | Authentication filters + entry point | Protected GET without credentials returns 401 on a Basic API |
| Does the caller have permission to access? | Authorization rules | Authenticated reader calling admin returns 403 |
| Does the state-changing request have a valid CSRF token? | CSRF WebFilter | Writer with role sending POST without token gets 403 |

You cannot conclude **every 403 is due to a missing role**. A POST missing a CSRF token also typically returns 403, even when `Authentication` already has sufficient permissions. To isolate the cause, write tests with the same user and payload, varying only the presence of the CSRF token.

Conversely, for an application configured with form login, an anonymous user may be redirected to the login page instead of 401. For a resource server using Bearer tokens, unauthenticated requests are usually handled by the Bearer token entry point, possibly with a `WWW-Authenticate` header. **Test expectations must derive from the application's actual security policy**.

### 7.1. Why Should You Not Disable CSRF Just to Make Tests Pass?

Spring Security Reactive provides CSRF protection for requests matching the policy. `spring-security-test`'s `csrf()` adds a valid token to simulated requests:

```java
client.mutateWith(mockUser("bob").roles("WRITER"))
    .mutateWith(csrf())
    .post().uri("/api/notes")
    .contentType(MediaType.TEXT_PLAIN)
    .bodyValue("new note")
    .exchange()
    .expectStatus().isOk();
```

If a real API uses bearer tokens in headers and does not rely on credentials automatically sent by browsers, the application may design a different CSRF policy. However, choosing to disable or scope CSRF should be based on the authentication model and real threats, **not by adding `csrf(csrf -> csrf.disable())` simply because a POST test returned 403**.

## 8. SecurityContext in Reactor and Reactive Method Security

In Reactive code, operators processing data may execute on different schedulers. Retrieve identity using:

```java
Mono<String> currentUserName =
    ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
```

This snippet only produces a result if the Reactor Context at subscription time contains a `SecurityContext`, for example when the request was authenticated by Spring Security or when a test explicitly sets the context. Do not use `ThreadLocal` to pass identity across pipeline stages and assume every operator will see the same value.

A pure Reactor test without HTTP can also demonstrate attaching an Authentication:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveContextTest {

    @Test
    void contextCarriesAuthentication() {
        Authentication auth = new TestingAuthenticationToken(
            "alice", "unused", "ROLE_READER");

        Mono<String> name = ReactiveSecurityContextHolder.getContext()
            .map(context -> context.getAuthentication().getName())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(auth));

        StepVerifier.create(name)
            .expectNext("alice")
            .verifyComplete();
    }
}
```

The example uses `StepVerifier` from the `io.projectreactor:reactor-test` test dependency. It proves how to attach and read the Reactive context, **not an HTTP test running `SecurityWebFilterChain`**. The `reactiveContextContainsMockPrincipal` test in section 6 places that logic in the request path with WebFilters.

If the application uses `@PreAuthorize` or `@PostAuthorize` on a Reactive service, enable `@EnableReactiveMethodSecurity` in the appropriate configuration and write tests against **the Spring-proxied bean**, for example:

```java
@Service
class AuditService {
    @PreAuthorize("hasRole('AUDITOR')")
    Mono<String> readAudit() {
        return Mono.just("audit");
    }
}
```

Method security relies on the Reactive SecurityContext; for methods returning `Mono`/`Flux`, the authorization decision is integrated into the reactive pipeline. A test that simply calls `new AuditService().readAudit()` bypasses the proxy and does not prove `@PreAuthorize` works. Load the bean into a context with `@EnableReactiveMethodSecurity`, then run tests with and without `ROLE_AUDITOR`.

## 9. Three Ways to Set Up WebTestClient and Verification Scope

`WebTestClient` can test WebFlux with a mock server or by connecting to a real server. Choosing how to create the client determines the depth of verification:

| Creation Method | Participating Infrastructure | Suitable for Testing SecurityWebFilterChain? |
| --- | --- | --- |
| `bindToController(new NotesController())` | Provided controller and WebFlux infrastructure created by the test builder | Does not automatically include the application's security chain |
| `bindToApplicationContext(context).apply(springSecurity())` | Beans from the WebFlux context and security test support | **Yes**, if the context loads the right config/chain |
| `bindToServer().baseUrl("https://...")` | Running real HTTP server | **Yes**, if the server runs with the real security config and the client sends real credentials |

### 9.1. Bind to controller: good for handler logic, insufficient for HTTP security

```java
WebTestClient controllerOnly =
    WebTestClient.bindToController(new NotesController()).build();

// Easily returns 200 on /api/notes even though Spring Security is not in the setup.
controllerOnly.get().uri("/api/notes")
    .exchange()
    .expectStatus().isOk();
```

This is a valid controller test, but not evidence that anonymous users are allowed to access `/api/notes` on a real server. To test web security, load `SecurityWebFilterChain` and apply `springSecurity()`, or use a real server.

### 9.2. Bind to application context: primary choice for fast security integration tests

```java
WebTestClient secured = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(springSecurity())
    .configureClient()
    .build();
```

Here, no TCP port needs to be opened; requests and responses are simulated through the WebFlux stack. Most authentication/authorization tests for the filter chain should start at this layer because it is fast and network-independent.

### 9.3. Bind to live server: use real HTTP credentials

```java
WebTestClient liveClient = WebTestClient
    .bindToServer()
    .baseUrl("https://localhost:8443")
    .build();

liveClient.get().uri("/api/notes")
    .headers(headers -> headers.setBasicAuth("alice", "secret"))
    .exchange()
    .expectStatus().isOk();
```

When connecting to a real server, **do not treat `mutateWith(mockUser())` as a way to send Authentication to a remote server**. `spring-security-test` mutators target mock server infrastructure; a live server does not receive the test process's fake Reactor SecurityContext. Against a live server, send Basic credentials, bearer tokens, or real cookies according to the protocol in use. If the test server's TLS/certificate requires custom configuration, configure the client safely rather than unconditionally disabling certificate verification.

## 10. Spring Boot Test Slices and Differences Between Reactive and Servlet Applications

In Spring Boot projects, two common test styles are:

**Full application context test**:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive")
@AutoConfigureWebTestClient
class FullReactiveSecurityTest {
    @Autowired WebTestClient client;
}
```

`@AutoConfigureWebTestClient` creates a `WebTestClient` for the WebFlux application without a network server. The project must have Spring Security and the real `SecurityWebFilterChain` loaded into the context. Annotation imports depend on Spring Boot 3 or 4 per the table in section 3.

**Test slice for a WebFlux controller**:

```java
@WebFluxTest(controllers = NotesController.class)
@Import(ReactiveSecurityConfig.class)
class NotesControllerSliceTest {
    @Autowired WebTestClient client;
}
```

`@WebFluxTest` scans only the subset of beans needed for controllers. Custom `@Configuration`/`@Service` beans may not be scanned automatically. Specifically, to test the **application's security chain**, import the config containing `SecurityWebFilterChain` or use the full application context. If the controller depends on services, provide real beans or appropriate mocks in the test.

**Comparison with Servlet:**

| Servlet (Spring MVC) | Reactive (Spring WebFlux) |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| Servlet `FilterChainProxy` | Reactive `WebFilterChainProxy` |
| `HttpServletRequest` | `ServerWebExchange` |
| Thread-local `SecurityContextHolder` | `ReactiveSecurityContextHolder` with Reactor Context |
| `MockMvc` and `springSecurity()` for MockMvc | `WebTestClient` and `SecurityMockServerConfigurers.springSecurity()` |
| `with(user("alice"))` | `mutateWith(mockUser("alice"))` |
| `with(csrf())` | `mutateWith(csrf())` |

`WebTestClient` can also test some Spring MVC applications, but the WebFlux Security test support shown here is for the **Reactive WebFilter chain**. If the actual application is Servlet-based, verify it with the corresponding tools and chain.

## 11. Multiple SecurityWebFilterChains: Matchers and Priority Order

An application may have multiple chains: `/api/**` using bearer JWT, and `/portal/**` using form login. Spring Security **selects one matching chain for a request** based on `securityMatcher` and `@Order`; chains do not automatically merge policies.

Configuration outline example:

```java
import org.springframework.core.annotation.Order;
import org.springframework.security.web.server.util.matcher
    .PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/**"))
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain fallbackChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .anyExchange().denyAll())
        .build();
}
```

This is a standalone example illustrating **matcher/order**; do not drop these two beans unchanged into the single-chain setup in section 4 expecting the policy and routes to stay the same. When multiple chains exist, verify:

1. `/api/items` matches the priority-1 API chain.
2. `/portal/home` does not match `/api/**`, so it falls through to fallback.
3. Paths matching no chain may be unprotected by the declared chains; include a catch-all chain with an intentional policy.
4. A chain without a properly configured matcher placed too early can accidentally catch all requests, preventing subsequent chains from ever being used.
5. Separate tests for each HTTP method/path that actually exists, rather than merely asserting that beans are created.

When multiple chains use different authentication mechanisms, add assertions on status and `WWW-Authenticate` or the corresponding redirect. For example, an API endpoint using a bearer resource server may require 401 and a Bearer challenge, whereas a browser portal may redirect to login.

## 12. Using SecurityMockServerConfigurers with the Right Principal Type

`spring-security-test` supports several mock Authentication types. The choice depends on what kind of principal the endpoint protection code expects:

| Mutator / Annotation | Testing Purpose | Limitations |
| --- | --- | --- |
| `mockUser()` | Username + authorities/roles for HTTP authorization | Does not verify passwords |
| `@WithMockUser` | Sets a mock user via annotation on a test | Does not run real login |
| `mockJwt()` | Mock JWT authentication for a Reactive resource server | Does not verify JWT signature/JWKs/issuer |
| `mockOAuth2Login()` | Mock OAuth2 login principal | Does not run authorization code exchange |
| `mockOidcLogin()` | Mock OIDC principal + ID Token/UserInfo | Does not verify ID Token from IdP |
| `mockOpaqueToken()` | Principal from a mock opaque bearer token | Does not call introspection endpoint |
| `csrf()` | Valid mock CSRF token in a mock request | Does not replace browser/session/CSRF integration tests |

Example endpoint requiring a bearer JWT with authority `SCOPE_docs.read` (assuming a Reactive Resource Server is configured):

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt().authorities(
        new SimpleGrantedAuthority("SCOPE_docs.read")))
    .get().uri("/api/docs")
    .exchange()
    .expectStatus().isOk();
```

Do not run this JWT snippet verbatim against the `NotesController`/`ReactiveSecurityConfig` using HTTP Basic in section 4: the JWT example needs its own routes, beans, and resource-server policy. Moreover, setting authorities directly on a mock only tests **the authorization decision given already-constructed authorities**; to test how the application converts claims into authorities, test the actual converter or corresponding integration flow.

With OIDC, a controller taking `@AuthenticationPrincipal OidcUser` needs `mockOidcLogin()` or an OIDC-typed principal. `@WithMockUser` only creates a username/password-style principal and will not automatically provide an `OidcIdToken`.

## 13. Diagnostic Techniques When WebFlux Security Tests Fail

### 13.1. HTTP test returns 200 even though anonymous should be blocked

Check whether you are using `bindToController`, whether the context loads `SecurityWebFilterChain` and `@EnableWebFluxSecurity`, whether `apply(springSecurity())` was called in manual setup, and whether the request matches the path/matcher. If using `@WebFluxTest`, import the custom security config into the slice.

### 13.2. 401 instead of 403

401 typically occurs when the server requires authentication and no valid Authentication is present under HTTP Basic/Bearer mechanisms. 403 typically means the user is authenticated but lacks permissions, or is missing a CSRF token. With a form-login entry point, you may receive a redirect. Check the status together with challenge headers, redirects, and Authentication type against the policy.

### 13.3. POST returns 403 even though `mockUser()` has the right role

Check CSRF first. For POST, PUT, PATCH, and DELETE, if the app keeps CSRF protection enabled, add `mutateWith(csrf())` in the valid test. Write an additional test without CSRF and assert it is rejected.

### 13.4. `ReactiveSecurityContextHolder.getContext()` returns empty

Check whether the pipeline is subscribed in the right context; whether code manually splits flows with `subscribe()`, calls blocking code, or creates a new execution context without propagating Reactor Context. In HTTP tests, verify that `springSecurity()` and `mockUser()` are applied together on `WebTestClient`.

### 13.5. `@PreAuthorize` has no effect

Check `@EnableReactiveMethodSecurity` and whether the service is a Spring-managed bean/proxy. Calling `new Service()` directly bypasses the proxy. Ensure tests verify Reactive methods returning `Mono`/`Flux` rather than looking only at HTTP filter rules.

### 13.6. Test runs Servlet even though you thought it was running WebFlux

Check dependencies and web application type. If the project includes both MVC and WebFlux, Boot may choose a Servlet app. `MockMvc` uses the Servlet security chain; `SecurityWebFilterChain` uses WebFlux. Do not randomly fix tests by renaming the client without identifying the actual infrastructure.

### 13.7. Too many overlapping matchers

A `pathMatchers("/api/**").permitAll()` rule placed before `/api/admin` can leave admin unprotected contrary to expectations. Create a route table and test each role/path; specifically test both anonymous and insufficiently privileged users.

### 13.8. Mock JWT/OIDC succeeds but real login fails

Mock auth does not verify JWT signatures, token endpoints, OIDC discovery, issuer, audience, or IdP sessions. Integration tests with a controllable mock authorization server or real integration environment are needed to verify those steps.

## 14. Practice Exercises and Test Matrix

### 14.1. Minimum Matrix to Complete

| Test | Setup | Key Assertion |
| --- | --- | --- |
| Public | Anonymous GET `/public/ping` | 200, body `pong` |
| Anonymous denied | GET `/api/notes` without auth | 401 per HTTP Basic config |
| Authorized | `mockUser` reader GET notes | 200 |
| Insufficient privilege | `mockUser` reader GET admin | 403 |
| Authorized admin | `mockUser` admin GET admin | 200 |
| Missing CSRF | Writer POST notes without CSRF | 403 |
| With CSRF | Writer POST notes + `csrf()` | 200 and expected body |
| Real authentication via Basic | Valid credentials | 200 |
| Wrong password | Invalid Basic credentials | 401 |
| Reactor Context | Mock alice GET `/api/whoami` | Body is `alice` |
| Matcher/order | Two chains + routes belonging to each chain | Right chain and policy per URI |
| Method security | Service bean with `@PreAuthorize` | Sufficient role allowed; missing role denied |

### 14.2. Exercises

**Exercise 1 — Set up the infrastructure.** Create `@EnableWebFlux`, `@EnableWebFluxSecurity`, `SecurityWebFilterChain`, and `NotesController`. Use `WebTestClient.bindToApplicationContext(...).apply(springSecurity())`. Ensure an anonymous test to `/api/notes` does not return 200.

**Exercise 2 — Test authorization.** Use `mockUser("alice").roles("READER")` and `mockUser("root").roles("ADMIN")` to test permissions on `/api/notes` and `/api/admin`. Add an insufficient-role test and use 403 as evidence.

**Exercise 3 — Test CSRF.** Use the same writer and POST payload. The first test without CSRF must return 403; the second test using `mutateWith(csrf())` must succeed.

**Exercise 4 — Test Reactive context.** Add an endpoint accessing `ReactiveSecurityContextHolder`. Assert the exact principal name from `mockUser`. Explain why thread-local is not a reliable context source in a Reactive pipeline.

**Exercise 5 — Compare the three setup styles.** Run a controller-only test with `bindToController`, then test security through `bindToApplicationContext`. Document why the same endpoint can return 200 in a controller-only test yet return 401 when going through the security chain.

**Exercise 6 — Multi-chain security.** Add one dedicated chain for `/api/**` and a fallback chain. Test `@Order`, matchers, allowed endpoints, and blocked endpoints; avoid letting requests outside matchers fall into an unprotected zone.

**Exercise 7 — Token integration.** With another application configured with real JWT/OIDC, use `mockJwt()` or `mockOidcLogin()` to test HTTP authorization, then add an integration test with a controllable mock token/IdP to prove real token validation executes.

A submission meets the requirements when it has a **real `SecurityWebFilterChain` in the application context**, requests are sent through `WebTestClient` with `springSecurity()`, and there is clear evidence for **200, 401, 403, CSRF, and Reactor SecurityContext**. Explicitly note what is only simulated by mock authentication and what steps require an integration test against a real server.

## 15. References

- [Spring Security — WebFlux Security](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html): `ServerHttpSecurity`, `SecurityWebFilterChain`, multiple chains, and matchers.
- [Spring Security — Authorize ServerHttpRequest](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange` and authorization rules.
- [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `bindToApplicationContext` and `springSecurity()`.
- [Spring Security — Testing Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()` and `@WithMockUser`.
- [Spring Security — Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `csrf()` on WebTestClient.
- [Spring Security — EnableReactiveMethodSecurity](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): `ReactiveSecurityContextHolder` and `@PreAuthorize`.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): binding to controllers, application context, and servers.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@WebFluxTest`, `@AutoConfigureWebTestClient`, and test slice limitations.
