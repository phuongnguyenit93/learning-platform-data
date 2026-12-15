# Redirect.NEVER, Redirect.NORMAL, Redirect.ALWAYS — HTTP Client Configuration in Java 11+

## 1. Why configure HTTP redirects?

When a client accesses a URL, the server can return **HTTP 3xx** and a `Location` header requesting access to another address. For example:

```http
HTTP/1.1 302 Found
Location: /new-address
Content-Length: 0
```

The client can **automatically send a follow-up request** to `/new-address`, or **return the raw 302 response** for the application to decide. This decision affects not only the user experience, but also **security**, the **HTTP method**, the **request body**, the **number of requests sent**, and the **final destination** the application contacts.

In Java 11, the standard `java.net.http` package provides the enum:

```java
java.net.http.HttpClient.Redirect
```

with three constants: **`NEVER`, `NORMAL`, `ALWAYS`**. They are configured on `HttpClient.Builder.followRedirects(...)` before building the client. This is the official API since **Java 11** and is still used in modern JDKs.

Lesson goals: understand the policy of the three options, how to configure them, how to inspect the final request/response, the impact of redirects on POST/body, the HTTPS → HTTP boundary, the risks of following untrusted Locations, and how to test against a local server.

## 2. The three redirect policies

| Policy | When a valid redirect is received | HTTP → HTTP | HTTP → HTTPS | HTTPS → HTTPS | HTTPS → HTTP |
| --- | --- | --- | --- | --- | --- |
| `Redirect.NEVER` | **Does not follow automatically** | No | No | No | No |
| `Redirect.NORMAL` | Follows redirects, **except HTTPS → HTTP** | Yes | Yes | Yes | **Blocked** |
| `Redirect.ALWAYS` | Allows following redirects, including protocol downgrade | Yes | Yes | Yes | **May follow** |

This table describes the **policy for redirects supported by the HTTP client**; it does not promise that every 3xx response or every `Location` leads to a new request. A missing `Location`, an invalid URI, an unsupported target scheme, a redirect loop, redirect limits, network errors, or other security issues can still cause the client to stop or fail.

### 2.1. `NEVER` — do not redirect automatically

- If the server returns `301`/`302`/`307`/`308`, the application can receive the 3xx response directly along with the `Location` header.
- **Does not automatically send a new request** to the target indicated by the server.
- Useful when you want to validate the target yourself, control allowed domains, handle redirects with business logic, or avoid unexpectedly resending the body/credentials.
- If the application needs to follow the redirect, the application itself must inspect and decide the next step.

This is the **default** of `HttpClient.newHttpClient()` and `HttpClient.newBuilder().build()` if `followRedirects` is not called.

### 2.2. `NORMAL` — follow redirects without downgrading HTTPS to HTTP

- Follows HTTP → HTTP, HTTP → HTTPS, and HTTPS → HTTPS redirects if the redirection is of a supported kind.
- **Does not** automatically follow a redirect from an `https://...` URL to an `http://...` URL.
- Reason: switching from TLS to unencrypted HTTP can compromise the confidentiality and integrity of data during subsequent exchanges.
- Suitable for many applications that want to follow normal redirects **while still blocking security downgrades**.

**`NORMAL` does not mean "redirect only within the same domain".** Redirecting from `https://api.example.com` to `https://another.example.net` is still not HTTPS → HTTP, so you should not use `NORMAL` as an origin-restriction mechanism.

### 2.3. `ALWAYS` — allow following even HTTPS → HTTP

- Allows following redirects per the HTTP client's policy **even when an HTTPS URL leads to an HTTP URL**.
- Can cause request information, URLs, certain metadata, or business data to be transmitted over a connection not protected by TLS.
- **Should not be used merely to make "redirects work as much as possible"** if sensitive data may be transmitted.
- Useful in test environments or systems with specific requirements where the risks have been explicitly evaluated.

