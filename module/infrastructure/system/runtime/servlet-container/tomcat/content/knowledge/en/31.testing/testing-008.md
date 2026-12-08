# Testing Async Servlets and WebSockets

## 1. Objectives and Context

A Java application running on Apache Tomcat can process requests synchronously, hand requests off to **Servlet asynchronous processing**, or upgrade connections to **WebSocket** for long-lived bidirectional communication. These three mechanisms have distinct lifecycles, resource limits, and testing approaches. A test that merely sends an HTTP GET and observes `200 OK` is not enough to prove the application handles timeouts, cancellation, disconnects, reconnects, concurrent load, or rolling deployments.

This lesson belongs to the **Testing** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module and aligns with Tomcat's Servlet container architecture for Java applications: HTTP Connectors, Executor/worker threads, Servlet lifecycles, Contexts, sessions, TLS, logging, monitoring, and production troubleshooting.

After this lesson, learners should be able to:

1. Distinguish synchronous Servlets, async Servlets, and WebSockets across **connections, requests, threads, and sessions**.
2. Properly test `AsyncContext`, `AsyncListener`, timeouts, errors, `dispatch()`/`complete()`, and non-blocking I/O.
3. Verify HTTP async and WebSocket behavior through **real Tomcat**, not solely through mock/controller unit tests.
4. Test handshakes, messages, framing, close behavior, invalid payloads, concurrency, backpressure, proxies, and network faults.
5. Build an integration/CI test suite that determines **PASS/FAIL** cleanly with bounded timeouts, cleanup, and useful failure evidence.

Examples use **JDK 17 + Tomcat 10.1 + Jakarta Servlet 6.0** as a reference baseline with the `jakarta.servlet.*` namespace. If your project uses Tomcat 9, Servlet APIs reside in `javax.servlet.*`; Tomcat 11 or newer Spring Boot releases may shift APIs or dependency packages. Always verify the exact runtime versions and approved security patches, and never mix Servlet/Jakarta APIs across two generations.

## 2. How Do Async Servlets Differ from WebSockets?

| Aspect | Synchronous HTTP Servlet | Async HTTP Servlet | WebSocket |
|---|---|---|---|
| Entry point | HTTP request | HTTP request | HTTP handshake |
| Exchange completion | When `service()` returns and response is sent | When `AsyncContext.complete()` or dispatch finishes per lifecycle | When the WebSocket connection closes |
| Long-lived bidirectional | No | Not like WebSocket; still HTTP request/response | Yes, bidirectional messages |
| Worker held while waiting | May block | Can release container thread back to pool | No dedicated worker held during idle connection |
| Related APIs | `HttpServlet` | `AsyncContext`, `AsyncListener`, `ReadListener`, `WriteListener` | Jakarta WebSocket / Spring WebSocket |
| Core test scenarios | Status, headers, body | Deferred response, timeout, completion, races | Handshake, frames, close, backpressure, reconnect |
| Long-lived state | HTTP request | Request/response within async lifetime | WebSocket session/connection state |

**Async Servlets do not create WebSockets.** They allow an HTTP request to complete after the initial thread exits `service()`, reducing thread occupancy while waiting on I/O or external work. WebSocket is a bidirectional protocol after an HTTP opening handshake, with frames, close codes, and separate rules.

Both consume real Tomcat resources: connections, buffers, Servlet/Context classloaders, Executors, application tasks, and dependencies like databases. Never equate "async" with "no threads" or "never blocks."

## 3. Three Timelines to Measure Separately

~~~text
A. Synchronous HTTP
Client: GET --------- waits --------------------------> Response
Tomcat:       worker enters Servlet -> blocking I/O -> exit

B. Async Servlet
Client: GET --------- waits --------------------------> Response
Tomcat:       worker -> startAsync -> release worker
                              background task / callback
                                         -> complete()

C. WebSocket
Client: GET Upgrade -> 101 Switching Protocols
        <-------- WS text/binary/close frames -------->
Tomcat: handshake worker -> WS endpoint/session handlers on demand
~~~

In this diagram, async **does not guarantee** every background task runs on a separate thread. Applications may use `AsyncContext.start()`, `CompletableFuture`, Servlet non-blocking I/O, or event callbacks; actual threads and executors depend on implementation.

Test metrics should separate:

- **HTTP latency:** Request arrival to response receipt (including async wait time).
- **Servlet worker occupancy:** Actual time a worker thread is busy, never inferred from HTTP latency.
- **WebSocket connection lifetime:** Duration the connection stays open.
- **WebSocket message latency:** Time from client sending a message to receiving the expected reply.
- **Outstanding work:** Pending tasks, queues, streams/buffers, and downstream pool waits.

## 4. Async Servlet States

A Servlet may call `request.startAsync()` when the request traverses an async-capable chain. This yields an `AsyncContext` governing the asynchronous lifecycle.

~~~text
HTTP request arrives
       |
       v
Servlet.service / doGet
       |
       +-- startAsync()
       |      |
       |      +-- asynchronous processing
       |      |       |
       |      |       +-- complete() --> response ends
       |      |       |
       |      |       +-- dispatch(path) --> Servlet pipeline invoked again
       |      |
       |      +-- timeout / error callbacks if applicable
       |
service returns; HTTP request may remain outstanding
~~~

Once `startAsync()` succeeds, the response **does not complete automatically** when `doGet()` returns. Only one valid terminal path may finish the request; calling `complete()` after the response has already been completed or dispatched can throw `IllegalStateException` or trigger other errors.

Crucially: **`startAsync` is a Servlet request state**, not a promise to finish within a specific time. Tests must verify the request remains outstanding while work is pending and completes properly once triggered.

## 5. Testing `asyncSupported` on Both Servlets and Filters

Async must be supported by the Servlet and every component along the dispatch chain. With an annotated Servlet:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(urlPatterns = "/async/example", asyncSupported = true)
public class ExampleAsyncServlet extends HttpServlet {
    // Override doGet() to perform asynchronous processing.
}
~~~

In a Tomcat webapp with annotation scanning enabled, the container processes `@WebServlet`. In a Spring Boot executable JAR, do not assume annotation scanning runs automatically just from `@WebServlet`: configure `@ServletComponentScan` or use `ServletRegistrationBean`.

A Filter in the chain with `asyncSupported=false` can cause `startAsync()` to fail with `IllegalStateException`. If the application registers Filters itself, inspect their registrations too.

Required negative scenario:

1. A request passes through a Filter that does not support async.
2. The Servlet attempts `startAsync()`.
3. The test asserts that the rejection/exception is handled cleanly rather than hanging indefinitely.
4. Update the Filter registration to enable async support and confirm the request succeeds.

Never treat a single `200` test as proof that the entire Filter chain supports asynchronous processing.

## 6. A Minimal Async Servlet for Testing

The snippet below demonstrates `AsyncContext.start()` and `complete()` in a lab app along the happy path. It is not yet a production handler with full cancellation and error-race protection.

~~~java
package com.example.testing;

import jakarta.servlet.AsyncContext;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(urlPatterns = "/async/hello", asyncSupported = true)
public class AsyncHelloServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        AsyncContext async = request.startAsync();
        async.setTimeout(3000);

        async.start(() -> {
            try {
                HttpServletResponse resp =
                        (HttpServletResponse) async.getResponse();
                resp.setStatus(HttpServletResponse.SC_OK);
                resp.setContentType("text/plain;charset=UTF-8");
                resp.getWriter().write("async-ok");
            } catch (IOException ex) {
                // Log/audit per policy; client may have disconnected.
            } finally {
                // In this lab only one completion path triggers.
                // Adding a timeout handler requires coordination to prevent races.
                try {
                    async.complete();
                } catch (IllegalStateException alreadyCompleted) {
                    // AsyncContext may already be finished; do not retry complete.
                }
            }
        });
    }
}
~~~

