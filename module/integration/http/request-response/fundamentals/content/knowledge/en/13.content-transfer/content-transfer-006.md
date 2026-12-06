# No-Content Response Rules and How to Read HEAD Metadata

## 1. Status and headers with no body: is that an error?

When learning HTTP, we often start with a familiar picture: the client sends a request, and the server returns a status code, headers, and a JSON body. However, **not every HTTP response carries content (a response content/body)**. Several responses are completely valid even when transmitting zero content bytes:

- `HEAD /v1/products/P-42`: the client wants the metadata corresponding to fetching the product **without receiving the representation body**.
- `204 No Content`: the operation succeeded and the server sends no content.
- `304 Not Modified`: the server confirms cache conditions and does not resend the stored representation.
- `100 Continue` or `103 Early Hints`: provisional informational responses with no content.
- `205 Reset Content`: the server asks the client to reset the document view/form while **generating no content**, yet body length must be delimited validly.

Example response for a `HEAD` request:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Cache-Control: private, max-age=30

```

**Do not try to read 28 more bytes after the empty line.** In the case above, `Content-Length: 28` may describe the length of the representation that a corresponding `GET` **would send**, not that `HEAD` sends a 28-byte body.

> **Rule to remember:** *Having metadata describing a representation* does not mean *the current response carries that representation*. The semantics of the **request method** and **status code** are evaluated before interpreting `Content-Length` or connection close.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, aiming to understand the HTTP request–response journey across URLs, methods, statuses, headers, bodies, versions, and connections; and to semantically interpret caching, redirects, content negotiation, and transport errors.

### What can you do after this lesson?

1. Determine whether an HTTP response is allowed to send a body or **must have no body**.
2. Read status, `Content-Type`, `Content-Length`, `ETag`, `Last-Modified`, `Cache-Control`, `Vary`, and `Content-Encoding` in a `HEAD` response.
3. Explain why `HEAD 200` differs from `GET 200`, `204` differs from `205`, and `304` differs from redirects.
4. Avoid mistakenly reading bytes of the next response as the current response's body in HTTP/1.1.
5. Distinguish an HTTP no-content response from a network error, a 0-byte body response, or an empty JSON body.
6. Practice with `curl`, Java 11+ `HttpClient`, and browser `fetch` to inspect metadata without downloading a body.

## 2. Three questions to separate when reading a response

Distinguish three layers:

| Question | Where does the answer come from? | Example |
|---|---|---|
| **What HTTP outcome did the server report?** | Status code | `200`, `204`, `304`, `404` |
| **What does metadata say about the resource or selected representation?** | Headers per each field's semantics | `ETag`, `Content-Type`, `Content-Length` |
| **Which content bytes does the current response actually transmit?** | Method/status and framing rules | `GET 200` has JSON; `HEAD 200` has zero content bytes |

A **resource** is an identified target, such as product `P-42`. A **representation** is a form expressing information about the resource, such as JSON or HTML. **Response content** is the content actually sent in the current response, if any.

Example:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"

{"id":"P-42","price":120000}
```

The JSON body in this example is **28 UTF-8 bytes** (all ASCII characters). For an ordinary `GET 200`, those 28 bytes are the response's actual body. For the corresponding `HEAD 200`, the metadata may describe the same representation yet **no body is sent**.

**Do not equate HTTP content with business data:** a response may succeed with no body while the application still updated state in the database. Conversely, `200 OK` with JSON containing `"status":"pending"` does not mean the business workflow has finished.

## 3. Quick matrix: which responses have no content?

| Request/status | Has response content? | How to recognize end in HTTP/1.1 | Notes |
|---|---|---|---|
| **Any response to `HEAD`** | **No** | Right after header section | Includes `200`, `404`, `500`; metadata may describe corresponding GET |
| **`1xx Informational`** | **No** | Right after header section | Final response may follow |
| **`204 No Content`** | **No** | Right after header section | Must not send `Content-Length` |
| **`304 Not Modified`** | **No** | Right after header section | May include CL with special meaning; reuses cache |
| **`2xx` for traditional `CONNECT`** | No HTTP response body | Switches to tunnel after headers | Subsequent bytes belong to tunnel |
| **`205 Reset Content`** | **Must not generate content** | Must signal 0-length body validly | Framing details differ from `204` |
| `GET 200` with `Content-Length: 0` | Can have a **0-byte body** | CL = 0 | Not the same as statuses/methods that forbid content |
| `GET 200` without CL/TE | May have content | Read until connection closes | Close-delimited response |
| `GET 200` with `Transfer-Encoding: chunked` | May have content | Last chunk and trailer end | Does not rely on connection close |
| `307 Temporary Redirect` | **May** have explanatory content | Standard framing | Not every 3xx lacks a body |

For HEAD, `1xx`, `204`, `304`, and successful CONNECT, **do not** run the default rule "missing CL/TE means read to EOF" before checking exceptions.

### Decision diagram

```mermaid
flowchart TD
    A["Receive headers and know method/status"] --> B{"Response for HEAD, or 1xx/204/304?"}
    B -- "Yes" --> C["No body; ends at empty line after headers"]
    B -- "No" --> D{"2xx response to H1 CONNECT?"}
    D -- "Yes" --> E["Switch to tunnel; do not read ordinary HTTP body"]
    D -- "No" --> F{"Status 205?"}
    F -- "Yes" --> G["No content; zero-length framing per H1 rules"]
    F -- "No" --> H{"Valid Transfer-Encoding present?"}
    H -- "Yes" --> I["Follow TE: chunked or corresponding rule"]
    H -- "No" --> J{"Valid Content-Length?"}
    J -- "Yes" --> K["Read exact N bytes"]
    J -- "No" --> L["Ordinary response ends via connection close"]
```

The diagram is for learning semantics and **does not replace a standard HTTP parser**. Invalid or conflicting framing cases must be rejected/handled per protocol rules, never "patched" by guessing body length.

## 4. What is HEAD? Asking for GET metadata without requesting the body

Per HTTP semantics, **HEAD** is identical to **GET** in its intent to retrieve information about the target resource, except the server **must not send response content** in the HEAD response. It is typically used when the client cares about metadata rather than representation bytes.

Example:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Last-Modified: Sat, 28 Nov 2026 10:00:00 GMT
Cache-Control: private, max-age=30
Vary: Accept

