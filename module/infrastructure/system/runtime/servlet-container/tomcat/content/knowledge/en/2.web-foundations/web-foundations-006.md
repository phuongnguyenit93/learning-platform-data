# Requests, Responses, Headers, and Bodies

HTTP is a protocol for exchanging data following a request/response model. The client sends a **request** to ask for a resource or perform an action; the server returns a **response** describing the outcome. In a Java application running on Apache Tomcat, the Connector receives HTTP data, Tomcat parses the message, and passes the request to the Servlet application. The Servlet reads the request information, executes business logic, and writes the response's status, headers, and body.

To build or troubleshoot web applications, it is important to distinguish four parts clearly: the request line or status line identifies the action and outcome; headers describe control directives and representation metadata; the body carries the message payload; and framing rules determine where the payload ends. These parts are interconnected yet serve different roles.

## 1. Where requests and responses sit in the Tomcat flow

A request passes through multiple layers before reaching Servlet code:

```mermaid
sequenceDiagram
    participant C as Client / Browser
    participant N as Network / TLS
    participant K as Tomcat Connector
    participant P as Tomcat Pipeline
    participant A as Filter and Servlet
    C->>N: Send HTTP request
    N->>K: TLS-decrypted byte stream (if applicable)
    K->>K: Parse method, target, headers, body
    K->>P: Pass request into Catalina
    P->>A: Select Context, Wrapper, and Filter chain
    A->>A: Read request, run business logic
    A-->>P: Write status, headers, and response body
    P-->>K: Complete response
    K-->>N: TLS-encrypt and send data
    N-->>C: Receive HTTP response
```

The Connector is responsible for communicating with the client and parsing the protocol. Tomcat's HTTP processing component is typically called Coyote; Catalina manages the container hierarchy and dispatches requests to applications. Servlets work with API objects such as `HttpServletRequest` and `HttpServletResponse`, without needing to parse raw TCP byte streams or split HTTP lines manually.

In the examples below, raw message syntax is shown in HTTP/1.1. HTTP/2 and HTTP/3 use binary framing instead of HTTP/1.1's text-line format, while preserving semantic concepts such as method, status, header fields, and content. Therefore, do not assume every modern HTTP session transmits literal `GET /path HTTP/1.1` lines over the network.

## 2. Structure of an HTTP request

An HTTP/1.1 request has the general form:

```text
METHOD request-target HTTP/version\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
optional message body
```

The components include:

1. **Request line:** method, request target, and HTTP version, separated by spaces.
2. **Header section:** fields describing the target host, content type, authentication credentials, client capabilities, and processing directives.
3. **Blank line:** a CRLF line terminating the header section and marking the start of the body.
4. **Body:** data sent to the server when the method and request context require a payload.

Example of a client submitting an order as JSON:

```http
POST /api/orders HTTP/1.1
Host: shop.example.com
Accept: application/json
Content-Type: application/json; charset=UTF-8
Authorization: Bearer eyJhbGciOi...
Content-Length: 34

{"productId":"BK-01","quantity":2}
```

In this example, `POST` is the method; `/api/orders` is the request target; `Host` identifies the requested host; `Accept` tells the server the client prefers JSON; `Content-Type` describes the body being sent as JSON; `Authorization` carries authentication credentials; `Content-Length` declares the number of octets in the body. The JSON data follows the blank line.

### 2.1. Method and request target

The method describes the client's intent. Common methods:

| Method | Common meaning | Semantic properties |
|---|---|---|
| `GET` | Read a representation of a resource | Safe and idempotent |
| `HEAD` | Receive headers identical to GET without the response body | Safe and idempotent |
| `POST` | Submit data for the server to process or trigger an action | Not idempotent by default |
| `PUT` | Create or replace resource state at the target URI | Idempotent |
| `PATCH` | Apply partial modifications to a resource | Not idempotent by default |
| `DELETE` | Request deletion of a resource | Idempotent under HTTP semantics |
| `OPTIONS` | Query supported communication options | Safe and idempotent |

**Safe** means the client does not request modifying the business state of the resource; **idempotent** means making the same request multiple times has the same intended effect as making it once. Idempotency does not require identical responses. For example, multiple `DELETE /orders/42` requests might return `204` the first time and `404` on subsequent calls, yet the end state remains that the resource does not exist.

