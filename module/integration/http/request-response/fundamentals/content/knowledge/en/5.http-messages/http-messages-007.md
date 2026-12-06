# Messages Without Content vs. Zero-Length Content

In HTTP, **"no content"** and **"zero-length content"** are very easy to conflate: in both cases, an application may see zero data bytes after the headers. Yet when reading an HTTP request–response properly, they **do not necessarily carry the same meaning**. The method, status code, framing rules, and API contract determine whether a message *is prohibited from carrying content*, *is allowed to carry empty content*, or *carries a representation that means empty at the application layer*.

For example, `204 No Content` specifies that **the response has no content**. Meanwhile, `200 OK` with `Content-Length: 0` can be a **successful response with 0 bytes of content**. Another response with a body of `[]` contains **2 ASCII bytes**, even though the application treats it as an empty list.

Understanding this difference helps you read status codes and headers/bodies accurately, avoid parsing JSON when zero bytes exist, design clear API responses, analyze caching and redirects, and diagnose transport errors across HTTP/1.1, HTTP/2, and HTTP/3.

## 1. Three Concepts to Distinguish

| Concept | At the HTTP Layer | Examples | What the Client Should Understand |
| --- | --- | --- | --- |
| **No content** | Method/status or framing establishes that the message has no content | `204 No Content` response; response to `HEAD` | Do not wait for or parse a response body |
| **Zero-length content** | Content is permitted, yet actual byte length is 0 | `HTTP/1.1 200 OK` with `Content-Length: 0` | Finished reading a 0-length body; still process status semantics |
| **Application-level "empty" data** | Content holds a valid byte representation whose application value is empty | JSON `[]`, `{}`, `""`, or `null` | Must read and parse those bytes to obtain the value |

The key point: **zero bytes does not by itself define HTTP semantics**. To know whether a case is a `204` response, an empty representation of `200`, or a request with an empty body, you must evaluate **method + status + HTTP fields + framing + API contract**.

```mermaid
flowchart TD
    A["Receive HTTP message"] --> B{"Does method/status forbid response content?"}
    B -->|"Yes"| C["Do not read response content"]
    B -->|"No"| D["Apply framing per HTTP version"]
    D --> E{"Is content length 0?"}
    E -->|"Yes"| F["No bytes to parse; interpret per status/API"]
    E -->|"No"| G["Read all bytes; decode content coding, parse media type"]
    G --> H{"Is application value empty?"}
    H -->|"Yes or no"| I["Process per application contract"]
```

This diagram is a **comprehension model**, not a complete HTTP parser: `205` responses, `CONNECT`, HTTP/1.1 framing, and protocol versions have specific rules explained below.

## 2. How Does a 0-Byte `200` Response Differ from `204`?

Look at two HTTP/1.1 responses:

**Case A: success with a 0-byte body**

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 0

```

**Case B: status specifying no content**

```http
HTTP/1.1 204 No Content
ETag: "item-v2"

```

In both code blocks, no body bytes are shown after the empty line terminating the headers. However:

- `200 OK` is an ordinary success status. With `Content-Length: 0`, **this response's body length is 0**. If the API promised to return a JSON document, the client may treat an empty body as a contract violation even though the status is `200`.
- `204 No Content` semantically means **the server processed the request successfully and is not sending response content**. The client knows from the status alone not to parse a body. An `ETag` field, when sent appropriately, is metadata, not a body.
- Senders **must not include `Content-Length` in a `204` response** under HTTP/1.1 rules. Never use `Content-Length: 0` to "illustrate" a `204`.

**The empty line in HTTP/1.1** only terminates the header section. Knowing when the response ends depends on status/method and framing. In `204`, the status itself dictates there is no body; in the `200` example above, `Content-Length: 0` delimits a body length of zero.

### 2.1. Why Clients Need to Know the Difference

Suppose an application defines these rules:

| Response | How Applications Commonly Handle It |
| --- | --- |
| `200 OK` with JSON `{"id":42}` | Parse JSON and display the data |
| `200 OK` with `Content-Length: 0` | No JSON document to parse; check API contract |
| `204 No Content` | Confirm operation succeeded, expect no body |
| `404 Not Found` with error JSON | Read error status, then optionally parse body explaining error |
| `304 Not Modified` | Use metadata/cache per rules, expect no response content |

Do not write logic like "if there's no body, the server definitely returned `204`" or "every `2xx` contains JSON." HTTP status and content are related yet independent dimensions.

## 3. Requests Without a Body vs. Requests Declaring a 0-Byte Body

In HTTP/1.1, a request with **neither** `Transfer-Encoding` **nor** `Content-Length` is delimited as having a **0-byte message body**:

```http
GET /items/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Alternatively, a client can send a request with an explicitly declared length:

```http
POST /jobs/retry HTTP/1.1
Host: api.example.test
Content-Length: 0

```

In the second request, `Content-Length: 0` **explicitly declares the body length as 0 bytes** when used to delimit the request. There are no JSON or form bytes after the empty line.

Detailed comparison:

| Criterion | Request Without `Content-Length` / `Transfer-Encoding` | Request With `Content-Length: 0` |
| --- | --- | --- |
| Body bytes per HTTP/1.1 | 0 | 0 |
| Framing signal | Length 0 by default request rule | Length 0 explicitly declared |
| Distinguishable via headers? | Yes | Yes |
| Same business meaning? | **No general conclusion** | Defined by method, endpoint, and API contract |
| Automatically a valid empty JSON document? | No | No |

An API may choose to distinguish "no payload provided" from "empty payload provided," for example during input validation. However, **HTTP defines no general business rule** forcing all servers to behave differently solely based on the presence or absence of `Content-Length: 0`.

### 3.1. Which Methods Usually Carry No Request Content?

- `GET` primarily requests a representation; HTTP **defines no general semantics** for `GET` request content. Do not send a request body with `GET` without an explicit agreement and reason.
- `HEAD` is like `GET` for requesting response metadata, except **the response contains no content**. That is a response rule—do not confuse it with thinking `HEAD` requests themselves are universally forbidden from having bodies by protocol syntax.
- `POST` and `PUT` commonly carry input data, yet **not every request is required to have a body longer than 0 bytes**. Endpoints may accept or reject empty inputs per contract.
- `DELETE` often needs no request content; do not assume sending a body will be handled identically by all components.

**Never use body presence or absence as a substitute for method.** A `POST` request with `Content-Length: 0` is still a `POST`; it does not turn into a `GET`.

## 4. Responses That Must Not Carry Content

HTTP has cases where **method/status semantics preclude response content upfront**. Before checking `Content-Type` or reading a body, clients must identify them.

| Case | Response Content? | Notes When Reading HTTP/1.1 |
| --- | --- | --- |
| `1xx` status (e.g., `100 Continue`) | **None** | Usually an interim response, followed by a final response |
| `204 No Content` status | **None** | Response ends right after headers; do not send `Content-Length` |
| `304 Not Modified` status | **None** | Used with conditional requests / caching; certain metadata may accompany it |
| Response to a `HEAD` request | **None** | `Content-Length` may describe the corresponding `GET` response length if standard conditions hold |
| `205 Reset Content` status | **No content** | In HTTP/1.1 may signal 0 body length via `Content-Length: 0` per specific rules |
| Successful `2xx` response to `CONNECT` | No ordinary HTTP response content after headers | Connection switches to a **tunnel**; subsequent bytes are tunnel data |

### 4.1. `HEAD`: Can Have a Length Field Yet Still No Body

Request:

```http
HEAD /report.pdf HTTP/1.1
Host: files.example.test

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

Here `Content-Length: 4096` **does not ask the client to read 4,096 more bytes after the empty line**. A `HEAD` response has no body. When `Content-Length` is validly sent in a `HEAD` response, its value must match the content byte count that the corresponding `GET` response would send under standard rules.

A common bug is relying solely on `Content-Length` to decide whether to read a body without knowing the original request used `HEAD`. Such a parser will hang waiting for 4,096 bytes that will never be sent.

### 4.2. `304`: Does Not Re-Send the Representation, Yet Can Describe It

Cache validation request:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v4"

```

Response:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v4"
Cache-Control: max-age=120

```

`304` **has no response content**, even though `ETag` and `Cache-Control` help caches refresh metadata and reuse the stored representation where appropriate. A client cannot discover resource content by parsing JSON out of a `304` response.

A `304` response may contain `Content-Length` **only when** its value equals the number of content bytes that would be sent in a corresponding `200 OK` response to `GET`. This is a special case: **the length field does not mean the `304` response is transferring that many bytes**.

### 4.3. `205 Reset Content`: Proof That `Content-Length: 0` Alone Does Not Prove Content Exists

```http
HTTP/1.1 205 Reset Content
Content-Length: 0

