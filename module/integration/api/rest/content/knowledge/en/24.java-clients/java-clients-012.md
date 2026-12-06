# Retries, Redirects, and Keeping Credentials Safe

> **Module:** `INTEGRATION_API_REST` — **Java Clients** chapter. This lesson covers designing REST clients in Java 17+ and Spring following resources, URIs, and HTTP methods/statuses with explicit contracts. Focus: **bounded retries, controlled redirects, and preventing leaks of `Authorization`, cookies, or tokens**. The running scenario is a client calling an orders API and downloading reports from another service.

## 1. Three seemingly minor behaviors that can break business logic

Suppose an application calls:

~~~http
POST /v1/payments HTTP/1.1
Host: pay.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 811c1372-f881-4827-87ab-698bd3a45169
Content-Type: application/json
Accept: application/json

{"orderId":"ord_42","amount":"250000","currency":"VND"}
~~~

The server records the payment yet **the response is lost**. If the client automatically resends it as a fresh command, it can create a second charge. Conversely, if the client always gives up on timeout, the user does not know the real outcome.

When `GET /v1/invoices/inv_42/content` returns `302 Location: https://files.example-cdn.test/inv_42.pdf`, forwarding **`api.example.test`'s Bearer token** to the CDN can leak credentials. Unbounded redirects can also reach internal addresses.

These two scenarios highlight three principles:

1. **Retries must never alter the business outcome** of an operation.
2. **Redirects change the destination and may change method/body**; inspect status and policy before following.
3. **Credentials belong to a specific origin/audience/permission set**, not a header blindly copied across every hop.

**Objectives:** classify retries, use `Idempotency-Key`/`Retry-After`, block dangerous redirects, and test with Java `HttpClient`/Spring.

## 2. What does retry mean in an HTTP contract?

Timeouts can happen **before commit or after commit when the response is lost**; `IOException` does not tell the client the outcome for certain.

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant S as API server
    participant DB as Database
    C->>S: POST /payments (Idempotency-Key: K)
    S->>DB: Commit payment P
    DB-->>S: OK
    Note over S,C: Response 201 lost
    C->>S: POST /payments (same key K and body)
    S->>S: Look up completed result for K
    S-->>C: Return recorded result, do not create second P
~~~

### 2.1. Safe, idempotent, and replayable are not the same

| HTTP method | Core semantics | Retry guidance |
|---|---|---|
| `GET`, `HEAD` | Safe by HTTP definition, requests no state change | May retry on **transient** failures within limits |
| `PUT` | Idempotent when repeating the same target/representation | Usually retryable, though consider `If-Match`, secondary side effects, and body |
| `DELETE` | Idempotent in **intended effect** | Retries may receive `404` after first deletion; contract governs interpretation |
| `POST` | Not idempotent by default | Retry safely only if API supplies keys/dedup or explicit guarantees |
| `PATCH` | Not idempotent by default | Requires clear patch semantics, preconditions, or explicit deduplication |

**Idempotent does not mean identical responses:** DELETE can return `204` then `404`; PUT with `If-Match` can return `412` after the first commit. Identify the **business effect** to guard against duplication, not merely the number of HTTP transmissions.

### 2.2. `Idempotency-Key` must be enforced by the server

For non-idempotent writes like creating a payment, use a unique key per **single business intent** and keep the exact same key across every attempt of that operation. The server must store the key with its **scope** (tenant, principal/API client, route, or operation), request fingerprint, processing state, and outcome. When a key is reused with a **different** payload, return a deterministic error—typically `409 Conflict` per contract—without creating a new operation.

Simply sending an `Idempotency-Key` header does nothing if the server ignores it; publish TTL/replay/in-progress rules. **Never swap keys after a timeout for the same intent.**

### 2.3. Distinguishing request retry from outcome reconciliation

After a POST timeout, prefer one of two paths:

1. Retry with the **same key** when the server guarantees idempotency.
2. Query status via `GET /payments/{id}` or an operation monitor (`202 Accepted` + `Location`) if an ID/correlation exists.
3. If neither mechanism exists, mark the operation **indeterminate** and reconcile; never re-issue the payment as an independent command.

Exactly-once effects require server/DB mechanisms; client retries alone cannot guarantee it.

## 3. When to retry and when not to

