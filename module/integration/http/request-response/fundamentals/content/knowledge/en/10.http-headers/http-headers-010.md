# Connection and Fields Meaningful Only on a Single Hop

An HTTP request may travel directly from client to server, yet may also pass sequentially through a forward proxy, reverse proxy, gateway, load balancer, or CDN. These intermediary components do not necessarily share **one HTTP connection**. Therefore, we must distinguish information meant for **the final message processor** from information meaningful only to **the two peers exchanging on the current connection**.

In HTTP/1.1, the `Connection` field is a key mechanism for indicating **connection options** and **names of hop-by-hop fields**. A proxy must not blindly forward those options to the next hop. On the other hand, treating every transport-related field as hop-by-hop and stripping it arbitrarily can break framing, caching, or authentication.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, aiming to understand the full request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections. Knowing `Connection` helps you read HTTP/1.1 accurately, diagnose proxy bugs, handle HTTP/2–HTTP/3 differences, and recognize risks such as request smuggling.

After this lesson, you will be able to:

- Distinguish **hop**, **connection**, **request–response**, and **end-to-end information**.
- Explain the syntax and effective scope of `Connection`, `close`, `keep-alive`, and field names listed inside `Connection`.
- State how a proxy must handle connection-specific fields before forwarding a message.
- Distinguish `Keep-Alive`, `Upgrade`, `TE`, `Transfer-Encoding`, `Trailer`, `Content-Length`, and `Content-Encoding`.
- Compare HTTP/1.1 connection mechanisms with HTTP/2 and HTTP/3, including the `TE: trailers` exception.
- Apply safe framing principles when encountering `Transfer-Encoding` alongside `Content-Length` or conflicting values.
- Practice reading/extracting connection options in Java and solving real-world proxy scenarios.

## 1. What Is “One Hop” in HTTP?

Picture the following flow:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTP connection A"| P["Reverse proxy"]
    P -->|"HTTP connection B"| O["Origin server"]
    O -->|"Response on B"| P
    P -->|"Response on A"| C
~~~

In the diagram, the client connects to the proxy over **connection A**; the proxy connects to the origin over **connection B**. These are two separate HTTP hops, even though both messages may represent the same business operation.

- On hop A, the proxy is the **recipient** of the request from the client.
- On hop B, the proxy becomes the **sender** of the request to the origin.
- In the response direction, the origin returns over hop B, and the proxy constructs/relays the response over hop A.
- Each hop can use a different protocol version and connection mechanism: for example, client ↔ proxy uses HTTP/2 while proxy ↔ origin uses HTTP/1.1.

A **hop** is not synonymous with a TCP packet or a single socket read. One HTTP/1.1 connection can carry multiple sequential request–response exchanges; HTTP/2 and HTTP/3 can multiplex multiple streams. Nor should you view the entire system as having one “connection from browser to backend” when a proxy terminates the protocol in the middle.

### 1.1. End-to-End and Hop-by-Hop

| Criterion | End-to-End Information | Hop-by-Hop / Connection-Specific Information |
|---|---|---|
| Primary consumer | Parties responsible for content or message semantics across hops | Two endpoints of the **current** HTTP connection |
| Purpose | Describes request, response, representation, caching, authentication... | Controls connection options, transfer codings, or protocol upgrades on that hop |
| When a proxy is present | Preserves semantics per HTTP rules and proxy role; some fields may be legitimately processed/transformed | Never forwarded verbatim to another hop |
| Examples | `Accept`, `Content-Type`, `ETag`, `Cache-Control` | `Connection`, options listed by it, and connection-specific fields like `Keep-Alive`, `Upgrade` |

**“End-to-end” does not mean proxies are forbidden from touching the field in all cases.** For example, a proxy/cache can process `Cache-Control` or transform representations when permitted. The key point is that they are **not stripped simply for relating to the current connection**. Conversely, `Connection` is not resource metadata that the origin should receive verbatim from the client.

## 2. `Connection`: Syntax, Connection Options, and Scope

Under HTTP/1.1, `Connection` has a value consisting of a **comma-separated list of connection options**:

~~~http
Connection: close
~~~

~~~http
Connection: keep-alive, X-Hop-Trace
X-Hop-Trace: edge-17
~~~

Items `close`, `keep-alive`, and `X-Hop-Trace` are **tokens**. Option names are handled **case-insensitively**; `Connection: Close` and `Connection: close` carry the same option name. Still, do not lowercase all values of every HTTP field: credentials, entity tags, and certain parameters have their own rules.

Two forms to distinguish inside `Connection`:

1. **A connection option with defined semantics**, such as `close`.
2. **The name of a field meant solely for the current hop**; the sender lists that name so the recipient/intermediary knows to remove it when forwarding, such as `X-Hop-Trace`.

In the example above, `X-Hop-Trace` **does not automatically become an HTTP standard**. It is simply an illustrative field explicitly marked by the sender as belonging only to the current connection.

### 2.1. Connection Lists Field Names, Not Field Values

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Debug-Hop, close
X-Debug-Hop: edge-only
Accept: application/json

~~~

`Connection` contains **the name `X-Debug-Hop`**, while the value `edge-only` sits in its own field line. When the proxy handles forwarding, it must recognize the designated name and strip the corresponding field. Do not misread `Connection` as a list of “values to forward”.

### 2.2. Field Names May Vary in Casing

~~~http
Connection: x-debug-hop
X-Debug-Hop: edge-only
~~~

