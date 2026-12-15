# HttpResponse.previousResponse() and Redirect Chains — HTTP Configuration in Java 11+

> **Goal:** Understand how the Java HTTP Client tracks **intermediate responses** during automatic HTTP redirection, traverse the `HttpResponse.previousResponse()` chain from the final response back to earlier steps, and choose a safe `HttpClient.Redirect` policy. The APIs demonstrated were introduced in **Java 11** and remain supported in modern JDKs.

## 1. What will you be able to do after this lesson?

1. Distinguish the **initial request**, intermediate `3xx` responses, and the **final response**.
2. Explain the `Optional<HttpResponse<T>>` return type of `previousResponse()` and when it is empty.
3. Configure `Redirect.NEVER`, `Redirect.NORMAL`, and `Redirect.ALWAYS` appropriately; know that **Java 11 defaults to `NEVER`**.
4. Traverse the response chain in the correct order and distinguish `response.uri()`, `response.request().uri()`, and `Location`.
5. Understand why `body()` of a response obtained **via `previousResponse()`** is **`null`**, even when the final response has a `String` or `byte[]`.
6. Run a local test program with a `302 → 301 → 200` chain to observe actual results.
7. Understand the difference between `302` (POST can convert to GET) and `307` (preserves method and body) with a second test program.
8. Know when to **manually validate redirect targets** to prevent SSRF, credential leakage, HTTPS downgrades, loops, or overly long chains.
9. Design error handling, timeouts, and tests compatible with Java 11 without relying on deprecated APIs.

## 2. Redirects, intermediate responses, and the final response

A server may return a `3xx` status and a `Location` header indicating that the resource should be accessed at another URI. For example:

~~~text
GET /start HTTP/1.1
             |
             v
HTTP/1.1 302 Found
Location: /middle
             |
             v
GET /middle HTTP/1.1
             |
             v
HTTP/1.1 301 Moved Permanently
Location: /final
             |
             v
GET /final HTTP/1.1
             |
             v
HTTP/1.1 200 OK
body: finished
~~~

Here there are three HTTP exchanges:

- **Step 1:** `/start` returns `302` and suggests redirecting to `/middle`.
- **Step 2:** `/middle` returns `301` and suggests redirecting onward to `/final`.
- **Step 3:** `/final` returns `200` with body `finished`.

If the client is **configured to follow redirects automatically**, the `send(...)` call can directly return the final `200` response. The intermediate responses do not disappear: they can be accessed through `previousResponse()`.

If the client **does not follow redirects**, the `send(...)` call returns the initial `302` response. In that case `previousResponse()` is normally empty because the client did not issue a follow-up request from that redirect.

### Shape of the previousResponse chain

~~~text
result:       200 /final, body = "finished"
    |
    | previousResponse()
    v
intermediate: 301 /middle, body = null
    |
    | previousResponse()
    v
intermediate: 302 /start, body = null
    |
    | previousResponse()
    v
Optional.empty()
~~~

**The traversal direction is from end to beginning**, not from `/start` to `/final`. To display them in chronological order, you must collect the nodes and reverse the list.

**Important note:** According to the Java 11 Javadoc, an intermediate response can appear due to **redirection or authentication**. Therefore, the name `previousResponse` does not mean every preceding node must be `3xx`. To treat a node as a "redirect hop", check `statusCode()` and the relevant headers/policy.

## 3. Configuring the redirect policy on HttpClient

Java 11 uses the `HttpClient.Redirect` enum, configured when building the client:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

This is an **illustrative snippet inside a method**; imports for `HttpClient` and `Duration` are required. Once created, a client has fixed configuration; you can reuse it across many requests. The redirect policy is set **on the client**, not on individual `HttpRequest.Builder` instances.

### Three policies still applicable on modern JDKs

| Policy | Meaning | Typical use |
| --- | --- | --- |
| `HttpClient.Redirect.NEVER` | **Do not automatically** redirect to Location | Need to inspect/validate each target or handle 3xx manually |
| `HttpClient.Redirect.NORMAL` | Follow normal redirects **except HTTPS → HTTP** | Requests to trusted sources where automatic TLS downgrade must be avoided |
| `HttpClient.Redirect.ALWAYS` | Allow automatically following redirects, including potential HTTPS → HTTP downgrade | Consider only with a specific security policy; not a safe default choice |

**Default:** `HttpClient.newHttpClient()` corresponds to a client with default settings, including `Redirect.NEVER`. Likewise, `HttpClient.newBuilder().build()` defaults to `NEVER` if `followRedirects` is not called. To follow redirects automatically, you must configure it explicitly.

You can read back the policy:

~~~java
System.out.println(client.followRedirects());
~~~

For a client configured with `NORMAL`, this line prints `NORMAL`; for a default client, it prints `NEVER`.

### Why does NORMAL not mean "completely safe"?

`NORMAL` only specifies not automatically switching from HTTPS to HTTP. It does **not** replace checking the host, port, DNS, internal network addresses, data-sending permissions, or credential-sharing rules. An HTTPS redirect to a **different HTTPS host** can still take the application to an unintended target if external URLs are trusted blindly.

`ALWAYS` does not mean the client ignores all protocol rules; it only indicates the redirect option in the API. For requests carrying tokens, cookies, or sensitive data, never treat `ALWAYS` as a "fast, convenient, and risk-free" option.

