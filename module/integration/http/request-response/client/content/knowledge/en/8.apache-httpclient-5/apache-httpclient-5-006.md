# Releasing Response Entities and Managing Connection Manager Lifecycles

> **Chapter:** Apache HttpClient 5  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing.  
> **Focus:** Apache HttpComponents Client **5.x**, especially the **Classic (blocking)** API. Differences with the Async API, Spring RestClient, and JDK HttpClient are noted where relevant.

## 1. Receiving a response does not mean the connection is free

Suppose an application calls a product API 1,000 times per minute. The initial requests receive HTTP `200` normally; after a while, new requests wait a long time and fail because the pool has run out of connections. The root cause may not be the upstream or network speed, but rather **response entities not being properly processed or released**.

In Apache HttpClient 5 Classic, an HTTP exchange involves:

1. **`CloseableHttpClient`:** the object executing requests, typically reused across many requests.
2. **Connection manager:** manages creating, *leasing*, reusing, and closing physical connections.
3. **Response:** status, headers, and optionally an **`HttpEntity`** carrying the body.
4. **Entity stream:** a body data stream that may still be reading from the socket; until completed or closed/released, the connection may not return to the pool.

Code that only reads `response.getCode()` and ignores the body in a raw-response API can steadily deplete available pool connections. This bug is hard to notice in a single-request test but surfaces under concurrent load.

```mermaid
flowchart LR
    A["Business logic"] --> B["CloseableHttpClient"]
    B --> C["Connection Manager"]
    C --> D["Lease connection"]
    D --> E["Origin / Gateway"]
    E --> F["Response status + entity"]
    F --> G{"Entity processed<br/>and response released?"}
    G -- "Yes, connection still usable" --> H["Release to pool<br/>eligible for reuse"]
    G -- "Yes, but broken / aborted" --> I["Close physical connection<br/>pool may open a new one"]
    G -- "No" --> J["Lease held too long / leaked<br/>later requests must wait"]
```

**Lesson objectives:**

- Know precisely why response entities must be consumed or closed.
- Prefer the **response handler** API so the client manages release automatically for typical Classic calls.
- Distinguish **closing a response**, **closing a stream**, **returning a connection to the pool**, and **closing a connection manager**.
- Design pool lifecycles properly whether the manager belongs to one client or is shared across multiple clients.
- Analyze timeouts, pool limits, network errors, retries, and how to test for connection leaks.
- Write Java examples with Apache HttpClient 5 without accidentally carrying over HttpClient 4.x syntax.

## 2. Component map of Apache HttpClient 5

Apache HttpComponents Client 5 has two main models:

| Model | Client | Execution style | Entity/connection management |
| --- | --- | --- | --- |
| **Classic / blocking** | `CloseableHttpClient`, package `org.apache.hc.client5.http.impl.classic` | Thread blocks on request/response when calling `execute(...)` | Response handler, entity stream, Classic release mechanism |
| **Async / non-blocking** | `CloseableHttpAsyncClient`, package `org.apache.hc.client5.http.impl.async` | Async calls with callbacks/futures and response consumers | Async response consumer, async pool lifecycle, cancellation |

Representative types on the Classic side:

| Class/interface | Role |
| --- | --- |
| `HttpGet` / `HttpPost` | Represents a concrete request |
| `HttpClients` | Factory/builder for `CloseableHttpClient` |
| `ClassicHttpResponse` | Classic-model HTTP response, containing an entity if a body is present |
| `HttpEntity` | Describes the body and provides readable data |
| `HttpClientResponseHandler<T>` | Processes the response inside a scope where the client manages resource release |
| `EntityUtils` | Utility to read/consume entities, suitable when payload size is bounded |
| `PoolingHttpClientConnectionManager` | Classic connection pool with total and per-route limits |
| `PoolingHttpClientConnectionManagerBuilder` | Creates the manager and configures basic limits |
| `RequestConfig` | Pool acquire timeout, response timeout, and other request policies |

The **base dependency** is typically `org.apache.httpcomponents.client5:httpclient5` with compatible HTTP Core 5 managed alongside it. Obtain the **actual version from your project's BOM/dependency management**; do not mix `org.apache.http.*` APIs from HttpClient 4.x with the 5.x `org.apache.hc.*` namespace. Examples in this lesson use foundational 5.x APIs; verify your JDK and minor version before copying into a project.

```text
Application
  |
  +-- CloseableHttpClient
         |
         +-- execution chain: auth / redirect / retry / protocol
         |
         +-- HttpClientConnectionManager
                |
                +-- Route A: leased / available / pending
                +-- Route B: leased / available / pending
                +-- Open connections / check expiration / close connections
```

**The connection manager owns the pool; the response entity is a resource of a single HTTP exchange.** These two lifecycles are related, not identical.

## 3. Entities and responses have distinct lifecycles

### 3.1. When does a response have an entity?

A `ClassicHttpResponse` may or may not contain an `HttpEntity`:

- `200 OK` with JSON or a downloaded file typically has an entity.
- `201 Created` may have a representation body or only metadata.
- `204 No Content` **has no HTTP response body**.
- `304 Not Modified` carries no message content.
- Responses to `HEAD` carry no message content, even if headers describe the representation.
- `4xx`/`5xx` may carry Problem Details JSON, gateway HTML, short text, or no body at all.

Therefore, do not follow a rule like “always parse entity on 2xx, ignore entity on errors.” **Error branches must also release responses.** Even when you do not care about the payload, the connection still needs to be returned to the pool or closed safely.

### 3.2. How do consuming an entity, closing an entity stream, and closing a response differ?