Both spellings point to **the same field name**. If a proxy searches for `"x-debug-hop"` using case-sensitive comparison, it may miss the field that needs to be stripped. HTTP field names are case-insensitive in both HTTP/1.1 and HTTP/2/3 semantics; HTTP/2/3 specifically require **transmitting field names in lowercase**.

### 2.3. Multiple Connection Field Lines

In HTTP/1.1, `Connection` has list syntax:

~~~http
Connection: keep-alive
connection: X-Hop-Trace, TE
~~~

A parser/gateway must inspect **all valid Connection values**, not only take `firstValue` of one line. For a Connection token list, the parser can split on commas and validate each token per grammar; that **does not** mean every HTTP header can be split on commas. For instance, `Set-Cookie` is a major exception.

### 2.4. Do Not Use Connection to Arbitrarily Mark End-to-End Fields

A sender **must not generate** connection options matching field names meant for all recipients of the message, such as `Content-Type`, `Authorization`, or `Host` in an ordinary request.

Suspicious example:

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN

~~~

This is **not a pattern any sender should produce**. It can cause inconsistent processing when a proxy strips `Authorization` while another layer still treats the request as authenticated. Gateways should apply strict validation and **reject abnormal messages** rather than inventing arbitrary “keep/drop security field” heuristics.

## 3. Most Important Rule: What Must an Intermediary Do Before Forwarding?

For HTTP/1.1, when an intermediary forwards a message, it must act according to `Connection` semantics:

1. **Read and parse `Connection`** of the incoming message, including multiple field lines if present.
2. **Identify all connection options** in the list and the field names they designate.
3. **Strip every named field**, along with the received `Connection` field itself, before forwarding.
4. **Process known connection-specific fields** and framing on the incoming hop rather than blindly copying them to the next hop.
5. If new connection options need to be sent, **regenerate them for the outgoing hop** according to the protocol version and capabilities of both peers on that hop.

### 3.1. Example of Stripping Fields Across a Reverse Proxy

Message client → proxy:

~~~http
GET /inventory HTTP/1.1
Host: api.example
Connection: X-Trace-Hop, keep-alive
X-Trace-Hop: edge-17
Accept: application/json
User-Agent: LessonClient/1.0

~~~

A request **may** be sent by the proxy to the origin as:

~~~http
GET /inventory HTTP/1.1
Host: api.example
Accept: application/json
User-Agent: LessonClient/1.0

~~~

`Connection` and `X-Trace-Hop` were removed because they applied to the client–proxy connection. `Accept` retains its meaning for the representation the client wants. `Host` in the example is preserved per a specific gateway config; another reverse proxy might need to regenerate the proper upstream authority per routing rules. **Do not use this example to conclude proxies always copy `Host` unchanged.**

### 3.2. Why Must the Connection Header Itself Also Be Removed?

Suppose the proxy removes `X-Trace-Hop` yet still forwards:

~~~http
Connection: X-Trace-Hop
~~~

The origin or next proxy might interpret that connection option as applying to the **new connection**, even though it applied only to the previous connection. This is a **hop metadata leak**. Therefore, the proxy must remove the received `Connection` and emit appropriate fields of its own if the outgoing protocol needs them.

### 3.3. Never Simply “Delete Transfer-Encoding” and Forward Raw Bytes

Suppose the HTTP/1.1 input is chunked. The proxy receives:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

~~~

If the proxy simply deletes the `Transfer-Encoding` line while keeping the `5`, `0`, and CRLF bytes of chunking in an output that does not declare chunked, the recipient may misread the content or message boundaries.

An intermediary must **parse incoming framing**, recover the content per rules, and then **generate valid framing for the outgoing hop**. Filtering headers and transforming bytes/framing are related steps that **cannot substitute for each other**.

## 4. HTTP/1.1 Connection Management: Persistent by Default and the close Option

### 4.1. One Connection, Multiple Requests and Responses

HTTP/1.1 uses **persistent connections** by default when protocol conditions permit, allowing multiple request–response exchanges to share one transport connection without re-establishing it per request.

~~~text
Client                         Server
  |------ GET /a ------------->|  Connection A
  |<----- 200 /a --------------|
  |------ GET /b ------------->|  Still Connection A
  |<----- 200 /b --------------|
  |------ GET /c ------------->|  Can still be A
  |<----- 200 /c --------------|
~~~

Crucial condition: both sides must know **where the current message ends**. If a response has no clear content delimitation other than closing the connection, that connection cannot normally be kept open to read subsequent responses.

### 4.2. What Does `Connection: close` Say?

Request:

~~~http
GET /reports HTTP/1.1
Host: api.example
Connection: close

~~~

or response:

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 5

hello
~~~

`close` announces that **the current connection will not be kept open for additional requests after the corresponding message**. The recipient should not send new requests on a connection marked to close. It does not mean severing the socket abruptly before finishing sending/reading the body; the message must still be transmitted with proper framing.

A response with `Connection: close` also does not mean “close login session” or “delete cookies”: managing **HTTP connections** differs from managing **application sessions**.

### 4.3. Is `Connection: keep-alive` Mandatory in HTTP/1.1?

No. **HTTP/1.1 is persistent by default** under valid conditions, so clients need not add `Connection: keep-alive` to every request to ask for connection reuse.

~~~http
GET /items HTTP/1.1
Host: api.example

~~~

The request above can still be handled on a persistent connection. `Connection: keep-alive` is commonly a leftover from HTTP/1.0 compatibility mechanisms and legacy implementations. Do not assume “no keep-alive → every request opens a new TCP connection”.

