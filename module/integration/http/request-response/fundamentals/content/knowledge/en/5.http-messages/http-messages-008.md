# Message Content and Resource Representations: Two Scopes to Distinguish

When a client calls a URL, the server might return JSON, HTML, an image, or simply a status code. We casually call all received data "the content of the resource," yet that phrasing is **not always accurate**. HTTP distinguishes the **content of a message (message content)** from a **representation of a resource (resource representation)**. The two concepts are closely linked, yet operate in **two different scopes**:

- **Message content** answers: *Which exact data bytes, if any, does this specific HTTP message carry?*
- **Resource representation** answers: *Which data and metadata represent a state of the resource at a given point in time or under a given representation choice?*

For example, `GET /books/7` returning `200 OK` with JSON typically retrieves a **representation of the book resource**. Conversely, `POST /orders` returning `201 Created` with JSON describing the outcome, or `404 Not Found` with HTML explaining an error: both responses can carry **message content**, yet that content is **not necessarily a representation of the request's target resource**.

Understanding this distinction lets you navigate the HTTP request–response lifecycle accurately across URLs, methods, status codes, headers, bodies, protocol versions, and connections, while avoiding confusion with caching, redirects, content negotiation, or transport debugging.

## 1. Three-Layer Model: Resource, Representation, Message

| Conceptual Layer | Core Question | Examples |
| --- | --- | --- |
| **Resource** | **What** does the URL/URI identify? | The book resource at `https://api.example.test/books/7` |
| **Representation** | **With what metadata and data** is the resource's state expressed? | Vietnamese JSON, English HTML, a gzip-compressed variant of a representation |
| **HTTP message** | **What does this request/response send over the wire and what result does it report?** | `GET`, `200 OK`, header fields, and actual content bytes |

A URI identifies a resource; it **does not have to point directly to an immutable file**. Resources can change over time. A server can offer multiple **representations** of the same resource, such as:

- The same underlying information as `application/json` or `text/html`.
- Content in language `vi` or `en`.
- The same media type, with one variant having `Content-Encoding: gzip`.
- An earlier representation vs. a newer representation after an update.

A representation consists of **representation metadata** and **representation data**. When representation data is placed into an HTTP message, it is transferred as that message's content according to HTTP rules.

```mermaid
flowchart TD
    A["Resource: /books/7"] --> B["Available representations"]
    B --> C["JSON, Vietnamese"]
    B --> D["HTML, English"]
    B --> E["JSON, gzip-encoded"]
    C --> F["Server selects matching representation"]
    D --> F
    E --> F
    F --> G["Response: status + header fields + content if any"]
    G --> H["HTTP/1.1 message body or HTTP/2/3 DATA"]
```

**Note:** This diagram illustrates server-side representation selection. It does not imply every request receives resource content. Status, method, and request preconditions can cause the server to return only metadata, partial data, or an error message.

## 2. What Is Message Content?

Under HTTP semantics, content (when present) is the **byte stream** carried in a message after the header section. Content can be text, JSON, images, files, encoded bytes, or a depiction of an outcome or error. **The purpose of content depends on the message's context.**

In HTTP/1.1, we typically see:

```text
START-LINE\r\n
Field-Name: value\r\n
...\r\n
\r\n
[MESSAGE BODY if present]
```

`\r\n` represents the two CRLF bytes terminating HTTP/1.1 syntax lines. The **empty line** separates headers and body; it **does not by itself tell you how many content bytes exist**. HTTP/1.1 also defines transfer codings and message framing rules, so you must distinguish the **body on the stream** from **data after stripping transfer coding**. HTTP/2 and HTTP/3 have their own frames and streams instead of serializing with these HTTP/1.1 lines.

A request with content and a response with content can easily carry **two completely different kinds of data**:

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"A1","qty":2}
```

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 9

{"id":42}
```

