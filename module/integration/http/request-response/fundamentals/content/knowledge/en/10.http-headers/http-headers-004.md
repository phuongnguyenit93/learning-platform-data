# Distinguishing Request, Response, Representation, and Transport-Control Fields

An HTTP exchange consists of more than just URL, method, status code, and body. **HTTP header fields** provide information so clients, servers, and intermediaries understand *what is being requested*, *what the outcome is*, *how the content is represented*, and *how the message is transmitted or processed*. When reading traffic, a common mistake is trying to force each field into exactly one bucket: “request”, “response”, “representation”, or “transport”. In practice, these labels describe **different aspects that can overlap**.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, where learners explore the entire request–response journey across URLs, methods, status codes, headers, bodies, HTTP versions, and connections. The goal is to classify fields **by message direction and by function**, so you can accurately explain content negotiation, caching, redirects, authentication, and transport errors occurring between client and server.

After this lesson, you will be able to:

- Identify fields primarily used in requests, fields primarily used in responses, and fields that can appear in both.
- Distinguish **representation metadata** from **processing directives**, **routing information**, and **framing/transport mechanisms**.
- Explain how the same field can carry different roles depending on method, status, and transmission direction.
- Read examples involving `Accept`/`Content-Type`, `ETag`/`If-None-Match`, `Location`, `Cache-Control`, `Content-Length`/`Transfer-Encoding`, and `Connection`.
- Understand differences between HTTP/1.1 and HTTP/2–HTTP/3 when handling connection-related fields.

## 1. Two Classification Axes: Message Direction and Field Purpose

Ask two independent questions for each field:

1. **Where does it sit, and who sends it?** In a client → server *request*, in a server → client *response*, or potentially in both?
2. **What does it mean?** Does it describe the representation sent/selected; express preferences, conditions, access rights, caching, and redirects; or control framing or the current connection?

An overview table:

| Primary Function | Common Request Fields | Common Response Fields | Key Point to Remember |
|---|---|---|---|
| **Target and context** | `Host` (HTTP/1.1), `Origin`, `Referer` | `Location` (redirection/resource pointer), `Server` | Request target differs from the target a response suggests |
| **Content negotiation** | `Accept`, `Accept-Language`, `Accept-Encoding` | `Vary` | One side states capabilities/preferences; the other chooses a variant |
| **Representation description** | `Content-Type`, `Content-Encoding`, `Content-Language` | Corresponding `Content-*` fields, `Content-Location` | Same name can describe content in either direction |
| **Conditions and validators** | `If-None-Match`, `If-Modified-Since`, `If-Match` | `ETag`, `Last-Modified` | Conditional requests pair with representation metadata |
| **Authentication/sessions** | `Authorization`, `Cookie` | `WWW-Authenticate`, `Set-Cookie` | One direction sends existing credentials; the other challenges/updates |
| **Caching and reuse policy** | `Cache-Control` | `Cache-Control`, `Vary`, `Age` | Same field name can have different effects depending on sender |
| **Length and transfer control** | `Content-Length`, `Expect`, `TE` | `Content-Length`, `Transfer-Encoding` (HTTP/1.1), `Retry-After` | Not all “control” fields are hop-by-hop |
| **Managing an HTTP/1.1 connection** | `Connection`, `Upgrade` | `Connection`, `Upgrade` | Meaningful per connection hop; rules differ in HTTP/2/3 |

The examples above are **common fields**, not an exhaustive list or a claim that every field is mandatory. Some fields (such as `Content-Type` and `Cache-Control`) appear in both the request **and** response columns. Some groups are organized by function—for example, `ETag` is a **validator of the selected representation**, not a “transport field”.

### 1.1. Looking at a Complete Message Exchange

An HTTP/1.1 request:

~~~http
POST /orders HTTP/1.1
Host: shop.example
Accept: application/json
Content-Type: application/json
Content-Length: 8
Authorization: Bearer REDACTED_TOKEN

{"id":7}
~~~

Hypothetical response:

~~~http
HTTP/1.1 201 Created
Location: /orders/7
Content-Type: application/json
Content-Length: 8
Cache-Control: no-store

{"id":7}
~~~

