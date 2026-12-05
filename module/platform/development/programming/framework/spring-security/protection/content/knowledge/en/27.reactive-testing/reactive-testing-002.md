# Configuring Security Web Filters in Tests

> **Chapter:** Reactive Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION`  
> **Goal:** Assemble, observe, and test **security WebFilters** in Spring Security WebFlux: `SecurityWebFilterChain` selection, authentication, authorization, CSRF, CORS, security headers/CSP/HSTS, HTTP firewall, sessions, and custom WebFilters.  
> **Version scope:** Spring Security 6.5/7.x, Spring Framework WebFlux, and Spring Boot 3.5/4.x; when using APIs with version differences, verify against Javadoc and resolved dependencies. Java examples primarily use Lambda DSL and JUnit 5.

## 1. Why Is Configuring WebFilters Central to Reactive Security Testing?

A controller test for `GET /admin/report` can return 200 even when the real application requires an ADMIN role. The reason can be straightforward: the test uses `WebTestClient.bindToController(...)`, which builds only a mock handler and **never includes the application's security WebFilters in the execution path**.

Conversely, a test with a `SecurityWebFilterChain` but missing a CORS filter can cause OPTIONS preflight requests to fail with 401 instead of returning a valid CORS response. A test inserting a custom WebFilter at the wrong order may observe a rejected request without knowing whether CSRF, authorization, or the HTTP firewall caused it. Fixing a failing test by disabling Security removes the very behavior we need to verify.

**The right goal:** build a test setup where requests traverse the **same WebFilter pipeline and protection policies** as the application, using mock principals or tokens only to isolate the authentication layer under test.

### Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish global `WebFilter` beans, `WebFilterChainProxy`, `SecurityWebFilterChain`, `ServerHttpSecurity.addFilterBefore/After/At`, and `WebTestClient` client filters.
2. Wire Spring Security into a mock server via `bindToApplicationContext(...).apply(springSecurity())` and detect when a test is bypassing Security.
3. Configure custom security filters **inside a chain** using `SecurityWebFiltersOrder` without double registration.
4. Configure global `WebFilter` beans with `@Order`, understanding their relationship to the proxy and when they run on all routes.
5. Test multiple chains with `@Order`/`securityMatcher` and a fallback chain without mistaking `pathMatchers` for a chain matcher.
6. Write negative and positive tests for authentication, CSRF, CORS, CSP/HSTS, sessions, and the Reactive firewall.
7. Choose appropriately among `@WebFluxTest`, `@SpringBootTest`/mock context, and live HTTP so you do not over-rely on test doubles.

## 2. Three Filter Levels You Must Never Equate

```text
WebTestClient Client
  |
  +-- Client ExchangeFilterFunction (logging, auth header...)
  |       Runs on the CLIENT side; does not replace server security
  |
  v
Mock HTTP request / real HTTP request
  |
  v
WebHttpHandlerBuilder / WebFlux WebHandler
  |
  +-- Global WebFilter A @Order(...)
  |
  +-- WebFilterChainProxy (Spring Security)
  |       |
  |       +--> ServerWebExchangeFirewall (Security 6.4+)
  |       |
  |       +--> Selects the FIRST matching SecurityWebFilterChain
  |               |
  |               +--> CORS / CSRF / authentication...
  |               +--> Custom security WebFilter added via addFilterBefore(...)
  |               +--> Authorization / headers...
  |
  +-- Global WebFilter B @Order(...)
  |
  v