```

`205` instructs the recipient to reset its input view per status semantics; the server **must not generate response content**. In HTTP/1.1, `Content-Length: 0` is a valid way to indicate a 0-length body for `205`. Unlike `204`, a `205` response has specific rules allowing this framing signal.

This demonstrates why you cannot define "has empty content" merely by seeing `Content-Length: 0`: **the status remains decisive**.

## 5. Empty JSON, `null`, and a 0-Byte Body Are Three Different Things

Suppose an API uses media type `application/json`. The following payloads **differ at both the byte level and the data level**:

| Actual Body | ASCII/UTF-8 Bytes | Parsed JSON Value | Notes |
| --- | ---: | --- | --- |
| No bytes at all | 0 | **Cannot parse a JSON document** | Empty input is not valid JSON |
| `null` | 4 | JSON null | A valid JSON value exists |
| `{}` | 2 | Empty object | A valid JSON object exists |
| `[]` | 2 | Empty array | A valid JSON array exists |
| `""` | 2 | Empty string | A valid JSON string exists |
| `0` | 1 | Number 0 | The number 0 does not mean a 0-byte body |

Example response returning an empty list:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2

[]
```

This is a **2-byte body**, enough to parse as an empty JSON array. If changed to:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

Then there are no bytes to parse: a standards-compliant JSON parser **cannot parse empty input into `[]` or `null`**. `Content-Type: application/json` only supplies metadata; it does not conjure up a JSON document.

Therefore, when designing an API, explicitly document what status and data will be returned for "item not found" or "empty result set." For example, a list endpoint might choose `200 OK` with `[]` to keep data types consistent, whereas an update operation needing no return payload might choose `204 No Content`. That is an **API contract decision** within HTTP semantics, not a universal rule forcing every API to do the same thing.

### 5.1. Encoded Data Length Can Differ from Empty Meaning

An empty file can be transmitted with **encoded content** using `Content-Encoding: gzip`. The compressed payload can be longer than 0 bytes even though decompressing it produces a 0-byte stream. `Content-Length`, when applied in HTTP/1.1, counts **message body bytes after content coding**, not characters or decoded data size.

Conversely, in HTTP/1.1 `Transfer-Encoding: chunked` adds **framing** bytes (chunk size line, CRLF, last-chunk) even when the application content is 0 bytes long. Framing bytes must not be counted as application content.

## 6. How Does HTTP/1.1 Determine Body Length?

In HTTP/1.1, `CRLF` and the empty line terminate the header section. Afterward, you must know **whether a body exists** and **how many bytes** belong to it. A reader applies framing rules following RFC 9112 precedence order.

| HTTP/1.1 Situation | Message Body Boundary |
| --- | --- |
| Response to `HEAD`; status `1xx`, `204`, `304` | No body; message ends at the empty line after headers |
| Successful `2xx` response to `CONNECT` | Switches to a tunnel after headers |
| `Transfer-Encoding` present with final coding `chunked` | Read until last-chunk, trailers (if any), final empty line |
| No `Transfer-Encoding`, valid and permitted `Content-Length: N` | Read **N bytes** exactly |
| Request lacking both `Transfer-Encoding` and `Content-Length` | Body length is **0 bytes** |
| Response permitted a body lacking both length-delimiting fields | Body continues until connection closes (*close-delimited*) |

In this table, status/method exceptions are evaluated **before** ordinary `Content-Length` handling. If a message contains malformed or conflicting framing fields, handle it according to RFC 9112 error rules.

### 6.1. A `200 OK` Using Chunked with Empty Content

Human-readable HTTP/1.1 representation example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

0

```

The chunked body can be written in byte notation as:

```text
0\r\n
\r\n
```

`0` is the *last-chunk* size (hexadecimal); the final `CRLF` terminates the empty trailer section. After stripping transfer coding, **this example's content is 0 bytes long**, even though framing bytes traveled on the HTTP/1.1 stream. Do not confuse bytes transmitted on the wire with application content bytes.

### 6.2. Closing the Connection Can Produce a 0-Byte Response Body

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

```

Suppose the server closes the connection **immediately after the empty line** without sending any body bytes. For a response that may carry a body yet lacks `Content-Length` or `Transfer-Encoding`, the close-delimited rule determines the body ends when the connection closes. The result here is **0 body bytes**.

However, this makes it difficult to distinguish "server finished normally" from "connection dropped before sending all data" solely from received length. Thus, for responses with content, explicit length framing usually makes completeness checks far more reliable.

### 6.3. Seeing `Content-Length: 0` Is Not Enough to Infer Full Validity

When reading or generating HTTP/1.1 messages:

- Never send `Transfer-Encoding` and `Content-Length` simultaneously for the same message; parsing differences can lead to request smuggling.
- For `204`, **never send `Content-Length`**, not even `0`.
- For `HEAD` and `304`, exceptions allow length fields describing the corresponding `GET` response; **do not read a body** just because the field is present.
- For `205`, `Content-Length: 0` may be used per specific rules, yet **no content may be sent**.
- For HTTP/1.1 requests declaring no framing, the message body defaults to 0 bytes.
- For a `200 OK` that permits content, `Content-Length: 0` indicates a body length of 0; it does not by itself say whether the body is "missing" or "contract-compliant."