| Operation | Primary effect | Important nuance |
| --- | --- | --- |
| Reading the body stream to EOF | Advances read cursor to end of content | Usually allows keep-alive connection reuse if connection state is valid |
| Closing the entity stream | Releases stream-related resources | If the body was not fully read, the connection may not be reusable; implementation-dependent |
| `EntityUtils.consume(entity)` | Consumes/closes entity resources via Core 5 helper | Not magic that turns a broken socket into a healthy connection |
| Closing a raw response | Ends response/exchange ownership | Releases the lease or tears down the connection; does not always mean **reuse** |
| Returning a result from a response handler | Client manages release after the handler completes | **Preferred choice** for most Classic calls with short status/bodies |
| `CloseableHttpClient.close()` | Closes the client and resources it owns | Does not substitute for proper per-response handling while the app runs |
| `ConnectionManager.close()` | Closes the manager and all connections it manages | Call only at the end of the pool's lifecycle by its true owner |

**Release is not the same as reuse.** When a body is not fully consumed, or the connection fails, expires, or is closed by the server, releasing a lease can **close the socket** instead of returning the old socket to the available list. That is the safe resource outcome, even though keep-alive reuse is lower.

### 3.3. Two Classic approaches

1. **Response handler (recommended):** pass a callback to `CloseableHttpClient.execute(request, handler)`, process the result **inside the callback**, and let the client handle consumption/release once the callback finishes.
2. **Raw/manual response (only when needed):** take direct responsibility for the response and body stream lifecycle; never leave a response outside a closing scope. In recent 5.x releases, APIs like `executeOpen(...)` serve advanced manual handling. Check the exact signature for your minor version.

Never return an `InputStream` tied to a response out of a response handler to read later at the business layer: once the handler ends, the response may already be released/closed. If streaming data across layers is genuinely needed, design an explicit **ownership/closing contract** ensuring resources cannot escape unbounded.

## 4. Using a response handler to prevent connection leaks

The code below illustrates Apache HttpClient 5 Classic for a GET API returning small JSON. `HttpClientResponseHandler<T>` lets code read status and body within a scope controlled by `execute`.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;
import org.apache.hc.core5.http.io.entity.EntityUtils;

public final class ProductLookup {
    private final CloseableHttpClient client = HttpClients.createDefault();

    public String getProduct(long id) throws IOException {
        HttpGet request = new HttpGet(
                "https://catalog.example.test/v1/products/" + id);
        request.addHeader("Accept", "application/json");

        return client.execute(request, response -> {
            int status = response.getCode();
            HttpEntity entity = response.getEntity();

            // Intended for small bodies bounded by API contract.
            String body = entity == null
                    ? ""
                    : EntityUtils.toString(entity, StandardCharsets.UTF_8);

            if (status == 200) {
                return body; // In practice, parse/validate JSON inside the adapter.
            }
            if (status == 404) {
                throw new IOException("Product not found");
            }
            throw new IOException("Catalog returned HTTP " + status);
        });
    }
}
```

Note the `client` lifecycle in the example: for simplicity, it is a reusable field **without a close method**. In a real application, manage it via a service/bean lifecycle and call `close()` on shutdown. Do not copy a perpetually open client directly into an environment requiring controlled teardown.

**Benefits of a response handler:**

- Whether the callback returns a value or throws an exception, `execute` has a clear boundary to consume/release the entity and connection.
- No code path can accidentally return an unclosed `CloseableHttpResponse` to the caller.
- HTTP 2xx/4xx/5xx statuses can be mapped to domain errors in one place.
- Easy to combine with a connection pool and test under concurrent requests.

**Limitation:** `EntityUtils.toString` buffers the body into memory. The example is only suitable when responses are **small and size-bounded**. Do not use it to download multi-GB files or read error bodies from untrusted upstreams without enforcing limits at the stream/transport layer.

### 4.1. Even if you only need the status, handle the response properly

```java
import org.apache.hc.client5.http.classic.methods.HttpDelete;

HttpDelete delete = new HttpDelete(
        "https://api.example.test/v1/sessions/42");

int status = client.execute(delete, response -> response.getCode());
// The response handler handles release; no live response is kept outside.
```

Even if the response carries an unwanted error body, the handler manages release when the callback exits. However, **this does not guarantee a huge body is always drained optimally**: connection efficiency still depends on the entity/transport and how the socket closes. For endpoints capable of returning massive payloads, plan bounded reading and controlled discarding.

### 4.2. Never return an entity or stream out of the callback

**Broken design** example:

```java
// DO NOT DO THIS: the stream may no longer be valid
// once the response handler scope exits.
InputStream leakedStream = client.execute(
        new HttpGet("https://api.example.test/big-file"),
        response -> response.getEntity().getContent());

// Outer code does not own a valid response lifecycle.
```

Fix: **consume the stream inside the handler** and return a completed result (a DTO, checksum, or path to a written and closed file), or use the manual streaming API with explicit closing when genuinely needed.

## 5. Streaming large entities and bounding resources

For files, event streams, or unexpectedly huge error bodies, never materialize a `String` of the entire response before checking its size. A server sending an oversized body can exhaust the heap before the check runs.

### 5.1. Bounded reading inside a response handler

Java 11+ example using `InputStream` and a byte counter. Data is returned as a byte array **only if it stays within the limit**, suitable for small HTTP errors or strictly bounded resources.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import org.apache.hc.core5.http.HttpEntity;

public final class BoundedBody {
    private BoundedBody() {}

    public static byte[] read(HttpEntity entity, int limitBytes)
            throws IOException {
        if (entity == null) {
            return new byte[0];
        }
        if (limitBytes <= 0) {
            throw new IllegalArgumentException("limitBytes must be positive");
        }
        long declaredLength = entity.getContentLength();
        if (declaredLength > limitBytes) {
            throw new IOException("HTTP response body too large");
        }

        try (InputStream stream = entity.getContent();
             ByteArrayOutputStream out = new ByteArrayOutputStream()) {

            byte[] buffer = new byte[8192];
            int count = 0;
            int n;
            while ((n = stream.read(buffer)) != -1) {
                if (n > limitBytes - count) {
                    throw new IOException("HTTP response body too large");
                }
                out.write(buffer, 0, n);
                count += n;
            }
            return out.toByteArray();
        }
    }
}
```