The name `ALWAYS` **is not a guarantee that every 3xx status will be followed at all costs**. It does not turn an invalid URI into a valid URI and does not disable other client limits/policies.

## 3. Configuring the policy properly in Java 11

Configure on `HttpClient.Builder`:

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .connectTimeout(Duration.ofSeconds(5))
        .build();
```

This is a **code snippet** usable inside a Java 11 method with the indicated imports.

If you want to block redirects:

```java
HttpClient strict = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

If you genuinely need to allow even HTTPS → HTTP (and accept the risk):

```java
HttpClient permissive = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.ALWAYS)
        .build();
```

Check the client's effective policy:

```java
System.out.println(client.followRedirects());    // NORMAL
System.out.println(strict.followRedirects());    // NEVER
System.out.println(permissive.followRedirects()); // ALWAYS
System.out.println(HttpClient.newHttpClient().followRedirects()); // NEVER
```

**Distinguish where the configuration belongs:** `followRedirects(...)` is a method on **`HttpClient.Builder`**, not `HttpRequest.Builder`. Once built, a client is an object with immutable configuration; the redirect policy applies to requests sent **through that client**. If you need two different policies, create two appropriate clients or use `NEVER` and handle redirects per request yourself.

Java 11 supports both synchronous `send(...)` and asynchronous `sendAsync(...)`. The redirect policy belongs to the client, so requests going through both APIs adhere to the corresponding policy; it is **not a promise** that callback timing or async completion behavior will be identical on every run.

## 4. What happens when receiving 3xx and Location?

### 4.1. Relative URIs and absolute URIs

The server may return:

```http
Location: /v2/items
```

or:

```http
Location: https://example.com/v2/items
```

A relative `Location` is resolved against the request URI that received the redirect. For example, accessing `http://127.0.0.1:8080/v1/items` and receiving `Location: /v2/items` gives the target `http://127.0.0.1:8080/v2/items`.

