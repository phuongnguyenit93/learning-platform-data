# Reading a Raw HTTP/1.1 Pair and Mapping Every Field to Data

When programming in Java or opening DevTools, we usually only see results already processed by a library: `statusCode() = 200`, a handful of headers, and a JSON string. Yet over an HTTP/1.1 connection, **the client sends a request message and the server returns a response message**, each with a **start-line, header section, blank line, and content (if any)**. Reading the exact boundaries between these parts explains why a `200` response carries JSON, `304` has no body, or a transport error occurs even though the server sent no status.

This capstone practice walks you through **reading a raw HTTP/1.1 pair** and mapping each field back to the right application details: URL, method, request target, `Host`, `Accept`, `Content-Type`, `Content-Length`, `ETag`, `Cache-Control`, `Connection`, and body data. Next, you will verify this using `curl` or a Java Socket program running on localhost, and examine UTF-8, `Transfer-Encoding: chunked`, conditional requests, redirects, and message errors.

**Scope:** We focus on **HTTP/1.1**. HTTP/2 and HTTP/3 preserve most HTTP semantics but use frames, pseudo-headers, and streams instead of transmitting literal start-lines like these examples. Do not treat traces displayed by DevTools for h2/h3 as HTTP/1.1 byte streams.

## 1. Objectives and Deliverables

After completing this exercise, you will be able to:

1. Accurately separate **request-line**, **status-line**, **header fields**, **header terminator**, and **message content** in an HTTP/1.1 pair.
2. Map method/path/query/`Host` back to the URL; avoid confusing query with JSON body or fragment with request target.
3. Explain the value of each field: `Accept`, `Content-Type`, `Content-Length`, `ETag`, `Cache-Control`, `Connection`.
4. **Count bytes** in the body, recognize `CRLF`, and distinguish `Content-Length` from character length.
5. Distinguish framing via `Content-Length`, `chunked`, and closing the connection; know when there is no response content.
6. Diagnose `200`, `201`, `204`, `301/302`, `304`, `404`, `412` statuses and cases where **no HTTP response is received**.
7. Submit a trace decoding table, a sequence diagram, exercise answers, and a verification log from localhost.

**Minimum deliverables:** A table listing **each header line and its meaning**, actual byte counts of request/response content, a request–response diagram, at least one observed trace, and self-grading using the rubric at the end.

## 2. Sample Message Pair: GET a Book

Suppose a Java client calls:

```text
http://127.0.0.1:8087/api/books/42?lang=vi
```

with method `GET` and expecting JSON. An **illustrative** HTTP/1.1 pair:

**Request sent by client:**

```http
GET /api/books/42?lang=vi HTTP/1.1
Host: 127.0.0.1:8087
Accept: application/json
Connection: close

```

**Response sent by server:**

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24
ETag: "book-42-v1"
Cache-Control: private, max-age=60
Connection: close

{"id":42,"title":"HTTP"}
```

**What to look at first:**

- The request has **method** `GET`, **request target** `/api/books/42?lang=vi`, and **protocol version** `HTTP/1.1`.
- `Host` identifies the authority of the requested URL, including the loopback address and port `8087`.
- `Accept` indicates the client prefers a response of media type `application/json`.
- The response has status **`200 OK`**; the JSON lies **after the blank line** separating headers and content.
- `Content-Length: 24` describes the **24 bytes of response content**; it is not the total byte count of the entire HTTP response.
- `ETag` is the validator of the selected representation, and `Cache-Control` provides directives for how caches may store and reuse the response.
- `Connection: close` announces that this connection will not be kept open for reuse after the exchange.

**Presentation note:** The `http` blocks here display line breaks for readability. On the HTTP/1.1 wire, the line terminator for headers/start-line is **two bytes `CRLF`**; the body does not automatically have a trailing newline. In this lesson, sample messages are data for analysis; when running a real server, field order/casing or auto-added fields may differ.

## 3. Identifying Message Boundaries: Start-Line, Header, CRLF, Body

HTTP/1.1 uses the general format:

```text
start-line CRLF
field-name: field-value CRLF
field-name: field-value CRLF
...
CRLF
[message content, if any]
```

For a request, the start-line is the **request-line**; for a response, it is the **status-line**. The empty boundary after the fields ends with **CRLFCRLF**.

### 3.1. Explicitly Writing CRLF Notation

The request from Section 2 showing line terminators with the **`\r\n` notation**:

```text
GET /api/books/42?lang=vi HTTP/1.1\r\n
Host: 127.0.0.1:8087\r\n
Accept: application/json\r\n
Connection: close\r\n
\r\n
```

Response:

```text
HTTP/1.1 200 OK\r\n
Content-Type: application/json; charset=utf-8\r\n
Content-Length: 24\r\n
ETag: "book-42-v1"\r\n
Cache-Control: private, max-age=60\r\n
Connection: close\r\n
\r\n
{"id":42,"title":"HTTP"}
```

Each `\r\n` sequence is drawn with four characters for **human readers** but corresponds to **two bytes `0D 0A`** on the wire. The delimiter `\r\n\r\n` corresponds to four bytes `0D 0A 0D 0A` and is not part of the JSON body.

### 3.2. Boundaries Do Not Depend on Visual Line Breaks in the Body

A body is a **byte sequence** that can contain newline characters, images, gzip data, or arbitrary binary data. A parser must not "read until the next blank line" to terminate the body. With `Content-Length: 24` in the example, after the header terminator it must read **exactly 24 content bytes**.

| Message Part | Counted in `Content-Length` in the Example? |
| --- | --- |
| `HTTP/1.1 200 OK` | **No** |
| `Content-Type` | **No** |
| `ETag` and `Cache-Control` | **No** |
| Blank line `CRLF` ending headers | **No** |
| `{"id":42,"title":"HTTP"}` | **Yes — 24 bytes** |

If the server declares `Content-Length: 24` but sends only 20 bytes before closing the connection, that is an **incomplete response / framing error**. The client must not treat the 20 received bytes as complete JSON without error handling.

## 4. Decoding the Request-Line from URL and Method

```http
GET /api/books/42?lang=vi HTTP/1.1
```

The request-line consists of three parts separated by appropriate spaces:

| Component | Value | Data Source |
| --- | --- | --- |
| **method** | `GET` | Action chosen by the client, not inside the URL |
| **request-target** | `/api/books/42?lang=vi` | Path and query of the target URI in **origin-form** |
| **HTTP-version** | `HTTP/1.1` | Version of message framing on this connection |

For the URL `http://127.0.0.1:8087/api/books/42?lang=vi#details`, the fragment `#details` **is not sent** in the request-target. In origin-form:

