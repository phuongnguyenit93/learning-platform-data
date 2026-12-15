# GET and HEAD: Checking Status, Headers, and Differences in Response Body

## 1. What Are GET and HEAD Used For?

Starting from **Java 18**, the JDK provides **Simple Web Server** via the `jwebserver` command to serve static resources during development, testing, and debugging. The tool remains supported on modern JDKs, including JDK 27.

Simple Web Server supports two HTTP methods:

- **GET:** requests a resource and receives the resource content in the response body.
- **HEAD:** requests metadata of the same resource, receiving response headers without a response body.

Both methods are idempotent. Given the same URL and request conditions, HEAD is processed using the exact same resource selection as GET. The main difference is that HEAD does not send the response content.

For example, for an HTML file:

```http
GET /index.html HTTP/1.1
Host: 127.0.0.1:8080
```

the server returns status, headers, and the HTML content.

A HEAD request:

```http
HEAD /index.html HTTP/1.1
Host: 127.0.0.1:8080
```

causes the server to return the corresponding status and headers, without sending the HTML body.

HEAD is useful when you want to check whether a URL exists, its content type, representation size, or response info without downloading the file content to the client.

> **Scope:** Simple Web Server only serves static resources over HTTP/1.1. The tool does not support HTTP/2, HTTPS, user authentication, or dynamic web business logic processing; it is suitable for development, testing, and debugging, not as a production server.

## 2. Understanding a Response: Status Line, Headers, and Body

An HTTP response typically has three parts:

```text
HTTP/1.1 200 OK                 <- Status line
Content-Type: text/html        <- Response headers
Content-Length: 148

<!doctype html>                <- Response body
<html>...</html>
```

| Component | Meaning |
| --- | --- |
| Status line | HTTP version, status code, and status reason phrase. |
| Response headers | Metadata about the response and the selected resource. |
| Response body | The representation content sent back to the client, if the response has a body. |

For example, when GETting an HTML file succeeds:

- Status may be `200 OK`.
- `Content-Type` typically indicates `text/html`.
- `Content-Length`, if sent, indicates the number of bytes in the content.
- Response body contains the HTML content.

When HEADing the same URL:

- Status is normally the same as GET for the same resource and request conditions.
- Headers describing the representation are sent corresponding to GET.
- There is no response body.

**Do not confuse response headers with request headers.** Request headers are sent by the client, such as `Host`, `User-Agent`, and `Accept`. Response headers are sent back by the server, such as `Content-Type`, `Content-Length`, and `Location`.

## 3. GET: Fetching Resource Content

Suppose the served directory has the structure:

```text
public/
├── index.html
├── about.html
├── assets/
│   └── app.css
└── data/
    └── sample.json
```

Start the server from the parent directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

Send GET to the home page:

```sh
curl -i http://127.0.0.1:8080/
```

The `-i` option tells curl to display response headers along with the response body. A successful output looks illustratively like:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 05:00:00 GMT
Content-type: text/html
Content-length: 148

<!doctype html>
<html lang="en">
...
</html>
```

Actual timestamps, sizes, and headers depend on the file, JDK, and environment. The snippet above only illustrates response structure.

GET performs two observable actions:

1. The server locates the resource matching the URI path in the document root.
2. If the resource is served, the server sends the representation content in the response body.

Some example requests:

```sh
# HTML page:
curl -i http://127.0.0.1:8080/about.html

# CSS file:
curl -i http://127.0.0.1:8080/assets/app.css

# JSON file:
curl -i http://127.0.0.1:8080/data/sample.json
```

GET is appropriate when you need to view actual content, check encoding, read JSON, verify HTML, or download files.

## 4. HEAD: Fetching Metadata Only, Without Response Body

### 4.1. Sending HEAD with curl

The `-I` (or `--head`) option of curl sends a HEAD request:

```sh
curl -I http://127.0.0.1:8080/about.html
```

Illustrative response:

```http
HTTP/1.1 200 OK
Date: Fri, 27 Nov 2026 05:00:00 GMT
Content-type: text/html
Content-length: 148
```

You receive the status and headers, but not the HTML content after the headers.

This is a quick way to inspect a resource's metadata. HEAD does not download the body representation to the client like GET does.

### 4.2. HEAD is not GET with terminal output hidden

The following two operations differ:

```sh
# HEAD: server receives request method HEAD and sends no body:
curl -I http://127.0.0.1:8080/about.html

