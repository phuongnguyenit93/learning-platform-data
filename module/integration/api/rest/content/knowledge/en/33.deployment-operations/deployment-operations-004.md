# TLS Termination, Content Limits, and Timeouts Across Layers

## 1. A REST API Does Not Run Only Inside Spring Boot

When an application sits behind a CDN, load balancer, ingress, or API gateway, a REST call is no longer a direct connection from a user to a `@RestController`. Each layer may **terminate TLS**, inspect request size, buffer payloads, wait on upstream, or generate error responses of its own. When policies fall out of sync, a request may be rejected at ingress before Spring ever sees it, or time out at the client right as a database transaction commits.

```mermaid
flowchart LR
    C[Java/browser client] -->|HTTPS| E[Edge / CDN]
    E -->|HTTPS| G[Gateway / ingress]
    G -->|Private HTTP or HTTPS| A[Spring REST API]
    A -->|JDBC| D[(Database)]
    A -->|HTTPS| U[Downstream REST API]
    E -. body/header limit, timeout .-> C
    G -. TLS termination, body limit, proxy timeouts .-> A
    A -. validation, deadline, pool limits .-> D
```

This lesson belongs to the **Deployment and Operations** chapter of the **INTEGRATION_API_REST** module: designing REST APIs with explicit resources, URIs, HTTP methods/statuses, and data contracts; practicing pagination, caching, idempotency, OpenAPI, authN/authZ, error handling, and testing with Java/Spring or equivalent technologies.

**Objectives:** choose TLS and mTLS boundaries; protect `Forwarded`/`X-Forwarded-*`; enforce limits on request bodies, headers, multipart uploads, and decompressed payloads; distinguish connect, read, overall request timeouts, and business deadlines; preserve accurate HTTP status codes and retry safety; implement Nginx/Spring/Java examples, test across layers, and build operational runbooks.

### 1.1. Three Common Failures

1. **TLS terminates at the gateway:** the backend trusts client-sent `X-Forwarded-Proto: https`, producing wrong redirects/cookies or security decisions when direct access paths exist.
2. **Mismatched limits:** the gateway allows 20 MB uploads while Spring caps at 10 MB; clients see `413` with unclear attribution. A small compressed JSON payload can expand to hundreds of MB if the server decompresses without bounds.
3. **Inverted timeouts:** the gateway stops waiting after 5 seconds while the application/DB runs for 30 seconds. The client retries POST with a new key and triggers duplicate side effects.

Common thread: **TLS, content limits, and timeouts are policies across a *chain of hops***. A single Spring Boot property cannot govern the entire path.

## 2. TLS Termination: Choosing Where Connections Are Authenticated

### 2.1. Three Topology Patterns

| Pattern | Connection flow | Advantages | Boundary to control |
| --- | --- | --- | --- |
| **TLS termination at edge/gateway** | Client `HTTPS` → Gateway; Gateway `HTTP` → App | Centralized cert management, routing, WAF, observability | Unencrypted internal hop; block bypasses, restrict network and identity |
| **TLS termination + re-encryption** | Client `HTTPS` → Gateway; Gateway `HTTPS` → App | Protects internal hops, verifies upstream identity | Gateway must verify upstream CA/SAN/hostname; rotation on both ends |
| **TLS passthrough** | Client `TLS` → L4 proxy → App | App directly verifies client TLS, suits end-to-end mTLS | L4 proxies typically cannot inspect HTTP paths/bodies for L7 policies |

**TLS termination does not "forward" the original TLS connection into Spring.** The gateway authenticates and decrypts the request, then opens a new connection upstream. Under re-encryption, the certificate the application sees internally is typically the gateway/sidecar's identity, **not by default the original Internet client certificate**.

For **mTLS** especially, document clearly who acts as TLS client/server at each hop, which CAs are trusted, and which identities may call the API. Never trust an `X-Client-Cert`/`X-Forwarded-Client-Cert` string merely because the header is present: clients can spoof it unless stripped/overwritten by the gateway. If passing identity across proxies, accept it only from authenticated proxies over protected connections, ensuring zero backend bypass paths.

### 2.2. Checklist for a TLS Boundary

- **Server certificate:** valid chain, SAN matching the hostname the peer connects to, protected private key, scheduled rotation prior to expiration.
- **Protocol/ciphers:** enforce TLS 1.2/1.3 per organizational baseline, disable weak versions/ciphers; never enable `trustAll` or skip hostname verification in Java clients.
- **SNI and ALPN:** affect certificate selection and HTTP/1.1, HTTP/2, or HTTP/3 negotiation; HTTP/3 runs over QUIC and requires verifying infrastructure support.
- **Redirect from HTTP:** if listening on port 80 `http://`, redirect to HTTPS only at proper boundaries; never serve sensitive resources over HTTP.
- **HSTS:** emit only on HTTPS responses for managed hosts; enable `includeSubDomains`/preload only when all covered hosts are ready for HTTPS.
- **Cert rotation/renewal:** test on **new** TLS connections, not solely already-handshaked keep-alive connections; monitor cert expiry and maintain rollback procedures.

HTTP `Host` and TLS `SNI` are related yet **not equivalent identity proofs**. Server verification must rely on TLS certificates/SANs and configured endpoints; never grant privileges to a workload merely because it sent `Host: admin.example.test`.

### 2.3. Trust Boundaries and HTTP Status Codes