```

Reading each detail:

- **`HEAD`**: method in the request; the server sends no content even though status is `200`.
- **`200 OK`**: target processed successfully under HEAD. This **does not say** the response has a JSON body.
- **`Content-Type`**: metadata of the JSON representation that a corresponding GET response could return.
- **`Content-Length: 28`**: valid when matching the byte length a corresponding GET could have sent; **not the number of bytes following the HEAD response**.
- **`ETag` and `Last-Modified`**: version validators/metadata aiding caching and conditional requests.
- **`Cache-Control` and `Vary`**: caching policy and variant selection.

### HEAD is safe and idempotent

HEAD belongs to the **safe** and **idempotent** methods in HTTP semantics. That means the client requests no resource state change and repeating the same request has the same intended effect.

That **does not** forbid the server from writing access logs, recording metrics, or updating operational counters. Safe is not a claim that "the server writes absolutely zero data anywhere."

### HEAD applies to a resource, not "just checking whether the server is alive"

`HEAD /v1/products/P-42` queries metadata of a **specific resource**. For system health checks, an API may expose a dedicated health endpoint with its own status/readiness contract; HEAD on a business resource may require authentication, return `404`, or incur cost to compute metadata.

## 5. GET and HEAD on the same URI: exact comparison

Pick the same URI, same `Accept` headers, and at the same resource version:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Vary: Accept

{"id":"P-42","price":120000}
```

Whereas when sending HEAD:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Vary: Accept

```

| Comparison point | GET | HEAD |
|---|---|---|
| Target resource | `/v1/products/P-42` | Same resource |
| Method | `GET` | `HEAD` |
| Example status | `200 OK` | `200 OK` |
| `Content-Type` | Describes body sent this turn | Describes selected representation of corresponding GET |
| `Content-Length: 28` | Exact 28 content bytes per H1 framing | Hypothetical GET length metadata, **do not read 28 bytes** |
| `ETag` | Validator of selected representation | Can provide the same validator |
| Response body | 28-byte JSON | **Zero content bytes** |
| Purpose | Retrieve representation | Inspect metadata without downloading representation |

**Important note:** "same URI" is not enough to guarantee two responses have identical metadata. Clients must account for **content negotiation**, authentication, cookies, caching, resource state, and timing. Even without variants, the resource can change between two requests.

## 6. Must HEAD return the exact same headers as GET?

In principle, the server should send **the same header fields** that a corresponding GET would send, yet the server may **omit certain fields that are only determined when generating content**. For instance, when streaming a dynamic report, the server might not know the JSON/CSV size upfront to populate `Content-Length` in HEAD.

Therefore:

| What does HEAD return? | How to interpret it |
|---|---|
| `Content-Type: application/json` | Server provides expected media type of selected representation |
| `ETag: "p42-v7"` | Validator available for representation in that selection context |
| `Content-Length: 28` | When validly sent, the byte length a corresponding GET **would have** sent |
| **No `Content-Length`** | **Size unknown from HEAD**; must not infer 0 |
| **No `ETag`** | No ETag validator in this response; do not invent a version tag |
| Different `Cache-Control` per runtime conditions | Must use received metadata per contract, not copy blindly from an old call |

**HEAD does not promise "free" delivery.** The server may still need to query a database, evaluate authorization, select variants, or compute metadata. If the server would have to render the full content just to compute a field, it may omit fields only known upon content generation per allowed rules.

### Level of certainty

HEAD is a **source of metadata for decision-making**, not a snapshot permanently locking the resource. After HEAD reports 28 bytes, a subsequent GET might receive 34 bytes because the price or encoding changed. When consistency is needed, use appropriate validators and conditional requests.

## 7. `Content-Length` in HEAD: the most critical case

This causes many bugs in custom parsers: seeing `Content-Length: N` and attempting to read N bytes after HEAD headers.

Correct rules:

1. **A HEAD response has no content.**
2. The server **may only send `Content-Length` in a HEAD response** if the value equals the number of content octets that a **corresponding GET** would have sent.
3. The presence of the field **does not turn HEAD into a response with a body**.
4. The server may omit CL when it does not know the exact length, rather than guessing or setting `0`.

HEAD example with Vietnamese content metadata:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Length: 34

```

The number 34 could match the UTF-8 GET body:

```json
{"id":"P-42","name":"Sổ tay A5"}
```

This compact JSON is **34 UTF-8 bytes** because the character `ổ` occupies 3 bytes. It has 32 UTF-16 code units, not 34 plain characters. **Even so, the HEAD response above sends none of that JSON.**

### `Content-Length: 0` must also be read accurately

| Response | Interpretation of `Content-Length: 0` |
|---|---|
| `GET 200` | Body per CL has **0 bytes** |
| `HEAD 200` | When valid, corresponding GET could send **0 bytes**; HEAD still has no body |
| `205 Reset Content` | A valid way to indicate a **zero-length body** |
| `204 No Content` | **Must not send** Content-Length |
| `304 Not Modified` | If sent, CL must match content length of corresponding `200 OK`, not length of a `304` body |

**Do not "fix" HEAD to always send `Content-Length: 0` just because HEAD has no body.** Doing so can misrepresent the metadata of GET.

## 8. Metadata headers worth knowing when reading HEAD

| Header | What does HEAD reveal? | Limitation notes |
|---|---|---|
| `Content-Type` | Media type of selected representation | Does not guarantee a body will actually follow on a later GET |
| `Content-Length` | Content size of corresponding GET, **if valid and present** | Counts **bytes**, not Unicode code points |
| `Content-Encoding` | Content coding of representation, e.g., `gzip` | CL if present refers to **encoded** bytes, not decompressed text length |
| `Content-Language` | Language of the representation | Distinct from request's `Accept-Language` |
| `ETag` | Validator for selected representation | Not all servers provide it; weak/strong semantics differ |
| `Last-Modified` | Modification timestamp per server | Precision and meaning depend on data source |
| `Cache-Control` | Caching policy | `no-cache` differs from `no-store` |
| `Expires` | Freshness expiration per HTTP caching rules | May combine with Cache-Control |
| `Vary` | Request headers influencing representation selection | Must compare matching variants |
| `Accept-Ranges` | Hint that server supports range requests | Does not prove every Range will succeed |
| `Content-Disposition` | Suggested filename or display handling on download | Does not replace access control or file validation |
| `Content-Location` | URI associated with the selected representation | Distinct from `Location` in redirect/creation |
| `Date` | Time the HTTP response was generated per rules | Not automatically resource update time |
| `Location` | URI in redirect or resource-creation responses | Must read **accompanying status** |
| `WWW-Authenticate` | Authentication challenge on `401` | HEAD may also require authentication |

### Do not confuse `Content-Language` with `Accept-Language`

