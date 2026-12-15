# Testing Invalid URIs, Bad Headers, and Missing Data in HttpRequest (Java 11+)

> **Topic:** HTTP Request. This lesson focuses on **testing requests before sending** and **testing data contracts when a server receives a request**, using `java.net.http.HttpRequest` available since Java 11. The knowledge and core APIs below remain applicable on modern JDKs. The initial tests **do not require Internet access**, do not contact external endpoints, and do not use deprecated HTTP libraries.

## 1. Learning Objectives and Core Questions

When writing HTTP code, not all invalid data produces the same kind of error. A URI containing spaces, a header with a newline, a request without a URI, and a POST without a body are **four distinct problems**. Lumping them together as "invalid HTTP request" makes tests assert against the wrong layer of responsibility.

After this lesson, you will be able to:

1. Distinguish **URI syntax** errors in `URI.create(...)`, **URIs unsupported by the HTTP Client**, and URIs that are **technically valid yet disallowed by business rules**.
2. Write tests for headers with **invalid names**, **invalid values**, `null` headers, and header lists missing name/value pairs.
3. Understand when `HttpRequest.Builder.build()` reports errors itself, when the application must **validate required data**, and when errors are only caught at the **server**.
4. Distinguish `POST(BodyPublishers.noBody())`, an empty body, a `null` body, missing `Content-Type`, and missing business fields.
5. Write **offline** tests for errors caught immediately while building a request.
6. Write **local HTTP integration** tests verifying `400`, `415`, and `201` responses against an explicit server contract.
7. Handle errors with accurate diagnostics without leaking tokens, disabling TLS validation, or forwarding user-supplied URLs to arbitrary destinations.

## 2. Three Layers of Request Data Validation

This is the most important model in the lesson:

~~~text
Potentially invalid input
     |
     v
(1) Java URI parser
    URI.create(raw)
    - Invalid URI syntax? -> IllegalArgumentException
     |
     v
(2) HttpRequest.Builder
    .uri(...), .header(...), .POST(...), .build()
    - Unsupported scheme, bad header syntax,
      URI not set? -> Client-side exception
     |
     v
(3) Business & server contract
    - Missing title, missing API key, bad JSON body,
      missing Content-Type...?
    - Application validates before sending OR
      server returns HTTP 400/401/415/422... per API
     |
     v
Only call client.send(...) once the request is sufficiently validated
~~~

**Do not conflate the layers:**

- `URI.create(...)` returns a `URI` if the string is **syntactically valid as a URI**; it does not check whether the URL is live or permitted.
- `HttpRequest.Builder` validates certain **HTTP request structural rules**. It **does not know** whether a `name` field is required by your API.
- If a server receives a protocol-valid request whose business data is missing, `HttpClient.send(...)` normally returns an `HttpResponse<T>` with a 4xx `statusCode()`. It **does not throw `IllegalArgumentException` merely because the server returned 400**.
- Situations such as `IOException`, timeouts, TLS failures, or `InterruptedException` can happen when **actually sending** the request; that is the I/O layer, not input validation in the builder.

| Test Category | Example | Where Commonly Caught | What to Assert |
| --- | --- | --- | --- |
| Invalid URI syntax | `https://example.com/a b` | `URI.create` | `IllegalArgumentException` |
| Non-HTTP(S) scheme | `ftp://example.com/a` | `HttpRequest.newBuilder(uri)` | `IllegalArgumentException` |
| Relative URI | `/tasks` | `HttpRequest.newBuilder(uri)` | URI cannot be used as an HTTP request target |
| Missing URI | `HttpRequest.newBuilder().build()` | `build()` | `IllegalStateException` |
| Invalid header name | `"Bad Header"` | `header(...)` | `IllegalArgumentException` |
| Header value with CR/LF | `"ok\r\nInjected: yes"` | `header(...)` | `IllegalArgumentException` |
| `null` header value | `header("X-Trace", null)` | Argument check | `NullPointerException` |
| Missing required `message` field | `"   "` | Application validator | Defined business error, e.g., `IllegalArgumentException` |
| POST with empty body | `BodyPublishers.noBody()` | **Not invalid by default** in builder | Request can be built; server decides |
| Missing `Content-Type` | Has body without setting header | **Not invalid by default** in builder | Server may return `415` per contract |
| Missing auth | No `Authorization` | Auth/server contract | Possibly `401/403`, depending on API |
| Existing endpoint, wrong path | `/api/missing` | Server | Usually `404`, depending on routing |

This table serves as a testing guide, not a rule that every server must return the same status code for a given error. **Status codes are decided by the API/server**, not enforced by `HttpRequest.Builder`.

## 3. Testing Invalid URIs