| Outcome / exception | Retry? | Condition |
|---|---|---|
| `200/201/204` success | No | Validate contract and finish |
| `202 Accepted` | Do not immediately resend POST | Poll operation via `Location`/monitor |
| `408 Request Timeout` | Possible | Request can be replayed safely |
| `429 Too Many Requests` | Possible | Respect `Retry-After` and overall limits |
| `500` | Depends | Retry only if transient and operation is safe |
| `502/503/504` | Usually possible | Backoff, stay within deadline/quota |
| `401 Unauthorized` | Do not retry infinitely | May refresh token **once** if flow permits |
| `403 Forbidden` | No | Missing permissions rarely resolve on retry |
| `400/404/409/412/422` | Do not retry blindly | Fix request, state, or resolve conflict |
| Timeout/network reset/EOF | Possible, though outcome ambiguous | Replay only safe bodies/operations |
| TLS certificate, hostname, or auth policy errors | **No** | Fix config/trust; never disable TLS validation |

`404` can be transient in eventual-consistency workflows **if the contract explicitly states so**; `409` sometimes means an operation is still in progress. Never retry them by default outside the contract.

### 3.1. `Retry-After` and backoff

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

`Retry-After` can be a **non-negative integer of seconds** or an **HTTP-date**. It indicates the earliest time to retry, not an obligation to retry. Clients still need an overall deadline, attempt cap, and cancellation. When absent or malformed, apply **exponential backoff with jitter**:

~~~text
base = 200 ms, cap = 2 s
max backoff per step: 200 ms -> 400 ms -> 800 ms -> 1600 ms
full jitter: random in [0, max backoff]
max attempts: 4 (1 initial + 3 retries)
~~~

Jitter prevents clients from retrying in lockstep. With a valid `Retry-After`, **never retry earlier**; if waiting exceeds the deadline, abort.

### 3.2. Timeouts must be multi-layered

Set connect timeout, **per-attempt** timeout, **overall operation** deadline, and max attempts/redirects. Account for DNS, TLS, queuing, and body reads; reactive clients must wait non-blockingly—never use `Thread.sleep` on the event loop.

### 3.3. Bodies must be replayable

`BodyPublishers.ofString(...)`/`ofByteArray(...)` are normally replayable; a one-shot `InputStream`, modified file, or streaming multipart is **not** safely replayable. Each attempt needs a stable byte source; large files should use resumable uploads.

## 4. Redirects: inspect status codes before following `Location`

`Location` is a server-supplied URI and is **not implicitly as trustworthy as the original URI**. Clients must separate resource creation from redirection:

| Status | Redirect meaning | Note |
|---|---|---|
| `301 Moved Permanently` | URI moved permanently | Some clients switch POST to GET historically; do not rely on body replay |
| `302 Found` | Temporary redirect | Similarly, historical clients may switch POST to GET |
| `303 See Other` | Fetch another URI via **GET** (except HEAD) | Useful after POST to view results |
| `307 Temporary Redirect` | Temporary redirect, **preserves method and body** | Follow only if body can be replayed |
| `308 Permanent Redirect` | Permanent redirect, **preserves method and body** | Requires policy for storing/updating target |

`201 Location` points to a new resource; `202 Location` may point to a monitor. Neither **is a redirect**.

Example:

~~~http
HTTP/1.1 303 See Other
Location: /v1/payments/pay_42
Cache-Control: no-store
~~~

`303` indicates **GET /v1/payments/pay_42**, not re-POSTing the body; `307/308` preserve POST and require checking target and replayability.

### 4.1. Same-origin differs from same-site

**Origin** is effective scheme, host, and port; a CDN subdomain or plain HTTP on the same host is a **different origin**. Never forward `Authorization`, `Cookie`, `Proxy-Authorization`, or API keys by default.

Safety policies:

- Limit **redirect hops**, detect loops, and validate `Location`.
- **Disallow HTTPS → HTTP** downgrades when carrying sensitive data/tokens.
- For authenticated API calls, follow only **same-origin** when route and audience still match; cross-origin redirects must be explicitly permitted by contract.
- If a response points to a **signed download URL** on object storage, issue a **fresh request without the API bearer token**, sending only signed/allowed headers.
- Block redirects to internal, link-local, loopback, metadata service addresses, or targets outside the allowlist when URIs come from external input; check both DNS resolution and redirect hops.
- Never log full `Location` values containing query signatures, tokens, or personal data.

**Do not rely on library defaults to prove credentials won't be forwarded.** Define an explicit policy, verify it with a two-origin mock server test, and keep regression tests when upgrading libraries.

## 5. Java 17 `HttpClient`: explicitly controlling redirects

