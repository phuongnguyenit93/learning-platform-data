# bindToApplicationContext and WebFlux Test Configuration

## 1. Building WebTestClient from the Application Context

In the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module, WebTestClient can be built directly from a **Reactive ApplicationContext** to test controllers, routers, and WebFilters within the same application pipeline. This approach is useful when you need to test Spring Security WebFlux without starting an HTTP server or opening a TCP port.

With **WebTestClient.bindToApplicationContext(context)**, Spring Test looks up the WebHandler in the application context and builds an in-memory mock web server. For security rules to be enforced, you need to integrate **SecurityWebFilterChain** into the mock client using **apply(springSecurity())** from spring-security-test.

This lesson focuses on configuring WebFlux tests with an application context and verifying that the filter chain actually runs. After this lesson, you will be able to:

- Build a WebTestClient from a Reactive ApplicationContext.
- Integrate Spring Security WebFlux using springSecurity().
- Distinguish bindToApplicationContext from bindToController and bindToServer.
- Test public endpoints, authenticated endpoints, and role-protected endpoints.
- Use HTTP Basic credentials in a mock exchange and use mockUser() for authorization tests.
- Test CSRF for state-changing requests.
- Recognize what mock application context tests do not prove about HTTP connectors and networking.

## 2. What Components Does ApplicationContext Need?

A WebFlux application can include the following main components:

| Component | Role |
| --- | --- |
| **Reactive ApplicationContext** | Holds beans, WebFlux configuration, controllers/routers, and security components |
| **WebHandler** | Entry point for handling WebFlux requests |
| **WebFilter** | Processes requests/responses in the Reactive pipeline |
| **SecurityWebFilterChain** | Contains Spring Security WebFilters and authentication/authorization rules |
| **WebTestClient** | Sends test requests and asserts responses |
| **springSecurity()** | Attaches Spring Security configuration to a mock WebTestClient built from the context |

With Spring Security WebFlux, security configuration is typically declared using **@EnableWebFluxSecurity** and a **SecurityWebFilterChain** bean. When building a mock client from the application context, make sure the test context actually contains this bean.

~~~mermaid
flowchart TD
    A["Reactive ApplicationContext"] --> B["WebHandler"]
    A --> C["SecurityWebFilterChain"]
    A --> D["Controller / RouterFunction"]
    E["WebTestClient.bindToApplicationContext(context)"] --> F["In-memory mock web server"]
    F --> G["WebHandler"]
    G --> H["WebFilter pipeline"]
    H --> I["Spring Security WebFilter chain"]
    I --> J["Controller / RouterFunction"]
    J --> K["Response returned to test"]
    C -. "apply(springSecurity())" .-> I
~~~

**bindToApplicationContext does not automatically mean every security bean has been applied properly.** Use springSecurity() when building the mock client and verify that an anonymous request is blocked. If the test still returns 200 for an endpoint requiring authentication, check whether SecurityWebFilterChain exists in the context and has been attached to the client.

## 3. Distinguishing the Three Common Bind Modes

| Setup Method | Scope | Uses Full ApplicationContext? | Real HTTP Server/Socket? |
| --- | --- | --- | --- |
| **bindToController(...)** | Specified controller | No | No |
| **bindToApplicationContext(...)** | WebHandler, WebFilters, and handlers from the context | Yes | No |
| **bindToServer()** | Connects to a running server | Server has its own context | Yes |

### bindToController

This approach is suitable for narrow controller testing. It does not automatically load the full application configuration, so you should not assume that production WebFilters or SecurityWebFilterChain participate in the request. If you want to test security, you need to configure the pipeline manually or use the application context.

### bindToApplicationContext

This approach builds a mock WebFlux server from the existing context. It is the right choice when you need to test the interaction between controllers, WebFilters, and Spring Security in the application configuration. **apply(springSecurity())** connects SecurityWebFilterChain to the mock client.