If the policy is `NEVER`, the application receives the status and headers and can handle them manually:

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() == 302) {
    String location = response.headers()
            .firstValue("Location")
            .orElseThrow(() -> new IllegalStateException(
                    "302 without Location"));
    URI proposedTarget = response.uri().resolve(location);
    // Validate scheme, host, port, access permissions, and business policy
    // BEFORE creating a request to proposedTarget.
}
```

This is a **code snippet**, requiring variables `client`, `request`, `HttpResponse`/`URI` imports, and handling for `IOException`/`InterruptedException`. The code **has not sent** a new request yet: it only computes the proposed URI. Calling `URI.resolve(...)` alone is not enough to protect against malicious URLs.

### 4.2. Not all 3xx statuses can be followed the same way

The statuses that typically mean redirecting to another resource are `301`, `302`, `303`, `307`, and `308`. By contrast, `304 Not Modified` is a **cache validation** response, not a request to issue a new request to a different URI.

If not followed automatically (due to `NEVER` or a disallowed policy), the application receives the 3xx response to decide. Do not write logic like "if `300 <= status < 400`, automatically GET the Location" for all statuses: it can violate HTTP semantics or fail when the `Location` header is missing.

### 4.3. Why can the final response differ from the initial request?

When following redirects, the `HttpResponse` that the application receives is typically the **final** response of the chain. APIs for inspection:

- `response.statusCode()`: status code of the current response.
- `response.uri()`: the URI from which the current response was received.
- `response.request()`: the request object corresponding to the current response; **it may be the request created after redirection**, no longer the original request.
- `response.previousResponse()`: an `Optional<HttpResponse<T>>` holding the preceding intermediate response when redirection or authentication occurred. You can walk backward multiple steps through this chain.

For example, the practical test in section 6 produces:

```text
NORMAL = 200, path = /done, previous = 302
```

This means the final response is 200 at `/done`, and before it there was a 302 response. In `previousResponse()`, **`body()` returns `null`** according to the Javadoc, so you should not treat this as a full body archive of each intermediate step.

If `NEVER` is chosen, the 302 response is the direct first response and `previousResponse().isPresent()` is typically `false`.

## 5. Redirects can change the HTTP method and body

**Do not assume a redirect means resending the exact same request to a new URL.** The method and body can change depending on the status code.

| Status | General meaning | Notes on POST/body |
| --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently | With the Java HTTP Client, `POST` will be changed to `GET` when automatically following 301 |
| `302 Found` | Temporary redirect | With the Java HTTP Client, `POST` will also be changed to `GET` when automatically following 302 |
| `303 See Other` | Directs to a resource for retrieving the result | Per HTTP semantics, the target is typically fetched with `GET` (or HEAD if appropriate) |
| `307 Temporary Redirect` | Temporary redirect that **preserves the method** | `POST`/body must be preserved when automatically followed |
| `308 Permanent Redirect` | Permanent redirect that **preserves the method** | `POST`/body must be preserved when automatically followed |

The Javadoc for `HttpClient.Redirect` in Java 11 explicitly states: **301/302 turns POST into GET** on automatic redirect. This is a critical point if the API has state-changing behavior on the server.

The runnable program in section 6 proves:

```text
POST 302 = GET:
POST 307 = POST:payload
```

With 302, the target server receives `GET` and no longer has the original payload. With 307, the target server still receives `POST` with the body `payload`.

### 5.1. BodyPublisher must be replayable

If the server returns 307/308 and the client automatically follows the redirect, it may need to send **the same body one more time** to the new URL. In that case, `HttpRequest.BodyPublisher` must support a new subscription and replay the same bytes.

Sources that are generally easy to replay when data is kept stable:
- `BodyPublishers.ofString(text)`.
- `BodyPublishers.ofByteArray(bytes)`.
- A file snapshot that is not modified while sending.

With `BodyPublishers.ofInputStream(supplier)`, the supplier must **open a new InputStream from the beginning** for each replay. If it returns the same already-consumed stream or uses a mutating live data source, the redirect may fail or send non-equivalent content.

**Body replayability** only solves the technical problem. It **does not make side-effecting POST operations idempotent**. The client must understand the business API, and may need a server-side idempotency key or to refuse automatic redirects to another origin.

### 5.2. Do not treat 301/302 as a way to preserve POST

If you are integrating an order-creation, payment, data-writing, or upload API with an important body, do not rely on 301/302 redirects to preserve the method/body. Servers should normally use 307/308 if the request is meant to be preserved. On the client side, you still must check security policy, the new target, and replay capability.

## 6. Standalone Java 11 program: testing NEVER, NORMAL, ALWAYS, and POST

This example uses the **loopback** HTTP server provided out of the box by the JDK `jdk.httpserver` module. It **does not call the Internet** and needs no libraries outside the JDK. Paths:

- `/start` returns `302 Location: /done`.
- `/done` returns `200 DONE`.
- `/post302` returns 302 to `/echo`.
- `/post307` returns 307 to `/echo`.
- `/echo` replies with the received method name and body.

The code only uses local HTTP. It verifies **NEVER/NORMAL/ALWAYS over HTTP → HTTP** and **method/body after 302/307**. It does **not** pretend to verify HTTPS → HTTP on a loopback server without TLS; that difference comes from the Javadoc contract.

Create file **`RedirectPolicyDemo.java`**:

```java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

public class RedirectPolicyDemo {
    private static void redirect(com.sun.net.httpserver.HttpExchange e,
                                 int status, String location) throws IOException {
        e.getRequestBody().readAllBytes();
        e.getResponseHeaders().set("Location", location);
        e.sendResponseHeaders(status, -1);
        e.close();
    }

    private static void text(com.sun.net.httpserver.HttpExchange e,
                             String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        e.sendResponseHeaders(200, bytes.length);
        try (java.io.OutputStream out = e.getResponseBody()) {
            out.write(bytes);
        } finally {
            e.close();
        }
    }

