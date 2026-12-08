# Integration Testing with Embedded Tomcat

A Servlet that passes unit tests is not guaranteed to work once deployed: URL mappings may be wrong, Filters may execute in an unexpected order, `HttpSession` cookies may lack the right `Path`, multipart uploads may hit Connector limits, or classloader errors may surface only when Tomcat initializes the Context. **Integration testing with embedded Tomcat** bridges the gap between calling a Java method directly and running the application through a real Servlet container.

In this approach, the test process boots Apache Tomcat via the Java API or framework integration, opens an HTTP Connector on an OS-selected port, deploys Servlets/Filters or a web application, sends real HTTP requests, inspects responses and server-side state, and stops/destroys Tomcat after each test case or suite. The goal is **testing behavior across the Tomcat/Servlet lifecycle and HTTP boundary**, rather than replacing full production testing with reverse proxies, multiple nodes, TLS termination, and real databases.

This lesson belongs to the **Embedded Tomcat** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, following the track on Tomcat architecture and operations for Java web applications: Connectors, Servlet lifecycles, classloaders, WAR deployment, sessions/JNDI, TLS, logging, monitoring, performance, and troubleshooting. Examples illustrate Tomcat 10.1 with Jakarta Servlet 6.0 and Java 17; Tomcat 10.1 requires at least Java 11. On Tomcat 9 you must use `javax.servlet.*`, whereas Tomcat 10.1 uses `jakarta.servlet.*`. Dependency versions in examples must align without mixing `javax` and `jakarta` APIs.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences among unit tests, mock web environments, embedded-container integration tests, and deploying onto a dedicated Tomcat instance.
- Boot Tomcat 10.1 inside JUnit Jupiter using the Tomcat API, register a Servlet, pick a random HTTP port, send requests via Java `HttpClient`, and tear down safely.
- Distinguish `addContext` from `addWebapp`; know when `web.xml`, annotations, web fragments, listeners, JSPs, WebSockets, or real WARs are needed.
- Test Servlet mappings, HTTP status/headers/bodies, filter chains, encoding, session cookies, redirects, async, and multipart contracts.
- Configure external dependencies such as JDBC, JNDI, datasources, and authentication using appropriate strategies.
- Design test isolation, timeouts, secret protection, and avoid port collisions and resource leaks in CI.
- Recognize issues embedded tests **do not** automatically prove: proxy configurations, production TLS, differing classloaders, platform/container limits, and clustering.

### 1.1. Core Principle

**Inputs are real HTTP requests; outputs are observable behaviors.** Tests should assert URI, method, status, content type, headers, cookies, bodies, and side effects at the appropriate boundary. Avoid calling `servlet.doGet(...)` with mock requests and naming the test "Tomcat integration".

## 2. Testing Layers and Fidelity Levels

| Test type | Real HTTP socket? | Real Tomcat? | Catches well | Does not fully cover |
|---|---|---|---|---|
| Servlet/service unit test | No, usually mocks | No | Algorithms, validation, branch logic | Real Connector, Context, mappings, filters |
| `MockMvc` / mock web environment | No HTTP socket needed | Usually no | Spring MVC controller/filter logic in mock chain | HTTP protocol and Tomcat Connector semantics |
| Embedded Tomcat with `addContext` | Yes | Yes | Programmatically created Servlets/mappings, HTTP request/response, basic lifecycle | Full WAR discovery, default `web.xml`, deployment descriptors |
| Embedded Tomcat with `addWebapp` | Yes | Yes | WAR/exploded app, `web.xml`, fragments, `ServletContainerInitializer` | Packaging/service-manager/real proxy differences |
| Spring Boot `RANDOM_PORT` | Yes | Yes if app uses embedded Tomcat | Full application context, filter chain, HTTP behavior | Does not prove external Tomcat WAR deploy works |
| Dedicated Tomcat in container/VM | Yes | Yes, closer to production | `server.xml`, WAR, service setup, environment | May still miss LB, TLS, scale, real traffic |
| End-to-end via ingress/LB | Yes | Yes if backend is Tomcat | Proxy headers, TLS, routing, business flows | Does not replace unit tests pinning small bugs |

No single layer is "best" for every problem. Unit tests should be fast and isolated, embedded integration tests faithful to the Servlet container, and contract/E2E tests validate the deployment environment. A balanced suite layers **complementary tiers** instead of forcing every test into a costly full-stack test.

### 2.1. When Should You Use Embedded Tomcat?

- Verifying URL mappings, Filter ordering, `ServletContextListener`, or servlet initialization.
- Testing real behavior of sessions, cookies, redirects, async, streaming, and multipart uploads.
- Testing a standalone Servlet/Jakarta Filter library without Spring Boot.
- Reproducing bugs tied to Context configuration or Tomcat Connectors invisible in unit tests.
- Writing integration tests with a Java HTTP client to verify status/header/body contracts.
- Testing WAR behavior under the same Tomcat major/minor branch as production at an appropriate level.

If the goal is merely checking arithmetic, DTO mapping, or a service independent of Servlet APIs, embedded Tomcat is unnecessary overhead.

### 2.2. Boundaries Never to Equate

Embedded Tomcat runs the same container implementation, yet differing configurations can diverge from production: XML files, `CATALINA_BASE`, connectors, valves, `SSLHostConfig`, shared libraries, JNDI, WAR classloading, reverse proxies, thread pools, and OS limits. In particular, running Tomcat inside the test JVM leaves it exposed to shared static state, classpaths, and global system properties of the test runner.

## 3. Two Ways to Build a Context: addContext vs. addWebapp

Tomcat 10.1 provides `org.apache.catalina.startup.Tomcat` for embedding. The API documentation clearly separates two deployment modes:

### 3.1. addContext for Small Tests Registered in Code

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(tempBase.toString());
tomcat.setPort(0);
Context context = tomcat.addContext("", webRoot.toString());
Tomcat.addServlet(context, "ping", new PingServlet());
context.addServletMappingDecoded("/ping", "ping");
~~~

`addContext` creates a Context in programmatic mode. **It does not apply default `web.xml` in the same way as `addWebapp`.** This test fits an explicitly registered Servlet well; never use its result to claim `@WebServlet` annotations, `ServletContainerInitializer`s, web fragments, and descriptors in a real WAR work properly.

### 3.2. addWebapp for Real Web Applications

~~~java
Context context = tomcat.addWebapp(
        "/inventory", explodedWebapp.toAbsolutePath().toString());
~~~

`addWebapp` deploys a webapp onto the Host via the embedded Tomcat API, processing `web.xml`, web fragments, and `ServletContainerInitializer` per config. `docBase` must be a valid, existing absolute path pointing to the artifact/webapp under test. When testing a WAR, pass the WAR or exploded directory supported by your Tomcat version; confirm the file actually exists.

### 3.3. Quick Selection Table

| What to verify | `addContext` | `addWebapp` |
|---|---|---|
| Servlet registered manually in code | Suitable | Usable, though unnecessary |
| `@WebServlet` / `@WebFilter` annotations | Insufficient unless matching scanning enabled | Better suited |
| `WEB-INF/web.xml` | Not primary target | Suitable |
| Web fragments/`ServletContainerInitializer` | Does not guarantee full deployment discovery | Suitable |
| JSP/JSTL | Needs extra Jasper/defaults | Suitable with matching engine/dependencies |
| Session with a single small Servlet | Suitable | Suitable |
| Validating releasable WAR artifact | Incomplete representation | Better suited |
| Ultra-fast unit-like test | Simple | More startup/classpath work |

**Rule:** pick the lightest deployment mode that remains genuine for the component under test. Never write a test with `addContext` and claim the production WAR's XML filter mappings are verified.

## 4. Versions and Dependencies

### 4.1. Tomcat and Servlet Namespaces

| Tomcat | Typical Servlet API | Application namespace | Minimum Java |
|---|---|---|---|
| 9.x | Servlet 4.0 | `javax.servlet.*` | Java 8 (per supported release) |
| 10.1.x | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Java 11 |
| 11.x | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Java 17 |

Never mix `tomcat-embed-core` 10.1 with a `servlet-api` 4.x dependency on the same test classpath. A `ClassNotFoundException`/`NoSuchMethodError` at startup may stem from a version mismatch rather than Servlet code.

### 4.2. Maven Dependencies for a Standalone Example

Example properties and dependencies inside a complete POM:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <version>10.1.62</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.12.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

The snippet above applies to tests when production code does not invoke Tomcat APIs directly. If main code contains Servlet/Filter classes, the project also needs a compile dependency on the Jakarta Servlet API with an appropriate `provided` or container-managed scope. In apps embedding Tomcat at runtime, `tomcat-embed-core` must not stay in `test` scope.

Select Tomcat/JUnit versions via your project's BOM or dependency management and keep security patches current; never put two different Tomcat versions on the same runtime classpath. Illustrative versions do not imply the latest patch at any given time.

### 4.3. Conditional Additional Modules

| Feature to test | Typically required |
|---|---|
| Basic Servlet/Jakarta HTTP | `tomcat-embed-core` |
| JSP/Jasper | `tomcat-embed-jasper` and matching JSP dependencies |
| Jakarta WebSocket | `tomcat-embed-websocket` and matching client API/library |
| Spring Boot Servlet web | Spring Boot starter web + chosen embedded container |
| Real database for integration tests | JDBC driver, `DataSource`, test DB/Testcontainers |
| Jackson/JSON | Application serializer/deserializer, not Tomcat alone |

Do not include unnecessary modules in tests. Remember `tomcat-embed-core` does not automatically include full Tomcat distribution extras such as Manager/Host Manager, default webapps, or bundled `server.xml`.

## 5. Core Exercise: JUnit Starting Tomcat and Sending Real HTTP

This standalone example highlights the essentials: each test gets its own base directory; Connector chooses `port=0`; the Servlet mounts at the root Context; requests travel over sockets; timeouts are finite; and Tomcat stops/destroys after the test. In real projects, dependencies/versions, classpath, and logging must align with the build layout.

### 5.1. Complete Test Class

~~~java
package com.example.inventory;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class EmbeddedTomcatIT {
    @TempDir
    Path testDir;

    private Tomcat tomcat;
    private URI baseUri;

    @BeforeEach
    void startTomcat() throws Exception {
        Path base = Files.createDirectories(testDir.resolve("tomcat-base"));
        Path docBase = Files.createDirectories(testDir.resolve("webroot"));

        tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setPort(0);

        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        Context context = tomcat.addContext("", docBase.toString());
        Tomcat.addServlet(context, "pingServlet", new HttpServlet() {
            @Override
            protected void doGet(
                    HttpServletRequest request,
                    HttpServletResponse response) throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write("pong");
            }
        });
        context.addServletMappingDecoded("/ping", "pingServlet");

        tomcat.start();
        int actualPort = connector.getLocalPort();
        assertTrue(actualPort > 0, "Connector failed to bind");
        baseUri = URI.create("http://127.0.0.1:" + actualPort);
    }

    @AfterEach
    void stopTomcat() throws Exception {
        if (tomcat != null) {
            try {
                tomcat.stop();
            } finally {
                tomcat.destroy();
            }
        }
    }

    @Test
    void requestGoesThroughRealHttpConnector() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/ping"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        assertEquals(200, response.statusCode());
        assertEquals("pong", response.body());
        assertTrue(response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .startsWith("text/plain"));
    }
}
~~~

