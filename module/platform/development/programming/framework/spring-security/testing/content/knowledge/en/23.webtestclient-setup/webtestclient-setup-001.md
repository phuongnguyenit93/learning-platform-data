# WebTestClient with a Mock Server vs. a Real HTTP Connection

## 1. The Same API Tested at Two Levels

In the **WebTestClient Setup** chapter of the **SPRING_SECURITY_TESTING** module, WebTestClient is the HTTP test client for Spring WebFlux. It can send requests to an in-memory web handler or connect to a running HTTP server. Both approaches use the same fluent API, but they verify different layers of the application.

A **mock server** runs the WebFlux pipeline in the same test process without opening a TCP port. This approach is fast and convenient for testing controllers, WebFilters, Spring Security, and how the application builds responses. A **real HTTP connection** sends requests through the running server's connector, passing over real sockets and the HTTP stack; it is suitable for testing server configuration, network communication, cookies, headers, and HTTP-level integration.

After this lesson, you will be able to:

- Distinguish between bindToController, bindToApplicationContext, and bindToServer.
- Set up WebTestClient with Spring Security for a mock WebFlux server.
- Connect WebTestClient to a running application using RANDOM_PORT or a real URL.
- Know when to use mockUser/mockJwt and when to send credentials or a bearer token over HTTP.
- Choose the right testing level for the question you need to verify.
- Avoid drawing conclusions about networking, cookies, or TLS from an in-memory mock server alone.

## 2. Two Ways to Run WebTestClient

### Mock server: invoking the WebFlux pipeline in memory

With a mock server, WebTestClient sends requests directly to a WebHandler or controller built for the test. There is no TCP socket and no need to start an HTTP connector such as Reactor Netty or Tomcat.

Common setup methods:

| Setup Method | Scope Tested | Points to Note |
| --- | --- | --- |
| **bindToController(...)** | One or more specified controllers | Narrow test scope; does not automatically load the full application configuration |
| **bindToRouterFunction(...)** | RouterFunction and functional handlers | Suitable for functional endpoints; filters and security must be configured appropriately |
| **bindToApplicationContext(...)** | WebFlux application context, WebHandler, and configured WebFilters | Suitable for testing Spring Security together with controllers in the application context |
| **bindToServer()** | Connects to a running HTTP server | Requires the server URL/port; requests go through a real HTTP connector |

When using **bindToApplicationContext**, you should apply **springSecurity()** to integrate Spring Security's WebFilterChainProxy into the mock WebTestClient setup:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.springframework.context.ApplicationContext;
import org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers;
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient client = WebTestClient
        .bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
~~~

This approach still runs the WebFilter chain and the application's security rules, but does not pass through TCP, a TLS handshake, a connector, or a reverse proxy. If you only use **bindToController**, you should not assume that the security configuration of the entire application context has been included in the client.

### Real HTTP connection: calling a running server

With **bindToServer()**, WebTestClient acts as an HTTP client. It sends requests to a server address, for example:

~~~java
WebTestClient client = WebTestClient
        .bindToServer()
        .baseUrl("http://localhost:8080")
        .build();
~~~

The server must be started beforehand. In a Spring Boot test, a convenient approach is to use **@SpringBootTest(webEnvironment = RANDOM_PORT)** and **@AutoConfigureWebTestClient** so Spring Boot provides a WebTestClient pointing to the server started for the test.

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class RealHttpServerTest {

    @Autowired
    WebTestClient webTestClient;
}
~~~

With this approach, requests go through the application's real HTTP server. In a WebFlux project using Reactor Netty, it passes through the Netty HTTP server; the actual connector configuration, codecs, port, headers, and cookies participate in request processing.

## 3. Request Path Diagram

~~~mermaid
flowchart TD
    A["Test calls WebTestClient"] --> B{"Choose bind mode"}
    B -->|"bindToApplicationContext"| C["In-memory mock WebHandler"]
    C --> D["WebFilter chain / Spring Security"]
    D --> E["Controller or RouterFunction"]
    E --> F["Response returned directly to test"]
    B -->|"bindToServer"| G["HTTP client connector"]
    G --> H["TCP / HTTP server connector"]
    H --> I["WebFilter chain / Spring Security"]
    I --> J["Controller or RouterFunction"]
    J --> K["HTTP response over network to test"]
