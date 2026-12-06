# Parsing a URL and Identifying What Is Sent in the Request

When a user enters a URL into a browser or a Java application creates an `HttpRequest`, is **the entire URL copied verbatim into the HTTP request line**? **Not in every case.** For a typical request sent directly to the origin over HTTP/1.1, the **path and query** go into the *request target*; the **host and port** are represented in `Host`; the **scheme** determines how the connection is made (HTTP or HTTPS) rather than being written into an origin-form request target; and the **fragment after `#` is not sent to the server**.

For example, the URL:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

is parsed differently from the corresponding HTTP/1.1 request:

```http
GET /v1/books/42?lang=vi&fields=id%2Ctitle HTTP/1.1
Host: api.example.test:8443
Accept: application/json

```

You see `/v1/books/42` and the query in the first line, `api.example.test:8443` in `Host`, and **no `#reviews`**. The method `GET` and `Accept` are information **of the HTTP request**, not built-in components inside the URL.

This is a **capstone hands-on practice** in the HTTP request–response fundamentals module. You will **break down URL components**, **predict the outgoing message**, and **verify with real traces** via `curl`, browser DevTools, or Java 11+ `URI`/`HttpClient`. The lesson also examines edge cases across HTTP/1.1, HTTP/2, HTTP/3, proxies, CONNECT, percent-encoding, redirects, and caching so you avoid memorizing a single pattern and misapplying it.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

1. Identify **scheme, authority, userinfo, host, port, path, query, and fragment** in an HTTP(S) URL.
2. Distinguish between **URL**, **request target**, **request header fields**, **request body**, and **connection information**.
3. Write a proper `GET /path?query HTTP/1.1` request line and `Host` for a direct request to an origin.
4. Understand how a URL is represented via **pseudo-headers** in HTTP/2 and HTTP/3.
5. Explain why **fragments are not sent to the server**, whereas queries can be sent, and why the **method is not inside the URL**.
6. Spot errors involving encoding, IPv6, ports, relative URLs, proxies, caching, or redirects.
7. Collect traces, build analysis tables, and solve exercises with answer keys.

**Deliverables:** A URL breakdown table; one or more request–response pairs from the lab; a Mermaid diagram illustrating the path; a comparison table of **"present in URL / where it appears in HTTP / not sent"**; and self-check answers with explanations.

## 2. Structure of an HTTP(S) URL

Consider the main example:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

```text
  https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
  └─┬─┘   └──────┬─────────┘ └┬┘└────┬─────┘ └──────────┬──────────┘ └──┬──┘
 scheme          host          port    path              query          fragment
            └──────── authority ──────────┘
```

| Component | Value | Purpose |
| --- | --- | --- |
| **Scheme** | `https` | Selects the access mechanism; HTTPS requires appropriate connection security |
| **Authority** | `api.example.test:8443` | Identifies the authority of the resource |
| **Host** | `api.example.test` | Host name used for routing; may require DNS |
| **Port** | `8443` | TCP or QUIC port depending on protocol; non-default port in this example |
| **Path** | `/v1/books/42` | Identifies the resource path within the target URI |
| **Query** | `lang=vi&fields=id%2Ctitle` | Query string; its content/meaning is interpreted by the application |
| **Fragment** | `reviews` | Client-side reference to a section or state; **not sent in the HTTP request** |

**Distinguishing delimiters:** `:` in `https:` terminates the scheme, `//` starts the authority, `:` after the host starts the port, `?` starts the query, and `#` starts the fragment. Characters in real data may be percent-encoded; you cannot simply split on every `:` or `/` and assume correct parsing.

### 2.1. Authority May Contain Userinfo

General URI syntax allows authority in the form:

```text
[userinfo@]host[:port]
```

Example **for syntax analysis only, not recommended for use**:

```text
https://alice:example-password@api.example.test:8443/v1/books/42
```

Here `alice:example-password` is **userinfo** in the URL; it is **not** a value to copy into `Host`. In practice, browsers or clients may reject or specially handle URLs with userinfo. **Do not put passwords/tokens in URLs**: they can leak via logs, history, error reports, or other channels.

**Lab recommendation:** Use URLs without userinfo. Choose appropriate HTTP authentication via request headers and properly designed security mechanisms.

## 3. Which Components Actually Appear in an HTTP Request?

The answer depends on the **protocol version** and **whether connecting to an origin or a forward proxy**. For an HTTP/1.1 request **sent directly to an origin**, the typical form is **origin-form**.

| Part of URL or Request | Direct HTTP/1.1 to Origin | Notes |
| --- | --- | --- |
| Scheme `https` | **Not in the origin-form request target** | Determines connection/security; may appear in other request forms |
| Host `api.example.test` | **`Host: api.example.test:8443`** field | Not merged into `/v1/books/42` |
| Port `8443` | Included in `Host` because the URL specifies an explicit port | Also determines the connection target |
| Path `/v1/books/42` | **Yes**, in the request line | Path may need normalizing to `/` if empty in HTTP origin-form |
| Query `lang=vi&fields=id%2Ctitle` | **Yes**, after `?` in the request target | Not a request body |
| Fragment `reviews` | **Not sent** | Not automatically placed in request line, `Host`, or body |
| Method `GET` | In the request line | **Not inside the URL** |
| `Accept` | Request header field if sent by client | Not auto-generated from query `fields=...` |
| Request body | Separate content section if method/request carries content | A URL does not automatically turn into a JSON body |