### 5.2. Why Does Every Detail Above Matter?

| Line/idea | Purpose |
|---|---|
| `@TempDir` | Provides an isolated folder per test, avoiding shared `work`/`logs` |
| `setBaseDir(...)` | Prevents writing Tomcat state into project root or `user.dir` unintentionally |
| `setPort(0)` | OS assigns a free port, preventing collisions across tests/CI jobs |
| `getConnector()` before `start()` | Creates default Connector; `setPort` alone does not guarantee creation |
| `setProperty("address", "127.0.0.1")` | Restricts listener to loopback for local test runs |
| `addContext("", ...)` | Programmatic root context, no WAR needed |
| `addServlet` and `addServletMappingDecoded` | Explicit mapping without relying on annotation scanning |
| `connector.getLocalPort()` after start | Retrieves actual port when `port=0`, never using configured `0` |
| `HttpClient.send(...)` | Traverses full HTTP stack instead of calling `Servlet.doGet` directly |
| Request timeout | Prevents test from hanging indefinitely on server failure |
| `stop()`, `destroy()` | Releases Connector, thread pools, and container lifecycle |

Initialization order is especially important: **`setBaseDir` should run first** when constructing Tomcat per API docs; the Connector must be created and customized before startup. Modifying those values after Tomcat has started does not guarantee the running Connector reconfigures cleanly.

### 5.3. Scope of the Test

This test proves Tomcat accepts a `GET` over its HTTP Connector, maps `/ping` to the registered Servlet, and returns `200`/`pong`. It does **not** prove Servlet annotations are scanned, production authentication works, TLS is properly configured, or a WAR deploys cleanly to standalone Tomcat. Those require corresponding setups and assertions.

### 5.4. What If Startup Fails?

An exception may happen after instantiating Tomcat yet before `start()` completes. Teardown must still clean up resources. In larger harnesses/fixtures, wrap startup in `try/finally` inside the factory or use a JUnit lifecycle extension so cleanup exceptions never mask the original startup failure. Never leave Tomcat running in the test JVM after an assertion fails.

If `destroy()` fails because resources remain held, log both the original exception and teardown errors separately; never treat force-killing the test process as a substitute for fixing application resource leaks.

## 6. Port, URI, Host, and Context Path

### 6.1. Why Not Hardcode Port 8080?

CI agents may run multiple concurrent builds or already have Tomcat/local services holding port 8080. Hardcoding ports produces "Address already in use" errors unrelated to code. `setPort(0)` lets the OS allocate a port when binding the socket; after `start()`, read `connector.getLocalPort()` to construct the URI.

**Avoid this pattern:**

~~~text
Open ServerSocket(0) to find a free port
Close ServerSocket
Tell Tomcat to bind the port just discovered
~~~

Between closing and binding, another process can grab that port: this is a **time-of-check/time-of-use race**. Letting the Connector bind port 0 directly and reading the allocated port is far safer.

### 6.2. Root Context vs. Non-Root Context

In the Tomcat API:

~~~java
Context root = tomcat.addContext("", rootDocBase.toString());
Context inventory = tomcat.addContext(
        "/inventory", inventoryDocBase.toString());
~~~

Mapping `/ping` inside root Context yields `/ping`. The same mapping inside Context `/inventory` yields `/inventory/ping`. Never write the mapping with both context path and servlet path (like `/inventory/ping`) inside Context `/inventory`, as that produces `/inventory/inventory/ping`.

### 6.3. URL Encoding and Query Strings

When constructing requests, use standard `URI`/URI builders instead of concatenating raw user input into URLs. Test edge cases:

- Query parameters with UTF-8 and percent-encoding.
- Encoded slashes; depending on Connector policy Tomcat may reject or handle them specifically.
- Path traversal, dot segments, backslashes, and encoded reverse solidus.
- Unicode characters in paths/bodies and `Content-Type` charsets.

Do not hardcode assumptions that a dangerous path always yields one fixed status code across every Tomcat version/config. What matters is testing the **security policy required by the application** and verifying requests cannot escape the webroot.

### 6.4. Host Header

In multi-virtual-host applications, the `Host` header selects the target Host. Testing a root Context on the default Host does not exercise production Host mappings. When business rules depend on absolute redirects or domain-specific behavior, test `Host`, forwarded headers, and schemes together; never trust arbitrary client-sent headers at the authorization layer.

### 6.5. Never Call await() Inside JUnit

~~~java
tomcat.getServer().await();
~~~

`await()` belongs in launcher programs that block the main thread to keep Tomcat running. **Never call it inside `@Test` setup** without dedicated thread/timeout control, or the test will hang indefinitely waiting for a shutdown signal. Right after `tomcat.start()`, tests can send HTTP requests immediately while teardown handles stopping the server.

## 7. Right-Sized Assertions for the HTTP Contract

A valuable test checks more than `status=200`—it asserts the committed contract:

| Signal | Example assertion | Notes |
|---|---|---|
| HTTP status | 200, 201, 400, 401, 403, 404, 409, 500 | Distinguish errors from app, container, and proxy |
| `Content-Type` | `application/json`, charset `UTF-8` | Do not assume fixed parameter ordering in headers |
| Body | JSON object/fields, text output | Parse JSON by schema instead of brittle full-string equality |
| `Location` | Redirects to valid URI | Relative vs. absolute URI; Host/scheme |
| `Set-Cookie` | `JSESSIONID` attributes | Never assert exact random session ID values |
| `Cache-Control` | `no-store` for sensitive data | May be set by Filter or Servlet |
| Security headers | HSTS, CSP, `X-Content-Type-Options` | HSTS matters over HTTPS; Tomcat does not add all headers by default |
| Compression | `Content-Encoding` when enabled | Auto-decompressing clients can mask raw wire bytes |
| Character encoding | Unicode text intact without mojibake | Verify source, request, and Servlet response charsets |
| Error payload | Error code/schema without stack traces | Do not assert fragile exception wording |

### 7.1. Testing Negative Paths

An endpoint returning 200 on the happy path can still be broken:

- Unsupported methods should return 405.
- Invalid `Content-Type` should return 415 or contract error.
- Payloads missing required fields should return 400/422 per design.
- Missing authentication must return 401, not 500.
- Insufficient permissions must return 403 without leaking another user's data.
- Missing resources must return 404 per routing rules.
- Oversized requests must be rejected at the proper layer without unbounded disk writes.

Statuses may originate from the app or the container. Tests should confirm **who owns the error contract** rather than assuming every 4xx/5xx is Tomcat's doing.

### 7.2. Testing Large Bodies and Streaming

You do not always need to assert the full string of a multi-megabyte response. Verify status, content type, byte count/checksum, and streaming to EOF. Timeout/cancellation tests need strict budgets and cleanup; never generate unbounded payloads on CI workers just to "stress test".

### 7.3. Assert Outcomes Before Implementation Details

If tests require the HTTP client to receive `Secure`/`HttpOnly` session cookies, assert `Set-Cookie` and cross-request behavior rather than merely inspecting a Context property. If tests require a `ServletContextListener` to initialize a resource, verify observable effects (endpoint works, resource available) alongside dedicated listener lifecycle tests.

## 8. Testing Servlet, Filter, and Listener Lifecycles

### 8.1. Servlet init/service/destroy

A Servlet lifecycle: container instantiates, calls `init`, invokes `service`/`doGet`/`doPost` concurrently, and calls `destroy` when Context stops. Tests can pass a thread-safe event collector via fixture to confirm:

~~~text
START embedded Context
  -> Servlet.init() on load/startup per config
  -> GET /probe
  -> Servlet.service() / doGet()
STOP Context
  -> Servlet.destroy() if Servlet was initialized
~~~

Never assert `init` always runs before the first request unless `load-on-startup` is configured; Servlets initialize lazily by default. Also never test `destroy` by calling `Servlet.destroy()` manually, as that bypasses the container lifecycle.

### 8.2. Filter Chain

Example processing order:

~~~text
HTTP request
  -> SecurityFilter
    -> CorrelationIdFilter
      -> AuditFilter
        -> Servlet
      <- AuditFilter response path
    <- CorrelationIdFilter response path
  <- SecurityFilter response path
HTTP response
~~~

To accurately verify `web.xml`/`@WebFilter` ordering and URL patterns, deploy via `addWebapp` rather than mocking or calling `doFilter` directly. Test normal requests, auth-rejected requests, exception-throwing requests, and async requests if Filters declare `asyncSupported`.

### 8.3. Dispatcher Types

