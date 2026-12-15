# Building Test Servers, Local Webhooks, and Internal Tools with Lightweight HTTP Server (Java 17+)

## 1. Objectives and Scope

Not every Java HTTP server needs a full web framework. A small Java program sometimes only needs to:
- Start an **HTTP test server** on `127.0.0.1` to mock a dependent service or test a client.
- Receive a signed **local webhook** from a test process/application and verify security rules.
- Expose a few **internal tools** such as health checks, bounded echo, or text transforms without letting users execute OS commands.
- Run **self-contained integration tests** with an ephemeral port, fast responses, and automatic server/executor cleanup afterward.

Java 17+ includes the **`jdk.httpserver` module**, containing `com.sun.net.httpserver.HttpServer`, `HttpHandler`, `HttpExchange`, and `Headers`. This API remains supported on modern JDKs. It fits **test fixtures, local debugging, utility endpoints, and small internal services** when requirements are controlled. Use `java.net.http.HttpClient` (`java.net.http` module) to write the HTTP test client with no extra libraries.

**Security scope:** the target here is **localhost/lab**. This example does not turn it into an Internet-facing webhook gateway. A real webhook receiving callbacks from third parties needs HTTPS endpoints, TLS, authentication/signature verification matching **the provider's exact specification**, centralized secret management, durable idempotency, queues/workers, and production operations. Never expose internal tools to the Internet simply by changing `127.0.0.1` to `0.0.0.0`.

After this lesson, you will be able to:
1. Start and stop a lightweight `HttpServer` on an ephemeral port without conflicts.
2. Write handlers for health, echo, and text tools using proper methods, paths, statuses, headers, and bodies.
3. Receive loopback webhooks, verify HMAC-SHA256 over **raw request bytes**, sign timestamp + event ID, and enforce basic replay protection.
4. Bound request bodies and validate `Content-Type`, methods, tokens, and header values.
5. Use `HttpClient` to test valid and forged cases right inside a single `main`.
6. Distinguish the demo model from production requirements: durable replay caches, idempotency, secret rotation, TLS, timeouts, monitoring, and access control.

## 2. Three Application Patterns and Trust Boundaries

| Use case | Purpose | Caller | Minimum Requirements |
| --- | --- | --- | --- |
| **Test server/fixture** | Mock a real service; test HTTP status/body/errors. | Unit/integration tests on the same machine. | Loopback, port 0, deterministic responses, cleanup, input limits. |
| **Local webhook receiver** | Receive HTTP callbacks from a simulated sender. | Test client/process on the machine. | POST-only, raw body, HMAC signature, timestamp, event ID, replay check. |
| **Internal tool HTTP endpoint** | Provide health/echo/formatting for developer automation. | Authorized users/processes. | Loopback bind, token/OS permissions, method/path allowlist, size quota. |

Although all use `HttpServer`, **trust models differ**:
- `/health` should be **read-only**, returning minimal information and no secrets.
- `/echo` or `/tools/upper` accepts input; it must bound size, reject requests lacking a token, and avoid arbitrary code execution or file-path access.
- `/webhook` accepts requests from a sender identified by signature; **do not trust every POST just because it comes from localhost**.
- If a test server is exposed via a **public tunnel**, the request origin is the Internet even though the process binds localhost.

**Pre-verification data is untrusted**, even when a request has `Content-Type: application/json` or an `X-Webhook-Signature` header. Verify the signature over actual bytes, check freshness, and only then run business processing.

### 2.1. What the Lightweight HTTP Server Provides vs. Leaves to You

`HttpServer` provides the server socket, contexts, exchanges, and executor; it **does not make endpoints secure automatically**. Applications must implement:
- Exact routing (contexts use longest prefix matching).
- Method/`Content-Type` validation and accurate HTTP statuses.
- Authentication, authorization, and CSRF/Origin policies in browser contexts.
- Byte caps, connection caps, timeouts, concurrency, and queue bounds.
- Idempotency when webhook senders retry.
- Secret storage/rotation, redacted logging, auditing, and metrics.
- HTTPS/TLS/reverse proxy whenever not confined to localhost.
- Graceful shutdown and error handling after HTTP responses begin sending.

A minimal server is often **simpler** than Spring Boot/Quarkus for a test program with a handful of routes, but not **inherently better** in features, compliance, or security as an application grows.

## 3. Architecture of a 4-Endpoint Lab Application

```text
           Local test client (HttpClient Java 17)
                        |
                 127.0.0.1:port-0
                        |
                     HttpServer
                        |
    +-------------------+-------------------+
    |                   |                   |
 GET /health       POST /echo        POST /tools/upper
    |                   |                   |
 status 200          local token          local token
 body "ok"           size 2 KiB           size 2 KiB
                     echo text            uppercase text
                        |
                  POST /webhook
                        |
          method + Content-Type + size cap
                        |
          timestamp + ID + signature format
                        |
            HMAC-SHA256 over raw bytes
                        |
               freshness +/- 5 mins
                        |
             unseen event ID check
                        |
             accepted counter (demo)
                        |
                 202 Accepted
```

The `/webhook` path does not actually update orders or send emails: it merely increments an `AtomicInteger` to prove **an event was accepted once in the test**. Therefore, never treat `acceptedEvents=1` output as proof of transactional durability or production idempotency.

The server listens on `127.0.0.1` and **port 0**, meaning the OS picks a free port. After `server.start()`, call `server.getAddress().getPort()` to retrieve the actual port and build client URLs. Never hardcode ports 8080/3000 in integration tests when avoidable, as parallel test runs easily collide.

## 4. Initializing HttpServer and Registering Routes

Core classes:
- `HttpServer`: creates server, configures executor, `createContext`, `start`, `stop`.
- `HttpHandler`: callback `handle(HttpExchange)`.
- `HttpExchange`: request URI/method/headers/body, response headers/body, and status.
- `Headers`: case-insensitive map of header names.
- `HttpClient`, `HttpRequest`, `HttpResponse`: JDK integration test client.

Short declaration example (not standalone):

```java
HttpServer server = HttpServer.create(
        new InetSocketAddress("127.0.0.1", 0), 0);

ExecutorService pool = Executors.newFixedThreadPool(4);
server.setExecutor(pool);
server.createContext("/health", this::health);
server.start();

int chosenPort = server.getAddress().getPort();
// Test client will call http://127.0.0.1:chosenPort/health

// Upon completion (in real program's finally block):
server.stop(0);
pool.shutdownNow();
```

**Snippet:** here `this::health` requires an instance having a `health(HttpExchange)` method, plus imports. Complete runnable code is in section 10.

**Choosing `127.0.0.1` over `0.0.0.0`:** loopback reduces accidental exposure to other machines, yet **is not an authentication layer**. Other processes on the same host can still connect. If only one user/process should access it, combine OS permissions, tokens, firewall/network namespaces, or appropriate local IPC.

**Port 0** prevents test port conflicts without guaranteeing deterministic execution order by itself. To keep results stable, assert HTTP response values rather than asserting the ephemeral port number.

### 4.1. Context Paths Are Prefixes, Not Exact Routes

`createContext("/webhook", handler)` can send `/webhook-extra` to the same handler due to **longest matching prefix**. Inside the handler, check:

```java
if (!"/webhook".equals(exchange.getRequestURI().getPath())) {
    send(exchange, 404, "not found");
    return;
}
```

This is a snippet; `send` is defined in the full code. Validate path and HTTP method independently; never assume `HttpServer` performs exact matching or templated routing like `/items/{id}`.