## 7. HTTP/2 and HTTP/3: Stream End Is Not a CRLF Marker

In HTTP/2 and HTTP/3, method, status, HTTP fields, and content retain the exact same semantics, yet transport syntax **does not use HTTP/1.1 start-lines, header lines, and empty lines**.

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Control data | Request/status line | Pseudo-headers like `:method`, `:status` | Similar pseudo-headers |
| HTTP fields | `Name: value` lines | HEADERS frame, HPACK-compressed | HEADERS frame, QPACK-compressed |
| Content data | Body bytes per HTTP/1.1 framing | DATA frames on stream | DATA frames on QUIC request stream |
| End of message | Via method/status, length, chunked, or connection close | Stream end, e.g., `END_STREAM` flag | Request stream end (FIN) |
| Messages without content | Evaluated via method/status and framing | Evaluated via method/status and corresponding frames/stream | Same over QUIC stream |

In HTTP/2, a response containing only a HEADERS frame with `:status: 204` and the `END_STREAM` flag finishes without needing any DATA frame. For a `200` response with a 0-byte body, the stream can likewise end right after headers without sending DATA frames containing application bytes. Hence **observing zero DATA bytes is insufficient to tell `200` apart from `204`**: you still must read the status.

HTTP/3 is similar: having no DATA bytes before the request stream ends **does not by itself determine status**. Stream closure is transport delimitation; method/status and the API govern content meaning.

> **Note:** A 0-byte DATA frame, when valid, also produces zero application content bytes. Do not use frame counts as a measure of content bytes or as a substitute for reading method/status.

## 8. Caching, Redirects, and Content Negotiation When Responses Have No Content

### 8.1. Caching: `304` Is Not an Empty `200` Response

A client has a previously cached representation and sends:

```http
GET /guide HTTP/1.1
Host: docs.example.test
If-None-Match: "guide-v8"

```

The server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "guide-v8"
Cache-Control: max-age=60

```

A `304` response **has no representation content**, yet that **does not mean the resource is 0 bytes long**. The cache can reuse a matching stored entry after updating metadata per caching rules. Equating `304` with `200` and an empty body can cause a client to mistakenly wipe valid cached data.

### 8.2. Redirects: Can Have No Body Yet Still Require Further Action

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

This `302` response has a **0-byte** body. `Location` still supplies the URI for the client to consider in a follow-up request. **An empty body does not negate redirect semantics**; status and headers dictate handling. Statuses `303`, `307`, and `308` have specific rules for the method of automatically followed redirect requests.

### 8.3. Content Negotiation: Metadata Does Not Create Content

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json

```

The client wants JSON, yet if the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

the response still has **0 bytes** to parse. `Accept` in the request is the client's preference; `Content-Type` in the response is data-type metadata, **not a guarantee of a valid JSON document**. If the API promised a JSON object/list for `200`, the client needs to detect this mismatch against the **API contract**.

When the server cannot provide a representation matching negotiation preferences and chooses to reject, it can return `406 Not Acceptable`; that code also does not prescribe whether a body must or must not be present.

## 9. Practice Reading Logs and Spotting Errors

When inspecting a request/response in DevTools, proxy logs, or `curl -v`, analyze in this order:

1. **Identify method and status:** Was the request `HEAD`? Is the response `204`, `205`, `304`, or `200`? This step settles cases prohibited from carrying content.
2. **Read headers/framing:** Are `Content-Length` or `Transfer-Encoding` present? Is a field only describing the corresponding `GET` representation as in `HEAD` or `304`?
3. **Check actual body bytes:** Is the length genuinely 0, or does it just look blank because the tool failed to decode content? Unicode text, compression, and chunk framing make byte counts differ from character counts.
4. **Separate HTTP emptiness from application emptiness:** Is there a `[]`/`{}`/`null` body, or truly zero bytes to parse?
5. **Cross-check the API contract:** Did the endpoint promise `204`, `200` with a JSON array, or allow `200` with a 0-byte body?
6. **Check caching/redirects:** `304` may reuse cached entries; `302`/`Location` may trigger a new request despite an empty response body.
7. **Check transport if missing data is suspected:** A body truncated short of framing, a reset stream, or an abnormal disconnect differs from a validly delimited 0-length body.

