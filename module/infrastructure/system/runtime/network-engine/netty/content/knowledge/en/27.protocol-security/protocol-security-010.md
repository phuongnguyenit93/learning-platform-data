# Redacting Payloads, Tokens, and Personal Data in Netty Logs

## 1. Problem and Objective

In an asynchronous server or client built with Netty, logs help diagnose connection errors, track latency, detect decoding issues, and correlate processing steps across `Channel`, `ChannelPipeline`, and `EventLoop`. Yet the very same pipeline can process passwords, access tokens, session cookies, identity information, and business payloads. Logging raw `ByteBuf`, `HttpRequest`, WebSocket messages, or exceptions can copy sensitive data to stdout, centralized logging systems, APM, backups, and operators' devices.

**Lesson objective:** establish logging practices that preserve enough diagnostic visibility while minimizing information that can identify users or enable account takeover. After this lesson, learners can:

- Identify leak points in handlers, codecs, TLS, HTTP, and observability tools.
- Distinguish complete removal, partial masking, and pseudonymization; choose the right policy per data field.
- Design **allowlist-based** logs while preserving forwarding semantics and Netty memory management.
- Use `EmbeddedChannel` to verify that canary secrets intentionally placed in requests never appear in log output.
- Protect logs at creation time, in transit, and in storage systems.

The primary example scope is **Netty HTTP/1.1**, yet the principles apply to custom TCP, UDP, WebSocket, protobuf, and other protocol handlers. Logs sanitized at the HTTP layer do not guarantee that socket-layer or business-layer logs are safe.

## 2. Why Does TLS Not Prevent Data Leakage Through Logs?

TLS protects data *in transit*. Once `SslHandler` decrypts incoming data, subsequent handlers can see plaintext payloads; on outbound, data can also pass through business handlers before encryption. Even if the network uses TLS 1.3, a misplaced payload log statement still writes plaintext to disk.

~~~text
Inbound flow (client -> server):
Socket -> SslHandler -> HttpServerCodec -> SafeAuditHandler -> BusinessHandler
              |                |                  |
          decrypts TLS     decodes HTTP     logs only safe metadata

Outbound flow: outbound events normally travel in reverse
through the pipeline; SslHandler encrypts data before writing to the socket.
~~~

A handler's position determines what data type it observes. Before `SslHandler` on inbound is normally TLS ciphertext; after `SslHandler` can be plaintext. Before a codec may be `ByteBuf`; after the codec are `HttpRequest`, `HttpContent`, or protocol objects. Never infer a log handler is safe just because it sits "near the socket" or because HTTPS is enabled.

**Typical scenario:** a `POST /login` request contains `Authorization: Bearer ...`, cookies, email, and password in JSON. Adding `LoggingHandler` to diagnose HTTP errors can accidentally log full credentials. Changing the log level from `INFO` to `DEBUG` or enabling hex dumps during an incident can also expose far more data than operators realize.

## 3. Identifying Leak Sources in Netty

| Source | Data That Can Leak | Control |
| --- | --- | --- |
| `LoggingHandler`, debug/wire logs | ByteBuf/ByteBufHolder, hex dumps; string representations of other messages | Avoid generic protocol logging on production flows holding secrets; replace with structured allowlisted events |
| `ByteBuf.toString(CharsetUtil.UTF_8)`, `ByteBufUtil.prettyHexDump` | Plaintext payloads or recoverable hex | Never stringify entire buffers for logs; log only event type, state, and length if allowed |
| `HttpRequest.uri()`, `QueryStringDecoder`, `HttpHeaders` | Queries with tokens, emails, password-reset codes; Authorization, Cookie, Set-Cookie | Log only defined **route templates**; never log raw URIs, queries, or header maps |
| `FullHttpRequest`, `HttpContent`, `WebSocketFrame` | JSON, forms, multipart, messages, files | Measure only needed metadata (e.g., message type and byte count); never print contents |
| `toString()` on DTOs/protobuf/exceptions | Sensitive fields, error messages embedding input | Never rely on `toString()` to "auto-sanitize"; build dedicated log schemas |
| `Channel.remoteAddress()`, trace/span attributes | IPs, device addresses, identifiers, tags carrying user data | Classify per data policy; do not log by default when unneeded |
| Metrics, tracing, access logs, error reporters | Full URLs, headers, bodies, exception messages, baggage | Filter before sending to OpenTelemetry, APM, or centralized collectors |

