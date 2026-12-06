# Reading and Interpreting Raw HTTP Messages with Command-Line Tools

## 1. Why Do API Designers Need to Read Raw HTTP Messages?

An API is not just a function that takes JSON and returns JSON. Between two integrated systems lie **HTTP methods, request targets, protocol versions, headers, body contents, status codes, proxies, TLS, timeouts, and transport rules**. Those details determine whether both sides honor the same contract.

For example, a client calls an order-creation API and receives **415 Unsupported Media Type**. The JSON payload may be completely valid syntactically, yet the client forgot to send **Content-Type: application/json**. Looking only at an SDK object, a developer might hunt for bugs in the order data while the real bug sits in a header. Or a client hits a timeout after a POST and retries the order, even though the server committed before the response was lost.

In module **INTEGRATION_API_FUNDAMENTALS**, an API is treated as a **communication contract between systems**. Being able to observe and interpret HTTP messages verifies that contract across all perspectives: request–response, exchanged data, errors, compatibility, security, reliability, and performance.

**After this lesson, learners will be able to:**

1. Analyze request lines, status lines, headers, bodies, and HTTP/1.1 message framing rules.
2. Use **curl** to inspect requests, responses, redirects, statuses, timings, and transmitted content.
3. Hand-craft a text-based HTTP/1.1 request to a test server using command-line tools.
4. Distinguish text-based HTTP/1.1 messages from HTTP/2, HTTP/3, and TLS-encrypted data.
5. Diagnose common causes of 400, 401, 403, 404, 405, 406, 409, 412, 415, 422, 429, 502, 503, and 504 errors from exchange evidence.
6. Record reproducible investigation notes without exposing tokens or sensitive data.

**Scope:** Raw request/status line examples here apply primarily to **HTTP/1.1**. With HTTP/2 and HTTP/3, CLI tools remain valuable, yet the actual wire format **is no longer HTTP/1.1 text lines**.

## 2. Before Opening the Terminal: Distinguish Four Observation Layers

An API call can pass through these layers:

~~~text
Application / SDK
   |
   |  Calls "getOrder(id)" or builds payload
   v
HTTP client (curl, library, browser)
   |
   |  Method, URI, headers, body; HTTP encoding
   v
TLS / connection / proxy / gateway
   |
   |  Encrypted bytes, framing, routing, connections
   v
API server
   |
   |  Parses HTTP, authenticates, validates, runs business logic
   v
Response returns through corresponding layers
~~~

| Observation Layer | What Is Visible? | What Can It Not Prove Alone? |
| --- | --- | --- |
| **SDK / code** | Function calls, request/response objects, exceptions | Whether actual HTTP bytes match the constructed objects |
| **curl -v / -i** | HTTP method/target/headers, status/headers/body as rendered by curl | That this is the exact raw wire bytes across every HTTP version |
| **Packet capture** | TCP/UDP packets and wire bytes; for HTTPS, typically encrypted TLS data | Cleartext HTTP content without appropriate decryption |
| **Gateway/server logs** | What that component received, parsed, and returned | Whether the client received the full response or downstream definitely did not commit |

**One viewpoint does not replace the others.** For instance, a gateway may rewrite headers, decompress bodies, or return 502 on behalf of a backend. When proving "what the server received", cross-check the caller's view against gateway and server logs using a shared request ID or trace ID.

## 3. Basic Structure of an HTTP/1.1 Request

A text-based HTTP/1.1 request typically has three parts: **request line**, **header section**, **blank line**, then **body if present**.

~~~http
GET /v1/orders/ord_42?include=items HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-Id: req-42

~~~

Diagram:

~~~text
GET /v1/orders/ord_42?include=items HTTP/1.1
|   |                                |
|   |                                +-- HTTP version
|   +-- Request target: path and query
+-- Method

Host: api.example.test                <-- Header field
Accept: application/json              <-- Header field
X-Request-Id: req-42                  <-- Header field
                                      <-- Blank line ending headers
[Body if used by method and contract]
~~~

### 3.1. Request Line

Typical structure:

~~~text
METHOD SP request-target SP HTTP-version CRLF
~~~

Where:

- **METHOD:** methods like GET, POST, PUT, PATCH, DELETE, HEAD.
- **request-target:** the target sent in the request line. Typically **path + query** when talking directly to an origin server over HTTP/1.1.
- **HTTP-version:** e.g., **HTTP/1.1**.
- **SP:** ASCII space; **CRLF:** the two bytes **\r\n** ending a line.

For example, **GET /v1/orders?status=paid&pageSize=50 HTTP/1.1** separates the query with **?** and joins parameter pairs with **&**. Characters such as spaces and accented letters in URIs must be properly encoded; never insert raw spaces into a request target.

When interacting with HTTP proxies, **absolute-form** request targets can appear, such as **GET http://example.test/path HTTP/1.1**. The **CONNECT** method uses a special request target form to establish tunnels. Therefore, do not assume every HTTP/1.1 request contains only a path.

### 3.2. Headers

Header lines follow **field-name: field-value**.

| Header | Role in Integration APIs |
| --- | --- |
| **Host** | Identifies the target host/authority in HTTP/1.1; crucial when multiple services share an IP address |
| **Accept** | Response representations acceptable to the client |
| **Content-Type** | Representation type of the body being sent, e.g., **application/json** |
| **Authorization** | Request credentials, typically sensitive data |
| **Content-Length** | Body length in bytes when using length-based framing |
| **Transfer-Encoding** | Transport body encoding in HTTP/1.1, e.g., **chunked** |
| **Content-Encoding** | Content representation encoding, e.g., **gzip** |
| **If-Match** | Resource update precondition based on entity tag to prevent lost updates |
| **If-None-Match** | Conditional cache or request check |
| **Idempotency-Key** | Application header commonly used to identify the same write intent, if supported by server |
| **traceparent / X-Request-Id** | Call correlation metadata for observability, per standard or convention |

HTTP field names are **case-insensitive**; **content-type** and **Content-Type** refer to the same name. However, **values** can have header-specific case sensitivity, and **duplicate headers must not be combined arbitrarily**. For example, multiple **Set-Cookie** fields follow special rules.