If the application authorizes by URL, handle percent-encoding, path normalization, and proxy/gateway semantics consistently. Checking `getPath()` alone works for a **simple route demo**, not as a replacement for a hardened routing/authz layer with many sensitive routes.

### 4.2. HTTP Server and Client Live in Different Modules

| Module | Package | Purpose |
| --- | --- | --- |
| `jdk.httpserver` | `com.sun.net.httpserver` | `HttpServer`, `HttpHandler`, `HttpExchange`, `Headers`. |
| `java.net.http` | `java.net.http` | `HttpClient`, `HttpRequest`, `HttpResponse`. |
| `java.base` | `java.io`, `java.nio.charset`, `java.security`... | Streams, encoding, crypto helpers, time, collections. |
| `java.base` | `javax.crypto` | `Mac`, `SecretKeySpec` for HMAC-SHA256. |

In a JPMS project with `module-info.java`, declare:

```java
module demo.localwebhook {
    requires jdk.httpserver;
    requires java.net.http;
}
```

**This is a `module-info.java` snippet**, not something added to the classpath demo file. The program in section 10 compiles with `javac --release 17` on the classpath without `module-info.java`.

## 5. Handler Rule: Request → Validate → Response

### 5.1. Proper Response Order

A clean lightweight HTTP handler runs in order:
1. Verify URI and method.
2. Verify authentication/token/signature when applicable.
3. Read the request body **within budget** and validate `Content-Type`.
4. Process data.
5. Prepare status, response headers, and body bytes.
6. `exchange.sendResponseHeaders(status, bytes.length)`.
7. `exchange.getResponseBody()` and write exact N bytes.
8. Close the response output stream and exchange.

```java
byte[] body = "ok".getBytes(StandardCharsets.UTF_8);
Headers headers = exchange.getResponseHeaders();
headers.set("Content-Type", "text/plain; charset=utf-8");
headers.set("Cache-Control", "no-store");

exchange.sendResponseHeaders(200, body.length);
try (OutputStream out = exchange.getResponseBody()) {
    out.write(body);
}
```

**Snippet:** `exchange` comes from `HttpHandler`; requires imports. The example always uses non-empty bodies in `send`. For `204`/`HEAD` or no-body responses, pass `sendResponseHeaders(status, -1)`; passing `responseLength=0` selects HTTP/1.1 chunked transfer, **not `Content-Length: 0`**.

Never change status after `sendResponseHeaders`, never add headers post-commit expecting the client to see them, and never write more or fewer bytes than declared in `bytes.length`. If streaming fails mid-way, you cannot send a fresh 500 response to replace an already-committed 200.

### 5.2. Request and Response Lifecycle Management

`HttpExchange` implements `AutoCloseable` on Java 17, so `try (exchange)` is valid. Close the response `OutputStream` after writing, then close the exchange in the handler scope. Closing an exchange without reading the full request body can prevent underlying TCP connection reuse depending on implementation and drain limits.

Never call `InputStream.readAllBytes()` on unbounded client bodies. The example uses `readNBytes(MAX_BODY + 1)`, reading one extra byte as a signal for **413 Content Too Large**. `readNBytes` reads at most N bytes; if it returns `MAX_BODY + 1` bytes, reject. Anything larger is never fully materialized, though early closing may affect connection reuse—an acceptable trade-off supported at reverse proxies.

### 5.3. Content-Type, Text Encoding, and Response Headers

- `Content-Type: text/plain; charset=utf-8` for echo/tool responses; `application/json` for demo webhook input.
- Check the **actual media type** before `;` (e.g., `application/json; charset=utf-8` is still JSON); do not use `startsWith("application/json")` because it accidentally accepts `application/json-malicious`.
- HTTP header names are case-insensitive, while values follow specific formats; `Headers.get(name)` returns a list, and the demo accepts **only a single value** for security-critical headers.
- `Cache-Control: no-store` reduces risk of clients/proxies caching sensitive responses.
- `X-Content-Type-Options: nosniff` prevents browsers from MIME sniffing.
- UTF-8 response bodies must use `byte[].length`, never `String.length()`, for `Content-Length`.

**Do not assume valid JSON from `Content-Type`:** a payload labeled `application/json` may still not be valid JSON. The demo only verifies the signature and increments an event counter without parsing JSON or running business logic; production must parse JSON with a modern library and validate schemas and event types after verification.

## 6. Local Webhook: Verifying HMAC-SHA256 Over Raw Bytes

### 6.1. A Webhook Is an HTTP POST with Side Effects

A sender detecting an event (order created, payment completed, deployment finished...) sends an HTTP request to a callback URL. The receiver cannot know whether the request came from the real sender or an attacker without checking authenticity. **Never rely on `User-Agent`, `X-Event-Name`, localhost, or JSON fields like `"event":"paid"` as authentication proof.**

In an HMAC protocol, sender and receiver share a secret. The sender signs **a byte sequence defined by the protocol**; the receiver recomputes and compares. A valid HMAC proves the sender possesses the secret, though it **does not automatically authorize** arbitrary business state changes; validation and authorization still apply.

### 6.2. Signature Rules in the Learning Program

This lesson defines a minimal lab protocol:

```text
X-Webhook-Timestamp: <Unix seconds>
X-Webhook-Id:        <ASCII identifier>
X-Webhook-Signature: sha256=<64 lowercase hex characters>

signedBytes =
    UTF8(timestamp + "\n" + eventId + "\n")
    || rawRequestBodyBytes

digestBytes = HMAC-SHA256(secretKey, signedBytes)
signature   = "sha256=" + lowercaseHex(digestBytes)
```

**This format is solely for this lesson, NOT Stripe, GitHub, or Standard Webhooks signatures.** Real providers specify distinct headers, canonical strings, timestamp/secret rotation, and signature prefixes. Always follow the **sender's official SDK/documentation**, never applying this lab format directly to a public webhook.

In Java 17:

```java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(keyBytes, "HmacSHA256"));
mac.update(
    (timestamp + "\n" + eventId + "\n")
        .getBytes(StandardCharsets.UTF_8));
byte[] expectedHmac = mac.doFinal(rawBodyBytes);
```

This is a **snippet**: `keyBytes` is the secret key from a secret manager or test source, and `rawBodyBytes` is the exact HTTP bytes read—not parsed JSON re-serialized. Never share a mutable `Mac` instance across threads; instantiate a fresh one per request.

### 6.3. Why Sign the Raw Body Before Parsing JSON?

Two JSON strings can represent the same object with different bytes:

```json
{"event":"paid","amount":19.75}
```

```json
{ "amount": 19.75, "event": "paid" }
```

If the sender signs the **raw body**, parsing JSON and re-serializing it can change whitespace, property ordering, Unicode escaping, or number formatting—producing a different signature. Always verify over the raw request bytes **exactly as signed by the sender**. Once the signature passes, parse/validate JSON, check event type, tenant, resource IDs, and authorization.

**Preserve exact bytes including trailing newlines.** Do not `trim()` the body, normalize CRLF, alter charset, or convert to a Java `String` before verifying if the provider signed the raw bytes.

### 6.4. Comparing Signatures to Reduce Timing-Leak Risk

**Never use** `expectedHex.equals(receivedHex)` for MAC comparisons in a security-sensitive system. In Java, after validating signature format, decode hex to bytes and use:

```java
byte[] suppliedHmac = HexFormat.of()
        .parseHex(signature.substring("sha256=".length()));

boolean valid = MessageDigest.isEqual(expectedHmac, suppliedHmac);
```

**Snippet:** requires declared `signature` and `expectedHmac`. `MessageDigest.isEqual` compares secrets appropriately; still validate input size/format upfront, bound header lengths, and never log raw signatures or secrets.