### Configuring without writing a manual retry loop

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/start"))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**Illustrative code**, not a complete program; imports, exception handling, and a real endpoint are required. If the server provides an eligible redirect, the client handles the intermediate steps automatically and can return the final response; however, there is **no** guarantee that `example.com` actually serves those paths.

## 4. The previousResponse() API: what does the Optional hold?

Java 11 signature:

~~~java
Optional<HttpResponse<T>> previousResponse();
~~~

`T` is the body type of `HttpResponse<T>`, determined by the `BodyHandler<T>` at send time. The method returns:

- **`Optional.empty()`** if no intermediate response was received in this response's history.
- **`Optional.of(previous)`** if there is an intermediate response directly preceding the current node.
- Each `previous` has its own `previousResponse()`, forming a linked chain.
- Intermediate nodes can relate to redirection or authentication, not necessarily only `301`/`302` statuses.

Example of reading one step:

~~~java
Optional<HttpResponse<String>> previous =
        response.previousResponse();

if (previous.isPresent()) {
    HttpResponse<String> hop = previous.get();
    System.out.println(hop.statusCode());
    System.out.println(hop.uri());
}
~~~

This is an **illustrative snippet inside a method** with `response` of type `HttpResponse<String>`. An `Optional` import is required. Do not call `previous.get()` when `isPresent() == false`; that throws `NoSuchElementException`.

### 4.1. The body of an intermediate response is null

The Java 11 Javadoc of `HttpResponse.body()` explicitly states: **if this response was returned by `previousResponse()`, `body()` returns `null`**.

~~~java
HttpResponse<String> hop = response
        .previousResponse()
        .orElseThrow();

System.out.println(hop.body() == null);  // true
~~~

Illustrative code assuming the chain has an intermediate response. It does **not** mean the server sent no body in a redirect response; it only states that the intermediate `HttpResponse` does not retain the body for you to access.

Do not confuse:

- `body() == null` on an **intermediate response** from `previousResponse`: API behavior.
- `body() == null` on the final response using `BodyHandlers.discarding()`: because you chose type `Void` and discarded the body.
- Empty body `""` on the final response using `BodyHandlers.ofString()`: a `String` of length 0, **not the same as null**.
- Final response receiving `204 No Content`: no body per HTTP semantics; the handler determines the value type received.

### 4.2. Metadata still readable from an intermediate response

| Property | Meaning on a node |
| --- | --- |
| `statusCode()` | Status of **that response itself**: could be `301`, `302`, `401`, etc. |
| `uri()` | The URI **that received the response** at that step |
| `request()` | The `HttpRequest` corresponding to that step, which may **differ from the initial request** |
| `headers()` | The response headers of that step itself, which may include `Location` |
| `version()` | The actual HTTP version of that step |
| `previousResponse()` | Optional holding the even earlier node |
| `body()` | **null** if the node was obtained from `previousResponse()` |

**Example:** For the chain `/start → /middle → /final`, the final response has `uri().getPath() == "/final"`, node `previous1` has `uri().getPath() == "/middle"`, and node `previous2` has `uri().getPath() == "/start"`.

### 4.3. Distinguishing response.uri(), request().uri(), and Location

- `response.uri()` is the URI **that received the response at the node under inspection**.
- `response.request().uri()` is the corresponding request URI, which may have changed due to redirects compared to the request object initially constructed.
- `response.headers().firstValue("Location")` is the **header value provided by the server**. It may be a relative path, an absolute URL, or absent; it does not by itself mean the client followed that URL.
- `request.uri()` of the initial request still reflects the original target; **do not use it in place of the final URI** after the client follows redirects automatically.

A relative Location such as `/middle` can be resolved into the next target against the URI at the response step, for example:

~~~java
URI next = currentResponse.uri().resolve(
        currentResponse.headers()
                .firstValue("Location")
                .orElseThrow());
~~~

**Illustrative code**, does not automatically send a follow-up request. You must inspect the Location value, scheme, host, port, and application policy before actually accessing it; `URI.resolve` only performs URI resolution, **not** security validation. If Location is missing, `orElseThrow()` throws an exception.

## 5. Runnable program: 302 → 301 → 200 chain

This program uses an HTTP server **on loopback** (`127.0.0.1`), with an OS-chosen port. No Internet, DNS, or accounts are required. It tests two clients:

1. The **default `NEVER`** client receives `302` at `/start` and does not proceed further.
2. The `NORMAL` client automatically follows `/start → /middle → /final`, returns `200`, and then traverses the `previousResponse()` chain.

Create file **`RedirectChainDemo.java`**:

~~~java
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
import java.time.Duration;

public class RedirectChainDemo {