**HTTP/1.1 origin-form:**

```http
GET /v1/books/42?lang=vi&fields=id%2Ctitle HTTP/1.1
Host: api.example.test:8443
Accept: application/json

```

**The URL in the address bar** may still show `#reviews`; this is client-side information. A server cannot tell from a normal HTTP request target which fragment the user is viewing unless the application **explicitly sends that information in a separate request**.

### 3.1. Host Is Not Equivalent to Path

`Host` helps the origin or gateway route to the right virtual host. Two URLs with different hosts but the same path:

```text
https://api-a.example.test/items/42
https://api-b.example.test/items/42
```

can select **two different resources or applications**. Do not record only `/items/42` and assume the two requests are identical.

### 3.2. Query Is Not an HTTP Request Body

Example:

```http
GET /search?q=java%20http&lang=vi HTTP/1.1
Host: search.example.test

```

The client sent the query in the **request target**, even though the request **has no body**. Conversely:

```http
POST /search HTTP/1.1
Host: search.example.test
Content-Type: application/json
Content-Length: 12

{"q":"java"}
```

This is a `POST` request with a **12-byte ASCII** JSON body; the URL has no `q=java` query. An application may support one or both approaches, but **the business meaning is decided by the endpoint**—HTTP does not automatically convert a query into a body.

## 4. Step-by-Step Template for Analyzing a URL

Apply this **7-question** sequence to the example URL:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

1. **What is the scheme?** `https` → requires an appropriate secure connection to the endpoint.
2. **What is the authority?** `api.example.test:8443` → host and port.
3. **What is the path?** `/v1/books/42`.
4. **What is the query?** `lang=vi&fields=id%2Ctitle` → stays in the request target; `%2C` preserves the encoded comma meaning.
5. **What is the fragment?** `reviews` → stripped from what is sent to the HTTP server.
6. **Where do the method and request headers come from?** Created by the browser/Java/curl; you **cannot** infer `GET` or `POST` from the URL alone.
7. **Which request line/headers are sent?** With HTTP/1.1 origin-form and method GET chosen by the caller:

```http
GET /v1/books/42?lang=vi&fields=id%2Ctitle HTTP/1.1
Host: api.example.test:8443

```

**Conclusion:** Some **URL data does not appear on the wire as an intact full URL string**, yet the server still knows the authority and communication context through request and connection information. Do not infer from "scheme does not appear in the request line" that HTTPS does not exist or is unknown to the server.

## 5. URL Edge Cases That Often Trip Up Labs

### 5.1. Empty Path: Request Target Is Usually `/`

The URL:

```text
https://example.test
```

has no explicit path. For HTTP/1.1 sent directly to the origin, the request target when accessing the root resource is:

```http
GET / HTTP/1.1
Host: example.test

```

With the URL:

```text
https://example.test?tab=docs#top
```

the typical request is:

```http
GET /?tab=docs HTTP/1.1
Host: example.test

```

**Do not** send `GET ?tab=docs HTTP/1.1` in origin-form for this example; an empty path is represented as `/`, and the fragment `top` is not sent.

### 5.2. Empty Query Differs from Absent Query

```text
https://example.test/a
https://example.test/a?
```

The second URL has a **`?` delimiter** with no query characters following it. How URIs/clients/servers handle this difference can depend on parser and normalization rules, so rely on the **raw query** and actual traces if the distinction matters. Do not automatically conclude both requests route identically in every system.

### 5.3. `#` Is Not Sent; `%23` Can Be Sent

Compare:

```text
https://example.test/search?q=part#one
https://example.test/search?q=part%23one
```

In the first URL, `one` is the **fragment**; the raw query is only `q=part`. In the second URL, `%23` is a percent-encoded `#` **inside the query value** and can be sent to the server.

The two corresponding request targets:

```http
GET /search?q=part HTTP/1.1
Host: example.test

```

```http
GET /search?q=part%23one HTTP/1.1
Host: example.test

```

**Do not** treat these two URLs as equivalent in what the HTTP server sees.

### 5.4. A `?` Inside the Query Does Not Necessarily Start a New Query

```text
https://example.test/search?q=why?how#section
```

Before `#`, the raw query can be `q=why?how`. The first `?` separates path from query; subsequent `?` characters can be **query data**, depending on URI syntax. Do not split a URL into three query strings just because you see multiple `?` marks.

## 6. Percent-Encoding: Distinguishing Raw Bytes from Decoded Values

In URIs, special or non-ASCII characters are typically represented using **percent-encoding**. Example:

```text
http://127.0.0.1:8080/search?q=c%C3%A0%20ph%C3%AA&lang=vi#details
```

| Component | Raw Text in URL | Interpretation |
| --- | --- | --- |
| Path | `/search` | Path of the request target |
| Raw query | `q=c%C3%A0%20ph%C3%AA&lang=vi` | Appears after `?` in the request target |
| Value when URL-decoded as UTF-8 | `cà phê` | Example parameter value of `q` at the application layer |
| Fragment | `details` | Not sent over HTTP |
| Raw `%20` | Encoded space byte | Not a literal space in the request line |
| Raw `%C3%A0` | UTF-8 bytes of `à` | Not three characters the server guesses from the URL by arbitrary rules |

Typical HTTP/1.1 request target:

```http
GET /search?q=c%C3%A0%20ph%C3%AA&lang=vi HTTP/1.1
Host: 127.0.0.1:8080

```