- `/api/books/42` is the **path**;
- `lang=vi` is the **query**, not JSON content;
- `http` is not in this request-line;
- `127.0.0.1:8087` appears in `Host`.

HTTP/1.1 also has **absolute-form**, **authority-form** (`CONNECT`), and **asterisk-form** (`OPTIONS *`). These are used in other contexts; **do not conclude that all HTTP/1.1 request-lines contain only path/query**. Section 17 revisits these exceptions.

### 4.1. Why Is There No JSON Request Body?

The specific `GET` request in Section 2 ends immediately after the header blank line. It **carries no request content**. The JSON `{"id":42,"title":"HTTP"}` is **in the response**, not the request.

The `GET` method has semantics of retrieving a representation. Although HTTP framing technically allows content in a request, content on `GET` has no generally defined semantics and can cause compatibility issues; do not send a GET body and expect a server to treat it like `POST`.

## 5. Decoding Each Request Header Field

**Request header section:**

```http
Host: 127.0.0.1:8087
Accept: application/json
Connection: close
```

| Field | Value | Meaning | What It Does Not Mean |
| --- | --- | --- | --- |
| `Host` | `127.0.0.1:8087` | Authority of the target resource; required in HTTP/1.1 requests | Path, JSON body, or a DNS-resolved hostname |
| `Accept` | `application/json` | Client states acceptable/preferred media types for the response | Server is forced to always return JSON regardless of capability |
| `Connection` | `close` | Connection management directive for the **current hop** | An end-to-end header or HTTP status code |

### 5.1. Host Helps Select the Right Virtual Host

Two requests with the same `GET /api/books/42` but different `Host` values can route to different applications. In HTTP/1.1, a client **must send `Host`**, even when the request target is already in absolute-form per the specification rules.

Port `8087` is the port used in the lab. With HTTPS, identifying the certificate/authority also involves TLS, though the **TLS handshake is not an HTTP request**.

### 5.2. Accept Differs from Content-Type

- `Accept` in a **request**: the representation format the client wishes to receive.
- `Content-Type` in a **response**: the media type of the actual response representation provided.
- `Content-Type` in a **request with a body**: the media type of the request content itself.

Do not use `Accept: application/json` to infer that a GET request sent a JSON body. If the server cannot satisfy negotiation, the outcome depends on HTTP semantics and server selection, potentially returning `406 Not Acceptable` if actively rejected.

### 5.3. Connection: close and Subsequent Requests

HTTP/1.1 supports persistent connections by default unless a directive or event prevents reuse. In the lab, `Connection: close` makes the boundary easy to observe: after the response, the server closes the connection. **Closing the connection does not define the 24-byte length** when the response already has `Content-Length: 24`; that length is known from framing.

## 6. Decoding the Response Status-Line

```http
HTTP/1.1 200 OK
```

| Part | Example | Meaning |
| --- | --- | --- |
| HTTP-version | `HTTP/1.1` | Version of the response message |
| Status code | `200` | Request processed successfully per HTTP semantics |
| Reason phrase | `OK` | Descriptive text; **not a key for application logic decisions** |

Statuses fall into five classes:

| Class | Examples | Quick Reading |
| --- | --- | --- |
| **1xx** | `100 Continue` | Interim information; a final response may follow |
| **2xx** | `200 OK`, `201 Created`, `204 No Content` | Success, though not every status has a body |
| **3xx** | `301 Moved Permanently`, `302 Found`, `304 Not Modified` | Redirect or cache validation depending on the specific status |
| **4xx** | `400 Bad Request`, `404 Not Found`, `412 Precondition Failed` | Request/precondition issue in the relevant context |
| **5xx** | `500 Internal Server Error`, `503 Service Unavailable` | Server did not complete the request as expected |

**Do not look only at 200 and ignore headers/body.** Determine whether the response has content, what type of data it is, and what caching policies or validators are present.

## 7. Decoding Each Response Header Field

**Response header section of the example:**

```http
Content-Type: application/json; charset=utf-8
Content-Length: 24
ETag: "book-42-v1"
Cache-Control: private, max-age=60
Connection: close
```

| Field | Value | Effect When Reading the Response | Common Confusion |
| --- | --- | --- | --- |
| `Content-Type` | `application/json; charset=utf-8` | Specifies JSON media type and character encoding for interpretation | Does not determine message boundaries |
| `Content-Length` | `24` | Length of response content in **octets/bytes** | Does not include header bytes; not Unicode character count |
| `ETag` | `"book-42-v1"` | Validator of the selected representation | Not a password; client cannot increment v1 to v2 |
| `Cache-Control` | `private, max-age=60` | Cache policy: private scope and specified max lifetime | Does not prove the response will be cached in every case |
| `Connection` | `close` | Indicates the connection will close after this exchange | Does not alter the semantics of status `200` |

### 7.1. Content-Type Does Not Turn JSON into a "Header"

JSON remains **body bytes**. `Content-Type` helps the client choose the appropriate parser. If a response has `Content-Type: text/html` while the body is JSON, that is an inconsistency to investigate; do not edit the field yourself and pretend the trace was accurate.

### 7.2. ETag and Cache: Adding Metadata Without Changing Body

In the example, `ETag: "book-42-v1"` can be stored alongside the representation. On a later request, the client/cache can send `If-None-Match: "book-42-v1"`; if the revalidation condition matches, the server can return `304 Not Modified` **without resending the JSON**.

`Cache-Control: private, max-age=60` allows appropriate use by a **private cache** and specifies a 60-second freshness lifetime under HTTP caching rules. Actual freshness also depends on metadata like `Date`, `Age`, storage time, and RFC 9111 rules. Do not claim "the cache is guaranteed fresh for 60 seconds from when the user opened the tab" without calculating age.