- `Accept-Language: vi` in request: client **prefers** Vietnamese representation.
- `Content-Language: vi` in response: server states the language of the selected representation.
- `Vary: Accept-Language`: cache must distinguish selected representations based on that request header.

### Do not confuse `Content-Encoding` with `Transfer-Encoding`

`Content-Encoding: gzip` says the selected representation was encoded/compressed using a content coding. It is **not** a sign that a HEAD response is transmitting gzip bytes. HTTP/1.1 `Transfer-Encoding: chunked` is transfer coding/framing; it belongs to the message-transmission layer, not JSON formatting.

## 9. HEAD and content negotiation: same resource, multiple representations

Suppose resource `/v1/products/P-42` can return Vietnamese JSON or English HTML.

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip

```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
ETag: "p42-vi-json-gzip-v7"
Vary: Accept, Accept-Language, Accept-Encoding
Cache-Control: private, max-age=30

```

**There is no CL in the example** because the server did not supply a verified length; nor is there a body. If the server knew the exact length of the **gzip content bytes** a corresponding GET would return, it could send CL with that exact value.

Compare another request:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: text/html
Accept-Language: en

```

It could receive completely different metadata: `Content-Type: text/html`, a different ETag, a different CL or no CL. Therefore, never use the size of the gzip JSON variant to allocate memory or validate length for HTML.

**Two easily confused statuses:**

- `406 Not Acceptable`: server cannot produce a response matching the formats the client accepts under policy.
- `415 Unsupported Media Type`: server does not support the media type of the **request content** being sent; HEAD typically has no request content.

In both cases, if the response is for HEAD, there is **no response body**, even for 4xx statuses.

## 10. HEAD can return errors or redirects, still with no body

HEAD does not only receive `200 OK`. An API may return:

| Response to HEAD | Possible interpretation | Has a body? |
|---|---|---|
| `200 OK` | Resource and conditions allow fetching metadata | **No** |
| `301 Moved Permanently` | Resource moved per `Location` info | **No** |
| `307 Temporary Redirect` | Another temporary address exists | **No** |
| `304 Not Modified` | Conditional HEAD matched validator | **No** |
| `401 Unauthorized` | Valid credentials/challenge needed | **No** |
| `403 Forbidden` | Access permission denied | **No** |
| `404 Not Found` | Target not found per response policy | **No** |
| `405 Method Not Allowed` | HEAD method rejected per policy/resource | **No** |
| `429 Too Many Requests` | Rate limited | **No** |
| `500 Internal Server Error` | Server encountered processing error | **No** |

**Why doesn't a `404` to HEAD carry a JSON error body?** Because HEAD must never have response content **for any status**, not just 2xx. The server can supply error metadata such as `WWW-Authenticate`, `Allow`, or `Retry-After` when appropriate, yet the body must be absent.

### Is HEAD always cheaper than GET?

No. The server typically saves the cost of **transmitting** a body and may skip building the body, yet computing metadata can still require querying data. Do not assume HEAD is a "cheap" health check or use it to scan millions of resources if the API has rate limits.

## 11. `1xx Informational`: no body, another response may follow

`1xx` statuses convey provisional information within the same HTTP exchange. Example:

```http
HTTP/1.1 100 Continue

```

When a client sends a request with `Expect: 100-continue`, the server may return `100 Continue` before the client sends request content under the appropriate mechanism. Afterward comes the **final response**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST headers + Expect: 100-continue
    S-->>C: 100 Continue (no body)
    C->>S: Request content
    S-->>C: 201 Created + representation if any
```

Another example is `103 Early Hints`: the server can provide early header hints such as `Link` so the client can begin preparing resources before the final response arrives.

| Status | Meaning | Current body |
|---|---|---|
| `100 Continue` | May proceed with sending request content per matching mechanism | No |
| `101 Switching Protocols` | Switch protocol per H1 request/agreement | No HTTP response content; subsequent data belongs to the new protocol |
| `103 Early Hints` | Preliminary hints before final response | No |

**Typical parser bug:** encountering `100 Continue` and waiting until EOF for a body; in reality the `1xx` message ended after headers, and the reader moves on to process the next response.

## 12. `204 No Content`: success, yet sends no body

An API can process an update successfully without returning JSON:

```http
PATCH /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Content-Type: application/json
If-Match: "o501-v3"
Content-Length: 18

{"note":"Da nhan"}
```

Example response:

```http
HTTP/1.1 204 No Content
ETag: "o501-v4"
Cache-Control: no-store

```

**`204` has no response content**; consumers do not need a JSON body like `{"success":true}` to confirm a successful HTTP status.

### Which fields must not be sent?

In a `204` response, the server **must not send `Content-Length`** and **must not send `Transfer-Encoding`**. The response completes at the empty line after headers. `ETag` and other relevant metadata can still be meaningful, such as the validator of the post-update state.

### Comparing empty 200 with 204

```http
HTTP/1.1 200 OK
Content-Length: 0

```

This is a **`200` with a 0-byte body** per framing. It is not `204`. Neither carries content bytes in the example, yet **status semantics differ**.

| Response | Is `Content-Length: 0` allowed? | Content |
|---|---|---|
| `200 OK` | Yes, when appropriate | Has a 0-byte body |
| `204 No Content` | **No** | Must not have response content |
| `205 Reset Content` | **Yes**, this is one way to express zero-length | Must not generate content |

**Do not return `204` and append `null` or `{}`:** `null` is 4 bytes of JSON and `{}` is 2 bytes of JSON, **not no body**.

## 13. `205 Reset Content`: also no content, yet framing differs

`205 Reset Content` indicates the server fulfilled the request and expects the client to **reset the document view** (e.g., clear a form back to its initial state). Per HTTP semantics, the server **must not generate response content** for `205`.

However, **do not equate `205`'s framing with `204`**:

```http
HTTP/1.1 205 Reset Content
Content-Length: 0
Cache-Control: no-store

```

This is an explicit way to express zero-length content in HTTP/1.1.

Valid ways to delimit an empty body in `205` include:

1. Sending `Content-Length: 0`.
2. Using `Transfer-Encoding: chunked` with **a single zero-length last chunk** and valid termination.
3. Closing the connection immediately after the empty line ending the header section.

Option 1 is usually easiest to read in examples. With `204`, `Content-Length` is **forbidden**.

| Status | Suggested business meaning | Body rule |
|---|---|---|
| `204 No Content` | Succeeded, no content to send | Ends immediately after headers; no CL/TE |
| `205 Reset Content` | Succeeded and requests view reset | Generates no content; **must delimit 0 length** |

