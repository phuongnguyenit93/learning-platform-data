# Distinguishing End-to-End Forwarded Fields from Per-Connection Fields

An HTTP request may traverse many layers before reaching an application: browser → CDN → reverse proxy → API gateway → origin server. Responses may also return along those same layers in reverse. At each layer, systems can terminate the current HTTP connection and establish a new one. Therefore, **not every received HTTP field should be forwarded verbatim**.

In this lesson, we distinguish two scopes commonly called **end-to-end** (*carrying semantics across multiple hops*) and **hop-by-hop / connection-specific** (*relevant only to a single hop or current connection*). Crucially, these are not two rigid boxes where every header name sits permanently unchanged. An intermediary can process, transform, add, or strip a field when **HTTP roles and rules** permit. Looking only at a header name and deciding “copy everything” or “delete everything” easily causes bugs.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the request–response journey through URLs, methods, statuses, headers, bodies, protocol versions, and connections, understanding field scope helps explain proxies, caching, redirects, content negotiation, message framing, and causes of transport errors.

After this lesson, you will be able to:

- Distinguish *message*, *hop*, *connection*, *end-to-end semantics*, and *connection-specific information*.
- Explain why a proxy must process HTTP/1.1 `Connection` and every field name listed in it.
- Classify by **semantics** fields like `Accept`, `Authorization`, `Cookie`, `Cache-Control`, `Content-Type`, and `ETag` versus `Connection`, `Keep-Alive`, `Upgrade`, `TE`, and `Transfer-Encoding`.
- Distinguish **hop field filtering** from **message/framing translation**, especially `Content-Length` and chunked coding.
- Understand how HTTP/2 and HTTP/3 replace HTTP/1.1 connection-specific fields with their own connection/stream controls.
- Analyze scenarios passing through proxies/CDNs that modify URIs, content, authentication, caching, or add `Via`/`Forwarded`.
- Write a conceptual Java snippet demonstrating safe header classification while recognizing the extra steps real parsers/gateways must perform.

## 1. Scope of an HTTP Field: Three Distinct Questions

Let's start with a flow crossing three connections:

~~~mermaid
flowchart LR
    C["Client"] -->|"Hop A: HTTP/2"| E["CDN / edge"]
    E -->|"Hop B: HTTP/1.1"| P["API gateway"]
    P -->|"Hop C: HTTP/1.1"| O["Origin"]
    O --> P
    P --> E
    E --> C
~~~

The request may still be viewed as “a GET request for the same resource” at the application level, yet **the bytes and fields transmitted on each hop need not be identical**.

For each header field, ask:

1. **Who must understand these semantics?** Client, origin, cache, authenticating proxy, or the two endpoints of a single connection?
2. **What is an intermediary allowed to do?** Relay the value unchanged, parse and regenerate, transform the representation, add its own metadata, or strip it before forwarding?
3. **Which protocol version is in use?** HTTP/1.1 uses `Connection` and byte-level framing rules; HTTP/2/3 use field blocks and their own frames/streams.

Example in a request:

~~~http
GET /catalog HTTP/1.1
Host: shop.example
Accept: application/json
Authorization: Bearer REDACTED_TOKEN
Connection: X-Edge-Trace
X-Edge-Trace: edge-123

~~~

- `Accept` states the client wants JSON. That is **representation-selection semantics**, generally still needed at the origin or whichever component handles content negotiation.
- `Authorization` carries credentials for the resource; a gateway may authenticate on the origin's behalf **under an authorized architecture**, yet it is not a connection-only field.
- `Connection` and `X-Edge-Trace` listed by it take effect only on **the current incoming request hop**.
- `Host` identifies the HTTP/1.1 request authority and must be handled per routing rules. It cannot be stripped unconditionally like a trace field; the gateway may need to regenerate authority for the next hop.

**Distinguishing scope does not replace distinguishing request/response direction.** `Accept` normally sits in requests yet carries end-to-end semantics; `ETag` normally sits in responses and also serves conditional requests through caches. Both HTTP/1.1 requests and responses can carry `Connection`, yet each value applies **only to its respective connection**.

## 2. The End-to-End Concept: Preserving **Semantics**, Not Copying Bytes

When calling a field **end-to-end**, we mean its information is meaningful to the message-processing target or components assigned HTTP processing duties across multiple hops. This is a helpful mental model, **not a universal rule that every proxy must forward every byte of every field untouched**.

Typical groups:

| Field | Role Crossing Multiple Hops | What Intermediaries Must Watch |
|---|---|---|
| `Accept`, `Accept-Language`, `Accept-Encoding` | Describes client's representation capabilities/preferences | Proxy/content negotiation may participate in variant selection |
| `Content-Type` | Media type of content being sent | If proxy transforms content, metadata may need updating |
| `Content-Encoding` | Representation content coding, e.g., gzip | Do not strip `gzip` while content remains gzipped |
| `Content-Language` | Language of the representation | If content is transformed/translated, metadata may become stale |
| `Authorization` | Credentials for HTTP authentication of the resource | Authorized auth proxy may handle; must protect tokens and trust boundaries |
| `Cookie` / `Set-Cookie` | Request cookies / response cookie instructions | Follow distinct rules; `Set-Cookie` must not be comma-joined as a list |
| `Cache-Control`, `Vary` | Storage/reuse policy and cache selection | Intermediary caches **must read and obey**, not merely forward |
| `ETag`, `Last-Modified` | Validators and metadata for conditional requests | When transforming representations, re-evaluate validators |
| `Location` | URI reference in responses, per status semantics | Gateways may rewrite per trusted config; never use unvalidated values |

Suppose the client sends:

~~~http
GET /guides HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

A CDN can retrieve a stored representation and respond directly without forwarding the request to the origin. This **does not violate the end-to-end semantics** of `Accept-Language` and `Accept-Encoding`; the CDN is acting as a cache selecting a matching response per `Vary` and caching semantics.