**Host** is an HTTP header, while **TLS SNI** is used during TLS setup to indicate the target hostname. They usually match yet sit at **two different layers**; when diagnosing misrouting, inspect URL, Host, proxy, and SNI together.

### 3.3. Blank Line and Body

In HTTP/1.1, every header line ends with **CRLF**. **An empty CRLF line** terminates the header section:

~~~text
Host: api.example.test\r\n
Accept: application/json\r\n
\r\n
[body starts here if present]
~~~

The **\r\n** sequences above are **notation representing bytes**, not four literal characters printed inside a real request. Terminals usually do not visually distinguish CRLF from LF alone; when exact line endings matter, use a byte/hex viewer.

Not every request has a body. Standard GET carries no body, and content inside a GET body lacks universal semantics for filtering data; search parameters belong in the URI. POST/PUT/PATCH typically carry bodies, yet **their exact content and meaning are defined by the API contract**, not the method name alone.

## 4. Structure of an HTTP/1.1 Response

A response has a **status line**, **headers**, a **blank line**, and then a **body if permitted by rules**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: private, no-store
Content-Length: 42

{"id":"ord_42","status":"PAID","items":[]}
~~~

The JSON body in the example is **42 ASCII bytes**, matching **Content-Length: 42**. With Vietnamese text or compression, byte count must be measured from the actual transmitted representation, not by counting "visible characters".

### 4.1. Status Line

~~~text
HTTP-version SP status-code SP reason-phrase CRLF
~~~

In HTTP/1.1, **200** is the status code; **OK** is the traditional descriptive text (*reason phrase*). When code handles responses, rely on the **numeric code**, never parsing **OK**, **Not Found**, or localized text. HTTP/2 and HTTP/3 do not use text status lines like HTTP/1.1.

Status classes:

| Class | General Meaning | Examples |
| --- | --- | --- |
| **1xx** | Interim processing information | 100 Continue |
| **2xx** | Success per operation semantics | 200, 201, 202, 204 |
| **3xx** | Redirection or conditional handling | 301, 302, 304, 307, 308 |
| **4xx** | Client-side request/condition issue | 400, 401, 403, 404, 409, 412, 415, 429 |
| **5xx** | Server/gateway unable to complete request | 500, 502, 503, 504 |

Not every status carries a response body. For instance, **HEAD** responses carry no body, and **1xx**, **204**, and **304** responses also carry no content body per HTTP semantics. Do not assume a missing body is always an error, nor assume a body must exist solely because **Content-Type** is present.

### 4.2. Headers Related to Representation, Caching, and Preconditions

In the example response:

- **Content-Type: application/json** tells the client the body is JSON.
- **ETag: "order-v7"** is a server-generated validator usable with **If-Match** or **If-None-Match** per rules.
- **Cache-Control: private, no-store** expresses this example's caching policy; do not assume every API forbids caching.
- **Content-Length: 42** declares the content length per HTTP/1.1 rules in the example.

Clients must check **status, Content-Type, body, and the business contract**. Returning HTTP 200 does not automatically prove JSON matches the schema or that secondary business work succeeded.

## 5. Preparing Tools and Test Environments

Core tools:

| Tool | What Is It Used For? | Notes |
| --- | --- | --- |
| **curl** | Sends HTTP requests, inspects request/response, traces, timings | Available across OSes; HTTP/2 and HTTP/3 support depends on build |
| **jq** | Reads/queries fields in JSON responses | Optional; not needed to view raw HTTP |
| **nc / netcat** | Opens TCP connections and sends hand-crafted HTTP/1.1 lines | Suitable only for plain HTTP or internal labs; does not handle TLS itself |
| **openssl s_client** | Opens test TLS connections, sends manual HTTP/1.1 | Needs proper SNI, certificates, and ALPN flags |
| **hexdump / xxd** | Displays bytes when checking CRLF or binary bodies | Command name/flags vary by OS |

In illustrative commands, **https://api.example.test** is a **fictional endpoint** for classroom contracts, not a live public service. Replace it with an authorized test endpoint. For commands needing a simple public host, **https://example.com/** is used solely to observe HTTP and TLS; actual statuses/headers may vary.

**Windows PowerShell 5.1:** `curl` may be an alias for **Invoke-WebRequest**, not the curl binary. Use **curl.exe** to run the options shown below accurately. On Linux/macOS or shells with standard curl, use **curl**.

### 5.1. Verify Available Tools

~~~bash
curl --version
~~~

On PowerShell:

~~~powershell
curl.exe --version
~~~

Output shows version and features such as **HTTP2**, **HTTP3**, and **OpenSSL/Schannel** depending on the build. Never assume HTTP/3 or HTTP/2 flags work on every machine just because curl is installed.

## 6. First Practice: Inspecting Status and Body with curl

### 6.1. Basic Command

~~~bash
curl -i --http1.1 https://example.com/
~~~

Options:

- **-i** or **--include:** prints response headers together with the body.
- **--http1.1:** instructs curl to use HTTP/1.1 for the HTTP connection, making text status lines easy to observe.
- Without **-X**, curl defaults to GET for this read call.

Output (abbreviated, **illustrative only**):

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Length: 1256

<!doctype html>
<html>...</html>
~~~

Do not memorize **Content-Length** or status codes of an external website from an illustration: real values vary by server, CDN, time, compression, and service updates.

When using **-i**, identify where the header section ends and the body begins. With redirects or interim responses like **100 Continue**, **multiple header blocks** can appear in a single curl invocation.

### 6.2. Viewing Response Headers Only

~~~bash
curl -I --http1.1 https://example.com/
~~~

**-I / --head** normally causes curl to send **HEAD**, receiving headers only. Some servers handle HEAD differently from GET; never use HEAD output to draw conclusions about a GET response body.

To **run a real GET yet print only headers to the terminal**, use:

~~~bash
curl -sS -D - -o /dev/null --http1.1 https://example.com/
~~~

Where:

- **-sS:** hides progress meters while still reporting errors.
- **-D -:** writes response headers to stdout.
- **-o /dev/null:** discards body on Linux/macOS; on Windows with curl.exe, use **-o NUL**.

This is a practical way to inspect **GET** headers without flooding the terminal with HTML or JSON.

### 6.3. Saving Headers and Body Separately for Inspection

~~~bash
curl -sS --http1.1 \
  -D response-headers.txt \
  -o response-body.html \
  https://example.com/
~~~

Afterward, inspect both files with a text viewer. **response-headers.txt** contains the header blocks curl received; **response-body.html** holds the saved body, potentially decoded/decompressed depending on curl flags.

**Only save data from endpoints you are authorized to test.** Headers can carry cookies, tokens, or internal info. Never commit debug files holding sensitive data into repositories.

## 7. Inspecting Request and Response in Verbose Mode

The most important command for reading HTTP contracts:

~~~bash
curl --http1.1 -v https://example.com/ -o /dev/null
~~~

**-v / --verbose** prints diagnostic output, normally to **stderr**, including DNS, connection setup, TLS, request lines, and response lines as rendered by curl. Lines starting with **>** denote the request, lines with **<** denote the response, and **\*** marks curl's diagnostic notes.

Abbreviated example:

~~~text
* Connected to example.com (...) port 443
* SSL connection using TLSv1.3 ...
> GET / HTTP/1.1
> Host: example.com
> User-Agent: curl/...
> Accept: */*
>
< HTTP/1.1 200 OK
< Content-Type: text/html
< Content-Length: ...
<
~~~

This is **formatted diagnostic output**, not a verbatim capture of every byte on the wire. TLS encrypts the actual HTTP bytes on the network; curl prints data before encryption or after decryption as appropriate.

### 7.1. How to Read Each Line

| Line | How to Read It |
| --- | --- |
| **Connected to ... port 443** | Curl connected to the target via the applicable network/proxy path |
| **SSL connection using TLSv1.3** | TLS session negotiated; check certificate validation details if errors appear |
| **> GET / HTTP/1.1** | Method, request target, and request version presented by curl |
| **> Host: example.com** | Authority/host used for HTTP/1.1 |
| **> Accept: */*** | Client accepts media types matching wildcard |
| **< HTTP/1.1 200 OK** | Received response status |
| **< Content-Type: text/html** | Body representation type declared by server |

If the terminal shows only **\*** lines and no **< HTTP/...** line, the request may not have received a complete HTTP response. Read curl's actual error and separate DNS, TCP, TLS, and timeout issues.

### 7.2. Common Pitfalls When Reading -v

- Curl may route through a **proxy**, causing output to show CONNECT/tunnel messages.
- **-v** can print **Authorization**, **Cookie**, **Set-Cookie**, or URLs with sensitive data. Never share raw logs unredacted.
- Some curl builds default to **HTTP/2** when supported unless **--http1.1** is passed; header output formatting differs.
- Body contents do not appear when **-o /dev/null** is set; that is a command flag, not proof the response lacked a body.
- HTTP **404/500** errors do not make curl exit nonzero by default. Distinguish HTTP codes from process exit codes.

## 8. Detailed Tracing: Application Bytes and Timings

### 8.1. ASCII Trace

~~~bash
curl --http1.1 --trace-ascii - https://example.com/ -o /dev/null
~~~

**--trace-ascii -** writes a trace log to stdout, potentially including sent/received payloads and connection details. The **-** designates stdout as the trace target in curl syntax.

To include timestamps:

~~~bash
curl --http1.1 --trace-ascii - --trace-time \
  https://example.com/ -o /dev/null
~~~

To view hex bytes in traces, use **--trace -** instead of **--trace-ascii -**. Do not enable both expecting two separate outputs; they are alternative diagnostic modes.

**Very important note:** curl traces typically record data at **curl's application layer**, not a packet capture proving exact TLS/TCP wire bytes or raw HTTP/2 frames. Over HTTPS, HTTP data in traces may appear decrypted; this aids debugging yet poses a **secret-exposure risk**.

### 8.2. Checking Byte Lengths and Line Endings

HTTP/1.1 uses **CRLF** to delimit header lines. To check whether a body has unexpected bytes or line endings, save the body and inspect it in hex:

~~~bash
curl -sS --http1.1 -o body.bin https://example.com/
hexdump -C body.bin
~~~

On systems with **xxd**, use:

~~~bash
xxd body.bin
~~~

**You cannot prove HTTP/1.1 header bytes from body.bin**, because the command saves only the body output by curl. To inspect CRLF in headers, use appropriate tracing or controlled HTTP/1.1 connections via netcat as in Section 13.

With gzipped or HTTP/2 responses, saved/decoded bytes can differ from wire bytes. Always state clearly **whether you are measuring representation bytes, decoded body bytes, or wire bytes**.

## 9. Reading a Request with a JSON Body

Suppose a test API supports:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: demo-intent-42
Content-Length: 15

{"id":"ord_42"}
~~~

**Content-Length: 15** matches the exact 15 ASCII bytes of **{"id":"ord_42"}** in the example. A real request may carry additional headers added by clients or gateways.

### 9.1. Sending with curl

~~~bash
curl --http1.1 -i \
  -X POST 'https://api.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-intent-42' \
  --data-binary '{"id":"ord_42"}'
~~~

Purpose of each part:

- **-X POST** specifies the method (optional here since **--data-binary** typically causes curl to choose POST).
- **-H** sets required contract headers.
- **--data-binary** sends supplied payload as raw bytes, helpful when preserving exact newlines/bytes.
- **-i** prints response status and headers.

To send from a JSON file, use:

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary @order.json \
  https://api.example.test/v1/orders
~~~

With **--data-binary @order.json**, curl reads the file contents; actual byte count may differ from the example if the file has a trailing newline, multi-byte UTF-8 characters, or whitespace. Never hardcode **Content-Length: 15** with file input without measuring exact size. Curl manages framing automatically.

### 9.2. Why Does -d Differ from --data-binary?

**-d / --data** applies input processing rules; when reading from `@file`, it may strip/alter CR/LF characters before sending. **--data-binary** preserves exact file bytes when precise matching is required.