Usage:

```java
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;

String errorSummary = client.execute(
        new HttpGet("https://api.example.test/v1/health"),
        response -> {
            byte[] bytes = BoundedBody.read(response.getEntity(), 16 * 1024);
            String text = new String(bytes, StandardCharsets.UTF_8);
            if (response.getCode() >= 400) {
                // In production: classify status and Content-Type;
                // never log raw unredacted error content.
                return "HTTP " + response.getCode();
            }
            return text;
        });
```

**Distinguish two checks:**

- `entity.getContentLength()` is metadata provided by the server, **which may be missing or untrustworthy**; it is insufficient alone to prevent oversized downloads.
- The counter in the `read` loop enforces the actual byte cap retained in memory by this helper. If the connection delivers compressed data, also account for **decompressed size limits** and the transport's content-compression handling.

When the limit is exceeded and the stream closes early, the connection may **no longer be reusable**. That is the right trade-off to protect resources. The response handler still completes exchange ownership; the application should not read endlessly just to preserve keep-alive.

### 5.2. Streaming to a file/processor instead of holding everything in RAM

When processing large files, perform copying and checksums inside the handler's scope:

```text
HttpClient.execute(request, responseHandler)
    -> check status and Content-Type
    -> obtain entity InputStream
    -> read chunk-by-chunk into temp file / streaming parser
    -> enforce byte limits, time limits, and disk quota
    -> finalize and close file
    -> handler exits, response is released
    -> return only the completed file path or processing result
```

Never return an open `InputStream` assuming the framework will clean it up. If the request is cancelled or the client stops mid-transfer, clean up temporary files in `finally` and distinguish **incomplete results** from completed files.

### 5.3. Empty bodies and HTTP errors

On `204 No Content`, do not invoke the JSON parser. On `404`/`503`, an error body **may** exist that the application wants to read; if you do not read it, still ensure the response is released. Even on `200`, a body may be absent per contract; never treat `response.getEntity() == null` as an automatic transport error.

An adapter result type can distinguish:

```text
SuccessWithBody(result)
SuccessWithoutBody
HttpFailure(status, sanitizedError)
TransportFailure(cause)
OutcomeUnknown(operationReference)
```

`OutcomeUnknown` is especially critical if a side-effecting POST loses its connection after the server receives the request.

## 6. When manual raw-response handling is required: ownership is yours

Some use cases require fine-grained control over the response instead of a response handler. In the HttpClient 5.x line, the advanced `executeOpen(...)` API returns a raw response in versions providing that method. Check the Javadoc for your exact minor version to confirm signature and response type.

**Conceptual** pattern:

```java
// CONCEPTUAL CODE - adapt to your exact 5.x API version.
//
// ClassicHttpResponse response = client.executeOpen(target, request, context);
// try (response) {
//     HttpEntity entity = response.getEntity();
//     if (entity != null) {
//         // Read / discard within bounded limits inside response lifecycle.
//     }
// } // Ensures response is closed even if an exception occurs.
```

Do not use older `execute(request)` overloads solely to get a raw response if your version recommends response handlers. Many overloads returning responses directly are deprecated in 5.x releases because callers easily forget to release them. **Prefer response handlers**; drop down to manual handling only when the difference is truly necessary and covered by tests verifying closure.

### 6.1. Common anti-patterns

**Mistake 1 — abandoning the response when status is not 200:**

```java
// Anti-pattern, DO NOT use in production:
//
// var response = client.execute(request);
// if (response.getCode() != 200) {
//     throw new IOException("Bad response"); // Fails to close response.
// }
// return EntityUtils.toString(response.getEntity());
```

**Mistake 2 — closing the client on every request:**

```java
// Anti-pattern:
// try (CloseableHttpClient client = HttpClients.createDefault()) {
//     return client.execute(request, handler);
// }
// Repeated many times: defeats connection reuse and raises pool creation overhead.
```

Closing the client after every request may *not leak*, yet forfeits pooling benefits and causes unnecessary connection/TLS churn. It only makes sense for a single-request CLI tool or a genuinely short-lived task.

**Mistake 3 — holding the entity after the response closes:**

```java
// Anti-pattern:
// HttpEntity entity = client.execute(request,
//         response -> response.getEntity());
// processLater(entity); // Does not own a live stream.
```

**Mistake 4 — reading the body only on 2xx:** error branches can leave unconsumed entities behind. Design a single exchange termination path so `429`, `503`, or parse exceptions never slip through.

## 7. Managing PoolingHttpClientConnectionManager lifecycles

### 7.1. Why pool at all?

If every request opened a new TCP/TLS connection, the application would pay connection setup, handshake, file descriptor, and CPU costs repeatedly. Connection pooling lets **established connections be reused** when protocol, route, and socket state permit.

A pool typically tracks:

- **Max total connections** across the manager.
- **Max connections per route** (path to target/proxy as defined by the manager).
- **Leased:** connections currently in use by an exchange.
- **Available:** connections eligible to be granted again.
- **Pending:** requests waiting to be granted a connection.
- **Expired/idle connections:** candidates to be checked or closed per policy.

Never interpret `maxConnTotal=100` as guaranteeing every upstream simultaneously gets 100 connections. **Per-route** limits, workload patterns, proxies, and lease hold durations can bottleneck one upstream before the total pool fills.

### 7.2. Creating the manager and attaching it to CloseableHttpClient

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(Timeout.ofSeconds(1))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .build();

// Share client across the service lifecycle.
// On service shutdown: client.close();
// In default non-shared configuration, the client owns the manager.
```

**Understanding limits:**

| Setting | What it bounds | Not equivalent to |
| --- | --- | --- |
| `setMaxConnTotal(80)` | Total connections the pool can manage simultaneously | 80 requests/sec; this is a concurrency resource, not a rate limit |
| `setMaxConnPerRoute(20)` | Connections for one route | Fixed 20 requests/sec; one connection can serve many sequential requests |
| `setConnectionRequestTimeout(...)` | Wait time to *lease* a connection from the manager | DNS/TCP/TLS time or server wait time |
| `setResponseTimeout(...)` | Response wait timeout as defined by Classic transport and version | Total workflow deadline, especially with retries/backoff |
| Connect timeout | Time to establish a new connection in connect config/transport | Time waiting for the pool to grant a connection |
| Connection TTL / idle time | Socket lifespan or idle duration limits | Guarantee that the server will never close the connection |

Depending on the HttpClient 5 minor version, connect timeout may be configured on `ConnectionConfig` of the connection manager rather than only on `RequestConfig`. When implementing, verify the API for your pinned version and **test timeouts empirically** rather than assuming from a method name.

### 7.3. Three distinct pool states

```mermaid
flowchart TD
    P["PoolingHttpClientConnectionManager"] --> A["AVAILABLE<br/>idle connections eligible for reuse"]
    P --> L["LEASED<br/>actively serving an exchange"]
    P --> Q["PENDING<br/>waiting for a lease"]
    A -->|"Lease"| L
    L -->|"Response released,<br/>connection valid"| A
    L -->|"Broken/expired socket/<br/>aborted body"| X["Close socket"]
    Q -->|"Matching connection available"| L
    Q -->|"connectionRequestTimeout expires"| T["Pool wait timeout"]
```

When `leased` hits max, `available` stays low, and `pending` climbs, investigate:

1. Are responses/entities held too long or never closed?
2. Is the upstream slow, timeouts too long, or bodies huge?
3. Is the per-route limit too low for needed concurrency?
4. Are retries multiplying request volume?
5. Does one pool serve multiple downstreams with vastly different SLAs?

**Raising `maxConnTotal` does not fix response leaks.** It only delays pool exhaustion while potentially pushing extra load onto the upstream.

## 8. Who owns the connection manager?

Two valid patterns exist, provided **resource closing responsibility** is chosen and documented.

### 8.1. Manager owned by a single HttpClient (common default)

```text
Service / Bean
   |
   +-- CloseableHttpClient
           |
           +-- PoolingHttpClientConnectionManager (owned)
```

When calling `HttpClients.custom().setConnectionManager(manager).build()` **without** marking the manager as shared, the client is normally configured to **own** the manager. Closing `CloseableHttpClient` at the end of its lifecycle closes the components it owns, including the manager.

Example in a lifecycle-managed application:

```java
import java.io.IOException;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;

public final class PartnerApiAdapter implements AutoCloseable {
    private final CloseableHttpClient client;

    public PartnerApiAdapter(CloseableHttpClient client) {
        this.client = client;
    }

    // API methods reusing client live here.

    @Override
    public void close() throws IOException {
        client.close(); // Only right if the adapter owns the client.
    }
}
```

If `client` is injected by a container and **another bean is the owner**, the adapter must not close it after every request. Avoid ambiguity where multiple components think they own shutdown.

### 8.2. Manager shared across multiple HttpClients

Some systems want multiple `CloseableHttpClient` instances sharing one pool to reuse connections while applying distinct execution chains or configs. In that case:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;

PoolingHttpClientConnectionManager sharedManager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(25)
                .build();

CloseableHttpClient clientA = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .setConnectionManagerShared(true)
        .build();

CloseableHttpClient clientB = HttpClients.custom()
        .setConnectionManager(sharedManager)
        .setConnectionManagerShared(true)
        .build();

// At application shutdown:
// clientA.close();
// clientB.close();
// sharedManager.close(); // External owner closes last.
```

`setConnectionManagerShared(true)` specifies that **clients are not responsible for closing the connection manager**. The external component owning the manager must close it once all clients are done. Forgetting this leaves pools, sockets, and related resources open past their intended lifetime.

**Design warning:** sharing a manager does not make everything “isolated between client A and B.” They share connection limits and resources; do not casually share a manager between:

- Two tenants with separate credential isolation requirements.
- Two downstreams with incompatible trust/TLS/proxy policies.
- Two workloads where long streaming calls in one starve connections for the other.

Usually, **one shared client for a compatible group of downstreams** is simpler than multiple independent clients sharing a manager. Use a shared manager only when justified by measurements and a clearly documented lifecycle.

### 8.3. Responsibility matrix

