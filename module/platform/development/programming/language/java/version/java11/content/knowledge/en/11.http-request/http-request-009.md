# Choosing the HTTP Version per Client or Request in Java 11+

## 1. What Is HTTP Version and Why Choose It?

When a Java application calls an API over HTTP, the transport protocol can be **HTTP/1.1** or **HTTP/2**. Both versions express familiar request/response concepts such as method, URI, headers, and body, yet they exchange them differently over a connection. HTTP/2 supports multiplexing multiple streams over a single connection and header compression; HTTP/1.1 is still widely used by servers or intermediaries that do not support HTTP/2.

Since **Java 11**, the standard `java.net.http` API allows configuring the **preferred HTTP version** at two levels:

1. **Client level:** `HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)` or `HTTP_2`. This is the default setting for requests sent with that client.
2. **Request level:** `HttpRequest.newBuilder(uri).version(HttpClient.Version.HTTP_2)`. This is a per-request preference that takes precedence over the client's default when determining the *requested* version.

Key point to remember: **preference does not equal guarantee**. The actual HTTP version depends on server capabilities, TLS/ALPN or upgrade negotiation, proxies, and implementation constraints. After sending a request, inspect **`response.version()`** to learn which version was actually used for the response.

This lesson focuses on the Java 11 APIs that remain valid today. In Java 11, the `HttpClient.Version` enum supports `HTTP_1_1` and `HTTP_2`. On newer JDKs, the version list may expand; for example, **HTTP/3 was added to the JDK 26 API**, but the `HTTP_3` constant **does not exist in Java 11/17/21**. Do not use that constant in code intended to compile on Java 11.

## 2. Three Places Where `version()` Appears

| API | Return Type | Exact Meaning |
| --- | --- | --- |
| `HttpClient.Builder.version(HttpClient.Version)` | `HttpClient.Builder` | Chooses the **default preferred** HTTP version for the client being built. |
| `HttpClient.version()` | `HttpClient.Version` | Reads the client's **configured preference**; not proof that live connections used this version. |
| `HttpRequest.Builder.version(HttpClient.Version)` | `HttpRequest.Builder` | Sets a **per-request preference**. |
| `HttpRequest.version()` | `Optional<HttpClient.Version>` | Reads the preference **set directly on the request**, or `Optional.empty()` if unset. |
| `HttpResponse.version()` | `HttpClient.Version` | Reads the **actual** HTTP version of the response after the request is sent. |

Same name, different meanings: `client.version()` reflects the **configured preference**, `request.version()` reflects **the override if present**, and `response.version()` reflects **what actually happened**.

`HttpRequest.version()` is `Optional` because a request might never call `builder.version(...)`. In that case, the request inherits the client's preference **at send time**; Java does not populate the client's version into the `HttpRequest` object during `build()`.

## 3. Precedence Between Client and Request

Suppose an application has two clients:

```java
HttpClient h1Client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .build();

HttpClient h2Client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();
```

Requests can be created in three ways:

```java
HttpRequest inherited = HttpRequest.newBuilder(uri).GET().build();

HttpRequest requestH2 = HttpRequest.newBuilder(uri)
        .version(HttpClient.Version.HTTP_2)
        .GET()
        .build();

HttpRequest requestH1 = HttpRequest.newBuilder(uri)
        .version(HttpClient.Version.HTTP_1_1)
        .GET()
        .build();
```

These are **illustrative snippets** within a scope with appropriate imports and `uri` variable, not a standalone Java program.

Rules for selecting the **requested version**:

| Client Used to Send | Request | Effective Preference |
| --- | --- | --- |
| `h1Client` (prefers `HTTP_1_1`) | `inherited` (no override) | `HTTP_1_1` from client |
| `h1Client` (prefers `HTTP_1_1`) | `requestH2` (overrides `HTTP_2`) | `HTTP_2` from request |
| `h2Client` (prefers `HTTP_2`) | `inherited` (no override) | `HTTP_2` from client |
| `h2Client` (prefers `HTTP_2`) | `requestH1` (overrides `HTTP_1_1`) | `HTTP_1_1` from request |

For request `r` and client `c`, the effective preference can be expressed as:

```java
HttpClient.Version preferred = r.version().orElse(c.version());
```

This expression **only computes the configured preference**; it does not query the server and is not a network negotiation result. Setting `HTTP_2` can still result in an actual `HTTP_1_1` response if the environment cannot establish HTTP/2.

## 4. Complete Java Program, Runnable Without Internet

