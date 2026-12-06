# Distinguishing DNS Errors, Connection Errors, TLS Errors, and HTTP Error Responses

A client calls `https://api.example.test/orders/42` and receives the message "Request failed". That message **does not tell you** which layer failed: the hostname may not resolve, the TCP/QUIC connection may fail to establish, TLS may reject the certificate, or the server may have received the request and **actually returned an HTTP response** with status `404`, `503`, or `504`. These phenomena differ in **where they occur, what evidence is available, how to fix them, and how safe they are to retry**.

This lesson belongs to the **Timeouts and Errors** chapter, in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We will trace the HTTP request–response journey across URL, method, status code, headers, body, protocol versions, and connections; distinguish **DNS errors**, **connection/transport errors**, **TLS errors**, and **HTTP error responses**; and practice diagnosing with Java HttpClient, browsers, `curl`, and systems behind proxies/gateways.

## 1. First Principle: Was There a Real HTTP Response?

The most important question when starting debugging is:

> **Did the client receive an HTTP response with a valid status code and headers?**

If the answer is **no**, we are usually dealing with **DNS, transport, TLS, local timeouts**, or protocol errors occurring **before receiving a response**. In that case, **you cannot assert that the server returned `500` or `504`** solely from the exception.

If the answer is **yes**, the client received an HTTP response; next inspect the status, media type, body, and **which component generated that response**: origin server, reverse proxy, CDN, or API gateway.

| Observation | Is there an HTTP status from a response? | Example |
|---|---|---|
| Hostname cannot be resolved | Usually **no** | DNS `NXDOMAIN`, resolver timeout |
| TCP connect fails | **No** | Connection refused, unreachable, connect timeout |
| TLS handshake/server verification fails | Usually **no** from origin | Certificate mismatch, handshake failure |
| Client times out/aborts before response | Possibly **no** | `HttpTimeoutException`, `AbortError` |
| Proxy returns an error page | **Yes** | `502 Bad Gateway`, `504 Gateway Timeout` |
| Server rejects valid request at HTTP layer | **Yes** | `401`, `403`, `404`, `429` |
| Server fails during execution | **Yes**, if it can send a response | `500`, `503` |
| `200` received then body truncated | **Status exists**, but content incomplete | Premature EOF, stream reset |

**Having a status does not mean the body is complete.** A client can receive `200 OK` and then have the connection reset before downloading the full JSON. You must still handle **transport/body completeness errors** and not treat the result as successful.

## 2. Layer-by-Layer Journey of an HTTPS Request

For HTTPS using HTTP/1.1 or HTTP/2 over TCP and **opening a new connection**, a typical journey is:

```text
Application calls https://api.example.test/orders/42
    │
    ├── Parse URL, validate scheme/host/port
    │
    ├── DNS: hostname → one or more IP addresses
    │       └── If it fails: no HTTP request sent to origin yet
    │
    ├── TCP connect to IP:443
    │       └── If it fails: no HTTP response from origin yet
    │
    ├── TLS handshake and certificate/hostname verification
    │       └── If it fails: usually no HTTP request transmitted to origin yet
    │
    ├── Send HTTP request: method, path/query, headers, body
    │
    ├── Server / proxy / gateway processing
    │       └── May return status 4xx, 5xx...
    │
    ├── Receive response status + headers
    │
    ├── Receive full body / handle Content-Encoding
    │
    └── Parse JSON/HTML/file, verify application contract
```

This diagram is a **model for classifying failures**, not the mandatory exact behavior of every HTTP version:

- **Connection reuse:** DNS/TCP/TLS may already have completed in an earlier request.
- **HTTP/2:** multiple parallel request/response streams share one TCP/TLS connection.
- **HTTP/3:** uses QUIC/UDP and integrated TLS 1.3, bypassing the TCP three-way handshake.
- **Proxies:** there may be one **client → proxy** connection and another **proxy → upstream** connection; an upstream failure can be turned by the proxy into an HTTP status on the client side.
- **Streaming upload/HTTP/2:** the server may begin processing while the client is still sending the body; phases are not always strictly sequential.

### Decision Flow Diagram

```mermaid
flowchart TD
    A["HTTP call fails"] --> B{"Received HTTP status/headers?"}
    B -->|No| C{"Hostname resolved?"}
    C -->|No| D["Check DNS/resolver/cache"]
    C -->|Yes| E{"Transport connection completed?"}
    E -->|No| F["Check IP/port/route/firewall/connect"]
    E -->|Yes| G{"TLS verification succeeded?"}
    G -->|No| H["Check certificate/hostname/SNI/trust"]
    G -->|Yes| I["Check send/response wait timeouts, resets, and protocol"]
    B -->|Yes| J{"What is the status code?"}
    J -->|4xx| K["Request/auth/rate limit/contract"]
    J -->|5xx| L["Server/gateway/upstream"]
    J -->|2xx or 3xx| M["Check redirects, body completeness, parse"]
    K --> N["Read actual Content-Type + error body"]
    L --> N
```

**Point to retain:** a request failing at the network layer **does not automatically have an HTTP code**, while a real `504` can appear even when the browser → gateway connection works normally.

## 3. DNS Errors: Name Not Resolved to a Connection Target

DNS helps locate IP addresses or routing data associated with a hostname. Example:

```text
URL host: api.example.test
DNS lookup → IP address if found
TCP/QUIC connection to target address
```

`api.example.test` in this lesson is an illustrative hostname. When DNS lookup fails, the client usually **lacks a valid destination address to send the HTTP request to origin**.

### Common DNS Failure Types

| Symptom | Meaning | Where to check |
|---|---|---|
| `NXDOMAIN` | DNS answers that the queried name does not exist in the lookup context | Typo in hostname, zone/records, split-horizon DNS |
| `SERVFAIL` | DNS server failed to process the query as required | Resolver/upstream DNS, DNSSEC, service outage |
| DNS timeout | Resolver produced no answer in time | DNS server, network to resolver, resolver timeouts/retries |
| Stale DNS result | Cache/TTL or inconsistent address rollout | Multi-layer caches, TTL, DNS changes |
| IPv6 resolves, IPv6 network path broken | Not strictly a DNS failure | Inspect AAAA/A records, routes, and address selection |
| Internal name exists only on one network | Resolution depends on VPN/split DNS | VPN, DNS search domain, deployment environment |

**`NXDOMAIN` is not `404 Not Found`.** `NXDOMAIN` is a DNS reply; `404` is an **HTTP response** after communicating with an HTTP server.

