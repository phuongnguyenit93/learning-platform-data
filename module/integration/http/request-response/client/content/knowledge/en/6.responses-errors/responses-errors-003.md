# Redirects 301, 302, 303, 307, 308 and their impact on method and body

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client must distinguish **HTTP responses** from **network failures**, while also handling the target address, method, and request body properly when the server requests redirection. A seemingly simple redirect can turn `POST` into `GET`, drop the body, send sensitive data to another host, increase latency, or trigger duplicate operations when the request is resent.

This lesson belongs to the **Responses and Errors** chapter and focuses on five key redirect statuses: **301, 302, 303, 307, and 308**. Examples use Java 17+, **JDK HttpClient**, **Spring RestClient**, and **Spring WebClient**. The address `api.partner.example` is illustrative only.

## 1. Learning objectives

After this lesson, you will be able to:

1. Recognize redirects from 3xx statuses and the `Location` header, distinguishing them from 4xx/5xx HTTP errors and transport errors.
2. Explain the differences among 301, 302, 303, 307, and 308 in permanence, method handling, and body handling.
3. Accurately predict risks when `POST` is rewritten to `GET` or when a body must be resent after redirection.
4. Configure redirect-following policies in JDK HttpClient and the underlying transports used by Spring RestClient/WebClient.
5. Validate redirect targets, schemes, authorities, credentials, timeouts, and hop limits to avoid sending data to the wrong place.
6. Build HTTP tests that actually inspect the method, raw body, and headers **at the destination endpoint**, instead of checking only the final status.

## 2. What is a redirect in a call's lifecycle?

When a client calls a URL, the server may return a response like:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Content-Length: 0
~~~

Status `307` signals redirection; `Location` supplies the target URI. If the client has a policy to follow redirects, it issues **a new HTTP request** to the resolved URI. This adds an extra hop to the operation's lifecycle:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant C as HTTP client
    participant S as Old server
    participant T as Target server
    A->>C: POST /v1/orders + body
    C->>S: POST /v1/orders + body
    S-->>C: 307 + Location: /v2/orders
    Note over C: Check policy and target URI
    C->>T: POST /v2/orders + body
    T-->>C: 201 Created
    C-->>A: Final response + redirect history (if supported by API)
~~~

**A 3xx response is not a network exception.** If automatic following is disabled, the client can receive the 3xx as a normal response. If following is enabled, the application typically sees only the final response in the chain, so proper telemetry or APIs are required to inspect intermediate hops.

Distinguish clearly:

- **Redirect:** the server returns a redirection status with `Location`; the client evaluates issuing a new request.
- **Retry:** the client resends after an error or transient response per a recovery policy; no `Location` is required.
- **201 Created + Location:** the `Location` header usually identifies the newly created resource, **not** an instruction to redirect automatically.
- **304 Not Modified:** belongs to the 3xx range but is used for cache validation, **not** navigation like 301/302/303/307/308.

Two requests in a redirect chain may differ in **URI**, **method**, **body**, **headers**, **origin**, **protocol**, and **network connection**. Those differences determine whether the call succeeds or causes an incident.

## 3. Matrix of 301, 302, 303, 307, and 308

| Status | Name and primary meaning | Permanent / temporary | When initial request is POST | Rule for body when following |
| --- | --- | --- | --- | --- |
| **301** | `Moved Permanently`: resource has a new permanent URI | Permanent | User agent **may** change POST to GET for historical compatibility | If changed to GET, drop POST body; if POST is kept, handle body per the new request |
| **302** | `Found`: resource temporarily found at another URI | Temporary | User agent **may** change POST to GET due to historical behavior | Same as 301; do not assume POST body is always preserved |
| **303** | `See Other`: view result/other resource via a retrieval request | Does not imply permanent move | Typically followed using **GET** (or HEAD if original was HEAD) | Drop previous method's body before retrieving the new URI |
| **307** | `Temporary Redirect`: temporarily use another URI | Temporary | **Must keep** POST | **Preserve method and request body semantics** when following |
| **308** | `Permanent Redirect`: new permanent address, preserving request semantics | Permanent | **Must keep** POST | **Preserve method and request body semantics** when following |