A TLS handshake failure (wrong CA, hostname, expired cert, or invalid mTLS client cert) normally leaves the client with a **connection/TLS error** and no HTTP response from any REST controller. Only after the handshake completes can the gateway/application return `401 Unauthorized`, `403 Forbidden`, `413 Content Too Large`, or `503 Service Unavailable` depending on processing state.

Proxy logs should distinguish **TLS handshake failures** from **HTTP status distributions**; counting only Spring statuses misses all traffic rejected at the TLS boundary.

## 3. Nginx and Spring: Termination with Safe Forwarded Headers

### 3.1. Reverse Proxy Example with Limits and Timeouts

Suppose Nginx is the **trusted edge directly receiving Internet traffic** and the application listens only on a private network. Below is an illustrative snippet inside an `http` context; certificate paths and hostnames must be replaced with real managed assets:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api-private.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # Enable HSTS only after public host HTTPS cutover is complete.
    add_header Strict-Transport-Security "max-age=31536000" always;

    # Global HTTP body limit; individual APIs enforce tighter limits.
    client_max_body_size 12m;
    client_body_timeout 10s;

    location /api/ {
        proxy_pass http://orders-api.internal:8080;
        proxy_http_version 1.1;

        # First edge overwrites headers, ignoring client-sent identity headers.
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;
        proxy_set_header X-Request-Id      $request_id;
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Client-Cert "";

        proxy_connect_timeout 2s;
        proxy_send_timeout 8s;
        proxy_read_timeout 9s;

        proxy_request_buffering on;
        proxy_buffering on;
    }
}
```

In this topology, `HTTP` from Nginx to the application is **acceptable only when that hop is genuinely isolated** (network policies, no public ingress to port 8080, controlled hosts). When cluster or organizational rules require encryption on every hop, use **re-encryption**:

```nginx
# Variant inside location /api/, replacing HTTP proxy_pass.
proxy_pass https://orders-api.internal:8443;
proxy_ssl_server_name on;
proxy_ssl_name orders-api.internal.example;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
proxy_ssl_verify_depth 3;
```

The upstream certificate must carry a SAN matching `orders-api.internal.example`; never disable `proxy_ssl_verify` to "fix" hostname mismatches. If **gateway → backend mTLS** is required, additionally configure `proxy_ssl_certificate`/`proxy_ssl_certificate_key` per PKI policy. These two snippets are **mutually exclusive deployment options**, not applied together; upstream HTTPS connections still require network policies and authorization.

**Note:** Nginx's `client_body_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` primarily bound **gaps between successive read/write operations**, not the total wall-clock deadline from request start to complete response. An upstream trickling small bytes continuously can exceed `proxy_read_timeout` in total time; enforce hard deadlines in supporting layers if business rules require them. With `proxy_request_buffering on`, Nginx may finish reading the entire body before connecting upstream, so client upload duration **is not wholly bounded** by proxy read timeouts.

### 3.2. Spring Trusts Forwarded Headers Only from Trusted Proxies

Spring Boot can use forwarded headers to reconstruct the public scheme, host, and port for redirects, `Location`, and absolute links:

```yaml
server:
  port: 8080
  forward-headers-strategy: framework
```

With `framework`, Spring can use `ForwardedHeaderFilter` to interpret `Forwarded`/`X-Forwarded-*`. **The filter itself does not prove the sending proxy is trustworthy.** In the example above, Nginx overwrites trusted values and clears unused identity headers, and the backend must be blocked from direct Internet calls. Never grant permissions based on caller-supplied `X-Forwarded-For`; IP addresses also do not replace authentication, mTLS, or per-resource authorization.

Example `Location` emitted on a new resource:

```http
HTTP/1.1 201 Created
Location: https://api.example.test/api/orders/ord-42
Content-Type: application/json