    private static HttpClient create(HttpClient.Redirect redirect) {
        return HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(redirect)
                .connectTimeout(Duration.ofSeconds(3))
                .build();
    }

    private static HttpRequest get(URI uri) {
        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5)).GET().build();
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger hits = new AtomicInteger();

        server.createContext("/start", e -> {
            hits.incrementAndGet();
            redirect(e, 302, "/done");
        });
        server.createContext("/done", e -> {
            hits.incrementAndGet();
            text(e, "DONE");
        });
        server.createContext("/post302", e -> redirect(e, 302, "/echo"));
        server.createContext("/post307", e -> redirect(e, 307, "/echo"));
        server.createContext("/echo", e -> {
            String incoming = new String(
                    e.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8);
            text(e, e.getRequestMethod() + ":" + incoming);
        });
        server.start();

        try {
            URI root = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort());

            HttpClient defaultClient = HttpClient.newHttpClient();
            check(defaultClient.followRedirects() == HttpClient.Redirect.NEVER,
                    "default redirect must be NEVER");
            System.out.println("default = " + defaultClient.followRedirects());

            HttpClient never = create(HttpClient.Redirect.NEVER);
            HttpResponse<String> rNever = never.send(
                    get(root.resolve("/start")),
                    HttpResponse.BodyHandlers.ofString());

            check(rNever.statusCode() == 302
                    && rNever.headers().firstValue("Location")
                            .orElse("").equals("/done")
                    && rNever.previousResponse().isEmpty(),
                    "never must return initial 302");
            System.out.println("NEVER = " + rNever.statusCode()
                    + ", previous = "
                    + rNever.previousResponse().isPresent());

            HttpClient normal = create(HttpClient.Redirect.NORMAL);
            HttpResponse<String> rNormal = normal.send(
                    get(root.resolve("/start")),
                    HttpResponse.BodyHandlers.ofString());

            check(rNormal.statusCode() == 200
                    && rNormal.uri().getPath().equals("/done")
                    && rNormal.body().equals("DONE")
                    && rNormal.previousResponse().isPresent()
                    && rNormal.previousResponse().get().statusCode() == 302,
                    "normal must follow 302");
            System.out.println("NORMAL = " + rNormal.statusCode()
                    + ", path = " + rNormal.uri().getPath()
                    + ", previous = "
                    + rNormal.previousResponse().get().statusCode());

            HttpClient always = create(HttpClient.Redirect.ALWAYS);
            HttpResponse<String> rAlways = always.send(
                    get(root.resolve("/start")),
                    HttpResponse.BodyHandlers.ofString());

            check(rAlways.statusCode() == 200
                    && rAlways.uri().getPath().equals("/done"),
                    "always must follow");
            System.out.println("ALWAYS = " + rAlways.statusCode()
                    + ", path = " + rAlways.uri().getPath());

            HttpRequest post302 = HttpRequest.newBuilder(
                    root.resolve("/post302"))
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofString("payload"))
                    .build();

            HttpResponse<String> r302 = normal.send(
                    post302, HttpResponse.BodyHandlers.ofString());
            check(r302.statusCode() == 200
                    && r302.body().equals("GET:"),
                    "POST with 302 expected GET without payload");
            System.out.println("POST 302 = " + r302.body());

            HttpRequest post307 = HttpRequest.newBuilder(
                    root.resolve("/post307"))
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers.ofString("payload"))
                    .build();

            HttpResponse<String> r307 = normal.send(
                    post307, HttpResponse.BodyHandlers.ofString());
            check(r307.statusCode() == 200
                    && r307.body().equals("POST:payload"),
                    "POST with 307 expected POST and payload");
            System.out.println("POST 307 = " + r307.body());

            check(hits.get() == 5, "start/done requests must be 5");
            System.out.println("get requests = " + hits.get());
            System.out.println("ALL TESTS PASSED");
        } finally {
            server.stop(0);
        }
    }
}
```

Compile and run from the directory containing the file, with JDK 11 or later:

```bash
javac --release 11 --add-modules jdk.httpserver RedirectPolicyDemo.java
java --add-modules jdk.httpserver RedirectPolicyDemo
```

**Verified output when compiled with `--release 11`:**

```text
default = NEVER
NEVER = 302, previous = false
NORMAL = 200, path = /done, previous = 302
ALWAYS = 200, path = /done
POST 302 = GET:
POST 307 = POST:payload
get requests = 5
ALL TESTS PASSED
```

Explanation:

1. `HttpClient.newHttpClient()` has `followRedirects() == NEVER`.
2. `NEVER` preserves `302`, allowing the caller to read `Location`; no previous response is created.
3. `NORMAL` follows the relative Location `/done`, receives `200 DONE`, and `previousResponse()` contains `302`.
4. `ALWAYS` also follows the HTTP → HTTP redirect; the HTTPS → HTTP difference cannot be verified using a plain HTTP server without TLS.
5. With `302`, POST is changed to GET per the Javadoc and the target receives an empty body.
6. With `307`, POST is preserved and the `payload` body reaches the target intact.
7. The `hits` counter measures the number of visits to `/start` and `/done` across the three policies: NEVER has one visit, NORMAL and ALWAYS each have two visits ⇒ total `5`. This is a real response test, not merely string-comparing configuration.

All requests go to `127.0.0.1` and the server uses an OS-assigned port. If the environment restricts opening loopback ports, running the test may be blocked by a sandbox/firewall; do not replace it with a real server containing sensitive data just for an exercise.

## 7. NORMAL, ALWAYS, and security risks

### 7.1. HTTPS → HTTP downgrade

This is the main difference between `NORMAL` and `ALWAYS`:

```text
https://secure.example/path
    |
    | HTTP 302 Location: http://other.example/path
    v