Therefore, saying “an end-to-end field **must reach the origin on the wire**” is overly simplistic. When a CDN serves a valid response from cache, the origin never receives that request at all. What must be preserved is **HTTP semantics and response correctness** at the client.

### 2.1. Copying Headers Does Not Guarantee Preserving Semantics

A proxy decompresses gzip from an origin:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 80
ETag: "items-gzip-v3"
~~~

Suppose after decompression, the JSON content is 200 bytes. If the proxy sends **raw JSON** to the client while leaving `Content-Encoding: gzip` and `Content-Length: 80` intact, the client will fail decompression and framing will mismatch.

A proxy that transforms content must re-evaluate related fields: `Content-Encoding`, `Content-Length`, `ETag`, `Content-Range` when ranges apply, `Vary`/cache metadata, and integrity fields if used. How much transformation is permitted also depends on HTTP policy, content-preservation rules, and directives such as `Cache-Control: no-transform`.

**Lesson:** End-to-end concerns **purpose and semantic consistency**, not prohibiting all transformations.

## 3. The Hop-by-Hop Concept: Strictly for the Current Connection

In HTTP/1.1, a **connection-specific** field or option serves only one connection between two HTTP peers. When an intermediary proxy is present, it does not automatically carry over as an option on the new connection.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant O as Origin
    C->>P: GET + Connection: X-Hop-Only
    Note over P: Parse Connection, strip X-Hop-Only
    P->>O: GET without X-Hop-Only field
    O-->>P: 200 OK
    P-->>C: 200 OK
~~~

In the example, `X-Hop-Only` might serve tracing between client and proxy, yet **has no valid meaning if copied automatically** to proxy–origin. If the origin needs tracing for hop B itself, the proxy can generate **new metadata** under an independent contract.

### 3.1. Connection-Specific Differs from “Only Appears in HTTP/1.1”

Some fields appear in HTTP/1.1 while carrying representation semantics, such as `Content-Type`. Some fields can appear in HTTP/2/3 while still addressing transport, such as `Content-Length` in valid contexts. Therefore:

- **Protocol version** dictates which fields are permitted on the wire.
- **Field semantics** dictate what must be preserved/interpreted.
- **Intermediary role** dictates how to process before forwarding.

These three questions must be asked independently rather than relying on fixed lists of “H1 headers” and “H2 headers”.

### 3.2. Fields Commonly Tied to a Single Hop

| Field/Option | Common Meaning in HTTP/1.x | Forwarding Behavior |
|---|---|---|
| `Connection` | List of connection options, names of hop-only fields | Never forward the received field verbatim; must process named fields |
| `Connection: close` | Connection must not be reused after completing message/response per rules | Does not mean the next connection must also close |
| `Keep-Alive` | Connection-retention parameters in HTTP/1.x implementations | Do not forward verbatim through proxies; invalid in HTTP/2/3 |
| `Proxy-Connection` | Non-standard legacy from some older clients/proxies | Do not use as a standard mechanism; gateways must handle safely |
| `Upgrade` | Proposes switching protocols on the current connection | Use only via valid handshake; never copy into H2/H3 |
| `TE` | Request expressing transfer-coding/trailer capability in hop context | HTTP/1.1: handle alongside `Connection`; HTTP/2/3 has a limited exception |
| `Transfer-Encoding` | HTTP/1.1 message transfer coding, such as `chunked` | Must process framing and regenerate for outgoing hop |

**`Trailer` is not a synonym for `TE` or `Connection`.** It names fields that may appear in the trailer section per message rules; intermediaries must handle trailers and their restrictions separately rather than assuming every trailer-related field is connection-specific.

## 4. `Connection` Rules in HTTP/1.1

`Connection` is a **list of tokens** (connection options):

~~~http
Connection: keep-alive, X-Trace-Hop
X-Trace-Hop: edge-17
Accept: application/json
~~~

Here:

- `keep-alive` is a connection option with corresponding legacy/semantic meaning.
- `X-Trace-Hop` is a **field name** marked by the sender as belonging to this hop.
- `Accept` is not listed, so it is not stripped under `Connection`.

### 4.1. Steps an Intermediary Must Take

For a valid HTTP/1.1 message, a forwarding intermediary must:

1. **Parse all `Connection` headers**, including multiple field lines if present; field names are case-insensitive.
2. **Identify connection options**, including field names appearing in the list.
3. **Strip each field named by `Connection`** from the message to be forwarded.
4. **Strip the received `Connection` header itself** before passing the message to the next hop.
5. **Strip or handle other connection-specific fields** per their rules, even if a legacy sender failed to list them properly.
6. **Regenerate new options/framing** for the outgoing connection, if needed and permitted by the protocol version.

This is a rule at the **hop boundary**, not “delete headers at the origin after processing”. If a proxy forwards before filtering, data meant for one connection has already leaked onto another.

### 4.2. Before/After Forwarding Example

**Client → proxy:**

~~~http
GET /catalog HTTP/1.1
Host: api.example
Connection: X-Edge-ID, keep-alive
X-Edge-ID: edge-17
Accept: application/json
Cache-Control: no-cache
User-Agent: StudyClient/1.0

~~~

**Proxy → origin, one potentially valid outcome:**

~~~http
GET /catalog HTTP/1.1
Host: api.example
Accept: application/json
Cache-Control: no-cache
User-Agent: StudyClient/1.0

~~~

Key points to notice:

- `Connection` and `X-Edge-ID` are **gone** on the subsequent hop.
- `Accept` remains so the origin understands the desired representation type.
- `Cache-Control` preserves cache request semantics; the proxy may also have processed the directive when making cache/revalidation decisions.
- `Host` in the example is preserved because the logical target authority did not change. In practice, a proxy may need to regenerate `Host` or `:authority` matching upstream and request-target rules.

