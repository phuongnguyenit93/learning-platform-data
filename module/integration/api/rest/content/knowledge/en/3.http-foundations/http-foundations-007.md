# End-to-End Headers, Hop-by-Hop Headers, and Intermediary Roles

## Lesson Objectives

In the **HTTP Foundations** chapter of the **INTEGRATION_API_REST** module, this lesson helps you understand the scope over which a header carries meaning as requests and responses pass through proxies, gateways, or caches.

After this lesson, you should be able to:

- Distinguish **end-to-end** headers from **hop-by-hop** headers.
- Explain why connections on the two sides of a proxy can have independent policies.
- Read and handle the meaning of `Connection` in HTTP/1.1 properly.
- Separate representation metadata from framing and connection-management details.
- Identify differences when an intermediary translates between HTTP/1.1, HTTP/2, and HTTP/3.
- Define responsibilities for the Java/Spring application, HTTP stack, and infrastructure when testing APIs through intermediaries.

In this lesson, HTTP/1.1 blocks are message displays for learning. Examples are not intended to replace the full serialization, framing, and error-handling rules of an HTTP implementation.

## 1. An HTTP Chain Consists of Multiple Hops

Consider the system:

~~~text
Client ── connection A ──> Reverse proxy ── connection B ──> Origin server
~~~

The **origin server** is the server responsible for the resource the request targets. The reverse proxy accepts client-side communication and forwards requests to backend systems.

Connections A and B are two distinct hops:

- A may use HTTP/2 while B uses HTTP/1.1.
- Connection lifetimes on A can differ from B.
- Closing A does not force closing the entire connection pool B.
- A response can be read by the proxy, repackaged, and transmitted across the remaining hop.

Therefore, a proxy cannot be viewed as "copying every header line verbatim onto another socket."

HTTP must still preserve the meaning of requests and responses across the intermediary chain. However, information that controls only the current connection must be processed right at the corresponding hop.

If an intermediary merely establishes a tunnel without inspecting the inner HTTP messages, the model differs from a proxy that parses and reconstructs requests. The forwarding rules in this lesson focus on intermediaries that actively process HTTP messages.

## 2. How Do End-to-End and Hop-by-Hop Differ?

| Criterion | End-to-End | Hop-by-Hop |
|---|---|---|
| Scope of meaning | Meaningful across the processing chain per the field's definition | Applies only to the current hop/connection receiving the message |
| Intermediary role | Understands or forwards per semantics and applicable policy | Consumes, removes, or regenerates for the next hop |
| Typical examples | `Content-Type`, `ETag`, `If-Match`, `Cache-Control` | `Connection` and fields declared as connection-scoped |
| Means trustworthy? | No | No |
| Means byte-for-byte immutable? | No | No |

**End-to-end** does not mean only the origin or final client may read the header. Proxies or caches may need to understand `Cache-Control`, `Vary`, or validators to behave properly.

Nor does it mean the header is shielded from all modification. Adding, modifying, or removing it must follow the field's semantics and the component's role, rather than a rule that "every end-to-end header is immutable."

**Hop-by-hop** does not mean a header is useless or can be discarded before reading. For example, framing information must be processed properly before reconstructing the body for the next hop.

Crucially, header scope is not an authentication mechanism. A custom header can travel end-to-end yet still be spoofed by a client.

## 3. Connection in HTTP/1.1: The Scope-Declaration Mechanism

An HTTP/1.1 message can contain:

~~~http
Connection: close, X-Hop-Note
X-Hop-Note: edge-only
~~~

Here:

- `close` is an option controlling the current connection.
- `X-Hop-Note` names a field restricted to the current hop.
- There does not have to be a separate `Close` field.

Under forwarding rules, an intermediary must read the options in `Connection`, remove the headers/trailers with those matching names, and either strip the incoming `Connection` or replace it with its own connection controls for the outgoing hop. Option names are case-insensitive. See [RFC 9110, Section 7.6.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-7.6.1).

### 3.1. Why a Static Filter List Is Not Enough

Suppose a proxy has a static filter list:

~~~text
Connection
Keep-Alive
Transfer-Encoding
Upgrade
~~~

Yet a client sends:

~~~http
Connection: X-Hop-Note
X-Hop-Note: edge-only
~~~

If the proxy only strips hardcoded names, it can let `X-Hop-Note` leak to the backend even though the sender restricted it to the current hop.

You must combine:

1. Parsing the option list of the incoming message.
2. Handling fields with known connection semantics.
3. Generating appropriate metadata for the outgoing protocol and connection.

