# Testing Through Intermediaries Instead of Calling Origin Directly

An HTTP request rarely travels directly from the user's application to the final processing program. Along the path there may be a **forward proxy, CDN, WAF, load balancer, reverse proxy, API gateway**, or service-mesh proxy. Therefore, passing tests when calling the origin server directly **does not prove** that real-world clients will receive the right result.

For example: calling `http://origin.internal:8080/v1/products/7` returns `200 OK`, yet calling `https://api.example.test/api/products/7` returns `504 Gateway Timeout`. The two checks use different paths, domain names, TLS, routing, timeouts, and caching policies. To verify HTTP request–response communication, you must observe **external inputs**, **intermediate hops**, and **actual outputs reaching the client**.

This lesson belongs to the **Communication Testing** topic of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module: understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; and from there testing the accurate semantics of caching, redirects, content negotiation, and transport failures.

## 1. Why Do Intermediary Layers Change Outcomes?

Diagram illustrating a common journey:

```mermaid
flowchart LR
    C["Client / browser"] --> E["CDN / WAF"]
    E --> G["Reverse proxy / API gateway"]
    G --> L["Load balancer / internal proxy"]
    L --> O["Origin / application"]
    O --> L
    L --> G
    G --> E
    E --> C
```

Each intermediary point can:

- **Select the destination:** based on `Host`, path, method, cookies, headers, or API version.
- **Modify the request:** add/strip headers, rewrite URL prefixes, decompress or buffer bodies per configuration.
- **Return a response itself:** serve from cache, block requests, redirect, rate-limit, or generate error pages; requests do not necessarily reach the origin.
- **Modify the response:** alter headers, compress, cache, rewrite `Location`, add cookies, or change how the body is transmitted.
- **Introduce additional failure points:** DNS, TLS, upstream timeouts, size limits, dropped connections, exhausted connection pools.

### Distinguishing Common Roles

| Component | Where does it typically sit? | What to test |
|---|---|---|
| **Forward proxy** | Client-side, configured by an organization or user | Client actually routes through proxy, access permissions, `CONNECT` for HTTPS, proxy timeouts and errors |
| **Reverse proxy** | In front of origin, receiving requests on public domains | Host, path routing, TLS termination, forwarded headers, body limits |
| **API gateway** | Entry point for a suite of APIs | Authentication, authorization, quotas, request transforms, status mapping, and timeouts |
| **CDN / HTTP cache** | Near clients, typically ahead of gateway | Cache hit/miss, TTL, `Vary`, revalidation, and never leaking private data |
| **WAF** | At edge or gateway | Blocking rules, error responses, valid requests falsely blocked |
| **Load balancer / service proxy** | Ahead of or between services | Backend selection, health checks, retries, keep-alive, and behavior when one node fails |

Multiple roles may coexist in one product; a device's product name does not tell you exactly what it did to HTTP. Testing must be based on the **running configuration and path**.

### Two Semantic Levels to Separate

**End-to-end** is what the client is promised: which public URL accepts which methods and data, what status, headers, and content it returns, how long it takes, and whether it can redirect or cache.

**Hop-by-hop** is the communication between two adjacent nodes: TCP/QUIC connections, TLS sessions, HTTP versions, timeouts, body framing, and headers applying only to one connection. A client may speak HTTP/3 to a CDN while the CDN speaks HTTP/2 to a gateway and the gateway speaks HTTP/1.1 to the origin. Never infer the origin's HTTP version from what the client sees.

Headers like `Connection` and the headers it nominates apply only to a single hop and must be handled at proxy boundaries. HTTP/2 and HTTP/3 forbid most HTTP/1.1 connection-specific headers. Conversely, `Content-Type`, `Cache-Control`, `ETag`, and most resource representations carry application-level meaning, though intermediaries may still validly transform them per policy.

## 2. Defining "Measurement Points" Before Testing

Suppose the sample system uses these conventions:

- **Public URL:** `https://api.example.test/api/products/7?lang=vi`.
- **Gateway:** rewrites `/api/products/7` to `/v1/products/7`.
- **Origin reachable only in test environments:** `http://origin.internal:8080/v1/products/7?lang=vi`.
- **API contract:** returns product 7 in JSON, status `200`, Vietnamese content when `lang=vi`.

Three observation points serve different goals:

| Test point | Question to answer | Limitation |
|---|---|---|
| **Direct to origin** | Does the handler process the request and return accurate data? | Bypasses CDN, public TLS, gateway, and edge rules |
| **Through a specific proxy/gateway** | Does the proxy route, forward headers/body, and handle errors properly? | May not reflect the client's full real route |
| **Public URL from a real client** | What result does the user receive across the full chain? | Requires per-hop logs/traces to isolate root causes |

Maintain **both origin tests and intermediary tests**: origin tests pinpoint application bugs; intermediary tests prove the client-facing contract. A suite running exclusively on `localhost` can miss domain, cookie, CORS, TLS, caching, and routing bugs.

Before running, confirm staging matches production closely; verify origin access if needed; know routes, certificates, caching policies, and timeouts; ensure edge/gateway/origin logs exist; and use test data/tokens. Use the same logical request for comparisons while accounting for intentional configured differences like path prefixes.

## 3. What Must Be Observed on Every Request–Response

Record the following at the **public entry point** and, where possible, at each hop:

| Category | Data to record / compare | Typical bug |
|---|---|---|
| URL and routing | Scheme, host, port, path, query string, selected upstream | Wrong backend, dropped query, misapplied prefix |
| Method | `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS` | Proxy allows only `GET`, rewrites or blocks methods unexpectedly |
| Status code | Final status and where the status originated | Origin returns `200` yet gateway returns `502`/`504`; edge emits `403` |
| Request headers | `Host` / `:authority`, `Accept`, `Content-Type`, `Authorization`, correlation ID | Lost auth, wrong virtual host, lost negotiation info |
| Request body | Data, content type, size, and streaming behavior | Truncation, `413`, waiting on body until timeout |
| Response headers | `Content-Type`, `Location`, `Set-Cookie`, `Cache-Control`, `Vary`, `ETag` | Redirect to wrong host, browser fails to resend cookie, cache serves wrong variant |
| Response body | Content and transfer encoding | JSON replaced by gateway HTML, truncated body, broken compression |
| Connection | DNS, TLS, ALPN, HTTP version, keep-alive, timeout | Certificate error, incompatible protocol, dropped connection |
| Timing | Total time, connect/TLS, time to first byte, upstream duration | Latency at edge vs latency at origin |

An error response may **not originate from the origin**. For example, `502 Bad Gateway` usually indicates the gateway received an invalid upstream response or could not connect as expected; `504 Gateway Timeout` indicates the gateway did not receive an upstream response in time. `503 Service Unavailable` can come from either the origin or an intermediary. Looking at status alone cannot identify which component failed.

## 4. Practicing with `curl`: Same API, Different Paths

The domain names `example.test` and `origin.internal` below are **hypothetical**; replace them with authorized staging addresses. Commands use common shell syntax; adjust quoting and file paths if running in PowerShell. Never place live tokens, cookies, or sensitive data into public traces.

### 4.1. Establishing an Origin Baseline

```bash
curl --verbose --include \
  -H 'Accept: application/json' \
  'http://origin.internal:8080/v1/products/7?lang=vi'
```

Verify response status, `Content-Type`, JSON content, and timing. This is the **application baseline**, not proof that the public path works.

### 4.2. Sending the Same Request via the Public Domain

```bash
curl --verbose --include \
  -H 'Accept: application/json' \
  'https://api.example.test/api/products/7?lang=vi'
```

Compare status, meaningful data, `Content-Type`, and contracted headers. Byte-for-byte equality is not strictly required: the edge may compress the body, add `Age`, change framing, or serve another representation per `Accept-Encoding`. Compare **client-observed semantics**, rather than treating the origin's connection headers as an absolute baseline.

To test a reverse proxy at a specific staging IP while preserving the public domain, SNI, and certificate validation, use `--resolve`:

```bash
curl --verbose --include \
  --resolve api.example.test:443:192.0.2.10 \
  'https://api.example.test/api/products/7?lang=vi'
```

`192.0.2.10` is an example documentation IP; replace it with your staging edge IP. Overriding `Host` alone via `-H 'Host: ...'` on HTTPS is **insufficient** to properly test SNI and certificate verification. Never disable TLS validation just to make a test pass.

### 4.3. Testing a Forward Proxy Properly

```bash
curl --verbose --include \
  --proxy 'http://127.0.0.1:3128' \
  --noproxy '' \
  'https://api.example.test/api/products/7?lang=vi'
```

For HTTPS over an ordinary HTTP forward proxy, the client issues `CONNECT api.example.test:443` and then negotiates TLS through the tunnel. The `200 Connection established` line (if shown) is the **proxy's response to CONNECT**, not the API's status. When a proxy merely tunnels, it cannot inspect inner HTTPS traffic; if an enterprise uses TLS inspection, behavior differs and an appropriate certificate trust chain is required.

### 4.4. Observing Redirects Step by Step

```bash
curl --include --verbose \
  'http://api.example.test/api/products/7?lang=vi'

curl --include --location --max-redirs 5 \
  'http://api.example.test/api/products/7?lang=vi'
```

The first command inspects the initial redirect response and `Location`; the second follows up to five hops to see the final target. Verify the redirect preserves the proper scheme, hostname, path, and query, has no loops, and does not accidentally leak `origin.internal`.

For methods with bodies, distinguish semantics: `303` directs the client to perform a retrieval request (typically `GET`); `307` and `308` require keeping method/body on redirect. Clients may switch `POST` to `GET` after `301`/`302` due to historical behavior. Therefore, test your specific client rather than assuming every redirect preserves the method.

### 4.5. Testing Content Negotiation and Caching

```bash
curl --include \
  -H 'Accept-Language: vi' \
  -H 'Accept: application/json' \
  'https://api.example.test/api/products/7'

curl --include \
  -H 'Accept-Language: en' \
  -H 'Accept: application/json' \
  'https://api.example.test/api/products/7'

curl --include --compressed \
  'https://api.example.test/api/products/7'
```

If the response genuinely depends on `Accept-Language`, shared caches must distinguish variants, for example using `Vary: Accept-Language`. If the response depends on `Accept` or `Accept-Encoding`, check those fields as well. Depending on the system, a `lang=` query may also determine language; in that case, test the exact variant key the API uses.

`--compressed` advertises support for compressed content and lets `curl` decompress on display; never use the decompressed body size to claim the wire `Content-Length` is wrong. `Age` or `X-Cache` can help identify caching, though they are product-dependent signals and not every cache emits them.

### 4.6. Testing Requests Carrying Bodies and Headers

```bash
curl --include --verbose \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"productId":7,"quantity":1}' \
  'https://api.example.test/api/cart/items'
```

Because of `--data`, `curl` sends `POST`. Verify the gateway permits the method, preserves the JSON body and required headers, avoids duplicate transaction writes, and returns the right status and validation errors. For bodies exceeding configured limits, identify **which layer** returns `413 Content Too Large`, whether the error response matches the contract, and whether the origin ever received the request.