**Crucial:** Do not use `String.length()` of a Unicode string to compute `Content-Length` for a request body; `Content-Length` is the number of **content bytes**, not Java character count. Queries do not have a separate `Content-Length` in the request line.

### 6.1. `+` and Space Are Not Universally Identical

```text
/search?q=java+http
/search?q=java%20http
/search?q=java%2Bhttp
```

In URI syntax, `+` is a query character. Under **`application/x-www-form-urlencoded`** rules, a parser may interpret `+` as a space and `%2B` as a literal plus sign. **Do not assume** every API parses queries using form-urlencoded rules, or that the three request targets above mean the same thing.

### 6.2. Percent-Encoded Slash and Dots

```text
/files/a%2Fb
/files/a/b
/a/../b
```

The first two paths may be handled differently by routers/backends; `%2F` should not be blindly decoded before determining path segments. Paths containing `..` may be normalized during URL resolution. **Always observe the actual raw request target** rather than assuming a URI parser or client preserves every input character verbatim in all cases.

## 7. Host, Port, IPv6, and Internationalized Domain Names

### 7.1. Default Port vs. Explicit Port

The URLs:

```text
http://example.test/a
https://example.test/a
https://example.test:8443/a
```

have **different connection schemes/ports**. HTTP commonly uses port 80 and HTTPS uses 443, though URLs can specify other ports. When a port is **explicitly written** in the URI, the corresponding authority/`Host` must be handled appropriately; in the third example:

```http
GET /a HTTP/1.1
Host: example.test:8443

```

Do not drop `:8443`: it is a non-default port and may point to a different service.

### 7.2. IPv6 Literals Have Square Brackets

```text
http://[::1]:8080/api/items/42
```

Here **Host** is the IPv6 loopback address `::1`, and the square brackets delimit the host so colons inside the address are not confused with the port colon. HTTP/1.1 request:

```http
GET /api/items/42 HTTP/1.1
Host: [::1]:8080

```

The lab server later in this lesson only binds to `127.0.0.1` (IPv4), so this IPv6 example is for **syntax analysis**, not a promise that the lab server responds on `[::1]`.

### 7.3. Hostnames Containing Unicode

Internationalized domain names can be represented via **IDNA/Punycode**. Do not arbitrarily copy a Unicode hostname string into `Host` bytes and assume every HTTP client/server accepts it. Java's `URI.getHost()` may return `null` for certain non-standard or unnormalized authorities; validate and use proper IDN handling when needed.

## 8. Relative URLs: Base URI Must Be Known Before Inferring Request Target

A relative reference **is not a full absolute URL**. It needs a base to resolve the final URI.

Suppose the base is:

```text
https://docs.example.test/v1/guides/page.html
```

Relative reference:

```text
../books/42?lang=vi#intro
```

After resolving per URI rules, the final URI is:

```text
https://docs.example.test/v1/books/42?lang=vi#intro
```

Origin-form request:

```http
GET /v1/books/42?lang=vi HTTP/1.1
Host: docs.example.test

```

**Only after resolution** can you determine the exact host, path, query, and fragment. Do not send literal `../books/42?lang=vi#intro` as the request target from the root page without considering the base.

A relative reference consisting only of a fragment, such as `#intro`, usually only changes client-side position or state and **may not trigger a new HTTP request**. This is an important observation when using DevTools.

## 9. Important Exception: Requests to a Proxy Are Not Always Origin-Form

All previous examples used HTTP/1.1 requests sent **directly to the origin**. HTTP/1.1 has other request-target forms. To analyze accurately, you must know **who the client is talking to and what operation it is performing**.

| Request-Target Form | Example Request Line | When Used? |
| --- | --- | --- |
| **origin-form** | `GET /items/42?lang=vi HTTP/1.1` | Most requests to an origin |
| **absolute-form** | `GET http://example.test/items/42?lang=vi HTTP/1.1` | Normal requests sent to an HTTP **forward proxy** |
| **authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Establishing a tunnel through a proxy via `CONNECT` |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | `OPTIONS` targeting the server as a whole, not a specific path |

### 9.1. Absolute-Form When Using an HTTP Forward Proxy

```http
GET http://origin.example.test:8080/items/42?lang=vi HTTP/1.1
Host: origin.example.test:8080

```

Here the request line **contains the scheme and authority** because the client sends the request to a proxy using **absolute-form**. Never apply the rule "scheme never appears in the request line" to all HTTP/1.1 requests.

The proxy needs to know which origin is the destination. `Host` still reflects the target URI per the rules. The TCP peer address the client connects to may be the **proxy**, not `origin.example.test`.

### 9.2. CONNECT: Target Is an Authority, Without Path/Query

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

The request target is **authority-form**; the client asks the proxy to establish a tunnel to the host/port. If the proxy accepts, it may return a success response, after which the bytes on the tunnel carry the inner protocol. For HTTPS through an HTTP proxy, the client can run TLS through the tunnel and then send encrypted HTTP messages to the origin.

**Do not draw CONNECT like GET to `/api.example.test:443`**. In HTTP/2, CONNECT is represented using the appropriate pseudo-headers, not a literal HTTP/1.1 request line.

### 9.3. OPTIONS *: Requesting Options for the Server as a Whole

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

The `*` here is the **asterisk-form request target** for `OPTIONS`, different from the wildcard `If-Match: *` or `If-None-Match: *` in conditional requests.