### 3.1. Distinguishing Syntactically Invalid URIs from URIs Unusable by HTTP Client

`java.net.URI` follows generic URI syntax. For example:

~~~java
URI.create("https://example.com/a%20b"); // Valid URI, space is encoded
URI.create("https://example.com/a b");   // IllegalArgumentException
~~~

Illustrative snippet requiring `import java.net.URI`. Raw spaces are illegal in URI strings passed to `URI.create`. `%20` is the percent-encoded form of a space in a path.

A URI can be **valid under generic syntax** yet unsuitable for `HttpClient` to send HTTP:

~~~java
URI ftp = URI.create("ftp://example.com/file");
HttpRequest.newBuilder(ftp);            // IllegalArgumentException

URI relative = URI.create("/tasks");
HttpRequest.newBuilder(relative);       // IllegalArgumentException
~~~

These examples match the `HttpClient` bundled with JDK 11 and modern JDKs. An HTTP request requires a target URI with a supported HTTP/HTTPS scheme and an appropriate host. `ftp:` is not HTTP, and `/tasks` is a relative URI lacking a scheme and suitable authority/host.

**Where the exception is thrown matters:**

- For `"https://example.com/a b"`, `URI.create` fails **before** a builder is even created.
- For `"ftp://example.com/file"`, `URI.create` succeeds, but `HttpRequest.newBuilder(ftp)` **rejects the scheme**.
- When the URI is missing altogether, `HttpRequest.newBuilder().GET().build()` fails because the builder **has not been given a URI**.

Do not write tests expecting `URISyntaxException` directly from `URI.create`. `URI.create(String)` wraps syntax errors into **`IllegalArgumentException`**. Using the `new URI(String)` constructor throws the checked `URISyntaxException`—that is a different API, and tests should target the API actually called.

### 3.2. Syntactically Valid URIs Can Still Violate Business Rules or Security

For example, both URIs below can be constructed:

~~~java
URI.create("https://example.com/tasks?id=");
URI.create("http://127.0.0.1:8080/internal");
~~~

However:

- `?id=` may represent a **missing `id` value** under the API contract.
- A URL pointing to loopback or an internal network address may be **disallowed** if submitted by a user to a server-side system (SSRF risk).
- A URI does not prove the server exists, DNS/TLS works, the user has access, or the resource is right.
- A URI with fragment `#section` carries no server-side routing meaning in an HTTP request; do not use fragments to pass required fields to an API.
- A URI containing a query that appears complete yet lacks URL encoding can still be misparsed by the server; never concatenate untrusted strings directly into a URL.

**Approach:** validate the URI against application policy (scheme, host, port, path, required parameters, allowlist where appropriate) before building the request. For user-supplied URIs, also check redirects and network-layer connection policies; checking `uri.getScheme()` alone is not complete SSRF protection.

### 3.3. Encoding URI Parts Properly

Do not construct paths or queries via arbitrary raw string concatenation. Paths and queries have distinct encoding rules. For data containing spaces or `&`, `?`, `#`, encode in **the right URI component**. `URLEncoder` is primarily for **HTML form/query-style encoding**, not a general-purpose encoder for full URL paths. For specific APIs, use an appropriate URI builder or construct `URI` from separate components and verify the result.

Principle example: for path `/a b`, `/a%20b` behaves differently from passing raw `/a b` to `URI.create`.

## 4. Testing Invalid Headers

### 4.1. Header Names Must Have Valid Syntax

In HTTP, a header name is a *token* per protocol rules. Names containing spaces, disallowed separators, or control characters may be rejected.

~~~java
HttpRequest.newBuilder()
        .header("Bad Header", "value"); // IllegalArgumentException
~~~

The snippet above **performs no HTTP send**; the builder checks immediately inside the `header` call. Neither an `HttpClient` nor a mock HTTP server is needed to catch this header-name error.

Normal header names should be clear, such as `Accept`, `Content-Type`, `X-Trace-Id`, or other standard names specified by your API. HTTP headers are **case-insensitive in name**; tests should not assume `Content-Type` and `content-type` are semantically separate headers.

### 4.2. Header Values Containing Newlines or Control Characters

Malicious or buggy concatenation example:

~~~java
HttpRequest.newBuilder()
        .header("X-Trace", "ok\r\nInjected: yes");
~~~

`\r\n` is CRLF. On standard JDKs, this pattern triggers `IllegalArgumentException` due to an invalid header value; it is not allowed to silently inject a new header via newlines. This is one line of defense against **HTTP header injection**.

However, the client rejecting CRLF **does not replace** business data validation: a string without CRLF may still violate the `X-Trace-Id` format required by your system (e.g., max 64 characters or alphanumeric/hyphens only).

