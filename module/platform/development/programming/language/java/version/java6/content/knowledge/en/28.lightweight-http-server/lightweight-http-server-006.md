# Lightweight HTTP Server: Filter and Separating Shared Logic

## Lesson Objectives

In Java, the standard module **`jdk.httpserver`** provides `com.sun.net.httpserver.HttpServer`, a minimal HTTP server suited for learning examples, internal tools, test fixtures, and services with well-defined requirements. When managing multiple endpoints, concerns such as **request IDs, authentication, method checking, response headers, logging, metrics, and request limits** easily get duplicated across many `HttpHandler` implementations. This causes code duplication, inconsistent security boundaries, and widespread edits whenever policies change.

**`Filter`** helps separate **cross-cutting concerns** from handlers, letting you process requests **before** and observe responses **after** business logic. Filters are arranged into a **chain attached to an `HttpContext`**.

~~~text
Incoming HTTP request
          │
          ▼
HttpServer selects HttpContext by request path
          │
          ▼
Filter A: metadata/observability (before)
          │
          ▼
Filter B: requestId/tracing (before)
          │
          ▼
Filter C: authentication → 401 if failed
          │
          ▼
Filter D: HTTP method   → 405 if failed
          │
          ▼
HttpHandler: endpoint business logic → response
          │
          ▼
Control returns in reverse: D → C → B → A (after)
          │
          ▼
HTTP response to client
~~~

After this lesson, you will be able to:

1. Distinguish **`HttpServer`**, **`HttpContext`**, **`HttpHandler`**, **`HttpExchange`**, **`Filter`**, and **`Filter.Chain`**.
2. Understand **chain-of-responsibility** in `Filter.doFilter(exchange, chain)` and the effect of calling or omitting `chain.doFilter(exchange)`.
3. Add filters in order to `HttpContext.getFilters()`, understanding that **before** and **after** run in opposite directions.
4. Use **`Filter.beforeHandler(...)`**, **`Filter.afterHandler(...)`**, and know when **`Filter.adaptRequest(...)`** applies (APIs still supported in Java 17+).
5. Write a **custom `Filter`** when you need to return 401/403/405, short-circuit the chain, or use `try/finally` for metrics and cleanup.
6. Share per-request metadata via **`HttpExchange.setAttribute/getAttribute`** instead of globals or non-thread-safe instance fields.
7. Separate shared HTTP infrastructure logic from domain/service logic, attach filters to the right **`HttpContext`**, and avoid confusing context filters with global middleware.
8. Properly manage **response headers/body, byte-counted Content-Length, `exchange.close`, request bodies, executors, and shutdown**.
9. Understand the limits of **longest-prefix matching**, 401 vs. 403 vs. 405, committed responses, auth, CORS, TLS, and input bounds.
10. Run a standalone **Java 17+ example** on loopback using `HttpServer` and `java.net.http.HttpClient`, matching 9 lines of test output: 200, 401, 405, 404, health 200, and the audit chain.
11. Build unit/integration tests for short-circuiting, ordering, concurrency, exception paths, and I/O resources.
12. Spot anti-patterns: duplicate handlers, logging credentials, sending responses twice, swallowing `IOException`, and retaining `HttpExchange` beyond a request's lifecycle.

**Current Version Note:** `Filter`, `HttpServer`, and `HttpExchange` are standard APIs in the **`jdk.httpserver`** module still present in Java SE/JDK 17 and 26. `Filter.beforeHandler`, `Filter.afterHandler`, and `Filter.adaptRequest` were introduced in Java 17. Examples were compiled on **OpenJDK 24.0.2** with `javac --release 17`. Do not use Servlet Filters or deprecated APIs.

---

## 1. Why Use Filter Instead of Putting Everything in HttpHandler?

### 1.1. The Problem of Overloaded Handlers

Suppose three endpoints all require an API key and a request ID:

~~~text
GET /api/orders
GET /api/customers
GET /api/products
~~~

An error-prone approach:

~~~java
// ILLUSTRATIVE FRAGMENT — not standalone runnable source.
void handleOrders(HttpExchange exchange) throws IOException {
    // validate API key
    // validate request method
    // generate request ID
    // set response headers
    // write access log and duration
    // query orders then send response
}
~~~

If every handler repeats the first six steps, a single new handler forgetting auth opens a vulnerability. Changing policy from GET-only to GET+HEAD requires editing multiple places. Accidentally logging the `Authorization` header spreads risk across every endpoint.

A clean separation of responsibilities:

| Component | Should Handle | Should Avoid |
| --- | --- | --- |
| `HttpServer` | Bind address/port, dispatch, server lifecycle | Domain validation, per-resource authorization rules |
| `HttpContext` | Path + handler + filter list mapping | Rolling custom route params/framework |
| `HttpHandler` | Read specific inputs, call service, build endpoint response | Copy/pasting shared tracing/auth/logging |
| `Filter` | Cross-cutting request/response policies | Entire order or payment business processing |
| `Filter.Chain` | Invoke next filter/handler | Arbitrarily invoking the handler multiple times |
| `HttpExchange` | Request method, URI, headers/body, attributes, response | Retaining across subsequent requests |
| Service/domain | Business rules and business authorization | Direct coupling to HTTP implementation when unnecessary |

**Rule of thumb:** put a concern in a `Filter` if it genuinely applies across multiple handlers and does not depend deeply on one specific use case. Put business invariants in the service/domain layer. Put endpoint request/response translation in the handler.

### 1.2. Filter Is a Chain, Not a Static Decorator

`Filter` supports both **pre-processing** and **post-processing**. It differs from simply calling a utility method before a handler starts.

