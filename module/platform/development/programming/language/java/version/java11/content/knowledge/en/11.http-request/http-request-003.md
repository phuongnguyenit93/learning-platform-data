# GET, POST, PUT, DELETE, and Custom HTTP Methods with Java 11+

## 1. From `HttpRequest` to HTTP Methods

Since **Java 11**, the `java.net.http` package has provided the standard HTTP Client API consisting of `HttpClient`, `HttpRequest`, and `HttpResponse`. When an application needs to call a REST API, the **HTTP method** tells the server what kind of operation the client is requesting—such as fetching data, creating a record, replacing a resource, or deleting a resource.

An `HttpRequest` is created using a **builder**. The `GET()`, `POST(BodyPublisher)`, `PUT(BodyPublisher)`, and `DELETE()` methods are convenient ways to set the HTTP method. For methods without a dedicated convenience method, use `method(String, BodyPublisher)`, such as `method("PATCH", ...)` or `method("OPTIONS", BodyPublishers.noBody())`.

A request consists of distinct parts:

- **URI**: the resource address, consisting of scheme/host/path and optionally a query, e.g., `https://api.example.com/items/42?view=full`.
- **Method**: `GET`, `POST`, `PUT`, `DELETE`, `PATCH`, or another valid HTTP token.
- **Headers**: metadata such as `Accept`, `Content-Type`, and `Authorization`.
- **Request body** (if any): bytes provided via `HttpRequest.BodyPublisher`.

`HttpRequest.newBuilder(uri).GET().build()` **only creates the request object**; it does not perform a network connection yet. To actually send it, call `HttpClient.send(...)` or `sendAsync(...)`. After `build()`, the `HttpRequest` object is immutable; other requests can be constructed via the builder.

## 2. Request-Building Methods to Remember

| HTTP Method | `HttpRequest.Builder` API | Request Body | Common Meaning per HTTP Contract |
| --- | --- | --- | --- |
| `GET` | `.GET()`, also the default method | Typically none | Retrieves a representation of a resource; filtering/search parameters are usually in the URI query. |
| `POST` | `.POST(BodyPublishers.ofString(...))` | Provides `BodyPublisher`; `noBody()` can be used | Submits data for the resource to process; commonly creates a new resource or performs an action. |
| `PUT` | `.PUT(BodyPublishers.ofString(...))` | Provides `BodyPublisher` | Creates or replaces the state of the target resource according to the API contract. |
| `DELETE` | `.DELETE()` | No body is passed via this convenience method | Requests deletion of the target resource or association. |
| `PATCH` | `.method("PATCH", publisher)` | Per API contract, usually a patch document | Partially modifies a resource; `PATCH` is a standard HTTP method, but the Java 11 builder has no dedicated `PATCH()` method. |
| `OPTIONS` | `.method("OPTIONS", BodyPublishers.noBody())` | Empty body in this example | Queries the server for communication options of a resource; response depends on the server. |

**Key distinction:** `GET()` and `DELETE()` do not require a `BodyPublisher`, whereas `POST(...)` and `PUT(...)` require a `BodyPublisher` argument. If you want to send a `POST` or `PUT` without a payload, still pass `HttpRequest.BodyPublishers.noBody()`. Calling `method(String, BodyPublisher)` specifies **both the method name and the publisher**.

Which methods a server supports is determined by the **API/server contract**. The fact that the builder can construct a `PATCH` request does not prove the endpoint understands `PATCH`. If a server does not support a method for a resource, it may return `405 Method Not Allowed`; if it does not recognize or implement the method, it may return `501 Not Implemented`.

## 3. Complete Java 11+ Program: Building Six Request Types

The program below compiles and runs **without Internet access**. It only creates `HttpRequest` objects and prints their configuration; it does not call `send`, so it does not depend on server data or state. Save it as **`HttpRequestMethodsDemo.java`**:

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.nio.charset.StandardCharsets;