## 10. How Do HTTP/2 and HTTP/3 Convey a URL?

HTTP/2 and HTTP/3 **preserve HTTP semantics** but do not send a `GET /... HTTP/1.1` request line on the wire like HTTP/1.1. The corresponding details are placed in **pseudo-header fields**.

For the example URL:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

a **logical** representation of an HTTP/2 request:

```text
:method: GET
:scheme: https
:authority: api.example.test:8443
:path: /v1/books/42?lang=vi&fields=id%2Ctitle
accept: application/json
```

This is a **human-readable illustration**, not literal wire bytes. HTTP/2 uses HEADERS and DATA frames with HPACK header compression; HTTP/3 uses QPACK and QUIC streams.

| Component | HTTP/1.1 Origin-Form | Normal HTTP/2 and HTTP/3 |
| --- | --- | --- |
| Method `GET` | Request line | `:method` |
| Scheme `https` | Not in origin-form request target | **`:scheme: https`** |
| Authority/host:port | `Host` request field | **`:authority`** pseudo-header |
| Path and query | Origin-form request target | **`:path`** |
| Fragment `#reviews` | **Not sent** | **No fragment pseudo-header** |
| `Accept` | Regular field | Regular field `accept` |
| Request body if any | HTTP/1.1 message content | DATA frames on stream |

**Common confusion:** "Scheme is not in the HTTP/1.1 origin-form request line" **does not mean the scheme is always omitted from every HTTP representation**. In HTTP/2 and HTTP/3, `:scheme` is a normal request pseudo-header.

### 10.1. HTTP/3 Does Not Use TCP

HTTP/1.1 and HTTP/2 typically run over TCP; HTTPS adds appropriate TLS. HTTP/3 runs over **QUIC** with integrated TLS security, without a separate TCP handshake. Despite the different transport, `:path` still carries the path/query of the selected target **without the fragment**.

## 11. Diagram from URL to an Actual HTTP Request

The following Mermaid diagram illustrates **an HTTPS request to an origin when no connection exists yet**. DNS/TCP/TLS steps may be cached or reused; not every request opens a new connection.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Browser/Java client
    participant D as DNS resolver (if needed)
    participant O as HTTPS origin
    U->>C: Enter URL with ?query#fragment
    Note over C: Parse URI, keep fragment client-side
    opt Host resolution needed
        C->>D: Query IP address for host
        D-->>C: IP address
    end
    opt No suitable connection for HTTPS over TCP
        C->>O: TCP handshake
        C->>O: TLS handshake
    end
    C->>O: GET /v1/books/42?lang=vi&fields=id%2Ctitle
    Note over C,O: Authority via Host (h1) or :authority (h2)
    O-->>C: 200 + response headers + representation body
    C-->>U: Display content, may use #reviews
```

**Do not** draw a separate arrow "send `#reviews`" to the server. If a JavaScript application needs the fragment, it can read it in the browser; sending it afterward in a query or body is **an additional application behavior**, not a default HTTP step.

## 12. Standalone Lab: Java Server Displaying the Path/Query Actually Received

To verify directly instead of guessing, create `UrlTraceServer.java` in **your own study directory**. This is learner-ready code to copy and run, needing no Spring or external libraries.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class UrlTraceServer {
    static void handle(HttpExchange exchange) throws IOException {
        // Request URI on the server has NO fragment.
        System.out.println("method       = " + exchange.getRequestMethod());
        System.out.println("raw path     = " +
                exchange.getRequestURI().getRawPath());
        System.out.println("raw query    = " +
                exchange.getRequestURI().getRawQuery());
        System.out.println("raw fragment = " +
                exchange.getRequestURI().getRawFragment());
        System.out.println("Host         = " +
                exchange.getRequestHeaders().getFirst("Host"));

        byte[] body = "{\"ok\":true}".getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/", UrlTraceServer::handle);
        server.start();
        System.out.println("Listening on http://127.0.0.1:8080");
    }
}
```

**What the program shows:** The server logs **method, raw path, raw query, raw fragment, and Host** from the actual request. For normal browser/Java URLs, raw fragment on the server is `null`. The JSON response `{"ok":true}` is exactly **11 UTF-8 bytes**.

### 12.1. Compile and Start

```bash
javac --add-modules jdk.httpserver UrlTraceServer.java
java --add-modules jdk.httpserver UrlTraceServer
```

Keep the server terminal running. If port `8080` is occupied, change the port in the code and all test URLs. The server binds to `127.0.0.1` to accept only local connections in the lab; **do not expose the port to the Internet**.

### 12.2. Use curl to Inspect the Outgoing Request Line

```bash
curl --http1.1 -i -v \
  'http://127.0.0.1:8080/search?q=c%C3%A0%20ph%C3%AA&lang=vi#details'
```

In Bash, use quotes so the shell does not treat `&` as a background process operator. In Windows PowerShell, use `curl.exe` and appropriate quoting.

In the `-v` output, look for a request line similar to:

```http
GET /search?q=c%C3%A0%20ph%C3%AA&lang=vi HTTP/1.1
Host: 127.0.0.1:8080

```

The server may log:

```text
method       = GET
raw path     = /search
raw query    = q=c%C3%A0%20ph%C3%AA&lang=vi
raw fragment = null
Host         = 127.0.0.1:8080
```

That is the **expected output for the sample URL**, not data measured on your machine. Actual traces may contain extra headers, ports, or connection details chosen by the client/server.

**Verify the fragment:** Run the same request again changing only `#details` to `#summary`. As long as the part before `#` stays the same, the request target to the origin remains identical, and the server has no default way to know the fragment changed.

