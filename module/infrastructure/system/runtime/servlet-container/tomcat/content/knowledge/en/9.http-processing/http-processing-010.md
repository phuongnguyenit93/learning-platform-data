# URI, Query String, and Request Body Encoding

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish request target, URI path, query string, request parameters, and request body.
- Explain percent-encoding and how Unicode characters are encoded as UTF-8 bytes before appearing in a URI.
- Distinguish encoding rules for a path segment, query parameters, and `application/x-www-form-urlencoded` form data.
- Understand how Tomcat decodes URIs with `URIEncoding`, along with the effects of `useBodyEncodingForURI`.
- Set request character encoding at the right time in the Servlet API.
- Distinguish form, JSON, multipart, and binary request bodies.
- Choose the proper API to read parameters or bodies without double-reading or encoding errors.
- Configure request, parameter, header, and multipart limits suited to workload and security requirements.
- Troubleshoot mojibake, corrupted Vietnamese diacritics, `400 Bad Request`, missing parameters, and truncated or rejected request bodies.

## 2. Structure of an HTTP Request

An HTTP request normally comprises a request line, headers, and an optional body depending on method and payload. In HTTP/1.1, for example:

~~~http
POST /shop/search?q=tomcat&page=2 HTTP/1.1
Host: example.com
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
Content-Length: 21

keyword=Apache+Tomcat
~~~

Each part has a distinct role:

| Component | Example | Meaning |
|---|---|---|
| Request target / URI | `/shop/search?q=tomcat&page=2` | Resource path and query portion |
| Path | `/shop/search` | Identifies the resource or endpoint |
| Query string | `q=tomcat&page=2` | Data after `?` in the URI |
| Header | `Content-Type: ...` | Request metadata |
| Body | `keyword=Apache+Tomcat` | Data carried in the request body |

Both query strings and bodies can carry parameter-style data, yet they follow different encoding rules and parsing stages. Avoid loosely referring to everything as "URL encoding".

~~~mermaid
flowchart TD
    R[HTTP request] --> L[Request line]
    R --> H[Headers]
    R --> B[Body - optional]
    L --> T[Method + request target + HTTP version]
    T --> P[URI path]
    T --> Q[Query string]
    H --> CT[Content-Type and charset]
    H --> CL[Content-Length or Transfer-Encoding]
    Q --> PAR[Query parameters]
    B --> FORM[Form body]
    B --> JSON[JSON / text]
    B --> MULTI[Multipart]
    B --> BIN[Binary stream]
~~~

## 3. Percent-Encoding and Unicode

### 3.1. Why Do URIs Require Percent-Encoding?

A URI allows a specific set of characters directly and reserves another set as syntax delimiters, such as `/`, `?`, `&`, `=`, and `#`. When data contains disallowed characters or characters that could be mistaken for delimiters, the client encodes the data bytes in percent-encoded form:

~~~text
%HH
~~~

`HH` represents two hexadecimal digits for one byte. Percent-encoding makes data safe to transport inside a URI; it is not encryption and does not replace HTTPS.

Examples:

| Character | UTF-8 bytes | Percent-encoded form |
|---|---|---|
| space | `20` | `%20` |
| `Đ` | `C4 90` | `%C4%90` |
| `à` | `C3 A0` | `%C3%A0` |
| `ẵ` | `E1 BA B5` | `%E1%BA%B5` |
| `%` | `25` | `%25` |
| `&` | `26` | `%26` when used as data inside a parameter value |

Key rule: encode Unicode characters into bytes using a charset—normally UTF-8—and then represent each byte as `%HH`. Never take a Unicode code point `U+...` and put it directly after `%`.

For example, the string `Đà Nẵng` can be represented in a URI as:

~~~text
%C4%90%C3%A0%20N%E1%BA%B5ng
~~~

### 3.2. Distinguishing URI Path, Query, and Form Encoding

Not all URI parts share identical encoding rules:

- **Path segment:** a slice between two `/` delimiters. Path delimiter characters must be escaped when appearing as data inside a segment.
- **Query component:** starts after `?`, with its own URI syntax; `&` and `=` commonly separate key/value pairs by application convention.
- **Form URL encoding:** rules for `application/x-www-form-urlencoded`, typically used by HTML forms. Under this format, spaces are encoded as `+`.

Example with `Đà Nẵng`:

~~~text
URI component using percent-encoding: %C4%90%C3%A0%20N%E1%BA%B5ng
Form parameter:                   %C4%90%C3%A0+N%E1%BA%B5ng
~~~

In a pure URI query component, `+` is an ordinary valid character and does not automatically mean space under general URI syntax. When a query is parsed according to form-parameter conventions, however, `+` decodes to a space. This is why it matters whether you are handling a raw URI or `application/x-www-form-urlencoded` data.

### 3.3. Example Request with Vietnamese Diacritics

A client may send:

~~~http
GET /shop/search?q=%C4%90%C3%A0%20N%E1%BA%B5ng HTTP/1.1
Host: example.com
~~~

When Tomcat decodes the query using UTF-8, the application receives parameter `q` as `Đà Nẵng`.

With a GET form submission, a client might also generate:

~~~text
/shop/search?q=%C4%90%C3%A0+N%E1%BA%B5ng
~~~

Under form rules, `+` represents a space. Never decode a query string multiple times, as repeated decoding can turn `%2F` into `/` or alter `%25`.

## 4. Encoding Paths and Queries in Java

### 4.1. URLEncoder Is for Form Parameters

`java.net.URLEncoder` produces strings formatted as `application/x-www-form-urlencoded`. On Java 8 and later, explicitly specify the charset:

~~~java
import java.io.UnsupportedEncodingException;
import java.net.URLEncoder;

public class QueryEncodingExample {
    public static String encodeQueryValue(String value)
            throws UnsupportedEncodingException {
        return URLEncoder.encode(value, "UTF-8");
    }
}
~~~

The output for `Đà Nẵng` looks like:

~~~text
%C4%90%C3%A0+N%E1%BA%B5ng
~~~

Do not pass an entire URL to `URLEncoder`, and do not use it by default for path segments. It is an HTML form encoder; turning spaces into `+` is often wrong for URI path segments.

### 4.2. URLDecoder Is Also a Form Decoder

`java.net.URLDecoder` decodes `application/x-www-form-urlencoded` data, turning `+` into a space:

~~~java
import java.io.UnsupportedEncodingException;
import java.net.URLDecoder;

public class QueryDecodingExample {
    public static String decodeFormValue(String value)
            throws UnsupportedEncodingException {
        return URLDecoder.decode(value, "UTF-8");
    }
}
~~~

Never call `URLDecoder` on a value already decoded by the Servlet container via `request.getParameter()`. Doing so causes double-decoding and corrupts legitimate data.

### 4.3. Encode Each Component, Not the Entire URL

Suppose the endpoint is:

~~~text
https://example.com/files/{fileName}?download=true
~~~

If `fileName` contains spaces, `#`, `?`, or Unicode characters, encode only that path segment's value using an appropriate URI builder. Likewise, encode query parameters individually by value. Never encode the entire URL string, because delimiters like `:`, `/`, `?`, `&`, and `=` must retain their syntactic meaning.

When using a URI builder library, use APIs that accept scheme, authority, path segments, and query parameters separately. Avoid concatenating user-provided strings directly into URLs.

## 5. How Does Tomcat Decode URIs?

### 5.1. URIEncoding

The HTTP Connector uses the `URIEncoding` attribute to select the charset used to decode URI bytes after processing `%HH` sequences. This applies to decoding the URI, including path and query string.

In Tomcat 10.1, `URIEncoding` defaults to `UTF-8`. Declare it explicitly in configuration for consistency across environments:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    URIEncoding="UTF-8" />
~~~

If a client sends UTF-8 bytes while Tomcat decodes using a different charset, the application receives mojibake—for example, `Đà Nẵng` turning into garbled characters. Changing encoding later at the Servlet layer after the URI has already been decoded cannot repair a misdecoded path.

### 5.2. useBodyEncodingForURI