~~~text
Filter A: pre
  Filter B: pre
    Filter C: pre
      HttpHandler.handle()
    Filter C: post
  Filter B: post
Filter A: post
~~~

If Filter B rejects the request and **does not invoke the chain**, Filter C and the handler **do not run**. However, Filter A still runs its post-processing after its chain call returns, because A wrapped B. This is very useful for logging status codes of rejected requests.

---

## 2. `Filter` and `Filter.Chain` API

### 2.1. Imports and Declaration

~~~java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
~~~

`Filter` is an **abstract class**. Custom subclasses must override **`description()`** and **`doFilter(HttpExchange, Filter.Chain)`**.

~~~java
// ILLUSTRATIVE FRAGMENT — minimal class.
public final class SampleFilter extends Filter {
    @Override
    public String description() {
        return "An example filter";
    }

    @Override
    public void doFilter(HttpExchange exchange, Filter.Chain chain)
            throws IOException {
        // Pre-processing before:
        chain.doFilter(exchange);
        // Post-processing after:
    }
}
~~~

A filter can:

- Read request headers/method/path.
- Add/modify response headers **before the response starts**.
- Store metadata via `exchange.setAttribute`.
- Wrap request/response streams via `exchange.setStreams` when truly necessary.
- Call `chain.doFilter(exchange)` to continue processing.
- Skip calling the chain and **complete the response itself** when rejecting a request.

**`Filter.Chain.doFilter(exchange)`** invokes the next Filter or the final handler. It can throw **`IOException`**. Per the Javadoc, an `IOException` thrown from the chain must be rethrown if caught by a filter; never silently swallow I/O errors.

### 2.2. Filter Ordering

~~~java
// ILLUSTRATIVE FRAGMENT: ctx is an already-created HttpContext.
ctx.getFilters().add(new FilterA());
ctx.getFilters().add(new FilterB());
ctx.getFilters().add(new FilterC());
~~~

Assuming every filter has a before section and an after section:

~~~text
A.before
B.before
C.before
handler
C.after
B.after
A.after
~~~

Therefore **registration order** is part of your security and observability behavior. If auth runs before tracing, requests blocked by auth will lack a tracing-generated request ID. If a status observer sits outermost, it observes normal returns even for requests short-circuited by inner filters.

### 2.3. When to Short-Circuit

~~~java
// ILLUSTRATIVE FRAGMENT inside doFilter — respond is a helper that sends a response.
if (!isAllowed(exchange)) {
    respond(exchange, 403, "forbidden");
    return; // Do not call chain.doFilter.
}
chain.doFilter(exchange);
~~~

If a Filter does not call the chain, it **must send an appropriate response** or terminate the exchange per error policy. Simply returning without sending anything can leave the client waiting until timeout.

**Do not call `chain` twice** on the same `HttpExchange` to "re-check": the handler may already have read the request body, sent the response, written to a database, or emitted an event. Executing it a second time can cause duplicate side effects and double-send errors.

### 2.4. IOException and Cleanup

~~~java
// ILLUSTRATIVE FRAGMENT inside doFilter.
long start = System.nanoTime();
try {
    chain.doFilter(exchange);
} finally {
    long elapsedNanos = System.nanoTime() - start;
    // Record metrics safely; do not alter an already-sent response.
}
~~~

`finally` executes whether `chain.doFilter` returns normally or throws an exception. However, if code inside `finally` throws another exception, it can mask the original one. Logging and metrics code should be fault-tolerant, resource-bounded, and avoid corrupting the response.

---

## 3. Three Useful Filter Factory Methods in Java 17+

### 3.1. `Filter.beforeHandler(...)`

~~~java
Filter headerFilter = Filter.beforeHandler(
        "Set response metadata",
        exchange -> exchange.getResponseHeaders().set(
                "X-App-Version", "1"));

ctx.getFilters().add(headerFilter);
~~~

`beforeHandler` executes a `Consumer<HttpExchange>` **before calling the next filter/handler**. It works well for setting headers, storing attributes, or handling metadata without sending a separate response.

**Do not send a response or short-circuit authentication in `beforeHandler`** because this filter type is designed to **continue calling the chain**. The `Consumer` also does not declare checked `IOException`, so a custom `Filter` is more suitable when I/O and short-circuiting are required.

### 3.2. `Filter.afterHandler(...)`

~~~java
Filter statusObserver = Filter.afterHandler(
        "Observe response status",
        exchange -> System.out.println(
                "status=" + exchange.getResponseCode()));

ctx.getFilters().add(statusObserver);
~~~

The operation runs **after the next filter or handler has returned**. By then, response headers/body are usually already sent; use it to **observe status or exchange attributes**, not to try adding response headers or changing the HTTP status.

If two after-filters are registered:

~~~text
Registered: afterA, afterB
Execution:  handler → afterB → afterA
~~~

**Do not confuse `afterHandler` with a `finally` block guaranteed to run when the inner chain throws an exception.** The API specifies the operation runs after the chain completes normally. To record metrics on exception paths too, use a custom `Filter` with `try/finally`.

### 3.3. `Filter.adaptRequest(...)`

~~~java
Filter addFoo = Filter.adaptRequest(
        "Add a harmless internal header",
        request -> request.with("Foo", java.util.List.of("Bar")));

ctx.getFilters().add(addFoo);
~~~

`adaptRequest` creates a pre-processing filter that can inspect/adapt the request view passed downstream. It **does not authenticate identity**. Never use it to inject a fake `X-User` and assume the client is authenticated.

If you only need request-local metadata, **`exchange.setAttribute`** is usually preferable to altering the request header view. Adapt requests only when protocol/architecture clearly demands it and without creating confusion over what the client actually sent.

### 3.4. Which Helper Should You Choose?