### 4.3. `null` Headers and Missing Name/Value Pairs

~~~java
HttpRequest.newBuilder().header("X-Trace", null);
// NullPointerException

HttpRequest.newBuilder().headers("Accept", "application/json", "X-Trace");
// IllegalArgumentException: odd number of arguments
~~~

`headers(String... headers)` takes alternating **name, value, name, value...**. Tests should supply exact inputs and assert the exception type rather than asserting the entire JDK-generated message string, which can change.

Distinguish the failures:

- `null` is a **missing object**, typically yielding `NullPointerException` in the API.
- `""` may be a **protocol-valid empty value** for some headers, yet still forbidden by business rules.
- Empty header names or illegal characters are **syntax** errors, typically `IllegalArgumentException`.
- Headers managed by the JDK itself, such as `Content-Length`, may be **restricted by the implementation**. Do not write portable tests requiring permission to set these headers manually or expecting a specific error message across all JDK releases.

### 4.4. `header`, `setHeader`, and Multiple Values

~~~java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.com/items"))
        .header("X-Tag", "one")
        .header("X-Tag", "two")
        .setHeader("Accept", "application/json")
        .GET()
        .build();
~~~

This is an **illustrative snippet**, requiring `HttpRequest` and `URI` imports. `header` adds a value; `setHeader` resets the value list for the corresponding header. If an API forbids repeating `X-Tag` or requires a unique value, that must be verified against the **API contract**—do not assume the builder rejects all repeated headers.

### 4.5. Business-Invalid Headers vs. Syntactically Invalid Headers

For example, `Authorization`, `Content-Type`, or `Accept`:

- A missing `Authorization` header **does not** cause the builder to throw. A protected endpoint may return `401` or `403`.
- A missing `Content-Type` on a POST body is up to the server/contract; the builder does not know the endpoint only accepts JSON.
- A syntactically valid `Accept` header requesting a media type the server cannot provide may result in `406`; it is not an `IllegalArgumentException` in the builder.
- When using `BodyPublishers.ofString(...)`, set `Content-Type` explicitly when needed. The publisher only provides bytes for the body; it does not guarantee the header accurately describes the data type.

Tests should separate **header syntax** (offline unit tests) from **API header requirements** (contract/integration tests).

## 5. What Can "Missing Data" Mean?

A request missing data is not always equivalent to a request without a body. Clarify **what data is missing**, **who requires it**, and **the expected outcome**.

| Case | Does Java HTTP Builder Reject? | Where Should It Be Tested? |
| --- | --- | --- |
| Calling `build()` without setting URI | **Yes:** `IllegalStateException` | Builder unit test |
| Calling `POST(null)` | Invalid `BodyPublisher` argument; may throw `NullPointerException` | API/null-contract unit test |
| Calling `POST(BodyPublishers.noBody())` | **Not invalid by default** | API/server contract, if body is required |
| Calling `POST(BodyPublishers.ofString(""))` | 0-byte body, not invalid by default | API/server contract |
| JSON POST missing `name` field | Builder does not parse JSON | Validator, schema, or server |
| `message` field is `null` or whitespace-only | Builder does not know business rules | Application validator |
| Missing `Content-Type` | Builder normally still builds | API/server, possibly 415 |
| Missing `Authorization` | Builder normally still builds | Auth layer, possibly 401/403 |
| Missing required query param | URI may still be valid | Validator/HTTP endpoint |
| Missing valid endpoint/host | Depends on URI creation: parser/builder may reject | URI parsing and policy validation |

### 5.1. Distinguishing `noBody` and Empty Body

~~~java
// POST with a publisher declaring 0 bytes
HttpRequest emptyPost = HttpRequest.newBuilder(
        URI.create("https://example.com/tasks"))
        .POST(HttpRequest.BodyPublishers.noBody())
        .build();

// POST with an empty string encoded by the publisher
HttpRequest emptyTextPost = HttpRequest.newBuilder(
        URI.create("https://example.com/tasks"))
        .POST(HttpRequest.BodyPublishers.ofString(""))
        .build();
~~~

Both requests **can be constructed** with the Java 11 API. With `BodyPublishers.noBody()`, `contentLength()` returns **0**; with `ofString("")`, it is also 0 bytes. Yet business semantics vary by endpoint. An API requiring a non-empty `message` must **validate that rule itself**, usually before sending.

Do not confuse:

- **No BodyPublisher set**: typical on GET, where `bodyPublisher()` is `Optional.empty()`.
- **BodyPublisher set that produces 0 bytes**: `POST(noBody())` has a publisher with content length 0.
- **JSON `null` field**: may be a payload string containing the characters `null` or a field with a JSON null value; this is not a Java `null` passed to `BodyPublisher`.