These two blocks are **two independent messages** in opposite communication directions. Request content `{"sku":"A1","qty":2}` is **20 ASCII bytes** serving as input for creating an order. Response content `{"id":42}` is **9 ASCII bytes** reporting the outcome so the application learns the new order's ID. These two payloads cannot be treated as the same "resource representation."

### 2.1. Content Is Interpreted According to Method and Status

| Message | What Content, If Present, Typically Means |
| --- | --- |
| `POST` request | Information for the target resource to process per `POST` semantics |
| `PUT` request | Representation of the desired state of the target resource |
| `PATCH` request | Document describing how to modify the resource, per the patch media type |
| `GET` request | No generally standardized semantics for request content |
| `200` response to `GET` | Representation of the target resource |
| `200` response to `POST` | Information about the status or result of the action |
| `4xx`/`5xx` error response | May contain a representation describing the error or processing condition, not the resource the client hoped for |

For example, a `404` response with body `{"error":"not found"}` does not assert that `/books/7` genuinely has an error-JSON representation. It is **response content explaining the status of the request**.

## 3. What Does a Resource Representation Consist Of?

A representation is **information reflecting, or intended to reflect, the state of a resource**. It is more than raw JSON/HTML bytes. It comprises:

1. **Representation data:** the payload data of the representation, e.g., bytes of a JSON document or image with any content coding applied.
2. **Representation metadata:** fields describing how to interpret that data, such as media type, language, or content coding.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
ETag: "book-7-v3"
Content-Length: 22

{"id":7,"name":"Book"}
```

Here, for an appropriate `GET /books/7` request:

- **Resource:** the book resource identified by the requested URI.
- **Representation data:** the 22 ASCII bytes `{"id":7,"name":"Book"}`.
- **Representation metadata:** `Content-Type: application/json` and `Content-Language: vi` explain how to interpret the representation.
- **Validator:** `ETag: "book-7-v3"` helps check whether the representation has changed. Validators relate to the selected representation, yet are not the JSON bytes themselves.
- **Message framing:** `Content-Length: 22` establishes the HTTP/1.1 body length in this example; **it is not a field defining the nature of the data**.

### 3.1. Classifying Fields to Avoid Misreading

| Field | Primary Role | Avoid Confusing With |
| --- | --- | --- |
| `Content-Type` | Representation metadata: media type | Byte size or a guarantee of always-valid JSON |
| `Content-Language` | Representation metadata: natural language | Client language preference in `Accept-Language` |
| `Content-Encoding` | Representation metadata: applied content coding | HTTP/1.1's `Transfer-Encoding: chunked` |
| `Content-Location` | Representation metadata giving a URI for the sent representation | `Location` used for redirects or newly created resources |
| `ETag` | Validator of the selected representation | Representation data itself |
| `Last-Modified` | Time-based validator | Time the message traveled on the network |
| `Content-Length` | Byte length with case-specific semantics/framing | Always implying a body exists, or decompressed length |
| `Transfer-Encoding` | Transfer coding / framing in HTTP/1.1 | Media type or content coding of a representation |
| `Vary` | Tells caches which request fields affect response selection | A list of data formats the response returns |

**Two similarly named fields with different functions:**

```http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

```

`Location` indicates a URI reference for an action tied to status `303` (usually a follow-up retrieval request). It **does not describe the URI of representation data inside the body**. Conversely, `Content-Location` identifies a URI corresponding to the sent representation per that field's semantics; it **is not an automatic redirect directive**.

## 4. Relationship Between Request Content and Resource State

### 4.1. `PUT`: Content Expresses the *Desired* State

Client sends:

```http
PUT /books/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 22

