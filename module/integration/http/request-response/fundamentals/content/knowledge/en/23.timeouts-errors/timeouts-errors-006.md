# Distinguishing Caller Timeouts from 408 or 504 Status Codes

An HTTP client calls `GET https://api.example.test/orders/42` and sets a **3-second deadline**. On expiry, the client may receive `HttpTimeoutException` (Java) or an abort error from `fetch` (JavaScript), **even though it never received an HTTP response**. In other cases, the client receives a **real response** with status `408 Request Timeout` or `504 Gateway Timeout`. All three signals involve time, yet they **do not share the same detector, the same stage, or the same proof of business outcome**.

This lesson belongs to the **Timeouts and Errors** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the HTTP request–response journey — URL, method, status code, headers, body, protocol versions, and connections — we will answer: **who timed out, what were they waiting for, was there an HTTP response yet, and how to retry safely?** The lesson includes timelines, raw HTTP examples, Java HttpClient, JavaScript Fetch, `curl`, and diagnostic exercises.

## 1. Three Situations Using the Word "Timeout" with Different Meanings

| Symptom | Who detects the limit? | What is it waiting for? | Does client get an HTTP status? |
|---|---|---|---|
| **Caller/client timeout** | HTTP client, browser, or calling application | Connection, response, body, or whole operation per local deadline | **Not necessarily**; may have no response yet, or headers arrived with incomplete body |
| **`408 Request Timeout`** | HTTP server receiving the request | **Request message not completely received** within the time server was prepared to wait | **Yes, if the `408` response actually reaches the client** |
| **`504 Gateway Timeout`** | Server acting as **gateway/proxy** | **Required response from upstream** did not arrive in time | **Yes, if the gateway delivers the `504` response to the client** |

Key distinctions:

- A **local timeout** is an execution event on the caller side; it **does not inherently carry an HTTP status number**.
- **`408`** and **`504`** are **HTTP response status codes** sent over the network, though the client does not always receive them.
- **`408`** describes **the receiver waiting for a request from the sender**; **`504`** describes **the gateway waiting for an upstream reply**.
- None of the three **proves** whether the request caused side effects in the application, especially for `POST`.

### First Question When Reading Logs

```text
Did I receive an HTTP response with status + headers?
    ├─ Got 408: server responded because it did not receive full request in time.
    ├─ Got 504: gateway/proxy responded because upstream was slow.
    ├─ Got another status: interpret according to the actual status.
    └─ No response:
         inspect local DNS/connect/TLS/read/overall timeout,
         stream reset, and connection state.
```

**Note:** if `200` response headers arrived and then the body timed out, the client *saw a status*, yet the body may still be incomplete. "Received an HTTP status" differs from "received a usable result."

## 2. Where Each Timeout Sits on the Request–Response Path

A common flow:

```text
Client / Browser
   │
   │   (1) Send HTTP request
   ▼
Reverse proxy / API gateway
   │
   │   (2) Forward request
   ▼
Application server
   │
   ▼
Database or other service
```

There are at least three independent clocks:

1. **Client deadline:** caller waits for operation completion until the client's cutoff.
2. **Server request-receive timeout:** receiver waits for client to finish sending request line/headers/body.
3. **Gateway upstream timeout:** gateway waits for downstream service response per gateway configuration.

If the client sets 3 seconds, gateway sets 5 seconds, and backend sets 10 seconds, **the clocks do not automatically synchronize**. One side may stop waiting while others continue working.

### Decision Diagram

```mermaid
flowchart TD
    A["Slow or failing request"] --> B{"Did client receive HTTP status/headers?"}
    B -->|No| C["Classify caller-side failure: DNS / connect / TLS / deadline / reset"]
    B -->|Yes| D{"Received HTTP status?"}
    D -->|408| E["Server did not receive complete request in time"]
    D -->|504| F["Gateway/proxy did not get timely upstream response"]
    D -->|Other 2xx, 3xx, 4xx, 5xx| G["Handle by actual status and Content-Type"]
    E --> H["Check upload, request headers/body, framing, server receive logs"]
    F --> I["Check gateway upstream connect / TLS / headers / body / queue"]
    C --> J["Check client timing, exceptions, and trace"]
    G --> K["Check body completeness, redirects, caching, and business state"]
```

This diagram is a classification model, not a wire-format specification. With HTTP/2 and HTTP/3, multiple streams share a connection and have distinct framing; the principle separating **caller-local errors** from **HTTP response statuses** stays the same.

## 3. Caller Timeout: Waiting Ends at the Client

A **caller timeout** occurs when the **component initiating the call** decides the wait period has expired under a specific limit/configuration.

Example:

```text
t=0.000s   Client starts GET /orders/42
t=0.120s   DNS, TCP, and TLS complete
t=0.180s   Request sent
t=3.000s   Client deadline expires, stops waiting
t=3.700s   Backend may finally generate the response
```

At `t=3s`, if no response headers have arrived, the client normally reports a **timeout exception/abort**. There is no justification for recording `HTTP 408` or `HTTP 504` unless that response was actually received.

### Timeouts That Can Occur Inside the Client

| Type | Example stage | Relationship to HTTP status |
|---|---|---|
| DNS lookup | Hostname resolution takes too long | Usually no HTTP response yet |
| Connect | TCP/QUIC connection not established in time | Usually no HTTP response yet |
| TLS handshake | Secure channel not established in time | Usually no HTTP response from origin |
| Request write | Upload stalls while sending request body | May have no response, outcome uncertain |
| Response/header timeout | Waiting too long for status/headers | Status may not have arrived yet |
| Read/idle timeout | Response body stalled or silent | May **already have received status `200`** |
| Overall operation deadline | Total duration across steps/retries exceeded | May or may not have status; depends on stage |

**Not every client exposes every setting separately.** Names like `request timeout`, `read timeout`, and `socket timeout` vary in scope across libraries/frameworks. Never assume `timeout=3000` automatically covers DNS, connect, TLS, body reading, JSON parsing, and retries.