### 4.4. `Keep-Alive`: Legacy Timing/Request-Count Parameters

Some HTTP/1.x systems send:

~~~http
Connection: keep-alive
Keep-Alive: timeout=5, max=100
~~~

These parameters are **implementation/historical hints**, not a universal promise every HTTP/1.1 client/server is forced to obey. Connections can still be closed by servers, proxies, networks, idle timeouts, restarts, or security policies.

`Keep-Alive` is treated as connection-specific and must not be carried verbatim into HTTP/2/3. Never use `timeout=5` to assume the browser connection will survive exactly five seconds or that the 101st request will definitely fail.

### 4.5. How Does HTTP/1.0 Differ?

Historically, HTTP/1.0 closed the connection after each response unless both sides negotiated a compatible keep-alive mechanism. Legacy HTTP/1.0 implementations and proxies did not always understand `Connection` completely, so passing keep-alive options through intermediaries required care.

For modern systems, rely on protocol specs and actual client/server behavior rather than imposing legacy connection tuning onto HTTP/2/3.

## 5. Fields Frequently Seen Around Connection

The following fields frequently appear in single-hop control or transfer descriptions:

| Field/Value | Primary Role | Notes When Proxying or Changing Versions |
|---|---|---|
| `Connection` | Declares connection options and connection-specific field names | HTTP/1.x only; must be stripped when forwarding to another hop |
| `Connection: close` | Indicates connection will not stay open after current message | Not user-session lifetime |
| `Keep-Alive` | Connection-retention parameters in certain HTTP/1.x mechanisms | Not an end-to-end header; invalid in HTTP/2/3 |
| `Proxy-Connection` | **Non-standard** compatibility header historically used by some clients/proxies | Do not rely on it in place of `Connection`; strip at gateways |
| `Upgrade` | Proposes upgrading protocol on HTTP/1.1 connection | Requires `Connection: Upgrade` in related exchanges; do not copy verbatim to HTTP/2/3 |
| `TE` | Client states accepted transfer-codings/trailers in protocol context | Connection-specific in HTTP/1.1; HTTP/2/3 permits only `TE: trailers` in requests |
| `Transfer-Encoding` | Transfer codings applied to transmit HTTP/1.1 content, e.g., `chunked` | Must handle framing; `Transfer-Encoding: chunked` is forbidden in HTTP/2/3 |
| `Trailer` | Declares **field names expected in the trailer section** | **Not synonymous** with `TE` or the trailer section itself; follow trailer rules |

**Avoid a false conclusion:** “Whenever a field relates to HTTP transport, just delete it.” `Content-Length` also serves framing yet must not be treated as a connection-specific option you can drop without considering the body. `Content-Encoding` describes **representation coding** and generally must be preserved so the client decodes content accurately.

### 5.1. `Proxy-Connection` Does Not Replace Standard Connection

An example sometimes seen in legacy environments:

~~~http
Proxy-Connection: keep-alive
~~~

`Proxy-Connection` is a non-standard workaround that appeared in older proxy ecosystems. **Never generate** it in modern clients as part of standard HTTP. Gateways must safely handle obsolete connection-specific fields so they do not leak through to origins as application data.

### 5.2. `Proxy-Authorization` and `Proxy-Authenticate` Follow Auth Scopes

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="forward-proxy"
Content-Length: 0

~~~

With an authenticating proxy, clients can use `Proxy-Authorization` per the proxy's scheme. This is **proxy authentication**, distinct from `Authorization` intended for the origin.

Do not oversimplify into “both proxy-auth fields are always in `Connection` and just get deleted”. A cooperative proxy chain may have its own credential/challenge forwarding rules per authentication specs. The key principle is **never accidentally leaking proxy credentials to unauthorized recipients** and never assuming a header is trusted just because it contains `Proxy`.

## 6. `Upgrade`: Switching Protocols on an HTTP/1.1 Connection

HTTP/1.1 provides a mechanism to propose switching protocols on the current connection. `Upgrade` applies to a specific connection, so it travels with the `Upgrade` connection option:

~~~http
GET /chat HTTP/1.1
Host: server.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

If the server accepts the WebSocket handshake per applicable rules, it may return:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

This is an **HTTP/1.1 WebSocket handshake example** using standard illustrative values. After a valid `101`, both sides switch to processing bytes of the new protocol per the agreed handshake.

Note:

- `Upgrade` is **not** `Location`: it does not instruct the client to send a new request to another URI.
- `Connection: Upgrade` designates `Upgrade` as scoped to **the current hop**.
- An intermediary must not forward `Upgrade` verbatim across a connection that does not support upgrading; if it actively bridges/upgrades, it must implement the respective protocol properly.
- WebSockets over HTTP/2 use a different mechanism (extended `CONNECT` where supported), not copying an HTTP/1.1 handshake containing `Connection` and `Upgrade`.

`101 Switching Protocols` must be read alongside `Upgrade` and handshake conditions; not every request with `Upgrade` succeeds.

## 7. `TE`, `Transfer-Encoding`, and `Trailer`: Three Different Concepts

These names look similar yet affect three distinct aspects of HTTP transmission.