In the request, `Accept` describes the **desired response**, whereas `Content-Type` describes the **outgoing request body**. In the response, `Content-Type` describes the **actual response body**; `Location` gives the URI of the created resource, and `Cache-Control` governs storage/reuse. Both messages have the JSON body `{"id":7}` of **8 ASCII bytes**, so `Content-Length: 8` matches on both sides in the example.

## 2. Request-Bound Fields: Client Requests, Preferences, and Conditions

**Request fields** convey information that the server needs or can use to process a request. Not every request field describes the request body; many describe the target, preferences for the response, or processing conditions.

### 2.1. Identifying Target and Context Source

~~~http
GET /products?limit=10 HTTP/1.1
Host: api.example
Origin: https://app.example
Referer: https://app.example/catalog

~~~

- **`Host`** (HTTP/1.1) specifies the target authority, helping the server choose a virtual host. A valid HTTP/1.1 request must have exactly one `Host` line; multiple `Host` lines or invalid values require the server to reject with `400 Bad Request`.
- **`Origin`** describes the origin that initiated the request in contexts such as CORS. It does **not** determine the target URI in place of `Host` or the request target.
- **`Referer`** may carry the URI of the referring page, depending on referrer policy and client context. It is not trustworthy proof of user identity.

The URL/target and method remain independent parts of the request. Do not treat `Host` as a replacement for the entire URL, or treat `Origin` as where the server must route the request.

### 2.2. Response Reception Capabilities and Preferences

~~~http
GET /guides/42 HTTP/1.1
Host: docs.example
Accept: application/json, text/html;q=0.5
Accept-Language: vi, en;q=0.7
Accept-Encoding: gzip, br

~~~

| Field | What Is the Client Saying? | How Might the Server Respond? |
|---|---|---|
| `Accept` | Media types the client accepts or prefers | Select an appropriate `Content-Type`, or possibly return `406 Not Acceptable` |
| `Accept-Language` | Languages/language preferences | Select `Content-Language` and consider `Vary` |
| `Accept-Encoding` | Content codings the client accepts | Send `Content-Encoding: gzip`, for instance, or unencoded content per rules |

The `Accept*` fields speak about **what the client wants to receive in the response**. They do not describe the data type the client is sending. The *request's* `Content-Type` field indicates the media type of the request content.

### 2.3. Authentication, Cookies, and Request Conditions

~~~http
GET /private/report HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: session=REDACTED
If-None-Match: "report-v6"

~~~

**`Authorization`** carries credentials for the target server; **`Cookie`** carries cookies within the request's scope. **`If-None-Match`** sets a condition by entity tag: for instance, the client already has representation `"report-v6"` and wants to check whether it needs to download it again. These fields are not treated as the “representation body”, even though they can decide whether the server returns a representation.

With a `GET` request and a matching `If-None-Match` condition, the server may return `304 Not Modified` instead of resending the body. With other methods, an unmet condition can result in `412 Precondition Failed` per HTTP rules. `Authorization` and `Cookie` values can be sensitive; mask them in logs.

### 2.4. Request Processing Control

- **`Range`**: the client asks to retrieve part of a representation. When the server honors a range request, the response typically carries `206 Partial Content` and metadata such as `Content-Range`.
- **`Expect: 100-continue`**: the client may ask the server for a continuation signal before sending the request content; an interim `100 Continue` response is not the final outcome.
- **`Cache-Control` in a request**: the client states cache constraints, such as `no-cache` asking not to use a stored response without revalidating.

These are **processing instructions**, not all of them “connection controls” in the hop-by-hop sense.

## 3. Response-Bound Fields: Outcome and Next-Step Guidance

A response has a **status code** indicating the protocol-level outcome, while fields supply details: what the body is, whether the request needs re-authentication, where the resource moved, or when to retry.

### 3.1. Redirects and Newly Created Resources

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Content-Length: 0

~~~

`Location` paired with a redirect status gives the URI reference of the new target. `307` and `308` preserve the method when automatically redirecting per redirect semantics; certain other redirect statuses have historical client behavior that changes the method, so you must read the **status code**, not just look at `Location`.

The response below also has `Location` yet is **not a redirect**:

~~~http
HTTP/1.1 201 Created
Location: /orders/7
Content-Length: 0