### Timeout Is an Observation, Not a Rollback

When a client sends a request to the server and then expires waiting, the backend may:

- Not have received the full request yet;
- Be processing or queued;
- Have finished processing while the response never arrived;
- Have **committed** to the database;
- Have produced the response, only to find the connection closed.

Thus a caller timeout only proves **the caller did not finish the call in time**; it does not prove the server failed.

## 4. HTTP `408 Request Timeout`: Server Waiting for **an Incoming Request**

Per HTTP Semantics (RFC 9110), `408 Request Timeout` indicates the server **did not receive a complete request message** within the time it was prepared to wait.

An HTTP/1.1 scenario:

```text
Client                              Server
  │ ───── POST /upload ───────────> │
  │       Partial headers arrive    │
  │       or body sends too slowly  │
  │                                 │
  │                   [server receive deadline expires]
  │ <──── 408 Request Timeout ───── │
```

Illustrative HTTP response example:

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0
Connection: close

```

`Connection: close` here applies to HTTP/1.1. Per RFC 9110, a server **should** send the corresponding connection-close option when returning 408 because it decided not to keep waiting on that connection. HTTP/2 and HTTP/3 do not use hop-by-hop `Connection: close` the way HTTP/1.1 does.

### Why Might a Request Be Incomplete?

- The client opened a connection and sent request line/headers too slowly.
- Body upload stalled or dropped mid-transfer.
- The server enforces limits for reading request headers/body and the client did not send enough in time.
- Transport/network/gateway delayed delivering the request to the server.

Not every slow request produces `408`. A server may **close the connection/stream without sending a response**; apps/frameworks/proxies may enforce other policies or report distinct errors.

### `408` vs. `404` and `400`

| Status | Distinction |
|---|---|
| `400 Bad Request` | Request deemed problematic in syntax/processing conditions; not necessarily due to slowness |
| `404 Not Found` | Server cannot find or refuses to disclose the requested resource |
| `408 Request Timeout` | Server did not receive a complete request message within the time it was willing to wait |

With an incomplete HTTP request, the server **may not even have read enough URL/headers/body** to determine business intent. Therefore `408` must never be read as "the server finished processing and found the client slow to read."

### An Interesting Exception: Idle Connection Before the Next Request

Some HTTP/1.1 servers may emit `408` on an already-open persistent connection when **no complete new request arrives** within the allowed window. That still concerns **receiving a request**, not a slow DB query result.

## 5. HTTP `504 Gateway Timeout`: Gateway Waiting on **Upstream**

Per RFC 9110, `504 Gateway Timeout` indicates a server **acting as a gateway or proxy** did not receive a **timely response** from an upstream server it needed in order to complete the request.

Example:

```text
Client                     Gateway                    Orders
  │ GET /orders/42 ───────> │                           │
  │                         │ GET /orders/42 ──────────> │
  │                         │            [slow backend] │
  │                         │                           │
  │                [gateway upstream wait expires]       │
  │ <──── HTTP 504 ──────── │                           │
```

A hypothetical gateway response:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream service did not respond in time."
}
```

This is a Problem Details example (RFC 9457), **not a mandatory body format** for `504`. A CDN or proxy may send HTML, plain text, or an empty body. Clients must inspect the actual response `Content-Type` before parsing.

### Where Can `504` Originate?

A gateway may have been waiting on:

- DNS/connection setup to upstream;
- TLS handshake with upstream;
- Sending the request to upstream;
- Response headers or first byte;
- Continuation of the response body before sending the result to the client;
- Another upstream proxy or dependent service.

**Status 504 alone does not identify the exact phase.** Inspect gateway error logs and metrics like `upstream_connect_time`, `upstream_header_time`, `upstream_response_time` depending on product/configuration.

### Why Does the User Receive `504` Even If the Server Finishes Later?

The gateway has its own timer. If the backend responds **after** the gateway expires, the gateway may already have closed the upstream connection or stopped waiting. The backend may still finish its work; that **does not erase** the 504 response the client received.

### `504` Does Not Mean the Client Lost Its Network

For the client to receive `504`, it already communicated over HTTP with a component returning the response (typically a gateway/proxy). **The bottleneck may be on a downstream hop behind it**, not DNS or TLS between client and gateway.

## 6. Two Timelines Distinguishing Local Timeout from `504`

### Scenario A — Client Expires **Before** Gateway

```text
Client deadline:          3s
Gateway upstream timeout: 5s
Backend work:             6s

t=0s  Client sends GET through gateway
t=3s  Client expires → local exception/abort
t=5s  Gateway may also stop waiting on upstream
t=6s  Backend completes (if not cancelled)
```

At t=3s, the client **likely saw no HTTP status**. That the gateway would have returned 504 at t=5s does not mean the client receives 504 after already cancelling.

When the gateway detects the client disconnected, it may cancel upstream early; depending on architecture, the backend may stop or continue. Some proxies log client close with the **non-standard code 499**; 499 is not a status defined by RFC 9110.

### Scenario B — Gateway Expires **Before** Client

```text
Client deadline:          8s
Gateway upstream timeout: 2s
Backend work:             6s

t=0s  Client sends GET through gateway
t=2s  Gateway fails to get upstream response in time
      → sends HTTP/1.1 504 Gateway Timeout
t≈2s  Client receives status 504 + error body (if delivered fully)
t=6s  Backend may complete or be cancelled
```

This is an **HTTP error response**, not a self-generated Java `HttpTimeoutException`. The caller must distinguish **receiving status 504** from **expiring locally**.

### Scenario C — Both Timeouts Nearly Simultaneous

If client deadline and gateway timeout are both 3 seconds, the outcome is a **race** depending on network, scheduling, processing order, and proxy:

- The client may receive `504` before the local timer fires;
- The local timeout may cancel before `504` arrives;
- The client may receive `504` headers without finishing reading the body;
- Logs across layers may record different events.