This Servlet is intentionally simple to show the initial thread returning after `startAsync()`. **Do not** use this sample alone to test timeouts: a task finishing immediately will never fire `onTimeout`. Build a test handler gated by a latch or callback instead of arbitrary `Thread.sleep()`.

If a downstream call fails, never just log the exception and return an empty HTTP 200; a production implementation must determine response status, error mapping, and terminal state atomically. Catching `IllegalStateException` avoids duplicate calls in a lab, **not** a substitute for a race-safe state machine.

## 7. Registering Async Servlets in Spring Boot

With Spring Boot 3.x using Tomcat and the Jakarta Servlet API, you can use `ServletRegistrationBean`:

~~~java
package com.example.testing;

import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ServletTestConfiguration {

    @Bean
    ServletRegistrationBean<AsyncHelloServlet> asyncHelloServlet() {
        ServletRegistrationBean<AsyncHelloServlet> bean =
                new ServletRegistrationBean<>(
                        new AsyncHelloServlet(), "/async/hello");
        bean.setAsyncSupported(true);
        return bean;
    }
}
~~~

Here, if using a registration bean, remove `@WebServlet` from the class or ensure it is **not scanned and registered a second time**, preventing duplicate mappings. `ServletRegistrationBean` gives an explicit configuration point usable in integration tests without relying on annotation scanning.

Note that Filters handling the request—including security, request logging, CORS, and tracing filters—must support async dispatch. Filters registered with `FilterRegistrationBean` may need `setAsyncSupported(true)` and matching dispatcher types depending on how they operate.

## 8. Difference Between `AsyncContext.start` and Spawning Threads Manually

`AsyncContext.start(Runnable)` asks the container to run asynchronous work using its managed mechanism. This is generally better than spawning `new Thread(...)` per request, yet it is **not free**:

- The `Runnable` still needs execution capacity and CPU.
- If it makes blocking database or HTTP calls, it still occupies a thread while waiting.
- Under high concurrency, both the executor pool and downstream pools can saturate.
- Servlet request/response objects are valid only during the async lifecycle; never retain references past `complete()`.
- Do not assume `AsyncContext.start()` runs on the exact Tomcat Connector worker or a dedicated fixed thread; verify container/Executor behavior.

For production code, evaluate event-driven callbacks, bounded executors, non-blocking clients, and timeout budgets. Never blindly use `CompletableFuture.supplyAsync()` on the common pool without understanding contention, cancellation, and lifecycle.

## 9. `AsyncContext.setTimeout` Is Not the Timeout for All Dependencies

Example:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(2500); // milliseconds
~~~

This is the container's **Servlet async processing** timeout, not:

- TCP connect timeout of database or HTTP clients.
- Socket read timeout of remote APIs.
- Proxy/LB upstream timeout.
- Browser/client request timeout.
- Deadline of a background task that may continue running after the response ends.

If a remote API call takes 10 seconds while async timeout is 2.5 seconds, the HTTP response may time out while background work keeps burning CPU and connections unless explicit cancellation/deadlines are wired.

A strong test measures both **client-observed HTTP outcome** and **cleanup**: whether background work is canceled or returns to its pool, whether active requests drop, and whether resources leak.

## 10. `AsyncListener` and Its Four Core Callbacks

`AsyncListener` exposes four callbacks:

| Callback | Meaning | Test Scenario |
|---|---|---|
| `onComplete(AsyncEvent)` | Async cycle finished | Successful request must finish |
| `onTimeout(AsyncEvent)` | Container detected async timeout | Slow request exceeds deadline |
| `onError(AsyncEvent)` | Error during async cycle | I/O, worker, or async processing failure |
| `onStartAsync(AsyncEvent)` | A new async cycle started | Async redispatch followed by another `startAsync` |

An observer listener for tests:

~~~java
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

final class CountingAsyncListener implements AsyncListener {
    final AtomicInteger completed = new AtomicInteger();
    final AtomicInteger timedOut = new AtomicInteger();
    final AtomicInteger errors = new AtomicInteger();

    @Override
    public void onComplete(AsyncEvent event) throws IOException {
        completed.incrementAndGet();
    }

    @Override
    public void onTimeout(AsyncEvent event) throws IOException {
        timedOut.incrementAndGet();
    }

    @Override
    public void onError(AsyncEvent event) throws IOException {
        errors.incrementAndGet();
    }

    @Override
    public void onStartAsync(AsyncEvent event) throws IOException {
        // Marks a new async cycle.
    }
}
~~~

This listener is illustrative for testing; register it via `async.addListener(listener)` at the right point. Never share counters in a singleton across parallel tests without per-request isolation, as concurrent requests will corrupt assertions.

**Do not assume `onTimeout` and `onError` are mutually exclusive** across every transport failure. An async cycle may trigger multiple notifications; verify final invariants such as exactly-once completion and zero leaked tasks.

## 11. Async Timeout Races and Single Completion

Two actors can race to terminate the request nearly simultaneously:

~~~text
Worker completes DB query  <---- race ---->  Async timeout fires
         |                                      |
     write response                            onTimeout
         |                                      |
      complete()                           error / complete
~~~

If both write to the response or call `complete()` without coordination, corrupted bodies, wrong statuses, double completion, or committed-response exceptions can occur.

One application pattern uses a request-scoped terminal state (`AtomicBoolean.compareAndSet`) combined with deadlines, cancellation, and synchronized response writing. However, a boolean flag alone **is insufficient** if one thread starts writing the body before another flips the state or if timeout fires mid-I/O; govern ownership of both response writes and lifecycle completion.

Minimum test scenarios:

1. Worker finishes clearly **before** timeout: receives success and completes exactly once.
2. Worker never finishes: timeout response matches contract and cleans up.
3. Worker finishes **near** timeout: repeat multiple times; allow either defined valid outcome, never dual responses or resource leaks.
4. Client disconnects while worker waits: handle write failures and cancellation cleanly.
5. Async error occurs after response is committed: do not try changing status or writing an error body again.

In test harnesses, use request-ID tracing and terminal-outcome logging rather than coordinating races solely with `Thread.sleep`; use latches, barriers, or controlled stubs.

## 12. `async.dispatch()` vs. `async.complete()`

`AsyncContext.complete()` tells the container to finish async processing and close the HTTP response. `AsyncContext.dispatch()` routes the request back through the Servlet pipeline to continue execution at a target Servlet or path.

~~~text
startAsync()
   |
   +-- Background task
           |
           +-- complete() --> Finish HTTP exchange
           |
           +-- dispatch("/async/render")
                    |
                    +-- Target Servlet writes result
                    +-- or starts a new async cycle
~~~

Example fragment inside a Servlet holding an `AsyncContext`:

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(4000);
async.start(() -> {
    async.getRequest().setAttribute("result", "ready");
    async.dispatch("/async/render");
});
~~~

There must be a Servlet mapped to `/async/render` that reads the attribute and writes the response. Never call `complete()` right after `dispatch()` as if both could simultaneously finalize the same response.

Integration tests must verify that the dispatch target runs, `DispatcherType.ASYNC` applies where expected, request attributes and status are accurate, and the Filter chain for `ASYNC` dispatches behaves per registration. If the target Servlet calls `startAsync()` again, that starts a fresh async cycle with its own listener and timeout rules.

## 13. Filters Must Configure Appropriate `DispatcherType`s

A Filter runs on the initial request with `DispatcherType.REQUEST`, and runs on an async redispatch only if mapped to `DispatcherType.ASYNC`.

In Spring Boot 3.x, a registration fragment:

~~~java
FilterRegistrationBean<MyFilter> registration =
        new FilterRegistrationBean<>(new MyFilter());

registration.addUrlPatterns("/async/*");
registration.setAsyncSupported(true);
registration.setDispatcherTypes(
        DispatcherType.REQUEST, DispatcherType.ASYNC);
~~~

`MyFilter` is an existing class implementing `jakarta.servlet.Filter`; import `jakarta.servlet.DispatcherType` and `org.springframework.boot.web.servlet.FilterRegistrationBean`. This snippet is not a standalone class.

