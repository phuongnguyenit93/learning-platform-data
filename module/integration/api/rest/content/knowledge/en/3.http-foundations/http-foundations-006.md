# Distinguishing Representation Metadata from Connection Metadata

An API returning valid JSON can still misbehave if HTTP fields describe the data inaccurately or are forwarded improperly across a gateway. For example, keeping `Content-Encoding: gzip` after decompression can make the client decompress a second time; copying `Connection: close` verbatim from an internal hop into HTTP/2 violates protocol rules.

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson helps you distinguish metadata describing a representation from information serving message transfer and per-hop connection management. This distinction supports REST contract design, compression handling, proxies, caching, and API implementation with Java/Spring or equivalent technologies.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how resource, representation, message content, framing, and connection differ.
- Identify the roles of `Content-Type`, `Content-Encoding`, `Content-Language`, `Content-Length`, `Transfer-Encoding`, and `Connection`.
- Distinguish metadata tied to content meaning from information meant only for the direct recipient of a single hop.
- Explain why a proxy can change transfer packaging without changing application data.
- Avoid common mistakes when compressing, forwarding headers, and translating between HTTP/1.1, HTTP/2, and HTTP/3.

## 2. Placing Information in the Right Layer

### 2.1. Resource and Representation

A **resource** is an identified target, such as order `/orders/42`. A **representation** is data describing the state of that resource in a particular form: JSON, XML, HTML, an image, or another format.

A single resource can have multiple representations: JSON or HTML, Vietnamese or English, compressed or uncompressed. Do not equate a resource with one fixed JSON string.

Representation metadata tells the receiver how to interpret the data. Example:

~~~http
Content-Type: application/json
Content-Encoding: gzip
~~~

These two fields state that the representation content has been encoded with gzip and, once content coding is decoded, should be interpreted under the JSON media type. RFC 9110 separates representation data from representation metadata and describes the relationship between media type and content coding. [RFC 9110, Sections 8.1–8.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-8).

### 2.2. Message Content and Framing

**Message content**—called content in modern HTTP specifications—is the byte stream carried by a message according to the request or response semantics.

**Framing** is how the protocol delimits messages or data chunks: how many bytes to read, where a message ends, or which frame belongs to which stream. It lets an HTTP parser separate messages; it does not explain the business meaning of JSON.

In HTTP/1.1, `Content-Length` or transfer codings such as `chunked` can participate in marking boundaries. In HTTP/2 and HTTP/3, frame and stream mechanisms handle content delivery.

Not every content payload is the complete current representation of the target resource. It may be data to create a resource, partial content, an operation result, or an error representation. Always read both method and status code to understand it.

### 2.3. Connections and Individual Hops

A client may not connect directly to the application:

~~~mermaid
flowchart LR
    C[Client] -->|Hop 1: HTTP/2| G[Gateway]
    G -->|Hop 2: HTTP/1.1| S[API Service]
~~~

The gateway is the receiver on hop 1 and the sender on hop 2. The two hops can use different HTTP versions, connection lifetimes, and framing.

An instruction to "close the connection after this response" on the service–gateway hop does not automatically require closing the client–gateway connection. That is a per-hop decision, not a property of the order resource.

### 2.4. Not Every Field Falls Strictly into Just One of Those Two Groups

Beyond representation metadata and connection controls, HTTP also has fields for routing, negotiation, caching, authentication, and request control.

| Role Group | Key Question | Examples |
|---|---|---|
| Representation metadata | How should this data be interpreted? | `Content-Type`, `Content-Encoding`, `Content-Language` |
| Size/framing | How long is the content, and where does the message end? | `Content-Length`, `Transfer-Encoding` in appropriate contexts |
| Single-hop connection control | What must the direct recipient handle for the current hop? | `Connection`, HTTP/1.1 connection options |
| Negotiation | What representation does the recipient prefer? | `Accept`, `Accept-Encoding`, `Accept-Language` |
| Routing and request context | Where is the request going, and who sent it? | `Host`, `Authorization` |
| Caching and preconditions | Can it be stored, reused, or updated based on a version? | `Cache-Control`, `Vary`, `ETag`, `If-Match` |