## 13. Java 11+: Parsing a URI and Sending a Fragmentless Request

Java provides `java.net.URI` for syntax parsing and `java.net.http.HttpClient` for sending HTTP requests. **A URI is syntax data**—it does not open a connection by itself. Importantly, `HttpRequest.Builder.uri(...)` in Java HttpClient **does not accept a URI containing a fragment**; you must use a fragmentless URI when building an HTTP request.

Complete example `UrlTraceClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class UrlTraceClient {
    public static void main(String[] args) throws Exception {
        String shownUrl =
                "http://127.0.0.1:8080/search"
                + "?q=c%C3%A0%20ph%C3%AA&lang=vi#details";

        URI shown = URI.create(shownUrl);
        System.out.println("scheme       = " + shown.getScheme());
        System.out.println("authority    = " + shown.getRawAuthority());
        System.out.println("host         = " + shown.getHost());
        System.out.println("port         = " + shown.getPort());
        System.out.println("raw path     = " + shown.getRawPath());
        System.out.println("raw query    = " + shown.getRawQuery());
        System.out.println("raw fragment = " + shown.getRawFragment());

        // Strip fragment from the sample URL BEFORE creating HttpRequest.
        int fragmentMarker = shownUrl.indexOf('#');
        String wireUrl = fragmentMarker < 0
                ? shownUrl
                : shownUrl.substring(0, fragmentMarker);
        URI target = URI.create(wireUrl);

        HttpClient client = HttpClient.newHttpClient(); // Java 11+
        HttpRequest request = HttpRequest.newBuilder(target)
                .header("Accept", "application/json")
                .GET()
                .build();

        System.out.println("method       = " + request.method());
        System.out.println("request URI  = " + request.uri());

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());
        System.out.println("HTTP version = " + response.version());
        System.out.println("status       = " + response.statusCode());
        System.out.println("body bytes   = " + response.body().length);
        System.out.println("body         = " +
                new String(response.body(), StandardCharsets.UTF_8));
    }
}
```

Run while the server is still active:

```bash
javac UrlTraceClient.java
java UrlTraceClient
```

In the example:

| Java Call | Expected Result |
| --- | --- |
| `shown.getScheme()` | `http` |
| `shown.getRawAuthority()` | `127.0.0.1:8080` |
| `shown.getHost()` | `127.0.0.1` |
| `shown.getPort()` | `8080` |
| `shown.getRawPath()` | `/search` |
| `shown.getRawQuery()` | `q=c%C3%A0%20ph%C3%AA&lang=vi` |
| `shown.getRawFragment()` | `details` |
| `request.uri()` | URL **without fragment** |
| `request.method()` | `GET` |
| `response.body().length` | **11 bytes** with the sample lab server |

**Important note:** `getRawQuery()` preserves percent-encoding; `getQuery()` returns the URI-parser decoded form, which does not mean a framework has parsed query parameters into a map. `getRawFragment()` only reports the **client-side input URI**, not a field received by the server.

### 13.1. Java URI Is Not a General-Purpose Parser for Arbitrary Input

`URI.create(...)` can throw `IllegalArgumentException` on invalid strings. Certain Unicode hostnames or malformed percent escapes may require preprocessing/normalization; do not use `String.split("/")` as a general URI parser. Real-world clients also enforce redirect, proxy, connection, and security policies.

### 13.2. Do Not Build Requests Using a URL That Still Has a Fragment

This snippet:

```java
URI withFragment = URI.create(
        "http://127.0.0.1:8080/search?q=java#details");

// Do not pass withFragment directly to HttpRequest.Builder.uri(...).
// Build a fragmentless URI according to client policy.
```

highlights that **the parser may retain the fragment for the application**, whereas **the HTTP request does not send the fragment**. An application can choose how to process the fragment before sending, rather than blindly passing the entire URL into an HTTP builder.

## 14. Browser Track: Observing the URL vs. the Network Request

If choosing DevTools, perform these steps:

1. Start the local server from Section 12, then open the browser.
2. Open **Developer Tools → Network** and enable **Preserve log** if you want to view multi-request chains.
3. Enter `http://127.0.0.1:8080/search?q=java%20http&lang=vi#details`.
4. Filter to the request to `/search` and inspect **Request URL**, **Request Method**, **Request Headers**, **Status Code**, and **Response Headers**.
5. Switch to the server terminal and compare the logged `raw path`, `raw query`, and `raw fragment`.
6. Change only `#details` to `#summary` and observe whether a new network request occurs; in many cases, changing only the fragment within the same document **does not re-request the resource**.

### 14.1. What Can Be Seen vs. What Cannot Be Claimed

| Observation Source | Useful Data | Limitations |
| --- | --- | --- |
| Address bar | Displayed URL, including fragment | Does not reflect exact HTTP bytes on the wire |
| DevTools Network | Method, URL, status, request/response headers, protocol if shown | UI may show full URL including fragment as app-level info; that does **not** prove the fragment was transmitted |
| Server log `getRequestURI()` | Target URI and raw path/query received by server | Cannot show the fragment that was never sent |
| `curl -v` | Observed HTTP/1.1 request line and headers | May differ due to proxy, HTTP version, auto-added headers |
| Java `URI` | Scheme, authority, host, port, raw path/query/fragment | Only parses the string; does not mean a request was sent |
| Java `HttpClient` response | HTTP version, status, headers, body | Does not by default expose raw wire bytes or DNS/TLS packets |