Do not blindly re-run every Filter on dispatch: an audit or request-counting Filter may double-count metrics unless it distinguishes `REQUEST` from `ASYNC`. Tests must verify **invocation count** and **order** per requirement, and confirm authentication/tracing context is preserved.

## 14. `AsyncListener` Across Multiple Async Cycles

When a Servlet receives an async dispatch and calls `startAsync()` again, `onStartAsync` may fire on listeners registered in the previous cycle. A listener tracking the new cycle can re-register itself:

~~~java
@Override
public void onStartAsync(AsyncEvent event) throws IOException {
    event.getAsyncContext().addListener(this);
}
~~~

Never assume every listener stays attached automatically across multiple cycles. Tests should verify callbacks per request/cycle ID, callback counts, timeout behavior, and final completion.

`onComplete` marks the end of asynchronous request processing per lifecycle, not "once per intermediate step." Never retain references to `HttpServletRequest`, `HttpServletResponse`, or classloaders in static registries after the request completes.

## 15. Servlet Non-Blocking I/O: `ReadListener` and `WriteListener`

Servlet 3.1+ supports non-blocking I/O via `ServletInputStream`/`ServletOutputStream` callbacks.

| Component | Callback / Operation | Test Condition |
|---|---|---|
| `ServletInputStream.setReadListener` | Register async read | Request in valid state |
| `ReadListener.onDataAvailable` | Data available to read | Read while ready |
| `ReadListener.onAllDataRead` | Input exhausted | Finish body processing |
| `ReadListener.onError` | Input error | Error/cleanup |
| `ServletOutputStream.setWriteListener` | Register async write | Response still valid |
| `WriteListener.onWritePossible` | Writable | Avoid busy-spinning |
| `WriteListener.onError` | Output error | Client disconnect/cleanup |
| `isReady()` | Stream readiness | Operate only when ready |

~~~text
Async request
    |
    +-- setReadListener
    |       |
    |       +-- onDataAvailable: read while isReady()
    |       +-- onAllDataRead: input complete
    |       +-- onError: abort / cleanup
    |
    +-- setWriteListener
            |
            +-- onWritePossible: write bounded chunks if ready
            +-- onError: abort / cleanup
~~~

Never write unbounded loops when `isReady()` returns `false`. Non-blocking I/O works only if the application respects **backpressure** rather than buffering entire payloads in heap memory.

Test empty request bodies, multi-chunk bodies, slow senders, slow readers, malformed payloads, and mid-stream errors. Enforce bounds on body size, buffer capacity, and active requests so "async" is never mistaken for infinite resources.

## 16. Slow Clients and Measuring Backpressure

A large report download test can use a client that intentionally reads small byte chunks with short pauses and a bounded overall deadline.

Observations required:

- The server does not queue unbounded data when the receiver is slow.
- `WriteListener` respects `isReady()` and callback lifecycles.
- The HTTP response finishes cleanly or logs clear failure when the client closes the socket.
- Tomcat's worker pool continues serving other requests while slow streams wait on network I/O.
- Heap/RSS/direct buffers do not grow without bound.
- Proxies can buffer responses: know the full client → proxy → Tomcat path before concluding where backpressure occurs.

**Never** run slow-client stress tests against unauthorized production endpoints; run controlled labs with capped connections, concurrency, bandwidth, and duration.

HTTP/2 flow control and TCP head-of-line behavior differ from HTTP/1.1, so record the active protocol when comparing streaming results.

## 17. Integration Tests Require Real Tomcat and Real TCP

Mock unit tests can verify code calls `startAsync()`, yet cannot prove Tomcat's Connector, socket timeouts, Filter dispatcher types, or async I/O work. Real integration tests traverse loopback networking to the server:

~~~text
JUnit runner
    |
    | HTTP over 127.0.0.1:randomPort
    v
Real embedded Tomcat
    |
Connector -> Filter chain -> Async Servlet
    |
    v
HTTP status/body from client perspective
~~~

With Spring Boot 3.x including `spring-boot-starter-web` and `spring-boot-starter-test`:

~~~java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class AsyncHttpIntegrationTest {
    @LocalServerPort int port;
}
~~~

Here `@LocalServerPort` comes from `org.springframework.boot.test.web.server.LocalServerPort` (Spring Boot 3.x). The test must load `ServletTestConfiguration` to register `AsyncHelloServlet`.

`RANDOM_PORT` avoids CI port conflicts by reporting the actual bound port after startup. Never hardcode port 8080 and accidentally hit another Tomcat process running on the test host.

## 18. HTTP Integration Test with `java.net.http.HttpClient`

In a project with `AsyncHelloServlet` and `ServletTestConfiguration` registered, JUnit can make real TCP requests:

~~~java
package com.example.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class AsyncHttpIntegrationTest {

    @LocalServerPort int port;

    @Test
    void receivesAsyncResponseOverHttp() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/async/hello"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, result.statusCode());
        assertEquals("async-ok", result.body());
    }
}
~~~

This example tests the happy path, not timeouts or race correctness. If `server.servlet.context-path=/orders` is set, prepend `/orders` to the URL; if Spring Security protects the endpoint, supply valid test credentials rather than disabling security wholesale.

`HttpRequest.timeout` prevents CI from hanging forever if the server forgets to call `complete()`. On slow CI runners, keep client timeout comfortably larger than the server's internal timeout to observe server behavior.

## 19. Deterministic Timeout Tests Instead of `Thread.sleep`

A reliable timeout test uses a controlled fake dependency gated by a `CountDownLatch` or `CompletableFuture` whose completion the test controls.

~~~text
ControlledAsyncServlet:
  GET /async/gated
      |
      +-- startAsync()
      +-- wait on test-controlled gate

Test A (success):
  send request
  await signal that async started
  release gate
  assert 200/body/complete

Test B (timeout):
  send request
  await async-start signal
  do not release gate
  observe timeout response/callback
  release/cancel gate in finally
~~~

Key invariants:

- Test client timeout must be **greater than** the Servlet async timeout budget so the server outcome can be observed.
- Never assert exact millisecond timeout timing; CI schedulers have jitter.
- After timeout, background work must cancel, return to pool, or clean up per contract.
- When completion races near the deadline, tests accept either defined terminal outcome but never dual responses or leaked resources.
- On early client disconnect, tests confirm I/O errors do not crash the server.
- Use per-request/per-test fixtures rather than reusing a static latch that couples test cases.

**Whether returning 503 on timeout is PASS or FAIL depends on the API contract.** Agree on status, body, retry headers, and metrics before writing assertions; the Servlet API does not mandate a single universal timeout status code.

## 20. `MockMvc` `asyncDispatch`: Testing Spring MVC Separately

Spring MVC controllers returning `Callable` or `DeferredResult` can be tested with `MockMvc`:

~~~java
MvcResult pending = mockMvc.perform(get("/mvc/async"))
        .andExpect(request().asyncStarted())
        .andReturn();

mockMvc.perform(asyncDispatch(pending))
        .andExpect(status().isOk());
~~~

This fragment assumes `mockMvc` is configured and `/mvc/async` uses Spring MVC async processing. It is **not** a real integration test of `AsyncHelloServlet` or the Tomcat Connector.

Use `MockMvc` for fast feedback on MVC routing, serialization, and security dispatch logic; use `@SpringBootTest(RANDOM_PORT)` with `HttpClient` to verify real sockets, Servlet async lifecycles, connection timeouts, and disconnect handling.

Never claim "production async Servlets work" based solely on testing a controller future in `MockMvc`.

## 21. WebSockets Begin with an HTTP Handshake

WebSocket is a bidirectional protocol. Over HTTP/1.1, the client sends an opening handshake requesting Upgrade; the server accepts with `101 Switching Protocols`, after which both sides exchange WebSocket frames.

