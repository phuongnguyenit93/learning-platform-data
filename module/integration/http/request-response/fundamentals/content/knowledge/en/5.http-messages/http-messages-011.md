# Reading a Raw Request–Response Pair and Identifying Every Component

An API client reporting "endpoint call succeeded" often shows only a status code or a parsed object. Yet to understand **why the server handled a request the way it did**, you need to read HTTP message pairs close to their wire representation: method, target URL, protocol version, HTTP fields, delimiter lines, body, and termination rules.

This lesson uses a **`POST /orders` → `201 Created`** transaction as a running example. We will read each line of the request and response, connect components across both communication directions, verify body length in bytes, and then practice analyzing caching, redirects, content negotiation, and transport errors. Examples use **HTTP/1.1** syntax, followed by a comparison with how HTTP/2 and HTTP/3 represent them.

**After this lesson, you will be able to:**

1. Tell requests from responses just by looking at the start-line of a message.
2. Pinpoint the **start-line**, **header section**, **empty separator line**, **message body**, and **message end boundary**.
3. Combine method, request target, `Host`, status, and fields to understand transaction semantics accurately.
4. Verify `Content-Length` in **bytes** and recognize contentless cases and alternative framing mechanisms.
5. Apply the same method to analyze `304`, redirects, content negotiation, and transport errors.

## 1. Conventions for Reading "Raw" Messages in This Lesson

An HTTP/1.1 message generally follows this structure:

```text
START-LINE\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
[MESSAGE-BODY if present]
```

This is **presentation notation**, not a literal message sent with square brackets. `\r\n` represents the two bytes **CR** (`0D` hex) and **LF** (`0A` hex). They terminate the start-line and each field line. A standalone `CRLF` after the fields forms the **empty line** terminating the header section.

In the `http` code blocks below, lines are rendered with line breaks for readability. **When actually transmitting HTTP/1.1, syntactic line separators are CRLF**, and body content consists solely of the described bytes—never count trailing newlines inserted by Markdown rendering after JSON.

| Component | Position | How to Identify |
| --- | --- | --- |
| **Request line** | First line of request | `METHOD request-target HTTP/1.1` |
| **Status line** | First line of response | `HTTP/1.1 status-code reason-phrase` |
| **HTTP fields** | Between start-line and empty line | `Name: value` lines |
| **Header terminator** | After the final field | A line containing only `CRLF` |
| **Body** | After the empty line, if present | Byte sequence determined by framing |
| **Message boundary** | After the last body byte, or right after headers if no body exists | Cannot be deduced solely from socket read boundaries or line count |

> **Do not confuse the two directions:** A request sent by the client and a response sent by the server are **two separate HTTP messages**. Placing them in adjacent blocks does not mean the response byte stream is appended right after the request on the same connection direction.

## 2. Primary Message Pair: Creating an Order

Suppose a client submits a request to create an order with item code `B7` and quantity `2`. The host and path names below are strictly for learning and do not imply a real server exists there.

### 2.1. Client → Server: Request

```http
POST /orders?source=mobile HTTP/1.1
Host: api.example.test
User-Agent: LearningClient/1.0
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"B7","qty":2}
```

### 2.2. Server → Client: Response

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19
Cache-Control: no-store
ETag: "order-42-v1"

{"id":42,"ok":true}
```

In this example, neither the client nor the response sends trailers. Both messages use `Content-Length` to delimit their bodies. The server selects status `201` to report that a new resource was created; `Location` supplies a URI reference to that resource.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /orders?source=mobile + fields + 20-byte JSON
    Note over S: Read request line, Host, fields, body
    Note over S: Process order creation and assign ID 42
    S-->>C: 201 Created + Location + 19-byte JSON
    Note over C: Check status, metadata, and parse JSON
```

### 2.3. Bidirectional Pairing Table for the Transaction