If you use **-d** without setting **Content-Type**, curl defaults to **application/x-www-form-urlencoded** for the request body. When sending JSON, explicitly pass **Content-Type: application/json** per contract.

Do not confuse:

- **Content-Type:** "how is the body **I am sending** formatted?"
- **Accept:** "which representation type do **I want to receive**?"

Setting **Accept: application/json** does not automatically make the request body JSON.

### 9.3. Content-Type Error Example

Request carrying a JSON body yet declaring a different type:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"id":"ord_42"}
~~~

If the endpoint only accepts **application/json**, the server may return:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
~~~

The same body may succeed once **Content-Type** is fixed and validation passes. **415** usually signals an **unsupported media type or content encoding**, not that the JSON inside is syntactically broken.

## 10. Using CLI Tools to Send Queries and Conditional Headers

### 10.1. URI Encoding for Query Parameters

With spaces or Vietnamese characters, never splice raw spaces into URLs:

~~~bash
curl --http1.1 -G \
  --data-urlencode 'q=áo sơ mi' \
  --data-urlencode 'pageSize=20' \
  'https://api.example.test/v1/products'
~~~

**-G** places data parameters into the query string instead of a request body; **--data-urlencode** encodes parameters appropriately. With **-v**, you will see percent-encoded **%XX** sequences in the request target.

Never assume query values, path segments, form data, and JSON strings can share naive string concatenation. When troubleshooting **400** errors, compare the exact URL sent by the tool against the intended URL.

### 10.2. Conditional Updates Using ETag

Client reads the resource:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{"id":"ord_42","status":"NEW"}
~~~

When updating status, the client passes the received validator:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "order-v7"

{"status":"PAID"}
~~~

Corresponding curl command:

~~~bash
curl --http1.1 -i \
  -X PATCH 'https://api.example.test/v1/orders/ord_42' \
  -H 'Content-Type: application/json' \
  -H 'If-Match: "order-v7"' \
  --data-binary '{"status":"PAID"}'
~~~

If another actor updated the resource first, **If-Match** fails and the server returns **412 Precondition Failed**. Do not mistake 412 for "slow network" or strip `If-Match` and retry: that risks overwriting someone else's update.

**ETag is a server-generated validator**; clients should not predict or increment its value manually.

### 10.3. Conditional GET and Caching

The client may send:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
If-None-Match: "order-v7"

~~~

If the representation has not changed and the condition applies, the server may respond with **304 Not Modified** and no content body. Distinguish:

- **304**: outcome of a cache conditional check.
- **404**: resource not found per endpoint semantics.
- **412**: precondition failed, commonly on updates using `If-Match`.

Never try to parse a JSON body from a **304** response when there is no body.

## 11. Reading Redirects Without Confusing the Final Response

Redirect example:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://api2.example.test/v1/orders/ord_42

~~~

**Location** indicates the redirect destination URL. Codes **301, 302, 303, 307, 308** carry distinct semantics; notably, **307** and **308** require preserving the method when automatically following redirects per HTTP, while **303** typically leads to a GET to fetch another resource.

With curl:

~~~bash
curl -i --http1.1 https://example.com/
~~~

If there is a redirect and following is disabled, you see the 3xx response with **Location**. To follow redirects:

~~~bash
curl -i -L --http1.1 https://example.com/
~~~

**-L / --location** tells curl to follow redirects, so output may show **multiple response header blocks**. When investigating, check both intermediate 3xx statuses and the final status.

**Security:** do not blindly follow redirects to different hosts when requests carry tokens, cookies, or sensitive data. Do not enable unrestricted credential-forwarding flags; check curl/proxy policies, target origins, and redirect validity. For POSTs with side effects, verify redirect semantics and exact client behavior before allowing automatic re-sending.

## 12. Delimiting Body Length: Content-Length, Chunked, and Connection Close

In HTTP/1.1, after the header section, the receiver must know **where the body ends**. Common mechanisms:

| Mechanism | Indicator | What to Understand |
| --- | --- | --- |
| **Content-Length** | Header declaring body byte count | Read exact byte count, never character count |
| **Transfer-Encoding: chunked** | Splits body into individually sized chunks | Strictly HTTP/1.1 mechanism; chunks must be decoded |
| **Connection termination** | Certain responses lacking another delimiter | Body ends when connection closes; ambiguous if connection fails |
| **Bodyless semantics** | HEAD responses, 1xx, 204, 304, and special cases | Do not read a body merely because header metadata exists |

### 12.1. Content-Length Counts Bytes

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 15

{"id":"ord_42"}
~~~

If you edit the body, insert Vietnamese characters, or add a trailing newline while keeping **Content-Length: 15**, the server may misread message boundaries, hang waiting for more bytes, or treat leftover bytes as the start of the next message. With normal HTTP client tools, **let the client calculate `Content-Length`** unless running a controlled lab exercise.

### 12.2. Chunked Transfer Coding

Example of text body **Wikipedia** sent in two chunks:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

4
Wiki
5
pedia
0

~~~

This is a **line-by-line readable layout**; on an HTTP/1.1 wire, chunk size lines and boundaries use CRLF. **4** and **5** are sizes in **hexadecimal**, matching the byte counts in this example; **0** marks the final chunk, followed by trailers if any.

**Chunked** is a transport framing method, **not a business media type**. The application receives the reassembled body **Wikipedia** from the HTTP stack without seeing 4/5/0.

Never send conflicting **Content-Length** and **Transfer-Encoding** headers in the same request. Divergent framing interpretations between proxies and backends pose severe security/reliability risks; let standard HTTP libraries and trusted reverse proxies handle framing.

### 12.3. Content-Encoding Is Not Transfer-Encoding

A response may declare:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 256

[binary gzip-compressed body]
~~~

**Content-Encoding: gzip** describes representation coding. **Content-Length** (when used) measures bytes of the transmitted encoded body, **not** the uncompressed JSON byte length.

With curl:

~~~bash
curl --compressed --http1.1 -i https://example.com/
~~~