**HMAC key:** the demo generates `32` random bytes via `SecureRandom` per run, held in RAM only. Production requires keys provisioned via KMS/secret vault, scoped per integration, with access control, rotation, and support for multiple active keys during rotation windows per provider specs.

## 7. Freshness, Replay, and Idempotency

### 7.1. Signed Timestamp to Limit Replay

A valid signature on a body does not stop an attacker who intercepts the request from replaying it verbatim later. The demo also signs the timestamp and event ID, accepting timestamps within **±300 seconds** of `Instant.now().getEpochSecond()`. If system clocks drift, valid webhooks can receive 401; production needs NTP/clock monitoring and tolerance aligned with provider docs.

**The timestamp must be inside the authenticated material.** If you read `X-Webhook-Timestamp` without covering it in the HMAC, an attacker can rewrite an old request's timestamp to pass the freshness check.

### 7.2. Event ID and Replay Cache

Even within a 5-minute window, the same signed request can be replayed repeatedly. The demo:
1. Verifies timestamp and HMAC.
2. Evicts event IDs older than **600 seconds** since receipt.
3. Enforces an illustrative cache budget `MAX_IDS=1000`.
4. Calls `ConcurrentHashMap.putIfAbsent(eventId, now)` to accept an event ID only once in-process.
5. Returns **409 Duplicate** in the test suite if already seen so assertions are clear.

**Why retain for at least 2× tolerance?** A timestamp can be 300 seconds in the past or **300 seconds in the future**. If the receiver accepts future timestamps and retains event IDs for only 300 seconds, the same signature would still fall inside the valid time window after eviction. Using 600 seconds covers that span in this simple model.

**Limitations:** an in-memory cache is not shared across server instances, disappears on restart, checking `size()` is not a strict atomic quota under high concurrency, and IDs can be reused once TTL expires. This is an **exercise**, not production idempotency storage.

### 7.3. Duplicate Responses and Retry Policy

This lesson returns `409` so `webhookReplayStatus=409` is unambiguous. With **real webhooks**, many senders retry on any non-2xx status; returning 409 for an already-processed event can trigger endless retries. Production designs typically:
- Accept verified events.
- Use a **unique key / transaction / atomic insert** into a durable database or queue.
- If the ID was already processed or durably accepted, return an **idempotent 2xx** (per provider contract) without repeating side effects.
- Retain event IDs across the provider's entire retry horizon, not just 10 minutes.
- Handle out-of-order deliveries and backoff retries, without assuming exactly-once network delivery.

**Never increment balances, send emails, or grant permissions before verifying and durably persisting the idempotency key.** `accepted.incrementAndGet()` in the demo just bumps a test counter; it does not replace transactions or durable queues.

### 7.4. Subtle Details: Headers and Secret Rotation

- If a sender sends multiple signatures during secret rotation, production protocols may accept **any signature matching an active key**; the demo allows **only one signature header** for simplicity. Do not copy that restriction to providers supporting multi-signature headers.
- Ensure signed material has **unambiguous delimiters** (the demo uses newlines and restricts ID/timestamp to ASCII digits/identifiers) so concatenation cannot be spoofed.
- Do not expose detailed 401 failure reasons to public clients; log sanitized failure categories server-side without secrets.
- Never use an unauthenticated event ID for deduplication or trust decisions. Update the cache **only after HMAC and freshness pass**.
- If a secret leaks, revoke/rotate immediately and audit potentially forged past events.

## 8. Internal Tools: Token Authentication and Operation Limits

HTTP internal tools are handy for developer automation, yet easily become a **remote-code-execution service** if a handler feeds request parameters straight into `ProcessBuilder` or a shell.

**Expose only well-defined, safe operations.** For example:
- `GET /health` → `ok` (read-only).
- `POST /echo` → echoes text after checking token and size.
- `POST /tools/upper` → uppercases text using `Locale.ROOT`.
- No endpoints running shell commands, reading arbitrary files, deleting directories, fetching arbitrary URLs, or mutating production DBs.

Tool POST endpoints require header `X-Local-Token` carrying a hex-encoded 16-byte random token. The server verifies it using `MessageDigest.isEqual` on **two byte arrays in the same ASCII hex format**. Never compare raw token bytes against ASCII hex text: their lengths and bytes differ; tests caught this pitfall and the final code uses matching representations.

**Never pass tokens in query strings** because they leak into logs and history. The demo generates a random token in-process and passes it via `HttpClient` without printing it to stdout. Real tools require OS user isolation, secret storage, TLS when not purely loopback, expiry/rotation, and auditing. Local services can still be reached by untrusted processes on the same machine: loopback is not authentication.

### 8.1. Do Not Rely on CORS as Authentication

A malicious webpage can attempt requests from a browser to `localhost` or target a local service via DNS rebinding/CSRF in certain contexts. **CORS is a browser mechanism restricting cross-origin response reads, not an API authentication layer.** Never add `Access-Control-Allow-Origin: *` to endpoints with side effects or secrets, and never rely on omitting CORS to block all POST requests.

In production:
- Validate tokens, Origin, and CSRF per threat model.
- For local-only tools, enforce unguessable tokens and exact method/path allowlists.
- Never embed secrets in public HTML/JS.
- Enforce limits and read timeouts, especially when browsers/GUIs interact with the service.

### 8.2. Mind Unicode When Transforming Text

`String.toUpperCase(Locale.ROOT)` is the modern API, though uppercasing is **not a 1:1 code-point mapping** across all languages. Some characters expand or alter representation. The demo confirms `"Hà Nội 🌏"` becomes `"HÀ NỘI 🌏"`. Real tools should not treat uppercasing as a security mechanism for normalizing user identifiers, Unicode forms, or locale-dependent usernames unless the schema defines strict rules.

## 9. Designing a Self-Contained Integration Test

A solid test server should:
1. **Use port 0 and `127.0.0.1`**, avoiding admin privileges or manual port configuration.
2. Register all contexts before `start()`.
3. Configure a bounded executor instead of unbounded threads.
4. Use standard `HttpClient` with connect and request timeouts.
5. Send real requests over TCP loopback rather than just calling handlers with mock objects.
6. Assert **status codes**, response bodies, relevant headers, and side effects.
7. Test both happy paths **and** failure paths (403, 401, 409, 413, 415, 405).
8. Shut down server and executor in `finally` so tests never hang.
9. Never print secrets, random ports, or credential-like IDs to stdout.
10. Under concurrency, test atomicity of deduplication and idempotency.

**No `Thread.sleep(...)` is needed to wait for server "warm-up"** once `server.start()` has returned and the client can connect. If tests involve genuine asynchronous processing, synchronize with latches/futures/conditions with timeouts instead of guessing sleeps.

### 9.1. Endpoint and HTTP Response Matrix

| Endpoint | Method | Condition | Expected |
| --- | --- | --- | --- |
| `/health` | GET | No token required in demo. | `200` + `ok`. |
| `/echo` | POST | Token, `text/plain`, body ≤ 2048 bytes. | `200` + echoed text. |
| `/tools/upper` | POST | Token, `text/plain`, body ≤ 2048 bytes. | `200` + uppercase text. |
| `/tools/upper` | POST | Missing token. | `403` + `forbidden`. |
| `/webhook` | POST | Valid signature, fresh timestamp, unseen event ID, JSON media type. | `202` + `accepted`. |
| `/webhook` | POST | Replay of already-received event. | `409` in **demo** (production typically idempotent 2xx). |
| `/webhook` | POST | Body differs from signed bytes. | `401`. |
| `/webhook` | POST | Syntactically valid but expired timestamp. | `401`. |
| `/webhook` | POST | Body > 2048 bytes. | `413`. |
| `/webhook` | POST | `Content-Type` is not `application/json`. | `415`. |
| `/webhook` | GET | Not POST. | `405` + `Allow: POST`. |
| Other routes | Any | No matching context. | `404`. |