| Question | How Does the Request Answer? | How Does the Response Answer? |
| --- | --- | --- |
| Who initiates? | Client | Server replying to the received request |
| What action / what outcome? | `POST` asks to process content to create an order | `201 Created` reports the resource was created |
| Targeting where? | `/orders?source=mobile` and `Host: api.example.test` | `Location: /orders/42` for the new resource |
| Desired format / actual returned format? | `Accept: application/json` | `Content-Type: application/json` |
| What content travels across? | Input JSON `{"sku":"B7","qty":2}` | Result JSON `{"id":42,"ok":true}` |
| How is body length delimited? | `Content-Length: 20` | `Content-Length: 19` |
| Any other metadata? | `User-Agent` identifies sending software | `Cache-Control`, `ETag` guide subsequent handling |

**Key meaning:** The request body and response body **are not the same object**. The request body is input for `POST` processing; the response body is data chosen by the server to describe the outcome. The server can return `201` without echoing back all of the input JSON.

## 3. Step 1 — Identify the Start-Line and Control Data

### 3.1. Request Line

```text
POST /orders?source=mobile HTTP/1.1
│    │                     │
│    │                     └── HTTP version
│    └── request target
└── method
```

Interpretation:

- **`POST`:** method stating the client wants the target resource to process the accompanying data per its semantics. This is not `GET`; changing the method alone can alter server behavior.
- **`/orders?source=mobile`:** request target in **origin-form**. Path is `/orders`, query is `source=mobile`. The query belongs to the **target URI**, not an HTTP field and not the JSON body.
- **`HTTP/1.1`:** protocol version declared in the request line. In HTTP/2 and HTTP/3, equivalent fields do not appear as this text line.
- Components in the request line are separated by single spaces (`SP`) per HTTP/1.1 syntax, and the line ends with `CRLF`.

An origin-form request line does not explicitly write out the full scheme and authority. In our example, `Host: api.example.test` identifies the request's host; the scheme (`http` vs. `https`) depends on connection context and target URI derivation rules. **Never assume it is definitely HTTPS just from seeing a hostname.**

### 3.2. Status Line

```text
HTTP/1.1 201 Created
│        │   │
│        │   └── reason phrase
│        └── status code
└── HTTP version
```

- **`HTTP/1.1`** is the version appearing in the status line.
- **`201`** is the three-digit status code. Here, it indicates resource creation succeeded.
- **`Created`** is a human-readable reason phrase. It **does not govern semantics**; a client must inspect the number `201`, never parsing the word `Created` to conclude success.

**Distinction:** A request line **has a method and request target**, never a status code. A status line **has a status code**, never the request's method or URI. If logs display a URL right next to a status, that is **extra info added by the tool**, not HTTP/1.1 status-line syntax.

## 4. Step 2 — Read Each HTTP Field Without Conflating Roles

### 4.1. Request Fields

| Field Line | Field Name | Value | Meaning When Read |
| --- | --- | --- | --- |
| `Host: api.example.test` | `Host` | `api.example.test` | Target authority in HTTP/1.1 request; must be valid and consistent |
| `User-Agent: LearningClient/1.0` | `User-Agent` | `LearningClient/1.0` | Information about the software making the request |
| `Accept: application/json` | `Accept` | `application/json` | Client prefers/accepts a JSON response |
| `Content-Type: application/json` | `Content-Type` | `application/json` | Request content is described as JSON |
| `Content-Length: 20` | `Content-Length` | `20` | Request body is 20 bytes long when used for framing |

Notice both fields contain `application/json` yet serve opposite purposes:

- `Accept` talks about the **representation type the client can receive in the response** (*content negotiation*).
- `Content-Type` talks about the **media type of the content/representation data attached to this message**. In the current request, it describes the outgoing JSON.

`Content-Type` is only metadata. The server must still validate that the body is actually valid JSON and meets business rules.

### 4.2. Response Fields