### 4.7. Measuring Timings and Recording Diagnostic Traces

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/api/products/7'
```

`curl`'s metrics reflect client-observed timings. `time_starttransfer` includes network transit plus edge/server processing, so it **does not equal** handler execution time. Compare with proxy and origin measurements to pinpoint the slow hop. On Windows, replace `/dev/null` with an appropriate shell null destination if needed.

You can attach a test-environment `X-Request-ID` if supported, or use `traceparent` per distributed tracing conventions. Log this ID in access logs to correlate a request across hops. Never assume CDNs forward arbitrary custom headers automatically; verify the configuration.

## 5. Mandatory Testing Matrix Through the Real Path

Each row below should have at least one test targeting the **public URL**; add direct-origin tests when isolating bugs.

| ID | Scenario | Expected outcome / what to prove |
|---|---|---|
| **CT-01** | `GET`, `HEAD`, queries, and prefixed routes | Right backend; query preserved per contract; `HEAD` returns metadata with no response body |
| **CT-02** | `POST`/`PUT`/`PATCH` sending JSON, large uploads | Method and body unaltered unexpectedly; consistent size limits and errors |
| **CT-03** | `404`, `405`, `400` from application | Client receives meaningful status; proxy does not turn app errors into `200` or non-contract HTML |
| **CT-04** | `Authorization`, cookies, client IP info | Required headers reach the right place; access checked; sensitive data never cached in shared caches |
| **CT-05** | `Accept`, `Accept-Language`, `Accept-Encoding` | Right representation or `406` when required by design; `Content-Type`, `Content-Encoding`, and `Vary` consistent |
| **CT-06** | Cache miss, hit, expiration, `If-None-Match` | Response matches TTL; `ETag` and `304 Not Modified` handled properly; no wrong cached variant served |
| **CT-07** | HTTP → HTTPS, path redirects | `Location` points to public domain/scheme, no loops; post-redirect method follows status code |
| **CT-08** | TLS/certificates, HTTP/1.1 and HTTP/2 or HTTP/3 if supported | Valid SNI/certificate; client connects; protocol differences across hops do not corrupt content |
| **CT-09** | Slow, dead, or mid-drop origin | Gateway returns expected error/timeout; `502`/`503`/`504` distinguished by origin source; no infinite hangs |
| **CT-10** | Retries, rate limits, and side-effecting requests | `429`/`503` and `Retry-After` meaningful when used; unsafe actions never executed twice |
| **CT-11** | Streaming, SSE, downloads, or WebSockets if used | Proxy does not buffer indefinitely; client receives incremental data and detects completion/disconnect |
| **CT-12** | Browser sending cross-origin requests | `OPTIONS` preflight and CORS headers match actual origin, method, headers; tested in browser, not just `curl` |

Not every system needs all of CT-11 or HTTP/3. Your exact test set must reflect the protocols and features advertised by the product; remaining cases serve as a risk-check framework.

## 6. HTTP Pitfalls to Spot When Testing Proxies

### 6.1. Caching Changes Where Responses Come From

`GET /api/products/7` may be served from a CDN cache **without sending a new request to the origin**. Thus, fewer origin requests than client requests is not necessarily a bug. Determine the exact cache key (scheme, hostname, path, query, and `Vary` components), TTL, `Cache-Control`, `ETag`, and revalidation behavior.

With `If-None-Match`, a CDN may return `304 Not Modified` itself or query the origin. If responses are personalized by cookie/account, verify shared cache policies carefully; for instance, shopping cart data usually needs `Cache-Control: private` or `no-store` per security rules. Use `Cache-Control: no-transform` if the contract forbids intermediaries from transforming the representation.

**Failure scenario:** Client A requests `Accept-Language: vi`, the edge stores the Vietnamese response, yet the cache key ignores language; Client B requests English and receives Vietnamese. The origin may respond accurately every time when called directly. Tests must send both variants through the **same edge** and compare content alongside `Vary`, rather than testing isolated origin calls.

### 6.2. Scheme, Host, Client IP, and Trust Boundaries

A proxy may terminate TLS at the edge and send plain HTTP internally to the origin. If the application builds absolute links from the internal connection's scheme, it may emit:

```http
HTTP/1.1 302 Found
Location: http://origin.internal:8080/login
```

while the client expects a public HTTPS URL. Systems commonly use `Forwarded` (standard) or `X-Forwarded-Host`, `X-Forwarded-Proto`, `X-Forwarded-For` (widespread though non-standardized) to convey external route info.

**Trust only values set by proxies inside the trust boundary.** Internet clients can send spoofed `X-Forwarded-For` or `Forwarded` headers themselves. Gateways must overwrite/append according to trusted proxy chains before applications rely on them for auditing, URLs, auth, or rate limiting. Likewise, verify public `Host`/`:authority` matches routing and never leaks internal hosts in redirects or cookies.

### 6.3. HTTP Version and Body Framing Need Not Be Byte-Identical

In HTTP/1.1, bodies may use `Content-Length` or `Transfer-Encoding: chunked`. In HTTP/2/3, framing differs; proxies can reframe chunks and manage connections independently. Losing `Transfer-Encoding` on an HTTP/2 client **is not by itself an error**. Verify that the **full content and semantics** arrive intact, without truncation or infinite hangs.

When `Expect: 100-continue` is used, a client may wait for a provisional response before sending a large body; proxies may handle interim responses on their own hop. Test large uploads and early server rejections to catch hung connections, duplicated bodies, or broken timeouts.

### 6.4. Retries Must Not Create Unintended Duplicate Operations

Proxies may retry upstream failures, yet for side-effecting requests like order creation, retrying `POST` can create two orders if the upstream committed yet the response was lost. Enable retries only when matching method semantics and ensuring operation idempotency; if supported by the API, use `Idempotency-Key` and verify the same key creates no duplicate outcomes. `GET` must be semantically safe; `PUT` and `DELETE` are idempotent by HTTP definition, though real implementations still need testing.

Bound retry counts, total duration, and upstream load impact. For `429 Too Many Requests` or `503 Service Unavailable`, if the server provides `Retry-After`, test that clients interpret the timestamp or delay seconds properly.

### 6.5. Streaming and Disconnect Errors

SSE or long downloads may succeed directly against the origin yet fail behind a proxy that **buffers** until completion, hits idle timeouts, or cuts streams mid-flight. Verify **when the first chunk arrives at the client**, subsequent data cadence, and state after client cancellation. For WebSockets over HTTP/1.1, test the protocol upgrade handshake (typically `101 Switching Protocols`) and connection lifetime; HTTP/2/3 use different mechanisms, so do not force `101` expectations across all versions.

Logs in some reverse proxies (such as Nginx) contain internal code `499` when clients close connections early. This is **not a standard HTTP status code that clients receive**. Distinguish internal log codes from wire responses.

### 6.6. Browsers Enforce Extra Rules

`curl` sending cross-origin requests still reads responses; browsers can block JavaScript access if valid CORS headers are missing. For requests requiring preflight, test `OPTIONS` through the edge, `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Allow-Credentials` when credentials are used. Test from the application's real origin. Cookies also depend on `Secure`, `SameSite`, `Domain`, and `Path`; a `curl` test cannot substitute for browser behavior.

## 7. How to Isolate When Two Paths Produce Different Results

Suppose the origin returns `200` in 80 ms, yet users receive `504` after 30 seconds:

1. **Capture the public request:** URL, method, relevant headers, test body, timestamp, request/trace ID, and response status. Avoid logging tokens/passwords.
2. **Confirm the client reached the right edge:** does DNS resolve accurately, did SNI/TLS succeed, and does the public route match `Host` and path? If this step fails, application logs are not yet needed.
3. **Trace the request at each hop:** check access logs in CDN, gateway, load balancer, and origin for the request ID. If the origin never saw the request, check caching/blocking/routing/connectivity between hops. If the origin received and responded, check timeouts or response-return paths.
4. **Compare the actual request sent upstream:** method, path, query, `Content-Type`, auth, body length, and forwarding headers. Requests arriving at the origin may differ from client requests due to rewrites.
5. **Compare timings and status sources:** separate client duration, gateway upstream response time, and handler duration. If the gateway times out before the origin finishes, simply raising timeouts may mask capacity issues; evaluate the overall deadline too.
6. **Reproduce under control:** send the same payload to the origin and through the edge, isolating one layer in staging if permitted, and retest after configuration fixes.

A quick diagnostic flow:

```mermaid
flowchart TD
    A["Client hits error via public URL"] --> B{"Did origin see request?"}
    B -- "No" --> C["Check DNS/TLS, edge, cache, WAF, routing, and upstream connectivity"]
    B -- "Yes" --> D{"Did origin process and respond properly?"}
    D -- "No" --> E["Inspect how auth/headers/body were forwarded, plus app logs"]
    D -- "Yes" --> F["Check response path, timeouts, buffering, transforms, and connections"]
    C --> G["Rerun via public URL"]
    E --> G
    F --> G
