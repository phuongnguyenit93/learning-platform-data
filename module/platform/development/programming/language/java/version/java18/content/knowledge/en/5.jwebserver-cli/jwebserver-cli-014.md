# Unsupported HTTP Methods: Verifying 405 or 501 by Server Handler Layer

## 1. Method Limitations of Simple Web Server

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve static files during development, testing, and debugging. The tool remains present in modern JDKs, including JDK 27.

Simple Web Server only serves two HTTP methods:

- **GET:** retrieve the content of a static resource.
- **HEAD:** retrieve the corresponding status and response headers, without receiving a response body.

Other methods such as POST, PUT, DELETE, OPTIONS, or an extension method cannot be used to write, modify, delete, or run business logic on resources. When receiving a method outside the supported scope, the server may return **405 Method Not Allowed** or **501 Not Implemented**, depending on which handler layer receives the request.

The key point to remember is that these two statuses are not synonymous:

- `405` means the method is recognized by the server, but is not allowed on the requested resource.
- `501` means the server does not recognize or has not implemented the functionality required for that method.

The `jwebserver` command documentation states explicitly that requests other than GET/HEAD receive 501 or 405. Meanwhile, the API contract of `SimpleFileServer.createFileHandler` specifies that the file handler returns 405 for any method other than GET/HEAD. The following sections separate these two layers and show how to verify them on the running JDK.

> **Scope:** Simple Web Server only serves static files over HTTP/1.1. The tool does not provide HTTPS, HTTP/2, user authentication, or dynamic web business logic processing; it is suitable for development, testing, and debugging, not as a production server.

## 2. Distinguishing 405 and 501 According to HTTP

### 2.1. 405 Method Not Allowed

HTTP status `405 Method Not Allowed` indicates that the method in the request line is recognized by the origin server, but the target resource does not support that method.