### 7.3. Other Common Response Fields

| Field | Example | What to Record in the Trace Table |
| --- | --- | --- |
| `Date` | `Sun, 29 Nov 2026 10:00:00 GMT` | Semantically, when the message originated; **not** `Last-Modified` |
| `Last-Modified` | `Sun, 29 Nov 2026 09:30:00 GMT` | Timestamp when the origin believes the representation was last modified |
| `Location` | `/api/books/43` | Created resource or redirect target, depending on status |
| `Vary` | `Accept-Language` | Request fields affecting stored response selection in caches |
| `Content-Encoding` | `gzip` | Representation data is encoded; consider encoded bytes and decoding |
| `Transfer-Encoding` | `chunked` | **HTTP/1.1 framing** when chunked is used, not a media type |
| `Retry-After` | `5` | Wait-time guidance potentially linked to responses such as `503` |
| `Set-Cookie` | [redacted value] | Sensitive metadata; **do not publish actual values** |

Not every response contains every field; **the absence of a field** does not automatically make a message invalid. Record "absent" when analyzing rather than inventing values.

## 8. Reading the JSON Body and Verifying Exact 24 Bytes

Body in the example:

```json
{"id":42,"title":"HTTP"}
```

This is an ASCII string, so **UTF-8 bytes = ASCII characters = 24**.

| Data Fragment | Application Meaning |
| --- | --- |
| `{` and `}` | JSON object structure |
| `"id"` | Property name |
| `42` | Numeric value of `id` |
| `"title"` | Property name |
| `"HTTP"` | String value of `title` |

This content is **representation data provided by the server**, not a property standardized by HTTP itself. HTTP does not know `id` means a database key or `title` means a book name; that is the **application contract**.

### 8.1. UTF-8: Count Bytes, Not Characters

Compare:

```json
{"title":"Cà phê"}
```

This string has **18 Java UTF-16 code units** but **20 UTF-8 bytes**, because `à` and `ê` encode into multiple bytes. If sent as a request body:

```http
POST /api/books HTTP/1.1
Host: 127.0.0.1:8087
Content-Type: application/json; charset=utf-8
Content-Length: 20

{"title":"Cà phê"}
```

**`Content-Length: 20`** accurately matches the bytes of the illustrated JSON (with no trailing newline). If a client sends `Content-Length: 18` while transmitting 20 bytes, it causes a framing error or corrupts the next request on the connection.

In Java, compute it as:

```java
import java.nio.charset.StandardCharsets;

String json = "{\"title\":\"Cà phê\"}";
byte[] utf8 = json.getBytes(StandardCharsets.UTF_8);
System.out.println(json.length());   // 18
System.out.println(utf8.length);      // 20
```

**Note:** With the `HttpClient` API, the library manages framing automatically. Do not manually inject an incorrect `Content-Length` for a request whose body is already encoded by the library. The goal of this exercise is to **understand the byte count**, not to manually write this header in every client.

## 9. Diagram of a Request–Response Pair

```mermaid
sequenceDiagram
    autonumber
    participant C as Client (browser/Java)
    participant S as HTTP/1.1 server
    Note over C,S: TCP connection established to 127.0.0.1:8087
    C->>S: GET /api/books/42?lang=vi HTTP/1.1
    Note right of C: Host, Accept, Connection: close
    S-->>C: HTTP/1.1 200 OK
    Note over S,C: Content-Type JSON; Content-Length 24; ETag
    S-->>C: Body: {"id":42,"title":"HTTP"} (24 bytes)
    Note over C,S: Connection closes after response completes
```

**How to read the diagram:** In the wire format, response status, headers, and body are **parts of the same HTTP response**, even though the diagram splits them into multiple annotated lines for clarity. Do not interpret the two server → client arrows as two independent HTTP responses.

### 9.1. If Using HTTPS over the Internet

An HTTPS request over HTTP/1.1 requires an appropriate TCP and TLS connection before sending encrypted HTTP data; DNS resolution may be needed if using a hostname. **DNS/TCP/TLS are not HTTP requests**. Connections may be reused; do not draw a new handshake for every `GET`.

In the lab using `http://127.0.0.1`, **there is no TLS**, and the URL already contains the loopback IP address. Do not look for TLS certificates or DNS queries in this local trace.

## 10. Practice A — Reading Traces with curl

You can use an authorized test endpoint or the localhost server created in Section 12.

### 10.1. Call GET and Inspect Headers/Body

```bash
curl --http1.1 --include --verbose \
  -H 'Accept: application/json' \
  -H 'Connection: close' \
  'http://127.0.0.1:8087/api/books/42?lang=vi'
```

Some `curl` builds treat `-i` as equivalent to `--include`, and `-v` as equivalent to `--verbose`.

**What to record:**

- Lines starting with `>` in verbose output reflect the **client → server** direction; `<` reflects **server → client**.
- The `>`/`<` markers are **trace tool annotations**, not bytes in the HTTP message.
- Record the request line, `Host`, `Accept`, fields auto-added by curl, status line, response fields, and body.
- If possible, verify the JSON body is 24 bytes.

**Do not call verbose output "raw wire bytes" in an absolute sense.** Curl reformats output for human readability and may include timings, connection events, TLS details, and metadata outside the request/response bytes. To inspect delimiters more clearly, use `--trace-ascii` or a packet capture tool in an authorized environment, keeping in mind that TLS encrypts wire contents.

### 10.2. View Detailed Trace with curl

```bash
curl --http1.1 --trace-ascii - \
  -H 'Accept: application/json' \
  -H 'Connection: close' \
  'http://127.0.0.1:8087/api/books/42?lang=vi'
```

Depending on the version, `--trace-ascii -` writes trace details to stdout. Do not publish traces containing `Authorization`, cookies, or personal information. If using PowerShell, invoke `curl.exe` to avoid hitting the `Invoke-WebRequest` alias.

### 10.3. Reading Each Field from the Trace