{"id":"ord-42","status":"CREATED"}
```

If the app misinterprets the scheme as `http`, it may produce HTTP links, insecure cookies, or HTTPS redirect loops. The fix is **correcting trust boundaries and forwarded headers**, not hardcoding public URLs in every controller. Separate cookie/CSRF policies when serving browser sessions; CORS is neither authentication nor authorization.

**With multiple proxies:** do not assume `$remote_addr` is always the end-user IP; it may be a CDN IP. Configure `real_ip`/trusted proxy CIDRs or the corresponding mechanism to resolve the client address, trusting only infrastructure-controlled chains and ignoring self-asserted public caller addresses. IP addresses inform rate limits/risk signals, while tokens/service identities must still be verified independently.

## 4. Content Limits: Beyond `Content-Length`

### 4.1. Setting Limits by Payload Kind

| Payload type | Example limit | Enforcement layer |
| --- | --- | --- |
| HTTP request headers | Reasonable total bytes and field count | CDN/gateway/HTTP connector |
| Order creation JSON | 1 MiB max decoded body | Gateway/servlet filter/route + JSON parser |
| Multipart upload | 8 MiB per file, 10 MiB total request | Gateway 12 MiB + Spring multipart |
| JSON arrays/query pagination | Element count/depth/page `limit` | Bean Validation + domain service |
| Gzip/zip/image payloads | **Decompressed** bytes, file count, depth, pixel count | Decoder, scanner, storage workflow |
| Response/export | Output size, pagination/streaming, generation time | Service, gateway/client memory budget |

Set a **hard cap** at the edge to reject grossly oversized payloads before entering the app, plus **tighter per-operation limits** in the backend. For instance, edge 12 MiB, multipart total 10 MiB, and 8 MiB per file; the headroom covers form fields, multipart framing, and metadata. For regular JSON endpoints, a 1 MiB cap stops the whole API from implicitly accepting 12 MiB payloads just because an upload endpoint exists.

`Content-Length` is only an initial size hint; never rely on it alone. HTTP/1.1 can use `Transfer-Encoding: chunked`; HTTP/2 uses data frames; proxies can reframe requests; some payloads arrive compressed. **Cap the actual bytes read**, while bounding **decompressed size** and parser complexity (JSON nesting depth, overly long strings, field counts) to defend against small payloads that exhaust CPU/RAM.

### 4.2. HTTP Status Codes to Distinguish

| Code | Deployment meaning | Typical origin |
| --- | --- | --- |
| **400 Bad Request** | Invalid JSON syntax/framing or contract-violating input | Parser, controller, gateway |
| **408 Request Timeout** | Server did not receive the complete request within its wait window | HTTP server/gateway |
| **413 Content Too Large** | Request content exceeds what the server is willing/able to process | Gateway, multipart/parser |
| **414 URI Too Long** | URI/query exceeds permitted length | Gateway/server |
| **415 Unsupported Media Type** | Content type not accepted by the endpoint | Controller/content negotiation |
| **422 Unprocessable Content** | Syntactically valid content failing domain rules, if used by contract | Service |
| **429 Too Many Requests** | Caller exceeded quota/rate limit | Gateway/rate limiter |
| **431 Request Header Fields Too Large** | Header fields too large | Edge/server |

`413` was formerly known as *Payload Too Large*; current HTTP Semantics calls it **Content Too Large**. A server may close the connection instead of sending structured JSON if the request is rejected **before** routing completes or depending on connector behavior. **Never promise that every 413 returns `application/problem+json`**, especially when emitted by a CDN/Nginx rather than Spring.

`Expect: 100-continue` can help clients avoid sending full bodies when rejected early, but requires testing real client/proxy support and keeping byte-read caps in place. Never rely solely on `Expect` or `Content-Length` as security controls.

### 4.3. Spring Boot: Separating Multipart, Form, and JSON

Example configuration for **Java 17, Spring Boot 3.x with embedded Tomcat**:

```yaml
server:
  max-http-request-header-size: 16KB
  tomcat:
    max-http-form-post-size: 2MB
    connection-timeout: 5s

spring:
  servlet:
    multipart:
      max-file-size: 8MB
      max-request-size: 10MB
      file-size-threshold: 0B
```

**Verify the exact scope of each property:**

- `server.max-http-request-header-size` protects HTTP **request header** size, not the whole body.
- `server.tomcat.max-http-form-post-size` applies to Tomcat **form data** parsing; it does **not** cap arbitrary `application/json` requests.
- `spring.servlet.multipart.max-file-size` and `max-request-size` apply to **multipart uploads** handled by Spring multipart resolution; they do not automatically limit ordinary JSON POSTs.
- `file-size-threshold: 0B` directs multipart data through temporary storage per implementation; configure temp directories, disk quotas, cleanup, permissions, and malware scanning for risky uploads.
- `server.tomcat.connection-timeout` primarily governs connector timeouts while awaiting initial request data/connections, **not** controller business execution deadlines.

**There is no single global Spring Boot property named `server.max-request-size` covering all request types.** Enforce limits per layer, and for JSON consider bounded stream-reading filters/handlers, JSON parser constraints, and request concurrency caps.

### 4.4. Java/Spring Example: Bounding Actual Bytes Read on a JSON Endpoint

The snippet below shows a **small, dedicated** endpoint accepting at most 1 MiB of JSON. It reads **at most MAX+1 bytes** from the servlet input stream without trusting client `Content-Length`:

```java
package example.orders.api;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record PreviewRequest(List<String> productIds) {}

@RestController
class ImportPreviewController {
    private static final int MAX_JSON_BYTES = 1024 * 1024;
    private final ObjectMapper mapper;

    ImportPreviewController(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @PostMapping(path = "/api/import-previews",
                 consumes = MediaType.APPLICATION_JSON_VALUE)
    Map<String, Integer> preview(HttpServletRequest request)
            throws IOException {
        long advertised = request.getContentLengthLong();
        if (advertised > MAX_JSON_BYTES) {
            throw new ResponseStatusException(
                HttpStatus.PAYLOAD_TOO_LARGE);
        }

        // Even chunked requests without Content-Length are capped.
        byte[] bytes = request.getInputStream()
            .readNBytes(MAX_JSON_BYTES + 1);
        if (bytes.length > MAX_JSON_BYTES) {
            throw new ResponseStatusException(
                HttpStatus.PAYLOAD_TOO_LARGE);
        }

        PreviewRequest dto;
        try {
            dto = mapper.readValue(bytes, PreviewRequest.class);
        } catch (JsonProcessingException malformed) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid JSON");
        }
        if (dto == null || dto.productIds() == null
                || dto.productIds().isEmpty()
                || dto.productIds().size() > 100
                || dto.productIds().stream().anyMatch(id ->
                    id == null || !id.matches("[A-Za-z0-9_-]{1,64}"))) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid product list");
        }