### 5.2. Missing Data Requiring a Dedicated Validator

Example helper building a text POST that requires a non-whitespace `content` value:

~~~java
static HttpRequest createMessage(URI destination, String content) {
    if (content == null || content.isBlank()) {
        throw new IllegalArgumentException("content must not be blank");
    }

    return HttpRequest.newBuilder(destination)
            .header("Content-Type", "text/plain; charset=UTF-8")
            .POST(HttpRequest.BodyPublishers.ofString(
                    content, StandardCharsets.UTF_8))
            .build();
}
~~~

This is an **illustrative method**, to be placed inside a class importing `URI`, `HttpRequest`, and `StandardCharsets`. `String.isBlank()` has existed since Java 11. The non-empty `content` contract is an **application-defined rule**, not a mandatory requirement of HTTP POST.

For JSON requiring a specific schema, never build JSON by concatenating user strings; use a proper JSON serializer and validator. This lesson demonstrates `text/plain` to avoid JSON library dependencies outside Java SE.

## 6. Complete Program: Offline Testing of URIs, Headers, and Missing Data

Create file **`RequestChecksDemo.java`** with all the code below. Each test uses `reject` to assert the exact **exception type**; if no error is thrown or the wrong type is thrown, the program raises `AssertionError` instead of printing a false "PASS".

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;

public class RequestChecksDemo {
    private static void reject(
            String label,
            Class<? extends RuntimeException> wanted,
            Runnable action) {

        try {
            action.run();
            throw new AssertionError("Expected failure: " + label);
        } catch (RuntimeException ex) {
            if (!wanted.isInstance(ex)) {
                throw new AssertionError(
                        "Wrong error for " + label, ex);
            }
            System.out.println(
                    label + "=" + ex.getClass().getSimpleName());
        }
    }

    private static HttpRequest createMessage(
            URI destination, String content) {

        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException(
                    "content must not be blank");
        }

        return HttpRequest.newBuilder(destination)
                .header("Content-Type",
                        "text/plain; charset=UTF-8")
                .POST(HttpRequest.BodyPublishers.ofString(
                        content, StandardCharsets.UTF_8))
                .build();
    }

    public static void main(String[] args) {
        reject("bad-uri-syntax", IllegalArgumentException.class,
                () -> URI.create("https://example.com/a b"));

        reject("unsupported-scheme", IllegalArgumentException.class,
                () -> HttpRequest.newBuilder(
                        URI.create("ftp://example.com/a"))
                        .GET().build());

        reject("relative-uri", IllegalArgumentException.class,
                () -> HttpRequest.newBuilder(
                        URI.create("/tasks"))
                        .GET().build());

        reject("bad-header-name", IllegalArgumentException.class,
                () -> HttpRequest.newBuilder()
                        .header("Bad Header", "x"));

        reject("bad-header-value", IllegalArgumentException.class,
                () -> HttpRequest.newBuilder()
                        .header("X-Trace", "ok\r\nInjected: yes"));

        reject("null-header-value", NullPointerException.class,
                () -> HttpRequest.newBuilder()
                        .header("X-Trace", null));

        reject("missing-uri", IllegalStateException.class,
                () -> HttpRequest.newBuilder().GET().build());

        reject("missing-business-data", IllegalArgumentException.class,
                () -> createMessage(
                        URI.create("https://example.com/tasks"), "  "));

        HttpRequest valid = createMessage(
                URI.create("https://example.com/tasks"), "Hello");
        System.out.println("valid-method=" + valid.method());
        System.out.println("valid-body-length="
                + valid.bodyPublisher()
                        .orElseThrow()
                        .contentLength());

        HttpRequest emptyPost = HttpRequest.newBuilder(
                URI.create("https://example.com/tasks"))
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();
        System.out.println("empty-post-length="
                + emptyPost.bodyPublisher()
                        .orElseThrow()
                        .contentLength());
    }
}
~~~

Compile and run:

~~~bash
javac RequestChecksDemo.java
java RequestChecksDemo
~~~

You can use `javac --release 11 RequestChecksDemo.java` with a modern `javac` that still supports release 11 to check Java 11 syntax/API bounds.

**Verified stdout:**

~~~text
bad-uri-syntax=IllegalArgumentException
unsupported-scheme=IllegalArgumentException
relative-uri=IllegalArgumentException
bad-header-name=IllegalArgumentException
bad-header-value=IllegalArgumentException
null-header-value=NullPointerException
missing-uri=IllegalStateException
missing-business-data=IllegalArgumentException
valid-method=POST
valid-body-length=5
empty-post-length=0
~~~