| Question | Where to Look |
| --- | --- |
| Which method did the client use? | Request-line |
| Which URL was sent to the server? | Request-target + `Host` (and scheme/connection) |
| What status did the server return? | Status-line |
| What media type is assigned to the data? | Response `Content-Type` |
| How many bytes long is the body? | Response `Content-Length` and received bytes |
| Did the server provide a validator? | `ETag` or `Last-Modified` |
| Are there cache directives? | `Cache-Control`, possibly `Vary` |
| Was the connection reused? | `Connection` and connection info in the trace |

## 11. Practice B — Observing in Browser DevTools

If using a browser:

1. Open **Developer Tools → Network** before navigating.
2. Load `http://127.0.0.1:8087/api/books/42?lang=vi` while the lab server is running.
3. Select **the exact target request**; the browser may automatically issue requests for favicon or other resources.
4. Inspect **General**, **Request Headers**, **Response Headers**, **Response/Preview**, and **Timing**.
5. Record method, URL, status, request fields, response fields, body, and version/protocol **if shown by the tool**.

| DevTools Typically Displays | HTTP/1.1 Equivalent | Notes |
| --- | --- | --- |
| Request URL | Application-level target URI | UI may still display fragment even though fragment is not in the request |
| Request Method | Request-line method | Not a header `Method: GET` |
| Status Code | Response status-line | Reason phrase should not be relied upon for logic |
| Request Headers | Request field section | Tool may mask/group/reorder |
| Response Headers | Response field section | Display order does not necessarily match wire order |
| Response | Decoded body after client processing | Displayed length may differ from encoded bytes |
| Protocol | HTTP/1.1/h2/h3 if shown | Do not infer raw HTTP/1.1 from h2/h3 UI |

If the browser uses cache and sends no new network request, an entry showing "from disk cache" or similar **does not prove the origin just returned 200**. Distinguish stored responses from network responses. The lab server below is intentionally simple so you can observe a real network transfer.

## 12. Standalone Java Lab: Sending and Receiving Exact HTTP/1.1 Bytes

The goal of this lab is to **see CRLF and actual bytes**. Use two Java 11+ programs running on loopback: a Socket server returning the exact sample response, and a Socket client sending the exact request and splitting headers/body. No Spring, Maven, or Internet services are needed.

### 12.1. Server RawHttpServer.java

Create `RawHttpServer.java` in **your own study directory**:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class RawHttpServer {
    private static final int PORT = 8087;
    private static final String BODY =
            "{\"id\":42,\"title\":\"HTTP\"}";

    // Read until CRLF CRLF; illustrates only a bodyless GET request.
    static byte[] readHeaderSection(InputStream input) throws IOException {
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        int[] end = {13, 10, 13, 10};
        int match = 0;
        while (result.size() < 8192) {
            int next = input.read();
            if (next == -1) {
                throw new EOFException("Connection closed inside headers");
            }
            result.write(next);
            if (next == end[match]) {
                match++;
            } else {
                match = (next == 13) ? 1 : 0;
            }
            if (match == 4) {
                return result.toByteArray();
            }
        }
        throw new IOException("Headers exceeded lab limit");
    }

    public static void main(String[] args) throws IOException {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (ServerSocket server = new ServerSocket(PORT, 10, loopback)) {
            System.out.println("Listening on 127.0.0.1:" + PORT);
            while (true) {
                try (Socket peer = server.accept()) {
                    peer.setSoTimeout(5000);
                    byte[] requestHeaders =
                            readHeaderSection(peer.getInputStream());
                    String request = new String(
                            requestHeaders, StandardCharsets.ISO_8859_1);
                    System.out.println("----- REQUEST HEADERS -----");
                    System.out.println(request.replace("\r", "\\r")
                            .replace("\n", "\\n\n"));

                    // Response has a 24-byte ASCII/UTF-8 body.
                    byte[] body = BODY.getBytes(StandardCharsets.UTF_8);
                    String headers =
                            "HTTP/1.1 200 OK\r\n"
                            + "Content-Type: application/json; charset=utf-8\r\n"
                            + "Content-Length: " + body.length + "\r\n"
                            + "ETag: \"book-42-v1\"\r\n"
                            + "Cache-Control: private, max-age=60\r\n"
                            + "Connection: close\r\n"
                            + "\r\n";
                    OutputStream output = peer.getOutputStream();
                    output.write(headers.getBytes(StandardCharsets.US_ASCII));
                    output.write(body);
                    output.flush();
                    System.out.println("Sent response body bytes: "
                            + body.length);
                } catch (IOException ex) {
                    System.err.println("One exchange failed: " + ex);
                }
            }
        }
    }
}
```

**Scope of the code:** This server is built **only to observe a bodyless GET request**; it does not parse method/URI for routing, nor does it support POST, HTTP pipelining, TLS, authentication, concurrent clients, or full framing. **Do not deploy this code outside a lab machine**. It returns the same demo response for any request with a valid header section within the limit, so do not use this server's `200` status as proof that arbitrary paths exist.

### 12.2. Java Socket Client Sending Exact Request Bytes

Create `RawHttpClient.java`:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public class RawHttpClient {
    public static void main(String[] args) throws Exception {
        String request =
                "GET /api/books/42?lang=vi HTTP/1.1\r\n"
                + "Host: 127.0.0.1:8087\r\n"
                + "Accept: application/json\r\n"
                + "Connection: close\r\n"
                + "\r\n";

        try (Socket socket = new Socket("127.0.0.1", 8087)) {
            socket.setSoTimeout(5000);
            OutputStream output = socket.getOutputStream();
            output.write(request.getBytes(StandardCharsets.US_ASCII));
            output.flush();

            // Uses EOF because the demo server actively closes the connection.
            InputStream input = socket.getInputStream();
            byte[] all = input.readAllBytes();  // Java 11+
            String latin1 = new String(
                    all, StandardCharsets.ISO_8859_1);
            int boundary = latin1.indexOf("\r\n\r\n");
            if (boundary < 0) {
                throw new IllegalStateException("No header terminator");
            }

            // ISO-8859-1 maps each byte to exactly 1 char;
            // boundary here is therefore also the byte offset.
            byte[] responseBody = Arrays.copyOfRange(
                    all, boundary + 4, all.length);
            String headers = latin1.substring(0, boundary);

            System.out.println("----- RESPONSE HEADERS -----");
            System.out.println(headers);
            System.out.println("----- RESPONSE CONTENT -----");
            System.out.println("Bytes: " + responseBody.length);
            System.out.println(new String(
                    responseBody, StandardCharsets.UTF_8));
        }
    }
}
```