| Field/Concept | Meaning | Question It Answers |
|---|---|---|
| `TE` | Request field stating which transfer codings/trailers the recipient accepts per hop rules | “On this hop, what does the recipient support?” |
| `Transfer-Encoding` | Announces transfer codings **currently in use** when transmitting an HTTP/1.1 message | “How is the message framed/transferred over this hop?” |
| `Trailer` | Lists **field names expected** in the trailer section | “Which fields may appear after the content?” |
| **Trailer section** | Field section placed **after content** per applicable message structure | “Which metadata appears after content?” |
| `Content-Encoding` | Content coding applied to the **representation**, such as gzip/Brotli | “What must be decoded to read representation data?” |

### 7.1. Requests Using TE in HTTP/1.1

~~~http
GET /stream HTTP/1.1
Host: api.example
Connection: TE
TE: trailers

~~~

`TE: trailers` states the client is willing to accept trailer fields under `TE` semantics. In HTTP/1.1, a sender using `TE` must also send the `TE` connection option to prevent unaware proxies from mistakenly forwarding it to another hop.

**Do not confuse `TE: trailers` with `Transfer-Encoding: chunked`:** one states acceptance/capability, while the other announces the actual HTTP/1.1 transfer method. Nor is `TE` equal to `Accept-Encoding`, because `Accept-Encoding` concerns representation content coding rather than hop transfer coding.

### 7.2. HTTP/1.1 Response Using Chunked and Trailers

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Example-Checksum

5
hello
0
Example-Checksum: demo123

~~~

This is a **textual representation of a chunked message**; on the wire, lines are delimited by CRLF per HTTP/1.1 syntax. The logical body is the five ASCII bytes `hello`. `5` is the chunk-size, `0` terminates chunks; `Example-Checksum` is an illustrative trailer field, **not a verified standard checksum**.

Distinguish:

1. `Transfer-Encoding: chunked` declares byte framing on this HTTP/1.1 hop.
2. `Trailer: Example-Checksum` declares the field name expected in the trailer section.
3. `Example-Checksum: demo123` sits **after the zero-size chunk**; applications can interpret it per their own contract.
4. A proxy translating to HTTP/2/3 must use the valid message/stream structure of the target version, **never** preserving raw chunk markers.

Never use trailers to sneak in fields critical for framing, routing, authentication, or content-processing decisions when the protocol forbids them. Specifically, do not put `Content-Length`, `Host`, or `Authorization` into trailers expecting systems to treat them like leading header fields.

### 7.3. `Trailer` Is Not Always a “Hop-Only Header”

`Trailer` is a field **declaring field names expected to appear in the trailer section**. It has its own semantics distinct from `Connection`; do not assume every trailer-related header is connection-specific and must be deleted unconditionally.

When a proxy supports trailers, it must handle and forward trailers according to rules and the destination hop's capabilities. When translating versions or when unsupported, a gateway must explicitly decide how to keep/drop metadata per standards; never conflate trailers with leading fields that govern framing/auth.

## 8. `Transfer-Encoding` and `Content-Length`: What Determines Message Boundaries?

**Message framing** concerns how the recipient knows which bytes belong to the current message. In HTTP/1.1, this is critical because the same connection can carry the next message immediately afterward.

### 8.1. Content-Length

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

For a normal `200` with no transfer coding, `Content-Length: 5` specifies 5 content bytes. It **does not count** the status line, headers, or the CRLF between headers and body.

`Content-Length` is not a “single-hop-only” field like a name listed inside `Connection`. If an intermediary transforms the body, it must ensure outgoing `Content-Length` and framing **match actual outgoing bytes**. If a message has no content per method/status, `Content-Length` has special exceptions; for example, a `204 No Content` response must not contain `Content-Length`.

### 8.2. Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

~~~

Here content boundaries are determined by HTTP/1.1 chunked coding rather than `Content-Length`. An intermediary must decode/read chunks properly and then generate appropriate outgoing framing.

**Never emit `Transfer-Encoding: chunked` in HTTP/2 or HTTP/3.** Newer protocols use DATA frames/streams to carry content.

### 8.3. Both Transfer-Encoding and Content-Length in the Same Message

A suspicious message:

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

5
hello
0

~~~

Senders **must not** generate messages containing both `Transfer-Encoding` and `Content-Length`. This is a classic indicator of potential **HTTP request smuggling or response splitting**: one proxy may delimit by chunked while the origin delimits by Content-Length.

Under HTTP/1.1 rules, `Transfer-Encoding` takes framing precedence when both appear, yet **this should not be treated as “safe to accept normally”**. Risky messages should be treated as errors; any intermediary that still chooses to process/forward must strip the incoming `Content-Length`, decode transfer coding, and emit consistent framing. A safe gateway normally **rejects ambiguous messages** instead of forwarding two competing interpretations.

### 8.4. Content-Encoding Is Not Framing

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 34
~~~

These are only example fields; if the actual response has 34 gzip bytes, `Content-Length` describes the length of **encoded content bytes** in a valid context. `Content-Encoding: gzip` says gzip decompression is required before parsing JSON. It does not indicate whether the connection stays open, uses chunked framing, or closes after the response.

A proxy that strips `Content-Encoding` while leaving gzip bytes intact will cause clients to fail JSON parsing. Conversely, a proxy that decompresses while keeping the old `Content-Length` will corrupt framing. Both are different mistakes from stripping `Connection`.

## 9. HTTP/2 and HTTP/3: No HTTP/1.1 Connection Headers

HTTP/2 and HTTP/3 preserve familiar HTTP semantics (methods, statuses, `Content-Type`, `Cache-Control`, `Authorization`...) while using their own **field blocks, streams, and frames**.