| Ownership pattern | Who creates manager? | Who closes client? | Who closes manager? |
| --- | --- | --- | --- |
| Default client-owned | Adapter/config creates manager and attaches it to client | Client owner on shutdown | Client closes owned manager per lifecycle |
| Shared manager | Dedicated bean/factory | Each client owner closes its own client | Bean/factory owning manager **closes it last** |
| Spring-managed request factory | Spring configuration bean | Per bean lifecycle and ownership convention | Depends on how Spring factory/transport is configured and managed; verify explicitly |
| One-shot job/CLI | Scoped to the job | `try-with-resources` when job completes | Per chosen ownership |

Avoid two opposite bugs: **closing the manager early** while requests still run, and **forgetting to close** the manager on shutdown. On shutdown, stop accepting new requests, let active work finish within a bounded timeout, then close clients and managers in ownership order.

## 9. Idle/expired connections and pool health

Properly releasing responses returns connections to `available`, but available sockets do not stay healthy forever. Proxies, NATs, load balancers, or origin servers may close idle connections without notifying the client immediately.

Typical safeguards include:

- **Time-to-live (TTL):** caps a connection's maximum age in manager configuration.
- **Validate-after-inactivity:** where appropriate, checks connections idle longer than a threshold before reusing them.
- **Closing expired connections:** removes connections past their lifespan.
- **Closing idle connections:** trims sockets sitting idle too long, balanced against reconnect cost.
- **Keep-alive strategy:** respects server signals and infrastructure contracts.
- **Connection limits and timeouts:** reduces risk of socket exhaustion, blocked threads, or retry amplification.

In compatible HttpClient 5 versions, eviction can be enabled via the builder:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.util.TimeValue;

CloseableHttpClient client = HttpClients.custom()
        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))
        .build();
```

Builder eviction options may start background cleanup tasks and **require closing the client to release those tasks/resources**. With `setConnectionManagerShared(true)`, client-managed eviction does not necessarily apply to the shared manager; the external owner must implement pool cleanup. Always verify behavior on your exact deployed version.

**Never send `Connection: close` on every request merely to avoid entity cleanup.** That masks symptoms while sacrificing pooling and increasing handshakes and upstream load. The sustainable solution is **proper response lifecycles + eviction policies + connection limits**.

### 9.1. Observing pool status

`PoolingHttpClientConnectionManager` provides aggregate pool metrics via `getTotalStats()`:

```java
// pool is a configured PoolingHttpClientConnectionManager.
var stats = pool.getTotalStats();

int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
```

These values are **point-in-time snapshots** that can change immediately afterward in a multithreaded app. Export them as time-series metrics alongside latency, active requests, retries, timeouts, and new connection creation rates.

| Metric pattern | Likely cause | Next check |
| --- | --- | --- |
| `leased` rises and stays high after requests end | Unreleased responses/entities, hung body reads | Audit all return/exception paths and streams |
| `pending` rises while `leased` nears `max` | Pool saturated or slow upstream | Per-route limits, latency, timeouts, concurrency |
| `available` near 0 even under light load | Connections closed repeatedly, TTL/idle too short, no reuse | Keep-alive, proxy/LB timeouts, server closes |
| Many new connections + rising p99 latency | TLS handshake/reconnect churn or broken sockets | Connection reuse, TLS, gateway logs |
| Frequent `connectionRequestTimeout` | Lease wait budget exhausted | Pool limits, leaks, concurrency, retries |
| Body read timeouts while pool still has free slots | Slow upstream/network or oversized responses | Response timeout, body streaming, gateway |

**Never equate pool `pending` with a business queue:** `pending` represents requests waiting for a connection resource, not necessarily requests already sent upstream.

## 10. Three wait durations that are easily confused

A reliable HTTP client must clearly distinguish:

```text
Caller starts
   |
   +-- Wait for pool lease                   -> connection request timeout
   |
   +-- DNS / TCP connect / TLS or proxy      -> connect/handshake policy
   |
   +-- Send request and wait for response    -> response/socket timeout
   |
   +-- Retries, backoff, parse, business     -> caller's overall deadline
