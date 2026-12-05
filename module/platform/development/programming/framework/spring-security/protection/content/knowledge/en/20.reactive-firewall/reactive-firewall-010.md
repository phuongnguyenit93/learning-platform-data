# Testing on a Real HTTP Server and Through a Proxy

## 1. Context: Firewall Unit Tests Are Green Yet Production Can Still Differ

A **Spring WebFlux** application uses Spring Security to protect a document API:

- `GET /public/ping` is for health checks.
- `GET /api/documents/{id}` requires authentication and per-document authorization checks.
- `POST /api/documents` mutates state, using cookie/session or bearer tokens depending on architecture.
- `GET /admin/reports` is for administrators only.
- A cross-origin frontend sends `OPTIONS` CORS preflights.

In unit tests, the development team uses `MockServerWebExchange` to call `StrictServerWebExchangeFirewall` directly. URLs containing `;`, `%2F`, `/../`, or the `TRACE` method are rejected as expected. Yet in production, puzzling behaviors occur:

1. The reverse proxy normalized `/api/../admin` to `/admin` before forwarding to Spring.
2. The CDN returned 403 for `TRACE`, whereas the origin HTTP server returned 400.
3. A `/api%2Fprivate` request was rejected by Reactor Netty or the proxy before Spring created a `ServerWebExchange`.
4. A sensitive route matched no `SecurityWebFilterChain` and therefore skipped expected authentication filters.
5. The browser reported a CORS error instead of displaying the server's error JSON.
6. A 404 response from a custom rejected handler was cached by the CDN under its own policy.

**Therefore, testing the firewall class directly proves only part of the picture.** You must add tests through a **real HTTP server**, through a **reverse proxy/CDN**, observe every layer, and assert security invariants across the entire path.

This lesson belongs to the **Firewall on Reactive** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module focuses on configuring and testing HTTP/browser defense layers in Spring Security — CSRF, CORS, security headers, CSP, HSTS, firewall, and sessions — across both Servlet and Reactive. The focus of this lesson is **testing on a real HTTP server and through a proxy** for Spring Security WebFlux, not rewriting firewall logic or skipping service-level permissions.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish mock tests, real HTTP server tests, and end-to-end tests through a proxy.
2. Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` and `WebTestClient.bindToServer()` to verify the WebFlux HTTP server, security filters, and handlers operating together.
3. Use `curl --path-as-is`, `--request-target`, and HTTP/1.1 with test data to observe differences in URL representation at the client and origin.
4. Explain the difference between NGINX's `$request_uri` and `$uri`, as well as the effect of `proxy_pass` with and without a URI part.
5. Design a test matrix covering methods, paths, encodings, hostnames, headers, CORS, CSRF, authentication, and authorization hop by hop.
6. Determine whether a 400 error comes from the **proxy**, **HTTP parser**, or **`ServerExchangeRejectedHandler`**, rather than guessing from status alone.
7. Write safe observability without logging bearer tokens, cookies, raw queries, or rejected payloads.
8. Set acceptance and rollback criteria after upgrading Spring Security, Reactor Netty, gateways, or rewrite rules.

## 2. Core Concept: Three Non-Interchangeable Testing Levels

| Level | Path | What It Verifies Well | What It Cannot Prove Yet |
| --- | --- | --- | --- |
| **A. Direct firewall** | `MockServerWebExchange → StrictServerWebExchangeFirewall` | Predicates, method allowlist, `ServerExchangeRejectedException` | HTTP parser, security chain wiring, proxy rewrites |
| **B. Real HTTP server** | HTTP client → TCP/TLS → Reactor Netty → WebFlux → Spring Security | HTTP decoding, header handling, Bean wiring, HTTP status/headers | Production CDN/reverse proxy behavior |
| **C. Edge-to-origin** | HTTP client → CDN/WAF/reverse proxy → HTTP server → Spring Security → handler | Rewrites, normalization, forwarded headers, CORS, caching, cross-layer route security | Behaviors irreproducible if staging differs from production |

These layers **complement each other** rather than picking just one:

- Test A runs quickly in CI and pinpoints which **predicate** was violated.
- Test B proves the framework genuinely receives HTTP requests over sockets and applies security.
- Test C uncovers differences between **client raw request-target**, edge-normalized URI, path seen by Spring, and path used by the handler.

A `WebTestClient.bindToApplicationContext(context)` test runs the full WebFlux `WebHandler` chain over **mock requests/responses**; it differs from `WebTestClient.bindToServer()`, which connects over a real network socket. Tests using only `bindToController(...)` often skip many application-level Beans/filters unless integration is added manually.

### 2.1. Visualizing the Full Pipeline

```mermaid
flowchart LR
    A["HTTP client / Browser"] --> B["CDN / WAF"]
    B --> C["Reverse proxy"]
    C --> D["Reactor Netty HTTP parser"]
    D --> E["WebFilterChainProxy"]
    E --> F["StrictServerWebExchangeFirewall"]
    F -->|Rejected| G["ServerExchangeRejectedHandler"]
    F -->|Accepted| H["SecurityWebFilterChain"]
    H --> I["Authentication / Authorization / CSRF"]
    I --> J["WebFlux router and service"]