### Successful DNS Can Still Fail to Connect

The resolver may return an IP address, yet:

- The server is not listening on port `443`;
- A firewall drops packets;
- Routing to that address does not work;
- IPv6 is broken while IPv4 works;
- A load balancer accepts connections while upstream backends are down.

Therefore, a valid DNS record **does not prove the API is ready**. After DNS, classify **transport connect** errors next.

### Cache and Connection Reuse

DNS is commonly cached by browsers, OSes, resolvers, or runtimes; HTTP connections may be reused without needing a new lookup. A request **showing no DNS phase** does not mean DNS was skipped improperly; the client may already hold an open connection.

Do not blame every post-deployment issue on "DNS caching" before checking the **actual selected IP, TTL, connection reuse, proxies, and upstream logs**.

## 4. Connection Errors: TCP/QUIC Cannot Reach the Endpoint

Once an address is available, the client must establish a connection to the IP and port (or via a proxy).

Example HTTPS over TCP:

```text
Client                         Server:443
   │ -------- SYN ----------> │
   │ <----- SYN/ACK ---------- │
   │ -------- ACK ---------->  │
         TCP established
```

Common errors:

| Error type | Typical description | Distinguishing clue |
|---|---|---|
| **Connection refused** | Host/network device actively rejects connection, e.g., no process listening on port | Usually reports relatively quickly |
| **Connect timeout** | Connection did not complete before deadline | Usually waits until connect timeout expires, then errors |
| **Network/host unreachable** | No route / host unreachable per network routing | May be reported by network stack |
| **Connection reset** | Existing connection was reset | Can occur both before and after HTTP headers |
| **Broken pipe/write failure** | Unable to keep writing bytes to connection | Can happen while sending upload/body |
| **Connection closed/early EOF** | Peer closed before complete message | Inspect request/response framing |
| **Proxy connect failure** | Proxy cannot reach origin/upstream | Browser may get a proxy-generated HTTP error, or a transport error to proxy |

**Refused differs from timed out.** "Connection refused" suggests an active refusal signal; "connect timed out" suggests establishment never finished in time. Specific logs and exceptions vary by OS, firewall, proxy, and tool.

### HTTP/3/QUIC Does Not Use TCP Connect

HTTP/3 uses QUIC over UDP and integrates TLS 1.3 into QUIC connection establishment. Never read a **QUIC handshake failure** as if it were definitely a refused TCP `SYN`. Identify the actual protocol, fallback behavior to HTTP/2, UDP filtering, and client metrics.

### Successful Connection Does Not Mean Successful Response

A successful TCP handshake only builds the transport pipe; TLS can still fail, the HTTP server can return `401` or `500`, or the body can be cut off. **Do not equate "port 443 is open" with "API is healthy"** without sending and verifying an appropriate request.

## 5. TLS Errors: Transport Exists, Trusted HTTPS Channel Does Not

For HTTPS over TCP, after connecting, client and server negotiate TLS. The client must verify the certificate and hostname to ensure it is talking to the right party.

### Key Causes

| Cause | Typical symptom | Proper fix |
|---|---|---|
| Certificate expired/not yet valid | Certificate validity error | Renew certificate, check system clock |
| Hostname mismatch | Certificate does not match host in URL | Fix URL/certificate/SNI, never skip verification |
| Missing/untrusted CA chain | Trust path/PKIX failure | Configure valid trust store and certificate chain |
| TLS protocol/cipher mismatch | Handshake failure/alert | Check TLS versions and cipher suites |
| Wrong SNI/routing | Server selects wrong certificate or virtual host | Check SNI and hostname |
| mTLS missing client certificate | Server rejects handshake or requests auth | Configure allowed client certificate/CA |
| TLS handshake timeout | Negotiation did not complete before deadline | Investigate network, RTT, packet loss, overloaded proxy/server |
| ALPN/protocol mismatch | Unable to agree on application protocol | Check HTTP/1.1/2/3 and ALPN configuration |
| Misconfigured proxy/HTTPS interception | Certificate replaced, chain/trust mismatch | Verify legitimate proxy and org policy |

**Certificate validation errors are not timeouts.** Raising connect timeout from 1 to 30 seconds will not make an expired certificate valid.

### Do TLS Failures Have an HTTP Status?

If the client connects **directly to an HTTPS origin** and the TLS handshake fails before sending the HTTP request, there is usually **no HTTP response from origin**.

However, if the client talks through a proxy, there may be an **HTTP response from the proxy** (e.g., when establishing an HTTP CONNECT tunnel fails), or the proxy may finish TLS with the client and hit a TLS error **on the proxy → origin hop**. The client can then receive a real `502` or `504` from the proxy. Always ask **which hop suffered the TLS failure**.

### Do Not Disable TLS Verification to "Fix Network Errors"

Options like `curl -k`/`--insecure` skip server certificate verification within the tool's conditions. This is **not a production solution**: the client can silently connect to the wrong server, exposing tokens, cookies, and private data.

When certificates fail, fix the **hostname, trust chain, clock, certificate, SNI, or proxy**, rather than forcing the client to trust every server.

## 6. HTTP Error Responses: The Server or Gateway **Did Reply**

An HTTP response with an error status is still **a valid protocol-level response** if status, headers, and framing are transmitted properly.

For example, the client sends:

```http
GET /orders/unknown HTTP/1.1
Host: api.example.test
Accept: application/json
```

The server returns:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Order was not found."
}
```

We **received an HTTP response**. DNS, connect, and TLS along the path to the responder worked well enough to deliver this message.

### `4xx` and `5xx` Have Different Scopes

| Class | General meaning | Examples |
|---|---|---|
| **`4xx`** | Server cannot or will not process the request under client/request conditions | `400`, `401`, `403`, `404`, `408`, `409`, `413`, `415`, `422`, `429` |
| **`5xx`** | Server/gateway failed to fulfill the request due to server-side error or state | `500`, `502`, `503`, `504` |

This grouping does not mean every `4xx` is a "client bug" and every `5xx` is backend source code crashing. A `408` can come from a server **not receiving the complete request**; a `502` can occur because a **proxy failed to connect/receive a valid message** from upstream; `503` can reflect maintenance or overload.

### Error JSON Is a Contract, Not an HTTP Requirement

Error responses using `application/problem+json` (RFC 9457) help clients handle errors uniformly, yet not all servers support it:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30

{"type":"about:blank","title":"Service Unavailable","status":503}
```