| Topic | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Start line | Text request line/status line | Pseudo-headers like `:method` and `:status` | Similar pseudo-headers |
| Framing | `Content-Length` or `Transfer-Encoding: chunked` and other rules | DATA frames and streams | DATA frames and QUIC streams |
| Multiplexing | No independent stream multiplexing like H2/H3 on one connection | Multiple independent streams per connection | Multiple QUIC streams per connection |
| `Connection` | Used to declare connection options | **Forbidden** in field blocks | **Forbidden** in field blocks |
| `Keep-Alive`, `Proxy-Connection`, `Upgrade` | Present/encountered in respective H1 mechanisms | H1-style connection-specific fields **forbidden** | Same |
| `Transfer-Encoding` | Can use transfer codings like chunked | **Forbidden** | **Forbidden** |
| `TE` | Connection-specific per H1 semantics | Allowed only in **requests** with value `trailers` | Same `trailers` request exception |
| `Content-Encoding` | Representation metadata; can use gzip/br | Still usable | Still usable |

Example logical field block in HTTP/2:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
accept: application/json
te: trailers
~~~

`:method` and `:authority` are **pseudo-headers**, not HTTP/1.1 start-lines. `te: trailers` is a permitted exception; there is no `connection: TE` because `Connection` is forbidden.

### 9.1. Invalid HTTP/2 Example

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /items
connection: keep-alive
transfer-encoding: chunked
~~~

This is a **protocol-invalid field block**. An HTTP/2 endpoint must treat a message containing forbidden connection-specific fields as malformed under HTTP/2 rules; do not “accept and run it like HTTP/1.1”. Likewise, never send those fields in HTTP/3.

### 9.2. H2/H3 Connections Are Still Managed, Using Different Mechanisms

Not having `Connection` does not mean HTTP/2/3 lack connection management:

- HTTP/2 uses frames/streams, control messages, and mechanisms like `GOAWAY` to stop creating new streams gracefully.
- HTTP/3 runs over QUIC, managing connections/streams via its own protocol and control signals.
- A connection can serve multiple request streams; connection lifetime is **not** negotiated via `Connection: keep-alive`.

An HTTP/1.1 ↔ HTTP/2/3 gateway must **translate messages semantically**, filter forbidden fields, and create new transport framing; never copy HTTP/1.1 header lines verbatim into HTTP/2 field blocks.

## 10. Proxies, Security, and Inconsistent Handling Risks

Small discrepancies in how proxies and origins read headers can cause failures or vulnerabilities. Think about trust boundaries at **every hop**, not only at the final client.

### 10.1. Request Smuggling from Framing Disagreement

~~~mermaid
flowchart LR
    A["Attacker / Client"] --> B["Front proxy: framing parser A"]
    B --> C["Origin: framing parser B"]
    C --> D["Next request"]
~~~

If proxy A delimits the request by `Transfer-Encoding`, whereas origin B trusts `Content-Length` in the same conflicting message, leftover bytes can be interpreted as the next request. That is the general principle behind many HTTP request smuggling attacks.

Defenses:

1. **Parse messages strictly per RFC**, rejecting invalid or conflicting framing values.
2. Agree across all layers on how duplicate/conflicting `Content-Length`, `Transfer-Encoding`, chunking, and trailers are handled.
3. Never forward ambiguously delimited bytes, and never “fix headers” while leaving the old body encoding untouched.
4. Across protocol translation, reframe for the target protocol; avoid unsafe downgrades.
5. Test consistency across edge proxies, load balancers, gateways, and origins, especially during version upgrades.

### 10.2. Abusing Connection Options to Trick Proxies into Dropping Sensitive Headers

~~~http
GET /private HTTP/1.1
Host: api.example
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN

~~~

This is an **abnormal request**, not valid sender usage: `Authorization` carries semantics for the origin. An under-validated proxy might drop credentials before forwarding while another layer evaluates decisions on the initial request. Bugs can produce inconsistent authentication or policy outcomes.

**Principle:** Never rely on a single pipeline stage to “rescue” conflicting headers. Gateways should **detect and reject** non-standard connection options or ones targeting sensitive fields, while applying hop-by-hop removal properly when forwarding valid messages.

### 10.3. Host, Authorization, Cookie, and Cache-Control Are Not Default Connection Options

These fields often need to traverse multiple hops for origins/caches to work properly:

- `Host` / `:authority` identifies the request target; gateways may process/rewrite it per routing yet must not strip it arbitrarily like `X-Hop-Trace`.
- `Authorization` carries credentials for the origin; it does not become hop-only merely by traversing a proxy.
- `Cookie` carries matching request cookies; subject to security boundaries, yet not connection-specific by default.
- `Cache-Control` carries caching directives under request/response semantics; not TCP connection lifetime.

For proxies delegated to perform authentication, explicit credential handling may apply per contract. That is completely different from claiming a field is hop-by-hop and stripping it before every backend.

### 10.4. Forwarded and X-Forwarded-* Are a Different Trust Issue

`Forwarded` or non-standard fields like `X-Forwarded-For` and `X-Forwarded-Host` can describe client info after traversing a proxy. They **do not become trustworthy** simply because their names include “Forwarded”, nor are they connection-specific by default like `Connection`.

Applications should trust values only when generated/normalized by **proxies inside a configured trust boundary**, after stripping spoofable values from external clients. This is a **trust boundary** issue, not `Connection` token syntax.

## 11. Java 11+ Practice: Parsing Connection Options (No Network Forwarding)

The example below simulates an HTTP/1.1 request already accepted by a parser; it uses `HttpHeaders` for case-insensitive field lookup and identifies fields a proxy must strip before forwarding.