`java.net.http.HttpClient` supports `Redirect.NEVER/NORMAL/ALWAYS`. With Bearer tokens, this example **disables auto-follow** and allows GET only to the same HTTPS origin.

### 5.1. Validating the URI before each hop

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.*;

final class RedirectPolicy {
    private final URI trustedOrigin;

    RedirectPolicy(URI trustedOrigin) {
        this.trustedOrigin = trustedOrigin;
        verify(trustedOrigin);
    }

    URI nextGet(URI current, int status, String location) {
        if (!Set.of(301, 302, 303, 307, 308).contains(status)) {
            throw new IllegalArgumentException("Not a redirect");
        }
        if (location == null || location.isBlank()) {
            throw new IllegalArgumentException("Missing Location");
        }
        URI target = current.resolve(URI.create(location));
        verify(target);
        return target;
    }

    void verify(URI target) {
        // Authenticated API GETs only go to one configured HTTPS origin.
        if (!"https".equalsIgnoreCase(target.getScheme())
                || target.getHost() == null
                || target.getRawUserInfo() != null
                || target.getRawFragment() != null
                || !target.getHost()
                    .equalsIgnoreCase(trustedOrigin.getHost())
                || effectivePort(target) != effectivePort(trustedOrigin)) {
            throw new SecurityException(
                "Redirect outside trusted API origin");
        }
    }

    private static int effectivePort(URI uri) {
        return uri.getPort() < 0 ? 443 : uri.getPort();
    }
}
~~~

This policy blocks sending tokens to a different host, scheme, or port; relative URIs resolve against the current target. Multi-origin allowlists require **audience-matched tokens** per origin.

`trustedOrigin` must come from trusted config. Arbitrary URLs additionally require DNS/IP/redirect SSRF protection; host-string checks alone are insufficient. Add path allowlists when permissions bind to routes.

### 5.2. Bounded redirect GET without leaking Bearer

~~~java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.net.http.HttpResponse.BodyHandlers;

final class OrderApiClient {
    private static final int MAX_REDIRECTS = 3;
    private static final int MAX_SMALL_JSON_BYTES = 1024 * 1024;
    private final URI base = URI.create("https://api.example.test/");
    private final RedirectPolicy redirects = new RedirectPolicy(base);
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
    private final java.util.function.Supplier<String> accessToken;

    OrderApiClient(
            java.util.function.Supplier<String> accessToken) {
        this.accessToken = accessToken;
    }

    String getSmallJson(String path)
            throws IOException, InterruptedException {
        URI current = base.resolve(path);
        Set<URI> visited = new HashSet<>();

        for (int hop = 0; hop <= MAX_REDIRECTS; hop++) {
            redirects.verify(current);
            if (!visited.add(current)) {
                throw new IOException("Redirect loop");
            }

            HttpRequest request = HttpRequest.newBuilder(current)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Authorization",
                    "Bearer " + accessToken.get())
                .GET()
                .build();

            HttpResponse<InputStream> response =
                http.send(request, BodyHandlers.ofInputStream());
            try (InputStream body = response.body()) {
                int code = response.statusCode();
                if (Set.of(301, 302, 303, 307, 308)
                        .contains(code)) {
                    String location = response.headers()
                        .firstValue("Location")
                        .orElseThrow(() ->
                            new IOException("Redirect without Location"));
                    current = redirects.nextGet(
                        current, code, location);
                    continue;
                }
                if (code < 200 || code >= 300) {
                    throw new IOException(
                        "API returned HTTP " + code);
                }
                byte[] bytes = body.readNBytes(
                    MAX_SMALL_JSON_BYTES + 1);
                if (bytes.length > MAX_SMALL_JSON_BYTES) {
                    throw new IOException("Response too large");
                }
                return new String(bytes, StandardCharsets.UTF_8);
            }
        }
        throw new IOException("Too many redirects");
    }
}
~~~

Each hop is verified before attaching Bearer; hops are capped at 3 with loop detection. This reads only **small JSON ≤1 MiB**. Production code needs `Content-Type` checks, an overall deadline, and read-idle cancellation; request timeout alone does not cover all `InputStream` read bounds.

For POST/PUT/PATCH, define explicit policies for 303/307/308, replayable body sources, and 301/302; never follow an HTML login redirect when expecting JSON.

### 5.3. Signed URLs are a separate request

After validating that a signed URI satisfies HTTPS/allowlist/TTL rules, build a **new GET request without the API Authorization Bearer header**, e.g., `HttpRequest.newBuilder(signedUri).GET().build()`. A signed URL is a **bearer capability**—never log query signatures or disable TLS/hostname verification.