### Step-by-Step Output Explanation

1. `URI.create("https://example.com/a b")` encounters a **raw space** in the URI and fails in the parser.
2. `ftp://example.com/a` is a generically valid URI, but `HttpRequest` does not accept the `ftp` scheme.
3. `/tasks` is a relative URI, lacking sufficient info to act as an HTTP target.
4. `Bad Header` is not a valid token header name.
5. Value `"ok\r\nInjected: yes"` contains CRLF and is rejected.
6. `null` is not a valid header value string.
7. `build()` without a URI throws `IllegalStateException`, matching the Java 11 Javadoc contract.
8. A whitespace-only string is rejected by the **application-defined validator**; no request needs to be built or sent.
9. A valid request uses POST; `"Hello"` encodes in UTF-8 to **5 bytes**, so `BodyPublisher.contentLength()` is 5.
10. `noBody()` is not a builder error; the declared body length is **0 bytes**.

Every check above only constructs objects and performs validation. **There is no `HttpClient.send` call, no need to reach `example.com`, and no HTTP request sent over the Internet.** This characterizes unit tests for request structure.

**Portability note:** We assert **exception types and API behavior** for the specified cases, not the entire `exception.getMessage()`, since message text can vary across JDK versions/distributions. Do not assume these exact fixed results apply to every implementation-restricted header.

## 7. Integration Testing: Request Builds Fine, Yet Server Rejects the Data

A test that only calls the builder cannot prove the server accepts the payload per the business contract. For example:

- `POST` with body `"hello"` but **no `Content-Type`** — the builder succeeds.
- `POST` with `Content-Type: text/plain` but an **empty body** — the builder succeeds.
- `POST` with **proper header and non-empty body** — the server can create the resource.

To test these branches reproducibly, spin up a **loopback HTTP server** in a standalone Java program. No Internet needed. The test server explicitly defines: missing `Content-Type` → 415; empty body → 400; valid → 201. That is the **test server's contract**, not a rule that all real APIs must use these exact codes.

Create file **`HttpRequestContractDemo.java`**:

~~~java
import com.sun.net.httpserver.HttpServer;

import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class HttpRequestContractDemo {
    public static void main(String[] args) throws Exception {
        // Local server, port 0 lets the OS pick an available port.
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/messages", exchange -> {
            try {
                String type = exchange.getRequestHeaders()
                        .getFirst("Content-Type");

                // This fixture only receives very short test-generated strings.
                byte[] bytes;
                try (InputStream input = exchange.getRequestBody()) {
                    bytes = input.readAllBytes();
                }

                int status = type == null
                        ? 415
                        : bytes.length == 0 ? 400 : 201;
                String answer = status == 415
                        ? "missing-type"
                        : status == 400 ? "missing-body" : "created";

                byte[] reply = answer.getBytes(StandardCharsets.UTF_8);
                exchange.sendResponseHeaders(status, reply.length);

                try (var output = exchange.getResponseBody()) {
                    output.write(reply);
                }
            } finally {
                exchange.close();
            }
        });

        server.start();

        try {
            URI endpoint = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/messages");

            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(3))
                    .build();

            // Has body, missing Content-Type.
            HttpRequest noType = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(5))
                    .POST(HttpRequest.BodyPublishers
                            .ofString("hello"))
                    .build();

            // Has Content-Type, empty body.
            HttpRequest empty = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(5))
                    .header("Content-Type",
                            "text/plain; charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers.noBody())
                    .build();

            // Proper Content-Type and non-empty content.
            HttpRequest valid = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(5))
                    .header("Content-Type",
                            "text/plain; charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers
                            .ofString("hello"))
                    .build();

            for (HttpRequest request :
                    new HttpRequest[] {noType, empty, valid}) {
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString(
                                StandardCharsets.UTF_8));

                System.out.println(
                        response.statusCode() + ":"
                        + response.body());
            }
        } finally {
            server.stop(0);
        }
    }
}
~~~

Run on a **full JDK with the `jdk.httpserver` module**:

~~~bash
javac --add-modules jdk.httpserver HttpRequestContractDemo.java
java --add-modules jdk.httpserver HttpRequestContractDemo
~~~

**Verified stdout against the fixture:**

~~~text
415:missing-type
400:missing-body
201:created
~~~

### Why Is This Test Different from the Section 6 Test?