# GET: server receives GET; curl discards body from terminal output:
curl -sS -D - -o /dev/null http://127.0.0.1:8080/about.html
```

The second command still sends GET and the server still generates the response body. The `-o /dev/null` option merely tells curl to discard the received content on the client side; `-D -` prints response headers to standard output.

On Windows PowerShell, you can use:

```powershell
# HEAD:
curl.exe -I http://127.0.0.1:8080/about.html

# GET, print headers and discard body:
curl.exe -sS -D - -o NUL http://127.0.0.1:8080/about.html
```

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Explicitly invoke `curl.exe` to use the real curl.

### 4.3. HEAD does not mean the server skips processing the resource

The server still has to locate the resource and build a response appropriate for the request. For a static file, the server can gather necessary metadata such as content type and size. The protocol difference is that the client does not receive a response body.

Do not assume HEAD is always cheaper than GET in every implementation or for every resource type. With Simple Web Server, the direct purpose of HEAD is to obtain headers without transferring the file content to the client.

## 5. Comparing GET and HEAD

| Criterion | GET | HEAD |
| --- | --- | --- |
| Purpose | Retrieve resource content. | Inspect resource metadata. |
| Response status | Status code per resource handling result. | Typically matches GET for the same URL and request conditions. |
| Response headers | Yes. | Yes, typically matching GET. |
| Response body | Contains content when the response has a body. | Does not send a response body. |
| Downloads file content to client | Yes. | No. |
| Used to check Content-Type | Yes. | Yes. |
| Used to check Content-Length | Yes. | Yes if the server sends this header. |
| Used to read HTML/JSON/CSS | Yes. | No; HEAD returns no content to read. |
| Method supported by Simple Web Server | Yes. | Yes. |

Per HTTP semantics, HEAD is identical to GET except that the server **MUST NOT send response content**. The server should send the same headers as GET, though it may omit headers whose values can only be determined while generating the content. If a HEAD response includes `Content-Length`, that value must equal the number of bytes the corresponding GET response would send.

Therefore:

- Not seeing `Content-Length` in HEAD does not automatically mean the request failed.
- If `Content-Length` is present, interpret it as the size of the corresponding GET representation, not the HEAD body size (since HEAD has no body).
- Do not use HEAD to verify file content; use GET when you need to read or check the body.

## 6. Reading Common Response Headers

### 6.1. Content-Type

`Content-Type` indicates the media type of the selected representation.

Example:

```http
Content-Type: text/html
```

or:

```http
Content-Type: application/json
```

Simple Web Server uses a built-in MIME table to infer content types from file extensions. HEAD can check the content type without downloading the file content.

```sh
curl -I http://127.0.0.1:8080/about.html
curl -I http://127.0.0.1:8080/assets/app.css
curl -I http://127.0.0.1:8080/data/sample.json
```

The actual type must be checked from the running JDK's response; do not merely guess from the filename.

### 6.2. Content-Length

`Content-Length` indicates the length of the response content in **bytes**, not character count.

Example:

```http
Content-Length: 148
```

For GET, this value describes the byte length of the response body when sent with a known length. For HEAD, if the header is sent, the value must match the body that GET for the same resource would send.

A single Unicode character can occupy multiple bytes in UTF-8. Therefore, do not take the visible character count in HTML and compare it directly with `Content-Length`.

### 6.3. Last-Modified and other metadata headers

A response may contain other metadata headers, such as `Last-Modified`, `Date`, or `Location`, depending on resource type and HTTP handling.

Not every header is guaranteed to appear in every response. Read the actual headers instead of assuming a fixed list.

### 6.4. Location

`Location` typically appears in redirect responses.

For example, when requesting a directory missing a trailing slash:

```http
HTTP/1.1 301 Moved Permanently
Location: /docs/
```

HEAD to that URL can also receive the redirect status and `Location` header, without receiving the redirect response body.

Use:

```sh
curl -I http://127.0.0.1:8080/docs
curl -I -L http://127.0.0.1:8080/docs
```

The first command observes the initial redirect; the second tells curl to follow redirects and displays headers of the responses along the way.

## 7. GET and HEAD Across Different Resource Types

### 7.1. Existing file

For `/about.html`:

```sh
curl -i http://127.0.0.1:8080/about.html
curl -I http://127.0.0.1:8080/about.html
```

Both normally return `200 OK`. GET returns HTML; HEAD returns headers only.

### 7.2. Directory with an index file

Suppose you have:

```text
public/
└── docs/
    ├── index.html
    └── guide.html