Redirect.NORMAL  : does not automatically follow the HTTP target
Redirect.ALWAYS  : allows considering automatically following the HTTP target
Redirect.NEVER   : returns 302 for the application to decide
```

When automatically following to HTTP, data on the new hop can be observed/altered on the network. If the request carries a token, the URL contains sensitive information, the body contains private data, or authentication data is present, the risk is even more notable.

**Do not assume** every sensitive header will definitely be forwarded or definitely stripped on every redirect. Rules for keeping/dropping headers such as `Authorization`, `Cookie`, or custom headers can depend on the implementation, authentication policy, and redirect target. The application must evaluate and control the **final target**, rather than treating `NORMAL` as the sole solution.

### 7.2. NORMAL does not mean same origin

An origin is essentially defined by `scheme + host + port`. A redirect from `https://api.example.com` to `https://another.example.net` is still HTTPS → HTTPS and therefore **is not blocked by `NORMAL` simply for changing hosts**.

When the initial URL or server response can be externally controlled, redirecting to an internal target, metadata service address, loopback, or private network range can create an **SSRF** risk. Consider `NEVER` and validate redirects yourself with a host/origin allowlist, DNS/IP handling, and a step limit. Comparing the host string once is not enough for all high-risk systems; DNS resolution, proxies, and actual connected addresses also need appropriate controls.

### 7.3. Redirect loops, hop counts, timeouts, and resources

A server can return a loop:

```text
/a → /b → /a → /b ...
```

Do not rely on a fixed maximum redirect count as a **stable contract** across all JDK versions. The HTTP Client has implementation-defined limiting/loop-prevention mechanisms, but the application must still have an appropriate deadline, step logging, and stopping condition.

`HttpClient.Builder.connectTimeout(Duration)` limits the time to **establish a new connection**, not the duration of the entire redirect chain. `HttpRequest.Builder.timeout(Duration)` applies a request limit per the API, but do not use it alone as the total budget policy for a business operation involving multiple manual sends, retries, or custom logic. Manage the total deadline at the application layer if it matters.