    private static void redirect(
            HttpExchange exchange, int status, String location)
            throws IOException {

        exchange.getResponseHeaders().set("Location", location);
        exchange.sendResponseHeaders(status, -1);
        exchange.close();
    }

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/start",
                exchange -> redirect(exchange, 302, "/middle"));
        server.createContext("/middle",
                exchange -> redirect(exchange, 301, "/final"));

        server.createContext("/final", exchange -> {
            try {
                byte[] bytes = "finished".getBytes(
                        StandardCharsets.UTF_8);

                exchange.sendResponseHeaders(200, bytes.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(bytes);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(base + "/start"))
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            // Redirect not configured => defaults to NEVER.
            HttpClient noFollow = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .build();

            HttpResponse<String> direct = noFollow.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "default.policy=" + noFollow.followRedirects());
            System.out.println(
                    "direct.status=" + direct.statusCode());
            System.out.println(
                    "direct.uri=" + direct.uri().getPath());
            System.out.println(
                    "direct.location=" + direct.headers()
                            .firstValue("Location")
                            .orElse("(none)"));
            System.out.println(
                    "direct.hasPrevious="
                            + direct.previousResponse().isPresent());

            // NORMAL allows the http -> http redirects
            // of this local fixture.
            HttpClient follow = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();

            HttpResponse<String> result = follow.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            System.out.println(
                    "final.status=" + result.statusCode());
            System.out.println(
                    "final.uri=" + result.uri().getPath());
            System.out.println(
                    "final.request="
                            + result.request().uri().getPath());
            System.out.println(
                    "final.body=" + result.body());

            // Walk backward: from final response to previous hops.
            HttpResponse<String> node = result;
            int hop = 0;

            while (node.previousResponse().isPresent()) {
                node = node.previousResponse().get();
                hop++;

                System.out.println(
                        "previous" + hop
                                + "=" + node.statusCode()
                                + ":" + node.uri().getPath()
                                + ":bodyIsNull="
                                + (node.body() == null));
            }

            System.out.println("previous.count=" + hop);
        } finally {
            server.stop(0);
        }
    }
}
~~~

### How to run

Use a full JDK that includes the `jdk.httpserver` module:

~~~bash
javac --add-modules jdk.httpserver RedirectChainDemo.java
java --add-modules jdk.httpserver RedirectChainDemo
~~~

The client code belongs to the Java SE module `java.net.http`; `com.sun.net.httpserver.HttpServer` belongs to the JDK module `jdk.httpserver` and is **only used to stand up a test server**. The program is compatible with Java 11 and modern JDKs supporting these modules.

**Stdout verified by actual execution on JDK:**

~~~text
default.policy=NEVER
direct.status=302
direct.uri=/start
direct.location=/middle
direct.hasPrevious=false
final.status=200
final.uri=/final
final.request=/final
final.body=finished
previous1=301:/middle:bodyIsNull=true
previous2=302:/start:bodyIsNull=true
previous.count=2
~~~

### Analysis of why the output is correct

1. `noFollow.followRedirects()` returns `NEVER` because the client has no `followRedirects(...)`. `direct` immediately receives the `302` response with header `Location: /middle` and an empty `previousResponse()`.
2. The first request has URI `/start`. The `follow` client is set to `NORMAL`, so it automatically handles `302` to `/middle` and then `301` to `/final`.
3. `result.statusCode() == 200` and `result.body() == "finished"` because the server's final response at `/final` contains those UTF-8 bytes.
4. `result.uri().getPath()` and `result.request().uri().getPath()` are both `/final` in this case. Do not treat them as the initial URI.
5. `previousResponse()` on `200` returns the **most recent** node `301 /middle`; calling `previousResponse()` again on that node reaches `302 /start`.
6. The intermediate nodes read via `previousResponse()` have `body() == null` **by API contract**, so the two `bodyIsNull=true` lines do not indicate whether they did or did not have a body on the wire.
7. There are **two** intermediate responses, so `previous.count=2`. The final `200` is not counted as a "previous" hop.
8. Only the **path** is printed, not the dynamic port, so stdout is deterministically reproducible even if the OS chooses different ports.

**Practical takeaway:** if you only read `result.statusCode()`, you will see `200` and miss that the request passed through `302` and `301`. `previousResponse()` helps record that path, though it does not store intermediate bodies.

## 6. Traversing the chain backward and chronologically

### 6.1. Walking backward from the final response

Because each node only holds an `Optional` of its immediately preceding node, you can walk it as follows:

~~~java
HttpResponse<String> node = response;
while (node.previousResponse().isPresent()) {
    node = node.previousResponse().get();
    System.out.println(node.statusCode() + " " + node.uri());
}
~~~

**Illustrative snippet**, given an existing `response`. For the demo chain, the output will be `301 /middle` and then `302 /start` (considering only the path portion).

Or avoid calling `previousResponse()` twice per step:

~~~java
Optional<HttpResponse<String>> previous =
        response.previousResponse();

while (previous.isPresent()) {
    HttpResponse<String> node = previous.get();
    System.out.println(node.statusCode());
    previous = node.previousResponse();
}
~~~

The snippet above requires importing `java.util.Optional`. It avoids calling `Optional.get()` when the Optional is empty.

### 6.2. Reconstructing the order in which redirects occurred

If you need to report `302 /start → 301 /middle → 200 /final`, collect the nodes and reverse the list:

~~~java
List<HttpResponse<String>> history = new ArrayList<>();
HttpResponse<String> current = response;

history.add(current);
while (current.previousResponse().isPresent()) {
    current = current.previousResponse().get();
    history.add(current);
}

Collections.reverse(history);

for (HttpResponse<String> item : history) {
    System.out.println(
            item.statusCode() + " " + item.uri().getPath());
}
~~~

