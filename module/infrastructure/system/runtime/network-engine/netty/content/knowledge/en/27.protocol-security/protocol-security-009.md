# Protecting HTTP Parsers and Maintaining Proxy Consistency

> **Chapter:** Protocol Protection  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY`  
> **Context:** Building asynchronous clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, and codecs; applying resource limits, ByteBuf management, and backpressure to handle HTTP safely behind reverse proxies, load balancers, or API gateways.

## Learning Objectives

After this lesson, learners can:

1. Explain why reverse proxies and Netty origins **must agree on the exact same HTTP request boundaries**.
2. Recognize bug classes leading to HTTP request smuggling, misrouting, cache poisoning, or access-control bypass.
3. Establish clear policies for **Content-Length**, **Transfer-Encoding**, **Host**, request-targets, forwarding headers, and hop-by-hop headers.
4. Design Netty pipelines matching the protocol actually received, rejecting malformed messages at decode time and bounding resources.
5. Test at the **byte level through the proxy to the backend**, including HTTP/2 → HTTP/1.1 conversions, to uncover parser differentials.

## 1. Why Is an HTTP Parser a Security Boundary?

A typical deployment has multiple independent components interpreting HTTP:

~~~mermaid
flowchart LR
    U[Untrusted client] --> E[CDN / WAF / Reverse proxy]
    E --> G[Gateway / Load balancer]
    G --> N[Netty HTTP origin]
    N --> A[Business handler / DB]
~~~

Each hop may parse request lines, inspect headers, compute body lengths, pick routes, and decide whether to reuse connections. When **two hops disagree**, the proxy may treat a byte sequence as part of request A's body while the origin treats it as the start of request B. This is the foundation of **HTTP request smuggling** and related bugs.

Application example:

- Proxy checks access control and forwards valid requests to Netty.
- Proxy and Netty interpret **differently** where a request ends due to conflicting framing fields.
- Bytes the proxy considered body are interpreted by Netty as the next request; that request can take a different control path than intended.
- Consequences can include request mixing, mismatched responses on reused connections, cache poisoning, reaching unprotected routes, or binding requests to the wrong user.

Therefore, HTTP security is not just blocking odd characters inside single headers. The system needs **consistent request framing, authority/path interpretation, client identity determination, and proxy-to-origin metadata forwarding**.

**Operational principle:** The edge must enforce strict parsing; each hop must emit valid, consistent messages when forwarding; the origin must continue validating at its own boundary. A Netty handler running after the parser cannot fix every discrepancy that already occurred upstream.

## 2. How Does HTTP/1.1 Determine Message Boundaries?

An HTTP/1.1 request on TCP consists of a start line, header lines, an empty line, and an optional body. TCP provides only a **byte stream**, not inherent request boundaries.

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 17

{"cartId":"c-42"}
~~~

These lines are separated by **CRLF** on the wire; the example shows normal newlines for readability. **Content-Length: 17** is accurate only when the body is truly 17 bytes in wire encoding (not 17 Unicode characters). Implementations must rely on standard framing rather than guessing body boundaries from socket reads, blank lines in data, or TCP FIN timing.

Under HTTP/1.1, the two primary body-framing mechanisms are:

- **Content-Length:** byte length of the body when no Transfer-Encoding takes precedence.
- **Transfer-Encoding:** describes transfer codings applied to the body; in valid HTTP/1.1 framing, a final **chunked** coding marks body end using chunk framing and a terminating chunk.

For requests with neither Transfer-Encoding nor Content-Length, standard HTTP/1.1 framing defines body length as **0**. Letting a backend read bytes until socket close breaks request boundaries over keep-alive connections.

| Condition on Wire | Risk | Recommended Policy |
| --- | --- | --- |
| Single valid Content-Length matching body | Predictable framing | Permit within limits |
| Non-decimal, negative, or overflowing Content-Length | Length interpreted differently | Reject, close connection |
| Multiple Content-Lengths, especially differing values | Frontend/backend may pick different ones | Reject at edge; never pick one arbitrarily |
| Content-Length alongside Transfer-Encoding | Two body-length sources, easy parser drift | Reject ambiguous requests before forwarding |
| Unknown/unsupported Transfer-Encoding | Framing lacks a reliable end | Reject, close connection |
| Abnormal CRLF, header folding, or syntactic whitespace | Parsers may accept differently | Use strict parsing, avoid arbitrary fixes |
| Valid chunked | Requires exact chunk and trailer parsing | Allow only when entire chain supports it uniformly |

**Standard note:** HTTP/1.1 specifies Transfer-Encoding takes precedence over Content-Length for framing; having both simultaneously is suspicious and must never be blindly forwarded as-is. Certain duplicate identical Content-Length cases may have strict rules in standards, yet a simple defensive policy is **rejecting multiple values** right at the ingestion boundary. That policy may be stricter than RFC tolerance and should be verified against legitimate clients.

## 3. Request Smuggling: Where Two Parsers Disagree

### 3.1. CL.TE, TE.CL, and TE.TE Classes

The names indicate which rule the **proxy** and **backend** rely on to end a request:

- **CL.TE:** front hop uses Content-Length, back hop uses Transfer-Encoding.
- **TE.CL:** front hop uses Transfer-Encoding, back hop uses Content-Length.
- **TE.TE:** both hops support Transfer-Encoding yet interpret it differently due to syntax, tokens, duplicate headers, or normalization.

Conflicting input example, shown only to illustrate a state that must be eliminated:

~~~http
POST /checkout HTTP/1.1
Host: api.example.test
Content-Length: 5
Transfer-Encoding: chunked

...
~~~

If two parsers apply inconsistent rules, bytes in a single TCP stream can be split into different requests. This is especially dangerous when a proxy pools keep-alive connections to the origin across multiple users: one user's bytes can alter how the backend parses the next user's request.

**Defenses:**

1. Reject requests with invalid/conflicting framing before placing them on upstream connection pools.
2. Never forward raw inbound framing headers verbatim after the proxy has decoded the body.
3. The proxy must **re-emit Content-Length** matching the exact forwarded byte count, or use valid framing supported by the backend.
4. Never let any hop "guess how to fix" an ambiguous request with ad-hoc rules.
5. When detecting parse or framing errors, send an appropriate error response and **close the connection** rather than continuing to interpret remaining bytes.

An application-layer keyword firewall or regex **cannot** prevent request smuggling: the parser may have already split requests differently before the regex runs.

### 3.2. Problems Are Not Limited to Content-Length

Other discrepancies are also dangerous:

- Accepting **bare LF** instead of CRLF at one hop while another requires CRLF.
- Allowing whitespace before the colon in header names, separating name and delimiter with spaces.
- Accepting **obs-fold** headers (continuation lines starting with whitespace) and unfolding differently than the backend.
- Joining or splitting header lists inconsistently; e.g., one hop treats a comma-separated string as two Content-Length values while another treats it as a single invalid number.
- Measuring body length in Unicode characters instead of **bytes**, or re-encoding on forward while keeping the old Content-Length.
- Accepting invalid input and continuing to reuse the connection to parse unconsumed bytes.

Never hand-roll an HTTP/1.1 parser by splitting strings on CRLF. Use maintained codecs, configure strict parsing, and verify the exact behavior of proxies in front of it.

## 4. Consistency of Host, Authority, and Request-Target

Correct framing is not enough. Components can still interpret the **target of a request** differently.

HTTP/1.1 defines request-target forms including:

- **origin-form:** /v1/orders?sort=recent, typical for origin servers.
- **absolute-form:** https://api.example.test/v1/orders, typical when talking to forward proxies.
- **authority-form:** host:port, used for CONNECT.
- **asterisk-form:** *, used for server-wide OPTIONS.

**Host** in HTTP/1.1 and **:authority** in HTTP/2 determine the authority tied to routing, virtual hosts, TLS/SNI, and permission checks. If the proxy routes using one authority while Netty or the app checks another, host confusion, open redirects, poisoned password-reset URLs, or host-based policy bypasses can occur.

Define a boundary contract:

1. Predefine allowed hosts/domains/ports; reject empty, invalid, or unauthorized authorities.
2. For HTTP/1.1, require a single valid Host per origin policy; validate it alongside request-target. Never silently pick one of multiple Hosts.
3. If a reverse proxy accepts absolute-form from clients, validate the authority in the target against policy and rewrite to valid origin-form for the Netty origin.
4. When TLS runs between client and proxy, enforce alignment between SNI, chosen host, and certificate/routing rules; Netty may sit behind a separate TLS hop or secured internal link.
5. Ensure cache keys, authorization policies, routing, and app URL generation all use the **same canonical authority representation**.

Never use an unvalidated Host header to build absolute links in emails or redirects. If the app needs a public domain name, pull it from config/allowlists or trusted-proxy-controlled metadata.

## 5. URI/Path Normalization: Unify Before Authorization and Routing

Suppose a proxy rule blocks **/admin**, while the Netty-side router uses a different decoding library. Variants like **%2F**, **%2e**, **%252e**, multiple slashes, dot segments, invalid UTF-8, or escaped delimiters can resolve to different routes depending on decode and normalization order.

Questions to settle as shared rules:

| Component | What Must Be Aligned? |
| --- | --- |
| Percent-encoding | How many decode passes, at which layer, how are invalid escapes handled? |
| Slashes and encoded slashes | Is **%2F** decoded to / before route matching or rejected? |
| Dot segments | Are **.**, **..**, **%2e** normalized before authorization? |
| Repeated `/` and `\` | Preserved, collapsed, or rejected? Is backslash treated as a separator? |
| Query strings | Is `+` a space in form contexts, how are duplicate parameters handled? |
| UTF-8 | Are invalid byte sequences and inconsistent Unicode normalizations rejected? |
| HTTP methods | Are methods normalized identically? Method case is significant |
| `?` and `#` | Where is the path/query boundary? Fragments do not belong in HTTP server request-targets |