A name starting with `X-` does not inherently carry hop-by-hop meaning. In this example, valid declaration via `Connection` and the field's contract create the handling context.

### 3.2. Do Not Arbitrarily Turn Important Fields into Connection Options

A sender must not use `Connection` to mark a field intended for the full chain as connection-only. For instance, putting `Cache-Control` into that list is not a valid way to bypass caching policies.

In application design, never build security mechanisms that can be bypassed if a header disappears at an intermediary. If a message is invalid or lacks mandatory authentication proof after processing, the system must reject it per policy rather than defaulting to allowing the caller.

### 3.3. close Applies Only to the Current Connection

If a client sends:

~~~http
Connection: close
~~~

the intent to close pertains to the connection between the client and the direct receiver.

A reverse proxy can:

- Complete the response and close the client-side connection.
- Keep a valid backend connection open for reuse.
- Or choose to close the backend connection under its own policy.

Clients do not use `Connection: close` to command closing all internal system connections.

Conversely, a backend closing its connection does not force the proxy to tear down a client connection that can still be reused safely. That depends on message completion and each side's policy.

## 4. Common Fields and How to Read Them Correctly

The table below is a study map, not a complete proxy filter.

| Field | Key Point to Understand |
|---|---|
| `Connection` | Controls the current HTTP/1.1 hop; do not forward incoming values verbatim to the next hop |
| `Keep-Alive` | Connection-related metadata; not a business contract for controllers to enforce end-to-end |
| `Proxy-Connection` | Non-standard field still seen in some systems; do not build new designs on it |
| `Transfer-Encoding` | Describes HTTP/1.1 message transfer coding/framing; intermediaries must process before repackaging |
| `TE` | Request sender's willingness to accept transfer codings/trailers; differs from `Transfer-Encoding` |
| `Upgrade` | Participates in protocol upgrade on eligible connections; requires specialized handling |
| `Content-Type` | Media type of the sent content/representation |
| `Content-Encoding` | Coding applied to the representation, such as gzip |
| `Content-Length` | Octet count per message semantics; participates in framing, not a field to strip simply because it says "Length" |
| `ETag`, `If-None-Match` | Representation validator and conditional check |
| `If-Match` | Request precondition, commonly used to protect versioned updates |
| `Cache-Control`, `Vary` | Cache policy and factors distinguishing representations |

### 4.1. Do Not Reuse an Old List While Ignoring Individual Field Definitions

Some articles or snippets online lump names into a fixed "hop-by-hop" list. Such lists can misrepresent protocol context or individual field semantics.

Examples:

- `Content-Length` must not be stripped unconditionally from all responses.
- `Trailer` is metadata declaring which fields may appear in the trailer section; do not equate it with `Transfer-Encoding`.
- Proxy authentication fields have their own intended recipients and must be handled under proxy authentication rules.
- Custom fields can be named in `Connection`, so they cannot all be known from a compile-time list.

When building a real proxy, use a protocol-compliant HTTP stack and read relevant specifications rather than turning a study table into your sole filter code.

### 4.2. HTTP/1.1 Does Not Require Keep-Alive for Connection Reuse

HTTP/1.1 supports persistent connections under its own rules. Do not add `Connection: keep-alive` and `Keep-Alive` in every controller expecting faster APIs.

Connection reuse also depends on reading complete messages, valid framing, timeouts, pool limits, and connection health.

This is an HTTP stack/infrastructure responsibility, not a property to repeat like business data in every REST endpoint.

## 5. Complete Walkthrough: A Request Passing Through a Reverse Proxy

### 5.1. Client-Side Message

~~~http
GET /products/42 HTTP/1.1
Host: api.example.com
Accept: application/json
If-None-Match: "product-42-v6"
Connection: close, X-Hop-Note
X-Hop-Note: client-to-edge
~~~

Assume the reverse proxy routes to the catalog backend and `X-Hop-Note` is not meant for the backend.

### 5.2. Backend-Side Message

An outgoing request can be:

~~~http
GET /products/42 HTTP/1.1
Host: catalog.internal
Accept: application/json
If-None-Match: "product-42-v6"
Via: 1.1 edge-proxy
~~~

Notable points:

- `X-Hop-Note` does not proceed further.
- `Connection: close` received from the client is not copied onto the backend connection.
- `Accept` and the `If-None-Match` condition remain meaningful for request processing.
- The outgoing Host matches how the reverse proxy routes in this example.
- `Via` can describe forwarding hops; a field mentioning intermediaries does not automatically become hop-by-hop.