**Technique used in the demo:** For illustration, the client reads until EOF because the server response specifies `Connection: close`. A proper HTTP parser for **persistent connections** must rely on **HTTP framing**, not wait for EOF on every response. This code does not handle `chunked`, informational responses, malformed messages, or multiple responses over one connection.

### 12.3. Running Two Terminals

**Terminal 1 (server):**

```bash
javac RawHttpServer.java
java RawHttpServer
```

**Terminal 2 (client):**

```bash
javac RawHttpClient.java
java RawHttpClient
```

**Expected** output:

```text
----- RESPONSE HEADERS -----
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24
ETag: "book-42-v1"
Cache-Control: private, max-age=60
Connection: close
----- RESPONSE CONTENT -----
Bytes: 24
{"id":42,"title":"HTTP"}
```

If port `8087` is already in use, change it **consistently** in both programs and in the `curl` command. Stop the server by terminating the process in the lab terminal. **Do not modify other project files** just to run the example.

### 12.4. Matching Each Line with Real Observations

| Data in Code | Where It Appears | Evidence |
| --- | --- | --- |
| `GET /api/books/42?lang=vi HTTP/1.1` | Request-line | Server console |
| `Host: 127.0.0.1:8087` | Request header | Server console |
| `Accept: application/json` | Request header | Server console |
| `Connection: close` | Request and response | Both consoles |
| `HTTP/1.1 200 OK` | Response status-line | Client console |
| `Content-Length: 24` | Response header | Client console |
| `ETag: "book-42-v1"` | Response header | Client console |
| 24-byte JSON | Response body | Client console/byte count |

**If actual results differ:** verify the server is running, the port matches, the body has no trailing newline, the terminal tool does not display CRLF differently, and no other process is listening on the same port.

## 13. Second Example: POST with JSON Request Content

To practice **reading a request body**, examine a hypothetical trace from a real API or separate test:

```http
POST /api/books HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 16

{"title":"HTTP"}
```

| Line / Part | Question | Answer |
| --- | --- | --- |
| `POST` | Who chooses the action? | Client; HTTP method is POST |
| `/api/books` | Where is the query? | Request-target **has no query** |
| `Content-Type: application/json` | What data does it describe? | Request body below the blank line |
| `Accept: application/json` | What data does it describe? | Media type the client wants in the response |
| `Content-Length: 16` | What length is this? | **16 bytes** of `{"title":"HTTP"}` |

The origin may create the resource and return:

```http
HTTP/1.1 201 Created
Location: /api/books/43
Content-Length: 0

```

This is a response indicating **successful resource creation** with a 0-byte body in the example. `Location` gives the URI of the new resource; it is **not a server-initiated request** and not a JSON body.

**Do not send POST to the Java server in Section 12** and use its hardcoded `200` response to claim the server created a book. The lab server is only for observing GET; the POST in this section is a **hypothetical learning trace**.

## 14. Third Example: Transfer-Encoding: chunked

Not every HTTP/1.1 response carries `Content-Length`. With chunked coding, the body on the wire consists of **individually sized chunks**, ending with a 0-sized chunk.

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

**Exact byte-level reading** (`\r\n` represents CRLF):

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
\r\n
5\r\n
Hello\r\n
6\r\n
 World\r\n
0\r\n
\r\n
```

| Chunked Part | Interpretation |
| --- | --- |
| `5` | Chunk size **5 in hexadecimal**, so read the next 5 bytes |
| `Hello` | First chunk content: 5 bytes |
| `6` | Chunk size **6 in hexadecimal**, so read the next 6 bytes |
| ` World` | Second chunk: 6 bytes, including the leading space |
| `0` | Terminating chunk; followed by the trailer section (empty here) |
| Content after decoding transfer coding | `Hello World`, **11 bytes** |

**Important:** Chunk size lines and CRLFs are part of **wire framing**, not characters of the final content after decoding chunked coding. `Transfer-Encoding: chunked` is not the same as `Content-Encoding: gzip`: chunked frames the HTTP/1.1 message, whereas gzip encodes the representation data.

### 14.1. Do Not Send Both Content-Length and Chunked in the Same Message

An HTTP/1.1 sender **must not** send `Content-Length` in a message that has `Transfer-Encoding`. Receiving both is a dangerous/invalid signal that can cause intermediaries to disagree on message boundaries. Clients/proxies/servers must follow RFC 9112 parsing rules and handle anomalies safely; **never arbitrarily pick whichever field you prefer**.

Do not ignore an unsupported `Transfer-Encoding` and assume you can read the body using `Content-Length`. Incorrect framing analysis can cause communication failures or security vulnerabilities.

### 14.2. When Neither Content-Length Nor Chunked Is Present

In some HTTP/1.1 responses, when no other framing is present and the status allows content, **closing the connection** can mark the end of the body. However, close-delimited responses make it hard to distinguish "received the full body" from "connection dropped prematurely."

Therefore, in real-world applications, prefer explicit framing, adhere to status/method rules, and distinguish **completed message** from **timeout**.

## 15. Statuses Without Response Content: HEAD, 204, and 304

### 15.1. HEAD Returns Metadata Without Transferring a Body

```http
HEAD /api/books/42?lang=vi HTTP/1.1
Host: api.example.test

```

The response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 24

```

**There is no JSON body** in the HEAD response, even though `Content-Length: 24` may indicate the length of the content **if the request were GET**. Do not read 24 bytes of JSON from a HEAD response and conclude the server sent too little data.

### 15.2. 204 No Content

```http
HTTP/1.1 204 No Content
ETag: "book-42-v2"

```

A `204` response **has no response content**. Per RFC 9110, a server **must not send `Content-Length` in a `204` response**. ETag, if present and applicable, is **metadata** and does not create a body.

### 15.3. 304 Not Modified

The client sends:

```http
GET /api/books/42?lang=vi HTTP/1.1
Host: api.example.test
If-None-Match: "book-42-v1"

```