### bindToServer

This approach sends requests through an HTTP connector to a running server. It is suitable for testing ports, connectors, HTTP serialization, TLS, and transport-level cookie/header behavior. It does not use apply(springSecurity()) because the filter chain already runs inside the server.

This lesson uses **bindToApplicationContext** to focus on WebFlux test configuration. The mock server still executes the application pipeline in memory, but does not open sockets and does not test TLS or a reverse proxy.

## 4. Sample WebFlux Configuration

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring WebFlux, JUnit 5, and spring-security-test. Key dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

If the goal is a pure WebFlux application, do not add spring-boot-starter-web at the same time. When both MVC and WebFlux starters are present, Spring Boot may choose MVC as the application type depending on configuration.

### 4.1. SecurityWebFilterChain

The configuration below permits access to /public, requires role USER for /api/profile, role ADMIN for /api/admin, and denies all remaining routes.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.provisioning.MapReactiveUserDetailsService;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class SecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/public").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/profile").hasRole("USER")
                .pathMatchers(HttpMethod.GET, "/api/admin").hasRole("ADMIN")
                .pathMatchers(HttpMethod.POST, "/api/action").hasRole("USER")
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    MapReactiveUserDetailsService reactiveUsers() {
        UserDetails alice = User.withUsername("alice")
            .password("{noop}secret")
            .roles("USER")
            .build();

        UserDetails admin = User.withUsername("admin")
            .password("{noop}admin-secret")
            .roles("ADMIN")
            .build();

        return new MapReactiveUserDetailsService(alice, admin);
    }
}
~~~

The {noop} password prefix is only for test examples. Real-world applications require a proper PasswordEncoder and a secure user store.

WebFlux CSRF protection is enabled by default. The GET requests in the example do not need a CSRF token; POST /api/action requires a valid token. Do not disable CSRF just to simplify tests if the application uses credentials automatically sent by browsers.

### 4.2. Reactive Controller

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiController {

    @GetMapping("/public")
    Mono<String> publicEndpoint() {
        return Mono.just("public");
    }

    @GetMapping("/api/profile")
    Mono<String> profile(Principal principal) {
        return Mono.just(principal.getName());
    }

    @GetMapping("/api/admin")
    Mono<String> admin(Principal principal) {
        return Mono.just("admin:" + principal.getName());
    }

    @PostMapping("/api/action")
    Mono<String> action(Principal principal) {
        return Mono.just("accepted:" + principal.getName());
    }
}
~~~

The handlers return **Mono** to fit the Reactive model. Principal is provided from the request's SecurityContext. If the request is unauthenticated, Spring Security blocks the request before the controller is invoked.

## 5. Building WebTestClient with bindToApplicationContext

This is the central configuration of the lesson:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class WebTestClientContextTest {

    @Autowired
    ApplicationContext applicationContext;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient
                .bindToApplicationContext(applicationContext)
                .apply(springSecurity())
                .configureClient()
                .build();
    }
}
~~~

Step-by-step explanation:

1. **@SpringBootTest(webEnvironment = MOCK)** loads the application context without starting a real HTTP server.
2. **@Autowired ApplicationContext** retrieves the context containing controllers, WebFlux infrastructure, and SecurityWebFilterChain.
3. **bindToApplicationContext(applicationContext)** builds a mock WebTestClient based on the context.
4. **apply(springSecurity())** attaches the WebFlux security chain to the mock exchange.
5. **configureClient().build()** finalizes the client for tests to share.

With this manual setup, **@AutoConfigureWebTestClient** is not needed for Spring Boot to auto-inject a client. The test creates the client itself in **@BeforeEach**. If you use **@WebFluxTest** instead of **@SpringBootTest**, make sure the security configuration and dependent beans are brought into the slice via **@Import** or an appropriate configuration mechanism.

## 6. Testing Anonymous and HTTP Basic Requests