The request target is typically in origin-form, consisting of a path and query string:

```text
GET /products?category=book&page=2 HTTP/1.1
Host: shop.example.com
```

Other forms appear in specialized contexts: absolute-form may be received by proxies, authority-form is used with `CONNECT`, and asterisk-form (`OPTIONS *`) applies to the server as a whole. When handling requests in a Servlet, distinguish URI, context path, servlet path, path info, and query string; they are not synonymous values.

### 2.2. Request headers

Headers are name–value fields providing metadata and directives to the server. Key fields include:

| Header | Purpose | Example |
|---|---|---|
| `Host` | Target host in HTTP/1.1 | `Host: shop.example.com` |
| `Accept` | Media types the client can accept | `Accept: application/json` |
| `Content-Type` | Media type of data in the request body | `Content-Type: application/json` |
| `Content-Encoding` | Content encoding, such as compression | `Content-Encoding: gzip` |
| `Authorization` | Authentication credentials sent to the server | `Authorization: Bearer ...` |
| `Cookie` | Cookies sent back by the client | `Cookie: SESSION=abc123` |
| `Origin` | Origin of the page initiating the request, often related to CORS | `Origin: https://app.example.com` |
| `If-Match` | Conditional update based on entity tag | `If-Match: "v17"` |

Header names are case-insensitive: `Content-Type`, `content-type`, and `CONTENT-TYPE` refer to the same field name. Values may be case-sensitive depending on each field's rules. Some fields may appear multiple times; do not arbitrarily concatenate every repeated field into a single comma-separated string. For example, `Set-Cookie` in responses generally needs to remain as separate fields.

In HTTP/1.1, `Host` is a required field for standard requests. A server can host multiple virtual hosts on the same IP address and port; the `Host` value selects the matching website. When running behind a reverse proxy, the application might see the proxy's internal host or scheme. Fields like `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto` should only be trusted when requests arrive from a configured trusted proxy.

### 2.3. Request body

The body carries data sent by the client to the server, commonly in `POST`, `PUT`, and `PATCH`. The body may be JSON, XML, form data, files, or binary data. The method itself does not dictate body format; `Content-Type` describes the media type of the payload.

URL-encoded form example:

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded
Content-Length: 27

username=linh&remember=true
```

Multipart file upload example:

```http
POST /documents HTTP/1.1
Host: app.example.com
Content-Type: multipart/form-data; boundary=----UploadBoundary

------UploadBoundary
Content-Disposition: form-data; name="description"

Quarterly report
------UploadBoundary
Content-Disposition: form-data; name="file"; filename="report.pdf"
Content-Type: application/pdf

...binary file bytes...
------UploadBoundary--
```

With multipart, a boundary separates parts; each part has its own headers and payload. Do not assemble multipart strings by hand in production applications when an HTTP library or framework upload API can format them properly.

## 3. Structure of an HTTP response

An HTTP/1.1 response has the form:

```text
HTTP/version status-code reason-phrase\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
optional message body
```

Example of a server creating an order successfully:

```http
HTTP/1.1 201 Created
Content-Type: application/json; charset=UTF-8
Location: /api/orders/42
Cache-Control: no-store
Content-Length: 28

{"id":42,"status":"PENDING"}
```

A response consists of a status line, header section, blank line, and body. `201 Created` indicates the resource was created; `Location` points to the URI of the new resource; `Content-Type` describes the JSON response; `Cache-Control: no-store` instructs caches not to store the response per this directive.

### 3.1. Status code groups

| Group | Range | Meaning | Examples |
|---|---:|---|---|
| 1xx | 100–199 | Informational, transaction not yet complete | `100 Continue` |
| 2xx | 200–299 | Request processed successfully | `200 OK`, `201 Created`, `204 No Content` |
| 3xx | 300–399 | Redirection or cache condition | `301 Moved Permanently`, `302 Found`, `304 Not Modified` |
| 4xx | 400–499 | Request has a client-side issue or is not permitted | `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, `405 Method Not Allowed` |
| 5xx | 500–599 | Server or upstream failed to fulfill a valid request | `500 Internal Server Error`, `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout` |

Commonly confused pairs:

- `401 Unauthorized` typically means valid authentication credentials are missing or invalid; the response may include `WWW-Authenticate` to indicate how to authenticate. `403 Forbidden` indicates the server refuses access even though the client's identity may already be known.
- `404 Not Found` indicates the server did not find the resource or chooses not to disclose whether it exists. `405 Method Not Allowed` indicates the resource exists but does not support the method sent; the response should list allowed methods via `Allow`.
- `502 Bad Gateway` typically occurs when a gateway or reverse proxy receives an invalid response from an upstream server. `504 Gateway Timeout` indicates the gateway did not receive a timely response from the upstream server.
- `204 No Content` signals success with no response body. Do not write a JSON body into a `204` response.

### 3.2. Response headers

Response headers describe the outcome, representation, and how the client should handle the content:

| Header | Purpose | Example |
|---|---|---|
| `Content-Type` | Media type of the response body | `Content-Type: application/json` |
| `Content-Encoding` | How content is encoded/compressed | `Content-Encoding: gzip` |
| `Content-Length` | Number of octets of the payload under applicable framing | `Content-Length: 128` |
| `Location` | Target URI for redirects or newly created resources | `Location: /orders/42` |
| `Set-Cookie` | Instructs the client to store a cookie | `Set-Cookie: SESSION=...; HttpOnly; Secure` |
| `Cache-Control` | Caching directives | `Cache-Control: private, max-age=60` |
| `ETag` | Validator identifying a version of a representation | `ETag: "order-v42"` |
| `WWW-Authenticate` | Authentication challenge | `WWW-Authenticate: Basic realm="admin"` |
| `Vary` | Request headers that affect response variants | `Vary: Accept-Encoding` |

Cookies are a key example of bidirectional header exchange. The server sends `Set-Cookie`; the client stores the cookie and sends it back via `Cookie` in later requests. For session cookies, configure appropriate `Secure`, `HttpOnly`, `SameSite`, lifetime, and `Path`/`Domain` attributes. Do not put tokens or secrets into unprotected cookies.

### 3.3. Response body

The body holds the representation returned to the client: HTML, JSON, images, downloadable files, or other data. Responses do not always have a body. Responses to `HEAD` requests and status codes `1xx`, `204`, and `304` do not carry a standard response payload. For `HEAD`, the server sends the metadata equivalent to a `GET` without sending the body.

When returning data, choose the appropriate status and set `Content-Type` accurately. For example, JSON should use `application/json`; HTML uses `text/html`; PDF files use `application/pdf`. When the body is text, the charset must align across the header, actual bytes, and how the client decodes it.

## 4. Distinguishing Content-Type, Content-Encoding, and body termination

These three concepts are frequently confused:

- **`Content-Type`** answers the question: in what format is the data represented? For example, `application/json`, `text/html; charset=UTF-8`, `image/png`.
- **`Content-Encoding`** indicates how the representation has been encoded or compressed, such as `gzip` or `br`. The client decodes according to the encoding before processing the content format.
- **Message framing** indicates where the payload ends on the connection. In HTTP/1.1, this may rely on `Content-Length`, `Transfer-Encoding: chunked`, or rules tied to specific status codes/methods.

For example, a gzip-compressed JSON response may have:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 84

...84 octets of gzip data...
```

`Content-Length` counts octets after the representation has been encoded for transmission, not Java character counts in a string before conversion to bytes. Therefore, `String.length()` cannot be used to compute an accurate `Content-Length` for UTF-8 text or compressed payloads.

### 4.1. Content-Length and chunked transfer coding

In HTTP/1.1, `Content-Length` declares the body length in octets. When the length is known upfront, the server can send this header so the receiver knows the exact number of bytes to read.

When the length is not known beforehand, HTTP/1.1 can use:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=UTF-8
Transfer-Encoding: chunked

5\r\n
Hello\r\n
6\r\n
 World\r\n
0\r\n
\r\n
```

Each chunk begins with its data length written in hexadecimal, followed by CRLF, the data, and CRLF. A chunk of length `0` ends the body. This example illustrates HTTP/1.1 syntax; regular Servlet applications do not need to construct chunks manually. Tomcat and its Connector manage framing suitable for the connection protocol.

Never intentionally send both `Content-Length` and `Transfer-Encoding` in the same HTTP/1.1 message. Inconsistency between the two ways of determining body boundaries can cause proxies and servers to interpret the request differently, creating HTTP request smuggling risks. Let the server or protocol library handle framing, and ensure reverse proxies and backends process messages consistently.