**Note:** many browsers/UI frameworks do not automatically reset a form just because fetch returns `205`; the application must implement that behavior based on its UI convention.

## 14. `304 Not Modified`: cache validation, not empty JSON

The client already cached a representation of the product with an ETag:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v7"
Cache-Control: private, max-age=30

{"id":"P-42","price":120000}
```

When wanting to revalidate:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-v7"

```

If the selected representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: private, max-age=30

```

**`304` has no response content.** A receiver holding a matching stored representation can reuse the body from the prior `200`, while updating cache metadata per rules. **`304` is not a `302/307` redirect** and does not ask to switch URIs.

### What if there is no cached copy yet?

A `304` response **does not provide a body to render the product** if the client/cache no longer holds the corresponding representation. Client-side contracts must handle this case, usually by fetching the representation unconditionally or relying on the browser's managed HTTP cache.

### Can `304` send `Content-Length`?

**Yes, yet only under strict conditions:** if the server sends `Content-Length` in `304`, the value must equal the content length that a corresponding `200 OK` would have sent. It does **not** mean `304`'s body is that many bytes long.

Semantically valid example:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Content-Length: 28

```

When reading the response above, the client **ends immediately after headers**. If it waits for 28 bytes, bytes from the next response could be mistaken for a body, leading to desynchronization on the HTTP/1.1 connection.

## 15. HEAD can also be called conditionally

Because HEAD shares much of GET's retrieval semantics, clients can send conditional headers:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-v7"

```

If the precondition matches an unchanged representation, the server can return `304 Not Modified`; the response still **has no body**. If changed, the server can return `200 OK` with updated metadata and **still no body because the method is HEAD**.

### Distinguishing `If-None-Match` and `If-Match`

| Condition | Common purpose | Outcome to know |
|---|---|---|
| `If-None-Match: "p42-v7"` on GET/HEAD | Avoid fetching representation if unchanged | May receive `304` |
| `If-Match: "p42-v7"` on PUT/PATCH | Prevent overwriting when validator changed | Failed precondition usually `412 Precondition Failed` |
| `If-Modified-Since` on GET/HEAD | Validate by modification time | May receive `304` per rules |

**ETag is not a timestamp.** It is a validator of the selected representation, which may be strong or weak. Weak ETags have different comparison rules, and a HEAD response does not turn an ETag into a guarantee that the resource stays unchanged across later calls.

### Does HEAD replace a GET when content is needed?

No. HEAD only provides metadata; if product JSON is needed, the application must still use GET, or use a representation already held in cache. HEAD + GET can even **cost an extra round trip** compared to GET alone; pick HEAD when the question truly concerns metadata.

## 16. Redirects: HEAD has no body even with 3xx status

Suppose:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

The server responds:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v2/products/P-42
Cache-Control: max-age=3600

```

This response **has no body** because the request is HEAD. `Location` indicates the redirect URI; if the client follows the redirect, it must apply the status semantics and client policy.

| Status | General redirect semantics | Note when original request is HEAD |
|---|---|---|
| `301 Moved Permanently` | Permanent move | Auto-follow behavior depends on client; expects no body |
| `302 Found` | Temporary move | Per client rules/contract, HEAD response still has no body |
| `303 See Other` | View another resource | HEAD may stay HEAD where permitted; do not assume a GET body appears inside the redirect response itself |
| `307 Temporary Redirect` | Temporary move, preserve method when following | HEAD stays HEAD |
| `308 Permanent Redirect` | Permanent move, preserve method when following | HEAD stays HEAD |
| `304 Not Modified` | **Not a redirect** | Cache validation, no body |

**Do not equate the `Location` header with a redirect in every response.** `201 Created` can also use `Location` to point to a newly created resource; status decides semantics.

When redirecting to a new origin, do not send sensitive credentials arbitrarily. HEAD sends no content yet **can still contain Authorization/Cookie**; protect credentials and check CORS if called from a browser.

## 17. Successful CONNECT: no HTTP body, yet subsequent bytes still exist

In traditional HTTP/1.1, a client may ask a proxy to open a tunnel:

```http
CONNECT example.org:443 HTTP/1.1
Host: example.org:443

```

The proxy accepts:

```http
HTTP/1.1 200 Connection Established

```

After the empty line, the connection switches to a **tunnel**. Subsequent bytes **are not the body of the `200` HTTP response**, but belong to the tunneled communication stream.

In a successful `2xx` response to CONNECT, the server **must not send `Content-Length` or `Transfer-Encoding`** per HTTP/1.1 rules. If present, the client must not let them control how tunnel data is read.

**This is a special case:** "no HTTP response content" **does not mean no more bytes remain on the socket**. You must recognize the protocol state switched to a tunnel.

HTTP/2 and HTTP/3 have per-stream CONNECT mechanisms; TCP tunnel reading from HTTP/1.1 must not be mechanically applied to those versions.

## 18. Framing precedence in HTTP/1.1: exceptions must be evaluated first

An ordinary HTTP/1.1 response can use `Content-Length`, `Transfer-Encoding: chunked`, or in some cases **connection close** to mark body end. However, the parser needs to know the request method and status **before** counting bytes.

```mermaid
flowchart TD
    A["HTTP/1.1 parser reads request method, response status, and headers"] --> B{"HEAD or 1xx, 204, 304?"}
    B -- "Yes" --> C["Response ends right at empty line after headers"]
    B -- "No" --> D{"2xx for CONNECT?"}
    D -- "Yes" --> E["Bytes from here are tunnel, not HTTP response content"]
    D -- "No" --> F{"Transfer-Encoding present?"}
    F -- "Yes" --> G{"Final coding is chunked?"}
    G -- "Yes" --> H["Read until last chunk + trailer end"]
    G -- "No: response" --> I["Close-delimited response"]
    F -- "No" --> J{"Valid Content-Length?"}
    J -- "Yes" --> K["Read exact N bytes"]
    J -- "No field" --> L["Ordinary response: close-delimited"]
    J -- "Invalid/conflicting field" --> M["Framing error; do not guess bytes"]
```

Note on `205`: this status must not generate content, yet **must signal zero-length properly**, such as CL=0. You cannot emit content and expect the client to ignore it while still treating the response as valid.

### Example: HEAD with CL where the next response starts immediately

Suppose an HTTP/1.1 connection is used for two sequential exchanges and the client side knows the corresponding methods:

```text
Response for HEAD:
HTTP/1.1 200 OK\r\n
Content-Length: 28\r\n
\r\n

Response for next GET:
HTTP/1.1 200 OK\r\n
Content-Length: 5\r\n
\r\n
hello
```