**Do not treat this as the only transformation every proxy must produce.** If the proxy is a cache, it may return a response without forwarding at all. If it is a protocol gateway, it may need to translate request target, scheme, authority, and framing.

### 4.3. Token Names and Field Names Are Case-Insensitive

~~~http
Connection: x-hop-info
X-Hop-Info: temporary
~~~

The field `X-Hop-Info` is still designated by the option `x-hop-info`. A proxy must not miss it just because capitalization differs. At the same time, the proxy must not lowercase **values of every field**: `ETag`, tokens, boundaries, and many opaque values carry case-sensitive semantics.

### 4.4. Multiple Connection Lines

~~~http
Connection: keep-alive
connection: X-Hop-Info, TE
TE: trailers
X-Hop-Info: temporary
~~~

`Connection` has list grammar; an intermediary must consider **all options**, not only the first field line. This example lists `X-Hop-Info` and `TE`; the proxy must handle both as instructions for the incoming hop.

Do not apply this comma-splitting rule to every field. For example, `Set-Cookie` is not an ordinary comma-separated list, and `Expires=Wed, ...` contains a comma inside the date value.

### 4.5. Do Not Arbitrarily Turn End-to-End Fields into Hop-by-Hop

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN

~~~

This is an **abnormal/non-compliant request with respect to Connection option purpose**. `Authorization` carries credentials for the target resource; senders must not abuse `Connection` to claim it is meaningful only on the current hop. If proxy and origin handle it differently, authentication can become inconsistent.

A secure gateway should **detect and reject invalid/conflicting input** per policy, rather than assuming stripping credentials before the next hop is enough. Still, when handling a message with `Connection`, an intermediary must follow its duty to filter listed fields if it chooses to forward; it cannot leave a designated field intact as though `Connection` were absent.

## 5. Why “Hop-by-Hop” Does Not Mean “Drop Headers, Keep Body Untouched”

Connection-specific fields can affect **how HTTP/1.1 bytes are framed**. If you filter headers without transforming framing, you can corrupt content and even introduce security vulnerabilities.

### 5.1. Content-Length Determines Length in Valid Contexts

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

In this normal response, content is **5 ASCII bytes**. `Content-Length` is not a field to delete merely because it “relates to transport”. It defines content length and governs how the recipient finds message boundaries in HTTP/1.1.

If a proxy keeps the body `hello` intact and can transmit the response with valid `Content-Length: 5` framing, that value can be kept. If the proxy transforms the content, boundaries/framing must be regenerated appropriately. For bodyless methods/statuses such as `204 No Content`, `304 Not Modified`, or `HEAD` responses, special rules apply; **never assume seeing Content-Length guarantees a body**.

### 5.2. Transfer-Encoding in HTTP/1.1

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

~~~

This is a **textual illustration** of a chunked message. On the HTTP/1.1 wire, lines are delimited by CRLF; the logical body after dechunking is the five bytes `hello`, **excluding `5`, `0`, and framing CRLFs**.

If a gateway forwards this message onto a hop not using chunked:

- It must **parse/dechunk** on the incoming hop.
- It must construct the **exact content body** on the outgoing hop.
- It must emit valid framing for the outgoing version, such as `Content-Length: 5` if HTTP/1.1 with known length, or DATA frames if HTTP/2/3.
- It must never simply delete `Transfer-Encoding` while leaving chunk-size lines as application data.

### 5.3. Content-Encoding Is Another Layer

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

Here:

1. `Content-Type: application/json` says the representation is JSON.
2. `Content-Encoding: gzip` says the JSON bytes are gzip-encoded and must be decompressed to read JSON.
3. `Transfer-Encoding: chunked` says the **HTTP/1.1 message is transmitted chunked** on the current hop.

If a proxy only **dechunks**, it must still keep the gzip metadata because content bytes remain compressed. If the proxy is allowed to **decompress gzip**, it must update `Content-Encoding` and all related metadata. **Transfer coding and content coding cannot be renamed or deleted interchangeably.**

### 5.4. Dangerous Case: Both Transfer-Encoding and Content-Length

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

5
hello
0

~~~

Senders must not generate HTTP/1.1 messages carrying both `Transfer-Encoding` and `Content-Length`. This signals ambiguous framing that can be exploited if a front proxy and origin interpret message boundaries differently.

Under HTTP/1.1, when both appear, `Transfer-Encoding` takes framing precedence; yet **this does not mean accepting normally and forwarding as-is**. An intermediary handling this case must follow rules to strip the received `Content-Length`, dechunk/reframe properly, and may **reject** the request to mitigate request smuggling. A robust gateway normally rejects conflicting/hostile messages before proceeding.

## 6. Proxy Scenarios: Beyond Filtering Headers

### 6.1. Forward Proxy, Reverse Proxy, and Gateway Differ

| Role | What Does the Intermediary Do? | Example Impact on Fields |
|---|---|---|
| **Forward proxy** | Client explicitly routes requests through proxy to reach another target | Handles absolute-form request targets, regenerates `Host` when forwarding, filters connection-specific fields |
| **Reverse proxy** | Accepts requests as a public endpoint representing an origin | Chooses upstream, may rewrite authority, adds proxy metadata, filters hop options |
| **Gateway** | Translates protocols/interfaces between systems | Translates HTTP/1.1 ↔ HTTP/2/3, builds valid framing and field blocks |
| **Cache/CDN** | May serve stored responses or fetch from origin | Interprets `Cache-Control`, `Vary`, `Age`, and validators; need not forward requests |

Do not write logic claiming “every proxy must forward all end-to-end fields to the origin” when a proxy is serving from cache or authorized to handle authentication. Determine the **valid role** first.

### 6.2. Forward Proxy and Absolute-Form

Client sends through an HTTP/1.1 forward proxy:

~~~http
GET http://api.example:8080/items HTTP/1.1
Host: wrong.example
Accept: application/json