- In all three branches, `HttpRequest.Builder.build()` **succeeds**. Errors are only detected at the **server contract** when actually sent.
- `HttpClient.send(...)` **does not throw an exception** merely because the HTTP status is 415 or 400. It returns `HttpResponse<String>`, and the application inspects `statusCode()`.
- `HttpServer` in `com.sun.net.httpserver` is a testing API in the JDK `jdk.httpserver` module, not part of `java.net.http`. Using a local server keeps tests deterministic without depending on public services.
- `InputStream.readAllBytes()` on the **fixture** side is only safe here because the test itself generates tiny fixed bodies. **Never copy unbounded reads like this into a server handling real uploads**: enforce size limits before and while reading the body.
- `server.stop(0)` runs in `finally` to release the server after testing. In larger applications, fixtures are normally wrapped in test framework setup/teardown.
- HTTP statuses 400/415/201 here are **assumptions coded into the test server**. For real APIs, the status might be `422` or another payload; consult the endpoint contract instead of guessing.

**Why not hit the Internet right away?** Unit and local integration tests must be fast and reproducible, independent of DNS, TLS, rate limits, proxy setups, or third-party availability. End-to-end tests against real systems are still valuable, but belong in a separate test tier with clear environment controls.

## 8. Designing a Systematic Test Matrix

A high-quality test suite covers **happy paths**, **negative paths**, and **boundary cases**, not just one bad URI and one bad header.

### Group A — URI

| Test Case | Input | Expectation |
| --- | --- | --- |
| Valid HTTP/HTTPS URL | `https://example.com/tasks` | Request builds; does not assert server exists |
| Invalid URI syntax | `https://example.com/a b` | `URI.create` rejects |
| Incomplete percent-encoding | e.g., `https://example.com/%ZZ` | Parser rejects syntax |
| Unsupported scheme | `ftp://example.com/x` | Builder rejects |
| Relative URI | `/tasks` | Builder rejects as HTTP target |
| Missing URI | `newBuilder().build()` | `IllegalStateException` |
| Valid URI missing `id` | `https://example.com/tasks?id=` | Validator or API rejects per contract |
| Policy-blocked host | User-supplied loopback/private address | App/network policy rejects, not just parser |

### Group B — Header

| Test Case | Input | Expectation |
| --- | --- | --- |
| Standard header name | `X-Trace-Id: abc123` | Builder accepts |
| Name with space | `Bad Header` | `IllegalArgumentException` |
| Name with control character | Name containing `\n` | Builder rejects |
| CRLF value | `"x\r\nAnother: y"` | Builder rejects |
| `null` header value | `null` | `NullPointerException` |
| `headers(...)` missing a value | 3 arguments instead of pairs | `IllegalArgumentException` |
| Repeated header | `header("X-Tag","a")` twice | Check value list per contract |
| Single-value-only header | Two `Authorization` or similar business headers | Validator/contract, do not assume builder forbids |
| App-supplied `Content-Length` | Any value | Implementation may restrict; test per Javadoc, do not force portability |

### Group C — Missing Data

| Test Case | Scenario | Expectation |
| --- | --- | --- |
| `null` content | `createMessage(uri, null)` | Validator rejects |
| `""` or `"  "` content | Required text field | Validator rejects |
| Valid content | `"Hello"` | Builds POST with 5-byte `BodyPublisher` |
| Empty POST body | `noBody()` | Builder accepts; server may return 400 |
| Missing `Content-Type` | POST with body | Builder accepts; server may return 415 |
| Missing auth | No header/token | Server/auth layer reports per API |
| JSON missing field | `{}`, `{"name":null}` | Schema validator or server decides |
| Missing query param | URL lacking `id` | Validator/endpoint per contract |
| Valid-looking yet oversized data | Body or field exceeds cap | Validator/server enforces size limit |

Negative tests should assert **at the right error layer**. Do not write a test saying "calling builder with JSON missing `name` must throw `IllegalArgumentException`" if the application has no validator for `name`.

## 9. Writing Standard Unit Tests in a Project Using JUnit 5

The demos in Sections 6–7 run standalone on Java 11 with zero external dependencies. In a real project already using **JUnit Jupiter (JUnit 5)**, the same ideas can be organized into independent test methods:

~~~java
// Illustrative snippet for a JUnit Jupiter test class; will not run standalone
// without the org.junit.jupiter dependency and corresponding imports.
@Test
void rejectsInvalidHeaderName() {
    assertThrows(IllegalArgumentException.class,
            () -> HttpRequest.newBuilder()
                    .header("Bad Header", "value"));
}

@Test
void acceptsExplicitlyEmptyPostAtBuilderLevel() {
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://example.com/tasks"))
            .POST(HttpRequest.BodyPublishers.noBody())
            .build();

    assertEquals("POST", request.method());
    assertEquals(0L, request.bodyPublisher()
            .orElseThrow().contentLength());
}
~~~