{"id":7,"name":"Book"}
```

Per `PUT` semantics, the client-submitted data is a representation of the state the client wants the server to create or replace at the target URI, subject to resource and server constraints. That **does not mean** the server must preserve every byte or header verbatim, or return a response echoing back that exact content. The server may enforce constraints, reject the data, or return appropriate metadata.

If the server responds:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

the response **has no content**, even though the request carried a complete representation payload. Do not conclude the updated resource is empty merely because the response body is empty.

### 4.2. `POST`: Content Is Processing Input, Not by Default the Resource State

For example, `POST /orders` with item/quantity JSON submits information for the system to create an order. It **is not necessarily the full representation of the newly created order resource**: the server may generate an ID, status, timestamp, and total price. The `201 Created` response may provide `Location` for the new resource and response content describing the outcome.

Likewise, a `POST /search` request can send search criteria while the response returns matching results. The search criteria payload **is not** a representation of every matched resource.

### 4.3. `PATCH` Is Not Synonymous with `PUT`

A `PATCH` request typically carries a **patch document** in a dedicated format such as `application/json-patch+json`: describing modifications to apply. It is **not by default a complete representation** of the resource after the update. You must inspect `Content-Type` and method semantics to interpret the content bytes.

### 4.4. `GET`: Requesting a Representation

Request:

```http
GET /books/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

A `200 OK` response with JSON can be the **currently selected representation**. If the client sends `Accept: text/html` and the server has an HTML variant, the same URI can return different representation data. Thus **a URL is not synonymous with a single fixed byte sequence**.

`GET` request content has no standardized general HTTP semantics. When analyzing `GET`, never assume a request body represents the resource's state.

## 5. Not Every Response Transfers Representation Data

Distinguish **contentless messages**, **0-byte content**, and **application-level empty representation data**:

| Situation | Response Content Bytes | Meaning |
| --- | --- | --- |
| `HEAD /books/7` → `200 OK` | **None** | Returns metadata for the corresponding `GET` response without sending representation data |
| Conditional `GET` → `304 Not Modified` | **None** | Does not re-send data; cache can reuse a matching stored representation |
| `DELETE /books/7` → `204 No Content` | **None** | Operation succeeded, no response content |
| `GET /books` → `200 OK`, `Content-Length: 0` | **0 bytes** | Response allows content, yet body has length 0; check API contract |
| `GET /books` → `200 OK`, body `[]` | **2 ASCII bytes** | A valid empty JSON array |
| `GET` with `Range` → `206 Partial Content` | **Partial data** | Server transfers a range of the selected representation per range rules |
| `GET /missing` → `404 Not Found` with error JSON | May exist | Error description content, not the originally requested representation |

### 5.1. `HEAD`: Representation Metadata Can Exist Even When Content Is Absent

```http
HEAD /books/7 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "book-7-v3"
Content-Length: 22

```

For a `HEAD` response, **do not read 22 bytes of JSON** after the empty line. `Content-Length: 22`, when validly sent, describes the content length that the corresponding `GET` response would carry. A server can send representation metadata **without sending representation data**.

### 5.2. `304`: Metadata for a Cached Representation, Not Fresh Data

```http
GET /books/7 HTTP/1.1
Host: api.example.test
If-None-Match: "book-7-v3"

```

```http
HTTP/1.1 304 Not Modified
ETag: "book-7-v3"
Cache-Control: max-age=120

```

A `304` response has no content. It **does not mean the resource contains 0 bytes**, nor can it be substituted by parsing empty JSON. The cache can reuse a matching stored representation after processing metadata per rules.

### 5.3. `206 Partial Content`: Message Content Is Only *Part* of a Representation

Suppose a resource's full representation has bytes `HelloWorld` (10 ASCII bytes). A client requests the first 5 bytes:

```http
GET /sample.txt HTTP/1.1
Host: files.example.test
Range: bytes=0-4

```

Response:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
Content-Range: bytes 0-4/10
Content-Length: 5

Hello
```

This is **5 bytes of content** in the current response, yet **not the entire 10-byte representation data**. `Content-Range` describes the returned range and the size of the complete representation. Never take `Content-Length: 5` to mean the target resource is only 5 bytes long.

If a representation uses content coding (like gzip), byte ranges apply to the correspondingly encoded representation data, not arbitrarily to the decompressed string. Multi-range responses also use `multipart/byteranges` with its own content structure.

### 5.4. `204` and Empty-Body `200` Are Not Synonymous

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

This `200` response has a 0-byte body and **no valid JSON document to parse**. Compare with:

```http
HTTP/1.1 204 No Content
ETag: "book-7-v4"