Filters apply to `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, and `ASYNC` per mapping. A Filter mapped only to `REQUEST` will not automatically run again on `ASYNC` dispatches. Send requests triggering each dispatch type and assert counts/headers/callbacks per contract. Do not claim "the Filter didn't run" if the request entered via an unconfigured dispatch type.

### 8.4. ServletContextListener

To test real listener `init`/`destroy`, build a webapp with `web.xml` or framework-supported `ServletContainerInitializer`, deploy via `addWebapp`, and observe resource lifecycles. Verify cleanup of `DataSource`, executors, schedulers, and driver registrations; after Context stops, zero app threads should pin old classloaders.

### 8.5. Separate Lifecycle States

`Tomcat.start()` completing does not prove every Context is healthy: one Context can fail initialization while the Connector still serves another app. Check individual Context states, startup exceptions, and the specific app's endpoints rather than merely checking an open port.

## 9. Testing HttpSession and Cookies Across Multiple HTTP Requests

A bug easily missed in unit tests is session state vanishing across HTTP calls because the client drops `JSESSIONID`, cookie `Path` mismatches, or the Context resets between requests.

### 9.1. Minimal Stateful Servlet

Example counter Servlet for tests:

~~~java
package com.example.inventory;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public final class CounterServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        Integer old = (Integer) session.getAttribute("count");
        int next = old == null ? 1 : old + 1;
        session.setAttribute("count", next);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().print(next);
    }
}
~~~

Register in the embedded Context:

~~~java
Tomcat.addServlet(context, "counter", new CounterServlet());
context.addServletMappingDecoded("/counter", "counter");
~~~

This example **is not a concurrency-safe transactional counter**. It merely demonstrates preserving session state across sequential requests; `HttpSession` does not make read–modify–write atomic.

### 9.2. Java HttpClient and CookieManager

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;

CookieManager cookies = new CookieManager();
cookies.setCookiePolicy(CookiePolicy.ACCEPT_ALL);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

URI endpoint = baseUri.resolve("/counter");
HttpRequest req = HttpRequest.newBuilder(endpoint)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

String first = client.send(req, HttpResponse.BodyHandlers.ofString()).body();
String second = client.send(req, HttpResponse.BodyHandlers.ofString()).body();

assertEquals("1", first);
assertEquals("2", second);
~~~

This snippet sits inside a test method where `baseUri` was obtained from the Connector; it is not a standalone class. To simulate a **new client**, instantiate a fresh `CookieManager`/`HttpClient` rather than reusing the prior test's cookie jar. Never assert exact random `JSESSIONID` strings; assert cookie placement and preserved state across calls.

### 9.3. Session Lifecycle Cases to Test

- Cookieless request creates a session when the endpoint requires one.
- Two sequential requests sharing cookies observe preserved state.
- A second client with a separate cookie jar gets an independent session.
- Calling `invalidate` on logout prevents subsequent requests from reusing old state.
- Short-timeout expiry tested cleanly in staging.
- `changeSessionId` after login rotates the ID per security flow.
- Cookie `Path`/`Secure`/`HttpOnly`/`SameSite` match application contract.

Never rely on multi-second `Thread.sleep` as the primary check for session timeout: expiration scheduling lacks millisecond precision. Configure a brief test timeout with bounded polling, or test expiry logic at another tier to keep tests non-flaky.

### 9.4. Cookie Flags and HTTP vs. HTTPS

A cookie marked `Secure` will not be sent by browsers/clients over plain HTTP. If a localhost HTTP test loses sessions when `Secure` cookies are enabled, that is proper security behavior, not a Tomcat bug. To verify cookie security end-to-end, use an HTTPS test setup with a test truststore/certificate and inspect `Set-Cookie`; never disable TLS validation across all tests and declare security verified.

### 9.5. HttpSession Does Not Equal Session Replication

A single embedded Tomcat proves only local session behavior. Testing `DeltaManager`/`BackupManager`, sticky routing, and failover requires at least two Tomcat instances with real cluster networking/config and a proxy/LB in front. A JUnit test hitting `/counter` twice on one server **does not** prove state survives node loss.

## 10. Testing Encoding, Forms, and JSON

### 10.1. UTF-8 on Request and Response

A Servlet can mangle non-ASCII text if charset is not set before `getWriter()`:

~~~java
response.setContentType("text/plain;charset=UTF-8");
response.getWriter().write("Đơn hàng đã được tạo");
~~~

Send requests containing Unicode characters and assert both `Content-Type` and decoded bodies. For `application/json`, parse responses with a JSON library and assert fields rather than comparing raw strings sensitive to key order or whitespace.

### 10.2. Form POST and Request Parameters

For `application/x-www-form-urlencoded`, the container parses parameters per Servlet/Connector rules. Test:

| Input | Expected behavior |
|---|---|
| Valid `key=value` | Servlet receives exact parameter |
| URL-encoded Unicode | No mojibake |
| Repeated keys | `getParameterValues` returns values per contract |
| Missing required field | 400/422 per API policy |
| Body exceeding configured limit | Rejected safely without OOME |
| Unexpected charset | Handled cleanly or reports clear error |

Do not hardcode expectations exceeding Tomcat limits (`maxParameterCount`, `maxPostSize`, `parseBodyMethods`) unless the test matches production config. An app passing `addContext` with default Connector settings might fail against production `server.xml` with tighter parameter caps.

### 10.3. JSON Validation and Security

When services use Jackson or framework mapping, verify:

- Missing/unknown fields follow schema rules.
- Deeply nested or oversized payloads are bounded.
- Parse failures never leak stack traces, SQL, or secrets.
- Proper error `Content-Type` and status codes.
- Raw bodies/tokens are never logged for debugging.

Tomcat is only a Servlet container; it neither validates JSON schemas nor enforces business rules. Test those end-to-end across the HTTP boundary into application code.

## 11. Multipart Upload, Streaming, and Resource Limits

Multipart behavior depends on Servlet multipart config, app code, Tomcat Connector limits, request size, temp file locations, and any reverse proxy in front.

### 11.1. Servlet Multipart

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;

import java.io.IOException;

@MultipartConfig(
        fileSizeThreshold = 0,
        maxFileSize = 1024 * 1024,
        maxRequestSize = 2 * 1024 * 1024)
public final class UploadServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException, jakarta.servlet.ServletException {

        Part file = request.getPart("file");
        if (file == null) {
            response.sendError(400, "Missing file");
            return;
        }

        // Example measures size only; does not persist user data.
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().print(file.getSize());
    }
}
~~~

With `addWebapp`, `@MultipartConfig` is processed during valid discovery/deployment. With `addContext` and programmatic Servlet registration, **do not assume annotations are scanned automatically**: attach `MultipartConfigElement` to the wrapper/registration or use real `addWebapp`. Since the test evaluates multipart handling, setting up the config/annotation must be part of the tested setup, not bypassed by assumption.

### 11.2. Cases to Verify

| Case | What to assert |
|---|---|
| Small valid file | 2xx and accurate metadata/byte count |
| Missing file part | 400 or error contract |
| File exceeding `maxFileSize` | Rejected without writing beyond quota |
| Total parts exceeding `maxRequestSize` | Safely rejected |
| Filename containing path segments | Client filename never dictates disk path |
| Spoofed `Content-Type` | Content validated by app rules |
| Client aborts mid-upload | Streams and temporary files cleaned up |
| Concurrent uploads | Stays within disk/heap/thread budgets |

Different protection layers may return varying statuses depending on Tomcat, framework exception handlers, and proxies. Assert the intended policy (no out-of-bounds disk writes, no OOME, proper error payload) rather than insisting on an unspecified status code.

### 11.3. Never Buffer Entire Bodies in Heap

In integration tests, payloads of a few megabytes suffice to verify streaming and temp file cleanup. Never call unbounded `readAllBytes` or simulate 10 GB uploads that OOM the CI agent. Use bounded test data, checksums, and hard timeouts.

### 11.4. Connector, Servlet, and Proxy Have Distinct Limits

Tomcat Connector `maxPostSize` governs automatically parsed form parameters, not uniformly every raw HTTP body. `MultipartConfig` caps `maxFileSize`/`maxRequestSize` for multipart Servlets; Nginx `client_max_body_size` runs before Tomcat sees the request; apps also enforce business quotas. Embedded Tomcat tests will not exercise Nginx limits unless Nginx participates in the test topology.

## 12. Servlet Async and Timeouts

Servlet 6.0 supports async processing via `request.startAsync()` and `AsyncContext.complete()`. Calling Servlet methods directly in unit tests fails to reproduce Tomcat's request/response lifecycle.

### 12.1. Sync vs. Async Difference

~~~text
Synchronous:
HTTP request -> Connector -> Filter -> Servlet -> response commit -> client

Asynchronous:
HTTP request -> Servlet.startAsync()
            -> return request thread
            -> async task/dispatch/complete
            -> response -> client
~~~

Async processing does not make work finish faster nor bypass ThreadPool, executor queue, JDBC pool, or memory limits. It changes only the waiting/execution model.

### 12.2. Async Test Cases

- Successful request calls `AsyncContext.complete` exactly once.
- Failing callback returns the error contract without leaving the request hanging.
- `AsyncContext` timeout invokes listener/error handling cleanly.
- Client disconnect/cancel cleans up or halts running tasks per policy.
- Filter mappings include `DispatcherType.ASYNC` and `asyncSupported` where required.
- No double-committed responses or writes after `complete`.

Set the HTTP client timeout longer than the expected app/container timeout so tests receive the intended timeout error response. Also enforce global test budgets and cleanup if a service hangs. Never use tight `Thread.sleep` timings to assert callback order; use `CountDownLatch`, `CompletableFuture`, and synchronization primitives when fixtures control execution.

### 12.3. Streaming and Server-Sent Events

SSE holds a long-lived response without ending within seconds like normal requests. Tests should read a bounded number of events/frames with a timeout, assert formatting, then cancel the connection and verify cleanup. Using `BodyHandlers.ofString` against an infinite stream will hang until timeout.

## 13. WebSockets and JSP in Embedded Tomcat

### 13.1. WebSockets Are Not Included with Core Alone

Jakarta WebSocket generally requires `tomcat-embed-websocket` and matching endpoint/discovery configuration. Handshake tests should use a real WebSocket client to verify:

- Successful upgrade (`101`), not just HTTP GET 200.
- Echo/message frames per protocol.
- Subprotocols and Origin/auth policies.
- Close codes, ping/pong, or heartbeats when applicable.
- Session/thread cleanup after close.

If WebSocket endpoints live in a WAR using `@ServerEndpoint`, `addWebapp` exercises endpoint registration properly. With `addContext` assembling Servlets manually, `Tomcat.start()` alone does not prove `WebSocketContainer` initialized properly.

### 13.2. JSP and Jasper Require Matching Modules/Config

`tomcat-embed-core` does not include a full JSP compiler. Testing real JSPs may require `tomcat-embed-jasper` and matching JSP tag libraries. Deploy an exploded webapp/WAR with `/WEB-INF`, JSPs, and config, then request the JSP over HTTP. Never test JSPs by reading `.jsp` files as raw static text.

If production serves only JSON APIs without JSP, omitting Jasper reduces startup overhead and attack surface.

### 13.3. Never Mix Servlet/JSP/WebSocket API Versions

A dependency tree mixing Jakarta Servlet 6.0 with legacy `javax.servlet.*` frameworks triggers `NoClassDefFoundError` during Context scanning—often surfacing clearest under `addWebapp`. Lock dependency versions to Tomcat 10.1 and your framework, never upgrading one Tomcat module independently past the rest.

## 14. JDBC, JNDI, and Non-Tomcat Dependencies

Embedded Tomcat provides only the Servlet environment. It **does not create real PostgreSQL/MySQL databases, full transaction managers, or internal services**. An API returning 200 against a fake repository can still fail in production due to a wrong JNDI name, missing pool driver, or incompatible DB migration.

### 14.1. Three Database Testing Tiers

| Approach | Strengths | Limitations |
|---|---|---|
| Mock/in-memory fake repository | Fast HTTP flow and error mapping tests | Does not test real SQL, locks, or transaction constraints |
| H2/in-memory DB | Fast, basic SQL/transactions | Not 100% compatible with PostgreSQL/MySQL; can mask bugs |
| Real containerized database | Exercises schema/migrations/queries/transactions on production-like engine | Slower startup; needs Docker/container runtime and cleanup |

When proving PostgreSQL queries work (unique indexes, JSONB, locking, isolation), a database container is far better than H2. When only testing that a Servlet returns 503 when a repository is down, a fake dependency can be sufficient and faster.

### 14.2. Embedded Tomcat JNDI Is Disabled by Default

Per the embedded Tomcat API, JNDI naming is off by default. To test an app looking up `java:comp/env/jdbc/Inventory`, you may need:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(tempBase.toString());
tomcat.enableNaming();
// Add Context and configure NamingResources before start().
~~~

To add a `ContextResource`, test/container code must configure the resource name, type, factory, and pool/driver properties without placing real passwords in test files. Resource type is **`javax.sql.DataSource`**, because `javax.sql` is a Java SE API and keeps that namespace on Tomcat 10/11 even though Jakarta Servlet uses `jakarta.servlet.*`.

### 14.3. What Must a JNDI Integration Test Verify?

- Expected resource name resolves: `java:comp/env/jdbc/Inventory`.
- Resource exists at Context startup and is ready during the application lifecycle.
- Credentials and JDBC URL come from test config/secret sources.
- Real connections open, execute a small query, and commit/roll back transactions cleanly.
- Pool exhaustion/timeouts map to the expected HTTP error contract.
- Pool closes on Context shutdown, leaving no background threads pinning classloaders.

Never put a `DataSource` inside a static `Map` and declare JNDI tested. If production uses Tomcat JNDI resources while tests only inject a Spring `DataSource` bean, tests verify app injection yet **miss Tomcat naming resources completely**.

### 14.4. External HTTP Services

APIs calling identity providers, payment gateways, or inventory services should be tested against a local stub HTTP server / WireMock / MockWebServer to verify HTTP client/timeout/retry logic. Stubs bind random ports, bound requests/timeouts, and use dummy data. Never hit real production APIs to process payments or mutate data in integration tests.

Still, mocked HTTP services do not prove live integration contracts. Supplement with contract tests or permitted staging E2E runs using non-production data.

### 14.5. Transactions Do Not Follow the HTTP Test Thread

In setups like Spring Boot `RANDOM_PORT`, test code and server request handlers run on **different threads/transactions**. Annotating the test method with `@Transactional` does not wrap the server's HTTP request transaction. Thus, test rollback **will not** undo records committed by the server.

Isolation strategies: dedicated test databases/schemas, explicit pre/post-test truncation/cleanup, uniquely namespaced test data, and proper migration resets. Never rely on test `@Transactional` to roll back HTTP side effects.

### 14.6. Testcontainers and Spring Boot for Real PostgreSQL

Illustrative setup for Spring Boot 3.x/Testcontainers with JUnit:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryDatabaseIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("inventory_test");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void databaseBackedEndpointWorks() {
        // Send HTTP to the app's random port and assert DB state.
    }
}
~~~

This is a **test skeleton** runnable only when the project includes matching Testcontainers dependencies, JDBC driver, Spring Boot test, and database migrations. When integrating into a real app, add full endpoints/assertions and imports. Never use sample container passwords against production databases.

### 14.7. Persistence and Testcontainers Do Not Guarantee Isolation Alone

A static DB container shared across multiple test classes can let test order leak state; if SQL transactions or cleanups fail, subsequent tests fail mysteriously. Choose per-test databases, per-class schemas, Flyway/Liquibase migrations, and cleanups balancing startup cost against required isolation.

## 15. Spring Boot Using Embedded Tomcat: RANDOM_PORT Tests

Many Java apps do not instantiate `org.apache.catalina.startup.Tomcat` directly; Spring Boot configures the embedded servlet container via auto-configuration. With Spring MVC and Tomcat selected, **`@SpringBootTest(webEnvironment=RANDOM_PORT)`** starts the web application context with a real HTTP listener.

### 15.1. Spring Boot 3.x Example

Suppose the app serves `GET /api/ping` returning `pong`. Test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
final class InventoryHttpIT {
    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate restTemplate;

    @Test
    void pingOverRealHttp() {
        String url = "http://127.0.0.1:" + port + "/api/ping";
        ResponseEntity<String> result =
                restTemplate.getForEntity(url, String.class);

        assertEquals(200, result.getStatusCode().value());
        assertEquals("pong", result.getBody());
    }
}
~~~

This example uses **Spring Boot 3.x** APIs; newer Spring Boot releases may organize HTTP test clients/packages differently. Check docs for your project's framework version. If Spring Boot is configured to use Jetty or Undertow instead of Tomcat, `RANDOM_PORT` **does not** test embedded Tomcat; inspect the dependency tree and actual web server factory.

### 15.2. MOCK Does Not Equal RANDOM_PORT

| Spring Boot mode | Meaning |
|---|---|
| `MOCK` (default) | Loads web `ApplicationContext` in mock mode; starts no real embedded HTTP server |
| `RANDOM_PORT` | Starts a real web server on a randomly chosen port |
| `DEFINED_PORT` | Starts server on configured port, risking collisions if shared |
| `NONE` | Loads non-web context; does not test servlet HTTP |

`@AutoConfigureMockMvc` tests Spring MVC request/response logic inside a mock chain—useful, yet **never tests the Tomcat Connector**. When asking "does the Servlet container bind and process real HTTP requests?", choose `RANDOM_PORT` or direct embedded Tomcat.

### 15.3. Spring Test Context Caching

Spring Test caches `ApplicationContext` across test classes sharing compatible configs to save startup time. That speeds up suites yet risks state leaks if tests mutate singleton beans, static properties, or in-memory caches. Use clean fixture resets; reserve `@DirtiesContext` for cases genuinely requiring a fresh context given its startup cost.

In direct Tomcat JUnit fixtures, prefer per-test server/context isolation or group read-only tests compatibly; never design tests dependent on method execution order.

### 15.4. Spring Boot Fat JAR Differs from External Tomcat WAR

If production deploys a Spring Boot fat JAR, `RANDOM_PORT` with matching Tomcat version/config is quite faithful. If production deploys a WAR onto standalone Tomcat, add WAR-level deployment tests covering Servlet initializers, `provided` dependencies, context descriptors, and classloader conflicts.

Never assume a passing `RANDOM_PORT` test guarantees external Tomcat automatically supplies matching datasources, JNDI, SSL connectors, Realms, or shared libraries.

## 16. Authentication, Authorization, and Security Controls

Embedded Tomcat can use a default/in-memory `Realm` for simple cases. That **does not** replace production security configs using LDAP, OIDC, mTLS, SSO, container-managed auth, or custom Filters.

### 16.1. Critical Security Tests

- Anonymous requests to public routes succeed.
- Anonymous requests to private routes return 401 or redirect to login per policy.
- Authenticated requests with the right role gain access.
- Users lacking required roles receive 403.
- Session IDs rotate upon login/privilege changes per design.
- Logout invalidates sessions or tokens per contract.
- State-changing endpoints enforce CSRF tokens when using cookie sessions.
- Malicious or malformed headers cannot bypass authentication filters.

Distinguish **authentication** (who the caller is) from **authorization** (whether the caller may access this resource). Testing authentication alone without checking that user A cannot read user B's order misses IDOR bugs.

### 16.2. Cookie and Session Security

Check `Set-Cookie` attributes: `Secure` (over HTTPS), `HttpOnly`, `SameSite`, `Domain`, and `Path` per policy. Never log raw tokens/`JSESSIONID` into test artifacts or CI logs. Session identifiers are credentials; protect them like secrets.

### 16.3. Response Headers

Apps may emit `Content-Security-Policy`, `X-Content-Type-Options`, `Referrer-Policy`, and HSTS. HSTS is meaningful only over HTTPS and may be added by a proxy; plain HTTP embedded tests do not cover production TLS termination. If security headers come from a reverse proxy, test at the proxy/E2E tier.

### 16.4. Header Spoofing via Reverse Proxy

Sending `X-Forwarded-For`, `X-Forwarded-Proto`, or `Forwarded` straight to Tomcat does not prove proxy trust rules are sound. When using `RemoteIpValve`, configure trusted/internal proxies, then test both legitimate proxied traffic and spoofed headers from untrusted clients.

Localhost HTTP tests alone can miss broken redirect schemes or dropped `Secure` cookies at TLS termination. Cover those with at least one integration test matching the proxy + Tomcat topology.

## 17. TLS, HTTP/2, and Limits of Embedded Testing

### 17.1. HTTPS on an Embedded Connector

Tomcat supports `SSLHostConfig`/certificates for TLS connectors. In tests, use **test-only key pairs and managed test CAs/truststores**, never production private keys. Valuable assertions:

- HTTPS handshake succeeds against the trusted test CA.
- Plain HTTP requests are not inadvertently accepted on the HTTPS listener.
- HTTP→HTTPS redirects use the right host/port.
- `Secure` cookies are sent by clients per policy.
- Unsupported TLS versions/ciphers are rejected per contract.
- Client certificate auth works when mTLS is required.

Never disable hostname verification or trust all certificates on an HTTP client and claim "TLS verified". Disabling verification is acceptable only in narrowly isolated tests and must be documented explicitly as skipping trust validation.

### 17.2. HTTP/2 and ALPN

An HTTP client may default to HTTP/1.1 even when production speaks HTTP/2 via proxy or Connector. To truly test HTTP/2:

- Configure Connector/`UpgradeProtocol` for HTTP/2 per Tomcat version.
- Configure TLS/ALPN if using `h2` over TLS.
- Instruct the client to use HTTP/2 and assert `response.version()`.
- Test streaming, multiplexing/concurrency, and header handling within bounds.

If `HttpClient` falls back to HTTP/1.1, a 200 test passes **without proving HTTP/2 works**. Similarly, HTTP/2 to a proxy does not prove the proxy→Tomcat hop uses HTTP/2.

### 17.3. Keep Connector Limits Scoped Appropriately

Attributes like `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, `maxHttpRequestHeaderSize`, `maxParameterCount`, `maxPartCount`, or compression shape behavior depending on workload and Tomcat version. Never copy production numbers blindly into tests: some settings slow tests down or overwhelm CI resources.