With `LoggingHandler`, configuring `ByteBufFormat.SIMPLE` reduces hex dump output for **ByteBuf**, yet **is not a secret-redaction mechanism for every message type**. The handler still formats other objects with `toString()`, and HTTP requests may include headers. Therefore, never treat `SIMPLE` or lowering log levels as guaranteed leak prevention.

**Unsafe** examples:

~~~java
// Every line below can write secrets to log storage.
logger.debug("request={}", request);
logger.debug("headers={}", request.headers());
logger.debug("raw_body={}", content.toString(CharsetUtil.UTF_8));
logger.debug("payload_hex={}", ByteBufUtil.prettyHexDump(content));
logger.warn("authentication failed, token={}", authorizationHeader);

// Never enable by default for production traffic carrying sensitive data:
pipeline.addLast("wireLog", new LoggingHandler(LogLevel.DEBUG));
~~~

In unavoidable cases requiring wire logs during an incident, use an isolated diagnostic scope, synthetic data containing no real secrets, an auto-expiry time limit, and strict output controls. "Masking in the dashboard" is too late once raw logs have already been stored or shipped.

## 4. Redaction Policy: Decide Before Writing Code

**Default rule:** do not dump source data into logs and try to scrub it with regexes; decide upfront which fields are permitted and build a fresh record from those fields alone. Logs can support diagnostics using event type, route, status, timing, message size, and normalized error codes.

| Data Category | Examples | Default Policy |
| --- | --- | --- |
| Auth secrets | Passwords, OTPs, JWT access/refresh tokens, API keys, session cookies, private keys | **Omit values completely**; if needed, log boolean `credential_present=true/false` |
| Direct personal data | Emails, phone numbers, full names, ID numbers, addresses | Do not log; only approved truncated/redacted business representations when justified |
| Indirect identifiers | IPs, user IDs, device IDs, request paths containing IDs | Minimize; use route templates or controlled pseudonyms when genuinely needed |
| Business content | JSON bodies, chat messages, WebSocket payloads, forms, files | Do not log contents; consider message type, size, schema version |
| Operational info | Event names, normalized HTTP methods, status codes, latency, error codes | Allowed under clear schema and bounded detail |

Common misconceptions:

1. **Truncating** a token or masking only a few characters does not make it safe. Tokens may remain identifiable, reusable in some schemes, or assist correlation attacks.
2. **Base64 and hex are encodings, not redaction**; anyone reading logs can decode them back.
3. **Plain SHA-256** on emails, phone numbers, or low-entropy IDs can be brute-forced via dictionaries. If a stable correlation ID is strictly needed, consider `HMAC-SHA-256` with a secret key managed outside source code, scoped in purpose and lifetime, with context separation on inputs. HMAC values remain linkable data, not automatically anonymous.
4. **Regexes are only a secondary safety net** when auditing logs; they miss new field names, nested structures, URL-encoding, Unicode, multipart, and binary protocols. Enforce schemas and allowlists directly at log emission points.
5. **Booleans and metadata need scrutiny too**: account existence, auth state, or activity timestamps may be sensitive in some products. Omit such flags if operations do not need them.

### Choosing Minimal Log Fields

A structured access log entry might look like:

~~~json
{
  "event": "http_request_complete",
  "method": "POST",
  "route": "/users/{id}",
  "status": 403,
  "latency_ms": 18,
  "request_id": "generated-server-side-id",
  "error_code": "ACCESS_DENIED"
}
~~~