Never enforce a rule like "3s on client = always 504" without transport evidence.

## 7. How Do Server-Side Timeouts and Statuses Differ?

An application server may wait too long on a database and **explicitly choose** to return an error, yet that error is not automatically `504`.

Example:

```text
Client → Gateway → Orders → Database
                       │
                       └─ query timeout
```

If Orders catches `SQLTimeoutException` and returns an HTTP response per contract, the status may be `500` or `503` depending on context/policy. If the gateway receives that response **in time**, it can forward that exact status to the client.

`504` is intended for a component acting as a gateway/proxy **waiting on upstream**. A backend API arbitrarily returning `504` from business code can mislead operators about which layer failed, unless that backend itself is acting as a gateway to a specific upstream.

### Comparing Common Code Groups

| Status | Typical source/condition | Must not be mistaken for |
|---|---|---|
| `408 Request Timeout` | Server did not receive full request in time | Client waiting too long for response |
| `429 Too Many Requests` | Rate-limit rejection | DNS/connect timeout |
| `500 Internal Server Error` | Unexpected server error | Automatically equivalent to `504` |
| `502 Bad Gateway` | Gateway received invalid response from upstream | Every slow request |
| `503 Service Unavailable` | Server temporarily unavailable, e.g., overload/maintenance | Always upstream timeout |
| `504 Gateway Timeout` | Gateway did not get timely upstream response | Local client timeout |
| **Local exception** | Not an HTTP status | Inherent `408` or `504` |

`Retry-After` can appear in some responses such as `503` or `429` under appropriate semantics. **Do not assume every `408`/`504` carries `Retry-After`**, nor that a single retry interval is safe for all methods.

## 8. Slow Request Send and Slow Response Read Are Opposite Directions

HTTP exchanges messages in two directions. Same word "timeout", different waiting boundaries:

```text
        CLIENT                         GATEWAY/SERVER
           │── request headers/body ────────────>│
           │                                     │
           │<──────── response status/body ──────│
```

- **Server waiting for client to finish request** → can produce `408`.
- **Client waiting for server/gateway to send response** → can produce local timeout.
- **Gateway waiting for upstream server to send response** → can produce `504`.

Upload example:

```http
POST /upload HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[upload body sent halfway]
```

If the server receives only part of the body and waits past its limit, **`408`** can be an appropriate response. However, if the entire upload arrived and the backend spends 20 seconds processing the file, `408` is not the standard code for "server took too long processing the request."

### Proxy Buffering Shifts Which Hop Waits

A reverse proxy may buffer the entire request body before forwarding to the backend:

```text
Client ─── slow upload ──> Proxy ─── not sent yet ──> Backend
```

If the proxy times out reading the client body, the **proxy** may return an error or drop the connection; the backend may never have received the request. With buffering disabled, the backend may be receiving streaming data directly.

To know **who** did not finish receiving the request, check config and logs at the right hop.

## 9. What Happens When Response Headers Arrive but Body Is Missing?

This is the most confusing case if you only log HTTP status:

```text
t=0.0s  Client starts GET
t=0.2s  Receives HTTP/1.1 200 OK + response headers
t=0.4s  Receives part of JSON body
t=3.0s  Client read/overall timeout, body incomplete
```

The client **received HTTP 200**. Yet the API never delivered a complete JSON document, so the application cannot declare success.

### Separating Status from Message Completeness

- HTTP/1.1 `Content-Length`: must receive the declared byte count (when applicable).
- HTTP/1.1 `Transfer-Encoding: chunked`: must receive valid framing and terminating chunk.
- HTTP/2/HTTP/3: stream must close cleanly per protocol; stream reset can indicate an incomplete body.
- `204 No Content`, `304 Not Modified`, and `HEAD` responses: semantically have **no body** to wait to parse.

Once a proxy **has sent status 200 and headers to the client**, it **cannot change that status to 504 in the same response** if upstream later times out. Observed results may be a stream error, connection reset, premature EOF, or JSON parse error.

### You Can Even See `504` Followed by a Truncated Body

Receiving status 504 **does not guarantee a complete error body**: if the network drops after 504 headers, the client can see status 504 plus a stream read error. Classification should keep both the **known status** and the **body completion outcome**.

## 10. Overall Operation Deadline Differs from Per-Stage Timeouts

An HTTP client typically has multiple caps:

| Timeout/deadline | Common scope |
|---|---|
| DNS timeout | Hostname resolution |
| Connect timeout | Establishing a new connection |
| TLS handshake timeout | Establishing secure connection |
| Write timeout | Sending request body |
| Response/header timeout | Waiting for status/headers |
| Read idle timeout | Waiting for bytes/progress on stream |
| Per-attempt timeout | One request attempt per library |
| **Overall operation deadline** | Whole logical operation including retries, redirects, body, and parsing |

Within one process, measure time with a **monotonic clock**, such as Java `System.nanoTime()` or JavaScript `performance.now()`:

```text
remaining = totalBudget - (monotonicNow - operationStart)
nextTimeout = min(phaseCap, remaining - safetyMargin)

if remaining <= 0 or nextTimeout <= 0:
    do not start any new work
```

For example, if an operation has **3,000 ms** and the first attempt used 2,000 ms plus 300 ms backoff, the second attempt has only **700 ms remaining before margin**. Do not re-grant 3,000 ms for the new attempt.

### Deadlines Do Not Automatically Propagate Across Proxies/Backends

HTTP has no universal deadline header that every service/gateway is forced to obey. Systems can agree to pass remaining budget or absolute deadlines, but must bound trusted values and subtract elapsed time.

A browser abort at t=3s **does not automatically set** a 3s timeout on a DB query running on the backend. Whether cancellation propagates depends on framework, connection state, and specific workload.

## 11. Pre-Response Failures: DNS, Connect, and TLS Are Not `408`/`504`