| Field Line | Field Name | Value | Meaning When Read |
| --- | --- | --- | --- |
| `Location: /orders/42` | `Location` | `/orders/42` | URI reference of the newly created resource in `201` context |
| `Content-Type: application/json` | `Content-Type` | `application/json` | Response content is described as JSON |
| `Content-Length: 19` | `Content-Length` | `19` | Response body is delimited as 19 bytes |
| `Cache-Control: no-store` | `Cache-Control` | `no-store` | Caching directive not to store within specified scope |
| `ETag: "order-42-v1"` | `ETag` | `"order-42-v1"` | Validator associated with the selected representation |

**`Location` is not a new request line.** It provides a URI reference telling the client where the newly created resource lives; with `3xx` redirects, the same field carries the navigation destination per status semantics.

**`ETag` is neither a body nor a status.** Clients can use validators in future conditional requests, though they must not assume an ETag compares across different variants or URIs.

### 4.3. Syntax Rules When Reading Fields

An HTTP/1.1 field line takes the form:

```text
Field-Name: field value\r\n
```

- Field names are valid tokens and **case-insensitive**: `Content-Type` and `content-type` are the same name.
- No whitespace between name and `:`. `Content-Type : application/json` is invalid HTTP/1.1 request syntax.
- Optional whitespace (`OWS`) around values follows syntactic rules; **value semantics** depend on each field.
- Never blindly join repeated field names with commas: fields like `Set-Cookie` follow special rules.
- Never arbitrarily alter letter casing **inside values**; for example, the opaque part of an `ETag` has strict comparison rules.

## 5. Step 3 — Find the Empty Line and Start of the Body

At the byte level, the start of the request can be depicted as:

```text
POST /orders?source=mobile HTTP/1.1\r\n
Host: api.example.test\r\n
User-Agent: LearningClient/1.0\r\n
Accept: application/json\r\n
Content-Type: application/json\r\n
Content-Length: 20\r\n
\r\n
{"sku":"B7","qty":2}
```

Read in order:

1. `CRLF` after `HTTP/1.1` ends the **request line**.
2. Each subsequent `CRLF` ends **one field line**.
3. The **standalone** `CRLF` after the final field ends the **header section**.
4. The first byte after the empty line is the **start of the body**, if any.
5. **The body ends per framing rules**—here by reading **20 bytes** exactly, never by scanning for another empty line.

Corresponding response:

```text
HTTP/1.1 201 Created\r\n
Location: /orders/42\r\n
Content-Type: application/json\r\n
Content-Length: 19\r\n
Cache-Control: no-store\r\n
ETag: "order-42-v1"\r\n
\r\n
{"id":42,"ok":true}
```

After the empty line, the response body is **19 bytes**. If the HTTP/1.1 connection stays open, any bytes arriving after those 19 bytes **do not belong to this response's body**.

> **Raw HTTP tip:** The sequence `\r\n\r\n` after the final field line usually represents "end of fields + empty line." It locates the **header/body boundary**, not a general rule for finding the end of every body. Bodies can contain CRLFs, colons, or even lines looking like headers.

## 6. Step 4 — Verify Body Length in Bytes

In our main example, both request and response use ASCII JSON, so we can verify by counting segments:

**Request body:** `{"sku":"B7","qty":2}`

| Segment | ASCII Bytes |
| --- | ---: |
| `{` | 1 |
| `"sku":"B7"` | 10 |
| `,` | 1 |
| `"qty":2` | 7 |
| `}` | 1 |
| **Total** | **20** |

**Response body:** `{"id":42,"ok":true}`

| Segment | ASCII Bytes |
| --- | ---: |
| `{` | 1 |
| `"id":42` | 7 |
| `,` | 1 |
| `"ok":true` | 9 |
| `}` | 1 |
| **Total** | **19** |

In the second table, the total byte count is **1 + 7 + 1 + 9 + 1 = 19**, matching the response's `Content-Length: 19`. Always verify byte length programmatically rather than estimating by eye.

To avoid mistakes in code, here is a Java example:

```java
import java.nio.charset.StandardCharsets;

public class BodyLengthDemo {
    public static void main(String[] args) {
        String requestBody = "{\"sku\":\"B7\",\"qty\":2}";
        String responseBody = "{\"id\":42,\"ok\":true}";

        System.out.println(requestBody.getBytes(StandardCharsets.UTF_8).length);  // 20
        System.out.println(responseBody.getBytes(StandardCharsets.UTF_8).length); // 19
    }
}
```

**Never blindly use `String.length()` to set `Content-Length`.** Java string length counts UTF-16 code units, whereas HTTP requires **transmitted bytes**. For example, `Xin chào` has 8 visible characters yet is **9 UTF-8 bytes**. If a body contains newlines, any actual `CR`/`LF` bytes inside the body must also be counted.

### 6.1. What Happens If `Content-Length` Mismatches?

- **Declared longer than actual:** if a request/response declares 20 bytes yet the connection stops after 15 bytes, the message is **incomplete**. The recipient may wait for more data, detect premature connection closure, or report an error.
- **Declared shorter than actual:** trailing leftover bytes may be parsed as the start of the next message, causing parsing failures and security vulnerabilities.
- **Both `Content-Length` and `Transfer-Encoding` present:** this is hazardous; HTTP/1.1 senders must never emit messages containing both, and recipients must handle them per RFC 9112 rules.

Example of an **incomplete** response:

```text
HTTP/1.1 200 OK\r\n
Content-Type: text/plain\r\n
Content-Length: 5\r\n
\r\n
Hi
[connection dropped]
```

The client received only **2 of the 5 bytes** the server promised. This is a framing/transport error, **not** a valid 2-byte response content.

## 7. Step 5 — Determine the Semantics of the Full Transaction

Once lines and bodies are separated, read the **relationship between both messages**, not each message in isolation:

1. **Target:** client sends `POST` to `/orders` with query `source=mobile` on authority `api.example.test`.
2. **Input:** client declares and sends JSON containing `sku` and `qty`. The server validates content per API rules.
3. **Result:** server returns `201 Created`, indicating one or more resources were created per response semantics.
4. **Reference:** `Location: /orders/42` supplies the URI reference of the new resource, which the client may use in a later request.
5. **Output:** server returns a **different** JSON payload describing the result. The client parses it only after the HTTP layer receives all 19 bytes and decodes any encodings.
6. **Caching:** `Cache-Control: no-store` differs from `no-cache`; do not assume a `201` response is freely reusable solely because `ETag` appears.
7. **Connection:** status `201` does not force the TCP connection to close. In HTTP/1.1, connections can persist; accurate `Content-Length` delimitation enables reading the next message without mixing bytes.

If the server instead returns `400 Bad Request` or `422 Unprocessable Content`, that is a **different outcome** for the request—it does not prove the request line or body was corrupted in transit. Inspect the actual status and error content to pinpoint the layer at fault.

## 8. Applying the Same Method to Other Request–Response Pairs

### 8.1. Cache Validation: `GET` → `304 Not Modified`

**Request:**

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v3"
Accept: application/json

```

**Response:**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v3"
Cache-Control: max-age=120

```

**Reading component by component:** `GET` targets `/catalog`; `If-None-Match` sends the cached entry's validator; `304` reports that the conditional response does not re-send representation content; `ETag` and `Cache-Control` are **response fields for caching**. A `304` response **has no body**, so the empty line ending the headers also ends the message.

Do not interpret `304` as `200` with empty JSON. Caches can reuse a matching stored representation after updating metadata per caching rules.

### 8.2. Redirect: `GET` → `307 Temporary Redirect`

**Request:**

```http
GET /old-report HTTP/1.1
Host: docs.example.test

```

**Response:**

```http
HTTP/1.1 307 Temporary Redirect
Location: /new-report
Content-Length: 0

```

**Reading component by component:** request target is `/old-report`; status `307` signals a temporary redirect; `Location` gives the URI reference for the next destination. `Content-Length: 0` states the response body is 0 bytes here. If the client follows redirects automatically, `307` requires **preserving the method** (unlike certain historical behaviors of `301`/`302`). `Location` itself is not a new request line.