        // Preview executes no side-effecting import.
        return Map.of("items", dto.productIds().size());
    }
}
```

This is a **per-route bounding technique**, not system-wide protective middleware. `readNBytes` reads up to the cap and may block waiting for data/EOF; ensure proxy/connector body timeouts and connection close/drain policies on rejection. In production, **bound concurrency** so 1 MiB × concurrent requests cannot exhaust heap. If the application decompresses requests, apply caps **after decompression** to block zip/gzip bombs, and configure Jackson limits for nesting depth, string length, and array/number constraints matching your Jackson version.

Do not read the servlet input stream before another `@RequestBody` controller expecting Spring to deserialize it again: streams are single-read unless wrapped with carefully designed caching. For standard `@Valid @RequestBody` DTO APIs, enforce max body size at the gateway plus a filter **counting actual streamed bytes** or dedicated container config, then use Bean Validation for semantics; ensure any filter works cleanly with async dispatches, multipart, and servlet lifecycles. This example uses `HttpServletRequest` directly only to illustrate the byte cap clearly.

The illustrative controller omits `SecurityFilterChain`; real REST APIs must require access tokens/scopes and verify caller permissions **before executing imports or writes**. Body limits protect capacity, not authentication, authorization, or anti-abuse quotas.

### 4.5. Multipart, Compressed Content, and Large Responses

- File uploads must validate file sizes **after multipart parsing**, part counts, true MIME types, filenames/paths, allowed extensions, and malware scanning where appropriate. **Never trust client-supplied filenames or `Content-Type`** to build filesystem paths.
- For `Content-Encoding: gzip`, define which layer decompresses; limit bytes **before and after** decompression. Likewise, huge pixel dimensions in images or zip files with excessive entries can exhaust memory/disk despite small compressed sizes.
- Huge JSON responses also strain memory, proxy buffering, and client timeouts. Use **pagination/cursors**, bounded streaming, or async exports (`202 Accepted` + operation resource) when needed; enforce authorization and retention on exported files.
- When proxies enable **request/response buffering**, measure temp disk usage, write amplification, and memory; for SSE/streaming, set dedicated buffering/idle-timeout policies rather than disabling buffering cluster-wide without capacity guards.

## 5. Timeouts Across Layers: Each Name Means Something Different

| Timeout/budget | Typical start and end | What **must not** be inferred |
| --- | --- | --- |
| TLS handshake timeout | Waits on TLS negotiation, certificate exchange | Not an HTTP `504` after controller runs |
| Client total/request timeout | Client-side send/wait duration per HTTP client API | Server definitely rolled back when client timed out |
| Gateway client-body timeout | Bounds wait between incoming body chunks | Always the total upload deadline |
| Proxy connect timeout | Waiting for TCP/TLS connect to upstream | Does not bound upstream computation time |
| Proxy send timeout | Waiting to transmit request to upstream per proxy rules | Does not bound total processing time |
| Proxy read timeout | Waiting for response data from upstream | Not always a hard total deadline for streaming responses |
| Server connector timeout | Waiting for request line/headers/idle socket per container | Does not cancel an active `@Transactional` execution |
| Application workflow deadline | Explicitly enforced full business workflow in service | Automatically rolls back external side effects on cancel |
| DB pool-acquire timeout | Waiting to borrow a JDBC connection | SQL that obtained a connection will finish on time |
| DB statement/transaction timeout | SQL/transaction duration per DB/driver | Does not bound remote HTTP calls |
| Outbound connect/read timeout | Connecting or waiting on bytes from dependency | Guarantees a retry did not cause duplicate side effects |

**Never confuse an "idle timeout" with an "absolute deadline".** For instance, `proxy_read_timeout 9s` resets whenever upstream keeps sending bytes; a long-running controller streaming chunks could stay open well past 9 seconds total. If business rules require a 7-second total cap, enforce a **hard request deadline** in the app/worker or a supporting layer, not just inter-read timers.

### 5.1. Budget Timeouts in Order, Without Treating Them as Simple Addition

A design for a **synchronous, non-streaming** request might allocate:

```text
HTTP client total budget                    12 s
  Gateway policy / externally enforced max  10 s
    Spring application workflow deadline     7 s
      HTTP outbound total budget             3 s
         Connect timeout                    0.5 s
      JDBC connection acquire budget        0.3 s
      SQL statement budget                   2 s
      Validation, serialization, overhead   ~1 s
```

These numbers are **illustrative under assumed conditions** (one main DB operation and one main outbound call); never copy them blindly for every API. Never naively sum sub-budgets when tasks run concurrently, wait in pools, or make multiple attempts; track the **critical path** and remaining budget at every step. Reserve margin for network jitter, serialization, and response writes, while ensuring clients/gateways generally wait longer than the application takes to fail cleanly.

Note: the Nginx config in Section 3 uses `proxy_read_timeout 9s`, an **idle timeout**, so it **does not strictly enforce the "gateway absolute max 10s"** shown in the diagram. If a hard 10-second cap is needed, pick a gateway/runtime supporting total request deadlines or add and test an explicit time-budget mechanism.

### 5.2. Timeouts Must Pair with Cancellation, Transactions, and Retries

A client hitting `SocketTimeoutException` on a side-effecting POST **does not know** whether the server committed. For order/reservation/payment creation, use a stable `Idempotency-Key` per intent, persist outcomes durably, and provide a status lookup resource. A gateway timeout **is not** a rollback command for a running backend transaction; client disconnects also do not guarantee external payment calls were aborted.

Never enable retries simultaneously across **all** clients, gateways, and services: attempts multiply and overwhelm degraded dependencies. Enforce a global retry budget, exponential backoff/jitter, max attempts, respect `Retry-After` per policy, and never retry `400/401/403/409/412` as transport errors. For streams or background jobs, cancellation must close streams, return connections, and transition operation states cleanly rather than masking failures with fake successes.

## 6. Java/Spring: Configure the Right Timeout Without Confusing Similar Names

### 6.1. Outbound HTTP Client with Connect/Read Timeouts

Example for **Spring Boot 3.2+ / Spring Framework 6.1+, Java 17** using `RestClient` and the JDK transport:

```java
package example.orders.integration;