**Safe workflow:** define one canonical path representation for routing, authentication, and authorization; run the **exact same sequence of steps** where security decisions are made and where requests execute. If proxy and origin cannot share normalization logic, reject ambiguous forms at the edge instead of trying to "fix" them in two different ways.

For HMAC signatures, be extra careful: is the signature computed over **raw bytes**, canonical URI, or post-rewrite request? Client, proxy, and origin must agree on a single canonicalization; never sign one representation and authorize on another. Raw request-targets and normalized routes can be logged separately for diagnostics, yet never use logs in place of request-time checks.

## 6. Forwarded Headers and the Proxy–Netty Trust Boundary

Headers like **X-Forwarded-For**, **X-Forwarded-Host**, **X-Forwarded-Proto**, and standard **Forwarded** describe pre-proxy client metadata. They are **untrusted input if clients can reach the origin directly or if proxies fail to sanitize them**.

Example:

~~~text
Internet client
  └─ sends X-Forwarded-For: 127.0.0.1
       └─ Reverse proxy
            └─ Netty checks IP as localhost => bypass if trusted blindly
~~~

Mitigations:

1. Accept direct connections to the origin only from **authorized proxies** (firewalls/ACLs, private networks, channel authentication as needed). Never rely on a header as proof that a request came through a proxy.
2. At the edge, **strip or overwrite** forwarded headers per contract. With multiple proxies, specify ordering and trusted hop lists explicitly.
3. At the origin, process forwarded metadata only when the immediate peer is a trusted proxy; never blindly take the first IP in the list without a valid hop-walking algorithm.
4. Define a single authoritative source for scheme, host, client IP, and request ID after validation/normalization; avoid multiple middlewares overwriting metadata.
5. Never use raw forwarded headers as the sole basis for authentication, authorization, rate limits, callback URLs, or HTTPS redirect policies.