API-level integration tests should additionally verify response `Content-Type`, no caching of sensitive responses, duplicate headers, suffix paths resembling contexts, malformed timestamps, malformed signatures, client disconnects, and concurrency.

## 10. Complete Java 17+ Program: LocalWebhookLab.java

This is a **standalone runnable program** (no Maven, Gradle, Spring, or external libraries):
- Starts a loopback server on an OS-assigned port.
- Defines health, echo, uppercase tool, and webhook endpoints.
- Generates a 32-byte HMAC key and 16-byte local token via `SecureRandom` for the test session only.
- Bounds body reads at 2048 bytes via `readNBytes(MAX_BODY + 1)`.
- Verifies raw-body HMAC, ±5-minute timestamp freshness, and in-process ID deduplication.
- Client sends positive and negative HTTP requests and asserts expected statuses.
- Stops the server and thread pool in `finally`.

### 10.1. Complete Source Code

Create **`LocalWebhookLab.java`** saved in UTF-8:

```java
import com.sun.net.httpserver.Headers;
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
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class LocalWebhookLab {
    private static final int MAX_BODY = 2048;
    private static final long MAX_SKEW_SECONDS = 300;
    private static final int MAX_IDS = 1000;

    private final byte[] webhookKey = new byte[32];
    private final byte[] localToken = new byte[16];
    private final ConcurrentHashMap<String, Long> usedIds =
            new ConcurrentHashMap<>();
    private final AtomicInteger accepted = new AtomicInteger();

    private LocalWebhookLab() {
        SecureRandom random = new SecureRandom();
        random.nextBytes(webhookKey);
        random.nextBytes(localToken);
    }

    private static void send(
            HttpExchange ex, int status, String text)
            throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

        Headers h = ex.getResponseHeaders();
        h.set("Content-Type", "text/plain; charset=utf-8");
        h.set("Cache-Control", "no-store");
        h.set("X-Content-Type-Options", "nosniff");

        ex.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static boolean only(
            HttpExchange ex, String method, String path)
            throws IOException {
        if (!path.equals(ex.getRequestURI().getPath())) {
            send(ex, 404, "not found");
            return false;
        }
        if (!method.equals(ex.getRequestMethod())) {
            ex.getResponseHeaders().set("Allow", method);
            send(ex, 405, "method not allowed");
            return false;
        }
        return true;
    }

    private static String oneHeader(Headers h, String name) {
        List<String> values = h.get(name);
        return values != null && values.size() == 1
                ? values.get(0) : null;
    }

    private static boolean mediaType(
            String contentType, String expected) {
        return contentType != null
                && expected.equalsIgnoreCase(
                    contentType.split(";", 2)[0].trim());
    }

    private static byte[] readBounded(HttpExchange ex)
            throws IOException {
        try (var in = ex.getRequestBody()) {
            return in.readNBytes(MAX_BODY + 1);
        }
    }

    private byte[] hmac(
            String timestamp, String id, byte[] body)
            throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(webhookKey, "HmacSHA256"));
        mac.update((timestamp + "\n" + id + "\n")
                .getBytes(StandardCharsets.UTF_8));
        return mac.doFinal(body);
    }

    private String sign(
            String timestamp, String id, byte[] body)
            throws Exception {
        return "sha256=" + HexFormat.of().formatHex(
                hmac(timestamp, id, body));
    }

    private boolean authorized(HttpExchange ex) {
        String supplied = oneHeader(
                ex.getRequestHeaders(), "X-Local-Token");
        byte[] expected = HexFormat.of().formatHex(localToken)
                .getBytes(StandardCharsets.US_ASCII);
        return supplied != null && MessageDigest.isEqual(
                expected,
                supplied.getBytes(StandardCharsets.US_ASCII));
    }

    private void health(HttpExchange ex) throws IOException {
        try (ex) {
            if (!only(ex, "GET", "/health")) return;
            send(ex, 200, "ok");
        }
    }

    private void echo(HttpExchange ex) throws IOException {
        try (ex) {
            if (!only(ex, "POST", "/echo")) return;
            if (!authorized(ex)) {
                send(ex, 403, "forbidden");
                return;
            }
            if (!mediaType(oneHeader(
                    ex.getRequestHeaders(), "Content-Type"),
                    "text/plain")) {
                send(ex, 415, "text/plain required");
                return;
            }

            byte[] body = readBounded(ex);
            if (body.length > MAX_BODY) {
                send(ex, 413, "body too large");
                return;
            }
            String text = new String(
                    body, StandardCharsets.UTF_8);
            send(ex, 200, text.isEmpty() ? "(empty)" : text);
        }
    }

    private void upper(HttpExchange ex) throws IOException {
        try (ex) {
            if (!only(ex, "POST", "/tools/upper")) return;
            if (!authorized(ex)) {
                send(ex, 403, "forbidden");
                return;
            }
            if (!mediaType(oneHeader(
                    ex.getRequestHeaders(), "Content-Type"),
                    "text/plain")) {
                send(ex, 415, "text/plain required");
                return;
            }

            byte[] body = readBounded(ex);
            if (body.length > MAX_BODY) {
                send(ex, 413, "body too large");
                return;
            }
            String input = new String(
                    body, StandardCharsets.UTF_8);
            send(ex, 200, input.toUpperCase(Locale.ROOT));
        }
    }

    private void webhook(HttpExchange ex) throws IOException {
        try (ex) {
            if (!only(ex, "POST", "/webhook")) return;
            if (!mediaType(oneHeader(
                    ex.getRequestHeaders(), "Content-Type"),
                    "application/json")) {
                send(ex, 415, "application/json required");
                return;
            }

            byte[] body = readBounded(ex);
            if (body.length > MAX_BODY) {
                send(ex, 413, "body too large");
                return;
            }

            Headers request = ex.getRequestHeaders();
            String timestamp = oneHeader(
                    request, "X-Webhook-Timestamp");
            String id = oneHeader(request, "X-Webhook-Id");
            String signature = oneHeader(
                    request, "X-Webhook-Signature");

            if (timestamp == null
                    || !timestamp.matches("[0-9]{1,16}")
                    || id == null
                    || !id.matches("[A-Za-z0-9_-]{1,80}")
                    || signature == null
                    || !signature.matches("sha256=[0-9a-f]{64}")) {
                send(ex, 400, "invalid webhook headers");
                return;
            }

            long now = Instant.now().getEpochSecond();
            long claimed = Long.parseLong(timestamp);
            if (claimed < now - MAX_SKEW_SECONDS
                    || claimed > now + MAX_SKEW_SECONDS) {
                send(ex, 401, "stale webhook");
                return;
            }

            try {
                byte[] supplied = HexFormat.of().parseHex(
                        signature.substring("sha256=".length()));
                if (!MessageDigest.isEqual(
                        hmac(timestamp, id, body), supplied)) {
                    send(ex, 401, "bad signature");
                    return;
                }
            } catch (Exception problem) {
                send(ex, 401, "cannot verify signature");
                return;
            }

            usedIds.entrySet().removeIf(
                    entry -> entry.getValue()
                            < now - 2 * MAX_SKEW_SECONDS);
            if (usedIds.size() >= MAX_IDS) {
                send(ex, 503, "replay cache full");
                return;
            }
            if (usedIds.putIfAbsent(id, now) != null) {
                send(ex, 409, "duplicate event");
                return;
            }

            accepted.incrementAndGet(); // Only local demo.
            send(ex, 202, "accepted");
        }
    }

    private static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    private static HttpResponse<String> call(
            HttpClient client, HttpRequest req) throws Exception {
        return client.send(
                req,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));
    }

    private static HttpRequest textPost(
            URI uri, String body, String token) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .header(
                    "Content-Type", "text/plain; charset=utf-8")
                .header("X-Local-Token", token)
                .POST(HttpRequest.BodyPublishers.ofString(
                    body, StandardCharsets.UTF_8))
                .build();
    }

    private HttpRequest webhookRequest(
            URI uri, String timestamp, String id,
            String json, String signature) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("X-Webhook-Timestamp", timestamp)
                .header("X-Webhook-Id", id)
                .header("X-Webhook-Signature", signature)
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();
    }

    public static void main(String[] args) throws Exception {
        LocalWebhookLab lab = new LocalWebhookLab();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService pool =
                Executors.newFixedThreadPool(4);
        server.setExecutor(pool);
        server.createContext("/health", lab::health);
        server.createContext("/echo", lab::echo);
        server.createContext("/tools/upper", lab::upper);
        server.createContext("/webhook", lab::webhook);
        server.createContext("/", ex -> {
            try (ex) { send(ex, 404, "not found"); }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(10))
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            URI base = URI.create(
                "http://127.0.0.1:"
                    + server.getAddress().getPort());

            String token = HexFormat.of().formatHex(
                    lab.localToken);

            HttpResponse<String> health = call(
                client,
                HttpRequest.newBuilder(base.resolve("/health"))
                    .timeout(Duration.ofSeconds(10))
                    .GET().build());

            check(health.statusCode() == 200
                    && health.body().equals("ok"), "health");
            System.out.println(
                    "healthStatus=" + health.statusCode());

            HttpResponse<String> echo = call(
                client,
                textPost(
                    base.resolve("/echo"), "Hà Nội 🌏", token));
            check(echo.statusCode() == 200
                    && echo.body().equals("Hà Nội 🌏"), "echo");
            System.out.println(
                    "echoStatus=" + echo.statusCode());
            System.out.println("echoBody=" + echo.body());

            HttpResponse<String> upper = call(
                client,
                textPost(
                    base.resolve("/tools/upper"),
                    "Hà Nội 🌏", token));
            check(upper.statusCode() == 200
                    && upper.body().equals("HÀ NỘI 🌏"), "upper");
            System.out.println(
                    "toolStatus=" + upper.statusCode());
            System.out.println("toolBody=" + upper.body());

            HttpResponse<String> unauthorized = call(
                client,
                HttpRequest.newBuilder(base.resolve("/tools/upper"))
                    .header("Content-Type", "text/plain")
                    .POST(HttpRequest.BodyPublishers.ofString("hello"))
                    .build());
            check(unauthorized.statusCode() == 403, "local token");
            System.out.println(
                "unauthToolStatus=" + unauthorized.statusCode());

            String now = Long.toString(
                    Instant.now().getEpochSecond());
            String json =
                    "{\"event\":\"paid\",\"city\":\"Hà Nội\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            String signed = lab.sign(
                    now, "event-1", body);
            HttpRequest first = lab.webhookRequest(
                    base.resolve("/webhook"),
                    now, "event-1", json, signed);

            HttpResponse<String> accepted = call(client, first);
            check(accepted.statusCode() == 202, "accepted webhook");
            System.out.println(
                "webhookAcceptedStatus=" + accepted.statusCode());

            HttpResponse<String> replayed = call(client, first);
            check(replayed.statusCode() == 409, "replay");
            System.out.println(
                "webhookReplayStatus=" + replayed.statusCode());

            String signedOther = lab.sign(
                    now, "event-2", body);
            HttpResponse<String> tampered = call(
                client,
                lab.webhookRequest(
                    base.resolve("/webhook"),
                    now, "event-2",
                    "{\"event\":\"replaced\"}",
                    signedOther));
            check(tampered.statusCode() == 401, "tampered body");
            System.out.println(
                "webhookTamperedStatus=" + tampered.statusCode());

            String old = Long.toString(
                Instant.now().minusSeconds(600).getEpochSecond());
            HttpResponse<String> expired = call(
                client,
                lab.webhookRequest(
                    base.resolve("/webhook"),
                    old, "event-3", json,
                    lab.sign(old, "event-3", body)));
            check(expired.statusCode() == 401, "stale");
            System.out.println(
                "webhookExpiredStatus=" + expired.statusCode());

            HttpResponse<String> oversized = call(
                client,
                lab.webhookRequest(
                    base.resolve("/webhook"),
                    now, "event-4",
                    "x".repeat(3000), signed));
            check(oversized.statusCode() == 413, "body limit");
            System.out.println(
                "webhookOversizeStatus=" + oversized.statusCode());

            HttpResponse<String> wrongType = call(
                client,
                HttpRequest.newBuilder(base.resolve("/webhook"))
                    .header("Content-Type", "text/plain")
                    .POST(HttpRequest.BodyPublishers.ofString("{}"))
                    .build());
            check(wrongType.statusCode() == 415, "media type");
            System.out.println(
                "webhookBadTypeStatus=" + wrongType.statusCode());

            HttpResponse<String> wrongMethod = call(
                client,
                HttpRequest.newBuilder(base.resolve("/webhook"))
                    .GET().build());
            check(wrongMethod.statusCode() == 405, "method");
            System.out.println(
                "webhookMethodStatus=" + wrongMethod.statusCode());

            check(lab.accepted.get() == 1, "accepted once");
            System.out.println(
                "acceptedEvents=" + lab.accepted.get());
        } finally {
            server.stop(0);
            pool.shutdownNow();
        }
    }
}
```