~~~

Both paths can test controller logic and Spring Security. The difference is that the mock server skips the network transport layer and HTTP connector. Therefore, mock server results do not prove that the real server binds to the right port, handles TLS properly, receives headers/cookies over the network, or works properly behind a reverse proxy.

## 4. Preparing a Sample WebFlux Application

The example uses **Spring Boot 3.x**, **Spring Security 6.x**, Spring WebFlux, JUnit 5, and spring-security-test. Key dependencies:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
~~~

Do not add spring-boot-starter-web at the same time if the goal is a pure WebFlux application; Spring Boot may prioritize MVC when both web starters are present.

### 4.1. Security Configuration

The sample application uses HTTP Basic for the GET /api/me endpoint. HTTP Basic keeps the example focused on sending credentials on the request without depending on a login session.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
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
                .pathMatchers("/api/me").authenticated()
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

        return new MapReactiveUserDetailsService(alice);
    }
}
~~~

The password **{noop}secret** is only used in test examples so that encoder configuration does not obscure the main topic. Real-world applications must use an appropriate PasswordEncoder and manage credentials securely.

### 4.2. Reactive Controller

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiController {

    @GetMapping("/public")
    Mono<String> publicEndpoint() {
        return Mono.just("public");
    }

    @GetMapping("/api/me")
    Mono<String> currentUser(Principal principal) {
        return Mono.just(principal.getName());
    }
}
~~~

The /api/me endpoint requires Authentication. With HTTP Basic, the request must send a valid Authorization header. Requests without credentials are rejected with 401 according to the default Basic authentication entry point.

## 5. Building a Mock Server from the Application Context

A mock server is suitable when you want to test the WebFlux filter chain and controllers without opening a network port. The following example uses the application context and applies Spring Security:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;


@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class MockWebTestClientTest {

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

    @Test
    void validBasicCredentialsReachProtectedEndpoint() {
        client.get()
                .uri("/api/me")
                .headers(headers -> headers.setBasicAuth("alice", "secret"))
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("alice");
    }

    @Test
    void missingCredentialsAreRejected() {
        client.get()
                .uri("/api/me")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void publicEndpointDoesNotRequireCredentials() {
        client.get()
                .uri("/public")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("public");
    }
}
~~~

In this test:

- **@SpringBootTest(webEnvironment = MOCK)** loads the application context without starting a real HTTP server.
- **bindToApplicationContext(...)** builds a mock WebTestClient from the WebFlux context.
- **apply(springSecurity())** adds Spring Security configuration for the mock exchange.
- The Basic header is sent via **setBasicAuth(...)**, so the authentication filter still validates the username/password according to the application configuration.

You can use **mutateWith(mockUser())** or **mutateWith(mockJwt())** in appropriate authorization tests. Those configurers create an Authentication for the test to verify access rules. They do not replace testing credentials or tokens sent over HTTP and verified by the server.

### 5.1. When Using bindToController

Narrow example:

~~~java
WebTestClient client = WebTestClient
        .bindToController(new ApiController())
        .build();
~~~

This approach is useful for testing a controller in isolation, but it does not automatically load the entire Spring application context. If you need to test Spring Security, you must configure the corresponding WebFilters/security chain or switch to **bindToApplicationContext** to test with the application configuration.

Do not conclude that a production endpoint is protected just because a bindToController test returns 401 or 200; verify that the intended filter chain is actually running in the test.

## 6. Real HTTP Connection with Spring Boot RANDOM_PORT

When you want to test a real server, let Spring Boot start the application on a random port and inject WebTestClient:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class RealWebTestClientTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void validCredentialsAreAcceptedByRunningServer() {
        webTestClient.get()
                .uri("/api/me")
                .headers(headers -> headers.setBasicAuth("alice", "secret"))
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("alice");
    }

    @Test
    void anonymousRequestIsRejectedByRunningServer() {
        webTestClient.get()
                .uri("/api/me")
                .exchange()
                .expectStatus().isUnauthorized();
    }
}
~~~