```

| Timeout | Short meaning | Observable failure |
| --- | --- | --- |
| **Connection request timeout** | Waiting for pool to grant a lease | Pool full or connections held too long |
| **Connect timeout** | Establishing a new connection | Unstable DNS/routing/proxy/TCP or network path; classify specifically |
| **Response timeout** | Waiting for response per transport config | Slow server, stalled body, or slow proxy/upstream |
| **Total deadline** | Budget for entire workflow across attempts | Combined timeouts/retries exceed SLA |

In practice, TLS handshakes, DNS, proxy CONNECT, and body streaming may have timeout mechanics that do not align 1:1 with those three names. Verify definitions **for your HC5 version and transport**, and test “slow before headers,” “dripping body,” “stalled connect,” and “exhausted pool” rather than guessing from a single config line.

### 10.1. Retries can worsen pool congestion

If 100 initial requests all get `503` and each client retries three times, upstream traffic spikes sharply—especially if a gateway also retries. If responses from each attempt are not released, the pool saturates even faster.

Principles:

- Cap total attempts and overall time.
- Retry only when contract and idempotency permit.
- Honor `Retry-After` on `429`/`503` when present.
- Never blindly retry side-effecting POSTs after timeouts; the server may have processed the request before the reply was lost.
- Monitor `retry count` alongside pool `pending`/`leased`.

## 11. Exceptions must not bypass response release

A response handler may throw an exception when:

- JSON parsing fails or required fields are missing.
- Status is `409`, `422`, `429`, or `503` and code translates it into a business exception.
- Body is truncated, exceeds size limits, or the connection resets mid-read.
- The caller cancels or interrupts the thread.

Design rule: **even when response processing fails, response ownership must still terminate.** Response handlers centralize this behavior. With raw responses, `try-with-resources`/`finally` must cover every exit path, including `return` and `throw`.

### 11.1. Never swallow InterruptedException

In synchronous applications, if an API throws `InterruptedException`, do not catch and ignore it to keep retrying forever. Depending on the calling layer, propagate the exception or restore the interrupt flag when translating to another exception:

```java
try {
    // HTTP call or interruptible operation...
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Interrupted while waiting for HTTP", ex);
}
```

This illustrates interrupt policy; exact `execute(...)` signatures throw different exception types. If building custom futures or executors, verify cancellation never leaks responses/entities or holds pool leases indefinitely.

### 11.2. HTTP errors differ from transport errors

| Situation | Complete HTTP response received? | Implication for retries |
| --- | --- | --- |
| Origin returns `429` with JSON error | Yes | Follow contract, `Retry-After`, rate limits, deadline |
| Gateway returns `503` | Yes | Conditional retry allowed; inspect status/metadata |
| `200` response with malformed JSON | Yes | Contract/data error; usually do not retry blindly |
| Client times out waiting for pool lease | No upstream response for that attempt | Lower concurrency or tune pool rather than retrying |
| Connection drops after POST sent | Unknown whether response or side effects completed | **Outcome unknown**; use idempotency/reconciliation |
| TLS handshake failure | No HTTP response from origin | Fix trust/policy; do not report as HTTP 500 |

## 12. Resource release differences between Classic and Async

In Apache HttpClient 5, `CloseableHttpAsyncClient` follows the non-blocking model and typically requires:

1. Creating the async client with an appropriate connector/connection manager.
2. Calling `start()` before use.
3. Using an **async response consumer/callback** to handle data and completion/error signals.
4. Managing cancellation, streaming/backpressure, and buffering appropriately.
5. Calling `close()` or the version-appropriate close mode on shutdown.

**Lifecycle** sketch without concrete requests:

```java
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;

CloseableHttpAsyncClient async = HttpAsyncClients.createDefault();
async.start();
try {
    // Send requests using the async API appropriate for the chosen version.
    // Future/callback/consumer must handle completion and cancellation.
} finally {
    async.close();
}
```

**Do not carry the Classic advice “always call EntityUtils.consume” blindly into every Async API.** In Async, bodies may be managed by `AsyncResponseConsumer`, callbacks, or specific streaming mechanisms; resource release follows the consumer/cancellation contract. Returning a `Future` without managing completion/cancellation can still hold resources, though the cleanup mechanics differ from closing a Classic `CloseableHttpResponse`.

Pool classes also differ between Classic and Async—e.g., `PoolingHttpClientConnectionManager` (Classic) versus `PoolingAsyncClientConnectionManager` (Async). Never pass a Classic manager into an async builder or copy configs solely by similar names.

## 13. When Apache HttpClient 5 runs beneath Spring RestClient

In Spring applications, `RestClient` can use `HttpComponentsClientHttpRequestFactory` to run HTTP over Apache HttpClient 5 Classic:

```text
Spring RestClient
    -> HttpComponentsClientHttpRequestFactory
        -> Apache CloseableHttpClient
            -> PoolingHttpClientConnectionManager
```

Consequently, response entity and pool concerns **still exist** even when business code simply calls `restClient.get().retrieve().body(...)`. Spring's request factory and message converters manage many details, yet the application must still:

- Configure timeouts and pool limits on the actual transport.
- Avoid streaming responses outside their ownership scope without closing them.
- Clarify **which bean owns the client/factory/manager** at startup and shutdown.
- Test large error bodies, bodyless 204s, 429/503s, socket resets, and high concurrency.
- Monitor the actual connection manager's resources, not just Spring-level metrics.

**Check carefully:** Spring's `HttpComponentsClientHttpRequestFactory` has lifecycle/destroy behavior tied to the HTTP client/pool. If the Spring container owns the factory, do not close the manager independently in another bean while requests remain live. If the manager is marked shared, designate an external owner to close it. Never assume a single `RestClient` call handles every pooling detail automatically.

Comparison with JDK `HttpClient`:

| Aspect | JDK HttpClient | Apache HttpClient 5 Classic |
| --- | --- | --- |
| HTTP transport | Built into JDK 11+ | Separate HttpComponents dependency |
| Common body-reading API | `BodyHandlers.ofString()`, `BodyHandlers.ofInputStream()` | `HttpEntity`, response handler, entity stream |
| Connection management | JDK manages reuse internally; different pool customization | `PoolingHttpClientConnectionManager` with customizable total/per-route limits |
| Ownership | Depends on JDK/version and client lifecycle | Explicit `CloseableHttpClient` and owned/shared manager |
| Stream retention risk | Body handlers/streams require proper closing | Body entities/responses require proper release |

Whichever transport you pick, you must answer: **has the request finished, has the body data been handled sufficiently, can the connection be leased again or closed, and who closes the pool at shutdown?**

## 14. Testing connection leaks with a local HTTP server

A solid test does not merely make one call and assert `200`. It executes **more requests than the pool size**, including error branches with bodies, and verifies no unexpected leases remain after exchanges finish.

### 14.1. JUnit Jupiter + HttpServer example

This Java 11+ example uses HTTP/1.1 over loopback to avoid Internet dependencies. Apache HttpClient 5 Classic is given a pool of only **2 connections**; the server returns `503` with a body and `204` without a body. The response handler returns only the status while the client manages resource release.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.junit.jupiter.api.Test;

class PoolReleaseTest {
    @Test
    void releasesConnectionsOnSuccessAndHttpErrors() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/unavailable", exchange -> {
            byte[] body = "temporarily unavailable"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(503, body.length);
            try (var stream = exchange.getResponseBody()) {
                stream.write(body);
            }
        });
        server.createContext("/empty", exchange -> {
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });

        server.start();
        try {
            int port = server.getAddress().getPort();
            String base = "http://127.0.0.1:" + port;

            PoolingHttpClientConnectionManager manager =
                    PoolingHttpClientConnectionManagerBuilder.create()
                            .setMaxConnTotal(2)
                            .setMaxConnPerRoute(2)
                            .build();
            RequestConfig config = RequestConfig.custom()
                    .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                    .setResponseTimeout(Timeout.ofSeconds(2))
                    .build();

            try (CloseableHttpClient client = HttpClients.custom()
                    .setConnectionManager(manager)
                    .setDefaultRequestConfig(config)
                    .build()) {

                for (int i = 0; i < 20; i++) {
                    int code = client.execute(
                            new HttpGet(base + "/unavailable"),
                            response -> response.getCode());
                    assertEquals(503, code);
                }
                int empty = client.execute(
                        new HttpGet(base + "/empty"),
                        response -> response.getCode());
                assertEquals(204, empty);

                // After all response handlers finish,
                // no leases remain held by this test.
                assertEquals(0, manager.getTotalStats().getLeased());
            }
            // client is the default owner; closing client closes manager.
        } finally {
            server.stop(0);
        }
    }
}
```