**Do not claim** that changing a fragment never triggers a request: website scripts can explicitly issue requests on `hashchange` or route changes. The accurate statement is that **a fragment is not part of the HTTP request target sent automatically**.

## 15. Redirects and Caches Can Change What Requests You See

### 15.1. Redirects Produce a New URL

Suppose the client calls:

```http
GET /old?lang=vi HTTP/1.1
Host: docs.example.test

```

The origin returns:

```http
HTTP/1.1 302 Found
Location: /new?lang=vi#intro
Content-Length: 0

```

When the user agent decides to follow the redirect, it **resolves `Location` into a new URI**, then sends **a new request**. For GET, the next request can be:

```http
GET /new?lang=vi HTTP/1.1
Host: docs.example.test

```

**`#intro` does not appear in the new request target**. Redirects can change the URL and how the next request is built; do not conclude every redirect preserves the method if you use other methods or `301`/`302`/`303`/`307`/`308`.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin
    C->>O: GET /old?lang=vi
    O-->>C: 302 + Location /new?lang=vi#intro
    Note over C: Resolve new URL; fragment stays client-side
    C->>O: GET /new?lang=vi
    O-->>C: 200 + representation
```

### 15.2. Cache Does Not Necessarily Trigger a New Network Request

Two URLs:

```text
https://docs.example.test/manual#intro
https://docs.example.test/manual#examples
```

share the same **target URI before the fragment**. When the browser changes only the fragment and content is already on the client, it may **not send a new HTTP request**. Caches use the **target URI** (along with method and response selection rules such as `Vary`) to decide whether to reuse a stored representation.

Different queries, such as `?lang=vi` and `?lang=en`, usually produce **different target URIs**. Do not treat every query as "browser-only metadata" and exclude it from the cache key.

### 15.3. Content Negotiation Does Not Replace Query

`Accept-Language: vi` is a **request header field**, not automatically generated from `?lang=vi`. An API may read the query and/or negotiation headers, depending on its contract. `Vary: Accept-Language` informs caches which header participates in representation selection; it does not rewrite the query.

## 16. Practicing Reading HTTP Traces Like an Investigation

Apply the following table template to **at least three URLs**. Fill it in using actual observations, not just theory.

| Column | What to Fill In |
| --- | --- |
| Input URL | URL string entered by user/application |
| Base URI (if relative reference) | URI used for resolution |
| Scheme | `http` / `https` |
| Authority, host, port | Separate all three; record explicit port if any |
| Raw path | String before `?` after authority |
| Raw query | String after `?` before `#` |
| Fragment | String after `#`, **not sent** |
| Method | `GET` / `POST` / actual method |
| HTTP version | HTTP/1.1, h2, h3, or unobserved |
| Target/`:path` | Actual request target or pseudo-header |
| Host/`:authority` | Authority transmitted in the request per version |
| Other fields | `Accept`, `Content-Type`, `If-None-Match`... if present |
| Request body | Yes/no, content type, byte count |
| Response | Status, headers, body or no body |
| Evidence source | DevTools, `curl -v`, Java client, server log |
| Assumptions or unobserved points | Proxy, cache, DNS, connection reuse... |

### 16.1. A Filled-In Sample Table

| Field | Value for Lab Request `/search` |
| --- | --- |
| Input URL | `http://127.0.0.1:8080/search?q=c%C3%A0%20ph%C3%AA&lang=vi#details` |
| Scheme | `http` |
| Authority | `127.0.0.1:8080` |
| Host | `127.0.0.1` |
| Port | `8080` |
| Raw path | `/search` |
| Raw query | `q=c%C3%A0%20ph%C3%AA&lang=vi` |
| Fragment | `details`, **not sent** |
| Method | `GET` |
| HTTP/1.1 request line | `GET /search?q=c%C3%A0%20ph%C3%AA&lang=vi HTTP/1.1` |
| Host field | `Host: 127.0.0.1:8080` |
| Request body | None |
| Lab response | `200 OK`, 11-byte JSON `{"ok":true}` |

## 17. Self-Directed Exercises by Level

### Exercise 1 — Basic URL Breakdown

**Prompt:** Analyze:

```text
https://catalog.example.test:9443/products/15?currency=VND&view=short#price
```

Fill in scheme, host, port, path, query, and fragment; write the HTTP/1.1 origin-form `GET` request and `Host`. **Hint:** The fragment is not sent.

### Exercise 2 — URL Without a Path

**Prompt:** Convert `https://example.test?mode=fast#start` into an HTTP/1.1 request line and `Host`. Explain why the request target must begin with `/`.

### Exercise 3 — Percent-Encoding

**Prompt:** Compare the request targets of these two URLs:

```text
https://example.test/find?q=one#two
https://example.test/find?q=one%23two
```

Explain how the data received by the server differs.

### Exercise 4 — IPv6

**Prompt:** Given `http://[::1]:8080/a/b?x=1#footer`, write the origin-form `GET` and `Host`. Answer: what are the square brackets around the hostname for?

### Exercise 5 — Relative URL

**Prompt:** Base `https://docs.example.test/a/b/page.html`, relative reference `../images/logo.png?size=small#caption`. Resolve the absolute URL and write the HTTP/1.1 request target.