This classification is a learning aid, not a claim that each field has only one effect. `Content-Length` is a notable example: it describes content size tied to the representation and also participates in HTTP/1.1 framing.

## 3. Identifying Representation-Describing Fields

### 3.1. Content-Type: Type of Data Being Described

~~~http
Content-Type: application/json
~~~

This field describes the media type of the representation associated with the message. It does not describe TCP, TLS, or chunking.

If a body is a JSON object, `application/json` matches that syntax, yet the API still needs a schema so clients understand fields, types, and business semantics. Media type alone does not validate schema conformance.

Parameters such as `charset` have meaning only as defined by the corresponding media type. Do not assume all media types handle parameters identically.

### 3.2. Content-Encoding: Transformation Applied to the Representation

~~~http
Content-Encoding: gzip
~~~

This indicates the content coding applied. If gzip bytes are sent, the receiver must decode that layer before passing data to a JSON parser.

Three common mistakes:

- Using gzip in `Content-Encoding` does not turn the JSON media type into `application/gzip`.
- TLS encrypting the transport channel does not imply `Content-Encoding` should be present.
- You cannot retain this field if the forwarded data has already been decompressed and no longer has that coding.

If multiple content codings are applied, their order matters. Never sort the list as an unordered set.

### 3.3. Content-Language: Intended Audience Language

~~~http
Content-Language: vi
~~~

This field expresses the intended language for the representation's audience. It is not a character encoding. A Vietnamese document can use UTF-8; "Vietnamese" and "UTF-8" answer two separate questions.

For JSON containing only identifiers and numbers, declaring a language may be unnecessary. Do not attach `Content-Language` solely because the server happens to run in Vietnam.

### 3.4. Content-Location and Related Metadata

`Content-Location` associates a representation with a URI according to that field's semantics; do not equate it with `Location` used for resource creation or redirects.

`ETag` and `Last-Modified` are validators associated with the selected representation. They support preconditions and revalidation, not socket state.

You need enough understanding of roles to classify fields, yet during implementation you must read each field's specific definition. A `Content-` prefix or appearing in a response does not substitute for reading the semantic specification.

## 4. Reading a Complete Response

Suppose diagnostic resource `/checks/chk-42` returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Cache-Control: no-store
Connection: close

{"ok":true}
~~~

In this example, the body consists of the exact 11 ASCII bytes of `{"ok":true}`, without a trailing newline after `}`.

| Component | Meaning | Does It Describe the JSON Content? |
|---|---|---|
| `200 OK` | Processing outcome per HTTP semantics | Does not directly describe format |
| `Content-Type` | Body is interpreted as JSON | Yes |
| `Content-Length: 11` | Content size; here also supports HTTP/1.1 framing | Describes length, not schema |
| `Cache-Control: no-store` | Cache storage policy | Does not control opening/closing connections |
| `Connection: close` | Do not reuse this HTTP/1.1 connection after the response | No |
| `{"ok":true}` | Application content | Is the data itself |

Closing the connection does not turn a response into a business error. Likewise, a valid JSON body does not prove the HTTP message was framed correctly.

## 5. How Do Content-Encoding and Transfer-Encoding Differ?

### 5.1. One Describes the Representation, the Other Describes Message Transfer

| Criterion | Content-Encoding | Transfer-Encoding |
|---|---|---|
| Question | Which codings were applied to the representation? | Which transfer codings are used for this HTTP/1.1 message? |
| Familiar example | `gzip` | `chunked` |
| Scope that must know | Whoever interprets the representation must know the actual coding | Whoever handles the transfer hop must decode the message coding |
| When a proxy only changes framing | Can be kept if representation bytes are unchanged | Processed and regenerated for the outgoing hop |
| HTTP/2, HTTP/3 | Still usable for content | Must not forward `Transfer-Encoding: chunked` to these versions |