Over internal HTTP links, Netty's **remoteAddress()** is typically just the proxy's IP. Never assume it is the end user's address. With edge TLS offload, the origin may speak internal HTTP; only scheme metadata verified by a trusted proxy tells the app whether the client originally used HTTPS.

## 7. Hop-by-Hop Headers Must Be Rebuilt When Forwarding

Some headers apply only to **one HTTP connection**, not end-to-end metadata. Examples include **Connection**, **Keep-Alive**, **Proxy-Connection** (non-standard yet seen in the wild), **Transfer-Encoding**, **TE**, **Trailer**, **Upgrade**, plus any header names listed as tokens in Connection.

Example:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Internal-Role
X-Internal-Role: admin
~~~

If a proxy strips only the **Connection** header while leaving the headers listed inside it, unintended metadata can cross the trust boundary. A compliant proxy must parse and strip fields declared hop-by-hop **via Connection** and re-emit only fields actually needed for the next connection.

Specifically:

- Never forward **Transfer-Encoding** or **Connection** verbatim from client requests to backends after transforming the body.
- After decoding chunked, reframe the body cleanly using a fresh Content-Length or another agreed valid framing.
- For **Upgrade**, WebSocket, or CONNECT, this enters a **different protocol mode** with separate states and boundaries. Permit only on configured routes with valid handshakes; reject unexpected upgrades.
- Trailers must be supported intentionally. Never place trailer data into security metadata unless proxy and app share identical handling rules.