| Problem | Solution |
| --- | --- |
| Set `X-Application` header before handler | `beforeHandler` |
| Log status after handler | `afterHandler` |
| Adapt the request view | `adaptRequest` |
| Return 401/403 when unauthorized | **Custom Filter** |
| Return 405 and `Allow` for wrong method | **Custom Filter** |
| Measure duration on success/error via `finally` | **Custom Filter** |
| Wrap body stream / count bytes | **Custom Filter** |
| Attach `requestId` to exchange | `beforeHandler` or custom `Filter` |
| Validate business rules | **Domain/service**, do not cram into filters |

---

## 4. Separating Concerns: Tracing, Auth, Method, Response Helper

### 4.1. Tracing and Attributes

~~~java
// ILLUSTRATIVE FRAGMENT inside custom Filter:
String traceId = "req-" + idGenerator.incrementAndGet();
exchange.setAttribute("app.requestId", traceId);
exchange.getResponseHeaders().set("X-Request-Id", traceId);
chain.doFilter(exchange);

// ILLUSTRATIVE FRAGMENT inside handler:
String requestId = (String) exchange.getAttribute("app.requestId");
~~~

`exchange.setAttribute` stores data bound to **one exchange**, avoiding race conditions across requests. If a filter is shared across contexts/threads, **do not store `requestId` in a mutable instance field of the Filter**.

In production, `req-1` is insufficient because it collides across server restarts or multiple instances. Use a proper correlation ID / trace context format with anti-injection/anti-guessing rules, and never blindly trust raw IDs sent by clients.

### 4.2. Auth Filter

A custom `Filter` can inspect a header/identity and then:

~~~text
If credentials are invalid:
    sendResponseHeaders(401, ...)
    write/close body
    return (do not invoke chain)
If valid:
    setAttribute(verified identity, ...)
    chain.doFilter(exchange)
~~~

This is **authentication**, not necessarily **authorization**. A valid token belonging to customer A does not grant permission to view customer B's orders; the service/handler must still enforce resource ownership, tenant, role, and business policies.

### 4.3. Method Policy Filter

If a context accepts only GET:

~~~java
// ILLUSTRATIVE FRAGMENT inside doFilter.
if (!"GET".equals(exchange.getRequestMethod())) {
    exchange.getResponseHeaders().set("Allow", "GET");
    respond(exchange, 405, "method-not-allowed");
    return;
}
chain.doFilter(exchange);
~~~

HTTP methods are case-sensitive per protocol. If HEAD/OPTIONS/CORS preflight is required, design explicit policies rather than arbitrarily sending a body for HEAD or accidentally blocking OPTIONS.

### 4.4. Shared Response Helper

~~~java
// ILLUSTRATIVE FRAGMENT requiring imports HttpExchange, IOException,
// OutputStream, and StandardCharsets.
static void respond(HttpExchange exchange, int status, String text)
        throws IOException {
    byte[] payload = text.getBytes(StandardCharsets.UTF_8);
    try (exchange) {
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=UTF-8");
        exchange.sendResponseHeaders(status, payload.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(payload);
        }
    }
}
~~~

In `sendResponseHeaders`, `responseLength > 0` specifies a fixed body **byte** count, and you must write that **exact** number of bytes. `responseLength == 0` selects chunked response; `-1` means no body. **Never pass `String.length()` for accented UTF-8 or emoji**.

Closing `OutputStream` also closes the request `InputStream` if still open. However, if the body was not sufficiently consumed, the TCP connection may not be reused. Applications must enforce body-size/time limits and sound drain/abort policies.

### 4.5. Standard Status Codes

| Status | Situation | Notes |
| --- | --- | --- |
| 200 | Success, returns content | Matching method/body/encoding |
| 401 | Unauthenticated | Standard auth schemes need appropriate challenge headers |
| 403 | Authenticated identity lacks permission | Avoid leaking sensitive details |
| 404 | Route/resource not found | Visibility policies may apply |
| 405 | HTTP method not allowed | Attach accurate `Allow` for the resource |
| 413 | Request body too large | Size enforcement before/during streaming |
| 429 | Rate limiting | Needs proper quotas and retry policy |
| 500 | Internal failure | Can only be sent before response has started |
| 503 | Service unavailable | Do not use by default for every exception |

In the demo, 401/405/404 are short-circuits and exact route guards, not a full authentication framework. Never take a raw exception message and send it to the client if it could contain tokens or PII.

---

## 5. Filters Attach Only to an HttpContext, and Context Paths Are Not Exact Routes

### 5.1. Each Context Has Its Own Filter List

~~~java
// ILLUSTRATIVE FRAGMENT.
HttpContext orders = server.createContext("/api/orders", ordersHandler);
orders.getFilters().addAll(apiFilters);

HttpContext health = server.createContext("/health", healthHandler);
// No apiFilters; health does not pass through API auth/tracing.
~~~

This is an important behavior: **a Filter does not automatically run for the entire `HttpServer`**. A new endpoint that forgets to attach the auth filter will remain unprotected. Use a shared helper to configure contexts or audit the list of contexts and filters in tests.

You can attach the same filter instance to multiple contexts if the filter is **thread-safe**, though immutable configuration with no per-request state in instance fields is best.

### 5.2. Longest Matching Literal Prefix

Per `HttpServer` documentation, paths are selected by **longest matching literal prefix**, case-sensitively, without a flexible route matcher like many web frameworks.

~~~text
Context = /api/hello

GET /api/hello          → matches
GET /api/hello/extra    → prefix match
GET /api/helloXYZ       → prefix match
GET /API/hello          → does not match due to case
~~~

If the handler is meant only for `/api/hello`:

~~~java
// ILLUSTRATIVE FRAGMENT.
if (!"/api/hello".equals(exchange.getRequestURI().getPath())) {
    respond(exchange, 404, "not-found");
    return;
}
~~~

**This is a simple path check for the demo**, not a replacement for security-grade path canonicalization. With reverse proxies, percent encoding, decoded paths, `getRawPath()`, and normalization, maintain a consistent policy to avoid bypasses or route confusion.

### 5.3. Reusing Filters and Concurrency

~~~java
// ILLUSTRATIVE FRAGMENT.
Filter commonTrace = new TraceFilter();
orders.getFilters().add(commonTrace);
customers.getFilters().add(commonTrace);
~~~

If a filter uses `AtomicLong`, thread-safe metrics, or immutable settings, it can be shared safely. If it stores a `StringBuilder` field and appends request IDs across threads, races and data corruption occur.

**Recommendation:** keep all request-local data in local variables/attributes; never write to static fields, unsynchronized shared mutable lists, or `ThreadLocal` without explicit cleanup. Test concurrent requests.

### 5.4. Register Before `server.start()`

~~~java
HttpServer server = HttpServer.create(address, backlog);
HttpContext api = server.createContext("/api/hello", handler);
api.getFilters().addAll(filters);
server.setExecutor(executor);
server.start();
~~~

Registering filters and configuration **before starting** keeps the configuration deterministic. Do not mutate filter lists arbitrarily while multiple threads are serving requests. If dynamic policy updates are required, design thread-safe immutable snapshots or hot reloads.

---

## 6. Complete Java 17+ Program: 5 Requests and an Ordered Chain

File **`HttpFilterSharedLogicDemo.java`** contains the entire program. It:

1. Creates an `HttpServer` on **`127.0.0.1:0`** (loopback only; OS picks an ephemeral port).
2. Uses `Executors.newFixedThreadPool(2)` for a deterministic executor.
3. Registers context `/api/hello` and **5 filters**: `Filter.afterHandler`, `Filter.beforeHandler`, `TraceFilter`, `DemoAuthFilter`, `GetOnlyFilter`.
4. Registers `/health` without the API filters.
5. Sends 5 sequential HTTP requests using `HttpClient`.
6. Prints response codes, bodies, trace IDs, `Allow` header, `beforeHandler` header, and the audit sequence.
7. Calls `server.stop(0)` and shuts down the executor in `finally`.
8. Requires no dependencies outside the JDK and opens no public listener.

**Warning:** `DEMO_KEY` is a dummy string used solely in this loopback integration demo. This is **not a production authentication system**, as hardcoded keys and plain HTTP are unsafe on a network. Real systems require TLS/trusted proxies, an authentication provider, key rotation, quotas, and security reviews.

### 6.1. Single Source File: HttpFilterSharedLogicDemo.java