This table reflects the **HTTP semantics** of the statuses. Because specific clients may rewrite 301/302 differently, verify your implementation with tests. "May" in 301/302 is fundamentally different from "must change" and from "must preserve" in 307/308.

### 3.1. Permanence does not determine the method

Permanence and method preservation are **two separate axes**:

| | May convert POST → GET | Must preserve method/body |
| --- | --- | --- |
| **Permanent** | 301 | 308 |
| **Temporary** | 302 | 307 |

`303` serves a different purpose: directing the client to a resource to **retrieve a result** (usually via GET), commonly used in the *Post/Redirect/Get* pattern.

301/308 responses can be cached or reused according to HTTP caching rules. However, **not every client caches redirects forever**. Cache policy, `Cache-Control`, request type, and proxy/client settings govern storage and expiration. A permanent redirect pointing to the wrong destination can be hard to undo for clients that have cached it.

### 3.2. What about GET and HEAD?

If the original request is a `GET` with no body, all five statuses typically lead to a new `GET` request. For `HEAD`, clients typically follow with `HEAD` and send no body. The most critical differences arise with **POST, PUT, PATCH, DELETE**, or requests carrying a body.

Specifically for 301/302: the historical compatibility exception permitted by the standard is that **POST may be changed to GET**; do not generalize this into permission for a client to turn every method into GET. For 307/308, the client **must not change the method** when following automatically.

## 4. Path of a POST: illustrating each status

Suppose the application sends:

~~~http
POST /v1/payments HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Idempotency-Key: pay-123

{"orderId":"A-42","amount":250000}
~~~

### 4.1. 301/302: POST may become GET

The server returns:

~~~http
HTTP/1.1 302 Found
Location: /v2/payments
Content-Length: 0
~~~

An HTTP client that allows historical rewriting may send next:

~~~http
GET /v2/payments HTTP/1.1
Host: api.partner.example
~~~

The JSON body **is gone** because the new request is a GET. The client should strip headers tied exclusively to the old body, such as `Content-Length` and `Content-Type`, when there is no longer a body; which headers are carried over must align with the implementation and security policy.

Another HTTP client or configuration might keep POST on 301/302. Thus, target APIs **should not rely** on an ambiguous assumption about 301/302 for write operations.

If the server wants the client to **keep POST and the body**, 301/302 are not unambiguous choices; use **307/308** depending on whether temporary or permanent redirection is intended.

### 4.2. 303: retrieving the result after POST

A server accepting POST may want the client to retrieve the status or created resource:

~~~http
HTTP/1.1 303 See Other
Location: /v1/payment-results/pay-123
Content-Length: 0
~~~

The next request is typically:

~~~http
GET /v1/payment-results/pay-123 HTTP/1.1
Host: api.partner.example
Accept: application/json
~~~

This is the **Post/Redirect/Get (PRG)** pattern: POST is the create/mutate operation, while GET retrieves the outcome. A 303 redirect **is not merely an address change**: it deliberately transitions to a retrieval request and **does not replay the POST body**.

Do not assume a 303 response confirms that the business transaction succeeded. Success or failure must be determined from the result state/resource and the API contract.

### 4.3. 307/308: must preserve method and body

If the server returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/payments
Content-Length: 0
~~~

A client following semantics properly resends **POST** with the request payload:

~~~http
POST /v2/payments HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Idempotency-Key: pay-123

{"orderId":"A-42","amount":250000}
~~~

Status **308** has the same requirement to preserve method and body, while indicating that the new address is permanent. Auth/cookie headers may be stripped or re-evaluated based on origin and policy; "preserving the body" **does not mean blindly copying all sensitive headers**.

Remember also that **307/308 do not make a request idempotent**. If the old server already performed a side effect before returning the redirect, or if the request to the new server drops after processing, replaying POST can still cause duplicate side effects. Server and client must agree on processing boundaries, idempotency keys, and result-checking mechanisms.