Separate:

- Contract tests: invalid requests blocked, header/body size caps match app limits.
- Capacity tests: Connector handles sized throughput/concurrency.
- Load/performance tests: measure p95/p99 stably—**never treat a simple JUnit integration test as a production benchmark**.

## 18. Testing WAR Artifacts and Real Classloaders

A frustrating bug occurs when tests pass with programmatically registered Servlet objects yet WAR deployment fails due to missing dependencies, `javax`/`jakarta` mismatches, invalid `web.xml`, or misplaced classes.

### 18.1. Deployment Tests Must Use the Actual Artifact

With Maven `packaging=war`, the final artifact sits at `target/inventory.war` after `package`. An integration test in `verify` can deploy that artifact via `addWebapp` or a separate Tomcat process. If using an exploded webapp, confirm it matches the releasable artifact rather than a differently structured source folder.

Minimum assertions:

- The WAR exists with expected `WEB-INF/classes` and `WEB-INF/lib` layout.
- Tomcat initializes the Context cleanly at the right path.
- `web.xml`, `@WebServlet`, web fragments, and `ServletContainerInitializer` run per contract.
- The health endpoint returns expected status/body after startup.
- Static resources/JSPs are served when used by the app.
- Context shutdown finishes cleanly without holding threads/drivers/classloaders.

Checking only that the WAR file exists does not prove Tomcat can deploy it or that Servlet init succeeds.

### 18.2. Test Classpaths Can Mask WAR Bugs

Direct embedded Tomcat runs inside the test JVM, where all test classes and dependencies already live on the application classpath. Calling `Tomcat.addServlet(context, new MyServlet())` instantiates the Servlet on the test classloader; production external Tomcat loads classes from `WEB-INF/classes`, `WEB-INF/lib`, or Common classloaders.

This can mask:

- Missing JARs inside the WAR.
- Dependencies declared in `test` scope instead of `runtime`/`provided`.
- Class conflicts between Common/`lib` and the WAR.
- Broken `ServiceLoader`/`ServletContainerInitializer` discovery.
- Missing `WEB-INF/resources` or default `web.xml`.

To test true isolation, **deploy the WAR via `addWebapp` into an isolated or containerized external Tomcat**, avoiding placing WAR libraries on shared classpaths accidentally.

### 18.3. `addContext` Reload Caveat