~~~java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpFilterSharedLogicDemo {
    private static final String DEMO_KEY = "local-demo-only";
    private static final AtomicInteger IDS = new AtomicInteger();
    private static final List<String> EVENTS = new CopyOnWriteArrayList<>();

    private static void respond(HttpExchange exchange, int status, String message)
            throws IOException {
        byte[] data = message.getBytes(StandardCharsets.UTF_8);
        try (exchange) {
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(status, data.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(data);
            }
        }
    }

    static final class TraceFilter extends Filter {
        @Override
        public String description() {
            return "Per-request trace ID and around-chain observation";
        }

        @Override
        public void doFilter(HttpExchange exchange, Chain chain)
                throws IOException {
            String requestId = "req-" + IDS.incrementAndGet();
            exchange.setAttribute("requestId", requestId);
            exchange.getResponseHeaders().set("X-Request-Id", requestId);
            EVENTS.add("trace-enter");
            try {
                chain.doFilter(exchange);
            } finally {
                EVENTS.add("trace-exit");
            }
        }
    }

    static final class DemoAuthFilter extends Filter {
        @Override
        public String description() {
            return "Example local-only API key check";
        }

        @Override
        public void doFilter(HttpExchange exchange, Chain chain)
                throws IOException {
            if (!DEMO_KEY.equals(
                    exchange.getRequestHeaders().getFirst("X-Demo-Key"))) {
                EVENTS.add("auth-denied");
                respond(exchange, 401, "unauthorized");
                return; // No chain.doFilter: handler never runs.
            }
            EVENTS.add("auth-allowed");
            chain.doFilter(exchange);
        }
    }

    static final class GetOnlyFilter extends Filter {
        @Override
        public String description() {
            return "Shared GET-only request policy";
        }

        @Override
        public void doFilter(HttpExchange exchange, Chain chain)
                throws IOException {
            if (!"GET".equals(exchange.getRequestMethod())) {
                EVENTS.add("method-denied");
                exchange.getResponseHeaders().set("Allow", "GET");
                respond(exchange, 405, "method-not-allowed");
                return;
            }
            EVENTS.add("method-allowed");
            chain.doFilter(exchange);
        }
    }

    private static HttpResponse<String> call(
            HttpClient client, String url, String method, boolean authorized)
            throws Exception {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create(url))
                .timeout(java.time.Duration.ofSeconds(3));
        if (authorized) {
            request.header("X-Demo-Key", DEMO_KEY);
        }
        if ("POST".equals(method)) {
            request.POST(HttpRequest.BodyPublishers.noBody());
        } else {
            request.GET();
        }
        return client.send(request.build(),
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
    }

    private static String requestId(HttpResponse<String> response) {
        return response.headers().firstValue("X-Request-Id").orElse("none");
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        server.setExecutor(executor);
        try {
            HttpContext api = server.createContext("/api/hello", exchange -> {
                if (!"/api/hello".equals(exchange.getRequestURI().getPath())) {
                    EVENTS.add("path-denied");
                    respond(exchange, 404, "not-found");
                    return;
                }
                EVENTS.add("handler");
                respond(exchange, 200,
                        "hello:" + exchange.getAttribute("requestId"));
            });

            // Filters run in list order; after-handler callbacks run
            // on the way back through the nested chain.
            api.getFilters().add(Filter.afterHandler(
                    "Observe final status after handler",
                    ex -> EVENTS.add("after:" + ex.getResponseCode())));
            api.getFilters().add(Filter.beforeHandler(
                    "Set shared response header before handling",
                    ex -> {
                        ex.getResponseHeaders().set("X-Mode", "filtered");
                        EVENTS.add("before");
                    }));
            api.getFilters().addAll(List.of(
                    new TraceFilter(),
                    new DemoAuthFilter(),
                    new GetOnlyFilter()));

            // A distinct context with no API filters.
            server.createContext("/health",
                    exchange -> respond(exchange, 200, "ok"));
            server.start();

            String base = "http://127.0.0.1:" + server.getAddress().getPort();
            HttpClient client = HttpClient.newHttpClient();
            HttpResponse<String> ok = call(
                    client, base + "/api/hello", "GET", true);
            HttpResponse<String> denied = call(
                    client, base + "/api/hello", "GET", false);
            HttpResponse<String> wrongMethod = call(
                    client, base + "/api/hello", "POST", true);
            HttpResponse<String> extraPath = call(
                    client, base + "/api/hello/extra", "GET", true);
            HttpResponse<String> health = call(
                    client, base + "/health", "GET", false);

            System.out.println("ok=" + ok.statusCode()
                    + ":" + ok.body() + ":" + requestId(ok));
            System.out.println("unauthorized=" + denied.statusCode()
                    + ":" + denied.body() + ":" + requestId(denied));
            System.out.println("wrongMethod=" + wrongMethod.statusCode()
                    + ":" + wrongMethod.body() + ":" + requestId(wrongMethod));
            System.out.println("allow=" + wrongMethod.headers()
                    .firstValue("Allow").orElse("missing"));
            System.out.println("prefixMismatch=" + extraPath.statusCode()
                    + ":" + extraPath.body() + ":" + requestId(extraPath));
            System.out.println("health=" + health.statusCode()
                    + ":" + health.body() + ":" + requestId(health));
            System.out.println("filteredHeader=" + ok.headers()
                    .firstValue("X-Mode").orElse("missing"));
            System.out.println("requestsWithTrace=" + IDS.get());
            System.out.println("events=" + String.join("|", EVENTS));
        } finally {
            server.stop(0);
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

### 6.2. Compiling and Running

Save the source under the exact name **`HttpFilterSharedLogicDemo.java`**, using JDK 17+:

~~~bash
javac -encoding UTF-8 --release 17 --add-modules jdk.httpserver HttpFilterSharedLogicDemo.java
java --add-modules jdk.httpserver HttpFilterSharedLogicDemo
~~~

`jdk.httpserver` is a currently supported JDK module. `--add-modules jdk.httpserver` states the requirement explicitly rather than relying on default module resolution. In a project with `module-info.java`, declare `requires jdk.httpserver;` and `requires java.net.http;` when using `HttpClient`.

The program binds loopback only and sends internal requests to itself; an ephemeral port is used so it runs even when ports 8000/8080 are occupied. In a sandbox forbidding loopback sockets, the app may fail due to network policy, not a Filter logic bug.

### 6.3. Exact Verified Stdout

~~~text
ok=200:hello:req-1:req-1
unauthorized=401:unauthorized:req-2
wrongMethod=405:method-not-allowed:req-3
allow=GET
prefixMismatch=404:not-found:req-4
health=200:ok:none
filteredHeader=filtered
requestsWithTrace=4
events=before|trace-enter|auth-allowed|method-allowed|handler|trace-exit|after:200|before|trace-enter|auth-denied|trace-exit|after:401|before|trace-enter|auth-allowed|method-denied|trace-exit|after:405|before|trace-enter|auth-allowed|method-allowed|path-denied|trace-exit|after:404
~~~

**Compiled and executed on OpenJDK 24.0.2 with `--release 17`, matching all 9 lines exactly.** Requests are sent sequentially so the audit sequence is deterministic; the thread-safe list and counter are for demonstration only, not a production observability backend.

### 6.4. Reading Each Request

**GET with key:** `ok=200:hello:req-1:req-1` means the handler read `requestId=req-1` from the attribute, the response had `X-Request-Id: req-1`, and auth/method checks passed.

**GET missing key:** `unauthorized=401:unauthorized:req-2` means the auth filter sent the response and **did not invoke the chain**. Neither the method filter nor the handler ran, though the outer tracing filter still recorded exit and `afterHandler` still observed the status.

**POST with key:** `wrongMethod=405:method-not-allowed:req-3` with `allow=GET`, meaning the method filter rejected the request before the handler.

**GET `/api/hello/extra`:** `prefixMismatch=404:not-found:req-4` shows `HttpServer` prefix dispatch reached the handler, where the exact-path guard caught the invalid path.

**GET `/health`:** `health=200:ok:none`, meaning there is no `X-Request-Id` from the API filter because it belongs to a separate context.

**Audit:** every request through the API executes `before → trace-enter` and then `trace-exit → after:status`. The handler runs only when both auth and method pass, demonstrating proper short-circuit semantics.

### 6.5. Why Not Use `afterHandler` to Set `X-Mode`?

`Filter.afterHandler` executes after the handler has already sent the response. Setting a header then may fail to be transmitted or throw depending on state. Thus **`Filter.beforeHandler` is the right place to set response headers**. `afterHandler` only reads status and gathers metrics.

### 6.6. Why Not Store `requestId` in a Filter Field?

A `Filter` serves many requests and can execute on multiple threads. An instance field like `String currentRequestId` would be overwritten by other requests; handlers could read the wrong ID. `exchange.setAttribute` is the right place for request-local metadata, while `AtomicInteger` merely illustrates synchronized ID generation. In production, use an ID scheme aligned with your trace/correlation policy.

---

## 7. HTTP Response Lifecycle and Error Handling

### 7.1. Response Headers Must Come Before `sendResponseHeaders`

~~~text
Filter pre-processing
    │
    ├── exchange.getResponseHeaders().set(...)
    │
    ▼
Handler (or short-circuiting Filter)
    │
    ├── exchange.sendResponseHeaders(status, length)
    │
    ├── exchange.getResponseBody().write(...)
    │
    └── close response body/exchange
    │
    ▼
Post-processing observes outcome only
~~~

`sendResponseHeaders(int,long)` must be called **before** obtaining `getResponseBody()`. For fixed-length bodies, you must write the exact byte count or the stream may throw `IOException` and abort the connection. You cannot send a second response after the first response's status headers have already been sent.

### 7.2. Closing the Request Body

`HttpExchange.close()` ends the exchange by closing the request `InputStream` and response `OutputStream`. If the response stream closes first, the request `InputStream` is also closed if still open. However, **consuming the request body is recommended if you want to reuse keep-alive connections**; if a filter rejects a request with a huge upload, do not read endlessly just to keep the connection alive—enforce quotas, timeouts, and an appropriate abort policy.

### 7.3. Error Boundary and `getResponseCode()`

`exchange.getResponseCode()` returns the status if already set, or **-1** if not yet set. If a handler throws before sending headers, an error-handling filter can consider returning 500 when safe. If headers/body were partially sent, **do not attempt to send status 500 a second time**; close the exchange, log redacted diagnostics, and let the client handle the network/partial-response failure.

### 7.4. `Filter.afterHandler` Is Not an Exception Resolver

A status observer **does not automatically turn exceptions into HTTP responses**. For centralized error handling, a custom filter/error boundary must define:

- Which exceptions map to 4xx/5xx.
- Whether response headers have already been sent.
- Whether reading/writing bodies is safe.
- Whether an error ID is preserved/returned.
- How `IOException` and cleanup failures are preserved.
- Avoiding duplicate logging across layers.

`try/finally` for metrics is suitable on both success and error paths, provided the `finally` block itself does not throw new errors.

---

## 8. Server Lifecycle and Executor

### 8.1. Why Is an Executor Needed?

`HttpServer.setExecutor(Executor)` controls the task runner executing requests. If unconfigured, the JDK uses a default executor that is not automatically suited for every workload. The demo uses:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
server.setExecutor(executor);
~~~

Bound concurrency to match CPU/I/O workloads, and define queue capacity/backpressure, timeouts, and resource limits. A `newFixedThreadPool` has an **unbounded queue in its standard constructor**, so capping threads alone **is not enough to prevent overload**; in production, consider a bounded executor or admission control.

### 8.2. Proper Shutdown

~~~java
try {
    server.start();
    // process or test requests.
} finally {
    server.stop(0);
    executor.shutdown();
}
~~~

`stop(0)` stops immediately per server mechanics; for graceful draining, choose an appropriate delay and operational protocol. The demo includes `awaitTermination` and a `shutdownNow` fallback. Never treat an immediate-stop code sample as proof of system-wide graceful shutdown.

### 8.3. Auth State and Shared Instances

Never retain `HttpExchange`, request body streams, mutable response state, or client secrets in long-lived singleton services. When a request completes, resources must be freed. Filters can be shared across contexts if they have no per-request mutable fields and only thread-safe dependencies.

---

## 9. Request/Response Security in Current Context

### 9.1. Localhost Demonstration Is Not Production Auth

`X-Demo-Key` uses a key hardcoded in source over unencrypted HTTP, acceptable only because the server binds loopback with dummy data for learning. **Never deploy that code directly to a public interface.**

For production:

- Use **TLS** directly via `HttpsServer` or a trusted reverse proxy/TLS termination with network restrictions.
- Choose a managed and reviewed auth scheme; never compare hardcoded plaintext keys in code.
- Secrets need proper storage, access controls, rotation, lifecycle, and must never be logged.
- Authentication does not replace per-tenant/resource/role authorization.
- When comparing shared secrets, consider timing-safe verification and validation behavior matching your threat model.
- Rate limits and request body/header limits to defend against DoS.
- Use safe request IDs/trace contexts; do not trust unvalidated client headers.
- Return safe error responses without dumping stack traces or PII.

### 9.2. CORS and OPTIONS

If browsers call an API cross-origin, establish policies for **Origin, Access-Control-Allow-Methods, Access-Control-Allow-Headers, credentials, and OPTIONS preflight**. Never just add `Access-Control-Allow-Origin: *` and treat it as authentication. For requests with credentials, wildcard is not a valid substitute for an origin allowlist. CORS controls browser sharing, **never replacing auth**.

### 9.3. Request Body Limits via Filter

`HttpExchange.setStreams(InputStream, OutputStream)` allows wrapping streams to count bytes or enforce input limits. When implementing this:

- Do not read the entire body in the filter and expect the handler to read it again.
- Cap actual bytes read, rather than trusting `Content-Length` alone (consider chunked encoding).
- Cap decompressed data if `Content-Encoding` is accepted.
- Use timeouts and cancellation.
- Close streams with clear ownership.
- Never log raw request bodies containing secrets.
- Do not arbitrarily tamper with `Content-Length`/chunked framing.

This demonstration does not use `setStreams` because GET requests have no body; follow-on exercises cover building and testing a bounded stream wrapper.

### 9.4. Do Not Trust Exact Route Matches from Prefixes

Context `/api/hello` can capture `/api/helloXYZ`; paths also involve percent encoding, Unicode, proxy rewrites, and path normalization. Real applications need consistent canonical routing rules or a suitable router/framework. When security policies depend on paths, test both raw and decoded paths against non-standard inputs.

### 9.5. Health Endpoint

`/health` has no API filters in the demo to demonstrate context isolation. In production, liveness/readiness probes may be exposed to orchestrators/trusted networks; return minimal status only, with no secrets, backend configuration, or stack traces.

---

## 10. Testing Filters Properly

### 10.1. Behavior Test Matrix

| Scenario | Expectation | Additional Checks |
| --- | --- | --- |
| Authorized GET exact path | 200 | Handler runs once, `requestId` present |
| Unauthorized GET exact path | 401 | Handler does not run |
| Authorized POST exact path | 405 | `Allow: GET`, handler does not run |
| Unauthorized POST exact path | 401 per demo order | Method filter is not invoked |
| Authorized GET `/api/hello/extra` | 404 | Context prefix matches but exact guard rejects |
| Unauthenticated GET `/health` | 200 | No API trace header |
| GET `/API/hello` | Does not match context | Case-sensitive match |
| GET `/api/helloXYZ` | Prefix matches then 404 | Exact path guard |
| GET with Unicode response | 200 | `Content-Length` matches byte count |
| Concurrent requests | Isolated `requestId` | No shared request-local state |
| Inner handler throws `IOException` | Propagates | Cleanup/metrics policy runs |
| Client disconnects while writing body | I/O error | Does not send response twice |
| Oversized request body | Rejected per policy | No OOM |
| Request with bad token header | 401 | Token is not logged |
| Error mid-response after starting | Connection/partial outcome | Does not alter already-sent status |

The first five rows correspond to scenarios executed in the demo; the remaining rows are **recommended QA extensions**, not already-executed results.

### 10.2. Unit Testing Chains and Socket Integration Tests

**Unit tests** can pass a fake handler in `Filter.Chain` and a test double `HttpExchange` to assert chain invocation counts, short-circuiting, attributes, and exceptions. However, mocks easily miss HTTP socket/body lifecycles. **Integration tests** using loopback `HttpServer` + `HttpClient` as in the demo verify statuses, headers, and responses on the real JDK implementation.

### 10.3. Verifying the Audit Sequence

Successful request:

~~~text
before → trace-enter → auth-allowed → method-allowed
       → handler → trace-exit → after:200
~~~

Missing key:

~~~text
before → trace-enter → auth-denied
       → trace-exit → after:401
~~~

Wrong method:

~~~text
before → trace-enter → auth-allowed → method-denied
       → trace-exit → after:405
~~~

These sequences confirm **the handler is not called** when a filter blocks. Testing only status 401 is insufficient if a handler still quietly executes side effects due to code slipping through.

### 10.4. Testing Errors and Leaks

Simulate these scenarios:

- Handler throws `IOException` before headers; verify trace cleanup.
- Handler throws after headers; verify no second response is sent.
- `OutputStream` fails mid-write.
- Client cancels connection or times out.
- Repeated API key headers / oversized lengths.
- Concurrent requests and long-running handlers.
- Server stops while requests are active.
- POST with huge body blocked by auth.
- Provider/OS fails to bind port.
- Filter accidentally swallows `IOException`.
- New context forgets to attach auth filter.

**Do not run disk-filling or DoS tests against production**; use isolated test environments.

---

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Copy/pasting auth/tracing into every handler | Inconsistent, easy to forget | Shared `Filter` |
| Blocking custom filter still calls chain | Handler still runs, side effects occur | `respond` + `return` |
| Blocking custom filter neither calls chain nor responds | Client hangs/times out | Short-circuit must finish the exchange |
| Calling `chain` twice | Duplicate execution/response | Call once when allowed |
| Setting headers in `afterHandler` | Headers may already be sent | Set in `beforeHandler`/pre-processing |
| Treating `afterHandler` as a universal `finally` | Misses exception paths | Custom `Filter` with `try/finally` |
| Catching `IOException` and ignoring it | Hides I/O errors | Propagate per contract |
| Storing `requestId` in shared field | Data race | Exchange attribute / local variable |
| Assuming context filters are global | Other routes bypass auth | Audit per-context |
| Mutating filter list after `start` | Concurrency hazards | Configure before starting |
| Confusing context prefix with exact route | Unexpected URIs enter handler | Exact/canonical path validation |
| Passing `String.length` as `Content-Length` | Unicode bytes miscalculated | `payload.getBytes(UTF_8).length` |
| Not closing response body/exchange | Resource leak | Close on success and failure |
| Sending response status twice | `IOException`/connection abort | Track response-started state |
| Sending plaintext demo API key over public network | Credential exposure | TLS and real auth scheme |
| Trusting `X-User` request header as identity | Authentication bypass | Verify before setting principal |
| Logging `Authorization`/cookie/token/body | Secrets/PII leaked | Redact, enforce logging policy |
| Unbounded body/thread queues | DoS / heap pressure | Quotas + bounded concurrency |
| Putting all business validation in `Filter` | Tangled responsibilities, hard to test | Domain service |
| Exposing system details on `/health` | Information disclosure | Minimal liveness/readiness |
| Testing only status codes | Handler might still run | Assert chain invocations/audit |
| Treating local-only demo as proof of production security | Missing TLS/limits/edge cases | Security reviews + integration tests |

---

## 12. Practice Exercises

1. Run the program and explain why `requestsWithTrace=4` despite 5 requests.
2. Explain why `unauthorized` still receives `X-Request-Id`.
3. Swap the order of `DemoAuthFilter` and `GetOnlyFilter`, and predict which status a POST without a key returns.
4. Move `beforeHandler` after the auth filter and check whether the 401 response includes `X-Mode`.
5. Register two `afterHandler` filters and verify their post-processing runs in reverse order.
6. Add a custom `TimingFilter` using `System.nanoTime`, logging even when the inner chain throws `IOException`.
7. Add a filter setting `Cache-Control: no-store` for sensitive endpoints.
8. Add `/api/orders` reusing tracing/auth/method policies without duplicating handler code.
9. Write a test detecting if `/api/orders` forgot to attach the auth filter.
10. Test `GET /api/helloXYZ` to observe longest-prefix matching.
11. Return a Vietnamese/emoji response and verify `bytes.length` differs from `String.length()`.
12. Replace `CopyOnWriteArrayList` with a metrics aggregator suitable for high throughput.
13. Replace `AtomicInteger` with UUID or a trace ID policy unique across multiple instances.
14. Separate authentication from resource-level authorization via principal in an exchange attribute.
15. Write a `Filter` blocking missing `Content-Type` per API contract.
16. Try `Filter.adaptRequest` with a harmless header and explain how it differs from attributes.
17. Try `Filter.setStreams` to count input bytes and reject when exceeding a quota.
18. Implement a bounded concurrency executor policy and describe overload behavior.
19. Add an OPTIONS preflight test with an origin allowlist.
20. Test malformed headers and duplicate credentials.
21. Simulate client disconnect and verify `IOException` propagation.
2. Simulate handler throwing after sending headers; do not send 500 a second time.
23. Verify response body/`HttpExchange` closes when a filter short-circuits.
24. Add audit correlation IDs without logging secrets/PII.
25. Add graceful shutdown and test with multiple active exchanges.
26. Build an acceptance matrix covering 200/401/403/404/405, routes, methods, and authorization.
27. Compare `HttpServer` with a dedicated framework when HTTP/2, TLS, routing, and operational controls are required.

---

## 13. Pre-Production Checklist

- [ ] `jdk.httpserver` is the active module; do not confuse with Servlet Filter.
- [ ] Filters handle cross-cutting concerns; handlers/services handle business logic.
- [ ] Every context has the policy-required filter list.
- [ ] Filter order is tested: pre → handler → post.
- [ ] When permitting, custom filters invoke the chain exactly once.
- [ ] When rejecting, filters do not invoke the chain and send/close the response themselves.
- [ ] `beforeHandler` runs before response; `afterHandler` is used primarily to observe.
- [ ] `try/finally` is used to observe exception paths without swallowing `IOException`.
- [ ] No request-local state stored in mutable instance fields.
- [ ] If reusing a `Filter` across contexts, thread safety is verified.
- [ ] Filters are registered before `server.start()`.
- [ ] Context longest-prefix matching is properly understood.
- [ ] Exact path, normalization/encoding policies are clear.
- [ ] Request method validation, `Allow` header, and OPTIONS/HEAD match the contract.
- [ ] Response headers are set before `sendResponseHeaders`.
- [ ] Fixed response lengths use **UTF-8 bytes**, not `String.length`.
- [ ] `OutputStream`/`InputStream`/`HttpExchange` close per lifecycle.
- [ ] Response headers are never sent a second time after starting.
- [ ] Authn/authz are independent and do not trust raw client identity headers.
- [ ] Internet-facing APIs use TLS/trusted proxy and proper credential storage/rotation.
- [ ] Never log secrets/raw credentials/PII.
- [ ] CORS/preflight adhere to origin/credential policies.
- [ ] Body/header sizes, concurrency, executor queues, and timeouts are bounded.
- [ ] Audit/metrics avoid high cardinality from raw URIs or user IDs.
- [ ] Health endpoints do not expose sensitive diagnostics.
- [ ] Short-circuit tests confirm the handler does not run.
- [ ] Tested `IOException`, client disconnect, response-started errors, and cleanup.
- [ ] Shutdown includes draining/timeouts per operational requirements.
- [ ] Local-only demos are never assumed to be production-ready.

## Conclusion

**`Filter` in `com.sun.net.httpserver`** lets you extract shared logic from handlers into an **ordered chain** configured per `HttpContext`. `chain.doFilter(exchange)` controls continuation: invoke it when a request is valid; skip it and **return a response immediately** when a filter must block. `Filter.beforeHandler` suits simple pre-processing; `Filter.afterHandler` fits reading statuses post-processing; custom `Filter` implementations are needed for short-circuiting, stream wrapping, and `try/finally`.

Store request-specific metadata in `HttpExchange` attributes rather than mutable shared fields. When writing HTTP responses, count bytes accurately and close the exchange. Context matching is prefix-based, so add explicit route validation if business rules require exact paths. The Java 17+ example here ran for real with 200/401/405/404 results and an audit confirming chain ordering; for production, enforce strict **TLS/auth, authorization, input limits, observability, exception handling, and resource lifecycles**.

**Current Official Documentation:**

- [Filter — Java SE 26 (Chain, beforeHandler, afterHandler, adaptRequest)](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html)
- [Filter — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html)
- [Filter.Chain — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.Chain.html)
- [HttpServer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [HttpContext — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html)
- [HttpExchange — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html)
- [HttpExchange — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html)
- [HttpHandler — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html)
- [jdk.httpserver module — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.httpserver/module-summary.html)
- [HttpClient — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
