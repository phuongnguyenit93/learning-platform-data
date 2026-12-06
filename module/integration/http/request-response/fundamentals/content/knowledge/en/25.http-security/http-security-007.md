# Request Smuggling: Identifying Risks When Layers Disagree on Boundaries

## 1. The Problem Lies at Message Boundaries

In an HTTP request-response journey, a request may pass from client through a CDN, WAF, load balancer, or reverse proxy before reaching the application. Every layer must answer the exact same question: **at which byte does the current request end, and where does the next request begin?** If two layers give different answers, bytes the earlier layer treats as part of one request's body may be treated by the next layer as the start of a different request. This phenomenon is called **HTTP request smuggling**, generally categorized under **HTTP desynchronization (desync)**.

For instance, a gateway assumes all 6 bytes belong to request A's body, while the backend server reads only 5 bytes. The remaining byte stays on the connection to the server and can affect how the server reads subsequent bytes. The risk arises from **disagreement when parsing the exact same byte stream**, rather than depending on a specific HTTP method, URL, or status code alone.

After this lesson, you should be able to:

- Explain how `Content-Length`, `Transfer-Encoding`, and connection boundaries determine HTTP/1.1 request length.
- Distinguish `CL.TE`, `TE.CL`, `TE.TE`, and `CL.CL` discrepancy classes, as well as risks when downgrading HTTP/2 or HTTP/3 to HTTP/1.1.
- Read a proxy-and-origin scenario and pinpoint the exact bytes parsed differently by the two layers.
- Identify indicators through configuration, logs, and safe testing; select proper normalization and reject ambiguous requests.

## 2. Why Is HTTP/1.1 Especially Sensitive?

HTTP/1.1 transmits multiple messages sequentially over the same TCP connection. TCP provides only **a byte stream**, without natively marking boundaries between two HTTP requests. HTTP must define those boundaries itself using syntax and header fields.

A request has the general structure:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Content-Length: 5

hello
```

Header lines end with `\r\n`; the blank line `\r\n\r\n` marks **the end of headers**, not necessarily the end of the message. In the example above, `Content-Length: 5` indicates the body contains exactly **5 octets (bytes)**: `hello`. If a body contains multi-byte UTF-8 characters, never use the displayed character count in place of `Content-Length`.

HTTP/1.1 also supports chunked body framing:

```http
POST /events HTTP/1.1
Host: api.example.test
Transfer-Encoding: chunked

4
Wiki
0

```

In the displayed example, each line break in actual HTTP syntax is encoded as `\r\n`. The line `4` is the chunk size in hexadecimal; `Wiki` is 4 bytes; the zero-size chunk `0` terminates the chunk sequence, followed by trailers (if any) and the terminating blank line. Boundary parsing here relies on **chunk syntax**, not a fixed `Content-Length`.

For valid HTTP/1.1 requests, the key rules are:

| Scenario | How Request Length Is Determined | Security Note |
| --- | --- | --- |
| Valid `Content-Length`, no `Transfer-Encoding` | Read the exact declared number of bytes | Value must be a valid decimal length; enforce size limits. |
| Valid `Transfer-Encoding: chunked` | Parse each chunk until chunk `0`, trailers, and termination | Strictly validate syntax, transfer coding order, and trailers. |
| Neither field present | Request body length is `0` | Never infer a body from `POST` or lingering TCP bytes. |
| Both `Content-Length` and `Transfer-Encoding` present | Potentially ambiguous/dangerous message | Senders must not emit this combination; receivers should reject rather than letting layers pick different rules. |
| Duplicate or conflicting `Content-Length` | Risk of different layers picking different values | Enforce strict policy; prefer rejecting ambiguous values. |

Under HTTP/1.1 rules, `Transfer-Encoding` takes precedence when both fields appear; however, senders **must not send** both fields simultaneously. Any intermediary that still forwards such a message must remove `Content-Length` before forwarding. In systems aiming to minimize smuggling risk, **rejecting ambiguous requests right at the edge** is a clearer, more auditable defensive choice.

> **Distinction:** The `Connection: close` header affects connection reuse, yet does not fix a parser that miscalculates message length. Closing connections can mitigate some cross-request propagation scenarios, but does not replace framing validation.

## 3. What Happens When Two Layers Disagree?

Consider a typical flow:

```text
Client
  │  HTTP request
  ▼