## 5. Can the body be resent, or is it single-read?

To follow 307/308, the client must be able to produce an equivalent body for the new request. Different body sources have different properties:

| Body source | Replay capability | What to verify |
| --- | --- | --- |
| Serialized `byte[]` | Usually reusable bytes | RAM size, checksum, data does not mutate between hops |
| `String` / DTO with converter | Can be serialized again | Is serialization deterministic? Do metadata/nonces change? |
| File on disk | Can be reopened from start if file remains stable | File not modified/deleted; read permissions; upload limits |
| Single-use `InputStream` | May **not be replayable** | Is there a factory opening a new stream, or must follow be rejected? |
| Streaming/reactive publisher | Depends on whether publisher supports re-subscription | Single-use source, side effects, backpressure, or buffering |

Redirecting after **already sending part of the body** and encountering an error is particularly dangerous: you cannot be sure the server did not receive or write data. Following or retrying can trigger a new request with side effects.

In JDK HttpClient, `BodyPublisher` options like `ofByteArray(...)` are convenient for small, stable payloads. `BodyPublishers.ofInputStream(Supplier<InputStream>)` invokes the supplier when needing to emit the body; for replayable bodies, the supplier must return a **fresh, independent stream**, not an already consumed one. Verify how your transport behaves on 307/308 by testing at the destination endpoint.

Do not buffer massive uploads in RAM just to support redirects. For sensitive write APIs, prefer resolving canonical URLs beforehand, or have the caller follow explicitly with a replayable body source.

## 6. Location and resolving the redirect target

The `Location` header is usually a URI reference that may be **absolute** or **relative**. For example:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.partner.example/v2/orders
~~~

or:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: ../v2/orders
~~~

A relative URI must be resolved **against the request URI that received the redirect**, not arbitrarily concatenated with the initial base URL.

Java example:

~~~java
import java.net.URI;

URI current = URI.create(
        "https://api.partner.example/v1/orders/42");

URI location = URI.create("../../v2/orders/42");
URI target = current.resolve(location).normalize();

System.out.println(target);
// https://api.partner.example/v2/orders/42
~~~

`URI.normalize()` removes `.` and `..` segments per URI rules, but **it does not replace security validation**. Do not re-normalize signed/HMAC URLs if the contract requires preserving the exact representation. If `Location` is empty, unparseable, or absent, the client cannot follow normally; the application should retain the 3xx response or raise a structured redirect error.

Distinguish **redirecting to a new URL** from **issuing a request to an allowed URL**. A `Location` could point to an unwanted scheme, a different host, a different port, or a path the system is not authorized to access.

## 7. JDK HttpClient: disabling, enabling, and inspecting redirects

`java.net.http.HttpClient` lets you set `followRedirects` to one of three modes:

| Policy | Meaning |
| --- | --- |
| `HttpClient.Redirect.NEVER` | Never follow redirects automatically |
| `HttpClient.Redirect.NORMAL` | Follow per client policy, but never downgrade from HTTPS to HTTP |
| `HttpClient.Redirect.ALWAYS` | Permits broader following, including HTTPS → HTTP; requires your own security assessment |

JDK HttpClient defaults to **NEVER** if redirect following is not configured. When blocking downgrades is required, `NORMAL` enforces a stricter policy than `ALWAYS`, though neither **automatically implements** full host allowlisting, credential scoping, and application business checks.

### 7.1. Not following: reading the first 3xx response

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

String payload = "{\"orderId\":\"A-42\",\"amount\":250000}";

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/payments"))
        .timeout(Duration.ofSeconds(5))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("Status: " + response.statusCode());
System.out.println("Location: " +
        response.headers().firstValue("Location").orElse("<absent>"));
System.out.println("Called URI: " + response.uri());
~~~

If the server returns 307, the application receives the 307 response and `Location` because following is disabled. This approach is especially appropriate when POST carries tokens, documents, or financial actions where the application must validate the redirect target before replaying the body.