Use HTTP/proxy libraries that implement proper semantics rather than writing a loop copying every header between sockets.

## 8. Designing an HTTP/1.1 Pipeline in Netty

Netty operates via **EventLoop → Channel → ChannelPipeline → Handler**. For HTTP/1.1, a minimal pipeline can include:

~~~mermaid
flowchart LR
    T[TLS if terminated at Netty] --> C[HttpServerCodec]
    C --> V[FramingPolicyHandler]
    V --> A[HttpObjectAggregator]
    A --> R[Auth / route / business handler]
~~~

Roles:

- **SslHandler** if Netty terminates TLS; if a reverse proxy offloads TLS, protect the internal leg with suitable network design.
- **HttpServerCodec** decodes bytes into HttpRequest/HttpContent objects and encodes responses.
- **FramingPolicyHandler** enforces extra policy right after decoding, before aggregating bodies.
- **HttpObjectAggregator** merges a request into FullHttpRequest within a size cap. Use when APIs have small/bounded bodies; large requests should stream under quotas.
- Application handlers authenticate, route, and run business logic on requests **accepted under protocol policy**.

Illustrative Netty 4.x configuration:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;

final class HttpOriginInitializer extends ChannelInitializer<SocketChannel> {
    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();

        // Add SslHandler at head of pipeline if Netty terminates TLS.
        p.addLast("http1-codec", new HttpServerCodec(
                4096,  // maxInitialLineLength, bytes
                8192,  // maxHeaderSize, bytes
                8192   // maxChunkSize, bytes
        ));
        p.addLast("framing-policy", new StrictFramingHandler());
        p.addLast("aggregate", new HttpObjectAggregator(1_048_576));
        p.addLast("application", new ApplicationHandler());
    }
}
~~~

**Numbers are illustrative settings only**; tune to real requirements, gateway caps, and actual tests. HttpObjectAggregator bounds only the **aggregated request content**; it does not replace concurrent connection caps, header counts, header-decode timeouts, or body send-rate limits.

### 8.1. Example HTTP/1.1 Policy for a Content-Length-Only Origin

Suppose the application sits behind a trusted reverse proxy and **accepts only HTTP/1.1 with at most one Content-Length**; the edge decodes chunked client requests (if allowed) and constructs clean new requests. The origin intentionally **disallows Transfer-Encoding on input** to minimize framing modes that must stay synchronized.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.*;
import io.netty.util.ReferenceCountUtil;
import java.util.List;