~~~

This example intentionally contains a **`Host` mismatching the request-target**. Upon receiving an absolute-form request-target, the proxy must determine authority from the **absolute URI**, ignore the conflicting `Host`, and generate an appropriate `Host` when forwarding. A forwarded message after processing might look like:

~~~http
GET /items HTTP/1.1
Host: api.example:8080
Accept: application/json

~~~

This is **translating target information**, not evidence that `Host` belongs in the hop-by-hop list like `Connection`. `Host` remains crucial for the authority of the outgoing hop.

### 6.3. CDN Serving a Response Instead of Origin

Client:

~~~http
GET /manual HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

The CDN has a cached gzip-compressed Vietnamese HTML copy with:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
Age: 15
~~~

These are illustrative fields only. The CDN must apply caching rules to check freshness, `Vary`, validators, and reuse rights. When validly satisfied from cache, **the request does not reach the origin**, yet the client still receives a semantically proper representation.

### 6.4. Proxy Transforming Content

Suppose a proxy modifies HTML to inject a banner (only when policy permits). Beyond content bytes, it must assess impacts on:

- New `Content-Length` or framing.
- `Content-Encoding` if previously gzip/Brotli compressed or if the proxy alters codings.
- Strong `ETag`, `Last-Modified`, and cache/validator conditions.
- `Content-Range` if the response involves range requests.
- Integrity/digest fields or message signatures, if present.
- `Cache-Control: no-transform` when applicable and representation-preservation constraints.

**Never alter a body while leaving stale metadata intact.** Nor can you claim “if a proxy sees end-to-end fields it may never transform anything”: transformation rights depend on standards and contracts.

## 7. `Via` and `Forwarded`: Information **About** Proxies Is Not `Connection`

This is a common point of confusion: a field added by a proxy is not automatically meaningful only on the current connection.

### 7.1. Via: Identifying Intermediaries Participating in the HTTP Chain

A proxy may append information about itself to `Via` per HTTP rules. Example:

~~~http
Via: 1.1 edge-proxy
~~~

Across multiple proxies, `Via` shows the chain of HTTP recipients/intermediaries. Its purpose is **forwarding information** for diagnostics and loop prevention. It is **not** a connection-specific field to be deleted merely because it contains the word “proxy”.

`Via` has its own grammar and intermediary obligations under HTTP Semantics. In operations, do not rely on a self-declared `Via` token as verified proof of proxy identity; combine with network/trust configuration.

### 7.2. Forwarded and X-Forwarded-*: Describing Original Client/Target

A reverse proxy may use:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=api.example
~~~

Or de facto non-standard fields such as:

~~~http
X-Forwarded-For: 192.0.2.10
X-Forwarded-Proto: https
X-Forwarded-Host: api.example
~~~

These illustrative values mean the proxy claims information about the client/protocol/host on an earlier hop. However, **external clients can also send fields with those exact names**. An application should trust them only when:

1. The request arrives from a proxy inside a configured **trust boundary**.
2. Edge proxies **strip or overwrite** values sent by untrusted clients.
3. Multi-hop chains are interpreted with an agreed algorithm, not by arbitrarily grabbing the first/last entry.
4. Hosts, schemes, and addresses are further validated against target policies.

Never use unvalidated `Forwarded` or `X-Forwarded-Host` to build password-reset URLs, `Location` redirects, tenant routing, or access controls.

### 7.3. Why Do `Via` and `Forwarded` Differ from `Connection`?

| Field | Purpose | Decision Scope |
|---|---|---|
| `Connection` | Options for the current HTTP/1.x connection | Must be processed/stripped at the hop boundary |
| `Via` | Information about HTTP intermediaries that participated in forwarding | May be appended/updated across hops per standard |
| `Forwarded` | Proxy-declared info about prior client/host/protocol | Trustworthy only per proxy configuration and verification policy |
| `X-Forwarded-*` | Implementation conventions for passing original context | Not automatically standardized or trustworthy just for having “Forwarded” |

**A field carrying “per-hop” information in a business sense does not make it a connection option under `Connection`.** You must examine the field's own rules and the intermediary's responsibilities.

## 8. Credential Security Across Multiple Hops

### 8.1. `Authorization` Holds Resource Credentials, Not Hop-Only by Default

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

A reverse proxy can:

- Forward the token to the origin over a protected connection, if architecture requires origin authentication.
- **Validate the token at the edge** and pass an identity assertion over a **protected, authorized** channel to the backend.
- Reject the request directly at the edge if invalid.

In every option, a clear trust boundary is essential. If the edge strips `Authorization` while the backend trusts an `X-User-ID` header that clients can forge, authorization breaks dangerously. Conversely, relaying raw Bearer tokens through untrusted hops or logging tokens is also risky.

### 8.2. `Proxy-Authorization` Belongs to Proxy Authentication

In forward-proxy architectures, `Proxy-Authorization` is meant for the **authenticating proxy**, whereas `Authorization` is meant for the **origin**. They have different rules; proxies must not accidentally leak proxy credentials to origins or unauthorized proxies.

Do not lump both fields into a crude rule “drop every field starting with Proxy-”. Follow authentication semantics and per-hop policy configurations.

### 8.3. `Cookie` and `Set-Cookie` Are Not Connection-Only Fields

~~~http
Cookie: sid=REDACTED; theme=dark
~~~

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
Set-Cookie: theme=dark; Path=/
~~~

Cookies can be sent automatically by clients per scope and cookie policy, and `Set-Cookie` can be sent by servers to update user-agent storage state. They **must not be stripped simply for traversing a proxy**, yet gateways/caches must still protect personal data and these fields per contract.

Specifically, **never merge multiple `Set-Cookie` lines into one comma-delimited list**. `Expires` syntax even contains commas in dates; “join all same-named headers” is unsafe.

### 8.4. Redirects Create a New Request, Not Same-Hop Forwarding