This is **escaped notation** to make boundaries visible, not a literal raw packet capture. The HEAD parser must **stop immediately after the empty line**, never reading 28 bytes of the subsequent GET response. Then the GET parser reads the 5 bytes `hello`.

If a parser tries to read 28 bytes per HEAD's CL, it can swallow the status line/headers of the next response and **desynchronize the request–response queue** on the connection. In real systems, use standard HTTP client/server parsers rather than writing a read loop based on CL alone.

## 19. HTTP/2 and HTTP/3: without content, streams still have an explicit end

HTTP/2 and HTTP/3 preserve `HEAD`, `204`, `205`, `304`, caching, and validator semantics, yet use **frame/stream framing** instead of textual request/status lines and chunked.

| Question | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Expressing method/status | Textual request/status line | Pseudo-headers like `:method`, `:status` | Similar pseudo-headers |
| Carrying content | Byte stream per CL/TE/close rules | DATA frames on HTTP/2 stream | DATA frames in QUIC request stream |
| No-body HEAD response | Ends at headers | HEADERS with appropriate `END_STREAM` signal | Header section then valid QUIC stream end |
| Can HEAD `Content-Length` describe GET? | Yes | Yes | Yes |
| Uses `Transfer-Encoding: chunked`? | Yes for applicable messages, **not** to create HEAD body | **No** | **No** |
| Close whole connection to signal HEAD done? | **No**, headers determine completion | **No** | **No** |

HTTP/2 HEAD diagram:

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS :method=HEAD, :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-length=28, etag="p42-v7", END_STREAM
    Note over C: No DATA; response is complete
    Note over C,S: TCP connection can continue serving other streams
```

**HTTP/2 `END_STREAM` is not closing the TCP connection.** One connection can carry many concurrent streams; HEAD finishes one stream while other streams keep running.

HTTP/3 uses QUIC streams with HTTP/3 frames and valid stream termination, **without emitting HTTP/1.1 chunk size `0`**. When a stream resets or the connection fails, the client must distinguish valid termination from failure; never treat missing DATA as an error if the method/status has no content in the first place.

### CL metadata on H2/H3

`Content-Length` can appear on H2/H3 and must follow method/status-specific semantics. For HEAD, the value can describe a hypothetical GET, **not a requirement for a DATA frame carrying N bytes**.

## 20. HEAD and HTTP caching: updating metadata does not mean downloading a new body

An HTTP cache may hold a stored GET response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-v7"
Cache-Control: private, max-age=30
Content-Length: 28

{"id":"P-42","price":120000}
```

HEAD to the same selected representation may receive updated metadata, for example:

```http
HTTP/1.1 200 OK
ETag: "p42-v7"
Cache-Control: private, max-age=60
Content-Length: 28

```

Under HTTP caching rules, a cache may **use a HEAD response to update the metadata of a stored GET response**, or mark the stored entry as needing revalidation when validators/lengths no longer match. However, **HEAD supplies no new body** to replace GET's bytes.

### Why is HEAD sometimes useful?

- Checking a file/resource validator without downloading the whole content.
- Checking media type or size hints before deciding to download.
- Obtaining fresh metadata in certain cache-synchronization workflows.
- Checking `Last-Modified`/`ETag` to decide whether a fresh GET is needed.

### Why shouldn't HEAD be called before every GET?

1. It can add round trips: HEAD then GET.
2. HEAD might omit `Content-Length`/ETag if unknown to the server.
3. The resource could change between HEAD and GET.
4. Caches/browsers may already optimize GET via freshness or conditional GET.
5. Servers may apply different middleware or a `405` policy; clients must respect the contract.

**HEAD does not replace `If-None-Match` with GET when the goal is "fetch body if changed."** Conditional GET expresses that goal directly: receive `304` if unchanged, or `200` with the new representation if changed.

## 21. Using HEAD to check file size: knowing when the number is trustworthy

A file download example:

```http
HEAD /v1/files/F-42/download HTTP/1.1
Host: api.shop.example
Accept: application/pdf

```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Length: 1048576
Accept-Ranges: bytes
ETag: "report-f42-v3"
Cache-Control: private, no-cache