### 10.2. Compiling and Running

Save the file in UTF-8 and open a terminal in its directory:

```bash
javac --release 17 -encoding UTF-8 LocalWebhookLab.java
java LocalWebhookLab
```

- Runs on JDK 17+.
- Requires no `--enable-preview`.
- `HexFormat`, `record` (unused in demo), `String.repeat`, `HttpClient`, and `HttpServer` all exist in Java 17.
- `HttpClient` on Java 17 **is not yet `AutoCloseable`** in that target API, so the code does not wrap `HttpClient` in try-with-resources. `HttpExchange` does implement `AutoCloseable`.
- Client and server share a process; HMAC key and token live in RAM only and are never printed.
- Port is OS-chosen; the program uses `finally` to close the server and pool.

### 10.3. Executed Stdout

**Compiled successfully with `javac --release 17` and executed on OpenJDK 24.** Result:

```text
healthStatus=200
echoStatus=200
echoBody=Hà Nội 🌏
toolStatus=200
toolBody=HÀ NỘI 🌏
unauthToolStatus=403
webhookAcceptedStatus=202
webhookReplayStatus=409
webhookTamperedStatus=401
webhookExpiredStatus=401
webhookOversizeStatus=413
webhookBadTypeStatus=415
webhookMethodStatus=405
acceptedEvents=1
```

These **14 verified lines of stdout** came from one execution and contain no random ports or secrets.