A CDN may return `text/html` HTML on upstream errors. **Do not invoke a JSON parser solely because the request sent `Accept: application/json`**; always check **response status** and **actual `Content-Type`**.

## 7. Status Codes Commonly Confused with Network Errors

| Status | Primary meaning | What it does not prove |
|---|---|---|
| `400 Bad Request` | Request rejected due to syntax, structure, or request conditions per server | Not a DNS error |
| `401 Unauthorized` | Lacks valid authentication credentials; often includes `WWW-Authenticate` when applicable | Does not mean TLS connection broke |
| `403 Forbidden` | Server understood request but refuses authorization | Not TCP connection refused |
| `404 Not Found` | Resource representation absent/not disclosed | Not DNS NXDOMAIN |
| `408 Request Timeout` | Server did not receive a complete request in time | Not every client read timeout |
| `429 Too Many Requests` | Rate limit | Not synonymous with network timeout |
| `500 Internal Server Error` | Unexpected server-side error | Does not automatically point to DB, TLS, or DNS |
| `502 Bad Gateway` | Gateway/proxy received invalid response from upstream while acting as gateway | Not specifically "DNS failed to resolve" |
| `503 Service Unavailable` | Temporarily unavailable, e.g., overload/maintenance | Does not guarantee retry will succeed |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely required upstream response | Does not prove upstream failed to commit |

**`502` and `504` do not pinpoint the exact failing phase** from the number alone. When a gateway fails to connect to upstream or hits upstream TLS errors, the specific code returned can vary by implementation and policy. Gateway traces and error logs are the source to inspect.

### `408` and Local Timeouts

`408 Request Timeout` relates to the server not receiving a complete request within the time it was prepared to wait. When **Java HttpClient** times out waiting on DNS/connect/response, it does not "return `408`" to itself; it normally throws an exception.

### `504` and Already-Created Data

A gateway timeout does not prove the backend server did not process the request. A `POST /payments` may already have committed while the gateway lost the response or timed out waiting. **Never blindly retry side-effecting operations just because you see `504`.**

## 8. Proxies, CDNs, and Load Balancers Can Turn Internal Failures into External Statuses

Consider:

```text
Browser ──TLS──> CDN ──TLS──> API Gateway ──TLS──> Orders
       hop A          hop B           hop C
```

Suppose the browser established TLS to the CDN successfully:

- **Orders DNS fails at the gateway:** the browser may still receive a `502` or another error response generated by the gateway/CDN.
- **Gateway cannot TCP-connect to Orders:** the browser may receive `502`, `503`, or `504` depending on failure type and gateway config.
- **TLS between gateway and Orders fails:** the browser usually **does not see hop C's TLS exception**; it may receive an HTTP error from the gateway.
- **Orders returns `404`:** the gateway may pass through `404` and Orders's body, or apply a policy transforming the response.
- **Browser cannot resolve CDN hostname:** no HTTP response from CDN; this is a browser-side DNS error.

**Seeing only an edge HTTP error from the browser cannot tell you exactly what failed upstream.** Combine request IDs, traces, proxy logs, and application logs.

### Proxy Error Pages May Be HTML

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad Gateway</body></html>
```

The response `Content-Type` governs how the body is parsed. If a client runs `JSON.parse` on this HTML and gets a `SyntaxError`, the parser error is a **secondary symptom** of the HTTP error response, not the root cause of the `502`.

### Status Sent, Then Body Corrupted

A gateway already sent:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 1200

[first 200 bytes of JSON]
```

and then lost upstream. It cannot retroactively switch the sent status to `504` in the same response. The client may report **truncated body, connection reset, or JSON parse error**, even after observing `200`.

Verify **length/framing and end-of-stream**, especially for downloads, streaming, and financial data.

## 9. Transport Errors During Body Transmission

Not all network errors occur **before** sending a request.

### Request Not Finished Sending

With a large upload:

```http
POST /files HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 5000000

[upload bytes in flight]
```

The connection may reset after sending only part of the body. The client sees a write/connection error and does not know how much the server received. For streaming endpoints, the server might also generate an error response before finishing reading the upload.

### Response Headers Received, Body Missing

If `Content-Length: 1200` yet EOF occurs after reading 200 bytes, the body is **incomplete**. If HTTP/1.1 uses chunked transfer coding, a valid terminating chunk must arrive. In HTTP/2/3, end-of-stream and stream resets carry corresponding semantics.

**Whether a JSON parser succeeds does not replace framing checks.** Applications should generally rely on the HTTP library to detect incomplete bodies, then handle transport and schema errors rather than arbitrarily splicing a new response onto an old partial body.

### Timeout Does Not Prove the Server Never Received the POST

If the server creates an order successfully and then the connection drops before the client reads the response, the client may see an `IOException`. At that point, the business state is **uncertain to the client** (*ambiguous outcome*), not "failed". When retrying a POST, you need a server-enforced idempotency key or status lookup/reconciliation.

## 10. DNS, Connect, TLS, and HTTP Timeouts Are Different Deadlines

Within a single logical operation, multiple timers may be configured:

| Limit | Typical scope | Not equivalent to |
|---|---|---|
| DNS lookup timeout | Hostname resolution per resolver/client | Response timeout |
| Connect timeout | Establishing new transport connection | TLS validation, body read |
| TLS handshake timeout | Completing security handshake | Expired certificates fixing themselves |
| Request write timeout | Sending headers/body | Server processing timeout |
| Response/header timeout | Waiting for status/headers/first byte per client | Downloading full response body |
| Read idle timeout | Waiting for stream data over an interval | Total completion time for whole file |
| Per-attempt timeout | One HTTP invocation | Whole retry/redirect chain |
| Overall operation deadline | From operation start to usable result | A single socket-level timer |

Example:

```text
Client total budget:      3000 ms
DNS:                       80 ms
TCP connect:              100 ms
TLS handshake:            130 ms
Upload request:            40 ms
Gateway/server wait:      900 ms
Read complete body:       300 ms
Parse/validate:            50 ms
Total elapsed:           1600 ms
Remaining:               1400 ms
```

This is a sequential example to illustrate budgeting. Real observed metrics can be **nested/overlapping**; do not add server processing time onto TTFB if TTFB already includes waiting on the server.

### One Shared Deadline Across Steps

```text
remaining = totalBudget - elapsedFromStart
phaseTimeout = min(localCap, remaining - completionMargin)

if phaseTimeout <= 0:
    do not start new phase/attempt
```