CDN / WAF / reverse proxy  ── boundary parsed (pass 1)
  │  forwards bytes to origin on a potentially reused upstream connection
  ▼
Application server        ── boundary parsed (pass 2)
  │
  ▼
Application generates HTTP response
```

A causal chain can occur:

1. The client sends a request with inconsistent length representation or one parsed differently across layers.
2. The frontend reads the request using rule A and forwards data to the backend.
3. The backend reads the same data using rule B, ending the request at a different byte than the frontend.
4. Leftover bytes or bytes consumed by the wrong request desynchronize the upstream stream.
5. If the connection continues to be reused, subsequent requests/responses can be bound to the wrong context or parsed as unintended requests.

The key takeaway is that **the frontend did not necessarily approve a business-level malicious request**. The inconsistency occurs at the framing layer before routing, authentication, access control, or application logic runs.

### A Harmless Byte-Counting Example

Suppose in an experimental parser model, the frontend *picks* `Content-Length` while the backend *picks* `Transfer-Encoding`. The test header has two conflicting fields:

```http
POST /demo HTTP/1.1
Host: lab.invalid
Content-Length: 6
Transfer-Encoding: chunked
```

After the blank line ending headers, the six body bytes are written as an escape string: `0\r\n\r\nX`.

| Perspective | How Body Is Read | Result |
| --- | --- | --- |
| Frontend uses `Content-Length: 6` | Counts 6 bytes: `0\r\n\r\nX` | Assumes request ends after `X`. |
| Backend uses `chunked` | Reads `0\r\n\r\n` (5 bytes) | Assumes request ends before `X`; byte `X` remains on the stream. |

This is solely **a byte-counting illustration**, not a valid HTTP request for real systems. A properly hardened frontend must reject messages containing both `Content-Length` and `Transfer-Encoding`. A single leftover byte `X` does not form a valid request on its own either; risk materializes only when leftovers combine with subsequent bytes, upstream paths, and specific parser behaviors.

## 4. Common Discrepancy Classes

Names like `CL.TE` and `TE.CL` describe **the order of layers deciding framing**: the first term is the frontend; the second is the backend. They describe implementation mismatch patterns, not valid HTTP variants.

| Class | Frontend Determines Boundary By | Backend Determines Boundary By | Main Risk |
| --- | --- | --- | --- |
| **CL.TE** | `Content-Length` | `Transfer-Encoding` | Backend terminates the body earlier or later than frontend. |
| **TE.CL** | `Transfer-Encoding` | `Content-Length` | Backend may treat bytes processed by frontend as a new message or incomplete body. |
| **TE.TE** | One way of parsing `Transfer-Encoding` | Another parsing interpretation of the same field | Differences in coding recognition, order, syntax, or header normalization. |
| **CL.CL** | One `Content-Length` value | A different `Content-Length` value | Can occur with duplicate headers, value lists, or divergent parser rules. |
| **Protocol translation** | HTTP/2 or HTTP/3 native framing | HTTP/1.1 after gateway translation | Header/body translation flaws recreate ambiguous HTTP/1.1 messages. |

### More Than Just Two Differing Headers

Several specific indicators warrant inspection during HTTP flow audits:

- **Duplicate or malformed headers:** two conflicting `Content-Length` lines; field names with whitespace before `:`; obsolete line folding handling; divergent merging of multi-value headers.
- **Inconsistently normalized `Transfer-Encoding` values:** upstream and downstream disagree on accepting transfer codings, delimiters, or unusual syntax.
- **Invalid chunks and trailers:** layers disagree on the final chunk or trailer termination.
- **Route-specific body handling differences:** a server or middleware skips reading the body on an endpoint while a proxy still honors the declared length.
- **HTTP/2/HTTP/3 downgrades:** a gateway translates pseudo-headers, regular headers, and DATA into an HTTP/1.1 request without adequate validation/escaping.

Do not draw conclusions merely from seeing `Content-Length` or `Transfer-Encoding`. Both headers are normal on their own; **ambiguity, malformed syntax, or parser differentials** are what need investigation.

## 5. Do HTTP/2 and HTTP/3 Completely Solve the Problem?

HTTP/2 and HTTP/3 define message boundaries via **frames/streams**, eliminating HTTP/1.1 chunk sequences for body termination. However, a request can traverse multiple protocol versions:

```text
Browser -- HTTP/2 --> Gateway -- HTTP/1.1 --> Origin
                              │
                              └─ translates headers + DATA into HTTP/1.1
                                 request-line, headers, and body