If the current selected representation still matches per `If-None-Match` rules, the origin may return:

```http
HTTP/1.1 304 Not Modified
ETag: "book-42-v1"
Cache-Control: private, max-age=60

```

**There is no body in a `304` response**. The client or cache must use an **appropriate stored representation** from a prior response. A `304` response can update cache metadata; it is **not a new 200 response carrying JSON itself**.

**Quick comparison:**

| Scenario | Status | Content Actually Transferred in Response? |
| --- | --- | --- |
| Full GET | `200` | Yes, if response contains a representation |
| HEAD for same resource | `200` | **No** |
| Successful PUT returning no content | `204` | **No** |
| Conditional GET unchanged | `304` | **No** |
| Valid range GET | `206` | Yes, requested byte range when applicable |

## 16. Practical Application: Redirects and HTTP Errors

### 16.1. Redirects Require Checking Both Location and the Follow-Up Request

```http
GET /old-books HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 302 Found
Location: /api/books/42?lang=vi
Content-Length: 0

```

`302` signals a redirect; `Location` is the target URI reference. If the client decides to follow the redirect for a GET request, it sends **a new request**:

```http
GET /api/books/42?lang=vi HTTP/1.1
Host: api.example.test

```

The server may then return `200` with JSON. **The 302 response and the 200 response belong to two different requests**, not one response containing two concatenated status lines.

### 16.2. 404 Can Still Carry a Body

```http
HTTP/1.1 404 Not Found
Content-Type: application/json
Content-Length: 21

{"error":"not_found"}
```

`404` does not mean the body is always empty. The sample error body is **21 ASCII bytes**; the parser must read status and body separately to recognize it as **error-describing JSON**, not a successful resource.

### 16.3. Receiving No HTTP Response vs. Receiving an Error Status

| Observation | Actual HTTP Status-Line Present? | Classification |
| --- | --- | --- |
| `HTTP/1.1 404 Not Found` | **Yes** | 4xx HTTP response |
| `HTTP/1.1 503 Service Unavailable` | **Yes** | 5xx HTTP response |
| Local server not running, connection refused | **No** | Connection error |
| Unresolvable address | **No** | DNS/lookup error |
| TLS handshake failure | **Not necessarily** | Security/connection setup error |
| Response declares `Content-Length: 24` but closes after 10 bytes | Status may be received, but content is **incomplete** | Framing/connection drop error |

**Do not invent `500` or `503`** when no actual status exists in the trace. How timeouts/retries are handled also depends on the method and whether the server may have processed the request before the connection dropped.

## 17. Special Request-Target Forms and HTTP/2–HTTP/3

To avoid overgeneralizing the `GET /...` example, distinguish the several request-line forms:

| HTTP/1.1 Form | Sample Request-Line | Purpose |
| --- | --- | --- |
| **origin-form** | `GET /api/books/42?lang=vi HTTP/1.1` | Most requests to an origin |
| **absolute-form** | `GET http://api.example.test/api/books/42 HTTP/1.1` | Requests to an HTTP forward proxy |
| **authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Request to open a tunnel through a proxy |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | OPTIONS targeting the server as a whole |

A URL has scheme, authority, path, query, and sometimes fragment; **fragments are not sent in the request target**. With a proxy, **absolute-form can include scheme and authority**, so do not say "scheme never appears in an HTTP/1.1 request-line."

### 17.1. HTTP/2 and HTTP/3: Same Semantics, Different Wire Format

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method and target | Request-line + `Host` | `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Header fields | Text lines + CRLF | HEADERS frames, HPACK | HEADERS frames, QPACK |
| Response status | `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| Content framing | `Content-Length`/chunked/connection per rules | DATA frames on stream | DATA frames on QUIC stream |
| Transport | TCP | TCP | QUIC |
| Semantics of GET/200/304/ETag | RFC 9110 | **Preserved** | **Preserved** |

A logical HTTP/2 or HTTP/3 request:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /api/books/42?lang=vi
accept: application/json
```

is not a raw HTTP/1.1 request-line. HTTP/2/3 **do not use `Transfer-Encoding: chunked` to frame content**. If a Java application displays `HttpClient.Version.HTTP_2`, do not take text fields from the library and assume they are literal CRLF bytes on the connection.

## 18. Worksheet Table: Decoding an Unlabeled Trace

Consider this raw HTTP/1.1 pair (**no trailing newline added to the body**):

```http
GET /catalog/9?currency=VND HTTP/1.1
Host: shop.example.test
Accept: application/json
If-None-Match: "cat-9-v2"

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "cat-9-v3"
Content-Length: 16

{"title":"Java"}
```

Fill in your answers before checking the solution:

| Question | Record Your Result |
| --- | --- |
| Method and request target? | … |
| Authority/Host? | … |
| Full URL (assuming plaintext HTTP to origin, default port)? | … |
| What data type does the client want? | … |
| What validator did the client send? | … |
| Status and why might it be 200 instead of 304? | … |
| What media type did the server choose? | … |
| What is the new ETag? | … |
| Does Content-Length match body bytes? | … |
| Does the request have a body? | … |

**Model answers:**

| Question | Answer |
| --- | --- |
| Method / target | `GET`, `/catalog/9?currency=VND` |
| Authority | `shop.example.test` |
| Inferred URL under given assumptions | `http://shop.example.test/catalog/9?currency=VND` |
| Accept | Client wants `application/json` |
| Conditional header | `If-None-Match: "cat-9-v2"` |
| Why 200 | Current ETag in the example is `"cat-9-v3"`, differing from the old tag; request can return new content |
| Content-Type | `application/json` |
| New ETag | `"cat-9-v3"` issued by the origin |
| Body byte length | `{"title":"Java"}` is **16 ASCII bytes**, matching `Content-Length: 16` |
| GET request body | **None** in the example |

**Do not over-infer:** From the request-line and `Host` alone, without assuming scheme/transport, you **cannot always conclude** whether it is HTTPS or HTTP. This exercise explicitly assumed plaintext HTTP.

## 19. Common Mistakes When Reading Raw HTTP/1.1