> **Limitations:** This demonstrates **field-name classification**, not a production proxy. This code **does not forward requests, decode chunked bodies, validate Host/Content-Length/Transfer-Encoding, or check full HTTP grammar**. A real gateway must perform all those steps before emitting a new message.

~~~java
import java.net.http.HttpHeaders;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class ConnectionOptionsDemo {
    public static void main(String[] args) {
        HttpHeaders incoming = HttpHeaders.of(
            Map.of(
                "Connection", List.of(
                    "keep-alive, X-Hop-Trace",
                    "TE"),
                "X-Hop-Trace", List.of("edge-17"),
                "TE", List.of("trailers"),
                "Accept", List.of("application/json"),
                "Content-Type", List.of("application/json")
            ),
            (name, value) -> true
        );

        // Connection options are tokenized per list syntax.
        Set<String> connectionOptions = new LinkedHashSet<>();
        for (String line : incoming.allValues("connection")) {
            Arrays.stream(line.split(","))
                .map(String::trim)
                .filter(token -> !token.isEmpty())
                .map(token -> token.toLowerCase(Locale.ROOT))
                .forEach(connectionOptions::add);
        }

        // Common connection-specific fields in HTTP/1.1.
        // Used only to illustrate field-name filtering decisions.
        Set<String> hopNames = new LinkedHashSet<>(
            Set.of("connection", "keep-alive", "proxy-connection",
                   "transfer-encoding", "upgrade", "te"));
        hopNames.addAll(connectionOptions);

        System.out.println("Connection options: " + connectionOptions);
        incoming.map().forEach((name, values) -> {
            String normalized = name.toLowerCase(Locale.ROOT);
            if (hopNames.contains(normalized)) {
                System.out.println("REMOVE / PROCESS: " + name);
            } else {
                System.out.println("NOT REMOVED AS HOP-ONLY: " + name);
            }
        });
    }
}
~~~

In the example, `Connection` lists `X-Hop-Trace` and `TE`, so they are marked to be **removed/processed as incoming-hop info**. `Accept` and `Content-Type` are not in the list, so they are **not stripped simply for being headers**.

Do not copy the code above into a production proxy:

- `String.split(",")` here only illustrates **`Connection`'s token list**; never generalize it to all HTTP fields. Real parsers must validate tokens, enforce size limits, and handle malformed input.
- `HttpHeaders.of` does not prove wire bytes were parsed validly; inputs are simulated.
- When incoming uses `Transfer-Encoding`, gateways must **decode framing** and **reframe**, not just delete the field name.
- When a message contains `Connection: Authorization`, `Connection: Host`, or other suspicious options, enforce security validation/rejection rather than mechanically stripping end-to-end fields.
- Never attach `Connection` to HTTP/2/3 requests, and never copy HTTP/1.1 option lists into newer-version field blocks.

### 11.1. Avoid Manually Setting Connection in Java HttpClient Unless Needed

Modern HTTP clients manage connection pools, HTTP versions, and framing. Java `HttpClient` may restrict manually setting headers such as `Connection`, `Host`, and `Content-Length` in certain configurations/versions. Do not try to “bypass” restrictions to tune keep-alive; use client configuration, timeouts, and official JDK documentation.

A typical request only needs application data:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example/items"))
    .header("Accept", "application/json")
    .GET()
    .build();
~~~

The HTTP client selects connection/framing mechanisms according to the protocol negotiated with the server; application code does not need to emit `Connection: keep-alive` on every call.

## 12. Debugging Connection and Proxy Incidents

### 12.1. What to Observe

| Symptom | Fields/Mechanisms to Check | What Likely Happened |
|---|---|---|
| HTTP/1.1 socket closes after response | `Connection: close`, idle duration, framing, server policy | Sender stopped maintaining connection or forced close on error |
| Response says `keep-alive` yet still closes | `Keep-Alive`, proxy, network timeouts | Keep-alive does not guarantee infinite socket lifetime |
| Proxy trace missing at origin | `Connection: X-Hop-Trace` | Proxy behaved properly by stripping hop-only field |
| HTTP/2 reports malformed headers | `connection`, `keep-alive`, `transfer-encoding` | H1 connection-specific field leaked into H2 |
| Gzip response fails JSON parsing | `Content-Encoding`, body bytes | Confused content coding with transfer coding, or proxy altered body |
| Chunk sizes appear as text at client | `Transfer-Encoding: chunked`, gateway conversion | Stripped header without dechunking body |
| Request hangs when reusing connection | `Content-Length`, transfer coding, response termination | Recipient could not tell where previous message ended |
| Gateway reports request smuggling / 400 | Conflicting `Transfer-Encoding` and `Content-Length` | Ambiguous message framing rejected |
| WebSocket handshake fails | `Upgrade`, `Connection: Upgrade`, `101`, proxy | A hop lacks support or failed to handle handshake properly |
| `TE: trailers` rejected on HTTP/2 | `TE` value or accompanying fields | H2 only allows request TE with exact value `trailers` |
| Authorization header lost between gateway and origin | Abnormal `Connection`, auth middleware, proxy config | Non-standard connection option or misconfigured credential filtering |
| Cache returns wrong variant data | `Vary`, `Cache-Control`, `Accept-Encoding` | Caching bug, **not** missing `Connection` |

### 12.2. Recommended Analysis Order