public class HttpRequestMethodsDemo {
    public static void main(String[] args) {
        URI items = URI.create("https://api.example.com/items");
        URI item = URI.create("https://api.example.com/items/42");

        HttpRequest get = HttpRequest.newBuilder(items)
                .GET()
                .build();

        HttpRequest post = HttpRequest.newBuilder(items)
                .header("Content-Type", "application/json; charset=UTF-8")
                .POST(BodyPublishers.ofString(
                        "{\"name\":\"Lan\"}", StandardCharsets.UTF_8))
                .build();

        HttpRequest put = HttpRequest.newBuilder(item)
                .header("Content-Type", "application/json; charset=UTF-8")
                .PUT(BodyPublishers.ofString(
                        "{\"name\":\"Minh\"}", StandardCharsets.UTF_8))
                .build();

        HttpRequest delete = HttpRequest.newBuilder(item)
                .DELETE()
                .build();

        HttpRequest patch = HttpRequest.newBuilder(item)
                .header("Content-Type", "application/json; charset=UTF-8")
                .method("PATCH", BodyPublishers.ofString(
                        "{\"active\":true}", StandardCharsets.UTF_8))
                .build();

        HttpRequest options = HttpRequest.newBuilder(items)
                .method("OPTIONS", BodyPublishers.noBody())
                .build();

        describe("GET", get);
        describe("POST", post);
        describe("PUT", put);
        describe("DELETE", delete);
        describe("PATCH", patch);
        describe("OPTIONS", options);
    }

    private static void describe(String label, HttpRequest request) {
        String contentType = request.headers()
                .firstValue("Content-Type")
                .orElse("(none)");

        System.out.println(label + " -> " + request.method()
                + " " + request.uri().getPath()
                + " | Content-Type: " + contentType);
    }
}
```

Run with **JDK 17+**, while the source code remains compatible with Java 11:

```bash
javac HttpRequestMethodsDemo.java
java HttpRequestMethodsDemo
```

**Exact stdout:**

```text
GET -> GET /items | Content-Type: (none)
POST -> POST /items | Content-Type: application/json; charset=UTF-8
PUT -> PUT /items/42 | Content-Type: application/json; charset=UTF-8
DELETE -> DELETE /items/42 | Content-Type: (none)
PATCH -> PATCH /items/42 | Content-Type: application/json; charset=UTF-8
OPTIONS -> OPTIONS /items | Content-Type: (none)
```

Explanation:

1. `GET` uses `GET()` and provides no payload. In the Java HTTP client, `GET` is also the default method of a new builder, though calling `GET()` explicitly improves readability.
2. `POST` to `/items` carries JSON `{"name":"Lan"}`; `PUT` to `/items/42` carries JSON `{"name":"Minh"}`. Strings are converted to UTF-8 bytes using `BodyPublishers.ofString(..., StandardCharsets.UTF_8)`.
3. `DELETE` calls `DELETE()` and declares no request body in this example.
4. `PATCH` uses `method("PATCH", publisher)` because the Java 11 builder does not provide a `PATCH()` convenience method. `OPTIONS` uses `noBody()` because no outgoing payload is needed in this example.
5. The program only reads `request.method()`, `request.uri().getPath()`, and the configured header. The printed lines **are not** server responses; they reflect the request configuration constructed in memory.

## 4. `BodyPublisher` and `Content-Type` Are Two Separate Concerns

The `POST(...)`, `PUT(...)`, and `method(..., ...)` methods take an `HttpRequest.BodyPublisher`. The publisher is responsible for **supplying the request body bytes** when the client actually sends the request.

Still-relevant ways to create one include:

| Publisher | Input | When to Use |
| --- | --- | --- |
| `BodyPublishers.noBody()` | No payload | Method signature requires a publisher, but the request has no body. |
| `BodyPublishers.ofString(text, StandardCharsets.UTF_8)` | `String` and explicit charset | Sending JSON, plain text, or already-formatted text data. |
| `BodyPublishers.ofByteArray(bytes)` | `byte[]` | Sending binary data already in memory. |
| `BodyPublishers.ofFile(path)` | `Path` to a file | Sending file contents via a publisher; handle errors that may arise when opening/reading the file. |
| `BodyPublishers.ofInputStream(supplier)` | Function supplying a new `InputStream` | Reading content from a stream; the supplier must be designed appropriately if the request needs to replay the body. |

**Do not conflate the body with headers.** `BodyPublishers.ofString(json, UTF_8)` converts the string into bytes; it does not automatically know the payload is JSON. Set the appropriate header:

```java
.header("Content-Type", "application/json; charset=UTF-8")
.POST(BodyPublishers.ofString(json, StandardCharsets.UTF_8))
```

This is an **illustrative snippet inside a builder chain**, with the `json` variable defined by the application; it is not a standalone program. `Content-Type` describes the **format of the data being sent**, whereas `Accept` describes the **desired response representation**:

```java
.header("Accept", "application/json")
.header("Content-Type", "application/json; charset=UTF-8")
```

Avoid manually setting headers restricted by the HTTP client or framing headers such as `Content-Length` unless you thoroughly understand the API. Content length is normally inferred from the publisher when the length is known. For binary data, choose an appropriate `Content-Type` per the server contract.

### URI Query Is Not the Request Body

For GET queries, parameters such as page and keyword are typically encoded in the URI:

```java
URI uri = URI.create(
        "https://api.example.com/items?page=2&size=10");
HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
```

This is an illustrative snippet requiring `URI` and `HttpRequest` imports. When a URI is built dynamically, **encode query values** using an appropriate API and explicit charset; do not concatenate raw user-supplied strings that may contain special characters. Avoid putting passwords, tokens, or sensitive data in the query because URLs can appear in logs and history.

Having a body on `GET` is neither a common way to pass data nor widely accepted semantically; intermediaries and servers may not process it as expected. Prefer query parameters or an endpoint clearly documented by the API.

## 5. When Another Method Is Needed: `method(String, BodyPublisher)`

`HttpRequest.Builder.method(String, BodyPublisher)` lets you specify any **valid method token** and body publisher. For example:

```java
HttpRequest patch = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items/42"))
    .header("Content-Type", "application/json")
    .method("PATCH", BodyPublishers.ofString(
            "{\"active\":false}", StandardCharsets.UTF_8))
    .build();

HttpRequest options = HttpRequest.newBuilder(
        URI.create("https://api.example.com/items"))
    .method("OPTIONS", BodyPublishers.noBody())
    .build();
```

The snippets above reuse the imports from the complete program and do not send requests themselves. **`PATCH` is a standard HTTP method**, and "custom" here simply refers to using the `method(...)` API to specify a method name for which the builder has no dedicated helper.

Some specialized APIs may define other HTTP extension methods. General example:

```java
HttpRequest extension = HttpRequest.newBuilder(uri)
        .method("REPORT", BodyPublishers.noBody())
        .build();
```

`uri` here is an existing `URI` variable. Only use a method name such as `REPORT` if the protocol/server actually supports it; Java allows setting the token, but **does not guarantee** the server or proxy will accept it. Method names are HTTP tokens and are **case-sensitive** per HTTP; use the exact uppercase standard name documented by the API. Invalid tokens or implementation-restricted methods may cause the builder to throw `IllegalArgumentException`. For example, some implementations restrict `CONNECT`.

### Does DELETE Have a Body?

`DELETE()` is a convenience method that creates a DELETE request **without a body**. If an API **explicitly specifies** that DELETE requires a body, `method(...)` can be used:

```java
HttpRequest deleteWithBody = HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/json")
        .method("DELETE", BodyPublishers.ofString(
                "{\"reason\":\"duplicate\"}", StandardCharsets.UTF_8))
        .build();