**--compressed** typically sends accepted content encodings supported by the curl build and tells curl to **decompress the response**. The displayed body may be decompressed while headers still show what the server sent. When comparing wire size, representation size, and decoded content, know which curl mode is active; never assume decompressed body length matches `Content-Length`.

## 13. Sending Raw HTTP/1.1 Requests with Netcat

To observe HTTP/1.1 line formatting directly, send an exact text request to a **non-TLS lab HTTP server**. Suppose a test server is listening on **127.0.0.1:8080**.

On Linux/macOS with **nc**:

~~~bash
printf 'GET /health HTTP/1.1\r\nHost: 127.0.0.1:8080\r\nConnection: close\r\n\r\n' | nc 127.0.0.1 8080
~~~

This sends:

~~~text
GET /health HTTP/1.1\r\n
Host: 127.0.0.1:8080\r\n
Connection: close\r\n
\r\n
~~~

**Meaning:** following the request line and headers are **two consecutive CRLF pairs**—the CRLF ending the last header and the CRLF of the blank line. Missing the blank line leaves the server waiting for more headers, making the client think the server hung.

Behavior depends on the netcat variant and how it handles stdin EOF; some builds need flags like **-N** or **-q 0** to close the write half after sending. Do not pass those flags blindly since syntax differs across **nc** versions. If the connection stays open after a response, check server behavior and your netcat version rather than assuming the request failed.

**Limitation:** this netcat technique does not handle HTTPS/TLS. Never send real credentials or production data over unencrypted HTTP in a lab.

### 13.1. Sending a Raw POST to a Lab Server

The ASCII body **{"id":"ord_42"}** is 15 bytes. A properly framed request can be crafted as:

~~~bash
printf 'POST /v1/orders HTTP/1.1\r\nHost: 127.0.0.1:8080\r\nContent-Type: application/json\r\nContent-Length: 15\r\nConnection: close\r\n\r\n{"id":"ord_42"}' | nc 127.0.0.1 8080
~~~

This command only illustrates how to assemble the request; the `/v1/orders` endpoint and result depend on the lab app. Even if the server lacks that route, a 404 or 405 response confirms the request reached the HTTP parser.

### 13.2. When Should You Not Use Netcat?

Never use netcat as a substitute for a full HTTP client in real integrations. It does not validate TLS certificates, handle HTTP/2 or HTTP/3, proxies, compression, redirects, authentication, content negotiation, or retries like dedicated HTTP libraries. Use it solely to **learn HTTP/1.1 text syntax** in controlled environments.

## 14. Sending HTTP/1.1 Over TLS with openssl s_client

To type or pipe an HTTP/1.1 request directly into a test TLS connection, **openssl s_client** can be helpful.

Example on Linux/macOS against a public host for observation:

~~~bash
printf 'GET / HTTP/1.1\r\nHost: example.com\r\nConnection: close\r\n\r\n' |
  openssl s_client -connect example.com:443 \
    -servername example.com \
    -alpn http/1.1 \
    -verify_hostname example.com \
    -verify_return_error \
    -quiet
~~~

Explanation:

- **-connect example.com:443:** opens TCP connection to the HTTPS port.
- **-servername example.com:** sends the hostname in TLS SNI.
- **-alpn http/1.1:** requests HTTP/1.1 negotiation so manually typed text matches the protocol.
- **-verify_hostname** and **-verify_return_error:** enable hostname/certificate checks in OpenSSL versions supporting these flags.
- **-quiet:** reduces OpenSSL diagnostic chatter.

The server may return an HTTP/1.1 response or reject/close depending on configuration. `s_client` output and EOF handling vary by version/config; use only in authorized environments. For verifying real service HTTP request–response exchanges, **curl is more convenient and far less error-prone**.

**A successful TLS handshake does not mean the business API succeeded.** It only confirms a protected transport session was established. You can still receive 401, 403, 404, 429, or 500 afterward.

## 15. HTTP/2 and HTTP/3: What Changes When Reading "Raw"?

### 15.1. HTTP/1.1 Is a Line-Based Text Protocol

In HTTP/1.1, request lines and headers use CRLF-delimited text syntax. The netcat exercise lets you inspect that directly in non-TLS environments.

### 15.2. HTTP/2 Uses Binary Frames and Pseudo-Headers

HTTP/2 does not send HTTP/1.1 text request/status lines. Instead, headers are encoded in protocol frames, and method, scheme, authority, path, and status are expressed via **pseudo-header fields** such as:

~~~text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/ord_42
~~~

Responses typically carry the **:status** pseudo-header:

~~~text
:status: 200
content-type: application/json
~~~

These lines are **decoded logical representations for explanation**, not literal HTTP/2 bytes on the wire. HTTP/2 uses binary framing and **HPACK** header compression, multiplexing streams over one connection. Therefore, you cannot simply change **HTTP/1.1** to **HTTP/2** in a netcat text block.

Use curl to observe negotiation:

~~~bash
curl --http2 -v https://example.com/ -o /dev/null
~~~

**--http2** requests HTTP/2 when available; actual use depends on curl build, TLS ALPN, proxies, and server. Inspect logs to confirm **HTTP/2 was actually negotiated**, not merely requested by the flag. Curl renders headers in friendly text rather than dumping binary frames.

### 15.3. HTTP/3 Uses QUIC, Not HTTP/1.1 Text

HTTP/3 uses **QUIC** over UDP with its own framing and header compression, unlike HTTP/1.1 over TCP. Some curl builds support HTTP/3 flags; if yours does not, use an appropriately built tool. Do not read HTTP/3 debug output as though it were a raw TCP stream.

**What stays consistent across versions:** HTTP-layer semantics like methods, statuses, target URIs, and most header meanings. **What changes:** encoding, framing, transport, and certain header rules. When debugging, be clear **whether you are examining contract semantics or byte-level details of a specific protocol version**.

## 16. Separating Network, HTTP, and Business Errors with curl

### 16.1. Curl Exit Codes Differ from HTTP Status Codes

Command:

~~~bash
curl -sS -i https://api.example.test/v1/orders/unknown
~~~