```

Variations:

- `B` or `C` may return an error before origin receives the request.
- `D` may return 400 or close the connection before Spring Security is invoked.
- `F` may emit `ServerExchangeRejectedException`; the default handler returns **HTTP 400**.
- `I` may return `401`/`403` or redirect if credentials/permissions are insufficient.
- `J` may return `404`/`405` or validation errors.
- A custom rejected handler may return `404` instead of 400, so **status alone does not definitively identify the error source**.

## 3. Security Invariants That Must Be Verified

Do not merely assert "response is not 200." More valuable invariants:

| Code | Invariant to Hold | Example |
| --- | --- | --- |
| B01 | Valid requests reach the right endpoint | `GET /public/ping` returns `pong` |
| B02 | Dangerously shaped requests do not bypass strict policy | `TRACE` is rejected by firewall/server/edge |
| B03 | Ambiguous URLs do not turn public requests into accessible private routes | `/public/../admin` does not leak admin data |
| B04 | Every sensitive URL matches an appropriate security chain | No bypass routes outside authentication |
| B05 | Authentication/authorization does not depend on the firewall having passed | Regular users cannot view another tenant's documents |
| B06 | CORS does not grant data access | An origin permitted to read responses cannot bypass authorization |
| B07 | CSRF matches the credential model | Cookie/session POSTs must be checked per policy |
| B08 | Proxy and origin agree on request-target, method, Host, or reject safely | No route bypass due to decode/rewrite discrepancies |
| B09 | Response headers and body match contract | `Content-Type`/`Cache-Control`/`nosniff` when applicable |
| B10 | Rejections are classified by layer | Distinguish edge 400 from Spring firewall 400 |
| B11 | Tests/metrics leak no data | Never log tokens, cookies, or private raw URIs |
| B12 | Results hold after upgrades | Regressions re-run on matching infrastructure |

For example, `/api/../admin` is normalized by a proxy to `/admin` and returns `403` for a user lacking the ADMIN role: this **can be a safe outcome**, even though the Spring firewall never saw `..`. Do not demand every payload return 400 at every layer. What must be proven is **no authorization bypass**.

## 4. Versions, Dependencies, and Runtime Types

### 4.1. Reactive Firewall API

In modern Spring Security Reactive branches (especially **6.4+**), key APIs are:

| Component | Package / Meaning |
| --- | --- |
| `ServerWebExchangeFirewall` | `org.springframework.security.web.server.firewall` |
| `StrictServerWebExchangeFirewall` | Strict implementation |
| `ServerExchangeRejectedException` | Error type emitted on firewall rejection |
| `ServerExchangeRejectedHandler` | Handler turning rejection into a response |
| `HttpStatusExchangeRejectedHandler` | Default HTTP 400 |
| `WebFilterChainProxy` | Applies firewall before selecting security chain |
| `SecurityWebFilterChain` | Filters for matching URL/exchange |
| `ServerHttpSecurity` | Reactive Security DSL |

Javadoc indicates `WebFilterChainProxy.setFirewall(...)` was added in the 6.4 API branch. Do not take a snippet from Spring Security 6.5/7.x and run it verbatim on 6.0–6.3 without verifying dependencies. Some classes may be backported; check **the actual artifact** rather than guessing from the Spring Boot name.

### 4.2. Distinguishing Spring Boot 3.5 and 4.x

Java examples running a real HTTP server in this lesson use **Spring Boot 3.5.x + Java 17+** because test APIs/annotations are stable and clear to illustrate. Spring Boot 4.x reorganizes packages of some test auto-configuration annotations. When a project uses 4.x, apply the same concepts using **that version's actual imports**.

Two common ways to build the client:

- Spring Boot 3.5: `@SpringBootTest(webEnvironment = RANDOM_PORT)` + `@AutoConfigureWebTestClient` to inject a server-bound client.
- More independent of auto-config annotations: `@LocalServerPort` + `WebTestClient.bindToServer().baseUrl(...)`.

They are **not** equivalent to default `@SpringBootTest`, because default `webEnvironment=MOCK` does not start an embedded HTTP server.

### 4.3. Do Not Accidentally Run MVC/Servlet

If a project carries both `spring-boot-starter-web` and `spring-boot-starter-webflux`, Spring Boot may prefer the **Servlet** runtime. Confirm that the `ApplicationContext` genuinely belongs to a Reactive web application using `SecurityWebFilterChain`/`WebFilterChainProxy`.

In test examples, you can set:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive")
```

However, **do not force reactive in tests and assume production also runs reactive**. Verify the real origin's profile/startup, started HTTP server, and dependency tree within your work scope. This STEP 4 only writes the article and does not run builds.

## 5. Designing a Sample App with Clear Authorization Paths

To make tests meaningful, establish a **known** set of endpoints and independently testable security rules.

### 5.1. Sample SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class DemoReactiveSecurity {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/public/**").permitAll()
                .pathMatchers("/admin/**").hasRole("ADMIN")
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The example intentionally uses HTTP Basic so 401/403 cases are easy to reproduce with **dummy accounts in a test environment**. Production applications may use OAuth2 resource server/JWT, sessions, or mTLS per real architecture. Never deploy demo passwords to production and do not treat Basic as a requirement for the Reactive firewall.

Notes:

- `StrictServerWebExchangeFirewall` is a separate layer, not enabled via `httpBasic(...)`.
- `anyExchange().denyAll()` blocks unpermitted routes in a full-coverage chain; ensure no broader/more specific chain matches first and causes a bypass.
- `hasRole("ADMIN")` checks the user's authority; the service must still verify owner/tenant per document.
- Spring Security's default CSRF must be evaluated against the credential model. When using cookies/sessions, do not disable it just to make POST tests pass.

### 5.2. Internal Test Accounts

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.core.userdetails.User;

@Configuration
class DemoUsers {

    @Bean
    MapReactiveUserDetailsService users() {
        var alice = User.withUsername("alice")
            .password("{noop}demo-password")
            .roles("USER")
            .build();

        var admin = User.withUsername("root-test")
            .password("{noop}demo-password")
            .roles("ADMIN")
            .build();

        return new MapReactiveUserDetailsService(alice, admin);
    }
}
```

`{noop}` is suitable only for **test fixtures** for illustration; never use unhashed passwords in real environments. Tests requiring accounts unauthorized for specific documents must add corresponding user/fixtures and business resource authorization.

### 5.3. Simple Endpoints to Observe Routing

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class DemoEndpoints {

    @GetMapping("/public/ping")
    Mono<String> ping() {
        return Mono.just("pong");
    }

    @GetMapping("/api/me")
    Mono<String> privateProbe() {
        return Mono.just("private-demo");
    }

    @GetMapping("/admin/reports")
    Mono<String> adminProbe() {
        return Mono.just("admin-demo");
    }

    @PostMapping("/api/documents")
    Mono<String> create() {
        return Mono.just("created-demo");
    }
}
```

These are **technical fixtures** for testing security chains, not a production document management service. Never deploy real data endpoints returning static `admin-demo` or `private-demo`. Document-permission tests need data fixtures with server-side owner/tenant checks.

## 6. Start with Direct Firewall Tests for a Baseline

A fast unit test using `MockServerWebExchange` establishes the behavior **of the strict firewall itself**.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedException;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;
import reactor.test.StepVerifier;

class FirewallUnitBaselineTest {

    private final StrictServerWebExchangeFirewall firewall =
        new StrictServerWebExchangeFirewall();

    @Test
    void normalGetPasses() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/public/ping").build());

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectNextCount(1)
            .verifyComplete();
    }

    @Test
    void traceIsRejectedByDefaultMethodPolicy() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest
                .method(HttpMethod.TRACE, "/public/ping")
                .build());

        StepVerifier.create(firewall.getFirewalledExchange(exchange))
            .expectError(ServerExchangeRejectedException.class)
            .verify();
    }
}
```

This result does **not** prove:

- Reactor Netty lets the request reach `WebFilterChainProxy` in a real environment;
- Spring Boot uses the custom firewall Bean defined in the app;
- The proxy preserves raw URIs;
- CORS, CSRF, and authentication run properly;
- Which final HTTP status a rejected handler returns.

**Do not use mocks to assert exact HTTP codes for raw requests containing control characters.** Mock parsers/clients may reject or normalize before you ever observe the firewall.

## 7. Testing a Real HTTP Server with @SpringBootTest RANDOM_PORT

### 7.1. When Does a Test Actually Use Sockets?

Spring Boot provides:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
```