### Exercise 6 — HTTP/2 Pseudo-Headers

**Prompt:** Convert `https://api.example.test:8443/items/9?fields=id%2Cname#info` into `:method`, `:scheme`, `:authority`, `:path` for an HTTP/2 GET.

### Exercise 7 — Forward Proxy

**Prompt:** An HTTP client sends a request through a forward proxy to `http://store.example.test:8080/items?limit=2`. Write the **absolute-form** request line and `Host`. Explain how it differs from origin-form.

### Exercise 8 — CONNECT

**Prompt:** A client wants an HTTPS connection to `secure.example.test:443` through an HTTP proxy. Write the HTTP/1.1 CONNECT request line and explain why `GET /secure.example.test:443` is not used.

### Exercise 9 — Verification via Server Log

**Prompt:** Run the lab, call `http://127.0.0.1:8080/demo?k=1#alpha`, then change it to `#beta`. Record `raw path`, `raw query`, and `raw fragment` on the server; explain why the fragment is absent from the log.

### Exercise 10 — Query Is Not a Body

**Prompt:** Compare:

```http
GET /search?q=java HTTP/1.1
Host: example.test

```

and:

```http
POST /search HTTP/1.1
Host: example.test
Content-Type: application/json
Content-Length: 12

{"q":"java"}
```

Identify method, query, content type, and request body. Do not assume the server must process both requests identically.

### Exercise 11 — Redirect

**Prompt:** `GET /old` returns `302 Location: /new?page=2#details`. The client follows the redirect with GET. Write the second request target and state whether the fragment appears in the second request.

### Exercise 12 — Reading the Difference Between DevTools and Wire Format

**Prompt:** DevTools shows protocol `h2` with a Request URL containing `#intro`. Can you conclude the server received a line `GET /path#intro HTTP/1.1`? Show the corresponding pseudo-headers and how to verify.

## 18. Model Answers for the 12 Exercises

**Exercise 1.**

| Field | Result |
| --- | --- |
| Scheme | `https` |
| Host | `catalog.example.test` |
| Port | `9443` |
| Path | `/products/15` |
| Query | `currency=VND&view=short` |
| Fragment | `price`, not sent |

```http
GET /products/15?currency=VND&view=short HTTP/1.1
Host: catalog.example.test:9443

```

**Exercise 2.** With an empty path in origin-form, use `/`:

```http
GET /?mode=fast HTTP/1.1
Host: example.test

```

Fragment `start` is not sent; HTTPS governs connection security without turning an origin-form target into a full URL.

**Exercise 3.** The first URL has raw query `q=one` and fragment `two`, so the request target is `/find?q=one`. The second URL has raw query `q=one%23two` and no fragment, so the request target is `/find?q=one%23two`. The two targets **are different**.

**Exercise 4.**

```http
GET /a/b?x=1 HTTP/1.1
Host: [::1]:8080

```

The square brackets distinguish colons `:` inside the IPv6 address from the port delimiter.

**Exercise 5.** The resolved URI is `https://docs.example.test/a/images/logo.png?size=small#caption`. The request target is `/a/images/logo.png?size=small`, and `Host: docs.example.test`; the fragment is not sent.

**Exercise 6.**

```text
:method: GET
:scheme: https
:authority: api.example.test:8443
:path: /items/9?fields=id%2Cname
```

There is no pseudo-header for `#info`. This is a logical representation, not HTTP/2 wire bytes.

**Exercise 7.**

```http
GET http://store.example.test:8080/items?limit=2 HTTP/1.1
Host: store.example.test:8080

```

This is absolute-form sent to a **forward proxy**; the request line includes the scheme and authority, unlike origin-form which carries only path/query.

**Exercise 8.**

```http
CONNECT secure.example.test:443 HTTP/1.1
Host: secure.example.test:443

```

CONNECT asks the proxy to establish a tunnel to the authority, rather than requesting a resource at path `/secure.example.test:443`.

**Exercise 9.** For two URLs differing only in fragment, expected raw path is `/demo`, expected raw query is `k=1`, and raw fragment on the server is `null`. Changing the fragment **does not automatically resend new data**; if a new request occurs, check whether user agent/script logic actively initiated it.

**Exercise 10.** `GET` has query `q=java` in the request target and **no request body**. `POST` has path `/search`, no query, a **12-byte** JSON request body `{"q":"java"}`, and `Content-Type: application/json`. The server decides processing logic per the API contract.

**Exercise 11.** If the client follows the redirect with GET, the second request is `GET /new?page=2 HTTP/1.1` with the appropriate `Host` for the origin. Fragment `details` does not appear in the request target; the client may use it locally.

**Exercise 12.** No. `h2` uses pseudo-headers `:method: GET`, `:scheme`, `:authority`, and `:path`; `:path` **does not** contain the fragment. DevTools often displays a user-facing URL, not a raw HTTP/1.1 request line. Cross-check server logs and the Network protocol column.

## 19. Self-Grading Rubric (100 Points)

| Category | Max Points | How to Achieve |
| --- | ---: | --- |
| Accurately split URL components | 20 | Accurate scheme, authority, host, port, path, query, fragment |
| Construct valid HTTP/1.1 origin-form | 20 | Request target has path/query, right `Host`; fragment excluded |
| Understand encoding and relative URLs | 15 | Distinguish `%23`/`#`, raw/decoded, resolve base URI |
| Distinguish HTTP/1.1, HTTP/2/3, and proxy | 15 | Origin-/absolute-/authority-/asterisk-form, correct pseudo-headers |
| Practical evidence | 15 | Traces from `curl`/DevTools/Java and server logs; no fabricated values |
| Clear analysis table and diagram | 10 | Clearly identify client/server, method, request, status; include notes |
| Security and stated limitations | 5 | No secrets in URLs; mark unobserved details |
| **Total** | **100** | Self-assess based on actual observed data |