An **HTTP 404** response still causes curl to exit with **exit code 0** if the HTTP exchange succeeded at the transport level. Exit code 0 **does not mean the API returned 2xx**.

To make curl exit nonzero on HTTP error statuses where appropriate, use:

~~~bash
curl -sS --fail-with-body -i \
  https://api.example.test/v1/orders/unknown
~~~

**--fail-with-body** (on supporting curl builds) preserves the error response body while signaling failure on HTTP errors. Unlike **-f / --fail**, it avoids discarding the error body. On older tooling, check **curl --version**.

Common curl exit codes:

| Curl Exit Code | Common Meaning | Where to Investigate |
| --- | --- | --- |
| **0** | Curl completed transfer as it considers successful | Still inspect HTTP status and body |
| **6** | Could not resolve host | DNS, domain name, proxy |
| **7** | Failed to connect to host/port | Target, firewall, network, listening service |
| **22** | HTTP error when fail mode enabled | Read status and error response |
| **28** | Timeout | Identify which phase timed out; never assume POST did not commit |
| **35** | TLS connection setup problem | TLS version, handshake, proxy |
| **60** | Peer certificate verification failed | Trust chain, hostname, expired cert |

This list covers common codes; exact details and behavior vary by curl version and SSL backend.

### 16.2. Reading 401 and 403

Example response:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401}
~~~

**401** indicates missing or invalid authentication credentials; **WWW-Authenticate** describes the auth challenge. **403 Forbidden** indicates the server denies access in the current context. Do not assume authentication succeeded solely because status is 403; server policies may intentionally withhold details.

When debugging, verify whether the token was sent in **Authorization**, stripped by a gateway, or has wrong audience/scope/expiry; never **print raw tokens in reports**.

### 16.3. Reading 406 and 415

| Code | Core Question |
| --- | --- |
| **406 Not Acceptable** | Did the client request a representation via **Accept** that the server cannot supply under negotiation rules? |
| **415 Unsupported Media Type** | Does the server reject the **Content-Type** or **Content-Encoding** of the request body? |

A client sending valid JSON labeled **text/plain** may hit 415. A client accepting only formats the server lacks may hit 406. The concrete contract and server implementation govern final behavior.

### 16.4. Reading 400, 409, 412, and 422

- **400 Bad Request:** syntax error or unmet endpoint request condition.
- **409 Conflict:** conflict with resource/business state, e.g., duplicate order.
- **412 Precondition Failed:** HTTP condition like **If-Match** failed.
- **422 Unprocessable Content:** server understands media type and body syntax yet cannot process instructions due to semantic/contract validation.

Do not assume every API uses the exact same status code mapping; follow the published **error contract** and stable error codes in the body.

### 16.5. Reading 429, 502, 503, and 504

| Status | Interpretation | Typical Appropriate Action |
| --- | --- | --- |
| **429 Too Many Requests** | Rate limit exceeded per policy | Slow down, obey **Retry-After** if provided |
| **502 Bad Gateway** | Gateway/proxy got invalid upstream response | Inspect upstream/gateway; never assume backend did not execute |
| **503 Service Unavailable** | Temporarily unable to handle due to overload/maintenance/etc. | Backoff, bounded retries, consider `Retry-After` |
| **504 Gateway Timeout** | Gateway did not get upstream response in time | For write commands, query outcome before retrying |

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
~~~

**Retry-After: 3** suggests a minimum wait time (seconds) before retrying, not a guarantee that quota is restored after exactly 3 seconds. Clients must coordinate overall rate limits, backoff, and jitter, especially when many instances retry concurrently.

## 17. Timing Request Phases with curl

To measure total time and relative network milestones:

~~~bash
curl -sS -o /dev/null \
  -w 'http=%{http_code}\ndns=%{time_namelookup}\nconnect=%{time_connect}\ntls=%{time_appconnect}\nttfb=%{time_starttransfer}\ntotal=%{time_total}\n' \
  https://example.com/
~~~

Timings are normally reported by curl in **seconds**. Interpretation:

| Field | Measured Milestone | What Must Not Be Inferred |
| --- | --- | --- |
| **time_namelookup** | Elapsed time from start until name resolution completes | That all slowness is DNS if proxy/cache is involved |
| **time_connect** | Elapsed time from start until connection is established | That TLS or response is complete |
| **time_appconnect** | Elapsed time from start until app handshake like TLS completes, if any | That it should be added to `time_connect` for a total |
| **time_starttransfer** | Time to first byte of response as measured by curl | Pure backend time; includes network/proxy |
| **time_total** | Total transfer time measured by curl | A separate measurement for each downstream or DB |

Milestones are measured from **the same start timestamp**, so **never sum them all**. Subtract one from another to approximate intervals where appropriate. Slowness can stem from DNS, TLS, upstream wait, payload size, or network path; collect more measurements and inspect server logs before concluding where the bottleneck sits.

Also capture **upload/download byte counts**, actual HTTP version, and redirect counts when your curl build supports those **-w** variables.

## 18. Debugging Timeouts: Gather Evidence Before Deciding to Retry

Use bounded timeouts:

~~~bash
curl --http1.1 \
  --connect-timeout 2 \
  --max-time 5 \
  -i \
  https://api.example.test/v1/orders/ord_42
~~~

- **--connect-timeout 2:** limits connection setup time as defined by curl.
- **--max-time 5:** caps total operation duration for curl.
- Timeouts may surface with exit code **28**.

For standard **GET** calls, retrying within quota and policy may be fine. For **order-creating POST** or **data-mutating PATCH**, a timeout **does not prove the request was never processed by the server**. The server may have committed before the response dropped.

Illustrative diagram:

~~~mermaid
sequenceDiagram
    participant C as Client (curl/SDK)
    participant A as API
    participant D as Database
    C->>A: POST /orders (Idempotency-Key: K)
    A->>D: Write order
    D-->>A: Commit succeeded
    A--xC: 201 Created lost/delayed
    Note over C: Timeout; outcome unknown
    C->>A: GET /operations/K or retry with same K
    A-->>C: Status of created order
~~~

