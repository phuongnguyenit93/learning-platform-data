# Measuring Timing, Collecting Secret-Redacted Logs, and Writing a Diagnostic Report

> **Chapter:** Hands-On Practice  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — the HTTP request–response journey through URLs, methods, status codes, headers, bodies, protocol versions, and connections; analyzing caching, redirects, content negotiation, and transport errors.

An API sometimes responds in 30 ms and other times takes 2 seconds; the browser reports "Failed to fetch" while `curl` receives `200 OK`; or the server returns `503` while the client logs only "request failed." Investigating requires **well-defined measurements**, **evidence linking each step**, and **logs safe to share without leaking credentials, cookies, or personal data**.

This hands-on practice guides you through an end-to-end workflow: spin up a local HTTP environment → measure timing milestones with `curl` and Java → record minimal data-safe logs → compare hypotheses → write a reproducible diagnostic report. Examples use only `127.0.0.1` and dummy data; when working on real systems, follow your organization's access, retention, and sharing policies.

## 1. Expected Outcomes and Standards of a Good Measurement

After this lesson, you should be able to:

1. Distinguish **HTTP statuses** returned by servers/proxies from **transport errors** when no HTTP response arrives.
2. Measure `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, `time_total`, and understand which milestones are **cumulative from the start**.
3. Compare normal requests, slow requests, redirects, conditional cache hits, and HTTP errors; avoid concluding "the server is slow" from a single isolated metric.
4. Collect logs containing method, route, status, timing, trace/request ID, and essential metadata; **omit** access tokens, session cookies, sensitive query strings, and personal bodies.
5. Write a report stating **test conditions, reproduction steps, data, hypotheses, evidence, bounded conclusions, and proposed next verification steps**.

A trustworthy measurement clearly states **what was measured, from where, and under what conditions**. Saying "the API took 500 ms" is insufficient. State "`curl` on the same machine measured `time_total` 0.50 s for a non-redirecting GET, 2 KB body, five runs; no TLS; isolated server processing time not measured."

## 2. Timing Anatomy of an HTTP Request

A request may pass through DNS → TCP (or other transport) connect → TLS if HTTPS → sending request → waiting for first byte → receiving the full response body. Caching, redirects, proxies, connection reuse, and HTTP versions change the actual journey.

```mermaid
flowchart LR
    A[Start] --> B[DNS]
    B --> C[Transport connect]
    C --> D[TLS if HTTPS]
    D --> E[Prepare and send request]
    E --> F[Wait for first response]
    F --> G[Receive body]
    G --> H[Finish]
```

### 2.1. Milestones Provided by curl

| Variable in `curl -w` | Meaning | Common Misunderstanding |
|---|---|---|
| `time_namelookup` | Seconds from start until name resolution completes | Not a steady "DNS query time" when DNS is cached, proxied, or calling an IP directly |
| `time_connect` | Seconds from start until transport/TCP connect completes | **Cumulative milestone**, not isolated TCP time |
| `time_appconnect` | Seconds from start until TLS/SSL (or equivalent) handshake completes | Can be `0` for plaintext HTTP without TLS; consider proxies and connection types |
| `time_pretransfer` | Seconds from start until curl is ready to begin transfer per its flow | Not equivalent to "server started processing"; can include protocol negotiation |
| `time_starttransfer` | Seconds from start until the first response byte arrives | Includes network time and waiting on server/proxy; often called **TTFB** |
| `time_total` | Seconds from start until curl finishes the transfer | Includes downloading body and may include redirects |
| `time_redirect` | Total seconds spent in redirect steps before final transfer when following redirects | Not redirect count; does not directly measure the final server |
| `num_redirects` | Number of redirects followed | `0` when not following redirects, even if initial response is `307` |
| `http_code` | Final HTTP code curl received | `000` usually means no useful status; check **exit code and transport error** |

To approximate intervals on a **simple** direct HTTPS connection:

```text
Name resolution      ≈ time_namelookup
Connection setup     ≈ time_connect - time_namelookup
TLS handshake        ≈ time_appconnect - time_connect
Wait first response  ≈ time_starttransfer - time_pretransfer
Receive remainder    ≈ time_total - time_starttransfer
```

This is an **approximate breakdown of curl's milestones**, not a formula isolating server CPU processing time. Sending the request, network RTT, proxies, DNS caching, TLS session resumption, body uploads, HTTP/2 multiplexing, or redirects can prevent those differences from representing independent components. A loopback HTTP endpoint like the lab below **has no TLS**, so never use `time_appconnect = 0` to claim certificates or TLS are "super fast" in real environments.

When a server processes slowly, `time_starttransfer` typically rises; when downloading a large body or over a slow link, `time_total - time_starttransfer` rises. Still verify **response size, compression, network, redirect count, and proxy hops** before concluding.

### 2.2. A Status Code Never Tells the Whole Story

- `200 OK` taking 2 seconds can still be a performance issue; `200` only expresses HTTP request semantics.
- `304 Not Modified` carries no new response body; short duration does not mean fresh JSON was downloaded.
- `302`, `307`, or `308` can make the client call another URL. Following vs. not following redirects changes total time and the **final status**.
- `406 Not Acceptable` and `415 Unsupported Media Type` relate respectively to acceptable response representations and request media types.
- `503 Service Unavailable` is a valid HTTP response at the transport layer; read `Retry-After` if present.
- DNS failures, TLS failures, connect timeouts, or connection resets may **lack any HTTP status code**. Keep a separate transport-error flag and never assign `500` by default.

## 3. Creating a Local HTTP Server for Repeatable Test Cases

Set up a small server at `http://127.0.0.1:8087` with routes:

| Route | Expected Response | What to Measure |
|---|---|---|
| `GET /api/items` | `200` + JSON, `ETag`, `Cache-Control` | Normal baseline response |
| `GET /api/items` + matching `If-None-Match` | `304`, no body | Conditional request and cache semantics |
| `GET /api/items` + `Accept: text/plain` | `406` | Content negotiation |
| `GET /api/slow` | `200` after ~300 ms | Elevated TTFB from simulated processing time |
| `GET /api/redirect` | `307` + `Location: /api/items` | Difference when following redirects |
| `GET /api/unavailable` | `503` + `Retry-After: 2` | Structured server HTTP error |

Requires JDK 11 or newer and `curl`. In PowerShell on Windows, use `curl.exe` if `curl` is mapped to another command. Shell examples use Bash's `\` line continuation; in PowerShell, keep arguments on **one line** or use PowerShell's line continuation syntax.

Create `HttpDiagnosticLab.java` **in the learner's exercise directory**, containing:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class HttpDiagnosticLab {
    private static final String ETAG = "\"items-v1\"";

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8087), 0);
        server.createContext("/api/items", HttpDiagnosticLab::items);
        server.createContext("/api/slow", HttpDiagnosticLab::slow);
        server.createContext("/api/redirect", HttpDiagnosticLab::redirect);
        server.createContext("/api/unavailable",
                HttpDiagnosticLab::unavailable);
        server.start();
        System.out.println("Lab: http://127.0.0.1:8087");
    }

    private static boolean requireGet(HttpExchange ex)
            throws IOException {
        if ("GET".equals(ex.getRequestMethod())) {
            return true;
        }
        ex.getResponseHeaders().set("Allow", "GET");
        send(ex, 405, "{\"error\":\"method_not_allowed\"}");
        return false;
    }

    private static void items(HttpExchange ex) throws IOException {
        if (!requireGet(ex)) return;

        // Recognize two common Accept patterns for the lab;
        // not a full Accept parser.
        String accept = ex.getRequestHeaders().getFirst("Accept");
        if (accept != null
                && !accept.contains("application/json")
                && !accept.contains("*/*")) {
            send(ex, 406, "{\"error\":\"not_acceptable\"}");
            return;
        }

        ex.getResponseHeaders().set("ETag", ETAG);
        ex.getResponseHeaders().set(
                "Cache-Control", "private, max-age=0, must-revalidate");
        ex.getResponseHeaders().set("Vary", "Accept");

        if (ETAG.equals(ex.getRequestHeaders()
                .getFirst("If-None-Match"))) {
            ex.sendResponseHeaders(304, -1);
            ex.close();
            return;
        }
        send(ex, 200, "{\"items\":[{\"id\":1,\"name\":\"Book\"}]}");
    }

    private static void slow(HttpExchange ex) throws IOException {
        if (!requireGet(ex)) return;
        try {
            Thread.sleep(300);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            send(ex, 503, "{\"error\":\"interrupted\"}");
            return;
        }
        send(ex, 200, "{\"result\":\"slow\"}");
    }

    private static void redirect(HttpExchange ex) throws IOException {
        if (!requireGet(ex)) return;
        ex.getResponseHeaders().set("Location", "/api/items");
        ex.sendResponseHeaders(307, -1);
        ex.close();
    }

    private static void unavailable(HttpExchange ex)
            throws IOException {
        if (!requireGet(ex)) return;
        ex.getResponseHeaders().set("Retry-After", "2");
        send(ex, 503, "{\"error\":\"temporarily_unavailable\"}");
    }

    private static void send(HttpExchange ex, int status,
                             String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        ex.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = ex.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

Run in the first terminal:

```bash
javac HttpDiagnosticLab.java
java HttpDiagnosticLab
```

If the JDK requires adding the HTTP server module when compiling/running, use `javac --add-modules jdk.httpserver HttpDiagnosticLab.java` and `java --add-modules jdk.httpserver HttpDiagnosticLab`. Keep the server running throughout the tests; stop with `Ctrl+C` afterward.

**Lab limitations:** Endpoints exist only for protocol observation. The server implements no authorization, persistence, full `Accept`/`If-None-Match` parsing, body limits, or production handling. `/api/slow` sleeps ~300 ms, though measured end-to-end times can be higher due to OS scheduling and machine load.

## 4. Measuring Each Request with curl Without Logging Secrets

### 4.1. Standard Metadata Command

Use `-o /dev/null` to **suppress the response body**, `-sS` to hide progress meters while still reporting errors, and `-w` to print only required metrics:

```bash
curl -sS -o /dev/null \
  --connect-timeout 2 --max-time 10 \
  -w 'status=%{http_code} redirects=%{num_redirects} http=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/items'
```

Timings printed by `curl` are in **seconds**. State the unit clearly in reports; multiply by 1000 to convert to milliseconds. For instance, `time_total = 0.300` seconds equals roughly 300 ms. You do not need to copy sensitive URLs into logs just to measure timing.

In Windows PowerShell, put this on one line and use `-o NUL` (Windows' null discard target). These tests use only local HTTP paths, so no secrets enter terminal history.

### 4.2. A Test Suite Sufficient for Reporting

**Test A — Baseline:** Repeat the command above several times and record `status`, `ttfb`, and `total`. Expect `200` and low loopback latency.

**Test B — Server processing wait:** Change the trailing URL to `http://127.0.0.1:8087/api/slow`. Expect `200` and `time_starttransfer` roughly 0.3 seconds higher than baseline. Do not claim it increases by **exactly** 300 ms.

**Test C — Conditional cache:** Inspect headers of the endpoint **solely because this lab uses dummy data**:

```bash
curl -i 'http://127.0.0.1:8087/api/items'
curl -i 'http://127.0.0.1:8087/api/items' \
  -H 'If-None-Match: "items-v1"'
```

First call expects `200` + `ETag: "items-v1"`; second call expects `304` with no response body. `curl` does not retain cached bodies to combine with `304`. Against real systems, **never print raw full headers/bodies blindly** because responses can carry `Set-Cookie`, session IDs, private data, or sensitive URLs.

**Test D — Redirect:** Compare not following vs. following redirects:

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} hops=%{num_redirects} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/redirect'

curl -sS -L --max-redirs 5 -o /dev/null \
  -w 'status=%{http_code} hops=%{num_redirects} redirect_time=%{time_redirect} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/redirect'
```

Expect the first command to show status `307`, `hops=0`; the second follows `Location` to `/api/items`, giving final status `200` and `hops=1`. `time_total` with `-L` covers multiple HTTP exchanges; never compare it directly against a single request without stating the redirect policy.

**Test E — HTTP error and content negotiation:**

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/unavailable'

curl -sS -o /dev/null \
  -H 'Accept: text/plain' \
  -w 'status=%{http_code} total=%{time_total}\n' \
  'http://127.0.0.1:8087/api/items'
```

Expect `503` and `406` respectively. Even for non-`2xx` statuses, `curl` normally exits with code `0` if HTTP communication completed. You can pass `--fail` or `--fail-with-body` to make curl fail per policy; when doing so, **distinguish the tool's exit code from the HTTP status**.

**Test F — Transport error:** Stop the server and call `/api/items` again. With nothing listening on port 8087, `curl` reports a connection failure; no real HTTP response exists. `status=000` printed by `-w` **is not HTTP status code 000**. In reports record `http_status=none` and the transport error category, avoiding attributing `500` to the server. Restart the server if continuing with later sections.

### 4.3. Controlled Repetition

A single random measurement does not represent the system. Run five iterations via:

```bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null \
    -w 'status=%{http_code} ttfb=%{time_starttransfer} total=%{time_total}\n' \
    'http://127.0.0.1:8087/api/slow'
done
```

With five samples, you can report **min / median / max** to see spread; it is insufficient for claiming stable percentiles like `p95`. Comparing two production setups demands larger sample sizes, warm-up, matched load, comparable network conditions, and transparent outlier handling. Record failures too—never silently drop failed runs from statistics.

**Note on independence:** Each `curl` call in the loop spawns a separate process and thus does not reuse connections across iterations. A reused Java `HttpClient` can leverage its connection pool. When comparing two tools, state connection reuse and measurement vantage point explicitly.

## 5. Measuring Total Duration with Java HttpClient and Emitting Minimal Logs

`curl` exposes detailed network milestones; Java `HttpClient` is suited for measuring **end-to-end duration from the application's perspective**, covering sending the request and finishing body consumption per the chosen `BodyHandler`. `System.nanoTime()` is right for elapsed intervals because it is a monotonic duration clock; `Instant.now()` is right for timestamps, whereas subtracting two wall-clock timestamps can break if the system clock adjusts.

Create `SafeHttpTimingClient.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public class SafeHttpTimingClient {
    public static void main(String[] args) throws Exception {
        String safeRoute = "/api/slow"; // Fixed route, no IDs/queries.
        URI uri = URI.create("http://127.0.0.1:8087" + safeRoute);

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        Instant observedAt = Instant.now();
        long startNs = System.nanoTime();
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startNs);

            // Never log raw full URL, request/response bodies,
            // Authorization, Cookie, or Set-Cookie.
            System.out.printf(
                    "at=%s method=GET route=%s status=%d duration_ms=%d " +
                    "http_version=%s auth_present=false%n",
                    observedAt, safeRoute, response.statusCode(),
                    durationMs, response.version());

        } catch (HttpTimeoutException ex) {
            printSafeError(observedAt, safeRoute, startNs, "timeout");
        } catch (IOException ex) {
            printSafeError(observedAt, safeRoute, startNs,
                    "transport_error");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            printSafeError(observedAt, safeRoute, startNs, "interrupted");
        }
    }

    private static void printSafeError(
            Instant at, String route, long startNs, String errorType) {
        long durationMs = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - startNs);
        System.out.printf(
                "at=%s method=GET route=%s http_status=none " +
                "duration_ms=%d error_type=%s%n",
                at, route, durationMs, errorType);
    }
}
```

Compile and run (while the server is running):

```bash
javac SafeHttpTimingClient.java
java SafeHttpTimingClient
```

Example **output format** (timings vary per machine):

```text
at=2026-01-01T00:00:00Z method=GET route=/api/slow status=200 duration_ms=355 http_version=HTTP_1_1 auth_present=false
```

**Limitations of Java measurement:** `BodyHandlers.discarding()` receives and discards the body; `client.send(...)` duration spans the transfer until the handler finishes consuming the body, not isolated server CPU time. Connect timeout differs from request timeout; on network errors, no HTTP response may ever have existed. This code illustrates local measuring/logging structure, not a production retry, metrics, or tracing library.

If switching to `BodyHandlers.ofString()` to inspect a body, **do not log the body by default**. When investigating JSON/schema bugs, use dummy fixtures or extract only explicitly permitted fields.

## 6. Collecting Secret-Redacted Logs: Keep Signals, Drop Sensitive Contents

This step is mandatory before pasting any evidence into issues, chats, tickets, or reports. The best rule is **not collecting sensitive data in the first place**; redaction is an extra safeguard when sanitizing existing records.

### 6.1. Which Fields Are Usually Useful for Diagnosis?

A structured record might contain:

```json
{
  "observed_at_utc": "2026-01-01T00:00:00Z",
  "client": "java-httpclient",
  "method": "GET",
  "route": "/api/slow",
  "request_id": "lab-request-001",
  "http_version": "HTTP_1_1",
  "http_status": 200,
  "duration_ms": 355,
  "redirect_count": 0,
  "accept": "application/json",
  "auth_present": false,
  "request_body_logged": false,
  "response_body_logged": false
}
```

The timestamp and request ID above are **illustrative placeholders**, not real lab output. In real systems, `request_id`/`trace_id` must come from a controlled mechanism; they can link to personal data in other systems, so restrict access permissions and retention.

You can add fields like `cache_result` (if actually measured), `content_type`, `content_encoding`, `response_size_bytes`, DNS/TLS/timeout error category, redirect hops, or **approved** upstream names. Never label a response "cache hit" solely because it was fast, or "server processing 350 ms" solely from client total duration.

### 6.2. Where Secrets Commonly Leak

| Location | Potentially Exposed Data | Recommended Action |
|---|---|---|
| Request headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key`, custom tokens | Strip all **values**; log `auth_present=true` if needed |
| Response headers | `Set-Cookie`, `Location` with `code`/`token`, custom secrets | Mask cookie values; parse and sanitize redirect URLs |
| URL | `?access_token=...`, `?email=...`, real IDs in path | Record `route template` and an allowlist of safe query keys |
| Request/response body | Passwords, OTPs, addresses, emails, payment data, error echoes of input | Omit by default; if needed, log schema, byte size, or dummy sample |
| Trace, HAR, DevTools | Headers, query, cookies, `postData`, response bodies, IPs, user IDs | Inspect **the entire exported file** before sharing |
| Terminal and commands | `Copy as cURL` can include tokens/cookies; shell history saves secrets | Never paste unredacted real commands, even just for "quick debugging" |

`HttpOnly` restricts script access to cookies in typical browser flows, yet **does not hide cookies from HTTP traces or logs**. Bearer tokens, JWTs, and session IDs must be treated as secrets even if they look like meaningless strings. Base64 in HTTP Basic **is not security encryption**.

### 6.3. Before-and-After Sanitization Example

The raw sample below is entirely fictional; never use real credentials:

```http
GET /v1/orders/72913?email=demo%40example.test HTTP/1.1
Host: api.example.test
Authorization: Bearer EXAMPLE_ONLY_TOKEN
Cookie: session=EXAMPLE_ONLY_SESSION
Accept: application/json
X-Request-Id: example-req-01
```

```http
HTTP/1.1 302 Found
Location: /login/callback?code=EXAMPLE_ONLY_CODE
Set-Cookie: session=EXAMPLE_ONLY_NEW_SESSION; HttpOnly; Secure
Cache-Control: no-store
```

What should go into the report:

```http
GET /v1/orders/{orderId}?email=[REDACTED_EMAIL] HTTP/1.1
Host: api.example.test
Authorization: [REDACTED_SECRET]
Cookie: [REDACTED_COOKIE]
Accept: application/json
X-Request-Id: example-req-01
```

```http
HTTP/1.1 302 Found
Location: /login/callback?code=[REDACTED_SECRET]
Set-Cookie: [REDACTED_COOKIE]
Cache-Control: no-store
```

This preserves `GET`, route, `Accept`, status `302`, presence of a redirect, and `Cache-Control`. It **removes** tokens/cookies, email, order ID, and authorization code. `[REDACTED_*]` markers are annotations for reading evidence; a redacted message is not necessarily a valid replayable HTTP request.

If you edit a body while keeping the original `Content-Length`, `Content-Encoding`, checksum, or signature, the illustrative message will conflict with itself. Remove or explicitly annotate headers that no longer match the edited bytes; when debugging signature or compression failures, use controlled test data rather than sanitized exports to verify integrity.

### 6.4. Designing Allowlist-Based Logging

Define an **allowlist of permitted fields**, such as `method`, `http.route`, `status`, `duration_ms`, and `error_type`. Never log raw `headers.toString()`, `URI.toString()`, request bodies, or response bodies by default.

When sanitizing collected data, you should:

1. Parse URLs into host/path/query; handle repeated query keys, URL-encoding, `Location` URLs, and path identifiers.
2. Match **header names case-insensitively**; include system-specific custom headers, not just `Authorization`.
3. Parse JSON/form/XML/multipart bodies structurally across nested levels; drop binary or unknown-schema bodies.
4. Inspect both requests **and** responses, including `4xx`/`5xx` and redirect chains.
5. Test redaction with dummy tokens; **reopen the final log/HAR/image artifact**, not just a preview snippet.

Regex searches for the word "token" alone are insufficient: secrets hide in nested JSON, custom headers, encoded queries, or reflected error messages. Likewise, replacing secrets with plain hashes does not anonymize them: emails and many IDs can be brute-forced or correlated. When correlation is needed, use controlled pseudonyms, protected mappings, and proper retention policies.

**Note when using curl:** `-v`, `--trace`, `--trace-ascii`, `-i`, `-D`, and `Copy as cURL` are helpful yet can capture headers, URLs, or bodies holding secrets. In this lab you can use them on dummy data. In real environments, prefer selective metadata logging or write to restricted storage and sanitize before sharing; never distribute raw traces.

## 7. Running a Methodical Diagnostic Session

When investigating "API slow or failing," progress from facts to hypotheses:

```mermaid
flowchart TD
    A[Receive symptom and goal] --> B[Identify method, route, and environment]
    B --> C[Measure status, transport errors, and timing]
    C --> D[Collect logs/traces with allowed fields only]
    D --> E[Correlate client, proxy, and server via request ID]
    E --> F{Hypothesis backed by evidence?}
    F -->|Not yet| G[Choose controlled follow-up test]
    G --> C
    F -->|Yes| H[Write report: evidence, limits, actions]
```

### Step 1 — Frame the Incident

Record method, **sanitized route**, environment (local/staging/production), network region if permitted, client version, UTC start/end times, and specific symptom—for example, "GET `/api/slow` on loopback returns `200` with higher TTFB than baseline."

Never include `user@password`, query tokens, or cookies in shared URLs. Replace path segments holding personal IDs with route templates.

### Step 2 — Confirm Whether an HTTP Response Arrived

A `2xx`/`3xx`/`4xx`/`5xx` status is an HTTP signal; proceed to inspect headers and body per policy. If no status arrived, investigate DNS, TCP, TLS, proxy, firewall, timeouts, client cancellation, connection resets, and browser CORS policy. On CORS errors, the server **may** have returned an HTTP response that browser scripts are barred from reading; cross-check DevTools and server logs when authorized.

### Step 3 — Separate Timing Milestones

Compare baseline against the failing case using the same method. Elevated `time_namelookup` points toward DNS; elevated `time_connect` points toward connection setup/path to upstream; elevated `time_starttransfer` points toward server, queueing, or network; elevated `time_total` with flat TTFB points toward body transfer. Treat these as **investigative leads**, not root-cause proof.

### Step 4 — Locate the Matching Request on the Server

If the system emits `X-Request-Id` or `traceparent`, use controlled IDs to correlate events across client, gateway, and server. Keep in mind machine clocks can skew, time zones differ, and failed attempts may never have reached the server.

Compare across layers:

| Layer | Evidence to Inspect | Questions |
|---|---|---|
| Client | `time_total`, timeout, status, redirect count, error type | Did a response arrive, or did connection fail? |
| Proxy/gateway | Upstream target, status, upstream latency, internal retries | Was time spent in gateway or upstream? |
| Server | Route handler time, queue/DB/dependency latency, error code | Did it wait on dependencies, locks, or slow processing? |
| Cache | Policy, key, `ETag`, `If-None-Match`, `Vary`, confirmed hit/miss | Did a `304` or unintended cached variant happen? |
| Client/browser policy | Redirects, CORS, cookies, content negotiation | Did HTTP succeed yet client rejected/altered handling? |

Never sum server, proxy, and client durations mechanically if intervals **overlap**, start at different reference points, or span different retry/redirect attempts.

### Step 5 — Classify and Test Hypotheses

| Observed Symptom | Initial Hypothesis | Recommended Follow-Up Test |
|---|---|---|
| High `ttfb`, small body, status `200` | Slow server, queue, or upstream | Correlate server spans/DB metrics by request ID; hold body size constant |
| Large `total - ttfb`, large body | Slow transfer, compression, bandwidth, or client body consumption | Record `Content-Length`/received bytes, `Content-Encoding`, test another network |
| High `time_connect` | Slow connection setup or network to proxy/server | Check connect timeout, destination address, proxy/network path |
| `http_code=000` and non-zero curl exit | No valid HTTP response received | Read stderr and exit code; classify DNS, connect, TLS, or timeout |
| `307` → `200` with `-L` | Redirect triggered another HTTP exchange | Record redirect count/time and inspect sanitized `Location` |
| `304` yet client lacks new JSON | Conditional request; prior cached copy reused if present | Inspect cache state, `ETag`, `If-None-Match`, `Vary` |
| `406` or `415` | Negotiation or request content-type mismatch | Inspect `Accept`, `Content-Type`; compare against endpoint contract |
| `503` + `Retry-After` | Upstream temporarily unavailable | Check retry budget/backoff; separate safe retries from state-changing POST |

## 8. Summarizing Numbers Without Distorting Meaning

Suppose you run the lab and build an **illustrative hypothetical** table as follows (not real numbers measured from your machine):

| Request Type | Final Status | Redirects Followed | Hypothetical TTFB | Hypothetical Total | Verifiable Interpretation |
|---|---|---:|---:|---:|---|
| `GET /api/items` | 200 | 0 | 3 ms | 4 ms | Lightweight local baseline |
| `GET /api/slow` | 200 | 0 | 304 ms | 305 ms | Consistent with 300 ms server sleep |
| `GET /api/redirect` without `-L` | 307 | 0 | 2 ms | 2 ms | Measures redirect response only |
| `GET /api/redirect` with `-L` | 200 | 1 | 5 ms | 6 ms | Covers redirect hop and final request |
| `GET /api/unavailable` | 503 | 0 | 2 ms | 3 ms | HTTP error response, not transport failure |

Do not read those numbers as performance benchmarks. Busy machines, JDK/JIT warmup, connection reuse, body reading strategy, DNS, hardware, and proxies all affect numbers. In production investigations, reports should state **sample count, measurement window, load conditions, median/percentile method, and error counts**.

A summary for 10 runs might look like:

```text
Route: GET /v1/catalog/{itemId}
Environment: staging, single client/network path
Runs: 10; HTTP successes: 8; HTTP 503 errors: 1;
connection errors: 1 (no HTTP status)
Timing: client elapsed_time_ms, not server CPU time
Statistics: min/median/max across 8 successful runs;
list the 2 failed runs separately
Limitation: small sample size, insufficient for production p95 inference
```

When reporting percentiles, state the calculation method and sample size. Never lump fast `503`s into "API responds fast," never exclude timeouts from failure rates, and never use a standalone mean latency to hide tail spikes.

## 9. Writing a Diagnostic Report: Applicable Template

A good report lets others **reproduce the issue and evaluate conclusion strength**, while remaining safe to share.

### 9.1. Report Skeleton

```markdown
# HTTP Diagnostic Report — [Internal Incident ID]

## Goal and Symptoms
- Symptom: [what was observed, without guessing root cause]
- Impact: [affected users/features]
- Scope: [environment, client, sanitized route template]
- Measurement window: [UTC, time range]

## Methodology
- Client/tool and version: [curl/Java/browser]
- Endpoint: [method + route template; omit credentials/secret queries]
- Policies: [timeouts, redirects, cache, iterations, concurrency]
- Vantage point: [client host, gateway, server]
- Metrics and units: [curl seconds / Java milliseconds]
- Sample size and statistics: [...]

## Observed Results
| Case | HTTP Status | Transport Error | TTFB | Total | Redirects |
|------|-------------|-----------------|------|-------|-----------|
| ...  | ...         | ...             | ...  | ...   | ...       |

## Redacted Evidence
- Shareable Request ID/trace ID: [...]
- Log metadata: [...]
- Essential semantic HTTP headers: [...]
- Stripped: tokens, cookies, sensitive queries, personal bodies

## Analysis
- Claims backed by evidence: [...]
- Remaining unverified hypotheses: [...]
- Data limitations and confounding factors: [...]

## Proposed Actions
- Additional verification: [...]
- Owner/team per internal process: [...]
- Fix confirmation criteria: [...]

## Data Safety
- Authorized audience and evidence retention window: [...]
- Confirmed final attachments were inspected: [...]
```

When sending reports outside operations teams, consider redacting internal hostnames, IPs, request IDs, and system topology too. Any raw captures retained for legitimate reasons must sit in restricted storage with proper access controls and retention limits.

### 9.2. Filled Sample Report for the Lab

**Goal:** Determine why `GET /api/slow` has higher latency than `GET /api/items` even though both return `200`.

**Conditions:** Java lab running on `127.0.0.1:8087`, `curl` on the same host; no TLS, no proxy, no real credentials. Each call spawns a fresh `curl` process; `-L` disabled.

**Expected evidence from lab code:** `/api/slow` calls `Thread.sleep(300)` before sending the response; `/api/items` does not sleep. Client measurements should show `/api/slow` TTFB higher by roughly 300 ms, though **learners must record their own measured numbers in the table** rather than copying Section 8's placeholders.

**Assessment:** If measurements match under equivalent conditions, the hypothesis "delay introduced inside the handler" is supported by **lab code** and client data. Do not use this evidence to make claims about production servers, DNS, or TLS.

**Verification step:** Run 5–10 iterations per route, recording median/min/max and error counts under low machine load; try lowering `Thread.sleep(300)` in your own lab file and re-measuring. In real systems, also correlate server spans/metrics to separate network time from backend processing.

**Data safety:** Recorded only method, route, status, and timing; emitted no auth headers, cookies, or bodies.

## 10. Applied Exercises with Suggested Answers

### Exercise A — Is "Server Took 900 ms" Accurate?

`curl` prints `time_starttransfer = 0.900` s and `time_total = 0.910` s for an HTTPS request. Someone concludes "the server spent 900 ms processing."

**Suggested answer:** Insufficient evidence. `time_starttransfer` is cumulative from the start and can include DNS, connect, TLS, proxies, sending the request, network RTT, and server wait. Inspect the other milestones, whether connections/redirects occurred, and server-side metrics/spans.

### Exercise B — `curl` Gets Status 000

The tool prints `status=000`, stderr says "Failed to connect," and exit code is non-zero. Should this go into the HTTP 5xx bucket?

**Suggested answer:** No. No valid HTTP response arrived. Record `http_status=none`, `error_type=connect_error`, measure time until failure, and classify as a transport failure.

### Exercise C — Can We Attach "Copy as cURL"?

A command copied from DevTools contains `Authorization: Bearer ...` and `Cookie: session=...`, and the recipient is an internal teammate.

**Suggested answer:** Do not share as-is. Tokens/cookies grant account access, and commands persist in history and issue trackers. Replace values with placeholders; for reproduction, use dedicated test credentials with controlled scope and environment.

### Exercise D — Redirect-Following Command Measures Slower

`GET /api/redirect` without `-L` returns `307` very quickly; with `-L` it returns `200` with longer total time. Is concluding the target endpoint is slower justified?

**Suggested answer:** Not necessarily. The two runs include **different numbers of HTTP exchanges**. Record hop count and `time_redirect`, then measure the target endpoint directly under identical conditions.

### Exercise E — Cache and 304

Client sends `If-None-Match: "items-v1"`, receives `304`, and gets an empty body. Did the backend fail to serialize JSON?

**Suggested answer:** No. `304` intentionally omits a new body; valid caches reuse the prior copy. When debugging, check `ETag`, `Cache-Control`, `Vary`, and client cache state.

### Exercise F — 415 Error When Sending JSON

Client sends a JSON string with `Content-Type: text/plain` and receives `415`. Must we attach the full customer-data payload to prove the bug?

**Suggested answer:** Usually no. Method, route, `Content-Type`, status, safe error code, and a dummy schema/fixture suffice; `Accept` governs acceptable responses, not substituting for request `Content-Type`.

### Exercise G — Timing Logs in Java

Code captures `Instant.now()` before/after and logs both `HttpRequest.toString()` and `response.body()`. What are two risks?

**Suggested answer:** Using wall-clock time to compute durations can skew during clock adjustments/NTP sync; use `System.nanoTime()` for elapsed duration. Logging raw requests/bodies can leak URLs, credentials, cookies, or personal data. Log route templates, status, duration, error type, and allowlisted metadata instead.

### Exercise H — Summarizing 5 Request Numbers

Five successful runs take 20, 22, 25, 30, and 280 ms. One timed-out run is excluded from the report; the report states only "average ~75 ms so API is stable."

**Suggested answer:** The report hides both tail latency and errors. Report min/median/max (20/25/280 ms) across the five successes, list the failure/timeout rate separately, and avoid claiming stability from a small sample.

## 11. Pre-Submission Diagnostic Checklist

- [ ] Stated **method, route template, environment, UTC window, client/tool, iteration count**, and redirect/cache/timeout policies.
- [ ] Separated **HTTP statuses** from **transport errors**; did not turn `000` into a status code.
- [ ] Understood `curl` milestones are **cumulative seconds from start**, not confusing TTFB with server CPU time.
- [ ] Reported sample sizes and test conditions; did not claim p95 or root causes without sufficient evidence.
- [ ] Checked redirect count, caching, `Accept`/`Content-Type`, body size, and proxies when relevant.
- [ ] Replaced full URLs with route templates and checked paths, queries, `Location`, and nested URLs.
- [ ] Excluded `Authorization`, `Cookie`, `Set-Cookie`, API keys, passwords, OTPs, JWTs, and personal data from shared evidence.
- [ ] Inspected request/response bodies, HARs, screenshots, and "Copy as cURL," including `4xx`/`5xx` error logs.
- [ ] **Reopened the exact final artifact** to be shared to confirm redaction took effect.
- [ ] Separated **observations**, **hypotheses**, **limitations**, and **next verification steps** in the report.

**Practice conclusion:** An effective HTTP diagnostic session does not stop at "grabbing logs." It explains **how the request–response journey unfolded**, which milestone grew slow, what status/headers/body the server returned, whether redirects, caching, or content negotiation applied, and whether an HTTP error or transport failure occurred. When metrics are interpreted properly and secrets are stripped from evidence, the report becomes a reproducible artifact ready to guide the next engineering action.