| Misconception | Issue | How to Fix |
| --- | --- | --- |
| "HTTP request has JSON because response has JSON" | Confusing request content with response content | Draw and read both directions independently |
| "Content-Length = character count" | UTF-8 has multibyte characters | Count bytes in the actual encoding |
| "CRLF after headers belongs to the body" | Wrong framing boundary | Exclude `CRLFCRLF` from body byte count |
| "Read body until a blank line" | Body can be binary or contain newlines | Use framing, not visual formatting |
| "Transfer-Encoding: chunked can appear with Content-Length" | Violates sender requirement; risks parser discrepancy | Follow RFC 9112; handle anomalies safely |
| "Accept is the request body type" | Accept is response preference | Distinguish from request `Content-Type` |
| "HTTP/1.1 has Host inside path" | Host is a field/authority | Parse request-target and `Host` separately |
| "ETag is a version I can increment myself" | Opaque validator | Use the actual value from the origin |
| "Private, max-age=60 means CDNs definitely cache it" | Private cache and freshness have rules | Check caching semantics |
| "304 contains fresh JSON" | 304 has no content | Use matching stored response |
| "HEAD has Content-Length so it must have a body" | HEAD has no response content | Read according to method/status |
| "204 with Content-Length: 0 is always valid" | RFC 9110 forbids CL in 204 | Do not send `Content-Length` in 204 |
| "404 never has a body" | 4xx responses can describe errors | Check `Content-Type`/framing |
| "302 and 200 are one response" | Redirect creates a new request if client follows | Draw two pairs |
| "Connection refused is 503" | No HTTP response received | Distinguish transport from status |
| "H2 DevTools has raw HTTP/1.1 request-line" | HTTP/2 uses frames and pseudo-headers | Check protocol before concluding |

## 20. Self-Practice Exercises

### Exercise 1 — Identify the Four Parts of a Response

**Prompt:** For the `200` response in Section 2, identify the status-line, header section, header terminator, and body. State how many bytes long the body is.

### Exercise 2 — Match a URL to a Request-Line

**Prompt:** The URL is `http://api.example.test:8080/books/9?lang=vi#summary`. The method is GET. Write the HTTP/1.1 origin-form request-line and `Host`. Indicate which part is not sent.

### Exercise 3 — Distinguish Accept and Content-Type

**Prompt:** A `POST` carries a JSON request body while wanting an XML response. Which fields does the request need to express these two distinct intents?

### Exercise 4 — UTF-8 Body

**Prompt:** The request body is `{"title":"Cà phê"}` encoded in UTF-8, with no newline. Should `Content-Length` be 18 or 20?

### Exercise 5 — Detecting Broken Framing

**Prompt:** A response has `Content-Length: 24` but the client receives only 14 body bytes before the connection closes. Can the request be considered completely successful?

### Exercise 6 — Chunked

**Prompt:** A chunk has size `A` (hex). How many bytes does it carry? If followed by chunk `0`, what does that mean?

### Exercise 7 — Content-Length and Transfer-Encoding

**Prompt:** A sender transmits both `Transfer-Encoding: chunked` and `Content-Length: 42` in the same HTTP/1.1 message. Does that comply with sender requirements?

### Exercise 8 — HEAD

**Prompt:** The response to `HEAD /api/books/42` has `Content-Length: 24`. Does the client read 24 bytes of JSON body?

### Exercise 9 — 304

**Prompt:** The client holds the JSON from a `200` response along with `ETag: "book-42-v1"` and sends a conditional GET. The origin returns `304`. How many bytes is the new body? What does the client use to display the content?

### Exercise 10 — Redirect

**Prompt:** The server returns `302 Found` with `Location: /api/books/42`. If the client follows the redirect with GET, what is the minimum number of request–response pairs to obtain the final content?

### Exercise 11 — Connection Error vs. HTTP Error

**Prompt:** A Java client hits `ConnectException` before receiving any status. Can you record "HTTP/1.1 503" in the trace?

### Exercise 12 — 201 Created

**Prompt:** A `201 Created` response carries `Location: /api/books/43` and `Content-Length: 0`. Explain the status, Location, and body length.

### Exercise 13 — H2/H3

**Prompt:** DevTools reports protocol `h2`. Can you conclude the wire format contains literal `HTTP/1.1 200 OK\r\n`? Why or why not?

### Exercise 14 — Cache

**Prompt:** Does `Cache-Control: private, max-age=60` mean every shared CDN cache is allowed to keep the response for 60 seconds?

### Exercise 15 — Self-Captured Trace

**Prompt:** Run Section 12 or `curl` from Section 10. Copy the request-line, all observed fields, status-line, response fields, and body byte count into a table. Mark the `CRLFCRLF` separator position.

### Exercise 16 — Identifying Selected Representation

**Prompt:** Two responses share the same URI, but one has `Content-Type: application/json` and the other has `Content-Type: text/html`. Can the JSON body be served by default for an `Accept: text/html` request? What role does `Vary` play?

## 21. Answers and Explanations

**Exercise 1.** Status-line is `HTTP/1.1 200 OK`. Headers are `Content-Type`, `Content-Length`, `ETag`, `Cache-Control`, `Connection`. The blank `CRLF` line after the headers ends the header section. Body `{"id":42,"title":"HTTP"}` is **24 bytes**, excluding headers.

**Exercise 2.**

```http
GET /books/9?lang=vi HTTP/1.1
Host: api.example.test:8080

```

Fragment `#summary` **is not sent**. Scheme `http` selects the access mechanism and is not written into the origin-form request-line in this example.

**Exercise 3.** The request can send `Content-Type: application/json` to describe the JSON request content and `Accept: application/xml` to propose an XML response. The server must also support the requested representation type.

**Exercise 4.** **`Content-Length: 20`**, because UTF-8 uses multiple bytes for `à` and `ê`. Do not use `String.length() = 18` for framing.

**Exercise 5.** **No.** If `Content-Length: 24` but 10 bytes are missing, the body is incomplete; treat it as a transport/framing error rather than silently parsing 14 bytes as a complete successful response.

**Exercise 6.** `A` in chunked encoding is hexadecimal **10**, so the chunk carries 10 bytes. Chunk size `0` marks the final chunk, followed by the trailer section and terminating CRLF per structure rules.