The embedded Tomcat API notes that programmatic settings added with `addContext` are not necessarily rebuilt after Context reload; code-registered mappings/Servlets may vanish on reload. If tests exercise Context reload/undeploy/redeploy, use a `LifecycleListener` to restore them or deploy a complete webapp artifact. Never treat an `addContext` demo as a full production hot-reload model.

### 18.4. WAR and Executable JAR Have Different Layouts

In a Spring Boot executable JAR, classes/libraries sit under `BOOT-INF` and load via the Boot launcher. Standalone Tomcat WARs use `WEB-INF/classes` and `WEB-INF/lib`. A `RANDOM_PORT` test running a fat JAR does not verify `packaging=war`; align test strategy with the real release artifact.

### 18.5. Testing Deployment Failures

Maintain a set of smoke/negative deployment tests:

| Simulated error | Expected diagnostic |
|---|---|
| Duplicate Context path | Does not silently replace another app |
| Missing `WEB-INF/lib` JAR | Startup fails with clear root cause |
| Incomplete `javax`→`jakarta` migration | Type/namespace mismatch surfaced clearly |
| Invalid `web.xml` | Startup fails instead of returning false 200 |
| `ServletContextListener` throws exception | Context never marked healthy |
| Missing JNDI Resource | App fails startup/readiness per policy |
| Missing JSP compiler | Never claim JSP passes when only API endpoints run |
| `ServiceLoader`/SCI conflict | Logs and root cause captured in test report |

Never "fix" a startup failure by removing listeners/filters from the test fixture if production enables them.

## 19. Designing Test Fixtures and Isolation

### 19.1. Per-Test Instance vs. Per-Class Instance

| Strategy | Pros | Cons |
|---|---|---|
| One Tomcat per test method | High Context/session/Connector isolation, easy debugging | Higher startup/teardown cost |
| One Tomcat per test class | Faster startup, shared fixture | Sessions/static state/DB may leak across tests |
| One Tomcat for entire suite | Minimal startup overhead | Hard to reset state; flaky and order-dependent |
| Separate Tomcat process/container | Closer to production classpath/cgroups | Complex process/network management, startup, and cleanup |

There is no rigid rule. For small direct Servlet integration tests, per-test is easy to reason about. With Spring Boot, `ApplicationContext` caching trims overhead while requiring careful state resets. For WAR deployments, per-class or dedicated stage runs balance speed and isolation.

### 19.2. State That Easily Leaks Between Tests

- `HttpSession` and `CookieManager` reused unintentionally.
- Application static singletons or caches.
- Database rows and sequences left over from prior tests.
- System properties like `catalina.base`, `user.timezone`, `trustStore`.
- `java.util.logging` `LogManager`/handlers and thread context classloaders.
- Unfinished `ExecutorService`/schedulers/timers/async requests.
- Tomcat default webapp work directories/JSP compilation caches.
- Unclosed TCP sockets/WebSocket sessions/client connection pools.
- Uncleaned files inside temp directories.

A flaky test failing during full/parallel suite runs yet passing alone is a classic symptom of isolation leaks or races—not always "slow CI machines".

### 19.3. Global JVM Properties Are Especially Hazardous

Changing `System.setProperty("catalina.base", ...)`, `javax.net.ssl.trustStore`, or `java.util.logging.manager` in one test affects all other tests in the same JVM. Several Tomcat/JVM subsystems initialize once per JVM or cache global state.

Remedies:

- Prefer instance-level APIs and unique `@TempDir`s.
- If a JVM-global property must change, save the original, restore in `finally`, and isolate via forked processes.
- Never run tests mutating the same global property in parallel.
- Use isolated JVMs/containers when testing process-level startup flags.

Never assume resetting a property to `null` after a test undoes already-initialized subsystems. For JVM startup options, spawning a separate process is far more accurate.

### 19.4. Intentional Teardown Ordering

A cleanup sequence:

~~~text
Stop issuing new HTTP requests
  -> Await/cancel outstanding client requests with timeout
  -> Close WebSocket/SSE sessions
  -> Stop application background workers and schedulers
  -> Tomcat.stop()
  -> Tomcat.destroy()
  -> Close external stubs/DB containers
  -> Clean temp directory once all file handles close
~~~

Some resources are closed by the container lifecycle, so do not close a Tomcat-owned `DataSource` twice; keep ownership explicit. Ensure cleanup exceptions never mask the primary test failure, yet never swallow them silently because leaked threads hang suites.

### 19.5. Multi-Layered Timeouts

Enforce at least:

- HTTP client connect timeout.
- Per-endpoint request/response timeout.
- Timeouts on async jobs, DB queries, and stub calls.
- Test method timeout / overall CI job timeout.
- Teardown grace period and fallback per policy.

If only a test-level timeout is set while sockets stay open and non-daemon threads run, the test JVM can hang after failing. Test timeout paths in staging rather than only happy paths.

### 19.6. Never Rely on Test Execution Order

Create/update/delete tests sharing a database should not require `createOrder` to run before `readOrder`. Have each test seed its own fixture or exercise the full transaction within one method. If `@TestMethodOrder` models a workflow, label it explicitly as a workflow test with dedicated state/cleanup—never as a suite-wide default.

## 20. Running Tests in Parallel

### 20.1. What Does Port 0 Solve?

Each Tomcat binds an ephemeral port, eliminating port collisions. Yet parallel tests can still collide on:

- Shared filesystem `base`/`docBase`.
- Shared DB schemas or static caches.
- Shared JVM-global `System` properties.
- Shared logging configs/`LogManager`.
- Shared test container data.
- Hardcoded external stub server ports.

Thus `port=0` is a **necessary condition**, not sufficient by itself to make embedded tests thread-safe.

### 20.2. Parallel Threads in One JVM vs. Forked JVMs

| Concern | Parallel threads in one JVM | Forked JVMs |
|---|---|---|
| JVM global properties | Shared, collision-prone | Process-isolated |
| Classpath/global singletons | Shared | Fork-isolated |
| Resource footprint | Fewer JVMs overall | Heap/native overhead per fork |
| Port collisions | Avoided via `port=0` | Still requires `port=0` |
| DB/filesystem side effects | Needs explicit isolation | Still needs explicit isolation |
| Debugging failures | Fast, yet prone to races | Logs split across processes |

Never scale parallel forks beyond CI runner CPU/RAM limits. Ten Tomcat JVMs starting simultaneously can `OOMKill` the runner even if each test passes individually.

### 20.3. Isolating Tests with Global Mutations

Tests needing custom `LogManager`, JVM SSL truststores, native agents, or broad `System.setProperty` changes should run in dedicated forks or profiles. If your test runner lacks fork isolation, disable parallelism for that group. Never lock a Java `synchronized` class expecting it to synchronize across forked JVMs.

### 20.4. Repeating Runs to Catch Flakiness

Before release, loop smoke tests under moderate CI load:

- Check port usage and socket release.
- Check test reports for leaked threads.
- Confirm zero dependence on execution timing or ordering.
- Check DB cleanup and test data collisions.

Never "fix" a flaky race by bumping a `sleep` from 1s to 30s. Use condition-based waiting with deadlines and log observed state.

## 21. Maven Surefire, Failsafe, and Gradle

### 21.1. Separating Unit and Integration Tests

By common convention:

- Unit tests: `*Test` or `*Tests`, run by Maven Surefire during `test`.
- Integration tests: `*IT` or `*ITCase`, run by Maven Failsafe during `integration-test` and `verify`.

Conventions apply only when plugin configs and includes/excludes match. Naming a class `EmbeddedTomcatIT` will not run automatically unless Failsafe is configured.

### 21.2. Maven Failsafe

Example under `<build><plugins>` in POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Run the build lifecycle:

~~~bash
mvn verify
~~~

Failsafe defers failing the build during `integration-test` so `post-integration-test` cleanup runs; `verify` evaluates the final pass/fail outcome. **Never run only `mvn integration-test`** and treat it as complete, as that skips `post-integration-test` and `verify`.

JUnit fixtures must still stop/destroy embedded Tomcat instances created inside the test JVM. Failsafe does not replace per-instance lifecycle cleanup.

### 21.3. Surefire and JUnit Platform

When using JUnit 5/Jupiter, ensure compatible engine/provider versions with Maven Surefire/Failsafe and dependencies. Confirm tests are actually discovered and `testsRun` is non-zero. Never treat a green build saying "No tests to run" as passing integration tests.

### 21.4. Gradle

Gradle configures JUnit Platform on `test`:

~~~groovy
tasks.test {
    useJUnitPlatform()
}
~~~

To run integration tests in a separate task, configure additional source sets / JVM test suites, classpaths, and reporting per project conventions. Renaming a class suffix to `IT` does not automatically create an `integrationTest` task in Gradle. You can use the JVM Test Suite Plugin on supported Gradle versions, verifying syntax against your exact Gradle release.

### 21.5. Recommended CI Stages

~~~mermaid
flowchart LR
    U[Unit tests] --> E[Embedded Tomcat HTTP tests]
    E --> W[WAR deployment tests]
    W --> D[Real DB integration tests]
    D --> P[Proxy/TLS/End-to-end staging checks]
    P --> R[Release gate]
~~~

Independent stages can run in parallel when isolation allows rather than strictly sequentially; the diagram emphasizes **increasing fidelity**. CI must pinpoint which tier failed (Servlet, WAR, DB, proxy), archive relevant logs/artifacts, and avoid blind infinite retries.

## 22. Test Data, Environment Config, and CI Security

### 22.1. Synthetic Yet Representative Data

A test suite should include:

- Dummy usernames and roles, never real users.
- Small, medium, and oversized JSON/CSV payloads.
- Vietnamese Unicode strings.
- Headers/paths with unusual characters or encodings.
- Database fixtures exercising unique constraints, nulls, foreign keys, and transaction rollbacks.
- Dedicated test session cookies, never printed into public reports.

Never copy production databases into CI assuming "it's just for tests"; user data leaks into logs, heap dumps, or cached containers.

### 22.2. Config Precedence

Embedded Tomcat can read system properties, environment variables, and framework configs. Tests should explicitly set essential keys and fail fast if production configs ever leak in. Use dedicated test profiles and ephemeral databases/ports.

Safe logical guideline:

~~~text
environment=test
database=ephemeral-test-instance
smtp=local-stub
payments=stub-only
network=loopback/private-ci-network
tomcat-base=unique-temp-directory
server-port=0
~~~

This is a logical config outline, not a literal Tomcat config file. Any required test secrets must come via secret management/CI variables, never committed to Git.

### 22.3. Protecting Ports and Files

Bind HTTP Connectors to `127.0.0.1` whenever possible. If Docker/Testcontainers requires exposing ports across namespaces, lock down networks and firewalls per topology. Avoid `0.0.0.0` needlessly; exposed test endpoints risk unauthorized access or fixture leaks.

Restrict permissions on temp `docBase`, generated JSP work files, logs, and heap dumps. After tests finish, delete strictly inside fixture-owned `@TempDir` paths—never run recursive deletes on `CATALINA_HOME`, `user.dir`, or unvalidated computed paths.

### 22.4. Never Let Test Failures Leak Secrets