Controller / RouterFunction / WebHandler
```

| Level | API & Registration Place | Scope | How to Test |
| --- | --- | --- | --- |
| **Client filter** | `WebTestClient.configureClient().filter(ExchangeFilterFunction)` | Client-side only: transforms outgoing requests or incoming responses | Inspect outgoing HTTP requests; never infer server security |
| **Global server filter** | `org.springframework.web.server.WebFilter` bean, `@Order`/`Ordered` | Every exchange passing through the context-managed WebFlux WebHandler | Bind application context; test behavior before/after Security |
| **Security chain filter** | `ServerHttpSecurity.addFilterBefore/After/At(WebFilter, SecurityWebFiltersOrder)` | Only exchanges matching **that security chain** | Include the chain in context; test matching URLs and roles |
| **Security infrastructure** | `WebFilterChainProxy`, `ServerWebExchangeFirewall` | Chain selection and blocking dangerous HTTP inputs | Integration tests + firewall unit tests |
| **Authentication test mutator** | `SecurityMockServerConfigurers.mockUser()/mockJwt()/csrf()` | Mocks `ServerWebExchange` in tests | Test policy; does not replace real login or JWT decoder |

A single Java class implementing `WebFilter` can be placed in the global chain **or** inside a security chain, yet **the registration point determines its scope and order**, not the class name. Registering the same filter in both places can make it execute twice.

### 2.1. `SecurityWebFilterChain` Is Not `WebFilterChain`

- `SecurityWebFilterChain`: a Spring Security bean containing a matcher and a list of WebFilters **for a request scope**.
- `WebFilterChain`: WebFlux's runtime interface allowing a `WebFilter` to call `chain.filter(exchange)` to proceed.
- `WebFilterChainProxy`: Spring Security's WebFilter that coordinates `SecurityWebFilterChain` instances and integrates the firewall.

The names look similar, but their roles differ. A test that creates a `SecurityWebFilterChain` does not automatically protect `/admin/**`: that chain must also be used by **`WebFilterChainProxy`** inside the WebHandler pipeline.

### 2.2. `SecurityWebFiltersOrder` vs `@Order`

`SecurityWebFiltersOrder.CSRF` / `AUTHENTICATION` / `AUTHORIZATION` / ... are **order anchors inside a single `SecurityWebFilterChain`**. `@Order(1)` on a `SecurityWebFilterChain` bean controls **the evaluation order among chains**. `@Order` on a global `WebFilter` bean controls **its position in the WebFlux WebFilter pipeline**. These are **three separate ordering systems**.

Do not try to fix "the API chain matched before the browser chain" by changing `SecurityWebFiltersOrder` of the CSRF filter; fix `@Order` and `securityMatcher` on the **security chains** themselves.

## 3. Dependencies and Minimal Test Setup

### 3.1. `spring-security-test` in Test Scope Is Required

Gradle Groovy DSL example when Spring Boot manages versions:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'io.projectreactor:reactor-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

On Boot 4, test starter organization may change; use the starter matching your resolved Boot version. What matters is having compatible `spring-webflux`, `spring-test`, `spring-security-web`/`spring-security-config`, and `spring-security-test` versions from the same release line. Do not force a standalone Spring Security 7 version into a Boot 3.x BOM just to import a class.

Maven (test dependencies; runtime starters are declared separately by the application):

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Check resolved versions in a real project using `./gradlew dependencyInsight --dependency spring-security-test --configuration testRuntimeClasspath` or `./mvnw dependency:tree -Dincludes=org.springframework.security`. These commands are guidance only, not commands executed while authoring this lesson.

### 3.2. Key Imports

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import org.springframework.web.server.ServerWebExchange;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
```

`WebFilter` is a Spring WebFlux interface. It is **not** `jakarta.servlet.Filter`, and `ServerHttpSecurity` is not Servlet `HttpSecurity`.

## 4. Official Way to Attach Spring Security WebFilters to WebTestClient

### 4.1. Building the Client from `ApplicationContext`

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

class SecurityFilterIntegrationTest {
    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
```

In a real test class, add `@SpringJUnitConfig(...)` or `@SpringBootTest` so `ApplicationContext` contains WebFlux infrastructure, controllers, and Security beans. This follows the **Spring Security WebTestClient Security Setup** guide: binding to the application context with `.apply(springSecurity())` to activate Security test support.

`bindToApplicationContext` uses Spring WebFlux's `WebHttpHandlerBuilder` over the context to assemble a mock pipeline, including context-managed WebFilters. `springSecurity()` integrates mock principal and token support with that pipeline. **Both conditions matter**: the context must include the **right security config**, and the client must enable **proper test support** so mutators work.

### 4.2. `bindToController` and `bindToRouterFunction` Do Not Bring App Security Automatically

```java
// Do NOT use as proof of application-wide auth or CSRF:
WebTestClient controllerOnly = WebTestClient
    .bindToController(new DemoController())
    .build();
```

`bindToController` is useful for testing JSON/form binding and handler logic, but it does not automatically load `SecurityWebFilterChain` beans from the Spring `ApplicationContext`. Likewise, `bindToRouterFunction(route)` primarily builds functional routing. To test Security across the full pipeline, prefer `bindToApplicationContext` or attach WebFilters **explicitly and verifiably**—never infer security from a 200 status code.

### 4.3. Manually Adding a `WebFilter` to the Mock Server (Not a Full Security Replacement)

`WebTestClient.MockServerSpec` exposes `webFilter(WebFilter...)`:

```java
WebFilter addTestHeader = (exchange, chain) -> {
    exchange.getResponse().getHeaders().set("X-Test-Filter", "installed");
    return chain.filter(exchange);
};

WebTestClient testOnly = WebTestClient
    .bindToController(new DemoController())
    .webFilter(addTestHeader)
    .build();
```

This code proves **you can attach a WebFilter to a mock handler**. It does not add authentication, CSRF, CORS, exception translation, authorization, or security headers. Passing a properly constructed `WebFilterChainProxy` to `webFilter(...)` can exercise that proxy, but manual assembly easily omits beans or filters; prefer context binding for testing application policies.

### 4.4. `configureClient().filter(...)` Is a Client-Side Filter, Not a Server Filter

```java
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

ExchangeFilterFunction clientTrace =
    (request, next) -> next.exchange(request);

WebTestClient c = WebTestClient
    .bindToApplicationContext(context)
    .apply(springSecurity())
    .configureClient()
    .filter(clientTrace)  // WebClient-side, NOT a server WebFilter
    .build();
```

A client filter can attach Basic headers, correlation IDs, or collect request metadata. It does not replace `ServerHttpSecurity.addFilterBefore(...)` and does not prove server-side authorization enforcement. Never log `Authorization` or `Cookie` values in a client filter without redacting sensitive data.

## 5. Application Fixture Used Throughout This Lesson

To make tests reproducible, we need a clear controller and Security configuration. This example uses **HTTP Basic** to easily distinguish an anonymous 401 from an insufficient-role 403 while **keeping CSRF enabled** for unsafe methods. Browsers can auto-send Basic credentials in some scenarios; never treat HTTP Basic as a reason to disable CSRF.

### 5.1. Test Controller

```java
package com.example.securitytest;

import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.*;

@RestController
public class DemoController {

    @GetMapping("/public/ping")
    public Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/admin/report")
    public Mono<String> report() {
        return Mono.just("report");
    }

    @PostMapping("/orders")
    public Mono<String> createOrder() {
        return Mono.just("created");
    }
}
```

### 5.2. Security Config with a Custom Filter **Belonging Only to the Security Chain**

```java
package com.example.securitytest;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.server.WebFilter;

@Configuration
@EnableWebFluxSecurity
public class DemoSecurityConfig {

    @Bean
    SecurityWebFilterChain web(
            ServerHttpSecurity http,
            CorsConfigurationSource demoCorsSource) {
        // Test-only: marker is written only after entering this chain.
        // Do NOT declare marker as a global @Bean/@Component WebFilter.
        WebFilter marker = (exchange, chain) -> {
            exchange.getResponse().getHeaders()
                .set("X-Test-Security-Chain", "web");
            return chain.filter(exchange);
        };

        http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(demoCorsSource))
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; frame-ancestors 'none'"
                    )
                )
            )
            // Add marker inside the chain, running before authorization.
            .addFilterBefore(marker, SecurityWebFiltersOrder.AUTHORIZATION);

        return http.build();
    }
}
```

`SecurityWebFiltersOrder.AUTHORIZATION` is an enum constant in Spring Security. `ServerHttpSecurity.addFilterBefore` inserts a `WebFilter` ahead of a Security order anchor—it **does not replace** the built-in WebFilter at that anchor. The same class can be placed before, after, or at an anchor via `addFilterBefore`, `addFilterAfter`, or `addFilterAt` when ordering needs explicit control.

The `X-Test-Security-Chain` header is a **test probe**, not a production header. Never leak chain names, internal permissions, or sensitive details in public responses in production. Place probe configurations in a test profile or `@TestConfiguration`, keeping production chains minimal.

### 5.3. WebFlux Infrastructure and Test User Store

To run tests without relying on Boot's random generated user, you can create a `@SpringJUnitConfig` with `@EnableWebFlux` plus the controller and user store beans:

```java
package com.example.securitytest;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.web.reactive.config.EnableWebFlux;

@Configuration
@EnableWebFlux
public class DemoWebConfig {

    @Bean DemoController demoController() {
        return new DemoController();
    }

    @Bean
    MapReactiveUserDetailsService testUsers() {
        UserDetails alice = User.withUsername("alice")
            .password("{noop}test-password-only")
            .roles("USER")
            .build();
        UserDetails admin = User.withUsername("admin")
            .password("{noop}test-admin-only")
            .roles("ADMIN")
            .build();
        return new MapReactiveUserDetailsService(alice, admin);
    }
}
```

`@EnableWebFlux` provides WebFlux infrastructure for a plain Spring Test context; `@EnableWebFluxSecurity` in the previous config provides the security setup. `{noop}` passwords are for test fixtures only—**never use them in production**. If your real application already defines a user store bean, do not accidentally add a conflicting test bean to the production context.

### 5.4. Reactive CORS Source for Tests

To avoid mixing CORS up with permissions or CSRF, the fixture includes an explicit source allowing only one origin:

```java
package com.example.securitytest;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class DemoCorsConfig {

    @Bean
    CorsConfigurationSource demoCorsSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        cfg.setAllowedOrigins(List.of("https://app.example.com"));
        cfg.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cfg.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN")
        );
        cfg.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", cfg);
        return source;
    }
}
```

`org.springframework.web.cors.reactive.CorsConfigurationSource` is the WebFlux interface; Servlet has a separate interface with the same simple name. `DemoSecurityConfig` in Section 5.2 **receives this source via dependency injection** and wires it with `.cors(cors -> cors.configurationSource(...))`. CORS handles preflight on the server side, while browsers still enforce credential/cookie rules, CSRF, and SOP.

## 6. Complete Fixture Test: Proving Security WebFilters Are Wired

Using the four classes from Section 5 (controller, security, WebFlux infrastructure, CORS), we can write a test **without Boot**:

```java
package com.example.securitytest;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@SpringJUnitConfig(classes = {
    DemoWebConfig.class,
    DemoSecurityConfig.class,
    DemoCorsConfig.class
})
class SecurityPipelineIntegrationTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void publicRequestTraversesSecurityChain() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals("X-Test-Security-Chain", "web")
            .expectHeader().valueEquals("X-Content-Type-Options", "nosniff")
            .expectHeader().valueEquals(
                "Content-Security-Policy",
                "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void adminRequiresCorrectRole() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/admin/report")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("admin").roles("ADMIN"))
            .get().uri("/admin/report")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals("X-Test-Security-Chain", "web");
    }

    @Test
    void csrfCannotBeBypassedByAuthentication() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .post().uri("/orders")
            .exchange()
            .expectStatus().isForbidden();

        client.mutateWith(mockUser("alice").roles("USER"))
            .mutateWith(csrf())
            .post().uri("/orders")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("created");
    }
}
```

**What these assertions prove:**

- The controller/handler and WebFlux WebFilters run inside a mock application context.
- The test-only marker header is written **inside the security chain**, confirming the public request reached the custom filter.
- The admin URL enforces authorization (`ROLE_ADMIN`), while `mockUser()` only substitutes the mock authentication.
- `POST /orders` with an authenticated user but without CSRF returns 403; adding `csrf()` satisfies CSRF and executes the handler.

**What they do not prove yet:** real password verification against `MapReactiveUserDetailsService`, frontend cookie handling, browser CORS enforcement, or HSTS/TLS behavior behind a proxy. Additional tests for those appear in later sections.

### 6.1. Negative Test to Catch Clients Missing Security

An experiment illustrating a misconfigured test setup (run separately; **do not** keep in a production regression suite):

```java
WebTestClient controllerOnly =
    WebTestClient.bindToController(new DemoController()).build();

// Can return 200 even with no mock principal:
controllerOnly.get().uri("/admin/report")
    .exchange()
    .expectStatus().isOk();
```

Getting 200 here **does not indicate an insecure policy**: it shows the test itself **is not running the policy**. A meaningful test uses a real context, verifies anonymous/USER denial, and checks ADMIN access. If the test returns 404, verify controller mappings before blaming Security.

### 6.2. Why Marker Headers Have Limitations

A marker helps verify that a custom filter is installed and invoked. However:

- A marker does not prove every security filter ran: a response can include the test header while authorization is still disabled.
- The header appears only if the request reaches the custom filter; CSRF or CORS can short-circuit **earlier**.
- Proxies or CDNs can also inject headers with conflicting names during public HTTP tests.
- Test-only markers must never ship in production; never expose internal chain details.

To verify policies, you still need **negative tests** for CSRF, authorization, and CORS alongside markers and response headers.

## 7. Ordering Custom WebFilters Properly in `ServerHttpSecurity`

### 7.1. Three APIs and Their Roles

`ServerHttpSecurity` Javadoc provides:

```java
http.addFilterBefore(customFilter, SecurityWebFiltersOrder.AUTHORIZATION);
http.addFilterAt(customFilter, SecurityWebFiltersOrder.AUTHORIZATION);
http.addFilterAfter(customFilter, SecurityWebFiltersOrder.AUTHORIZATION);
```

`addFilterBefore`/`After`/`At` define placement relative to an **anchor inside the security chain**. These are mutually exclusive placement choices: **do not** call all three for the same filter as listed above unless you deliberately want it to run multiple times. `addFilterAt` does not replace the default WebFilter at that anchor; when multiple filters share the same order, relative order can be ambiguous, so prefer `Before`/`After` with clear intent.

### 7.2. Common Order Anchors

| Anchor | Typical Component / Function | When to Test |
| --- | --- | --- |
| `HTTP_HEADERS_WRITER` | Header writer | CSP/HSTS/nosniff remain present on public and private responses |
| `CORS` | CORS handling | OPTIONS preflight runs before authentication |
| `CSRF` | `CsrfWebFilter` | POST without token is rejected before reaching the handler |
| `REACTOR_CONTEXT` | `ReactorContextWebFilter` | `SecurityContext` is loaded and propagated |
| `AUTHENTICATION` / `HTTP_BASIC` | Authentication WebFilter | Valid/invalid credentials, principal creation |
| `ANONYMOUS_AUTHENTICATION` | Anonymous principal | Unauthorized vs anonymous semantics |
| `EXCEPTION_TRANSLATION` | Translates exceptions to 401/403/redirect | Accurate status and entry point behavior |
| `AUTHORIZATION` | URL authorization decision | Unauthorized callers never reach the handler |

Do not assume this is **every filter** or a fixed absolute order across all versions: inspect `SecurityWebFiltersOrder` in your project's jar, along with custom filters and enabled DSL configurers. A filter might not even be instantiated if the chain does not enable that feature.

### 7.3. Probes Before and After Authorization: Different Behavior on 403

Suppose you want to observe which requests reach authorization and which pass through authorization. You can register two independent filters:

```java
WebFilter beforeAuthorization = (exchange, chain) -> {
    exchange.getResponse().getHeaders()
        .set("X-Test-Before-Authorization", "yes");
    return chain.filter(exchange);
};

WebFilter afterAuthorization = (exchange, chain) -> {
    exchange.getResponse().getHeaders()
        .set("X-Test-After-Authorization", "yes");
    return chain.filter(exchange);
};

http.addFilterBefore(
    beforeAuthorization, SecurityWebFiltersOrder.AUTHORIZATION);
http.addFilterAfter(
    afterAuthorization, SecurityWebFiltersOrder.AUTHORIZATION);
```

If an authenticated user **lacks `ROLE_ADMIN`**, authorization rejects the request without invoking downstream filters: the "before" marker may appear while "after" usually will not. For a valid ADMIN, both may appear. However, **an earlier CSRF or CORS failure** can prevent both from running. This shows why knowing the **position in the chain** is essential before interpreting headers or counters.

Never replace `AuthorizationWebFilter`, `CsrfWebFilter`, or `AuthenticationWebFilter` with a mock `WebFilter` returning `Mono.empty()` to "isolate tests" and then claim you tested application Security. To isolate a dependency like a user store or JWT decoder, mock **the dependency**, not the protective filters.

### 7.4. Pre/Post Work in a Reactive Chain Must Honor the `Mono<Void>` Contract

A proper `WebFilter` usually delegates to `chain.filter(exchange)`:

```java
import reactor.core.publisher.Mono;
import org.springframework.web.server.WebFilter;

WebFilter tracing = (exchange, chain) -> {
    long start = System.nanoTime();
    return chain.filter(exchange)
        .doFinally(signal -> {
            long elapsed = System.nanoTime() - start;
            // Record aggregate metrics only; never log tokens or sensitive headers.
            recordLatency(elapsed);
        });
};
```

`recordLatency` is an illustrative metric helper, not a built-in Spring API; test code must provide it. **Never call `block()` inside a WebFilter**, never forget to return the publisher, never manually subscribe, and never replace `return chain.filter(exchange)` with `Mono.empty()` if the request must reach the handler.

### 7.5. Keep Custom Filter Tests Independent of Response Commit Timing

If you need to write an HTTP header, set it **before** downstream components can commit the response or register a `response.beforeCommit(...)` callback. Do not attempt to mutate headers inside `doFinally` after the response has been flushed. When testing invocation order only, use a **per-test-instance** event list or counter and inspect it after completion; avoid shared mutable state across parallel tests.

## 8. Global `WebFilter`: How Does It Differ from Security-Chain Filters?

Spring WebFlux registers global `WebFilter` beans onto `WebHttpHandlerBuilder`. Ordering can be controlled via `@Order` or `Ordered`. This layer wraps around `WebFilterChainProxy` in global order and is not constrained by `securityMatcher("/api/**")`.

### 8.1. Test-Only Global WebFilter Bean

```java
package com.example.securitytest;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.server.WebFilter;

@Configuration
public class GlobalProbeConfig {

    @Bean
    @Order(Ordered.HIGHEST_PRECEDENCE)
    WebFilter globalProbe() {
        return (exchange, chain) -> {
            exchange.getResponse().getHeaders()
                .set("X-Test-Global-Filter", "yes");
            return chain.filter(exchange);
        };
    }
}
```

To test `globalProbe`, load `GlobalProbeConfig.class` into `@SpringJUnitConfig(classes={...})` in a separate test and assert `X-Test-Global-Filter` on a public GET. A global filter does not enforce roles, CSRF, or JWT validation; it simply demonstrates that WebFlux registered a global WebFilter across the application.

### 8.2. The Double-Registration Pitfall

An anti-pattern **to avoid**:

```java
// WARNING: the same WebFilter is BOTH a global bean...
@Bean
WebFilter customFilter() { return new MyWebFilter(); }

// ...AND explicitly added inside a SecurityWebFilterChain:
http.addFilterBefore(customFilter, SecurityWebFiltersOrder.AUTHORIZATION);
```

When WebFlux auto-discovers `WebFilter` beans, this filter can run **outside** the Spring Security proxy and **run a second time** inside the chain. That can duplicate headers, execute side effects twice, lose context, or produce unpredictable test ordering. If a filter belongs only to a security chain, **instantiate it inside the chain config or wrap it so it is not auto-registered as a global bean**. If it is meant to be global, declare only the bean with `@Order` and do not add it to a chain.

`MyWebFilter` here is purely an illustrative placeholder name; no such class exists in Spring Security.

### 8.3. A Global Filter Running "Before Security" May Not Have Authentication Yet

A global filter with `@Order(Ordered.HIGHEST_PRECEDENCE)` can execute **before Security establishes `SecurityContext`**. Reading `exchange.getPrincipal()` or `ReactiveSecurityContextHolder.getContext()` there may not return the authenticated user. If your filter needs an **already-populated** security context, place it inside the security chain after `REACTOR_CONTEXT`/authentication and use proper reactive context propagation—never rely on Servlet ThreadLocal `SecurityContextHolder` in WebFlux.

### 8.4. Global Filters Still Run Even When No Security Chain Matches

A request outside every `SecurityWebFilterChain` can still traverse **global WebFilters**. If a global header appears, **never treat it as proof that Spring Security protected the URL**. Test a URL outside narrow matchers with anonymous/unauthorized callers and verify either a fallback chain or deny-by-default behavior.

## 9. Configuring Multiple `SecurityWebFilterChain` Beans and Proving Chain Selection

In a real application, one chain for `/api/**` might use OAuth2 Resource Server / Bearer JWT while a browser chain uses form/session login. Tests must prove the **right chain is selected first**, not merely that the target endpoint returns 200.

### 9.1. Three-Step Policy Selection

```text
GET /api/admin/report
   |
   v
WebFilterChainProxy
   |
   +-- @Order(1): securityMatcher("/api/**") ?
   |      Yes -> runs ONLY the API chain's WebFilters
   |             -> authorization SCOPE_admin
   |
   +-- If no match:
          @Order(2): browser fallback
             -> authorization ROLE_ADMIN
             -> CSRF, form login, WebSession

Global WebFilters may still run outside both chains.
```

`authorizeExchange(...pathMatchers(...))` does not select a chain; it only evaluates rules after a chain has been chosen. `anyExchange().authenticated()` inside the API chain does not protect `/admin/report` **outside** `/api/**`. Without a fallback chain, routes outside narrow chains can slip past Spring Security.

### 9.2. Two Chains with Distinct Test-Only Markers

The example below is an **alternative configuration replacing `DemoSecurityConfig` from Section 5.2**—do not register both simultaneously in the same context. To avoid requiring a JWT decoder just for a chain-selection test, this fixture uses HTTP Basic on both chains with **different authority policies and markers**. In a real Bearer app, enable Resource Server and test with `mockJwt()` plus dedicated decoder integration tests.

```java
package com.example.securitytest;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.web.server.WebFilter;
import org.springframework.web.cors.reactive.CorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
public class MultiChainTestSecurity {

    private static WebFilter tag(String value) {
        return (exchange, chain) -> {
            exchange.getResponse().getHeaders()
                .set("X-Test-Security-Chain", value);
            return chain.filter(exchange);
        };
    }

    @Bean
    @Order(1)
    SecurityWebFilterChain api(
            ServerHttpSecurity http, CorsConfigurationSource demoCorsSource) {

        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/api/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/admin/**").hasAuthority("SCOPE_admin")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(demoCorsSource))
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .addFilterBefore(tag("api"), SecurityWebFiltersOrder.AUTHORIZATION)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(
            ServerHttpSecurity http, CorsConfigurationSource demoCorsSource) {

        return http
            // No securityMatcher: acts as fallback for all remaining URLs.
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**", "/error").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .anyExchange().authenticated()
            )
            .cors(cors -> cors.configurationSource(demoCorsSource))
            .csrf(Customizer.withDefaults())
            .httpBasic(Customizer.withDefaults())
            .addFilterBefore(tag("browser"), SecurityWebFiltersOrder.AUTHORIZATION)
            .build();
    }
}
```

Even though the API path is `/api/**`, this example keeps CSRF enabled: HTTP Basic is a credential browsers can auto-send, so it is **not eligible** for disabling CSRF by default. For true Bearer-only APIs that never accept auto-sent credentials, you can evaluate exempting that specific chain from CSRF—never extend that exemption to the browser fallback.

### 9.3. Additional Controller for API Tests

```java
package com.example.securitytest;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class DemoApiController {

    @GetMapping("/api/admin/report")
    public Mono<String> apiAdminReport() {
        return Mono.just("api-report");
    }
}
```

In `DemoWebConfig` for the multi-chain fixture, add a bean:

```java
@Bean DemoApiController demoApiController() {
    return new DemoApiController();
}
```

### 9.4. Testing Which Chain Handles Each URL

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void apiChainUsesScopeAndNotBrowserRole() {
    client.mutateWith(mockUser("viewer")
            .authorities(new SimpleGrantedAuthority("SCOPE_read")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader().valueEquals("X-Test-Security-Chain", "api");

    client.mutateWith(mockUser("api-admin")
            .authorities(new SimpleGrantedAuthority("SCOPE_admin")))
        .get().uri("/api/admin/report")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals("X-Test-Security-Chain", "api");
}

@Test
void browserChainHasIndependentAuthorization() {
    client.mutateWith(mockUser("viewer").roles("USER"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isForbidden()
        .expectHeader().valueEquals("X-Test-Security-Chain", "browser");

    client.mutateWith(mockUser("admin").roles("ADMIN"))
        .get().uri("/admin/report")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals("X-Test-Security-Chain", "browser");
}
```

These tests use a context loaded with `DemoWebConfig`, `DemoCorsConfig`, and **`MultiChainTestSecurity`**, without `DemoSecurityConfig`. Because the marker sits **before** `AUTHORIZATION`, unauthorized requests can still receive the marker. Do not conclude from a 403 with the marker that all filters completed; downstream execution was halted by authorization.

### 9.5. Testing URLs Outside Narrow Matchers and Method Boundaries

With a real fallback:

| Request | Expected Chain | Verification |
| --- | --- | --- |
| GET `/api/admin/report` | API | `SCOPE_admin` |
| GET `/admin/report` | Browser | `ROLE_ADMIN` |
| POST `/orders` without token | Browser | CSRF 403 |
| GET `/public/ping` | Browser | `permitAll` with headers |
| GET `/unknown` without auth | Browser | Usually 401 with HTTP Basic, no bypass |
| GET `/api-v2/orders` without auth | Browser | Must not accidentally match API chain |
| OPTIONS `/api/orders` | API | Uses API CORS source when configured |

Also test `/api`, `/api/`, double slashes, trailing slashes, encoded slashes, and public URLs after ingress rewrites. Never infer from a controller 404 that a security matcher protected the URL: the request might have matched neither a handler **nor** a chain.

## 10. `@WebFluxTest` and Full Application Context: Loading the Right Security WebFilters

A Spring Boot web slice test loads only part of the web infrastructure. Per Boot documentation, `@WebFluxTest` **does not automatically discover an application's custom `SecurityWebFilterChain` bean**. You must `@Import` the relevant config or use `@SpringBootTest`.

### 10.1. Slice Test (Spring Boot 3.5 Package Example)

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@WebFluxTest(DemoController.class)
@Import({DemoSecurityConfig.class, DemoCorsConfig.class})
class SecuritySliceTest {
    @Autowired ApplicationContext context;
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
    void adminRequiresAuthentication() {
        client.get().uri("/admin/report")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @TestConfiguration
    static class Users {
        @Bean
        MapReactiveUserDetailsService users() {
            return new MapReactiveUserDetailsService(
                User.withUsername("admin")
                    .password("{noop}test-only")
                    .roles("ADMIN")
                    .build()
            );
        }
    }
}
```

In the slice config above, WebFlux runtime and the controller come from `@WebFluxTest`, the custom Security chain and CORS come from `@Import`, and the test user store lives in a nested `@TestConfiguration`. If your app has custom reactive authentication providers, exception handlers, or WebFilters with additional bean dependencies, wire them deliberately with `@Import`/`@MockitoBean`. Never solve missing-bean errors with `csrf.disable()` or removing Security.

### 10.2. Package Changes from Boot 3.5 to Boot 4

For Boot 4, example imports:

```java
import org.springframework.boot.webflux.test.autoconfigure.WebFluxTest;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
```

For Boot 3.5:

```java
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
```

Never copy both import sets into one class. `@MockitoBean` belongs to Spring Test context (especially in newer lines), whereas `@MockBean` in older Boot releases has its own deprecation lifecycle. Check the documentation **for your running Boot version** instead of guessing from annotation names.

### 10.3. Full Context with `@SpringBootTest`

When you want to test all application Security beans together:

```java
@SpringBootTest
class FullSecurityContextTest {
    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
```

By default, `@SpringBootTest` does not start a network server if `webEnvironment` is omitted; `WebTestClient` still runs **in-memory**. Advantage: Security config, WebFilters, and custom beans closely match reality. Trade-off: larger context, slower tests, dependencies on databases/identity services requiring proper test fixtures.

### 10.4. When Testing Functional Routing

`@WebFluxTest` does not automatically detect all functional `RouterFunction` beans. To test a functional handler with Security, explicitly `@Import` the router configuration into the slice and use `bindToApplicationContext`. Using `bindToRouterFunction(route)` alone without Security WebFilters tests only the router, **not** the security filter pipeline.

## 11. Testing CSRF: Proving the Filter Cannot Be Bypassed

Whenever sessions or browser auto-sent credentials are used, CSRF is a critical layer inside the Security chain. In WebFlux, `CsrfWebFilter` and `ServerCsrfTokenRepository` manage tokens; `csrf()` from `spring-security-test` supplies a **valid token in mock tests**.

### 11.1. Comparing Requests With and Without a Token

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@Test
void authenticatedPostWithoutCsrfIsForbidden() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/orders")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void authenticatedPostWithCsrfReachesHandler() {
    client.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/orders")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("created");
}
```

When a request lacks a CSRF token, it can be blocked **before a marker placed at `AUTHORIZATION`**; do not treat a missing marker as proof the filter is uninstalled. A **positive control** using the same user and endpoint with `csrf()` distinguishes a missing CSRF token from missing authorization.

### 11.2. `permitAll()` Does Not Automatically Disable CSRF

A `POST /public/feedback` endpoint configured with authorization `permitAll` may still require a CSRF token if it belongs to a browser chain with CSRF enabled. Tests must use the right HTTP method: GET typically does not require CSRF, while POST/PUT/PATCH/DELETE do. Never assume a public URL skips all Security checks.

Specifically:

```java
// Illustrating two distinct rule levels:
http.authorizeExchange(a -> a
    .pathMatchers("/public/**").permitAll()
    .anyExchange().authenticated()
);

http.csrf(Customizer.withDefaults());
```

`permitAll` affects authorization only. If you need to exempt a webhook authenticated via an independent signature, use the appropriate WebFlux CSRF ignore matcher **backed by a threat model**—never disable CSRF for the whole browser chain just to turn a test green.

### 11.3. Invalid and Stale Tokens Are Separate Tests from `csrf()`

Do not assume WebFlux `csrf()` has the same `useInvalidToken()` helper as Servlet `MockMvc`. To test invalid or stale tokens in WebFlux:

1. Call a `GET /csrf` bootstrap endpoint returning the token exposed by the Reactive request handler while preserving the WebSession cookie.
2. POST with the same session and no token header → must be rejected.
3. POST with the same session and an invalid token → must be rejected.
4. POST with the same session and the valid token → passes CSRF and proceeds to authorization.
5. Perform a real login/logout and verify the old token is invalidated per your app's token lifecycle.

`mockUser()` does not execute `CsrfAuthenticationStrategy` or real session fixation/login success handlers. To verify token rotation across login/logout, test the **real authentication flow** with a cookie-jar HTTP client or `WebTestClient` on `RANDOM_PORT`.

### 11.4. Do Not Confuse Servlet SPA `csrf.spa()` with WebFlux

Spring Security 7 Servlet provides `HttpSecurity.csrf(csrf -> csrf.spa())` for SPA cookies and raw headers; WebFlux 7.0's `ServerHttpSecurity.CsrfSpec` does not have an identically named `spa()` API. WebFlux uses `ServerCsrfTokenRepository`, `ServerCsrfTokenRequestHandler`, and `CsrfWebFilter`; with default XOR masking enabled, the token exposed via the request attribute differs from the raw cookie value. Test token lifecycles against the **actual stack**, never by copying Servlet handlers into WebFlux.

## 12. CORS Filter: An OPTIONS Request May Stop Before Auth/Authorization

Cross-origin browser SPAs sending custom headers or JSON content types commonly trigger an `OPTIONS` preflight. Preflights normally omit session cookies, so CORS must execute properly before authentication. Spring Security supports `ServerHttpSecurity.cors(...)` with a Reactive `CorsConfigurationSource`.

### 12.1. Positive CORS Preflight in the Fixture

```java
@Test
void preflightForAllowedOriginSucceeds() {
    client.options().uri("/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header(
            "Access-Control-Request-Headers",
            "content-type,x-csrf-token")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Access-Control-Allow-Origin", "https://app.example.com")
        .expectHeader().valueEquals(
            "Access-Control-Allow-Credentials", "true");
}
```

With the CORS source from Section 5.4, `OPTIONS` passes CORS handling without requiring a user; this is **not** the business POST request and does not prove POST passes authorization or CSRF.

### 12.2. Negative Test: Untrusted Origin Is Not Granted Permission

```java
@Test
void preflightFromOtherOriginIsNotGranted() {
    client.options().uri("/orders")
        .header("Origin", "https://untrusted.example")
        .header("Access-Control-Request-Method", "POST")
        .exchange()
        .expectHeader()
        .doesNotExist("Access-Control-Allow-Origin");
}
```

Rejected origins may receive 403 or another status depending on exception handlers or proxies; the key rule is **never issuing `Access-Control-Allow-Origin` for an untrusted origin** and never reflecting arbitrary origins. If CORS responses vary by Origin, verify proper `Vary` headers so CDNs and caches do not serve the wrong policy.

### 12.3. When a Marker Sits After CORS, the Marker Header May Not Appear

`CorsWebFilter` can complete the preflight response immediately without calling downstream filters. Because our fixture marker sits **before AUTHORIZATION but after CORS**, do not require `X-Test-Security-Chain` on OPTIONS responses. A preflight without the marker can still be handled **correctly** by CORS. Assert CORS headers and status separately.

### 12.4. Do Not "Fix" Preflight by Disabling CSRF or Authorization

If OPTIONS returns 401:

- Are you using the **Reactive** `CorsConfigurationSource`?
- Is CORS enabled on the **chain matching OPTIONS**?
- Is a global CORS filter or proxy emitting conflicting headers?
- Are `allowedOrigins`, `allowedMethods`, `allowedHeaders`, and `allowCredentials` configured accurately?
- Is ingress blocking OPTIONS before it reaches the backend?

`pathMatchers(HttpMethod.OPTIONS, "/**").permitAll()` does not replace returning valid `Access-Control-Allow-*` headers. Nor does CORS replace CSRF: cookie/session-backed browser POSTs still require a valid CSRF token.

## 13. Security Headers, CSP, and HSTS in the WebFilter Pipeline

`ServerHttpSecurity.headers(...)` installs header-writing WebFilters according to your policy. `Content-Security-Policy` **is not added by default**; it appears in our fixture only because we enabled it explicitly. `X-Content-Type-Options: nosniff` is typically enabled by default. HSTS depends on HTTPS and reverse proxies.

### 13.1. Testing That Public Responses Still Traverse the Header Writer

```java
@Test
void publicEndpointKeepsSecurityHeaders() {
    client.get().uri("/public/ping")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        .expectHeader().valueEquals("X-Content-Type-Options", "nosniff");
}
```

A `permitAll` public GET should not lose security headers as long as it traverses a Security chain. Conversely, a request bypassing all security chains or served by an external CDN **is not guaranteed** to receive Spring Security headers.

### 13.2. HSTS on Public HTTPS, Not Just Mock HTTP

`Strict-Transport-Security` applies to HTTPS. In-memory `WebTestClient` targeting `http://localhost` may not emit HSTS because the exchange is not marked secure, even when public HTTPS production responses include the header properly. Verify against the real HTTPS endpoint:

```bash
curl -i "https://app.staging.example.com/public/ping"
```

Inspect `Strict-Transport-Security`, `Content-Security-Policy`, and `X-Content-Type-Options`. If TLS terminates at a reverse proxy, clarify **who owns HSTS**, how the proxy passes trusted forwarded headers, and which hostname receives the policy. Browsers enforce HSTS per host, not per security chain URL.

### 13.3. CSP on a JSON API Does Not Replace CSP on the SPA Page

If frontend HTML is served by a CDN at `app.example.com` while WebFlux only serves JSON at `api.example.com`, CSP `connect-src`/`script-src` must be configured on the **HTML document** loaded by the browser. Spring Security adding CSP to JSON API responses cannot substitute for HTML CSP served by the CDN. Tests must clearly distinguish the **response owner**.

### 13.4. Disabling or Overriding Headers Needs Regression Tests

Never call `headers(h -> h.disable())` just to make an iframe or CDN asset work. Fix the specific CSP directive, frame-options policy, or allowed resource, and test both a public and a private URL. A custom filter marker still appears even if the header writer is disabled: **a marker never replaces header assertions**.

## 14. Reactive HTTP Firewall: Checking Inputs Outside Authorization

Starting in Spring Security 6.4, `WebFilterChainProxy` supports `ServerWebExchangeFirewall`, defaulting to `StrictServerWebExchangeFirewall` where configured. The firewall blocks suspicious URIs, methods, and headers before or during Security chain selection. Requests such as semicolon paths or HTTP TRACE can be rejected before reaching `AuthorizationWebFilter`.

### 14.1. Direct Firewall Test with `StepVerifier`

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void strictFirewallRejectsSemicolonPath() {
    var firewall = new StrictServerWebExchangeFirewall();
    var exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get("/admin;mode=1/report")
    );

    StepVerifier.create(
        Mono.defer(() -> firewall.getFirewalledExchange(exchange))
    )
        .expectError(ServerExchangeRejectedException.class)
        .verify();
}
```

This test exercises the **standalone firewall instance**; it does not prove the application context is wired with that instance. On Spring Security versions **prior to 6.4**, this class does not exist; do not force this import on older projects. Javadoc `Since: 6.4` is the authoritative baseline.

### 14.2. Testing Through WebTestClient

```java
@Test
void suspiciousPathIsRejectedInDefaultPipeline() {
    client.get().uri("/admin;mode=1/report")
        .exchange()
        .expectStatus().isBadRequest();
}
```

The expected HTTP 400 depends on the default `HttpStatusExchangeRejectedHandler` and the mock request keeping the semicolon intact until the firewall sees it. A proxy or server may reject or normalize the URI ahead of Spring, or a custom handler may return 404. **A 400 status alone does not prove only the firewall rejected it**, so combine unit tests with end-to-end HTTP checks.

### 14.3. Do Not Relax the Firewall Just Because Integration Tests Fail

`setAllowSemicolon(true)`, `setAllowUrlEncodedSlash(true)`, or `setUnsafeAllowAnyHttpMethod(true)` are significant policy relaxations. If clients send encoded slashes or matrix variables, prefer changing URL design or aligning parsers, proxies, and routes with a security review. Never toggle those flags merely to fix a test status.

### 14.4. How Firewall and Global Filters Relate Differently to Per-Chain Filters

A global `WebFilter` ordered before `WebFilterChainProxy` can write a trace header before the firewall rejects the request, whereas a marker **inside the security chain** will not run. That reflects pipeline ordering, not missing protection. Log rejection reasons safely without printing raw `Authorization`, cookies, or JWTs.

## 15. Authentication, Reactor Context, and WebSession in Filter Chain Tests

### 15.1. Mock Authentication vs Real Login

In a mock context, `spring-security-test` provides mutators:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
```

`mockUser("admin").roles("ADMIN")` attaches a principal to the mock request; it **does not** invoke `ReactiveAuthenticationManager`, password encoders, or an OAuth2 authorization server. Likewise, `mockJwt()` does not prove JWT signatures, issuers, or audiences are validated; it verifies authority and claim mapping against your mock data.

In a real Resource Server chain requiring `hasAuthority("SCOPE_admin")`, a test can use:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

client.mutateWith(mockJwt()
        .authorities(new SimpleGrantedAuthority("SCOPE_admin")))
    .get().uri("/api/admin/report")
    .exchange()
    .expectStatus().isOk();
```

This snippet **cannot be mixed directly with the HTTP Basic fixture in Section 5**, because that fixture does not configure JWT. When testing JWT with mocks, the app still needs `oauth2ResourceServer(...jwt(...))` and matching routes in its own fixture; to verify signatures and token lifetimes, write integration tests using a real `ReactiveJwtDecoder` or test issuer.

### 15.2. `ReactorContextWebFilter` and Security Context

Spring Security Reactive relies on Reactor Context to carry `SecurityContext` across publishers. A custom WebFilter needing user identity should use `exchange.getPrincipal()` or `ReactiveSecurityContextHolder` via reactive APIs, **not** assume a Servlet `ThreadLocal` stores identity across signals.

Example custom security filter that **only reads the principal**:

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.server.WebFilter;

WebFilter identityProbe = (exchange, chain) ->
    exchange.getPrincipal()
        .cast(Authentication.class)
        .map(auth -> auth.getName())
        .defaultIfEmpty("anonymous")
        .flatMap(name -> {
            // Demo only: never emit this identity in a production header.
            exchange.getResponse().getHeaders().set("X-Test-User", name);
            return chain.filter(exchange);
        });
```

Filter order is crucial: if placed **before** `SecurityContext` restoration/authentication, the principal may not be populated yet. If the goal is observing post-authentication identity, position the filter deliberately and test both anonymous and authenticated requests. Never use this demo pattern to expose identity in production headers.

### 15.3. WebSession as a Separate Mock Server Component

`WebTestClient.MockServerSpec.webSessionManager(...)` lets you replace the mock server's `WebSessionManager`. By default, the mock server uses `DefaultWebSessionManager`. Swap the session manager only when a test requires a custom session model; avoid accidentally creating a fresh manager per request and then wondering why login/logout fails.

If your app stores CSRF tokens in `WebSessionServerCsrfTokenRepository`, round-trip token tests must:

- Preserve the session cookie between the bootstrap GET and the POST.
- Submit the token in the **exact format** exposed by `ServerCsrfTokenRequestHandler`.
- Test session expiration/logout and confirm the old token is invalidated.
- Distinguish a `mockUser()` principal from a real `SecurityContext` persisted in `WebSession`.

`MockServerSpec.webSessionManager` does not replace a clustered Redis session store. Multi-replica behavior and rolling deploys must be tested against realistic HTTP server and session infrastructure.

## 16. From Mock WebFilter Pipelines to a Real HTTP Server

### 16.1. `RANDOM_PORT`: Testing Authentication with HTTP Credentials

With a Spring Boot application containing controllers and Security config, you can test over TCP:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class LiveSecurityHttpTest {

    @Autowired WebTestClient http;

    @Test
    void anonymousAdminIsRejected() {
        http.get().uri("/admin/report")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void basicAdminAccessesReport() {
        http.get().uri("/admin/report")
            .headers(headers -> headers.setBasicAuth(
                "admin", "test-admin-only"))
            .exchange()
            .expectStatus().isOk();
    }
}
```

The `@AutoConfigureWebTestClient` import above is for **Boot 3.5**; Boot 4 uses `org.springframework.boot.webtestclient.autoconfigure`. The positive test assumes the test profile provides user `admin` with password `test-admin-only` and HTTP Basic enabled; **never use this password in production**.

With `RANDOM_PORT`, `mockUser()` and `@WithMockUser` in the test JVM do not carry authentication over HTTP to the server request. You must send real Basic/Bearer tokens over HTTP or run integration tests with an identity provider or scoped test keys.

### 16.2. Why `bindToServer` or Staging HTTPS Is Still Needed

`WebTestClient.bindToServer()` uses a real HTTP client:

```java
WebTestClient live = WebTestClient.bindToServer()
    .baseUrl("http://localhost:8080")
    .build();

live.get().uri("/public/ping")
    .exchange()
    .expectStatus().isOk();
```

This snippet applies only when a live server is already listening on port 8080; with `RANDOM_PORT`, inject the Boot-configured client instead of hard-coding port 8080. A client-side `filter(ExchangeFilterFunction)` can attach `Authorization` or metadata, but **never** replaces server-side Security WebFilters.

### 16.3. Layers In-Memory Mocks Do Not Fully Simulate

| Component | Mock Application Context | Live HTTP / Staging HTTPS |
| --- | --- | --- |
| `SecurityWebFilterChain`, CSRF, authorization | Yes, when context is wired properly | Yes, per application runtime |
| WebFlux controller / `RouterFunction` | Yes, if loaded | Yes, per deployment |
| Real authentication provider | Not necessarily when using `mockUser` | Yes, when sending real credentials |
| JWT decode / signature / issuer | Not verified by `mockJwt()` | Testable with real decoder or test provider |
| HTTP parser, Reactor Netty URI handling | Mock objects | Real HTTP server |
| HTTPS / HSTS and trusted forwarding | Usually only simulated | Tested via public ingress |
| Browser CORS / SameSite / CSP | No browser engine | Requires browser E2E |
| CDN / cache / rewrites and WAF | Absent | Requires production-like staging |
| Multi-pod session store | Absent if using mock manager | Tested on real cluster |

Do not force every test into `@SpringBootTest(RANDOM_PORT)`: most policy tests run fast in a mock context. Use the **appropriate test tier** while maintaining a small, reliable E2E suite over the public HTTP path.

## 17. Diagnosing Security WebFilter Configuration Failures in Tests

### Issue 1 — Controller Returns 200 for Anonymous Requests to `/admin/**`

**Likely causes:** Using `bindToController` without Security, missing `springSecurity()` or security config, a narrow chain missing the URL, or no fallback chain.

**Fix:** Check test client binding, `WebFilterChainProxy` bean, chain matchers, and add negative USER/anonymous tests. Never treat HTTP 200 as success when the contract requires denial.

### Issue 2 — `@WebFluxTest` Does Not Use the Custom Security Chain

**Likely causes:** Slice failed to import the custom `SecurityWebFilterChain`; Spring Boot fell back to default security or failed with missing beans.

**Fix:** `@Import` the chain config, CORS, auth dependencies, and router configs if needed. Use full `@SpringBootTest` for complex infrastructure. Never disable Security globally just to load a slice.

### Issue 3 — Custom WebFilter Executes Twice

**Likely causes:** The same filter is registered both as a global `@Bean WebFilter` and via `http.addFilterBefore(...)` in a security chain, or added again via mock server `webFilter(...)`.

**Fix:** Choose **one owner**: either global or a specific security chain. Assert invocation count within a single request; do not hide double execution with static or global mutable flags.

### Issue 4 — "After Authorization" Marker Missing on a 403 Response

**Common causes:** Authorization rejected the request before downstream filters ran, or CSRF/CORS short-circuited even earlier.

**Fix:** Distinguish the `AUTHORIZATION` anchor from the rest of the chain; use a before-authz marker if you only want to confirm the request reached that step, alongside dedicated negative and positive policy assertions.

### Issue 5 — Filter Reads Principal Before Authentication and Sees Anonymous

**Likely causes:** A global `WebFilter` `@Order` runs before Security, or a custom chain filter sits before `REACTOR_CONTEXT`/authentication.

**Fix:** Adjust its position inside the security chain, read `exchange.getPrincipal()` reactively, and check Reactor Context; never use Servlet `ThreadLocal` `SecurityContextHolder`.

### Issue 6 — POST with a User but Without a Token Is Accepted

**This is a security regression to investigate.** Is `CsrfWebFilter` disabled or ignoring the path? Which chain handled the request? Did a shared client accidentally keep `mutateWith(csrf())`? Was the method actually POST?

**Fix:** Send a fresh request with no token to the exact URL, and inspect the matched chain and CSRF matcher. Never disable CSRF as a "fix."

### Issue 7 — `csrf()` Is Present Yet POST Still Returns 403

**Likely causes:** Missing authority, custom token handler, wrong test client, CSRF token stored in a different session, or the request matched a different chain.

**Fix:** Compare requests with and without the token for the **same principal**, inspect the exception type, repository, and matchers; do not assume every 403 comes from CSRF.

### Issue 8 — OPTIONS Preflight Lacks Marker or Returns 401

**Distinguish:** Missing a post-CORS marker is normal if CORS finished the preflight; returning 401 for an allowed origin points to a wrong CORS source, OPTIONS hitting another chain, or ingress blocking OPTIONS.

**Fix:** Send full `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`; check allow-origin/credentials, security matchers, and CORS filter ordering.

### Issue 9 — CSP Missing Even for Authenticated Users

**Likely causes:** `contentSecurityPolicy(...)` was never enabled (not a default), the request matched another chain, a CDN served the response, or headers were disabled.

**Fix:** Test public and private URLs by response owner; verify `SecurityWebFilterChain` and header writers. Never treat a custom marker as proof CSP is active.

### Issue 10 — HSTS Missing in In-Memory Tests

**Likely causes:** Plain HTTP requests are not considered secure; HSTS applies to HTTPS; TLS terminates at a proxy in production.

**Fix:** Test public HTTPS, trusted forwarded headers, and edge HSTS; do not weaken expected headers to empty if production policy requires HSTS.

### Issue 11 — Firewall Returns 400 in Mock Tests, Yet 404 or 200 Through Gateway

**Likely causes:** Ingress or Reactor Netty rejected or normalized the path differently, a custom rejected handler changed the status, or proxy rewrites altered the path.

**Fix:** Combine direct firewall unit tests, mock context tests, and public staging HTTP checks against canonical requests. Never unconditionally allow encoded slashes or semicolons.

### Issue 12 — `mockUser()` Passes, Real Basic Login or JWT Fails

**Cause:** Mocks bypass credential/cryptographic validation and inject a principal directly into the mock exchange.

**Fix:** Test real HTTP against a user store or test issuer; verify password encoders, decoders, authority converters, and session persistence separately. `mockJwt().authorities(...)` does not test your real JWT claim converter.

### Issue 13 — Tests Have WebFilters, Yet No Fallback Chain

**Likely causes:** Only an `@Order(1)` `/api/**` chain was declared, causing Boot's fallback auto-config to back off. Global WebFilters still run on `/admin/**`, yet Spring Security authorization is not applied.

**Fix:** Add a fallback `SecurityWebFilterChain` with an explicit `anyExchange` policy and test URLs outside narrow matchers.

### Issue 14 — User or Session State Leaks Between Test Cases

**Likely causes:** A shared mutated `WebTestClient` or cookie jar, static mutable markers, or a test storing `Authentication` beyond a single request.

**Fix:** Build a fresh client in `@BeforeEach`, apply `mutateWith(...)` per request, reset test-only state, and avoid unintentional shared `WebSession`/cookies. Parallel tests must isolate identifiers and counters.

### Issue 15 — HTTP Basic Request Accepted Despite Wrong Credentials

**Likely causes:** The request was actually handled by `mockUser()` or a test fixture user store that differs from production; the test checked status without testing the real authentication provider.

**Fix:** Retest over `RANDOM_PORT` with real `Authorization: Basic ...` headers using valid and invalid passwords; never use a mock principal when the goal is verifying real Basic authentication.

## 18. Test Matrix and Review Workflow for WebFilter Changes

### 18.1. Layer-by-Layer Matrix

| Request / Condition | Primary Filter or Layer | Expected Outcome & Evidence |
| --- | --- | --- |
| GET `/public/ping` anonymous | Fallback Security chain + authorization | 200 and Security headers; pre-authz test marker may appear |
| GET `/admin/report` anonymous | Authentication entry point | 401 or chain redirect; handler not invoked |
| GET admin with `ROLE_USER` | Authorization | 403; do not confuse with missing CSRF |
| GET admin with `ROLE_ADMIN` | Mock auth + authorization | 200, expected body and headers |
| POST `/orders` valid user, no CSRF | `CsrfWebFilter` | 403 before business handler |
| POST `/orders` user + `csrf()` | CSRF + authorization | Passes Security; handler returns expected response |
| OPTIONS `/orders` allowed origin | `CorsWebFilter` | Proper CORS response; no user required |
| OPTIONS `/orders` untrusted origin | `CorsWebFilter` | No `Access-Control-Allow-Origin` granted |
| GET `/admin;v=1/report` | HTTP firewall (6.4+) or parser | Malformed request rejected; source identified |
| GET API admin missing scope | API Security chain + authorization | 403; API marker if probe sits before authz |
| GET `/unknown` anonymous | Browser fallback chain | Blocked by authentication/authorization, no bypass |
| GET frontend HTML over HTTPS | Header writer or CDN/edge | CSP, HSTS, nosniff per response owner |
| Login/logout with WebSession | Authentication / CSRF / session | Token and session lifecycle behave properly |
| HTTP Basic wrong password over TCP | Real `AuthenticationManager`/provider | 401, no `mockUser()` |
| Bad signature / expired JWT over TCP | Real `ReactiveJwtDecoder` | 401; distinct from 403 missing scope |
| HTTP request with custom client filter | Client `ExchangeFilterFunction` | Outgoing client request/headers modified; proves nothing about server filters |

A request can be halted **before** the filter you are observing. Do not turn "the marker must appear on every response" into a rule: that would enforce the wrong filter order. Identify **which filters are allowed to short-circuit** and test each security decision with explicit status, header, and body assertions.

### 18.2. Six-Step Workflow for Changing a Custom WebFilter

1. **Determine scope:** Is the filter a global `WebFilter` or tied to an API/browser `SecurityWebFilterChain`? List affected URLs and methods.
2. **Choose order:** Specify the `SecurityWebFiltersOrder` anchor or global `@Order`. Avoid placing it before authentication if it needs an authenticated identity.
3. **Prepare test fixtures:** Include a public controller, protected GET, state-changing POST, CORS source, user store, and fallback chain.
4. **Test before/after behavior:** Cover regular USER vs ADMIN, missing vs valid CSRF, allowed vs denied CORS, security headers, and negative URLs.
5. **Verify no double registration:** Confirm the filter is not simultaneously a global bean and a per-chain filter unless intentionally designed and tested.
6. **Verify over real HTTP:** If the filter touches sessions, forwarding, raw URIs, cookies, or credentials, add `RANDOM_PORT`/staging HTTPS tests alongside mock context tests.

### 18.3. Matching Test Tiers to Cost

```text
WebFilter Unit Test
  - invoke filter.filter(exchange, chain) directly
  - assert markers, publisher completion, chain delegation
      |
      v
Mock WebFlux Integration
  - bindToApplicationContext + apply(springSecurity)
  - authentication, authorization, CSRF, CORS, headers, chain selection
      |
      v
SpringBootTest RANDOM_PORT
  - real HTTP parser, Basic/JWT decoders, cookies, real sessions
      |
      v
Staging HTTPS / Browser E2E
  - TLS proxy, CDN, HSTS, CSP, browser CORS, SameSite/cookies
```

Keep most policy checks in fast mock integration tests, while **preserving** high-value live HTTP tests—the two tiers mitigate different classes of risk.

## 19. Practice Exercises

### Exercise 1 — Proving Tests Run Security

Create a `DemoController` with `GET /admin/report`. Compare `WebTestClient.bindToController(...)` against `bindToApplicationContext(...).apply(springSecurity())`. Why can the first return 200 for anonymous requests while the second blocks them? Explain why the bug is not in the business handler.

### Exercise 2 — Filter Inside a Chain

Add a test-only `WebFilter` via `ServerHttpSecurity.addFilterBefore(..., SecurityWebFiltersOrder.AUTHORIZATION)` writing `X-Test-Security-Chain`. Test public GET, admin GET as USER, admin GET as ADMIN, and POST without CSRF. On which requests might the marker be absent even when Security works properly?

### Exercise 3 — Global Filter vs Per-Chain Filter

Declare a global `WebFilter` with `@Order(Ordered.HIGHEST_PRECEDENCE)` and a filter inside the API chain. Test `/api/admin/**`, `/admin/**`, and `/unknown`. Prove the global filter runs across all URLs while the API marker appears only on the API chain. Do not use markers as proof of authorization.

### Exercise 4 — Double Registration

Register the same `WebFilter` both in the global context and via `addFilterAfter(...)` in a chain; use a test-scoped counter to measure invocations. Fix the config so the filter runs once, and explain why double registration is dangerous when filters have side effects.

### Exercise 5 — Order Before/After Authorization

Add two probes before and after `SecurityWebFiltersOrder.AUTHORIZATION`. Call `GET /admin/report` as USER and as ADMIN. Why might a 403 request trigger only the "before" probe? Repeat with `POST /orders` missing CSRF and analyze why neither probe may run.

### Exercise 6 — Independent CSRF and CORS

Keep CSRF enabled for browser sessions. Test `POST /orders` with and without `csrf()`. Also test OPTIONS with an allowlisted origin and an untrusted origin. Why does CORS OPTIONS not need to reach `AuthorizationWebFilter`, whereas cookie-backed POST still requires CSRF?

### Exercise 7 — Slice Test Missing Config

Create `@WebFluxTest(DemoController.class)`. Observe behavior when `DemoSecurityConfig` and `DemoCorsConfig` are not imported. Add `@Import` and a test user store. Add two negative tests (USER admin 403, POST without CSRF 403) to prove the slice enforces Security.

### Exercise 8 — Multi-Chain and Fallback

Create an `@Order(1)` API chain matching `/api/**` and an `@Order(2)` browser fallback chain using distinct test-only markers. Verify `/api/admin/report` requires `SCOPE_admin`, `/admin/report` requires `ROLE_ADMIN`, and anonymous `/unknown` is blocked. Then intentionally change the fallback to `@Order(0)` and explain why the API chain is no longer selected.

### Exercise 9 — Reactive Firewall

On Spring Security 6.4+, test `StrictServerWebExchangeFirewall` with `StepVerifier` on `/admin;mode=1/report`. Then test via `WebTestClient` and staging ingress. Explain why an HTTP 400 can originate from a proxy or parser rather than Spring's firewall.

### Exercise 10 — Migrating a Mock Test to Real HTTP

A `mockUser("admin")` test allows `GET /admin/report`. Write a `RANDOM_PORT` test sending real Basic credentials plus a wrong-password test. If the app uses a Resource Server, substitute a signed JWT from a test issuer. List the risks mock tests miss: password encoders, JWT decoders, session cookies, HSTS, and forwarded headers.

## 20. Pre-Merge Checklist for Test and Security Configurations

- [ ] Web stack is **Reactive WebFlux**; Servlet `FilterChainProxy`/`SecurityFilterChain` is never mixed with Reactive `WebFilterChainProxy`/`SecurityWebFilterChain`.
- [ ] Tests attach `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` or a verified equivalent.
- [ ] Test `ApplicationContext` contains the target controllers/routers, custom `SecurityWebFilterChain` beans, CORS sources, and dependencies.
- [ ] `@WebFluxTest` imports required security configs; protections are never weakened just to bypass missing-bean errors.
- [ ] Client `ExchangeFilterFunction`, global `WebFilter`, and security-chain `WebFilter` are clearly distinguished.
- [ ] No filter is doubly registered as a global bean, mock `webFilter(...)`, and `addFilterBefore(...)`.
- [ ] Custom security filters sit at the right `SecurityWebFiltersOrder` and never call `block()` or subscribe manually.
- [ ] Principal inspection runs after `SecurityContext` population and reads Reactor Context per reactive contracts.
- [ ] Anonymous, USER, ADMIN, and fallback URL tests exist—not only 200 assertions.
- [ ] Browser POST with an authenticated user but missing CSRF is blocked; valid tokens succeed; invalid/stale tokens are tested when using custom repositories.
- [ ] CORS preflight succeeds for allowlisted origins and grants no allow-origin for untrusted origins; OPTIONS is not accidentally blocked by auth.
- [ ] CSP is verified on the actual HTML response, nosniff on app responses, and HSTS over public HTTPS.
- [ ] Reactive firewall (Security 6.4+) is tested against malformed URLs; semicolons/encoded slashes are not casually enabled.
- [ ] Multi-chain `@Order` and `securityMatcher` are tested, with a fallback chain covering URLs outside narrow matchers.
- [ ] `mockUser()`/`mockJwt()` are not confused with real password or JWT signature verification; live HTTP credential tests exist.
- [ ] Login, logout, and session cookies are tested with cookie-preserving HTTP clients; credentials are never logged.
- [ ] Test data, probe headers, and counters live only in test profiles and never leak internals in production.
- [ ] Negative tests clearly distinguish 400/401/403/404 causes, and staging HTTP tests cover proxy/ingress path handling.

## 21. Official References

1. [Spring Security — WebTestClient Security Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html) — `bindToApplicationContext` and `apply(springSecurity())`.
2. [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html) — `ServerHttpSecurity`, `SecurityWebFilterChain`, multi-chain, `@Order`, and fallback.
3. [Spring Security API — ServerHttpSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.html) — `securityMatcher`, `addFilterAt`, `addFilterBefore`, and `addFilterAfter`.
4. [Spring Security API — SecurityWebFiltersOrder](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/SecurityWebFiltersOrder.html) — ordering anchors for CSRF, CORS, authentication, authorization, and headers.
5. [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html) — mock controller, router, application context, live server, and client configuration.
6. [Spring Framework API — WebTestClient.MockServerSpec](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/test/web/reactive/server/WebTestClient.MockServerSpec.html) — `webFilter(WebFilter...)`, `webSessionManager(...)`, and `apply(MockServerConfigurer)`.
7. [Spring Framework — WebFlux Reactive Core](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html) — `WebFilter`, `WebExceptionHandler`, `@Order`, and the WebHandler pipeline.
8. [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html) — `@WebFluxTest`/`@SpringBootTest`, importing custom Security chains, and test slices.
9. [Spring Security — Reactive Test Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html), [Testing with CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html), [OAuth 2.0 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html) — `mockUser()`, `csrf()`, `mockJwt()`, and mutators.
10. [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html), [Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html), and [Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html) — specific protection layers.
11. [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html) — `StrictServerWebExchangeFirewall` and rejection handlers.
12. [Spring Boot — Reactive Web Filters](https://docs.spring.io/spring-boot/reference/web/reactive.html) — auto-registration of global `WebFilter` beans and ordering relative to the Spring Security proxy.

**Self-assessment:** How does `WebTestClient.configureClient().filter(...)` differ from `ServerHttpSecurity.addFilterBefore(...)`? Does `@Order` on `SecurityWebFilterChain` mean the same thing as `SecurityWebFiltersOrder`? Why can `bindToController` return 200 to anonymous users even when production protects `/admin/**`? Why should you never register the same `WebFilter` as both a global bean and a per-chain filter? Can an OPTIONS preflight without a pre-authorization marker still be correct behavior? And how do you prove CSRF, CORS, CSP/HSTS, the HTTP firewall, fallback chains, and sessions remain protected after changing filter order?