Create file **`HttpVersionPreferenceDemo.java`**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpClient.Version;

public class HttpVersionPreferenceDemo {
    public static void main(String[] args) {
        URI endpoint = URI.create("https://example.com/api/items");

        HttpClient h1Client = HttpClient.newBuilder()
                .version(Version.HTTP_1_1)
                .build();

        HttpClient h2Client = HttpClient.newBuilder()
                .version(Version.HTTP_2)
                .build();

        HttpClient defaultClient = HttpClient.newHttpClient();

        HttpRequest inherited = HttpRequest.newBuilder(endpoint)
                .GET()
                .build();

        HttpRequest forceH2Preference = HttpRequest.newBuilder(endpoint)
                .version(Version.HTTP_2)
                .GET()
                .build();

        HttpRequest forceH1Preference = HttpRequest.newBuilder(endpoint)
                .version(Version.HTTP_1_1)
                .GET()
                .build();

        System.out.println("h1Client=" + h1Client.version());
        System.out.println("h2Client=" + h2Client.version());
        System.out.println("defaultClient=" + defaultClient.version());

        System.out.println("inherited.request.version=" +
                inherited.version().map(Version::name).orElse("empty"));
        System.out.println("inherited.withH1=" +
                effectivePreference(h1Client, inherited));
        System.out.println("inherited.withH2=" +
                effectivePreference(h2Client, inherited));

        System.out.println("overrideH2.request.version=" +
                forceH2Preference.version().orElseThrow());
        System.out.println("overrideH2.withH1Client=" +
                effectivePreference(h1Client, forceH2Preference));

        System.out.println("overrideH1.withH2Client=" +
                effectivePreference(h2Client, forceH1Preference));

        System.out.println("request.method=" + inherited.method());
        System.out.println("request.path=" + inherited.uri().getPath());
    }

    private static Version effectivePreference(
            HttpClient client, HttpRequest request) {
        return request.version().orElse(client.version());
    }
}
```

Compile and run with **JDK 17+** (the code is also Java 11 compatible):

```bash
javac HttpVersionPreferenceDemo.java
java HttpVersionPreferenceDemo
```

**Exact stdout:**

```text
h1Client=HTTP_1_1
h2Client=HTTP_2
defaultClient=HTTP_2
inherited.request.version=empty
inherited.withH1=HTTP_1_1
inherited.withH2=HTTP_2
overrideH2.request.version=HTTP_2
overrideH2.withH1Client=HTTP_2
overrideH1.withH2Client=HTTP_1_1
request.method=GET
request.path=/api/items
```

Output explanation:

1. `h1Client.version()` returns `HTTP_1_1`; `h2Client.version()` returns `HTTP_2`. `HttpClient.newHttpClient()` on Java 11+ has a default preference of **HTTP/2**, so `defaultClient.version()` returns `HTTP_2`.
2. `inherited.version()` is `Optional.empty()` because the builder never called `version(...)`. The string `empty` in the program is simply a display placeholder for `Optional.empty()`.
3. The same `inherited` object has different effective preferences when sent via two different clients; **a request does not lock in a version** when the builder omits an override.
4. For `forceH2Preference`, the request overrides `h1Client`'s `HTTP_1_1` preference to `HTTP_2`.
5. For `forceH1Preference`, the request overrides `h2Client`'s `HTTP_2` preference to `HTTP_1_1`.
6. The program **never calls `send` or `sendAsync`**, so there is no network connection; the lines above describe configuration only, not proof of the actual protocol used.

`effectivePreference` is a custom helper method in the example illustrating inheritance/override rules, **not** a built-in JDK API. Do not equate this method's result with `HttpResponse.version()`.

## 5. Actual HTTP Version: Inspecting `HttpResponse.version()`

When a request is actually sent, the Java HTTP client may negotiate the preferred version or fall back to another version depending on conditions. Therefore, after getting an `HttpResponse`, read:

```java
HttpResponse<String> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofString());

System.out.println("requested=" +
        request.version().orElse(client.version()));
System.out.println("actual=" + response.version());
System.out.println("status=" + response.statusCode());
```

This is an **illustrative snippet**, requiring `import java.net.http.HttpResponse`; `client` and `request` are already created, and the enclosing method must handle or declare `IOException` and `InterruptedException`. If executed, the code **actually sends an HTTP request**; there is no fixed stdout because output depends on the endpoint and network.

To observe a real endpoint, you can use a standalone program like this (replace the URL with an HTTPS API you control):

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class HttpVersionNetworkCheck {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/"))
                .GET()
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());

        System.out.println("preferred=" +
                request.version().orElse(client.version()));
        System.out.println("actual=" + response.version());
        System.out.println("status=" + response.statusCode());
    }
}
```