When a client cannot start HTTP communication, failures may be:

| Stage | Symptom | What not to record |
|---|---|---|
| DNS | `UnknownHostException`, NXDOMAIN, resolver timeout | "HTTP 404" or "HTTP 408" if no response arrived |
| TCP/QUIC connect | Connection refused, unreachable, connect timeout | "HTTP 504" if gateway never returned it |
| TLS | Certificate expired, hostname mismatch, handshake timeout | "HTTP 408" or "HTTP 503" |
| Upload/write | Broken pipe, reset, write timeout | Assuming backend received nothing |
| Wait for response | Request/read deadline exceeded | Fabricating status 504 |
| Body read | Truncated response, EOF/reset/idle timeout | Treating received status 200 as complete data |

A **TLS certificate error** will not go away by increasing wait time, and `--insecure` must not be used as a production fix. A **DNS NXDOMAIN** does not mean an HTTP server returned `404`.

An error on the **proxy → upstream hop** can be converted by the proxy into a 5xx response sent to the client. The browser then receives a real HTTP 502/504, even though the root cause was upstream DNS/connect/TLS. Always identify the **hop and role of the component generating the response**.

## 12. Java 11+: `HttpTimeoutException` Differs from `HttpResponse.statusCode()`

Java `java.net.http.HttpClient` clarifies the boundary between **local exceptions** and **HTTP responses**:

- `HttpClient.Builder.connectTimeout(Duration)` bounds new connection establishment per API.
- `HttpRequest.Builder.timeout(Duration)` sets the request timeout per Java HTTP Client semantics.
- `HttpConnectTimeoutException` is a subclass of `HttpTimeoutException`, distinguishing connect failures from general request timeouts.
- When a valid `408` or `504` HTTP response arrives, `send()` normally returns `HttpResponse`; it **does not automatically throw `HttpTimeoutException`** solely because the status is 4xx/5xx.

Java 17 example using Java HttpClient and an illustrative endpoint:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class CallerTimeoutVersusHttpStatus {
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

            // HTTP response present: inspect actual status.
            int status = response.statusCode();
            System.out.println("HTTP status=" + status);

            if (status == 408) {
                System.out.println(
                    "Server did not receive complete request in time"
                );
            } else if (status == 504) {
                System.out.println(
                    "Gateway did not receive timely upstream response"
                );
            } else if (status >= 400) {
                System.out.println("Another HTTP error response");
            } else if (status == 200) {
                System.out.println(
                    "Received " + response.body().length +
                    " response bytes"
                );
            }

        } catch (HttpConnectTimeoutException ex) {
            System.err.println(
                "LOCAL connect timeout; no HTTP status inferred"
            );
        } catch (HttpTimeoutException ex) {
            System.err.println(
                "LOCAL request timeout; no HTTP status inferred"
            );
        } catch (SSLHandshakeException ex) {
            System.err.println(
                "TLS handshake/certificate failed"
            );
        } catch (IOException ex) {
            System.err.println(
                "Other I/O error: " +
                ex.getClass().getSimpleName()
            );
        }
    }
}
```

The host `api.example.test` is not a real endpoint to hit in this example; substitute an appropriate test server.

### Why Separate Exceptions from Statuses?

| Java observation | Safe interpretation |
|---|---|
| `HttpConnectTimeoutException` | New connection did not finish in time per API; no evidence origin returned an HTTP status |
| `HttpTimeoutException` | HTTP client did not finish request within configured timeout; do not infer `408`/`504` |
| `response.statusCode()==408` | Received an HTTP `408` response |
| `response.statusCode()==504` | Received an HTTP `504` response |
| `IOException` after headers in streaming mode | Likely body/transport error; preserve known status and body completeness state |
| `SSLHandshakeException` | TLS-layer error; not an HTTP code |

**Be cautious with handlers:** `BodyHandlers.ofByteArray()` pulls the body into RAM and only fits small bounded responses. With `BodyHandlers.ofInputStream()`, `send()` can return while the stream is still being read; continued reading needs proper deadlines and cancellation. Never assume request timeout covers JSON parsing/validation after `send()` returns.

### HTTP Statuses Are Data, Not Default Java Exceptions

In some other libraries, 4xx/5xx statuses can be converted to exceptions by policy (e.g., a `throwIfNot2xx` helper). Even then, distinguish:

- **Exceptions carrying a real response status**;
- **Transport/timeout exceptions with no HTTP response**.

Never look at the word "Exception" and conclude no status existed.

## 13. JavaScript Fetch: Status `408`/`504` Is Still a `Response`

`fetch()` in browsers normally **resolves to a `Response` for 4xx/5xx statuses**, so the client must explicitly inspect `response.ok` and `response.status`.

```javascript
async function loadOrder() {
  const signal = AbortSignal.timeout(3000);

  try {
    const response = await fetch("/api/orders/42", {
      method: "GET",
      headers: { Accept: "application/json" },
      signal
    });

    if (response.status === 408) {
      throw new Error(
        "HTTP 408: server did not receive request in time"
      );
    }

    if (response.status === 504) {
      throw new Error(
        "HTTP 504: gateway timed out waiting for upstream"
      );
    }

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    // If API returns 204, handle separately; do not call json().
    if (response.status === 204) {
      return null;
    }

    const type = response.headers.get("content-type") ?? "";
    if (!type.toLowerCase().startsWith("application/json")) {
      throw new Error(
        "Unexpected response Content-Type: " + type
      );
    }

    return await response.json();
  } catch (error) {
    if (signal.aborted) {
      console.error("LOCAL timeout/abort", signal.reason);
    } else {
      console.error("HTTP or transport/parse error", error);
    }
    throw error;
  }
}
```

### Distinguishing Error Branches

- If server/gateway returns `408`/`504` before signal expiry, `fetch()` receives a `Response` with that status; code explicitly throws an `Error` describing the HTTP response.
- If the signal expires **before receiving a response** or during body reading, `fetch`/`response.json()` rejects with an abort/timeout error. **No new `408`/`504` status is created by `AbortSignal`.**
- If the browser hits DNS/TCP/TLS failure or is blocked by CORS, JavaScript may only see a `TypeError`/network error lacking lower-layer details. Use DevTools Network and gateway logs.
- If `200` arrived and the body aborts during JSON reading, **a local timeout can still occur after a status was seen**. Good telemetry records both facts.

`AbortSignal.timeout` support depends on runtime/browser, and its timing is not guaranteed hard real-time in every case (suspended tabs or busy main thread). Nor can it cancel an already-committed server transaction.

### Do Not Turn HTTP 504 into "Disconnected"

A `504` response has a status line, headers, and possibly a Problem Details body. Read the actual response `Content-Type`. A gateway might return HTML:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: text/html

<html><body>Gateway Timeout</body></html>
```