### 7.2. Enabling automatic follow, reading the final response

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("Final status: " + response.statusCode());
System.out.println("Final URI: " + response.uri());

// JDK keeps a link to the previous response so history can be inspected.
response.previousResponse().ifPresent(previous -> {
    System.out.println("Previous redirect: " + previous.statusCode());
    System.out.println("Previous URI: " + previous.uri());
});
~~~

Calling `previousResponse()` once shows only **the most recent element** in the chain; you can traverse `previousResponse()` recursively through `Optional` to inspect all hops. Intermediate response bodies should not be assumed to be available like the final response body.

Note: sections 7.1 and 7.2 show **two separate illustrative configurations**. In real applications, construct `request` for the specific `client` used and reuse clients/pools properly. `response.uri()` is the URI corresponding to the received response, not necessarily the original request URI when redirects were followed.

### 7.3. Policy does not replace method/body verification

Libraries may handle 301/302 for POST differently than you expect; `NORMAL` is not a guarantee of "preserving POST." For write operations, test each status in a real environment, verify the `GET/POST` method and body received at the destination, and only then decide whether to enable automatic following.

Even when following is allowed, hop limits, chain-wide deadlines, credentials, cross-origin redirects, and body replayability are separate requirements. Do not treat a final 200 response as sufficient proof that the initial operation was processed properly.

## 8. Spring RestClient and WebClient: policy lives in the backend

**RestClient** is Spring's synchronous API; **WebClient** is the reactive API. Automatic redirect-following behavior depends on the underlying **request factory/connector and HTTP engine**, and cannot be inferred from the facade name alone.

### 8.1. RestClient with JDK HttpClient

~~~java
import java.net.http.HttpClient;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkEngine = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(new JdkClientHttpRequestFactory(jdkEngine))
        .build();

ResponseEntity<Void> response = restClient.get()
        .uri("/v1/orders/42")
        .retrieve()
        .toBodilessEntity();

System.out.println(response.getStatusCode());
System.out.println(response.getHeaders().getLocation());
~~~

With `NEVER`, when the server returns 301/302/303/307/308, the 3xx response can be returned directly to the application for handling. `RestClient.retrieve()` throws exceptions by default for **4xx/5xx**, not for 3xx statuses. If you need to read special error or redirect bodies, use `exchange(...)` or an appropriate handler.

Switching to Apache HttpClient, Jetty, or another backend can change the default redirect policy, hop limits, and body replay behavior. When deterministic behavior is required, configure **the engine explicitly** and re-test the cases from Section 3.

### 8.2. WebClient with Reactor Netty

Reactor Netty `HttpClient` supports `followRedirect`. The configuration below **explicitly disables** automatic following:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

reactor.netty.http.client.HttpClient nettyEngine =
        reactor.netty.http.client.HttpClient.create()
                .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(new ReactorClientHttpConnector(nettyEngine))
        .build();

Mono<ResponseEntity<Void>> response = webClient.get()
        .uri("/v1/orders/42")
        .exchangeToMono(clientResponse ->
                clientResponse.toBodilessEntity());

// When subscribed, the result contains the response status/headers.
~~~

To enable Reactor Netty's redirect policy, you can use `followRedirect(true)`, while reviewing risks around cross-host redirects and authentication data. Exact details depend on the backend and library version. `WebClient.retrieve()` marks **4xx/5xx** as errors by default; 3xx does not necessarily fail the reactive pipeline when transport following is off, so you must **inspect the status** instead of merely expecting an exception.

Spring WebClient usually defers I/O until the `Mono`/`Flux` is subscribed. When a redirect chain carries a publisher-based request body, verify that the data source can be re-subscribed/replayed; do not assume every publisher can be rerun infinitely.

## 9. Security: redirects can change where credentials and bodies go

A redirect can take a call from:

~~~text
https://api.partner.example/v1/orders
~~~

to:

~~~text
https://other.example/upload
http://api.partner.example/v2/orders
http://127.0.0.1:8080/admin
~~~