`route` is a **route template** from the router, not an actual path like `/users/alice@example.com`. `request_id` is server-generated or strictly validated; never log a raw client-supplied `X-Request-ID` header directly. `error_code` is a finite internal code, not `exception.getMessage()`. If no route template matched yet, use a constant value like `other`.

Never log full `User-Agent`, `Referer`, `Host`, `Origin`, or "seemingly harmless" headers just because their name is not on a secret list: client-controlled values can carry emails, tokens, control characters, or identifiers.

## 5. Building a Safe HTTP/1.1 Logging Handler

The example below logs only three normalized attributes: method, route template, and whether an Authorization header is present. `SafeHttpAuditHandler` never reads the body, never calls `toString()` on the request, never retains `ByteBuf`s, and forwards the exact original object to the next handler.

**Example file: `SafeHttpAuditHandler.java`** (Java 8+, Netty 4.1 API):

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpRequest;

import java.util.Objects;
import java.util.function.Consumer;

public final class SafeHttpAuditHandler extends ChannelInboundHandlerAdapter {
    // Consumer receives only allowlisted log data.
    // Production: callback must be fast and never block EventLoop.
    private final Consumer<AuditEvent> sink;

    public SafeHttpAuditHandler(Consumer<AuditEvent> sink) {
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) throws Exception {
        if (msg instanceof HttpRequest) {
            HttpRequest request = (HttpRequest) msg;
            AuditEvent event = new AuditEvent(
                safeMethod(request.method()),
                routeTemplate(request.uri()),
                request.headers().contains(HttpHeaderNames.AUTHORIZATION)
            );

            // Observability failures must not drop network messages.
            try {
                sink.accept(event);
            } catch (RuntimeException logFailure) {
                // Production: increment audit_sink_failure counter containing
                // no request data; do not log exception message.
            }
        }

        // Do not retain, do not release; ownership passes downstream.
        ctx.fireChannelRead(msg);
    }

    private static String safeMethod(HttpMethod method) {
        if (HttpMethod.GET.equals(method)) return "GET";
        if (HttpMethod.POST.equals(method)) return "POST";
        if (HttpMethod.PUT.equals(method)) return "PUT";
        if (HttpMethod.DELETE.equals(method)) return "DELETE";
        return "OTHER"; // Do not log arbitrary method strings from requests
    }

    private static String routeTemplate(String uri) {
        // URI is read only inside the router; never emitted to logs.
        int q = uri.indexOf('?');
        String path = (q >= 0) ? uri.substring(0, q) : uri;

        if ("/login".equals(path)) return "/login";
        if ("/health".equals(path)) return "/health";
        if (path.startsWith("/users/")) return "/users/{id}";
        return "other"; // Unknown path: never log raw original
    }

    public static final class AuditEvent {
        public final String method;
        public final String route;
        public final boolean authorizationPresent;

        private AuditEvent(String method, String route, boolean authorizationPresent) {
            this.method = method;
            this.route = route;
            this.authorizationPresent = authorizationPresent;
        }

        public String toSafeLogLine() {
            return "event=http_request method=" + method
                + " route=" + route
                + " authorization_present=" + authorizationPresent;
        }
    }
}
~~~

Install the handler **after `HttpServerCodec`** to receive decoded HTTP objects. Example (`sslCtx`, `logger`, and `businessHandler` provided by the app):

~~~java
pipeline.addLast("tls", sslCtx.newHandler(channel.alloc()));
pipeline.addLast("httpCodec", new HttpServerCodec());
pipeline.addLast("safeAudit", new SafeHttpAuditHandler(
    event -> logger.info("{}", event.toSafeLogLine())
));
pipeline.addLast("business", businessHandler);
~~~

The code intentionally uses fixed illustrative routing to make the safety boundary clear. In real production apps, read the **matched route template** from the application's router after route resolution; never fall back to printing the raw path when matching fails. With HTTP/2, adapt this handler for HTTP/2 header/stream representations. For WebSocket or protobuf, map messages to corresponding allowlisted event types.