`DEBUG`-level `HttpClient` logs, WireMock recordings, SQL logs, and Tomcat access logs can capture `Authorization` headers, session cookies, or bodies. Retain only needed fields and scrub CI artifacts. When diagnosing failures, use dummy request IDs and response summaries rather than printing raw bearer tokens.

## 23. Risk-Based Layered Test Matrix

To avoid missing bugs surfacing only at the Servlet container boundary, assemble a minimal risk matrix before shipping.

| Scenario | Recommended test tier | Key assertions |
|---|---|---|
| `GET /ping` | `addContext` + HTTP client | 200, body, `Content-Type` |
| URL mapping with `/inventory` | `addContext` or `addWebapp` | Right context path; wrong path returns 404 |
| Servlet annotation auto-discovery | `addWebapp` | `@WebServlet` active |
| Filter ordering | `addWebapp` or real Filter registration | Header/log markers and request path |
| `ServletContextListener` init fails | `addWebapp` | Context not ready; root cause logged |
| `HttpSession` across 2 requests | `addContext` + cookie manager | State preserved |
| Session invalidation | `addContext`/`addWebapp` | Old cookie loses state |
| Multipart file > limit | `addWebapp` or mapping with multipart config | Rejected, temp files cleaned up |
| UTF-8 form input | Real HTTP client | Content decoded cleanly |
| Authentication/authorization | App + real security filter/realm | 401/403 and role-bound access |
| HTTPS and `Secure` cookie | HTTPS Connector + test CA | Handshake/flags match |
| HTTP/2 | HTTP/2-enabled Connector + client | Negotiated protocol is HTTP/2 |
| Async timeout | Real Servlet async | Controlled timeout/error, no hang |
| WebSocket handshake | `addWebapp` + WebSocket module | 101, expected frames/close codes |
| JSP rendering | `addWebapp` + Jasper | JSP compiles/renders without exposing source |
| JNDI `DataSource` | `enableNaming` + Context resource | Lookup and real DB query |
| SQL transaction behavior | Tomcat + test database | Commit/rollback/constraints |
| WAR version mismatch | WAR `addWebapp`/container test | Startup/classloader per package |
| Parallel test runs | Multiple Tomcat instances | Zero port/temp/global state collisions |
| Connector shutdown | Fixture lifecycle test | No lingering listeners or leaked threads |
| Proxy forwarded headers | Proxy + Tomcat with `RemoteIpValve` | Headers trusted only from trusted proxies |
| Production TLS termination | E2E staging | Scheme/redirects/cookies at ingress |
| Cluster failover | Multiple Tomcats + LB | Session continuity, RPO/RTO |

**This matrix is a risk menu to select from, not a mandate that every service tests every technology.** A JSON API without WebSockets or JSP needs neither suite. Prioritize features used in production and past incident patterns.

### 23.1. Separating Smoke Tests and Deep Tests

Fast initial tests:

1. Tomcat start/stop on a random port.
2. `/health` or `/ping` returns 200.
3. Servlet mappings and UTF-8.
4. Primary Filter/authorization cases.
5. Basic session cookie case if stateful.

Heavier subsequent suites: WAR scanning/JSP, DB container migrations, HTTPS/HTTP/2, proxy routing, fault injection, and canary upgrades. Tag tests by profile and split CI triggers so feedback stays fast without leaving production risks uncovered.

## 24. Troubleshooting Common Embedded Tomcat Test Failures

### 24.1. Address Already in Use

Symptom:

~~~text
java.net.BindException: Address already in use
~~~

Check if tests hardcode 8080/8443, whether the Connector was created before `setPort`, whether an earlier process stayed alive, or whether parallel tests share a port. Call `setPort(0)` before `getConnector()`, and read `getLocalPort()` after startup. Never pick a "free port" by opening/closing a `ServerSocket` before handing it to Tomcat.

### 24.2. HTTP Request Gets Connection Refused

The Connector may not be bound (calling `setPort` without `getConnector`), startup threw an exception, the request targeted the wrong port, or it bound another address. Check:

1. Did `tomcat.start()` finish cleanly?
2. Was the Connector created and is `getLocalPort() > 0`?
3. Does the URI use the actual bound host/port instead of configured `0`?
4. Do proxy environment variables redirect the Java HTTP client?
5. Did the test call `stop()` before the request finished?

Never insert 5-second sleeps into every test when the real bug is an uncreated Connector. Timeouts guard against hangs, not missing lifecycle readiness.

### 24.3. Servlet Returns 404 Despite addServlet

Usually caused by missing `addServletMappingDecoded`, mismatched servlet names, or a different context path:

~~~java
Tomcat.addServlet(context, "pingServlet", new PingServlet());
context.addServletMappingDecoded("/ping", "pingServlet");
~~~

If Context is `/inventory`, the URL must be `/inventory/ping`. If relying on `@WebServlet` in an `addContext` test that does not scan, register explicitly in code or switch to `addWebapp` to test real annotations.

### 24.4. `@WebServlet` or `@WebFilter` Ignored

Check whether you used `addContext` (programmatic, lacking `web.xml`/SCI defaults) instead of `addWebapp`; inspect artifact dependencies and annotation scan exclusions. Never work around by invoking the Servlet directly and declaring auto-registration passed.

### 24.5. `NoClassDefFoundError` / `ClassCastException` with Servlets

For example, a class uses `javax.servlet.http.HttpServlet` while Tomcat 10.1 expects `jakarta.servlet.http.HttpServlet`. Inspect the dependency tree and WAR, avoiding mixing Tomcat 9/10 APIs or `javax`-compiled libraries. If namespaces match yet errors persist, check classloader scopes, duplicate API JARs, and dependency convergence.

### 24.6. Context Startup Fails While Tomcat Port Stays Open

A Context can fail due to a `ServletContextListener` exception, `web.xml`, resource/JNDI error, or missing class while the Connector keeps serving another Context. Tests must verify **the target application's Context** and specific endpoints, not just TCP port acceptance.

### 24.7. 500 Due to Missing JNDI Resource

Embedded Tomcat disables naming by default. If code looks up `java:comp/env/jdbc/Inventory` without the fixture calling `enableNaming` and defining `NamingResources`, the failure is expected from test setup. If production uses JNDI, configure real fixture resources instead of mocking away all lookups in critical integration tests.

### 24.8. JSP Test Returns Raw Source Text or 404

Missing Jasper/`tomcat-embed-jasper`, missing default JSP servlet mapping, or wrong webapp layout. Minimal `addContext` does not represent a JSP WAR. Check `addWebapp`, dependencies, WAR resources, and JSP compilation logs. Never open a `.jsp` source file as static text to "test" it.

### 24.9. Session Lost Between Two Requests

Does the HTTP client store/send cookies? Did Context Path change? Is a `Secure` cookie blocked over plain HTTP? Did both requests hit the same Tomcat instance? Was the Context accidentally recreated between calls? Inspect `Set-Cookie` metadata without logging raw `JSESSIONID`. Never claim a replication bug when testing a single embedded server with no LB.

### 24.10. Async Request Never Completes

Check `AsyncContext.complete`, callback exceptions, timeouts, `asyncSupported`, `DispatcherType.ASYNC`, executor shutdown, client timeouts, and response commits. A test hanging forever reveals nothing: capture thread dumps/stack traces on the test JVM, enforce bounded timeouts, and ensure cleanup.

### 24.11. Multipart `getPart` Fails

Check `Content-Type` `multipart/form-data` with boundary, part name, `maxFileSize`/`maxRequestSize`, writable temp directory, and multipart configuration attached to the Servlet registration. `@MultipartConfig` on a class is not automatically processed when registering a Servlet instance via `addContext` without annotation scanning.

### 24.12. Test Fails Only in CI

Common causes:

- Slow CPU/disk pushes startup or requests past tight timeouts.
- Parallel tests collide on filesystem/DB/global properties.
- Docker/Testcontainers daemon unavailable or lacking permissions.
- CI job memory limit too low for concurrent JVMs.
- Locale/timezone/encoding/line endings differ from laptop.
- Different IPv4/IPv6/hostname resolution or proxy env vars.
- Docker port publishing/network policies differ from local runs.

Fix from evidence: preserve startup logs, effective config, target URI (without secrets), JVM/OS/container versions, and test durations; raise timeouts only when normal CI conditions legitimately take longer, never to hide deadlocks.

### 24.13. Test Suite Hangs After Assertions Pass

Tomcat, custom executors, client threads, DB driver housekeepers, or WebSocket sessions can hold non-daemon threads open. Check thread dumps, `stop`/`destroy` lifecycles, `Context.destroy` callbacks, `HttpClient` requests, and scheduled tasks. If a fixture stops Tomcat while app-created threads stay alive, fix application ownership/cleanup.

### 24.14. Tests Pass Yet Production Fails

This is not necessarily a contradiction. Embedded setups may differ from production in `server.xml`, filters, `ResourceLink`s, reverse proxies, WAR packaging, `SSLHostConfig`, JNDI, authentication Realms, database engines, or memory limits. Document **exactly what configurations were tested** and add deployment/E2E tests for the remaining gaps.

## 25. Case Studies on the Value of Embedded Integration Tests

All case studies below are illustrative examples; they do not describe actual historical incidents.

### 25.1. Case A — Servlet Unit Test Passes, Production 404

A team unit-tested `doGet` with a mock `HttpServletRequest` only; in the WAR, `web.xml` mapped `/items/*` while clients called `/api/items`.

**What did the embedded test catch?** Deploying the WAR with `addWebapp` and calling `GET /api/items` returned 404. Only a faithful test surfaced the wrong mapping; using `addContext` and manually registering `/api/items` would have **masked** the WAR bug. The fix corrected `web.xml`/config and kept WAR deployment tests for endpoints.

### 25.2. Case B — Security Filter Skipped on ASYNC Dispatch

An app had an async Servlet while a logging/security Filter mapped only `REQUEST`. Initial entry hit the Filter, yet the async dispatch path bypassed expected handling. Direct method tests never noticed.

**Embedded test:** sent async HTTP requests and verified headers/side effects/authorization across every dispatch. Fixed dispatcher mappings and `asyncSupported` per contract instead of only tweaking the Servlet business method.

### 25.3. Case C — `Secure` Cookie Drops Sessions in Localhost Tests

The app always set `Secure` on `JSESSIONID`. Integration clients called `http://127.0.0.1` and refused to send the cookie over plain HTTP, causing the second request to allocate a new session.

**Right interpretation:** this is proper security behavior, not a session manager defect. Test local state over HTTP only in appropriately configured local test environments, and test `Secure` cookies end-to-end over HTTPS with a test CA. Never strip `Secure` in production just to make an HTTP test pass.

### 25.4. Case D — Endpoint Returns 200 Yet Leaks Threads on Context Stop

The app created a `ScheduledExecutorService` in `ServletContextListener` without shutting it down in `contextDestroyed`. Each JUnit test started/stopped Tomcat, accumulating hundreds of live threads.

**Embedded test:** asserted lifecycle cleanup and checked background thread counts before/after in a dedicated bounded test. Added owner-managed shutdown/`awaitTermination` instead of increasing test runner timeouts. This same bug causes classloader leaks during WAR redeploys.