~~~

Here `201` reports successful resource creation, and `Location` identifies the new resource. A field can carry a different meaning when the **status** changes.

### 3.2. Authentication Challenges and Cookies

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports"
Content-Length: 0

~~~

**`WWW-Authenticate`** describes the authentication scheme/challenge intended for the client. It complements `Authorization` in requests, yet the two field names are **not identical** and cannot substitute for each other.

The server can establish a session using:

~~~http
Set-Cookie: session=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

`Set-Cookie` is a response field; the client may subsequently send `Cookie` in requests matching the cookie's scope. The two fields differ in semantics and syntax; do not combine `Set-Cookie` lines with commas like an ordinary list.

### 3.3. Policies and Information for Subsequent Requests

| Response Field | Typical Meaning |
|---|---|
| `Date` | Time the message was generated in HTTP-date syntax |
| `Server` | Information about the origin server software (if the server chooses to provide it) |
| `Retry-After` | Suggested wait time before retrying after `503`, `429`, or certain redirects |
| `Vary` | Request fields that influenced response selection, critical for caches |
| `ETag`, `Last-Modified` | Validators/metadata helping clients issue conditional requests |
| `Age` | Estimated age of the response in a caching system, typically provided by intermediary caches |
| `Cache-Control` | Storage, freshness, and reuse conditions for the response |

`Retry-After` guides *client retry behavior*; it does not describe how the TCP connection is closed. `Date` is message metadata, not JSON or HTML content inside the body.

## 4. Representation-Describing Fields: Appearing in Both Directions

A **representation** is information reflecting a resource's state at a point in time, expressed through content together with associated metadata. When a client sends JSON to create a resource, it sends a representation in the request. When a server returns HTML or JSON, it sends a representation in the response. Therefore, representation-describing fields **do not belong solely to responses**.

### 4.1. Common Metadata Fields

| Field | Interpretation | Example |
|---|---|---|
| `Content-Type` | Media type of the representation, optionally with parameters like charset | `application/json`, `text/html; charset=utf-8` |
| `Content-Encoding` | Content codings applied to the representation | `gzip`, `br` |
| `Content-Language` | Intended audience language of the representation | `vi`, `en-US` |
| `Content-Location` | URI reference associated with the transmitted representation | `/articles/7?lang=vi` |
| `ETag` | Validator for the selected representation, commonly used in responses | `"article-v7"` |
| `Last-Modified` | Time the representation was last modified as known by the origin | `Sun, 29 Nov 2026 09:00:00 GMT` |
| `Content-Range` | Byte range described in a partial response per context | `bytes 0-99/1000` |

`Content-Type`, `Content-Encoding`, `Content-Language`, and `Content-Location` are examples of **representation metadata** under HTTP Semantics. `ETag` and `Last-Modified` are **validator fields** associated with a representation; `Content-Range` describes the content range in certain responses, typically `206`. Do not lump them all into a single field category.

### 4.2. `Content-Type` in Requests and Responses

Example of a client sending CSV for server import:

~~~http
POST /imports HTTP/1.1
Host: api.example
Content-Type: text/csv; charset=utf-8
Accept: application/json
Content-Length: 7

id,name
~~~

The snippet above illustrates a body of exactly 7 ASCII bytes `id,name`, **excluding any trailing newline shown for Markdown formatting**. If a real CSV file sends a line terminator, `Content-Length` must include those bytes as well. Do not treat `7` as a fixed length for all CSV files; measure the bytes of the actual outgoing body.

If the server returns a JSON result:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

`Content-Type: text/csv` in the request describes the **uploaded content**. `Content-Type: application/json` in the response describes the **content returned by the server**. In both cases, the same field name serves the **same media-type description function**, applied to the **current message**.

### 4.3. `Content-Encoding` Does Not Replace `Content-Type`

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

The example shows **only response fields**, without content or message boundary mechanisms. It means: the representation is JSON, but the content bytes are encoded with gzip. The client must decode gzip before interpreting JSON.

`Content-Encoding` describes the **representation's content coding**; `Content-Type` describes its **media type**. They do not conflict. `Vary: Accept-Encoding` informs caches that compressed variant selection may depend on the `Accept-Encoding` request field.