```

`1048576` is the **byte count** of content a corresponding GET would have sent for the selected variant. No PDF data is downloaded in this HEAD response.

### What can the metadata be used for?

- Showing an **estimated download size**, when the header is present and trustworthy in context.
- Deciding whether to download on cellular or wait for Wi-Fi.
- Saving ETag to coordinate conditional GET or range downloads.
- Checking `Accept-Ranges` as information about range support, **not a guarantee that every Range will succeed**.

### Invalid assumptions

| Assumption | Why it is unreliable |
|---|---|
| "HEAD without Content-Length means the file is 0 bytes." | Server might not know upfront or omitted the field |
| "HEAD's Content-Length equals the raw file size on disk." | Representation may be transformed/compressed or server selected a variant |
| "HEAD returned 1 MiB so the subsequent GET will definitely be 1 MiB." | Resource can change or content negotiation may differ |
| "HEAD has Accept-Ranges so GET Range will definitely return 206." | May be ignored/inapplicable under specific conditions |
| "Sending Range with HEAD returns the first 100 bytes." | Range is evaluated for **GET**; servers must ignore Range on other methods per rules |

When actually resuming downloads, check `206 Partial Content`, `Content-Range`, validators, and actual received bytes; never use HEAD alone as proof a download completed.

## 22. CORS and header reading permissions in the browser

A web page calling a cross-origin API with `fetch({method:"HEAD"})` is still governed by **CORS**, authentication, and access rules. HEAD is a CORS-safelisted method, yet **custom request headers** or other conditions can still trigger a preflight.

Regarding ability to read response metadata, distinguish:

- **Headers in the Network panel:** the browser can show received headers.
- **Headers JavaScript is allowed to read:** restricted by CORS for cross-origin responses.
- **CORS-safelisted response headers:** certain headers like `Content-Type`, `Content-Length`, and `Cache-Control` are generally accessible per rules.
- **ETag:** normally requires the server to send `Access-Control-Expose-Headers: ETag` so cross-origin JavaScript can read it; with credentials there are additional CORS rules.

**Never substitute HEAD for CORS.** HEAD has no response content, yet URLs, credentials, headers, and statuses remain protected by origin policy and API contracts.

## 23. JavaScript: inspecting metadata with HEAD without calling `response.json()`

In the browser:

```javascript
async function inspectProductMetadata() {
  const response = await fetch("/v1/products/P-42", {
    method: "HEAD",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    // For instance, HEAD 404 also has no JSON error body to read.
    throw new Error("HEAD failed: HTTP " + response.status);
  }

  const result = {
    status: response.status,
    contentType: response.headers.get("Content-Type"),
    contentLength: response.headers.get("Content-Length"),
    etag: response.headers.get("ETag"),
    lastModified: response.headers.get("Last-Modified"),
    cacheControl: response.headers.get("Cache-Control")
  };

  console.log(result);
  return result;
}
```

**Notes:**

1. `response.headers.get(...)` can return `null` when a field is absent or not CORS-exposed. `null` does not mean size 0.
2. `Content-Length` is read as a **string**, not a number; validate format/bounds when converting. For very large sizes, avoid precision loss when coercing directly to `Number`.
3. HEAD has no body; **never call `await response.json()`**. Parsing typically fails on an empty body.
4. `fetch()` does not automatically reject on `404`/`500` responses; check status explicitly. DNS/TLS/connection errors can cause the Promise to reject before any `Response` exists.
5. Browsers may handle redirects and caching automatically; one `fetch` call does not necessarily map to a single HTTP message on the wire.

### Trap with no-content responses in a shared JSON client

An API helper is sometimes written like this:

```javascript
async function badRequest(url) {
  const response = await fetch(url);
  return await response.json(); // Can fail on 204/205 or empty bodies
}
```

Replace it by checking **status and method first**, and only then deciding to parse:

```javascript
async function readJsonWhenPresent(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const response = await fetch(url, options);

  if (method === "HEAD") {
    if (!response.ok) throw new Error("HTTP " + response.status);
    return { status: response.status, headers: response.headers };
  }
  if (response.status === 204 || response.status === 205) {
    return null; // API succeeded with no content
  }
  if (response.status === 304) {
    return { notModified: true }; // Requires separate cached representation
  }
  if (!response.ok) throw new Error("HTTP " + response.status);

  const type = response.headers.get("Content-Type") || "";
  if (!type.includes("application/json")) {
    throw new Error("Response is not JSON per contract");
  }
  return await response.json();
}
```

The code above is only a **branching pattern**, not a comprehensive production client: `304` is often already handled by the browser HTTP cache at a lower layer; applications need proper representation storage contracts, authentication, error schemas, and timeouts. Never turn `304` into a placeholder data object without an accompanying cache.

## 24. Java HttpClient: sending HEAD and reading headers without downloading the body

Java 11+ uses `java.net.http.HttpClient`, which can create a HEAD request with `method("HEAD", BodyPublishers.noBody())`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HeadMetadataClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest head = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8092/product"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .method("HEAD", HttpRequest.BodyPublishers.noBody())
            .build();

        HttpResponse<Void> response = client.send(
            head, HttpResponse.BodyHandlers.discarding());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Content-Length: " +
            response.headers().firstValue("Content-Length").orElse("(none)"));
        System.out.println("ETag: " +
            response.headers().firstValue("ETag").orElse("(none)"));
        // No JSON body in HEAD response to deserialize.
    }
}
```

Here, `BodyHandlers.discarding()` explicitly shows the program only needs metadata. On a standard HTTP stack, status/headers are read per HEAD semantics without trying to consume content from a hypothetical CL.

**Never force `Content-Length: 0` on HEAD in client code.** That field is **response metadata** determined by the server; an ordinary HEAD request has no request content.

### Comparing with GET in Java

```java
HttpRequest get = HttpRequest.newBuilder()
    .uri(URI.create("http://127.0.0.1:8092/product"))
    .GET()
    .build();

HttpResponse<String> getResponse = client.send(
    get, HttpResponse.BodyHandlers.ofString());

System.out.println(getResponse.statusCode());
System.out.println(getResponse.body());
```

This snippet assumes **the same scope where `client` already exists**. GET can carry a JSON body, while HEAD does not. Upon seeing `404`/`500`, Java HttpClient usually still returns an `HttpResponse` containing that status; network/DNS/TLS/timeout failures may throw exceptions.

## 25. Java loopback server: comparing HEAD and GET on the same URI

To verify over HTTP/1.1 without using external endpoints, the following Java example listens only on `127.0.0.1:8092`, returns identical metadata for GET/HEAD, and **writes JSON bytes only when the method is GET**.

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class HeadGetDemoServer {
    public static void main(String[] args) throws Exception {
        byte[] json = "{\"id\":\"P-42\",\"price\":120000}"
            .getBytes(StandardCharsets.UTF_8);

        try (ServerSocket server = new ServerSocket(
                8092, 20, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("http://127.0.0.1:8092/product");
            while (true) { // Stop with Ctrl+C in test environment
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(5000);
                    BufferedReader reader = new BufferedReader(
                        new InputStreamReader(
                            socket.getInputStream(), StandardCharsets.US_ASCII));

                    String requestLine = reader.readLine();
                    if (requestLine == null) continue;

                    String headerLine;
                    int headerLines = 0;
                    while ((headerLine = reader.readLine()) != null &&
                            !headerLine.isEmpty()) {
                        if (++headerLines > 100) {
                            throw new IllegalStateException("Too many headers");
                        }
                    }
                    if (headerLine == null) continue;

                    boolean head = requestLine.startsWith("HEAD /product ");
                    boolean get = requestLine.startsWith("GET /product ");
                    OutputStream out = socket.getOutputStream();

                    if (!head && !get) {
                        out.write(("HTTP/1.1 405 Method Not Allowed\r\n" +
                            "Allow: GET, HEAD\r\n" +
                            "Content-Length: 0\r\n" +
                            "Connection: close\r\n\r\n")
                            .getBytes(StandardCharsets.US_ASCII));
                        out.flush();
                        continue;
                    }

                    String headers =
                        "HTTP/1.1 200 OK\r\n" +
                        "Content-Type: application/json; charset=utf-8\r\n" +
                        "Content-Length: " + json.length + "\r\n" +
                        "ETag: \"p42-v7\"\r\n" +
                        "Cache-Control: no-store\r\n" +
                        "Connection: close\r\n" +
                        "\r\n";
                    out.write(headers.getBytes(StandardCharsets.US_ASCII));
                    if (get) out.write(json); // HEAD must never write body
                    out.flush();
                }
            }
        }
    }
}
```

**The example is solely for learning**, not a production HTTP server: request-line/header parsing is simplified, lacking authentication, request body handling, concurrency, TLS, full limits, or graceful shutdown. The server closes each connection right after the response to keep observation simple; **that does not change the rule that HEAD has no content**.

### What to observe

- GET `/product` returns a **28-byte** JSON body, because the `json` array is exact 28 UTF-8 bytes long.
- HEAD `/product` returns `Content-Length: 28` yet **emits zero body bytes**.
- The `Connection: close` header appears in both GET and HEAD; HEAD does not wait for EOF to know body boundaries because of it.
- Other methods return `405` and `Content-Length: 0`; this is not a HEAD response and does not fall under status-mandated no-content exceptions.

## 26. Practice with curl: viewing status, headers, and body

Save the server as `HeadGetDemoServer.java`, compile and run with the JDK in a **dedicated test environment**:

```bash
javac HeadGetDemoServer.java
java HeadGetDemoServer
```

Then open another terminal:

```bash
# HEAD: fetch headers only
curl --http1.1 -I http://127.0.0.1:8092/product

# GET: headers plus JSON body
curl --http1.1 -i http://127.0.0.1:8092/product

# Inspect exchange and connection verbosely
curl --http1.1 -v -I http://127.0.0.1:8092/product
```

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. To invoke the real curl binary, use:

```powershell
curl.exe --http1.1 -I http://127.0.0.1:8092/product
curl.exe --http1.1 -i http://127.0.0.1:8092/product
```

### Why use `-I` instead of `-X HEAD`?

`curl -I`/`--head` **selects curl's HEAD behavior**, including knowing the response has no content. `-X HEAD` merely forces the method name; it does not necessarily trigger all corresponding tool behaviors and can make response handling awkward. When studying HEAD, **use `-I`**.

### Do not trust terminal byte counts as body length

With GET, `curl -i` output includes **response headers + body**; total characters printed on screen are not just content. With HEAD, the terminal displays headers and **no JSON**. With `Content-Encoding: gzip` or HTTP/2–3, how the tool displays content may already reflect decoding.

The domain `api.shop.example` in theoretical examples is only a documentation placeholder, not a real server; localhost is chosen here for safe practice. Never expose secrets/tokens in `curl -v` logs.

## 27. Common programming mistakes and fixes

| Mistake | Consequence | Fix |
|---|---|---|
| On HEAD, reading body per `Content-Length: N` | Waits forever or swallows next response | HEAD ends at headers |
| HEAD missing CL treated as 0-byte file | Wrong size estimate, wrong allocation | Treat CL as optional metadata |
| HEAD sets CL=0 because "HEAD body is empty" | Can misreport corresponding GET size | Only send CL matching hypothetical GET |
| `204` includes `Content-Length: 0` | Violates HTTP rules | Do not send CL/TE in `204` |
| `204` includes JSON `{}` | Sends content where forbidden | Send only status and appropriate metadata |
| `205` omits zero-length framing while keeping H1 connection open | Parser may wait improperly for end | Use CL=0, zero chunked, or valid close |
| `304` parsed as empty JSON | Parse errors, loses cached data | Reuse corresponding representation |
| `304 Content-Length: N` read as N body bytes | Desynchronization on HTTP/1.1 | End at headers |
| HEAD returns `404` yet client tries to read error JSON | Parse error or hung UI | Rely on status/metadata; do not parse body |
| Caching HEAD metadata yet replacing GET body with empty | Destroys stored representation | Follow HTTP caching rules; never synthesize empty body |
| Comparing CL between gzip and uncompressed variants | False mismatch reports | Compare matching `Accept-Encoding` and `Vary` |
| Using HEAD to download initial byte range | No content bytes to download | Use GET + Range per contract |
| Treating HEAD as an unauthenticated command | Leaks resource metadata | Enforce auth/scopes as resource requires |
| Receiving `200 OK` and treating business transaction as done | Wrong semantic layer | Check business status/contract when needed |
| Handling HTTP/2 HEAD like H1 chunked | Misreads frames/streams | Let HTTP/2 stack use `END_STREAM` |

## 28. Real-world troubleshooting scenarios

### Scenario A — HEAD reports 2 MiB, GET downloads 2.2 MiB

**Question:** Did the server definitely violate HTTP?

**Cannot conclude immediately.** The resource may have changed between calls, or GET used different `Accept-Encoding`/`Accept-Language`, had `Vary`, or middleware transformed the representation. Check timestamps, ETag, Content-Encoding, selected representation, and actual byte sizes.

### Scenario B — HEAD 200 has Content-Type, yet client `json()` fails

**Cause:** HEAD has no body. `Content-Type: application/json` is metadata for a hypothetical GET; it does not mean the HEAD response has JSON to parse. Read headers instead.

### Scenario C — POST returns 204, yet browser reports unexpected end of JSON

**Cause:** a client helper always calls `response.json()`. With `204` having no content, handle the success status per contract without parsing a body.

### Scenario D — GET with If-None-Match returns 304

**Question:** Should we call the API again because we received "no data"?

**Only if no matching cached copy exists.** `304` normally means the stored representation is still usable. If the app manages its own cache and lacks the old body, a recovery strategy is needed — never treat `304` as empty JSON.

### Scenario E — HEAD returns Content-Length 28 and server keeps connection open

**Question:** Must we wait for 28 bytes or EOF?

**No.** A HEAD response completes right after headers. The connection can be reused for the next HTTP exchange.

### Scenario F — 205 Reset Content returns status, yet UI does not reset form

**Possible cause:** the application did not implement reset behavior per contract. Status `205` carries a view-reset request; browser JavaScript does not automatically reset arbitrary component state.

### Scenario G — HEAD 404 has no error body, yet GET 404 has JSON error

**This can be completely valid:** a HEAD response never has a body, while a GET error response can carry an error-describing representation. The client still needs to understand status `404` in both cases.

### Scenario H — 304 sends `Content-Length: 28`, parser waits for 28 bytes

**Parser bug** if it applies CL before status exceptions. 304 ends at headers even when CL may describe a hypothetical `200`; subsequent bytes do not belong to a 304 body.

### Scenario I — Cross-origin HEAD can read Content-Type, yet ETag is null

**May be due to CORS expose headers**, not necessarily that ETag is missing on the wire. Check `Access-Control-Expose-Headers`, credentials, and response policies.

### Scenario J — A HEAD request sends Range

**Do not use HEAD to fetch byte ranges.** Range is evaluated for GET; servers must ignore Range on other methods per HTTP semantics. To receive a range body, use GET with `Range` and check status/Content-Range.

## 29. Self-check exercises and suggested answers

### Exercise 1 — status and body

The server returns `HTTP/1.1 200 OK` to HEAD with `Content-Length: 120`. How many body bytes must the client read?

**Answer:** **0 bytes**. CL (when valid) describes the content size of the corresponding GET.

### Exercise 2 — HEAD without CL

The server returns HEAD 200, `Content-Type: application/pdf`, without Content-Length. Is the file 0 bytes?

**Answer:** **Size unknown** from this response; lacking CL does not mean size 0.

### Exercise 3 — 204

The server returns `204 No Content` with `Content-Length: 0`. Is that the best way to express an empty body?

**Answer:** **No.** `204` must not send CL; the response ends at headers.

### Exercise 4 — 205

The server returns `205 Reset Content` and `Content-Length: 0`. Can it emit `{}` next?

**Answer:** **No.** `205` must not generate content; CL=0 is one way to signal body length 0.

### Exercise 5 — 304

A GET with `If-None-Match` receives `304 Not Modified`. Will new JSON arrive after headers?

**Answer:** **No.** Reuse the appropriate cached representation; 304 has no body.

### Exercise 6 — 304 with CL

`304` contains `Content-Length: 28`. Must the client wait for 28 bytes?

**Answer:** **No.** CL may only describe the hypothetical 200 content length under standard conditions, not a 304 body.

### Exercise 7 — 100 Continue

A POST request receives `100 Continue`, then eventually `201 Created`. How many responses are there?

**Answer:** There is a provisional informational response `100` and a final response `201` within the same exchange; `100` has no body.

### Exercise 8 — empty GET

Is `GET 200` with `Content-Length: 0` identical to `204 No Content` in status semantics?

**Answer:** No. GET 200 with 0-byte body and 204 are two different statuses, even though neither carries content bytes in the two examples.

### Exercise 9 — HEAD error

HEAD receives `404 Not Found`. Should JavaScript call `response.json()` to read the error?

**Answer:** No. HEAD responses have no content even for 4xx statuses; read status/headers.

### Exercise 10 — content encoding

HEAD has `Content-Encoding: gzip` and `Content-Length: 100`. A corresponding GET will return 500 bytes of decompressed JSON text. Is HEAD's CL wrong?

**Answer:** Not necessarily. If 100 is the number of **gzip-encoded content bytes** the corresponding GET would send, that can be valid metadata.

### Exercise 11 — cache

HEAD receives a new ETag while the client currently holds an old GET body. Did HEAD provide enough bytes to replace the body with the new version?

**Answer:** No. HEAD only supplies metadata; the cache must update/mark state per rules, and a new GET supplies the representation when needed.

### Exercise 12 — H2

HTTP/2 HEAD has `content-length: 120`, HEADERS ends the stream, no DATA. Is this a response missing 120 bytes?

**Answer:** No. HEAD transmits no body; CL can describe the corresponding GET.

### Exercise 13 — CONNECT

After an H1 CONNECT `200 Connection Established` response, are the next bytes a JSON response body?

**Answer:** No. They are tunnel data.

### Exercise 14 — redirect

HEAD receives `308 Permanent Redirect` with `Location`. Can the response have a JSON body for the client to parse?

**Answer:** No. Because the method is HEAD, the redirect response also has no content. The client may follow the new URI per redirect policy.

### Exercise 15 — UTF-8 bytes

HEAD has CL=34; the corresponding GET returns `{"id":"P-42","name":"Sổ tay A5"}` in UTF-8. Does that match?

**Answer:** Yes if the GET body is this exact compact string with no added newline, transformation, or compression. The string has 34 UTF-8 bytes.

### Exercise 16 — Range with HEAD

A client sends HEAD with `Range: bytes=0-99` to "get the first 100 bytes." What is the right usage?

**Answer:** Use GET + Range per contract and check `206 Partial Content`/`Content-Range`; HEAD does not supply range bodies.

### Exercise 17 — no response

Java HttpClient calls HEAD yet DNS/TLS fails before receiving headers. Is the status `500`?

**Answer:** No. This can be a transport failure **with no HTTP response yet**; do not assign status 500 automatically.

## 30. Checklist for reading HEAD metadata and no-content responses

1. **Request method:** Is it HEAD, GET, POST, or CONNECT? A response to HEAD never has a body.
2. **Status code:** Does it fall under `1xx`, `204`, `304`, or `205`? Is it CONNECT 2xx?
3. **Framing:** Are method/status exceptions checked **before** `Content-Length`, `Transfer-Encoding`, and connection close?
4. **HEAD Content-Length:** If present, it is the hypothetical GET size **in bytes**, not HEAD response bytes.
5. **Absent Content-Length:** Did you avoid assuming a 0-byte file/body?
6. **204 vs. 205:** 204 forbids CL/TE; 205 must express zero-length validly.
7. **304:** Is a stored selected representation available to reuse? Did you avoid JSON-parsing a 304 body?
8. **4xx/5xx with HEAD:** Do you use status/headers rather than expecting a JSON error body?
9. **Metadata:** Are Content-Type, Content-Encoding, ETag, Last-Modified, Cache-Control, Vary, Date, and Accept-Ranges read semantically?
10. **Negotiation:** Do HEAD and GET use the same Accept/Accept-Language/Accept-Encoding, cookies, and authorization?
11. **Resource churn:** Are validators needed to keep consistency between HEAD and GET?
12. **Cache:** Is HEAD metadata applied per caching rules without replacing a GET body with empty?
13. **Redirect:** Does following Location on HEAD change URI/origin? Are credentials protected?
14. **CORS:** Is browser JavaScript allowed to read ETag or custom headers via exposed headers?
15. **HTTP version:** Does H1 end at headers; do H2/H3 end the stream without sending DATA?
16. **Client code:** Do you skip `json()` for HEAD/204/205/304 and check `response.ok`/status properly?
17. **Observation:** Did you compare `curl -I` with GET, read headers accurately, and avoid inferring body from terminal output?
18. **Transport:** Where do DNS/TLS/timeout errors differ from HTTP `404/500/504` responses?

**Key takeaway:** **HEAD provides metadata of a corresponding GET without transmitting response content**. The `Content-Length` field in HEAD (when present and valid) describes the number of bytes **GET would have sent**, not bytes appearing after HEAD headers. Besides HEAD, `1xx`, `204`, `304`, and successful CONNECT responses have special no-body/tunnel rules; `205` generates no content yet must signal **zero-length** properly. Read **method and status before reading framing**, distinguish representation metadata from actual bodies, and use standard HTTP clients to avoid mis-parsing JSON, corrupting caches, or swallowing bytes of the next message.