Transfer coding belongs to the message rather than the representation. Chunked splits content into sized chunks for transmission and end-of-message detection. [RFC 9112 on transfer coding and chunked](https://www.rfc-editor.org/rfc/rfc9112.html#section-7).

Do not infer a field's role solely from an algorithm name: where a compression coding applies depends on the field and protocol layer declaring it.

### 5.2. Example: Chunked Does Not Compress JSON

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

B
{"ok":true}
0

~~~

This is a textual presentation for learning; the HTTP/1.1 wire uses CRLF at the syntactic positions. `B` is hex for 11, and chunk-data has 11 bytes. The size lines and chunk terminator are not part of the JSON.

After the HTTP parser strips chunked framing, the application layer receives the content:

~~~json
{"ok":true}
~~~

Chunked does not mean gzip and does not compress JSON. An ordinary JSON parser should never receive the raw `B` and `0` framing lines.

### 5.3. Representation Compression and Chunked Can Be Combined

An HTTP/1.1 response can have:

~~~http
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

The snippet only illustrates headers, not a complete message. Conceptual processing flow:

~~~text
Sender:
Application data
    -> serialize to JSON
    -> encode characters into bytes
    -> gzip-compress the representation
    -> frame HTTP/1.1 with chunked
    -> transmit over connection

Receiver:
Receive bytes
    -> HTTP parser strips framing/chunked
    -> obtain compressed content
    -> decode Content-Encoding
    -> decode characters and parse JSON
    -> process business data
~~~

If your HTTP library already decompresses automatically, the application layer must not decompress a second time. Inspect the actual data and headers your library hands you, as they may already be processed.

### 5.4. Header Compression Is Not Body Compression

HTTP/2 uses HPACK for field sections; HTTP/3 uses QPACK. These differ from content gzip and are not advertised via `Content-Encoding: gzip`. [RFC 9113 on field compression](https://www.rfc-editor.org/rfc/rfc9113.html#section-4.3), [RFC 9114 on QPACK](https://www.rfc-editor.org/rfc/rfc9114.html#section-4.2.1).

Header compression, body compression, and transport encryption can all occur simultaneously. When debugging, know which layer you are inspecting.

## 6. Content-Length Requires Contextual Reading

### 6.1. Count Bytes, Not Java Characters

`Content-Length` is measured in octets, commonly understood as 8-bit bytes. Counting characters of a string fails when Vietnamese or other non-ASCII characters are present.

Illustrative Java example:

~~~java
import java.nio.charset.StandardCharsets;

String json = "{\"message\":\"Đã tạo\"}";
byte[] utf8Content = json.getBytes(StandardCharsets.UTF_8);

System.out.println(json.length());        // UTF-16 code units of String
System.out.println(utf8Content.length);   // UTF-8 encoded byte count
~~~

This illustrates size calculation, not a complete HTTP handler. If your serializer produces different bytes—such as extra whitespace or Unicode escapes—count the exact bytes output by the serializer.

If gzip compression happens afterward, the uncompressed UTF-8 JSON length is not the encoded content size either.

### 6.2. Length Excludes Other Network Bytes

When transmitting compressed content, content length refers to the bytes after content coding is applied. Do not add HTTP header size, chunked syntax, frames, TLS records, or IP packets into `Content-Length`.

Example computing gzip bytes in Java:

~~~java
ByteArrayOutputStream buffer = new ByteArrayOutputStream();
try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
    gzip.write(utf8Content);
}
byte[] gzipContent = buffer.toByteArray();
~~~

This snippet uses classes in `java.io` and `java.util.zip`. If you choose to send `gzipContent` itself as content with `Content-Encoding: gzip`, the relevant size is `gzipContent.length`, prior to framing. Do not copy that length onto a send path where the framework transforms the data further.

In normal implementations, let the HTTP layer compute framing and size from the final bytes it transmits.

### 6.3. HEAD and 304 Can Carry Content-Length Without a Body

For `HEAD`, the response carries no content as a `GET` would; if `Content-Length` is present, its value must match the content of the corresponding GET. For `304`, if sent, it must reflect the length of the corresponding `200` response—not bytes attached to 304. `204` must not carry `Content-Length`, even with value 0. [RFC 9110, Section 8.6](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6).

Example HEAD response for the same 11-byte representation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

~~~

Do not append 11 JSON bytes after these headers. If a custom parser looks only at `Content-Length` and ignores the method, it can wait forever for data that never arrives.

### 6.4. Never Combine Content-Length with Transfer-Encoding

When sending an HTTP/1.1 message with `Transfer-Encoding`, do not also send `Content-Length`. Disagreement over message boundaries across intermediaries can lead to message-splitting vulnerabilities or framing errors. [RFC 9112, Sections 6.2–6.3](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.2).

Do not try to fix issues by "keeping both just in case." Let the HTTP server or proxy follow version framing rules, while rejecting or handling invalid messages at the proper layer.

## 7. Connection Metadata and Hop-by-Hop Scope

### 7.1. Connection Speaks About the Current Hop

In HTTP/1.1:

~~~http
Connection: close
~~~

This controls reuse of the current connection. It does not mean the resource was deleted, the user logged out, or every connection in the system must close.

HTTP/1.1 supports persistent connections by default per protocol rules. You do not need to add `Connection: keep-alive` to every response for an API to work. HTTP keep-alive also differs from TCP keep-alive probes and application session state.

### 7.2. Connection Can Name Fields Restricted to the Current Hop

HTTP/1.1 example:

~~~http
Connection: close, X-Hop-Debug
X-Hop-Debug: upstream-socket-17
~~~

`X-Hop-Debug` is a custom field for this example. Naming a field in the connection-option list indicates it applies only to the current hop. An `X-` prefix does not by itself make a field hop-by-hop.

Intermediaries must parse `Connection`, strip fields designated for the incoming hop, and handle `Connection` before forwarding. They must also handle fields with known hop-local semantics rather than relying solely on a hardcoded list. [RFC 9110, Section 7.6.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1).

Removing only the `Connection` line while forwarding `X-Hop-Debug` fails the requirement in this example.

### 7.3. Fields Commonly Seen at Hop Boundaries

| Field | Role to Remember |
|---|---|
| `Connection` | HTTP/1.1 connection options |
| `Keep-Alive` | Connection-retention parameters in applicable mechanisms, not data lifetime |
| `Transfer-Encoding` | Transfer coding of an HTTP/1.1 message |
| `TE` | Willingness to accept transfer codings/trailers per version and rules |
| `Upgrade` | Protocol upgrade mechanism on a connection where supported |
| `Proxy-Connection` | Non-standard field seen in legacy implementations; do not rely on it in API contracts |

This is not guidance for controllers to emit all these fields manually. In particular, HTTP/2 and HTTP/3 forbid carrying over HTTP/1.1 connection-control fields.

### 7.4. End-to-End Does Not Mean Byte-for-Byte Immutable Headers

A non-hop-by-hop field can still be added, modified, or removed according to field semantics and an intermediary's legitimate role. For instance, if a gateway transforms content, metadata describing that content must be updated to match.

Avoid both extremes: "copy every header" and "strip every unknown header." Infrastructure must apply field definitions, HTTP version rules, and trust policies.

## 8. Tracing a Response Through a Gateway

### 8.1. Service Sends HTTP/1.1

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close, X-Hop-Debug
X-Hop-Debug: upstream-socket-17

{"ok":true}
~~~

The gateway reads the full content and closes the upstream hop per connection rules. Suppose it leaves content unchanged and the client uses HTTP/2.

### 8.2. Gateway Constructs an HTTP/2 Response

The decoded field display can look like:

~~~text
:status: 200
content-type: application/json
content-length: 11
~~~

The content `{"ok":true}` travels in DATA frames on the corresponding stream. This is a study representation, not an HTTP/2 response with a textual status line.

The gateway omits `Connection` and `X-Hop-Debug` from the HTTP/2 hop. It can preserve `Content-Type` and length because content is unchanged. Closing the upstream connection does not force closing the client's HTTP/2 connection.

### 8.3. If the Gateway Decompresses or Modifies Content

Suppose the service sends gzip, yet the gateway decides to decompress before replying to the client. Then you must reconsider:

- `Content-Encoding`: does any coding still actually apply?
- `Content-Length`: does the old value still match the new content?
- Validators: do they still accurately represent the new representation, especially strong ETags?
- Other content-dependent metadata and transformation/caching policies: are they still valid?

A gateway must not arbitrarily alter every response. It must respect response policies and processing configuration. When it performs a valid transformation, metadata must stay consistent with the bytes actually sent instead of being copied blindly from upstream.

## 9. HTTP/1.1, HTTP/2, and HTTP/3

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Message transport form | Line syntax and body per HTTP/1.1 framing | Frames on streams | Frames on QUIC streams |
| Chunked transfer coding | Supports chunked | Not used | Not used |
| Content-Encoding for content | Usable | Usable | Usable |
| Connection and HTTP/1.1 connection-specific fields | Handled per field definition | Forbidden in messages | Forbidden in field sections |
| Content-Length | Can participate in framing | Does not replace frame/stream framing | Does not replace frame/stream framing |

HTTP/2 forbids connection-specific fields such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade`; messages containing them are malformed. An exception exists for requests containing `TE` with the sole value `trailers`. HTTP/3 likewise requires stripping connection-specific fields with the matching `TE: trailers` exception. [RFC 9113, Section 8.2.2](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.2.2), [RFC 9114, Section 4.2](https://www.rfc-editor.org/rfc/rfc9114.html#section-4.2).

`Content-Length` can still appear in HTTP/2 and HTTP/3. When a message has content, the value must match the actual transmitted content; frames do not make an incorrect length valid. Responses without content must still be read per their own semantics, such as HEAD.

Do not confuse `TE` with `Transfer-Encoding`. Nor should you conclude every trailer-related field is connection metadata: where a field is carried and what it means are two separate checks.

## 10. Fields That Should Not Be Misclassified

### 10.1. Accept Differs from Content-Type

~~~http
Accept: application/json
Content-Type: application/xml
~~~

Both fields can appear together in a request with a body: the sender wants JSON back while sending an XML body, if the endpoint contract permits it.

Similarly, `Accept-Encoding: gzip` expresses client capability or preference for accepted codings; `Content-Encoding: gzip` describes the coding already applied to the associated representation. Do not use `Accept-Encoding` to claim the request body is compressed.

### 10.2. Host and Authority Serve Routing

`Host` in HTTP/1.1 and authority in corresponding versions identify the request target. They do not state whether payload data is JSON or gzip.

When a gateway forwards to another system, handling target and authority is a controlled routing responsibility. Do not blindly keep or alter them merely because the field is not representation metadata.

### 10.3. Authorization and Cookie Do Not Describe Representations

Authentication or session fields carry caller context. Do not classify them as connection metadata simply because they reside in headers.

Permission to read a resource must be checked against identity and policy. Whether credentials may be retained or forwarded also depends on trust boundaries; "not hop-by-hop" is not permission to forward credentials to arbitrary hosts.

### 10.4. Cache-Control, Vary, and ETag Do Not Control Sockets

They govern storage, representation selection, and conditional validation. If a URI has multiple content formats or codings, cache and validator strategies must account for those variants.

Do not use cache lifetime as connection keep-alive duration. A representation can remain fresh in cache long after the connection that delivered it was closed.

### 10.5. TLS Details Are Not Authoritative Simply Because They Appear in Headers

TLS has its own connection properties. A header like `X-Forwarded-Proto` added by a proxy is only trustworthy under defined infrastructure configuration and trust boundaries.

Applications must not treat every externally supplied forwarded header as proof the original request used HTTPS. That differs from reading `Content-Type` to learn how to parse content.

## 11. Separation of Responsibilities in Java/Spring

An appropriate breakdown:

~~~text
Business logic:
    Produce domain outcomes, enforce permissions and business rules.

HTTP adapter/controller:
    Select status codes, DTOs, media types, and API-meaningful headers.

Serializer/content-coding layer:
    Produce bytes, apply configured codings, and keep metadata consistent.

HTTP server/connector and proxy:
    Handle framing, protocol version, streams, and connection lifecycles.
~~~

This is a conceptual division of responsibilities; actual class names depend on the platform. Compression may happen in the application, server, or gateway, so you must know which component is authoritative.

Practical rules:

- Never set `Content-Length` using `String.length()`.
- Never manually add `Transfer-Encoding: chunked` in a controller assuming every connector supports it that way.
- Never force `Connection: keep-alive` on every response, especially when a gateway may serve HTTP/2 or HTTP/3.
- When implementing a proxy, use a proper HTTP forwarding component; do not turn a naive header-map copy into a proxy.
- When a client handles decompression itself, clearly define which bytes and headers the client API exposes to callers.
- Specify data contracts with schemas and API rules; do not couple clients to internal-hop framing.

OpenAPI can document media types, schemas, and API-meaningful response headers. Framing or connection-retention details of an infrastructure hop should never become business requirements every client must implement manually.

## 12. Debugging with Layered Questions

When errors occur, inspect from the transport layer upward to the data layer:

1. Which HTTP version did the request/response use on each hop?
2. Which mechanism did the parser use to determine message end?
3. Was the full content received, and did any library transform or decode it?
4. Does the declared content coding match the received bytes?
5. Do the bytes after coding-decoding match the declared media type and character encoding?
6. Does the parsed data conform to the schema and business rules?

Example symptom mapping:

| Symptom | Hypothesis to Check |
|---|---|
| JSON parser sees chunk-size lines | Application layer is receiving raw framing or pipeline is misconfigured |
| Gzip decoder reports invalid format | Body was already decompressed yet still declares gzip, or data is truncated/corrupted |
| Client hangs after HEAD response | Inferring body solely from Content-Length while ignoring method |
| Response fails when enabling HTTP/2 | Connection-specific fields from an HTTP/1.1 path may still be present |
| Truncated body or leftover bytes in next message | Inconsistent Content-Length/framing or content transformation |
| Accented characters garbled despite valid framing | Check character encoding, serializer, and decoding steps |
| Cache serves wrong variant | Check negotiation, Vary, cache keys, and corresponding metadata |

These are hypotheses to investigate, not conclusions from a single symptom. Compare logs at each observation point and check whether logs capture wire bytes or library-processed data. Avoid logging credentials or sensitive payloads merely to inspect headers.

## 13. Case Studies

### Case A: Gateway Decompresses but Keeps the Original Header

The service returns `Content-Encoding: gzip`. The gateway decompresses to plain JSON and forwards it with the old header and length.

**Analysis:** Metadata no longer matches content. Downstream receivers may attempt invalid decompression or misread length. Define the transformation policy, update related metadata, and let the HTTP layer generate framing matching actual outgoing bytes.

### Case B: Copying an HTTP/1.1 Response into HTTP/2

A forwarder copies `Connection: close`, `Transfer-Encoding: chunked`, and other fields into an HTTP/2 response.

**Analysis:** It carried hop-specific controls from the old hop into a protocol that forbids them. The forwarder must process incoming framing, preserve relevant content semantics, and construct a new message per HTTP/2 rules.

### Case C: Computing Length from Characters

An endpoint with Vietnamese data sets `Content-Length` using `json.length()`, while the serializer sends UTF-8.

**Analysis:** UTF-16 code unit count does not equal UTF-8 byte count. If compression or modification occurs later, the mismatch grows. Measure the final bytes at the proper layer or let the HTTP runtime handle it.

### Case D: Stripping Connection Without Stripping Listed Fields

An HTTP/1.1 message contains `Connection: X-Hop-Debug`. The proxy strips `Connection` alone and forwards `X-Hop-Debug`.

**Analysis:** The proxy failed to handle connection options completely. It must read the option list before removing `Connection` and strip the listed fields too. A static hop-by-hop list alone is insufficient.

### Case E: GET Has a Body, HEAD Has No Body

GET returns 11 bytes of JSON. The corresponding HEAD returns `Content-Length: 11` and sends no JSON.

**Analysis:** This can be valid behavior. HEAD metadata describes the corresponding GET representation; do not force the server to send a body merely to match a naive interpretation of length.

## 14. Practical Checklist

- [ ] Identified whether a field describes representation, request control, or a single hop.
- [ ] Avoided treating all HTTP headers as connection metadata.
- [ ] Content-Type and Content-Encoding match actual payload bytes.
- [ ] Content-Length is understood in bytes alongside method/status semantics.
- [ ] Never sent both Content-Length and Transfer-Encoding in an HTTP/1.1 message.
- [ ] Proxies process both Connection and fields named by connection options.
- [ ] HTTP version translation drops forbidden connection-specific fields.
- [ ] Content transformations update all related metadata.
- [ ] Business logic and schemas do not depend on chunking or socket lifecycles.
- [ ] Logs and test tools distinguish wire data from decoded data.

When reading a field, ask what it describes and where its scope applies. That mindset preserves representation semantics across multiple components while allowing each HTTP hop to select the right transport mechanism.