~~~text
Client                                   Tomcat
  |-- HTTP/1.1 GET /ws/echo ------------> |
  |   Upgrade: websocket                  |
  |   Connection: Upgrade                 |
  |   Sec-WebSocket-Key: ...              |
  |   Sec-WebSocket-Version: 13           |
  | <----- 101 Switching Protocols ------- |
  |   Sec-WebSocket-Accept: ...            |
  |                                        |
  |========= WebSocket frames ============ |
  | text / binary / ping / pong / close   |
~~~

Checks required:

- Accurate HTTP(S) endpoint, route, and `ws://`/`wss://` scheme.
- Proxy/LB forwards the handshake and supports long-lived connections.
- HTTP/1.1 `Upgrade` headers and response match when running over HTTP/1.1.
- HTTP/2 uses extended CONNECT for WebSockets on some stacks; do not assume every client, proxy, or Tomcat setup supports it, and do not hardcode `101` for every protocol topology.
- HTTP 101 **does not prove** the application processes messages accurately or enforces authentication.

In browsers, WebSockets over TLS use `wss://`; avoid public `ws://` whenever sessions or sensitive tokens are involved.

## 22. Choosing How to Test WebSockets with Tomcat

Two common implementation approaches:

1. **Jakarta WebSocket endpoints:** Use `jakarta.websocket.@ServerEndpoint`, `@OnOpen`, `@OnMessage`, `@OnClose`, `@OnError`, and Jakarta `ServerContainer`. Tomcat provides the implementation when its WebSocket module is included.
2. **Spring WebSocket handlers:** Use `WebSocketConfigurer`, `WebSocketHandlerRegistry`, and `TextWebSocketHandler`/`BinaryWebSocketHandler`, commonly running on embedded Tomcat in Spring Boot Servlet apps.

These two models have different lifecycles and registration APIs; pick one consistently in tests and never register `/ws/echo` under both a Jakarta endpoint and a Spring handler simultaneously.

In a Spring Boot 3.x Servlet app, include the WebSocket starter, e.g.:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-websocket</artifactId>
</dependency>
~~~

When using this dependency with the Spring Boot BOM, ensure Tomcat's WebSocket implementation and Jakarta WebSocket APIs stay aligned. For WARs deployed to external Tomcat, dependencies and container lifecycle scanning differ; run integration tests against the exact packaging.

## 23. Minimal Spring WebSocket Echo Server

A Spring Boot 3.x project with `spring-boot-starter-websocket` can register a handler:

~~~java
package com.example.testing;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;
import org.springframework.web.socket.handler.TextWebSocketHandler;

@Configuration
@EnableWebSocket
public class EchoWebSocketConfiguration implements WebSocketConfigurer {

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(new EchoHandler(), "/ws/echo");
    }

    static final class EchoHandler extends TextWebSocketHandler {
        @Override
        protected void handleTextMessage(WebSocketSession session,
                                         TextMessage message) throws Exception {
            session.sendMessage(
                    new TextMessage("echo:" + message.getPayload()));
        }
    }
}
~~~

This is a **lab echo server**, not a production public chat server. It lacks authentication/authorization, explicit Origin policies, rate limits, frame-size limits, and backpressure strategies when multiple threads send concurrently to one session.

If the application sets Servlet context path `/orders`, the external WebSocket URL becomes `/orders/ws/echo` per routing configuration. Behind a proxy, test proxy routing, forwarded headers, and WebSocket Upgrade support.

Production handlers often need `ConcurrentWebSocketSessionDecorator` or a dedicated outbound send queue to serialize concurrent writes to a session. Never use a single-sender echo test as proof of concurrent broadcast thread-safety.

## 24. Java WebSocket Client Without a Browser

JDK 11+ provides `java.net.http.WebSocket` in the HTTP Client API. It lets integration tests open real WebSocket connections without hand-crafting TCP frames.

Key components:

- `HttpClient.newWebSocketBuilder()` prepares the client handshake.
- `buildAsync(URI, WebSocket.Listener)` opens the connection asynchronously.
- `WebSocket.Listener.onOpen` fires when the connection opens.
- `onText`/`onBinary` deliver message data per callback, possibly split across fragments.
- `request(n)` requests additional message events under the client API's demand model.
- `sendText(..., last)` sends text (optionally across multiple fragments).
- `sendClose(code, reason)` initiates the close handshake.
- `onClose` and `onError` observe lifecycle closure and errors.

Common pitfall: `onText` receives a `last` boolean. A single WebSocket message may arrive across multiple callbacks; **never assume every callback equals one complete message**. Reassemble until `last` is true, especially for large payloads.

For learning Java Servlet/Tomcat integration, the JDK client nicely tests real handshakes and messaging without browser dependencies. Still, browser security rules for Origin and cookies differ and require browser E2E tests when relied upon.

## 25. WebSocket Echo Integration Test with `RANDOM_PORT`

JUnit 5 example running with `EchoWebSocketConfiguration` loaded by the Spring Boot test context:

~~~java
package com.example.testing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebSocketEchoIntegrationTest {

    @LocalServerPort int port;

    @Test
    void echoesMessageOverRealWebSocket() throws Exception {
        CountDownLatch received = new CountDownLatch(1);
        StringBuilder text = new StringBuilder();
        AtomicReference<Throwable> error = new AtomicReference<>();

        WebSocket.Listener listener = new WebSocket.Listener() {
            @Override
            public void onOpen(WebSocket webSocket) {
                webSocket.request(1);
            }

            @Override
            public CompletionStage<?> onText(
                    WebSocket webSocket, CharSequence data, boolean last) {
                text.append(data);
                if (last) {
                    received.countDown();
                }
                webSocket.request(1);
                return CompletableFuture.completedFuture(null);
            }

            @Override
            public void onError(WebSocket webSocket, Throwable cause) {
                error.set(cause);
                received.countDown();
            }
        };

        HttpClient client = HttpClient.newHttpClient();
        WebSocket socket = client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .buildAsync(
                        URI.create("ws://127.0.0.1:" + port + "/ws/echo"),
                        listener)
                .get(5, TimeUnit.SECONDS);

        try {
            socket.sendText("hello", true)
                    .get(3, TimeUnit.SECONDS);
            assertTrue(received.await(5, TimeUnit.SECONDS));
            if (error.get() != null) {
                fail("WebSocket listener failed", error.get());
            }
            assertEquals("echo:hello", text.toString());
        } finally {
            socket.sendClose(WebSocket.NORMAL_CLOSURE, "done")
                    .get(3, TimeUnit.SECONDS);
        }
    }
}
~~~

This test uses `CountDownLatch` and bounded timeouts instead of unbounded waits. `StringBuilder` accumulates text inside listener callbacks, and `CountDownLatch.countDown()`/`await()` establishes synchronization before reading the result. Production tests should also guard cleanup if the server fails to acknowledge close or the socket errors during teardown.

This sample assumes root context path, no authentication, and `/ws/echo` registered. When security is enabled, supply approved auth/cookies/tokens rather than disabling handshake authorization to make tests pass.

## 26. Browser E2E Tests and `ws://` vs. `wss://`

Basic browser API:

~~~javascript
const socket = new WebSocket("wss://staging.example.com/ws/echo");

socket.addEventListener("open", () => {
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Received:", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket error");
});

socket.addEventListener("close", (event) => {
  console.log("Closed:", event.code, event.wasClean);
});
~~~

This is demo code, not a full automated test. A proper browser test uses an automation framework and explicit assertions:

- Connection opens within deadline.
- Echoed messages match and arrive within deadline.
- Origin, cookie, and credential policies are enforced.
- Server close code and reason are handled properly.
- Reconnect after network drop or deployment follows retry/backoff policy.
- No mixed-content errors from using `ws://` on an HTTPS page.
- No tokens or PII logged to the browser console.