WebTestClient is configured by Spring Boot to connect to the running server. You can use **bindToServer()** manually when a test needs a server outside the application context:

~~~java
WebTestClient client = WebTestClient
        .bindToServer()
        .baseUrl("http://localhost:8080")
        .build();
~~~

When using bindToServer, the test is responsible for ensuring the server is ready and the URL is correct. With RANDOM_PORT, Spring Boot manages choosing the port and starting the server within the test lifecycle.

**Do not call apply(springSecurity()) on a client connected to a real server.** The Security WebFilter chain is already inside the running application. Send credentials or tokens via headers/cookies like a normal HTTP client.

## 7. Differences in What Mock Server and Real HTTP Test

| Item | In-Memory Mock Server | Real HTTP Connection |
| --- | --- | --- |
| Controllers and handlers | Yes | Yes |
| WebFilter and Spring Security chain | Yes if fully configured | Yes, from the running server |
| TCP socket and HTTP connector | No | Yes |
| Port binding and server startup | No | Yes |
| TLS handshake and certificate | No | Yes if the test server enables HTTPS |
| Cookie and Set-Cookie | Can test response logic | Tested through the real HTTP stack; client still needs to send cookies back |
| Header and body serialization | Tested within the mock pipeline | Tested through the real HTTP connector |
| Reverse proxy/load balancer | No | Only if the test environment includes those components |
| Speed and cost | Usually faster | Usually slower and requires server management |
| Scope of defects detected | WebFlux/security logic | Logic plus HTTP/server/network integration issues |

A mock server is still a valuable test, not just a simple fake controller stub. When bound via bindToApplicationContext, it can execute the WebHandler, WebFilter, and SecurityWebFilterChain from the application context. However, it cannot prove network-layer behavior because that layer is not started.

## 8. Mock Authentication Is Not the Same as Real Credentials over HTTP

Spring Security Test provides Reactive utilities:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockUser().roles("USER"))
        .get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isOk();

client.mutateWith(mockJwt().jwt(jwt -> jwt.subject("alice")))
        .get()
        .uri("/api/orders")
        .exchange()
        .expectStatus().isOk();
~~~

These configurers are very useful for testing authorization with a pre-built principal or JWT. They modify the mock exchange/test security context; they do not verify that the real server reads and validates the Authorization header over the wire.

When testing **real HTTP**, send actual authentication information:

- HTTP Basic: use **headers.setBasicAuth(username, password)**.
- Bearer JWT: send **Authorization: Bearer <token>** using a test token signed with a key matching the configured JwtDecoder/JWK.
- OAuth2 login: test redirects/callbacks and session/cookies according to the real flow, or use dedicated mock authentication tests when only testing authorization.
- Cookie session: extract Set-Cookie from the login response and send the cookie back on subsequent requests.

With JWT, **mockJwt() does not verify the signature, issuer, audience, or expiration of a real token**. If you need to test the decoder, generate a valid test token or configure a test JWK/decoder and send the bearer token over real HTTP.

## 9. Cookies, Sessions, and Multiple Requests

WebTestClient should not be treated like a browser that automatically stores cookies across every exchange. When you need to test session persistence, extract the cookie from the login response and send it back on the next request.

Conceptual example for a login endpoint that returns Set-Cookie:

~~~java
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.web.reactive.function.BodyInserters;

EntityExchangeResult<String> login = client.post()
        .uri("/login")
        .body(BodyInserters.fromFormData("username", "alice")
                .with("password", "secret"))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectBody(String.class)
        .returnResult();

String sessionCookie = login.getResponseCookies()
        .getFirst("SESSION")
        .getValue();

client.get()
        .uri("/api/me")
        .cookie("SESSION", sessionCookie)
        .exchange()
        .expectStatus().isOk();
~~~

The cookie name **SESSION** in the example is illustrative. The actual name depends on WebSessionIdResolver and the application configuration. If the application uses Spring Session or a differently named cookie, extract the exact cookie from the login response. CSRF must also be handled according to the application configuration when sending state-changing requests.