You must import `org.junit.jupiter.api.Test`, `org.junit.jupiter.api.Assertions.assertThrows`, `assertEquals`, plus `URI` and `HttpRequest`; the test file needs an enclosing class. **Do not** treat this snippet as "immediately runnable Java SE code" without configuring JUnit.

Sensible organization:

- Each invalid input kind gets a descriptive **test name**, not `testError1`.
- Use `assertThrows` and assert only the exact **exception type** guaranteed by the API; if checking a message generated by your own validator, assert **your application's** message.
- For bad URIs or bad header syntax, **no HTTP server is needed**; pure object-creation tests are fast and deterministic.
- For API server rules, run a **mock/local server with deterministic responses** to verify status codes and error bodies.
- Use parameterized tests for multiple bad URIs/names as cases grow. Avoid tedious manual copy-pasted tests.
- Never blindly use `assertThrows(Exception.class, ...)` everywhere: that loses the ability to detect when a validation failure accidentally turns into a network error or vice versa.

## 10. Testing the Right Boundaries for Async and Request Sending

This lesson covers **testing `HttpRequest` construction**; most structural errors happen **before** `HttpClient.send` or `sendAsync`.

- If the error is in `URI.create` or `header`, the method can throw **immediately when the builder is called**. Do not create a fake `CompletableFuture` to await an error that is already synchronous.
- If the error is the server returning `400/415/422`, both `send` and `sendAsync` receive an **HTTP response** (when the network works normally); the application must inspect `statusCode()`.
- If the error is timeout, DNS, connection, or TLS, that is an **I/O** failure—typically `IOException` on `send` or exceptional completion of the future on `sendAsync`. Test these separately so URI/header contract tests do not become timing-dependent.
- If a request has a publisher reading from a file/stream, `build()` may succeed while errors creating/reading the body occur **during sending**; do not treat a successful `build()` as proof that outgoing bytes are guaranteed.
- If client/server use redirects, auth/proxies, or filters, the actual request sent may differ from expected; integration tests must verify those specific policies.

**Testing rule:** first classify which errors are visible on the **request object**, which are only visible in the **server response**, and which manifest in **I/O**. Then pick the matching test scope.

## 11. Error Messages and Safe Input Handling

A business request-builder function should reject missing data **as early as possible**, where the full contract is known:

~~~java
static String requireNonBlank(String value, String fieldName) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(
                fieldName + " must not be blank");
    }
    return value;
}
~~~

This is an **illustrative method** suitable for a service/utility class. It does not validate complex formats such as email, JSON schema, UUID, or length limits; each data type needs its own validator.

Practical rules:

1. Never let exception messages accidentally include **API keys, Authorization headers, passwords, tokens, or full bodies containing personal data**.
2. When logging URIs, consider redacting sensitive query parameters and stripping credentials from URIs.
3. For user-supplied URI errors, return appropriate messages like "Invalid URL" or "Host not allowed"; do not expose internal system details.
4. Validate scheme/host/port/redirects for untrusted URLs, especially in server-side applications. **A syntactically valid URI is not enough to prevent SSRF.**
5. Cap header length, field length, query length, body size, item count, and processing time per application/server policy.
6. Programmatically constructed header names should come from constants or an allowlist, rather than concatenating directly from user input.
7. Never manually set JDK-managed headers like `Content-Length` just to "fix an error"; use the proper `BodyPublisher` so the system computes the right length.
8. For resource-creating POSTs, avoid blind retries on timeouts since the server may have processed part or all of the request; use idempotency per the API contract when needed.

## 12. Common Misconceptions

| Misconception | What Is Wrong? | Right Approach |
| --- | --- | --- |
| "If `URI.create` succeeds, the HTTP endpoint is valid." | Only checks URI syntax, not server or policy | Test policy and endpoint separately |
| "Relative URI `/x` works directly with Java HttpClient." | Not a complete HTTP target URI | Construct a valid absolute HTTP/HTTPS URI |
| "Header names with spaces still work." | Header names must be protocol-valid tokens | Use valid names and write negative tests |
| "The JDK allows newlines in header values." | CR/LF enables header injection | The header builder rejects bad values |
| "`null` and empty header values are the same." | `null` is a missing object; `""` has distinct semantics | Test `null` separately; validator decides on empty |
| "`headers(...)` can take an odd number of strings." | API expects name/value pairs | Pass pairs in exact order |
| "Without `Content-Type`, `build()` must throw." | Builder does not know endpoint contract | Set header when needed; test server status |
| "POST without a body is always rejected by Java." | `BodyPublishers.noBody()` is valid | Separate protocol rules from business rules |
| "Empty string means `bodyPublisher` is null." | `ofString("")` is still a 0-byte publisher | Test content length and contract separately |
| "`HttpRequest` detects missing JSON fields itself." | Builder does not parse JSON | Validate DTO/schema or on server |
| "HTTP 400/415 throws `IllegalArgumentException`." | HTTP responses are not builder errors | Check `HttpResponse.statusCode()` |
| "JDK exception messages are immutable." | Can vary across JDK versions/implementations | Assert meaningful exception types and states |
| "`build()` succeeding guarantees sending succeeds." | Has not tested network/TLS/server or body publisher | Test sending separately, handle I/O and responses |
| "Tests must call real Internet APIs to be realistic." | Makes tests slow and flaky | Offline unit tests, loopback integration tests |
| "For bad input, catch `Exception` and ignore it." | Hides logic bugs and masks error scope | Separate validation, HTTP status, and I/O clearly |