Calling `response.json()` immediately causes a parse error and hides the `504`. Always check **status + media type** before a body decoder.

## 14. `curl`: Exit Code 28 Differs from HTTP Status `408`/`504`

`curl` keeps **tool exit code** and **HTTP response status** separate.

Example in Bash/POSIX:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --output /dev/null \
  --write-out 'curl_exit=%{exitcode} http=%{http_code} total=%{time_total}s first_byte=%{time_starttransfer}s\n' \
  'https://api.example.test/orders/42'
```

`api.example.test` is an illustrative address; replace it with a test endpoint. `/dev/null` fits Unix; on Windows use `NUL`. `%{exitcode}` requires a curl version supporting that variable.

| Sample output | Meaning |
|---|---|
| `curl_exit=28 http=000` | Curl timed out before any applicable HTTP status; `000` is **not** an HTTP status |
| `curl_exit=0 http=408` | HTTP `408` response received, transfer completed per curl when fail-on-status is off |
| `curl_exit=0 http=504` | HTTP `504` response received, transfer completed per curl when fail-on-status is off |
| `curl_exit=22 http=504` | HTTP `504` present; curl told to fail on HTTP error via corresponding flag |
| `curl_exit=28 http=200` | Likely received status `200` then timed out transferring body; log bytes/framing |

By default, `curl` **does not treat HTTP 4xx/5xx as exit code 22** merely because the status is unsuccessful. To exit non-zero on HTTP 4xx/5xx while still keeping the error body, on supported versions use:

```bash
curl --fail-with-body \
  --include \
  'https://api.example.test/orders/42'
```

`--fail-with-body` turns many HTTP 4xx/5xx into exit code `22` per curl semantics. **That does not alter the actual HTTP status**, e.g., 504 stays 504. If a connection times out before a response, enabling this flag **does not synthesize a 504 response**.

### Connect Timeout, Total Transfer Timeout, and Upstream Timeout

```bash
curl --connect-timeout 0.8 --max-time 3 \
  'https://api.example.test/orders/42'
```

- `--connect-timeout` limits the **connection establishment** phase per curl semantics, potentially covering DNS/TCP/TLS for the connection used.
- `--max-time` limits **one transfer**; it does not change gateway/server timeouts.
- If the gateway has a **2-second** upstream timeout, the client can receive HTTP `504` before hitting `--max-time 3`.
- If the gateway waits **10 seconds** while curl uses `--max-time 3`, curl can return **exit 28** before the gateway ever sends `504`.

### `time_*` Milestones Must Not Be Summed Directly

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from transfer start** per curl semantics, not independent segments. When analyzing DNS/TCP/TLS/TTFB, take differences between suitable milestones while accounting for connection reuse, proxies, redirects, and HTTP version.

## 15. Building a Test Environment to See the Difference

The goal is to observe **local timeouts** and **real HTTP statuses** on a system you control; never deliberately load production services.

### A. Deliberately Slow Java Server: Test Local Caller Timeout

The Java JDK includes a small HTTP server in module `jdk.httpserver`. The Java 17 example below responds after **2.5 seconds** so a caller can test a 1-second timeout.

Save as `SlowDemo.java` in your learning environment:

```java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class SlowDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8085), 0
        );

        server.createContext("/slow", exchange -> {
            try {
                Thread.sleep(2500);
                byte[] body = "{\"ok\":true}"
                    .getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                    "Content-Type", "application/json"
                );
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.close();
            } catch (java.io.IOException e) {
                // Client may already have disconnected while server responded slowly.
                System.err.println(
                    "Response write failed: " + e.getMessage()
                );
            }
        });

        server.start();
        System.out.println("Listening on http://127.0.0.1:8085");
    }
}
```

Run in a development environment with JDK 17+:

```bash
java --add-modules jdk.httpserver SlowDemo.java
```

In another terminal:

```bash
curl --max-time 1 \
  --write-out 'curl_exit=%{exitcode} http=%{http_code}\n' \
  'http://127.0.0.1:8085/slow'
```

Expected under simple conditions: curl times out locally before the server sends response headers, typically **exit 28** with no HTTP status. Changing to `--max-time 5` lets the server return `200` with JSON, since 5 seconds exceeds the expected processing time.

**Key observation:** the server never sent HTTP 408 or 504. Curl giving up after 1 second is a **caller-side timeout**.

This illustrative server lacks controlled shutdown or production concurrency limits; use it only for loopback learning and stop the process afterward.

### B. Mock Server Returning 408/504: Tests HTTP Response Handling Branch Only

To test a client **distinguishing statuses**, you can write a mock/test HTTP server configured to **intentionally return `408` or `504`** immediately upon receiving a request.

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0

```

and:

```http
HTTP/1.1 504 Gateway Timeout
Content-Length: 0

```

The client will observe **real `408`/`504` statuses** and `curl` can exit 0 if fail-on-status is disabled. However, **this is a mock response to exercise handler branches**, not reproducing the standard causes of 408 (server receiving incomplete request) or 504 (gateway waiting on upstream).