final class StrictFramingHandler extends ChannelInboundHandlerAdapter {
    private static final long MAX_BODY_BYTES = 1_048_576L;
    private boolean rejected;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (rejected) {
            ReferenceCountUtil.release(msg);
            return;
        }
        if (msg instanceof HttpRequest request && !allowed(request)) {
            rejected = true;
            ReferenceCountUtil.release(msg);

            FullHttpResponse response = new DefaultFullHttpResponse(
                    HttpVersion.HTTP_1_1,
                    HttpResponseStatus.BAD_REQUEST,
                    Unpooled.EMPTY_BUFFER
            );
            response.headers().set(HttpHeaderNames.CONTENT_LENGTH, 0);
            response.headers().set(
                    HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE
            );
            ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
            return;
        }
        ctx.fireChannelRead(msg);
    }

    private boolean allowed(HttpRequest request) {
        if (!request.decoderResult().isSuccess()) return false;
        if (!HttpVersion.HTTP_1_1.equals(request.protocolVersion())) {
            return false;
        }

        HttpHeaders h = request.headers();
        List<String> hosts = h.getAll(HttpHeaderNames.HOST);
        if (hosts.size() != 1 || hosts.get(0).isBlank()) return false;

        // This origin's policy accepts only Content-Length framing.
        if (h.contains(HttpHeaderNames.TRANSFER_ENCODING)) return false;

        List<String> lengths = h.getAll(HttpHeaderNames.CONTENT_LENGTH);
        if (lengths.size() > 1) return false;
        if (lengths.isEmpty()) return true; // request has no body

        String raw = lengths.get(0);
        if (!raw.matches("0|[1-9][0-9]*")) return false;
        try {
            return Long.parseLong(raw) <= MAX_BODY_BYTES;
        } catch (NumberFormatException e) {
            return false;
        }
    }
}
~~~

This code only **illustrates a post-codec policy layer**, not a replacement HTTP parser or full production implementation. Add a **Host/authority allowlist**, route validation, proxy-parser blocks on ambiguous wire syntax, timeouts, and backpressure. The snippet requires modern Java syntax such as pattern matching for instanceof and String.isBlank.

Some parsers may merge, reject, or normalize headers **before the handler sees them**. Therefore, calling getAll(Content-Length) in a handler does not prove the wire lacked duplicate headers. If policy demands rejecting duplicates, **edge and decoder must enforce it before wire info is lost**. Check the exact validation and duplicate-Content-Length options of your Netty version, and verify with raw wire bytes.

**Important:** the example's single-Content-Length policy does not by itself detect truncated bodies inside the handler; decoder and timeout layers must catch incomplete bodies. Requests with bodies lacking Content-Length are treated as 0-length bodies under HTTP/1.1, so preventing request smuggling still requires uniform parsing across all hops.

### 8.2. Decode Failures and ByteBuf Management

Netty objects can carry **decoderResult()** indicating parse errors. Never assume receiving an HttpRequest means input is valid. If parsing fails:

1. Record metrics/logs limiting sensitive details; avoid echoing untrusted raw data.
2. Return 400 or an appropriate error when a properly framed response can still be sent.
3. **Close the Channel** to avoid continuing to parse a desynchronized byte stream.
4. Properly release received objects that are not forwarded, especially **HttpContent/ByteBuf**. Handlers extending SimpleChannelInboundHandler auto-release; ChannelInboundHandlerAdapter needs explicit ownership handling when dropping messages.

Never run JDBC or blocking I/O on the EventLoop during HTTP handling. When offloading async work, copy needed data or retain/release ByteBufs accurately. Never place ByteBufs in unbounded queues or reuse released buffers.

## 9. HTTP/2, Protocol Translation, and Downgrade Bugs