1. **Identify the hop being observed:** client ↔ CDN, CDN ↔ gateway, or gateway ↔ origin?
2. **Identify HTTP version per hop:** HTTP/1.1, HTTP/2, or HTTP/3? Is there conversion/downgrade?
3. **Read request line/status, URL, and method** for context; never infer message semantics from one header alone.
4. **Check `Connection` and options** in HTTP/1.1; identify which fields are listed and must be removed.
5. **Verify incoming framing:** `Content-Length`, `Transfer-Encoding`, body bytes, and trailers; reject dangerous conflicts.
6. **Inspect proxy output:** were hop-only fields stripped, and were framing/content/authority regenerated validly?
7. **Check lifecycle:** reuse, close, idle timeouts, GOAWAY/QUIC shutdown, pool saturation.
8. **Verify end-to-end fields:** did `Content-Type`, `Content-Encoding`, `Authorization`, and `Cache-Control` keep their semantics?
9. **Mask credentials when logging:** never print raw `Authorization`, `Cookie`, or body tokens while debugging connections.

### 12.3. Reading an HTTP/1.1 Transcript

~~~http
GET /products HTTP/1.1
Host: api.example
Connection: keep-alive, X-Edge-ID
X-Edge-ID: edge-3
Accept-Encoding: gzip

HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Connection: close
~~~

This snippet **pairs two messages and shows only response headers**, omitting valid content/framing. Analysis:

- Request `Connection` refers to the hop the client sent on; `X-Edge-ID` is marked hop-only.
- `Accept-Encoding: gzip` is an **end-to-end representation-coding preference**, not a connection option.
- Response `Content-Encoding: gzip` says content bytes are gzip-encoded.
- Response `Connection: close` says the sender will not maintain this connection hop after the response per H1 semantics.
- You cannot infer the browser will lose sessions/cookies or delete resources solely from `Connection: close`.

## 13. Scenario Exercises with Solutions

### Exercise A — Which Fields Should the Proxy Strip?

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Debug-Hop
X-Debug-Hop: proxy-7
Accept: application/json

~~~

**Question:** Does the proxy keep `X-Debug-Hop` and `Accept` when forwarding to origin?

**Solution:** It must strip `Connection` and `X-Debug-Hop` listed by Connection. `Accept` retains end-to-end request semantics and must not be removed simply because a proxy is present.

### Exercise B — Casing in Connection

~~~http
Connection: x-hop-id
X-Hop-ID: 123
~~~

**Question:** Can the proxy treat `x-hop-id` and `X-Hop-ID` as two different names?

**Solution:** No. HTTP field names and connection option tokens must be handled case-insensitively, so `X-Hop-ID` must be stripped before forwarding.

### Exercise C — Can It Reuse Without Keep-Alive?

~~~http
GET /health HTTP/1.1
Host: api.example

~~~

**Question:** Does this request force the server to close the connection after one response?

**Solution:** No. HTTP/1.1 permits persistent connections by default when framing/policy allow. Sending `Connection: keep-alive` is not required.

### Exercise D — Does Connection: close Delete Sessions?

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 5

hello
~~~

**Question:** Must the client delete session cookies after this response?

**Solution:** No. `Connection: close` governs the **current HTTP connection**, not cookies or application sessions. Cookies/sessions follow their own mechanisms.

### Exercise E — TE and Accept-Encoding

~~~http
GET /stream HTTP/1.1
Host: api.example
Connection: TE
TE: trailers
Accept-Encoding: gzip

~~~

**Question:** Does `TE: trailers` mean the client accepts gzip content coding?

**Solution:** No. `TE` concerns transfer/trailers; `Accept-Encoding` concerns gzip content coding for the response representation. When forwarding, the proxy must not copy this hop's `Connection`/`TE` verbatim to the next hop.

### Exercise F — Does HTTP/2 Accept Connection: close?

~~~text
:status: 200
connection: close
content-type: application/json
~~~

**Question:** Is this field block valid?

**Solution:** No. `Connection` is an HTTP/1.x connection-specific field and is forbidden in HTTP/2 (as well as HTTP/3). Closing/draining connections is managed via each version's own mechanisms.

### Exercise G — TE Exception in HTTP/2

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /stream
te: trailers
~~~

**Question:** Is this valid, and must `connection: TE` be added?

**Solution:** `TE: trailers` is an allowed exception in **HTTP/2 requests**. Do not add `Connection` because H2 forbids that field. Never replace `trailers` with `gzip` to request content coding.

### Exercise H — Is Deleting Transfer-Encoding Enough?

A client sends HTTP/1.1 chunked; a gateway translates to HTTP/2 and only deletes the `Transfer-Encoding` line while still sending the ASCII chunk-size bytes as content.

**Question:** Right or wrong?

**Solution:** Wrong. The gateway must **parse/dechunk** content from HTTP/1.1 and send content bytes inside H2 DATA frames with valid semantics. Raw chunk markers cannot be passed through as application content.

### Exercise I — Content-Length and Transfer-Encoding Both Present

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100
~~~

**Question:** Should we pick `Content-Length` if the origin does not support chunked?

**Solution:** No. Senders must not emit messages with both. This is ambiguous/dangerous framing; gateways should reject or enforce strict RFC rules, never arbitrarily pick Content-Length. Disagreement between proxy and origin can lead to request smuggling.

### Exercise J — Trailer Differs from TE

~~~http
Transfer-Encoding: chunked
Trailer: Example-Checksum
~~~

**Question:** Does `Trailer` already contain the actual checksum?

**Solution:** Not yet. `Trailer` names the **field expected** after the content. The actual `Example-Checksum` value, if present and valid, appears in the trailer section per the framing used.