On HTTPS pages, browsers block insecure `ws://` connections under mixed-content rules; use `wss://` publicly and verify TLS certificates and hostnames. When a reverse proxy terminates TLS, Tomcat may see a different backend hop—understand each segment.

## 27. Negative Handshake Tests

A WebSocket endpoint is not verified just because echo succeeds. Test invalid requests too:

| Scenario | What to Assert |
|---|---|
| Wrong path | Does not hit another endpoint; returns expected route error |
| Missing authentication | Handshake rejected or blocked before endpoint opens |
| Invalid / expired token | Connection does not upgrade to WebSocket |
| Disallowed Origin | Rejected per configured Origin policy |
| Missing / wrong HTTP/1.1 Upgrade headers | Handshake fails |
| Wrong `Sec-WebSocket-Version` | Returns spec/implementation-compliant handshake error |
| Unsupported subprotocol | Does not claim to negotiate an invalid protocol |
| Untrusted TLS certificate | Client rejects `wss://` per trust policy |
| Proxy lacks WebSocket support | Exposes 400/404/426/502 or timeout at the right layer |
| Connection / handshake rate cap | Rejects cleanly without crashing the server |

Do not hardcode a **single** HTTP status code for every security failure: depending on Spring Security, the proxy, and Tomcat, rejected handshakes may return `401`, `403`, or another mapped error. Define acceptable outcomes cleanly without leaking data.

Never brute-force auth or flood handshakes against production. Use authorized test environments with bounded request counts.

## 28. Jakarta WebSocket Endpoints and Lifecycle

If the app uses the Jakarta WebSocket API rather than Spring's `TextWebSocketHandler`, an endpoint defines callbacks:

~~~java
package com.example.testing;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/hello")
public class HelloEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Session opened; inspect principal/attributes if needed.
    }

    @OnMessage
    public String onMessage(String message) {
        return "echo:" + message;
    }

    @OnClose
    public void onClose(Session session) {
        // Clean up session state.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Log sanitized error details without exposing payloads or secrets.
    }
}
~~~

**Annotating a class with `@ServerEndpoint` does not guarantee deployment** across all Context setups. In an external WAR, annotation scanning and the WebSocket SCI handle discovery. In Spring Boot executable JARs or minimal programmatic `Tomcat.addContext`, you may need `ServerEndpointExporter` or explicit `ServerContainer`/`WsSci` registration.

With Spring Boot 3 using `@ServerEndpoint` on an embedded container, `ServerEndpointExporter` is commonly needed when framework setup and Jakarta provider match. In an external servlet container, avoid registering a duplicate exporter if the container already discovers endpoints—verify packaging to avoid duplicate registrations.

Tests must exercise `onOpen`/`onMessage`/`onClose` and error cleanup against a **running server instance**, not by instantiating the endpoint object and calling methods directly.

## 29. Text, Binary, and Message Fragmentation

WebSockets distinguish text and binary frames and support message fragmentation. One message may span multiple frames; TCP packet boundaries likewise **do not** equal WebSocket frame or message boundaries.

Cases to test:

- Valid UTF-8 text including Vietnamese diacritics, emojis, and multi-byte sequences.
- Very long text within allowed limits.
- Messages split across multiple fragments.
- Binary payloads containing `0x00` bytes and non-UTF-8 sequences; never coerce blindly to `String`.
- Malformed frames or oversized payloads; server closes the connection per policy.
- Application does not process partial messages prematurely when full-message semantics apply.
- For streaming partial-message handlers, callbacks and ordering conform to the chosen Jakarta or Spring API.

Example sending a fragmented text message with the JDK client:

~~~java
socket.sendText("xin ", false).get(3, TimeUnit.SECONDS);
socket.sendText("chao", true).get(3, TimeUnit.SECONDS);
~~~

These are two fragments of **one message**. A server handler configured for complete text messages echoes `xin chao` once. Never use huge payloads to exhaust resources in tests: enforce message/buffer limits in the lab.

## 30. Close Handshakes and Close Codes

Closing a WebSocket is a protocol exchange, not merely calling `socket.close()` on TCP.

| Code | Common Meaning | Test |
|---|---|---|
| `1000` | Normal closure | Controlled client or server stop |
| `1001` | Going away | Server shutdown or tab navigation |
| `1002` | Protocol error | Frame or handshake protocol violation |
| `1003` | Unsupported data | Endpoint rejects payload type |
| `1007` | Invalid payload data | E.g., invalid UTF-8 text |
| `1008` | Policy violation | Authentication, policy, or rate limit violation |
| `1009` | Message too big | Exceeds message size limit |
| `1011` | Internal server error | Unhandled server processing error |
| `1006` | Abnormal closure, reserved status | Observed locally by client; **never send** in a close frame |

Never pass `1006` to `sendClose()`; it is reserved to report abnormal drops and is forbidden in wire close frames by the protocol.

Tests should distinguish:

- **Application-initiated close:** Client receives expected close code and reason.
- **Client-initiated close:** Server cleans up session and resources.
- **Abrupt TCP disconnect:** No clean close frame arrives; client observes abnormal closure.
- **Server crash/redeploy:** Client reconnects per policy rather than assuming the same session survives.

Note that containers may pick specific codes on framing/protocol errors; where framing is container-owned, assert valid code ranges per spec and implementation rather than a single brittle code.

## 31. Ping/Pong, Idle Timeouts, and Heartbeats

WebSocket Ping/Pong are **protocol control frames**, distinct from sending the literal string `"ping"` as a text message. Browser JavaScript APIs do not let app scripts craft raw Ping frames, whereas server and native/Java client libraries often support them.

A heartbeat test should specify:

1. Who sends Ping frames: proxy, client SDK, or server?
2. Within what deadline must Pong return?
3. After how many missed Pongs or seconds is the connection closed?
4. Which hop enforces idle timeout: proxy, Tomcat, or client?
5. Do normal text messages reset idle timers?
6. After reconnect, how does the application protocol restore session state and subscriptions?

Do not send heartbeats excessively frequently, inflating traffic and CPU across thousands of sessions. Tune intervals to mobile networks, proxy idle timeouts, SLAs, and connection budgets.

Distinguish HTTP keep-alive, WebSocket Ping/Pong, and application-level heartbeats; they are separate mechanisms.

## 32. Concurrent Sends to the Same WebSocket Session

A hard-to-reproduce production bug occurs when multiple threads write concurrently to **the same WebSocket session**. For example, an inbound message handler replies while a background publisher and an event bus push to the same session simultaneously.

~~~text
Publisher A -----\
                  +-- same WebSocketSession -- socket output
Publisher B -----/
                  ^
Inbound handler --+
~~~

Many implementations forbid unsynchronized concurrent writes on one session, triggering `IllegalStateException`, write-in-progress errors, frame corruption, or dropped messages.

In Spring WebSocket, `ConcurrentWebSocketSessionDecorator` serializes sends with buffer and time limits. A safer pattern gives **each session a bounded outbound queue and a managed sender** with an explicit queue-full policy.

Integration tests should:

1. Open a WebSocket session.
2. Have multiple producers send `N` sequenced messages concurrently.
3. Wait for all `N` messages or defined terminal errors.
4. Verify no payload interleaving, duplication, or loss under promised guarantees.
5. Repeat across multiple sessions under moderate load.
6. Close the session and confirm producers stop sending and leak no queues.
7. Trigger queue saturation and verify reject/drop/close behavior instead of hanging.

**Do not assume cross-thread ordering is preserved** unless your architecture defines a serialization order. Assert ordering only within guarantees promised by the app contract.

## 33. Backpressure and Slow WebSocket Consumers

WebSockets stay open long-term and can push high outbound volumes. A very slow reader can force the server to accumulate pending messages/bytes in memory.

Metrics and invariants to check:

| Problem | Signal | Expectation |
|---|---|---|
| Unbounded queue growth | Rising pending messages/bytes | Bounded queue limit enforced |
| Slow reader | Rising send completion latency | Backpressure or close policy triggers |
| High server CPU | Busy loops or spin retries | No spinning or infinite retries |
| Growing memory | Climbing heap, RSS, or direct buffers | Per-session memory budget enforced |
| Closed session | Outbound pending messages linger | Queues cleaned and released |
| Many slow sessions | Workers/Executors stall | Isolated without cluster-wide outage |

In Jakarta WebSocket, `RemoteEndpoint.Basic` may block depending on implementation, while `RemoteEndpoint.Async` uses callbacks/futures. Using the async API **does not grant infinite safe buffering**; manage send completions, errors, and pacing explicitly.

Slow-consumer tests must cap connections, message rates, and duration in authorized staging/lab environments. Never run an unbounded "stress test" until the JVM OOMs.

## 34. Message Size and Connection Limits

WebSocket endpoints need explicit data and resource bounds:

- Text and binary message sizes.
- Per-session send and receive buffers.
- Idle timeouts.
- Concurrent sessions and connections.
- Handshake rate.
- Inbound message rate and application request budgets.
- Subscriptions/topics per session.
- Process-wide memory, FD, CPU, and Executor budgets.

A client sending 5 MiB of text to an endpoint capped at 64 KiB must be rejected/closed per policy, **not** buffered silently into an unbounded `StringBuilder`.

In Jakarta WebSocket, `Session.setMaxTextMessageBufferSize` and `setMaxBinaryMessageBufferSize` are relevant APIs, though partial vs. full handler semantics and defaults vary by implementation. In Spring WebSocket, configure container-specific buffer settings matching your version.

Test **right at the threshold**, **just above the threshold**, and **across multiple concurrent clients**. Never raise limits arbitrarily just to make a giant-payload test pass.

## 35. Authentication, Origin, and WebSocket CSRF/CSWSH

WebSocket handshakes can carry HTTP cookies/sessions, exposing **Cross-Site WebSocket Hijacking (CSWSH)** if the server trusts cookies without checking `Origin` and auth/authz policies.

Security test matrix:

| Test | What to Verify |
|---|---|
| Missing cookie / token | Cannot open privileged session if endpoint requires auth |
| Valid session cookie | Server binds the right principal/user identity |
| Expired cookie | Handshake rejected or session closed per policy |
| Unlisted Origin | Connection fails to upgrade |
| User A sends command targeting User B | Application authorization rejects |
| Token expires while connection is open | Re-auth or close policy enforced |
| Logout or permission revocation | Server handles existing open session per policy |
| Missing TLS | Public credentials never sent in plaintext |

The browser WebSocket API does not allow arbitrary custom request headers like an HTTP client. Applications rely on session cookies, subprotocols, handshake endpoints, or token mechanisms; avoid putting bearer tokens in query strings where access logs record them whenever possible.

**Origin validation is not authentication.** An allowed Origin does not authenticate the user, and an authenticated user is not authorized for every command on every channel.

Test both handshake-time authorization and **per-message authorization**, as permissions can change after connection establishment.

## 36. Reverse Proxies, TLS, and WebSocket Timeouts

Many Tomcat deployments sit behind Nginx, HAProxy, Apache HTTP Server, or Ingress:

~~~text
Browser -- wss:// -- TLS edge/Ingress
                           |
                       WebSocket upstream
                           |
                    Embedded/standalone Tomcat
                           |
                       WebSocket endpoint
~~~

If handshakes succeed on localhost yet fail over the domain, check:

- Does the proxy forward HTTP/1.1 `Upgrade` and `Connection` headers when needed?
- Does the proxy route preserve the expected context path?
- Do backend TLS and HTTP protocol settings match?
- Is the proxy upstream idle timeout shorter than the heartbeat interval?
- Does the LB enforce a maximum connection lifetime?
- Is sticky routing needed for stateful handshake/session lookup?
- Does the proxy buffer or cap message/frame sizes?
- Are public TLS certificates, hostnames, and cookie policies accurate?

Do not assume browser `wss://` means Tomcat terminates TLS directly. The proxy may terminate TLS and speak plain HTTP/1.1 internally. If backend mTLS is required, test that hop separately.

Staging tests should open WebSockets through the **public-equivalent ingress**, send messages before and after a realistic idle pause, and inspect both frontend and backend logs.

## 37. Reconnect Is Not Session Recovery

When a TCP/WS connection drops, the client opens a new connection. That creates **a brand-new WebSocket session**; the server does not automatically restore undelivered messages, room subscriptions, cursors, or state merely because the same user logged in.

Application protocols must define:

- Whether a resume token or session identifier exists.
- Where the last acknowledged sequence number is stored.
- Whether missed events are replayed and deduplicated.
- Whether delivery is at-most-once, at-least-once, or stronger.
- Whether reconnecting clients must re-subscribe to topics.
- Backoff/jitter and maximum retry rate during server outages.
- Whether retried commands require idempotency keys if responses were lost.

Test:

1. Send a command carrying a message ID.
2. Sever the connection before the client receives the acknowledgement.
3. Reconnect with valid credentials.
4. Query or replay state per contract.
5. Verify no duplicate side effects occurred and no events were lost beyond published guarantees.
6. Test logout or token revocation before reconnecting.

Never assume WebSocket TCP delivery gives exactly-once business processing. Persistence and deduplication belong to the application protocol and storage layer.

## 38. Rolling Deployments and Graceful Shutdown

Tomcat may be serving active async HTTP requests and WebSocket sessions when a Pod receives `SIGTERM`.

~~~text
Old Pod / Tomcat                    New Pod
        |                               |
readiness = false                 starts, warms up
        |                               |
stop admitting new work           readiness = true
        |                               |
wait for bounded HTTP async work  accepts new clients
        |
close WS connections gracefully when possible
        |
stop/destroy Context / Executor / Tomcat
        |
process exits
~~~

Setting `server.shutdown=graceful` in Spring Boot or Tomcat stop lifecycles will not keep **WebSocket sessions** alive across a Pod replacement. Long-lived sockets need a close/reconnect policy; clients must handle closures and re-subscribe as needed.

Mandatory tests:

- A short async HTTP request completes before the shutdown grace deadline.
- A request exceeding the deadline hits a defined failure/cancellation outcome.
- Open WebSocket clients receive a clean close or handle abrupt disconnect, then reconnect cleanly.
- A `NOT_READY` node receives no new connections once routing propagation finishes.
- Background tasks, schedulers/Executors, DB connections, and session registries do not leak.
- Client retries of POST or message commands do not create duplicate business side effects.

If the proxy/ingress has a shorter timeout than the app, clients drop before Tomcat finishes draining. Measure end-to-end rather than reading Tomcat logs alone.

## 39. Controlled Failure Injection

To verify resilience, inject faults at the **exact target layer** and confirm expected behavior:

| Injected Fault | Scenario | Observation |
|---|---|---|
| Database delay | Async Servlet awaiting query | Timeout, cancellation, pool cleanup |
| Remote API exception | Async worker error | Error mapping, `onError`, no double complete |
| Client closes HTTP socket | Servlet streaming | I/O error handling, resource cleanup |
| WebSocket client closes normally | Idle connection | `onClose` / session removal |
| Abrupt TCP drop | WS with pending events | `onError` / `onClose` / reconnect behavior |
| Proxy idle timeout | Quiet WS through ingress | Heartbeat, close, reconnect |
| Oversized WS message | Server message size limit | Policy close, no OOM |
| Concurrent producers | Same WS session outbound | Serialization, bounded queue |
| Pod termination | In-flight HTTP async + WS | Drain, cleanup, and reconnect |
| Slow consumer | Outbound WS queue | Backpressure, bounded memory |

Run fault-injection tests in staging with test credentials and small load budgets. Never attack public endpoints, flood handshakes, or stall production databases.

A useful failure record captures timestamp, test case, request/session ID, cause, and resource metrics—never just "connection closed."

## 40. Load Tests Must Measure Both Throughput and Resource Saturation