```

`204` specifies no response content. Under HTTP/1.1, **never send `Content-Length` in a `204` response**, not even `0`. Two responses may look identical in byte count after headers yet have different **status semantics**. JSON `[]`, `{}`, or `null` is still content **with bytes**, not a 0-length body.

## 6. Content Negotiation: One Resource, Many Representations

Content negotiation is the mechanism for selecting a representation based on capabilities, preferences, and policy. Fields like `Accept`, `Accept-Language`, or `Accept-Encoding` belong to the **request**; fields like `Content-Type`, `Content-Language`, and `Content-Encoding` describe the actual representation selected in the **response**.

Example:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

The server selects a JSON representation with matching metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v2"
Content-Length: 16

{"title":"HTTP"}
```

The JSON bytes above are **16 ASCII bytes**. Breakdown:

1. `/manual` identifies the **same target resource**.
2. `Accept` and `Accept-Language` state the client's **preferences**, not mandatory types/languages in every case.
3. `Content-Type` and `Content-Language` describe the **selected representation**.
4. `Vary: Accept, Accept-Language` informs caches which request fields influenced response selection; thus JSON/HTML or `vi`/`en` variants must be kept distinct on reuse.
5. `ETag` helps validate the specific variant; do not assume all representations of the same resource share the same ETag.

If the server lacks a matching representation and chooses to reject rather than serve an alternative, it can return `406 Not Acceptable`. A `406` response may carry content **explaining the error or available options**; that does not make such message content the representation the client requested.

### 6.1. Caches Store Representations, Not Just a URL and Body

To reuse a response for a later request, a cache must check not only the URI but also method, status, freshness, validators, and **the selecting fields listed by `Vary`**. For instance, it must not serve cached English JSON to a request asking for Vietnamese unless reuse conditions are satisfied.

A `304` response can update metadata on a cached representation; it transmits no new body. If a client mistakes `304` for an "empty representation," the cache can lose valid data.

## 7. Content Coding and Transfer Coding: Two Different Layers

This is a critical distinction between **representation data** and **message transport**:

- **`Content-Encoding: gzip`** indicates the **content coding of representation data**. The representation data is gzip-compressed; to read JSON or text, the recipient normally decodes content coding in the proper order.
- **`Transfer-Encoding: chunked`** in HTTP/1.1 is a **transfer coding**, governing how the message body is framed/transmitted on the wire. Chunk size lines, chunk CRLFs, and trailers are not JSON data or resource representation data.
- **`Content-Length`**, in applicable HTTP/1.1 messages, measures **transmitted body bytes after content coding**, not decompressed string length or visible character count. When using chunked framing in HTTP/1.1, do not send `Content-Length` on the same message.

Example of a chunked response whose actual representation data is `Wikipedia`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

The chunked body bytes in notation are:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
\r\n
```

After stripping the **transfer coding** layer, this example's representation data is simply the **9 ASCII bytes** `Wikipedia`. The `4`, `5`, `0`, and framing CRLFs do not belong to the representation data.

### 7.1. Thinking in Layer Order When Receiving Data

```mermaid
flowchart LR
    A["Receive HTTP/1.1 message body"] --> B["Strip transfer coding / chunk framing"]
    B --> C["Message content / representation data if applicable"]
    C --> D["Decode content coding (e.g., gzip)"]
    D --> E["Interpret per media type, e.g., JSON"]