### 25.5. Case E — H2 Green, PostgreSQL Fails Transactions

Repository tests used H2 while production PostgreSQL relied on JSONB and different unique-constraint/locking semantics. Embedded HTTP tests with H2 passed while DB-backed endpoints failed on PostgreSQL.

**Solution:** keep fast unit/repository tests with fakes/H2 where helpful, and add integration tests with PostgreSQL Testcontainers, real migrations, and HTTP requests. A technology bound under the right JNDI name still does not prove SQL engine compatibility.

### 25.6. Case F — Production WAR Fails on `javax`/`jakarta` Mismatch

An app migrated Tomcat 9→10.1 while one library Filter remained compiled against `javax.servlet.Filter`. A direct test registering a new `jakarta.servlet.*` Servlet passed, yet full `addWebapp` failed startup when scanning the legacy Filter.

**Lesson:** test the real WAR and dependency tree, not just core Servlet classes. Never apply manual shading/package renaming to mask an incompatible dependency without thorough verification.

### 25.7. Case G — HTTP 200 on Tomcat Yet Wrong Redirect Behind Proxy

Localhost HTTP embedded tests showed `/login` redirecting cleanly. Behind Nginx TLS termination, the app generated `http://internal-node:8080` URLs because it lacked trusted scheme/host information.

**Layering:** basic embedded tests do not cover proxies. Add an integration topology with Nginx/`RemoteIpValve` normalizing forwarded headers plus an E2E HTTPS test checking `Location` and cookies. Never trust `X-Forwarded-Proto` directly from the Internet.

### 25.8. Case H — CI Flaky Due to Port 8080 and Test Ordering

Two integration test classes both started Tomcat on 8080 and shared a temporary work directory. Passing individually, parallel runs failed with `BindException` or leaked session state across tests.

**Fix:** `port=0`, isolated `@TempDir`, separate cookie jars, isolated DB schemas/fixtures, and reliable teardown—rather than merely rerunning random failures.

### 25.9. Case I — One Test Passes, Request on WAR Bypasses Authentication Filter

A developer used `addContext` + manual `addServlet` without adding the authentication Filter; `POST /orders` returned 201. In the real WAR, the deployment descriptor mapped a Filter on `/api/*` or Spring Security enforced role constraints.

**Solution:** run at least one `addWebapp` or Spring Boot `RANDOM_PORT` test with the real security chain, asserting anonymous and role-negative rejections; never claim an endpoint is protected merely because the business method works.

### 25.10. Case J — Async Timeout Test Hangs Forever

A Servlet called `startAsync` and offloaded work to a pool, forgetting `complete` inside its `catch` block. The integration HTTP client waited indefinitely.

**Fix:** finite request/async timeouts, `AsyncListener` handling timeout/error events, `finally` cleanup, fault injection into worker tasks, and asserting error responses/metrics. Never bump timeouts from 5s→60s while ignoring the root cause.

## 26. Controlled Hands-On Exercises: From One Servlet to WAR Testing

Exercises belong in a permitted repository or staging machine. Never modify production WARs, never use real user data, and never expose test ports to the Internet.

### 26.1. Lab A — Basic Servlet Over HTTP

**Setup:** Java 17, Maven, JUnit Jupiter 5, Tomcat embed core 10.1, an isolated test directory, and JDK `HttpClient`. Start from the code in section 5.

**Steps:**

1. Create JUnit class `EmbeddedTomcatIT` with `@TempDir`.
2. Call `setBaseDir`, `setPort(0)`, and `getConnector` before `start()`.
3. Create root Context, register Ping Servlet, and map `/ping`.
4. Start Tomcat, capture `actualPort`, and build the localhost URL.
5. Send HTTP GET and assert `status=200`, `body=pong`, and `Content-Type`.
6. Send `GET /not-found` and assert non-200 status, typically 404 per app config.
7. Stop Tomcat in `@AfterEach` and confirm the suite exits cleanly with no lingering processes.

**PASS:** real requests traverse the Connector, test isolates port/workdir and reruns cleanly without collisions. **FAIL:** test mocks `doGet`, hardcodes 8080, skips teardown, or ignores HTTP outcomes.

### 26.2. Lab B — Non-Root Context and URL Mapping

Create Context `/inventory` with Servlet `/ping` and send:

~~~text
GET /inventory/ping  -> expect 200
GET /ping            -> expect 404 if no matching root app exists
~~~

Ensure Context path is never confused with Servlet mapping. Keep this test whenever application context roots differ across local/staging/prod, a common source of post-deploy failures.

### 26.3. Lab C — Cookie Sessions

Register `CounterServlet` from section 9 using `CookieManager`:

1. Client A first request receives `body=1`.
2. Client A second request receives `body=2`.
3. Client B with a separate cookie store receives `body=1` on its first request.
4. Trigger logout/invalidate on a test endpoint and confirm old state disappears.

Throughout the test, never log raw session cookies. When verification is needed, use non-credential markers or assert only presence/attributes of `Set-Cookie`.

### 26.4. Lab D — Filters and Listeners via WAR

Package a small WAR containing:

- `web.xml` or `@WebServlet` mappings per framework.
- A Filter adding a request marker header and checking authentication.
- A `ServletContextListener` creating/closing a dummy resource.
- A `GET /api/ping` endpoint.

Deploy via `addWebapp`, send authenticated and unauthenticated requests, and inspect responses. Stop the Context and verify listener cleanup ran. If using `addContext` with manual registrations, **do not count this as a WAR discovery test**.

### 26.5. Lab E — Request Bodies and Multipart

Send two requests:

- A small valid JSON or multipart payload.
- A payload exceeding limits configured in app/`MultipartConfig`/Connector.

Assert the status contract, bounded response time, temp file cleanup, and absence of sensitive details in error bodies. Never create multi-GiB files just to trigger limits, as that fills CI disks.

### 26.6. Lab F — Real Database with Migrations

Use a PostgreSQL test instance/Testcontainers where supported:

1. Initialize schemas/migrations with the same tool used in production.
2. Wire `DataSource` via Spring config or Tomcat JNDI if production uses JNDI.
3. Send HTTP `POST` to create a test resource.
4. Assert status, response ID, and DB row/constraints.
5. Trigger a duplicate key to verify `409`/4xx or matching error policy.
6. Clean up data and close pool/container after the test.

Never rely on `@Transactional` on the test method as the sole cleanup for server transactions running on separate HTTP threads.

### 26.7. Lab G — Startup Failure

Create a test WAR intentionally missing a resource (in staging), or have a `ServletContextListener` throw a controlled exception. Verify:

- Startup logs capture the root cause.
- Context is never considered ready.
- The test fails clearly rather than passing merely because the Connector port opened.
- Teardown still stops Tomcat and cleans the workdir.

This is vital for catching "Tomcat process alive yet application startup failed".

### 26.8. Lab H — Leak Testing Across Multiple Start/Stop Cycles

Loop the fixture repeatedly with an app owning lifecycle-managed schedulers/executors. Measure thread counts, open connections, and—when needed—classloader retention via profiler/JFR. Stop before exhausting runner RAM or threads. If background thread counts grow without returning near baseline, fix lifecycle owners/callbacks rather than raising CPU timeouts.

### 26.9. Lab I — Deployment Version Compatibility

Build WAR v1 and v2 changing Filter/Servlet mappings or session DTOs (in staging). Deploy sequentially on isolated Tomcat and check:

- Both versions start their Context cleanly on their own.
- v2 does not rely on classes present only on the test classpath.
- If rolling deployments matter, session schemas/cookies remain contract-compatible.
- No classloader/JDBC driver threads remain after undeploy.

If production runs multiple nodes, add separate rolling-upgrade tests behind an LB; one embedded instance cannot test distributed failover by itself.

## 27. Runbook When Integration Tests Fail

### 27.1. First Three Questions

1. **Did the server start?** Check `LifecycleException`, Context state, actual bound port, and startup logs.
2. **Did the request reach the right application?** Check Host, Context path, Servlet mapping, filters, HTTP method, and URI.
3. **Where did the error originate?** Connector/protocol, Servlet/filter, framework, JNDI/DB, external dependency, or test harness?

Never change multiple configurations at once. Record hypotheses and evidence, fixing the exact broken layer.

### 27.2. Request Timeout Checklist

~~~mermaid
flowchart TD
    A[HTTP request timeout] --> B{Tomcat started and port bound?}
    B -->|No| C[Startup cause / Connector / port]
    B -->|Yes| D{Request reached right Context?}
    D -->|No| E[Host/path/mapping/proxy]
    D -->|Yes| F{Threads or downstream waiting?}
    F -->|Yes| G[Thread dump / pool / DB / stub timing]
    F -->|No| H[Async complete / response streaming / client handling]
    G --> I[Reduce dependencies, fix timeouts and cleanup]
    H --> I
~~~

If requests fail only under CI load, inspect runner CPU/memory/PID/quotas while checking for deadlocks or queueing. Never sprinkle `Thread.sleep` into every test to "let Tomcat settle" instead of waiting on startup readiness.

### 27.3. Logs to Preserve

Capture enough context to reproduce:

| Field | Example |
|---|---|
| Test class/method | `EmbeddedTomcatIT.requestGoesThroughRealHttpConnector` |
| Tomcat/JDK version | 10.1.x / Java 17 |
| Mode | `addContext`, `addWebapp`, or Spring Boot `RANDOM_PORT` |
| HTTP target | Loopback host + actual port + context path |
| HTTP outcome | Status, content type, summarized error body |
| Context state | Started / failed |
| Exceptions | Root cause and location, secrets scrubbed |
| Environment | OS, CI runner limits, test profile |
| Resource cleanup | Stop/destroy errors, leftover threads |

Never record session IDs, auth tokens, or database credentials. Error logs may include JNDI URLs, SQL, or environment details; restrict access to report artifacts accordingly.

### 27.4. Retrying and Classifying Flaky Tests

A test that fails once and passes on rerun signals a timing, port, or race bug—never ignore it as noise. Classify by cause:

- **Nondeterministic app state:** shared caches, static counters, DB fixtures.
- **Lifecycle race:** request sent before app/Context ready, async task running past teardown.
- **Environment:** port, network namespace, Docker/CI memory.
- **Time assumptions:** overly tight timeouts/sleeps, clocks/timezones, DST.
- **External dependency:** faulty mock/stub or unstable staging environment.

Fix by adding synchronization, resource isolation, and layer-appropriate observability. Use fixed seeds for randomized test data when reproducing, never fixed session IDs or security tokens in public systems.

### 27.5. Definition of "Fixed"

A fix should only be considered valid when:

1. The failure was reproducible before the fix (or supported by matching evidence).
2. After fixing, tests assert the exact previously broken behavior.
3. Repeated runs in the suite/CI no longer fail under equivalent conditions.
4. Teardown and resource usage introduce no regressions.
5. If tied to production config, matching deployment-level tests were added.

## 28. Common Misconceptions to Avoid

**"Using `@WebServlet` in `addContext` automatically registers the Servlet."** No. `addContext` is programmatic; register mappings explicitly or use `addWebapp` to test deployment discovery.