```

For example, if the client receives `403` yet origin logs show nothing, a WAF/gateway may have rejected it; if the client receives an HTML `502` instead of the API's published JSON error, fix how the gateway generates or maps errors. Always find the **source of the response**, rather than blaming every status code on the origin.

## 8. Automating End-to-End Tests in Java

The JUnit 5 example below tests the **URL through a public gateway** (staging configured with valid DNS/TLS), verifying status and content type. Auto-redirects are disabled so unexpected `302`s from the gateway are caught immediately.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.api.Test;

class HttpViaGatewayTest {
    @Test
    void publicProductEndpointReturnsJson() throws Exception {
        try (var client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build()) {
            var request = HttpRequest.newBuilder(
                    URI.create("https://api.example.test/api/products/7?lang=vi"))
                    .header("Accept", "application/json")
                    .GET()
                    .build();

            var response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
            var contentType = response.headers()
                    .firstValue("Content-Type").orElse("");
            assertTrue(contentType.toLowerCase().startsWith("application/json"));
            assertTrue(response.body().contains("7"));
        }
    }
}
```

This snippet uses `try`-with-resources for `HttpClient` on **Java 21+**; on older Java versions, create the client outside `try`. The body assertion is illustrative only: real tests must parse JSON and verify schema, ID values, data types, and business rules. For authenticated endpoints, use test tokens and never print them in failure reports.