### 4.4. Representation Metadata Can Exist Without a Body

Seeing `Content-Type`, `ETag`, or `Content-Length` does not guarantee the response has content:

~~~http
HTTP/1.1 304 Not Modified
ETag: "article-v7"
Cache-Control: max-age=60
Vary: Accept-Language

~~~

A `304` response **contains no message content**. Those fields help update information for an already stored representation. Responses to `HEAD` requests also carry no response body even though they may carry metadata matching `GET`.

`204 No Content` carries no content; `Content-Length` is forbidden in a `204` response. Read **method and status** before deciding how to process a body, rather than inferring from the presence of a field.

### 4.5. `Content-Location` Differs from `Location`

Both fields involve URIs, yet their semantics differ:

- `Location` primarily indicates a **redirect target** or identifies a **newly created resource** depending on status.
- `Content-Location` provides a URI reference associated with the **representation enclosed in the message**, subject to HTTP semantic conditions.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Location: /guides/7?lang=vi
~~~

These fields describe a Vietnamese representation; do not automatically redirect the client upon seeing `Content-Location` as if receiving a redirect response with `Location`.

## 5. Transport Control: Message Framing and Connection Management

**Transport control** can refer to two easily confused layers:

- **HTTP message framing:** how the recipient knows where content starts/ends and how many bytes belong to the current message.
- **Connection management on a single hop:** how the two ends of an HTTP/1.1 connection handle, maintain, or upgrade the connection.

Application-level directives such as `Cache-Control` and `Retry-After` also *control behavior*, yet that does not make them **hop-by-hop connection fields**.

### 5.1. `Content-Length`: Byte Count, Not “Content Type”

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
~~~

In the HTTP/1.1 response above, `Content-Length: 5` matches the 5 ASCII bytes of `hello`. When content is encoded with gzip, `Content-Length` (when validly sent to determine content length) measures the **number of encoded bytes**, not the uncompressed string length.

This is a content-size/message-framing field; **not** representation metadata stating whether data is JSON or XML. Whether `Content-Length` appears and how it is interpreted depends on method/status; for example, a `HEAD` response carries no content yet may report the length of content that a corresponding `GET` would send.

### 5.2. `Transfer-Encoding`: An HTTP/1.1 Transfer Mechanism

HTTP/1.1 can use `chunked` transfer coding to delimit content when the total byte count is not known in advance:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Conceptually, after the header section comes a 5-byte chunk, the data `hello`, and then a 0-length chunk marking the end of chunks; those lines are separated following HTTP/1.1 CRLF rules. This is a **textual illustration** of chunked encoding. The logical content is `hello`, excluding the chunk-size lines.

**`Transfer-Encoding` differs from `Content-Encoding`:**

| Field | What Does It Describe? | Example |
|---|---|---|
| `Content-Encoding` | How the **representation is encoded**; affects content decoding | `gzip` |
| `Transfer-Encoding` | **Transfer codings** applied when transmitting an HTTP/1.1 message, e.g., chunked framing | `chunked` |
| `Content-Length` | Content length in bytes in valid contexts | `5` |

HTTP/2 and HTTP/3 use frames/streams to delimit content; **they do not use `Transfer-Encoding: chunked`**. Those two protocols can still carry `Content-Length` in appropriate situations, yet stream boundaries are not determined by HTTP/1.1 chunked lines.

### 5.3. HTTP/1.1 Connection-Management Fields

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: keep-alive, X-Debug-Hop
X-Debug-Hop: proxy-local
Accept: application/json

~~~

`Connection` specifies options or field names meaningful only on **the current connection**. In the example, `X-Debug-Hop` is explicitly named as a field of that connection hop; the proxy **must not forward** `Connection` or `X-Debug-Hop` as end-to-end fields.

Common names in HTTP/1.1 connection/transfer control contexts:

| Field | Role and Scope |
|---|---|
| `Connection` | Declares connection options and connection-specific field names |
| `Keep-Alive` | Parameters related to maintaining connections in HTTP/1.x implementations; not representation metadata |
| `Upgrade` | Proposes switching to another protocol on the current connection when conditions are met |
| `TE` | Indicates transfer codings/trailers the client accepts per context; distinct from `Transfer-Encoding` |
| `Transfer-Encoding` | Describes HTTP/1.1 transfer codings applied when transmitting content |
| `Trailer` | Lists field names expected to appear in trailers in appropriate contexts; does not itself carry content |

