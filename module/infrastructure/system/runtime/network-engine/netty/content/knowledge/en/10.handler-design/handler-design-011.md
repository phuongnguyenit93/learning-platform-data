# Keeping Handlers Small and Avoiding Cyclic Pipeline Dependencies

In Netty, a `ChannelPipeline` can contain dozens of `ChannelHandler`s: framing, decoding, authentication, command processing, response formatting, logging, and error handling. This structure is powerful because each handler solves one step of the data flow. However, if one handler reads `ByteBuf`s, queries databases, looks up other handlers via `pipeline.get(...)`, adds/removes handlers arbitrarily, and calls back into upstream handlers, the pipeline turns into a web of cyclic dependencies that is hard to test and prone to lifecycle bugs.

**Core principle:** Each handler should have **one clear responsibility**, accept inputs via a **typed data/event contract**, and produce outputs for the next handler or write asynchronous replies. Dependencies must flow **one way** from I/O handling → protocol → business logic, never turning two handlers into mutually invoking objects.

This lesson belongs to the **Handler Design** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. Beyond structural design, we connect this to `EventLoop`, `Channel`, inbound/outbound pipelines, codecs, `ByteBuf`, reference counting, backpressure, TLS, and `EmbeddedChannel` testing to show how small handlers directly improve operational reliability.

## 1. What Is a Small Handler?

A small handler **is not measured by raw line count**. It is small when it has a focused scope of responsibility, clear input/output contracts, and can be tested independently or inside a minimal pipeline.

Example line-command TCP server:

| Handler | Single primary responsibility | Input → output |
| --- | --- | --- |
| `LineBasedFrameDecoder` | Delimit TCP frame boundaries and enforce max size | Byte stream → one `ByteBuf` per line |
| `StringDecoder` | Convert UTF-8 frame into string | `ByteBuf` → `String` |
| Application `CommandDecoder` | Parse command syntax | `String` → `Command` |
| `AuthorizationHandler` if needed | Verify permission to run command | `Command` → `AuthorizedCommand` or error |
| `BusinessHandler` | Apply command rules and produce result | `Command` → `Reply` |
| `ReplyEncoder` | Format response per protocol | `Reply` → `String` |
| `StringEncoder` | Encode response into bytes | `String` → `ByteBuf` |
| `ErrorHandler` | Classify unhandled errors and decide reply/close | `Throwable` → action |

Never let `BusinessHandler` parse raw TCP streams, manage a frame decoder's reference counts, and drive TLS handshakes. Every extra responsibility multiplies the reasons a handler must change when protocols or operational requirements evolve.

### Signs a Handler Is Overloaded

- A class knows wire byte formats, session state, database access, TLS, and connection close policies all at once.
- `channelRead()` branches across multiple lifecycle phases and maintains partial buffers despite codecs already existing in the pipeline.
- Unit tests must boot a full server and real TCP connections just to verify command parsing.
- A tiny change like adding a response field forces simultaneous edits to parsing, auth, and retry logic in the same class.
- A handler looks up and calls public methods on another handler via `ctx.pipeline().get(...)` or holds direct references to peer handlers.
- A handler runs `Thread.sleep()`, `Future.sync()`, or synchronous JDBC on the `EventLoop`.

**Do not split every single line into its own handler.** Small, tightly coupled validation checks sharing the same lifecycle belong together. The goal is reducing coupling, not maximizing class count.

## 2. Pipelines Are Event Flows, Not Arbitrary Object Call Graphs

Structurally, `ChannelPipeline` is an ordered chain of handlers. Events traverse matching handlers:

~~~text
TCP bytes
    │
    ▼
[FrameDecoder] → [StringDecoder] → [CommandDecoder] → [BusinessHandler]
                                                            │
                                                      creates Reply
                                                            │
                                                            ▼
TCP bytes    ← [StringEncoder] ← [ReplyEncoder] ← writeAndFlush(Reply)

Error branch:
error origin ──exceptionCaught/fireExceptionCaught──► [ErrorHandler]
~~~

- **Inbound** events such as `channelRead` travel **head → tail** through inbound handlers.
- **Outbound** events from `ctx.writeAndFlush(...)` travel **backward toward head** from the calling context through preceding outbound handlers.
- **Exception events** normally travel toward **tail** from the point emitted. Fallback error handlers should therefore sit after the stages whose errors they must observe.
- Handlers may **consume**, **forward**, **transform**, or **fail** messages, each with explicit ownership and propagation contracts.