If saved separately as **`HttpVersionNetworkCheck.java`**, the compile/run commands are:

```bash
javac HttpVersionNetworkCheck.java
java HttpVersionNetworkCheck
```

**There is no fixed exact stdout for a networked program.** It may print `actual=HTTP_2`, `actual=HTTP_1_1`, or encounter a connection/TLS/DNS error. All three possibilities must be distinguished from the offline configuration demo in the previous section. `statusCode()` is the HTTP status code (e.g., `200`), **not** the protocol version. `HttpResponse.version()` is where the negotiated protocol version is read.

When redirects or authentication occur, the returned response may correspond to the final request after redirection. When investigating, also check `response.uri()`, `response.request()`, and (where present) `previousResponse()` to trace the path.

## 6. Why Can an HTTP/2 Request Receive an HTTP/1.1 Response?

`HttpClient.Version.HTTP_2` expresses a **preference to use HTTP/2 when possible**, not a strict "HTTP/2 or fail" mandate.

Common reasons:

- **The server does not support HTTP/2**, or only enables HTTP/1.1 on the called endpoint.
- **HTTPS/TLS connections:** HTTP/2 is typically negotiated via **ALPN** during the TLS handshake. If HTTP/2 is not selected, communication can use HTTP/1.1.
- **Unencrypted HTTP connections:** using HTTP/2 over cleartext may require an upgrade from HTTP/1.1 (h2c); actual support depends on both client and server. Never assume every `http://` URI upgrades to HTTP/2.
- **Proxies/gateways:** a proxy or network setup may prevent HTTP/2, requiring HTTP/1.1 instead.
- **Existing connections and implementation constraints:** protocol selection and connection reuse can depend on client and server state.

Inspect `HttpResponse.version()` instead of concluding from `client.version()`. If business rules **require** HTTP/2, you can inspect the result and reject when the actual protocol differs; however, this check happens **after** sending has already occurred, so do not rely on it to prevent a request from reaching the server. If a strict HTTP/2-only contract is required, verify support and configuration across client, proxies, and server.

## 7. Should You Set It on the Client or per Request?

**Set on the client** when most requests share the same protocol requirement:

```java
HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();
```

An `HttpClient` is typically **reused** across multiple requests to share resources and connections. Configuring at the client level avoids repeating the setting on every request. When there is no special constraint, the default HTTP/2 preference is usually sensible; there is no need to explicitly re-specify what is already the default.

**Set on the request** when one endpoint or subset of requests has compatibility needs differing from the rest:

```java
HttpRequest legacyEndpointRequest = HttpRequest.newBuilder(
        URI.create("https://api.example.com/compatibility"))
        .version(HttpClient.Version.HTTP_1_1)
        .GET()
        .build();
```

This is an illustrative snippet building a request; it **does not** perform network calls. Use an override when you know the target infrastructure requires HTTP/1.1 or while debugging compatibility issues. If many requests must use HTTP/1.1 and also need different client-level settings, consider a separate client with matching configuration. However, **you do not have to create a new client solely to change the version of one request**.

These settings **cannot mutate an already-built request**; a built `HttpRequest` is immutable. To change a request's version, build a new request using an appropriately configured builder.

## 8. Important Java 11 API Limitations

### 8.1. Which Values Are in the Version Enum?

For code that must compile on Java 11, the two relevant `HttpClient.Version` values are:

```java
HttpClient.Version.HTTP_1_1
HttpClient.Version.HTTP_2
```

Do not pass an arbitrary string such as `"HTTP/2"` to `builder.version(...)`; the method requires the `HttpClient.Version` **enum**, not a `String`. `HTTP_1_1` uses underscores as the enum constant name, while the standard protocol notation is "HTTP/1.1".

**Update for modern JDKs:** In JDK 26, the enum adds `HTTP_3`, though that feature depends on the JDK version and connection support. If an exercise or system targets **Java 11 or Java 17**, do not use `HTTP_3` in source code because it will not compile at those API levels. Client/request selection and response checking principles remain the same.

### 8.2. Request Configuration Is Not an HTTP Header

The following is **not a way to change the HTTP version**:

```java
.header("X-HTTP-Version", "2")
```