```

This ordering highlights layer responsibilities without replacing specific rules for every transfer coding or representation. HTTP/2 and HTTP/3 use DATA frames/streams to delimit messages instead of HTTP/1.1 chunked encoding; HTTP/1.1-style `Transfer-Encoding: chunked` **is not used** in HTTP/2/3. Content codings like gzip still exist at the representation layer.

### 7.2. `Content-Type` Cannot Prove Content Validity

If a response declares `Content-Type: application/json` while its body is `not-json`, the HTTP client may have **read the complete message** per framing, yet the JSON parser still fails. That is a **representation/application content** issue, not automatically a message boundary error.

Conversely, if a response declares `Content-Length: 22` yet the connection drops after 15 bytes, the HTTP/1.1 message is **incomplete**, even if those 15 bytes happen to look like JSON. That is a transport/framing error and must be distinguished from a JSON syntax error.

## 8. How Do HTTP/1.1, HTTP/2, and HTTP/3 Differ at the Transport Layer?

| Comparison Point | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Control data | Textual request line / status line | Pseudo-headers such as `:method`, `:status` | Similar pseudo-headers |
| Header fields | `Name: value` lines, CRLF, empty line | HEADERS frame, HPACK compression | HEADERS frame, QPACK compression |
| How content is carried | Message body; framed via `Content-Length`, chunked, or other rules | DATA frames on a stream | DATA frames on a QUIC request stream |
| Determining end | Combination of method/status and framing rules | Stream termination such as `END_STREAM` | Request stream termination (FIN) |
| Representation semantics | Per RFC 9110 | **Same semantics** | **Same semantics** |

Do not look for `GET /x HTTP/1.1` lines in HTTP/2/3 or treat a single HTTP/2 DATA frame as an entire representation. Multiple frames can carry one message's payload; one representation can span multiple bytes/frames, or be omitted in `HEAD`/`304` responses.

When HTTPS is used, HTTP data is also protected by TLS (for HTTP/1.1/2) or QUIC/TLS (HTTP/3). DevTools typically reconstruct a readable view; that does not represent raw bytes directly visible on the wire.

## 9. Practical Inspection: What Does the Content Reflect?

Use this checklist whenever you encounter an HTTP message:

1. **Start with URI + method:** identify target resource and operation. `PUT`, `POST`, `GET`, and `PATCH` requests interpret input content differently.
2. **Read the response status:** `200` for `GET` differs from `200` for `POST`; `201`, `204`, `206`, `304`, and `4xx/5xx` alter content meaning.
3. **Check whether actual content exists:** did you receive all bytes after framing, or only metadata? Distinguish a 0-byte body from JSON `[]`/`null`.
4. **Look for representation metadata:** `Content-Type`, `Content-Language`, `Content-Encoding`, `Content-Location`; never confuse `Location` with `Content-Location`.
5. **Inspect representation selection:** `Accept`, `Accept-Language`, `Accept-Encoding`, `Vary`, and validators like `ETag`.
6. **Check data scope:** `200 GET` typically sends a representation; `206` may send only a byte range; `304` does not re-send the representation; error responses may send an error representation.
7. **Strip transport layers properly before parsing:** HTTP/1.1 chunk framing, gzip content coding, then media type; in HTTP/2/3, use frames/streams instead of chunked.
8. **Isolate errors:** missing bytes mean transport/framing; broken JSON means representation/application; `415` usually points to request media type; `406` points to response selection.

| Symptom | Easy Misconception | What to Check |
| --- | --- | --- |
| `HEAD` has `Content-Length: 22` | Server sent 22 bytes of content | `HEAD` only has metadata, no response body |
| `304` has no JSON | Resource became empty | Cache validators and stored representation |
| `206` sends 5 bytes | Resource is only 5 bytes long | `Content-Range` and full representation size |
| `200 GET` returns HTML instead of JSON | URI points to a "different file" | Content negotiation, `Accept`, `Content-Type`, `Vary` |
| `201 POST` returns JSON ID | That must be the full representation of the new order | `POST` semantics and API contract |
| `404` has HTML body | Target resource is an HTML error page | Error status and error-describing content |
| Gzip response wire size differs from decompressed size | `Content-Length` is wrong | `Content-Encoding` and byte counts at each layer |
| Client fails to parse JSON despite receiving all bytes | Must be a network error | `Content-Type` and actual content syntax |

### 9.1. Practice with `curl`

A few inspection commands (actual output depends on the server):

```bash
# View request/response using HTTP/1.1, including headers and content if any
curl --http1.1 -i -v -H "Accept: application/json" https://example.org/