If the contract supports **Idempotency-Key** and status lookup endpoints, clients must reuse the **same key tied to the same business intent** for deduplication and reconciliation. If the contract lacks those mechanisms, establish a solution before enabling automatic write retries.

Never blindly enable retries on all errors assuming it is safe. A side-effecting request may have succeeded before the client saw 500/502/503/504 or a dropped connection.

## 19. Watch Out When Reading Traffic Through Proxies, Gateways, and Caches

A client request can be altered by intermediaries:

~~~text
Client                  Gateway                     API server
  |  GET + Accept        |                           |
  |--------------------->|  Check auth/quota         |
  |                      |  Add correlation header   |
  |                      |-------------------------->|
  |                      |<--------------------------|
  |<---------------------|  May alter headers/status |
~~~

Questions to ask when debugging:

- Did the request actually reach the origin server, or was it answered immediately by a CDN/gateway/cache?
- Were path, host, scheme, query, or headers modified or stripped?
- Did a proxy/ingress inject **X-Forwarded-For**, **Forwarded**, or request IDs, and does the server know whom to trust?
- Did a cache serve a stale response; what do **Age**, **ETag**, **Cache-Control**, and **Vary** indicate?
- Was there a cross-host redirect or HTTP-to-HTTPS upgrade?
- Was the body decompressed, size-capped, or reframed?
- Which layer originated the 413/429/502/504 error?

Across multiple layers, **a gateway log line "GET /orders 200"** does not prove the API queried the DB. If a cache served the response, the backend may never have been invoked. Conversely, the backend may return 201 while the gateway drops the connection, leaving the client with a different error.

### 19.1. Identifying Intermediary Rewrites

Diagnostics should correlate at least: **timestamp**, **request ID/trace ID**, **method**, **path**, **client-observed status**, **gateway status**, **backend status**, and **body length**. Collect this correlated evidence in compliance with security policies.

Headers like **Via**, **Server**, and **X-Request-Id** can help yet are not always present or reliable as a sole source. Never treat client-supplied headers as proof of authorization.

## 20. Security Practices When Using Command-Line Tools

HTTP logs often contain sensitive data: **Authorization** headers, session cookies, API keys, refresh tokens, personal identifiers, request payloads, payment data, or internal paths.

Practical rules:

1. **Use lab endpoints or authorized test environments.** Do not send real data to public websites just to experiment with curl.
2. **Keep real tokens out of shared examples, shell history, terminal screenshots, and bug reports.** Retrieve credentials via environment-appropriate secret managers.
3. **Treat trace files as sensitive data.** **-v**, **--trace**, and **--trace-ascii** can reveal decrypted headers and bodies; redact/scrub sensitive parts before sharing.
4. **Never use -k / --insecure to "fix" TLS errors** in real integration workflows. That disables certificate verification; fix the CA chain, hostname, clock, or trust store instead.
5. **Avoid logging large/sensitive bodies by default.** Prefer recording status, content type, size, appropriate hashes, request ID, and error codes after ensuring no secrets leak.
6. **Never trust client-asserted headers for access rights.** Correlation IDs assist tracing, never authorization.
7. **Bound test request volume and rate.** A lab exercise must never accidentally generate high load against production services.

Note: when copying a **curl command** from a console or browser, the command often embeds cookies, tokens, and sensitive query parameters. Read and sanitize it before running or sharing.

## 21. Workflow for Diagnosing an API Error with HTTP Evidence

Suppose an integration team reports: **"Order creation failed."** Follow these steps in order.

### Step 1 — Record the Expected Contract

Document method, URL, `Content-Type`, `Accept`, body schema, update preconditions, success statuses, and published error codes. If the request has side effects, verify the **idempotency key and lookup mechanism** before replaying.

### Step 2 — Reproduce in a Test Environment

Example:

~~~bash
curl --http1.1 -i -v \
  -X POST 'https://api.example.test/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: investigation-demo-42' \
  --data-binary '{"id":"ord_42"}'
~~~

This is a template for a **test environment**. Never reuse production keys or payloads against live systems, and never replay a production write without verifying operation safety.

### Step 3 — Read Outside-In

1. **Connectivity:** Did DNS, TCP, and TLS succeed? Is a proxy involved?
2. **Request:** Which method/target/Host did curl send? Are `Content-Type`/`Accept` right? Is the body data right?
3. **Response:** Was an HTTP status received? Did it come from the gateway or backend? What are `Content-Type` and key headers?
4. **Body:** Is the error JSON syntax, schema, business logic, quota, conflict, or upstream failure?
5. **Side effects:** Did the server commit; is there an `operationId` or idempotency key to confirm?
6. **Correlation:** Match `requestId`/`traceId` across client, gateway, and downstream; redact sensitive data.

### Step 4 — Write a Scoped Conclusion

Short technical report template:

~~~text
Operation: POST /v1/orders
Environment: staging
Request method/target: POST /v1/orders
Observed HTTP version: HTTP/1.1
Sent Content-Type: text/plain
Sent Accept: application/json
HTTP status: 415
Error code: unsupported_media_type
Evidence: curl -v showed Content-Type: text/plain;
          endpoint only accepts application/json.
Root cause: client misconfigured request media type.
Fix: send Content-Type: application/json,
     re-validate schema and contract tests.
Commit certainty: server rejected before business processing
                  per staging logs/contract.
~~~

Only assert "server rejected before commit" when backed by **server logs or contract implementation evidence**, never from status 415 alone. If uncertain, record **"side effect unverified"**.

## 22. Practice and Verification Matrix for Raw HTTP Reading

Each test should have observable output and a clear conclusion.