### 8.3. Content Negotiation: `Accept` Differs from `Content-Type`

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Content-Length: 16

{"title":"HTTP"}
```

**Reading component by component:** request fields `Accept` and `Accept-Language` express client preferences; response fields `Content-Type` and `Content-Language` describe the representation the server selected. `Vary` tells caches which request fields affected variant selection. JSON `{"title":"HTTP"}` is **16 ASCII bytes**. If content is compressed with `Content-Encoding: gzip`, `Content-Length` (when used for framing) counts **encoded bytes**, not decompressed JSON character count.

### 8.4. Contentless Responses: `HEAD` and `204`

```http
HEAD /report.pdf HTTP/1.1
Host: files.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

A `HEAD` response **has no body**. `Content-Length: 4096`, when validly sent, describes the content length of the corresponding `GET` response, **not** bytes the client should read after the empty line. Likewise, `204 No Content` has no response body and must not send `Content-Length` in HTTP/1.1.

### 8.5. Interim Response: `100 Continue` Before Final Result

With a request containing `Expect: 100-continue`, the client may receive:

```http
HTTP/1.1 100 Continue

```

Followed later by the final response such as `201 Created`. `100` is an **informational response** with no body and does not by itself complete the business transaction. When reading raw traces, never merge two status lines into one message.

## 9. How Do You Read a Body Without `Content-Length`?

Never assume every body is delimited by `Content-Length`. HTTP/1.1 recipients must follow **RFC 9112 precedence order**, factoring in method and status.

| Case | How Body Boundaries Are Determined |
| --- | --- |
| Response to `HEAD`; status `1xx`, `204`, `304` | No response body |
| Successful `2xx` response to `CONNECT` | Switches to tunnel after headers |
| Message using `Transfer-Encoding` with final coding `chunked` | Read until `0` last-chunk, optional trailer section, and final empty line |
| Message with valid, permitted `Content-Length: N` | Read N bytes exactly |
| Request lacking both `Transfer-Encoding` and `Content-Length` | Body length is 0 bytes |
| Response permitted a body without either framing field | May continue until connection closes (*close-delimited*) |

### 9.1. Chunked Example: Size Lines Are Not Content

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Server-Timing

4
Wiki
5
pedia
0
Server-Timing: app;dur=5

```

At the byte level, the chunked body reads as:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
Server-Timing: app;dur=5\r\n
\r\n
```

`4` and `5` are **hexadecimal** chunk sizes; `0` is the last-chunk; `Server-Timing` is a trailer field arriving **after content**. After removing chunked framing, the application receives solely `Wikipedia` (**9 ASCII bytes**). Trailers are not part of that text string.

### 9.2. Close-Delimited Response

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

done
```

If a response is allowed a body and lacks `Content-Length` and `Transfer-Encoding`, the server can close the connection to mark the end of the body. Note that **premature closure from a network error** can be hard to distinguish from normal close in close-delimited transfers.

## 10. HTTP/2 and HTTP/3: Same Semantics Without Raw HTTP/1.1 Text

When systems switch versions, method, URI, status, fields, and content semantics stay intact; **wire serialization changes**.

| Logical Component of `POST /orders` Example | HTTP/1.1 | HTTP/2 and HTTP/3 |
| --- | --- | --- |
| Method | `POST` in request line | Pseudo-header `:method: POST` |
| Scheme | From target URI / connection context | Pseudo-header `:scheme` for ordinary requests |
| Authority | `Host: api.example.test` | Typically `:authority: api.example.test` |
| Path and query | `/orders?source=mobile` in request line | `:path: /orders?source=mobile` |
| Status | `HTTP/1.1 201 Created` | `:status: 201`, no `Created` reason phrase |
| Header fields | CRLF-terminated `Name: value` lines | Header block in HEADERS frame, HPACK (h2) / QPACK (h3) compressed |
| Content | HTTP/1.1 message body with applicable framing | DATA frame(s) on stream |
| Termination | Via framing/method/status | Stream or stream-direction termination |

Example **logical representation** of the matching transaction in HTTP/2 or HTTP/3:

```text
REQUEST HEADERS:
  :method: POST
  :scheme: https
  :authority: api.example.test
  :path: /orders?source=mobile
  accept: application/json
  content-type: application/json
  content-length: 20