**What does this test prove?**

- Sequential calls far exceeding pool size succeed without retaining leases from ignored responses.
- HTTP `503` with an entity passes through the release path properly.
- HTTP `204` without a body causes no parsing error.
- `manager.getTotalStats().getLeased()` returns to 0 once exchanges complete.

**What does this test NOT prove yet?**

- Does not test **50 concurrent requests** or pending/lease timeouts under contention.
- Does not test partially read bodies, mid-body resets, compression, TLS, proxies, or retries.
- Does not measure throughput, physical socket reuse, or shutdown timing.
- Does not replace a Spring integration test with a real request factory and bean lifecycle.

### 14.2. Testing concurrent load and controlled faults

Suggested advanced scenario:

1. Configure `maxConnTotal=3`, `maxConnPerRoute=2`.
2. Have the test server hold two response bodies open for 2 seconds.
3. Fire 10 concurrent requests to the same route.
4. Set `connectionRequestTimeout=500ms`.
5. Record `leased`, `pending`, successful requests, and lease timeouts.
6. Inject one error response with a very large body and one mid-stream socket reset.
7. Ensure all branches close/stop resources cleanly and `leased=0` at the end.

This scenario distinguishes **a correctly functioning pool that is simply too small** from **a connection-leaking pool**. With 2 connections/route and the server holding each response for 2 seconds, some requests timing out on lease acquisition is expected—not automatically a leak.

### 14.3. Fault injection matrix

| Scenario | How to inject | What to verify |
| --- | --- | --- |
| 200 small body | Server returns short JSON | Entity read and released |
| 204 empty body | Server returns 204 | No entity parse; lease returned |
| 404/429/503 with body | Server returns error body | Error path does not leak lease |
| Truncated body | Server closes socket after partial bytes | Failure classified; broken connection not reused as healthy |
| Oversized body | Streaming server sends excessive data | Bounded read; no OOM; exchange closed |
| Slow response before headers | Controlled delay | Response/request timeout triggers per policy |
| Trickling body | Server sends chunks spaced apart | No infinite hang; overall deadline enforces cap |
| Pool hits per-route limit | High concurrent requests | `pending` and lease wait timeouts observed |
| Server closes idle keep-alive | Server/LB closes socket after idle | Client recovers via new connection; stale connection handled |
| Repeated `503` retries | Client and gateway both retry | Attempt count bounded; no runaway amplification |
| POST timeout after origin processes | Server commits request but drops response | Outcome unknown; idempotency/reconciliation handles it |
| Client shutdown during active load | Stop service mid-load | Ordered lifecycle; pool not closed before active exchanges end |
| Shared manager closed early | Two clients share pool | Remaining client not unexpectedly broken by another owner |

Not every scenario must run inside unit tests; network fault scenarios belong in controlled integration/CI suites using an HTTP test server or fault-injecting proxy.

## 15. Troubleshooting: pool `pending` climbs continuously

Suppose a dashboard reports:

```text
Pool max      = 20
Leased        = 20
Available     = 0
Pending       = 65
HTTP p99      = 12 s
Pool wait     = 1 s timeout
```

This is a **symptom of pool saturation**, not yet proof of a pool leak. Investigate in order:

1. **Inspect leased requests:** are responses receiving statuses yet still reading/parsing bodies slowly? Do `4xx/5xx` error branches omit response handlers or closing?
2. **Compare body read durations:** large files, streaming, or slow upstream transfers can hold connections for seconds.
3. **Check per-route limits:** a total max of 100 with a critical route capped at 2 still bottlenecks that route.
4. **Check retries:** a burst of `503`s can spawn many concurrent attempts while connections remain occupied.
5. **Check external limits:** proxies, gateways, or servers may cap connections/streams or close keep-alive early.
6. **Observe after traffic subsides:** if `leased` still fails to drop to 0 with zero active requests, an abnormal lease leak is much more likely.
7. **Check shutdown/ownership:** was the pool closed by another bean, or is a new client created per request, spawning unbounded pools?

### 15.1. Distinguishing remediations