Example:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0
```

An important header is `Allow`. Per RFC 9110, the server **MUST** send `Allow` in a 405 response to list the methods currently permitted by the resource.

With Simple Web Server's default file handler, the supported list is GET and HEAD. Therefore, if you receive 405, check the `Allow` header to confirm which methods the handler advertises.

### 2.2. 501 Not Implemented

HTTP status `501 Not Implemented` indicates that the server does not support the functionality required to fulfill the request. This is the appropriate response when the server does not recognize the method or lacks the capability to support it for any resource.

Example:

```http
HTTP/1.1 501 Not Implemented
Content-Length: 0
```

Unlike 405, RFC 9110 does not require 501 to include an `Allow` header. The server may send an explanatory body, but clients should not rely on the body content to classify the status.

### 2.3. Comparison table

| Criterion | 405 Method Not Allowed | 501 Not Implemented |
| --- | --- | --- |
| Meaning | Method is recognized, but not allowed by the target resource. | Server does not recognize or does not implement the method's functionality. |
| Typically involved layer | Handler received the request and rejected the method for the resource. | Server or handling layer has no implementation for the method. |
| Allow header | Mandatory per RFC 9110. | Not mandatory. |
| With SimpleFileServer API | File handler returns 405 for methods other than GET/HEAD. | Not the status described by `createFileHandler` contract for this case. |
| With jwebserver command | May appear. | May appear. |

Do not infer that 405 always means the file does not exist or that 501 always means the URL is wrong. These two statuses describe method-handling capability; they do not replace the 404 status for a resource not found.

## 3. Why Does the CLI Documentation Mention Both 405 and 501?

You must distinguish **the CLI command** from **the file handler API**:

1. The `jwebserver` command starts a default server used to serve a static file tree. The CLI docs specify that GET and HEAD are served; other methods may receive 501 or 405.
2. The `SimpleFileServer.createFileHandler(rootDirectory)` API creates an `HttpHandler` serving files and directory listings. The API contract states that the handler supports only HEAD/GET and returns 405 for other methods.
3. When programming with `HttpServer`, you can add a custom handler for another method and delegate remaining requests to the file handler. At that point your application extends the behavior beyond the default CLI command.

Per HTTP semantics, a server should return 501 if the method is unrecognized or unimplemented; it returns 405 if the method is recognized and implemented on the server, yet disallowed by the target resource. Consequently, do not assume every non-GET/HEAD method across every JDK version must yield the exact same status. Cross-check the documentation of the layer in use and inspect the actual response.

### 3.1. Contract of `createFileHandler`

The Java SE 27 documentation describes:

- The handler serves files and directory listings.
- The handler supports only HEAD and GET methods.
- For all other methods, the handler returns status 405.

This is crystal clear when you construct a file handler yourself in Java. If invoking the default handler directly, the expectation per the API contract is 405.

### 3.2. Contract of `jwebserver` CLI

The command documentation describes at the tool level:

- Only idempotent HEAD and GET requests are served.
- Other requests receive 501 or 405.

This is an intentionally broad description covering results from the default handling layer. When observing a specific status, record the JDK version, method, response headers, and status; do not turn a single test on one machine into an absolute rule for all JDK builds.

## 4. Commonly Used Methods That `jwebserver` Does Not Handle

| Method | General HTTP meaning | Why unsuitable for the default file server |
| --- | --- | --- |
| GET | Retrieve a representation of the resource. | Supported. |
| HEAD | Same as GET, without transferring response body. | Supported. |
| POST | Submit content for the server to process per resource. | No business processing or resource creation logic. |
| PUT | Create or replace the representation at the target URI. | No capability to write files from request body. |
| DELETE | Delete the representation of the resource. | No file deletion capability. |
| OPTIONS | Query communication options for the resource. | Default CLI does not implement OPTIONS/CORS preflight. |
| TRACE | Perform a message loop-back test along the path to the server. | Not among the two methods served by the file server. |
| CONNECT | Establish a tunnel to the target server. | Not a function of a static HTTP file server. |
| PATCH | Apply partial modifications to a representation. | No file content update logic. |

HTTP has many methods besides GET/HEAD. Just because a method is standardized or widely used does not mean Simple Web Server must implement it. By design, this tool focuses on reading static resources.

## 5. Preparing the Test Environment

Create a simple document root:

```text
demo/
└── public/
    ├── index.html
    └── sample.txt
```

Content of `public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>HTTP method test</title>
</head>
<body>
  <h1>Simple Web Server</h1>
  <p>Testing GET, HEAD, and unsupported methods.</p>