Within one process, measure elapsed time with a monotonic clock like Java `System.nanoTime()` or `performance.now()`. Do not grant a fresh 3 seconds to a redirect or retry when the entire operation only has a 3-second budget.

## 11. Rules for Choosing Retries: Classify Error First, Evaluate Safety Second

Not every error should be retried, and **a successful retry does not automatically guarantee business-logic safety**.

| Error/signal | Can retry? | Conditions to consider |
|---|---|---|
| Transient DNS timeout or SERVFAIL | Possible | Did resolver/network recover? Budget left? |
| NXDOMAIN due to wrong URL | Usually no | Fix hostname/configuration |
| Connection refused while service starts | Possible, bounded | Health/readiness, backoff |
| Transient connect timeout | Possible | Retry quota, alternate IP, network policy |
| Certificate expired/hostname mismatch | **Do not auto-retry** | Fix certificate/trust/host |
| TLS handshake timeout on flaky network | Possible after diagnosis | Never disable certificate verification |
| HTTP `400`/`401`/`403`/`404` | Usually do not retry identical body | Fix input/auth/permissions/route |
| HTTP `429` | Per policy | Rate limit, `Retry-After`, and deadline |
| HTTP `503` | Possible | Backoff/jitter, server load, and `Retry-After` |
| HTTP `504` | Possible for GET/idempotent operations | Backend may still be processing |
| POST sent, response lost | **Do not retry blindly** | Idempotency, status lookup |

### Retries Must Respect One Deadline

An example:

```text
Total budget: 3000 ms
Attempt 1: DNS succeeded, connect timeout after 1000 ms
Backoff: 200 ms
Remaining: 1800 ms
Attempt 2: at most 1800 ms before margin, not a fresh 3000 ms
```

Add **exponential backoff with jitter**, max attempt caps, and avoid overlapping retries across client/gateway/backend. If `Retry-After` arrives and the requested wait **exceeds remaining budget**, the current operation should terminate rather than waiting unboundedly.

### If Failure Occurs After the Request Leaves the Client

You cannot always tell from an exception whether the server received the request. Even when the client sees a connection close before any response, request bytes may already have reached the server or been forwarded by a proxy. Only retry a side-effecting POST when the API provides idempotency or a suitable status verification mechanism.

## 12. Java HttpClient: Pre-Response Failures Are Exceptions, HTTP Errors Are Statuses

In Java 11+, `java.net.http.HttpClient` provides two key settings:

- `HttpClient.Builder.connectTimeout(Duration)`: bounds establishing **new connections** per Java HttpClient semantics.
- `HttpRequest.Builder.timeout(Duration)`: timeout for **one request** per library semantics; it does not share a deadline across multiple application requests/retries.

Java does not expose a standard set of setters on `HttpClient.Builder` named `dnsTimeout`, `tlsHandshakeTimeout`, and `responseHeaderTimeout` for every phase. Specific errors may be surfaced via **exception classes or cause chains**.

### Runnable Example with JDK 17+

The program below performs an illustrative GET. Replace the URL with an endpoint you are authorized to call when running for real:

```java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.UnknownHostException;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLException;
import javax.net.ssl.SSLHandshakeException;

public final class HttpFailureClassifier {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        try {
            HttpResponse<byte[]> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

            // HTTP response RECEIVED. Even for 404/503, send()
            // normally returns HttpResponse instead of throwing IOException.
            int status = response.statusCode();
            String type = response.headers()
                .firstValue("Content-Type").orElse("");

            System.out.println("HTTP status: " + status);
            System.out.println("Content-Type: " + type);
            System.out.println(
                "Body byte count: " + response.body().length
            );

            if (status >= 500) {
                System.err.println(
                    "HTTP server/gateway error response"
                );
            } else if (status >= 400) {
                System.err.println("HTTP client error response");
            } else if (status >= 300) {
                System.out.println("HTTP redirect/other 3xx");
            } else {
                System.out.println("Other HTTP response");
            }

        } catch (UnknownHostException e) {
            System.err.println(
                "Name resolution failure: " + e.getMessage()
            );
        } catch (HttpConnectTimeoutException e) {
            System.err.println(
                "Connection establishment timeout"
            );
        } catch (ConnectException e) {
            System.err.println(
                "TCP connection failure: " + e.getMessage()
            );
        } catch (SSLHandshakeException e) {
            System.err.println(
                "TLS handshake/certificate failure"
            );
        } catch (SSLException e) {
            System.err.println(
                "TLS transport/protocol failure"
            );
        } catch (HttpTimeoutException e) {
            System.err.println(
                "HTTP request timeout: " + e.getMessage()
            );
        } catch (IOException e) {
            System.err.println(
                "Other network/I/O failure: " +
                e.getClass().getSimpleName()
            );
        }
    }
}
```

**Reading the results accurately:**

- `statusCode() == 404` is an **HTTP response**; not `UnknownHostException`.
- `statusCode() == 504` is an **HTTP response returned by an HTTP component**; not `HttpTimeoutException` auto-mapped to 504.
- `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`, so place the specific `catch` **before** the general timeout `catch`.
- `SSLHandshakeException` is a subtype of `SSLException`; place the specific branch before the general branch.
- `UnknownHostException`, `ConnectException`, and TLS exceptions may appear directly **or wrapped inside a cause chain** depending on implementation, transport, and proxies. This code only illustrates top-level exception classification; production applications should log the cause chain safely.
- `BodyHandlers.ofByteArray()` loads the entire body into RAM. Use only for size-bounded responses; large files require streaming handlers and deadline/byte controls.
- A reused connection may skip running a new connect, so `connectTimeout` cannot serve as a total request deadline.

### Error Responses Have Bodies Too

For example, when status is `422` and the server returns `application/problem+json`, the `byte[]` body contains error details parseable per that media type. **Do not only read JSON when status is 200**; define a policy for inspecting error responses by actual content type.

At the same time, never assume all `5xx` responses are JSON. If a CDN returns an HTML page, handle or log appropriate metadata instead of calling a JSON parser and masking the original status.

## 13. Java: Classifying Errors by Cause Chain and Safe Logging

Some HTTP libraries wrap root causes inside `IOException` or other exceptions. During investigations, preserve **type/cause** rather than logging just the string `Request failed`.

Example helper to inspect causes in Java:

```java
public static boolean hasCause(
        Throwable error,
        Class<? extends Throwable> expected) {
    Throwable current = error;
    int depth = 0;

    while (current != null && depth < 20) {
        if (expected.isInstance(current)) {
            return true;
        }
        current = current.getCause();
        depth++;
    }

    return false;
}
```