# Fetch response headers only using HEAD semantics
curl --http1.1 -I https://example.org/

# Request a specific byte range of a resource supporting Range
curl --http1.1 -i -H "Range: bytes=0-4" https://example.org/
```

The address is illustrative; a server may ignore `Range` or not return JSON. Check the **actual response status** (e.g., `200` vs. `206`) before concluding data was sliced to that range. With HTTPS, `curl` output has already been decrypted/interpreted; it is not unencrypted data on the wire. When sharing logs, redact tokens, cookies, and sensitive info.

## 10. Self-Check

**Question 1.** Does a single URI always correspond to one exact fixed sequence of representation bytes?

**Answer:** No. A URI identifies a resource; the server may choose JSON/HTML, `vi`/`en`, different content codings, or state that changes over time.

**Question 2.** Must the content of `POST /orders` be a complete representation of the order after creation?

**Answer:** No. Content can be **input for an action**. The server may populate derived fields and the response may return only status/results.

**Question 3.** A `200 GET` response has `Content-Type: application/json` but a 0-byte body; is there a valid JSON document?

**Answer:** No. A 0-byte body is not a JSON document. Check the API contract and never assume JSON `null` or `[]`.

**Question 4.** A `HEAD` response has `Content-Length: 22`. How many response body bytes must the client read?

**Answer:** **0 bytes.** When valid, this field describes the content length of the corresponding `GET`, not data transmitted by `HEAD`.

**Question 5.** Is `304 Not Modified` a new 0-byte representation?

**Answer:** No. `304` transfers no representation content; caches may reuse a matching stored representation and refresh metadata.

**Question 6.** A `206` response has `Content-Range: bytes 0-4/10` and body `Hello`. How long is the represented resource?

**Answer:** The transferred range is **5 bytes**, while the full representation is described as **10 bytes** long, within that byte-range context.

**Question 7.** Do `Content-Encoding: gzip` and `Transfer-Encoding: chunked` serve the same purpose?

**Answer:** No. `gzip` is a content coding of representation data; `chunked` is HTTP/1.1 message transfer coding/framing. They belong to two different layers.

**Question 8.** Is a `404` response with `{"error":"not found"}` a representation of the resource the client wanted to read?

**Answer:** Not by default. It is response content describing an error; it is **not synonymous** with a representation of the requested target resource.

**Question 9.** Does a `Content-Location` field in a response mean the client must automatically call that URL like a redirect?

**Answer:** No. `Content-Location` is representation metadata, whereas redirects are determined by `3xx` status codes and `Location` in the appropriate context.

## Key Takeaways

- A **resource** is the target identified by a URI; a **representation** is metadata plus data reflecting resource state; **message content** is the bytes carried inside a specific request or response.
- Not all content is a full representation of the target resource: `POST` requests may carry processing input, error responses may only describe errors, and `206` responses carry only part of a representation.
- Representation metadata such as `Content-Type`, `Content-Language`, and `Content-Encoding` help interpret selected data; `Vary` and validators help caches distinguish and verify variants.
- `HEAD`, `204`, and `304` responses carry no content; that **does not mean** the resource is empty. A 0-byte body also differs from JSON `[]` or `null`.
- **Content coding is not transfer coding.** Properly separating framing, representation, and application semantics is required to analyze HTTP request–response exchanges accurately.

### Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §6.4 on message content and §8 on representation data/metadata; methods, statuses, and content negotiation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache reuse, `Vary`, freshness, and validation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message bodies, transfer coding, and framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): representing HTTP messages using frames and streams.