Not every field in this table is a uniform directive; each field's specific rules must be applied. `Trailer` concerns the **trailer section**, whereas `Connection` concerns **one hop**. Do not slap the “hop-by-hop” label onto every field merely because its name relates to transmission.

In HTTP/2/HTTP/3, HTTP/1.1 connection-specific fields such as `Connection`, `Keep-Alive`, `Transfer-Encoding`, and `Upgrade` are forbidden in field blocks. A narrow exception is `TE` in a **request**, which may only carry the value `trailers`. Version-translating gateways must reconstruct fields and framing according to the target protocol.

## 6. End-to-End and Hop-by-Hop: A Scope Axis Distinct from Request/Response

A system may look like:

~~~mermaid
flowchart LR
    A[Client] --> B[Reverse proxy]
    B --> C[Origin server]
    C --> B
    B --> A
~~~

Along this path:

- **Fields with end-to-end semantics** are intended for the message-processing target or must retain semantics across intermediaries, such as `Accept`, `Content-Type`, `Authorization`, `Cache-Control`, and `ETag`. Intermediaries may process or transform them within protocol bounds and their role, but do not drop them by default simply for passing through a proxy.
- **Hop-by-hop fields** serve the current connection or hop. HTTP/1.1 uses `Connection` to identify field names that must be stripped before forwarding.

Scenario:

~~~http
GET /inventory HTTP/1.1
Host: internal.example
Connection: X-Proxy-Trace
X-Proxy-Trace: edge-17
Accept: application/json
Authorization: Bearer REDACTED_TOKEN

~~~

Before forwarding, the proxy must strip `Connection` and `X-Proxy-Trace` named by it. `Accept` continues to convey the client's media-type preference. `Authorization` must be handled per authentication policy and trust boundaries; it is sensitive data, not a default hop-by-hop field.

**A field can be in a request and still be end-to-end** (`Accept`), or in a response and still be end-to-end (`ETag`). The same `Connection` name can appear in either direction of HTTP/1.1, yet its effect is limited to each direction's separate connection. Thus, scope cannot be deduced solely from “request vs. response”.

## 7. Field Pairs to Read Together

The following pairs often cause beginners to confuse **input fields** with **response fields**, or data with control commands.

| Request Field | Response Field | Practical Relationship |
|---|---|---|
| `Accept` | `Content-Type` | Client states desired types; server describes type sent |
| `Accept-Encoding` | `Content-Encoding` | Client states accepted content codings; server describes coding actually used |
| `Accept-Language` | `Content-Language` | Client prefers languages; server describes representation language |
| `If-None-Match` | `ETag` | Client sends condition by validator; server may confirm or send a new representation |
| `If-Modified-Since` | `Last-Modified` | Client asks about changes since a timestamp; server provides/compares metadata |
| `Authorization` | `WWW-Authenticate` | Client supplies credentials; server may request/challenge authentication |
| `Cookie` | `Set-Cookie` | Client sends existing cookies; server asks to store/update cookies |
| `Range` | `Content-Range` | Client requests a byte range; server describes the returned content portion if honored semantically |
| `Cache-Control` | `Cache-Control` | Both client and server can place cache constraints, though directive effect depends on direction and context |

These are **common relationships**, not guarantees that one request field always produces one matching response field. For instance, a client sending `Accept-Encoding: gzip` does not force the server to gzip. A client sending `If-None-Match` does not guarantee `304` if the condition does not match or method/status changes.

## 8. Real-World Scenarios: Content Negotiation and Caching

### 8.1. Client Requests a Vietnamese Version

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept: text/html
Accept-Language: vi, en;q=0.5
Accept-Encoding: gzip

~~~

Suppose the server selects a gzip-encoded Vietnamese HTML version:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
ETag: "manual-vi-v4-gz"
Cache-Control: public, max-age=120
~~~