If the server returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

The client may choose to create a new request per redirect policy; **this is not the same message being forwarded by a proxy from one hop to the next**. If the new origin differs, do not automatically send `Authorization`, cookies, or sensitive bodies to the new target. `307` requires preserving the method if auto-followed, yet grants no authorization to share credentials.

Distinguishing **intermediary forwarding** from **redirect creating a new request** helps prevent token leaks when debugging multi-step journeys.

## 9. Cache, Vary, Age, and Date: Intermediaries **Process** End-to-End Semantics

A cache is not just a byte-copying pipe. It is an HTTP component responsible for interpreting storage directives and response selection.

### 9.1. Cache-Control Does Not Control TCP Connections

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Encoding
ETag: "guide-v4-gzip"
Content-Type: text/html
Content-Encoding: gzip
~~~

- `Cache-Control` states how the response may be stored/reused per caching rules.
- `Vary` states which request fields influenced representation selection.
- `ETag` is the validator for conditional requests.
- `Content-Encoding` describes the representation's bytes.

None of these four fields is `Connection: keep-alive`. `max-age=120` does not keep a socket open for 120 seconds.

### 9.2. CDNs Can Add or Update Age

A response served via a cache may carry:

~~~http
Age: 25
Via: 1.1 edge-proxy
~~~

`Age` represents the estimated age of the response under HTTP caching, while `Via` names the intermediary. Changing values across hops does not make them connection-specific headers: they serve **caching semantics and forwarding visibility**.

### 9.3. Requests with Authorization Require Special Shared-Cache Rules

Shared caches must not freely reuse responses to requests containing `Authorization`; HTTP Caching defines narrow permitted exceptions when responses carry specific directives. For sensitive user data, APIs should declare an explicit policy, e.g.:

~~~http
Cache-Control: private, no-store
~~~

With `Cookie` requests or `Set-Cookie` responses, caching is also not universally forbidden by default; apply caching rules and prevent cross-principal data mixing. **`Vary: Cookie` does not replace authentication, authorization, or safe caching policies.**

### 9.4. 304 Not Modified Carries No Content Yet Still Has Useful Fields

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v4-gzip"
Cache-Control: max-age=120
Vary: Accept-Encoding

~~~

`304` confirms cache conditions and carries no response content. These headers remain meaningful so caches can update metadata on stored representations. Therefore, never judge a field as hop-by-hop simply because the current message lacks a body.

## 10. HTTP/2 and HTTP/3: Connection Control Is No Longer `Connection`

HTTP/2 and HTTP/3 preserve the semantics of many HTTP fields, yet **field blocks and stream framing differ from HTTP/1.1**.

| Topic | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Start-line | Request line / status line | Pseudo-headers `:method`, `:path`, `:status`... | Corresponding pseudo-headers |
| Field names | Case-insensitive comparison; wire may use uppercase | Must transmit lowercase | Must transmit lowercase |
| `Connection` | Specifies connection options | **Forbidden** | **Forbidden** |
| `Keep-Alive`, `Proxy-Connection`, `Upgrade` | Semantic/historical roles in HTTP/1.x | H1-style **forbidden** | H1-style **forbidden** |
| `Transfer-Encoding` | Can use chunked | **Forbidden** | **Forbidden** |
| `TE` | Used per H1 semantics, watch `Connection` | Allowed only in **requests** with value `trailers` | Corresponding `trailers` request exception |
| `Content-Length` | Length and framing semantics per case | Can carry when appropriate; must match content bytes | Same |
| `Content-Encoding` | Can describe gzip/br | Still representation metadata | Still representation metadata |
| Connection control | Persistent/close, upgrade, H1 framing | Streams, frames, `GOAWAY`... | Streams and QUIC mechanisms, `GOAWAY`... |

### 10.1. Valid HTTP/2 Field Block Example

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /reports
accept: application/json
te: trailers
~~~

This is a **logical field block** as tools may display it, not raw HTTP/2 byte encoding. `te: trailers` is the **exception** for the `TE` field in H2 requests; there is no `connection: TE` here.

### 10.2. Invalid Example in HTTP/2/3

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /reports
connection: keep-alive
transfer-encoding: chunked
~~~

Both `connection` and `transfer-encoding` are forbidden in HTTP/2/3. Recipients/gateways must not accept them as an optimization for connection reuse or HTTP/1.1 chunking. This is a malformed message under the respective rules; never “fix” it by simply reading them as in HTTP/1.1.

### 10.3. What Must a Version-Translating Gateway Do?

Suppose client ↔ edge uses HTTP/2, and edge ↔ origin uses HTTP/1.1:

1. Read H2 pseudo-headers (`:method`, `:scheme`, `:authority`, `:path`), determine target, and generate syntactically valid H1 request-target/`Host`.
2. Relay fields carrying application/representation semantics when appropriate.
3. Strip connection-specific fields invalid in the target version.
4. Translate body from DATA frames to valid H1 framing (or vice versa).
5. Check `Content-Length` if present and handle bodyless conditions.
6. Handle trailers according to both peers' capabilities, without confusing them with framing-control headers.
7. Manage separate lifecycles of H2 and H1 connections; never assume `Connection: close` upstream means immediately closing the H2 client connection.

This is why an HTTP-translating proxy **must understand the protocol**, rather than simply replacing the string `HTTP/1.1` with `HTTP/2` and copying fields.

## 11. Security Incidents: Different Header Parsing Across Layers

### 11.1. Request Smuggling from Inconsistent Parsing

~~~http
POST /submit HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

5
hello
0

~~~

If the edge proxy determines request end via chunked while the origin uses a different `Content-Length`, leftover or missing bytes can be spliced into the next request. This is the general model of **HTTP request smuggling**.

Defenses:

- Strict parsers at every hop; reject conflicting framing.
- Never forward both framing indicators.
- Check for duplicate/conflicting `Content-Length` and `Transfer-Encoding`.
- Dechunk/reframe when changing hops; never pass old transfer-coding bytes as content.
- Test consistency across CDN, ingress, gateway, and origin during upgrades.

### 11.2. Abusing Connection Options to Drop Credentials

~~~http
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN
~~~

As analyzed, this is not a valid way to control tokens. If layer A authenticates using `Authorization` and layer B strips that field before forwarding while layer C trusts another identity header, access-control discrepancies can arise.

**Mitigation:** authenticate messages under one clear model; trust identity metadata only when generated by an authorized proxy over a protected channel; reject abnormal input; never let attackers control credential-filtering rules.

### 11.3. Host and Forwarded Exploited to Alter Targets

If a reverse proxy constructs absolute URLs from unvalidated `Host` or `X-Forwarded-Host`, attackers can manipulate `Location`, password-reset links, or tenant selection. Risk reduction:

- Allowlist valid authorities per app/tenant.
- Edge proxies normalize forwarded fields from trusted sources.
- Configure public base URLs for sensitive flows.
- Validate host/scheme/port when resolving redirects.

This is a **trust boundary**, not merely labeling `Host` as end-to-end and letting it pass through.

### 11.4. Header Injection and Duplicate Values

HTTP field names are **case-insensitive**, yet value syntax and combinability vary:

- `Connection` is a token list; all valid values must be read.
- `Set-Cookie` is an exception; never fold into a comma-separated list.
- `Host` in HTTP/1.1 must have exactly one valid line.
- Duplicate/conflicting `Content-Length` must be handled under framing rules, not by arbitrarily picking first/last.
- `Authorization` and opaque fields must not have values normalized arbitrarily.

Differences between proxy and origin parsers cause both security and compatibility bugs. For invalid inputs, prefer **explicit rejection** over silent fixes in non-standard order.

## 12. Java 11+ Practice: Simulating a Field-Filtering Plan When Forwarding

The example below illustrates how a component **already holding parsed header data** can collect names listed by `Connection`. It makes no network calls, modifies no HTTP bytes, and **is not a complete proxy**.

~~~java
import java.net.http.HttpHeaders;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class HeaderForwardingScopeDemo {
    // Connection-specific field names requiring special handling in HTTP/1.1.
    private static final Set<String> HOP_NAMES = Set.of(
        "connection", "keep-alive", "proxy-connection",
        "te", "transfer-encoding", "upgrade"
    );

    static Set<String> namesToProcess(HttpHeaders headers) {
        Set<String> names = new LinkedHashSet<>(HOP_NAMES);

        // Using split(",") here only because Connection is a token list.
        for (String line : headers.allValues("Connection")) {
            Arrays.stream(line.split(","))
                .map(String::trim)
                .filter(token -> !token.isEmpty())
                .map(token -> token.toLowerCase(Locale.ROOT))
                .forEach(names::add);
        }
        return names;
    }

    public static void main(String[] args) {
        HttpHeaders incoming = HttpHeaders.of(
            Map.of(
                "Connection", List.of("X-Hop-Trace, keep-alive"),
                "X-Hop-Trace", List.of("edge-17"),
                "Accept", List.of("application/json"),
                "Content-Type", List.of("application/json"),
                "Cache-Control", List.of("no-cache")
            ),
            (name, value) -> true
        );

        Set<String> hop = namesToProcess(incoming);
        List<String> otherNames = new ArrayList<>();

        incoming.map().forEach((name, values) -> {
            String lower = name.toLowerCase(Locale.ROOT);
            if (hop.contains(lower)) {
                System.out.println("PROCESS / REMOVE: " + name);
            } else {
                otherNames.add(name);
                System.out.println("NOT REMOVED AS HOP FIELD: " + name);
            }
        });
        System.out.println("Other names: " + otherNames);
    }
}
~~~

Conceptual output:

- `Connection` and `X-Hop-Trace` are marked to be **processed/stripped at the hop boundary**.
- `Accept`, `Content-Type`, and `Cache-Control` are **not** stripped merely for passing through a proxy.
- `HOP_NAMES` identifies fields requiring H1-rule handling, yet **is insufficient** to decide how to build a complete new HTTP request/response.

### 12.1. Limitations of the Example

1. `HttpHeaders.of` only constructs API-level values; it **does not validate wire messages**.
2. Using `String.split(",")` only **illustrates `Connection`'s token-list grammar**; production parsers must validate tokens, empty values, byte limits, and invalid fields.
3. `namesToProcess` must **never** be used to silently strip `Host` or `Authorization` if an attacker places them inside `Connection`; such messages require security validation/rejection per policy and standard.
4. It performs no framing conversion: `Transfer-Encoding: chunked` requires dechunking/reframing, not just deleting the header line.
5. It does not handle `Set-Cookie`, trailers, forwarded fields, signatures/integrity, authentication, or caching. Each has its own rules.
6. Over HTTP/2/3, `Connection` and H1 connection-specific fields are forbidden; **never run an H1 filter model as though they were valid H2 fields**.

### 12.2. Java HttpClient Manages Connections Automatically

A modern Java request normally supplies only application data:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest req = HttpRequest.newBuilder(
        URI.create("https://api.example/reports"))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

The JDK HTTP client manages framing, pooling, and many connection-specific headers per its API contract. Avoid manually adding `Connection: keep-alive` or `Transfer-Encoding: chunked` to ordinary requests to optimize performance; they may be restricted by the library and depend on the negotiated version.

## 13. Debugging Across Multiple Hops

A “missing header” bug can only be diagnosed properly after identifying **which header**, **which direction**, and **which hop**.

### 13.1. Investigation Steps