```

Send:

```sh
curl -i http://127.0.0.1:8080/docs/
curl -I http://127.0.0.1:8080/docs/
```

GET returns the index file content. HEAD provides the status and headers of the index representation without sending the HTML body.

### 7.3. Directory without an index file

If the directory lacks an index file, GET returns an HTML directory listing.

```sh
curl -i http://127.0.0.1:8080/downloads/
curl -I http://127.0.0.1:8080/downloads/
```

HEAD still allows checking the status and headers of the directory listing response without receiving the HTML listing in the body.

This is useful when you want to verify a directory URL is served without downloading the content list to the client.

### 7.4. Non-existent resource

Send:

```sh
curl -i http://127.0.0.1:8080/missing.html
curl -I http://127.0.0.1:8080/missing.html
```

Both typically return `404 Not Found`. With GET, the response may contain an error explanation body. With HEAD, the status is returned with no response body.

HEAD is useful for checking URL status, though it does not give you the error page content.

### 7.5. Directory missing a trailing slash

Send:

```sh
curl -i http://127.0.0.1:8080/docs
curl -I http://127.0.0.1:8080/docs
```

If `docs` is a directory, the server may return `301 Moved Permanently` with the header `Location: /docs/`. With HEAD, the redirect response has no body.

### 7.6. Comparison table by resource

| Resource | GET | HEAD |
| --- | --- | --- |
| Existing file | Typically `200` and file content. | Typically `200`, headers, no body. |
| Directory with index | Index file content. | Headers of index representation, no body. |
| Directory without index | HTML directory listing. | Headers of listing response, no body. |
| Non-existent file | Typically `404`, may have error body. | Typically `404`, no body. |
| Directory URL missing `/` | May receive `301` and redirect body. | May receive `301` and Location header, no body. |

Exact statuses and headers depend on the resource, request, and implementation. Verify the actual response with curl.

## 8. Checking Methods via `jwebserver` Logs

The default `info` log level records the request line and status. Example log output looks like:

```text
127.0.0.1 - - [27/Nov/2026:05:00:00 +0000] "GET /about.html HTTP/1.1" 200 -
127.0.0.1 - - [27/Nov/2026:05:00:01 +0000] "HEAD /about.html HTTP/1.1" 200 -
```

When running:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

you can send GET and HEAD from another terminal and observe the logs. The method in the request line distinguishes the two request types, while the status indicates the handling outcome.

If you need to inspect request headers and response headers, run with:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o verbose
```

The `verbose` level adds headers and the absolute path of the requested resource. Review logs before sharing because request headers may contain sensitive data.

The `none` level disables per-request logging; when using this level, you cannot rely on console request logs to compare GET and HEAD.

## 9. Methods Other Than GET/HEAD Are Not Served by Simple Web Server

Simple Web Server is a static file server, not a backend API. The CLI documentation states that only idempotent GET and HEAD requests are served; other methods receive `501 Not Implemented` or `405 Method Not Allowed` depending on the handling path.

Example testing POST:

```sh
curl -i -X POST -d "name=demo" http://127.0.0.1:8080/about.html
```

The response is typically one of the unsupported-method codes, such as `405` or `501`. Do not use POST, PUT, or DELETE to upload, write, modify, or delete files via `jwebserver`.

The Java SE 27 API for `SimpleFileServer.createFileHandler` also states that the file handler supports HEAD and GET; if more methods are needed, developers must add custom handlers or compose handlers using the HTTP server APIs.

## 10. Practice: Comparing GET and HEAD on the Same Resource

### 10.1. Prepare the document root

Create the structure:

```text
demo/
└── public/
    ├── index.html
    ├── about.html
    ├── docs/
    │   └── index.html
    ├── downloads/
    │   ├── sample.txt
    │   └── data.json
    └── assets/
        └── app.css
```

Example content of `public/about.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>GET and HEAD</title>
</head>
<body>
  <h1>HTTP Method Test</h1>
  <p>This page is used to compare GET and HEAD.</p>
</body>
</html>
```

### 10.2. Start the server

From the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

### 10.3. Send GET

```sh
curl -i http://127.0.0.1:8080/about.html
```

Record the status, `Content-Type`, `Content-Length` if present, and body content.

### 10.4. Send HEAD

```sh
curl -I http://127.0.0.1:8080/about.html
```

Record the status and headers. Confirm the terminal displays no HTML body.

### 10.5. Compare headers of GET and HEAD

You can print GET headers without displaying the body:

```sh
curl -sS -D - -o /dev/null http://127.0.0.1:8080/about.html
```

Then compare with:

```sh
curl -sS -I http://127.0.0.1:8080/about.html
```

Check the headers describing the same representation. If `Content-Length` appears in both responses, the HEAD value must match the byte count of GET's body. If a header is omitted, check whether it is a header determinable only while generating the body.