These targets are **not equivalent** in trust level. Whenever bearer tokens, cookies, API keys, request signatures, or sensitive bodies are involved, unconditional following poses a significant risk.

### 9.1. Mandatory security checks

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Authorization exposure** | Redirect to another host copies the token | Scope credentials to allowed origins/scopes only; strip sensitive headers on origin change and re-issue only after validating target |
| **HTTPS → HTTP downgrade** | `Location` uses `http://` | Block downgrades via policy; never send tokens/sensitive bodies over plain HTTP |
| **SSRF** | Redirect to localhost, private network, or metadata endpoint | Enforce scheme/host/port allowlists, DNS resolution checks, and network policies for actual connections |
| **Cookie leakage** | Cross-domain redirect | Respect domain, path, secure flags, and cookie policies; do not copy manually from old host |
| **Body exposure** | 307/308 redirects a POST upload to an untrusted host | Validate target URI before replaying bytes; consider disabling automatic redirects |
| **Redirect loop / hop chain** | A → B → A, or chains of dozens of URLs | Cap hops, overall operation deadline, and total body bytes processed |
| **Open redirect** | Upstream accepts `next=...` and returns an arbitrary `Location` | Validate targets on both server and client; never let callers dictate arbitrary destinations |
| **Invalidated signature** | HMAC signs URI/path/method, redirect alters URI or method | Re-sign the new request per contract or reject redirect; never blindly reuse old signatures |

**Same-origin** normally requires identical scheme, hostname, and effective port. The same hostname with a different scheme or port is **not necessarily** the same origin. Allowlist checks must also account for DNS rebinding, private IP addresses, proxies, and the final connection target if the HTTP client can reach untrusted networks.

Do not assume an HTTP client automatically preserves or strips every sensitive header according to your application's rules. Some engines have built-in safeguards, yet your system's policy must still be verified with cross-origin tests.

### 9.2. When should automatic following be turned off?

Situations worth using `NEVER`/`followRedirect(false)` and evaluating `Location` before sending onward:

- Sending `POST` with payment data, documents, personal information, or API keys.
- HMAC signatures depending on URI, method, host, or body.
- Multi-tenant/multi-region partners where redirect targets must obey an allowlist.
- Non-replayable stream request bodies or risk of triggering side effects.
- Need to log/audit the full redirect chain and enforce hop and deadline budgets at the business layer.

If the application **follows manually**, it must construct the new request according to each status's semantics, validate the target before sending, re-apply appropriate headers, verify replayability, and enforce an explicit hop limit. Never simply grab `Location` and issue `GET` for every status; that breaks 307/308.

## 10. Timeouts, retries, and redirects: budgets must cover the whole chain

A single business call can trigger:

~~~text
POST A --307--> POST B --308--> POST C --201--> complete
~~~

Each hop can consume DNS, TCP/TLS handshake, connection pool wait, body upload, response wait, and body read time. If each hop has a 5-second timeout and you allow 5 hops plus two retries, actual elapsed time can far exceed the business deadline.

Reliable design practices:

1. Set an **overall deadline for the entire operation** and check remaining time before each follow/retry.
2. Configure **connect timeout**, **response/read timeout**, and **pool acquire timeout** where supported by the transport; understand each parameter's semantics.
3. Configure **maxRedirects** or enforce hop limits via policy; library-internal defaults do not replace business requirements.
4. Break redirect loops via hop limits; detect already-visited URIs when following manually.
5. Distinguish **redirects** from **retries** so they do not multiply unboundedly: redirects navigate to another URI, retries recover from errors under policy.
6. Replay the body only if both the data source and operation support it; for writes, use idempotency keys per contract.

In production, measure redirects per call, redirect rate, per-hop latency, target URI templates, origin changes, and final statuses. Watch out for metric cardinality and secrets in `Location`: query strings can contain tokens or sensitive data and must not be logged verbatim in logs/traces.

## 11. Testing with a real HTTP server: inspect method and body at destination