This is **the status line and header fields** of the response. To actually transmit content, the server needs an appropriate framing mechanism and the gzip bytes; the snippet does not include them.

Breakdown by group:

1. **Request:** `Accept`, `Accept-Language`, and `Accept-Encoding` describe the client's preferences.
2. **Response:** `200 OK` reports the outcome; fields show which representation was selected.
3. **Representation:** `Content-Type`, `Content-Language`, and `Content-Encoding` describe the actual content.
4. **Cache:** `Vary` requires caches to consider the request fields affecting variant selection; `ETag` is the validator; `Cache-Control` sets freshness limits and storage conditions.
5. **Transport:** the gzip bytes must be framed according to the HTTP version; `Content-Encoding: gzip` alone does **not** define message framing.

If a proxy cache ignores `Vary: Accept-Language`, it may serve the Vietnamese representation to a request needing a different variant. That is a **cache response-selection bug**, not a connection byte-delimitation bug.

### 8.2. Client Sends a Conditional Request

After obtaining the validator, the client sends:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip
If-None-Match: "manual-vi-v4-gz"

~~~

If the condition for `GET` evaluates as matching, the origin may return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "manual-vi-v4-gz"
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding

~~~

`304` **carries no response body**. The response fields confirm/update metadata for the stored entry. The presence of `ETag` does not mean the server resent the representation. When a cache reuses content, it must obey caching and stored-variant selection rules.

### 8.3. How Cache-Control in a Request Differs from Cache-Control in a Response

~~~http
GET /manual HTTP/1.1
Host: docs.example
Cache-Control: no-cache

~~~

This is a client constraint on how caches may satisfy the request, typically requiring revalidation before using a stored copy. A response with `Cache-Control: max-age=120`, by contrast, describes the maximum freshness lifetime caches may apply under general rules.

**`no-cache` does not mean “do not store”**; `no-store` is the directive prohibiting storage within its semantics and scope. You cannot understand directives solely from the `Cache-Control` field name while ignoring **message direction** and caching conditions.

## 9. Real-World Scenario: Redirects and Client Behavior Control

Suppose the client sends:

~~~http
GET /old-path HTTP/1.1
Host: api.example
Accept: application/json

~~~

The server might return:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /new-path
Content-Length: 0

~~~

- `308` is the **status** indicating a permanent redirect with method-preserving semantics.
- `Location` is the **response field** supplying the new URI.
- `Content-Length: 0` specifies content length 0 per valid framing for this HTTP/1.1 response.
- `Accept` in the old request does not automatically become the `Content-Type` of the redirect response.

If the server is overloaded, `Retry-After` may be sent with `503 Service Unavailable`:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Length: 0

~~~

`Retry-After: 120` suggests the client wait roughly 120 seconds before retrying; it **does not control TCP connection lifetime** and does not automatically make retrying non-idempotent methods safe.

## 10. HTTP/1.1, HTTP/2, and HTTP/3: Classification Holds, Wire Transmission Differs

| Aspect | HTTP/1.1 | HTTP/2 and HTTP/3 |
|---|---|---|
| Start line | Textual request line or status line | Pseudo-headers such as `:method`, `:scheme`, `:authority`, `:path`, `:status` |
| Header fields | `Name: value` lines ending with a blank line | Field block in frames, compressed per protocol |
| Field names | Compared case-insensitively; may display uppercase | Must be transmitted in lowercase in field blocks |
| Content framing | `Content-Length`, `chunked` transfer coding, or other rules | Frames and streams; does not use chunked transfer coding |
| Connection-specific fields | `Connection` and related fields have hop-level semantics | HTTP/1.1 connection-specific fields are forbidden |
| Representation info | `Content-Type`, `Content-Encoding`, `ETag`... | Retain corresponding HTTP semantics across versions |

Example HTTP/2 request as a **logical field block**, not actual packet bytes:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /guides/42
accept: application/json
if-none-match: "guide-v3"
~~~

`:method` and `:authority` are **pseudo-headers** belonging to HTTP/2/3, not custom fields whose names happen to start with a colon. `accept` still belongs to **request negotiation**, and `if-none-match` still belongs to **request conditions**. Semantic groups remain intact even as wire representation changes.