### C. Reproducing `504` in a True Gateway Role

A more realistic test needs:

1. A **test upstream** that intentionally delays before sending a response.
2. A **reverse proxy/gateway** pointing at the upstream with a short upstream timeout.
3. A **client timeout longer than** the gateway's upstream timeout.
4. Calling through the proxy and observing a `504` response if that matches proxy policy.
5. Reading gateway error logs to confirm the gateway itself timed out waiting on upstream.

Depending on the product, upstream failures can yield `502`/`503`/`504` differently and may drop connections instead of sending error bodies; do not assume every proxy generates `504` for every failure.

### D. Reproducing `408` in a Slow-Request-Receive Scenario

You need an HTTP server/test proxy enforcing a **request header/body receive timeout**, then send an **incomplete request** in a controlled environment. Do not use a route that already received the full request and sleeps 3 seconds to infer 408; that scenario is **slow server processing**, not a server waiting for an incomplete request.

**Never run slow-request/slowloris tests or intentionally hold connections against unauthorized systems.**

## 16. NGINX/Gateway: Distinguishing Client-Receive Timeouts from Upstream Read Timeouts

A reverse proxy can apply different limits in each direction:

| Example NGINX directive | Primary scope |
|---|---|
| `client_header_timeout` | Waiting for client to send request headers |
| `client_body_timeout` | Waiting for read progress on request body from client |
| `proxy_connect_timeout` | Connecting to upstream |
| `proxy_send_timeout` | Sending request to upstream |
| `proxy_read_timeout` | Reading response from upstream; typically measures **gap between two reads** |
| `send_timeout` | Sending response from proxy to downstream client |
| `keepalive_timeout` | Idle connection between requests |

An illustrative configuration (not recommended to copy straight into production):

```nginx
server {
    listen 80;

    client_header_timeout 10s;
    client_body_timeout   15s;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_connect_timeout 1s;
        proxy_send_timeout    5s;
        proxy_read_timeout    2s;
        send_timeout          10s;
    }
}
```

If upstream does not send a response within the interval permitted by `proxy_read_timeout`, the proxy can generate **`504` if headers have not yet been sent to the client**. However, **`proxy_read_timeout 2s` is not a 2-second total deadline**: if upstream keeps sending bytes steadily before each 2-second gap expires, the response can drag on far longer.

If the client sends request headers/body too slowly, the **client header/body timeout** group applies instead, not `proxy_read_timeout`. Depending on circumstances, the proxy may return `408` or close the connection; never assume from setting names alone that the client will definitely receive 408.

### When the Client Has Already Closed the Connection

Some NGINX configurations and scenarios log **`499`** in access logs when the client closes the connection before the response finishes. `499` is **not a standard HTTP status** a client can rely on reading. It can accompany a client-side timeout, but check logs for cause and request lifecycle rather than assuming every 499 is a deadline hit.

## 17. Retrying After Local Timeout, 408, or 504: No Rule Says "Just Retry"

All three situations can be transient, yet **retrying still depends on method, idempotency, already-processed data, and remaining time budget**.

| Signal | Safe to retry? | Risks/conditions |
|---|---|---|
| Local connect timeout before sending HTTP | Possibly, per policy | Transient network/service issue, budget remaining |
| Local response timeout after `POST` | **Do not retry blindly** | Server may already have received and committed |
| HTTP `408` | Possible when RFC-appropriate and request is replayable | New connection, method/body/idempotency, and attempt cap |
| HTTP `504` on `GET` | Possibly per policy | Upstream may still be working; retry/backoff/quota |
| HTTP `504` on `POST /payments` | **Do not retry blindly** | Ambiguous outcome, risk of double payment |
| HTTP `400` from malformed JSON | Usually no | Resending identical body will not fix it |
| HTTP `429`/`503` | Per rate-limit/policy | `Retry-After` if present, budget, and server load |

### `408` and Request Replay

RFC 9110 allows a client whose request was in flight to consider **repeating the request on a new connection** upon receiving 408 under suitable conditions. However, this is **not an unconditional command to retry every method**.

Check:

- Is the request body *replayable*?
- Does the method have **safe/idempotent** semantics?
- Could the receiver already have executed side effects?
- Is there an idempotency key contract or status verification mechanism?
- Are overall deadline and retry quota still available?

GET is generally easier to retry than a resource-creating POST. For payment POSTs, a **server-enforced idempotency key** or outcome reconciliation is needed before replaying.

### `504` Does Not Prove Upstream Failed to Commit

Example:

```text
Client ─ POST /payments ─> Gateway ─> Payment
                                   │
                                   ├─ Payment committed
                                   └─ Response slow/lost

Gateway upstream wait expires → HTTP 504
```

The client receives 504, yet the payment may already have occurred. Immediately issuing another POST without reconciling risks duplicate transactions.

### Retries and Backoff Also Consume Budget

```text
Total budget: 3000 ms
Attempt 1:   1700 ms (504 or timeout)
Backoff:      200 ms
Remaining:   1100 ms before margin
Attempt 2: must not be re-granted 3000 ms
```

Set max attempt caps, **exponential backoff with jitter**, rate/concurrency limits, and monitor retries across client/gateway/backend to prevent retry storms.

## 18. HTTP/1.1, HTTP/2, and HTTP/3 Do Not Change the Meaning of 408/504

Framing and stream cancellation mechanisms change across HTTP versions, while status semantics remain governed by HTTP Semantics.

### HTTP/1.1

- HTTP requests have a request line, headers, and framed body.
- Persistent connections can span multiple requests.
- Server 408 responses may include `Connection: close`.
- Response bodies can use `Content-Length` or `Transfer-Encoding: chunked`; clients must check completeness.

### HTTP/2

- Multiple streams are multiplexed over one connection.
- A reset stream is **not automatically HTTP 504**.
- 408/504 responses are still represented via the `:status` pseudo-header if the server actually returns a response.
- HTTP/1.1 `Transfer-Encoding: chunked` is not used.