**The most important test** is not "the client got 200 at the end," but **which request actually arrived at the target endpoint**. Below is a Java 17+ example using the JDK's local `HttpServer` to return redirects and record the followed request. It is a self-contained demonstration requiring no external HTTP mocking libraries.

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

public class RedirectProbe {
    static void probe(int status) throws Exception {
        AtomicReference<String> method = new AtomicReference<>();
        AtomicReference<String> body = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/start", exchange -> {
            // Return redirect. Server has not executed business logic.
            exchange.getRequestBody().readAllBytes();
            exchange.getResponseHeaders().set("Location", "/target");
            exchange.sendResponseHeaders(status, -1);
            exchange.close();
        });

        server.createContext("/target", exchange -> {
            method.set(exchange.getRequestMethod());
            body.set(new String(
                    exchange.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8));

            byte[] reply = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, reply.length);
            try (var out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });

        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                            + "/start");

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();

            String original = "{\"payment\":\"P-123\"}";

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            original, StandardCharsets.UTF_8))
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            System.out.printf(
                    "%d -> HTTP %d, method=%s, body=%s%n",
                    status, response.statusCode(),
                    method.get(), body.get());

            if (status == 307 || status == 308) {
                if (!"POST".equals(method.get())
                        || !original.equals(body.get())) {
                    throw new AssertionError(
                            "307/308 must preserve POST and body");
                }
            }

            if (status == 303) {
                if (!"GET".equals(method.get())
                        || !"".equals(body.get())) {
                    throw new AssertionError(
                            "303 must switch to GET with no body");
                }
            }

            // For 301/302: observe the actual JDK implementation.
            // Do not hardcode a rule if clients/transports differ.
        } finally {
            server.stop(0);
        }
    }

    public static void main(String[] args) throws Exception {
        for (int code : new int[] {301, 302, 303, 307, 308}) {
            probe(code);
        }
    }
}
~~~

This snippet uses the `jdk.httpserver` module included in standard JDKs; if your build uses the Java module system, declare the dependency (`requires jdk.httpserver;`) when needed. Run it in an environment permitted to bind a local loopback socket. The server records the post-redirect method and body to verify behavior, while `301/302` are logged so learners observe real behavior rather than assuming identical handling across libraries.

### 11.1. Required test scenarios

| Test | Initial request | Redirect response | Expected verification at target |
| --- | --- | --- | --- |
| 301 with GET | GET without body | 301 to new URL | GET at target; URI changed |
| 302 with POST | POST JSON | 302 | Verify **actual** method/body; may be POST→GET |
| 303 with POST | POST JSON | 303 | GET (typically) with POST body dropped |
| 307 with POST | POST JSON | 307 | POST, equivalent JSON content |
| 308 with PUT | PUT JSON | 308 | PUT and body preserved |
| Relative redirect | GET `/a/b` | `Location: ../c` | URI resolved properly against current URI |
| Missing Location | GET | 302 without `Location` | Do not follow arbitrarily; clear response/error |
| Loop | GET /a | /a→/b→/a | Does not hang; terminates at hop limit |
| Cross-origin | POST with token | 307 to different host | Token/body sent only to allowed targets |
| Downgrade | HTTPS with bearer token | 302 to HTTP | Security policy blocks or controls downgrade |
| Single-read body | POST stream | 307 | Controlled failure or replayable source used |
| Redirect + retry combined | POST + 307 + timeout | Network drops after upload | No duplicate transaction generated |
| Multi-hop chain | A→B→C→D | multiple 3xx | Overall deadline and per-hop metrics recorded |

When testing Spring RestClient/WebClient, use a server that captures raw requests to compare actual backend behavior (JDK, Apache, Reactor Netty, etc.). Mocking only the facade cannot verify follow policies, on-the-wire method/body, or credential scoping.

### 11.2. Observing the final response and intermediate hops

A thorough test should record at least:

- Method, URI, and status of **each hop**.
- `Location` (redacting or masking sensitive query parameters when logging).
- Raw body bytes or hash comparisons where payload preservation is needed; JSON can be parsed to compare semantics.
- Headers forwarded or stripped: `Authorization`, `Cookie`, `Content-Type`, `Content-Length`, `Idempotency-Key`.
- Hop count, per-hop duration, actual HTTP protocol, and timeout state.
- Number of requests actually reaching the server, especially for operations with side effects.

When `301/302/303` are followed automatically, **a final 200 response does not mean the original POST was processed**. Only a GET to the target might have succeeded; inspecting the method and side effects tells what actually happened.

## 12. Common misconceptions

**"Every redirect automatically resends the request intact."** False: 301/302 may rewrite POST, 303 switches to a retrieval request, whereas 307/308 require preserving method and body.

**"301 and 308 are identical because both are permanent."** False: 301 permits the POST→GET exception, whereas 308 preserves method and body.

**"307 is just another status code for 302."** False: 307 was defined specifically to prevent clients from converting POST into GET.

**"A 303 redirect is an error because the original request wasn't repeated."** Incorrect: 303 intentionally transitions from a POST action to a GET to retrieve the result.

**"Manually following by issuing GET to Location is good enough."** Wrong for 307/308, and it also drops body, headers, and idempotency semantics.

**"If the client receives 200, every redirect was safe."** Incorrect: data may have gone to another host or POST may have turned into GET; inspect the chain.

**"Redirecting to the same hostname is always safe."** Scheme, port, DNS, access permissions, proxies, and endpoints must also be checked. An HTTP client or gateway can alter the origin along the way.

**"Turning on followRedirect solves everything."** You still need to check hop limits, overall timeouts, credentials, body replayability, cross-origin redirects, and side effects.

## 13. Applied exercise

A payment integration service sends `POST /v1/payments` with a JSON body, `Authorization: Bearer ...` header, and `Idempotency-Key`. The partner is migrating the endpoint to `/v2/payments`.

1. Compare the consequences if the partner returns **301, 302, 303, 307, or 308**. Which statuses preserve POST/body? Which can cause the method to switch to GET? Which communicate a permanent new address?
2. Build a test server that returns each redirect in turn and records method, raw body, and headers at the destination. Test with JDK HttpClient `NEVER` and `NORMAL`.
3. Repeat using Spring RestClient with `JdkClientHttpRequestFactory` and WebClient with Reactor Netty. Contrast the behavior of the high-level APIs and the transports.
4. Have the server redirect to a different host or from HTTPS to HTTP. Verify that credentials are never sent to disallowed destinations.
5. Add a 6-redirect chain, a redirect loop, and a mid-upload timeout to evaluate hop limits, deadlines, and idempotency.

**Self-check questions**

**Question 1.** When POST receives 302, is the client required to keep POST?  
**Answer:** No. User agents are permitted to convert POST to GET under historical compatibility rules; verify the actual client/transport behavior.

**Question 2.** When POST receives 307, may the client switch to GET for convenience?  
**Answer:** No. If following 307, it must preserve the method and body semantics.

**Question 3.** What is the key difference between 303 and 307?  
**Answer:** 303 directs the client to a result-retrieval request (typically GET) and drops the old body; 307 switches the URI while keeping the method and body.

**Question 4.** Why should `Authorization` not be copied to every URL in `Location`?  
**Answer:** A redirect can change host, scheme, or port; a token meant for the old origin could be leaked to an unauthorized party.

**Question 5.** If JDK HttpClient uses `NORMAL`, is the POST body guaranteed to survive a 302?  
**Answer:** No. `NORMAL` sets the auto-follow policy; it does not guarantee preserving POST/body across 301/302; verify the method at the target endpoint.

> **Key takeaway:** 301/302 historically allow **POST→GET**; 303 points to **GET/HEAD to retrieve a result**; 307/308 **preserve method and body** when followed. Every redirect is **a new request**, so validate target, credentials, body replayability, hop limits, and total time before treating redirects as a safe part of an HTTP client.