**A redirect can cause the client to send additional requests**, so request count, body data volume, HTTP method, and network targets must be part of your security model and resource controls.

## 8. When should each policy be used?

| Need | Recommendation | Why |
| --- | --- | --- |
| API integration requiring exact control over target, method, body, headers | `NEVER` | Caller inspects and approves each redirect |
| Querying public resources with standard redirects while avoiding HTTPS → HTTP | `NORMAL` | Conveniently follows redirects while preventing downgrade |
| Test environment or system with risk-assessed requirement to follow even HTTPS → HTTP | `ALWAYS` | Allows downgrades too, though not a safe default |
| Sending payment POSTs, uploads, or sensitive data | Usually prefer `NEVER` or a very strict policy | Prevents spontaneous redirects to a new target, reducing risk of changing method/target |
| User/external URLs with risk of accessing internal networks | `NEVER` plus origin and network controls | Redirect policy alone is not enough against SSRF |

**These recommendations are not rigid rules:** if a partner API has a 307/308 redirect contract and trusted target scope, `NORMAL` may be reasonable. The decision must be based on business goals and trust boundaries.

## 9. Handling redirects manually with NEVER: mandatory checklist

When you need per-hop control, set `NEVER`, receive the 3xx response, and validate `Location` before creating a new request.

Check at least:

1. Does the status actually belong to the set of redirects to handle (e.g., 301/302/303/307/308)? `304` is not a redirect to another location.
2. Does `Location` exist and parse into a valid URI? If it is a relative URI, resolve it against the current URI.
3. Is `scheme` within `http`/`https` per application policy? Is HTTPS → HTTP forbidden?
4. Is host/port/origin in the allowlist? Does it redirect to loopback, a private network, or an internal zone?
5. Does the hop count exceed the threshold? Is there a loop across URIs?
6. What HTTP method/body changes are required by RFC and service contract? Is the body replayable?
7. Should authentication headers, cookies, tokens, and private information be kept or stripped? Do not forward blindly.
8. Are total duration, intermediate response bodies, and network resources handled properly?
9. Are statuses and redacted URIs logged safely? Do not write sensitive credentials/queries into logs.

**Do not simply do `return client.send(HttpRequest.newBuilder(response.uri().resolve(location)).build(), ...)` for an external Location without validation**. This is a dangerous mistake because it can switch origins or break method/body semantics.

`NEVER` gives you decision control; **it does not automatically make manual code safe**. For production systems needing strong SSRF defense, you must combine network policies, DNS/proxy controls, and actual connected address checks—not just URL string checks.

## 10. Common mistakes

| Mistake/symptom | Cause | Solution |
| --- | --- | --- |
| Client returns 302 instead of final 200 | Default is `Redirect.NEVER` | Choose `NORMAL` if auto-following is desired and security-appropriate |
| Calling `request.followRedirects(...)` fails to compile | Redirect policy is on `HttpClient.Builder`, not Request Builder | Use `HttpClient.newBuilder().followRedirects(...)` |
| Using NORMAL, yet HTTPS → HTTP is not followed | `NORMAL` intentionally blocks downgrade | Keep security; only use `ALWAYS` when the risk has been accepted |
| Assuming NORMAL only follows same host | `NORMAL` only blocks HTTPS → HTTP | Enforce allowlist/origin checks yourself if needed |
| POST after 302 turns into GET | JDK automatically converts POST → GET on 301/302 | Use an appropriate server contract, typically 307/308 if method must be preserved |
| POST 307 fails to resend the body | BodyPublisher is not replayable | Use a replayable source (String/byte[]/fresh stream) |
| Test only checks `statusCode`, unaware of where it redirected | Did not read `uri` or `previousResponse` | Check the final response and intermediate chain |
| Assuming 3xx always has a valid Location | 3xx statuses have varied meanings; header may be absent | Classify status and validate Location |
| Believing ALWAYS guarantees following every 3xx | URI format, limits, and network errors still apply | Handle unfollowed responses and exceptions |
| Following external URL and sending sensitive tokens | Automatic host/transport change can cross trust boundaries | Restrict redirects, validate target, and handle headers carefully |
| Infinite redirect loop or too many hops | Server configured a loop; manual app forgot a limit | Set a hop limit and deadline; detect loops |
| Treating previousResponse body as the full original response | Javadoc specifies `null` for previous response body | Rely only on status/headers/URI of intermediate responses |
| Confusing HTTP/2 with redirect policy | Choosing version does not decide NEVER/NORMAL/ALWAYS | Configure both properties separately on the client |