An async API can boost throughput over blocking synchronous handlers when waiting on remote I/O, yet still stalls if downstream pools saturate. WebSockets also pressure FDs, direct buffers, session state, and outbound queues.

Independent variables to vary systematically:

- Concurrent HTTP async requests.
- Ratios of successful, timed-out, and client-aborted requests.
- Open WebSocket connections and message rate per connection.
- Message sizes and fan-out (one event broadcast to many sessions).
- Client network RTT/bandwidth and slow consumers.
- Pod CPU, memory, and FD limits.
- Tomcat Executor, JDBC pool, and application queue sizes.
- Proxy/LB connection caps and timeouts.

Evaluation metrics:

| Metric | HTTP Async | WebSocket |
|---|---|---|
| Request / message success | Successes, timeouts, errors | Delivered / failed app messages |
| Latency | p50/p95/p99 request latency | p50/p95/p99 message round-trip |
| Concurrency | Active async requests | Active sessions / pending sends |
| Connections | Open sockets | WS sockets, reconnect rate |
| Resources | Threads, CPU, memory, GC | FDs, buffers, CPU, memory, queues |
| Dependencies | JDBC/remote API wait | Broker/DB latency |
| Reliability | Cancellation, cleanup | Close codes, abnormal closes |

Report benchmarks with both **offered load and achieved load**, never peak RPS alone. A service may score high throughput with fast clients while suffering terrible p99 and timeouts as soon as a few slow clients appear.

Never claim an asynchronous Servlet is "X% faster" without holding workload, concurrency, CPU, proxy, and dependency conditions constant.

## 41. Metrics for HTTP Async and WebSockets

A useful dashboard separates HTTP request metrics from WebSocket connection/message metrics instead of lumping them into one request rate.

| Group | Suggested Metrics | Purpose |
|---|---|---|
| Tomcat Connector | HTTP requests, errors, processing time | Actual traffic reaching Tomcat |
| Tomcat ThreadPool/Executor | Current/busy/max threads | Detect thread saturation |
| HTTP async app | Active async requests, completed, timed out, errored | Track async request lifetimes |
| Background tasks | Active/queued, rejected, canceled | Catch work lingering after timeout |
| WebSocket | Active sessions, opened, closed | Track connection lifecycle |
| WebSocket messages | Sent/received/errors, sizes | Throughput and payload size |
| Outbound queue | Pending messages/bytes, drops | Slow consumers and backpressure |
| WS reliability | Close codes, abnormal closes, reconnect counts | Spot network and lifecycle issues |
| JVM / OS | CPU, GC, RSS, FDs, socket states | Measure capacity outside Servlet threads |
| Dependencies | JDBC pool waits, broker lag, remote I/O latency | Locate bottlenecks outside Tomcat |
| Proxy | Upstream errors, idle disconnects, response latency | Separate edge vs. backend faults |

Not every Tomcat version provides built-in MBeans for **active async contexts** or **WebSocket pending send bytes**; those often require application, proxy, or library instrumentation. Never invent metric names assuming they exist by default.

Across multiple replicas, inspect per-node metrics alongside cluster aggregates. One Pod at 90% busy threads can be masked by a cluster average. Sticky routing for WebSockets can also skew connection distribution and tail latency across Pods.

## 42. Logs, Correlation IDs, and Avoiding Data Exposure

Async callbacks and WebSocket handlers can run on different threads long after the initial request. If tracing/MDC relies solely on `doGet()`'s thread-local, background logs lose correlation.

A well-designed log record can include:

~~~text
timestamp
service / environment / deployment revision
request_id or connection_id (internal, non-sensitive)
path template or endpoint category
lifecycle event: async-start / async-complete / timeout / ws-close
duration_ms / status or close_code
error_category (sanitized)
instance / pod
~~~

Precautions:

- Never log `Authorization`, cookies, session IDs, tokens, private WS payloads, or raw request bodies by default.
- Never put high-cardinality user IDs or request IDs into metric labels; keep fine correlation in traces and logs.
- Clear/restore MDC properly across callbacks and Executors so User A's context never leaks into User B's logs.
- Logging large WS payloads repeatedly creates heavy I/O pressure and leaks business data.
- On client disconnects, `IOException`/`Broken pipe` may be routine; classify rather than paging on every occurrence.
- Heap dumps, JFR recordings, and thread dumps can contain sensitive data: enforce strict access controls and retention.

Stable tests verify correlation IDs across success, timeout, and close paths without asserting brittle log timestamps or thread names.

## 43. Organizing CI Tests by Layer

A practical test pipeline can be structured as:

~~~text
Commit / Pull Request
         |
Unit tests:
  async state machine, auth, input validation
         |
Spring MVC/Servlet slice tests:
  mapping, filters, serialization, asyncDispatch
         |
Real embedded Tomcat integration tests:
  HTTP async + WebSocket loopback, RANDOM_PORT
         |
Staging integration:
  TLS / reverse proxy / DB / broker / auth
         |
Bounded load & fault-injection tests:
  timeouts, disconnects, concurrency, memory
         |
Canary rollout:
  readiness, drain, reconnect and metrics
~~~

Do not force every pull request to run a 20-minute real-database load test. PRs need fast, isolated, deterministic unit/integration suites; reserve stress and resilience tests for scheduled CI, staging, or budgeted release gates.

Anti-flakiness principles:

1. Bind port 0 or Spring Boot `RANDOM_PORT`; never hardcode shared ports.
2. Put timeouts on every `Future.get`, `Latch.await`, HTTP call, and WebSocket close.
3. Clean up sockets, tasks, executors, and test data in `finally` or teardown hooks.
4. Avoid uncontrolled external Internet dependencies.
5. Never use `Thread.sleep` as the primary synchronization mechanism.
6. Isolate state across tests; avoid static registries or shared sessions.
7. Capture logs/metrics on failure with secrets masked.
8. Run CI against the exact production JDK, Tomcat, Boot versions, and packaging.

## 44. Practical Exercise A: Testing `AsyncContext`

**Goal:** Exercise async Servlets across the full Servlet lifecycle over real HTTP.

### Setup

1. Use a lab environment with Spring Boot Servlet on Tomcat or standalone embedded Tomcat with matching JDK/Tomcat versions.
2. Register `AsyncHelloServlet` with async enabled and a sample Filter.
3. Add `/async/gated` backed by a fake dependency / `CountDownLatch` to hold requests deterministically.
4. Enable test logging/metrics for async start, completion, timeout, and errors.
5. Bind loopback only; touch no production data.

### Test Cases

| Case | Action | Expected Result |
|---|---|---|
| A1 | `GET /async/hello` | 200, body `async-ok` |
| A2 | Hold gate, then release | Waits then returns body, completes cleanly |
| A3 | Hold gate past timeout | HTTP outcome matches contract, task cleaned up |
| A4 | Filter `asyncSupported=false` | Fails cleanly and maps error |
| A5 | Switch Filter to `asyncSupported=true` | Async request succeeds |
| A6 | Async dispatch to `/async/render` | Target Servlet invoked |
| A7 | Client disconnects before completion | No leak, no hang |
| A8 | Two requests with distinct IDs | No state cross-talk |
| A9 | `N` waiting requests + 1 fast request | Fast request served within capacity |
| A10 | Stop context while request waits | Graceful/failure outcome per policy |

Record **expected terminal state, actual response, callbacks, cleanup, and elapsed time**. If a test passes HTTP status while pending background tasks keep climbing, it fails reliability.

### Analysis Questions

- Why can the worker thread return to the pool while the client still waits for a response?
- Does Servlet timeout cancel an active JDBC query or remote API call?
- Which scenarios call for `dispatch()` instead of `complete()`?
- Why does a Filter without async support cause `startAsync()` to fail?
- Why must `onStartAsync()` be handled when a new async cycle starts?

## 45. Practical Exercise B: Testing WebSockets