HTTP/2 uses **explicit length-prefixed frames at the protocol layer**, without HTTP/1.1 chunked syntax on the wire. An HTTP/2 frontend may translate requests to an HTTP/1.1 backend:

~~~mermaid
flowchart LR
    C[HTTP/2 Client] --> P[Proxy parses HEADERS + DATA]
    P --> D[Translates to HTTP/1.1]
    D --> O[Netty HttpServerCodec]
~~~

Risks arise if the proxy carries fields from HTTP/2 to HTTP/1.1 without rebuilding consistent body boundaries:

- **H2.CL:** Content-Length declared in HTTP/2 does not match total DATA bytes, yet the proxy forwards the wrong length to H1.
- **H2.TE:** an invalid Transfer-Encoding field slips through the gateway, causing the H1 backend to pick a different framing mode.
- **Pseudo-headers** like **:method**, **:scheme**, **:authority**, **:path** missing, duplicated, or mistranslated into Host/request-target.
- Disallowed or invalid HTTP/2 headers translated into H1 headers with altered meaning.

HTTP/2 forbids arbitrary **Connection** and connection-specific fields. In HTTP/2 requests, **TE**, if present, may only have the value **trailers** per protocol rules; it is **not** permission to forward H1 Transfer-Encoding verbatim.

Safe translation rules:

1. Validate HTTP/2 frames, pseudo-headers, forbidden fields, and consistency between Content-Length (if present) and actual body bytes received.
2. Select one unified authority/method/path; never concatenate duplicate header copies arbitrarily.
3. When constructing HTTP/1.1, rebuild framing from the **explicitly bounded body**; never pass through invalid framing fields.
4. Reject requests that cannot be translated unambiguously.
5. Test both **h2c** and TLS/ALPN if supported; never feed HTTP/2 frames into an HTTP/1.1 HttpServerCodec.

In Netty, HTTP/2 requires dedicated pipelines (such as **Http2FrameCodec / Http2MultiplexHandler**), stream caps, flow control, and corresponding timeouts. Never assume the H1 HttpServerCodec and HttpObjectAggregator config protects H2 paths.

## 10. Resource Limits Also Protect the Parser

A parser can process syntactically valid requests yet still exhaust memory/CPU:

| Resource | Control |
| --- | --- |
| Request line and headers | Cap initial line length, header size, field count, valid names/values |
| Body | Cap decoded bytes; choose aggregator or bounded streaming |
| Chunked | Cap total body, chunk/trailer counts, inter-part timeouts |
| Long-lived connections | Idle timeout, header-read timeout, body-read timeout, minimum rate when needed |
| HTTP/2 | Cap concurrent streams, header list size, flow-control windows, frame sizes |
| Decompression | Cap decompressed size and expansion ratio; detect zip bombs |
| Application | Cap pending tasks, DB pools, concurrent requests, rate limits per verified principal |
| Response output | Monitor Channel.isWritable(), write-buffer watermarks, and backpressure |

**Slowloris** abuses ultra-slow header/body transmission to hold connections open. Size limits alone cannot stop it; enforce per-phase data-reception deadlines. **IdleStateHandler** detects inactivity, yet you must verify whether it satisfies "complete headers within X seconds"; a client trickling tiny bytes steadily can evade simple idle timeouts. For large bodies, prefer bounded streaming with read-pause/resume when downstream falls behind.

Also distinguish **Content-Length** before decompression from post-decompression size. If a proxy decompresses before forwarding, rebuild accurate body framing and enforce limits **after transformation**.

## 11. Cross-Hop Consistency Contract Table

Before deployment, gateway, proxy, and Netty origin teams should align via testable configuration:

| Property | Edge/Proxy | Netty Origin |
| --- | --- | --- |
| Protocol version | Allowed H1/H2, downgrade rules | Knows exact H1 vs. H2 received |
| Request framing | Reject conflicting CL/TE, decode and rebuild body | Strict parse, check decoderResult, cap body |
| Invalid headers | Never "fix" ambiguous input and forward | Reject parser errors, close Channel |
| Host and authority | Validate allowlist, align Host/:authority/target | Check expected route/authority |
| URI/path | Single defined canonicalization | Authorization and router use same standard |
| Forwarded metadata | Strip spoofed client metadata; set from known link | Trust only when peer is authorized proxy |
| Hop-by-hop fields | Strip per Connection and generate fresh link fields | Ignore uncontrolled fields |
| Timeouts/limits | Edge caps and upstream connection pool bounds | Per-Channel, body, pending, EventLoop bounds |
| Parse errors | 4xx and never return bad bytes to pool | Controlled error and close broken connection |
| Observability | Correlation ID, reject category, protocol/version | Parser/reject metrics, timeouts, close reasons |

**Preferred design:** reverse proxies forward requests with **verified boundaries**, freshly constructed framing, and explicit trusted metadata. Whenever a malformed request cannot be interpreted uniquely, reject it rather than trying to be compatible.

## 12. Testing Through a Real Proxy and EmbeddedChannel

Testing a Netty handler with **EmbeddedChannel** is helpful, yet **insufficient** to prove proxy and origin agree. Use at least two test tiers:

### 12.1. Netty Parser and Pipeline Tests

Use EmbeddedChannel with HttpServerCodec and guards, feeding **ByteBufs containing raw HTTP/1.1 bytes** to verify decoderResult, error responses, Channel closure, and buffer release. Skeleton example:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.util.CharsetUtil;

// Inside a test with an appropriate assertion framework:
EmbeddedChannel channel = new EmbeddedChannel(
        new HttpServerCodec(4096, 8192, 8192),
        new StrictFramingHandler()
);

// Valid syntax yet violates origin policy: contains Transfer-Encoding.
String raw = "POST /orders HTTP/1.1\r\n"
        + "Host: api.example.test\r\n"
        + "Transfer-Encoding: chunked\r\n"
        + "\r\n0\r\n\r\n";
channel.writeInbound(Unpooled.copiedBuffer(raw, CharsetUtil.US_ASCII));
channel.runPendingTasks();
channel.runScheduledPendingTasks();

// Expect guard not to forward request to application;
// pipeline emits 400 and closes connection. Read outbound and release buffers.
channel.finishAndReleaseAll();
~~~

Outbound writes and closes in EmbeddedChannel may require running pending/scheduled tasks; when writing real assertions, read responses **before** calling finishAndReleaseAll and assert Channel state at appropriate checkpoints. This example is a skeleton to build tests upon, not a claim that it has been run or passed.

A post-codec guard **must not be used as sole proof** that Netty rejected all ambiguous wire header forms; test the codec with raw bytes and end-to-end results.

### 12.2. Integration Test Matrix: Client → Proxy → Netty

Every case should observe **status/connection close**, exact request count reaching the backend, executed route, and hop-to-hop correlation IDs. Use a harmless test backend recording counters instead of real business mutations.

| Case | Input / Scenario | Expected Outcome |
| --- | --- | --- |
| 1 | Valid H1 request, Content-Length matches body | Reaches right route, exactly one request |
| 2 | Two differing Content-Lengths | Rejected at edge, never reaches handler |
| 3 | Two identical Content-Lengths | Rejected per chosen strict policy |
| 4 | Content-Length combined with Transfer-Encoding | Rejected, broken upstream connection not kept |
| 5 | Invalid or unsupported Transfer-Encoding | Rejected, connection closed safely |
| 6 | Whitespace before `:` or forbidden header folding | Consistently rejected by parser/proxy |
| 7 | Duplicate Host, authority mismatch with absolute-form | Rejected or normalized by single contract, no misrouting |
| 8 | Path with %2F, %2e, %252e, repeated `/` | Proxy and origin pick same route/policy or both reject |
| 9 | Client injects X-Forwarded-For/X-Forwarded-Proto | Spoofed metadata never affects security decisions |
| 10 | Connection lists a custom header | Hop-by-hop header never leaks into trusted logic |
| 11 | H2 Content-Length differs from DATA bytes; downgrade to H1 | Rejected before creating H1 request |
| 12 | HTTP/2 with forbidden fields, abnormal pseudo-headers | Rejected by parser or gateway |
| 13 | Valid chunked at edge, origin accepts CL only | Proxy rebuilds matching Content-Length; origin handles one request |
| 14 | Trickled headers or oversized body | Timeout/413 or suitable error, no unbounded resource burn |
| 15 | Malformed request right before valid request on same TCP link | Desynchronized connection never reused for trailing bytes |