| # | Action / Experiment | What to Verify |
| --- | --- | --- |
| 1 | **curl -i** calling a valid GET | Distinguish status line, headers, blank line, and body |
| 2 | **curl -v --http1.1** | Read **>**, **<**, **\*** markers and inspect TLS info |
| 3 | **curl -I** vs. GET with **-D -** | HEAD differs from GET in method and body |
| 4 | **curl --trace-ascii -** | Trace can expose bodies/headers; not a raw wire packet capture |
| 5 | GET with Vietnamese query via **--data-urlencode** | Request target is properly encoded |
| 6 | POST JSON with matching Content-Type | Endpoint accepts media type |
| 7 | POST JSON with wrong Content-Type | Receive error like 415 if defined by endpoint |
| 8 | Mismatched **Accept** | Observe 406 or contract-published content negotiation behavior |
| 9 | Missing/invalid Authorization | Observe 401/403 and `WWW-Authenticate` when applicable |
| 10 | Request nonexistent resource | Distinguish 404 from connection errors |
| 11 | GET with matching **If-None-Match** | Observe bodyless 304 when supported by server |
| 12 | PATCH with stale **If-Match** | Distinguish 412 from network failure |
| 13 | 307/308 redirect | Observe `Location` and method preservation per policy |
| 14 | Gzip response with **--compressed** | Distinguish `Content-Encoding`, wire bytes, and decompressed body |
| 15 | HTTP/1.1 chunked response | Understand chunk boundaries and reassembled logical body |
| 16 | Hand-crafted GET via **nc** to local lab | Distinguish header CRLFs and blank line |
| 17 | Hand-crafted 15-byte POST via nc to lab | Verify `Content-Length` and body |
| 18 | TLS connection via **openssl s_client** | Separate TLS handshake from HTTP status |
| 19 | **curl --http2 -v** | Observe actual HTTP version; do not confuse pseudo-headers with HTTP/1.1 text |
| 20 | Hit **429** with `Retry-After` | Client slows down instead of hammering retries |
| 21 | POST hits client timeout | Never assume uncommitted; reconcile via operation ID/key |
| 22 | Truncated response body or wrong Content-Type | Do not parse as valid JSON solely because status is 200 |
| 23 | Gateway returns 502/504 | Identify error originator and uncertain backend state |
| 24 | Curl exits 0 yet HTTP 404 | Distinguish exit code from HTTP status |
| 25 | Trace containing dummy token | Practice scrubbing secrets before sharing logs |

Note: not every website supports scenarios like **POST**, **PATCH**, ETag, or gzip. Use a **lab server with a known test contract** and never assume public sites will return identical example statuses.

## 23. Case Study Exercise: Same URL, Three Different Errors

A developer receives three bug reports for **POST /v1/orders**:

**Case A:** curl shows TCP/TLS succeeded, the request was sent, and the server returned **415 Unsupported Media Type**.

**Case B:** curl reports **exit code 28** after 5 seconds with no complete HTTP response; the server-side API might still be processing.

**Case C:** curl receives **HTTP 201 Created** with an **orderId** in the body, yet an inventory system reports sync lag.

Answer:

1. Which case points to a wrong **Content-Type** header requiring inspection of the **> Content-Type** line?
2. Which case **cannot rule out that side effects already occurred**?
3. Which case requires clarifying **how far 201 commits business completion** and downstream sync progress?
4. To inspect request target, method, headers, and TLS, which tool/flags are appropriate?
5. Why might a screenshot of **curl -v** contain data requiring redaction before sharing?
6. If the request travels over HTTP/2, why is **POST /v1/orders HTTP/1.1** not the literal bytes on the wire?

**Reference Check:** (1) A; (2) B, since timeout only means the wait budget expired; (3) C; (4) `curl --http1.1 -v` or tracing as needed; (5) tokens/cookies/bodies/sensitive URLs may appear; (6) HTTP/2 uses binary framing and pseudo-headers, not HTTP/1.1 text start-lines.

## 24. Checklist When Reading an HTTP Message

Before concluding the root cause of an integration error, confirm:

1. **Operation and environment:** right URL, method, host, scheme, port, tenant, and API version?
2. **Actual protocol:** HTTP/1.1, HTTP/2, or HTTP/3; are TLS/proxies involved?
3. **Request target:** are path, query, percent-encoding, and delimiters correct?
4. **Headers:** do `Host`, `Accept`, `Content-Type`, `Authorization`, ETag conditions, correlation, and idempotency match the contract?
5. **Body:** present or absent; are type, byte count, JSON/schema, and encoding valid?
6. **Framing:** are `Content-Length` or `Transfer-Encoding` consistent; was the body truncated or decompressed?
7. **Response status:** did it come from the gateway or application; which `1xx`/`2xx`/`3xx`/`4xx`/`5xx` appeared?
8. **Response headers/body:** `Content-Type`, `Location`, `ETag`, `Retry-After`, error code, and parseability?
9. **Client tooling:** using **curl.exe** on Windows when needed; is curl's exit code confused with HTTP status?
10. **Observability:** is there a request ID/trace ID to correlate logs across components?
11. **Reliability:** on timeout, were write side effects verified or still unknown?
12. **Security:** were traces/headers/bodies scrubbed of secrets before saving/sharing?
13. **Reproducibility:** are the exact command, curl version, environment, timestamp, and changes recorded?

## 25. Key Takeaways

- In **HTTP/1.1**, requests typically have a **request line, headers, blank line, and body**; responses have a **status line, headers, blank line, and body when permitted**. Header lines end with **CRLF**, and body size must be counted in **bytes**.
- **curl -i** shows response headers/body; **curl -v** shows diagnostic request/response and connection details; **--trace-ascii** and **--trace** show deeper detail. **curl -I** typically sends HEAD, which differs from GET.
- **Content-Type** describes the body sent; **Accept** describes representations the client wants to receive. **Content-Length** differs from **Content-Encoding** and **Transfer-Encoding**.
- **HTTP/2 and HTTP/3 do not send HTTP/1.1 text lines on the wire.** Curl can render decoded headers cleanly, yet that is not a raw wire packet capture.
- **HTTPS encrypts data on the network.** Pre-/post-TLS traces can still display cleartext tokens and bodies; protect logs accordingly.
- **HTTP status differs from curl exit code**; **timeouts differ from confirmed business failure**. Especially for writes, verify idempotency and commit state.
- To diagnose accurately, combine **concrete requests, concrete responses, gateway/backend traces, and the business contract** before editing code or retrying.

**References on semantics and framing:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114), [curl Documentation](https://curl.se/docs/). These standards help verify behavior whenever a tool, gateway, or library acts unexpectedly.