### Exercise K — Proxy-Connection

~~~http
Proxy-Connection: keep-alive
~~~

**Question:** Is this a standard mechanism for maintaining connections in HTTP/2?

**Solution:** No. `Proxy-Connection` is a non-standard/historical name and should not be generated in new clients; HTTP/1.1 connection-specific fields are forbidden in HTTP/2/3.

### Exercise L — Is Upgrade a Redirect?

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
~~~

**Question:** Which `Location` must the client send a new request to?

**Solution:** None. `101` with an Upgrade handshake concerns **switching protocols on the current connection**, not an HTTP redirect to another URI. An actual handshake must satisfy all relevant protocol requirements.

### Exercise M — Connection Designating Authorization

~~~http
Connection: Authorization
Authorization: Bearer REDACTED_TOKEN
~~~

**Question:** Should this technique be used to ask a proxy not to forward the token to origin?

**Solution:** No. `Authorization` carries semantics for the origin, not an arbitrary connection-specific field. This creates a non-compliant message prone to auth mismatches across layers. To avoid sending tokens, design proper scope/endpoint/credential policies instead of abusing `Connection`.

### Exercise N — Is Content-Encoding Removed When Proxies Forward?

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Content-Length: 40
~~~

**Question:** May a proxy delete `Content-Encoding` just because it stripped `Transfer-Encoding`?

**Solution:** No. `Content-Encoding` is representation metadata; if content remains gzipped, the client needs to know. If the proxy is permitted to transform/decompress content, it must update metadata, framing, and cache/validator conditions accordingly.

## 14. Safe Implementation Checklists

### 14.1. For HTTP Clients

1. Let the HTTP library manage pooling/keep-alive instead of manually adding `Connection: keep-alive` unnecessarily.
2. Never send HTTP/1.x connection-specific fields in HTTP/2/3.
3. Read response `Connection: close` if H1 protocol requires, without tying it to cookies/sessions.
4. Understand `Accept-Encoding` and `Content-Encoding` independently from `TE`/`Transfer-Encoding`.
5. Enforce timeouts, overall deadlines, connection caps, and retry limits; never treat `Keep-Alive` as an infinite survival promise.

### 14.2. For Reverse Proxies/Gateways

1. **Parse and validate** incoming HTTP/1.1 `Connection`.
2. **Strip fields listed in Connection** case-insensitively; never forward incoming `Connection`.
3. Handle common connection-specific fields like `Keep-Alive`, `Proxy-Connection`, `TE`, `Transfer-Encoding`, and `Upgrade` per incoming/outgoing protocols.
4. **Parse framing before forwarding**; reject suspicious conflicts, especially `Content-Length` paired with `Transfer-Encoding`.
5. When translating versions, reframe content; never copy chunk markers into H2/H3.
6. Never lose `Content-Type`, `Content-Encoding`, `Authorization`, `Cache-Control`, or `Vary` semantics by “filtering all unknown headers”.
7. Never allow `Connection` to designate sensitive end-to-end fields; reject invalid messages.
8. Measure/log per hop, redact credentials, and verify proxy trust boundaries.

### 14.3. For Origins/Servers

1. Reject HTTP/1.1 requests with invalid or ambiguous framing.
2. Validate `Host` and request target properly; never trust `Forwarded` from unauthenticated sources.
3. Ensure responses have valid content boundaries before deciding whether to keep connections open.
4. Never send `Connection`/`Transfer-Encoding: chunked` in HTTP/2/3.
5. Never use closing connections as a substitute for session/logout management or application-level retry policies.

## 15. Summary and Reference Materials

Summarize with three principles:

~~~text
HTTP/1.1 MESSAGE
  Connection: X-Hop-Only, close
  X-Hop-Only: local
  Accept: application/json

WHEN FORWARDING THROUGH PROXY
  - Process and strip Connection plus X-Hop-Only
  - Preserve Accept semantics
  - Regenerate framing/connection options for the new hop if needed

INTO HTTP/2 / HTTP/3
  - No H1-style Connection/Keep-Alive/Transfer-Encoding/Upgrade
  - End-to-end fields retain corresponding semantics
  - Connections are managed via frames/streams and transport protocols
~~~

**`Connection` does not describe a resource and is not an instruction to close all application sessions. It only controls what belongs to *the current HTTP/1.x connection*.** With intermediaries, parse and strip connection options per rules; with HTTP/2–HTTP/3, use that version's connection mechanisms. Most importantly, **never trade away framing or authentication correctness for a naive header-filtering shortcut**.

Normative and foundational sources:

- [RFC 9110 — HTTP Semantics, Section 7.6.1: Connection](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1): connection options, intermediary responsibilities, field removal, and usage limits.
- [RFC 9110 — HTTP Semantics, Section 6.5: Trailer Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-6.5): trailer sections, `Trailer` field, and semantic restrictions.
- [RFC 9110 — HTTP Semantics, Section 10.1.4: TE](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.4): transfer codings/trailers and expressing capabilities in requests.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, `Transfer-Encoding`, persistent connections, connection management, and protocol upgrades.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): connection-specific field restrictions, `TE: trailers`, streams, frames, and `GOAWAY`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field sections, connection-specific restrictions, and transport over QUIC.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket opening handshake using `Upgrade` in HTTP/1.1.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): WebSockets over HTTP/2 differing from HTTP/1.1 Upgrade.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, and how cache-semantic fields work through intermediaries.