For cases expecting connection close, verify **no leftover bytes** are reinterpreted as the next request at the backend. When running multiple proxies or library versions, run a test suite periodically against **exact production versions and configs**; upgrading a proxy, Netty, or HTTP/2 gateway can alter parsing behavior.

If chunked is permitted, add tests for chunk extensions, trailers, chunk sizes, and truncated bodies. For WebSocket or CONNECT, test upgrade/tunnel paths separately to ensure one protocol cannot be interpreted under another's rules.

### 12.3. Observability and Incident Response

Measure and alert on:

- Rejected request counts by category: **invalid framing, invalid header, invalid URI, authority mismatch, body limit**.
- 400/413/431/408 rates across proxy and origin (actual codes depend on conditions).
- Decode-time connection closes, requests per upstream connection, and divergence between proxy request count and origin request count.
- Spikes in unusual request-targets, duplicate headers, downgrade failures, or HTTP/2 stream counts.
- EventLoop lag, pending tasks, direct memory/ByteBuf allocations, and backpressure.

Logs should record request ID, normalized route, proxy peer, error category, and protocol version; **bound/truncate and safely encode** excerpts from untrusted requests. Never log Authorization, cookies, tokens, or sensitive raw bodies. Avoid letting log ingestion itself become a victim of oversized requests.

## 13. Practice Exercise

**Context:** A Netty API exposes **POST /v1/payments** behind a reverse proxy. The proxy accepts HTTP/2 from the Internet and translates to HTTP/1.1. The app authorizes based on route and client address; some requests carry large bodies and use chunked on HTTP/1.1 clients.

**Design requirements:**

1. Write a contract table for **Host/:authority**, URI, Content-Length, Transfer-Encoding, Forwarded, and Connection. Specify which hop parses, rebuilds, permits, or rejects each field.
2. Draw the Netty pipeline for the H1 origin, marking where decoderResult checks, header/body limits, authentication, and business processing sit.
3. Explain how the proxy translates HTTP/2 DATA to H1 bodies without reusing stale Content-Length and how conflicting-framing requests are handled.
4. Design tests for dual Content-Length, CL+TE, Host mismatch, spoofed X-Forwarded-For, and paths with encoded slashes; specify expected status, connection state, and backend counter for each.
5. Design timeouts and backpressure for slow-body clients so the EventLoop never stalls or holds unbounded memory.

**Completion criteria:** No request is processed by the origin with different boundaries, route, or identity than what the proxy used for security checks. Ambiguous requests are dropped before reaching business handlers, misframed connections close safely, and resource limits are verified by tests.

## 14. Takeaways

Protecting HTTP parsers is a problem of **message consistency across every hop**. Enforce strict HTTP parsing, reject conflicting framing, validate authority/paths under one policy, rebuild hop-by-hop/forwarded headers cleanly, and design HTTP/2 downgrade paths deliberately. Inside Netty, place codecs, handlers, and EventLoop work properly to catch errors early, bound memory, and never block network I/O.

**Standards to consult during implementation:** RFC 9110 (HTTP Semantics), RFC 9112 (HTTP/1.1), RFC 9113 (HTTP/2), plus official API documentation for the exact Netty/proxy versions in use.