## 6. Java: retries with deadline, backoff, and `Retry-After`

This example uses a **synchronous** client suitable for Java services running on regular threads. Retries apply only to **idempotent GETs** and selected transient failures; never call `Thread.sleep` on a WebFlux event loop. For brevity, the code expects a `URI` already checked by `RedirectPolicy.verify` and **does not auto-follow 3xx**.

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.concurrent.ThreadLocalRandom;

final class GetRetryPolicy {
    private static final int MAX_ATTEMPTS = 4;
    private static final long MAX_BACKOFF_MS = 2000;
    private final HttpClient client;
    private final java.util.function.Supplier<String> token;

    GetRetryPolicy(HttpClient client,
            java.util.function.Supplier<String> token) {
        if (client.followRedirects() != HttpClient.Redirect.NEVER) {
            throw new IllegalArgumentException(
                "Retry client must not auto-follow redirects");
        }
        this.client = client;
        this.token = token;
    }

    HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {
        long deadline = System.nanoTime()
            + Duration.ofSeconds(20).toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            HttpRequest req = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(6))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + token.get())
                .GET().build();

            try {
                // Illustrative for small JSON responses only; see section 5
                // to cap bytes and close InputStream for larger payloads.
                HttpResponse<String> res = client.send(
                    req, HttpResponse.BodyHandlers.ofString());
                if (attempt == MAX_ATTEMPTS
                        || !retryableStatus(res.statusCode())) {
                    return res;
                }
                pause(delay(res.headers(), attempt), deadline);
            } catch (HttpTimeoutException | ConnectException ex) {
                if (attempt == MAX_ATTEMPTS) throw ex;
                pause(backoff(attempt), deadline);
            }
        }
        throw new IOException("Retry attempts exhausted");
    }

    private static boolean retryableStatus(int code) {
        return code == 408 || code == 429
            || code == 502 || code == 503 || code == 504;
    }

    private static Duration delay(
            HttpHeaders headers, int attempt) {
        var header = headers.firstValue("Retry-After");
        if (header.isPresent()) {
            String v = header.get().trim();
            try {
                long seconds = Long.parseLong(v);
                if (seconds >= 0) return Duration.ofSeconds(
                    Math.min(seconds, 86400));
            } catch (NumberFormatException ignored) {
                try {
                    Instant when = ZonedDateTime.parse(
                        v, DateTimeFormatter.RFC_1123_DATE_TIME)
                        .toInstant();
                    Duration d = Duration.between(
                        Instant.now(), when);
                    return d.isNegative() ? Duration.ZERO : d;
                } catch (DateTimeParseException invalidDate) {
                    // Malformed header: fall back to jitter.
                }
            }
        }
        return backoff(attempt);
    }

    private static Duration backoff(int attempt) {
        long cap = Math.min(MAX_BACKOFF_MS,
            200L * (1L << (attempt - 1)));
        return Duration.ofMillis(
            ThreadLocalRandom.current().nextLong(cap + 1));
    }

    private static void pause(
            Duration delay, long deadlineNanos)
            throws IOException, InterruptedException {
        if (delay.isNegative()
                || delay.toNanos()
                    >= deadlineNanos - System.nanoTime()) {
            throw new IOException("Retry deadline exceeded");
        }
        Thread.sleep(delay.toMillis());
    }
}
~~~

**Do not copy this snippet verbatim into production:** validate `uri` against an allowlist/trusted origin **before** calling; bound response size (`BodyHandlers.ofInputStream()` + counted read); include body reading inside the total deadline; and classify network failures. Here only `HttpTimeoutException`/`ConnectException` are caught, never retrying arbitrary `IOException` (especially TLS/certificate errors). When `Retry-After` exceeds the deadline, abort; clamping the parsed value at one day above merely ensures **not retrying sooner inside the 20-second deadline**, rather than lowering the server's requested wait time.

## 7. Spring integration: policies belong at the HTTP-client boundary

Spring Framework 6.1+ provides synchronous `RestClient` and reactive `WebClient`; both still need explicit retry/redirect/credential policies.

### 7.1. `RestClient` with Java HttpClient disabling auto-redirects

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdk = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

RestClient rest = RestClient.builder()
    .requestFactory(new JdkClientHttpRequestFactory(jdk))
    .baseUrl("https://api.example.test")
    .build();

// Use URIs and tokens from trusted configuration/providers.
// Handle 3xx manually per redirect policy; never register an
// interceptor attaching tokens to arbitrary URIs.
~~~