**Explanation:**
- `healthStatus=200`: GET health endpoint works.
- `echoStatus=200`/`echoBody=Hà Nội 🌏`: request carried the token and Unicode text echoed accurately.
- `toolStatus=200`/`toolBody=HÀ NỘI 🌏`: uppercase tool with `Locale.ROOT` worked.
- `unauthToolStatus=403`: missing local token; internal tool did not run.
- `webhookAcceptedStatus=202`: header formats, timestamp, HMAC, raw body, and unseen event ID all passed.
- `webhookReplayStatus=409`: replaying the same event ID within the test window was rejected **per demo policy**.
- `webhookTamperedStatus=401`: altering the body while keeping the prior body's HMAC caused a signature mismatch.
- `webhookExpiredStatus=401`: valid signature, but timestamp was 600 seconds old, outside the 300-second tolerance.
- `webhookOversizeStatus=413`: 3000-byte body exceeded `MAX_BODY=2048`.
- `webhookBadTypeStatus=415`: POST with a non-JSON media type was rejected.
- `webhookMethodStatus=405`: GET to a POST-only route was rejected.
- `acceptedEvents=1`: only one event reached `accepted.incrementAndGet()`; this is **not** production transaction processing.

**Note:** the `/webhook` endpoint does not actually parse JSON, persist to a DB, call a payment service, or use TLS. This is an educational sandbox for **receiving/verifying HTTP webhooks**, not a complete production webhook receiver.

## 11. Why Do These Lines of Code Matter?

### 11.1. Reading Exact Bytes and Preventing Oversized Requests

`readBounded()` calls:

```java
try (var in = ex.getRequestBody()) {
    return in.readNBytes(MAX_BODY + 1);
}
```

It returns at most `2049` bytes. If longer than `2048`, the handler returns `413` and stops parsing. Reading one extra byte distinguishes "at the limit" from "over the limit", without silently truncating and accepting corrupted content.

**Do not rely on `Content-Length` as the sole limit:** requests may be chunked or omit the header, and proxies may decompress payloads before forwarding. For large file uploads or body compression, enforce limits at the reverse proxy, ingress, and post-decompression layers. With JDK input streams, early close can affect connection reuse; never assume the server drained every remaining byte.

### 11.2. Repeated Headers and Format Validation

`oneHeader(...)` permits only a single value for security-sensitive headers. `timestamp` accepts ASCII digits only, event ID accepts alphanumeric/`_`/`-` only, and the signature must have `sha256=` plus **64 lowercase hex characters**. This curbs ambiguous values and abnormal header sizes.

**Do not assume this matches every provider's header format.** Some webhook senders emit multiple signature values in one header during secret rotation; in those cases, parse per the official spec and verify against all active candidate keys per policy.

### 11.3. Anti-Forgery Ordering Before Side Effects

The webhook handler:
1. Checks method and path.
2. Checks JSON media type.
3. Reads a bounded body.
4. Validates header formats.
5. Validates timestamp within ±300 seconds.
6. Computes HMAC over timestamp + ID + raw body and compares bytes.
7. Cleans the replay cache and rejects duplicate IDs.
8. Only then increments `accepted` and sends 202.

**Never invert this order** to update a DB first and verify HMAC afterward, or insert an unauthenticated event ID into the dedup store and exhaust quota. Schema validation may happen before or after signature verification depending on threat model and cost, but side effects must wait until after authentication.

### 11.4. Building Responses and Closing Exchanges

`send(...)` sets `Content-Type`, `Cache-Control`, and `X-Content-Type-Options` **before** `sendResponseHeaders`, writes the **exact UTF-8 byte count**, and closes the output stream. Each handler uses `try (ex)` to clean up request/response resources even on exceptions. On mid-stream disconnects, a new error status may no longer be sendable; never attempt to send 500 after headers commit.

### 11.5. Closing the Executor and Server

`server.stop(0)` and `pool.shutdownNow()` in `finally` fit a finished internal integration test. Production processes need policy-aligned `stop(delaySeconds)` and `shutdown()` + bounded `awaitTermination`, ensuring accepted/queued events complete or retry idempotently. Never kill a webhook processor mid-DB-write.

## 12. When You Need to Expose a Local Webhook Externally

**Internet webhook publishers cannot call `127.0.0.1` on a developer machine directly**, because `127.0.0.1` on the sender resolves to the sender's own host. To receive callbacks from external providers during development, options include:
- Using an HTTPS staging endpoint with proper authentication and network policies.
- Using an organization-approved HTTPS tunnel forwarding to your loopback listener.
- Using the provider's official webhook CLI, fixtures, or test-delivery feature.
- Running delivery simulations inside internal integration tests like `LocalWebhookLab`.

When using a tunnel, public URLs can be probed by scanners. **Never expose `/tools/upper`, `/echo`, or admin routes on the same public tunnel** without full authorization and protection. A reverse proxy can forward only `/webhook`, enforce request size caps, IP/rate limits, and TLS; the receiver must still verify signatures. Never paste secrets into chatbots, docs, or logs, and never open public firewall ports just for a "quick test".

If **publishing webhooks** to user-supplied callback URLs, you also face SSRF risks (localhost, private/metadata IPs). Enforce URL scheme allowlists, DNS/IP resolution checks on connect, internal IP range blocks, redirect policies, egress limits, and authentication. This lesson's code is a **receiver** and **does not** fetch arbitrary user-supplied callback URLs.

## 13. Upgrading from Lab to Operable Internal Tooling

### 13.1. Application Architecture

```text
HTTPS ingress / API gateway (if needed)
               |
       Authentication + rate limit
               |
         HttpServer handlers
               |
         Bounded request bytes
               |
    Webhook verifier / local tool auth
               |
           Schema validation
               |
       Durable idempotency store
               |
         Queue / background worker
               |
       Business action + outbox
               |
       Response 2xx when accepted
```

This is a reference architecture, **not functionality already implemented by the example**. Long-running queues/workers require operational hosting and persistence rather than spawning unbounded threads per webhook.

### 13.2. Secrets and Test Hygiene

- Give each integration its own signing secret; never commit secrets to Git or test fixtures.
- When rotating secrets, use key IDs/versions and an approved overlap window.
- If a secret leaks, revoke, rotate, and audit past events for potential forgery.
- Never log `Authorization`, `X-Local-Token`, HMAC signatures, or raw JSON containing PII.
- Tests must never use production secrets or send callbacks to external addresses.
- A mock server in integration tests should fail/stop on unexpected paths rather than silently accepting everything.

### 13.3. Idempotency, Retries, and Ordering

Webhook publishers typically deliver **at least once**:
- Events can arrive multiple times, late, or out of order.
- 5xx or timeout responses typically trigger publisher retries; each provider specifies its own backoff schedule.
- Use the event ID from **authenticated metadata** with a unique constraint in the database/queue and business transaction.
- Never infer "event A preceded B" solely from HTTP arrival order.
- For non-rollbackable business actions, consider outbox/saga/compensating actions.
- Handlers should respond promptly once **durably accepted**, rather than blocking long enough to time out.

### 13.4. Monitoring

Record (without leaking secrets):
- Requests/s, 2xx/4xx/5xx counts, 401 signature failures, 413/415s, handler latency.
- Duplicate event counts, cache/database conflict rates, queue depth, retry counts.
- Body bytes, connection pool saturation, thread/executor utilization.
- Clock drift / NTP health when enforcing timestamp freshness.
- Shutdown progress and remaining in-flight jobs.
- Sanitized, bounded correlation IDs.

Never attach raw event IDs, payloads, or secrets as unbounded-cardinality metric labels. If logging event IDs for auditing, apply retention and PII policies.

### 13.5. Concurrency and Shared State

`HttpServer` can process multiple exchanges concurrently with an executor. The lesson uses:
- `AtomicInteger` to count events inside one JVM.
- `ConcurrentHashMap.putIfAbsent` to prevent two concurrent requests with the same event ID from both being accepted in one process.
- A fresh `Mac` per verification to avoid sharing mutable cryptographic state.