Crucially, **a linear pipeline structure does not prevent cyclic logic inside handlers**. Cycles appear when handler A calls B directly and B calls back into A; when A re-emits events from the head of the pipeline; or when a business service retains a handler reference and triggers uncontrolled reverse callbacks.

### Two Event-Firing Calls Easily Confused

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Correct when this handler only observes and hands processing to
    // the next inbound handler after the current context.
    ctx.fireChannelRead(msg);

    // DO NOT also call ctx.pipeline().fireChannelRead(msg) here:
    // it starts a new inbound pass from the head of the pipeline,
    // risking duplicate processing or recursion if unintended.
}
~~~

`ctx.fireChannelRead(msg)` starts at **the next handler** after the context. `ctx.pipeline().fireChannelRead(msg)` starts from the head of the pipeline. Re-firing from a handler mid-pipeline feeds upstream handlers the exact same message again. With `ByteBuf`s, unclear ownership flows also invite double-releases or leaks.

**Rule:** forward a message at most along its defined path. If business completion needs to trigger a new step, emit a **new event or typed message** rather than pushing an old input buffer back to reuse an earlier handler.

## 3. What Is a Cyclic Pipeline Dependency?

Consider three handlers: `AuthenticationHandler`, `CommandHandler`, and `ResponseHandler`. A problematic design:

~~~text
AuthenticationHandler
       │ calls commandHandler.handle(...)
       ▼
CommandHandler
       │ calls authHandler.refreshSession(...)
       ▼
AuthenticationHandler
       │ calls responseHandler.send(...)
       ▼
ResponseHandler
       │ calls commandHandler.onSent(...)
       └───────────────────────────────► CommandHandler

Object dependencies: Auth → Command → Auth; Command → Response → Command.
~~~

Cycles like this cause severe issues:

1. **Unclear entry points:** did a message arrive from `channelRead()` or a direct call? Do pipeline invariants hold?
2. **Re-entrancy bugs:** the same session state is mutated a second time before the first callback returns.
3. **Hard handler replacement:** swapping a codec, updating auth, or removing a handler requires untangling cross-references.
4. **Painful testing:** testing a parser requires instantiating business and response handlers unrelated to syntax.
5. **Broken thread ownership:** handlers on different EventLoops or external async callbacks directly mutate the current handler's state.
6. **Stalls and error loops:** a write error gets routed back to the command handler, which tries writing an error again, causing infinite sends or improper closes.

To fix this, enforce a **one-way** dependency flow:

~~~text
ChannelPipeline
   │
   ▼
FrameDecoder ──► CommandDecoder ──► Authorization ──► BusinessHandler
                                                           │
                                                           ▼
                                                   ApplicationService
                                                           │
                                                    returns result DTO
                                                           │
                                                           ▼
                                                     ReplyEncoder
                                                           │
                                                           ▼
                                                    Netty outbound

ErrorHandler: receives error events from stages, picks reply/close.
Metrics: observes only, never drives business control flow.
~~~

Pure business classes should never depend on `ChannelHandlerContext` or call `pipeline.get(...)`. They accept normalized requests and return domain results; the network adapter layer translates results back onto the channel. That allows testing business logic without sockets.

### Depending on a Service vs. Depending on Another Handler

~~~java
// Good: handler knows only a business interface.
// Service holds no reference to ChannelHandlerContext or handlers.
final class CommandHandler extends SimpleChannelInboundHandler<Command> {
    private final CommandService service;

    CommandHandler(CommandService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Command command) {
        // Conceptual example: assumes fast processing
        // that never blocks the EventLoop.
        Reply reply = service.handle(command);
        ctx.writeAndFlush(reply);
    }
}
~~~

This is a **design illustration snippet**, omitting definitions for `Command`, `Reply`, and `CommandService`. For services hitting a DB or blocking HTTP, never call `service.handle` synchronously on the EventLoop; use async APIs or a bounded executor and write replies in a proper completion callback. The key idea is **dependency injection into business services**, never letting services inspect or reconfigure the pipeline.

## 4. Rules for Inter-Handler Contracts

Every handler should answer these questions clearly:

| Question | Explicit contract |
| --- | --- |
| Which input type does it accept? | `ByteBuf`, `String`, `Command`, or specific user event |
| Which output type does it emit? | Frame, parsed command, response DTO, or outbound bytes |
| When does it forward? | Once its own step completes, passing ownership onward |
| When does it consume? | When the message is fully handled here and needs no downstream step |
| What if input is invalid? | Throw typed error or reply/close per policy; never re-feed bad data from head |
| Who releases buffers? | Explicit `retain/release`, auto-release, or ownership handoff rule |
| Does the handler hold state? | Per-connection state in instance/`Channel.attr`; shared state thread-safe |
| May it block threads? | Never block `EventLoop`; offload when needed |
| Who decides the final reply? | Business handler or error responder per contract; avoid two layers replying |

To avoid passing raw `Object` everywhere with constant casting, define small immutable types:

~~~java
// Java 17+; records are plain application objects.
// Never store ByteBuf or ChannelHandlerContext inside them.
enum Verb { PING, ECHO, QUIT }

record Command(Verb verb, String argument) {}

record Reply(String text) {}
~~~

A decoder emits `Command`, the business handler accepts `Command`, and the encoder accepts only `Reply`. Explicit boundary types eliminate guessing whether a string is raw or already parsed.

If authentication is required, use a type like `AuthenticatedCommand` carrying verified identity or an explicit state contract. Avoid having `CommandHandler` call `authHandler.isLoggedIn()` while `AuthenticationHandler` also holds a reference to `CommandHandler`.

## 5. Netty 4.x Example: Multiple Small Handlers Without Cycles

Let us build an illustrative TCP server with this protocol:

- Each request is **one UTF-8 line**, terminated by `\n`, max length 1,024 bytes.
- `PING` → `PONG\n`.
- `ECHO hello` → `hello\n`.
- `QUIT` → `BYE\n`, then close the connection.
- Invalid command → `ERR:BAD_COMMAND\n` while keeping the connection open.
- Oversized frame → `ERR:TOO_LONG\n` then close, avoiding trusting corrupt framing.

Handler breakdown:

~~~text
Inbound:
bytes → LineBasedFrameDecoder → StringDecoder → CommandDecoder
                                                → BusinessHandler

Outbound from BusinessHandler or ErrorHandler:
Reply → ReplyEncoder → StringEncoder → bytes

Error branch:
decoder/business → ErrorHandler (reply/close)
~~~

In `addLast` order, **`StringEncoder` must come before `ReplyEncoder`**: outbound from the business handler travels backward toward head, hitting `ReplyEncoder` first to convert `Reply` to `String`, then `StringEncoder` to convert `String` to `ByteBuf`.

### 5.1. Server and Data Types