</body>
</html>
```

Content of `public/sample.txt`:

```text
Static file for HTTP method tests.
```

From the `demo` directory, start the server:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Read the startup banner to confirm the server uses port `8080` and the document root is the `public` directory. Keep this terminal open to observe request logs.

Use the loopback address so tests connect only to the machine running the server. There is no need to bind wildcard or expose ports to the LAN for this exercise.

## 6. Confirming the Two Supported Methods

Before testing unsupported methods, establish a baseline using GET and HEAD.

### 6.1. GET returns file content

```sh
curl --http1.1 -i http://127.0.0.1:8080/sample.txt
```

A successful result typically has status `200 OK`, response headers such as `Content-Type` and `Content-Length`, and a response body containing the file content.

### 6.2. HEAD returns headers only

```sh
curl --http1.1 -I http://127.0.0.1:8080/sample.txt
```

The result typically has status `200 OK` and matching headers, without a response body.

These two requests confirm the server is running and the test resource is reachable via the supported methods.

## 7. Testing 405 with Recognized Methods

Use POST, PUT, or DELETE to send requests to the same resource:

```sh
curl --http1.1 -i -X POST --data-binary "name=demo" http://127.0.0.1:8080/sample.txt
```

```sh
curl --http1.1 -i -X PUT --data-binary "replacement content" http://127.0.0.1:8080/sample.txt
```

```sh
curl --http1.1 -i -X DELETE http://127.0.0.1:8080/sample.txt
```

In these examples:

- `-X` or `--request` sets the method to send.
- `--data-binary` sends a request body for POST/PUT.
- `-i` displays response headers along with any body.
- `--http1.1` pins the protocol version so the test fits `jwebserver`'s supported scope.

If the handling layer returns 405, the response looks like:

```http
HTTP/1.1 405 Method Not Allowed
Allow: HEAD, GET
```

The order of methods in the header may vary. What you need to verify is that the `Allow` header lists the permitted methods, normally GET and HEAD.

### 7.1. Do not confuse a request body with file writing

Sending `--data-binary` does not make `jwebserver` automatically save the content to a file. The server merely receives the request; the default file handler has no upload or file replacement capability.

After trying PUT or DELETE, check again with GET if you want to confirm the original file is still served unchanged. Do not use a static file server as an upload endpoint.

### 7.2. Testing OPTIONS

```sh
curl --http1.1 -i -X OPTIONS http://127.0.0.1:8080/sample.txt
```

OPTIONS is a valid HTTP method and is defined as a safe method, yet it still lies outside Simple Web Server's GET/HEAD scope. Therefore, it may be rejected with 405 or 501 depending on the handling layer.

This is also important for CORS: browsers may send an OPTIONS preflight request before a cross-origin request. By default, `jwebserver` provides no CORS handler or required preflight response, so it cannot serve as a complete CORS backend.

## 8. Testing 501 with Unrecognized Methods

HTTP allows extending methods with new tokens. To observe how the server handles an unfamiliar method, try a hypothetical token such as `FROB`:

```sh
curl --http1.1 -i -X FROB http://127.0.0.1:8080/sample.txt
```

Per HTTP semantics, if the server does not recognize or implement that method, the appropriate response is:

```http
HTTP/1.1 501 Not Implemented
```

The `jwebserver` CLI documentation notes that methods outside GET/HEAD may receive 501 or 405. Therefore, record the actual status from your running JDK. If an unknown method is intercepted earlier by a handling layer or intermediate proxy, the status you observe may originate from that layer instead of the file handler.

### 8.1. Confirm the request sent the right method

Use curl verbose mode:

```sh
curl --http1.1 -v -X FROB http://127.0.0.1:8080/sample.txt
```

In the output, look for the request line:

```http
> FROB /sample.txt HTTP/1.1
```

This confirms curl sent the intended method. Response lines starting with `<` show the status returned by the server.

If you need to ensure a direct connection to loopback, you can add `--noproxy "*"` to prevent machine proxy settings from affecting the request:

```sh
curl --noproxy "*" --http1.1 -i -X FROB http://127.0.0.1:8080/sample.txt
```

## 9. Reading the `Allow` Header and Interpreting Responses

### 9.1. `Allow` in a 405 response

Per RFC 9110, a 405 response must include an `Allow` header. Example:

```http
HTTP/1.1 405 Method Not Allowed
Allow: HEAD, GET
```

Read this header to see which methods are permitted at the resource. With the default file handler, you typically see GET and HEAD.

Do not look only at the status line and ignore headers. `Allow` gives clients the information needed to pick another method.

### 9.2. 501 does not require `Allow`

A 501 response states that the server does not support the functionality needed for the method. The RFC does not require 501 to carry `Allow`. Thus, if a 501 response lacks this header, it is not automatically a formatting bug.

### 9.3. Interpretation table

| Observation | Interpretation |
| --- | --- |
| `405` and `Allow: GET, HEAD` | Method rejected at the resource; header advertises permitted methods. |
| `405` without `Allow` | Check whether the response came from another server/handler or proxy; RFC requires Allow in 405. |
| `501` | Server or handling layer does not recognize/implement the method. |
| `404` | Resource not found or server does not want to disclose existence; not a pure method-support test result. |
| `403` | Request denied by access policy; not synonymous with unsupported method. |
| No HTTP status received | Connection, request syntax, or protocol failed before a handler returned a response. |

## 10. Observing `jwebserver` Request Logs

The default `info` log level records the request line and status. After sending GET, HEAD, POST, and an unknown method, the server terminal may display lines similar to:

```text
127.0.0.1 - - [27/Nov/2026:05:00:00 +0000] "GET /sample.txt HTTP/1.1" 200 -
127.0.0.1 - - [27/Nov/2026:05:00:01 +0000] "HEAD /sample.txt HTTP/1.1" 200 -
127.0.0.1 - - [27/Nov/2026:05:00:02 +0000] "POST /sample.txt HTTP/1.1" 405 -
127.0.0.1 - - [27/Nov/2026:05:00:03 +0000] "FROB /sample.txt HTTP/1.1" 501 -
```

This is illustrative data; actual statuses depend on the method and JDK handling layer.

If you need header details as well, restart the server with:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o verbose
```

