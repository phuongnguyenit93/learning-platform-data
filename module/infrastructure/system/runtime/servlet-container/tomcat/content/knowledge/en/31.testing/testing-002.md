# Testing Servlets with Mocks and with Real Tomcat

An `HttpServlet` can pass hundreds of unit tests and still fail when running under Apache Tomcat: wrong servlet mapping, Filter not invoked, `JSESSIONID` missing cookie attributes, UTF-8 parameter decoding errors, premature response commit, `sendError` not triggering an error page as expected, or asynchronous request timeouts differing from simulation. Conversely, running only an end-to-end suite over real HTTP is slow, hard to root-cause, and misses small edge branches.

The solution is layered testing: **mock the Servlet API to test logic quickly under tight control**, then **start a real Tomcat instance to verify behaviors governed by the Servlet container, Connector, networking, and lifecycle**. The two test types complement each other; neither replaces the other completely.

This lesson belongs to the **Testing** chapter of the Apache Tomcat architecture and operations module for Java web applications. Primary examples use **Java 17+, Jakarta Servlet 6.0, Tomcat 10.1, and JUnit Jupiter**. The mocking section uses `spring-test` compatible with Spring Framework 6.x; the live-server section uses `tomcat-embed-core` and JDK `HttpClient`. The material also distinguishes Spring MVC `MockMvc`, Spring Boot `@SpringBootTest`, and WAR testing on standalone Tomcat.

> **Principle:** Mock tests prove **how your code reacts to the data you feed into the mock**. Integration tests on Tomcat prove **how the container actually builds requests, selects mappings, runs filters, manages sessions, serializes HTTP responses, and executes lifecycles**. Whenever behavior belongs to the Connector or Tomcat runtime, include at least one test over real HTTP.

## 1. Why Test at Multiple Layers?

~~~mermaid
flowchart TD
    C["HTTP / Servlet contract specification"] --> U["Unit: pure Java logic and helpers"]
    C --> M["Servlet mock: fake HttpServletRequest/Response"]
    C --> R["Real Tomcat: HTTP via TCP Connector"]
    C --> E["Environment test: proxy + WAR + DB/TLS"]
    U --> F["Fast feedback"]
    M --> F
    R --> I["Container integration evidence"]
    E --> P["Production-like evidence"]
~~~

Each layer answers a distinct question:

| Layer | Runs Real Tomcat? | Best At Verifying |
|---|---|---|
| Pure Java unit test | No | Business rules, validation, formatting |
| Servlet mock test | No | `doGet/doPost`, status, headers, response body, dependency calls |
| Filter/Servlet mocks with chain | No | Filter branches, mocked session/cookie flows |
| Spring MVC `MockMvc` | No | Controller mapping, validation, MVC exception handling |
| Embedded Tomcat HTTP integration | **Yes** | Servlet mapping, dispatch, cookies, sessions, filter order, network, container behavior |
| Standalone Tomcat with WAR | **Yes** | `web.xml`, annotations/initializers, WAR packaging, external `server.xml`/JNDI/TLS |
| End-to-end via proxy | **Yes** | HTTPS, forwarded headers, LB routing, security, public URL behavior |

Start with the cheapest test that proves a requirement, but **escalate to real container tests** for assumptions mocks cannot verify.

## 2. Unavoidable Limitations of Mocks

A mock request is not a socket; a mock response is not a TCP stream. Most test frameworks hold values in memory without opening a port.

| Behavior | Directly Testable via Mocks? | Real Tomcat Needed to Verify |
|---|---|---|
| Input parameters and validation branches | Yes | Add at least one live HTTP smoke test |
| `response.setStatus`, headers, body | Yes | Header serialization and protocol details |
| Whether `Filter.doFilter` continues or halts | Yes, if you wire a chain | Filter mapping and order per deployment |
| Session attributes on a fake object | Yes | `Set-Cookie`, tracking, expiry, and persistence |
| Context path, servlet mapping | Mock knows only what you set | Actual container mapping |
| URL encoding / path normalization | Partial mocking possible | Real Connector parsing and Servlet mapping |
| `sendError` recording status | Yes | Real error-page dispatch and Valves |
| Async dispatch / lifecycle | Some callbacks can be simulated | Real thread/container timeouts and redispatch |
| MIME / default servlet / JSP | Mocks do not boot the container | Tomcat defaults, JSP engine, welcome files |
| TLS / ciphers / HTTP/2 / keep-alive | No | Live Connector or proxy test |
| Max headers/size, slow clients | No | Connector / network / OS test |
| WAR classloader / JNDI / redeploy | No | Real container or WAR deployment |

**Never say "100% mock coverage = Tomcat production ready."** That only measures coverage of the logic exercised under simulated inputs.

## 3. Define the Contract Before Writing Tests

Suppose the application provides:

~~~text
GET /lab/hello?name=Lan

200 OK
Content-Type: text/plain;charset=UTF-8
Cache-Control: no-store

Xin chào, Lan
~~~

When `name` is missing or whitespace-only:

~~~text
GET /lab/hello

400 Bad Request
Content-Type: text/plain;charset=UTF-8

Thiếu tên hợp lệ
~~~

When `name` exceeds 40 Unicode code points, return 400 with a clear message. We use a Servlet with no database dependency for illustration. In real applications, separate business logic from Servlets so it can be unit tested independently.

### 3.1. Contract Test Cases

| ID | Input | Expected |
|---|---|---|
| H01 | `name=Lan` | 200, exact UTF-8 body |
| H02 | Missing `name` | 400, validation message |
| H03 | `name=   ` | 400 |
| H04 | `name=An%20Binh` | 200, preserved space |
| H05 | `name=Đức` UTF-8 encoded | 200, UTF-8 body |
| H06 | 41 code points | 400 |
| H07 | Unimplemented POST method | 405 per `HttpServlet` |
| H08 | Context `/lab` mapped to `/hello` | Matches on real Tomcat |
| H09 | `Cache-Control` response header | Present on real HTTP response |

Separate **content contracts**, **Servlet method semantics**, and **container routing** to pick the right test layer for each.

## 4. Sample Servlet Runnable on Tomcat 10.1

~~~java
package com.example.lab;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public final class GreetingServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        response.setCharacterEncoding("UTF-8");
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");

        String name = request.getParameter("name");

        if (name == null || name.isBlank()) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            response.getWriter().write("Thiếu tên hợp lệ");
            return;
        }

        if (name.codePointCount(0, name.length()) > 40) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            response.getWriter().write("Tên quá dài");
            return;
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.getWriter().write("Xin chào, " + name);
    }
}
~~~

In this example:

- The Servlet overrides only `doGet`. `HttpServlet.service` dispatches by HTTP method; POST is rejected by default.
- `setCharacterEncoding` and `setContentType` are called **before** `getWriter`.
- `name.codePointCount` bounds Unicode code points rather than UTF-16 code units; this does not by itself address Unicode normalization or visual width.
- Output is `text/plain`, not HTML; raw user input must not be dropped unescaped into HTML templates.
- Never log names/PII, tokens, or raw query strings.
- The Servlet holds no mutable state in instance fields, preventing data races across concurrent request threads.

### 4.1. Why Not Test Only by Calling `doGet` Directly?

`doGet` is `protected`; a test in the same package can invoke it directly, yet doing so **bypasses `HttpServlet.service` dispatch**. For Servlet contracts, call `servlet.service(request, response)` to test method routing at the mock layer, and add live HTTP tests for Connector/mapping behavior.

## 5. Test Dependencies and Environment

With Maven, align versions via your project's BOM or dependency management. Common artifacts:

| Artifact | Typical Scope | Purpose |
|---|---|---|
| `jakarta.servlet:jakarta.servlet-api` | `provided` for external WAR | Compile against Servlet 6.0 API |
| `org.junit.jupiter:junit-jupiter` | `test` | Assertions, `@Test`, fixtures |
| `org.springframework:spring-test` | `test` | `MockHttpServletRequest/Response` and utilities |
| `org.mockito:mockito-core` | `test` | Interface stubs and verifications |
| `org.apache.tomcat.embed:tomcat-embed-core` | `test` when running embedded Tomcat | Embedded Tomcat API and Connector |
| `spring-boot-starter-test` | `test` in Boot projects | Curated test stack aligned with Boot version |

For **Tomcat 10.1**, applications use `jakarta.servlet.*`, not Tomcat 9's `javax.servlet.*`. Spring Framework 6.x Servlet mocks target Servlet 6.0; Spring 7.x mocks target Servlet 6.1, so do not mix them arbitrarily with Servlet API 6.0.

Example Maven dependencies **when a BOM supplies versions**:

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <scope>provided</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-core</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

If **no BOM/dependencyManagement is present**, declare exact `version` tags for each artifact. Embedded Tomcat in tests should match the major/minor (and ideally exact patch) version of your target Tomcat. Never mix `javax.servlet-api` and `jakarta.servlet-api` on the same Servlet test classpath.

## 6. Direct Mocking with Spring Servlet Test Utilities

Spring `spring-test` provides stateful mock objects without starting Tomcat.

~~~java
package com.example.lab;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServletMockTest {

    private final GreetingServlet servlet =
        new GreetingServlet();

    @Test
    void returnsGreetingForValidName() throws Exception {
        var request =
            new MockHttpServletRequest("GET", "/hello");
        request.setParameter("name", "Lan");

        var response = new MockHttpServletResponse();

        servlet.service(request, response);

        assertEquals(200, response.getStatus());
        assertEquals("no-store",
            response.getHeader("Cache-Control"));
        assertEquals("UTF-8", response.getCharacterEncoding());
        assertEquals("Xin chào, Lan",
            response.getContentAsString(StandardCharsets.UTF_8));
    }

    @Test
    void rejectsMissingName() throws Exception {
        var request =
            new MockHttpServletRequest("GET", "/hello");
        var response = new MockHttpServletResponse();

        servlet.service(request, response);

        assertEquals(400, response.getStatus());
        assertEquals("Thiếu tên hợp lệ",
            response.getContentAsString(StandardCharsets.UTF_8));
    }
}
~~~

### 6.1. Why Do These Tests Run Fast?

There is no TCP, HTTP parser, ThreadPool, real ServletContext, or WAR deployment. The mock request arrives pre-populated with method, URI, and parameters supplied by the test, and `HttpServlet.service` runs directly.

This excels for branching and validation, yet cannot prove `/lab/hello` is actually mapped to the Servlet in Tomcat.

### 6.2. Note When Servlets Need Lifecycle State

Suppose a Servlet uses `getServletConfig()`, `getInitParameter()`, or `getServletContext()`. Tests must simulate `init` using `MockServletConfig` / `MockServletContext`:

~~~java
var context = new org.springframework.mock.web.MockServletContext();
var config = new org.springframework.mock.web.MockServletConfig(
    context, "greeting");
var servlet = new GreetingServlet();
servlet.init(config);

// service(...) here; finally servlet.destroy() if needed.
~~~

Even so, simulating `init` does not replace real container deployment lifecycles (`load-on-startup`, listeners, annotation scanning, destroy ordering). Those require live Tomcat tests.

## 7. Tests for Boundaries, Unicode, and HTTP Methods

Important branches go well beyond the happy path.

~~~java
@Test
void rejectsBlankName() throws Exception {
    var request = new MockHttpServletRequest("GET", "/hello");
    request.setParameter("name", "   ");
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals(400, response.getStatus());
}

@Test
void acceptsVietnameseUnicode() throws Exception {
    var request = new MockHttpServletRequest("GET", "/hello");
    request.setParameter("name", "Đức");
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals("Xin chào, Đức",
        response.getContentAsString(StandardCharsets.UTF_8));
}

@Test
void rejectsMoreThanFortyCodePoints() throws Exception {
    var request = new MockHttpServletRequest("GET", "/hello");
    request.setParameter("name", "a".repeat(41));
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals(400, response.getStatus());
    assertEquals("Tên quá dài",
        response.getContentAsString(StandardCharsets.UTF_8));
}

@Test
void rejectsPostByDefault() throws Exception {
    var request = new MockHttpServletRequest("POST", "/hello");
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals(405, response.getStatus());
}
~~~

These methods belong inside the `GreetingServletMockTest` class from Section 6, using the `Test`, `assertEquals`, and `StandardCharsets` imports already declared there.

**Warning:** `GET` query percent-decoding and Unicode mapping at the Connector layer are not exercised by these mock tests; `setParameter` injects an already-decoded string. Always include a live HTTP test with URL-encoded input.

## 8. Mockito: Mock Contracts or Verify Interactions?

Spring's mock objects hold request/response state, making status/body assertions straightforward. Mockito fits best when verifying interactions or isolating dependencies such as services and repositories.

Example with `GreetingServlet`:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.Test;

import java.io.PrintWriter;
import java.io.StringWriter;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

class GreetingServletMockitoTest {

    @Test
    void writesGreetingAndStatus() throws Exception {
        HttpServletRequest request = mock(HttpServletRequest.class);
        HttpServletResponse response = mock(HttpServletResponse.class);

        var output = new StringWriter();
        var writer = new PrintWriter(output);

        when(request.getMethod()).thenReturn("GET");
        when(request.getParameter("name")).thenReturn("Lan");
        when(response.getWriter()).thenReturn(writer);

        new GreetingServlet().service(request, response);
        writer.flush();

        verify(response).setStatus(200);
        verify(response).setHeader("Cache-Control", "no-store");
        assertEquals("Xin chào, Lan", output.toString());
    }
}
~~~

### 8.1. When Does Mockito Produce Misleading Tests?

An unstubbed mock returns `null` or default values for unconfigured methods. Tests can take paths **unlike a real Servlet container**. For instance, omitting `getMethod()` prevents `HttpServlet.service` from recognizing GET.

Guidelines:

- Stub the minimum required for the contract under test.
- Prefer asserting **user-visible outputs** over internal setter calls.
- Avoid verifying exact call counts on harmless setters when behavior is unchanged.
- Use Spring stateful mock request/response objects when testing headers, bodies, and statuses.
- Use Mockito for service dependencies and fault injection once business logic is extracted from the Servlet.

## 9. Mock Tests Do Not Automatically Run the Filter Chain

If the application uses authentication, charset, request-ID, logging, or transaction Filters, calling `servlet.service` directly **skips all of them**.

A simple `Filter`:

~~~java
package com.example.lab;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public final class RequiredHeaderFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        var http = (jakarta.servlet.http.HttpServletRequest) request;
        var result = (HttpServletResponse) response;

        if (!"lab".equals(http.getHeader("X-Test-Tenant"))) {
            result.sendError(403);
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

Unit test the Filter in isolation with `MockHttpServletRequest/Response` and a mocked `FilterChain`:

~~~java
@Test
void rejectsRequestWithoutTenantHeader() throws Exception {
    var filter = new RequiredHeaderFilter();
    var request = new MockHttpServletRequest("GET", "/hello");
    var response = new MockHttpServletResponse();
    var chain = org.mockito.Mockito.mock(
        jakarta.servlet.FilterChain.class);

    filter.doFilter(request, response, chain);

    assertEquals(403, response.getStatus());
    org.mockito.Mockito.verifyNoInteractions(chain);
}

@Test
void delegatesWhenHeaderIsValid() throws Exception {
    var filter = new RequiredHeaderFilter();
    var request = new MockHttpServletRequest("GET", "/hello");
    request.addHeader("X-Test-Tenant", "lab");
    var response = new MockHttpServletResponse();
    var chain = org.mockito.Mockito.mock(
        jakarta.servlet.FilterChain.class);

    filter.doFilter(request, response, chain);

    org.mockito.Mockito.verify(chain).doFilter(request, response);
}
~~~

These two snippets illustrate methods inside a test class sharing the Section 6 imports; because the goal is testing the Filter alone, a mocked chain does not prove **the container registered the Filter in the right order**.

## 10. Starting a Real Tomcat Instance in JUnit

Tomcat provides `org.apache.catalina.startup.Tomcat` to embed a minimal server cleanly for integration tests. We will:

1. Create an isolated temp work directory for the test.
2. Bind the Connector to loopback on **port 0** so the OS assigns a free ephemeral port.
3. Create Context `/lab` and register the Servlet.
4. Call `tomcat.start()`.
5. Send real HTTP over `HttpClient` to the actual bound port.
6. Call `stop()` and `destroy()` inside `finally`.

Complete JUnit Jupiter example:

~~~java
package com.example.lab;

import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.catalina.connector.Connector;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class GreetingServletTomcatTest {

    @TempDir
    Path workDir;

    @Test
    void servesHttpThroughRealConnector() throws Exception {
        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(workDir.toString());
        tomcat.setPort(0);               // OS assigns an unused port.

        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        Context context =
            tomcat.addContext("/lab", workDir.toString());

        Tomcat.addServlet(context, "greeting",
            new GreetingServlet());
        context.addServletMappingDecoded("/hello", "greeting");

        try {
            tomcat.start();

            int port = connector.getLocalPort();
            assertTrue(port > 0, "Tomcat must have a bound port");

            URI uri = URI.create(
                "http://127.0.0.1:" + port +
                "/lab/hello?name=Lan");

            HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

            HttpClient client = HttpClient.newHttpClient();
            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8));

            assertEquals(200, response.statusCode());
            assertEquals("Xin chào, Lan", response.body());
            assertEquals("no-store",
                response.headers()
                    .firstValue("Cache-Control").orElse(null));
            assertTrue(
                response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .contains("text/plain"));
        } finally {
            try {
                tomcat.stop();
            } finally {
                tomcat.destroy();
            }
        }
    }
}
~~~

**Difference from mock tests:** The request becomes bytes over TCP, Tomcat's HTTP parser decodes it, the Connector resolves the mapping, `HttpServlet` runs inside the container lifecycle, and the response is serialized as HTTP.

### 10.1. Limitations of `addContext`

`Tomcat.addContext` creates a **programmatic minimal context**. Per the Tomcat API, it does not load default `web.xml`, does not register JSP/default servlets automatically, and does not run `ServletContainerInitializer`/annotation scanning like a full WAR.

Accordingly, this example **registers the Servlet and mapping programmatically**. To test `@WebServlet` scanning, `web.xml`, `ServletContainerInitializer`, JSPs, or WAR packaging, use `addWebapp` or deploy a real WAR to Tomcat.

### 10.2. Why Bind Loopback?

Prevent the test suite from inadvertently opening an HTTP port to the whole LAN. `127.0.0.1` restricts access to the local host, and port 0 avoids collisions during parallel CI builds. However, if tests run across separate containers or network namespaces, loopback differs per namespace—adjust network topology carefully.

## 11. What the Live HTTP Test Actually Proves

The test in Section 10 verifies:

- Tomcat starts successfully.
- The HTTP Connector actually binds an OS-assigned port.
- HTTP request-line, query string, and Servlet mapping work.
- Status, headers, and UTF-8 body traverse the network intact.
- The test needs no pre-installed Tomcat daemon.
- Tomcat stops and destroys cleanly in test lifecycle teardown.

It **does not** yet prove:

- Auto-discovery of `@WebServlet` from a WAR.
- Full Filter chains or error pages from a real deployment.
- TLS, proxies, JNDI, or session persistence.
- HTTP/2, HTTPS cookie flags, or production Connector settings.
- Behavior under load or multi-node failover.

Write dedicated tests for those contracts rather than calling one live GET "full integration coverage."

### 11.1. Test HTTP Error Branches Too

Add while Tomcat is running:

~~~java
URI missingName = URI.create(
    "http://127.0.0.1:" + port + "/lab/hello");