REQUEST DATA:
  {"sku":"B7","qty":2}

RESPONSE HEADERS:
  :status: 201
  location: /orders/42
  content-type: application/json
  content-length: 19
RESPONSE DATA:
  {"id":42,"ok":true}
```

This block is a **human-readable diagram**, not verbatim wire bytes. HTTP/2 uses frames and streams over TCP; HTTP/3 uses HTTP frames over QUIC streams. Neither uses HTTP/1.1-style `Transfer-Encoding: chunked`. If trailers exist, they travel in **trailing HEADERS** rather than after a textual last-chunk.

When viewing DevTools or `curl` over HTTPS, HTTP info is displayed after the tool processes TLS; seeing `content-type: application/json` text does not mean that exact character string appeared unencrypted inside network packets.

## 11. Practice Reading Raw Traces with `curl`

Against a test API you control, you can send a request matching our main example:

```bash
curl --http1.1 -v -i \
  -H "Accept: application/json" \
  -H "Content-Type: application/json" \
  --data-binary '{"sku":"B7","qty":2}' \
  http://localhost:8080/orders
```

**Note:** `localhost:8080` is only a test endpoint and will fail unless you have a matching server running. On PowerShell, use `curl.exe` and quote the JSON string according to your shell's escaping rules.

When reading the output:

1. Use `-v` to inspect request/response exchange; `>` and `<` prefixes in verbose logs are **display markers added by the tool**.
2. Use `-i` to see response headers together with any body.
3. Use `--http1.1` to request HTTP/1.1; confirm the actual negotiated protocol if passing through proxies or redirects.
4. Check the request method `curl` actually sent; with `--data-binary`, it normally chooses `POST` if no other method is specified.
5. Check `Content-Length` and **actual body bytes**, never guessing from terminal line breaks.
6. Inspect status, `Location`, `Content-Type`, and response body; never assume the server returns the exact sample JSON.
7. Redact `Authorization`, `Cookie`, tokens, and personal data before sharing traces.

### 11.1. Error-Spotting Checklist Across Message Pairs

| Symptom | Where to Re-Read | Example Cause |
| --- | --- | --- |
| Server returns `404` | Request target, `Host`, method | Wrong path/query or authority |
| Server returns `400` immediately | Request line, field syntax, empty line, framing | Missing/invalid `Host`, malformed header |
| Server returns `415` | Request `Content-Type` and body | Unsupported request media type |
| Server returns `406` | `Accept` and representation selection | Unable to pick acceptable response, per server policy |
| Server returns `304` with no JSON | Status, `If-None-Match`, and caching | Normal cache revalidation result |
| No redirect occurs | `3xx`, `Location`, client policy | Client did not auto-follow or lacked valid target |
| JSON parser reports EOF | Framing and received byte count | Truncated body or 0-byte body |
| Client hangs after headers | `Content-Length` / chunked / trailers | Missing bytes or missing last-chunk |
| HTTP/2 lacks a request line | Pseudo-headers, HEADERS/DATA | Tool displays differently from wire format |

**Diagnostic rule:** If a body is short on bytes relative to framing, check the transport layer before blaming JSON. If all bytes arrived yet media type or syntax is wrong, check the representation/application layer. If the status is unexpected, cross-check method, URI, fields, and server behavior.

## 12. Message-Reading Exercises with Answers

### Exercise 1 — Split a Request into Four Regions

```http
PUT /profile/7 HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Content-Length: 3