The `verbose` level adds request headers, response headers, and the absolute path of the requested resource. Review logs before sharing because request headers may contain sensitive data.

The `none` level disables per-request logging. If you select this level, use curl output to verify method and status.

## 11. Distinguishing Method Errors from Resource Errors

Several HTTP errors can appear during the same test session yet carry different meanings:

| Status | Meaning | Example in this lesson |
| --- | --- | --- |
| `200 OK` | Request processed successfully. | GET an existing file. |
| `301 Moved Permanently` | URL redirected. | Requesting a directory missing a trailing `/`. |
| `404 Not Found` | Resource not found or existence not disclosed. | GET a path with no file. |
| `405 Method Not Allowed` | Method recognized, yet not allowed by the resource. | POST/PUT to the default file handler. |
| `501 Not Implemented` | Server does not recognize or implement the method. | Unsupported extension method. |
| `400 Bad Request` | Request invalid at protocol/syntax level. | Malformed request line or header. |

When the status is 405 or 501, do not rename files or change the document root to "fix the error". First identify the method sent and the handling layer that produced the response.

## 12. When Do You Need to Extend via API Instead of the CLI?

If an application needs POST, PUT, or DELETE, the `jwebserver` CLI has no option to enable these methods. You need to build a server using the `com.sun.net.httpserver` API and register appropriate handlers yourself.

Java SE 27 provides `HttpHandlers.handleOrElse` to select a handler conditionally. You can combine a custom handler with the file handler:

```java
var fileHandler =
    SimpleFileServer.createFileHandler(Path.of("public").toAbsolutePath());

var handler = HttpHandlers.handleOrElse(
    request -> request.getRequestMethod().equals("PUT"),
    exchange -> {
        // Validate the request, authorize the caller,
        // process the body, persist the resource, and send a response.
    },
    fileHandler
);
```

This snippet illustrates routing PUT to a custom handler; the inner processing must be implemented completely. A custom handler needs to validate identity, permissions, paths, size, and request body before writing data.

Requests not matching the PUT condition are delegated to the file handler. If the method is still outside GET/HEAD, the default file handler will reject it according to the API contract.

This is Java API-level extension, not a built-in CLI configuration option.

## 13. Combined Practice

### 13.1. Start

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

### 13.2. Send methods

```sh
# Supported methods:
curl --http1.1 -i http://127.0.0.1:8080/sample.txt
curl --http1.1 -I http://127.0.0.1:8080/sample.txt

# Known methods not served by the file server:
curl --http1.1 -i -X POST --data-binary "demo" http://127.0.0.1:8080/sample.txt
curl --http1.1 -i -X PUT --data-binary "demo" http://127.0.0.1:8080/sample.txt
curl --http1.1 -i -X DELETE http://127.0.0.1:8080/sample.txt
curl --http1.1 -i -X OPTIONS http://127.0.0.1:8080/sample.txt

# Unfamiliar extension method:
curl --http1.1 -i -X FROB http://127.0.0.1:8080/sample.txt
```

### 13.3. Record results