import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder,
            @Value("${integrations.inventory.base-url}") String baseUrl) {
        HttpClient transport = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        JdkClientHttpRequestFactory requestFactory =
            new JdkClientHttpRequestFactory(transport);
        requestFactory.setReadTimeout(Duration.ofSeconds(3));

        return builder
            .baseUrl(baseUrl)
            .requestFactory(requestFactory)
            .build();
    }
}
```

`baseUrl` must be a configured, trusted HTTPS endpoint; never accept user-supplied URLs and forward bearer tokens or mTLS credentials to arbitrary hosts (**SSRF**). `connectTimeout` caps connection establishment under applicable conditions; `setReadTimeout` configures the request factory/HTTP client read timeout. **Do not treat these two values as a whole-workflow deadline** when workflows span multiple calls, retries, DB queries, and pool waits.

With plain JDK `HttpClient`, individual requests also accept timeouts:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://inventory.internal.example/api/inventory/sku-7"))
    .timeout(Duration.ofSeconds(3))
    .header("Accept", "application/json")
    .GET()
    .build();
HttpResponse<String> response = transport.send(
    request, HttpResponse.BodyHandlers.ofString());
```

This snippet illustrates usage inside a method with a configured `transport` and imports `java.net.URI`, `java.net.http.*`, and `Duration`. `HttpRequest.timeout()` bounds the duration of **that single request** per the JDK client implementation; multiple attempts still need a **total budget**. Never disable TLS certificate/hostname verification; when using streaming body handlers, apply appropriate stream read/close timeouts.

### 6.2. Server-Side: Which Properties Are Not Business Deadlines?

```yaml
spring:
  datasource:
    hikari:
      connection-timeout: 500
  mvc:
    async:
      request-timeout: 7s
```

- `spring.datasource.hikari.connection-timeout` (milliseconds) bounds **how long to wait when borrowing a connection**. SQL that acquires a connection can still run longer; you still need statement timeouts, query planning, lock timeouts, and DB capacity.
- `spring.mvc.async.request-timeout` affects **Spring MVC asynchronous request processing**, such as `Callable`/`DeferredResult`; it does **not** enforce a hard deadline on every synchronous `@RestController` method.
- `@Transactional(timeout = 5)` is a transaction manager budget that can constrain JDBC/JPA statements depending on the stack; it **does not** cancel outbound HTTP calls and does not turn a DB transaction into a distributed transaction.
- Servlet response write timeouts/client disconnects also differ from business deadlines; the framework may detect a client disconnect **after** the transaction has already committed.

With PostgreSQL, configure `statement_timeout` per session/transaction to bound SQL execution, while monitoring `pg_stat_activity`, lock waits, and connection pools. Never assume setting a 3-second read timeout on one downstream guarantees the end-to-end request finishes in 3 seconds. Under WebFlux, `.timeout(...)` errors/cancels the reactive pipeline but **does not guarantee** remote side effects rolled back.

### 6.3. Deadline Propagation Across Services

For an `Order → Inventory → Payment` workflow with 5 seconds of budget left: Order should not hand each downstream a fixed 5-second timeout plus three retries. You can propagate a **normalized absolute deadline at trusted boundaries** or compute remaining time internally; each hop bounds its requests per policy, leaving margin to write responses and absorb jitter.

Custom headers like `X-Request-Deadline` **are not standard HTTP directives honored by proxies**, and client-supplied values must never be trusted unconditionally. If used, the gateway must validate/cap them, enforce consistent clock policies, and forbid callers from extending deadlines beyond server budgets. Trace context aids correlation, **not** distributed cancellation. For batch/long-running work, `202 Accepted` with `/operations/{id}` is often cleaner than stretching a single HTTP request across multiple timeouts.

## 7. HTTP Error Mapping and Handling Timeout Aftermath

A request can fail at three distinct places:

```text
A. Client -> edge: request body incomplete / too large
   Edge may return 408, 413, 414, 431 or close connection

B. Edge/gateway -> Spring: upstream unreachable / unreadable
   Gateway may return 502, 503, 504; Spring never sees the request

C. Spring -> DB/downstream: app received request, dependency fails
   Spring returns error contract/status if time remains to respond
```

| Status/outcome | Proper operational interpretation |
| --- | --- |
| **502 Bad Gateway** | Gateway/proxy received an invalid response from upstream, per specific cause |
| **503 Service Unavailable** | Service temporarily unable to process (overload, maintenance, dependency unavailable); may include `Retry-After` |
| **504 Gateway Timeout** | Gateway/proxy did not get an upstream response in time |
| **408 Request Timeout** | Server did not receive a complete request in time; **distinct from 504** |
| **429 Too Many Requests** | Caller quota exceeded; **does not mean** DB pool is exhausted |
| **Client timeout/connection reset** | Not guaranteed to carry an HTTP response; business outcome may be **UNKNOWN** |