`useBodyEncodingForURI` is a compatibility setting from Tomcat 4.1. When enabled, Tomcat uses the request body's encoding to decode query parameters instead of `URIEncoding`.

Characteristics:

- Defaults to `false`.
- Affects only the query string, not the path.
- Can cause identical requests to depend on body encoding or `setCharacterEncoding` calls.
- When the request character encoding is unset, Tomcat documentation notes the fallback charset in this mode is `ISO-8859-1`; `URIEncoding` does not override that fallback.

Example:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    URIEncoding="UTF-8"
    useBodyEncodingForURI="false" />
~~~

For modern applications, keeping `useBodyEncodingForURI="false"` and standardizing URIs on UTF-8 is far easier to operate. Request bodies may declare their own charset; do not let body charset dictate how query strings are decoded.

### 5.3. Path and Query Differ from Request Body

| Data source | How Tomcat/Servlet handles it |
|---|---|
| URI path | HTTP Connector decodes the URI per `URIEncoding` and path-handling rules |
| Raw query string | Readable via `getQueryString()`; the Servlet container does not decode the returned string |
| Query parameters | Parsed and decoded by the container into values accessible via `getParameter()` |
| Form body | Container parses the body as `application/x-www-form-urlencoded`; body charset must be set properly |
| JSON/text body | Application reads body via `Reader` or `InputStream` according to `Content-Type`/charset |
| Binary body | Read via `getInputStream()`; never convert binary bytes into a `String` |

## 6. Request URI in the Servlet API

For the request:

~~~http
GET /shop/search?q=%C4%90%C3%A0+N%E1%BA%B5ng HTTP/1.1
Host: example.com
~~~

Different APIs return different representations:

| API | Returned data |
|---|---|
| `getRequestURI()` | Request URI path as received; the Servlet API specifies the container does not decode this string |
| `getQueryString()` | Raw query string, not decoded by the container |
| `getParameter("q")` | Parsed and decoded parameter value |
| `getParameterValues("tag")` | All values if a parameter appears multiple times |
| `getParameterMap()` | Map of parameter names to value arrays |
| `getContentType()` | MIME type of the request body |
| `getCharacterEncoding()` | Charset used for reading the body; may be `null` if unspecified |
| `getContentLengthLong()` | Body size in bytes, or `-1` if unknown |

Do not treat `getQueryString()` as if it were already a parameter map. Parsing the raw string yourself forces you to handle delimiters, percent-encoding, charsets, and repeated keys. For standard HTTP parameters, use the Servlet `getParameter*` APIs.

## 7. Configuring Encoding for the Request Body

### 7.1. Content-Type and Charset

The `Content-Type` header describes the body's media format. For text payloads, a `charset` parameter specifies how bytes map to characters:

~~~http
Content-Type: application/x-www-form-urlencoded; charset=UTF-8
~~~

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

`Content-Encoding` is a separate concept describing content coding such as `gzip`. Do not confuse `Content-Encoding: gzip` with charset `UTF-8`.

Body size and `Content-Length` are measured in bytes, not Java character counts. A single Unicode character can span multiple bytes in UTF-8.

### 7.2. setCharacterEncoding Must Be Called Before Reading

The Servlet API requires calling `request.setCharacterEncoding(...)` before:

- Reading request parameters via `getParameter`, `getParameterValues`, or `getParameterMap`.
- Reading character body data via `getReader()`.

If parameters have already been read or `getReader()` has already been called, changing encoding afterward has no effect for that request. Configure encoding in the earliest Filter or via web application-level default encoding configuration.

Example Filter:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

@WebFilter("/*")
public class RequestEncodingFilter implements Filter {

    @Override
    public void init(FilterConfig config) throws ServletException {
        // No resource allocation needed in this example.
    }

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        request.setCharacterEncoding(StandardCharsets.UTF_8.name());
        chain.doFilter(request, response);
    }

    @Override
    public void destroy() {
        // No resources to release.
    }
}
~~~

This Filter must execute ahead of any Filter, listener, or component that might read parameters or the body. On Tomcat 9, replace `jakarta.servlet` with `javax.servlet`; the snippet above uses Jakarta namespaces for Tomcat 10 and later.