### HTTP/3

- Runs over QUIC/UDP with integrated TLS 1.3.
- QUIC stream/connection errors do not automatically convert to caller-side `408` or `504`.
- Statuses 408/504 keep their HTTP meanings, while body completion follows HTTP/3 stream semantics.

**Never map TCP resets, HTTP/2 `RST_STREAM`, or QUIC stream resets to HTTP status codes.** Those are distinct protocol/transport signals and can occur either before or after headers arrive.

## 19. Observability and Tracing: Finding Which Side Owned the Timeout

When a client reports an error, gather **evidence at every hop**:

```text
operation=loadOrder
method=GET
route=/orders/{id}
client_deadline_ms=3000
client_elapsed_ms=3005
client_result=local_timeout
http_status=none
trace_id=abc123
```

Another example when the gateway returns 504:

```text
client_result=http_response
http_status=504
client_elapsed_ms=2100
gateway_upstream_wait_ms=2000
gateway_failure_stage=upstream_response_headers
gateway_error=upstream_timeout
trace_id=xyz456
```

This is an illustrative log schema, not HTTP headers. `http_status=none` means **telemetry at that layer had no response**; not an actual HTTP status named "none".

### Useful Fields

| Field | Helps answer |
|---|---|
| `trace_id` / `request_id` | Links client, gateway, backend |
| `caller_deadline_ms` / `remaining_ms` | When did the caller expire? |
| `http_status` + `response_received` | Was there an actual HTTP response? |
| `failure_owner` | Client, gateway, backend, or DB? |
| `failure_stage` | DNS, connect, TLS, request_body_read, upstream_wait, response_body |
| `exception_class` / cause chain | Local timeout or another connection failure? |
| `upstream_status` / gateway error log | Did gateway get an upstream response? |
| `bytes_sent`, `bytes_received` | How much of request/response transferred? |
| `body_complete` | Was full body received or truncated? |
| `attempt`, `retry_reason` | Were retries stacked across layers? |
| `http_version` | HTTP/1.1, HTTP/2, or HTTP/3? |

**Do not sum nested spans** to calculate total latency. Client-to-gateway, gateway-to-backend, and DB query can all nest inside one shared timeline; use waterfalls/critical paths instead of double-counting time.

### Correlating Time Across Machines

Use `System.nanoTime()` to measure elapsed time **within one process**; never compare monotonic values across two machines directly. When using absolute deadlines across hops, account for clock skew and local max limits. An internal deadline header only takes effect if applications actually **propagate and enforce** it.

## 20. Quick Diagnosis: Which Signal to Look At, Whom to Ask

| User reports | First thing to check | Side to investigate deeply |
|---|---|---|
| "Java threw `HttpTimeoutException`" | Did any response arrive? Connect/request/body timeout? | Client timing, proxy, and backend traces |
| "Browser cancelled after 3 seconds" | `AbortSignal`, Fetch/Network, was status received? | Browser + gateway |
| "Received HTTP `408`" | Did server/proxy receive full request headers/body? | Request receiver side |
| "Received HTTP `504`" | Which upstream hop did the gateway time out on? | Gateway + upstream |
| "Received 502" | What upstream response/transport/protocol failed? | Gateway error logs |
| "GET got 200 but JSON missing" | Was framing/body fully read? | Client body, gateway streaming |
| "POST timed out, server has record" | Did side effects commit? Duplicate retry? | Backend business state/idempotency |
| "Curl exit 28, http=000" | Was any HTTP response received? | Curl timing + DNS/connect/TLS/response wait |
| "Curl exit 0, http=504" | Gateway returned a 504 response | Gateway/upstream logs |
| "Proxy logged 499" | When and why did the client close? | Proxy + client deadline |

### 8-Step Procedure

1. **Identify method and URL:** `GET`, `POST`, upload, or stream; did URL redirect?
2. **Was there a real HTTP response?** Did status/headers arrive?
3. **If not:** inspect DNS/connect/TLS/write/read/overall timeouts and exceptions/causes.
4. **If `408`:** focus on server/proxy request receive timing, upload, and framing.
5. **If `504`:** focus on gateway/proxy and upstream response timing, queuing, connect, TLS.
6. **Check body completeness:** both success and error responses can truncate mid-stream.
7. **Determine business outcome:** especially for POST/PUT/DELETE, verify idempotency/commit state.
8. **Tune the right per-phase timeout and shared deadline**, without raising all limits simultaneously.

## 21. Design Mistakes to Avoid

| Mistake | Why it is wrong | Right approach |
|---|---|---|
| Caller timeout = HTTP 408 | 408 is server not receiving complete request | Keep local exceptions separate from HTTP statuses |
| Java `HttpTimeoutException` = HTTP 504 | 504 is a gateway/proxy response | Log 504 only when response actually received |
| HTTP 504 means browser DNS broke | Browser received response from gateway | Investigate upstream hop |
| HTTP 408 means server DB query was slow | 408 relates to receiving the request | Check header/body receive timeouts |
| HTTP 504 guarantees POST did not commit | Backend may have committed and responded late | Idempotency/reconciliation |
| Seeing `200` and assuming response succeeded | Body can truncate after headers | Verify framing and parse |
| Setting every timer to 3 seconds | Causes races, lacks margin, no shared budget | Propagate remaining budget per policy |
| Resetting deadline on each retry/redirect | Total operation violates SLO | Use one shared deadline |
| Curl exit code 28 turned into HTTP 28 | Two different numbering systems | Log exit code and `http_code` separately |
| Curl exit code 0 assumed to be HTTP 200 | HTTP 408/504 can exit 0 by default | Check actual status |
| Parsing gateway error body as JSON by default | Proxy may return HTML | Check response `Content-Type` |
| Retrying every 408/504 immediately | Can increase load or duplicate work | Backoff/jitter, idempotency, quotas |
| Treating abort as rollback | Backend may continue or have committed | Best-effort cancellation + integrity |
| Recording 499 as standard HTTP status | 499 is a non-standard NGINX log code | Record the log source clearly |
| Reading only client logs | Misses gateway/backend timeout origin | Multi-hop tracing and phase checks |