In HTTP/2 and HTTP/3, data is carried in frames or streams according to each protocol's rules; HTTP/1.1-style chunked transfer coding is not used. `Content-Length`, if present, still describes payload length per message semantics and must match the actual data.

## 5. Headers and bodies in the Servlet API

Tomcat converts parsed HTTP requests into Servlet API objects. Applications typically read requests through `HttpServletRequest` and construct responses through `HttpServletResponse`.

### 5.1. Reading requests

Common methods:

| API | Information retrieved |
|---|---|
| `getMethod()` | HTTP method such as GET or POST |
| `getRequestURI()` | Request URI, excluding query string |
| `getContextPath()` | Application's context path |
| `getServletPath()` | Path portion mapped to the servlet |
| `getPathInfo()` | Extra path portion after the servlet mapping, if any |
| `getQueryString()` | Raw query string |
| `getHeader(name)` | First header value by name |
| `getHeaders(name)` | All values for a repeatable header |
| `getContentType()` | Content-Type of the request body |
| `getContentLengthLong()` | Body length if known upfront |
| `getParameter(name)` | Parameter value from query string or eligible form data |
| `getInputStream()` / `getReader()` | Reads the request body as bytes or characters |

For example, a request `POST /shop/api/orders?source=mobile` may be handled in Context `/shop`. If the servlet is mapped to `/api/*`, the path values can be context path `/shop`, servlet path `/api`, and path info `/orders`. The query string is `source=mobile`. Exact results depend on the servlet's configured mapping.

`getParameter()` is useful for query strings and `application/x-www-form-urlencoded` forms. For JSON bodies, applications should read the body via `getReader()` or `getInputStream()` and pass it to a JSON parser. Do not assume `getParameter()` parses arbitrary body formats.

Example Servlet reading a text request body and returning a response. The snippet uses the `jakarta.servlet` namespace from Jakarta Servlet (Tomcat 10 and later); applications running on Tomcat 9 or earlier use the corresponding `javax.servlet` namespace. Do not mix both namespaces in the same application.

```java
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/api/echo")
public class EchoServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        request.setCharacterEncoding("UTF-8");
        String contentType = request.getContentType();
        String body;
        body = request.getReader().lines()
                .collect(java.util.stream.Collectors.joining("\n"));

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        java.io.PrintWriter writer = response.getWriter();
        writer.println("Content-Type: " + contentType);
        writer.println(body);
    }
}
```

This example demonstrates retrieving a text body; in real applications, validate `Content-Type`, enforce body size limits, handle malformed input, and use an appropriate parser. For JSON, do not concatenate strings to build JSON responses because escaping errors can occur; use a JSON library.

`setCharacterEncoding("UTF-8")` must be called before reading the body or before APIs that parse parameters needing a charset. For forms, an incorrect encoding can corrupt Vietnamese or non-ASCII characters. `getInputStream()` reads bytes; `getReader()` reads characters according to the encoding. Within a single request, do not mix these two reading methods arbitrarily.

For multipart uploads, configure the servlet with `@MultipartConfig` or equivalent configuration, then read each `Part` via `request.getPart()`/`getParts()`. Enforce file and request size limits, validate filenames, content types, and storage locations; never trust filenames submitted by the client.

### 5.2. Creating responses

Common APIs:

| API | Effect |
|---|---|
| `setStatus(code)` | Sets the status code |
| `sendError(code)` | Ends processing with an HTTP error and may trigger an error page |
| `sendRedirect(location)` | Returns a redirect response |
| `setHeader(name, value)` | Sets or replaces a header value |
| `addHeader(name, value)` | Adds another header value |
| `setContentType(type)` | Sets the media type of the body |
| `setCharacterEncoding(charset)` | Sets the charset for character-based bodies |
| `setContentLengthLong(length)` | Declares content length if the application knows it accurately |
| `getOutputStream()` | Writes byte data |
| `getWriter()` | Writes character data |

Simple JSON response example using a serializer library abstracted through `toJson`:

```java
response.setStatus(HttpServletResponse.SC_CREATED);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.setHeader("Location", "/api/orders/42");
response.getWriter().write(toJson(order));
```