**Exercise 7.** **Non-compliant.** An HTTP/1.1 sender **MUST NOT** send `Content-Length` in a message containing `Transfer-Encoding`; the receiver must follow RFC 9112 rules rather than picking a framing method arbitrarily.

**Exercise 8.** **No.** A `HEAD` response has no content; `Content-Length` may indicate the expected content length of the corresponding `GET` response.

**Exercise 9.** The `304` response has a **0-byte response body**. The client/cache uses an **appropriate stored representation** from the earlier response and updates metadata according to the rules if applicable.

**Exercise 10.** **Two pairs** if the client follows the redirect: `GET /old → 302` and `GET /api/books/42 → final response`. `Location` does not automatically issue an HTTP request by itself.

**Exercise 11.** **No.** `ConnectException` is a connection error occurring before any HTTP status exists. Do not fabricate `503` if the origin never returned that response.

**Exercise 12.** `201 Created` reports successful resource creation; `Location` gives the URI of the created resource; `Content-Length: 0` means a 0-byte body in the example, not JSON `null`.

**Exercise 13.** **No.** HTTP/2 uses `:status: 200` and HEADERS/DATA frames; DevTools may display readable text rather than a literal HTTP/1.1 status-line.

**Exercise 14.** **No.** `private` restricts storage to private caches per the rules; `max-age` is a specified lifetime, while actual freshness depends on metadata and caching rules. Do not assume a shared CDN can cache all such responses.

**Exercise 15.** Results depend on the actual trace. For the sample lab: `GET /api/books/42?lang=vi HTTP/1.1`, `Host: 127.0.0.1:8087`, `Accept`, `Connection`, response `HTTP/1.1 200 OK`, `Content-Type`, `Content-Length: 24`, `ETag`, `Cache-Control`, and 24-byte body. `CRLFCRLF` separates headers from body.

**Exercise 16.** **Not by default.** A cache must select the right stored response based on the request target and negotiation info, where `Vary` indicates which request fields govern response selection. Two selected representations may have different data and validators.

## 22. Practice Grading Rubric (100 Points)

| Criterion | Points | Evidence Required |
| --- | ---: | --- |
| Correctly read request-line and URL | 15 | Method, target, `Host`, query, and fragment |
| Correctly read status-line | 10 | HTTP version, status code, reason phrase |
| Interpret request/response fields | 20 | At least `Accept`, `Content-Type`, `Content-Length`, `ETag`, `Cache-Control` |
| Framing and byte length | 20 | CRLFCRLF, body bytes, Unicode/chunked |
| Distinguish special responses | 10 | `HEAD`, `204`, `304`, `302`, `404` |
| Real trace + diagram | 15 | Curl/Java/DevTools and a sequence diagram |
| Security, limits, and error handling | 10 | No secrets exposed, no fabricated statuses, distinguishes EOF/timeout |
| **Total** | **100** | Self-check against answers and raw evidence |

**Passing bar:** Not only a high score, but **never confusing header/body boundaries** and never claiming `304`/`204` carry a JSON body. These are two foundational errors that distort reading any HTTP trace.

## 23. Pre-Submission Checklist

- [ ] Includes a real HTTP/1.1 request–response pair or clearly recorded lab trace.
- [ ] Identified request-line and status-line without confusing them with header fields.
- [ ] Mapped URL/path/query/`Host` to their corresponding fields.
- [ ] Distinguished `Accept` from `Content-Type`, and query from body.
- [ ] Identified **CRLFCRLF** terminating the header section.
- [ ] Computed `Content-Length` in **bytes**, not Unicode characters.
- [ ] Clearly recorded presence/absence of response content and actual length.
- [ ] Explained `ETag`, `Cache-Control`, and `Connection` when present.
- [ ] Distinguished `chunked` from `Content-Length` and `Content-Encoding`.
- [ ] Recognized that `HEAD`, `204`, and `304` have no response content.
- [ ] Redirect includes follow-up request if client actually follows `Location`.
- [ ] Connection/timeout errors are not assigned a non-existent HTTP status.
- [ ] Includes at least one diagram showing request/response direction and metadata/body.
- [ ] Marked unobserved fields instead of fabricating data.
- [ ] Did not include `Authorization`, cookies, or real tokens in the submission.

## Key Takeaways

- **HTTP/1.1 request-line** describes method, request target, and version; **status-line** describes version, status code, and reason phrase.
- **Header fields precede a blank line `CRLFCRLF`**. Response content follows it, if permitted by method/status/framing.
- **`Content-Length` is the number of content bytes**, excluding start-line, headers, and CRLFCRLF; UTF-8 Unicode can use multiple bytes per character.
- `Host` is authority, `Accept` is response media type preference, `Content-Type` describes content, `ETag` is validator, `Cache-Control` governs caching, and `Connection` is hop-specific.
- **`Transfer-Encoding: chunked`** is an HTTP/1.1 framing mechanism with hexadecimal chunk sizes and a 0-sized final chunk. Do not mix it with `Content-Length` in a sent message.
- **`HEAD`, `204`, and `304` carry no response content**, even though they may carry related metadata.
- **`404` can have an error body; `302` carries Location without automatically issuing a second request; a timeout is not an HTTP status.**
- HTTP/2 and HTTP/3 preserve semantics while using **HEADERS/DATA frames and pseudo-headers**, rather than literal raw HTTP/1.1 text.
- Diagrams and decoding tables are only trustworthy when they **match actual bytes/traces** and separate observations from assumptions.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, target resources, status codes, fields, representations, conditional requests, and content negotiation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, status-line, CRLF, framing, Content-Length, Transfer-Encoding, and persistent connections.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, ETag revalidation, freshness, Vary, and stored responses.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-header fields, HEADERS/DATA frames, streams, and HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP over QUIC and QPACK.
- [Java SE 11 — Socket API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/Socket.html): TCP Socket for raw HTTP experiments.
- [Java SE 11 — ServerSocket API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/ServerSocket.html): listening on loopback to observe exchanges.
- [Java SE 11 — StandardCharsets API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): decoding and counting UTF-8/ASCII/ISO-8859-1 bytes.