When a proxy translates HTTP/1.1 ↔ HTTP/2/3, it must translate target/method/status accurately, preserve representation-field semantics, and re-create framing/connection fields according to the target version; it cannot copy `Connection` or `Transfer-Encoding` verbatim into HTTP/2/3.

## 11. Practicing Reading Fields in Java

Java 11+ applications can use `java.net.http.HttpRequest` and `HttpHeaders` to separate **outgoing fields**, **response fields**, and **semantics you must interpret yourself**. The example below only creates in-memory data and calls no server:

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class HttpFieldRolesDemo {
    public static void main(String[] args) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/guides/42"))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .header("If-None-Match", "\"guide-v3\"")
            .GET()
            .build();

        // Request group: preferences and conditions sent by the client.
        System.out.println(request.headers()
            .firstValue("accept").orElse("(absent)"));
        System.out.println(request.headers()
            .firstValue("if-none-match").orElse("(absent)"));

        // Simulated response fields; no network I/O.
        HttpHeaders responseHeaders = HttpHeaders.of(
            Map.of(
                "Content-Type", List.of("application/json"),
                "ETag", List.of("\"guide-v4\""),
                "Cache-Control", List.of("max-age=60")),
            (name, value) -> true
        );

        // Representation/validator group: selected content and version.
        String type = responseHeaders
            .firstValue("content-type").orElseThrow();
        String etag = responseHeaders
            .firstValue("etag").orElseThrow();

        // Cache policy group: data requiring grammar-aware parsing.
        String cache = responseHeaders
            .firstValue("cache-control").orElseThrow();

        System.out.println(type);  // application/json
        System.out.println(etag);  // "guide-v4"
        System.out.println(cache); // max-age=60
    }
}
~~~

`HttpHeaders` supports case-insensitive field-name lookup, yet an API returning string values **does not automatically interpret all semantics**. Applications must still parse `Cache-Control` according to caching rules, avoid lowercasing `ETag`, and avoid joining `Set-Cookie` lines as an arbitrary list.

When writing code that sends actual requests, `HttpClient` and servers/proxies manage framing and protocol versions. Do not manually set `Content-Length`, `Connection`, or restricted fields without reason and without understanding the client library's contract.

## 12. How to Analyze Headers When Debugging HTTP Errors

Before concluding a field is “wrong”, read the message in order:

1. **Identify direction and context:** request or response? What are the URL/request target, method, and status?
2. **Group fields by function:** target info, client preferences, authentication, representation metadata, cache/redirect, framing/connection.
3. **Compare request with response:** `Accept` against `Content-Type`; `Accept-Encoding` against `Content-Encoding`; `If-None-Match` against `ETag`/status; `Range` against `Content-Range`/status.
4. **Check body and body-presence conditions:** `HEAD`, `204`, and `304` do not carry content like ordinary responses; `Content-Length` must be understood in context.
5. **Check protocol version:** `Transfer-Encoding: chunked` belongs only to HTTP/1.1; HTTP/2/3 have pseudo-headers and their own framing.
6. **Check intermediaries:** did proxies strip connection-specific fields, preserve `Vary` and cache metadata, and agree on how to read `Content-Length`?
7. **Protect sensitive data:** do not log raw `Authorization`, `Cookie`, `Set-Cookie`, or credentials into uncontrolled logs/traces.

### 12.1. Common Classification Mistakes

| Misconception | Why It Is Wrong | Correct Understanding |
|---|---|---|
| “`Content-Type` is a response header” | Requests can also send content needing description | Field describes the media type of content in the respective message |
| “`Accept` says the request body is JSON” | `Accept` describes **response reception** capabilities/preferences | `Content-Type` describes content being sent |
| “`Content-Encoding` and `Transfer-Encoding` are both compression” | Transfer coding concerns HTTP/1.1 transport/framing; content coding concerns representation | Read both mechanisms and HTTP versions separately |
| “Presence of `ETag` guarantees the response has a body” | `304` can carry `ETag` with no content | Combine method/status with metadata |
| “`Location` always means redirect” | `201 Created` can carry `Location` | Read the status to interpret the field |
| “`Cache-Control` only appears in responses” | Clients can also send cache directives in requests | Interpret directives per request/response direction |
| “`Content-Length` is always the original file size” | It reflects content bytes in the message and method/status exceptions | Read per actual outgoing framing and content coding |
| “`Connection` travels to origin through all proxies” | `Connection` controls each HTTP/1.1 hop | Intermediaries strip it and its listed fields before forwarding |
| “HTTP/2 uses `Transfer-Encoding: chunked` like HTTP/1.1” | HTTP/2 has its own frame/stream mechanism | Use only the transport semantics of the corresponding version |