HTTP Basic in the example allows testing credentials sent in the request. Even though it is a mock server, the request still runs through AuthenticationWebFilter and the configured ReactiveUserDetailsService.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.web.reactive.server.WebTestClient;

@Test
void publicEndpointDoesNotRequireAuthentication() {
    client.get()
            .uri("/public")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("public");
}

@Test
void anonymousCannotReadProfile() {
    client.get()
            .uri("/api/profile")
            .exchange()
            .expectStatus().isUnauthorized();
}

@Test
void validBasicCredentialsCanReadProfile() {
    client.get()
            .uri("/api/profile")
            .headers(headers -> headers.setBasicAuth("alice", "secret"))
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");
}

@Test
void invalidBasicCredentialsAreRejected() {
    client.get()
            .uri("/api/profile")
            .headers(headers -> headers.setBasicAuth("alice", "wrong"))
            .exchange()
            .expectStatus().isUnauthorized();
}
~~~

These test methods belong inside **WebTestClientContextTest** from the previous section, where client is built in setUp(). Unused imports can be removed; building the client already invokes bindToApplicationContext via WebTestClient.

**Key point:** **setBasicAuth(...)** sends credentials on the request. Spring Security still has to verify the username/password through AuthenticationManager and ReactiveUserDetailsService. This tests credential authentication in the mock pipeline, which differs from attaching a simulated Authentication with mockUser().

## 7. Using mockUser() for Authorization Testing

When the question is simply "can a user with role USER access this endpoint?", you can use **mockUser()**. This configurer prepares the SecurityContext for the mock exchange to test authorization rules without repeating the HTTP Basic authentication flow.

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

@Test
void mockUserWithUserRoleCanReadProfile() {
    client.mutateWith(mockUser("alice").roles("USER"))
            .get()
            .uri("/api/profile")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("alice");
}

@Test
void mockUserWithoutAdminRoleCannotReadAdminEndpoint() {
    client.mutateWith(mockUser().roles("USER"))
            .get()
            .uri("/api/admin")
            .exchange()
            .expectStatus().isForbidden();
}

@Test
void mockAdminCanReadAdminEndpoint() {
    client.mutateWith(mockUser("admin").roles("ADMIN"))
            .get()
            .uri("/api/admin")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("admin:admin");
}
~~~

**mockUser() does not check passwords, the Basic header, or UserDetailsService.** It is suitable for authorization tests. When you need to prove that real credentials are verified, use the HTTP Basic requests in section 6. Do not use mockUser() to conclude that login filters or production authentication are working.

## 8. Testing CSRF for State-Changing Requests

WebFlux security enables CSRF protection by default. A POST /api/action request missing a valid token is rejected before the handler executes. You can use spring-security-test's **csrf()** configurer to add a token for the mock request.

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@Test
void postWithoutCsrfIsForbidden() {
    client.mutateWith(mockUser().roles("USER"))
            .post()
            .uri("/api/action")
            .exchange()
            .expectStatus().isForbidden();
}

@Test
void postWithCsrfAndAuthenticatedUserIsAccepted() {
    client.mutateWith(mockUser().roles("USER"))
            .mutateWith(csrf())
            .post()
            .uri("/api/action")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("accepted:user");
}
~~~

The CSRF configurer generates a valid test token using the Reactive mechanism. In a real application, the client must send the token as configured by the application, typically via a cookie/header or form parameter. If the API uses a bearer token in the Authorization header explicitly set by the client, the CSRF policy may be configured differently; evaluate based on how credentials are sent by the browser.

## 9. When Using bindToController or WebFlux Slice Tests

### bindToController does not automatically carry the context's security configuration

Example:

~~~java
WebTestClient client = WebTestClient
        .bindToController(new ApiController())
        .build();
~~~

This client tests the specified controller. It does not automatically load the SecurityWebFilterChain bean from the application context. If the goal is to test the application's security, use bindToApplicationContext(...).apply(springSecurity()) or manually build the required filter chain.