```

If the gateway translates improperly, the resulting HTTP/1.1 message can still be ambiguous. For example, in HTTP/2, `Content-Length` if present must match the actual body size; the `TE` header is only permitted with value `trailers`, never to request `chunked` as in HTTP/1.1. A gateway failing to enforce these rules prior to translation can cause downstream parsers to interpret something unintended.

The same caution applies when a gateway receives HTTP/3 and speaks HTTP/1.1 to the origin. **Using HTTP/2/HTTP/3 client-side is not enough to declare the entire chain immune**; inspect protocol-translation points, request-line/header construction, and upstream framing.

## 6. Potential Impacts

Actual impact depends on topology, connection-pooling policy, byte control, and per-layer logic:

- **Bypassing front-layer controls:** WAF or proxy inspects content under boundary A while the app processes under boundary B.
- **Poisoning subsequent requests:** leftover bytes from one message alter how the backend parses the next request.
- **Request-response desynchronization:** in some architectures, responses on shared connections can be misassociated with clients, leaking data or breaking functionality.
- **Cache poisoning:** if a frontend caches a response under another request's key due to stream drift, unintended content can be served. This **does not happen automatically** in every caching system.
- **Denial of service:** parsers wait for more bytes, time out, close upstream connections, or spike 400/502 errors.

Request smuggling differs from **HTTP response splitting**: response splitting usually involves injecting delimiter characters into response/header data. In request smuggling, the core issue is components **disagreeing on request boundaries**. Both issues can interact closely, yet require separate analysis and remediation.

## 7. Identifying Risks from Configuration and Logs

Analyze configuration and processing flows first; never speculate from a single status code or odd request.

### Questions When Reviewing Architecture

1. Does client-to-edge use HTTP/1.1, HTTP/2, or HTTP/3? Which protocol does edge-to-origin use?
2. How many layers independently parse HTTP, add/strip/normalize headers, or translate protocol versions?
3. Are requests checked for `Content-Length`/`Transfer-Encoding` conflicts **before** WAF, routing, and upstream forwarding?
4. Do all layers share identical rules for duplicate fields, malformed syntax, chunks, trailers, and size limits?
5. Are upstream connections dedicated per request or reused across multiple requests/clients? Can the system trace which connection served which request?

### Signals to Cross-Reference

| Signal | May Suggest | Why Insufficient to Conclude |
| --- | --- | --- |
| Edge logs one request while origin logs extra parse error on same upstream conn | Both layers may terminate the request at different offsets | Could also be truncated transport, timeout, or client bug. |
| Bursts of `400`, `502`, or unusual connection closes | A layer rejected framing or downstream read unexpected bytes | Many normal HTTP failures produce similar symptoms. |
| Edge-logged body byte count differs from origin-read bytes | Notable framing discrepancy indicator | Middleware may decompress, transform, or measure bytes at different stages. |
| Responses misbound to request IDs or out of expected order | Possible state drift on reused connections | Must rule out correlation bugs, timeouts, retries, and multiplexing. |
| High volume of unusual headers | Possible parser-probing traffic | Malformed headers alone don't prove smuggling occurred. |

The following **simulated** log example illustrates cross-layer correlation:

```text
edge   upstream=conn-42 trace=A framing=content-length body_bytes=6
origin upstream=conn-42 trace=A framing=chunked        body_bytes=5
origin upstream=conn-42 event=unexpected_unparsed_byte
```

In reality, logs across layers may define `body_bytes` differently; check whether they count wire bytes, decoded bytes, or app-delivered bytes. Never log sensitive body content just to investigate. Record **request IDs**, **upstream connection IDs**, per-hop HTTP versions, framing decisions, post-normalization byte counts, and rejection reasons. For HTTP/2/HTTP/3, include stream IDs where relevant.

A safe investigation workflow:

1. Diagram every hop and pinpoint exactly where HTTP/2/3 translates to HTTP/1.1.
2. Audit parser versions, configs, and header-filtering policies at each hop.
3. Correlate the same request/connection via trace IDs; separate network drops from framing errors.
4. Reproduce using **synthetic data in an isolated test environment**; verify every layer rejects the same invalid input or agrees on the exact boundary.
5. Patch configs/versions and re-run regression tests across the full path to the origin.

## 8. Prevention via the Single-Boundary Principle

The goal is: **every accepted request must have the exact same boundary at every hop, or be rejected before forwarding**.

### At Edge, Proxy, and Gateway

- **Reject ambiguous framing:** especially `Content-Length` + `Transfer-Encoding` combinations, invalid or inconsistent `Content-Length` values, malformed `Transfer-Encoding`/chunk syntax, and non-compliant headers.
- **Controlled normalization:** parse in one canonical way, then reconstruct framing headers matching the actual body before forwarding; never pass through conflicting headers verbatim.
- **Disallow non-standard header formatting:** strictly check field names, invalid whitespace, control bytes, obsolete line folding, and duplicates.
- **Handle downgrades per spec:** validate HTTP/2/3 pseudo-headers, field names, and body lengths; never concatenate unchecked header values into HTTP/1.1 syntax.
- **Keep components updated and test cross-layer compatibility:** two individually "compliant" products can still create risk when their configs or normalization differ.

### At the Application Server

- Use a patched HTTP parser configured strictly and aligned with front-end proxies.
- Never silently skip reading bodies based on method/route while the parser layer manages framing.
- Consume the full parser-defined body or properly reject the request; never leave unread bytes desynchronizing upstream connections.
- Limit header size, body size, chunk size, read timeouts, and requests per connection to reduce the blast radius of bad input.
- Maintain trace IDs and rejection reasons to detect cross-hop discrepancies.

### Defense in Depth Does Not Replace Root Fixes

Reducing upstream connection reuse or forcing connection closure after parse errors can limit some fallout. However, these steps **do not prove two parsers agree on framing** and can hurt performance. Likewise, a WAF inspects accurately only if it and the origin agree on how to read the request.

### Boundary Validation Policy Pseudocode

This is a validation design model, **not a complete HTTP parser**:

```text
parse_request(request, protocol):
    if protocol in {HTTP/2, HTTP/3}:
        validate_header_rules_and_stream_framing()
        validate_content_length_matches_body_if_present()
        validate_te_is_only_trailers_if_present()
        reject_if_malformed()
        return request_defined_by_stream

    headers = parse_http1_headers_strictly()
    reject_invalid_header_syntax_or_conflicting_duplicates(headers)

    if has(headers, "Content-Length") and has(headers, "Transfer-Encoding"):
        reject("ambiguous request framing")

    if has(headers, "Transfer-Encoding"):
        validate_supported_codings_and_final_chunked()
        return parse_chunks_and_trailers_strictly()

    if has(headers, "Content-Length"):
        n = parse_valid_single_nonnegative_decimal_length()
        return read_exactly_n_bytes(n)

    return empty_request_body
