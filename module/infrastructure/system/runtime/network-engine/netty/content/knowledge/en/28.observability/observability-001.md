# Logging by ChannelId and Request Correlation IDs in Netty

## 1. Objectives and Real-World Scenarios

A Netty server handles thousands of TCP connections; each connection can exchange multiple messages or multiple HTTP requests. When a customer reports "the request returned a 500 error," a `channelInactive` log line indicates that a connection closed, but it is not enough to identify **which request** failed. Conversely, logging only the request ID makes it difficult to trace timeouts, TLS handshakes, connection resets, or backpressure at the transport layer.

After this lesson, learners will be able to:

- Distinguish `ChannelId`, request correlation ID (`request_id`), and `trace_id`; understand the lifetime and scope of each identifier.
- Attach both identifiers to relevant logs, from receiving the request to finishing writing the response.
- Propagate request IDs safely across the Netty pipeline and asynchronous steps without mixing up data between requests.
- Test the logging flow with `EmbeddedChannel`, standardize log fields, and reduce sensitive data leakage.

**Module context:** Netty is an asynchronous network programming platform built on `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports. Because one `EventLoop` serves multiple channels and one channel can serve multiple requests, log context placement must align with this execution model.

## 2. Three Identifiers Answering Three Different Questions

| Identifier | Where is it created/received? | Lifetime scope | Question it answers |
| --- | --- | --- | --- |
| `channel_id` | `ctx.channel().id()`, assigned by Netty for the channel | Entire `Channel` lifecycle | Which network events occurred on the same channel? |
| `request_id` | Generated at the request ingress boundary, or accepted with validation from a trusted upstream | One logical request | Which logs belong to the same request? |
| `trace_id` / `span_id` | Distributed tracing system, typically via W3C Trace Context | One cross-service trace / one span | Which services and processing steps did the request pass through? |

In Netty, retrieve the channel ID using `ctx.channel().id().asLongText()` or the short form `asShortText()`. The long form is better suited for aggregating logs across multiple processes; **do not treat either form as a durable ID, user identity, or security key**. In centralized queries, combine them with `service` and `instance_id` to know which process emitted the log. After a reconnect, a client typically receives a new channel with a new ID.

Example of a TCP connection carrying two HTTP/1.1 requests over keep-alive:

~~~text
Channel C1: channelActive
     |
     +-- Request R1: GET /orders       -> response 200
     |
     +-- Request R2: GET /orders        -> response 500
     |
Channel C1: channelInactive
~~~

Both R1 and R2 carry `channel_id=C1`; each request must have a distinct `request_id`. Searching for all logs with `channel_id=C1` yields the connection history; searching for `request_id=R2` isolates the processing flow of the failing request. With HTTP/2 multiplexing, streams can run concurrently over one TCP connection; if using `Http2MultiplexHandler`, you must distinguish the stream channel's ID from the parent connection channel's ID.

## 3. Designing a Consistent Log Schema

Logs should be emitted as events with machine-readable fields. Core field names:

| Field | Meaning | Rules |
| --- | --- | --- |
| `timestamp`, `level`, `service`, `instance_id` | Time, severity, emission source | Uniformly added by the logger/collector; timestamp includes timezone |
| `event` | Event type | Low-variance names: `channel_open`, `request_start`, `response_done` |
| `channel_id` | Lookup key for events on a channel | Present on both network and request events |
| `request_id` | Lookup key for a single request | Present once a request has been identified |
| `trace_id`, `span_id` | Distributed tracing keys | Added when tracing instrumentation is present |
| `route`, `method`, `status` | HTTP context | Use route templates; avoid raw URIs/queries containing sensitive data |
| `duration_ms`, `outcome`, `error_type` | Duration and result | Measured with a monotonic clock; errors categorized consistently |

Example events for two requests on the same connection (abbreviated for readability):

~~~json
{"event":"channel_open","channel_id":"C1","instance_id":"netty-01"}
{"event":"request_start","channel_id":"C1","request_id":"R1","method":"GET","route":"/orders"}
{"event":"response_done","channel_id":"C1","request_id":"R1","status":200,"duration_ms":12,"outcome":"write_success"}
{"event":"request_start","channel_id":"C1","request_id":"R2","method":"GET","route":"/orders"}
{"event":"response_done","channel_id":"C1","request_id":"R2","status":500,"duration_ms":43,"outcome":"write_success"}
{"event":"channel_close","channel_id":"C1","instance_id":"netty-01"}
~~~

The values C1/R1/R2 are illustrative; the implementation below uses Netty's `ChannelId` and UUIDs. The `status` field is the HTTP status; `outcome=write_success` only indicates that Netty's write succeeded, so it can appear alongside `status=500`. The `response_done` log line should be emitted after the `ChannelFuture` completes, because calling `writeAndFlush()` **does not mean** the data has been successfully written by Netty. A successful `ChannelFuture` still does not prove that the client has processed the response.

## 4. Sample Netty HTTP/1.1 Implementation

Assume the application uses Netty 4.1.x, Java 17 or higher, and SLF4J with a configured logging backend. This sample clearly shows the lifecycle of both ID types over HTTP keep-alive. The terminal handler **consumes** `FullHttpRequest` and returns a response directly; in a real application, replace the simulated handling branch with a business handler carrying `RequestContext`.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.QueryStringDecoder;
import io.netty.handler.codec.http.HttpVersion;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class ObservabilityHttpHandlers {
    private static final Logger LOG =
        LoggerFactory.getLogger(ObservabilityHttpHandlers.class);

    private ObservabilityHttpHandlers() {}

    // Call this method from initChannel(SocketChannel ch) when initializing the pipeline.
    public static void install(ChannelPipeline pipeline) {
        pipeline.addLast("httpCodec", new HttpServerCodec());
        pipeline.addLast("aggregator", new HttpObjectAggregator(64 * 1024));
        pipeline.addLast("connectionLog", new ConnectionLogHandler());
        pipeline.addLast("requestLog", new CorrelatedHttpHandler());
    }

    public static final class ConnectionLogHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelActive(ChannelHandlerContext ctx) throws Exception {
            LOG.info("event=channel_open channel_id={}",
                ctx.channel().id().asLongText());
            super.channelActive(ctx);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) throws Exception {
            LOG.info("event=channel_close channel_id={}",
                ctx.channel().id().asLongText());
            super.channelInactive(ctx);
        }
    }

    public static final class CorrelatedHttpHandler
            extends SimpleChannelInboundHandler<FullHttpRequest> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    FullHttpRequest request) {
            // Each invocation corresponds to one request fully assembled by the aggregator.
            // Do not store the request ID in a channel-wide AttributeKey.
            String channelId = ctx.channel().id().asLongText();
            String requestId = UUID.randomUUID().toString();
            long startedNanos = System.nanoTime();

            // Use only the classified route; do not log raw URI and query.
            String path = new QueryStringDecoder(request.uri()).path();
            boolean isHealth = HttpMethod.GET.equals(request.method())
                && "/health".equals(path);
            String route = isHealth ? "/health" : "unmatched";
            HttpResponseStatus status = isHealth
                ? HttpResponseStatus.OK
                : HttpResponseStatus.NOT_FOUND;

            LOG.info("event=request_start channel_id={} request_id={} "
                    + "method={} route={}",
                channelId, requestId, request.method().name(), route);

            byte[] payload = (isHealth ? "ok\n" : "not found\n")
                .getBytes(StandardCharsets.UTF_8);
            FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1, status,
                Unpooled.wrappedBuffer(payload)
            );
            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE, "text/plain; charset=UTF-8");
            response.headers().setInt(
                HttpHeaderNames.CONTENT_LENGTH, payload.length);
            response.headers().set("X-Request-Id", requestId);

            boolean keepAlive = HttpUtil.isKeepAlive(request);
            if (keepAlive) {
                response.headers().set(
                    HttpHeaderNames.CONNECTION, HttpHeaderValues.KEEP_ALIVE);
            }

            // The variables above are captured INDIVIDUALLY for this request.
            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener((ChannelFutureListener) future -> {
                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - startedNanos);

                if (future.isSuccess()) {
                    LOG.info("event=response_done channel_id={} request_id={} "
                            + "status={} duration_ms={} outcome=write_success",
                        channelId, requestId, status.code(), durationMs);
                } else {
                    Throwable error = future.cause();
                    String errorType = error == null ? "unknown"
                        : error.getClass().getSimpleName();
                    LOG.warn("event=response_done channel_id={} request_id={} "
                            + "status={} duration_ms={} outcome=write_error "
                            + "error_type={}",
                        channelId, requestId, status.code(), durationMs,
                        errorType);
                }

                if (!keepAlive) {
                    future.channel().close();
                }
            });
            // SimpleChannelInboundHandler automatically releases the request after the callback.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            LOG.warn("event=pipeline_error channel_id={} error_type={}",
                ctx.channel().id().asLongText(),
                cause.getClass().getSimpleName());
            ctx.close();
        }
    }
}
~~~

Install these handlers in `initChannel` of `ServerBootstrap` after configuring `EventLoopGroup` and the server channel. `HttpServerCodec` reads/writes HTTP; `HttpObjectAggregator` combines content chunks into a `FullHttpRequest` (example limit: 64 KiB); `ConnectionLogHandler` logs the channel lifecycle; `CorrelatedHttpHandler` creates a per-request ID and responds with an `X-Request-Id` header. The response uses an independent buffer, while the request is automatically released by `SimpleChannelInboundHandler`; when passing a request to another thread, you must explicitly manage `retain/release` or copy the needed data.

The sample only accepts GET `/health` for illustration. It does not replace routing, authentication, TLS, timeout rules, application HTTP error handlers, or production logging configuration. Here, `exceptionCaught` logs the error type and closes the channel when an error reaches the handler; errors handled in other handlers must have their own logging policy so they are neither missed nor duplicated.

**Why not store a single request ID on the channel?** Two requests can overlap under HTTP pipelining, HTTP/2, or multiplexed TCP protocols. If R1 writes `channel.attr(REQUEST_ID).set("R1")` and then R2 updates it to `"R2"` before R1's callback runs, the callback will log the wrong ID. Attaching context to *each* request object or capturing immutable values in a closure as shown in the example guarantees correctness. At the raw TCP layer, message boundaries must be determined with a frame decoder before assigning an ID; a single `channelRead()` call is not necessarily one logical message.

## 5. Propagating Context Through the Pipeline and Asynchronous Tasks

In the example above, `channelId` and `requestId` are local variables captured by the `ChannelFutureListener` callback. If business logic is moved to downstream handlers, encapsulate the context to pass it along with the **message**:

~~~java
public record RequestContext(
    String channelId,
    String requestId,
    long startedNanos
) {}

public record BusinessCommand(
    RequestContext context,
    String operation,
    String resourceKey
) {}
~~~

After the codec/decoder, create a `BusinessCommand` (or equivalent message wrapper) for each request; downstream handlers use `command.context().requestId()` and forward the context together with business data. If a message contains a `ByteBuf` or a `ReferenceCounted`, ownership and release conventions must be explicit; the records above merely illustrate storing immutable metadata.

For SLF4J's `MDC`, note that it is typically backed by `ThreadLocal`. Since one `EventLoop` serves many channels, **do not** call `MDC.put("request_id", ...)` once in `channelActive` and only `MDC.clear()` in `channelInactive`. Context can leak into the next request. If the backend requires MDC to automatically inject fields into every log line, open a scope only while executing that specific block of code and always restore the previous state:

~~~java
import java.util.Map;
import org.slf4j.MDC;

static void withRequestMdc(RequestContext context, Runnable work) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        MDC.put("channel_id", context.channelId());
        MDC.put("request_id", context.requestId());
        work.run();
    } finally {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
~~~

When using `CompletableFuture`, worker pools, schedulers, or `ctx.executor().execute(...)`, **capture `RequestContext` and recreate the MDC scope inside the callback running on the target thread**; MDC does not automatically propagate across thread boundaries or all asynchronous callbacks. Conceptual example:

~~~java
RequestContext context = new RequestContext(channelId, requestId, startedNanos);
workerPool.execute(() -> {
    withRequestMdc(context, () ->
        LOG.info("event=business_start operation=lookup"));

    // When interacting with the Channel again, switch back to its EventLoop.
    ctx.executor().execute(() ->
        withRequestMdc(context, () ->
            LOG.info("event=business_callback channel_id={} request_id={}",
                context.channelId(), context.requestId())));
});
~~~

`workerPool` is a resource-bounded executor managed by the application. Do not run blocking tasks or long synchronous disk-writing loggers on the `EventLoop`. When work completes off-thread, return to `ctx.executor()` to interact with channel-bound state in accordance with the threading model.

## 6. Accepting IDs from Clients, Integrating Tracing, and Log Security

**At the public edge, the simple default is to generate a new `request_id` on the server** as in the sample code. If the system has a trusted gateway that needs to preserve an ID across services, accept the `X-Request-Id` header only according to a trust boundary policy: single value, length limit, allowed character set, rejection of control/CRLF characters, and regeneration if invalid. Never use a client-supplied header for access control decisions or as authentication proof.

Example input validation policy (applied only when upstream is permitted to pass an ID):

~~~java
private static final java.util.regex.Pattern SAFE_ID =
    java.util.regex.Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

static String acceptedIdOrNew(String trustedHeader) {
    if (trustedHeader != null && SAFE_ID.matcher(trustedHeader).matches()) {
        return trustedHeader;
    }
    return java.util.UUID.randomUUID().toString();
}
~~~

If cross-service tracing is needed, prefer OpenTelemetry instrumentation and the W3C `traceparent`/`tracestate` standard instead of repurposing `channel_id` as a trace ID. You can log `channel_id`, `request_id`, and `trace_id` simultaneously. `request_id` aids log lookup, while trace/span tracks multi-service call chains.

Do not place in logs or MDC: passwords, tokens, `Authorization` headers, cookies, payload bodies, session keys, personal information, or raw URI queries. For routes like `/users/12345`, log the route template `/users/{id}` instead of the user ID; if an IP address is needed for investigation, comply with data policies and retention limits. Avoid logging raw error messages if they might contain sensitive data; prefer categorized `error_type`/`error_code` values.

## 7. Testing Behavior with EmbeddedChannel

Because `CorrelatedHttpHandler` accepts `FullHttpRequest`, we can test the handler in isolation without starting real sockets. The following test proves that **the same channel** receives **two different request IDs** and that the returned ID can be used to look up logs.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpVersion;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CorrelatedHttpHandlerTest {
    @Test
    void differentRequestIdsOnTheSameChannel() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ObservabilityHttpHandlers.CorrelatedHttpHandler());
        try {
            channel.writeInbound(new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1, HttpMethod.GET, "/health"));
            FullHttpResponse first = channel.readOutbound();
            assertNotNull(first);
            String firstId = first.headers().get("X-Request-Id");
            assertNotNull(firstId);
            assertEquals("3", first.headers().get(
                HttpHeaderNames.CONTENT_LENGTH)); // "ok\n" contains 3 bytes
            first.release();

            channel.writeInbound(new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1, HttpMethod.GET, "/health"));
            FullHttpResponse second = channel.readOutbound();
            assertNotNull(second);
            String secondId = second.headers().get("X-Request-Id");
            assertNotNull(secondId);
            assertNotEquals(firstId, secondId);
            second.release();
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

To test actual log output, attach an in-memory appender from the logging backend and verify that the (`channel_id`, `request_id`) pair appears consistently in `request_start` and `response_done`; do not hardcode exact UUID values in tests. Additional scenarios to test include: HTTP keep-alive with multiple requests; failed response writes; invalid/trusted headers if the application accepts external IDs; callbacks completing out of order; and MDC context cleanup when a task throws an exception.

## 8. Operations and Troubleshooting

When investigating a failure, start from the `request_id` returned by the server in the response or from a verified error report. Locate `request_start`, business steps, `response_done`, and cross-reference the same `channel_id` to check for disconnects, timeouts, backpressure, or TLS events near that timestamp. If only a `channel_close` event exists before any request was received, do not fabricate a dummy request ID: this is a connection-layer event.

Metrics to observe alongside logs include: active channel count, channel exception/close count, request count by status, latency distribution, write failure rate, logger queue depth, and dropped log count. Metrics use normalized labels such as `status` or `route`; **do not** use `request_id`/`channel_id` as metric labels because their cardinality is too high. Under high traffic, apply log levels, sampling for success logs, and a bounded-queue async appender; still ensure error logs remain investigable and expose a metric counting dropped logs.

Common design mistakes:

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Multiple `request_id` values appear for the same request | Each handler regenerates an ID | Generate the ID once at the ingress boundary and pass `RequestContext` |
| R1 logs carry R2's ID | Channel-wide `AttributeKey` or overly long-lived MDC | Keep ID per message/callback; scope MDC with `try/finally` |
| `channel_id` exists but no request is found | Error occurred before decoding, e.g., TLS/HTTP parsing | Log connection-layer events separately; do not assign a dummy request ID |
| `response_done` logged but client reports missing response | Write future success does not guarantee client receipt/processing | Cross-reference client logs, timeouts, and traces; do not misinterpret write futures |
| Slow log queries and bloated metrics | Dynamic IDs used as metric labels or unstandardized fields | Use IDs only for log/trace lookup; keep metric labels bounded |

## 9. Practice Exercises

1. Extend the code to attach `request_id` to logs of an asynchronous business processing step, intentionally complete R2 before R1, and verify that IDs are not swapped.
2. Add correlation to a custom TCP protocol: after `LengthFieldBasedFrameDecoder`, generate an ID per logical frame (or use an existing protocol ID) and describe how to match requests with responses.
3. Propose a log schema for a TLS handshake failure prior to an HTTP request: which fields can appear, which fields must be absent, and how would you investigate that connection?

**Key takeaway:** `ChannelId` answers "what happened on this connection/channel," `request_id` answers "what happened to this request," and `trace_id` tracks flows across services. In asynchronous systems, log quality depends on preserving the right context at **every message and callback boundary**.