### @WebFluxTest requires importing security configuration

**@WebFluxTest** loads only part of the application configuration. If the security configuration is not part of the slice, the test may not see SecurityWebFilterChain or UserDetailsService. You can bring in the required configuration with **@Import(SecurityConfig.class)** and provide mocks/stubs for beans outside the slice scope.

You should not add a test configuration that opens all endpoints just to test a controller and then use that result as evidence that production endpoints are protected. Test the actual security configuration the application intends to deploy.

## 10. What bindToApplicationContext Does Not Verify

| Item | Testable with Mock Context? | Requires Real HTTP Server? |
| --- | --- | --- |
| Controllers, RouterFunction | Yes | Not required |
| WebFilters and SecurityWebFilterChain | Yes, when fully configured | Not required |
| Authentication and authorization in the pipeline | Yes | Not required |
| HTTP Basic header in mock exchange | Can test how the application handles the header | Real server needed to verify connector/wire |
| TCP socket and port binding | No | Yes |
| TLS handshake and certificate | No | Yes |
| Connector, compression, and server-specific behavior | Not completely | Yes |
| Cookies through HTTP connector and client cookie jar | Can test response logic | Yes if real transport needs verification |
| Reverse proxy/load balancer | No | Yes in the corresponding integration environment |

Mock context tests provide strong evidence for the WebFlux pipeline and security rules in the application context. They do not prove that the real server starts, TLS is configured properly, cookies are handled properly by browsers, or reverse proxies forward headers accurately. When you need that evidence, add tests using **@SpringBootTest(webEnvironment = RANDOM_PORT)** or **bindToServer()**.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Anonymous user can still access authenticated endpoint | apply(springSecurity()) not called, context lacks SecurityWebFilterChain, or wrong matcher | Check the chain bean and mock client setup |
| springSecurity() cannot find chain | Test slice does not import WebFlux security config | Use @Import or @SpringBootTest appropriately |
| HTTP Basic always returns 401 | Wrong username/password, UserDetailsService not loaded, or invalid password format | Check the user bean and PasswordEncoder |
| mockUser test returns 200 but Basic credentials fail | mockUser bypasses credential verification | Use a dedicated HTTP Basic test |
| Role USER can access admin | Misused authorities()/roles() or wrong matcher | Remember roles("ADMIN") creates authority ROLE_ADMIN |
| POST returns 403 even though user has role | Missing CSRF token | Use mutateWith(csrf()) in the test |
| Controller not found | bindToController or test slice does not load the desired handler | Use the right application context and mappings |
| Mock test passes but real HTTP fails | Connector, port, TLS, cookie, or serialization | Add RANDOM_PORT/bindToServer tests |

## 12. Hands-On Exercises

1. Build a client with bindToApplicationContext and springSecurity(). Send an anonymous request to /api/profile and verify 401.
2. Send valid and invalid HTTP Basic credentials. Compare the authentication results.
3. Use mockUser().roles("USER") to read the profile and call the admin endpoint; verify 200 and 403 respectively.
4. Send POST /api/action without a CSRF token and then with csrf(). Compare the responses.
5. Temporarily remove apply(springSecurity()) in a separate test and observe why the result no longer proves SecurityWebFilterChain.
6. Switch the test to @WebFluxTest, import SecurityConfig and the required UserDetailsService; verify that the filter chain is still applied.
7. Write a separate RANDOM_PORT test to compare the same requests through a real HTTP connector.

A WebTestClient built from the application context can deeply test controllers, WebFilters, and Spring Security WebFlux in a unified pipeline. Reliable evidence requires confirming **the right context, the right SecurityWebFilterChain, the right way of attaching security to the client, and the right type of Authentication the test intends to verify**. When you clearly separate mock principals from real credentials, tests tell you accurately how the application is protecting its endpoints.