Usage can be:

```java
if (hasCause(error, java.net.UnknownHostException.class)) {
    System.out.println("DNS/name resolution problem");
} else if (hasCause(error,
        javax.net.ssl.SSLHandshakeException.class)) {
    System.out.println("TLS handshake problem");
}
```

However, **exception type is not an absolute classification across the entire topology**. For instance, an `UnknownHostException` inside a service could reflect a failure resolving the **proxy**, **origin**, or a **downstream upstream**, depending on the call site. Include context such as **hop, safe hostname, port, attempt, phase, and trace ID**.

### What Should Logs Contain?

```text
operation=fetchOrder
method=GET
route=/orders/{id}
attempt=1
hop=orders-client-to-gateway
failure_stage=tls_handshake
failure_kind=certificate_validation_failed
elapsed_ms=162
http_status=none
exception_class=SSLHandshakeException
trace_id=...
```

This is a **custom log schema**, not actual HTTP headers. `http_status=none` indicates no response was received; never replace it with `500` during telemetry classification.

Avoid logging full URLs if queries contain tokens, `Authorization`, cookies, sensitive request/response bodies, passwords, or private keys. To diagnose connections, log-safe hostnames, route templates, status, exception types, and durations usually suffice.

## 14. JavaScript Fetch: HTTP 404 Does **Not** Automatically Reject `fetch`

One of the most common misconceptions:

```javascript
try {
  const response = await fetch("/api/orders/unknown");
  console.log(response.status); // Can be 404.
} catch (error) {
  // Does NOT run automatically just because HTTP status is 404 or 500.
}
```

In standard browser environments, `fetch()` **resolves to a `Response`** whenever it receives an HTTP response, including 4xx/5xx statuses. It rejects on network errors, certain policy/CORS errors, or aborts. You must therefore check `response.ok` or `response.status`:

```javascript
async function getOrder(orderId) {
  const signal = AbortSignal.timeout(3000);

  const response = await fetch(
    "/api/orders/" + encodeURIComponent(orderId),
    {
      headers: { Accept: "application/json" },
      signal
    }
  );

  if (!response.ok) {
    const contentType = response.headers
      .get("content-type") ?? "";

    let message = "HTTP " + response.status;

    if (contentType.toLowerCase()
        .startsWith("application/problem+json")) {
      const problem = await response.json();
      message += ": " + (problem.title ?? "API error");
    }

    // Do not blindly parse JSON on HTML or 0-byte bodies.
    throw new Error(message);
  }

  if (response.status === 204) {
    return null; // Policy of this function for no-content.
  }

  const type = response.headers
    .get("content-type") ?? "";

  if (!type.toLowerCase().startsWith("application/json")) {
    throw new Error("Unexpected Content-Type: " + type);
  }

  return response.json();
}
```

This function represents a **sample contract**: successful endpoints return `application/json` or `204`, and errors may return `application/problem+json`. Real APIs should support other advertised error media types and enforce byte limits when reading bodies.

### Timeout/Abort Is a Different Failure from an HTTP Status

`AbortSignal.timeout(3000)` creates a signal that auto-aborts within runtime capabilities. On abort, `fetch` can throw exceptions like `TimeoutError` or `AbortError` depending on abort source and environment, **never automatically generating HTTP `408` or `504`**.

Nor can you conclude the request never reached the server: a POST operation may already have been processed before the client cancelled.

### Browsers Do Not Always Expose DNS, TCP, and TLS Root Causes

In browsers, many network errors (including DNS, connect, TLS, and CORS policy) surface through `fetch` as **`TypeError: Failed to fetch`** or a similar exception where JavaScript **is denied detailed cause info** due to security/cross-origin policies.

To diagnose, check **DevTools → Network**, console, certificate info, proxy logs, and server logs. Never guess "`TypeError` = DNS" without evidence.

## 15. CORS, Mixed Content, and Opaque Responses: Important Browser Exceptions

A cross-origin request can reach the server and receive a real HTTP response, yet the **browser refuses to let JavaScript read the response** due to CORS policy.

Example:

```http
GET /api/items HTTP/1.1
Host: api.partner.example.test
Origin: https://shop.example.test
Accept: application/json
```

The server may return `200 OK`, yet if `Access-Control-Allow-Origin` is missing or mismatched as required, JavaScript receives a **CORS/network-style error** instead of being able to read `response.status` or the body. A complex request can also fail at the **CORS preflight OPTIONS** step before the main request.

This differs from:

- DNS failing to resolve the hostname;
- TCP/TLS connect failing;
- The API returning `403 Forbidden` where the client actually reads that status.

**CORS is not an HTTP status code.** The browser can block access to a response at the security policy layer even though the server sent an HTTP response.

### What Does `Response.status === 0` Mean?

In certain cases such as **opaque responses** from `fetch` with `mode: "no-cors"` or other response filters, browser APIs may expose `status === 0`. This is **not** a standard HTTP status `0` sent by the server.

Do not use `mode: "no-cors"` to "fix CORS" when the application needs to read JSON. An opaque response prevents JavaScript from reading the real body or status normally.

### Mixed Content and Redirects

An HTTPS page attempting to fetch an insecure HTTP resource can be blocked by browser mixed-content policy before JavaScript sees any HTTP response. An API can also redirect to a login page, another host, or from HTTPS to HTTP; inspect the **final URL, redirect chain, CORS policy, status, and media type** rather than blaming DNS.

## 16. `curl`: Tool Exit Codes Differ from HTTP Status Codes

`curl` is useful for inspecting HTTP responses and failures across network layers. However, **curl exit codes and HTTP statuses are two separate types of data**.

### Common Exit Codes

| `curl` exit code | Typical meaning | Is there an HTTP response? |
|---|---|---|
| **6** | Couldn't resolve host | Usually no; host resolution error |
| **7** | Failed to connect to host | Usually no; connection failed |
| **18** | Transferred a partial file | May have received response, body incomplete |
| **22** | HTTP page not retrieved due to `--fail`/`--fail-with-body` | **Yes**, HTTP status 4xx/5xx |
| **28** | Operation timeout | May have no response yet or incomplete body |
| **35** | SSL/TLS connect error | Usually TLS setup failure |
| **47** | Too many redirects | Received 3xx responses exceeding redirect limit |
| **52** | Empty reply from server | Connection closed without a valid HTTP response |
| **56** | Failure in receiving network data | Possible error while reading response |
| **60** | SSL peer certificate/authentication failure | Certificate/trust/hostname validation |