## 13. Self-Check Exercises with Answers

### Scenario A — One Field in Both Directions

A client sends `POST` with `Content-Type: application/json` and the server returns `201` with `Content-Type: text/plain`.

**Question:** Do the two fields share the same function? Which field “belongs” to the request and which “belongs” to the response?

**Answer:** They share the same **function of describing content media type**, applied to **two different messages**. The request field states the client sent JSON; the response field states the server returned text/plain. No rule requires both sides to use the same media type.

### Scenario B — No Body Yet Representation Metadata Present

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v5"
Vary: Accept-Language

~~~

**Question:** Should we read a new JSON body after the header section?

**Answer:** No. `304` carries no content. `ETag` and `Vary` serve cache validation and handling for the stored representation; they do not guarantee a new body.

### Scenario C — Redirects and URIs

~~~http
HTTP/1.1 201 Created
Location: /orders/9
Content-Length: 0

~~~

**Question:** Must the client interpret this as a redirect?

**Answer:** No. `201` indicates the resource was created successfully; `Location` typically identifies the newly created resource. Only reading `Location` alongside the status reveals its role.

### Scenario D — Representation Encoding or Transport?

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

~~~

**Question:** Do `Content-Encoding` and `Transfer-Encoding` contradict each other?

**Answer:** No, because they operate on **two different layers**: `gzip` is the representation's content coding; `chunked` is the transfer coding used to transmit the HTTP/1.1 message. The snippet only shows status and headers; a complete response requires a syntactically valid chunk sequence carrying the gzip bytes.

### Scenario E — Proxy Stripping the Wrong Field

~~~http
GET /x HTTP/1.1
Host: api.example
Connection: X-Hop-Only
X-Hop-Only: debug
Accept: application/json

~~~

**Question:** Which fields does the proxy drop before forwarding?

**Answer:** The proxy must drop `Connection` and `X-Hop-Only`, which is designated as connection-specific. `Accept` still expresses the client's response preference; do not drop it just because a proxy is present.

### Scenario F — Client Preference vs. Data Description

~~~http
GET /books HTTP/1.1
Host: api.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

The server responds with `Content-Language: en` and `Content-Encoding: gzip`.

**Question:** Can we claim transport failed merely because the response is not in Vietnamese?

**Answer:** No. `Accept-Language` states client preference, whereas `Content-Language` describes the language the server chose. Check content negotiation logic and variant availability rather than concluding a **transport** error. With `gzip`, the client must decode the content coding properly when content is present.

## 14. Takeaways and References

An HTTP field can be classified using **three labels simultaneously**:

1. **Direction:** request, response, or both.
2. **Role:** target info, preferences/conditions, representation metadata, validator, cache/redirect, or framing/connection.
3. **Scope:** end-to-end or single connection hop when defined that way by the protocol.

Do not arrange these labels into four mutually exclusive “drawers”. `Content-Type` can be in a **request** while being **representation metadata**; `Cache-Control` can appear in **both directions** while controlling cache policy; `Connection` can be sent in HTTP/1.1 while applying only to **one hop**. And even with accurate classification, always read fields alongside **URL, method, status, body, and HTTP version** to determine behavior.

Normative sources for reference:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request/response semantics, representation metadata, validators, conditional requests, and status codes.
- [RFC 9110 — Section 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): field names, field values, and field sections.
- [RFC 9110 — Section 8.3: Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3), [Section 8.4: Content-Encoding](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.4), and [Section 8.6: Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6).
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): start-line, `Host`, `Connection`, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): pseudo-headers, field blocks, data streams, and connection-specific field restrictions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, `Age`, and response reuse mechanisms.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Cookie` and `Set-Cookie`; consult newer updates in real-world implementations.