**"After `setPort(0)`, Tomcat automatically opens a Connector."** Not necessarily; embedded Tomcat APIs create the default Connector only when `getConnector` is called.

**"`Port=0` means the server listens on port 0."** No. The OS picks a free port; read `Connector.getLocalPort` after binding.

**"Getting HTTP 200 proves the Context started completely."** The request might have hit another Context or default handler. Verify the target app's endpoint and startup errors.

**"`MockMvc` is an HTTP integration test with Tomcat."** No. `MockMvc` normally opens no Tomcat HTTP socket.

**"Spring Boot `RANDOM_PORT` always runs Tomcat."** Not if the app switched to Jetty/Undertow or a reactive server.

**"A passing `addContext` ping test proves the production WAR deploys."** No. `web.xml`, fragments, classloading, and `provided` dependencies remain untested.

**"Embedded Tomcat includes all JNDI resources out of the box."** No. Embedded naming is disabled by default and resources must be configured explicitly.

**"Since Java Servlets moved to `jakarta`, `DataSource` must be `jakarta.sql.DataSource`."** No. `javax.sql.DataSource` remains a Java SE API.

**"`@MultipartConfig` always applies when registering a Servlet instance manually."** Not under `addContext` without annotation scanning; attach multipart config explicitly or test with `addWebapp`.

**"JSP is a text file; reading the file proves it renders."** No. Jasper/JSP compilation and Context mapping must actually execute.

**"An `HttpClient` without `CookieManager` automatically preserves `HttpSession`."** Never assume this; configure a cookie handler or pass cookies per test policy.

**"`Secure` cookies failing over localhost HTTP is a Tomcat bug."** No. That is expected security behavior.

**"HTTP/2 server passes because a client GET returned 200."** The client may have fallen back to HTTP/1.1. Assert the negotiated response protocol version.

**"Testing 401 proves every role is protected."** No. Test authenticated-but-forbidden (`403`) and per-resource authorization too.

**"Test `@Transactional` rolls back data created by HTTP requests."** Not when the server handles requests in a separate transaction/thread.

**"Random ports make all parallel tests isolated."** No. Global properties, temp directories, DB fixtures, and static state can still collide.

**"Failsafe ensures failed tests clean up Tomcat automatically."** The plugin manages build phases; it does not replace app fixture teardown.

**"A simple 10-request test is a performance benchmark."** No. Benchmarks need warm-up, load distributions, latency histograms, and controlled resource environments.

**"If CI tests are flaky, just raise the timeout."** Higher timeouts mask slowness yet never fix shared state, races, leaks, or startup errors.

**"Embedded tests replace TLS/proxy/E2E testing."** No. Components outside the JVM need dedicated testing.

**"After `server.stop()`, zero non-daemon threads can remain."** Applications may leave workers/clients unclosed, hanging the test JVM.

## 29. Embedded Tomcat Integration Testing Checklist

### 29.1. Test Scope and Fidelity

- [ ] Explicitly distinguished unit, mock web, embedded HTTP, WAR deployment, and E2E tests.
- [ ] Never labeled mocked Servlet method calls as Tomcat integration tests.
- [ ] Chose `addContext` for programmatic mappings or `addWebapp` for artifact/descriptor verification.
- [ ] Features needing real validation (`web.xml`, filters, SCIs, listeners, JSP, WebSocket) have matching setups.
- [ ] If production uses standalone Tomcat, at least one test deploys the WAR into a compatible container.
- [ ] If using Spring Boot `RANDOM_PORT`, verified the chosen web server is actually Tomcat.
- [ ] Documented out-of-scope boundaries: Nginx/LB, TLS termination, clustering, OS/cgroups.

### 29.2. Versions, Build, and Dependencies

- [ ] Embedded Tomcat modules share aligned compatible versions.
- [ ] Code uses `jakarta.servlet.*` on Tomcat 10.1; no legacy `javax.servlet.*` mixed in.
- [ ] Java/JUnit/Maven/Gradle versions match the real toolchain.
- [ ] `test`, `provided`, and `runtime` scopes on Servlet API and WAR declared accurately.
- [ ] Jasper included if testing JSP; WebSocket module/client included if testing WebSockets.
- [ ] Test runners discover `*Test`/`*IT`; executed test count is never zero.
- [ ] Maven Failsafe bound to `integration-test` and `verify`, and CI invokes `verify`.
- [ ] Final WAR tested as the releasable artifact, not solely via source/test classpaths.

### 29.3. Embedded Lifecycle and Isolation

- [ ] `setBaseDir` uses an isolated temporary directory with proper permissions.
- [ ] `Port=0` set before creating the Connector; `actualPort` retrieved after `start()`.
- [ ] Connector bound to loopback/private network where appropriate.
- [ ] Root/non-root Context URLs constructed accurately.
- [ ] Tests enforce finite connect/request/deadline timeouts.
- [ ] `await()` never called in main test setup to block indefinitely.
- [ ] `@AfterEach`/`finally` invokes `stop`/`destroy` even when assertions fail.
- [ ] Background tasks, client connections, WebSocket sessions, and DB resources cleaned up.
- [ ] Zero unintended sharing of `CookieManager`, static state, file paths, or schemas.
- [ ] Tests mutating `System` properties/JVM-global config isolated from parallel runs.
- [ ] Zero leaked threads/sockets after repeated start/stop cycles.

### 29.4. HTTP Behavior

- [ ] Happy paths assert status, `Content-Type`, and body/schema—not just HTTP 200.
- [ ] Negative tests cover invalid methods/bodies/paths/auth and error contracts.
- [ ] UTF-8, form parameters, query encoding, and path normalization tested.
- [ ] Filter chains and `DispatcherType` `REQUEST`/`ASYNC`/`ERROR` tested where used.
- [ ] `ServletContextListener` `init`/`destroy` execute and clean up.
- [ ] Session cookies preserve state across calls while independent clients keep isolated state.
- [ ] Logout/ID rotation and cookie security flags verified per policy.
- [ ] Multipart file-size/request-size limits and temp-file cleanup verified.
- [ ] Async completion/error/timeouts never leave requests hanging forever.
- [ ] WebSocket handshakes/frames/close and JSP compilation tested if applicable.

### 29.5. Dependencies and Security

- [ ] Database tier matches test goals: fake, H2, or real engine.
- [ ] If production uses Tomcat JNDI, matching tests enable naming and register `NamingResources`.
- [ ] Apps needing DB migrations/constraints run integration tests on a matching DB engine.
- [ ] Data committed by server HTTP threads explicitly cleaned up rather than relying on test `@Transactional`.
- [ ] Stubbed external APIs in tests have zero access to production.
- [ ] Authentication (`401`) and authorization (`403`) verified separately.
- [ ] Zero raw passwords/tokens/`JSESSIONID` in logs or test reports.
- [ ] HTTPS/TLS tests verify certificate trust when TLS is under test.
- [ ] Forwarded headers/`RemoteIpValve` trust only permitted proxy sources.
- [ ] Test Connectors, JMX, and DB ports never exposed publicly.
- [ ] Test data and secrets governed by permissions, retention, and cleanup.

### 29.6. CI, Reproducibility, and Operations

- [ ] CI runners have enough CPU/RAM/disk for expected Tomcat instances/forks.
- [ ] Parallel tests use independent ports/directories/DB namespaces.
- [ ] Startup/teardown logs clearly distinguish Context failures from Connector failures.
- [ ] Finite timeouts used instead of hardcoded sleeps for readiness.
- [ ] Failing cases record dummy request IDs, endpoint/method, server version, root cause, and cleanup evidence.
- [ ] Negative/security/failed-startup tests never skipped just to keep pipelines green.
- [ ] Flaky tests triaged and fixed for races/isolation rather than infinitely retried.
- [ ] CI reports clearly list executed test counts and failing groups.
- [ ] Every Tomcat/framework/JDK or WAR packaging change runs smoke regressions.
- [ ] Single integration test results never substituted for load tests or staging E2E.

## 30. Official References

- [Apache Tomcat 10.1 — Tomcat embedded API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Tomcat.html): `setBaseDir`, `setPort`, `getConnector`, `addContext`, `addWebapp`, `addServlet`, `start`/`stop`/`destroy`, and `enableNaming`.
- [Apache Tomcat 10.1 — Connector API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/connector/Connector.html): `getLocalPort`, `getPort`, `setProperty`, and HTTP Connector lifecycle.
- [Apache Tomcat 10.1 — Context API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/Context.html): web application context, servlet mapping, resources, and lifecycle.
- [Apache Tomcat 10.1 — Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/index.html): webapp layout, deployment, and Servlet container concepts.
- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): HTTP parsing, connections, timeouts, and resource limits.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context lifecycle, `docBase`, web resources, and configuration.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): `WEB-INF/classes`, `WEB-INF/lib`, Common/Webapp classloaders, and dependency conflicts.
- [Apache Tomcat 10.1 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): Resource configuration and Java SE `javax.sql.DataSource`.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): container security, access controls, and production settings.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): request/response, filters, listeners, sessions, multipart, and async processing.
- [Jakarta Servlet 6.0 — API Javadoc](https://jakarta.ee/specifications/servlet/6.0/apidocs/): `HttpServlet`, `HttpSession`, `AsyncContext`, and Servlet registration.
- [Java SE 17 — HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTP client, `CookieHandler`, timeouts, and protocol versions.
- [JUnit 5 User Guide](https://docs.junit.org/5.12.2/user-guide/): JUnit Jupiter, `@Test`, `@BeforeEach`, `@AfterEach`, `@TempDir`, and test lifecycle.
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): `integration-test`/`verify` goals and Maven build lifecycle.
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/index.html): Failsafe vs. Surefire, reporting, and cleanup phases.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `MOCK`/`RANDOM_PORT`, web server tests, and HTTP test clients; note API/package differences across Boot versions.
- [Testcontainers for Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): database testing with PostgreSQL containers, JDBC connectivity, and lifecycle.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): separating test suites and running integration tests in Gradle.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): test cases for authentication, session management, and access control.

Code examples in this lesson illustrate Tomcat 10.1, Jakarta Servlet 6.0, Java 17, JUnit Jupiter 5, and Spring Boot 3.x where specified. Align versions with your **actual dependency tree and artifact**; modules on Spring Boot 4 or Tomcat 11 may have different test packages/APIs. Examples are educational material not compiled/executed inside this documentation itself; never treat doc snippets as proof your project environment passed tests. Before production deployment, add tests covering real config/proxy/TLS/JNDI/database and security matching your target environment.

**Conclusion:** Integration testing with embedded Tomcat executes your application through a **real Servlet container and HTTP Connector** inside JUnit or framework tests, catching mapping, Filter, session, async, encoding, multipart, and lifecycle bugs that mocks alone obscure. Choose `addContext` for small programmatic cases or `addWebapp`/`RANDOM_PORT` for full webapps, allocate random ports and isolated base directories, send real requests, assert contracts, and tear down reliably. Still, embedded tests do not replace WAR deployment, database engines, reverse proxies, production TLS, or cluster failover; a risk-based layered testing strategy stays fast, provides production-faithful evidence, and cuts release incidents.