Notes when adapting this example to production:

- `Consumer` must never block the `EventLoop`. Avoid synchronous file/HTTP writes in handlers; forward small sanitized events to a bounded async appender with drop metrics.
- Never retain `HttpRequest`, `ByteBuf`, or `ByteBufHolder` inside log queues. If payload byte counts are needed, copy only the **number**, after weighing diagnostic value against privacy requirements.
- `HttpRequest` may precede multiple `HttpContent` chunks when streaming; the handler emits one event on the request head. Never use `Channel.attr()` as a single request-ID slot across HTTP keep-alive or multiplexed connections: one channel can serve many requests.
- If the sink fails, the example still forwards the message. Apps need a separate metric for log sink failures; the `catch` block does not imply silently dropping mandatory audit logs without alerts. For legally regulated auditing, design durable queues and separate failure policies.
- For client-controlled inputs, log only normalized values or values encoded/escaped for the log format. Strings with CR/LF can cause *log forging* if inserted verbatim into line-based logs.

## 6. Testing Against Data Leaks with EmbeddedChannel

Tests should deliberately plant a "canary" secret across **multiple locations**: query, headers, cookies, and body. Then verify the handler's logs contain neither the canary nor the email. Also verify the request passes through the pipeline intact so redaction does not break processing or memory safety.

Example test using JUnit 5 and `EmbeddedChannel`:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.util.CharsetUtil;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class SafeHttpAuditHandlerTest {
    @Test
    void doesNotLeakTokensOrPersonalData() {
        String canary = "CANARY_SECRET_NEVER_LOG_7341";
        String email = "alice@example.com";
        List<String> logLines = new ArrayList<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SafeHttpAuditHandler(event -> logLines.add(event.toSafeLogLine()))
        );

        FullHttpRequest request = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1,
            HttpMethod.POST,
            "/users/" + email + "?access_token=" + canary,
            Unpooled.copiedBuffer(
                "{\"password\":\"" + canary + "\",\"email\":\"" + email + "\"}",
                CharsetUtil.UTF_8
            )
        );
        request.headers().set(HttpHeaderNames.AUTHORIZATION, "Bearer " + canary);
        request.headers().set(HttpHeaderNames.COOKIE, "sid=" + canary);

        assertTrue(channel.writeInbound(request));
        Object forwarded = channel.readInbound();
        assertSame(request, forwarded);

        // Consumer received message so consumer must release once.
        ReferenceCountUtil.release(forwarded);
        channel.finishAndReleaseAll();

        assertEquals(1, logLines.size());
        String emitted = String.join("\n", logLines);
        assertFalse(emitted.contains(canary));
        assertFalse(emitted.contains(email));
        assertFalse(emitted.contains("Bearer"));
        assertTrue(emitted.contains("route=/users/{id}"));
        assertTrue(emitted.contains("authorization_present=true"));
    }
}
~~~

This test proves only that **the sink injected into the handler** did not receive sensitive data in this scenario. During integration, also check real appenders, pipeline `LoggingHandler`s, access logs, OpenTelemetry/APM collectors, exception reporters, and reverse-proxy logs. Expand coverage with malformed requests, URL-encoded emails/tokens, large bodies, fragmented frames, duplicate headers, auth errors, timeouts, and canceled connections.

A useful regression check is planting **distinct canary values per data layer** and searching accessible log outputs in test environments. If a canary appears, locate its emission source and fix it at the root rather than merely adding a display filter where logs are read.

## 7. Controlled Logging and Tracing Design

### Do Not Overlook Secondary Log Sources

A request typically crosses multiple layers: load balancer → proxy → Netty → auth handler → business handler → tracing exporter → log storage. The same secret can appear in queries, headers, exception messages, tags, span attributes, or third-party library logs. Safety policies must cover every output path, including connection-init logs and error logs outside example handlers.