abc
```

**Question:** What are the start-line, header fields, empty line, and body?

**Answer:** Start-line is `PUT /profile/7 HTTP/1.1`. Header fields are `Host`, `Content-Type`, and `Content-Length`. The empty line sits after `Content-Length: 3`. The body is the three bytes `abc`; `PUT` remains the method even though the body is only three bytes.

### Exercise 2 — Distinguish Request Target from `Host`

```http
GET /books/7?lang=vi HTTP/1.1
Host: docs.example.test

```

**Question:** Where are the path, query, host, and method located?

**Answer:** Method is `GET`; path is `/books/7`; query is `lang=vi`—both path and query are in the **request line**. Host is `docs.example.test` in the **`Host` header field**. You cannot deduce the scheme with certainty from these two lines alone.

### Exercise 3 — Why Must You Not Wait for a Body After `HEAD`?

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

**Question:** If this is the response to `HEAD`, do 4,096 bytes of body follow?

**Answer:** **No.** A `HEAD` response has no content. When valid, `Content-Length` may state the size of the corresponding `GET` response.

### Exercise 4 — Is a Cache Response Empty JSON?

```http
HTTP/1.1 304 Not Modified
ETag: "v5"

```

**Question:** Should the client parse the body as `{}`?

**Answer:** **No.** `304` has no response content. `ETag` is in the headers; the cache can reuse a matching stored representation.

### Exercise 5 — Count Body Boundaries

```text
POST /echo HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Length: 5\r\n
\r\n
HelloGET /health HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
```

**Question:** Which request does the `G` byte after `Hello` belong to?

**Answer:** The first request has a body of exactly **5 bytes** `Hello`. The `G` byte begins the **next request** on that same connection direction. No `CRLF` is required between two HTTP messages once the preceding body ends per framing.

### Exercise 6 — Application Data vs. Chunk Framing

```text
HTTP/1.1 200 OK\r\n
Transfer-Encoding: chunked\r\n
Content-Type: text/plain\r\n
\r\n
3\r\n
abc\r\n
0\r\n
\r\n
```

**Question:** What are the application content bytes? Is `0` included in the content?

**Answer:** Content is **3 bytes** `abc`. `3` is the chunk size, `0` is the last-chunk, and the CRLFs belong to framing; do not pass them into the text returned to the application.

### Exercise 7 — Same Status, Different Encoding

**Question:** In HTTP/1.1, `HTTP/1.1 201 Created`; in HTTP/2, `:status: 201`. Does resource-creation semantics differ?

**Answer:** **No.** Both carry status code `201`, so both share HTTP resource-creation semantics. HTTP/2/3 merely encode control data via pseudo-headers instead of a textual status line.

### Exercise 8 — Content Negotiation and Outcome

**Question:** A client sends `Accept: application/json`, and the server returns `Content-Type: text/html` with status `200`. Can you conclude the request body was not JSON?

**Answer:** **No.** `Accept` concerns the response type the client prefers; `Content-Type` on the response describes the returned content. Inspect representation-selection context and each individual message; those two fields do not determine the request body by reverse inference.

## Key Takeaways

- Start from the **start-line**: requests have **method + request target + version**; responses have **version + status code + reason phrase**.
- Read **HTTP fields** line by line as `Name: value`; `Host` identifies authority in HTTP/1.1, `Accept` differs from `Content-Type`, and `Location` and `ETag` have distinct semantics.
- An **empty CRLF line** terminates the header section; it **does not automatically end the body**. Use method/status and framing such as `Content-Length` or chunked encoding to find the final byte.
- Always measure **actual UTF-8 bytes**, never visible character counts on screen, for body length.
- Read **both directions together**: request input, response outcome/status, caching/redirects/content negotiation, and connection conditions.
- HTTP/2 and HTTP/3 share the exact same request–response semantics yet use **pseudo-headers, HEADERS/DATA frames, and streams**, with no raw HTTP/1.1 lines on the wire.

### Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, target URIs, status codes, HTTP fields, content, redirects, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache validation, freshness, and `Vary`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): start-line, CRLF, field lines, `Content-Length`, chunked encoding, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA, pseudo-headers, multiplexing, and streams.