Codes can vary by specific cause and `curl/libcurl` version, and proxies can also generate HTTP error responses. **Do not treat this table as a substitute for the actual error message.**

### HTTP 404 Does Not Automatically Produce `curl` Exit Code 22

By default, `curl` treats receiving an HTTP `404` response as **completing the HTTP exchange**, so the exit code can be **0** if the transfer encounters no transport errors.

```bash
curl -i 'https://api.example.test/orders/unknown'
```

To turn HTTP 4xx/5xx responses into command-line errors while **still preserving the error body**, use a `curl` version supporting `--fail-with-body`:

```bash
curl --fail-with-body -i \
  'https://api.example.test/orders/unknown'
```

When applied to 4xx/5xx, `curl` can return exit code **22**, while the actual HTTP status remains `404`. `--fail` also reacts to HTTP error statuses, but has different body handling and documented exceptions/limits; do not use it to infer that the server sent no body.

### Printing HTTP Status, Timing, and Exit Code Separately

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'http=%{http_code} curl_exit=%{exitcode} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/orders/42'
```

`api.example.test` is purely an illustrative address. To practice, replace it with a test endpoint you have access to. `/dev/null` is for Bash/POSIX; on Windows use an equivalent sink such as `NUL`.

Interpretation:

- `http=200`, `curl_exit=0`: transfer received a successful response per command (still validate app data).
- `http=404`, `curl_exit=0`: **HTTP 404 occurred**, without fail-on-status enabled.
- `http=404`, `curl_exit=22`: fail-on-status enabled appropriately; status is still 404.
- `http=000` and `curl_exit=6`: usually no HTTP response due to DNS error.
- `http=000` and `curl_exit=60`: usually no HTTP response due to invalid certificate.
- `http=200` and `curl_exit=18`: likely received status 200, then body was truncated.

**`000` is how curl indicates no applicable HTTP status was available**, not an HTTP code "000".

### Curl Timings Must Not Be Summed Directly

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are normally **cumulative timestamps from transfer start**. For a direct fresh HTTPS connection, differences between timestamps estimate DNS, TCP, TLS, and time to first byte. With proxies, QUIC, redirects, or connection reuse, interpret according to tool semantics.

## 17. Commands to Diagnose DNS and TLS Layer by Layer

Run the following commands only against systems you are authorized to inspect. The illustrative host may not exist; **never use its output to diagnose a real system**.

### Checking DNS

On environments with `nslookup`:

```bash
nslookup api.example.test
```

On PowerShell/Windows you can use:

```powershell
Resolve-DnsName api.example.test
```

If the tool reports the name cannot resolve, inspect hostname, search domains, VPN, resolver, and DNS zones. However, **a successful DNS query does not prove TCP/TLS connectivity or that the HTTP endpoint works**.

### Checking Port Connectivity

In PowerShell:

```powershell
Test-NetConnection api.example.test -Port 443
```

The tool can check TCP port reachability under appropriate conditions; it **does not validate TLS certificates and does not send `GET /orders/42`**.

If the port is open yet the API still fails, investigate TLS and HTTP semantics next.

### Inspecting TLS Certificate and Handshake

In environments with OpenSSL, a TLS diagnostic command can be:

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_return_error </dev/null
```

`-servername` sends the appropriate SNI for virtual hosting. Interpret results alongside the trust store, certificate chain, hostname verification, and app config in use; **merely observing a certificate does not guarantee validation equivalent to browsers/Java**.

For instance, `openssl s_client` does not necessarily run full hostname checks matching application policies unless given the corresponding verification flag. When using a supporting OpenSSL build, you can add `-verify_hostname api.example.test` to check the hostname. Never skip certificate verification to declare an endpoint trustworthy.

### Comparing HTTP Responses

```bash
curl --verbose --include \
  --max-time 5 \
  'https://api.example.test/orders/42'
```

Inspect:

- Did the host resolve?
- Which IP/port was connected? Is there a proxy?
- Did TLS handshake/certificate succeed?
- Was an HTTP status line/headers received?
- Was the response generated by origin or gateway? Were there redirects?
- Do actual `Content-Type` and body match the contract?

`curl --verbose` can expose URLs with tokens, sensitive headers, or internal details. **Never share raw unfiltered traces** in public channels.

## 18. HTTP Redirects, Caching, and Content Negotiation Cause Other Misunderstandings

### Redirect to Login Page

A client sends `GET /api/me` with `Accept: application/json` yet gets redirected:

```http
HTTP/1.1 302 Found
Location: /login
```

If the client auto-follows redirects, the final response may be:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Login</body></html>
```

The client calls `response.json()` and hits `SyntaxError`. This is not necessarily a DNS/TLS error; the cause may be **redirect + auth/session**. Inspect the full `3xx` chain, `Location`, final URL, and final `Content-Type`.

### `304 Not Modified` Is Not a Network Error

Client sends conditional GET:

```http
GET /products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v5"
```

Server/cache may return:

```http
HTTP/1.1 304 Not Modified
ETag: "v5"
```

`304` has no new response body. The client/cache uses the stored representation when HTTP caching conditions apply. **Do not parse the empty `304` body as JSON and call it a connection error.**

### `Content-Type` and `Content-Encoding`

An error response might look like:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html
Content-Encoding: gzip

[gzipped bytes of HTML]
```

If the HTTP client has not automatically decompressed `gzip`, reading compressed bytes as JSON triggers another failure, yet not a TLS error. Distinguish **HTTP status**, **media type**, **content coding**, and **body decoding**.

### Variant Selection via `Accept`/`Accept-Encoding`

Caches may select responses via `Vary: Accept` or `Vary: Accept-Encoding`. If a cache picks the wrong variant, the client might get HTML instead of JSON or an unsupported content coding. That is a **representation/cache/negotiation** issue, not automatically DNS or connect.

## 19. End-to-End Observability: Using Traces to Pinpoint the Failing Hop

A request traversing multiple hops can produce conflicting clues if each component sees only one slice.

Example:

```text
browser:
  request GET /orders/42
  connected to gateway
  HTTP 504 after 2.2s

gateway:
  incoming request id=req-123
  upstream=orders-service
  upstream_connect=40ms
  upstream_tls=60ms
  upstream_header_wait=2000ms
  upstream_status=none
  error=upstream_response_timeout

orders-service:
  request id=req-123
  handler started
  database query still running
```