Use **finite event codes** such as `TLS_HANDSHAKE_FAILED`, `HTTP_BAD_REQUEST`, `AUTH_REJECTED` and **controlled reason codes** instead of printing raw exceptions or requests. If stack traces are needed for diagnosis, enable them only where exception data is sanitized, access-restricted, and retention-limited. `exception.getMessage()` may include client values or tokens concatenated by libraries.

For correlation, generate request IDs or trace IDs independent of personal data. Never place emails, access tokens, phone numbers, or raw IPs into MDC, baggage, span names, or metric labels; observability systems often collect and replicate those fields automatically. Keep cardinality bounded using route templates and fixed error codes.

### Redact at the Source, Protect Across the Log Lifecycle

1. **At the source:** emit events only from allowlists; audit logger calls, `toString()`, `prettyHexDump`, and debug handlers.
2. **In transit:** use TLS for log shipping channels, least-privilege service accounts, and avoid shipping to uncontrolled diagnostic endpoints.
3. **In storage:** restrict read access, enforce retention windows, separate environments, and control exports/backups.
4. **When leaks are discovered:** disable the emission point, remediate already-propagated log data per incident procedures; for still-valid tokens, revoke/rotate immediately instead of only patching code.

Never use raising production log levels as a diagnostic shortcut. Load testing and logging design must account for string-formatting cost, appender synchronization, I/O pressure, async queue limits, and GC pressure—especially critical because the `EventLoop` must never suffer prolonged blocking.

## 8. Practice Scenario

**Context:** after deployment, operations notices rising 401 rates on `POST /login`. Previously the system had:

~~~java
logger.warn("login failed: uri={}, headers={}, body={}",
    request.uri(), request.headers(), body.toString(CharsetUtil.UTF_8));
~~~

That line could log access tokens in queries/headers, session cookies, emails, and passwords. A proper fix draws info from a normalized event at the auth and routing layers:

~~~java
logger.warn("event=auth_rejected route={} reason={} request_id={}",
    "/login", "INVALID_CREDENTIALS", safeServerGeneratedRequestId);
~~~

`safeServerGeneratedRequestId` is created and managed by the app for **each request**, never taken verbatim from input; the snippet shows the log pattern rather than complete ID-generation code. To count errors per endpoint, a counter `auth_rejected_total{route="/login",reason="INVALID_CREDENTIALS"}` suffices for alerting without emails or passwords.

**Extension exercises:**

1. For a WebSocket server, list every place `TextWebSocketFrame` or `BinaryWebSocketFrame` could be logged and design an event schema containing only `message_type`, `payload_size_bucket`, and `close_code`.
2. For a custom TCP protocol, locate every conversion of `ByteBuf` to strings, audit `ReferenceCountUtil`/`release()`, and replace dump logs with event/size/error code.
3. Add an `EmbeddedChannel` test with URL-encoded queries, duplicate `Cookie` headers, and an unmatched route. Assert the output shows `other` or the defined route template, never any raw input values.

## 9. Evaluation Checklist

- [ ] Logs in Netty handlers contain only fields from allowlisted schemas; no raw requests/bodies/headers/URIs printed.
- [ ] No `LoggingHandler` or hex dumps enabled on live traffic with sensitive payloads; checked both `SIMPLE` format and objects calling `toString()`.
- [ ] Access tokens, refresh tokens, cookies, passwords, OTPs, API keys, and private keys appear in zero log sinks.
- [ ] Routes, error codes, methods, statuses, and trace IDs are normalized; client inputs never go directly into metric labels, MDC, or span attributes.
- [ ] Handlers forward messages and manage `ByteBuf` ownership cleanly; logging never blocks the `EventLoop`.
- [ ] Canary tests exist for handler logs plus integration tests across the full log pipeline; access rights and retention are bounded.
- [ ] Procedures exist to shut off bad log emitters, revoke leaked tokens, and remediate replicated log data.

**Takeaway:** strong observability comes from **intentionally designed events**. Recording only what is needed to explain system behavior preserves operational visibility while minimizing data leakage across Netty and surrounding observability services.