| Identified root cause | Remediation |
| --- | --- |
| Forgot to release raw responses | Switch to response handlers or `try-with-resources`; test all error branches |
| Entity stream escaped callback | Consume stream inside scope or design explicit streaming ownership |
| Slow server | Appropriate timeouts/deadlines, concurrency caps, downstream optimization |
| Pool too small for measured workload | Adjust total/per-route limits carefully and load test |
| Retry amplification | Remove duplicate retry layers, add backoff/jitter, cap attempt counts |
| Stale/expired connections | TTL, idle eviction, validate-after-inactivity, and LB alignment |
| Manager closed while another client uses it | Fix ownership; shared manager closes only after all clients |
| Pool never closed on shutdown | Register lifecycle/destroy hook on the true owner |

Never “fix” this by bumping the connection limit from 20 to 2,000 without knowing whether the upstream can handle it. Doing so can escalate a localized bottleneck into a system-wide outage.

## 16. Design exercises and guided answers

### Scenario A — Failures appear only after 500 requests

A service sends GETs to two APIs. Eventually almost every request hits pool wait timeouts; server logs show `404` responses were returned long ago. Code only reads the entity on status 200.

**Question:** What is the likely cause, and how do you fix it so every branch releases properly?

**Guidance:** The `404` branch likely leaks the response/entity. Prefer `execute(request, responseHandler)` and handle all statuses inside the callback; if using raw responses, wrap in `try-with-resources` and close body/response. Write tests sending many 404/500 requests and verify `leased` returns to 0.

### Scenario B — Shared manager closed by one service

Adapters A and B share a `PoolingHttpClientConnectionManager` with `setConnectionManagerShared(true)`. When A stops, code calls `sharedManager.close()`, even though B is still serving requests.

**Question:** How should the lifecycle be fixed?

**Guidance:** The manager's owner must be a bean/factory living at least as long as both A and B. A only closes A's client; the shared manager closes **after** both clients stop. If sharing is unnecessary, give each adapter its own manager with an independent lifecycle.

### Scenario C — 2 GB file fills the heap

A client executes GET, calls `EntityUtils.toString(entity, UTF_8)` to write a CSV file, and then parses it.

**Question:** Should you increase heap or connection counts?

**Guidance:** Neither fixes the root cause. Stream inside the response handler chunk by chunk with byte/disk quotas into a temporary file, cleaning up on errors. Connections remain occupied while streaming, so enforce separate concurrency limits for large downloads.

### Scenario D — Raising max pool does not stop timeouts

Pool has `maxConnTotal=200`, `maxConnPerRoute=2`. Sixty concurrent requests hit the same host, each taking 3 seconds, with a 1-second lease timeout.

**Question:** Why didn't `maxConnTotal=200` help?

**Guidance:** `maxConnPerRoute=2` caps that route's concurrency. Many requests wait for leases and time out even while the global pool has headroom. Measure workload and raise per-route if the upstream can sustain it, or reduce concurrency, streaming hold times, and retries. Do not treat all timeouts as leaks.

### Scenario E — Retrying POST loses the response

A client POSTs an order; the server creates it, then the connection resets before the client gets the response. Code retries 3 times and creates multiple orders.

**Question:** Is this an entity-release bug?

**Guidance:** No—this is an **unknown outcome and idempotency** issue, distinct from a resource leak. Even with a flawless response lifecycle, losing the reply leaves the client uncertain whether the transaction succeeded. Require server-supported idempotency keys, status queries, or reconciliation.

## 17. Pre-production checklist for Apache HttpClient 5

- [ ] Know whether you are using **HttpClient 5.x Classic or Async**; never mix 4.x and 5.x APIs.
- [ ] Prefer `execute(request, responseHandler)` for standard Classic calls.
- [ ] Never return an unprocessed `HttpEntity`/`InputStream` outside the response ownership scope.
- [ ] If raw responses are necessary, ensure every success/error/exception path closes the response properly.
- [ ] Never use `EntityUtils.toString` on unbounded bodies or very large responses.
- [ ] Enforce body size limits, JSON depth limits, timeouts, and memory/disk quotas.
- [ ] Remember **release does not equal reuse**: an aborted stream can force socket closure.
- [ ] Reuse `CloseableHttpClient` across requests; never build a fresh pool per call.
- [ ] Choose max total/per-route based on concurrency and downstream SLAs, not raw requests/second.
- [ ] Distinguish **lease wait**, **connect**, **response**, and **total deadline** timeouts.
- [ ] Configure TTL, stale-connection validation, idle/expired eviction, and clean shutdown.
- [ ] Document clearly who **owns/closes** clients and managers; close shared managers after all clients.
- [ ] Never share pools, cookies, credentials, or transports across tenants without verified isolation.
- [ ] Track `leased`, `available`, `pending`, and `max` alongside latency, timeouts, error rates, and retries.
- [ ] Test 2xx/204/4xx/5xx, large bodies, truncated bodies, slow servers, pool exhaustion, cancellation, and shutdown.
- [ ] Never blindly retry POSTs after timeouts; enforce idempotency or reconciliation when outcomes are unknown.
- [ ] Never log credentials, cookies, or sensitive payloads; keep test servers/proxies using synthetic data.

**Conclusion:** In Apache HttpClient 5, **releasing the response entity** is the responsibility of *each HTTP exchange*, while **closing the connection manager** is the responsibility of *the application lifecycle or pool owner*. Response handlers prevent most lease leaks in Classic calls; proper pooling maximizes connection reuse; yet true client reliability still requires bounded timeouts, safe retries, large-payload protection, network fault testing, and clean shutdown. **A right-sized pool, observable metrics, and clear ownership matter far more than simply raising max connections.**