This example uses **Java 17+** (`record` and switch expressions) with Netty 4.x. Put the code into `SmallHandlerServer.java` to experiment; handlers are static nested classes for conciseness while maintaining strict responsibility separation.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class SmallHandlerServer {
    static final int MAX_LINE_BYTES = 1024;

    enum Verb { PING, ECHO, QUIT }
    record Command(Verb verb, String argument) {}
    record Reply(String text) {}

    private SmallHandlerServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch.pipeline());
                    }
                })
                .bind("127.0.0.1", 9000)
                .sync()  // Main thread only, never inside EventLoop handlers.
                .channel();

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    static void installPipeline(ChannelPipeline p) {
        p.addLast("frame",
                new LineBasedFrameDecoder(
                        MAX_LINE_BYTES, true, true));
        p.addLast("textIn",
                new StringDecoder(StandardCharsets.UTF_8));

        // Outbound runs in reverse: ReplyEncoder -> StringEncoder.
        p.addLast("textOut",
                new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("replyOut", new ReplyEncoder());

        // Inbound parses first, then runs business logic.
        p.addLast("parse", new CommandDecoder());
        p.addLast("business", new BusinessHandler());

        // Fallback for exceptions from decoder and business handler.
        p.addLast("errors", new ErrorHandler());
    }

    static final class BadCommandException extends DecoderException {
        BadCommandException() {
            // Do not embed untrusted user payload in exception messages.
            super("invalid command");
        }
    }

    // Syntax parsing only; no database calls, no writing responses.
    static final class CommandDecoder
            extends MessageToMessageDecoder<String> {

        @Override
        protected void decode(ChannelHandlerContext ctx,
                String line, List<Object> out) {

            if ("PING".equals(line)) {
                out.add(new Command(Verb.PING, ""));
            } else if ("QUIT".equals(line)) {
                out.add(new Command(Verb.QUIT, ""));
            } else if (line.startsWith("ECHO ")) {
                out.add(new Command(Verb.ECHO, line.substring(5)));
            } else {
                throw new BadCommandException();
            }
        }
    }

    // Executes lightweight commands and builds Reply; ignorant of codecs/sockets.
    static final class BusinessHandler
            extends SimpleChannelInboundHandler<Command> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, Command command) {

            Reply response = switch (command.verb()) {
                case PING -> new Reply("PONG");
                case ECHO -> new Reply(command.argument());
                case QUIT -> new Reply("BYE");
            };

            if (command.verb() == Verb.QUIT) {
                ctx.writeAndFlush(response)
                        .addListener(ChannelFutureListener.CLOSE);
            } else {
                ctx.writeAndFlush(response)
                        .addListener(
                                ChannelFutureListener.CLOSE_ON_FAILURE);
            }
        }
    }

    // Formats reply according to line protocol.
    static final class ReplyEncoder
            extends MessageToMessageEncoder<Reply> {

        @Override
        protected void encode(ChannelHandlerContext ctx,
                Reply reply, List<Object> out) {
            out.add(reply.text() + "\n");
        }
    }

    // Handles unconsumed exceptions; never calls back into other handlers.
    static final class ErrorHandler
            extends ChannelInboundHandlerAdapter {

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            if (hasCause(cause, TooLongFrameException.class)) {
                ctx.writeAndFlush(new Reply("ERR:TOO_LONG"))
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            if (hasCause(cause, BadCommandException.class)) {
                ctx.writeAndFlush(new Reply("ERR:BAD_COMMAND"))
                        .addListener(
                                ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            // Unknown error: close without exposing internal details.
            ctx.close();
        }

        private static boolean hasCause(Throwable error,
                Class<? extends Throwable> type) {
            Throwable current = error;
            for (int i = 0; current != null && i < 16; i++) {
                if (type.isInstance(current)) {
                    return true;
                }
                current = current.getCause();
            }
            return false;
        }
    }
}
~~~

### 5.2. Responsibility Boundaries in the Example

1. **`LineBasedFrameDecoder`:** knows only max line size and newline delimiters. TCP can deliver half a line or multiple lines in one read; the decoder handles that.
2. **`StringDecoder`:** only converts `ByteBuf` to UTF-8 strings. For protocols requiring strict rejection of invalid UTF-8 bytes, add explicit validation; the default string decoder does not replace a data contract.
3. **`CommandDecoder`:** only parses commands. Never calls `ctx.pipeline().get("business")` to invoke business handler methods directly.
4. **`BusinessHandler`:** receives parsed `Command`s and decides `Reply` or closes after `QUIT`. Knows nothing about byte-level framing.
5. **`ReplyEncoder`:** only formats responses; contains no `PING` or `ECHO` business branches.
6. **`ErrorHandler`:** receives upstream exceptions and decides reply/close. Never throws messages back into `CommandDecoder` for re-parsing.
7. **`StringEncoder`:** turns outbound `String` into socket bytes; placed properly along the outbound path.
8. **`ServerBootstrap`:** creates the listening channel, child channels, and `EventLoop`s; stores no business state in the server bootstrap.

Every handler in this example receives messages along **the predetermined pipeline direction**; no handler holds a reference to any other handler. `Reply` is merely intermediate data, not a "reverse call" into parsing.

**Implementation constraint:** the example logic is tiny and performs no blocking I/O. Never turn `BusinessHandler` into a synchronous JDBC caller assuming the pipeline remains fast. When business operations are slow, use async services or a bounded executor with in-flight request controls.

## 6. Why Typed Messages Beat Sharing Arbitrary Strings or ByteBufs

If every handler accepts `Object`, each stage must guess message types. One handler may implicitly expect a `String` with a command prefix, while another expects a formatted response or authenticated payload. Adding a new handler later exposes hidden coupling across these implicit assumptions.

Immutable DTO types make boundaries explicit:

```text
Network byte stream
       |
       v
  Frame / String
       |
       v
  Command {verb, argument}
       |
       v
  Business result: Reply {text}
       |
       v
  Encoded bytes
```

**Never embed `ChannelHandlerContext` inside a DTO** so the business layer can write directly to the pipeline. If business logic needs a request ID, tenant ID, or verified identity, pass validated data by contract and let a transport-layer adapter write the result.

`Reply` in this example has only `text` for clarity. In larger protocols, responses may carry `requestId`, `statusCode`, and `payload`; encoders own wire serialization, while business services own domain values. Different endpoints need not share one encoder if their wire protocols differ.

## 7. Sharing State Between Handlers Without Creating Cycles

In practice, multiple handlers need connection-level facts: authentication status, tenant, or active request count. Three common approaches exist:

| Sharing mechanism | When appropriate | Risks to avoid |
| --- | --- | --- |
| **Explicitly typed messages** (e.g., `AuthenticatedCommand`) | Each request needs pipeline-verified metadata/permissions | Never let downstream handlers accept raw unauthenticated requests bypassing auth |
| **`AttributeKey` on `Channel`** | Per-connection state like session ID or handshake phase | Hard-to-find keys, unclear lifecycles, or mutations off the EventLoop |
| **Independent service/registry API** | Multi-connection state like user permissions, quotas, room membership | Never let services call directly into handlers cyclically; synchronize shared mutable state |

Example per-Channel state using `AttributeKey`:

~~~java
import io.netty.util.AttributeKey;
import io.netty.channel.Channel;

final class SessionAttributes {
    static final AttributeKey<Boolean> READY =
            AttributeKey.valueOf("protocol.ready");

    static void markReady(Channel channel) {
        channel.attr(READY).set(Boolean.TRUE);
    }

    static boolean isReady(Channel channel) {
        return Boolean.TRUE.equals(channel.attr(READY).get());
    }
}
~~~

`AttributeKey` provides lightweight state attachment, yet **does not automatically make business-level accesses thread-safe**. A `Channel` can be touched from other executors; multi-step state transitions still need coordination. Avoid littering dozens of ad-hoc attributes instead of designing an explicit session model.

If `AuthenticationHandler` sets an authenticated attribute, `BusinessHandler` should enforce an explicit access contract (or accept `AuthenticatedCommand`). Never create a cycle `BusinessHandler → AuthenticationHandler → BusinessHandler` just to query status or renew sessions.

### `@Sharable` and Handler Lifecycles

- For **per-connection state**, instantiate a new handler per child channel inside `ChannelInitializer.initChannel(...)`.
- Annotate `@ChannelHandler.Sharable` only when a handler can genuinely serve multiple pipelines concurrently and all shared state is thread-safe.
- `ByteToMessageDecoder` and decoders accumulating partial bytes normally require per-channel instances; never share stateful instances carelessly.
- Stateless handlers can be reused across channels if they satisfy sharable rules, though **not every** short class is automatically thread-safe.
- Never cache connection A's `ChannelHandlerContext` in a singleton field for other connections; that turns a per-channel context into a dangerous global dependency.

## 8. Error Handling: Error Paths Also Need One-Way Propagation

Small-handler design must include the failure path. A trailing error handler only receives exceptions forwarded to it via `exceptionCaught`; it is not a global `try/catch` wrapping the entire process.

~~~text
FrameDecoder ─┐
StringDecoder ┤
CommandDecoder├── exception event ───► ErrorHandler
Business      ┘                         |
                                        ├── protocol error → Reply
                                        └── unexpected I/O → close()
~~~

In `SmallHandlerServer`, `BadCommandException` is classified as a replyable input error. `TooLongFrameException` from the decoder is classified separately and closes after sending an error. Unrecognized errors simply close without exposing `cause.toString()` to the client.

If you add an observing `ErrorMetricsHandler`, it should increment counters and call `ctx.fireExceptionCaught(cause)` so the downstream fallback actually receives the error. Once a handler handles an error without forwarding, no other handler should send a second reply for the same failure.

**Outbound write** failures must be observed via `ChannelFuture`/listeners, because not all write failures become inbound `exceptionCaught` events. For instance, `ChannelFutureListener.CLOSE_ON_FAILURE` in the sample code closes the channel whenever a write fails. Write future success indicates Netty-level completion, **not that the peer executed the business operation**.

An error cycle to avoid:

~~~text
BusinessHandler throws error
   → ErrorHandler tries writing ERR
   → write fails
   → callback throws event back into BusinessHandler
   → ErrorHandler tries writing ERR again ...
~~~

Enforce **at most one error-reply attempt**; if writing the error fails, close the channel or clean up state instead of re-invoking parsers/business logic or looping error writes.

## 9. ByteBuf Ownership Is Part of the Handler Contract

Splitting handlers into small responsibilities makes `ByteBuf` tracking clearer, yet **does not prevent memory leaks automatically**. Each step must define who acquires and who transfers data ownership:

| Handler / action | Ownership rule |
| --- | --- |
| `SimpleChannelInboundHandler<ByteBuf>` | Auto-releases message after `channelRead0` by default; retain/copy before returning if used asynchronously |
| `ChannelInboundHandlerAdapter.channelRead` consuming `ByteBuf` | Must release when done, including on exception paths |
| Handler calling `ctx.fireChannelRead(msg)` | Transfers ownership to next step; never release the same message here |
| `ByteToMessageDecoder` / `MessageToMessageDecoder` | Follow decoder release/forward contracts; never double-release inputs owned by Netty |
| Handler calling `ctx.writeAndFlush(ByteBuf)` | Outbound ownership transfers to Netty; never release right after the call |
| Tests calling `EmbeddedChannel.readOutbound()` | Test must release the buffer after assertions |

Example adapter observing a `ByteBuf` and forwarding:

~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Do not read/mutate/retain buffer asynchronously here.
    // Ownership transfers to the next inbound handler.
    ctx.fireChannelRead(msg);
}
~~~