HttpResponse<String> response = client.send(
    HttpRequest.newBuilder(missingName).GET().build(),
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(400, response.statusCode());
assertEquals("Thiếu tên hợp lệ", response.body());
~~~

This snippet sits **inside** the Section 10 fixture using the same `port` and `client`. Avoid booting a fresh Tomcat per assertion when lifecycle sharing preserves isolation.

## 12. Test Real URL Encoding Instead of Fake `setParameter`

Mock tests pass `name="Đức"` directly and skip HTTP query parsing. In a live test:

~~~java
String name = "Đức";

String encoded =
    java.net.URLEncoder.encode(
        name, StandardCharsets.UTF_8);

URI uri = URI.create(
    "http://127.0.0.1:" + port +
    "/lab/hello?name=" + encoded);

var response = client.send(
    HttpRequest.newBuilder(uri).GET().build(),
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(200, response.statusCode());
assertEquals("Xin chào, Đức", response.body());
~~~

This sends percent-encoded Vietnamese diacritics through the Connector before `request.getParameter("name")` reads them.

### 12.1. Additional Cases

- Encoded spaces (`+` in form encoding vs. `%20` in URIs).
- Invalid percent-encoding; verify exact HTTP behavior per Tomcat version.
- Multibyte UTF-8 and emojis.
- Duplicate parameters `name=a&name=b`; define a contract if order matters.
- Distinguishing query parameters from form body parameters.
- POST body and `Content-Type` encoding.
- Oversized headers or illegal characters: test only in staging per Connector policy.

**Never assume every URI path/encoding behaves identically across Tomcat versions or behind reverse proxy rewrites.**

## 13. Registering a Filter in Real Tomcat

To prove `RequiredHeaderFilter` genuinely intercepts requests, register it on the Tomcat Context **before starting**:

~~~java
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

// Uses the same context variable created in the Tomcat fixture.
FilterDef filterDef = new FilterDef();
filterDef.setFilterName("requiredTenant");
filterDef.setFilterClass(RequiredHeaderFilter.class.getName());
filterDef.setFilter(new RequiredHeaderFilter());
context.addFilterDef(filterDef);

FilterMap filterMap = new FilterMap();
filterMap.setFilterName("requiredTenant");
filterMap.addURLPattern("/hello");
context.addFilterMap(filterMap);
~~~

Then issue real HTTP requests:

~~~java
// Missing header -> Filter blocks.
HttpRequest forbidden = HttpRequest.newBuilder(
    URI.create("http://127.0.0.1:" + port +
        "/lab/hello?name=Lan"))
    .GET()
    .build();

assertEquals(403, client.send(forbidden,
    HttpResponse.BodyHandlers.discarding()).statusCode());

// Valid header -> Filter passes request to Servlet.
HttpRequest allowed = HttpRequest.newBuilder(
    URI.create("http://127.0.0.1:" + port +
        "/lab/hello?name=Lan"))
    .header("X-Test-Tenant", "lab")
    .GET()
    .build();

assertEquals(200, client.send(allowed,
    HttpResponse.BodyHandlers.discarding()).statusCode());
~~~

Both snippets **extend** the Section 10 fixture: register the Filter before `tomcat.start()`, and issue requests after startup.

### 13.1. Key Takeaway

A mock Filter test proves the header-checking branch. A live Filter test proves the container applies the Filter mapping to real URLs.

With multiple Filters, also check:

- Filter order and `<filter-mapping>` per deployment.
- URL patterns and `servlet-name` mappings.
- Dispatcher types: `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, `ASYNC`.
- `CharacterEncodingFilter` vs. request-body read ordering.
- Security headers applied by Filters.
- Async support on Servlets/Filters and context propagation.

## 14. Sessions: Fake Objects Differ from Real Session Cookies

In a mock:

~~~java
var request = new MockHttpServletRequest("GET", "/cart");
var session = new org.springframework.mock.web.MockHttpSession();
request.setSession(session);

session.setAttribute("count", 3);
assertEquals(3, session.getAttribute("count"));
~~~

This proves only that the mock object stores an attribute. It does not verify:

- Whether Tomcat emits `Set-Cookie: JSESSIONID=...`.
- Cookie `Path`, `Domain`, `Secure`, `HttpOnly`, or `SameSite`.
- Whether the browser/client sends the cookie back.
- Session timeout, invalidation, or ID rotation.
- `;jsessionid` URL rewriting.
- Session persistence or replication if a node dies.

### 14.1. Lab Servlet for Testing Session Continuity

~~~java
package com.example.lab;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public final class CounterServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        HttpSession session = request.getSession(true);
        Integer current =
            (Integer) session.getAttribute("count");

        int next = (current == null ? 0 : current) + 1;
        session.setAttribute("count", next);

        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().print(next);
    }
}
~~~

Register on the Context before startup:

~~~java
Tomcat.addServlet(context, "counter",
    new CounterServlet());
context.addServletMappingDecoded("/counter", "counter");
~~~

### 14.2. Real HTTP Test with a Cookie Jar

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

CookieManager cookies =
    new CookieManager(null, CookiePolicy.ACCEPT_ALL);

HttpClient sessionClient = HttpClient.newBuilder()
    .cookieHandler(cookies)
    .build();

URI counterUri = URI.create(
    "http://127.0.0.1:" + port + "/lab/counter");

HttpRequest r1 = HttpRequest.newBuilder(counterUri).GET().build();
HttpRequest r2 = HttpRequest.newBuilder(counterUri).GET().build();

var first = sessionClient.send(r1,
    HttpResponse.BodyHandlers.ofString());
var second = sessionClient.send(r2,
    HttpResponse.BodyHandlers.ofString());

assertEquals("1", first.body());
assertEquals("2", second.body());
~~~

These are two real HTTP requests over the Connector sharing a `CookieManager` so the client replays the cookie. Also test invalidation and timeout where required; never simulate production session timeouts with arbitrary long `Thread.sleep` calls.

### 14.3. Why Never Print `JSESSIONID` to Logs?

A session ID is a live access credential. When checking live cookies, assert that `Set-Cookie` exists with the right flags, **never writing the raw cookie value** to stdout, CI logs, or tickets.

## 15. `sendError`, `setStatus`, and Error-Page Dispatch

Mock responses usually record only status/error messages or redirect/forward targets. They **do not automatically apply** Tomcat's `<error-page>` mappings.

Example:

~~~java
response.sendError(403);
~~~

In a mock test you assert `response.getStatus() == 403`. When a WAR configures `<error-page>`, Tomcat may dispatch to an error handler, generate HTML/JSON, or trigger separate security rules.

### 15.1. Which Tests Require Real Tomcat?

- Status-code and exception-based `<error-page>` mappings.
- `DispatcherType.ERROR` and Filters applied during error dispatch.
- Default container content emitted for `sendError`.
- Throwing an exception after the response is already committed.
- Unhandled Servlet exceptions and lifecycle callbacks.
- `sendRedirect` with real Context, Host, and path resolution.
- Custom error-handling Valves.

Never assert the exact default Tomcat error-page HTML text, which varies across versions and locales; assert status codes and application-owned contracts.

## 16. Forward/Include: Mocks Do Not Replicate Full Container Dispatch

For `RequestDispatcher.forward` or `include`, framework mocks often merely record the target URL without performing a real container dispatch.

If business behavior relies on:

- `jakarta.servlet.forward.request_uri` and related forward attributes;
- Forwarding from a JSP to a Servlet;
- Filters mapped to `DispatcherType.FORWARD`;
- Error dispatches after exceptions;
- Filter/Servlet ordering on nested requests;

then test against real Tomcat with an accurate deployment.

### 16.1. What Should Forward Tests Assert?

- Final HTTP status and response body.
- Expected dispatcher request attributes.
- URI and context path observed by the target Servlet.
- Security/filter policies cannot be bypassed during a forward.
- No redirect loops or duplicated headers.
- Target Servlet runs the right number of times without deadlocks or infinite forward loops.

You can mock individual handlers to unit test target logic, but never claim that covers Servlet dispatcher behavior.

## 17. Async Servlets and Lifecycle: Never Just Stub `isAsyncStarted`

Servlet 6.0 supports `AsyncContext`. Endpoints can call `request.startAsync()`, schedule non-blocking work, and call `complete()` or `dispatch()`.

With mocks:

- You can set async flags or fake callbacks.
- You can verify `startAsync` and `complete` calls.
- You cannot reproduce real container thread scheduling, timeout handling, or redispatch.

On real Tomcat, test:

1. `asyncSupported=true` on relevant Servlets and Filters.
2. Async request starts and delivers the right response upon completion.
3. No double `complete()` or writing after commit.
4. Timeouts fire `AsyncListener.onTimeout` cleanly.
5. Client disconnects/cancellations do not leave background tasks running forever.
6. Context stop/redeploy cleans up async tasks and executors.
7. Races between timeout, write, and `complete()` are handled safely.

Use `CountDownLatch`/`CompletableFuture` and bounded timeouts in integration tests instead of fixed sleeps or unbounded waits.

## 18. Crucial Distinction: Programmatic Embedded Tests vs. Full WAR Tests

| Tomcat Setup | Characteristics | What It Can Verify |
|---|---|---|
| `Tomcat.addContext` | Minimal programmatic setup | Servlets/Filters manually registered by test |
| `Tomcat.addWebapp` | Loads webapp from dir/WAR | `WEB-INF/web.xml`, fragments, SCI, annotations per setup |
| Standalone Tomcat deploying WAR | Full container startup & config | `server.xml`, shared libraries, JNDI/Realm/Valve/Connector |
| Boot `@SpringBootTest(MOCK)` | Mock Spring MVC context | Controller/validation/filter integration at mock layer |
| Boot `@SpringBootTest(RANDOM_PORT)` | Real embedded server | HTTP/Tomcat behavior per Boot runtime |
| HTTP tests via staging LB | Full deployed topology | TLS, headers, proxies, cookies, routing, networking |

`addContext` does not run `@WebServlet` annotation discovery. With `addWebapp`, prepare a **valid webapp structure** and check default `web.xml`, metadata scanning, classloaders, and dependency packaging explicitly.

## 19. Spring MVC `MockMvc` Is Not a Pure `HttpServlet` Test Tool

Spring MVC `MockMvc` executes `DispatcherServlet` and the Spring MVC pipeline against mock requests and responses. It excels at testing:

- `@RequestMapping`, `@GetMapping`, `@PostMapping`;
- Binding, validation, converters, and exception handlers;
- Spring MVC interceptors;
- Servlet Filters attached explicitly to the mock MVC setup;
- MVC endpoint status, body, and headers.

It **does not open a TCP listener or start Tomcat**. Nor does it automatically test raw `HttpServlet`s registered outside `DispatcherServlet`.

### 19.1. `@WebMvcTest` Example for Spring MVC Only

Suppose we have a controller separate from `GreetingServlet`:

~~~java
package com.example.mvc;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class HelloController {

    @GetMapping(value = "/hello",
            produces = MediaType.TEXT_PLAIN_VALUE)
    public String hello(@RequestParam String name) {
        return "Xin chào, " + name;
    }
}
~~~

Test:

~~~java
package com.example.mvc;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(HelloController.class)
class HelloControllerMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void respondsUsingMvcPipeline() throws Exception {
        mvc.perform(get("/hello").param("name", "Lan"))
            .andExpect(status().isOk())
            .andExpect(content().string("Xin chào, Lan"));
    }
}
~~~

This example uses Spring Boot 3.x test packages; Boot 4.x may relocate test auto-configuration modules. This is an **MVC controller test**, not the `GreetingServletMockTest` from Section 6.

### 19.2. What Does `MockMvc` Still Miss?

It does not check HTTP Connector parsing, socket backlogs, TLS, native error-page rendering, or full Tomcat container behavior. Per Spring documentation, forwards and redirects are merely recorded on the mock response, and JSPs are not rendered by a real Servlet container.

## 20. Spring Boot `RANDOM_PORT` Starts a Real Web Server

In a Spring Boot Servlet-stack project with embedded Tomcat, `@SpringBootTest(webEnvironment = RANDOM_PORT)` boots a **real embedded web server**, unlike `MOCK`.

Boot 3.5 example assuming the app exposes `/hello`:

~~~java
package com.example.boot;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HelloRunningServerTest {

    @LocalServerPort
    int port;

    @Test
    void servesRequestOverTcp() throws Exception {
        var client = HttpClient.newHttpClient();

        var request = HttpRequest.newBuilder(
            URI.create(
                "http://127.0.0.1:" + port + "/hello?name=Lan"))
            .GET().build();

        var result = client.send(request,
            HttpResponse.BodyHandlers.ofString());

        assertEquals(200, result.statusCode());
        assertEquals("Xin chào, Lan", result.body());
    }
}
~~~

This test applies when `/hello` is an endpoint of the Boot app. It will not automatically test a raw `@WebServlet` unless that Servlet is registered with the embedded container.

### 20.1. Distinguishing `WebEnvironment` Modes

| `WebEnvironment` | Starts Embedded HTTP Server? | Purpose |
|---|---|---|
| `MOCK` | No | Spring web context + mock request handling |
| `RANDOM_PORT` | **Yes** | Real HTTP over a random ephemeral port |
| `DEFINED_PORT` | **Yes** | Uses fixed port; prone to CI port collisions |
| `NONE` | No | Non-web application context |

### 20.2. Transaction Pitfall in Live HTTP Tests

Putting `@Transactional` on a Boot test method rolls back transactions on the **test thread**, not transactions committed inside the **server thread** handling live HTTP requests. Test data can leak into the database. Use explicit cleanup, isolated test data, or Testcontainers/database fixture reset strategies.

## 21. When to Test the WAR on Standalone Tomcat

Embedded Tomcat tests miss differences in **external Tomcat runtimes**. Test the real WAR whenever production uses:

- `$CATALINA_BASE/conf/server.xml` and custom Connectors;
- `context.xml` and custom Context/Host/Engine/Valves;
- JNDI DataSources, Realms, and container-managed authentication;
- JSP/Jasper and static/default servlet configs;
- Shared libraries and classloader delegation order;
- WAR packaging, web fragments, `web.xml`, annotations, and `ServletContainerInitializer`s;
- External session persistence, reloads, and redeploys;
- Proxy/TLS/`RemoteIpValve` setups;
- Real OS user, filesystem, and JVM/container limits.

### 21.1. A WAR Smoke Test Workflow

1. Provision an isolated **Tomcat 10.1 test instance** separate from production.
2. Deploy the built WAR under its expected Context, e.g. `/shop`.
3. Wait for real readiness PASS, not merely a live PID.
4. Send valid and invalid HTTP GET/POST requests from a test client.
5. Verify Filter/mapping behavior, status, headers, and Unicode.
6. Verify cookies, session invalidation, and timeouts.
7. Verify JNDI and Realms if used.
8. Verify error-page mapping and dispatch.
9. Test restart/redeploy if part of operational requirements.
10. Inspect sanitized logs, tear down Tomcat, and clean up test data.

### 21.2. Never Verify Deployment with a Single Root Request

Getting HTTP 200 on `/` may come from the ROOT webapp or a default welcome page rather than proving `/shop/api/orders` is served by the new WAR. Request a URL including the Context path and a safe application/version marker.

## 22. Health Checks, Readiness, and Lifecycle Events

A Servlet can pass direct `service` calls yet fail during Tomcat startup due to:

- Duplicate `@WebServlet`/`web.xml` mappings;
- Filter or listener initialization failures;
- Missing Servlet init parameters;
- Missing dependencies in the WAR classloader;
- Missing JNDI resources;
- `ServletContainerInitializer` exceptions;
- Load balancer sending traffic before the app Context is ready.

### 22.1. What Startup Tests Should Assert

- Tomcat server and Context start cleanly with zero fatal errors.
- Expected Context path, servlet mappings, and servlet initialization succeed.
- Servlet/Filter/Listener lifecycles operate cleanly.
- Required JNDI/config dependencies are present or fail fast per contract.
- Readiness passes only when the app can actually serve requests.
- Startup failures fail CI loudly instead of hiding inside logs.

### 22.2. Testing Stop and Redeploy

A thorough suite also verifies:

- `Servlet.destroy()` and `Filter.destroy()` run on stop.
- App-created threads and executors shut down cleanly.
- App-owned JDBC pools close.
- Old Context stops serving requests.
- No stale sessions or leaked classloader references remain after redeploy.
- Restarting serves requests cleanly with expected state policy.

Mock lifecycles only test calls you invoke manually; real Tomcat deploy/undeploy tests verify **container-driven lifecycle coordination**.

## 23. Testing Session Cookies and Session Security

With live HTTP tests, verify:

| Scenario | Expected |
|---|---|
| First session-creating request | Emits session cookie if cookie tracking is used |
| Subsequent request with same cookie | Preserves session continuity |
| Cookie `Path` | Matches Context / public URL |
| `Secure` | Present when HTTPS policy requires |
| `HttpOnly` | Matches cookie policy |
| `SameSite` | Fits app / SSO flows |
| Login | Rotates session ID against fixation |
| Logout | Session invalidated and unusable |
| Timeout | Old session expires per policy |
| Forged / wrong cookie | Grants no access |
| URL rewriting | Does not leak `jsessionid` when cookie-only is required |

### 23.1. `HttpClient` Limitations

JDK `HttpClient` verifies headers and cookies when configured with a `CookieHandler`, yet **does not enforce full browser rules** such as `SameSite` or mixed content. To prove cross-site OAuth/OIDC flows or real browser cookie enforcement, add browser automation in an appropriate environment.

### 23.2. Never Log Real Cookies

Failed tests must never dump raw `Set-Cookie`/`Cookie` values into CI logs. Assert cookie flags, names, and presence; use non-sensitive synthetic markers if correlation is needed.

## 24. HTTP Security Tests Requiring Real Tomcat and/or a Proxy

Certain HTTP security properties cannot be tested via `MockHttpServletRequest`:

- TLS versions, certificate chains, SNI, and ALPN.
- HTTP/2 negotiation and protocol fallback.
- Header parsing, malformed request lines, and request-smuggling defenses.
- Request body/header size caps and slow-client timeouts.
- Proxy forwarded headers and `Host` validation.
- Client IP derivation with trusted proxies.
- HSTS, CORS, and cookies over HTTPS.
- App/Realm/container HTTP method restrictions.
- Redirect URLs and caching under the public Context path.

**Never send malformed, slow-client, or high-volume traffic to production or third-party systems.** Run parser, rate-limit, and resilience tests only in authorized isolated environments with explicit stop conditions.

### 24.1. Authentication and Authorization

Test both "successful login" and "missing credentials, expired tokens, insufficient roles, CSRF failures, and invalidated sessions." Mocking a Filter to return 403 tests the logic branch, but real Tomcat + Spring Security/Realm tests are required to verify real filter ordering and mappings.

## 25. Concurrency: One Servlet Instance Serves Multiple Threads

Tomcat normally uses a single Servlet instance concurrently across many request threads. Sequential mock unit tests miss race conditions.

Anti-pattern example:

~~~java
// ANTI-PATTERN - never store per-request state in mutable instance fields.
public final class BrokenServlet extends HttpServlet {
    private String currentName;

    @Override
    protected void doGet(
            HttpServletRequest req,
            HttpServletResponse resp
    ) throws IOException {
        currentName = req.getParameter("name");
        resp.getWriter().write(currentName);
    }
}
~~~

Requests A and B can interleave:

~~~text
A: currentName = "Lan"
B: currentName = "Binh"
A: write(currentName) -> "Binh" (wrong user's data)
~~~

### 25.1. The Fix

Keep per-request state in local variables, never shared fields:

~~~java
String name = req.getParameter("name");
resp.getWriter().write(name);
~~~

### 25.2. How to Test Concurrency

- Send concurrent HTTP requests into a live Tomcat test.
- Use synchronization primitives in lab tests to trigger deterministic interleavings.
- Assert every response matches its own request.
- Enforce deadlines to prevent hangs on deadlocks.
- Measure p99 and error rates, without treating a single clean stress run as proof of race-freedom.

For tricky concurrency logic, write focused unit tests on state/locking contracts rather than hoping load tests catch races by accident.

## 26. File Uploads, Multipart, and Request Sizes

`MockMultipartHttpServletRequest` or multipart mocks test business validation, yet do not verify:

- Tomcat multipart parsing and `MultipartConfigElement`.
- Temp directory disk permissions.
- Connector/body size caps and proxy limits.
- Aborted or incomplete file uploads.
- `maxSwallowSize`, keep-alive, and body-read behavior.
- Temp file cleanup races after requests or Context stops.

Live tests should upload bounded valid files, assert status/body, verify temp cleanup, and verify oversized uploads are rejected. If a proxy has a lower cap than Tomcat, test **both paths** (direct and proxied) to confirm which layer returns 413.

## 27. JNDI, JDBC, and Resource Lifecycles

In a mock Servlet test:

~~~java
when(request.getAttribute("tenant")).thenReturn("lab");
~~~

is fine for testing tenant business branches. Yet if the app looks up `java:comp/env/jdbc/OrdersDB`, mocking `DataSource` with Mockito never proves Tomcat's Context `Resource`/`ResourceLink` exists.

Container tests must verify:

- JNDI naming is enabled in the test container if needed.
- Resource scope is accurate (Context vs. `GlobalNamingResources`).
- `ResourceLink` points to the right global resource.
- Connection pool borrows and closes cleanly without leaks.
- The app does not inadvertently close a shared global pool.
- Init/destroy ordering of Resources and Context.
- Isolated test DBs with fake data and rollback/cleanup.

**Embedded `Tomcat.addContext` does not enable JNDI naming by default.** Per the Tomcat API, enable naming explicitly when testing JNDI. When production-grade JNDI parity matters, external/container integration tests are more trustworthy than mocks or minimal embedded contexts.

## 28. Fixture Organization and Test Suite Isolation

Live Tomcat tests that pass locally yet flake in CI usually suffer from **shared test fixtures**, not Servlet bugs.

### 28.1. Resources to Isolate

| Resource | Strategy |
|---|---|
| Port | `setPort(0)` and read bound port after startup |
| Host binding | `127.0.0.1` when client shares network namespace |
| Work directory | Fresh `@TempDir` per test |
| Static web root | Isolated test directory; never production webapps |
| Sessions / cookies | Dedicated `CookieManager` or cookie jar |
| Datastore | Isolated test DB/schema/tenant namespace with cleanup |
| Thread pools / jobs | Shutdown and `awaitTermination` in teardown |
| JVM system properties | Restore prior values after the test |
| Spring context | Cache sensibly and reset mutable state as needed |
| Test accounts / credentials | Synthetic data and secret injection |
| Access / error logs | Save redacted artifacts without session secrets |

### 28.2. Never Hardcode Fixed Ports in Default Unit/Integration Suites

If two CI jobs on the same agent bind 8080, tests can:

- Fail with `Address already in use`;
- Accidentally talk to the sibling job's server;
- Pass falsely against a stale leftover process.

Use port 0 for embedded Tomcat. For provisioned external staging servers, use environment-managed ports and verify the target instance/version before testing.

### 28.3. Guarantee Teardown Even When Assertions Fail

Always put cleanup in `finally` or JUnit `@AfterEach`/`@AfterAll`. Leaving Tomcat running causes:

- Open sockets lingering;
- Non-daemon executor threads keeping the JVM alive;
- Undeleted temp directories;
- Interference with classloader/redeploy tests;
- CI timeouts long after tests finish asserting.

Especially when testing lifecycle errors, `stop()` itself may throw; guard teardown so the original failure is preserved while cleanup errors are also reported.

## 29. Timeouts and Flakiness in Live HTTP Tests

An `HttpClient.send` call without timeouts can stall CI indefinitely if a server hangs. Set bounded HTTP timeouts:

~~~java
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();
~~~

These numbers are **lab examples**, not production SLOs.

### 29.1. Avoid `Thread.sleep` as a Readiness Mechanism

Avoid:

~~~java
tomcat.start();
Thread.sleep(2000); // Hoping the server is ready after 2 seconds
~~~

When your test starts Tomcat directly via `start()`, rely on lifecycle completion and the bound port. For external containers, use bounded polling against a readiness URL, distinguishing connection refused, startup errors, and unhealthy responses.

### 29.2. Characteristics of a Deterministic Test

- Explicit preconditions and no cross-test data dependencies.
- No reliance on implicit test execution order.
- Bounded timeouts everywhere.
- Sanitized failure messages reporting node, port, Context, and status.
- Reliable cleanup on failure.
- Parallel/repeated CI runs share no mutable state or ports.
- No uncontrolled external Internet or real-user dependencies.

Never "fix" flaky tests by multiplying every timeout by 10x without finding the root cause: races, fixture leaks, readiness timing, GC pauses, or shared resources.

## 30. Test Matrix: Prefer Mock or Real Tomcat?

| Requirement | Mock / Unit | Embedded Tomcat HTTP | External WAR / Proxy |
|---|---|---|---|
| `name` validation (missing/blank/too long) | **Primary** | Smoke | Optional |
| HTTP status, body, UTF-8 | **Primary** | **At least smoke required** | When public path rewrites |
| `HttpServlet.service` GET/POST dispatch | Yes | Smoke | Optional |
| `@WebServlet`, `web.xml` mappings | No | Full webapp mode | **Primary for WAR deploys** |
| Filter logic | **Primary** | Mapping and order | Yes for container filter rules |
| `sendError` and error pages | Status branch | Error dispatch | Yes with custom host Valves |
| Session attributes | Logic | Cookie continuity | Persistence / clustering |
| Session `Secure`/`SameSite` | Config check | HTTPS setup | **Public origin** |
| JSP / default servlet | No | With `addWebapp`/Jasper | **Primary** |
| Async timeouts | Callback logic | **Primary** | Under load/concurrency |
| Connector timeouts/limits | No | Yes | **Primary for custom `server.xml`** |
| JNDI / Realm | Mock dependency | If naming configured | **Primary for external resources** |
| TLS / HTTP/2 / SNI | No | If embedded TLS | **Primary for proxy/external TLS** |
| Proxy forwarded headers | Header branch | If proxy fixture exists | **Primary** |
| Load / concurrency | Targeted race logic | Controlled stress | Staging performance |
| Redeploy / classloader cleanup | No | Custom lifecycle | **Primary** |

Layering preserves fast feedback without overlooking container-owned behavior.

## 31. Lab 1 — Start with Mocks

**Goal:** Rapidly build unit/mock coverage for `GreetingServlet`.

### Preparation

- Java 17+.
- Jakarta Servlet 6.0 API.
- JUnit Jupiter, compatible `spring-test`, and Maven/Gradle with managed versions.
- `GreetingServlet` source from Section 4.

### Steps

1. Write `GreetingServletMockTest` using `MockHttpServletRequest/Response`.
2. Add valid, missing, blank, Unicode, and >40 code-point cases.
3. Assert status, UTF-8 body, `Content-Type`, and `Cache-Control`.
4. Add `GreetingServletMockitoTest` to compare mocking styles.
5. Run the local test suite using your project build tool.
6. Record business-branch coverage without claiming "Tomcat integration verified."

### PASS Criteria

- Happy path returns right status and body.
- Error cases return expected statuses.
- Zero reliance on network, DB, or local ports.
- Zero flaky sleeps.
- No over-stubbing causing false passes.

### Self-Check Questions

- If you delete the Servlet registration from the WAR, do mock tests still pass?
- If you change `web.xml` mapping from `/hello` to `/greeting`, do mock tests catch it?
- If Tomcat mis-decodes UTF-8 query parameters, do mock `setParameter` tests catch it?

The answer: **mocks can still pass**, because all three issues live in deployment and Connector layers.

## 32. Lab 2 — Run Live Tomcat on an Ephemeral Port

**Goal:** Send real HTTP to `GreetingServlet` without a pre-installed Tomcat daemon.

### Steps

1. Use the `GreetingServletTomcatTest` JUnit fixture from Section 10.
2. Initialize `Tomcat`, `@TempDir`, `setPort(0)`, and loopback bind.
3. Create Context `/lab` and register the Servlet and mapping programmatically.
4. Call `tomcat.start()` and read `connector.getLocalPort()`.
5. Send valid and missing-name HTTP GET requests.
6. Add a Unicode query test using `URLEncoder`.
7. Ensure `stop/destroy` run in `finally`.
8. Run the suite twice and alongside parallel CI builds.

### Expected Results

| Request | Expected |
|---|---|
| `GET /lab/hello?name=Lan` | 200, `Xin chào, Lan` |
| `GET /lab/hello` | 400, `Thiếu tên hợp lệ` |
| `GET /lab/hello?name=%C4%90%E1%BB%A9c` | 200, `Xin chào, Đức` |
| `POST /lab/hello` | 405 per contract |
| `GET /wrong/hello` | Not mapped to `/lab/hello`; expect 404 |

Use the **actual bound port**, never port 0 in the URL.

### Filter Extension

Register `RequiredHeaderFilter` before startup as in Section 13. Send one request without the header (403) and one with the valid header (200) to prove container Filter mapping works.

## 33. Lab 3 — Cookies, Sessions, and Logout

**Goal:** Distinguish mock `HttpSession` from Tomcat-managed session cookies.

### Steps

1. Register `CounterServlet` at `/lab/counter`.
2. Create an `HttpClient` with its own `CookieManager`.
3. Send two requests; assert bodies `1` and `2`.
4. Create a second client **without a cookie jar**; it receives a fresh session starting at `1`.
5. Add a test-only logout Servlet calling `session.invalidate()`; assert the old cookie/session is no longer accepted per contract.
6. Inspect `Set-Cookie` metadata without printing raw tokens.
7. If using HTTPS, verify the `Secure` flag over the HTTPS scheme.

### Pitfalls

- Mocking `setSession` does not prove `Set-Cookie` emission.
- Java `HttpClient` does not enforce full browser `SameSite` rules.
- Session IDs are credentials; never log them.
- Behind an LB without stickiness or replication, requests can hit another node; single-node labs do not test clustering.

## 34. Lab 4 — Deploy a Full WAR to Standalone Tomcat

**Goal:** Verify container-managed features omitted by programmatic `addContext`.

### Preparation

- A dedicated Tomcat 10.1 lab instance.
- WAR with `WEB-INF/web.xml` or annotations/SCIs to test.
- Context path such as `/shop`.
- Synthetic test accounts/data and authorized deploy/restart access.

### Steps

1. Build the WAR via project CI; inspect contents and dependency scopes.
2. Deploy to the test Tomcat via the managed procedure.
3. Verify Context startup and servlet mappings.
4. Request `/shop/hello`, not just host root `/`.
5. Test Filter/Listener init, error pages, and security.
6. If using JNDI, test lookup and DB pool borrows.
7. Test Servlet session timeout and cookie policies.
8. Restart/redeploy in the lab and check cleanup.
9. Record outcomes and sanitized log paths.
10. Tear down Tomcat and purge test data per retention.

### Why Not `addContext` Alone?

`addContext` skips annotations, SCIs, default `web.xml`, and JSP behavior of a real WAR. Use `addWebapp` or standalone WAR deployment to verify descriptors and container defaults.

## 35. Integrating into CI/CD and Classifying Suites

A sensible pipeline:

~~~mermaid
flowchart TD
    P["Pull request"] --> U["Java unit tests"]
    U --> M["Servlet mocks / MockMvc"]
    M --> T["Embedded Tomcat HTTP integration"]
    T --> A["Build WAR/JAR artifact"]
    A --> W["WAR deploy test on compatible Tomcat"]
    W --> S["Security/proxy/session smoke"]
    S --> R["Release candidate"]
~~~

### 35.1. Test Placement

| Group | Recommended Cadence | Reason |
|---|---|---|
| Unit + mock | Every push / PR | Fast and deterministic |
| Embedded Tomcat integration | PR / CI | Exercises Servlet container |
| WAR / external Tomcat | Release candidates, when relevant | Packaging and container fidelity |
| HTTPS / proxy / session E2E | Staging CI / release gates | Public topology fidelity |
| Performance / soak / redeploy leaks | Scheduled / targeted | Resource intensive |
| Fault injection | Approved staging | Potentially disruptive if misapplied |

### 35.2. Managing the Maven Lifecycle Properly

Typically:

~~~bash
# Unit + test phase:
mvn test

# Includes integration-test/verify if configured with
# Maven Failsafe or equivalent plugin:
mvn verify
~~~

Do not assume `*IT` classes run under `mvn test` unless configured. In Maven, Surefire runs unit tests while Failsafe handles `integration-test` and `verify`. Gradle likewise requires dedicated test suites or source sets when separated.

### 35.3. Never Skip Tests on Startup Failure

If Tomcat fails to bind a port or start its Context, fail the build loudly. Never catch exceptions in `@BeforeAll` and stub a fallback response that masks a broken container.

## 36. Troubleshooting: Passes in Mocks, Fails on Real Tomcat

| Symptom | First Suspect | Evidence |
|---|---|---|
| Mock 200, Tomcat 404 | Unmapped Servlet or wrong Context path | Context/servlet mappings, WAR `web.xml` |
| Mock 200, Tomcat 405 | Wrong HTTP method mapping | Allowed methods and `doGet`/`doPost` |
| Mock UTF-8 passes, HTTP body garbled | Query/body decode or response charset | Raw URL encoding, `Content-Type`, connector |
| Mock skips Filter, HTTP returns 403 | Container enforces security Filter | Filter mapping and order |
| Mock 403, HTTP allows access | Filter misregistered | Live filter chain and dispatcher types |
| Mock `sendError` status right, HTTP body differs | Error-page dispatch / Valve | Tomcat error-page settings |
| Mock session counts right, HTTP resets | Missing cookie, `Path`/`Secure`, or LB | Cookie jar/browser, scheme |
| Live Tomcat passes, WAR deploy fails | `addContext` skipped annotations/SCIs/JNDI | Full WAR deployment logs |
| Live HTTP test flakes with timeouts | Port collision, readiness, or thread leak | Bound port, process/thread dump |
| CI fails only in parallel runs | Shared static state, DB, or port | Per-test isolation |
| JVM hangs after assertions pass | Tomcat/executor never stopped | Thread dump, teardown code |
| Proxy HTTPS redirects broken | Forwarded headers / trust boundary | Proxy config + `RemoteIpValve` |
| JNDI lookup fails | Minimal embedded naming disabled | Context naming / `Resource` |
| Startup reports missing class | `javax`/`jakarta` mismatch, WAR scope | JDK/Tomcat/Servlet API classpath |
| Passes only on developer laptop | Locale, timezone, charset, path, defaults | Explicit UTF-8, timezone, fake data, pinned versions |

### 36.1. Ordered Investigation

1. Read the assertion failure: status, body, or timeout?
2. Confirm the request hit the right process, port, and Context.
3. Inspect Tomcat startup, Context, Filter, and Servlet registrations.
4. Check protocol details: method, URL encoding, cookies, headers.
5. Check container-level exception/error handling.
6. Check thread, port, database, and test-state isolation.
7. Fix the root cause at the right layer and add a regression test.

Never modify a mock to imitate a broken container if the real fault lies in deployment configuration or Java API compatibility.

## 37. Checklist Before Approving the Test Suite

### Mock / Unit Tier

- [ ] Business rules separated for pure unit testing without Servlet API where practical.
- [ ] Mocks cover valid, invalid, boundary, and Unicode inputs.
- [ ] Assertions check status, headers, and body rather than only method call verification.
- [ ] `MockHttpServletRequest` is never treated as a real HTTP parser.
- [ ] Filter logic and mock chains have dedicated tests.
- [ ] Mockito mocks stub required contracts rather than passing via unrealistic null defaults.
- [ ] Mock tests are never cited as proof of TLS, JNDI, WAR, or classloader correctness.

### Real Tomcat Tier

- [ ] At least one real HTTP test exercises the Connector.
- [ ] Uses port 0 or provisioned test ports to avoid collisions.
- [ ] Connector binds safely without unintended LAN exposure.
- [ ] Context and servlet mappings verified, including 404/405 cases.
- [ ] Unicode HTTP query and body encoding cases included.
- [ ] Filter chains, error dispatches, and cookies/sessions tested where used.
- [ ] Teardown runs `stop/destroy` with isolated work directories.
- [ ] Bounded timeouts everywhere; no arbitrary sleeps.
- [ ] JNDI, Realm, TLS, and proxy headers tested if in acceptance criteria.
- [ ] If deploying a WAR, the real WAR was tested on compatible Tomcat.
- [ ] No tokens, session IDs, or PII exposed in CI logs.

### CI and Operations

- [ ] Java, Jakarta Servlet, Tomcat, and Spring versions pinned and compatible.
- [ ] Unit/mock and integration suites grouped and invoked explicitly.
- [ ] Data, DBs, ports, system properties, and threads reset cleanly.
- [ ] Sanitized reports/log artifacts captured on failure.
- [ ] `@SpringBootTest(MOCK)` not confused with `RANDOM_PORT`.
- [ ] Team knows `@Transactional` on test threads does not roll back HTTP server transactions.
- [ ] No fault injection, malformed traffic, or load tests run outside authorized scope.
- [ ] Regression tests cover prior production defects.
- [ ] Release gates reflect critical user-facing behavior, not code coverage alone.

## 38. Learning Outcomes

Upon completing this lesson, learners can:

1. Distinguish unit tests, Servlet mocks, Spring MVC `MockMvc`, embedded Tomcat HTTP tests, and external WAR tests.
2. Implement Jakarta Servlet 6.0 Servlets with proper validation, status codes, content types, and UTF-8 handling.
3. Test `HttpServlet.service` using `MockHttpServletRequest/Response` and JUnit Jupiter.
4. Use Mockito to verify collaborations without over-stubbing.
5. Unit test Filter logic and explain why real Filter chains require a container.
6. Boot Tomcat 10.1 in JUnit via `Tomcat.addContext`, port 0, and `@TempDir`.
7. Send real HTTP requests with JDK `HttpClient` and assert status, headers, and body.
8. Understand `addContext` limitations and when to use `addWebapp` or standalone WAR deployment.
9. Test URL encoding, Servlet mappings, 404/405 handling, sessions/cookies, and error dispatches.
10. Distinguish `MockMvc` from Spring Boot `RANDOM_PORT`.
11. Match session, Filter, async, JSP, JNDI, TLS, proxy, and concurrency requirements to the right test environment.
12. Design test isolation, bounded timeouts, and teardown for reliable CI runs.
13. Define test matrices/CI release gates and diagnose "mock passes, Tomcat fails" defects.

**Conclusion:** Reliable Servlet testing is not an either/or choice between **mocks and Tomcat**. Use mocks for fast feedback on code branches; use real Tomcat to verify mappings, HTTP parsing, sessions, filters, lifecycles, and container behavior; and use WAR/proxy integration tests to confirm production-equivalent deployment settings. Together, these layers keep suites fast while catching bugs that emerge only inside a live Servlet container.

## References

- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet lifecycle, request/response, filters, sessions, async, and dispatch.
- [Jakarta Servlet 6.0 API — HttpServlet](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservlet): `service`, `doGet`, `doPost`, and HTTP methods.
- [Apache Tomcat 10.1 — Embedded Tomcat API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Tomcat.html): `addContext`, `addWebapp`, `addServlet`, `getConnector`, lifecycle.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): request parsing, timeouts, protocol limits.
- [Apache Tomcat 10.1 — Deployment](https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html): WAR/Context deployment and lifecycle.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): container hardening and test security boundaries.
- [Spring Framework 6.2 — MockHttpServletRequest API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/mock/web/MockHttpServletRequest.html): Servlet request mocks.
- [Spring Framework 6.2 — MockHttpServletResponse API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/mock/web/MockHttpServletResponse.html): response status, headers, and body.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): Spring MVC test framework without a running server.
- [Spring Framework — MockMvc vs End-to-End](https://docs.spring.io/spring-framework/reference/testing/mockmvc/vs-end-to-end-integration-tests.html): limitations of mock requests, error pages, forwarding, and JSPs.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `MOCK` vs `RANDOM_PORT`, `@LocalServerPort`, and test transactions.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter, `@TempDir`, lifecycle.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): unit test execution.
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/): integration-test/verify execution.