However, checking `ConcurrentHashMap.size()` then inserting **is not a strict atomic quota** under concurrent load; the demo cache cannot replace Redis/a DB with TTLs and unique keys, nor does it work across multiple JVMs. Production needs durable stores with atomic uniqueness, bounded resource budgets, and load testing.

## 14. Common Design Mistakes

| Mistake | Consequence | Correct Practice |
| --- | --- | --- |
| Binding `0.0.0.0` in a lab. | Accidentally exposes endpoints on LAN/Internet. | Bind `127.0.0.1`; if public is needed, use gateway/TLS and review. |
| Treating localhost as authentication. | Vulnerable to local processes/browser abuse. | Token/OS isolation + method/path allowlist. |
| Using `Content-Length` as the sole quota. | Chunked/mismatched headers and DoS. | Bounded stream read, proxy/app limits. |
| `readAllBytes()` on unbounded bodies. | Heap/memory pressure. | `readNBytes(MAX + 1)` or bounded `InputStream`. |
| Using `GET` for endpoints with side effects. | CSRF/caching/crawlers can trigger them. | Follow method semantics: POST + authz/CSRF policy. |
| Passing local tokens in query strings. | Tokens leak in logs and history. | Use headers and proper secret storage. |
| Trusting any `X-Webhook-Signature` header. | Attackers supply forged headers. | Recompute HMAC using trusted secret. |
| Signing re-serialized JSON instead of raw body. | Signature mismatches or broken provider checks. | Verify the exact signed bytes. |
| Using `String.equals` to compare HMACs. | Unnecessary timing side channels. | `MessageDigest.isEqual` on bytes after format checks. |
| Signing timestamp without signing event ID. | Weak replay/dedup binding. | Sign both ID and timestamp in custom protocols. |
| Reading timestamp without including it in signed bytes. | Attackers can rewrite timestamps. | Authenticate the timestamp. |
| Storing replay IDs for 5 min with ±5 min tolerance. | Future timestamps remain valid after cache expiry. | Retain ≥ 2× tolerance plus durable processing records. |
| Inserting event IDs before verification. | Attackers fill cache or block legitimate events. | Verify before dedup insertion. |
| Returning 409 for duplicate production webhooks. | Providers may retry endlessly. | Return idempotent 2xx per provider contract. |
| Relying on an in-memory cache for exactly-once guarantees. | Restarts/replicas lose dedup state. | Durable DB/queue unique constraints. |
| Returning 2xx before durably accepting. | Crash loses events the sender considers delivered. | Commit queue/transaction then ack. |
| Parsing/running business actions before signature checks. | Forged events trigger side effects. | Verify raw body and auth first. |
| Reusing demo HMAC format for Stripe/GitHub. | Format/header verification fails. | Follow official provider SDK/signing spec. |
| Exposing `/exec` to run OS commands. | RCE via request input. | Allowlist pure data operations; never run a shell. |
| Allowing CORS `*` and considering tools safe. | CORS is not authentication. | Proper authn/authz + CSRF/Origin policies. |
| Forgetting to close `HttpExchange`/executor. | Connection/thread leaks. | try-with-resources/`finally`, graceful shutdown. |
| Calling `sendResponseHeaders` twice after an error. | Cannot replace already-committed status. | Post-commit errors only log/abort/close. |
| Wrapping `HttpClient` in `try` when targeting Java 17. | Java 17 `HttpClient` is not `AutoCloseable`. | Manage client lifecycle per target JDK. |
| Comparing raw token bytes to ASCII hex text. | Authentication always fails. | Match encodings and use constant-time byte compare. |
| Treating JSON reception in demo as JSON validation. | Invalid schemas reach the counter. | Parse and schema-validate JSON after verification. |

## 15. Extended Test Suite Worth Implementing

**Test A — Local binding.** Listener exists only on `127.0.0.1` with no unintended interfaces; verify container/network namespaces.

**Test B — Port reuse.** Run multiple parallel instances with port 0; no conflicts; shutdown frees ports and threads.

**Test C — Routes.** `/health-extra` and `/webhook-extra` get 404 via exact route checks instead of falling through prefix matches.

**Test D — Method.** `GET /webhook` returns 405 and `Allow: POST`; other inappropriate methods are also rejected.

**Test E — Authentication.** Missing/wrong local token returns 403 with zero side effects. Tokens never appear in stdout/logs.

**Test F — Unicode.** Echoes `Hà Nội 🌏` accurately and uppercases with `Locale.ROOT`; handle invalid UTF-8 with `CharsetDecoder` `CodingErrorAction.REPORT` in production requiring strict validation (demo `new String(byte[], UTF_8)` may substitute replacement characters).

**Test G — Byte budget.** Body of exact `MAX_BODY` is accepted if valid; `MAX_BODY + 1` returns 413; test missing `Content-Length`/chunked and compression.

**Test H — Positive signature.** Valid HMAC over timestamp + ID + raw body returns 202 and increments once.

**Test I — Body tampering.** Using JSON A's signature with JSON B (even differing only in whitespace/bytes) must return 401.

**Test J — Timestamp.** Too old or too far in the future beyond ±300 seconds returns 401; test 300/301-second boundaries with a controlled fake clock.

**Test K — Replay.** Resending a verified event ID does not increment side effects. Test two concurrent deliveries of the same ID to verify single processing.

**Test L — Production duplicate handling.** With a durable DB, duplicates return idempotent 2xx after state commit without triggering pointless publisher retries.

**Test M — Header formats.** Signatures lacking prefix, shorter than 64 hex chars, non-hex chars, duplicate headers, overly long event IDs, and non-numeric timestamps are all rejected.

**Test N — Secret rotation.** During overlap windows, signatures from all active secrets are accepted per provider spec; revoked secrets are rejected.

**Test O — HMAC vector.** Verify `Mac.getInstance("HmacSHA256")` against an independent standard test vector instead of relying solely on shared client/server helpers that could mask shared bugs.

**Test P — Webhook schema.** Post-verification, malformed JSON or invalid schema returns 400 without triggering business actions; use a modern JSON parser (e.g., Jackson) if your app selects that dependency.

**Test Q — Retry/failure.** On DB/queue failure, never return fake 2xx success; test idempotent retries and rollbacks.

**Test R — Slow clients.** Configure operational read/request timeouts and concurrency quotas so a client sending 1 byte/min cannot hold resources forever.

**Test S — Public exposure.** If tunneled, expose only the webhook receiver with HTTPS/TLS and auth, never internal tools.

**Test T — SSRF.** If sending outbound webhooks to customer-configured URLs, test private/loopback/metadata IP ranges, redirects, and DNS rebinding (not directly part of the local receiver demo).

**Test U — Logs.** Across all error paths, ensure secrets, HMACs, and raw PII bodies are never logged.

**Test V — Graceful shutdown.** With accepted jobs in flight, stop the listener and drain the queue within a deadline; lose no acked events.

**Test W — Java compatibility.** Test on exact target JDKs 17/21/25, verifying `jdk.httpserver`, `HttpClient` APIs, and crypto providers.

## 16. Practice Exercises