## 20. Common Mistakes and How to Diagnose Them

| Mistake | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| Copying the full URL with `#fragment` into the request line | Fragments are not sent in HTTP request targets | Strip everything from `#` onward when building the target |
| Thinking hostname belongs in path | Host is authority, not path | Place host in `Host` or `:authority` |
| Forgetting `/` when URL has no path | Origin-form needs an appropriate path | Use `GET / HTTP/1.1` or `/?query` |
| Dropping port `:8443` | Non-default port | Keep port in authority/`Host` properly |
| Thinking query is the POST body | Query is in URI; content is separate | Inspect request target and content separately |
| Assuming method GET for every URL | URLs do not contain the method | Check `HttpRequest` setup or DevTools |
| Decoding `%2F` before routing | Can alter path segment meaning | Distinguish raw path from decoded path |
| Assuming `+` is always a space | Depends on convention/parser | Explicitly note form-urlencoded or API rules |
| Passing a URI with fragment directly to Java HttpRequest builder | Java HTTP builder rejects fragments | Build a fragmentless URI before sending |
| Treating `getQuery()` as raw query | Already went through decoding | Use `getRawQuery()` when comparing URI bytes |
| Treating DevTools "Request URL" as raw HTTP/1.1 line | UI shows application-level representation | Check protocol and server logs |
| Thinking HTTP/2 carries no scheme | `:scheme` is a pseudo-header | Refer to the HTTP/2/3 table |
| Always using origin-form even through a forward proxy | Proxy requests may use absolute-form | Identify the connection peer and proxy |
| Drawing CONNECT like `GET` on a path | CONNECT uses authority-form | Draw tunnel setup |
| Thinking changing `#anchor` always calls the server | Fragment may only change client state | Check Network and server logs |
| Merging `?a=1` and `?a=2` in cache | Target URIs can differ | Distinguish URI and cache/`Vary` rules |
| Storing passwords in query/fragment/userinfo | Risk of leaking secrets | Use proper auth; never put secrets in URLs |
| Seeing `304` and assuming URL lost its query | 304 is a conditional response | Inspect request target, validator, and stored response |

## 21. Pre-Submission Checklist

- [ ] Analyzed at least three URLs, including URLs with `?query` and `#fragment`.
- [ ] Included a table distinguishing **scheme/authority/host/port/path/query/fragment**.
- [ ] Explicitly stated **method is not inside the URL**.
- [ ] Included at least one HTTP/1.1 origin-form request and its corresponding `Host`.
- [ ] No fragment appears in the request target or `:path`.
- [ ] Included an encoding example, especially `%23` vs. `#`.
- [ ] Knows how to handle empty paths and relative references.
- [ ] Distinguished origin-form, absolute-form, authority-form, and asterisk-form.
- [ ] Described HTTP/2/3 via pseudo-headers, without calling them raw HTTP/1.1 text.
- [ ] Included observed traces from `curl`, DevTools, or Java and server logs.
- [ ] Annotated HTTP/HTTPS, ports, and DNS/TLS/QUIC where relevant.
- [ ] Explained how queries differ from request bodies and `Accept` differs from query parameters.
- [ ] Included no secrets in URLs, logs, or submission.
- [ ] Cross-checked exercise answers and self-graded against the rubric.

## Key Takeaways

- **A URL describes a resource**; an HTTP request also has a **method, header fields, and optional content** supplied independently by the client.
- With **HTTP/1.1 directly to an origin**, the request target is typically **path + `?query`**, the authority is reflected in **`Host`**, and the **fragment is not sent**.
- With **HTTP/2/3**, the corresponding information lives in **`:scheme`, `:authority`, `:path`, `:method`**; `:path` does not contain the fragment.
- When going through a **forward proxy** or using **CONNECT**, the request-target form can differ from origin-form. Always identify the client's peer.
- **Percent-encoding** is part of the raw URI; do not decode or normalize arbitrarily in ways that alter path/query semantics.
- **Fragments `#...` generally stay on the client**; only when an application explicitly creates a separate request does corresponding data reach the server through another mechanism.
- **Query is not body**, **method is not URL**, and **scheme is not path**. These three distinctions are essential when reading HTTP traces.
- Use **raw URI fields and actual traces** to verify, rather than inferring from the address bar UI or assumptions about caching and redirects.

### References

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): scheme/authority/path/query/fragment structure, percent-encoding, and relative references.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP(S) URIs, target resources, methods, status codes, fields, and representations.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): origin-/absolute-/authority-/asterisk-form request targets, `Host`, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:method`, `:scheme`, `:authority`, `:path`, and HEADERS/DATA frames.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC, pseudo-headers, and QPACK.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, target URIs, cache validation, and `Vary`.
- [Java SE 11 — URI API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URI.html): `getRawPath()`, `getRawQuery()`, `getRawFragment()`, and URI resolution.
- [Java SE 11 — HttpClient API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): building requests, sending HTTP, and receiving responses.
- [Java SE 11 — HttpServer API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): local HTTP server used in the lab.