## 22. Self-Check Exercises

**Question 1.** Java HttpClient sets a 2-second timeout and throws `HttpTimeoutException` before any response arrives. Should `HTTP 408` be logged?

**Answer:** No. This is a caller-side timeout; there is no evidence the server actually sent a `408` response.

**Question 2.** Server waits for a client to finish sending request headers while the client trickles partial data for 15 seconds. Which status may apply?

**Answer:** `408 Request Timeout`, because the server did not receive the complete request within the time it was prepared to wait. The server might also close the connection without sending a response.

**Question 3.** Gateway sends a request to upstream and waits 2 seconds with no response, while the client allows 10 seconds. What can the client receive?

**Answer:** `504 Gateway Timeout` if the gateway generates and delivers a `504` response upon upstream timeout. The client does not need to hit its local deadline.

**Question 4.** Gateway timeout is 8 seconds, yet client only waits 2 seconds. Is the client guaranteed to receive `504`?

**Answer:** No. The client can cancel after 2 seconds, before the gateway hits its 8-second timeout.

**Question 5.** A client receives status `200` after 100 ms, then the body drops at 2 seconds due to read timeout. Is the result HTTP 408 or 504?

**Answer:** Neither automatically. Status `200` already arrived, accompanied by an incomplete body and local read/timeout error.

**Question 6.** `curl --max-time 1` stops a slow request with exit code 28 and `http_code` 000. Is `000` an HTTP status code returned by the server?

**Answer:** No. `000` is how curl represents no applicable HTTP status; exit 28 is the tool's timeout error.

**Question 7.** `curl` receives HTTP 504 without `--fail` enabled. Can its exit code be 0?

**Answer:** Yes. Curl can complete the HTTP transfer and exit 0 even when status is 504; check `http_code` separately.

**Question 8.** `fetch` receives a `408` response. Does the promise reject solely because of this status?

**Answer:** Usually no. Fetch resolves `Response` with `status=408`; the application checks `response.ok`/`status` and decides how to handle it.

**Question 9.** Does `AbortSignal.timeout(3000)` force the server to emit `408` after 3 seconds?

**Answer:** No. The signal is caller-side timeout/cancellation; it does not force the server to send status 408.

**Question 10.** Should you retry `POST /payments` immediately upon receiving `504`?

**Answer:** Not automatically. The backend may have committed. You need a server-enforced idempotency key or status lookup/reconciliation.

**Question 11.** How does HTTP `408` differ from HTTP `504`?

**Answer:** `408`: the receiver did not get a complete request in time. `504`: a gateway/proxy did not get a required upstream response in time.

**Question 12.** Browser receives HTTP 504 from a CDN. Can you conclude DNS between browser and CDN failed?

**Answer:** No. The browser already received an HTTP response. Failure may be on the CDN/gateway → origin/upstream hop.

**Question 13.** Is NGINX log `499` a standard HTTP status returned to browsers?

**Answer:** No. 499 is a non-standard log code typically related to the client closing the connection, not a standard HTTP status.

**Question 14.** An HTTP/2 stream is reset before headers arrive. Does that automatically become HTTP 504?

**Answer:** No. Stream reset is an HTTP/2 signal; `504` exists only when a component actually sends an HTTP 504 response.

**Question 15.** Gateway has `proxy_read_timeout 2s`, yet upstream trickles 1 byte every 1.5s. Is the total response guaranteed to finish in 2s?

**Answer:** No. Read idle resets whenever bytes arrive; a total deadline or progress/throughput policy is needed for finite responses.

**Question 16.** Why does `504` not tell you whether the gateway timed out in DNS, connect, TLS, or response headers?

**Answer:** Because the status only indicates the gateway lacked a timely upstream response. Pinpointing the exact cause requires gateway error logs/traces and timeout configurations.

**Question 17.** Client has a 3-second overall deadline and already spent 2.4 seconds before a retry. Can it grant a fresh 3 seconds to the next attempt?

**Answer:** No. Only ~0.6 seconds remain before margin; backoff and the next attempt must stay within the shared deadline.

**Question 18.** If a server returns `304 Not Modified` with no JSON body, should the client wait until read timeout and report an error?

**Answer:** No. `304` carries no new body per HTTP semantics; the client/cache uses the stored representation when cache conditions are valid.

## Key Takeaways

- **Caller timeout is a local error/cancellation**, carrying no automatic HTTP status. It can occur before headers arrive or while reading the body.
- **`408 Request Timeout`:** server did not receive the complete **request** within its wait time. **`504 Gateway Timeout`:** gateway/proxy did not receive a timely **upstream response**.
- **A real `408`/`504` response** means the client received an HTTP status; do not equate it with `HttpTimeoutException`, `AbortSignal`, or `curl exit 28`.
- **Not receiving a result does not mean the server did nothing**, especially for `POST`. Before retrying, verify idempotency, body replayability, and business state.
- Overall operation deadlines must cover connect, TLS, upload, response wait, body, retries/redirects, and required parsing. Timeouts across hops **do not synchronize automatically**.
- Base diagnosis on **status, exception, stage, traces, body completeness, and gateway config**; adjust timeouts only after knowing who was waiting for what.

### References

- [RFC 9110 — HTTP Semantics: 408 Request Timeout, 504 Gateway Timeout, and idempotency](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing and connection management](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 stream framing and error handling](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 17 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html)
- [Java SE 17 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [curl — exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage: --max-time, --connect-timeout, --fail-with-body, --write-out](https://curl.se/docs/manpage.html)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [NGINX — core module: client_header_timeout / client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