Set status and headers before the body is committed. In the Servlet API, `getWriter()` and `getOutputStream()` are mutually exclusive for the same response; choose `Writer` for character content and `OutputStream` for bytes such as PDFs, images, or files. The container manages closing the response stream when the request ends; applications should not close container-provided streams while the response still needs writing.

Tomcat normally buffers the response before sending it. Once the buffer is flushed or fills up, the response is **committed**: status and headers have been sent over the network, and the application can no longer alter them as before. Calling `flush()` or writing enough data can commit the response early. To check, use `response.isCommitted()`. `resetBuffer()` clears uncommitted body data; `reset()` clears both the buffer and metadata if the response is not yet committed. After commit, setting new status codes or headers cannot change what was already sent.

### 5.3. Headers are not synonymous with parameters

Headers are protocol metadata; parameters are input values extracted by the Servlet API according to specific rules. For example:

- `Accept: application/json` is a header describing the response format the client accepts.
- `?page=3` is a query parameter in the URL.
- `Content-Type: application/json` is a header describing the body format.
- `{"page":3}` is JSON data in the body; it does not automatically become a Servlet parameter.
- `Cookie: SESSION=abc` is a request header; the Servlet session API may use a cookie to identify a session, but cookies and HTTP sessions are two different concepts.

Do not turn all inputs into headers or put large business payloads in the URL. URLs can appear in browser history, access logs, proxy logs, and referrers; sensitive data should be sent over an appropriate channel and protected by TLS.

## 6. Charsets, media types, and binary data

An HTTP body is fundamentally a sequence of octets. When the content is text, client and server must agree on how bytes map to characters. UTF-8 is the standard choice for modern web applications.

Key points to remember:

- `Content-Type: application/json` describes JSON. If the framework and ecosystem already standardize on UTF-8, there is no need to append a charset to every JSON response; what matters is that the actual bytes are encoded properly.
- With `text/html` or `text/plain`, you can declare `charset=UTF-8` in `Content-Type` and generate the body using that same charset.
- `Content-Encoding: gzip` is representation compression, not a charset.
- Images, PDFs, and archives are binary data; use `getOutputStream()` to avoid byte conversion through a `Writer`.
- Content length is measured in bytes/octets, not visible characters.

Example writing a PDF file from a byte array:

```java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/pdf");
response.setHeader("Content-Disposition", "attachment; filename=report.pdf");
response.setContentLengthLong(pdfBytes.length);
response.getOutputStream().write(pdfBytes);
```

In practice, when streaming large files or unknown lengths, let the container manage data transfer and framing appropriately. When setting `Content-Disposition`, sanitize filenames and ensure encoding compatibility; never concatenate raw user input directly into headers.

## 7. Caching, validators, and conditional requests

Headers also reduce load and support conditional updates. The server can return `ETag` or `Last-Modified`; the client stores the validator and sends it back in a later request.

```http
GET /api/products/42 HTTP/1.1
Host: shop.example.com
If-None-Match: "product-42-v7"
```