This is merely a custom header. It does not dictate the protocol the HTTP client uses on the connection. Certain framing or upgrade headers may be restricted by the implementation; do not manually add `Connection`, `Upgrade`, or `HTTP2-Settings` to "force" HTTP/2 when the API already provides `version(...)`. To set the preference, use the builder API; to learn what was actually used, read the response.

### 8.3. Do Not Confuse `HttpClient.version()` with `HttpResponse.version()`

Logical example:

```text
Client preference: HTTP_2
Request preference: (not set)
Response protocol: HTTP_1_1
```

This scenario **can happen**: the client prefers HTTP/2, yet the actual exchange uses HTTP/1.1 due to connection conditions. If a request sets `version(HTTP_1_1)`, the client still reports `client.version() == HTTP_2`; the client's setting does not change per request.

### 8.4. There Is No "Force Version" Parameter on `send()`

`HttpClient.send(...)` accepts an `HttpRequest` and a `BodyHandler`, with no protocol-version parameter. Preferences are chosen when building the client/request. **Protocol negotiation** takes place during the network exchange.

Client/request timeouts (e.g., `connectTimeout(Duration)` and `HttpRequest.Builder.timeout(Duration)`) are timing settings, not HTTP version selection mechanisms. Do not blame a timeout error on version incompatibility without concrete network observations and error details.

## 9. Common Errors and Fixes

| Error or Misconception | Explanation and Fix |
| --- | --- |
| Seeing `client.version() == HTTP_2` and claiming the connection uses HTTP/2 | That value is a **configured preference**. After sending, read `response.version()`. |
| Seeing `request.version().isEmpty()` and thinking the request is broken | `Optional.empty()` is normal: the request **inherits the client's preference**. |
| Thinking a request always follows the client's version despite an override | `request.version(Version)` sets a per-request preference, chosen over the client default when determining preference. |
| Selecting `HTTP_2` yet seeing `HTTP_1_1` in practice | May be caused by the server, TLS/ALPN, proxy, or implementation support. Check endpoint capabilities and `response.version()`. |
| Using `HTTP_3` when compiling for Java 11 | The Java 11 enum does not have that constant. Use `HTTP_1_1`/`HTTP_2` or update the project's JDK requirement. |
| Thinking `HttpRequest.Builder.version(...)` sends the request | The builder only configures and creates the request. `HttpClient.send`/`sendAsync` performs the send. |
| Adding an `"HTTP-Version"` header to force a protocol | Application headers do not alter transport protocol selection. Use `version(...)` at the proper level. |
| Creating a new `HttpClient` on every API call | Usually wastes connection/resource reuse. Reuse an appropriate client and override at the request level when needed. |
| Assuming a server supports HTTP/2 just because the URL starts with `https://` | HTTPS does not automatically guarantee HTTP/2. Negotiation must succeed. |

## 10. Self-Check Exercises

**Question 1:** A client is built with `HTTP_1_1`; a request is built with `HTTP_2`. Which version is **preferred**?

**Answer:** `HTTP_2`, because the request overrides the client's preference. The **actual** outcome must still be read from `HttpResponse.version()`.

**Question 2:** What does `HttpRequest.newBuilder(uri).GET().build().version()` return if the builder never called `version(...)`?

**Answer:** `Optional.empty()`. When sent, the request uses the preference of the `HttpClient` sending it.

**Question 3:** An `HTTP_2` client sends a request with no override, yet the response uses HTTP/1.1. Is that a contradiction?

**Answer:** No. HTTP/2 is a preference; server, connection, or proxy constraints may result in HTTP/1.1 being used.

**Question 4:** Can you verify the **actual** protocol before sending a request using only `client.version()`?

**Answer:** No. That only tells you the preference. After receiving the response, use `response.version()` to see which protocol was used.

**Question 5:** Why does `request.version()` return `Optional<HttpClient.Version>` while `client.version()` returns `HttpClient.Version` directly?

**Answer:** A request may **omit an override**, so `Optional.empty()` represents inheriting from the client. A client always has a preference, even when using the default.

**Key takeaway:** In Java 11+, **a request's HTTP version preference overrides the client's preference**, if unset on the request it **inherits from the client**, and **`HttpResponse.version()` reveals the actual protocol used**. Java 11 uses `HTTP_1_1` or `HTTP_2`; never treat configuration as a guarantee of successful negotiation.

**Official API Documentation:** [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html); [HttpClient.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.Builder.html); [HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html); [HttpRequest](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html); [HttpResponse](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.html); [Java SE 26 — HttpClient.Version](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.Version.html).