When Filter order matters, declare mappings and order explicitly in `web.xml` per application configuration; do not rely on annotation-scanning order to decide which Filter reads the request first.

### 7.3. Web Application-Level Default Configuration

In supported Servlet APIs, you can set the default request encoding for a web application using `ServletContext.setRequestCharacterEncoding("UTF-8")` during application initialization. This avoids calling `setCharacterEncoding` repeatedly in every Servlet.

Example:

~~~java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationEncodingListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setRequestCharacterEncoding("UTF-8");
    }
}
~~~

Encoding set explicitly on a request takes precedence over the web application's default. If a special endpoint requires a different charset, document that endpoint's rule and ensure it is set before reading data.

## 8. Handling Different Request Body Types

### 8.1. application/x-www-form-urlencoded

This is the body format typically generated when an HTML form submits via POST:

~~~http
POST /shop/search HTTP/1.1
Host: example.com
Content-Type: application/x-www-form-urlencoded; charset=UTF-8

q=%C4%90%C3%A0+N%E1%BA%B5ng&tag=java&tag=tomcat
~~~

A Servlet can read:

~~~java
request.setCharacterEncoding("UTF-8");

String query = request.getParameter("q");
String[] tags = request.getParameterValues("tag");
~~~

Result:

- `query` is `Đà Nẵng`.
- `tags` contains two values: `java` and `tomcat`.

When a parameter name appears multiple times, `getParameter()` returns one value; use `getParameterValues()` to retrieve all values. Never assume a parameter can have only one value.

Tomcat parses form bodies to populate request parameters. Calling `getParameter()` triggers body parsing. If the application reads the body directly beforehand using `getInputStream()` or `getReader()`, parameter extraction from the body can be affected.

### 8.2. application/json

JSON is typically sent with:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"customer":"Nguyễn An","note":"Giao hàng tại Đà Nẵng"}
~~~

JSON is not a form parameter payload. Calling `request.getParameter("customer")` does not make Tomcat parse a JSON body. The application must read the body and parse it with a JSON library:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.BufferedReader;
import java.io.IOException;
import java.util.stream.Collectors;

public class OrderServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");

        String json;
        try (BufferedReader reader = request.getReader()) {
            json = reader.lines().collect(Collectors.joining("\n"));
        }

        // Convert json to a DTO using the application's JSON library.
        response.setStatus(HttpServletResponse.SC_ACCEPTED);
    }
}
~~~

JSON exchanged between systems must use UTF-8 per RFC 8259. Do not decode JSON with `URLDecoder`; `%` or `+` characters inside JSON are ordinary text unless the JSON payload itself specifies otherwise.

### 8.3. multipart/form-data

`multipart/form-data` is typically used for file uploads. Each part has its own headers and body; a single request can contain both text fields and files:

~~~http
Content-Type: multipart/form-data; boundary=----Boundary123
~~~

Servlets support multipart via `@MultipartConfig` or `<multipart-config>` in `web.xml`:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.http.HttpServlet;

@MultipartConfig(
    fileSizeThreshold = 1024 * 1024,
    maxFileSize = 10 * 1024 * 1024,
    maxRequestSize = 20 * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Process Part via request.getPart(...) or request.getParts().
}
~~~

These limits are examples for an application; size them according to business needs, temporary disk space, memory, reverse proxy limits, and upload policies. Do not rely solely on `maxPostSize` to limit total file uploads.

### 8.4. Binary Body

When the body is a PDF, image, archive, or binary payload, read via `getInputStream()`:

~~~java
import jakarta.servlet.ServletInputStream;

try (ServletInputStream input = request.getInputStream()) {
    // Read or stream bytes to controlled storage.
}
~~~

Never convert arbitrary binary bytes into a UTF-8 `String`. Doing so corrupts data and allocates large duplicate copies on the heap. For large uploads, prefer streaming and enforce size limits across multiple layers.

### 8.5. getReader and getInputStream Are Mutually Exclusive

Under the Servlet API, a single request may choose only one body-reading method:

- `getReader()` for character data decoded with the request character encoding.
- `getInputStream()` for raw byte data.

Never call both on the same request. For JSON or text, call `setCharacterEncoding` before `getReader`. For files or binary data, use `getInputStream`.

## 9. Limits Related to URI, Parameters, and Body

Limits must be placed at the proper layer. An attribute containing the word "size" does not necessarily cap the entire request body.

| Connector attribute (Tomcat 10.1) | Scope | Common default |
|---|---|---:|
| `URIEncoding` | Charset decoding URI bytes after percent-decoding | UTF-8 |
| `maxHttpRequestHeaderSize` | Combined byte size of request line and headers; request target/query count in the request line | 8 KiB via `maxHttpHeaderSize` |
| `maxParameterCount` | Total parameters from query and form/multipart bodies; excess parameters are ignored | 10,000 |
| `maxPostSize` | Body bytes parsed into request parameters for form/multipart parsing | 2 MiB |
| `maxPartCount` | Maximum parts in a multipart request | 50 |
| `maxPartHeaderSize` | Maximum header bytes per multipart part | 512 bytes |
| `maxSwallowSize` | Body bytes Tomcat discards when an upload is rejected yet the client keeps sending | 2 MiB |

Defaults can change across versions. Always consult the HTTP Connector Configuration Reference for the exact Tomcat branch you run.

### 9.1. maxPostSize Is Not a General Limit for All POST Bodies

`maxPostSize` limits how much body data Tomcat converts into parameters when parsing `application/x-www-form-urlencoded` or parameter-forming portions of `multipart/form-data`. It is not a total payload limit for every POST request.

For example, a JSON body read directly by an application via `getInputStream()` is not automatically bounded in total size just by `maxPostSize`. For JSON APIs or file uploads, enforce limits at the reverse proxy, application filter/controller, multipart configuration, or storage layer.

### 9.2. Long Query Strings

The query string is part of the request line. Consequently, an overly long query string can hit `maxHttpRequestHeaderSize` even when the body is empty. Raising this limit increases memory reserved for request headers; since Tomcat reuses buffers/processors, avoid setting huge values without calculating concurrency and heap impact.

### 9.3. Parameter Count and Multipart

`maxParameterCount` applies across parameters from query strings and form/multipart bodies. In Tomcat 10.1, excess parameters may be dropped; `FailedRequestFilter` can be configured to reject requests exceeding limits instead of passing incomplete parameters to the application.

`maxPartCount` adds a cap on multipart part counts. Multipart requests can place substantial pressure on memory and temporary disk; limit part counts, per-file size, total request size, per-part headers, and concurrent requests.

### 9.4. Connector Configuration Example

The following highlights encoding and related limits; numbers are illustrative values to tune for your workload:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    URIEncoding="UTF-8"
    useBodyEncodingForURI="false"
    encodedSolidusHandling="reject"
    encodedReverseSolidusHandling="reject"
    maxHttpRequestHeaderSize="16384"
    maxParameterCount="2000"
    maxPostSize="10485760"
    maxPartCount="50"
    maxPartHeaderSize="512" />
~~~

`encodedSolidusHandling` and `encodedReverseSolidusHandling` control how `%2F` and `%5C` in paths are handled. Setting `reject` rejects paths with encoded separators; verify whether your application legitimately expects them before applying. In Tomcat 10.1, `encodedSolidusHandling` defaults to `reject` and `encodedReverseSolidusHandling` defaults to `decode`. To change behavior, declare it explicitly and test.

Never raise `maxHttpRequestHeaderSize`, `maxParameterCount`, or multipart limits merely to make a failing request go away. Identify what data is legitimately needed, set the tightest limit that satisfies business requirements, and assess memory impact.

## 10. Security in URI Handling

### 10.1. Avoid Double-Decoding

Suppose a client sends:

~~~text
%252F
~~~

Decoding once produces `%2F`; decoding a second time produces `/`. If a proxy, Tomcat, and application each decode once, the same request can be interpreted as different paths.

Principles:

- Decode at only one clearly designated layer.
- Never call `URLDecoder` on parameters already decoded by the Servlet container.
- Never arbitrarily re-decode `getRequestURI()`.
- Perform authentication and authorization after paths are canonicalized under a single consistent rule.

### 10.2. Encoded Slash and Backslash

In paths, `%2F` is an encoded `/`, and `%5C` is an encoded `\`. Both can alter path segment boundaries if decoded.

Tomcat's HTTP Connector provides:

- `encodedSolidusHandling`: `reject`, `decode`, or `passthrough` for `%2F`.
- `encodedReverseSolidusHandling`: controls `%5C`, with modes documented per Tomcat version.

With `passthrough`, the application assumes responsibility for remaining percent-decoding. Enable it only if you understand the entire proxy → Tomcat → framework → application chain. Never allow a proxy and application to normalize paths using conflicting rules.

### 10.3. Invalid Characters and relaxedPathChars / relaxedQueryChars

By default, the HTTP Connector rejects disallowed characters in the request target. `relaxedPathChars` and `relaxedQueryChars` permit additional characters for compatibility with legacy clients.

Enable only characters that are strictly required. Overly permissive relaxation can create parsing mismatches across proxies, WAFs, and Tomcat, potentially enabling routing bypasses, path checks evasion, or network-layer rule circumvention. When relaxation is unavoidable, pinpoint the exact characters, limit scope, and test through every network layer.

### 10.4. Never Put Secrets in Query Strings

Query strings routinely appear in access logs, browser history, analytics tools, and `Referer` headers depending on browser policies. Never put passwords, access tokens, or sensitive values in query parameters out of convenience. Use `Authorization` headers, protected cookies, or request bodies as appropriate for your API design.

## 11. Common Errors and Investigation Guide

| Symptom | Likely cause | What to check |
|---|---|---|
| Vietnamese diacritics garbled in path | Client encoded with non-UTF-8 charset or Tomcat `URIEncoding` mismatches | Inspect `%HH` bytes, Connector `URIEncoding`, and actual request |
| Path is fine but query parameters are corrupted | Query used a different charset or `useBodyEncodingForURI` altered decoding | Check `URIEncoding`, `useBodyEncodingForURI`, `Content-Type`, and encoding Filter |
| Form POST has garbled Vietnamese characters | `setCharacterEncoding` called after `getParameter` or inconsistent body charset | Set encoding in the earliest Filter; inspect client `Content-Type` |
| JSON body empty when calling `getParameter` | JSON is not form parameters | Read body via `getReader`/`getInputStream` and parse JSON |
| Partial body read or missing parameters | Application read `InputStream`/`Reader` before container parsed form | Pick one reading method; inspect API call order |
| `+` turns into a space | Data was processed with form decoding | Confirm whether data is raw URI or form param; encode literal plus as `%2B` |
| `400 Bad Request` with `%2F` or `%5C` | Encoded separator policy rejected the path | Inspect `encodedSolidusHandling` and `encodedReverseSolidusHandling` |
| 400 with special characters in path/query | Request target contains characters rejected by parser | Verify percent-encoding; consider relaxed chars only if strictly justified |
| Long query rejected | Request line exceeds `maxHttpRequestHeaderSize` | Shorten query or adjust limit after assessing heap impact |
| Parameters missing on large forms | Exceeded `maxPostSize` or `maxParameterCount` | Inspect logs, `FailedRequestFilter`, and parsing limits |
| Multipart upload fails | Exceeded `maxPartCount`, `maxPartHeaderSize`, file/request limits, or proxy limits | Check Connector, `@MultipartConfig`, proxy, and temp disk space |
| Large body truncated on aborted request | `maxSwallowSize` or client continued sending after server rejected | Check upload logs and swallow settings; do not treat as general body limit |

When investigating, record request method, raw URI, `Content-Type`, `Content-Length`, charset, Tomcat version, and relevant Connector attributes. If logging requests, redact personal data, tokens, and sensitive body payloads.

## 12. End-to-End Testing Examples

### 12.1. Testing UTF-8 Query Parameters

Send:

~~~sh
curl --get "http://localhost:8080/shop/search" \
  --data-urlencode "q=Đà Nẵng"
~~~

`--data-urlencode` encodes the query parameter using form encoding rules. The Servlet reads:

~~~java
String q = request.getParameter("q");
~~~

Expected value is `Đà Nẵng`.

### 12.2. Testing UTF-8 Form POST

~~~sh
curl -X POST "http://localhost:8080/shop/search" \
  -H "Content-Type: application/x-www-form-urlencoded; charset=UTF-8" \
  --data-urlencode "q=Đà Nẵng"
~~~

Ensure the encoding Filter runs before the first parameter read. The expected result matches the query test.

### 12.3. Testing UTF-8 JSON

~~~sh
curl -X POST "http://localhost:8080/api/orders" \
  -H "Content-Type: application/json" \
  --data-binary '{"customer":"Nguyễn An","note":"Đà Nẵng"}'
~~~

The Servlet reads JSON via `getReader()` or `getInputStream()` and deserializes to a DTO with a JSON library. Do not use `getParameter()` to read JSON fields.

### 12.4. Testing a Path Containing Unicode

Send a request with a percent-encoded path segment:

~~~text
GET /files/%C4%90%C3%A0%20N%E1%BA%B5ng.pdf HTTP/1.1
~~~

Inspect `getRequestURI()`, application mappings, and path info according to your API. Never re-decode the URI multiple times; the path may already be normalized by the container during Servlet mapping.

## 13. Consistent Encoding Design Workflow

When building a new endpoint, standardize encoding across client, proxy, and application:

1. Standardize on UTF-8 for URIs and textual payloads.
2. Encode each path segment or query value using a proper URI builder; avoid arbitrary string concatenation.
3. Keep `URIEncoding="UTF-8"` on the HTTP Connector and explicitly configure `useBodyEncodingForURI`.
4. For form bodies, send `Content-Type` with a matching charset and set request encoding before parsing parameters.
5. For JSON, read the body and parse with a JSON library; do not treat JSON fields as Servlet parameters.
6. For multipart, enforce limits on file size, total request size, part count, part headers, and temp storage.
7. For binary payloads, use `InputStream` and stream processing.
8. Never decode data multiple times; normalize paths before authorization checks.
9. Enforce request line, header, parameter, and body limits at the proper tiers.
10. Test Unicode characters, `+`, `%`, `&`, `=`, `/`, `%2F`, `%5C`, repeated parameters, and large payloads.

## 14. Conclusion

URI, query string, and request body encoding are related yet distinct concerns. URIs use percent-encoding to represent bytes in paths and queries; form URL encoding adds the space-to-`+` rule; request bodies depend on `Content-Type`, charset, and how the application reads the stream.

Tomcat uses `URIEncoding` to decode URIs, defaulting to UTF-8 in the 10.1 branch. `useBodyEncodingForURI` is a compatibility option affecting only the query string. In Servlets, `setCharacterEncoding` must execute before reading parameters or calling `getReader()`. Form bodies can be parsed into parameters by the container, whereas JSON and binary payloads must be read directly by the application according to their media types.

Reliable and secure HTTP processing requires consistent encoding across client, proxy, Connector, and application, appropriately scoped limits per payload type, zero double-decoding, and unified path normalization prior to routing or access control.

## 15. Official References

- Apache Tomcat 10.1 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 11 - HTTP Connector Configuration: https://tomcat.apache.org/tomcat-11.0-doc/config/http.html
- Jakarta Servlet 6.0 - ServletRequest API: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/ServletRequest.html
- Jakarta Servlet 6.1 - ServletRequest API: https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletRequest.html
- Java SE - URLEncoder: https://docs.oracle.com/javase/8/docs/api/java/net/URLEncoder.html
- Java SE - URLDecoder: https://docs.oracle.com/javase/8/docs/api/java/net/URLDecoder.html
- RFC 3986 - Uniform Resource Identifier: Generic Syntax: https://www.rfc-editor.org/rfc/rfc3986
- RFC 8259 - The JavaScript Object Notation (JSON) Data Interchange Format: https://www.rfc-editor.org/rfc/rfc8259