**Goal:** Build a WebSocket echo server on Tomcat and test happy paths, malformed inputs, close codes, and reconnects.

### Setup

1. Use `EchoWebSocketConfiguration` from Section 23.
2. Test with `WebSocketEchoIntegrationTest` from Section 25.
3. Use a staging endpoint behind a valid proxy/tunnel if testing `wss://`.
4. Use test credentials; never pass tokens in query strings or logs.
5. Bound message size, connection counts, and test rate within budget.

### Test Cases

| Case | Input | Assertion |
|---|---|---|
| B1 | Connect, send `hello` | Receives `echo:hello` |
| B2 | Vietnamese Unicode text | Payload preserved intact |
| B3 | Text sent across fragments | Assembled into one message per contract |
| B4 | Payload over size limit | Closed/rejected per policy, no OOM |
| B5 | Client `sendClose(1000)` | Server cleans up session |
| B6 | Network cut without close frame | Client detects abnormal closure |
| B7 | Invalid Origin | Handshake rejected |
| B8 | Missing/invalid authentication | Cannot open protected session |
| B9 | Two independent sessions | No state or message leakage |
| B10 | `N` concurrent senders on one session | Serialized sends or bounded queue policy |
| B11 | Slow consumer | Bounded pending bytes and cleanup |
| B12 | Idle across proxy | Heartbeat, timeout, and reconnect work |
| B13 | Pod redeploy | Client reconnects and re-subscribes |
| B14 | Repeated reconnects with backoff | No retry storm |

Do not treat the browser snippet in Section 26 as automated proof for all these assertions. Use a proper test harness or browser automation verifying outcomes and timeouts.

## 46. Async Servlet and WebSocket Troubleshooting Runbook

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| `startAsync()` throws `IllegalStateException` | Servlet/Filter lacks async support or invalid lifecycle state | `asyncSupported`, dispatch chain |
| HTTP request hangs indefinitely | Missing `complete()`/`dispatch()`, stuck worker/dependency | `AsyncContext`, pending tasks, thread dump |
| Timeout fires yet DB stays busy | Deadline/cancellation not propagated downstream | DB timeout, JDBC pool waits, job cleanup |
| Response body written twice | Success/timeout race | Response ownership, terminal state machine |
| Async dispatch returns 404 | Wrong Context path or Servlet mapping | `dispatch` target, Context |
| Async Filter misses second pass | Missing `DispatcherType.ASYNC` | `FilterRegistrationBean` dispatcher types |
| WebSocket handshake 404 | Wrong path, context, or handler registration | Endpoint map, Boot config, proxy routing |
| Handshake 401/403 | Authentication or Origin policy | Security filter, headers, principal |
| Handshake 502 through ingress | Proxy Upgrade, upstream timeout, or TLS mismatch | Proxy logs, backend Connector |
| WS opens then drops after 60s | Proxy idle timeout / missing heartbeat | Ingress timeout, Ping/Pong |
| WS send fails under concurrent writes | Multiple writers per session | Serialize sends, bounded queue |
| WS memory climbs | Slow client, buffers, state leak | Pending bytes, heap/GC, WS sessions |
| Client observes code 1006 | Abnormal connection drop | TCP/proxy/crash logs; never send 1006 |
| Reconnect duplicates commands | Missing idempotency/deduplication | Message IDs, state store, retry rules |
| Pod shutdown drops WS sessions | Connections cannot migrate across processes | Drain, reconnect, re-subscribe |
| Passes locally, fails in CI | Port collision, timing, shared test state | `RANDOM_PORT`, bounded waits, isolation |
| High Tomcat RPS, slow WS messages | Outbound WS queue or broker latency | App message metrics, queues |

Investigate in order: **client/handshake → proxy/TLS → Tomcat Connector → Servlet/WebSocket endpoint → Executor/buffers/queues → downstream dependencies → application state**. A WebSocket timeout may stem from the proxy before reaching Tomcat; do not reflexively tune `maxThreads`.

## 47. Common Misconceptions

**"Async Servlets use no threads."** False. They free the request thread while waiting, yet callbacks and tasks still require execution capacity.

**"`startAsync` automatically returns HTTP 200."** False. The application must complete the request per lifecycle rules.

**"`setTimeout` cancels all background tasks and JDBC queries."** False. Servlet timeout is distinct from downstream cancellation.

**"Calling both `complete` and `dispatch` is fine."** No. They are mutually exclusive terminal paths requiring explicit state management.

**"MockMvc passing proves Tomcat async I/O works."** False. MockMvc never tests real Connectors or sockets.

**"A successful WebSocket connection means messaging works."** False. You must test frames, message semantics, auth, close handling, and backpressure.

**"Every `onText` callback is a full message."** False. Listeners can receive fragments; check `last`.

**"WebSockets guarantee exactly-once delivery across reconnects."** False. That requires application protocols, acknowledgements, and persistence.

**"Concurrent sends on one session are always thread-safe."** No; serialize writes or use a bounded queue per library/implementation.

**"`1006` is a close code the server sends to clients."** False. It is a reserved local status for abnormal closure, forbidden in close frames.

**"Browser `wss://` means Tomcat handles TLS directly."** No; a proxy often terminates TLS.

**"Graceful shutdown keeps WebSockets open forever."** No; long-lived connections require close and reconnect policies.

## 48. Production Readiness Checklist for Async Servlets and WebSockets

**Architecture and Configuration**

- Pin compatible Tomcat, JDK, Jakarta Servlet/WebSocket versions, Connectors, and Executors.
- Distinguish sync/async HTTP, WebSockets, WebFlux, and HTTP/2 streams across the topology.
- Enable `asyncSupported` on all required Servlets and Filters.
- Implement async timeouts, downstream deadlines, cancellation, and race-safe completion state machines.
- Bound message sizes, pending sends, connections, queues, and buffer memory.
- Enforce TLS, Origin, authentication, and authorization on handshakes and messages.

**Testing**

- Unit test business logic, state transitions, and input validation.
- Run HTTP async integration tests through real Tomcat.
- Run WebSocket handshake, message, and close integration tests over real networking.
- Test timeouts, errors, dispatches, Filters, races, and slow clients.
- Run negative tests for auth, Origin, protocol headers, and payload size limits.
- Test concurrent sends, disconnects, reconnects, and restarts.
- Run end-to-end staging tests through the reverse proxy with `wss://` and production-like TLS.
- Give every test bounded timeouts and cleanup, without touching real production data.

**Operations**

- Monitor active async requests, timeouts, cleanup, and WebSocket sessions, closes, and errors.
- Track worker threads, FDs, CPU, heap/GC, queues, and downstream waits.
- Maintain per-node dashboards and alert on p95/p99, error rates, and resource saturation.
- Configure readiness probes, bounded graceful shutdown, and WS close/reconnect policies.
- Use backoff/jitter on client retries and idempotency keys on commands where needed.
- Never log raw payloads, tokens, or cookies, and never expose JMX/diagnostics publicly.
- Verify canary and rollback deployments with real requests and messages.

## 49. Conclusion

**Testing async Servlets and WebSockets means testing the full lifecycle, not just the final output.** Async Servlets let an HTTP request outlive its initial Servlet thread; the hard parts are `AsyncContext`, timeouts, errors, dispatches, completion, and races with client disconnects. WebSockets enable long-lived bidirectional communication; the hard parts are handshakes, message fragmentation, close semantics, concurrent writes, backpressure, security, and reconnects.

A reliable strategy pairs unit tests and `MockMvc` (where appropriate) with **real-Tomcat integration tests** for HTTP async and WebSockets using controllable fake dependencies, bounded timeouts, and post-test cleanup. Moving toward production, measure tail latency, worker/buffer/queue pressure, TLS/proxy behavior, readiness, and graceful draining. Success is not merely an HTTP `200` or one echoed message: it is evidence that **the system handles successes, failures, concurrency, disconnects, and instance replacements cleanly** without leaking resources or corrupting business state.