```

This snippet is not a standalone program; `uri` is an existing `URI`. Under HTTP, a DELETE body **has no generally defined semantics** and may be rejected or handled inconsistently by servers/proxies. Do not attach a body to DELETE unless the protocol shared by both sides defines and supports it.

Similarly, if Java 11 code needs to build a `HEAD` request, use `method("HEAD", BodyPublishers.noBody())`. Avoid calling `HEAD()` when the code must compile under JDK 11, because that convenience method was added in newer JDK versions.

## 6. Sending a Real Request with `HttpClient`

After building an `HttpRequest`, the application creates/reuses an `HttpClient`:

```java
HttpClient client = HttpClient.newHttpClient();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

int status = response.statusCode();
String responseBody = response.body();
```

This snippet is an **illustration placed inside a method declaring or handling** `IOException` and `InterruptedException`, with a previously constructed `request` variable; it requires importing `java.net.http.HttpClient`, `java.net.http.HttpResponse`, and `StandardCharsets`. It will actually send a network request if executed. `HttpClient` should generally be reused across multiple requests to benefit from connection management.

For asynchronous execution, use:

```java
CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
```

This is an illustrative snippet requiring `java.util.concurrent.CompletableFuture`. The result arrives via `CompletableFuture`; the application can handle it with `thenApply`, `thenAccept`, `handle`, etc., and must manage asynchronous errors.

**Distinguish connection errors from HTTP statuses:** `send(...)` returns an `HttpResponse` when the server responds, including codes `400`, `404`, or `500`; the HTTP client does not automatically convert 4xx/5xx statuses into exceptions. The application must inspect `response.statusCode()` and handle it per the API contract. `IOException` usually relates to transport errors; `InterruptedException` can occur if a synchronous send is interrupted.

Illustrative handling example:

```java
if (status >= 200 && status < 300) {
    // Handle successful response per API contract.
} else if (status == 404) {
    // Handle resource not found case.
} else {
    // Handle unexpected HTTP status.
}
```

There is no fixed stdout for a real send example: HTTP status codes and response bodies depend on the endpoint, access permissions, connectivity, server data, and timing. The runnable demo above intentionally **performs no network I/O** so its output can be verified deterministically.

## 7. Semantic Differences Between GET, POST, PUT, DELETE, and PATCH

| Method | "Safe" per HTTP? | "Idempotent" per HTTP? | Practical Meaning |
| --- | --- | --- | --- |
| `GET` | Yes | Yes | Reads a resource; repeated GETs are not intended to cause state changes requested by the client. |
| `POST` | No | Not guaranteed | Usually creates or processes data; resending may cause duplicate side effects. |
| `PUT` | No | Yes | Repeating the same state-replacement request should have the same intended effect as a single call. |
| `DELETE` | No | Yes | Repeated deletions still aim for the same deleted state; the second response may differ from the first. |
| `PATCH` | No | Not by default | Partial update; can be designed to be idempotent, but must not be assumed so. |

"**Safe**" is method semantics indicating no unintended state-changing side effect is requested; it does not mean always secure or that the application definitely avoids logging or counters. "**Idempotent**" is a property of the intended effect on the server of multiple identical requests, **not** a promise that every call returns the exact same status code or response body.

For example, deleting a resource successfully may return `204 No Content` the first time and `404 Not Found` on subsequent calls, while DELETE's idempotent semantics still hold. For a `POST` creating a transaction or order, do not automatically retry without a deduplication mechanism (such as an idempotency key per the API contract). Retry policies, timeouts, and network errors must be evaluated with business semantics in mind.

`PUT` generally aims to **replace** the full resource representation, whereas `PATCH` expresses a **partial modification**. However, how a server validates payloads, patch formats, and update results always depends on the specific API. Do not infer "PUT always overwrites every field" or "PATCH is always safe to retry" solely from the method name.

## 8. Common Mistakes

**Mistake 1 — forgetting the body publisher for POST/PUT.** You cannot write `.POST()` or `.PUT()` with no arguments. If no body is needed, use `.POST(BodyPublishers.noBody())` or `.PUT(BodyPublishers.noBody())`.

**Mistake 2 — wanting PATCH and looking for `.PATCH()` on Java 11.** The builder does not have that convenience method. Use `.method("PATCH", publisher)`.

**Mistake 3 — thinking `build()` sends the request.** `build()` only creates the `HttpRequest`; to call the server, you need `HttpClient.send` or `sendAsync`.

**Mistake 4 — sending JSON while omitting `Content-Type`.** The publisher encodes the string into bytes; it does not automatically declare the payload as JSON. Declare the corresponding media type, such as `application/json; charset=UTF-8` if accepted by the API.

**Mistake 5 — setting the wrong method/URI.** `GET /items` and `DELETE /items/42` are different operations. Even with the same path, a different method leads to a different route or handler. Verify both `request.method()` and `request.uri()`.

**Mistake 6 — treating 404/500 as exceptions thrown automatically by Java.** HTTP statuses are returned normally in `HttpResponse`; the application must branch on `statusCode()`.

**Mistake 7 — automatically retrying POST/PATCH without understanding side effects.** A network timeout does not prove the server did not process the request. Retries must follow the API's policy and deduplication mechanisms.

**Mistake 8 — inventing arbitrary method names expecting the server to understand them.** The builder only guarantees building a request per the library contract; the server/gateway may not support that token. Invalid or restricted methods may be rejected right when building the request.

**Mistake 9 — confusing request headers with the body.** `header("Authorization", "...")` is metadata for server authentication, not the request payload. Do not place tokens in URIs or logs; use HTTPS only for sensitive data.

## 9. Self-Check Questions

**Question 1:** Why does `HttpRequest.newBuilder(uri).GET().build()` not call the server yet?

**Answer:** `build()` only packages the configuration into an `HttpRequest`. You must call `HttpClient.send(...)` or `sendAsync(...)`.

**Question 2:** Which snippet creates a POST with a JSON body on Java 11?

**Answer:** `HttpRequest.newBuilder(uri).header("Content-Type", "application/json").POST(BodyPublishers.ofString(json, StandardCharsets.UTF_8)).build()`. `uri`/`json` are existing variables, and the corresponding imports are needed.

**Question 3:** How do you create PATCH and OPTIONS requests that lack dedicated convenience methods?

**Answer:** `.method("PATCH", BodyPublishers.ofString(...))` for PATCH with a payload; `.method("OPTIONS", BodyPublishers.noBody())` for OPTIONS without a payload.

**Question 4:** Does `DELETE()` automatically attach a JSON payload?

**Answer:** No. The `DELETE()` convenience method sets the DELETE method without providing a body. Only use `method("DELETE", publisher)` when the target protocol explicitly specifies a DELETE body.

**Question 5:** If the server returns `404` on a GET, does Java necessarily throw `IOException`?

**Answer:** No. `HttpClient.send(...)` can return an `HttpResponse` with `statusCode() == 404`. Statuses must be handled at the application layer.

**Question 6:** Must resending the same DELETE always return the exact same HTTP status?

**Answer:** No. Idempotence describes the intended effect on server state, not a requirement that status codes or responses stay identical.

**Key takeaway:** With Java 11+, use `GET()` for GET, `POST(publisher)` for POST, `PUT(publisher)` for PUT, `DELETE()` for DELETE without a body, and `method("PATCH", publisher)` or `method("OPTIONS", BodyPublishers.noBody())` when other methods are needed. `build()` only builds the request; `HttpClient` sends it. Verify method, URI, headers, body, and status codes against the HTTP/API contract.

**Standard References:** [Java SE 11 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html); [Java SE 11 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html); [Java SE 25 — HttpRequest](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.html); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).