1. **Mock service:** add `GET /product/7` returning a small JSON body and `GET /product/999` returning 404, asserting `Content-Type` and body. Enforce exact routes without arbitrary file paths.
2. **Timeout test:** build a client request with `HttpRequest.timeout(Duration...)`, test a slow server handler, and verify timeout/error cleanup. Avoid overly long timeouts in CI.
3. **Malformed webhook headers:** add tests for signature `sha256=abc`, alphabetic timestamp, and invalid event ID; ensure 400/401 per policy and counter stays unchanged.
4. **Strict UTF-8:** replace `new String(body, UTF_8)` with a `CharsetDecoder` configured with `CodingErrorAction.REPORT`, returning 400 on invalid bytes.
5. **Replay cache test:** inject a `Clock` (instead of calling `Instant.now()` directly) to test the exact ±300s window and ≥600s TTL.
6. **Durable dedup:** use an in-memory test DB or real integration DB with a unique event ID; verify two workers receiving the same event never record side effects twice.
7. **Secret rotation:** support two keys with key IDs/versions accepting valid active signatures; never hardcode secrets in source.
8. **Schema validation:** after HMAC passes, parse JSON and allow only allowlisted `event` values; never trust `"paid"` alone to authorize payment state.
9. **Metrics:** add counters for 2xx/4xx/5xx, HMAC failures, and request duration without placing untrusted values in metric labels.
10. **Shutdown:** build a non-public signal/control path to gracefully stop the server and drain in-flight requests, never exposing an unauthenticated admin endpoint.
11. **Browser threat model:** write a test where a cross-origin page attempts a POST to localhost; confirm token/Origin/CSRF policies block side effects rather than enabling permissive CORS.
12. **Deployment:** compare the local loopback fixture with a staging HTTPS endpoint; document every additional layer required for public callbacks.

## 17. Review Questions

**Question 1. When should you use the JDK's `HttpServer`?**

When you need a compact HTTP listener for integration tests, local utilities, or small internal services with controlled security and operational requirements. Do not treat it as a default replacement for public gateway infrastructure.

**Question 2. Why use port 0?**

The OS picks an available port to prevent conflicts across parallel tests; retrieve it via `server.getAddress().getPort()`.

**Question 3. Does binding `127.0.0.1` block all unauthorized callers?**

No. Processes on the same machine can still connect, and tunnels/proxies can expose loopback. Tokens, auth, and trust boundaries are still needed.

**Question 4. Does `HttpServer.createContext` perform exact routing?**

Not by default; contexts use longest prefix matching. Handlers must check URI/method and return 404 on invalid paths.

**Question 5. What is the sequence for returning status, headers, and body?**

Set response headers → `sendResponseHeaders(status, length)` → `getResponseBody()` → write bytes → close response stream/exchange.

**Question 6. Should webhook HMAC be computed over deserialized and re-serialized JSON?**

Not if the sender signs raw bytes. Always use the exact signed material per provider documentation to avoid whitespace/order/encoding changes.

**Question 7. What is `MessageDigest.isEqual` used for?**

Comparing expected and received MAC/token bytes in a manner far more appropriate for secrets than ordinary `String` comparison.

**Question 8. Why sign both the timestamp and event ID?**

Timestamp bounds request age and ID supports deduplication; unless authenticated alongside the body, attackers could tamper with metadata to replay requests.

**Question 9. Does checking a valid signature alone prevent replay?**

No. An old request with a valid signature can still be resent. Freshness + deduplication/idempotent processing are required.

**Question 10. Why might a 300-second replay cache be too short for ±300-second tolerance?**

A future timestamp accepted initially remains valid for 600 seconds. If the ID cache expires too early, a replay still passes the freshness check.

**Question 11. Why shouldn't production return 409 for an already-processed event?**

Many publishers retry on non-2xx responses, creating infinite loops; typically return an idempotent 2xx for already-handled duplicates per provider contract.

**Question 12. Can you rely on `Content-Length` to prevent oversized requests?**

No. The header may be missing or differ from actual/decoded bytes; bounded reading and ingress limits are required.

**Question 13. Why require a token on `/tools/upper` even when bound to localhost?**

Because other local processes and certain browser-origin threats still exist; a token blocks unauthorized callers before processing input.

**Question 14. Does the demo actually validate JSON schemas and update orders?**

No. It only verifies HTTP/HMAC/freshness, increments a counter, and returns 202. Schema/business/DB logic are subsequent steps.

**Question 15. Why are `AtomicInteger` and `ConcurrentHashMap` insufficient for production event delivery?**

They exist only in one process, vanish on restart, are not shared across replicas, and do not replace durable transactions or queues.

**Question 16. What distinguishes a webhook receiver from a webhook publisher?**

A receiver accepts and authenticates callbacks. A publisher dispatches callbacks to registered URLs; publishers must guard against SSRF on customer-supplied URLs.

**Question 17. Can Java 17 `HttpClient` be used in try-with-resources?**

Not in the Java 17 target API; `HttpClient` did not implement `AutoCloseable` then. The program scopes the client within the server's `try/finally` without `try (client)`.

**Question 18. What keeps tests independent of timing and ports?**

Port 0, asserting status/body rather than ports, generating timestamps right before requests, and injecting a `Clock`/fake time when testing exact boundaries.

## 18. Implementation Checklist

- [ ] Identify whether the server is a test fixture, local webhook, or internal tool; document the trust model.
- [ ] Bind `127.0.0.1` and port 0 for tests; never expose publicly without approval.
- [ ] Use Java 17+ `HttpServer`/`HttpExchange` with exact path + method checks.
- [ ] Set status/headers before the body, compute `Content-Length` in UTF-8 bytes, and close the exchange.
- [ ] Bound actual request body bytes with a read budget, rejecting with 413; add timeouts/concurrency limits.
- [ ] Set accurate `Content-Type`, 405 + `Allow`, 401/403/415, `no-store`, and appropriate security headers.
- [ ] Protect internal tools with strong tokens; never execute arbitrary shell/file/URL actions from requests.
- [ ] Verify webhooks per the **provider signing spec**; for custom labs, sign timestamp + ID + raw body and compare HMACs as bytes.
- [ ] Bound timestamp freshness, replays, retained IDs, and event counts; do not treat an in-memory cache as durable idempotency.
- [ ] Perform side effects only after authentication + schema validation + idempotent transaction.
- [ ] For already-processed duplicates, return the sender-expected idempotent response to prevent infinite retries.
- [ ] Store/rotate secrets outside source code; never log PII payloads or signatures.
- [ ] If Internet delivery is required, use approved HTTPS/tunnels exposing only the necessary webhook; keep local tools private.
- [ ] Prevent SSRF if sending outbound callbacks to user-supplied URLs.
- [ ] Test positive and negative cases: missing token, bad signature, replay, stale timestamp, oversized body, wrong `Content-Type`/method, and Unicode.
- [ ] Stop server/pool in `finally`; in production use graceful shutdown + durable queues.
- [ ] Re-verify JDK/provider/HTTP proxies when upgrading environments.
- [ ] Use current Java 17+ APIs and security practices; avoid legacy listeners lacking security controls.

## 19. Official and Security References

- [Java 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): creating listener, context matching, port, executor, start/stop.
- [Java 17 — HttpExchange](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request/response streams, `sendResponseHeaders`, close semantics, status/body ordering.
- [Java 17 — HttpHandler](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): handling a request exchange.
- [Java 17 — Headers](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/Headers.html): set/add/get, case-insensitive header names.
- [Java 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client used in integration tests.
- [Java 17 — HttpRequest](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.html): POST bodies, headers, per-request timeouts.
- [Java 17 — Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HMAC-SHA256.
- [Java 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): `isEqual` for MAC/token bytes.
- [Java 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating random secrets in the demo.
- [Java 17 — HexFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/HexFormat.html): hex encoding/decoding for signatures and tokens.
- [Java 17 — InputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html): `readNBytes`, close, and bounded reading.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): status codes, methods, headers, and resource semantics.
- [OWASP — Webhook Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html): raw-body HMAC verification, replay, idempotency, timestamps, token/secret rotation, SSRF, and payload limits.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF/Origin and CORS limitations for browser-accessible tools.