This example illustrates one specific reverse proxy policy. Never arbitrarily rewrite `Host` across all proxy types and request-target forms.

### 5.3. Backend-Side Response

Suppose the current representation differs from the client's validator. The backend returns `200` with chunked transfer coding:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"
Transfer-Encoding: chunked

9
{"id":42}
0

~~~

The chunk lines are a study representation; real HTTP/1.1 framing uses standard delimiters. The ASCII JSON string `{"id":42}` is 9 octets.

### 5.4. Client-Side Response

If the proxy buffers the full content and chooses to send with an explicit length, the outgoing response can be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-42-v7"
Content-Length: 9
Connection: close

{"id":42}
~~~

The JSON content is preserved, while framing changed:

- The proxy decoded incoming chunked framing.
- It did not forward `Transfer-Encoding: chunked` on a response whose body is no longer chunked.
- The proxy generated a `Content-Length` matching the outgoing content.
- `Connection: close` on the client-side response is that hop's own decision.

Not every proxy buffers the full body and sets `Content-Length`. A streaming proxy can choose another valid framing option. What is mandatory is that packaging metadata matches the actual message.

## 6. Transfer-Encoding Differs from Content-Encoding

These two fields are often confused because both relate to how data is encoded.

### 6.1. Transfer-Encoding Describes Message Transfer

~~~http
Transfer-Encoding: chunked
~~~

In HTTP/1.1, content can be split into chunks for transmission when total length is not known upfront.

An intermediary can decode and re-package for the next hop. Removing chunk boundaries does not change the JSON's meaning.

### 6.2. Content-Encoding Describes the Representation

~~~http
Content-Type: application/json
Content-Encoding: gzip
~~~

Here the representation was encoded using gzip. The receiver must handle that coding appropriately before reading JSON.

If a proxy decompresses and sends uncompressed bytes, it must not keep `Content-Encoding: gzip` as if the body were still compressed. Other related metadata must also stay consistent with the outgoing representation.

In particular, you cannot alter representation bytes and blindly keep a strong ETag that described the earlier representation.

### 6.3. TE Differs from Accept-Encoding

An HTTP/1.1 example:

~~~http
TE: trailers
Connection: TE
~~~

does not mean the same thing as:

~~~http
Accept-Encoding: gzip
~~~

The first expresses willingness to receive trailers in the corresponding protocol context. The second states acceptable content codings for a representation.

In practice, never swap or conflate these two fields merely because both involve the word "encoding."

## 7. Content-Length and Framing: Never Modify Headers Detached from the Body

A dangerous bug is stripping `Transfer-Encoding` while leaving chunked bytes intact; downstream receivers then lack proper instructions to delimit the body.

The opposite bug is sending a decoded body while still declaring chunked.

In HTTP/1.1, a sender must not emit a message containing both `Transfer-Encoding` and `Content-Length`. When receiving a message with both, intermediaries must apply framing rules and error policies rather than forwarding verbatim, since two parsers may interpret boundaries differently. See [RFC 9112, Sections 6.2–6.3](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3).

At the design and testing level, ensure:

- Never forward a known-wrong `Content-Length`.
- Never measure length using Java character counts.
- Never let layers disagree on where a message ends.
- Never merely "clean headers" without considering how the HTTP stack read the body.

With Java strings, character count and UTF-8 byte count can differ:

~~~java
byte[] bytes = body.getBytes(java.nio.charset.StandardCharsets.UTF_8);
int byteLength = bytes.length;
~~~

This example only illustrates byte units. In normal web applications, let the HTTP stack generate framing rather than computing `Content-Length` manually inside a controller, especially when compression, streaming, or content transformation is involved.

## 8. Differences in HTTP/2 and HTTP/3

### 8.1. Do Not Carry HTTP/1.1 Connection Mechanisms into HTTP/2