This login snippet assumes form login is enabled in the application. If CSRF is enabled, POST /login must carry a valid CSRF token; the form body above is abbreviated to highlight extracting and resending the cookie. The example will not run as-is with the HTTP Basic configuration in section 4.

On a mock server, this approach tests session/cookie logic inside the WebFlux pipeline. On a real HTTP server, it additionally tests how cookies are issued and sent through the HTTP connector. To verify that a browser enforces Secure, SameSite, and Domain according to spec, you need to test with a browser or an HTTP client that supports a cookie jar and matching rules.

## 10. Choosing the Test Level by Question

| Question | Appropriate Approach |
| --- | --- |
| Does the controller return the right body? | bindToController or bindToApplicationContext |
| Does the Spring Security WebFilter chain block anonymous requests? | bindToApplicationContext + springSecurity() |
| Are roles or authorities handled properly? | Mock server + mockUser/mockJwt |
| Are HTTP Basic credentials verified by the application? | Mock server with Authorization Basic; real HTTP if you need to verify the connector |
| Does the server bind the port and start properly? | RANDOM_PORT or bindToServer |
| Do headers/cookies pass through the HTTP connector properly? | Real HTTP connection |
| Do TLS certificates and HTTPS work properly? | Real server with HTTPS and a client with matching trust configuration |
| Does a reverse proxy or load balancer forward headers properly? | Integration tests in an environment with the proxy |
| Are JWT signature and issuer verified properly? | Send a real token through the resource server and test the decoder |

You do not need a real HTTP server for every test. Use the mock server for many logic tests to get fast feedback; add real HTTP tests for risks in the server, connector, cookies, TLS, or network integration.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Mock server returns 200 despite missing security | Using bindToController without attaching the filter chain | Use bindToApplicationContext + springSecurity() or configure filters explicitly |
| Mock server returns 404 for an existing endpoint | Test context does not load the controller/router or uses the wrong base path | Check the application context and mappings |
| Security config has no effect in mock test | springSecurity() was not applied or context lacks SecurityWebFilterChain | Check the setup and security bean |
| Real server test cannot connect | Server not started, wrong port, or WebTestClient not pointing to the right base URL | Use RANDOM_PORT + AutoConfigureWebTestClient or check the URL |
| mockJwt() passes but real token is rejected | Mock JWT skips signature/token decoder verification | Send a valid test JWT via the Authorization header |
| Cookie is in the response but the next request is not logged in | Cookie not resent, wrong cookie name, or session expired | Extract the response cookie and attach it to the next request |
| Test passes on mock but fails on real HTTP | Connector, serialization, cookie, port, TLS, or environment config issue | Add real HTTP level tests to isolate the issue |
| Calling apply(springSecurity()) with bindToServer | Confusing the mock configurer with a real HTTP client | Apply springSecurity() only to mock WebTestClient setups |

## 12. Hands-On Exercises

1. Build a WebTestClient using bindToApplicationContext and apply(springSecurity()). Send GET /api/me without credentials and verify 401.
2. Send valid HTTP Basic credentials through the mock server; verify the endpoint returns the username alice.
3. Write a separate bindToController test and observe the difference when SecurityWebFilterChain is not integrated.
4. Run the application with RANDOM_PORT, inject WebTestClient, and repeat both anonymous and authenticated cases over the real HTTP connector.
5. For a JWT API, compare mockJwt() on a mock server with a request sending a real Authorization Bearer token to a running server.
6. If the application uses session cookies, extract Set-Cookie from the login response and resend it on the next request; compare results between mock server and real HTTP.
7. If deploying HTTPS, add a real HTTP test verifying the certificate and trust configuration.

A good WebTestClient test suite clearly separates **WebFlux/Spring Security logic** from **HTTP server and network behavior**. The mock server provides fast verification of the pipeline inside the application context; a real HTTP connection additionally verifies the connector, cookies, headers, port, and transport components. Choosing the right level ensures test results accurately answer the question you need to verify.