`RestClient.retrieve()` throws exceptions on 4xx/5xx by default; use `exchange(...)` when inspecting status, `Retry-After`, or `Location`. Spring Retry/Resilience4j predicates must check method, idempotency, and deadline; never retry every `RestClientException`.

### 7.2. `WebClient`: retrying without blocking the event loop

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

reactor.netty.http.client.HttpClient netty =
    reactor.netty.http.client.HttpClient.create()
        .followRedirect(false);
WebClient web = WebClient.builder()
    .baseUrl("https://api.example.test")
    .clientConnector(new ReactorClientHttpConnector(netty))
    // Attach tokens only for allowlisted URIs/origins.
    .build();

Mono<OrderView> result = web.get()
    .uri("/v1/orders/{id}", "ord_42")
    .accept(org.springframework.http.MediaType.APPLICATION_JSON)
    .retrieve()
    .bodyToMono(OrderView.class)
    .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(2))
        .filter(MyClientErrors::isRetryableRead)
        .jitter(0.5));
~~~

`MyClientErrors.isRetryableRead` is an application predicate matching only transient network errors or 408/429/502/503/504—never 401/403. The skeleton requires `Mono`/`OrderView` and token-scoping config. `Retry.backoff` does not handle `Retry-After` automatically; never use `Thread.sleep`/`block()` on the event loop, and never retry non-replayable streaming POSTs.

## 8. Credentials, cookies, and refresh tokens: stay within scope

| Information | Scope to control | What not to do |
|---|---|---|
| `Authorization: Bearer ...` | Audience, HTTPS origin, API scope, expiration | Copy to CDN/partners on 302 |
| `Cookie` | Domain/path, Secure, SameSite, and session policy | Forward Cookie headers across arbitrary redirects |
| `Proxy-Authorization` | Configured target proxy | Send as an origin-server header to another host |
| API key / custom auth header | Specific service/tenant | Place in URI query or log raw header |
| Signed URL | Single object/method/TTL set by signer | Treat as public URL or log signature |
| Refresh token | Auth service channel and protected storage | Send to resource servers or put in URLs |

On `401` with a valid OAuth2 refresh flow, **refresh at most once**, preserving audience; use single-flight/token caching to prevent a "refresh storm". If refresh fails, stop—never retry `401` indefinitely.

Always verify TLS/hostnames; never use `trust-all`. Separate proxy auth from API Bearer; log using route templates and redact `Authorization`/`Cookie`/`Set-Cookie` and signed URLs.

## 9. Retrying is also infrastructure protection

Mass retries can amplify outages; enforce:

- Deadline/attempt/redirect limits and a **retry budget**; backoff+jitter, `Retry-After`, and concurrency caps.
- Circuit breakers/bulkheads, cancellation propagation, and never masking capacity failures with retries.
- Metrics for attempts, status classes, delays, blocked redirects, and latency; never log credentials.

## 10. OpenAPI and server contracts for safe client retries

A client cannot guess whether a POST is safe to retry. The API contract must specify **`Idempotency-Key`**, scope/dedup TTL, error codes, `Retry-After`, and status resources for background processing.

~~~yaml
openapi: 3.1.0
info: {title: Payment API, version: 1.0.0}
paths:
  /v1/payments:
    post:
      security: [{bearerAuth: []}]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
          description: Same payment intent uses the same key and body.
      requestBody:
        required: true
        content:
          application/json:
            schema: {type: object}
      responses:
        '201':
          description: Payment created; replay with same key does not duplicate
          headers:
            Location: {schema: {type: string, format: uri-reference}}
        '202':
          description: Processing; poll operation
        '409':
          description: Same key with different payload / conflict
        '429':
          description: Rate limit exceeded
          headers:
            Retry-After: {schema: {type: string}}
        '503':
          description: Dependency temporarily unavailable
          headers:
            Retry-After: {schema: {type: string}}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
~~~

`Retry-After` may be seconds or an HTTP-date, so `type: string` is a simplified description; documentation must explain parsing and bounds. Clarify how clients should poll or retry when the same key is **`IN_PROGRESS`**. Never assume `Location` on **201/202** is a redirect.

## 11. Testing retries, redirects, and credentials at the HTTP boundary

Unit tests for `RedirectPolicy` are easy to write, yet proving tokens never leak requires **two mock HTTP servers/origins** and inspecting actual request headers:

~~~java
// JUnit 5, using RedirectPolicy from section 5.
@Test
void rejectsCrossOriginAndHttpsDowngrade() {
    URI origin = URI.create("https://api.example.test/");
    RedirectPolicy p = new RedirectPolicy(origin);
    assertThrows(SecurityException.class, () -> p.nextGet(
        origin, 302, "https://evil.example/collect"));
    assertThrows(SecurityException.class, () -> p.nextGet(
        origin, 307, "http://api.example.test/orders"));
    assertEquals(URI.create("https://api.example.test/v1/orders/42"),
        p.nextGet(origin, 303, "/v1/orders/42"));
}
~~~

Client test matrix:

| Case | Expectation |
|---|---|
| GET returns `503` twice, then `200` | Exactly three attempts, backoff, and final body |
| `429 Retry-After: 3`, 1 second left on deadline | Does not retry early, reports budget exceeded |
| `Retry-After` is HTTP-date or invalid syntax | Parses cleanly or falls back to controlled jitter |
| Payment POST commits yet response lost | Retries **same key/body** or reconciles; one logical payment |
| POST without idempotency times out | Does not auto-replay |
| `301/302` after POST | Safe write client does not silently switch methods |
| `303` after POST | GETs new resource per policy, does not re-POST body |
| `307/308` with non-replayable body | Refuses follow or requires replayable source |
| `302` to CDN/host outside allowlist | Does not forward Bearer/cookie/API key |
| Redirect loop or hop limit exceeded | Terminates cleanly without looping |
| HTTPS → HTTP or localhost/link-local | Blocked per threat model |
| `401` then refresh succeeds | At most one refresh, matching audience |
| `403` or TLS certificate error | Does not retry / never skips TLS verification |
| Oversized JSON response or wrong Content-Type | Refuses parse safely; no unbounded buffering |

With WireMock/MockWebServer, configure server A to return `302 Location: <origin-B>` and have server B record headers. Verify **zero requests hit B** under a same-origin-only policy; for permitted signed URL flows, verify B **receives neither `Authorization` nor `Cookie` from A**. Inject test clocks/sleepers into retry policies to test timing without real waits; avoid brittle exact-millisecond assertions on random jitter.

## 12. Exercise: payments and invoice downloads from Java

**Context:** A Java/Spring service calls `POST /v1/payments`, receiving `201 Location` or `202`. Later, GET invoice may return `303` to a result resource or redirect to a signed object-storage URL. The API gateway occasionally returns 429/503; the client runs across multiple instances using OAuth2 Bearer tokens.

Design:

1. Retry policies by method/status: GET, PUT with `If-Match`, payment POST, and timeout with unknown outcome.
2. How to generate/persist `Idempotency-Key` across restarts and retries; how the server stores fingerprint, TTL, and outcome.
3. Backoff algorithm with jitter, seconds/HTTP-date `Retry-After`, overall deadline, and max attempts.
4. Java `HttpClient` with `Redirect.NEVER`, verifying origin/scheme/port, handling 303 vs. 307/308 and loops.
5. How to download signed PDFs on another host **without sending the API Bearer token**, and without logging query signatures.
6. How to refresh access tokens after 401 without a refresh storm; handling 403 and TLS errors.
7. At least ten HTTP tests covering commit-before-timeout, 429, 503, cross-origin credential leaks, malformed Location, SSRF, redirect loops, and non-replayable bodies.

**Hints:** Payment POST requires **server-side idempotency**, not just client retries; `202` polls the monitor. Redirect 303 means GET, while 307/308 preserve body/method. Emit Bearer only to the right origin/audience; signed URLs are separate capabilities. Evaluate the client by **business effects, request headers sent to each origin, and total duration**, not solely the final returned status.

## 13. Key takeaways

Retries are safe only when **operations are replayable**, bounded by attempts/deadlines, and guided by error classification. For mutating POSTs, use server-enforced `Idempotency-Key` or reconcile outcomes—never equate timeouts with rollbacks.

Redirects change more than the URL: `303` switches to GET, `307/308` preserve method/body, and **every new hop is a security decision**. In Java `HttpClient` or Spring, enforce explicit redirect/token policies, protect TLS, bound resources, and test across two origins so credentials are never leaked accidentally.

**A successful request transmission** does not always guarantee the server returned schema-valid data. After 2xx, verify `Content-Type`, parse/validate DTOs and domain invariants; never retry blindly when JSON has mistyped fields. On 401, refresh the token **once** outside the retry loop and replay safely; on 403, never refresh in a loop.