### 10.6. Test other cases

```sh
# Existing file:
curl -I http://127.0.0.1:8080/assets/app.css

# Directory with index:
curl -I http://127.0.0.1:8080/docs/

# Directory without index:
curl -I http://127.0.0.1:8080/downloads/

# Non-existent resource:
curl -I http://127.0.0.1:8080/not-found.txt

# Directory redirect:
curl -I http://127.0.0.1:8080/docs
```

Send corresponding GET requests if you need to inspect the body:

```sh
curl -i http://127.0.0.1:8080/docs/
curl -i http://127.0.0.1:8080/downloads/
curl -i http://127.0.0.1:8080/not-found.txt
```

### 10.7. Results recording table

| URL | GET: status/body | HEAD: status/body | Headers to compare |
| --- | --- | --- | --- |
| `/about.html` | Record status and HTML body. | Record status; empty body. | `Content-Type`, `Content-Length` if present. |
| `/docs/` | Record status and index body. | Record status; empty body. | Metadata of index representation. |
| `/downloads/` | Record status and HTML listing. | Record status; empty body. | `Content-Type` of listing and other headers if present. |
| `/not-found.txt` | Record error status and body if any. | Record matching status; empty body. | Error status and headers if any. |
| `/docs` | Record redirect status and body if any. | Record redirect status; empty body. | `Location`. |

When finished, stop the server with **Ctrl+C**.

## 11. Troubleshooting Common Issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `curl -I` only shows headers | This is the right behavior for HEAD. | Use GET if you need to view the response body. |
| GET returns `200`, HEAD returns a different status | Requests are not identical, or there is a redirect, conditional header, or client/proxy difference. | Send the same URL and header conditions; use `curl -v` to see the actual request. |
| HEAD lacks `Content-Length` | The server may omit headers computable only while generating content. | Do not conclude the resource is broken from this header alone; test with GET. |
| HEAD `Content-Length` differs from GET | Requests did not select the same representation or responses differed. | Compare URL, query, and request headers; verify on the exact same resource. |
| HEAD returns `404` | Resource does not exist or is not served. | Check URL path and document root with GET/HEAD. |
| Curl reports unable to connect | Server is not running, wrong port, or unsuitable bind address. | Read the startup banner and use the exact URL. |
| POST returns `405` or `501` | Method is not supported by the file server. | Use GET/HEAD or build an appropriate backend/handler. |
| HEAD follows redirect but shows no body | HEAD sends no response body even for redirect responses. | Read `Location`; use GET if you need to see the response body. |
| PowerShell `curl` does not behave like examples | `curl` may be an alias for `Invoke-WebRequest`. | Invoke `curl.exe`. |

## 12. Self-Check Exercises

1. Send GET and HEAD to the same HTML file. Compare status, headers, and response body.
2. Use `curl -i` and `curl -I`. Explain which method is sent in each command.
3. Use `curl -sS -D - -o /dev/null` to print GET headers while discarding the body client-side. Explain why this operation is still GET.
4. Compare `Content-Type` of HTML, CSS, and JSON via HEAD.
5. Inspect `Content-Length` of GET and HEAD. Explain why the value, if sent in HEAD, describes the corresponding GET body rather than a HEAD body.
6. Send HEAD to a directory with an index and a directory without an index. Compare status and headers.
7. Send HEAD to a non-existent resource. Explain why the response has no body yet still indicates the error via status.
8. Send HEAD to a directory URL missing a trailing `/`. Read the `Location` header.
9. Send POST to a static file and explain why `jwebserver` is not an upload API.
10. Run the server with `info` log level and observe the method in the request log.

**Completion criteria:** you accurately distinguish GET and HEAD, use curl to send the right method, read status and response headers, understand HEAD's empty-body rule, interpret Content-Type/Content-Length/Location, and recognize Simple Web Server's method limits.

## 13. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): confirms Simple Web Server only serves HEAD and GET; other methods receive 501 or 405.
- [Oracle Java SE 27 — SimpleFileServer API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): describes the file handler supporting HEAD and GET; additional handlers can be added when extra methods are needed.
- [RFC 9110 — HTTP Semantics, Section 9.3.2 HEAD](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.2): defines HEAD as identical to GET except no response content may be sent; explains headers in HEAD responses.
- [curl — Command line options](https://curl.se/docs/manpage.html): describes `-I`/`--head`, `-i`/`--include`, `-D`/`--dump-header`, and `-o`/`--output`.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): purpose and scope of Simple Web Server introduced in Java 18.