This is an **illustrative snippet inside a method**, requiring imports for `List`, `ArrayList`, `Collections`; `response` comes from a completed `send`/`sendAsync` call. With the three-step demo, meaning of the output:

~~~text
302 /start
301 /middle
200 /final
~~~

The last element is the **final response**, while earlier elements are intermediate responses. When analyzing auth/redirects, label each node by status and do not assume every node in the history is a redirect.

### 6.3. Limiting history length when displaying/logging

In production display code, do not assume the history chain is infinite or guaranteed to be below a fixed number. The HTTP library has mechanisms for handling redirect following, but actual thresholds/behaviors can depend on the JDK version and configuration. When building a logger, parser, or manual redirect handler, set an appropriate cap:

~~~java
int maxHistoryToShow = 20; // Display limit, not a JDK constant.
int count = 0;
HttpResponse<String> current = response;

while (current.previousResponse().isPresent()
        && count < maxHistoryToShow) {
    current = current.previousResponse().get();
    count++;
    // Record redacted metadata; do not log sensitive tokens.
}
~~~

This is **illustrative code**. `20` is just an application-chosen cap for logging, **not the maximum redirect count guaranteed by Java 11**.

## 7. Location header: relative URIs, absolute URIs, and manual handling

The `Location` header can be:

- An absolute path on the same host, e.g., `/middle`.
- A relative path, e.g., `../next`.
- An absolute URI, e.g., `https://other.example/path`.
- Missing or invalid, depending on the server response.

Do not confuse `Location` with `response.uri()`: one is the **proposed target**, the other is the **actual response source**.

If you want to **validate each step yourself**, use a client with `Redirect.NEVER` so the application inspects the status and Location itself:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpResponse<Void> response = client.send(
        request,
        HttpResponse.BodyHandlers.discarding());

int status = response.statusCode();

if (status == 301 || status == 302
        || status == 303 || status == 307 || status == 308) {
    String location = response.headers()
            .firstValue("Location")
            .orElseThrow(() -> new IllegalStateException(
                    "Redirect response without Location"));

    URI candidate = response.uri().resolve(location);

    // Validate candidate against security policy
    // (scheme, host, port, destination network, permissions, hop limit, ...)
    // before deciding whether to build the next request.
}
~~~

**Illustrative code, not a standalone program.** `client`, `request`, `URI`, and `IOException`/`InterruptedException` handling must be in scope; this snippet deliberately **does not send the follow-up** until proper validation is performed.

### Why not just take Location and call send immediately?

1. **Location can redirect to a different host.** If you blindly copy `Authorization`, API keys, cookies, or sensitive bodies from the original request to the new host, you can leak secrets.
2. **Location can point to an internal/loopback address.** In a server-side app, redirects can open an SSRF vector if the target is not controlled.
3. **HTTPS → HTTP is a security downgrade.** `Redirect.NORMAL` avoids following this automatically; a hand-written loop must enforce the equivalent policy.
4. **Location can be malformed or missing.** `URI.resolve`/`URI.create` can throw an exception; the application must handle and reject it properly.
5. **The number of redirect steps must be bounded.** A server can produce a loop `/a → /b → /a` or a very long chain. Never loop infinitely in manual code.
6. **HTTP method and body can change.** Do not simply resend a POST to every target using the same body publisher.

If manual redirects are needed, design **a redirect coordinator with explicit policies**, limits, deadlines, validation, and idempotency handling. Do not use a generic loop that copies every header and body to Location.

## 8. Redirects with POST: 301/302 differ from 307/308

This section is critical when requests have side effects such as creating orders or writing data.

Per the Java 11 Javadoc behavior of `HttpClient.Redirect`:

- With **`301` and `302`**, a `POST` request on automatic redirect is **converted to `GET`**.
- With **`307 Temporary Redirect` and `308 Permanent Redirect`**, redirect semantics **preserve the method** and request body; when resending, the BodyPublisher must support appropriate replay.
- With **`303 See Other`**, the client generally switches to GET per the semantics of viewing another resource, subject to method/implementation differences; do not rely on 303 as a rule for preserving a POST body.
- Therefore, **do not infer from the final URI** that the server received the same method and payload as the initial request.
- When data cannot be replayed (a one-shot stream), redirection may fail or not behave as expected; design a replayable BodyPublisher when required by the contract.

### Empirical verification with a method-reflecting server

The following program creates `/redirect302` and `/redirect307`, both redirecting to `/reflect`. The `/reflect` endpoint returns the string **method:body-byte-count** received.