If the representation has not changed, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: private, max-age=60
```

A `304` response carries no representation body; the client uses its cached copy. When the content changes, the server returns a fresh response with a different `ETag`. For personal data or access-controlled responses, configure caching carefully, typically using `private` or `no-store` per security requirements.

Conditions such as `If-Match` also prevent overwriting data modified by someone else. For example, a client sends `PUT` with a stale `ETag`; the server can return `412 Precondition Failed` if the current version no longer matches. This mechanism helps manage concurrent updates and prevent lost updates.

## 8. Common errors when handling requests and responses

| Symptom | Possible causes | What to check |
|---|---|---|
| `400 Bad Request` before reaching the Servlet | Malformed request line or header, invalid framing, request rejected by parser | Inspect raw request, proxy, and Connector logs |
| Servlet receives an empty body | Client sent no body, body was already read by a filter, wrong framing, or wrong API used to read | Check `Content-Length`/transfer, Filters, and stream reading logic |
| Vietnamese text or special characters corrupted | Mismatched charset or encoding set too late | Check `Content-Type`, actual bytes, and timing of `setCharacterEncoding` |
| `415 Unsupported Media Type` | Application does not support the `Content-Type` sent | Check `Content-Type` header and endpoint parser |
| `413 Content Too Large` or request rejected | Body exceeds limit at proxy, Connector, or application | Check size limits at each layer and corresponding logs |
| Response truncated or client reports length error | `Content-Length` does not match actual bytes written, stream error, or proxy timeout | Compare bytes written, framing, and access/error logs |
| Headers/status do not change as expected | Response already committed or written/flushed before setting headers | Check response writing order and `isCommitted()` |
| `404` even though servlet exists | Wrong context path, servlet mapping, virtual host, or proxy rewrite | Check request URI, mapping, and `Host` configuration |
| `405 Method Not Allowed` | Endpoint does not implement that HTTP method | Check `doGet`, `doPost`, mapping, and `Allow` header |
| Request via proxy has wrong scheme/host | Forwarded headers not configured or not trusted properly | Check proxy, Tomcat, and original-request recognition config |

When investigating, capture a sample request including method, URL, relevant headers, and a sanitized body without secrets. Use `curl -i` to view status and response headers; use `curl -v` to observe the exchange verbosely. Never put `Authorization`, `Cookie`, passwords, tokens, or personal data into shared logs.

Example testing a JSON endpoint:

```bash
curl -i \
  -X POST 'https://shop.example.com/api/orders' \
  -H 'Accept: application/json' \
  -H 'Content-Type: application/json' \
  --data '{"productId":"BK-01","quantity":2}'
```

If a request fails, pinpoint which layer it stopped at: the client failed to send valid data, the proxy rejected it, the Connector failed to parse the message, mapping found no servlet, a Filter blocked the request, or business code threw an error. The access log helps identify status and duration; application logs tell you whether the request reached the Servlet. A correlation ID can link logs across the proxy, Tomcat, and downstream services, provided client-supplied values are validated and bounded.

## 9. Security principles when handling headers and bodies

- Limit request body sizes, headers, parameter counts, and file uploads at the proxy, Tomcat, and application layer according to real needs. Reading unbounded bodies can exhaust heap or temporary resources.
- Validate `Content-Type` and data structure before parsing. Do not trust file extensions, filenames, or MIME types declared by the client; inspect actual contents and store uploaded files outside the application's executable paths when appropriate.
- Never reflect untrusted headers or bodies verbatim into HTML responses. Escape data according to output context to prevent XSS.
- Never concatenate user input directly into headers. CR/LF characters must not be allowed to inject arbitrary headers; always use Servlet header APIs and validate values.
- Never log `Authorization`, `Cookie`, tokens, passwords, or bodies containing sensitive information. If diagnostics are needed, mask or strip these fields.
- When sitting behind a reverse proxy, trust forwarded headers only from trusted proxies; trusting client-supplied headers can mislead the application about scheme, host, or source IP address.
- Keep message framing behavior consistent between the proxy and Tomcat. Configure both proxy and backend to reject ambiguous requests, preventing divergent interpretations of `Content-Length` and `Transfer-Encoding`.
- Use TLS for sensitive data in transit and set protective attributes on session cookies.

## 10. Checklist for reading an HTTP exchange

When inspecting a request/response, verify step by step:

1. **Request line:** which method is called, what is the target path, and is there a query string?
2. **Request headers:** is `Host` correct; are `Content-Type` and `Content-Length`/`Transfer-Encoding` consistent; are `Accept`, `Authorization`, and `Cookie` present as expected?
3. **Request body:** does the data match the expected format, encoding, and size limits?
4. **Response status:** is the result 2xx, a redirect, a client error, or a server error?
5. **Response headers:** are `Content-Type`, `Content-Encoding`, `Cache-Control`, `Location`, `Set-Cookie`, and security headers correct?
6. **Response body:** should a body exist for this status/method; are the bytes, charset, and schema right?
7. **Path inside Tomcat:** which Connector, Host, Context, Filter, and Servlet handled the request; which layer raised the error?

## Conclusion

Requests and responses are the two core messages of HTTP. Methods and status codes describe intent and outcome; headers carry metadata and directives; the body holds the representation; framing marks payload boundaries on the connection. In Tomcat, the Connector parses the protocol and the Servlet API provides the interface for applications to read requests and construct responses. Understanding each part's role helps build consistent endpoints, handle charsets and files accurately, control caching, protect data, and isolate errors from client to Servlet.