Combine three testing tiers in your pipeline:

- **Unit/API at origin:** handlers, validation, request–response mapping.
- **Integration via staging gateway/edge:** path rewrites, headers, bodies, auth, caching, timeouts, error mapping.
- **Smoke via user-facing path:** DNS, certificates, hostnames, redirects, browser/CORS where applicable.

Do not "mock" the gateway in tests intended to prove the gateway configuration itself works. Mocks belong in unit isolation; real-path tests must traverse real components or a representative staging environment.

## 9. Practice Exercises

**Scenario A — Wrong Language Received.** Origin returns Vietnamese for `Accept-Language: vi` and English for `en`. Through the CDN, the second request still receives Vietnamese. Identify possible causes and a confirming test.

*Hint:* Inspect the CDN cache key and `Vary`; call sequentially through the CDN with both headers, observing cache hit/miss, bodies, and origin logs. Do not blame application i18n logic when direct origin calls succeed.

**Scenario B — Redirect to Internal HTTP.** An HTTPS request through the gateway receives `Location: http://origin.internal:8080/login`. Find what needs fixing.

*Hint:* Check TLS termination, public hostname, trusted `Forwarded`/`X-Forwarded-Proto`, and how the app constructs absolute URLs. Use `curl -i` on the public endpoint to verify `Location` after fixing.

**Scenario C — Duplicate Order Created.** A `POST /orders` times out, yet the database has two orders with the same payload. List the hops to inspect.

*Hint:* Check retries in the gateway, client, queue, and application; correlate both executions with request IDs and idempotency keys. Evaluate the post-commit lost-response path and enforce safe retries.

## 10. Completion Criteria for a Communication Test Suite

An intermediary test suite is meaningful when it answers: **what did the real client send, which components received and possibly altered it, what did the client ultimately see, and at which hop did any failure begin**. Before considering it complete, verify:

- Tested the **public path** alongside the origin baseline, including exact host, scheme, path, query, and method.
- Verified **status, headers, and body** alongside redirects, content negotiation, caching, and request limits per API contract.
- Distinguished **origin-generated** responses from **proxy/CDN/gateway-generated** responses, with request IDs/logs/traces sufficient to locate the failure source.
- Verified TLS, HTTP versions, timeouts, retries, and connection limits of **each relevant hop**, without conflating them.
- Tested with **real browsers or clients** for behaviors `curl` does not enforce, especially CORS, cookies, and redirects.
- Both success and failure cases have **clear expectations and repeatability** in a representative environment.

The key principle of HTTP request–response testing is that **the contract is upheld where the client consumes it**, while every intermediary hop remains observable enough to diagnose breakages when the contract fails.