In this example, the browser **received a real HTTP 504**, yet DNS/TCP/TLS from browser to gateway **did not break**. The gateway connected to Orders and timed out **waiting for a response**; the DB may still be running.

### Telemetry Fields to Retain

| Field | Purpose |
|---|---|
| `trace_id`, `request_id` | Correlate logs across hops |
| `operation`, route template, method | Identify operation without exposing sensitive URLs |
| `hop`, upstream target per policy | Identify failure location |
| `failure_stage` | DNS, connect, tls, request_write, response_headers, response_body, parse |
| `failure_kind` | NXDOMAIN, refused, timeout, certificate, reset, HTTP status |
| `http_status` or `none` | Distinguish real responses from local errors |
| `attempt`, `redirect_count` | Know whether retries/redirects happened |
| `elapsed_ms`, `remaining_ms` | Compare duration against deadline |
| `bytes_sent`, `bytes_received` | Determine whether body transferred partially |
| `http_version`, `content_type` | Interpret framing/representation |

**Do not sum durations of nested spans** like client total + gateway handler + DB query to calculate latency: they can enclose each other. Use a timeline/waterfall to identify the critical path and slow stage.

### When Failures Occur Only on Some Machines

Compare:

- DNS resolvers/VPN/split DNS and IPv4/IPv6.
- Trusted CA stores, certificate expiry, and system clocks.
- Per-machine proxy config, firewalls, and network policies.
- HTTP version/TLS version/ALPN.
- Connection reuse/caches and selected load balancer endpoints.
- Client library versions and redirect/cookie/CORS behavior.

Never "fix" it by disabling TLS verification or widening firewalls before knowing the true cause.

## 20. Root-Cause Analysis Scenarios

### Scenario A: "Order not found" When Actually Host Not Found

**Client log:** `UnknownHostException` or `curl exit 6`. No HTTP status.

**Conclusion:** Not an API `404 Not Found`. Check hostname, resolver, VPN, DNS zone, and environment. Do not debug route `/orders/42` when the hostname never resolved.

### Scenario B: Port Refused After DNS Answered

**Log:** `ConnectException: Connection refused` or `curl exit 7`.

**Conclusion:** Connection failure to IP/port, possibly because the service is not listening, wrong port, readiness probe, or firewall. Check the target and load balancer. Do not tweak request JSON just because the client received no response.

### Scenario C: Expired TLS Certificate

**Log:** `SSLHandshakeException`, `curl exit 60`, or certificate warning.

**Conclusion:** Fix the certificate/trust chain/hostname/clock. **Do not add infinite retries** or skip TLS checks.

### Scenario D: Gateway Returns `504`

**Browser log:** received status `504` with HTML or problem JSON.

**Gateway log:** upstream header timeout.

**Conclusion:** The browser spoke HTTP fine with the gateway. Investigate the **upstream hop** (connect/TLS/queue/backend), rather than assuming browser DNS is broken.

### Scenario E: `GET` Returns `200`, Body Truncated

**Log:** status 200, `Content-Length: 5000`, only 900 bytes received before EOF.

**Conclusion:** Completeness/transport error after headers, not a full `200` success. Inspect proxy streaming, resets, framing, and download logic; retry only within contract and limits.

### Scenario F: Browser Says `TypeError: Failed to fetch`, While `curl` Sees `200`

**Possibilities:** CORS policy, preflight, mixed content, redirect credentials, different proxy environment, or certificate store.

**Conclusion:** Not enough evidence to blame DNS. Check DevTools Network/Console, `Origin`, CORS response headers, final URL, and browser security policies.

### Scenario G: HTTP `429` While Client Keeps Sending Too Fast

**Log:** status 429, possibly with `Retry-After`.

**Conclusion:** This is an HTTP rate-limit response, not an idle connection. Slow down, respect rate limits/backoff, and avoid immediate multi-layer retries.

### Scenario H: `POST` Times Out, Yet Order Exists

**Client log:** read timeout. **Server log:** transaction committed.

**Conclusion:** Uncertain outcome on the client side. Use a server-supported idempotency key or order/payment lookup, rather than reflexively creating a second record.

## 21. Test Suite to Distinguish Error Groups

To learn observably, use a **test environment or mock server** you control. Never intentionally break DNS, drop network traffic, or send heavy load against production without permission.

| Test case | Constructed scenario | Evidence to observe |
|---|---|---|
| **DNS NXDOMAIN** | Non-existent hostname in test zone | Resolver error, no HTTP status from origin |
| **DNS timeout** | Slowed test resolver | Lookup/overall timeout, clear elapsed time |
| **TCP refused** | Test IP with unlistening port | Connect failure, no HTTP response |
| **TCP dropped** | Network sandbox drops packets | Connect timeout per configuration |
| **TLS certificate mismatch** | Test TLS cert not matching host | Certificate validation error |
| **TLS handshake stall** | Test endpoint stalls handshake | Handshake/connection timeout |
| **HTTP 404** | Valid route without resource | Status 404 and response headers present |
| **HTTP 401/403** | Missing/insufficient credentials | Distinguish auth failure from TLS error |
| **HTTP 429** | Mock rate limit | Status 429, `Retry-After` if provided |
| **HTTP 502/504 from gateway** | Proxy gets upstream failure/delay | HTTP status from proxy; gateway error log |
| **HTTP 200 truncated body** | Reset stream after headers and partial body | Status present, body incomplete |
| **HTTP 304** | Conditional cache hit | No new response body |
| **Redirect to HTML login** | `302` to `/login` | JSON parser error caused by HTML body |
| **CORS preflight denied** | Disallowed cross-origin test | Fetch cannot read response despite network exchange |
| **POST commit then response lost** | Server commits then resets response | Ambiguous outcome, idempotency |
| **HTTP/2 connection reuse** | Multiple requests sharing connection | No per-request DNS/TCP/TLS |

### Practice Sequence

1. Record **URL, scheme, host, port, method**, environment, and active proxy.
2. Run requests with `curl` to separate **exit code** from **HTTP status**; save secret-redacted output.
3. Check **DNS**, **transport connect**, **TLS**, and only then status/headers.
4. For browsers, cross-check DevTools, console, and CORS policies.
5. If a gateway exists, correlate logs by request/trace ID and pinpoint the failing hop.
6. Verify complete body bytes, media type, and parser before concluding business outcomes.
7. Compare retry/backoff/deadline so a new attempt never gets unlimited time.
8. Base conclusions on **evidence at the right layer**, never a generic error message.

## 22. Mistakes to Avoid