If you must read content and **keep** the buffer for another executor, balance `retain()`/`release()` or copy to independent data. Never store a reference in a handler field as an ad-hoc buffer cache, because callbacks and Channels can close before tasks finish.

In `SmallHandlerServer`, `StringDecoder` handles converting and releasing inbound buffers; `CommandDecoder` gets `String`, `BusinessHandler` gets `Command`, `ReplyEncoder` creates `String`, and `StringEncoder` builds outbound `ByteBuf`s. Consequently, business logic never touches raw network buffer references.

## 10. Never Block the EventLoop or Turn Async Callbacks into Cycles

A single `EventLoop` can serve many `Channel`s. If a business handler runs synchronous DB queries or heavy CPU work, every Channel sharing that EventLoop stalls. Separating responsibilities is not just splitting classes; you must **separate where heavy work executes**.

~~~text
                       EventLoop thread
                     fast decode / validate
                              │
                              ▼
                       Business adapter
                              │
                  submit bounded work
                              ▼
                     business executor
                      /           \
                  DB I/O        CPU task
                      \           /
                       └─────┬───┘
                             ▼
                      completion result
                             │
                             ▼
                 channel.eventLoop().execute(...)
                             │
                if active → writeAndFlush(Reply)
~~~

Conceptual pattern:

~~~java
// Assumes future returned by an asynchronous business API.
// When completion runs on another thread, dispatch connection-state
// updates back to the owning EventLoop.
businessService.executeAsync(command)
        .whenComplete((reply, error) -> {
            ctx.channel().eventLoop().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                if (error != null) {
                    ctx.close(); // Or classify error in the adapter.
                    return;
                }

                ctx.writeAndFlush(reply);
            });
        });
~~~

`businessService` here is an application abstraction, not a Netty API. **`EventLoop.execute(...)` does not offload heavy work**: the lambda still executes on the EventLoop when its turn comes. Blocking work must truly run on a bounded executor, with capped in-flight counts and queue-rejection handling.

If async request B finishes before A, Netty does not automatically restore business response order. When ordering is required, add request IDs/correlation to the protocol or use a bounded ordering coordinator. Never make handler A hold a reference to handler B so B can call back "done" to force ordering.

### How Does Backpressure Relate to Small Handlers?

A dedicated handler monitoring `channelWritabilityChanged()` can notify policies/producers when `channel.isWritable()` changes. However, `WriteBufferWaterMark` only signals outbound buffer fill; it does not pause Kafka consumers, async services, or application queues automatically. When coordinating backpressure via callbacks, use a **one-way producer/policy interface**, never letting producers capture `ctx` to arbitrarily add/remove handlers.

A dedicated admission-control handler or service can enforce per-channel in-flight caps and return `ERR:BUSY` or pause reads when exceeded. Design reliable recovery of `AUTO_READ` or `read()` after pausing so stages do not deadlock waiting on one another.

## 11. What Do EmbeddedChannel Tests Prove?

`EmbeddedChannel` lets you assemble the exact server pipeline and test **each boundary**: fragmented frames, command parsing, response encoding, protocol errors, and closing after `QUIT`. Tests run without opening TCP ports or creating `NioEventLoopGroup`s.