HTTP/2 does not use `Connection` to mark connection-scoped fields. Connection-specific fields such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade` must not be placed into HTTP/2 messages; messages containing them are treated as malformed. An exception allows requests to contain `TE` with the single value `trailers`. See [RFC 9113, Section 8.2.2](https://www.rfc-editor.org/rfc/rfc9113.html#section-8.2.2).

When a gateway receives HTTP/1.1 and sends HTTP/2, it must perform protocol translation rather than merely editing a version label.

Pseudo-headers like `:method`, `:scheme`, `:authority`, and `:path` are protocol control data. Never treat them as arbitrary HTTP/1.1 headers to copy onto a socket.

### 8.2. HTTP/3 Also Has Its Own Rules

HTTP/3 forbids HTTP/1.x-style connection-specific fields. Requests may use `TE: trailers` per the defined exception; do not add `Connection: TE` out of HTTP/1.1 habit. See [RFC 9114, Section 4.2](https://www.rfc-editor.org/rfc/rfc9114.html#section-4.2).

HTTP/3 frames and streams handle message transport according to its protocol. `Transfer-Encoding: chunked` is not how streaming is enabled for HTTP/3.

### 8.3. A Journey Can Span Multiple Versions

~~~text
Client ── HTTP/3 ──> Edge ── HTTP/2 ──> Gateway ── HTTP/1.1 ──> API
~~~

For the same business request:

- Method and update preconditions must preserve their meaning.
- Control-data representation and framing change at each hop.
- Stream/connection management belongs to each protocol.
- A header valid on one hop is not automatically valid on another.

Therefore, testing an API directly over HTTP/1.1 alone does not prove the actual path through a gateway using HTTP/2 or HTTP/3 works properly.

## 9. Distinguishing Authorization from Proxy Authentication

Not every field prefixed with `Proxy-` should be handled as an entry in a generic filter list without reading its semantics.

| Field Pair | Purpose |
|---|---|
| `WWW-Authenticate` / `Authorization` | Challenge and credentials for the party providing the resource |
| `Proxy-Authenticate` / `Proxy-Authorization` | Challenge and credentials for a proxy requiring authentication |

Proxy credentials must reach only the proxy requiring them, without leaking to the origin as if they were API credentials. A proxy chain may have its own coordination rules; never assume proxy credentials are blindly copied across every component.

For the API itself, a proxy's presence does not make `Authorization` a field to strip casually. Ordinary forwarding proxies must not alter request credentials arbitrarily. Gateway patterns that terminate one authentication scheme and call another service must be designed with explicit identity boundaries and trust contracts.

For applications:

- Never use proxy credentials in place of API user identity.
- Never assume internal identity headers supplied by a client are trustworthy.
- Never treat "came through the gateway" as sufficient to skip resource authorization checks.
- Never log raw tokens merely to trace header forwarding.

## 10. Forwarding Scope Differs from Trustworthiness

Some fields such as `Forwarded`, `X-Forwarded-For`, or a correlation ID header can traverse multiple layers.

That does not make their values automatically trustworthy. A client can send a header with the same name before the request reaches the reverse proxy.

You need an explicit policy:

1. Identify which proxies are authorized to supply metadata.
2. Handle externally supplied values at the trust boundary.
3. Define which layer creates, replaces, or appends values.
4. Prevent access paths that bypass the control layer.
5. Use only verified data for sensitive decisions.

You can analyze a header with three independent questions:

| Question | Example |
|---|---|
| Is the header allowed across this hop? | Check `Connection` and protocol-version rules |
| What meaning does the header have for request processing? | `If-Match` is a precondition that must be evaluated |
| Is the value trustworthy for making decisions? | A client-asserted user ID is not authentication proof |

Conflating these three questions usually causes one of two bugs: stripping too much and breaking the contract, or forwarding too broadly and crossing trust boundaries.

## 11. Roles of Proxies, Gateways, and Caches

### 11.1. Proxies Must Preserve Meaning, Not Every Byte

A proxy can change message packaging, yet must not drop business preconditions in the process.

For instance, dropping `If-Match` from an update request can cause the backend to lose the version precondition the client required. That is not connection optimization.

Similarly, altering `Content-Type` inaccurately can cause the server to decode the body under the wrong contract.

### 11.2. Gateways Applying Policies Must Account for Extensibility

A gateway that allows only a few familiar headers can break APIs when contracts add validators, idempotency keys, or content negotiation fields.

An allowlist policy can be an intentional choice in a specific system, yet it must be managed as part of the contract. Do not label every unknown field hop-by-hop.

Field names are case-insensitive. Still, never lowercase entire values: auth tokens, quoted strings, and many value types have their own rules.

Multi-line or repeated fields also must be handled per their definitions. Not every field can be folded with commas; `Set-Cookie` is a prime example that must preserve its proper representation.

### 11.3. Caches Rely on Chain-Wide Metadata

If a gateway strips `Cache-Control`, `Vary`, or `ETag`, caches can lose information needed for freshness, variant distinction, or revalidation.

Conversely, preserving those headers while changing the body inconsistently also causes bugs.

End-to-end cache headers do not mean every response may be stored in a shared cache. Personal data, caller permissions, and no-store directives still must be evaluated per contract.

## 12. Connection to Java/Spring

In a Spring MVC application, controllers typically focus on the resource contract:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @GetMapping(value = "/orders/42", produces = "application/json")
    public ResponseEntity<OrderView> getOrder() {
        OrderView order = new OrderView(42, "CONFIRMED");

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(order);
    }

    public record OrderView(long id, String status) {
    }
}
~~~

This snippet uses Java with `record` support inside an application with an appropriate JSON converter. The resource is hardcoded to illustrate metadata; real applications still access data and enforce authentication and authorization.

Controllers do not manually add `Connection`, `Keep-Alive`, or `Transfer-Encoding`. The container/HTTP stack and infrastructure decide per-connection details.

Responsibilities can be divided as:

| Component | Typical Responsibilities |
|---|---|
| Controller and business layer | Status, media type, data, errors, business conditions, and permissions |
| HTTP connector/container | Parse/serialize, framing, connection management, and version rules |
| Proxy/gateway | Compliant forwarding, route policy, per-hop field handling, and trust boundaries |
| Integration tests | Verify the contract still holds over the actual path |

If implementing a gateway in Java, do not copy all `HttpHeaders` blindly from an incoming request onto another HTTP client. Handle request target, connection fields, body, framing, credentials, and protocol-translation semantics properly.

Conversely, do not simply filter a static field list and consider a standard proxy built. Examples in this lesson are mental models, not a complete HTTP proxy implementation.

## 13. Testing Through Intermediaries

A team can use the following scenarios to design integration tests:

| Scenario | What to Observe |
|---|---|
| HTTP/1.1 with custom field listed in Connection | Field stays on the incoming hop and does not appear needlessly at the backend |
| Client requests connection close | Does not misapply policy to backend connection pools |
| Request with If-Match | Precondition retains its meaning upon reaching the update handler |
| Chunked response converted to fixed length | Body is intact, with no conflicting framing left over |
| Compressed representation | Content-Encoding, length, and validators stay consistent |
| Gateway sends HTTP/2 or HTTP/3 | Carries no forbidden connection-specific fields |
| HTTP/2 request with TE | Only protocol-allowed values appear |
| Request with proxy credentials | Credentials do not leak to unrelated origins |
| Multi-line / repeated fields | Values are not dropped or merged with invalid syntax |
| Client self-asserts internal metadata | Cannot cross trust boundaries |
| Newly added contract header | Not stripped unintentionally by gateway filters |

For certain framing errors or forbidden fields, the HTTP stack may reject the request before the controller is invoked. Thus, inspecting controller logs alone misses behavior you need to test.

Unit/slice controller tests remain useful for the application contract. Yet verifying semantics through intermediaries requires testing at the actual forwarding or protocol-translation points.

## 14. Self-Check

### Questions

1. Is a header starting with `X-` automatically hop-by-hop?
2. Is it sufficient for a proxy to strip a fixed list of fields without reading `Connection`?
3. Does `Connection: close` from a client force a proxy to close all backend connections?
4. Is stripping `Transfer-Encoding` while leaving chunked bytes intact valid?
5. Does `Content-Encoding: gzip` mean the same thing as `Transfer-Encoding: chunked`?
6. When sending HTTP/2, can `Connection: keep-alive` be kept because the client wants to reuse the connection?
7. Does `TE: trailers` in HTTP/2 require adding `Connection: TE`?
8. Why does end-to-end not equal trustworthy?
9. Should `If-Match` be stripped because it was not on a gateway's previously known header list?
10. Is a controller returning valid JSON sufficient proof that a proxy translated framing properly?

### Answer Key

1. No. Check the definition and context, including valid declaration inside `Connection` when applicable.
2. No. Custom fields can be declared connection-scoped inside the incoming message itself.
3. No. It applies to the client–direct-receiver hop; the backend hop has its own policy.
4. No. Transfer coding must be decoded and valid outgoing framing constructed.
5. No. One specifies representation coding, while the other specifies transfer coding/framing.
6. No. HTTP/2 does not use `Connection` for connection management and forbids it in messages.
7. No. HTTP/2's `TE` exception does not permit bringing `Connection` back.
8. Because values may come from an untrusted client; forwarding scope differs from proof of identity or integrity.
9. Never strip arbitrarily. Losing preconditions can alter the semantics of an update operation.
10. No. You may need to inspect the HTTP stack and intermediary path where bodies are parsed or repackaged.

When reading a request/response chain, identify **message meaning**, **representation metadata**, **per-hop controls**, and **trusted value sources** separately. That discipline keeps API contracts intact across proxies, gateways, and different HTTP versions.