```

Real parsers must satisfy many more protocol rules—trailers, memory limits, timeouts, and version-specific field semantics. Never implement a production HTTP parser from this pseudocode.

## 9. Regression Testing Without Attacking Live Systems

Build tests using synthetic byte sequences fed into parsers at each hop in an isolated environment. For each case, require one of two outcomes: **all layers reject consistently**, or **all layers accept and agree on the exact ending byte of the request**.

| Test Case | Expected Outcome |
| --- | --- |
| HTTP/1.1 with valid `Content-Length` and exact body bytes | Accepted, agreeing on exact end-byte offset. |
| HTTP/1.1 with valid `Transfer-Encoding: chunked` | Reads chunks, trailers, and boundary accurately. |
| Both `Content-Length` and `Transfer-Encoding` present | Edge policy rejects; ambiguous request never forwarded. |
| Duplicate `Content-Length` with differing values | Rejected. |
| Malformed, negative, or over-limit `Content-Length` | Rejected per policy. |
| Malformed chunk size/trailer or unsupported transfer coding | Rejected with connection left in safe state. |
| HTTP/2/3 with body length mismatching `Content-Length` | Malformed message rejected. |
| HTTP/2/3 with invalid `TE` | Rejected prior to downgrade. |
| Sequential valid requests on one upstream connection | No leftover bytes, no request/response misbinding. |

Especially run these cases **end-to-end across the full chain** (CDN → proxy → WAF → application), since testing libraries in isolation cannot prove hops agree. If using internal fuzzing/property-based testing, the key invariant is: one input stream must never cause two valid parsers to report **two different request end positions**.

## 10. Self-Check Understanding

**Scenario A.** In a lab setup, the frontend counts 6 bytes via `Content-Length`, while the backend ends the chunk after 5 bytes. Does the sixth byte automatically become a valid request?

**Answer:** No. That byte is merely leftover data. Consequences depend on subsequent bytes and how the backend handles the connection; it remains an urgent signal to investigate because the two layers disagree on boundaries.

**Scenario B.** Users connect to the CDN via HTTP/2, while the CDN talks to the origin over HTTP/1.1. Can request smuggling be ignored?

**Answer:** No. You must verify the downgrade step and how the CDN converts headers, body lengths, and streams into HTTP/1.1.

**Scenario C.** After discovering two layers parse differently, operations turns on `Connection: close` at one hop. Is the bug fixed?

**Answer:** Cannot conclude so. You must fix or block the discrepancy-inducing input and confirm via testing that all layers agree on boundaries or uniformly reject.

**Scenario D.** A request contains both `Content-Length` and `Transfer-Encoding`, yet the frontend can pick one field per spec rules. How should the system edge handle it?

**Answer:** Defensive design should **reject the ambiguous combination** right at the edge. Relying solely on one layer interpreting it does not guarantee downstream layers interpret it identically.

## 11. Takeaways and Normative References

Request smuggling is a failure of **disagreement over HTTP message length/boundaries** across a multi-tier chain. When investigating an incident, trace **which bytes belong to which request at each hop**, how frames/chunks are processed, upstream connection reuse, and protocol version transitions. Sustainable remediation starts with strict parsers, consistent forwarding, and rejecting ambiguously framed requests.

Further reading in technical specifications:

- **RFC 9112 — HTTP/1.1:** message syntax, `Content-Length`, `Transfer-Encoding`, rules for determining message body length, and request smuggling.
- **RFC 9110 — HTTP Semantics:** field meanings and HTTP principles across protocol versions.
- **RFC 9113 — HTTP/2:** framing, malformed request handling, and header field rules.
- **RFC 9114 — HTTP/3:** message structure, header fields, and stream-based message transport.