Some reverse proxies log **`499`** in access logs when the client closes the connection; that is a **non-standard vendor log code in HTTP Semantics**, not an HTTP `499` response clients receive. When a client sees `SocketTimeoutException`, it cannot conclude from the exception alone whether upstream committed. Check the operation via its idempotency key or authoritative status.

Example Problem Details when **Spring actually handles the request** and sees a dependency unavailable:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 2

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE"
}
```

When the gateway emits `413`, the body may be HTML or empty; when a TLS handshake fails, **Spring produces no HTTP response**. Robust clients must handle all three: `application/problem+json`, proxy-formatted errors, and network/TLS exceptions. Never include raw SQL, stack traces, internal hosts, sensitive request bodies, certificate private keys, or tokens in error messages.

### 7.1. Spring Handling Multipart Size Violations

```java
package example.orders.api;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
class UploadErrorAdvice {
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ProblemDetail> tooLarge() {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.PAYLOAD_TOO_LARGE);
        problem.setTitle("Request content is too large");
        problem.setProperty("code", "REQUEST_CONTENT_TOO_LARGE");
        return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
            .cacheControl(CacheControl.noStore())
            .body(problem);
    }
}
```

`@RestControllerAdvice` only handles **exceptions for requests that reach Spring MVC**; if Nginx already rejected `client_max_body_size`, the advice never executes. The same `413` status may carry different bodies/headers depending on which layer returned it. When rejecting a streaming upload, the server may close the connection rather than draining the entire body to keep keep-alive alive; test clients must tolerate that.

## 8. Cross-Layer Testing: Right Measurement Point, Right Failure Mode

### 8.1. MockMvc Proves Spring Logic, Not the Gateway

JUnit 5 + Spring Test verifies `ImportPreviewController` with payloads over 1 MiB; using `MockMvcBuilders.standaloneSetup(...)` intentionally avoids TLS/sockets/proxies:

```java
package example.orders.api;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class ImportPreviewControllerTest {
    private final MockMvc mvc = MockMvcBuilders.standaloneSetup(
        new ImportPreviewController(new ObjectMapper())).build();

    @Test
    void rejectsActualBodyLargerThanOneMebibyte() throws Exception {
        byte[] large = new byte[1024 * 1024 + 1];
        mvc.perform(post("/api/import-previews")
                .contentType(MediaType.APPLICATION_JSON)
                .content(large))
            .andExpect(status().is(413));
    }

    @Test
    void acceptsValidSmallJson() throws Exception {
        mvc.perform(post("/api/import-previews")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"productIds":["sku-7","sku-8"]}
                    """.getBytes(StandardCharsets.UTF_8)))
            .andExpect(status().isOk());
    }
}
```

**Test limitations:** `standaloneSetup` lacks full Spring Security, servlet connectors, and networking. Thus it **does not prove** `client_max_body_size`, real multipart parser behavior, TLS SAN validation, gateway `Content-Length`/chunked framing, or socket timeout ordering. Those require real-HTTP/TLS integration tests matching deployment configs.

### 8.2. TLS/HTTP Integration via curl with Certificate Verification

In a test environment where Nginx listens on loopback with an `api.example.test` certificate issued by a test CA:

```bash
curl --verbose \
  --resolve api.example.test:443:127.0.0.1 \
  --cacert test-pki/edge-ca.pem \
  -H "Authorization: Bearer ${TEST_ACCESS_TOKEN}" \
  https://api.example.test/api/orders/ord-42
```

`--resolve` overrides only DNS resolution, **preserving the TLS hostname and `Host`**, enabling SAN/CA verification even locally. **Never use `-k`/`--insecure`** to turn a broken certificate setup into a passing test. For edge mTLS, pass `--cert`/`--key` with test certs, then test wrong-CA, expired, or missing client certs; TLS handshake failure **is distinct from** HTTP 401/403 after handshake.

To test the gateway body limit (using a fixture **created ahead of time in the test**):

```bash
curl --resolve api.example.test:443:127.0.0.1 \
  --cacert test-pki/edge-ca.pem \
  -H "Authorization: Bearer ${TEST_ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  --data-binary @payload-over-12m.bin \
  --output response-body.txt \
  --write-out 'status=%{http_code}\n' \
  https://api.example.test/api/import-previews
```

Expect the edge to reject (typically `413`) **before forwarding**; cross-check gateway and Spring request/trace counters to confirm zero side effects. With a 2 MiB payload, Nginx's 12 MiB cap passes it through, while the **1 MiB JSON handler** must return `413`; both tests produce the same HTTP status at **two different boundaries**. `payload-over-12m.bin`/`response-body.txt` are illustrative fixture/command paths, not files created by a worker.

### 8.3. Required Test Case Matrix

| Case | Setup | Evidence/expectation |
| --- | --- | --- |
| **TLS-1** | Wrong SAN hostname or CA | Client rejects TLS, **never** use `-k`; zero business execution |
| **TLS-2** | mTLS required but client cert missing/invalid | Handshake fails; do not assume Spring returns HTTP 401 |
| **PROXY-1** | Caller sends spoofed `X-Forwarded-Proto`, `Forwarded`, `X-Forwarded-Client-Cert` | Edge overwrites/strips, backend ignores spoofed identity |
| **PROXY-2** | Backend port called directly from outside | Network policy denies; cannot bypass auth/limits |
| **BODY-1** | 1 MiB + 1 byte JSON or chunked without `Content-Length` | Backend rejects 413, no unbounded read/write |
| **BODY-2** | 9 MiB single file in multipart when limit is 8 MiB | Spring rejects, cleans temp files; edge may still accept the request |
| **BODY-3** | Small compressed JSON expanding massively, deep JSON nesting | Decompression/parser limits block, no OOM |
| **HEADER-1** | Oversized Cookie/Authorization headers | 431 or controlled connector rejection |
| **TIME-1** | Client trickles request body slowly | Request-body timeout triggers; socket not held indefinitely |
| **TIME-2** | Upstream disconnects or sends no headers/bytes | Proxy returns 502/504 per failure; app counters differ from gateway |
| **TIME-3** | Controller streams chunks slowly | Verify **idle timeout** vs. **hard deadline** |
| **RETRY-1** | POST commits then gateway/client drops response | Retry with same idempotency key causes zero duplicate side effects |
| **OPS-1** | Deployment updates certs and limits | Canaries, logs, metrics, rollback, and new connections succeed |

HTTP framing violation tests (conflicting `Content-Length`/`Transfer-Encoding` headers, cross-parser request smuggling) must follow **authorized protocol test suites** on test infrastructure. Run patched gateways/servers configured to reject ambiguous framing instead of writing ad hoc HTTP header parsers inside controllers.

### 8.4. Do Not Confuse Tools and Verification Scope

- `MockMvc`: request mapping, validation, Spring statuses/Problem Details, filter policies within a full Spring context.
- Real HTTP to embedded Tomcat: connector behavior, request streaming, socket closure, JWT filter chain, app-level body limits if configured.
- Real HTTPS via ingress/gateway: TLS cert/SAN, forwarded headers, edge body/header limits, upstream TLS verification, per-hop timeouts.
- Fault injection to DB/downstreams: pool/SQL wait behavior, cancellation, post-commit timeouts, retries/idempotency.
- Bounded load tests: memory/temp disk usage, thread/connection pool saturation, p95/p99 latency, and HTTP 413/429/5xx under load.

Do not treat a green `MockMvc` run as proof of TLS or proxy testing. Do not run security fault tests against production without explicit authorization.

## 9. Observability and Runbook: Pinpointing Which Layer Returned an Error

### 9.1. Minimum Metrics/Logs at Each Boundary

| Layer | Recommended signals | Explanation |
| --- | --- | --- |
| Edge/CDN | TLS handshake failures, request/response sizes, 413/431, request duration | Requests may terminate before reaching gateway |
| Gateway/ingress | Upstream connect/response timings, gateway status vs. upstream status, 502/504 | Distinguishes gateway-generated errors from proxied errors |
| Spring server | `http.server.requests`, p95/p99, active/queued threads, 413/5xx | Observes only requests that reached Spring |
| Multipart/parser | Request rejections, temp disk usage, parser errors, decompression ratio | Prevents unbounded memory/disk growth |
| DB/HTTP client | Pool acquisition, statement latency, outbound timeouts, retry attempts | Explains root of tail latency and saturation |
| Business operations | Idempotency replays, operation statuses, outbox backlog, duplicate side effects | Detects timeouts that committed or stalled workflows |

In Nginx, log **edge request ID**, request time, upstream response time/status, and request/response byte counts; correlate edge-issued `X-Request-Id` with Spring trace IDs. **Never** log raw JWTs, cookies, signed URLs, PII bodies, or certificate private keys. Metric labels should use **route template**, status group, and bounded dependency names; never attach `orderId`, userId, or idempotency keys to avoid unbounded cardinality and data leaks.

Specifically, if a client reports a timeout while Spring **has no request log**, inspect CDN/gateway/TLS/body limits before blaming the service. If the gateway returns 504 yet Spring committed the transaction, inspect the **business outcome/DB idempotency record** rather than marking the operation failed solely from the gateway status.

### 9.2. Short Symptom-Based Runbooks

1. **TLS handshake failure:** verify hostname/SAN/CA, chain, expiry, protocol, SNI, trust bundle, and client cert for mTLS; test a fresh connection with hostname verification.
2. **413/431 spike:** separate gateway vs. app status; inspect API operation, body/header sizes, multipart boundaries, gzip ratios, temp disk; raise limits only after confirming business need and memory/disk budgets.
3. **504 while app keeps running:** compare gateway timeouts with app/DB/outbound durations; separate idle vs. hard caps; check idempotency replays, pool waits, and side effects.
4. **HTTP/HTTPS redirect loop:** check spoofed forwarded host/proto, trusted proxy networks, TLS termination topology, and Secure cookies.
5. **Hanging SSE/uploads:** check buffering, slow client behavior, stream cleanup, idle timeouts, and open socket counts.

Roll out cert, proxy limit, and timeout changes via **canary**, checking metrics/traces and keeping a rollback plan. Avoid raising timeouts across the board when upstream is overloaded; that holds connections open longer and spreads failures.

## 10. Case Study Exercise: Deploying Order API Behind a Gateway

**Context:** `Orders Service` runs Spring Boot 3 on port 8080 inside a cluster; only Nginx ingress can connect. Public URL is `https://api.example.test`. The API exposes:

```text
POST /api/orders                   JSON <= 1 MiB
POST /api/orders/{id}/attachments  multipart: file <= 8 MiB, total <= 10 MiB
GET  /api/orders/{id}              paginated / field-bounded JSON
POST /api/orders/{id}/submit       side-effecting, requires idempotency
```

The edge caps body size at 12 MiB; the JSON controller enforces 1 MiB; Spring multipart caps at 8/10 MiB. A normal request has a 7-second application deadline and 12-second HTTP client total timeout; Inventory API is an upstream with a 3-second max timeout. Nginx `proxy_read_timeout` is 9 seconds (idle). Assume all layers are configured as illustrated in this lesson.

**Questions:**

1. Diagram the TLS topology when the gateway terminates client TLS and calls the backend over internal HTTP. Name two changes required to enable TLS re-encryption with hostname verification. What goes wrong if the backend accepts `X-Forwarded-Proto` directly from the Internet?
2. Explain behavior for (a) 1 MiB + 1 byte JSON; (b) multipart containing one 9 MiB file, 9.5 MiB total; (c) 13 MiB HTTP payload; (d) chunked request lacking `Content-Length` that exceeds the limit.
3. Client receives `504` on `POST /submit`; the server already wrote the order and outbox, but the proxy timed out before receiving the response. What must the client do to **avoid** creating a second order/submission?
4. Why does `proxy_read_timeout 9s` **not** prove "every request responds within at most 9 seconds"? Propose where to enforce the 7-second hard deadline and how to measure client/ingress/service.
5. Write at least six tests: one TLS test, two content-limit tests, one header-spoof test, one slow-response test, and one retry-after-response-loss test. Each must state the **observation point** and side-effect expectations.

### 10.1. Solution Guide and Grading Criteria

**Q1:** current topology is `client --HTTPS--> Nginx --private HTTP--> Spring`; for re-encryption: `proxy_pass https://...` and **enable upstream CA/hostname verification** (`proxy_ssl_verify on`, trusted CA, `proxy_ssl_name` matching SAN). `X-Forwarded-Proto` cannot be trusted from public callers; the edge must overwrite it, and the backend must accept traffic only from the proxy.

**Q2:** (a) proxy accepts since under 12 MiB, but the JSON handler rejects `413`; (b) proxy accepts if actual body is under 12 MiB, but Spring multipart rejects because file > 8 MiB; (c) edge rejects early, typically `413`, Spring never sees the request; (d) must still cap by actual bytes read, never skip limits due to missing Content-Length. When the proxy closes the socket mid-upload, the client may see a connection error instead of a standard JSON body.

**Q3:** client keeps **the same idempotency key, payload, and scope**, querying the authoritative operation/resource or replaying per contract; never invent a new key just because 504 arrived. Verify in the database that **one logical submission/outbox event** exists, not merely a `201/202` response.

**Q4:** Nginx `proxy_read_timeout` waits between consecutive upstream reads. Hard business deadlines must be enforced in the application/workflow or a gateway supporting total duration, paired with cancellation/transaction-safe state; ingress and app metrics must separate `gateway 504`, `application 503`, DB/pool timeouts, and client cancellations.

**Q5:** test via real HTTPS with test CA and hostname, upload through edge, chunked/body caps in backend, spoofed forwarded headers rejected by identity policy, slow-sending stub upstream, and POST commit followed by dropped response. For pre-processing rejections, verify **zero DB side effects**; for post-commit response loss, verify **zero duplicate side effects**.

## 11. Final Pre-Release Checklist

- [ ] Clear diagram of every TLS hop, cert/CA/SAN, mTLS policy, and rotation owner; hostname verification verified on fresh connections.
- [ ] Backend has no unauthorized path bypassing ingress; forwarded headers accepted only from trusted proxies.
- [ ] Content limits align across CDN/gateway/connector/multipart/JSON parser; checks cover actual bytes read, decompression, and temp disk.
- [ ] Distinguish 408, 413, 414, 415, 431, and 429 from 502/503/504 and TLS/transport errors lacking HTTP responses.
- [ ] Table of **idle timeouts vs. hard deadlines** across client, gateway, servlet, JDBC, and outbound HTTP; reserve time to send responses.
- [ ] Bounded retries; side-effecting POSTs protected by idempotency/durable outcomes and status lookup on timeout.
- [ ] Proxy and Spring errors measured separately; observe p95/p99, 413, 431, 502/503/504, pool pending, temp disk, and trace correlation.
- [ ] Ran MockMvc, HTTP integration, and real-TLS/gateway tests; including spoofed headers, oversized chunked, multipart, slow upload, timeout, and retry-after-commit.
- [ ] Canary/rollback, dashboards, and owners assigned for TLS, body limits, and timeout configs.

**Conclusion:** TLS termination defines the **trust boundary**, body/header limits protect **each hop's resources**, and timeouts define **how long each layer waits**. An operationally sound Java/Spring REST API sets consistent policies, tests at the **layer that actually handles each concern**, and preserves HTTP/idempotency semantics even when the gateway closes the connection before business work finishes.

### Authoritative References

- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) and [RFC 6797 – HSTS](https://www.rfc-editor.org/rfc/rfc6797).
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (413, 408, 502/503/504, idempotency); [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585) (431) and [RFC 9457 – Problem Details](https://www.rfc-editor.org/rfc/rfc9457).
- [Nginx – HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html) (`client_max_body_size`, `client_body_timeout`) and [Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) (`proxy_*_timeout`, buffering, upstream TLS).
- [Spring Boot – Multipart Support](https://docs.spring.io/spring-boot/reference/web/servlet.html) and [Spring MVC – Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers).
- [Java HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) and [HttpRequest API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.html).