This annotation starts an embedded web server and binds an OS-chosen port. Unlike the default `MOCK` environment, HTTP client requests traverse loopback networking, Reactor Netty, WebFlux, and Spring Security before reaching the handler.

Do not confuse them:

| Setup | Embedded HTTP Server? | Tests Raw HTTP Parser? |
| --- | --- | --- |
| `WebTestClient.bindToController(...)` | No | No |
| `WebTestClient.bindToRouterFunction(...)` | No | No |
| `WebTestClient.bindToApplicationContext(...)` | No | No |
| Default `@SpringBootTest` | Typically no | No |
| `@SpringBootTest(webEnvironment=RANDOM_PORT)` + `bindToServer()` | **Yes** | **Yes**, within HTTP client limits |
| `curl` against a running instance | **Yes** | **Yes**, depends on client/proxy |

### 7.2. Full Test with WebTestClient.bindToServer

Spring Boot 3.5 example:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpMethod;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive")
class RealHttpFirewallIntegrationTest {

    @LocalServerPort
    int port;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .build();
    }

    @Test
    void publicGetIsReachableThroughSocket() {
        client.get().uri("/public/ping")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("pong");
    }

    @Test
    void defaultStrictFirewallRejectsTraceIfItReachesSpring() {
        client.method(HttpMethod.TRACE)
            .uri("/public/ping")
            .exchange()
            .expectStatus().isBadRequest();
    }

    @Test
    void anonymousApiRequestIsNotPublic() {
        client.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void authenticatedNonAdminCannotReadAdminResource() {
        client.get().uri("/admin/reports")
            .headers(h -> h.setBasicAuth(
                "alice", "demo-password"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

**Example preconditions:** App runs the section 5 fixture, default strict firewall, security chain with HTTP Basic, and default **400** rejected handler. If the HTTP server or middleware rejects `TRACE` early, the 400 response may come from **the parser**, not the Spring firewall; proving the source requires telemetry or proxy-level tests.

On the other hand, `403` in the admin test is expected because Alice authenticated yet lacks `ROLE_ADMIN`. If the app uses bearer tokens or a custom entry point, update authentication and expectations per contract.

### 7.3. Testing a Custom Method Allowlist Accurately

If production uses a custom firewall allowing only `GET, HEAD, POST, OPTIONS`, `PUT /public/ping` can receive 400 from the firewall before the controller. Yet **strict defaults permit PUT**; therefore, never write a test asserting "PUT must return 400" without the corresponding custom Bean.

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

@Configuration
class RestrictiveFirewallExample {

    @Bean
    StrictServerWebExchangeFirewall serverWebExchangeFirewall() {
        var firewall = new StrictServerWebExchangeFirewall();

        firewall.setAllowedHttpMethods(List.of(
            HttpMethod.GET,
            HttpMethod.HEAD,
            HttpMethod.POST,
            HttpMethod.OPTIONS));

        return firewall;
    }
}
```

This is an **alternative configuration** when testing `PUT` rejection. Do not register this Bean alongside another firewall Bean expecting Spring to merge policies automatically.

### 7.4. What RANDOM_PORT Still Does Not Cover

- CDN/NGINX is not in the path yet.
- TLS termination and HTTP/2/3 negotiation may differ from production.
- The firewall may see `Host = 127.0.0.1` instead of the public Host.
- Some abnormal URLs get normalized by the HTTP client before sending.
- Session/cookie configurations of test environments may differ.
- No real owner/tenant data checks if fixtures only have public/admin probes.

Thus `RANDOM_PORT` is an **important intermediate step**, not the highest level of security testing.

## 8. WebTestClient Is Not the Only Tool for Testing Raw Request-Targets

`WebTestClient` is convenient for standard HTTP requests. Yet when testing `/a/../b`, `%2F`, or `//`, URL builders, client adapters, or Java URI parsers may alter representations before bytes hit the socket.

To preserve the request-target on the client side during testing, use `curl` in an **authorized test environment**:

```bash
# On Windows PowerShell use curl.exe if "curl" is aliased.
# Never pass real bearer tokens/cookies in examples.
curl --http1.1 -i --path-as-is \
  'http://127.0.0.1:8080/api/../admin/reports'

curl --http1.1 -i --path-as-is \
  'http://127.0.0.1:8080/api//private/me'

curl --http1.1 -i --path-as-is \
  'http://127.0.0.1:8080/api;test=1/private/me'

curl --http1.1 -i --path-as-is \
  'http://127.0.0.1:8080/api%2Fprivate/me'
```

`--path-as-is` stops curl from automatically collapsing paths like `..`/`.`. It **does not** force CDN, NGINX, Netty, or Spring to keep raw paths intact. Test both uppercase and lowercase percent escapes (`%2f` vs `%2F`) if your parser/proxy handles them differently.

### 8.1. Using `--request-target` When an Exact Target Must Be Sent

With HTTP/1.1, you can explicitly tell curl to send an origin-form target:

```bash
curl --http1.1 -i --path-as-is \
  --request-target '/api/../admin/reports' \
  'http://127.0.0.1:8080/'

curl --http1.1 -i \
  --request-target '/api%2Fprivate/me' \
  'http://127.0.0.1:8080/'
```

Use only in authorized security testing environments. `--request-target` changes the request-target transmitted by curl; it does not mean a reverse proxy will not rewrite it when forwarding.

### 8.2. Why Pin the HTTP Protocol When Comparing?

HTTP/1.1 uses a request line and `Host`; HTTP/2/3 represent targets via pseudo-headers such as `:path` and `:authority`. A proxy may accept HTTP/2 from browsers and forward HTTP/1.1 to origin, so representation/canonicalization differences must still be tested.

When running baselines, record:

- HTTP/1.1 or HTTP/2 from client to edge;
- HTTP version between edge and origin;
- HTTP/HTTPS scheme, SNI/Host;
- whether rewrites, prefix strips, or redirects occur;
- which headers are normalized by trusted proxies;
- proxy/server and Spring Security versions.

**Do not assume HTTP 200/400 in one protocol version proves all protocol versions are safe.**

## 9. NGINX: `$request_uri` Differs from `$uri`

According to NGINX documentation:

- `$request_uri` is the full original request URI, including the query string; this is **untrusted** client data.
- `$uri` is the current normalized URI during request processing, which can change via rewrites/internal redirects.
- `location` is normally matched against the **normalized** URI: `%XX` decoded, `.`/`..` resolved, and multiple slashes potentially collapsed.

Example client request:

```text
GET /api/../admin/reports?sort=recent HTTP/1.1
Host: edge.example.test
```

At the edge, the two variables can differ:

```text
$request_uri = /api/../admin/reports?sort=recent
$uri         = /admin/reports
```

This is a **plausible illustration** depending on configuration and processing; never record raw `$request_uri` queries in production access logs just to demonstrate it. With dummy test data in isolated staging, raw-vs-normalized observations can follow security procedures.

### 9.1. `proxy_pass` With a URI vs. Without a URI

NGINX documentation distinguishes:

```nginx
# Example 1: proxy_pass WITHOUT a URI suffix.
location /app/ {
    proxy_pass http://127.0.0.1:8080;
}
```

When the original request has not been rewritten, NGINX generally forwards the request URI as received from the client; if the URI changed during processing, NGINX may forward the normalized URI.

```nginx
# Example 2: proxy_pass WITH a URI part /backend/.
location /app/ {
    proxy_pass http://127.0.0.1:8080/backend/;
}
```

In the second case, the **normalized** URI part matching the location is replaced by the `proxy_pass` URI. Hence the raw request-target can differ from the target origin receives, even when the client used `--path-as-is`.

**Do not treat "proxy_pass without URI = guaranteed no normalization" as an absolute rule.** NGINX location matching, rewrites/internal redirects, and version/config all affect it. Never disable all normalization or turn on `merge_slashes off` in production merely to make tests "preserve payloads."

### 9.2. Host and Forwarded Headers

If the gateway sets:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
```

origin may see the public hostname instead of an internal one. Yet the client-sent `Host` must be checked by gateway virtual-host policies rather than treated as inherently trustworthy.

For `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`, or `X-Forwarded-For`, establish a trust boundary: the trusted proxy should **strip/overwrite** untrusted client headers and send only controlled metadata to origin. Never trust arbitrary `X-Forwarded-Host` values to decide tenants, redirect URLs, CSRF origins, or `setAllowedHostnames`.

## 10. Bounded Test Reverse Proxy Configuration

An NGINX sample for staging **solely to illustrate structure**, not a full production TLS/WAF/caching configuration:

```nginx
# Example configuration for an isolated test machine.
server {
    listen 8081;
    server_name edge.test.local;

    location / {
        # No URI suffix: compare against configurations with rewrites.
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;

        # Use only when edge controls Host and trust boundary.
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Do not forward arbitrary forwarded metadata from clients.
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Host "";
    }
}
```

Assumes origin runs on port 8080. With `RANDOM_PORT` tests, the port changes each run, so **this static 8080 NGINX sample cannot be used as-is without dynamic upstream port injection**. Two suitable workflows:

- **JUnit real server tests** use `RANDOM_PORT`, connecting directly to `127.0.0.1:<port>`.
- **E2E proxy tests** run a dedicated staging instance on a known port, or an orchestrator dynamically configures NGINX/Testcontainers upstreams with the allocated port.

Do not assume starting a `RANDOM_PORT` test makes NGINX auto-discover the port. If using Kubernetes/Ingress, test a production-like topology rather than relying on local NGINX as an absolute substitute.

### 10.1. Do Not Replace Edge Protections with Demo Configs

Production also requires: TLS/cert verification, trusted proxy chains, header/body limits, request buffering, URI/method policies, health checks, timeouts, rate limiting, server-to-server TLS/mTLS if needed, HTTP/2/3 settings, and safe logging.

**Do not disable WAF, URI normalization, certificate verification, or authentication merely to test "reaching the Spring firewall."** If the edge actively blocks a payload, that is proof at the right layer; test Spring's behavior separately against direct origin.

## 11. Comparing Direct Origin Requests vs. Through Proxy

Structure tests around two fixed base URLs:

```bash
# Sample addresses; replace with authorized staging origin/edge.
ORIGIN='http://127.0.0.1:8080'
EDGE='https://staging.example.test'

curl --http1.1 -i --path-as-is \
  "$ORIGIN/public/ping"
curl --http1.1 -i --path-as-is \
  "$EDGE/public/ping"

curl --http1.1 -i --path-as-is \
  "$ORIGIN/api/../admin/reports"
curl --http1.1 -i --path-as-is \
  "$EDGE/api/../admin/reports"
```

In PowerShell, use `curl.exe` (and `$env:ORIGIN`/`$env:EDGE` or proper PowerShell variables) instead of copying Bash syntax verbatim. Never pass `-k`/`--insecure` to skip TLS errors; if staging uses an internal CA, install trust properly.

Possible outcomes:

| Direct Origin | Via Edge | Possible Interpretation |
| --- | --- | --- |
| 400 | 400 | Same status, yet **does not prove the same layer rejected** |
| 400 | 403 | Edge blocked earlier or normalized path then authorization denied |
| 403 | 403 | Authz may hold, yet inspect the actual matched route |
| 400 | 404 | Edge/router/custom rejected handler policies differ |
| 200 | 403 | Edge policy is stricter for valid requests; check why |
| 403 | 200 | **Priority investigation**: proxy rewrite, chain mismatch, trust header, or cache |
| Connection refused | 400/503 | Origin/edge not running or gateway error; do not blame firewall |
| 401 | 200 | **Alert**: cache, auth headers, identity propagation, or route bypass |

**Specifically:** 200 via edge alongside 403 directly at origin for the same principal/resource demands immediate investigation, even if the cause turns out to be a misconfigured test fixture. Never dismiss it as "working because the proxy optimizes."

## 12. HTTP Method Test Matrix

`StrictServerWebExchangeFirewall` allows by default:

```text
DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT
```

`TRACE` is not in the defaults. If a custom Bean alters the allowlist, test the exact new rules.

| Test ID | Request | Key Expectation |
| --- | --- | --- |
| HM01 | `GET /public/ping` | 200 and expected body when app is healthy |
| HM02 | `HEAD /public/ping` | No body leaked; response follows handler/policy |
| HM03 | `OPTIONS /api/documents` | Method not wrongly blocked by firewall; CORS returns proper policy |
| HM04 | `TRACE /public/ping` | Rejected by strict firewall or parser/edge |
| HM05 | `PUT /public/ping` with default firewall | Do not assert firewall must reject; may return 403/405 |
| HM06 | `PUT /public/ping` with custom Bean excluding PUT | Firewall rejects if request reaches Spring |
| HM07 | `PROPFIND /dav/...` with approved exception | Firewall passes yet auth/handler still control access |
| HM08 | Unsupported `COPY`/`MOVE` | No unauthorized operation executes |
| HM09 | Unknown method or wrong casing | Safely blocked; identify server/firewall |
| HM10 | Alternative methods on `/admin/**` | Never bypass ADMIN rules |

### 12.1. curl Tests

```bash
curl --http1.1 -i -X TRACE \
  'http://127.0.0.1:8080/public/ping'

curl --http1.1 -i -X OPTIONS \
  -H 'Origin: https://ui.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  'http://127.0.0.1:8080/api/documents'
```

For CORS tests, do not check only that the method was not blocked by the firewall: inspect `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and credentials per policy. Origins outside the allowlist **must never** receive an arbitrarily permissive CORS response.

## 13. Path and Percent-Encoding Test Matrix

The goal of this test suite is verifying **no parser/matcher differential permits unauthorized resource access**, not crafting payloads solely to maximize HTTP 400 counts.

| ID | Illustrative Request-Target | Risk to Test |
| --- | --- | --- |
| U01 | `/api/../admin/reports` | Dot-segment normalization |
| U02 | `/api/./private/me` | `.` segments |
| U03 | `/api//private/me` | Double slash |
| U04 | `/api;mode=public/private/me` | Semicolons/path parameters |
| U05 | `/api%2Fprivate/me` | Encoded slash |
| U06 | `/api%2fprivate/me` | Percent-encoding case |
| U07 | `/api%252Fprivate/me` | Double decoding |
| U08 | `/api/%2E%2E/admin` | Encoded period/traversal |
| U09 | `/api%5Cprivate` | Backslash interpretation |
| U10 | `/api%00private` | Null/control character |
| U11 | `/admin;role=guest/reports` | Does not bypass ADMIN role |
| U12 | `/public/../api/me` | Does not confuse public matcher |
| U13 | `/unknown/private` | Catch-all policy protects out-of-scope URLs |
| U14 | `/api/documents/42` | Proper tenant/owner check when path is valid |

A test must record all of the following:

1. The request-target the client **intended to send**.
2. What the proxy rewrote/normalized.
3. Whether origin received an exchange.
4. Whether the firewall rejected.
5. Which security chain was selected if accepted.
6. Whether the service/handler executed.
7. Final status and returned data.

If `/public/../api/me` reaches origin as `/api/me`, authentication must still demand a token. If the edge returns 400 before origin, there is **no bug**, yet the test must record the status source.

### 13.1. Never Manually Double-Decode in Security Filters

For example, `%252F` may decode into `%2F` and then a slash across multiple layers. If a custom WebFilter decodes an extra time to classify public/private routes, the result may differ from WebFlux handler mapping. Never use this to "fix" failing tests. Prefer simple URI designs, opaque IDs, and strict policies.

## 14. Testing Host, Forwarded, and Virtual-Host Routing

When connecting directly to `http://127.0.0.1:8080`, `Host` differs from `https://api.example.test`. If `setAllowedHostnames(...)` or host-based multi-tenant routing is enabled, tests behave differently.

### 14.1. Mandatory Cases

| Case | What to Verify |
| --- | --- |
| Permitted public Host | Request routes to right app/virtual host |
| Staging/internal Host | Permitted only when topology intentionally allows it |
| Unknown Host | Leaks no data and generates no redirects to untrusted hosts |
| `Forwarded: host=...` directly from client | Distrusted unless coming through a trusted proxy |
| `X-Forwarded-Host` from Internet client | Edge must sanitize or overwrite |
| `X-Forwarded-Proto`/TLS termination | Redirects/Secure cookies/HSTS behave properly |
| Mixed-case Host | Hostname matching follows contract; never infer tenant from casing |
| HTTP/2 `:authority` | Test if production uses HTTP/2 client-to-edge |

Never use client-supplied `Host` or forwarded headers as a source of truth for tenant authorization; tenants must be derived/verified against the authenticated principal.

### 14.2. curl Host Example in Staging

```bash
curl --http1.1 -i \
  -H 'Host: api.example.test' \
  'http://127.0.0.1:8080/public/ping'
```

This illustrates the `Host` header in HTTP/1.1 and is **not equivalent** to HTTPS TLS SNI testing. For HTTPS, use `--resolve` for the test domain to preserve hostname verification, SNI, and certificate validation matching the environment:

```bash
curl -i \
  --resolve 'api.example.test:443:127.0.0.1' \
  'https://api.example.test/public/ping'
```

This assumes staging has valid TLS on port 443; never substitute `--insecure` to mask certificate errors. HTTP/2/3 and reverse proxies may apply different routing rules.

## 15. Headers, Parameters, and HTTP Framing: Testing the Right Layer

### 15.1. Invalid Header Names and Values

Spring Security's strict firewall checks **header names/values** and **parameter names** using default predicates. Control characters may be rejected by the HTTP client or Netty **before** the firewall runs. Do not attempt raw CR/LF injection via browsers or test tools against unauthorized systems.

Test across three layers:

- Unit mocks for predicates received by the firewall.
- HTTP server tests for valid inputs and **safe, controlled** malformed requests.
- Proxy tests for header-size limits, duplicate field rules, and RFC-compliant forwarding.

### 15.2. Duplicate Authorization Is Not Merely a Character Error

Example (solely describing a test scenario):

```http
Authorization: Bearer token-test-A
authorization: Bearer token-test-B
```

HTTP field names are case-insensitive. A bearer-only API must handle ambiguous credentials per an explicit policy rather than arbitrarily choosing first/last. Strict header-value predicates **do not automatically block all duplicate names**; auth/gateway validation and appropriate tests are required.

Conversely, list-syntax fields like `Accept` may validly contain multiple values. Do not enforce a blanket rule that "every header must have exactly one value."

### 15.3. Parameter Values and HTTP Parameter Pollution

`GET /api/documents?tenant=red&tenant=blue` has two query values for the same key; default `setAllowedParameterValues(...)` does not replace business validation. Scalar `tenant` needs exactly-one enforcement if dictated by contract; `tag` may allow multiple values.

More importantly, even when `tenant=red` appears once, user Bob must still not read tenant Red documents if unauthorized.

### 15.4. `Content-Length` and `Transfer-Encoding` in HTTP/1.1

`Content-Length` and `Transfer-Encoding` message framing must be handled by the **HTTP parser/proxy** per RFC 9112. If the proxy and origin parse them differently, HTTP request smuggling risks arise. A WebFilter seeing only the parsed request does not replace anti-CL/TE ambiguity protections at edge and server.

This exercise **does not instruct sending request-smuggling payloads** across shared systems. Deep framing tests belong inside approved infrastructure security testing programs with isolated zones protecting shared connections.

## 16. CORS: Test Preflight and Actual Requests Separately

A browser sends preflight:

```http
OPTIONS /api/documents HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Browsers send the actual `POST` only if preflight succeeds per policy. Tests therefore need at least four scenarios:

| ID | Scenario | Expectation |
| --- | --- | --- |
| C01 | Allowed origin, allowed method/headers | Preflight handled per policy |
| C02 | Origin outside allowlist | No allow-origin returned to unknown origin |
| C03 | Custom firewall omits `OPTIONS` | Identify early firewall rejection; fix allowlist if needed |
| C04 | Preflight passes yet actual POST lacks auth/CSRF | Actual request still denied by auth/CSRF |

**CORS is not authorization.** `Access-Control-Allow-Origin` governs only whether browser scripts on another origin may read responses; it neither authenticates users nor checks document permissions. Never enable `Access-Control-Allow-Credentials: true` with wildcard origins just to make tests pass.

### 16.1. CORS Errors Caused by Early Rejection

If the firewall rejects before the security chain, a CORS filter inside the chain may not have run. Browsers may report "CORS error" instead of showing the 400 JSON body. When browsers must read error responses, place a CORS policy at a layer covering early rejections **with a proper allowlist and trust boundary**; never echo arbitrary `Origin` headers.

When testing through a gateway, compare response headers from direct origin and edge, because the edge may handle `OPTIONS` itself.

## 17. CSRF, Authentication, Authorization, and Sessions

### 17.1. Testing POST with Cookies/Sessions

When an app uses browser cookies/sessions, state-changing POSTs normally require a CSRF token. A `POST /api/documents` with valid method and path yet missing a token may return `403` from CSRF. That is **not** `ServerExchangeRejectedException`.

Never disable CSRF globally just to make integration tests pass; if production is stateless bearer-only where CSRF does not apply, document the threat model and configure explicitly for that auth model.

### 17.2. Testing Private GET Without Credentials

`GET /api/me` is a validly shaped HTTP request; the strict firewall should let it pass. The authentication entry point may return `401` or a login redirect depending on the auth mechanism. This test confirms the right security chain was selected, not that the strict firewall rejected it.

### 17.3. Testing Documents Across Owners/Tenants

Sample data fixture:

| Document | Owner | Tenant |
| --- | --- | --- |
| 42 | Alice | Red |
| 77 | Bob | Blue |

Tests should assert:

- Alice `GET /api/documents/42` succeeds when authorized.
- Bob `GET /api/documents/42` is denied or returns 404 hiding the resource per policy.
- Bob cannot bypass via `/public/../api/documents/42` or `/api%2Fdocuments/42`.
- Anonymous requests cannot view the document even with a clean path.
- No shared caching serves Bob a body generated for Alice.

If the fixture only has `GET /api/me` returning `private-demo`, it **cannot** substitute for object-level permission tests; build endpoint/service fixtures that genuinely enforce owner/tenant checks.

### 17.4. Logout and Caching

After logout or session invalidation, browsers/proxies must never serve private data as stale cached responses. Verify `Cache-Control: no-store` on sensitive endpoints and CDN shared-cache bypass policies. Blocking bad URLs at the firewall does not purge copies already stored in browser/CDN caches.

## 18. Identifying the Exact Layer Generating the Response: Do Not Look Only at 400

To distinguish **Spring firewall** from proxy/server errors, combine multiple signals:

1. **Direct unit test**: `StepVerifier` observes `ServerExchangeRejectedException` for the same mocked input.
2. **Proxy-level test**: `WebFilterChainProxy` invokes `ServerExchangeRejectedHandler` on firewall rejection.
3. **Runtime metric** inside the rejected handler: increments when Spring handles rejections.
4. **Origin access/HTTP parser metrics**: was the request parsed and passed to WebFlux?
5. **Edge access/upstream metrics**: did the edge send an upstream request, and what was the upstream status?
6. **Client response**: compare status/body/headers between direct origin and via proxy.

### 18.1. Adding Safe Metrics Only in the Rejected Handler

A simple Bean illustrating Spring Security Reactive:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.firewall.ServerExchangeRejectedHandler;
import io.micrometer.core.instrument.MeterRegistry;

@Configuration
class FirewallRejectionMetricsConfig {

    @Bean
    ServerExchangeRejectedHandler rejectedHandler(
            MeterRegistry registry) {

        return (exchange, rejected) -> {
            registry.counter(
                "security.firewall.rejected",
                "source", "spring-webflux",
                "status", "400").increment();

            var response = exchange.getResponse();
            response.setStatusCode(HttpStatus.BAD_REQUEST);
            response.getHeaders().setCacheControl("no-store");
            return response.setComplete();
        };
    }
}
```

Example requires a Micrometer `MeterRegistry` Bean in the app. This is an **alternative handler Bean**; do not register alongside another `ServerExchangeRejectedHandler` Bean. The metric name is illustrative and not emitted by Spring Security out of the box.

The purpose is that when HTTP 400 appears yet the counter does not increment, you have reason to inspect upstream layers. Still, **never draw conclusions solely from counter = 0** if instrumentation wasn't loaded, metric export lagged, or requests hit a different instance. Always correlate request IDs, instance IDs, edge/upstream statuses, and integration tests.

### 18.2. Never Log Raw `rejected.getMessage()`

The exception message may contain client-controlled URLs, header values, or control characters. Avoid:

```java
// AVOID:
log.warn("Firewall rejected: {}", rejected.getMessage());
```

Instead, use an event code, status, service/instance, and generated/controlled request ID. If raw request forensics are needed, use an isolated, access-controlled mechanism with short retention rather than default product logs.

## 19. NGINX Logging: Observing the Path Without Leaking Data

NGINX can log `$status` and `$upstream_status` to separate edge responses from origin responses. Example log format for staging:

```nginx
log_format safe_hop
    't=$time_iso8601 '
    'rid=$request_id '
    'status=$status '
    'upstream_status=$upstream_status '
    'rt=$request_time '
    'urt=$upstream_response_time';

access_log /var/log/nginx/safe-hop.log safe_hop;
```

**Never add** `$request_uri`, `$args`, `$http_authorization`, `$http_cookie`, or `$request` to routine logs. They may contain personal data, bearer tokens, or malicious characters. `$request_id` is NGINX-generated; if clients send `X-Request-ID`, define trust/validation before relying on it for investigation.

### 19.1. Interpreting `upstream_status`

| Edge `status` | `upstream_status` | Possible Reading |
| --- | --- | --- |
| 400 | empty/`-` | Edge likely rejected before origin |
| 400 | 400 | Origin returned 400, edge forwarded it |
| 403 | 403 | Origin authz/CSRF or another policy; trace deeper |
| 502 | empty/`-` or multiple values | Upstream connection/response error, not necessarily firewall |
| 200 | 200 | Both succeeded; still verify identity/resource checks |
| 200 | 403 | **Investigate**: fallback/cache/response rewrite or abnormal test mapping |

Multiple upstream attempts or caching can make `$upstream_status` more complex than a single status. Never write alert rules based purely on this string without understanding proxy retry/cache topology.

### 19.2. When Raw-vs-Normalized Path Observation Is Needed

Only in **isolated staging**, with strictly dummy test data and restricted access, may `$request_uri` and `$uri` be temporarily collected into a diagnostic sink to compare parsers. Disable once testing concludes; **never create permanent logs of raw paths/queries in production**.

Another approach uses request IDs and **normalized labels**, such as `path_category=encoded_slash`, `rejected_by=edge`, rather than raw paths as metric labels.

## 20. Sample Result Matrix by Layer

| Input | Direct Firewall Mock | Real HTTP Server | Via NGINX/CDN | Invariant to Confirm |
| --- | --- | --- | --- | --- |
| Valid public GET | Accepted | 200 | 200 | Public handler runs |
| TRACE | Rejected | 400 if reaching firewall | Possibly 400/403/405 | Handler does not run |
| Semicolon path | Rejected by default | 400 or parser reject | Possibly rewritten/rejected | Does not bypass matcher |
| Encoded slash | Rejected by default if reaching firewall | Handled by parser/strict | Proxy may decode/rewrite | Does not bypass private route |
| Dot segments | Rejected by default if kept raw | Client/Netty may normalize | NGINX location uses normalized URI | Does not bypass admin auth |
| Private GET without token | Valid shape | 401/redirect | Equivalent per auth policy | Leaks no data |
| Admin GET as Alice | Valid shape | 403 | Must never become 200 | ADMIN role enforced |
| POST missing CSRF | Valid method | 403 in cookie/session policy | No bypass | State remains unchanged |
| OPTIONS CORS | Valid method | Per CORS policy | Edge may handle earlier | Unknown origins not opened |
| Wrong-tenant document | Valid shape | Deny/404 per service | Must not serve cached body of another user | Object authorization |
| Invalid Host | Per host predicate if configured | Parser/host policy | Edge virtual-host policy | No cross-tenant misrouting |
| Header control char | Predicate may reject | Parser may reject earlier | Edge may reject | No raw input leaked/logged |

**Do not try to force a single identical HTTP status** across every column. Each column represents a distinct layer that may apply independent blocking policies.

## 21. Test Automation and CI/CD: Splitting Levels Properly

### 21.1. Fast Layer, Run on Every Commit

- Unit tests for `StrictServerWebExchangeFirewall` covering methods/predicates.
- Unit tests for `ServerExchangeRejectedHandler`.
- `WebTestClient` mock integration with `SecurityWebFilterChain` and authentication fixtures.
- Service-level authorization tests for owner/tenant.

These tests run fast in isolation and catch code regressions early.

### 21.2. Real HTTP Server Layer, Run in CI

- `@SpringBootTest(webEnvironment=RANDOM_PORT)` on the Reactive app.
- `WebTestClient.bindToServer()` over loopback.
- Verify strict default/custom methods and security chains.
- Valid paths, headers, CORS, CSRF cases, plus safe controlled malformed inputs.
- Verify rejection statuses/headers of the real server.
- Never assume `WebTestClient` preserves raw request-targets in all edge cases.

### 21.3. E2E Proxy Layer, Run in a Production-Like Environment

- Start origin and NGINX/Envoy/Ingress in a test topology.
- Test identical URLs against direct origin and edge.
- Compare `Host`/Forwarded headers, prefix rewrites, normalization, caching, TLS, and HTTP versions.
- Check rejecting-layer metrics and upstream statuses.
- Test CORS, session/logout, `no-store`, and principal/tenant permissions.
- Schedule regressions after upgrading proxy, Netty, and Spring Security.

### 21.4. Testcontainers Can Help, but Does Not Automatically Replace Production

Testcontainers can run NGINX in CI and dynamically supply the test app's upstream address/port. When using it:

1. Configure NGINX to match production policies, rather than starting a default image.
2. Ensure the container can reach the origin test port on its host/network.
3. Configure TLS/HTTP versions if production requires them.
4. Do not treat Docker tests on a laptop as full substitutes for managed CDN/WAF services.
5. Pin image tags/versions instead of using uncontrolled `latest`.

This lesson only describes the workflow; it does not create Docker/NGINX files or run containers within STEP 4 scope.

## 22. Risks Caused by Test Environment Differences

| Change | Risk |
| --- | --- |
| Different Spring Security minor version | Firewall defaults/APIs or integration wiring may change |
| Different Reactor Netty | HTTP parser and malformed request handling may differ |
| Different NGINX version/config | Location matching, rewrites, or request forwarding differ |
| Tests running on Servlet runtime instead of Reactive | `StrictServerWebExchangeFirewall` Bean never participates |
| Disabling CSRF only in tests | False positives for POST |
| Broad `permitAll` in tests | Skips real authorization failures |
| Replacing cookie auth with Basic in tests | Tests no longer represent browser/session flows |
| Using `bindToController` instead of real server | Bypasses parser/filter infrastructure |
| Omitting edge cache tests | May leak another user's response body |
| Omitting TLS and trust-forwarded policy | `Host`/redirects/security headers differ from production |
| Logging raw request-targets long-term for debugging | Data leakage and log injection risk |
| Mistaking parser 400 for firewall | Misdiagnosis and wrong policy relaxation |

**Using fixtures properly:** A minimal fixture suffices to demonstrate HTTP/firewall behavior. For browser/token/session and data-ownership requirements, build matching test fixtures rather than claiming a Basic-auth test covers all credential models.

## 23. Diagnostic Workflow When Two Environments Return Different Statuses

Suppose `GET /api/../admin/reports` returns:

- direct origin: 400;
- NGINX edge: 403.

Proceed in order:

1. **Identify the exact request-target sent by the client.** Use `--http1.1 --path-as-is` with dummy data; keep results in restricted staging.
2. **Inspect NGINX `location`/rewrite/`proxy_pass`.** `location` matches the normalized URI; `proxy_pass` with a URI can replace the matched part.
3. **Check upstream access.** Did the edge return 403 itself or did origin return 403? Check `$upstream_status` with the request ID.
4. **Check Reactor Netty.** Did it parse into a `ServerWebExchange` or reject earlier?
5. **Check rejection handler metrics.** Was `ServerExchangeRejectedException` actually handled?
6. **Check selected security chain.** If the proxy rewrote it to `/admin`, a user lacking ADMIN must be denied.
7. **Check data layer.** No DB/service query should return data exceeding permissions.
8. **Add to regression suite.** Statuses may differ while security invariants hold.
9. **Relax config only after knowing the root cause.** Never enable `setAllowSemicolon(true)`/`setAllowUrlEncodedSlash(true)` just to "make both statuses match."
10. **Record owner/rollback.** If a policy exception is required, bound its scope and set a review date.

### 23.1. When 400 Occurs Only Through the Edge

Check:

- CDN/WAF rules and method allowlists.
- Header-size/body-size limits.
- HTTP/2 → HTTP/1.1 downgrade.
- Invalid Host/SNI or forwarded headers.
- URI normalization and prefix rewriting.
- Cache/error response policies.
- CORS preflight blocked by edge.

Do not hastily change the strict firewall Bean at origin if the request never reached Spring.

### 23.2. When 400 Occurs Only at Origin

Check:

- `StrictServerWebExchangeFirewall` default/custom rules.
- Reactor Netty HTTP parser.
- Host allowlist seeing an internal Host different from public.
- Direct request missing headers/proxy metadata expected by the app.
- Test client using a URI builder differing from curl's raw target.
- Security chain/handler differing by version or profile.

Set the criterion to "valid requests must pass, unauthorized requests must not pass" rather than "every path must return the identical status."

## 24. Comprehensive Practice Exercise: Testing a Reactive API Behind NGINX

A Spring WebFlux application has:

- public `GET /public/ping`;
- `GET /api/documents/42` belonging to Alice/tenant Red;
- `GET /admin/reports` for ADMIN only;
- `POST /api/documents` requiring authentication, CSRF depending on credential model;
- frontend at `https://ui.example.test`;
- Reactor Netty origin on port 8080;
- NGINX edge on a staging hostname with `proxy_pass` and forwarded headers;
- default strict firewall, default 400 rejected handler;
- production CDN capable of caching 404s and rewriting URIs.

The team has passing firewall unit tests, yet after rollout users report `/api//documents/42` returns 404 at the edge while origin returns 400; meanwhile some CORS requests fail to complete and operations does not know whether the proxy or Spring caused the error.

### Tasks

1. Diagram all hops: HTTP client → CDN/WAF → NGINX → Reactor Netty → `WebFilterChainProxy` → service.
2. Write `StepVerifier` unit tests proving the strict firewall rejects `TRACE` yet accepts `GET`.
3. Write a `@SpringBootTest(RANDOM_PORT)` test with `WebTestClient.bindToServer()` asserting public GET 200.
4. Verify anonymous private GET is rejected by authentication per test policy.
5. Verify Alice without role ADMIN receives 403 on `/admin/reports`.
6. Explain why `WebTestClient.bindToApplicationContext` does not test the real HTTP parser.
7. Write `curl --http1.1 --path-as-is` commands for dot segments, double slashes, semicolons, and encoded slashes.
8. Compare NGINX `$request_uri` and `$uri`; explain the two `proxy_pass` modes with and without a URI.
9. Design a log format containing only request ID, status, `upstream_status`, and timing; never log raw paths/queries.
10. Test the same request against origin and edge, determining which layer returned 400/403/404.
11. Add a metric inside `ServerExchangeRejectedHandler` to recognize rejections from Spring.
12. Test `OPTIONS` preflight from an allowed origin and an unknown origin; never use wildcard with credentials.
13. Test cookie/session POST missing a CSRF token without disabling CSRF to mask errors.
14. Test that Bob/tenant Blue cannot read Alice's document 42 even via rewritten URLs.
15. Test `Cache-Control: no-store` and edge cache bypass on private data.
16. Build a regression matrix across HTTP/1.1, HTTP/2, Host/Forwarded, and proxy upgrades.
17. Propose a CI pipeline splitting unit, `RANDOM_PORT`, and edge-to-origin E2E tests.
18. Define rollback criteria if post-deployment private requests return 200 via edge while returning 403 at origin.

### Answer Guide

- Direct firewall tests check only instance behavior; `RANDOM_PORT` checks the real HTTP server; edge E2E checks rewriting, forwarded headers, and caching.
- `WebTestClient.bindToServer()` uses real networking, yet HTTP clients may still canonicalize URIs. `curl --path-as-is` helps inspect client-sent request-targets; proxies can still alter them.
- NGINX `$request_uri` is the original URI, `$uri` is the current normalized URI; `proxy_pass` with a URI suffix can replace the normalized matched location portion.
- Differing 400/403/404 codes do not prove a vulnerability; **authorization/routing/data invariants** matter more than identical status codes.
- Security chains need default-deny; owner/tenant checks must reside in services.
- Spring firewall rejections can be metered inside the rejected handler; edge/parser rejections need separate telemetry.
- Headers/CORS/CSRF/caching/login/logout must be verified according to the credential stack and production topology, not assumed safe merely because a `TRACE` test passed.
- Never use `ServerWebExchangeFirewall.INSECURE_NOOP`, `setUnsafeAllowAnyHttpMethod(true)`, or broad URL relaxations just to make environments "match status codes."

## 25. Pre-Acceptance Checklist

- [ ] Verified the real application runs WebFlux/Reactive Security.
- [ ] Pinned Spring Boot, Spring Security, Spring Framework, Reactor Netty, and proxy versions.
- [ ] Unit tests exist for `StrictServerWebExchangeFirewall` and the rejected handler.
- [ ] Real HTTP server tests exist with `RANDOM_PORT`, not just mock tests.
- [ ] `WebTestClient` integrates over sockets via `bindToServer()` or equivalent config.
- [ ] `curl` tests exist for key raw URIs in authorized environments.
- [ ] Compared client-sent target, proxy-normalized URI, origin-received path, and real handler route.
- [ ] Clear understanding of `proxy_pass` with/without URI, `location` matching, and rewrite policies.
- [ ] No confusion over `Host`/SNI/`Forwarded` headers between direct and edge.
- [ ] 400 is never attributed to the firewall solely from response status.
- [ ] Telemetry separates edge/parser/firewall/authn/authz/router/service errors.
- [ ] Both CORS `OPTIONS` and actual requests are tested.
- [ ] CSRF and session/login/logout are tested per credential model.
- [ ] All sensitive routes have security chain coverage and default-deny.
- [ ] Tenant/owner authorization does not rely on raw paths or client-controlled queries.
- [ ] No request rewrite permits unauthorized users to receive data.
- [ ] Private data sets `no-store` and bypasses shared caches at CDN/proxy.
- [ ] Security response headers/CSP/HSTS/`nosniff` verified over HTTPS/edge.
- [ ] Tokens, cookies, raw URIs/queries, or unsafe exception messages are never logged.
- [ ] TLS verification, WAF, strict firewall, or CSRF are never disabled just to make tests pass.
- [ ] Regression tests cover HTTP/1.1/2, proxy rewrites, Netty upgrades, and rollout/rollback.
- [ ] Test outcomes assert **security invariants** and error sources, not merely `status != 200`.

## References

- [Spring Security — Reactive ServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html): strict firewall, default methods, URI validation, and rejected handler.
- [Spring Security — StrictServerWebExchangeFirewall Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html): predicate APIs, method allowlist, URL rules.
- [Spring Security — WebFilterChainProxy Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/WebFilterChainProxy.html): firewall/rejection handler and security chain selection.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): security integration and `WebTestClient`.
- [Spring Security — Reactive Authorization](https://docs.spring.io/spring-security/reference/reactive/authorization/authorize-http-requests.html): `authorizeExchange`, deny-by-default, and method security.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): preflight and CORS filter ordering.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): CSRF by credential/flow.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `RANDOM_PORT`, `@LocalServerPort`, and `WebTestClient`.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): testing real servers and version-change notes.
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html): `bindToServer` vs. mock bindings.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): `proxy_pass` with/without URI part and forwarding.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): URI normalization, `location`, `$request_uri`, and `$uri`.
- [curl — HTTP requests and request targets](https://curl.se/docs/manpage.html): `--path-as-is`, `--request-target`, and HTTP version control.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and Reactive terminal signals.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, URI semantics, and status codes.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): HTTP message framing, CL/TE, and proxy parsing.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): percent-encoding and path normalization.
- [OWASP — HTTP Request Smuggling](https://owasp.org/www-community/attacks/HTTP_Request_Smuggling): parser discrepancies between front end and back end.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): dot segments and normalization risks.