## 13. Checklist for a Pull Request Containing HttpRequest

- [ ] Every request has a valid target URI; tested URI syntax, schemes, and missing URIs.
- [ ] User-supplied URIs are checked against security policy, not just parsed.
- [ ] Header names/values obey syntax, avoiding control characters and `null` data.
- [ ] No assumptions that JDK-managed headers can all be set manually.
- [ ] Required business fields are validated independently of `HttpRequest.Builder`.
- [ ] Dedicated tests exist for empty bodies, `BodyPublishers.noBody()`, and valid bodies.
- [ ] `Content-Type` and `Accept` are declared per API contract when required.
- [ ] Builder unit tests **make zero network calls**; server integration tests use a deterministic fixture.
- [ ] HTTP error tests inspect `statusCode()` and response messages rather than expecting builder exceptions.
- [ ] Tests do not depend on exact JDK exception messages, external DNS, flaky timeouts, or nondeterministic request order.
- [ ] Code runs on Java 11+ and avoids HttpRequest features introduced only in newer JDKs.

## 14. Self-Check Questions

**Question 1.** Where is the URI string `"https://example.com/a b"` rejected?

**Answer:** `URI.create` rejects raw spaces; you get an `IllegalArgumentException` before touching the HTTP builder. Path components must be properly encoded.

**Question 2.** `URI.create("ftp://example.com/file")` succeeds, so will `HttpRequest.newBuilder(uri)` send an HTTP request?

**Answer:** No. Generic URIs can use `ftp`, but the HTTP Client only accepts appropriate HTTP/HTTPS schemes; the builder rejects unsupported schemes with `IllegalArgumentException`.

**Question 3.** The header name `"Bad Header"` is invalid; do you need to start an HTTP server to test it?

**Answer:** No. `header(...)` rejects it immediately; a pure unit test suffices.

**Question 4.** Is `POST(BodyPublishers.noBody())` automatically rejected by Java 11?

**Answer:** No. It describes a POST sending zero body bytes. If an endpoint requires a body, an application validator or the server must enforce that rule.

**Question 5.** Without `Content-Type` on a POST that has a body, what is the default exception?

**Answer:** No mandatory exception is thrown by the builder solely for omitting this header. The server may return `415`, `400`, or another behavior per contract; server tests must state expectations explicitly.

**Question 6.** Why does `HttpClient.send` returning a `400` response not mean the builder test was wrong?

**Answer:** Because the request may be syntactically valid while the server rejects the payload. That is an **HTTP outcome**; the client reads `statusCode()` and handles it per business logic.

**Question 7.** When testing errors, should you assert verbatim JDK-generated strings like `"invalid header..."`?

**Answer:** Generally no. Assert the **exception type** and contract conditions; specific JDK message text is not a stable application interface.

## Official References Still Applicable

- [`HttpRequest.Builder` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): `uri`, `header`, `headers`, `setHeader`, `POST`, `build`, and documented exceptions.
- [`HttpRequest` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.html): `newBuilder`, `bodyPublisher()`, and immutable requests.
- [`HttpRequest.BodyPublishers` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): `noBody()`, `ofString(...)`, and `contentLength()`.
- [`URI` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URI.html): syntax and creating/parsing URIs.
- [`HttpClient` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): `send` and handling HTTP outcomes.
- [`HttpServer` — JDK 11](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): loopback server test fixture in the JDK `jdk.httpserver` module.
- [`HttpRequest.Builder` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): verifying core APIs remain supported; this lesson does not use features exclusive to JDK 26.

**Key takeaway:** A good test identifies **who is responsible for detecting invalid data**. `URI` handles syntax, `HttpRequest.Builder` handles request structure, validators handle business rules, the server returns status codes per contract, and `HttpClient` handles network communication. Separating these layers keeps Java 11+ tests accurate, fast, deterministic, and easy to maintain.