| Mistake | Why it is wrong | Fix |
|---|---|---|
| "DNS cannot find host" = HTTP 404 | DNS and HTTP are two different protocols/layers | Inspect DNS errors and HTTP responses separately |
| "Connect refused" = HTTP 403 | TCP connect is not HTTP authorization | Inspect port/listener/firewall |
| "TLS error" = definitely timeout | Certificate/hostname/protocol may be wrong | Read TLS exception and chain |
| Treating `curl exit 22` as HTTP status 22 | Tool exit codes differ from HTTP statuses | Log `http_code` and `exitcode` separately |
| Assuming `curl exit 0` means API returned `200` | HTTP 404 can exit 0 by default | Check `http_code` |
| Mapping all exceptions to HTTP 504 | An HTTP response may never have existed | Preserve stage, exception, status=none |
| Assuming browser TypeError means DNS | May be CORS/mixed content/TLS/network | Check DevTools, CORS, and policy |
| Disabling certificate verification to get past errors | Loses TLS authentication | Fix cert/host/trust |
| Raising browser timeout on `504` | Gateway already timed out on upstream | Investigate gateway/upstream |
| Seeing `200` and assuming JSON is complete | Response may be truncated | Check body completeness |
| Retrying every POST after reset/timeout | Server may have committed | Idempotency/status lookup |
| Parsing gateway HTML error as JSON | Wrong media-type assumption | Read actual `Content-Type` |
| Treating empty `304` as network failure | `304` has its own caching semantics | Use valid cached representation |
| Resetting deadline on every retry/redirect | Breaks SLO, adds load | Share one deadline |
| Summing cumulative timing milestones | Double-counts time | Use proper differences and waterfalls |

## 23. Self-Check Exercises

**Question 1.** Browser calls `https://api.example.test/orders` and DNS returns NXDOMAIN. Can you say the HTTP server returned `404`?

**Answer:** No. NXDOMAIN is a DNS result. No HTTP response came from origin; `404` only appears if an HTTP server returns that status.

**Question 2.** DNS lookup succeeds, yet port 443 returns "Connection refused". Which layer failed?

**Answer:** The transport connection establishment layer, not TLS or HTTP `403`.

**Question 3.** TCP connect succeeds, but certificate hostname mismatch occurs. Should you increase timeout from 3 to 30 seconds?

**Answer:** No. This is a TLS verification error; fix the URL/hostname, certificate, or SNI/trust configuration.

**Question 4.** Java `HttpClient.send()` receives an HTTP `503` response. Must it throw `HttpTimeoutException`?

**Answer:** No. HTTP `503` is a status in `HttpResponse` when a valid response arrives; it is not automatically a local timeout exception.

**Question 5.** `curl` returns `exitcode=6` and `http_code=000`. Does this mean the API returned HTTP 000?

**Answer:** No. Curl had no applicable HTTP status due to a host resolution error; `000` is not an HTTP status code.

**Question 6.** `curl` receives status `404` and exit code 0 when `--fail` is off. Is there a contradiction?

**Answer:** No. Curl can complete the HTTP transfer cleanly at transport level while the application receives a `404` error response.

**Question 7.** Client receives `504 Gateway Timeout`. Does this prove DNS between client and gateway is broken?

**Answer:** No. The client already received an HTTP response from the gateway. Upstream behind the gateway may have timed out.

**Question 8.** Server returns `200 OK` and then the response body resets mid-transfer. Should you use the half-received JSON?

**Answer:** No. Check framing and completeness. Insufficient body data cannot be treated as a complete application response.

**Question 9.** When browser `fetch()` encounters HTTP `404`, does the promise always reject?

**Answer:** No. Fetch normally resolves `Response` with `status=404` and `ok=false`; check status explicitly.

**Question 10.** Browser reports `TypeError: Failed to fetch`, while `curl` against the same URL gets `200`. Is that enough evidence to conclude browser DNS failed?

**Answer:** No. It could be CORS, preflight, mixed content, browser policy, proxy, or certificate; check DevTools.

**Question 11.** Can a TLS error between the gateway and Orders service cause the browser to receive `502`?

**Answer:** Possibly. The gateway has a valid HTTP connection with the browser yet fails to establish TLS to upstream, so it may generate an HTTP error per policy.

**Question 12.** How do `408` and `504` differ?

**Answer:** `408` usually means the server did not receive a complete request in time; `504` means a gateway/proxy did not receive a required upstream response in time.

**Question 13.** After a timeout on `POST /payments`, can you be sure the server did not charge the user?

**Answer:** No. The transaction may have committed. You need idempotency or state reconciliation.

**Question 14.** Does `Accept: application/json` guarantee an error response from a CDN is JSON?

**Answer:** No. A CDN/proxy may return HTML or another body; read the actual response `Content-Type`.

**Question 15.** `304 Not Modified` has no new body. Is this automatically a connection error?

**Answer:** No. `304` serves conditional requests and cache validation; the client/cache uses the stored representation per HTTP rules.

**Question 16.** An application hits a timeout and retries 3 times, granting a fresh 3-second budget each time. Does it keep a 3-second overall deadline?

**Answer:** No. Each attempt and backoff consumes time; share one deadline and only retry while budget remains.

## Key Takeaways

- **DNS error:** hostname could not be found/resolved. **Transport error:** could not connect or connection broke. **TLS error:** could not establish a secure/properly authenticated HTTPS channel. **HTTP error response:** an HTTP component returned a status and headers.
- **HTTP `404` is not DNS NXDOMAIN; `403` is not TCP connection refused; `504` is not a local client timeout.** Always ask: **did we receive a real HTTP response?**
- An **upstream** error can be turned by a proxy/CDN into HTTP `502`/`503`/`504` on the client side. Identify the **hop** with traces and logs, not just external status codes.
- **Java HttpClient** separates network exceptions from `HttpResponse.statusCode()`; **browser Fetch** usually resolves 4xx/5xx responses too; **curl exit codes** differ from `http_code`.
- Receiving an HTTP status **does not guarantee a complete response body**; handle framing, content coding, redirects/caching, and parser errors at the right layer.
- **Never disable TLS verification or blindly retry POSTs.** Consider idempotency, overall deadlines, backoff/jitter, and uncertain outcomes.
- Diagnose in order: **URL → DNS → transport → TLS → HTTP status/headers → body/parse → business logic**, using evidence at each hop.

### References

- [RFC 9110 — HTTP Semantics: status codes, 408/502/503/504, idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 17 — SSLHandshakeException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