| Symptom | Conclusion to Avoid | What to Check |
| --- | --- | --- |
| `200` yet JSON fails to parse | "HTTP `200` guarantees valid JSON" | Inspect byte count, `Content-Type`, and contract |
| `204` has `Content-Type` | "Having a data-type header means there is a body" | Check status: `204` has no content |
| `HEAD` has `Content-Length: 4096` | "Client must read 4,096 bytes" | `HEAD` returns no body |
| `304` has no body | "Cached copy is 0 bytes long" | Inspect validators and stored cached data |
| `POST` request has `Content-Length: 0` | "This is a `GET` or JSON null" | Method is still `POST`; 0-byte body is not JSON null |
| `200` chunked starts immediately with last-chunk `0` | "Application sent a `0` character" | Strip chunk framing; content is 0 bytes |
| Slow response followed by connection reset | "That's a valid empty body" | Compare against framing and determine if response completed |

### 9.1. Observing with `curl`

You can test against an endpoint you control:

```bash
# Request response headers and body (if any)
curl --http1.1 -i -v https://example.org/

# Send POST with an empty request body to your test endpoint
curl --http1.1 -i -v -X POST --data-binary '' http://localhost:8080/jobs/retry

# Send HEAD: expect no response body
curl --http1.1 -I -v https://example.org/
```

These addresses are examples; the `localhost:8080` command only succeeds when a matching server is running. Always **inspect the actual headers the tool sends** to verify whether `Content-Length: 0` or another framing method is used, rather than assuming all client versions emit identical headers. With HTTPS, `curl` output reflects HTTP info after TLS processing, not plaintext visible on encrypted network packets.

## 10. Self-Check Questions

**Question 1.** Do `200 OK` with `Content-Length: 0` and `204 No Content` share the same status semantics?

**Answer:** No. `200` can allow zero-length content; `204` asserts the response has no content. Consult the API contract for how the application handles each.

**Question 2.** Does `Content-Type: application/json` with a 0-byte body mean the body is JSON `null`?

**Answer:** No. JSON `null` is **4 ASCII bytes** long; a 0-byte body is not a valid JSON document.

**Question 3.** How many message body bytes does an HTTP/1.1 `POST` request missing both `Content-Length` and `Transfer-Encoding` have?

**Answer:** **0 bytes** per HTTP/1.1 request framing rules. HTTP does not universally guarantee an endpoint will accept that operation.

**Question 4.** A `HEAD` response has `Content-Length: 4096`. How many bytes of response body must the client read?

**Answer:** **0 bytes**. When valid, the field can describe the content length of the corresponding `GET` response.

**Question 5.** If `304 Not Modified` carries no body, does that mean the cached resource has become empty?

**Answer:** No. `304` serves to revalidate and reuse a matching stored representation; a `304` response does not re-send representation content.

**Question 6.** Are `[]` and a 0-byte body both an "empty list" in JSON?

**Answer:** No. `[]` is a valid empty JSON array and takes **2 ASCII bytes**; a 0-byte body forms no valid JSON value whatsoever.

**Question 7.** Can `Content-Length: 0` be sent with a `204` response to make it explicit that the response has no content?

**Answer:** **No** in HTTP/1.1: `Content-Length` must not be sent in a `204` response. By contrast, `205 Reset Content` has a specific rule allowing a 0-length body signal via `Content-Length: 0` while still sending no content.

**Question 8.** A chunked response has framing bytes `0\r\n\r\n`. How long is the application content?

**Answer:** **0 bytes**. This sequence is the last-chunk plus the end of the trailer section, not a `'0'` character in application content.

**Question 9.** In HTTP/2, if there are no DATA frames carrying application bytes, can you deduce status `204`?

**Answer:** No. A `200` response can also complete with 0-byte content. You must read `:status` and message semantics; streams/frames only tell you transport mechanics.

## Key Takeaways

**"No content" is a statement about message semantics; "zero-length content" is a statement about data length.** They may look alike in logs, yet are not interchangeable. In HTTP/1.1, a request lacking framing fields defaults to a 0-byte body; `Content-Length: 0` declares a body length of 0 when applicable, yet does not alone establish response semantics. Responses to `HEAD` and statuses `1xx`, `204`, `304`, and `205` follow rules prohibiting content; successful `CONNECT` switches to a tunnel. At the application layer, `[]`, `{}`, and `null` are JSON values **with bytes**, completely distinct from an empty body.

### Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): content, `Content-Length`, method semantics, and `200`/`204`/`205`/`304` statuses.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, body length, chunked encoding, and status/method exceptions.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): DATA, HEADERS, `END_STREAM`, and stream termination.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages over QUIC request streams.