1. **Map the path**: browser → CDN → gateway → origin; which layers does the response traverse in reverse?
2. **Record each hop's version**: HTTP/1.1, HTTP/2, HTTP/3; is there a downgrade/upgrade at the gateway?
3. **Identify the field and its semantics**: target/authority, authentication, representation, cache, connection, trailer.
4. **Check `Connection` on H1 only**: were all options and named fields stripped properly before forwarding?
5. **Check framing**: `Content-Length`, `Transfer-Encoding`, chunked, body bytes; was reframing performed across version translation?
6. **Check transformations**: did a proxy decompress, rewrite Location, serve from cache, change authority, or attach forwarded fields?
7. **Check trust**: do `Authorization`, `Cookie`, `Forwarded`, and `X-Forwarded-*` come from valid sources and scopes?
8. **Check status/cache**: status code, `Vary`, `ETag`, `Cache-Control`, `Age`; was it served from cache instead of origin?
9. **Compare both sides of each hop**, rather than looking at a single access log. Redact tokens/session IDs in records.

### 13.2. Symptom Table

| Symptom | What to Check | Usually Correct Explanation |
|---|---|---|
| `X-Hop-Trace` missing at origin | `Connection: X-Hop-Trace` from client | Proxy behaved properly by stripping hop-only field |
| `Accept-Encoding` disappeared before origin | Proxy/content negotiation/recompression policy | Never assume this field is hop-by-hop; determine why it was changed |
| Client sees chunk-size bytes as text | `Transfer-Encoding` in H1 and framing conversion | Proxy stripped header without dechunking body |
| H2 stream fails with malformed message | `connection`, `keep-alive`, `transfer-encoding` | H1 connection-specific field leaked into H2 |
| `Content-Length` mismatches body | Proxy body transform/compression/dechunking | Framing/metadata was not regenerated |
| Request gets `400` at edge | Duplicate `Host`, conflicting framing, invalid Connection options | Gateway rejecting malformed input is expected behavior |
| Valid token yet origin rejects | `Authorization`, auth termination policy | Edge may have authenticated or stripped token; align trust model |
| Client receives another user's data | Shared cache, `Authorization`, `Cookie`, `Cache-Control` | Cache/authorization policy bug, not a keep-alive issue |
| `X-Forwarded-Host` has unexpected domain | Trusted proxy chain, client-injected fields | Never trust forwarded fields not normalized at the edge |
| Gzip response fails JSON parser | `Content-Encoding` and actual bytes across hops | Proxy transformed body while leaving mismatched metadata |
| `Via` changes between calls | Intermediary/caching chain | `Via` is forwarding info, not like `Connection` |
| HTTP/1.1 keeps closing sockets | `Connection: close`, framing, idle timeouts | Does not mean user logged out or cookies expired |

### 13.3. Two-Hop Transcript Example

**Hop A — request sent by client:**

~~~http
GET /data HTTP/1.1
Host: api.example
Connection: X-Hop-ID
X-Hop-ID: client-proxy
Accept: application/json
Accept-Encoding: gzip

~~~

**Hop B — proxy sending to origin:**

~~~http
GET /data HTTP/1.1
Host: api.example
Accept: application/json
Accept-Encoding: gzip
Via: 1.1 edge-proxy

~~~

Notably, `X-Hop-ID` is stripped, while `Via` is added per intermediary semantics. `Accept-Encoding` remains needed so the origin can pick a gzip variant if appropriate. If the origin's response is cached at the proxy, later requests might not hit the origin; caching semantics must still hold.

## 14. Practice Exercises with Solutions

### Exercise A — Which Field Is Removed When Forwarding?

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Local-Debug
X-Local-Debug: edge-only
Accept: application/json

~~~

**Question:** Does the proxy keep `X-Local-Debug` when forwarding to origin? What about `Accept`?

**Solution:** It must strip `Connection` and `X-Local-Debug`; `Accept` still carries the client's JSON preference so it is not stripped just for passing through a hop.

### Exercise B — Case Insensitivity

~~~http
Connection: x-edge-flag
X-Edge-Flag: 1
~~~

**Question:** Do the two names match?

**Solution:** Yes. HTTP field names and connection option tokens are compared case-insensitively. The proxy must treat `X-Edge-Flag` as a field designated by Connection.

### Exercise C — Confusing End-to-End with Copying Every Byte

A proxy receives a gzip response, decompresses it, and sends raw JSON while keeping:

~~~http
Content-Encoding: gzip
Content-Length: 70
~~~

**Question:** Is this implementation correct?

**Solution:** Wrong. `Content-Encoding` and content length must match the bytes the client actually receives. Proxies may need to update metadata/framing, validators, and cache conditions when transforming; never leave fields causing a contradictory message.

### Exercise D — Connection: close Through a Proxy

An HTTP/1.1 client sends `Connection: close` to a proxy; the proxy connects to the origin using a persistent pool.

**Question:** Must the proxy also send `Connection: close` to the origin?

**Solution:** No. `close` applies to the client–proxy connection. The proxy manages upstream connections independently and emits connection options suitable for its own hop.

### Exercise E — HTTP/2 Receiving Connection

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /data
connection: keep-alive
~~~

**Question:** Is this valid?

**Solution:** No. HTTP/2 forbids `Connection` and H1-style connection-specific fields. Endpoints must use native frame/stream mechanisms, not `Connection: keep-alive`.

### Exercise F — TE Exception in HTTP/2

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /stream
te: trailers
~~~

**Question:** Must `connection: TE` be added as in HTTP/1.1?

**Solution:** No. `TE: trailers` is an exception in HTTP/2 requests. `Connection` is forbidden; adding it makes the message invalid.

### Exercise G — TE Differs from Accept-Encoding

A request has `TE: trailers` and `Accept-Encoding: gzip`.

**Question:** Which field indicates the client can receive gzip content?

**Solution:** `Accept-Encoding`. `TE` serves transfer/trailers in connection context; it does not replace `Accept-Encoding`.

### Exercise H — Translating Chunked to HTTP/2