JUnit 5 example reusing `SmallHandlerServer.installPipeline`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class SmallHandlerServerTest {

    @Test
    void fragmentedInputAndInvalidCommandHandledWithoutClosingChannel() {
        EmbeddedChannel ch = new EmbeddedChannel();
        SmallHandlerServer.installPipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "PI", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound()); // Incomplete delimiter.

            ch.writeInbound(Unpooled.copiedBuffer(
                    "NG\nECHO hello\nBAD\n", StandardCharsets.UTF_8));

            assertEquals("PONG\n", takeOutbound(ch));
            assertEquals("hello\n", takeOutbound(ch));
            assertEquals("ERR:BAD_COMMAND\n", takeOutbound(ch));
            assertTrue(ch.isOpen());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void quitSendsByeAndCloses() {
        EmbeddedChannel ch = new EmbeddedChannel();
        SmallHandlerServer.installPipeline(ch.pipeline());

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                    "QUIT\n", StandardCharsets.UTF_8));

            assertEquals("BYE\n", takeOutbound(ch));
            assertFalse(ch.isOpen());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedFrameIsRejected() {
        EmbeddedChannel ch = new EmbeddedChannel();
        SmallHandlerServer.installPipeline(ch.pipeline());

        try {
            String malformed = "x".repeat(1025) + "\n";
            ch.writeInbound(Unpooled.copiedBuffer(
                    malformed, StandardCharsets.UTF_8));

            assertEquals("ERR:TOO_LONG\n", takeOutbound(ch));
            assertFalse(ch.isOpen());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static String takeOutbound(EmbeddedChannel ch) {
        ByteBuf out = ch.readOutbound();
        assertNotNull(out);
        try {
            return out.toString(StandardCharsets.UTF_8);
        } finally {
            out.release(); // Test receives ownership from readOutbound().
        }
    }
}
~~~

These tests do not prove TCP socket options, TLS handshakes, or performance under load. To verify thread affinity and the impact of blocking handlers, run integration tests over real connections while monitoring the `EventLoop`. To evaluate backpressure, test with slow-reading peers, bounded queues, and pending outbound byte measurements.

### Recommended Test Coverage by Responsibility

| Contract | Concise test |
| --- | --- |
| Framing | Single message arriving in fragments; multiple messages in one read; oversized frame |
| Parsing | `PING`, `ECHO`, `QUIT`, and invalid commands |
| Business | `Command` input → `Reply`, without Netty if business logic is pure |
| Outbound | `Reply` through `ReplyEncoder` then `StringEncoder` yields expected bytes |
| Errors | Never handle the same error twice; failed error writes close channel |
| Lifecycle | `QUIT`, `channelInactive`, state cleanup, and late async completions |
| Memory | `ByteBuf` released when test takes ownership; zero leaks or double-releases |
| Structure | Handlers registered once in order; no `pipeline.get(...)` cross-dependencies |
| Concurrency | Per-connection state never mutated unsafely from non-EventLoop threads |
| Security | TLS before decoders, auth before business, input quotas |

## 12. Anti-Patterns That Create Cyclic Dependencies

| Anti-pattern | Consequence | Alternative design |
| --- | --- | --- |
| `handlerA` holds `handlerB` field, `handlerB` holds `handlerA` | Direct cyclic calls, hard to mock and swap | Independent DTO/service interfaces, one-way event flow |
| Parser handler calls `ctx.pipeline().get("business")` and invokes custom method | Bypasses pipeline flow, couples to handler names | `out.add(command)` or `ctx.fireChannelRead(command)` with clear ownership |
| Mid-pipeline handler calls `pipeline.fireChannelRead(msg)` from head | Duplicate/recursive processing, broken refcounts | `ctx.fireChannelRead(msg)` to advance forward |
| Monolithic handler parsing, encoding, hitting DB, and catching exceptions | Many reasons to change, complex tests | Split framing, codec, business adapter, error handler |
| `ErrorHandler` sends error and re-fires exception to `BusinessHandler` | Error loop, potentially infinite writes | Classify once; close on write failure |
| Adding/removing handlers on every `channelRead` to "switch phases" | Fragile pipeline-state-dependent logic, hard to debug | Explicit state machine; mutate pipeline controllably at protocol boundaries |
| Stateful singleton handler shared across child channels | Session state leaks and data races | Fresh instance per child, or genuinely thread-safe `@Sharable` |
| Handler puts blocking JDBC inside `EventLoop.execute(...)` | Still blocks EventLoop, stalling other channels | Truly offload to a bounded executor |
| Handler keeps `ByteBuf` across callbacks without retaining | Use-after-release or leak | Copy/retain and release at the proper point |
| Service knows `ChannelHandlerContext` and edits pipeline | Inverted dependency, hard-to-test business logic | Service returns DTOs; adapter sends outbound |
| Unbounded queue between handler and service | Memory climbs under load | Bounded queues, in-flight caps, rejection/backpressure |

### Is Dynamic Pipeline Mutation Always Bad?

No. Some protocols legitimately add or remove handlers at well-defined transitions: post-handshake, protocol detection, or TLS upgrade. Netty supports `pipeline.addBefore/addAfter/remove/replace`. What matters is **who coordinates it, when it is permitted, and what happens to partial messages**.

A sound strategy:

1. Define explicit protocol **phases**, such as `HANDSHAKE → AUTHENTICATED → ACTIVE → CLOSING`.
2. Let one coordinator own phase transitions; never let two handlers mutate each other's pipeline concurrently.
3. Dispatch connection-state changes onto the owning EventLoop or designed concurrency coordinator.
4. Ensure decoders hold no partial `ByteBuf` across framing swaps, or safely hand off remaining bytes.
5. Write tests for event order before/after phase transitions, late errors, and disconnects mid-transition.

Disciplined dynamic pipelines differ completely from handler A looking up B and telling B to reconfigure A, forming an undocumented dependency cycle.

## 13. Design Scenario: Multi-Protocol Server

An IoT gateway built on Netty receives device data over TCP. Devices send binary frames, authenticate, execute commands that persist to storage, and can receive server push notifications over the same connection.

A clean small-handler layout:

~~~text
TCP byte stream
   │
   ▼
SslHandler (if TLS enabled)
   │
   ▼
LengthFieldBasedFrameDecoder
   │
   ▼
MessageDecoder (ByteBuf → Request)
   │
   ▼
AuthenticationHandler (Request → AuthorizedRequest)
   │
   ▼
RequestRouter / BusinessAdapter (AuthorizedRequest → async service)
   │
   └──────── completion Result ───────► ResponseEncoder → TLS → socket

Errors from stages ───► ErrorMetrics (forward) ───► ErrorResponder
~~~

- Codecs know only wire formats and byte bounds, never touching databases.
- Authentication determines whether a request is authenticated; it never calls back into the router.
- Business services never see `SslHandler` or any `ChannelPipeline`.
- Storage persistence runs asynchronously or on a bounded executor; replies are written upon completion per business contract.
- Backpressure and timeouts sit at the appropriate boundaries; small handlers alone do not excuse unbounded queues.
- Error responder emits only public error codes; TLS/transport failures follow dedicated close paths.
- `EmbeddedChannel` tests pipeline/codecs; integration tests verify TLS/TCP and realistic load.

### Self-Check Questions

1. **If two small handlers call each other's methods directly, do they avoid cyclic dependencies?** No. Class size does not determine coupling; check dependency direction and event flow.
2. **Why avoid `pipeline.fireChannelRead(msg)` from a handler currently processing that message?** It restarts from head, risking duplicate or recursive processing. To forward onward, use `ctx.fireChannelRead(msg)` and preserve ownership.
3. **Why does `ReplyEncoder` sit after `StringEncoder` in `addLast` order in the example?** Because outbound from `BusinessHandler` runs in reverse: it must convert `Reply` to `String` before UTF-8 encoding into bytes.
4. **Should a business service hold `ChannelHandlerContext` to write responses later?** Normally no. Let the service return results while a Netty-layer adapter manages Channels, lifecycles, and replies.
5. **If a handler holds per-client state, should it be annotated `@Sharable`?** No, unless state and concurrency are explicitly engineered for safe sharing; default to fresh instances per child.
6. **Does putting blocking JDBC inside `EventLoop.execute(...)` avoid blocking?** No. The task still executes on the EventLoop.
7. **When `BusinessHandler` accepts `Command` instead of `ByteBuf`, are reference-counting concerns gone everywhere?** No. Decoders, encoders, and raw-byte handlers still require strict ownership; only the business layer is insulated from those details.
8. **Does a successful write `ChannelFuture` mean the client executed the business logic?** No. Use application-level responses/ACKs when business confirmation is required.
9. **Is a 15-handler pipeline automatically bad design?** No. Evaluate responsibilities, dependencies, testability, and measured overhead rather than counting classes.

**Remember:** design `ChannelPipeline` as a **one-way chain of event transformations and handling**, where each handler has explicit input/output contracts, ownership rules, and error policies. Avoid handlers looking up and directly calling one another, avoid re-firing inbound events from head, and never turn business services into socket manipulators. Combining small handlers with non-blocking `EventLoop`s, disciplined `ByteBuf` management, backpressure, and `EmbeddedChannel` tests keeps Netty systems extensible without tangled dependency cycles.