Create file **`RedirectMethodDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;

import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class RedirectMethodDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/redirect302", exchange -> {
            exchange.getResponseHeaders()
                    .set("Location", "/reflect");
            exchange.sendResponseHeaders(302, -1);
            exchange.close();
        });

        server.createContext("/redirect307", exchange -> {
            exchange.getResponseHeaders()
                    .set("Location", "/reflect");
            exchange.sendResponseHeaders(307, -1);
            exchange.close();
        });

        server.createContext("/reflect", exchange -> {
            try {
                // Input in this fixture is test-generated only, 3 bytes long.
                byte[] received =
                        exchange.getRequestBody().readAllBytes();

                byte[] result = (
                        exchange.getRequestMethod()
                        + ":" + received.length
                ).getBytes(StandardCharsets.UTF_8);

                exchange.sendResponseHeaders(200, result.length);

                try (var out = exchange.getResponseBody()) {
                    out.write(result);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            HttpClient client = HttpClient.newBuilder()
                    .version(HttpClient.Version.HTTP_1_1)
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();

            for (int status : new int[] {302, 307}) {
                HttpRequest request = HttpRequest.newBuilder(
                        URI.create(base + "/redirect" + status))
                        .timeout(Duration.ofSeconds(5))
                        .POST(HttpRequest.BodyPublishers
                                .ofString("abc"))
                        .build();

                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8));

                System.out.println(
                        "redirect" + status + ".final="
                        + response.body());

                System.out.println(
                        "redirect" + status + ".previous="
                        + response.previousResponse()
                                .orElseThrow()
                                .statusCode());
            }
        } finally {
            server.stop(0);
        }
    }
}
~~~

Run on JDK 11+:

~~~bash
javac --add-modules jdk.httpserver RedirectMethodDemo.java
java --add-modules jdk.httpserver RedirectMethodDemo
~~~

**Stdout verified by actual execution:**

~~~text
redirect302.final=GET:0
redirect302.previous=302
redirect307.final=POST:3
redirect307.previous=307
~~~

### Explanation

- With status `302`, `HttpClient.Redirect.NORMAL` creates a redirected request to `/reflect` using the **GET** method, without sending the original three body bytes. The server prints `GET:0`.
- With status `307`, the **POST** method and body `abc` are preserved in this fixture. The server prints `POST:3`.
- The final response of both requests is status `200` from `/reflect`. Its `previousResponse()` is the intermediate node holding `302` or `307` respectively.
- This code **does not claim** every stream BodyPublisher can be replayed: it uses `BodyPublishers.ofString("abc")`, suitable for a small, reusable body example.
- `exchange.getRequestBody().readAllBytes()` appears only in a **local test server receiving a self-generated 3-byte body**. A production server receiving untrusted input must bound byte counts rather than reading unbounded data into RAM.
- If the business operation is transferring money or placing orders, redirecting a POST can affect correctness, data-sending authorization, and duplicate handling. Check the server contract instead of relying solely on the final status.

## 9. previousResponse() with authentication and proxies

The `HttpResponse.previousResponse()` Javadoc defines that an intermediate response may come from **redirection or authentication**.

Conceptual example:

~~~text
Request without suitable authentication credentials
        |
        v
HTTP 401 Unauthorized (challenge)
        |
        v
Authenticator / client auth mechanism handles it
        |
        v
Request with suitable authentication
        |
        v
HTTP 200 OK
~~~

This is a **scenario diagram**, not a claim that every 401 is automatically recovered by the client. Automatic authentication handling depends on `Authenticator`, client configuration, server, proxy, and auth type.

Things you should not assume:

- Having `previousResponse()` means **a redirect definitely occurred**. It can also reflect an authentication exchange.
- Having no `previousResponse()` means **the server never sent 3xx/401**. For instance, with `Redirect.NEVER`, a direct `302` response can have an empty `previousResponse()`.
- Every `401`/`407` status automatically triggers an additional request. That depends on the auth mechanism and actual configuration.
- You can recover the full **error/challenge body** from an intermediate node. Per the API contract, `body()` on a node from `previousResponse()` is `null`.
- The `Location` header of an intermediate response can be logged verbatim without checking. Redirect URLs can contain sensitive queries; redaction is required if logged.

If your primary goal is diagnosing HTTP authentication, use integration tests with controlled realms/credentials, and strictly avoid putting real tokens into logs or lesson documentation.

## 10. send, sendAsync results, and when the chain is received

Using `HttpClient.send(...)`:

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

Optional<HttpResponse<String>> previous =
        response.previousResponse();
~~~

Using `HttpClient.sendAsync(...)`:

~~~java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

CompletableFuture<Integer> previousCount = future.thenApply(r -> {
    int count = 0;
    while (r.previousResponse().isPresent()) {
        r = r.previousResponse().get();
        count++;
    }
    return count;
});
~~~

Both snippets above are **illustrative inside a method**, requiring `client`, `request`, imports, and appropriate exception handling.

- The `followRedirects` policy is configured on the **same HttpClient**, so it applies to both `send` and `sendAsync`.
- `send` returns a response or throws an exception after waiting; `sendAsync` returns a `CompletableFuture<HttpResponse<T>>`. Once the Future completes normally, you can traverse `previousResponse()` in the same way.
- HTTP statuses `301`, `302`, or `404` do not automatically become exceptions just because they are not 2xx. If a redirect is blocked by policy, the client can return the 3xx response directly; the application checks `statusCode()` itself.
- If the network or response processing fails, `send` can throw `IOException` or `InterruptedException`; `sendAsync` can complete the Future exceptionally. **There is not always a final response to traverse the chain.**
- With `ofString`/`ofByteArray` handlers, the final body is accumulated before the Future completes normally. With `ofInputStream`, the Future may complete as soon as headers arrive, and the caller must read/close the stream of the **final** response; intermediate bodies remain `null`.

### Do not automatically treat a 404 status after a redirect as "success"

Suppose:

~~~text
GET /old -> 301 Location: /new -> 404 Not Found
~~~

When the client follows the redirect, `response.statusCode() == 404` and `previousResponse()` may contain `301`. The fact that redirection occurred **does not guarantee** that the final target is valid or that the operation succeeded. Check both the final status and the final URI.

## 11. Security when automatically following redirects

This is where redirect configuration directly affects data access.

### 11.1. Origin change is a trust boundary

An origin is typically distinguished by scheme, hostname, and port. A redirect can move a request from:

~~~text
https://api.example.com/private
             |
             v
https://other.example/collect
~~~

Even if it remains HTTPS, the new target belongs to another party or a different trust boundary.

- Do not **automatically copy** `Authorization`, API keys, manual cookies, or sensitive bodies to a new origin without checking policy.
- Use the client's auth/cookie management features per their contract, but do not treat the implementation as an application-side URL validator acting on your behalf.
- When a request carries secrets, you can choose `Redirect.NEVER` to inspect the status/Location and decide yourself whether to follow.
- Avoid writing full redirect URLs to logs when sensitive query parameters may be present.

### 11.2. HTTPS downgrade

~~~text
https://secure.example/path
             |
             v
http://insecure.example/path
~~~

Java 11's `Redirect.NORMAL` does **not** automatically redirect from HTTPS to HTTP. `Redirect.ALWAYS` allows a broader redirect policy, including this transition, but that does **not** mean you should enable it in applications carrying sensitive data.

Do not disable TLS certificate validation just to "make redirects work". With HTTPS, proper certificate/host validation must still be maintained.

### 11.3. SSRF and internal networks

In a web server/worker capable of calling user-supplied URLs, redirects can be an avenue to access:

- `127.0.0.1` or other loopback addresses;
- private network addresses or internal services;
- infrastructure metadata endpoints;
- ports outside the intended business scope.

**Do not validate only the initial URL and then allow auto redirects anywhere.** DNS resolution, address changes over time, and host switches make simple hostname string checks insufficient. SSRF protections must be enforced at the URL layer and at the appropriate **network egress boundary**. Some systems also need to lock down proxies, DNS, and allowed destination address/port ranges.

### 11.4. Loops and excessive hops

Example:

~~~text
/a --302--> /b --302--> /a --302--> ...
~~~

The client may have implementation-specific ways to limit/terminate redirects. **Do not hard-code a maximum hop count as a portable Java 11 guarantee** if the API does not document it. If you implement redirects manually, always include:

- A maximum hop count (application policy);
- An overall deadline and per-request timeout;
- Validation of target URIs;
- Method and body change policies;
- Source/target checks at every step;
- Loop or repeated-URL detection.

Never write a `while(true)` loop following Location without a termination condition.

### 11.5. POST and idempotency

For requests with side effects, timeout/redirect/cancellation **does not prove the server has not already processed the request**. If the application creates orders, transfers funds, or writes to a database, retries must rely on a suitable idempotency contract (such as an idempotency key or safe endpoint semantics). A redirect that changes the method, such as `302 POST → GET`, should especially be tested against the actual API.

## 12. Timeouts, errors, and handling redirected responses

### 12.1. Client and request timeouts

~~~java
HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NORMAL)
        .build();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(10))
        .GET()
        .build();
~~~

**Illustrative snippet** with an existing `uri`. `connectTimeout` only limits the time to establish a new connection; `request.timeout` manages the request time limit per the API. There is no guarantee that each hop gets a completely separate full timeout budget independent of your business deadline. For complex systems, add an application-managed **overall deadline**.

### 12.2. Exceptions are not the same as HTTP statuses

| Situation | Typical outcome | What to do |
| --- | --- | --- |
| Server returns 301/302 and client is `NEVER` | `HttpResponse` with 3xx status | Read `Location` and decide manually |
| Server returns 301/302 and client is `NORMAL` | May follow redirect, return final response | Check final URI/status and history |
| Server returns 404 at final destination | `HttpResponse` with status 404 | Handle business error; optionally inspect previousResponse |
| DNS/TCP/TLS failure | `IOException` or subclass with `send` | Handle I/O, log appropriately |
| Request timeout exceeded | `HttpTimeoutException`/subclass | Stop/cancel per policy; do not assume server did not process |
| Thread waiting on `send` interrupted | `InterruptedException` | Propagate or restore interrupt flag and exit |
| `sendAsync` encounters error | Future completes exceptionally | `handle`/`exceptionally`/`whenComplete` or pass Future to caller |
| Bad Location during manual resolve | URI exception or application validation error | Reject redirect; do not send to arbitrary target |

### 12.3. Inspect the final status before analyzing the chain

~~~java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

int code = response.statusCode();

if (code >= 200 && code < 300) {
    // Evaluate body per API contract.
} else if (code >= 300 && code < 400) {
    // May be an unfollowed redirect, or another 3xx.
    // Check Location / application policy.
} else {
    // 4xx, 5xx, or other code: handle per API.
}
~~~

This is an **illustrative code snippet**. Do not automatically assume "has previousResponse" means success, or "no previousResponse" means failure.

### 12.4. Intermediate response bodies cannot be used to debug content

If the server returns an HTML "Moved Permanently" page on a `301` step, that HTML content is **not in `previous.body()`** because the API returns `null` on intermediate nodes. When you need to diagnose the server message returned during a redirect, send the request using a `Redirect.NEVER` client and choose an appropriate `BodyHandler` for the **direct response**, with byte limits and security checks.

Do not attempt `previous.body().toString()`: that can cause a `NullPointerException`.

## 13. Designing a test matrix

The test suite should separate **redirect policy**, **history shape**, and **request semantics**.

| Test case | Expectation |
| --- | --- |
| `NEVER`, response `302 Location: /next` | Receives `302` directly; `previousResponse()` is empty |
| `NORMAL`, `302 /start → 301 /middle → 200 /final` | Final response `200`, URI `/final`, two nodes `301` then `302` when walking backward |
| Single redirect | `previousResponse()` has one node; that node's `previousResponse()` is empty |
| No redirect | `previousResponse()` is empty |
| Relative `Location` | Next URI resolves properly against the current step's URI |
| Absolute `Location`, different host | Handled by the application's security/allowlist policy |
| HTTPS → HTTP with `NORMAL` | Does not automatically follow downgrade |
| HTTP → HTTPS with `NORMAL` | May follow if contract/conditions permit |
| POST receives `302` and target reflects method | In demo, target receives `GET`, payload not kept |
| POST receives `307` and target reflects method | In demo, target receives `POST` and 3 body bytes |
| Final target returns `404` | Final response status `404`; history may still contain redirect hops |
| Intermediate node obtained via `previousResponse()` | `body() == null`; status/headers/URI still present |
| `sendAsync` with redirect | When Future succeeds, contains the corresponding chain |
| Redirect loop | Does not hang indefinitely; verify limit/deadline/termination behavior on target client |
| 401/407 with authentication | History may contain authentication intermediate, not automatically a redirect |
| Missing or malformed `Location` | Does not follow blindly; handles per API/policy |
| Timeout / network error | Do not assume a final HttpResponse exists to read previousResponse |

### 13.1. Tests with assertions, not just console prints

For the main demo:

~~~java
if (direct.statusCode() != 302
        || direct.previousResponse().isPresent()) {
    throw new AssertionError("NEVER policy incorrect");
}

if (result.statusCode() != 200
        || !"/final".equals(result.uri().getPath())) {
    throw new AssertionError("Final redirect response incorrect");
}

HttpResponse<String> previous = result.previousResponse()
        .orElseThrow();

if (previous.statusCode() != 301
        || previous.body() != null) {
    throw new AssertionError("Intermediate response incorrect");
}
~~~

**Illustrative snippet**, where variables `direct` and `result` are the results in `RedirectChainDemo`. Assertions can be placed right after the calls so tests detect mismatches automatically rather than relying solely on reading stdout.

### 13.2. Why use a loopback server?

- No dependence on the Internet, DNS, proxies, or real websites;
- Exact `Location`/status can be defined for each step;
- Not affected by provider changes to endpoint implementations;
- Does not put credentials, tokens, or private URLs into logs;
- Allows testing redirect loops, methods, and bodies in an isolated fixture.

If using JUnit, you can replace `System.out.println` with `assertEquals`, `assertTrue`, `assertFalse` and start/clean up the server in setup/teardown. JUnit is an **external test library outside Java SE**, so proper dependency configuration is needed; the two programs `RedirectChainDemo` and `RedirectMethodDemo` in this lesson **do not require JUnit**.

## 14. Common mistakes

| Misconception | Why is it wrong? | Right approach |
| --- | --- | --- |
| "Java HttpClient always follows redirects automatically." | Default is `Redirect.NEVER` | Enable `NORMAL`/`ALWAYS` intentionally |
| "`previousResponse()` is a list." | It returns `Optional<HttpResponse<T>>` | Walk links backward node by node |
| "`previousResponse()` returns the first redirect." | It returns the **most recent** intermediate | Walk backward or reverse the list |
| "Previous nodes always have a `String` body like the final node." | The API returns `null` for nodes from `previousResponse` | Read status/headers/URI; do not dereference body |
| "Having history means a redirect definitely occurred." | Authentication also creates intermediate responses | Check status and context |
| "`response.uri()` is always the initial URI." | Auto redirect can change the final URI | Distinguish original `request.uri()` from `response.uri()` |
| "The Location header is the URI currently being returned." | Location proposes the **next URI** | Read `response.uri()` for the source, resolve Location when needed |
| "Every 3xx must be followed automatically." | Some 3xx are unsuitable to follow or blocked by policy | Decide based on API, status, and policy |
| "`NORMAL` is safe for any URL." | It mainly avoids HTTPS → HTTP, not all SSRF | Check host/port/egress and trust boundaries |
| "`ALWAYS` should be the default mode." | Allows broader redirects, including potential HTTPS downgrade | Choose based on policy and risk |
| "POST to 302 always stays POST." | JDK HTTP Client converts POST→GET on 301/302 | Test method/body behavior per status |
| "POST to 307 behaves like 302." | 307 has semantics preserving method/body | Ensure the publisher can replay when needed |
| "Once redirected, the final status is guaranteed to be 200." | The final target can return 404/500 | Check final `statusCode()` |
| "`previous.body() == null` means the server sent no body." | Intermediate bodies are not retained by the API | Do not infer raw wire bytes from null |
| "A redirect loop can loop forever in custom code." | Having no hop limit is a design bug | Add a limit, visited-set/deadline |
| "All Locations/Authorizations can be logged." | Easily leaks sensitive URLs/tokens/queries | Redact and limit logging |
| "A successful URI.parse is enough to stop SSRF." | Redirects/DNS/network can change the actual target | Enforce policies across multiple layers |
| "If the client returns a response, both network and business succeeded." | HTTP 4xx/5xx are still valid responses | Handle status codes and errors separately |

## 15. Practical checklist

- [ ] Clearly know whether the client uses `NEVER`, `NORMAL`, or `ALWAYS`; do not assume the default follows redirects.
- [ ] Distinguish the initial URI, the current response URI, and the proposed Location for the next step.
- [ ] Code traversing `previousResponse()` handles `Optional` safely; never call `get` when empty.
- [ ] When chronological order is needed, walk backward then reverse the list; do not mislabel hop order.
- [ ] Do not read body on intermediate responses, since `body() == null` per the Javadoc.
- [ ] Check the final HTTP status, even after passing through redirects.
- [ ] Check policy conditions if Location switches host/origin or downgrades HTTPS.
- [ ] Do not copy sensitive credentials/bodies to another host when handling redirects manually.
- [ ] For POST, account for method changes on `301`/`302` and method preservation on `307`/`308`.
- [ ] Hand-written redirect loops have a hop limit, deadline, and handling for missing/invalid Location.
- [ ] Configure connect timeout, request timeout, and error handling.
- [ ] Tests cover no redirect, single hop, multi-hop, blocked redirect, POST, final 404, and network errors.
- [ ] Examples and code do not use APIs introduced only after Java 11 if the project still targets Java 11.

## 16. Self-check questions

**Q1.** Create `HttpClient.newHttpClient()` and send GET to `/start` returning `302 Location: /final`. Does `send` automatically reach `/final`?

**No.** The default is `Redirect.NEVER`. You receive the `302` response directly unless the client is configured to follow redirects.

**Q2.** After following `302 → 301 → 200`, which status does the first `response.previousResponse()` return?

**`301`.** That is the intermediate response closest to `200`. Calling `previousResponse()` on the `301` node reaches `302`.

**Q3.** Can `previousResponse().orElseThrow().body()` contain the redirect's HTML body?

**No.** The `HttpResponse.body()` Javadoc specifies that a node returned by `previousResponse()` has `body() == null`.

**Q4.** If the redirect chain reaches `/final` but the final target returns `404`, should the request be considered successful because it followed the redirects?

**No.** Redirection is only the process of traversing addresses; check the final status and business contract.

**Q5.** What important difference separates `Redirect.NORMAL` from `ALWAYS`?

**`NORMAL` does not automatically follow HTTPS → HTTP redirects**. `ALWAYS` permits a broader redirect policy, which carries data-exposure risk when used with untrusted targets.

**Q6.** A POST of `"abc"` receives `302` and is followed automatically by the client; in the `/reflect` demo, what method and length are observed?

**`GET:0`.** On `302`, the Java HTTP Client converts POST to GET for the fixture's redirected request.

**Q7.** If a POST of `"abc"` receives `307`, what is observed in the `/reflect` demo?

**`POST:3`.** Method and body are preserved in this fixture with a replayable body.

**Q8.** A `previousResponse` node has status `401`; is it definitely a redirect?

**No.** It can be an intermediate authentication exchange. Do not mistake all previous nodes for 3xx.

**Q9.** `response.headers().firstValue("Location")` has an absolute URL to a different host. Should you immediately construct the next request with all the old headers and tokens?

**No.** Check origin policy, scheme, host/port, credential forwarding, and SSRF first. For untrusted URLs, enforce network egress controls.

**Q10.** Do `sendAsync` and `send` differ in how `previousResponse()` is traversed?

**No.** Once you have a normally completed `HttpResponse<T>`, the history API works identically. The difference is that `sendAsync` returns a `CompletableFuture` to receive the response later.

## 17. Official API references

- [`HttpResponse` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html): `previousResponse()`, `uri()`, `request()`, `body()`, and `statusCode()`; `body()` of an intermediate response is `null`.
- [`HttpClient.Redirect` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL`, `ALWAYS`; note converting `POST` to `GET` on `301`/`302`.
- [`HttpClient.Builder` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): `followRedirects(...)`, `connectTimeout(...)`, and client configuration.
- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, and default redirect policy.
- [`HttpRequest` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): request URI/method/body, including redirected requests.
- [`HttpResponse` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.html): the `previousResponse` API and `body` contract remain in modern JDKs.
- [`HttpServer` — JDK 11](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback server used in self-testing examples.

**Summary:** `HttpResponse.previousResponse()` returns **an Optional holding the most recent intermediate response**, which can be traced backward to reconstruct the full history. **The body of an intermediate response is null** by API contract; status, URI, and headers remain readable. Java 11 **does not follow redirects by default**; choose `NEVER`/`NORMAL`/`ALWAYS` intentionally, check the final status, and pay close attention to hop limits, origin/TLS security, and POST method changes.