## 11. Self-check questions

**1.** Create `HttpClient.newHttpClient()` and send a GET to a URL returning `302 Location: /next`. Without changing anything, does the client follow automatically?  
**Answer:** No. The default is `Redirect.NEVER`; the application receives the 302 response.

**2.** Client has `NORMAL`, HTTPS server returns `302 Location: http://example.com/x`. Does the client follow automatically?  
**Answer:** No, because `NORMAL` blocks HTTPS → HTTP.

**3.** Client has `NORMAL`, server `https://a.example` returns `Location: https://b.example`. Is it guaranteed to be blocked for changing hosts?  
**Answer:** No. `NORMAL` is not a same-origin policy; the application must enforce its own target checks if needed.

**4.** Client has `ALWAYS`. Does that guarantee every 3xx will be followed automatically?  
**Answer:** No. It only allows redirects per the policy; status, Location, scheme, and other limits still matter.

**5.** When a POST receives 302 and the client follows automatically, what method does the target request typically use in Java 11?  
**Answer:** `GET`; the Java HTTP Client converts POST to GET for 301/302. If method and body must be preserved, the server should use 307/308 per the API contract.

**6.** How do you know the final response went through a 302 redirect?  
**Answer:** Check `response.uri()`/`response.request()` and `response.previousResponse()`; the intermediate step has status 302, and the body of a previous response is typically `null` per the Javadoc.

**7.** Why can `ofInputStream(() -> sharedStream)` fail when following a 307 redirect?  
**Answer:** Redirection requires replaying the body; `sharedStream` was already consumed on the first attempt. The supplier must create a fresh stream from the start with the same bytes.

**8.** If you want to follow only URLs on trusted domains, should you just use `NORMAL`?  
**Answer:** No. `NORMAL` only blocks downgrades; use `NEVER` and validate Location/allowlist before sending a new request, along with necessary network controls.

## 12. Summary

Java 11 provides three options to configure automatic redirect following at `HttpClient.Builder.followRedirects(...)`:

- **`NEVER`:** **default**, returns the 3xx response for the caller to decide, without automatically sending a follow-up.
- **`NORMAL`:** follows supported redirects, **except HTTPS → HTTP**, suitable for many flows needing convenience while avoiding downgrades.
- **`ALWAYS`:** allows HTTPS → HTTP as well; requires understanding the security risks.

When following redirects, also check **status code, Location, HTTP method/body**, `BodyPublisher` replayability, and the actual response via `uri()`/`previousResponse()`. **No policy automatically guarantees same-origin, SSRF protection, or safe repeatability of a POST.**

### Official documentation

- [Java SE 11 — HttpClient.Redirect: NEVER, NORMAL, ALWAYS and converting POST 301/302 to GET](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html)
- [Java SE 11 — HttpClient.Builder.followRedirects, default NEVER](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html)
- [Java SE 11 — HttpResponse.uri, request, previousResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html)
- [Java SE 11 — HttpRequest.BodyPublisher and replayability](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html)
- [Java SE 25 — HttpClient.Redirect, current API](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html)
- [RFC 9110 — HTTP Semantics, section 15.4: Redirection 3xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4)