| Method | Received status | Allow header | Conclusion |
| --- | --- | --- | --- |
| GET | Record result | Record if present | Method supported. |
| HEAD | Record result | Record if present | Method supported. |
| POST | Record result | Record if present | Check 405/501. |
| PUT | Record result | Record if present | Check 405/501. |
| DELETE | Record result | Record if present | Check 405/501. |
| OPTIONS | Record result | Record if present | Check 405/501. |
| FROB | Record result | Record if present | Check how server handles unrecognized method. |

When finished, stop the server with **Ctrl+C**.

## 14. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| POST returns 405 | File handler recognized the request but disallowed the method on the resource. | Read `Allow` header; use GET/HEAD or write a custom handler. |
| POST returns 501 | CLI handling layer did not implement the method per its classification. | Check the JDK CLI docs and record the actual status. |
| Unknown method returns 501 | Server does not recognize the method or does not implement that functionality. | This is an appropriate response per RFC 9110. |
| Unknown method returns 405 | Handling layer routed the request to a handler that rejects the method. | Read `Allow` and identify the active handler. |
| 405 response lacks Allow | Response may come from another proxy/handler or non-RFC-compliant implementation. | Run curl directly against loopback and inspect response headers. |
| OPTIONS is rejected | Default CLI has no OPTIONS handler. | If CORS/preflight is needed, build a handler or use a CORS-capable server. |
| PUT neither creates nor replaces file content | Simple Web Server is not a file upload server. | Use a backend/API with explicit authorization and write handling. |
| Curl does not send the intended method | Command syntax or shell alias altered invocation. | Use `curl.exe` on PowerShell and `-v` to inspect the request line. |
| Browser yields different results from curl | Browser may send OPTIONS preflight or route through proxy/cache. | Check Network panel and test directly with curl against loopback. |
| No requests appear in terminal | Server runs `-o none` or requests did not reach this process. | Use `-o info`, verify port and URL. |

## 15. Self-Check Exercises

1. Send GET and HEAD to the same file. Record statuses and explain why both methods are served.
2. Send POST with a request body. Confirm the body is not saved to the file by the default CLI.
3. Send PUT and DELETE to a file. Distinguish method status from file existence status.
4. Send OPTIONS and explain why even a safe method may not be supported by Simple Web Server.
5. Send the hypothetical method `FROB`. Observe whether the server returns 405 or 501 and explain the outcome per RFC 9110.
6. Upon receiving 405, locate the `Allow` header and explain its role.
7. Upon receiving 501, explain why the `Allow` header is not required.
8. Compare the contract of `SimpleFileServer.createFileHandler` with the general description of the `jwebserver` command.
9. Use `info` logs to match the request line and status against curl output.
10. Explain how to extend using `HttpHandlers.handleOrElse` when an application needs a dedicated PUT handler.

**Completion criteria:** you distinguish 405 and 501 per HTTP semantics, understand why the CLI docs allow both, know the 405 contract of the file handler API, verify methods and the Allow header with curl, and recognize Simple Web Server's limits when write handling or CORS is needed.

## 16. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): confirms the CLI serves only HEAD/GET and other methods may receive 501 or 405.
- [Oracle Java SE 27 — SimpleFileServer API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): contract of `createFileHandler`, supporting only HEAD/GET and returning 405 for other methods; extension path via additional handlers.
- [Oracle Java SE 27 — HttpHandlers API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandlers.html): API for conditional handler composition.
- [RFC 9110 — HTTP Semantics, Section 9.1 and 9.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.1): method rules, method extensibility, and standard methods.
- [RFC 9110 — Section 10.2.1 Allow](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1): meaning and requirements of the `Allow` header.
- [RFC 9110 — Section 15.5.6 405 Method Not Allowed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6): definition of status 405 and requirement to send Allow.
- [RFC 9110 — Section 15.6.2 501 Not Implemented](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2): definition of status 501.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): design purpose and scope of Simple Web Server introduced in Java 18.