A proxy receives an H1 chunked response, deletes `Transfer-Encoding`, and places the full lines `5`, `hello`, `0` into an H2 DATA frame.

**Question:** Is this right?

**Solution:** Wrong. The proxy must dechunk and send only **content bytes** (`hello` in this example) via H2 DATA frames, constructing a valid H2 field block. H1 chunk markers are not application content.

### Exercise I — Transfer-Encoding and Content-Length Together

~~~http
POST /submit HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 120
~~~

**Question:** Can we arbitrarily pick Content-Length to avoid decoding chunked?

**Solution:** No. Senders must not create messages containing both. Gateways should reject conflicting input or enforce strict framing rules; never forward with two differing interpretations due to request smuggling risk.

### Exercise J — Is Via Connection-Specific?

~~~http
Via: 1.1 edge-proxy
~~~

**Question:** Since this information was added by a proxy, must it be deleted at the next hop like `Connection`?

**Solution:** No. `Via` carries information about the intermediary chain and has its own rules; it does not become connection-specific just because a proxy generated it.

### Exercise K — Is Forwarded Automatically Trustworthy?

An external client sends:

~~~http
X-Forwarded-Host: admin.example
~~~

**Question:** Can the backend immediately use this value to grant access to the admin tenant?

**Solution:** No. The field can be spoofed by the client. Only trust values normalized by a trusted proxy, paired with authority/tenant validation and independent authentication/authorization.

### Exercise L — Cache Does Not Forward Request

A CDN serves a valid cached copy per `Vary: Accept-Language` without calling the origin.

**Question:** Does this violate `Accept-Language` having end-to-end semantics?

**Solution:** No. A cache is permitted to return a valid response under HTTP Caching without forwarding the request, provided `Vary`, freshness, authorization, and related conditions are properly checked.

### Exercise M — Cookie and Set-Cookie

An origin response contains two lines:

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/
~~~

**Question:** Can the gateway merge them into one line with a comma to “optimize”?

**Solution:** No. `Set-Cookie` has special syntax rules; comma-separated merging can break cookies. Keep each value separate per protocol and library APIs.

### Exercise N — Authorization Checked by Proxy

An edge proxy validates a Bearer token and does not forward the raw token to origin, instead passing identity over a controlled upstream channel.

**Question:** Does this automatically violate “end-to-end field”?

**Solution:** Not automatically. A proxy can be delegated as an authentication service, provided there is a **trusted and secure contract** between proxy and origin preventing clients from spoofing identity metadata. If the origin needs to verify the token directly, do not drop the token without replacing it via a clearly designed mechanism.

### Exercise O — Does Closing a Connection Clear Login Sessions?

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 2

OK
~~~

**Question:** Must the client delete cookies/sessions after this response?

**Solution:** No. `Connection: close` only governs the current H1 connection lifetime. Cookies/sessions and login state are managed by application mechanisms and fields such as `Set-Cookie`.

## 15. Checklist and Reference Sources

When distinguishing end-to-end forwarded fields from per-connection fields, remember **three layers of responsibility**:

~~~text
1. MESSAGE SEMANTICS
   method, status, Accept, Content-Type, Authorization,
   Cookie, Cache-Control, ETag, Location...
   => Preserve true meaning per the intermediary's role.

2. HOP / CONNECTION CONTROL
   HTTP/1.1: Connection options, Keep-Alive, Upgrade,
   TE, Transfer-Encoding...
   => Process / strip at hop boundary, regenerate if needed.

3. FRAMING / PROTOCOL CONVERSION
   Content-Length, chunked, HTTP/2 DATA frames, HTTP/3 streams
   => Translate bytes and boundaries per protocol.
~~~

Short checklist:

1. **Right scope:** Does this field carry meaning for the resource/representation or only the connection between two HTTP peers?
2. **Right version:** HTTP/1.1 can carry `Connection`; HTTP/2/3 forbid H1-style connection-specific fields.
3. **Right filtering step:** Did the intermediary parse all `Connection` headers and strip listed fields plus `Connection` itself?
4. **Right bytes:** Were chunked bodies dechunked/reframed across hops, and metadata updated if bodies were transformed?
5. **Right trust:** Are `Authorization`, `Cookie`, `Forwarded`, and `X-Forwarded-*` handled per policy and trusted sources?
6. **Right caching:** Are `Cache-Control`, `Vary`, `Age`, and `ETag` interpreted rather than blindly copied or dropped?
7. **Right timing:** Do not confuse closing a connection with logout or retry, and do not confuse redirect with proxy forwarding.

**Conclusion:** End-to-end information must preserve **accurate semantics** across the HTTP system, yet need not be copied byte-for-byte through every proxy. Connection-specific information belongs solely to **the current connection**, so it must be handled at each hop boundary. A well-built gateway not only filters field names, but also understands framing, protocol versions, caching, and security boundaries.

### Normative Sources and Further Reading

- [RFC 9110 — HTTP Semantics, Section 7.6: Message Forwarding](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6): intermediary responsibilities and message forwarding.
- [RFC 9110 — Section 7.6.1: Connection](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1): connection options, stripping named fields, and usage limits.
- [RFC 9110 — Section 6: Message Abstraction](https://www.rfc-editor.org/rfc/rfc9110.html#section-6): message structure, content, and trailer fields.
- [RFC 9110 — Section 8: Representation Data and Metadata](https://www.rfc-editor.org/rfc/rfc9110.html#section-8): `Content-Type`, `Content-Encoding`, and validators.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Transfer-Encoding`, `Content-Length`, persistent connections, and parsing safety.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): connection-specific header restrictions, `TE: trailers`, field blocks, DATA frames, and streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): QUIC streams, field sections, and connection-specific field rules.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, `Age`, validators, and cache response selection.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): syntax and model for proxy-forwarded information.
- [RFC 6455 — WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): example HTTP/1.1 connection using `Upgrade`.
